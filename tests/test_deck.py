"""Attacks on the deck: the presentation and the one page, as the owner reads
them. Each test is a way the Abani audit went wrong, refused at the gate:

* it argued with the owner instead of following him (directives);
* it fitted a vitamin brand's story onto a rug seller (the profile);
* it led with what the owner already knew (insight tiers);
* it read Amazon's stock for a seller who ships his own (data trust);
* it printed gaps, internal ids and crew words on client pages (writing).
"""

import copy

import pytest
from test_gates import GOOD, publish
from yaaf_plugin_api import Accept, Refuse

from amazon_ppc import contract as C


def _refused(report, *says):
    verdict = publish(report)
    assert isinstance(verdict, Refuse), "accepted, expected a refusal"
    text = " ".join(verdict.problems)
    for s in says:
        assert s in text, (s, verdict.problems)
    return text


def _good():
    return copy.deepcopy(GOOD)


def _slide(report, sid):
    return next(s for s in report["deck"]["slides"] if s["id"] == sid)


def _ask_owner(report, question, answer, directive, says, we):
    """The owner answered one more question: on file, as a directive, and read
    back to him on the second slide."""
    report["owner_inputs"].append({"question": question, "answer": answer})
    idx = len(report["owner_inputs"]) - 1
    report["directives"].append({"owner": idx, **directive})
    report["deck"]["told"].append({"owner": idx, "says": says, "we": we})
    return idx


# ── the owner's directives ──────────────────────────────────────────────────────


def test_an_answer_the_owner_gave_is_a_directive_not_a_note_in_passing():
    report = _good()
    report["owner_inputs"].append({"question": "Any launches?", "answer": "No."})
    _refused(report, "owner_inputs[2]", "has no directive")


def test_every_binding_answer_is_read_back_on_the_second_slide():
    report = _good()
    report["deck"]["told"] = report["deck"]["told"][1:]
    _refused(report, "deck.told does not show owner_inputs[0]")


def test_the_owner_said_no_cost_talk_and_the_pages_talk_cost():
    """Abani: 'Don't talk about cost.' The audit built a cost band anyway."""
    report = _good()
    _ask_owner(report, "What does a rug cost you?", "Don't talk about cost.",
               {"kind": "avoid", "topic": "product_cost",
                "says": "No cost or margin on any page; we judge against your ACoS range."},
               "Don't talk about cost.", "No page talks about cost.")
    text = _refused(report, 'claim C2.statement says "product cost"',
                    "keep that off the pages")
    assert "deck.told" not in text  # his own words, read back to him, are his
    # Even the question we meant to ask him is cost talk: the gate finds it.
    _refused(report, 'deck.asks[0].question says "product cost"',
             'claim C3.statement says "afford"')
    # Fixed, it passes: each line says what Amazon's numbers show, and no more.
    report["claims"][1]["statement"] = "An order brings in $20 after Amazon's fees."
    report["claims"][2]["statement"] = "Customers reorder: a new buyer pays back up to 90% ACoS."
    report["deck"]["asks"] = [{"question": "Which line should grow first?",
                               "why": "It sets where new money goes."}]
    assert isinstance(publish(report), Accept), publish(report)


def test_his_target_is_the_yardstick_not_one_we_derive():
    report = _good()
    idx = _ask_owner(report, "What ACoS are you aiming for?", "28% to 33%.",
                     {"kind": "target", "metric": "acos", "range": [28, 33],
                      "says": "Every verdict is read against your 28-33% ACoS."},
                     "28% to 33% ACoS.", "Every slide reads ACoS against your range.")
    _refused(report, "economics.bands[0] is not judged against the owner's own ACoS range",
             "line is 90%: the owner's range is 28-33%")
    report["economics"]["bands"][0].update(affordable_acos=[28, 33], owner=idx,
                                           basis="Your own target")
    _slide(report, "S8")["exhibit"]["line"] = {"label": "Your target", "value": 33}
    assert isinstance(publish(report), Accept), publish(report)
    page = C.render(report)
    assert "## Your target, beside today" in page and "What you can afford" not in page


def test_a_launch_he_said_runs_high_is_never_the_headline():
    """Abani: 'it is normal that lamps are over my ACoS target.' Lamps led."""
    report = _good()
    _ask_owner(report, "Any launches coming?", "We launched lamps; they run high.",
               {"kind": "launch", "terms": ["lamp"],
                "says": "Lamps are judged as a launch, on rank and sales, not ACoS."},
               "Lamps are a launch.", "We judge lamps on how they rank.")
    report["deck"]["headline"] = "Your lamps lose money every month"
    _refused(report, 'deck.headline names "lamp"', "launch_progress")
    report["deck"]["headline"] = "Your ads pay. They could find more buyers."
    text = _refused(report, "deck has no launch_progress slide")
    assert "names" not in text


# ── the seller profile ──────────────────────────────────────────────────────────


def test_a_report_says_how_the_seller_makes_money():
    report = _good()
    del report["profile"]
    _refused(report, "profile is required")
    report = _good()
    report["profile"]["purchase_cycle"] = {"value": "weekly", "claims": ["C3"]}
    _refused(report, "profile.purchase_cycle.value is one of")
    report = _good()
    report["profile"]["fulfilment"] = {"value": "fba"}
    _refused(report, "profile.fulfilment rests on claims")


def test_a_rug_seller_does_not_get_a_vitamin_brands_deck():
    report = _good()
    report["profile"]["purchase_cycle"] = {"value": "one_time", "owner": 1}
    _refused(report, "angle is single_sale", '"reorder"')


def test_a_one_time_purchase_has_no_loyalty_stage():
    report = _good()
    report["deck"]["slides"].insert(3, {
        "id": "S4", "slot": "funnel", "tier": "diagnostic", "stages": ["consideration",
                                                                       "loyalty"],
        "title": "You show up late in the search", "sub": "Spend by buying stage.",
        "exhibit": {"kind": "table", "title": "Stages", "columns": ["Stage", "Spend"],
                    "rows": [["Consideration", "Low"], ["Loyalty", "High"]]},
        "takeaways": ["Most money goes to buyers who know you.", "New buyers see little."],
        "claims": ["C1"], "source": "Amazon Ads campaign report, Sep 1 to Oct 30"})
    assert isinstance(publish(report), Accept), publish(report)
    report["profile"]["purchase_cycle"] = {"value": "one_time", "owner": 1}
    _refused(report, "loyalty or retention stage")


def test_amazon_cannot_see_the_stock_of_a_seller_who_ships_it_himself():
    """Abani: 22 'products with no cover', read from FBA data, for a seller
    whose 26 weeks of stock sit in his own warehouse."""
    report = _good()
    report["claims"].append({
        "id": "C10", "kind": "risk", "area": "inventory", "confidence": "high",
        "statement": "22 products have under 30 days of stock.",
        "evidence": [{"artifact": "ppc-data.json", "fields": ["days_of_supply"]}]})
    assert isinstance(publish(report), Accept), publish(report)
    mfn = copy.deepcopy(report)
    mfn["profile"]["fulfilment"] = {"value": "mfn", "owner": 1}
    _refused(mfn, "claim C10 reads stock from Amazon", "FBA stock only")
    told = copy.deepcopy(report)
    _ask_owner(told, "How many weeks of stock?", "26 weeks; I reorder in 30 days.",
               {"kind": "fact", "area": "inventory",
                "says": "Stock is not a limit: you hold 26 weeks."},
               "26 weeks of stock.", "Stock does not cap the plan.")
    _refused(told, "claim C10 is about inventory, which the owner settled")


# ── the findings he did not know lead ───────────────────────────────────────────


def test_the_obvious_goes_on_one_cleanup_slide_and_never_leads():
    report = _good()
    _slide(report, "S7")["tier"] = "hygiene"
    _refused(report, "S7 is a finding slide: its tier is insight",
             "goes on the one cleanup slide", "deck.read names slide S7, which is hygiene")


def test_a_deck_of_only_the_obvious_is_refused():
    report = _good()
    report["deck"]["slides"] = [s for s in report["deck"]["slides"] if s["id"] != "S9"]
    _refused(report, "holds 2 insight slides; it needs at least 3")


def test_our_read_names_two_or_three_slides_that_exist():
    for read, says in ((["S7"], "names the 2-3 slides"), (["S7", "S99"], "slide 'S99'")):
        report = _good()
        report["deck"]["read"] = read
        _refused(report, says)


# ── missing data changes the story ──────────────────────────────────────────────


def test_a_missing_core_slide_is_handled_never_skipped():
    report = _good()
    report["deck"]["gaps"] = [g for g in report["deck"]["gaps"] if g["slot"] != "revenue_trend"]
    _refused(report, "deck has no revenue_trend slide", "change the story")


@pytest.mark.parametrize("text", ["Not enough data to tell.", "Conversion: n/a.",
                                  "No data for this period.", "#DIV/0!"])
def test_a_slide_never_prints_a_gap(text):
    report = _good()
    _slide(report, "S3")["takeaways"][1] = text
    _refused(report, "a page never prints a gap")


def test_a_table_never_shows_an_empty_cell():
    report = _good()
    _slide(report, "S3")["exhibit"]["rows"][0][2] = ""
    _refused(report, "a table never shows an empty cell")


def test_a_gap_says_what_the_story_did_and_matches_the_deck():
    report = _good()
    report["deck"]["gaps"][0]["handled"] = "widened"
    _refused(report, "revenue_trend was widened: its slide is still in the deck")
    report = _good()
    report["deck"]["gaps"].append({"slot": "targeting", "handled": "left_out",
                                   "note": "No keywords."})
    _refused(report, "targeting was left_out, but its slide is still in the deck")


# ── the owner's words ───────────────────────────────────────────────────────────


@pytest.mark.parametrize("text, says", [
    ("See C3 for how.", "prints C3, an id from inside the audit"),
    ("Every number has a receipt.", '"receipt": the crew\'s word'),
    ("It's not the bids, it's the price.", "it's not X, it's Y"),
])
def test_a_slide_speaks_the_owners_language(text, says):
    report = _good()
    _slide(report, "S5")["takeaways"][1] = text
    _refused(report, says)


def test_the_deck_is_titled_with_the_business_not_the_data_sources_label():
    report = _good()
    report["deck"]["title"] = "Abani - Amazon US, 3P seller, 7-day attribution"
    _refused(report, "deck.title is the business's name")


def test_a_takeaway_says_what_it_means_not_the_title_again():
    report = _good()
    s = _slide(report, "S7")
    s["takeaways"][0] = s["title"]
    _refused(report, "repeats the title")


def test_the_deck_reads_plainly():
    report = _good()
    _slide(report, "S7")["takeaways"][0] = (
        "Budgetary exhaustion systematically curtails afternoon impression delivery.")
    _refused(report, "too hard to read")


# ── what the review of this gate found ──────────────────────────────────────────


@pytest.mark.parametrize("change", [
    lambda r: r["directives"][0].update(kind="target", metric="acos", range=[28]),
    lambda r: r["directives"][0].update(kind="target", metric="acos", range="ab"),
    lambda r: r["directives"][0].update(kind="avoid", topic="words", terms=5),
    lambda r: r["directives"][0].update(kind="launch", terms=5),
    lambda r: r["directives"][0].update(kind="fact", area=["x"]),
    lambda r: r["deck"]["slides"][0].update(slot=["x"]),
    lambda r: r["deck"]["slides"][0].update(id=["x"]),
    lambda r: r["deck"]["gaps"][0].update(slot=["x"]),
    lambda r: r["moves"][0].update(id=["x"]),
])
def test_a_field_of_the_wrong_type_is_refused_with_what_to_fix(change):
    report = _good()
    change(report)
    assert "could not be read" not in _refused(report)


def test_every_binding_answer_fits_on_the_second_slide_however_many():
    report = _good()
    for k in range(6):
        _ask_owner(report, f"Question {k}?", "Grow.",
                   {"kind": "goal", "goal": "growth", "says": "We rank moves by growth."},
                   "Grow.", "We rank by growth.")
    assert isinstance(publish(report), Accept), publish(report)
    report["deck"]["told"].append(report["deck"]["told"][0])
    _refused(report, "deck.told holds 1-6")


def test_his_acos_target_binds_acos_scales_only_and_never_the_launch_slide():
    report = _good()
    idx = _ask_owner(report, "What ACoS are you aiming for?", "28% to 33%.",
                     {"kind": "target", "metric": "acos", "range": [28, 33],
                      "says": "Every verdict is read against your 28-33% ACoS."},
                     "28% to 33% ACoS.", "Every slide reads ACoS against your range.")
    report["economics"]["bands"][0].update(affordable_acos=[28, 33], owner=idx,
                                           basis="Your own target")
    _slide(report, "S8")["exhibit"]["line"] = {"label": "Your target", "value": 33}
    _slide(report, "S2")["exhibit"] = {
        "kind": "scale", "title": "Share of sales from ads", "metric": "share",
        "rows": [{"label": "Now", "value": 41}], "line": {"label": "Half", "value": 50}}
    assert isinstance(publish(report), Accept), publish(report)
    del _slide(report, "S2")["exhibit"]["metric"]
    _refused(report, "line is 50%")


def test_a_band_is_his_target_only_when_he_gave_one():
    for owner in (0, 99):
        report = _good()
        report["economics"]["bands"][0]["owner"] = owner
        _refused(report, "economics.bands[0].owner is the owner_inputs index of the ACoS target")


def test_no_cost_talk_holds_for_the_headings_the_page_writes_itself():
    report = _good()
    _ask_owner(report, "What does it cost you?", "Don't talk about cost.",
               {"kind": "avoid", "topic": "product_cost", "says": "No cost on any page."},
               "Don't talk about cost.", "No page talks about cost.")
    report["claims"][1]["statement"] = "An order brings in $20 after Amazon's fees."
    report["claims"][2]["statement"] = "Customers reorder: a new buyer pays back up to 90% ACoS."
    report["deck"]["asks"] = [{"question": "Which line should grow first?",
                               "why": "It sets where new money goes."}]
    assert isinstance(publish(report), Accept), publish(report)
    page = C.render(report)
    assert "afford" not in page.lower() and "margin" not in page.lower()
    assert "## ACoS today, beside the range we judge it by" in page


def test_a_launch_may_be_named_on_a_business_slide_never_on_a_finding():
    report = _good()
    _ask_owner(report, "Any launches coming?", "We launched lamps; they run high.",
               {"kind": "launch", "terms": ["lamp"],
                "says": "Lamps are judged as a launch, on rank and sales, not ACoS."},
               "Lamps are a launch.", "We judge the new line on how it ranks.")
    report["deck"]["slides"].insert(3, {
        "id": "S4", "slot": "launch_progress", "tier": "context",
        "title": "The new line is climbing the page", "sub": "Rank and sales since launch.",
        "exhibit": {"kind": "table", "title": "Launch", "columns": ["Week", "Sales"],
                    "rows": [["One", "Low"], ["Eight", "High"]]},
        "takeaways": ["Sales grow each week.", "Rank is moving up."],
        "claims": ["C1"], "source": "Amazon Ads campaign report, Sep 1 to Oct 30"})
    _slide(report, "S2")["takeaways"][0] = "Rugs bring most sales; lamps bring a tenth."
    assert isinstance(publish(report), Accept), publish(report)
    _slide(report, "S7")["takeaways"][0] = "Lamps waste the most."
    _refused(report, 'deck slide S7 names "lamp"')


def test_what_would_let_us_see_more_keeps_why_and_reads_as_a_sentence():
    report = _good()
    report["not_covered"] = [{"area": "dsp", "title": "Display ads",
                              "why": "The source has no DSP data.",
                              "would_answer": "A DSP report for the period."}]
    assert ("- **Display ads.** The source has no DSP data. What would answer it: a DSP "
            "report for the period.") in C.render(report)


@pytest.mark.parametrize("text", ["Wood grain boards sell best.",
                                  "Gift receipt books sell best."])
def test_a_crew_word_that_is_also_a_product_word_may_name_the_product(text):
    report = _good()
    _slide(report, "S5")["takeaways"][1] = text
    assert isinstance(publish(report), Accept), publish(report)
    _slide(report, "S5")["takeaways"][1] = "We read it at the campaign grain."
    _refused(report, '"grain": the crew\'s word')
