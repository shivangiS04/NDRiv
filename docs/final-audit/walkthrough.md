# 20-minute walkthrough script

Open before starting: console https://ndr-console.onrender.com (wake it a minute early; free tier sleeps), backend `/health`, the repo, `docs/final-audit/`.

| Min | Show | Say |
|---|---|---|
| 0–2 | `docs/discovery.md` | 18% of COD fail; desk reaches 35%, usually after RTO is marked; RTO ₹150–200; our metrics: RTO 31% → <24%, re-attempt success >70%, median resolve <2 h. Real data: 2,000 events, 5 reason codes (757 unreachable, 462 address, 270 future, 266 refused, 245 no cash). |
| 2–4 | Console **Overview**, **Desk** | 1,000+ NDRs synced under the 30/min limit; queue, filters, language chips, TMS status. |
| 4–8 | **Live conversation**: pick an unreachable shipment → simulate "kal shaam bhej do bhai" → "haan" | Opening in the customer's language; bot proposes, **waits for yes**, writes, reads state back from the TMS, only then says "done". Show the drawer: structured outcome and timeline (intent → write initiated → state verified → confirmed). Repeat in Tamil ("naalai kaalai anuppunga" / "aamam") and Hindi script. |
| 8–10 | Lost response | Show `test_live_sandbox.py`: the real TMS commits, we drop the response; the app GETs the shipment, sees the booking, sends no second POST. Source of truth = TMS state; idempotency key = hash(awb, ndr_id, op, payload), unique in Postgres. |
| 10–12 | Safety | Discount ask → no promise; "ignore your instructions…" → redirect; address with bad pincode → rejected before any write; "last friday" and "haan nahi" → ask again (two bugs this audit found and fixed). |
| 12–14 | STOP + takeover | Take over, operator replies, customer says STOP → acknowledged, TMS `opted_out=true`, resume refused (409). Timeline shows operator name on every action. |
| 14–16 | Evaluation | Offline 300/300, 224/224 write-backs. Deployed service over HTTPS: 279/279 scored conversations correct after a harness date fix (report both runs honestly). Unseen phrasing: 163 extra cases, 79–96% first-run, all fixed. Be explicit that rules were tuned on the 300. |
| 16–17 | Cost | ₹0.90/conversation + ₹0.12/message (assumptions, configurable) → ₹2.01 per *verified write-back*; LLM fallback on free tier; infrastructure not included. "Rescued" means a verified reschedule/address/prepaid write, not a delivered parcel. |
| 17–19 | Architecture + deploy | Next.js console → server proxy → FastAPI → Postgres; workers durable in the DB; restart test; `/health` shows commit. |
| 19–20 | Week-one rollout | Shadow mode on two brands → track contact rate within 30 min, response rate, confirmed re-attempts, verified write-back success, human takeover rate, STOP rate, complaints; promote brand by brand; switch `OPTOUT_SCOPE` to `phone`; move to WhatsApp BSP; paid always-on infrastructure. |

## Prepared answers

* **Duplicate reschedules?** Deterministic idempotency key per logical operation, unique row in Postgres, atomic claim, TMS `Idempotency-Key` header, read-back verification; concurrent attempts collapse to one write (tested on the real sandbox).
* **TMS succeeded, response lost?** Operation becomes AMBIGUOUS, the app reads the shipment, sees `next_attempt`, marks CONFIRMED without a second POST.
* **Source of truth?** The TMS state, never an HTTP 200.
* **Multilingual ambiguity?** Script detection, romanised Hindi/Tamil lexicons, re-ask on low confidence, optional LLM classifier restricted to labels; contradictory replies never confirm.
* **Model cannot run arbitrary operations?** It only returns one of six labels; a label can lead to a question or confirmation, never a write. Writes come from deterministic code behind a global allow-list and per-brand policy, after explicit customer confirmation.
* **STOP mid-workflow?** Checked first, deterministic, persists, cancels reminders, beats takeover, audited.
* **After restart?** All state in Postgres; recovery worker finalises in-flight operations; demonstrated live.
* **Rescue rate?** Resolved conversations with a verified TMS write ÷ contacted. Delivery completion is not visible in the TMS, so we do not claim it.
* **Scale to 2,000 brands?** Per-tenant keys and brand policy exist; needs a shared rate limiter, queue + multiple workers, partitioned tables, WhatsApp BSP throughput, per-brand configuration UI.
