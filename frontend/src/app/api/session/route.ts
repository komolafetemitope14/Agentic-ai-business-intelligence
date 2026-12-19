import { createHash } from "node:crypto";
import { connection } from "next/server";

import {
  getAuthenticationMode,
  getAuth0,
} from "@/lib/auth0";

function respond(
  data: Record<string, unknown>,
  status = 200
): Response {
  return Response.json(data, {
    status,
    headers: {
      "Cache-Control": "private, no-store",
      Vary: "Cookie",
    },
  });
}

export async function GET(): Promise<Response> {
  await connection();

  try {
    if (getAuthenticationMode() === "disabled") {
      return respond({
        mode: "disabled",
        storageKey: "agentic-bi-active-dataset",
      });
    }

    const auth0 = getAuth0();

    const session = await auth0.getSession();

    if (!session?.user?.sub) {
      return respond(
        { detail: "Authentication required." },
        401
      );
    }

    let expiresAt: number;

    try {
      const access = await auth0.getAccessToken();

      expiresAt = access.expiresAt;
    } catch {
      return respond(
        { detail: "Session expired." },
        401
      );
    }

    const expiresInMs =
      expiresAt * 1000 - Date.now();

    if (
      !Number.isFinite(expiresInMs) ||
      expiresInMs <= 0
    ) {
      return respond(
        { detail: "Session expired." },
        401
      );
    }

    const scope = createHash("sha256")
      .update(
        `${process.env.AUTH0_DOMAIN}\0${session.user.sub}`
      )
      .digest("hex");

    const displayName =
      session.user.name ??
      session.user.nickname ??
      "Business analyst";

    return respond({
      mode: "auth0",
      displayName,
      expiresInMs,
      storageKey: `agentic-bi-dataset-${scope}`,
    });
  } catch {
    return respond(
      { detail: "Session service unavailable." },
      503
    );
  }
}
