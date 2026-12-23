import { NextRequest, NextResponse } from "next/server";

// Optional password gate for the whole console (pages, /api proxy). Disabled unless CONSOLE_PASSWORD is set, so a demo
// deployment stays open while a production one can be locked with a single env var. /health stays open for platform probes.
export const config = { matcher: ["/((?!_next/static|_next/image|favicon.ico|health).*)"] };

export function middleware(req: NextRequest) {
  const pw = process.env.CONSOLE_PASSWORD;
  if (!pw) return NextResponse.next();
  const h = req.headers.get("authorization") || "";
  if (h.startsWith("Basic ")) {
    try {
      const decoded = atob(h.slice(6));
      const given = decoded.slice(decoded.indexOf(":") + 1);
      if (given === pw) return NextResponse.next();
    } catch {}
  }
  return new NextResponse("Authentication required", { status: 401, headers: { "WWW-Authenticate": 'Basic realm="NDR console"' } });
}
