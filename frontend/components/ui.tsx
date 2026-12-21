import clsx from "clsx";
import React from "react";

export const Card = ({ className, children }: { className?: string; children: React.ReactNode }) => (
  <div className={clsx("rounded-xl border border-slate-200 bg-white shadow-sm", className)}>{children}</div>
);
export const CardHeader = ({ title, sub, right }: { title: string; sub?: string; right?: React.ReactNode }) => (
  <div className="flex items-start justify-between gap-3 border-b border-slate-100 px-5 py-3.5">
    <div><h3 className="text-sm font-semibold text-slate-800">{title}</h3>{sub && <p className="mt-0.5 text-xs text-slate-500">{sub}</p>}</div>{right}
  </div>
);
const tones: Record<string, string> = {
  slate: "bg-slate-100 text-slate-700 ring-slate-200", blue: "bg-blue-50 text-blue-700 ring-blue-200",
  green: "bg-emerald-50 text-emerald-700 ring-emerald-200", amber: "bg-amber-50 text-amber-800 ring-amber-200",
  red: "bg-rose-50 text-rose-700 ring-rose-200", violet: "bg-violet-50 text-violet-700 ring-violet-200",
};
export const Badge = ({ tone = "slate", children, title }: { tone?: string; children: React.ReactNode; title?: string }) => (
  <span title={title} className={clsx("inline-flex items-center gap-1 whitespace-nowrap rounded-full px-2 py-0.5 text-[11px] font-medium ring-1 ring-inset", tones[tone])}>{children}</span>
);
export const Button = ({ variant = "primary", className, ...p }: React.ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "ghost" | "danger" | "outline" }) => (
  <button {...p} className={clsx("inline-flex items-center justify-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium transition disabled:cursor-not-allowed disabled:opacity-50",
    variant === "primary" && "bg-[var(--brand)] text-white hover:bg-[#0b3a64]", variant === "outline" && "border border-slate-300 bg-white text-slate-700 hover:bg-slate-50",
    variant === "ghost" && "text-slate-600 hover:bg-slate-100", variant === "danger" && "bg-rose-600 text-white hover:bg-rose-700", className)} />
);
export const Input = (p: React.InputHTMLAttributes<HTMLInputElement>) => (
  <input {...p} className={clsx("h-9 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm outline-none placeholder:text-slate-400 focus:border-[var(--brand)] focus:ring-2 focus:ring-blue-100", p.className)} />
);
export const Select = ({ children, ...p }: React.SelectHTMLAttributes<HTMLSelectElement>) => (
  <select {...p} className={clsx("h-9 rounded-lg border border-slate-300 bg-white px-2.5 text-sm outline-none focus:border-[var(--brand)]", p.className)}>{children}</select>
);
export const Empty = ({ icon, title, sub }: { icon?: React.ReactNode; title: string; sub?: string }) => (
  <div className="flex flex-col items-center justify-center gap-2 px-6 py-14 text-center text-slate-500">{icon}<p className="text-sm font-medium text-slate-700">{title}</p>{sub && <p className="max-w-sm text-xs">{sub}</p>}</div>
);
export const Spinner = () => <div className="h-5 w-5 animate-spin rounded-full border-2 border-slate-300 border-t-[var(--brand)]" />;
export const ErrorBox = ({ msg }: { msg: string }) => <div className="m-4 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">Could not load data: {msg}</div>;

export const STATUS_TONE: Record<string, string> = {
  AWAITING_CUSTOMER: "amber", IN_PROGRESS: "blue", RESOLVED: "green", CLOSED: "slate", OPTED_OUT: "slate",
  HUMAN_HANDOFF: "violet", ESCALATED: "red", NOT_CONTACTED: "slate",
};
export const REASON_LABEL: Record<string, string> = {
  CUSTOMER_NOT_REACHABLE: "Unreachable", FUTURE_DELIVERY_REQUESTED: "Wants later", ADDRESS_ISSUE: "Address issue",
  CUSTOMER_REFUSED: "Refused / not ordered", COD_NOT_READY: "No cash (COD)",
};
export const LANG_LABEL: Record<string, string> = { en: "English", hi: "Hindi", hinglish: "Hinglish", ta: "Tamil" };
export const OUTCOME_TONE: Record<string, string> = {
  RESCHEDULE_REQUESTED: "green", ADDRESS_CORRECTION_REQUESTED: "green", PREPAID_INTEREST: "green", CUSTOMER_REFUSED: "amber",
  CUSTOMER_DID_NOT_ORDER: "amber", HUMAN_ESCALATION: "red", UNREACHABLE: "red", STOP_REQUESTED: "slate", ABUSIVE_OR_OFF_TOPIC: "slate", UNRESOLVED: "slate",
};
const ACRONYMS = new Set(["ndr", "rto", "tms", "cod", "awb", "ai", "upi", "otp"]);
export const pretty = (s?: string | null) =>
  s
    ? s
        .replaceAll("_", " ")
        .toLowerCase()
        .split(" ")
        .map((w, i) => (ACRONYMS.has(w) ? w.toUpperCase() : i === 0 ? w.replace(/^\w/, (c) => c.toUpperCase()) : w))
        .join(" ")
    : "—";
export const ago = (iso?: string | null) => {
  if (!iso) return "—";
  const s = Math.max(0, (Date.now() - new Date(iso).getTime()) / 1000);
  if (s < 60) return `${Math.floor(s)}s ago`; if (s < 3600) return `${Math.floor(s / 60)}m ago`;
  if (s < 86400) return `${Math.floor(s / 3600)}h ago`; return `${Math.floor(s / 86400)}d ago`;
};
export const clock = (iso?: string | null) => (iso ? new Date(iso).toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit", second: "2-digit" }) : "");
