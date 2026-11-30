---
name: ppc-playbook
description: Load in phase 4 of the audit, before judging how the account is run. The 14 strategies and 30 tactics account managers use, the two questions that give each tactic its verdict (is the situation present, has the account acted on it), where each shows in Amazon's data, what proves a tactic is working, how the strategy is read upward from the tactics in use, and what the platform refuses.
---

# How this account is run, and whether it is paying off

A dashboard tells the owner what their numbers are. It does not tell them what
their account is *built to do*. An account that negates every wasted click and
lets its best campaigns run out of budget at 14:00 is built to cut costs,
whatever anyone says about growth. Saying that, with proof, is often the
sentence the owner did not have.

The playbook below is how account managers describe their own work: 14
strategies and the 30 tactics that serve them. You do not go looking for a
tactic to praise. You ask the same two questions of the data for every one.

## Two questions, one verdict

1. **Is the situation present?** Every tactic is for a situation ("a
   profitable campaign runs out of budget while a weaker one does not"). Look
   for it in Amazon's data.
2. **Has the account acted on it?** Every tactic leaves a footprint: a
   negative keyword, a bid change, a modifier, a budget moved, a campaign of a
   certain kind.

| | The account acted | It did not |
|---|---|---|
| **Situation present** | in use: `working`, `not_working` or `unproven` | `missed` |
| **Situation absent** | `misapplied` | `not_applicable` |

- `working` — in use, and the account's own numbers show it paying off.
- `not_working` — in use, and the numbers show it costing money or sales.
- `unproven` — in use, but the data cannot yet show whether it pays. This is
  an honest answer and often the right one.
- `missed` — the situation is there and nothing has been done about it.
- `misapplied` — the tactic is in use where its situation is absent: a launch
  ramp on a two-year-old product, a top-of-search premium where top-of-search
  converts no better.
- `not_applicable` — no situation, no action. Say what you looked at.
- `not_assessed` — it could not be checked. For a tactic the connected source
  cannot reach, the platform writes this itself, in its own words: do not
  write those entries. For a tactic the source says it offers, you may write
  it only when you asked and the account has no such data (no hourly rows, no
  Brand Analytics for a vendor). Then add `tried`: what you asked the source
  for and what came back.

Finding that an account uses three tactics out of 30 is a complete answer. Do
not pad. A healthy account has many `not_applicable`.

**`not_applicable` is a finding, not a way out.** It says you looked and the
situation is not there. If you could not look, the verdict is `not_assessed`
with what you tried: telling an owner a tactic "does not apply" when nobody
could check is a false statement on their page.

## What each verdict rests on

Every verdict except `not_applicable` and `not_assessed` names, in `claims`, a
claim that rests on **the account's own data**: its evidence cites a receipt
or the platform's pull. A published source or the owner's answer shows nothing
about what the account does, so it cannot carry a verdict (it can sit beside
the claim that does). The claim's `kind` must fit the verdict:

| Verdict | Kind of claim that carries it | Also needs |
|---|---|---|
| `working` | `works` | `test: {method, result}` |
| `not_working` | `fix` or `risk` | `test: {method, result}` |
| `missed` | `opportunity`, `fix` or `risk` | |
| `misapplied` | `fix` or `risk` | |
| `unproven` | any kind that shows it in use | |

The money printed beside a tactic is the `monthly_usd` of the claim that
carries its verdict, not of anything else it cites.

## "In use" is an action, not a state

A snapshot shows where the account is, not what was done to it. Targets that
sit near one ACoS may have been bid there, or may have landed there. Decide
"in use" on evidence of the action:

- **The change history** (Amazon Ads change history, where the source offers
  it): bids, budgets, keywords, negatives and status, dated. It reaches back
  **90 days**, covers Sponsored Products and Sponsored Brands but **not
  Sponsored Display**, and does not say who made a change. Pull it with
  `data_fetch` early; most tactics are settled by it.
- **State that is itself the action**: a placement modifier that is set, a
  negative keyword that exists, an exact keyword matching a search term, a
  display campaign aimed at past viewers, an ad group that holds one match
  type.
- **The daily curves**: spend on a product falling as its stock fell; budgets
  rising before an event and falling after.

Older than the change history, and with no state to show it? Then say so:
`unproven`, with what would settle it.

**Ask whether a tool or an agency changes bids and budgets automatically**
(`ppc-audit-runbook`, question 4). The change history does not say who made a
change. Hundreds of small bid moves every day are a rule running, not a
manager's judgement: the tactic in use is then whatever the rule does, and the
question for its verdict is whether that rule's results pay, not whether each
move was wise. Say in the tactic's `why` when a verdict is about a tool's
behaviour. If the owner has not answered, read the rhythm of the changes
(same hour every day, every target at once) and say it is your reading.

## "Working" needs a before and after

`working` and `not_working` are the two verdicts the platform will not take on
your word. Each must name a claim that rests on the account's data and carries
`test: {method, result}`. Two tests count:

- **Before and after the change.** Find the date in the change history. Take
  the same number of days each side, leaving out the last three for attribution
  lag. Compare the metric the tactic is meant to move (the `Proves it` column
  below). `ppckit.rate_change(...)` says whether a rate moved by more than
  chance.
- **A comparison inside the account.** The campaigns, products or terms where
  the tactic was applied against those where it was not, over the same days.

Then try to break it, as for any claim (`ppc-statistics`): stock, price, Buy
Box, deals, season and other changes made the same week. If you cannot rule
them out, the verdict is `unproven`.

Tie the verdict to money where the data supports it: the claim's
`monthly_usd` is what puts a tactic at the top of its group on the page.

## The platform's first reading

`plugin_action(name="analysis")` writes `playbook` into `ppc-analysis.json`:

- `leads` — for each tactic the platform's pull can show: `situation`
  (present, absent, unknown), `in_use` (yes, no, unknown), the `evidence`
  sentence with its numbers, the `rows` behind it, a verdict it `suggests`
  where both answers are known, and `confirm`: what to check before believing
  it.
- `not_read` — the tactics its pull cannot show, with where to look.

These are leads, exactly like the standard checks: the same arithmetic for
every account, so two audits of one account start from the same place. They
are never a verdict. `suggests` is never `working`: the platform's pull has no
change history, so it cannot prove one. Read `confirm` and do what it says.

## Reading the strategy

Strategies are read **upward** from the tactics in use, never asserted:

1. List the tactics judged in use (`working`, `not_working`, `unproven`,
   `misapplied`).
2. The strategy most of them serve, weighted by the spend they touch, is
   `primary`. Up to two more go in `also`.
3. The platform refuses a strategy that no tactic in use serves.

One strategy, expanding to other channels and marketplaces (`s.expansion`),
cannot be read from one account at all: every tactic that serves it lies
outside the account. Do not name it; if it matters, put it in `questions`.

Then set it beside what the owner wants. Ask early (`ask_chairman`): *what are
you optimising for this year: growth, profit, rank, new customers?* Their
answer is an `owner_inputs` entry; `goal_owner` is its index. The page quotes
that answer in the owner's own words: you do not write the goal yourself, and
a `goal` field is refused.

- `fit: "matches"` — the account is built for the goal.
- `fit: "conflicts"` — it is built for something else. This is frequently the
  most valuable finding in the audit: "you want new customers; your account is
  built to cut waste."
- `fit: "unknown"` — the owner has not said, or no tactic is in use so there is
  no strategy to compare. Leave `goal_owner` out and put the question in
  `questions`. Never guess a goal, and never read one from a target somebody
  typed into a tool.

## What to write

```json
"playbook": {
  "strategy": {"primary": "s.efficiency", "also": ["s.profitability"],
               "why": "what in the account shows this is how it is run",
               "goal_owner": 0,
               "fit": "conflicts", "fit_why": "why, in a sentence"},
  "tactics": [
    {"id": "t.cut_bleeders", "verdict": "working", "claims": ["C6"],
     "why": "Where keywords that spend without selling were paused, wasted clicks are 0.7% of spend; where none was, 4.1%"},
    {"id": "t.daypart", "verdict": "not_applicable",
     "why": "Conversion by hour stays within 2 points all day"},
    {"id": "t.conquest_terms", "verdict": "not_assessed",
     "why": "The account has no search query performance data",
     "tried": "Asked for search query performance for the 60 days: no rows came back"}
  ]
}
```

`why` is one sentence the owner reads, with the number in it, in their words:
the thing that happens in their account, never the tactic's name. `why`,
`tried`, the strategy's `why` and `fit_why` are each **one line of plain
text**: a line break or a control character is refused, because the pages
print them as they are.

**Never name a brand, a competitor, a product line or a person in a tactic's
`why` beyond what the account's own data calls them, and never add one to the
playbook itself.**

## What the platform refuses

- No `playbook`, or a tactic the data can reach left without a verdict.
- Any verdict but `not_applicable` and `not_assessed` without a claim of the
  right kind that rests on the account's data (the table above).
- `working` or `not_working` whose claim carries no test.
- `not_assessed` on a tactic the source offers, without `tried`; any other
  verdict on a tactic the source cannot reach.
- A strategy no tactic in use serves, a strategy named twice, or `s.expansion`.
- A `fit` of matches or conflicts without `goal_owner`, or with no strategy
  named; a `goal` written by you.
- A line break or control character in `why`, `tried` or `fit_why`.

The claims behind `working` and `not_working` verdicts are load-bearing: the
reviewer must re-derive them, whatever their dollar value. A claim worth
$1,000 a month or more needs its test like any other, and if it is a `fix` or
an `opportunity`, a move in the plan that acts on it.

Cite the change history like any other pull: its columns (what changed, from
what, to what, when) and budget usage's are Amazon's records and are accepted
as evidence.

## The strategies

| id | Strategy | What it is |
|---|---|---|
| `s.profitability` | Grow profitably inside an ACoS target | Hold advertising to a cost-of-sale goal while sales grow, product by product. |
| `s.efficiency` | Cut waste and tighten efficiency | Stop paying for clicks that do not buy, and make every campaign controllable. |
| `s.scale` | Scale revenue and new customers | Grow total sales and the share of buyers who are new to the brand. |
| `s.brand_defense` | Defend the brand on its own terms | Keep competitors off the brand's own search terms and product pages. |
| `s.conquest` | Win share from competitors | Take clicks and sales on competitor and category terms. |
| `s.launch` | Launch new products | Get a new product its first sales, reviews and rank. |
| `s.rank` | Win and hold organic rank | Use advertising to earn organic position on the terms that matter, then spend less to keep it. |
| `s.retail_readiness` | Make every click convert | Fix what stops a shopper buying after the click: listing, price, stock and reviews. |
| `s.portfolio` | Put budget where it earns most | Shift money between products, campaigns and channels toward the best return. |
| `s.seasonality` | Win the peak events | Prepare for, ride and come down from retail events and seasonal demand. |
| `s.full_funnel` | Build demand above search | Reach shoppers before they search, with video, display and audiences. |
| `s.retention` | Grow repeat purchase | Bring buyers back and raise what a customer is worth over time. |
| `s.measurement` | Prove what advertising adds | Show the sales advertising really caused, and report it in terms the business trusts. |
| `s.expansion` | Expand to new channels and markets | Take what works to another marketplace, country or ad channel. |

## The tactics

For each: the situation it is for, what a manager who uses it does, where the
situation shows in Amazon's data, the footprint that shows it in use, and what
proves it is working. *Needs* is the data without which the platform marks it
`not_assessed`.

### `t.cut_bleeders` — Cut targets that spend without selling

- **When:** a keyword, target or search term passes a click threshold with no orders.
- **Do:** pause it or add it as a negative.
- **Serves:** `s.efficiency`, `s.profitability`.
- **Where the situation shows:** search-term and targeting reports: rows past the click floor with no orders.
- **In use when you see:** negative keywords and targets; paused zero-order targets; pauses and negatives in the change history.
- **Proves it:** wasted spend as a share of spend falling after the cuts, with sales holding.
- **Needs:** search terms that triggered the ads. Sharper with: keyword and target performance with bids, the history of changes to bids, budgets, keywords and status.

### `t.bid_to_target` — Bid each target toward its ACoS goal

- **When:** a target's ACoS sits above or below what its product can afford.
- **Do:** lower or raise its bid toward the goal.
- **Serves:** `s.profitability`, `s.efficiency`.
- **Where the situation shows:** targeting report: ACoS by target against the affordable ACoS for its job.
- **In use when you see:** bid changes in the change history that move against each target's ACoS; targets clustered near one ACoS.
- **Proves it:** targets that were bid down holding their sales, and targets bid up adding sales at or under the goal.
- **Needs:** keyword and target performance with bids. Sharper with: the history of changes to bids, budgets, keywords and status, Amazon's referral and fulfilment fees.

### `t.profit_targets` — Set ACoS goals from product margin

- **When:** what an order earns after fees differs between products.
- **Do:** give each product its own ACoS goal from its margin.
- **Serves:** `s.profitability`.
- **Where the situation shows:** fees and price by product: the spread of what an order earns after Amazon.
- **In use when you see:** ACoS by product that follows what each can afford, not one account-wide number.
- **Proves it:** ad spend on each product at or under the break-even its fees allow, across the range of product costs.
- **Needs:** Amazon's referral and fulfilment fees, ad performance by campaign, ad group and ad type. Sharper with: customer returns and return reasons, the catalog: what is sold, category, price, rating.

### `t.harvest` — Harvest converting search terms

- **When:** a search term converts in an automatic, broad or phrase campaign.
- **Do:** move it to exact match with its own bid and negate it where it came from.
- **Serves:** `s.scale`, `s.efficiency`.
- **Where the situation shows:** search-term report: converting terms not yet an exact keyword.
- **In use when you see:** exact keywords that match converting search terms, with negatives in the campaign they came from.
- **Proves it:** harvested terms selling more at the same or lower ACoS than where they were found.
- **Needs:** search terms that triggered the ads, keyword and target performance with bids. Sharper with: the history of changes to bids, budgets, keywords and status.

### `t.unnegate` — Lift negatives that block terms which sell elsewhere

- **When:** a negated search term or target sells at or under the goal in another campaign.
- **Do:** lift the negative where it blocks the term and retest it at a modest bid.
- **Serves:** `s.scale`, `s.profitability`.
- **Where the situation shows:** negative keywords and targets beside the search-term report: negated terms with orders at or under the goal in a campaign where they are not negated.
- **In use when you see:** negatives removed or archived in the change history, and the lifted terms buying clicks again in the campaign that had blocked them.
- **Proves it:** the lifted terms selling at or under the goal there, with the account's wasted spend not rising.
- **Needs:** search terms that triggered the ads, keyword and target performance with bids. Sharper with: the history of changes to bids, budgets, keywords and status.

### `t.expand_keywords` — Expand keyword and product coverage

- **When:** impressions flatten while ACoS is at the goal.
- **Do:** add new keywords and product targets.
- **Serves:** `s.scale`.
- **Where the situation shows:** impressions and impression share by week; searches the brand does not appear on.
- **In use when you see:** keywords and targets created in the window (change history, creation dates).
- **Proves it:** the new targets adding sales the old ones did not lose.
- **Needs:** keyword and target performance with bids. Sharper with: Brand Analytics search query performance, top-of-search impression share, the history of changes to bids, budgets, keywords and status, suggested keywords and bids.

### `t.auto_catchall` — Run an automatic catch-all campaign

- **When:** shoppers search in ways the account's keywords and targets do not cover.
- **Do:** run a low-bid automatic campaign across the advertised products, with the terms already harvested or cut negated in it, to find new converting searches.
- **Serves:** `s.scale`, `s.efficiency`.
- **Where the situation shows:** campaigns by targeting type: whether an automatic campaign covers the advertised products; converting search terms that no manual keyword or target holds.
- **In use when you see:** an enabled automatic campaign over the advertised products, bid under the manual campaigns, with negatives for the terms they already hold.
- **Proves it:** the catch-all bringing new converting search terms at or under the goal, and those terms then harvested into manual campaigns.
- **Needs:** ad performance by campaign, ad group and ad type, keyword and target performance with bids. Sharper with: search terms that triggered the ads, budgets, bidding strategies and multipliers.

### `t.placement` — Pay more for the placements that convert

- **When:** top-of-search converts better than the rest.
- **Do:** raise that placement's modifier and lower the base bid; take the modifier off a placement that converts no better than the rest.
- **Serves:** `s.profitability`, `s.rank`.
- **Where the situation shows:** placement report beside each campaign's placement modifiers: conversion and ACoS by placement, read against the premium its modifier pays.
- **In use when you see:** placement bid adjustments set on the campaigns where top-of-search wins; a modifier on a placement that converts no better than the rest is the tactic misapplied, and the fix is the modifier, not the keywords.
- **Proves it:** the favoured placement taking more of the spend at an ACoS under the rest's.
- **Needs:** performance by placement, budgets, bidding strategies and multipliers. Sharper with: the history of changes to bids, budgets, keywords and status.

### `t.daypart` — Bid by time of day

- **When:** conversion drops at certain hours or budget runs out before evening.
- **Do:** lower bids in the weak hours so budget lasts into the strong ones.
- **Serves:** `s.efficiency`.
- **Where the situation shows:** hourly performance: conversion by hour, and the hour budgets run out.
- **In use when you see:** bids or budgets that change by hour (schedule rules, hourly change history).
- **Proves it:** spend moving into the hours that convert, with daily ACoS falling.
- **Needs:** performance by hour. Sharper with: budgets, bidding strategies and multipliers, the history of changes to bids, budgets, keywords and status, budget usage and what running out of budget missed.

### `t.budget_shift` — Move budget to campaigns that cap out

- **When:** a profitable campaign runs out of budget while a weaker one does not.
- **Do:** move budget from the weak campaign to the capped one.
- **Serves:** `s.portfolio`, `s.scale`.
- **Where the situation shows:** serving hours and budget usage by campaign, beside each campaign's ACoS.
- **In use when you see:** budget changes in the change history: up on capped winners, down on weak ones.
- **Proves it:** the funded campaign serving all day at an ACoS still under the account's.
- **Needs:** ad performance by campaign, ad group and ad type, budgets, bidding strategies and multipliers. Sharper with: budget usage and what running out of budget missed, the history of changes to bids, budgets, keywords and status.

### `t.hero_focus` — Concentrate spend on hero products

- **When:** a few products drive most of the sales.
- **Do:** put spend behind them and thin it on the long tail.
- **Serves:** `s.portfolio`, `s.profitability`.
- **Where the situation shows:** sales by product: the share the top fifth of products makes.
- **In use when you see:** the same products' share of ad spend at or above their share of sales.
- **Proves it:** hero products growing total sales, not only ad sales, as spend concentrates.
- **Needs:** ad performance by campaign, ad group and ad type, total sales, organic included (for TACoS). Sharper with: the catalog: what is sold, category, price, rating, inventory, inbound and days of cover.

### `t.brand_defense` — Hold the top of branded search

- **When:** competitors appear on the brand's own terms or branded share slips.
- **Do:** raise coverage on branded exact terms and the brand's own product pages.
- **Serves:** `s.brand_defense`.
- **Where the situation shows:** search query performance on brand terms: the brand's click and purchase share.
- **In use when you see:** spend on the brand's own name and product pages; top-of-search share on them.
- **Proves it:** the brand's share of clicks and purchases on its own terms holding or rising.
- **Needs:** search terms that triggered the ads. Sharper with: Brand Analytics search query performance, top-of-search impression share, competitors: who wins the searches, their price and rating.

### `t.branded_cap` — Cap branded spend that buys sales you would get anyway

- **When:** branded ads take sales organic results would have won.
- **Do:** cap branded spend and test pulling it back.
- **Serves:** `s.measurement`, `s.profitability`.
- **Where the situation shows:** the share of spend on the brand's own name, beside total sales.
- **In use when you see:** a branded budget cap or a holdout (branded spend cut on some terms for a set time).
- **Proves it:** total sales holding when branded spend was cut: the test itself.
- **Needs:** search terms that triggered the ads. Sharper with: total sales, organic included (for TACoS), Brand Analytics search query performance, the history of changes to bids, budgets, keywords and status.

### `t.conquest_products` — Target weaker competitor product pages

- **When:** a competitor's product has a higher price or weaker reviews.
- **Do:** advertise on its product page.
- **Serves:** `s.conquest`.
- **Where the situation shows:** competitors' price and rating beside the brand's own, from the catalog.
- **In use when you see:** product targets on products the brand does not sell.
- **Proves it:** those targets selling at an ACoS the acquisition job can afford.
- **Needs:** keyword and target performance with bids. Sharper with: competitors: who wins the searches, their price and rating, the catalog: what is sold, category, price, rating, new-to-brand orders.

### `t.conquest_terms` — Push share on category terms

- **When:** the brand's share of a category term is low.
- **Do:** raise bids on it with the product that converts best.
- **Serves:** `s.conquest`, `s.rank`.
- **Where the situation shows:** search query performance: share of impressions, clicks and purchases by term.
- **In use when you see:** bids and top-of-search share on those terms rising.
- **Proves it:** the brand's click and purchase share on those terms rising.
- **Needs:** Brand Analytics search query performance. Sharper with: keyword and target performance with bids, top-of-search impression share, the history of changes to bids, budgets, keywords and status.

### `t.launch_ramp` — Run a launch ramp at a looser ACoS

- **When:** a new product has no reviews or rank.
- **Do:** run automatic and exact campaigns at a looser ACoS for a set window.
- **Serves:** `s.launch`.
- **Where the situation shows:** products new to the catalog, with few ratings.
- **In use when you see:** campaigns for those products started near their release, at an ACoS above the account's.
- **Proves it:** ratings, sessions and organic sales growing, and the ACoS coming down after the window.
- **Needs:** the catalog: what is sold, category, price, rating, ad performance by campaign, ad group and ad type. Sharper with: total sales, organic included (for TACoS), Buy Box, ratings and listing state, Brand Analytics search query performance.

### `t.rank_push` — Buy top-of-search until rank moves

- **When:** a priority term ranks low organically.
- **Do:** hold top-of-search share until organic rank moves, then ease off.
- **Serves:** `s.rank`, `s.launch`.
- **Where the situation shows:** Amazon does not report organic rank; the brand's impression and click share on the term in search query performance stands in for it.
- **In use when you see:** high top-of-search modifiers and impression share held on a few terms.
- **Proves it:** organic sales on the product rising while its ad spend on the term falls.
- **Needs:** Brand Analytics search query performance. Sharper with: top-of-search impression share, performance by placement, total sales, organic included (for TACoS).

### `t.stock_guard` — Pull back ads when stock runs low

- **When:** a product's stock cover falls below a threshold.
- **Do:** cut its bids or pause its ads until it is back in stock.
- **Serves:** `s.retail_readiness`, `s.efficiency`.
- **Where the situation shows:** days of cover by product: stock over recent daily units.
- **In use when you see:** spend on a product falling as its cover falls; ads paused while it is out.
- **Proves it:** no spend on days a product was out of stock, and no stockout bought early.
- **Needs:** inventory, inbound and days of cover, ad performance by campaign, ad group and ad type. Sharper with: the history of changes to bids, budgets, keywords and status.

### `t.buybox_guard` — Pause ads when the Buy Box is lost

- **When:** a product loses the Buy Box or its price jumps.
- **Do:** pause its ads until it is back.
- **Serves:** `s.retail_readiness`.
- **Where the situation shows:** Buy Box percentage and price by product, by day where the data has it.
- **In use when you see:** ads paused or spend falling on the days the Buy Box was lost.
- **Proves it:** no spend on a product while it did not hold the Buy Box.
- **Needs:** Buy Box, ratings and listing state. Sharper with: ad performance by campaign, ad group and ad type, the history of changes to bids, budgets, keywords and status.

### `t.fix_listing` — Fix the listing before adding spend

- **When:** clicks are healthy but conversion is well below the account's other products.
- **Do:** fix images, title, price and reviews before raising spend.
- **Serves:** `s.retail_readiness`.
- **Where the situation shows:** sessions and units by product; rating; purchase share against click share.
- **In use when you see:** spend held or lowered on the weak listings while they are fixed.
- **Proves it:** the product's conversion rising after the listing changed.
- **Needs:** Buy Box, ratings and listing state. Sharper with: the catalog: what is sold, category, price, rating, total sales, organic included (for TACoS), Brand Analytics search query performance.

### `t.peak_ramp` — Ramp budgets into an event and cool after

- **When:** a retail event falls in or near the window.
- **Do:** raise budgets and bids ahead of it and bring them down after.
- **Serves:** `s.seasonality`.
- **Where the situation shows:** daily spend and sales around the event's dates.
- **In use when you see:** budgets and bids raised before the event and lowered after (change history, budget rules, the daily spend curve).
- **Proves it:** ACoS during the event no worse than before, and spend back down after it.
- **Needs:** ad performance by campaign, ad group and ad type. Sharper with: budgets, bidding strategies and multipliers, the history of changes to bids, budgets, keywords and status, total sales, organic included (for TACoS).

### `t.remarket` — Remarket to shoppers who looked and left

- **When:** shoppers view a product and do not buy.
- **Do:** show them the product again with display or video.
- **Serves:** `s.full_funnel`, `s.retention`.
- **Where the situation shows:** product page views beside orders; the path to purchase where it is available.
- **In use when you see:** Sponsored Display or DSP campaigns aimed at viewers and cart-leavers.
- **Proves it:** those campaigns bringing orders that are new, not ones search would have won.
- **Needs:** ad performance by campaign, ad group and ad type. Sharper with: Amazon DSP campaigns, Amazon Marketing Cloud queries, new-to-brand orders.

### `t.upper_funnel` — Add video and display to build demand

- **When:** search demand is capped or branded search is flat.
- **Do:** run video and display to people who have not searched yet.
- **Serves:** `s.full_funnel`, `s.scale`.
- **Where the situation shows:** impression share near its ceiling on the main terms; branded search volume flat.
- **In use when you see:** video, display or DSP spend aimed at shoppers who have not searched.
- **Proves it:** branded search volume and new-to-brand orders rising after the spend began.
- **Needs:** ad performance by campaign, ad group and ad type. Sharper with: Amazon DSP campaigns, new-to-brand orders, Brand Analytics search query performance, Amazon Marketing Cloud queries.

### `t.new_to_brand` — Shift spend toward new-to-brand buyers

- **When:** growth comes mostly from existing customers.
- **Do:** move spend to the terms and audiences that bring new buyers.
- **Serves:** `s.scale`.
- **Where the situation shows:** new-to-brand share of orders by campaign and by term.
- **In use when you see:** spend moving toward the campaigns with the highest new-to-brand share.
- **Proves it:** the cost of a new customer under what one is worth over time.
- **Needs:** new-to-brand orders. Sharper with: repeat customers (Brand Analytics), Amazon Marketing Cloud queries, Amazon DSP campaigns.

### `t.repeat` — Re-engage buyers at the reorder window

- **When:** a product is bought again on a cycle.
- **Do:** reach past buyers when they are due to reorder.
- **Serves:** `s.retention`.
- **Where the situation shows:** repeat purchase behaviour: the share of customers who come back, by product.
- **In use when you see:** audiences of past buyers; Subscribe & Save enrolment pushed on the listing.
- **Proves it:** the repeat rate or subscription share rising on the products reached.
- **Needs:** repeat customers (Brand Analytics). Sharper with: Subscribe & Save subscriptions and retention, Amazon DSP campaigns, Amazon Marketing Cloud queries.

### `t.tacos_guard` — Hold spend when total sales do not follow

- **When:** ad sales grow but total sales do not.
- **Do:** hold spend and check whether ads are replacing organic sales.
- **Serves:** `s.measurement`, `s.profitability`.
- **Where the situation shows:** ad sales and total sales, the window's second half against its first.
- **In use when you see:** spend held flat while ad sales outgrew total sales.
- **Proves it:** TACoS steady or falling while total sales grow.
- **Needs:** ad performance by campaign, ad group and ad type, total sales, organic included (for TACoS). Sharper with: Brand Analytics search query performance, the history of changes to bids, budgets, keywords and status.

### `t.restructure` — Split campaigns so each has one job

- **When:** campaigns mix products or match types so bids cannot be controlled.
- **Do:** split them into single-purpose campaigns.
- **Serves:** `s.efficiency`.
- **Where the situation shows:** match types per ad group; the same search term bought by several campaigns.
- **In use when you see:** ad groups that hold one match type each; campaigns created to replace mixed ones.
- **Proves it:** the split campaigns holding sales at a lower ACoS than the mixed ones did.
- **Needs:** keyword and target performance with bids. Sharper with: search terms that triggered the ads, the history of changes to bids, budgets, keywords and status.

### `t.anomaly_response` — Find the cause before reacting to a swing

- **When:** a metric moves sharply from one day to the next.
- **Do:** find what changed before touching bids.
- **Serves:** `s.measurement`.
- **Where the situation shows:** daily spend, sales and ACoS: days far outside the usual range.
- **In use when you see:** what was changed in the days after a swing, from the change history.
- **Proves it:** swings followed by few, targeted changes rather than account-wide bid moves.
- **Needs:** ad performance by campaign, ad group and ad type. Sharper with: the history of changes to bids, budgets, keywords and status, inventory, inbound and days of cover, Buy Box, ratings and listing state.

### `t.review_cadence` — Review performance against goals on a schedule

- **When:** the account is reviewed on a regular cadence.
- **Do:** report against its goals with what changed and why.
- **Serves:** `s.measurement`.
- **Cannot be read from the account:** how an account is reviewed is how its managers work, and is not recorded in the account. The platform marks it `not_assessed`.

### `t.new_channel` — Take proven products to the next channel

- **When:** the brand sells on one marketplace or in one country.
- **Do:** start on the next with the products that already sell.
- **Serves:** `s.expansion`.
- **Cannot be read from the account:** an audit reads one account in one marketplace, so other marketplaces and channels are not in its data. The platform marks it `not_assessed`.
