"""Record the demo film: the real dashboard, live, over the staged world (stage.py), into one asciicast.

    python3 film.py                 (from demo/, after node av/narrate.mjs "$PWD/av": the clips set each scene's length)

Writes film/film.cast (spyrig_record.Recorder, what R and --record write: every frame the dashboard's Screen drew) and
film/film.json (when each scene, key, caption and click happens) for render.mjs and scripts/mix.py. The world keeps
working while the film runs (agents take steps, the gate advances, a command finishes), the data refreshes every
second and every frame is drawn at 30 fps on the world's own clock, so nothing is ever a held still and a slow machine
drops no frame. Nothing of this machine shows.

A highlight reel: most of the major features and screens, not each key in detail.
SCENES: (id, caption, shortest seconds, [(at, action), ...]); `at` is seconds into the scene; an action is a key name, a
tuple ("text", s) typed letter by letter, ("click", handle) on the box of that agent (stage.py's sc.h), ("world", name)
or ("theme-run", n). av/script.json holds the words, by scene id (scripts/tests/test_demo.py checks they match).
"""
from __future__ import annotations

import io, json, random, sys
from pathlib import Path

DEMO = Path(__file__).resolve().parent
sys.path.insert(0, str(DEMO))
import stage
from spyrig import record as spyrig_record
import dashboard as d
from rich.console import Console

W, H, FPS = 160, 45, 30
OUT = DEMO / "film"
MANIFEST = DEMO / "av" / "clips" / "manifest.json"          # av/narrate.mjs: {id: seconds}
TAIL = 1.0                                                   # LEAD (scripts/mix.py) and a breath after the last word
TYPE = 0.17                                                  # between typed letters
LABEL = {"next": "Tab", "prev": "Shift+Tab", "enter": "Enter", "esc": "Esc", "up": "↑", "down": "↓", "left": "←", "right": "→", " ": "Space", "ctrl_left": "Ctrl+←", "ctrl_up": "Ctrl+↑", "f10": "F10"}

SCENES = [
    ("intro", "", 5.0, []),
    ("grid", "Every process in the session, live", 6.0, []),
    ("select", "Pick a box with Tab, the arrows or a click", 4.0, [(1.0, "next"), (1.8, "next"), (3.2, ("click", "e2e")), (4.4, ("click", "redis"))]),
    ("zoom", "Zoom into one process", 13.5, [(0.8, "enter"), (3.0, "up"), (3.4, "up"), (3.8, "up"), (4.2, "up"),
                                             (4.8, ("world", "wide")), (5.0, "end"), (5.4, "next"), (6.0, "u"),
                                             (6.8, "right"), (7.4, "right"), (8.6, "u"), (9.2, "prev"),
                                             (10.0, "enter"), (11.6, "esc"), (12.0, "up"), (12.6, "up")]),
    ("tree", "The process tree", 6.0, [(0.3, "esc"), (1.2, "v"), (3.0, "down"), (3.8, "down"), (4.8, "down")]),
    # a drill-in opens the process beside the tree, in the boxes' place, the next one next to it; the last one closed,
    # the boxes are back
    ("tree-drill", "Processes beside the tree", 12.0, [(2.0, "enter"), (4.4, "esc"), (4.8, "up"), (5.2, "enter"), (7.4, "esc"), (9.4, "esc"), (9.8, "q"), (10.3, "esc"), (10.7, "q")]),
    # the tree is a window: pulled out (W u), minimized alone (W m), back (v) and docked again (W d); then every window
    # cascaded, the docked tree on its own (C), and back (z)
    ("tree-window", "The tree is a window", 13.0, [(2.0, "W"), (2.4, "u"), (2.9, "esc"), (4.4, "W"), (4.8, "m"), (5.2, "esc"),
                                                  (6.2, "v"), (7.2, "W"), (7.6, "d"), (9.4, "C"),
                                                  (11.2, "z"), (11.8, "esc")]),
    ("finish", "A finished run lights up", 5.0, [(0.3, "v"), (1.4, ("world", "gate"))]),
    ("waiting", "What is waiting on you, in every session", 6.0, [(1.6, "w"), (5.2, "esc")]),
    ("sessions", "Sessions, with a live preview", 8.0,
     [(0.8, "s"), (2.6, "down"), (4.4, "down"), (6.2, "up")]),
    ("overview", "Every live session on the machine", 4.5, [(0.0, "esc"), (0.8, "m")]),
    ("history", "The session's history", 5.5, [(0.0, "esc"), (0.8, "H"), (2.0, "down"), (2.4, "down"), (3.4, "enter")]),
    ("search", "Search filters as you type", 8.0,
     [(0.0, "esc"), (1.2, "/"), (1.8, ("text", "redis")), (5.0, "enter"), (6.8, "esc")]),
    ("find", "Every match lights up, letter by letter", 8.5,
     [(0.2, "home"), (0.8, "e"), (2.2, "/"), (2.8, ("text", "limit")), (5.2, "enter"), (6.2, "]"), (7.2, "]")]),
    ("info", "Background tasks, with their output", 6.0, [(0.0, "esc"), (0.3, "esc"), (0.9, "i"), (2.4, "down"), (3.6, "down")]),
    ("settings", "Every setting, previewed as you change it", 8.0,
     [(0.2, "esc"), (0.9, "o"), (1.6, "/"), (2.1, ("text", "style")), (3.6, "enter"), (4.4, "right"), (5.2, "right"),
      (6.2, "down"), (6.8, "right"), (7.6, "right")]),
    ("themes", "Thirteen themes", 12.0, [(0.0, "esc"), (0.2, "esc"), (0.4, "esc"), (1.4, ("theme-run", 13))]),
    # in window mode the arrows move the window a step; z undoes each move as one step
    ("windows", "Every box is a pane; the menus hold every command", 10.5,
     [(0.6, "W"), (1.6, "v"), (3.0, "z"), (3.6, "ctrl_left"), (4.6, "ctrl_up"), (5.4, "right"), (5.8, "right"), (6.2, "down"),
      (7.0, "z"), (7.2, "z"), (7.4, "z"), (7.6, "z"), (7.8, "z"), (8.1, "esc"), (8.6, "f10"), (9.4, "right"), (10.2, "esc")]),
    # Docked at the left (Esc: no offer to fill beside it), saved as "review", W r, then chosen in the list; W z three times: as before the scene
    ("layouts", "Your own layouts, under a name", 11.0,
     [(0.4, "W"), (0.8, "ctrl_left"), (1.2, "esc"), (1.4, "esc"), (1.8, "L"), (2.4, "s"), (2.8, ("text", "review")), (4.2, "enter"), (4.8, "esc"),
      (5.4, "W"), (5.8, "r"), (6.2, "esc"), (7.0, "L"), (7.6, "down"), (8.2, "enter"),
      (9.8, "W"), (10.0, "z"), (10.2, "z"), (10.4, "z"), (10.7, "esc")]),
    # Vim's keys chosen (the row under Default), help with them, then Default again
    ("keysets", "Your keys: Default, Vim or Arrows", 9.0,
     [(0.4, "K"), (1.6, "down"), (2.6, "enter"), (4.2, "?"), (5.4, "esc"), (6.2, "K"), (7.0, "up"), (7.8, "enter")]),
    # (Messages: rise, the default): W w closes the box with the keys, z takes it back
    ("messages", "What a key did rises and fades", 5.0, [(0.8, "W"), (1.6, "w"), (3.2, "z"), (4.0, "esc")]),
    ("help", "Help, on any screen", 4.5, [(0.6, "?"), (2.0, "next"), (3.0, "next")]),
    ("record", "Record the screen", 6.0, [(0.0, "esc"), (1.2, "R"), (4.6, "R")]),
    ("saver", "The screensaver", 7.0, [(0.8, "Z")]),
    ("about", "About spyrig", 8.0, [(0.2, "esc"), (0.8, "A")]),
    ("outro", "", 7.0, []),
]
SAVER_FROM = "saver"                                         # from here on: the solo world (nothing is running)


def lengths() -> dict[str, float]:
    return json.loads(MANIFEST.read_text()) if MANIFEST.exists() else {}


def seconds(scene: tuple, clips: dict[str, float]) -> float:
    sid, _cap, least, acts = scene
    last = max([at + (len(a[1]) * TYPE if isinstance(a, tuple) and a[0] == "text" else 0) for at, a in acts], default=0)
    return round(max(least, last + 1.0, clips.get(sid, 0) + TAIL), 2)


def expand(acts: list) -> list[tuple[float, object, str]]:
    """(at, what, keycap label) with typed text and theme runs spread out."""
    out = []
    for at, a in acts:
        if isinstance(a, tuple) and a[0] == "text":
            out += [(at + k * TYPE, d.Typed(c), a[1][:k + 1]) for k, c in enumerate(a[1])]
        elif isinstance(a, tuple) and a[0] == "theme-run":
            out += [(at + k * 0.7, "t", "t") for k in range(a[1])]
        elif isinstance(a, tuple):
            out.append((at, a, ""))
        else:
            out.append((at, a, LABEL.get(a, a)))
    return out


class Work:
    """The world at work: running agents take a step every second or so, the gate's tests come in, monitors report."""

    def __init__(self, sc):
        self.sc, self.rnd, self.h = sc, random.Random(7), sc.h
        self.agents = [(self.h[n], stage.SWARM_AGENTS[k]) for k, n in ((0, "limiter"), (1, "review"), (2, "e2e"), (3, "redis"))]
        for a, _ in self.agents:
            a.step_grow = 120                                # the film adds steps, not a full context
        self.next, self.gate_at, self.event_at = [0.4 * k for k in range(len(self.agents))], 0.5, 6.0
        self.gate_done = False

    def tick(self, t: float) -> None:
        for k, (a, spec) in enumerate(self.agents):
            if t >= self.next[k]:
                _d, _m, _p, edits, reads, bashes, replies, *_ = spec
                stage._swarm_do(a, self.h["main"].cwd, stage._swarm_steps(self.rnd, 1, edits, reads, bashes, replies)[0])
                self.next[k] = t + self.rnd.uniform(1.2, 3.4)
        g = self.h["gate"]
        if not self.gate_done and t >= self.gate_at and g.done < 112:
            g.tests(1, start=g.done, spec="checkout.spec.ts")
            self.gate_at = t + 0.9
        if t >= self.event_at:
            self.h["redis-log"].event(self.rnd.choice(("pool 8/8 · 0 errors", "failover drill · reconnected", "latency p99 1.1ms")))
            self.event_at = t + 9.0

    def do(self, name: str) -> None:
        if name == "wide":   # a command too wide for the details, for u and → (the agent's next step waits)
            a = self.h["redis"]
            a.tool("Bash", "PASS test/redis/store.test.ts (14 tests) · take() under contention: 8 clients × 500 takes, 0 over the limit, "
                           "p99 1.2 ms · retryAfter rounds up to the next refill · TTL set on first take, refreshed on refill",
                   command="npx vitest run test/redis --reporter=verbose --pool=forks --poolOptions.forks.singleFork=true "
                           "--testTimeout=20000 --coverage.enabled --coverage.include=src/middleware/redis-store.ts",
                   description="Run the Redis store tests with coverage")
            k = [a for a, _ in self.agents].index(a)
            self.next[k] += 6.0
        if name == "gate" and not self.gate_done:            # the last tests come in and the gate ends
            g = self.h["gate"]
            g.tests(120 - g.done, start=g.done, spec="checkout.spec.ts")
            g.finish(1)                                      # test 31 failed long ago
            self.gate_done = True


class Film:
    def __init__(self, rec_path: Path):
        self.t, self.rec, self.screen = 0.0, None, None
        self.rec_path = rec_path
        self.scenes, self.keys, self.clicks = [], [], []
        self.drawn: list[tuple[str, str]] = []               # (scene id, screen name), for the tests

    def open(self, sc, clock0: float) -> None:
        self.sc, self.clock0 = sc, clock0
        con = Console(file=io.StringIO(), width=W, height=H, force_terminal=True, color_system="truecolor", legacy_windows=False)
        self.screen = d.Screen(con)
        if self.rec is None:
            self.rec = spyrig_record.Recorder(self.rec_path, W, H, clock=lambda: self.t)
        self.screen.set_recorder(self.rec)
        self.fresh_at = self.t

    def frame(self, work: Work | None) -> None:
        self.sc.clock.t = self.clock0 + self.t
        fresh = not self.sc.dash.paused and self.t >= self.fresh_at
        if fresh:
            if work:
                work.tick(self.t)
            self.fresh_at = self.t + self.sc.dash.interval
            self.screen.invalidate()
        self.screen.update(self.sc.dash.render(W, H, fresh=fresh), W, H)
        self.t = round(self.t + 1 / FPS, 6)

    def act(self, what, label: str, work: Work | None) -> None:
        if isinstance(what, tuple) and what[0] == "world":
            if work:
                work.do(what[1])
            return
        if isinstance(what, tuple):
            want = ("node", self.sc.h[what[1]].agent_id)
            at = stage.find(self.screen.lines, lambda m: m.get("hit") == want)
            if at is None:
                raise LookupError(f"no box to click for {what[1]}")
            at = (at[0] + 8, at[1])                          # on its title
            self.sc.click(self.screen.lines, *at)
            self.clicks.append([round(self.t, 3), *at])
            return
        self.rec.key(what)
        self.keys.append([round(self.t, 3), label, "t" if what == "t" and not isinstance(what, d.Typed) else "key"])
        self.sc.key(what)

    def play(self, scenes: list, clips: dict, work: Work | None) -> None:
        for scene in scenes:
            sid, caption, _least, acts = scene
            start, todo = self.t, expand(acts)
            self.scenes.append({"id": sid, "at": round(start, 3), "secs": seconds(scene, clips), "caption": caption})
            while self.t - start < self.scenes[-1]["secs"]:
                while todo and self.t - start >= todo[0][0]:
                    _, what, label = todo.pop(0)
                    self.act(what, label, work)
                    self.drawn.append((sid, self.sc.dash.screen_name()))
                self.frame(work)
            self.drawn.append((sid, self.sc.dash.screen_name()))


OPTS = dict(theme=d.PREF_DEFAULTS["theme"], icons="emoji", interval=1.0, fps=FPS)


def shoot(path: Path, clips: dict) -> Film:
    film, cut = Film(path), [s[0] for s in SCENES].index(SAVER_FROM)
    with stage.open_scenario("swarm", **OPTS) as sc:
        sc.draw(width=W, height=H, fresh=True)               # the first look: what was there before the film
        film.open(sc, stage.T0 + 1)
        title = sc.dash.animator().title                     # the spyrig name enters along the title bar in the grid
        title.rng.seed(7)                                    # scene, and comes and goes the same way in every take
        title.appear_at(stage.T0 + 1 + seconds(SCENES[0], clips) + 1.0, sc.clock.t)
        film.play(SCENES[:cut], clips, Work(sc))
    with stage.open_scenario("solo", **OPTS) as sc:
        sc.draw(width=W, height=H, fresh=True)
        film.open(sc, stage.T0 + 1 - film.t)                 # the solo world's clock starts at its own T0
        sc.dash.animator().title.rng.seed(7)
        film.play(SCENES[cut:], clips, None)
    film.rec.close()
    return film


def main() -> int:
    clips = lengths()
    OUT.mkdir(exist_ok=True)
    cast = OUT / "film.cast"
    cast.unlink(missing_ok=True)                             # Recorder never overwrites; this one is ours, generated
    film = shoot(cast, clips)
    (OUT / "film.json").write_text(json.dumps({"width": W, "height": H, "fps": FPS, "secs": round(film.t, 3),
                                               "scenes": film.scenes, "keys": film.keys, "clicks": film.clicks}, indent=1))
    print(f"film.cast {cast.stat().st_size / 1e6:.1f} MB, {film.t:.1f} s, {len(film.scenes)} scenes, {len(film.keys)} keys, "
          f"narrated {sum(s['id'] in clips for s in film.scenes)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
