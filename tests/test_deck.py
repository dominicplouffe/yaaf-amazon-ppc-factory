"""Attacks on the deck: the presentation and the one page, as the owner reads
them. Each test is a way the Abani audit went wrong, refused at the gate:

* it argued with the owner instead of following him (directives);
* it fitted a vitamin brand's story onto a rug seller (the profile);
* it led with what the owner already knew (insight tiers);
* it read Amazon's stock for a seller who ships his own (data trust);
* it printed gaps, internal ids and crew words on client pages (writing).
"""

import copy
import json

import pytest
from test_gates import GOOD, publish
from yaaf_plugin_api import Accept, Refuse

from amazon_ppc import contract as C
from amazon_ppc import story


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


def test_an_ad_audit_is_never_a_profit_and_loss():
    """The owner said growth, and the audit wrote about what an order leaves
    after fees and product cost. ACoS and TACoS are an ad audit's measures of
    efficiency; a P&L is another piece of work."""
    report = _good()
    report["claims"][1]["statement"] = "An order earns $20 after Amazon's fees before product cost."
    report["claims"][2]["statement"] = "Customers reorder: acquisition can afford about 90% ACoS."
    report["deck"]["asks"] = [{"question": "What does a product cost you?",
                               "why": "It sets your real break-even."}]
    _refused(report, 'claim C2.statement says "product cost"', "not a P&L",
             'claim C3.statement says "afford"', 'deck.asks[0].question says "product cost"',
             'deck.asks[0].why says "break-even"')
    # His own words, read back to him, are his: he may say cost.
    report = _good()
    _ask_owner(report, "Anything we should stay away from?", "Don't talk about cost.",
               {"kind": "avoid", "topic": "product_cost", "says": "No cost on any page."},
               "Don't talk about product cost.", "Every page speaks ACoS and TACoS.")
    assert isinstance(publish(report), Accept), publish(report)
    page = C.render(report)
    assert "afford" not in page.lower() and "margin" not in page.lower()
    assert "## ACoS today, beside the range we judge it by" in page


def test_a_growth_goal_leads_with_growth_not_with_savings():
    """He said growth; the audit led with what to cut."""
    report = _good()
    report["answer"]["top"] = ["C9", "C3"]
    _refused(report, "answer.top starts with claim C9", "the owner's goal is growth",
             "the guardrail, not the story")
    report = _good()
    for sid in ("S7", "S8"):  # both slides now rest on the fix, real case and all
        _slide(report, sid).update(claims=["C9"],
                                   example=copy.deepcopy(_slide(report, "S9")["example"]),
                                   act={"do": f"Take the boost off where {sid} shows it.",
                                        "gain": "Up to 50% less on those clicks.",
                                        "moves": ["M2"]})
    _refused(report, "deck.read leads with 2 of 2 slides", "the owner's goal is growth")
    # An owner who asked for efficiency is not held to it.
    report["directives"][0].update(goal="profit")
    assert isinstance(publish(report), Accept), publish(report)


def test_his_target_is_the_yardstick_not_one_we_derive():
    report = _good()
    idx = _ask_owner(report, "What ACoS are you aiming for?", "28% to 33%.",
                     {"kind": "target", "metric": "acos", "range": [28, 33],
                      "says": "Every verdict is read against your 28-33% ACoS."},
                     "28% to 33% ACoS.", "Every slide reads ACoS against your range.")
    _refused(report, "economics.bands[0] is not judged against the owner's own ACoS range",
             "line is 90%: the owner's range is 28-33%")
    report["economics"]["bands"][0].update(target_acos=[28, 33], owner=idx,
                                           basis="Your own target")
    _slide(report, "S8")["exhibit"]["line"] = {"label": "Your target", "value": 33}
    assert isinstance(publish(report), Accept), publish(report)
    page = C.render(report)
    assert "## Your target, beside today" in page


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
        "claims": ["C1"], "source": "Amazon Ads campaign report, Sep 1 to Oct 30",
        "leads_to": ["S8"]})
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
    report["deck"]["slides"] = [s for s in report["deck"]["slides"]
                                if s["id"] not in ("S9", "S11")]
    report["deck"]["gaps"].append({"slot": "hero_products", "handled": "left_out",
                                   "note": "One product; nothing sells a sibling."})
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
    report["economics"]["bands"][0].update(target_acos=[28, 33], owner=idx,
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
    next(c for c in report["claims"] if c["id"] == "C5")["excludes"] = ["lamp"]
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


# ── what it is worth, and only what was proven ──────────────────────────────────


def _waste(report, **sample):
    """The report with one thing called waste on the upside slide."""
    claim = next(c for c in report["claims"] if c["id"] == "C9")
    claim["monthly_usd"] = 800
    if sample:
        claim["sample"] = sample
    report["deck"]["upside"]["items"].append({
        "kind": "waste", "label": "Spend that buys nothing", "value": "$800",
        "text": "A premium on every campaign that sells no better.", "claims": ["C9"],
        "monthly_usd": 800})
    return report


def test_the_deck_says_what_acting_on_it_is_worth():
    report = _good()
    del report["deck"]["upside"]
    _refused(report, "deck.upside is required", "waste: spend to stop")


def test_the_upside_is_never_more_than_was_proven():
    report = _good()
    item = report["deck"]["upside"]["items"][0]
    item.update(value="$13k", monthly_usd=13_000)
    _refused(report, "promises $13,000 a month, and its claims carry $1,300")
    item.update(value="$4,000", monthly_usd=1300)  # the figure and its dollars part ways
    _refused(report, "one number")
    item.update(value="$1,300", claims=["C1"])  # a context claim proves no growth
    _refused(report, "rests on claims of kind opportunity or forecast")
    item.update(claims=["C7", "C8"], value="a lot")
    _refused(report, "value is a figure")
    report = _good()
    report["deck"]["upside"]["items"] = [{
        "kind": "share", "label": "Share of two searches", "value": "+2 pts",
        "text": "Where the brand sells well and is rarely shown.", "claims": ["C8"]}]
    _refused(report, "needs a waste or a growth item")


def test_nothing_is_called_waste_on_a_short_run_or_a_few_clicks():
    """The owner's rule: bad for a long time, on enough volume, or leave it."""
    _refused(_waste(_good()), "claim C9: deck.upside.items[1] counts it as waste",
             "Spend that is new or thin is not waste")
    for sample in ({"days": 12, "clicks": 900, "orders": 0, "earlier_period": True},
                   {"days": 60, "clicks": 40, "orders": 0, "earlier_period": True},
                   {"days": 60, "clicks": 900, "orders": 0, "earlier_period": False}):
        _refused(_waste(_good(), **sample), "claim C9", "is not waste")
    proven = _waste(_good(), days=120, clicks=4500, orders=150, earlier_period=True)
    assert isinstance(publish(proven), Accept), publish(proven)
    # A pause or a negative is a cut: the claim under it owes the same proof.
    report = _good()
    report["moves"][0].update(action="pause", claims=["C9"])
    assert "move M1 cuts on it" in _refused(report, "claim C9")


# ── one fact, one number, everywhere ────────────────────────────────────────────


def test_the_same_label_never_shows_two_numbers():
    """Abani: the brand's ACoS was 15.5% on one slide and 11% on another."""
    report = _good()
    _slide(report, "S10")["exhibit"]["items"].append({"label": "ACoS", "now": "24%"})
    _refused(report, 'deck shows "ACoS" as 27% on slide S2 and 24% on slide S10',
             "one fact, one number, everywhere")
    _slide(report, "S10")["exhibit"]["items"][-1]["label"] = "ACoS after the move"
    assert isinstance(publish(report), Accept), publish(report)


def test_a_figure_headlines_one_slide_and_comes_from_its_claims():
    """Abani: two slides in a row made the 50.8% point; one title's number was
    in no claim."""
    report = _good()
    _slide(report, "S7")["title"] = "Your best campaigns run at 16% and stop"
    _slide(report, "S8")["title"] = "A buyer at 16% is cheap"
    _refused(report, "deck slides S7 and S8 both headline 16%")
    report = _good()
    _slide(report, "S7")["title"] = "Your best campaigns miss $4,000 a month"
    _refused(report, "deck slide S7 says $4,000 in its title, and none of its claims (C8)")


def test_a_number_box_holds_numbers_and_a_chart_one_measure():
    """Abani: "was of all sales", a green pill reading "one", and a chart with
    a share and an ACoS on one axis."""
    report = _good()
    item = _slide(report, "S2")["exhibit"]["items"][0]
    item["was"] = "of all sales"
    _refused(report, "was is the earlier value of the same measure", "goes in note")
    item.update(was="$58k", change="small", better=True)
    _refused(report, "change is how far it moved")
    item.update(change=None)
    _refused(report, "better colours the change")
    item.update(change="+5%", note="of all sales")
    assert isinstance(publish(report), Accept), publish(report)
    del _slide(report, "S7")["exhibit"]["unit"]
    _refused(report, "S7.exhibit.unit says what the values are",
             "two measures are two charts")


def test_a_list_poured_into_columns_is_not_a_table():
    """Abani: 44 ASINs in six columns all headed "ASIN"."""
    report = _good()
    _slide(report, "S6")["exhibit"].update(columns=["ASIN", "ASIN"],
                                           rows=[["B0AAAAAAA1", "B0AAAAAAA2"]])
    _refused(report, "columns are each a different heading", "the full list is in the workbook")
    report = _good()
    _slide(report, "S6")["exhibit"]["rows"] = [[f"Fix {i}", "$400"] for i in range(7)]
    _refused(report, "rows holds 1-6 rows")


# ── read in five minutes ────────────────────────────────────────────────────────


def test_a_slide_is_read_in_ten_seconds():
    report = _good()
    _slide(report, "S7")["takeaways"] = ["One.", "Two.", "Three.", "Four."]
    _refused(report, "takeaways holds 1-3 lines")
    report = _good()
    _slide(report, "S7")["title"] = "Your best campaigns stop at 2 pm on most days of the week"
    _refused(report, "title is the slide's claim in 10 words or fewer")
    report = _good()
    _slide(report, "S7")["takeaways"][0] = "Two cheap campaigns go dark. " * 5
    _refused(report, "takeaways[0] is ≤110 chars")


def test_price_against_rivals_is_a_mention_never_the_point():
    """Easy to chart, and it cannot say why a shopper chose."""
    report = _good()
    price = copy.deepcopy(_slide(report, "S9"))
    price.update(id="S12", slot="price_position", title="Rivals sell for less",
                 exhibit={"kind": "bars", "title": "Price of the product bought", "unit": "$",
                          "rows": [{"label": "This brand", "value": 30},
                                   {"label": "Rivals", "value": 22}]})
    report["deck"]["slides"].append(price)
    report["deck"]["read"] = ["S7", "S12"]
    _refused(report, "S12 is the price_position slide: its tier is context",
             "price against rivals never leads the audit")
    price["tier"] = "context"
    price["appendix"] = True  # one mention, after the plan
    price["takeaways"] = ["Rivals sell for $8 less.", "Price is one reason of many."]
    del price["act"]
    report["deck"]["read"] = ["S7", "S8"]
    assert isinstance(publish(report), Accept), publish(report)


def test_the_hero_and_share_slides_are_there_or_the_story_says_why():
    report = _good()
    report["deck"]["slides"] = [s for s in report["deck"]["slides"] if s["id"] != "S11"]
    _refused(report, "deck has no hero_products slide")
    report["deck"]["gaps"] = [g for g in report["deck"]["gaps"]
                              if g["slot"] != "share_opportunity"]
    _refused(report, "deck has no share_opportunity slide")


# ── build, review, improve, review ──────────────────────────────────────────────


def test_a_deck_is_checked_twice_before_it_is_published_and_not_forever():
    report = _good()
    del report["deck"]["rounds"]
    _refused(report, "deck.rounds records the 2-3 passes")
    report["deck"]["rounds"] = [GOOD["deck"]["rounds"][0]] * 2
    _refused(report, "deck.rounds has no reader pass")
    report["deck"]["rounds"] = GOOD["deck"]["rounds"] * 2
    _refused(report, "deck.rounds records the 2-3 passes")
    # The crew's record is not the owner's page: its words are not held to his.
    report["deck"]["rounds"] = copy.deepcopy(GOOD["deck"]["rounds"])
    report["deck"]["rounds"][0]["fixed"] = "C3 and M1 now agree at the campaign grain."
    assert isinstance(publish(report), Accept), publish(report)


def test_a_complex_finding_is_shown_happening_once():
    """The owner: when it is dense and important, words do not do it justice;
    an example is worth its weight in gold."""
    report = _good()
    del _slide(report, "S7")["example"]
    _refused(report, "S7.example is required on an insight slide",
             "show him it happening once")
    report = _good()
    _slide(report, "S7")["example"]["rows"][2] = ["Sales missed a month", "$12,000"]
    _refused(report, 'S7.example shows $12,000 for "Sales missed a month"',
             "an example is a real case from the data")
    report = _good()
    _slide(report, "S7")["example"]["rows"] = [["Only one step", "16% ACoS"]]
    _refused(report, "S7.example is {of (≤60), rows: 2-4")
    # Welcome on any slide, owed only where the finding needs it; and it is
    # the owner's page, so it is held to his words like the rest.
    report = _good()
    _slide(report, "S2")["example"] = {"of": "Each sales dollar",
                                       "rows": [["Goes to ads", "9%"], ["ACoS on ad sales", "27%"]],
                                       "so": "Most sales come without an ad."}
    assert isinstance(publish(report), Accept), publish(report)
    _slide(report, "S2")["example"]["so"] = "Read at the campaign grain."
    _refused(report, '"grain": the crew\'s word')


# ── what we do with it, and why it is good for him ─────────────────────────────
# The owner on the 1.5 decks: the slides were insightful, but they did not say
# what we do with each finding, or why it is good for him; some slides were
# there only to look complete; and the words were still vague.


def test_every_insight_says_what_we_do_and_what_he_gets():
    report = _good()
    del _slide(report, "S7")["act"]
    _refused(report, "S7.act is required on an insight slide", "trivia")
    # What he gets is said in money, and the money is the proof's own.
    report = _good()
    _slide(report, "S7")["act"]["gain"] = "More sales and a happier team."
    _refused(report, "S7.act.gain says what he gets in a figure")
    _slide(report, "S7")["act"]["gain"] = "About $4,000 more sales a month."
    _refused(report, "S7.act.gain says $4,000", "the gain is the proof's own figure")
    # The brand manager can do it on Monday: a move, or the owner's decision.
    report = _good()
    del _slide(report, "S7")["act"]["moves"]
    _refused(report, "S7.act names the moves that carry it out")
    _slide(report, "S7")["act"]["moves"] = ["M9"]
    _refused(report, "S7.act names move 'M9', which is not in moves")
    _slide(report, "S7")["act"]["moves"] = ["M1"]
    # The act says the rest: an insight keeps two takeaways.
    _slide(report, "S7")["takeaways"].append("Budgets are set once a year.")
    _refused(report, "S7 is an insight: 1-2 takeaways")
    # Background has no act; and a finding that does nothing is not an insight.
    report = _good()
    _slide(report, "S2")["act"] = copy.deepcopy(_slide(report, "S7")["act"])
    _refused(report, "S2.act is for insight slides")


def test_background_sets_up_a_finding_or_goes_to_the_appendix():
    report = _good()
    del _slide(report, "S1")["leads_to"]
    _refused(report, "S1 is context in the main deck", "set appendix: true")
    _slide(report, "S1")["leads_to"] = ["S2"]  # another background slide sets up nothing
    _refused(report, "S1 is context in the main deck")
    _slide(report, "S1")["leads_to"] = ["S8"]
    assert isinstance(publish(report), Accept), publish(report)
    # The appendix holds background only, never a finding.
    _slide(report, "S7")["appendix"] = True
    _refused(report, "S7 is insight: only context and diagnostic slides go to the appendix")
    # And the main deck stays short: what is left over goes after the plan.
    report = _good()
    extra = copy.deepcopy(_slide(report, "S2"))
    for i in range(C.MAX_MAIN_SLIDES):
        report["deck"]["slides"].append(dict(copy.deepcopy(extra), id=f"X{i}",
                                             takeaways=[f"Point {i} of the background."],
                                             exhibit={"kind": "kpis", "title": f"Part {i}",
                                                      "items": [{"label": f"Spend {i}",
                                                                 "now": "$61k"}]}))
    _refused(report, "slides before the plan;", "Move background that sets up nothing")


def test_the_appendix_comes_after_the_plan_and_says_it_is_the_appendix():
    report = json.loads(publish(GOOD).data)
    for page in (story.presentation(report), story.page(report)):
        plan = page.index("The plan")
        assert page.index("Exact keywords sell best") > plan  # S3 is background
        assert page.index("Your best campaigns stop at 2 pm") < plan
        assert "Appendix · Current media coverage" in page
        assert "What we do" in page and "What you get" in page
        assert story._e(_slide(report, "S7")["act"]["do"]) in page
    # The read cards say what he gets, not only what we found.
    assert page.count('<p class="g"><b>What you get</b>') == len(report["deck"]["read"])


def test_the_deck_says_it_in_words_he_does_not_have_to_look_up():
    report = _good()
    _slide(report, "S2")["takeaways"][1] = "There is headroom to scale TOS."
    _refused(report, 'says "headroom": say "room to grow"', 'says "TOS": spell it out')
    report = _good()
    _slide(report, "S7")["takeaways"][1] = "Their spend pool runs dry by 2 pm."
    _refused(report, 'says "spend pool": say "group"')
    report = _good()
    _slide(report, "S8")["takeaways"][1] = "Buyers who return 37.5% pay back up to 90%."
    _refused(report, 'says "return 37.5%"')
    # ACoS and TACoS are his words; a product called a pool float is a name.
    report = _good()
    _slide(report, "S11")["example"]["of"] = "The SP pool float"
    assert isinstance(publish(report), Accept), publish(report)


def test_a_title_says_what_its_slide_shows_and_a_point_is_made_once():
    report = _good()
    _slide(report, "S1")["title"] = "A $30 first sale can cost more"
    _refused(report, "deck slide S1 says $30 in its title",
             "the title says what the slide shows")
    report = _good()
    _slide(report, "S10")["takeaways"][1] = "Four in ten buyers order again."
    _refused(report, "deck slides S1 and S10 both say")


def test_a_sales_drop_is_explained_before_anything_is_cut():
    report = _good()
    del report["business"]["trend"]
    _refused(report, "business.trend is required")
    report = _good()
    report["business"]["trend"].update(sales_change=-22, spend_change=-30)
    _refused(report, "sales fell -22%: cause is required", "before you cut anything")
    report["business"]["trend"]["cause"] = {"kind": "ad_spend", "claims": ["C1"]}
    assert isinstance(publish(report), Accept), publish(report)
    # Sales followed the budget down: the way back is spend that sells.
    report["deck"]["upside"]["items"][0]["kind"] = "share"
    _refused(report, "the way back is spend that sells")


def test_his_ceiling_and_the_data_are_set_side_by_side_for_him_to_choose():
    """Dr. Tobias: TACoS well under his ceiling while sales fell, and the
    deck only trimmed. He chooses; the deck puts both paths in front of him."""
    report = _good()
    report["business"]["trend"].update(sales_change=-22, spend_change=-30,
                                       cause={"kind": "ad_spend", "claims": ["C1"]})
    _ask_owner(report, "Is there a TACoS you will not go over?", "Keep TACoS under 15%.",
               {"kind": "target", "metric": "tacos", "range": [10, 15],
                "says": "Total ad cost stays under 15% of all sales."},
               "TACoS under 15%.", "Every plan keeps total ad cost under 15% of sales.")
    _refused(report, "TACoS at 9%, under the 15% the owner allows", "tradeoff: true")
    report["deck"]["asks"].append({"question": "Stay at 9% TACoS, or spend up to 15%?",
                                   "why": "Sales fell; you have room under your ceiling.",
                                   "tradeoff": True})
    assert isinstance(publish(report), Accept), publish(report)
    # Sales growing: nothing to weigh.
    report["deck"]["asks"].pop()
    report["business"]["trend"].update(sales_change=5, spend_change=2)
    assert isinstance(publish(report), Accept), publish(report)


def test_a_small_number_never_leads():
    report = _good()
    report["deck"]["upside"]["items"][0].update(value="$400", monthly_usd=400, claims=["C7"])
    _refused(report, "deck.upside.items[0] is $400 a month", "too small to headline")
    report = _good()
    report["business"]["trend"]["ad_spend"] = 200000  # $900 is now under 1% of the ads
    _refused(report, "deck slide S7 leads the deck with $900", "a small number never leads")


def test_shoppers_who_click_and_do_not_buy_are_not_won_with_bids():
    report = _good()
    next(c for c in report["claims"] if c["id"] == "C3")["share"] = {"click": 20, "purchase": 8}
    _refused(report, "move M1 buys more clicks on C3", "click and do not buy",
             "deck slide S8 shows shoppers who click and do not buy")
    # Bought at its share of clicks: more clicks are fine.
    next(c for c in report["claims"] if c["id"] == "C3")["share"] = {"click": 20, "purchase": 17}
    assert isinstance(publish(report), Accept), publish(report)


def test_a_returning_buyer_is_judged_on_his_year_before_anything_is_cut():
    """Vitamins: a 100% ACoS first order is good business when buyers reorder."""
    report = _good()
    del next(c for c in report["claims"] if c["id"] == "C9")["new_buyers"]
    _refused(report, "move M2 cuts spend", "new_buyers", "Never cut on the first order")
    # Switching off what wins buyers inside the acquire band is refused; a trim is not.
    report = _good()
    report["moves"][1].update(action="pause", set={"field": "state", "from": "enabled",
                                                   "to": "paused"})
    _refused(report, "move M2 switches off what wins new buyers at 8% ACoS")
    # A seller whose customer buys once is judged on the sale.
    report = _good()
    del next(c for c in report["claims"] if c["id"] == "C9")["new_buyers"]
    report["profile"]["purchase_cycle"] = {"value": "one_time", "claims": ["C2"]}
    assert "move M2 cuts spend" not in " ".join(getattr(publish(report), "problems", ()))


def test_a_forecast_leaves_out_the_launch_and_a_line_is_never_tacos_over_ad_share():
    report = _good()
    _ask_owner(report, "Any launches coming?", "We launched lamps; they run high.",
               {"kind": "launch", "terms": ["lamp"],
                "says": "Lamps are judged as a launch, on rank and sales, not ACoS."},
               "Lamps are a launch.", "We judge the new line on how it ranks.")
    _refused(report, "claim C5 forecasts the scale tiers", "(lamp)")
    report = _good()
    _slide(report, "S8")["exhibit"]["line"]["value"] = 33  # 9% TACoS over 27% ad share
    _refused(report, "its ACoS line (33%)", "never a line for one product or search")
