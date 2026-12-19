import { NextRequest, NextResponse } from "next/server";

import {
  getAuthenticationMode,
  getAuth0,
} from "@/lib/auth0";

export async function proxy(request: NextRequest) {
  if (getAuthenticationMode() === "disabled") {
    return NextResponse.next();
  }

  const pathname = request.nextUrl.pathname;

  const auth0 = getAuth0();

  if (pathname.startsWith("/auth/")) {
    return auth0.middleware(request);
  }

  // API route handlers enforce their own authentication.
  if (pathname.startsWith("/api/")) {
    return NextResponse.next();
  }

  const response = await auth0.middleware(request);

  const protectedRoutes = [
    "/datasets",
    "/analyst",
    "/agent",
    "/results",
  ];

  const requiresAuthentication =
    pathname === "/" ||
    protectedRoutes.some(
      (route) =>
        pathname === route ||
        pathname.startsWith(`${route}/`)
    );

  if (requiresAuthentication) {
    const session = await auth0.getSession(request);

    if (!session) {
      return NextResponse.redirect(
        new URL(
          "/auth/login",
          process.env.APP_BASE_URL
        )
      );
    }

    response.headers.set(
      "Cache-Control",
      "private, no-store"
    );
  }

  return response;
}

export const config = {
  matcher: [
    "/((?!_next/static|_next/image|favicon.ico|sitemap.xml|robots.txt).*)",
  ],
};
