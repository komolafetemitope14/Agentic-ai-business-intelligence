import type { Metadata } from "next";

import {
  DatasetUpload,
} from "@/components/datasets/dataset-upload";

import {
  DatasetSummary,
} from "@/components/datasets/dataset-summary";

import {
  DatasetPreview,
} from "@/components/datasets/dataset-preview";

export const metadata: Metadata = {
  title: "Datasets",
};

export default function DatasetsPage() {
  return (
    <div className="space-y-6">
      <div>
        <p className="text-sm font-medium text-blue-600">
          Data management
        </p>

        <h1 className="mt-1 text-3xl font-bold tracking-tight text-slate-900">
          Datasets
        </h1>

        <p className="mt-2 text-sm text-slate-500">
          Upload, inspect and prepare your business
          data for analytics and AI-powered insights.
        </p>
      </div>

      <DatasetUpload />

      <DatasetSummary />

      <DatasetPreview />
    </div>
  );
}
