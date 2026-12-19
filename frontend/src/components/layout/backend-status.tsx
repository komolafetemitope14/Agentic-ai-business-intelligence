"use client";

import { useEffect, useState } from "react";

import { api } from "@/lib/api";

type BackendStatus = "checking" | "online" | "offline";

export function BackendStatusIndicator() {
  const [status, setStatus] =
    useState<BackendStatus>("checking");

  useEffect(() => {
    let active = true;
    let checking = false;

    async function checkHealth() {
      if (checking) {
        return;
      }

      checking = true;

      try {
        const response = await api.health();

        if (active) {
          setStatus(
            response.status === "healthy"
              ? "online"
              : "offline"
          );
        }
      } catch {
        if (active) {
          setStatus("offline");
        }
      } finally {
        checking = false;
      }
    }

    void checkHealth();

    const interval = setInterval(checkHealth, 30000);

    return () => {
      active = false;
      clearInterval(interval);
    };
  }, []);

  const configuration = {
    checking: {
      label: "Checking backend",
      color: "bg-amber-500",
    },
    online: {
      label: "Backend online",
      color: "bg-emerald-500",
    },
    offline: {
      label: "Backend unavailable",
      color: "bg-red-500",
    },
  };

  const current = configuration[status];

  return (
    <div
      role="status"
      className="flex items-center gap-2 rounded-full border border-slate-200 bg-slate-50 px-3 py-1.5"
    >
      <span
        aria-hidden="true"
        className={`size-2 rounded-full ${current.color}`}
      />

      <span className="text-xs font-medium text-slate-600">
        {current.label}
      </span>
    </div>
  );
}
