"use client";
import { useCallback, useEffect, useRef, useState } from "react";

export async function api<T = any>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(`/api/ops/${path}`, { ...init, headers: { "content-type": "application/json" }, cache: "no-store" });
  if (!r.ok) {
    let msg = r.statusText;
    try { const j = await r.json(); msg = typeof j.error === "string" ? j.error : JSON.stringify(j.error); } catch {}
    throw new Error(msg);
  }
  return r.json();
}
export const post = (p: string, body?: any) => api(p, { method: "POST", body: JSON.stringify(body ?? {}) });

/** Poll an endpoint every `ms` (live updates without reloads). Data is only exposed for the path it was fetched for,
 *  so switching lanes/filters never flashes the previous list. */
export function usePoll<T>(path: string | null, ms = 5000) {
  const [state, setState] = useState<{ path: string | null; data: T | null }>({ path: null, data: null });
  const [error, setError] = useState<string | null>(null);
  const [tick, setTick] = useState(0);
  useEffect(() => {
    if (!path) return;
    let alive = true;
    let t: any;
    const run = async () => {
      try { const d = await api<T>(path); if (alive) { setState({ path, data: d }); setError(null); } }
      catch (e: any) { if (alive) setError(e.message); }
      if (alive) t = setTimeout(run, ms);
    };
    run();
    return () => { alive = false; clearTimeout(t); };
  }, [path, ms, tick]);
  const data = state.path === path ? state.data : null;
  return { data, error: data ? null : error, loading: !!path && !data && !error, refresh: useCallback(() => setTick((x) => x + 1), []) };
}
