// Risk Planner model for the site: synthetic run-to-failure sensor data, a ridge-regression
// baseline, a gradient-boosted tree model, split-conformal intervals and the p3-rul metrics
// (policies/p3-rul.yaml). Runs in the browser and in Node (showcase/tools/check_p3_model.mjs).
// All data is generated here from a seed; nothing is measured on real engines.
(function (root) {
  "use strict";

  // ---- seeded random numbers ---------------------------------------------------------------
  function rng(seed) {
    let s = (seed * 2654435761) >>> 0;
    return () => {
      s = (s + 0x6d2b79f5) >>> 0; let t = s;
      t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }
  const gauss = r => { let u = 0; while (!u) u = r(); return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * r()); };

  // ---- synthetic engines ---------------------------------------------------------------------
  // Eight sensors: six respond to wear (some rise, some fall), two carry only noise. Wear grows
  // slowly, then faster near the end of life, as in the public turbofan benchmarks.
  const SENSORS = [
    { name: "Fan inlet temp", base: 518.7, gain: 0, noise: 0.5, unit: "°R" },
    { name: "LPC outlet temp", base: 642.0, gain: 4.5, noise: 0.5, unit: "°R" },
    { name: "HPC outlet temp", base: 1589, gain: 30, noise: 5, unit: "°R" },
    { name: "LPT outlet temp", base: 1404, gain: 45, noise: 8, unit: "°R" },
    { name: "HPC outlet pressure", base: 553.4, gain: -8.5, noise: 0.8, unit: "psia" },
    { name: "Physical core speed", base: 9045, gain: 70, noise: 18, unit: "rpm" },
    { name: "Static pressure HPC", base: 47.4, gain: 2.4, noise: 0.25, unit: "psia" },
    { name: "Bypass ratio", base: 8.42, gain: 0.0, noise: 0.04, unit: "" },
  ];
  const WINDOW = 30; // cycles of history needed before a prediction is made

  function makeEngine(r, id, shift) {
    const life = 130 + Math.floor(220 * Math.pow(r(), 1.5));
    const p = 1.6 + 1.6 * r(), k = 2 + 2 * r(), init = 0.02 + 0.1 * r();
    const offs = SENSORS.map(() => 0);
    const sens = SENSORS.map(() => new Float64Array(life));
    for (let t = 0; t < life; t++) {
      const d = init + (1 - init) * Math.pow((t + 1) / life, p);
      const w = (Math.exp(k * d) - 1) / (Math.exp(k) - 1);
      SENSORS.forEach((s, j) => {
        sens[j][t] = s.base + offs[j] + s.gain * w + gauss(r) * s.noise + (shift && shift[j] ? shift[j] : 0);
      });
    }
    return { id, life, sens };
  }

  // Features at cycle t (0-based index of the last observed cycle): mean of the last 10 values
  // and the least-squares slope over the last 30, per sensor, plus cycles run so far.
  const FEATURES = ["cycles run"].concat(...SENSORS.map(s => [s.name + " (mean)", s.name + " (slope)"]));
  function features(e, t) {
    const f = [t + 1];
    for (const s of e.sens) {
      let m = 0; for (let i = t - 9; i <= t; i++) m += s[i]; m /= 10;
      let sx = 0, sy = 0, sxx = 0, sxy = 0; const n = WINDOW;
      for (let i = t - n + 1; i <= t; i++) { const x = i - t; sx += x; sy += s[i]; sxx += x * x; sxy += x * s[i]; }
      f.push(m, (n * sxy - sx * sy) / (n * sxx - sx * sx));
    }
    return f;
  }

  // Training rows: every 4th cycle of every run-to-failure engine.
  function rowsOf(engines, step, r) {
    const X = [], y = [], who = [];
    for (const e of engines) for (let t = WINDOW - 1 + (r ? Math.floor(r() * step) : 0); t < e.life; t += step) {
      X.push(features(e, t)); y.push(e.life - 1 - t); who.push(e.id);
    }
    return { X, y, who };
  }

  const CAP = 130; // training target is capped: early in life the sensors say nothing about RUL

  // ---- ridge regression (baseline) -----------------------------------------------------------
  function standardiser(X) {
    const d = X[0].length, mu = new Array(d).fill(0), sd = new Array(d).fill(0);
    for (const x of X) x.forEach((v, j) => mu[j] += v / X.length);
    for (const x of X) x.forEach((v, j) => sd[j] += (v - mu[j]) ** 2 / X.length);
    for (let j = 0; j < d; j++) sd[j] = Math.sqrt(sd[j]) || 1;
    return x => x.map((v, j) => (v - mu[j]) / sd[j]);
  }
  function solve(A, b) { // Gaussian elimination with partial pivoting
    const n = b.length, M = A.map((r, i) => [...r, b[i]]);
    for (let c = 0; c < n; c++) {
      let p = c; for (let i = c + 1; i < n; i++) if (Math.abs(M[i][c]) > Math.abs(M[p][c])) p = i;
      [M[c], M[p]] = [M[p], M[c]];
      for (let i = c + 1; i < n; i++) { const f = M[i][c] / M[c][c]; for (let j = c; j <= n; j++) M[i][j] -= f * M[c][j]; }
    }
    const x = new Array(n).fill(0);
    for (let i = n - 1; i >= 0; i--) { let s = M[i][n]; for (let j = i + 1; j < n; j++) s -= M[i][j] * x[j]; x[i] = s / M[i][i]; }
    return x;
  }
  function fitRidge(X, y, lambda = 1) {
    const z = standardiser(X), Z = X.map(z), d = Z[0].length + 1;
    const A = Array.from({ length: d }, () => new Array(d).fill(0)), b = new Array(d).fill(0);
    Z.forEach((row, i) => {
      const v = [1, ...row], t = Math.min(y[i], CAP);
      for (let a = 0; a < d; a++) { b[a] += v[a] * t; for (let c = 0; c < d; c++) A[a][c] += v[a] * v[c]; }
    });
    for (let a = 1; a < d; a++) A[a][a] += lambda;
    const w = solve(A, b);
    return x => { const v = z(x); let s = w[0]; v.forEach((u, j) => s += w[j + 1] * u); return Math.max(0, s); };
  }

  // ---- gradient-boosted regression trees -----------------------------------------------------
  function fitGBM(X, y, { trees = 120, depth = 3, rate = 0.1, minLeaf = 20, bins = 32 } = {}) {
    const n = X.length, d = X[0].length, t = y.map(v => Math.min(v, CAP));
    const edges = [], B = [];
    for (let j = 0; j < d; j++) {
      const v = X.map(x => x[j]).sort((a, b) => a - b), e = [];
      for (let k = 1; k < bins; k++) e.push(v[Math.floor((k * n) / bins)]);
      edges.push(e);
      B.push(Uint8Array.from(X, x => { let k = 0; while (k < e.length && x[j] > e[k]) k++; return k; }));
    }
    const base = t.reduce((a, b) => a + b, 0) / n, pred = new Float64Array(n).fill(base), forest = [];
    const build = (idx, g, lvl) => {
      let sum = 0; for (const i of idx) sum += g[i];
      const leaf = { v: (rate * sum) / idx.length };
      if (lvl >= depth || idx.length < 2 * minLeaf) return leaf;
      let best = null;
      for (let j = 0; j < d; j++) {
        const cs = new Float64Array(bins), cn = new Uint32Array(bins), bj = B[j];
        for (const i of idx) { cs[bj[i]] += g[i]; cn[bj[i]]++; }
        let ls = 0, ln = 0;
        for (let k = 0; k < bins - 1; k++) {
          ls += cs[k]; ln += cn[k]; const rn = idx.length - ln;
          if (ln < minLeaf || rn < minLeaf) continue;
          const gain = (ls * ls) / ln + ((sum - ls) ** 2) / rn;
          if (!best || gain > best.gain) best = { gain, j, k };
        }
      }
      if (!best) return leaf;
      const L = [], R = []; for (const i of idx) (B[best.j][i] <= best.k ? L : R).push(i);
      return { j: best.j, thr: edges[best.j][best.k], l: build(L, g, lvl + 1), r: build(R, g, lvl + 1) };
    };
    const all = Array.from({ length: n }, (_, i) => i), g = new Float64Array(n);
    const walk = (nd, x) => { while (nd.l) nd = x[nd.j] <= nd.thr ? nd.l : nd.r; return nd.v; };
    for (let m = 0; m < trees; m++) {
      for (let i = 0; i < n; i++) g[i] = t[i] - pred[i];
      const tree = build(all, g, 0); forest.push(tree);
      for (let i = 0; i < n; i++) pred[i] += walk(tree, X[i]);
    }
    return x => { let s = base; for (const tr of forest) s += walk(tr, x); return Math.max(0, s); };
  }

  // ---- intervals -----------------------------------------------------------------------------
  // Residuals are taken on the log scale, log((true+1)/(pred+1)), so intervals widen with the
  // prediction. Quantiles of residuals give the interval; the same residuals give P(fail by day d).
  const logRes = (pred, truth) => Math.log((truth + 1) / (pred + 1));
  function quantile(sorted, p) {
    const h = (sorted.length - 1) * p, lo = Math.floor(h);
    return sorted[lo] + (sorted[Math.min(lo + 1, sorted.length - 1)] - sorted[lo]) * (h - lo);
  }
  function intervalModel(residuals) {
    const s = Float64Array.from(residuals).sort();
    const n = s.length;
    // finite-sample conformal correction: use the ceil((n+1)(1-a/2))/n order statistics
    const qa = (p) => quantile(s, Math.min(1, Math.max(0, p < 0.5 ? Math.floor((n + 1) * p) / n : Math.ceil((n + 1) * p) / n)));
    return {
      n,
      at: (pred, p) => Math.max(0, (pred + 1) * Math.exp(qa(p)) - 1),
      pFail: (pred, days) => { if (days <= 0) return 0; let c = 0; for (const r of s) if ((pred + 1) * Math.exp(r) - 1 <= days) c++; return c / n; },
    };
  }

  // ---- drift: population stability index per feature ----------------------------------------
  function psi(ref, cur, bins = 10) {
    const r = Float64Array.from(ref).sort(), e = [];
    for (let k = 1; k < bins; k++) e.push(r[Math.floor((k * r.length) / bins)]);
    const hist = v => { const h = new Array(bins).fill(0); for (const x of v) { let k = 0; while (k < e.length && x > e[k]) k++; h[k]++; } return h.map(c => Math.max(c / v.length, 1e-4)); };
    const a = hist(ref), b = hist(cur);
    return a.reduce((s, p, i) => s + (b[i] - p) * Math.log(b[i] / p), 0);
  }


  // ---- maintenance plan ----------------------------------------------------------------------
  // Greedy: rank assets by expected failure cost in the horizon, schedule each worth a job on the
  // first open day with crew capacity, after its parts arrive. verify() re-checks every
  // constraint independently and returns the violations (policy rule P3-R5 wants none).
  const CLASS = { A: { cost: 60000, label: "A, safety-critical" }, B: { cost: 25000, label: "B, production" }, C: { cost: 8000, label: "C, standby" } };
  function closed(site, day) { return (site === "Esbjerg" && day % 7 === 5) || (site === "Odense" && day % 7 === 6) || (site === "Aarhus" && day === 3); }
  function plan(assets, { H = 14, crews = 1, ratio = 10 } = {}) {
    const planned = 1 / ratio, load = {}, tasks = [], unsched = [];
    const rank = assets.map(a => ({ a, p: a.pf(H), risk: a.pf(H) * CLASS[a.cls].cost })).sort((x, y) => y.risk - x.risk);
    for (const x of rank) {
      const a = x.a, planCost = CLASS[a.cls].cost * planned;
      x.safety = a.cls === "A" && x.p > 0.2;
      if (x.risk < planCost && !x.safety) { x.reason = "low risk: a planned job costs more than the expected failure"; unsched.push(x); continue; }
      let day = -1;
      for (let d = Math.max(1, a.lead); d <= H; d++) { if (closed(a.site, d)) continue; if ((load[a.site + "|" + d] || 0) < crews) { day = d; break; } }
      if (day < 0) { x.reason = a.lead >= H ? `parts arrive on day ${a.lead}` : "no crew capacity left in horizon"; unsched.push(x); continue; }
      load[a.site + "|" + day] = (load[a.site + "|" + day] || 0) + 1; x.day = day; x.pBefore = a.pf(day); tasks.push(x);
    }
    const all = [...tasks, ...unsched];
    const sites = [...new Set(assets.map(a => a.site))];
    const slots = sites.reduce((s, site) => { let n = 0; for (let d = 1; d <= H; d++) if (!closed(site, d)) n += crews; return s + n; }, 0);
    return {
      H, crews, rank: all.sort((x, y) => y.risk - x.risk), tasks, unsched, sites,
      expNo: all.reduce((s, x) => s + x.p, 0),
      expWith: tasks.reduce((s, x) => s + x.pBefore, 0) + unsched.reduce((s, x) => s + x.p, 0),
      costNo: all.reduce((s, x) => s + x.risk, 0),
      costWith: tasks.reduce((s, x) => s + x.pBefore * CLASS[x.a.cls].cost + CLASS[x.a.cls].cost * planned, 0) + unsched.reduce((s, x) => s + x.risk, 0),
      util: slots ? tasks.length / slots : 0,
    };
  }
  function verify(p) {
    const out = [], use = {}, seen = new Set();
    for (const x of p.tasks) {
      const a = x.a, k = a.site + "|" + x.day;
      use[k] = (use[k] || 0) + 1;
      if (seen.has(a.id)) out.push(`${a.id} is scheduled twice`); seen.add(a.id);
      if (!(x.day >= 1 && x.day <= p.H)) out.push(`${a.id} is outside the horizon`);
      if (closed(a.site, x.day)) out.push(`${a.id} is in a closed window at ${a.site} on day ${x.day}`);
      if (x.day < a.lead) out.push(`${a.id} is planned before its parts arrive (day ${a.lead})`);
    }
    for (const [k, n] of Object.entries(use)) if (n > p.crews) out.push(`${k.replace("|", " day ")} needs ${n} crews, ${p.crews} available`);
    return out;
  }
  // assets from a model run: probabilities and intervals come from the calibration residuals
  function assetsOf(res) {
    return res.assets.map(a => ({ ...a, med: a.pred, pf: d => res.interval.pFail(a.pred, d), qf: q => res.interval.at(a.pred, q) }));
  }

  // ---- one end-to-end run ----------------------------------------------------------------------
  const SITES = ["Aarhus", "Esbjerg", "Odense"];
  /**
   * opts.candidate: "conformal" (boosted trees, intervals calibrated on held-back engines) or
   * "deep_trees" (deep trees that memorise the training engines, intervals from the training
   * residuals: a common mistake). opts.fleet: 1..3. opts.drift: a sensor offset at one site.
   */
  function run(opts = {}) {
    const { seed = 7, candidate = "conformal", fleet = 1, drift = false } = opts;
    const r = rng(seed);
    const train = [], cal = [], test = [];
    for (let i = 0; i < 80; i++) train.push(makeEngine(r, "T" + (i + 1)));
    for (let i = 0; i < 25; i++) cal.push(makeEngine(r, "C" + (i + 1)));
    for (let i = 0; i < 60; i++) test.push(makeEngine(r, "E" + (i + 1)));
    const tr = rowsOf(train, 4);
    const ridge = fitRidge(tr.X, tr.y);
    // the "deep_trees" candidate grows deeper trees with tiny leaves: it memorises the training engines
    const gbm = candidate === "deep_trees" ? fitGBM(tr.X, tr.y, { trees: 80, depth: 8, rate: 0.3, minLeaf: 2 }) : fitGBM(tr.X, tr.y);

    // calibration residuals (or, for the flawed candidate, training residuals)
    const src = candidate === "deep_trees" ? tr : rowsOf(cal, 6);
    const ivl = intervalModel(src.X.map((x, i) => logRes(gbm(x), src.y[i])));

    // test: each engine is cut at a random point with true RUL between 5 and 140 cycles
    const rt = rng(seed + 101), items = [];
    for (const e of test) {
      const hi = e.life - 6, lo = Math.max(WINDOW - 1, e.life - 141);
      const t = lo + Math.floor(rt() * (hi - lo + 1)), x = features(e, t), truth = e.life - 1 - t;
      const p = gbm(x), b = ridge(x);
      items.push({ id: e.id, truth, base: b, pred: p, lo: ivl.at(p, 0.05), hi: ivl.at(p, 0.95) });
    }
    const rmse = k => Math.sqrt(items.reduce((s, it) => s + (it[k] - it.truth) ** 2, 0) / items.length);
    const near = items.filter(it => it.truth < 30);
    const metrics = {
      rmse_baseline: rmse("base"), rmse_model: rmse("pred"),
      interval_coverage_90: items.filter(it => it.truth >= it.lo && it.truth <= it.hi).length / items.length,
      late_prediction_rate_critical: near.length ? near.filter(it => it.pred - it.truth > 15).length / near.length : 0,
      n_near: near.length,
    };
    metrics.rmse_reduction_vs_baseline = metrics.rmse_baseline - metrics.rmse_model;

    // current fleet: 24 engines in service at three sites, true end of life unknown to the model
    const rf = rng(1000 + fleet), assets = [], mon = [];
    const shift = drift ? SENSORS.map((s, j) => (j === 3 ? 3.5 * s.noise : 0)) : null;
    for (let i = 0; i < 24; i++) {
      const site = SITES[i % 3];
      const e = makeEngine(rf, "ENG-" + (101 + i), site === "Esbjerg" ? shift : null);
      const cls = rf() < 0.25 ? "A" : rf() < 0.6 ? "B" : "C";
      const hi = e.life - 3, lo = Math.max(WINDOW + 19, Math.floor(e.life * 0.3));
      const t = lo + Math.floor(rf() * (hi - lo + 1));
      for (let k = 0; k < WINDOW; k++) mon.push(e.sens.map(v => v[k]));
      const pred = gbm(features(e, t));
      assets.push({ id: e.id, site, cls, age: t + 1, pred, lead: rf() < 0.3 ? Math.ceil(rf() * 6) : 0 });
    }
    // drift: each sensor's readings in the first 30 cycles of service (healthy state), fleet
    // versus training engines, so wear does not count as drift
    const ref = train.flatMap(e => Array.from({ length: WINDOW }, (_, k) => e.sens.map(v => v[k])));
    const drift_by_feature = SENSORS.map((s, j) => ({ name: s.name, psi: psi(ref.map(x => x[j]), mon.map(x => x[j])) }));
    metrics.drift_psi_max = Math.max(...drift_by_feature.map(f => f.psi));

    return {
      seed, candidate, fleet, drift,
      sizes: { train: train.length, cal: cal.length, test: test.length, rows: tr.X.length, residuals: ivl.n, monitoring_rows: mon.length },
      example: train[0], sensors: SENSORS, features: FEATURES,
      items, metrics, drift_by_feature: drift_by_feature.sort((a, b) => b.psi - a.psi),
      assets, interval: ivl,
    };
  }

  root.P3Model = { run, plan, verify, assetsOf, closed, CLASS, SITES, rng, psi, _internal: { makeEngine, features, fitRidge, fitGBM, intervalModel } };
})(typeof globalThis !== "undefined" ? globalThis : this);
