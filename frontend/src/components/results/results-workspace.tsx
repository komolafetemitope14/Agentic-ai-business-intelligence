"use client";

import Link from "next/link";

import {
  ArrowRight,
  Database,
  Loader2,
  Table2,
} from "lucide-react";

import {
  useDataset,
} from "@/context/dataset-context";

import {
  useAnalysis,
} from "@/context/analysis-context";

import {
  AnalysisResult,
} from "@/components/results/analysis-result";

export function ResultsWorkspace() {
  const {
    activeDataset,
    isRestoring,
  } = useDataset();

  const {
    latestResult,
    isAnalyzing,
  } = useAnalysis();

  if (isRestoring) {
    return (
      <div
        role="status"
        className="flex items-center gap-3 rounded-xl border border-slate-200 bg-white p-6 text-sm text-slate-500"
      >
        <Loader2 className="size-5 animate-spin text-blue-600" />

        Restoring analytical workspace...
      </div>
    );
  }

  if (!activeDataset || !latestResult) {
    return (
      <section className="rounded-xl border border-slate-200 bg-white p-10 text-center">
        <Table2 className="mx-auto mb-4 size-12 text-slate-300" />

        <h2 className="text-lg font-semibold">
          No query results available
        </h2>

        <p className="mt-2 text-sm leading-6 text-slate-500">
          {isAnalyzing
            ? "An analysis is currently being processed."
            : "Complete a successful AI analysis to view generated SQL, database results and business explanations."}
        </p>

        <Link
          href={activeDataset ? "/analyst" : "/datasets"}
          className="mt-5 inline-flex items-center gap-2 rounded-lg bg-blue-600 px-5 py-3 text-sm font-semibold text-white hover:bg-blue-700"
        >
          {activeDataset
            ? "Open AI Analyst"
            : "Upload a dataset"}

          <ArrowRight className="size-4" />
        </Link>
      </section>
    );
  }

  return (
    <div className="space-y-5">
      <section className="rounded-xl border border-slate-200 bg-white p-5">
        <div className="flex items-center gap-3">
          <Database className="size-6 text-blue-600" />

          <div>
            <p className="text-xs text-slate-500">
              Active dataset
            </p>

            <p className="break-all font-semibold">
              {activeDataset.filename}
            </p>
          </div>
        </div>

        <div className="mt-5 rounded-lg bg-slate-50 p-4">
          <p className="text-xs font-medium text-slate-500">
            Latest successful business question
          </p>

          <p className="mt-2 whitespace-pre-wrap break-words text-sm font-semibold">
            {latestResult.question}
          </p>
        </div>

        {isAnalyzing && (
          <p
            role="status"
            className="mt-4 flex items-center gap-2 text-sm text-blue-700"
          >
            <Loader2 className="size-4 animate-spin" />

            A new analysis is in progress.
            Showing the previous successful result.
          </p>
        )}

        <Link
          href="/analyst"
          className="mt-4 inline-flex items-center gap-2 text-sm font-medium text-blue-600"
        >
          Return to AI Analyst

          <ArrowRight className="size-4" />
        </Link>
      </section>

      <AnalysisResult
        key={JSON.stringify([
          latestResult.question,
          latestResult.sql,
          latestResult.total_latency_ms,
        ])}
        result={latestResult}
      />
    </div>
  );
}
