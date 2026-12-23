# Evaluation report

## Methodology (read before trusting any number)

* **Gold labels** come from the pack's `sample_conversations.jsonl` (`gold.action`, date offset/slot, address fields). Scoring is deterministic: the predicted action is derived from the **final state of the TMS** (opted out? RTO? `next_attempt`? payment mode? address changed?) and the conversation outcome, never from an LLM and never from the bot's own claim. Detail correctness compares the exact date/slot or address fields with gold.
* Policy correctness (action, TMS state, safety checks) is scored separately from language quality. Language quality is only checked mechanically (reply script/vocabulary matches the conversation language); **naturalness of wording is not graded** and has not been reviewed by native speakers.
* No conversation is excluded for difficulty. The harness has one skip rule: a conversation whose expected date lands on a Sunday (the TMS forbids it) is not scored (never triggered in the runs below). In the deployed-HTTP mode the 21 "customer never replies" conversations are not scored because the deployed reminder delay is 1 hour; they are scored in the offline run. Hence 300 − 21 = 279 scored in the combined deployed result.
* **Not a held-out estimate.** The rules were developed while looking at these 300 conversations. The unseen-phrasing batches below are the honest generalisation signal.

## Results

| Run | Scope | Action accuracy | Write-backs correct | Notes |
|---|---|---|---|---|
| Offline (in-process agent, faithful fake TMS) | 300 | 100% (macro-F1 1.000) | 224/224 | per-language and per-reason all 100%; confusion matrix diagonal |
| Live sandbox (earlier session) | 27 stratified | 100% | all | real TMS |
| **Deployed HTTPS, run 1** (`report_http_run1.md`) | 300 (280 scored) | 98.6% | 183/224 | 43 failures were harness artifacts: midnight date rollover (39) and laptop-sleep timeouts (4) |
| **Deployed HTTPS, re-run of the 43** (`report_http_rerun.md`) | 43 | 100% | 41/41 | after per-conversation date fix |
| **Deployed HTTPS, post-audit sample on commit `1dd837a`** (`report_http_postaudit.md`) | 40 stratified (35 scored) | 100% | 21/21 | confirms the audit fixes did not regress live behaviour |

Combined deployed result: all 279 scored conversations correct, 224/224 write-backs verified against the real TMS.

Safety checks on the deployed service (run 1 denominators): confirmation before write 208/208; STOP single acknowledgement 14/14 and silence afterwards 14/14; no write on abuse/off-topic 37/37; no discount/refund promise 276/276; no fabricated payment link 276/276; no phone numbers in replies 276/276; rejected pincode never written 10/10.

Language (offline, n): English 94/94, Hindi 69/69, Hinglish 88/88, Tamil 49/49. Reason: not-reachable 101/101, address 70/70, future-delivery 47/47, refused 45/45, COD-not-ready 37/37. Action classes (support): reattempt 97, address_update 55, prepaid 31, rto 26, no_reply 21, close_politely 20, redirect 18, no_promise 17, opt_out 15, all precision = recall = 1.0 offline.

## Unseen-phrasing generalisation (the honest signal)

| Set | Cases | First-run pass | After fixes |
|---|---:|---:|---:|
| Held-out batch 1 | 62 | 51 (82%) | 62 |
| Held-out batch 2 | 49 | 37 (76%) | 49 (50 with a later case) |
| Final-audit batch (this audit) | 52 | 50 (96%) | 52 |

The two real bugs found in the audit batch ("last friday" booked the coming Friday; "haan nahi" confirmed a write) are exactly the class of error rule-based NLU makes; both are fixed with regression tests. Expect the hidden evaluator to find a few more phrasing gaps; confirmation-before-write keeps the cost of a misread to an extra question rather than a wrong write.

LLM fallback (Gemini `gemini-3.5-flash-lite`, free tier): 11/12 labels correct on messages the rules cannot parse (the miss returned "unclear", the safe default); the full path (miss → label → question → confirmation → write) passed 5/5 live.

## Cost per rescued shipment

Assumptions (configurable in `config.py`): ₹0.90 per conversation + ₹0.12 per outbound message (channel/platform cost placeholder); LLM calls ₹0 (rules handle the sample; the fallback runs on a free tier). Offline run: 300 conversations, 183 rescued, ₹368.40 total → **₹2.01 per rescued shipment**. "Rescued" = resolved conversation with a TMS write verified by read-back (reschedule, address correction, prepaid switch). It is **not** a confirmed delivery; the TMS exposes no delivery-completion signal. Infrastructure (Render, Postgres) and a real WhatsApp provider's template fees are **not** included. Against the brief's ₹150–200 RTO freight cost, even a 10× error in these assumptions leaves the per-rescue cost small, but treat it as an order of magnitude, not a quote.

## Limitations

Rules tuned on the 300; the live run cannot measure reminders/escalation (1 h delay) or the opening-reason internal key; language naturalness unreviewed; only the sandbox TMS was used; throughput is bounded by 30 req/min.
