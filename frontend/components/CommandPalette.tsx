"use client";
import { AnimatePresence, motion } from "framer-motion";
import { CornerDownLeft, Search } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { api } from "@/lib/api";
import { REASON_LABEL, STATUS_LABEL } from "./ui";

export type Cmd = { id: string; label: string; hint?: string; run: () => void };

export default function CommandPalette({ open, onClose, commands, onOpenAwb, scope }: { open: boolean; onClose: () => void; commands: Cmd[]; onOpenAwb: (awb: string) => void; scope: string }) {
  const [q, setQ] = useState("");
  const [hits, setHits] = useState<any[]>([]);
  const [i, setI] = useState(0);
  const ref = useRef<HTMLInputElement>(null);
  useEffect(() => { if (open) { setQ(""); setHits([]); setI(0); setTimeout(() => ref.current?.focus(), 30); } }, [open]);
  useEffect(() => {
    if (q.trim().length < 3) { setHits([]); return; }
    const t = setTimeout(() => api<any>(`shipments?q=${encodeURIComponent(q.trim())}&per_page=6&scope=${scope}`).then((r) => setHits(r.items)).catch(() => setHits([])), 180);
    return () => clearTimeout(t);
  }, [q, scope]);
  const rows = useMemo(() => {
    const cmds = commands.filter((c) => c.label.toLowerCase().includes(q.toLowerCase())).map((c) => ({ key: c.id, label: c.label, hint: c.hint, run: c.run }));
    const ships = hits.map((h) => ({ key: h.awb, label: h.awb, hint: `${h.customer} · ${REASON_LABEL[h.reason_code] || h.reason_code} · ${STATUS_LABEL[h.conversation_status] || h.conversation_status}`, run: () => onOpenAwb(h.awb) }));
    return [...ships, ...cmds];
  }, [commands, hits, q, onOpenAwb]);
  useEffect(() => setI(0), [q]);
  const pick = (k: number) => { rows[k]?.run(); onClose(); };
  return (
    <AnimatePresence>{open && (
      <motion.div className="fixed inset-0 z-[60] flex items-start justify-center bg-ink/70 px-4 pt-[14vh] backdrop-blur-sm" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} onClick={onClose}>
        <motion.div initial={{ y: -12, scale: 0.98 }} animate={{ y: 0, scale: 1 }} exit={{ y: -12, opacity: 0 }} onClick={(e) => e.stopPropagation()} role="dialog" aria-label="Command palette"
          className="w-full max-w-xl overflow-hidden rounded-2xl border border-line bg-surface shadow-2xl">
          <div className="flex items-center gap-2 border-b border-line px-4"><Search size={15} className="text-faint" />
            <input ref={ref} value={q} onChange={(e) => setQ(e.target.value)} placeholder="Jump to an AWB, or run an action…" className="h-12 flex-1 bg-transparent text-sm outline-none placeholder:text-faint"
              onKeyDown={(e) => { if (e.key === "Escape") onClose(); if (e.key === "ArrowDown") { e.preventDefault(); setI(Math.min(rows.length - 1, i + 1)); } if (e.key === "ArrowUp") { e.preventDefault(); setI(Math.max(0, i - 1)); } if (e.key === "Enter") pick(i); }} />
            <kbd>esc</kbd></div>
          <ul className="max-h-80 overflow-y-auto p-1.5">{rows.length ? rows.map((r, k) => (
            <li key={r.key}><button onMouseEnter={() => setI(k)} onClick={() => pick(k)} className={`flex w-full items-center justify-between gap-3 rounded-lg px-3 py-2 text-left text-sm ${k === i ? "bg-raised" : ""}`}>
              <span className="min-w-0"><span className={r.key.length > 10 && /\d/.test(r.key) ? "font-mono" : ""}>{r.label}</span>{r.hint && <span className="ml-2 truncate text-xs text-muted">{r.hint}</span>}</span>
              {k === i && <CornerDownLeft size={13} className="shrink-0 text-faint" />}</button></li>)) : <li className="px-3 py-6 text-center text-sm text-muted">No results</li>}</ul>
        </motion.div></motion.div>)}</AnimatePresence>
  );
}
