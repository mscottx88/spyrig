---
runScope: 'system'
runKey: 'system'
testMode: 'expand'
testEntry: 'bmad-tea-automate'
test_mode: expand
test_operation: create
auto_validate: true
auto_heal_failures: true
max_healing_iterations: 3
use_mcp_healing: true
healing_rounds_used: 1
workflowStatus: 'completed'
stepsCompleted: ['step-01-preflight-and-context', 'step-02-identify-targets', 'step-03-generate-tests', 'step-04-validate-and-summarize']
lastStep: 'step-04-validate-and-summarize'
lastSaved: '2026-12-31'
inputDocuments:
  - _bmad-output/initiative-spyrig-v1/tickets/epic-window-contract-closed/window-contract.md
---

# Window behavior: exploratory end-to-end tests

## The gap

The contract proof tests each kind of window against each capability on a fresh app, one action at a time. Nothing tried
actions in sequence, and nothing judged what a frame looks like. The defects found by hand came from those two places.

## What was added

| File | What it does |
|---|---|
| `scripts/tests/explorer.py` | Plays random sequences of keys, clicks and drags on the app in memory, checks the rules after every step, and cuts a failure down to its shortest steps. One run in five has a single process |
| `scripts/tests/explorer_terminal.py` | Plays the same actions in the real app in a real pseudo-terminal, by the bytes a terminal sends, recorded by the app's own `--record` |
| `scripts/tests/test_explorer.py` | 60 random plays, every defect found (fixed or pinned), and a plain play that must break nothing |
| `scripts/tests/capabilities.py`, `test_capabilities.py` | Cases generated from what the app says it can do: every window kind, arrangement and theme, with the comet checked cell by cell |
| `scripts/tests/visuals.py`, `test_visuals.py` | The other visual promises: the focus mark, the finish sweep, the title name, warnings, shared lines |
| `scripts/tests/test_put_back.py` | A box pulled out and put back into its window |

## The rules

- The app never fails, every row fills the screen, and every window is inside the workspace.
- **A window is there once**, on every frame, in the middle of a drag too.
- Windows docked together do not overlap.
- Every process's box is in the window list, once.
- The window with the keys is on the screen, and one chosen in the window list shows, or the app says there is no room.
- No box is docked beside its own empty window.
- A drop lands where the preview showed, and a window carried to a frame edge shows a preview.
- Esc takes a drag back; `W` `z` takes back the last arrangement.
- Maximize then restore, minimize then restore, and a dialog opened and closed leave everything as it was.
- `W` `r` gives the defaults.
- A comet changes the color of a border and its text, never a character of the text.

## Defects

`FIXED` and `DEFECTS` in `test_explorer.py` hold each one with its shortest steps. A fixed one must stay fixed; a pinned one
must still fail, so the suite says when it is gone. Random play tolerates no rule being broken (`OPEN` is empty).

Pinned, not fixed:

| Name | What happens |
|---|---|
| undo-dock-beside-group | A window docked into the session's window, a box moved to its left: `W` `z` puts the boxes in other places |
| drop-group-on-title | A box with a docked dialog dropped on a title lands half as wide as the preview |
| drop-beside-shrunk | The session's window dropped beside a half-wide dialog lands narrower than the preview |
| info-over-stack | A dialog stacked with the session's window, info opened and closed: the other tab is in front |
| finished-behind-process | A process window in the boxes' place, the finished agents chosen in the window list: they do not show |

## Limits

- A play stops at the first rule it breaks, so a pinned defect hides what comes after it.
- In wide searches outside the suite, about 2 runs in 100 of 30 steps still break a rule, most by long sequences. They are
  not all pinned.
- The window state does not hold the docking preview, so the terminal plays do not judge it.
- Not played at random: the wheel, the menus, saved layouts and restarts.
