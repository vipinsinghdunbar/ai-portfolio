/* Scheduled blog posts. Each one appears on the site on its due date (checked in the visitor's browser),
   newest first, with no further step. Until then only the next one is shown, as an "Up next" teaser.
   Same rules as posts.js: no dates shown, no invented numbers about the products. */
window.SCHEDULED = [
{
  due: "2027-01-01",
  slug: "95-percent-accurate-which-5-is-your-invoice",
  title: "My AI is 95% accurate. Which 5% is your invoice?",
  product: "Onboarding Copilot",
  read: "3 min",
  summary: "Accuracy is an average. Your customer is not. On why the errors matter more than the score.",
  body: `
<p class="lede">"95% accurate" is the AI version of "the restaurant is mostly clean". It sounds great until you ask which part isn't.</p>

<p>An average hides everything interesting. If an invoice mapper gets the customer name wrong, someone fixes it in a minute. If it gets the VAT amount wrong, someone has a long conversation with an accountant. Both count as one error. They are not the same error.</p>

<h2>Ask where the misses land</h2>
<p>Before I look at a score, I want to know three things. Which fields does it miss? Does it miss them on every file, or on one strange customer? And when it misses, does anything catch it before it leaves the building?</p>
<p>That last one is the real test. In Onboarding Copilot the AI only suggests a mapping. The official rules check every invoice afterwards, and the fields that carry money or tax are flagged as critical for a person to confirm. The AI is allowed to be wrong. The invoice is not.</p>

<h2>Better questions than "how accurate is it?"</h2>
<ul>
<li>What does a wrong answer cost, field by field?</li>
<li>Is it better than the boring, non-AI baseline? If not, why are we paying for it?</li>
<li>What happens on the day it's wrong, and who notices first: you, or your customer?</li>
</ul>

<p>A high score is nice. A system that survives its own mistakes is better. Which one is your team measuring?</p>
`
},
{
  due: "2027-01-15",
  slug: "the-prompt-changed-on-friday",
  title: "The prompt changed on Friday. Nobody told the tests.",
  product: "Release Gate",
  read: "3 min",
  summary: "Prompts are code now. So why do they skip code review? A short plea for versioning the words.",
  body: `
<p class="lede">Somewhere right now, someone is editing a prompt in a web console, adding "please be concise", and shipping it to every customer. No review. No test. Just vibes and a save button.</p>

<p>We would never let anyone edit production code like that. But a prompt is production code. It decides what the product says, what it refuses and what it costs. It just happens to be written in English.</p>

<h2>Treat the words like code</h2>
<p>Put prompts in the repository. Review them in pull requests. Give each one a version, so that when something changes you can point at the line that changed it. And run the same answer key against every new version, the way you'd run tests against new code.</p>
<p>That's what a release gate is for. It doesn't care whether you changed the model, the prompt or the temperature. Something changed, so it scores the release again, and the rules decide.</p>

<h2>The objections I hear</h2>
<ul>
<li><b>"It slows us down."</b> So does explaining to a customer why the assistant suddenly speaks only in bullet points.</li>
<li><b>"Prompts are too fuzzy to test."</b> Some outputs are fuzzy. Many aren't. Start with the ones that aren't.</li>
<li><b>"It was a tiny change."</b> They are always tiny changes. That's what makes them dangerous.</li>
</ul>

<p>Where do your prompts live today: in the repo, or in someone's browser tab?</p>
`
},
{
  due: "2027-02-01",
  slug: "the-model-was-right-the-plan-was-wrong",
  title: "Predictive maintenance: the model was right, the plan was wrong",
  product: "Risk Planner",
  read: "3 min",
  summary: "A good prediction that nobody can schedule is just an expensive warning. What turns a forecast into Monday's job list.",
  body: `
<p class="lede">The model said the engine would wear out in about three weeks. It was right. The engine broke in three weeks. Nobody fixed it, because nobody had a crew free.</p>

<p>This is the part of predictive maintenance that rarely makes the slides. Predicting failure is a data problem. Preventing it is a planning problem. Most projects solve the first and assume the second will sort itself out.</p>

<h2>A forecast is not a plan</h2>
<p>A planner needs more than "about three weeks". They need to know how sure the model is, what a failure would cost compared with a planned job, which site has a crew, which days the hangar is closed and when the parts arrive. Leave any of that out and the prediction becomes a dashboard someone glances at on Mondays.</p>
<p>That's why Risk Planner predicts life left with a range, turns it into risk in euros, and then builds a plan that fits real crews, windows and parts. An engineer still signs it.</p>

<h2>Questions worth asking your maintenance AI</h2>
<ul>
<li>Does it give a range, or just one confident number?</li>
<li>Who turns its output into actual jobs, and how long does that take?</li>
<li>When it says "fix this first", can it explain why in euros?</li>
</ul>

<p>Is your team's model feeding a plan, or just feeding a chart?</p>
`
},
{
  due: "2027-02-15",
  slug: "do-you-need-ai-for-that",
  title: "Do you need AI for that? A five-question test",
  product: "Release Gate",
  read: "3 min",
  summary: "Sometimes the smartest AI decision is a spreadsheet rule. A quick way to tell before you spend the budget.",
  body: `
<p class="lede">The most underrated AI decision is "no". It's cheap, it's fast, and it never hallucinates.</p>

<p>I have killed AI ideas of my own because a plain rule did the job better. It never feels heroic. It always saves money. Here is the test I use before anything gets a model.</p>

<h2>Five questions</h2>
<ol>
<li><b>Can you write the rule down?</b> If a person can explain it in three sentences, code it. Don't train it.</li>
<li><b>Does the input change shape a lot?</b> Messy, varied input, like a hundred invoice formats, is where AI earns its keep.</li>
<li><b>What does a wrong answer cost?</b> If it's high, you'll need checks around the AI anyway. Price those in.</li>
<li><b>Is there a baseline?</b> If you can't say what the non-AI version scores, you can't say the AI is better.</li>
<li><b>Who maintains it in a year?</b> Models drift, prompts rot, vendors change prices. A rule just sits there being correct.</li>
</ol>

<h2>When the answer is yes</h2>
<p>Then do it properly: keep the AI to the part that needs judgement, let rules handle the rest, and make it beat the boring baseline before it ships. That's the pattern behind everything on this site.</p>

<p>What's one AI feature you've seen that should have been an if-statement?</p>
`
},
{
  due: "2027-03-01",
  slug: "your-network-is-a-database",
  title: "Your network is a database you never query",
  product: "Network Desk",
  read: "3 min",
  summary: "Hundreds of connections, one search box, and a feed. What changes when you ask your network a real question.",
  body: `
<p class="lede">You have hundreds of connections. You have spoken to maybe twenty of them this year. The rest sit there like a database nobody ever runs a query against.</p>

<p>Meanwhile you send applications into the void and wait. The person who could introduce you to the hiring manager is three clicks away, buried under a post about someone's morning routine.</p>

<h2>Ask it a real question</h2>
<p>"Who do I know at this company?" is a start. Better questions: who there could hire me, who could refer me, and who's a peer who'd tell me what the team is really like? And for the companies where I know nobody, who in my network knows someone?</p>
<p>That's what Network Desk does with your LinkedIn data. It reads your profile, asks what you want (a new job, a step up, a stronger network), and sorts the people who can help, inside your network and beyond it. Then it drafts the message and reminds you to follow up, because the follow-up is where most people give up.</p>

<h2>The awkward part</h2>
<p>None of this works if the message is spam. A tool can find the right person. It can't make you worth replying to. Be specific, be short, and ask for twenty minutes, not a job.</p>

<p>If you queried your network today, what would you ask it?</p>
`
},
{
  due: "2027-03-15",
  slug: "human-in-the-loop-is-not-a-checkbox",
  title: "“Human in the loop” is not a checkbox",
  product: "Onboarding Copilot",
  read: "3 min",
  summary: "If the human just clicks Approve, the loop is decoration. Where people actually add judgement, and where they don't.",
  body: `
<p class="lede">Every AI product now has a human in the loop. In a lot of them, the human's job is to click a green button forty times a day while thinking about lunch.</p>

<p>That isn't oversight. It's a person-shaped rubber stamp. And when something goes wrong, the report will say "a human approved it", as if that settles anything.</p>

<h2>Make the human's job real</h2>
<p>A person adds value when they're asked about the few things that matter, with enough context to decide. Show them less, not more. In Onboarding Copilot a person approves a mapping once per customer, and the fields that carry money and tax are flagged for them. Everything else is checked by rules that don't get tired.</p>

<h2>Three signs your loop is decoration</h2>
<ul>
<li>The approval rate is basically 100%, every day.</li>
<li>The reviewer can't see why the AI suggested what it did.</li>
<li>Nobody has ever been thanked for saying no.</li>
</ul>

<p>If the human never disagrees, either the AI is perfect or the human isn't really looking. Which do you think it is in your team?</p>
`
},
{
  due: "2027-04-01",
  slug: "eu-ai-act-for-people-who-want-to-ship",
  title: "The EU AI Act, explained to someone who just wants to ship",
  product: "Release Gate",
  read: "4 min",
  summary: "No legalese. What changes for teams building AI in Europe, and what you can already do this sprint.",
  body: `
<p class="lede">I am not a lawyer. You probably aren't either. But if you build AI in Europe, the AI Act is coming for your backlog, so here's the version I wish someone had told me.</p>

<h2>The short version</h2>
<p>The Act sorts AI by risk. Most everyday features face light rules. Systems used in sensitive areas, like hiring, credit or safety, count as high-risk, and their rules apply from December 2027. High-risk means you must be able to show how the system was tested, what data it used, how people oversee it and what happened at each release.</p>
<p>Notice what that list is. It's not exotic. It's good engineering, written down.</p>

<h2>What you can do this sprint</h2>
<ul>
<li><b>Keep an answer key</b> and score every release against it.</li>
<li><b>Write your release rules down</b> as a file, not a habit.</li>
<li><b>Save the evidence</b> of each release: scores, data and model cards, with a hash so nobody can quietly edit them later.</li>
<li><b>Name a human</b> who can say no, and give them the context to do it.</li>
</ul>
<p>That's roughly what the Release Gate on this site does. Not because a regulation said so, but because "why did this go live?" deserves a better answer than a chat thread.</p>

<h2>The honest worry</h2>
<p>Some teams will produce beautiful compliance paperwork for systems nobody actually tests. Paper isn't proof. The test is.</p>

<p>Is your team treating the Act as paperwork, or as a reason to finally test properly?</p>
`
},
{
  due: "2027-04-15",
  slug: "synthetic-data-useful-lie",
  title: "Synthetic data: useful lie or dangerous shortcut?",
  product: "Risk Planner",
  read: "3 min",
  summary: "Fake data built every demo on this site. When that is honest engineering, and when it hides the real problem.",
  body: `
<p class="lede">Confession: every demo on this site runs on fake data. The engines never existed. The invoices were never sent. The network is fictional. I label all of it, and I'd do it again.</p>

<h2>Why fake is fine (sometimes)</h2>
<p>Synthetic data lets you build and test the whole pipeline before anyone hands you a real export. It lets visitors try a product without uploading anything private. And it lets you create the nasty edge cases, like a credit note or a missing field, on purpose.</p>

<h2>Why fake is dangerous (often)</h2>
<p>Synthetic data is exactly as clever as the person who made it. If I generate engines that wear out the way I expect, my model will learn what I expect, and look brilliant. Real engines don't read my code. Real customers don't either.</p>
<p>The trap is reporting results on synthetic data as if they were real. A model that scores well on data you invented has passed a test you wrote the answers to.</p>

<h2>My rules</h2>
<ul>
<li>Label it, everywhere it appears.</li>
<li>Use it to test the pipeline, not to prove the model.</li>
<li>Get real data before making any claim about real outcomes.</li>
</ul>

<p>Where have you seen synthetic results quietly presented as real ones?</p>
`
},
{
  due: "2027-05-01",
  slug: "users-want-tuesday-back",
  title: "Users don't want an AI feature. They want Tuesday back.",
  product: "Network Desk",
  read: "3 min",
  summary: "Nobody asks for a model. They ask for less busywork. Product lessons from watching what people actually do.",
  body: `
<p class="lede">No customer has ever said "I'd like a transformer-based assistant, please". They say "I spend every Tuesday copying numbers from one screen to another, and I hate it".</p>

<p>The best product lesson I've learned came from a request we didn't build. Clients asked for a new feature. When we looked closer, almost nobody was using the one they already had. So we dropped the request and built what they actually needed. That stuck with me longer than most things I've shipped.</p>

<h2>Watch, don't just ask</h2>
<p>People describe their work the way they think it should look. Watching shows you how it really goes: the spreadsheet on the side, the sticky note, the copy-paste ritual. That's where the useful AI ideas hide, in the boring, repeated steps.</p>

<h2>Then make the AI invisible</h2>
<p>The best AI features don't announce themselves. The invoice is just valid. The plan just fits the crews. The message to the right person is just drafted. If users have to learn "how to talk to the AI" first, you've given them a new Tuesday job.</p>

<p>What's the Tuesday task in your team that nobody has asked anyone to fix?</p>
`
},
{
  due: "2027-05-15",
  slug: "evaluate-an-ai-agent-before-it-books-flights",
  title: "How I'd evaluate an AI agent before it books my flights",
  product: "Release Gate",
  read: "4 min",
  summary: "Agents act, not just answer. A practical checklist for testing something that can spend your money.",
  body: `
<p class="lede">A chatbot that's wrong gives you a bad answer. An agent that's wrong gives you a non-refundable flight to Billund on Christmas Day.</p>

<p>Agents act. They click, book, send and pay. So "does it answer well?" isn't the test any more. The test is "what does it do when things go sideways?"</p>

<h2>My checklist</h2>
<ul>
<li><b>A dry-run mode.</b> Let it plan the whole trip without spending anything, and check the plan.</li>
<li><b>Hard limits it can't talk its way around.</b> A budget, a list of allowed actions, and nothing outside it.</li>
<li><b>An answer key of nasty cases.</b> Sold-out flights, wrong dates, a typo in the destination. Score it on those, not on the happy path.</li>
<li><b>A person for anything irreversible.</b> Searching is fine. Paying needs a yes.</li>
<li><b>A trail.</b> Every step it took, and why, saved where you can read it later.</li>
</ul>

<h2>Same idea, new costume</h2>
<p>None of this is new. It's what you'd ask of any system that touches money: test it against cases you know the answer to, write the rules down, and keep a human on the final step. Agents just make it urgent.</p>

<p>What's the first thing you'd let an agent do on its own, and the first thing you never would?</p>
`
}
];
