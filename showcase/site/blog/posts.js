/* Blog posts for the portfolio site. Plain HTML bodies, newest first.
   Facts in these posts come from the repository: project-state/DECISIONS.md, PROGRESS.md
   and the product decision logs. Numbers describe synthetic sample data unless a post says otherwise. */
window.POSTS = [
{
  slug: "ai-proposes-engine-decides",
  title: "The AI proposes. A deterministic engine decides.",
  date: "2026-12-13",
  product: "Onboarding Copilot",
  read: "5 min",
  summary: "Why the Onboarding Copilot never lets a language model write an invoice, and what it does instead.",
  body: `
<p class="lede">An e&#8209;invoice with a wrong VAT amount is not a typo. It is a legal document that gets rejected, or worse, paid. So the first design decision for the Onboarding Copilot was about what the AI is <em>not</em> allowed to do.</p>

<h2>The problem</h2>
<p>Every new trading partner sends invoices in their own export: semicolon CSV from a Danish ERP, SAP-style field names, one row per invoice, nested JSON. Someone has to map each column to the right term in the European standard (EN 16931) before anything can become a valid Peppol invoice. Done by hand, that takes days per partner, and one wrong column means rejected invoices.</p>

<h2>The rule: the model writes a spec, not an invoice</h2>
<p>The language model proposes a <b>mapping specification</b>: which source column feeds which business term, and which transform applies. It is a declarative JSON document, checked against a schema, with only 13 allow-listed transform functions. The model never produces XML, never invents constant values, and never touches amounts directly.</p>
<pre class="code"><code><span class="c">// one entry of a mapping spec</span>
{ <span class="k">"bt"</span>: <span class="s">"BT-131"</span>, <span class="k">"level"</span>: <span class="s">"line"</span>, <span class="k">"source"</span>: <span class="s">"Linjebeløb"</span>,
  <span class="k">"transforms"</span>: [{ <span class="k">"fn"</span>: <span class="s">"parse_decimal"</span>,
                  <span class="k">"args"</span>: { <span class="k">"decimal_separator"</span>: <span class="s">","</span> } }],
  <span class="k">"confidence"</span>: <span class="n">0.92</span>, <span class="k">"rationale"</span>: <span class="s">"Line amount, Danish header, comma decimals"</span> }</code></pre>
<p>A deterministic engine then executes that spec. The same input and the same spec give byte-for-byte the same UBL output, which is checked by hashing a canonical form of every invoice across runs.</p>

<h2>Validity is decided by the official rules</h2>
<p>Whether an invoice is valid is not the model's opinion. Four layers decide: the UBL 2.1 schema, the EN 16931 rules, the Peppol BIS 3.0 rules, and an amount reconciliation that recomputes every line, VAT group and total with exact decimals. The Schematron rules run in-process; before choosing that route, I checked it against the official Peppol unit tests and it matched all 369 expectations.</p>

<h2>A baseline the AI has to beat</h2>
<p>Before any model call, a plain baseline mapper scores each column on name similarity, data type and value patterns. It is fast, free and explainable. The AI drafting step is only worth its cost if it beats this baseline on the evaluation set, and the release gate enforces exactly that. If the model's answer is malformed twice, the product falls back to the baseline and says so.</p>

<h2>And a person approves</h2>
<p>Critical terms (amounts, VAT, dates, party identifiers) always need a person's confirmation. The model's confidence is a hint about where to look, not a permission to skip looking.</p>

<h2>What this cost, and what it bought</h2>
<p>This design is slower to build than "ask the model for XML". It bought three things that matter in finance: every invoice can be explained term by term, every change is auditable, and a model upgrade cannot silently break production, because the gate stops it.</p>
<p class="note-end">The page for this product runs the real pipeline output on synthetic sample files. The AI drafting step is built and waits for a model key; the page shows the baseline it must beat.</p>
`
},
{
  slug: "release-gate-policy-as-code",
  title: "A release gate a pull request can't talk its way past",
  date: "2026-12-15",
  product: "Release Gate",
  read: "4 min",
  summary: "Policy as code for AI releases: thresholds, hashed evidence, and why the policy is read from the base branch.",
  body: `
<p class="lede">"The new prompt looks better" is not a release decision. The Release Gate turns it into one: a pass or a fail per rule, with the evidence pinned to a hash.</p>

<h2>The problem</h2>
<p>AI changes ship through the same pull requests as everything else, but the usual checks (does it compile, do the unit tests pass) say nothing about whether the model got worse. Months later, nobody can show why a change went live or that it was safe.</p>

<h2>The policy is a file</h2>
<p>Each use case has a small YAML policy: which evidence must be attached, how much of the test data a person must have approved, and which metrics must clear which thresholds.</p>
<pre class="code"><code><span class="k">use_case_id</span>: <span class="s">p1-mapping</span>
<span class="k">mode</span>: <span class="s">enforcing</span>
<span class="k">requires</span>: [<span class="s">evaluation_report</span>, <span class="s">data_card</span>, <span class="s">prompt_version</span>, <span class="s">risk_assessment</span>]
<span class="k">labels</span>:
  <span class="k">min_approved_share</span>: <span class="n">1.0</span>
<span class="k">rules</span>:
  - <span class="k">id</span>: <span class="s">P1-R3</span>
    <span class="k">metric</span>: <span class="s">totals_reconciliation_rate</span>
    <span class="k">op</span>: <span class="s">"=="</span>
    <span class="k">threshold</span>: <span class="n">1.0</span>
    <span class="k">severity</span>: <span class="s">blocking</span></code></pre>
<p>In CI, <code>aigate check</code> reads the results of an evaluation run, applies the policy and posts the decision on the pull request. A blocking failure blocks the merge.</p>

<h2>Three details that make it trustworthy</h2>
<ul>
<li><b>The policy comes from the base branch.</b> Otherwise a pull request could lower its own threshold and approve itself in one commit.</li>
<li><b>Evidence must be hashed.</b> The gate only accepts an evaluation report, data card or risk assessment it can pin to a SHA-256 hash, so the bundle an auditor reads is the one that was checked.</li>
<li><b>Unconfirmed thresholds only warn.</b> A threshold nobody has justified yet is marked provisional. It reports, but it never blocks, until the decision log confirms it. That keeps the gate honest about what is known.</li>
</ul>

<h2>Gold labels before scores</h2>
<p>A score is only as good as its answer key. The policy refuses to trust any metric until people have approved the labels behind it. Today the project's labels are still drafts, so the real gate fails, however good the numbers look. That is the correct answer.</p>

<h2>Same decision in the browser</h2>
<p>The site lets you run the gate in your browser. To make sure that is not a mock, the page's JavaScript evaluator is checked against the Python gate in CI: same bundles in, same decisions out, on every sample case.</p>
`
},
{
  slug: "honest-uncertainty-risk-planner",
  title: "Never just one number: honest uncertainty in a maintenance plan",
  date: "2026-12-15",
  product: "Risk Planner",
  read: "5 min",
  summary: "How the Risk Planner turns remaining-life predictions with calibrated intervals into a plan crews can actually run.",
  body: `
<p class="lede">A model that says "this engine has 42 cycles left" is confidently wrong most of the time. A planner needs to know how wrong it might be.</p>

<h2>The problem</h2>
<p>Predictive maintenance usually stops at a prediction. But a list of predicted failures does not tell a planner what to fix first, or whether the crews, maintenance windows and spare-part lead times can absorb it.</p>

<h2>A baseline first</h2>
<p>The model has to beat ridge regression on the same features (the recent mean and slope of each sensor, and cycles run). If gradient-boosted trees can't beat a straight line on that, they don't ship. The release gate checks the error reduction against the baseline as a rule.</p>

<h2>Intervals that mean what they say</h2>
<p>Every prediction comes with an interval from <b>split conformal calibration</b>: engines held back from training show how far off the model tends to be, and that sets the width. If the interval says 90%, then on new engines like the calibration set, about 90% of true values should land inside it. The gate checks that coverage on the test engines instead of trusting it.</p>
<p>The same calibration gives the chance that an engine fails within the planning horizon. Multiply that by the cost of a failure and you get risk in euros, which is something a planner can rank.</p>

<h2>From risk to a plan</h2>
<p>The plan puts the riskiest engines into open maintenance windows, within crew capacity per site and day, and after parts can arrive. A separate checker re-verifies every constraint on the finished plan, so a scheduling bug shows up as a broken rule, not as a crew that doesn't exist. Safety-flagged assets need an explicit sign-off before a plan can be approved.</p>

<h2>No language model in this path</h2>
<p>Deciding which machine to service is a numeric, auditable problem. The Risk Planner keeps language models out of the risk and planning path entirely.</p>

<h2>What runs on the site</h2>
<p>The page generates a synthetic fleet in your browser, trains both models, calibrates the intervals, scores them against the true remaining life of test engines, and plans with a greedy scheduler. The built product is designed to train on NASA's public C&#8209;MAPSS data and plan with the OR&#8209;Tools CP&#8209;SAT solver. Every number on the page describes synthetic data, and it is labelled that way.</p>
`
}
];
