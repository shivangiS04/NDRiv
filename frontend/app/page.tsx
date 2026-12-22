"use client";
import { Command, Gauge, Headset, LineChart, Settings2 } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import CommandPalette, { Cmd } from "@/components/CommandPalette";
import DemoLauncher, { SCENARIOS, launchScenario } from "@/components/DemoLauncher";
import Desk, { LaneId } from "@/components/Desk";
import Overview from "@/components/Overview";
import Pulse from "@/components/Pulse";
import { Analytics, Brands, System } from "@/components/Others";
import { post, usePoll } from "@/lib/api";

const NAV = [
  { id: "desk", label: "Desk", icon: Headset }, { id: "insights", label: "Insights", icon: LineChart },
  { id: "brands", label: "Brands", icon: Settings2 }, { id: "system", label: "System", icon: Gauge },
] as const;
type View = (typeof NAV)[number]["id"];

export default function Home() {
  const [view, setView] = useState<View>("desk");
  const [open, setOpen] = useState<string | null>(null);
  const [scope, setScope] = useState("pilot");
  const [palette, setPalette] = useState(false);
  const [laneHint, setLaneHint] = useState<{ lane: LaneId; n: number } | null>(null);
  const { data: overview } = usePoll<any>(`overview?scope=${scope}`, 4000);

  useEffect(() => {
    const h = (e: KeyboardEvent) => { if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") { e.preventDefault(); setPalette((p) => !p); } };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, []);

  const jump = useCallback((awb: string, lane?: LaneId) => { setView("desk"); setOpen(awb); if (lane) setLaneHint({ lane, n: Date.now() }); }, []);
  const commands: Cmd[] = useMemo(() => [
    ...NAV.map((n) => ({ id: `go-${n.id}`, label: `Go to ${n.label}`, run: () => setView(n.id) })),
    ...SCENARIOS.map((s) => ({ id: `demo-${s.id}`, label: `Simulate: ${s.label}`, hint: s.sub, run: () => { launchScenario(s).then((awb) => jump(awb, "ai")).catch(() => {}); } })),
    { id: "sync", label: "Sync NDR feed from TMS", run: () => { post("sync").catch(() => {}); } },
    { id: "scope", label: scope === "pilot" ? "Show all tenants (incl. evaluator)" : "Show pilot tenant only", run: () => setScope(scope === "pilot" ? "all" : "pilot") },
  ], [scope, jump]);

  return (
    <div className="flex min-h-screen [--bot:56px] [--hdr:60px] md:[--bot:0px]">
      <aside className="sticky top-0 hidden h-screen w-[68px] shrink-0 flex-col items-center gap-1 border-r border-line bg-surface/60 py-3 md:flex">
        <div className="mb-3 grid h-9 w-9 place-items-center rounded-xl bg-saffron font-bold text-ink" title="Dellivery Rescue Desk">D</div>
        {NAV.map((n) => (
          <button key={n.id} onClick={() => setView(n.id)} aria-label={n.label} aria-current={view === n.id} title={n.label}
            className={`group flex w-14 flex-col items-center gap-1 rounded-xl py-2 text-[10px] font-medium transition ${view === n.id ? "bg-raised text-saffron" : "text-muted hover:text-fg"}`}>
            <n.icon size={18} />{n.label}</button>))}
        <div className="mt-auto px-2 text-center text-[9px] leading-tight text-faint">PII masked<br />by default</div>
      </aside>
      <main className="min-w-0 flex-1">
        <header className="sticky top-0 z-30 flex h-[60px] items-center gap-4 border-b border-line bg-ink/85 px-4 backdrop-blur">
          <div className="grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-saffron text-sm font-bold text-ink md:hidden">D</div>
          <Pulse d={overview} />
          <div className="flex shrink-0 items-center gap-2">
            <button onClick={() => setScope(scope === "pilot" ? "all" : "pilot")} title="Data scope" className="hidden rounded-lg border border-line px-2.5 py-1.5 text-xs text-muted hover:text-fg sm:block">{scope === "pilot" ? "Pilot tenant" : "All tenants"}</button>
            <button onClick={() => setPalette(true)} aria-label="Open command palette" className="hidden items-center gap-1.5 rounded-lg border border-line px-2.5 py-1.5 text-xs text-muted hover:text-fg sm:flex"><Command size={12} />Search<kbd>⌘K</kbd></button>
            <DemoLauncher onLaunched={(awb) => jump(awb, "ai")} />
          </div>
        </header>
        {view === "desk" && <Desk scope={scope} overview={overview} open={open} setOpen={setOpen} laneHint={laneHint} />}
        {view !== "desk" && (
          <div className="mx-auto max-w-[1400px] space-y-5 p-4 pb-20 md:p-6">
            {view === "insights" && <><Overview scope={scope} /><h2 className="pt-2 text-sm font-semibold text-muted">Breakdowns</h2><Analytics scope={scope} /></>}
            {view === "brands" && <Brands scope={scope} />}
            {view === "system" && <System scope={scope} />}
          </div>)}
      </main>
      <nav className="fixed inset-x-0 bottom-0 z-40 grid h-14 grid-cols-4 border-t border-line bg-surface md:hidden">
        {NAV.map((n) => <button key={n.id} onClick={() => setView(n.id)} className={`flex flex-col items-center justify-center gap-0.5 text-[10px] ${view === n.id ? "text-saffron" : "text-muted"}`}><n.icon size={18} />{n.label}</button>)}</nav>
      <CommandPalette open={palette} onClose={() => setPalette(false)} commands={commands} scope={scope} onOpenAwb={(a) => jump(a)} />
    </div>
  );
}
