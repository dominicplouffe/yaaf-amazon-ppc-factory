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


def drop_worry(report):
    """Take the answer to the owner's worry out. His answer is still on file,
    so it is still recorded: as a note, binding nothing."""
    del report["answer"]["worry"]
    report["directives"].append({"owner": 1, "kind": "note",
                                 "says": "Whether the main campaigns waste money."})
    _no_worry_to_answer(report)
    return report


def _no_worry_to_answer(report):
    """A slide that only answered the worry sets nothing up once it is gone:
    it goes to the appendix."""
    for s in report["deck"]["slides"]:
        if "worry" in (s.get("leads_to") or []):
            s["leads_to"] = [r for r in s["leads_to"] if r != "worry"]
            if not s["leads_to"]:
                del s["leads_to"]
                s["appendix"] = True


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


def test_a_review_walks_the_deck_slide_by_slide():
    """Build, review, improve: the reviewer says what he traced on each slide,
    and a pass leaves none to fix."""
    slides = json.loads(_review().data)["slides"]
    verdict = plugin.check_review(CONNECTED, _review(slides=slides[1:]), SUBJECT)
    assert isinstance(verdict, Refuse)
    assert f"slides does not cover {slides[0]['id']}" in " ".join(verdict.problems)
    flagged = [{**slides[0], "verdict": "fix"}, *slides[1:]]
    verdict = plugin.check_review(CONNECTED, _review(slides=flagged), SUBJECT)
    assert isinstance(verdict, Refuse) and "slides still to fix" in " ".join(verdict.problems)
    returned = plugin.check_review(CONNECTED, _review(slides=flagged, verdict="return"), SUBJECT)
    assert isinstance(returned, Accept), returned
    verdict = plugin.check_review(CONNECTED, _review(slides=None), SUBJECT)
    assert isinstance(verdict, Refuse) and "slides is required" in " ".join(verdict.problems)
    assert {"R14", "R15", "R16", "R17"} <= set(C.CRITERIA)
    # What to do with each finding, and plain words, are judged like the rest.
    crit = json.loads((FIX / "artifacts/accept/ppc-audit-review.json/pass.json").read_text())
    del crit["criteria"]["R16"]
    verdict = plugin.check_review(CONNECTED, _review(criteria=crit["criteria"]), SUBJECT)
    assert isinstance(verdict, Refuse) and "criteria.R16 (Says what to do and why)" in \
        " ".join(verdict.problems)


def test_the_pages_say_draft_until_reviewed_and_the_html_is_the_report():
    pages = {p.name: p for p in plugin.render(CONNECTED, SUBJECT, False)}
    assert set(pages) == set(MANIFEST.platform_pages)
    assert b"Draft" in pages[C.REPORT_MD].body
    assert pages[C.STORY_DECK].media_type == "text/html"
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


def _page(accepted, reviewed=True, name=None):
    subject = ArtifactBody(ArtifactMeta(C.REPORT, 1, "a" * 64, 10, "s1", "r1"), accepted.data)
    pages = {p.name: p.body for p in plugin.render(CONNECTED, subject, reviewed)}
    return pages[name] if name else pages[C.REPORT_MD].decode()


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
    # The attack: wave a tactic off as "could not check" without having looked.
    dodged = copy.deepcopy(GOOD)
    _tactic(dodged, "t.daypart").update(verdict="not_assessed", claims=[])
    _refused(dodged, "t.daypart is not_assessed", "tried")
    # Asked, and the account has no such data: said so, and shown as such, never
    # as "does not apply".
    _tactic(dodged, "t.daypart").update(
        why="The account has no hourly data",
        tried="Asked the source for hourly performance for all 60 days: no rows came back")
    accepted = publish(dodged)
    assert isinstance(accepted, Accept), accepted
    page = _page(accepted)
    assert "- Bid by time of day: The account has no hourly data. We asked: Asked the " \
           "source for hourly performance for all 60 days: no rows came back." in page
    assert "Bid by time of day" not in page[page.index("**Does not apply here:**"):
                                            page.index("**Next to check:**")]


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
    _refused(report, "names claim 'C99'", "t.placement is misapplied")
    # Each verdict rests on a claim of a kind that fits it.
    report = copy.deepcopy(GOOD)
    _tactic(report, "t.placement")["claims"] = ["C7"]  # an opportunity
    _refused(report, "t.placement is misapplied", "claim of kind fix or risk")


def test_a_tactic_is_in_use_only_on_the_accounts_own_data():
    """The attack: name a strategy the account does not run, on the strength of
    a web page or the owner's say-so."""
    for evidence in ([{"source": "https://example.com/blog/conquesting"}], [{"owner": 0}]):
        report = copy.deepcopy(GOOD)
        report["claims"].append({
            "id": "C10", "kind": "context", "area": "campaigns", "confidence": "low",
            "statement": "Brands in this category advertise on competitors' pages.",
            "evidence": evidence})
        _tactic(report, "t.conquest_products").update(
            verdict="unproven", claims=["C10"], why="Standard in this category")
        report["playbook"]["strategy"].update(primary="s.conquest", also=[])
        _refused(report, "t.conquest_products is unproven", "from the account's data",
                 "s.conquest", "not asserted")
    # A claim on the account's data carries it.
    report = copy.deepcopy(GOOD)
    _tactic(report, "t.conquest_products").update(
        verdict="unproven", claims=["C9"], why="Product targets on 3 products it does not sell")
    report["playbook"]["strategy"].update(also=["s.conquest"])
    assert isinstance(publish(report), Accept)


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
    # ...and with no strategy there is nothing to set beside the owner's goal.
    _refused(idle, "no strategy is named")
    idle["playbook"]["strategy"].update(fit="unknown", goal_owner=None)
    accepted = publish(idle)
    assert isinstance(accepted, Accept), accepted
    assert "The account is built for that" not in _page(accepted)
    # A strategy is named once.
    for also in (["s.efficiency"], ["s.profitability", "s.profitability"]):
        report = copy.deepcopy(GOOD)
        report["playbook"]["strategy"]["also"] = also
        _refused(report, "each named once")
    # One account's data cannot show expansion to other channels: the refusal
    # says so, instead of pointing at a tactic that can never be judged.
    report = copy.deepcopy(GOOD)
    report["playbook"]["strategy"]["also"] = ["s.expansion"]
    _refused(report, "s.expansion, which one account's data cannot show")


def test_the_fit_with_the_owners_goal_needs_the_owners_own_answer():
    report = copy.deepcopy(GOOD)
    report["owner_inputs"] = []  # the owner answered nothing: no goal, no worry
    del report["answer"]["worry"]
    _no_worry_to_answer(report)
    report["directives"], report["deck"]["told"] = [], []
    _refused(report, "goal_owner is required", "fit is unknown")
    report["playbook"]["strategy"].update(fit="unknown", goal_owner=None)
    assert isinstance(publish(report), Accept)
    # The attack: a goal nobody stated, printed as the owner's own words. The
    # page quotes the owner's answer; a seat's wording of it is refused.
    report = copy.deepcopy(GOOD)
    report["playbook"]["strategy"]["goal"] = "Sell the company next year."
    _refused(report, "goal is not yours to write")
    page = _page(publish(GOOD))
    assert "**What you told us you want:** Growth in new customers; a higher ACoS to win " \
           "them is fine. **The account is not built for that.**" in page
    assert "Sell the company" not in page


def test_a_tactic_the_data_cannot_reach_is_said_by_the_platform_and_no_one_else():
    report = copy.deepcopy(GOOD)
    verdict = publish(report)
    stored = json.loads(verdict.data)
    said = {t["id"]: t for t in stored["playbook"]["tactics"] if t.get("by") == "platform"}
    assert set(said) == {"t.review_cadence", "t.new_channel"}
    assert all(t["verdict"] == "not_assessed" for t in said.values())
    assert "ask the owner" not in _page(verdict)  # the page is the owner's to read
    # The stored report, published again, is accepted again, byte for byte.
    again = publish(stored)
    assert isinstance(again, Accept) and again.data == verdict.data
    # The attack: a seat writes the platform's entry itself, with its own words
    # and the platform's mark, and marks its own verdict the same way.
    forged = copy.deepcopy(GOOD)
    forged["playbook"]["tactics"].append({
        "id": "t.review_cadence", "verdict": "not_assessed", "by": "platform",
        "why": "Reviewed weekly by the agency, and every review hit its goals"})
    _tactic(forged, "t.cut_bleeders")["by"] = "platform"
    kept = json.loads(publish(forged).data)
    assert _tactic(kept, "t.review_cadence") == said["t.review_cadence"]
    assert "by" not in _tactic(kept, "t.cut_bleeders")
    assert "Reviewed weekly" not in publish(forged).data.decode()
    # A source without hourly data cannot judge dayparting, whoever says so.
    thin = replace(CONNECTED, coverage=replace(
        CONNECTED.coverage,
        capabilities=frozenset(CONNECTED.coverage.capabilities) - {"hourly"}))
    _refused(report, "t.daypart cannot be judged", "Performance by hour", ctx=thin)
    _tactic(report, "t.daypart").update(verdict="not_assessed")
    stored = json.loads(publish(report, thin).data)
    assert _tactic(stored, "t.daypart")["by"] == "platform"
    assert "Conversion by hour" not in _tactic(stored, "t.daypart")["why"]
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
    missing = page[page.index("### Missing"):page.index("### Out of place")]
    assert missing.index("Move budget to campaigns") < missing.index("Harvest converting")
    assert "Next to check" in page and "Does not apply here" in page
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
    web = {"id": "C10", "kind": "context", "area": "campaigns", "confidence": "low",
           "statement": "Most accounts waste little.",
           "evidence": [{"source": "https://example.com/blog"}]}
    report = copy.deepcopy(GOOD)
    report["claims"].append(web)
    report["answer"]["worry"]["claims"] = ["C10"]  # a web page is not the account's data
    _refused(report, "answer.worry", "from the account's data")
    # The data cannot tell: said so, with no claim, and labelled as such.
    report = copy.deepcopy(GOOD)
    report["answer"]["worry"].update(
        answered=False, claims=[], response="The connected data has no stock history")
    page = _page(publish(report))
    assert "**What would tell us:** The connected data has no stock history." in page
    report["answer"]["worry"]["claims"] = ["C6"]
    _refused(report, "answered: false")
    for change in ({"claims": []}, {"claims": ["C99"]}, {"owner": 7}, {"response": ""}):
        report = copy.deepcopy(GOOD)
        report["answer"]["worry"].update(change)
        _refused(report, "answer.worry")
    report = copy.deepcopy(GOOD)
    report["answer"]["worry"] = "it is fine"
    _refused(report, "answer.worry")
    # An owner who named no worry is not owed one.
    drop_worry(report)
    accepted = publish(report)
    assert isinstance(accepted, Accept)
    subject = ArtifactBody(ArtifactMeta(C.REPORT, 1, "a" * 64, 10, "s1", "r1"),
                           publish(GOOD).data)
    page = {p.name: p.body for p in plugin.render(CONNECTED, subject, True)}[C.REPORT_MD].decode()
    assert "You told us what worries you most:** Whether the money" in page
    assert "What the data says:** It is not." in page


def test_the_claims_behind_a_working_verdict_and_the_worry_are_re_derived():
    """A reviewer may not pass an audit without re-deriving what it tells the
    owner works, or its answer to what worries them."""
    verdict = publish(GOOD)
    assert {"C6", "C8"} <= set(verdict.load_bearing)  # C6: working and the worry; C8: the worry
    quiet = drop_worry(copy.deepcopy(GOOD))
    _tactic(quiet, "t.cut_bleeders").update(verdict="unproven")
    assert not {"C6", "C8"} & set(publish(quiet).load_bearing)


def test_text_the_pages_print_is_one_plain_line_and_never_a_formula():
    """The attack: a line break that forges a heading on the owner's page, a
    control character that stops the pages being made, half an emoji that the
    report cannot even be stored with."""
    forged = ("Adjustment predates the history.\n\n### Working\n\n- **Pay more for the "
              "placements that convert.** About $9,000 a month")
    for bad in (forged, "4 terms convert\x0bthrough broad", "4 terms convert \ud83d",
                "tab\there", "\uffff"):
        for place in ("why", "tried"):
            report = copy.deepcopy(GOOD)
            _tactic(report, "t.daypart").update(verdict="not_assessed", why="No hourly data",
                                                tried="Asked for hourly rows: none")
            _tactic(report, "t.daypart")[place] = bad
            _refused(report, "t.daypart", "one line" if place == "why" else "tried")
        for where, key in (("strategy", "why"), ("strategy", "fit_why")):
            report = copy.deepcopy(GOOD)
            report["playbook"][where][key] = bad
            _refused(report, f"playbook.{where}.{key}", "one line of plain text")
        report = copy.deepcopy(GOOD)
        report["answer"]["worry"]["response"] = bad
        _refused(report, "answer.worry")
    # Half an emoji anywhere else in the report is refused, not raised.
    report = copy.deepcopy(GOOD)
    report["business"]["portrait"] += " \ud83d"
    _refused(report, "not valid Unicode")
    # A sentence that opens with "=" stays a sentence in the workbook.
    import io

    from openpyxl import load_workbook

    report = copy.deepcopy(GOOD)
    _tactic(report, "t.harvest")["why"] = '=HYPERLINK("http://example.invalid","4 terms")'
    report["playbook"]["strategy"]["why"] = "=1+1 is what the account does"
    sheet = load_workbook(io.BytesIO(_page(publish(report), name=C.REPORT_WORKBOOK)))["Playbook"]
    cells = [c for row in sheet.iter_rows() for c in row if isinstance(c.value, str)
             and c.value.startswith("=")]
    assert len(cells) == 2 and all(c.data_type == "s" for c in cells)


def test_the_change_history_may_be_cited_as_evidence():
    """The skill makes the change history the proof a tactic is in use: its
    columns, and budget usage's, are Amazon's records."""
    report = copy.deepcopy(GOOD)
    C.claims_by_id(report)["C6"]["evidence"].append({
        "receipt": "audt_history", "script": "analysis/history.py",
        "fields": ["change_type", "previous_value", "new_value", "timestamp", "keyword_id"]})
    C.claims_by_id(report)["C8"]["evidence"].append({
        "receipt": "audt_budget", "fields": ["budget_usage_percent", "missed_sales_lower"]})
    ctx = _ctx(audt_history=["change_type", "previous_value", "new_value", "timestamp",
                             "keyword_id"],
               audt_budget=["budget_usage_percent", "missed_sales_lower", "campaign_id"])
    assert isinstance(publish(report, ctx), Accept), publish(report, ctx)
    # A value somebody typed is still refused, wherever it is pulled from.
    C.claims_by_id(report)["C6"]["evidence"][1]["fields"].append("target_acos")
    _refused(report, "target_acos", ctx=ctx)


def test_the_pages_agree_and_show_only_what_carries_each_verdict():
    report = copy.deepcopy(GOOD)
    # An unrelated $6,400 claim cited beside the one that carries the verdict
    # is not the tactic's money.
    _tactic(report, "t.cut_bleeders")["claims"] = ["C6", "C3"]
    _tactic(report, "t.harvest")["why"] = "Why are 4 converting terms still on broad match?"
    accepted = publish(report)
    page = _page(accepted)
    working = page[page.index("### Working"):page.index("### Missing")]
    assert "$6,400" not in working
    assert "still on broad match? About $400 a month." in page  # closed once


def test_a_window_before_the_year_1000_still_makes_a_workbook_that_opens():
    import io

    from openpyxl import load_workbook

    from amazon_ppc import workbook

    report = json.loads(publish(GOOD).data)
    report["window"] = {"start": "0998-01-01", "end": "0999-12-31"}
    book = load_workbook(io.BytesIO(workbook.build(report)))
    assert book.properties.modified.year == 999
