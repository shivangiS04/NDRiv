"use client";
import { AnimatePresence, motion } from "framer-motion";
import { ArrowLeft, Bot, ChevronDown, Eye, EyeOff, Hand, Languages, Play, Send, Sparkles, User, UserCog } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { post, usePoll } from "@/lib/api";
import RescueReceipt from "./RescueReceipt";
import { Badge, Button, Card, CardHeader, ErrorBox, Input, LANG_LABEL, OUTCOME_TONE, REASON_LABEL, STATUS_LABEL, STATUS_TONE, Skeleton, clock, pretty } from "./ui";

/** One-tap customer replies for the live demo: every supported language plus the safety edge cases. */
const DEMO_REPLIES = [
  { l: "Hinglish", t: "Kal shaam 6 baje bhej do" }, { l: "हिन्दी", t: "कल शाम को डिलीवरी कर दीजिए" }, { l: "தமிழ்", t: "நாளை மாலை அனுப்புங்கள்" },
  { l: "English", t: "Please deliver tomorrow evening" }, { l: "Yes", t: "Yes, confirm" }, { l: "Address", t: "Pincode 560034, near Metro station" },
  { l: "Switch to prepaid", t: "Can I pay online instead?" }, { l: "STOP", t: "STOP" },
];

const ESCALATION_REASON: Record<string, string> = {
  unclear_limit: "The customer's replies stayed unclear after several tries.",
  address_not_allowed: "This brand does not allow address changes through the AI.",
  reattempt_not_allowed: "This brand does not allow re-attempt scheduling through the AI.",
  rto_policy: "Brand policy sends RTO / \"not ordered\" cases to a human.",
  prepaid_via_human: "Brand policy routes prepaid-switch requests to a human.",
  pincode_check_failed: "The new pincode could not be verified as serviceable.",
  no_reply: "The customer did not reply after the reminder.",
};
const ESCALATION_EVENT: Record<string, string> = {
  AGENT_ERROR_ESCALATED: "The AI hit an internal error, so it stopped rather than guess.",
  WRITE_NOT_VERIFIED_ESCALATED: "The TMS change could not be verified, so a human should check it.",
};

function Dots() {
  return <span className="inline-flex gap-1">{[0, 1, 2].map((i) => <span key={i} className="h-1.5 w-1.5 animate-dots rounded-full bg-muted" style={{ animationDelay: `${i * 0.15}s` }} />)}</span>;
}

export default function Workbench({ awb, onBack, onSummary }: { awb: string; onBack: () => void; onSummary?: (r: any) => void }) {
  const [reveal, setReveal] = useState(false);
  const { data: d, error, loading, refresh } = usePoll<any>(`shipments/${awb}?reveal=${reveal}`, 2500);
  const [operator, setOperator] = useState("operator");
  const [text, setText] = useState("");
  const [sim, setSim] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [thinking, setThinking] = useState(false);
  const [optimistic, setOptimistic] = useState<{ text: string; side: "cust" | "op" }[]>([]);
  const [demoOpen, setDemoOpen] = useState(true);
  const [showAllTl, setShowAllTl] = useState(false);
  const [confirmClose, setConfirmClose] = useState(false);
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => { setOperator(localStorage.getItem("operator") || "operator"); }, []);
  useEffect(() => { setOptimistic([]); setErr(null); setText(""); setSim(""); setConfirmClose(false); }, [awb]);
  useEffect(() => { end.current?.scrollIntoView({ block: "end", behavior: "smooth" }); }, [d?.messages?.length, optimistic.length, thinking]);

  const conv = d?.conversation;
  const cid = conv?.id;
  useEffect(() => {
    if (d) onSummary?.({ awb, customer: d.shipment.revealed ? "Customer" : d.shipment.customer.name, brand: d.shipment.brand, reason_code: d.shipment.reason_code, language: conv?.language, conversation_id: cid,
      conversation_status: conv?.status || "NOT_CONTACTED", outcome: d.outcomes[0]?.outcome, last_activity: conv?.last_activity });
  }, [d, awb]); // eslint-disable-line react-hooks/exhaustive-deps
  const finished = conv?.status === "RESOLVED" || conv?.status === "CLOSED";
  const handoff = conv?.status === "HUMAN_HANDOFF";
  const optedOut = conv?.status === "OPTED_OUT";
  const why = useMemo(() => {
    if (!d || !conv) return null;
    const ev = [...d.timeline].reverse().find((e: any) => /escalat/i.test(e.event));
    const code = String(ev?.meta?.why || "");
    const reason = ESCALATION_REASON[code] || (ev && ESCALATION_EVENT[ev.event]) || (conv.step === "NO_REPLY" ? ESCALATION_REASON.no_reply : "")
      || "It could not resolve this safely on its own.";
    if (conv.status === "ESCALATED") return { tone: "risk", title: "The AI handed this to you", body: `${reason} Take over to reply as a human.` };
    if (handoff) return { tone: "handoff", title: `AI is paused: ${conv.assigned} has this chat`, body: "Inbound messages are still stored. A customer STOP overrides everything." };
    if (conv.status === "AWAITING_CUSTOMER") return { tone: "saffron", title: "Waiting on the customer", body: "One reminder goes out automatically, then it comes to you." };
    return null;
  }, [d, conv, handoff]);

  // optimistic bubbles disappear the moment the polled transcript catches up (or the send fails)
  useEffect(() => { setOptimistic([]); }, [d?.messages?.length]);
  const act = async (fn: () => Promise<any>) => { setBusy(true); setErr(null); try { await fn(); refresh(); } catch (e: any) { setErr(e.message); setOptimistic([]); } finally { setBusy(false); } };
  const sendOp = (t: string) => { setOptimistic((o) => [...o, { text: t, side: "op" }]); setText(""); return act(() => post(`conversations/${cid}/operator-message`, { operator, text: t })); };
  const sendCust = async (t: string) => {
    if (!t.trim() || !cid) return;
    setOptimistic((o) => [...o, { text: t, side: "cust" }]); setSim(""); setThinking(true);
    await act(() => post(`conversations/${cid}/simulate-customer`, { text: t }));
    setThinking(false);
  };
  const startConv = () => act(async () => { await post("conversations", { awb }); });

  return (
    <section className="flex h-full min-h-0 flex-1 flex-col">
      <header className="flex items-start gap-3 border-b border-line bg-surface/80 px-4 py-3 backdrop-blur">
        <Button variant="ghost" className="lg:hidden" onClick={onBack} aria-label="Back to list"><ArrowLeft size={16} /></Button>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="font-mono text-[15px] font-semibold tracking-tight">{awb}</h2>
            {conv ? <Badge tone={STATUS_TONE[conv.status]}>{STATUS_LABEL[conv.status] || pretty(conv.status)}</Badge> : d && <Badge>Not contacted yet</Badge>}
            {d && <Badge tone="blue">{REASON_LABEL[d.shipment.reason_code] || d.shipment.reason_code}</Badge>}
            {conv && <Badge tone="blue"><Languages size={10} />{LANG_LABEL[conv.language] || conv.language}</Badge>}
          </div>
          <p className="mt-0.5 truncate text-xs text-muted">{d ? `${d.shipment.brand} · order ${d.shipment.order_ref} · ${d.shipment.payment_mode} ₹${d.shipment.cod_amount}` : " "}</p>
        </div>
        {cid && ["ESCALATED", "HUMAN_HANDOFF", "AWAITING_CUSTOMER"].includes(conv.status) && (confirmClose
          ? <span className="flex items-center gap-1.5 text-xs"><span className="text-muted">Close this case?</span>
              <Button variant="danger" disabled={busy} onClick={() => act(async () => { await post(`conversations/${cid}/close`, { operator }); setConfirmClose(false); })}>Close</Button>
              <Button variant="ghost" onClick={() => setConfirmClose(false)}>Keep</Button></span>
          : <Button variant="ghost" title="Mark as handled. Nothing is written to the TMS; logged to the audit trail." onClick={() => setConfirmClose(true)}>Close case</Button>)}
        {cid && !optedOut && !finished && (handoff
          ? <Button variant="outline" disabled={busy} onClick={() => act(() => post(`conversations/${cid}/resume`, { operator }))}><Play size={14} />Resume AI</Button>
          : <Button variant="handoff" data-takeover disabled={busy} onClick={() => act(() => post(`conversations/${cid}/takeover`, { operator }))}><Hand size={14} />Take over<kbd className="ml-1 hidden !border-ink/20 sm:inline !bg-ink/10 !text-ink/70">T</kbd></Button>)}
      </header>

      {loading ? <div className="space-y-3 p-4"><Skeleton className="h-16" /><Skeleton className="h-64" /></div> : error ? <ErrorBox msg={error} /> : d && (
        <div className="grid min-h-0 flex-1 grid-cols-1 overflow-y-auto xl:grid-cols-[minmax(0,1fr)_340px] xl:overflow-hidden">
          {/* conversation column */}
          <div className="flex min-h-[70vh] min-w-0 flex-col xl:min-h-0 xl:border-r xl:border-line">
            <AnimatePresence initial={false}>
              {why && <motion.div key={why.title} initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }} className="overflow-hidden">
                <div className={`flex items-start gap-3 border-b px-4 py-2.5 text-sm ${why.tone === "risk" ? "border-risk/30 bg-risk/10" : why.tone === "handoff" ? "border-handoff/30 bg-handoff/10" : "border-saffron/20 bg-saffron/5"}`}>
                  <span className={`mt-1.5 h-2 w-2 shrink-0 rounded-full ${why.tone === "risk" ? "bg-risk" : why.tone === "handoff" ? "bg-handoff" : "bg-saffron"}`} />
                  <div><div className="font-medium">{why.title}</div><div className="text-xs text-muted">{why.body}</div></div></div></motion.div>}
            </AnimatePresence>
            <div className="flex-1 space-y-2.5 overflow-y-auto px-4 py-4" aria-live="polite">
              {!d.messages.length && !optimistic.length && (
                <div className="mx-auto mt-10 max-w-xs text-center text-sm text-muted">
                  <Sparkles className="mx-auto mb-2 text-saffron" size={22} /><p>No outreach yet. The AI opens in the customer&apos;s language.</p>
                  <Button className="mx-auto mt-3" disabled={busy} onClick={startConv}><Sparkles size={14} />Start rescue</Button></div>)}
              {d.messages.map((m: any) => <Bubble key={m.seq} kind={m.direction === "INBOUND" ? "cust" : m.sender === "HUMAN" ? "op" : "ai"} text={m.text} lang={m.language} at={m.at} tag={m.kind === "reminder" ? "AI · reminder" : undefined} />)}
              {optimistic.map((o, i) => <Bubble key={`o${i}`} kind={o.side} text={o.text} faded />)}
              {thinking && <div className="flex justify-end"><div className="rounded-2xl rounded-tr-sm border border-line bg-raised px-3.5 py-2.5"><Dots /></div></div>}
              <div ref={end} />
            </div>
            {err && <div className="border-t border-risk/30 bg-risk/10 px-4 py-2 text-xs text-risk" role="alert">{err}</div>}
            {cid && (
              <div className="space-y-2 border-t border-line bg-surface/60 p-3">
                {handoff ? (
                  <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); text.trim() && sendOp(text.trim()); }}>
                    <Input className="!w-24 shrink-0" aria-label="Your name" title="Your name (audited with every action)" value={operator} onChange={(e) => { setOperator(e.target.value); localStorage.setItem("operator", e.target.value); }} />
                    <Input autoFocus placeholder="Type your reply…" value={text} onChange={(e) => setText(e.target.value)} disabled={busy || optedOut} />
                    <Button disabled={busy || !text.trim()} type="submit"><Send size={14} />Send</Button></form>
                ) : (
                  <p className="text-xs text-muted">{optedOut ? "Customer opted out: no messaging possible." : finished ? "This conversation is closed." : conv?.status === "ESCALATED" ? "The AI has stopped replying. Take over to answer the customer yourself." : "The AI is handling this chat. Take over to reply yourself."}</p>)}
                {!handoff && !optedOut && (
                  <div className="rounded-lg border border-dashed border-line">
                    <button className="flex w-full items-center justify-between px-3 py-1.5 text-xs text-muted hover:text-fg" onClick={() => setDemoOpen(!demoOpen)}>
                      <span className="flex items-center gap-1.5"><User size={12} />Play the customer (demo channel)</span><ChevronDown size={13} className={demoOpen ? "rotate-180" : ""} /></button>
                    {demoOpen && <div className="space-y-2 px-3 pb-3">
                      <div className="flex flex-wrap gap-1.5">{DEMO_REPLIES.map((r) => (
                        <button key={r.l} disabled={busy} onClick={() => sendCust(r.t)} title={r.t} className="rounded-full border border-line bg-raised px-2.5 py-1 text-xs text-fg transition hover:border-saffron hover:text-saffron disabled:opacity-40">{r.l}</button>))}</div>
                      <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); sendCust(sim); }}>
                        <Input placeholder="Or type as the customer (EN / हिंदी / Hinglish / தமிழ்)" value={sim} onChange={(e) => setSim(e.target.value)} />
                        <Button variant="outline" type="submit" disabled={busy || !sim.trim()}>Send</Button></form></div>}
                  </div>)}
              </div>)}
          </div>
          {/* context column */}
          <aside className="space-y-3 p-3 xl:overflow-y-auto">
            <RescueReceipt d={d} />
            <Card><CardHeader title="Customer" right={<Button variant="ghost" className="!px-2 !py-1 text-xs" onClick={() => setReveal(!reveal)}>{reveal ? <EyeOff size={13} /> : <Eye size={13} />}{reveal ? "Mask" : "Reveal"}</Button>} />
              <dl className="grid grid-cols-[78px_1fr] gap-y-1.5 break-words px-4 py-3 text-[13px]">
                <dt className="text-muted">Name</dt><dd>{d.shipment.customer.name}</dd>
                <dt className="text-muted">Phone</dt><dd className="font-mono text-xs leading-5">{d.shipment.customer.phone}</dd>
                <dt className="text-muted">Address</dt><dd>{d.shipment.customer.address.line1}, {d.shipment.customer.address.city} {d.shipment.customer.address.pincode}</dd>
                <dt className="text-muted">Items</dt><dd>{d.shipment.items.join(", ") || "—"}</dd>
                <dt className="text-muted">Courier</dt><dd>{d.shipment.courier_remark}</dd></dl></Card>
            <Card><CardHeader title="What the AI understood" sub="Intent is not action: only TMS-verified outcomes count." />
              {d.outcomes[0] ? <div className="space-y-2 px-4 py-3 text-[13px]">
                <div className="flex flex-wrap gap-1.5"><Badge tone={OUTCOME_TONE[d.outcomes[0].outcome]}>{pretty(d.outcomes[0].outcome)}</Badge>
                  <Badge tone={d.outcomes[0].tms_verified ? "green" : "amber"}>{d.outcomes[0].tms_verified ? "TMS verified" : "not in TMS"}</Badge></div>
                <dl className="grid grid-cols-[96px_1fr] gap-y-1 text-xs">{Object.entries(d.outcomes[0].payload || {}).filter(([, v]) => v !== null && typeof v !== "object").map(([k, v]) => (
                  <div key={k} className="contents"><dt className="text-muted">{pretty(k)}</dt><dd className="break-words font-mono text-fg">{String(v)}</dd></div>))}</dl>
                <details className="text-xs text-muted"><summary className="cursor-pointer hover:text-fg">Raw JSON</summary>
                  <pre className="mt-1 max-h-48 overflow-auto rounded-lg bg-ink p-2.5 text-[11px] text-fg">{JSON.stringify(d.outcomes[0].payload, null, 2)}</pre></details></div>
                : <p className="px-4 py-5 text-center text-xs text-muted">Nothing understood yet.</p>}</Card>
            <Card><CardHeader title="Audit trail" right={d.timeline.length > 5 && <button className="text-xs text-muted hover:text-fg" onClick={() => setShowAllTl(!showAllTl)}>{showAllTl ? "Less" : `All ${d.timeline.length}`}</button>} />
              <ol className="px-4 py-2.5">{(showAllTl ? d.timeline : d.timeline.slice(-5)).map((e: any, i: number) => (
                <li key={i} className="flex gap-2.5 py-1 text-xs"><span className="w-[58px] shrink-0 font-mono text-faint">{clock(e.at).slice(0, 5)}</span>
                  <span className={`mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full ${e.success === false ? "bg-risk" : e.success ? "bg-rescue" : "bg-faint"}`} />
                  <span className="min-w-0"><span className="text-fg">{pretty(e.event)}</span> <span className="text-muted">{e.actor}</span></span></li>))}</ol></Card>
          </aside>
        </div>)}
    </section>
  );
}

function Bubble({ kind, text, lang, at, tag, faded }: { kind: "cust" | "ai" | "op"; text: string; lang?: string; at?: string; tag?: string; faded?: boolean }) {
  const Icon = kind === "cust" ? User : kind === "op" ? UserCog : Bot;
  const label = tag || (kind === "cust" ? "Customer" : kind === "op" ? "You" : "AI agent");
  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: faded ? 0.55 : 1, y: 0 }} transition={{ duration: 0.2 }} className={`flex ${kind === "cust" ? "justify-start" : "justify-end"}`}>
      <div className={`max-w-[82%] rounded-2xl px-3.5 py-2 text-[14px] leading-relaxed ${kind === "cust" ? "rounded-tl-sm border border-line bg-raised" : kind === "op" ? "rounded-tr-sm bg-handoff/20 ring-1 ring-handoff/30" : "rounded-tr-sm bg-saffron/10 ring-1 ring-saffron/20"}`}>
        <div className={`mb-0.5 flex items-center gap-1.5 text-[10px] font-medium ${kind === "op" ? "text-handoff" : kind === "ai" ? "text-saffron" : "text-muted"}`}>
          <Icon size={10} />{label}{lang && <span className="rounded bg-ink/60 px-1 font-mono text-muted">{lang}</span>}{at && <span className="ml-auto pl-3 font-mono text-faint">{clock(at).slice(0, 5)}</span>}</div>
        <p className="whitespace-pre-wrap">{text}</p></div></motion.div>
  );
}
