"""An Amazon PPC audit: the harness around the agents that do it.

The audit is not a list of checks. The crew investigates the account the way a
senior strategist would — the playbook (`skills/*.md`, handed to
every seat as skills) says how — and writes the result as a story of claims.
What lives here is what a harness must hold for that story to be trusted, each
one pure so the server, the founder and the tests ask the same questions:

* **What the data can support** (`CAPABILITIES`, `AREAS`, `coverage`): which
  kinds of question the connected source's tools can answer. A claim about an
  area the data cannot reach is refused, and every such area is reported as
  not covered by the platform itself — "if the MCP server does not give you the
  data, we don't do this section", held by code.
* **Where every number came from** (`check_report`): each claim cites
  evidence — a data pull the platform recorded (a receipt), the platform's own
  pull, the owner's answer, or (for context only) a published source — and the
  Amazon fields it used. Fields are checked against `amazon_ppc.fields`, an
  allowlist that fails closed: nothing typed into a platform is evidence.
* **What a recommendation must carry** (`MOVE_ACTIONS`): a move is an Amazon
  change with today's value, the new value, why that number, its week, its
  check-in and its stop rule — or it is not accepted. An Amazon change also
  carries them as data (`set`, `check`, `stop`), so the skills the platform
  ships (`amazon_ppc.skills`) can read the live value before writing, and
  check and undo the change on its day.
* **That somebody else checked it** (`check_review`): the audit stays a draft
  until a different seat publishes a review that passes the rubric and
  re-derives every load-bearing number.
* **The arithmetic** (`amazon_ppc.ppckit`): statistics, economics, bids, the scale
  forecast and its backtest, one file the sandbox gets verbatim.

The readable page and the workbook are rendered from the accepted report
(`outputs`), so they cannot say what it does not. So are the one-page story
and the presentation (`amazon_ppc.story`), from the report's `deck`: a fixed
spine of chapters whose slides the seller's `profile` picks, every slide one
claim and one exhibit naming the claims it comes from, in plain words
(`reading_grade`). What the owner told us binds every page (`directives`), the
findings he did not know lead (`tier`), and missing data changes the story
instead of being printed (`deck.gaps`).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import date
from importlib import resources

from amazon_ppc import fields as evidence
from amazon_ppc import playbook as PB
from amazon_ppc.ppckit import SCALE_TIERS, SHARE_DROP

#: The report the crew publishes, the review a different seat publishes, and
#: the readable pages the platform writes from the accepted report.
REPORT = "ppc-audit.json"
REVIEW = "ppc-audit-review.json"
REPORT_MD = "ppc-audit.md"
REPORT_WORKBOOK = "ppc-audit.xlsx"
REPORT_CHANGES = "ppc-changes.csv"
#: The skills that make the moves, and the moves they read, as data.
CHANGES_DATA = "ppc-changes.json"
SKILL_PAGES = ("ppc-skills-readme.md", "ppc-skill-apply.md", "ppc-skill-checkin.md",
               "ppc-skill-flip-test.md", "ppc-skill-listings.md")
#: The story on one page, and as a presentation.
STORY_PAGE = "ppc-story.html"
STORY_DECK = "ppc-presentation.html"
#: Written by the platform from the accepted report, never by the crew.
PLATFORM_PAGES = (REPORT_MD, REPORT_WORKBOOK, REPORT_CHANGES, STORY_PAGE,
                  STORY_DECK, CHANGES_DATA, *SKILL_PAGES)

__all__ = ["SCALE_TIERS"]


def outputs(report: dict, reviewed: bool = False) -> list[tuple[str, bytes]]:
    """Everything the owner receives, rendered from one checked report. Until a
    review passes, every page says it is a draft."""
    from amazon_ppc import skills, story, workbook

    return [(REPORT_MD, render(report, reviewed).encode("utf-8")),
            (STORY_PAGE, story.page(report, reviewed).encode("utf-8")),
            (STORY_DECK, story.presentation(report, reviewed).encode("utf-8")),
            (REPORT_WORKBOOK, workbook.build(report, reviewed)),
            (REPORT_CHANGES, workbook.change_sheet_csv(report).encode("utf-8")),
            *skills.bundle(report, reviewed)]


# ── what the data can answer ────────────────────────────────────────────────────


@dataclass(frozen=True)
class Capability:
    key: str
    label: str
    #: Matched against a tool's name.
    names: str
    #: Matched against a tool's description, when the name says nothing.
    description: str
    #: Whether a general query tool (one that reads any dataset the source
    #: holds) can answer it. AMC runs its own queries, and recommendations are
    #: Amazon's own call, so neither comes from a generic query.
    generic: bool = True


CAPABILITIES: tuple[Capability, ...] = (
    Capability("ad_performance", "Ad performance by campaign, ad group and ad type",
               r"get_stats|timeseries|campaign_report|ads?_performance|list_campaigns?|"
               r"get_campaigns?",
               r"\bacos\b|\broas\b|ad spend|advertising performance|campaign performance"),
    Capability("total_sales", "Total sales, organic included (for TACOS)",
               r"get_stats|sales_and_traffic|business_report|orders?_report",
               r"total sales|organic sales|sales and traffic|\btacos\b"),
    Capability("targeting", "Keyword and target performance with bids",
               r"keyword|target", r"\bkeywords?\b.*\bbid|\btargeting\b"),
    Capability("search_terms", "Search terms that triggered the ads",
               r"search_term|\bstr\b", r"search terms?\b"),
    Capability("placements", "Performance by placement",
               r"placement", r"\bplacements?\b"),
    Capability("campaign_settings", "Budgets, bidding strategies and multipliers",
               r"campaign|budget|bid", r"daily budget|bid(ding)? strateg|bid multiplier"),
    Capability("product_economics", "Amazon's referral and fulfilment fees",
               r"fee_preview|fees?_estimate|referral_fee|fba_fee|get_fees",
               r"referral fee|fba fee|fulfil?ment fee|fee preview|fees estimate"),
    Capability("catalog", "The catalog: what is sold, category, price, rating",
               r"catalog|listing|get_products?|organization_products|item",
               r"catalog|product details|listing|browse node|item attributes"),
    Capability("retail_health", "Buy box, ratings and listing state",
               r"listing|offer|competitive|buy_?box",
               r"buy.?box|featured offer|\bratings?\b|suppressed"),
    Capability("inventory", "Inventory, inbound and days of cover",
               r"inventory|restock|afn|stock",
               r"inventory|in stock|out of stock|restock|days of (supply|cover)"),
    Capability("returns", "Customer returns and return reasons",
               r"return", r"customer returns?|return reasons?|refunds?"),
    Capability("repeat_purchase", "Repeat customers (Brand Analytics)",
               r"repeat_purchase|repeatpurchase|customer_loyalty",
               r"repeat purchase|repeat customers?|customer loyalty"),
    Capability("subscribe_save", "Subscribe & Save subscriptions and retention",
               r"subscribe|snsp?|s_and_s",
               r"subscribe (&|and) save|subscriptions?\b"),
    Capability("competitors", "Competitors: who wins the searches, their price and rating",
               r"competitive|competitor|itemoffer|item_offer|searchcatalog|share_of_voice",
               r"competitor|competitive|share of voice|other sellers"),
    Capability("impression_share", "Top-of-search impression share",
               r"impression_share", r"impression share"),
    Capability("search_market", "Brand Analytics search query performance",
               r"sqp|brand_analytics|search_query_performance",
               r"search query performance|brand analytics|\bsqpr?\b|brand share|"
               r"market share"),
    Capability("keyword_recommendations", "Suggested keywords and bids",
               r"recommend", r"suggested bid|keyword recommendations?", generic=False),
    Capability("change_history", "The history of changes to bids, budgets, keywords and status",
               r"change_?history|changes?_log|(bid|budget|campaign|keyword)_history",
               r"change history|history of changes|changes made to (bids|budgets|campaigns)"),
    Capability("budget_usage", "Budget usage and what running out of budget missed",
               r"budget_usage|budget_recommend|missed_(sales|opportunit)|out_of_budget",
               r"budget usage|out of budget|missed (sales|opportunit)"),
    Capability("hourly", "Performance by hour",
               r"hour", r"hourly|by hour|marketing stream"),
    Capability("halo", "Purchased products (halo sales)",
               r"purchased_product|halo", r"purchased product|\bhalo\b|other.sku"),
    Capability("new_to_brand", "New-to-brand orders",
               r"new_to_brand|\bntb\b", r"new.to.brand"),
    Capability("dsp", "Amazon DSP campaigns",
               r"\bdsp\b|dsp_", r"\bdsp\b|demand.side|programmatic display"),
    Capability("amc", "Amazon Marketing Cloud queries",
               r"\bamc\b|amc_|marketing_cloud", r"amazon marketing cloud|\bamc\b",
               generic=False),
)
BY_CAPABILITY = {c.key: c for c in CAPABILITIES}

#: A tool that reads any dataset the source holds: a structured query, or a
#: librarian that picks the dataset itself. Either can answer every report-
#: backed question — whether the account HAS that report is what an empty
#: result says, and an empty result is an area not covered, said as such.
GENERIC_QUERY = re.compile(
    r"^(query_dataset|consult_data_librarian|run_query|execute_query|query|sql|run_sql)$")


def tool_capabilities(name: str, description: str | None = None) -> set[str]:
    """Which kinds of question one tool can answer, from its name and what it
    says it does. Deterministic and conservative: a tool that matches nothing
    answers nothing, and a write tool is never asked (the caller passes reads)."""
    lowered_name = (name or "").lower()
    if GENERIC_QUERY.match(lowered_name):
        return {c.key for c in CAPABILITIES if c.generic}
    words = (description or "").lower()
    found = set()
    for cap in CAPABILITIES:
        if re.search(cap.names, lowered_name) or (words and re.search(cap.description, words)):
            found.add(cap.key)
    return found


@dataclass(frozen=True)
class Area:
    """One part of an investigation, and the data it cannot be done without.
    Not a section the report must fill: a claim names the area it is about,
    and an area the data cannot reach is reported as not covered."""
    key: str
    title: str
    question: str
    needs: tuple[str, ...]
    helps: tuple[str, ...] = field(default_factory=tuple)


AREAS: tuple[Area, ...] = (
    Area("baseline", "Where the account stands",
         "What does advertising cost, what does it return, and is it growing the business?",
         ("ad_performance",), ("total_sales",)),
    Area("business", "What the business sells",
         "What is sold, to whom, at what price, and how concentrated is it?",
         ("catalog",), ("total_sales",)),
    Area("economics", "The ACoS and TACoS the account is judged by",
         "What ACoS and TACoS does each campaign job run at, beside the owner's target?",
         ("ad_performance",), ("total_sales", "repeat_purchase", "subscribe_save",
                               "new_to_brand")),
    Area("lifetime_value", "What a customer is worth after the first order",
         "How often do customers come back or subscribe, and what does that allow?",
         ("repeat_purchase",), ("subscribe_save", "new_to_brand")),
    Area("demand", "Where the market is searching and the brand's share",
         "On the searches that matter, how much does the brand see, click and buy?",
         ("search_market",)),
    Area("competitors", "Who wins the searches that matter",
         "Who beats the brand on its best queries, and can ads change that?",
         ("competitors",), ("search_market", "catalog")),
    Area("campaigns", "How the campaigns capture demand",
         "Structure, search terms, bids, placements, budgets and targeting.",
         ("ad_performance", "targeting"), ("search_terms", "placements",
                                           "campaign_settings", "impression_share", "hourly",
                                           "change_history", "budget_usage")),
    Area("incrementality", "Sales the ads create versus sales they take credit for",
         "How much spend defends sales the brand would get anyway?",
         ("search_terms",), ("search_market", "new_to_brand", "total_sales")),
    Area("inventory", "Whether the products can take more demand",
         "How many days of stock does each advertised product have?",
         ("inventory",)),
    Area("returns", "What comes back",
         "Which products are returned, why, and what that does to ACoS?",
         ("returns",)),
    Area("retail", "Buy box, ratings and listing health",
         "Can the advertised products convert the traffic they are sent?",
         ("retail_health",), ("catalog",)),
    Area("dsp", "Amazon DSP",
         "What does DSP spend buy, and is it new customers or sales already coming?",
         ("dsp",), ("new_to_brand", "amc")),
    Area("amc", "Paths to purchase (Amazon Marketing Cloud)",
         "How do shoppers reach a first purchase, and which ads bring new customers?",
         ("amc",)),
    Area("scale", "Where more money would go",
         "Where would $10k, $25k, $50k and $100k more a month sell the most at today's "
         "ACoS or TACoS?", ("ad_performance", "targeting"),
         ("search_terms", "impression_share", "search_market", "inventory")),
)
BY_AREA = {a.key: a for a in AREAS}


def available(area: Area, offered: set[str]) -> bool:
    return all(need in offered for need in area.needs)


def coverage(offered: set[str]) -> dict:
    """Which areas the connected data can reach, and which cannot, with the
    data each is missing — the platform's answer, never the crew's."""
    sections = []
    for a in AREAS:
        missing = [n for n in a.needs if n not in offered]
        sections.append({"key": a.key, "title": a.title, "available": not missing,
                         "missing": [BY_CAPABILITY[n].label for n in missing],
                         "thinner_without": [BY_CAPABILITY[h].label for h in a.helps
                                             if h not in offered]})
    scale = BY_AREA["scale"]
    scale_missing = [n for n in scale.needs if n not in offered]
    return {
        "capabilities": sorted(offered),
        "sections": sections,
        "scale": {"available": not scale_missing,
                  "missing": [BY_CAPABILITY[n].label for n in scale_missing]},
    }


def kit_source() -> str:
    """The kit, verbatim, as the sandbox receives it (`ppckit.py`)."""
    return resources.files("amazon_ppc").joinpath("ppckit.py").read_text(encoding="utf-8")


# ── the report ──────────────────────────────────────────────────────────────────


class ReportProblem(ValueError):
    """Every reason a report was refused, so one refusal says all of them."""

    def __init__(self, problems: list[str]):
        self.problems = problems
        super().__init__("; ".join(problems))


CLAIM_KINDS = ("fix", "opportunity", "risk", "works", "context", "forecast")
CONFIDENCE = ("high", "medium", "low")
JOBS = ("all", "defend", "acquire", "conquest", "launch")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
#: A claim worth this much a month must say how it was tested, and a reviewer
#: must re-derive it.
LOAD_BEARING_USD = 1000
#: Amazon changes a brand manager makes in the console or by bulk upload, and
#: the other moves an audit may recommend.
MOVE_ACTIONS = ("budget", "bid", "placement", "bidding_strategy", "keyword_add",
                "negative_add", "target_add", "pause", "campaign_create",
                "listing", "inventory", "price", "test", "other")
AMAZON_ACTIONS = MOVE_ACTIONS[:9]
#: Changes that set a value on something that exists: today's value is owed.
CHANGES_A_VALUE = ("budget", "bid", "placement", "bidding_strategy", "pause")
#: The one Amazon field each change writes (`set.field`). A skill reads it
#: live before writing and skips the move if it is not `set.from`.
SET_FIELD = {"budget": "daily_budget", "bid": "bid", "placement": "placement_adjustment",
             "bidding_strategy": "bidding_strategy", "pause": "state",
             "keyword_add": "bid", "target_add": "bid", "negative_add": "state",
             "campaign_create": "daily_budget"}
BIDDING_STRATEGIES = ("down_only", "up_and_down", "fixed")
#: What a check or a stop rule can measure, from Amazon's reports. Percent
#: metrics are written as percents (40 for 40%).
METRICS = ("spend_per_day", "ad_sales_per_day", "acos", "orders", "clicks", "cpc",
           "total_sales_per_day", "refund_rate", "units_per_session", "serving_hours")
PERCENT_METRICS = ("acos", "refund_rate", "units_per_session")
METRIC_OF = ("entity", "account", "advertised_asins")
OPS = ("<", "<=", ">", ">=")
#: What a stop rule does: put the field back to `set.from`, or pause the entity.
STOP_THEN = ("undo", "pause")
EVIDENCE_KINDS = ("receipt", "artifact", "owner", "source")
#: Platform artifacts an analyst may cite as evidence (the platform's own pull).
CITABLE_ARTIFACTS = ("ppc-data.json", "ppc-analysis.json")


def _number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _text(value, limit: int | None = None) -> bool:
    return isinstance(value, str) and bool(value.strip()) and \
        (limit is None or len(value) <= limit)


def _line(value, limit: int) -> bool:
    """Text a page prints inline: non-empty, within the limit, and one line of
    plain characters. A line break could forge a heading on the page, and a
    control character or half a surrogate pair cannot be written to a workbook
    or encoded at all."""
    return _text(value, limit) and not any(
        ord(ch) < 32 or 0x7F <= ord(ch) <= 0x9F or 0xD800 <= ord(ch) <= 0xDFFF
        or ord(ch) in (0x2028, 0x2029, 0xFFFE, 0xFFFF) for ch in value)


ONE_LINE = "one line of plain text: no line breaks or control characters"


def _ids(value) -> list[str]:
    return [v for v in value if isinstance(v, str)] if isinstance(value, list) else []


def load_bearing(report: dict) -> list[str]:
    """The claims a reviewer must re-derive: worth $1,000+ a month, in the
    answer (the top claims and the answer to the owner's worry), on the
    economics page, behind a scale tier, or behind a tactic called working or
    not working."""
    ids: list[str] = []
    for c in report.get("claims") or []:
        if _number(c.get("monthly_usd")) and abs(c["monthly_usd"]) >= LOAD_BEARING_USD:
            ids.append(c["id"])
    answer = report.get("answer") if isinstance(report.get("answer"), dict) else {}
    ids += _ids(answer.get("top"))
    if isinstance(answer.get("worry"), dict):
        ids += _ids(answer["worry"].get("claims"))
    ids += _ids((report.get("economics") or {}).get("claims"))
    pb = report.get("playbook") if isinstance(report.get("playbook"), dict) else {}
    for t in pb.get("tactics") or [] if isinstance(pb.get("tactics"), list) else []:
        if isinstance(t, dict) and t.get("verdict") in ("working", "not_working"):
            ids += _ids(t.get("claims"))
    for t in report.get("tiers") or []:
        if isinstance(t, dict) and isinstance(t.get("forecast_claim"), str):
            ids.append(t["forecast_claim"])
    known = {c.get("id") for c in report.get("claims") or [] if isinstance(c, dict)}
    seen, out = set(), []
    for i in ids:
        if i in known and i not in seen:
            seen.add(i)
            out.append(i)
    return out


def check_report(raw: bytes | str, offered: set[str], *, receipts=None,
                 artifacts: set[str] | None = None, today: date | None = None) -> dict:
    """The report, parsed, or every reason it cannot be accepted.

    Checked is what a careless, over-eager or invented report gets wrong —
    never whether a claim is wise, which is the reviewer's and the owner's:

    * every claim cites evidence that exists — a recorded data pull (looked up
      with `receipts(id)` → {"fields": set} or None), a platform artifact, the
      owner's answer, or, for context only, a published source — and every
      field it cites is Amazon's and was in that pull;
    * a claim about an area the connected data cannot reach is refused;
    * a claim worth $1,000+ a month says how it was tested;
    * every move is an executable change: entity, values, why, week, check-in,
      stop rule, and the claims that justify it;
    * the four tiers are answered with ranges that hold together, from moves
      that exist and a forecast claim that was tested;
    * the playbook is read: every tactic the data can reach has a verdict that
      rests on claims, and the strategy named is one a tactic in use serves.
    """
    try:
        report = json.loads(raw)
    except (TypeError, ValueError) as exc:
        raise ReportProblem([f"{REPORT} is not valid JSON ({exc})"]) from None
    if not isinstance(report, dict):
        raise ReportProblem([f"{REPORT} must be one JSON object"])
    problems: list[str] = []
    today = today or date.today()

    w = report.get("window")
    if not (isinstance(w, dict) and DATE.match(str(w.get("start", "")))
            and DATE.match(str(w.get("end", "")))):
        problems.append('window is required as {"start": "YYYY-MM-DD", "end": "YYYY-MM-DD"}')
    elif not (w["start"] < w["end"] <= today.isoformat()):
        problems.append("window must start before it ends, and end no later than today")
    if report.get("account_type") not in ("seller", "vendor"):
        problems.append('account_type is required: "seller" or "vendor" (it sets the '
                        "attribution window every recent number depends on)")

    claims = report.get("claims")
    if not isinstance(claims, list) or not claims:
        problems.append("claims is required: the findings, each with its evidence")
        claims = []
    by_id: dict[str, dict] = {}
    for i, c in enumerate(claims):
        where = f"claims[{i}]"
        if not isinstance(c, dict) or not _text(c.get("id"), 16):
            problems.append(f"{where}.id is required (e.g. \"C1\")")
            continue
        if c["id"] in by_id:
            problems.append(f"claim {c['id']} appears twice")
            continue
        by_id[c["id"]] = c
        problems += _check_claim(c, offered, receipts, artifacts or set(), report)

    def refs(ids, where: str) -> None:
        for ref in _ids(ids):
            if ref not in by_id:
                problems.append(f"{where} names claim {ref!r}, which is not in claims")

    answer = report.get("answer")
    if not isinstance(answer, dict) or not _text(answer.get("headline"), 400):
        problems.append("answer.headline is required (≤400 chars): what the owner should "
                        "take away, in one or two sentences")
    else:
        top = _ids(answer.get("top"))
        if not 1 <= len(top) <= 3:
            problems.append("answer.top names the one to three claims worth the most")
        refs(top, "answer.top")
        if not _text(answer.get("scale"), 400):
            problems.append("answer.scale is required: the scale answer in one line")
        problems += _check_worry(answer.get("worry"), report.get("owner_inputs"), by_id)

    business = report.get("business")
    if not isinstance(business, dict) or not _text(business.get("portrait"), 1500):
        problems.append("business.portrait is required (≤1500 chars): what is sold, to "
                        "whom, at what price, consumable or durable, concentration, stage")
    else:
        refs(business.get("claims"), "business.claims")

    problems += _check_economics(report.get("economics"), refs)

    chapters = report.get("chapters")
    if not isinstance(chapters, list) or not chapters:
        problems.append("chapters is required: the story, each with a takeaway and its claims")
        chapters = []
    for i, ch in enumerate(chapters):
        where = f"chapters[{i}]"
        if not isinstance(ch, dict) or not _text(ch.get("title"), 120) or \
                not _text(ch.get("takeaway"), 300):
            problems.append(f"{where} needs a title (≤120) and a takeaway (≤300): no "
                            "chapter without a takeaway")
            continue
        if not _ids(ch.get("claims")):
            problems.append(f"{where} ({ch['title']}) names no claims")
        refs(ch.get("claims"), where)

    moves = report.get("moves") or []
    move_ids: dict[str, dict] = {}
    if not isinstance(moves, list):
        problems.append("moves must be a list")
        moves = []
    for i, m in enumerate(moves):
        if not isinstance(m, dict) or not _text(m.get("id"), 16):
            problems.append(f"moves[{i}].id is required (e.g. \"M1\")")
            continue
        if m["id"] in move_ids:
            problems.append(f"move {m['id']} appears twice")
            continue
        move_ids[m["id"]] = m
        problems += _check_move(m)
        refs(m.get("claims"), f"move {m['id']}.claims")
    for c in by_id.values():
        if c.get("kind") in ("fix", "opportunity") and _number(c.get("monthly_usd")) \
                and abs(c["monthly_usd"]) >= LOAD_BEARING_USD \
                and not any(c["id"] in _ids(m.get("claims")) for m in move_ids.values()):
            problems.append(f"claim {c['id']} is worth ${abs(c['monthly_usd']):,.0f} a month "
                            "and no move acts on it: say what to change, or it is not a "
                            "recommendation")

    problems += _check_tiers(report.get("tiers"), move_ids, by_id, offered)
    told = report.get("owner_inputs") if isinstance(report.get("owner_inputs"), list) else []
    worry = (answer or {}).get("worry") if isinstance(answer, dict) else None
    problems += _check_profile(report.get("profile"), by_id, len(told))
    problems += _check_directives(report.get("directives"), told,
                                  worry.get("owner") if isinstance(worry, dict) else None)
    problems += _check_deck(report.get("deck"), report, by_id)
    problems += _check_value(report, by_id)
    # The one page used to be written as `story`. A report may still carry
    # one; it is held to its old rules, and the pages draw from the deck.
    if report.get("story") is not None:
        problems += _check_story(report.get("story"), by_id)
    problems += _check_deck_words(report)
    problems += _check_owner(report, by_id)
    problems += _check_playbook(report.get("playbook"), by_id, offered,
                                len(report.get("owner_inputs") or [])
                                if isinstance(report.get("owner_inputs"), list) else 0)

    for key in ("leave_alone",):
        for i, x in enumerate(report.get(key) or []):
            if not isinstance(x, dict) or not _text(x.get("what")) or not _text(x.get("checked")):
                problems.append(f"{key}[{i}] needs what and checked (what was looked at)")
            else:
                refs(x.get("claims"), f"{key}[{i}]")
    for i, x in enumerate(report.get("assumptions") or []):
        if not isinstance(x, dict) or not _text(x.get("what")) or not _text(x.get("why")):
            problems.append(f"assumptions[{i}] needs what and why")
    for i, x in enumerate(report.get("owner_inputs") or []):
        if not isinstance(x, dict) or not _text(x.get("question")) or not _text(x.get("answer")):
            problems.append(f"owner_inputs[{i}] needs the question asked and his answer")
    for i, x in enumerate(report.get("not_covered") or []):
        if not isinstance(x, dict) or not _text(x.get("area")) or not _text(x.get("why")):
            problems.append(f"not_covered[{i}] needs area and why")

    if problems:
        raise ReportProblem(problems)

    # The platform's own word on what the data could not reach.
    named = {str(x.get("area")) for x in report.get("not_covered") or []}
    for a in AREAS:
        if not available(a, offered) and a.key not in named:
            report.setdefault("not_covered", []).append({
                "area": a.key, "title": a.title,
                "why": "the connected data source offers no "
                       + ", ".join(BY_CAPABILITY[n].label.lower() for n in a.needs
                                   if n not in offered),
                "would_answer": ", ".join(BY_CAPABILITY[n].label for n in a.needs
                                          if n not in offered),
                "by": "platform"})
    # And on the tactics it could not show: each is said, never left out.
    # A tactic the data cannot reach is the platform's to say, in its words:
    # whatever a seat wrote for one is replaced, and no seat entry may carry
    # the platform's mark.
    kept = []
    for t in report["playbook"]["tactics"]:
        if PB.reachable(PB.BY_TACTIC[t["id"]], offered):
            t.pop("by", None)
            kept.append(t)
    kept += [{"id": t.key, "verdict": "not_assessed", "why": _unreachable(t, offered),
              "by": "platform"} for t in PB.TACTICS if not PB.reachable(t, offered)]
    report["playbook"]["tactics"] = kept
    report["load_bearing"] = load_bearing(report)
    return report


def _check_claim(c: dict, offered: set[str], receipts, artifacts: set[str],
                 report: dict) -> list[str]:
    out: list[str] = []
    where = f"claim {c['id']}"
    if c.get("kind") not in CLAIM_KINDS:
        out.append(f"{where}.kind is one of {', '.join(CLAIM_KINDS)}")
    if not _text(c.get("statement"), 500):
        out.append(f"{where}.statement is required (≤500 chars), in plain English with "
                   "the number beside the claim")
    if c.get("confidence") not in CONFIDENCE:
        out.append(f"{where}.confidence is high, medium or low")
    area = c.get("area")
    if area not in BY_AREA:
        out.append(f"{where}.area is one of {', '.join(BY_AREA)}")
    elif not available(BY_AREA[area], offered) and c.get("kind") != "context":
        missing = ", ".join(BY_CAPABILITY[n].label.lower() for n in BY_AREA[area].needs
                            if n not in offered)
        out.append(f"{where} is about {area}, which the connected data cannot reach "
                   f"(no {missing}); it goes in not_covered, not in a claim")
    if c.get("monthly_usd") is not None and not _number(c.get("monthly_usd")):
        out.append(f"{where}.monthly_usd is a number of dollars a month, or null")
    if c.get("sample") is not None and not (
            isinstance(c["sample"], dict)
            and all(_number(c["sample"].get(k)) and c["sample"][k] >= 0
                    for k in ("days", "clicks"))
            and c["sample"].get("earlier_period") in (True, False, None)):
        out.append(f"{where}.sample is {{days, clicks, orders, earlier_period: true|false}}: "
                   "how long and on how much traffic the claim was observed")
    owner_count = len(report.get("owner_inputs") or [])
    ev = c.get("evidence")
    if not isinstance(ev, list) or not ev:
        out.append(f"{where}.evidence is required: where its numbers came from")
        ev = []
    data_backed = False
    for j, e in enumerate(ev):
        w = f"{where}.evidence[{j}]"
        if not isinstance(e, dict):
            out.append(f"{w} must be an object")
            continue
        kinds = [k for k in EVIDENCE_KINDS if e.get(k) not in (None, "")]
        if len(kinds) != 1:
            out.append(f"{w} names exactly one of receipt, artifact, owner or source")
            continue
        kind = kinds[0]
        if kind in ("receipt", "artifact"):
            data_backed = True
            out += evidence.refusals(e.get("fields"), w)
            if kind == "receipt":
                found = receipts(str(e["receipt"])) if receipts else None
                if found is None:
                    out.append(f"{w} cites receipt {e['receipt']!r}, which is not a data "
                               "pull recorded for this project: cite the receipt data_fetch "
                               "returned")
                elif found.get("fields") is None:
                    # The platform could not tell which fields this pull
                    # returned (a vendor that answers in prose, say). It proves
                    # a read happened; it backs no field. This was the hole a
                    # review of the first version found: an empty field list
                    # let every field through.
                    if e.get("fields"):
                        out.append(f"{w} cites fields of receipt {e['receipt']}, whose "
                                   "fields the platform could not read: cite ppc-data.json, "
                                   "or a pull whose fields it recorded")
                else:
                    pulled = {evidence.normalise(f) for f in found["fields"]}
                    absent = [f for f in e.get("fields") or [] if isinstance(f, str)
                              and evidence.classify(f) == "amazon"
                              and evidence.normalise(f) not in pulled]
                    if absent:
                        out.append(f"{w} cites {', '.join(map(repr, absent))}, which "
                                   f"receipt {e['receipt']} did not contain")
            elif e["artifact"] not in CITABLE_ARTIFACTS or e["artifact"] not in artifacts:
                out.append(f"{w} cites {e['artifact']!r}, which is not a platform pull of "
                           "this project")
        elif kind == "owner":
            idx = e["owner"]
            if not (isinstance(idx, int) and not isinstance(idx, bool)
                    and 0 <= idx < owner_count):
                out.append(f"{w}.owner is the index of the owner_inputs answer it rests on")
        elif kind == "source" and c.get("kind") != "context":
            out.append(f"{w} cites a published source; only a context claim may rest on "
                       "one — a finding about this account rests on its data")
    if c.get("kind") not in ("context", "works") and ev and not data_backed and \
            not any(isinstance(e, dict) and e.get("owner") is not None for e in ev):
        out.append(f"{where} rests on no data: cite the receipt or platform pull its "
                   "numbers came from")
    if c.get("kind") in ("fix", "opportunity", "risk", "forecast") and \
            (_number(c.get("monthly_usd")) and abs(c["monthly_usd"]) >= LOAD_BEARING_USD
             or c.get("kind") == "forecast"):
        t = c.get("test")
        if not (isinstance(t, dict) and _text(t.get("method")) and _text(t.get("result"))):
            out.append(f"{where} is load-bearing: test is required as {{\"method\", "
                       "\"result\"}} — what was done to try to prove it wrong (sample "
                       "size, recent vs prior, confounders, backtest) and what came out")
    return out


def _check_economics(econ, refs) -> list[str]:
    out: list[str] = []
    if not isinstance(econ, dict):
        return ["economics is required: the ACoS each campaign job runs at today, beside the "
                "target it is judged by (bands, basis, claims)"]
    bands = econ.get("bands")
    if not isinstance(bands, list) or not bands:
        out.append("economics.bands is required: [{job, today_acos, target_acos, basis}]")
        bands = []
    for i, b in enumerate(bands):
        w = f"economics.bands[{i}]"
        if not isinstance(b, dict) or b.get("job") not in JOBS:
            out.append(f"{w}.job is one of {', '.join(JOBS)}")
            continue
        if not _number(b.get("today_acos")):
            out.append(f"{w}.today_acos is today's ACoS for that job (percent)")
        target = b.get("target_acos")
        if not (_number(target) or (isinstance(target, list) and len(target) == 2
                                    and all(_number(x) for x in target))):
            out.append(f"{w}.target_acos is a percent or a [low, high] range: the owner's own "
                       "target (with owner), or with none the range this job has run at or "
                       "the ACoS a buyer's 12 months of sales supports. Never one derived "
                       "from fees or product cost: this is an advertising audit, not a P&L")
        if not _text(b.get("basis"), 600):
            out.append(f"{w}.basis says how it was derived (≤600 chars)")
    refs(econ.get("claims"), "economics.claims")
    if not _ids(econ.get("claims")):
        out.append("economics.claims names the claims the bands rest on")
    return out


def _check_move(m: dict) -> list[str]:
    out: list[str] = []
    where = f"move {m['id']}"
    action = m.get("action")
    if action not in MOVE_ACTIONS:
        return [f"{where}.action is one of {', '.join(MOVE_ACTIONS)}"]
    entity = m.get("entity")
    if action in AMAZON_ACTIONS:
        if not isinstance(entity, dict) or not _text(entity.get("name")) or \
                not _text(entity.get("type")):
            out.append(f"{where}.entity needs type and name (and Amazon IDs where the data "
                       "has them) so someone can find it")
        if action in CHANGES_A_VALUE and m.get("today") in (None, ""):
            out.append(f"{where}.today is required: the value it has now")
        if action != "pause" and m.get("change_to") in (None, ""):
            out.append(f"{where}.change_to is required: the value to set")
    elif not _text(m.get("what")) and not (isinstance(entity, dict) and _text(entity.get("name"))):
        out.append(f"{where} says what to do (what, or an entity)")
    if not _text(m.get("why"), 600):
        out.append(f"{where}.why is required (≤600): why this number")
    if not (isinstance(m.get("week"), int) and not isinstance(m.get("week"), bool)
            and 1 <= m["week"] <= 12):
        out.append(f"{where}.week is the rollout week, 1-12")
    chk = m.get("check")
    if not (isinstance(chk, dict) and isinstance(chk.get("day"), int)
            and _text(chk.get("expect"))):
        out.append(f"{where}.check is required as {{\"day\", \"expect\"}}: when to look and "
                   "what result to expect")
    if not _text(m.get("stop_rule")):
        out.append(f"{where}.stop_rule is required: what result turns it off")
    out += _check_structured(m, where, action)
    if not _ids(m.get("claims")):
        out.append(f"{where}.claims names the claims that justify it")
    exp = m.get("expected_monthly")
    if exp is not None and not (isinstance(exp, dict) and all(
            _number(exp.get(k)) for k in ("spend", "sales") if k in exp)):
        out.append(f"{where}.expected_monthly is {{\"spend\", \"sales\"}} in dollars a month")
    tier = m.get("tier")
    if tier is not None and tier not in (0, *SCALE_TIERS):
        out.append(f"{where}.tier is 0 (do now, whatever the budget) or one of "
                   f"{', '.join(str(t) for t in SCALE_TIERS)}")
    return out


def _measure(rule, where: str, name: str, *, then: bool) -> list[str]:
    """A check or stop rule a skill can evaluate: metric, comparison, value."""
    shape = ('{"metric", "op", "value", "then": undo|pause}' if then
             else '{"day", "expect", "metric", "op", "value"}')
    if not isinstance(rule, dict):
        return [f"{where}.{name} is required as {shape}, so a skill can test it on its day"]
    out = []
    if rule.get("metric") not in METRICS:
        out.append(f"{where}.{name}.metric is one of {', '.join(METRICS)} (percents as "
                   "40 for 40%)")
    if rule.get("op") not in OPS:
        out.append(f"{where}.{name}.op is one of {' '.join(OPS)}")
    if not _number(rule.get("value")):
        out.append(f"{where}.{name}.value is the number the metric is compared with")
    if rule.get("of", "entity") not in METRIC_OF:
        out.append(f"{where}.{name}.of is {', '.join(METRIC_OF)}: whose metric it is")
    for k in ("min_clicks", "min_orders", "day"):
        v = rule.get(k)
        if v is not None and not (isinstance(v, int) and not isinstance(v, bool) and v >= 0):
            out.append(f"{where}.{name}.{k} is a whole number when given")
    if then and rule.get("then") not in STOP_THEN:
        out.append(f"{where}.{name}.then is undo (set the field back to set.from) or "
                   "pause (pause the entity)")
    return out


def _check_set(m: dict, where: str, action: str) -> list[str]:
    st = m.get("set")
    field = SET_FIELD.get(action)
    creates = action not in CHANGES_A_VALUE
    if not isinstance(st, dict):
        return [f"{where}.set is required as {{\"field\": \"{field}\", \"from\", \"to\"}}: "
                "the value a skill reads before writing, and the value it writes"]
    if st.get("field") != field:
        return [f"{where}.set.field is {field} for a {action} move"]
    old, new, out = st.get("from"), st.get("to"), []
    if creates and old is not None:
        out.append(f"{where}.set.from is null: a {action} creates something new")
    if not creates and old is None:
        out.append(f"{where}.set.from is the value it has now, as Amazon records it")
    if field == "state":
        if new not in (("enabled",) if creates else ("paused",)) or \
                (not creates and old != "enabled"):
            out.append(f"{where}.set goes " + ("to enabled" if creates else
                                               "from enabled to paused"))
    elif field == "bidding_strategy":
        if old not in BIDDING_STRATEGIES or new not in BIDDING_STRATEGIES:
            out.append(f"{where}.set.from and set.to are {', '.join(BIDDING_STRATEGIES)}")
    else:
        top = 900 if field == "placement_adjustment" else None
        low = 0 if field == "placement_adjustment" else 0.02
        for k, v in (("to", new),) + ((("from", old),) if not creates else ()):
            if not _number(v) or v < low or (top is not None and v > top):
                rng = f"{low}-{top}" if top is not None else f"at least {low}"
                out.append(f"{where}.set.{k} is a number, {rng} ({field} in dollars, or "
                           "percent for a placement)")
    if not creates and old == new and not out:
        out.append(f"{where}.set.to is the same as set.from: that is no change")
    return out


def _check_structured(m: dict, where: str, action: str) -> list[str]:
    """An Amazon change carries what a skill needs to make it safely: the field,
    the value today and the value to write, and its check and stop rule as data.
    Other moves may carry check and stop too; a test that switches campaigns
    off and on carries its schedule."""
    out: list[str] = []
    if action in SET_FIELD:
        out += _check_set(m, where, action)
    if action in AMAZON_ACTIONS:
        out += _measure(m.get("check"), where, "check", then=False)
        out += _measure(m.get("stop"), where, "stop", then=True)
    else:
        if isinstance(m.get("check"), dict) and "metric" in m["check"]:
            out += _measure(m["check"], where, "check", then=False)
        if m.get("stop") is not None:
            out += _measure(m["stop"], where, "stop", then=True)
    if action == "test" and m.get("set") is not None:
        st, sched = m["set"], m.get("schedule")
        if not (isinstance(st, dict) and st.get("field") == "state"
                and st.get("from") == "enabled" and st.get("to") == "paused"):
            out.append(f"{where}.set on a test is {{\"field\": \"state\", \"from\": \"enabled\", "
                       "\"to\": \"paused\"}: the entity it switches off")
        weeks = sched.get("off_weeks") if isinstance(sched, dict) else None
        if not (isinstance(weeks, list) and weeks and all(
                isinstance(w, int) and not isinstance(w, bool) and 1 <= w <= 26 for w in weeks)
                and len(set(weeks)) == len(weeks)):
            out.append(f"{where}.schedule.off_weeks is required for a test that switches it "
                       "off: the rollout weeks (1-26) it is paused; it is on in the others")
    return out


# ── the story: the one page and the presentation ────────────────────────────────

#: The highest reading grade (Flesch-Kincaid) the story may read at, and the
#: longest sentence it may hold. The owner reads it in a minute.
STORY_GRADE = 10
STORY_SENTENCE_WORDS = 20
#: No one sentence of six words or more may read harder than this: a plain
#: average must not hide a line of jargon.
STORY_SENTENCE_GRADE = 14
STORY_ICONS = ("lamp", "swap", "target", "cut", "flask", "flag", "box", "down", "up", "coin",
               "shield", "tag", "star", "alert", "clock", "doc", "check", "question")
STORY_TONES = ("bad", "good", "base", "muted", "dark")
CHART_KINDS = ("bars", "split", "scale")
#: (field, limit) for each part of the story; every part that states a number
#: names the claims it comes from.
_STORY_PARTS = {
    "numbers": ((2, 4), (("label", 18), ("now", 10)), (("was", 24), ("change", 12)), True),
    "points": ((1, 4), (("title", 60), ("sub", 160)), (("note", 90), ("big", 10),
                                                         ("big_text", 120)), True),
    "leaks": ((0, 3), (("name", 20), ("big", 10), ("text", 130)), (("unit", 12),
                                                                  ("cost", 50)), True),
    "keep": ((0, 4), (("big", 12), ("text", 70)), (), True),
    "callouts": ((0, 2), (("big", 14), ("text", 110)), (), True),
    "plan": ((3, 3), (("when", 12), ("title", 24), ("text", 90)), (), False),
    "asks": ((0, 3), (("question", 70), ("why", 90)), (), False),
}


def _syllables(word: str) -> int:
    w = re.sub(r"[^a-z]", "", word.lower())
    if not w:
        return 0
    if len(w) <= 3:
        return 1
    w = re.sub(r"(?:[^laeiouy]es|ed|[^laeiouy]e)$", "", w)
    w = re.sub(r"^y", "", w)
    return max(1, len(re.findall(r"[aeiouy]{1,2}", w)))


def reading_grade(texts: list[str]) -> tuple[float, str | None]:
    """The Flesch-Kincaid grade of a set of short texts, each its own sentence
    at least, and the longest sentence when it runs past the limit."""
    sentences = [s for t in texts for s in re.split(r"(?<=[.?!])\s+", t.strip())
                 if re.search(r"[A-Za-z]{2}", s)]
    words = [w for s in sentences for w in re.findall(r"[A-Za-z][A-Za-z'’]*", s)]
    if not sentences or not words:
        return 0.0, None
    grade = 0.39 * len(words) / len(sentences) + \
        11.8 * sum(map(_syllables, words)) / len(words) - 15.59
    longest = max(sentences, key=lambda s: len(re.findall(r"[A-Za-z][A-Za-z'’]*", s)))
    too_long = longest if len(re.findall(r"[A-Za-z][A-Za-z'’]*", longest)) > \
        STORY_SENTENCE_WORDS else None
    return round(grade, 1), too_long


def _check_chart(chart, where: str) -> list[str]:
    if chart is None:
        return []
    if not isinstance(chart, dict) or chart.get("kind") not in CHART_KINDS:
        return [f"{where}.kind is one of {', '.join(CHART_KINDS)}"]
    out = []
    if not _line(chart.get("title"), 60):
        out.append(f"{where}.title is required (≤60 chars): what the chart shows")
    rows = chart.get("rows")
    lo, hi = (2, 3) if chart["kind"] == "split" else (1, 4) if chart["kind"] == "scale" \
        else (2, 5)
    if not isinstance(rows, list) or not lo <= len(rows) <= hi:
        return out + [f"{where}.rows holds {lo}-{hi} rows of {{label, value, shown, tone}}"]
    for i, r in enumerate(rows):
        w = f"{where}.rows[{i}]"
        if not isinstance(r, dict) or not _line(r.get("label"), 28) or not _number(r.get("value")):
            out.append(f"{w} needs a label (≤28) and a number value")
            continue
        if r["value"] < 0 or (chart["kind"] == "scale" and r["value"] > 200):
            out.append(f"{w}.value is 0 or more (a scale is in percent, to 200)")
        if r.get("shown") is not None and not _line(r["shown"], 16):
            out.append(f"{w}.shown is how the value is printed (≤16 chars)")
        if r.get("note") is not None and not _line(r["note"], 24):
            out.append(f"{w}.note is ≤24 chars")
        if r.get("tone", "base") not in STORY_TONES:
            out.append(f"{w}.tone is one of {', '.join(STORY_TONES)}")
    if chart["kind"] == "scale":
        line = chart.get("line")
        if not (isinstance(line, dict) and _line(line.get("label"), 28)
                and _number(line.get("value")) and 0 < line["value"] <= 200):
            out.append(f"{where}.line is {{label, value}}: the target the points are read "
                       "against, in percent")
    return out


def _check_story(story, claims: dict) -> list[str]:
    """The one page and the presentation, in the owner's words: short parts,
    each that states a number naming the claims it comes from, at a reading
    grade of 10 or under. Whether each part says only what its claims show is
    the reviewer's (R10)."""
    if not isinstance(story, dict):
        return ["story is required: the one-page story and the presentation, in short "
                "plain words (skill ppc-story): {headline, lede, numbers, points, leaks, "
                "keep, plan, callouts, asks}"]
    out: list[str] = []
    texts: list[str] = []

    def line(value, limit, where, required=True):
        if value is None and not required:
            return
        if not _line(value, limit):
            out.append(f"story.{where} is {'required, ' if required else ''}≤{limit} chars; "
                       f"{ONE_LINE}")
        else:
            texts.append(value)

    def cited(part, where):
        ids = _ids(part.get("claims"))
        if not ids:
            out.append(f"story.{where}.claims names the claims its numbers come from")
        for ref in ids:
            if ref not in claims:
                out.append(f"story.{where} names claim {ref!r}, which is not in claims")

    line(story.get("headline"), 60, "headline")
    if isinstance(story.get("headline"), str) and \
            len(story["headline"].split()) > 9:
        out.append("story.headline is 9 words or fewer")
    accent = story.get("accent")
    if accent is not None and not (_line(accent, 30) and isinstance(story.get("headline"), str)
                                   and accent in story["headline"]):
        out.append("story.accent is a word or two of the headline, as it is written there")
    line(story.get("lede"), 160, "lede")
    for key, ((lo, hi), need, may, cites) in _STORY_PARTS.items():
        parts = story.get(key, [])
        if not isinstance(parts, list) or not lo <= len(parts) <= hi:
            out.append(f"story.{key} holds {lo}-{hi} parts" if lo != hi else
                       f"story.{key} holds {lo} parts")
            continue
        for i, part in enumerate(parts):
            where = f"{key}[{i}]"
            if not isinstance(part, dict):
                out.append(f"story.{where} is an object")
                continue
            for name, limit in need:
                line(part.get(name), limit, f"{where}.{name}")
            for name, limit in may:
                line(part.get(name), limit, f"{where}.{name}", required=False)
            if cites:
                cited(part, where)
            if part.get("icon") is not None and part["icon"] not in STORY_ICONS:
                out.append(f"story.{where}.icon is one of {', '.join(STORY_ICONS)}")
            for c in ("chart", "chart2"):
                out += _check_chart(part.get(c), f"story.{where}.{c}")
            if key == "numbers" and part.get("better") not in (True, False, None):
                out.append(f"story.{where}.better is true (good news), false or null")
            if key == "callouts" and part.get("tone", "good") not in ("good", "warn"):
                out.append(f"story.{where}.tone is good or warn")
            if key == "plan":
                items = part.get("items", [])
                if not isinstance(items, list) or len(items) > 3:
                    out.append(f"story.{where}.items holds up to 3 short lines")
                else:
                    for j, it in enumerate(items):
                        line(it, 30, f"{where}.items[{j}]")
    # The answer to the owner's worry is shown only beside the worry itself
    # (answer.worry); without one it is left off the pages, not refused.
    worry = story.get("worry")
    if worry is not None:
        if not isinstance(worry, dict):
            out.append("story.worry is {answer, why, chart, claims}")
        else:
            line(worry.get("answer"), 40, "worry.answer")
            line(worry.get("why"), 140, "worry.why")
            cited(worry, "worry")
            out += _check_chart(worry.get("chart"), "story.worry.chart")
    grade, long = reading_grade(texts)
    for text in texts:
        for sentence in re.split(r"(?<=[.?!])\s+", text.strip()):
            if len(re.findall(r"[A-Za-z][A-Za-z'’]*", sentence)) >= 6 and \
                    reading_grade([sentence])[0] > STORY_SENTENCE_GRADE:
                out.append(f"story: \"{sentence[:120]}\" is too hard to read (grade "
                           f"{reading_grade([sentence])[0]}). Say it in short, common words")
    if grade > STORY_GRADE:
        out.append(f"story reads at grade {grade}; keep it at {STORY_GRADE} or under: short "
                   "sentences and short, common words")
    if long:
        out.append(f"story has a sentence over {STORY_SENTENCE_WORDS} words: "
                   f"\"{long[:120]}\". Split it")
    return out


# ── the seller and the owner: what picks the slides, and what binds them ────────

#: How this seller makes money. The profile picks which slides the deck holds
#: and what each says: a rug seller and a vitamin brand get different decks.
PROFILE_DIMS = {
    "purchase_cycle": ("replenishment", "occasional", "one_time"),
    "consideration": ("impulse", "considered"),
    "catalogue": ("focused", "broad", "long_tail"),
    "fulfilment": ("fba", "mfn", "mixed"),
    "lifecycle": ("launch", "growth", "mature", "declining"),
    "seasonality": ("none", "moderate", "strong"),
}
#: Dimensions whose value is a list of one or two (a mature line beside a launch).
PROFILE_MULTI = ("lifecycle",)

#: What an owner's answer can bind. Each is checked, never only noted.
DIRECTIVE_KINDS = ("target", "avoid", "launch", "fact", "goal", "note")
GOALS = ("growth", "profit", "rank", "exit", "other")
AVOID_TOPICS = ("product_cost", "words")
#: Words of a profit-and-loss account. No page says them, whoever the owner is:
#: this is an advertising audit, and its measures of efficiency are ACoS and
#: TACoS (or ROAS), never what is left after fees, shipping and product cost.
PRODUCT_COST_TERMS = ("product cost", "landed cost", "unit cost", "cost of goods", "cogs",
                      "margin", "break-even", "breakeven", "break even", "contribution",
                      "profit per", "net profit", "afford", "can carry", "can pay for a sale",
                      "after fees", "after amazon's fees", "after amazon fees", "referral fee",
                      "fulfilment fee", "fulfillment fee", "fba fee", "shipping cost")
#: The kinds of claim that say where the account can grow.
GROWTH_KINDS = ("opportunity", "forecast")
#: Words a deck for a one-time purchase cannot use: there is no repeat to sell.
REPEAT_TERMS = ("subscribe & save", "subscribe and save", "subscription", "subscriber",
                "lifetime value", "ltv", "reorder")
#: What a slide never says. Missing data changes the story; it is never printed.
GAP_PHRASES = ("not enough data", "insufficient data", "no data", "data not available",
               "data is not available", "data unavailable", "n/a", "#div/0",
               "not applicable", "could not be determined", "cannot be determined",
               "too little data", "data was missing", "missing data")
#: Words from inside the crew that mean nothing to the owner.
JARGON = ("basket number", "dead rows", "asin-form", "grain", "load-bearing", "load bearing",
          "receipt", "ppc-data", "ppc-analysis", "monthly_usd", "owner_inputs", "not_covered",
          "re-derive", "rederive", "falsifier")
#: Crew words that are also ordinary product words count only as the crew
#: uses them: "at the campaign grain", "has a receipt", never "wood grain".
JARGON_AS_USED = {
    "grain": re.compile(
        r"\b(?:at|by|per|to) (?:the |a |an )?(?:[a-z-]+ )?grain\b|\bgrain of\b"
        r"|\b(?:row|day|daily|weekly|hourly|campaign|keyword|asin|sku|term|target)[- ]grain\b"),
    "receipt": re.compile(
        r"\b(?:has|have|had|with|without|cites?|its|their|every|each|a|the|per|no|data) "
        r"receipts?\b(?! (?:book|paper|printer|roll|holder|pad|box|organi[sz]er|scanner))"),
}
CONTRAST = re.compile(r"\b(?:it|this)(?:['’]s| is) not\b[^.;]{0,60}?[,;—–-]\s*"
                      r"(?:it|this)(?:['’]s| is)\b", re.IGNORECASE)


def _mentions(text: str, term: str) -> bool:
    """Whether a word or phrase appears as words, with its plural and common
    endings: 'margin' finds 'margins', 'afford' finds 'affordable'."""
    pattern = (r"(?<![a-z0-9])" + re.escape(term.lower())
               + r"(?:s|es|ed|ing|able)?(?![a-z0-9])")
    return re.search(pattern, text.lower()) is not None


def _owner_index(value, count: int) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and 0 <= value < count


def profile_values(report: dict, dim: str) -> set[str]:
    p = (report.get("profile") or {}).get(dim) if isinstance(report.get("profile"), dict) \
        else None
    v = p.get("value") if isinstance(p, dict) else None
    return {x for x in (v if isinstance(v, list) else [v]) if isinstance(x, str)}


def _check_profile(profile, claims: dict, owner_count: int) -> list[str]:
    dims = "; ".join(f"{k}: {'|'.join(v)}" for k, v in PROFILE_DIMS.items())
    if not isinstance(profile, dict):
        return ["profile is required: how this seller makes money, as {dimension: {value, "
                "claims | owner}}. It picks the deck's slides (skill ppc-story). " + dims]
    out: list[str] = []
    for dim, options in PROFILE_DIMS.items():
        where = f"profile.{dim}"
        p = profile.get(dim)
        if not isinstance(p, dict):
            out.append(f"{where} is required as {{value, claims | owner}}; value is one of "
                       + "|".join(options))
            continue
        v = p.get("value")
        if dim in PROFILE_MULTI:
            vals = v if isinstance(v, list) else [v]
            ok = 1 <= len(vals) <= 2 and len(set(map(str, vals))) == len(vals)
        else:
            vals, ok = [v], not isinstance(v, list)
        if not ok or any(x not in options for x in vals):
            out.append(f"{where}.value is " + ("one or two of " if dim in PROFILE_MULTI
                                               else "one of ") + "|".join(options))
        cited = _ids(p.get("claims"))
        for ref in cited:
            if ref not in claims:
                out.append(f"{where} names claim {ref!r}, which is not in claims")
        owner = p.get("owner")
        if owner is not None and not _owner_index(owner, owner_count):
            out.append(f"{where}.owner is the index of the owner_inputs answer it rests on")
        if not cited and owner is None:
            out.append(f"{where} rests on claims from the account's data or on the owner's "
                       "answer (owner: its owner_inputs index)")
    return out


def _check_directives(dirs, told: list, worry_owner) -> list[str]:
    """Every answer the owner gave becomes a directive the gate can check: what
    it requires and what it forbids. An answer only noted is an answer ignored."""
    count = len(told)
    if dirs is None:
        dirs = []
    if not isinstance(dirs, list):
        return ["directives is a list: [{owner, kind, says, ...}], one or more per answer the "
                "owner gave"]
    out: list[str] = []
    named: set[int] = set()
    for i, d in enumerate(dirs):
        where = f"directives[{i}]"
        if not isinstance(d, dict):
            out.append(f"{where} is an object")
            continue
        if not _owner_index(d.get("owner"), count):
            out.append(f"{where}.owner is the index of the owner_inputs answer it comes from")
        else:
            named.add(d["owner"])
        kind = d.get("kind")
        if kind not in DIRECTIVE_KINDS:
            out.append(f"{where}.kind is one of {', '.join(DIRECTIVE_KINDS)}")
            continue
        if not _line(d.get("says"), 200):
            out.append(f"{where}.says is required (≤200 chars): how the audit applies it, as "
                       f"you read it back to the owner; {ONE_LINE}")
        if kind == "target":
            rng = d.get("range")
            if d.get("metric") not in ("acos", "tacos") or not (
                    isinstance(rng, list) and len(rng) == 2 and all(_number(x) for x in rng)
                    and 0 < rng[0] <= rng[1] <= 300):
                out.append(f"{where} is a target: metric acos or tacos, and range [low, high] "
                           "in percent, as the owner gave it")
        elif kind == "avoid":
            terms = d.get("terms")
            if d.get("topic") not in AVOID_TOPICS:
                out.append(f"{where}.topic is product_cost or words")
            elif d["topic"] == "words" and not (
                    isinstance(terms, list) and 1 <= len(terms) <= 12
                    and all(_line(t, 40) for t in terms)):
                out.append(f"{where}.terms lists the 1-12 words the owner does not want to read")
        elif kind == "launch":
            terms = d.get("terms")
            if not (isinstance(terms, list) and 1 <= len(terms) <= 8
                    and all(_line(t, 40) for t in terms)):
                out.append(f"{where}.terms lists the 1-8 words that name the launched line "
                           "(\"lamp\")")
        elif kind == "fact" and not (isinstance(d.get("area"), str) and d["area"] in BY_AREA):
            out.append(f"{where}.area is the area the owner's fact settles: one of "
                       + ", ".join(BY_AREA))
        elif kind == "goal" and d.get("goal") not in GOALS:
            out.append(f"{where}.goal is one of {', '.join(GOALS)}")
    for idx in range(count):
        if idx not in named and idx != worry_owner:
            q = told[idx].get("question") if isinstance(told[idx], dict) else ""
            out.append(f"owner_inputs[{idx}] (\"{str(q)[:80]}\") has no directive: record what "
                       "the answer requires or forbids (kind note if it binds nothing)")
    return out


def directives(report: dict, kind: str | None = None) -> list[dict]:
    ds = report.get("directives")
    return [d for d in ds if isinstance(d, dict) and (kind is None or d.get("kind") == kind)] \
        if isinstance(ds, list) else []


def _avoid_terms(report: dict) -> list[tuple[str, int]]:
    out = []
    for d in directives(report, "avoid"):
        # product_cost is every audit's rule now (_check_owner); words are his own.
        terms = d.get("terms") if d.get("topic") == "words" else None
        terms = terms if isinstance(terms, list) else []
        out += [(t, d.get("owner")) for t in terms if isinstance(t, str)]
    return out


def client_texts(report: dict) -> list[tuple[str, str]]:
    """Every piece of text a page the owner or his team reads prints, with
    where it is: what the owner's directives and the writing rules scan."""
    out: list[tuple[str, str]] = []

    def add(where, value):
        if isinstance(value, str) and value.strip():
            out.append((where, value))

    a = report.get("answer") if isinstance(report.get("answer"), dict) else {}
    add("answer.headline", a.get("headline"))
    add("answer.scale", a.get("scale"))
    if isinstance(a.get("worry"), dict):
        add("answer.worry.response", a["worry"].get("response"))
    if isinstance(report.get("business"), dict):
        add("business.portrait", report["business"].get("portrait"))
    econ = report.get("economics") if isinstance(report.get("economics"), dict) else {}
    add("economics.note", econ.get("note"))
    for i, b in enumerate(econ.get("bands") or [] if isinstance(econ.get("bands"), list) else []):
        if isinstance(b, dict):
            add(f"economics.bands[{i}].basis", b.get("basis"))
    for i, ch in enumerate(report.get("chapters") or []
                           if isinstance(report.get("chapters"), list) else []):
        if isinstance(ch, dict):
            add(f"chapters[{i}].title", ch.get("title"))
            add(f"chapters[{i}].takeaway", ch.get("takeaway"))
    for c in report.get("claims") or [] if isinstance(report.get("claims"), list) else []:
        if isinstance(c, dict):
            add(f"claim {c.get('id')}.statement", c.get("statement"))
            add(f"claim {c.get('id')}.falsifier", c.get("falsifier"))
            if isinstance(c.get("test"), dict):
                add(f"claim {c.get('id')}.test", f"{c['test'].get('method', '')} "
                                                f"{c['test'].get('result', '')}")
    for m in report.get("moves") or [] if isinstance(report.get("moves"), list) else []:
        if isinstance(m, dict):
            for k in ("why", "what", "stop_rule"):
                add(f"move {m.get('id')}.{k}", m.get(k))
            if isinstance(m.get("check"), dict):
                add(f"move {m.get('id')}.check.expect", m["check"].get("expect"))
    for i, x in enumerate(report.get("leave_alone") or []
                          if isinstance(report.get("leave_alone"), list) else []):
        if isinstance(x, dict):
            add(f"leave_alone[{i}]", f"{x.get('what', '')} {x.get('checked', '')}")
    pb = report.get("playbook") if isinstance(report.get("playbook"), dict) else {}
    st = pb.get("strategy") if isinstance(pb.get("strategy"), dict) else {}
    add("playbook.strategy.why", st.get("why"))
    add("playbook.strategy.fit_why", st.get("fit_why"))
    for t in pb.get("tactics") or [] if isinstance(pb.get("tactics"), list) else []:
        if isinstance(t, dict):
            add(f"playbook tactic {t.get('id')}.why", t.get("why"))
    for i, q in enumerate(report.get("questions") or []
                          if isinstance(report.get("questions"), list) else []):
        if isinstance(q, dict):
            add(f"questions[{i}]", f"{q.get('question', '')} {q.get('why', '')}")
    out += owner_texts(report)
    return out


def owner_texts(report: dict) -> list[tuple[str, str]]:
    """The text of the deck, the one page and the answer: what the owner reads
    first, held to the writing rules as well as his directives."""
    out: list[tuple[str, str]] = []

    def walk(node, where):
        if isinstance(node, str):
            if node.strip():
                out.append((where, node))
        elif isinstance(node, dict):
            for k, v in node.items():
                if k not in ("claims", "id", "slot", "tier", "kind", "tone", "icon", "angle",
                             "chapter", "gaps", "read", "owner", "value", "better", "stages",
                             "highlight", "leads_to", "moves", "from", "appendix",
                             "tradeoff", "ask"):
                    walk(v, f"{where}.{k}")
        elif isinstance(node, list):
            for i, v in enumerate(node):
                walk(v, f"{where}[{i}]")

    deck = report.get("deck")
    if isinstance(deck, dict):
        walk({k: v for k, v in deck.items() if k not in ("gaps", "rounds")}, "deck")
    if isinstance(report.get("story"), dict):
        walk(report["story"], "story")
    a = report.get("answer") if isinstance(report.get("answer"), dict) else {}
    if isinstance(a.get("headline"), str):
        out.append(("answer.headline", a["headline"]))
    return out


# ── the deck: the presentation and the one page ─────────────────────────────────

#: Every slide the deck can hold: (chapter, core). A core slide is always there,
#: unless its data is missing or thin and deck.gaps says what the story did
#: instead. A module slide is there when the seller profile calls for it.
SLOTS = {
    "revenue_trend": ("business", True),
    "customer_economics": ("business", True),
    "category_mix": ("business", True),
    "top_products": ("business", True),
    "paid_vs_organic": ("business", True),
    "launch_progress": ("business", False),
    "seasonality": ("business", False),
    "ad_types": ("media", True),
    "funnel": ("media", False),
    "targeting": ("media", True),
    "search_segments": ("media", True),
    "search_share": ("media", True),
    "placements_audiences": ("media", False),
    "top_of_search": ("media", False),
    "price_position": ("media", False),
    "catalogue_coverage": ("media", False),
    "spend_buckets": ("opportunities", True),
    "cleanup": ("opportunities", True),
    "hero_products": ("opportunities", True),
    "share_opportunity": ("opportunities", True),
    "finding": ("opportunities", True),
    "growth_plan": ("opportunities", True),
}
#: Slides the deck holds once at most.
ONE_SLIDE = ("cleanup", "top_of_search", "price_position", "hero_products",
             "share_opportunity")
MAX_SLIDES = 22
#: What the audit is worth to the owner, on one slide: money that has been
#: wasted long enough to stop, money that would sell more, share to win.
UPSIDE_KINDS = {"waste": ("fix",), "growth": ("opportunity", "forecast"),
                "share": ("opportunity", "forecast")}
#: Waste is long and loud, or it is not waste: the days it has been bad, the
#: clicks it was bad on, and the same reading in the period before.
WASTE_MIN_DAYS = 30
WASTE_MIN_CLICKS = 100
#: The passes a deck goes through before it is published, and how many.
ROUND_LENSES = ("numbers", "reader")
MAX_ROUNDS = 3
#: A figure on a slide and the same figure in its claim agree within this.
FIGURE_TOLERANCE = 0.06
UNITS = ("%", "$", "x", "")
CHAPTERS = ("business", "media", "opportunities")
CHAPTER_TITLES = {"business": "Business overview", "media": "Current media coverage",
                  "opportunities": "Opportunities"}
#: Hygiene: what anyone sees in the console in ten minutes. Diagnostic: why a
#: number moved. Insight: changes a decision and needed this analysis to see.
TIERS_OF_FINDING = ("hygiene", "diagnostic", "insight", "context")
GAP_HANDLING = ("substituted", "widened", "folded", "left_out", "recommended")
#: What the gap does to the slide: still there (another source, a wider lens)
#: or gone from the deck (folded into another, left out, turned into an ask).
GAP_KEEPS_SLIDE = ("substituted", "widened")
FUNNEL_STAGES = ("awareness", "discovery", "consideration", "conversion", "purchase",
                 "loyalty", "retention")
ANGLES = ("repeat", "single_sale")
EXHIBIT_KINDS = (*CHART_KINDS, "trend", "table", "kpis")
MIN_INSIGHTS = 3
#: The slides the owner sits through before the plan. Background that sets up
#: no finding and no change goes to the appendix, after the plan.
MAX_MAIN_SLIDES = 12
#: An insight slide says what to do and what he gets: in this many characters.
ACT_CHARS = 70
#: Sales down this much (percent, against the period before) is a decline: the
#: deck says why before it cuts anything.
DECLINE_PCT = -10
#: What made sales move. ad_spend: sales followed the ad budget down.
TREND_CAUSES = ("ad_spend", "share", "price", "stock", "season", "listing", "market",
                "ads", "launch")
#: A figure under this share of a month's ad spend is too small to lead with:
#: it goes on the cleanup slide or in the plan, never on the upside or a lead.
SMALL_SHARE = 0.01
#: Changes that win a conversion problem: the page, the offer, a test.
CONVERSION_ACTIONS = ("listing", "price", "test", "inventory", "other")
#: Changes that buy more of the same clicks.
MORE_CLICKS = ("bid", "budget", "placement", "keyword_add", "target_add", "campaign_create")
#: Words the owner should not have to look up, and what to say instead. The
#: deck is read by someone who reads at grade 10, maybe in a second language.
PLAIN_WORDS = {
    "leak": "money spent with no sale", "bucket": "group", "headroom": "room to grow",
    "lever": "change", "leverage": "use", "unlock": "get", "incremental": "extra",
    "cannibalize": "take sales from", "cannibalise": "take sales from",
    "cannibalization": "takes sales from", "cannibalisation": "takes sales from",
    "halo": "sales of your other products", "marginal": "the next dollar",
    "elasticity": "how sales follow spend", "optimize": "improve", "optimise": "improve",
    "optimization": "work", "optimisation": "work", "granular": "detailed",
    "holistic": "whole", "synergy": "work together", "cadence": "how often",
    "low-hanging fruit": "easy wins", "move the needle": "change sales",
    "double down": "put more into", "deep dive": "close look", "north star": "main goal",
    "flywheel": "cycle", "tailwind": "help", "headwind": "drag", "actionable": "you can do",
    "learnings": "what we learned", "net-new": "new", "exploring": "testing",
    "explore": "test", "named moves": "the changes", "levers": "changes",
    "underindex": "is low", "overindex": "is high", "attribution window": "days Amazon counts",
    "scalable": "can grow", "runway": "time", "bandwidth": "time",
}
#: Crew words that are also ordinary words count only as the crew uses them.
PLAIN_AS_USED = {
    "pool": (re.compile(r"\b(?:spend|budget|campaign|keyword|target|search|ad|growth|test|"
                        r"money) pools?\b|\b(?:per|each|this|that|every|a) pool\b"), "group"),
    "return": (re.compile(r"\breturns? (?:of )?\d[\d.,]*\s?%"),
               "ACoS X%, or $Y of sales for each $1 of ads"),
    "the line": (re.compile(r"\b(?:above|below|under|over|past|clears?|beats?) the line\b"),
                 "your target"),
}
#: Short forms the owner may not know. ACoS, TACoS, ROAS, ASIN and FBA he
#: uses every day; anything else is spelled out.
ABBREVIATIONS = {
    "CVR": "conversion rate", "CTR": "click rate", "CPC": "cost per click",
    "NTB": "new buyers", "SQP": "Amazon's search report", "TOS": "top of search",
    "ROS": "rest of search", "PDP": "product page", "ATC": "add to cart",
    "AOV": "average order", "CPA": "cost per order", "SP": "Sponsored Products",
    "SB": "Sponsored Brands", "SD": "Sponsored Display", "SBV": "Sponsored Brands video",
    "KPI": "number we watch", "YoY": "against last year", "MoM": "against last month",
    "WoW": "against last week", "QoQ": "against last quarter", "BSR": "best seller rank",
    "CPM": "cost per 1,000 views", "LTV": "sales over a buyer's year",
    "CAC": "cost per new buyer", "TROAS": "target return",
}


KPI_VALUE = re.compile(r"^[~≈]?-?[$£€]?\d[\d.,]*\s?(%|k|K|M|B|x|pts?|days?|hrs?)?$")
KPI_CHANGE = re.compile(r"^(flat|[+\-−][$£€]?\d[\d.,]*\s?(%|k|K|M|x|pts?)?)$")
FIGURE = re.compile(r"(?<![\w.])([$£€])?(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?\s?(k|K|M|B|%)?(?![\w])")


def _figures(text, *, marked: bool = False) -> list[tuple[float, str]]:
    """The numbers in a line of text, as (value, how it was written). `marked`
    keeps only money and percents: the figures a slide is making a claim with."""
    out = []
    for m in FIGURE.finditer(text if isinstance(text, str) else ""):
        cur, whole, frac, suffix = m.groups()
        if marked and not (cur or suffix):
            continue
        v = float(whole.replace(",", "") + (frac or ""))
        v *= {"k": 1e3, "K": 1e3, "M": 1e6, "B": 1e9}.get(suffix or "", 1)
        out.append((v, m.group(0).strip()))
    return out


def _claim_numbers(c: dict) -> list[float]:
    """Every number a claim states or proves: what a slide may quote from it."""
    out: list[float] = []

    def walk(node):
        if _number(node):
            out.append(float(node))
        elif isinstance(node, str):
            out.extend(v for v, _ in _figures(node))
        elif isinstance(node, dict):
            for k, v in node.items():
                if k not in ("id", "evidence"):
                    walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    walk(c)
    return out


def _agrees(value: float, numbers: list[float], percent: bool = False) -> bool:
    """A figure as a slide rounds it against what the claims hold: "$61k" is
    $61,000 or $60,812; "9%" may be 0.09 in a proof table."""
    for n in numbers:
        for cand in ((n, n * 100) if percent else (n,)):
            if value == cand or (cand and abs(value - cand) <= FIGURE_TOLERANCE * abs(cand)):
                return True
    return False


def _check_exhibit(ex, where: str) -> list[str]:
    if not isinstance(ex, dict) or ex.get("kind") not in EXHIBIT_KINDS:
        return [f"{where}.kind is one of {', '.join(EXHIBIT_KINDS)}: every slide shows one "
                "exhibit"]
    kind = ex["kind"]
    if kind in CHART_KINDS:
        out = _check_chart(ex, where)
        if kind != "scale" and ex.get("unit") not in UNITS:
            out.append(f"{where}.unit says what the values are: %, $, x (times) or \"\" (a "
                       "count). Every value on one chart is the same measure in the same "
                       "unit: two measures are two charts, or a table")
        return out
    out = []
    if not _line(ex.get("title"), 60):
        out.append(f"{where}.title is required (≤60 chars): what the exhibit shows")
    if kind == "trend":
        pts = ex.get("points")
        if not isinstance(pts, list) or not 4 <= len(pts) <= 36:
            return out + [f"{where}.points holds 4-36 {{label, value}}, oldest first"]
        for i, p in enumerate(pts):
            if not isinstance(p, dict) or not _line(p.get("label"), 12) \
                    or not _number(p.get("value")) or p["value"] < 0:
                out.append(f"{where}.points[{i}] needs a label (≤12) and a value of 0 or more")
        if ex.get("unit", "") not in ("$", "%", ""):
            out.append(f"{where}.unit is $, % or empty")
    elif kind == "table":
        cols, rows = ex.get("columns"), ex.get("rows")
        if not (isinstance(cols, list) and 2 <= len(cols) <= 6
                and all(_line(c, 24) for c in cols)):
            return out + [f"{where}.columns holds 2-6 headings (≤24 chars each)"]
        if len({str(c).strip().lower() for c in cols}) != len(cols):
            out.append(f"{where}.columns are each a different heading: a list poured into "
                       "columns is not a table. Keep it to the few rows that make the point; "
                       "the full list is in the workbook")
        if not isinstance(rows, list) or not 1 <= len(rows) <= 6:
            return out + [f"{where}.rows holds 1-6 rows: the ones that make the point. The "
                          "full list is in the workbook"]
        for i, r in enumerate(rows):
            if not (isinstance(r, list) and len(r) == len(cols)):
                out.append(f"{where}.rows[{i}] has one cell per column ({len(cols)})")
                continue
            for j, cell in enumerate(r):
                if not _line(cell, 40):
                    out.append(f"{where}.rows[{i}][{j}] is filled (≤40 chars): a table never "
                               "shows an empty cell")
        hl = ex.get("highlight")
        if hl is not None and not (isinstance(hl, int) and not isinstance(hl, bool)
                                   and 0 <= hl < len(rows)):
            out.append(f"{where}.highlight is the index of the row to draw the eye to")
    elif kind == "kpis":
        items = ex.get("items")
        if not isinstance(items, list) or not 2 <= len(items) <= 4:
            return out + [f"{where}.items holds 2-4 {{label, now, was, change, better, note}}"]
        for i, n in enumerate(items):
            w = f"{where}.items[{i}]"
            if not isinstance(n, dict) or not _line(n.get("label"), 26) \
                    or not _line(n.get("now"), 10):
                out.append(f"{w} needs label (≤26) and now (≤10)")
                continue
            for k, lim in (("was", 12), ("change", 12), ("note", 28)):
                if n.get(k) is not None and not _line(n[k], lim):
                    out.append(f"{w}.{k} is ≤{lim} chars")
            if isinstance(n.get("was"), str) and not KPI_VALUE.match(n["was"].strip()):
                out.append(f"{w}.was is the earlier value of the same measure (\"27.8%\", "
                           f"\"$7.4M\"), not words: \"{n['was'][:24]}\" goes in note")
            if isinstance(n.get("change"), str) and not KPI_CHANGE.match(n["change"].strip()):
                out.append(f"{w}.change is how far it moved (\"+47%\", \"-4 pts\", "
                           f"\"flat\"), not a label: \"{n['change'][:12]}\" goes in note")
            if n.get("better") not in (True, False, None):
                out.append(f"{w}.better is true (good news), false or null")
            elif n.get("better") is not None and not n.get("change"):
                out.append(f"{w}.better colours the change: with no change, leave it out")
    return out


def _slide_text(s: dict) -> str:
    tk = s.get("takeaways")
    parts = [s.get("title"), s.get("sub"), *(tk if isinstance(tk, list) else [])]
    return " ".join(p for p in parts if isinstance(p, str))


def _check_deck(deck, report: dict, claims: dict) -> list[str]:
    """The presentation and the one page: a fixed spine of chapters, the
    slides inside fitted to the seller, the owner's own words first, the
    findings he did not know leading, and no gap ever printed."""
    if not isinstance(deck, dict):
        return ["deck is required: the presentation and the one page, as chapters of slides "
                "fitted to this seller (skill ppc-story): {title, headline, accent, lede, told, "
                "read, slides, plan, asks, gaps}"]
    out: list[str] = []
    told_in = report.get("owner_inputs") if isinstance(report.get("owner_inputs"), list) else []

    if not _line(deck.get("title"), 40) or "attribution" in str(deck.get("title")).lower():
        out.append("deck.title is the business's name as the owner says it (≤40 chars), not "
                   "the data source's account label")
    if not _line(deck.get("headline"), 60) or len(str(deck.get("headline")).split()) > 9:
        out.append("deck.headline is required: the answer in 9 words or fewer (≤60 chars)")
    accent = deck.get("accent")
    if accent is not None and not (_line(accent, 30) and accent in str(deck.get("headline"))):
        out.append("deck.accent is a word or two of the headline, as it is written there")
    if not _line(deck.get("lede"), 140):
        out.append(f"deck.lede is required (≤140 chars): the two sentences under it, read "
                   f"cold by someone who has seen nothing else; {ONE_LINE}")

    # What you told us: every directive is shown back to the owner.
    told = deck.get("told")
    shown: set[int] = set()
    if not isinstance(told, list) or (told_in and not told) \
            or len(told) > max(6, len(told_in)):
        out.append("deck.told holds 1-6 {owner, says, we} (more only when he gave more answers): what the owner told us and what the "
                   "audit did with it (the second slide)" if told_in else
                   "deck.told is a list (empty when the owner said nothing)")
        told = []
    for i, t in enumerate(told):
        w = f"deck.told[{i}]"
        if not isinstance(t, dict) or not _owner_index(t.get("owner"), len(told_in)):
            out.append(f"{w}.owner is the index of the owner_inputs answer it shows")
            continue
        shown.add(t["owner"])
        if not _line(t.get("says"), 90) or not _line(t.get("we"), 140):
            out.append(f"{w} needs says (≤90: his words, shortened) and we (≤140: what the "
                       "audit did with them)")
    for d in directives(report):
        if d.get("kind") != "note" and _owner_index(d.get("owner"), len(told_in)) \
                and d["owner"] not in shown:
            out.append(f"deck.told does not show owner_inputs[{d['owner']}]: every answer that "
                       "binds the audit is read back to the owner on the second slide")

    # The slides.
    slides = deck.get("slides")
    if not isinstance(slides, list) or not slides:
        out.append("deck.slides is required: the chapters' slides, each {id, slot, title, sub, "
                   "exhibit, takeaways, tier, claims, source}")
        slides = []
    if len(slides) > MAX_SLIDES:
        out.append(f"deck.slides holds {MAX_SLIDES} slides at most: cut, do not shrink")
    by_id: dict[str, dict] = {}
    by_slot: dict[str, list[dict]] = {}
    for i, s in enumerate(slides):
        w = f"deck.slides[{i}]"
        if not isinstance(s, dict) or not _text(s.get("id"), 16):
            out.append(f"{w}.id is required (≤16 chars, e.g. \"S4\")")
            continue
        if s["id"] in by_id:
            out.append(f"deck slide {s['id']} appears twice")
            continue
        by_id[s["id"]] = s
        w = f"deck slide {s['id']}"
        slot = s.get("slot")
        if not isinstance(slot, str) or slot not in SLOTS:
            out.append(f"{w}.slot is one of {', '.join(SLOTS)}")
            continue
        by_slot.setdefault(slot, []).append(s)
        title = s.get("title")
        if not _line(title, 64) or len(str(title).split()) > 10:
            out.append(f"{w}.title is the slide's claim in 10 words or fewer (≤64 chars), not a "
                       "topic label: he reads the titles alone and gets the story")
        if not _line(s.get("sub"), 100):
            out.append(f"{w}.sub is required (≤100 chars): what the exhibit is, and its period")
        tk = s.get("takeaways")
        if not (isinstance(tk, list) and 1 <= len(tk) <= 3):
            out.append(f"{w}.takeaways holds 1-3 lines, each ending in what it means for the "
                       "business: a slide is read in ten seconds")
        else:
            for j, t in enumerate(tk):
                if not _line(t, 110):
                    out.append(f"{w}.takeaways[{j}] is ≤110 chars; {ONE_LINE}. One thought a "
                               "line: the proof and the caveats live in the full report")
                elif _line(title, 70) and t.strip().rstrip(".") == str(title).strip().rstrip("."):
                    out.append(f"{w}.takeaways[{j}] repeats the title: say what it means")
        if not _line(s.get("source"), 100):
            out.append(f"{w}.source is required (≤100 chars): the Amazon report and period, "
                       "in the client's words")
        if s.get("tier") not in TIERS_OF_FINDING:
            out.append(f"{w}.tier is one of {', '.join(TIERS_OF_FINDING)}")
        out += _check_exhibit(s.get("exhibit"), f"{w}.exhibit")
        ids = _ids(s.get("claims"))
        if not ids:
            out.append(f"{w}.claims names the claims its numbers come from")
        for ref in ids:
            if ref not in claims:
                out.append(f"{w} names claim {ref!r}, which is not in claims")
        out += _check_example(s, w, claims)
        if slot == "cleanup" and s.get("tier") != "hygiene":
            out.append(f"{w} is the cleanup slide: its tier is hygiene")
        if s.get("tier") == "hygiene" and slot != "cleanup":
            out.append(f"{w} is hygiene (anyone sees it in the console in ten minutes): it "
                       "goes on the one cleanup slide, never anywhere else")
        if slot == "finding" and s.get("tier") != "insight":
            out.append(f"{w} is a finding slide: its tier is insight (it changes a decision "
                       "and needed this analysis to see), or it belongs on another slide")
    if len(by_slot.get("cleanup", [])) > 1:
        out.append("deck has one cleanup slide: the obvious fixes share it")
    for slot in ONE_SLIDE[1:]:
        if len(by_slot.get(slot, [])) > 1:
            out.append(f"deck has one {slot} slide at most")
    for s in by_slot.get("price_position", []):
        # Price against the market is easy to chart and hard to read: nobody
        # can measure quality from here. It is context, never the audit's point.
        if s.get("tier") != "context":
            out.append(f"deck slide {s['id']} is the price_position slide: its tier is "
                       "context. Price against rivals is worth one mention; it never proves "
                       "why a shopper chose, so it is not a finding")
    out += _check_agreement(deck, by_id, claims,
                            [t for t in report.get("tiers") or [] if isinstance(t, dict)]
                            if isinstance(report.get("tiers"), list) else [])
    out += _check_upside(deck.get("upside"), claims)
    out += _check_waste(deck, by_slot, report, claims)
    out += _check_rounds(deck.get("rounds"))

    # Rule 5: a core slide is there, or the gap is handled and the story changed.
    gaps = deck.get("gaps") if deck.get("gaps") is not None else []
    handled: dict[str, str] = {}
    if not isinstance(gaps, list):
        out.append("deck.gaps is a list of {slot, handled, note}")
        gaps = []
    for i, g in enumerate(gaps):
        w = f"deck.gaps[{i}]"
        if not isinstance(g, dict) or not isinstance(g.get("slot"), str) \
                or g["slot"] not in SLOTS or g.get("handled") not in GAP_HANDLING or not _line(g.get("note"), 300):
            out.append(f"{w} is {{slot, handled: {'|'.join(GAP_HANDLING)}, note (≤300): what "
                       "was missing or thin and what the story does instead}}")
            continue
        handled[g["slot"]] = g["handled"]
        present = bool(by_slot.get(g["slot"]))
        if g["handled"] in GAP_KEEPS_SLIDE and not present:
            out.append(f"{w} says {g['slot']} was {g['handled']}: its slide is still in the "
                       "deck, answered from that other source or wider lens")
        if g["handled"] not in GAP_KEEPS_SLIDE and present:
            out.append(f"{w} says {g['slot']} was {g['handled']}, but its slide is still in "
                       "the deck")

    def required(slot, why):
        if not by_slot.get(slot) and slot not in handled:
            out.append(f"deck has no {slot} slide ({why}). If its data is missing or thin, "
                       "do not print that: change the story and say how in deck.gaps "
                       f"({'|'.join(GAP_HANDLING)})")

    for slot, (_, core) in SLOTS.items():
        if core and slot != "finding":
            required(slot, f"a core slide of {CHAPTER_TITLES[SLOTS[slot][0]]}")

    cycle = profile_values(report, "purchase_cycle")
    life = profile_values(report, "lifecycle")
    if "launch" in life or directives(report, "launch"):
        required("launch_progress", "the seller has a launch")
    if "strong" in profile_values(report, "seasonality"):
        required("seasonality", "the profile says demand is strongly seasonal")
    if "none" in profile_values(report, "seasonality") and by_slot.get("seasonality"):
        out.append("deck has a seasonality slide, but the profile says there is no season")
    if "long_tail" in profile_values(report, "catalogue"):
        required("catalogue_coverage", "the profile says the catalogue has a long tail")
    for s in by_slot.get("customer_economics", []):
        want = {"replenishment": "repeat", "one_time": "single_sale"}.get(next(iter(cycle), ""))
        if s.get("angle") not in ANGLES:
            out.append(f"deck slide {s['id']}.angle is repeat (customers come back) or "
                       "single_sale (each sale pays for itself)")
        elif want and s["angle"] != want:
            out.append(f"deck slide {s['id']}.angle is {want}: the profile says the purchase "
                       f"cycle is {next(iter(cycle))}")
    for s in by_slot.get("funnel", []):
        stages = s.get("stages")
        if not (isinstance(stages, list) and 2 <= len(stages) <= 5
                and all(x in FUNNEL_STAGES for x in stages)):
            out.append(f"deck slide {s['id']}.stages lists the 2-5 buying stages it covers, "
                       "fitted to how this customer buys: " + ", ".join(FUNNEL_STAGES))
        elif "one_time" in cycle and {"loyalty", "retention"} & set(stages):
            out.append(f"deck slide {s['id']} has a loyalty or retention stage, but the "
                       "customer buys once: use discovery, consideration and purchase")
    if "one_time" in cycle:
        for where, text in owner_texts(report):
            for term in REPEAT_TERMS:
                if _mentions(text, term):
                    out.append(f"{where} says \"{term}\", but the profile says the customer "
                               "buys once: there is no repeat revenue to sell here")

    # Rule 2: the findings he did not know lead.
    insights = [s for s in slides if isinstance(s, dict) and s.get("tier") == "insight"
                and isinstance(s.get("slot"), str)
                and SLOTS.get(s["slot"], ("",))[0] == "opportunities"]
    if len(insights) < MIN_INSIGHTS:
        out.append(f"deck.opportunities holds {len(insights)} insight slides; it needs at least "
                   f"{MIN_INSIGHTS}: findings that change a decision and that the owner could "
                   "not see in his console. Hunt where the profile says they hide (skill "
                   "ppc-story), or tell the chairman before drafting")
    read = _ids(deck.get("read"))
    if not 2 <= len(read) <= 3:
        out.append("deck.read names the 2-3 slides that are \"our read\": the insights that lead")
    for ref in read:
        s = by_id.get(ref)
        if s is None:
            out.append(f"deck.read names slide {ref!r}, which is not in deck.slides")
        elif s.get("tier") != "insight":
            out.append(f"deck.read names slide {ref}, which is {s.get('tier')}: only insights "
                       "lead, the obvious proves we saw it")
        elif s.get("slot") == "price_position":
            out.append(f"deck.read names slide {ref}, the price_position slide: price against "
                       "rivals never leads the audit")

    # The roadmap and the asks keep the legacy shapes.
    plan = deck.get("plan")
    if not isinstance(plan, list) or len(plan) != 3:
        out.append("deck.plan holds 3 steps: {when, title, text, items}")
    else:
        for i, p in enumerate(plan):
            if not isinstance(p, dict) or not _line(p.get("when"), 12) \
                    or not _line(p.get("title"), 24) or not _line(p.get("text"), 90):
                out.append(f"deck.plan[{i}] needs when (≤12), title (≤24) and text (≤90)")
            elif p.get("items") is not None and not (
                    isinstance(p["items"], list) and len(p["items"]) <= 3
                    and all(_line(x, 30) for x in p["items"])):
                out.append(f"deck.plan[{i}].items holds up to 3 lines of ≤30 chars")
    asks = deck.get("asks") if deck.get("asks") is not None else []
    if not isinstance(asks, list) or len(asks) > 3 or any(
            not isinstance(a, dict) or not _line(a.get("question"), 70)
            or not _line(a.get("why"), 90) for a in asks):
        out.append("deck.asks holds up to 3 {question (≤70), why (≤90)}: decisions only the "
                   "owner can make")
    return out


def _check_example(s: dict, w: str, claims: dict) -> list[str]:
    """One real case from the account, worked through: what makes a complex
    finding plain. Owed by every insight slide; welcome on any other."""
    ex = s.get("example")
    if ex is None:
        if s.get("tier") == "insight":
            return [f"{w}.example is required on an insight slide: one real case from this "
                    "account that shows the finding at work: {of (≤60: the product, search "
                    "or campaign, by the name he knows it), rows: 2-4 of [what, value], so "
                    "(≤110: what the case shows)}. A finding he has to decode is not yet "
                    "explained; show him it happening once"]
        return []
    rows = ex.get("rows") if isinstance(ex, dict) else None
    if not isinstance(ex, dict) or not _line(ex.get("of"), 60) or not _line(ex.get("so"), 110) \
            or not isinstance(rows, list) or not 2 <= len(rows) <= 4 or any(
                not (isinstance(r, list) and len(r) == 2 and _line(r[0], 32)
                     and _line(r[1], 18)) for r in rows):
        return [f"{w}.example is {{of (≤60), rows: 2-4 of [what (≤32), value (≤18)], so "
                "(≤110)}: one real case, step by step, and what it shows"]
    numbers = [n for c in _ids(s.get("claims")) if c in claims
               for n in _claim_numbers(claims[c])]
    out = []
    for label, value in rows:
        for v, written in _figures(value, marked=True):
            if numbers and not _agrees(v, numbers, written.endswith("%")):
                out.append(f"{w}.example shows {written} for \"{label}\", and none of the "
                           "slide's claims holds that number: an example is a real case from "
                           "the data, so put its row in the claim's rows (the proof table), "
                           "or use one that is there")
    return out


def _exhibit_values(ex) -> list[tuple[str, str]]:
    """(label, value as printed) for every labelled value an exhibit shows."""
    if not isinstance(ex, dict):
        return []
    out = []
    unit = ex.get("unit") if ex.get("unit") in UNITS else "%" if ex.get("kind") == "scale" else ""
    for r in ex.get("rows") or [] if ex.get("kind") in CHART_KINDS else []:
        if isinstance(r, dict) and isinstance(r.get("label"), str) and _number(r.get("value")):
            out.append((r["label"], f"{r['value']:g}{unit}"))
    for n in ex.get("items") or [] if ex.get("kind") == "kpis" else []:
        if isinstance(n, dict) and isinstance(n.get("label"), str) \
                and isinstance(n.get("now"), str):
            out.append((n["label"], n["now"].strip()))
    return out


def _check_agreement(deck: dict, by_id: dict, claims: dict, tiers=()) -> list[str]:
    """One fact, one number, everywhere: the same label never shows two values,
    a figure headlines one slide only, and a figure in a title is in the
    slide's own claims (or in a scale tier one of them forecasts)."""
    out: list[str] = []
    seen: dict[str, tuple[str, str]] = {}
    titled: dict[str, str] = {}
    for sid, s in by_id.items():
        for label, shown in _exhibit_values(s.get("exhibit")):
            key = re.sub(r"\s+", " ", label.strip().lower())
            first = seen.setdefault(key, (sid, shown))
            mine, theirs = _figures(shown), _figures(first[1])
            if first[0] != sid and mine and theirs and mine[0][0] != theirs[0][0]:
                out.append(f"deck shows \"{label}\" as {first[1]} on slide {first[0]} and "
                           f"{shown} on slide {sid}: one fact, one number, everywhere. If they "
                           "measure different things (another period, another report), name "
                           "each for what it measures")
        title = s.get("title") if isinstance(s.get("title"), str) else ""
        numbers = [n for c in _ids(s.get("claims")) if c in claims
                   for n in _claim_numbers(claims[c])]
        numbers += [float(v) for t in tiers if t.get("forecast_claim") in _ids(s.get("claims"))
                    for v in t.values() if _number(v)]
        for value, written in _figures(title, marked=True):
            other = titled.setdefault(written, sid)
            if other != sid:
                out.append(f"deck slides {other} and {sid} both headline {written}: one "
                           "slide makes that point. Merge them, or give the second its own")
            if numbers and not _agrees(value, numbers, written.endswith("%")):
                out.append(f"deck slide {sid} says {written} in its title, and none of its "
                           f"claims ({', '.join(_ids(s.get('claims')))}) holds that number: "
                           "quote the claim's own figure, or name the claim it comes from")
    return out


def _check_upside(up, claims: dict) -> list[str]:
    """What the audit is worth, on one slide: every figure a claim's own."""
    shape = ("deck.upside is required: what acting on this audit is worth, on one slide: "
             "{title (≤9 words), items: 1-3 of {kind: waste|growth|share, label (≤28), value "
             "(≤12, the figure as printed), text (≤110), claims, monthly_usd}, note (≤140)}. "
             "waste: spend to stop, proven long and loud. growth: more spend that sells at "
             "his target. share: searches he can win")
    if not isinstance(up, dict) or not isinstance(up.get("items"), list) \
            or not 1 <= len(up["items"]) <= 3:
        return [shape]
    out = []
    if not _line(up.get("title"), 60) or len(str(up.get("title")).split()) > 9:
        out.append("deck.upside.title is required: what it is worth, in 9 words or fewer")
    if up.get("note") is not None and not _line(up["note"], 140):
        out.append(f"deck.upside.note is ≤140 chars; {ONE_LINE}")
    kinds = []
    for i, it in enumerate(up["items"]):
        w = f"deck.upside.items[{i}]"
        if not isinstance(it, dict) or it.get("kind") not in UPSIDE_KINDS \
                or not _line(it.get("label"), 28) or not _line(it.get("value"), 12) \
                or not _line(it.get("text"), 110):
            out.append(f"{w} needs kind ({'|'.join(UPSIDE_KINDS)}), label (≤28), value (≤12) "
                       "and text (≤110)")
            continue
        kinds.append(it["kind"])
        ids = _ids(it.get("claims"))
        mine = [claims[c] for c in ids if c in claims]
        for ref in ids:
            if ref not in claims:
                out.append(f"{w} names claim {ref!r}, which is not in claims")
        want = UPSIDE_KINDS[it["kind"]]
        if not mine or any(c.get("kind") not in want for c in mine):
            out.append(f"{w} is {it['kind']}: it rests on claims of kind {' or '.join(want)}, "
                       "and only those. An upside nobody proved is a sales line")
            continue
        figures = _figures(it["value"])
        if not figures:
            out.append(f"{w}.value is a figure (\"$18k\", \"4 pts\"), with the words in label")
            continue
        if it["kind"] == "share":
            continue
        usd = it.get("monthly_usd")
        backed = sum(c["monthly_usd"] for c in mine if _number(c.get("monthly_usd")))
        if not _number(usd) or usd <= 0:
            out.append(f"{w}.monthly_usd is the dollars a month behind its value")
        elif usd > backed * (1 + FIGURE_TOLERANCE):
            out.append(f"{w} promises ${usd:,.0f} a month, and its claims carry "
                       f"${backed:,.0f}: the upside is never more than was proven")
        elif "$" in it["value"] and not _agrees(figures[0][0], [usd]):
            out.append(f"{w}.value prints {it['value']}, and its monthly_usd is "
                       f"${usd:,.0f}: one number")
    if kinds and not {"waste", "growth"} & set(kinds):
        out.append("deck.upside needs a waste or a growth item: money, a month, that a claim "
                   "proves. If the audit found neither, say what it did find to the chairman "
                   "before drafting")
    return out


def _check_waste(deck: dict, by_slot: dict, report: dict, claims: dict) -> list[str]:
    """Nothing is called waste, or cut, on a short run or a few clicks."""
    held: dict[str, str] = {}
    up = deck.get("upside") if isinstance(deck.get("upside"), dict) else {}
    for i, it in enumerate(up.get("items") if isinstance(up.get("items"), list) else []):
        if isinstance(it, dict) and it.get("kind") == "waste":
            for c in _ids(it.get("claims")):
                held.setdefault(c, f"deck.upside.items[{i}] counts it as waste")
    for s in by_slot.get("cleanup", []):
        for c in _ids(s.get("claims")):
            if (claims.get(c) or {}).get("kind") == "fix":
                held.setdefault(c, f"the cleanup slide {s['id']} rests on it")
    for m in report.get("moves") if isinstance(report.get("moves"), list) else []:
        if isinstance(m, dict) and m.get("action") in ("pause", "negative_add"):
            for c in _ids(m.get("claims")):
                if (claims.get(c) or {}).get("kind") == "fix":
                    held.setdefault(c, f"move {m.get('id')} cuts on it")
    out = []
    for cid, why in held.items():
        c = claims.get(cid)
        if not isinstance(c, dict):
            continue
        sm = c.get("sample")
        ok = isinstance(sm, dict) and _number(sm.get("days")) and _number(sm.get("clicks")) \
            and sm["days"] >= WASTE_MIN_DAYS and sm["clicks"] >= WASTE_MIN_CLICKS \
            and sm.get("earlier_period") is True
        if not ok:
            out.append(f"claim {cid}: {why}, so it carries sample: {{days (≥{WASTE_MIN_DAYS}: "
                       f"how long it has been bad), clicks (≥{WASTE_MIN_CLICKS}), orders, "
                       "earlier_period: true (bad in the period before the window too)}. "
                       "Spend that is new or thin is not waste: make it a test, or leave it "
                       "out (kit: spend.sustained)")
    return out


def _check_rounds(rounds) -> list[str]:
    """Build, review, improve, review: the passes the deck went through
    before it was published. The crew's record; no page prints it."""
    shape = (f"deck.rounds records the 2-{MAX_ROUNDS} passes the deck went through before "
             "publishing, each by a seat that did not write it: {lens: numbers|reader, by, "
             "found (how many problems), fixed (≤140: what changed)}. numbers: every figure "
             "traced to its claim and compared across slides. reader: read cold in five "
             "minutes, as the owner. Both, then publish")
    if not isinstance(rounds, list) or not 2 <= len(rounds) <= MAX_ROUNDS:
        return [shape]
    out = []
    for i, r in enumerate(rounds):
        if not isinstance(r, dict) or r.get("lens") not in ROUND_LENSES \
                or not _line(r.get("by"), 40) or not isinstance(r.get("found"), int) \
                or isinstance(r.get("found"), bool) or r["found"] < 0 \
                or not _line(r.get("fixed"), 140):
            out.append(f"deck.rounds[{i}] needs lens ({'|'.join(ROUND_LENSES)}), by (the "
                       "seat), found (a count) and fixed (≤140: what changed, or why nothing "
                       "had to)")
    lenses = {r.get("lens") for r in rounds if isinstance(r, dict)}
    missing = [x for x in ROUND_LENSES if x not in lenses]
    if missing and not out:
        out.append(f"deck.rounds has no {' or '.join(missing)} pass: the deck is checked for "
                   "its numbers and read cold as the owner before it is published")
    return out


def _set_change(m: dict) -> float | None:
    st = m.get("set") if isinstance(m.get("set"), dict) else {}
    a, b = st.get("from"), st.get("to")
    return float(b) - float(a) if _number(a) and _number(b) else None


def _cuts(m: dict) -> bool:
    """A move that takes money or reach away from what it touches."""
    if m.get("action") in ("pause", "negative_add"):
        return True
    ch = _set_change(m)
    return m.get("action") in ("bid", "budget", "placement") and ch is not None and ch < 0


def _raises(m: dict) -> bool:
    """A move that buys more of the clicks the account already gets."""
    if m.get("action") in ("keyword_add", "target_add", "campaign_create"):
        return True
    ch = _set_change(m)
    return m.get("action") in MORE_CLICKS and ch is not None and ch > 0


def _not_bought(c: dict) -> bool:
    """Shoppers click it and do not buy it: a page, price or offer problem."""
    sh = c.get("share") if isinstance(c.get("share"), dict) else {}
    click, buy = sh.get("click"), sh.get("purchase")
    return _number(click) and _number(buy) and click > 0 and buy < SHARE_DROP * click


def _check_value(report: dict, claims: dict) -> list[str]:
    """What the owner does with each finding, and why it is good for him:
    every insight says what we change and what he gets; background earns its
    place or goes to the appendix; a decline is explained before a cut; the
    owner's own ceiling is weighed against what the data says; small numbers
    never lead; and the numbers a forecast or a line rests on are the right
    ones."""
    deck = report.get("deck")
    if not isinstance(deck, dict) or not isinstance(deck.get("slides"), list):
        return []
    out: list[str] = []
    moves = {m["id"]: m for m in report.get("moves") or [] if isinstance(m, dict)
             and isinstance(m.get("id"), str)} if isinstance(report.get("moves"), list) else {}
    slides = [s for s in deck["slides"] if isinstance(s, dict) and isinstance(s.get("id"), str)]
    by_id = {s["id"]: s for s in slides}
    asks = deck.get("asks") if isinstance(deck.get("asks"), list) else []
    read = _ids(deck.get("read"))
    business = report.get("business") if isinstance(report.get("business"), dict) else {}
    trend = business.get("trend")

    def move_numbers(ids):
        return [n for r in ids if r in moves for n in _claim_numbers(
            {"e": moves[r].get("expected_monthly"), "s": moves[r].get("set")})]

    # What we do with it, and what he gets.
    for s in slides:
        w = f"deck slide {s['id']}"
        own = [claims[c] for c in _ids(s.get("claims")) if c in claims]
        if s.get("tier") != "insight":
            if s.get("act") is not None:
                out.append(f"{w}.act is for insight slides; this one is {s.get('tier')}")
            continue
        tk = s.get("takeaways")
        if isinstance(tk, list) and len(tk) > 2:
            out.append(f"{w} is an insight: 1-2 takeaways, and act says the rest (what we do, "
                       "what you get)")
        act = s.get("act")
        if not isinstance(act, dict) or not _line(act.get("do"), ACT_CHARS) \
                or not _line(act.get("gain"), ACT_CHARS):
            out.append(f"{w}.act is required on an insight slide: {{do (≤{ACT_CHARS}: the "
                       f"change we make, starting with a verb), gain (≤{ACT_CHARS}: what he "
                       "gets, with its figure), moves (the moves that do it) or ask (the "
                       "deck.asks index he must answer first)}. A finding without what to do "
                       "about it is trivia")
            continue
        refs = _ids(act.get("moves"))
        ask = act.get("ask")
        has_ask = isinstance(ask, int) and not isinstance(ask, bool) and 0 <= ask < len(asks)
        if not refs and not has_ask:
            out.append(f"{w}.act names the moves that carry it out, or the deck.asks index "
                       "of the decision he makes first: the brand manager must be able to "
                       "do it on Monday")
        for r in refs:
            if r not in moves:
                out.append(f"{w}.act names move {r!r}, which is not in moves")
        gains = _figures(act["gain"], marked=True)
        numbers = [n for c in own for n in _claim_numbers(c)] + move_numbers(refs)
        if not gains:
            out.append(f"{w}.act.gain says what he gets in a figure (\"$900 more sales a "
                       "month\", \"9 points off ACoS\"): why it is good for him, in money")
        for v, written in gains:
            if numbers and not _agrees(v, numbers, written.endswith("%")):
                out.append(f"{w}.act.gain says {written}, and neither its claims nor its "
                           "moves hold that number: the gain is the proof's own figure")
        if any(_not_bought(c) for c in own) and refs and not any(
                moves.get(r, {}).get("action") in CONVERSION_ACTIONS for r in refs):
            out.append(f"{w} shows shoppers who click and do not buy: what we do is fix "
                       "why they do not buy (page, price, reviews, delivery), with a "
                       f"{'|'.join(CONVERSION_ACTIONS)} move. More bids buy more of the "
                       "same clicks")
        if s["id"] in read and isinstance(trend, dict) and _number(trend.get("ad_spend")):
            usd = [v for v, written in gains if "$" in written]
            if usd and max(usd) < SMALL_SHARE * trend["ad_spend"]:
                out.append(f"{w} leads the deck with ${max(usd):,.0f}, under "
                           f"{SMALL_SHARE:.0%} of ${trend['ad_spend']:,.0f} a month of ads: "
                           "a small number never leads. Put it on the cleanup slide or in "
                           "the plan, and lead with what is big")

    # Background earns its place, or goes to the appendix.
    main = [s for s in slides if s.get("appendix") is not True]
    for s in slides:
        w = f"deck slide {s['id']}"
        if s.get("appendix") is True:
            if s.get("tier") not in ("context", "diagnostic"):
                out.append(f"{w} is {s.get('tier')}: only context and diagnostic slides go "
                           "to the appendix")
            continue
        if s.get("appendix") is not None:
            out.append(f"{w}.appendix is true or left out")
        # The cleanup is the week's to-do; a launch is there because he named it.
        if s.get("tier") not in ("context", "diagnostic") \
                or s.get("slot") in ("cleanup", "launch_progress"):
            continue
        lead = _ids(s.get("leads_to"))
        worry = isinstance((report.get("answer") or {}).get("worry"), dict) \
            if isinstance(report.get("answer"), dict) else False
        bad = [r for r in lead if not ((r in by_id and by_id[r].get("tier") == "insight"
                                        and by_id[r].get("appendix") is not True)
                                       or r in moves or (r == "worry" and worry))]
        if not lead or bad:
            out.append(f"{w} is {s.get('tier')} in the main deck: leads_to names the insight "
                       "slide or the move it sets up (or \"worry\": it answers his worry), "
                       "and its last takeaway says how. If it "
                       "sets up nothing, it is there to look complete: set appendix: true")
    if len(main) > MAX_MAIN_SLIDES:
        out.append(f"deck has {len(main)} slides before the plan; {MAX_MAIN_SLIDES} at most. "
                   "Move background that sets up nothing to the appendix (appendix: true)")

    # Each point once; each title says what its slide shows.
    seen: dict[str, str] = {}
    for s in slides:
        tk = s.get("takeaways") if isinstance(s.get("takeaways"), list) else []
        act = s.get("act") if isinstance(s.get("act"), dict) else {}
        for t in [*tk, act.get("do")]:
            if not isinstance(t, str):
                continue
            key = re.sub(r"[^a-z0-9$%]+", " ", t.lower()).strip()
            first = seen.setdefault(key, s["id"])
            if first != s["id"]:
                out.append(f"deck slides {first} and {s['id']} both say \"{t[:80]}\": say a "
                           "point once, where it is proved")
        body = {"t": tk, "x": s.get("exhibit"), "e": (s.get("example") or {}).get("rows")
                if isinstance(s.get("example"), dict) else None, "a": act.get("gain")}
        nums = _claim_numbers(body)
        title = s.get("title") if isinstance(s.get("title"), str) else ""
        for v, written in _figures(title, marked=True):
            if not _agrees(v, nums, written.endswith("%")):
                out.append(f"deck slide {s['id']} says {written} in its title, and its chart, "
                           "takeaways and example never show it: the title says what the "
                           "slide shows")

    # How sales moved, and why, before anything is cut.
    if not isinstance(trend, dict) or not all(_number(trend.get(k)) for k in (
            "sales_change", "spend_change", "ad_spend", "tacos")) \
            or not isinstance(trend.get("months"), int) or trend["months"] < 1 \
            or trend["ad_spend"] <= 0 or not _ids(trend.get("claims")):
        out.append("business.trend is required: {months (the period compared, against the "
                   "same length before), sales_change and spend_change (percent), ad_spend "
                   "(dollars a month), tacos (percent), claims}. How sales and ad spend moved "
                   "comes before any advice")
        trend = None
    else:
        for r in _ids(trend.get("claims")):
            if r not in claims:
                out.append(f"business.trend names claim {r!r}, which is not in claims")
    declining = trend is not None and trend["sales_change"] <= DECLINE_PCT
    if declining:
        cause = trend.get("cause") if isinstance(trend.get("cause"), dict) else {}
        cc = [c for c in _ids(cause.get("claims")) if c in claims]
        if cause.get("kind") not in TREND_CAUSES or not cc:
            out.append(f"business.trend says sales fell {trend['sales_change']:g}%: cause is "
                       f"required, {{kind: {'|'.join(TREND_CAUSES)}, claims}}. Set sales "
                       "against ad spend, share, price and stock over time, and say why "
                       "before you cut anything")
        else:
            for s in slides:
                if s.get("slot") == "revenue_trend" and not set(cc) & set(_ids(s.get("claims"))):
                    out.append(f"deck slide {s['id']} shows sales falling: it cites the claim "
                               f"that says why ({', '.join(cc)}) and says it in a takeaway")
            up = deck.get("upside") if isinstance(deck.get("upside"), dict) else {}
            if cause.get("kind") == "ad_spend" and not any(
                    isinstance(i, dict) and i.get("kind") == "growth"
                    for i in up.get("items") or [] if isinstance(up.get("items"), list)):
                out.append("sales fell with ad spend (business.trend.cause): the way back is "
                           "spend that sells, so deck.upside carries a growth item, not only "
                           "cuts")
    # His ceiling against what the data says: he chooses, with both in front of him.
    for d in directives(report, "target"):
        rng = d.get("range")
        if d.get("metric") != "tacos" or not declining or not (
                isinstance(rng, list) and len(rng) == 2 and all(_number(x) for x in rng)):
            continue
        if trend["tacos"] >= rng[1]:
            continue
        ok = False
        for a in asks:
            if isinstance(a, dict) and a.get("tradeoff") is True:
                nums = [v for v, _ in _figures(f"{a.get('question')} {a.get('why')}")]
                ok = ok or (_agrees(rng[1], nums) and _agrees(trend["tacos"], nums))
        if not ok:
            out.append(f"sales fell {trend['sales_change']:g}% with TACoS at "
                       f"{trend['tacos']:g}%, under the {rng[1]:g}% the owner allows "
                       f"(owner_inputs[{d.get('owner')}]): add an ask with tradeoff: true that "
                       "sets both in front of him (stay where you are, or spend up to your "
                       "ceiling to win sales back), each with its figure")

    # Small numbers never headline.
    if trend is not None:
        up = deck.get("upside") if isinstance(deck.get("upside"), dict) else {}
        for i, it in enumerate(up.get("items") or [] if isinstance(up.get("items"), list)
                               else []):
            if isinstance(it, dict) and it.get("kind") != "share" \
                    and _number(it.get("monthly_usd")) \
                    and it["monthly_usd"] < SMALL_SHARE * trend["ad_spend"]:
                out.append(f"deck.upside.items[{i}] is ${it['monthly_usd']:,.0f} a month, "
                           f"under {SMALL_SHARE:.0%} of ${trend['ad_spend']:,.0f} of ads: too "
                           "small to headline. Put it on the cleanup slide or in the plan")

    # Shoppers who click and do not buy are not won with bids.
    for m in moves.values():
        hit = [c for c in _ids(m.get("claims")) if c in claims and _not_bought(claims[c])]
        if hit and _raises(m):
            out.append(f"move {m['id']} buys more clicks on {', '.join(hit)}, where shoppers "
                       "click and do not buy: that is a page, price or delivery problem. Fix "
                       "why they do not buy first (kit: share.gaps, pattern not_bought)")

    # A buyer who comes back is judged on his year, not his first order.
    if "replenishment" in profile_values(report, "purchase_cycle"):
        econ = report.get("economics") if isinstance(report.get("economics"), dict) else {}
        hi = [b["target_acos"][1] for b in econ.get("bands") or []
              if isinstance(econ.get("bands"), list) and isinstance(b, dict)
              and b.get("job") == "acquire" and isinstance(b.get("target_acos"), list)
              and len(b["target_acos"]) == 2 and _number(b["target_acos"][1])]
        for m in moves.values():
            if not _cuts(m):
                continue
            nb = [claims[c]["new_buyers"] for c in _ids(m.get("claims")) if c in claims
                  and isinstance(claims[c].get("new_buyers"), dict) and all(
                      _number(claims[c]["new_buyers"].get(k))
                      for k in ("share", "cost_per_buyer", "year_acos"))]
            if not nb:
                out.append(f"move {m['id']} cuts spend, and this seller's buyers come back "
                           "(purchase_cycle replenishment): a claim it cites carries "
                           "new_buyers {share (% of its orders from new buyers), "
                           "cost_per_buyer, year_acos (ACoS over a new buyer's first year)} "
                           "(kit: economics.new_buyer_value). Never cut on the first "
                           "order's ACoS alone")
            elif hi and m.get("action") in ("pause", "negative_add") \
                    and min(x["year_acos"] for x in nb) <= max(hi):
                out.append(f"move {m['id']} switches off what wins new buyers at "
                           f"{min(x['year_acos'] for x in nb):g}% ACoS over their first year, "
                           f"inside the {max(hi):g}% the acquire band allows: keep it, or "
                           "trim its bid and watch the new buyers it wins")

    # A forecast leaves out what the owner said is a launch.
    terms = [t for d in directives(report, "launch") for t in (
        d.get("terms") if isinstance(d.get("terms"), list) else []) if isinstance(t, str)]
    fc = {t.get("forecast_claim") for t in report.get("tiers") or []
          if isinstance(report.get("tiers"), list) and isinstance(t, dict)}
    for cid in sorted(c for c in fc if isinstance(c, str) and c in claims):
        ex = {x.lower() for x in claims[cid].get("excludes") or []
              if isinstance(claims[cid].get("excludes"), list) and isinstance(x, str)}
        missing = [t for t in terms if t.lower() not in ex]
        if missing:
            out.append(f"claim {cid} forecasts the scale tiers: excludes lists what the owner "
                       f"called a launch ({', '.join(missing)}) and any campaign under 60 "
                       "days old. A launch spends on purpose; it is not how this account "
                       "answers more money")

    # A target line on an ACoS chart is his ACoS target or a band's: never a
    # TACoS divided by the ad share of sales.
    acos_owner = [d for d in directives(report, "target") if d.get("metric") == "acos"]
    econ = report.get("economics") if isinstance(report.get("economics"), dict) else {}
    bands = [b["target_acos"] for b in econ.get("bands") or []
             if isinstance(econ.get("bands"), list) and isinstance(b, dict)
             and isinstance(b.get("target_acos"), list) and len(b["target_acos"]) == 2
             and all(_number(x) for x in b["target_acos"])]
    for s in slides:
        ex = s.get("exhibit") if isinstance(s.get("exhibit"), dict) else {}
        line = ex.get("line") if isinstance(ex.get("line"), dict) else None
        if ex.get("kind") != "scale" or line is None or ex.get("metric", "acos") != "acos" \
                or s.get("slot") == "launch_progress" or not _number(line.get("value")):
            continue
        v = line["value"]
        ranges = bands + [d["range"] for d in acos_owner if isinstance(d.get("range"), list)
                          and len(d["range"]) == 2 and all(_number(x) for x in d["range"])]
        if not any(lo <= v <= hi for lo, hi in ranges):
            out.append(f"deck slide {s['id']}: its ACoS line ({v:g}%) is the owner's ACoS "
                       "target or inside an economics band's range. A TACoS goal divided by "
                       "the ad share of sales is an account number, never a line for one "
                       "product or search")
    return out


def _check_owner(report: dict, claims: dict) -> list[str]:
    """The owner's directives against everything a page prints, the profile's
    word on what Amazon's data can see, and the writing rules on the deck."""
    out: list[str] = []
    texts = client_texts(report)
    for term, owner in _avoid_terms(report):
        for where, text in texts:
            # His own words, read back to him, may say what he said.
            if re.search(r"\.told\[\d+\]\.says$", where):
                continue
            if _mentions(text, term):
                out.append(f"{where} says \"{term}\": the owner asked us to keep that off the "
                           f"pages (owner_inputs[{owner}]). Say it without it, or leave it out")
    for where, text in texts:
        if re.search(r"\.told\[\d+\]\.says$", where):
            continue
        for term in PRODUCT_COST_TERMS:
            if _mentions(text, term):
                out.append(f"{where} says \"{term}\": this is an advertising audit, not a "
                           "P&L. Its measures are ACoS and TACoS (or ROAS); say it in those, "
                           "and leave fees, product cost and what is left after them out")
    deck = report.get("deck") if isinstance(report.get("deck"), dict) else {}
    slides = {s["id"]: s for s in deck.get("slides") or []
              if isinstance(s, dict) and isinstance(s.get("id"), str)} \
        if isinstance(deck.get("slides"), list) else {}
    for d in directives(report, "launch"):
        terms = [t for t in d.get("terms") if isinstance(t, str)] \
            if isinstance(d.get("terms"), list) else []
        heads = [("deck.headline", deck.get("headline")), ("deck.lede", deck.get("lede")),
                 ("answer.headline", (report.get("answer") or {}).get("headline")
                  if isinstance(report.get("answer"), dict) else None)]
        top = _ids((report.get("answer") or {}).get("top")) \
            if isinstance(report.get("answer"), dict) else []
        heads += [(f"answer.top claim {c}", (claims.get(c) or {}).get("statement")) for c in top]
        heads += [(f"deck slide {sid}", _slide_text(s)) for sid, s in slides.items()
                  if s.get("slot") in ("cleanup", "finding")]
        if isinstance(report.get("story"), dict):
            st = report["story"]
            heads += [("story.headline", st.get("headline")), ("story.lede", st.get("lede"))]
            heads += [(f"story.leaks[{i}]", f"{x.get('name', '')} {x.get('text', '')}")
                      for i, x in enumerate(st.get("leaks") if isinstance(st.get("leaks"), list)
                                            else []) if isinstance(x, dict)]
        for where, text in heads:
            for term in terms:
                if isinstance(text, str) and _mentions(text, term):
                    out.append(f"{where} names \"{term}\": the owner said that line is a launch "
                               f"and over target by design (owner_inputs[{d.get('owner')}]). "
                               "Judge it on the launch_progress slide only, never as a leak "
                               "or a headline")
    for d in directives(report, "target"):
        rng = d.get("range")
        if not (isinstance(rng, list) and len(rng) == 2 and all(_number(x) for x in rng)):
            continue  # _check_directives has said how to write it
        launch = bool(directives(report, "launch"))
        econ = report.get("economics") if isinstance(report.get("economics"), dict) else {}
        for i, b in enumerate(econ.get("bands") or [] if isinstance(econ.get("bands"), list)
                              else []):
            if not isinstance(b, dict) or (launch and b.get("job") == "launch") \
                    or d.get("metric") != "acos":
                continue
            if b.get("target_acos") != rng or b.get("owner") != d.get("owner"):
                out.append(f"economics.bands[{i}] is not judged against the owner's own ACoS "
                           f"range (owner_inputs[{d.get('owner')}]): target_acos {rng} and "
                           f"owner {d.get('owner')}. His target is the yardstick, not one we "
                           "derive")
        on_launch = {id(s.get("exhibit")) for s in slides.values()
                     if launch and s.get("slot") == "launch_progress"}
        for where, node in _scale_charts(report):
            line = node.get("line") if isinstance(node.get("line"), dict) else {}
            v = line.get("value")
            # A scale that measures something else says so (metric); the launch
            # slide is judged on rank and sales, as the launch band is.
            if node.get("metric", "acos") != "acos" or id(node) in on_launch:
                continue
            if d.get("metric") == "acos" and _number(v) and not rng[0] <= v <= rng[1]:
                out.append(f"{where}.line is {v}%: the owner's range is {rng[0]}-{rng[1]}%. "
                           "Read the points against his target (a scale that is not ACoS "
                           "names what it measures in metric)")
    for d in directives(report, "goal"):
        if d.get("goal") != "growth":
            continue
        said = f"the owner's goal is growth (owner_inputs[{d.get('owner')}])"
        how = ("Lead with where sales, new customers or share can grow; ACoS and TACoS are "
               "the guardrail, not the story")
        answer = report.get("answer") if isinstance(report.get("answer"), dict) else {}
        top = _ids(answer.get("top"))
        if top and (claims.get(top[0]) or {}).get("kind") not in GROWTH_KINDS:
            out.append(f"answer.top starts with claim {top[0]}, which is not an opportunity or "
                       f"a forecast, and {said}. {how}")
        read = [slides[r] for r in _ids(deck.get("read")) if r in slides]
        grows = [s for s in read if any((claims.get(c) or {}).get("kind") in GROWTH_KINDS
                                        for c in _ids(s.get("claims")))]
        if read and len(grows) * 2 <= len(read):
            out.append(f"deck.read leads with {len(read) - len(grows)} of {len(read)} slides "
                       f"that rest on no opportunity or forecast claim, and {said}. {how}")
    targets = {d.get("owner") for d in directives(report, "target")
               if d.get("metric") == "acos" and isinstance(d.get("owner"), int)}
    econ = report.get("economics") if isinstance(report.get("economics"), dict) else {}
    for i, b in enumerate(econ.get("bands") if isinstance(econ.get("bands"), list) else []):
        if isinstance(b, dict) and b.get("owner") is not None and not (
                isinstance(b["owner"], int) and b["owner"] in targets):
            out.append(f"economics.bands[{i}].owner is the owner_inputs index of the ACoS target "
                       "the owner gave (a target directive, metric acos): without one the band "
                       "is ours, so leave owner out")
    for d in directives(report, "fact"):
        for c in claims.values():
            if c.get("area") == d.get("area") and c.get("kind") in (
                    "fix", "risk", "opportunity", "forecast") and not any(
                    isinstance(e, dict) and e.get("owner") == d.get("owner")
                    for e in c.get("evidence") or []):
                out.append(f"claim {c['id']} is about {d.get('area')}, which the owner settled "
                           f"(owner_inputs[{d.get('owner')}]): a finding there rests on his "
                           "answer, never on data against it")
    if "mfn" in profile_values(report, "fulfilment"):
        for c in claims.values():
            if c.get("area") == "inventory" and c.get("kind") != "context" and not any(
                    isinstance(e, dict) and e.get("owner") is not None
                    for e in c.get("evidence") or []):
                out.append(f"claim {c['id']} reads stock from Amazon, but the profile says the "
                           "seller ships it himself: Amazon's inventory covers FBA stock only. "
                           "Ask the owner, and rest it on his answer")
    ids = {c for c in claims} | {m["id"] for m in (report.get("moves") if isinstance(
        report.get("moves"), list) else []) if isinstance(m, dict) and isinstance(m.get("id"), str)}
    ids = {i for i in ids if isinstance(i, str) and len(i) <= 6}
    for where, text in owner_texts(report):
        low = text.lower()
        for phrase in GAP_PHRASES:
            if _mentions(low, phrase) or (phrase.startswith("#") and phrase in low):
                out.append(f"{where} says \"{phrase}\": a page never prints a gap. Change the "
                           "story and record it in deck.gaps")
        for term in JARGON:
            used = JARGON_AS_USED.get(term)
            if used.search(low) if used else _mentions(low, term):
                out.append(f"{where} says \"{term}\": the crew's word, not the owner's. Say "
                           "what it means")
        for token in re.findall(r"\b[A-Z]{1,2}-?\d{1,3}\b", text):
            if token in ids or re.fullmatch(r"R-\d{2}", token):
                out.append(f"{where} prints {token}, an id from inside the audit: the owner "
                           "never sees one")
        if CONTRAST.search(text):
            out.append(f"{where} uses \"it's not X, it's Y\": state the finding plainly")
    return out


def _check_deck_words(report: dict) -> list[str]:
    """The deck in the owner's words: the reading grade the story is held to,
    on what the slides say (his own words on the second slide are his)."""
    deck = report.get("deck")
    if not isinstance(deck, dict):
        return []
    texts = [t for w, t in owner_texts({"deck": deck})
             if not re.search(r"\.told\[\d+\]\.says$", w)
             and ".exhibit." not in w and not w.endswith(".source")]
    out = []
    for text in texts:
        for sentence in re.split(r"(?<=[.?!])\s+", text.strip()):
            if len(re.findall(r"[A-Za-z][A-Za-z'’]*", sentence)) >= 6 and \
                    reading_grade([sentence])[0] > STORY_SENTENCE_GRADE:
                out.append(f"deck: \"{sentence[:120]}\" is too hard to read (grade "
                           f"{reading_grade([sentence])[0]}). Say it in short, common words")
    grade, long = reading_grade(texts)
    if grade > STORY_GRADE:
        out.append(f"deck reads at grade {grade}; keep it at {STORY_GRADE} or under: short "
                   "sentences and short, common words")
    if long:
        out.append(f"deck has a sentence over {STORY_SENTENCE_WORDS} words: \"{long[:120]}\". "
                   "Split it")
    out += _check_plain_words(deck)
    return out


def _check_plain_words(deck: dict) -> list[str]:
    """Simple words, said one way: the reader may read English as a second
    language. No crew idioms, no short forms he must decode."""
    out, said = [], set()
    for where, text in owner_texts({"deck": deck}):
        # His words are his; a name is the name he knows; a source is Amazon's.
        if re.search(r"\.told\[\d+\]\.says$", where) or where.endswith((".source", ".of")):
            continue
        low = text.lower()
        for term, plain in PLAIN_WORDS.items():
            if (term, where) not in said and _mentions(low, term):
                said.add((term, where))
                out.append(f"{where} says \"{term}\": say \"{plain}\", or another short, "
                           "common word. The owner reads at grade 10, maybe in a second "
                           "language")
        for term, (used, plain) in PLAIN_AS_USED.items():
            if used.search(low):
                out.append(f"{where} says \"{used.search(low).group(0)}\": say \"{plain}\". "
                           "One plain word, the same one every time")
        for short, plain in ABBREVIATIONS.items():
            if re.search(rf"(?<![A-Za-z]){re.escape(short)}s?(?![A-Za-z])", text):
                out.append(f"{where} says \"{short}\": spell it out (\"{plain}\"). Only "
                           "ACoS, TACoS, ROAS, ASIN and FBA are words he uses every day")
    return out[:12]


def _scale_charts(report: dict) -> list[tuple[str, dict]]:
    found = []

    def walk(node, where):
        if isinstance(node, dict):
            if node.get("kind") == "scale":
                found.append((where, node))
            for k, v in node.items():
                walk(v, f"{where}.{k}")
        elif isinstance(node, list):
            for i, v in enumerate(node):
                walk(v, f"{where}[{i}]")

    for key in ("deck", "story"):
        walk(report.get(key), key)
    return found


def _check_tiers(tiers, moves: dict, claims: dict, offered: set[str]) -> list[str]:
    scale = BY_AREA["scale"]
    if not available(scale, offered):
        if tiers:
            return ["tiers cannot be answered: the connected data has no "
                    + ", ".join(BY_CAPABILITY[n].label.lower() for n in scale.needs
                                if n not in offered)]
        return []
    if not isinstance(tiers, list) or len(tiers) != len(SCALE_TIERS):
        return [f"tiers is required: one per extra monthly budget "
                f"({', '.join(f'${t:,}' for t in SCALE_TIERS)})"]
    out: list[str] = []
    seen = []
    for i, t in enumerate(tiers):
        where = f"tiers[{i}]"
        if not isinstance(t, dict) or t.get("monthly_usd") not in SCALE_TIERS:
            out.append(f"{where}.monthly_usd is one of {', '.join(map(str, SCALE_TIERS))}")
            continue
        usd = t["monthly_usd"]
        seen.append(usd)
        fits = t.get("fits_usd")
        if not _number(fits) or fits < 0 or fits > usd + 0.5:
            out.append(f"tier ${usd:,}: fits_usd is how much of it the evidence absorbs, "
                       "0 to the tier")
            continue
        lo, mid, hi = t.get("sales_low"), t.get("sales_mid"), t.get("sales_high")
        if not (all(_number(x) for x in (lo, mid, hi)) and lo <= mid <= hi):
            out.append(f"tier ${usd:,}: sales_low ≤ sales_mid ≤ sales_high are required — "
                       "a forecast is a range")
        if t.get("basis") not in ("acos", "tacos", "payback"):
            out.append(f"tier ${usd:,}: basis is acos, tacos or payback — the efficiency "
                       "the tier is held to")
        fc = t.get("forecast_claim")
        if fc not in claims:
            out.append(f"tier ${usd:,}: forecast_claim names the tested forecast claim")
        elif claims[fc].get("kind") != "forecast":
            out.append(f"tier ${usd:,}: {fc} is not a forecast claim")
        if fits + 1 < usd and not _text(t.get("binding")):
            out.append(f"tier ${usd:,} does not fill: binding says what stops it (search "
                       "volume, stock, efficiency) — never pad a tier")
        tier_moves = _ids(t.get("moves"))
        for ref in tier_moves:
            if ref not in moves:
                out.append(f"tier ${usd:,} names move {ref!r}, which is not in moves")
        if fits > 0.5 and not tier_moves:
            out.append(f"tier ${usd:,}: moves names the changes that spend it")
        spend = sum(float((moves[r].get("expected_monthly") or {}).get("spend") or 0)
                    for r in tier_moves if r in moves)
        if fits > 0.5 and tier_moves and abs(spend - fits) > max(0.15 * fits, 250):
            out.append(f"tier ${usd:,}: its moves spend ${spend:,.0f} a month but the tier "
                       f"says ${fits:,.0f} fits; they must agree within 15%")
    if sorted(seen) != sorted(SCALE_TIERS):
        out.append("tiers must answer each of " + ", ".join(f"${t:,}" for t in SCALE_TIERS)
                   + " once")
    return out


# ── the playbook ────────────────────────────────────────────────────────────────

#: What a verdict must rest on: the kinds of claim that can carry it, and
#: whether that claim must have been tested. Whatever the kind, the claim
#: carrying a verdict rests on the account's data (a receipt or the platform's
#: pull): a web page or the owner's word shows nothing about what the account
#: does.
VERDICT_RESTS_ON = {
    "working": (("works",), True),
    "not_working": (("fix", "risk"), True),
    "missed": (("opportunity", "fix", "risk"), False),
    "misapplied": (("fix", "risk"), False),
    "unproven": (CLAIM_KINDS, False),
}


def _unreachable(tactic: PB.Tactic, offered: set[str]) -> str:
    if tactic.unseen:
        return tactic.unseen
    return "the connected data source does not offer: " + "; ".join(
        BY_CAPABILITY[n].label for n in tactic.needs if n not in offered)


def _data_backed(claim: dict) -> bool:
    ev = claim.get("evidence")
    return isinstance(ev, list) and any(
        isinstance(e, dict) and (e.get("receipt") or e.get("artifact")) for e in ev)


def _tested(claim: dict) -> bool:
    t = claim.get("test")
    return isinstance(t, dict) and _text(t.get("method")) and _text(t.get("result"))


def _check_playbook(pb, claims: dict, offered: set[str], owner_count: int) -> list[str]:
    """How the account is run, read from its data: a verdict on every tactic
    the data can reach, each resting on claims, and the strategy those tactics
    add up to beside what the owner says they want."""
    if not isinstance(pb, dict):
        return ["playbook is required: {strategy, tactics} — how this account is run. Give "
                "every tactic in the playbook (skill ppc-playbook) a verdict from the data: "
                + ", ".join(PB.VERDICTS)]
    out: list[str] = []
    tactics = pb.get("tactics")
    if not isinstance(tactics, list):
        out.append("playbook.tactics is required: [{id, verdict, why, claims}], one per "
                   "tactic the connected data can reach")
        tactics = []
    verdicts: dict[str, str] = {}
    named: set[str] = set()
    for i, t in enumerate(tactics):
        where = f"playbook.tactics[{i}]"
        if not isinstance(t, dict) or not isinstance(t.get("id"), str) \
                or t["id"] not in PB.BY_TACTIC:
            out.append(f"{where}.id is a tactic of the playbook (t.cut_bleeders, t.harvest, "
                       "…; skill ppc-playbook lists all of them)")
            continue
        key = t["id"]
        where = f"playbook tactic {key}"
        if key in named:
            out.append(f"{where} appears twice")
            continue
        named.add(key)
        verdict = t.get("verdict")
        if not isinstance(verdict, str) or verdict not in PB.VERDICTS:
            out.append(f"{where}.verdict is one of {', '.join(PB.VERDICTS)}")
            continue
        verdicts[key] = verdict
        tactic = PB.BY_TACTIC[key]
        if not _line(t.get("why"), 300):
            out.append(f"{where}.why is required (≤300 chars): what the data showed, in a "
                       f"sentence the owner can read; {ONE_LINE}")
        cited = _ids(t.get("claims"))
        for ref in cited:
            if ref not in claims:
                out.append(f"{where} names claim {ref!r}, which is not in claims")
        cited = [claims[c] for c in cited if c in claims]
        if not PB.reachable(tactic, offered):
            if verdict != "not_assessed":
                out.append(f"{where} cannot be judged: {_unreachable(tactic, offered)}. Its "
                           "verdict is not_assessed")
            continue
        if verdict == "not_assessed":
            # The source says it offers the data; whether this account has it
            # is what a pull says. A seat that asked and got nothing says so.
            if not _line(t.get("tried"), 300):
                out.append(f"{where} is not_assessed, but the connected source offers what "
                           f"it needs ({tactic.look}). Pull it and give a verdict. If you "
                           "asked and the account has no such data, say so in tried (≤300 "
                           "chars): what you asked the source for and what came back")
            continue
        if verdict == "not_applicable":
            continue
        kinds, must_test = VERDICT_RESTS_ON[verdict]
        carrying = [c for c in cited if c.get("kind") in kinds and _data_backed(c)]
        if not carrying:
            # A verdict nothing carries is not a tactic in use: no strategy
            # may be read from it.
            verdicts.pop(key, None)
            kind = "" if verdict == "unproven" else f" of kind {' or '.join(kinds)}"
            out.append(f"{where} is {verdict} ({PB.VERDICT_MEANS[verdict]}): claims must "
                       f"name a claim{kind} that shows it from the account's data "
                       "(evidence citing a receipt or the platform's pull, not only a "
                       "published source or the owner's answer)")
        elif must_test and not any(_tested(c) for c in carrying):
            out.append(f"{where} is {verdict}: a claim it names must rest on the account's "
                       "data and carry test {method, result} — the before and after of the "
                       "change, or the comparison inside the account, that shows it. "
                       "Without one the verdict is unproven")
    missing = [t.key for t in PB.TACTICS if t.key not in named and PB.reachable(t, offered)]
    if missing:
        more = f" and {len(missing) - 8} more" if len(missing) > 8 else ""
        out.append(f"playbook.tactics has no verdict for {len(missing)} "
                   f"tactic{'' if len(missing) == 1 else 's'} the connected data can reach: "
                   f"{', '.join(missing[:8])}{more}. Give each one; not_applicable is a "
                   "verdict, and so is not_assessed with what you tried")
    out += _check_strategy(pb.get("strategy"), verdicts, owner_count)
    return out


def _check_strategy(st, verdicts: dict[str, str], owner_count: int) -> list[str]:
    if not isinstance(st, dict):
        return ["playbook.strategy is required: {primary, also, why, goal, goal_owner, fit, "
                "fit_why} — the strategy the tactics in use add up to, beside what the "
                "owner wants"]
    out: list[str] = []
    served = PB.strategies_in_use(verdicts)
    primary, also = st.get("primary"), st.get("also")
    also = [] if also is None else also
    if not isinstance(also, list) or len(also) > 2 or \
            any(not isinstance(a, str) or a not in PB.BY_STRATEGY for a in also) or \
            len(set(also)) != len(also) or (isinstance(primary, str) and primary in also):
        out.append("playbook.strategy.also is up to two more strategies of the playbook "
                   "(s.efficiency, s.scale, …), each named once and none of them the "
                   "primary")
        also = []
    known = isinstance(primary, str) and primary in PB.BY_STRATEGY
    if primary is None:
        if served:
            out.append("playbook.strategy.primary is required: tactics are in use, so name "
                       "the strategy most of them serve (one of "
                       + ", ".join(sorted(served)) + ")")
    elif not known:
        out.append("playbook.strategy.primary is a strategy of the playbook (s.efficiency, "
                   "s.scale, …), or null when no tactic is in use")
    for key in ([primary] if known else []) + list(also):
        if key in served:
            continue
        serving = [t.key for t in PB.TACTICS if key in t.strategies and not t.unseen]
        if not serving:
            out.append(f"playbook.strategy names {key}, which one account's data cannot "
                       "show: every tactic that serves it lies outside the account. Name a "
                       "strategy the tactics in use serve, and put this one in questions "
                       "for the owner if it matters")
        else:
            out.append(f"playbook.strategy names {key}, but no tactic that serves it is "
                       f"judged in use ({', '.join(serving)}). A strategy is read from the "
                       "tactics the account uses, not asserted")
    if not _line(st.get("why"), 500):
        out.append("playbook.strategy.why is required (≤500 chars): what in the account "
                   f"shows this is how it is run; {ONE_LINE}")
    if st.get("goal") not in (None, ""):
        out.append("playbook.strategy.goal is not yours to write: the page quotes the "
                   "owner's own answer, the owner_inputs entry goal_owner points to. "
                   "Remove goal")
    fit = st.get("fit")
    owner = st.get("goal_owner")
    if not isinstance(fit, str) or fit not in PB.FITS:
        out.append("playbook.strategy.fit is matches, conflicts or unknown: whether the "
                   "account is built for what the owner wants")
    elif fit != "unknown":
        if not (isinstance(owner, int) and not isinstance(owner, bool)
                and 0 <= owner < owner_count):
            out.append(f"playbook.strategy.fit is {fit}, so goal_owner is required: the "
                       "index of the owner_inputs answer in which the owner says what they "
                       "want. If the owner has not said, fit is unknown")
        if primary is None:
            out.append(f"playbook.strategy.fit is {fit}, but no strategy is named: with no "
                       "tactic in use there is nothing to set beside the owner's goal, and "
                       "fit is unknown")
    elif owner is not None:
        out.append("playbook.strategy.goal_owner is given only when fit is matches or "
                   "conflicts; with fit unknown, leave it out")
    if not _line(st.get("fit_why"), 400):
        out.append("playbook.strategy.fit_why is required (≤400 chars): why the strategy "
                   f"matches or conflicts with the goal, or what to ask to find out; "
                   f"{ONE_LINE}")
    return out


def _check_worry(worry, told, claims: dict) -> list[str]:
    """The direct answer to what the owner said worries them most: from the
    account's data, or an honest statement that the data cannot tell."""
    if worry is None:
        return []
    shape = ("answer.worry answers what the owner said worries them most: {owner: the "
             "index of that owner_inputs answer, response (≤400 chars, one line): what the "
             "data says about it, claims: the claims that show it from the account's "
             "data}. If the connected data cannot tell, say so in response with "
             "\"answered\": false and no claims. Leave worry out if they named none")
    if not isinstance(worry, dict):
        return [shape]
    asked = worry.get("owner")
    if not (isinstance(asked, int) and not isinstance(asked, bool)
            and isinstance(told, list) and 0 <= asked < len(told)) \
            or not _line(worry.get("response"), 400) \
            or worry.get("answered") not in (None, True, False):
        return [shape]
    cited = _ids(worry.get("claims"))
    if worry.get("answered") is False:
        return [] if not cited else [
            "answer.worry says the data cannot tell (answered: false) and names claims: "
            "either the claims answer the worry, or there are none"]
    out = [f"answer.worry names claim {ref!r}, which is not in claims"
           for ref in cited if ref not in claims]
    if not any(_data_backed(claims[c]) for c in cited if c in claims):
        out.append(shape)
    return out


def playbook_view(report: dict) -> dict | None:
    """The playbook section as the pages show it: the strategy, then the
    tactics grouped by verdict with the ones worth the most first."""
    pb = report.get("playbook")
    if not isinstance(pb, dict) or not isinstance(pb.get("tactics"), list):
        return None
    by = claims_by_id(report)
    groups: dict[str, list[dict]] = {v: [] for v in PB.VERDICTS}
    for t in pb["tactics"]:
        tactic = PB.BY_TACTIC.get(t.get("id")) if isinstance(t, dict) else None
        if tactic is None or t.get("verdict") not in groups:
            continue
        kinds = VERDICT_RESTS_ON.get(t["verdict"], ((), False))[0]
        usd = [abs(by[c]["monthly_usd"]) for c in _ids(t.get("claims"))
               if c in by and by[c].get("kind") in kinds
               and _number(by[c].get("monthly_usd"))]
        groups[t["verdict"]].append({
            "id": tactic.key, "title": tactic.title,
            "why": _sentence(t.get("why")), "tried": _sentence(t.get("tried")),
            "monthly_usd": max(usd) if usd else None, "claims": _ids(t.get("claims")),
            "strategies": [PB.BY_STRATEGY[s].title for s in tactic.strategies]})
    for items in groups.values():
        items.sort(key=lambda x: (-(x["monthly_usd"] or 0), x["title"]))
    st = pb.get("strategy") if isinstance(pb.get("strategy"), dict) else {}
    named = [PB.BY_STRATEGY[k] for k in [st.get("primary"), *(st.get("also") or [])]
             if isinstance(k, str) and k in PB.BY_STRATEGY]
    told = report.get("owner_inputs")
    owner = st.get("goal_owner")
    sourced = isinstance(owner, int) and not isinstance(owner, bool) \
        and isinstance(told, list) and 0 <= owner < len(told) \
        and isinstance(told[owner], dict)
    # The goal the page shows is the owner's own answer, never a seat's
    # wording of it.
    return {"strategies": named, "why": _sentence(st.get("why")),
            "goal": _sentence(told[owner].get("answer")) if sourced else "",
            "fit": st.get("fit") if st.get("fit") in PB.FITS else "unknown",
            "fit_why": _sentence(st.get("fit_why")), "groups": groups}


def _sentence(value) -> str:
    """Report text as one sentence without its closing mark, so a page can
    close it once: "why?" and "why." both read right."""
    return " ".join(str(value or "").split()).rstrip(".")


def _needs(why: str) -> str:
    """The platform's reason a tactic could not be read, as what would read it."""
    prefix = "the connected data source does not offer: "
    return "needs " + why[len(prefix):] if why.startswith(prefix) else why


def _band_target(band: dict):
    """A band's target; a report accepted before 1.5.1 called it affordable_acos."""
    return band.get("target_acos", band.get("affordable_acos"))


def _lower(text: str) -> str:
    """A sentence's first letter lowered to follow a colon; an acronym is kept."""
    return text if text[1:2].isupper() else text[:1].lower() + text[1:]


def _close(text: str) -> str:
    return text if text.endswith(("?", "!")) else text + "."


FIT_SAYS = {"matches": "The account is built for that.",
            "conflicts": "The account is not built for that.",
            "unknown": "We could not tell whether the account is built for what you want."}


def _playbook_lines(report: dict) -> list[str]:
    view = playbook_view(report)
    if view is None:
        return []
    out = ["## How this account is run", ""]
    if view["strategies"]:
        first, rest = view["strategies"][0], view["strategies"][1:]
        out.append(f"**The strategy the data shows: {first.title}.** {first.summary}"
                   + (" Also: " + "; ".join(s.title for s in rest) + "." if rest else ""))
    else:
        out.append("**No strategy shows in the data.** None of the tactics we could check "
                   "is in use.")
    if view["why"]:
        out.append(_close(view["why"]))
    out.append("")
    goal = f"**What you told us you want:** {_close(view['goal'])} " if view["goal"] else ""
    out += [f"{goal}**{FIT_SAYS[view['fit']]}** {_close(view['fit_why'])}", ""]
    off = [t for t, _ in _avoid_terms(report)]
    groups = {k: [x for x in v if not any(_mentions(x["title"], t) for t in off)]
              for k, v in view["groups"].items()}
    view = {**view, "groups": groups}
    for verdict, label in PB.GROUPS:
        items = view["groups"][verdict]
        if not items:
            continue
        out += [f"### {label}", ""]
        out += [f"- **{x['title']}.** {_close(x['why'])}"
                + (f" About {_money(x['monthly_usd'])} a month."
                   if x["monthly_usd"] and x["monthly_usd"] >= 0.5 else "")
                for x in items]
        out.append("")
    if view["groups"]["not_applicable"]:
        out += ["**Does not apply here:** " + "; ".join(
            x["title"] for x in view["groups"]["not_applicable"]) + ".", ""]
    if view["groups"]["not_assessed"]:
        out += ["**Next to check:**", ""]
        out += [f"- {x['title']}: {_close(_needs(x['why']))}"
                + (f" We asked: {_close(x['tried'])}" if x["tried"] else "")
                for x in view["groups"]["not_assessed"]]
        out.append("")
    return out


# ── the review ──────────────────────────────────────────────────────────────────

CRITERIA = ("R1", "R2", "R3", "R4", "R5", "R6", "R7", "R8", "R9", "R10", "R11", "R12", "R13",
            "R14", "R15", "R16", "R17")
CRITERIA_TITLES = {
    "R1": "Knows the business", "R2": "Right yardstick", "R3": "Traceable",
    "R4": "Statistically sound", "R5": "Incremental", "R6": "Sees the demand",
    "R7": "Sees the constraints", "R8": "Executable", "R9": "Honest",
    "R10": "Tells a story", "R11": "Reads the playbook", "R12": "Follows the owner",
    "R13": "Tells him something new", "R14": "Numbers agree",
    "R15": "Read in five minutes", "R16": "Says what to do and why",
    "R17": "Plain words, every slide earns its place"}
#: A re-derived number within this of the reported one matches.


def check_review(raw: bytes | str, subject: bytes | str | None = None) -> dict:
    """A review's rubric, or every reason it cannot be accepted. Which version it
    reviews, who may write it, and whether its re-derived numbers agree with the
    report's are the platform's to hold (yaaf's review primitive), before this
    is asked; this holds what is the playbook's: every criterion, each judged and
    explained, a pass with no failed criterion, and a summary."""
    try:
        review = json.loads(raw)
    except (TypeError, ValueError, RecursionError) as exc:
        raise ReportProblem([f"{REVIEW} is not valid JSON ({exc})"]) from None
    if not isinstance(review, dict):
        raise ReportProblem([f"{REVIEW} must be one JSON object"])
    out: list[str] = []
    verdict = review.get("verdict")
    crit = review.get("criteria")
    if not isinstance(crit, dict):
        out.append(f"criteria is required: R1-{CRITERIA[-1]}, each {{verdict, note}}")
        crit = {}
    for r in CRITERIA:
        v = crit.get(r)
        if not isinstance(v, dict) or v.get("verdict") not in ("pass", "fail", "n/a") or \
                not _text(v.get("note")):
            out.append(f"criteria.{r} ({CRITERIA_TITLES[r]}) needs verdict pass, fail or n/a "
                       "and a note saying what was checked")
    if verdict == "pass":
        failed = [r for r in CRITERIA if isinstance(crit.get(r), dict)
                  and crit[r].get("verdict") == "fail"]
        if failed:
            out.append(f"a pass with failed criteria ({', '.join(failed)}) is a return")
    out += _check_review_slides(review, subject)
    if not _text(review.get("summary"), 2000):
        out.append("summary is required (≤2000 chars): what must change, or why it passes")
    if out:
        raise ReportProblem(out)
    return review


def _check_review_slides(review: dict, subject) -> list[str]:
    """The reviewer walks the deck slide by slide: each one's figures traced
    to its claims and set beside the same fact on other slides."""
    try:
        deck = json.loads(subject).get("deck") if subject is not None else None
    except (TypeError, ValueError, AttributeError, RecursionError):
        deck = None
    ids = [s["id"] for s in deck.get("slides") if isinstance(s, dict)
           and isinstance(s.get("id"), str)] \
        if isinstance(deck, dict) and isinstance(deck.get("slides"), list) else []
    slides = review.get("slides")
    if slides is None and not ids:
        return []
    if not isinstance(slides, list):
        return ["slides is required: one {id, verdict: ok|fix, note} for each slide of the "
                "deck you reviewed. The note says which figures you traced to which claim, "
                "and what does not agree"]
    out, seen = [], {}
    for i, s in enumerate(slides):
        if not isinstance(s, dict) or not _text(s.get("id"), 16) \
                or s.get("verdict") not in ("ok", "fix") or not _text(s.get("note"), 400):
            out.append(f"slides[{i}] needs id, verdict (ok or fix) and a note (≤400) saying "
                       "what was traced")
            continue
        seen[s["id"]] = s["verdict"]
    missing = [i for i in ids if i not in seen]
    if missing:
        out.append(f"slides does not cover {', '.join(missing[:12])}: every slide of the deck "
                   "is checked, one by one")
    to_fix = [i for i, v in seen.items() if v == "fix"]
    if review.get("verdict") == "pass" and to_fix:
        out.append(f"a pass with slides still to fix ({', '.join(to_fix[:12])}) is a return")
    return out


# ── the readable page ───────────────────────────────────────────────────────────


def _money(value) -> str:
    if not _number(value):
        return "—"
    sign = "-" if value < 0 else ""
    return f"{sign}${abs(value):,.0f}"


def _pct(value) -> str:
    if isinstance(value, list) and len(value) == 2:
        return f"{value[0]:.0f}–{value[1]:.0f}%"
    return f"{value:.1f}%" if _number(value) else "—"


DRAFT = ("**Draft — not yet reviewed.** A separate reviewer has not yet re-derived the "
         "numbers and graded this audit; treat every figure as provisional.")


def owner_worry(report: dict) -> dict | None:
    """What the owner said worries them most, and the audit's direct answer."""
    worry = (report.get("answer") or {}).get("worry")
    told = report.get("owner_inputs") or []
    if not isinstance(worry, dict) or not isinstance(worry.get("owner"), int) \
            or not 0 <= worry["owner"] < len(told):
        return None
    said = told[worry["owner"]]
    return {"said": _close(_sentence(said.get("answer") if isinstance(said, dict) else "")),
            "response": _close(_sentence(worry.get("response"))),
            "label": "What would tell us" if worry.get("answered") is False
                     else "What the data says"}


def claims_by_id(report: dict) -> dict:
    return {c["id"]: c for c in report.get("claims") or []}


def render(report: dict, reviewed: bool = False) -> str:
    """The readable audit, from the checked one."""
    by = claims_by_id(report)
    w = report["window"]
    a = report["answer"]
    deck = report.get("deck") if isinstance(report.get("deck"), dict) else {}
    name = deck.get("title") or report.get("account") or "the account"
    out = [f"# Amazon advertising audit — {name}", "",
           f"{w['start']} to {w['end']}"
           + (f" · {report['marketplace']}" if report.get("marketplace") else "")
           + f" · {report['account_type']} account", ""]
    if not reviewed:
        out += [DRAFT, ""]
    out += ["## The answer", "", a["headline"].strip(), ""]
    for cid in a["top"]:
        c = by[cid]
        out.append(f"- **{c['statement']}**"
                   + (f" — about {_money(c['monthly_usd'])} a month"
                      if _number(c.get("monthly_usd")) else ""))
    out += ["", f"**More money:** {a['scale']}", ""]
    worry = owner_worry(report)
    if worry:
        out += [f"**You told us what worries you most:** {worry['said']}",
                f"**{worry['label']}:** {worry['response']}", ""]
    out += ["## Your business", "", report["business"]["portrait"].strip(), ""]
    econ = report["economics"]
    # When the owner gave his own target, the page judges against it and says
    # nothing about what a sale could cost him.
    owned = any(isinstance(b, dict) and b.get("owner") is not None for b in econ["bands"])
    out += (["## Your target, beside today", "",
             "| Campaign job | ACoS today | Your target | Note |", "|---|---|---|---|"] if owned
            else ["## ACoS today, beside the range we judge it by", "",
                  "| Campaign job | ACoS today | Range | How we know |", "|---|---|---|---|"])
    for b in econ["bands"]:
        # In his table, a row that is not his target says whose it is.
        ours = " (our range, not your target)" if owned and b.get("owner") is None else ""
        out.append(f"| {b['job']} | {_pct(b['today_acos'])} | {_pct(_band_target(b))}{ours} "
                   f"| {b['basis']} |")
    out.append("")
    if econ.get("note"):
        out += [econ["note"], ""]
    out += _playbook_lines(report)
    for ch in report["chapters"]:
        out += [f"## {ch['title']}", "", f"*{ch['takeaway']}*", ""]
        for cid in ch["claims"]:
            out += _claim_lines(by[cid])
        out.append("")
    tiers = report.get("tiers") or []
    moves = {m["id"]: m for m in report.get("moves") or []}
    if tiers:
        out += ["## Where more money would go", "",
                "| Extra a month | Fits | Sales it buys | ACoS | TACoS | Held to |",
                "|---|---|---|---|---|---|"]
        for t in tiers:
            out.append(f"| {_money(t['monthly_usd'])} | {_money(t['fits_usd'])} | "
                       f"{_money(t['sales_low'])}–{_money(t['sales_high'])} | "
                       f"{_pct(t.get('acos'))} | {_pct(t.get('tacos'))} | {t['basis']} |")
        out.append("")
        for t in tiers:
            if t.get("binding"):
                out.append(f"- **{_money(t['monthly_usd'])}:** {t['binding']}")
        out.append("")
    if moves:
        out += ["## The plan", "",
                "| Week | Change | Today | Set to | Why | Check | Stop if |",
                "|---|---|---|---|---|---|---|"]
        for m in sorted(moves.values(), key=lambda m: (m["week"], m["id"])):
            ent = m.get("entity") or {}
            what = f"{m['action'].replace('_', ' ')}: {ent.get('name') or m.get('what', '')}"
            out.append(f"| {m['week']} | {what} | {m.get('today', '—')} | "
                       f"{m.get('change_to', '—')} | {m['why']} | "
                       f"day {m['check']['day']}: {m['check']['expect']} | {m['stop_rule']} |")
        out.append("")
    if report.get("leave_alone"):
        out += ["## Working — leave it alone", ""]
        out += [f"- **{x['what']}** {x['checked']}" for x in report["leave_alone"]]
        out.append("")
    if report.get("not_covered"):
        # A gap is never printed as a gap: it is what would let us see more.
        out += ["## What would let us see more", ""]
        out += [f"- **{x.get('title') or x['area']}.** {_close(_sentence(x['why']))}"
                + (f" What would answer it: {_lower(_sentence(x['would_answer']))}."
                   if x.get("would_answer") else "")
                for x in report["not_covered"]]
        out.append("")
    if report.get("assumptions") or report.get("owner_inputs"):
        out += ["## Assumptions and what you told us", ""]
        out += [f"- *Assumed:* {x['what']}" + (f" = {x['value']}" if x.get("value") else "")
                + f". {x['why']}" for x in report.get("assumptions") or []]
        out += [f"- *You told us:* {x['question']} — {x['answer']}"
                for x in report.get("owner_inputs") or []]
        out.append("")
    if report.get("questions"):
        out += ["## Questions that would sharpen this", ""]
        out += [f"- {q.get('question')} {q.get('why', '')}" for q in report["questions"]
                if isinstance(q, dict)]
        out.append("")
    return "\n".join(out)


def _claim_lines(c: dict) -> list[str]:
    worth = f" About {_money(c['monthly_usd'])} a month." if _number(c.get("monthly_usd")) else ""
    t = c.get("test") or {}
    tested = f" *How we checked:* {t['method']} → {t['result']}." if t.get("method") else ""
    falsifier = f" *Would change our mind:* {c['falsifier']}." if c.get("falsifier") else ""
    return [f"- **{c['statement']}**{worth} ({c['confidence']} confidence).{tested}{falsifier}"]


# ── the shape every seat is told ────────────────────────────────────────────────


def _contract() -> str:
    actions = "|".join(MOVE_ACTIONS)
    tiers = "|".join(map(str, SCALE_TIERS))
    fits = "|".join(f'"{f}"' for f in PB.FITS)
    verdicts = "|".join(f'"{v}"' for v in PB.VERDICTS)
    return "\n".join([
        '{"account", "marketplace", "account_type": "seller"|"vendor", '
        '"window": {"start": "YYYY-MM-DD", "end": "YYYY-MM-DD"},',
        ' "answer": {"headline", "top": [1-3 claim ids], "scale": "one line", "worry": '
        '{"owner": <owner_inputs index>, "response", "claims": [...]} (when the owner '
        'named a worry: answer it from the data, or "answered": false and no claims)},',
        ' "business": {"portrait", "claims": [...], "trend"},',
        ' "economics": {"bands": [{"job": "all"|"defend"|"acquire"|"conquest"|"launch", '
        '"today_acos": %, "target_acos": % or [low, high], "basis", "owner" (his own '
        'target)}], "claims": [...], "note"},',
        ' "chapters": [{"title", "takeaway", "claims": [...]}],',
        ' "claims": [{"id": "C1", "kind": "fix"|"opportunity"|"risk"|"works"|"context"|'
        '"forecast", "area": <an area above>, "statement", "monthly_usd": number|null, '
        '"confidence": "high"|"medium"|"low", "evidence": [{"receipt": id | "artifact": '
        '"ppc-data.json" | "owner": <owner_inputs index> | "source": url (context only), '
        '"fields": [Amazon fields used], "script": "analysis/x.py", "note"}], '
        '"test": {"method", "result"} (required at $1,000+/month and for forecasts), '
        '"falsifier", "rows": [{...}], "sample" (waste: skill '
        'ppc-statistics), "new_buyers", "share", "excludes"}],',
        f' "moves": [{{"id": "M1", "action": {actions}, "entity": {{"type", "name", '
        '"campaign_id", "ad_group_id", "keyword_id", "target_id", "keyword_text", '
        '"match_type", "placement"}, "today", "change_to", "why", "expected_monthly": '
        '{"spend", "sales"}, "week": 1-12, "check": {"day", "expect", "metric", "op", '
        '"value", "of"}, "stop_rule", "stop": {"metric", "op", "value", "then": undo|pause, '
        '"min_clicks", "min_orders"}, "set": {"field", "from", "to"}, "schedule": '
        f'{{"off_weeks"}} (test), "claims": [...], "tier": 0 (do now) | {tiers}}}],',
        ' "profile": {' + ", ".join(f"{k}: {'|'.join(v)}" for k, v in PROFILE_DIMS.items())
        + '}, each {"value" (lifecycle: a list), "claims" | "owner"}: how the seller makes '
        'money; it picks the deck\'s slides,',
        ' "directives": [{"owner": <owner_inputs index>, "kind": '
        + "|".join(DIRECTIVE_KINDS) + ', "says", + range|topic|terms|area|goal}]: every '
        'answer the owner gave, binding on every page,',
        ' "deck" (skill ppc-story): {"title", "headline", "accent", "lede", "told", "read", '
        '"upside", "slides": [{"id", "slot", "title", "sub", "exhibit", '
        '"takeaways", "tier", "claims", "source", "act", "leads_to"}], "plan", "asks", '
        '"gaps", "rounds"}. One fact, one number; no page prints a gap.',
        ' An Amazon change carries set, check.metric/op/value and stop as data: the '
        'fields, metrics and values are in skill ppc-execution-plan.',
        ' "playbook": {"strategy": {"primary": <strategy id>|null, "also": [≤2 strategy '
        'ids], "why", "goal_owner": <index of the owner_inputs answer that says what '
        'they want; the page quotes it>, '
        f'"fit": {fits}, "fit_why"}}, "tactics": [{{"id": <tactic id>, "verdict": '
        f'{verdicts}, "why", "claims": [...], "tried" (not_assessed only)}}]}} — one '
        "verdict per tactic the data can reach (skill ppc-playbook),",
        f' "tiers": [{{"monthly_usd": {tiers}, "fits_usd", "sales_low", "sales_mid", '
        '"sales_high", "acos", "tacos", "basis": "acos"|"tacos"|"payback", '
        '"forecast_claim": <a tested forecast claim>, "moves": [...], "binding": what stops '
        'it (if it does not fill)}] — one per tier,',
        ' "leave_alone": [{"what", "checked", "claims"}], "not_covered": [{"area", "why", '
        '"would_answer"}], "assumptions": [{"what", "value", "why"}], "owner_inputs": '
        '[{"question", "answer"}], "questions": [{"question", "why"}]}',
        "MEASURES. An ad audit, not a P&L: judge by ACoS and TACoS; no page says "
        "fees, product cost, margin or break-even. A growth goal leads with opportunity claims.",
        "Every field a claim cites must be Amazon's or computed from Amazon's alone "
        "(yaaf.ppc.fields); a value typed into a platform (target/max ACoS, tags, bid rules, "
        "cost of goods, margin) is refused wherever it appears. The owner's own answers are "
        "owner_inputs, labelled as theirs, each recorded as a directive.",
        "PLAYBOOK. For each tactic: is its situation in the data, and has the account "
        "acted on it? Every verdict but not_applicable and not_assessed names a claim on "
        "the account's data (receipt or platform pull) of a fitting kind: working: works; "
        "not_working, misapplied: fix or risk; missed: opportunity, fix or risk; unproven: "
        "any. working and not_working claims carry test. not_assessed is the platform's "
        "for a tactic the data cannot reach; for one it can, add tried (what you asked, "
        "what came back). why, tried, fit_why and the worry response are one line. A "
        "strategy needs a tactic judged in use that serves it; fit is matches or conflicts "
        "only with a strategy and goal_owner. Tactics (skill ppc-playbook maps each to "
        "its strategies): " + ", ".join(t.key for t in PB.TACTICS) + ".",
    ])


CONTRACT = _contract()
