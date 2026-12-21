"""Automated-evaluation contract. Paths, methods and JSON shapes are fixed; do not change them."""
import logging

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select

from . import state
from .db import SessionLocal
from .intake import NotFound
from .models import Conversation, Message
from .tms.client import TMSAuthError, TMSError, TMSUnavailable

log = logging.getLogger("eval")
router = APIRouter(prefix="/api/eval", tags=["evaluation"])


class StartReq(BaseModel):
    awb: str = Field(min_length=1, max_length=60)
    tms_api_key: str = Field(min_length=1, max_length=200)


class Msg(BaseModel):
    text: str


class StartResp(BaseModel):
    conversation_id: str
    messages: list[Msg]


class SendReq(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    message_id: str | None = Field(default=None, max_length=100)  # optional extra: enables exact de-duplication


class SendResp(BaseModel):
    messages: list[Msg]


@router.post("/conversations", response_model=StartResp)
async def start(req: StartReq):
    try:
        cid, msgs, _ = await state.intake.start_conversation(req.tms_api_key, req.awb.strip(), origin="eval_api")
    except TMSAuthError:
        raise HTTPException(401, "TMS rejected the supplied API key")
    except NotFound:
        raise HTTPException(404, "No NDR event found for this AWB")
    except (TMSUnavailable, TMSError) as e:
        raise HTTPException(502, "TMS temporarily unavailable; please retry")
    return StartResp(conversation_id=cid, messages=[Msg(text=m) for m in msgs])


@router.post("/conversations/{conversation_id}/messages", response_model=SendResp)
async def send(conversation_id: str, req: SendReq):
    if not req.text.strip():
        raise HTTPException(422, "text must not be blank")
    try:
        replies = await state.svc.handle_message(conversation_id, req.text, req.message_id)
    except KeyError:
        raise HTTPException(404, "Unknown conversation")
    return SendResp(messages=[Msg(text=m) for m in replies])


@router.get("/conversations/{conversation_id}/messages")
async def history(conversation_id: str):
    """Additive helper (not part of the fixed contract): full transcript incl. reminders."""
    async with SessionLocal() as s:
        if not await s.get(Conversation, conversation_id):
            raise HTTPException(404, "Unknown conversation")
        rows = (await s.execute(select(Message).where(Message.conversation_id == conversation_id).order_by(Message.seq))).scalars().all()
    return {"messages": [{"seq": m.seq, "from": m.sender, "kind": m.kind, "text": m.text} for m in rows]}
