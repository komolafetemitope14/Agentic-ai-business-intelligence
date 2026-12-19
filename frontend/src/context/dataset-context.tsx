"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";

import { api } from "@/lib/api";

import type {
  DatasetSummary,
  DatasetUploadResponse,
} from "@/types/api";

export interface ActiveDataset {
  dataset_id: string;
  filename: string;
  summary: DatasetSummary;
}

interface StoredDataset {
  dataset_id: string;
  filename: string;
}

interface DatasetContextValue {
  activeDataset: ActiveDataset | null;
  isRestoring: boolean;

  selectDataset: (
    dataset: DatasetUploadResponse
  ) => void;

  clearDataset: () => void;
}

const DatasetContext =
  createContext<DatasetContextValue | undefined>(
    undefined
  );

interface DatasetProviderProps {
  children: ReactNode;
  storageKey?: string;
}

export function DatasetProvider({
  children,
  storageKey = "agentic-bi-active-dataset",
}: DatasetProviderProps) {
  const [activeDataset, setActiveDataset] =
    useState<ActiveDataset | null>(null);

  const [isRestoring, setIsRestoring] =
    useState(true);

  useEffect(() => {
    let cancelled = false;

    async function restoreDataset() {
      try {
        const value =
          sessionStorage.getItem(storageKey);

        if (!value) {
          return;
        }

        const stored = JSON.parse(
          value
        ) as StoredDataset;

        if (
          typeof stored.dataset_id !== "string" ||
          typeof stored.filename !== "string"
        ) {
          sessionStorage.removeItem(storageKey);
          return;
        }

        const response = await api.getDataset(
          stored.dataset_id
        );

        if (!cancelled) {
          setActiveDataset({
            dataset_id: response.dataset_id,
            filename: stored.filename,
            summary: response.summary,
          });
        }
      } catch {
        if (!cancelled) {
          setActiveDataset(null);

          try {
            sessionStorage.removeItem(storageKey);
          } catch {
            // Browser storage may be unavailable.
          }
        }
      } finally {
        if (!cancelled) {
          setIsRestoring(false);
        }
      }
    }

    void restoreDataset();

    return () => {
      cancelled = true;
    };
  }, [storageKey]);

  const selectDataset = useCallback(
    (dataset: DatasetUploadResponse) => {
      const selected: ActiveDataset = {
        dataset_id: dataset.dataset_id,
        filename: dataset.filename,
        summary: dataset.summary,
      };

      setActiveDataset(selected);

      try {
        sessionStorage.setItem(
          storageKey,
          JSON.stringify({
            dataset_id: selected.dataset_id,
            filename: selected.filename,
          })
        );
      } catch {
        // Browser storage is optional.
      }
    },
    [storageKey]
  );

  const clearDataset = useCallback(() => {
    setActiveDataset(null);

    try {
      sessionStorage.removeItem(storageKey);
    } catch {
      // Browser storage is optional.
    }
  }, [storageKey]);

  return (
    <DatasetContext.Provider
      value={{
        activeDataset,
        isRestoring,
        selectDataset,
        clearDataset,
      }}
    >
      {children}
    </DatasetContext.Provider>
  );
}

export function useDataset(): DatasetContextValue {
  const context = useContext(DatasetContext);

  if (!context) {
    throw new Error(
      "useDataset must be used within DatasetProvider."
    );
  }

  return context;
}
