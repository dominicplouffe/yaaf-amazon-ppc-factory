"""Attacks on the story the one page and the presentation are drawn from, and
on the pages themselves: plain words, every number from a claim, nothing
fetched or run, and nothing a seat writes can break out of its place.

The pages are drawn from the report's `deck` (test_deck.py attacks its rules).
A report may still carry the older `story`: it is held to its old rules, and a
report accepted before the deck existed still renders from it."""

import copy
import json
import re

from pathlib import Path

import pytest
from test_gates import CONNECTED, GOOD, MANIFEST, drop_worry, publish

from amazon_ppc import contract as C
from amazon_ppc import plugin, story
from yaaf_plugin_api import Accept, ArtifactBody, ArtifactMeta, Refuse

PAGES = (C.STORY_PAGE, C.STORY_DECK)
#: The one page as reports wrote it before the deck: a flat set of parts.
LEGACY = json.loads((Path(__file__).parent / "legacy_story.json").read_text())


def _story(**changes):
    report = copy.deepcopy(GOOD)
    report["story"] = copy.deepcopy(LEGACY)
    report["story"].update(changes)
    return report


def _legacy(accepted_data: bytes) -> dict:
    """An accepted report as it was written before the deck existed."""
    report = json.loads(accepted_data)
    report.pop("deck", None)
    report["story"] = copy.deepcopy(LEGACY)
    return report


def _problems(report) -> str:
    verdict = publish(report)
    assert isinstance(verdict, Refuse), verdict
    return " ".join(verdict.problems)


def _render(report, reviewed=True) -> dict[str, str]:
    subject = ArtifactBody(ArtifactMeta(C.REPORT, 1, "a" * 64, 10, "s1", "r1"),
                           json.dumps(report).encode())
    return {p.name: p.body.decode() for p in plugin.render(CONNECTED, subject, reviewed)
            if p.name in PAGES}


# ── the gate ────────────────────────────────────────────────────────────────────


def test_a_report_without_a_deck_is_refused_and_says_where_to_learn_it():
    report = copy.deepcopy(GOOD)
    del report["deck"]
    assert "deck is required" in _problems(report) and "ppc-story" in _problems(report)


def test_a_story_beside_the_deck_is_still_held_to_its_rules():
    assert isinstance(publish(_story()), Accept)


@pytest.mark.parametrize("change, says", [
    ({"headline": "Your ads pay but they could find a great many more new buyers soon"},
     "9 words or fewer"),
    ({"accent": "fewer buyers"}, "story.accent is a word or two of the headline"),
    ({"lede": "Two lines.\n# A heading"}, "story.lede"),
    ({"numbers": LEGACY["numbers"][:1]}, "story.numbers holds 2-4 parts"),
    ({"plan": LEGACY["plan"][:2]}, "story.plan holds 3 parts"),
    ({"leaks": [dict(LEGACY["leaks"][0], claims=[])]}, "leaks[0].claims names"),
    ({"leaks": [dict(LEGACY["leaks"][0], icon="skull")]}, "icon is one of"),
    ({"keep": [dict(LEGACY["keep"][0], claims=["C42"])]}, "claim 'C42'"),
    ({"callouts": [dict(LEGACY["callouts"][0], tone="red")]}, "tone is good or warn"),
    ({"lede": "We spend and we spend and we spend and we spend and we spend and we spend "
              "and then we spend."}, "a sentence over 20 words"),
])
def test_a_story_that_breaks_its_shape_is_refused(change, says):
    assert says in _problems(_story(**change))


@pytest.mark.parametrize("chart, says", [
    ({"kind": "pie", "title": "x", "rows": []}, "kind is one of bars, split, scale"),
    ({"kind": "bars", "title": "x", "rows": [{"label": "a", "value": 1}]}, "holds 2-5 rows"),
    ({"kind": "bars", "title": "x", "rows": [{"label": "a", "value": "1"},
                                             {"label": "b", "value": 2}]}, "a number value"),
    ({"kind": "bars", "title": "x", "rows": [{"label": "a", "value": -5},
                                             {"label": "b", "value": 2}]}, "0 or more"),
    ({"kind": "split", "title": "x", "rows": [{"label": "a", "value": 1, "tone": "neon"},
                                              {"label": "b", "value": 2}]}, "tone is one of"),
    ({"kind": "scale", "title": "x", "rows": [{"label": "a", "value": 30}]}, "line is"),
])
def test_a_chart_that_cannot_be_drawn_honestly_is_refused(chart, says):
    point = dict(LEGACY["points"][0], chart=chart)
    assert says in _problems(_story(points=[point]))


def test_one_hard_sentence_is_refused_even_inside_plain_ones():
    hard = "Incremental expenditure demonstrates deteriorating marginal profitability."
    assert "too hard to read" in _problems(_story(lede=f"Your ads pay. {hard}"))
    assert C.reading_grade(["Your ads pay. They could find more buyers."])[0] < 5


def test_the_worry_is_left_off_without_the_owners_worry_not_refused():
    report = drop_worry(copy.deepcopy(GOOD))
    accepted = publish(report)
    assert isinstance(accepted, Accept)
    assert "Your question, answered." not in _render(_legacy(accepted.data))[C.STORY_PAGE]


# ── the pages ───────────────────────────────────────────────────────────────────


def test_both_pages_render_draft_or_final_and_say_which():
    report = json.loads(publish(GOOD).data)
    draft, final = _render(report, False), _render(report, True)
    for name in PAGES:
        assert "not yet reviewed" in draft[name], name
        assert "not yet reviewed" not in final[name], name
        assert final[name].startswith("<!DOCTYPE html>"), name
    assert {p.name for p in plugin.render(CONNECTED, ArtifactBody(
        ArtifactMeta(C.REPORT, 1, "a" * 64, 10, "s1", "r1"), json.dumps(report).encode()),
        False)} == set(MANIFEST.platform_pages)


def test_the_pages_run_nothing_and_fetch_nothing():
    for name, page in _render(json.loads(publish(GOOD).data)).items():
        low = page.lower()
        assert "<script" not in low and "javascript:" not in low, name
        assert not re.search(r"""(src|href)\s*=\s*["']?(https?:)?//""", low), name
        assert "@import" not in low and "url(http" not in low, name
        assert "on" + "load=" not in low and "onerror=" not in low, name


def test_the_deck_is_what_the_pages_show():
    report = json.loads(publish(GOOD).data)
    deck = report["deck"]
    pages = _render(report)
    for name, page in pages.items():
        assert "more buyers</em>" in page, name
        for s in deck["slides"]:
            assert story._e(s["title"]) in page, (name, s["id"])
            for t in s["takeaways"]:
                assert story._e(t) in page, (name, t)
        for t in deck["told"]:  # his words, read back to him
            assert story._e(t["says"]) in page, name
        for slot in ("Business overview", "Current media coverage", "Opportunities"):
            assert slot in page, (name, slot)
        assert '<div class="card"></div>' not in page, name  # never an empty exhibit
        for s in deck["slides"]:  # the real case, on every slide that carries one
            if s.get("example"):
                assert story._e(s["example"]["of"]) in page, (name, s["id"])
                assert story._e(s["example"]["so"]) in page, (name, s["id"])
        up = deck["upside"]  # what it is worth, each figure as written
        assert story._e(up["title"]) in page, name
        for it in up["items"]:
            assert f'>{story._e(it["value"])}' in page and story._e(it["label"]) in page, name
        assert deck["rounds"][0]["fixed"] not in page, name  # the crew's record stays theirs
    # cover, what you told us, our read, what it is worth, ten slides, the plan
    assert pages[C.STORY_DECK].count('<section class="slide') == 15
    assert 'font-family:"Instrument Serif"' in pages[C.STORY_DECK]  # carried, never fetched
    assert "Acme ad audit" in pages[C.STORY_DECK]


def test_a_report_from_before_the_deck_renders_its_story():
    report = _legacy(publish(GOOD).data)
    pages = _render(report)
    for name, page in pages.items():
        assert "more buyers</em>" in page, name
        for n in LEGACY["numbers"]:
            assert f">{n['now']}<" in page, (name, n["now"])
        assert "No. Waste is small." in page, name  # the answer to the owner's worry
    assert pages[C.STORY_DECK].count('<section class="slide') == 9
    assert "Whether the money on our main campaigns is being wasted." in pages[C.STORY_PAGE]


def test_a_legacy_point_with_nothing_to_draw_leaves_no_empty_card():
    """The bug the owner saw: a point with no chart drew an empty white box."""
    report = _legacy(publish(GOOD).data)
    report["story"]["points"] = [{"title": "Nothing to draw", "sub": "Words only.",
                                  "claims": ["C1"]}]
    page = _render(report)[C.STORY_PAGE]
    assert "Nothing to draw" in page and '<div class="card"></div>' not in page
    deck = _render(report)[C.STORY_DECK]
    calls = report["story"]["callouts"][0]["text"]
    assert deck.count(story._e(calls)) == 1  # its title no longer repeats its body


def test_what_a_seat_writes_cannot_break_out_of_its_place():
    evil = '<script>alert(1)</script><img src=x onerror=alert(1)>'
    report = _legacy(publish(GOOD).data)
    report["story"]["headline"] = evil
    report["story"]["accent"] = "<script>"
    report["story"]["points"][0]["chart"]["rows"][0]["label"] = '"/><script>x</script>'
    report["account"] = "</title><script>x</script>"
    deck = json.loads(publish(GOOD).data)
    deck["deck"].update(headline=evil, accent="<script>", title="</title><script>x</script>")
    deck["deck"]["slides"][2]["exhibit"]["rows"][0][0] = '"/><script>x</script>'
    deck["deck"]["slides"][0]["takeaways"][0] = evil
    for each in (report, deck):
        for name, page in _render(each).items():
            assert "<script" not in page.lower() and "<img" not in page.lower(), name
            assert "&lt;script&gt;" in page, name


def test_a_report_from_before_the_story_still_renders_both_pages():
    report = json.loads(publish(GOOD).data)
    del report["deck"]
    for name, page in _render(report, False).items():
        assert "written before the one-page story" in page, name
        assert "not yet reviewed" in page, name


def test_the_pages_are_the_same_bytes_every_time():
    report = json.loads(publish(GOOD).data)
    assert _render(report) == _render(report)


def test_sizes_scale_with_the_frame_not_the_pixel():
    page = story.page(json.loads(publish(GOOD).data), True)
    deck = story.presentation(json.loads(publish(GOOD).data), True)
    assert "container-type:inline-size" in page and "@container (max-width:760px)" in page
    assert "calc(72*var(--k))" in page and "cqw" in deck
    assert "@page{size:1920px 1080px" in deck
    assert not re.search(r"\d+u\b", re.sub(r"<svg.*?</svg>", "", deck, flags=re.S)
                         .split("<style>")[1].split("</style>")[0])


def test_the_brief_fits_the_cap_whether_or_not_data_is_connected():
    """The contract the seats are shown grows with each rule; the brief must
    still fit, and it is longest before any data is connected."""
    from yaaf_plugin_api.fixtures import snapshot

    for ctx in (CONNECTED, snapshot(MANIFEST)):
        assert len(plugin.brief(ctx).text) <= 8000
