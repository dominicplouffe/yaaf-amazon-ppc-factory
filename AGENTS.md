# Working on Amazon PPC Factory

This repo is a [yaaf](https://github.com/dominicplouffe/yaaf) factory plugin.
The procedure, the rules and the definition of done are in the plugin brief:
https://github.com/dominicplouffe/yaaf/blob/main/docs/PLUGIN_AGENT_BRIEF.md. The contract itself, as data:
`python -m yaaf_plugin_api spec`.

After every change:

```bash
python -m pytest tests -q
python -m yaaf_plugin_api check . --full
```

Done means `check --full` has no `fail`, and only MIN-02, MIN-03 and MIN-07
are `pending` (only an install decides those).

The rules a check enforces, so none is optional:

- Hooks are pure and deterministic: no network, processes, environment writes
  or files outside the plugin and scratch; `ctx.today`, never the clock.
- A hook never raises. Bad input is a `Refuse` whose every reason says what
  to fix, in at most 500 characters.
- `yaaf-plugin.toml` and the `@hook` decorators in `src/amazon_ppc/` match
  exactly: no capability without its hook, no hook without its capability.
- Every gate keeps an accept fixture, a refuse fixture and an attack test in
  `tests/`.
- State changes only through `Accept(state_patch=...)`.
- Never weaken a fixture, an expect file or a test to make a check pass. Fix
  the hook, or say why the fixture was wrong.

## This plugin in particular

- `src/amazon_ppc/ppckit.py` is copied verbatim into seats' workspaces
  (`plugin_file(name="kit")`) and imported there: standard library only, and
  the same arithmetic the gates and the reviewer use. A change to it is a
  change to every seat's numbers.
- `contract.py` holds the report's rules and the text seats are shown. When a
  rule changes, change the check, its refusal text, the skill in `skills/`
  that teaches it, and a refuse fixture, together.
- `playbook.py` holds the strategies and tactics an audit reads the account
  against. It is general knowledge of how accounts are run: never add a brand,
  a product, a competitor or a person's name to it, to `skills/ppc-playbook.md`
  or to a fixture. A tactic added or changed there changes the skill, the
  verdict rules in `contract.py` and a fixture with it; `tests/` checks the
  skill names every tactic.
- `playbook.read` is a first reading from one pull. It says a tactic is in
  use, or not, only when the pull shows the action itself, and suggests a
  verdict only when both of its answers are known. Keep it that way: a wrong
  lead costs more than a missing one.
- Vendor tool names live only in `adapters/qore.py`. The fixtures under
  `fixtures/sources/` are recorded calls. Replace one with a new
  recording from a real account. Never hand-edit one to make a test pass.
- yaaf, not this plugin, binds a review to the audit's hash, refuses a seat
  that published it, and compares re-derived numbers with the audit's own
  (`load_bearing`). `check_review` holds only the rubric.
- `operate` mode is declared and closed. Do not open it.
