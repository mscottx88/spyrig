"""A contact sheet of the dashboard's screens: every catalog frame (render_check.py) as an inline SVG on one HTML page,
grouped by screen and labeled by theme, icon set and size, for looking around without a live session.

    python3 scripts/tests/render_catalog.py OUTDIR [--screens grid,tree] [--themes nord,mono] [--icons emoji]
                                                   [--sizes 160x45,80x24]

Writes OUTDIR/index.html (nothing in the repo unless OUTDIR is there). Without filters: the sampled matrix the
invariant tests check (every screen in every theme at 160x45, and every size and icon set in phosphor and mono).
Each frame also gets its rule failures listed under it (the invariants in test_render_invariants.py).
"""
from __future__ import annotations

import argparse, html, sys, time, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import render_check as rc                 # noqa: E402
import test_render_invariants as inv      # noqa: E402


def failures(fr) -> list[str]:
    """Which per-frame rules this frame breaks (KNOWN bugs say so)."""
    out = []
    checks = [("geometry", inv.Geometry, "assert_geometry", None),
              ("selection", inv.Selection, "assert_selection", rc.LIST_SCREENS),
              ("overlay", inv.Overlays, "assert_overlay", rc.OVERLAY_SCREENS)]
    for rule, cls, meth, only in checks:
        if only is not None and fr.screen not in only:
            continue
        try:
            getattr(cls(), meth)(fr)
        except unittest.SkipTest:
            pass
        except AssertionError as e:
            bug = inv.known(rule, fr)
            out.append(f"{rule}: {str(e).splitlines()[0][:300]}" + (f" [known: {bug[:120]}…]" if bug else ""))
    return out


def page(frames) -> str:
    groups: dict[str, list] = {}
    for fr in frames:
        groups.setdefault(fr.screen, []).append(fr)
    css = """
    :root { --bg: #f6f6f4; --fg: #1d1d1f; --dim: #6b6b70; --bad: #b3261e; --card: #ffffff; --line: #ddd; }
    @media (prefers-color-scheme: dark) { :root { --bg: #141416; --fg: #ececf0; --dim: #9a9aa2; --bad: #ff8a80;
      --card: #1e1e22; --line: #333; } }
    body { background: var(--bg); color: var(--fg); font: 14px/1.4 system-ui, sans-serif; margin: 0 16px 48px; }
    h1 { font-size: 20px; margin: 20px 0 4px; } h2 { font-size: 16px; margin: 28px 0 8px; position: sticky; top: 0;
      background: var(--bg); padding: 6px 0; border-bottom: 1px solid var(--line); z-index: 1; }
    nav a { margin-right: 10px; color: var(--fg); } .meta { color: var(--dim); }
    .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(560px, 1fr)); gap: 16px; }
    figure { margin: 0; background: var(--card); border: 1px solid var(--line); border-radius: 8px; padding: 8px; }
    figure.bad { border-color: var(--bad); } figcaption { font-size: 13px; margin-bottom: 6px; }
    figure svg { width: 100%; height: auto; display: block; }
    ul.fail { color: var(--bad); margin: 6px 0 0; padding-left: 18px; font-size: 12px; word-break: break-word; }
    """
    parts = [f"<!doctype html><html><head><meta charset='utf-8'><meta name='viewport' content='width=device-width, "
             f"initial-scale=1'><title>spyrig render catalog</title><style>{css}</style></head><body>",
             "<h1>spyrig render catalog</h1>",
             f"<p class='meta'>{sum(map(len, groups.values()))} frames, drawn {time.strftime('%Y-%m-%d %H:%M')} on a "
             f"frozen clock. Red frames break a rule in test_render_invariants.py.</p>",
             "<nav>" + "".join(f"<a href='#{s}'>{s} ({len(v)})</a>" for s, v in groups.items()) + "</nav>"]
    for screen, frs in groups.items():
        parts.append(f"<h2 id='{screen}'>{screen}</h2><div class='grid'>")
        for fr in frs:
            bad = failures(fr)
            label = html.escape(f"{fr.theme} · {fr.icons} · {fr.w}×{fr.h}")
            parts.append(f"<figure class='{'bad' if bad else ''}'><figcaption>{label}</figcaption>{fr.svg(fr.where)}")
            if bad:
                parts.append("<ul class='fail'>" + "".join(f"<li>{html.escape(b)}</li>" for b in bad) + "</ul>")
            parts.append("</figure>")
        parts.append("</div>")
    parts.append("</body></html>")
    return "".join(parts)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("outdir", type=Path)
    ap.add_argument("--screens", help=f"comma list of {', '.join(rc.SCREENS)}")
    ap.add_argument("--themes", help=f"comma list of {', '.join(rc.THEMES)}")
    ap.add_argument("--icons", help=f"comma list of {', '.join(rc.ICON_SETS)}")
    ap.add_argument("--sizes", help="comma list of WxH, e.g. 160x45,80x24")
    a = ap.parse_args(argv)
    split = lambda v: tuple(x for x in v.split(",") if x) if v else None
    sizes = tuple(tuple(int(n) for n in s.split("x")) for s in split(a.sizes)) if a.sizes else None
    screens, themes, icons = split(a.screens), split(a.themes), split(a.icons)
    if themes or icons or sizes:   # an explicit selection: every combination of it
        frames = [rc.frame(s, t, i, z) for s in screens or rc.SCREENS for t in themes or ("phosphor",)
                  for i in icons or ("emoji",) for z in sizes or ((160, 45),)]
    else:
        frames = list(rc.matrix(screens=screens))
    a.outdir.mkdir(parents=True, exist_ok=True)
    out = a.outdir / "index.html"
    out.write_text(page(frames), encoding="utf-8")
    print(f"{len(frames)} frames -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
