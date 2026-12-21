"use client";
import { Activity, CheckCircle2, MessageSquare, PackageCheck, ShieldAlert, Timer, Truck, UserRoundCog, Wallet } from "lucide-react";
import { usePoll } from "@/lib/api";
import { Card, CardHeader, ErrorBox, Spinner, LANG_LABEL, REASON_LABEL, pretty } from "./ui";

const fmtDur = (s?: number | null) => (s == null ? "—" : s < 90 ? `${Math.round(s)}s` : s < 5400 ? `${Math.round(s / 60)}m` : `${(s / 3600).toFixed(1)}h`);
const pct = (v?: number | null) => (v == null ? "—" : `${v}%`);

export function Kpi({ icon, label, value, sub, tone = "text-slate-900" }: { icon: React.ReactNode; label: string; value: React.ReactNode; sub?: string; tone?: string }) {
  return (
    <Card className="p-4">
      <div className="flex items-center gap-2 text-xs font-medium text-slate-500">{icon}{label}</div>
      <div className={`mt-2 text-2xl font-semibold tabular-nums ${tone}`}>{value}</div>
      {sub && <div className="mt-0.5 text-xs text-slate-500">{sub}</div>}
    </Card>
  );
}

export function Bar({ label, parts, total }: { label: string; parts: { v: number; c: string; t: string }[]; total: number }) {
  return (
    <div className="grid grid-cols-[160px_1fr_90px] items-center gap-3 py-1.5 text-sm">
      <span className="truncate text-slate-700">{label}</span>
      <div className="flex h-3 overflow-hidden rounded-full bg-slate-100">
        {parts.map((p, i) => <div key={i} title={`${p.t}: ${p.v}`} style={{ width: `${total ? (100 * p.v) / total : 0}%` }} className={p.c} />)}
      </div>
      <span className="text-right text-xs tabular-nums text-slate-500">{parts[parts.length - 1]?.v ?? 0}/{total}</span>
    </div>
  );
}

export default function Overview({ scope }: { scope: string }) {
  const { data: d, error, loading } = usePoll<any>(`overview?scope=${scope}`, 5000);
  if (loading) return <div className="flex justify-center p-20"><Spinner /></div>;
  if (error || !d) return <ErrorBox msg={error || "no data"} />;
  const brk = (rows: any[], lab: (k: string) => string) => rows.map((r) => (
    <Bar key={r.key} label={lab(r.key)} total={r.conversations}
      parts={[{ v: r.responded, c: "bg-blue-300", t: "responded" }, { v: r.resolved, c: "bg-amber-400", t: "resolved" }, { v: r.rescued, c: "bg-emerald-500", t: "rescued" }]} />
  ));
  return (
    <div className="space-y-5">
      <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-5">
        <Kpi icon={<Truck size={14} />} label="NDR events" value={d.ndr_events} sub={Object.entries(d.sources).map(([k, v]) => `${v} ${k.replace("_", " ")}`).join(" · ")} />
        <Kpi icon={<MessageSquare size={14} />} label="Customers contacted" value={d.contacted} sub={`${pct(d.response_rate_pct)} responded`} />
        <Kpi icon={<CheckCircle2 size={14} />} label="Resolved conversations" value={d.resolved} sub={`${pct(d.resolution_rate_pct)} of contacted`} />
        <Kpi icon={<PackageCheck size={14} />} label="Rescued shipments" value={d.rescued} tone="text-emerald-700" sub={`${pct(d.rescue_rate_pct)} rescue rate · TMS-verified`} />
        <Kpi icon={<Activity size={14} />} label="Successful TMS write-backs" value={d.tms_writes_confirmed} sub={`${pct(d.writeback_success_pct)} success`} />
        <Kpi icon={<Timer size={14} />} label="Pending conversations" value={d.pending_conversations} />
        <Kpi icon={<ShieldAlert size={14} />} label="Human escalations" value={d.human_escalations} tone={d.human_escalations ? "text-rose-700" : undefined} sub={`${d.human_handoff_active} in live handoff`} />
        <Kpi icon={<Timer size={14} />} label="Avg. time to resolve" value={fmtDur(d.avg_resolution_seconds)} />
        <Kpi icon={<UserRoundCog size={14} />} label="Human takeover rate" value={pct(d.human_takeover_rate_pct)} />
        <Kpi icon={<Wallet size={14} />} label="Cost / rescued shipment" value={d.cost_per_rescued_inr == null ? "—" : `₹${d.cost_per_rescued_inr}`} sub="modelled, see docs" />
      </div>
      <Card>
        <CardHeader title="Funnel definitions" sub="Contacted → responded → resolved → TMS write-back verified → rescued. “Delivery completed” is not observable through the TMS API, so it is never claimed." />
        <div className="grid gap-px bg-slate-100 text-center text-sm md:grid-cols-5">
          {[["Contacted", d.contacted], ["Responded", d.responded], ["Resolved", d.resolved], ["TMS write verified", d.tms_writes_confirmed], ["Rescued", d.rescued]].map(([k, v]) => (
            <div key={k as string} className="bg-white px-3 py-4"><div className="text-xl font-semibold tabular-nums">{v as number}</div><div className="text-xs text-slate-500">{k}</div></div>
          ))}
        </div>
      </Card>
      <div className="grid gap-5 lg:grid-cols-2">
        <Card><CardHeader title="Outcomes by failure reason" sub="blue responded · amber resolved · green rescued" />
          <div className="px-5 py-3">{d.by_reason.length ? brk(d.by_reason, (k) => REASON_LABEL[k] || k) : <p className="py-6 text-center text-sm text-slate-500">No conversations yet.</p>}</div></Card>
        <Card><CardHeader title="Outcomes by language" />
          <div className="px-5 py-3">{d.by_language.length ? brk(d.by_language, (k) => LANG_LABEL[k] || k) : <p className="py-6 text-center text-sm text-slate-500">No conversations yet.</p>}</div></Card>
      </div>
      <Card><CardHeader title="Conversation outcomes" />
        <div className="flex flex-wrap gap-2 px-5 py-4 text-sm">{Object.entries(d.outcomes).map(([k, v]) => (
          <span key={k} className="rounded-lg bg-slate-100 px-3 py-1.5"><b className="tabular-nums">{v as number}</b> <span className="text-slate-600">{pretty(k)}</span></span>))}</div></Card>
    </div>
  );
}
