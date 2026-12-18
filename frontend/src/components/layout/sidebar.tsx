"use client";

import Link from "next/link";

import { usePathname } from "next/navigation";

import {
  ChartNoAxesCombined,
  LayoutDashboard,
  Database,
  Sparkles,
  Table2,
  Workflow,
} from "lucide-react";

import { cn } from "@/lib/utils";


const navigationItems = [
  {
    label: "Overview",
    href: "/",
    icon: LayoutDashboard,
  },
  {
    label: "Datasets",
    href: "/datasets",
    icon: Database,
  },
  {
    label: "AI Analyst",
    href: "/analyst",
    icon: Sparkles,
  },
  {
    label: "Agent Workspace",
    href: "/agent",
    icon: Workflow,
  },
  {
    label: "Query Results",
    href: "/results",
    icon: Table2,
  },
];


export function Sidebar() {
  const pathname = usePathname();

  return (
    <aside className="flex w-full flex-col border-b border-slate-200 bg-white md:sticky md:top-0 md:h-screen md:w-64 md:shrink-0 md:border-r md:border-b-0">
      <div className="flex items-center gap-3 px-5 py-6">
        <div className="flex size-10 items-center justify-center rounded-xl bg-blue-600 text-white">
          <ChartNoAxesCombined className="size-6" />
        </div>

        <div>
          <h1 className="text-lg font-bold text-slate-900">
            Agentic BI
          </h1>

          <p className="text-xs text-slate-500">
            Intelligence workspace
          </p>
        </div>
      </div>

      <div className="px-3 py-3">
        <p className="mb-3 px-3 text-xs font-semibold uppercase tracking-wider text-slate-400">
          Workspace
        </p>

        <nav
          aria-label="Main navigation"
          className="grid grid-cols-2 gap-1 md:grid-cols-1"
        >
          {navigationItems.map((item) => {
            const Icon = item.icon;

            const isActive =
              item.href === "/"
                ? pathname === "/"
                : pathname === item.href ||
                  pathname.startsWith(`${item.href}/`);

            return (
              <Link
                key={item.href}
                href={item.href}
                aria-current={
                  isActive ? "page" : undefined
                }
                className={cn(
                  "flex items-center gap-3 rounded-lg px-3 py-3 text-sm font-medium transition-colors",
                  isActive
                    ? "bg-blue-50 text-blue-700"
                    : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                )}
              >
                <Icon className="size-5 shrink-0" />

                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>
      </div>

      <div className="mt-auto hidden border-t border-slate-200 p-5 md:block">
        <p className="text-sm font-medium text-slate-700">
          Agentic AI Platform
        </p>

        <p className="mt-1 text-xs text-slate-500">
          Version 0.1.0
        </p>

        <p className="mt-3 text-xs text-slate-400">
          Developed by Temitope Komolafe
        </p>
      </div>
    </aside>
  );
}
