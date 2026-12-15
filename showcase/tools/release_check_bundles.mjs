// Writes the Release Gate page's sample release checks (site/index.html, releaseCheck) as
// results bundles plus the page's JavaScript decision for each, as JSON on stdout.
// Used by check_release_parity.py, which compares them with the Python gate.
//   node showcase/tools/release_check_bundles.mjs
import { readFileSync } from "node:fs";
const here = new URL("../site/", import.meta.url);
await import(new URL("p3-model.js", here));
const html = readFileSync(new URL("index.html", here), "utf8");
const cut = (a, b) => html.slice(html.indexOf(a), html.indexOf(b));
const src = cut("const TOL=", "window.__gateEvaluate") + cut("const CANDS=", "window.__releaseCheck");
const { evaluate, releaseCheck } = new Function("P3Model", `const pct=(v,d=0)=>(v*100).toFixed(d)+'%';${src}; return {evaluate, releaseCheck};`)(globalThis.P3Model);
const policy = JSON.parse(readFileSync(new URL("data/p2.json", here), "utf8")).policies["p3-rul"];
const out = [];
for (const c of ["ok", "deep", "drift"]) for (const risk of [true, false]) {
  const R = releaseCheck(c);
  const artefacts = Object.keys(R.docs).map(t => ({ type: t, sha256: "0".repeat(64) }));
  if (risk) artefacts.push({ type: "risk_assessment", sha256: "0".repeat(64) });
  const bundle = { bundle_version: "1.0", use_case_id: "p3-rul", commit: "sample", data_kind: "sample", artefacts, labels: { approved_share: { test: 1.0 } }, metrics: R.metrics, baseline: {}, runs: 1, items_path: "items.jsonl" };
  out.push({ id: `${c}${risk ? "" : "-no-risk"}`, bundle, js: evaluate(policy, bundle, null) });
}
process.stdout.write(JSON.stringify(out));
