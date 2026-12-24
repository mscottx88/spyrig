---
title: 'The contract proof runs from the repository tests'
type: feature
ticket: '1'
created: '2026-12-22'
status: built
baseline_revision: 'e45c5b75593181fbd919d856d7305db26726e48b'
route: full
route_source: auto
risk: high
review: quick
review_source: pinned
lenses_ran: [quick]
review_loop_iteration: 1
context:
  - _bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/window-contract.md
  - _bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/tickets/story-the-contract-proof-runs-from-the-repository-tests.md
  - scripts/tests/pty_app.py
  - scripts/tests/test_interactions.py
  - scripts/spyrig/windows.py
  - AGENTS.md
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Traces:** E02-REQ-01, E02-REQ-02, E02-REQ-03, E02-REQ-04, E02-REQ-05; INV-1, INV-10, INV-17, INV-18, INV-22; OKR-1

**Problem:** The window contract proof that measured OKR-1 lived outside the repository and is lost, so nothing proves which window kinds pass which capabilities, and E02's later stories have no yardstick.

**Approach:** A new real-pty test drives the real app once per cell (window kind × capability × way: mouse, keys or menu, as the contract lists them), judges the cell, and prints a report grid. Known open gaps are listed in the test as expected failures, so the suite stays green while gaps are red, and any other failure fails the suite.

**Decisions (owner):** (1) A cell reads the window state from a state report: with `SPYRIG_STATE=<file>` set, the app writes its window list (each window's panes, state, rect, and which has the keys) to that file whenever it changes; unset, the app does nothing extra. (2) An expected failure that passes fails the suite with "remove it from EXPECTED", so the list stays exact and each later story deletes the gaps it closes.

## Boundaries & Constraints

**Always:** INV-1 (observer only), INV-10 (no personal paths), INV-17 (proved end to end), INV-18 (fail first), INV-22 (performance gate). Each cell runs on its own fresh app. A skip names the contract's reason. The default run is 160x45 phosphor; `SPYRIG_CONTRACT=all` adds 78x24 and 46 columns and the mono and terminal themes. The proof adds no more than 2 minutes to the full suite.

**Never:** Change window behavior to make a cell pass (stories 2.2 to 2.5 do that). Add the details window (E01) or the kinds E02 adds (listing, lone box, info's parts: story 2.4). Read anything under `_bmad-output/` from a test. Replace or weaken an existing check in `test_interactions.py`.

## I/O & Edge-Case Matrix

| ID | Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----|----------|--------------|---------------------------|----------------|
| E02-REQ-01 | Full suite | `python3 -m unittest discover -s scripts/tests` | The proof runs every cell of 13 kinds × C1–C15 by each listed way | No error expected |
| E02-REQ-02 | One cell | A fresh app in a real pty | Action sent as keys or mouse reports; judged from screen and window state | A crash or traceback fails the cell |
| E02-REQ-03 | Report | Proof finishes | One line per kind, one mark per capability and way: pass, fail, skip(reason); totals | No error expected |
| E02-REQ-03 | Known gap | A cell in the expected-failure list fails | Reported red with its gap id; suite stays green | No error expected |
| E02-REQ-03 | Regression | A cell not in the list fails | Suite fails naming the cell | — |
| E02-REQ-04 | Failure screens | A cell fails | Its screen before and after the action are in the failure text | No error expected |
| E02-REQ-05 | All looks | `SPYRIG_CONTRACT=all` | Every cell at 160x45, 78x24, 46 columns in phosphor, mono, terminal | 46 columns: the tree is hidden under 47, so tree cells skip with that reason |
| E02-REQ-03 | Gap closed | A cell in `EXPECTED` passes | Suite fails: "remove it from EXPECTED" | — |
| E02-REQ-02 | No state file | `SPYRIG_STATE` unset | The app writes no state file and draws the same frames | No error expected |
| INV-18 | Fail first | The proof on the base commit | The expected-failure list equals the base commit's failures | — |

</frozen-after-approval>

## Code Map

- `scripts/tests/pty_app.py` -- `App` (start ~0.25 s; `key`, `click`, `double`, `drag`, `window`, `frame`, `button`, `saved`, `text`) and `Disk`. Reuse as is.
- `scripts/tests/test_interactions.py` -- screen helpers (`title`, `pane`, `listed`, `menu_title`, `item`, `zoomed`, `by_the_tree`) and `run_all` (ThreadPoolExecutor, one app per check). Copy the runner's shape; import the helpers rather than duplicate them.
- `scripts/spyrig/windows.py` -- `Desk.windows()`: every window's panes, state (max, min, docked, floating, closed) and the active one; `Desk.to_json()` is what `saved()` reads (dialogs are not saved there).
- `scripts/spyrig/windows_base.py` -- `COMMANDS` (the `W` letters), `STEPS` (Ctrl+arrows), `FIXED` pane names.
- `scripts/spyrig/dash_frame.py:228` -- `Dashboard.render`: the place to write the state report after a frame is drawn, only when `SPYRIG_STATE` is set and the state changed.
- `scripts/spyrig/dash_desk.py:147` -- `Dashboard.desk()`: the session's Desk; `desk.windows()` plus each window's rect and the key holder make the report.
- `scripts/spyrig/dash_session.py:198` -- `write_prefs`: windows saved on key-changed settings, the C13 source.
- `scripts/spyrig/dash_menus.py` -- Window and View menu items for the menu way.

## Tasks & Acceptance

**Execution:**
- [x] `scripts/spyrig/dash_frame.py` -- with `SPYRIG_STATE` set, write the state report (JSON: windows with panes, state, rect, active; the pane with the keys) after a frame when it differs from the last one written -- what cells judge; unset costs one cached env lookup.
- [x] `scripts/tests/contract_proof.py` -- the cell table (kinds, capabilities, ways from the contract), how to bring each kind up, the action and judge per capability and way, the runner and the report -- the proof itself, importable so it can be run alone.
- [x] `scripts/tests/test_contract_proof.py` -- the unittest: runs the default look (all looks with `SPYRIG_CONTRACT=all`), fails on any failure not in `EXPECTED`, prints the report -- the suite's entry point.
- [x] `scripts/tests/contract_proof.py` -- `EXPECTED`: each base-commit failure with its gap id (G1–G10, C15, or the capability) -- gaps stay red, regressions fail.
- [x] `_bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/window-contract.md` -- section 6: the new baseline counts (pass, fail, skip) at 160x45 phosphor, and that the last baseline settles OQ-9 -- the yardstick for 2.2 to 2.5.

**Acceptance Criteria:**
- E02-REQ-01 (OKR-1): WHEN the full suite runs, the contract proof shall report a cell for every kind, capability and way.
- E02-REQ-03: IF a cell outside `EXPECTED` fails, THEN the suite shall fail and name the cell.
- E02-REQ-02: WHILE `SPYRIG_STATE` is unset, the app shall write no state file.
- INV-22: WHEN the full suite runs, the proof shall add no more than 2 minutes to its run time.

## Implementation Notes

- `scripts/tests/pty_app.py` gained one keyword, `env=` (more environment for the app), so a cell can set `SPYRIG_STATE`; `SPYRIG_STATE` from the caller's environment is dropped like `COLUMNS`. Its ready check also accepts the status line's wait ("waiting on you") where the process count would be: at 46 columns a session with a wait shows only that, so an app on `RowsDisk` never looked started. Nothing else in the harness changed.
- The state report also carries `ws` (the workspace's first row and height) and the session window's panes from `window_rows()`, so a box, a member and a part window are judged from the same file.
- A cell brings its kind up as a user would (a box selected by its title, pulled out by `W u`, a process window by Enter, a dialog by its key) and moves the keys away through the window list, which leaves a floating dialog open; C1's mouse way clicks outside a dialog instead, which is how D2 is measured.
- Each way is the one the contract's table lists: `W m` and Window > Minimize for every kind (C5), `W` Ctrl+← for every kind (C7), Window > Maximize or restore for every kind (C4's menu); Ctrl+↑ ↓ stay C4's keys for a pane, as its row says. View > Panes is C9's menu and C6's for a pane (its own menu item). Plain Tab is judged for C1 keys, as the contract says; window mode's Tab is not.
- C1b skips only for the session window (its lines are its boxes') and for help and the transcript viewer (no rows); the session window's C9 skips (it hosts every group). The owner granted both; the contract's section 6 records them. Every other C1b cell is judged: settings' Enter changes the row's value, the sessions and live sessions switch session, the waiting list jumps to the process, info opens the task's window, history opens the row's process, and a process window's line opens beside it (E01's details). Info and the waiting list list rows only when there is something to list, so their C1b cells run on `RowsDisk` (one background command, one permission wait); every other cell runs on the plain `Disk`.
- G4 is measured inside C6 for dialogs (docked, closed the same way, reopened). G5 is measured in C12 with the session window's tree showing (`v` from a window of its own must leave it). G3 needs a process window beside the tree, which no kind's default placement gives: no cell measures it.
- A failure's "before" screen is taken by `Cell.mark()` right before the action the check judges, after its own setup (another window opened, the kind docked or moved).
- `EXPECTED` holds the 160x45 failures, each with its gap id and the reason its check fails (`reason()`: the message's first line up to the state that differed, numbers as #); a cell that fails for another reason, or skips, fails the suite like a regression. Mono and terminal at 160x45 fail the same cells for the same reasons. Failures only at 78x24 and 46 columns, or another way there, are listed in `SMALL` as C16, not yet told apart into app gaps and cells the proof cannot reach at that size (a menu scrolled on a short screen, a window list cut short).
- `SPYRIG_STATE` is listed in README's environment variables as a test hook (owner).
- Run time at 160x45: about 37 s on 16 cores (12 workers); every look: about 150 s.

## Plan Change Log

- Review loop 1 (quick lens), amended in place with the owner's choice to keep the code: the owner set the skip rule (C1b skips only where a kind shows no rows: session window, help, transcript viewer; the session window's C9 skip is granted; every other cell is measured) and asked for `SPYRIG_STATE` in README. Finding 3 (bad_plan): an expected cell now pins the reason it fails, not only that it fails, so a regression before a gap's step (a dialog's plain close before G4) fails the suite. KEEP: the state report, the harness's `env=`, the kinds, the runner and the report; every other check as built.

## Review Triage Log

Loop 1, lens quick.

| # | Finding | Verdict | Evidence | Route |
|---|---|---|---|---|
| 1 | C1b skips dialogs whose rows open (live sessions, info, history, waiting list) | medium | `overview_key` Enter switches session, info's Enter zooms a task, `waits_key` Enter jumps; only the sessions dialog has `lines=True` | intent_gap A |
| 2 | Skips the contract does not grant (process window C1b, session window C9), and section 6 records them | medium | Section 6 allows a skip only where the contract says a kind lacks a capability (D1); section 1: what a kind cannot do is a gap | intent_gap A |
| 3 | An expected cell passes the suite on any failure, so a regression in an earlier step is hidden (dialog C6 before its G4 step) | medium | `verdicts` compares only `got == "fail"`; `c6` checks plain close and reopen before the G4 step | bad_plan |
| 4 | An expected cell that starts to skip is not flagged | low | `verdicts` reports only pass against expected | patch |
| 5 | The suite's output has no gap ids or skip reasons | medium | The test prints only `report()`; ids and reasons are printed in `__main__` alone | patch |
| 6 | Expected failures do not print their screens | false | The matrix row asks for the screens in the failure text; the test asserts both markers in every failure's text | reject |
| 7 | The before screen is taken before a check's own setup | medium | `run_cell` reads `before` after `bring`; `other`, `focus`, `change`, docking run after it | patch |
| 8 | A traceback in a C13 cell's first app is not checked | low | `restart` replaces `c.a`; the traceback check reads the new app's output only | patch |
| 9 | G5 recorded closed though the tree was never open when `v` was pressed | medium | Both kinds start with `view="grid"` | patch |
| 10 | C5 keys (Ctrl+↓ on a box or the tree) and C7 keys (plain Ctrl+← on a box, the tree, a dialog) are not the ways the contract lists (`W m`, `W` Ctrl+←) | medium | Contract section 3 rows C5 and C7; `c5`, `c7` | patch |
| 11 | Parts of capability rows no cell measures are not listed as unmeasured | low | Shift+Tab, `W M`, the frame buttons, `q`, Ctrl+→, corners, mouse unstack, `W a t o c`; section 6 names only G3 and D5 | patch |
| 12 | "Draws the same frames" with the state report off is not tested | maybe-false | `window_state` calls `front_window()`, which prunes `_recent`; no test compares frames with and without it | patch (add the test) |
| 13 | Coverage asserts are built from the proof's own tables; `WAYS` is unchecked | low | A test may not read `_bmad-output`, so a second copy of the table checks nothing new | reject |
| 14 | `write_state` lets a file error out of `render()` | low | Only building the report is in `try`; `open`/`os.replace` are not | patch |
| 15 | README's list of environment variables lacks `SPYRIG_STATE` | low | `README.md` lists `SPYRIG_PREFS`, `SPYRIG_EVENTS` and others; whether a test hook belongs there is the owner's call | intent_gap B |
| 16 | No Frame kind, though the plan says frame cells skip | low | `KINDS` has no Frame; the report shows no Frame row | patch |

Outcomes:

- 1, 2 (intent_gap A): the owner set the skip rule. C1b skips only for the session window, help and the transcript viewer; the session window's C9 skip is granted; every other cell is judged. Info's and the waiting list's C1b cells run on `RowsDisk`, so they have rows. The contract's section 6 records the rule.
- 3 (bad_plan): each expected cell pins its reason (`reason()`); a cell failing another way fails the suite. Plan amended (Change Log).
- 4, 5, 7, 8, 14: fixed as found. The suite prints `details()`: each skip's reason, each failure's gap. `Cell.mark()` takes the before screen after a check's setup. `restart` checks the first app for a traceback. `write_state` survives a file that cannot be written.
- 9: G5 is measured with the session window's tree showing. It is open from a process window (red, G5) and closed from a pulled-out box; the contract's G5 row says so.
- 10: C4's menu, C5's keys and menu, and C7's keys take the contract's ways for every kind. New red cells: C4 (Window > Maximize on a box or the tree) and C7 (`W` Ctrl+← on a box); the tree's C5 keys and menu now pass.
- 11: section 6 lists the parts of rows no cell takes.
- 12: a test renders the same frames with the report off and on.
- 15 (intent_gap B): README lists `SPYRIG_STATE` as a test hook (owner).
- 16: the plan's Design Notes and section 6 say the frame has no cells.
- While fixing these, a false pass turned up: settings' C1b menu way passed because the judge compared the whole screen line, and Process > Zoom changed the window behind it. The judge now reads the dialog's own columns and needs settings to keep the keys. The cell is red (C1b).
- Every look's run turned up a second fault: at 46 columns the harness never saw the app on `RowsDisk` start (the status line shows the wait instead of the process count), and those six cells had gone into `SMALL` as C16. The harness now accepts the wait as started; at 46 columns the mouse and keys ways pass and the menu ways fail as at 160x45. A failure without an app now still carries both screen markers.

## Design Notes

A cell is `(kind, capability, way)`. Each kind has a `bring(a)` that puts it on screen and returns its title, and each capability has, per way, an `act(a, title)` and a `judge(a, title, before)`. Ways the contract lists as "—" are skips with that reason. Example:

```python
CELLS["C4"] = {"mouse": (lambda a, t: a.click(*a.button(t, "max")), maxed),
               "keys":  (lambda a, t: a.key("W", "x"), maxed),
               "menu":  (lambda a, t: menu_pick(a, "Window", "Maximize"), maxed)}
```

Thirteen kinds, as the last proof had: session window, box, box pulled out, process tree, process window, and the eight dialogs (help, settings, info, waiting list, sessions, live sessions, history, transcript viewer). The frame has no cells: section 2 gives it a fixed place, and it is not a window.

## Verification

**Commands:**
- `python3 -m unittest discover -s scripts/tests -p 'test_contract_proof.py'` -- expected: OK, the report printed, its failures equal `EXPECTED`.
- `SPYRIG_CONTRACT=all python3 -m unittest discover -s scripts/tests -p 'test_contract_proof.py'` -- expected: OK.
- `PYTHONUSERBASE="$HOME/.local" python3 -m unittest discover -s scripts/tests` (background) -- expected: OK, run time no more than 2 minutes longer than before.
