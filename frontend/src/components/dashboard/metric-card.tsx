import type { ReactNode } from "react";

import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

interface MetricCardProps {
  title: string;
  value?: string | number;
  description?: string;
  icon: ReactNode;
}

export function MetricCard({
  title,
  value,
  description = "Awaiting dataset",
  icon,
}: MetricCardProps) {
  return (
    <Card className="gap-3 border-slate-200 bg-white py-5 shadow-sm">
      <CardHeader className="flex flex-row items-center justify-between gap-3">
        <CardTitle className="text-sm font-medium text-slate-600">
          {title}
        </CardTitle>

        <div className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-blue-50 text-blue-600">
          {icon}
        </div>
      </CardHeader>

      <CardContent>
        <p className="text-2xl font-bold tracking-tight text-slate-900">
          {value ?? "—"}
        </p>

        <p className="mt-2 text-xs text-slate-500">
          {description}
        </p>
      </CardContent>
    </Card>
  );
}
