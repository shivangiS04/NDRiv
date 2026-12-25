import os
import sys
import tempfile

os.environ.setdefault("DATABASE_URL", f"sqlite+aiosqlite:///{tempfile.mkdtemp()}/test.db")
os.environ["DB_NULL_POOL"] = "1"
os.environ["ENABLE_BACKGROUND_WORKERS"] = "false"
os.environ["TMS_API_KEY"] = ""
os.environ["SECRET_KEY"] = "test-secret"
os.environ["REMINDER_DELAY_S"] = "0"
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

# Pin "today" for the offline suite. Booking rules depend on the calendar (window today..+3 days, never Sunday),
# so phrases like "day after tomorrow" are valid on a Monday and correctly refused on a Friday. Without a fixed
# date the suite passes or fails depending on the weekday it runs. Live sandbox tests (LIVE_TMS=1) use the real clock.
if not os.environ.get("LIVE_TMS"):
    from datetime import date, datetime as _dt  # noqa: E402
    import app.timeutil as _tu  # noqa: E402
    _today = date.fromisoformat(os.environ.get("NDR_TEST_TODAY", "2026-12-21"))  # a Monday
    _tu.ist_today = lambda: _today
    _tu.ist_now = lambda: _dt.combine(_today, _dt.min.time()).replace(hour=10, tzinfo=_tu.IST)

import pytest_asyncio  # noqa: E402
import pytest  # noqa: E402

from app import state  # noqa: E402
from app.db import engine, init_db, Base  # noqa: E402
from app.tms.client import TMSClient  # noqa: E402
from app.tms.fake import FakeTMS  # noqa: E402
from app.tms.registry import set_client_factory  # noqa: E402

KEY = "tms_" + "ab12" * 8


@pytest_asyncio.fixture
async def tms():
    async with engine.begin() as c:
        await c.run_sync(Base.metadata.drop_all)
    await init_db()
    fake = FakeTMS()
    set_client_factory(lambda k: TMSClient("http://fake", k, per_minute=10_000, timeout=2, max_retries=3,
                                            backoff_base=0.001, transport=fake.transport()))
    yield fake
    set_client_factory(None)


async def start(tms, reason="CUSTOMER_NOT_REACHABLE", **kw):
    ndr = tms.seed(reason_code=reason, **kw)
    cid, msgs, _ = await state.intake.start_conversation(KEY, ndr["awb"])
    return ndr["awb"], cid, msgs
