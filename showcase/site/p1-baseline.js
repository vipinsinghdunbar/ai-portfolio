// Browser port of the P1 baseline mapper (apps/onboarding/src/onboarding/ai/baseline.py and the
// CSV part of ingest/read.py). Same scoring: 0.5 name + 0.3 type + 0.2 value pattern, one-to-one
// Hungarian assignment per level, threshold 0.5. showcase/tools/check_p1_parity.mjs checks it gives
// the Python answer on every synthetic dev CSV layout. Data comes from data/p1-baseline.json.
(function (root) {
  "use strict";
  const MAX_EXAMPLES = 50;
  const NBSP = " ";

  // ---- decoding and CSV ------------------------------------------------------------------
  function decode(bytes) {
    if (bytes[0] === 0xef && bytes[1] === 0xbb && bytes[2] === 0xbf) return new TextDecoder("utf-8").decode(bytes.subarray(3));
    try { return new TextDecoder("utf-8", { fatal: true }).decode(bytes); }
    catch { return new TextDecoder("windows-1252").decode(bytes); }
  }

  function parseCSV(text, delim) {
    const rows = []; let row = [], f = "", q = false;
    for (let i = 0; i < text.length; i++) {
      const c = text[i];
      if (q) {
        if (c === '"') { if (text[i + 1] === '"') { f += '"'; i++; } else q = false; }
        else f += c;
      } else if (c === '"' && f === "") q = true;
      else if (c === delim) { row.push(f); f = ""; }
      else if (c === "\n" || c === "\r") {
        if (c === "\r" && text[i + 1] === "\n") i++;
        row.push(f); rows.push(row); row = []; f = "";
      } else f += c;
    }
    if (f !== "" || row.length) { row.push(f); rows.push(row); }
    return rows;
  }

  // Pick the delimiter that splits the most lines into the same, largest number of fields.
  function sniff(body) {
    const sample = body.slice(0, 64 * 1024);
    let best = ",", bestScore = -1;
    for (const d of [";", ",", "\t", "|"]) {
      const rows = parseCSV(sample, d).slice(0, 50).filter(r => r.length > 1 || r[0] !== "");
      if (!rows.length) continue;
      const counts = {};
      for (const r of rows) counts[r.length] = (counts[r.length] || 0) + 1;
      const [n, freq] = Object.entries(counts).sort((a, b) => b[1] - a[1] || b[0] - a[0])[0];
      const score = +n > 1 ? freq * 1000 + +n : 0;
      if (score > bestScore) { bestScore = score; best = d; }
    }
    return best;
  }

  function csvRows(bytes) {
    const text = decode(bytes);
    const body = text.split(/\r\n|\n|\r/).filter(l => !l.startsWith("#")).join("\n");
    const delim = sniff(body);
    return { rows: parseCSV(body, delim).filter(r => !(r.length === 1 && r[0] === "")), delim };
  }

  function columns(header, rows, level) {
    return header.map((name, i) => ({
      name, level,
      examples: rows.map(r => r[i]).filter(v => v !== undefined && v.trim()).slice(0, MAX_EXAMPLES),
    }));
  }

  const INDEXED = /^(.*\S)\s+(\d{1,2})$/;
  function unpivot(header, rows) {
    const groups = {};
    header.forEach((name, i) => { const m = INDEXED.exec(name); if (m) (groups[m[1]] ||= []).push(i); });
    const repeated = {};
    for (const [b, idx] of Object.entries(groups)) {
      const ns = idx.map(i => +INDEXED.exec(header[i])[2]).sort((a, c) => a - c);
      if (idx.length >= 2 && ns.every((n, k) => n === k + 1)) repeated[b] = idx;
    }
    if (Object.keys(repeated).length < 2) return columns(header, rows, "unknown");
    const inGroup = new Set(Object.values(repeated).flat());
    const plain = header.map((_, i) => i).filter(i => !inGroup.has(i));
    const out = columns(plain.map(i => header[i]), rows.map(r => plain.map(i => r[i] ?? "")), "unknown");
    for (const [b, idx] of Object.entries(repeated)) {
      const vals = rows.flatMap(r => idx.map(i => r[i])).filter(v => v !== undefined && v.trim());
      out.push({ name: b, level: "line", examples: vals.slice(0, MAX_EXAMPLES) });
    }
    return out;
  }

  function readCSV(bytes) {
    const { rows, delim } = csvRows(bytes);
    if (rows.length < 2) throw new Error("The file needs a header row and at least one data row.");
    return { columns: unpivot(rows[0], rows.slice(1)), delim, rows: rows.length - 1 };
  }

  // ---- type inference (same rules as baseline.py) ------------------------------------------
  const FMT = { Y: "(\\d\\d\\d\\d)", m: "(1[0-2]|0[1-9]|[1-9])", d: "(3[0-1]|[1-2]\\d|0[1-9]|[1-9]| [1-9])", y: "(\\d\\d)" };
  const fmtCache = {};
  function fmtRegex(f) {
    if (fmtCache[f]) return fmtCache[f];
    const order = []; let src = "";
    for (let i = 0; i < f.length; i++) {
      if (f[i] === "%") { const k = f[++i]; order.push(k); src += FMT[k]; }
      else src += f[i].replace(/[.*+?^${}()|[\]\\/]/g, "\\$&");
    }
    return (fmtCache[f] = { re: new RegExp("^" + src + "$", "i"), order });
  }
  function parses(v, f) {
    const { re, order } = fmtRegex(f), m = re.exec(v);
    if (!m) return false;
    const p = {}; order.forEach((k, i) => (p[k] = +m[i + 1].trim()));
    let y = p.Y ?? (p.y < 69 ? 2000 + p.y : 1900 + p.y);
    const dim = new Date(Date.UTC(y, p.m, 0)).getUTCDate();
    return p.d >= 1 && p.d <= dim;
  }
  function isDate(v, fmts) { return fmts.some(f => parses(v, f)); }
  function isDecimal(v) {
    let s = v.split(" ").join("").split(NBSP).join("");
    if (!/^-?[\d.,]+$/.test(s) || !/\d/.test(s)) return false;
    s = (s.split(",").length - 1 === 1 && !s.includes(".")) ? s.replace(",", ".") : s.split(",").join("");
    return /^-?(\d+\.?\d*|\.\d+)$/.test(s);
  }
  const isDigits = v => /^\d+$/.test(v);
  function inferKind(values, fmts) {
    const vals = values.map(v => v.trim()).filter(Boolean);
    if (!vals.length) return "empty";
    if (vals.every(v => isDate(v, fmts)) && !vals.every(v => isDigits(v) && v.length < 8)) return "date";
    if (vals.every(v => /^-?\d+$/.test(v))) return "integer";
    if (vals.every(isDecimal)) return "decimal";
    if (vals.every(v => v.length <= 6 && !v.includes(" ")) && new Set(vals).size <= 20) return "code";
    if (vals.every(v => v.length <= 40 && !v.includes(" "))) return "identifier";
    return "text";
  }

  // ---- rapidfuzz default_process + token_set_ratio --------------------------------------
  const process = s => s.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, " ").trim();
  function lcs(a, b) {
    const prev = new Array(b.length + 1).fill(0), cur = new Array(b.length + 1).fill(0);
    for (let i = 1; i <= a.length; i++) {
      for (let j = 1; j <= b.length; j++) cur[j] = a[i - 1] === b[j - 1] ? prev[j - 1] + 1 : Math.max(prev[j], cur[j - 1]);
      for (let j = 0; j <= b.length; j++) prev[j] = cur[j];
    }
    return prev[b.length];
  }
  const indel = (a, b) => a.length + b.length - 2 * lcs(a, b);
  function tokenSetRatio(s1, s2) {
    const a = new Set(s1.split(" ").filter(Boolean)), b = new Set(s2.split(" ").filter(Boolean));
    if (!a.size || !b.size) return 0;
    const inter = [...a].filter(x => b.has(x)).sort();
    const dab = [...a].filter(x => !b.has(x)).sort(), dba = [...b].filter(x => !a.has(x)).sort();
    if (inter.length && (!dab.length || !dba.length)) return 100;
    const ab = dab.join(" "), ba = dba.join(" "), sect = inter.join(" ");
    const sectLen = sect.length, sep = sectLen ? 1 : 0;
    const total = ab.length + ba.length;
    let result = total ? 100 - (100 * indel(ab, ba)) / total : 0;
    if (!sectLen) return result;
    const sectAbLen = sectLen + sep + ab.length, sectBaLen = sectLen + sep + ba.length;
    const r1 = 100 - (100 * (sep + ab.length)) / (sectLen + sectAbLen);
    const r2 = 100 - (100 * (sep + ba.length)) / (sectLen + sectBaLen);
    return Math.max(result, r1, r2);
  }

  // ---- assignment: port of scipy's linear_sum_assignment (shortest augmenting path, Crouse
  // 2016, scipy/optimize/rectangular_lsap). Same algorithm, so ties resolve the same way.
  function assign(cost) {
    let nr = cost.length, nc = cost[0].length, C = cost;
    const transpose = nc < nr;
    if (transpose) { C = cost[0].map((_, j) => cost.map(r => r[j])); [nr, nc] = [nc, nr]; }
    const u = new Array(nr).fill(0), v = new Array(nc).fill(0), spc = new Array(nc), path = new Array(nc).fill(-1);
    const col4row = new Array(nr).fill(-1), row4col = new Array(nc).fill(-1), SR = new Array(nr), SC = new Array(nc), remaining = new Array(nc);
    for (let cur = 0; cur < nr; cur++) {
      let minVal = 0, i = cur, num = nc, sink = -1;
      for (let it = 0; it < nc; it++) remaining[it] = nc - it - 1;
      SR.fill(false); SC.fill(false); spc.fill(Infinity);
      while (sink === -1) {
        let index = -1, lowest = Infinity;
        SR[i] = true;
        for (let it = 0; it < num; it++) {
          const j = remaining[it], r = minVal + C[i][j] - u[i] - v[j];
          if (r < spc[j]) { path[j] = i; spc[j] = r; }
          if (spc[j] < lowest || (spc[j] === lowest && row4col[j] === -1)) { lowest = spc[j]; index = it; }
        }
        minVal = lowest;
        const j = remaining[index];
        if (row4col[j] === -1) sink = j; else i = row4col[j];
        SC[j] = true;
        remaining[index] = remaining[--num];
      }
      u[cur] += minVal;
      for (let r = 0; r < nr; r++) if (SR[r] && r !== cur) u[r] += minVal - spc[col4row[r]];
      for (let j = 0; j < nc; j++) if (SC[j]) v[j] -= minVal - spc[j];
      let j = sink;
      for (;;) { const r = path[j]; row4col[j] = r; [col4row[r], j] = [j, col4row[r]]; if (r === cur) break; }
    }
    const pairs = col4row.map((c, r) => (transpose ? [c, r] : [r, c]));
    return pairs.sort((x, y) => x[0] - y[0]);
  }

  // ---- mapper ----------------------------------------------------------------------------
  function make(D) {
    const lists = Object.fromEntries(Object.entries(D.codelists).map(([k, v]) => [k, new Set(v)]));
    const VAT_ID = /^[A-Z]{2}[0-9A-Z]{8,12}$/, PERCENT = /^\d{1,2}([.,]\d+)?\s?%?$/;
    const checks = {
      "BT-5": v => lists.ISO4217.has(v), "BT-6": v => lists.ISO4217.has(v),
      "BT-31": v => VAT_ID.test(v), "BT-48": v => VAT_ID.test(v),
      "BT-40": v => lists.ISO3166.has(v), "BT-55": v => lists.ISO3166.has(v),
      "BT-130": v => lists.UNECERec20.has(v), "BT-151": v => lists.UNCL5305.has(v),
      "BT-152": v => PERCENT.test(v), "BT-3": v => lists["UNCL1001-inv"].has(v),
    };
    const names = Object.fromEntries(D.terms.map(t => [t.id, [t.name, ...t.synonyms].map(process)]));
    function score(t, c) {
      const col = process(c.name);
      const n = Math.max(...names[t.id].map(x => tokenSetRatio(col, x))) / 100;
      const ty = (D.type_table[t.data_type] || {})[c.kind] || 0;
      const vals = c.examples.map(v => v.trim()).filter(Boolean), chk = checks[t.id];
      const pa = chk && vals.length ? vals.filter(chk).length / vals.length : 0;
      const [wn, wt, wp] = D.weights;
      return { column: c.name, bt: t.id, score: wn * n + wt * ty + wp * pa, name: n, type: ty, pattern: pa };
    }
    function mapColumns(cols) {
      cols.forEach(c => (c.kind = inferKind(c.examples, D.date_formats)));
      let mapped = []; const candidates = {};
      for (const level of ["header", "line"]) {
        const T = D.terms.filter(t => t.level === level), C = cols.filter(c => c.level === level || c.level === "unknown");
        if (!T.length || !C.length) continue;
        const M = T.map(t => C.map(c => score(t, c)));
        T.forEach((t, i) => (candidates[t.id] = [...M[i]].sort((a, b) => b.score - a.score).slice(0, 3)));
        for (const [r, c] of assign(M.map(row => row.map(x => -x.score)))) if (M[r][c].score >= D.threshold) mapped.push(M[r][c]);
      }
      const best = {};
      for (const m of mapped) if (!best[m.column] || m.score > best[m.column].score) best[m.column] = m;
      const order = cols.map(c => c.name);
      const chosen = Object.values(best).sort((a, b) => order.indexOf(a.column) - order.indexOf(b.column));
      const tc = new Set(chosen.map(m => m.column)), tt = new Set(chosen.map(m => m.bt));
      return {
        mapped: chosen, candidates,
        unmappedColumns: order.filter(n => !tc.has(n)),
        unmappedMandatory: D.terms.filter(t => t.mandatory && !tt.has(t.id)).map(t => t.id),
      };
    }
    return { readCSV, mapColumns, terms: Object.fromEntries(D.terms.map(t => [t.id, t])) };
  }

  root.P1Baseline = { make, _internal: { tokenSetRatio, process, inferKind, assign } };
})(typeof globalThis !== "undefined" ? globalThis : this);
