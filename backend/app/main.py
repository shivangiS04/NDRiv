import asyncio
import os
import contextvars
import hashlib
import hmac
import logging
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from . import state
from .api_eval import router as eval_router
from .api_ops import router as ops_router
from .config import get_settings
from .db import SessionLocal, init_db
from .intake import ensure_tenant, upsert_ndr
from .pii import PIIFilter

req_id: contextvars.ContextVar[str] = contextvars.ContextVar("req_id", default="-")


def setup_logging() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s [%(name)s] req=%(req)s %(message)s")
    old = logging.getLogRecordFactory()

    def factory(*a, **k):
        r = old(*a, **k)
        r.req = req_id.get()
        return r

    logging.setLogRecordFactory(factory)
    for h in logging.getLogger().handlers:
        h.addFilter(PIIFilter())  # mask phones/emails/pincodes/keys in every log line
    logging.getLogger("httpx").setLevel(logging.WARNING)


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()
    cfg = get_settings()
    await init_db()
    if cfg.tms_api_key:
        async with SessionLocal() as s:
            await ensure_tenant(s, cfg.tms_api_key, "pilot")
    if cfg.enable_background_workers:
        state.workers.start()
    yield
    await state.workers.stop()


app = FastAPI(title="Dellivery NDR Rescue API", version="1.0.0", lifespan=lifespan)
cfg0 = get_settings()
app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in cfg0.cors_origins.split(",")],
                   allow_methods=["*"], allow_headers=["*"])


@app.middleware("http")
async def correlation(request: Request, call_next):
    rid = request.headers.get("x-request-id") or uuid.uuid4().hex[:12]
    req_id.set(rid)
    resp = await call_next(request)
    resp.headers["x-request-id"] = rid
    return resp


@app.exception_handler(RequestValidationError)
async def _val(_, exc: RequestValidationError):
    return JSONResponse({"error": "invalid_request", "detail": [{"loc": e["loc"], "msg": e["msg"]} for e in exc.errors()]}, 422)


@app.exception_handler(HTTPException)
async def _http(_, exc: HTTPException):
    return JSONResponse({"error": exc.detail}, exc.status_code)


@app.exception_handler(Exception)
async def _any(_, exc: Exception):
    logging.getLogger("api").exception("unhandled error")
    return JSONResponse({"error": "internal_error"}, 500)  # safe message, no internals


if cfg0.enable_eval_endpoints:
    app.include_router(eval_router)
app.include_router(ops_router)


@app.get("/", include_in_schema=False)
async def root():
    return {"service": "Dellivery NDR Rescue API", "health": "/health", "docs": "/docs",
            "eval": ["POST /api/eval/conversations", "POST /api/eval/conversations/{id}/messages"],
            "console": "served separately (ndr-console)"}


@app.get("/health")
async def health():
    db_ok = True
    try:
        async with SessionLocal() as s:
            await s.execute(text("select 1"))
    except Exception:
        db_ok = False
    return {"status": "ok" if db_ok else "degraded", "database": "ok" if db_ok else "down",
            "workers": {"enabled": cfg0.enable_background_workers, "heartbeats": state.workers.heartbeat},
            "eval_endpoints": cfg0.enable_eval_endpoints, "version": app.version,
            "commit": (os.environ.get("RENDER_GIT_COMMIT") or os.environ.get("GIT_COMMIT") or "unknown")[:12]}


@app.post("/api/webhooks/tms")
async def tms_webhook(request: Request, x_webhook_secret: str = Header(default="")):
    """Receives ndr.created. The TMS drops events, so polling remains the source of truth; this only speeds things up.
    Payload shape is not documented, so we accept {event, data:{...ndr}} or the bare NDR object and dedupe on ndr_id."""
    key = get_settings().tms_api_key
    secret = get_settings().ops_api_token
    if get_settings().public_base_url and not hmac.compare_digest(x_webhook_secret, hashlib.sha256(secret.encode()).hexdigest()[:24]):
        raise HTTPException(401, "bad webhook secret")
    body = await request.json()
    raw = body.get("data", body) if isinstance(body, dict) else None
    if not isinstance(raw, dict) or "awb" not in raw:
        raise HTTPException(422, "unrecognised payload")
    async with SessionLocal() as s:
        t = await ensure_tenant(s, key)
        try:
            sh, created = await upsert_ndr(s, t, raw, via="webhook")
        except ValueError as e:
            raise HTTPException(422, str(e))
    return {"accepted": True, "duplicate": not created}
