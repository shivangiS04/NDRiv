import asyncio

import httpx
import pytest
from sqlalchemy import select

from app import state
from app.db import SessionLocal
from app.models import OpStatus, Shipment, TMSOperation, TimelineEvent
from app.tms.client import RateLimiter, TMSClient, TMSUnavailable
from app.tms.ops import idempotency_key
from app.tms.registry import client_for
from app.timeutil import ist_today
from conftest import KEY, start
from datetime import timedelta

pytestmark = pytest.mark.asyncio


def tomorrow_ok():
    d = ist_today() + timedelta(days=1)
    return d if d.weekday() != 6 else d + timedelta(days=1)


async def test_pagination_complete_no_dupes_and_empty(tms):
    for i in range(7):
        tms.seed(awb=f"A{i}")
    c = client_for(KEY)
    seen = []
    async for page, items in c.paginate("/v1/ndr", {"status": "open"}, per_page=3):
        seen += [x["awb"] for x in items]
    assert seen == [f"A{i}" for i in range(7)]
    tms.ndrs.clear()
    got = [p async for p in c.paginate("/v1/ndr", {"status": "open"})]
    assert got == [(1, [])]


async def test_read_retries_on_500_and_timeout(tms):
    tms.seed(awb="R1")
    tms.fail("GET", "/v1/shipments/R1", 500)
    tms.fail("GET", "/v1/shipments/R1", "timeout")
    st = await client_for(KEY).get_shipment("R1")
    assert st["awb"] == "R1"
    assert len([c for c in tms.calls if "shipments/R1" in c[1]]) == 3


async def test_read_gives_up(tms):
    for _ in range(10):
        tms.fail("GET", "/v1/shipments/R2", 503)
    tms.seed(awb="R2")
    with pytest.raises(TMSUnavailable):
        await client_for(KEY).get_shipment("R2")


async def test_429_retry_after_respected(tms):
    tms.seed(awb="R3")
    tms.rate_429_next = 2
    assert (await client_for(KEY).get_shipment("R3"))["awb"] == "R3"


async def test_rate_limiter_caps_requests():
    lim = RateLimiter(5)
    import time
    t = time.monotonic()
    for _ in range(5):
        await lim.acquire()
    assert time.monotonic() - t < 1
    assert lim.snapshot()["used_last_60s"] == 5
    # sixth acquisition would block for ~60 s: verify it does not proceed immediately
    with pytest.raises(asyncio.TimeoutError):
        await asyncio.wait_for(lim.acquire(), 0.3)


async def _confirm_flow(tms, awb, cid):
    from app.agent import ConversationService
    await state.svc.handle_message(cid, "kal subah theek hai")
    return await state.svc.handle_message(cid, "haan sahi hai")


async def test_lost_write_response_reconciled_without_duplicate(tms):
    awb, cid, _ = await start(tms)
    tms.fail("POST", "/reattempt", "lose_response")  # TMS applies the write, response never arrives
    r = await _confirm_flow(tms, awb, cid)
    assert tms.ships[awb]["next_attempt"] is not None
    booked = [e for e in tms.ships[awb]["timeline"] if e["event"] == "REATTEMPT_SCHEDULED"]
    assert len(booked) == 1, "double booking!"
    assert len(tms.write_calls) == 1  # reconciled via GET, not re-sent
    assert "scheduled" in r[0] or "schedule" in r[0].lower() or "ho gaya" in r[0].lower()
    async with SessionLocal() as s:
        op = (await s.execute(select(TMSOperation).where(TMSOperation.op_type == "reattempt"))).scalar_one()
        assert op.status == OpStatus.CONFIRMED and op.verified_at
        types = [e.event_type for e in (await s.execute(select(TimelineEvent))).scalars()]
        assert "TMS_WRITE_AMBIGUOUS" in types and "TMS_RECONCILED" in types


async def test_500_before_apply_retried_with_same_key(tms):
    awb, cid, _ = await start(tms)
    tms.fail("POST", "/reattempt", 500)  # fails without applying
    await _confirm_flow(tms, awb, cid)
    keys = {k for _, k in tms.write_calls}
    posts = [c for c in tms.calls if c[0] == "POST" and "reattempt" in c[1]]
    assert len(keys) == 1 and len(posts) == 2
    assert len([e for e in tms.ships[awb]["timeline"] if e["event"] == "REATTEMPT_SCHEDULED"]) == 1


async def test_persistent_failure_never_claims_success(tms):
    awb, cid, _ = await start(tms)
    for _ in range(10):
        tms.fail("POST", "/reattempt", 500)
        tms.fail("GET", f"/v1/shipments/{awb}", 500)
    r = await _confirm_flow(tms, awb, cid)
    assert tms.ships[awb]["next_attempt"] is None
    assert "scheduled" not in r[0].lower().replace("hasn't", "") or "haven't" in r[0].lower() or "hasn't" in r[0].lower()
    async with SessionLocal() as s:
        op = (await s.execute(select(TMSOperation))).scalars().first()
        assert op.status in (OpStatus.RETRYABLE, OpStatus.UNKNOWN)


async def test_concurrent_executes_single_write(tms):
    awb, cid, _ = await start(tms)
    async with SessionLocal() as s:
        sh = (await s.execute(select(Shipment))).scalars().first()
        sid, ndr_id, tid = sh.id, sh.ndr_id, sh.tenant_id
    payload = {"date": tomorrow_ok().isoformat(), "slot": "evening", "note": "x"}
    res = await asyncio.gather(*[state.ops.execute(tenant_id=tid, api_key=KEY, shipment_id=sid, awb=awb, ndr_id=ndr_id,
                                                   op_type="reattempt", payload=payload) for _ in range(6)])
    assert all(r.status == OpStatus.CONFIRMED for r in res)
    assert len(tms.write_calls) == 1
    async with SessionLocal() as s:
        assert len((await s.execute(select(TMSOperation))).scalars().all()) == 1


async def test_recovery_after_restart(tms):
    """Simulate a crash after intent was persisted and the write applied but never recorded."""
    awb, cid, _ = await start(tms)
    async with SessionLocal() as s:
        sh = (await s.execute(select(Shipment))).scalars().first()
        d = tomorrow_ok().isoformat()
        payload = {"date": d, "slot": "morning", "note": "x"}
        key = idempotency_key(awb, sh.ndr_id, "reattempt", payload)
        s.add(TMSOperation(tenant_id=sh.tenant_id, shipment_id=sh.id, op_type="reattempt", idempotency_key=key,
                           payload=payload, status=OpStatus.IN_PROGRESS))
        await s.commit()
    tms.ships[awb]["status"] = "REATTEMPT_SCHEDULED"
    tms.ships[awb]["next_attempt"] = {"date": d, "slot": "morning"}  # applied before the crash
    from datetime import timedelta as td
    async with SessionLocal() as s:  # make it look old enough to be considered abandoned
        from app.timeutil import utcnow
        op = (await s.execute(select(TMSOperation))).scalar_one()
        op.updated_at = utcnow() - td(minutes=10)
        await s.commit()

    async def key_for(_tid):
        return KEY
    n = await state.ops.recover(key_for)
    assert n == 1 and tms.write_calls == []
    async with SessionLocal() as s:
        assert (await s.execute(select(TMSOperation))).scalar_one().status == OpStatus.CONFIRMED


async def test_duplicate_webhook_and_poll_events(tms):
    from app.intake import ensure_tenant, upsert_ndr
    ndr = tms.seed(awb="W1")
    async with SessionLocal() as s:
        t = await ensure_tenant(s, KEY)
        a, c1 = await upsert_ndr(s, t, ndr, via="webhook")
        b, c2 = await upsert_ndr(s, t, ndr, via="poll")
    assert c1 and not c2 and a.id == b.id


async def test_sync_pages_full_feed(tms):
    for i in range(120):
        tms.seed(awb=f"S{i}")
    st = await state.intake.sync(KEY)
    assert st["new"] == 120 and st["pages"] == 3 and st["error"] is None
    st2 = await state.intake.sync(KEY)
    assert st2["new"] == 0


async def test_logs_do_not_leak_pii(tms):
    from app.pii import scrub
    s = scrub("Authorization: Bearer tms_0123456789abcdef0123456789abcdef phone 9876500000 pin 400013 a@b.com")
    assert "9876500000" not in s and "400013" not in s and "tms_0123" not in s and "a@b.com" not in s
