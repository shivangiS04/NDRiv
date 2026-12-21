// Runtime proxy for the backend health check (next.config rewrites are fixed at build time, so env-based targets can't use them).
export const dynamic = "force-dynamic";
const RAW = process.env.BACKEND_URL || "http://localhost:8000";
const BACKEND = (RAW.startsWith("http") ? RAW : `http://${RAW}`).replace(/\/$/, "");

export async function GET() {
  try {
    const r = await fetch(`${BACKEND}/health`, { cache: "no-store" });
    return new Response(await r.text(), { status: r.status, headers: { "content-type": "application/json" } });
  } catch {
    return new Response(JSON.stringify({ status: "down", detail: "backend unreachable" }), { status: 503, headers: { "content-type": "application/json" } });
  }
}
