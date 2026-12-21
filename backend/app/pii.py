"""PII helpers: encryption at rest, display masking, log/LLM scrubbing."""
import base64
import hashlib
import json
import logging
import re
from typing import Any

from cryptography.fernet import Fernet

from .config import get_settings

_PHONE = re.compile(r"(?<!\d)(?:\+?91[\s-]?)?[6-9]\d{9}(?!\d)")
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
_PIN = re.compile(r"(?<!\d)\d{6}(?!\d)")
_BEARER = re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._-]+")
_KEY = re.compile(r"tms_[0-9a-f]{16,}")


def _fernet() -> Fernet:
    digest = hashlib.sha256(get_settings().secret_key.encode()).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_json(obj: Any) -> str:
    return _fernet().encrypt(json.dumps(obj, ensure_ascii=False).encode()).decode()


def decrypt_json(token: str) -> Any:
    return json.loads(_fernet().decrypt(token.encode()).decode())


def encrypt_str(s: str) -> str:
    return _fernet().encrypt(s.encode()).decode()


def decrypt_str(s: str) -> str:
    return _fernet().decrypt(s.encode()).decode()


def hash_value(v: str) -> str:
    """Stable one-way hash (opt-out lookups, tenant identity) without storing the raw value."""
    return hashlib.sha256((get_settings().secret_key + "|" + v).encode()).hexdigest()


def normalize_phone(p: str) -> str:
    d = re.sub(r"\D", "", p or "")
    return d[-10:]


def mask_phone(p: str) -> str:
    d = normalize_phone(p)
    return f"{d[:2]}******{d[-2:]}" if len(d) >= 4 else "***"


def mask_name(n: str) -> str:
    return " ".join((w[0] + "*" * max(len(w) - 1, 2)) for w in (n or "").split()) or "***"


def mask_address(line1: str) -> str:
    return (line1[:3] + "***") if line1 else "***"


def scrub(text: str) -> str:
    """Remove phone numbers, e-mails, pincodes and credentials from free text (logs / LLM input)."""
    if not text:
        return text
    text = _BEARER.sub(r"\1[REDACTED]", text)
    text = _KEY.sub("[REDACTED_KEY]", text)
    text = _EMAIL.sub("[EMAIL]", text)
    text = _PHONE.sub("[PHONE]", text)
    return _PIN.sub("[PIN]", text)


class PIIFilter(logging.Filter):
    """Logging filter: masks PII/secrets in every record before it is emitted."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            record.msg = scrub(record.getMessage())
            record.args = ()
        except Exception:  # never break logging
            pass
        return True
