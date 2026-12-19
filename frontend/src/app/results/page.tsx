import type { Metadata } from "next";

import {
  ResultsWorkspace,
} from "@/components/results/results-workspace";

export const metadata: Metadata = {
  title: "Query Results",
};

export default function ResultsPage() {
  return (
    <div className="space-y-6">
      <header>
        <p className="text-sm font-medium text-blue-600">
          Analytical transparency
        </p>

        <h1 className="mt-1 text-3xl font-bold tracking-tight">
          Query Results
        </h1>

        <p className="mt-2 text-sm leading-6 text-slate-500">
          Inspect generated SQL, database results,
          AI explanations and execution statistics
          from your latest successful analysis.
        </p>
      </header>

      <ResultsWorkspace />
    </div>
  );
}
