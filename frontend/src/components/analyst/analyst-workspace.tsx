"use client";

import Link from "next/link";

import {
  useState,
  type FormEvent,
} from "react";

import {
  AlertCircle,
  ArrowRight,
  Bot,
  Database,
  Loader2,
  MessageSquare,
  Send,
  ShieldCheck,
  Sparkles,
  Trash2,
  UserRound,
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

const MAX_QUESTION_LENGTH = 2000;

const exampleQuestions = [
  "What is the total revenue?",
  "Which region generates the highest revenue?",
  "What are the top three products by revenue?",
  "What is the overall profit margin?",
];

export function AnalystWorkspace() {
  const {
    activeDataset,
    isRestoring,
  } = useDataset();

  const {
    entries,
    isAnalyzing,
    submitQuestion,
    clearHistory,
  } = useAnalysis();

  const [question, setQuestion] =
    useState("");

  const [includeExamples, setIncludeExamples] =
    useState(false);

  const [consent, setConsent] =
    useState(false);

  const [formError, setFormError] =
    useState<string | null>(null);

  async function handleSubmit(
    event: FormEvent<HTMLFormElement>
  ) {
    event.preventDefault();

    if (isAnalyzing || !activeDataset) {
      return;
    }

    const normalizedQuestion = question.trim();

    if (!normalizedQuestion) {
      setFormError(
        "Enter a business question."
      );

      return;
    }

    if (
      normalizedQuestion.length >
      MAX_QUESTION_LENGTH
    ) {
      setFormError(
        "The question must not exceed 2,000 characters."
      );

      return;
    }

    if (!consent) {
      setFormError(
        "Confirm that the dataset is suitable for external AI processing."
      );

      return;
    }

    setFormError(null);
    setQuestion("");

    await submitQuestion(
      normalizedQuestion,
      includeExamples
    );
  }

  if (isRestoring) {
    return (
      <div
        role="status"
        className="flex items-center gap-3 rounded-xl border border-slate-200 bg-white p-8 text-sm text-slate-500"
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
          Upload a dataset before asking
          your AI business analyst a question.
        </p>

        <Link
          href="/datasets"
          className="mt-5 inline-flex items-center gap-2 rounded-lg bg-blue-600 px-5 py-3 text-sm font-semibold text-white hover:bg-blue-700"
        >
          Go to datasets

          <ArrowRight className="size-4" />
        </Link>
      </section>
    );
  }

  return (
    <div className="space-y-5">
      <section className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-slate-200 bg-white p-5">
        <div className="flex min-w-0 items-center gap-3">
          <div className="rounded-lg bg-blue-50 p-3">
            <Database className="size-6 text-blue-600" />
          </div>

          <div className="min-w-0">
            <p className="text-xs text-slate-500">
              Active dataset
            </p>

            <p className="break-all font-semibold">
              {activeDataset.filename}
            </p>

            <p className="mt-1 text-xs text-slate-500">
              {activeDataset.summary.row_count} records
              {" · "}
              {activeDataset.summary.column_count} columns
            </p>
          </div>
        </div>

        <button
          type="button"
          disabled={
            isAnalyzing || entries.length === 0
          }
          onClick={clearHistory}
          className="inline-flex items-center gap-2 rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-600 hover:bg-slate-50 disabled:opacity-40"
        >
          <Trash2 className="size-4" />

          Clear conversation
        </button>
      </section>

      {entries.length === 0 && (
        <section className="rounded-xl border border-slate-200 bg-white p-6">
          <Sparkles className="mb-4 size-8 text-blue-600" />

          <h2 className="text-xl font-semibold">
            What would you like to discover?
          </h2>

          <p className="mt-2 text-sm leading-6 text-slate-500">
            Ask questions about your business data.
            The AI analyst will generate SQL, execute
            validated queries and explain the results.
          </p>

          <div className="mt-5 grid gap-3 sm:grid-cols-2">
            {exampleQuestions.map((example) => (
              <button
                key={example}
                type="button"
                onClick={() => {
                  setQuestion(example);
                  setFormError(null);
                }}
                className="flex items-start gap-3 rounded-lg border border-slate-200 p-4 text-left text-sm text-slate-700 hover:border-blue-300 hover:bg-blue-50"
              >
                <MessageSquare className="mt-0.5 size-4 shrink-0 text-blue-600" />

                {example}
              </button>
            ))}
          </div>
        </section>
      )}

      {entries.map((entry) => (
        <article
          key={entry.id}
          className="space-y-4"
        >
          <div className="flex items-start justify-end gap-3">
            <div className="max-w-[85%] whitespace-pre-wrap break-words rounded-2xl rounded-tr-sm bg-blue-600 px-5 py-4 text-sm leading-6 text-white">
              {entry.question}
            </div>

            <div className="rounded-full bg-slate-200 p-2">
              <UserRound className="size-5 text-slate-600" />
            </div>
          </div>

          <div className="flex items-start gap-3">
            <div className="hidden rounded-full bg-blue-100 p-2 sm:block">
              <Bot className="size-5 text-blue-700" />
            </div>

            <div className="min-w-0 flex-1">
              {entry.status === "pending" && (
                <div
                  role="status"
                  className="rounded-xl border border-blue-200 bg-blue-50 p-5"
                >
                  <div className="flex items-center gap-3">
                    <Loader2 className="size-5 animate-spin text-blue-600" />

                    <p className="font-medium text-blue-800">
                      Analyzing your question...
                    </p>
                  </div>

                  <p className="mt-3 text-sm leading-6 text-blue-700">
                    The backend is processing your
                    question, generating SQL and,
                    where applicable, executing
                    the query and preparing an explanation.
                  </p>

                  <p className="mt-2 text-xs text-blue-700">
                    This may take several seconds.
                  </p>
                </div>
              )}

              {entry.status === "failed" && (
                <div
                  role="alert"
                  className="rounded-xl border border-red-200 bg-red-50 p-5"
                >
                  <h3 className="flex items-center gap-2 font-semibold text-red-700">
                    <AlertCircle className="size-5" />

                    Analysis unsuccessful
                  </h3>

                  <p className="mt-3 break-words text-sm text-red-700">
                    {entry.error}
                  </p>

                  <button
                    type="button"
                    disabled={isAnalyzing}
                    onClick={() => {
                      setQuestion(entry.question);
                      setFormError(null);
                    }}
                    className="mt-4 rounded-lg border border-red-300 bg-white px-3 py-2 text-sm text-red-700 disabled:opacity-40"
                  >
                    Edit or retry question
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
                  <div className="rounded-xl border border-amber-200 bg-amber-50 p-5">
                    <h3 className="font-semibold text-amber-800">
                      {entry.response.status ===
                      "clarification_required"
                        ? "Clarification required"
                        : "Question not supported"}
                    </h3>

                    <p className="mt-3 whitespace-pre-wrap text-sm leading-6 text-amber-900">
                      {entry.response.message}
                    </p>

                    <p className="mt-3 text-xs text-amber-700">
                      No SQL query was executed.
                    </p>
                  </div>
                )}
            </div>
          </div>
        </article>
      ))}

      <form
        onSubmit={handleSubmit}
        className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
      >
        <label
          htmlFor="business-question"
          className="text-sm font-semibold"
        >
          Ask a business question
        </label>

        <textarea
          id="business-question"
          value={question}
          onChange={(event) => {
            setQuestion(event.target.value);
            setFormError(null);
          }}
          disabled={isAnalyzing}
          maxLength={MAX_QUESTION_LENGTH}
          rows={4}
          placeholder="For example, what is the total profit?"
          className="mt-3 w-full resize-y rounded-lg border border-slate-300 p-4 text-sm outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-100 disabled:bg-slate-50"
        />

        <div className="mt-2 text-right text-xs text-slate-500">
          {question.length} / {MAX_QUESTION_LENGTH}
        </div>

        <label className="mt-3 flex items-start gap-3 text-sm text-slate-600">
          <input
            type="checkbox"
            checked={includeExamples}
            disabled={isAnalyzing}
            onChange={(event) =>
              setIncludeExamples(event.target.checked)
            }
            className="mt-1 size-4 accent-blue-600"
          />

          <span>
            Use few-shot SQL examples

            <span className="mt-1 block text-xs text-slate-500">
              Adds examples to the AI prompt and may
              increase token usage.
            </span>
          </span>
        </label>

        <div className="mt-4 rounded-lg border border-amber-200 bg-amber-50 p-4">
          <label className="flex items-start gap-3 text-sm text-amber-900">
            <input
              type="checkbox"
              checked={consent}
              disabled={isAnalyzing}
              onChange={(event) => {
                setConsent(event.target.checked);
                setFormError(null);
              }}
              className="mt-1 size-4 accent-blue-600"
            />

            <span>
              I confirm that this dataset is suitable
              for external AI processing.

              <span className="mt-2 block text-xs leading-5">
                Questions, schema information, generated
                SQL and selected query results may be
                transmitted to Gemini. Use synthetic
                or non-sensitive data during development.
              </span>
            </span>
          </label>
        </div>

        {formError && (
          <p
            role="alert"
            className="mt-3 text-sm text-red-700"
          >
            {formError}
          </p>
        )}

        <div className="mt-5 flex flex-wrap items-center justify-between gap-4">
          <p className="flex items-center gap-2 text-xs text-slate-500">
            <ShieldCheck className="size-4 text-emerald-600" />

            Backend SQL validation enabled
          </p>

          <button
            type="submit"
            disabled={
              isAnalyzing ||
              !question.trim() ||
              !consent
            }
            className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-5 py-3 text-sm font-semibold text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {isAnalyzing ? (
              <Loader2 className="size-4 animate-spin" />
            ) : (
              <Send className="size-4" />
            )}

            {isAnalyzing
              ? "Analyzing..."
              : "Ask AI Analyst"}
          </button>
        </div>
      </form>

      <p className="text-center text-xs leading-5 text-slate-500">
        Each question is analyzed independently.
        Previous conversation messages are not
        automatically included in subsequent AI requests.
      </p>
    </div>
  );
}
