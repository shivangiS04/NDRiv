"use client";
import { ChevronLeft, ChevronRight, Inbox, RefreshCw, Search, Zap } from "lucide-react";
import { useState } from "react";
import { post, usePoll } from "@/lib/api";
import { Badge, Button, Card, Empty, ErrorBox, Input, Select, Spinner, STATUS_TONE, OUTCOME_TONE, REASON_LABEL, LANG_LABEL, ago, pretty } from "./ui";

export default function Queue({ scope, onOpen, contactedOnly, queue }: { scope: string; onOpen: (awb: string) => void; contactedOnly?: boolean; queue?: boolean }) {
  const [f, setF] = useState({ q: "", reason: "", status: "", language: "", outcome: "", sort: "recent" });
  const [page, setPage] = useState(1);
  const qs = new URLSearchParams({ ...f, sort: queue && f.sort === "recent" ? "oldest" : f.sort, page: String(page), per_page: "25", scope, ...(contactedOnly ? { contacted: "true" } : {}), ...(queue ? { queue: "true" } : {}) }).toString();
  const { data, error, loading, refresh } = usePoll<any>(`shipments?${qs}`, 5000);
  const set = (k: string, v: string) => { setF({ ...f, [k]: v }); setPage(1); };
  const pages = data ? Math.max(1, Math.ceil(data.total / data.per_page)) : 1;
  const [busy, setBusy] = useState<string | null>(null);
  const start = async (awb: string) => { setBusy(awb); try { await post("conversations", { awb }); refresh(); onOpen(awb); } finally { setBusy(null); } };
  return (
    <Card>
      <div className="flex flex-wrap items-center gap-2 border-b border-slate-100 p-3">
        <div className="relative min-w-[220px] flex-1"><Search size={14} className="absolute left-3 top-2.5 text-slate-400" /><Input className="pl-8" placeholder="Search AWB or order reference" value={f.q} onChange={(e) => set("q", e.target.value)} /></div>
        <Select value={f.reason} onChange={(e) => set("reason", e.target.value)}><option value="">All failure reasons</option>{Object.entries(REASON_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</Select>
        <Select value={f.status} onChange={(e) => set("status", e.target.value)}><option value="">All statuses</option><option value="NOT_CONTACTED">Not contacted</option>{["AWAITING_CUSTOMER", "IN_PROGRESS", "RESOLVED", "CLOSED", "OPTED_OUT", "HUMAN_HANDOFF", "ESCALATED"].map((s) => <option key={s} value={s}>{pretty(s)}</option>)}</Select>
        <Select value={f.language} onChange={(e) => set("language", e.target.value)}><option value="">All languages</option>{Object.entries(LANG_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</Select>
        <Select value={f.outcome} onChange={(e) => set("outcome", e.target.value)}><option value="">All outcomes</option>{Object.keys(OUTCOME_TONE).map((k) => <option key={k} value={k}>{pretty(k)}</option>)}</Select>
        <Select value={f.sort} onChange={(e) => set("sort", e.target.value)}><option value="recent">Latest activity</option><option value="oldest">Oldest first</option></Select>
        <Button variant="outline" onClick={refresh}><RefreshCw size={14} />Refresh</Button>
      </div>
      {loading ? <div className="flex justify-center p-16"><Spinner /></div> : error ? <ErrorBox msg={error} /> : !data.items.length ? (
        <Empty icon={<Inbox />} title="No shipments match" sub="Adjust the filters, or run a TMS sync from System Health to ingest NDR events." />
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[1100px] text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500"><tr>
              {["AWB", "Order ref", "Customer (masked)", "Failure reason", "Lang", "Conversation", "Resolution", "TMS status", "Last activity", "Agent", ""].map((h) => <th key={h} className="px-3 py-2.5 font-medium">{h}</th>)}</tr></thead>
            <tbody className="divide-y divide-slate-100">
              {data.items.map((r: any) => (
                <tr key={r.awb} className="cursor-pointer hover:bg-slate-50" onClick={() => onOpen(r.awb)}>
                  <td className="px-3 py-2.5 font-mono text-xs font-medium text-slate-800">{r.awb}{r.source !== "sandbox_live" && <Badge tone="amber">{r.source}</Badge>}</td>
                  <td className="px-3 py-2.5 font-mono text-xs text-slate-500">{r.order_ref}</td>
                  <td className="px-3 py-2.5"><div>{r.customer}</div><div className="text-xs text-slate-400">{r.brand} · {r.phone}</div></td>
                  <td className="px-3 py-2.5">{REASON_LABEL[r.reason_code] || r.reason_code}</td>
                  <td className="px-3 py-2.5">{r.language ? <Badge tone="blue">{LANG_LABEL[r.language] || r.language}</Badge> : "—"}</td>
                  <td className="px-3 py-2.5"><Badge tone={STATUS_TONE[r.conversation_status]}>{pretty(r.conversation_status)}</Badge></td>
                  <td className="px-3 py-2.5">{r.outcome ? <Badge tone={OUTCOME_TONE[r.outcome]}>{pretty(r.outcome)}</Badge> : "—"}</td>
                  <td className="px-3 py-2.5 text-xs text-slate-600">{pretty(r.tms_status)}</td>
                  <td className="px-3 py-2.5 text-xs text-slate-500">{ago(r.last_activity)}</td>
                  <td className="px-3 py-2.5 text-xs">{r.assigned ? <Badge tone={r.assigned === "AI" ? "slate" : "violet"}>{r.assigned}</Badge> : "—"}</td>
                  <td className="px-3 py-2.5 text-right" onClick={(e) => e.stopPropagation()}>
                    {!r.conversation_id && <Button variant="outline" disabled={busy === r.awb} onClick={() => start(r.awb)}><Zap size={13} />Start</Button>}
                  </td></tr>))}
            </tbody></table></div>)}
      <div className="flex items-center justify-between border-t border-slate-100 px-4 py-2.5 text-xs text-slate-500">
        <span>{data ? `${data.total.toLocaleString()} shipments` : ""}</span>
        <div className="flex items-center gap-2"><Button variant="ghost" disabled={page <= 1} onClick={() => setPage(page - 1)}><ChevronLeft size={14} /></Button>Page {page} of {pages}<Button variant="ghost" disabled={page >= pages} onClick={() => setPage(page + 1)}><ChevronRight size={14} /></Button></div>
      </div>
    </Card>
  );
}
