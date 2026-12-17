import type { Metadata } from "next";

import {
  AnalystWorkspace,
} from "@/components/analyst/analyst-workspace";

export const metadata: Metadata = {
  title: "AI Analyst",
};

export default function AnalystPage() {
  return (
    <div className="space-y-6">
      <header>
        <p className="text-sm font-medium text-blue-600">
          Artificial intelligence
        </p>

        <h1 className="mt-1 text-3xl font-bold tracking-tight">
          AI Business Analyst
        </h1>

        <p className="mt-2 text-sm leading-6 text-slate-500">
          Ask natural language questions and explore
          your business data through validated SQL
          and AI-powered analytical explanations.
        </p>
      </header>

      <AnalystWorkspace />
    </div>
  );
}
