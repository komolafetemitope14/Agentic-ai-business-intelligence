import type { Metadata } from "next";
import type { ReactNode } from "react";

import { AppShell } from "@/components/layout/app-shell";

import {
  DatasetProvider,
} from "@/context/dataset-context";

import {
  AnalysisProvider,
} from "@/context/analysis-context";

import "./globals.css";

export const metadata: Metadata = {
  title: {
    default:
      "Agentic BI | Business Intelligence Platform",
    template: "%s | Agentic BI",
  },

  description:
    "AI-powered business intelligence platform for data analytics, interactive dashboards and natural language business questions.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: ReactNode;
}>) {
  return (
    <html
      lang="en"
      className="h-full antialiased"
      style={{
        fontFamily:
          "Arial, Helvetica, sans-serif",
      }}
    >
      <body className="min-h-full">
        <DatasetProvider>
          <AnalysisProvider>
            <AppShell>
              {children}
            </AppShell>
          </AnalysisProvider>
        </DatasetProvider>
      </body>
    </html>
  );
}
