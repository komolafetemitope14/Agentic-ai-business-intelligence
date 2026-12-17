"use client";

import Link from "next/link";

import {
  AlertTriangle,
  RefreshCw,
  LayoutDashboard,
} from "lucide-react";

interface ErrorPageProps {
  error: Error & {
    digest?: string;
  };
  reset: () => void;
}

export default function ErrorPage({
  error,
  reset,
}: ErrorPageProps) {
  return (
    <section
      role="alert"
      className="rounded-xl border border-slate-200 bg-white p-10 text-center"
    >
      <div className="mx-auto mb-5 flex size-16 items-center justify-center rounded-full bg-red-50">
        <AlertTriangle className="size-8 text-red-600" />
      </div>

      <h1 className="text-2xl font-bold text-slate-900">
        Something went wrong
      </h1>

      <p className="mx-auto mt-3 max-w-lg text-sm leading-6 text-slate-600">
        An unexpected error occurred while displaying
        this page. Try loading the page again or return
        to your business dashboard.
      </p>

      {error.digest && (
        <p className="mt-3 text-xs text-slate-500">
          Error reference: {error.digest}
        </p>
      )}

      <div className="mt-6 flex flex-wrap justify-center gap-3">
        <button
          type="button"
          onClick={reset}
          className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-5 py-3 text-sm font-semibold text-white hover:bg-blue-700"
        >
          <RefreshCw className="size-4" />

          Try again
        </button>

        <Link
          href="/"
          className="inline-flex items-center gap-2 rounded-lg border border-slate-300 px-5 py-3 text-sm font-semibold text-slate-700 hover:bg-slate-50"
        >
          <LayoutDashboard className="size-4" />

          Return to dashboard
        </Link>
      </div>
    </section>
  );
}
