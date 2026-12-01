"""The Amazon PPC Factory, as a yaaf factory plugin.

An audit investigates one Amazon advertising account through the data source
that holds it, and ships one reviewed story: the ACoS and TACoS it runs at
against the owner's target, how the account is run and whether
that is paying off, what works, what does not, where
10k-100k more a month would go, and a week-by-week plan.

This module is the plugin's answers to yaaf's questions. Each hook is pure; the
contract (`contract.py`) is the audit's rules, the kit (`ppckit.py`) its
arithmetic, and the adapter (`adapters/`) the one place that knows a vendor's
tool names. What makes the result trustworthy without trusting this code is
yaaf's, held for every plugin:

* receipts: every read through the gateway is recorded with the fields it
  returned, and a claim may cite only a pull on file and only fields it held;
* the review: bound to the report's exact hash, by a seat that did not publish
  it, with every load-bearing number re-derived against the report's own;
* the pages: rendered here from the accepted report, stored by the platform,
  never a seat's to write;
* the data action: reaches the account only through the gateway, only through
  the tools the chairman allows.
"""

from __future__ import annotations

import json
from datetime import timedelta

from yaaf_plugin_api import (
    Accept,
    ActionResult,
    Brief,
    Coverage,
    CoverageArea,
    FactoryPlugin,
    FieldSpec,
    Owed,
    Page,
    ReadFields,
    Refuse,
    StepState,
    ToolError,
    hook,
)

from amazon_ppc import contract as C

PROBLEM_LIMIT = 480
DATA = "ppc-data.json"
ANALYSIS = "ppc-analysis.json"
HISTORY_DAYS = 60
MEDIA = {".md": "text/markdown", ".html": "text/html", ".csv": "text/csv",
         ".json": "application/json",
         ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"}
RECEIPT_FIELDS = 400


def _problems(problems) -> list[str]:
    """Every reason, each short enough to be one: a refusal is read by an agent."""
    out = []
    for p in problems:
        text = str(p).strip()
        out.append(text if len(text) <= PROBLEM_LIMIT else text[:PROBLEM_LIMIT - 1] + "…")
    return out or ["the report was not accepted"]


def _reach(ctx) -> dict[str, bool]:
    """Which parts of the audit the connected data can reach, from the
    capabilities yaaf read off the tools the chairman allows."""
    return {sec["key"]: bool(sec["available"])
            for sec in C.coverage(set(ctx.coverage.capabilities))["sections"]}


def field_names(result) -> list[str]:
    """The keys of the records a tool returned, from its structured or text
    content: what a claim may say it used."""
    found: list[str] = []
    seen: set[str] = set()

    def walk(node, depth: int) -> None:
        if depth > 6 or len(found) >= RECEIPT_FIELDS:
            return
        if isinstance(node, dict):
            for k, v in node.items():
                if isinstance(k, str) and k not in seen:
                    seen.add(k)
                    found.append(k)
                walk(v, depth + 1)
        elif isinstance(node, list):
            for item in node[:50]:
                walk(item, depth + 1)

    if not isinstance(result, dict):
        return found
    walk(result.get("structuredContent"), 0)
    for block in result.get("content") or [] if isinstance(result.get("content"), list) else []:
        text = block.get("text") if isinstance(block, dict) else None
        if isinstance(text, str):
            try:
                walk(json.loads(text), 0)
            except (ValueError, RecursionError):
                continue
    return found


class AmazonPPC(FactoryPlugin):
    # ── what the data can reach ──────────────────────────────────────────────

    @hook.classify_tools
    def capabilities(self, tools):
        offered: set[str] = set()
        for t in tools:
            offered |= C.tool_capabilities(t.name, t.description)
        cov = C.coverage(offered)
        areas = []
        for s in cov["sections"]:
            note = ("thinner without " + ", ".join(s["thinner_without"])
                    if s["available"] and s["thinner_without"]
                    else "" if s["available"]
                    else "no " + ", ".join(s["missing"]).lower())
            areas.append(CoverageArea(s["key"], bool(s["available"]), note[:300]))
        return Coverage(capabilities=frozenset(offered), areas=tuple(areas))

    @hook.plan_gate
    def plan(self, ctx):
        if _reach(ctx).get("baseline"):
            return []
        return [Owed("ads_data", "no advertising data yet: none of the connected sources' "
                                 "tools offers ad performance, so there is nothing to audit "
                                 "and nothing to plan. The chairman connects one under "
                                 "Settings, Data sources.")]

    @hook.setup_step("ads_data")
    def ads_data(self, ctx):
        reach = _reach(ctx)
        if reach.get("baseline"):
            return StepState(True, f"Enough data for {sum(reach.values())} of {len(reach)} "
                                   "parts of the audit.")
        return StepState(False, "Connect the data source that holds the advertising account: "
                                "nothing can be audited until one offers ad performance.")

    # ── what every seat reads ────────────────────────────────────────────────

    @hook.brief
    def brief(self, ctx):
        cov = C.coverage(set(ctx.coverage.capabilities))
        lines = [f"  - {sec['key']}: " + (
            "reachable" + (f" (thinner without {', '.join(sec['thinner_without'])})"
                           if sec["thinner_without"] else "")
            if sec["available"] else
            f"NOT REACHABLE (no {', '.join(sec['missing']).lower()})")
            for sec in cov["sections"]]
        mode = "AUDIT" if ctx.mode == "audit" else ctx.mode.upper()
        return Brief(
            f"AMAZON PPC FACTORY, {mode}. You investigate this account the way a senior "
            "Amazon strategist would. Your skills hold the playbook: load ppc-audit-runbook "
            "first, then each reference when the runbook points to it. There is no fixed list "
            "of findings: ask questions, pull the data that answers them, compute, try to "
            "prove yourself wrong, then write the claim. The owner's answers bind the audit: "
            "record each as a directive and read them back to him before any analysis.\n\n"
            "TOOLS: plugin_file(name='kit') writes the kit into your workspace; compute "
            "with it so every seat gets the "
            "same number. data_fetch pulls to disk and returns a receipt: cite it. "
            "plugin_action(name='analysis') pulls the account and runs a first pass of "
            f"standard checks into {DATA} and {ANALYSIS}: leads to test, never findings by "
            f"themselves; {DATA} may be cited as evidence. {ANALYSIS} also holds a first "
            "reading of the playbook: load ppc-playbook before you judge any of it.\n\n"
            "WHAT THE CONNECTED DATA CAN REACH. A claim about an area NOT REACHABLE is "
            "refused.\n"
            + "\n".join(lines) + "\n\n"
            f"THE REPORT: publish {C.REPORT} with artifact_put. It is checked, and its pages "
            "are rendered as a draft; they become final when a different seat publishes a "
            f"passing {C.REVIEW} (skill ppc-review-rubric), naming the report's sha256 as "
            "subject_sha256 and re-deriving every load-bearing claim as {claim, value}. "
            "Shape:\n" + C.CONTRACT.replace(
                "The owner's own answers are owner_inputs, labelled as his.",
                "The owner's own answers are owner_inputs, labelled as theirs."))

    # ── the report and its review ────────────────────────────────────────────

    @hook.check_artifact(C.REPORT)
    def check_report(self, ctx, upload):
        def receipt(rid):
            r = ctx.receipt(rid)
            if r is None:
                return None
            return {"fields": set(r.fields) if r.fields is not None else None, "tool": r.tool}

        platform = {a.name for a in ctx.artifacts if a.by_platform
                    and a.name in C.CITABLE_ARTIFACTS}
        try:
            audit = C.check_report(upload.data, set(ctx.coverage.capabilities),
                                   receipts=receipt, artifacts=platform, today=ctx.today)
        except C.ReportProblem as exc:
            return Refuse(_problems(exc.problems))
        except (ValueError, TypeError, RecursionError, UnicodeDecodeError) as exc:
            return Refuse([f"{C.REPORT} could not be read: {type(exc).__name__}"])
        claims = C.claims_by_id(audit)
        load_bearing = {}
        for cid in audit.get("load_bearing") or []:
            usd = (claims.get(cid) or {}).get("monthly_usd")
            load_bearing[cid] = usd if isinstance(usd, (int, float)) \
                and not isinstance(usd, bool) else None
        try:
            stored = json.dumps(audit, indent=2, ensure_ascii=False).encode("utf-8")
        except UnicodeEncodeError:
            return Refuse([f"{C.REPORT} holds text that is not valid Unicode (half of a "
                           "surrogate pair, usually a cut-off emoji): remove it"])
        return Accept(data=stored, load_bearing=load_bearing)

    @hook.check_review(C.REVIEW)
    def check_review(self, ctx, review, subject):
        try:
            C.check_review(review.data, getattr(subject, "data", None))
        except C.ReportProblem as exc:
            return Refuse(_problems(exc.problems))
        return Accept()

    @hook.render
    def render(self, ctx, accepted, reviewed):
        report = json.loads(accepted.data)
        return [Page(name, MEDIA[name[name.rfind("."):]], body)
                for name, body in C.outputs(report, reviewed)]

    # ── receipts ─────────────────────────────────────────────────────────────

    @hook.fields_of_read
    def fields(self, tool, result):
        names = field_names(result)
        return ReadFields(tuple(names)) if names else ReadFields.unknown()

    # ── the platform's own first pass ────────────────────────────────────────

    @hook.data_action("analysis")
    def analysis(self, ctx, gateway):
        from datetime import date

        from amazon_ppc import backtest, checks, forecast, playbook
        from amazon_ppc import data as D
        from amazon_ppc.adapters import AdapterError, qore

        def call(tool, arguments):
            try:
                return gateway.call(tool, arguments)
            except ToolError as exc:
                raise AdapterError(f"{tool}: {exc.message}") from None

        start, end = D.default_window(ctx.today)
        history_start = (date.fromisoformat(start) - timedelta(days=HISTORY_DAYS)).isoformat()
        market = str(((ctx.kind_state or {}).get("create") or {}).get("marketplace") or "USA")
        try:
            bundle = D.validate(qore.pull(call, start=start, end=end,
                                          history_start=history_start, marketplace=market))
        except D.BundleProblem as exc:
            return ActionResult({"read": False, "why": f"the account could not be read: {exc}"})
        result = checks.run(bundle)
        base = result["baseline"]
        pools = checks.pools(bundle)
        tested = backtest.run(bundle.get("campaign_daily"))
        plays = playbook.read(bundle)
        fc = None
        if pools and base.get("spend") and base.get("ad_sales"):
            fc = forecast.allocate(pools, {"spend": base["spend"], "ad_sales": base["ad_sales"],
                                           "total_sales": base.get("total_sales"),
                                           "ad_orders": base.get("ad_orders")},
                                   D.window_days(bundle))
            band = tested["band"]
            for tier in fc["tiers"]:
                for answer in (tier["at_acos"], tier.get("at_tacos")):
                    if answer:
                        answer["sales_low"] = round(answer["expected_sales_usd"] * (1 - band), 2)
                        answer["sales_high"] = round(answer["expected_sales_usd"] * (1 + band), 2)
        reads = checks.readings(bundle)
        analysis = {"window": bundle["window"], "marketplace": market, "source": qore.NAME,
                    "missing": bundle["missing"], "baseline": base,
                    "findings": result["findings"], "looked_at": result["looked_at"],
                    "yardsticks": result["yardsticks"], "pools": pools, "forecast": fc,
                    "backtest": tested, "playbook": plays,
                    **reads, "upside": checks.upside(result["findings"], fc, reads)}
        summary = {
            "read": True, "window": analysis["window"], "baseline": base,
            "missing": bundle["missing"],
            "findings": {k: [{"platform_id": f["platform_id"], "what": f["what"],
                              "expected_monthly_effect_usd": f["expected_monthly_effect_usd"],
                              "effect_kind": f["effect_kind"]} for f in v][:20]
                         for k, v in result["findings"].items()},
            "pools": [p["name"] for p in pools],
            "also_read": [k for k, v in reads.items() if v],
            "playbook": {"leads": [{"tactic": x["tactic"], "situation": x["situation"],
                                    "in_use": x["in_use"], "suggests": x["suggests"]}
                                   for x in plays["leads"]],
                         "not_read": [x["tactic"] for x in plays["not_read"]]},
            "files": [DATA, ANALYSIS]}
        dump = lambda body: json.dumps(body, ensure_ascii=False, default=str).encode()  # noqa: E731
        return ActionResult(json.loads(json.dumps(summary, default=str)),
                            {DATA: dump(bundle), ANALYSIS: dump(analysis)})

    # ── the project ──────────────────────────────────────────────────────────

    @hook.create_fields
    def create_fields(self):
        return [FieldSpec("marketplace", "string", "Marketplace",
                          "The Amazon marketplace the account sells in, as the data source "
                          "names it.", default="USA"),
                FieldSpec("account", "string", "Account",
                          "The advertising account to audit, if the source holds several.")]

    @hook.validate_create
    def validate_create(self, spec):
        market = spec.fields.get("marketplace")
        if not isinstance(market, str) or not market.strip() or len(market) > 20:
            return ["marketplace is the marketplace's short name, such as USA"]
        return []

    @hook.view
    def view(self, ctx):
        reach = _reach(ctx)
        report = ctx.latest(C.REPORT)
        pages = ctx.latest(C.REPORT_MD)
        state = ("ok", "Reviewed and final") if pages and report and any(
            a.name == C.REVIEW for a in ctx.artifacts) else \
            ("info", "Published, draft until reviewed") if report else \
            ("warn", "No advertising data connected yet") if not reach.get("baseline") else \
            ("info", "Data connected; the audit is under way")
        out = {"state": {"state": state[0], "text": state[1]},
               "reach": {"areas": [{"key": k, "available": v} for k, v in reach.items()]}}
        if pages:
            out["report"] = {"name": C.REPORT_MD, "version": pages.version}
        return out


plugin = AmazonPPC()
