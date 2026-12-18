"use client";

import {
  BookOpen,
  FileText,
  Info,
} from "lucide-react";

import type {
  AnalysisKnowledge,
} from "@/types/api";

interface KnowledgeSourcesProps {
  knowledge?: AnalysisKnowledge | null;
}

export function KnowledgeSources({
  knowledge,
}: KnowledgeSourcesProps) {
  if (
    !knowledge ||
    knowledge.status === "disabled"
  ) {
    return null;
  }

  const citedIds = new Set(
    knowledge.citations.map(
      (source) => source.source_id
    )
  );

  const sources = [...knowledge.sources].sort(
    (first, second) =>
      Number(citedIds.has(second.source_id)) -
      Number(citedIds.has(first.source_id))
  );

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5">
      <div className="flex items-center gap-2">
        <BookOpen className="size-5 text-blue-600" />

        <h3 className="font-semibold">
          Business knowledge
        </h3>
      </div>

      <p className="mt-2 text-sm leading-6 text-slate-500">
        Retrieved business definitions, policies
        and reporting rules.
      </p>

      <div className="mt-4 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs leading-5 text-amber-900">
        Demonstration knowledge only. These
        documents contain synthetic business
        policies and do not represent actual
        organizational policies.
      </div>

      <dl className="mt-4 grid grid-cols-2 gap-3">
        <div className="rounded-lg bg-slate-50 p-3">
          <dt className="text-xs text-slate-500">
            Retrieval status
          </dt>

          <dd className="mt-1 break-words text-sm font-semibold capitalize">
            {knowledge.status.replaceAll("_", " ")}
          </dd>
        </div>

        <div className="rounded-lg bg-slate-50 p-3">
          <dt className="text-xs text-slate-500">
            Knowledge preparation
          </dt>

          <dd className="mt-1 text-sm font-semibold">
            {knowledge.latency_ms.toFixed(2)} ms
          </dd>
        </div>

        <div className="rounded-lg bg-slate-50 p-3">
          <dt className="text-xs text-slate-500">
            Retrieved chunks
          </dt>

          <dd className="mt-1 text-sm font-semibold">
            {sources.length}
          </dd>
        </div>

        <div className="rounded-lg bg-slate-50 p-3">
          <dt className="text-xs text-slate-500">
            Resolved citations
          </dt>

          <dd className="mt-1 text-sm font-semibold">
            {knowledge.citations.length}
          </dd>
        </div>
      </dl>

      {knowledge.status === "unavailable" && (
        <div
          role="alert"
          className="mt-4 rounded-lg bg-amber-50 p-3 text-sm text-amber-800"
        >
          Business knowledge retrieval was
          unavailable. Do not treat this analysis
          as verified against a business policy.
        </div>
      )}

      {knowledge.status === "no_matches" && (
        <div
          role="status"
          className="mt-4 flex items-start gap-2 rounded-lg bg-amber-50 p-3 text-sm text-amber-800"
        >
          <Info className="size-4 shrink-0" />

          No sufficiently relevant business
          knowledge was retrieved.
        </div>
      )}

      {knowledge.citation_status === "invalid" && (
        <div
          role="alert"
          className="mt-4 rounded-lg bg-red-50 p-3 text-sm text-red-700"
        >
          Citation validation failed. Do not rely
          on the AI-generated source references.
        </div>
      )}

      {knowledge.citation_status === "not_cited" && (
        <div
          role="status"
          className="mt-4 rounded-lg bg-amber-50 p-3 text-sm text-amber-800"
        >
          No citations were identified in the
          generated explanation.
        </div>
      )}

      {sources.length > 0 && (
        <div className="mt-5 space-y-3">
          <h4 className="text-sm font-semibold">
            Knowledge sources
          </h4>

          {sources.map((source) => {
            const cited = citedIds.has(
              source.source_id
            );

            return (
              <details
                key={source.chunk_id}
                className="rounded-lg border border-slate-200"
              >
                <summary className="cursor-pointer p-4">
                  <span className="inline-flex items-center gap-2 align-middle">
                    <FileText className="size-4 shrink-0 text-blue-600" />

                    <span className="break-all text-sm font-semibold">
                      [{source.source_id}]{" "}
                      {source.filename}
                    </span>
                  </span>

                  <span className="mt-2 block text-xs text-slate-500">
                    Page {source.page_number}
                    {" · "}
                    Chunk {source.chunk_index + 1}
                    {" · "}
                    Similarity{" "}
                    {source.score.toFixed(4)}
                  </span>

                  <span
                    className={
                      cited
                        ? "mt-2 inline-block rounded bg-emerald-50 px-2 py-1 text-xs text-emerald-700"
                        : "mt-2 inline-block rounded bg-slate-100 px-2 py-1 text-xs text-slate-600"
                    }
                  >
                    {cited
                      ? "Resolved citation"
                      : "Retrieved context"}
                  </span>
                </summary>

                <div className="border-t border-slate-200 p-4">
                  <h5 className="text-xs font-semibold text-slate-500">
                    Retrieved document excerpt
                  </h5>

                  <p className="mt-3 whitespace-pre-wrap break-words text-sm leading-6 text-slate-700">
                    {source.excerpt}
                  </p>

                  <p className="mt-4 break-all text-xs text-slate-500">
                    Document ID: {source.document_id}
                  </p>
                </div>
              </details>
            );
          })}
        </div>
      )}

      <div className="mt-5 rounded-lg bg-slate-50 p-3 text-xs leading-5 text-slate-600">
        <p>
          Citation status:{" "}
          {knowledge.citation_status.replaceAll(
            "_",
            " "
          )}
        </p>

        <p className="mt-2">
          Similarity scores measure semantic
          relevance, not factual accuracy.
          Resolved citations identify retrieved
          sources but do not independently prove
          every AI-generated claim.
        </p>
      </div>
    </section>
  );
}
