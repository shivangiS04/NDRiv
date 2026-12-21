"""NDR ingestion (poll + webhook), tenant handling and conversation start."""
import logging
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from .agent import ConversationService
from .config import get_settings
from .models import (Brand, ConvStatus, Conversation, CustomerOptOut, Message, NDREvent, Reminder, Shipment, Tenant)
from .pii import decrypt_str, encrypt_json, encrypt_str, hash_value, mask_name, mask_phone, normalize_phone
from .policy import DEFAULT_BRAND_CONFIG, BrandPolicy
from .timeline import add_event
from .timeutil import utcnow
from .tms.client import TMSAuthError, TMSError, TMSUnavailable
from .tms.registry import client_for

log = logging.getLogger("intake")


class NotFound(Exception):
    pass


async def ensure_tenant(s: AsyncSession, api_key: str, name: str = "tenant") -> Tenant:
    h = hash_value(api_key)
    t = (await s.execute(select(Tenant).where(Tenant.key_hash == h))).scalar_one_or_none()
    if t:
        return t
    t = Tenant(key_hash=h, enc_api_key=encrypt_str(api_key), name=name)
    s.add(t)
    try:
        await s.commit()
    except IntegrityError:
        await s.rollback()
        t = (await s.execute(select(Tenant).where(Tenant.key_hash == h))).scalar_one()
    return t


async def ensure_brand(s: AsyncSession, tenant_id: str, name: str) -> Brand:
    b = (await s.execute(select(Brand).where(Brand.tenant_id == tenant_id, Brand.name == name))).scalar_one_or_none()
    if not b:
        b = Brand(tenant_id=tenant_id, name=name, config=dict(DEFAULT_BRAND_CONFIG))
        s.add(b)
        try:
            await s.flush()
        except IntegrityError:
            await s.rollback()
            b = (await s.execute(select(Brand).where(Brand.tenant_id == tenant_id, Brand.name == name))).scalar_one()
    return b


def _dt(v: str | None) -> datetime | None:
    try:
        return datetime.fromisoformat(v.replace("Z", "+00:00")) if v else None
    except Exception:
        return None


def validate_ndr(raw: dict) -> dict:
    for k in ("ndr_id", "awb", "reason_code", "customer", "address"):
        if k not in raw:
            raise ValueError(f"missing field {k}")
    return raw


async def upsert_ndr(s: AsyncSession, tenant: Tenant, raw: dict, via: str = "poll",
                     source: str = "sandbox_live") -> tuple[Shipment, bool]:
    """Idempotent: same (tenant, ndr_id) never creates a second shipment/event. Returns (shipment, created)."""
    validate_ndr(raw)
    tid = tenant.id
    ex = (await s.execute(select(NDREvent).where(NDREvent.tenant_id == tid, NDREvent.ndr_id == raw["ndr_id"]))
          ).scalar_one_or_none()
    if ex:
        return await s.get(Shipment, ex.shipment_id), False
    ex_sh = (await s.execute(select(Shipment).where(Shipment.tenant_id == tid, Shipment.awb == raw["awb"]))
             ).scalar_one_or_none()
    cust, addr = raw["customer"], raw["address"]
    if ex_sh:  # a new NDR event for a known AWB (e.g. second attempt failed)
        sh = ex_sh
        sh.ndr_id, sh.reason_code = raw["ndr_id"], raw["reason_code"]
        sh.courier_remark, sh.attempt_no = raw.get("courier_remark", ""), raw.get("attempt_no", 1)
        created = False
    else:
        await ensure_brand(s, tid, raw.get("brand", "unknown"))
        brand_name = raw.get("brand", "unknown")
        sh = Shipment(
            tenant_id=tid, awb=raw["awb"], ndr_id=raw["ndr_id"], brand=raw.get("brand", "unknown"),
            reason_code=raw["reason_code"], courier_remark=raw.get("courier_remark", ""), attempt_no=raw.get("attempt_no", 1),
            attempted_at=_dt(raw.get("attempted_at")), payment_mode=raw.get("payment_mode", "COD"),
            cod_amount=raw.get("cod_amount", 0), preferred_language=cust.get("preferred_language"),
            city=addr.get("city", ""), pincode=addr.get("pincode", ""),
            pii_enc=encrypt_json({"name": cust.get("name"), "phone": cust.get("phone"), "address": addr,
                                  "items": raw.get("items", [])}),
            name_masked=mask_name(cust.get("name", "")), phone_masked=mask_phone(cust.get("phone", "")),
            phone_hash=hash_value(normalize_phone(cust.get("phone", ""))),
            identity_hash=hash_value(normalize_phone(cust.get("phone", "")) + "|" + (cust.get("name") or "").strip().lower()),
            source=source)
        s.add(sh)
        try:
            await s.flush()
        except IntegrityError:  # concurrent creation of the same AWB: the winner owns it
            await s.rollback()
            win = (await s.execute(select(Shipment).where(Shipment.tenant_id == tid, Shipment.awb == raw["awb"]))).scalar_one()
            return win, False
        created = True
    s.add(NDREvent(tenant_id=tid, ndr_id=raw["ndr_id"], shipment_id=sh.id, via=via))
    add_event(s, tenant_id=tid, shipment_id=sh.id, awb=sh.awb, event_type="NDR_RECEIVED", actor="SYSTEM",
              status=raw["reason_code"], meta={"via": via, "attempt_no": sh.attempt_no})
    add_event(s, tenant_id=tid, shipment_id=sh.id, awb=sh.awb, event_type="FAILURE_CLASSIFIED", actor="AI",
              status=raw["reason_code"], meta={"remark": sh.courier_remark})
    try:
        await s.commit()
    except IntegrityError:  # concurrent duplicate event
        await s.rollback()
        ex = (await s.execute(select(NDREvent).where(NDREvent.tenant_id == tid,
                                                      NDREvent.ndr_id == raw["ndr_id"]))).scalar_one()
        return await s.get(Shipment, ex.shipment_id), False
    return sh, created


class Intake:
    def __init__(self, factory: async_sessionmaker[AsyncSession], svc: ConversationService):
        self.factory, self.svc = factory, svc
        self.sync_status: dict[str, dict] = {}

    async def start_conversation(self, api_key: str, awb: str, origin: str = "eval_api") -> tuple[str, list[str], bool]:
        """Create or resume the conversation for an AWB. Returns (conversation_id, opening messages, created)."""
        client = client_for(api_key)
        async with self.factory() as s:
            tenant = await ensure_tenant(s, api_key)
            sh = (await s.execute(select(Shipment).where(Shipment.tenant_id == tenant.id, Shipment.awb == awb))).scalar_one_or_none()
        raw = None
        try:
            for status in ("open", "closed"):
                rows = await client.list_ndr(awb=awb, status=status) if status == "open" else \
                    (await client.get("/v1/ndr", {"awb": awb, "status": "closed", "page": 1, "per_page": 50})).get("data", [])
                rows = [r for r in rows if r.get("awb") == awb]
                if rows:
                    raw = rows[0]
                    break
        except TMSAuthError:
            raise
        except (TMSUnavailable, TMSError):
            if not sh:
                raise
        if raw is None and sh is None:
            raise NotFound(awb)
        async with self.factory() as s:
            tenant = await ensure_tenant(s, api_key)
            tenant_id = tenant.id
            if raw is not None:
                sh, _ = await upsert_ndr(s, tenant, raw, via="eval" if origin == "eval_api" else "poll")
            sh_id, sh_ndr, sh_brand, sh_phone, sh_ident = sh.id, sh.ndr_id, sh.brand, sh.phone_hash, sh.identity_hash
            sh_pref, sh_awb = sh.preferred_language, sh.awb
            conv = (await s.execute(select(Conversation).where(Conversation.shipment_id == sh.id,
                                                               Conversation.is_active == True))).scalars().first()  # noqa: E712
            if not conv:  # also resume a finished conversation rather than start a second one for the same NDR
                conv = (await s.execute(select(Conversation).where(Conversation.shipment_id == sh.id)
                                        .order_by(Conversation.created_at.desc()))).scalars().first()
                if conv and conv.state.get("ndr_id", sh.ndr_id) != sh.ndr_id:
                    conv = None
            if conv:
                first = (await s.execute(select(Message).where(Message.conversation_id == conv.id, Message.direction == "OUTBOUND")
                                         .order_by(Message.seq))).scalars().first()
                return conv.id, [first.text] if first else [], False
            scope = get_settings().optout_scope
            if scope == "awb":
                cond = CustomerOptOut.awb == sh_awb
            elif scope == "phone":
                cond = CustomerOptOut.phone_hash == sh_phone
            else:
                cond = CustomerOptOut.identity_hash == sh_ident
            opted = (await s.execute(select(CustomerOptOut).where(CustomerOptOut.tenant_id == tenant_id, cond))).scalars().first()
            lang = {"hi": "hi", "ta": "ta", "en": "en"}.get(sh_pref or "")
            b = (await s.execute(select(Brand).where(Brand.tenant_id == tenant_id, Brand.name == sh_brand))).scalar_one_or_none()
            pol = BrandPolicy.from_config(sh_brand, b.config if b else None)
            conv = Conversation(tenant_id=tenant_id, shipment_id=sh_id, language=lang or pol.default_language,
                                status=ConvStatus.OPTED_OUT if opted else ConvStatus.AWAITING_CUSTOMER,
                                is_active=not opted, origin=origin, state={"ndr_id": sh_ndr})
            s.add(conv)
            try:
                await s.commit()
            except IntegrityError:  # concurrent start for the same shipment: resume the winner
                await s.rollback()
                conv = (await s.execute(select(Conversation).where(Conversation.shipment_id == sh_id,
                                                                   Conversation.is_active == True))).scalars().first()  # noqa: E712
                first = (await s.execute(select(Message).where(Message.conversation_id == conv.id, Message.direction == "OUTBOUND")
                                         .order_by(Message.seq))).scalars().first()
                return conv.id, [first.text] if first else [], False
            cid = conv.id
        if opted:
            async with self.factory() as s:
                add_event(s, tenant_id=tenant_id, shipment_id=sh_id, awb=sh_awb, conversation_id=cid,
                          event_type="OUTREACH_BLOCKED_OPTED_OUT", actor="SYSTEM", success=False)
                await s.commit()
            return cid, [], True
        async with self.svc.lock(cid):
            ctx = await self.svc.load(cid)
            text = self.svc.opening(ctx)
            self.svc.ev(ctx, "CONVERSATION_INITIATED", "AI", status="AWAITING_CUSTOMER", meta={"language": ctx.ol})
            await self.svc.persist(ctx, None, kind="opening")
        delay = pol.reminder_delay_s or get_settings().reminder_delay_s
        async with self.factory() as s:
            from datetime import timedelta
            s.add(Reminder(conversation_id=cid, due_at=utcnow() + timedelta(seconds=delay)))
            await s.commit()
        return cid, [text], True

    # ------------------------------------------------------------------ polling sync
    async def sync(self, api_key: str, max_pages: int | None = None) -> dict:
        """Poll the open NDR feed completely, page by page. Upsert is idempotent, so page shifts or retries
        never create duplicates; a failed page leaves the checkpoint at the last good page."""
        async with self.factory() as s:
            tenant = await ensure_tenant(s, api_key)
            tid = tenant.id
        st = self.sync_status[tid] = {"running": True, "pages": 0, "new": 0, "seen": 0, "error": None,
                                      "started_at": utcnow().isoformat()}
        client = client_for(api_key)
        try:
            async for page, items in client.paginate("/v1/ndr", {"status": "open"}):
                async with self.factory() as s:
                    tenant = await s.get(Tenant, tid)
                    for raw in items:
                        try:
                            _, created = await upsert_ndr(s, tenant, raw, via="poll")
                        except ValueError:
                            log.warning("skipping malformed NDR on page %s", page)
                            continue
                        st["seen"] += 1
                        st["new"] += int(created)
                    tenant.sync_state = {"last_page": page, "at": utcnow().isoformat()}
                    await s.commit()
                st["pages"] += 1
                if max_pages and st["pages"] >= max_pages:
                    break
            async with self.factory() as s:
                t = await s.get(Tenant, tid)
                t.last_sync_at = utcnow()
                await s.commit()
        except (TMSUnavailable, TMSError) as e:
            st["error"] = f"{type(e).__name__}"
            log.warning("sync stopped: %s", st["error"])
        finally:
            st["running"] = False
        return st
