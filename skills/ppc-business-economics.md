---
name: ppc-business-economics
description: Load when you need to understand what the account sells and to set the ACoS and TACoS each campaign job is judged by - the owner's target first, the account's own history without one, repeat purchase and Subscribe & Save read in sales, cost per new customer, and targets by campaign job. Use before judging any ACoS as good or bad.
---

# The yardstick: ACoS and TACoS, read for this business

**This is an advertising audit, not a P&L.** Its measures of efficiency are
ACoS and TACoS (or their inverses, ROAS and total ROAS). It never works out
what an order leaves after referral fees, fulfilment, shipping and product
cost, never derives a break-even from them, and never asks the owner for a
cost. That is a merchandising question and another piece of work. The gate
refuses those words on every page: product cost, fees, margin, break-even,
contribution, what a sale "can afford".

**The owner's goal sets what leads.** Ask what he is optimising for
(`ppc-audit-runbook`). When it is growth, the audit is about where sales, new
customers and share of search can grow, and ACoS and TACoS are the guardrail
it grows inside. It is not about saving money. A growth owner who reads an
audit about efficiency has been ignored: the gate refuses an answer or an
"our read" that leads with anything but an opportunity or a forecast.

**The owner's target is the yardstick.** If he gave an ACoS or TACoS target,
every band carries his range and `owner` (the index of his answer), and the
page reads "Your target, beside today". If he gave none, ask for one (it is
one of the five questions), and until he answers judge each job against what
the account itself has run at: its ACoS and TACoS over the window and the
period before, by job. Say that the range is the account's own, not a target.

**Know the purchase cycle before you read repeat sales.** Section 3 is built
for replenishment businesses. For a durable, one-time purchase (rugs,
furniture, appliances) there is no repeat: the first order's ACoS is the whole
story, and the audit's insights lie in conversion and price against the
market, size and variant mix, collection families and content.

A benchmark is not a target. Published "good ACoS" ranges for the same
category disagree by a factor of four, because the right number depends on
what the owner wants, how often this business's customers come back, and what
each campaign is for.

## 1. The portrait (five lines, before any campaign)

| Question | Where it comes from |
|---|---|
| What is sold, in what category, at what price? | Catalog (SP-API catalog / `searchcatalog`, `get_listing`), Business Report sales by ASIN |
| How concentrated? (top ASINs' share of sales) | Business Report / sales-and-traffic by ASIN |
| Consumable (repeat) or durable? | Category + Repeat Purchase Behavior report + Subscribe & Save |
| Brand owner or reseller? Seller or vendor? | Brand Registry (Brand Analytics access), attribution window in ads data |
| Known brand or unknown? | Branded query volume and share in SQP; branded share of ad spend |
| Lifecycle: launch, growth, mature, declining? | Sales trend by ASIN, review count growth, organic share trend |
| Season? | Same window last year if available; category seasonality |

Seller accounts credit Sponsored Products sales for 7 days after a click,
vendor accounts for 14; Sponsored Brands, Display and DSP use 14. Write down
which, it changes how fresh "recent" data can be trusted.

## 2. Where the account stands, in its own measures

From the ad and sales data, for the window and the period before it:

```
ACoS  = ad spend ÷ ad-attributed sales          ROAS  = 1 ÷ ACoS
TACoS = ad spend ÷ total sales                  TROAS = 1 ÷ TACoS
```

- By campaign job (section 4), by product, and for the account.
- Beside the owner's target when he gave one: where each job sits inside,
  above or below his range. That comparison is a finding.
- Read the two together (section 5). ACoS alone says what an ad sale cost;
  TACoS says what advertising costs the whole business.

## 3. What a customer brings after the first order, in sales

This is where most audits are wrong, and where consumables win. Read it in
sales, never in what is left after costs.

**Data:** Brand Analytics Repeat Purchase Behavior (orders, unique customers,
repeat customers, repeat-customer sales share, by brand and ASIN);
Subscribe & Save performance (active subscriptions, new subscriptions,
retention at 30/90 days, S&S share of units); new-to-brand metrics on
Sponsored Brands, Sponsored Display and DSP (a purchase is new-to-brand when
the shopper has not bought the brand in the prior 12 months); AMC lifetime
value and new-to-brand queries where available.

**Two models, use the one the data supports and say which:**

- *Repeat rate model* (no subscription data): with a repeat probability `r`
  between orders, expected extra orders ≈ r / (1 − r). Cap the horizon at 12
  months unless the data shows a longer one.
- *Subscription survival model* (S&S data): with monthly churn `c`, a
  subscriber's expected life is about 1 / c months. Use the account's own
  retention figures when present; label anything else an assumption.

```
lifetime_sales = first order value + Σ repeat orders × repeat order value
lifetime ACoS  = first-order ACoS × first order value ÷ lifetime_sales
```

Use the repeat-order price (it carries the S&S discount), and 12 months as
the default horizon (Amazon's own long-term sales metric projects 12 months
from new-to-brand shoppers); say so.

**Consequence:** for a product with real subscription retention, a 90% ACoS on
the first order can be under 30% over the sales that buyer brings in a year.
Say it that way: "you pay 31% to win a buyer; over his year of orders that is
11%". It is the strongest growth argument an ad audit has, and it is made
entirely in sales and ACoS. Two traps:
1. Ads also buy existing customers. Only the new-to-brand share of ad orders
   brings the repeat sales; branded campaigns mostly reach people who already
   buy. Weight by NTB share per campaign job.
2. Repeat rates are brand averages. A product with a 9% repeat rate does not
   inherit the 45% of its sibling. Compute per ASIN or product family.

`ppckit.economics.lifetime_sales(...)`, `lifetime_acos(...)` and
`first_order_acos_for(...)` implement these.

**Before any cut, the new-buyer check.** For a seller whose buyers come back,
the ACoS Amazon shows is the first order's. A campaign, target, placement,
video ad or hour of the night at 100% ACoS can be the best money in the
account if it wins new buyers who reorder. Before a move cuts any of them, run
`ppckit.economics.new_buyer_value(spend, sales, orders, new_buyer_orders,
new_buyer_sales, repeat_rate=...)` on the same rows and put the answer on the
claim behind the cut as `new_buyers: {share, cost_per_buyer, year_acos}`.
Cut only what is poor over the buyer's year; trim and watch, never switch
off, what wins buyers inside the acquire band. The gate refuses a cut on a
replenishment seller without it. Without new-to-brand data, the year ACoS is
the first order's: say what data would change the answer.

## 4. Targets by job, not one number

Group campaigns by what they are for, then judge each against its own bar:

| Job | Judge it on | Typical bar |
|---|---|---|
| Defend brand (own brand terms, own ASINs) | Incremental sales (`ppc-incrementality`) | Low ACoS expected; high ACoS here is waste |
| Acquire (generic / category terms, auto) | New-to-brand orders, cost per new customer, ACoS over the buyer's 12 months of sales | Can run above the account's ACoS when buyers come back |
| Conquest (competitor terms and ASINs) | Cost per new customer; win rate | Expensive; justified only by repeat sales |
| Launch (new ASIN) | Rank and review velocity on a capped budget with an end date | High ACoS accepted, bounded in time and dollars |

When the owner gave a target, each job (bar a launch he told you about) is
read against his range. Published bands are context for the reader, never
this account's target.

## 5. TACoS and the whole business

TACoS (ad spend ÷ total sales) is the measure of what advertising costs the
whole business. A rising ACoS with a falling TACoS usually means ads are
lifting organic sales; a falling ACoS with a rising TACoS often means
campaigns were trimmed to their most efficient terms while organic sales
shrank. Read them together, by product. For a growth owner this is the pair
that matters most: sales and new customers up, TACoS held.

## 6. The comparison that sells the audit

Put it on one page: today's ACoS and TACoS by job, beside the owner's target
(or the account's own range), with the evidence. Then say what it means for
his goal: for growth, where more spend buys the most sales and new customers
inside his range; for efficiency, where ACoS sits above it and why.

## Sources (context, not evidence about this account)

- Benchmarks disagree: https://sequencecommerce.com/amazon/acos-calculator/ ,
  https://novadata.io/amazon-kpi/profitability/good-acos ,
  https://amzdudes.com/amazon-acos-complete-guide-to-definition-benchmarks-and-how-to-reduce-it/
- S&S churn 3-6%/month: https://eightx.co/blog/average-ecommerce-subscription-churn-by-billing-period-2026
- Subscriber life by product type: https://www.sponsoredprofit.com/amazon-subscribe-and-save/
- Wellness ACoS targets by purpose: https://www.amplivus.com/blog/scale-amazon-ppc-wellness-brands
- Amazon long-term sales (12-month NTB value): https://skai.io/blog/prime-day-and-beyond-forecasting-long-term-success-with-amazon-and-skai/
- $201M account, 49.9% ACoS, 19.6% TACoS: https://unitix.pro/case-studies/dietary-supplements-nine-figure-scale
- Supplement TACoS 12-18%: https://titannetwork.com/amazon-advertising-spend-guide/
