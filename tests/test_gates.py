"""Attacks on the plugin's two gates, ppc-audit.json and ppc-audit-review.json.

yaaf holds the receipts, the review's independence and its arithmetic for
every plugin. What is this plugin's to hold, it holds here: the report's
contract (Amazon's fields only, a pull on file, a tested big claim, only what
the connected data can reach) and the review's rubric.
"""

import copy
import json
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
