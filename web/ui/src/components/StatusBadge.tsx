import { AlertTriangle, CheckCircle2, CircleDashed, Info, XCircle } from "lucide-react";
import type { ComponentType } from "react";
import { cn } from "../lib/cn";

export type Status = "pass" | "fail" | "warning" | "pending" | "info";

const STYLE: Record<Status, { icon: ComponentType<{ className?: string; "aria-hidden"?: boolean }>; cls: string; label: string }> = {
  pass: { icon: CheckCircle2, cls: "text-success border-success", label: "Pass" },
  fail: { icon: XCircle, cls: "text-danger border-danger", label: "Fail" },
  warning: { icon: AlertTriangle, cls: "text-warning border-warning", label: "Needs review" },
  pending: { icon: CircleDashed, cls: "text-ink-muted border-border", label: "Pending" },
  info: { icon: Info, cls: "text-primary border-primary", label: "Info" },
};

export interface StatusBadgeProps {
  status: Status;
  /** Overrides the default label; the text is always shown (status is never colour alone). */
  label?: string;
}

export function StatusBadge({ status, label }: StatusBadgeProps) {
  const s = STYLE[status];
  const Icon = s.icon;
  return (
    <span
      data-status={status}
      className={cn("inline-flex items-center gap-1 rounded-control border px-1.5 py-0.5 text-xs font-medium", s.cls)}
    >
      <Icon className="size-3.5" aria-hidden />
      {label ?? s.label}
    </span>
  );
}
