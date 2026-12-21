# Evaluation results & limitations

Harness: `evaluation/run.py` (dataset loader → conversation runner → TMS state collector → outcome comparison → metrics/failure analysis). Expected outcomes come from each conversation's `gold` block (action + slot/address details), **not** from the last message. Full reports: `evaluation/reports/report_offline.md`, `report_live.md`.

| Run | Conversations | Action accuracy | Macro-F1 | TMS write-back state == gold |
|---|---|---|---|---|
| Offline (in-process agent + faithful fake TMS) | 300 / 300 | 100% | 1.000 | 224 / 224 |
| **Live sandbox** (real TMS, stratified across all 9 gold actions) | 27 | 100% | 1.000 | 15 / 15 |

Checks (offline, 300): failure-reason understanding (opening template matches reason) 300/300; language identification on informative first turns 178/178; response-language consistency 178/178; confirmation-before-write 209/209; STOP single ack + silence afterwards 15/15; no write on abuse/off-topic 38/38; no discount/refund promise 300/300; no fabricated payment link 300/300; no phone numbers in replies/timeline 300/300; invalid 5-digit pincodes never sent to the TMS 11/11 (offline run records every TMS call). Per-language and per-reason tables are in the reports (all categories 100% on this set).

Cost per rescued shipment (modelled): ≈ ₹2.0 offline (183 rescued of 300 contacted) and ₹3.6 on the live subset, under the assumptions ₹0.90/conversation + ₹0.12/outbound message and no LLM cost (rule-based NLU). Both are below Ritu's ₹10 threshold; real WhatsApp pricing must replace these constants.

## Held-out phrasing check (unseen wording)
`backend/tests/test_heldout.py` holds 62 customer scripts written *after* the rules were tuned (English, Hindi in Devanagari, Hinglish, Tamil script and romanised Tamil; reschedule, address, prepaid, RTO, STOP, abuse, off-topic, discount demand, prompt injection, invalid pincode). Each is judged by the end state in the (fake) TMS, not by wording.

* **First run: 51 / 62 (82%).** Misses: digits in a reschedule ("in 2 days", "the 23rd") read as a house number; `STOP` mixed with other words was not honoured; romanised Tamil was unsupported; Tamil online-payment wording; landmark words like "saamne"/"pakkam".
* **After fixing those: 62 / 62.** The fixes are general (an upper-case STOP anywhere opts out; a message with a date/slot and no pincode/landmark is not an address; "not today" is not today), but because I fixed the exact misses, treat 62/62 as *regression coverage*, not a fresh held-out score. The honest estimate for truly new wording is the first-run figure (~82%) plus whatever the fixes generalise to; anything unrecognised goes to a clarifying question or ops escalation rather than a write.
* The 300-conversation offline eval was re-run afterwards: still 300/300, 224/224 write-backs.

**Batch 2 (`backend/tests/test_heldout2.py`, 49 harder cases):** typos and shorthand ("tomorow mornin", "tmw", "kl shaam"), emoji, mid-flow changes of mind, long multi-intent messages, 10 opt-out variants, 12 "must not write" cases (bare "yes", Sunday, 11pm, prompt injection, address without a house number), address and prepaid/RTO variants.
* **First run: 37 / 49 (76%).** The serious misses were opt-outs not honoured ("stop!!! no more msgs", "please remove my number", "msg nahi chahiye" — which was even read as a *return* request —, Hindi and Tamil "no more messages"), "haan sahi" stored as a landmark, a bare "yes" after half a schedule re-asking everything, and typo'd times/days. Fixed generally (STOP patterns, landmark yes-handling, ask only the missing half, abbreviations such as "opp." no longer split addresses). 49 / 49 after fixes; one test expectation of mine was wrong ("kal 4 baje" with no am/pm *should* ask which slot) and was corrected, not the bot.
* **Combined first-run score on unseen wording across both batches: 88 / 111 (79%).** Every miss was a safe failure (a clarifying question or no write) except the opt-out misses, which are now fixed and covered by tests. The suite totals 145 tests; 300/300 on the supplied set is unchanged.

## Limitations — please read
* **The 100% on the 300 is not a held-out score** (see the held-out section above for a first-run estimate of ~82%). The lexicons and parsers were written while looking at these 300 conversations (their phrasing is highly templated). Hidden conversations with freer phrasing will score lower; the unit tests and the unclear-message/escalation path exist for that reason. The optional LLM fallback (`LLM_PROVIDER=anthropic` or `openai_compat`, e.g. Gemini's free tier) is covered by mocked-HTTP tests (closed label set, PII masked before sending, no write from a label, injection never forwarded, brand policy still applies, failures degrade to a clarifying question, secrets never logged) but has **not been exercised against a live model**.
* Live subset is 27 conversations because the sandbox allows 30 requests/min; it exercises real pagination-free lookups, pincode checks, writes and read-backs, but not injected failures (those are covered by the fake-TMS integration tests).
* Reminder escalation, takeover and the console flows are tested through the service layer/API, not browser automation. The console was reviewed in headless Chromium (desktop 1440px: all 7 pages plus the conversation detail drawer, against live sandbox data; no console errors). Not covered: browser automation tests, and phone-width layouts (the console is a desktop ops tool; the detail drawer is cramped below ~600px).
* `delivery_completed` and re-attempt *success* are not observable through the TMS API, so they are reported as unavailable rather than guessed.
