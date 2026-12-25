# Architecture

Two services and one database: a FastAPI backend (`backend/`), a Next.js console (`frontend/`), and Postgres 16 (SQLite for local dev and tests). The Dellivery TMS sandbox is the system of record for shipments. We keep our own copy only for conversations, audit and metrics.

## System diagram

```mermaid
flowchart LR
  TMS[(Dellivery TMS sandbox)]
  subgraph Backend [FastAPI backend]
    IN[Intake<br/>poll every 5 min + webhook<br/>dedupe on tenant+ndr_id]
    CS[ConversationService<br/>state machine<br/>per-conversation lock]
    NLU[NLU rules<br/>dates, slots, pincode, intents, STOP]
    LLM[Optional LLM fallback<br/>scrubbed text in, one label out]
    POL[Policy<br/>global allow-list ∩ brand config]
    OPS[OperationManager<br/>idempotency key, claim, read-back]
    CL[TMS client<br/>26 req/min limiter, retries, pagination]
    W[Workers<br/>reminders, recovery, sync]
  end
  DB[(Postgres)]
  CON[Next.js console]
  EVAL[Evaluator]

  TMS -- GET /v1/ndr --> CL --> IN --> CS
  EVAL -- /api/eval/* --> CS
  CS --> NLU
  NLU -. unparsed only .-> LLM
  CS --> POL --> OPS --> CL -- POST reattempt / address / payment-mode / rto / opt-out --> TMS
  CL -- GET read-back --> OPS
  CS & OPS & IN --> DB
  W --> CS & OPS
  CON -- server-side proxy adds ops token --> API[/api/ops/*/] --> DB
```

**Path of one customer reply** (`POST /api/eval/conversations/{id}/messages`):

1. Take the per-conversation lock, so two replies for the same chat never interleave.
2. STOP check first. It overrides everything, including human takeover.
3. NLU extracts intent and fields. If the rules can't parse the message and an LLM is configured, it gets the scrubbed text and returns one label from a closed set.
4. Policy checks the action against the global allow-list and the brand's config. Dates must fall between today and +3 days IST, never on a Sunday. Pincodes are checked with `GET /v1/pincodes` before any address write.
5. The bot asks for an explicit yes. Nothing is written before it.
6. On yes, a `tms_operations` row is created with `Idempotency-Key = sha256(awb, ndr_id, op, payload)`, then claimed with a conditional UPDATE and sent.
7. The shipment is read back from the TMS. Only if it shows the intended state does the bot reply "done", and the operation becomes `CONFIRMED`.
8. Messages, outcome and timeline events are committed. Then the response returns.

## Data model

13 tables plus `alembic_version`. Customer name, phone and address live only in `shipments.pii_enc`, which is Fernet-encrypted. Every other table holds masked values or hashes.

```mermaid
erDiagram
  tenants ||--o{ brands : has
  tenants ||--o{ shipments : owns
  shipments ||--o{ ndr_events : "received as"
  shipments ||--o{ conversations : "has (max 1 active)"
  shipments ||--o{ tms_operations : "written by"
  shipments ||--o{ timeline : "audited in"
  conversations ||--o{ messages : contains
  conversations ||--o{ outcomes : records
  conversations ||--o| reminders : "exactly one"
  conversations ||--o{ operator_actions : "human actions"
  tenants ||--o{ opt_outs : honours
```

| Table | Purpose | Key constraint |
|---|---|---|
| `tenants` | One per TMS API key; key stored encrypted, looked up by hash | `key_hash` |
| `brands` | Per-brand policy: allowed actions, languages, tone, escalation rules | unique `(tenant_id, name)` |
| `shipments` | Latest NDR state per AWB; masked name/phone for the UI; encrypted PII | unique `(tenant_id, awb)` |
| `ndr_events` | Every NDR received by poll or webhook | unique `(tenant_id, ndr_id)`, so duplicates are no-ops |
| `conversations` | Status, step, language, outcome, assigned operator | partial unique index: one **active** conversation per shipment |
| `messages` | Transcript, inbound and outbound, with language and kind (reminder etc.) | unique `(conversation_id, seq)` |
| `outcomes` | Structured result: outcome, payload, `customer_confirmed`, `tms_verified` | |
| `tms_operations` | One row per logical write: status, attempts, error, `verified_at` | unique `(tenant_id, idempotency_key)` |
| `timeline` | Append-only audit of every step, with actor and success flag; no PII in metadata | |
| `reminders` | The single reminder, plus the escalation time if there's still no reply | unique `conversation_id` |
| `opt_outs` | STOP list, checked before every outbound message | unique `(tenant_id, awb)` |
| `operator_actions` | TAKEOVER / MESSAGE / RESUME / CLOSE, with operator name (PII reveals are logged in `timeline` as `PII_REVEALED`) | |
| `evaluation_runs` | Results of evaluation harness runs | |

**Conversation status:** `AWAITING_CUSTOMER → IN_PROGRESS → RESOLVED` (verified write), or one of `CLOSED` (no write: abuse, refusal, closed by an operator), `ESCALATED` (no reply after the reminder, 3 unclear turns, policy block, unverifiable write), `HUMAN_HANDOFF` (operator took over), `OPTED_OUT`.

**Operation status:** `PENDING → IN_PROGRESS → CONFIRMED`. On a timeout or 5xx it goes `UNKNOWN → RECONCILING`: we read the shipment back, then mark it `CONFIRMED` if the write landed, or `RETRYABLE` and re-send with the **same** key. `FAILED` means the TMS rejected the write (4xx, e.g. `BAD_PINCODE`). A `RETRYABLE` operation is finished by the recovery worker, and the customer is told only after it's confirmed.

## Trade-offs

| Decision | Why | Cost |
|---|---|---|
| Rule-based NLU first, LLM only for messages the rules can't parse | Deterministic and testable. No customer PII leaves the system (the brief's legal constraint). Costs ₹0 per message. | Weaker on free-form phrasing. First-run accuracy on unseen phrasing was 79% and 96% across two held-out sets, and each set exposed new gaps. |
| LLM returns a label, never an action | A prompt injection can at worst cause a wrong question. It can't cause a TMS write. | Can't use the LLM to extract dates or addresses. |
| Explicit "yes" before every write | Probing showed a *different* idempotency key re-books the courier, so a misread intent is costly. | One extra turn per rescue. |
| Read back after every write before saying "done" | The TMS can apply a write and lose the response. Retrying blindly double-books. | One extra GET per write, which counts against the 30 req/min limit. |
| Polling as the source of truth, webhook as a hint | The sandbox webhook drops events. | Up to one poll interval of delay before outreach. |
| In-process workers (reminders, recovery, sync) | One deployable unit, simple for a pilot. | On Render's free tier they only run while the service is awake. Scaling needs a queue and a separate worker process. |
| Rate limiter per process (26/min, limit is 30) | Enough for one backend instance. | Two instances would need a shared limiter (e.g. Redis). |
| Console talks to the backend through a Next.js server-side proxy | The ops token never reaches the browser. The console can be public read-only, with actions behind a password. | An extra hop on every console request. |
| Polling (2.5–4 s) in the console instead of WebSockets | No extra infrastructure. | Up to 4 s lag on lane counts. |
| "Rescued" = customer-confirmed action **and** TMS read-back verified | The TMS exposes no delivered status, so we never claim delivery. | Rescue numbers sit above true delivered-after-NDR rates. |
| Opt-out scoped per AWB in the sandbox | Sandbox phone numbers are shared across records. | Production must scope opt-out by phone: `OPTOUT_SCOPE=phone`. |
