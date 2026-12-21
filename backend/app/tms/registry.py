"""Builds TMS clients per tenant. Tests can swap the factory (e.g. to an in-process fake TMS)."""
from typing import Callable

from ..config import get_settings
from .client import TMSClient

_clients: dict[str, TMSClient] = {}
_factory: Callable[[str], TMSClient] | None = None


def set_client_factory(f: Callable[[str], TMSClient] | None) -> None:
    global _factory
    _factory = f
    _clients.clear()


def client_for(api_key: str) -> TMSClient:
    if api_key in _clients:
        return _clients[api_key]
    if _factory:
        c = _factory(api_key)
    else:
        st = get_settings()
        c = TMSClient(st.tms_base_url, api_key, per_minute=st.tms_rate_limit_per_min, timeout=st.tms_timeout_s,
                      max_retries=st.tms_max_retries, backoff_base=st.tms_backoff_base_s)
    _clients[api_key] = c
    return c
