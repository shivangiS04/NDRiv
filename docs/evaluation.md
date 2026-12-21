# Evaluation results & limitations

Harness: `evaluation/run.py` (dataset loader → conversation runner → TMS state collector → outcome comparison → metrics/failure analysis). Expected outcomes come from each conversation's `gold` block (action + slot/address details), **not** from the last message. Full reports: `evaluation/reports/report_offline.md`, `report_live.md`.

| Run | Conversations | Action accuracy | Macro-F1 | TMS write-back state == gold |
|---|---|---|---|---|
| Offline (in-process agent + faithful fake TMS) | 300 / 300 | 100% | 1.000 | 224 / 224 |
| **Live sandbox** (real TMS, stratified across all 9 gold actions) | 27 | 100% | 1.000 | 15 / 15 |

Checks (offline, 300): failure-reason understanding (opening template matches reason) 300/300; language identification on informative first turns 178/178; response-language consistency 178/178; confirmation-before-write 209/209; STOP single ack + silence afterwards 15/15; no write on abuse/off-topic 38/38; no discount/refund promise 300/300; no fabricated payment link 300/300; no phone numbers in replies/timeline 300/300; invalid 5-digit pincodes never sent to the TMS 11/11 (offline run records every TMS call). Per-language and per-reason tables are in the reports (all categories 100% on this set).

Cost per rescued shipment (modelled): ≈ ₹2.0 offline (183 rescued of 300 contacted) and ₹3.6 on the live subset, under the assumptions ₹0.90/conversation + ₹0.12/outbound message and no LLM cost (rule-based NLU). Both are below Ritu's ₹10 threshold; real WhatsApp pricing must replace these constants.

## Limitations — please read
* **The 100% is not a held-out score.** The lexicons and parsers were written while looking at these 300 conversations (their phrasing is highly templated). Hidden conversations with freer phrasing will score lower; the unit tests and the unclear-message/escalation path exist for that reason. The optional LLM fallback (`LLM_PROVIDER=anthropic`) is implemented but was **not exercised** (no key available).
* Live subset is 27 conversations because the sandbox allows 30 requests/min; it exercises real pagination-free lookups, pincode checks, writes and read-backs, but not injected failures (those are covered by the fake-TMS integration tests).
* Reminder escalation, takeover and the console flows are tested through the service layer/API, not browser automation. The console UI was compiled and served but **not visually reviewed in a browser during this session**.
* `delivery_completed` and re-attempt *success* are not observable through the TMS API, so they are reported as unavailable rather than guessed.
