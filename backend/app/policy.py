"""Resolution policy engine: deterministic business rules. The LLM/NLU never decides these."""
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

GLOBAL_ALLOWED_ACTIONS = ("reattempt", "address", "prepaid", "rto")  # opt_out is always allowed
SLOT_END_HOUR = {"morning": 12, "afternoon": 16, "evening": 20}
MAX_DAYS_AHEAD = 3

DEFAULT_BRAND_CONFIG = {
    "tone": "friendly",                       # friendly | formal
    "allowed_actions": list(GLOBAL_ALLOWED_ACTIONS),
    "languages": ["en", "hinglish", "hi", "ta"],
    "default_language": "en",
    "reminder_delay_s": None,                 # None => global default
    "escalation": {"max_unclear_turns": 3, "escalate_not_ordered": False, "escalate_prepaid": False},
}


@dataclass
class BrandPolicy:
    name: str
    tone: str = "friendly"
    allowed_actions: tuple = GLOBAL_ALLOWED_ACTIONS
    languages: tuple = ("en", "hinglish", "hi", "ta")
    default_language: str = "en"
    reminder_delay_s: int | None = None
    max_unclear: int = 3
    escalate_not_ordered: bool = False
    escalate_prepaid: bool = False

    @classmethod
    def from_config(cls, name: str, cfg: dict | None) -> "BrandPolicy":
        c = {**DEFAULT_BRAND_CONFIG, **(cfg or {})}
        esc = {**DEFAULT_BRAND_CONFIG["escalation"], **(c.get("escalation") or {})}
        # A brand can only *narrow* the global safety policy, never widen it.
        allowed = tuple(a for a in c["allowed_actions"] if a in GLOBAL_ALLOWED_ACTIONS)
        langs = tuple(l for l in c["languages"] if l in ("en", "hinglish", "hi", "ta")) or ("en",)
        dl = c.get("default_language") if c.get("default_language") in langs else langs[0]
        return cls(name, c["tone"], allowed, langs, dl, c.get("reminder_delay_s"), int(esc["max_unclear_turns"]),
                   bool(esc["escalate_not_ordered"]), bool(esc["escalate_prepaid"]))

    def can(self, action: str) -> bool:
        return action == "opt_out" or action in self.allowed_actions

    def out_lang(self, lang: str) -> str:
        return lang if lang in self.languages else self.default_language


def window(today: date) -> tuple[date, date]:
    return today, today + timedelta(days=MAX_DAYS_AHEAD)


def window_text(today: date, lang: str = "en") -> str:
    from .templates import fmt_date
    days = [today + timedelta(days=i) for i in range(MAX_DAYS_AHEAD + 1) if (today + timedelta(days=i)).weekday() != 6]
    return ", ".join(fmt_date(d, lang) for d in days)


def validate_date(d: date, today: date) -> str | None:
    """None if bookable, else a reason code."""
    lo, hi = window(today)
    if d < lo or d > hi:
        return "OUT_OF_WINDOW"
    if d.weekday() == 6:
        return "SUNDAY"
    return None


def slot_passed(d: date, slot: str, now_ist: datetime) -> bool:
    return d == now_ist.date() and now_ist.hour >= SLOT_END_HOUR[slot]


PROMISE_WORDS = ("refund", "discount", "free delivery", "compensation", "cashback", "guarantee")
