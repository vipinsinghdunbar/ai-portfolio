import type { NavItem } from "@portfolio/ui";
import { ApiError, tokenStore, type Me } from "./api";

export type Area = "onboardings" | "labels";

export type Load<T> = { state: "loading" } | { state: "ok"; data: T } | { state: "error"; error: ApiError };

export function asApiError(e: unknown): ApiError {
  return e instanceof ApiError ? e : new ApiError(0, e instanceof Error ? e.message : String(e));
}

export function NAV(current: Area): NavItem[] {
  return [
    { label: "Onboardings", href: "#/onboardings", current: current === "onboardings" },
    { label: "Gold labels", href: "#/labels", current: current === "labels" },
  ];
}

export function UserMenu({ me, onChange }: { me: Me | null; onChange: () => void }) {
  if (!me || me.kind === "anonymous") return null;
  return (
    <span className="flex items-center gap-2">
      {me.subject} ({me.role ?? "no role"})
      {tokenStore.get() && (
        <button
          type="button"
          className="underline"
          onClick={() => {
            tokenStore.clear();
            onChange();
          }}
        >
          Forget token
        </button>
      )}
    </span>
  );
}

/** Relative time for "last activity" ("3 min ago"); absolute date after a week. */
export function relativeTime(iso: string, now: Date = new Date()): string {
  const then = new Date(iso);
  const s = Math.round((now.getTime() - then.getTime()) / 1000);
  if (s < 60) return "just now";
  if (s < 3600) return `${Math.floor(s / 60)} min ago`;
  if (s < 86400) return `${Math.floor(s / 3600)} h ago`;
  if (s < 7 * 86400) return `${Math.floor(s / 86400)} d ago`;
  return then.toISOString().slice(0, 10);
}

export function formatBytes(n: number): string {
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${Math.round(n / (1024 * 1024))} MB`;
}
