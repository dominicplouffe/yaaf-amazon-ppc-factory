# Amazon PPC Factory, a yaaf factory plugin

Audits one Amazon advertising account through the data source that holds it,
and ships one reviewed report. It covers what the business can afford to pay
for a sale against what it pays today, what is working and should be left
alone, what is not and what fixing it is worth a month, where 10k, 25k, 50k or
100k more a month would sell the most, and a week-by-week plan of Amazon
changes with check-ins and stop rules.

It is a plugin for [yaaf](https://github.com/dominicplouffe/yaaf). The crew
investigates; yaaf holds what makes the result trustworthy, for every plugin:

- every read through the data gateway is recorded with the fields it returned,
  and a claim may cite only a pull on file and only fields it held;
- the review is bound to the report's exact hash, written by a seat that did
  not publish it, with every load-bearing number re-derived against the
  report's own;
- the pages (`ppc-audit.md`, `.html`, `.xlsx`, `ppc-changes.csv`) are rendered
  here from the accepted report and stored by the platform. No seat can write
  them, and the HTML deck is stamped with a policy that runs no script;
- the platform's own first pass (`plugin_action(name='analysis')`) reaches the
  account only through the gateway, and only through the tools the chairman
  allows.

## Install

As yaaf's instance admin:

```bash
curl -X POST "$YAAF/admin/plugins" -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"url": "https://github.com/dominicplouffe/yaaf-amazon-ppc-factory", "ref": "<tag or branch>"}'
```

yaaf pins the ref to a commit, builds `requirements.lock` with
`--require-hashes`, and runs its conformance suite and this repo's tests. The
version becomes `ready` only if every requirement passes. Then create a
project of kind `plugin:amazon_ppc` in mode `audit`. Its seats get the
playbook in `skills/` and the kit (`plugin_file(name='kit')`).

## Develop

```bash
pip install yaaf-plugin-api pytest openpyxl
python -m pytest tests -q
python -m yaaf_plugin_api check . --full    # the suite yaaf runs at install
```

| Path | What it is |
|---|---|
| `yaaf-plugin.toml` | The manifest: the kind, its modes (audit open; operate declared, closed), every capability |
| `src/yaaf_amazon_ppc/__init__.py` | The plugin's hooks |
| `src/yaaf_amazon_ppc/contract.py` | The report's contract and its rendering |
| `src/yaaf_amazon_ppc/kit.py` | The arithmetic every seat imports (standard library only) |
| `src/yaaf_amazon_ppc/adapters/qore.py` | The one place that knows a vendor's tool names |
| `skills/` | The playbook, handed to every seat |
| `roles/`, `crews/` | The PPC Lead and Reviewer, and the crew an audit starts with |
| `fixtures/` | What the conformance suite asks with: a recorded Qore account, a good report and careless ones, reviews |

## History

The first version was a built-in kind on yaaf's `amazon-ppc-factory` branch.
This plugin is that code, moved out of core, with three bugs a review found
fixed by the platform's shared mechanisms and by the contract:

- a reviewer could choose the number its re-derivation was compared with;
- a pull whose fields could not be read let any field be cited;
- a self-review was possible once another seat republished the report.
