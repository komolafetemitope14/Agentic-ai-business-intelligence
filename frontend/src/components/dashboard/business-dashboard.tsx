"use client";

import Link from "next/link";

import {
  AlertCircle,
  ArrowRight,
  ChartColumn,
  Database,
  Loader2,
  Package,
  Percent,
  ShoppingCart,
  Sparkles,
  TrendingUp,
  Wallet,
} from "lucide-react";

import {
  useEffect,
  useState,
} from "react";

import { api } from "@/lib/api";

import {
  useDataset,
} from "@/context/dataset-context";

import {
  MetricCard,
} from "@/components/dashboard/metric-card";

import {
  RevenueCharts,
} from "@/components/dashboard/revenue-charts";

import type {
  BusinessMetrics,
} from "@/types/api";

function formatNumber(value: number): string {
  return new Intl.NumberFormat("en-US", {
    maximumFractionDigits: 2,
  }).format(value);
}

interface MetricsPanelProps {
  datasetId: string;
}

function MetricsPanel({
  datasetId,
}: MetricsPanelProps) {
  const [metrics, setMetrics] =
    useState<BusinessMetrics | null>(null);

  const [isLoading, setIsLoading] =
    useState(true);

  const [error, setError] =
    useState<string | null>(null);

  const [attempt, setAttempt] =
    useState(0);

  useEffect(() => {
    let cancelled = false;

    async function loadMetrics() {
      try {
        const response =
          await api.getMetrics(datasetId);

        if (!cancelled) {
          setMetrics(response.metrics);
          setError(null);
        }
      } catch (metricsError) {
        if (!cancelled) {
          setMetrics(null);

          setError(
            metricsError instanceof Error
              ? metricsError.message
              : "Unable to retrieve business metrics."
          );
        }
      } finally {
        if (!cancelled) {
          setIsLoading(false);
        }
      }
    }

    void loadMetrics();

    return () => {
      cancelled = true;
    };
  }, [datasetId, attempt]);

  if (isLoading) {
    return (
      <div
        role="status"
        className="flex items-center gap-3 rounded-xl border border-slate-200 bg-white p-8 text-sm text-slate-500"
      >
        <Loader2 className="size-5 animate-spin text-blue-600" />

        Calculating business metrics...
      </div>
    );
  }

  if (error) {
    return (
      <div
        role="alert"
        className="rounded-xl border border-red-200 bg-red-50 p-6"
      >
        <div className="flex items-center gap-2 text-red-700">
          <AlertCircle className="size-5" />

          <h2 className="font-semibold">
            Business metrics unavailable
          </h2>
        </div>

        <p className="mt-3 text-sm text-red-700">
          {error}
        </p>

        <p className="mt-2 text-sm text-slate-600">
          Sales KPIs require compatible order,
          revenue, profit and quantity columns.
        </p>

        <button
          type="button"
          onClick={() => {
            setIsLoading(true);
            setError(null);

            setAttempt(
              (value) => value + 1
            );
          }}
          className="mt-4 rounded-lg border border-red-300 bg-white px-4 py-2 text-sm font-medium text-red-700"
        >
          Retry
        </button>
      </div>
    );
  }

  if (!metrics) {
    return null;
  }

  const cards = [
    {
      title: "Total Revenue",
      value: formatNumber(metrics.total_revenue),
      description: "Revenue across all records",
      icon: Wallet,
    },
    {
      title: "Total Profit",
      value: formatNumber(metrics.total_profit),
      description: "Combined business profit",
      icon: TrendingUp,
    },
    {
      title: "Total Orders",
      value: formatNumber(metrics.total_orders),
      description: "Distinct customer orders",
      icon: ShoppingCart,
    },
    {
      title: "Profit Margin",
      value: `${metrics.profit_margin.toFixed(2)}%`,
      description: "Profit as a share of revenue",
      icon: Percent,
    },
    {
      title: "Units Sold",
      value: formatNumber(metrics.total_units_sold),
      description: "Total quantity sold",
      icon: Package,
    },
    {
      title: "Average Order Value",
      value: formatNumber(
        metrics.average_order_value
      ),
      description: "Revenue per distinct order",
      icon: ChartColumn,
    },
  ];

  return (
    <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
      {cards.map((card) => {
        const Icon = card.icon;

        return (
          <MetricCard
            key={card.title}
            title={card.title}
            value={card.value}
            description={card.description}
            icon={<Icon className="size-5" />}
          />
        );
      })}
    </div>
  );
}

export function BusinessDashboard() {
  const {
    activeDataset,
    isRestoring,
  } = useDataset();

  return (
    <div className="space-y-6">
      <section className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-sm font-medium text-blue-600">
            Intelligence workspace
          </p>

          <h1 className="mt-1 text-3xl font-bold tracking-tight">
            Business overview
          </h1>

          <p className="mt-2 text-sm text-slate-500">
            Monitor business performance using
            your uploaded data.
          </p>
        </div>

        <Link
          href="/datasets"
          className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-4 py-2.5 text-sm font-medium hover:bg-slate-50"
        >
          <Database className="size-4" />

          Manage datasets
        </Link>
      </section>

      <section className="rounded-2xl bg-slate-900 p-7 text-white md:p-9">
        <p className="text-sm font-medium text-blue-300">
          Agentic AI Business Intelligence
        </p>

        <h2 className="mt-3 text-3xl font-bold">
          Your data. Better decisions.
        </h2>

        {activeDataset ? (
          <div className="mt-4">
            <p className="break-all font-medium">
              Active dataset: {activeDataset.filename}
            </p>

            <p className="mt-2 text-sm text-slate-300">
              {activeDataset.summary.row_count} records
              {" · "}
              {activeDataset.summary.column_count} columns
            </p>
          </div>
        ) : (
          <p className="mt-4 text-sm text-slate-300">
            Upload a business dataset to unlock
            analytical insights.
          </p>
        )}

        <Link
          href={activeDataset ? "/analyst" : "/datasets"}
          className="mt-6 inline-flex items-center gap-2 rounded-lg bg-blue-600 px-5 py-3 text-sm font-semibold hover:bg-blue-700"
        >
          {activeDataset
            ? "Open AI Analyst"
            : "Upload a dataset"}

          <ArrowRight className="size-4" />
        </Link>
      </section>

      <section>
        <h2 className="mb-4 text-lg font-semibold">
          Key performance indicators
        </h2>

        {isRestoring ? (
          <p
            role="status"
            className="text-sm text-slate-500"
          >
            Restoring selected dataset...
          </p>
        ) : activeDataset ? (
          <MetricsPanel
            key={activeDataset.dataset_id}
            datasetId={activeDataset.dataset_id}
          />
        ) : (
          <div className="rounded-xl border border-slate-200 bg-white p-8 text-center">
            <ChartColumn className="mx-auto mb-4 size-10 text-slate-400" />

            <h3 className="font-semibold">
              No business metrics available
            </h3>

            <p className="mt-2 text-sm text-slate-500">
              Select a compatible sales dataset to
              calculate business performance.
            </p>
          </div>
        )}
      </section>

      <RevenueCharts />

      <section className="rounded-xl border border-slate-200 bg-white p-6">
        <Sparkles className="mb-3 size-7 text-blue-600" />

        <h2 className="font-semibold">
          Ask your AI business analyst
        </h2>

        <p className="mt-2 text-sm text-slate-500">
          Explore business questions using natural
          language and validated SQL queries.
        </p>

        <Link
          href="/analyst"
          className="mt-4 inline-flex items-center gap-2 text-sm font-medium text-blue-600"
        >
          Open AI Analyst

          <ArrowRight className="size-4" />
        </Link>
      </section>
    </div>
  );
}
