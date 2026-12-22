"use client";
import { motion } from "framer-motion";
import { CheckSquare, Inbox, Play, Search, Sparkles, X } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { post, usePoll } from "@/lib/api";
import Workbench from "./Workbench";
import { Badge, Button, Empty, ErrorBox, Input, LANG_SHORT, OUTCOME_TONE, REASON_LABEL, STATUS_LABEL, Skeleton, ageMin, pretty } from "./ui";

export type LaneId = "needs" | "ai" | "waiting" | "done" | "backlog";
const LANES: { id: LaneId; label: string; statuses: string[]; sort: string; dot: string; short: string }[] = [
  { id: "needs", label: "Needs you", short: "Yours", statuses: ["ESCALATED", "HUMAN_HANDOFF"], sort: "oldest", dot: "bg-risk" },
  { id: "ai", label: "AI working", short: "AI", statuses: ["IN_PROGRESS"], sort: "recent", dot: "bg-info" },
  { id: "waiting", label: "Waiting", short: "Waiting", statuses: ["AWAITING_CUSTOMER"], sort: "oldest", dot: "bg-saffron" },
  { id: "done", label: "Done", short: "Done", statuses: ["RESOLVED", "CLOSED"], sort: "recent", dot: "bg-rescue" },
  { id: "backlog", label: "Backlog", short: "Backlog", statuses: ["NOT_CONTACTED"], sort: "oldest", dot: "bg-faint" },
];

function laneCount(id: LaneId, o: any) {
  if (!o) return null;
  const c = o.conversation_status || {};
  switch (id) {
    case "needs": return (c.ESCALATED || 0) + (c.HUMAN_HANDOFF || 0);
    case "ai": return c.IN_PROGRESS || 0;
    case "waiting": return c.AWAITING_CUSTOMER || 0;
    case "done": return (c.RESOLVED || 0) + (c.CLOSED || 0);
    case "backlog": return Math.max(0, o.ndr_events - Object.values<number>(c).reduce((a, b) => a + b, 0));
  }
}

export default function Desk({ scope, overview, open, setOpen, laneHint }: { scope: string; overview: any; open: string | null; setOpen: (a: string | null) => void; laneHint: { lane: LaneId; n: number } | null }) {
  const [lane, setLane] = useState<LaneId | null>(null);
  const [q, setQ] = useState("");
  const [mobileDetail, setMobileDetail] = useState(false);
  const [openRow, setOpenRow] = useState<any>(null);
  const [selecting, setSelecting] = useState(false);
  const [picked, setPicked] = useState<Record<string, string>>({}); // conversation_id -> status
  const [bulkBusy, setBulkBusy] = useState(false);
  const [bulkMsg, setBulkMsg] = useState("");
  const search = useRef<HTMLInputElement>(null);

  // default lane: whatever needs a human, else the busiest live lane. Zero clicks to the first conversation.
  useEffect(() => {
    if (lane || !overview) return;
    const first = (["needs", "ai", "waiting", "backlog", "done"] as LaneId[]).find((l) => (laneCount(l, overview) || 0) > 0);
    setLane(first || "needs");
  }, [overview, lane]);
  useEffect(() => { if (laneHint) { setLane(laneHint.lane); setQ(""); setMobileDetail(true); } }, [laneHint?.n]);

  const def = LANES.find((l) => l.id === lane) || LANES[0];
  const base = `per_page=50&scope=${scope}`;
  const searching = q.trim().length > 0;
  const pathFor = (status?: string) => lane ? `shipments?${base}&sort=${searching ? "recent" : def.sort}${searching ? `&q=${encodeURIComponent(q.trim())}` : status ? `&status=${status}` : ""}` : null;
  const a = usePoll<any>(pathFor(def.statuses[0]), 4000);
  const b = usePoll<any>(!searching && def.statuses[1] ? pathFor(def.statuses[1]) : null, 4000);
  const loading = a.loading || b.loading;
  const items: any[] = useMemo(() => {
    const rows = [...(a.data?.items || []), ...(b.data?.items || [])];
    // humans first: ESCALATED (nobody has it) above HUMAN_HANDOFF, then longest-waiting first
    const rank = (r: any) => (r.conversation_status === "ESCALATED" ? 0 : r.conversation_status === "HUMAN_HANDOFF" ? 1 : 2);
    if (searching || !def.statuses[1]) return rows;
    return def.id === "needs" ? rows.sort((x, y) => rank(x) - rank(y) || +new Date(x.last_activity) - +new Date(y.last_activity))
      : rows.sort((x, y) => +new Date(y.last_activity) - +new Date(x.last_activity));
  }, [a.data, b.data, def.id, searching]);

  const canBulk = ["needs", "waiting"].includes(def.id) && !searching;
  useEffect(() => { setSelecting(false); setPicked({}); setBulkMsg(""); }, [lane, q]);
  const toggle = (r: any) => setPicked((p) => { const n = { ...p }; if (n[r.conversation_id]) delete n[r.conversation_id]; else n[r.conversation_id] = r.conversation_status; return n; });
  const pickedIds = Object.keys(picked);
  const handoffIds = pickedIds.filter((id) => picked[id] === "HUMAN_HANDOFF");
  const bulk = async (kind: "close" | "resume") => {
    const ids = kind === "close" ? pickedIds : handoffIds;
    if (!ids.length) return;
    if (kind === "close" && !window.confirm(`Close ${ids.length} case${ids.length > 1 ? "s" : ""}? They leave your queue and are logged as closed by ${localStorage.getItem("operator") || "operator"}. Nothing is written to the TMS.`)) return;
    setBulkBusy(true); setBulkMsg("");
    const operator = localStorage.getItem("operator") || "operator";
    let ok = 0, fail = 0;
    for (const id of ids) { try { await post(`conversations/${id}/${kind}`, { operator, ...(kind === "close" ? { note: "bulk clean-up from desk" } : {}) }); ok++; } catch { fail++; } }
    setBulkBusy(false); setPicked({}); setSelecting(false); setBulkMsg(`${kind === "close" ? "Closed" : "Resumed AI on"} ${ok}${fail ? `, ${fail} failed` : ""}`);
    a.refresh(); b.refresh(); setOpen(null);
  };

  // auto-open the top item the first time a lane loads, so the desk never opens on an empty pane
  useEffect(() => { if (!open && !loading && items.length) setOpen(items[0].awb); }, [items, open, loading, setOpen]);

  // keyboard: j/k move, / search, t takeover is handled in Workbench via its button; here only navigation
  useEffect(() => {
    const h = (e: KeyboardEvent) => {
      const el = e.target as HTMLElement;
      if (el.tagName === "INPUT" || el.tagName === "TEXTAREA" || e.metaKey || e.ctrlKey) return;
      if (e.key === "/") { e.preventDefault(); search.current?.focus(); }
      if (e.key === "t" || e.key === "T") { const btn = document.querySelector<HTMLButtonElement>("[data-takeover]"); btn?.click(); }
      if (e.key === "j" || e.key === "k") {
        const i = items.findIndex((r) => r.awb === open);
        const n = items[Math.min(items.length - 1, Math.max(0, i + (e.key === "j" ? 1 : -1)))];
        if (n) setOpen(n.awb);
      }
    };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, [items, open, setOpen]);

  const [busy, setBusy] = useState<string | null>(null);
  const start = async (awb: string) => { setBusy(awb); try { await post("conversations", { awb }); setOpen(awb); setMobileDetail(true); setLane("ai"); } finally { setBusy(null); } };

  return (
    <div className="flex h-[calc(100dvh-var(--hdr)-var(--bot))] min-h-0">
      {/* triage */}
      <div className={`${mobileDetail ? "hidden lg:flex" : "flex"} w-full shrink-0 flex-col border-r border-line bg-surface/40 lg:w-[360px]`}>
        <div className="space-y-2 border-b border-line p-3">
          <div className="relative"><Search size={14} className="absolute left-3 top-[11px] text-faint" />
            <Input ref={search} className="pl-8 pr-8" placeholder="Search AWB or order ref" value={q} onChange={(e) => setQ(e.target.value)} />
            <kbd className="absolute right-2 top-2.5">/</kbd></div>
          <div className="grid grid-cols-5 gap-1" role="tablist">{LANES.map((l) => {
            const n = laneCount(l.id, overview); const on = lane === l.id && !searching;
            return (<button key={l.id} role="tab" aria-selected={on} onClick={() => { setLane(l.id); setQ(""); setOpen(null); }}
              title={l.label} className={`relative flex flex-col items-center rounded-lg px-1 pb-1.5 pt-1 transition ${on ? "bg-raised text-fg" : "text-muted hover:bg-raised/50 hover:text-fg"}`}>
              <span className={`tnum font-mono text-[15px] font-semibold leading-tight ${l.id === "needs" && n ? "text-risk" : ""}`}>{n ?? "·"}</span>
              <span className="flex items-center gap-1 text-[10px] font-medium"><span className={`h-1.5 w-1.5 rounded-full ${l.dot} ${l.id === "needs" && n ? "animate-pulse" : ""}`} />{l.short}</span>
              {on && <motion.span layoutId="lane-underline" className="absolute inset-x-2 -bottom-px h-0.5 rounded bg-saffron" />}</button>);
          })}</div>
        </div>
        {canBulk && items.length > 0 && (
          <div className="flex items-center justify-between border-b border-line px-3 py-1.5 text-xs">
            {selecting ? <><span className="text-muted">{pickedIds.length} selected</span>
              <span className="flex items-center gap-1.5">
                <button className="text-muted hover:text-fg" onClick={() => setPicked(Object.fromEntries(items.filter((r) => r.conversation_id).map((r) => [r.conversation_id, r.conversation_status])))}>All</button>
                <button className="rounded p-1 text-muted hover:text-fg" aria-label="Cancel selection" onClick={() => { setSelecting(false); setPicked({}); }}><X size={13} /></button></span></>
              : <><span className="text-muted">{bulkMsg || "Clean up handled cases in bulk"}</span>
                <button className="flex items-center gap-1 text-saffron hover:underline" onClick={() => { setSelecting(true); setBulkMsg(""); }}><CheckSquare size={13} />Select</button></>}
          </div>)}
        <div className="min-h-0 flex-1 overflow-y-auto p-2">
          {loading ? <div className="space-y-2">{[0, 1, 2, 3, 4].map((i) => <Skeleton key={i} className="h-[74px]" />)}</div>
            : a.error ? <ErrorBox msg={a.error} />
            : !items.length && !(openRow && openRow.awb === open && !searching) ? (
              <Empty icon={<Inbox />} title={searching ? "No match" : def.id === "needs" ? "Nothing needs you right now" : "Nothing here"}
                sub={searching ? "Try an AWB or order reference." : def.id === "needs" ? "The AI is handling everything. Launch a demo failure from the header to watch it work." : def.id === "backlog" ? "Every ingested NDR has been contacted. Sync the feed from System for more." : "Conversations appear here as the AI works them."} />
            ) : null}
          {!loading && openRow && openRow.awb === open && !items.some((r) => r.awb === open) && !searching && (
            <div className="mb-2"><div className="px-1 pb-1 text-[10px] font-medium uppercase tracking-widest text-faint">Viewing · now in another lane</div>
              <Row r={openRow} active busy={false} onClick={() => {}} onStart={() => {}} /></div>)}
          {!loading && !a.error && items.map((r) => <Row key={r.awb} r={r} active={r.awb === open} busy={busy === r.awb} selecting={selecting} checked={!!picked[r.conversation_id]} onClick={() => (selecting && r.conversation_id ? toggle(r) : (setOpen(r.awb), setMobileDetail(true)))} onStart={() => start(r.awb)} />)}
        </div>
        {selecting && pickedIds.length > 0 && (
          <div className="flex items-center gap-2 border-t border-line bg-raised px-3 py-2">
            <Button variant="danger" disabled={bulkBusy} onClick={() => bulk("close")}>Close {pickedIds.length}</Button>
            {handoffIds.length > 0 && <Button variant="outline" disabled={bulkBusy} onClick={() => bulk("resume")}><Play size={13} />Resume AI ({handoffIds.length})</Button>}
          </div>)}
        <div className="flex items-center gap-3 border-t border-line px-3 py-2 text-[11px] text-faint"><span><kbd>j</kbd> <kbd>k</kbd> move</span><span><kbd>t</kbd> take over</span><span><kbd>⌘K</kbd> anything</span></div>
      </div>
      {/* workbench */}
      <div className={`${mobileDetail ? "flex" : "hidden lg:flex"} min-w-0 flex-1 flex-col`}>
        {open ? <Workbench key={open} awb={open} onBack={() => setMobileDetail(false)} onSummary={setOpenRow} />
          : <Empty icon={<Sparkles className="text-saffron" />} title="Pick a shipment" sub="Or launch a demo failure from the header to watch a rescue end to end." />}
      </div>
    </div>
  );
}

function Row({ r, active, busy, onClick, onStart, selecting, checked }: { r: any; active: boolean; busy: boolean; onClick: () => void; onStart: () => void; selecting?: boolean; checked?: boolean }) {
  const mins = ageMin(r.last_activity);
  const hot = (r.conversation_status === "ESCALATED") || (r.conversation_status === "AWAITING_CUSTOMER" && mins > 60);
  const age = mins < 1 ? "now" : mins < 60 ? `${Math.floor(mins)}m` : mins < 1440 ? `${Math.floor(mins / 60)}h` : `${Math.floor(mins / 1440)}d`;
  const tone = r.conversation_status === "ESCALATED" ? "text-risk" : r.conversation_status === "HUMAN_HANDOFF" ? "text-handoff" : r.conversation_status === "RESOLVED" ? "text-rescue" : "text-muted";
  return (
    <motion.div layout="position" initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} tabIndex={0} aria-current={active}
      onClick={onClick} onKeyDown={(e) => e.key === "Enter" && onClick()}
      className={`group mb-1.5 cursor-pointer rounded-xl border p-3 transition ${checked ? "border-saffron/50 bg-saffron/5" : ""} ${active && !selecting ? "border-saffron/50 bg-raised shadow-[0_0_0_1px_rgba(255,157,46,.25)]" : "border-transparent hover:border-line hover:bg-raised/60"}`}>
      <div className="flex items-center justify-between gap-2">
        <span className="flex items-center gap-2 font-mono text-[13px] font-medium">{selecting && <input type="checkbox" readOnly checked={!!checked} aria-label={`Select ${r.awb}`} className="h-3.5 w-3.5" />}{r.awb}</span>
        <span className={`tnum font-mono text-[11px] ${hot ? "font-semibold text-risk" : "text-faint"}`}>{age}</span></div>
      <div className="mt-0.5 truncate text-xs text-muted">{r.customer} · {r.brand}</div>
      <div className="mt-2 flex items-center gap-1.5">
        {r.conversation_id && <><span className={`whitespace-nowrap text-[11px] font-medium ${tone}`}>{STATUS_LABEL[r.conversation_status] || pretty(r.conversation_status)}</span><span className="text-faint">·</span></>}
        <span className="truncate text-[11px] text-muted">{REASON_LABEL[r.reason_code] || r.reason_code}</span>
        <span className="ml-auto flex items-center gap-1">
          {r.outcome && <Badge tone={OUTCOME_TONE[r.outcome]}>{pretty(r.outcome)}</Badge>}
          {r.language && <span className="rounded bg-ink px-1 py-0.5 font-mono text-[10px] text-muted">{LANG_SHORT[r.language] || r.language}</span>}
          {!r.conversation_id && <Button variant="primary" className="!px-2 !py-0.5 text-xs" disabled={busy} onClick={(e) => { e.stopPropagation(); onStart(); }}><Sparkles size={11} />Rescue</Button>}</span></div>
    </motion.div>
  );
}
