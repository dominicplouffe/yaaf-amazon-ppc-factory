"""The platform's own first pass: the adapter reads Amazon's numbers and nothing
else, the checks find what was planted in a synthetic account (and nothing in a
healthy one), and the backtest beats the naive guess. Leads, never findings."""

import json

# ── the platform's own first pass (leads, not findings) ─────────────────────────────────────────────────

from datetime import date, timedelta  # noqa: E402

from fake_qore import BAIT, Account  # noqa: E402

TODAY = date.today()


def _pulled(healthy=False):
    from yaaf_amazon_ppc import data as D
    from yaaf_amazon_ppc.adapters import qore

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
    from yaaf_amazon_ppc import checks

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
    from yaaf_amazon_ppc import fields

    for fs in found.values():
        for f in fs:
            assert fields.refusals(f["fields"], f["platform_id"]) == []


def test_a_healthy_account_comes_back_with_nothing_to_fix():
    """If an account is well run, the audit says so: no padding."""
    from yaaf_amazon_ppc import checks

    assert checks.run(_pulled(healthy=True))["findings"] == {}


def test_the_backtest_beats_the_naive_guess_on_a_known_curve():
    from yaaf_amazon_ppc import backtest

    tested = backtest.run(_pulled()["campaign_daily"])
    assert tested["band_measured"] and tested["campaigns_with_spend_moves"] >= 5
    assert tested["model_error"] < tested["naive_error"]
    assert tested["model_error"] < 0.08
