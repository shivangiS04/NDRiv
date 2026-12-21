"use client";
import { BarChart3, Gauge, Inbox, LayoutDashboard, MessagesSquare, Settings2, Truck } from "lucide-react";
import { useState } from "react";
import Detail from "@/components/Detail";
import Overview from "@/components/Overview";
import Queue from "@/components/Queue";
import { Analytics, Brands, System } from "@/components/Others";
import { Select } from "@/components/ui";

const NAV = [
  { id: "overview", label: "Overview", icon: LayoutDashboard }, { id: "queue", label: "NDR Queue", icon: Inbox },
  { id: "conversations", label: "Conversations", icon: MessagesSquare }, { id: "shipments", label: "Shipments", icon: Truck },
  { id: "analytics", label: "Analytics", icon: BarChart3 }, { id: "brands", label: "Brand Settings", icon: Settings2 }, { id: "system", label: "System Health", icon: Gauge },
];

export default function Home() {
  const [tab, setTab] = useState("overview");
  const [open, setOpen] = useState<string | null>(null);
  const [scope, setScope] = useState("pilot");
  const title = NAV.find((n) => n.id === tab)!.label;
  return (
    <div className="flex min-h-screen">
      <aside className="sticky top-0 hidden h-screen w-60 shrink-0 flex-col border-r border-slate-200 bg-white md:flex">
        <div className="flex items-center gap-2.5 px-5 py-5"><div className="grid h-8 w-8 place-items-center rounded-lg bg-[var(--brand)] text-sm font-bold text-white">D</div>
          <div className="leading-tight"><div className="text-sm font-semibold">Dellivery</div><div className="text-[11px] text-slate-500">NDR Rescue</div></div></div>
        <nav className="flex-1 space-y-0.5 px-3">{NAV.map((n) => (
          <button key={n.id} onClick={() => setTab(n.id)} className={`flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-sm ${tab === n.id ? "bg-blue-50 font-medium text-blue-800" : "text-slate-600 hover:bg-slate-100"}`}><n.icon size={16} />{n.label}</button>))}</nav>
        <div className="border-t border-slate-100 p-4 text-[11px] leading-relaxed text-slate-500">Customer PII is masked by default. Data source: TMS sandbox; chat channel is simulated.</div>
      </aside>
      <main className="min-w-0 flex-1">
        <header className="sticky top-0 z-20 flex items-center justify-between border-b border-slate-200 bg-white/90 px-6 py-3 backdrop-blur">
          <div><h1 className="text-lg font-semibold">{title}</h1><p className="text-xs text-slate-500">Live: refreshes automatically every few seconds</p></div>
          <div className="flex items-center gap-2"><span className="hidden text-xs text-slate-500 sm:inline">Data scope</span>
            <Select value={scope} onChange={(e) => setScope(e.target.value)}><option value="pilot">Pilot tenant</option><option value="all">All tenants (incl. evaluator)</option></Select>
            <Select className="md:hidden" value={tab} onChange={(e) => setTab(e.target.value)}>{NAV.map((n) => <option key={n.id} value={n.id}>{n.label}</option>)}</Select></div>
        </header>
        <div className="p-6">
          {tab === "overview" && <Overview scope={scope} />}
          {tab === "queue" && <Queue scope={scope} onOpen={setOpen} queue />}
          {tab === "conversations" && <Queue scope={scope} onOpen={setOpen} contactedOnly />}
          {tab === "shipments" && <Queue scope={scope} onOpen={setOpen} />}
          {tab === "analytics" && <Analytics scope={scope} />}
          {tab === "brands" && <Brands scope={scope} />}
          {tab === "system" && <System scope={scope} />}
        </div>
      </main>
      {open && <Detail awb={open} onClose={() => setOpen(null)} />}
    </div>
  );
}
