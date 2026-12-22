"use client";
import { AnimatePresence, motion } from "framer-motion";
import { Check, Loader2, ShieldCheck, TriangleAlert, X } from "lucide-react";
import { REASON_LABEL, RTO_COST_INR, inr, pretty } from "./ui";

type S = "done" | "active" | "todo" | "warn" | "fail";
type Step = { k: string; label: string; detail: string; state: S };

const WRITE_OPS = ["reattempt", "address", "prepaid", "rto"];

/** Derive the verified-write-back journey purely from fields the ops API already returns. */
export function deriveReceipt(d: any) {
  const conv = d.conversation;
  const inbound = d.messages.some((m: any) => m.direction === "INBOUND");
  const outcome = d.outcomes[0];
  const op = [...d.operations].reverse().find((o: any) => WRITE_OPS.includes(o.type));
  const opState: S = !op ? "todo" : op.verified || op.status === "CONFIRMED" ? "done" : op.status === "FAILED" ? "fail"
    : ["UNKNOWN", "RECONCILING", "RETRYABLE"].includes(op.status) ? "warn" : "active";
  const verified = !!op?.verified;
  const steps: Step[] = [
    { k: "failed", label: "Delivery failed", state: "done", detail: `${REASON_LABEL[d.shipment.reason_code] || d.shipment.reason_code} · attempt ${d.shipment.attempt_no}` },
    { k: "reached", label: "Customer reached", state: inbound ? "done" : conv ? "active" : "todo", detail: inbound ? "Customer replied" : conv ? "Message sent, waiting for a reply" : "Not contacted yet" },
    { k: "understood", label: "Intent understood", state: outcome ? "done" : inbound ? "active" : "todo", detail: outcome ? pretty(outcome.outcome) : "Reading the customer's reply" },
    { k: "confirmed", label: "Customer confirmed", state: op ? "done" : outcome ? "active" : "todo", detail: op ? "Explicit yes captured, policy checked" : "Nothing is written before an explicit yes" },
    { k: "written", label: "Written to TMS", state: opState === "done" ? "done" : opState, detail: !op ? "Waiting for confirmation" : `${pretty(op.type)} · ${pretty(op.status)}${op.attempts > 1 ? ` · ${op.attempts} attempts` : ""}${op.error ? ` · ${op.error}` : ""}` },
    { k: "verified", label: "Read back & verified", state: verified ? "done" : opState === "done" ? "active" : opState === "warn" ? "warn" : "todo", detail: verified ? "TMS state matches what the customer asked for" : "Only then do we tell the customer it is done" },
  ];
  const rescued = verified && ["reattempt", "address", "prepaid"].includes(op.type);
  const stamp = rescued ? { text: "RESCUED", tone: "rescue" } : verified && op?.type === "rto" ? { text: "RTO CONFIRMED", tone: "saffron" }
    : conv?.status === "ESCALATED" || conv?.status === "HUMAN_HANDOFF" ? { text: conv.status === "ESCALATED" ? "NEEDS HUMAN" : "HUMAN HAS IT", tone: "handoff" }
    : conv?.status === "OPTED_OUT" ? { text: "OPTED OUT", tone: "faint" } : null;
  // when a human owns the case (or it is closed) nothing is "in progress" on the AI side: no spinners
  if (stamp && !rescued) steps.forEach((x) => { if (x.state === "active") x.state = "todo"; });
  return { steps, stamp, rescued };
}

const ring: Record<S, string> = {
  done: "border-rescue bg-rescue text-ink", active: "border-saffron text-saffron", todo: "border-line text-faint",
  warn: "border-saffron bg-saffron/15 text-saffron", fail: "border-risk bg-risk text-ink",
};

export default function RescueReceipt({ d }: { d: any }) {
  const { steps, stamp, rescued } = deriveReceipt(d);
  const doneN = steps.filter((s) => s.state === "done").length;
  return (
    <div className="relative overflow-hidden rounded-xl border border-line bg-surface">
      <div className="flex items-center justify-between border-b border-line px-4 py-3">
        <div className="flex items-center gap-2"><ShieldCheck size={15} className="text-rescue" />
          <h3 className="text-[13px] font-semibold tracking-tight">Rescue receipt</h3></div>
        <span className="font-mono text-[11px] text-muted">{doneN}/{steps.length}</span>
      </div>
      <ol className="relative px-4 py-3">
        {steps.map((s, i) => (
          <li key={s.k} className="relative flex gap-3 pb-3.5 last:pb-0">
            {i < steps.length - 1 && (
              <span className="absolute left-[11px] top-6 h-[calc(100%-18px)] w-px bg-line">
                <motion.span className="absolute inset-x-0 top-0 bg-rescue" initial={false} animate={{ height: s.state === "done" ? "100%" : "0%" }} transition={{ duration: 0.5, ease: "easeOut" }} />
              </span>)}
            <motion.span layout className={`relative z-10 grid h-6 w-6 shrink-0 place-items-center rounded-full border-2 bg-surface ${ring[s.state]}`}
              initial={false} animate={s.state === "done" ? { scale: [0.7, 1.15, 1] } : { scale: 1 }} transition={{ type: "spring", stiffness: 420, damping: 18 }}>
              {s.state === "done" ? <Check size={13} strokeWidth={3} /> : s.state === "fail" ? <X size={13} strokeWidth={3} /> : s.state === "warn" ? <TriangleAlert size={12} />
                : s.state === "active" ? <Loader2 size={12} className="animate-spin" /> : <span className="h-1.5 w-1.5 rounded-full bg-faint" />}
              {s.state === "active" && <span className="absolute inset-0 animate-ping2 rounded-full border border-saffron" />}
            </motion.span>
            <div className="min-w-0 pt-0.5">
              <div className={`text-[13px] font-medium leading-tight ${s.state === "todo" ? "text-faint" : "text-fg"}`}>{s.label}</div>
              <div className={`mt-0.5 break-words text-xs ${s.state === "warn" ? "text-saffron" : s.state === "fail" ? "text-risk" : "text-muted"}`}>{s.detail}</div>
            </div>
          </li>))}
      </ol>
      <AnimatePresence mode="wait">
        {stamp && (
          <motion.div key={stamp.text} initial={{ opacity: 0, scale: 1.8, rotate: -10 }} animate={{ opacity: 1, scale: 1, rotate: -4 }} exit={{ opacity: 0 }}
            transition={{ type: "spring", stiffness: 260, damping: 16 }}
            className={`mx-4 mb-4 rounded-lg border-2 border-dashed px-3 py-2 text-center ${stamp.tone === "rescue" ? "border-rescue/60 bg-rescue/10 text-rescue" : stamp.tone === "handoff" ? "border-handoff/60 bg-handoff/10 text-handoff" : stamp.tone === "saffron" ? "border-saffron/60 bg-saffron/10 text-saffron" : "border-line text-muted"}`}>
            <div className="font-mono text-sm font-bold tracking-[0.2em]">{stamp.text}</div>
            {rescued && <div className="mt-0.5 text-[11px] text-rescue/80">≈ {inr(RTO_COST_INR)} RTO freight avoided · TMS-verified</div>}
          </motion.div>)}
      </AnimatePresence>
    </div>
  );
}
