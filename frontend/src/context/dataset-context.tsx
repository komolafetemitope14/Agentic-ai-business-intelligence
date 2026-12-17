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

const STORAGE_KEY = "agentic-bi-active-dataset";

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
}

export function DatasetProvider({
  children,
}: DatasetProviderProps) {
  const [activeDataset, setActiveDataset] =
    useState<ActiveDataset | null>(null);

  const [isRestoring, setIsRestoring] =
    useState(true);

  useEffect(() => {
    let cancelled = false;

    async function restoreDataset() {
      try {
        const storedValue =
          sessionStorage.getItem(STORAGE_KEY);

        if (!storedValue) {
          return;
        }

        const stored = JSON.parse(
          storedValue
        ) as StoredDataset;

        if (
          typeof stored.dataset_id !== "string" ||
          typeof stored.filename !== "string"
        ) {
          sessionStorage.removeItem(STORAGE_KEY);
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
  }, []);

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
          STORAGE_KEY,
          JSON.stringify({
            dataset_id: selected.dataset_id,
            filename: selected.filename,
          })
        );
      } catch {
        // The application remains usable when
        // browser storage is unavailable.
      }
    },
    []
  );

  const clearDataset = useCallback(() => {
    setActiveDataset(null);

    try {
      sessionStorage.removeItem(STORAGE_KEY);
    } catch {
      // Browser storage may be unavailable.
    }
  }, []);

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
