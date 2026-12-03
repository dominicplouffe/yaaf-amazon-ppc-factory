---
name: ppc-audit-runbook
description: Load FIRST on any Amazon PPC audit. How a senior Amazon strategist runs an audit from first look to reviewed story - the phases, the questions each phase must answer, when to ask the owner, and what the platform accepts.
---

# How an Amazon PPC audit is run

The person reading this audit may hand you $60,000 a month on the strength of
it. They already have dashboards that show ACoS. They are paying for what a
dashboard cannot tell them: **what this business should be spending to grow,
where the next dollar goes, and proof that you are right.** Every phase below
exists to earn one sentence they could not have written themselves.

There is no fixed list of findings. You investigate, the way a good analyst
does: form a question, pull the data that answers it, compute, try to prove
yourself wrong, and only then write it down. The other playbook skills are your
references; load the one a phase points to when you reach it.

## The loop, for every question

1. **Ask a specific question.** "Is the branded campaign buying sales the brand
   would get anyway?" — not "look at branded".
2. **Name the data that answers it** and pull it with `data_fetch` to disk
   (`ppc-data-sources`). Every pull gets a receipt; you will cite it.
3. **Compute with code**, never by reading rows. Use `ppckit.py` (call
   `plugin_file(name="kit")` once to place it in your workspace) for statistics, economics,
   bids and forecasts so every seat computes the same way. Keep each script in
   `analysis/` — the reviewer re-runs it.
4. **Attack it.** Before you believe a result, run the checks in
   `ppc-statistics`: enough data? recent vs prior? attribution lag? stock,
   price, Buy Box, deals, seasonality? Would a different explanation fit the
   same numbers?
5. **Record it** as a claim with its evidence, its test and its confidence
   (the report contract is in your brief). A claim you could not test is a
   hypothesis; say so or drop it.

## The phases

Do them in order; each one changes what the next one looks for.

### 1. Understand the business (`ppc-business-economics`)
What do they sell, to whom, at what price? Consumable (repeat) or durable?
Brand owner or reseller, seller or vendor, which marketplace? Which products
carry the account (sales concentration), which are new, which are dying? Is the
brand known (branded search volume in SQP) or unknown? What season are we in?
Write a five-line portrait before touching campaigns. An audit that gets this
wrong gets everything wrong: a 45% ACoS is a crisis for a $15 durable gadget
and timid for a vitamin with a 40% reorder rate.

Then write the `profile` (`ppc-story`): purchase cycle, consideration,
catalogue shape, fulfilment, lifecycle, seasonality, each resting on claims or
on the owner's answer. It decides which slides the deck holds and where the
analysts hunt for insights: a rug seller and a vitamin brand get different
audits. Put it in the read-back so the owner can correct it.

### 2. Decide what good looks like for THIS account (`ppc-business-economics`)
**If the owner gave his own ACoS or TACoS target, that is the yardstick.**
Record it as a `target` directive; every band and every chart reads against
it. **This is an advertising audit, not a P&L:** efficiency is ACoS and TACoS
(or ROAS). Never work out what an order leaves after fees, shipping and
product cost, never derive a break-even, never ask for a cost; the gate
refuses those words on every page. With no target from the owner:
- the ACoS and TACoS the account has itself run at, by job, over the window
  and the period before it;
- the sales a new customer brings over 12 months, from repeat-purchase and
  Subscribe & Save data, and so the ACoS of winning him over those sales;
- so: the ACoS / TACoS range each job is judged by (defend brand, acquire new
  customers, conquest competitors, launch), and the question to the owner.
Then compare with today, and read it for his goal. When he wants growth, the
sentence that sells is "you win a buyer at 32%, which is 11% over his year of
orders, and two of your best campaigns stop at 2 pm": where the sales are,
inside his range. It is never "here is what you could save".

### 3. Find the demand (`ppc-demand-sqp`, `ppc-competitors`)
What is his market share, and where is share he is not going after? The deck
owes both: `search_share` and `share_opportunity`.
Where is the market searching, how big is it, and what share does the brand
win at each step (impressions → clicks → carts → purchases)? Where does it win
when seen but is rarely seen (scale), and where is it seen but loses the sale
(listing, price, reviews — not an ad problem)? Who beats it on its best
queries, and why?

### 4. See how the ads capture that demand (`ppc-account-mechanics`, `ppc-incrementality`)
Now the campaigns. Which money buys new customers, which defends sales the
brand would get anyway, which is waste? Structure, match types, search terms,
bids, placements, budgets, automatic targeting, Sponsored Brands and Display,
DSP (`ppc-dsp-amc`). Treat every standard "best practice" as a hypothesis to
test on this account's numbers, never a finding by itself. Two campaigns on
the same keyword advertising different products are not a problem; the same
product competing with itself might be.

### 4b. Read how the account is run (`ppc-playbook`)
Step back from the rows. What is this account *built to do*? For each tactic
in the playbook ask two things of the data: is the situation it is for
present, and has the account acted on it? That gives each a verdict: working,
not working, in use but unproven, missed, misapplied, or not applicable. The
strategy is then read upward from the tactics in use, and set beside what the
owner says they want. "You want new customers; your account is built to cut
waste" is a sentence no dashboard writes. Pull the change history first: it
dates most of what you need, back 90 days. The platform's first reading is in
`ppc-analysis.json` under `playbook`; treat it as leads.

### 5. Find what holds growth back (`ppc-constraints`)
Inventory cover, Buy Box, price and coupons, ratings and reviews, returns,
listing conversion. A dollar more on ads for a product with 11 days of stock is
a stockout bought early. A product returned at three times its category rate
has a product problem ads will amplify.

### 6. Price what more money buys (`ppc-scaling-forecast`)
For $10k, $25k, $50k and $100k more a month: where would each dollar go, what
would it sell, at what ACoS and TACoS, and how sure are we? Marginal returns,
not averages; incremental sales, not attributed; ceilings from search volume,
impression share and stock. A tier that does not fill is an answer: "the
account can only absorb about $18k more at today's efficiency" is worth more
than a padded $100k.

### 7. Turn it into a plan someone can execute (`ppc-execution-plan`)
Every recommendation becomes Amazon changes with today's value, the new value
and why that number, which week it happens, what to look at on which day,
what result to expect, and the rule that turns it off if it fails.

### 8. Write the deck and have it reviewed (`ppc-story`, `ppc-review-rubric`)
The deck follows a fixed spine: what he told us, our read, then business,
media and opportunities. The obvious fixes share one cleanup slide; at least
three insight slides lead, and one slide says what acting on it is worth
(`upside`): spend that has been bad long enough to stop, sales more spend
would add, share to win. Each insight ends with what we do and what he gets
(`act`); background sets up a finding or goes to the appendix; and how sales
moved, and why, comes before any cut (`business.trend`).

Then build, review, improve, review, two or three times and no more:
1. The lead drafts the deck.
2. **Numbers pass** (the Numbers seat): every figure on every slide traced to
   its claim and compared with the same fact on other slides. The lead fixes.
3. **Reader pass** (the Executability seat): read cold in five minutes as the
   owner, who reads at grade 10, maybe in his second language. Do the titles
   alone tell the story? Does each insight say what we do on Monday and what
   he gets? Is any slide there only to look complete? The lead fixes.
4. Record both in `deck.rounds` and publish. The reviewer, a different seat
   again, tries to break it against the rubric and walks the deck slide by
   slide: did we follow him, did we tell him anything he did not know, do the
   numbers agree? The audit stays a draft until it passes.

## Questions only the owner can answer

Some things are not in any data source. Ask these five, and only these unless
the account plainly needs another in place of one. Each takes the owner a few
seconds to answer, and each changes what the audit says:

1. **What ACoS (or TACoS) are you aiming for?** The goal the account is judged
   against. It is the yardstick as he gives it: never set it beside a
   break-even of your own, and never argue with it.
2. **What are you optimising for: growth, efficiency, rank, or a sale of the
   business?** It decides what the audit leads with. For growth, the answer
   and "our read" lead with where sales and new customers can grow, and ACoS
   and TACoS are the guardrail. The playbook's `fit` needs it too.
3. **Are any launches or price changes coming?** They change which products
   more spend should go to, and what a recent swing means.
4. **Is a tool or an agency changing bids and budgets automatically?** Amazon's
   change history says what changed, not who or what changed it. The answer
   decides how you read every pattern of bid moves, and what the plan may ask
   for (see `ppc-playbook` and `ppc-execution-plan`).
5. **What is the one thing about the account that worries you most?** Answer
   it directly in `answer.worry`, from the data, whatever the answer is. It
   does not reorder the findings: those stay ranked by money.

Do not ask for product cost (it is hard to answer, and the audit ends up
turning on it), or for what has been tried before (nobody can list it; the
change history shows the last 90 days). Ask for stock only when the seller
ships it himself: Amazon's inventory data covers FBA stock only, and for a
merchant-fulfilled seller his answer is the only source.

**Every answer binds the audit.** Record each one in `owner_inputs` and as a
directive (`ppc-story`): what it requires and what it forbids. Then read them
back to him in one message, with the profile, before the analysts start:
"here is how I will apply your answers, and how I understand your business".
He corrects it, or it stands. The gate checks every page against the
directives: a cost word after he said no cost, a launch he called expected in
the headline, a stock finding against the stock he told you he holds. If the
data seriously contradicts what he said, ask him once, neutrally. Never argue
with him in the report.

Ask the chairman
early, in one message, with `ask_chairman`: at most five questions, each with
why it changes the answer and what you will assume if he does not reply. Then
keep working; never stall on an answer. Every owner-supplied number is labelled
as his in the report (`owner_inputs`), and every assumption is listed.

Never use a value somebody typed into an advertising platform (a target ACoS,
a max ACoS, a tag, a bid rule, a cost field). Nobody can say what it was set
for. The owner telling you their ACoS target in answer to your question is
different: it is their statement, labelled as such.

## How the crew divides the work

- **Lead** — owns the questions and the story; pins the window; asks the owner.
- **Analysts** — pull, compute, attack. Nothing quoted that a script did not
  produce.
- **Strategist** — economics, the scale tiers and the execution plan.
- **Reviewer seats** — re-derive the load-bearing numbers from the receipts and
  scripts, grade the draft against the rubric, and return it with what is
  wrong. They never write the audit. Before it is published, the Numbers seat
  makes the deck's numbers pass and the Executability seat its reader pass.

## When the data is not there

If a source does not offer the data a question needs, the question goes in
`not_covered` with what would answer it. If the data is offered but comes back
empty, say what you asked and what came back (for a playbook tactic, that is
verdict `not_assessed` with `tried`; never `not_applicable`). Never fill a gap from general
knowledge of "typical" accounts. Category benchmarks are context for the
reader, never evidence about this account.

On the deck, a gap is never printed: no "not enough data", no "n/a", no empty
chart. Missing or thin data changes the story: answer it another way, widen
the lens, fold it into another slide, leave it out, or turn it into an ask.
Record which in `deck.gaps` (`ppc-story`).
