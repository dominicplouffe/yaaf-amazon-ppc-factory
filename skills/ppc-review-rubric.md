---
name: ppc-review-rubric
description: Load when reviewing a draft Amazon PPC audit (reviewer seats). The seventeen-criterion "$60k test" rubric, how to re-derive load-bearing numbers from receipts and scripts, and how to publish ppc-audit-review.json. The audit stays a draft until a review passes.
---

# Reviewing an audit: the $60k test

You did not write this audit, and you are not here to improve its prose. You
are the brand manager's advocate and the numbers' skeptic. Your job is to find
what is wrong before he does. Agents overrate their own work; a separate,
skeptical reviewer is how that is caught.

## Re-derive the numbers

For every **load-bearing** claim (its monthly dollars are $1,000 or more, or it
is in the top three, the economics page or a scale tier):
1. Open its evidence: the receipts (pulled files) and the script.
2. Re-run the script, or write your own from the receipt file, and compute the
   number independently.
3. Record what you got. A difference over 5% (or over the claim's own stated
   range) fails the claim.

## Grade the seventeen criteria

Each is `pass`, `fail` or `n/a` (with why n/a), with a note saying what you
checked.

| id | Criterion | Fails when |
|---|---|---|
| R1 | **Knows the business** | No portrait; consumable/durable, seller/vendor, top products or lifecycle wrong or missing |
| R2 | **Right yardstick** | The owner gave a target and it is not the yardstick; with none given, ACoS judged against a benchmark or a single number instead of the account's own range by campaign job; repeat/S&S data available but ignored; any yardstick built from fees, product cost, margin or break-even (this is an ad audit, not a P&L); a growth goal answered with an audit about savings |
| R3 | **Traceable** | A number without a receipt and script; a non-Amazon field; an assumption presented as data |
| R4 | **Statistically sound** | "Dead"/"waste" without enough clicks for that product's conversion rate; no recent-vs-prior check; attribution lag ignored; confounders (stock, price, Buy Box, deals, season) not checked |
| R5 | **Incremental** | Branded / retargeting sales treated as growth; no new-to-brand view where data exists |
| R6 | **Sees the demand** | SQP (or the best available demand data) not used to size headroom |
| R7 | **Sees the constraints** | Spend increases on products without stock cover; returns, Buy Box, price or rating gaps ignored |
| R8 | **Executable** | A recommendation without entity, today's value, new value, why that number, week, check-in and stop rule; manual bid changes on an account the owner says a tool bids for, with nothing said about how they survive it |
| R9 | **Honest** | Padding; a healthy area not said to be healthy; a tier filled beyond the evidence; not-covered areas missing |
| R10 | **Tells a story** | No front-loaded answer; chapters without a takeaway; jargon instead of plain English; the owner named what worries them most (`owner_inputs`) and `answer.worry` does not answer it from the data; `deck` (the presentation and the one page) shows a number, a cause or a size its claims do not, a chart whose values differ from its claims, or one fact with two numbers |
| R11 | **Reads the playbook** | A tactic called working or not working without a before and after (or a comparison inside the account) that survives stock, price, Buy Box, deals and season; "in use" read from a snapshot when the change history was available; a missed tactic whose situation is not in the data; a strategy the tactics in use do not add up to; a tactic marked not applicable or not assessed when the data to judge it was there; `goal_owner` pointing at an answer that does not state what the owner wants |

| R12 | **Follows the owner** | An answer in `owner_inputs` not recorded as a directive, or recorded as a weaker one than he gave ("don't talk about cost" as a note); the read-back missing from `deck.told`; a finding that argues with what he said instead of asking him once; his target replaced by one the audit derived; the profile contradicting what he said about his business |
| R13 | **Tells him something new** | Read `deck.read` and the finding slides as the owner: would he, or a competent in-house PPC manager, already know it from the console? Fails when fewer than three findings are news, when the obvious is dressed as insight (a high-ACoS campaign, zero-order terms, missing negatives), or when the deck is a vitamin brand's story fitted onto a business that does not work that way |
| R14 | **Numbers agree** | Walk the deck slide by slide. Fails when a figure on a slide is not its claim's (beyond rounding); one fact shows two numbers anywhere across the slides, the upside, the plan and the cover; parts do not add to their whole; a period is wrong or missing ("two years" over one); a chart puts two measures on one axis; an upside figure is more than its claims prove; anything is called waste without 30 days, 100 clicks and the period before |
| R15 | **Read in five minutes** | Read it cold, once, as the owner. Fails when the titles alone do not tell the story; two slides make one point; a sentence needs another slide to make sense ("the day-14 read shows how much"); a slide carries more than he can take in ten seconds; a complex finding is told in words alone, with no real case from the account showing it happen (`example`), or its example is the most extreme case dressed as typical; the deck never says what acting on it is worth, or says it without a claim |
| R16 | **Says what to do and why** | Take each insight slide and ask the owner's two questions: what do we do on Monday, and what do I get? Fails when an insight's `act.do` is vague ("look at bids") or is not what its moves do; its `gain` is not good for *him* (a metric moved, not sales, buyers or cost); a cut on a repeat-buyer business rests on the first order's ACoS with no new-buyer check; a sales drop is met with cuts before the deck says why it dropped; his TACoS ceiling has room while sales fall and the deck chose for him instead of setting both paths in front of him; shoppers who click and do not buy are answered with bids |
| R17 | **Plain words, every slide earns its place** | Read it as a smart owner who reads at grade 10, in his second language. Fails when a word needs a dictionary or a PPC course (leak, bucket, headroom, halo, incremental, TOS, CVR) or one thing is called by two names; a slide title says something its chart, takeaways and example do not show; a background slide sets up no finding and no move and is not in the appendix; a slide is there to look complete; a small number is dressed up as a headline |

For R16, read only the "What we do" and "What you get" lines, slide by
slide, then open the moves they name: a brand manager must be able to do each
one on Monday. For R17, read the titles, then each slide's body: the title
says what the body shows, or the slide is returned.

For R14, record what you traced in `slides`: one entry per slide of the
deck, `ok` or `fix`, with a note naming the figures and their claims. The
gate refuses a review that skips a slide, and a pass that leaves one to fix.
`deck.rounds` says two passes were made before you: check that what they say
was fixed is fixed.

For R12, take each `owner_inputs` answer and find its directive, then search
the pages for what it forbids, in other words than the gate's list: the gate
catches "margin"; you catch "what each rug leaves you". For R13, cover the
claim text and read only the slide titles: name, for each, who could have
found it in ten minutes. Return the audit if the answer is "anyone".

For R11, open `playbook` in the audit and take the verdicts worth the most
first. For each `working` and `not_working`, re-run the test its claim names.
For each `missed`, check the situation is really there. Sample the
`not_applicable` and `not_assessed` ones: is the reason true, and for
`not_assessed`, did the pull in `tried` really come back empty? Read the strategy
against the list of tactics in use: would you have named the same one? An
honest `unproven` passes; a confident `working` on thin evidence does not.

## Verdict

`pass` only when every criterion is `pass` or justified `n/a` **and** every
load-bearing claim re-derived within tolerance. Otherwise `return`, and say
exactly what to fix — the claim id, the number you got, the check that is
missing. Do not soften it.

## Publish

`artifact_put` `ppc-audit-review.json`:

```json
{"subject_sha256": "<sha256 of the ppc-audit.json version you reviewed>",
 "verdict": "pass" | "return",
 "criteria": {"R1": {"verdict": "pass", "note": "..."}, "...": {}},
 "slides": [{"id": "S1", "verdict": "ok" | "fix",
             "note": "47% is C2's; the trend's last column is C2's October"}],
 "rederived": [{"claim": "C3", "value": 6310,
                "note": "re-ran analysis/budget.py on receipt ..."},
               {"claim": "C5", "matches": true, "note": "a forecast: re-ran the backtest"}],
 "summary": "what must change, or why it passes"}
```

`value` is the number you got. The platform compares it with what the audit
itself reported for that claim (within 5%); a number you write as "reported"
is not read. A load-bearing claim with no dollar figure takes `"matches": true`
once your reading agrees. `plugin_describe` shows this shape too.

The platform refuses a review of a version that is not the latest audit, a
review by a seat that published that audit's exact content, a `pass` that
skips a load-bearing claim, and a `pass` whose number is more than 5% from the
audit's own. Then it checks the rubric: all seventeen criteria judged, every slide checked, and no `pass`
with a failed one.
