"use client";

import {
  createContext,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";

import {
  DatasetProvider,
} from "@/context/dataset-context";

import {
  AnalysisProvider,
} from "@/context/analysis-context";

interface SessionInformation {
  mode: "disabled" | "auth0";
  storageKey: string;
  displayName?: string;
  expiresInMs?: number;
}

type WorkspaceState =
  | { status: "loading" }
  | { status: "expired" }
  | { status: "unavailable" }
  | {
      status: "ready";
      session: SessionInformation;
    };

interface SessionContextValue {
  session: SessionInformation;
  logout: () => void;
}

const SessionContext =
  createContext<SessionContextValue | null>(null);

export function SessionWorkspace({
  children,
}: {
  children: ReactNode;
}) {
  const [state, setState] =
    useState<WorkspaceState>({
      status: "loading",
    });

  useEffect(() => {
    let cancelled = false;
    let requestSequence = 0;

    let expiryTimer:
      ReturnType<typeof setTimeout> | undefined;

    async function checkSession() {
      const sequence = ++requestSequence;

      try {
        const response = await fetch(
          "/api/session",
          {
            cache: "no-store",
            signal: AbortSignal.timeout(15000),
          }
        );

        if (
          cancelled ||
          sequence !== requestSequence
        ) {
          return;
        }

        if (response.status === 401) {
          setState({ status: "expired" });
          return;
        }

        if (!response.ok) {
          throw new Error("Session check failed.");
        }

        const session =
          await response.json() as SessionInformation;

        if (
          cancelled ||
          sequence !== requestSequence
        ) {
          return;
        }

        if (
          !session ||
          !["auth0", "disabled"].includes(session.mode) ||
          typeof session.storageKey !== "string"
        ) {
          throw new Error("Invalid session metadata.");
        }

        clearTimeout(expiryTimer);

        if (session.mode === "auth0") {
          const remaining = session.expiresInMs;

          if (
            typeof remaining !== "number" ||
            !Number.isFinite(remaining) ||
            remaining <= 0
          ) {
            setState({ status: "expired" });
            return;
          }

          expiryTimer = setTimeout(() => {
            if (!cancelled) {
              setState({ status: "expired" });
            }
          }, remaining);
        }

        setState({
          status: "ready",
          session,
        });
      } catch {
        if (
          !cancelled &&
          sequence === requestSequence
        ) {
          setState({ status: "unavailable" });
        }
      }
    }

    function handleFocus() {
      void checkSession();
    }

    function handlePageShow(event: PageTransitionEvent) {
      if (event.persisted) {
        window.location.reload();
      }
    }

    void checkSession();

    const interval = setInterval(
      () => void checkSession(),
      30000
    );

    window.addEventListener("focus", handleFocus);

    window.addEventListener(
      "pageshow",
      handlePageShow
    );

    return () => {
      cancelled = true;

      clearInterval(interval);
      clearTimeout(expiryTimer);

      window.removeEventListener(
        "focus",
        handleFocus
      );

      window.removeEventListener(
        "pageshow",
        handlePageShow
      );
    };
  }, []);

  if (state.status !== "ready") {
    return (
      <main className="flex min-h-screen items-center justify-center bg-slate-50 px-6">
        <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-8 text-center shadow-sm">
          <h1 className="text-xl font-semibold text-slate-900">
            Agentic BI
          </h1>

          {state.status === "loading" && (
            <p className="mt-4 text-sm text-slate-600">
              Verifying your session...
            </p>
          )}

          {state.status === "expired" && (
            <>
              <p className="mt-4 text-sm text-slate-600">
                Your session has expired.
                Please sign in again.
              </p>

              <a
                href="/auth/login?prompt=login"
                className="mt-5 inline-flex rounded-md bg-slate-900 px-4 py-2 text-sm font-medium text-white"
              >
                Sign in again
              </a>
            </>
          )}

          {state.status === "unavailable" && (
            <>
              <p className="mt-4 text-sm text-slate-600">
                Unable to verify your session.
                Please try again.
              </p>

              <button
                type="button"
                onClick={() => window.location.reload()}
                className="mt-5 rounded-md bg-slate-900 px-4 py-2 text-sm text-white"
              >
                Try again
              </button>
            </>
          )}
        </div>
      </main>
    );
  }

  const session = state.session;

  function logout() {
    try {
      sessionStorage.removeItem(
        session.storageKey
      );
    } catch {
      // Browser storage may be unavailable.
    }

    setState({ status: "expired" });

    window.location.assign("/auth/logout");
  }

  return (
    <SessionContext.Provider
      value={{ session, logout }}
    >
      <DatasetProvider
        key={session.storageKey}
        storageKey={session.storageKey}
      >
        <AnalysisProvider>
          {children}
        </AnalysisProvider>
      </DatasetProvider>
    </SessionContext.Provider>
  );
}

export function AccountControls() {
  const context = useContext(SessionContext);

  if (
    !context ||
    context.session.mode === "disabled"
  ) {
    return null;
  }

  return (
    <div className="flex items-center gap-3 border-l border-slate-200 pl-4">
      <div className="max-w-48">
        <p className="truncate text-sm font-medium text-slate-900">
          {context.session.displayName}
        </p>

        <p className="text-xs text-slate-500">
          Authenticated user
        </p>
      </div>

      <button
        type="button"
        onClick={context.logout}
        className="rounded-md border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-100"
      >
        Sign out
      </button>
    </div>
  );
}
