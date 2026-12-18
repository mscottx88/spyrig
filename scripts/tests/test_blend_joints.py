"""Joints blend (with a screenshot of dracula's ┴ under the tree and the listing; "make the blend work +/2 spaces from
the arbitrary joint"; "the blend should work for the comet too"): each joint takes the even mix of the colors of the
line cells next to it as drawn, and along each of those lines the cell 1 away goes 2/3 of the way to it, the cell 2
away 1/3. Only line cells change; mono and terminal (the terminal's palette) do not."""
import sys, time, unittest
from unittest import mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dashboard as d
from spyrig import motion as motion_fx
from test_frame import LOOKS, dash_in, side_dash
from test_motion import busy_dash
from test_mouse import draw
from test_shared_borders import cells, styles

DIRS = ((1, 0), (-1, 0), (0, 1), (0, -1))


def both(dash, W=160, H=45):
    """The frame drawn without the blend, then with it (the same moment: no refresh between, and the clock held, so a
    second ticking between the two draws cannot change the time on the status line)."""
    from test_frame_cache import FrozenDT
    now = FrozenDT.clock[0] = d.time.time()   # (the test's clock when it has one: the comet's)
    keep = d.blend_joints
    with mock.patch.object(d.time, "time", lambda: now), mock.patch.object(d, "datetime", FrozenDT):
        try:
            d.blend_joints = lambda *a, **k: None
            plain = draw(dash, W, H)
        finally:
            d.blend_joints = keep
        return plain, draw(dash, W, H)


def rgb(lines, x, y):
    st = styles(lines, y).get(x)
    return tuple(st.color.triplet) if st is not None and st.color is not None and st.color.triplet is not None else None


def mixes(dash, lines, x, y) -> bool:
    """A cell the blend reads and changes: no reverse video, the frame's own background (a highlighted box's border on
    a background of its own keeps it, and is no arm)."""
    st = styles(lines, y).get(x)
    bg = d.Console().get_style(dash.base).bgcolor if isinstance(dash.base, str) else dash.base.bgcolor
    return st is not None and not st.reverse and st.bgcolor == bg and rgb(lines, x, y) is not None


class Blend(unittest.TestCase):

    def check(self, dash, W=160, H=45, want_some=True):
        plain, lines = both(dash, W, H)
        lc = d.line_chars(dash.th["box"], dash.icon_set() == "ascii") | d.HEAVY_LINES
        changed = {(x, y) for y in range(H) for x in range(W) if styles(plain, y).get(x) != styles(lines, y).get(x)}
        for x, y in changed:                                       # only line cells change, never their glyphs
            self.assertIn(cells(lines, y)[x], lc, f"{(x, y)} {cells(lines, y)[max(0, x - 5):x + 5]!r}")
            self.assertEqual(cells(lines, y)[x], cells(plain, y)[x])
        is_joint = lambda x, y: (cells(lines, y)[x] in "├┤┬┴┼┣┫┳┻╋╠╣╦╩╬+"
                                 and sum(mixes(dash, plain, x + dx, y + dy) and cells(plain, y + dy)[x + dx] in lc
                                         for dx, dy in DIRS if 0 <= x + dx < W and 0 <= y + dy < H) >= 2)
        joints = [(x, y) for x, y in changed if is_joint(x, y)]
        # (a joint on the focused border keeps its color, so it is no change; its arms still blend toward it)
        every = [(x, y) for y in range(H) for x in range(W) if is_joint(x, y)]
        if want_some:
            self.assertTrue(joints, "nothing blended")
        for x, y in joints:
            arms = [(dx, dy, rgb(plain, x + dx, y + dy)) for dx, dy in DIRS
                    if 0 <= x + dx < W and 0 <= y + dy < H and cells(plain, y + dy)[x + dx] in lc
                    and mixes(dash, plain, x + dx, y + dy)]
            mid = tuple(round(sum(c[i] for *_r, c in arms) / len(arms)) for i in range(3))
            self.assertEqual(rgb(lines, x, y), mid, f"joint {(x, y)}")
            for dx, dy, _c in arms:                                # each arm steps toward it: 2/3, then 1/3
                for k, w in ((1, 2 / 3), (2, 1 / 3)):
                    ax, ay = x + dx * k, y + dy * k
                    if not (0 <= ax < W and 0 <= ay < H) or cells(plain, ay)[ax] not in lc or (ax, ay) in joints:
                        break
                    own = rgb(plain, ax, ay)
                    if not mixes(dash, plain, ax, ay):
                        break
                    got = rgb(lines, ax, ay)
                    want = motion_fx.mix(own, mid, w)
                    if got != want:                                 # (a cell near two joints: the stronger pull wins)
                        self.assertIn((ax, ay), {(a + ex * j, b + ey * j) for a, b in every for ex, ey in DIRS
                                                 for j in (1, 2) if (a, b) != (x, y)}, f"arm {(ax, ay)} of {(x, y)}")
        return changed

    def test_the_sidebars_seam_joint_blends_in_dracula_and_phosphor(self):
        for theme in ("dracula", "phosphor"):
            with self.subTest(theme=theme):
                dash = side_dash(theme=theme)
                self.check(dash)

    def test_a_joint_and_its_arms_step_between_the_lines_colors(self):
        """The screenshot's ┴ (then under the tree and the listing; now under the sidebar's seam): the sidebar's and the
        boxes' lines meet, purple and yellow in dracula."""
        dash = side_dash(theme="dracula")
        plain, lines = both(dash)
        x = dash._rects["main"][0]
        y = dash._ws[0] + dash._rects["tree"][1] + dash._rects["tree"][3] - 1
        self.assertEqual(cells(lines, y)[x], "┴")
        left, right, up = rgb(plain, x - 1, y), rgb(plain, x + 1, y), rgb(plain, x, y - 1)
        self.assertNotEqual(left, right)                            # the step there was
        got = [rgb(lines, k, y) for k in range(x - 3, x + 4)]
        for c in range(3):                                          # now each channel runs one way across it
            run = [g[c] for g in got]
            self.assertTrue(run == sorted(run) or run == sorted(run, reverse=True), (c, got))

    def test_grid_and_docked_windows_blend_too(self):
        dash = dash_in(theme="dracula")
        self.check(dash)
        dash = side_dash(theme="dracula")
        draw(dash)
        dash.key("?")
        draw(dash)
        self.assertTrue(dash.desk().dock("help", dash.DOC, None, "right"))
        self.check(dash)

    def test_the_focused_parts_border_keeps_its_light(self):
        """The border of the part with the keys is its focus mark, lit whole (test_shared_borders Focus): the blend
        changes none of its cells; the lines meeting it blend toward its color."""
        for make, focus in ((lambda: side_dash(theme="dracula"), "tree"), (lambda: side_dash(theme="dracula"), "b2"),
                            (lambda: dash_in(theme="dracula"), None)):
            dash = make()
            if focus:
                dash.focus_pane(focus)
            plain, lines = both(dash)
            p = dash.active_pane()
            x, y, w, h = dash._rects[p]
            y += dash._ws[0]
            border = [(c, y) for c in range(x, x + w)] + [(c, y + h - 1) for c in range(x, x + w)] + \
                     [(x, r) for r in range(y, y + h)] + [(x + w - 1, r) for r in range(y, y + h)]
            for c, r in border:
                with self.subTest(part=p, cell=(c, r)):
                    self.assertEqual(styles(lines, r).get(c), styles(plain, r).get(c))

    def test_mono_and_terminal_are_unchanged(self):
        for theme, icons in LOOKS:
            if theme not in ("mono", "terminal"):
                continue
            with self.subTest(theme=theme, icons=icons):
                plain, lines = both(side_dash(theme=theme, icons=icons))
                self.assertEqual([[(s.text, s.style) for s in r] for r in plain], [[(s.text, s.style) for s in r] for r in lines])

    def test_no_color_is_unchanged(self):
        dash = side_dash(theme="dracula")
        dash.a.no_color = True
        plain, lines = both(dash)
        self.assertEqual([[(s.text, s.style) for s in r] for r in plain], [[(s.text, s.style) for s in r] for r in lines])

    def test_the_comet_is_blended_as_it_passes(self):
        """The comet's light is part of the colors a joint mixes: frame after frame, the comet moving round the
        selected box, every joint is the mix of its arms as drawn (the check), and what the joints take changes with
        it."""
        dash = busy_dash(theme="dracula", comet_on="focus")
        t0, seen = time.time(), set()
        for i in range(16):
            with mock.patch.object(d.time, "time", return_value=t0 + i * 0.2):
                changed = self.check(dash, want_some=False)
                _plain, lines = both(dash)
            seen.add(tuple((p, rgb(lines, *p)) for p in sorted(changed)))
        self.assertGreater(len(seen), 1, "the joints never changed as the comet went round")


if __name__ == "__main__":
    unittest.main()
