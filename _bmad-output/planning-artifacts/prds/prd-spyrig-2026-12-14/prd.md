---
title: spyrig v1
template: prd
status: final
created: 2026-12-14
updated: 2026-12-21
sources:
  - feature-baseline.md
  - README.md
  - AGENTS.md
  - skills/dashboard/SKILL.md
  - scripts/spyrig/helptext.py
  - _bmad-output/navigation-model.md
  - _bmad-output/demo-video-plan.md
  - extract-product-surface.md
  - extract-bmad-docs.md
  - extract-window-contract.md
  - extract-design-docs.md
  - extract-owner-decisions.md
  - extract-owner-rules.md
  - extract-metrics.md
---

# spyrig v1

## Table of Contents

- [Problem and users](#problem-and-users): what spyrig is, who it serves, who it does not
- [OKRs](#okrs): how v1 is graded: window contract, speed, proof, first install
- [Scope and non-goals](#scope-and-non-goals): v1 work, what stays, what is never in
- [Invariants](#invariants): rules every epic keeps (read-only, hook, code health, proof)
- [Shared nouns and seams](#shared-nouns-and-seams): session, process, window, layout; Claude Code and the terminal
- [Journeys](#journeys): UJ-1 to UJ-5 and the epic behind each step
- [Capabilities Matrix](#capabilities-matrix): CAP-1 to CAP-11 against epics and OKRs
- [Epic map](#epic-map): E01 to E07, what each delivers, details saved for each
- [Deferred decisions and risks](#deferred-decisions-and-risks): open questions with owners, risks

## Problem and users
Written for the owner, for the people and agents who build the v1 epics, and for Sofia (`bmad-agent-po`), who slices them. It builds on the brownfield feature record in [feature-baseline.md](feature-baseline.md) and the sources listed in the frontmatter.

**The problem.** Claude Code shows a conversation, not the machinery behind it. A developer who hands Claude a long task cannot see which subagents, background commands, monitors and workflow runs are alive, which went quiet or failed, how close each agent is to auto-compaction, or that Claude is waiting on a question. They find out late, by scrolling the chat.

**What spyrig is.** A live terminal dashboard beside Claude Code that shows everything a session runs, in real time, and says once, clearly, when the user is needed. It behaves like a small desktop: every panel is a window the user can move, dock, stack, maximize, minimize or close, and the default layout can always be restored. The owner's yardstick: "an intuitive windows-like experience" (2026-12-13).

**Why now.** spyrig is public now, and there is no going back (owner). The window system is most of the way there, and a stranger must be able to install, trust and understand it.

**Who it serves.** Developers who run Claude Code on Linux or WSL, mostly in VS Code's terminal. Their jobs: see what Claude is doing now; know when they are needed; check health and cost at a glance; dig into any process; arrange the screen their way; trust that it neither slows Claude Code nor leaks the session.

**Non-users in v1.** macOS and native Windows users; teams wanting a shared, web or remote dashboard; anyone wanting to steer Claude from the dashboard.

## OKRs
The owner's measures: quality bars measured locally, no telemetry, no adoption metrics. The owner agreed every band below.

**Objective 1. Every window behaves like a window.**

| ID | Handle | Measure | Today | Passable | Good | Excellent | How and when measured | Epics |
|---|---|---|---|---|---|---|---|---|
| OKR-1 | **Contract proof** | Failing window kind × capability checks in the real-terminal contract proof | 36 fail on cf1c327 | 0 fail (owner) | 0 fail, every skip named by the contract | 0 fail at 160x45, 78x24 and 46 columns, in all three test themes | Contract proof run on the release commit | E01, E02 |

**Objective 2. Quick frames, low CPU, beside Claude Code.**

| ID | Handle | Measure | Today | Passable | Good | Excellent | How and when measured | Epics |
|---|---|---|---|---|---|---|---|---|
| OKR-2 | **Frame time** | Animation frame median and p99, bench `frame.busy.160x45` | median 4.2 ms | median ≤ 5 ms, p99 < 40 ms (owner) | median ≤ 4 ms, p99 < 20 ms | median ≤ 2 ms, p99 < 10 ms | Bench on every change; below Passable fails the change | E05, E07 |
| OKR-3 | **Data refresh** | Busy-session refresh time, capped mode | one refresh seen at 164 ms | median ≤ 50 ms, max ≤ 250 ms | median ≤ 30 ms, max ≤ 150 ms | median ≤ 15 ms, max ≤ 75 ms | Bench on every change; below Passable fails the change | E07 |
| OKR-4 | **Idle CPU** | Share of one core, idle, Motion reduced | not measured | < 2% (owner) | < 1% | < 0.5% | One-minute average on every change; below Passable fails the change | E07 |
| OKR-5 | **Busy CPU** | Share of one core, busy session, capped, one-minute average | 27–40% seen, uncapped, very large session | ≤ 25% | ≤ 15% | ≤ 10% | One-minute average on every change; below Passable fails the change | E07 |

**Objective 3. Proof, not counts.**

| ID | Handle | Measure | Today | Passable | Good | Excellent | How and when measured | Epics |
|---|---|---|---|---|---|---|---|---|
| OKR-6 | **Coverage** | Line coverage of `scripts/spyrig/` | not measured | ≥ 90% | ≥ 95% | ≥ 98% | Coverage run on the release commit | E07 |
| OKR-7 | **Clean gate** | Full suite, real-terminal checks and golden compare on a loaded machine | 5 known load-sensitive tests | All green; known flaky tests isolated | All green, 0 flaky, full run < 10 min | All green, 0 flaky, full run < 5 min | Local full run on the release commit | E07 |

**Objective 4. A stranger gets it running.**

| ID | Handle | Measure | Today | Passable | Good | Excellent | How and when measured | Epics |
|---|---|---|---|---|---|---|---|---|
| OKR-8 | **First install** | Time from the public README to a live dashboard on a clean Linux or WSL machine, following only the docs | not possible: no licence, README says private | ≤ 10 min, no private credentials | ≤ 5 min | ≤ 2 min | Owner walk-through before each release | E06 |

**Counter-metrics (do not optimize)**
- **More tests (keeps OKR-6 and OKR-7 honest):** a test that only restates the code does not count; proof of behavior does.
- **Split to pass the cap (keeps INV-5 honest):** a module split only to get under 1,500 lines, with no coherent concern per file, is worse than the long file.
- **Speed by subtraction (keeps OKR-2 to OKR-5 honest):** turning motion off by default or dropping detail to win milliseconds is not a gain.

## Scope and non-goals
**In v1**
- Everything spyrig does today, at its current quality ([feature-baseline.md](feature-baseline.md), items marked **(built)**).
- Many process windows at once, the details window, and dragging a process out of the tree (E01).
- The window contract closed: 0 failing checks, every panel a window, the proof harness in the repository's tests (E02).
- Named layouts (E03).
- Keymaps and a keymap editor (E04).
- Hover (E05).
- Outside the epics (owner): the Messages setting is finished as a direct build, since it is already in progress; each known defect is a standalone backlog story:
  - an agent of a resumed workflow whose earlier attempt died shows stopped, not inactive forever;
  - grapheme width for U+FE0F and U+200D (the owner's call);
  - the mouse wheel moves 3 lines a notch on other screens;
  - help at 9–10 rows shows a body line;
  - folded tree rows no longer hide a running row;
  - the `last_activity` race is fixed.
- Public release: MIT licence, public install path, docs for strangers, versioning, the hook-event fix (E06).
- Performance and proof measured and met (E07).

**Later**
- **Several sessions as child windows:** comes in when one session window plus switching stops being enough. The session window's ✕ waits on it.
- **macOS and native Windows:** comes in with a process reader that does not need `/proc`.
- **Links:** the terminal decides what is a link and how it underlines it, so spyrig cannot fix the flicker (owner). Comes in if terminals give the app that control.
- **CI on hosted runners:** the local run is the gate for now (owner); comes in when the owner turns it on.

**Never**
- A controller: spyrig never sends input to Claude Code.
- A web, remote or team dashboard.
- A pip package or built app; spyrig runs from source.
- A log store, analytics or usage telemetry. spyrig measures itself only while recording, and the measurements stay local (owner).
- A replacement for Claude Code's own chat.

**What changes in the existing product**

| Stays as it is | Changes | Added | Must not change |
|---|---|---|---|
| Session finding and switching, process states, context and cost figures, attention signals, viewer, recording, machine outputs, themes and Motion | Opening a process no longer closes the one already open; dialogs stop closing on an outside click; the contract gaps close | Details window, named layouts, keysets and a keymap editor, hover, licence, changelog | Saved settings and layouts load; `--json` keys keep their meaning; the hook records metadata only; the default layout looks the same on a fresh start |

**Size check.** Seven epics is a lot for one release. The owner keeps all seven in v1 and expects to add more. Each addition comes back through an update of this PRD, so the epic map stays the one source Sofia slices from.

## Invariants
Restated from the owner's rules in the sources. Each is pass or fail for every epic.

- **INV-1 — Observer only:** spyrig shall never send input to Claude Code.
- **INV-2 — Nothing leaves the machine:** spyrig shall never send session data off the machine.
- **INV-3 — Hook records metadata only:** The hook shall record only event names, ids and timestamps.
- **INV-4 — Hook never blocks:** IF the hook meets an error, THEN the hook shall exit 0 without output.
- **INV-5 — No giant files:** No module in `scripts/spyrig/` shall pass 1,500 lines.
- **INV-6 — One-way imports:** Each module shall import only modules above it in the declared order.
- **INV-7 — Runs from source:** spyrig shall need nothing beyond Python 3.10+ and `rich` 13+.
- **INV-8 — Never installs:** IF `rich` is missing, THEN spyrig shall print install options and install nothing.
- **INV-9 — Clean exit:** WHEN spyrig exits by any path, spyrig shall restore the terminal modes.
- **INV-10 — No personal paths:** No repository file shall hold an absolute home path.
- **INV-11 — Help copies agree:** A change to keys, settings or flags shall update every copy of the help in the same change.
- **INV-12 — Demo current:** A user-visible change shall update the demo scenes and narration in the same change.
- **INV-13 — Contrast:** Each theme shall give text at least 4.5:1 contrast and marks at least 3:1.
- **INV-14 — Motion can stop:** WHEN Motion is off, spyrig shall draw no animation.
- **INV-15 — Format tolerance:** IF a Claude Code field is missing, THEN spyrig shall show "unknown".
- **INV-16 — Old state loads:** spyrig shall load settings and layouts that older versions saved.
- **INV-17 — Proved end to end:** Each user-visible behavior shall have a real-terminal check.
- **INV-18 — Fail first:** A new behavior's tests shall fail on the base commit before the change lands.
- **INV-19 — Stable JSON:** IF the meaning of a `--json` key changes, THEN spyrig shall bump `schema_version`.
- **INV-20 — No flashing:** spyrig shall flash no more than 3 times a second.
- **INV-21 — Color never alone:** spyrig shall show each state with a mark or word as well as its color.
- **INV-22 — Performance gate:** IF a change drops a measure of OKR-2 to OKR-5 below its Passable band, THEN the local gate shall fail the change.
- **INV-23 — Measure only while recording:** WHILE the recording feature is off, spyrig shall record no measurements of itself.
  The safety net still times frames but stores nothing (owner).

## Shared nouns and seams
| Noun | What it is | Major states | Record held by |
|---|---|---|---|
| **Session** | One Claude Code conversation | live, ended | Claude Code's transcript files |
| **Process** | Anything a session runs that spyrig shows: main session, agent, shell, monitor, workflow run | running, watching, quiet, inactive, waiting, done, failed, dead, stopped | Claude Code's transcripts and task files |
| **Wait** | Something that needs the user | open, acknowledged, answered | Transcripts plus the hook events file |
| **Window** | A rectangle in the workspace with its own controls | focused, floating, docked, stacked, maximized, minimized, closed | spyrig settings (`prefs.json`) |
| **Group** | Windows docked together with one set of controls | open, minimized | spyrig settings |
| **Layout** | Where every window is: default, preset or named | default, saved, active | spyrig settings |
| **Keyset** | A mapping of commands to keys | preset, user-saved, active | spyrig settings |
| **Setting** | One user choice on the settings screen | default, saved, overridden by a flag | spyrig settings |
| **Hook events file** | One line per Claude Code event for a session | written, trimmed past 1 MB | The plugin's hook |

```mermaid
erDiagram
  SESSION ||--o{ PROCESS : runs
  PROCESS ||--o{ WAIT : raises
  LAYOUT ||--o{ WINDOW : places
  GROUP ||--|{ WINDOW : docks
  PROCESS ||--o| WINDOW : "opens in"
  SESSION ||--|| HOOK_EVENTS_FILE : "logged in"
```

**Seams**

| System | What crosses | Other side owned by |
|---|---|---|
| Claude Code files | Transcripts, task files, status-line data read by spyrig | Anthropic (Claude Code) |
| Claude Code hooks | 14 event kinds written to the events file | Anthropic sets the events; spyrig owns the hook |
| Terminal | Screen output, keys, mouse, OSC 52 copy, OSC 8 links | VS Code's terminal (xterm.js) first; other terminals |
| Plugin marketplace | Install, update, uninstall through `/plugin` | Anthropic (Claude Code) |
| GitHub CLI (`gh`) | Actions status, only when `--gh` is set | GitHub |
| VS Code | Files opened by `E` and by links | Microsoft |

```mermaid
flowchart LR
  CC[Claude Code] -- transcripts, task files --> S[spyrig]
  CC -- hook events --> H[spyrig hook] -- events file --> S
  S -- frames, links, copy --> T[Terminal]
  T -- keys, mouse --> S
  S -. only with --gh .-> G[gh]
  S -- E, links --> V[VS Code]
```

## Journeys
- **UJ-1 — Dana watches a long run.** Dana starts spyrig beside Claude Code (built) and sees the main session, two agents and a test gate with an ETA (built). The gate fails; its box turns red and the bell rings once (built). She reads the failing line without opening the chat (built). An agent quiet for 3 minutes reads "inactive" (built; the stuck case is a backlog story).
- **UJ-2 — Dana answers a question she would have missed.** A permission question pulses the title and rings once (built). `!` jumps to it, even in another session (built).
- **UJ-3 — Ravi drills into a failing agent.** He opens three agents from the tree; each gets a tab beside the tree and none closes (E01). He reads the full line in the details window (E01), searches and copies the command (built), and returns to the tree with `v` (E01).
- **UJ-4 — Mei sets up her own desk.** She docks the tree across the top and floats help (E02), picks a high-contrast theme (built), and saves the arrangement as "review" (E03). It comes back the next day; `W r` restores the default (E02, E03).
- **UJ-5 — Sam installs it.** Sam finds the public repository (E06), installs with two `/plugin` commands (E06), and on first run sees how to get help (E06).

## Capabilities Matrix
| ID | Capability | Owning Epics | OKRs Moved |
|---|---|---|---|
| CAP-1 | **Session finding and switching** | built; backlog stories | — |
| CAP-2 | **Process visibility and states** | built; backlog stories | OKR-3 |
| CAP-3 | **Context, usage and cost** | built; E06 (model table check) | — |
| CAP-4 | **Attention and waits** | built | — |
| CAP-5 | **Process drill-down** (process windows, details, read, search, copy) | E01 | OKR-1 |
| CAP-6 | **Window system** (contract, every panel a window) | E02, E01 | OKR-1 |
| CAP-7 | **Layouts and keysets** | E03, E04 | OKR-1 |
| CAP-8 | **Pointer affordances** (hover) | E05 | OKR-2 |
| CAP-9 | **Customization and messages** (settings, look, Motion, messages) | built; the Messages build | OKR-2 |
| CAP-10 | **Distribution** (plugin, hook, docs, versioning) | E06 | OKR-8 |
| CAP-11 | **Performance and proof** | E07 | OKR-2, OKR-3, OKR-4, OKR-5, OKR-6, OKR-7 |

## Epic map
Agreed by the owner, all seven in v1, after splitting keymaps out of layouts and moving the Messages setting and the defects outside the epics. New epics are added here first.

### E01: Many process windows
CAP-5, CAP-6. A user monitors many processes at once: each process is a window of its own, opened beside the tree and tiled with the others, each carrying its own details, which the user can undock. Check: click 3 processes in the tree and see all 3 side by side, with the keys still in the tree. Moves OKR-1. Needs the contract proof from E02.

Saved for this epic:
- Opening a process never closes another process window (owner 2026-12-14).
- Working in the tree, a click on a process with no window creates its window, and the keys stay in the tree (owner).
- A click on a process whose window is already open focuses that window and gives it the keys (owner).
- A double-click on a process opens its window if needed, focuses the window and gives it the keys (owner).
- These replace the earlier rule that a single click only selects.
- A window a tree click creates opens as a tab beside the tree, tiled with the windows already open so they show side by side (owner).
- A process window's ✕ closes only that window.
- `v` in a maximized process window puts it back in its tab beside the tree and gives the tree the keys (owner 2026-12-14).
- Opened process tabs come back after a restart.
- Each process window is self-contained: its details sit inside it, docked, and the user can undock them into a window of their own (owner).
- Undocked details keep showing their process, and their title says which.
- Drag a tree row, or a listing's name, off its pane to open that process's window where it is dropped (owner 2026-12-06).

### E02: Window contract closed
CAP-6. The theme of v1: everything that can be a window acts like one: resizable, minimizable, maximizable, movable and dockable (owner). Every window kind passes every capability in the window contract, proved in a real terminal, and every panel that can be a window is one. Check: the contract proof reports 0 failures. Moves OKR-1. Needs nothing.

Saved for this epic:
- A group's ✕ and `W w` close the member with the keys.
- A floating dialog is an ordinary window; a click outside it no longer closes it.
- The viewer remembers its place.
- `W` plus arrows moves a window.
- A dialog docked at an edge, and a box pulled out, stay so after a restart.
- After `W r`, a process window is maximized.
- Dragging along the top row moves the window; the top edge counts only after the pointer leaves the top row and comes back.
- The double line under a tree docked on the top band is removed.
- A listing, a box alone on its page, and info's task list and details become windows of their own.
- The window-proof harness moves into the repository's tests.
- Cascade all: every window on the screen undocks and cascades, including the tree, the session window, settings, help and every other dialog (owner).
- The way back from a cascade is reset to the default layout (`W r`); cascade has no undo of its own (owner).

### E03: Named layouts
CAP-7. A user saves, switches and restores named layouts. Check: save a layout as "review", restart, and it comes back. Moves OKR-1. Needs the saved window state from E02.

Saved for this epic:
- Save, switch, copy, rename and delete named layouts; presets alongside; reset always available (owner 2026-12-06).
- Layouts saved by older versions still load.
- Layouts and keysets share one picker and one storage shape; E03 builds them, E04 reuses them.

### E04: Keymaps and keymap editor
CAP-7. A user edits the keymaps in an editor, saves their own keysets, and restores from them. Check: reassign a key by pressing it in the editor, save the keyset, restart, and the key still works. Moves OKR-1. Needs the picker and storage shape from E03.

Saved for this epic:
- Named keysets extend today's keymaps: the default keys are the first keyset (owner).
- Users edit the keymaps, save their own, and restore from them (owner).
- A keymap editor with a searchable list of actions and their keys, and a key listener to reassign a key by pressing it (owner; VS Code's keymap editor is the reference).
- Rebind any command on any screen; presets Default, Vim and Arrows (owner 2026-12-04, 2026-12-06).
- Conflicts are checked per screen; arrows, Enter, Esc and Tab can be rebound but never left unbound.
- Every copy of the keys follows the active keyset; translating a key costs under 10 µs.

### E05: Hover
CAP-8. A user points at things to learn about them. Check: rest on a truncated title and read its full text. Moves OKR-2. Needs nothing.

Saved for this epic:
- Hover is a setting, off or on; the default is OQ-8 (owner 2026-12-14).
- Highlight what is under the pointer; tooltips for truncated text, badges, buttons and key hints; previews of a process's last lines.
- Every tooltip's text is also reachable without a mouse.
- With hover off, a moving pointer costs nothing; with it on, only changed cells redraw.
- Hover keeps working in VS Code's terminal and does not worsen the lost-release problem.

### E06: Public readiness
CAP-3, CAP-10. The repository is already public (owner); this epic makes it fit for strangers. A stranger finds, installs and understands spyrig from it. Check: the OKR-8 walk-through on a clean machine. Moves OKR-8. Needs the other epics merged for the release itself.

Saved for this epic:
- MIT licence (owner); README no longer says "Internal use only".
- Install uses the public repository path and needs no private credentials.
- README, SKILL.md and help are correct and complete; the hook list names all 14 events; American English.
- A first-time user is shown how to get help (`?`, F10).
- Each release bumps the plugin version (semver), carries a changelog entry, and names the Claude Code versions it was tested with.
- The hook list is fixed so the check against the installed Claude Code's events passes.
- A test fails when the installed Claude Code has a model the window and price tables lack.

### E07: Performance and proof
CAP-11. The application is always performant (owner), and its speed and correctness are proved in a real pty. Check: a change that slows a frame below its Passable band fails the local gate; the release commit's coverage run meets Passable or better. Moves OKR-2 to OKR-7. Needs nothing to start; runs again at release.

Saved for this epic:
- Tests drive the real application in a real pty (owner).
- spyrig's built-in recording proves correctness and performance (owner).
- Local measurements prove correctness and performance: spyrig records its own frame times, refresh times and CPU use on the machine, for tests and benchmarks (owner). Nothing leaves the machine.
- spyrig measures itself only while the recording feature runs (`R` or `--record`); tests and benchmarks invoke recording to get measurements (owner).
- Performance checks run on every change, and a drop below Passable fails the change (owner).
- Measure coverage; `coverage.py` is not installed today.
- Fix or isolate the 4 load-sensitive journeys and 1 pty check.
- Visual and interaction checks at 160x45, 78x24 and 46 columns, in the phosphor, mono and terminal themes.
- Every read is bounded in capped mode; uncapped lifts the bounds at the user's choice (owner 2026-12-01).

**First epic: E02** (owner). The contract proof is the yardstick for E01 and E03, and its gaps are known and listed.

## Deferred decisions and risks
| ID | Decision or question | Settled by | Needed by |
|---|---|---|---|
| OQ-4 | **Window contract home:** move it into the repository as this PRD's companion | Owner | Before E02 starts |
| OQ-5 | **Frame-time safety net:** time only the drawing, not the terminal write | Owner, in E07 | E07 |
| OQ-6 | **Messages flag:** does the Messages setting need a command-line flag | The Messages build | That build |
| OQ-7 | **Coverage tool:** which tool measures OKR-6 | E07 | E07 |
| OQ-8 | **Hover default:** on or off | Owner, in E05 | E05 |
| OQ-9 | **Proof baseline:** the draft gave both "271 pass, 36 fail" and "271 of 336" for cf1c327; which total is right | E02 | E02 |
| OQ-10 | **`addendum.md`:** the draft cites it for state definitions, bounds and import order, but no such file exists | Owner | Before E02 starts |

Settled: OQ-1, licence: MIT (owner). OQ-2, CI: the local run stays the gate for now (owner). OQ-3, scope: all seven epics stay in v1 (owner). OQ-11, telemetry: local measurements only, taken only while recording (owner).

**Risks**
- **Claude Code changes its files or hook events.** spyrig tolerates missing fields (INV-15), and a test checks the hook list against the installed Claude Code.
- **Scope grows past one release.** The owner keeps all seven epics and expects to add more. Each addition updates this PRD first; Sofia's replan then re-slices only unstarted work.
- **Load-sensitive tests mask real failures.** E07 fixes or isolates them before the release gate.
