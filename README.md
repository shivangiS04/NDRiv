# Dellivery NDR Rescue

AI-assisted recovery of failed cash-on-delivery shipments. The system ingests NDR events from the Dellivery TMS, opens a multilingual (English / Hindi / Hinglish / Tamil) conversation per shipment, resolves the issue (re-attempt slot, address fix, switch to prepaid, RTO), writes the outcome back to the TMS with **idempotent, verified** operations, and gives the NDR desk a live console with human takeover.

> Built for the India AI Open Challenge Round 2 (Forward Deployed Engineer). Evidence-based notes: [docs/discovery.md](docs/discovery.md). Final engineering audit (architecture, dataset, requirements matrix, security, evaluation, integration tests, remediation, deployment verification): [docs/final-audit/](docs/final-audit/).

**Features:** failure-specific openings in English, Hindi, Hinglish and Tamil (native script and romanised) · rule-based NLU with an optional PII-scrubbed LLM classifier (never acts) · explicit confirmation before every consequential action · idempotent TMS write-backs verified by reading state back · lost-response reconciliation · deterministic STOP that beats human takeover · ops console with takeover, timeline, analytics and health · evaluation harness (offline, live sandbox, and against the deployed HTTPS API).

**Stack:** Python 3.11, FastAPI, async SQLAlchemy 2, Alembic, httpx, Postgres 16 (SQLite for local dev), Fernet; Next.js 14 + Tailwind; Docker; Render.

**Live:** console https://ndr-console.onrender.com · API https://ndr-backend.onrender.com/health · architecture: [ARCHITECTURE.md](ARCHITECTURE.md)

## Test login

| Where | How |
|---|---|
| Console, browsing | No login. Every page opens, with customer data masked. |
| Console, actions (take over, reply, close, *Simulate failed delivery*, sync, reveal PII) | Browser asks for a login. Username: anything (e.g. `judge`). Password: `metro-monsoon-rickshaw-43` |
| Evaluation API | No login. `POST /api/eval/conversations` with your own sandbox `tms_api_key` (see *Evaluation endpoints*). |

All data is TMS-sandbox data. The password only unlocks actions on that sandbox. It will be rotated after 31 Jan.

**First request may take ~1 minute:** Render's free tier sleeps after 15 idle minutes.

## Feature status

| Feature | Status |
|---|---|
| NDR ingestion: paginated poll + webhook, dedupe, 26 req/min limiter, retries with Retry-After | Done; tested on the real sandbox |
| Conversations in English, Hindi (Devanagari), Hinglish, Tamil (script and Roman) | Done |
| Re-attempt, address fix (pincode checked first), switch to prepaid, RTO, STOP / opt-out | Done; each written to the TMS and read back |
| No double booking: one idempotency key per logical write, reconcile before retry | Done; lost-response and 5-way concurrent write tested against the real TMS |
| One reminder, then hand-off to the desk | Done |
| Ops console: triage lanes, takeover, operator reply, resume, close (single + bulk), audit trail, metrics | Done; no automated UI tests |
| Brand policy (allowed actions, languages, escalation rules) | Done |
| PII encrypted at rest, masked in UI/API/logs, audited reveal | Done |
| LLM fallback for messages the rules can't parse | Done, off by default; live demo uses Gemini free tier, which can rate-limit |
| Real WhatsApp / SMS channel | Not built: no BSP credentials. Chat channel is simulated |
| Voice calls | Not built |
| Delivery-completed tracking | Not possible: the TMS exposes no delivered status |

## The console: Rescue Desk

Built for NDR desk agents: one split-pane workspace instead of seven tabs. Design rationale: [docs/ux-redesign.md](docs/ux-redesign.md).

| | |
|---|---|
| ![Rescued conversation with verified receipt](docs/img/desk-rescued.png) | ![Escalated conversation with reason](docs/img/desk-escalated.png) |
| **Rescue Receipt**: six steps from "delivery failed" to "TMS read-back verified"; the RESCUED stamp only appears on verified state. | **Human handoff**: triage lanes put "Yours" first; the banner says *why* the AI escalated; take over with `T`; close handled cases (single or bulk). |

* **Desk lanes:** Yours · AI · Waiting · Done · Backlog, live counts, oldest-first. `j`/`k` move, `/` search, `⌘K` command palette (jump to any AWB, run demo scenarios, sync).
* **Pulse bar:** modelled RTO freight avoided (rescued × ₹175, midpoint of the ₹150–200 in `docs/discovery.md`), live funnel, avg resolve time, cost per rescue.
* **Demo in one click:** *Simulate failed delivery* creates a real NDR in the TMS sandbox and starts the conversation.
* **Closing a case** (`POST /api/ops/conversations/{id}/close`) is audited, writes nothing to the TMS and never counts as a rescue.

*Screenshots are from a local run against the in-repo fake TMS.*

## Architecture

```
TMS sandbox ──poll/webhook──► Intake ──► Shipment/NDREvent (dedupe on ndr_id)
                                  │
             Eval API / Console ──┴─► ConversationService (state machine, per-conversation lock)
                                         │  NLU (rules; optional LLM for unclear only)   Policy engine (brand ∩ global)
                                         ▼
                              OperationManager ──► TMS client (rate limiter, retries, pagination)
                                         │            PENDING→IN_PROGRESS→CONFIRMED | UNKNOWN→RECONCILING→…
                                         ▼
              Timeline / StructuredOutcome / Reminder / OptOut  (SQLAlchemy; Postgres in prod, SQLite locally)
Next.js console ──(server-side proxy adds ops token)──► /api/ops/*
```

| Module | Path |
|---|---|
| TMS client (auth, limiter, retry, pagination) | `backend/app/tms/client.py` |
| Idempotent write-back / reconciliation | `backend/app/tms/ops.py` |
| Multilingual NLU (dates, slots, address, intents, STOP/abuse) | `backend/app/nlu.py` |
| Reply copy in 4 languages | `backend/app/templates.py` |
| Conversation state machine, outcomes, takeover | `backend/app/agent.py` |
| Brand + global safety policy | `backend/app/policy.py` |
| Ingestion, tenants, conversation start | `backend/app/intake.py` |
| Reminder / recovery workers | `backend/app/worker.py` |
| Eval contract endpoints | `backend/app/api_eval.py` |
| Ops API / metrics | `backend/app/api_ops.py`, `backend/app/stats.py` |
| PII masking, encryption, log scrubbing | `backend/app/pii.py` |
| Console | `frontend/` |
| Evaluation harness | `evaluation/` |

Deviations from the suggested stack: tables are created by Alembic (`backend/migrations`) with `create_all` as a safety net; UI components are hand-written (Tailwind + lucide + framer-motion) instead of running the shadcn CLI; charts are plain CSS/SVG (no chart dependency). The chat channel is a **simulated WhatsApp-style gateway** (messages are persisted and returned via the API) because no BSP credentials exist.

## Key design decisions
* **Never double-book.** Every logical write has one stable `Idempotency-Key` (`sha256(awb, ndr_id, op, payload)`) and one DB row (unique constraint). Intent is committed *before* the write; a conditional `UPDATE … WHERE status IN (PENDING,RETRYABLE)` claims it so concurrent workers can't both execute it. After any timeout/5xx the shipment is **read back and compared** before anything is re-sent (same key). "Done" is only said after a GET shows the intended state.
* **LLM never acts.** Dates, slots, pincodes and intents are rule-extracted and validated by the policy engine; every consequential step needs an explicit customer "yes" in a dedicated confirmation state. The optional LLM fallback (`LLM_PROVIDER=openai_compat` with Gemini, or `anthropic`) is only consulted for messages the rules can't parse; it receives PII-masked text, returns one label from a closed set, and can only route to a question or a confirmation prompt, never to a write. Off by default.
* **Privacy.** PII is Fernet-encrypted at rest, masked in the API/UI by default, scrubbed from all logs, never put in timeline metadata, and never sent to a third-party AI: the optional LLM fallback receives only scrubbed text (no phone, email, pincode or name) and can only return a classification label.
* **STOP beats everything**, including human takeover.

## Run locally
```bash
cp .env.example .env            # add a sandbox key: curl -X POST $TMS_BASE_URL/v1/sandbox/tenants -d '{"name":"me"}' -H 'content-type: application/json'
cd backend && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/alembic upgrade head && .venv/bin/uvicorn app.main:app --port 8000      # API + workers
cd ../frontend && npm i && BACKEND_URL=http://localhost:8000 OPS_API_TOKEN=dev-ops-token npm run dev   # console on :3000
```
Or `docker compose up --build`. In the console open **System → Sync NDR feed** (or just press **Simulate failed delivery** in the header), then tap a language chip under *Play the customer* and watch the Rescue Receipt complete.

### Configuration (environment variables; see `.env.example`, never commit real values)
| Variable | Purpose |
|---|---|
| `DATABASE_URL` | `postgresql://…` in production (Render), SQLite by default locally. Alembic upgrades on container start. |
| `SECRET_KEY` | Derives the Fernet key for PII/credentials at rest. |
| `OPS_API_TOKEN` | Protects `/api/ops/*`; held server-side by the console proxy only. |
| `TMS_BASE_URL`, `TMS_API_KEY` | Dellivery sandbox (`https://d2fx6o52qv8n2b.cloudfront.net`); create a key with `POST /v1/sandbox/tenants`. Evaluation requests carry their own key. |
| `ENABLE_EVAL_ENDPOINTS`, `ENABLE_BACKGROUND_WORKERS`, `AUTO_OUTREACH` | Feature switches. |
| `REMINDER_DELAY_S`, `OPTOUT_SCOPE` | One reminder after this delay; opt-out matching `awb` (sandbox only) or `phone` (production). |
| `LLM_PROVIDER` (`none`/`anthropic`/`openai_compat`), `LLM_API_KEY`, `LLM_MODEL`, `LLM_BASE_URL` | Optional fallback classifier (Gemini free tier works). |
| `BACKEND_URL`, `OPS_API_TOKEN` (console, server-side) | Proxy target and ops token. |
| `CONSOLE_PASSWORD`, `CONSOLE_PUBLIC_READONLY` (console, server-side) | If set, the console is public **read-only** (masked data); state-changing actions and PII reveal require this password via HTTP Basic. `CONSOLE_PUBLIC_READONLY=false` requires it for everything. Unset = open (local dev only). |

**Database:** `cd backend && alembic upgrade head` (14 tables). Local tests use SQLite; the suite also passes on Postgres 16.

**Dataset:** the pack v1.1 is in `data/`. `ndr_events.jsonl` (generated PII) is git-ignored; fetch it from the official pack to run live evaluations.

## Evaluation endpoints (fixed contract)
`POST /api/eval/conversations` `{"awb","tms_api_key"}` → `{"conversation_id","messages":[{"text"}]}`
`POST /api/eval/conversations/{id}/messages` `{"text"}` → `{"messages":[{"text"}]}` (returns only after any TMS write **and** read-back verification). Enabled by `ENABLE_EVAL_ENDPOINTS=true`. Extras (additive): optional `message_id` for exact de-dup, `GET …/messages` for the transcript incl. reminders.

## Tests & evaluation
```bash
cd backend && .venv/bin/python -m pytest tests -q                    # 214 tests (fake TMS with failure injection, date pinned to a Monday so calendar rules are stable); 4 more are opt-in live tests
.venv/bin/python ../evaluation/run.py --mode offline                 # all 300 gold conversations
.venv/bin/python ../evaluation/run.py --mode live --limit 27         # real sandbox, rate-limited
.venv/bin/python ../evaluation/run.py --mode http --base-url https://ndr-backend.onrender.com   # full run through the public eval API (~1 h at 30 req/min)
LIVE_TMS=1 LIVE_TMS_API_KEY=… .venv/bin/python -m pytest tests/test_live_sandbox.py -s   # lost-response/concurrency on the REAL TMS
```
Reports land in `evaluation/reports/`. See [docs/evaluation.md](docs/evaluation.md) for results **and honest limitations** (the rules were developed against these 300 conversations, so offline numbers are not a held-out estimate).

## Deployment
**Live:** console https://ndr-console.onrender.com · backend/eval API https://ndr-backend.onrender.com (`/health`). Deployed on Render's free plan with Render Postgres: services sleep after ~15 min idle (first request then takes ~1 min) and the reminder scheduler only runs while awake; use `starter` plans (as in the Blueprint) for always-on.

`render.yaml` is a Render Blueprint (Postgres + backend + console, always-on `starter` plans because the reminder scheduler needs a live process): Dashboard → New → Blueprint → this repo; set `TMS_API_KEY` on the backend and the *same* `OPS_API_TOKEN` on both services. Migrations run on container start. Required env: see `.env.example`. Health: `GET /health`.

## AI usage log

**In the product:** customer messages are understood by rules (`backend/app/nlu.py`). An LLM is called only when the rules can't parse a message. It gets PII-scrubbed text and returns one label from a fixed list. It can't trigger a TMS write. It's off unless `LLM_PROVIDER` is set, and the live deployment uses Gemini's free tier.

**While building it** (Claude Code, Anthropic):

| Date | What AI did | What I did |
|---|---|---|
| 21 Dec | Helped with tests, docs and fixes | Wrote the core: TMS client, conversation state machine, NLU rules, policy, write-back; probed the sandbox; deployed |
| 22 Dec | Wrote the console redesign (`frontend/components/Desk.tsx`, `Workbench.tsx`, `RescueReceipt.tsx`, `Pulse.tsx`, `CommandPalette.tsx`, `DemoLauncher.tsx`), the close-case endpoint and its tests, `docs/ux-redesign.md`, screenshots | Set the goal and users, reviewed each screen, tested the demo flow on the live site, asked for fixes (escalation wording, auto-open bug) |
| 23 Dec | Helped with the audit reports in `docs/final-audit/`, adversarial test cases and fixes | Decided what to fix, ran the live sandbox checks, configured the console password |
| 25 Dec | Pinned the test date (suite failed on Fridays because "day after tomorrow" lands on a Sunday), drafted `ARCHITECTURE.md` and these README sections | Reviewed and edited before committing |

## Limitations
No real WhatsApp/voice integration; delivery completion isn't observable via the TMS; NLU is rule-based (robust to the supplied phrasing, weaker on free-form language) with an optional LLM fallback for messages the rules don't understand (tested live with Gemini's free tier, which is rate-limited and occasionally unavailable, in which case the bot asks a clarifying question); out-of-order delivery of customer messages can't be detected without sequence numbers (messages are processed serially per conversation).
