"""Background workers: reminder scheduler, operation recovery, optional periodic sync. All state is in the DB,
so a restart simply resumes."""
import asyncio
import logging
from datetime import timedelta

from sqlalchemy import select, update

from .agent import Ctx, ConversationService
from .config import get_settings
from .models import ConvStatus, Conversation, OpStatus, Reminder, Tenant, TMSOperation
from .pii import decrypt_str
from .policy import BrandPolicy
from .timeutil import utcnow

log = logging.getLogger("worker")


class Workers:
    def __init__(self, factory, svc: ConversationService, ops, intake):
        self.factory, self.svc, self.ops, self.intake = factory, svc, ops, intake
        self.tasks: list[asyncio.Task] = []
        self.heartbeat: dict[str, str] = {}

    def start(self) -> None:
        self.tasks = [asyncio.create_task(self._loop("reminders", 10, self.run_reminders)),
                      asyncio.create_task(self._loop("recovery", 30, self.recover)),
                      asyncio.create_task(self._loop("sync", max(get_settings().sync_interval_s, 30), self.periodic_sync))]

    async def stop(self) -> None:
        for t in self.tasks:
            t.cancel()

    async def _loop(self, name: str, every: int, fn) -> None:
        await asyncio.sleep(2)
        while True:
            try:
                await fn()
                self.heartbeat[name] = utcnow().isoformat()
            except asyncio.CancelledError:
                raise
            except Exception:
                log.exception("worker %s failed", name)
            await asyncio.sleep(every)

    async def _key(self, tenant_id: str) -> str:
        async with self.factory() as s:
            t = await s.get(Tenant, tenant_id)
            return decrypt_str(t.enc_api_key)

    async def periodic_sync(self) -> None:
        st = get_settings()
        if st.tms_api_key and st.auto_outreach:
            await self.intake.sync(st.tms_api_key, max_pages=2)  # incremental top-of-feed poll

    async def recover(self) -> None:
        await self.ops.recover(self._key)
        await self._finalize_pending()

    async def _finalize_pending(self) -> None:
        """Conversations parked at WRITE_PENDING: if the TMS operation was later confirmed, tell the customer."""
        async with self.factory() as s:
            ids = [c.id for c in (await s.execute(select(Conversation).where(Conversation.step == "WRITE_PENDING"))).scalars()]
        for cid in ids:
            async with self.svc.lock(cid):
                ctx = await self.svc.load(cid)
                p = ctx.state.get("pending_op")
                if not p:
                    continue
                async with self.factory() as s:
                    op = await s.get(TMSOperation, p["id"])
                if op.status != OpStatus.CONFIRMED:
                    continue
                key = {"RESCHEDULE_REQUESTED": "done_reattempt", "ADDRESS_CORRECTION_REQUESTED": "done_address",
                       "PREPAID_INTEREST": "done_prepaid"}.get(p["outcome"], "done_rto")
                from . import templates as tpl
                kw = {}
                if key == "done_reattempt":
                    from datetime import datetime
                    kw = dict(date=tpl.fmt_date(datetime.fromisoformat(op.payload["date"]).date(), ctx.ol),
                              slot=tpl.slot_label(op.payload["slot"], ctx.ol))
                self.svc.say(ctx, key, **kw)
                ctx.status, ctx.step = ConvStatus.RESOLVED, "DONE"
                ctx.state.pop("pending_op", None)
                self.svc.record_outcome(ctx, p["outcome"], confirmed=True, verified=True, confidence=0.95, ops=[op.id],
                                        **{k: v for k, v in p.get("kw", {}).items() if k in ("slot", "address", "prepaid")})
                self.svc.ev(ctx, "WRITE_CONFIRMED_AFTER_RECOVERY", "SYSTEM", success=True)
                await self.svc.persist(ctx, None)

    async def run_reminders(self) -> dict:
        """Exactly one reminder per conversation (unique row), then escalate to ops if still silent."""
        sent = escalated = 0
        now = utcnow()
        async with self.factory() as s:
            due = (await s.execute(select(Reminder).where(Reminder.status == "SCHEDULED", Reminder.due_at <= now))).scalars().all()
            esc = (await s.execute(select(Reminder).where(Reminder.status == "SENT", Reminder.escalated_at.is_(None),
                                                          Reminder.escalate_at.is_not(None), Reminder.escalate_at <= now))).scalars().all()
            due_ids, esc_ids = [(r.id, r.conversation_id) for r in due], [(r.id, r.conversation_id) for r in esc]
        for rid, cid in due_ids:
            async with self.svc.lock(cid):
                async with self.factory() as s:
                    c = await s.get(Conversation, cid)
                    ok = c.last_customer_at is None and c.status == ConvStatus.AWAITING_CUSTOMER  # not resolved / stopped / human
                    if not ok:
                        await s.execute(update(Reminder).where(Reminder.id == rid, Reminder.status == "SCHEDULED").values(status="CANCELLED"))
                        await s.commit()
                        continue
                    ctx_delay = BrandPolicy.from_config(c.shipment.brand, None).reminder_delay_s or get_settings().reminder_delay_s
                    # Atomic claim: a single conditional UPDATE, so two backend instances (or a retried tick) can never both send it.
                    claim = await s.execute(update(Reminder).where(Reminder.id == rid, Reminder.status == "SCHEDULED")
                                            .values(status="SENT", sent_at=now, escalate_at=now + timedelta(seconds=ctx_delay)))
                    await s.commit()
                    if claim.rowcount != 1:
                        continue
                ctx = await self.svc.load(cid)
                self.svc.say(ctx, "reminder")
                self.svc.ev(ctx, "REMINDER_SENT", "SYSTEM")
                await self.svc.persist(ctx, None, kind="reminder")
                sent += 1
        for rid, cid in esc_ids:
            async with self.svc.lock(cid):
                async with self.factory() as s:
                    c = await s.get(Conversation, cid)
                    if c.last_customer_at is not None or c.status != ConvStatus.AWAITING_CUSTOMER:
                        await s.execute(update(Reminder).where(Reminder.id == rid).values(escalate_at=None))
                        await s.commit()
                        continue
                    claim = await s.execute(update(Reminder).where(Reminder.id == rid, Reminder.escalated_at.is_(None)).values(escalated_at=now))
                    await s.commit()
                    if claim.rowcount != 1:
                        continue
                ctx = await self.svc.load(cid)
                ctx.status, ctx.step = ConvStatus.ESCALATED, "NO_REPLY"
                self.svc.record_outcome(ctx, "UNREACHABLE", confirmed=False, confidence=0.9, review=True)
                self.svc.ev(ctx, "NO_REPLY_HANDED_TO_OPS", "SYSTEM", status="ESCALATED")
                await self.svc.persist(ctx, None)
                escalated += 1
        return {"reminders_sent": sent, "escalated": escalated}
