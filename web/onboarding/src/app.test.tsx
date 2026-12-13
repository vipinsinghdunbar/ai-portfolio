/** P1-D3 review screens against a mocked API (fetch stub). */
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import axe from "axe-core";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { LabelDetail, LabelSummary, Me } from "./api";
import { canDecide } from "./api";
import { App, parseRoute } from "./App";

const SHA = "a".repeat(64);

const summary = (id: string, status: LabelSummary["status"], split: LabelSummary["split"] = "dev"): LabelSummary => ({
  template_id: id,
  family: "danish-generic",
  format: "csv",
  structure: "flat",
  split,
  columns: 2,
  derived: 1,
  gold_sha256: SHA,
  status,
  decision:
    status === "draft"
      ? null
      : { decision: status === "rejected" ? "rejected" : "approved", gold_sha256: SHA, decided_by: "vipin", decided_at: "2026-12-12T10:00:00Z", note: null },
});

const DETAIL: LabelDetail = {
  ...summary("da-flat-semicolon", "draft"),
  gold: {
    parse: { encoding: "utf-8", delimiter: ";" },
    columns: [
      { column: "Fakturanr", bt: "BT-1", level: "header", kind: "text" },
      { column: "Fakturadato", bt: "BT-2", level: "header", kind: "date", transform: { parse_date: "%d-%m-%Y" } },
    ],
    derived: [{ bt: "BT-3", rule: "380" }],
  },
  terms: {
    "BT-1": { name: "Invoice number", mandatory: true, critical: true },
    "BT-2": { name: "Invoice issue date", mandatory: true, critical: false },
    "BT-3": { name: "Invoice type code", mandatory: true, critical: true },
  },
  examples: { Fakturanr: ["F-1001", "F-1002"], Fakturadato: ["01-12-2026"] },
};

type Handler = (url: string, init: RequestInit) => { status: number; body: unknown };
let handler: Handler;
const calls: { url: string; init: RequestInit }[] = [];

function json(status: number, body: unknown): Response {
  const type = status >= 400 ? "application/problem+json" : "application/json";
  return new Response(JSON.stringify(body), { status, headers: { "content-type": type } });
}

function api(me: Me | null, overrides: Partial<Record<string, Handler>> = {}): Handler {
  return (url, init) => {
    for (const [prefix, h] of Object.entries(overrides)) if (url.startsWith(prefix) && h) return h(url, init);
    if (url === "/api/v1/me") return me ? { status: 200, body: me } : { status: 401, body: { detail: "sign in" } };
    if (url === "/api/v1/eval/labels")
      return { status: 200, body: [summary("da-flat-semicolon", "draft"), summary("sap-like-xml", "approved", "heldout"), summary("en-pipe", "stale", "test")] };
    if (url.endsWith("/decision")) return { status: 200, body: { ...summary("da-flat-semicolon", "approved") } };
    if (url.startsWith("/api/v1/eval/labels/")) return { status: 200, body: DETAIL };
    return { status: 404, body: { detail: "nope" } };
  };
}

const APPROVER: Me = { subject: "vipin", kind: "user", role: "approver", scopes: [] };
const REVIEWER: Me = { subject: "rita", kind: "user", role: "reviewer", scopes: [] };

async function noSeriousViolations(el: Element) {
  const result = await axe.run(el, { rules: { "color-contrast": { enabled: false } } });
  return result.violations.filter((v) => v.impact === "serious" || v.impact === "critical").map((v) => v.id);
}

beforeEach(() => {
  calls.length = 0;
  sessionStorage.clear();
  window.location.hash = "";
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init: RequestInit = {}) => {
      calls.push({ url, init });
      const { status, body } = handler(url, init);
      return json(status, body);
    }),
  );
});

afterEach(() => vi.unstubAllGlobals());

describe("routing and permissions", () => {
  it("parses hash routes", () => {
    expect(parseRoute("")).toEqual({ page: "list" });
    expect(parseRoute("#/labels")).toEqual({ page: "list" });
    expect(parseRoute("#/labels/a%20b")).toEqual({ page: "review", id: "a b" });
  });

  it("only approvers decide, and tokens also need the scope", () => {
    expect(canDecide(null)).toBe(false);
    expect(canDecide(REVIEWER)).toBe(false);
    expect(canDecide(APPROVER)).toBe(true);
    expect(canDecide({ ...APPROVER, role: "admin" })).toBe(true);
    expect(canDecide({ ...APPROVER, kind: "token" })).toBe(false);
    expect(canDecide({ ...APPROVER, kind: "token", scopes: ["labels:decide"] })).toBe(true);
  });
});

describe("review queue", () => {
  beforeEach(() => {
    window.location.hash = "#/labels";
  });

  it("lists layouts with text status and an approved count", async () => {
    handler = api(REVIEWER);
    const { baseElement } = render(<App />);
    const table = await screen.findByRole("table", { name: /draft gold mappings/i });
    expect(within(table).getByRole("link", { name: "da-flat-semicolon" })).toHaveAttribute("href", "#/labels/da-flat-semicolon");
    expect(within(table).getByText("Changed since approval")).toBeInTheDocument();
    expect(screen.getByText(/1 of 3 layouts approved/)).toBeInTheDocument();
    expect(screen.getByText(/SYNTHETIC sample data/)).toBeInTheDocument();
    expect(await noSeriousViolations(baseElement)).toEqual([]);
  });

  it("asks for sign-in on 401 and retries with the pasted token", async () => {
    let authed = false;
    handler = api(null, {
      "/api/v1/eval/labels": (_u, init) => {
        authed = new Headers(init.headers).get("authorization") === "Bearer pft_test";
        return authed ? { status: 200, body: [] } : { status: 401, body: { detail: "sign in or send a valid API token" } };
      },
    });
    const { baseElement } = render(<App />);
    expect(await screen.findByText("You are not signed in.")).toBeInTheDocument();
    expect(await noSeriousViolations(baseElement)).toEqual([]);
    await userEvent.type(screen.getByLabelText("API token"), "pft_test");
    await userEvent.click(screen.getByRole("button", { name: "Use token" }));
    await screen.findByRole("table", { name: /draft gold mappings/i });
    expect(authed).toBe(true);
    expect(sessionStorage.getItem("onboarding.token")).toBe("pft_test");
  });

  it("shows API errors with the request id", async () => {
    handler = api(REVIEWER, { "/api/v1/eval/labels": () => ({ status: 500, body: { detail: "boom", request_id: "01REQ" } }) });
    render(<App />);
    expect(await screen.findByText("boom")).toBeInTheDocument();
    expect(screen.getByText(/01REQ/)).toBeInTheDocument();
  });
});

describe("review page", () => {
  it("shows mappings with term names, examples and derived terms", async () => {
    handler = api(APPROVER);
    window.location.hash = "#/labels/da-flat-semicolon";
    const { baseElement } = render(<App />);
    const table = await screen.findByRole("table", { name: /column mappings \(2\)/i });
    expect(within(table).getByText("Invoice number")).toBeInTheDocument();
    expect(within(table).getByText("F-1001 · F-1002")).toBeInTheDocument();
    expect(within(table).getByText("parse_date: %d-%m-%Y")).toBeInTheDocument();
    expect(screen.getByText(/Invoice type code/)).toBeInTheDocument();
    expect(await noSeriousViolations(baseElement)).toEqual([]);
  });

  it("approves only after confirmation, sending the hash that was shown", async () => {
    handler = api(APPROVER);
    window.location.hash = "#/labels/da-flat-semicolon";
    render(<App />);
    await userEvent.click(await screen.findByRole("button", { name: "Approve gold mapping" }));
    const dialog = await screen.findByRole("dialog");
    expect(calls.some((c) => c.url.endsWith("/decision"))).toBe(false);
    await userEvent.click(within(dialog).getByRole("button", { name: "Approve" }));
    await waitFor(() => expect(calls.some((c) => c.url.endsWith("/decision"))).toBe(true));
    const post = calls.find((c) => c.url.endsWith("/decision"));
    expect(JSON.parse(String(post?.init.body))).toEqual({ decision: "approved", gold_sha256: SHA });
    expect(await screen.findByText("da-flat-semicolon approved.")).toBeInTheDocument();
  });

  it("requires a note to reject", async () => {
    handler = api(APPROVER);
    window.location.hash = "#/labels/da-flat-semicolon";
    render(<App />);
    await userEvent.click(await screen.findByRole("button", { name: "Reject…" }));
    const submit = screen.getByRole("button", { name: "Reject gold mapping" });
    expect(submit).toBeDisabled();
    await userEvent.type(screen.getByLabelText(/what is wrong/i), "BT-9 is the due date");
    await userEvent.click(submit);
    await waitFor(() => expect(calls.some((c) => c.url.endsWith("/decision"))).toBe(true));
    const post = calls.find((c) => c.url.endsWith("/decision"));
    expect(JSON.parse(String(post?.init.body))).toMatchObject({ decision: "rejected", note: "BT-9 is the due date" });
  });

  it("reports a stale version instead of pretending it saved", async () => {
    handler = api(APPROVER, {
      "/api/v1/eval/labels/da-flat-semicolon/decision": () => ({ status: 409, body: { detail: "the gold mapping changed" } }),
    });
    window.location.hash = "#/labels/da-flat-semicolon";
    render(<App />);
    await userEvent.click(await screen.findByRole("button", { name: "Approve gold mapping" }));
    await userEvent.click(within(await screen.findByRole("dialog")).getByRole("button", { name: "Approve" }));
    expect(await screen.findByText("Not saved: the gold mapping changed")).toBeInTheDocument();
  });

  it("hides decisions from reviewers", async () => {
    handler = api(REVIEWER);
    window.location.hash = "#/labels/da-flat-semicolon";
    render(<App />);
    expect(await screen.findByText(/need the approver role/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Approve gold mapping" })).toBeNull();
  });
});
