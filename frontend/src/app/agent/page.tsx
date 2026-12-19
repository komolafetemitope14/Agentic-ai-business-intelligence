import type { Metadata } from "next";

import {
  AgentWorkspace,
} from "@/components/agent/agent-workspace";


export const metadata: Metadata = {
  title: "Agent Workspace",
  description:
    "Execute multi-step business intelligence workflows using LangGraph and MCP.",
};


export default function AgentPage() {
  return (
    <div className="space-y-6">
      <div>
        <p className="text-sm font-medium text-blue-600">
          Agentic intelligence
        </p>

        <h1 className="mt-2 text-3xl font-bold text-slate-900">
          Agent Workspace
        </h1>

        <p className="mt-2 max-w-3xl text-sm leading-relaxed text-slate-600">
          Define a business objective, generate an
          analytical execution plan, invoke validated
          tools and produce an evidence-linked
          management report.
        </p>
      </div>

      <AgentWorkspace />
    </div>
  );
}
