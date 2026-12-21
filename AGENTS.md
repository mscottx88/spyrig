<!-- bmad:context -->
<!-- Verified 2026-12-12 against e97b871. Managed by bmad-project-context; edits inside this block are replaced on refresh. Keep anything you want preserved outside the markers. -->

## spyrig

Live terminal dashboard of a Claude Code session's agents, background commands, monitors and token use, shipped as a Claude Code plugin. Python 3.10+ and `rich`. Nothing to install or build: the app runs from source. `scripts/spyrig/` is a plain folder of modules (a Python import package, never a pip package: no pyproject, no setup, no install step), started by the launcher `scripts/dashboard.py`. BMad planning output goes to `_bmad-output/`.

## Policy

- Never reverse an owner decision recorded in a comment or a commit body without asking. Comments state the rule and its reason plainly: no dates, no owner quotes. The change that supersedes a decision updates the comment that records it.
- Keep `demo/` current: a user-visible change (keys, settings, flags, themes, install steps, screen text) also updates the scenes in `demo/frames.py` and their narration beats in `demo/av/script.json`. Regenerating the video is the owner's step.
- Never write an absolute home path into any file under the repo, tracked or not; `test_no_personal_paths_in_shipped_files` scans the whole tree. Use `~` or `${CLAUDE_PLUGIN_ROOT}`.

## Where things are

- `scripts/dashboard.py`: the launcher (the plugin, `bin/spyrig`, the skill and tests run it). Imported as `dashboard`, it is the app's whole namespace (`spyrig/facade.py`).
- `scripts/spyrig/main.py`: the `--help` text (its docstring), flags in `main()`, the live loop, and `class Dashboard`, assembled from the `dash_*.py` mixins.
- `scripts/spyrig/dash_*.py`: Dashboard's methods by concern (`dash_keys.py`: `Dashboard.key`).
- `scripts/spyrig/helptext.py`: `HELP`, `SETTINGS`, `KEY_SCREENS`, `keys_line()`. `scripts/spyrig/theme.py`: `THEMES` and the icon sets.
- `scripts/spyrig/motion.py`: animation, drawn from the last refresh's data; never reads files.
- `scripts/spyrig_hook.py` writes `~/.claude/agent-dashboard/events/<session>.jsonl`, which the dashboard reads; renaming its `ts` or `event` keys silently turns off the attention signals.
- Imports go downward only, in the order of `SPLIT` in `spyrig/facade.py`; `dash_*` modules never import each other. `spyrig/__init__.py` states the rules and `scripts/tests/test_split.py` checks them.

## Running and verifying

- Tests are `unittest`; pytest is not installed. Before calling a change done, run the whole suite from the repo root (5–7 min): `python3 -m unittest discover -s scripts/tests`. Bare `python3 -m unittest` finds no tests.
- One file: `python3 -m unittest discover -s scripts/tests -p 'test_gradient.py'` (add `-k Name` to filter). Not `cd scripts && python3 -m unittest tests.test_gradient`: test modules import each other as top-level modules, so it fails.
- Run long checks (the suite, `scripts/tests/test_interactions.py`, journeys) with your tool's background mode, never `nohup … &`: nohup ignores SIGINT, so the Ctrl+C tests fail.
- Tests reach the app as `import dashboard as d` and patch `d.X`: the facade sets X in every module that holds it. A new module is added to `facade.SPLIT`, a new mixin to `Dashboard`'s bases; `test_split.py` checks both and the import order.
- CI is manual-only (hosted runners are disabled by enterprise policy), so the local run is the only gate.
- Write for Python 3.10, the floor in `scripts/dashboard.py`'s header; the local interpreter is newer, so avoid 3.11+ syntax and stdlib.
- After editing `.claude-plugin/` or `hooks/hooks.json`, run `claude plugin validate .`.
- `--once` frames never animate and load saved settings unless `--fresh`. Check motion with the `busy_dash` fixture in `scripts/tests/test_motion.py`, or on the live screen with `COLORTERM=truecolor`.

## Conventions that differ from defaults

- A change to keys, settings or flags updates every copy of the help in the same change: `HELP`, `SETTINGS` descriptions and `keys_line()` in `spyrig/helptext.py`, the module docstring of `spyrig/main.py` (also the `--help` text), `skills/dashboard/SKILL.md` and `README.md`. Tests check only a few words, and `HELP` is the copy that gets missed.
- Write American English (color, not colour) in comments, docstrings and screen text; the code mixes in British spellings, so don't copy them from the surrounding lines.

## Known pitfalls

- Check visual changes in the `mono` and `terminal` themes too: they get no truecolor, so an effect carried only by a gradient, a fade, or bold on text that is already bold disappears there.
- A module-level name the app rebinds at run time (`global`) is read as `module.NAME` by other modules, never imported by name (only `common.UNCAPPED` today).

<!-- /bmad:context -->

## Owner rules (kept outside the managed block)

- Never write dates or times in comments: code comments and HTML comments in documents alike. A dated record belongs in a commit body or document prose.
- This repository and its GitHub remote can be reset at any time, without cause or notice. Treat the remote's state (visibility, settings, history) as temporary: never base a plan or decision on it.
