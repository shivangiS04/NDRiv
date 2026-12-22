# Technical walkthrough (20 min)

| Min | Segment | What to show |
|---|---|---|
| 0–2 | Problem & discovery | `docs/discovery.md`: 2,000 NDR events, 5 reason codes, the ₹150–200 RTO cost, and the probed fact that **a different Idempotency-Key double-books a courier**. |
| 2–5 | Architecture | README diagram. Rule-first NLU + policy engine decide; `OperationManager` writes; the LLM is optional and cannot act. Postgres/SQLite, per-conversation lock, Alembic. |
| 5–7 | NDR ingestion | System → *Sync NDR feed*. Paginated (50/page), 26 req/min limiter (limit is 30), upsert on `ndr_id` ⇒ duplicate webhook/poll events are no-ops (`tests/test_tms.py::test_duplicate_webhook_and_poll_events`). |
| 7–11 | Live conversation | Header → *Simulate failed delivery* (or Desk → Backlog → *Rescue*) on a Tamil/Hindi NDR; use the language chips under *Play the customer*. Reply "நாளை மாலை" → confirmation prompt (nothing written yet) → "ஆம்" → TMS write → read-back → "done". Then Hinglish, wrong pincode (`41102` rejected before any write, `GET /v1/pincodes` before address write), abuse, STOP. |
| 11–12 | Structured outcome | Right-hand pane: **Rescue Receipt** (six verified steps), *What the AI understood* (outcome + raw JSON, `tms_verified` flag), masked customer details. |
| 12–14 | Lost-response demo | `pytest tests/test_tms.py -k lost_write -s`: TMS applies the write, response is lost → op goes `UNKNOWN → RECONCILING`, state read back, `CONFIRMED` **with exactly one write call and one timeline entry**. |
| 14–16 | Console + takeover | Desk → *Yours* lane (escalation banner says why), press `T` to take over (AI paused, inbound messages stored), operator message, Resume AI or *Close case* (audited, no TMS write); bulk *Select → Close* for clean-up; STOP still overrides takeover. |
| 16–17 | Safety & privacy | Masked UI, `Reveal PII`, scrubbed logs, encrypted PII, no promises, prompt-injection test. |
| 17–19 | Evaluation | `evaluation/run.py`: 300 gold conversations; per-language/per-reason; *state the limitation: rules were developed against this set*. |
| 19–20 | Trade-offs & rollout | See below. |

## Prepared answers
* **Why this architecture?** Deterministic policy + state machine for anything consequential; language understanding is cheap, auditable rules; an LLM is a replaceable, constrained fallback. Cost ≈ ₹2/rescued shipment vs. ₹10 budget.
* **Ambiguous messages?** Unclear counter; re-ask the *current* question; after 3 → human. Yes/no both present → leading "no/nahi/नहीं" wins, otherwise treated as yes only inside a confirmation step.
* **Prevent duplicate reschedules?** One idempotency key per logical op + unique DB constraint + conditional-UPDATE claim + same key on any re-send + read-back reconciliation. A second, different reschedule request after success is routed to a human instead of overwriting.
* **TMS returns 500?** Reads: retried with backoff+jitter (Retry-After honoured). Writes: *not* blindly retried; reconcile first, then re-send with the same key. Still unverified ⇒ customer is told it's pending, op parked as `RETRYABLE`, recovery worker finishes it, and only then is the customer told "done".
* **Write succeeded, response lost?** See demo; GET shows the target state ⇒ `CONFIRMED` without re-sending.
* **LLM unauthorised actions?** Impossible by construction: actions only come from policy states after an explicit confirmation, and brand config can only narrow the global allow-list.
* **Hindi/Hinglish/Tamil?** Script detection + Roman-Hindi lexicon; separate template per language; replies follow the customer's latest language; native-script and Roman input both parsed (dates `परसों/parso/நாளை மறுநாள்`, slots, address landmarks `के पास / ke paas / அருகில்`).
* **STOP?** Highest priority; local opt-out committed first, reminders cancelled, one ack, TMS `opt-out` (idempotent), silence afterwards, survives takeover.
* **Operator takeover?** `HUMAN_HANDOFF` status under the same per-conversation lock ⇒ AI and human can't both answer; all actions in `operator_actions` + timeline.
* **Week-one metrics?** Response rate, time-to-first-contact (<30 min), reschedule success (verified), re-attempt success (needs courier feedback — not in TMS API today), escalation reasons, write-back failure/reconcile rate, opt-out rate, cost per rescue.
* **2,000 brands?** Brand config rows (done); tenant-scoped data and credentials (done); next: Postgres partitioning, queue-based workers instead of in-process loops, per-tenant rate-limit pools, webhook ingestion at scale.
* **Limitations?** See README (simulated channel, rule NLU, no delivery-completion signal, shared-phone sandbox opt-out scope).

## Rollout plan
Week 0: shadow mode (read NDRs, draft messages, no sends) on one brand · Week 1: live on 10% of that brand's NDRs, desk monitors every chat · Week 2: all NDRs for pilot brands, human takeover SLA · Week 3: add BSP/WhatsApp templates approval, voice fallback for no-reply · Week 4: review RTO 31%→<24%, re-attempt success >70%, median resolution <2 h; decide expansion.
