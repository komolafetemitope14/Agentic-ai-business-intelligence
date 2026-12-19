"use client";

import { useState } from "react";
import Link from "next/link";

import {
  ArrowRight,
  BookOpen,
  Database,
  Loader2,
  Send,
  Sparkles,
  Trash2,
  AlertTriangle,
} from "lucide-react";

import { useDataset } from "@/context/dataset-context";
import { useAnalysis } from "@/context/analysis-context";

import { AnalysisResult } from "@/components/results/analysis-result";
import { KnowledgeSources } from "@/components/results/knowledge-sources";

const EXAMPLE_QUESTIONS = [
  {
    question: "What is the total revenue?",
    useKnowledge: false,
  },
  {
    question: "Which product generates the most revenue?",
    useKnowledge: false,
  },
  {
    question: "What is the overall profit margin?",
    useKnowledge: false,
  },
  {
    question: "Show total revenue by region.",
    useKnowledge: false,
  },
  {
    question:
      "Which regions are underperforming according to our business performance policy?",
    useKnowledge: true,
  },
  {
    question:
      "Is our overall profit margin healthy according to our business policy?",
    useKnowledge: true,
  },
];

export function AnalystWorkspace() {
  const { activeDataset, isRestoring } =
    useDataset();

  const {
    entries,
    isAnalyzing,
    submitQuestion,
    clearHistory,
  } = useAnalysis();

  const [question, setQuestion] = useState("");
  const [includeExamples, setIncludeExamples] =
    useState(false);

  const [useKnowledge, setUseKnowledge] =
    useState(false);

  const [consent, setConsent] =
    useState(false);

  const canSubmit =
    Boolean(activeDataset) &&
    question.trim().length > 0 &&
    question.trim().length <= 2000 &&
    consent &&
    !isAnalyzing;

  async function handleSubmit() {
    if (!canSubmit) {
      return;
    }

    const submittedQuestion = question.trim();

    setQuestion("");

    await submitQuestion(
      submittedQuestion,
      includeExamples,
      useKnowledge
    );
  }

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

  if (!activeDataset) {
    return (
      <section className="rounded-xl border border-slate-200 bg-white p-10 text-center">
        <Database className="mx-auto mb-4 size-12 text-slate-300" />

        <h2 className="text-lg font-semibold">
          No active dataset
        </h2>

        <p className="mt-2 text-sm text-slate-500">
          Upload a CSV dataset before asking
          business questions.
        </p>

        <Link
          href="/datasets"
          className="mt-5 inline-flex items-center gap-2 rounded-lg bg-blue-600 px-5 py-3 text-sm font-semibold text-white hover:bg-blue-700"
        >
          Upload dataset
          <ArrowRight className="size-4" />
        </Link>
      </section>
    );
  }

  return (
    <div className="space-y-6">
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

        <p className="mt-3 text-sm text-slate-500">
          {activeDataset.summary.row_count} rows
          {" · "}
          {activeDataset.summary.column_count} columns
        </p>
      </section>

      <section className="rounded-xl border border-slate-200 bg-white p-5">
        <div className="flex items-center gap-2">
          <Sparkles className="size-5 text-blue-600" />

          <h2 className="font-semibold">
            Ask your AI business analyst
          </h2>
        </div>

        <p className="mt-2 text-sm leading-6 text-slate-500">
          Ask questions about your dataset or enable
          business knowledge to analyze results
          using documented business policies.
        </p>

        <div className="mt-5">
          <h3 className="text-sm font-semibold">
            Example questions
          </h3>

          <div className="mt-3 grid gap-2 sm:grid-cols-2">
            {EXAMPLE_QUESTIONS.map((example) => (
              <button
                key={example.question}
                type="button"
                disabled={isAnalyzing}
                onClick={() => {
                  setQuestion(example.question);
                  setUseKnowledge(
                    example.useKnowledge
                  );
                }}
                className="rounded-lg border border-slate-200 p-3 text-left text-sm leading-5 hover:border-blue-300 hover:bg-blue-50 disabled:opacity-50"
              >
                {example.useKnowledge && (
                  <span className="mb-2 flex items-center gap-1 text-xs font-semibold text-blue-700">
                    <BookOpen className="size-3" />
                    Business knowledge
                  </span>
                )}

                {example.question}
              </button>
            ))}
          </div>
        </div>

        <form
          className="mt-6 space-y-4"
          onSubmit={(event) => {
            event.preventDefault();
            void handleSubmit();
          }}
        >
          <div>
            <label
              htmlFor="business-question"
              className="text-sm font-semibold"
            >
              Business question
            </label>

            <textarea
              id="business-question"
              value={question}
              onChange={(event) =>
                setQuestion(event.target.value)
              }
              disabled={isAnalyzing}
              maxLength={2000}
              rows={4}
              placeholder="Ask a question about your business data..."
              className="mt-2 w-full resize-y rounded-lg border border-slate-300 p-3 text-sm outline-none focus:border-blue-500 disabled:bg-slate-50"
            />

            <p className="mt-1 text-right text-xs text-slate-500">
              {question.length} / 2000
            </p>
          </div>

          <label className="flex items-start gap-3 rounded-lg border border-slate-200 p-4">
            <input
              type="checkbox"
              checked={includeExamples}
              disabled={isAnalyzing}
              onChange={(event) =>
                setIncludeExamples(
                  event.target.checked
                )
              }
              className="mt-1 size-4 accent-blue-600"
            />

            <span>
              <span className="block text-sm font-semibold">
                Use few-shot prompting
              </span>

              <span className="mt-1 block text-xs leading-5 text-slate-500">
                Include example SQL queries to guide
                the AI model.
              </span>
            </span>
          </label>

          <label className="flex items-start gap-3 rounded-lg border border-blue-200 bg-blue-50 p-4">
            <input
              type="checkbox"
              checked={useKnowledge}
              disabled={isAnalyzing}
              onChange={(event) =>
                setUseKnowledge(
                  event.target.checked
                )
              }
              className="mt-1 size-4 accent-blue-600"
            />

            <span>
              <span className="flex items-center gap-2 text-sm font-semibold text-blue-900">
                <BookOpen className="size-4" />
                Use business knowledge (RAG)
              </span>

              <span className="mt-2 block text-xs leading-5 text-blue-800">
                Retrieve relevant business definitions,
                performance policies and data dictionary
                excerpts to inform SQL generation
                and explanations.
              </span>

              <span className="mt-2 block text-xs leading-5 text-blue-800">
                The current knowledge base contains
                synthetic demonstration policies.
                Numerical results are calculated from
                the active dataset.
              </span>
            </span>
          </label>

          <label className="flex items-start gap-3 rounded-lg border border-amber-200 bg-amber-50 p-4">
            <input
              type="checkbox"
              checked={consent}
              disabled={isAnalyzing}
              onChange={(event) =>
                setConsent(event.target.checked)
              }
              className="mt-1 size-4 accent-blue-600"
            />

            <span>
              <span className="block text-sm font-semibold text-amber-900">
                External AI processing consent
              </span>

              <span className="mt-2 block text-xs leading-5 text-amber-800">
                I understand that my question,
                dataset schema, generated SQL and
                selected query results may be sent
                to an external AI provider.
                When business knowledge is enabled,
                retrieved document excerpts may
                also be transmitted.
              </span>

              <span className="mt-2 block text-xs font-semibold text-amber-900">
                Use synthetic or non-sensitive
                demonstration data only.
              </span>
            </span>
          </label>

          <button
            type="submit"
            disabled={!canSubmit}
            className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-5 py-3 text-sm font-semibold text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {isAnalyzing ? (
              <Loader2 className="size-4 animate-spin" />
            ) : (
              <Send className="size-4" />
            )}

            {isAnalyzing
              ? "Analyzing..."
              : "Analyze question"}
          </button>
        </form>
      </section>

      <section className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="font-semibold">
            Analysis history
          </h2>

          {entries.length > 0 && (
            <button
              type="button"
              disabled={isAnalyzing}
              onClick={clearHistory}
              className="inline-flex items-center gap-2 rounded-lg border border-slate-300 px-3 py-2 text-xs font-medium hover:bg-slate-50 disabled:opacity-50"
            >
              <Trash2 className="size-4" />
              Clear history
            </button>
          )}
        </div>

        {entries.length === 0 && (
          <div className="rounded-xl border border-dashed border-slate-300 p-8 text-center text-sm text-slate-500">
            Your business questions and analysis
            results will appear here.
          </div>
        )}

        {entries.map((entry) => (
          <article
            key={entry.id}
            className="space-y-4 rounded-xl border border-slate-200 bg-slate-50 p-4"
          >
            <div className="rounded-lg bg-blue-50 p-4">
              <p className="text-xs font-semibold text-blue-700">
                Your question
              </p>

              <p className="mt-2 whitespace-pre-wrap break-words text-sm font-semibold">
                {entry.question}
              </p>

              <div className="mt-3 flex flex-wrap gap-2 text-xs text-slate-600">
                <span>
                  {entry.includeExamples
                    ? "Few-shot"
                    : "Zero-shot"}
                </span>

                <span>·</span>

                <span>
                  {entry.useKnowledge
                    ? "RAG enabled"
                    : "RAG disabled"}
                </span>
              </div>
            </div>

            {entry.status === "pending" && (
              <div
                role="status"
                className="flex items-center gap-3 rounded-lg bg-white p-5 text-sm text-slate-600"
              >
                <Loader2 className="size-5 animate-spin text-blue-600" />

                {entry.useKnowledge
                  ? "Retrieving business knowledge and analyzing your dataset..."
                  : "Generating SQL and analyzing your dataset..."}
              </div>
            )}

            {entry.status === "failed" && (
              <div
                role="alert"
                className="rounded-lg border border-red-200 bg-red-50 p-4"
              >
                <div className="flex items-center gap-2 text-sm font-semibold text-red-700">
                  <AlertTriangle className="size-4" />
                  Analysis failed
                </div>

                <p className="mt-2 text-sm text-red-700">
                  {entry.error}
                </p>

                <button
                  type="button"
                  disabled={isAnalyzing}
                  onClick={() => {
                    setQuestion(entry.question);
                    setIncludeExamples(
                      entry.includeExamples
                    );
                    setUseKnowledge(
                      entry.useKnowledge
                    );
                    setConsent(false);
                  }}
                  className="mt-3 rounded-lg border border-red-300 px-3 py-2 text-xs font-semibold text-red-700 disabled:opacity-50"
                >
                  Restore question and retry
                </button>
              </div>
            )}

            {entry.response?.status === "success" && (
              <AnalysisResult
                result={entry.response}
              />
            )}

            {entry.response &&
              entry.response.status !== "success" && (
                <>
                  <div
                    role="status"
                    className="rounded-lg border border-amber-200 bg-amber-50 p-4"
                  >
                    <h3 className="text-sm font-semibold text-amber-900">
                      {entry.response.status ===
                      "clarification_required"
                        ? "Clarification required"
                        : "Unsupported question"}
                    </h3>

                    <p className="mt-2 text-sm leading-6 text-amber-800">
                      {entry.response.message}
                    </p>
                  </div>

                  <KnowledgeSources
                    knowledge={entry.response.knowledge}
                  />
                </>
              )}
          </article>
        ))}
      </section>
    </div>
  );
}
