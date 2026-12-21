"use client";
import { Bot, CheckCircle2, Eye, EyeOff, Hand, Play, Send, ShieldCheck, User, UserCog, X, XCircle } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { post, usePoll } from "@/lib/api";
import { Badge, Button, Card, CardHeader, ErrorBox, Input, Spinner, STATUS_TONE, OUTCOME_TONE, REASON_LABEL, LANG_LABEL, clock, pretty } from "./ui";

const OP_TONE: Record<string, string> = { CONFIRMED: "green", FAILED: "red", RETRYABLE: "amber", UNKNOWN: "amber", RECONCILING: "blue", IN_PROGRESS: "blue", PENDING: "slate" };

export default function Detail({ awb, onClose }: { awb: string; onClose: () => void }) {
  const [reveal, setReveal] = useState(false);
  const { data: d, error, loading, refresh } = usePoll<any>(`shipments/${awb}?reveal=${reveal}`, 3000);
  const [operator, setOperator] = useState("operator");
  const [text, setText] = useState("");
  const [sim, setSim] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => { setOperator(localStorage.getItem("operator") || "operator"); }, []);
  useEffect(() => { end.current?.scrollIntoView({ block: "end" }); }, [d?.messages?.length]);
  const act = async (fn: () => Promise<any>) => { setBusy(true); setErr(null); try { await fn(); refresh(); } catch (e: any) { setErr(e.message); } finally { setBusy(false); } };
  const conv = d?.conversation;
  const cid = conv?.id;
  const handoff = conv?.status === "HUMAN_HANDOFF";
  const optedOut = conv?.status === "OPTED_OUT";
  return (
    <div className="fixed inset-0 z-40 flex justify-end bg-slate-900/30" onClick={onClose}>
      <div className="flex h-full w-full max-w-[1100px] flex-col bg-slate-50 shadow-2xl" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-start justify-between gap-3 border-b border-slate-200 bg-white px-4 py-3 sm:px-5">
          <div className="min-w-0"><div className="flex flex-wrap items-center gap-2"><h2 className="font-mono text-base font-semibold">{awb}</h2>
            {conv && <Badge tone={STATUS_TONE[conv.status]}>{pretty(conv.status)}</Badge>}
            {d && <Badge tone="blue">{REASON_LABEL[d.shipment.reason_code] || d.shipment.reason_code}</Badge>}
            {conv && <Badge tone="blue">{LANG_LABEL[conv.language] || conv.language}</Badge>}
            {d && d.shipment.source !== "sandbox_live" && <Badge tone="amber">{d?.shipment.source}</Badge>}</div>
            <p className="mt-0.5 break-words text-xs text-slate-500">{d?.shipment.brand} · order ref {d?.shipment.order_ref} · conversation origin: {conv?.origin || "none"}</p></div>
          <Button variant="ghost" onClick={onClose}><X size={18} /></Button>
        </div>
        {loading ? <div className="flex flex-1 items-center justify-center"><Spinner /></div> : error ? <ErrorBox msg={error} /> : (
          <div className="grid min-h-0 flex-1 grid-cols-1 gap-4 overflow-y-auto p-3 sm:p-4 lg:grid-cols-[1fr_380px] [&>*]:min-w-0">
            <Card className="flex min-h-[520px] flex-col">
              <CardHeader title="Conversation" sub="Simulated WhatsApp-style channel. Every message is persisted and audited." />
              <div className="flex-1 space-y-2.5 overflow-y-auto bg-[#efeae2] p-4" style={{ maxHeight: 520 }}>
                {!d.messages.length && <p className="py-10 text-center text-sm text-slate-500">No messages yet. Start outreach from the NDR queue.</p>}
                {d.messages.map((m: any) => {
                  const cust = m.direction === "INBOUND";
                  return (
                    <div key={m.seq} className={`flex ${cust ? "justify-start" : "justify-end"}`}>
                      <div className={`max-w-[78%] rounded-2xl px-3.5 py-2 text-sm shadow-sm ${cust ? "rounded-tl-sm bg-white" : m.sender === "HUMAN" ? "rounded-tr-sm bg-violet-100" : "rounded-tr-sm bg-[#d9fdd3]"}`}>
                        <div className="mb-0.5 flex items-center gap-1.5 text-[10px] font-medium text-slate-500">
                          {cust ? <User size={10} /> : m.sender === "HUMAN" ? <UserCog size={10} /> : <Bot size={10} />}
                          {cust ? "Customer" : m.sender === "HUMAN" ? "Operator" : m.kind === "reminder" ? "AI · reminder" : "AI agent"}
                          {m.language && <span className="rounded bg-slate-200/70 px-1">{m.language}</span>}<span className="ml-auto">{clock(m.at)}</span></div>
                        <p className="whitespace-pre-wrap leading-relaxed">{m.text}</p></div></div>);
                })}
                <div ref={end} />
              </div>
              {err && <div className="border-t border-rose-200 bg-rose-50 px-4 py-2 text-xs text-rose-700">{err}</div>}
              {cid && (
                <div className="space-y-2 border-t border-slate-100 p-3">
                  {handoff ? (
                    <>
                      <div className="flex items-center gap-2 text-xs text-violet-700"><Hand size={13} />AI automation is paused. You are replying as <b>{conv.assigned}</b>.</div>
                      <div className="flex gap-2"><Input placeholder="Type a message to the customer" value={text} onChange={(e) => setText(e.target.value)} disabled={busy || optedOut} />
                        <Button disabled={busy || !text.trim()} onClick={() => act(async () => { await post(`conversations/${cid}/operator-message`, { operator, text }); setText(""); })}><Send size={14} />Send</Button>
                        <Button variant="outline" disabled={busy} onClick={() => act(() => post(`conversations/${cid}/resume`, { operator }))}><Play size={14} />Resume AI</Button></div>
                    </>
                  ) : (
                    <div className="flex flex-wrap items-center gap-2">
                      <Input className="max-w-[140px]" value={operator} onChange={(e) => { setOperator(e.target.value); localStorage.setItem("operator", e.target.value); }} aria-label="operator name" />
                      <Button variant="danger" disabled={busy || optedOut} onClick={() => act(() => post(`conversations/${cid}/takeover`, { operator }))}><Hand size={14} />Take over</Button>
                      <span className="text-xs text-slate-500">{optedOut ? "Customer opted out: no messaging possible." : "Pauses the AI; you can then message the customer."}</span>
                    </div>)}
                  {!handoff && !optedOut && (
                    <div className="flex gap-2 border-t border-dashed border-slate-200 pt-2"><Input placeholder="Demo: type as the customer (any of EN / हिंदी / Hinglish / தமிழ்)" value={sim} onChange={(e) => setSim(e.target.value)}
                      onKeyDown={(e) => e.key === "Enter" && sim.trim() && act(async () => { await post(`conversations/${cid}/simulate-customer`, { text: sim }); setSim(""); })} />
                      <Button variant="outline" disabled={busy || !sim.trim()} onClick={() => act(async () => { await post(`conversations/${cid}/simulate-customer`, { text: sim }); setSim(""); })}>Send as customer</Button></div>)}
                </div>)}
            </Card>
            <div className="space-y-4">
              <Card><CardHeader title="Shipment" right={<Button variant="ghost" onClick={() => setReveal(!reveal)}>{reveal ? <EyeOff size={14} /> : <Eye size={14} />}{reveal ? "Mask" : "Reveal PII"}</Button>} />
                <dl className="grid grid-cols-[92px_1fr] gap-y-1.5 break-words px-4 py-3 text-sm sm:grid-cols-[110px_1fr] sm:px-5">
                  <dt className="text-slate-500">Customer</dt><dd>{d.shipment.customer.name}</dd>
                  <dt className="text-slate-500">Phone</dt><dd>{d.shipment.customer.phone}</dd>
                  <dt className="text-slate-500">Address</dt><dd>{d.shipment.customer.address.line1}, {d.shipment.customer.address.city} {d.shipment.customer.address.pincode}</dd>
                  <dt className="text-slate-500">Items</dt><dd>{d.shipment.items.join(", ")}</dd>
                  <dt className="text-slate-500">Payment</dt><dd>{d.shipment.payment_mode} · ₹{d.shipment.cod_amount}</dd>
                  <dt className="text-slate-500">Courier note</dt><dd>{d.shipment.courier_remark} (attempt {d.shipment.attempt_no})</dd>
                  <dt className="text-slate-500">TMS status</dt><dd><Badge tone="slate">{pretty(d.shipment.tms_status)}</Badge></dd></dl></Card>
              <Card><CardHeader title="AI structured outcome" sub="Intent ≠ action: only TMS-verified outcomes count as rescued." />
                {d.outcomes[0] ? <div className="space-y-2 px-5 py-3 text-sm"><div className="flex flex-wrap items-center gap-2"><Badge tone={OUTCOME_TONE[d.outcomes[0].outcome]}>{pretty(d.outcomes[0].outcome)}</Badge>
                  {d.outcomes[0].tms_verified ? <Badge tone="green"><ShieldCheck size={11} />TMS verified</Badge> : <Badge tone="amber">not written to TMS</Badge>}</div>
                  <pre className="max-h-56 overflow-auto rounded-lg bg-slate-900 p-3 text-[11px] leading-relaxed text-slate-100">{JSON.stringify(d.outcomes[0].payload, null, 2)}</pre></div>
                  : <p className="px-5 py-6 text-center text-sm text-slate-500">No outcome recorded yet.</p>}</Card>
              <Card><CardHeader title="TMS operations" />
                {d.operations.length ? <ul className="divide-y divide-slate-100 text-sm">{d.operations.map((o: any) => (
                  <li key={o.id} className="flex items-center justify-between px-5 py-2"><span><b>{pretty(o.type)}</b> <span className="text-xs text-slate-400">· {o.attempts} attempt(s){o.error ? ` · ${o.error}` : ""}</span></span>
                    <Badge tone={OP_TONE[o.status]}>{o.verified ? "verified · " : ""}{pretty(o.status)}</Badge></li>))}</ul> : <p className="px-5 py-5 text-center text-sm text-slate-500">No write-backs yet.</p>}</Card>
            </div>
            <Card className="lg:col-span-2"><CardHeader title="Shipment timeline" sub="Chronological audit trail (no PII stored in event metadata)." />
              <ol className="space-y-0 px-5 py-3">{d.timeline.map((e: any, i: number) => (
                <li key={i} className="flex gap-3 py-1.5 text-sm"><span className="w-20 shrink-0 font-mono text-xs text-slate-400">{clock(e.at)}</span>
                  {e.success === false ? <XCircle size={15} className="mt-0.5 shrink-0 text-rose-500" /> : e.success ? <CheckCircle2 size={15} className="mt-0.5 shrink-0 text-emerald-500" /> : <span className="mx-[5px] mt-1.5 h-2 w-2 shrink-0 rounded-full bg-slate-300" />}
                  <span className="font-medium text-slate-800">{pretty(e.event)}</span><span className="text-xs text-slate-500">{e.actor}{e.status ? ` · ${e.status}` : ""}{Object.keys(e.meta || {}).length ? ` · ${JSON.stringify(e.meta)}` : ""}</span></li>))}</ol></Card>
          </div>)}
      </div>
    </div>
  );
}
