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

/** Poll an endpoint every `ms` (live updates without reloads). */
export function usePoll<T>(path: string | null, ms = 5000) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [tick, setTick] = useState(0);
  const alive = useRef(true);
  useEffect(() => {
    alive.current = true;
    if (!path) return;
    let t: any;
    const run = async () => {
      try { const d = await api<T>(path); if (alive.current) { setData(d); setError(null); } }
      catch (e: any) { if (alive.current) setError(e.message); }
      finally { if (alive.current) setLoading(false); }
      if (alive.current) t = setTimeout(run, ms);
    };
    run();
    return () => { alive.current = false; clearTimeout(t); };
  }, [path, ms, tick]);
  return { data, error, loading, refresh: useCallback(() => setTick((x) => x + 1), []) };
}
