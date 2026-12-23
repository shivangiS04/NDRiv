"""Operations console API (token-protected, PII masked by default)."""
import asyncio
import hmac
import logging
from datetime import datetime

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select

from . import state, stats
from .config import get_settings
from .db import SessionLocal
from .intake import NotFound, ensure_brand
from .models import (Brand, ConvStatus, Conversation, Message, NDREvent, OperatorAction, Shipment, StructuredOutcome,
                     Tenant, TimelineEvent, TMSOperation)
from .pii import decrypt_json, decrypt_str, mask_address
from .policy import BrandPolicy, GLOBAL_ALLOWED_ACTIONS
from .timeline import add_event
from .timeutil import utcnow
from .tms.client import TMSAuthError, TMSError, TMSUnavailable
from .tms.registry import client_for

log = logging.getLogger("ops")


def require_ops(authorization: str = Header(default="")):
    token = authorization.removeprefix("Bearer ").strip()
    if not token or not hmac.compare_digest(token, get_settings().ops_api_token):
        raise HTTPException(401, "invalid operations token")


router = APIRouter(prefix="/api/ops", tags=["operations"], dependencies=[Depends(require_ops)])


async def _scope(s, scope: str) -> list[str] | None:
    """Default scope: the configured pilot tenant. scope=all shows every tenant (incl. evaluator keys)."""
    key = get_settings().tms_api_key
    if scope == "all" or not key:
        return None
    from .pii import hash_value
    t = (await s.execute(select(Tenant).where(Tenant.key_hash == hash_value(key)))).scalar_one_or_none()
    return [t.id] if t else []


def _iso(d):
    return d.isoformat() if d else None


@router.get("/overview")
async def overview(scope: str = "pilot"):
    async with SessionLocal() as s:
        return await stats.compute(s, await _scope(s, scope))


@router.get("/shipments")
async def shipments(q: str = "", reason: str = "", status: str = "", language: str = "", outcome: str = "",
                    page: int = Query(1, ge=1), per_page: int = Query(25, ge=1, le=100), scope: str = "pilot",
                    sort: str = "recent", contacted: bool = False, queue: bool = False):
    async with SessionLocal() as s:
        tids = await _scope(s, scope)
        qry = select(Shipment, Conversation).outerjoin(Conversation, Conversation.shipment_id == Shipment.id)
        if tids is not None:
            qry = qry.where(Shipment.tenant_id.in_(tids))
        if q:
            qry = qry.where(or_(Shipment.awb.ilike(f"%{q}%"), Shipment.ndr_id.ilike(f"%{q}%")))
        if contacted:
            qry = qry.where(Conversation.id.is_not(None))
        if queue:  # work queue: still needs action (not resolved / closed / opted out); oldest failure first
            qry = qry.where(or_(Conversation.id.is_(None), Conversation.status.in_(
                [ConvStatus.AWAITING_CUSTOMER, ConvStatus.IN_PROGRESS, ConvStatus.ESCALATED, ConvStatus.HUMAN_HANDOFF])))
        if reason:
            qry = qry.where(Shipment.reason_code == reason)
        if status == "NOT_CONTACTED":
            qry = qry.where(Conversation.id.is_(None))
        elif status:
            qry = qry.where(Conversation.status == ConvStatus(status))
        if language:
            qry = qry.where(Conversation.language == language)
        if outcome:
            qry = qry.where(Conversation.outcome == outcome)
        total = (await s.execute(select(func.count()).select_from(qry.subquery()))).scalar_one()
        order = func.coalesce(Conversation.last_activity_at, Shipment.attempted_at)
        qry = qry.order_by(order.desc() if sort != "oldest" else order.asc()).offset((page - 1) * per_page).limit(per_page)
        rows = (await s.execute(qry)).all()
    items = [{"awb": sh.awb, "order_ref": sh.ndr_id, "customer": sh.name_masked, "phone": sh.phone_masked,
              "brand": sh.brand, "reason_code": sh.reason_code, "language": c.language if c else sh.preferred_language,
              "conversation_id": c.id if c else None, "conversation_status": c.status.value if c else "NOT_CONTACTED",
              "outcome": c.outcome if c else None, "tms_status": sh.tms_status,
              "last_activity": _iso(c.last_activity_at if c else sh.attempted_at),
              "assigned": (c.assigned_operator or "AI") if c else None, "source": sh.source,
              "origin": c.origin if c else None} for sh, c in rows]
    return {"items": items, "total": total, "page": page, "per_page": per_page}


@router.get("/shipments/{awb}")
async def shipment_detail(awb: str, reveal: bool = False):
    async with SessionLocal() as s:
        sh = (await s.execute(select(Shipment).where(Shipment.awb == awb))).scalars().first()
        if not sh:
            raise HTTPException(404, "unknown AWB")
        conv = (await s.execute(select(Conversation).where(Conversation.shipment_id == sh.id)
                                .order_by(Conversation.created_at.desc()))).scalars().first()
        msgs = outs = []
        if conv:
            msgs = (await s.execute(select(Message).where(Message.conversation_id == conv.id).order_by(Message.seq))).scalars().all()
            outs = (await s.execute(select(StructuredOutcome).where(StructuredOutcome.conversation_id == conv.id)
                                    .order_by(StructuredOutcome.created_at.desc()))).scalars().all()
        ops = (await s.execute(select(TMSOperation).where(TMSOperation.shipment_id == sh.id).order_by(TMSOperation.created_at))).scalars().all()
        tl = (await s.execute(select(TimelineEvent).where(TimelineEvent.shipment_id == sh.id).order_by(TimelineEvent.at))).scalars().all()
        pii = decrypt_json(sh.pii_enc)
        if reveal:   # audit every unmasking of customer PII (the console polls, so record at most one event per 5 minutes)
            last = (await s.execute(select(func.max(TimelineEvent.at)).where(TimelineEvent.shipment_id == sh.id,
                                                                            TimelineEvent.event_type == "PII_REVEALED"))).scalar()
            if last is None or (utcnow() - last).total_seconds() > 300:
                add_event(s, tenant_id=sh.tenant_id, shipment_id=sh.id, awb=sh.awb, conversation_id=conv.id if conv else None,
                          event_type="PII_REVEALED", actor="OPERATOR")
                await s.commit()
    cust = {"name": pii["name"], "phone": pii["phone"], "address": pii["address"]} if reveal else {
        "name": sh.name_masked, "phone": sh.phone_masked,
        "address": {"line1": mask_address(pii["address"].get("line1", "")), "city": sh.city, "pincode": "***" + sh.pincode[-2:]}}
    return {
        "shipment": {"awb": sh.awb, "order_ref": sh.ndr_id, "brand": sh.brand, "reason_code": sh.reason_code,
                     "courier_remark": sh.courier_remark, "attempt_no": sh.attempt_no, "payment_mode": sh.payment_mode,
                     "cod_amount": sh.cod_amount, "tms_status": sh.tms_status, "source": sh.source,
                     "items": [i["name"] for i in pii.get("items", [])], "customer": cust, "revealed": reveal},
        "conversation": None if not conv else {
            "id": conv.id, "status": conv.status.value, "step": conv.step, "language": conv.language,
            "outcome": conv.outcome, "assigned": conv.assigned_operator, "origin": conv.origin,
            "last_activity": _iso(conv.last_activity_at), "created_at": _iso(conv.created_at)},
        "messages": [{"seq": m.seq, "direction": m.direction, "sender": m.sender, "text": m.text, "kind": m.kind,
                      "language": m.language, "at": _iso(m.created_at)} for m in msgs],
        "outcomes": [{"outcome": o.outcome, "payload": o.payload, "tms_verified": o.tms_verified, "at": _iso(o.created_at)} for o in outs],
        "operations": [{"id": o.id, "type": o.op_type, "status": o.status.value, "attempts": o.attempts,
                        "error": o.error_code, "verified": bool(o.verified_at), "at": _iso(o.created_at)} for o in ops],
        "timeline": [{"at": _iso(e.at), "event": e.event_type, "actor": e.actor, "status": e.status,
                      "success": e.success, "operation_id": e.operation_id, "meta": e.meta} for e in tl],
    }


class StartReq(BaseModel):
    awb: str


@router.post("/conversations")
async def start_conversation(req: StartReq):
    key = get_settings().tms_api_key
    if not key:
        raise HTTPException(400, "no default TMS key configured")
    try:
        cid, msgs, created = await state.intake.start_conversation(key, req.awb, origin="ops_console")
    except NotFound:
        raise HTTPException(404, "No NDR event for this AWB")
    except (TMSUnavailable, TMSError, TMSAuthError):
        raise HTTPException(502, "TMS unavailable")
    return {"conversation_id": cid, "created": created, "messages": msgs}


class Say(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


@router.post("/conversations/{cid}/simulate-customer")
async def simulate_customer(cid: str, body: Say):
    """Customer-channel simulator for demos: behaves exactly like an inbound WhatsApp message."""
    try:
        return {"messages": await state.svc.handle_message(cid, body.text)}
    except KeyError:
        raise HTTPException(404, "unknown conversation")


class Operator(BaseModel):
    operator: str = Field(min_length=1, max_length=80)


class OperatorMsg(Operator):
    text: str = Field(min_length=1, max_length=4000)


@router.post("/conversations/{cid}/takeover")
async def takeover(cid: str, body: Operator):
    try:
        await state.svc.takeover(cid, body.operator)
    except KeyError:
        raise HTTPException(404, "unknown conversation")
    except PermissionError as e:
        raise HTTPException(409, str(e))
    return {"status": "HUMAN_HANDOFF"}


@router.post("/conversations/{cid}/operator-message")
async def operator_message(cid: str, body: OperatorMsg):
    try:
        await state.svc.operator_message(cid, body.operator, body.text)
    except PermissionError as e:
        raise HTTPException(409, str(e))
    except ValueError as e:
        raise HTTPException(409, str(e))
    return {"sent": True}


@router.post("/conversations/{cid}/resume")
async def resume(cid: str, body: Operator):
    try:
        await state.svc.resume(cid, body.operator)
    except KeyError:
        raise HTTPException(404, "unknown conversation")
    except ValueError as e:
        raise HTTPException(409, str(e))
    return {"status": "resumed"}


class CloseBody(Operator):
    note: str = Field(default="", max_length=200)


@router.post("/conversations/{cid}/close")
async def close_case(cid: str, body: CloseBody):
    try:
        await state.svc.close_case(cid, body.operator, body.note)
    except KeyError:
        raise HTTPException(404, "unknown conversation")
    except ValueError as e:
        raise HTTPException(409, str(e))
    return {"status": "CLOSED"}


@router.post("/sync")
async def sync(max_pages: int | None = None):
    key = get_settings().tms_api_key
    if not key:
        raise HTTPException(400, "no default TMS key configured")
    asyncio.create_task(state.intake.sync(key, max_pages))
    return {"started": True}


@router.post("/sandbox-ndr")
async def sandbox_ndr(reason_code: str = "CUSTOMER_NOT_REACHABLE", language: str | None = None, customer_name: str = "Demo Customer"):
    """Create a fresh NDR in the TMS sandbox (live record) and ingest it."""
    key = get_settings().tms_api_key
    try:
        raw = await client_for(key).create_sandbox_ndr(reason_code, language, customer_name)
    except (TMSError, TMSUnavailable) as e:
        raise HTTPException(502, "sandbox NDR creation failed")
    from .intake import ensure_tenant, upsert_ndr
    async with SessionLocal() as s:
        t = await ensure_tenant(s, key)
        sh, _ = await upsert_ndr(s, t, raw, via="poll")
    return {"awb": sh.awb}


@router.post("/reminders/run")
async def run_reminders():
    return await state.workers.run_reminders()


@router.post("/operations/recover")
async def recover():
    n = await state.ops.recover(state.workers._key)
    await state.workers._finalize_pending()
    return {"recovered": n}


@router.get("/system")
async def system():
    async with SessionLocal() as s:
        ops = (await s.execute(select(TMSOperation.status, func.count()).group_by(TMSOperation.status))).all()
        convs = (await s.execute(select(Conversation.status, func.count()).group_by(Conversation.status))).all()
        tenants = (await s.execute(select(Tenant))).scalars().all()
        n_ndr = (await s.execute(select(func.count()).select_from(NDREvent))).scalar_one()
        last_sync = max([t.last_sync_at for t in tenants if t.last_sync_at], default=None)
    from .tms.client import _limiters
    lim = [l.snapshot() for l in _limiters.values()]
    opmap = {k.value: v for k, v in ops}
    return {"database": "ok", "tms_base_url": get_settings().tms_base_url, "last_sync": _iso(last_sync),
            "ndr_events_stored": n_ndr, "sync": list(state.intake.sync_status.values())[-1:] or None,
            "operations": opmap,
            "failed_operations": opmap.get("FAILED", 0), "reconciliation_queue": sum(opmap.get(k, 0) for k in ("UNKNOWN", "RECONCILING", "RETRYABLE", "IN_PROGRESS")),
            "rate_limiter": lim[0] if lim else None, "active_conversations": sum(v for k, v in convs if k.value in ("AWAITING_CUSTOMER", "IN_PROGRESS", "HUMAN_HANDOFF")),
            "workers": {k: v for k, v in state.workers.heartbeat.items()}, "workers_enabled": get_settings().enable_background_workers,
            "llm_provider": get_settings().llm_provider, "eval_endpoints_enabled": get_settings().enable_eval_endpoints}


class BrandBody(BaseModel):
    tone: str = "friendly"
    allowed_actions: list[str]
    languages: list[str]
    default_language: str = "en"
    reminder_delay_s: int | None = None
    escalation: dict = {}


@router.get("/brands")
async def brands(scope: str = "pilot"):
    async with SessionLocal() as s:
        tids = await _scope(s, scope)
        q = select(Brand)
        if tids is not None:
            q = q.where(Brand.tenant_id.in_(tids))
        rows = (await s.execute(q.order_by(Brand.name))).scalars().all()
    return {"global_allowed_actions": list(GLOBAL_ALLOWED_ACTIONS),
            "brands": [{"id": b.id, "name": b.name, "config": b.config} for b in rows]}


@router.put("/brands/{brand_id}")
async def update_brand(brand_id: str, body: BrandBody):
    bad = [a for a in body.allowed_actions if a not in GLOBAL_ALLOWED_ACTIONS]
    if bad:
        raise HTTPException(422, f"actions outside the global safety policy: {bad}")
    async with SessionLocal() as s:
        b = await s.get(Brand, brand_id)
        if not b:
            raise HTTPException(404, "unknown brand")
        b.config = BrandBody.model_validate(body).model_dump()
        await s.commit()
    return {"ok": True}
