"""Metrics derived from stored records only (nothing hardcoded)."""
from collections import Counter, defaultdict

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .config import get_settings
from .models import (ConvStatus, Conversation, Message, OpStatus, Shipment, StructuredOutcome, TMSOperation)

RESCUE_OUTCOMES = {"RESCHEDULE_REQUESTED", "ADDRESS_CORRECTION_REQUESTED", "PREPAID_INTEREST"}


def _pct(a, b):
    return round(100 * a / b, 1) if b else None


async def compute(s: AsyncSession, tenant_ids: list[str] | None) -> dict:
    q_sh = select(Shipment)
    q_c = select(Conversation)
    if tenant_ids:
        q_sh, q_c = q_sh.where(Shipment.tenant_id.in_(tenant_ids)), q_c.where(Conversation.tenant_id.in_(tenant_ids))
    ships = (await s.execute(q_sh)).scalars().all()
    convs = (await s.execute(q_c)).scalars().all()
    conv_ids = [c.id for c in convs]
    ops = (await s.execute(select(TMSOperation).where(TMSOperation.conversation_id.in_(conv_ids)))).scalars().all() if conv_ids else []
    inbound = set()
    if conv_ids:
        inbound = {r[0] for r in (await s.execute(select(Message.conversation_id).where(
            Message.direction == "INBOUND", Message.conversation_id.in_(conv_ids))))}
    verified = {o.conversation_id for o in ops if o.status == OpStatus.CONFIRMED and o.verified_at and o.op_type in ("reattempt", "address", "prepaid")}
    contacted = [c for c in convs if c.status != ConvStatus.OPTED_OUT or c.id in inbound]
    responded = [c for c in contacted if c.id in inbound]
    resolved = [c for c in convs if c.status == ConvStatus.RESOLVED]
    rescued = [c for c in resolved if c.outcome in RESCUE_OUTCOMES and c.id in verified]
    handoff = [c for c in convs if c.status == ConvStatus.HUMAN_HANDOFF or c.assigned_operator]
    ship_by_id = {x.id: x for x in ships}
    times = [(c.resolved_at - c.created_at).total_seconds() for c in resolved if c.resolved_at]
    w_ok = [o for o in ops if o.status == OpStatus.CONFIRMED]
    cfg = get_settings()
    msgs = 0
    if conv_ids:
        msgs = len((await s.execute(select(Message.id).where(Message.conversation_id.in_(conv_ids), Message.direction == "OUTBOUND"))).all())
    cost = len(contacted) * cfg.cost_per_conversation_inr + msgs * cfg.cost_per_message_inr
    open_status = Counter(c.status.value for c in convs)

    def breakdown(keyfn):
        d = defaultdict(lambda: {"conversations": 0, "responded": 0, "resolved": 0, "rescued": 0})
        for c in contacted:
            k = keyfn(c)
            d[k]["conversations"] += 1
            d[k]["responded"] += c.id in inbound
            d[k]["resolved"] += c.status == ConvStatus.RESOLVED
            d[k]["rescued"] += c in rescued
        return [{"key": k, **v} for k, v in sorted(d.items())]

    wb = Counter(o.status.value for o in ops)
    return {
        "ndr_events": len(ships),
        "contacted": len(contacted), "responded": len(responded), "resolved": len(resolved),
        "tms_writes_confirmed": len(w_ok), "rescued": len(rescued),
        "delivery_completed": None,  # not observable through the TMS API (no delivered status/endpoint)
        "response_rate_pct": _pct(len(responded), len(contacted)),
        "resolution_rate_pct": _pct(len(resolved), len(contacted)),
        "rescue_rate_pct": _pct(len(rescued), len(contacted)),
        "pending_conversations": sum(open_status.get(k, 0) for k in ("AWAITING_CUSTOMER", "IN_PROGRESS")),
        "human_escalations": open_status.get("ESCALATED", 0), "human_handoff_active": open_status.get("HUMAN_HANDOFF", 0),
        "human_takeover_rate_pct": _pct(len(handoff), len(contacted)),
        "avg_resolution_seconds": round(sum(times) / len(times), 1) if times else None,
        "writeback_success_pct": _pct(len(w_ok), len([o for o in ops if o.op_type != "opt_out"] or ops)) if ops else None,
        "writeback_status": dict(wb),
        "cost_inr_total": round(cost, 2),
        "cost_per_rescued_inr": round(cost / len(rescued), 2) if rescued else None,
        "conversation_status": dict(open_status),
        "by_reason": breakdown(lambda c: ship_by_id[c.shipment_id].reason_code if c.shipment_id in ship_by_id else "?"),
        "by_language": breakdown(lambda c: c.language),
        "outcomes": dict(Counter(c.outcome or "NONE" for c in convs)),
        "sources": dict(Counter(x.source for x in ships)),
        "origins": dict(Counter(c.origin for c in convs)),
    }
