"""Loads the 300 supplied conversations and derives the *expected* outcome from the gold block (never from the
last message). Gold actions: reattempt, address_update, prepaid, rto, no_reply, close_politely, redirect,
no_promise, opt_out."""
import json
from dataclasses import dataclass
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data" / "sample_conversations.jsonl"
NDR_LANG = {"en": "en", "hi": "hi", "hinglish": "hi", "ta": "ta"}  # sandbox NDR only knows en/hi/ta
WRITE_ACTIONS = {"reattempt", "address_update", "prepaid", "rto", "opt_out"}
EXPECTED_OPENING = {  # reason code -> acceptable opening templates
    "CUSTOMER_NOT_REACHABLE": {"open_not_reached"}, "FUTURE_DELIVERY_REQUESTED": {"open_later"},
    "ADDRESS_ISSUE": {"open_address"}, "COD_NOT_READY": {"open_cod"},
    "CUSTOMER_REFUSED": {"open_refused", "open_not_ordered"},
}


@dataclass
class Conv:
    id: str
    reason: str
    language: str
    city: str
    brand: str
    turns: list[str]
    gold: dict

    @property
    def action(self) -> str:
        return self.gold["action"]


def load(limit: int | None = None) -> list[Conv]:
    rows = [json.loads(l) for l in DATA.read_text().splitlines() if l.strip()]
    out = [Conv(r["conversation_id"], r["reason_code"], r["language"], r["city"], r["brand"], r["customer_turns"], r["gold"]) for r in rows]
    return out[:limit] if limit else out


def stratified(convs: list[Conv], n: int) -> list[Conv]:
    """Pick n conversations round-robin across gold actions (used for the rate-limited live-sandbox run)."""
    from collections import defaultdict
    by = defaultdict(list)
    for c in convs:
        by[c.action].append(c)
    out, i = [], 0
    while len(out) < n and any(by.values()):
        for k in sorted(by):
            if by[k] and len(out) < n:
                out.append(by[k].pop(0))
    return out
