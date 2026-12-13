import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

// Host-based routing: admin.yourproduct.in/* -> /admin/*, app.yourproduct.in/ -> /dashboard.
// (Authorization is still enforced by the backend API - this is routing only.)
export function proxy(req: NextRequest) {
  const host = req.headers.get("host") ?? "";
  const { pathname } = req.nextUrl;
  if (host.startsWith("admin.") && !pathname.startsWith("/admin") && !pathname.startsWith("/_next")) {
    const url = req.nextUrl.clone();
    url.pathname = "/admin" + (pathname === "/" ? "/dashboard" : pathname);
    return NextResponse.rewrite(url);
  }
  if (host.startsWith("app.") && pathname === "/") {
    const url = req.nextUrl.clone();
    url.pathname = "/dashboard";
    return NextResponse.redirect(url);
  }
  return NextResponse.next();
}

export const config = { matcher: ["/((?!api|_next/static|_next/image|favicon.ico).*)"] };
