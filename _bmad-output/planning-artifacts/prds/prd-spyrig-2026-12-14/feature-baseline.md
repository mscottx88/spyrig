---
title: spyrig feature baseline
status: reference
created: 2026-12-14
updated: 2026-12-21
---

# spyrig feature baseline

Companion to [prd.md](prd.md). This file is the feature-level record of the brownfield draft: every feature requirement (FR-N), cross-cutting NFR and success-metric line the owner's sources yielded, each marked **(built)** or v1. The PRD keeps outcomes, invariants and the epic map. Each epic's own PRD takes its requirements from here and from the PRD's `Saved for this epic` lines. Requirements marked **(built)** describe what must not change in v1. Where this record and the PRD differ (scope, open questions, licence, CI), the PRD wins.

## 0. Document Purpose

This PRD describes spyrig as it exists on 2026-12-14 and what v1, its first public release, still needs. It is written for the owner, for whoever builds the remaining work (people or agents), and for the BMad steps that follow: architecture, epics and stories, and code review. Until now, spyrig was built from briefs and the owner's dated decisions without a PRD; this document collects those decisions in one place. Where an owner decision is quoted, its date is given. When two decisions conflict, the newest date wins.

Two companion documents carry detail this PRD only references:
- **The window contract**: every window kind and the capabilities each must have (C1–C16), the decided departures from Microsoft Windows behavior (D1–D8), and the known gaps (G1–G10). It was approved by the owner on 2026-12-13 and is the acceptance standard for every window feature (§4.7). It moves into the repo with this PRD (OQ-4).
- **`addendum.md`**: technical constraints, formulas and mechanisms that belong to architecture, not product.

Terms in §3 are used exactly as defined. Inferences not yet confirmed by the owner are tagged `[ASSUMPTION]` and indexed in §11. Requirements already met by the current build are marked **(built)**; the rest are v1 work.

## 1. Vision

spyrig is a companion to Claude Code: a live terminal dashboard that shows, in real time, everything a Claude Code session is doing. That covers its subagents, background commands, monitors and workflow runs, what each is saying, how much context and money it is using, and when it needs the user. Claude Code shows you a conversation. spyrig shows you the machinery behind it.

It runs in a terminal beside Claude Code and behaves like a small desktop. Every panel is a window that can be moved, docked, stacked, maximized, minimized or closed. The default layout makes sense from the first start and can always be reset. The owner's yardstick: "The idea is to create an intuitive windows-like experience" (2026-12-13).

Done means a polished tool that is very intuitive, easy to grasp at a glance, fast, highly customizable, and backed by excellent coverage and full-spectrum tests that prove it works end to end. It exposes every detail of Claude Code's processes, sessions, inputs and outputs. It must never grow so bloated that it underperforms, and it must never compromise on the quality of its tests (owner, 2026-12-14).

## 2. Target User

### 2.1 Jobs To Be Done

- **See what Claude is doing right now** without scrolling the chat: which agents and commands run, which went quiet, which failed.
- **Know when I'm needed**: a question, a permission prompt or a finished report should reach me, even from another session.
- **Check health and cost at a glance**: how close each agent is to auto-compaction, roughly what it costs, which test gates are running and how long they have left.
- **Dig into any process**: read a process's lines and the full text of any line, search them, and copy a command or output.
- **Arrange it my way**: put windows where I want them and keep that layout, with themes, icons, motion and keys to my taste.
- **Trust it on a shared machine**: it must not slow Claude Code down, eat the CPU, or leak what my session contains.

### 2.2 Non-Users (v1)

- Users of Claude Code on macOS or native Windows: spyrig reads `/proc` and supports Linux and WSL only (§7).
- Teams wanting a shared, web or remote dashboard: spyrig is local, per user, in a terminal.
- Anyone wanting to steer Claude from the dashboard: spyrig observes; it never sends input to Claude Code.

### 2.3 Key User Journeys

- **UJ-1. Dana watches a long build-and-test run.** Dana, a developer, asks Claude Code to implement a story while she reviews a PR. In a VS Code terminal beside the chat she runs `spyrig`, which opens this folder's live session maximized, with the process tree docked on the left. Boxes appear for the main session, two subagents and a test gate whose progress bar shows an ETA from the last run. She glances over between PR comments. **Climax:** the gate box turns red with `✗`, the bell rings once, and she sees the failing test's line without opening the chat. **Edge case:** the agent goes quiet for 3 minutes; its box reads "inactive" rather than leaving her guessing.

- **UJ-2. Dana answers a question she would have missed.** Claude asks a permission question while Dana's chat is scrolled away. The session's title pulses, the waiting count in the header goes up, and the bell rings once. She presses `!` to jump to the waiting item and switches to the chat to answer. **Edge case:** the question is in another live session on the machine; `!` still takes her there.

- **UJ-3. Ravi drills into a failing agent.** Ravi double-clicks a failed agent in the process tree. Its process window opens as a tab beside the tree, with the listing of its steps and, in the details window, the full text of the selected line. He opens two more agents the same way; each gets its own tab and nothing closes. He searches one listing with `/`, copies the failing command with `y`, then presses `v` to return to the tree. **Edge case:** the terminal is 46 columns wide; the process window opens maximized, and Esc returns him.

- **UJ-4. Mei sets up her own desk.** Mei pulls the process tree out of the session window and docks it across the top. She floats the help window to one side and switches the theme to one with more contrast. She saves the arrangement as a named layout, "review". The next day it comes back as she left it, and `W r` restores the default whenever she gets lost.

- **UJ-5. Sam installs it for the first time.** Sam finds spyrig on GitHub. Two `/plugin` commands in Claude Code install it, and the dashboard skill tells Sam to run `spyrig` in a terminal. A missing `rich` produces a clear message with install options; spyrig never installs anything on its own. On first run, the help (`?`) and the menu bar show every command with its key.

## 3. Glossary

- **Session**: one Claude Code conversation, identified by its session id. It is **live** while its Claude Code process runs, otherwise **ended**.
- **Main session**: the session's own transcript (the orchestrator).
- **Process**: anything the session runs that spyrig shows: the main session, an **agent** (a subagent started by the Task tool), a **shell** (a background command), a **monitor** (a Monitor tool watch) or a **workflow run** (a Workflow tool run, with its agents under it).
- **Box**: one process drawn as a pane in the grid.
- **Grid**: the boxes of the session's processes, filling the session window.
- **State**: a process's current condition, one of running, watching, quiet, inactive, waiting, done, failed, dead, stopped (defined in `addendum.md` §A3).
- **Gate**: a shell with a progress bar, or whose title names a gate or test run.
- **Wait**: something that needs the user: a question, a permission prompt, MCP input, a failed turn, an unread report, the user's turn.
- **Frame**: the whole screen: title bar, menu bar, workspace, window list, keys row and status bar.
- **Window**: a rectangle in the workspace with a title line and its own controls (− □/❐ ✕). It can be moved, resized, docked, stacked, maximized, minimized, closed and restored. Window kinds are listed in the window contract.
- **Session window**: the window showing one session; it opens maximized.
- **Pane**: a part of a window that shares borders with its neighbors and has no buttons of its own.
- **Process tree**: the window listing the session's processes parent → child, docked at the left by default.
- **Process window**: the window for one process. It holds the **listing** (the process's lines under a header of figures) and the **details** (the full text of the line selected in the listing). In v1 the details become a window of their own, the **details window**.
- **Dialog**: help, settings, info, the lists (sessions, waiting, history, overview) and the viewer. Each is an ordinary window.
- **Group**: windows docked together. A group has one set of controls, and minimizing one member minimizes the group.
- **Layout**: where every window is. The **default layout** is what a fresh start shows; a **named layout** is one the user saved.
- **Keyset**: a mapping of commands to keys. **Presets** ship with spyrig; users can save their own.
- **Message**: a short transient note saying what a key or command did. Where it appears is set by the Messages setting.
- **Motion**: animation (spinners, comet, gradients, pulse, sweeps, shimmer, screensaver), set to full, reduced or off.
- **Frame budget**: the time an animation frame may take before the safety net lowers the frame rate, then Motion.
- **Resource limits**: capped (the default; bounded reads and a safety net) or uncapped.
- **Hook events file**: the file the plugin's hook writes for each session, with event names and timestamps only.
- **Contract proof**: the automated real-terminal run that checks every window kind against the window contract and reports per kind and capability.

## 4. Features

### 4.1 Sessions: find, open, switch

**Description:** `spyrig` opens the current folder's live session. If several are live, it opens the session list. The user can switch sessions at any time and see every live session on the machine at once. Realizes UJ-1 and UJ-2.

#### FR-1: Open the right session (built)
A user can start spyrig with no arguments and see this folder's live session, or pick one by number or id prefix.
**Consequences (testable):**
- With one live session for the folder, it opens directly. With several, the session list opens with a live preview.
- `--list` prints the sessions; `spyrig 2` and `spyrig <id-prefix>` open that session.
- spyrig honors Claude Code's data locations (`$CLAUDE_CONFIG_DIR`, the `claude-<uid>` temp folders).

#### FR-2: Switch and survey sessions (built)
A user can switch sessions (`s`, `]`, `[`, `` ` ``), see every live session on the machine in one overview (`m`), and see dead sessions on request.
**Consequences (testable):**
- The overview shows one row per live session: project, title, state, waits, agents, commands, ctx %, cost, last activity.
- Sessions read for the overview never ring the bell and never save settings.

### 4.2 Process visibility

**Description:** Every process the session runs appears as a box and as a row in the process tree, with its state, latest output and figures, updated every refresh. Realizes UJ-1 and UJ-3.

#### FR-3: Every process is shown (built)
A user can see the main session, every agent, shell, monitor and workflow run (with each workflow agent under its run), each with its state and latest lines.
**Consequences (testable):**
- A process appears within one refresh of appearing in Claude Code's files.
- Shells show their last output lines, live CPU and memory, and whether they are still alive.
- A Playwright-style progress bar shows as a bar with an ETA from earlier runs of the same command or from the observed rate.
- Workflow runs show phases with agents done of started, tokens and result.

#### FR-4: States are exact and never mislead (built; one known defect)
A user can tell from a box's mark and words whether a process is running, quiet, inactive, waiting, done, failed, dead or stopped.
**Consequences (testable):**
- A live quiet command reads "running · quiet Nm", never inactive.
- An agent mid-turn and quiet for 2 minutes or more reads inactive.
- Finished processes hide after the "hide finished" time, never while something of their own still lives.
- **Defect to fix in v1:** an agent of a resumed workflow whose earlier attempt died shows inactive forever; it must show stopped.

#### FR-5: Errors stand out (built)
A user can see API errors, retries and tool errors in the failure color, with a `✗N` count over the last 15 minutes, dimmed as "recovered" a minute after a normal reply.

#### FR-6: Grid fills the window (built)
A user sees the boxes fill the session window without gaps, finished agents folded into one box, and overflow paged.

### 4.3 Context, usage and cost

**Description:** Each process shows how full its context is the way Claude Code computes it, how many replies remain before auto-compaction, its cache countdown, and an estimate of its cost. Realizes UJ-1.

#### FR-7: Context gauge matches Claude Code (built)
A user can read a ctx gauge that equals 100 − Claude Code's "N% until auto-compact", with warn at 70% or more and fail above 90%.
**Consequences (testable):**
- The window size is taken, in order, from the user setting or flag, then the status line, then the model table, then an estimate. An estimate is labeled as one.
- The compaction ETA uses the growth over the last 12 replies.

#### FR-8: Cost and usage indicators (built)
A user can see an estimated cost at API list prices (labeled ≈, an indicator only for subscriptions), the prompt-cache countdown, and, with the opt-in status line, the 5-hour and 7-day usage windows.

#### FR-9: Model and price tables stay current [v1]
A maintainer can update the model window and price tables in one place each, and a test fails when Claude Code's installed models include one the table lacks. `[ASSUMPTION: such a check is wanted; today the update is manual.]`

### 4.4 Attention and waits

**Description:** When the user is needed, spyrig says so once, clearly, and lets them jump to it. Realizes UJ-2.

#### FR-10: Signal a wait once (built)
A user is told about an unanswered question or permission prompt by a pulse or blink and a single bell. "Your turn" and "unread report" have their own marks.
**Consequences (testable):**
- The bell rings once per new wait, never repeatedly.
- The pulse changes luminance at most once a second (WCAG 2.3.1).
- Attention signals can be set to all, questions only or off.

#### FR-11: Jump to and acknowledge waits (built)
A user can list waits (`w`), jump to the next wait in any live session (`!`), and acknowledge one (`a`).

#### FR-12: Finish alerts (built)
A user is told when a gate or agent finishes: a header line for 15 seconds plus the bell, for all finishes, failures only, or off.

### 4.5 Process windows and their contents

**Description:** Opening a process (double-click, Enter, or a box line) opens its process window: the listing of its lines and the details of the selected line. In v1 a user can have as many process windows open as they like, as tabs beside the tree, and the details become a window of their own. Realizes UJ-3.

#### FR-13: Open a process window (built)
A user can open any process's window from the tree, the grid or the menus. With the tree on screen it opens beside the tree; otherwise it opens maximized.
**Consequences (testable):**
- Opening a process whose window is already open brings that window to the front; no duplicate opens.
- A box-line double-click opens the listing with the cursor on that line.

#### FR-14: Many process windows at once [v1]
A user can open as many process windows as they want. With the tree shown, each opens as a tab beside the tree, newest in front; existing process windows stay open (owner 2026-12-14).
**Consequences (testable):**
- Opening 3 processes from the tree gives 3 tabs beside the tree, newest in front, all listed in the window list.
- A single click on a tree row selects it. If that process's window is open, it comes to the front and the keys stay in the tree; if not, nothing opens.
- The ✕ closes only the front tab.
- `v` in a maximized process window puts it back in its tab beside the tree and gives the tree the keys (owner 2026-12-14).
- Opened process tabs come back after a restart, and `W r` restores the default.

#### FR-15: Details window [v1]
A user can treat a process window's details as a window: move, dock, float, maximize, minimize, close and reopen it (owner 2026-12-14).
**Consequences (testable):**
- On a fresh start it appears docked where the details pane is today, so the default layout looks unchanged.
- It shows the line selected in its own process's listing. Pulled out, it keeps showing its process, and its title says which.
- It passes every contract capability check (C1–C15) like any window.

#### FR-16: Read, search, wrap and copy (built)
A user can scroll a listing or details, follow new lines, find text (`/`, with "match N of M" and every word marked), wrap long lines (`u`), and copy a command, an output or the session's resume command (`y`, `Y`).
**Consequences (testable):**
- Copying works over OSC 52, plus `clip.exe` under WSL.
- Markdown in steps renders (bold, code, links); tool calls and logs stay verbatim.

#### FR-17: Whole-file viewer (built)
A user can open the selected process's whole transcript or log (`e`), rendered as steps (never raw JSON), following new lines and keeping the last 20,000. `E` opens it in VS Code, the only place spyrig opens an editor.

### 4.6 Process tree

#### FR-18: Tree as a window (built)
A user can see the session's processes as a tree, parent → child, in a window docked at the left by default (a quarter of the session window, at least 24 columns, hidden below 47 columns). Like any window, it can be minimized, closed (`v`), pulled out, docked elsewhere and restored.
**Consequences (testable):**
- `v` shows or hides the tree from any window, and acts on nothing else (owner 2026-12-13).
- Folding works with ←/→ and `-`/`=`.
- The tree's position is saved and restored after a restart.

#### FR-19: Drag a process out of the tree [v1] `[ASSUMPTION: v1, not later]`
A user can drag a tree row, or a listing's name, off its pane to open that process's window where it is dropped (owner 2026-12-06, "missing direct way").

### 4.7 Windows and layout

**Description:** Every panel that can be a window is one: "Any window that can be a window is a window. What the user does is up to them. The layout should be intuitive from the start and resettable." (owner 2026-12-13). The window contract is the acceptance standard: every window kind must pass every capability it lists, proved in a real terminal. Realizes UJ-4.

#### FR-20: One capability set for every window kind
A user can do the same things with every window, whatever its kind: focus (C1), move (C2), resize (C3), maximize and restore (C4), minimize (C5), close and reopen (C6), dock to an edge (C7), dock into another window (C8), undock (C9), stack and unstack (C10), tile and undo (C11), toggle the tree (C12), and have it remembered after a restart (C13). `W r` resets everything to the default layout (C14).
**Consequences (testable):**
- The contract proof shows every kind × capability passing, or skipped for a reason the contract gives.
- On cf1c327 the proof showed 271 pass and 36 fail. v1 requires 0 fail.
- Docked windows share one set of controls, and minimizing one minimizes the group (owner 2026-12-12).

#### FR-21: Windows-like mouse and keys (built)
A user can click a window to bring it to the front without acting inside it. In the front window a click selects and a double-click opens. Keys act on the front window only. Title bars drag, borders resize, and double-clicking a title maximizes.
**Consequences (testable):**
- Clicking an unfocused window only focuses it (owner 2026-12-13).
- Window chrome (buttons, scroll bars) acts on the first click (D5).
- Buttons act on release; dragging off a button or pressing Esc cancels.

#### FR-22: Close the contract gaps [v1]
A user gets the behavior the contract decided, where the build still differs:
- **G1/D6:** a group's ✕ and `W w` close the member with the keys.
- **D2:** a floating dialog is an ordinary window; a click outside it no longer closes it.
- **D3:** the viewer remembers its place.
- **D7:** `W` plus arrows moves a window.
- **G3, G4:** the keyboard gaps listed in the contract.
- **G6:** a dialog docked at an edge is remembered after a restart.
- **G7:** a box pulled out stays pulled out after a restart.
- **G8:** after `W r`, a process window is maximized.
- **G9, G10:** dragging along the top row moves the window; the top edge counts only after the pointer leaves the top row and comes back.
- The double line under a tree docked on the top band is removed.

#### FR-23: Every panel a window [v1] `[ASSUMPTION: v1, not later]`
A user can make a process window's listing, a box alone on its page, and info's task list and details into windows of their own, as with the details (FR-15).

#### FR-24: Named layouts [v1]
A user can save the current layout under a name, switch between named layouts and built-in presets, and copy, rename or delete their own (owner 2026-12-06, "layouts and saved layouts are options"). Reset is always available.
**Consequences (testable):**
- Contract check C15 passes.
- A named layout survives a restart, and layouts saved by older versions still load.

#### FR-25: Unbroken frame (built)
A user sees one unbroken outer frame: full-height side lines with tees, on every row, in every theme (owner 2026-12-06). The maximized session window keeps its title line.

### 4.8 Navigation, keys, menus and mouse

#### FR-26: One navigation model (built)
A user can rely on the same keys meaning the same thing on every screen (owner 2026-12-01: "make sure all navigation is consistent"): arrows and hjkl move, Tab cycles in drawn order, Home/End go to the ends, PgUp/PgDn page, Esc goes back one step, `/` searches. Each exception is documented.

#### FR-27: Everything reachable two ways (built)
A user can reach every command from the menu bar (F10 or Alt+letter, each item showing its key) and from a key. Everything the mouse does has a key too, and the keys row shows the front window's keys with `?` first.

#### FR-28: Keysets [v1] `[ASSUMPTION: v1, not later]`
A user can rebind any command on any screen, choose from presets (Default, Vim, Arrows), and save their own named keysets (owner 2026-12-04, 2026-12-06).
**Consequences (testable):**
- Conflicts are checked per screen.
- Arrows, Enter, Esc and Tab can be rebound but never left unbound.
- Every copy of the keys (keys row, help, menus, messages, settings) follows the active keyset.
- Translating a key costs under 10 µs.

#### FR-29: Terminal quirks handled (built)
A user in VS Code's terminal gets working mouse drags even when the terminal loses a mouse release (restart-style reset, then pick-follow-drop), pasted text is never taken as keys, and the mouse can be set to need terminal focus.

#### FR-44: Hover [v1]
A user can point at things to learn about them, as in Windows (owner 2026-12-14, "add hover and links"). Hover is a setting: off, or on (the default to be decided, OQ-8).
**Consequences (testable):**
- **Highlight:** the button, tab, row or window-list entry under the pointer is lit, and the highlight goes as the pointer leaves.
- **Tooltips:** after the pointer rests a moment on something cut short or terse, a tooltip shows its full text or meaning: a truncated title or line, a badge (`✗3`, `⇆`, cache cold, the ctx gauge), a button or a key hint. The tooltip never covers what it explains and goes when the pointer moves on.
- **Preview:** resting on a window-list entry, a process tab or a tree row shows that process's last lines in a small floating box. `[ASSUMPTION: previews are in v1 with highlight and tooltips.]`
- **Mouse-free equivalent:** every tooltip's text is also reachable without a mouse (help, the details, or a key on the selected item).
- **Cost:** with hover off, a moving pointer costs nothing, as today. With hover on, pointer moves never redraw more than the changed cells, and a frame with hover changes stays within the frame budget (NFR-1).
- **VS Code's terminal:** hover keeps working, and does not make the lost-release problem worse.

#### FR-45: Links [v1]
A user can Ctrl+click a file path or URL that spyrig shows to open it: a path opens in the editor, a URL in the browser. spyrig marks these as real terminal links (OSC 8) instead of relying on the terminal guessing.
**Consequences (testable):**
- Paths in steps, details, the viewer and info (transcripts, logs, output files, edited files) and URLs in output are links; text that only looks like a path is not.
- **No flicker:** a link's hover underline stays steady while the pointer rests on it. Today the underline VS Code draws on detected links flickers (owner 2026-12-14), likely because spyrig rewrites the row under the pointer on refreshes and animation; rows that did not change are no longer rewritten.
- In terminals without OSC 8 support, links show as plain text with nothing broken.

### 4.9 Customization

#### FR-30: Settings, saved (built)
A user can change every setting on one searchable settings screen, grouped in sections. Each change applies at once and is saved. Flags override settings for one run, and `--fresh` ignores saved settings.

#### FR-31: Look (built)
A user can choose from 13 themes and 3 icon sets (emoji, symbols, ASCII). The ASCII set draws everything, including tree branches and scroll bars, in ASCII.
**Consequences (testable):** every fixed theme color reaches 4.5:1 contrast against its background.

#### FR-32: Motion, under the user's control (built)
A user can set Motion to full, reduced or off, and switch each effect on or off: spinners and their style, snooze, comet (off, on output, or on focus) and its speed, gradient borders, celebrations, shimmer, pulse, animation while unfocused, and the screensaver.
**Consequences (testable):**
- Nothing animates when nothing moves.
- Animation pauses while the terminal is unfocused unless set otherwise.
- With Resource limits capped, frames slower than the frame budget first halve the frame rate, then reduce Motion for that run only, with a note saying so.

#### FR-33: Messages setting [v1, in build]
A user can choose where messages appear: rise (the default: rises and fades just above the window list), toast, marquee across the status line, or the keys row (owner 2026-12-14).
**Consequences (testable):**
- In a real terminal, a rise message stays visible for its whole 3-second life and rises 3 rows.
- A message never blocks a click on what is under it.

### 4.10 Panels for the whole machine and the session's history

#### FR-34: Info, history and system (built)
A user can open info (`i`: background tasks, workflow runs and monitors, with details and output, searchable), the session's history (`H`: events newest first), and the header's machine indicators (CPU, load, memory, disk, and the Windows C: drive under WSL) as numbers, percents or bars.

### 4.11 Recording and playback

#### FR-35: Record and play (built)
A user can record the screen (`R`, or `--record FILE`) to an asciicast file and play it back (`--play`), with pause, seek and speed.
**Consequences (testable):** the recording holds keys, pasted text and mouse events, and the docs warn the user to check a recording before sharing it.

### 4.12 Text and machine outputs

#### FR-36: Snapshots and accessible outputs (built)
A user or script can get a one-shot frame (`--once`), a linear text form per refresh for screen readers (`--plain`), one line per change (`--announce`), or NDJSON (`--json`) whose keys are always present.
**Consequences (testable):**
- `--json` carries `schema_version`, and a change in meaning bumps it.
- `--once` never animates and never writes files.

### 4.13 Plugin, install and public release

**Description:** spyrig ships as a Claude Code plugin with a skill, a launcher and hooks. v1 is its first public release (owner 2026-12-14). Realizes UJ-5.

#### FR-37: Install, update, uninstall (built for the private repo)
A user can install with `/plugin marketplace add <repo>` and `/plugin install spyrig@spyrig`, put a `spyrig` launcher on their PATH (`--install-launcher`, which never overwrites a file it did not write unless `--force`), update with `/plugin update`, and uninstall cleanly.
**Consequences (testable):**
- `claude plugin validate .` passes.
- spyrig checks for `rich` and prints install options; it never installs anything itself.

#### FR-38: Hooks record events only (built)
The plugin's hook records one line per Claude Code event (14 events) with event names, ids and timestamps only.
**Consequences (testable):**
- Tool inputs and outputs, prompts, summaries, last messages and free-text reasons are never copied.
- The hook never blocks or fails Claude Code: it swallows every error, prints nothing, exits 0, and uses the standard library only.
- The events file is private to the user (mode 0600) and stays bounded (trimmed past 1 MB).
- Without hooks, spyrig still works, shows unanswered questions only, and says "hooks not installed".

#### FR-39: Ready for the public [v1]
A stranger can find, install and understand spyrig from its public repository.
**Consequences (testable):**
- **Licence:** the repository carries an open-source licence, and README no longer says "Internal use only".
- **Install path:** install uses the public repository path and needs no private git credentials.
- **No internal names:** no brand theme, internal project names or private install paths anywhere in the repository (done 2026-12-14: the brand theme was removed, the test-lock names are `$SPYRIG_TEST_LOCK` and `SPYRIG_AGENT` with default `/tmp/spyrig-tests.lock`, and install points at the public repository).
- **Docs:** README, SKILL.md and help are correct and complete: the hook list names all 14 events, and the README and code agree on which frame rates need uncapped. Docs are written in American English.
- **First run:** a first-time user is shown how to get help (`?`, F10).
- **Versioning:** a published version number and changelog accompany each release (§6).

### 4.14 Optional integrations

#### FR-40: Opt-in extras (built)
A user can opt in to the status-line usage windows (terminal UI only), a test-lock queue line, BMAD story keys with agent-hours and points, and a GitHub Actions footer (`--gh`, every 60 s, read through `gh`).
**Consequences (testable):** with an extra off, spyrig reads nothing for it and calls nothing external.

## 5. Cross-Cutting NFRs

### 5.1 Performance
- **NFR-1 Frame time.** An animation frame (drawn from the last refresh's data) takes a median of 5 ms or less, and its p99 stays under the 40 ms frame budget, at 160x45 with a busy session (bench case `frame.busy.160x45`). Measured 2026-12-14: median 4.2 ms on the owner's machine, 4.8 ms in a test terminal.
- **NFR-2 Data refresh.** A data refresh of a busy session takes a median of 50 ms or less, and never more than 250 ms, in capped mode. `[ASSUMPTION: targets set from the owner's 2026-12-14 log, where one refresh took 164 ms; confirm.]`
- **NFR-3 CPU.** Idle with Motion reduced, spyrig uses under 2% of one core. With Motion full at 20 fps and the comet on focus, it uses about 10%. A busy session in capped mode uses no more than 25% of one core averaged over a minute. `[ASSUMPTION: 25%; the owner saw 27–40% on 2026-12-14 with a very large session and uncapped limits.]`
- **NFR-4 No cost when still.** With nothing moving, the animation tick stops, and a still or hovering mouse costs nothing.
- **NFR-5 Bounded reads.** In capped mode, every read is bounded (box lines, viewer lines, tail sizes; listed in `addendum.md` §A4). Uncapped lifts the bounds at the user's choice: "If the user wants to drain their whole machine they can" (owner 2026-12-01).

### 5.2 Code health
- **NFR-6 No giant files.** No module passes 1,500 lines, and a test enforces it with no exceptions. The original 13,000-line `dashboard.py` must never come back (owner 2026-12-14). Today's largest module is `render.py` at 1,254 lines.
- **NFR-7 Layering.** Imports go one way, in a declared order, and a test enforces it (`addendum.md` §A1).
- **NFR-8 Runs from source.** spyrig has nothing to build or install beyond Python 3.10+ and `rich` 13+.

### 5.3 Test rigor
- **NFR-9 Proof, not counts.** Every user-visible behavior is proved end to end. Unit tests cover logic. Real-terminal (pty) checks drive keys and mouse and assert what is on screen. Golden frames catch unintended visual change. The contract proof covers every window kind and capability. "never compromise on its quality of tests" (owner 2026-12-14).
- **NFR-10 Fail first.** A new behavior's tests are shown failing on the base commit before the change lands.
- **NFR-11 Every fault gets a check.** Every interaction and every reported fault gets a real-terminal check (owner 2026-12-02).
- **NFR-12 Coverage.** Line coverage of `scripts/spyrig/` is measured and at least 90%, and every module has tests. `[ASSUMPTION: 90%; coverage is not measured today.]`
- **NFR-13 Three looks, three sizes.** Visual and interaction checks run at 160x45, 78x24 and 46 columns, in the phosphor, mono and terminal themes.
- **NFR-14 The local run is the gate.** The full suite runs locally in under 10 minutes, because CI is manual-only. `[ASSUMPTION: a public repo may enable CI; see OQ-2.]`
- **NFR-15 No flaky tests.** Known load-sensitive tests (4 journeys, 1 pty check) are fixed or isolated so that a full run passes on a loaded machine.

### 5.4 Compatibility
- **NFR-16 Platforms.** Linux and WSL, Python 3.10 through the current release, `rich` 13+.
- **NFR-17 Terminals.** VS Code's integrated terminal (xterm.js) is the primary target. Truecolor is used only when `COLORTERM` says so. Glyph widths follow xterm.js, and frames are exactly the screen width in every icon set.
- **NFR-18 Claude Code changes.** spyrig tracks Claude Code's files and hook events (§6).

### 5.5 Accessibility
- **NFR-19.** Text contrast is at least 4.5:1, and non-text marks at least 3:1. Motion follows WCAG 2.2.2 (can be turned off) and 2.3.1 (no more than 3 flashes a second). Color is never the only signal. `--plain` and `--announce` serve screen readers.

### 5.6 Privacy and safety
- **NFR-20 Read-only.** spyrig only reads Claude Code's local files, and calls `gh` only when asked. It writes only its settings, ETA history, the hook's events file and recordings the user asks for. It never sends data anywhere.
- **NFR-21 Hook minimalism.** The hook records event metadata only (FR-38).
- **NFR-22 No personal paths.** No absolute home path appears in any repository file, and a test scans the whole tree.
- **NFR-23 Clean exit.** Terminal modes (mouse, alternate screen) are restored on every exit: quit, Ctrl+C, crash, SIGTERM, and Ctrl+Z (restored after `fg`).

### 5.7 Documentation consistency
- **NFR-24 Help copies agree.** Every copy of keys, settings and flags (help screen, settings descriptions, keys row, `--help`, SKILL.md, README) changes in the same change. A test checks that the copies agree, not just a few words.
- **NFR-25 Demo current.** A user-visible change updates the demo's scenes and narration in the same change. Regenerating the video is the owner's step.

## 6. Claude Code Compatibility and Versioning

- **FR-41: Follow Claude Code's formats.** When Claude Code changes its transcript fields, task files or hook events, spyrig keeps working: unknown fields are ignored, and a missing field shows "unknown", never a crash. A test checks the plugin's hook events against those the installed Claude Code offers. That test fails today because the installed Claude Code no longer lists one event; v1 fixes the hook list.
- **FR-42: Versioned releases.** Each public release bumps the plugin version (semver), carries a changelog entry, and states the Claude Code versions it was tested with. `[ASSUMPTION]`
- **FR-43: Stable machine output.** `--json`'s schema changes only with a `schema_version` bump, and saved settings and layouts from older versions keep loading.

## 7. Non-Goals

- Not a controller: spyrig never sends input to Claude Code or changes its settings, except the opt-in status-line entry the user adds themselves.
- Not a web, remote or team dashboard: it is local, per user, in a terminal.
- Not for macOS or native Windows in v1.
- Not a pip package or a built app: it runs from source.
- Not a log store or analytics: it keeps nothing beyond settings, ETA history, the bounded events file, and recordings the user asks for.
- No usage telemetry, ever.
- Not a replacement for Claude Code's own UI: the chat stays where the user talks to Claude.

## 8. v1 Scope

### 8.1 In Scope
- Everything marked **(built)** above, at its current quality.
- Messages setting (FR-33), finished and verified in a real terminal.
- Many process windows and the details window (FR-14, FR-15).
- The contract gaps (FR-22), so that the contract proof passes with 0 failures.
- Every panel a window (FR-23) `[ASSUMPTION]`.
- Named layouts (FR-24) and keysets (FR-28), sharing one picker and one storage shape `[ASSUMPTION: both in v1]`.
- Dragging a process out of the tree (FR-19) `[ASSUMPTION]`.
- Fixing "inactive forever" (FR-4) and the other backlog defects:
  - grapheme width for U+FE0F and U+200D (the owner's call);
  - the mouse wheel moves 3 lines a notch on other screens;
  - help at 9–10 rows has no body line;
  - folded tree rows hide a running row;
  - the `last_activity` race.
- Hover and links (FR-44, FR-45), including the steady link underline.
- Public-release readiness (FR-39), versioning (FR-42), and the hook-event fix (FR-41).
- Performance targets met and measured (NFR-1 to NFR-5); coverage measured and met (NFR-12).
- The window-proof harness moved into the repository's tests.

### 8.2 Out of Scope for v1
- **Several sessions as child windows** (plan v2, step 3): large, and v1 is usable with one session window plus session switching. `[NOTE FOR PM]` The owner once planned it, and the session window's ✕ (D1) waits on it.
- **macOS and native Windows support:** needs a different process reader.
- **Regenerating the demo video:** the owner's step, done when the owner chooses.

## 9. Success Metrics

**Primary**
- **SM-1 Contract proof:** 100% of window kind × capability checks pass (271 of 336 checked on cf1c327; v1 target 0 fail). Validates FR-20, FR-22, FR-15.
- **SM-2 Frame time:** animation frame median ≤ 5 ms and p99 < 40 ms at 160x45 busy; data refresh median ≤ 50 ms. Validates NFR-1, NFR-2.
- **SM-3 Test gate:** full suite, real-terminal checks (all looks) and golden compare all green on the release commit, with no known flaky tests. Validates NFR-9, NFR-15.
- **SM-4 Coverage:** line coverage of `scripts/spyrig/` ≥ 90%. Validates NFR-12.

**Secondary**
- **SM-5 File size:** largest module ≤ 1,500 lines (today 1,254). Validates NFR-6.
- **SM-6 Idle CPU:** under 2% with Motion reduced, about 10% at full motion with the comet on focus. Validates NFR-3.
- **SM-7 Doc agreement:** the help-copies test passes and the README hook list matches `hooks.json`. Validates NFR-24, FR-39.

**Counter-metrics (do not optimize)**
- **SM-C1 Test count:** more tests is not the goal; proof of behavior is. A test that only re-states the code does not count toward SM-3. Counterbalances SM-3 and SM-4.
- **SM-C2 Splitting files to pass the cap:** a module split only to get under 1,500 lines, with no coherent concern per file, is worse than the long file. Counterbalances SM-5.
- **SM-C3 Frame time by dropping features:** turning motion off by default or dropping detail to win milliseconds is not a gain. Counterbalances SM-2.

## 10. Open Questions

1. **OQ-1:** Which open-source licence? (FR-39)
2. **OQ-2:** Will the public repository run CI on hosted runners? (NFR-14)
3. **OQ-3:** Are keysets, named layouts, every-panel-a-window and drag-out all v1, or is some of it a v1.x? (§8)
4. **OQ-4:** Should the window contract move into the repository (for example `_bmad-output/planning-artifacts/window-contract.md`) as this PRD's companion?
5. **OQ-5:** Should the frame-time safety net time only the drawing, not the terminal write? The owner's call; current data shows the write costs 0.1 ms. (FR-32)
6. **OQ-6:** Does the Messages setting need a command-line flag? (FR-33)
7. **OQ-7:** What should the coverage target be, and which tool measures it? `coverage.py` is not installed today. (NFR-12)
8. **OQ-8:** Should Hover be on or off by default? On is more discoverable; off keeps a moving pointer free of cost. (FR-44)

## 11. Assumptions Index

- §4.3 FR-9: a test should fail when Claude Code adds a model the table lacks.
- §4.6 FR-19: dragging a process out of the tree is v1.
- §4.7 FR-23: every panel a window is v1.
- §4.8 FR-28: keysets are v1.
- §4.8 FR-44: pointer previews are v1 along with highlight and tooltips.
- §5.1 NFR-2: data-refresh targets of a 50 ms median and a 250 ms maximum.
- §5.1 NFR-3: a 25% CPU ceiling for a busy session in capped mode.
- §5.3 NFR-12: a 90% line-coverage target.
- §5.3 NFR-14: the local suite stays the gate (CI is open, OQ-2).
- §6 FR-42: semver releases with a changelog and tested Claude Code versions.
- §8.1: named layouts and keysets are both v1, sharing one picker.
