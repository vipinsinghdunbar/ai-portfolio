// Checks that the browser port of the P1 baseline mapper (site/p1-baseline.js) gives the Python
// mapper's answer on every synthetic dev CSV layout.
//   uv run python showcase/tools/p1_baseline_data.py showcase/site/data/p1-baseline.json --cases /tmp/c.json
//   node showcase/tools/check_p1_parity.mjs /tmp/c.json
import { readFileSync } from "node:fs";
import "../site/p1-baseline.js";
const site = new URL("../site/", import.meta.url);
const B = globalThis.P1Baseline.make(JSON.parse(readFileSync(new URL("data/p1-baseline.json", site), "utf8")));
const cases = JSON.parse(readFileSync(process.argv[2], "utf8"));
let bad = 0;
for (const c of cases) {
  const { columns } = B.readCSV(Uint8Array.from(Buffer.from(c.bytes_hex, "hex")));
  const res = B.mapColumns(columns);
  const issues = [];
  const kinds = columns.map(x => `${x.name}:${x.kind}`).join("|"), pk = c.columns.map(x => `${x.name}:${x.kind}`).join("|");
  if (kinds !== pk) issues.push(`columns/kinds differ\n  js ${kinds}\n  py ${pk}`);
  const js = res.mapped.map(m => `${m.column}->${m.bt}`).join("|"), py = c.mapped.map(m => `${m.column}->${m.bt}`).join("|");
  if (js !== py) issues.push(`mapping differs\n  js ${js}\n  py ${py}`);
  for (const m of c.mapped) {
    const j = res.mapped.find(x => x.column === m.column && x.bt === m.bt);
    if (j && Math.abs(j.score - m.score) > 1e-9) issues.push(`score ${m.column}->${m.bt}: js ${j.score} py ${m.score}`);
  }
  console.log(`${issues.length ? "DIFF" : "ok  "} ${c.id} (${c.mapped.length} pairs)`);
  issues.forEach(i => console.log("  " + i));
  if (issues.length) bad++;
}
process.exit(bad ? 1 : 0);
