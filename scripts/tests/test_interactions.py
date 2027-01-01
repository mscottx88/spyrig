"""Every interaction, driven in a real pseudo-terminal on the real app (pty_app), the screen asserted: the menu bar, the
grid, the tree, zoom and their panes, and the dialogs, with the mouse (press, drag, release, double-click, wheel) and the keys. Each check runs on its own
fresh app, in a dark theme and in mono with the ascii icons, at 120x40 and 80x24 (SPYRIG_INTERACTIONS=all; the suite
runs one of each)."""
import json, os, re, sys, time, traceback, unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import dashboard as d
from pty_app import AGENTS, ARMS, BUTTONS, TOP_LEFT, App, Disk

A1, A2, A3 = AGENTS
MAIN = "main session"
LOOKS = ((120, 40, "phosphor", "symbols"), (80, 24, "mono", "ascii"), (80, 24, "phosphor", "symbols"), (120, 40, "mono", "ascii"))
CHECKS = []   # (name, what makes the app, the check)


def check(view="grid", keys=(), **prefs):
    def add(f):
        CHECKS.append((f.__name__, dict(view=view, **prefs), keys, f))
        return f
    return add


def same(got, want, what=""):
    if got != want:
        raise AssertionError(f"{what}: {got!r}, not {want!r}")


def yes(got, what):
    if not got:
        raise AssertionError(what)


# ---------- reading the screen ----------
def mark(a):
    return d.icon("selected", a.icons)


def title(a, name, y0=2):
    """A cell on a window's title or a pane's name (its label, on the line it shares)."""
    f = a.frame(name, y0)
    yes(f, f"no window {name}")
    at = a.find(name, f[1], f[1] + 1)
    return (at[0] + 1, f[1]) if at and f[0] <= at[0] < f[0] + f[2] else (f[0] + 5, f[1])


def selected(a, name):
    """The selected box: its name follows the selection mark (and its state mark) on its label."""
    sel = re.escape(mark(a)) + r" (\S )?" + re.escape(name)
    return any(re.search(sel, a.line(y)) for y in range(a.h - 3))


def boxes(a):
    """Every pane's and window's box on the screen (App.box from each cell that can start one)."""
    return [b for y in range(2, a.h - 3) for x in range(a.w) if set("ES") <= set(a.arms(x, y)) and (b := a.box(x, y))]


def first_row(a, b):
    x, y, w, _h = b
    return "".join(a.cell(k, y + 1) for k in range(x + 1, x + w - 1)).strip()


def pane(a, name):
    """A pane's rect by its name. A labeled pane by its label (App.part). The tree (the sidebar) sits on the session
    window's title line, which carries the session's title and no label of its own, so it
    is told by what it shows: its first row is main's fold mark (a collapsed sidebar, a strip with its name down it)."""
    f = a.part(name)
    if f or name != "process tree":
        return f
    for b in boxes(a):
        x, y, w, h = b
        down = "".join(a.cell(x + 1, r) for r in range(y + 1, y + h - 1))
        if first_row(a, b).startswith(FOLDS(a)) and MAIN[:2] in first_row(a, b)[:14] or w == 3 and "process" in down:   # (a narrow sidebar cuts a folded name short)
            return b
    strip = "+" if a.icons == "ascii" else "▸"     # collapsed to a strip at the window's left: the title covers its corner
    return beside(a, re.escape(f"│{strip}│" if a.icons != "ascii" else f"|{strip}|"), width=3)


def beside(a, pattern, width=None):
    """A pane's box from its first row (a regex on the row, starting at its left line), when its top left is under the
    window's title (text on a crossing stays text): up its left line to the title line, then App.box from there (a
    strip `width` wide: its right line is under the title too)."""
    for y in range(2, a.h - 3):
        m = re.search(pattern, a.line(y))
        if not m:
            continue
        x = a.column(y, m.start())
        top = y
        while top > 2 and a.cell(x, top - 1) in "│┃║|╎╏" and a.cell(x, top - 1):   # (a plain line: not the corner)
            top -= 1
        b = a.box(x, top - 1, corner=False)
        if b:
            return (*b[:2], width, b[3]) if width else b
    return None


def FOLDS(a):
    return d.icon("fold_open", a.icons), d.icon("fold_closed", a.icons)


def inside(a, name, dx=12, dy=2):
    x, y, _w, _h = a.frame(name)
    return x + dx, y + dy


def body(a, name):
    x, y, w, h = pane(a, name)
    return ["".join(a.cell(k, r) for k in range(x + 1, x + w - 4)) for r in range(y + 1, y + h - 1)]


def bar(a, name):
    """A window's scroll bar: (x, rows, the thumb's rows)."""
    x, y, w, h = pane(a, name)
    for k in range(x + w - 2, x + w - 8, -1):
        rows = [r for r in range(y + 1, y + h - 1) if a.cell(k, r) in "│█|#" and a.cell(k, r)]   # (ascii: | and #)
        if any(a.cell(k, r) in "█#" for r in rows):
            return k, rows, [r for r in rows if a.cell(k, r) in "█#"]
    raise AssertionError(f"no scroll bar on {name}")


def menu(a):
    """The keys shown, on the row above the bottom border."""
    return a.line(a.h - 2)


def listed(a, name):
    """A window's entry in the window list (cut short to 7 letters and … when the list is full: at 80 columns with the
    process tree's entry, a window now)."""
    at = a.find(name[:10], a.h - 3, a.h - 2) or a.find(name[:7] + "…", a.h - 3, a.h - 2)
    yes(at, f"{name} is not in the window list")
    return at


def row_of(a, name):
    """A process's row in the sidebar (its rows cut long names short, to 3 letters at 80 columns: the first 2 tell the
    agents; the boxes beside it carry the full name, so only the sidebar's columns are read)."""
    x, y, w, h = pane(a, "process tree")
    for r in range(y + 1, y + h - 1):
        i = a.line(r)[x:x + w].find(name[:2])
        if i >= 0:
            return x + i, r
    raise AssertionError(f"no tree row {name}")


def has_row(a, name):
    """Whether the sidebar shows a row for a process."""
    try:
        row_of(a, name)
        return True
    except AssertionError:
        return False


def zoomed(a, name):
    """Zoom: the process's own window is up (redesign phase 2: it was a view of the session window), its name framed,
    its details under it, Esc back in the menu bar, no tree in sight."""
    return a.frame("details") is not None and "Esc back" in menu(a) and a.frame(name) is not None and not pane(a, "process tree")


def by_the_tree(a, name):
    """A drill-in with the tree on screen (design tree-drill §4): the process's window beside the tree, in the boxes' place:
    the tree is there, the process's details under its listing right of the tree, its name on the title line."""
    t, det = pane(a, "process tree"), a.frame("details")
    return bool(t and det and det[0] >= t[0] + t[2] - 2 and a.find(name[:8], t[1], t[1] + 1))


def collapsed(a, name):
    """Whether a pane shows as its name's line alone: the line under it is the next pane's (or the window's bottom)."""
    f = pane(a, name)
    return f is not None and f[3] == 2


def seam(a, first, second):
    """A cell on the one line two neighbors share, and which way it moves them:
    (x, y, "x" or "y"). The cell is a plain stretch of the line (not a name, a tail or a junction), near the middle."""
    (x, y, w, h), (x2, y2, w2, h2) = pane(a, first), pane(a, second)
    if x2 == x + w - 1:
        lo, hi, mid = max(y, y2) + 1, min(y + h, y2 + h2) - 2, (max(y, y2) + min(y + h, y2 + h2)) // 2
        k = min((r for r in range(lo, hi + 1) if a.arms(x2, r) == "NS"), key=lambda r: abs(r - mid), default=mid)
        return x2, k, "x"
    same(y2, y + h - 1, f"{second} is neither right of {first} nor under it")
    lo, hi, mid = max(x, x2) + 1, min(x + w, x2 + w2) - 2, (max(x, x2) + min(x + w, x2 + w2)) // 2
    k = min((c for c in range(lo, hi + 1) if a.arms(c, y2) == "EW"), key=lambda c: abs(c - mid), default=mid)
    return k, y2, "y"


def pulls(a, first, second, n):
    """Drag the border between two neighbors n cells: both follow, live and dropped, Esc takes it back, a double-click
    evens it."""
    x, y, axis = seam(a, first, second)
    was = pane(a, first), pane(a, second)
    step = lambda k: (x + k, y) if axis == "x" else (x, y + k)
    i = 2 if axis == "x" else 3

    def moved(k, what):
        f, g = pane(a, first), pane(a, second)
        same((f[i], g[i - 2], g[i]), (was[0][i] + k, was[1][i - 2] + k, was[1][i] - k), what)
    a.drag(step(0), step(n // 2 or n), step(n), drop=False)
    moved(n, "the border held")
    a.key("esc")
    moved(0, "Esc takes it back")
    a.release(*step(n))
    moved(0, "the release after Esc")
    a.drag(step(0), step(n // 2 or n), step(n))
    moved(n, "the border dropped")
    time.sleep(.5)
    a.double(*step(n))
    f, g = pane(a, first), pane(a, second)
    yes(abs(f[i] - g[i]) <= 1 or (f, g) != was and f[i] + g[i] == was[0][i] + was[1][i], f"a double-click: {f[i]} and {g[i]}")


def menu_title(a, name):
    """A cell on a menu's title."""
    i = re.sub(r"\[(\w)\]", r"\1", a.line(1)).find(name)
    yes(i >= 0, f"no menu {name}")
    i += 2 * (len(re.findall(r"\[\w\]", a.line(1)[:i])) if "[" in a.line(1) else 0)
    return a.column(1, a.line(1).find(name[1:], i) if "[" in a.line(1) else i), 1


def item(a, what):
    """A cell on an item of the open menu."""
    for y in range(2, a.h):
        i = re.sub(r"\[(\w)\]", r"\1", a.line(y)).find(what + " ")
        if i >= 0:
            return a.column(y, i) + 2, y
    raise AssertionError(f"no item {what}")


def lit(a, x, y):
    """Whether a cell is drawn reversed."""
    return bool(a.grid.rows[y][x][1].reverse)


def frame_button(a, k):
    """The frame's own - (0), + (1), X (2)."""
    return a.column(0, a.line(0).index("-  +  ") + 3 * k), 0


def hint(a, what):
    """A cell on a key hint."""
    return a.column(a.h - 2, menu(a).index(what)) + 1, a.h - 2


def scrolls(a, name):
    """A window's bar: dragging its thumb to the far end scrolls, Esc during the drag puts the view back."""
    x, rows, at = bar(a, name)
    was = body(a, name)
    far = rows[0] if at[-1] == rows[-1] else rows[-1]
    a.drag((x, at[0]), (x, (at[0] + far) // 2), (x - 3, far), drop=False)
    yes(body(a, name) != was, f"dragging {name}'s bar does not scroll it")
    yes(far in bar(a, name)[2], f"{name}'s thumb is not under the pointer")
    a.key("esc")
    same(body(a, name), was, f"Esc during a drag of {name}'s bar")
    a.release(x - 3, far)
    a.drag((x, bar(a, name)[2][0]), (x, far))
    yes(body(a, name) != was, f"{name}'s bar, dragged again")


# ---------- the grid ----------
@check()
def grid_click_title_selects(a):
    a.click(*title(a, A1))
    yes(selected(a, A1), "not selected")


@check()
def grid_press_on_title_acts_at_once(a):
    a.press(*title(a, A1))
    yes(selected(a, A1), "nothing happens until the button is let go")


@check()
def grid_sloppy_click_on_a_title_does_not_tear_the_window_out(a):
    was = {n: a.frame(n) for n in (MAIN, A1)}
    x, y = title(a, A1)
    a.drag((x, y), (x + 1, y))
    same({n: a.frame(n) for n in (MAIN, A1)}, was, "the windows after a one-cell slip")
    yes(selected(a, A1), "not selected")


@check()
def grid_double_click_title_maximizes_and_again_restores(a):
    # (a box's name double-clicked maximizes it in the session's window, as a window's title does; Enter and a
    # double-click on its lines zoom)
    was = a.frame(A1)
    a.double(*title(a, A1))
    x, _y, w, h = a.frame(A1)
    yes((x, w) == (0, a.w) and h > was[3] and not a.frame(MAIN) and not zoomed(a, A1), "not maximized")
    time.sleep(.5)
    a.double(*title(a, A1))
    same(a.frame(A1), was, "a second double-click does not restore it")


@check()
def grid_click_line_selects_it_and_a_double_click_zooms_on_it(a):
    # (converted by design: a click zoomed)
    x, y = inside(a, A1)
    a.click(x, y)
    yes(not zoomed(a, A1) and selected(a, A1), "a click did more than select the line")
    time.sleep(.5)
    word = a.line(y)[14:26].strip()
    a.double(x, y)
    yes(zoomed(a, A1), "not zoomed")
    yes(word in a.text(), f"{word} is not shown")


@check()
def grid_wheel_scrolls_the_box(a):
    was = body(a, A1)
    a.wheel(*inside(a, A1), down=False, n=3)
    yes(body(a, A1) != was, "wheel up does nothing")
    a.wheel(*inside(a, A1), n=4)
    same(body(a, A1), was, "wheel down")


@check()
def grid_scroll_bar(a):
    scrolls(a, A1)


@check()
def grid_scroll_bar_track_pages(a):
    was = body(a, A1)
    x, rows, at = bar(a, A1)
    a.click(x, rows[0])
    yes(body(a, A1) != was, "a press on the track does nothing")


def panes_menu(a, name, what=None):
    """View > Panes, then the pane's entry, then `what` in its submenu (Collapse, Maximize, Close, Undock, Show)."""
    a.key("alt_v")
    a.click(*item(a, "Panes"))
    a.click(*item(a, name))
    if what:
        a.click(*item(a, what))


# A pane has no - + X: Ctrl+arrows, View > Panes and the window list collapse,
# maximize and close it; a box's name double-clicked zooms (what Enter does there, a double-click on a box).
@check()
def grid_collapse_and_back(a):
    was = a.frame(A1)
    a.click(*title(a, A1))
    a.key("ctrl_down")
    yes(collapsed(a, A1), "Ctrl+down does not collapse it to its name's line")
    a.click(*listed(a, A1))
    same(a.frame(A1), was, "the window list does not bring it back")
    time.sleep(.5)
    a.click(*listed(a, A1))
    yes(collapsed(a, A1), "a click on the entry with the keys does not collapse it")
    time.sleep(.5)
    a.key("ctrl_up")
    same(a.frame(A1), was, "Ctrl+up expands it")
    panes_menu(a, A1, "Collapse")
    yes(collapsed(a, A1), "View > Panes > Collapse")
    panes_menu(a, A1, "Collapse")
    same(a.frame(A1), was, "View > Panes > Collapse or expand, again")


@check()
def grid_maximize_and_restore(a):
    was = a.frame(A1)
    a.click(*title(a, A1))
    a.key("ctrl_up")
    x, _y, w, h = a.frame(A1)
    yes((x, w) == (0, a.w) and h > was[3] and not a.frame(MAIN), "Ctrl+up does not maximize it")
    a.key("ctrl_down")
    same(a.frame(A1), was, "Ctrl+down restores it")
    time.sleep(.5)
    a.double(*listed(a, A1))
    x, _y, w, h = a.frame(A1)
    yes((x, w) == (0, a.w) and h > was[3] and not a.frame(MAIN), "a double-click on its entry does not maximize it")
    panes_menu(a, A1, "Maximize")
    same(a.frame(A1), was, "View > Panes > Maximize or restore")


@check()
def grid_close_hides_and_the_list_brings_back(a):
    panes_menu(a, A1, "Close")
    same(a.frame(A1), None, "View > Panes > Close")
    yes(listed(a, A1), "a closed box leaves the window list")
    a.click(*listed(a, A1))
    yes(a.frame(A1), "the window list does not bring it back")
    a.click(*title(a, A1))
    a.key("W", "w", "esc")                         # the box with the keys closes (the session's window stays)
    same(a.frame(A1), None, "W w did not close the box with the keys")
    yes(listed(a, A1), "a box W w closed leaves the window list")
    panes_menu(a, A1, "Show")
    yes(a.frame(A1), "View > Panes > Show after W w")
    panes_menu(a, A1, "Close")
    same(a.frame(A1), None, "View > Panes > Close again")
    panes_menu(a, A1, "Show")
    yes(a.frame(A1), "View > Panes > Show")


@check()
def grid_frame_minimize_all_and_restore_all(a):
    j = a.line(0).index("-  +  ")
    a.click(a.column(0, j), 0)
    same((a.frame(MAIN), a.frame(A1)), (None, None), "minimized all")
    j = a.line(0).index("-  +  ")
    a.click(a.column(0, j + 3), 0)
    yes(a.frame(MAIN) and a.frame(A1), "not restored")


@check()
def grid_frame_x_quits(a):
    j = a.line(0).index("-  +  ")
    a.click(a.column(0, j + 6), 0)
    yes(a.ended(), "still running")
    same(a.p.returncode, 0, "exit")


@check()
def grid_drag_title_docks_at_an_edge_and_saves(a):
    # a box's name dragged to its window's left band (the column inside the frame's edge, which would make it a window
    # of its own): docked at the window's left, the frost showing it while held, nothing moved until the release
    x, y = title(a, A1)
    was = {n: a.frame(n) for n in (MAIN, A1, A2, A3)}
    a.drag((x, y), (x - 3, y + 3), (1, a.h // 2), drop=False)
    yes(a.icons == "ascii" or a.find("░"), "no frost while it is held")
    a.release(1, a.h // 2)
    f = a.frame(A1[:8])
    yes(f and f[0] == 0 and f[2] < a.w and f[3] > was[A1][3], f"not docked: {f}")
    yes(all(a.frame(n[:8]) for n in (MAIN, A2, A3)), "a box is gone")
    yes(a.saved().get("grid", {}).get("panes"), "not saved")
    a.key("W", "z", "esc")
    same(a.frame(A1), was[A1], "W z undoes it")


@check()
def grid_drag_title_onto_another_box(a):
    # open question 8's default: a drop on a box's edge band docks beside it; on its middle it undocks as a window of
    # its own, at the pointer
    x, y = title(a, A1)
    _x, y3, _w, h3 = a.frame(A3)
    a.drag((x, y), (x + 3, y + 3), (30, y3 + h3 - 2))
    yes(a.frame(A1)[1] > a.frame(A3)[1], "not below it")
    yes(all(a.frame(n) for n in (MAIN, A2)), "a box is gone")
    x, y = title(a, A2)
    m = a.frame(MAIN)
    a.drag((x, y), (x + 3, y + 2), (m[0] + m[2] // 2, m[1] + m[3] // 2))
    yes(a.window(A2[:8]), f"{A2} not undocked as a window by a drop on the middle of a box")
    yes(all(listed(a, n) for n in (MAIN, A1, A2, A3)), "a box left the window list")


@check()
def grid_drag_title_while_the_filter_is_typed(a):
    # the / prompt swallowed every press, so no window dragged while a filter was typed
    a.key("/")
    yes(a.find("filter /"), "the filter prompt is not open")
    x, y = title(a, A1)
    a.drag((x, y), (x + 3, y + 3), drop=False)
    same(a.find("filter /"), None, "the click did not keep the filter")
    _x, y3, _w, h3 = a.frame(A3)          # measured now: the prompt's footer row went with the press
    a.move(30, y3 + h3 - 2)
    a.release(30, y3 + h3 - 2)
    yes(a.frame(A1)[1] > a.frame(A3)[1], "not below it")


@check()
def grid_esc_takes_a_title_drag_back(a):
    was = {n: a.frame(n) for n in (MAIN, A1)}
    x, y = title(a, A1)
    a.drag((x, y), (x + 4, y + 2), (x + 9, y + 4), drop=False)
    a.move(0, a.h // 2)
    yes({n: a.frame(n) for n in (MAIN, A1)} != was, "nothing shows where it would go")
    a.key("esc")
    same({n: a.frame(n) for n in (MAIN, A1)}, was, "Esc")
    a.release(0, a.h // 2)
    same({n: a.frame(n) for n in (MAIN, A1)}, was, "the release after Esc")


@check()
def grid_drag_the_border_between_boxes(a):
    pulls(a, MAIN, A1, 2 if a.h > 30 else 1)


@check()
def grid_drag_a_crossing(a):
    a.key("alt_w", "g", "t")                       # Window > Arrange panes > Tile: two by two (W t tiles the windows)
    m = a.frame(MAIN)
    x, y = m[0] + m[2] - 1, m[1] + m[3] - 1        # the crossing: the one cell four boxes share
    was = {n: a.frame(n) for n in (A1, A2, A3)}
    same((was[A3][0], was[A3][1]), (x, y), "the fourth box starts at the crossing")
    yes(was[A1][0] == x and was[A2][1] == y and a.arms(x, y) == "NESW", f"not 2 by 2: {m} {was}")
    a.drag((x, y), (x + 2, y + 1), (x + 4, y + 2))
    n = {k: a.frame(k) for k in was}
    same(a.frame(MAIN), (m[0], m[1], m[2] + 4, m[3] + 2), "the box left of and above it")
    same((n[A1][0], n[A1][3]), (was[A1][0] + 4, was[A1][3] + 2), "the one right of it")
    same((n[A2][1], n[A2][2]), (was[A2][1] + 2, was[A2][2] + 4), "the one below it")
    same(n[A3], (x + 4, y + 2, was[A3][2] - 4, was[A3][3] - 2), "the one across from it")


@check()
def grid_press_on_a_border_selects(a):
    # one line between two boxes: it is the lower box's top line, its name on it, so
    # a click there selects that box and moves nothing; the window's own bottom border is the box's it bounds (the
    # session fills the frame alone: plan 4.8's outer border)
    was = {n: a.frame(n) for n in (MAIN, A1, A2, A3)}
    x, y, _a = seam(a, A1, A2)
    a.click(x, y)
    same({n: a.frame(n) for n in was}, was, "a click on the line between two boxes")
    yes(selected(a, A2), "a click on the line over a box does not select it")
    x, y, w, h = a.frame(A3)
    a.click(x + w // 3, y + h - 1)
    yes(selected(a, A3), "the window's bottom border does not select the box it bounds")


@check()
def grid_right_click_changes_nothing(a):
    was = {n: a.frame(n) for n in (MAIN, A1, A2, A3)}
    a.click(*title(a, A1), b=2)
    same({n: a.frame(n) for n in was}, was, "the boxes")


@check()
def grid_keys_move_zoom_and_go_back(a):
    a.key("tab")
    yes(selected(a, A1), "Tab")
    a.key("prev")
    yes(selected(a, MAIN), "Shift+Tab")
    a.key("down")
    yes(not selected(a, MAIN), "down")
    a.key("up", "enter")
    yes(zoomed(a, MAIN), "Enter")
    a.key("esc")
    yes(not zoomed(a, MAIN) and a.frame(A1), "Esc")


@check()
def grid_ctrl_arrows(a):
    was = a.frame(MAIN)
    a.key("ctrl_up")
    x, _y, w, _h = a.frame(MAIN)
    yes((x, w) == (0, a.w) and not a.frame(A1), "Ctrl+up")
    a.key("ctrl_down")
    same(a.frame(MAIN), was, "Ctrl+down")
    a.key("ctrl_left")
    f = a.frame(MAIN[:6])
    yes(f and f[0] == 0 and f[2] < a.w, f"Ctrl+left: {f}")
    a.key("ctrl_right")
    f = a.frame(MAIN[:6])
    yes(f and f[0] + f[2] == a.w and f[2] < a.w, f"Ctrl+right: {f}")


@check()
def grid_window_mode_acts_on_the_lone_window_and_leaves(a):
    # (window mode's commands act on the session's window alone
    # too; they once tiled its panes)
    was = a.frame(A1)
    a.key("W")
    yes("c cascade" in menu(a), "no window mode")
    a.key("c")
    yes(a.frame(A1) != was, "c does not cascade the session's window")
    a.key("r")
    same(a.frame(A1), was, "r")
    a.key("m")
    same(a.frame(A1), None, "m does not minimize the window")
    a.key("m")
    same(a.frame(A1), was, "m again does not bring it back")
    a.key("x")
    yes(a.frame(A1) != was, "x does not restore it to a window")
    a.key("z")
    same(a.frame(A1), was, "z")
    a.key("esc")
    yes("c cascade" not in menu(a), "Esc does not leave")


@check()
def grid_window_mode_commands_click(a):
    was = a.frame(A1)
    a.key("W")
    j = menu(a).index("c cascade")
    a.click(a.column(a.h - 2, j) + 2, a.h - 2)
    yes(a.frame(A1) != was, "a click on c cascade")


@check()
def grid_menu_hint_acts(a):
    j = menu(a).index("i info")
    a.click(a.column(a.h - 2, j) + 2, a.h - 2)
    yes(a.frame(" info "), "a click on i info")


@check()
def grid_v_shows_the_sidebar_and_hides_it(a):
    a.key("v")
    yes(pane(a, "process tree"), "v")
    a.key("v")
    yes(a.frame(A1) and not pane(a, "process tree"), "v back")


@check()
def grid_filter_types_and_clears(a):
    a.key("/", "a", "2")
    yes(a.frame(A2) and not a.frame(A1), "the filter")
    a.key("enter", "esc")
    yes(a.frame(A1), "Esc")


@check()
def grid_resize_redraws(a):
    a.resize(a.w - 10, a.h - 2)
    yes(a.frame(MAIN) and a.frame(MAIN)[2] == a.w, "not redrawn at the new size")


@check()
def grid_q_quits(a):
    a.key("q")
    yes(a.ended(), "still running")
    same((a.p.returncode, "\x1b[?1049l" in a.raw, "\x1b[?1002l" in a.raw, "Traceback" in a.raw), (0, True, True, False), "a clean exit")


@check(mouse_focus=True)
def grid_mouse_needs_focus(a):
    a.key("focus_out", "focus_in")
    a.click(*title(a, A1))
    yes(not selected(a, A1), "the focusing click acts")
    time.sleep(.5)
    a.click(*title(a, A1))
    yes(selected(a, A1), "a later click does not act")


@check(motion="full", mouse_focus=True)
def grid_drag_while_everything_moves(a):
    """Motion full and the focus setting on, as the owner runs it."""
    m, b = a.frame(MAIN), a.frame(A1)
    n = min(2, b[3] - 5)
    y = m[1] + m[3] - 1
    a.drag((30, y), (30, y + 1), (30, y + n))
    a.until(lambda: (a.frame(MAIN) or (0,) * 4)[3] == m[3] + n)
    same((a.frame(MAIN) or (0,) * 4)[3], m[3] + n, "the height")


# ---------- the process tree sidebar (redesign phase 3: the tree view's tree, beside the boxes; `check("tree")` starts with it on) ----------
def side_has_the_keys(a):
    """Whether the keys row names the sidebar's keys (the boxes' has no folding). A narrow row drops those hints, so
    below 100 columns this says what the focus is by the tests' own steps, and answers True."""
    return "fold" in menu(a) or a.w < 100


def at_focus(a):
    """The box that has the keys, found by drilling into it: Enter (its window beside the tree, or maximized with no
    tree on screen), then q closes that window and the keys are back."""
    a.key("enter")
    got = next((n for n in (MAIN, A1, A2, A3) if zoomed(a, n) or by_the_tree(a, n)), None)
    if got:                                          # (nothing opened: q would quit)
        a.key("q")
    return got


@check("tree")
def sidebar_a_click_on_a_row_opens_nothing_and_a_double_click_opens_it(a):
    a.click(*row_of(a, A2))
    time.sleep(.5)
    yes(side_has_the_keys(a), "a click: the sidebar lost the keys")
    same(listings(a), 0, "process windows after a click")
    a.double(*row_of(a, A2))
    yes(by_the_tree(a, A2), "a double-click: not opened beside the tree")
    yes(not zoomed(a, A2), "it zoomed over the frame")
    yes("Esc tree" in menu(a), f"a double-click: no keys: {menu(a)!r}")


@check("tree")
def sidebar_a_click_on_an_open_row_or_a_double_click_gives_it_the_keys(a):
    a.double(*row_of(a, A2))
    a.key("esc")
    time.sleep(.5)
    yes(by_the_tree(a, A2) and side_has_the_keys(a), "not opened, or Esc did not give the tree the keys")
    a.click(*row_of(a, A2))
    yes("Esc tree" in menu(a), f"a click on its row again: no keys: {menu(a)!r}")
    time.sleep(.5)
    a.double(*row_of(a, A1))
    yes("Esc tree" in menu(a), f"a double-click: no keys: {menu(a)!r}")


@check("tree")
def sidebar_click_on_the_fold_mark(a):
    x, y, _w, h = pane(a, "process tree")
    at = a.find(d.icon("fold_open", a.icons) + " ", y + 1, y + 2)
    a.click(*at)
    yes(not has_row(a, A1), "folded")
    a.click(*at)
    yes(has_row(a, A1), "unfolded")


@check("tree")
def sidebar_keys(a):
    yes(side_has_the_keys(a), "the sidebar has the keys at the start")
    a.key("down")
    yes(selected(a, A1), "down")
    a.key("up")
    yes(selected(a, MAIN), "up")
    a.key("-", "=")       # every node under main folds and unfolds
    yes(row_of(a, A1), "- and =")
    a.key("left")
    x, y, w, h = pane(a, "process tree")
    yes(not has_row(a, A1), "left folds main")
    a.key("right")
    yes(row_of(a, A1), "right unfolds it")
    a.key("z")
    yes(by_the_tree(a, MAIN), "z: its window beside the tree")


@check("tree")
def sidebar_wheel_moves_the_selection(a):
    x, y = row_of(a, A1)
    a.wheel(x, y)
    yes(selected(a, A1), "wheel down")


@check("tree")
def sidebar_esc_gives_the_keys_to_the_boxes_and_v_hides_it(a):
    wide = a.w >= 100                         # (a narrow keys row names neither screen's keys)
    a.key("esc")
    yes(pane(a, "process tree"), "Esc: the sidebar stays")
    yes(not wide or "fold" not in menu(a), "Esc: the keys are the boxes'")
    a.key("v")
    yes(not pane(a, "process tree"), "v hides it")
    a.key("v")
    yes(pane(a, "process tree") and (not wide or "fold" in menu(a)), "v shows it again, with the keys")


@check("tree")
def sidebar_tab_ring_walks_the_screen_order(a):
    """The ring is the sidebar, then the boxes as drawn; Shift+Tab the reverse."""
    names = [n for n in (MAIN, A1, A2, A3) if pane(a, n)]
    screen = sorted(names, key=lambda n: (pane(a, n)[1], pane(a, n)[0]))
    walked = []
    for _ in range(len(screen) + 1):
        a.key("tab")
        walked.append(at_focus(a))
    same(walked, [*screen, screen[-1]], "Tab round the screen (its last stop is the sidebar: the selection stays on the last box)")
    back = []
    for _ in range(len(screen) + 1):
        a.key("prev")
        back.append(at_focus(a))
    same(back, [*screen[::-1], screen[0]], "Shift+Tab, the reverse (the sidebar last again)")


@check()
def tab_follows_the_screen_after_a_box_is_dragged(a):
    """Tab follows the screen, with the sidebar off too. A box dragged below another is reached after it."""
    x, y = title(a, A1)
    _x, y3, _w, h3 = a.frame(A3)
    a.drag((x, y), (x + 3, y + 3), (30, y3 + h3 - 2))
    yes(a.frame(A1)[1] > a.frame(A3)[1], "not below it")
    names = [n for n in (MAIN, A1, A2, A3) if pane(a, n)]
    screen = sorted(names, key=lambda n: (pane(a, n)[1], pane(a, n)[0]))
    i = screen.index(at_focus(a))
    walked = []
    for _ in screen:
        a.key("tab")
        walked.append(at_focus(a))
    same(walked, screen[i + 1:] + screen[:i + 1], "Tab round the screen as drawn")


@check("tree")
def sidebar_gives_way_below_47_columns_and_comes_back(a):
    w, h = a.w, a.h
    a.resize(46, h)
    yes(a.until(lambda: pane(a, MAIN) and not pane(a, "process tree"), 4), "46 columns: the boxes have the window")
    a.key("v", "v")                           # hide it, show it again: no room, and it says so
    yes(a.until(lambda: a.find("no room"), 2) and not pane(a, "process tree"), "v on a narrow window says there is no room")
    a.resize(w, h)
    yes(a.until(lambda: pane(a, "process tree"), 4), "the sidebar comes back with the room (the setting stayed on)")


@check("tree")
def sidebar_edge_drag_resizes_it_and_a_double_click_resets_it(a):
    x, y, w, h = pane(a, "process tree")
    edge, row = x + w - 1, y + h // 2
    a.drag((edge, row), (edge + 2, row), (edge + 5, row))
    g = pane(a, "process tree")
    yes(g[2] > w, f"the sidebar did not widen: {g}")
    time.sleep(.5)
    a.double(g[0] + g[2] - 1, row)
    yes(pane(a, "process tree")[2] == w, "a double-click on its edge resets the width")


# ---------- a drill-in beside the tree, and the tree as a window (design tree-drill §4, T5) ----------
def tree_width(a):
    t = pane(a, "process tree")
    return t and (t[0], t[2])


def boxes_back(a):
    """The session's boxes are drawn (each agent's box by its label) and no process window's details are."""
    return all(pane(a, n) for n in (A1, A2)) and a.frame("details") is None


def listings(a):
    """How many process windows show beside the tree: the details panes on screen."""
    return sum(len(re.findall(r" details · ", a.line(r))) for r in range(ws_top(a), a.h - 3))


def title_x(a):
    """The cell of the ✕ (x in ASCII) at the right of the session window's title line, None: there is none."""
    y = ws_top(a)
    close = "x" if a.icons == "ascii" else "✕"
    s = a.line(y).rstrip(" │|")
    m = re.search(re.escape(close) + r" [─-]*[┐┤╮╗┓┫╣+]?$", s)
    return (a.column(y, m.start()), y) if m else None


@check("tree")
def tree_drill_shows_the_process_beside_the_tree(a):
    w0 = tree_width(a)
    a.key("down")
    a.key("enter")
    yes(by_the_tree(a, A1), "Enter on a tree row: not shown beside the tree")
    same(tree_width(a), w0, "the tree keeps its place and width")
    yes(not pane(a, A2), "the boxes are hidden while it stands in for them")
    yes("Esc tree" in menu(a), f"the keys row: {menu(a)!r}")
    one_line(a, "beside the tree")


@check("tree")
def tree_box_line_double_click_shows_its_details_beside_the_tree(a):
    # (converted by design: one click showed it beside the tree)
    x, y, w, h = pane(a, A2)
    line = lambda: next(((r, m) for r in range(y + 1, y + h - 1) if (m := re.search(r"a2 step (\d+)", a.line(r)))), None)
    hit = line()
    yes(hit, "no line in a2's box")
    r, m = hit
    a.click(a.column(r, m.start()) + 2, r)
    yes(not by_the_tree(a, A2) and pane(a, A2), "a box line click opened it")
    time.sleep(.5)
    r, m = line()
    a.double(a.column(r, m.start()) + 2, r)
    yes(by_the_tree(a, A2), "a box line double-click: not shown beside the tree")
    det = a.frame("details")
    first = "".join(a.cell(k, det[1] + 1) for k in range(det[0] + 1, det[0] + det[2] - 1))
    yes(m.group(0) + " " in first, f"the details do not show {m.group(0)!r}: {first[:60]!r}")
    yes("Esc tree" in menu(a), f"the keys are on the listing: {menu(a)!r}")


@check("tree")
def tree_drill_esc_gives_the_tree_the_keys_and_closing_brings_the_boxes_back(a):
    w0 = tree_width(a)
    a.key("enter")
    yes(by_the_tree(a, MAIN), "Enter: not beside the tree")
    a.key("esc")
    yes(by_the_tree(a, MAIN) and side_has_the_keys(a), "Esc: not the tree with the keys, the process still there")
    a.key("esc", "q")
    yes(boxes_back(a), "q: the boxes are not back")
    same(tree_width(a), w0, "the tree as wide as it was")
    yes(side_has_the_keys(a), "the keys go back to the tree")
    one_line(a, "boxes back")


@check("tree")
def tree_drill_three_double_clicked_rows_show_side_by_side_and_close_one_at_a_time(a):
    a.resize(160, 45)
    w0 = tree_width(a)
    for k, n in enumerate((A1, A2, A3), 1):
        a.double(*row_of(a, n))
        same(listings(a), k, f"process windows beside the tree after {k} double-clicks")
        yes("Esc tree" in menu(a), f"a double-click: no keys: {menu(a)!r}")
        a.key("esc")
    same(tree_width(a), w0, "the tree as wide as it was")
    one_line(a, "three beside the tree")
    a.key("up")
    yes(side_has_the_keys(a) and listings(a) == 3, "↑ in the tree opened, closed or took something")
    a.key("esc")
    yes("Esc tree" in menu(a), f"Esc in the tree: not to a process: {menu(a)!r}")
    a.key("esc")
    yes(side_has_the_keys(a) and listings(a) == 3, "Esc in a listing: not the tree with the keys, all three there")
    a.key("esc", "q")
    same(listings(a), 2, "q closes one")
    a.click(*row_of(a, A1 if a.find(A1[:8], ws_top(a), ws_top(a) + 1) else A2))
    time.sleep(.5)
    a.click(*title_x(a))
    same(listings(a), 1, "the ✕ closes the one with the keys")
    yes(a.p.poll() is None, "the app ended")
    if not side_has_the_keys(a):
        a.key("esc")
    a.key("esc", "W", "w", "esc")
    yes(boxes_back(a), "the last one closed by W w: the boxes are not back")
    same(tree_width(a), w0, "the tree's width at the end")


@check("tree")
def tree_drill_z_then_v_puts_it_back_among_the_others(a):
    a.resize(160, 45)
    for n in (A1, A2):
        a.double(*row_of(a, n))
    a.key("z")
    yes(not pane(a, "process tree"), "z: not over the frame")
    a.key("v")
    yes(pane(a, "process tree") and side_has_the_keys(a), "v: the tree does not have the keys")
    same(listings(a), 2, "both beside the tree")


@check("tree")
def tree_drill_no_room_makes_tabs(a):
    """With room for two listings beside the tree the third is a tab: its tile's title counts the one behind it, a
    click there swaps them, and with room again all three are side by side."""
    a.resize(78, 10)
    title_ = lambda: a.line(ws_top(a))
    for n in (A1, A2, A3):
        a.key("down", "enter", "esc")
        yes(n[:4] in title_(), f"{n} is not shown: {title_()!r}")
    yes(A1[:4] in title_() and A2[:4] not in title_(), f"the third did not take the second's tile: {title_()!r}")
    at = a.find("+1", ws_top(a), ws_top(a) + 1)
    yes(at, f"no count of the one behind it: {title_()!r}")
    a.click(*at)
    yes(A2[:4] in title_() and A3[:4] not in title_() and "+1" in title_(), f"a click on +1: {title_()!r}")
    a.resize(160, 45)
    same(listings(a), 3, "with room again, all three are side by side")


def three_beside(a, resized=True):
    """Three double-clicked rows side by side, the keys in the tree, the line between the first two dragged: the columns where their lines are."""
    a.resize(160, 45)
    for n in (A1, A2, A3):
        a.double(*row_of(a, n))
    a.key("esc")
    same(listings(a), 3, "process windows beside the tree")
    if resized:
        x, y = beside_lines(a)[1], ws_top(a) + 6
        a.drag((x, y), (x + 5, y), (x + 9, y))
        yes(beside_lines(a)[1] == x + 9, f"the line did not follow the drag: {x} -> {beside_lines(a)}")
    return beside_lines(a)


def beside_lines(a):
    """The columns of the lines between the tree and the process windows and between these: the junctions on the title
    line that a line goes down from (a listing's scroll bar meets none)."""
    y = ws_top(a)
    return [x for x in range(1, a.w - 1) if "S" in a.arms(x, y)]


@check("tree")
def tree_drill_three_beside_come_back_after_a_restart(a):
    was = three_beside(a)
    yes(side_has_the_keys(a), "the keys left the tree")
    b = again(a)
    try:
        b.resize(160, 45)
        same(listings(b), 3, "process windows after a restart")
        same(beside_lines(b), was, "their lines after a restart")
        yes(side_has_the_keys(b), "the tree has the keys after a restart")
        one_line(b, "after a restart")
    finally:
        b.close()


@check("tree")
def tree_drill_three_beside_come_back_after_another_session(a):
    was = three_beside(a)
    a.key("]")
    same(listings(a), 0, "in another session")
    a.key("enter")
    same(listings(a), 1, "its own process beside the tree")
    a.key("esc", "`")
    same(listings(a), 3, "back in the first session")
    same(beside_lines(a), was, "their lines, back in the first session")
    a.key("`")
    same(listings(a), 1, "and back in the other")


@check("tree")
def tree_drill_a_saved_layout_opens_the_three_again(a):
    was = three_beside(a)
    a.key("alt_w", "y")
    a.key(*"three", "enter", "esc")
    if not side_has_the_keys(a):
        a.key("esc")
    for k in (2, 1, 0):
        a.key("esc", "q")
        same(listings(a), k, "left after q")
    a.key("L", "end", "enter")
    same(listings(a), 3, "the layout chosen")
    same(beside_lines(a), was, "their lines in the layout")


def pulled(a, name, *pts, drop=True):
    """The row `name` of the tree dragged through these cells."""
    x, y = row_of(a, name)
    a.drag((x, y), (x + 3, y + 1), *pts, drop=drop)


@check("tree")
def tree_row_dropped_on_open_workspace_floats_its_process_there(a):
    at = (a.w - 25, 8)
    pulled(a, A1, (a.w // 2, 12), at)
    same(listings(a), 1, "process windows")
    f = a.frame("listing")
    yes(f and f[1] == at[1] and f[0] <= at[0] < f[0] + f[2], f"its title is not under the pointer at {at}: {f}")
    yes(pane(a, "process tree"), "the tree is gone")
    yes("Esc back" in menu(a), f"the window dropped has not the keys: {menu(a)!r}")
    pulled(a, A1, (a.w // 2, 12), (a.w - 30, 6))                # the row of an open one: its window moves
    same((listings(a), a.frame("listing")[1]), (1, 6), "one window, moved")


@check("tree")
def tree_row_dropped_on_a_windows_edge_docks_its_process_there(a):
    at = (a.w - 20, a.h - 4)                                      # (the workspace's last row)
    pulled(a, A1, (a.w - 20, 12), at, drop=False)
    yes(frosted(a), "no frost while it is held")
    a.release(*at)
    same(listings(a), 1, "process windows")
    f = a.frame("details")
    yes(f and f[0] == 0 and f[1] > a.h // 2, f"not docked at the bottom, as wide as the window: {f}")
    one_line(a, "docked by its row")


@check("tree")
def tree_row_held_at_the_top_edge_opens_the_layouts_bar_and_esc_changes_nothing(a):
    a.double(*row_of(a, A2))
    a.key("esc")                                                 # (one open beside the tree: it stays as it is)
    time.sleep(.5)
    was, lines = listings(a), beside_lines(a)
    for name in (A1, A2):
        edge = (a.w - 1, a.h // 2)
        pulled(a, name, (a.w // 2, 12), edge, drop=False)
        yes(frosted(a), "no frost at the frame's edge")
        a.move(a.w // 2, ws_top(a) + 6)
        a.move(a.w // 2, ws_top(a))
        yes("word" not in a.line(ws_top(a) + 3), "no layouts bar at the top edge")
        a.key("esc")
        a.release(a.w // 2, ws_top(a))
        same((listings(a), beside_lines(a)), (was, lines), f"Esc while {name} is held")
        yes(side_has_the_keys(a), "the tree has not the keys")


@check("tree")
def tree_row_dropped_back_on_the_tree_changes_nothing(a):
    x, y, w, h = pane(a, "process tree")
    pulled(a, A1, (a.w // 2, 12), (x + 4, y + h - 3))
    yes(boxes_back(a), "a window opened, or the boxes went")
    same(listings(a), 0, "process windows")
    pulled(a, A1, (x + 4, y + h - 3))                            # (never off the tree)
    same(listings(a), 0, "process windows after a drag inside the tree")
    a.double(*row_of(a, A1))                                     # a double-click still opens it beside the tree
    yes(by_the_tree(a, A1), "a double-click after a drag")


@check("tree")
def tree_drill_z_fills_the_frame_and_esc_puts_it_back(a):
    w0 = tree_width(a)
    a.key("down", "enter", "z")
    yes(zoomed(a, A1), "z: not maximized over the frame")
    a.key("esc")
    yes(by_the_tree(a, A1), "Esc after z: not back beside the tree")
    same(tree_width(a), w0, "the tree's width")
    a.key("esc")
    yes(by_the_tree(a, A1) and side_has_the_keys(a), "Esc again: the keys to the tree, nothing closed")


@check("tree")
def tree_drill_title_line_x_closes_the_process_only(a):
    # the tree docked in the session's window: the group's X, which closes the member with the keys (window contract
    # D6); a process standing in for the boxes has them after Enter, so the X closes it and nothing else
    yes(title_x(a), "no X on the session window's title line with the tree docked in it")
    a.key("enter")
    yes(by_the_tree(a, MAIN), "Enter: not beside the tree")
    at = title_x(a)
    yes(at, f"no X on the title line while a process stands in: {a.line(ws_top(a))[-30:]!r}")
    time.sleep(.5)
    a.click(*at)
    yes(a.p.poll() is None, "the X closed the session: the app ended")
    yes(boxes_back(a) and pane(a, "process tree"), "the X: the boxes and the tree are not back")
    yes(title_x(a), "the group's X went with the process, the tree still docked")


@check("tree")
def tree_window_floats_minimizes_and_docks_back(a):
    w0 = tree_width(a)
    a.key("W", "u", "esc")
    f = a.window("Process")                    # (its title is cut short at 80 columns: "Process…")
    yes(f and a.button("Process", "close"), f"W u: no window of its own with - □ ✕ (docked, it has none): {f}")
    yes(pane(a, MAIN) is None or pane(a, MAIN)[0] < f[0] + f[2] - 1, "the boxes do not take the session's whole window")
    time.sleep(.5)
    a.click(*a.button("Process", "min"))
    yes(a.until(lambda: not pane(a, "process tree") and not a.window("Process"), 2), "its - did not minimize it")
    listed(a, "Process tree")
    a.key("v")
    yes(a.until(lambda: a.window("Process"), 2), "v: not back as a window of its own")
    a.key("W", "d", "esc")
    yes(a.until(lambda: tree_width(a) == w0, 2), f"W d: not docked back at the left at its width: {tree_width(a)} vs {w0}")
    one_line_between_the_sidebar_and_the_boxes(a)


def windows_shown(a):
    """Where each window of the cascade has its title line, back to front (None: not in view): the session's (its name
    is on the frame's top line too), the tree's, history's and settings'."""
    return [a.find(n, ws_top(a), a.h - 3) for n in ("prompt of", "Process", " history", " settings")]


@check("tree")
def cascade_all_and_the_ways_back(a):
    """W C, then Window > Cascade all: the docked tree and history, floating settings and the session's window each a
    window of its own, its title line in view, the one with the keys in front; W z and W r go back."""
    tree = tree_width(a)
    a.key("H", "W", "d", "esc")                     # history docked in the session's window
    a.click(*listed(a, A1[:7]))                     # (a box: the keys back to the session's window)
    a.key("o")                                      # settings floating, with the keys
    was = windows_shown(a)
    for how in ("keys", "menu"):
        if how == "keys":
            a.key("W", "C", "esc")
        else:
            a.key("alt_w")
            a.click(*item(a, "Cascade all"))
        got = windows_shown(a)
        yes(all(got), f"{how}: not every window has a title line in view: {got}")
        yes(all(p[0] < q[0] and p[1] < q[1] for p, q in zip(got, got[1:])),
            f"{how}: not one behind the other, settings (with the keys) in front: {got}")
        yes("Esc" in menu(a), f"{how}: the keys left settings")
        a.key("W", "z", "esc")
        same(windows_shown(a), was, f"{how}: W z did not bring the arrangement back")
    a.key("W", "C", "r", "esc")
    a.key("esc")                                    # (settings closed: it covers the tree on a small screen)
    a.click(*listed(a, "history"))                  # (history, floating in the middle, to the front, then closed)
    a.key("esc")
    same(tree_width(a), tree, "W r: the tree is not docked back at the left")
    yes("prompt of" in a.line(ws_top(a)), "W r: the session's window does not fill the workspace")


@check("tree")
def tree_pulled_out_docks_full_width_on_the_session_windows_top_band(a):
    """the frame's own top edge still maximizes."""
    a.key("W", "u", "esc")
    x, y, w, h = a.window("Process")
    top = ws_top(a)
    a.drag((x + 3, y), (x + 8, y + 4), (a.w // 2, top + 4), (a.w // 2, top + 2))
    t, m = pane(a, "process tree"), pane(a, MAIN)
    yes(t and m, f"the tree and the boxes: {t} {m}")
    same((t[0], t[2]), (0, a.w), "the tree docks full width")
    same(t[1], top, "on the session window's title line")
    yes(m[1] >= t[1] + t[3] - 2, f"the boxes under it: {t} {m}")
    # (not one_line: the boxes still hang one row under the session member's top line, so under the tree two lines run
    # side by side there; noted for the owner in the build log, tree-drill T5)


@check("tree")
def tree_narrow_drill_is_maximized(a):
    a.resize(46, a.h)
    yes(a.until(lambda: pane(a, MAIN) and not pane(a, "process tree"), 4), "46 columns: the tree gave way")
    a.key("enter")
    yes(a.until(lambda: a.frame("details") is not None and not pane(a, "process tree") and not pane(a, A1), 2),
        "46 columns: Enter does not fill the frame")
    a.key("esc")
    yes(a.until(lambda: pane(a, MAIN) and a.frame("details") is None, 2), "Esc: the boxes")



# ---------- wrapping (Alt+Z, superseded the same day: "go without an Alt+Z combo, that also does not collide with
# existing keybindings": u) ----------
def hbar(a, name):
    """A window's sideways scroll bar: (its row, the thumb's first column), or None."""
    x, y, w, h = a.frame(name)
    for r in range(y + 1, y + h - 1):
        row = "".join(a.cell(k, r) or " " for k in range(x + 1, x + w - 1))
        knob = "#" if a.icons == "ascii" else "█"   # (ascii: - and #)
        if knob in row and ("───" in row or "---" in row) and set(row.strip()) <= {knob, "─", "-"}:
            return r, x + 1 + row.index(knob)
    return None


def unwraps(a, name, title_says=True):
    """u unwraps `name`; → scrolls it sideways and its bar along the bottom follows; a drag of the thumb and a sideways
    wheel scroll it too; u again wraps it."""
    yes(hbar(a, name) is None, "a sideways bar while wrapped")
    a.send("u")
    a.until(lambda: hbar(a, name) is not None)
    if title_says:
        yes("no wrap" in a.text(), "the title says no wrap")
    r, x0 = hbar(a, name)
    a.key("right")
    r, x1 = hbar(a, name)
    yes(x1 > x0, "→ moves the thumb")
    yes(any(line.lstrip(" │|").startswith("…") for line in body(a, name)), "→: an ellipsis on the left")
    a.key("left")
    same(hbar(a, name)[1], x0, "← back")
    a.drag((x0, r), (x0 + 6, r + 2), (x0 + 12, r + 3))
    yes(hbar(a, name)[1] > x0, "the thumb dragged")
    a.drag((hbar(a, name)[1], r), (0, r))
    same(hbar(a, name)[1], x0, "dragged back")
    a.report(x0 + 4, r - 2, 67)   # a sideways wheel notch, over the text
    yes(hbar(a, name)[1] > x0, "the sideways wheel")
    a.send("u")
    a.until(lambda: hbar(a, name) is None)
    yes(hbar(a, name) is None, "u again wraps it")


@check(keys=("enter", "tab"))
def zoom_u_unwraps_the_details_and_they_scroll_sideways(a):
    yes("u wrap" in menu(a) or a.w < 100, "the keys row's u")
    unwraps(a, "details")
    yes(a.frame("details") and not a.frame(A1), "still zoomed")
    a.send("u")
    a.until(lambda: "no wrap" in a.text())
    same(json.loads(a.prefs.read_text()).get("wrap_details"), False, "saved")


@check(keys=("e",))
def viewer_u_and_w_wrap_it_and_unwrapped_it_scrolls_sideways(a):
    name = ".jsonl"
    yes(hbar(a, name) is not None, "it starts unwrapped: a sideways bar")
    a.send("u")
    a.until(lambda: hbar(a, name) is None)
    yes(hbar(a, name) is None, "u wraps it")
    a.key("w")
    a.until(lambda: hbar(a, name) is not None)
    yes(hbar(a, name) is not None, "w unwraps it")
    a.key("right")
    yes(any(line.lstrip(" │|").startswith("…") for line in body(a, name)), "→ scrolls it")


@check()
def w_is_still_the_waiting_list_and_alt_z_is_esc_then_z(a):
    a.send("\x1bz")
    a.until(lambda: a.frame("details") is not None)
    yes(a.frame("details") and not a.frame(A1), "Alt+Z zooms, as Esc then z")
    a.key("esc")
    a.key("w")
    yes("waiting on you" in a.text(), "w")


@check(keys=("enter", "tab"))
def zoom_u_typed_into_a_find_is_the_letter(a):
    a.key("/")
    a.send("u")
    yes(hbar(a, "details") is None and "no wrap" not in a.text(), "u typed into the find wrapped nothing")
    yes(re.search(r"/ ?u", a.text()), "the find shows the u typed")


# ---------- zoom ----------
@check(keys=("enter",))
def zoom_click_line_moves_the_cursor(a):
    was = a.line(a.frame("details")[1])
    x, y, _w, _h = a.frame(MAIN)
    a.click(x + 20, y + 1)
    yes(a.line(a.frame("details")[1]) != was, "the cursor stays")


@check(keys=("enter",))
def zoom_wheel_and_keys(a):
    on = lambda: re.search(r"line \d+", a.line(a.frame("details")[1])).group()   # (the wheel pauses "following" there)
    was, (x, y, _w, _h) = on(), a.frame(MAIN)
    row = a.line(y + 2)
    a.wheel(*inside(a, MAIN), down=False, n=2)
    yes(a.line(y + 2) != row, "the wheel scrolls the lines")
    same(on(), was, "the cursor stays on its line")
    a.key("up")
    yes(on() != was, "a key moves it")
    a.key("end")
    same(on(), was, "End")
    a.key("pgup")
    yes(on() != was, "PgUp")


@check(keys=("enter",))
def zoom_lines_scroll_bar(a):
    scrolls(a, MAIN)


@check(keys=("enter",))
def zoom_tab_and_click_focus_the_full_text(a):
    a.key("tab")
    yes("find" in menu(a), "Tab")
    x, y, _w, _h = a.frame(MAIN)
    a.click(x + 20, y + 2)
    yes("search" in menu(a), "a click on a line")
    x, y, _w, _h = a.frame("details")
    a.click(x + 10, y + 1)
    yes("find" in menu(a), "a click in the full text")


DET = " details · "


def details_line(a):
    """(the process and the line in the title of the details out in a window of their own, their text), None: not out."""
    f = a.frame(DET)
    if f is None:
        return None
    m = re.search(r"details · (.+) · line (\d+)", a.line(f[1])[f[0]:f[0] + f[2]])
    return m and (m[1], int(m[2]), "".join(a.cell(x, f[1] + 1) for x in range(f[0] + 1, f[0] + f[2] - 1)).strip())


@check(keys=("enter",))
def zoom_enter_opens_the_lines_details_which_follow(a):
    yes(details_line(a) is None, "the details are docked at first, with no process in their title")
    a.key("up", "enter")
    got = details_line(a)
    yes(got and got[0].rstrip("…") and MAIN.startswith(got[0].rstrip("…")), f"their title: {got}")
    yes(f"step {got[1] - 2} " in got[2], f"not on their line: {got}")
    a.key("u")
    yes("no wrap" in a.text() or hbar(a, DET), "u does not unwrap them")
    a.key("u", "/", *"step", "enter")
    yes("match 1 of" in a.text() or "1 of 1" in a.text(), "/ does not find in them")
    a.key("esc", "esc")
    yes("search" in menu(a), "Esc does not go back to the listing")
    a.key("up", "up")
    now = details_line(a)
    yes(now and now[1] == got[1] - 2 and now[2] != got[2], f"they do not follow the listing: {got} -> {now}")
    a.key("W", "z", "esc")
    yes(details_line(a) is None and a.frame("details"), "W z does not dock them back")


@check(keys=("enter",))
def zoom_double_click_opens_the_line_and_a_restart_keeps_it(a):
    x, y, _w, _h = a.frame(MAIN)
    a.click(x + 5, y + 3)
    yes(details_line(a) is None, "one click opened them")
    time.sleep(.5)
    a.double(x + 5, y + 3)
    yes(details_line(a), "a double-click does not open the line")
    a.key("W", "left", "down", "esc")
    was = a.frame(DET)
    a.click(*listed(a, A1))                            # (the keys to the session's window: q quits there)
    b = again(a)
    try:
        b.click(*listed(b, MAIN))
        yes(details_line(b) and b.frame(DET) == was, f"not where they were after a restart: {was} -> {b.frame(DET)}")
    finally:
        b.close()


@check(keys=("enter",))
def the_line_between_a_top_and_a_bottom_window_resizes_both(a):
    a.key("W", "o", "esc", "esc")                      # rows: the session's window and the process's
    f = a.frame("listing", 3)
    yes(f and f[1] > a.top + 2 and f[2] == a.w, f"the process window is not the lower row: {f}")
    a.click(*listed(a, A1))                            # (the upper one in front: the line is still the lower one's title)
    yes(re.search(BUTTONS, a.line(f[1])) and "main" in a.line(f[1]), f"the lower one's title is hidden: {a.line(f[1])}")
    for x, by in ((a.w // 2, -3), (a.w // 2 - 4, 2)):
        a.drag((x, f[1]), (x, f[1] + (1 if by > 0 else -1)), (x, f[1] + by))
        g = a.frame("listing", 3)
        same(g and g[:3], (f[0], f[1] + by, f[2]), "the line dragged")
        yes(re.search(BUTTONS, a.line(g[1])), "its buttons are gone")
        f = g
    a.key("W", "z", "z", "esc")


@check(keys=("enter",))
def zoom_title_click_keeps_it(a):
    # zoom's name on the title line went back until the process window (redesign phase 2): the title line is the
    # window's now (a drag moves it, a double-click restores it, its ✕ closes it)
    a.click(*title(a, MAIN))
    yes(zoomed(a, MAIN) and not a.frame(A1), "a click on its title changed it")


@check(keys=("enter",))
def zoom_title_drag_does_not_go_back(a):
    x, y = title(a, MAIN)
    a.drag((x, y), (x + 5, y + 4), (x + 8, y + 6))
    yes(a.frame("details"), "it went back")


@check(keys=("enter",))
def zoom_close_and_esc_close_it(a):
    # zoom is a process window (redesign phase 2): its ✕ closes it, and so does Esc (zoom had no X until then, its name
    # on the title line went back)
    with_x = BUTTONS + "  " + ("x" if a.icons == "ascii" else "✕")
    yes(re.search(with_x, a.line(ws_top(a))), "no close mark on its title line")
    a.click(*a.button(MAIN, "close"))
    yes(a.frame(A1) and not zoomed(a, MAIN), "its ✕")
    a.key("enter", "esc")
    yes(a.frame(A1) and not zoomed(a, MAIN), "Esc")


@check(keys=("enter",))
def zoom_border_between_panes(a):
    pulls(a, MAIN, "details", -2)


@check(keys=("enter",))
def zoom_details_dock_and_close(a):
    f = a.frame("details")
    a.drag((f[0] + 5, f[1]), (f[0] + 2, f[1] - 2), (3, f[1] - 5))   # (the listing's edge band)
    g = a.frame("details")
    yes(g and g[0] == 0 and g[2] < a.w and a.frame("main"), f"not docked: {g}")
    a.click(*a.button("main", "close"))    # its parts close with their window (redesign phase 2): its ✕ (its name
                                            # is cut short at 80 columns, the details beside it)
    same(a.frame("details"), None, "closed")
    a.key("enter")                          # zoom again: the split it had
    g = a.frame("details")
    yes(g and g[0] == 0 and g[2] < a.w and a.frame("main"), f"not as it was: {g}")


@check(keys=("enter",))
def zoom_search_filters_and_clears(a):
    a.key("/", "5", "9", "enter")
    yes("1 of" in a.text() or "of 61" in a.text(), "the search")
    a.key("esc")
    yes(a.frame("details"), "Esc clears it, and stays")
    a.key("esc")
    yes(a.frame(A1), "Esc again goes back")


# ---------- process windows (redesign phase 2) ----------
def window_title(a, name):
    """A cell of a window's name on its own title line (App.window: the line with its buttons), not a pane's label."""
    w = a.window(name)
    yes(w, f"no window {name}")
    at = a.find(name, w[1], w[1] + 1)
    return at[0] + 1, w[1]


def maximized(a, name):
    """A process window over the whole workspace: its title line (its process's name, its - ❐ ✕) on the workspace's
    top row, from the frame's left side to its right."""
    w = a.window(name)
    return bool(w) and (w[0], w[1], w[0] + w[2]) == (0, ws_top(a), a.w)


@check(keys=("enter",))
def process_window_opens_maximized_and_esc_goes_back(a):
    yes(maximized(a, MAIN), f"Enter did not open its window maximized: {a.window(MAIN)}")
    yes(not a.frame(A1), "the grid shows through it")
    yes(a.line(a.h - 3).count("main se") == 2, "no window-list entry of its own")   # the box's, and the window's
    a.key("esc")
    yes(a.frame(A1) and not a.window(MAIN), "Esc did not close it (zoom opened it)")


@check(keys=("enter",))
def process_window_restore_button_then_title_drag_moves_it(a):
    # ❐ makes it a normal window (Q1: "Normal window"), which moves by its title like any other
    a.click(*a.button(MAIN, "max"))
    w = a.window(MAIN)
    yes(w and w[2] < a.w and "prompt of session 0" in a.line(ws_top(a)), f"❐ did not make it a normal window: {w}")
    x, y = window_title(a, MAIN)
    a.drag((x, y), (x - 2, y + 1), (x - 4, y + 2))
    v = a.window(MAIN)
    yes(v and (v[0], v[1], v[2], v[3]) == (w[0] - 4, w[1] + 2, w[2], w[3]), f"its title did not move it: {w} -> {v}")
    a.key("z")
    yes(maximized(a, MAIN), "z did not maximize it")
    a.key("z")
    same(a.window(MAIN), v, "z again did not put it back")
    a.key("esc")
    yes(not a.window(MAIN), "Esc did not close the normal window")


@check(keys=("enter",))
def two_process_windows_side_by_side(a):
    a.click(*a.button(MAIN, "max"))                 # a normal window, then the keys back to the session's window
    a.click(*listed(a, A1[:7]))                     # (its box's entry in the window list: a1 selected, with the keys)
    a.key("enter")
    yes(maximized(a, A1[:7]), "Enter on a1 did not open its window maximized")
    a.key("W", "v", "esc")                         # the windows in columns (their names cut short at 80 columns)
    m, n = a.window(MAIN[:7]), a.window(A1[:7])
    yes(m and n, f"not both on screen: {m} {n}")
    yes(m[0] + m[2] <= n[0] + 1 or n[0] + n[2] <= m[0] + 1, f"not side by side: {m} {n}")


@check(keys=("enter",))
def process_window_docks_into_the_session_window(a):
    a.click(*a.button(MAIN, "max"))
    a.key("W", "d", "esc")                          # into the window that had the keys before: the session's
    # (its name cut short at 80 columns beside the group's - □ ✕: "main sessi…")
    yes(a.until(lambda: docked_right(a, MAIN[:7]) and a.frame("details") and a.frame(A1), 3),
        "it did not dock into the session's window (beside the grid, on its title line)")
    yes("prompt of session 0" in a.line(ws_top(a)), "one title line: the session's")
    yes(re.search(BUTTONS + "  " + ("x" if a.icons == "ascii" else "✕"), a.line(ws_top(a))),   # (window contract D6)
        "no ✕ on the group's line: it closes the member with the keys")


@check(keys=("enter",))
def q_closes_a_process_window_only(a):
    a.send("q")
    yes(a.p.poll() is None, "q quit from a process window")
    yes(a.frame(A1) and not a.window(MAIN), "q did not close it")
    a.send("q", False)
    yes(a.ended(8), "q in the session's window did not quit")


# ---------- the dialogs ----------
DIALOGS = {"settings": ("o", " settings "), "info": ("i", " info "), "sessions": ("s", " sessions "), "waits": ("w", " waiting on you"),
           "history": ("H", " history "), "overview": ("m", " live sessions"), "help": ("?", " help "), "viewer": ("e", f"{'0' * 8}-"),
           "layouts": ("L", " saved layouts "), "keysets": ("K", " keysets ")}


def opens(a, name):
    key, what = DIALOGS[name]
    a.top = ws_top(a)
    a.key(key)
    f = a.frame(what)
    yes(f, f"{name} did not open")
    return what, f


def ws_top(a):
    """The workspace's first row: the session window's title line, where its left line starts (a header row may sit above
    it on this machine)."""
    return next((y for y in range(2, a.h - 3) if set("ES") <= set(a.arms(0, y))), a.top)


def centered(a, f, name):
    x, y, w, h = f
    ws0, ws1 = a.top, a.h - 3    # the workspace: down to the window list
    yes(abs(x - (a.w - x - w)) <= 1, f"{name} is not centered: {f}")
    yes(abs((y - ws0) - (ws1 - y - h)) <= 2, f"{name} is not centered: {f}")


def dialog_checks(name):
    key, what = DIALOGS[name]

    @check()
    def opens_centered(a):
        centered(a, opens(a, name)[1], name)

    @check()
    def closes(a):
        for how in ("esc", "q", key):
            opens(a, name)
            a.key(how)
            same(a.frame(what), None, f"{how} closes {name}")
        opens(a, name)
        a.click(*a.button(what, "close"))
        same(a.frame(what), None, "its close mark")
        yes(a.p.poll() is None and a.frame(MAIN), "back on the grid")

    @check()
    def an_outside_click_leaves_it_open(a):
        # (window contract D2: the window clicked takes the keys; the dialog stays until Esc, its ✕ or its key)
        _, f = opens(a, name)
        spot = next(((x, y) for y in range(3, a.h - 2) for x in (1, a.w - 2) if not (f[0] <= x < f[0] + f[2] and f[1] <= y < f[1] + f[3])), None)
        if spot is None:
            return
        a.click(*spot)
        yes(a.p.poll() is None, f"a click outside {name} ended the app")
        yes(a.until(lambda: a.find(what), 1), f"a click outside {name} closed it")

    @check()
    def moves_and_docks_like_any_window(a):
        # (superseding the earlier never docked): dragged to
        # an edge it docks there, with the fill offer; to the top it maximizes; onto a window's title it stacks;
        # Ctrl+arrows dock it. The window layout of the desk is never saved.
        _, f = opens(a, name)
        x, y = f[0] + 4, f[1]
        a.drag((x, y), (x + 1, y + 1), (0, a.h // 2))
        g = a.frame(what)
        yes(g and g[:2] == (0, a.top) and g[2] <= a.w // 2 + 1, f"{name} docked at the left edge: {g}")
        yes(a.find("Fill with"), "the fill offer")
        a.drag((g[0] + 4, g[1]), (g[0] + 5, g[1] + 1), (a.w // 2, 3), (a.w // 2, 0))
        g = a.frame(what)
        yes(g and g[:3] == (0, a.top, a.w), f"{name} maximized at the top: {g}")
        a.key("ctrl_down")
        same((a.frame(what) or (0, 0, 0, 0))[2:], f[2:], f"Ctrl+down: {name} floats again at its own size")
        a.key("ctrl_right")                        # (at the right: the session's window keeps the origin, which its
        g = a.frame(what)                          # layout assumes until the windows' drawing takes a rect)
        yes(g and g[0] >= a.w // 2 - 1 and g[0] + g[2] == a.w, f"Ctrl+right docked {name} at the right edge: {g}")
        a.click(g[0] + 4, g[1])                    # a click on its own title: the fill offer goes, the session shows
        a.drag((g[0] + 4, g[1]), (g[0] + 4, g[1] + 2), title(a, MAIN))
        g = a.frame(what)
        yes(g and not a.frame(A1), f"{name} stacked onto the session's window, its tab in front: {g}")
        a.key("ctrl_left")
        g = a.frame(what)
        yes(g and g[:2] == (0, a.top) and g[2] <= a.w // 2 + 1, f"Ctrl+left docked the stack at the left edge: {g}")
        a.key("esc")                               # docked (a stack at an edge): Esc gives the keys back (plan 7)
        yes(a.frame(what), "Esc closed it docked")
        a.key(key)                                 # its own key closes it
        same(a.frame(what), None, f"{key} closes it")
        same(a.saved().get("grid", {}), {}, "saved")
        yes(a.frame(MAIN) and a.frame(A1), "the windows behind")

    @check()
    def resizes_and_closing_forgets(a):
        _, f = opens(a, name)
        x, y = f[0] + f[2] - 1, f[1] + f[3] - 1
        # a pointer on the area's second row opens the layouts bar over a title there, as for any window (owner
        # "Dialogs should act like all windows do"), and the next three rows are the session window's top
        # dock band (plan 4.8): a dialog starting at the top (settings) moves four rows down to pass both, so it
        # is made four rows shorter first (a window is kept inside the area); the others, two
        n = 4 if f[1] <= a.top + 1 else 2
        a.drag((x, y), (x - 3, y - n // 2), (x - 6, y - n))
        g = a.frame(what)
        same(g, (f[0], f[1], f[2] - 6, f[3] - n), "its size")
        a.drag((g[0] + 4, g[1]), (g[0] + 6, g[1] + n), drop=False)
        same((a.frame(what) or (0, 0))[:2], (g[0] + 2, g[1] + n), "it follows the pointer")
        a.key("esc")
        same(a.frame(what), g, "Esc takes the drag back")
        a.release(g[0] + 6, g[1] + n)
        a.key("esc")
        same(a.frame(what), None, "closed")
        same(opens(a, name)[1], f, "opened again")

    @check()
    def moved_stays_open(a):
        _, f = opens(a, name)
        a.click(f[0] + 4, f[1])
        yes(a.frame(what), "a click on its own title closes it")

    for g in (opens_centered, closes, an_outside_click_leaves_it_open, moves_and_docks_like_any_window, resizes_and_closing_forgets,
              moved_stays_open):
        i = next(k for k, c in enumerate(CHECKS) if c[3] is g)
        CHECKS[i] = (f"dialog_{name}_{g.__name__}", *CHECKS[i][1:])


for _name in DIALOGS:
    dialog_checks(_name)


@check()
def dialogs_side_by_side(a):
    _, f = opens(a, "settings")
    # moved, straight past the area's first rows: a pointer passing through them opens the layouts bar, as it does for
    # every window, and this check is about two floating ones
    a.drag((f[0] + 4, f[1]), (f[0] + 6, f[1] + 3))
    a.key("?")
    yes(a.frame(" help "), "help over settings")
    a.key("esc")
    yes(a.frame(" settings ") and not a.frame(" help "), "Esc closes the one in front")
    a.key("esc")
    same(a.frame(" settings "), None, "Esc")


# A window dragged to the screen's edge and let go off it (a bug the owner reported on a frozen copy: the
# docking preview stayed up, and clicks and drags did nothing after it). The terminal reports that release past the
# edge: at 0 past the top or left, beyond the size past the right or bottom. It lands where the preview said, and the
# next drag and click work.
def let_go_off(a, edge):
    top = ws_top(a)
    what, f = opens(a, "waits")
    x, y = f[0] + 4, f[1]
    to, off = {"left": ((0, a.h // 2), (-1, a.h // 2)), "top": ((a.w // 2, top), (a.w // 2, -1)),
               "right": ((a.w - 1, a.h // 2), (a.w + 9, a.h // 2)), "bottom": ((a.w // 2, a.h - 1), (a.w // 2, a.h + 9))}[edge]
    a.drag((x, y), (x + 1, y + 1), (to[0], (y + to[1]) // 2), to, drop=False)
    yes(a.icons == "ascii" or a.find("╍╍"), "no preview while it is held")
    a.release(*off)
    if a.find("Fill with"):
        a.key("esc")                                # (the fill offer after an edge dock: not a drag)
    yes(not a.find("Fill with"), "the fill offer stays")
    yes(a.icons == "ascii" or not a.find("╍╍"), "the drag's preview is still up")
    at = a.find(what)
    yes(at, f"{what} is gone")
    tx, ty = at
    s = a.line(ty).rstrip()
    if edge == "left":
        yes(ty == top and s[0] in TOP_LEFT and tx < a.w // 2, f"docked at the left edge: {at}")
    elif edge == "right":
        yes(ty == top and s[-1] in "┐╮╗┓┤┫╣+" and tx >= a.w // 2 - 2, f"docked at the right edge: {at}")
    elif edge == "top":
        same(a.frame(what)[:3], (0, top, a.w), "maximized at the top")
    else:                                           # the preview was the session window's bottom band: docked there
        yes(ty > f[1] and s[0] in "├+", f"docked into the session's window at the bottom: {at}")
    a.drag((tx + 2, ty), (tx + 4, ty + 2), (a.w // 3, a.h // 3), (a.w // 3 + 1, a.h // 3 + 1))
    h = a.frame(what)
    yes(h and h[1] > top, f"the next drag does not float it: {at} then {h}")
    spot = next(((x, y) for y in range(top + 1, a.h - 3) for x in (1, a.w - 2) if not (h[0] <= x < h[0] + h[2] and h[1] <= y < h[1] + h[3])), None)
    if spot is not None:
        a.click(*spot)
        yes(a.find(what), "a click outside it after that closed it (window contract D2: it stays)")


for _edge in ("left", "top", "right", "bottom"):
    check()(lambda a, _edge=_edge: let_go_off(a, _edge))
    CHECKS[-1] = (f"a_window_let_go_past_the_{_edge}_edge_lands_there", *CHECKS[-1][1:])


@check()
def a_drag_never_let_go_ends_at_the_next_press(a):
    # the release never came (let go outside the terminal window): the next press takes the drag back and acts as a
    # fresh press, here on the menu bar
    what, f = opens(a, "waits")
    a.drag((f[0] + 4, f[1]), (f[0] + 5, f[1] + 1), (0, a.h // 2), drop=False)
    yes(a.frame(what) != f, "it follows the pointer")
    a.click(*menu_title(a, "View"))
    yes(opened(a), "the press does not open the menu")
    a.key("esc")
    yes(not opened(a), "Esc closes the menu")
    same(a.frame(what), f, "the drag taken back")
    a.drag((f[0] + 4, f[1]), (f[0] + 4, f[1] + 2), (f[0] + 4, f[1] + 3))
    same(a.frame(what), (f[0], f[1] + 3, *f[2:]), "the next drag")


# The owner's VS Code terminal (captured): a drag let go past the right edge, over another
# panel, sends no release, and after it only presses come, with no release and no motion. Each press is a whole click
# (test_lost_release); the captures' own bytes are replayed too.
@check()
def presses_alone_after_a_release_lost_past_the_right_edge(a):
    what, f = opens(a, "waits")
    a.drag((f[0] + 4, f[1]), (f[0] + 5, f[1] + 1), (a.w - 1, a.h // 2), drop=False)   # to the last column, never let go
    a.press(*menu_title(a, "View"))
    yes(opened(a), "a press alone does not open the menu")
    a.key("esc")
    yes(a.icons == "ascii" or not a.find("╍╍"), "the drag's preview is still up")
    same(a.frame(what), f, "the drag taken back")
    a.press(*menu_title(a, "View"))
    yes(opened(a), "a second press alone does not open the menu")
    a.key("esc")
    from test_lost_release import captured
    for name in ("mouse-capture.log", "mouse-capture-reset.log"):
        raw, _w, _h = captured(name)
        os.write(a.fd, raw)
        a.settle()
        yes(a.p.poll() is None, f"{name}: it quit")
        a.key("esc", "esc")
        yes(a.icons == "ascii" or not a.find("╍╍"), f"{name}: a preview is left up")
        a.press(*menu_title(a, "View"))
        yes(opened(a), f"{name}: after it, a press alone does not open the menu")
        a.key("esc")


# Meanwhile drags pick up and drop: the app asks for every motion, which VS Code still reports with
# no button (their capture); a press on a title picks the window up, it follows, and the next press drops it.
@check()
def a_title_picked_up_after_a_lost_release_follows_and_drops(a):
    what, f = opens(a, "waits")
    a.drag((f[0] + 4, f[1]), (f[0] + 5, f[1]), (a.w - 1, f[1]), drop=False)   # to the last column, never let go
    a.press(f[0] + 4, f[1] + 2)                          # inside it: the drag taken back, whole clicks from here
    same(a.frame(what), f, "the drag taken back")
    yes("\x1b[?1003h" in a.raw, "every motion was not asked for")
    yes("\x1b[?1004l" in a.raw, "the terminal was not handed back and taken again (what a restart does)")
    a.press(f[0] + 4, f[1])                              # its title: picked up
    for dy in (1, 2, 3):                                 # (up: it is as wide as the screen allows)
        a.report(f[0] + 4, f[1] - dy, 35)               # motion with no button
    yes(a.frame(what) != f, "it does not follow the pointer")
    a.press(f[0] + 4, f[1] - 3)                          # the next press drops it there
    same(a.frame(what), (f[0], f[1] - 3, *f[2:]), "dropped where the press was")
    a.press(f[0] + 4, f[1] - 1)                          # and the press after that is a click: it stays
    same(a.frame(what), (f[0], f[1] - 3, *f[2:]), "a click after the drop moved it")


@check()
def settings_rows_click_and_step(a):
    opens(a, "settings")
    at = a.find("Sort")
    a.click(*at)
    yes(mark(a) in a.line(at[1]), "a click selects the row")
    was = a.line(at[1])
    j = a.line(at[1]).index(">" if a.icons == "ascii" else "›")
    a.click(a.column(at[1], j), at[1])
    yes(a.line(at[1]) != was, "a click on › steps the value")


@check()
def settings_keys_wheel_and_bar(a):
    opens(a, "settings")
    was = body(a, " settings ")
    a.key("down")
    yes(body(a, " settings ") != was, "down")
    a.wheel(*inside(a, " settings ", 10, 4), n=2)
    scrolls(a, " settings ")


@check()
def settings_search(a):
    opens(a, "settings")
    a.key("/", "t", "h", "e", "m", "e", "enter")
    yes(a.find("Theme") and not a.find("Sort  "), "the search")
    a.key("esc")
    yes(a.frame(" settings "), "Esc clears it first")


@check()
def help_headings_wheel_and_bar(a):
    opens(a, "help")
    scrolls(a, " help ")


@check()
def help_every_line_in_a_small_window(a):
    """Help in a window that shows two lines of it: the wheel, the keys and the bar all reach its first line (the hooks
    line, over the first key row), and the view they leave stays on the next frames. Before, a view with no key row in
    it sprang back to the cursor on the next frame."""
    what = " help "
    opens(a, "help")
    a.resize(a.w, 12)
    yes(a.frame(what), "help is not shown on 12 rows")
    shows_top = lambda: any("Attention hooks" in r for r in body(a, what))
    x, y = inside(a, what, 10, 1)
    a.wheel(x, y, n=4)
    yes(not shows_top(), "the wheel down")
    a.wheel(x, y, down=False, n=12)
    a.settle()                                       # another frame: the view stays
    yes(shows_top(), "the wheel up does not reach the first line")
    a.key("end")
    yes(not shows_top(), "End")
    a.key("home", "home")                            # the first row, then on past it
    a.settle()
    yes(shows_top(), "Home does not reach the first line")
    a.key("end")
    bx, rows, at = bar(a, what)
    a.drag((bx, at[0]), (bx, rows[0] - 3))
    a.settle()
    yes(shows_top(), "the bar does not reach the first line")


@check()
def history_click_selects_and_enter_opens_its_process(a):
    opens(a, "history")
    at = a.find("a1", *(lambda f: (f[1] + 1, f[1] + f[3] - 1))(a.frame(" history ")))
    yes(at, "no row of a1")
    a.click(*at)
    yes(a.frame(" history "), "a click closed it")
    yes(not maximized(a, A1[:7]), "a click opened the process")
    a.key("enter")
    yes(a.until(lambda: maximized(a, A1[:7]), 2), "Enter on the row did not open a1's window")


@check()
def the_window_lists_count_opens_the_window_menu(a):
    a.key("o")
    a.resize(60, 24)                                # no room in the list for every box and settings
    a.click(*listed(a, MAIN[:7]))                   # (the keys on a box: settings behind them)
    at = re.search(r"\+\d+ ", a.line(a.h - 3))
    yes(at, f"nothing cut off the window list: {a.line(a.h - 3)}")
    a.click(a.column(a.h - 3, at.start()) + 1, a.h - 3)
    yes("Restore all" in re.sub(r"\[(\w)\]", r"\1", a.text()) and a.find(A3), "it did not open the Window menu on its list of every window")
    at = a.find("settings", 3, last=True)
    a.click(*at)
    yes(a.until(lambda: "Esc" in menu(a) and a.frame(" settings "), 2), "its item did not bring settings to the front")


@check()
def sessions_click_selects_and_enter_chooses(a):
    # (converted by design: one click chose). The
    # double-click is test_mouse's: here the list's live session behind can hold the loop past DOUBLE_CLICK between
    # two presses
    opens(a, "sessions")
    i, other = next((i, at) for i in range(1, 12) if (at := a.find(f"0000{i:04}")))
    a.click(*other)
    yes(a.frame(" sessions "), "a click closed the list")
    a.key("enter")
    same(a.frame(" sessions "), None, "Enter on the row clicked chooses it")
    yes(a.until(lambda: f"session {i}" in a.line(0)), "the session is not shown")


@check()
def sessions_keys_preview_and_esc_goes_back(a):
    opens(a, "sessions")
    a.key("down")
    a.settle()
    a.key("esc")
    same(a.frame(" sessions "), None, "Esc")
    yes(a.until(lambda: a.frame(A1)), "not back on the session it opened on")


@check()
def sessions_bar(a):
    opens(a, "sessions")
    if a.h < 30:
        x, rows, at = bar(a, " sessions ")
        was = body(a, " sessions ")
        a.drag((x, at[0]), (x, rows[-1]))
        yes(body(a, " sessions ") != was, "the bar")


@check()
def history_keys_and_wheel(a):
    opens(a, "history")
    a.wheel(*inside(a, " history "), n=2)
    a.key("end", "home")
    yes(a.frame(" history "), "open")


@check()
def viewer_scrolls(a):
    what, f = opens(a, "viewer")
    was = body(a, what)
    a.wheel(*inside(a, what), down=False, n=2)
    yes(body(a, what) != was, "the wheel")
    a.key("end")
    same(body(a, what), was, "End")
    scrolls(a, what)


# ---------- the menu bar ----------
MENUS = ("File", "View", "Process", "Tools", "Window", "Help")


def opened(a):
    """Whether a menu is open: its box starts on the row under the bar."""
    return any(a.cell(x, 2) in "┐+" and a.cell(x, 3) in "│|" and a.cell(x - 1, 2) in "─-" and a.cell(x - 2, 2) in "─-" for x in range(8, a.w))


@check()
def menu_mouse_opens_and_chooses(a):
    was = a.text()
    for name in MENUS:
        a.click(*menu_title(a, name))
        yes(opened(a), f"{name} does not open")
        a.key("esc")
        a.key("esc")
        yes(not opened(a), f"Esc does not close {name}")
    same(a.frame(MAIN) is not None and a.text().splitlines()[:8] == was.splitlines()[:8], True, "the grid as it was")
    a.click(*menu_title(a, "View"))
    a.click(*item(a, "Process tree"))
    yes(pane(a, "process tree"), "View > Process tree")


@check()
def menu_press_drag_release(a):
    x, y = menu_title(a, "View")
    a.press(x, y)
    yes(opened(a), "the press does not open it")
    at = item(a, "Process tree")
    a.move(x, y + 1)
    a.move(*at)
    a.release(*at)
    yes(pane(a, "process tree") and not opened(a), "let go on Process tree")
    a.press(*menu_title(a, "View"))
    a.move(a.w // 2 + 10, a.h - 5)
    a.release(a.w // 2 + 10, a.h - 5)
    yes(pane(a, "process tree"), "let go outside chooses nothing")


@check()
def menu_f10_and_arrows(a):
    a.key("f10", "right", "down")
    yes(opened(a) and item(a, "Process tree"), "F10, right, down")
    a.key("left")
    yes(item(a, "Sessions…") if a.icons != "ascii" else item(a, "Sessions..."), "left")
    a.key("right", "enter")
    yes(pane(a, "process tree"), "Enter on Process tree")
    a.key("f10")
    a.key("f10")
    a.key("v")
    yes(a.frame(A1), "F10 twice leaves the keys to the view")


@check()
def menu_alt_letters(a):
    for c in "fvptwh":
        a.key(f"alt_{c}")
        yes(opened(a), f"Alt+{c}")
        a.key("esc", "esc")
        yes(not opened(a), "Esc")
    a.key("alt_v", "t")
    yes(pane(a, "process tree"), "Alt+V, T")


@check()
def menu_submenu(a):
    a.click(*menu_title(a, "View"))
    a.click(*item(a, "Theme"))
    yes(a.find("dracula"), "the themes")
    a.key("esc", "esc", "esc")
    yes(a.frame(MAIN), "closed")


@check()
def menu_click_outside_closes_it(a):
    a.click(*menu_title(a, "File"))
    a.click(a.w - 10, a.h - 6)
    yes(not opened(a) and a.frame(A1), "open, or the click acted")
    yes(not selected(a, A3), "the click selected what is under it")


@check()
def menu_over_a_dialog(a):
    opens(a, "settings")
    a.key("alt_h")
    yes(opened(a), "Alt+H over settings")
    a.key("esc")
    yes(a.frame(" settings ") and not opened(a), "Esc closes the menu only")


@check()
def menu_window_commands(a):
    # (on the session's window, alone too)
    was = a.frame(A1)
    a.key("alt_w")
    a.click(*item(a, "Cascade"))
    yes(a.frame(A1) != was, "Cascade")
    a.key("alt_w")
    a.click(*item(a, "Reset"))
    same(a.frame(A1), was, "Reset")
    a.click(*title(a, A1))
    a.key("alt_w")
    a.click(*item(a, "Close"))
    same(a.frame(A1), None, "Close: the box with the keys (the session's window stays)")
    yes(a.frame(MAIN), "Close: the session's window stays")
    a.key("alt_w")
    a.click(*item(a, "Undo"))
    same(a.frame(A1), was, "Undo: the box closed is back")
    a.key("alt_w")
    a.click(*item(a, "Minimize"))
    same(a.frame(MAIN), None, "Minimize")
    a.key("alt_w")
    a.click(*item(a, "Undo"))
    yes(a.frame(MAIN), "Undo")


# ---------- buttons: held, left, let go ----------
def holds(a, at, acted, acts=True):
    """A button: nothing on the press but its look; dragged off and let go, or Esc, nothing; a click acts."""
    x, y = at
    look = lit(a, x, y)
    a.press(x, y)
    yes(not acted(), "it acts on the press")
    yes(lit(a, x, y) != look, "no pressed look")
    a.move(x - 8, y - 1 if y > 2 else y + 5)
    yes(lit(a, x, y) == look, "still pressed with the pointer off it")
    a.move(x, y)
    yes(lit(a, x, y) != look, "not pressed again with the pointer back on it")
    a.move(x - 8, y - 1 if y > 2 else y + 5)
    a.release(x - 8, y - 1 if y > 2 else y + 5)
    yes(not acted() and lit(a, x, y) == look, "let go off it, it acts")
    a.press(x, y)
    a.key("esc")
    yes(not acted() and lit(a, x, y) == look, "Esc while it is held")
    a.release(x, y)
    yes(not acted(), "the release after Esc acts")
    if acts:
        a.click(x, y)
        yes(acted(), "a click does not act")


@check()
def button_frame_x(a):
    holds(a, frame_button(a, 2), lambda: a.p.poll() is not None, acts=False)
    a.click(*frame_button(a, 2))
    yes(a.ended(), "a click does not quit")


@check()
def button_quit_hint(a):
    holds(a, hint(a, "q quit"), lambda: a.p.poll() is not None, acts=False)
    a.click(*hint(a, "q quit"))
    yes(a.ended(), "a click does not quit")


@check()
def button_info_hint(a):
    holds(a, hint(a, "i info"), lambda: a.frame(" info ") is not None)


@check()
def button_frame_minimize_all(a):
    holds(a, frame_button(a, 0), lambda: a.frame(A1) is None)


# A pane has no - + X: its entry in the window list is its button (a click on the one with the keys
# collapses it), and undocked into a window of its own (W u) it has the window's - + X.
@check()
def button_pane_collapse(a):
    was = a.frame(A1)
    a.click(*title(a, A1))
    holds(a, listed(a, A1), lambda: a.frame(A1) != was)
    yes(collapsed(a, A1), "the entry with the keys does not collapse it")


@check()
def a_click_inside_a_back_window_only_brings_it_forward(a):
    # (the repro: grid, Tab, W u, Tab, W u, W c, a click on a part window's content opened its process window
    # maximized); "A window without focus on click should just bring it to the foreground."
    a.key("tab")
    a.key("W", "u", "esc")
    a.key("tab")
    a.key("W", "u", "esc")
    a.key("W", "c", "esc")
    front, mid = a.window(MAIN[:8]), a.window(A1[:8])   # cascaded: the session's window, a1's, main's in front
    yes(front and mid and mid[0] < front[0] and mid[1] < front[1], f"not cascaded: {mid} {front}")
    nothing = lambda: a.frame("details") is None and not any(maximized(a, n[:8]) for n in (MAIN, A1, A2))
    corner = a.cell(front[0], front[1])
    a.click(mid[0] + 6, mid[1] + 1)                   # a1's line above main's window
    yes(nothing(), "a click on a back window's content opened a process window")
    yes(a.cell(front[0], front[1]) != corner, "the window clicked did not come forward")
    time.sleep(.5)
    corner = a.cell(mid[0], mid[1])
    y = next((y for y in range(mid[1] + 1, mid[1] + mid[3]) if a.cell(mid[0] - 1, y).strip()
              and a.cell(mid[0] - 1, y) not in "│|"), None)
    yes(y, "no content of the session's window in sight")
    a.click(mid[0] - 1, y)                            # the session's window's content, left of the part windows
    yes(nothing(), "a click on the session's window opened a process window")
    yes(a.cell(mid[0], mid[1]) != corner, "the session's window did not come forward")


@check("tree")
def v_in_a_part_window_leaves_the_tree_alone(a):
    # (the
    # repro: the tree on, a box pulled out into a window of its own, v there hid the session's tree)
    a.key("tab")
    a.key("W", "u", "esc")
    wl = re.split("[│|]", a.line(a.h - 3).strip(" │|"), maxsplit=1)   # the window list: the panes, then after │ the windows
    yes(len(wl) == 2 and MAIN[:7] in wl[1], f"Tab, W u did not pull main's box out into a window: {a.line(a.h - 3)!r}")
    yes(pane(a, "process tree"), "no tree to begin with")
    row = menu(a)
    yes(" v " not in f" {row} " and "f active" not in row, f"the part window's keys row has the session's keys: {row!r}")
    a.key("v")
    yes(pane(a, "process tree"), "v in a part window hid the session's tree")
    a.key("f")
    same(menu(a), row, "f in a part window changed something")


@check()
def button_pane_maximize(a):
    a.click(*title(a, A1))
    a.key("W", "u", "esc")
    was = a.window(A1[:8])
    yes(was, "W u does not undock the box as a window")
    holds(a, a.button(A1[:8], "max"), lambda: a.window(A1[:8]) != was)


@check()
def button_pane_close(a):
    a.click(*title(a, A1))
    a.key("W", "u", "esc")
    yes(a.window(A1[:8]), "W u does not undock the box as a window")
    holds(a, a.button(A1[:8], "close"), lambda: a.window(A1[:8]) is None)
    same(a.frame(A1), None, "its window's X sends the box home closed")
    a.click(*listed(a, A1))
    yes(a.frame(A1), "the window list does not bring it back")


@check()
def button_window_list(a):
    holds(a, listed(a, A1), lambda: selected(a, A1), acts=False)


@check()
def button_dialog_close(a):
    opens(a, "settings")
    holds(a, a.button(" settings ", "close"), lambda: a.frame(" settings ") is None)


@check()
def button_dialog_maximize(a):
    _, f = opens(a, "settings")
    holds(a, a.button(" settings ", "max"), lambda: a.frame(" settings ") != f)


@check(keys=("enter",))
def button_zoom_close_goes_back(a):
    # zoom is a process window (redesign phase 2): its ✕ is a button like any window's (zoom had none until then: its
    # name on the title line went back, on the release over it)
    holds(a, a.button(MAIN, "close"), lambda: a.frame(A1) is not None and not zoomed(a, MAIN))


# ---------- shared lines, docking and tearing off (step 1 of the windows plan) ----------
STEP = {"N": (0, -1, "S"), "E": (1, 0, "W"), "S": (0, 1, "N"), "W": (-1, 0, "E")}


def borders(a):
    """Every cell on the border of a box on the screen."""
    on = set()
    for x, y, w, h in boxes(a):
        on |= {(k, r) for k in range(x, x + w) for r in (y, y + h - 1)} | {(k, r) for k in (x, x + w - 1) for r in range(y, y + h)}
    return on


def misjoined(a):
    """Border cells whose glyph does not meet its neighbor's on a border: where a line runs into another, that one must
    be a junction (├ ┬ ┼ …), and a junction's arm must meet a line. Text on a crossing stays text (skipped), and so does
    ASCII's +, which says nothing about its arms."""
    on, bad = borders(a), []
    for x, y in on:
        c = a.cell(x, y)
        if c not in ARMS:
            continue
        for way, (dx, dy, back) in STEP.items():
            n = a.cell(x + dx, y + dy) if (x + dx, y + dy) in on else ""
            if n in ARMS and (way in ARMS[c]) != (back in ARMS[n]):
                bad.append((x, y, c + way + n))
    return sorted(bad)


def double_lines(a):
    """Two boxes side by side or one above the other with two lines between them instead of one."""
    bs, bad = boxes(a), []
    for x, y, w, h in bs:
        for x2, y2, w2, h2 in bs:
            if x2 == x + w and min(y + h, y2 + h2) - max(y, y2) > 2 or y2 == y + h and min(x + w, x2 + w2) - max(x, x2) > 2:
                bad.append(((x, y, w, h), (x2, y2, w2, h2)))
    return bad


def one_line(a, what):
    """Every line where it meets another is joined, and no two run side by side."""
    same(misjoined(a), [], f"{what}: lines that do not join")
    same(double_lines(a), [], f"{what}: two lines where one is shared")


def frosted(a):
    """The frost a drag shows where a drop lands (none to read in ASCII: true there)."""
    return a.icons == "ascii" or bool(a.find("░"))


def theme(a):
    """The theme's name, on the status line."""
    return next((t for t in d.THEMES if f" {t} " in a.line(a.h - 1)), None)


def again(a):
    """Quit with q and start again on the same files with what it saved."""
    a.send("q", False)
    yes(a.ended(8), "q does not quit")
    got = json.loads(a.prefs.read_text())
    return App(a.disk, a.w, a.h, **{k: v for k, v in got.items() if k in ("tree_sidebar", "theme", "icons", "windows")})


def docked_right(a, what):
    """A window docked into the session's window at its right: its top left is the junction (┬) on the title line it
    shares, its right line is the frame's right edge."""
    f = a.frame(what)
    return f is not None and f[1] == ws_top(a) and f[0] + f[2] == a.w and "S" in a.arms(f[0], f[1]) and \
        set("EW") <= set(a.arms(f[0], f[1]))


@check("tree")
def one_line_between_the_sidebar_and_the_boxes(a):
    t, m = pane(a, "process tree"), pane(a, MAIN)
    same(m[0], t[0] + t[2] - 1, "the boxes start on the sidebar's right line")
    same(a.arms(t[0] + t[2] - 1, t[1]), "ESW", "its line where it meets the title line (┬)")
    r = next((r for r in range(t[1] + 2, t[1] + t[3] - 1) if a.arms(t[0] + t[2] - 1, r) == "NS"), None)
    yes(r, "one line between the sidebar and the boxes (NS somewhere on it)")
    one_line(a, "sidebar")


@check()
def junctions_where_lines_meet(a):
    one_line(a, "grid")
    m = pane(a, MAIN)
    if pane(a, A1)[0] == m[0] + m[2] - 1:              # 2x2: a crossing where four meet
        same(a.arms(m[0] + m[2] - 1, m[1] + m[3] - 1), "NESW", "the crossing (┼)")
    a.key("v")
    one_line(a, "tree")
    a.key("enter")
    one_line(a, "zoom")


@check()
def junctions_in_every_theme(a):
    # the pty's looks are phosphor and mono only: every other theme's box (DOUBLE in dos, HEAVY in contrast, ROUNDED in
    # terminal) is read here, cycling t once round, at the size the check runs
    seen = []
    for _ in d.THEMES:
        seen.append(theme(a))
        one_line(a, seen[-1])
        a.key("t")
    yes({"terminal", "contrast", "dos", "mono", "phosphor"} <= set(seen), f"themes seen: {seen}")


@check("tree")
def small_terminals_keep_one_line(a):
    for w, h in ((60, 20), (40, 12)):
        a.resize(w, h)
        yes(a.until(lambda: "prompt of" in a.line(ws_top(a))), f"{w}x{h}: the title line lost the session's title")
        one_line(a, f"{w}x{h}")
        yes(bool(pane(a, "process tree")) == (w >= 47), f"{w}x{h}: the sidebar shows from 47 columns")


@check()
def title_line_carries_the_session_title(a):
    # one title line on the session's window, with the session's title and its - + (no X: it quits from the frame)
    y = ws_top(a)
    yes("prompt of session 0" in a.line(y), "grid: the session's title")
    yes(a.button("prompt of", "max") and not a.line(y).rstrip(" │|").endswith(("✕ ─┐", "x -+")), "grid: - + and no X")
    yes(pane(a, MAIN)[1] == y + 1, "grid: the boxes hang one row under it")
    a.key("v")
    yes("prompt of" in a.line(y), "sidebar: the session's title (cut where the sidebar's line meets it)")
    same(pane(a, "process tree")[1], y, "sidebar: on the title line")


def tear(a, to):
    """The details' name dragged to `to` and held."""
    x, y = title(a, "details")
    a.drag((x, y), (x + 3, y + 3), to, drop=False)


@check(args=("--gh", "o/r"))
def deploys_torn_off_stays_in_its_window(a):
    # (torn off, it vanished, window and box, until W r)
    for _ in range(4):                                 # (the last pane: on a later page on a small screen)
        if pane(a, "deploys"):
            break
        a.key("n")
    f = pane(a, "deploys")
    yes(f, "no deploys box")
    x, y = title(a, "deploys")
    to = (a.w // 2, a.h // 2)
    a.drag((x, y), (x + 3, y + 3), to)
    a.until(lambda: a.frame("deploys") not in (None, f))
    g = a.frame("deploys")
    yes(g and g != f, f"torn off, it is not in a window of its own: {g}")


@check()
def dialog_title_drag_onto_the_sessions_right_edge_docks_with_a_preview(a):
    _, f = opens(a, "settings")
    x, y = f[0] + 4, f[1]
    band = (a.w - 4, a.h // 2)
    a.drag((x, y), (x + 2, y + 2), band, drop=False)
    yes(frosted(a), "no frost while it is held")
    a.release(*band)
    yes(docked_right(a, " settings "), f"not docked: {a.frame(' settings ')}")
    one_line(a, "settings docked")


def dock_help(a):
    a.key("?", "W", "d", "esc")
    yes(docked_right(a, " help "), f"W d did not dock help: {a.frame(' help ')}")


@check()
def docked_help_stays_on_a_click_outside(a):
    dock_help(a)
    a.click(*title(a, A1))
    yes(selected(a, A1), "the click selects")
    yes(docked_right(a, " help "), "a click outside closed it docked")
    a.key("?")                                         # (its key brings it forward, then closes it)
    yes(docked_right(a, " help ") and "Esc back" in menu(a), "its key gives it the keys back")
    a.key("?")
    same(a.frame(" help "), None, "its own key closes it")


@check()
def docked_help_survives_a_restart(a):
    dock_help(a)
    yes(a.saved().get("group", {}).get("dialogs") == ["help"], f"not saved: {a.saved()}")
    a.key("esc")                                       # (the keys back to the session's window: q quits there)
    b = again(a)
    try:
        yes(docked_right(b, " help "), f"not docked after a restart: {b.frame(' help ')}")
        yes("? help" in menu(b), "the session's window does not have the keys")
        one_line(b, "after a restart")
    finally:
        b.close()


# ---------- a restart on a prefs.json an older version saved (redesign phase 4: one saved layout, no view's) ----------
# The boxes arranged in a column (A1 the tallest) and A3 closed, the sidebar widened to two fifths, the split a process
# window opens with moved (its listing a third, wide and narrow), help docked; in the shapes of the phase 4 design's S2
# (floating windows, before the panes: only "closed" is read), S3 (three views), S5 (+ the sidebar and docked dialogs)
# and S8 (the whole file before the sidebar: a top-level "view"). Each tree and "view" is dropped on load.
MAIN_ID = "main"   # (main's box: its pane's name)
_BOXES = {"closed": [A3], "panes": {"closed": [], "collapsed": [], "max": None, "panes": [MAIN_ID, A1, A2, A3],
                                    "trees": {"all": {"col": [{"pane": MAIN_ID, "w": 1.0}, {"pane": A1, "w": 2.0},
                                                              {"pane": A2, "w": 1.0}], "w": 1.0}}}}
_SPLIT = {"col": [{"pane": "zoom:list", "w": 1.0}, {"pane": "zoom:detail", "w": 2.0}], "w": 1.0}
_ZOOM = {"panes": {"closed": [], "collapsed": [], "max": None, "panes": ["zoom:detail", "zoom:list"],
                   "trees": {"wide": _SPLIT, "narrow": _SPLIT}}}
_SIDE = {"panes": {"closed": [], "collapsed": [], "max": None, "panes": ["boxes", "tree"],
                   "trees": {"all": {"row": [{"pane": "tree", "w": 2.0}, {"pane": "boxes", "w": 3.0}], "w": 1.0}}}}
_GROUP = {"dialogs": ["help"], "panes": {"closed": [], "collapsed": [], "max": None, "panes": ["help", "session"],
                                         "trees": {"g": {"row": [{"pane": "session", "w": 2.0}, {"pane": "help", "w": 1.0}],
                                                         "w": 1.0}}}}
_TREE = {"panes": {"closed": [], "collapsed": [], "max": None, "panes": ["tree", "tree:box", "tree:text"],
                   "trees": {"wide": {"row": [{"pane": "tree", "w": 1.0}, {"pane": "tree:box", "w": 2.0}], "w": 1.0}}}}
_WINS = {"wins": [{"panes": [MAIN_ID, A1], "on": A1, "free": [60, 3, 40, 12]}], "closed": [A3], "seen": [MAIN_ID, A1, A2]}
OLD_PREFS = {   # shape: (the file, sidebar on, boxes, sidebar and split as saved, help docked)
    "s2": ({"windows": {"grid": _WINS, "zoom": _WINS}}, False, False, False),
    "s3": ({"windows": {"grid": _BOXES, "tree": _TREE, "zoom": _ZOOM}}, False, True, False),
    "s5": ({"windows": {"grid": _BOXES, "tree": _TREE, "zoom": _ZOOM, "sidebar": _SIDE, "group": _GROUP},
            "tree_sidebar": True}, True, True, True),
    "s8": ({"view": "tree", "windows": {"grid": _BOXES, "tree": _TREE, "zoom": _ZOOM}}, True, True, False),
}


def reads_an_older_saved_layout(a, shape):
    raw, side, moved, docked = OLD_PREFS[shape]
    yes(all(a.frame(n) for n in (MAIN, A1, A2)), "a box is missing")
    same(a.frame(A3), None, "the closed box is drawn")
    yes(listed(a, A3), "the closed box is not in the window list")
    m, a1 = pane(a, MAIN), pane(a, A1)
    if moved:
        yes(a1[3] > m[3] and a1[0] == m[0], f"the boxes are not as arranged: {m} {a1}")
    t = pane(a, "process tree")
    yes(bool(t) == side, f"the sidebar: {t}")
    if t and side:
        wide = t[2] * 2 > m[2]                       # (2 to 3 of the boxes' width as saved; the default: 1 to 3)
        yes(wide == ("sidebar" in raw["windows"]), f"the sidebar's width: {t[2]}, the boxes' {m[2]}")
    yes(docked_right(a, " help ") if docked else a.frame(" help ") is None, f"help: {a.frame(' help ')}")
    a.key("esc", "enter")                            # (Esc: the keys to the boxes, as the sidebar has them at the start)
    det, top = a.frame("details"), ws_top(a)
    yes(det, "Enter did not open main's window")
    listing, details = det[1] - top, det[3]
    yes(listing < details if moved else listing > details, f"the split: listing {listing}, details {details}")
    a.key("q", "v", "v")                             # its window closed; the sidebar hidden and shown again (or shown and hidden): two saves
    a.send("q", False)
    yes(a.ended(8), "q does not quit")
    got = json.loads(a.prefs.read_text())
    yes("view" not in got and got.get("tree_sidebar") is side, f"the sidebar's setting: {got.get('view')} {got.get('tree_sidebar')}")
    w = got.get("windows", {})
    yes(set(w) <= set(d.SAVED_WINDOWS) and "tree" not in w, f"keys written: {sorted(w)}")
    same(w, {k: v for k, v in raw["windows"].items() if k != "tree"}, "the layout written back")


for _shape in OLD_PREFS:
    check(raw_prefs=OLD_PREFS[_shape][0])(lambda a, _shape=_shape: reads_an_older_saved_layout(a, _shape))
    CHECKS[-1] = (f"a_restart_reads_every_older_saved_layout_{_shape}", *CHECKS[-1][1:])


@check()
def w_d_and_w_u_dock_and_undock_by_keys(a):
    a.key("?")
    f = a.frame(" help ")
    a.key("W", "d")
    yes(docked_right(a, " help "), "W d")
    a.key("u", "esc")
    yes(a.frame(" help ") and "Esc close" in menu(a), "u undocks it (floating where it was, its keys say)")
    a.key("esc")
    same(a.frame(" help "), None, "floating again, Esc closes it")
    a.click(*title(a, A1))
    a.key("W", "u", "esc")
    yes(a.window(A1[:8]), "W u on a box")
    yes(all(listed(a, n) for n in (MAIN, A2, A3)), "the other boxes")


@check()
def edge_docked_windows_share_a_line(a):
    # open question 1's default: two windows docked at the frame's edges stay two windows (each its title line and
    # buttons) on one line between them
    a.key("o", "ctrl_left")
    yes(a.find("Fill with"), "the fill offer")
    a.key("1")
    s, w = a.frame(" settings "), a.window("prompt of")
    yes(s and w and s[0] == 0 and w[0] == s[0] + s[2] - 1 and w[0] + w[2] == a.w, f"one line between them: {s} {w}")
    same(a.arms(w[0], w[1]), "ESW", "the line meets both title lines (┬)")
    yes(a.button(" settings ", "close") and a.button("prompt of", "max"), "each keeps its buttons")
    one_line(a, "edge docked")


@check()
def the_line_between_two_members_drags_both(a):
    dock_help(a)
    f, m = a.frame(" help "), pane(a, MAIN)
    x, y = f[0], f[1] + f[3] // 2
    a.drag((x, y), (x - 3, y), (x - 6, y), drop=False)
    g = a.frame(" help ")
    same((g[0], g[2]), (f[0] - 6, f[2] + 6), "help follows the line")
    same(pane(a, MAIN)[2], m[2] - 6, "the session's boxes follow it")
    a.release(x - 6, y)
    same(a.frame(" help ")[:3], g[:3], "dropped")


@check()
def a_label_double_click_on_a_box_maximizes_it(a):
    a.double(*title(a, A1))
    x, _y, w, _h = a.frame(A1)
    yes((x, w) == (0, a.w) and not zoomed(a, A1), "a box's label did not maximize it (Enter and its lines zoom)")


# ---------- messages (Messages: rise, the default) ----------
@check(motion="full")
def a_window_commands_message_rises_above_the_window_list_and_goes(a):
    """W e on the session's window says there is nothing to unstack: the message rises from just above the window
    list, in the middle, never on the keys row, and is gone after its 3 s."""
    a.resize(160, 45)
    said = "nothing to unstack"
    a.key("W")
    t0 = time.monotonic()
    a.send("e", settle=False)                      # (settling waits out the frames while it moves)
    yes(a.until(lambda: a.find(said), 2.0), "no message")
    at = a.find(said)                              # (it rises motion_fx.RISE_ROWS, 3 rows)
    yes(a.h - 4 - 3 <= at[1] <= a.h - 4, f"not just above the window list (row {a.h - 3}): row {at[1]}")
    width = len(said) + 2
    yes(abs(at[0] - 1 - (a.w - width) // 2) <= 1, f"not in the middle: column {at[0]}")
    yes(said not in menu(a), "on the keys row")
    yes(a.until(lambda: not a.find(said), 5.0), "still there after 5 s")
    gone = time.monotonic() - t0
    yes(2.4 <= gone <= 4.0, f"gone after {gone:.1f} s, not about 3")


def watch(a, said, key="e", secs=3.6, look=None):
    """W then `key` (sent without settling: settling waits out the frames while a message moves, up to 1.5 s, so the
    clock would start late); where `said` is on the terminal every frame: [(seconds since the key, (x, y) or None)].
    `look(at)`, if given, is called on each frame that shows it (to read cells around it while it is there)."""
    a.key("W")
    t0 = time.monotonic()
    a.send(key, settle=False)
    seen = []
    while (t := time.monotonic() - t0) < secs:
        a.pump(0.03)
        at = a.find(said, 0, a.h - 2) or a.find(said, a.h - 1, a.h)   # (never the keys row's hint)
        if at and look is not None:
            look(at)
        seen.append((t, at))
    return seen


@check(motion="full")
def a_rising_message_climbs_three_rows_on_the_terminal_and_shows_for_its_three_seconds(a):
    """Read from the terminal, frame by frame (Messages: rise): from the row just above the window
    list it climbs 3 rows, never down, and shows until its last moment."""
    a.resize(160, 45)
    seen = [(t, at) for t, at in watch(a, "nothing to unstack") if at]
    yes(seen, "no message")
    ys = [at[1] for _, at in seen]
    same(ys[0], a.h - 4, "its first row")
    yes(ys == sorted(ys, reverse=True), f"it went down: {ys}")
    same(ys[-1], a.h - 7, "its last row")
    yes(2.6 <= seen[-1][0] <= 3.2, f"last shown at {seen[-1][0]:.2f} s, not just before 3 s")


@check(motion="full", messages="toast")
def a_toast_sits_at_the_bottom_right_inside_the_windows_and_stays_put(a):
    """Messages: toast ( one row up, inside the windows, its bottom line clear of theirs)."""
    a.resize(160, 45)
    said = "nothing to unstack"
    edges = set()
    seen = [(t, at) for t, at in watch(a, said, look=lambda at: edges.add(
        (a.cell(at[0] - 2, at[1] - 1), a.cell(at[0] - 2, at[1] + 1), a.cell(at[0] - 2, at[1] + 2)))) if at]
    yes(seen, "no toast")
    same({at for _, at in seen}, {(a.w - 4 - len(said), a.h - 6)}, "its place, all the while")
    corners = ("+", "+") if a.icons == "ascii" else ("╭", "╰")
    same({e[:2] for e in edges}, {corners}, "its corners")
    yes(all(e[2] not in corners for e in edges), "its bottom line on the windows' bottom line")
    yes(2.6 <= seen[-1][0] <= 3.2, f"last shown at {seen[-1][0]:.2f} s")


@check(motion="full", messages="marquee")
def a_marquee_crosses_the_status_line_and_leaves_it_as_it_was(a):
    """Messages: marquee: on the status line (the frame's bottom row), right to left, once; then the line is back."""
    a.resize(160, 45)
    seen = [(t, at) for t, at in watch(a, "nothing to unstack") if at]
    yes(seen, "no marquee")
    same({at[1] for _, at in seen}, {a.h - 1}, "its row")
    xs = [at[0] for _, at in seen]
    yes(xs == sorted(xs, reverse=True) and xs[0] - xs[-1] > a.w // 2, f"it does not cross: {xs[0]} -> {xs[-1]}")
    yes(a.until(lambda: "unstack" not in a.line(a.h - 1), 1.0), "still on the status line")
    yes("every" in a.line(a.h - 1), "the status line is not back")


# ---------- running them ----------
def run(disk, name, make, keys, f, look, app=None):
    """What went wrong with one check, "" when nothing."""
    w, h, theme, icons = look
    a = None
    try:
        a = App(disk, w, h, theme=theme, icons=icons, **make, **({"app": app} if app else {}))
        a.key(*keys)
        f(a)
        yes("Traceback" not in a.raw, "a traceback")
        return ""
    except Exception as e:
        where = traceback.extract_tb(e.__traceback__)[-1]
        return f"{type(e).__name__}: {e}" + ("" if isinstance(e, AssertionError) else f" at line {where.lineno}") + \
            ("\n" + a.text() if a is not None and os.environ.get("SPYRIG_SCREENS") else "")
    finally:
        if a is not None:
            a.close()


def run_all(looks, names=None, app=None, jobs=4):
    """{(name, look): what went wrong}"""
    disk = Disk()
    try:
        todo = [(c, look) for look in looks for c in CHECKS if not names or any(n in c[0] for n in names)]
        with ThreadPoolExecutor(jobs) as pool:
            got = list(pool.map(lambda t: run(disk, *t[0], t[1], app), todo))
        return {(c[0], look): out for (c, look), out in zip(todo, got)}
    finally:
        disk.close()


@unittest.skipUnless(sys.platform.startswith("linux"), "needs a pseudo-terminal and /proc")
class Interactions(unittest.TestCase):
    def test_every_interaction_in_a_real_terminal(self):
        looks = LOOKS if os.environ.get("SPYRIG_INTERACTIONS") == "all" else LOOKS[:2]
        for (name, look), wrong in run_all(looks).items():
            with self.subTest(check=name, look=look):
                self.assertEqual(wrong, "")


if __name__ == "__main__":   # test_interactions.py [name…]: each check's result in every look
    t = time.monotonic()
    results = run_all(LOOKS, sys.argv[1:], os.environ.get("SPYRIG_APP"))
    for name in dict.fromkeys(n for n, _ in results):
        bad = {look: w for (n, look), w in results.items() if n == name and w}
        print(f"{'ok  ' if not bad else 'FAIL'} {name}", flush=True)
        for (w, h, theme, icons), wrong in bad.items():
            print(f"       {w}x{h} {theme} {icons}: {wrong}")
    print(f"{sum(not w for w in results.values())} of {len(results)} passed in {time.monotonic() - t:.0f} s")
