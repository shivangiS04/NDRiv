"""Opt-in integration tests against the REAL Dellivery sandbox TMS (no fake). Skipped unless LIVE_TMS=1 and LIVE_TMS_API_KEY are set.

    LIVE_TMS=1 LIVE_TMS_API_KEY=... LIVE_TMS_BASE_URL=https://d2fx6o52qv8n2b.cloudfront.net python -m pytest tests/test_live_sandbox.py -s

The critical failure mode is simulated by a transport that forwards the write to the real TMS and then raises a timeout:
the TMS has committed the change but the application never sees the response."""
import asyncio
import os

import httpx
import pytest
import pytest_asyncio
from sqlalchemy import select

from app import state
from app.db import Base, SessionLocal, engine, init_db
from app.models import OpStatus, Shipment, TMSOperation, TimelineEvent
from app.tms.client import TMSClient
from app.tms.registry import set_client_factory
from app.timeutil import ist_today
from datetime import timedelta

pytestmark = [pytest.mark.asyncio,
              pytest.mark.skipif(os.environ.get("LIVE_TMS") != "1" or not os.environ.get("LIVE_TMS_API_KEY"), reason="live sandbox test (opt-in)")]


class LoseWriteResponse(httpx.AsyncBaseTransport):
    """Forwards every request to the real TMS; for the first N write calls it then drops the response (ReadTimeout)."""

    def __init__(self, lose: int = 1):
        self.inner, self.lose, self.writes = httpx.AsyncHTTPTransport(), lose, 0

    async def handle_async_request(self, request):
        resp = await self.inner.handle_async_request(request)
        if request.method == "POST" and request.url.path.endswith("/reattempt"):
            self.writes += 1
            if self.lose > 0:
                self.lose -= 1
                await resp.aclose()
                raise httpx.ReadTimeout("simulated lost response (TMS already committed)", request=request)
        return resp


def _day():
    d = ist_today() + timedelta(days=1)
    return d if d.weekday() != 6 else d + timedelta(days=1)


@pytest_asyncio.fixture
async def live():
    key, base = os.environ["LIVE_TMS_API_KEY"], os.environ.get("LIVE_TMS_BASE_URL", "https://d2fx6o52qv8n2b.cloudfront.net")
    async with engine.begin() as c:
        await c.run_sync(Base.metadata.drop_all)
    await init_db()
    tr = LoseWriteResponse(lose=1)
    set_client_factory(lambda k: TMSClient(base, k, per_minute=20, timeout=20, max_retries=4, backoff_base=0.5, transport=tr))
    from app.tms.registry import client_for
    raw = await client_for(key).create_sandbox_ndr("CUSTOMER_NOT_REACHABLE", "en", "Audit Customer")
    yield key, raw["awb"], tr
    set_client_factory(None)


async def _sh():
    async with SessionLocal() as s:
        sh = (await s.execute(select(Shipment))).scalars().first()
        return sh.id, sh.ndr_id, sh.tenant_id


async def _tms_reattempt_events(key, awb):
    from app.tms.registry import client_for
    st = await client_for(key).get_shipment(awb)
    return st, [e for e in st.get("timeline", []) if e.get("event") == "REATTEMPT_SCHEDULED"]


async def test_lost_write_response_on_real_tms_never_double_books(live):
    key, awb, tr = live
    cid, _, _ = await state.intake.start_conversation(key, awb)
    sid, ndr, tid = await _sh()
    payload = {"date": _day().isoformat(), "slot": "evening", "note": "audit"}
    res = await state.ops.execute(tenant_id=tid, api_key=key, shipment_id=sid, awb=awb, ndr_id=ndr, op_type="reattempt",
                                  payload=payload, conversation_id=cid)
    st, events = await _tms_reattempt_events(key, awb)
    print("\n  real TMS state:", st["status"], st.get("next_attempt"), "| write POSTs sent:", tr.writes)
    assert res.status == OpStatus.CONFIRMED
    assert st["next_attempt"] == {"date": payload["date"], "slot": "evening"}
    assert len(events) == 1, "double booking on the real TMS"
    async with SessionLocal() as s:
        types = [e.event_type for e in (await s.execute(select(TimelineEvent))).scalars()]
        op = (await s.execute(select(TMSOperation))).scalar_one()
    assert "TMS_WRITE_AMBIGUOUS" in types and "TMS_RECONCILED" in types
    assert op.status == OpStatus.CONFIRMED and op.verified_at


async def test_concurrent_same_logical_write_on_real_tms_single_booking(live):
    key, awb, tr = live
    tr.lose = 0
    cid, _, _ = await state.intake.start_conversation(key, awb)
    sid, ndr, tid = await _sh()
    payload = {"date": _day().isoformat(), "slot": "morning", "note": "audit"}
    res = await asyncio.gather(*[state.ops.execute(tenant_id=tid, api_key=key, shipment_id=sid, awb=awb, ndr_id=ndr,
                                                   op_type="reattempt", payload=payload, conversation_id=cid) for _ in range(5)])
    st, events = await _tms_reattempt_events(key, awb)
    assert all(r.status == OpStatus.CONFIRMED for r in res)
    assert len(events) == 1 and tr.writes == 1
    async with SessionLocal() as s:
        assert len((await s.execute(select(TMSOperation))).scalars().all()) == 1
