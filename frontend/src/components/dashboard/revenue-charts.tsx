"use client";

import dynamic from "next/dynamic";

import {
  useEffect,
  useState,
} from "react";

import {
  AlertCircle,
  ChartColumn,
  Loader2,
  RefreshCw,
} from "lucide-react";

import { api } from "@/lib/api";

import {
  useDataset,
} from "@/context/dataset-context";

import type {
  RegionalRevenue,
  ProductRevenue,
} from "@/types/api";

import type {
  Data,
  Layout,
} from "plotly.js";

const PlotlyChart = dynamic(
  () => import("@/components/charts/plotly-chart"),
  {
    ssr: false,

    loading: () => (
      <div
        role="status"
        className="flex h-[360px] items-center justify-center gap-3 text-sm text-slate-500"
      >
        <Loader2 className="size-5 animate-spin text-blue-600" />

        Loading chart engine...
      </div>
    ),
  }
);

interface ChartState<T> {
  data: T[] | null;
  error: string | null;
  isLoading: boolean;
}

interface ChartPanelProps {
  title: string;
  description: string;
  isLoading: boolean;
  error: string | null;
  isEmpty: boolean;
  onRetry: () => void;
  data: Data[];
  layout: Partial<Layout>;
  filename: string;
}

function ChartPanel({
  title,
  description,
  isLoading,
  error,
  isEmpty,
  onRetry,
  data,
  layout,
  filename,
}: ChartPanelProps) {
  return (
    <section className="min-w-0 rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
      <h2 className="text-lg font-semibold">
        {title}
      </h2>

      <p className="mt-1 text-sm text-slate-500">
        {description}
      </p>

      {isLoading ? (
        <div
          role="status"
          className="flex h-[360px] items-center justify-center gap-3 text-sm text-slate-500"
        >
          <Loader2 className="size-5 animate-spin text-blue-600" />

          Loading analytical data...
        </div>
      ) : error ? (
        <div
          role="alert"
          className="mt-5 rounded-lg border border-red-200 bg-red-50 p-4"
        >
          <div className="flex items-start gap-2 text-red-700">
            <AlertCircle className="size-5 shrink-0" />

            <p className="text-sm">
              {error}
            </p>
          </div>

          <button
            type="button"
            onClick={onRetry}
            className="mt-4 inline-flex items-center gap-2 rounded-lg border border-red-300 bg-white px-3 py-2 text-sm text-red-700"
          >
            <RefreshCw className="size-4" />

            Retry
          </button>
        </div>
      ) : isEmpty ? (
        <div className="flex h-[360px] flex-col items-center justify-center text-center">
          <ChartColumn className="mb-3 size-10 text-slate-300" />

          <p className="text-sm text-slate-500">
            No analytical data available.
          </p>
        </div>
      ) : (
        <div className="mt-4">
          <PlotlyChart
            data={data}
            layout={layout}
            filename={filename}
          />
        </div>
      )}
    </section>
  );
}

interface RevenueChartsContentProps {
  datasetId: string;
}

function RevenueChartsContent({
  datasetId,
}: RevenueChartsContentProps) {
  const [regional, setRegional] =
    useState<ChartState<RegionalRevenue>>({
      data: null,
      error: null,
      isLoading: true,
    });

  const [products, setProducts] =
    useState<ChartState<ProductRevenue>>({
      data: null,
      error: null,
      isLoading: true,
    });

  const [regionalAttempt, setRegionalAttempt] =
    useState(0);

  const [productAttempt, setProductAttempt] =
    useState(0);

  useEffect(() => {
    let cancelled = false;

    async function loadRegionalRevenue() {
      try {
        const response =
          await api.getRevenueByRegion(datasetId);

        if (!cancelled) {
          setRegional({
            data: response.revenue_by_region,
            error: null,
            isLoading: false,
          });
        }
      } catch (error) {
        if (!cancelled) {
          setRegional({
            data: null,

            error:
              error instanceof Error
                ? error.message
                : "Unable to load regional revenue.",

            isLoading: false,
          });
        }
      }
    }

    void loadRegionalRevenue();

    return () => {
      cancelled = true;
    };
  }, [datasetId, regionalAttempt]);

  useEffect(() => {
    let cancelled = false;

    async function loadProductRevenue() {
      try {
        const response =
          await api.getRevenueByProduct(datasetId);

        if (!cancelled) {
          setProducts({
            data: response.revenue_by_product,
            error: null,
            isLoading: false,
          });
        }
      } catch (error) {
        if (!cancelled) {
          setProducts({
            data: null,

            error:
              error instanceof Error
                ? error.message
                : "Unable to load product revenue.",

            isLoading: false,
          });
        }
      }
    }

    void loadProductRevenue();

    return () => {
      cancelled = true;
    };
  }, [datasetId, productAttempt]);

  function retryRegional() {
    setRegional({
      data: null,
      error: null,
      isLoading: true,
    });

    setRegionalAttempt(
      (attempt) => attempt + 1
    );
  }

  function retryProducts() {
    setProducts({
      data: null,
      error: null,
      isLoading: true,
    });

    setProductAttempt(
      (attempt) => attempt + 1
    );
  }

  const regionalData = regional.data ?? [];
  const productData = products.data ?? [];

  const regionalChartData: Data[] = [
    {
      type: "bar",

      x: regionalData.map(
        (item) => item.region
      ),

      y: regionalData.map(
        (item) => item.total_revenue
      ),

      marker: {
        color: "#2563eb",
      },

      hovertemplate:
        "<b>%{x}</b><br>" +
        "Revenue: %{y:,.2f}" +
        "<extra></extra>",
    },
  ];

  const productChartData: Data[] = [
    {
      type: "bar",

      orientation: "h",

      x: productData.map(
        (item) => item.total_revenue
      ),

      y: productData.map(
        (item) => item.product
      ),

      marker: {
        color: "#0d9488",
      },

      hovertemplate:
        "<b>%{y}</b><br>" +
        "Revenue: %{x:,.2f}" +
        "<extra></extra>",
    },
  ];

  return (
    <div className="grid gap-4 xl:grid-cols-2">
      <ChartPanel
        title="Revenue by region"
        description="Compare business revenue across geographical regions."
        isLoading={regional.isLoading}
        error={regional.error}
        isEmpty={regionalData.length === 0}
        onRetry={retryRegional}
        data={regionalChartData}
        filename="revenue-by-region"
        layout={{
          xaxis: {
            title: {
              text: "Region",
            },
            automargin: true,
            type: "category",
          },

          yaxis: {
            title: {
              text: "Revenue",
            },
            tickformat: ",.0f",
            gridcolor: "#e2e8f0",
            automargin: true,
          },

          showlegend: false,

          margin: {
            l: 80,
            r: 20,
            t: 35,
            b: 80,
          },
        }}
      />

      <ChartPanel
        title="Revenue by product"
        description="Identify the products generating the most revenue."
        isLoading={products.isLoading}
        error={products.error}
        isEmpty={productData.length === 0}
        onRetry={retryProducts}
        data={productChartData}
        filename="revenue-by-product"
        layout={{
          xaxis: {
            title: {
              text: "Revenue",
            },
            tickformat: ",.0f",
            gridcolor: "#e2e8f0",
            automargin: true,
          },

          yaxis: {
            type: "category",
            autorange: "reversed",
            automargin: true,
          },

          showlegend: false,

          margin: {
            l: 110,
            r: 20,
            t: 35,
            b: 60,
          },
        }}
      />
    </div>
  );
}

export function RevenueCharts() {
  const {
    activeDataset,
    isRestoring,
  } = useDataset();

  if (isRestoring) {
    return (
      <div
        role="status"
        className="rounded-xl border border-slate-200 bg-white p-6 text-sm text-slate-500"
      >
        Restoring analytical workspace...
      </div>
    );
  }

  if (!activeDataset) {
    return (
      <div className="grid gap-4 xl:grid-cols-2">
        {[
          "Revenue by region",
          "Revenue by product",
        ].map((title) => (
          <section
            key={title}
            className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm"
          >
            <h2 className="font-semibold">
              {title}
            </h2>

            <div className="flex h-48 flex-col items-center justify-center text-center">
              <ChartColumn className="mb-3 size-10 text-slate-300" />

              <p className="text-sm text-slate-500">
                Upload a compatible sales dataset
                to display this chart.
              </p>
            </div>
          </section>
        ))}
      </div>
    );
  }

  return (
    <RevenueChartsContent
      key={activeDataset.dataset_id}
      datasetId={activeDataset.dataset_id}
    />
  );
}
