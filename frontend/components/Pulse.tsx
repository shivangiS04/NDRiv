"use client";
import { animate, motion } from "framer-motion";
import { useEffect, useRef, useState } from "react";
import { RTO_COST_INR, inr } from "./ui";

function CountUp({ value, fmt = (n: number) => String(Math.round(n)) }: { value: number; fmt?: (n: number) => string }) {
  const [v, setV] = useState(value);
  const prev = useRef(value);
  useEffect(() => { const c = animate(prev.current, value, { duration: 0.9, ease: "easeOut", onUpdate: setV }); prev.current = value; return () => c.stop(); }, [value]);
  return <span className="tnum">{fmt(v)}</span>;
}

const fmtDur = (s?: number | null) => (s == null ? "—" : s < 90 ? `${Math.round(s)}s` : s < 5400 ? `${Math.round(s / 60)}m` : `${(s / 3600).toFixed(1)}h`);

/** Header strip: the whole business case in one glance. Money saved + the live funnel "river". */
export default function Pulse({ d }: { d: any }) {
  if (!d) return <div className="h-10 flex-1" />;
  const stages = [["Contacted", d.contacted], ["Replied", d.responded], ["Resolved", d.resolved], ["TMS verified", d.tms_writes_confirmed], ["Rescued", d.rescued]] as [string, number][];
  const max = Math.max(1, d.contacted);
  return (
    <div className="flex min-w-0 flex-1 items-center gap-5">
      <div className="shrink-0" title={`Modelled: rescued shipments × ₹${RTO_COST_INR} (midpoint of ₹150–200 two-way RTO freight, docs/discovery.md)`}>
        <div className="hidden text-[10px] font-medium uppercase tracking-widest text-muted sm:block">RTO freight avoided</div>
        <div className="flex items-baseline gap-2"><span className="text-xl font-semibold tracking-tight text-rescue"><CountUp value={d.rescued * RTO_COST_INR} fmt={(n) => inr(Math.round(n))} /></span>
          <span className="text-xs text-muted"><CountUp value={d.rescued} /> rescued</span></div></div>
      <div className="hidden min-w-0 flex-1 items-end gap-1.5 lg:flex" aria-label="Rescue funnel">
        {stages.map(([k, v], i) => (
          <div key={k} className="min-w-0 flex-1">
            <div className="mb-1 flex items-baseline justify-between text-[10px] text-muted"><span className="truncate">{k}</span><span className="tnum font-mono text-fg">{v}</span></div>
            <div className="h-1.5 overflow-hidden rounded-full bg-raised">
              <motion.div className={`h-full rounded-full ${i === 4 ? "bg-rescue" : "bg-saffron/80"} ${i === 4 ? "flow-bar" : ""}`} initial={{ width: 0 }} animate={{ width: `${Math.max(v ? 4 : 0, (100 * v) / max)}%` }} transition={{ duration: 0.8, ease: "easeOut" }} /></div></div>))}
      </div>
      <div className="hidden shrink-0 gap-5 text-right xl:flex">
        <div><div className="text-[10px] uppercase tracking-widest text-muted">Avg resolve</div><div className="text-sm font-semibold tnum">{fmtDur(d.avg_resolution_seconds)}</div></div>
        <div><div className="text-[10px] uppercase tracking-widest text-muted">₹ / rescue</div><div className="text-sm font-semibold tnum">{d.cost_per_rescued_inr == null ? "—" : `₹${d.cost_per_rescued_inr}`}</div></div>
      </div>
    </div>
  );
}
