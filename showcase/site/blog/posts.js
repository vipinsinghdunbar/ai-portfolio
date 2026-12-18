/* Blog posts for the portfolio site. Plain HTML bodies, newest first. No dates are shown on the site.
   Posts publish under Vipin's name. Scheduled posts live in scheduled.js and appear on their due date.
   Any fact about the products comes from the repository (project-state/, docs/). No invented numbers. */
window.POSTS = [
{
  slug: "your-ai-demo-works-now-prove-it",
  title: "Your AI demo works. Great. Now prove it.",
  product: "Release Gate",
  read: "3 min",
  summary: "Every AI demo is perfect. So why do so many of them get worse the week after launch, and nobody notices?",
  body: `
<p class="lede">I have never seen a bad AI demo. Not once. The demo always works. The model always answers the one question it was shown the night before. Everyone claps.</p>

<p>Then it ships. Someone changes a prompt on a Tuesday because "it sounds friendlier now". Someone swaps the model because the new one is cheaper. And three weeks later a customer asks why the invoice total is wrong, and the honest answer is: we don't know when it started.</p>

<h2>The vibe check is not a test</h2>
<p>Most AI changes get approved the same way: a person tries five examples, nods, and merges. We would never ship a payment system like that. Why is it fine for the thing that writes to our customers?</p>
<p>Part of the reason is that AI output is fuzzy. There is no single right answer to "summarise this email". But a lot of AI work is not fuzzy at all. Did it pick the right invoice field? Did the predicted range contain the real value? Did the cost per request go up? Those you can count.</p>

<h2>So count them, every time</h2>
<p>That is the whole idea behind the Release Gate. Keep an answer key. Score every release against it. Write down the rules ("error must not go up", "costs stay under budget") as a small file, not as a feeling. Run it in CI, like any other test. If it fails, the change doesn't merge. If it passes, save the evidence, so in six months you can still answer "what did we check?"</p>
<p>It sounds boring. It is boring. That is the point. Boring is what you want between a new model and your customers.</p>

<h2>The uncomfortable questions</h2>
<ul>
<li><b>Who wrote the answer key?</b> If the AI helped write it, you are grading the student with its own homework.</li>
<li><b>Who is allowed to change the rules?</b> If the same pull request can lower the bar and then pass it, the bar is decoration. (The gate reads its rules from the main branch for exactly this reason.)</li>
<li><b>What happens when the gate is annoying?</b> Because it will be. The first time it blocks a release on a Friday, someone will ask to turn it off. Decide now what you'll say.</li>
</ul>

<h2>Where I'm not sure</h2>
<p>Using one AI to grade another AI is popular, and cheap. I don't trust it yet for anything that blocks a release. Maybe that's too cautious. But "the robot said the other robot did fine" is not a sentence I want to read in an audit.</p>
<p>So here's my question for you: in your team, who can say no to an AI release, and what do they look at before they do?</p>
`
},
{
  slug: "should-ai-press-send",
  title: "Should an AI ever press “send”?",
  product: "Onboarding Copilot",
  read: "3 min",
  summary: "AI agents can now do the whole job, start to finish. The interesting question is where we still want a person to click.",
  body: `
<p class="lede">The promise of AI agents goes like this: give it the task, go get a coffee, come back to a finished job. I like coffee. I'm less sure about the finished job.</p>

<h2>A wrong invoice is not a typo</h2>
<p>Take e&#8209;invoices. When a new customer joins, someone has to work out which column in their file is the invoice number, which is the VAT rate, which is the amount. Every company exports this differently. It's slow, dull work, which makes it a perfect job for AI.</p>
<p>But an invoice is a legal document. If the AI guesses "Beløb" is the total when it's actually the amount before tax, that invoice doesn't just look odd. It gets rejected. Or worse, it gets paid.</p>

<h2>Let the AI draft. Let the rules decide.</h2>
<p>In the Onboarding Copilot, the AI is allowed to do one thing: suggest which column means what. It never writes the invoice itself. A plain, predictable program does that, and the official European and Peppol rules check every single invoice. Then a person looks at the mapping, once per customer, and approves it.</p>
<p>Is that slower than a fully automatic agent? A little, the first time. But the approval happens once, and every invoice after that benefits from it. One click to save a thousand bad invoices feels like a good deal.</p>

<h2>Where should the click go?</h2>
<p>I don't think "always keep a human in the loop" is the answer either. Ask a person to approve 400 things a day and they stop reading by lunch. That's not oversight. That's a rubber stamp with a salary.</p>
<p>My rough rule: put the human where a mistake is expensive and rare, and where they can actually judge it. Approving a mapping: yes. Approving each of 10,000 invoices that already passed the rules: no.</p>

<h2>Questions I keep coming back to</h2>
<ul>
<li>If the AI is right 99% of the time, does the person checking it get lazy? (Probably. Then what?)</li>
<li>Who is responsible when an approved mapping turns out wrong: the AI, the builder, or the person who clicked?</li>
<li>Will customers trust "AI-checked" more or less than "checked by a person"? Ten years ago the answer was obvious. Now I'm not so sure.</li>
</ul>
<p>The agents are coming either way. The design question isn't "AI or human". It's where you put the one click that matters.</p>
`
},
{
  slug: "a-number-without-a-range",
  title: "A prediction without a range is just a confident guess",
  product: "Risk Planner",
  read: "3 min",
  summary: "Weather forecasters say “70% chance of rain”. Why do so many AI models just say “rain”?",
  body: `
<p class="lede">Imagine a weather app that says “It will rain at 14:12.” Very precise. Very confident. Almost always wrong. You'd delete it by Thursday.</p>
<p>Yet a lot of AI in industry works exactly like that. “This engine has 42 days left.” Not “somewhere between 30 and 55”. Just 42. As if the machine had read its own future.</p>

<h2>Why the single number hurts</h2>
<p>A maintenance planner can't do much with 42. Should they fix it next week to be safe? Wait a month? If they fix too early, they waste parts and crew time. Too late, and the engine breaks while it's working, which is the expensive kind of broken.</p>
<p>The number feels helpful. In practice it pushes the real decision back onto the person, minus the information they'd need to make it.</p>

<h2>Give the range. Then do the maths.</h2>
<p>The Risk Planner does something simple: every prediction comes with an honest range, and the range is checked. Hold back some engines the model has never seen, see how wrong it usually is, and set the width from that. If it says “90% of the time, the real answer is in here”, you can check whether that's true. On the site, it shows you.</p>
<p>Then the range turns into money: the chance of failing before the next window, times what a failure costs. Now the planner can rank the fleet by risk in euros, and fit the riskiest jobs into the crews and parts they actually have. An engineer still signs the plan.</p>

<h2>The honest part is the hard part</h2>
<p>A wide range looks worse in a sales demo. “Between 10 and 80 days” sounds like the model doesn't know much. Sometimes that's exactly the truth, and hiding it is how you end up with a confident model and a broken engine.</p>

<h2>So, some questions</h2>
<ul>
<li>When an AI tool gives you a single number, do you ever ask how sure it is? Does it even know?</li>
<li>Would your boss rather see a precise wrong answer or a vague right one? (Be honest.)</li>
<li>If AI vendors had to show their error ranges on the box, how many would still sell?</li>
</ul>
`
},
{
  slug: "bots-writing-cvs-for-bots",
  title: "Bots writing CVs for bots reading CVs",
  product: "Network Desk",
  read: "3 min",
  summary: "Job hunting has become an AI arms race. Maybe the smartest move is to step out of it and talk to a person.",
  body: `
<p class="lede">Somewhere right now, an AI is writing a cover letter. Somewhere else, another AI is reading it and deciding it's not good enough. No human has seen either one. This is called “applying for a job”.</p>

<h2>The arms race nobody wins</h2>
<p>AI made it nearly free to apply. So people apply to more jobs. So companies get more applications. So they use more AI to filter them. So people use more AI to get past the filter. Everyone is busier and nobody is happier. It's like two spam filters arguing.</p>
<p>Meanwhile, the oldest trick in hiring still works: someone who knows you says “you should talk to this person”. A warm introduction skips the whole robot queue.</p>

<h2>The problem is, you can't see your own network</h2>
<p>Most of us have hundreds of connections. Who among them can actually hire? Who could refer you? Who did you promise to message back in March? LinkedIn shows it as a feed. It's built for scrolling, not for planning.</p>
<p>Network Desk is my answer to that: sort your network by who can hire, who can refer and who's a peer, rank companies by how warm your way in is, and give you a short list for this week. It runs in your browser. Nothing gets uploaded, and it doesn't scrape anyone.</p>

<h2>But wait, isn't this just another AI?</h2>
<p>Fair question. Here's the difference I care about: it doesn't write the message for you, and it doesn't send anything. It tells you who to talk to and why. The talking is still yours. If AI is going to be in the job hunt, I'd rather it helped people have more real conversations, not fewer.</p>

<h2>Questions worth arguing about</h2>
<ul>
<li>If every CV is written by AI, what is a CV even for?</li>
<li>Should companies say when an AI rejected you? Would you want to know?</li>
<li>Is a referral fair? It helps people who already know people. AI didn't create that problem, but could it make it better, or just faster?</li>
</ul>
<p>I don't have neat answers. But if AI is going to be part of the job hunt, I'd like it to get people back in front of each other, not further apart.</p>
`
}
];

/* Upcoming posts, one every two weeks. Only the next one is shown on the site, as a teaser.
   A post moves into POSTS above when it is written and approved. */
window.UPCOMING = [
  {due:"2027-01-01",title:"My AI is 95% accurate. Which 5% is your invoice?",teaser:"Accuracy is an average. Your customer is not. On why the errors matter more than the score."},
  {due:"2027-01-15",title:"The prompt changed on Friday. Nobody told the tests.",teaser:"Prompts are code now. So why do they skip code review? A short plea for versioning the words."},
  {due:"2027-02-01",title:"Predictive maintenance: the model was right, the plan was wrong",teaser:"A good prediction that nobody can schedule is just an expensive warning. What turns a forecast into Monday's job list."},
  {due:"2027-02-15",title:"Do you need AI for that? A five-question test",teaser:"Sometimes the smartest AI decision is a spreadsheet rule. A quick way to tell before you spend the budget."},
  {due:"2027-03-01",title:"Your network is a database you never query",teaser:"Hundreds of connections, one search box, and a feed. What changes when you ask your network a real question."},
  {due:"2027-03-15",title:"“Human in the loop” is not a checkbox",teaser:"If the human just clicks Approve, the loop is decoration. Where people actually add judgement, and where they don't."},
  {due:"2027-04-01",title:"The EU AI Act, explained to someone who just wants to ship",teaser:"No legalese. What changes for teams building AI in Europe, and what you can already do this sprint."},
  {due:"2027-04-15",title:"Synthetic data: useful lie or dangerous shortcut?",teaser:"Fake data built every demo on this site. When that is honest engineering, and when it hides the real problem."},
  {due:"2027-05-01",title:"Users don't want an AI feature. They want Tuesday back.",teaser:"Nobody asks for a model. They ask for less busywork. Product lessons from watching what people actually do."},
  {due:"2027-05-15",title:"How I'd evaluate an AI agent before it books my flights",teaser:"Agents act, not just answer. A practical checklist for testing something that can spend your money."}
];
