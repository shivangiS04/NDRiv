import { NextRequest, NextResponse } from "next/server";

// Console access model. Disabled unless CONSOLE_PASSWORD is set (local dev stays open).
//
// When CONSOLE_PASSWORD is set the console has two tiers:
//   * public read-only (default): anyone may open the pages and read masked data (GET/HEAD) so reviewers can look around;
//   * authenticated (HTTP Basic, the password): everything else: every state-changing request (takeover, operator
//     messages, close, sync, brand edits, simulate/demo actions) and PII reveal (?reveal=true).
// Set CONSOLE_PUBLIC_READONLY=false to require the password for everything. /health stays open for platform probes.
// The ops bearer token never leaves the server-side proxy; this gate only decides who may use it.
export const config = { matcher: ["/((?!_next/static|_next/image|favicon.ico|health).*)"] };

function authorised(req: NextRequest, pw: string): boolean {
  const h = req.headers.get("authorization") || "";
  if (!h.startsWith("Basic ")) return false;
  try {
    const decoded = atob(h.slice(6));
    const given = decoded.slice(decoded.indexOf(":") + 1);
    if (given.length !== pw.length) return false;
    let diff = 0;                                   // constant-time compare
    for (let i = 0; i < pw.length; i++) diff |= given.charCodeAt(i) ^ pw.charCodeAt(i);
    return diff === 0;
  } catch {
    return false;
  }
}

export function middleware(req: NextRequest) {
  const pw = process.env.CONSOLE_PASSWORD;
  if (!pw) return NextResponse.next();
  if (authorised(req, pw)) return NextResponse.next();
  const readOnlyPublic = process.env.CONSOLE_PUBLIC_READONLY !== "false";
  const isRead = req.method === "GET" || req.method === "HEAD";
  const wantsReveal = req.nextUrl.searchParams.get("reveal") === "true";
  if (readOnlyPublic && isRead && !wantsReveal) return NextResponse.next();
  return new NextResponse("Authentication required: this action changes data or reveals customer details.", {
    status: 401, headers: { "WWW-Authenticate": 'Basic realm="NDR console (actions)"' },
  });
}
