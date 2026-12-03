# Amazon PPC Factory, a yaaf factory plugin

Audits one Amazon advertising account through the data source that holds it,
and ships one reviewed report. It covers the ACoS and TACoS the account runs at
against the owner's target and goal, how the account is run (the strategy
its tactics add up to, beside what the owner wants, and which tactics are
working, not working or missing), what is working and should be left alone, what is not and what fixing it is worth a month, where 10k, 25k, 50k or
100k more a month would sell the most, and a week-by-week plan of Amazon
changes with check-ins and stop rules.

It is a plugin for [yaaf](https://github.com/dominicplouffe/yaaf). The crew
investigates; yaaf holds what makes the result trustworthy, for every plugin:

- every read through the data gateway is recorded with the fields it returned,
  and a claim may cite only a pull on file and only fields it held;
- the review is bound to the report's exact hash, written by a seat that did
  not publish it, with every load-bearing number re-derived against the
  report's own;
- the pages (`ppc-audit.md`, `.xlsx`, `ppc-changes.csv`, the one-page story
  and the presentation, and the skills bundle) are rendered here from the accepted report and stored by the
  platform. No seat can write them, and the HTML pages are stamped with a policy
  that runs no script;
- the platform's own first pass (`plugin_action(name='analysis')`) reaches the
  account only through the gateway, and only through the tools the chairman
  allows.

## Install

As yaaf's instance admin, use any of these:

```bash
yaaf plugins install https://github.com/dominicplouffe/yaaf-amazon-ppc-factory --ref <tag or branch>
```

- In the web app: Settings → Plugins.
- Through REST: `POST /admin/plugins` with `{"url": "...", "ref": "..."}`.

yaaf pins the ref to a commit, builds `requirements.lock` with
`--require-hashes`, and runs its conformance suite and this repo's tests. The
version becomes `ready` only if every requirement passes. Read the result in
Settings → Plugins, or with `yaaf plugins report amazon-ppc <version id>` (the
id is the commit; `yaaf plugins list` shows it).

To update: bump `version` in `yaaf-plugin.toml`, tag the release, and install
the new tag. New projects get it. A running project moves in its Settings →
Plugin version. yaaf's
[plugin guide](https://github.com/dominicplouffe/yaaf/blob/main/docs/PLUGINS.md#update-a-plugin)
has the details.

## Using it

Create a project of kind `plugin:amazon_ppc`, mode `audit`. New Project asks
for the `marketplace` and, if the source holds several, the `account`. The
lead is `amazon-ppc-lead`, and the crew is `amazon-ppc-audit`: New Project
fills it in. Every role it seats ships in `roles/`, so it works on a box whose
library has none of them (a role already in the library is left as it is). Connect the Amazon Ads data source and allow its read tools. The
`ads_data` setup step stays open until you do.

| Name | What it is | Who writes it |
|---|---|---|
| `ppc-data.json`, `ppc-analysis.json` | The account pull, the standard checks and a first reading of the playbook | The platform, through `plugin_action(name='analysis')` |
| `ppc-audit.json` | The report: every claim with its evidence and receipts | The crew, gated by `check_artifact` |
| `ppc-audit-review.json` | The review: verdict, rubric, re-derived numbers | A seat that did not publish the audit |
| `ppc-audit.md`, `.xlsx`, `ppc-changes.csv` | The full report, the workbook and the change sheet | Rendered here and stored by the platform. Drafts until reviewed |
| `ppc-story.html`, `ppc-presentation.html` | The story for the owner: one page, and a presentation (prints one slide a page, to PDF from any browser). Drawn only from the report's `deck`: what the owner told us, our read, then business overview, current media coverage and opportunities, one claim and one exhibit a slide, at a reading grade of 10 or under | Rendered here. No script, nothing fetched. Drafts until reviewed |
| `ppc-changes.json`, `ppc-skills-readme.md`, `ppc-skill-*.md` | The skills that carry out the plan in Claude with an Amazon Ads connector: make each week's changes (reading the live value first), check them on their day, run the on-off test, and list the listing fixes | Rendered here from the moves. A draft's skills refuse to run |

Each seat gets the playbook in `skills/`, plus the kit via
`plugin_file(name='kit')`.

## Develop

Install the plugin API (it ships inside yaaf and has no dependencies), then
run the checks:

```bash
pip install "git+https://github.com/dominicplouffe/yaaf#subdirectory=packages/yaaf_plugin_api" pytest openpyxl
python -m pytest tests -q
python -m yaaf_plugin_api check . --full    # the suite yaaf runs at install
```

A clean `check --full` leaves only MIN-02, MIN-03 and MIN-07 `pending`. Only
an install decides those three.

Are you working with a coding agent? Point it at [AGENTS.md](AGENTS.md).

The repo follows the layout and names that `yaaf plugin new` writes:

- the package is `amazon_ppc`;
- the review is `<artifact stem>-review.json`;
- the lead is `<plugin id>-lead`.

| Path | What it is |
|---|---|
| `yaaf-plugin.toml` | The manifest: the kind, its modes (audit open; operate declared, closed), every capability |
| `src/amazon_ppc/__init__.py` | The plugin's hooks |
| `src/amazon_ppc/contract.py` | The report's contract, the review rubric and the rendering |
| `src/amazon_ppc/playbook.py` | The playbook: 14 strategies and 30 tactics, where each shows in Amazon's data, and the platform's first reading of them. It names no brand, product or person |
| `src/amazon_ppc/ppckit.py` | The arithmetic every seat imports (standard library only) |
| `src/amazon_ppc/data.py`, `checks.py`, `forecast.py`, `backtest.py` | The `analysis` action's pull and computations |
| `src/amazon_ppc/fields.py` | Which data an audit may rest on: a platform field someone can type in is never evidence |
| `src/amazon_ppc/workbook.py` | The workbook and the change sheet |
| `src/amazon_ppc/story.py` | The one-page story and the presentation, laid out from `story` |
| `src/amazon_ppc/skills.py` | The skills bundle, rendered from the report's moves |
| `src/amazon_ppc/adapters/qore.py` | The one place that knows a vendor's tool names |
| `skills/` | The playbook, handed to every seat |
| `roles/`, `crews/` | The PPC Lead and Reviewer, and the crew an audit starts with |
| `ui/view.json` | The project-home section |
| `fixtures/` | What the conformance suite asks with: a recorded Qore account, a good report and careless ones, reviews |
| `tests/` | This plugin's own attacks: one or more per gate |

## What the owner reads

The deck is where an audit wins or loses the account. Four rules hold it, each
checked at the gate (`contract.py`) and taught in `skills/ppc-story.md`:

- **The owner's answers bind the audit.** Every answer in `owner_inputs` is
  recorded as a directive (`target`, `avoid`, `launch`, `fact`, `goal`, `note`)
  and read back to him on the second slide. A topic he asked to leave alone
  appears on no page; his ACoS target is the yardstick; a line he called a
  launch is never the headline; a fact he gave is never argued with from data
  that cannot see it.
- **The deck fits the seller.** A `profile` (purchase cycle, consideration,
  catalogue, fulfilment, lifecycle, seasonality) picks the slides: a one-time
  purchase gets no repeat story, a merchant-fulfilled seller no stock read
  from Amazon's FBA data.
- **The findings he did not know lead.** Every slide carries a `tier`. The
  obvious shares one cleanup slide; at least three insight slides lead.
- **Missing data changes the story.** No page prints "not enough data", "n/a"
  or an empty exhibit: a core slide is answered another way, widened, folded,
  left out or turned into an ask, and `deck.gaps` records which.

- **It says what acting on it is worth.** `deck.upside` is one slide of one to
  three figures: spend to stop, sales to add, share to win. Each rests on
  claims, and none is more than they prove.
- **Waste is long and loud.** Nothing is called waste, put on the cleanup
  slide or cut unless its claim shows 30 days, 100 clicks and the same in the
  period before (`sample`; `ppckit.spend.sustained`).
- **One fact, one number.** The gate refuses a label that shows two values, a
  figure that headlines two slides, a title figure its claims do not hold,
  words in a number tile, and a chart that does not name its unit.
- **Read in five minutes.** Ten-word titles, one to three takeaways, tables
  of six rows; long lists stay in the workbook.
- **Shown, not only told.** Every insight slide carries `example`: one real
  case from the account, worked step by step, its figures checked against
  the slide's claims.
- **What he advertises against what they buy.** The kit reads same-SKU sales
  to find the products whose ads sell their siblings (`hero_products`), the
  top of search against the period before (`top_of_search`), and his share
  of each search and where it is not won (`search_share`,
  `share_opportunity`). Price against rivals is one context slide.
- **Build, review, improve, review.** A numbers pass and a reader pass by
  seats that did not write the deck, recorded in `deck.rounds`, three at most.
- **Every insight says what we do and what he gets.** `act` on each insight
  slide: the change (`do`), what he gets in money (`gain`, the proof's own
  figure) and the moves that carry it out, or the decision he makes first.
  The read cards print the gain under each finding.
- **Every slide earns its place.** Background names the finding or move it
  sets up (`leads_to`), or goes to the appendix after the plan. Twelve slides
  at most before the plan; no point said twice; a title's figure is on its
  slide.
- **Words he does not have to look up.** Grade 10, written for someone who
  reads English as a second language: crew words (leak, bucket, headroom,
  halo, incremental) and short forms other than ACoS, TACoS, ROAS, ASIN and
  FBA are refused with the plain word to use.
- **Why sales moved, before any cut.** `business.trend` sets sales against
  ad spend; a drop of 10% or more names its cause first. When his TACoS
  ceiling has room while sales fall, an ask sets both paths in front of him.
  A small number (under 1% of a month's ads) never leads.
- **A returning buyer is judged on his year.** On a repeat-purchase seller,
  every cut cites the new-buyer check (`ppckit.economics.new_buyer_value`);
  shoppers who click and do not buy are not answered with bids; a forecast
  leaves out the launches; an ACoS line is a target or a band, never TACoS
  over ad share.

The pages carry two open-licensed typefaces (Instrument Serif and Manrope,
SIL OFL, in `src/amazon_ppc/fonts/`) inside the file: nothing is fetched.

The review grades seventeen criteria and walks the deck slide by slide; R12
(follows the owner), R13 (tells him something new), R14 (numbers agree), R15
(read in five minutes), R16 (says what to do and why) and R17 (plain words,
every slide earns its place) read it as he would.

## History

The first version was a built-in kind on yaaf's `amazon-ppc-factory` branch.
This plugin is that code, moved out of core, with three bugs a review found
fixed by the platform's shared mechanisms and by the contract:

- a reviewer could choose the number its re-derivation was compared with;
- a pull whose fields could not be read let any field be cited;
- a self-review was possible once another seat republished the report.
