"""The skills an audit ships, so its plan can be carried out by Claude.

An accepted report's moves become `ppc-changes.json` (the moves as data) and
four skills a person loads into Claude with an Amazon Ads connector:

* **ppc-apply** makes one week's changes: it reads each live value first and
  skips a move whose value is no longer the audit's `set.from`, shows the
  changes, asks, writes, reads back and logs.
* **ppc-checkin** reads each change on its check day and proposes its stop
  rule's action when the rule fires.
* **ppc-flip-test** runs a test that switches campaigns off and on by week,
  and reads it out.
* **ppc-listings** turns listing moves into a checklist for a person: no
  listing is changed by Claude.

Everything is rendered from the report alone, so it is deterministic and says
nothing the report does not. Until a review passes, every file says it is a
draft and the skills refuse to run. No vendor's tool is named: the skills
speak Amazon's fields and use whatever Amazon Ads connector the person has.
"""

from __future__ import annotations

import json

from amazon_ppc import contract as C

APPLY, CHECKIN, FLIP, LISTINGS = (n.removeprefix("ppc-skill-").removesuffix(".md")
                                  for n in C.SKILL_PAGES[1:])
README = C.SKILL_PAGES[0]
DATA = C.CHANGES_DATA
LOG = "ppc-change-log.csv"
ROLLOUT = "ppc-rollout.json"
#: The Amazon IDs a skill needs to find the entity each field lives on.
NEEDS_ID = {"daily_budget": ("campaign_id",), "placement_adjustment": ("campaign_id",),
            "bidding_strategy": ("campaign_id",), "bid": ("keyword_id", "target_id")}


def _cell(value) -> str:
    """Report text inside a table cell or a list line: one line, no pipes."""
    text = " ".join(str(value if value is not None else "").split())
    return text.replace("|", "/") or "—"


def _ids_for(m: dict) -> tuple[str, ...]:
    st, e = m.get("set") or {}, m.get("entity") or {}
    field = st.get("field")
    if m["action"] in ("keyword_add", "target_add", "negative_add"):
        return ("campaign_id", "ad_group_id")
    if field == "state":  # a pause or a test: the entity's own ID
        etype = str(e.get("type") or "").lower()
        return {"keyword": ("keyword_id",), "target": ("target_id",),
                "ad_group": ("ad_group_id",), "ad group": ("ad_group_id",)}.get(
            etype, ("campaign_id",))
    if m["action"] == "campaign_create":
        return ()
    return NEEDS_ID.get(field, ())


def runnable(m: dict) -> tuple[bool, str]:
    """Whether a skill may make this move, and if not, why it is done by hand."""
    if m.get("action") not in C.SET_FIELD and not (m.get("action") == "test" and m.get("set")):
        return False, "not an Amazon change a skill makes"
    if not isinstance(m.get("set"), dict) or "field" not in m["set"]:
        return False, "the report gives no structured set (field, from, to)"
    e = m.get("entity") or {}
    need = _ids_for(m)
    have = [k for k in need if e.get(k)]
    # A bid change is on a keyword or a target: one of the two IDs is enough.
    # Anything created needs every ID of the place it goes.
    either = m["action"] == "bid"
    if need and not (have if either else len(have) == len(need)):
        joiner = " or " if either else " and "
        return False, "no Amazon ID (" + joiner.join(need) + "): find it by name, by hand"
    return True, ""


def _move(m: dict) -> dict:
    ok, why = runnable(m)
    out = {k: m[k] for k in ("id", "week", "action", "entity", "set", "check", "stop",
                             "stop_rule", "schedule", "today", "change_to", "why", "claims")
           if k in m}
    out["runnable"] = ok
    if not ok:
        out["by_hand"] = why
    return out


def changes(report: dict, reviewed: bool) -> dict:
    moves = sorted((m for m in report.get("moves") or [] if isinstance(m, dict)),
                   key=lambda m: (m.get("week") or 0, str(m.get("id"))))
    return {
        "about": "The moves of one Amazon PPC audit, for the ppc-* skills. Run nothing "
                 "unless reviewed is true.",
        "account": report.get("account"), "marketplace": report.get("marketplace"),
        "window": report.get("window"),
        "reviewed": bool(reviewed),
        "percent_metrics": list(C.PERCENT_METRICS),
        "moves": [_move(m) for m in moves],
    }


# ── the text every skill shares ─────────────────────────────────────────────────


def _guard(reviewed: bool) -> str:
    if reviewed:
        return (f"Before anything else, open `{DATA}` and confirm `reviewed` is `true`. "
                "If it is not, or the file is missing, stop and say so: make no change.")
    return ("## Draft — do not run\n\nThis audit has not passed review. **Make no change to "
            "the account.** If you are asked to run this skill, say the audit is still a "
            "draft and stop. A reviewed copy of this file replaces this one.")


def _front(name: str, description: str) -> str:
    return f"---\nname: ppc-{name}\ndescription: {description}\n---\n\n"


def _who(report: dict) -> str:
    w = report.get("window") or {}
    return (f"Audit of **{_cell(report.get('account'))}** "
            f"({_cell(report.get('marketplace'))}), "
            f"{_cell(w.get('start'))} to {_cell(w.get('end'))}.")


SAFETY = """## Rules you never break

- Change only the entities in `{data}`, only the field in each move's `set`, and
  only to `set.to`. Never go past it, and never raise a budget or a bid that a
  move does not raise.
- Read before you write. If the live value is not `set.from`, skip the move and
  say what you found: someone, or an automation tool, changed it since the audit.
- Ask before writing. Show the person the table of changes and wait for a yes.
- Stop at the first error from the connector. Do not retry a write you cannot
  read back.
- Log every write and every skip in `{log}`."""


def _rule(r: dict | None) -> str:
    if not isinstance(r, dict) or "metric" not in r:
        return "—"
    unit = "%" if r.get("metric") in C.PERCENT_METRICS else ""
    of = "" if r.get("of", "entity") == "entity" else f" ({r['of'].replace('_', ' ')})"
    mins = ", ".join(f"{k.removeprefix('min_')} ≥ {r[k]}" for k in ("min_clicks", "min_orders")
                     if r.get(k) is not None)
    then = f" → {r['then']}" if r.get("then") else ""
    return _cell(f"{r['metric']}{of} {r.get('op')} {r.get('value')}{unit}"
                 + (f" once {mins}" if mins else "") + then)


def _set(st: dict | None) -> str:
    if not isinstance(st, dict):
        return "—"
    return _cell(f"{st.get('field')}: {st.get('from')} → {st.get('to')}")


# ── the skills ──────────────────────────────────────────────────────────────────


def readme(report: dict, reviewed: bool, data: dict) -> str:
    moves = data["moves"]
    auto = [m for m in moves if m["runnable"]]
    hand = [m for m in moves if not m["runnable"]]
    lines = [f"# The skills that carry out this audit\n\n{_who(report)}\n"]
    if not reviewed:
        lines.append(_guard(False).replace("this skill", "these skills") + "\n")
    lines.append(
        f"These files let Claude, with an Amazon Ads connector, make the audit's changes "
        f"safely: {len(auto)} it can make for you, {len(hand)} that a person makes by hand.\n\n"
        "## Install\n\nPut the files in your working folder like this (Claude Code reads "
        "skills from `.claude/skills/`; in the Claude app, add each as a skill):\n\n"
        "| File | Goes to |\n|---|---|\n"
        f"| `{DATA}` | your working folder, as is |\n"
        + "".join(f"| `ppc-skill-{n}.md` | `.claude/skills/ppc-{n}/SKILL.md` |\n"
                  for n in (APPLY, CHECKIN, FLIP, LISTINGS))
        + "\n## Use them in this order\n\n"
        f"1. **ppc-{APPLY}** each week: makes that week's changes, after you say yes.\n"
        f"2. **ppc-{CHECKIN}** on the check days it schedules: is each change doing what "
        "the audit expected? If not, it proposes the undo.\n"
        f"3. **ppc-{FLIP}** if the plan has an on-off test: switches the campaigns each "
        "week and reads the result.\n"
        f"4. **ppc-{LISTINGS}**: the listing fixes, as a checklist for a person.\n\n"
        f"Every change and skip is written to `{LOG}`, so you can see what was done and "
        "undo it.\n")
    return "\n".join(lines)


def apply_skill(report: dict, reviewed: bool, data: dict) -> str:
    moves = data["moves"]
    weeks = sorted({m["week"] for m in moves if m["runnable"] and isinstance(m.get("week"), int)})
    table = "| Week | Changes Claude makes | By hand |\n|---|---|---|\n" + "".join(
        f"| {w} | {sum(1 for m in moves if m['week'] == w and m['runnable'])} | "
        f"{sum(1 for m in moves if m['week'] == w and not m['runnable'])} |\n"
        for w in sorted({m['week'] for m in moves if isinstance(m.get('week'), int)}))
    hand = "".join(f"- **{_cell(m['id'])}** ({_cell(m['action'])}, "
                   f"{_cell((m.get('entity') or {}).get('name'))}): {_cell(m['by_hand'])}\n"
                   for m in moves if not m["runnable"] and m["action"] in C.AMAZON_ACTIONS)
    return _front(APPLY, "Make one week of an Amazon PPC audit's changes safely: read each "
                         "live value, skip what changed, show the changes, ask, write, read "
                         "back, log. Use when asked to apply, run or carry out the audit's "
                         "plan or this week's changes.") + f"""# Make this week's changes

{_who(report)}

{_guard(reviewed)}

{table}
{SAFETY.format(data=DATA, log=LOG)}

## Steps

1. **Find the week.** If `{ROLLOUT}` exists, the week is the whole weeks since its
   `start` date, plus one. If it does not, this is week 1: ask the person to
   confirm, then write `{{"start": "<today>"}}` to `{ROLLOUT}`.
2. **Pick the moves.** From `{DATA}`, the moves of this week with `runnable: true`
   and `action` other than `test` (tests belong to ppc-{FLIP}). Moves with
   `runnable: false` are listed for the person, with their `by_hand` reason.
3. **Read each live value** with the Amazon Ads connector: the entity in
   `entity` (by its Amazon ID), the field in `set.field`. Compare with
   `set.from`. Equal: the move goes ahead. Different: skip it and note what you
   found. For a move that creates something (`set.from` is null), check that it
   does not exist yet.
4. **Show the changes** as one table: move, entity, field, live value, new value,
   and `why` in one line. Ask: all of them, some, or none.
5. **Write** each change the person approved, then **read it back**. A value
   that did not hold is logged as failed and not retried.
6. **Log** one row per move to `{LOG}` (create it with this header if missing):
   `time,move,entity,field,from,to,result,note`. Result is `done`, `skipped`,
   `failed` or `declined`.
7. **Schedule the check-ins.** For each move done, its check falls `check.day`
   days after today. Tell the person the dates, and offer to schedule ppc-{CHECKIN}
   for them.
8. **Watch for an automation tool.** If the account has one that moves bids or
   budgets, read each budget or bid you wrote again after three days. If it was
   changed back, log it and tell the person; the move's `stop_rule` says what to
   do instead (usually pause).

## Done by hand

{hand or "Nothing: every Amazon change in this audit can be made by this skill."}
"""


def checkin_skill(report: dict, reviewed: bool, data: dict) -> str:
    rows = "".join(f"| {_cell(m['id'])} | {_cell((m.get('entity') or {}).get('name'))} | "
                   f"{_cell((m.get('check') or {}).get('day'))} | {_rule(m.get('check'))} | "
                   f"{_rule(m.get('stop'))} |\n"
                   for m in data["moves"] if m["runnable"] and m["action"] != "test")
    return _front(CHECKIN, "Check each change an Amazon PPC audit made on its check day, "
                           "against what the audit expected, and propose the stop rule's undo "
                           "when it fires. Use on a scheduled check-in, or when asked how "
                           "the audit's changes are doing.") + f"""# Check the changes on their day

{_who(report)}

{_guard(reviewed)}

{SAFETY.format(data=DATA, log=LOG)}

## Steps

1. **Find what is due.** From `{LOG}`, every move with result `done`. A move is due
   when `check.day` days have passed since its `time`.
2. **Measure** each due move's `check.metric` over the days since it was made,
   for the entity (or the account, or the advertised products, when `check.of`
   says so). Percent metrics ({", ".join(C.PERCENT_METRICS)}) are percents: 40 means 40%.
   Leave out the last three days: Amazon is still adding their sales.
3. **Judge it.** Too early: fewer clicks or orders than `stop.min_clicks` or
   `stop.min_orders`. Otherwise held: the metric meets `check.op check.value`.
   Missed: it does not.
4. **Apply the stop rule's test.** If `stop.metric stop.op stop.value` is true (and
   the minimums are met), the rule fires. Propose `stop.then`: `undo` puts
   `set.field` back to `set.from`; `pause` pauses the entity. Read the live value
   first, ask, write, read back and log, as ppc-{APPLY} does. Never act on a rule
   that has not fired.
5. **Report** in five lines: what held, what missed, what was undone, what is too
   early, and the next check date.

## The checks in this audit

| Move | Entity | Day | Expect | Stop rule |
|---|---|---|---|---|
{rows or "| — | No change in this audit has a check a skill can read. | | | |"}
"""


def flip_skill(report: dict, reviewed: bool, data: dict) -> str:
    tests = [m for m in data["moves"] if m["action"] == "test" and m["runnable"]
             and isinstance(m.get("schedule"), dict)]
    head = _front(FLIP, "Run an Amazon PPC audit's on-off test: switch its campaigns off in "
                        "the off weeks and on in the others, log each week, and read the "
                        "result out. Use when asked to run, flip or read the audit's test.") \
        + f"# Run the on-off test\n\n{_who(report)}\n\n{_guard(reviewed)}\n\n"
    if not tests:
        return head + "This audit plans no on-off test. There is nothing for this skill to do.\n"
    rows = "".join(f"| {_cell(m['id'])} | {_cell((m.get('entity') or {}).get('name'))} | "
                   f"{', '.join(map(str, sorted(m['schedule']['off_weeks'])))} | "
                   f"{_rule(m.get('check'))} |\n" for m in tests)
    return head + f"""{SAFETY.format(data=DATA, log=LOG)}

## The test

| Move | Entity | Off in weeks | Read-out |
|---|---|---|---|
{rows}
All the entities of one test switch together, so each week is one arm: off or on.

## Steps

1. **Find the week** from `{ROLLOUT}` as ppc-{APPLY} does. Run this skill once at the
   start of each week.
2. **Switch.** In an off week, pause each entity that is enabled; in an on week,
   enable each entity that is paused. Read each state first: an entity found in
   a state you did not leave it in is logged and left alone, and the person told.
3. **Log** the week, its arm and each switch in `{LOG}` (move, entity, `state`,
   from, to).
4. **Read out** when a move's last off week is over and the week after it has
   passed (late sales come in): the weekly average of `check.metric` in on weeks,
   minus the same in off weeks. Keep the campaigns if the difference meets
   `check.op check.value`; cut them if it does not. With fewer than two weeks in
   either arm, say the test is not settled.
5. **End** with every entity enabled unless the read-out says cut, and say which.
"""


def listings_skill(report: dict, reviewed: bool, data: dict) -> str:
    items = [m for m in data["moves"] if m["action"] == "listing"]
    body = "".join(
        f"- [ ] **{_cell(m['id'])} · {_cell((m.get('entity') or {}).get('name'))}** "
        f"(week {_cell(m.get('week'))})\n"
        f"  - Now: {_cell(m.get('today'))}\n"
        f"  - Do: {_cell(m.get('change_to'))}\n"
        f"  - It worked if, on day {_cell((m.get('check') or {}).get('day'))}: "
        f"{_cell((m.get('check') or {}).get('expect'))}\n"
        f"  - Stop if: {_cell(m.get('stop_rule'))}\n" for m in items)
    return _front(LISTINGS, "The listing fixes an Amazon PPC audit asks for, as a checklist "
                            "for a person. Use when asked what to fix on the listings. "
                            "Claude may draft an edit but never publishes a listing "
                            "change.") + f"""# The listing fixes

{_who(report)}

{_guard(reviewed)}

A listing is changed by a person, in Seller Central. You may help: look at the
listing, compare it with what each item asks, and draft new text or a list of
image changes. **Do not publish any listing change, even if a connector lets
you.** Hand the draft to the person.

{body or "This audit asks for no listing change."}
"""


def bundle(report: dict, reviewed: bool) -> list[tuple[str, bytes]]:
    data = changes(report, reviewed)
    pages = [(DATA, json.dumps(data, indent=2, ensure_ascii=False) + "\n"),
             (README, readme(report, reviewed, data)),
             (f"ppc-skill-{APPLY}.md", apply_skill(report, reviewed, data)),
             (f"ppc-skill-{CHECKIN}.md", checkin_skill(report, reviewed, data)),
             (f"ppc-skill-{FLIP}.md", flip_skill(report, reviewed, data)),
             (f"ppc-skill-{LISTINGS}.md", listings_skill(report, reviewed, data))]
    return [(name, text.encode("utf-8")) for name, text in pages]
