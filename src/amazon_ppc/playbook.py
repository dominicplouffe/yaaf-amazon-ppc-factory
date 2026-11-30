"""The playbook: how Amazon advertising accounts are run, as data.

Fourteen strategies and the thirty tactics that serve them, distilled
from how account managers describe their own work. Each tactic names the
situation it is for (`when`), what a manager who uses it does (`do`), where
each shows in Amazon's data (`look`, `footprint`), and what would prove it
is paying off (`proof`). No brand, product or person is named here, and none
may be added.

An audit reads the account against this table. For every tactic it asks two
questions of the data — is the situation present, and has the account done
what the tactic calls for — and the two answers give a verdict
(`VERDICTS`). The strategies are then read upward from the tactics in use,
never asserted. `contract.py` holds what a report's playbook section must
carry; this module holds the table, and the platform's own first reading of
it from the pulled account (`read`): leads to test, never findings.
"""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field

from amazon_ppc import checks as K
from amazon_ppc import data as D


@dataclass(frozen=True)
class Strategy:
    key: str
    title: str
    summary: str


@dataclass(frozen=True)
class Tactic:
    key: str
    title: str
    #: The situation it is for.
    when: str
    #: What a manager who uses it does.
    do: str
    strategies: tuple[str, ...]
    #: The kinds of data (`contract.CAPABILITIES`) it cannot be judged without.
    needs: tuple[str, ...]
    #: Where the situation shows in Amazon's data.
    look: str
    #: What in the account shows the tactic is in use.
    footprint: str
    #: What would show it is working.
    proof: str
    #: Data that sharpens the reading.
    helps: tuple[str, ...] = field(default_factory=tuple)
    #: Why one account's data cannot show it at all; empty when it can.
    unseen: str = ""


STRATEGIES: tuple[Strategy, ...] = (
    Strategy("s.profitability", "Grow profitably inside an ACoS target",
             "Hold advertising to a cost-of-sale goal while sales grow, product by product."),
    Strategy("s.efficiency", "Cut waste and tighten efficiency",
             "Stop paying for clicks that do not buy, and make every campaign controllable."),
    Strategy("s.scale", "Scale revenue and new customers",
             "Grow total sales and the share of buyers who are new to the brand."),
    Strategy("s.brand_defense", "Defend the brand on its own terms",
             "Keep competitors off the brand's own search terms and product pages."),
    Strategy("s.conquest", "Win share from competitors",
             "Take clicks and sales on competitor and category terms."),
    Strategy("s.launch", "Launch new products",
             "Get a new product its first sales, reviews and rank."),
    Strategy("s.rank", "Win and hold organic rank",
             "Use advertising to earn organic position on the terms that matter, then spend "
             "less to keep it."),
    Strategy("s.retail_readiness", "Make every click convert",
             "Fix what stops a shopper buying after the click: listing, price, stock and "
             "reviews."),
    Strategy("s.portfolio", "Put budget where it earns most",
             "Shift money between products, campaigns and channels toward the best return."),
    Strategy("s.seasonality", "Win the peak events",
             "Prepare for, ride and come down from retail events and seasonal demand."),
    Strategy("s.full_funnel", "Build demand above search",
             "Reach shoppers before they search, with video, display and audiences."),
    Strategy("s.retention", "Grow repeat purchase",
             "Bring buyers back and raise what a customer is worth over time."),
    Strategy("s.measurement", "Prove what advertising adds",
             "Show the sales advertising really caused, and report it in terms the business "
             "trusts."),
    Strategy("s.expansion", "Expand to new channels and markets",
             "Take what works to another marketplace, country or ad channel."),
)
BY_STRATEGY = {s.key: s for s in STRATEGIES}

TACTICS: tuple[Tactic, ...] = (
    Tactic("t.cut_bleeders", "Cut targets that spend without selling",
           "a keyword, target or search term passes a click threshold with no orders",
           "pause it or add it as a negative",
           ("s.efficiency", "s.profitability"), ("search_terms",),
           "search-term and targeting reports: rows past the click floor with no orders",
           "negative keywords and targets; paused zero-order targets; pauses and negatives "
           "in the change history",
           "wasted spend as a share of spend falling after the cuts, with sales holding",
           helps=("targeting", "change_history")),
    Tactic("t.bid_to_target", "Bid each target toward its ACoS goal",
           "a target's ACoS sits above or below what its product can afford",
           "lower or raise its bid toward the goal",
           ("s.profitability", "s.efficiency"), ("targeting",),
           "targeting report: ACoS by target against the affordable ACoS for its job",
           "bid changes in the change history that move against each target's ACoS; "
           "targets clustered near one ACoS",
           "targets that were bid down holding their sales, and targets bid up adding sales "
           "at or under the goal",
           helps=("change_history", "product_economics")),
    Tactic("t.profit_targets", "Set ACoS goals from product margin",
           "what an order earns after fees differs between products",
           "give each product its own ACoS goal from its margin",
           ("s.profitability",), ("product_economics", "ad_performance"),
           "fees and price by product: the spread of what an order earns after Amazon",
           "ACoS by product that follows what each can afford, not one account-wide number",
           "ad spend on each product at or under the break-even its fees allow, across "
           "the range of product costs",
           helps=("returns", "catalog")),
    Tactic("t.harvest", "Harvest converting search terms",
           "a search term converts in an automatic, broad or phrase campaign",
           "move it to exact match with its own bid and negate it where it came from",
           ("s.scale", "s.efficiency"), ("search_terms", "targeting"),
           "search-term report: converting terms not yet an exact keyword",
           "exact keywords that match converting search terms, with negatives in the "
           "campaign they came from",
           "harvested terms selling more at the same or lower ACoS than where they were found",
           helps=("change_history",)),
    Tactic("t.unnegate", "Lift negatives that block terms which sell elsewhere",
           "a negated search term or target sells at or under the goal in another campaign",
           "lift the negative where it blocks the term and retest it at a modest bid",
           ("s.scale", "s.profitability"), ("search_terms", "targeting"),
           "negative keywords and targets beside the search-term report: negated terms "
           "with orders at or under the goal in a campaign where they are not negated",
           "negatives removed or archived in the change history, and the lifted terms "
           "buying clicks again in the campaign that had blocked them",
           "the lifted terms selling at or under the goal there, with the account's wasted "
           "spend not rising",
           helps=("change_history",)),
    Tactic("t.expand_keywords", "Expand keyword and product coverage",
           "impressions flatten while ACoS is at the goal",
           "add new keywords and product targets",
           ("s.scale",), ("targeting",),
           "impressions and impression share by week; searches the brand does not appear on",
           "keywords and targets created in the window (change history, creation dates)",
           "the new targets adding sales the old ones did not lose",
           helps=("search_market", "impression_share", "change_history",
                  "keyword_recommendations")),
    Tactic("t.auto_catchall", "Run an automatic catch-all campaign",
           "shoppers search in ways the account's keywords and targets do not cover",
           "run a low-bid automatic campaign across the advertised products, with the terms "
           "already harvested or cut negated in it, to find new converting searches",
           ("s.scale", "s.efficiency"), ("ad_performance", "targeting"),
           "campaigns by targeting type: whether an automatic campaign covers the advertised "
           "products; converting search terms that no manual keyword or target holds",
           "an enabled automatic campaign over the advertised products, bid under the manual "
           "campaigns, with negatives for the terms they already hold",
           "the catch-all bringing new converting search terms at or under the goal, and "
           "those terms then harvested into manual campaigns",
           helps=("search_terms", "campaign_settings")),
    Tactic("t.placement", "Pay more for the placements that convert",
           "top-of-search converts better than the rest",
           "raise that placement's modifier and lower the base bid; take the modifier off "
           "a placement that converts no better than the rest",
           ("s.profitability", "s.rank"), ("placements", "campaign_settings"),
           "placement report beside each campaign's placement modifiers: conversion and ACoS "
           "by placement, read against the premium its modifier pays",
           "placement bid adjustments set on the campaigns where top-of-search wins; a "
           "modifier on a placement that converts no better than the rest is the tactic "
           "misapplied, and the fix is the modifier, not the keywords",
           "the favoured placement taking more of the spend at an ACoS under the rest's",
           helps=("change_history",)),
    Tactic("t.daypart", "Bid by time of day",
           "conversion drops at certain hours or budget runs out before evening",
           "lower bids in the weak hours so budget lasts into the strong ones",
           ("s.efficiency",), ("hourly",),
           "hourly performance: conversion by hour, and the hour budgets run out",
           "bids or budgets that change by hour (schedule rules, hourly change history)",
           "spend moving into the hours that convert, with daily ACoS falling",
           helps=("campaign_settings", "change_history", "budget_usage")),
    Tactic("t.budget_shift", "Move budget to campaigns that cap out",
           "a profitable campaign runs out of budget while a weaker one does not",
           "move budget from the weak campaign to the capped one",
           ("s.portfolio", "s.scale"), ("ad_performance", "campaign_settings"),
           "serving hours and budget usage by campaign, beside each campaign's ACoS",
           "budget changes in the change history: up on capped winners, down on weak ones",
           "the funded campaign serving all day at an ACoS still under the account's",
           helps=("budget_usage", "change_history")),
    Tactic("t.hero_focus", "Concentrate spend on hero products",
           "a few products drive most of the sales",
           "put spend behind them and thin it on the long tail",
           ("s.portfolio", "s.profitability"), ("ad_performance", "total_sales"),
           "sales by product: the share the top fifth of products makes",
           "the same products' share of ad spend at or above their share of sales",
           "hero products growing total sales, not only ad sales, as spend concentrates",
           helps=("catalog", "inventory")),
    Tactic("t.brand_defense", "Hold the top of branded search",
           "competitors appear on the brand's own terms or branded share slips",
           "raise coverage on branded exact terms and the brand's own product pages",
           ("s.brand_defense",), ("search_terms",),
           "search query performance on brand terms: the brand's click and purchase share",
           "spend on the brand's own name and product pages; top-of-search share on them",
           "the brand's share of clicks and purchases on its own terms holding or rising",
           helps=("search_market", "impression_share", "competitors")),
    Tactic("t.branded_cap", "Cap branded spend that buys sales you would get anyway",
           "branded ads take sales organic results would have won",
           "cap branded spend and test pulling it back",
           ("s.measurement", "s.profitability"), ("search_terms",),
           "the share of spend on the brand's own name, beside total sales",
           "a branded budget cap or a holdout (branded spend cut on some terms for a set "
           "time)",
           "total sales holding when branded spend was cut: the test itself",
           helps=("total_sales", "search_market", "change_history")),
    Tactic("t.conquest_products", "Target weaker competitor product pages",
           "a competitor's product has a higher price or weaker reviews",
           "advertise on its product page",
           ("s.conquest",), ("targeting",),
           "competitors' price and rating beside the brand's own, from the catalog",
           "product targets on products the brand does not sell",
           "those targets selling at an ACoS the acquisition job can afford",
           helps=("competitors", "catalog", "new_to_brand")),
    Tactic("t.conquest_terms", "Push share on category terms",
           "the brand's share of a category term is low",
           "raise bids on it with the product that converts best",
           ("s.conquest", "s.rank"), ("search_market",),
           "search query performance: share of impressions, clicks and purchases by term",
           "bids and top-of-search share on those terms rising",
           "the brand's click and purchase share on those terms rising",
           helps=("targeting", "impression_share", "change_history")),
    Tactic("t.launch_ramp", "Run a launch ramp at a looser ACoS",
           "a new product has no reviews or rank",
           "run automatic and exact campaigns at a looser ACoS for a set window",
           ("s.launch",), ("catalog", "ad_performance"),
           "products new to the catalog, with few ratings",
           "campaigns for those products started near their release, at an ACoS above the "
           "account's",
           "ratings, sessions and organic sales growing, and the ACoS coming down after the "
           "window",
           helps=("total_sales", "retail_health", "search_market")),
    Tactic("t.rank_push", "Buy top-of-search until rank moves",
           "a priority term ranks low organically",
           "hold top-of-search share until organic rank moves, then ease off",
           ("s.rank", "s.launch"), ("search_market",),
           "Amazon does not report organic rank; the brand's impression and click share on "
           "the term in search query performance stands in for it",
           "high top-of-search modifiers and impression share held on a few terms",
           "organic sales on the product rising while its ad spend on the term falls",
           helps=("impression_share", "placements", "total_sales")),
    Tactic("t.stock_guard", "Pull back ads when stock runs low",
           "a product's stock cover falls below a threshold",
           "cut its bids or pause its ads until it is back in stock",
           ("s.retail_readiness", "s.efficiency"), ("inventory", "ad_performance"),
           "days of cover by product: stock over recent daily units",
           "spend on a product falling as its cover falls; ads paused while it is out",
           "no spend on days a product was out of stock, and no stockout bought early",
           helps=("change_history",)),
    Tactic("t.buybox_guard", "Pause ads when the Buy Box is lost",
           "a product loses the Buy Box or its price jumps",
           "pause its ads until it is back",
           ("s.retail_readiness",), ("retail_health",),
           "Buy Box percentage and price by product, by day where the data has it",
           "ads paused or spend falling on the days the Buy Box was lost",
           "no spend on a product while it did not hold the Buy Box",
           helps=("ad_performance", "change_history")),
    Tactic("t.fix_listing", "Fix the listing before adding spend",
           "clicks are healthy but conversion is well below the account's other products",
           "fix images, title, price and reviews before raising spend",
           ("s.retail_readiness",), ("retail_health",),
           "sessions and units by product; rating; purchase share against click share",
           "spend held or lowered on the weak listings while they are fixed",
           "the product's conversion rising after the listing changed",
           helps=("catalog", "total_sales", "search_market")),
    Tactic("t.peak_ramp", "Ramp budgets into an event and cool after",
           "a retail event falls in or near the window",
           "raise budgets and bids ahead of it and bring them down after",
           ("s.seasonality",), ("ad_performance",),
           "daily spend and sales around the event's dates",
           "budgets and bids raised before the event and lowered after (change history, "
           "budget rules, the daily spend curve)",
           "ACoS during the event no worse than before, and spend back down after it",
           helps=("campaign_settings", "change_history", "total_sales")),
    Tactic("t.remarket", "Remarket to shoppers who looked and left",
           "shoppers view a product and do not buy",
           "show them the product again with display or video",
           ("s.full_funnel", "s.retention"), ("ad_performance",),
           "product page views beside orders; the path to purchase where it is available",
           "Sponsored Display or DSP campaigns aimed at viewers and cart-leavers",
           "those campaigns bringing orders that are new, not ones search would have won",
           helps=("dsp", "amc", "new_to_brand")),
    Tactic("t.upper_funnel", "Add video and display to build demand",
           "search demand is capped or branded search is flat",
           "run video and display to people who have not searched yet",
           ("s.full_funnel", "s.scale"), ("ad_performance",),
           "impression share near its ceiling on the main terms; branded search volume flat",
           "video, display or DSP spend aimed at shoppers who have not searched",
           "branded search volume and new-to-brand orders rising after the spend began",
           helps=("dsp", "new_to_brand", "search_market", "amc")),
    Tactic("t.new_to_brand", "Shift spend toward new-to-brand buyers",
           "growth comes mostly from existing customers",
           "move spend to the terms and audiences that bring new buyers",
           ("s.scale",), ("new_to_brand",),
           "new-to-brand share of orders by campaign and by term",
           "spend moving toward the campaigns with the highest new-to-brand share",
           "the cost of a new customer under what one is worth over time",
           helps=("repeat_purchase", "amc", "dsp")),
    Tactic("t.repeat", "Re-engage buyers at the reorder window",
           "a product is bought again on a cycle",
           "reach past buyers when they are due to reorder",
           ("s.retention",), ("repeat_purchase",),
           "repeat purchase behaviour: the share of customers who come back, by product",
           "audiences of past buyers; Subscribe & Save enrolment pushed on the listing",
           "the repeat rate or subscription share rising on the products reached",
           helps=("subscribe_save", "dsp", "amc")),
    Tactic("t.tacos_guard", "Hold spend when total sales do not follow",
           "ad sales grow but total sales do not",
           "hold spend and check whether ads are replacing organic sales",
           ("s.measurement", "s.profitability"), ("ad_performance", "total_sales"),
           "ad sales and total sales, the window's second half against its first",
           "spend held flat while ad sales outgrew total sales",
           "TACoS steady or falling while total sales grow",
           helps=("search_market", "change_history")),
    Tactic("t.restructure", "Split campaigns so each has one job",
           "campaigns mix products or match types so bids cannot be controlled",
           "split them into single-purpose campaigns",
           ("s.efficiency",), ("targeting",),
           "match types per ad group; the same search term bought by several campaigns",
           "ad groups that hold one match type each; campaigns created to replace mixed ones",
           "the split campaigns holding sales at a lower ACoS than the mixed ones did",
           helps=("search_terms", "change_history")),
    Tactic("t.anomaly_response", "Find the cause before reacting to a swing",
           "a metric moves sharply from one day to the next",
           "find what changed before touching bids",
           ("s.measurement",), ("ad_performance",),
           "daily spend, sales and ACoS: days far outside the usual range",
           "what was changed in the days after a swing, from the change history",
           "swings followed by few, targeted changes rather than account-wide bid moves",
           helps=("change_history", "inventory", "retail_health")),
    Tactic("t.review_cadence", "Review performance against goals on a schedule",
           "the account is reviewed on a regular cadence",
           "report against its goals with what changed and why",
           ("s.measurement",), (),
           "", "", "",
           unseen="how an account is reviewed is how its managers work, and is not recorded "
                  "in the account"),
    Tactic("t.new_channel", "Take proven products to the next channel",
           "the brand sells on one marketplace or in one country",
           "start on the next with the products that already sell",
           ("s.expansion",), (),
           "", "", "",
           unseen="an audit reads one account in one marketplace, so other marketplaces and "
                  "channels are not in its data"),
)
BY_TACTIC = {t.key: t for t in TACTICS}

#: What the two answers come to. "In use" verdicts are the ones a strategy may
#: be read from.
VERDICTS = ("working", "not_working", "unproven", "missed", "misapplied",
            "not_applicable", "not_assessed")
VERDICT_MEANS = {
    "working": "in use, and the account's own numbers show it paying off",
    "not_working": "in use, and the numbers show it costing money or sales",
    "unproven": "in use, but the data cannot yet show whether it pays",
    "missed": "the situation is there and the account has not acted on it",
    "misapplied": "in use where the situation it is for is absent",
    "not_applicable": "the situation is absent and the account does not use it",
    "not_assessed": "the connected data cannot show it",
}
IN_USE = ("working", "not_working", "unproven", "misapplied")
#: How the page groups them, and what each group is called for the owner.
GROUPS = (("working", "Working"), ("not_working", "Not working"), ("missed", "Missing"),
          ("misapplied", "Out of place"), ("unproven", "In use, not yet proven"))
FITS = ("matches", "conflicts", "unknown")


def reachable(tactic: Tactic, offered: set[str]) -> bool:
    return not tactic.unseen and all(n in offered for n in tactic.needs)


def strategies_in_use(verdicts: dict[str, str]) -> set[str]:
    """The strategies at least one tactic in use serves."""
    out: set[str] = set()
    for key, verdict in verdicts.items():
        if verdict in IN_USE and key in BY_TACTIC:
            out |= set(BY_TACTIC[key].strategies)
    return out


# ── the platform's first reading ────────────────────────────────────────────────

#: A product with fewer days of stock than this is low on cover.
LOW_COVER_DAYS = 14
#: "A few products drive most of the sales": the top fifth make this share.
HERO_SHARE = 0.60
#: One placement "converts better" when its ACoS is under this multiple of the
#: other's, and worse when the other's is under this multiple of its own.
BETTER = 0.8
#: Ad sales "grow" past this, half on half; total sales "do not follow" when
#: they rise by less than this share of the dollars ad sales rose by (ads that
#: only add sales raise the total by all of it).
GROWTH = 0.10
FOLLOW = 0.5
#: Spend is "held" when it grew no more than this, half on half.
HELD = 0.05
#: Keyword spend in ad groups that mix match types: above the first the
#: structure is mixed, under the second it is single-purpose.
MIXED, CLEAN = 0.20, 0.05
#: A listing converts "well below" the others under this multiple of the
#: account's median product conversion, once it has had this many sessions.
WEAK_LISTING = 0.5
MIN_SESSIONS = 100
MIN_RATING = 3.8
MIN_BUY_BOX = 90
ASIN = re.compile(r"b0[0-9a-z]{8}")
KEYWORD_MATCHES = ("exact", "phrase", "broad")


def _lead(tactic: str, *, situation: str, in_use: str, evidence: str, confirm: str,
          tables, suggests: str | None = None, rows=None) -> dict:
    # A verdict is two answers. Where the pull leaves either unknown, the
    # platform suggests none, whatever the reader thought likely.
    if "unknown" in (situation, in_use):
        suggests = None
    return {"tactic": tactic, "title": BY_TACTIC[tactic].title, "situation": situation,
            "in_use": in_use, "suggests": suggests, "evidence": evidence, "confirm": confirm,
            "fields": sorted({f for t in tables for f in D.SOURCE_FIELDS[t]}),
            "rows": (rows or [])[:K.ROWS]}


def _enabled(row: dict) -> bool:
    return (row.get("state") or "enabled").lower() == "enabled"


def _cut_bleeders(ctx: K.Context):
    terms = ctx.bundle.get("search_terms")
    if terms is None:
        return None
    waste = [r for r in terms
             if r["clicks"] >= ctx.click_floor and r["ad_orders"] == 0 and r["spend"] > 0]
    spend = sum(r["spend"] for r in waste)
    targets = ctx.bundle.get("targets")
    cut = [t for t in targets or []
           if not _enabled(t) and t["clicks"] >= ctx.click_floor and t["ad_orders"] == 0]
    present = spend * ctx.monthly >= K.MIN_EFFECT_USD
    share = spend / ctx.spend if ctx.spend else 0.0
    said = (f"{K._n(len(waste), 'search term')} past {ctx.click_floor} clicks with no order "
            f"spent {K._money(spend)} in {ctx.days} days, {share:.1%} of ad spend. "
            + (f"{K._n(len(cut), 'target')} with no orders past the same floor "
               f"{'is' if len(cut) == 1 else 'are'} already paused or archived."
               if cut else "No zero-order target in the pull is paused."
               if targets is not None else "The keyword list is not in the pull."))
    return _lead(
        "t.cut_bleeders", situation="present" if present else "absent",
        in_use="yes" if cut else "unknown", evidence=said,
        suggests="unproven" if present and cut else "missed" if present else None,
        confirm="Pull the negative keywords and the change history: negatives and pauses "
                "dated inside the window show the cutting, and wasted spend before and "
                "after them shows whether it works. A clean account may be one that cuts "
                "well.",
        tables=("search_terms", "campaigns") + (("targets",) if targets is not None else ()),
        rows=[{"query": r["query"], "campaign": ctx.name(r["campaign_id"]),
               "clicks": int(r["clicks"]), "spend": round(r["spend"], 2)}
              for r in sorted(waste, key=lambda r: -r["spend"])])


def _bid_to_target(ctx: K.Context):
    targets = ctx.bundle.get("targets")
    if targets is None or not ctx.acos:
        return None
    judged = [t for t in targets if _enabled(t) and not K._auto_group(t["text"])
              and t["clicks"] >= ctx.click_floor]
    if not judged:
        return None
    total = sum(t["spend"] for t in judged)
    if total <= 0:
        return None
    hot, near = [], 0.0
    for t in judged:
        a = K._acos(t["spend"], t["ad_sales"])
        if a is None or a > K.HOT_MULTIPLE * ctx.acos:
            hot.append(t)
        elif a >= ctx.acos / 2:
            near += t["spend"]
    hot_spend = sum(t["spend"] for t in hot)
    excess = sum(ctx.excess(t["spend"], t["ad_sales"]) for t in hot)
    present = excess * ctx.monthly >= K.MIN_EFFECT_USD
    return _lead(
        "t.bid_to_target", situation="present" if present else "absent", in_use="unknown",
        evidence=(f"Of {K._n(len(judged), 'keyword or target', 'keywords and targets')} "
                  f"with at least {ctx.click_floor} clicks, {near / total:.0%} of their "
                  f"spend sits between half and {K.HOT_MULTIPLE}× the account's "
                  f"{K._pct(ctx.acos)} ACoS, and {hot_spend / total:.0%} "
                  f"({K._money(hot_spend)}) sits above it."),
        confirm="The account's own ACoS stands in for a goal here: judge each target "
                "against what its product can afford. Bid changes in the change history "
                "say whether anyone is bidding to a goal; one snapshot of bids cannot.",
        tables=("targets", "campaigns"),
        rows=[{"target": t["text"], "match_type": t["match_type"],
               "campaign": ctx.name(t.get("campaign_id")), "clicks": int(t["clicks"]),
               "spend": round(t["spend"], 2), "bid": t.get("bid")}
              for t in sorted(hot, key=lambda t: -t["spend"])])


def _harvest(ctx: K.Context):
    terms = ctx.bundle.get("search_terms")
    if terms is None or not ctx.acos:
        return None
    targets = ctx.bundle.get("targets")
    # One definition of "has its own exact keyword", the one the harvest check
    # uses: an enabled exact keyword of the same words, or an exact match on
    # those very words. A close variant bought through another exact keyword
    # does not have its own.
    own = {K._norm(t["text"]) for t in targets or []
           if (t["match_type"] or "").lower() == "exact" and _enabled(t)}
    own |= {K._norm(r["query"]) for r in terms
            if (r.get("match_type") or "").lower() == "exact"
            and K._norm(r.get("matched")) == K._norm(r["query"])}
    orders: dict[str, float] = defaultdict(float)
    for r in terms:
        orders[K._norm(r["query"])] += r["ad_orders"]
    done = sorted(q for q, n in orders.items()
                  if n >= 2 and q in own and not ASIN.fullmatch(q))
    todo = K._harvest_rows(ctx)
    # Without a match type on any search term or keyword, the pull cannot tell
    # an exact keyword from any other.
    shown = any(r.get("match_type") for r in terms) or any(
        (t["match_type"] or "").lower() in KEYWORD_MATCHES for t in targets or [])
    sales = sum(x["sales"] for x in todo)
    return _lead(
        "t.harvest", situation="present" if todo else "absent",
        in_use="yes" if done else "no" if shown else "unknown",
        suggests=("unproven" if done else "missed") if todo else
                 "unproven" if done else "not_applicable",
        evidence=(f"{K._n(len(done), 'search term')} with two or more orders already "
                  f"{'has its' if len(done) == 1 else 'have their'} own exact keyword; "
                  f"{len(todo):,} more sold {K._money(sales)} at or under the account's "
                  f"{K._pct(ctx.acos)} ACoS without one."),
        confirm="An exact keyword that converts was not necessarily harvested: look for "
                "the same term negated where it was found, and for keyword creations in "
                "the change history. A term listed here may be reaching an exact keyword "
                "as a close variant: check what matched it. Compare a harvested term's "
                "ACoS before and after the move.",
        tables=("search_terms",) + (("targets",) if targets is not None else ()), rows=todo)


def _placement(ctx: K.Context):
    rows = ctx.bundle.get("placements")
    if rows is None or not ctx.campaigns:
        return None
    per: dict[str, dict] = defaultdict(lambda: {
        "top": {"spend": 0.0, "ad_sales": 0.0, "clicks": 0.0},
        "rest": {"spend": 0.0, "ad_sales": 0.0, "clicks": 0.0}})
    for r in rows:
        name = r["placement"].lower()
        if "off" in name:
            continue
        cell = per[r["campaign_id"]]["top" if "top" in name else "rest"]
        for k in cell:
            cell[k] += r[k]
    wins, paid, wrong, set_on, unpaid, blind, out = 0, 0, 0, 0, 0, 0, []
    for cid, v in per.items():
        top, rest = v["top"], v["rest"]
        if min(top["clicks"], rest["clicks"]) < ctx.click_floor:
            continue
        a_top, a_rest = K._acos(top["spend"], top["ad_sales"]), \
            K._acos(rest["spend"], rest["ad_sales"])
        # No campaign row, or no adjustment on it: the pull does not say what
        # is set, which is not the same as nothing being set.
        modifier = (ctx.campaigns.get(cid) or {}).get("placement_top_pct")
        better = a_top is not None and (a_rest is None or a_top <= BETTER * a_rest)
        worse = a_rest is not None and (a_top is None or a_rest <= BETTER * a_top)
        wins += better
        blind += modifier is None
        set_on += bool(modifier)
        paid += better and bool(modifier)
        unpaid += better and modifier == 0
        wrong += worse and bool(modifier)
        out.append({"campaign": ctx.name(cid), "top_of_search_acos":
                    round(100 * a_top, 2) if a_top else None,
                    "rest_acos": round(100 * a_rest, 2) if a_rest else None,
                    "top_of_search_adjustment": modifier,
                    "top_of_search_spend": round(top["spend"], 2)})
    if not out:
        return None
    # In use is an adjustment set anywhere; the verdict suggested is the one
    # the whole picture supports, and none where it is mixed.
    in_use = "yes" if set_on else "unknown" if blind else "no"
    if not set_on:
        suggests = "missed" if wins else "not_applicable"
    elif paid and not wrong and not unpaid:
        suggests = "unproven"
    elif wrong and not paid and not unpaid:
        suggests = "misapplied"
    else:
        suggests = None
    return _lead(
        "t.placement", situation="present" if wins else "absent", in_use=in_use,
        suggests=suggests,
        evidence=(f"Of {K._n(len(out), 'campaign')} with at least {ctx.click_floor} clicks "
                  f"both at top-of-search and elsewhere, top-of-search runs at under "
                  f"{BETTER:.0%} of the rest's ACoS in {wins}: {paid} with a top-of-search "
                  f"adjustment set and {unpaid} with none. {set_on} have one set in all, "
                  f"{wrong} of them where top-of-search is the weaker placement."
                  + (f" The pull does not say what is set on {blind}." if blind else "")),
        confirm="An adjustment that is set says nothing of when: the change history dates "
                "it, and the placement's share of spend and ACoS before and after is the "
                "test. Check the base bids came down with it. Where some campaigns pay "
                "for a winning placement and others pay for a losing one, judge them "
                "apart.",
        tables=("placements", "campaigns"),
        rows=sorted(out, key=lambda x: -x["top_of_search_spend"]))


def _budget_shift(ctx: K.Context):
    if ctx.bundle.get("campaign_daily") is None or not ctx.acos:
        return None
    capped, weak, seen = [], [], 0
    for cid, v in K._serving(ctx).items():
        a = K._acos(v["spend"], v["ad_sales"])
        if v["hours"] is None or v["clicks"] < ctx.click_floor:
            continue
        seen += 1
        row = {"campaign": ctx.name(cid), "serving_hours": round(v["hours"], 1),
               "acos": round(100 * a, 2) if a else None, "spend": round(v["spend"], 2)}
        if v["hours"] < K.CAPPED_HOURS and a is not None and a <= ctx.acos:
            capped.append({**row, "role": "runs out, beats the account"})
        elif v["hours"] >= K.CAPPED_HOURS and (a is None or a > K.HOT_MULTIPLE * ctx.acos):
            weak.append({**row, "role": "serves all day, far above the account"})
    if not seen:
        return None
    present = bool(capped and weak)
    return _lead(
        "t.budget_shift", situation="present" if present else "absent",
        in_use="no" if present else "unknown",
        suggests="missed" if present else "not_applicable" if not capped else None,
        evidence=(f"{K._n(len(capped), 'campaign')} at or under the account's "
                  f"{K._pct(ctx.acos)} ACoS served fewer than {K.CAPPED_HOURS:.0f} hours a "
                  f"day; {K._n(len(weak), 'campaign')} above {K.HOT_MULTIPLE}× that ACoS "
                  f"served all day. Weak campaigns that serve all day spent "
                  f"{K._money(sum(x['spend'] for x in weak))} in {ctx.days} days."),
        confirm="Budget changes in the change history show whether money has been moved "
                "before. Where a winner runs out and nothing weak is funded, the answer is "
                "more budget, not a shift: that is the scale tiers' question.",
        tables=("campaign_daily", "campaigns"),
        rows=sorted(capped + weak, key=lambda x: -x["spend"]))


def _hero_focus(ctx: K.Context):
    everything = ctx.bundle.get("products") or []
    products = [p for p in everything if (p.get("total_sales") or 0) > 0]
    total = sum(p["total_sales"] for p in products)
    # Ad spend on every product, the ones that sold nothing included: they are
    # the long tail the tactic is about.
    spend = sum(p.get("spend") or 0 for p in everything)
    if len(products) < 5 or total <= 0 or spend <= 0:
        return None
    products.sort(key=lambda p: (-p["total_sales"], p["asin"]))
    heroes = products[:max(1, round(len(products) / 5))]
    sales_share = sum(p["total_sales"] for p in heroes) / total
    spend_share = sum(p.get("spend") or 0 for p in heroes) / spend
    present = sales_share >= HERO_SHARE
    backed = spend_share >= sales_share - 0.10 - 1e-9
    return _lead(
        "t.hero_focus", situation="present" if present else "absent",
        in_use="yes" if present and backed else "no" if present else "unknown",
        suggests=("unproven" if backed else "missed") if present else "not_applicable",
        evidence=(f"The top {K._n(len(heroes), 'product')} of the {len(products)} that "
                  f"sold made {sales_share:.0%} of total sales and took {spend_share:.0%} "
                  f"of the ad spend on all {len(everything)} products over {ctx.days} "
                  "days."),
        confirm="Check the heroes can take the spend: stock cover, Buy Box and whether "
                "their total sales, not only their ad sales, grow with it.",
        tables=("products",),
        rows=[{"asin": p["asin"], "title": (p.get("title") or "")[:80],
               "total_sales": round(p["total_sales"], 2),
               "spend": round(p.get("spend") or 0, 2)} for p in heroes])


def _branded(ctx: K.Context) -> list[dict]:
    terms = ctx.bundle.get("search_terms")
    brands = {K._norm(c["brand_name"]) for c in ctx.campaigns.values() if c.get("brand_name")}
    brands = {b for b in brands if len(b) >= 3}
    if terms is None or not brands or not ctx.spend:
        return []
    # The brand as a word of its own: "ace" is not in "bracelet".
    named = re.compile(r"(?<![a-z0-9])(?:" + "|".join(
        re.escape(b) for b in sorted(brands)) + r")(?![a-z0-9])")
    t = {"spend": 0.0, "ad_sales": 0.0, "clicks": 0.0}
    for r in terms:
        if named.search(K._norm(r["query"])):
            for k in t:
                t[k] += r[k]
    share = t["spend"] / ctx.spend
    said = (f"{share:.0%} of ad spend ({K._money(t['spend'])}) went to searches for the "
            f"brand's own name, at {K._pct(K._acos(t['spend'], t['ad_sales']))} ACoS on "
            f"{int(t['clicks']):,} clicks over {ctx.days} days." if t["spend"] > 0 else
            f"No ad spend went to searches for the brand's own name over {ctx.days} days.")
    tables = ("search_terms", "campaigns")
    return [
        _lead("t.brand_defense", situation="unknown", in_use="yes" if t["spend"] > 0 else "no",
              evidence=said,
              confirm="Whether the brand's own terms are under attack is in search query "
                      "performance: the brand's click and purchase share on them, and who "
                      "else is winning. Without that, spend on the name is only spend.",
              tables=tables),
        _lead("t.branded_cap", situation="unknown", in_use="unknown", evidence=said,
              confirm="Only a holdout answers this: branded spend cut on some terms for "
                      "two weeks, total sales compared. A fall in branded spend in the "
                      "daily history with total sales holding is the next best thing.",
              tables=tables)]


def _conquest_products(ctx: K.Context):
    targets, products = ctx.bundle.get("targets"), ctx.bundle.get("products")
    if targets is None or not products:
        return None
    own = {p["asin"].lower() for p in products}
    rows, aimed = [], 0
    for t in targets:
        found = ASIN.search(K._norm(t["text"]))
        if not found:
            continue
        aimed += 1
        if found.group(0) not in own:
            rows.append({"target": t["text"], "campaign": ctx.name(t.get("campaign_id")),
                         "clicks": int(t["clicks"]), "spend": round(t["spend"], 2),
                         "sales": round(t["ad_sales"], 2)})
    spend = sum(x["spend"] for x in rows)
    sales = sum(x["sales"] for x in rows)
    if rows:
        said = (f"{K._n(len(rows), 'product target')} on products that are not among the "
                f"{len(own):,} in the pull spent {K._money(spend)} for {K._money(sales)} "
                f"in sales ({K._pct(K._acos(spend, sales))} ACoS) over {ctx.days} days.")
    elif aimed:
        said = (f"All {K._n(aimed, 'target')} in the pull that name a product name one of "
                f"the {len(own):,} products the account sells.")
    else:
        said = "No target in the pull names a product."
    return _lead(
        "t.conquest_products", situation="unknown", in_use="unknown" if rows else "no",
        evidence=said,
        confirm="The pull holds only products with activity in the window, so a product "
                "missing from it (no sales, a parent of variations) may still be the "
                "brand's own: check the listed products against the catalog before "
                "calling this conquest. Whether a targeted product is weaker (higher price, lower rating) is in "
                "the catalog and offers data, not here. Judge the ACoS against what "
                "acquisition can afford, not the account's average.",
        tables=("targets", "products", "campaigns"),
        rows=sorted(rows, key=lambda x: -x["spend"]))


def _retail(ctx: K.Context) -> list[dict]:
    products = ctx.bundle.get("products")
    if not products:
        return []
    out = []
    # The guards are about advertised products: a discontinued listing with no
    # stock and no spend is nobody's missed tactic.
    advertised = [p for p in products if (p.get("spend") or 0) > 0]
    stocked = [p for p in advertised if p.get("stock") is not None]
    if stocked:
        low = []
        for p in stocked:
            daily = (p.get("total_units") or 0) / ctx.days
            cover = p["stock"] / daily if daily > 0 else None
            if p["stock"] <= 0 or (cover is not None and cover < LOW_COVER_DAYS):
                low.append({"asin": p["asin"], "title": (p.get("title") or "")[:80],
                            "stock": int(p["stock"]),
                            "days_of_cover": round(cover, 1) if cover is not None else 0,
                            "spend": round(p.get("spend") or 0, 2)})
        spend = sum(x["spend"] for x in low)
        out.append(_lead(
            "t.stock_guard", situation="present" if low else "absent", in_use="unknown",
            suggests=None if low else "not_applicable",
            evidence=(f"{K._n(len(low), 'advertised product')} of {len(stocked)} "
                      f"{'has' if len(low) == 1 else 'have'} under {LOW_COVER_DAYS} days of "
                      f"stock at the window's rate of sale; they took {K._money(spend)} of "
                      f"ad spend over {ctx.days} days."),
            confirm="Stock is today's and the spend is the window's: pull spend by day for "
                    "these products and see whether it fell as cover fell. Ads still "
                    "serving on a product that is out is the tactic missed.",
            tables=("products",), rows=sorted(low, key=lambda x: -x["spend"])))
    boxed = [p for p in advertised if p.get("buy_box_pct") is not None]
    if boxed:
        lost = [{"asin": p["asin"], "title": (p.get("title") or "")[:80],
                 "buy_box_pct": round(p["buy_box_pct"], 1),
                 "spend": round(p.get("spend") or 0, 2)}
                for p in boxed if p["buy_box_pct"] < MIN_BUY_BOX]
        spend = sum(x["spend"] for x in lost)
        out.append(_lead(
            "t.buybox_guard", situation="present" if lost else "absent", in_use="unknown",
            suggests=None if lost else "not_applicable",
            evidence=(f"{K._n(len(lost), 'advertised product')} of {len(boxed)} held the "
                      "Buy Box under "
                      f"{MIN_BUY_BOX}% of the time and took {K._money(spend)} of ad spend "
                      f"over {ctx.days} days."),
            confirm="Sponsored Products stop serving by themselves when the featured offer "
                    "is lost, so spend here is from the days it was held, or from other ad "
                    "types. Pull Buy Box and spend by day before calling it missed.",
            tables=("products",), rows=sorted(lost, key=lambda x: -x["spend"])))
    rates = sorted(p["total_units"] / p["sessions"] for p in products
                   if (p.get("sessions") or 0) >= MIN_SESSIONS and p.get("total_units"))
    rated = [p for p in products if p.get("rating") is not None]
    if rates or rated:
        median = rates[len(rates) // 2] if rates else None
        weak = []
        for p in products:
            if (p.get("spend") or 0) <= 0:
                continue
            why = []
            if median and (p.get("sessions") or 0) >= MIN_SESSIONS:
                rate = (p.get("total_units") or 0) / p["sessions"]
                if rate < WEAK_LISTING * median:
                    why.append(f"converts {rate:.1%} of sessions against a median {median:.1%}")
            if p.get("rating") is not None and p["rating"] < MIN_RATING:
                why.append(f"rated {p['rating']:.1f}")
            if why:
                weak.append({"asin": p["asin"], "title": (p.get("title") or "")[:80],
                             "why": ", ".join(why), "spend": round(p["spend"], 2)})
        spend = sum(x["spend"] for x in weak)
        out.append(_lead(
            "t.fix_listing", situation="present" if weak else "absent", in_use="unknown",
            suggests=None if weak else "not_applicable",
            evidence=(f"{K._n(len(weak), 'advertised product')} "
                      f"{'converts' if len(weak) == 1 else 'convert'} under half the "
                      f"account's median product, or {'is' if len(weak) == 1 else 'are'} "
                      f"rated under {MIN_RATING}; together they took {K._money(spend)} of ad "
                      f"spend over {ctx.days} days."),
            confirm="A low conversion rate can be the traffic, not the listing: compare "
                    "the product's purchase share with its click share on its main terms. "
                    "Whether spend was held while the listing was fixed is in the daily "
                    "spend and the change history.",
            tables=("products",), rows=sorted(weak, key=lambda x: -x["spend"])))
    return out


def _funnel(ctx: K.Context) -> list[dict]:
    daily = D.in_window(ctx.bundle.get("campaign_daily"), ctx.bundle)
    if not daily or not ctx.campaigns or not ctx.spend:
        return []
    kinds = {k: {"spend": 0.0, "ad_sales": 0.0} for k in ("display", "brands", "untyped")}
    for r in daily:
        ad_type = ((ctx.campaigns.get(r["campaign_id"]) or {}).get("ad_type") or "").lower()
        kind = "display" if "display" in ad_type else "brands" if "brand" in ad_type \
            else None if "product" in ad_type else "untyped"
        if kind:
            kinds[kind]["spend"] += r["spend"]
            kinds[kind]["ad_sales"] += r["ad_sales"]
    sd, sb, untyped = kinds["display"], kinds["brands"], kinds["untyped"]

    def took(name: str, v: dict) -> str:
        if v["spend"] <= 0:
            return f"{name} took no ad spend"
        return (f"{name} took {v['spend'] / ctx.spend:.0%} of ad spend ({K._money(v['spend'])}, "
                f"{K._pct(K._acos(v['spend'], v['ad_sales']))} ACoS)")

    said = f"{took('Sponsored Display', sd)}; {took('Sponsored Brands', sb)}, over " \
           f"{ctx.days} days."
    if untyped["spend"] > 0:
        said += (f" {untyped['spend'] / ctx.spend:.0%} of ad spend is on campaigns whose ad "
                 "type the pull does not give.")
    tables = ("campaign_daily", "campaigns")
    # Spend by ad type is a fact; what it is aimed at is not in the pull, and
    # neither is DSP, so neither tactic is called in use or not from here.
    return [
        _lead("t.remarket", situation="unknown", in_use="unknown", evidence=said,
              confirm="Display spend is remarketing only if it is aimed at viewers and "
                      "past shoppers: read the campaigns' targeting. Its attributed sales "
                      "count views as well as clicks, so judge it on new-to-brand orders "
                      "or a holdout. DSP is not in this pull: no display spend here does "
                      "not mean no remarketing.",
              tables=tables),
        _lead("t.upper_funnel", situation="unknown", in_use="unknown", evidence=said,
              confirm="Whether search demand is capped is in impression share and search "
                      "query volume. Display and Sponsored Brands are upper-funnel only "
                      "where they are video or aimed at shoppers who have not searched "
                      "for the brand; DSP is not in this pull.",
              tables=tables)]


def _tacos_guard(ctx: K.Context):
    rows = D.in_window(ctx.bundle.get("account_daily"), ctx.bundle)
    if len(rows) < 28 or any(r.get("total_sales") is None for r in rows):
        return None
    days = sorted({r["date"] for r in rows})
    mid = days[len(days) // 2]
    keys = ("spend", "ad_sales", "total_sales")
    early, late = [d for d in days if d < mid], [d for d in days if d >= mid]
    # Per day, so a half with a day more or a day missing is not growth.
    first = {k: v / len(early) for k, v in D.totals(
        [r for r in rows if r["date"] < mid], keys).items()}
    second = {k: v / len(late) for k, v in D.totals(
        [r for r in rows if r["date"] >= mid], keys).items()}
    if min(first.values()) <= 0 or second["total_sales"] <= 0:
        return None
    ad, total, spend = (second[k] / first[k] - 1 for k in ("ad_sales", "total_sales", "spend"))
    # In dollars: ads that only add sales lift the total by all they gained,
    # whatever share of sales they are. The total "does not follow" when it
    # rose by less than half of what ad sales rose by.
    gained = second["ad_sales"] - first["ad_sales"]
    followed = second["total_sales"] - first["total_sales"]
    present = ad >= GROWTH and followed < FOLLOW * gained
    held = spend <= HELD + 1e-9
    return _lead(
        "t.tacos_guard", situation="present" if present else "absent",
        in_use=("yes" if held else "no") if present else "unknown",
        suggests=("unproven" if held else "missed") if present else "not_applicable",
        evidence=(f"Second half of the window against the first, per day: ad sales "
                  f"{ad:+.0%} ({K._money(gained)} a day), total sales {total:+.0%} "
                  f"({K._money(followed)} a day), ad spend {spend:+.0%}. TACoS went from "
                  f"{first['spend'] / first['total_sales']:.1%} to "
                  f"{second['spend'] / second['total_sales']:.1%}."),
        confirm="Two halves of one window can differ for the season, a deal, a stockout "
                "or a price change: check each before reading this as ads replacing "
                "organic sales, and compare with the same weeks a year earlier if the "
                "source holds them.",
        tables=("account_daily",))


def _restructure(ctx: K.Context):
    targets = ctx.bundle.get("targets")
    if targets is None:
        return None
    groups: dict[str, dict] = defaultdict(lambda: {"matches": set(), "spend": 0.0,
                                                   "campaign_id": None})
    for t in targets:
        match = (t["match_type"] or "").lower()
        if match in KEYWORD_MATCHES and _enabled(t):
            g = groups[t["ad_group_id"]]
            g["matches"].add(match)
            g["spend"] += t["spend"]
            g["campaign_id"] = t.get("campaign_id")
    total = sum(g["spend"] for g in groups.values())
    if len(groups) < 3 or total <= 0:
        return None
    mixed = [{"ad_group_id": gid, "campaign": ctx.name(g["campaign_id"]),
              "match_types": ", ".join(sorted(g["matches"])), "spend": round(g["spend"], 2)}
             for gid, g in groups.items() if len(g["matches"]) > 1]
    share = sum(x["spend"] for x in mixed) / total
    return _lead(
        "t.restructure",
        situation="present" if share >= MIXED else "absent" if share <= CLEAN else "unknown",
        in_use="no" if share >= MIXED else "unknown",
        suggests="missed" if share >= MIXED else "not_applicable" if share <= CLEAN else None,
        evidence=(f"{K._n(len(mixed), 'ad group')} of {len(groups)} "
                  f"{'holds' if len(mixed) == 1 else 'hold'} more than one keyword match "
                  f"type, carrying {share:.0%} of keyword spend."),
        confirm="Mixed match types are a problem only where they stop a bid being "
                "controlled: check whether the same search term is bought by several ad "
                "groups at different prices. Whether campaigns mix products is in the "
                "advertised-product report, not this pull.",
        tables=("targets", "campaigns"), rows=sorted(mixed, key=lambda x: -x["spend"]))


READERS = (_cut_bleeders, _bid_to_target, _harvest, _placement, _budget_shift, _hero_focus,
           _branded, _conquest_products, _retail, _funnel, _tacos_guard, _restructure)


def read(bundle: dict) -> dict:
    """The platform's first reading of the playbook from the pulled account.

    For each tactic the pull can show: whether its situation is present,
    whether the account's state shows it in use, and what must be checked
    before either is believed. `suggests` is a verdict to test, set only
    where both answers are known. The tactics the pull cannot show are listed
    with where to look, so nothing is silently skipped."""
    ctx = K.Context(bundle)
    leads: list[dict] = []
    for reader in READERS:
        try:
            found = reader(ctx)
        except (ArithmeticError, AttributeError, KeyError, TypeError, ValueError):
            continue  # this pull cannot be read for it: it is listed as not read
        leads += found if isinstance(found, list) else [found] if found else []
    seen = {lead["tactic"] for lead in leads}
    return {"leads": leads,
            "not_read": [{"tactic": t.key, "title": t.title,
                          "why": t.unseen or "the platform's first reading made no call on "
                                             "this: its pull holds too little for it, or "
                                             "not the data it needs. Read it yourself",
                          "look": t.look, "footprint": t.footprint}
                         for t in TACTICS if t.key not in seen]}
