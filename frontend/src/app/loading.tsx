import { Loader2 } from "lucide-react";

export default function LoadingPage() {
  return (
    <div
      role="status"
      aria-label="Loading analytical workspace"
      aria-busy="true"
      className="space-y-6"
    >
      <div className="flex items-center gap-3 text-sm text-slate-500">
        <Loader2 className="size-5 animate-spin text-blue-600" />

        Loading analytical workspace...
      </div>

      <div
        aria-hidden="true"
        className="animate-pulse space-y-4"
      >
        <div className="h-4 w-40 rounded bg-slate-200" />

        <div className="h-8 w-64 max-w-full rounded bg-slate-200" />

        <div className="h-4 w-96 max-w-full rounded bg-slate-200" />

        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {Array.from({ length: 6 }).map(
            (_, index) => (
              <div
                key={index}
                className="rounded-xl border border-slate-200 bg-white p-5"
              >
                <div className="h-4 w-24 rounded bg-slate-200" />

                <div className="mt-5 h-8 w-32 rounded bg-slate-200" />

                <div className="mt-4 h-3 w-40 max-w-full rounded bg-slate-100" />
              </div>
            )
          )}
        </div>

        <div className="grid gap-4 xl:grid-cols-2">
          {Array.from({ length: 2 }).map(
            (_, index) => (
              <div
                key={index}
                className="rounded-xl border border-slate-200 bg-white p-6"
              >
                <div className="h-5 w-40 rounded bg-slate-200" />

                <div className="mt-6 h-64 rounded-lg bg-slate-100" />
              </div>
            )
          )}
        </div>
      </div>
    </div>
  );
}
