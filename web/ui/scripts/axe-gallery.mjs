// Real-browser accessibility check: every story, light and dark, axe with colour contrast.
// Usage: pnpm gallery:build && node scripts/axe-gallery.mjs   (exit 1 on serious/critical)
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { preview } from "vite";
import { chromium } from "playwright";

const require = createRequire(import.meta.url);
const axeSource = readFileSync(require.resolve("axe-core/axe.min.js"), "utf8");
const server = await preview({ preview: { port: 4179, strictPort: true } });
const base = "http://localhost:4179/";
const browser = await chromium.launch(process.env.CHROMIUM_PATH ? { executablePath: process.env.CHROMIUM_PATH } : {});
let failures = 0;
try {
  for (const theme of ["light", "dark"]) {
    const page = await browser.newPage();
    await page.goto(`${base}?theme=${theme}`);
    await page.waitForSelector("section");
    // The open ConfirmDialog makes the rest of the page inert; check it separately.
    const results = [];
    for (const query of [`?theme=${theme}&story=ConfirmDialog`, `?theme=${theme}`]) {
      await page.goto(base + query);
      await page.waitForSelector("section");
      if (!query.includes("ConfirmDialog")) {
        await page.keyboard.press("Escape");
      }
      await page.addScriptTag({ content: axeSource });
      results.push(await page.evaluate(async () => await window.axe.run(document)));
    }
    for (const r of results) {
      for (const v of r.violations.filter((x) => x.impact === "serious" || x.impact === "critical")) {
        failures += 1;
        console.log(`[${theme}] ${v.impact} ${v.id}: ${v.help}`);
        for (const n of v.nodes.slice(0, 5)) console.log(`    ${n.target.join(" ")}  ${n.failureSummary?.split("\n")[1] ?? ""}`);
      }
    }
    console.log(`[${theme}] checked, passes=${results.reduce((a, r) => a + r.passes.length, 0)}`);
    await page.close();
  }
} finally {
  await browser.close();
  server.httpServer.close();
}
console.log(failures === 0 ? "axe: zero serious or critical violations" : `axe: ${failures} serious/critical violations`);
process.exit(failures === 0 ? 0 : 1);
