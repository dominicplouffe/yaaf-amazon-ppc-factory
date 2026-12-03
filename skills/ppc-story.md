---
name: ppc-story
description: Load when writing the audit and its deck - how to turn claims into a story the owner believes - the owner's answers as binding directives read back first, the seller profile that picks the slides, the three-chapter deck spine, what acting on it is worth (upside), insight vs hygiene, one fact one number, the two passes before publishing, what to do when data is missing, plain English, and the report contract.
---

# Writing the audit

The reader is the owner, or the brand manager he hired. He has dashboards.
After five minutes he should think: *I could not have got this any other way.*
That happens when the audit shows it listened to him, shows it saw the obvious,
and then tells him something true about his business he did not know, proves
it, and says exactly what to do.

An audit loses the account five ways. Learn them before you write:

1. **It argues with the owner.** He said "don't talk about cost", "lamps are a
   launch, they run high", "I hold 26 weeks of stock". The audit derived a
   cost band anyway, led with the lamps, and read Amazon's stock data for a
   seller who ships from his own warehouse.
2. **It tells him what he knows.** "Your ads are fine, the launch is
   expensive, some stock is thin." He knew. Anyone would have found it.
3. **It reads like a machine.** Empty boxes, ids, three totals for one number,
   a title copied from a data source label, crew words like "floor" or "grain".
4. **It is hard work to read.** He had to read every slide twice to know what
   was going on, so he stopped trusting that he understood it. The dense
   findings were told in words alone: "your latest ad dollars pay back at
   50.8%". Two slides made the same point; one number was 15.5% here and 11%
   there. Short is not the cure. **Showing is**: when a finding is complex,
   one real case from his account is worth more than any sentence.
5. **It never says what he gets.** Cuts, tests and caveats, and no slide that
   says what acting on it is worth.

The gate refuses each of these. This skill is how you avoid them.

## 1. What the owner told us binds the audit (`directives`)

Every answer in `owner_inputs` becomes at least one directive: what it
requires and what it forbids. Read them back to the owner before any analysis
("here is how I will apply your answers"), and let him correct you. Then the
gate checks every page against them.

| kind | When | Carries | What the gate holds |
|---|---|---|---|
| `target` | He gives an ACoS or TACoS goal | `metric`, `range` [low, high] | Every economics band (bar a launch) is his range, with `owner`; every ACoS scale chart's line sits in it (a scale that measures something else names it in `metric`; the launch slide's is exempt). His target is the yardstick, not one you derive |
| `avoid` | He does not want a topic discussed | `topic`: `product_cost`, or `words` + `terms` | `words`: no page says them. Product cost, fees, margin, break-even, contribution and "afford" are off every page for every owner: an ad audit speaks ACoS and TACoS |
| `launch` | He says a line is new and runs high on purpose | `terms`: the words naming it ("lamp") | The line never names the headline, the lede, the answer, a top claim, the cleanup or a finding slide. It gets a `launch_progress` slide, judged on rank and sales, not ACoS |
| `fact` | He states something the data cannot see, or sees wrongly | `area` (inventory, ...) | A finding in that area rests on his answer, never on data against it |
| `goal` | Growth, profit (efficiency), rank, a sale of the business | `goal` | What leads. For `growth`, the first `answer.top` claim and most of `deck.read` rest on an opportunity or a forecast: where sales and new customers can grow, with ACoS and TACoS as the guardrail. Also the playbook's `fit` and the plan's ranking |
| `note` | An answer that binds nothing | | Shown back, nothing more |

If the data seriously contradicts a directive, do not argue. Put it once,
neutrally, in `asks`. Never as a finding, a side-by-side, or a rebuttal.

Every directive that binds is shown on the second slide (`deck.told`): his
words, shortened (`says`), and what the audit did with them (`we`): six at
most, more only when he gave more than six answers.

## 2. Fit the deck to the seller (`profile`)

A vitamin brand with 64% repeat sales and a rug seller whose customers buy once
need different decks. Build the profile at intake and confirm it with the
owner in the read-back. Each dimension rests on claims or on his answer.

| Dimension | Values | What it changes |
|---|---|---|
| `purchase_cycle` | replenishment, occasional, one_time | The customer slide (`angle`: repeat or single_sale), the funnel stages, the audiences. One-time: never Subscribe & Save, subscriptions, lifetime value or reorders |
| `consideration` | impulse, considered | How much weight goes on conversion and price against the market, images, reviews |
| `catalogue` | focused, broad, long_tail | A long tail needs a `catalogue_coverage` slide and product-family views |
| `fulfilment` | fba, mfn, mixed | Amazon's inventory covers FBA stock only: for mfn, stock comes from the owner |
| `lifecycle` | one or two of launch, growth, mature, declining | A launch needs a `launch_progress` slide |
| `seasonality` | none, moderate, strong | Strong needs a `seasonality` slide; none forbids one |

Where insights hide depends on the profile:
- **Replenishment:** retention decay, Subscribe & Save uptake, the cost of a
  new customer against what they reorder.
- **Durable, considered:** conversion and price against the market (Search
  Query Performance), size and variant mix, collection families, images and
  reviews, delivery promise for merchant-fulfilled products, returns.
- **Any:** spend against revenue by category; how much of the hero terms'
  sales are paid; campaigns whose delivery collapsed; placements that went to
  zero; price or stock changes behind a drop; new-to-brand by ad type.

## 3. The deck spine

`deck` draws the presentation and the one page. It is a fixed spine of three
chapters. You fill it; you do not design it.

1. **Cover**: `title` (the business's name as the owner says it, never the data
   source's account label), `headline` (9 words), `accent`, `lede` (160 chars).
2. **What you told us**: `told`.
3. **Our read**: `read` names the 2-3 insight slides that lead.
3b. **What it is worth**: `upside` (section 4b). The slide he remembers.
4. **Business overview**: `revenue_trend`, `customer_economics` (with
   `angle`), `category_mix`, `top_products`, `paid_vs_organic`; and when the
   profile calls for them `launch_progress`, `seasonality`.
5. **Current media coverage**: `ad_types`, `targeting`, `search_segments`,
   `search_share` (his market share: his part of the views, clicks and
   purchases on his searches); and `funnel` (with `stages`),
   `placements_audiences`, `catalogue_coverage` when they fit. Two optional
   slides, one each at most:
   - `top_of_search`: does the top of search pay, how much of the spend gets
     there, and what it was in the period before (`ppckit.placement.
     top_of_search`). Only when the kit's read is pays, does_not_pay, even or
     not_used. If it is unclear, leave the slide out: no gap to record.
   - `price_position`: his price beside the rivals that win his searches. One
     mention, tier `context`, never in `read`: nobody can measure quality from
     here, so price never proves why a shopper chose.
6. **Opportunities**: `spend_buckets` (selling, testing, not selling),
   `cleanup` (one slide, the obvious fixes), `hero_products` (what his ads sell
   against what they advertise: the doors), `share_opportunity` (searches he
   wins when seen and is rarely seen on, or is absent from), `finding` (one
   insight a slide), `growth_plan`. At least three insight slides among them.
7. **The plan** (`plan`, 3 steps) and **what we need from you** (`asks`, up to 3).
8. **Appendix**: background slides marked `appendix: true`, after the plan
   (section 4f). The owner can stop reading at the plan and miss nothing.

At most 12 slides come before the plan. A deck that needs more is padded.

Every slide is one template:

```json
{"id": "S7", "slot": "finding", "tier": "insight",
 "title": "Your best campaigns stop at 2 pm",
 "sub": "ACoS of the campaigns that run out of budget. Last 60 days.",
 "exhibit": {"kind": "bars", "title": "ACoS by campaign", "rows": [...]},
 "takeaways": ["Two cheap campaigns go dark each afternoon.",
               "They miss about $900 of sales a month."],
 "example": {...},
 "act": {"do": "Raise the daily budget of the campaign that stops at 2 pm.",
         "gain": "About $900 more sales a month at 16% ACoS.", "moves": ["M1"]},
 "claims": ["C8"], "source": "Amazon Ads campaign report by hour, Sep 1 to Oct 30"}
```

A `context` or `diagnostic` slide in the main deck adds `"leads_to": ["S7"]`
(section 4f) or `"appendix": true`.

- **title**: the claim, 10 words at most (64 chars). "Ad spend misaligned with
  category revenue", never "Category analysis". Read the titles alone, in
  order: they are the whole story, or the deck is not done.
- **sub**: what the exhibit is, and its period (100 chars).
- **exhibit**: one of `bars` (2-5 values), `split` (parts of one whole),
  `scale` (percents against a `line`: his target when he gave one), `trend`
  (4-36 `points` over time, oldest first, `unit` $ or %), `table` (2-6
  different `columns`, 1-6 `rows`, every cell filled, `highlight` a row),
  `kpis` (2-4 `items`). `bars` and `split` name their `unit`: `%`, `$`, `x`
  or `""` for a count. One chart, one measure: a share and an ACoS are two
  charts or a table, never two bars.
  A `kpis` item is `label`, `now`, and when it moved `was` (the earlier value:
  "27.8%"), `change` ("+3.7 pts", "flat") and `better` (true or false: it
  colours the change). Words go in `note` ("of all sales"), never in `was`.
  A long list (44 ASINs) is the workbook's, not a slide's.
- **takeaways**: 1-3 lines of 110 chars (1-2 on an insight slide, whose `act`
  says the rest), each one thought ending in what it means for the business.
  Never the title again, and never a line another slide already says. The proof and the caveats
  live in the full report: a slide is read in ten seconds.
- **example**: one real case from this account, worked through. Owed on
  every `insight` slide, welcome on any slide whose point is not obvious from
  the chart:
  ```json
  "example": {"of": "washable rug 8x10",
              "rows": [["Shoppers who bought, a month", "9,400"],
                       ["Times in 100 you were shown", "2"],
                       ["Times in 100 you got the order", "6"]],
              "so": "Shown as often as you sell, that is 400 more orders a month."}
  ```
  `of` names the product, search or campaign as he knows it. `rows` are two
  to four steps a person could follow with a finger: what was clicked, what
  was bought; what was spent, what came back. `so` is what the case shows.
  Pick the case a row of the claim's proof table already holds (the gate
  checks its money and percents against the slide's claims), and pick a
  typical one, not the most extreme. A hero-product slide shows one ad and
  what its shoppers bought. A waste slide shows one term: its clicks, its
  days, its orders. A "next dollar" slide shows $100 added and what it sold.
- **act**: on every `insight` slide (section 4e). What we change, and what
  he gets for it.
- **source**: the Amazon report and period, in the client's words. Never a
  receipt, a file name or a claim id.
- **title and body agree.** Every money or percent figure in the title is on
  the slide: in the chart, a takeaway, the example or the gain. A title that
  says "$30 first sale" over a chart that shows $20 is refused.

## 4. The obvious proves we saw it; the insight is why they hire us (`tier`)

| tier | Means | Where it may go |
|---|---|---|
| `hygiene` | Anyone sees it in the console in ten minutes, sorted by ACoS or spend | Only the one `cleanup` slide. Never in `read` |
| `diagnostic` | Explains why a number moved | Chapter slides |
| `insight` | Changes a decision, and needed this analysis to see | `finding` slides and `read` |
| `context` | Background the owner needs | Chapter slides |

A finding is an insight only if all three hold: a competent in-house PPC
manager would not already know it; it changes what the owner does or spends;
its evidence fits on one slide. The Opportunities chapter needs at least three.
If the analysts cannot reach three, tell the chairman before drafting. Never
fill the gap with hygiene.

## 4b. What acting on it is worth (`upside`)

The owner asks one question the findings do not answer: *what do I get?* One
slide says it, in one to three figures, each a claim's own:

```json
"upside": {"title": "What acting on this is worth",
 "items": [
  {"kind": "waste", "label": "Spend that has not paid", "value": "$27k",
   "text": "No sale in 120 days on 9,400 clicks.", "claims": ["C4"], "monthly_usd": 27000},
  {"kind": "growth", "label": "Sales to add at 33% or under", "value": "$41k",
   "text": "From searches you win when seen.", "claims": ["C9", "C11"], "monthly_usd": 41000},
  {"kind": "share", "label": "Share of your top searches", "value": "+3 pts",
   "text": "Twelve searches where you are seldom shown.", "claims": ["C11"]}],
 "note": "Each figure is a claim in the full report."}
```

- `waste` rests on `fix` claims, `growth` and `share` on `opportunity` or
  `forecast` claims. `monthly_usd` is never more than its claims carry: the
  upside is what was proven, not what would be nice.
- **Waste is long and loud.** A claim counted as waste, put on the cleanup
  slide as a fix, or behind a pause or a negative carries `sample`: `days`
  (30 or more it has been bad), `clicks` (100 or more), `orders`, and
  `earlier_period: true` (it was bad in the period before the window too).
  `ppckit.spend.sustained` gives the verdict; `ppc-statistics` says why.
  New or thin spend is a test, or left out.
- At least one `waste` or `growth` item. If the audit proved neither, tell the
  chairman before drafting; do not dress a small number up.
- For a growth goal, write the growth item first.

## 4c. One fact, one number, everywhere

The gate compares the slides with each other and with their claims:

- The same label never shows two values. Brand ACoS from the search-term
  report (15.5%) and from the campaign report (11%) are two measures: name
  each for what it measures ("Brand ACoS, by search"), or show one.
- A money or percent figure headlines one slide. Two titles on 50.8% are one
  point: merge them.
- A figure in a title is in that slide's own claims (within rounding), or in
  a scale tier one of them forecasts.
- Every period is in the `sub` or the `source`. "Two years" over a one-year
  comparison is the kind of slip the numbers pass exists to catch.

## 4d. Build, review, improve, review (`rounds`)

Before the deck is published it goes through two passes, each by a seat that
did not write it, and the deck is fixed after each. Three at most: a deck
that needs a fourth has a problem the chairman should hear about.

1. **numbers**: every figure on every slide traced to its claim, and set
   beside the same fact on every other slide, the upside and the plan.
2. **reader**: read cold in five minutes, as the owner. Titles only first:
   do they tell the story? Then each slide: is there a sentence that needs
   another slide to make sense? A word he would not use? Two slides making
   one point?

Record each in `deck.rounds`: `{"lens": "numbers"|"reader", "by": <seat>,
"found": <how many problems>, "fixed": "what changed"}`. It is the crew's
record; no page prints it. Then the reviewer's own pass (`ppc-review-rubric`)
walks every slide again.

## 4e. What we do, and what he gets (`act`)

An insight with no action is trivia. The owner on an earlier deck: the
slides were insightful, but they did not say what we do with them, or why it
is good for him. Every `insight` slide ends with `act`:

```json
"act": {"do": "Take the 50% top-of-search boost off.",
        "gain": "The same sales for up to 50% less on those clicks.",
        "moves": ["M2"]}
```

- `do` (70 chars): the change we make, starting with a verb. Concrete
  enough that the brand manager can do it on Monday: which campaign, which
  setting, from what to what lives in the move it names.
- `gain` (70 chars): what he gets, in a figure: dollars of sales a month,
  points of ACoS, new buyers. The figure is the proof's own: the gate checks
  it against the slide's claims and the moves' `expected_monthly`. Say why it
  is good for *him*, not what the metric does.
- `moves`: the moves that carry it out. When he must decide first (a target,
  a trade-off), name the question instead: `"ask": 1`, the index in
  `deck.asks`.
- The read cards on the third slide print each lead's gain under its
  finding. The story he hears first is: what we found, what you get.

Do not repeat `do` in a takeaway. The takeaways say what it means; `act` says
what we do about it.

## 4f. Every slide earns its place (`leads_to`, `appendix`)

Some slides are there so the deck looks complete. The owner sees through
them. A `context` or `diagnostic` slide in the main deck names in `leads_to`
the insight slide or the move it sets up ("Most sales come without an ad" sets
up "Your best campaigns stop at 2 pm"), or `"worry"` when it answers the
worry he named; its last takeaway says the link in words. If it sets up
nothing, mark it `"appendix": true`: it moves after the plan, under
"Appendix", and still counts as the core slide it is. The cleanup slide and
the launch slide (he named the launch) need neither.

## 4g. Before any cut: how sales moved, and his ceiling against the data

- **`business.trend`** is always written: `{months, sales_change,
  spend_change, ad_spend (dollars a month), tacos, claims}`. How sales and ad
  spend moved comes before any advice.
- **A drop is explained before anything is cut.** When sales fell 10% or more,
  `trend.cause` says why, `{kind: ad_spend|share|price|stock|season|listing|
  market|ads|launch, claims}`: set sales against ad spend, share, price and
  stock over the same months. The `revenue_trend` slide cites that claim and
  says it in a takeaway. When sales followed the ad budget down
  (`ad_spend`), the way back is spend that sells: the upside carries a growth
  item, not only cuts.
- **His ceiling against what the data says.** When he gave a TACoS ceiling,
  sales fell, and TACoS is under the ceiling, he has room he is not using.
  Do not choose for him. Add an ask with `"tradeoff": true` that sets both
  paths in front of him, each with its figure: "Stay at 9% TACoS, or spend up
  to 15% to win sales back?"
- **Small numbers never lead.** An upside item, or the gain of a slide in
  `read`, under 1% of a month's ad spend is too small to headline. It goes on
  the cleanup slide or in the plan.
- **Shoppers who click and do not buy** are not won with bids. When a claim's
  `share` shows purchase share under 0.7 of click share (`ppckit.share.gaps`
  pattern `not_bought`), name the page, price, reviews or delivery problem,
  and act with a listing, price or test move. A bid, budget or new target on
  that claim is refused.
- **A buyer who comes back is judged on his year.** For a replenishment
  seller, every move that cuts (pause, negative, lower bid, budget or
  placement) cites a claim with `new_buyers: {share, cost_per_buyer,
  year_acos}` from `ppckit.economics.new_buyer_value`. Switching off what wins
  new buyers at a year ACoS inside the acquire band is refused; trim it and
  watch instead. This holds for video, display and the night hours too: never
  cut them on the first order's ACoS alone.

## 5. Missing data changes the story (`gaps`)

No page ever says "not enough data", "n/a", "no data", an error code, or shows
an empty chart or cell. When a core slide's data is missing or too thin, work
down this list and record what you did in `deck.gaps` (`slot`, `handled`,
`note`). The gaps are the crew's record; no page prints them.

1. `substituted`: answer the same question from another sound source. The
   slide stays; its `source` names what was used.
2. `widened`: thin data, a longer window or product families instead of
   products, until the pattern holds. The slide stays.
3. `folded`: it becomes a takeaway on a neighbouring slide.
4. `left_out`: rewrite the slides around it so nothing points to it.
5. `recommended`: when it matters to the owner, it becomes an ask or a plan
   step: "Turning on Brand Analytics lets us see your share of each search."

Thin is not a finding: a pattern on too few clicks or orders is never a result.
If it is promising, it is a test in the plan.

## 6. Sentences

Write like a person who knows the business well and learned English as a
second language: short, common words, one idea a sentence, the same word for
the same thing every time. The reader reads at grade 10.

- Grade 10 or under, 20 words a sentence at most, short common words. "The
  extra money did not pay", not "marginal returns deteriorated".
- His words. If he says ACoS, say ACoS. The first time a slide uses ACoS or
  TACoS, say what it is in plain words once ("ACoS: ad cost per $1 of ad
  sales").
- Plain words, not crew words. The gate refuses these and says what to use:
  leak (money spent with no sale), bucket or pool (group), headroom (room to
  grow), lever (change), unlock (get), incremental (extra), cannibalize (take
  sales from), halo (sales of your other products), marginal (the next
  dollar), optimize (improve), explore (test), "return 37.5%" (ACoS 37.5%,
  or $Y of sales for each $1), "above the line" (your target), "named moves"
  (the changes), and idioms like low-hanging fruit or move the needle.
- Short forms: only ACoS, TACoS, ROAS, ASIN and FBA. Spell out the rest: top
  of search (not TOS), conversion rate (CVR), click rate (CTR), cost per
  click (CPC), new buyers (NTB), Sponsored Products (SP). A campaign or
  product name is his name for it, so `example.of` may keep it.
- The number beside the claim, rounded for the eye in the deck ("$61k",
  "27%"); the claim keeps the exact figure. One fact, one number, everywhere.
- Never on a client page: claim or move ids, receipts, file names, the data
  source's account label, "basket number", "dead rows", "grain", "load-bearing",
  "It's not X, it's Y".
- Look forward. Not who set it up badly or how long it has run.
- Small is small. Never dress up a $40 saving. Insight beats volume.

## The full report

The platform also renders `ppc-audit.md`, the workbook and the change sheet
from the same report: the answer, the business portrait, the economics (his
target when he gave one), the playbook, the chapters of claims, the tiers and
the moves. The words on them are yours, and the owner's directives bind them
too. The report contract is in your brief.

A report may still carry the older `story` (headline, numbers, points, leaks,
keep, plan, callouts, asks). It is checked if present, but the pages draw from
`deck`. Do not write one.
