import { AlertOctagon, Inbox } from "lucide-react";
import type { ReactNode } from "react";
import { Button } from "./Button";

export interface EmptyStateProps {
  title: string;
  /** What will appear here once there is data. */
  description: string;
  action?: ReactNode;
}

export function EmptyState({ title, description, action }: EmptyStateProps) {
  return (
    <div className="flex flex-col items-center gap-2 rounded-panel border border-dashed border-border p-8 text-center">
      <Inbox className="size-6 text-ink-muted" aria-hidden />
      <h2 className="text-base font-semibold text-ink">{title}</h2>
      <p className="max-w-md text-ink-muted">{description}</p>
      {action}
    </div>
  );
}

export interface ErrorStateProps {
  /** Plain-language message: never a stack trace. */
  message: string;
  /** What the user can do about it. */
  hint?: string;
  requestId?: string;
  onRetry?: () => void;
}

export function ErrorState({ message, hint, requestId, onRetry }: ErrorStateProps) {
  return (
    <div role="alert" className="flex flex-col gap-2 rounded-panel border border-danger p-4">
      <p className="flex items-center gap-2 font-semibold text-danger">
        <AlertOctagon className="size-4" aria-hidden />
        {message}
      </p>
      {hint && <p className="text-ink">{hint}</p>}
      {requestId && (
        <p className="text-xs text-ink-muted">
          Request ID: <code>{requestId}</code>
        </p>
      )}
      {onRetry && (
        <div>
          <Button onClick={onRetry}>Try again</Button>
        </div>
      )}
    </div>
  );
}

export interface SkeletonProps {
  className?: string;
  /** Screen-reader text for the loading region. */
  label?: string;
}

export function Skeleton({ className = "h-4 w-full", label = "Loading" }: SkeletonProps) {
  return (
    <div role="status" aria-label={label} className={`animate-pulse rounded-control bg-surface-alt ${className}`} />
  );
}
