# UX redesign: from admin dashboard to "Rescue Desk"

*Grounded in `docs/discovery.md` (personas, volumes, costs), not generic assumptions.*

## Who, what, where (the template placeholders, filled in)
- **Primary users:** NDR desk agents (Fatima's team of ~40, Gurugram) and the Head of Last-Mile Ops (Ritu).
- **Core problem:** ~18% of COD shipments fail first attempt; each RTO costs ₹150–200. Desk staff reach ~35% of customers, usually after the courier has already marked RTO. The AI now does the chatting; humans must catch what it can't, and Ops must trust what it claims.
- **Context of use:** desktop, 8-hour shifts, high volume, time-boxed (a failed delivery is a ticking clock), multilingual customers (EN / हिन्दी / Hinglish / தமிழ்), occasional mobile check-ins by the lead.

## Phase 1: pain points → UI mechanisms
| # | Pain point (real, from the brief) | Old UI | New mechanism |
|---|---|---|---|
| 1 | **"What needs me, right now?"** 1,000+ rows, 7 tabs; Queue/Conversations/Shipments were the same table with different filters | Spreadsheet-like table, 11 columns | **Triage lanes** (Yours / AI / Waiting / Done / Backlog) with live counts, oldest-first, auto-opens the top item: zero clicks to the first actionable conversation |
| 2 | **Trust gap: "did the AI really fix it, or just say so?"** Ops can't audit intent vs. action | Outcome JSON + a separate ops table + a timeline | **Rescue Receipt**: one 6-step verified journey (failed → reached → understood → confirmed → written to TMS → read back & verified) with a stamp only when the TMS read-back matches |
| 3 | **Takeover under pressure:** why was this escalated? what do I say? Context switching between chat/customer/audit | Take-over buried under the chat | **"Why you're here" banner** (from timeline meta), one-key takeover (`T`), composer appears in place, AI auto-paused, operator name audited |
| 4 | **Multilingual cognitive load:** agent must test flows in 4 languages | Free-text box | **One-tap customer replies** in Hinglish / हिन्दी / தமிழ் / English + STOP, prepaid, address edge cases; language chips on every bubble |
| 5 | **Dense data hides the story;** nothing says what the business impact is | 10 equal KPI cards | **Pulse bar** always visible: ₹ freight avoided (animated), live funnel river, avg resolve, ₹/rescue. Deep analytics moved to *Insights* (progressive disclosure) |
| 6 | **Latency & uncertainty:** unclear if a send worked, AI replies take seconds | Wait, then refresh | **Optimistic bubbles + AI typing indicator**, polling transcript catches up and replaces them |
| 7 | **Tool-hopping:** finding an AWB, syncing, switching brand scope | Hunt through tabs | **⌘K command palette**: jump to any AWB, run demo scenarios, sync, switch scope. `j`/`k` list navigation, `/` search |

## Phase 2: design direction, "Control Room"
- **Why dark:** desk staff stare at it all shift; saffron is reserved for "act here", so urgency is legible at a glance. Colour never carries meaning alone (labels/icons accompany it) and focus rings are always visible.
- **Palette:** ink `#0B0E13` (bg) · surface `#12171E` · raised `#1A212A` · line `#263040` · text `#E8ECF1` / muted `#8794A6` · **saffron `#FF9D2E`** (primary/act) · **rescue `#34D399`** (verified success) · **risk `#FF6B6B`** (needs a human now) · **handoff `#A78BFA`** (a human has it) · info `#60C5FF` (AI working).
- **Type:** Geist Sans (UI, tight tracking; Indic fallbacks Noto Devanagari/Tamil) + Geist Mono for AWBs, timers, counters (tabular numerals). Bundled locally: no network font fetch, nothing to break on deploy.
- **Layout:** three-pane split workspace: triage (360px) | conversation | context (receipt, customer, AI understanding, audit). Collapses to list → full-screen chat on mobile with a bottom tab bar.
- **Wow #1: the Rescue Receipt.** Each step lights up as the backend progresses; the final stamp (**RESCUED** / **RTO CONFIRMED** / **HUMAN HAS IT**) slams in only on TMS-verified state. Ambiguous writes (`UNKNOWN → RECONCILING`) show as an amber warning step, so the idempotency/reconciliation engineering becomes *visible*.
- **Wow #2: one-click live demo.** "Simulate failed delivery" creates a real NDR in the TMS sandbox, starts the AI conversation and opens it. Then tap a language chip and watch the receipt complete while the ₹ counter in the header ticks up. 3-minute story, no typing.

## Phase 3: information architecture
`7 tabs → 4 destinations`: **Desk** (default; replaces Overview/Queue/Conversations/Shipments + the detail drawer) · **Insights** (Overview + Analytics) · **Brands** · **System**.

| Component | File | Backend it uses |
|---|---|---|
| Shell, nav, ⌘K | `app/page.tsx`, `components/CommandPalette.tsx` | `overview`, `sync` |
| Pulse bar | `components/Pulse.tsx` | `overview` |
| Triage lanes + keyboard nav | `components/Desk.tsx` | `shipments?status=…&sort=…`, `conversations` (start) |
| Workbench (chat, takeover, composer) | `components/Workbench.tsx` | `shipments/{awb}`, `takeover`, `operator-message`, `resume`, `simulate-customer` |
| Rescue Receipt | `components/RescueReceipt.tsx` | derived from `operations`, `outcomes`, `messages` |
| Demo launcher | `components/DemoLauncher.tsx` | `sandbox-ndr`, `conversations` |
| Insights / Brands / System | `Overview.tsx`, `Others.tsx` (restyled, logic unchanged) | `overview`, `brands`, `system`, … |

No backend changes. The only new dependency is `framer-motion`.

## Honest caveats
- **₹ freight avoided** = rescued × ₹175 (midpoint of the ₹150–200 RTO range in discovery). It is *modelled*, labelled as such in the tooltip, and "delivery completed" is still never claimed.
- Lane counts come from `overview.conversation_status`; the backlog count is `ndr_events − conversations`.
- The lists poll (4 s); WebSocket/SSE would be the production upgrade.
- Not built (would be next): SLA timers per brand, canned reply templates for operators, side-by-side translation of customer messages.
