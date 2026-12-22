# Acceptance checklist

Status legend: PASS = exercised by an executed test/run (evidence given) · PARTIAL · FAIL · NOT TESTED.

| Requirement | Implementation | Test performed | Result |
|---|---|---|---|
| M1 Discovery | `docs/discovery.md` | Written from pack + probed sandbox behaviour | PASS |
| M2 TMS client: auth, pagination, rate limit, retries | `backend/app/tms/client.py` | `tests/test_tms.py` (pagination/empty page, 500+timeout retry, give-up, 429 Retry-After, limiter cap); live sandbox runs | PASS |
| M2 Idempotent write-back, ambiguous-write reconciliation, concurrency, restart recovery | `backend/app/tms/ops.py` | `test_lost_write_response_reconciled_without_duplicate`, `test_500_before_apply_retried_with_same_key`, `test_concurrent_executes_single_write`, `test_recovery_after_restart`, `test_persistent_failure_never_claims_success` (34 tests passed, repeated runs) | PASS |
| M2 Event ingestion (poll + webhook, dedupe, checkpoint) | `intake.py`, `main.py` webhook | `test_sync_pages_full_feed`, `test_duplicate_webhook_and_poll_events`; real feed sync of 100 events via console proxy. Webhook payload shape is undocumented; real TMS webhook delivery NOT TESTED | PARTIAL |
| M3 Multilingual failure-specific agent + structured outcomes | `agent.py`, `nlu.py`, `templates.py` | `tests/test_flows.py` (20 flows incl. hi/ta/hinglish, changes mind, bad pincode, discount, injection); 300-conv eval | PASS (first-run unseen-phrasing 88/111 (79%) over two batches, all passing after fixes; see evaluation.md) |
| M3 Reminder exactly once | `worker.py` | `test_exactly_one_reminder_then_escalation`, `test_reminder_not_sent_after_reply` | PASS |
| M4 Verified write-back + timeline | `ops.py`, `timeline.py` | Live sandbox eval 27/27 state matches gold; timeline events asserted in tests | PASS |
| M5 Console: dashboard, queue, detail, takeover, analytics, system health, brand settings | `frontend/`, `api_ops.py` | `next build` + type-check succeed; ops endpoints exercised via proxy (overview, shipments, sync); takeover/resume/operator-message via service tests | PARTIAL (UI not visually reviewed in a browser; no browser automation) |
| M6 PII masking, STOP, safety policies | `pii.py`, `agent.py`, `policy.py` | `test_stop_*`, `test_logs_do_not_leak_pii`, discount/injection tests, eval PII checks | PASS |
| G1 Evaluation harness (300 conv) | `evaluation/` | offline 300/300; live sandbox 27/27; deployed service over public HTTPS 279/279 scored (224/224 TMS write-backs), after a harness date fix, 21 no-reply cases measured offline only | PASS (not held-out) |
| G2 Brand configuration | `policy.py`, Brand Settings UI, `PUT /api/ops/brands/{id}` | Policy narrowing enforced in code; no dedicated automated test for brand edits | PARTIAL |
| Bonus 1 Pincode serviceability | `agent._address_next` calls `GET /v1/pincodes` before any address write | `test_unserviceable_pincode_not_written`, live eval address cases | PASS |
| Bonus 2 Hindi/Tamil scripts | `templates.py` | `test_hindi_tamil_hinglish_languages`, eval language checks | PASS |
| Bonus 3 Voice | — | Not built (no provider) | NOT IMPLEMENTED (intentional) |
| Evaluation API contract | `api_eval.py` | Both endpoints called over public HTTPS (https://ndr-backend.onrender.com) against the real sandbox on 2026-12-21: Hinglish reschedule, Tamil reschedule, STOP (TMS `opted_out=true`); TMS state read back after each | PASS |
| Deployment (public HTTPS, Postgres) | `Dockerfile`s, `render.yaml`, Alembic | Live on Render (free plan): backend https://ndr-backend.onrender.com, console https://ndr-console.onrender.com, Render Postgres 16. Alembic ran on boot; `/health` ok (DB + 3 worker heartbeats); ops API 401 without token; TMS sync ingested 1,000+ NDRs under the rate limit; backend restarted mid-conversation and the conversation completed with a verified TMS write | PASS (free tier: sleeps after ~15 min idle, so first request after idle is slow and reminders only fire while awake) |
| Documentation | README, discovery, walkthrough, evaluation | — | PASS |
