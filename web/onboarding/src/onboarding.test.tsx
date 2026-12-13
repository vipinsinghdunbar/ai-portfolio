/** P1-16 onboarding screens (S1-S3) against a mocked API (fetch and XHR stubs). */
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import axe from "axe-core";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Me, Onboarding, ProfileOut, SampleFile } from "./api";
import { App } from "./App";
import { parseOnboardingRoute } from "./OnboardingApp";
import { rejectReason, structureSummary } from "./pages/SamplesStep";
import { canWrite } from "./roles";
import { relativeTime } from "./shell";

const BUILDER: Me = { subject: "sofie", kind: "user", role: "builder", scopes: [] };
const VIEWER: Me = { subject: "vera", kind: "user", role: "viewer", scopes: [] };

const ONB: Onboarding = {
  id: "01ONB",
  partner_name: "SYNTHETIC Copper ApS",
  country: "DK",
  doc_types: ["invoice", "credit_note"],
  status: "draft",
  owner_id: "sofie",
  notes: null,
  created_at: "2026-12-13T09:00:00Z",
  updated_at: "2026-12-13T09:00:00Z",
  row_version: 1,
};

const FILE: SampleFile = {
  id: "01FILE",
  onboarding_id: "01ONB",
  filename: "export.csv",
  kind: "csv",
  media_type: "text/csv",
  size_bytes: 2048,
  sha256: "b".repeat(64),
  encoding: "utf-8",
  delimiter: "semicolon",
  sheet: null,
  columns: 2,
  is_reference: false,
  uploaded_by: "sofie",
  created_at: "2026-12-13T09:01:00Z",
};

const profile = (corrected: string | null, version = 1): ProfileOut => ({
  sample_file_id: "01FILE",
  corrected_by: corrected,
  corrected_at: corrected ? "2026-12-13T09:02:00Z" : null,
  row_version: version,
  profile: {
    profiler_version: "1.0.0",
    structure: "flat",
    structure_confidence: 0.9,
    invoice_key: "Fakturanr",
    record_type_column: null,
    header_record_value: null,
    rows: 12,
    invoices: 4,
    columns: [
      { name: "Fakturanr", kind: "identifier", format: {}, null_rate: 0, distinct_count: 4, examples: ["F-1", "F-2"], level: "header", level_confidence: 1 },
      { name: "Beløb", kind: "decimal", format: { decimal: ",", thousands: "." }, null_rate: 0.1, distinct_count: 11, examples: ["1.234,50"], level: "line", level_confidence: 0.8 },
    ],
  },
});

type Reply = { status: number; body: unknown };
type Handler = (url: string, init: RequestInit) => Reply | undefined;
let routes: Handler;
let calls: { url: string; init: RequestInit }[];

function json(status: number, body: unknown): Response {
  if (status === 204) return new Response(null, { status });
  return new Response(JSON.stringify(body), { status, headers: { "content-type": status >= 400 ? "application/problem+json" : "application/json" } });
}

function backend(me: Me | null, extra: Handler = () => undefined): Handler {
  let current = profile(null);
  return (url, init) => {
    const special = extra(url, init);
    if (special) return special;
    const method = init.method ?? "GET";
    if (url === "/api/v1/me") return me ? { status: 200, body: me } : { status: 401, body: { detail: "sign in" } };
    if (url.startsWith("/api/v1/onboardings?") || url === "/api/v1/onboardings") {
      if (method === "POST") return { status: 201, body: { ...ONB, ...JSON.parse(String(init.body)), id: "01NEW" } };
      return { status: 200, body: { items: [ONB], next_cursor: null } };
    }
    if (url === "/api/v1/onboardings/01ONB:archive") return { status: 200, body: { ...ONB, status: "archived" } };
    if (url === "/api/v1/onboardings/01ONB") return { status: 200, body: ONB };
    if (url === "/api/v1/onboardings/01ONB/files") return { status: 200, body: [FILE] };
    if (url === "/api/v1/files/01FILE/profile") return { status: 200, body: current };
    if (url === "/api/v1/files/01FILE/profile/structure") {
      current = { ...profile("sofie", current.row_version + 1) };
      return { status: 200, body: current };
    }
    if (url === "/api/v1/onboardings/01ONB/mappings:draft")
      return { status: 202, body: { job_id: "01JOB", status: "queued", status_url: "/api/v1/jobs/01JOB" } };
    if (url === "/api/v1/jobs/01JOB")
      return {
        status: 200,
        body: { id: "01JOB", kind: "draft", status: "succeeded", stage: "done", done: true, result_url: "/api/v1/draft-runs/01JOB", error: null, summary: { mapping_id: "01MAP", origin: "baseline", fallback_reason: "ReplayMiss: no recording" } },
      };
    return { status: 404, body: { detail: `no route ${method} ${url}` } };
  };
}

async function noSeriousViolations(el: Element) {
  const result = await axe.run(el, { rules: { "color-contrast": { enabled: false } } });
  return result.violations.filter((v) => v.impact === "serious" || v.impact === "critical").map((v) => v.id);
}

beforeEach(() => {
  calls = [];
  sessionStorage.clear();
  window.location.hash = "";
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init: RequestInit = {}) => {
      calls.push({ url, init });
      const reply = routes(url, init) ?? { status: 500, body: {} };
      return json(reply.status, reply.body);
    }),
  );
});

afterEach(() => vi.unstubAllGlobals());

describe("helpers", () => {
  it("parses onboarding routes", () => {
    expect(parseOnboardingRoute("")).toEqual({ page: "list" });
    expect(parseOnboardingRoute("#/onboardings")).toEqual({ page: "list" });
    expect(parseOnboardingRoute("#/onboardings/01ONB")).toEqual({ page: "workspace", id: "01ONB" });
  });

  it("checks write access like the API", () => {
    expect(canWrite(VIEWER)).toBe(false);
    expect(canWrite(BUILDER)).toBe(true);
    expect(canWrite({ ...BUILDER, kind: "token" })).toBe(false);
    expect(canWrite({ ...BUILDER, kind: "token", scopes: ["onboardings:write"] })).toBe(true);
  });

  it("explains rejected files before uploading", () => {
    const big = new File(["x"], "big.csv");
    Object.defineProperty(big, "size", { value: 14 * 1024 * 1024 });
    expect(rejectReason(big)).toBe("big.csv: file is 14 MB; the limit is 10 MB.");
    expect(rejectReason(new File(["x"], "invoice.pdf"))).toMatch(/only CSV, XLSX, XML and JSON/);
    expect(rejectReason(new File(["x"], "ok.XLSX"))).toBeNull();
  });

  it("summarises the structure in a sentence", () => {
    expect(structureSummary(profile(null).profile)).toBe(
      "We think each invoice is identified by Fakturanr and has about 3 lines on average. 4 invoices in 12 rows.",
    );
    expect(relativeTime("2026-12-13T09:00:00Z", new Date("2026-12-13T09:05:00Z"))).toBe("5 min ago");
  });
});

describe("S1 onboardings list", () => {
  it("lists onboardings with status text and actions", async () => {
    routes = backend(BUILDER);
    const { baseElement } = render(<App />);
    const table = await screen.findByRole("table", { name: /onboardings \(1\)/i });
    expect(within(table).getByRole("link", { name: ONB.partner_name })).toHaveAttribute("href", "#/onboardings/01ONB");
    expect(within(table).getByText("Draft")).toBeInTheDocument();
    expect(within(table).getByText("Invoice, Credit note")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "New onboarding" })).toBeInTheDocument();
    expect(await noSeriousViolations(baseElement)).toEqual([]);
  });

  it("shows the empty state with the create action", async () => {
    routes = backend(BUILDER, (url) => (url.startsWith("/api/v1/onboardings") ? { status: 200, body: { items: [], next_cursor: null } } : undefined));
    render(<App />);
    expect(await screen.findByText("No onboardings yet. Create one to upload a partner's sample export.")).toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: "New onboarding" }).length).toBeGreaterThan(0);
  });

  it("shows a loading state, then errors with the request id and retry", async () => {
    let fail = true;
    routes = backend(BUILDER, (url) =>
      url.startsWith("/api/v1/onboardings") && fail ? { status: 500, body: { detail: "database down", request_id: "01REQ" } } : undefined,
    );
    render(<App />);
    expect(screen.getByRole("status", { name: "Loading onboardings" })).toBeInTheDocument();
    expect(await screen.findByText("database down")).toBeInTheDocument();
    expect(screen.getByText(/01REQ/)).toBeInTheDocument();
    fail = false;
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByRole("table", { name: /onboardings/i })).toBeInTheDocument();
  });

  it("filters by status and searches by partner", async () => {
    routes = backend(BUILDER);
    render(<App />);
    await screen.findByRole("table", { name: /onboardings/i });
    await userEvent.selectOptions(screen.getByLabelText("Status"), "archived");
    await waitFor(() => expect(calls.some((c) => c.url === "/api/v1/onboardings?status=archived")).toBe(true));
    await userEvent.type(screen.getByLabelText("Search partner"), "copper");
    await userEvent.click(screen.getByRole("button", { name: "Search" }));
    await waitFor(() => expect(calls.some((c) => c.url === "/api/v1/onboardings?status=archived&q=copper")).toBe(true));
  });

  it("archives only after confirmation", async () => {
    routes = backend(BUILDER);
    render(<App />);
    await userEvent.click(await screen.findByRole("button", { name: `Archive ${ONB.partner_name}` }));
    expect(calls.some((c) => c.url.endsWith(":archive"))).toBe(false);
    await userEvent.click(within(await screen.findByRole("dialog")).getByRole("button", { name: "Archive" }));
    expect(await screen.findByText(`${ONB.partner_name} archived.`)).toBeInTheDocument();
  });

  it("hides write actions from viewers and asks for sign-in on 401", async () => {
    routes = backend(VIEWER);
    const { unmount } = render(<App />);
    await screen.findByRole("table", { name: /onboardings/i });
    expect(screen.queryByRole("button", { name: "New onboarding" })).toBeNull();
    unmount();
    routes = backend(null, (url) => (url.startsWith("/api/v1/onboardings") ? { status: 401, body: { detail: "sign in" } } : undefined));
    render(<App />);
    expect(await screen.findByText("You are not signed in.")).toBeInTheDocument();
  });
});

describe("S2 new onboarding", () => {
  it("validates, creates and opens the workspace", async () => {
    routes = backend(BUILDER);
    render(<App />);
    await userEvent.click(await screen.findByRole("button", { name: "New onboarding" }));
    const dialog = await screen.findByRole("dialog", { name: "New onboarding" });
    const submit = within(dialog).getByRole("button", { name: "Create and add samples" });
    expect(submit).toBeDisabled();
    await userEvent.type(within(dialog).getByLabelText(/partner name/i), "SYNTHETIC Nordlys A/S");
    const country = within(dialog).getByLabelText(/country/i);
    await userEvent.clear(country);
    await userEvent.type(country, "zz");
    expect(within(dialog).getByText(/two-letter ISO country code/)).toBeInTheDocument();
    expect(submit).toBeDisabled();
    await userEvent.clear(country);
    await userEvent.type(country, "se");
    await userEvent.click(within(dialog).getByLabelText("Credit note"));
    await userEvent.type(within(dialog).getByLabelText(/ERP/), "Uniconta");
    expect(await noSeriousViolations(document.body)).toEqual([]);
    await userEvent.click(submit);
    await waitFor(() => expect(window.location.hash).toBe("#/onboardings/01NEW"));
    const post = calls.find((c) => c.url === "/api/v1/onboardings" && c.init.method === "POST");
    expect(JSON.parse(String(post?.init.body))).toEqual({
      partner_name: "SYNTHETIC Nordlys A/S",
      country: "SE",
      doc_types: ["invoice"],
      notes: "ERP: Uniconta",
    });
  });
});

describe("S3 samples step", () => {
  beforeEach(() => {
    window.location.hash = "#/onboardings/01ONB";
  });

  it("shows files, the profile and the structure banner", async () => {
    routes = backend(BUILDER);
    const { baseElement } = render(<App />);
    const files = await screen.findByRole("table", { name: /sample files \(1\)/i });
    expect(within(files).getByText("Ready, check structure")).toBeInTheDocument();
    expect(await screen.findByText(/identified by Fakturanr/)).toBeInTheDocument();
    const cols = screen.getByRole("table", { name: /columns of export.csv/i });
    expect(within(cols).getByText("1.234,50")).toBeInTheDocument();
    expect(within(cols).getByText("decimal ,, thousands .")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Draft mapping" })).toBeDisabled();
    expect(screen.getByRole("navigation", { name: "Onboarding steps" })).toBeInTheDocument();
    expect(await noSeriousViolations(baseElement)).toEqual([]);
  });

  it("confirms the structure with If-Match, then drafts and reports a fallback honestly", async () => {
    routes = backend(BUILDER);
    render(<App />);
    await userEvent.click(await screen.findByRole("button", { name: "Looks right" }));
    expect(await screen.findByText("Structure confirmed by sofie.")).toBeInTheDocument();
    const patch = calls.find((c) => c.url.endsWith("/profile/structure"));
    expect(new Headers(patch?.init.headers).get("if-match")).toBe('"1"');
    expect(JSON.parse(String(patch?.init.body))).toMatchObject({ structure: "flat", invoice_key: "Fakturanr" });
    const draft = screen.getByRole("button", { name: "Draft mapping" });
    expect(draft).toBeEnabled();
    await userEvent.click(draft);
    expect(await screen.findByText(/Draft ready from the non-AI matcher \(mapping 01MAP\) because ReplayMiss/)).toBeInTheDocument();
  });

  it("corrects a column level", async () => {
    routes = backend(BUILDER);
    render(<App />);
    await userEvent.selectOptions(await screen.findByLabelText("Level of Beløb"), "header");
    await waitFor(() => expect(calls.some((c) => c.url.endsWith("/profile/structure"))).toBe(true));
    const patch = calls.find((c) => c.url.endsWith("/profile/structure"));
    expect(JSON.parse(String(patch?.init.body)).levels).toEqual({ Beløb: "header" });
  });

  it("rejects oversize files inline and uploads the rest with progress", async () => {
    routes = backend(BUILDER);
    const sent: FormData[] = [];
    class FakeXHR {
      upload: { onprogress: ((e: ProgressEvent) => void) | null } = { onprogress: null };
      status = 0;
      responseText = "";
      onload: (() => void) | null = null;
      onerror: (() => void) | null = null;
      open() {}
      setRequestHeader() {}
      send(body: FormData) {
        sent.push(body);
        this.upload.onprogress?.({ lengthComputable: true, loaded: 1, total: 2 } as ProgressEvent);
        this.status = 201;
        this.responseText = JSON.stringify({ ...FILE, id: "01FILE", filename: "second.csv" });
        setTimeout(() => this.onload?.(), 0);
      }
    }
    vi.stubGlobal("XMLHttpRequest", FakeXHR);
    render(<App />);
    const input = (await screen.findByLabelText(/add sample exports/i)) as HTMLInputElement;
    const big = new File(["x"], "huge.csv", { type: "text/csv" });
    Object.defineProperty(big, "size", { value: 14 * 1024 * 1024 });
    await userEvent.upload(input, [big, new File(["a;b"], "second.csv", { type: "text/csv" })]);
    expect(await screen.findByText("huge.csv: file is 14 MB; the limit is 10 MB.")).toBeInTheDocument();
    await waitFor(() => expect(sent).toHaveLength(1));
    expect(await screen.findByText("second.csv")).toBeInTheDocument();
  });

  it("reports a missing onboarding", async () => {
    routes = backend(BUILDER, (url) => (url === "/api/v1/onboardings/01ONB" ? { status: 404, body: { detail: "nope" } } : undefined));
    render(<App />);
    expect(await screen.findByText("This onboarding does not exist or was removed.")).toBeInTheDocument();
  });
});
