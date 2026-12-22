---
title: 'About screen: a boot sequence that brings up the spyrig logo'
type: feature
ticket: ''
created: '2026-12-21'
status: built
baseline_revision: 'ecfc3835332163417d5a405fae5844dbcde214f3'
route: full
route_source: auto
risk: low
review: quick
review_source: pinned
lenses_ran: [quick]
review_loop_iteration: 0
context: ['AGENTS.md']
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** spyrig has no about screen: nowhere shows its version, license, repo, what it is built with, or what it is watching. The owner wants one that is "pretty awesome".

**Approach:** A full-screen takeover, like the screensaver: a boot log types itself out line by line with real figures, then the log clears and a big block-letter SPYRIG logo takes the screen, assembles itself and stays alive while the screen is open (a light sweeping through it, a comet lapping the frame), with the tagline, version, license and repo under it. Any key or click returns. Success signal: `A` on the live screen plays the boot and leaves the big logo animating until a key.

## Boundaries & Constraints

**Always:**
- Opened by `A` (new key) and Help > About spyrig…; any key or click closes it and does nothing else (as the screensaver).
- Content: version, tagline, license, author; the repo `github.com/mscottx88/spyrig`; live figures (live sessions, processes, agents, this run's uptime); built with (Python and rich versions, theme, icon set).
- Every figure comes from the dashboard's last refresh and the run, gathered by the dashboard; `motion.py` draws from what it is given and never reads files. The version is read from `.claude-plugin/plugin.json`, outside `motion.py`.
- INV-14: with Motion reduced or off it shows the finished screen at once, still, no tick. With Motion full the logo keeps animating while the screen is open (the owner asked for it, as the screensaver does); closing it stops the tick.
- INV-20: no cell changes more than 3 times a second; no full-screen flash in the slam.
- INV-22: frames stay within the frame budget.
- `mono` and `terminal` themes and the `ascii` icon set: still readable (the logo in ASCII `#` with ascii icons; no effect carried by a gradient alone).
- Every help copy and the demo updated (AGENTS.md).

**Never:** no new dockable dialog window (the desk and OVERLAYS stay as they are); no clickable link machinery; no network; no new setting row.

## I/O & Edge-Case Matrix

| ID | Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----|----------|--------------|---------------------------|----------------|
| A1 | Open, Motion full | `A` on the live screen | boot lines type in, then the big logo assembles, info appears; the logo keeps animating until closed | No error expected |
| A2 | Reduced / off | `A` | the finished screen at once, no tick | No error expected |
| A3 | Close | any key, any click | back where it was, that key does nothing else | No error expected |
| A4 | Small terminal | under 60×20 | no logo; boot log and info only, cut to fit | never raises |
| A5 | No plugin.json | file missing or bad | version shows `?` | caught |
| A6 | Solid themes | mono, terminal, ascii icons | ASCII logo, bold/dim instead of gradient | No error expected |

</frozen-after-approval>

## Code Map

- `scripts/spyrig/motion.py` -- add `Boot` (start time; `lines(w, h, look, info, now, animate)` -> segment rows) and `BootView` renderable beside `Rain`/`RainView` (~1027-1150). Reuse `perimeter`, `cell_at`, `FRAME`/look.chars, `at()`, `hexs`, `mix`, `palette`, `SaverLook` (bg, frame, word styles). Keep under the 1500-line cap.
- `scripts/spyrig/dash_motion.py` -- beside `start_saver`/`saver_view` (~408-428): `open_about()`, `about_info()` (figures dict), `about_view()`; adds "about" to `an.drawn` while it shows with Motion full (the tick runs at the frame rate, capped like the saver's).
- `scripts/spyrig/motion.py` `Animator.__init__` -- `self.about: Boot | None = None`, `self.born` for uptime.
- `scripts/spyrig/dash_frame.py:256` -- render: about takes the screen before the saver check.
- `scripts/spyrig/dash_keys.py:174-178` -- any key closes about (as the saver); `main_key` binds `A` near `Z` (~358).
- `scripts/spyrig/dash_mouse.py:34-38` -- any click closes it.
- `scripts/spyrig/dash_menus.py:144` -- Help menu: `main("&About spyrig…", "A")`.
- `scripts/spyrig/common.py` -- `plugin_version()`: reads `.claude-plugin/plugin.json` relative to this file, `?` on failure, cached.
- Help copies: `scripts/spyrig/helptext.py` HELP General (beside `Z`), `scripts/spyrig/main.py` docstring key list (line ~53), `skills/dashboard/SKILL.md` (a new **About screen** bullet near Screensaver, line ~119), `README.md` keys.
- Demo: `demo/frames.py` (a still/burst of the about screen), `demo/film.py` + `demo/av/script.json` (a beat; ids must match), `scripts/tests/test_demo.py` GAPS if the film doesn't show it.
- Data: `self.live` (live session ids, dash_data.py:139), `self._ns` nodes (`kind`: main/agent/shell/monitor/workflow), `self.theme`, `self.icon_set()`, `sys.version_info`, `importlib.metadata.version("rich")`.

## Tasks & Acceptance

**Execution:**
- [x] `scripts/spyrig/common.py` -- `plugin_version()` -- one place for the version.
- [x] `scripts/spyrig/motion.py` -- `Boot`, `BootView`, logo font (half-block and ASCII), Animator fields -- the drawing.
- [x] `scripts/spyrig/dash_motion.py` -- open/info/view -- the dashboard side.
- [x] `scripts/spyrig/dash_frame.py`, `dash_keys.py`, `dash_mouse.py`, `dash_menus.py` -- wire render, `A`, close, menu.
- [x] help copies (helptext, main docstring, SKILL.md, README) -- AGENTS.md rule.
- [x] `demo/frames.py`, `demo/film.py`, `demo/av/script.json` -- demo rule.
- [x] `scripts/tests/test_about.py` -- the matrix rows, the 3-changes-a-second check over the whole boot, the tick stopping, frame time.

**Acceptance Criteria:**
- WHEN `A` is pressed on the live screen with Motion full, the system shall type the boot lines, then assemble the big logo and show the info, and keep the logo animating until a key or click closes it.
- WHEN Help > About spyrig… is chosen, the system shall do what `A` does.
- WHILE the about screen shows, the system shall show the version from plugin.json, MIT, the repo, live sessions, processes, agents, uptime, Python and rich versions, theme and icons.

## Design Notes

Timeline (Motion full), from opening: each boot line types at ~60 characters a second with `[ .. ]`, flips to `[ ok ]` 0.35 s after its text ends; about 7 lines (~3 s). Then `waking the logo` with a spinner at 0.35 s steps (2 steps). The big logo assembles: its cells arrive as scramble glyphs that resolve column by column over ~1 s; then the info lines type in. From then on, while open: a soft light band drifts across the logo every few seconds (gradient in truecolor; in solid themes the band is the logo's cells drawn bold against dim, moving one column per step so no cell changes over 3 times a second), and a comet laps the frame (as the screensaver's). A frame round the screen in the theme's box, `any key returns` on its bottom edge as the screensaver's label.

Layout, in two acts: first the boot log alone, top-left inside the frame; when it ends the log clears and the big logo takes the screen, centered, with tagline, `v0.2.1 · MIT · Michael Scott`, the repo, and the boot's figures in a compact block under it. With Motion reduced or off: the second act at once. Logo font: big, 6 rows of full and half blocks (`█▀▄`), about 50 columns wide for SPYRIG; under 60 columns or 20 rows it falls back to no logo; ascii icons: the same shapes in `#`.

Boot lines (real figures): `spyrig 0.2.1 starting…`, `python 3.x.y · rich x.y.z`, `theme phosphor · icons emoji`, `sessions: N live`, `watching: P processes · A agents`, `up 1h 12m`, `license MIT`.

## Verification

**Commands:**
- `python3 -m unittest discover -s scripts/tests -p 'test_about.py'` -- expected: OK
- `python3 -m unittest discover -s scripts/tests` (background, PYTHONUSERBASE set) -- expected: OK

**Manual checks:**
- Render frames through the boot at 160×45 in phosphor, mono, terminal (ascii icons) and look at them.
