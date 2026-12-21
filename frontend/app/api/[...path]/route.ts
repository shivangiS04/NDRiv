// Server-side proxy: the browser never sees the ops token or any TMS credential.
import { NextRequest } from "next/server";

export const dynamic = "force-dynamic";
const RAW = process.env.BACKEND_URL || "http://localhost:8000";
const BACKEND = (RAW.startsWith("http") ? RAW : `http://${RAW}`).replace(/\/$/, "");

async function proxy(req: NextRequest, { params }: { params: { path: string[] } }) {
  const path = params.path.join("/");
  const url = `${BACKEND}/api/${path}${req.nextUrl.search}`;
  const headers = new Headers({ "content-type": req.headers.get("content-type") || "application/json" });
  if (path.startsWith("ops/")) headers.set("authorization", `Bearer ${process.env.OPS_API_TOKEN || ""}`);
  const body = ["GET", "HEAD"].includes(req.method) ? undefined : await req.text();
  const r = await fetch(url, { method: req.method, headers, body, cache: "no-store" });
  return new Response(await r.text(), { status: r.status, headers: { "content-type": r.headers.get("content-type") || "application/json" } });
}
export { proxy as GET, proxy as POST, proxy as PUT, proxy as DELETE };
