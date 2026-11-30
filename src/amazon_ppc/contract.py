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

The readable page, the presentation and the workbook are rendered from the
accepted report (`outputs`), so they cannot say what it does not. So are the
one-page story and its presentation (`amazon_ppc.story`), from the report's
`story`: short parts in plain words (`reading_grade`), each that shows a
number naming the claims it comes from.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import date
from importlib import resources

from amazon_ppc import fields as evidence
from amazon_ppc import playbook as PB
from amazon_ppc.ppckit import SCALE_TIERS

#: The report the crew publishes, the review a different seat publishes, and
#: the readable pages the platform writes from the accepted report.
REPORT = "ppc-audit.json"
REVIEW = "ppc-audit-review.json"
REPORT_MD = "ppc-audit.md"
REPORT_DECK = "ppc-audit.html"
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
PLATFORM_PAGES = (REPORT_MD, REPORT_DECK, REPORT_WORKBOOK, REPORT_CHANGES, STORY_PAGE,
                  STORY_DECK, CHANGES_DATA, *SKILL_PAGES)

__all__ = ["SCALE_TIERS"]


def outputs(report: dict, reviewed: bool = False) -> list[tuple[str, bytes]]:
    """Everything the owner receives, rendered from one checked report. Until a
    review passes, every page says it is a draft."""
    from amazon_ppc import deck, skills, story, workbook

    return [(REPORT_MD, render(report, reviewed).encode("utf-8")),
            (REPORT_DECK, deck.render(report, reviewed).encode("utf-8")),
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
    Area("economics", "What this business can afford to pay for a sale",
         "What does an order earn after Amazon, and what ACoS can each campaign job run at?",
         ("ad_performance",), ("product_economics", "returns", "repeat_purchase",
                               "subscribe_save", "new_to_brand")),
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
    problems += _check_story(report.get("story"), by_id)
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
        return ["economics is required: what this business can afford by campaign job, "
                "beside today (bands, basis, claims)"]
    bands = econ.get("bands")
    if not isinstance(bands, list) or not bands:
        out.append("economics.bands is required: [{job, today_acos, affordable_acos, basis}]")
        bands = []
    for i, b in enumerate(bands):
        w = f"economics.bands[{i}]"
        if not isinstance(b, dict) or b.get("job") not in JOBS:
            out.append(f"{w}.job is one of {', '.join(JOBS)}")
            continue
        if not _number(b.get("today_acos")):
            out.append(f"{w}.today_acos is today's ACoS for that job (percent)")
        affordable = b.get("affordable_acos")
        if not (_number(affordable) or (isinstance(affordable, list) and len(affordable) == 2
                                        and all(_number(x) for x in affordable))):
            out.append(f"{w}.affordable_acos is a percent or a [low, high] range, derived "
                       "from this business's economics")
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
            out.append(f"{where}.line is {{label, value}}: the break-even the points are read "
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
        out += ["**Could not check:**", ""]
        out += [f"- {x['title']}: {_close(x['why'])}"
                + (f" We asked: {_close(x['tried'])}" if x["tried"] else "")
                for x in view["groups"]["not_assessed"]]
        out.append("")
    return out


# ── the review ──────────────────────────────────────────────────────────────────

CRITERIA = ("R1", "R2", "R3", "R4", "R5", "R6", "R7", "R8", "R9", "R10", "R11")
CRITERIA_TITLES = {
    "R1": "Knows the business", "R2": "Right yardstick", "R3": "Traceable",
    "R4": "Statistically sound", "R5": "Incremental", "R6": "Sees the demand",
    "R7": "Sees the constraints", "R8": "Executable", "R9": "Honest",
    "R10": "Tells a story", "R11": "Reads the playbook"}
#: A re-derived number within this of the reported one matches.


def check_review(raw: bytes | str) -> dict:
    """A review's rubric, or every reason it cannot be accepted. Which version it
    reviews, who may write it, and whether its re-derived numbers agree with the
    report's are the platform's to hold (yaaf's review primitive), before this
    is asked; this holds what is the playbook's: eleven criteria, each judged and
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
    if not _text(review.get("summary"), 2000):
        out.append("summary is required (≤2000 chars): what must change, or why it passes")
    if out:
        raise ReportProblem(out)
    return review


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
            "label": "What we could not tell" if worry.get("answered") is False
                     else "What the data says"}


def claims_by_id(report: dict) -> dict:
    return {c["id"]: c for c in report.get("claims") or []}


def render(report: dict, reviewed: bool = False) -> str:
    """The readable audit, from the checked one."""
    by = claims_by_id(report)
    w = report["window"]
    a = report["answer"]
    out = [f"# Amazon advertising audit — {report.get('account') or 'the account'}", "",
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
    out += ["## What you can afford to pay for a sale", "",
            "| Campaign job | ACoS today | Affordable | How we know |", "|---|---|---|---|"]
    for b in econ["bands"]:
        out.append(f"| {b['job']} | {_pct(b['today_acos'])} | {_pct(b['affordable_acos'])} | "
                   f"{b['basis']} |")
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
        out += ["## Not covered", ""]
        out += [f"- **{x.get('title') or x['area']}.** {x['why']}"
                + (f" Would answer it: {x['would_answer']}." if x.get("would_answer") else "")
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
        'named what worries them most: answer it from the data, or "answered": false '
        'and no claims if the data cannot tell)},',
        ' "business": {"portrait", "claims": [...]},',
        ' "economics": {"bands": [{"job": "all"|"defend"|"acquire"|"conquest"|"launch", '
        '"today_acos": %, "affordable_acos": % or [low, high], "basis"}], "claims": [...], '
        '"note"},',
        ' "chapters": [{"title", "takeaway", "claims": [...]}],',
        ' "claims": [{"id": "C1", "kind": "fix"|"opportunity"|"risk"|"works"|"context"|'
        '"forecast", "area": <an area above>, "statement", "monthly_usd": number|null, '
        '"confidence": "high"|"medium"|"low", "evidence": [{"receipt": id | "artifact": '
        '"ppc-data.json" | "owner": <owner_inputs index> | "source": url (context only), '
        '"fields": [Amazon fields used], "script": "analysis/x.py", "note"}], '
        '"test": {"method", "result"} (required at $1,000+/month and for forecasts), '
        '"falsifier", "rows": [{...}] (the proof table)}],',
        f' "moves": [{{"id": "M1", "action": {actions}, "entity": {{"type", "name", '
        '"campaign_id", "ad_group_id", "keyword_id", "target_id", "keyword_text", '
        '"match_type", "placement"}, "today", "change_to", "why", "expected_monthly": '
        '{"spend", "sales"}, "week": 1-12, "check": {"day", "expect", "metric", "op", '
        '"value", "of"}, "stop_rule", "stop": {"metric", "op", "value", "then": undo|pause, '
        '"min_clicks", "min_orders"}, "set": {"field", "from", "to"}, "schedule": '
        f'{{"off_weeks"}} (test), "claims": [...], "tier": 0 (do now) | {tiers}}}],',
        ' "story": the one page and the presentation (skill ppc-story): {"headline", '
        '"accent", "lede", "numbers", "points", "leaks", "worry", "keep", "plan", '
        '"callouts", "asks"}, each part that states a number naming its claims; grade 10 '
        'or under.',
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
        'it (required when it does not fill)}] — one per tier,',
        ' "leave_alone": [{"what", "checked", "claims"}], "not_covered": [{"area", "why", '
        '"would_answer"}], "assumptions": [{"what", "value", "why"}], "owner_inputs": '
        '[{"question", "answer"}], "questions": [{"question", "why"}]}',
        "Every field a claim cites must be Amazon's or computed from Amazon's alone "
        "(yaaf.ppc.fields); a value typed into a platform (target/max ACoS, tags, bid rules, "
        "cost of goods, margin) is refused wherever it appears. The owner's own answers are "
        "owner_inputs, labelled as theirs.",
        "PLAYBOOK. For each tactic: is its situation in the data, and has the account "
        "acted on it? Every verdict but not_applicable and not_assessed names a claim on "
        "the account's data (receipt or platform pull) of a fitting kind: working: works; "
        "not_working, misapplied: fix or risk; missed: opportunity, fix or risk; unproven: "
        "any. working and not_working claims carry test. not_assessed is the platform's "
        "for a tactic the data cannot reach; for one it can, add tried (what you asked, "
        "what came back). why, tried, fit_why and the worry response are one line. A "
        "strategy needs a tactic judged in use that serves it; fit is matches or conflicts "
        "only with a strategy and goal_owner. Tactics (id: the strategies it "
        "serves, each written s.<name>): "
        + "; ".join(f"{t.key}: {', '.join(s[2:] for s in t.strategies)}" for t in PB.TACTICS)
        + ".",
    ])


CONTRACT = _contract()
