"use client";

import {
  useRef,
  useState,
  type ChangeEvent,
  type FormEvent,
} from "react";

import {
  AlertCircle,
  CheckCircle2,
  CloudUpload,
  FileSpreadsheet,
  Loader2,
} from "lucide-react";

import { api } from "@/lib/api";

import {
  useDataset,
} from "@/context/dataset-context";

const MAX_FILE_SIZE = 5 * 1024 * 1024;

function formatFileSize(bytes: number): string {
  if (bytes < 1024) {
    return `${bytes} bytes`;
  }

  if (bytes < 1024 * 1024) {
    return `${(bytes / 1024).toFixed(1)} KB`;
  }

  return `${(
    bytes / (1024 * 1024)
  ).toFixed(2)} MB`;
}

export function DatasetUpload() {
  const {
    selectDataset,
    isRestoring,
  } = useDataset();

  const fileInputRef =
    useRef<HTMLInputElement>(null);

  const [file, setFile] =
    useState<File | null>(null);

  const [isUploading, setIsUploading] =
    useState(false);

  const [error, setError] =
    useState<string | null>(null);

  const [success, setSuccess] =
    useState<string | null>(null);

  function handleFileChange(
    event: ChangeEvent<HTMLInputElement>
  ) {
    const selectedFile =
      event.target.files?.[0] ?? null;

    setFile(null);
    setError(null);
    setSuccess(null);

    if (!selectedFile) {
      return;
    }

    if (
      !selectedFile.name
        .toLowerCase()
        .endsWith(".csv")
    ) {
      setError("Only CSV files are supported.");
      event.target.value = "";
      return;
    }

    if (selectedFile.size === 0) {
      setError("The selected file is empty.");
      event.target.value = "";
      return;
    }

    if (selectedFile.size > MAX_FILE_SIZE) {
      setError(
        "The file exceeds the maximum size of 5 MiB."
      );

      event.target.value = "";
      return;
    }

    setFile(selectedFile);
  }

  async function handleUpload(
    event: FormEvent<HTMLFormElement>
  ) {
    event.preventDefault();

    if (!file || isUploading || isRestoring) {
      return;
    }

    setIsUploading(true);
    setError(null);
    setSuccess(null);

    try {
      const response =
        await api.uploadDataset(file);

      selectDataset(response);

      setSuccess(
        `${response.filename} uploaded successfully. ` +
          `${response.summary.row_count} records loaded.`
      );

      setFile(null);

      if (fileInputRef.current) {
        fileInputRef.current.value = "";
      }
    } catch (uploadError) {
      setError(
        uploadError instanceof Error
          ? uploadError.message
          : "Unable to upload the dataset."
      );
    } finally {
      setIsUploading(false);
    }
  }

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
      <h2 className="text-lg font-semibold text-slate-900">
        Upload dataset
      </h2>

      <p className="mt-1 text-sm text-slate-500">
        Upload a CSV file to begin exploring your
        business data.
      </p>

      <form
        onSubmit={handleUpload}
        className="mt-6 space-y-4"
      >
        <div className="flex flex-col items-center rounded-xl border-2 border-dashed border-slate-300 bg-slate-50 p-8 text-center">
          <CloudUpload className="mb-4 size-12 text-blue-600" />

          <p className="font-medium text-slate-800">
            Select your CSV dataset
          </p>

          <p className="mt-2 text-sm text-slate-500">
            Supported format: CSV. Maximum size: 5 MiB.
          </p>

          <input
            ref={fileInputRef}
            type="file"
            accept=".csv,text/csv"
            onChange={handleFileChange}
            disabled={isUploading || isRestoring}
            aria-label="Select CSV dataset"
            className="mt-5 block w-full max-w-sm text-sm text-slate-600 file:mr-4 file:rounded-lg file:border-0 file:bg-blue-600 file:px-4 file:py-2 file:font-medium file:text-white hover:file:bg-blue-700 disabled:opacity-50"
          />
        </div>

        {file && (
          <div className="flex items-center gap-3 rounded-lg border border-slate-200 p-4">
            <FileSpreadsheet className="size-8 shrink-0 text-emerald-600" />

            <div className="min-w-0">
              <p className="break-all text-sm font-medium">
                {file.name}
              </p>

              <p className="text-xs text-slate-500">
                {formatFileSize(file.size)}
              </p>
            </div>
          </div>
        )}

        {error && (
          <div
            role="alert"
            className="flex items-start gap-3 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700"
          >
            <AlertCircle className="size-5 shrink-0" />

            <p>{error}</p>
          </div>
        )}

        {success && (
          <div
            role="status"
            className="flex items-start gap-3 rounded-lg border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-700"
          >
            <CheckCircle2 className="size-5 shrink-0" />

            <p>{success}</p>
          </div>
        )}

        <button
          type="submit"
          disabled={
            !file || isUploading || isRestoring
          }
          className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-blue-600 px-5 py-3 text-sm font-semibold text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50 sm:w-auto"
        >
          {isUploading ? (
            <>
              <Loader2 className="size-4 animate-spin" />
              Uploading dataset...
            </>
          ) : (
            <>
              <CloudUpload className="size-4" />
              Upload dataset
            </>
          )}
        </button>
      </form>
    </section>
  );
}
