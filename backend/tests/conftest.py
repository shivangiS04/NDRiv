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
