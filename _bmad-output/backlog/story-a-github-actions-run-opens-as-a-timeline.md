---
id: 8
type: story
title: "A GitHub Actions run opens as a timeline of its jobs"
okrs: []
invariants: [INV-1, INV-2, INV-7, INV-11, INV-12, INV-14, INV-17, INV-18, INV-21]
context:
  - _bmad-output/planning-artifacts/prds/prd-spyrig-2026-12-14/prd.md
  - AGENTS.md
after: []
refined: false
hitl: false
risk: medium
---

# A GitHub Actions run opens as a timeline of its jobs

## Description

Today `--gh OWNER/REPO` shows one footer line per recent Actions run. With this story a run opens as a process window. Its body is a timeline: one row per job, a bar from the job's start to its end on a shared time axis, and the job's steps under it, kept live while the run goes on (owner).

## Requirements

- **REQ-01 — Open a run:** WHEN the user opens a run listed in the GitHub Actions footer, spyrig shall show that run in a process window.
- **REQ-02 — Jobs in the tree:** WHILE a run's window is open, the process tree shall list the run's jobs as its children.
- **REQ-03 — One row per job:** The run's window shall show one row for each of the run's jobs.
- **REQ-04 — Job bar:** Each job row shall show a bar from the job's start to its end on a time axis shared by the run's jobs.
- **REQ-05 — Running job:** WHILE a job is running, its bar shall reach the current time.
- **REQ-06 — Steps:** The run's window shall list each job's steps under that job's row.
- **REQ-07 — State marks:** Each job row and step line shall show its state with a mark or word as well as its color.
- **REQ-08 — Live:** WHILE a run is in progress, spyrig shall refresh the run's jobs and steps in its open window.
- **REQ-09 — Poll only what is needed:** spyrig shall fetch job details only for runs in progress and for the run whose window is open.
- **REQ-10 — Without --gh:** WHILE `--gh` is not set, spyrig shall make no GitHub request.
- **REQ-11 — gh fails:** IF a request for a run's jobs fails, THEN the run's window shall show why and keep its last jobs.
- **REQ-12 — Narrow screens:** WHERE the screen is narrower than the timeline needs, the run's window shall list jobs and steps without bars.
- **REQ-13 — Read only:** spyrig shall never start, cancel or rerun a run.

## Invariants & Boundaries

- Binding invariants: `INV-1` (observer only), `INV-2` (nothing leaves the machine), `INV-7` (runs from source), `INV-11` (help copies agree), `INV-12` (demo current), `INV-14` (Motion can stop), `INV-17` (proved end to end), `INV-18` (fail first), `INV-21` (color never alone)
- Must not change: the footer's run list and its 60-second refresh; the other process windows and the tree's other rows.

## Verification

| Case / ID | Input / Condition | Expected Observable Output | Check Method |
| --- | --- | --- | --- |
| REQ-01, REQ-02 | A saved `gh run view` response for a run with three jobs | The run opens as a process window; the tree lists its three jobs | Real-terminal test with a stub `gh` |
| REQ-03, REQ-04, REQ-06 | The same response, at 160x45 and 78x24 | One row per job, bars placed by start and end, steps under each job | Rendered-frame test |
| REQ-05, REQ-08 | A response with one job running, then a later one with it finished | The running bar reaches now; the window updates to the finished job | Real-terminal test with a stub `gh` answering in turn |
| REQ-07 | `mono` and `terminal` themes | Each state readable from its mark or word | Rendered-frame test |
| REQ-09, REQ-10 | Finished runs only; then no `--gh` | No job-details request for finished, unopened runs; no request at all without `--gh` | Test counting the stub `gh`'s calls |
| REQ-11 | The stub `gh` fails after one good answer | Window shows the failure and keeps the last jobs | Real-terminal test |
| REQ-12 | 46 columns | Jobs and steps listed without bars | Rendered-frame test |
| REQ-13 | Every key and click on the run's window | The stub `gh` receives only read commands | Test reading the stub `gh`'s call log |

Verify: Run spyrig with `--gh` set to a repository whose Actions run, open a run in progress from the footer, and watch its jobs' bars and steps advance until it finishes.

## References

- prd — _bmad-output/planning-artifacts/prds/prd-spyrig-2026-12-14/prd.md, sections Invariants and Dependencies (GitHub CLI)
- project rules — AGENTS.md, sections Conventions that differ from defaults and Known pitfalls

## Notes

- Open question: How does a run open from the footer: a click on its line, a key, a menu item, or more than one?
- Open question: Does a run's window appear for every run listed, or only once the user opens one?
- Open question: Which runs does the footer offer to open: the six it lists now, or more?
- Assumption: Job and step data come from `gh run view <id> --json jobs` (status, conclusion, start and end times, steps).
- Assumption: Tests use a saved `gh` response through the stub `gh` the real-terminal harness already puts on PATH: Actions are disabled on this repository by enterprise policy.
- Assumption: The timeline respects Motion: a running bar grows with each data refresh, not by animation, so Motion off changes nothing here.
- Note: A new key, setting or flag updates every help copy and the demo scenes in the same change (INV-11, INV-12).
- Dropped: The job graph drawn from the workflow YAML's `needs:` is a later story. It needs a small YAML reader, since the standard library has none and spyrig ships only `rich` (INV-7).
- Dropped: The same timeline for Claude Code Workflow runs is a later story.
- Risk (medium): the story adds network polling behind `--gh`; a wrong build could hit GitHub's API limits or slow the frame. Check beyond the criteria: count the stub `gh`'s calls over ten minutes with one run in progress.
