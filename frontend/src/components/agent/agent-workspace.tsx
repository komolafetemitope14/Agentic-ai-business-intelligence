"use client";

import {
  useRef,
  useState,
  type FormEvent,
} from "react";

import Link from "next/link";

import {
  Bot,
  Workflow,
  FileText,
  Clock3,
  Loader2,
  CheckCircle2,
} from "lucide-react";

import { api } from "@/lib/api";

import { useDataset } from "@/context/dataset-context";

import type {
  AgentAnalysisResponse,
  AgentExecutionMode,
} from "@/types/agent";


const EXAMPLE_OBJECTIVES = [
  "Prepare a management report covering overall business performance, regional revenue and product revenue.",

  "Inspect the dataset and identify the leading regions and products by revenue.",

  "Analyze revenue, profitability and average order value, then recommend areas for further investigation.",
];


function formatToolName(name: string): string {
  return name
    .replaceAll("_", " ")
    .replace(/^./, (value) => value.toUpperCase());
}


function formatDuration(milliseconds: number) {
  if (milliseconds >= 1000) {
    return `${(milliseconds / 1000).toFixed(2)} s`;
  }

  return `${milliseconds.toFixed(2)} ms`;
}


const panelClass =
  "rounded-xl border border-slate-200 bg-white p-5 shadow-sm";

const labelClass =
  "text-sm font-medium text-slate-700";


function StatusBadge({
  status,
}: {
  status: string;
}) {
  const successful = [
    "success",
    "complete",
    "ready",
  ].includes(status);

  return (
    <span
      className={
        "rounded-full px-3 py-1 text-xs font-semibold " +
        (
          successful
            ? "bg-emerald-100 text-emerald-800"
            : "bg-amber-100 text-amber-800"
        )
      }
    >
      {status.replaceAll("_", " ")}
    </span>
  );
}


function AgentResult({
  result,
}: {
  result: AgentAnalysisResponse;
}) {
  const { planning, workflow, report } = result;

  return (
    <div className="space-y-6">
      <section className={panelClass}>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-lg font-semibold">
            Workflow outcome
          </h2>

          <StatusBadge status={result.status} />
        </div>

        <p className="mt-3 text-sm text-slate-600">
          {result.message}
        </p>

        <dl className="mt-5 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <div>
            <dt className="text-sm text-slate-500">
              Execution mode
            </dt>

            <dd className="mt-1 font-semibold">
              {result.execution_mode === "mcp"
                ? "MCP"
                : "LangGraph"}
            </dd>
          </div>

          <div>
            <dt className="text-sm text-slate-500">
              Successful tools
            </dt>

            <dd className="mt-1 font-semibold">
              {workflow?.successful_steps ?? 0}
              {" / "}
              {workflow?.planned_steps ?? 0}
            </dd>
          </div>

          <div>
            <dt className="text-sm text-slate-500">
              Planning time
            </dt>

            <dd className="mt-1 font-semibold">
              {formatDuration(
                planning.metadata.latency_ms
              )}
            </dd>
          </div>

          <div>
            <dt className="text-sm text-slate-500">
              Total response time
            </dt>

            <dd className="mt-1 font-semibold">
              {formatDuration(result.total_latency_ms)}
            </dd>
          </div>
        </dl>
      </section>

      {report && (
        <section className={panelClass}>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2">
              <FileText className="size-5 text-blue-600" />

              <h2 className="text-lg font-semibold">
                {report.title}
              </h2>
            </div>

            <StatusBadge status={report.status} />
          </div>

          <h3 className="mt-6 font-semibold">
            Executive summary
          </h3>

          <p className="mt-2 leading-relaxed text-slate-700">
            {report.executive_summary}
          </p>

          <h3 className="mt-6 font-semibold">
            Key findings
          </h3>

          <div className="mt-3 space-y-3">
            {report.findings.map((finding, index) => (
              <article
                key={`${finding.source_step}-${index}`}
                className="rounded-lg border border-slate-200 p-4"
              >
                <h4 className="font-medium text-slate-900">
                  {finding.headline}
                </h4>

                <p className="mt-2 text-sm leading-relaxed text-slate-700">
                  {finding.detail}
                </p>

                <p className="mt-3 text-xs font-medium text-blue-700">
                  Evidence: step {finding.source_step}
                  {" · "}
                  {formatToolName(finding.tool_name)}
                </p>
              </article>
            ))}
          </div>

          <h3 className="mt-6 font-semibold">
            Recommendations
          </h3>

          <ul className="mt-3 space-y-3">
            {report.recommendations.map(
              (item, index) => (
                <li
                  key={index}
                  className="flex items-start gap-2 text-sm text-slate-700"
                >
                  <CheckCircle2 className="mt-0.5 size-4 shrink-0 text-emerald-600" />

                  <div>
                    {item.recommendation}

                    <p className="mt-1 text-xs text-slate-500">
                      Based on step {item.source_step}
                    </p>
                  </div>
                </li>
              )
            )}
          </ul>

          {report.limitations.length > 0 && (
            <div className="mt-6 rounded-lg border border-amber-200 bg-amber-50 p-4">
              <h3 className="font-semibold text-amber-900">
                Limitations
              </h3>

              <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-amber-900">
                {report.limitations.map(
                  (limitation, index) => (
                    <li key={index}>
                      {limitation}
                    </li>
                  )
                )}
              </ul>
            </div>
          )}
        </section>
      )}

      <section className={panelClass}>
        <div className="flex items-center gap-2">
          <Workflow className="size-5 text-blue-600" />

          <h2 className="text-lg font-semibold">
            Agent execution plan
          </h2>
        </div>

        <p className="mt-3 text-sm text-slate-600">
          {planning.message}
        </p>

        {planning.plan && (
          <ol className="mt-5 space-y-3">
            {planning.plan.steps.map((step, index) => {
              const execution =
                workflow?.results[index];

              return (
                <li
                  key={index}
                  className="rounded-lg border border-slate-200 p-4"
                >
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <h3 className="font-medium">
                      {index + 1}.{" "}
                      {formatToolName(step.tool_name)}
                    </h3>

                    <StatusBadge
                      status={
                        execution?.status ??
                        "not_executed"
                      }
                    />
                  </div>

                  {Object.keys(step.arguments).length > 0 && (
                    <details className="mt-3 text-sm">
                      <summary className="cursor-pointer text-slate-600">
                        Tool arguments
                      </summary>

                      <pre className="mt-2 max-h-72 overflow-auto rounded-lg bg-slate-50 p-3 text-xs">
                        {JSON.stringify(
                          step.arguments,
                          null,
                          2
                        )}
                      </pre>
                    </details>
                  )}

                  {execution && (
                    <div className="mt-3">
                      <p className="text-sm text-slate-600">
                        {execution.message}
                      </p>

                      <p className="mt-2 text-xs text-slate-500">
                        Execution time:{" "}
                        {formatDuration(
                          execution.latency_ms
                        )}
                      </p>

                      {execution.data && (
                        <details className="mt-3 text-sm">
                          <summary className="cursor-pointer font-medium text-blue-700">
                            View tool evidence
                          </summary>

                          <pre className="mt-2 max-h-96 overflow-auto rounded-lg bg-slate-50 p-3 text-xs">
                            {JSON.stringify(
                              execution.data,
                              null,
                              2
                            )}
                          </pre>
                        </details>
                      )}
                    </div>
                  )}
                </li>
              );
            })}
          </ol>
        )}
      </section>

      <section className={panelClass}>
        <div className="flex items-center gap-2">
          <Clock3 className="size-5 text-blue-600" />

          <h2 className="text-lg font-semibold">
            Execution statistics
          </h2>
        </div>

        <dl className="mt-4 grid gap-4 text-sm sm:grid-cols-2">
          <div>
            <dt className="text-slate-500">
              AI provider
            </dt>

            <dd className="mt-1 font-medium">
              {planning.metadata.provider}
            </dd>
          </div>

          <div>
            <dt className="text-slate-500">
              Planning model
            </dt>

            <dd className="mt-1 break-words font-medium">
              {planning.metadata.model}
            </dd>
          </div>

          <div>
            <dt className="text-slate-500">
              Planning tokens
            </dt>

            <dd className="mt-1 font-medium">
              {planning.metadata.total_tokens ?? "Unavailable"}
            </dd>
          </div>

          <div>
            <dt className="text-slate-500">
              Workflow execution time
            </dt>

            <dd className="mt-1 font-medium">
              {workflow
                ? formatDuration(workflow.latency_ms)
                : "Not executed"}
            </dd>
          </div>

          <div>
            <dt className="text-slate-500">
              Prompt version
            </dt>

            <dd className="mt-1 font-medium">
              {planning.metadata.prompt_version}
            </dd>
          </div>
        </dl>
      </section>
    </div>
  );
}


function AgentSession({
  datasetId,
  filename,
}: {
  datasetId: string;
  filename: string;
}) {
  const [objective, setObjective] = useState("");

  const [mode, setMode] =
    useState<AgentExecutionMode>("local");

  const [consent, setConsent] = useState(false);

  const [allowAnalysis, setAllowAnalysis] =
    useState(false);

  const [useKnowledge, setUseKnowledge] =
    useState(false);

  const [loading, setLoading] = useState(false);

  const [error, setError] =
    useState<string | null>(null);

  const [result, setResult] =
    useState<AgentAnalysisResponse | null>(null);

  const busy = useRef(false);


  async function handleSubmit(
    event: FormEvent<HTMLFormElement>
  ) {
    event.preventDefault();

    const normalized = objective.trim();

    if (
      busy.current ||
      !consent ||
      !normalized ||
      normalized.length > 2000
    ) {
      return;
    }

    busy.current = true;

    setLoading(true);
    setError(null);
    setResult(null);

    try {
      const response = await api.analyzeWithAgent(
        datasetId,
        {
          objective: normalized,
          allow_external_ai: consent,
          allow_ai_analysis: allowAnalysis,
          use_knowledge: useKnowledge,
          execution_mode: mode,
        }
      );

      if (response.dataset_id !== datasetId) {
        throw new Error(
          "The response belongs to a different dataset."
        );
      }

      setResult(response);
    } catch (error) {
      setError(
        error instanceof Error
          ? error.message
          : "Unable to execute the agent workflow."
      );
    } finally {
      busy.current = false;

      setLoading(false);
    }
  }


  return (
    <div className="space-y-6">
      <div className={panelClass}>
        <p className="text-sm text-slate-500">
          Active dataset
        </p>

        <p className="mt-1 font-semibold">
          {filename}
        </p>
      </div>

      <form
        className={panelClass}
        onSubmit={handleSubmit}
      >
        <div className="flex items-center gap-3">
          <div className="rounded-lg bg-blue-50 p-3 text-blue-700">
            <Bot className="size-6" />
          </div>

          <h2 className="text-lg font-semibold">
            Define your business objective
          </h2>
        </div>

        <div className="mt-5 space-y-2">
          <p className={labelClass}>
            Example objectives
          </p>

          {EXAMPLE_OBJECTIVES.map((example) => (
            <button
              key={example}
              type="button"
              disabled={loading}
              onClick={() => setObjective(example)}
              className="block w-full rounded-lg border border-slate-200 p-3 text-left text-sm text-slate-700 transition hover:border-blue-300 hover:bg-blue-50 disabled:opacity-50"
            >
              {example}
            </button>
          ))}
        </div>

        <div className="mt-5">
          <label
            htmlFor="agent-objective"
            className={labelClass}
          >
            Business objective
          </label>

          <textarea
            id="agent-objective"
            value={objective}
            onChange={(event) =>
              setObjective(event.target.value)
            }
            disabled={loading}
            maxLength={2000}
            rows={5}
            required
            placeholder="Describe the business analysis or report you need..."
            className="mt-2 w-full rounded-lg border border-slate-300 p-3 text-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-100"
          />

          <p className="mt-1 text-right text-xs text-slate-500">
            {objective.length} / 2000
          </p>
        </div>

        <fieldset
          disabled={loading}
          className="mt-5 space-y-3"
        >
          <legend className={labelClass}>
            Execution mode
          </legend>

          <div className="grid gap-3 sm:grid-cols-2">
            <label className="flex cursor-pointer items-start gap-3 rounded-lg border border-slate-200 p-4">
              <input
                type="radio"
                name="execution-mode"
                checked={mode === "local"}
                onChange={() => setMode("local")}
                className="mt-1 accent-blue-600"
              />

              <div>
                <p className="text-sm font-semibold">
                  LangGraph
                </p>

                <p className="mt-1 text-xs text-slate-500">
                  Execute registered tools locally.
                </p>
              </div>
            </label>

            <label className="flex cursor-pointer items-start gap-3 rounded-lg border border-slate-200 p-4">
              <input
                type="radio"
                name="execution-mode"
                checked={mode === "mcp"}
                onChange={() => setMode("mcp")}
                className="mt-1 accent-blue-600"
              />

              <div>
                <p className="text-sm font-semibold">
                  MCP
                </p>

                <p className="mt-1 text-xs text-slate-500">
                  Execute tools through Model Context Protocol.
                </p>
              </div>
            </label>
          </div>
        </fieldset>

        <fieldset
          disabled={loading}
          className="mt-6 space-y-4"
        >
          <legend className="mb-3 font-semibold">
            Agent capabilities
          </legend>

          <label className="flex items-start gap-3">
            <input
              type="checkbox"
              checked={allowAnalysis}
              onChange={(event) =>
                setAllowAnalysis(event.target.checked)
              }
              className="mt-1 size-4 accent-blue-600"
            />

            <div>
              <p className="text-sm font-medium">
                Enable advanced AI analysis
              </p>

              <p className="mt-1 text-xs text-slate-500">
                Permit additional validated Text-to-SQL
                analysis. This may increase AI token usage.
              </p>
            </div>
          </label>

          <label className="flex items-start gap-3">
            <input
              type="checkbox"
              checked={useKnowledge}
              onChange={(event) =>
                setUseKnowledge(event.target.checked)
              }
              className="mt-1 size-4 accent-blue-600"
            />

            <div>
              <p className="text-sm font-medium">
                Enable business knowledge (RAG)
              </p>

              <p className="mt-1 text-xs text-slate-500">
                Permit retrieval of synthetic business
                policies and definitions.
              </p>
            </div>
          </label>

          <label className="flex items-start gap-3 rounded-lg border border-amber-200 bg-amber-50 p-4">
            <input
              type="checkbox"
              checked={consent}
              onChange={(event) =>
                setConsent(event.target.checked)
              }
              className="mt-1 size-4 accent-blue-600"
            />

            <div>
              <p className="text-sm font-semibold text-amber-900">
                External AI processing consent
              </p>

              <p className="mt-1 text-xs leading-relaxed text-amber-900">
                I consent to external AI processing of my
                objective and dataset schema. If advanced
                AI analysis and knowledge retrieval are
                enabled, selected analytical results and
                knowledge excerpts may also be transmitted.
                Use synthetic or non-sensitive data only.
              </p>
            </div>
          </label>
        </fieldset>

        <button
          type="submit"
          disabled={
            loading ||
            !consent ||
            !objective.trim()
          }
          className="mt-6 flex w-full items-center justify-center gap-2 rounded-lg bg-blue-600 px-5 py-3 text-sm font-semibold text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {loading ? (
            <>
              <Loader2 className="size-4 animate-spin" />
              Executing agent workflow...
            </>
          ) : (
            <>
              <Workflow className="size-4" />
              Run agent workflow
            </>
          )}
        </button>

        {loading && (
          <p
            role="status"
            className="mt-3 text-center text-sm text-slate-500"
          >
            Generating the plan, executing tools and
            preparing your management report.
          </p>
        )}
      </form>

      {error && (
        <div
          role="alert"
          className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800"
        >
          {error}
        </div>
      )}

      {result && <AgentResult result={result} />}
    </div>
  );
}


export function AgentWorkspace() {
  const { activeDataset } = useDataset();

  if (!activeDataset) {
    return (
      <section className={panelClass}>
        <Bot className="size-8 text-blue-600" />

        <h2 className="mt-4 text-lg font-semibold">
          No active dataset
        </h2>

        <p className="mt-2 text-sm text-slate-600">
          Upload or select a dataset before executing
          a business intelligence workflow.
        </p>

        <Link
          href="/datasets"
          className="mt-5 inline-block rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white"
        >
          Manage datasets
        </Link>
      </section>
    );
  }

  return (
    <AgentSession
      key={activeDataset.dataset_id}
      datasetId={activeDataset.dataset_id}
      filename={activeDataset.filename}
    />
  );
}
