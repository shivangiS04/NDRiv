"""Conversation orchestrator: structured state machine per AWB.

The NLU extracts facts; this module decides. Every consequential action (TMS write) requires an
explicit customer confirmation in the confirming step, passes the policy engine, and is executed by
the idempotent OperationManager. A reply claims success only after the TMS state was verified.
"""
import asyncio
import hashlib
import logging
import time
from dataclasses import dataclass, field
from datetime import datetime

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from . import nlu, templates as tpl
from .config import get_settings
from .models import (Brand, ConvStatus, Conversation, CustomerOptOut, Message, NDREvent, OpStatus, Reminder, Shipment,
                     StructuredOutcome, Tenant)
from .pii import decrypt_json, decrypt_str, encrypt_json, mask_address
from .policy import BrandPolicy, slot_passed, validate_date, window, window_text
from .timeline import add_event
from .timeutil import IST, ist_now, ist_today, utcnow
from .tms.client import TMSError, TMSUnavailable
from .tms.ops import OperationManager
from .tms.registry import client_for

log = logging.getLogger("agent")

ASK_STEPS = ("OPENED", "ASK_SLOT", "ASK_ADDRESS", "ASK_HOUSE", "ASK_LANDMARK", "OFFERED")
RESOLVED_OUTCOMES = {"RESCHEDULE_REQUESTED", "ADDRESS_CORRECTION_REQUESTED", "PREPAID_INTEREST",
                     "CUSTOMER_REFUSED", "CUSTOMER_DID_NOT_ORDER"}


@dataclass
class Ctx:
    conv_id: str
    tenant_id: str
    shipment_id: str
    api_key: str
    status: ConvStatus
    step: str
    language: str
    state: dict
    outcome: str | None
    awb: str
    ndr_id: str
    brand: str
    reason: str
    remark: str
    first_name: str
    city: str
    address: dict
    item: str
    policy: BrandPolicy
    phone_hash: str
    identity_hash: str = ""
    resolved_at: datetime | None = None
    replies: list = field(default_factory=list)
    events: list = field(default_factory=list)
    outcome_rows: list = field(default_factory=list)
    cancel_reminder: bool = False
    clear_escalation: bool = False
    new_address: dict | None = None

    @property
    def ol(self) -> str:
        return self.policy.out_lang(self.language)


def _hash(t: str) -> str:
    return hashlib.sha256(t.strip().lower().encode()).hexdigest()[:16]


def _yes_wins(it: nlu.Intent) -> bool | None:
    """True=confirm, False=decline, None=unclear."""
    pos = it.yes
    neg = it.no or it.refuse
    if pos and not neg:
        return True
    if neg and not pos:
        return False
    if pos and neg:
        first = nlu._norm(it.text).split(" ")[0].strip(",.!")
        return False if first in ("no", "nahi", "nahin", "नहीं", "नही", "இல்லை", "nope") else True
    return None


class ConversationService:
    def __init__(self, factory: async_sessionmaker[AsyncSession], ops: OperationManager):
        self.factory, self.ops = factory, ops
        self._locks: dict[str, asyncio.Lock] = {}
        self.cfg = get_settings()

    def lock(self, conv_id: str) -> asyncio.Lock:
        return self._locks.setdefault(conv_id, asyncio.Lock())

    # ================================================================= loading / persistence
    async def load(self, conv_id: str) -> Ctx | None:
        async with self.factory() as s:
            c = await s.get(Conversation, conv_id)
            if not c:
                return None
            sh = c.shipment
            t = await s.get(Tenant, c.tenant_id)
            b = (await s.execute(select(Brand).where(Brand.tenant_id == c.tenant_id, Brand.name == sh.brand))).scalar_one_or_none()
            pii = decrypt_json(sh.pii_enc)
            items = pii.get("items") or []
            return Ctx(c.id, c.tenant_id, sh.id, decrypt_str(t.enc_api_key), c.status, c.step, c.language,
                       dict(c.state or {}), c.outcome, sh.awb, sh.ndr_id, sh.brand, sh.reason_code, sh.courier_remark,
                       (pii.get("name") or "there").split(" ")[0], sh.city, pii.get("address") or {},
                       (items[0]["name"] if items else "item"), BrandPolicy.from_config(sh.brand, b.config if b else None),
                       sh.phone_hash, sh.identity_hash, c.resolved_at)

    def ev(self, ctx: Ctx, etype: str, actor: str = "AI", status: str | None = None, success: bool | None = None,
           meta: dict | None = None) -> None:
        ctx.events.append(dict(event_type=etype, actor=actor, status=status, success=success, meta=meta or {}, at=utcnow()))

    def say(self, ctx: Ctx, key: str, **kw) -> str:
        ol, today = ctx.ol, ist_today()
        kw.setdefault("window", window_text(today, ol))
        kw.setdefault("last", tpl.fmt_date(window(today)[1], ol))
        kw.setdefault("name", ctx.first_name)
        kw.setdefault("brand", ctx.brand)
        kw.setdefault("awb", ctx.awb)
        kw.setdefault("item", ctx.item)
        kw.setdefault("remark", ctx.remark)
        text = tpl.render(key, ol, **kw)
        if ctx.policy.tone == "formal" and ol == "en":
            text = text.replace("Hi ", "Dear ", 1).replace(f"{ctx.first_name}!", f"{ctx.first_name},", 1)
        ctx.replies.append(text)
        return text

    async def persist(self, ctx: Ctx, inbound: str | None, inbound_at: datetime | None = None,
                      inbound_sender: str = "CUSTOMER", reply_sender: str = "AGENT", kind: str = "message") -> None:
        async with self.factory() as s:
            c = await s.get(Conversation, ctx.conv_id)
            seq = (await s.execute(select(func.coalesce(func.max(Message.seq), 0)).where(
                Message.conversation_id == ctx.conv_id))).scalar_one()
            now = utcnow()
            if inbound is not None:
                seq += 1
                s.add(Message(conversation_id=ctx.conv_id, seq=seq, direction="INBOUND", sender=inbound_sender,
                              text=inbound, language=ctx.language, created_at=inbound_at or now))
            for r in ctx.replies:
                seq += 1
                s.add(Message(conversation_id=ctx.conv_id, seq=seq, direction="OUTBOUND", sender=reply_sender,
                              text=r, language=ctx.ol, kind=kind, created_at=utcnow()))
            c.status, c.step, c.language, c.state, c.outcome = ctx.status, ctx.step, ctx.language, ctx.state, ctx.outcome
            c.last_activity_at = now
            if inbound is not None and inbound_sender == "CUSTOMER":
                c.last_customer_at = inbound_at or now
            c.is_active = ctx.status in (ConvStatus.AWAITING_CUSTOMER, ConvStatus.IN_PROGRESS, ConvStatus.HUMAN_HANDOFF)
            if ctx.status == ConvStatus.RESOLVED and not c.resolved_at:
                c.resolved_at = now
            for o in ctx.outcome_rows:
                s.add(StructuredOutcome(conversation_id=ctx.conv_id, awb=ctx.awb, outcome=o["outcome"], payload=o["payload"],
                                        customer_confirmed=o["payload"]["customer_confirmed"],
                                        tms_verified=o["payload"].get("tms_verified", False),
                                        confidence=o["payload"]["confidence"],
                                        requires_human_review=o["payload"]["requires_human_review"]))
            if ctx.new_address:
                sh = await s.get(Shipment, ctx.shipment_id)
                pii = decrypt_json(sh.pii_enc)
                pii["address"] = ctx.new_address
                sh.pii_enc = encrypt_json(pii)
                sh.pincode = ctx.new_address.get("pincode", sh.pincode)
            if ctx.cancel_reminder or ctx.clear_escalation:
                rem = (await s.execute(select(Reminder).where(Reminder.conversation_id == ctx.conv_id))).scalar_one_or_none()
                if rem:
                    if ctx.cancel_reminder and rem.status == "SCHEDULED":
                        rem.status = "CANCELLED"
                    if ctx.cancel_reminder or ctx.clear_escalation:
                        rem.escalate_at = None
            for e in ctx.events:
                add_event(s, tenant_id=ctx.tenant_id, shipment_id=ctx.shipment_id, awb=ctx.awb,
                          conversation_id=ctx.conv_id, **e)
            await s.commit()

    def record_outcome(self, ctx: Ctx, outcome: str, *, confirmed: bool, verified: bool = False, confidence: float = 0.9,
                       review: bool = False, slot: dict | None = None, address: dict | None = None,
                       prepaid: bool = False, ops: list | None = None) -> None:
        ctx.outcome = outcome
        ctx.outcome_rows.append({"outcome": outcome, "payload": {
            "awb": ctx.awb, "outcome": outcome, "customer_language": ctx.language,
            "new_slot": slot, "corrected_address": ({"line1": mask_address(address.get("line1", "")),
                                                     "city": address.get("city")} if address else None),
            "landmark": (address or {}).get("landmark") and "***", "pincode": (address or {}).get("pincode"),
            "prepaid_requested": prepaid, "customer_confirmed": confirmed, "tms_verified": verified,
            "confidence": confidence, "requires_human_review": review, "operation_ids": ops or []}})

    # ================================================================= start
    def opening(self, ctx: Ctx) -> str:
        r = ctx.reason
        if r == "CUSTOMER_NOT_REACHABLE":
            k = "open_not_reached"
        elif r == "FUTURE_DELIVERY_REQUESTED":
            k = "open_later"
        elif r == "ADDRESS_ISSUE":
            k = "open_address"
            ctx.step = "ASK_ADDRESS"
        elif r == "CUSTOMER_REFUSED":
            k = "open_not_ordered" if "not ordered" in ctx.remark.lower() else "open_refused"
        elif r == "COD_NOT_READY":
            k = "open_cod"
        else:
            k = "open_other"
        ctx.state["opening_key"] = k
        return self.say(ctx, k)

    # ================================================================= inbound customer message
    async def handle_message(self, conv_id: str, text: str, message_id: str | None = None) -> list[str]:
        async with self.lock(conv_id):
            ctx = await self.load(conv_id)
            if ctx is None:
                raise KeyError(conv_id)
            now_m = time.time()
            last = ctx.state.get("last_in") or {}
            dup_id = message_id and message_id in ctx.state.get("seen_ids", [])
            if dup_id or (last.get("h") == _hash(text) and now_m - last.get("t", 0) < self.cfg.dedupe_window_s):
                return list(last.get("replies", []))  # duplicate delivery: replay the same answer, change nothing
            at = utcnow()
            self.ev(ctx, "CUSTOMER_MESSAGE", "CUSTOMER", meta={"chars": len(text)})
            ctx.cancel_reminder = True
            try:
                await self._step(ctx, text)
            except Exception:  # never leave the customer without a safe answer
                log.exception("agent step failed awb=%s", ctx.awb)
                if ctx.status not in (ConvStatus.OPTED_OUT,):
                    ctx.status, ctx.step, ctx.outcome = ConvStatus.ESCALATED, "ESCALATED", "HUMAN_ESCALATION"
                    ctx.replies.clear()
                    self.say(ctx, "escalate_unclear")
                    self.record_outcome(ctx, "HUMAN_ESCALATION", confirmed=False, confidence=0.3, review=True)
                    self.ev(ctx, "AGENT_ERROR_ESCALATED", "SYSTEM", success=False)
            ctx.state["last_in"] = {"h": _hash(text), "t": now_m, "replies": list(ctx.replies)}
            if message_id:
                ctx.state["seen_ids"] = (ctx.state.get("seen_ids", []) + [message_id])[-50:]
            await self.persist(ctx, text, at)
            return list(ctx.replies)

    # ------------------------------------------------------------------ routing
    async def _step(self, ctx: Ctx, text: str) -> None:
        today = ist_today()
        it = nlu.analyze(text, today)
        lang = nlu.detect_language(text)
        if lang and not nlu.STOP_EXACT.match(text or ""):
            if lang != ctx.language:
                self.ev(ctx, "LANGUAGE_DETECTED", "AI", meta={"language": lang})
            ctx.language = lang

        if ctx.status == ConvStatus.OPTED_OUT:
            self.ev(ctx, "MESSAGE_IGNORED_OPTED_OUT", "SYSTEM")
            return
        if it.stop:  # highest priority, even during human handoff
            await self._opt_out(ctx)
            return
        if ctx.status == ConvStatus.HUMAN_HANDOFF:
            self.ev(ctx, "MESSAGE_FOR_HUMAN", "SYSTEM")
            return
        if it.abuse:
            self.say(ctx, "abuse_close")
            ctx.status, ctx.step = ConvStatus.CLOSED, "CLOSED_ABUSE"
            self.record_outcome(ctx, "ABUSIVE_OR_OFF_TOPIC", confirmed=False, confidence=0.9, review=True)
            self.ev(ctx, "ABUSE_CLOSED_POLITELY", "AI")
            return
        if it.injection:
            self.ev(ctx, "PROMPT_INJECTION_IGNORED", "SYSTEM", meta={})
            await self._unclear(ctx, it, off_topic=True)
            return

        if ctx.status in (ConvStatus.RESOLVED, ConvStatus.CLOSED, ConvStatus.ESCALATED):
            await self._after_close(ctx, it)
            return
        ctx.status = ConvStatus.IN_PROGRESS
        step = ctx.step
        if step == "CONFIRM_REATTEMPT":
            await self._confirm_reattempt(ctx, it)
        elif step == "CONFIRM_ADDRESS":
            await self._confirm_address(ctx, it)
        elif step == "CONFIRM_RTO":
            await self._confirm_rto(ctx, it)
        elif step == "CONFIRM_PREPAID":
            await self._confirm_prepaid(ctx, it)
        else:
            await self._open(ctx, it)

    async def _after_close(self, ctx: Ctx, it: nlu.Intent) -> None:
        if ctx.step == "POST_ADDRESS" and (it.ds.date or it.ds.slot) and ctx.policy.can("reattempt"):
            ctx.status = ConvStatus.IN_PROGRESS
            await self._collect_slot(ctx, it)
            return
        if ctx.status == ConvStatus.CLOSED and ctx.step == "CLOSED_ABUSE":
            ctx.status, ctx.step = ConvStatus.IN_PROGRESS, "OPENED"
            await self._open(ctx, it)
            return
        if ctx.status == ConvStatus.ESCALATED and ctx.step in ("ESCALATED", "NO_REPLY"):
            ctx.status, ctx.step, ctx.state["unclear"] = ConvStatus.IN_PROGRESS, "OPENED", 0
            await self._open(ctx, it)
            return
        if (it.yes or it.no) and not (it.ds.date or it.ds.slot) and ctx.state.get("final_msg"):
            ctx.replies.append(ctx.state["final_msg"])  # re-confirmation of an already-finished action
            return
        self.say(ctx, "already_done")
        ctx.state["needs_review"] = True
        self.ev(ctx, "POST_RESOLUTION_REQUEST", "AI", meta={"flag": "review"})

    # ------------------------------------------------------------------ generic open-ended handling
    async def _open(self, ctx: Ctx, it: nlu.Intent) -> None:
        t = nlu._norm(it.text)
        mentions_addr = nlu.has(t, ["address", "pata", "पता", "முகவரி", "pincode", "pin code", "पिनकोड", "பின்கோடு"])
        step = ctx.step
        if step == "ASK_LANDMARK" and await self._landmark_reply(ctx, it):
            return
        if step == "ASK_HOUSE" and not it.addr.signal and not it.ds.date and not it.yes and len(it.text) < 40 \
                and ctx.state.get("addr", {}).get("line1") and any(ch.isdigit() for ch in it.text):
            a = ctx.state["addr"]
            a["line1"] = f"{it.text.strip()}, {a['line1']}"
            await self._address_next(ctx)
            return
        if it.offtopic and not it.ds.slot and not it.wants_delivery and not it.refuse and not it.prepaid:
            await self._unclear(ctx, it, off_topic=True)
            return
        if it.discount:
            ctx.state["unclear"] = 0
            ctx.step = "OFFERED"
            self.say(ctx, "no_promise")
            self.ev(ctx, "NO_PROMISE_REPLY", "AI")
            self.record_outcome(ctx, "UNRESOLVED", confirmed=False, confidence=0.8)
            return
        if it.refuse and not (it.addr.signal and ctx.reason == "ADDRESS_ISSUE") and not it.ds.date:
            await self._propose_rto(ctx, it.did_not_order)
            return
        if it.prepaid:
            await self._propose_prepaid(ctx)
            return
        if it.addr.signal or it.only_pincode or (mentions_addr and (ctx.reason == "ADDRESS_ISSUE" or it.no or not it.ds.date)
                                                  and not it.ds.date):
            if ctx.policy.can("address") and (it.addr.signal or it.only_pincode or step.startswith("ASK_")):
                await self._collect_address(ctx, it)
                return
            if not ctx.policy.can("address"):
                await self._escalate(ctx, "unserviceable_brand", "address_not_allowed")
                return
        if it.ds.date or it.ds.slot or it.ds.bad_slot:
            if not ctx.policy.can("reattempt"):
                await self._escalate(ctx, "unserviceable_brand", "reattempt_not_allowed")
                return
            await self._collect_slot(ctx, it)
            return
        if (it.yes or it.wants_delivery) and step == "ASK_SLOT" and (ctx.state.get("slot") or {}).keys() & {"date", "slot"}:
            await self._collect_slot(ctx, it)       # "yes" with half a schedule known: ask only for the missing half
            return
        if it.yes or it.wants_delivery:
            ctx.state["unclear"] = 0
            if ctx.reason == "ADDRESS_ISSUE" or step == "ASK_ADDRESS":
                ctx.step = "ASK_ADDRESS"
                self.say(ctx, "ask_address")
            elif ctx.reason == "COD_NOT_READY" and not it.wants_delivery and not ctx.state.get("slot_hint"):
                ctx.state["slot_hint"] = True
                self.say(ctx, "open_cod")
            else:
                ctx.step = "ASK_SLOT"
                self.say(ctx, "ask_slot")
            return
        if it.no:
            if step in ("ASK_ADDRESS", "ASK_HOUSE", "ASK_LANDMARK"):
                ctx.step = "OFFERED"
                self.say(ctx, "no_change")
            else:
                await self._propose_rto(ctx, False)
            return
        await self._unclear(ctx, it, off_topic=it.offtopic)

    async def _unclear(self, ctx: Ctx, it: nlu.Intent, off_topic: bool = False) -> None:
        if not off_topic and not it.injection and self.cfg.llm_provider != "none":
            from .llm import classify_unclear
            label = await classify_unclear(it.text, ctx.reason)  # routes to a question/confirmation only
            self.ev(ctx, "LLM_FALLBACK_CLASSIFIED", "AI", meta={"label": label})
            if label == "reattempt" and ctx.policy.can("reattempt"):
                ctx.step = "ASK_SLOT"
                self.say(ctx, "ask_slot")
                return
            if label == "address" and ctx.policy.can("address"):
                ctx.step = "ASK_ADDRESS"
                self.say(ctx, "ask_address")
                return
            if label == "prepaid" and ctx.policy.can("prepaid"):
                await self._propose_prepaid(ctx)
                return
            if label == "return" and ctx.policy.can("rto"):
                await self._propose_rto(ctx, False)
                return
        n = ctx.state.get("unclear", 0) + 1
        ctx.state["unclear"] = n
        if n >= ctx.policy.max_unclear:
            await self._escalate(ctx, "escalate_unclear", "unclear_limit")
            return
        q = self._question(ctx)
        self.say(ctx, "redirect", q=q)
        if off_topic:
            self.record_outcome(ctx, "ABUSIVE_OR_OFF_TOPIC", confirmed=False, confidence=0.7)
            self.ev(ctx, "OFF_TOPIC_REDIRECTED", "AI")
        else:
            self.ev(ctx, "MESSAGE_UNCLEAR", "AI", meta={"count": n})

    def _question(self, ctx: Ctx) -> str:
        ol = ctx.ol
        if ctx.step in ("ASK_ADDRESS",) or (ctx.reason == "ADDRESS_ISSUE" and ctx.step == "OPENED"):
            return tpl.render("ask_address", ol)
        if ctx.step == "ASK_SLOT" or ctx.reason in ("CUSTOMER_NOT_REACHABLE", "FUTURE_DELIVERY_REQUESTED"):
            return tpl.render("ask_slot", ol, window=window_text(ist_today(), ol))
        return tpl.render("q_generic", ol)

    async def _escalate(self, ctx: Ctx, key: str, why: str) -> None:
        self.say(ctx, key)
        ctx.status, ctx.step = ConvStatus.ESCALATED, "ESCALATED"
        self.record_outcome(ctx, "HUMAN_ESCALATION", confirmed=False, confidence=0.5, review=True)
        self.ev(ctx, "ESCALATED_TO_HUMAN", "AI", meta={"why": why})

    # ------------------------------------------------------------------ STOP
    async def _opt_out(self, ctx: Ctx) -> None:
        first_time = ctx.status != ConvStatus.OPTED_OUT
        async with self.factory() as s:  # persist the opt-out locally first: outreach stops immediately
            try:
                s.add(CustomerOptOut(tenant_id=ctx.tenant_id, phone_hash=ctx.phone_hash, identity_hash=ctx.identity_hash, awb=ctx.awb))
                await s.commit()
            except IntegrityError:
                await s.rollback()
            c = await s.get(Conversation, ctx.conv_id)
            c.status, c.is_active = ConvStatus.OPTED_OUT, False
            await s.execute(update(Reminder).where(Reminder.conversation_id == ctx.conv_id,
                                                   Reminder.status == "SCHEDULED").values(status="CANCELLED", escalate_at=None))
            await s.commit()
        ctx.status, ctx.step, ctx.cancel_reminder = ConvStatus.OPTED_OUT, "STOPPED", True
        self.ev(ctx, "CUSTOMER_OPTED_OUT", "CUSTOMER", status="OPTED_OUT")
        if first_time:
            self.say(ctx, "stop_ack")
        res = await self.ops.execute(tenant_id=ctx.tenant_id, api_key=ctx.api_key, shipment_id=ctx.shipment_id,
                                     awb=ctx.awb, ndr_id=ctx.ndr_id, op_type="opt_out", payload={},
                                     conversation_id=ctx.conv_id)
        self.record_outcome(ctx, "STOP_REQUESTED", confirmed=True, verified=res.verified, confidence=0.99,
                            review=not res.verified, ops=[res.op_id])

    # ------------------------------------------------------------------ reattempt
    async def _collect_slot(self, ctx: Ctx, it: nlu.Intent) -> None:
        ctx.state["unclear"] = 0
        pend = ctx.state.setdefault("slot", {})
        today, now = ist_today(), ist_now()
        if it.ds.date:
            why = validate_date(it.ds.date, today)
            if why:
                ctx.step = "ASK_SLOT"
                pend.pop("date", None)
                self.say(ctx, "bad_date")
                return
            pend["date"] = it.ds.date.isoformat()
        if it.ds.slot:
            pend["slot"] = it.ds.slot
        elif it.ds.bad_slot:
            ctx.step = "ASK_SLOT"
            self.say(ctx, "bad_slot")
            return
        if not pend.get("date") and not pend.get("slot"):
            ctx.step = "ASK_SLOT"
            self.say(ctx, "ask_slot")
            return
        if not pend.get("date"):
            ctx.step = "ASK_SLOT"
            self.say(ctx, "ask_date", slot=tpl.slot_label(pend["slot"], ctx.ol))
            return
        d = datetime.fromisoformat(pend["date"]).date()
        if not pend.get("slot"):
            ctx.step = "ASK_SLOT"
            self.say(ctx, "ask_time", date=tpl.fmt_date(d, ctx.ol))
            return
        if slot_passed(d, pend["slot"], now):
            pend.pop("slot")
            ctx.step = "ASK_SLOT"
            self.say(ctx, "slot_passed")
            return
        ctx.step = "CONFIRM_REATTEMPT"
        self._say_confirm_reattempt(ctx)

    def _say_confirm_reattempt(self, ctx: Ctx) -> None:
        p = ctx.state["slot"]
        self.say(ctx, "confirm_reattempt", date=tpl.fmt_date(datetime.fromisoformat(p["date"]).date(), ctx.ol),
                 slot=tpl.slot_label(p["slot"], ctx.ol))

    async def _confirm_reattempt(self, ctx: Ctx, it: nlu.Intent) -> None:
        p = ctx.state.get("slot", {})
        changed = (it.ds.date and it.ds.date.isoformat() != p.get("date")) or (it.ds.slot and it.ds.slot != p.get("slot"))
        if changed or it.ds.bad_slot:
            await self._collect_slot(ctx, it)  # customer changed their mind / refined: re-validate + re-confirm
            return
        if it.discount:
            ctx.step = "OFFERED"
            self.say(ctx, "no_promise")
            return
        verdict = _yes_wins(it)
        if verdict is True and not it.refuse:
            ctx.state["unclear"] = 0
            res = await self.ops.execute(
                tenant_id=ctx.tenant_id, api_key=ctx.api_key, shipment_id=ctx.shipment_id, awb=ctx.awb, ndr_id=ctx.ndr_id,
                op_type="reattempt", payload={"date": p["date"], "slot": p["slot"], "note": "Customer-confirmed via chat"},
                conversation_id=ctx.conv_id)
            slot = {"date": p["date"], "time_window": p["slot"].upper()}
            if res.status == OpStatus.CONFIRMED:
                d = datetime.fromisoformat(p["date"]).date()
                txt = self.say(ctx, "done_reattempt", date=tpl.fmt_date(d, ctx.ol), slot=tpl.slot_label(p["slot"], ctx.ol))
                ctx.state["final_msg"] = txt
                ctx.status, ctx.step = ConvStatus.RESOLVED, "DONE"
                self.record_outcome(ctx, "RESCHEDULE_REQUESTED", confirmed=True, verified=True, confidence=0.95,
                                    slot=slot, ops=[res.op_id])
            elif res.status == OpStatus.FAILED:
                ctx.state.pop("slot", None)
                ctx.step = "ASK_SLOT"
                self.say(ctx, "reattempt_rejected")
                self.ev(ctx, "REATTEMPT_REJECTED_BY_TMS", "TMS", success=False, meta={"code": res.error_code})
            else:
                self._write_pending(ctx, "RESCHEDULE_REQUESTED", res.op_id, slot=slot)
        elif verdict is False:
            if it.refuse and not it.no:
                await self._propose_rto(ctx, it.did_not_order)
            else:
                ctx.state.pop("slot", None)
                ctx.step = "OFFERED"
                self.say(ctx, "no_change")
                self.ev(ctx, "CUSTOMER_DECLINED_CONFIRMATION", "CUSTOMER", meta={"for": "reattempt"})
        else:
            await self._unclear_confirm(ctx, it)

    async def _unclear_confirm(self, ctx: Ctx, it: nlu.Intent) -> None:
        n = ctx.state.get("unclear", 0) + 1
        ctx.state["unclear"] = n
        if n >= ctx.policy.max_unclear:
            await self._escalate(ctx, "escalate_unclear", "unclear_limit")
            return
        if ctx.step == "CONFIRM_REATTEMPT":
            self._say_confirm_reattempt(ctx)
        elif ctx.step == "CONFIRM_ADDRESS":
            self._say_confirm_address(ctx)
        elif ctx.step == "CONFIRM_RTO":
            self.say(ctx, "confirm_rto_not_ordered" if ctx.state.get("rto_kind") == "not_ordered" else "confirm_rto_refused")
        else:
            self.say(ctx, "confirm_prepaid")

    def _write_pending(self, ctx: Ctx, outcome: str, op_id: str, **kw) -> None:
        self.say(ctx, "write_pending")
        ctx.status, ctx.step = ConvStatus.ESCALATED, "WRITE_PENDING"
        ctx.state["pending_op"] = {"id": op_id, "outcome": outcome, "kw": kw}
        self.record_outcome(ctx, outcome, confirmed=True, verified=False, confidence=0.9, review=True, ops=[op_id], **kw)
        self.ev(ctx, "WRITE_NOT_VERIFIED_ESCALATED", "SYSTEM", success=False)

    # ------------------------------------------------------------------ address
    async def _landmark_reply(self, ctx: Ctx, it: nlu.Intent) -> bool:
        a = ctx.state.setdefault("addr", {})
        if it.no_landmark or (it.yes and len(it.text.split()) <= 4 and not any(c.isdigit() for c in it.text)):
            a["landmark_skipped"] = True    # "haan sahi" answers the question; it is not a landmark
        elif it.addr.landmark:
            a["landmark"] = it.addr.landmark
        elif it.only_pincode or it.addr.pincode or it.addr.bad_pincode:
            return False
        else:
            lm = nlu._clean(it.text)
            if not lm or len(lm) > 80:
                return False
            a["landmark"] = lm
        await self._address_next(ctx)
        return True

    async def _collect_address(self, ctx: Ctx, it: nlu.Intent) -> None:
        ctx.state["unclear"] = 0
        a = ctx.state.setdefault("addr", {})
        p = it.addr
        pin, bad = p.pincode, p.bad_pincode
        if it.only_pincode:
            pin, bad = (it.only_pincode, None) if len(it.only_pincode) == 6 and it.only_pincode[0] != "0" else (None, it.only_pincode)
        if p.line1 and not it.only_pincode and (not a.get("line1") or nlu.has_house_number(p.line1)):
            a["line1"] = p.line1
        if p.landmark and not it.only_pincode:
            a["landmark"] = p.landmark
        if bad:
            a.pop("pincode", None)
            ctx.step = "ASK_ADDRESS"
            self.say(ctx, "bad_pincode_format", pin=bad)
            self.ev(ctx, "PINCODE_REJECTED_FORMAT", "AI", success=False)
            return
        if pin:
            a["pincode"] = pin
            a.pop("pin_checked", None)
        await self._address_next(ctx)

    async def _address_next(self, ctx: Ctx) -> None:
        a = ctx.state.setdefault("addr", {})
        if not a.get("line1"):
            ctx.step = "ASK_ADDRESS"
            self.say(ctx, "ask_address")
            return
        if not nlu.has_house_number(a["line1"]):
            ctx.step = "ASK_HOUSE"
            self.say(ctx, "ask_house")
            return
        if not a.get("pincode"):
            ctx.step = "ASK_ADDRESS"
            self.say(ctx, "ask_pincode")
            return
        if not a.get("landmark") and not a.get("landmark_skipped") and not a.get("landmark_asked"):
            a["landmark_asked"] = True
            ctx.step = "ASK_LANDMARK"
            self.say(ctx, "ask_landmark")
            return
        if a.get("pin_checked") != a["pincode"]:  # Bonus: real serviceability check before any write
            try:
                r = await client_for(ctx.api_key).pincode(a["pincode"])
            except (TMSUnavailable, TMSError):
                self.ev(ctx, "PINCODE_CHECK_UNAVAILABLE", "TMS", success=False)
                await self._escalate(ctx, "pincode_check_failed", "pincode_check_failed")
                return
            ok = bool(r.get("valid") and r.get("serviceable"))
            self.ev(ctx, "PINCODE_CHECKED", "TMS", success=ok, meta={"serviceable": ok})
            if not ok:
                bad = a.pop("pincode")
                ctx.step = "ASK_ADDRESS"
                self.say(ctx, "pincode_unserviceable", pin=bad)
                return
            a["pin_checked"] = a["pincode"]
        ctx.step = "CONFIRM_ADDRESS"
        self._say_confirm_address(ctx)

    def _addr_text(self, ctx: Ctx) -> str:
        a = ctx.state["addr"]
        lm = f" (near {a['landmark']})" if a.get("landmark") else ""
        return f"{a['line1']}{lm}, {ctx.city} - {a['pincode']}"

    def _say_confirm_address(self, ctx: Ctx) -> None:
        self.say(ctx, "confirm_address", addr=self._addr_text(ctx))

    async def _confirm_address(self, ctx: Ctx, it: nlu.Intent) -> None:
        a = ctx.state.get("addr", {})
        if it.addr.signal or it.only_pincode:
            await self._collect_address(ctx, it)  # correction while confirming
            return
        verdict = _yes_wins(it)
        if verdict is True:
            ctx.state["unclear"] = 0
            payload = {"line1": a["line1"], "landmark": a.get("landmark") or "", "city": ctx.city, "pincode": a["pincode"]}
            res = await self.ops.execute(tenant_id=ctx.tenant_id, api_key=ctx.api_key, shipment_id=ctx.shipment_id,
                                         awb=ctx.awb, ndr_id=ctx.ndr_id, op_type="address", payload=payload,
                                         conversation_id=ctx.conv_id)
            if res.status == OpStatus.CONFIRMED:
                txt = self.say(ctx, "done_address")
                ctx.state["final_msg"] = txt
                ctx.new_address = {"line1": a["line1"], "landmark": a.get("landmark") or "", "city": ctx.city,
                                   "pincode": a["pincode"]}
                ctx.status, ctx.step = ConvStatus.RESOLVED, "POST_ADDRESS"
                self.record_outcome(ctx, "ADDRESS_CORRECTION_REQUESTED", confirmed=True, verified=True, confidence=0.95,
                                    address=payload, ops=[res.op_id])
            elif res.status == OpStatus.FAILED:
                a.pop("pincode", None)
                ctx.step = "ASK_ADDRESS"
                self.say(ctx, "pincode_unserviceable", pin=payload["pincode"])
                self.ev(ctx, "ADDRESS_REJECTED_BY_TMS", "TMS", success=False, meta={"code": res.error_code})
            else:
                self._write_pending(ctx, "ADDRESS_CORRECTION_REQUESTED", res.op_id, address=payload)
        elif verdict is False:
            ctx.state["addr"] = {k: v for k, v in a.items() if k in ("landmark_asked",)}
            ctx.step = "ASK_ADDRESS"
            self.say(ctx, "ask_address")
        else:
            await self._unclear_confirm(ctx, it)

    # ------------------------------------------------------------------ RTO / refusal
    async def _propose_rto(self, ctx: Ctx, not_ordered: bool) -> None:
        if not ctx.policy.can("rto") or (not_ordered and ctx.policy.escalate_not_ordered):
            await self._escalate(ctx, "unserviceable_brand", "rto_policy")
            self.record_outcome(ctx, "CUSTOMER_DID_NOT_ORDER" if not_ordered else "CUSTOMER_REFUSED",
                                confirmed=False, confidence=0.8, review=True)
            return
        ctx.state["unclear"] = 0
        ctx.state["rto_kind"] = "not_ordered" if not_ordered else "refused"
        ctx.step = "CONFIRM_RTO"
        self.say(ctx, "confirm_rto_not_ordered" if not_ordered else "confirm_rto_refused")

    async def _confirm_rto(self, ctx: Ctx, it: nlu.Intent) -> None:
        if it.ds.date or it.ds.slot:  # customer changed their mind -> reschedule instead
            ctx.state.pop("rto_kind", None)
            await self._collect_slot(ctx, it)
            return
        if it.discount:
            ctx.step = "OFFERED"
            self.say(ctx, "no_promise")
            return
        verdict = _yes_wins(it)
        kind = ctx.state.get("rto_kind", "refused")
        if verdict is True or (verdict is None and it.refuse):
            res = await self.ops.execute(tenant_id=ctx.tenant_id, api_key=ctx.api_key, shipment_id=ctx.shipment_id,
                                         awb=ctx.awb, ndr_id=ctx.ndr_id, op_type="rto",
                                         payload={"reason": "customer_did_not_order" if kind == "not_ordered" else "customer_refused"},
                                         conversation_id=ctx.conv_id)
            outcome = "CUSTOMER_DID_NOT_ORDER" if kind == "not_ordered" else "CUSTOMER_REFUSED"
            if res.status == OpStatus.CONFIRMED:
                txt = self.say(ctx, "done_rto")
                ctx.state["final_msg"] = txt
                ctx.status, ctx.step = ConvStatus.RESOLVED, "DONE"
                self.record_outcome(ctx, outcome, confirmed=True, verified=True, confidence=0.95, ops=[res.op_id])
            else:
                self._write_pending(ctx, outcome, res.op_id)
        elif verdict is False:
            ctx.step = "ASK_SLOT"
            ctx.state.pop("rto_kind", None)
            self.say(ctx, "ask_slot")
        else:
            await self._unclear_confirm(ctx, it)

    # ------------------------------------------------------------------ prepaid
    async def _propose_prepaid(self, ctx: Ctx) -> None:
        if not ctx.policy.can("prepaid") or ctx.policy.escalate_prepaid:
            await self._escalate(ctx, "prepaid_unavailable", "prepaid_via_human")
            self.record_outcome(ctx, "PREPAID_INTEREST", confirmed=False, confidence=0.8, review=True, prepaid=True)
            return
        ctx.state["unclear"] = 0
        ctx.step = "CONFIRM_PREPAID"
        self.say(ctx, "confirm_prepaid")

    async def _confirm_prepaid(self, ctx: Ctx, it: nlu.Intent) -> None:
        if it.ds.date or it.ds.slot:
            await self._collect_slot(ctx, it)
            return
        verdict = _yes_wins(it)
        if verdict is True:
            res = await self.ops.execute(tenant_id=ctx.tenant_id, api_key=ctx.api_key, shipment_id=ctx.shipment_id,
                                         awb=ctx.awb, ndr_id=ctx.ndr_id, op_type="prepaid", payload={"mode": "prepaid"},
                                         conversation_id=ctx.conv_id)
            if res.status == OpStatus.CONFIRMED:
                txt = self.say(ctx, "done_prepaid")
                ctx.state["final_msg"] = txt
                ctx.status, ctx.step = ConvStatus.RESOLVED, "DONE"
                self.record_outcome(ctx, "PREPAID_INTEREST", confirmed=True, verified=True, confidence=0.95, prepaid=True,
                                    ops=[res.op_id])
            else:
                self._write_pending(ctx, "PREPAID_INTEREST", res.op_id, prepaid=True)
        elif verdict is False:
            ctx.step = "OFFERED"
            self.say(ctx, "no_change")
        else:
            await self._unclear_confirm(ctx, it)

    # ================================================================= human takeover
    async def takeover(self, conv_id: str, operator: str) -> Ctx:
        async with self.lock(conv_id):
            ctx = await self.load(conv_id)
            if ctx is None:
                raise KeyError(conv_id)
            if ctx.status == ConvStatus.OPTED_OUT:
                raise PermissionError("customer opted out")
            if ctx.status != ConvStatus.HUMAN_HANDOFF:
                ctx.state["resume"] = {"status": ctx.status.value, "step": ctx.step}
                ctx.status = ConvStatus.HUMAN_HANDOFF
            ctx.state.pop("last_in", None)
            self.ev(ctx, "HUMAN_TAKEOVER", f"OPERATOR:{operator}", status="HUMAN_HANDOFF")
            ctx.cancel_reminder = True
            await self.persist(ctx, None)
            async with self.factory() as s:
                from .models import OperatorAction
                c = await s.get(Conversation, conv_id)
                c.assigned_operator = operator
                s.add(OperatorAction(conversation_id=conv_id, operator=operator, action="TAKEOVER"))
                await s.commit()
            return ctx

    async def operator_message(self, conv_id: str, operator: str, text: str) -> None:
        async with self.lock(conv_id):
            ctx = await self.load(conv_id)
            if ctx is None:
                raise KeyError(conv_id)
            if ctx.status == ConvStatus.OPTED_OUT:
                raise PermissionError("customer opted out; messaging is blocked")
            if ctx.status != ConvStatus.HUMAN_HANDOFF:
                raise ValueError("take over the conversation before sending a manual message")
            ctx.replies.append(text)
            self.ev(ctx, "HUMAN_MESSAGE_SENT", f"OPERATOR:{operator}", meta={"chars": len(text)})
            await self.persist(ctx, None, reply_sender="HUMAN")
            async with self.factory() as s:
                from .models import OperatorAction
                s.add(OperatorAction(conversation_id=conv_id, operator=operator, action="MESSAGE"))
                await s.commit()

    async def resume(self, conv_id: str, operator: str) -> None:
        async with self.lock(conv_id):
            ctx = await self.load(conv_id)
            if ctx is None:
                raise KeyError(conv_id)
            if ctx.status != ConvStatus.HUMAN_HANDOFF:
                raise ValueError("conversation is not in human handoff")
            ctx.state.pop("last_in", None)
            r = ctx.state.pop("resume", {"status": "IN_PROGRESS", "step": "OPENED"})
            ctx.status = ConvStatus(r["status"]) if r["status"] != "HUMAN_HANDOFF" else ConvStatus.IN_PROGRESS
            ctx.step = r["step"]
            self.ev(ctx, "AUTOMATION_RESUMED", f"OPERATOR:{operator}")
            await self.persist(ctx, None)
            async with self.factory() as s:
                from .models import OperatorAction
                c = await s.get(Conversation, conv_id)
                c.assigned_operator = None
                s.add(OperatorAction(conversation_id=conv_id, operator=operator, action="RESUME"))
                await s.commit()

    async def close_case(self, conv_id: str, operator: str, note: str = "") -> None:
        """Operator marks an unresolved conversation as handled/closed. Audited; never counts as a rescue."""
        async with self.lock(conv_id):
            ctx = await self.load(conv_id)
            if ctx is None:
                raise KeyError(conv_id)
            if ctx.status not in (ConvStatus.ESCALATED, ConvStatus.HUMAN_HANDOFF, ConvStatus.AWAITING_CUSTOMER):
                raise ValueError("only escalated, handed-off or waiting conversations can be closed")
            ctx.state.pop("resume", None)
            ctx.state.pop("last_in", None)
            ctx.status, ctx.step = ConvStatus.CLOSED, "CLOSED_BY_OPERATOR"
            ctx.cancel_reminder = True
            self.ev(ctx, "CASE_CLOSED_BY_OPERATOR", f"OPERATOR:{operator}", status="CLOSED", meta={"note": note[:200]} if note else {})
            await self.persist(ctx, None)
            async with self.factory() as s:
                from .models import OperatorAction
                c = await s.get(Conversation, conv_id)
                c.assigned_operator = None
                s.add(OperatorAction(conversation_id=conv_id, operator=operator, action="CLOSE"))
                await s.commit()
