import type {
  HealthResponse,
  DatasetUploadResponse,
  DatasetDetailsResponse,
  DatasetPreviewResponse,
  MetricsResponse,
  RegionalRevenueResponse,
  ProductRevenueResponse,
  AnalysisRequest,
  AnalysisResponse,
} from "@/types/api";

import type {
  AgentAnalysisRequest,
  AgentAnalysisResponse,
} from "@/types/agent";

const API_BASE = "/api/backend";
const DATASETS_PATH = "/api/v1/datasets";

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;

  constructor(
    message: string,
    status: number,
    code = "api_error"
  ) {
    super(message);

    this.name = "ApiError";
    this.status = status;
    this.code = code;
  }
}

async function request<T>(
  path: string,
  options: RequestInit = {},
  timeoutMs = 30000
): Promise<T> {
  const controller = new AbortController();

  const timeout = setTimeout(
    () => controller.abort(),
    timeoutMs
  );

  try {
    const response = await fetch(
      `${API_BASE}${path}`,
      {
        ...options,
        signal: controller.signal,
        cache: "no-store",
      }
    );

    if (!response.ok) {
      const payload = await response
        .json()
        .catch(() => null);

      const detail = payload?.detail;

      let message =
        `Request failed (${response.status}).`;

      let code = "api_error";

      if (typeof detail === "string") {
        message = detail;
      } else if (Array.isArray(detail)) {
        message =
          "The submitted request is invalid.";

        code = "validation_error";
      } else if (
        detail &&
        typeof detail === "object"
      ) {
        if (typeof detail.message === "string") {
          message = detail.message;
        }

        if (typeof detail.code === "string") {
          code = detail.code;
        }
      }

      throw new ApiError(
        message,
        response.status,
        code
      );
    }

    try {
      return (await response.json()) as T;
    } catch (error) {
      if (controller.signal.aborted) {
        throw error;
      }

      throw new ApiError(
        "The server returned an invalid response.",
        502,
        "invalid_response"
      );
    }
  } catch (error) {
    if (controller.signal.aborted) {
      throw new ApiError(
        "The request timed out. Please try again.",
        408,
        "request_timeout"
      );
    }

    if (error instanceof ApiError) {
      throw error;
    }

    throw new ApiError(
      "Unable to connect to the backend server.",
      0,
      "network_error"
    );
  } finally {
    clearTimeout(timeout);
  }
}

function datasetPath(
  datasetId: string
): string {
  return (
    `${DATASETS_PATH}/` +
    encodeURIComponent(datasetId)
  );
}

export const api = {
  health(): Promise<HealthResponse> {
    return request<HealthResponse>(
      "/health",
      {},
      5000
    );
  },

  uploadDataset(
    file: File
  ): Promise<DatasetUploadResponse> {
    const formData = new FormData();

    formData.append("file", file);

    return request<DatasetUploadResponse>(
      `${DATASETS_PATH}/upload`,
      {
        method: "POST",
        body: formData,
      }
    );
  },

  getDataset(
    datasetId: string
  ): Promise<DatasetDetailsResponse> {
    return request<DatasetDetailsResponse>(
      datasetPath(datasetId)
    );
  },

  getPreview(
    datasetId: string,
    limit = 10,
    offset = 0
  ): Promise<DatasetPreviewResponse> {
    const params = new URLSearchParams({
      limit: String(limit),
      offset: String(offset),
    });

    return request<DatasetPreviewResponse>(
      `${datasetPath(datasetId)}/preview?${params}`
    );
  },

  getMetrics(
    datasetId: string
  ): Promise<MetricsResponse> {
    return request<MetricsResponse>(
      `${datasetPath(datasetId)}/metrics`
    );
  },

  getRevenueByRegion(
    datasetId: string
  ): Promise<RegionalRevenueResponse> {
    return request<RegionalRevenueResponse>(
      `${datasetPath(datasetId)}/revenue-by-region`
    );
  },

  getRevenueByProduct(
    datasetId: string
  ): Promise<ProductRevenueResponse> {
    return request<ProductRevenueResponse>(
      `${datasetPath(datasetId)}/revenue-by-product`
    );
  },

  analyze(
    datasetId: string,
    payload: AnalysisRequest
  ): Promise<AnalysisResponse> {
    return request<AnalysisResponse>(
      `${datasetPath(datasetId)}/query`,
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(payload),
      },
      180000
    );
  },

  analyzeWithAgent(
    datasetId: string,
    payload: AgentAnalysisRequest
  ): Promise<AgentAnalysisResponse> {
    return request<AgentAnalysisResponse>(
      `${datasetPath(datasetId)}/agent`,
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(payload),
      },
      240000
    );
  },
};
