import { connection } from "next/server";

import {
  getAuthenticationMode,
  getAuth0,
} from "@/lib/auth0";

const UUID_PATTERN =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

const MAX_UPLOAD_BYTES = 6 * 1024 * 1024;
const MAX_JSON_BYTES = 64 * 1024;

const GET_OPERATIONS = new Set([
  "preview",
  "metrics",
  "revenue-by-region",
  "revenue-by-product",
]);

const POST_OPERATIONS = new Set([
  "query",
  "agent",
]);

interface RouteContext {
  params: Promise<{
    path: string[];
  }>;
}

class ProxyError extends Error {
  constructor(
    public readonly status: number,
    message: string
  ) {
    super(message);
  }
}

function errorResponse(
  status: number,
  detail: string
): Response {
  return Response.json(
    { detail },
    {
      status,
      headers: {
        "Cache-Control": "private, no-store",
        Vary: "Cookie",
      },
    }
  );
}

function validatePath(
  segments: string[],
  method: string
): string {
  if (
    method === "POST" &&
    segments.length === 1 &&
    segments[0] === "upload"
  ) {
    return "/api/v1/datasets/upload";
  }

  if (
    segments.length < 1 ||
    segments.length > 2 ||
    !UUID_PATTERN.test(segments[0])
  ) {
    throw new ProxyError(404, "Unknown API route.");
  }

  if (
    method === "GET" &&
    segments.length === 1
  ) {
    return `/api/v1/datasets/${segments[0]}`;
  }

  const operation = segments[1];

  const permitted =
    segments.length === 2 &&
    (
      (method === "GET" &&
        GET_OPERATIONS.has(operation)) ||
      (method === "POST" &&
        POST_OPERATIONS.has(operation))
    );

  if (!permitted) {
    throw new ProxyError(404, "Unknown API route.");
  }

  return `/api/v1/datasets/${segments.join("/")}`;
}

async function readBoundedBody(
  request: Request,
  maximumBytes: number
): Promise<ArrayBuffer> {
  const length = request.headers.get("content-length");

  if (
    length !== null &&
    (
      !/^\d+$/.test(length) ||
      Number(length) > maximumBytes
    )
  ) {
    throw new ProxyError(
      413,
      "Request body exceeds the permitted size."
    );
  }

  if (!request.body) {
    throw new ProxyError(400, "Request body is required.");
  }

  const reader = request.body.getReader();

  const chunks: Uint8Array[] = [];

  let total = 0;
  let timedOut = false;

  const timeout = setTimeout(() => {
    timedOut = true;

    void reader.cancel().catch(() => undefined);
  }, 15000);

  try {
    while (true) {
      const { done, value } = await reader.read();

      if (timedOut) {
        throw new ProxyError(408, "Request body timed out.");
      }

      if (done) {
        break;
      }

      total += value.byteLength;

      if (total > maximumBytes) {
        void reader.cancel().catch(() => undefined);

        throw new ProxyError(
          413,
          "Request body exceeds the permitted size."
        );
      }

      chunks.push(value);
    }

    const buffer = new Uint8Array(total);

    let offset = 0;

    for (const chunk of chunks) {
      buffer.set(chunk, offset);
      offset += chunk.byteLength;
    }

    return buffer.buffer;
  } finally {
    clearTimeout(timeout);
    reader.releaseLock();
  }
}

async function authenticate(
  backendUrl: string
): Promise<string> {
  const auth0 = getAuth0();

  const session = await auth0.getSession();

  if (!session?.user?.sub) {
    throw new ProxyError(401, "Authentication required.");
  }

  let token: string;

  try {
    token = (await auth0.getAccessToken()).token;
  } catch {
    throw new ProxyError(
      401,
      "Session expired. Please sign in again."
    );
  }

  if (!token) {
    throw new ProxyError(401, "Access token unavailable.");
  }

  const verification = await fetch(
    new URL("/api/v1/auth/me", backendUrl),
    {
      headers: {
        Authorization: `Bearer ${token}`,
        Accept: "application/json",
      },

      cache: "no-store",
      redirect: "error",
      signal: AbortSignal.timeout(15000),
    }
  );

  if (
    verification.status === 401 ||
    verification.status === 403
  ) {
    throw new ProxyError(
      verification.status,
      "Backend authorization failed."
    );
  }

  if (!verification.ok) {
    throw new ProxyError(
      502,
      "Backend authentication unavailable."
    );
  }

  const principal = await verification.json();

  if (principal?.subject !== session.user.sub) {
    throw new ProxyError(
      403,
      "Authenticated identity mismatch."
    );
  }

  return token;
}

async function forwardRequest(
  request: Request,
  context: RouteContext
): Promise<Response> {
  await connection();

  try {
    const { path: segments } = await context.params;

    const backendPath = validatePath(
      segments,
      request.method
    );

    const mode = getAuthenticationMode();

    const backendUrl =
      process.env.BACKEND_URL ??
      (
        mode === "disabled"
          ? "http://127.0.0.1:8000"
          : ""
      );

    if (!backendUrl) {
      throw new ProxyError(
        503,
        "Backend configuration unavailable."
      );
    }

    const headers = new Headers({
      Accept: "application/json",
    });

    if (mode === "auth0") {
      if (request.method === "POST") {
        const appBaseUrl = process.env.APP_BASE_URL;

        if (
          !appBaseUrl ||
          request.headers.get("origin") !==
            new URL(appBaseUrl).origin
        ) {
          throw new ProxyError(
            403,
            "Untrusted request origin."
          );
        }
      }

      const token = await authenticate(backendUrl);

      headers.set(
        "Authorization",
        `Bearer ${token}`
      );
    }

    const destination =
      new URL(backendPath, backendUrl);

    const incomingUrl = new URL(request.url);

    for (const [key, value] of incomingUrl.searchParams) {
      if (
        segments[1] !== "preview" ||
        !["limit", "offset"].includes(key)
      ) {
        throw new ProxyError(
          400,
          "Unsupported query parameter."
        );
      }

      destination.searchParams.append(key, value);
    }

    let body: ArrayBuffer | undefined;

    if (request.method === "POST") {
      const contentType =
        request.headers.get("content-type") ?? "";

      const isUpload =
        segments.length === 1 &&
        segments[0] === "upload";

      const expectedType = isUpload
        ? "multipart/form-data"
        : "application/json";

      if (
        contentType.split(";")[0].trim().toLowerCase() !==
        expectedType
      ) {
        throw new ProxyError(
          415,
          "Unsupported content type."
        );
      }

      headers.set("Content-Type", contentType);

      body = await readBoundedBody(
        request,
        isUpload
          ? MAX_UPLOAD_BYTES
          : MAX_JSON_BYTES
      );
    }

    const timeout =
      segments[1] === "agent"
        ? 235000
        : segments[1] === "query"
          ? 175000
          : 25000;

    const upstream = await fetch(
      destination,
      {
        method: request.method,
        headers,
        body,
        cache: "no-store",
        redirect: "error",
        signal: AbortSignal.any([
          request.signal,
          AbortSignal.timeout(timeout),
        ]),
      }
    );

    const responseHeaders = new Headers({
      "Cache-Control": "private, no-store",
      "X-Content-Type-Options": "nosniff",
      Vary: "Cookie",
    });

    for (const name of [
      "content-type",
      "retry-after",
      "x-request-id",
    ]) {
      const value = upstream.headers.get(name);

      if (value) {
        responseHeaders.set(name, value);
      }
    }

    return new Response(upstream.body, {
      status: upstream.status,
      headers: responseHeaders,
    });
  } catch (error) {
    if (error instanceof ProxyError) {
      return errorResponse(
        error.status,
        error.message
      );
    }

    return errorResponse(
      502,
      "Unable to complete the backend request."
    );
  }
}

export async function GET(
  request: Request,
  context: RouteContext
): Promise<Response> {
  return forwardRequest(request, context);
}

export async function POST(
  request: Request,
  context: RouteContext
): Promise<Response> {
  return forwardRequest(request, context);
}
