/** Minimal API client: bearer token from sessionStorage, RFC 9457 problem+json errors. */

export type Split = "dev" | "test" | "heldout";
export type LabelStatus = "draft" | "approved" | "rejected" | "stale";

export interface DecisionRecord {
  decision: "approved" | "rejected";
  gold_sha256: string;
  decided_by: string;
  decided_at: string;
  note: string | null;
}

export interface LabelSummary {
  template_id: string;
  family: string;
  format: string;
  structure: string;
  split: Split;
  columns: number;
  derived: number;
  gold_sha256: string;
  status: LabelStatus;
  decision: DecisionRecord | null;
}

export interface GoldColumn {
  column: string;
  bt: string;
  level: string;
  kind: string;
  transform?: Record<string, unknown>;
}

export interface TermInfo {
  name: string;
  mandatory: boolean;
  critical: boolean;
}

export interface LabelDetail extends LabelSummary {
  gold: {
    parse: Record<string, unknown>;
    columns: GoldColumn[];
    derived: { bt: string; rule: string }[];
  } & Record<string, unknown>;
  terms: Record<string, TermInfo>;
  examples: Record<string, string[]>;
}

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
    readonly requestId?: string,
  ) {
    super(message);
  }
}

const TOKEN_KEY = "onboarding.token";

export const tokenStore = {
  get: (): string | null => sessionStorage.getItem(TOKEN_KEY),
  set: (token: string) => sessionStorage.setItem(TOKEN_KEY, token),
  clear: () => sessionStorage.removeItem(TOKEN_KEY),
};

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  headers.set("accept", "application/json");
  const token = tokenStore.get();
  if (token) headers.set("authorization", `Bearer ${token}`);
  if (init.body) headers.set("content-type", "application/json");
  const res = await fetch(path, { ...init, headers, credentials: "same-origin" });
  if (!res.ok) {
    let detail = res.statusText || `HTTP ${res.status}`;
    let requestId: string | undefined;
    try {
      const problem = (await res.json()) as { detail?: string; title?: string; request_id?: string };
      detail = problem.detail ?? problem.title ?? detail;
      requestId = problem.request_id;
    } catch {
      /* not JSON */
    }
    throw new ApiError(res.status, detail, requestId ?? res.headers.get("x-request-id") ?? undefined);
  }
  return (await res.json()) as T;
}

export const api = {
  listLabels: () => request<LabelSummary[]>("/api/v1/eval/labels"),
  getLabel: (id: string) => request<LabelDetail>(`/api/v1/eval/labels/${encodeURIComponent(id)}`),
  decide: (id: string, body: { decision: "approved" | "rejected"; gold_sha256: string; note?: string }) =>
    request<LabelSummary>(`/api/v1/eval/labels/${encodeURIComponent(id)}/decision`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
};

export interface Me {
  subject: string;
  kind: "user" | "token" | "anonymous";
  role: string | null;
  scopes: string[];
}

export const whoami = () => request<Me>("/api/v1/me");

const APPROVER_RANK = 40;
const RANK: Record<string, number> = { viewer: 10, builder: 20, reviewer: 30, approver: 40, admin: 50 };

/** Mirrors the API rule: approver role, and tokens also need the `labels:decide` scope. */
export function canDecide(me: Me | null): boolean {
  if (!me?.role || (RANK[me.role] ?? 0) < APPROVER_RANK) return false;
  return me.kind !== "token" || me.scopes.includes("labels:decide");
}
