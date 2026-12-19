import type { ReactNode } from "react";

import { Sidebar } from "@/components/layout/sidebar";

import {
  BackendStatusIndicator,
} from "@/components/layout/backend-status";

import {
  AccountControls,
} from "@/context/session-context";

interface AppShellProps {
  children: ReactNode;
}

export function AppShell({
  children,
}: AppShellProps) {
  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 md:flex">
      <Sidebar />

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex min-h-16 flex-wrap items-center justify-between gap-4 border-b border-slate-200 bg-white px-5 py-3 md:px-8">
          <div>
            <p className="text-sm font-semibold text-slate-900">
              Business Intelligence Platform
            </p>

            <p className="text-xs text-slate-500">
              Data analytics and AI insights
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-4">
            <BackendStatusIndicator />
            <AccountControls />
          </div>
        </header>

        <main className="mx-auto w-full max-w-[1600px] flex-1 p-5 md:p-8">
          {children}
        </main>

        <footer className="border-t border-slate-200 px-5 py-4 text-xs text-slate-500 md:px-8">
          Agentic AI Business Intelligence Platform
          {" · "}
          Local development
        </footer>
      </div>
    </div>
  );
}
