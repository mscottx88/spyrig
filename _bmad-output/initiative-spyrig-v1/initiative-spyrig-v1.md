---
type: initiative
title: "spyrig v1: a public, window-like live dashboard for Claude Code"
okrs: [OKR-1, OKR-2, OKR-3, OKR-4, OKR-5, OKR-6, OKR-7, OKR-8]
sources:
  - _bmad-output/planning-artifacts/prds/prd-spyrig-2026-12-14/prd.md
companions:
  - _bmad-output/planning-artifacts/prds/prd-spyrig-2026-12-14/feature-baseline.md
  - _bmad-output/planning-artifacts/prds/prd-spyrig-2026-12-14/extract-window-contract.md
risk: high
---

# spyrig v1: a public, window-like live dashboard for Claude Code

## Description

spyrig v1 makes the dashboard a small desktop where every panel acts as a window, lets a stranger install and trust it from the public repository, and proves its speed and correctness locally. The [spyrig v1 PRD](../planning-artifacts/prds/prd-spyrig-2026-12-14/prd.md) is the source; the built product is recorded in [feature-baseline.md](../planning-artifacts/prds/prd-spyrig-2026-12-14/feature-baseline.md).

## Outcome

A developer running Claude Code on Linux or WSL installs spyrig from the public repository in under 10 minutes, and every window passes the window contract (0 failing checks) within the frame and CPU budgets.

## OKRs

| ID | Measure | Baseline | Passable | Good | Excellent | How Measured | Owning Children |
| --- | --- | --- | --- | --- | --- | --- | --- |
| OKR-1 | Failing window kind × capability checks in the real-terminal contract proof | 36 fail on cf1c327 | 0 fail (owner) | 0 fail, every skip named by the contract | 0 fail at 160x45, 78x24 and 46 columns, in all three test themes | Contract proof run on the release commit | E02, E01 (also E04) |
| OKR-2 | Animation frame median and p99, bench `frame.busy.160x45` | median 4.2 ms | median ≤ 5 ms, p99 < 40 ms (owner) | median ≤ 4 ms, p99 < 20 ms | median ≤ 2 ms, p99 < 10 ms | Bench on every change; below Passable fails the change | E07, E05 |
| OKR-3 | Busy-session refresh time, capped mode | one refresh seen at 164 ms | median ≤ 50 ms, max ≤ 250 ms | median ≤ 30 ms, max ≤ 150 ms | median ≤ 15 ms, max ≤ 75 ms | Bench on every change; below Passable fails the change | E07 |
| OKR-4 | Share of one core, idle, Motion reduced | not measured | < 2% (owner) | < 1% | < 0.5% | One-minute average on every change; below Passable fails the change | E07 |
| OKR-5 | Share of one core, busy session, capped, one-minute average | 27–40% seen, uncapped, very large session | ≤ 25% | ≤ 15% | ≤ 10% | One-minute average on every change; below Passable fails the change | E07 |
| OKR-6 | Line coverage of `scripts/spyrig/` | not measured | ≥ 90% | ≥ 95% | ≥ 98% | Coverage run on the release commit | E07 |
| OKR-7 | Full suite, real-terminal checks and golden compare on a loaded machine | 5 known load-sensitive tests | All green; known flaky tests isolated | All green, 0 flaky, full run < 10 min | All green, 0 flaky, full run < 5 min | Local full run on the release commit | E07 |
| OKR-8 | Time from the public README to a live dashboard on a clean Linux or WSL machine, following only the docs | not possible: no licence, README says private | ≤ 10 min, no private credentials | ≤ 5 min | ≤ 2 min | Owner walk-through before each release | E06 |

Counter-metrics (PRD, OKRs): a test that only restates the code does not count toward OKR-6 or OKR-7; a split made only to pass the module cap does not satisfy INV-5; turning motion off or dropping detail does not count as a speed gain for OKR-2 to OKR-5.

## Capabilities

| ID | Capability / Workstream | Owning Children | OKRs Moved |
| --- | --- | --- | --- |
| CAP-1 | **Session finding and switching** | built; backlog stories | — |
| CAP-2 | **Process visibility and states** | built; backlog stories | OKR-3 |
| CAP-3 | **Context, usage and cost** | built; E06 (model table check) | — |
| CAP-4 | **Attention and waits** | built | — |
| CAP-5 | **Process drill-down** (process windows, details, read, search, copy) | E01 | OKR-1 |
| CAP-6 | **Window system** (contract, every panel a window) | E02, E01 | OKR-1 |
| CAP-7 | **Layouts and keysets** | E02, E04 | OKR-1 |
| CAP-8 | **Pointer affordances** (hover) | E05 | OKR-2 |
| CAP-9 | **Customization and messages** (settings, look, Motion, messages) | built; the Messages build | OKR-2 |
| CAP-10 | **Distribution** (plugin, hook, docs, versioning) | E06 | OKR-8 |
| CAP-11 | **Performance and proof** | E07 | OKR-2, OKR-3, OKR-4, OKR-5, OKR-6, OKR-7 |
| E01 | **Many process windows** | epic-many-process-windows | OKR-1 |
| E02 | **Window contract closed** | epic-window-contract-closed | OKR-1 |
| E03 | **Named layouts** | epic-window-contract-closed (story 7) | OKR-1 |
| E04 | **Keymaps and keymap editor** | epic-keymaps-and-keymap-editor | OKR-1 |
| E05 | **Hover** | epic-hover | OKR-2 |
| E06 | **Public readiness** | epic-public-readiness | OKR-8 |
| E07 | **Performance and proof** | epic-performance-and-proof | OKR-2, OKR-3, OKR-4, OKR-5, OKR-6, OKR-7 |

## Invariants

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

## Done when

- The contract proof run on the release commit reports 0 failing checks (OKR-1 Passable).
- The release commit's benches meet Passable or better on OKR-2 to OKR-5, and the local gate fails a change that drops below (INV-22).
- The release commit's coverage run meets OKR-6 Passable, and the full suite is green with known flaky tests isolated (OKR-7 Passable).
- The owner installs spyrig on a clean Linux or WSL machine from the public README in 10 minutes or less with no private credentials (OKR-8 Passable).
- Every epic E01 to E07 is closed through its retrospective, and INV-1 to INV-23 hold on the release commit.

## Boundaries

- Non-goal: several sessions as child windows; the session window's ✕ waits on it (PRD, Later).
- Non-goal: macOS and native Windows support, which waits on a process reader without `/proc` (PRD, Later).
- Non-goal: fixing link flicker, which the terminal controls (PRD, Later).
- Non-goal: CI on hosted runners; the local run stays the gate (PRD, Later).
- Non-goal: a controller, a web, remote or team dashboard, a pip package or built app, a log store, analytics or telemetry, or a replacement for Claude Code's chat (PRD, Never).
- Touch point: the Messages setting is a direct build outside the epics; owner: the Messages build.
- Touch point: the six known defects are standalone stories in `backlog/`; owner: the backlog.
- Must not change: saved settings and layouts load, `--json` keys keep their meaning, the hook records metadata only, and the default layout looks the same on a fresh start.

## References

- prd — _bmad-output/planning-artifacts/prds/prd-spyrig-2026-12-14/prd.md, section Epic map
- prd — _bmad-output/planning-artifacts/prds/prd-spyrig-2026-12-14/prd.md, section Capabilities Matrix
- companion — _bmad-output/planning-artifacts/prds/prd-spyrig-2026-12-14/feature-baseline.md
- companion — _bmad-output/planning-artifacts/prds/prd-spyrig-2026-12-14/extract-window-contract.md

## Notes

- Decision: 2026-12-22 the epic split is adopted verbatim from the PRD's Epic map, E01 to E07, build order E02 first (owner, PRD "First epic: E02").
- Decision: 2026-12-22 OQ-4 settled by the owner: the window contract is rebuilt in the repository as E02's companion, `tickets/epic-window-contract-closed/window-contract.md`.
- Open question: OQ-5 frame-time safety net: time only the drawing, not the terminal write; owner, in E07.
- Open question: OQ-6 Messages flag: does the Messages setting need a command-line flag; the Messages build.
- Open question: OQ-7 coverage tool: which tool measures OKR-6; E07.
- Open question: OQ-8 hover default: on or off; owner, in E05.
- Open question: OQ-9 proof baseline: "271 pass, 36 fail" or "271 of 336" for cf1c327; E02.
- Open question: OQ-10 `addendum.md`: cited for state definitions, bounds and import order, but no such file exists; owner, before E02 starts.
- Decision: 2026-12-22 the lost window contract and proof harness (once outside the repository) are replaced by the rebuilt contract and by E02 story 1, which rebuilds the proof.
- Parked: CAP-1, CAP-2, CAP-4 and CAP-9 are built; their remaining work is the six standalone defect stories in `backlog/` and the Messages build, not an epic (PRD, Scope and non-goals).
