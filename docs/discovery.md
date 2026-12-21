# M1 — Discovery & Scoping: Dellivery NDR Rescue

*Sources: client brief, kick-off transcript, 2,000 NDR events, 300 gold conversations, TMS sandbox docs and probing. Nothing here is assumed beyond those.*

## Personas
- **Ritu Malhotra, Head of Last-Mile Ops**: wants a screen with every conversation, a rescue count, and cost per rescued shipment (finance threshold ₹10).
- **Fatima, NDR desk lead (40 agents, Gurugram)**: needs to jump into any conversation; her team currently ends abusive chats politely.
- **Karan, TMS engineer**: owns the flaky, rate-limited sandbox; cares that retries never double-book a courier.
- **End customer**: COD buyer replying in English, Hindi (Devanagari), Hinglish (Roman) or Tamil.

## Today's workflow and pain
NDR desk calls from a spreadsheet; reaches ~35% of customers, usually after the courier has already marked RTO. ~18% of COD shipments fail first attempt; each RTO costs ₹150–200 (two-way freight). Pilot RTO rate 31% → target <24%.

## Failure categories (2,000 events)
| reason_code | n | courier remarks |
|---|---|---|
| CUSTOMER_NOT_REACHABLE | 757 | phone off / no answer |
| ADDRESS_ISSUE | 462 | pincode mismatch 176, house no. missing 151, landmark needed 135 |
| FUTURE_DELIVERY_REQUESTED | 270 | asked to come later |
| CUSTOMER_REFUSED | 266 | refused 136, "says not ordered" 130 |
| COD_NOT_READY | 245 | no cash |
All events are COD; 31% have no preferred language (hi 34%, en 23%, ta 13%).

## TMS facts (probed, not assumed)
Bearer auth; `GET /v1/ndr` paginated 50/page with `next_page`, `?awb=`; limit 30 req/min (429 + Retry-After); 5xx are transient. Writes: `reattempt` (today..+3 days IST, not Sunday), `address` (6-digit pincode, else `BAD_PINCODE`), `payment-mode` (TMS itself issues the payment link), `rto`, `opt-out`. **`Idempotency-Key` replays return `Idempotent-Replay: true`; a *different* key re-books** (confirmed: two reattempts → two timeline entries) — hence one stable key per logical operation. Webhooks exist but drop events → polling is the source of truth. AWBs/NDR ids are tenant-specific. No "delivered" status is exposed.

## Proposed automated flow
NDR polled/received → validated + deduped → classified by `reason_code` → opening message in the customer's language within minutes → NLU extracts day/slot/address/intent → deterministic policy validates → **explicit customer confirmation** → idempotent TMS write → state read back from TMS → only then "done" is said → structured outcome + timeline. One reminder if silent, then hand to ops.

## Success metrics (and what each is *not*)
Contacted ≠ responded ≠ resolved (customer-confirmed) ≠ TMS write verified ≠ **rescued** (verified reattempt / address fix / prepaid switch) ≠ delivery completed (not observable in TMS; never claimed). Also: response rate, re-attempt scheduling success, address-correction success, RTO-confirmation rate, median time to resolve (<2 h), human takeover rate, cost per rescued shipment, write-back success. An agreed reschedule is **not** a completed delivery.

## Scope / non-scope
In: chat agent (simulated WhatsApp channel), 4 languages, reattempt/address/prepaid/RTO/opt-out write-back, ops console with takeover, evaluation harness, brand config. Out: real WhatsApp BSP integration (no credentials), voice calling (no sandbox provider), payment collection (TMS sends links), delivery-completion tracking.

## Risks & safety
Double-booked couriers (idempotency + reconcile-before-retry); lost write responses; PII leakage to third-party AI (rule-based NLU; any LLM call is optional, off by default, and receives scrubbed text); promises of refunds/discounts (templates cannot promise; discount asks get a fixed "can't offer" reply); STOP (highest priority, persisted, cancels reminders, calls TMS opt-out, survives human takeover); prompt injection (customer text is data; the LLM never executes actions); abusive customers (polite close, no write, flag for review).

## Human escalation
Triggered by: ≥3 unclear messages, unverifiable write, unserviceable/unverifiable pincode, brand policy forbidding the action, post-resolution change requests, no reply after the single reminder, abuse. Operators can take over any chat (AI paused, every action audited) and resume explicitly; a customer's STOP overrides takeover.
