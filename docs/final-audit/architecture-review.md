# Architecture review (as implemented)

Audit date: 2026-12-23. Describes the code that is deployed, not a target design. Everything below was read from source and exercised by tests or live calls (see the other reports).

## Runtime topology

```
Evaluator / ops browser
        │ HTTPS
        ├─► ndr-console (Next.js 14, standalone)  ── server-side proxy /api/* ──► ndr-backend  (adds ops bearer token; token never reaches the browser)
        └─► ndr-backend (FastAPI + async SQLAlchemy)  ◄── POST /api/eval/* (public contract, no auth by design)
                 │  in-process workers: reminders (10 s), recovery (30 s), sync (300 s, only if AUTO_OUTREACH)
                 ├─► Postgres 16 (Render)  — all state; Alembic migrations run on container start
                 ├─► Dellivery TMS sandbox (Bearer key, 30 req/min, flaky 5xx)
                 └─► optional LLM fallback (Gemini via OpenAI-compatible API) — classification only
```

Single backend process per deployment. There is no queue/broker: durable state lives in Postgres and the workers are asyncio tasks started in the FastAPI lifespan (`backend/app/main.py`).

## Entry points

| Entry | File | Notes |
|---|---|---|
| `POST /api/eval/conversations`, `POST /api/eval/conversations/{id}/messages` | `api_eval.py` | Fixed evaluator contract. The message call returns only after any TMS write and its read-back. `message_id` is an optional additive field for exact de-duplication. `GET …/messages` is an additive transcript helper. |
| `/api/ops/*` (overview, shipments, conversations, takeover, operator-message, resume, sync, brands, system, reminders/run, operations/recover) | `api_ops.py` | Bearer `OPS_API_TOKEN`, constant-time compare. |
| `POST /api/webhooks/tms` | `main.py` | Optional speed-up; polling stays the source of truth. |
| `GET /health` | `main.py` | DB check, worker heartbeats, running commit. |
| Console pages | `frontend/app`, `frontend/components` | Desk, Workbench, Overview, Pulse, Brands/Health (`Others.tsx`). |

## Modules

| Module | Responsibility |
|---|---|
| `tms/client.py` | HTTP client: pagination, shared per-key sliding-window limiter (26/min), exponential backoff + jitter, `Retry-After`, timeouts, transient vs permanent errors, PII scrubbing of logs. |
| `tms/ops.py` `OperationManager` | Logical-operation state machine (PENDING → IN_PROGRESS → CONFIRMED; AMBIGUOUS/UNKNOWN → RECONCILING; RETRYABLE; FAILED). Stable idempotency key `sha(awb, ndr_id, op_type, payload)`, unique `(tenant_id, idempotency_key)` row, atomic claim, read-back verification, recovery after restart. |
| `intake.py` | NDR ingestion (paged poll, webhook), de-dup on `(tenant, ndr_id)`, conversation creation, one active conversation per shipment (partial unique index). |
| `agent.py` `ConversationService` | Per-conversation lock, step-based state machine, deterministic policy checks, explicit confirmation before every consequential write, structured outcome, timeline events. |
| `nlu.py` | Rule-based language detection (en/hi/hinglish/ta incl. romanised Tamil), date/slot, address/pincode/landmark, yes/no, STOP, abuse, injection, discount. |
| `llm.py` | Optional classifier fallback; PII-scrubbed input, closed label set, never forwarded injection, never triggers a write. |
| `policy.py` | Global allow-list of actions plus per-brand narrowing. AI output is never authorization. |
| `templates.py` | All customer-facing text per language (en, hi, hinglish, ta). |
| `worker.py` | Reminder (one per conversation, then escalate), recovery, periodic sync. |
| `stats.py` | Metrics computed from stored rows only. |
| `pii.py` | Fernet encryption of PII at rest, masking, stable hashes. |

## Data model (`models.py`, migration `0001_initial_schema.py`)

Tenant, Brand, Shipment, NDREvent, Conversation, Message, StructuredOutcome, TMSOperation, TimelineEvent, Reminder, CustomerOptOut, OperatorAction, EvaluationRun. Key constraints: `(tenant_id, awb)`, `(tenant_id, ndr_id)`, partial-unique active conversation per shipment, `(conversation_id, seq)`, `(tenant_id, idempotency_key)`, one Reminder per conversation, one opt-out per `(tenant, awb)`.

## What is real, partial, simulated

| Area | Status |
|---|---|
| TMS read/write, verification, idempotency, reconciliation | Real, exercised against the live sandbox. |
| Conversations | Real state machine; the channel is simulated (eval API / console simulate-customer). **No WhatsApp or voice integration exists.** |
| Reminders | Real, durable in Postgres; delay is `REMINDER_DELAY_S` (3600 in deployment). |
| Delivery completion | **Not observable** through the TMS API, so "rescued" means a verified write-back, not a delivered parcel. The metric `delivery_completed` is `null` by design. |
| LLM fallback | Real calls (Gemini); optional; only ever routes to a question or confirmation. |
| Voice bonus | Not built. |

## Concurrency and multi-instance behaviour

* Per-conversation `asyncio.Lock` serialises messages inside one process. Across processes the database is the arbiter: unique idempotency key, atomic `UPDATE … WHERE status=…` operation claims, and (added in this audit) atomic reminder/escalation claims.
* The TMS rate limiter is shared by the API, workers and sync (one `TMSClient` per API key) but is **per process**. Running two backend instances would double the effective TMS rate; deployment is therefore one instance. Documented as a known limitation.
* `OPTOUT_SCOPE=awb` is a sandbox-only setting (all sandbox NDRs share a few phone numbers); production must use `phone`.
