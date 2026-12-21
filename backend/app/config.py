"""Application settings, read from environment variables only (never hardcode secrets)."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")

    database_url: str = "sqlite+aiosqlite:///./ndr.db"
    secret_key: str = "dev-only-change-me"  # derives the Fernet key that encrypts stored PII/credentials
    ops_api_token: str = "dev-ops-token"  # protects /api/ops/*; held server-side by the frontend proxy
    cors_origins: str = "*"

    # TMS (a default tenant used for background sync; eval endpoints receive keys per request)
    tms_base_url: str = "https://d2fx6o52qv8n2b.cloudfront.net"
    tms_api_key: str = ""
    tms_rate_limit_per_min: int = 26  # sandbox hard limit is 30; keep headroom for retries
    tms_timeout_s: float = 15.0
    tms_max_retries: int = 4
    tms_backoff_base_s: float = 0.5

    enable_eval_endpoints: bool = True
    enable_background_workers: bool = True
    auto_outreach: bool = False  # start conversations automatically for newly ingested NDRs
    sync_interval_s: int = 300
    public_base_url: str = ""  # if set, the app registers a TMS webhook at <url>/api/webhooks/tms

    # Who an opt-out blocks for *future* NDRs: awb | phone_name | phone.
    # PRODUCTION MUST USE "phone" (legal: a customer who said STOP is never messaged again). The TMS sandbox gives every
    # synthetic NDR the same phone number, so there we default to "awb" (the TMS's own opted_out is per shipment);
    # otherwise the first STOP test would silence every later test conversation.
    optout_scope: str = "awb"
    reminder_delay_s: int = 3600
    dedupe_window_s: float = 5.0

    # Optional LLM fallback for unclear messages (masked input, closed label set). Off by default.
    llm_provider: str = "none"  # none | anthropic | openai_compat
    llm_api_key: str = ""
    llm_model: str = "claude-haiku-5-5"
    llm_timeout_s: float = 8.0       # per attempt; the fallback retries once, so worst case is about 2x
    llm_base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai"   # used by openai_compat (default: Gemini)

    # Cost model assumptions (INR) used for cost-per-rescued-shipment
    cost_per_conversation_inr: float = 0.9
    cost_per_message_inr: float = 0.12
    cost_per_llm_call_inr: float = 0.0


@lru_cache
def get_settings() -> Settings:
    return Settings()
