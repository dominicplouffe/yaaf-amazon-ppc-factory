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


def test_lifetime_value_can_carry_acquisition_past_first_order_break_even():
    from amazon_ppc import ppckit as kit

    first = kit.first_order_break_even(30, 4.5, 5.2, product_cost=6.0)
    assert first["break_even_acos"] == pytest.approx((30 - 4.5 - 5.2 - 6.0) / 30, abs=1e-3)
    unknown = kit.first_order_break_even(30, 4.5, 5.2)
    assert [r["cost_share"] for r in unknown["by_cost_share"]] == list(kit.COST_SHARES)
    subscriber = kit.lifetime_value(first["contribution"], 12.0, monthly_churn=0.05)
    ceiling = kit.ltv_acos_ceiling(subscriber["lifetime_contribution"], 30)
    assert ceiling > 1.0  # a subscription vitamin can afford more than 100% ACoS
    one_off = kit.lifetime_value(first["contribution"], 12.0)
    assert kit.ltv_acos_ceiling(one_off["lifetime_contribution"], 30) == \
        pytest.approx(first["break_even_acos"], abs=1e-3)
    assert kit.payback_months(40, 14.3, 12.0) == pytest.approx((40 - 14.3) / 12)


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
