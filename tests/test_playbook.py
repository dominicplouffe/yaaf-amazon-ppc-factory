"""The playbook: the table holds together, the skill teaches all of it, and the
platform's first reading finds what was planted and claims no more than the
pull can show."""

import re
from datetime import date, timedelta
from pathlib import Path

from fake_qore import Account

from amazon_ppc import contract as C
from amazon_ppc import data as D
from amazon_ppc import fields
from amazon_ppc import playbook as P

ROOT = Path(__file__).resolve().parents[1]
SKILL = (ROOT / "skills" / "ppc-playbook.md").read_text()


# ── the table ───────────────────────────────────────────────────────────────────


def test_the_table_holds_together():
    assert len(P.STRATEGIES) == 14 and len(P.TACTICS) == 28
    assert len(P.BY_TACTIC) == 28 and len(P.BY_STRATEGY) == 14
    served = set()
    for t in P.TACTICS:
        assert t.strategies and set(t.strategies) <= set(P.BY_STRATEGY), t.key
        assert set(t.needs) | set(t.helps) <= set(C.BY_CAPABILITY), t.key
        assert not set(t.needs) & set(t.helps), t.key
        served |= set(t.strategies)
        # A tactic is either readable from the account, with all it takes to
        # read it, or it says why not.
        assert bool(t.unseen) != bool(t.needs and t.look and t.footprint and t.proof), t.key
    assert served == set(P.BY_STRATEGY), "a strategy no tactic serves can never be named"


def test_the_skill_and_the_brief_name_every_tactic_and_strategy():
    for t in P.TACTICS:
        assert f"`{t.key}`" in SKILL and t.title in SKILL, t.key
        assert t.key in C.CONTRACT, t.key
    for s in P.STRATEGIES:
        assert f"`{s.key}`" in SKILL and s.title in SKILL, s.key
    for verdict in P.VERDICTS:
        assert f"`{verdict}`" in SKILL and verdict in C.CONTRACT, verdict


#: Proper nouns the playbook may use: Amazon's own vocabulary and nothing else.
VOCABULARY = {"ACoS", "TACoS", "Amazon", "Buy", "Box", "Sponsored", "Display", "DSP",
              "Subscribe", "Save"}


def test_the_playbook_names_no_brand_product_or_person():
    """Its text is general knowledge of how accounts are run. Any capitalised
    word that does not open a title or sentence must be Amazon's vocabulary."""
    for item in (*P.STRATEGIES, *P.TACTICS):
        for name, text in vars(item).items():
            if not isinstance(text, str) or name == "key":
                continue
            for sentence in re.split(r"(?<=[.;:])\s+", text):
                for word in re.findall(r"[A-Za-z][A-Za-z']+", sentence)[1:]:
                    assert word[0].islower() or word in VOCABULARY, (item.key, name, word)


def test_a_verdict_cannot_be_reached_without_its_data():
    everything = set(C.BY_CAPABILITY)
    assert [t.key for t in P.TACTICS if not P.reachable(t, everything)] == \
        ["t.review_cadence", "t.new_channel"]
    assert not P.reachable(P.BY_TACTIC["t.daypart"], everything - {"hourly"})
    assert P.strategies_in_use({"t.harvest": "missed", "t.daypart": "not_applicable"}) == set()
    assert P.strategies_in_use({"t.harvest": "unproven"}) == {"s.scale", "s.efficiency"}


def test_the_change_history_and_budget_usage_are_read_off_a_sources_tools():
    assert "change_history" in C.tool_capabilities("get_change_history")
    assert "change_history" in C.tool_capabilities("x", "Lists the change history of a campaign")
    assert "budget_usage" in C.tool_capabilities("get_budget_usage")
    # A history of something else is not the account's change history.
    assert "change_history" not in C.tool_capabilities("get_skill_run_history")
    assert {"change_history", "budget_usage"} <= C.tool_capabilities("query_dataset")


# ── the platform's first reading ────────────────────────────────────────────────

TODAY = date.today()


def _pulled(healthy=False):
    from amazon_ppc.adapters import qore

    start, end = D.default_window(TODAY)
    history = (date.fromisoformat(start) - timedelta(days=60)).isoformat()
    return D.validate(qore.pull(Account(healthy=healthy), start=start, end=end,
                                history_start=history))


def _leads(bundle):
    return {lead["tactic"]: lead for lead in P.read(bundle)["leads"]}


def test_the_reading_finds_what_was_planted():
    leads = _leads(_pulled())
    waste = leads["t.cut_bleeders"]
    # Negatives are not in the pull, so whether anyone cuts is unknown: the
    # situation is reported and no verdict is suggested.
    assert (waste["situation"], waste["in_use"], waste["suggests"]) == \
        ("present", "unknown", None)
    assert {r["query"] for r in waste["rows"]} == {f"free widget {j}" for j in range(6)}
    harvest = leads["t.harvest"]
    assert (harvest["situation"], harvest["in_use"], harvest["suggests"]) == \
        ("present", "yes", "unproven")
    assert {r["query"] for r in harvest["rows"]} == {f"blue widget pro {j}" for j in range(4)}
    assert leads["t.buybox_guard"]["situation"] == "present"
    assert leads["t.buybox_guard"]["rows"][0]["asin"] == "B0AAAAAAA2"
    assert leads["t.placement"]["in_use"] == "yes"


def test_a_healthy_account_is_not_told_it_missed_anything():
    for lead in _leads(_pulled(healthy=True)).values():
        assert lead["suggests"] not in ("missed", "misapplied", "not_working"), lead


def test_the_reading_never_calls_a_tactic_working_and_cites_only_amazons_fields():
    """One pull has no before and after, so it can prove no tactic works; and
    a lead is evidence only if it rests on Amazon's records."""
    for healthy in (False, True):
        result = P.read(_pulled(healthy))
        for lead in result["leads"]:
            assert lead["suggests"] in (None, "unproven", "missed", "misapplied",
                                        "not_applicable"), lead
            assert lead["situation"] in ("present", "absent", "unknown")
            assert lead["in_use"] in ("yes", "no", "unknown")
            assert lead["evidence"] and lead["confirm"]
            assert fields.refusals(lead["fields"], lead["tactic"]) == []
        # Every tactic is either read or said not to be: none is skipped.
        seen = [x["tactic"] for x in result["leads"]] + [x["tactic"] for x in result["not_read"]]
        assert sorted(seen) == sorted(P.BY_TACTIC)
    assert P.read(_pulled()) == P.read(_pulled())


def _bundle(**tables):
    days = [(date(2026, 9, 1) + timedelta(days=i)).isoformat() for i in range(60)]
    base = {"window": {"start": days[0], "end": days[-1]}, "source": "test", "missing": [],
            "account_daily": [{"date": d, "spend": 100, "ad_sales": 500, "ad_orders": 20,
                               "total_sales": 1500} for d in days],
            "campaign_daily": [{"date": d, "campaign_id": "1", "spend": 100, "ad_sales": 500,
                                "ad_orders": 20, "clicks": 100, "impressions": 9000,
                                "serving_hours": 24} for d in days],
            "campaigns": [{"campaign_id": "1", "name": "One", "ad_type": "sponsoredProducts",
                           "state": "enabled"}]}
    base.update(tables)
    return D.validate(base)


def test_spend_that_keeps_rising_while_total_sales_stand_still_is_a_missed_guard():
    days = [(date(2026, 9, 1) + timedelta(days=i)).isoformat() for i in range(60)]

    def daily(spend_after):
        return [{"date": d, "spend": 100 if i < 30 else spend_after,
                 "ad_sales": 500 if i < 30 else 650, "ad_orders": 20, "total_sales": 1500}
                for i, d in enumerate(days)]

    rising = _leads(_bundle(account_daily=daily(140)))["t.tacos_guard"]
    assert (rising["situation"], rising["in_use"], rising["suggests"]) == \
        ("present", "no", "missed")
    held = _leads(_bundle(account_daily=daily(102)))["t.tacos_guard"]
    assert (held["in_use"], held["suggests"]) == ("yes", "unproven")
    assert _leads(_bundle())["t.tacos_guard"]["situation"] == "absent"


def test_heroes_starved_of_spend_and_stock_running_out_are_seen():
    products = [{"asin": f"B0AAAAAAA{i}", "total_sales": 50_000 if i == 0 else 2_000,
                 "total_units": 600, "spend": 300 if i == 0 else 700, "stock": 5000}
                for i in range(6)]
    products[3].update(stock=40, total_units=600)  # 4 days of cover
    leads = _leads(_bundle(products=products))
    hero = leads["t.hero_focus"]
    assert (hero["situation"], hero["in_use"], hero["suggests"]) == ("present", "no", "missed")
    assert hero["rows"][0]["asin"] == "B0AAAAAAA0"
    stock = leads["t.stock_guard"]
    assert stock["situation"] == "present" and stock["rows"][0]["days_of_cover"] == 4.0
    # Stock is today's and spend is the window's: the pull cannot say it was missed.
    assert stock["in_use"] == "unknown" and stock["suggests"] is None


def _target(key, group, text, match, **over):
    return {"target_key": key, "campaign_id": "1", "ad_group_id": group, "text": text,
            "match_type": match, "state": "enabled", "impressions": 9000, "clicks": 200,
            "spend": 200, "ad_sales": 1000, "ad_orders": 40, **over}


def test_mixed_ad_groups_and_competitor_targets_are_seen():
    targets = [_target(f"k{g}{m}", f"g{g}", f"widget {g}", m)
               for g in range(3) for m in ("exact", "broad")]
    targets.append(_target("t1", "g9", 'asin="B0ZZZZZZZ9"', "target", spend=150, ad_sales=300))
    targets.append(_target("t2", "g9", 'asin="B0AAAAAAA1"', "target"))
    leads = _leads(_bundle(targets=targets, products=[{"asin": "B0AAAAAAA1"}]))
    assert leads["t.restructure"]["suggests"] == "missed"
    assert len(leads["t.restructure"]["rows"]) == 3
    conquest = leads["t.conquest_products"]
    # Not among the pulled products is not proof it is a competitor's.
    assert conquest["in_use"] == "unknown" and conquest["suggests"] is None
    assert [r["target"] for r in conquest["rows"]] == ['asin="B0ZZZZZZZ9"']  # not its own
    assert "check the listed products against the catalog" in conquest["confirm"]


def test_a_premium_on_the_weaker_placement_is_out_of_place():
    def rows(top_sales):
        return [{"campaign_id": "1", "placement": name, "impressions": 9000, "clicks": 300,
                 "spend": 300, "ad_sales": sales, "ad_orders": 30}
                for name, sales in (("Top of Search on-Amazon", top_sales),
                                    ("Detail Page on-Amazon", 1500))]

    def campaign(pct):
        return [{"campaign_id": "1", "name": "One", "ad_type": "sponsoredProducts",
                 "state": "enabled", "placement_top_pct": pct}]

    read = lambda sales, pct: _leads(_bundle(placements=rows(sales),
                                             campaigns=campaign(pct)))["t.placement"]
    assert read(3000, 0)["suggests"] == "missed"
    assert read(3000, 50)["suggests"] == "unproven"
    assert read(600, 50)["suggests"] == "misapplied"
    assert read(600, 0)["suggests"] == "not_applicable"


def test_a_winner_out_of_budget_beside_a_loser_that_is_not_is_a_shift_missed():
    days = [(date(2026, 9, 1) + timedelta(days=i)).isoformat() for i in range(60)]
    daily = [{"date": d, "campaign_id": cid, "spend": 100, "ad_sales": sales, "ad_orders": 20,
              "clicks": 100, "impressions": 9000, "serving_hours": hours}
             for d in days for cid, sales, hours in (("1", 1000, 12), ("2", 150, 24),
                                                     ("3", 450, 24))]
    campaigns = [{"campaign_id": c, "name": f"C{c}", "ad_type": "sponsoredProducts",
                  "state": "enabled"} for c in "123"]
    lead = _leads(_bundle(campaign_daily=daily, campaigns=campaigns))["t.budget_shift"]
    assert (lead["situation"], lead["suggests"]) == ("present", "missed")
    assert {r["campaign"] for r in lead["rows"]} == {"C1", "C2"}


def test_display_spend_shows_and_a_thin_pull_is_read_without_raising():
    days = [(date(2026, 9, 1) + timedelta(days=i)).isoformat() for i in range(60)]
    daily = [{"date": d, "campaign_id": c, "spend": 100, "ad_sales": 400, "ad_orders": 10,
              "clicks": 90, "impressions": 9000} for d in days for c in "12"]
    campaigns = [{"campaign_id": "1", "name": "SP", "ad_type": "sponsoredProducts",
                  "state": "enabled"},
                 {"campaign_id": "2", "name": "SD", "ad_type": "sponsoredDisplay",
                  "state": "enabled"}]
    leads = _leads(_bundle(campaign_daily=daily, campaigns=campaigns))
    assert leads["t.remarket"]["in_use"] == "yes"
    assert "50% of ad spend" in leads["t.remarket"]["evidence"]
    # Nothing but a daily total: every tactic is listed, none invented.
    thin = D.validate({"window": {"start": days[0], "end": days[-1]},
                       "account_daily": [{"date": d, "spend": 1, "ad_sales": 0,
                                          "ad_orders": 0} for d in days]})
    result = P.read(thin)
    assert result["leads"] == [] and len(result["not_read"]) == 28


def test_a_suggestion_is_made_only_where_both_answers_are_known():
    for healthy in (False, True):
        for lead in P.read(_pulled(healthy))["leads"]:
            if "unknown" in (lead["situation"], lead["in_use"]):
                assert lead["suggests"] is None, lead


def test_targets_that_report_no_spend_do_not_take_the_reading_down():
    """Clicks without a cost column: nothing to share out, and nothing raised."""
    targets = [_target("k1", "g1", "widget", "exact", spend=0, ad_sales=0, ad_orders=0)]
    result = P.read(_bundle(targets=targets))
    assert "t.bid_to_target" in {x["tactic"] for x in result["not_read"]}
    # Whatever a reader trips on, the tactic is listed as not read, never raised.
    broken = _bundle(placements=[{"campaign_id": "1", "placement": "Top of Search",
                                  "impressions": 1, "clicks": 1, "spend": 1, "ad_sales": 1,
                                  "ad_orders": 1}])
    broken["placements"][0]["placement"] = None
    assert "t.placement" in {x["tactic"] for x in P.read(broken)["not_read"]}


def test_a_dead_listing_nobody_advertises_is_not_a_missed_guard():
    products = [{"asin": "B0AAAAAAA1", "stock": 0, "buy_box_pct": 0, "spend": 0,
                 "total_units": 0},
                {"asin": "B0AAAAAAA2", "stock": 900, "buy_box_pct": 99, "spend": 500,
                 "total_units": 300}]
    leads = _leads(_bundle(products=products))
    assert leads["t.stock_guard"]["situation"] == "absent"
    assert leads["t.buybox_guard"]["situation"] == "absent"
    products[1].update(stock=20, buy_box_pct=60)
    leads = _leads(_bundle(products=products))
    assert leads["t.stock_guard"]["situation"] == "present"
    assert leads["t.buybox_guard"]["rows"][0]["asin"] == "B0AAAAAAA2"


def test_harvesting_is_unknown_when_the_pull_cannot_show_an_exact_keyword():
    term = {"query": "blue widget", "campaign_id": "1", "ad_group_id": "g1",
            "impressions": 9000, "clicks": 80, "spend": 60, "ad_sales": 500, "ad_orders": 12}
    lead = _leads(_bundle(search_terms=[term]))["t.harvest"]
    assert (lead["situation"], lead["in_use"], lead["suggests"]) == ("present", "unknown", None)
    known = _leads(_bundle(search_terms=[{**term, "match_type": "broad"}]))["t.harvest"]
    assert (known["in_use"], known["suggests"]) == ("no", "missed")
    kept = _leads(_bundle(search_terms=[term], targets=[
        _target("k1", "g1", "red widget", "exact")]))["t.harvest"]
    assert (kept["in_use"], kept["suggests"]) == ("yes", "unproven")
