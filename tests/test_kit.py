"""The audit's arithmetic: the kit every seat imports, and the forecast built on it.

Ported from the first, built-in version of the Amazon PPC Factory, unchanged:
these are the numbers a reviewer re-derives, so they must not drift.
"""

import pytest

# ── the kit's arithmetic ────────────────────────────────────────────────────────


def test_zero_orders_is_evidence_only_after_enough_clicks():
    from amazon_ppc import ppckit as kit

    assert kit.zero_order_probability(10, 0.10) == pytest.approx(0.3487, abs=1e-3)
    assert kit.zero_order_probability(30, 0.10) == pytest.approx(0.0424, abs=1e-3)
    assert kit.clicks_needed(0.10, 0.95) == 29
    assert kit.one_in(0.05) == "about 1 in 20"


def test_a_real_drop_is_told_from_a_quiet_month():
    from amazon_ppc import ppckit as kit

    real = kit.rate_change(30, 200, 2, 180)       # 15% → 1.1%
    assert real["significant"] and real["p_value"] < 0.001
    noise = kit.rate_change(3, 20, 1, 15)          # 15% → 6.7% on tiny counts
    assert not noise["significant"]


def test_small_samples_are_shrunk_and_given_an_interval():
    from amazon_ppc import ppckit as kit

    assert kit.shrunk_rate(3, 12, prior_rate=0.10, prior_strength=20) == pytest.approx(5 / 32)
    lo, hi = kit.beta_interval(3, 12)
    assert lo < 0.25 < hi and hi - lo > 0.3
    assert kit.beta_cdf(0.5, 2, 2) == pytest.approx(0.5, abs=1e-9)
    assert kit.prob_rate_below(0, 60, 0.05, 0.10, 20) > 0.9  # Beta(2, 78) below 5%


def test_repeat_sales_let_acquisition_run_past_the_first_order_acos():
    """In sales and ACoS only: the kit knows no fee, cost or margin."""
    from amazon_ppc import ppckit as kit

    subscriber = kit.lifetime_sales(30, 27, monthly_churn=0.05)
    assert subscriber["lifetime_sales"] > 3 * 30
    # 90% on the first order is under 30% over what a subscriber buys in a year
    assert kit.lifetime_acos(0.90, 30, subscriber["lifetime_sales"]) < 0.30
    assert kit.first_order_acos_for(0.30, 30, subscriber["lifetime_sales"]) > 0.90
    one_off = kit.lifetime_sales(30, 27)
    assert one_off["lifetime_sales"] == 30
    assert kit.lifetime_acos(0.31, 30, one_off["lifetime_sales"]) == pytest.approx(0.31)
    assert not hasattr(kit, "first_order_break_even") and not hasattr(kit, "payback_months")


def test_bid_and_budget_math():
    from amazon_ppc import ppckit as kit

    assert kit.target_bid(34, 0.15, 0.28) == 1.43
    assert kit.budget_for_full_day(150, 14.2) == pytest.approx(253.52)
    assert kit.budget_for_full_day(150, 2) == 450  # capped at 3×
    assert kit.placement_multiplier(1.10, 1.60) == 45
    assert kit.placement_multiplier(1.0, 50.0) == 900


# ── the scale forecast ──────────────────────────────────────────────────────────


def _pool(**over):
    return {"name": "p", "kind": "impression_share", "traffic": "non_branded",
            "window_spend": 3_000, "window_sales": 15_000, "impression_share": 0.25,
            "evidence": "x", "fields": ["cost"], **over}


BASE = {"spend": 30_000, "ad_sales": 100_000, "total_sales": 300_000, "ad_orders": 3_000}


def test_the_forecast_never_runs_hotter_than_todays_acos():
    from amazon_ppc import forecast

    out = forecast.allocate([_pool(), _pool(name="q", kind="budget_capped",
                                            serving_hours=12, impression_share=None)],
                            BASE, 30)
    previous = 0.0
    for tier in out["tiers"]:
        a = tier["at_acos"]
        assert a["absorbable_usd"] <= tier["monthly_usd"] + 0.5
        assert a["expected_acos"] <= out["today"]["acos"] + 1e-6
        assert sum(x["usd"] for x in a["allocation"]) == pytest.approx(
            a["absorbable_usd"], abs=2)
        assert a["absorbable_usd"] + 1 >= previous  # a bigger budget never fits less
        previous = a["absorbable_usd"]
        if tier["at_tacos"]:
            assert tier["at_tacos"]["expected_tacos"] <= out["today"]["tacos"] + 1e-6


def test_the_forecast_never_fills_past_the_evidence():
    from amazon_ppc import forecast

    out = forecast.allocate([_pool(window_spend=500, window_sales=5_000)], BASE, 30)
    top = out["tiers"][-1]
    assert top["at_acos"]["absorbable_usd"] < 100_000
    assert top["note"] and "nowhere proven to go" in top["note"]
    # A lower ceiling from stock cover is honoured; it can only shrink the room.
    capped = forecast.allocate([_pool(window_spend=500, window_sales=5_000,
                                      ceiling_sales_usd=6_000)], BASE, 30)
    assert capped["tiers"][-1]["at_acos"]["absorbable_usd"] < \
        top["at_acos"]["absorbable_usd"]


def test_the_curve_is_fitted_from_history_and_shrunk_when_thin():
    import random

    from amazon_ppc import forecast

    rng = random.Random(7)
    true_b = 0.45
    history = []
    for _ in range(90):
        spend = 50 * rng.uniform(0.5, 2.5)
        history.append([spend, 40 * spend ** true_b * rng.uniform(0.95, 1.05)])
    b, basis = forecast.fit_exponent(history, prior=0.6)
    w = 90 / (90 + forecast.SHRINK_DAYS)
    assert b == pytest.approx(w * true_b + (1 - w) * 0.6, abs=0.03)
    assert "fitted" in basis

    thin, why = forecast.fit_exponent(history[:10], prior=0.6)
    assert thin == 0.6 and "assumed" in why
    flat, why = forecast.fit_exponent([[100, 400 + i] for i in range(40)], prior=0.6)
    assert flat == 0.6 and "barely moved" in why


def test_branded_traffic_counts_little_toward_tacos():
    from amazon_ppc import forecast

    # A cheap pool on an account with room under its TACOS, so both can fit some.
    base = {**BASE, "total_sales": 150_000}
    branded = forecast.allocate([_pool(traffic="branded", window_sales=80_000)], base, 30)
    generic = forecast.allocate([_pool(window_sales=80_000)], base, 30)
    assert generic["tiers"][0]["at_tacos"]["absorbable_usd"] > 0
    assert branded["tiers"][0]["at_tacos"]["absorbable_usd"] < \
        generic["tiers"][0]["at_tacos"]["absorbable_usd"]


# ── what is advertised against what is bought ───────────────────────────────────


def test_a_product_whose_ads_sell_its_siblings_is_a_door_not_a_weak_ad():
    from amazon_ppc import ppckit as kit

    rows = [{"asin": "A", "parent": "P", "title": "Widget 1 pack red", "spend": 100,
             "clicks": 200, "impressions": 5000, "ad_sales": 1000, "same_sku_sales": 300,
             "ad_orders": 30},
            {"asin": "B", "parent": "P", "title": "Widget 6 pack red", "spend": 300,
             "clicks": 150, "impressions": 9000, "ad_sales": 900, "same_sku_sales": 850,
             "ad_orders": 25},
            {"asin": "C", "parent": "P", "title": "Widget 2 pack", "spend": 5, "clicks": 3,
             "impressions": 90, "ad_sales": 40, "same_sku_sales": 0, "ad_orders": 1}]
    read = kit.products.halo(rows)
    by = {r["asin"]: r for r in read["rows"]}
    assert by["A"]["role"] == "door" and by["A"]["other_sku_share"] == 0.7
    assert by["A"]["acos"] == pytest.approx(0.10) and by["A"]["acos_same_sku"] == pytest.approx(1 / 3)
    assert by["B"]["role"] == "self"
    assert by["C"]["role"] == "thin"            # one order sold a sibling: not a result
    assert read["doors"] == 1 and read["other_sku_share"] == pytest.approx(0.4072, abs=1e-3)
    # The variant clicked more than its siblings, on under half the spend.
    (cand,) = kit.products.door_candidates(rows)
    assert cand["asin"] == "A" and cand["ctr_lift"] > 2 and cand["spend_share"] < 0.5
    # A pattern needs three doors; fewer is an anecdote.
    assert kit.products.shared_words(["a 1 pack"], ["b 6 pack"]) == []
    words = kit.products.shared_words(["Rug 2x8 runner blue", "Rug 2x8 runner red",
                                       "Mat 2x8 runner"], ["Rug 8x10 blue", "Rug 5x8 red"])
    assert [w["word"] for w in words][:2] == ["2x8", "runner"]


def test_waste_is_long_and_loud_or_it_is_not_waste():
    from amazon_ppc import ppckit as kit

    dead = {"clicks": 40, "orders": 0, "spend": 50}
    assert kit.spend.sustained(dead, {"clicks": 30, "orders": 0, "spend": 40},
                               cvr=0.10, days=30)["verdict"] == "waste"
    assert kit.spend.sustained(dead, None, cvr=0.10, days=30)["verdict"] == "too_new"
    assert kit.spend.sustained(dead, {"clicks": 30, "orders": 0}, cvr=0.10,
                               days=14)["verdict"] == "too_new"
    assert kit.spend.sustained({"clicks": 8, "orders": 0}, {"clicks": 6, "orders": 0},
                               cvr=0.10, days=30)["verdict"] == "too_thin"
    # It sold in the period before: find out why it stopped before cutting it.
    assert kit.spend.sustained(dead, {"clicks": 30, "orders": 4, "spend": 40, "sales": 200},
                               cvr=0.10, days=30)["verdict"] == "fine"
    over = kit.spend.sustained({"clicks": 300, "orders": 9, "spend": 400, "sales": 600},
                               {"clicks": 280, "orders": 8, "spend": 380, "sales": 560},
                               cvr=0.03, days=30, limit_acos=0.33)
    assert over["verdict"] == "over" and over["monthly_usd"] == pytest.approx(202.0)
    once = kit.spend.sustained({"clicks": 300, "orders": 9, "spend": 400, "sales": 600},
                               {"clicks": 280, "orders": 8, "spend": 150, "sales": 560},
                               cvr=0.03, days=30, limit_acos=0.33)
    assert once["verdict"] == "fine"


def test_top_of_search_is_read_only_when_there_is_enough_to_read():
    from amazon_ppc import ppckit as kit

    def rows(top_clicks, top_acos, rest_acos=0.30):
        return [{"placement": "Top of Search on-Amazon", "impressions": top_clicks * 50,
                 "clicks": top_clicks, "spend": top_clicks, "ad_sales": top_clicks / top_acos,
                 "ad_orders": top_clicks * 0.1},
                {"placement": "Detail Page on-Amazon", "impressions": 90_000, "clicks": 3000,
                 "spend": 3000, "ad_sales": 3000 / rest_acos, "ad_orders": 240}]
    assert kit.placement.top_of_search(rows(1000, 0.25))["read"] == "pays"
    assert kit.placement.top_of_search(rows(1000, 0.45))["read"] == "does_not_pay"
    assert kit.placement.top_of_search(rows(1000, 0.32))["read"] == "even"
    assert kit.placement.top_of_search(rows(40, 0.20))["read"] == "not_used"
    few = rows(150, 0.20)
    few[0]["spend"] = 600                   # real money, on too few clicks to judge
    assert kit.placement.top_of_search(few)["read"] == "unclear"
    both = kit.placement.top_of_search(rows(1000, 0.25), rows(2000, 0.25))
    assert both["before"]["top"]["spend_share"] > both["top"]["spend_share"]


def test_market_share_and_where_it_is_not_won():
    from amazon_ppc import ppckit as kit

    def q(name, bi, bc, bp, mp=1000):
        return {"query": name, "market_impressions": 100_000, "brand_impressions": bi,
                "market_clicks": 5000, "brand_clicks": bc, "market_purchases": mp,
                "brand_purchases": bp}
    read = kit.share.gaps([q("wins when seen", 5000, 400, 90), q("absent", 300, 10, 1),
                           q("not clicked", 30_000, 500, 100),
                           q("not bought", 20_000, 1000, 60),
                           q("noise", 50_000, 2500, 20, mp=30)])
    by = {r["query"]: r for r in read["rows"]}
    assert "noise" not in by and read["queries"] == 4
    assert by["wins when seen"]["pattern"] == "rarely_seen"
    assert by["wins when seen"]["headroom_purchases"] == pytest.approx(180.0)
    assert by["absent"]["pattern"] == "absent"
    assert by["not clicked"]["pattern"] == "not_clicked"
    assert by["not bought"]["pattern"] == "not_bought"
    assert read["rows"][0]["query"] == "wins when seen"   # the growth leads
    assert read["purchase_share"] == pytest.approx(251 / 4000, abs=1e-4)


def test_a_new_buyer_is_priced_on_his_year_not_his_first_order():
    """The check before anything that wins new buyers is cut: a 90% ACoS on
    the first order is far less over the orders he places after it."""
    from amazon_ppc import ppckit as kit

    v = kit.economics.new_buyer_value(900, 1000, 30, 20, 600, repeat_rate=0.41)
    assert v["share"] == pytest.approx(66.7) and v["cost_per_buyer"] == 45.0
    assert v["first_acos"] == 90.0 and v["year_acos"] < v["first_acos"]
    assert v["year_acos"] == pytest.approx(63.5, abs=0.1)
    # Without repeat data the year is the first order: nothing is assumed.
    flat = kit.economics.new_buyer_value(900, 1000, 30, 20, 600)
    assert flat["year_acos"] == flat["first_acos"] and "first order only" in flat["model"]
    # No new buyers: no cost per buyer, and no division by zero.
    none = kit.economics.new_buyer_value(900, 1000, 30, 0, 0, repeat_rate=0.41)
    assert none["share"] == 0 and none["cost_per_buyer"] is None
