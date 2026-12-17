"use client";

import Link from "next/link";

import {
  ArrowRight,
  Columns3,
  Database,
  FileSpreadsheet,
  Rows3,
  ShieldCheck,
} from "lucide-react";

import {
  useDataset,
} from "@/context/dataset-context";

export function DatasetSummary() {
  const {
    activeDataset,
    isRestoring,
    clearDataset,
  } = useDataset();

  if (isRestoring) {
    return (
      <section className="rounded-xl border border-slate-200 bg-white p-6">
        <p role="status" className="text-sm text-slate-500">
          Restoring selected dataset...
        </p>
      </section>
    );
  }

  if (!activeDataset) {
    return (
      <section className="rounded-xl border border-slate-200 bg-white p-6">
        <Database className="mb-3 size-8 text-slate-400" />

        <h2 className="font-semibold">
          No active dataset
        </h2>

        <p className="mt-2 text-sm text-slate-500">
          Upload a CSV file to view dataset information.
        </p>
      </section>
    );
  }

  const { summary } = activeDataset;

  const missingValues = Object.values(
    summary.missing_values
  ).reduce(
    (total, value) => total + value,
    0
  );

  const metrics = [
    {
      label: "Records",
      value: summary.row_count,
      icon: Rows3,
    },
    {
      label: "Columns",
      value: summary.column_count,
      icon: Columns3,
    },
    {
      label: "Missing values",
      value: missingValues,
      icon: ShieldCheck,
    },
  ];

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex min-w-0 items-center gap-3">
          <FileSpreadsheet className="size-10 shrink-0 text-emerald-600" />

          <div className="min-w-0">
            <h2 className="break-all text-lg font-semibold">
              {activeDataset.filename}
            </h2>

            <p className="text-sm text-emerald-700">
              Active dataset
            </p>
          </div>
        </div>

        <button
          type="button"
          onClick={clearDataset}
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-600 hover:bg-slate-50"
        >
          Clear selection
        </button>
      </div>

      <div className="mt-6 grid gap-3 sm:grid-cols-3">
        {metrics.map((metric) => {
          const Icon = metric.icon;

          return (
            <div
              key={metric.label}
              className="rounded-lg border border-slate-200 bg-slate-50 p-4"
            >
              <Icon className="mb-3 size-5 text-blue-600" />

              <p className="text-sm text-slate-500">
                {metric.label}
              </p>

              <p className="mt-1 text-2xl font-bold">
                {metric.value.toLocaleString()}
              </p>
            </div>
          );
        })}
      </div>

      <div className="mt-6">
        <h3 className="text-sm font-semibold">
          Dataset identifier
        </h3>

        <p className="mt-2 break-all rounded-lg bg-slate-100 p-3 font-mono text-xs text-slate-600">
          {activeDataset.dataset_id}
        </p>
      </div>

      <div className="mt-6">
        <h3 className="mb-3 font-semibold">
          Column information
        </h3>

        <div className="overflow-x-auto rounded-lg border border-slate-200">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-slate-600">
              <tr>
                <th className="px-4 py-3">
                  Column
                </th>

                <th className="px-4 py-3">
                  Data type
                </th>

                <th className="px-4 py-3">
                  Missing values
                </th>
              </tr>
            </thead>

            <tbody className="divide-y divide-slate-200">
              {summary.columns.map((column) => (
                <tr key={column}>
                  <td className="px-4 py-3 font-medium">
                    {column}
                  </td>

                  <td className="px-4 py-3 text-slate-600">
                    {summary.data_types[column]}
                  </td>

                  <td className="px-4 py-3">
                    {summary.missing_values[column]}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <Link
        href="/"
        className="mt-6 inline-flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-medium text-white hover:bg-blue-700"
      >
        View business dashboard

        <ArrowRight className="size-4" />
      </Link>
    </section>
  );
}
