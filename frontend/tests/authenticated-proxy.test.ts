import {
  afterEach,
  beforeEach,
  describe,
  expect,
  it,
  vi,
} from "vitest";

const auth = vi.hoisted(() => ({
  mode: vi.fn(),
  session: vi.fn(),
  token: vi.fn(),
}));

vi.mock("@/lib/auth0", () => ({
  getAuthenticationMode: auth.mode,

  getAuth0: () => ({
    getSession: auth.session,
    getAccessToken: auth.token,
  }),
}));

vi.mock("next/server", () => ({
  connection: vi.fn().mockResolvedValue(undefined),
}));

import {
  GET,
  POST,
} from "@/app/api/backend/api/v1/datasets/[...path]/route";

const DATASET_ID =
  "00000000-0000-4000-8000-000000000001";

const SUBJECT = "auth0|test-user-a";

const TOKEN = "synthetic-test-access-token";

const BASE_URL = "http://localhost:3001";

const BACKEND_URL = "http://127.0.0.1:8001";

const fetchMock = vi.fn();

function context(...path: string[]) {
  return {
    params: Promise.resolve({ path }),
  };
}

function request(
  path: string,
  options: RequestInit = {}
): Request {
  return new Request(
    `${BASE_URL}/api/backend/api/v1/datasets/${path}`,
    options
  );
}

function verifyIdentity(subject = SUBJECT) {
  fetchMock.mockResolvedValueOnce(
    Response.json({ subject })
  );
}

beforeEach(() => {
  vi.clearAllMocks();

  fetchMock.mockReset();

  vi.stubGlobal("fetch", fetchMock);

  vi.stubEnv("BACKEND_URL", BACKEND_URL);
  vi.stubEnv("APP_BASE_URL", BASE_URL);

  auth.mode.mockReturnValue("auth0");

  auth.session.mockResolvedValue({
    user: { sub: SUBJECT },
  });

  auth.token.mockResolvedValue({
    token: TOKEN,
  });
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

describe("Authenticated dataset proxy", () => {
  it("rejects anonymous requests", async () => {
    auth.session.mockResolvedValue(null);

    const response = await GET(
      request(`${DATASET_ID}/metrics`),
      context(DATASET_ID, "metrics")
    );

    expect(response.status).toBe(401);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("rejects expired access tokens", async () => {
    auth.token.mockRejectedValue(
      new Error("Expired token")
    );

    const response = await GET(
      request(`${DATASET_ID}/metrics`),
      context(DATASET_ID, "metrics")
    );

    expect(response.status).toBe(401);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("rejects unknown API operations", async () => {
    const response = await GET(
      request(`${DATASET_ID}/unknown`),
      context(DATASET_ID, "unknown")
    );

    expect(response.status).toBe(404);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("rejects invalid dataset identifiers", async () => {
    const response = await GET(
      request("invalid-id/metrics"),
      context("invalid-id", "metrics")
    );

    expect(response.status).toBe(404);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("rejects mismatched backend identities", async () => {
    verifyIdentity("auth0|test-user-b");

    const response = await GET(
      request(`${DATASET_ID}/metrics`),
      context(DATASET_ID, "metrics")
    );

    expect(response.status).toBe(403);
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it("rejects insufficient API permissions", async () => {
    fetchMock.mockResolvedValueOnce(
      Response.json(
        { detail: "Forbidden" },
        { status: 403 }
      )
    );

    const response = await GET(
      request(`${DATASET_ID}/metrics`),
      context(DATASET_ID, "metrics")
    );

    expect(response.status).toBe(403);
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it("forwards the server access token", async () => {
    verifyIdentity();

    fetchMock.mockResolvedValueOnce(
      Response.json({
        total_revenue: 33820,
      })
    );

    const response = await GET(
      request(`${DATASET_ID}/metrics`, {
        headers: {
          Authorization: "Bearer untrusted-browser-token",
          Cookie: "untrusted-browser-cookie",
        },
      }),
      context(DATASET_ID, "metrics")
    );

    expect(response.status).toBe(200);

    const [url, options] = fetchMock.mock.calls[1];

    expect(String(url)).toBe(
      `${BACKEND_URL}/api/v1/datasets/${DATASET_ID}/metrics`
    );

    const headers = new Headers(options.headers);

    expect(headers.get("authorization")).toBe(
      `Bearer ${TOKEN}`
    );

    expect(headers.has("cookie")).toBe(false);

    expect(response.headers.get("cache-control")).toBe(
      "private, no-store"
    );
  });

  it("preserves dataset ownership rejection", async () => {
    verifyIdentity();

    fetchMock.mockResolvedValueOnce(
      Response.json(
        { detail: "Dataset not found." },
        { status: 404 }
      )
    );

    const response = await GET(
      request(`${DATASET_ID}/metrics`),
      context(DATASET_ID, "metrics")
    );

    expect(response.status).toBe(404);
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it("rejects untrusted POST origins", async () => {
    const response = await POST(
      request(`${DATASET_ID}/query`, {
        method: "POST",
        headers: {
          Origin: "https://untrusted.example",
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          question: "Total revenue?",
        }),
      }),
      context(DATASET_ID, "query")
    );

    expect(response.status).toBe(403);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("rejects oversized JSON requests", async () => {
    verifyIdentity();

    const response = await POST(
      request(`${DATASET_ID}/query`, {
        method: "POST",
        headers: {
          Origin: BASE_URL,
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          question: "x".repeat(65536),
        }),
      }),
      context(DATASET_ID, "query")
    );

    expect(response.status).toBe(413);
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it("forwards authenticated CSV uploads", async () => {
    verifyIdentity();

    fetchMock.mockResolvedValueOnce(
      Response.json(
        { dataset_id: DATASET_ID },
        { status: 201 }
      )
    );

    const form = new FormData();

    form.append(
      "file",
      new Blob(
        ["region,revenue\nLagos,100\n"],
        { type: "text/csv" }
      ),
      "sales.csv"
    );

    const response = await POST(
      request("upload", {
        method: "POST",
        headers: {
          Origin: BASE_URL,
        },
        body: form,
      }),
      context("upload")
    );

    expect(response.status).toBe(201);

    const [, options] = fetchMock.mock.calls[1];

    const headers = new Headers(options.headers);

    expect(headers.get("authorization")).toBe(
      `Bearer ${TOKEN}`
    );

    expect(headers.get("content-type")).toContain(
      "multipart/form-data"
    );

    expect(
      new TextDecoder().decode(options.body)
    ).toContain("Lagos,100");
  });

  it("preserves demonstration mode without credentials", async () => {
    auth.mode.mockReturnValue("disabled");

    fetchMock.mockResolvedValueOnce(
      Response.json({
        total_revenue: 33820,
      })
    );

    const response = await GET(
      request(`${DATASET_ID}/metrics`, {
        headers: {
          Authorization: "Bearer untrusted-token",
        },
      }),
      context(DATASET_ID, "metrics")
    );

    expect(response.status).toBe(200);

    expect(auth.session).not.toHaveBeenCalled();

    expect(fetchMock).toHaveBeenCalledTimes(1);

    const [, options] = fetchMock.mock.calls[0];

    expect(
      new Headers(options.headers).has("authorization")
    ).toBe(false);
  });
});
