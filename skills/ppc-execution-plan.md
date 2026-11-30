---
name: ppc-execution-plan
description: Load when turning findings and scale tiers into a plan a brand manager can execute - exact Amazon changes with today's and new values, bid and budget math, harvest-and-negate pairs, staged weekly rollout, check-ins with expected ranges, stop rules, and the change sheet / bulk file.
---

# From "spend $10k more" to what someone clicks

A forecast nobody can execute is worth nothing. Every line of the plan is an
Amazon change a person can make in Campaign Manager or by bulk upload.

## A move

Each move in the report carries:

| Field | Example |
|---|---|
| action | `budget` · `bid` · `placement` · `bidding_strategy` · `keyword_add` · `negative_add` · `target_add` · `pause` · `campaign_create` · `listing` · `inventory` · `test` |
| entity | campaign / ad group / keyword / target name **and Amazon ID** from the data |
| today → change to | daily budget $150 → $210 |
| why this number | "runs out of budget at 14:00 (serving 14.2 h); past $210 the marginal ACoS exceeds 28%" |
| expected monthly | +$1,800 spend, +$6,400 sales (range from the backtest) |
| week | 1, 2, 3… of the rollout |
| check | day 10: serving ≥ 20 h, extra sales $1.5k-2.1k, ACoS ≤ 31% |
| stop rule | after 14 days and 60+ extra clicks, ACoS > 34% → budget back to $150 |
| claims | the claim ids that justify it |

## The same move, as data a skill can act on

The platform ships skills that make the moves in Claude with an Amazon Ads
connector. A skill does not read your sentences; it reads these fields, and the
gate refuses an Amazon change without them:

```json
"set":   {"field": "daily_budget", "from": 150, "to": 210},
"check": {"day": 10, "expect": "serving 20h+, ACoS under 31%",
          "metric": "acos", "op": "<=", "value": 31},
"stop":  {"metric": "acos", "op": ">", "value": 34, "min_clicks": 60, "then": "undo"}
```

- **set**: the one field the change writes. `from` is the value Amazon has
  now, exactly as the data shows it: the skill reads it live and skips the move
  if it differs. `to` is the value it writes, never more. For something new
  (keyword, target, negative, campaign) `from` is `null`. Fields:
  budget → `daily_budget`; bid, keyword_add, target_add → `bid`; placement →
  `placement_adjustment` (0-900, percent); bidding_strategy → `bidding_strategy`
  (`down_only`, `up_and_down`, `fixed`); pause → `state` (`enabled` →
  `paused`); negative_add → `state` (`null` → `enabled`); campaign_create →
  `daily_budget`.
- **check**: your sentence, plus the one number that decides it: `metric`
  (`spend_per_day`, `ad_sales_per_day`, `acos`, `orders`, `clicks`, `cpc`,
  `total_sales_per_day`, `refund_rate`, `units_per_session`,
  `serving_hours`), `op` (`<` `<=` `>` `>=`), `value`, and `of` when it is not
  the entity's own (`account`, `advertised_asins`). Percents are written as 40
  for 40%.
- **stop**: the same, plus `then` (`undo` puts `set.from` back, `pause` pauses
  it) and the minimum `min_clicks` / `min_orders` before it may fire. Keep
  `stop_rule` as the sentence the owner reads.
- **A test that switches campaigns off and on** carries
  `set: {"field": "state", "from": "enabled", "to": "paused"}` and
  `schedule: {"off_weeks": [1, 3, 5, 7]}`; its `check` is read as the on-weeks
  average minus the off-weeks average.
- **Fill every Amazon ID.** A move without the IDs a skill needs (the campaign
  for a budget, the keyword or target for a bid, campaign and ad group for
  anything new) is listed for a person to do by hand.

## Who, or what, makes the change

Ask the owner whether a tool or an agency changes bids and budgets
automatically (`ppc-audit-runbook`, question 4). The answer shapes the plan:

- **Nothing automatic.** Moves are changes a person makes, as below.
- **A tool sets bids.** A manual bid change is overwritten by the next run, so
  it is not a move. The move is the setting that drives the tool (action
  `other`: what to set, where, to what), or taking the keyword or campaign out
  of the tool first and saying so in `why`. Budget, negative, structure and
  placement moves are still manual unless the owner says the tool owns them.
- **An agency makes the changes.** Write the plan so it can be handed over:
  nothing that depends on a judgement only you made.
- **No answer.** Say in `assumptions` that the plan assumes changes are made
  by hand, and in each bid move's `stop_rule` that a bid found changed back is
  the sign of a tool.

## The math behind the numbers

- **Bid for a target cost per order:** max CPC = order value × conversion rate
  × target ACoS (`ppckit.bids.target_bid`). Use the shrunk conversion rate,
  the product's order value, and the target for the campaign's *job*.
- **Budget for a capped campaign:** today's budget × 24 / serving hours is
  full-day; the forecast says how much of that is worth buying
  (`ppckit.bids.budget_for_full_day`).
- **Placement multiplier:** set it so the effective top-of-search bid reaches
  the bid the formula gives for top-of-search conversion
  (`ppckit.bids.placement_multiplier`). Remember up-and-down bidding can
  double it again.
- **Harvest:** exact keyword in the right campaign at the formula bid, **plus**
  a negative exact in the source campaign.
- **Negative:** only for terms that passed `ppc-statistics`; phrase negatives
  only when every variant they block is irrelevant.

## Rollout

Do not move all the money on day one; stage it so each change can be read:
- **Week 1:** budget increases on capped winners (fastest signal, least risk).
- **Week 2:** bids and placement multipliers.
- **Week 3:** new keywords and targets (they need time to learn).
- **Tests:** their own budgets and end dates, starting when the base is stable.
Read results 3+ days after the period ends (attribution lag).

## Check-ins and stop rules

Each move's expected range comes from its forecast and the backtest miss. Set
the stop threshold where it would rarely trigger by chance if the move were
working (e.g. ACoS beyond the upper end of the range after enough clicks for
the kit's `clicks_needed`). The stop rule protects the owner: every move either
proves itself or is switched off within about two weeks, with only that move's
spend at risk.

## The change sheet

The platform writes a change sheet (workbook tab and CSV) from the moves in
Amazon's bulk-operation vocabulary: Product, Entity, Operation, Campaign ID,
Ad Group ID, Keyword ID / Product Targeting ID, Campaign Name, Ad Group Name,
State, Daily Budget, Bid, Keyword Text, Match Type, Placement, Percentage.
Fill every ID from the data; a move without IDs cannot be bulk-uploaded and is
listed for manual change. Tell the owner to compare headers with a bulk file
downloaded from his own account before uploading.

## Sources

- Bulk operations: create / update / archive operations and columns: https://www.helium10.com/blog/bulk-files-update/
- Diminishing returns when scaling budgets: https://pare.so/blog/amazon-ppc-scaling-diminishing-returns-high-performing-campaigns-2026
