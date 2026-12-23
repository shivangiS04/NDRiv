# Dataset audit: Dellivery pilot pack v1.1

## Provenance and version

The official v1.1 zip was downloaded from the URL in the brief into an isolated directory and compared by SHA-1 with the copy in the repository (`data/`) and with the copy in `~/Downloads/…dellivery_pack_v1`.

| File | v1.1 download | repo `data/` | Downloads copy |
|---|---|---|---|
| `client_brief.md` | 092e6d08 | identical | identical |
| `kickoff_transcript.md` | ae7ff799 | identical | identical |
| `ndr_events.jsonl` | 677a957e | identical (local only, git-ignored) | identical |
| `sample_conversations.jsonl` | a48e6770 | identical | identical |
| `README.md` | df48626e | **was the v1.0 README** (old sandbox host `d1koyi9gmfyw6w…`) | identical |

Finding: the four data files were already v1.1 byte-for-byte; only the pack README in the repo was stale (it named the old sandbox host and omitted the note that each key gets its own copy of the 2,000 events). Replaced with the v1.1 README. The application default `TMS_BASE_URL` already pointed at the v1.1 host `d2fx6o52qv8n2b.cloudfront.net`; no other reference to the old host remains.

## Statistics (computed, not assumed)

* **NDR events: 2,000.** No duplicate `awb` or `ndr_id`; no missing/empty fields except `customer.preferred_language` (null for 31%, by design); all 2,000 are `COD`; all pincodes are 6 digits; 10 cities, 10 brands; `attempted_at` 2026-12-11 to 2026-12-16; COD amount 199–1649; `attempt_no` 1 (985) / 2 (1,015).
* **Reasons:** CUSTOMER_NOT_REACHABLE 757, ADDRESS_ISSUE 462 (pincode mismatch 176, house number missing 151, landmark needed 135), FUTURE_DELIVERY_REQUESTED 270, CUSTOMER_REFUSED 266 (refused 136, "says not ordered" 130), COD_NOT_READY 245.
* **Preferred language in events:** hi 34%, en 23%, ta 13%, null 31%.
* **Sample conversations: 300**, valid JSON, no missing fields. Language: en 94, hinglish 88, hi 69, ta 49. Reason: NOT_REACHABLE 101, ADDRESS_ISSUE 70, FUTURE_DELIVERY 47, REFUSED 45, COD_NOT_READY 37. Turns per conversation: 0 (never replies) 21, 1 → 70, 2 → 198, 3 → 11. Devanagari appears in 102 turns, Tamil script in 77; zero U+FFFD replacement characters (encoding intact).
* **Gold actions:** reattempt 97, address_update 55, prepaid 31, rto 26, close_politely 20, redirect 18, no_promise 17, opt_out 15, no_reply 21 (derived from the per-class support in the evaluation reports).

Note: the failure reasons in the pack are the five above. The brief's generic list (unavailable / did not order / other) maps onto them (`CUSTOMER_REFUSED` covers "says not ordered"); the implementation follows the pack's codes.

## Privacy and redistribution

* The data is synthetic: identifiers are `NDRSAMPLE…` / `DLVSAMPLE…`, names/phones/addresses are generated, customer turns contain no phone numbers or emails (0 of 300 conversations).
* `ndr_events.jsonl` contains generated names, phone numbers and addresses for all 2,000 events. It is **git-ignored and was never committed** (verified: not tracked, and `git log --all` shows 0 commits ever touched it). It is needed only to seed local evaluation and is available from the official pack.
* `sample_conversations.jsonl` (no PII) is committed so the evaluation harness runs from a clean clone.
* The pack README states no licence or redistribution terms. We therefore keep the conservative position: raw event PII file excluded from Git; nothing from the dataset is shipped in frontend assets (verified: no `data/` import in `frontend/`).
