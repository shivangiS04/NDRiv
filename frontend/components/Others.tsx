"use client";
import { CheckCircle2, CircleAlert, RefreshCw, Save, Sparkles } from "lucide-react";
import { useEffect, useState } from "react";
import { api, post, usePoll } from "@/lib/api";
import { Badge, Button, Card, CardHeader, ErrorBox, Input, Select, Spinner, LANG_LABEL, REASON_LABEL, ago, pretty } from "./ui";

const P = (a: number, b: number) => (b ? `${Math.round((100 * a) / b)}%` : "—");

export function Analytics({ scope }: { scope: string }) {
  const { data: d, error, loading } = usePoll<any>(`overview?scope=${scope}`, 8000);
  if (loading) return <div className="flex justify-center p-20"><Spinner /></div>;
  if (error || !d) return <ErrorBox msg={error || ""} />;
  const table = (rows: any[], lab: (k: string) => string) => (
    <table className="w-full text-sm"><thead className="text-xs uppercase text-slate-500"><tr>{["", "Contacted", "Response", "Resolution", "Rescue"].map((h) => <th key={h} className="px-4 py-2 text-left font-medium">{h}</th>)}</tr></thead>
      <tbody className="divide-y divide-slate-100">{rows.map((r) => <tr key={r.key}><td className="px-4 py-2 font-medium">{lab(r.key)}</td><td className="px-4 py-2 tabular-nums">{r.conversations}</td>
        <td className="px-4 py-2 tabular-nums">{P(r.responded, r.conversations)}</td><td className="px-4 py-2 tabular-nums">{P(r.resolved, r.conversations)}</td><td className="px-4 py-2 tabular-nums text-emerald-700">{P(r.rescued, r.conversations)}</td></tr>)}</tbody></table>);
  return (
    <div className="space-y-5">
      <div className="grid gap-5 lg:grid-cols-2">
        <Card><CardHeader title="Resolution by failure reason" />{table(d.by_reason, (k) => REASON_LABEL[k] || k)}</Card>
        <Card><CardHeader title="Resolution by language" />{table(d.by_language, (k) => LANG_LABEL[k] || k)}</Card>
      </div>
      <div className="grid gap-3 md:grid-cols-4">
        {[["Contact response rate", d.response_rate_pct], ["Rescue rate (TMS-verified)", d.rescue_rate_pct], ["TMS write-back success", d.writeback_success_pct], ["Manual takeover", d.human_takeover_rate_pct]].map(([k, v]) => (
          <Card key={k as string} className="p-4"><div className="text-xs text-slate-500">{k}</div><div className="mt-1 text-2xl font-semibold">{v == null ? "—" : `${v}%`}</div></Card>))}
      </div>
      <Card><CardHeader title="Write-back operation states" sub="PENDING → IN_PROGRESS → CONFIRMED; ambiguous: UNKNOWN → RECONCILING → CONFIRMED / RETRYABLE / FAILED" />
        <div className="flex flex-wrap gap-2 px-5 py-4">{Object.keys(d.writeback_status).length ? Object.entries(d.writeback_status).map(([k, v]) => <Badge key={k} tone={k === "CONFIRMED" ? "green" : k === "FAILED" ? "red" : "amber"}>{k}: {v as number}</Badge>) : <span className="text-sm text-slate-500">No write-backs yet.</span>}</div></Card>
      <Card><CardHeader title="Cost model" sub="Assumption-based (see docs/evaluation.md); not a billing figure." />
        <p className="px-5 py-4 text-sm text-slate-700">Total modelled spend ₹{d.cost_inr_total} for {d.contacted} conversations → <b>{d.cost_per_rescued_inr == null ? "n/a" : `₹${d.cost_per_rescued_inr}`}</b> per rescued shipment.</p></Card>
    </div>
  );
}

const ACTIONS = ["reattempt", "address", "prepaid", "rto"];
const LANGS = ["en", "hinglish", "hi", "ta"];

export function Brands({ scope }: { scope: string }) {
  const { data, error, loading, refresh } = usePoll<any>(`brands?scope=${scope}`, 15000);
  const [sel, setSel] = useState<string>("");
  const [cfg, setCfg] = useState<any>(null);
  const [msg, setMsg] = useState("");
  const brand = data?.brands.find((b: any) => b.id === sel);
  useEffect(() => { if (data && !sel && data.brands[0]) setSel(data.brands[0].id); }, [data, sel]);
  useEffect(() => { if (brand) setCfg(JSON.parse(JSON.stringify(brand.config))); }, [sel, brand?.id]);
  if (loading) return <div className="flex justify-center p-20"><Spinner /></div>;
  if (error) return <ErrorBox msg={error} />;
  if (!data.brands.length) return <Card><p className="p-10 text-center text-sm text-slate-500">No brands yet. Brands are created when NDR events are ingested.</p></Card>;
  const toggle = (k: string, v: string) => setCfg({ ...cfg, [k]: cfg[k].includes(v) ? cfg[k].filter((x: string) => x !== v) : [...cfg[k], v] });
  const save = async () => { try { await api(`brands/${sel}`, { method: "PUT", body: JSON.stringify(cfg) }); setMsg("Saved"); refresh(); } catch (e: any) { setMsg(e.message); } };
  return (
    <div className="grid gap-5 lg:grid-cols-[260px_1fr]">
      <Card><CardHeader title="Brands" /><ul className="divide-y divide-slate-100">{data.brands.map((b: any) => (
        <li key={b.id}><button onClick={() => { setSel(b.id); setMsg(""); }} className={`w-full px-5 py-2.5 text-left text-sm ${sel === b.id ? "bg-blue-50 font-medium text-blue-800" : "hover:bg-slate-50"}`}>{b.name}</button></li>))}</ul></Card>
      {cfg && <Card><CardHeader title={brand?.name} sub={`Brands can only narrow the global safety policy. Globally allowed actions: ${data.global_allowed_actions.join(", ")}. STOP/opt-out is always honoured.`} />
        <div className="space-y-5 p-5 text-sm">
          <div><div className="mb-1.5 font-medium">Conversation tone</div><Select value={cfg.tone} onChange={(e) => setCfg({ ...cfg, tone: e.target.value })}><option value="friendly">Friendly</option><option value="formal">Formal</option></Select></div>
          <div><div className="mb-1.5 font-medium">Allowed actions</div><div className="flex flex-wrap gap-3">{ACTIONS.map((a) => <label key={a} className="flex items-center gap-1.5"><input type="checkbox" checked={cfg.allowed_actions.includes(a)} onChange={() => toggle("allowed_actions", a)} />{pretty(a)}</label>)}</div></div>
          <div><div className="mb-1.5 font-medium">Supported languages</div><div className="flex flex-wrap gap-3">{LANGS.map((a) => <label key={a} className="flex items-center gap-1.5"><input type="checkbox" checked={cfg.languages.includes(a)} onChange={() => toggle("languages", a)} />{LANG_LABEL[a]}</label>)}</div></div>
          <div className="grid max-w-md grid-cols-2 gap-3"><div><div className="mb-1.5 font-medium">Default language</div><Select value={cfg.default_language} onChange={(e) => setCfg({ ...cfg, default_language: e.target.value })}>{cfg.languages.map((l: string) => <option key={l} value={l}>{LANG_LABEL[l]}</option>)}</Select></div>
            <div><div className="mb-1.5 font-medium">Reminder delay (seconds)</div><Input type="number" placeholder="global default" value={cfg.reminder_delay_s ?? ""} onChange={(e) => setCfg({ ...cfg, reminder_delay_s: e.target.value ? Number(e.target.value) : null })} /></div></div>
          <div><div className="mb-1.5 font-medium">Escalation rules</div><div className="flex flex-col gap-2">
            <label className="flex items-center gap-2"><input type="checkbox" checked={!!cfg.escalation?.escalate_prepaid} onChange={(e) => setCfg({ ...cfg, escalation: { ...cfg.escalation, escalate_prepaid: e.target.checked } })} />Hand prepaid-switch requests to a human</label>
            <label className="flex items-center gap-2"><input type="checkbox" checked={!!cfg.escalation?.escalate_not_ordered} onChange={(e) => setCfg({ ...cfg, escalation: { ...cfg.escalation, escalate_not_ordered: e.target.checked } })} />Hand “I never ordered this” to a human instead of auto-RTO</label>
            <label className="flex items-center gap-2">Escalate after <Input type="number" className="w-20" min={2} value={cfg.escalation?.max_unclear_turns ?? 3} onChange={(e) => setCfg({ ...cfg, escalation: { ...cfg.escalation, max_unclear_turns: Number(e.target.value) } })} /> unclear messages</label></div></div>
          <div className="flex items-center gap-3"><Button onClick={save}><Save size={14} />Save</Button><span className="text-xs text-slate-500">{msg}</span></div>
        </div></Card>}
    </div>
  );
}

export function System({ scope, onSynced }: { scope: string; onSynced?: () => void }) {
  const { data: d, error, loading, refresh } = usePoll<any>("system", 4000);
  const [busy, setBusy] = useState("");
  const [note, setNote] = useState("");
  const run = async (name: string, fn: () => Promise<any>) => { setBusy(name); setNote(""); try { const r = await fn(); setNote(`${name}: ${JSON.stringify(r)}`); refresh(); onSynced?.(); } catch (e: any) { setNote(`${name} failed: ${e.message}`); } finally { setBusy(""); } };
  if (loading) return <div className="flex justify-center p-20"><Spinner /></div>;
  if (error || !d) return <ErrorBox msg={error || ""} />;
  const ok = (v: boolean, t: string) => <span className="flex items-center gap-1.5">{v ? <CheckCircle2 size={15} className="text-emerald-500" /> : <CircleAlert size={15} className="text-amber-500" />}{t}</span>;
  const rl = d.rate_limiter;
  return (
    <div className="space-y-5">
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        <Card className="p-4"><div className="text-xs text-slate-500">Database</div><div className="mt-1.5 text-sm font-medium">{ok(d.database === "ok", "Connected")}</div></Card>
        <Card className="p-4"><div className="text-xs text-slate-500">TMS sandbox</div><div className="mt-1.5 break-all text-sm font-medium">{ok(!!d.last_sync || d.ndr_events_stored > 0, d.tms_base_url)}</div><div className="mt-1 text-xs text-slate-500">Last successful sync: {d.last_sync ? ago(d.last_sync) : "never"} · {d.ndr_events_stored} NDR events stored</div></Card>
        <Card className="p-4"><div className="text-xs text-slate-500">Rate limiter (per TMS key)</div><div className="mt-1.5 text-sm font-medium">{rl ? `${rl.used_last_60s}/${rl.limit_per_min} used in last 60s` : "idle"}</div>{rl && <div className="mt-1 text-xs text-slate-500">{rl.total_requests} requests · {rl.throttled_waits} throttled waits · blocked {rl.blocked_for_s}s</div>}</Card>
        <Card className="p-4"><div className="text-xs text-slate-500">Active conversations</div><div className="mt-1.5 text-2xl font-semibold">{d.active_conversations}</div></Card>
        <Card className="p-4"><div className="text-xs text-slate-500">Reconciliation queue</div><div className={`mt-1.5 text-2xl font-semibold ${d.reconciliation_queue ? "text-amber-600" : ""}`}>{d.reconciliation_queue}</div><div className="text-xs text-slate-500">operations in UNKNOWN / RECONCILING / RETRYABLE / IN_PROGRESS</div></Card>
        <Card className="p-4"><div className="text-xs text-slate-500">Failed operations</div><div className={`mt-1.5 text-2xl font-semibold ${d.failed_operations ? "text-rose-600" : ""}`}>{d.failed_operations}</div></Card>
      </div>
      <Card><CardHeader title="Background workers" sub={d.workers_enabled ? "Reminder scheduler, operation recovery and sync run in this process." : "Disabled by configuration."} />
        <div className="flex flex-wrap gap-3 px-5 py-4 text-sm">{["reminders", "recovery", "sync"].map((w) => <span key={w} className="rounded-lg bg-slate-100 px-3 py-1.5">{pretty(w)}: <b>{d.workers[w] ? ago(d.workers[w]) : "no heartbeat yet"}</b></span>)}
          <span className="rounded-lg bg-slate-100 px-3 py-1.5">LLM fallback: <b>{d.llm_provider}</b></span><span className="rounded-lg bg-slate-100 px-3 py-1.5">Eval endpoints: <b>{d.eval_endpoints_enabled ? "enabled" : "disabled"}</b></span></div></Card>
      <Card><CardHeader title="Operations" sub="Sync polls the paginated NDR feed (50/page) under the 30 req/min limit; duplicates are ignored." />
        <div className="space-y-3 px-5 py-4"><div className="flex flex-wrap gap-2">
          <Button disabled={!!busy} onClick={() => run("Sync full feed", () => post("sync"))}><RefreshCw size={14} />Sync NDR feed</Button>
          <Button variant="outline" disabled={!!busy} onClick={() => run("Sync 2 pages", () => post("sync?max_pages=2"))}>Sync first 100</Button>
          <Button variant="outline" disabled={!!busy} onClick={() => run("Create sandbox NDR", () => post("sandbox-ndr?reason_code=CUSTOMER_NOT_REACHABLE&language=hi"))}><Sparkles size={14} />Create fresh sandbox NDR</Button>
          <Button variant="outline" disabled={!!busy} onClick={() => run("Run reminders", () => post("reminders/run"))}>Run reminder pass</Button>
          <Button variant="outline" disabled={!!busy} onClick={() => run("Recover operations", () => post("operations/recover"))}>Reconcile pending writes</Button></div>
          {d.sync && <p className="text-xs text-slate-500">Last sync run: {d.sync[0].pages} pages, {d.sync[0].new} new events {d.sync[0].running ? "(running…)" : ""} {d.sync[0].error ? `· stopped: ${d.sync[0].error}` : ""}</p>}
          {note && <p className="break-all text-xs text-slate-600">{note}</p>}</div></Card>
    </div>
  );
}
