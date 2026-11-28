"""Attacks on the plugin's two gates, ppc-audit.json and ppc-audit-review.json.

yaaf holds the receipts, the review's independence and its arithmetic for
every plugin. What is this plugin's to hold, it holds here: the report's
contract (Amazon's fields only, a pull on file, a tested big claim, only what
the connected data can reach) and the review's rubric.
"""

import copy
import json
import re
from dataclasses import replace
from pathlib import Path

from amazon_ppc import contract as C
from amazon_ppc import field_names, plugin
from yaaf_plugin_api import (
    Accept,
    ArtifactBody,
    ArtifactMeta,
    Receipt,
    Refuse,
    ReviewUpload,
    Upload,
)
from yaaf_plugin_api.fixtures import snapshot
from yaaf_plugin_api.manifest import load_path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = load_path(ROOT)
FIX = ROOT / "fixtures"
GOOD = json.loads((FIX / "artifacts/accept/ppc-audit.json/good-report.json").read_text())
CONNECTED = snapshot(MANIFEST, json.loads((FIX / "states/connected.json").read_text()))


def _ctx(**receipts):
    """The connected project, with receipts on file (id → fields, or None)."""
    def lookup(rid):
        if rid not in receipts:
            return None
        fields = receipts[rid]
        return Receipt(rid, "qore", "query_dataset", "0" * 64,
                       frozenset(fields) if fields is not None else None)
    return replace(CONNECTED, _receipt=lookup)


def publish(report, ctx=None):
    return plugin.check_report(ctx or CONNECTED,
                               Upload(C.REPORT, json.dumps(report).encode(), "s1", "r1"))


def test_a_good_report_is_accepted_and_its_load_bearing_numbers_named():
    verdict = publish(GOOD)
    assert isinstance(verdict, Accept), verdict
    assert verdict.load_bearing["C3"] == 6400


def test_a_value_typed_into_a_platform_is_refused_as_evidence():
    report = copy.deepcopy(GOOD)
    report["claims"][2]["evidence"][0]["fields"].append("target_acos")
    verdict = publish(report)
    assert isinstance(verdict, Refuse) and "target_acos" in " ".join(verdict.problems)


def test_a_receipt_whose_fields_could_not_be_read_backs_no_field():
    """The hole a review of the built-in version found: a pull whose fields the
    platform could not tell let any field be cited."""
    report = copy.deepcopy(GOOD)
    report["claims"][0]["evidence"] = [{"receipt": "audt_prose", "fields": ["spend"]}]
    verdict = publish(report, _ctx(audt_prose=None))
    assert isinstance(verdict, Refuse)
    assert "could not read" in " ".join(verdict.problems)


def test_a_receipt_may_back_only_the_fields_it_held():
    report = copy.deepcopy(GOOD)
    report["claims"][0]["evidence"] = [{"receipt": "audt_pull", "fields": ["spend", "sales"]}]
    assert isinstance(publish(report, _ctx(audt_pull=["spend", "sales"])), Accept)
    verdict = publish(report, _ctx(audt_pull=["spend"]))
    assert isinstance(verdict, Refuse) and "did not contain" in " ".join(verdict.problems)


def test_with_no_data_connected_nothing_is_claimed():
    verdict = publish(GOOD, snapshot(MANIFEST))
    assert isinstance(verdict, Refuse)
    assert "connected data cannot reach" in " ".join(verdict.problems)


def _review(**over):
    body = json.loads((FIX / "artifacts/accept/ppc-audit-review.json/pass.json").read_text())
    body.update(over)
    return ReviewUpload(C.REVIEW, json.dumps(body).encode(), "s2", "r2",
                        subject_sha256="a" * 64)


SUBJECT = ArtifactBody(ArtifactMeta(C.REPORT, 1, "a" * 64, 10, "s1", "r1"),
                       json.dumps(GOOD).encode())


def test_a_review_that_passes_the_rubric_is_accepted():
    assert isinstance(plugin.check_review(CONNECTED, _review(), SUBJECT), Accept)


def test_a_review_may_not_pass_with_a_failed_criterion_or_an_unjudged_one():
    crit = {k: {"verdict": "pass", "note": "checked"} for k in C.CRITERIA}
    failed = {**crit, "R4": {"verdict": "fail", "note": "untested forecast"}}
    verdict = plugin.check_review(CONNECTED, _review(criteria=failed), SUBJECT)
    assert isinstance(verdict, Refuse) and "is a return" in " ".join(verdict.problems)
    unjudged = {k: v for k, v in crit.items() if k != "R7"}
    verdict = plugin.check_review(CONNECTED, _review(criteria=unjudged), SUBJECT)
    assert isinstance(verdict, Refuse) and "criteria.R7" in " ".join(verdict.problems)


def test_the_pages_say_draft_until_reviewed_and_the_html_is_the_report():
    pages = {p.name: p for p in plugin.render(CONNECTED, SUBJECT, False)}
    assert set(pages) == set(MANIFEST.platform_pages)
    assert b"Draft" in pages[C.REPORT_MD].body
    assert pages[C.REPORT_DECK].media_type == "text/html"
    final = {p.name: p for p in plugin.render(CONNECTED, SUBJECT, True)}
    assert b"Draft" not in final[C.REPORT_MD].body


def test_fields_are_read_from_structured_or_json_text_and_unknown_from_prose():
    assert field_names({"structuredContent": {"rows": [{"cost": 1, "clicks": 2}]}}) == \
        ["rows", "cost", "clicks"]
    assert field_names({"content": [{"type": "text", "text": '{"spend": 1}'}]}) == ["spend"]
    assert plugin.fields("t", {"content": [{"type": "text", "text": "prose only"}]}).fields \
        is None


# ── the playbook: how the account is run ────────────────────────────────────────


def _tactic(report, key):
    return next(t for t in report["playbook"]["tactics"] if t["id"] == key)


def _refused(report, *needles, ctx=None):
    verdict = publish(report, ctx)
    assert isinstance(verdict, Refuse), verdict
    said = " ".join(verdict.problems)
    for needle in needles:
        assert needle in said, said
    assert all(len(p) <= 500 for p in verdict.problems)


def test_a_report_that_does_not_read_the_playbook_is_refused():
    report = copy.deepcopy(GOOD)
    del report["playbook"]
    _refused(report, "playbook is required")


def test_every_tactic_the_data_can_reach_needs_a_verdict():
    report = copy.deepcopy(GOOD)
    report["playbook"]["tactics"] = [t for t in report["playbook"]["tactics"]
                                     if t["id"] not in ("t.harvest", "t.daypart")]
    _refused(report, "no verdict for 2 tactics", "t.harvest", "t.daypart")
    dodged = copy.deepcopy(GOOD)
    _tactic(dodged, "t.harvest").update(verdict="not_assessed", claims=[])
    _refused(dodged, "t.harvest is not_assessed, but the connected data can reach it")


def test_working_is_refused_without_a_tested_claim_on_the_accounts_data():
    """The attack: call a tactic a success on a claim nobody tested."""
    report = copy.deepcopy(GOOD)
    _tactic(report, "t.cut_bleeders")["claims"] = ["C4"]  # a works claim, never tested
    _refused(report, "t.cut_bleeders is working", "Without one the verdict is unproven")
    report = copy.deepcopy(GOOD)
    _tactic(report, "t.cut_bleeders")["claims"] = ["C7"]  # an opportunity, not a works claim
    _refused(report, "t.cut_bleeders is working", "claim of kind works")
    report = copy.deepcopy(GOOD)  # tested, but resting on nothing the platform holds
    C.claims_by_id(report)["C6"]["evidence"] = [{"owner": 0}]
    _refused(report, "t.cut_bleeders is working")


def test_missed_and_unproven_must_name_the_claim_that_shows_it():
    report = copy.deepcopy(GOOD)
    _tactic(report, "t.harvest")["claims"] = []
    _refused(report, "t.harvest is missed")
    report = copy.deepcopy(GOOD)
    _tactic(report, "t.placement")["claims"] = ["C99"]
    _refused(report, "names claim 'C99'", "t.placement is unproven")


def test_a_strategy_is_read_from_the_tactics_in_use_not_asserted():
    report = copy.deepcopy(GOOD)
    report["playbook"]["strategy"]["primary"] = "s.conquest"
    _refused(report, "s.conquest", "not asserted")
    report = copy.deepcopy(GOOD)
    report["playbook"]["strategy"]["primary"] = None
    _refused(report, "primary is required")
    # With nothing in use, no strategy is the honest answer.
    idle = copy.deepcopy(GOOD)
    for key in ("t.cut_bleeders", "t.placement"):
        _tactic(idle, key).update(verdict="not_applicable", claims=[])
    idle["playbook"]["strategy"].update(primary=None, also=[])
    assert isinstance(publish(idle), Accept)


def test_the_fit_with_the_owners_goal_needs_the_owners_own_answer():
    report = copy.deepcopy(GOOD)
    report["owner_inputs"] = []  # the owner answered nothing: no goal, no worry
    del report["answer"]["worry"]
    _refused(report, "goal_owner", "fit is unknown")
    report["playbook"]["strategy"].update(fit="unknown", goal="", goal_owner=None)
    assert isinstance(publish(report), Accept)
    # The attack: a goal nobody stated, printed as the owner's own words.
    report["playbook"]["strategy"]["goal"] = "Sell the company next year."
    _refused(report, "goal_owner", "give no goal")


def test_a_tactic_the_data_cannot_reach_is_said_by_the_platform_and_no_one_else():
    report = copy.deepcopy(GOOD)
    verdict = publish(report)
    stored = json.loads(verdict.data)
    said = {t["id"]: t for t in stored["playbook"]["tactics"] if t.get("by") == "platform"}
    assert set(said) == {"t.review_cadence", "t.new_channel"}
    assert all(t["verdict"] == "not_assessed" for t in said.values())
    # The stored report, published again, is accepted again.
    assert isinstance(publish(stored), Accept)
    # A source without hourly data cannot judge dayparting, whoever says so.
    thin = replace(CONNECTED, coverage=replace(
        CONNECTED.coverage,
        capabilities=frozenset(CONNECTED.coverage.capabilities) - {"hourly"}))
    _refused(report, "t.daypart cannot be judged", "performance by hour", ctx=thin)
    _tactic(report, "t.daypart").update(verdict="not_assessed")
    assert isinstance(publish(report, thin), Accept)
    report["playbook"]["tactics"].remove(_tactic(report, "t.daypart"))
    stored = json.loads(publish(report, thin).data)
    assert _tactic(stored, "t.daypart")["by"] == "platform"


def test_garbage_in_the_playbook_is_refused_never_raised():
    for junk in (None, [], "x", {"tactics": "x"}, {"tactics": [1, {"id": []}, {"id": "t.x"}],
                                                   "strategy": []},
                 {"tactics": [{"id": "t.harvest", "verdict": ["working"], "claims": {}}],
                  "strategy": {"primary": {}, "also": [[]], "fit": []}}):
        report = copy.deepcopy(GOOD)
        report["playbook"] = junk
        assert isinstance(publish(report), Refuse), junk


def test_the_pages_say_how_the_account_is_run_most_money_first():
    accepted = publish(GOOD)
    subject = ArtifactBody(ArtifactMeta(C.REPORT, 1, "a" * 64, 10, "s1", "r1"), accepted.data)
    pages = {p.name: p.body for p in plugin.render(CONNECTED, subject, True)}
    page = pages[C.REPORT_MD].decode()
    assert "## How this account is run" in page
    assert "The strategy the data shows: Cut waste and tighten efficiency." in page
    assert "The account is not built for that." in page
    missing = page[page.index("### Missing"):page.index("### In use")]
    assert missing.index("Move budget to campaigns") < missing.index("Harvest converting")
    assert "Could not check" in page and "Does not apply here" in page
    assert b"How this account is run" in pages[C.REPORT_DECK]
    # A report accepted before the playbook existed still renders.
    old = {k: v for k, v in json.loads(accepted.data).items() if k != "playbook"}
    subject = ArtifactBody(ArtifactMeta(C.REPORT, 1, "a" * 64, 10, "s1", "r1"),
                           json.dumps(old).encode())
    assert {p.name for p in plugin.render(CONNECTED, subject, False)} == \
        set(MANIFEST.platform_pages)


def test_the_review_judges_the_playbook_too():
    crit = {k: {"verdict": "pass", "note": "checked"} for k in C.CRITERIA if k != "R11"}
    verdict = plugin.check_review(CONNECTED, _review(criteria=crit), SUBJECT)
    assert isinstance(verdict, Refuse) and "criteria.R11" in " ".join(verdict.problems)


def test_the_workbook_is_dated_by_the_report_not_the_clock():
    """A hook reads no clock: every date the file carries, in its archive and
    in its document properties, is the end of the report's window, so one
    report renders to the same bytes whenever it is rendered."""
    import io
    import zipfile

    from openpyxl import load_workbook

    from amazon_ppc import workbook

    report = json.loads(publish(GOOD).data)
    first = workbook.build(report)
    end = report["window"]["end"]
    year, month, day = (int(x) for x in end.split("-"))
    with zipfile.ZipFile(io.BytesIO(first)) as archive:
        assert {i.date_time for i in archive.infolist()} == {(year, month, day, 0, 0, 0)}
        core = archive.read("docProps/core.xml").decode()
    stamps = re.findall(r"<dcterms:(?:created|modified)[^>]*>([^<]*)<", core)
    assert stamps == [f"{end}T00:00:00Z"] * 2, stamps
    assert workbook.build(report) == first
    book = load_workbook(io.BytesIO(first))
    assert "Playbook" in book.sheetnames
    assert book.properties.modified.isoformat().startswith(report["window"]["end"])


def test_the_owners_worry_is_answered_from_the_data_or_not_at_all():
    """The attack: reassure the owner about what worries them with no claim behind it."""
    for change in ({"claims": []}, {"claims": ["C99"]}, {"owner": 7}, {"response": ""}):
        report = copy.deepcopy(GOOD)
        report["answer"]["worry"].update(change)
        _refused(report, "answer.worry")
    report = copy.deepcopy(GOOD)
    report["answer"]["worry"] = "it is fine"
    _refused(report, "answer.worry")
    # An owner who named no worry is not owed one.
    del report["answer"]["worry"]
    accepted = publish(report)
    assert isinstance(accepted, Accept)
    subject = ArtifactBody(ArtifactMeta(C.REPORT, 1, "a" * 64, 10, "s1", "r1"),
                           publish(GOOD).data)
    page = {p.name: p.body for p in plugin.render(CONNECTED, subject, True)}[C.REPORT_MD].decode()
    assert "You told us what worries you most:** Whether the money" in page
    assert "What the data says:** It is not." in page


def test_the_deck_says_how_many_tactics_it_left_for_the_workbook():
    report = copy.deepcopy(GOOD)
    for key in ("t.restructure", "t.daypart", "t.hero_focus"):  # five missed in all
        _tactic(report, key).update(verdict="missed", claims=["C7"])
    accepted = publish(report)
    assert isinstance(accepted, Accept), accepted
    subject = ArtifactBody(ArtifactMeta(C.REPORT, 1, "a" * 64, 10, "s1", "r1"), accepted.data)
    deck = {p.name: p.body for p in plugin.render(CONNECTED, subject, True)}[C.REPORT_DECK]
    assert deck.count(b"<strong>Missing:") == 3
    assert b"2 more of these are in the workbook" in deck
