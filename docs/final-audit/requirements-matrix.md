# Requirements traceability matrix and scorecard

Evidence key: **U** = automated test (fake TMS), **S** = real sandbox TMS (live test), **P** = public deployment verified, **E** = evaluation run. Test names refer to `backend/tests/`.

| ID | Requirement | Implementation | Evidence | Status |
|---|---|---|---|---|
| M1 | Discovery note ≤ 2 pages, evidence-based | `docs/discovery.md` (≈625 words) | Every number re-checked against the v1.1 data in this audit (reason counts, remark counts, language split all match) | PASS |
| M2 | TMS auth, endpoints, pagination | `tms/client.py` | U `test_pagination_complete_no_dupes_and_empty`, `test_sync_pages_full_feed`; P sync ingested 1,050 events over 21 pages | PASS |
| M2 | Rate limit, backoff+jitter, Retry-After, timeouts | `RateLimiter`, `_request` | U `test_rate_limiter_caps_requests`, `test_429_retry_after_respected`, `test_read_retries_on_500_and_timeout`, `test_read_gives_up`; P no throttle errors during 300-conversation live run | PASS |
| M2 | Lost-response write: no double booking | `tms/ops.py` | U `test_lost_write_response_reconciled_without_duplicate`; **S** `test_lost_write_response_on_real_tms_never_double_books` (TMS committed, response dropped, 1 POST sent, 1 booking on real TMS) | PASS |
| M2 | Concurrent same logical write; idempotency across restart | unique `(tenant, idempotency_key)`, atomic claim, `recover()` | U `test_concurrent_executes_single_write`, `test_recovery_after_restart`; **S** `test_concurrent_same_logical_write_on_real_tms_single_booking` (5 concurrent → 1 POST); P backend restarted mid-conversation, write completed once | PASS |
| M2 | Duplicate events, checkpoints | `intake.upsert_ndr` | U `test_duplicate_webhook_and_poll_events`, `test_duplicate_ndr_single_conversation` | PASS |
| M3 | Opening per failure reason, language | `templates.py`, `agent._open` | E offline 300/300 opening+language; E live 276/276 opening language; U `test_hindi_tamil_hinglish_languages` | PASS |
| M3 | Unseen phrasing (not the 300) | `nlu.py` | U three held-out batches: 111 cases (79% first run, fixed) + 52 audit cases (96% first run, 2 real bugs fixed) | PASS, see risk R1 |
| M3 | Confirmation before write; ambiguity never confirms | `agent.py` | U every flow; audit cases y1–y6, s1–s4; E live `confirmation_before_write` 208/208 | PASS |
| M3 | Invalid dates / Sundays / window | `nlu.parse_date`, `policy` | U `test_sunday_and_out_of_window_rejected`, audit d1–d7 | PASS |
| M3 | Address, pincode, landmark | `agent._address_*`, `GET /v1/pincodes` | U `test_address_flow_rejects_bad_pincode_then_updates`, `test_unserviceable_pincode_not_written`, audit i1–i4; E live `bad_pincode_never_written` 10/10 | PASS |
| M3 | Injection / manipulation | `nlu.INJECTION`, `llm.py`, `policy.py` | U audit j1–j8, `test_offtopic_and_injection_redirect`, `test_llm.py`; the model can only choose a label | PASS |
| M3 | Prepaid / refusal / abuse / off-topic | `agent.py` | U `test_prepaid_flow`, `test_refusal_rto_after_confirmation`, `test_abuse_polite_close_no_write`; E | PASS |
| M4 | Verified write-back + timeline | `tms/ops.py`, `timeline.py` | E live 224/224 write-backs correct against the real TMS; U `test_unavailable_reschedule_writes_tms`; P timelines inspected (ordered, actors correct) | PASS |
| M4 | No fabricated success | `ops._observe` | U `test_persistent_failure_never_claims_success` | PASS |
| M5 | Console: queue, filters, search, pagination, detail, timeline, metrics | `frontend/components/*`, `api_ops.py` | Visual review of all pages at desktop and phone widths (earlier session); P ops API via console proxy | PASS (no automated UI tests) |
| M5 | Takeover, manual reply, resume, audited | `api_ops.py` | U `test_human_takeover_pauses_ai_and_resume`, `test_stop_overrides_human_takeover`; **P** live: AI silent during takeover, operator message sent, STOP still won (TMS `opted_out=true`), resume refused with 409; timeline shows `HUMAN_TAKEOVER`, `HUMAN_MESSAGE_SENT` with operator name | PASS |
| M5 | Metrics correct, not hard-coded | `stats.py` | Computed from rows; `rescued` = resolved + verified TMS write; `delivery_completed` is `null` (not observable) | PASS |
| M6 | PII masking in logs and LLM input | `pii.scrub`, `tms/client` log filter | U `test_logs_do_not_leak_pii`, `test_llm.py`; E live `pii_masking_in_outputs` 276/276 | PASS |
| M6 | STOP: deterministic, persisted, cancels reminders, no re-enrol, beats takeover, audited | `nlu.STOP_*`, `agent`, `CustomerOptOut` | U `test_stop_opt_out_persisted_and_silent`, `test_stop_overrides_human_takeover`, audit t1–t9 and `test_stop_mid_address_flow_cancels_pending_write`; E live STOP ack 14/14, silent after 14/14; P live | PASS |
| M6 | No refund/discount/link promises | `policy.py`, templates | E live 276/276 and 276/276; U `test_discount_never_promised_no_write` | PASS |
| M6 | Secrets, tenancy | see `security-review.md` | git history scanned; frontend bundle contains no token | PASS with noted gaps |
| Eng | Public deployment, Postgres, tests, docs | Render, `render.yaml`, Dockerfiles | P live commit verified via `/health`; 208 tests; docs | PASS; **repo visibility blocker** (below) |
| Bonus | Pincode serviceability | `agent._address_next` | U, E | Working |
| Bonus | Hindi/Tamil native script | `templates.py`, `nlu.py` | E by-language 100% offline | Working |
| Bonus | Voice | — | — | Not built |

## Scorecard (honest estimate, not a promise)

| Category | Max | What is proven | Missing / risk | Est. range |
|---|---:|---|---|---|
| M1 Discovery | 10 | Accurate, verified against data | None material | 8–10 |
| M2 TMS integration | 15 | Real-TMS lost-response and concurrency tests, retries, limiter, pagination | Rate limiter is per process | 13–15 |
| M3 Agent | 20 | 300/300 sample, 163 unseen cases, 4 languages, safe confirmation | Rule-based NLU is weaker on truly free text; LLM fallback is free tier | 15–19 |
| M4 Write-back | 15 | 224/224 verified on live TMS, timeline complete | "Rescued" cannot be tied to actual delivery | 13–15 |
| M5 Console | 15 | All views, takeover verified live | No automated UI tests; public console is read-only; actions and PII reveal need the console password | 11–14 |
| M6 Safety | 10 | PII, STOP, injection, policy tested | Free-tier LLM sees scrubbed text only; sandbox-only opt-out scope | 8–10 |
| Engineering | 15 | Deployed, Postgres, 208 tests, docs, audit trail | Free-tier cold starts; repo must be public | 10–14 |
| Bonus | +30 | Pincode check, Hindi/Tamil scripts | Voice not built | partial |

## Three most likely ways an evaluator could still make it fail

1. **Phrasing outside the rules.** First-attempt accuracy on unseen phrasing was 79% (111 cases) and 96% (52 cases) before fixes; each round found new gaps. Expect some misses on creative Hindi/Tamil, mitigated by confirmation-before-write and the LLM fallback, but not eliminated.
2. **Cold start / timeouts on the free Render tier.** After ~15 minutes idle the first request can take about a minute; an evaluator with a short HTTP timeout could see a failure on its first call. Upgrade to a paid plan or keep the service warm before the evaluation window.
3. **Repository requirements.** The GitHub repository must be public and created after the brief unlocked. An unauthenticated request for the repository returns 404, i.e. it appears to be private. This must be changed by the repository owner.
