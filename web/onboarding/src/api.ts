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

// ---- onboardings, samples, profiles, drafts (P1-16) ------------------------------------

export type OnboardingStatus = "draft" | "in_review" | "approved" | "archived";
export type DocType = "invoice" | "credit_note";

export interface Onboarding {
  id: string;
  partner_name: string;
  country: string;
  doc_types: DocType[];
  status: OnboardingStatus;
  owner_id: string;
  notes: string | null;
  created_at: string;
  updated_at: string;
  row_version: number;
}

export interface Page<T> {
  items: T[];
  next_cursor: string | null;
}

export interface SampleFile {
  id: string;
  onboarding_id: string;
  filename: string;
  kind: "csv" | "xlsx" | "xml" | "json";
  media_type: string;
  size_bytes: number;
  sha256: string;
  encoding: string | null;
  delimiter: string | null;
  sheet: string | null;
  columns: number;
  is_reference: boolean;
  uploaded_by: string;
  created_at: string;
}

export type Level = "header" | "line" | "unknown";
export type Structure = "flat" | "records" | "wide" | "nested";

export interface ColumnProfile {
  name: string;
  kind: string;
  format: Record<string, string>;
  null_rate: number;
  distinct_count: number;
  examples: string[];
  level: Level;
  level_confidence: number;
}

export interface FileProfile {
  profiler_version: string;
  structure: Structure;
  structure_confidence: number;
  invoice_key: string | null;
  record_type_column: string | null;
  header_record_value: string | null;
  rows: number;
  invoices: number | null;
  columns: ColumnProfile[];
}

export interface ProfileOut {
  sample_file_id: string;
  profile: FileProfile;
  corrected_by: string | null;
  corrected_at: string | null;
  row_version: number;
}

export interface StructureCorrection {
  structure: Structure;
  invoice_key?: string | null;
  record_type_column?: string | null;
  header_record_value?: string | null;
  levels?: Record<string, "header" | "line">;
}

export interface JobAccepted {
  job_id: string;
  status: string;
  status_url: string;
}

export interface Job {
  id: string;
  kind: "conversion" | "draft";
  status: string;
  stage: string | null;
  done: boolean;
  result_url: string;
  error: string | null;
  summary: Record<string, unknown> | null;
}

export interface NewOnboarding {
  partner_name: string;
  country: string;
  doc_types: DocType[];
  notes?: string;
}

/** Upload limit enforced by the API (PRD E2-S1); checked here first for a clear message. */
export const MAX_UPLOAD_BYTES = 10 * 1024 * 1024;
export const ACCEPTED_EXTENSIONS = [".csv", ".xlsx", ".xml", ".json"];

const enc = encodeURIComponent;

export const onboardingApi = {
  list: (params: { status?: OnboardingStatus; q?: string } = {}) => {
    const qs = new URLSearchParams();
    if (params.status) qs.set("status", params.status);
    if (params.q?.trim()) qs.set("q", params.q.trim());
    const tail = qs.toString();
    return request<Page<Onboarding>>(`/api/v1/onboardings${tail ? `?${tail}` : ""}`);
  },
  get: (id: string) => request<Onboarding>(`/api/v1/onboardings/${enc(id)}`),
  create: (body: NewOnboarding) =>
    request<Onboarding>("/api/v1/onboardings", { method: "POST", body: JSON.stringify(body) }),
  archive: (id: string) => request<Onboarding>(`/api/v1/onboardings/${enc(id)}:archive`, { method: "POST" }),
  files: (id: string) => request<SampleFile[]>(`/api/v1/onboardings/${enc(id)}/files`),
  profile: (fileId: string) => request<ProfileOut>(`/api/v1/files/${enc(fileId)}/profile`),
  correct: (fileId: string, body: StructureCorrection, version: number) =>
    request<ProfileOut>(`/api/v1/files/${enc(fileId)}/profile/structure`, {
      method: "PATCH",
      body: JSON.stringify(body),
      headers: { "if-match": `"${version}"` },
    }),
  draft: (id: string) => request<JobAccepted>(`/api/v1/onboardings/${enc(id)}/mappings:draft`, { method: "POST" }),
  job: (url: string) => request<Job>(url),
};

/** Upload one sample with progress (fetch has no upload progress, so this uses XHR). */
export function uploadSample(
  onboardingId: string,
  file: File,
  onProgress: (fraction: number) => void,
): Promise<SampleFile> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `/api/v1/onboardings/${enc(onboardingId)}/files`);
    xhr.setRequestHeader("accept", "application/json");
    const token = tokenStore.get();
    if (token) xhr.setRequestHeader("authorization", `Bearer ${token}`);
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) onProgress(e.loaded / e.total);
    };
    xhr.onerror = () => reject(new ApiError(0, "The upload did not reach the server. Check the connection and try again."));
    xhr.onload = () => {
      let body: { detail?: string; title?: string; request_id?: string } & Partial<SampleFile> = {};
      try {
        body = JSON.parse(xhr.responseText) as typeof body;
      } catch {
        /* not JSON */
      }
      if (xhr.status >= 200 && xhr.status < 300) {
        onProgress(1);
        resolve(body as SampleFile);
      } else {
        reject(new ApiError(xhr.status, body.detail ?? body.title ?? `HTTP ${xhr.status}`, body.request_id));
      }
    };
    const form = new FormData();
    form.append("file", file);
    xhr.send(form);
  });
}
