import {
  afterEach,
  beforeEach,
  describe,
  expect,
  it,
  vi,
} from "vitest";

import { api, ApiError } from "@/lib/api";

const DATASET_ID =
  "12345678-1234-4234-8234-123456789012";

const API_BASE = "/api/backend";

const DATASETS_PATH =
  `${API_BASE}/api/v1/datasets`;

const fetchMock = vi.fn<typeof fetch>();

function jsonResponse(
  body: unknown,
  status = 200
): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: {
      "Content-Type": "application/json",
    },
  });
}

beforeEach(() => {
  fetchMock.mockReset();
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe("Backend health", () => {
  it("retrieves backend health", async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse({ status: "healthy" })
    );

    expect(await api.health()).toEqual({
      status: "healthy",
    });

    expect(fetchMock).toHaveBeenCalledWith(
      `${API_BASE}/health`,
      expect.objectContaining({
        cache: "no-store",
      })
    );
  });

  it("does not retry successful requests", async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse({ status: "healthy" })
    );

    await api.health();

    expect(fetchMock).toHaveBeenCalledTimes(1);
  });
});

describe("Dataset API", () => {
  it("uploads a CSV using multipart form data", async () => {
    const file = new File(
      ["product,revenue\nLaptop,100"],
      "sales.csv",
      { type: "text/csv" }
    );

    fetchMock.mockResolvedValueOnce(
      jsonResponse(
        {
          dataset_id: DATASET_ID,
          filename: "sales.csv",
        },
        201
      )
    );

    const result = await api.uploadDataset(file);

    expect(result.dataset_id).toBe(DATASET_ID);

    const [url, options] = fetchMock.mock.calls[0];

    expect(url).toBe(`${DATASETS_PATH}/upload`);
    expect(options?.method).toBe("POST");
    expect(options?.body).toBeInstanceOf(FormData);

    const formData = options?.body as FormData;

    expect(formData.get("file")).toEqual(file);

    expect(
      new Headers(options?.headers).has("Content-Type")
    ).toBe(false);
  });

  it("retrieves dataset metadata", async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse({
        dataset_id: DATASET_ID,
        summary: {
          row_count: 20,
          column_count: 10,
        },
      })
    );

    const result = await api.getDataset(DATASET_ID);

    expect(result.summary.row_count).toBe(20);

    expect(fetchMock).toHaveBeenCalledWith(
      `${DATASETS_PATH}/${DATASET_ID}`,
      expect.any(Object)
    );
  });

  it("retrieves a paginated dataset preview", async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse({
        dataset_id: DATASET_ID,
        total_rows: 20,
        returned_rows: 10,
        has_more: false,
        records: [],
      })
    );

    const result = await api.getPreview(
      DATASET_ID,
      10,
      10
    );

    expect(result.total_rows).toBe(20);

    const [url] = fetchMock.mock.calls[0];

    const parsedUrl = new URL(
      String(url),
      "http://localhost"
    );

    expect(parsedUrl.pathname).toBe(
      `${DATASETS_PATH}/${DATASET_ID}/preview`
    );

    expect(parsedUrl.searchParams.get("limit")).toBe("10");
    expect(parsedUrl.searchParams.get("offset")).toBe("10");
  });

  it("uses default preview pagination", async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse({ records: [] })
    );

    await api.getPreview(DATASET_ID);

    const [url] = fetchMock.mock.calls[0];

    const parsedUrl = new URL(
      String(url),
      "http://localhost"
    );

    expect(parsedUrl.searchParams.get("limit")).toBe("10");
    expect(parsedUrl.searchParams.get("offset")).toBe("0");
  });

  it("encodes dataset identifiers", async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse({}));

    await api.getDataset("dataset/with space");

    expect(fetchMock).toHaveBeenCalledWith(
      `${DATASETS_PATH}/dataset%2Fwith%20space`,
      expect.any(Object)
    );
  });
});

describe("Business analytics API", () => {
  it("retrieves business metrics", async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse({
        dataset_id: DATASET_ID,
        metrics: {
          total_revenue: 33820,
          total_profit: 9000,
          total_orders: 20,
          total_units_sold: 77,
          average_order_value: 1691,
          profit_margin: 26.61,
        },
      })
    );

    const result = await api.getMetrics(DATASET_ID);

    expect(result.metrics.total_revenue).toBe(33820);
    expect(result.metrics.total_profit).toBe(9000);

    expect(fetchMock).toHaveBeenCalledWith(
      `${DATASETS_PATH}/${DATASET_ID}/metrics`,
      expect.any(Object)
    );
  });

  it("retrieves regional revenue", async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse({
        dataset_id: DATASET_ID,
        revenue_by_region: [
          {
            region: "Lagos",
            total_revenue: 14110,
          },
        ],
      })
    );

    const result = await api.getRevenueByRegion(DATASET_ID);

    expect(result.revenue_by_region[0].region).toBe("Lagos");

    expect(fetchMock).toHaveBeenCalledWith(
      `${DATASETS_PATH}/${DATASET_ID}/revenue-by-region`,
      expect.any(Object)
    );
  });

  it("retrieves product revenue", async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse({
        dataset_id: DATASET_ID,
        revenue_by_product: [
          {
            product: "Laptop",
            total_revenue: 14400,
          },
        ],
      })
    );

    const result = await api.getRevenueByProduct(DATASET_ID);

    expect(result.revenue_by_product[0].product).toBe("Laptop");

    expect(fetchMock).toHaveBeenCalledWith(
      `${DATASETS_PATH}/${DATASET_ID}/revenue-by-product`,
      expect.any(Object)
    );
  });
});

describe("AI analysis API", () => {
  it("submits a natural language question", async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse({
        dataset_id: DATASET_ID,
        question: "What is the total revenue?",
        status: "success",
        sql: "SELECT SUM(revenue) FROM sales",
        execution: {
          columns: ["total_revenue"],
          rows: [[33820]],
          row_count: 1,
          truncated: false,
          execution_time_ms: 3.32,
        },
      })
    );

    const result = await api.analyze(DATASET_ID, {
      question: "What is the total revenue?",
      include_examples: false,
    });

    expect(result.status).toBe("success");

    if (result.status === "success") {
      expect(result.execution.rows).toEqual([[33820]]);
    }

    const [url, options] = fetchMock.mock.calls[0];

    expect(url).toBe(`${DATASETS_PATH}/${DATASET_ID}/query`);
    expect(options?.method).toBe("POST");

    expect(
      new Headers(options?.headers).get("Content-Type")
    ).toBe("application/json");

    expect(JSON.parse(String(options?.body))).toEqual({
      question: "What is the total revenue?",
      include_examples: false,
    });
  });

  it("supports few-shot prompting", async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse({ status: "success" })
    );

    await api.analyze(DATASET_ID, {
      question: "What is the total profit?",
      include_examples: true,
    });

    const [, options] = fetchMock.mock.calls[0];

    expect(
      JSON.parse(String(options?.body)).include_examples
    ).toBe(true);
  });

  it("preserves unsupported analysis responses", async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse({
        status: "unsupported",
        message: "This question is not supported.",
        sql: null,
        execution: null,
        explanation: null,
      })
    );

    const result = await api.analyze(DATASET_ID, {
      question: "Write a poem.",
    });

    expect(result.status).toBe("unsupported");
    expect(result.execution).toBeNull();
  });

  it("preserves clarification responses", async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse({
        status: "clarification_required",
        message: "Please specify a metric.",
        sql: null,
        execution: null,
        explanation: null,
      })
    );

    const result = await api.analyze(DATASET_ID, {
      question: "Which is the best?",
    });

    expect(result.status).toBe("clarification_required");
  });
});

describe("API error handling", () => {
  it("handles missing datasets", async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse(
        { detail: "Dataset not found." },
        404
      )
    );

    await expect(
      api.getDataset(DATASET_ID)
    ).rejects.toMatchObject({
      name: "ApiError",
      status: 404,
      message: "Dataset not found.",
    });
  });

  it("preserves structured backend errors", async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse(
        {
          detail: {
            code: "validation_rejected",
            message: "The query was rejected.",
          },
        },
        422
      )
    );

    await expect(
      api.analyze(DATASET_ID, {
        question: "Example question",
      })
    ).rejects.toMatchObject({
      status: 422,
      code: "validation_rejected",
      message: "The query was rejected.",
    });
  });

  it("handles request validation errors", async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse(
        {
          detail: [
            {
              loc: ["body", "question"],
              msg: "Invalid question",
            },
          ],
        },
        422
      )
    );

    await expect(
      api.analyze(DATASET_ID, { question: "" })
    ).rejects.toMatchObject({
      status: 422,
      code: "validation_error",
    });
  });

  it("handles provider rate limits", async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse(
        {
          detail: {
            code: "provider_rate_limit",
            message: "AI rate limit reached.",
          },
        },
        429
      )
    );

    await expect(
      api.analyze(DATASET_ID, {
        question: "Total revenue?",
      })
    ).rejects.toMatchObject({
      status: 429,
      code: "provider_rate_limit",
    });

    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it("handles provider timeouts", async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse(
        {
          detail: {
            code: "provider_timeout",
            message: "AI provider timed out.",
          },
        },
        504
      )
    );

    await expect(
      api.analyze(DATASET_ID, {
        question: "Total revenue?",
      })
    ).rejects.toMatchObject({
      status: 504,
      code: "provider_timeout",
    });
  });

  it("handles non-JSON server errors", async () => {
    fetchMock.mockResolvedValueOnce(
      new Response("<html>Server error</html>", {
        status: 500,
      })
    );

    await expect(api.health()).rejects.toMatchObject({
      status: 500,
      message: "Request failed (500).",
    });
  });

  it("handles invalid successful responses", async () => {
    fetchMock.mockResolvedValueOnce(
      new Response("invalid JSON", { status: 200 })
    );

    await expect(api.health()).rejects.toMatchObject({
      status: 502,
      code: "invalid_response",
    });
  });

  it("handles network failures", async () => {
    fetchMock.mockRejectedValueOnce(
      new TypeError("Network failure")
    );

    await expect(api.health()).rejects.toMatchObject({
      status: 0,
      code: "network_error",
    });
  });

  it("returns the custom API error type", async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse({ detail: "Unavailable" }, 503)
    );

    await expect(api.health()).rejects.toBeInstanceOf(ApiError);
  });

  it("aborts a timed-out health request", async () => {
    vi.useFakeTimers();

    fetchMock.mockImplementationOnce(
      (_input, options) =>
        new Promise<Response>((_resolve, reject) => {
          options?.signal?.addEventListener(
            "abort",
            () => {
              reject(
                new DOMException(
                  "Request aborted",
                  "AbortError"
                )
              );
            },
            { once: true }
          );
        })
    );

    const request = api.health();

    const assertion = expect(request).rejects.toMatchObject({
      status: 408,
      code: "request_timeout",
    });

    await vi.advanceTimersByTimeAsync(5000);

    await assertion;
  });

  it("recovers after a failed request", async () => {
    fetchMock
      .mockRejectedValueOnce(
        new TypeError("Network failure")
      )
      .mockResolvedValueOnce(
        jsonResponse({ status: "healthy" })
      );

    await expect(api.health()).rejects.toBeInstanceOf(ApiError);

    await expect(api.health()).resolves.toEqual({
      status: "healthy",
    });
  });
});
