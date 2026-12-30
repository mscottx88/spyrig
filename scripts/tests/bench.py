"""spyrig's speed yardstick: the median cost of an animation frame, a data refresh and a cold start, on fixtures that
never change, so a before/after comparison means something. Not a test (nothing asserts); run from the repo root:

    python3 scripts/tests/bench.py              # every case
    python3 scripts/tests/bench.py frame        # cases whose name contains "frame"
    python3 scripts/tests/bench.py --session <id-prefix>   # also this machine's real session (refresh, cold start)

Cases:
- frame.busy.WxH: an animation frame (render(fresh=False)) of the busy fixture (test_motion.busy_dash: 8 boxes, two
  progress bars, a question, Motion full) at two sizes; rendered to segments as Screen.update does.
- frame.tree.160x45: the same fixture's animation frame with the sidebar (the tree, until redesign phase 3 its own view).
- frame.docked.160x45: the grid frame with help open (floating until dialogs dock, then docked).
- frame.cascadeN.160x45: the grid frame with N windows in one cascade (Cascade all), with p99 over at least 200 runs
  beside the median: 5 (the session window, the process tree, a process window, help and settings) and 7 (history and
  info with its details too).
- refresh.stage.WxH: a data refresh (render(fresh=True): files read, nodes built, motion observed) of the staged
  busy-deep world (demo/stage.py), the clock moving one second each time; grid and tree (the sidebar on).
- cold.transcript.NMB: parse a synthetic transcript of about N MB from scratch (Transcript + Usage), as a first draw
  of a big session does; and the Dashboard's first fresh draw on it.
- keys.*: a key turned into its command (keyset.command, the limit is 10 µs) with each built-in keyset; and the whole
  step of a press, which first finds the screen with the keys (keys.press.*: the grid, and the tree, the slowest).
- real.*: with --session, a fresh refresh and a cold --once draw of that session.
Prints one line per case: name, median ms, min ms, runs (and peak RSS for cold cases).
"""
import argparse, io, json, os, resource, statistics, subprocess, sys, tempfile, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "scripts"), str(ROOT / "demo")]

import dashboard as d                       # noqa: E402
from rich.console import Console            # noqa: E402


def segments(dash, w, h, fresh):
    con = Console(file=io.StringIO(), width=w, height=h, force_terminal=True, color_system="truecolor",
                  legacy_windows=False)
    return con.render_lines(dash.render(w, h, fresh=fresh), con.options.update(width=w, height=h), pad=True)


def timed(fn, runs: int, warm: int = 3) -> tuple[float, float]:
    for _ in range(warm):
        fn()
    out = []
    for _ in range(runs):
        t = time.perf_counter()
        fn()
        out.append((time.perf_counter() - t) * 1000)
    return statistics.median(out), min(out)


def spread(fn, runs: int, warm: int = 3) -> tuple[float, float, float]:
    """Median, least and p99 ms of `fn` (the slowest 1 in 100 at most above it)."""
    for _ in range(warm):
        fn()
    out = []
    for _ in range(runs):
        t = time.perf_counter()
        fn()
        out.append((time.perf_counter() - t) * 1000)
    out.sort()
    return statistics.median(out), out[0], out[max(0, -(-99 * len(out) // 100) - 1)]


def report(name: str, med: float, low: float, runs: int, extra: str = "") -> None:
    print(f"{name:<34} {med:8.1f} ms median {low:8.1f} ms min  ({runs} runs){extra}", flush=True)


def case_frames(runs: int) -> None:
    from test_motion import busy_dash
    for w, h in ((160, 45), (220, 55)):
        dash = busy_dash()
        report(f"frame.busy.{w}x{h}", *timed(lambda: segments(dash, w, h, False), runs), runs)
    # The two frames the window work (shared borders, docked dialogs) changes most: the sidebar's parts, and the
    # grid with help open (floating today; docked once dialogs dock). Kept fixed so a later run compares with this one.
    dash = busy_dash()
    dash.sidebar = True   # (named "tree" since the baseline runs: the tree view, then the sidebar)
    report("frame.tree.160x45", *timed(lambda: segments(dash, 160, 45, False), runs), runs)
    dash = busy_dash()
    dash.key("?")
    report("frame.docked.160x45", *timed(lambda: segments(dash, 160, 45, False), runs), runs)
    for keys in ("?o", "?oHi"):         # (each opened from the session window)
        dash = busy_dash()
        draw = lambda: segments(dash, 160, 45, False)
        draw()
        dash.key("v"); draw()
        dash.open_proc(dash.order[0]); draw()
        for k in keys:
            dash.front("")
            dash.key(k); draw()
        for k in ("W", "C", "esc"):     # (window mode, Cascade all)
            dash.key(k); draw()
        med, low, p99 = spread(draw, max(200, runs))
        report(f"frame.cascade{len(dash.desk().view)}.160x45", med, low, max(200, runs), f"{p99:8.1f} ms p99")


def case_refresh(runs: int) -> None:
    import stage
    for view in ("grid", "tree"):
        for w, h in ((160, 45), (220, 55)):
            with stage.open_scenario("busy-deep", view=view) as sc:
                def one():
                    sc.clock.advance(1.0)
                    segments(sc.dash, w, h, True)
                report(f"refresh.stage.{view}.{w}x{h}", *timed(one, runs), runs)


def synthetic_transcript(path: Path, mb: float) -> None:
    """A main-session transcript of about `mb` MB: user prompts, assistant replies with markdown, tool calls with
    results, usage rows; deterministic."""
    t0 = 1796135400.0
    rows, n, size = [], 0, 0
    with path.open("w") as f:
        while size < mb * 1e6:
            ts = time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(t0 + n))
            tid = f"toolu_{n:08d}"
            entries = [
                {"type": "user", "timestamp": ts, "message": {"role": "user", "content": f"Step {n}: tighten the **rate limiter** for `/orders/{n}`"}},
                {"type": "assistant", "timestamp": ts, "message": {"role": "assistant", "model": "claude-opus-5-5",
                 "usage": {"input_tokens": 1200, "cache_read_input_tokens": 90000 + n, "cache_creation_input_tokens": 300, "output_tokens": 400},
                 "content": [{"type": "text", "text": f"I'll update `limiter.ts` and run **unit tests**; see [docs](https://x/{n}).\n- one\n- two"},
                             {"type": "tool_use", "id": tid, "name": "Bash", "input": {"command": f"npm test -- limiter {n}", "description": f"Run limiter tests {n}"}}]}},
                {"type": "user", "timestamp": ts, "message": {"role": "user", "content": [
                    {"type": "tool_result", "tool_use_id": tid, "content": "✓ limiter allows burst\n" * 20}]}},
            ]
            for e in entries:
                line = json.dumps(e) + "\n"
                f.write(line)
                size += len(line)
            n += 1


def case_cold(runs: int) -> None:
    for mb in (5, 25):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "s.jsonl"
            synthetic_transcript(p, mb)
            def parse():
                tr = d.Transcript(p); tr.poll()
                u = d.Usage(p)
                u.poll()                     # caught_up is True before the first poll: poll once, then catch up
                while not u.caught_up:
                    u.poll()
            report(f"cold.transcript.{mb}MB", *timed(parse, max(3, runs // 10), warm=1), max(3, runs // 10))


def case_keys(runs: int) -> None:
    from spyrig import keyset
    import render_check as rc
    each = 2000
    def line(name, fn):
        med, low = timed(lambda: [fn() for _ in range(each)], runs)
        print(f"{name:<34} {med * 1000 / each:8.2f} µs median {low * 1000 / each:8.2f} µs min  ({runs} runs of {each})", flush=True)
    for name in keyset.BUILT_IN:
        keyset.use(keyset.BUILT[name])
        line(f"keys.{name}", lambda: keyset.command("g", "grid"))
        line(f"keys.{name}.window_mode", lambda: keyset.command("H", keyset.WINDOWS))
    keyset.use(keyset.BUILT["Vim"])
    with rc.frozen():
        for at in ("grid", "tree"):
            dash = rc.build(at)
            rc.draw(dash, 160, 45)
            line(f"keys.press.{at}", lambda: dash.command_of("g"))
    keyset.use(keyset.BUILT[keyset.PLAIN])


def case_real(session: str, runs: int) -> None:
    a = argparse.Namespace(session=session, gh=[], stale=20, theme="phosphor", view="grid", once=False, interval=1, log=[])
    dash = d.Dashboard(a)
    d.resolve_prefs(dash.a, {})
    dash.a.animate = True
    report("real.refresh.160x45", *timed(lambda: segments(dash, 160, 45, True), runs), runs)
    report("real.frame.160x45", *timed(lambda: segments(dash, 160, 45, False), runs), runs)
    out = []
    for _ in range(3):
        t = time.perf_counter()
        r = subprocess.run([sys.executable, str(ROOT / "scripts" / "dashboard.py"), "--once", "--session", session,
                            "--width", "160", "--height", "45"], capture_output=True)
        out.append((time.perf_counter() - t) * 1000)
    report("real.cold.once", statistics.median(out), min(out), 3)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("only", nargs="?", default="", help="run the cases whose name contains this")
    ap.add_argument("--runs", type=int, default=30)
    ap.add_argument("--session", help="also time this machine's session (an id prefix)")
    o = ap.parse_args()
    cases = [("frame", case_frames), ("refresh", case_refresh), ("cold", case_cold), ("keys", case_keys)]
    for name, fn in cases:
        if o.only in name or name.startswith(o.only):
            fn(o.runs)
    if o.session and (not o.only or "real" in o.only):
        case_real(o.session, o.runs)
    print(f"peak RSS {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024:.0f} MB", flush=True)


if __name__ == "__main__":
    main()
