// P1-16 browser tests: onboardings list (S1), new onboarding (S2), samples step (S3).
// Real Chromium against the built app; the API is a small in-memory fake (page.route), so the
// test covers the UI's states and requests, not the backend (the API has its own tests).
// Usage: pnpm e2e   (vite build && node scripts/e2e.mjs; exit 1 on any failure)
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { chromium } from "playwright";
import { preview } from "vite";

const require = createRequire(import.meta.url);
const axeSource = readFileSync(require.resolve("axe-core/axe.min.js"), "utf8");
const PORT = 4180;
const base = `http://localhost:${PORT}/`;
const now = new Date().toISOString();

function fakeApi() {
  const state = { onboardings: [], files: [], profiles: {}, posts: [] };
  const json = (route, status, body) =>
    route.fulfill({ status, contentType: status >= 400 ? "application/problem+json" : "application/json", body: JSON.stringify(body) });
  const profileOf = (corrected, version) => ({
    sample_file_id: "01FILE",
    corrected_by: corrected,
    corrected_at: corrected ? now : null,
    row_version: version,
    profile: {
      profiler_version: "1.0.0", structure: "flat", structure_confidence: 0.9, invoice_key: "Fakturanr",
      record_type_column: null, header_record_value: null, rows: 6, invoices: 2,
      columns: [
        { name: "Fakturanr", kind: "identifier", format: {}, null_rate: 0, distinct_count: 2, examples: ["F-1001", "F-1002"], level: "header", level_confidence: 1 },
        { name: "Beløb", kind: "decimal", format: { decimal: ",", thousands: "." }, null_rate: 0, distinct_count: 6, examples: ["1.234,50", "99,00"], level: "line", level_confidence: 0.9 },
      ],
    },
  });
  async function handle(route) {
    const req = route.request();
    const url = new URL(req.url());
    const path = url.pathname;
    const method = req.method();
    state.posts.push(`${method} ${path}${url.search}`);
    if (path === "/api/v1/me") return json(route, 200, { subject: "sofie", kind: "user", role: "builder", scopes: [] });
    if (path === "/api/v1/onboardings" && method === "GET") return json(route, 200, { items: state.onboardings, next_cursor: null });
    if (path === "/api/v1/onboardings" && method === "POST") {
      const body = JSON.parse(req.postData() ?? "{}");
      const item = { id: "01ONB", status: "draft", owner_id: "sofie", notes: null, created_at: now, updated_at: now, row_version: 1, ...body };
      state.onboardings.push(item);
      return json(route, 201, item);
    }
    if (path === "/api/v1/onboardings/01ONB") return json(route, 200, state.onboardings[0]);
    if (path === "/api/v1/onboardings/01ONB/files" && method === "GET") return json(route, 200, state.files);
    if (path === "/api/v1/onboardings/01ONB/files" && method === "POST") {
      const file = {
        id: "01FILE", onboarding_id: "01ONB", filename: "SYNTHETIC_export.csv", kind: "csv", media_type: "text/csv",
        size_bytes: (req.postDataBuffer() ?? Buffer.alloc(0)).length, sha256: "c".repeat(64), encoding: "utf-8",
        delimiter: "semicolon", sheet: null, columns: 2, is_reference: false, uploaded_by: "sofie", created_at: now,
      };
      state.files.push(file);
      state.profiles["01FILE"] = profileOf(null, 1);
      return json(route, 201, file);
    }
    if (path === "/api/v1/files/01FILE/profile") return json(route, 200, state.profiles["01FILE"]);
    if (path === "/api/v1/files/01FILE/profile/structure") {
      assert.equal(req.headers()["if-match"], `"${state.profiles["01FILE"].row_version}"`);
      state.profiles["01FILE"] = profileOf("sofie", state.profiles["01FILE"].row_version + 1);
      return json(route, 200, state.profiles["01FILE"]);
    }
    if (path === "/api/v1/onboardings/01ONB/mappings:draft")
      return json(route, 202, { job_id: "01JOB", status: "queued", status_url: "/api/v1/jobs/01JOB" });
    if (path === "/api/v1/jobs/01JOB") {
      const polls = state.posts.filter((p) => p.endsWith("/jobs/01JOB")).length;
      const done = polls > 1;
      return json(route, 200, {
        id: "01JOB", kind: "draft", status: done ? "succeeded" : "running", stage: done ? "done" : "model", done,
        result_url: "/api/v1/draft-runs/01JOB", error: null,
        summary: done ? { mapping_id: "01MAP", origin: "baseline", fallback_reason: "ReplayMiss: no recording" } : null,
      });
    }
    return json(route, 404, { detail: `fake API has no ${method} ${path}` });
  }
  return { state, handle };
}

async function axeCheck(page, label) {
  await page.addScriptTag({ content: axeSource });
  const result = await page.evaluate(async () => await window.axe.run(document));
  const bad = result.violations.filter((v) => v.impact === "serious" || v.impact === "critical");
  for (const v of bad) console.log(`  [${label}] ${v.impact} ${v.id}: ${v.help} (${v.nodes[0]?.target.join(" ")})`);
  return bad.length;
}

const server = await preview({ preview: { port: PORT, strictPort: true } });
const browser = await chromium.launch(process.env.CHROMIUM_PATH ? { executablePath: process.env.CHROMIUM_PATH } : {});
let violations = 0;
const results = [];
async function step(name, fn) {
  try {
    await fn();
    results.push(["pass", name]);
  } catch (e) {
    results.push(["FAIL", name]);
    console.log(`  ${name}: ${e instanceof Error ? e.message : e}`);
  }
}

try {
  for (const scheme of ["light", "dark"]) {
    const page = await browser.newPage();
    await page.emulateMedia({ colorScheme: scheme });
    const api = fakeApi();
    await page.route("**/api/v1/**", api.handle);

    await step(`[${scheme}] S1 empty list`, async () => {
      await page.goto(`${base}#/onboardings`);
      await page.getByText("No onboardings yet. Create one to upload a partner's sample export.").waitFor();
      violations += await axeCheck(page, `${scheme} S1 empty`);
    });

    await step(`[${scheme}] S2 dialog: keyboard, validation, Escape`, async () => {
      await page.getByRole("button", { name: "New onboarding" }).first().click();
      const dialog = page.getByRole("dialog", { name: "New onboarding" });
      await dialog.waitFor();
      assert.equal(await dialog.getByRole("button", { name: "Create and add samples" }).isDisabled(), true);
      violations += await axeCheck(page, `${scheme} S2`);
      await page.keyboard.press("Escape");
      await dialog.waitFor({ state: "detached" });
    });

    await step(`[${scheme}] S2 create opens the workspace`, async () => {
      await page.getByRole("button", { name: "New onboarding" }).first().click();
      const dialog = page.getByRole("dialog", { name: "New onboarding" });
      await dialog.getByLabel("Partner name (required)").fill("SYNTHETIC Nordlys A/S");
      await dialog.getByRole("button", { name: "Create and add samples" }).click();
      await page.waitForURL(/#\/onboardings\/01ONB$/);
      await page.getByRole("heading", { name: "SYNTHETIC Nordlys A/S" }).waitFor();
      assert.ok(api.state.posts.includes("POST /api/v1/onboardings"));
    });

    await step(`[${scheme}] S3 oversize file rejected inline`, async () => {
      await page.getByLabel("Add sample exports").setInputFiles({ name: "huge.csv", mimeType: "text/csv", buffer: Buffer.alloc(11 * 1024 * 1024) });
      await page.getByText("huge.csv: file is 11 MB; the limit is 10 MB.").waitFor();
      assert.equal(api.state.files.length, 0);
    });

    await step(`[${scheme}] S3 upload, profile, confirm structure`, async () => {
      const csv = "Fakturanr;Beløb\nF-1001;1.234,50\nF-1002;99,00\n";
      await page.getByLabel("Add sample exports").setInputFiles({ name: "SYNTHETIC_export.csv", mimeType: "text/csv", buffer: Buffer.from(csv) });
      await page.getByText(/identified by Fakturanr/).waitFor();
      await page.getByRole("table", { name: /Columns of SYNTHETIC_export.csv/ }).waitFor();
      assert.equal(await page.getByRole("button", { name: "Draft mapping" }).isDisabled(), true);
      violations += await axeCheck(page, `${scheme} S3 profile`);
      await page.getByRole("button", { name: "Looks right" }).click();
      await page.getByText("Structure confirmed by sofie.").waitFor();
    });

    await step(`[${scheme}] S3 draft job reports its outcome`, async () => {
      await page.getByRole("button", { name: "Draft mapping" }).click();
      await page.getByText(/Draft ready from the non-AI matcher \(mapping 01MAP\)/).waitFor({ timeout: 10_000 });
      violations += await axeCheck(page, `${scheme} S3 drafted`);
    });

    await step(`[${scheme}] S1 list shows the new onboarding`, async () => {
      await page.getByRole("link", { name: "Onboardings" }).first().click();
      await page.getByRole("table", { name: "Onboardings (1)" }).waitFor();
      await page.getByRole("link", { name: "SYNTHETIC Nordlys A/S", exact: true }).waitFor();
    });
    await page.close();
  }
} finally {
  await browser.close();
  server.httpServer.close();
}

for (const [status, name] of results) console.log(`${status}  ${name}`);
const failed = results.filter(([s]) => s === "FAIL").length;
console.log(`${results.length - failed}/${results.length} steps passed; axe serious/critical violations: ${violations}`);
process.exit(failed === 0 && violations === 0 ? 0 : 1);
