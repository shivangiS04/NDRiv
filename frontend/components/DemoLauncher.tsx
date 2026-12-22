"use client";
import { AnimatePresence, motion } from "framer-motion";
import { ChevronDown, Play } from "lucide-react";
import { useState } from "react";
import { post } from "@/lib/api";
import { Button } from "./ui";

export const SCENARIOS = [
  { id: "hing", label: "Customer unreachable", sub: "Hindi customer · reschedule", reason: "CUSTOMER_NOT_REACHABLE", lang: "hi" },
  { id: "ta", label: "Address problem", sub: "Tamil customer · fix pincode", reason: "ADDRESS_ISSUE", lang: "ta" },
  { id: "later", label: "Wants it later", sub: "Hindi customer · future slot", reason: "FUTURE_DELIVERY_REQUESTED", lang: "hi" },
  { id: "cash", label: "No cash for COD", sub: "English · switch to prepaid", reason: "COD_NOT_READY", lang: "en" },
];

/** One click: create a fresh failed delivery in the TMS sandbox, open the conversation, jump to it. */
export function launchScenario(s: (typeof SCENARIOS)[number]) {
  return post(`sandbox-ndr?reason_code=${s.reason}&language=${s.lang}&customer_name=${encodeURIComponent("Demo Customer")}`)
    .then((r: any) => post("conversations", { awb: r.awb }).then(() => r.awb as string));
}

export default function DemoLauncher({ onLaunched }: { onLaunched: (awb: string) => void }) {
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const go = async (s: (typeof SCENARIOS)[number]) => {
    setBusy(true); setErr("");
    try { const awb = await launchScenario(s); setOpen(false); onLaunched(awb); } catch (e: any) { setErr(e.message || "failed"); } finally { setBusy(false); }
  };
  return (
    <div className="relative">
      <Button onClick={() => setOpen(!open)} disabled={busy} aria-expanded={open}><Play size={13} fill="currentColor" /><span className="hidden sm:inline">{busy ? "Creating…" : "Simulate failed delivery"}</span><span className="sm:hidden">{busy ? "…" : "Demo"}</span><ChevronDown size={13} /></Button>
      <AnimatePresence>{open && (
        <motion.div initial={{ opacity: 0, y: -6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -6 }} className="absolute right-0 z-50 mt-2 w-72 overflow-hidden rounded-xl border border-line bg-surface shadow-2xl">
          <div className="border-b border-line px-3 py-2 text-[11px] text-muted">Creates a live NDR in the TMS sandbox and starts the AI conversation.</div>
          {SCENARIOS.map((s) => <button key={s.id} disabled={busy} onClick={() => go(s)} className="block w-full px-3 py-2.5 text-left hover:bg-raised"><div className="text-sm font-medium">{s.label}</div><div className="text-xs text-muted">{s.sub}</div></button>)}
          {err && <div className="border-t border-risk/30 bg-risk/10 px-3 py-2 text-xs text-risk">{err}</div>}
        </motion.div>)}</AnimatePresence>
    </div>
  );
}
