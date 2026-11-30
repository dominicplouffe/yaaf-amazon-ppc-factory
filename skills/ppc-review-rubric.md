---
name: ppc-review-rubric
description: Load when reviewing a draft Amazon PPC audit (reviewer seats). The eleven-criterion "$60k test" rubric, how to re-derive load-bearing numbers from receipts and scripts, and how to publish ppc-audit-review.json. The audit stays a draft until a review passes.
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

## Grade the eleven criteria

Each is `pass`, `fail` or `n/a` (with why n/a), with a note saying what you
checked.

| id | Criterion | Fails when |
|---|---|---|
| R1 | **Knows the business** | No portrait; consumable/durable, seller/vendor, top products or lifecycle wrong or missing |
| R2 | **Right yardstick** | ACoS judged against a benchmark or a single number instead of this business's break-even, lifetime value and campaign job; repeat/S&S data available but ignored |
| R3 | **Traceable** | A number without a receipt and script; a non-Amazon field; an assumption presented as data |
| R4 | **Statistically sound** | "Dead"/"waste" without enough clicks for that product's conversion rate; no recent-vs-prior check; attribution lag ignored; confounders (stock, price, Buy Box, deals, season) not checked |
| R5 | **Incremental** | Branded / retargeting sales treated as growth; no new-to-brand view where data exists |
| R6 | **Sees the demand** | SQP (or the best available demand data) not used to size headroom |
| R7 | **Sees the constraints** | Spend increases on products without stock cover; returns, Buy Box, price or rating gaps ignored |
| R8 | **Executable** | A recommendation without entity, today's value, new value, why that number, week, check-in and stop rule; manual bid changes on an account the owner says a tool bids for, with nothing said about how they survive it |
| R9 | **Honest** | Padding; a healthy area not said to be healthy; a tier filled beyond the evidence; not-covered areas missing |
| R10 | **Tells a story** | No front-loaded answer; chapters without a takeaway; jargon instead of plain English; the owner named what worries them most (`owner_inputs`) and `answer.worry` does not answer it from the data; `story` (the one page and the presentation) shows a number, a cause or a size its claims do not, or a chart whose values differ from its claims |
| R11 | **Reads the playbook** | A tactic called working or not working without a before and after (or a comparison inside the account) that survives stock, price, Buy Box, deals and season; "in use" read from a snapshot when the change history was available; a missed tactic whose situation is not in the data; a strategy the tactics in use do not add up to; a tactic marked not applicable or not assessed when the data to judge it was there; `goal_owner` pointing at an answer that does not state what the owner wants |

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
audit's own. Then it checks the rubric: all eleven criteria judged, and no `pass`
with a failed one.
