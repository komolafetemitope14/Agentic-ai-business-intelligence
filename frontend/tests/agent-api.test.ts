import {
  afterEach,
  beforeEach,
  describe,
  expect,
  it,
  vi,
} from "vitest";

import { api, ApiError } from "@/lib/api";

import type {
  AgentAnalysisRequest,
  AgentAnalysisResponse,
} from "@/types/agent";


const DATASET_ID =
  "12345678-1234-1234-1234-123456789012";

const OBJECTIVE =
  "Analyze overall business performance.";


const REQUEST: AgentAnalysisRequest = {
  objective: OBJECTIVE,
  allow_external_ai: true,
  allow_ai_analysis: false,
  use_knowledge: false,
  execution_mode: "local",
};


const RESPONSE: AgentAnalysisResponse = {
  dataset_id: DATASET_ID,
  objective: OBJECTIVE,
  status: "success",
  message: "All analytical steps completed.",
  execution_mode: "local",

  planning: {
    status: "ready",
    message: "Execution plan ready.",

    plan: {
      objective: OBJECTIVE,
      steps: [
        {
          tool_name: "get_business_metrics",
          arguments: {},
        },
      ],
    },

    metadata: {
      provider: "test",
      model: "test-model",
      input_tokens: 100,
      output_tokens: 50,
      total_tokens: 150,
      prompt_version: "1.0.0",
      prompt_characters: 500,
      latency_ms: 100,
    },
  },

  workflow: {
    plan: {
      objective: OBJECTIVE,
      steps: [
        {
          tool_name: "get_business_metrics",
          arguments: {},
        },
      ],
    },

    status: "success",
    message: "All analytical steps completed.",

    results: [
      {
        tool_name: "get_business_metrics",
        status: "success",
        message: "Business metrics calculated.",

        data: {
          metrics: {
            total_revenue: 33820,
            total_profit: 9000,
            total_orders: 20,
          },
        },

        error_code: null,
        latency_ms: 25,
      },
    ],

    planned_steps: 1,
    executed_steps: 1,
    successful_steps: 1,
    latency_ms: 30,
  },

  report: {
    status: "complete",
    title: "Business Intelligence Management Report",
    objective: OBJECTIVE,

    executive_summary:
      "Total revenue: 33,820; Total profit: 9,000.",

    findings: [
      {
        source_step: 1,
        tool_name: "get_business_metrics",
        headline: "Overall business performance",
        detail: "Total revenue: 33,820.",
      },
    ],

    recommendations: [
      {
        source_step: 1,
        recommendation:
          "Compare results against business targets.",
      },
    ],

    limitations: [
      "Results reflect the supplied dataset.",
    ],
  },

  total_latency_ms: 135,
};


const fetchMock = vi.fn<typeof fetch>();


beforeEach(() => {
  fetchMock.mockReset();

  vi.stubGlobal(
    "fetch",
    fetchMock
  );
});


afterEach(() => {
  vi.unstubAllGlobals();
});


describe("Agent analysis API", () => {
  it("executes a local agent workflow", async () => {
    fetchMock.mockResolvedValueOnce(
      Response.json(RESPONSE)
    );

    const result = await api.analyzeWithAgent(
      DATASET_ID,
      REQUEST
    );

    expect(fetchMock).toHaveBeenCalledWith(
      `/api/backend/api/v1/datasets/${DATASET_ID}/agent`,
      expect.objectContaining({
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(REQUEST),
        cache: "no-store",
      })
    );

    expect(result.status).toBe("success");

    expect(result.execution_mode).toBe("local");

    expect(
      result.workflow?.successful_steps
    ).toBe(1);

    expect(result.report?.status).toBe("complete");

    expect(fetchMock).toHaveBeenCalledTimes(1);
  });


  it("supports MCP execution", async () => {
    const request: AgentAnalysisRequest = {
      ...REQUEST,
      execution_mode: "mcp",
    };

    const response: AgentAnalysisResponse = {
      ...RESPONSE,
      execution_mode: "mcp",
    };

    fetchMock.mockResolvedValueOnce(
      Response.json(response)
    );

    const result = await api.analyzeWithAgent(
      DATASET_ID,
      request
    );

    expect(fetchMock).toHaveBeenCalledWith(
      `/api/backend/api/v1/datasets/${DATASET_ID}/agent`,
      expect.objectContaining({
        body: JSON.stringify(request),
      })
    );

    expect(result.execution_mode).toBe("mcp");
  });


  it("preserves agent capability preferences", async () => {
    const request: AgentAnalysisRequest = {
      ...REQUEST,
      allow_ai_analysis: true,
      use_knowledge: true,
    };

    fetchMock.mockResolvedValueOnce(
      Response.json(RESPONSE)
    );

    await api.analyzeWithAgent(
      DATASET_ID,
      request
    );

    expect(fetchMock).toHaveBeenCalledWith(
      `/api/backend/api/v1/datasets/${DATASET_ID}/agent`,
      expect.objectContaining({
        body: JSON.stringify(request),
      })
    );
  });


  it("preserves clarification responses", async () => {
    const response: AgentAnalysisResponse = {
      ...RESPONSE,

      status: "clarification_required",

      message:
        "Please specify your business objective.",

      planning: {
        ...RESPONSE.planning,
        status: "clarification_required",
        message: "More information is required.",
        plan: null,
      },

      workflow: null,
      report: null,
    };

    fetchMock.mockResolvedValueOnce(
      Response.json(response)
    );

    const result = await api.analyzeWithAgent(
      DATASET_ID,
      REQUEST
    );

    expect(result.status).toBe(
      "clarification_required"
    );

    expect(result.workflow).toBeNull();

    expect(result.report).toBeNull();
  });


  it("preserves external AI consent errors", async () => {
    fetchMock.mockResolvedValueOnce(
      Response.json(
        {
          detail: {
            code: "external_ai_disabled",
            message:
              "External AI processing consent is required.",
          },
        },
        {
          status: 403,
        }
      )
    );

    const promise = api.analyzeWithAgent(
      DATASET_ID,
      {
        ...REQUEST,
        allow_external_ai: false,
      }
    );

    await expect(promise).rejects.toBeInstanceOf(
      ApiError
    );

    await expect(promise).rejects.toMatchObject({
      status: 403,
      code: "external_ai_disabled",
    });

    expect(fetchMock).toHaveBeenCalledTimes(1);
  });


  it("preserves partial workflow reports", async () => {
    const response: AgentAnalysisResponse = {
      ...RESPONSE,

      status: "partial",

      message: "Some analytical steps failed.",

      workflow: RESPONSE.workflow
        ? {
            ...RESPONSE.workflow,
            status: "partial",
            planned_steps: 2,
            executed_steps: 2,
          }
        : null,

      report: RESPONSE.report
        ? {
            ...RESPONSE.report,
            status: "partial",
          }
        : null,
    };

    fetchMock.mockResolvedValueOnce(
      Response.json(response)
    );

    const result = await api.analyzeWithAgent(
      DATASET_ID,
      REQUEST
    );

    expect(result.status).toBe("partial");

    expect(result.report?.status).toBe("partial");

    expect(
      result.report?.findings[0].source_step
    ).toBe(1);
  });


  it("encodes dataset identifiers", async () => {
    fetchMock.mockResolvedValueOnce(
      Response.json(RESPONSE)
    );

    await api.analyzeWithAgent(
      "dataset/example",
      REQUEST
    );

    expect(fetchMock).toHaveBeenCalledWith(
      "/api/backend/api/v1/datasets/dataset%2Fexample/agent",
      expect.anything()
    );
  });
});
