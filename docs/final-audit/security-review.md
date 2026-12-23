# Security and privacy review

Scope: the deployed system (backend, console, Render config) and the public repository. Method: source review, history scan with the real secret values, live probes, tests.

## Findings and status

| # | Finding | Severity | Status |
|---|---|---|---|
| S1 | Secrets in Git history | P0 check | **Clean.** Every secret value from `.env` (TMS key, Render key, LLM key, ops token, secret key) searched with `git grep -F` across all commits: none present. Generic key patterns (`rnd_`, `AIza`, `AQ.`, `sk-`) none; the only `tms_…` match is a fake fixture in `test_tms.py`. |
| S2 | Customer PII in Git | P0 check | **Clean.** `ndr_events.jsonl` (generated names/phones/addresses) is git-ignored and never committed. `sample_conversations.jsonl` contains no phone numbers/emails. No local DBs or logs tracked (`*.log`, `*.db`, `.env` ignored). |
| S3 | API token in browser | P0 check | **Clean.** `OPS_API_TOKEN` is read only in the Next.js server route (`frontend/app/api/[...path]/route.ts`); no `NEXT_PUBLIC_*` secrets. |
| S4 | Console open to anyone with the URL; its server proxy injects the ops token, so an anonymous visitor could edit brand policy, take over and message customers, close cases, trigger TMS syncs (burning the shared 30 req/min quota), create sandbox NDRs and reveal PII | **P1** | **Fixed (release 2).** `frontend/middleware.ts`: with `CONSOLE_PASSWORD` set the console is **public read-only** (pages and masked GET data stay open for reviewers); every state-changing request and PII reveal (`?reveal=true`) needs HTTP Basic auth. Enabled on the deployed console and verified on the public URL (anonymous reveal/sync/brand edit/takeover → 401; masked read → 200; with password → 200; `/health` open). The password is in the local `.env` and the Render service env only. |
| S5 | PII reveal in the console was not audited | P2 | **Fixed.** `?reveal=true` now writes a `PII_REVEALED` timeline event (actor OPERATOR, no PII in the event), at most one per 5 minutes per shipment. Test: `test_pii_reveal_is_audited_once_per_window`. |
| S6 | Reminder scheduler not safe across instances | P2 | **Fixed.** Reminder and escalation are claimed with a conditional `UPDATE … WHERE status='SCHEDULED'`; test `test_concurrent_reminder_workers_send_exactly_one` (4 concurrent workers → 1 reminder). |
| S7 | TMS rate limiter is per process | P2 | **Documented.** One backend instance in production; scaling out needs a shared limiter (e.g. Redis/Postgres token bucket). |
| S8 | `/api/eval/*` is unauthenticated | by design | The evaluator contract has no auth field except the TMS key. A conversation id is an unguessable UUID; each request carries the caller's own TMS key; tenants are keyed by key hash. |
| S9 | CORS `*` | P3 | Acceptable: no cookies/credentials; ops API requires a bearer token the browser never holds. |
| S10 | Error exposure | OK | Custom handlers return `{"error": …}`; unhandled errors return a generic 500 (no stack trace); debug off. |
| S11 | PII at rest | OK | Fernet encryption (key derived from `SECRET_KEY`), masked views by default, stable hashes for opt-out matching. |
| S12 | PII to the LLM | OK | `pii.scrub` removes phones, emails, pincodes and names before any model call; injection text is never forwarded; output restricted to a closed label set; tested in `test_llm.py`. |
| S13 | Logs | OK | Authorization headers and PII are scrubbed (`test_logs_do_not_leak_pii`). |

## STOP

Deterministic (upper-case STOP token, phrase lists in English, Hindi, Tamil, Hinglish and romanised Tamil, regexes), checked before any LLM or step logic. It persists a `CustomerOptOut`, sets the conversation to OPTED_OUT, calls the TMS opt-out and verifies it, cancels pending reminders, and every later message is ignored (`MESSAGE_IGNORED_OPTED_OUT`). Human takeover cannot resume an opted-out conversation (live: HTTP 409). Starting a new conversation for an opted-out customer creates a blocked conversation and an `OUTREACH_BLOCKED_OPTED_OUT` event. A booking made *before* STOP is not cancelled: STOP ends messaging; the courier attempt the customer already requested stays scheduled (documented behaviour).

## Residual risks

* The Gemini API key and the Render API key were pasted into chat during development and are stored in the local `.env`. **Rotate/revoke both** after the challenge.
* Free-tier LLM terms may allow provider-side logging of prompts; only scrubbed text is sent.
* The sandbox shares phone numbers across NDRs, hence `OPTOUT_SCOPE=awb` there; leaving it at `awb` in production would not block a customer across shipments.
