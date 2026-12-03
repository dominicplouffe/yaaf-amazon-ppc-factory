"""ppckit — the arithmetic every seat of an Amazon PPC audit computes the same way.

This file is the whole kit. It is pure standard-library Python (3.11+) so the
platform can hand it to a sandbox as one file (the `plugin_file` tool, name "kit", writes it to
`ppckit.py` in the workspace) and import it itself — the reviewer re-runs a
script against the same functions the analyst used, and the platform checks
the same formulas it tested.

It decides nothing about what is a finding. It answers questions an analyst
asks: is this zero-order streak luck? did conversion really change between two
periods? what sales does a customer bring after the first order? what bid hits this
cost per order? how do sales respond to spend here, and how well would that
have predicted this account's own past?

    import ppckit as k
    k.stats.zero_order_probability(clicks=30, cvr=0.10)      # 0.042
    k.economics.lifetime_sales(30, 27, repeat_rate=0.41)       # sales, never profit
    k.economics.new_buyer_value(spend, sales, orders, ntb_orders, ntb_sales,
                                repeat_rate=0.41)  # before cutting what wins new buyers
    k.bids.target_bid(order_value=34, cvr=0.15, target_acos=0.28)
    k.forecast.allocate(pools, baseline, window_days=60)
    k.products.halo(rows)            # which advertised products sell their siblings
    k.products.door_candidates(rows) # the variant shoppers click most, under-advertised
    k.spend.sustained(now, before, cvr=0.1, days=60)   # waste only if long and loud
    k.placement.top_of_search(now, before)
    k.share.gaps(search_query_rows)  # market share, and where it is not won
    k.forecast.backtest(campaign_daily)
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from types import SimpleNamespace

VERSION = "2026.12.2"
#: The tiers of extra monthly spend an audit prices, in dollars.
SCALE_TIERS = (10_000, 25_000, 50_000, 100_000)


# ── statistics ──────────────────────────────────────────────────────────────────

def zero_order_probability(clicks: float, cvr: float) -> float:
    """Chance of `clicks` clicks and no order if the true conversion rate is `cvr`."""
    if clicks <= 0:
        return 1.0
    cvr = min(max(float(cvr), 0.0), 1.0)
    return (1.0 - cvr) ** float(clicks)


def clicks_needed(cvr: float, confidence: float = 0.95) -> int:
    """Clicks with no order before 'it converts at `cvr`' is unlikely at `confidence`."""
    cvr = min(max(float(cvr), 1e-9), 0.999999)
    return int(math.ceil(math.log(1 - confidence) / math.log(1 - cvr)))


def shrunk_rate(successes: float, trials: float, prior_rate: float,
                prior_strength: float = 20.0) -> float:
    """A small sample's rate pulled toward its group's: a beta prior worth
    `prior_strength` trials at `prior_rate`."""
    a = prior_rate * prior_strength + successes
    return a / (prior_strength + trials) if (prior_strength + trials) > 0 else prior_rate


def _betacf(a: float, b: float, x: float) -> float:
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab * x / qap
    d = 1.0 / (d if abs(d) > 1e-300 else 1e-300)
    h = d
    for m in range(1, 300):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > 1e-300 else 1e-300)
        c = 1.0 + aa / c if abs(c) > 1e-300 else 1e300
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > 1e-300 else 1e-300)
        c = 1.0 + aa / c if abs(c) > 1e-300 else 1e300
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < 1e-12:
            break
    return h


def beta_cdf(x: float, a: float, b: float) -> float:
    """Regularised incomplete beta I_x(a, b)."""
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    ln = (math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
          + a * math.log(x) + b * math.log(1 - x))
    front = math.exp(ln)
    if x < (a + 1) / (a + b + 2):
        return front * _betacf(a, b, x) / a
    return 1.0 - front * _betacf(b, a, 1 - x) / b


def _beta_quantile(p: float, a: float, b: float) -> float:
    lo, hi = 0.0, 1.0
    for _ in range(100):
        mid = (lo + hi) / 2
        if beta_cdf(mid, a, b) < p:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def beta_interval(successes: float, trials: float, prior_rate: float | None = None,
                  prior_strength: float = 0.0, level: float = 0.9) -> tuple[float, float]:
    """Credible interval for a rate. With no prior, a flat Beta(1, 1)."""
    if prior_rate is None or prior_strength <= 0:
        a0, b0 = 1.0, 1.0
    else:
        a0, b0 = prior_rate * prior_strength, (1 - prior_rate) * prior_strength
    a, b = a0 + successes, b0 + max(trials - successes, 0)
    tail = (1 - level) / 2
    return _beta_quantile(tail, a, b), _beta_quantile(1 - tail, a, b)


def prob_rate_below(successes: float, trials: float, threshold: float,
                    prior_rate: float | None = None, prior_strength: float = 0.0) -> float:
    """Posterior probability that the true rate is below `threshold` — e.g. that a
    keyword's conversion rate is too low for its bid to meet its cost-per-order bar."""
    if prior_rate is None or prior_strength <= 0:
        a0, b0 = 1.0, 1.0
    else:
        a0, b0 = prior_rate * prior_strength, (1 - prior_rate) * prior_strength
    return beta_cdf(threshold, a0 + successes, b0 + max(trials - successes, 0))


def _normal_sf(z: float) -> float:
    return 0.5 * math.erfc(z / math.sqrt(2))


def rate_change(successes_before: float, trials_before: float,
                successes_after: float, trials_after: float) -> dict:
    """Did a rate (orders per click, clicks per impression) change between two
    periods by more than chance? Two-proportion test, two-sided."""
    n1, n2 = float(trials_before), float(trials_after)
    if n1 <= 0 or n2 <= 0:
        return {"rate_before": None, "rate_after": None, "p_value": None,
                "significant": False, "note": "a period has no trials"}
    p1, p2 = successes_before / n1, successes_after / n2
    pooled = (successes_before + successes_after) / (n1 + n2)
    se = math.sqrt(max(pooled * (1 - pooled) * (1 / n1 + 1 / n2), 1e-18))
    z = (p2 - p1) / se
    p_value = min(1.0, 2 * _normal_sf(abs(z)))
    return {"rate_before": p1, "rate_after": p2,
            "relative_change": (p2 / p1 - 1) if p1 > 0 else None,
            "z": z, "p_value": p_value, "significant": p_value < 0.05,
            "note": ("small counts: treat as indicative"
                     if min(successes_before, successes_after) < 5 else "")}


def one_in(probability: float) -> str:
    """A probability in words a manager reads: 'about 1 in 20'."""
    if probability is None:
        return "unknown"
    if probability <= 0.001:
        return "under 1 in 1,000"
    if probability >= 0.5:
        return f"{probability:.0%}"
    return f"about 1 in {round(1 / probability):,}"


stats = SimpleNamespace(
    zero_order_probability=zero_order_probability, clicks_needed=clicks_needed,
    shrunk_rate=shrunk_rate, beta_cdf=beta_cdf, beta_interval=beta_interval,
    prob_rate_below=prob_rate_below, rate_change=rate_change, one_in=one_in)


# ── economics ───────────────────────────────────────────────────────────────────

# An advertising audit judges efficiency by ACoS and TACoS (or ROAS). Nothing
# here knows a fee, a product cost or a margin: that is a P&L, another job.


def lifetime_sales(first_order_value: float, repeat_order_value: float, *,
                   repeat_rate: float | None = None, monthly_churn: float | None = None,
                   orders_per_month: float = 1.0, horizon_months: int = 12) -> dict:
    """The sales a new customer brings over `horizon_months`.

    Two models, said in the answer: a repeat-rate model (each order is followed
    by another with probability `repeat_rate`) or a subscription survival model
    (a subscriber orders `orders_per_month` times a month and leaves with
    probability `monthly_churn` each month)."""
    if monthly_churn is not None:
        c = min(max(float(monthly_churn), 1e-6), 1.0)
        survival = sum((1 - c) ** m for m in range(1, horizon_months))
        repeats = survival * orders_per_month
        model = (f"subscription: {c:.1%} monthly churn, {orders_per_month:g} order(s) a "
                 f"month, {horizon_months} months")
    elif repeat_rate is not None:
        r = min(max(float(repeat_rate), 0.0), 0.99)
        cap = max(int(horizon_months * orders_per_month), 1)
        repeats = sum(r ** i for i in range(1, cap + 1))
        model = f"repeat rate {r:.0%} per order, at most {cap} repeat orders in {horizon_months} months"
    else:
        repeats, model = 0.0, "no repeat data: first order only"
    total = first_order_value + repeats * repeat_order_value
    return {"expected_repeat_orders": round(repeats, 3),
            "lifetime_sales": round(total, 2), "model": model}


def lifetime_acos(first_order_acos: float, first_order_value: float,
                  lifetime_sales: float) -> float:
    """The ad cost of winning a customer over all the sales he brings: an ACoS
    of 0.90 on a $30 first order is 0.30 over $90 of sales in the horizon."""
    return first_order_acos * first_order_value / lifetime_sales if lifetime_sales else 0.0


def first_order_acos_for(acos_goal: float, first_order_value: float,
                         lifetime_sales: float) -> float:
    """The first-order ACoS that holds `acos_goal` over a customer's sales in
    the horizon. The goal is the owner's, or the account's own ACoS."""
    return acos_goal * lifetime_sales / first_order_value if first_order_value else 0.0


def cost_per_new_customer(spend: float, new_to_brand_orders: float) -> float | None:
    return spend / new_to_brand_orders if new_to_brand_orders else None


def new_buyer_value(spend: float, sales: float, orders: float, new_buyer_orders: float,
                    new_buyer_sales: float, *, repeat_order_value: float | None = None,
                    repeat_rate: float | None = None, monthly_churn: float | None = None,
                    horizon_months: int = 12) -> dict:
    """What a campaign, target, placement or hour pays for a new buyer, and
    what that buyer is worth in sales over his first year: the check before
    anything that wins new buyers is cut on its first order's ACoS.

    `new_buyer_orders` and `new_buyer_sales` come from Amazon's new-to-brand
    columns for the same rows as `spend`, `sales` and `orders`. Returns:

    share            percent of its orders from buyers new to the brand
    cost_per_buyer   ad spend per new buyer
    first_acos       ACoS as Amazon counts it (percent)
    year_acos        ACoS once a new buyer's repeat orders over the horizon
                     are counted (percent); equal to first_acos without
                     repeat data
    model            how the year was counted, said in the answer"""
    spend, sales, orders = float(spend), float(sales), float(orders)
    nbo, nbs = float(new_buyer_orders), float(new_buyer_sales)
    first = nbs / nbo if nbo else 0.0
    life = lifetime_sales(first, repeat_order_value if repeat_order_value is not None else first,
                          repeat_rate=repeat_rate, monthly_churn=monthly_churn,
                          horizon_months=horizon_months)
    repeat_sales = nbo * (life["lifetime_sales"] - first)
    year_sales = sales + repeat_sales
    return {"share": round(100 * nbo / orders, 1) if orders else None,
            "cost_per_buyer": round(spend / nbo, 2) if nbo else None,
            "first_acos": round(100 * spend / sales, 1) if sales else None,
            "year_acos": round(100 * spend / year_sales, 1) if year_sales else None,
            "model": life["model"]}


economics = SimpleNamespace(
    lifetime_sales=lifetime_sales, lifetime_acos=lifetime_acos,
    first_order_acos_for=first_order_acos_for,
    cost_per_new_customer=cost_per_new_customer, new_buyer_value=new_buyer_value)


# ── bids and budgets ────────────────────────────────────────────────────────────

def target_bid(order_value: float, cvr: float, target_acos: float) -> float:
    """The highest CPC that still meets `target_acos`: order value × cvr × target."""
    return round(float(order_value) * float(cvr) * float(target_acos), 2)


def budget_for_full_day(daily_budget: float, serving_hours: float, cap: float = 3.0) -> float:
    """The daily budget that would have stayed in budget all day, at most `cap`×."""
    hours = max(float(serving_hours), 0.5)
    return round(float(daily_budget) * min(24.0 / hours, cap), 2)


def placement_multiplier(base_bid: float, wanted_bid: float) -> int:
    """The placement adjustment (0-900%) that lifts `base_bid` to `wanted_bid`."""
    if base_bid <= 0:
        return 0
    return int(min(max(round((wanted_bid / base_bid - 1) * 100), 0), 900))


bids = SimpleNamespace(target_bid=target_bid, budget_for_full_day=budget_for_full_day,
                       placement_multiplier=placement_multiplier)


# ── products: what is advertised against what is bought ─────────────────────────
#
# Amazon credits an ad with every product of the brand the shopper then buys.
# "Same SKU" sales are those of the advertised product itself; the rest went to
# a sibling. A product whose ad mostly sells its siblings is a door into the
# family: judge it on everything its clicks sell, never on its own sales alone.

HERO_OTHER_SHARE = 0.4
HERO_MIN_ORDERS = 10
DOOR_MIN_IMPRESSIONS = 2000
DOOR_CTR_LIFT = 1.25
DOOR_MAX_SPEND_SHARE = 0.5


def _ratio(a, b):
    return a / b if b else None


def halo(rows: list[dict], *, min_orders: int = HERO_MIN_ORDERS,
         other_share: float = HERO_OTHER_SHARE) -> dict:
    """For each advertised product: how much of what its ads sold was another
    product of the brand. Rows carry asin, spend, clicks, impressions, ad_sales,
    same_sku_sales, ad_orders (and parent, title when known). `role` is "door"
    when at least `other_share` of its ad sales went to siblings on at least
    `min_orders` orders, "self" when it mostly sells itself, "thin" below the
    order floor: a thin row is not a result."""
    out, tot_sales, tot_same = [], 0.0, 0.0
    for r in rows:
        sales = float(r.get("ad_sales") or 0)
        same = r.get("same_sku_sales")
        if same is None or sales <= 0:
            continue
        same = min(float(same), sales)
        spend, orders = float(r.get("spend") or 0), float(r.get("ad_orders") or 0)
        share = 1 - same / sales
        tot_sales += sales
        tot_same += same
        out.append({"asin": r.get("asin"), "parent": r.get("parent"), "title": r.get("title"),
                    "spend": round(spend, 2), "ad_sales": round(sales, 2),
                    "same_sku_sales": round(same, 2), "other_sku_sales": round(sales - same, 2),
                    "other_sku_share": round(share, 4), "ad_orders": orders,
                    "acos": _ratio(spend, sales), "acos_same_sku": _ratio(spend, same),
                    "ctr": _ratio(float(r.get("clicks") or 0), float(r.get("impressions") or 0)),
                    "role": "thin" if orders < min_orders else
                            "door" if share >= other_share else "self"})
    out.sort(key=lambda x: -x["other_sku_sales"])
    doors = [x for x in out if x["role"] == "door"]
    return {"ad_sales": round(tot_sales, 2), "same_sku_sales": round(tot_same, 2),
            "other_sku_share": round(1 - tot_same / tot_sales, 4) if tot_sales else None,
            "doors": len(doors),
            "door_ad_sales": round(sum(x["ad_sales"] for x in doors), 2),
            "rows": out}


def door_candidates(rows: list[dict], *, min_impressions: int = DOOR_MIN_IMPRESSIONS,
                    lift: float = DOOR_CTR_LIFT) -> list[dict]:
    """Inside each product family (rows sharing `parent`): the variant shoppers
    click more than its siblings, and how little of the family's ad spend it
    gets. A candidate needs enough impressions on both sides, a click rate at
    least `lift` times the siblings', a difference chance does not explain, and
    under half the family's spend. It is a test to run, not a result."""
    families: dict[str, list[dict]] = {}
    for r in rows:
        if r.get("parent") and float(r.get("impressions") or 0) > 0:
            families.setdefault(str(r["parent"]), []).append(r)
    out = []
    for parent, kids in families.items():
        if len(kids) < 2:
            continue
        spend = sum(float(k.get("spend") or 0) for k in kids)
        for k in kids:
            imp, clk = float(k["impressions"]), float(k.get("clicks") or 0)
            rest_imp = sum(float(x["impressions"]) for x in kids if x is not k)
            rest_clk = sum(float(x.get("clicks") or 0) for x in kids if x is not k)
            if imp < min_impressions or rest_imp < min_impressions or not rest_clk:
                continue
            test = rate_change(rest_clk, rest_imp, clk, imp)
            share = _ratio(float(k.get("spend") or 0), spend)
            if clk / imp >= lift * (rest_clk / rest_imp) and test["significant"] \
                    and share is not None and share < DOOR_MAX_SPEND_SHARE:
                out.append({"parent": parent, "asin": k.get("asin"), "title": k.get("title"),
                            "ctr": clk / imp, "siblings_ctr": rest_clk / rest_imp,
                            "ctr_lift": (clk / imp) / (rest_clk / rest_imp),
                            "p_value": test["p_value"], "spend_share": round(share, 4),
                            "siblings": len(kids) - 1})
    out.sort(key=lambda x: -x["ctr_lift"])
    return out


def shared_words(doors: list[str], others: list[str], *, min_share: float = 0.6) -> list[dict]:
    """Words that most door products' titles carry and most other titles do
    not: the pattern, if there is one ("1 pack", "red", "8x10"). Needs at least
    three doors; fewer is an anecdote."""
    def words(t):
        return set(w for w in "".join(c.lower() if c.isalnum() else " " for c in t).split()
                   if len(w) > 1 or w.isdigit())
    if len(doors) < 3 or not others:
        return []
    d, o = [words(t) for t in doors], [words(t) for t in others]
    out = []
    for w in set().union(*d):
        in_d = sum(w in t for t in d) / len(d)
        in_o = sum(w in t for t in o) / len(o)
        if in_d >= min_share and in_o <= in_d / 2:
            out.append({"word": w, "in_doors": round(in_d, 3), "in_others": round(in_o, 3)})
    out.sort(key=lambda x: (-(x["in_doors"] - x["in_others"]), x["word"]))
    return out


products = SimpleNamespace(halo=halo, door_candidates=door_candidates,
                           shared_words=shared_words)


# ── spend: waste is long and loud, or it is not waste ───────────────────────────

WASTE_MIN_DAYS = 30
WASTE_MIN_PERIOD_CLICKS = 5
OVER_MIN_ORDERS = 5


def sustained(now: dict, before: dict | None, *, cvr: float, days: int,
              limit_acos: float | None = None) -> dict:
    """Is this target, term or campaign bad for long enough, on enough volume,
    to act on? `now` and `before` are {clicks, orders, spend, sales} for the
    window and for the period before it of the same length; `days` is the
    window's length. Verdicts:

    waste      no orders in either period, on enough clicks that luck is under
               1 in 20 at the account's conversion rate, over 30 days or more
    over       sells, but above `limit_acos` in both periods on 5+ orders each
    too_new    it did not run (or barely ran) in the earlier period
    too_thin   too few clicks or orders to tell
    fine       none of the above

    Only waste and over are safe to call a saving."""
    clicks, orders = float(now.get("clicks") or 0), float(now.get("orders") or 0)
    need = clicks_needed(cvr) if 0 < cvr < 1 else None
    if days < WASTE_MIN_DAYS:
        return {"verdict": "too_new", "why": f"the window is {days} days; {WASTE_MIN_DAYS} needed"}
    if before is None or float(before.get("clicks") or 0) < WASTE_MIN_PERIOD_CLICKS:
        return {"verdict": "too_new", "why": "it barely ran in the period before"}
    b_clicks, b_orders = float(before["clicks"]), float(before.get("orders") or 0)
    if orders == 0 and b_orders == 0:
        total = clicks + b_clicks
        if need is None or total < need:
            return {"verdict": "too_thin", "clicks": total, "clicks_needed": need,
                    "why": "a streak this short happens by chance"}
        return {"verdict": "waste", "clicks": total, "clicks_needed": need,
                "days": 2 * days, "luck": zero_order_probability(total, cvr),
                "monthly_usd": round(float(now.get("spend") or 0) * 30 / days, 2),
                "why": f"no order on {total:.0f} clicks over {2 * days} days"}
    if limit_acos is not None:
        a_now = _ratio(float(now.get("spend") or 0), float(now.get("sales") or 0))
        a_bef = _ratio(float(before.get("spend") or 0), float(before.get("sales") or 0))
        if min(orders, b_orders) < OVER_MIN_ORDERS:
            return {"verdict": "too_thin", "why": "under 5 orders in a period"}
        if a_now is not None and a_bef is not None and a_now > limit_acos < a_bef:
            sales = float(now.get("sales") or 0)
            return {"verdict": "over", "acos": a_now, "acos_before": a_bef, "days": 2 * days,
                    "monthly_usd": round((float(now["spend"]) - sales * limit_acos) * 30 / days, 2),
                    "why": f"over {limit_acos:.0%} in both periods"}
    return {"verdict": "fine", "why": "it sells within the limit, or did in one period"}


spend = SimpleNamespace(sustained=sustained)


# ── placement: does the top of search pay? ──────────────────────────────────────

TOS_MIN_CLICKS = 200
TOS_WORSE = 1.15


def _place(rows) -> dict:
    t = {k: sum(float(r.get(k) or 0) for r in rows)
         for k in ("impressions", "clicks", "spend", "ad_sales", "ad_orders")}
    t.update(acos=_ratio(t["spend"], t["ad_sales"]), cvr=_ratio(t["ad_orders"], t["clicks"]),
             cpc=_ratio(t["spend"], t["clicks"]), ctr=_ratio(t["clicks"], t["impressions"]))
    return t


def top_of_search(now: list[dict], before: list[dict] | None = None) -> dict:
    """The top of search against every other placement, now and (when given)
    in the period before. Rows carry placement, impressions, clicks, spend,
    ad_sales, ad_orders. `read` is "pays" (ACoS at or under the rest), "does_not_pay"
    (ACoS over 1.15 times the rest), "even", "not_used" (under 5% of spend), or
    "unclear" when either side has under 200 clicks: leave an unclear reading
    off the deck."""
    def side(rows):
        top = [r for r in rows if "top" in str(r.get("placement", "")).lower()]
        rest = [r for r in rows if r not in top]
        t, o = _place(top), _place(rest)
        total = t["spend"] + o["spend"]
        t["spend_share"] = _ratio(t["spend"], total)
        return t, o

    top, rest = side(now)
    out = {"top": top, "rest": rest, "before": None}
    if before:
        b_top, b_rest = side(before)
        out["before"] = {"top": b_top, "rest": b_rest}
    if min(top["clicks"], rest["clicks"]) < TOS_MIN_CLICKS:
        out["read"] = "not_used" if (top["spend_share"] or 0) < 0.05 and \
            rest["clicks"] >= TOS_MIN_CLICKS else "unclear"
        return out
    out["cvr_test"] = rate_change(rest["ad_orders"], rest["clicks"],
                                  top["ad_orders"], top["clicks"])
    if top["acos"] is None or rest["acos"] is None:
        out["read"] = "unclear"
    elif top["acos"] <= rest["acos"]:
        out["read"] = "pays"
    elif top["acos"] > TOS_WORSE * rest["acos"]:
        out["read"] = "does_not_pay"
    else:
        out["read"] = "even"
    return out


placement = SimpleNamespace(top_of_search=top_of_search)


# ── share: the market, the brand's part of it, and where it is not won ──────────

SHARE_MIN_PURCHASES = 50
SHARE_ABSENT = 0.01
SHARE_DROP = 0.7


def share_gaps(rows: list[dict], *, min_purchases: int = SHARE_MIN_PURCHASES,
               gain: float = 0.10) -> dict:
    """Market share by search query, from Search Query Performance rows:
    query, market_impressions, brand_impressions, market_clicks, brand_clicks,
    market_purchases, brand_purchases (and ad_spend when joined). Queries
    under `min_purchases` market purchases are pooled out as noise. Each row
    gets its three shares and a `pattern`:

    absent         under 1% of impressions: the brand is not in the search
    rarely_seen    wins its share of purchases when seen, seen too little:
                   ads and rank; this is where new money goes
    not_clicked    seen, clicked less than its share: image, price, rating
    not_bought     clicked, bought less than its share: page, offer, reviews
    holding        no step loses share

    `headroom_purchases` (rarely_seen only) is what `gain` more points of
    impression share would sell at today's win rate; it is a ceiling for the
    forecast, never a promise."""
    out, m_p, b_p = [], 0.0, 0.0
    for r in rows:
        mp = float(r.get("market_purchases") or 0)
        mi, mc = float(r.get("market_impressions") or 0), float(r.get("market_clicks") or 0)
        if mp < min_purchases or not mi or not mc:
            continue
        bp = float(r.get("brand_purchases") or 0)
        i_s = float(r.get("brand_impressions") or 0) / mi
        c_s = float(r.get("brand_clicks") or 0) / mc
        p_s = bp / mp
        m_p += mp
        b_p += bp
        head = None
        if i_s < SHARE_ABSENT:
            pattern, lever = "absent", "add the search, if the product fits it"
        elif c_s < SHARE_DROP * i_s:
            pattern, lever = "not_clicked", "main image, price shown, rating"
        elif p_s < SHARE_DROP * c_s:
            pattern, lever = "not_bought", "detail page, offer, reviews"
        elif p_s >= i_s:
            pattern, lever = "rarely_seen", "more ad coverage and rank"
            head = mp * (p_s / i_s) * min(i_s + gain, 1.0) - bp
        else:
            pattern, lever = "holding", "keep"
        out.append({"query": r.get("query"), "market_purchases": mp, "brand_purchases": bp,
                    "impression_share": round(i_s, 4), "click_share": round(c_s, 4),
                    "purchase_share": round(p_s, 4), "pattern": pattern, "lever": lever,
                    "headroom_purchases": round(head, 1) if head is not None else None,
                    "missed_purchases": round(mp - bp, 1),
                    "ad_spend": r.get("ad_spend")})
    out.sort(key=lambda x: (-(x["headroom_purchases"] or 0), -x["missed_purchases"]))
    return {"market_purchases": round(m_p, 1), "brand_purchases": round(b_p, 1),
            "purchase_share": round(b_p / m_p, 4) if m_p else None,
            "queries": len(out),
            "by_pattern": {p: round(sum(x["market_purchases"] for x in out if x["pattern"] == p), 1)
                           for p in ("absent", "rarely_seen", "not_clicked", "not_bought",
                                     "holding")},
            "rows": out}


share = SimpleNamespace(gaps=share_gaps)


# ── forecast ────────────────────────────────────────────────────────────────────
#
# A response curve with diminishing returns, sales = k · spend^b (0 < b ≤ 1),
# anchored on each pool's own spend and sales today. b is fitted by least
# squares on log sales against log spend when there are ≥ 21 days with real
# movement in spend, shrunk toward a prior by w = n / (n + 30); otherwise the
# prior is used and said. Priors are educated assumptions, overridable per pool:
#   impression_share 0.6 (auction maths: click elasticity 1.5 → spend^0.6),
#   budget_capped 0.9 (same auctions later in the day), new_targets 0.7,
#   share_of_search 0.6, acquisition 0.6.
# Ceilings come from the evidence: full-day serving (≤ 3×), 85% impression share
# (≤ 4×), 1.5× a search term's sales, +10 points of market share (≤ 3×), and any
# lower ceiling the analyst states (stock, search volume). Allocation is
# equimarginal: each dollar goes where the next is cheapest. TACoS counts only
# the incremental share of attributed sales by traffic.

PRIORS = {"impression_share": 0.6, "budget_capped": 0.9, "new_targets": 0.7,
          "share_of_search": 0.6, "acquisition": 0.6}
KINDS = tuple(PRIORS)
INCREMENTALITY = {"branded": 0.15, "non_branded": 0.5, "competitor": 0.6}
MIN_DAYS = 21
MIN_LOG_SPEND_SD = 0.15
SHRINK_DAYS = 30
IMPRESSION_SHARE_CAP = 0.85
MAX_SCALE = {"impression_share": 4.0, "budget_capped": 3.0, "new_targets": 1.5,
             "share_of_search": 3.0, "acquisition": 3.0}
SHARE_GAIN = 0.10


class PoolProblem(ValueError):
    pass


@dataclass
class Curve:
    name: str
    kind: str
    traffic: str
    s0: float
    q0: float
    b: float
    k: float
    s_max: float
    basis: str
    incrementality: float = 0.5

    def sales(self, s: float) -> float:
        return self.k * s ** self.b

    def spend_at_marginal(self, lam: float) -> float:
        """Spend where the next dollar returns 1/lam in sales (marginal ACoS lam)."""
        if self.b >= 0.999:
            return self.s_max if lam >= 1 / self.k else self.s0
        base = lam * self.k * self.b
        if base <= 0:
            return self.s0
        exponent = math.log(base) / (1 - self.b)
        if exponent > math.log(self.s_max):
            return self.s_max
        return min(max(math.exp(exponent), self.s0), self.s_max)


def fit_exponent(history, prior: float) -> tuple[float, str]:
    """b from daily [spend, sales] history, shrunk to the prior, and why."""
    points = [(float(s), float(q)) for s, q in (history or [])
              if isinstance(s, (int, float)) and isinstance(q, (int, float))
              and s > 0 and q > 0]
    n = len(points)
    if n < MIN_DAYS:
        return prior, f"assumed b={prior} ({n} usable days; {MIN_DAYS} needed to fit)"
    xs = [math.log(s) for s, _ in points]
    ys = [math.log(q) for _, q in points]
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    sd = math.sqrt(sxx / n)
    if sd < MIN_LOG_SPEND_SD:
        return prior, (f"assumed b={prior} (spend barely moved over {n} days, so the "
                       "history cannot show how sales respond to it)")
    fitted = sum((x - mx) * (y - my) for x, y in zip(xs, ys, strict=True)) / sxx
    fitted = min(max(fitted, 0.1), 1.0)
    w = n / (n + SHRINK_DAYS)
    b = round(w * fitted + (1 - w) * prior, 3)
    return b, (f"fitted b={fitted:.2f} on {n} days, weighted {w:.0%} against the "
               f"prior {prior} → b={b}")


def curve(pool: dict, monthly: float, account_aov: float | None) -> Curve:
    """One pool's monthly response curve, with its ceiling."""
    kind = pool["kind"]
    if kind not in PRIORS:
        raise PoolProblem(f"pool {pool.get('name')!r}: kind must be one of {', '.join(KINDS)}")
    s0 = float(pool["window_spend"]) * monthly
    q0 = float(pool["window_sales"]) * monthly
    if s0 <= 0 or q0 <= 0:
        raise PoolProblem(f"pool {pool['name']!r} needs window_spend and window_sales "
                          "above zero: a curve is anchored on what the pool does today")
    b, basis = fit_exponent(pool.get("history"), float(pool.get("prior_b") or PRIORS[kind]))
    k = q0 / s0 ** b
    q_max = None
    s_max = None
    if kind == "budget_capped":
        hours = float(pool["serving_hours"])
        s_max = s0 * min(24 / max(hours, 0.5), MAX_SCALE[kind])
    elif kind == "impression_share" or (kind == "new_targets" and pool.get("impression_share")):
        share = float(pool["impression_share"])
        q_max = q0 * min(IMPRESSION_SHARE_CAP / max(share, 0.01), MAX_SCALE["impression_share"])
    elif kind in ("new_targets", "acquisition"):
        q_max = q0 * MAX_SCALE[kind]
    else:  # share_of_search
        market = float(pool["market_purchases"])
        share = float(pool["purchase_share"])
        aov = float(pool.get("order_value") or account_aov or 0)
        if aov <= 0:
            raise PoolProblem(f"pool {pool['name']!r} needs order_value (or a baseline "
                              "with orders) to turn market purchases into sales")
        target = min(share + SHARE_GAIN, share * 2)
        q_max = min(q0 + max(0.0, (target - share) * market * monthly * aov),
                    q0 * MAX_SCALE[kind])
    if pool.get("ceiling_sales_usd") is not None:
        lowered = float(pool["ceiling_sales_usd"]) * monthly
        q_max = lowered if q_max is None else min(q_max, lowered)
        if s_max is not None:
            s_max = min(s_max, (lowered / k) ** (1 / b))
    if s_max is None:
        s_max = (max(q_max, q0) / k) ** (1 / b)
    traffic = pool.get("traffic") or "non_branded"
    inc = float(pool["incrementality"]) if pool.get("incrementality") is not None \
        else INCREMENTALITY.get(traffic, 0.5)
    return Curve(pool["name"], kind, traffic, s0, q0, b, k, max(s_max, s0), basis, inc)


def _state(curves: list[Curve], lam: float) -> tuple[float, float, float, list[tuple]]:
    extra = d_sales = d_incremental = 0.0
    lines = []
    for c in curves:
        s = c.spend_at_marginal(lam)
        ds = c.sales(s) - c.q0
        extra += s - c.s0
        d_sales += ds
        d_incremental += ds * c.incrementality
        lines.append((c, s - c.s0, ds))
    return extra, d_sales, d_incremental, lines


def _search(ok, hi: float = 50.0) -> float:
    lo = 0.0
    if ok(hi):
        return hi
    for _ in range(80):
        mid = (lo + hi) / 2
        if ok(mid):
            lo = mid
        else:
            hi = mid
    return lo


def allocate(pools: list[dict], baseline: dict, window_days: int,
             tiers: tuple = SCALE_TIERS, band: float | None = None) -> dict:
    """Each tier answered at today's ACoS and, separately, today's TACoS.

    `baseline` is the account for the window: spend, ad_sales, total_sales
    (optional), ad_orders (optional). `band` (from `backtest`) puts a low/high
    range on every tier's sales."""
    monthly = 30.0 / window_days
    spend = float(baseline["spend"]) * monthly
    ad_sales = float(baseline["ad_sales"]) * monthly
    total = float(baseline["total_sales"]) * monthly if baseline.get("total_sales") else None
    orders = baseline.get("ad_orders")
    aov = (float(baseline["ad_sales"]) / float(orders)) if orders else None
    curves = [curve(p, monthly, aov) for p in pools]
    acos_now = spend / ad_sales
    tacos_now = spend / total if total else None

    def answer(tier: float, rule: str) -> dict:
        def ok(lam):
            extra, d_sales, d_inc, _ = _state(curves, lam)
            if extra > tier + 0.5:
                return False
            if extra <= 0:
                return True
            if rule == "acos":
                return (spend + extra) / (ad_sales + d_sales) <= acos_now + 1e-9
            return (spend + extra) / (total + d_inc) <= tacos_now + 1e-9
        lam = _search(ok)
        extra, d_sales, d_inc, lines = _state(curves, lam)
        out = {
            "absorbable_usd": round(extra, 2),
            "expected_sales_usd": round(d_sales, 2),
            "expected_acos": round(100 * (spend + extra) / (ad_sales + d_sales), 2),
            "expected_tacos": (round(100 * (spend + extra) / (total + d_inc), 2)
                               if total else None),
            "incremental_acos": round(100 * extra / d_sales, 2) if d_sales > 0 else None,
            "allocation": [{"pool": c.name, "usd": round(x, 2),
                            "expected_sales_usd": round(ds, 2),
                            "expected_acos": round(100 * x / ds, 2) if ds > 0 else None}
                           for c, x, ds in lines if x > 0.5],
        }
        if band is not None:
            out["sales_low"] = round(d_sales * (1 - band), 2)
            out["sales_high"] = round(d_sales * (1 + band), 2)
        return out

    answered = []
    for usd in tiers:
        at_acos = answer(usd, "acos")
        at_tacos = answer(usd, "tacos") if tacos_now is not None else None
        answered.append({"monthly_usd": usd, "at_acos": at_acos, "at_tacos": at_tacos,
                         "note": _note(usd, at_acos, curves)})
    return {
        "monthly_from_window": round(monthly, 4),
        "today": {"spend": round(spend, 2), "ad_sales": round(ad_sales, 2),
                  "acos": round(100 * acos_now, 2),
                  "tacos": round(100 * tacos_now, 2) if tacos_now else None},
        "tiers": answered,
        "assumptions": [{"pool": c.name, "kind": c.kind, "traffic": c.traffic,
                         "b": c.b, "basis": c.basis, "incrementality": c.incrementality,
                         "spend_now": round(c.s0, 2), "ceiling_spend": round(c.s_max, 2)}
                        for c in curves],
    }


def _note(usd: float, at_acos: dict, curves: list[Curve]) -> str | None:
    fits = at_acos["absorbable_usd"]
    if fits + 1 >= usd:
        return None
    room = sum(c.s_max - c.s0 for c in curves)
    if fits + 1 >= room:
        return (f"The evidence shows room for about ${room:,.0f} a month in total; the rest "
                "of this tier has nowhere proven to go.")
    return (f"About ${fits:,.0f} fits at today's ACoS. Past that, the next dollars cost "
            "more than today's ACoS returns.")


# The forecast's own test: fit each campaign on the first two thirds of its
# days, predict the last third from the spend it actually had, and compare with
# "the same ROAS as before". The 80th-percentile miss among campaigns whose
# spend moved ≥ 15% becomes the range on every tier (≥ 5 such campaigns), else
# the stated default.
BACKTEST_MIN_DAYS = 42
BACKTEST_MOVED = 0.15
BACKTEST_MIN_TESTED = 5
DEFAULT_BAND = 0.35
BACKTEST_PRIOR_B = 0.6


def _weighted(errors: list[tuple[float, float]]) -> float | None:
    total = sum(w for _, w in errors)
    return sum(abs(e) * w for e, w in errors) / total if total else None


def _p80(values: list[float]) -> float | None:
    if not values:
        return None
    ordered = sorted(abs(v) for v in values)
    return ordered[min(len(ordered) - 1, int(0.8 * len(ordered)))]


def backtest(campaign_daily: list[dict] | None) -> dict:
    """`campaign_daily`: rows with campaign_id, date, spend, ad_sales."""
    per: dict[str, list[dict]] = {}
    for r in campaign_daily or []:
        per.setdefault(r["campaign_id"], []).append(r)
    model_err, naive_err, moved_model, moved_naive, tested = [], [], [], [], 0
    for rows in per.values():
        rows = sorted((r for r in rows if r["spend"] > 0), key=lambda r: r["date"])
        if len(rows) < BACKTEST_MIN_DAYS:
            continue
        cut = (2 * len(rows)) // 3
        train, test = rows[:cut], rows[cut:]
        q_train = sum(r["ad_sales"] for r in train)
        s_train = sum(r["spend"] for r in train)
        q_test = sum(r["ad_sales"] for r in test)
        if q_train <= 0 or q_test <= 0:
            continue
        b, _ = fit_exponent([[r["spend"], r["ad_sales"]] for r in train], BACKTEST_PRIOR_B)
        k = q_train / sum(r["spend"] ** b for r in train)
        predicted = sum(k * r["spend"] ** b for r in test)
        naive = sum(r["spend"] for r in test) * q_train / s_train
        weight = sum(r["spend"] for r in test)
        e_model, e_naive = predicted / q_test - 1, naive / q_test - 1
        model_err.append((e_model, weight))
        naive_err.append((e_naive, weight))
        tested += 1
        if abs((weight / len(test)) / (s_train / len(train)) - 1) >= BACKTEST_MOVED:
            moved_model.append((e_model, weight))
            moved_naive.append((e_naive, weight))
    measured = len(moved_model) >= BACKTEST_MIN_TESTED
    band = _p80([e for e, _ in moved_model]) if measured else None
    bias_total = sum(w for _, w in moved_model)
    return {
        "campaigns_tested": tested,
        "campaigns_with_spend_moves": len(moved_model),
        "model_error": _weighted(moved_model) if moved_model else _weighted(model_err),
        "naive_error": _weighted(moved_naive) if moved_naive else _weighted(naive_err),
        "model_bias": (sum(e * w for e, w in moved_model) / bias_total) if bias_total else None,
        "band": round(band, 4) if band is not None else DEFAULT_BAND,
        "band_measured": measured,
        "method": (f"fit on the first two thirds of each campaign's days ({BACKTEST_MIN_DAYS}+ "
                   "days with spend), predict the last third from its actual spend; errors "
                   f"weighted by spend, among campaigns whose daily spend moved "
                   f"{BACKTEST_MOVED:.0%} or more"),
    }


forecast = SimpleNamespace(
    PRIORS=PRIORS, INCREMENTALITY=INCREMENTALITY, fit_exponent=fit_exponent, curve=curve,
    allocate=allocate, backtest=backtest, SCALE_TIERS=SCALE_TIERS)
