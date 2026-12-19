import { connection } from "next/server";

import {
  getAuthenticationMode,
  getAuth0,
} from "@/lib/auth0";

function jsonResponse(
  body: Record<string, unknown>,
  status: number
): Response {
  return Response.json(body, {
    status,
    headers: {
      "Cache-Control": "private, no-store",
      Vary: "Cookie",
    },
  });
}

export async function GET(): Promise<Response> {
  await connection();

  if (getAuthenticationMode() !== "auth0") {
    return jsonResponse(
      { detail: "Authentication is disabled." },
      404
    );
  }

  const auth0 = getAuth0();

  try {
    const session = await auth0.getSession();

    if (!session?.user?.sub) {
      return jsonResponse(
        { detail: "Authentication required." },
        401
      );
    }

    let token: string;

    try {
      const result = await auth0.getAccessToken();
      token = result.token;
    } catch {
      return jsonResponse(
        { detail: "Session expired. Please sign in again." },
        401
      );
    }

    if (!token) {
      return jsonResponse(
        { detail: "Access token unavailable." },
        401
      );
    }

    const backendUrl = process.env.BACKEND_URL;

    if (!backendUrl) {
      return jsonResponse(
        { detail: "Backend configuration unavailable." },
        503
      );
    }

    const response = await fetch(
      new URL("/api/v1/auth/me", backendUrl),
      {
        method: "GET",

        headers: {
          Authorization: `Bearer ${token}`,
          Accept: "application/json",
        },

        cache: "no-store",
        redirect: "error",
        signal: AbortSignal.timeout(15000),
      }
    );

    if (response.status === 401) {
      return jsonResponse(
        { detail: "Backend rejected the access token." },
        401
      );
    }

    if (response.status === 403) {
      return jsonResponse(
        { detail: "Required API permission is missing." },
        403
      );
    }

    if (!response.ok) {
      return jsonResponse(
        { detail: "Backend authentication failed." },
        502
      );
    }

    const principal = await response.json();

    if (principal?.subject !== session.user.sub) {
      return jsonResponse(
        { detail: "Authenticated identity mismatch." },
        403
      );
    }

    return jsonResponse(
      {
        authenticated: true,
        subject: principal.subject,
        backend_verified: true,
      },
      200
    );
  } catch {
    return jsonResponse(
      { detail: "Authentication service unavailable." },
      503
    );
  }
}
