"use client";

import {
  useEffect,
  useState,
} from "react";

import {
  ChevronLeft,
  ChevronRight,
  Loader2,
  Table2,
} from "lucide-react";

import { api } from "@/lib/api";

import {
  useDataset,
} from "@/context/dataset-context";

import type {
  DatasetPreviewResponse,
  JsonValue,
} from "@/types/api";

const PAGE_SIZE = 10;

function formatCell(
  value: JsonValue | undefined
): string {
  if (value === null || value === undefined) {
    return "—";
  }

  if (typeof value === "object") {
    return JSON.stringify(value);
  }

  return String(value);
}

interface PreviewTableProps {
  datasetId: string;
}

function PreviewTable({
  datasetId,
}: PreviewTableProps) {
  const [offset, setOffset] = useState(0);

  const [preview, setPreview] =
    useState<DatasetPreviewResponse | null>(null);

  const [isLoading, setIsLoading] =
    useState(true);

  const [error, setError] =
    useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;

    async function loadPreview() {
      try {
        const response = await api.getPreview(
          datasetId,
          PAGE_SIZE,
          offset
        );

        if (!cancelled) {
          setPreview(response);
          setError(null);
        }
      } catch (previewError) {
        if (!cancelled) {
          setPreview(null);

          setError(
            previewError instanceof Error
              ? previewError.message
              : "Unable to load dataset preview."
          );
        }
      } finally {
        if (!cancelled) {
          setIsLoading(false);
        }
      }
    }

    void loadPreview();

    return () => {
      cancelled = true;
    };
  }, [datasetId, offset]);

  function changePage(nextOffset: number) {
    setIsLoading(true);
    setError(null);
    setOffset(nextOffset);
  }

  if (isLoading) {
    return (
      <div
        role="status"
        className="flex items-center gap-3 py-8 text-sm text-slate-500"
      >
        <Loader2 className="size-5 animate-spin" />

        Loading dataset records...
      </div>
    );
  }

  if (error) {
    return (
      <div
        role="alert"
        className="mt-4 rounded-lg bg-red-50 p-4 text-sm text-red-700"
      >
        {error}
      </div>
    );
  }

  if (!preview) {
    return null;
  }

  const currentPage =
    Math.floor(preview.offset / PAGE_SIZE) + 1;

  const totalPages = Math.max(
    1,
    Math.ceil(preview.total_rows / PAGE_SIZE)
  );

  return (
    <div className="mt-5">
      <div className="overflow-x-auto rounded-lg border border-slate-200">
        <table className="w-full text-left text-sm">
          <thead className="bg-slate-100 text-slate-700">
            <tr>
              {preview.columns.map((column) => (
                <th
                  key={column}
                  className="whitespace-nowrap px-4 py-3 font-semibold"
                >
                  {column}
                </th>
              ))}
            </tr>
          </thead>

          <tbody className="divide-y divide-slate-200">
            {preview.records.map((record, index) => (
              <tr
                key={preview.offset + index}
                className="hover:bg-slate-50"
              >
                {preview.columns.map((column) => (
                  <td
                    key={column}
                    className="max-w-xs break-words px-4 py-3 text-slate-700"
                  >
                    {formatCell(record[column])}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="mt-5 flex flex-wrap items-center justify-between gap-4">
        <p className="text-sm text-slate-500">
          Showing{" "}
          {preview.returned_rows === 0
            ? 0
            : preview.offset + 1}
          {"–"}
          {preview.offset + preview.returned_rows}
          {" of "}
          {preview.total_rows} records
        </p>

        <div className="flex items-center gap-3">
          <button
            type="button"
            disabled={offset === 0}
            onClick={() =>
              changePage(
                Math.max(0, offset - PAGE_SIZE)
              )
            }
            className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-3 py-2 text-sm hover:bg-slate-50 disabled:opacity-40"
          >
            <ChevronLeft className="size-4" />
            Previous
          </button>

          <span className="text-sm text-slate-600">
            {currentPage} / {totalPages}
          </span>

          <button
            type="button"
            disabled={!preview.has_more}
            onClick={() =>
              changePage(offset + PAGE_SIZE)
            }
            className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-3 py-2 text-sm hover:bg-slate-50 disabled:opacity-40"
          >
            Next
            <ChevronRight className="size-4" />
          </button>
        </div>
      </div>
    </div>
  );
}

export function DatasetPreview() {
  const { activeDataset } = useDataset();

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
      <div className="flex items-center gap-3">
        <Table2 className="size-6 text-blue-600" />

        <div>
          <h2 className="text-lg font-semibold">
            Dataset preview
          </h2>

          <p className="text-sm text-slate-500">
            Explore the records in your active dataset.
          </p>
        </div>
      </div>

      {activeDataset ? (
        <PreviewTable
          key={activeDataset.dataset_id}
          datasetId={activeDataset.dataset_id}
        />
      ) : (
        <p className="py-8 text-sm text-slate-500">
          Upload a dataset to preview its records.
        </p>
      )}
    </section>
  );
}
