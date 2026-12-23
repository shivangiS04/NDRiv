# Integration and end-to-end test report

Environment: local Python 3.11 (SQLite, fake TMS with failure injection), the **real sandbox TMS**, and the **deployed Render service** (commit `1dd837a2c604`, Postgres 16).

## Test suite

`pytest backend/tests`: **208 passed, 4 skipped** (2 live-LLM, 2 live-sandbox: opt-in). Earlier session: the suite also passed 34/34 on Postgres 16. Live opt-in tests were run separately and passed: `test_live_sandbox.py` 2/2 (against the real TMS), `test_llm_live.py` 2/2 (real Gemini).

## The 20 required scenarios

| # | Scenario | Automated (fake TMS) | Real/deployed evidence |
|---|---|---|---|
| 1 | Unavailable → reschedule → TMS verified | `test_unavailable_reschedule_writes_tms` | Deployed: Hinglish "kal subah" → `REATTEMPT_SCHEDULED` 22 Dec morning, read back |
| 2 | Wrong address → pincode check → TMS | `test_address_flow_rejects_bad_pincode_then_updates`, `test_unserviceable_pincode_not_written` | Deployed eval: 55 address cases, bad pincode never written 10/10 |
| 3 | Address + landmark in one message | held-out `a1–a3`, `l2`, `l3` | eval gold includes landmark field (exact match) |
| 4 | Did not order | held-out `p4` | eval `CUSTOMER_REFUSED` → rto cases |
| 5 | Refuses | `test_refusal_rto_after_confirmation` | eval rto 26/26 |
| 6 | Prepaid | `test_prepaid_flow` | eval prepaid 31/31 |
| 7 | No reply → exactly one reminder | `test_exactly_one_reminder_then_escalation`, `test_concurrent_reminder_workers_send_exactly_one` | offline eval; not measurable live (1 h delay) |
| 8 | STOP | `test_stop_*`, audit `t1–t9` | Deployed: TMS `opted_out=true`, silence after (eval 14/14, probes) |
| 9 | Abusive customer | `test_abuse_polite_close_no_write` | eval close_politely 20/20 |
| 10–13 | English / Hindi / Hinglish / Tamil | `test_hindi_tamil_hinglish_languages`, 3 language-switch tests | Deployed: Hinglish and Tamil reschedules verified; eval by language |
| 14 | Changes mind | `test_customer_changes_mind_before_confirm`, `m1/m2/c1–c4` | — |
| 15 | Duplicate NDR event | `test_duplicate_ndr_single_conversation`, `test_duplicate_webhook_and_poll_events` | Deployed: restart of same AWB returns same conversation |
| 16 | Duplicate customer message | `test_duplicate_message_id_is_idempotent`, `test_confirmation_repeat_does_not_double_book` | Deployed: replayed `message_id` returned identical reply |
| 17 | Lost TMS write response | `test_lost_write_response_reconciled_without_duplicate` | **Real TMS**: `test_lost_write_response_on_real_tms_never_double_books` passes: TMS committed, response dropped, 1 POST, 1 booking |
| 18 | Concurrent reschedules | `test_concurrent_executes_single_write`, `test_rapid_messages_single_write_no_error` | **Real TMS**: 5 concurrent → 1 POST, 1 booking |
| 19 | Human takeover | `test_human_takeover_pauses_ai_and_resume`, `test_stop_overrides_human_takeover` | Deployed: AI silent during takeover, operator message, STOP won, resume 409, timeline names the operator |
| 20 | Restart mid-conversation | `test_recovery_after_restart` | Deployed: backend restarted (new process in logs) after the proposal; "haan confirm" completed the write once |

## Evaluator contract checks (deployed)

* `POST /api/eval/conversations` with a real AWB and key: 200, `{"conversation_id","messages":[{"text"}]}`, correct language and reason-specific opening; the same AWB again returns the same conversation.
* `POST /api/eval/conversations/{id}/messages`: returns after the TMS write and read-back (observed 0.4–15 s depending on sandbox 5xx retries); body has only `messages[].text`; no debug fields, prompts, PII or credentials.
* Errors: 401 bad TMS key, 404 unknown AWB/conversation, 422 invalid body, 502 TMS unavailable after retries.

## Known gaps

No automated browser tests; the 20-scenario table mixes fake-TMS tests and live probes as shown; no load test was run against production (by instruction).
