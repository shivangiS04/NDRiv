"""Idempotent, crash-safe TMS write-back.

State machine:  PENDING -> IN_PROGRESS -> CONFIRMED
                IN_PROGRESS -> UNKNOWN -> RECONCILING -> CONFIRMED | RETRYABLE | FAILED

* Intent is committed to the DB *before* the external write (survives crashes).
* One logical operation == one stable idempotency key == one row (unique constraint).
* A conditional UPDATE claims the row, so concurrent workers cannot both execute it.
* After any ambiguous failure we read the shipment from the TMS and compare with the intended state
  before ever re-sending. Re-sends reuse the same Idempotency-Key (the TMS dedupes on it).
* "CONFIRMED" is only set after a GET shows the intended state.
"""
import asyncio
import hashlib
import json
import logging
from dataclasses import dataclass

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from ..models import OpStatus, Shipment, TMSOperation
from ..pii import decrypt_str
from ..timeline import add_event
from ..timeutil import utcnow
from .client import TMSAmbiguous, TMSClient, TMSError, TMSUnavailable
from .registry import client_for

log = logging.getLogger("tms.ops")

PATHS = {"reattempt": "reattempt", "address": "address", "prepaid": "payment-mode", "rto": "rto", "opt_out": "opt-out"}
TERMINAL = (OpStatus.CONFIRMED, OpStatus.FAILED)
MAX_ATTEMPTS = 3


@dataclass
class OpResult:
    op_id: str
    status: OpStatus
    verified: bool
    error_code: str | None = None
    state: dict | None = None  # shipment state observed in the TMS
    note: str | None = None


def idempotency_key(awb: str, ndr_id: str, op_type: str, payload: dict) -> str:
    """Stable identity of the *logical* operation: same shipment+NDR+action+parameters => same key."""
    canon = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    return f"ndr-{op_type}-{awb}-{hashlib.sha256((ndr_id + canon).encode()).hexdigest()[:24]}"


def matches(op_type: str, payload: dict, st: dict) -> bool:
    """Does the observed TMS shipment state reflect the intended operation?"""
    if op_type == "reattempt":
        na = st.get("next_attempt") or {}
        return st.get("status") == "REATTEMPT_SCHEDULED" and na.get("date") == payload["date"] \
            and na.get("slot") == payload["slot"]
    if op_type == "address":
        a = st.get("address") or {}
        return a.get("line1") == payload["line1"] and a.get("pincode") == payload["pincode"] \
            and (a.get("landmark") or "") == (payload.get("landmark") or "")
    if op_type == "prepaid":
        return str(st.get("payment_mode", "")).startswith("PREPAID")
    if op_type == "rto":
        return st.get("status") == "RTO_CONFIRMED"
    if op_type == "opt_out":
        return bool(st.get("opted_out"))
    return False


class OperationManager:
    def __init__(self, factory: async_sessionmaker[AsyncSession], poll_interval: float = 0.2,
                 wait_timeout: float = 90.0):
        self.factory, self.poll_interval, self.wait_timeout = factory, poll_interval, wait_timeout

    # ------------------------------------------------------------------ public
    async def execute(self, *, tenant_id: str, api_key: str, shipment_id: str, awb: str, ndr_id: str,
                      op_type: str, payload: dict, conversation_id: str | None = None,
                      actor: str = "AI") -> OpResult:
        key = idempotency_key(awb, ndr_id, op_type, payload)
        op_id = await self._get_or_create(tenant_id, shipment_id, awb, conversation_id, op_type, key, payload, actor)
        client = client_for(api_key)
        claimed = await self._claim(op_id, (OpStatus.PENDING, OpStatus.RETRYABLE))
        if claimed:
            await self._run(op_id, client, tenant_id, shipment_id, awb, op_type, payload, key, conversation_id)
        else:
            await self._wait_terminal(op_id)
        return await self._result(op_id)

    async def recover(self, api_key_for_tenant) -> int:
        """Resume operations stuck after a crash (IN_PROGRESS/UNKNOWN/RECONCILING) or marked RETRYABLE."""
        n = 0
        async with self.factory() as s:
            rows = (await s.execute(select(TMSOperation).where(
                TMSOperation.status.in_((OpStatus.IN_PROGRESS, OpStatus.UNKNOWN, OpStatus.RECONCILING,
                                         OpStatus.RETRYABLE))))).scalars().all()
        for op in rows:
            age = (utcnow() - op.updated_at).total_seconds()
            if op.status == OpStatus.IN_PROGRESS and age < 120:
                continue  # probably still running in this or another worker
            if not await self._claim(op.id, (op.status,)):
                continue
            key = await api_key_for_tenant(op.tenant_id)
            async with self.factory() as s:
                sh = await s.get(Shipment, op.shipment_id)
            await self._run(op.id, client_for(key), op.tenant_id, op.shipment_id, sh.awb, op.op_type, op.payload,
                            op.idempotency_key, op.conversation_id, recovering=True)
            n += 1
        return n

    # ------------------------------------------------------------------ internals
    async def _get_or_create(self, tenant_id, shipment_id, awb, conv_id, op_type, key, payload, actor) -> str:
        async with self.factory() as s:
            ex = (await s.execute(select(TMSOperation).where(TMSOperation.tenant_id == tenant_id,
                                                              TMSOperation.idempotency_key == key))).scalar_one_or_none()
            if ex:
                return ex.id
            op = TMSOperation(tenant_id=tenant_id, shipment_id=shipment_id, conversation_id=conv_id,
                              op_type=op_type, idempotency_key=key, payload=payload, status=OpStatus.PENDING)
            s.add(op)
            add_event(s, tenant_id=tenant_id, shipment_id=shipment_id, awb=awb, conversation_id=conv_id,
                      event_type="TMS_OPERATION_INTENT", actor=actor, status="PENDING", operation_id=op.id,
                      meta={"op": op_type})
            try:
                await s.commit()
                return op.id
            except IntegrityError:  # a concurrent worker created it first
                await s.rollback()
                ex = (await s.execute(select(TMSOperation).where(
                    TMSOperation.tenant_id == tenant_id, TMSOperation.idempotency_key == key))).scalar_one()
                return ex.id

    async def _claim(self, op_id: str, from_status: tuple) -> bool:
        async with self.factory() as s:
            r = await s.execute(update(TMSOperation).where(TMSOperation.id == op_id,
                                                           TMSOperation.status.in_(from_status))
                                .values(status=OpStatus.IN_PROGRESS, updated_at=utcnow()))
            await s.commit()
            return r.rowcount == 1

    async def _set(self, op_id: str, **vals) -> None:
        async with self.factory() as s:
            await s.execute(update(TMSOperation).where(TMSOperation.id == op_id).values(updated_at=utcnow(), **vals))
            await s.commit()

    async def _event(self, tenant_id, shipment_id, awb, conv_id, op_id, etype, status, success=None, meta=None):
        async with self.factory() as s:
            add_event(s, tenant_id=tenant_id, shipment_id=shipment_id, awb=awb, conversation_id=conv_id,
                      event_type=etype, actor="TMS", status=status, operation_id=op_id, success=success, meta=meta)
            await s.commit()

    async def _wait_terminal(self, op_id: str) -> None:
        waited = 0.0
        while waited < self.wait_timeout:
            async with self.factory() as s:
                op = await s.get(TMSOperation, op_id)
            if op.status in TERMINAL or op.status == OpStatus.RETRYABLE:
                return
            await asyncio.sleep(self.poll_interval)
            waited += self.poll_interval

    async def _result(self, op_id: str) -> OpResult:
        async with self.factory() as s:
            op = await s.get(TMSOperation, op_id)
        return OpResult(op_id, op.status, op.status == OpStatus.CONFIRMED and op.verified_at is not None,
                        op.error_code, (op.result or {}).get("state"))

    async def _observe(self, client: TMSClient, awb: str) -> dict | None:
        try:
            return await client.get_shipment(awb)
        except (TMSUnavailable, TMSError):
            return None

    async def _confirm(self, op_id, tenant_id, shipment_id, awb, conv_id, state: dict, how: str):
        async with self.factory() as s:
            await s.execute(update(TMSOperation).where(TMSOperation.id == op_id).values(
                status=OpStatus.CONFIRMED, verified_at=utcnow(), updated_at=utcnow(), error_code=None,
                result={"state": state, "how": how}))
            sh = await s.get(Shipment, shipment_id)
            if sh:
                sh.tms_status = state.get("status", sh.tms_status)
                sh.payment_mode = state.get("payment_mode", sh.payment_mode)
                if state.get("address"):
                    sh.pincode = state["address"].get("pincode", sh.pincode)
            add_event(s, tenant_id=tenant_id, shipment_id=shipment_id, awb=awb, conversation_id=conv_id,
                      event_type="TMS_WRITE_CONFIRMED", actor="TMS", status="CONFIRMED", operation_id=op_id,
                      success=True, meta={"verified_by": how})
            await s.commit()

    async def _run(self, op_id, client: TMSClient, tenant_id, shipment_id, awb, op_type, payload, key, conv_id,
                   recovering: bool = False):
        ev = lambda *a, **k: self._event(tenant_id, shipment_id, awb, conv_id, op_id, *a, **k)  # noqa: E731
        path = f"/v1/shipments/{awb}/{PATHS[op_type]}"
        body_payload = {"reason": payload.get("reason", "")} if op_type == "rto" else (
            {"mode": "prepaid"} if op_type == "prepaid" else ({} if op_type == "opt_out" else
                                                               {k: v for k, v in payload.items() if v is not None}))
        for attempt in range(MAX_ATTEMPTS):
            # After a crash or an earlier ambiguous attempt, look before leaping.
            if recovering or attempt > 0:
                await self._set(op_id, status=OpStatus.RECONCILING)
                st = await self._observe(client, awb)
                if st is not None and matches(op_type, payload, st):
                    await ev("TMS_RECONCILED", "CONFIRMED", True, {"found_applied": True})
                    await self._confirm(op_id, tenant_id, shipment_id, awb, conv_id, st, "reconcile")
                    return
                if st is None:
                    await self._set(op_id, status=OpStatus.RETRYABLE)
                    await ev("TMS_RECONCILE_FAILED", "RETRYABLE", False)
                    return
                await self._set(op_id, status=OpStatus.IN_PROGRESS)
                recovering = False
            await self._set(op_id, attempts=TMSOperation.attempts + 1)
            await ev("TMS_WRITE_INITIATED", "IN_PROGRESS", None, {"op": op_type, "attempt": attempt + 1})
            try:
                _, replay = await client.write(path, body_payload, key)
            except TMSError as e:  # definitive rejection => nothing was applied
                await self._set(op_id, status=OpStatus.FAILED, error_code=e.code, last_http_status=e.status)
                await ev("TMS_WRITE_REJECTED", "FAILED", False, {"code": e.code, "http": e.status})
                return
            except TMSAmbiguous as e:
                await self._set(op_id, status=OpStatus.UNKNOWN, last_http_status=e.http_status, error_code=e.reason)
                await ev("TMS_WRITE_AMBIGUOUS", "UNKNOWN", None, {"reason": e.reason})
                continue  # next loop iteration reconciles first
            st = await self._observe(client, awb)
            if st is not None and matches(op_type, payload, st):
                await ev("TMS_STATE_VERIFIED", "CONFIRMED", True, {"replay": replay})
                await self._confirm(op_id, tenant_id, shipment_id, awb, conv_id, st, "post-write-read")
                return
            await self._set(op_id, status=OpStatus.UNKNOWN, error_code="verify_mismatch" if st else "verify_unavailable")
            await ev("TMS_VERIFY_INCONCLUSIVE", "UNKNOWN", None)
        await self._set(op_id, status=OpStatus.RETRYABLE)
        await ev("TMS_WRITE_RETRYABLE", "RETRYABLE", False, {"attempts": MAX_ATTEMPTS})
