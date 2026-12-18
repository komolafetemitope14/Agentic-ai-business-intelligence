"use client";

import { useState } from "react";

import {
  AlertTriangle,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Code2,
  Copy,
  Database,
  Info,
  Sparkles,
} from "lucide-react";

import { KnowledgeSources } from "@/components/results/knowledge-sources";

import type {
  JsonValue,
  SuccessfulAnalysisResponse,
} from "@/types/api";

interface AnalysisResultProps {
  result: SuccessfulAnalysisResponse;
}

const PAGE_SIZE = 10;

function formatDuration(milliseconds: number) {
  if (milliseconds >= 1000) {
    return `${(milliseconds / 1000).toFixed(2)} s`;
  }

  return `${milliseconds.toFixed(2)} ms`;
}

function formatCell(value: JsonValue): string {
  if (value === null) {
    return "NULL";
  }

  if (typeof value === "object") {
    return JSON.stringify(value);
  }

  return String(value);
}

export function AnalysisResult({
  result,
}: AnalysisResultProps) {
  const [page, setPage] = useState(0);

  const [copyStatus, setCopyStatus] =
    useState<"idle" | "copied" | "failed">(
      "idle"
    );

  const execution = result.execution;
  const explanation = result.explanation;
  const metadata = result.generation_metadata;

  const totalPages = Math.max(
    1,
    Math.ceil(execution.rows.length / PAGE_SIZE)
  );

  const currentPage = Math.min(
    page,
    totalPages - 1
  );

  const start = currentPage * PAGE_SIZE;

  const visibleRows = execution.rows.slice(
    start,
    start + PAGE_SIZE
  );

  async function copySQL() {
    try {
      await navigator.clipboard.writeText(
        result.sql
      );

      setCopyStatus("copied");
    } catch {
      setCopyStatus("failed");
    }
  }

  const statistics = [
    {
      label: "AI provider",
      value: metadata.provider,
    },
    {
      label: "Model",
      value: metadata.model,
    },
    {
      label: "SQL generation",
      value: formatDuration(
        metadata.generation_latency_ms
      ),
    },
    {
      label: "Query execution",
      value: formatDuration(
        execution.execution_time_ms
      ),
    },
    {
      label: "Explanation generation",
      value: formatDuration(
        explanation.latency_ms
      ),
    },
    {
      label: "Total response time",
      value: formatDuration(
        result.total_latency_ms
      ),
    },
    {
      label: "SQL generation tokens",
      value:
        metadata.total_tokens ?? "Unavailable",
    },
    {
      label: "Explanation tokens",
      value:
        explanation.total_tokens ?? "Unavailable",
    },
    {
      label: "Prompt strategy",
      value: metadata.prompt_strategy,
    },
    {
      label: "Prompt version",
      value: metadata.prompt_version,
    },
    {
      label: "Knowledge retrieval",
      value:
        result.knowledge?.status.replaceAll(
          "_",
          " "
        ) ?? "Unavailable",
    },
    {
      label: "Knowledge preparation",
      value:
        result.knowledge &&
        result.knowledge.status !== "disabled"
          ? formatDuration(
              result.knowledge.latency_ms
            )
          : "Not applicable",
    },
  ];

  return (
    <div className="space-y-5">
      <section className="rounded-xl border border-slate-200 bg-white p-5">
        <div className="flex items-center gap-2">
          <Sparkles className="size-5 text-blue-600" />

          <h3 className="font-semibold">
            Business explanation
          </h3>
        </div>

        <p className="mt-4 whitespace-pre-wrap text-sm leading-7 text-slate-700">
          {explanation.explanation.summary}
        </p>

        {explanation.status === "fallback" && (
          <div
            role="status"
            className="mt-4 flex items-start gap-2 rounded-lg bg-amber-50 p-3 text-sm text-amber-800"
          >
            <AlertTriangle className="size-5 shrink-0" />

            A reliable AI explanation was
            unavailable. Database results are
            still available below.
          </div>
        )}

        {explanation.status === "empty_results" && (
          <p className="mt-3 text-sm text-slate-500">
            The query returned no records.
          </p>
        )}

        {explanation.explanation.insights.length >
          0 && (
          <div className="mt-5">
            <h4 className="text-sm font-semibold">
              Key insights
            </h4>

            <ul className="mt-2 list-disc space-y-2 pl-5 text-sm leading-6 text-slate-700">
              {explanation.explanation.insights.map(
                (insight, index) => (
                  <li key={index}>
                    {insight}
                  </li>
                )
              )}
            </ul>
          </div>
        )}

        {explanation.explanation.limitations.length >
          0 && (
          <div className="mt-5 rounded-lg bg-slate-50 p-4">
            <h4 className="flex items-center gap-2 text-sm font-semibold">
              <Info className="size-4" />
              Limitations
            </h4>

            <ul className="mt-2 list-disc space-y-2 pl-5 text-sm text-slate-600">
              {explanation.explanation.limitations.map(
                (limitation, index) => (
                  <li key={index}>
                    {limitation}
                  </li>
                )
              )}
            </ul>
          </div>
        )}

        {explanation.partial_results && (
          <p className="mt-4 text-sm text-amber-700">
            The explanation is based on a subset
            of the returned query results.
          </p>
        )}

        <p className="mt-4 text-xs text-slate-500">
          AI-generated interpretations may contain
          errors. Verify important conclusions against
          the database results and relevant sources.
        </p>
      </section>

      <KnowledgeSources
        knowledge={result.knowledge}
      />

      <section className="rounded-xl border border-slate-200 bg-white p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h3 className="flex items-center gap-2 font-semibold">
            <Code2 className="size-5 text-blue-600" />
            Generated SQL
          </h3>

          <button
            type="button"
            onClick={() => void copySQL()}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-300 px-3 py-2 text-xs font-medium hover:bg-slate-50"
          >
            <Copy className="size-4" />

            {copyStatus === "copied"
              ? "Copied"
              : copyStatus === "failed"
                ? "Copy failed"
                : "Copy SQL"}
          </button>
        </div>

        <div className="mt-3 flex items-center gap-2 text-xs font-medium text-emerald-700">
          <CheckCircle2 className="size-4" />

          Query passed backend validation
          and execution.
        </div>

        <pre className="mt-4 overflow-x-auto rounded-lg bg-slate-950 p-4 text-sm leading-6 text-slate-100">
          <code>{result.sql}</code>
        </pre>
      </section>

      <section className="rounded-xl border border-slate-200 bg-white p-5">
        <h3 className="flex items-center gap-2 font-semibold">
          <Database className="size-5 text-blue-600" />
          Database results
        </h3>

        <p className="mt-2 text-sm text-slate-500">
          {execution.row_count} returned rows
          {" · "}
          {execution.columns.length} columns
        </p>

        {execution.truncated && (
          <div
            role="status"
            className="mt-4 rounded-lg bg-amber-50 p-3 text-sm text-amber-800"
          >
            The backend result limit was reached.
            Additional matching records may exist.
          </div>
        )}

        {execution.rows.length === 0 ? (
          <p className="mt-5 rounded-lg bg-slate-50 p-5 text-sm text-slate-500">
            No records matched this query.
          </p>
        ) : (
          <>
            <div className="mt-4 overflow-x-auto rounded-lg border border-slate-200">
              <table className="w-full text-left text-sm">
                <thead className="bg-slate-50">
                  <tr>
                    {execution.columns.map(
                      (column, index) => (
                        <th
                          key={index}
                          scope="col"
                          className="whitespace-nowrap px-4 py-3 font-semibold text-slate-700"
                        >
                          {column}
                        </th>
                      )
                    )}
                  </tr>
                </thead>

                <tbody className="divide-y divide-slate-200">
                  {visibleRows.map(
                    (row, rowIndex) => (
                      <tr
                        key={start + rowIndex}
                        className="hover:bg-slate-50"
                      >
                        {row.map(
                          (value, columnIndex) => (
                            <td
                              key={columnIndex}
                              className="max-w-sm break-words px-4 py-3 text-slate-700"
                            >
                              {formatCell(value)}
                            </td>
                          )
                        )}
                      </tr>
                    )
                  )}
                </tbody>
              </table>
            </div>

            <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
              <p className="text-xs text-slate-500">
                Showing {start + 1}–
                {start + visibleRows.length} of{" "}
                {execution.rows.length} returned rows
              </p>

              <div className="flex items-center gap-3">
                <button
                  type="button"
                  aria-label="Previous results page"
                  disabled={currentPage === 0}
                  onClick={() =>
                    setPage(currentPage - 1)
                  }
                  className="rounded-lg border border-slate-300 p-2 disabled:opacity-40"
                >
                  <ChevronLeft className="size-4" />
                </button>

                <span className="text-xs">
                  {currentPage + 1} / {totalPages}
                </span>

                <button
                  type="button"
                  aria-label="Next results page"
                  disabled={
                    currentPage >= totalPages - 1
                  }
                  onClick={() =>
                    setPage(currentPage + 1)
                  }
                  className="rounded-lg border border-slate-300 p-2 disabled:opacity-40"
                >
                  <ChevronRight className="size-4" />
                </button>
              </div>
            </div>
          </>
        )}
      </section>

      <section className="rounded-xl border border-slate-200 bg-white p-5">
        <h3 className="font-semibold">
          Execution statistics
        </h3>

        <dl className="mt-4 grid gap-3 sm:grid-cols-2">
          {statistics.map((statistic) => (
            <div
              key={statistic.label}
              className="min-w-0 rounded-lg bg-slate-50 p-3"
            >
              <dt className="text-xs text-slate-500">
                {statistic.label}
              </dt>

              <dd className="mt-1 break-all text-sm font-semibold text-slate-800">
                {statistic.value}
              </dd>
            </div>
          ))}
        </dl>
      </section>
    </div>
  );
}
