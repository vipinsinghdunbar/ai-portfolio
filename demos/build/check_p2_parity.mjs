// Checks that the demo page's JavaScript gate gives the same decision as the Python gate
// (portfolio_evidence.policy.evaluate) for every preset scenario in site/data/p2.json.
//   node demos/build/check_p2_parity.mjs
import { readFileSync } from "node:fs";
const here = new URL("../site/", import.meta.url);
const html = readFileSync(new URL("index.html", here), "utf8");
const src = html.slice(html.indexOf("const TOL="), html.indexOf("window.__gateEvaluate"));
const evaluate = new Function(`${src}; return evaluate;`)();
const data = JSON.parse(readFileSync(new URL("data/p2.json", here), "utf8"));
let bad = 0;
for (const s of data.scenarios) {
  const js = evaluate(data.policies["p1-mapping"], s.bundle, s.previous);
  const py = s.python_decision;
  const same = js.outcome === py.outcome && js.results.length === py.results.length &&
    js.results.every((r, i) => ["id", "status", "blocking", "reason"].every(k => r[k] === py.results[i][k]));
  console.log(`${same ? "ok  " : "DIFF"} ${s.id}: ${js.outcome}`);
  if (!same) bad++;
}
process.exit(bad ? 1 : 0);
