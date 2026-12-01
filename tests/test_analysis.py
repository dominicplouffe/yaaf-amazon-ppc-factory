"""The platform's own first pass: the adapter reads Amazon's numbers and nothing
else, the checks find what was planted in a synthetic account (and nothing in a
healthy one), and the backtest beats the naive guess. Leads, never findings."""

import json

# ── the platform's own first pass (leads, not findings) ─────────────────────────────────────────────────

from datetime import date, timedelta  # noqa: E402

from fake_qore import BAIT, Account  # noqa: E402

TODAY = date.today()


def _pulled(healthy=False):
    from amazon_ppc import data as D
    from amazon_ppc.adapters import qore

    start, end = D.default_window(TODAY)
    history = (date.fromisoformat(start) - timedelta(days=60)).isoformat()
    return D.validate(qore.pull(Account(healthy=healthy), start=start, end=end,
                                history_start=history))


def test_the_adapter_reads_amazons_numbers_and_nothing_else():
    bundle = _pulled()
    assert bundle["missing"] == []
    text = json.dumps(bundle)
    for field in BAIT:
        assert f'"{field}"' not in text, field


def test_the_checks_find_what_was_planted():
    from amazon_ppc import checks

    found = checks.run(_pulled())["findings"]
    assert set(found) >= {"search_term_waste", "harvesting", "structure", "placements",
                          "retail_readiness", "budgets"}
    waste = found["search_term_waste"][0]
    assert {r["query"] for r in waste["rows"]} == {f"free widget {j}" for j in range(6)}
    assert {r["query"] for r in found["harvesting"][0]["rows"]} == \
        {f"blue widget pro {j}" for j in range(4)}
    assert found["structure"][0]["rows"][0]["query"] == "widget set"
    assert found["placements"][0]["rows"][0]["placement"] == "Detail Page on-Amazon"
    assert found["retail_readiness"][0]["rows"][0]["asin"] == "B0AAAAAAA2"
    from amazon_ppc import fields

    for fs in found.values():
        for f in fs:
            assert fields.refusals(f["fields"], f["platform_id"]) == []


def test_a_healthy_account_comes_back_with_nothing_to_fix():
    """If an account is well run, the audit says so: no padding."""
    from amazon_ppc import checks

    assert checks.run(_pulled(healthy=True))["findings"] == {}


def test_the_backtest_beats_the_naive_guess_on_a_known_curve():
    from amazon_ppc import backtest

    tested = backtest.run(_pulled()["campaign_daily"])
    assert tested["band_measured"] and tested["campaigns_with_spend_moves"] >= 5
    assert tested["model_error"] < tested["naive_error"]
    assert tested["model_error"] < 0.08


def test_the_first_pass_reads_doors_placements_and_share_and_sizes_the_upside():
    from amazon_ppc import checks

    bundle = _pulled()
    reads = checks.readings(bundle)
    assert reads["heroes"]["doors"] == 1 and reads["heroes"]["rows"][0]["asin"] == "B0AAAAAAA1"
    assert reads["top_of_search"]["read"] in ("pays", "even")
    assert reads["top_of_search"]["before"] is not None
    assert reads["market_share"]["rows"][0]["pattern"] == "rarely_seen"
    up = checks.upside(checks.run(bundle)["findings"], None, reads)
    # Only what has been bad through both periods is counted as waste.
    assert up["waste_from"] == ["P-search_term_waste-1"] and up["waste_monthly_usd"] > 0
    assert up["share_headroom_purchases"] > 0
    # A table that was not pulled is read as nothing, never as zero.
    for table in ("search_market", "placements"):
        bundle[table] = None
    for p in bundle["products"]:
        p["ad_sales_same_sku"] = None
    assert checks.readings(bundle) == {"heroes": None, "top_of_search": None,
                                       "market_share": None}


def test_a_term_that_only_started_this_window_is_not_called_waste():
    from amazon_ppc import checks

    bundle = _pulled()
    bundle["search_terms_prior"] = [r for r in bundle["search_terms_prior"]
                                    if not r["query"].startswith("free widget")]
    assert "search_term_waste" not in checks.run(bundle)["findings"]
    bundle["search_terms_prior"] = None       # the earlier period is not on file
    (f,) = checks.run(bundle)["findings"]["search_term_waste"]
    assert f["confidence"] == "medium" and "is not known" in f["evidence"]
