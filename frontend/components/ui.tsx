import clsx from "clsx";
import React from "react";

/** Modelled saving per avoided RTO: midpoint of the ₹150–200 two-way freight in docs/discovery.md. */
export const RTO_COST_INR = 175;

export const Card = ({ className, children }: { className?: string; children: React.ReactNode }) => (
  <div className={clsx("rounded-xl border border-line bg-surface", className)}>{children}</div>
);
export const CardHeader = ({ title, sub, right }: { title: string; sub?: string; right?: React.ReactNode }) => (
  <div className="flex items-start justify-between gap-3 border-b border-line px-4 py-3">
    <div><h3 className="text-[13px] font-semibold tracking-tight text-fg">{title}</h3>{sub && <p className="mt-0.5 text-xs text-muted">{sub}</p>}</div>{right}
  </div>
);
const tones: Record<string, string> = {
  slate: "bg-raised text-muted ring-line", blue: "bg-info/10 text-info ring-info/25",
  green: "bg-rescue/10 text-rescue ring-rescue/25", amber: "bg-saffron/10 text-saffron ring-saffron/25",
  red: "bg-risk/10 text-risk ring-risk/25", violet: "bg-handoff/10 text-handoff ring-handoff/25",
};
export const Badge = ({ tone = "slate", children, title }: { tone?: string; children: React.ReactNode; title?: string }) => (
  <span title={title} className={clsx("inline-flex items-center gap-1 whitespace-nowrap rounded-md px-1.5 py-0.5 text-[11px] font-medium ring-1 ring-inset", tones[tone])}>{children}</span>
);
export const Button = ({ variant = "primary", className, ...p }: React.ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "ghost" | "danger" | "outline" | "handoff" }) => (
  <button {...p} className={clsx("inline-flex items-center justify-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium transition active:scale-[.98] disabled:cursor-not-allowed disabled:opacity-40",
    variant === "primary" && "bg-saffron text-ink hover:bg-[#ffb155]", variant === "outline" && "border border-line bg-raised text-fg hover:border-faint",
    variant === "ghost" && "text-muted hover:bg-raised hover:text-fg", variant === "danger" && "bg-risk text-ink hover:bg-[#ff8585]",
    variant === "handoff" && "bg-handoff text-ink hover:bg-[#bba8ff]", className)} />
);
export const Input = React.forwardRef<HTMLInputElement, React.InputHTMLAttributes<HTMLInputElement>>(function Input(p, ref) { return (
  <input ref={ref} {...p} className={clsx("h-9 w-full rounded-lg border border-line bg-ink px-3 text-sm text-fg outline-none placeholder:text-faint focus:border-saffron focus:ring-2 focus:ring-saffron/20", p.className)} />
); });
export const Select = ({ children, ...p }: React.SelectHTMLAttributes<HTMLSelectElement>) => (
  <select {...p} className={clsx("h-9 rounded-lg border border-line bg-ink px-2.5 text-sm text-fg outline-none focus:border-saffron", p.className)}>{children}</select>
);
export const Empty = ({ icon, title, sub }: { icon?: React.ReactNode; title: string; sub?: string }) => (
  <div className="flex flex-col items-center justify-center gap-2 px-6 py-14 text-center text-muted">{icon}<p className="text-sm font-medium text-fg">{title}</p>{sub && <p className="max-w-sm text-xs">{sub}</p>}</div>
);
export const Spinner = () => <div className="h-5 w-5 animate-spin rounded-full border-2 border-line border-t-saffron" role="status" aria-label="Loading" />;
export const ErrorBox = ({ msg }: { msg: string }) => <div className="m-4 rounded-lg border border-risk/30 bg-risk/10 px-4 py-3 text-sm text-risk">Could not load data: {msg}</div>;
export const Skeleton = ({ className }: { className?: string }) => <div className={clsx("animate-pulse rounded-lg bg-raised", className)} />;

export const STATUS_TONE: Record<string, string> = {
  AWAITING_CUSTOMER: "amber", IN_PROGRESS: "blue", RESOLVED: "green", CLOSED: "slate", OPTED_OUT: "slate",
  HUMAN_HANDOFF: "violet", ESCALATED: "red", NOT_CONTACTED: "slate",
};
/** Plain-language status for operators: says who has the ball. */
export const STATUS_LABEL: Record<string, string> = {
  AWAITING_CUSTOMER: "Waiting on customer", IN_PROGRESS: "AI is mid-chat", RESOLVED: "Resolved", CLOSED: "Closed", OPTED_OUT: "Opted out",
  HUMAN_HANDOFF: "You have this", ESCALATED: "Needs a human", NOT_CONTACTED: "Not contacted yet",
};
export const REASON_LABEL: Record<string, string> = {
  CUSTOMER_NOT_REACHABLE: "Unreachable", FUTURE_DELIVERY_REQUESTED: "Wants later", ADDRESS_ISSUE: "Address issue",
  CUSTOMER_REFUSED: "Refused / not ordered", COD_NOT_READY: "No cash (COD)",
};
export const LANG_LABEL: Record<string, string> = { en: "English", hi: "Hindi", hinglish: "Hinglish", ta: "Tamil" };
export const LANG_SHORT: Record<string, string> = { en: "EN", hi: "हिं", hinglish: "Hing", ta: "த" };
export const OUTCOME_TONE: Record<string, string> = {
  RESCHEDULE_REQUESTED: "green", ADDRESS_CORRECTION_REQUESTED: "green", PREPAID_INTEREST: "green", CUSTOMER_REFUSED: "amber",
  CUSTOMER_DID_NOT_ORDER: "amber", HUMAN_ESCALATION: "red", UNREACHABLE: "red", STOP_REQUESTED: "slate", ABUSIVE_OR_OFF_TOPIC: "slate", UNRESOLVED: "slate",
};
const ACRONYMS = new Set(["ndr", "rto", "tms", "cod", "awb", "ai", "upi", "otp"]);
export const pretty = (s?: string | null) =>
  s
    ? s.replaceAll("_", " ").toLowerCase().split(" ")
        .map((w, i) => (ACRONYMS.has(w) ? w.toUpperCase() : i === 0 ? w.replace(/^\w/, (c) => c.toUpperCase()) : w)).join(" ")
    : "—";
export const ago = (iso?: string | null) => {
  if (!iso) return "—";
  const s = Math.max(0, (Date.now() - new Date(iso).getTime()) / 1000);
  if (s < 60) return `${Math.floor(s)}s ago`; if (s < 3600) return `${Math.floor(s / 60)}m ago`;
  if (s < 86400) return `${Math.floor(s / 3600)}h ago`; return `${Math.floor(s / 86400)}d ago`;
};
export const ageMin = (iso?: string | null) => (iso ? Math.max(0, (Date.now() - new Date(iso).getTime()) / 60000) : 0);
export const clock = (iso?: string | null) => (iso ? new Date(iso).toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit", second: "2-digit" }) : "");
export const inr = (n: number) => `₹${n.toLocaleString("en-IN")}`;
