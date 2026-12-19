"use client";

import {
  createContext,
  useCallback,
  useContext,
  useRef,
  useState,
  type ReactNode,
} from "react";

import { api } from "@/lib/api";
import { useDataset } from "@/context/dataset-context";

import type {
  AnalysisResponse,
  SuccessfulAnalysisResponse,
} from "@/types/api";

export interface AnalysisEntry {
  id: string;
  question: string;
  includeExamples: boolean;
  useKnowledge: boolean;
  response: AnalysisResponse | null;
  error: string | null;
  status: "pending" | "completed" | "failed";
  createdAt: string;
}

interface AnalysisContextValue {
  entries: AnalysisEntry[];
  isAnalyzing: boolean;
  latestResult: SuccessfulAnalysisResponse | null;
  submitQuestion: (
    question: string,
    includeExamples?: boolean,
    useKnowledge?: boolean
  ) => Promise<void>;
  clearHistory: () => void;
}

const AnalysisContext =
  createContext<AnalysisContextValue | null>(null);

interface AnalysisSessionProps {
  datasetId: string | null;
  children: ReactNode;
}

function AnalysisSession({
  datasetId,
  children,
}: AnalysisSessionProps) {
  const [entries, setEntries] =
    useState<AnalysisEntry[]>([]);

  const [isAnalyzing, setIsAnalyzing] =
    useState(false);

  const busyRef = useRef(false);

  const submitQuestion = useCallback(
    async (
      question: string,
      includeExamples = false,
      useKnowledge = false
    ) => {
      const normalizedQuestion = question.trim();

      if (
        !datasetId ||
        !normalizedQuestion ||
        normalizedQuestion.length > 2000 ||
        busyRef.current
      ) {
        return;
      }

      busyRef.current = true;
      setIsAnalyzing(true);

      const entryId = crypto.randomUUID();

      const entry: AnalysisEntry = {
        id: entryId,
        question: normalizedQuestion,
        includeExamples,
        useKnowledge,
        response: null,
        error: null,
        status: "pending",
        createdAt: new Date().toISOString(),
      };

      setEntries((previous) => [
        ...previous,
        entry,
      ]);

      try {
        const response = await api.analyze(
          datasetId,
          {
            question: normalizedQuestion,
            include_examples: includeExamples,
            use_knowledge: useKnowledge,
          }
        );

        if (response.dataset_id !== datasetId) {
          throw new Error(
            "The analysis response belongs to a different dataset."
          );
        }

        setEntries((previous) =>
          previous.map((item) =>
            item.id === entryId
              ? {
                  ...item,
                  response,
                  status: "completed",
                }
              : item
          )
        );
      } catch (error) {
        setEntries((previous) =>
          previous.map((item) =>
            item.id === entryId
              ? {
                  ...item,
                  status: "failed",
                  error:
                    error instanceof Error
                      ? error.message
                      : "Unable to complete the analysis.",
                }
              : item
          )
        );
      } finally {
        busyRef.current = false;
        setIsAnalyzing(false);
      }
    },
    [datasetId]
  );

  const clearHistory = useCallback(() => {
    if (!busyRef.current) {
      setEntries([]);
    }
  }, []);

  let latestResult:
    SuccessfulAnalysisResponse | null = null;

  for (
    let index = entries.length - 1;
    index >= 0;
    index--
  ) {
    const response = entries[index].response;

    if (response?.status === "success") {
      latestResult = response;
      break;
    }
  }

  return (
    <AnalysisContext.Provider
      value={{
        entries,
        isAnalyzing,
        latestResult,
        submitQuestion,
        clearHistory,
      }}
    >
      {children}
    </AnalysisContext.Provider>
  );
}

export function AnalysisProvider({
  children,
}: {
  children: ReactNode;
}) {
  const { activeDataset } = useDataset();

  const datasetId =
    activeDataset?.dataset_id ?? null;

  return (
    <AnalysisSession
      key={datasetId ?? "no-dataset"}
      datasetId={datasetId}
    >
      {children}
    </AnalysisSession>
  );
}

export function useAnalysis() {
  const context = useContext(AnalysisContext);

  if (!context) {
    throw new Error(
      "useAnalysis must be used within AnalysisProvider."
    );
  }

  return context;
}
