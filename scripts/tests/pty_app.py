"""The real app in a real pseudo-terminal, on a made-up session: what test_interactions drives. The screen is decoded from
the bytes the app writes (spyrig.play.Grid), so a check sees what a user sees."""
import codecs, fcntl, json, os, pty, re, select, signal, struct, subprocess, sys, tempfile, termios, time
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
from spyrig.play import Grid

# A window's - and its middle button, maximize or restore:
# □ ❐ in symbols and emoji, + = in ASCII
BUTTONS = r"-  [+=\u25a1\u2750]"

APP = HERE / "dashboard.py"
AGENTS = ["a1" + "0" * 15, "a2" + "0" * 15, "a3" + "0" * 15]
KEYS = {"up": "\x1b[A", "down": "\x1b[B", "right": "\x1b[C", "left": "\x1b[D", "esc": "\x1b", "enter": "\r", "tab": "\t",
        "prev": "\x1b[Z", "pgup": "\x1b[5~", "pgdn": "\x1b[6~", "home": "\x1b[H", "end": "\x1b[F", "ctrl_left": "\x1b[1;5D",
        "ctrl_right": "\x1b[1;5C", "ctrl_up": "\x1b[1;5A", "ctrl_down": "\x1b[1;5B", "shift_right": "\x1b[1;2C",
        "f10": "\x1b[21~", **{f"alt_{c}": f"\x1b{c}" for c in "fvptwh"}, "focus_in": "\x1b[I", "focus_out": "\x1b[O"}
# Box glyphs by the lines leaving them (N E S W). Panes share their lines, so a pane's
# top left can be a junction, and a pane's box is read off the screen by the lines, not by its corners alone.
ARMS = {**dict.fromkeys("┌╭┏╔", "ES"), **dict.fromkeys("┐╮┓╗", "SW"), **dict.fromkeys("└╰┗╚", "NE"),
        **dict.fromkeys("┘╯┛╝", "NW"), **dict.fromkeys("├┣╠", "NES"), **dict.fromkeys("┤┫╣", "NSW"),
        **dict.fromkeys("┬┳╦", "ESW"), **dict.fromkeys("┴┻╩", "NEW"), **dict.fromkeys("┼╋╬", "NESW"),
        **dict.fromkeys("─━═-=╌╍", "EW"), **dict.fromkeys("│┃║|╎╏", "NS")}   # (= : motion's sweep along an ASCII line)
DOTS_H, DOTS_V = ".", ":"      # the ascii icon set's dashed lines: lines only beside a + (both are text elsewhere)
TOP_LEFT = "┌╭╔┏├┣╠┬┳╦┼╋╬+"    # a box's top left: a corner, or a junction where panes share a line
BOTTOM_LEFT = "└╰╚┗├┣╠┴┻╩┼╋╬+"


def sid(i: int) -> str:
    return f"{i:08d}-1111-2222-3333-444444444444"


def row(role, ago, text):
    at = (datetime.now(timezone.utc) - timedelta(seconds=ago)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    content = [{"type": "text", "text": text}] if role == "assistant" else text
    return json.dumps({"type": role, "timestamp": at, "cwd": "/work/demo", "message": {"role": role, "content": content}}) + "\n"


class Disk:
    """Twelve sessions on disk, the first with three agents; a process holds the first one's transcript open, so it is
    live."""

    def __init__(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = self.root = Path(self.tmp.name)
        self.home = root / "home"
        projects, live = self.home / ".claude/projects/proj", root / "tmp" / f"claude-{os.getuid()}" / "proj"
        for i in range(12):
            (live / sid(i) / "tasks").mkdir(parents=True)
            projects.mkdir(parents=True, exist_ok=True)
            (projects / f"{sid(i)}.jsonl").write_text(
                row("user", 600 + i, f"prompt of session {i}") +
                "".join(row("assistant", 500 - n, f"step {n} of session {i} " + "word " * 60) for n in range(60)))
        (projects / sid(0) / "subagents").mkdir(parents=True)
        self.agents = [projects / f"{sid(0)}.jsonl"] + [projects / sid(0) / "subagents" / f"agent-{n}.jsonl" for n in AGENTS]
        for k, name in enumerate(AGENTS):
            agent = projects / sid(0) / "subagents" / f"agent-{name}.jsonl"
            agent.write_text(row("user", 100, "task") + "".join(row("assistant", 90 - n, f"{name[:2]} step {n} " + "word " * 60) for n in range(60)))
            (live / sid(0) / "tasks" / f"{name}.output").symlink_to(agent)
        self.session = live / sid(0)
        hold = "import sys, time; f = open(sys.argv[1]); time.sleep(900)"
        self.holder = subprocess.Popen([sys.executable, "-c", hold, str(projects / f"{sid(0)}.jsonl"), "claude"])

    def close(self):
        self.holder.kill()
        self.holder.wait()
        self.tmp.cleanup()


class App:
    """One run of the app: send keys and mouse reports, read the screen."""

    def __init__(self, disk: Disk, w=120, h=40, view="grid", theme="phosphor", icons="symbols", app=APP, args=(),
                 raw_prefs=None, env=None, **prefs):
        """`view` and `prefs`: the settings prefs.json starts with (view "tree": tree_sidebar on). `raw_prefs`: a file as
        an older version saved it, written as it is (a top-level "view", "windows" in any shape) after the look (theme,
        icons) and the quiet settings, with no tree_sidebar of its own; `view` and `prefs` are then not used. `env`: more
        environment for the app (SPYRIG_STATE)."""
        self.disk = disk                 # (a restart starts the next run on the same files)
        self.w, self.h, self.icons, self.focus = w, h, icons, bool(prefs.get("mouse_focus") or prefs.get("motion", "off") != "off")
        for f in disk.agents:   # still running, however long the checks before took
            os.utime(f)
        self.dir = tempfile.TemporaryDirectory(dir=disk.root)
        self.prefs = Path(self.dir.name) / "prefs.json"
        quiet = {"theme": theme, "icons": icons, "motion": "off", "mouse_focus": False, "active_only": False}
        self.prefs.write_text(json.dumps({**quiet, **raw_prefs} if raw_prefs is not None else
                                         {**quiet, "tree_sidebar": view == "tree", **prefs}))
        more = dict(env or {})
        env = dict(os.environ, HOME=str(disk.home), SPYRIG_PREFS=str(self.prefs), SPYRIG_EVENTS=str(disk.root / "events"),
                   CLAUDE_CODE_TMPDIR=str(disk.root / "tmp"), TERM="xterm-256color", COLORTERM="truecolor")
        for k in ("CLAUDE_CONFIG_DIR", "COLUMNS", "LINES", "NO_COLOR", "SPYRIG_STATE"):
            env.pop(k, None)
        env.update(more)
        stub = Path(self.dir.name) / "bin"   # a gh that answers no runs: --gh never reaches GitHub from a test
        stub.mkdir()
        (stub / "gh").write_text("#!/bin/sh\necho '[]'\n")
        (stub / "gh").chmod(0o755)
        env["PATH"] = f"{stub}{os.pathsep}{env.get('PATH', '')}"
        master, slave = pty.openpty()
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", h, w, 0, 0))
        self.before = termios.tcgetattr(slave)
        self.fd, self.slave = master, slave

        def own():
            os.setsid()
            fcntl.ioctl(0, termios.TIOCSCTTY, 0)
        self.p = subprocess.Popen([sys.executable, "-B", str(app), str(disk.session), *args], stdin=slave, stdout=slave,
                                  stderr=slave, env=env, preexec_fn=own)
        self.grid, self.rest, self.raw, self.top = Grid(w, h), "", "", 2
        self.decode = codecs.getincrementaldecoder("utf-8")("replace")
        def ready():   # the status line drawn: its process count, or at a narrow width a wait in its place
            last = self.line(self.h - 1)
            return self.find("help") and last.count(" ") < self.w and (" process" in last or "waiting on you" in last)
        if not self.until(ready, 20):
            shown = self.text()
            self.close()
            raise AssertionError(f"the app did not start:\n{shown.strip() or self.raw[-800:]}")

    # ---------- the screen ----------
    def pump(self, sec: float) -> bool:
        """Read what the app writes for up to `sec`; whether anything came."""
        if not select.select([self.fd], [], [], sec)[0]:
            return False
        try:
            data = os.read(self.fd, 1 << 16)
        except OSError:
            return False
        text = self.decode.decode(data)
        self.raw += text
        text = self.rest + text
        cut = re.search(r"\x1b(\[[0-?]*[ -/]*)?$", text)   # a sequence cut in the middle waits for its end
        self.rest = text[cut.start():] if cut else ""
        self.grid.apply("o", text[:cut.start()] if cut else text)
        return True

    def settle(self, esc=False, quiet=.12, most=1.5):
        """Until the app has drawn what it was sent: a focus report after it makes it paint every row again, so its last
        row tells. (An Esc first waits alone: with more behind it, it is an Alt key.) Where the focus is what is tested,
        until it writes nothing for a moment."""
        if not self.focus:
            if esc:
                end = time.monotonic() + .15
                while time.monotonic() < end and not self.pump(.15):
                    pass
            at = len(self.raw)
            os.write(self.fd, b"\x1b[I")
            end = time.monotonic() + 3
            while f"\x1b[{self.h};1H" not in self.raw[at:] and time.monotonic() < end and self.p.poll() is None:
                self.pump(.05)
            while self.pump(.015):
                pass
            return
        end = time.monotonic() + most
        while time.monotonic() < end and self.pump(quiet):
            pass

    def until(self, pred, timeout=3.0) -> bool:
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if pred():
                return True
            self.pump(.05)
        return bool(pred())

    def line(self, y: int) -> str:
        return "".join(c[0] for c in self.grid.rows[y] if c)

    def rows(self) -> list[str]:
        return [self.line(y) for y in range(self.h)]

    def text(self) -> str:
        return "\n".join(r.rstrip() for r in self.rows())

    def cell(self, x: int, y: int) -> str:
        c = self.grid.rows[y][x]
        return c[0] if c else ""

    def column(self, y: int, i: int) -> int:
        """The column of a row's text index."""
        x = n = 0
        for x, c in enumerate(self.grid.rows[y]):
            if c is None:
                continue
            if n >= i:
                return x
            n += len(c[0])
        return x

    def find(self, what: str, y0=0, y1=None, last=False):
        """(x, y) of the first (or last) row holding `what`, else None."""
        ys = range(y0, self.h if y1 is None else y1)
        for y in reversed(ys) if last else ys:
            i = self.line(y).find(what)
            if i >= 0:
                return self.column(y, i), y
        return None

    def arms(self, x: int, y: int) -> str:
        """The lines leaving a cell (some of "NESW"). A + (ASCII, where every corner and junction is one) has the arms its
        neighbors give it; the rows under the workspace (the window list, keys and status rows) are the frame's, so a
        + on the workspace's last row has no line down."""
        if not (0 <= x < self.w and 0 <= y < self.h):
            return ""
        c = self.cell(x, y)
        if c in "|-=" and c:      # ASCII's lines are text too (mono's state mark |, a bullet -, "-/= all"): a line only
            ends = (self.cell(x, y - 1) if y > 0 else "", self.cell(x, y + 1) if y + 1 < self.h else "") if c == "|" \
                else (self.cell(x - 1, y) if x > 0 else "", self.cell(x + 1, y) if x + 1 < self.w else "")
            way = ("S", "N") if c == "|" else ("E", "W")   # where a line of its own runs on, or a + or a junction meets it
            on = any(e == "+" or w in ARMS.get(e, "") for e, w in zip(ends, way) if e)   # (not : or . : a time's colon)
            return ARMS[c] if on else ""
        if c != "+":
            return ARMS.get(c, "")
        h, v = "─━═-╌╍+" + DOTS_H, "│┃║|╎╏+" + DOTS_V
        got = "N" if y > 0 and self.cell(x, y - 1) in v and self.cell(x, y - 1) else ""
        got += "E" if x + 1 < self.w and self.cell(x + 1, y) in h and self.cell(x + 1, y) else ""
        got += "S" if y + 1 < self.h - 3 and self.cell(x, y + 1) in v and self.cell(x, y + 1) else ""
        got += "W" if x > 0 and self.cell(x - 1, y) in h and self.cell(x - 1, y) else ""
        return got

    def box(self, x: int, y: int, corner=True):
        """(x, y, w, h) of the box whose top left is this cell, else None: its top line runs right (over text: a label,
        a tail, buttons) to the first cell with a line down and one coming in from the left; its left line runs down to
        the first cell with a line going right. Boxes that share a line overlap by it. A plain vertical line on the way
        right (a tree's drawing, a row of text) means it is no box. `corner=False`: the top left may be covered by text
        (the window's title runs over a junction where a pane starts right under it)."""
        if corner and not set("ES") <= set(self.arms(x, y)):
            return None
        for x2 in range(x + 1, self.w):
            r = self.arms(x2, y)
            if "S" in r:
                if "W" not in r and "E" not in r:
                    return None                 # a plain vertical line: no box's top
                break                           # (a corner going right: the box beside starts on this line)
        else:
            return None
        for y2 in range(y + 1, self.h - 3):
            r = self.arms(x, y2) or ("NS" if self.cell(x, y2) == DOTS_V else "")   # (a dashed line, ASCII: dragged)
            if not r and any(self.arms(k, y2) == "EW" for k in range(x + 1, x2)):
                return x, y, x2 - x + 1, y2 - y + 1     # a name or tail over the junction (text on a crossing stays text)
            if "N" not in r:
                return None
            if "E" in r:
                return x, y, x2 - x + 1, y2 - y + 1
        return None

    def frame(self, title: str, y0=2):
        """(x, y, w, h) of the window or pane whose top line carries `title`: a window's title line, a pane's name on the
        line it shares (labels on lines). The box is read off the screen's lines (`box`)."""
        for y in range(y0, self.h - 3):
            s = self.line(y)
            for m in re.finditer(re.escape(title), s):
                left = self.column(y, m.start())
                while left > 0:
                    left -= 1
                    r = self.arms(left, y)
                    if set("ES") <= set(r):
                        break
                    if r == "NS":          # a plain vertical line: the text is inside a box, not on its top
                        left = -1
                        break
                got = self.box(left, y) if left >= 0 else None
                if got:
                    return got
        return None

    def window(self, title: str, y0=2):  # (BUTTONS: - then the middle button, maximize or restore, any icon set)
        """(x, y, w, h) of a whole window by its title line: it runs right to the corner after its - + (✕), down its
        left line to its bottom left (a line going right and none going down), so a window split into panes is one
        rect."""
        for y in range(y0, self.h - 3):
            s = self.line(y)
            i = s.find(title)
            m = re.compile(BUTTONS).search(s, i + len(title)) if i >= 0 else None
            j = m.start() if m else -1
            if j < 0:
                continue
            left = self.column(y, i)
            while left > 0 and not set("ES") <= set(self.arms(left, y)):
                left -= 1
            x2 = next((k for k in range(self.column(y, j) + 4, self.w) if set("SW") <= set(self.arms(k, y))), None)
            if x2 is None or not set("ES") <= set(self.arms(left, y)):
                continue
            # a side on the frame's line runs on past the window (the frame's sides run its whole
            # height, a window's lines meet them): its bottom is read off its other side, or, touching both, it ends
            # at the workspace's last line
            if left > 0:
                y2 = next((k for k in range(y + 1, self.h - 3) if "S" not in self.arms(left, k)), None)
                ok = y2 is not None and set("NE") <= set(self.arms(left, y2))
            elif x2 < self.w - 1:
                y2 = next((k for k in range(y + 1, self.h - 3) if "S" not in self.arms(x2, k)), None)
                ok = y2 is not None and set("NW") <= set(self.arms(x2, y2))
            else:
                y2 = max((k for k in range(y + 1, self.h - 3) if "E" in self.arms(left, k)), default=None)
                ok = y2 is not None
            if ok:
                return left, y, x2 - left + 1, y2 - y + 1
        return None

    def part(self, label: str, y0=2):
        """A pane's rect from its name on its top line (a shared line or the window's title line): `frame`."""
        return self.frame(label, y0)

    def button(self, title: str, name: str, y0=2):
        """The cell of a window's - + X ("min", "max", "close") on its title line. A box of the session's window has
        its X alone on its label's line; the session's window has none (but while its one box is on its title line:
        that box's)."""
        x, y, w, _h = self.window(title, y0) or self.frame(title, y0)
        if at := self.button_on(x, y, w, name):
            return at
        raise AssertionError(f"{title} has no {name} button")

    def button_on(self, x: int, y: int, w: int, name: str):
        """`button` on the title line at (x, y), w cells wide; None: it has none there."""
        s = "".join(self.cell(k, y) or "\0" for k in range(x, x + w))
        close = "x" if self.icons == "ascii" else "✕"
        found = [m.start() for m in re.finditer(BUTTONS + f"  {close} ", s)] or [m.start() for m in re.finditer(BUTTONS + " ", s)]
        if not found and name == "close" and (alone := [m.start() for m in re.finditer(f" {close} ", s)]):
            return x + alone[-1] + 1, y
        j = found[-1] if found else -1
        if j < 0 or name == "close" and s[j + 6:j + 7] != close:
            return None
        return x + j + {"min": 0, "max": 3, "close": 6}[name], y

    def saved(self) -> dict:
        got = json.loads(self.prefs.read_text()).get("windows")
        return got if isinstance(got, dict) else {}

    # ---------- input ----------
    def send(self, text: str, settle=True):
        os.write(self.fd, text.encode())
        if settle:
            self.settle(text == "\x1b")

    def key(self, *names):
        for k in names:
            self.send(KEYS.get(k, k))

    def report(self, x, y, b=0, up=False, settle=True):
        self.send(f"\x1b[<{b};{x + 1};{y + 1}{'m' if up else 'M'}", settle)

    def press(self, x, y, b=0):
        self.report(x, y, b)

    def move(self, x, y):
        self.report(x, y, 32)

    def release(self, x, y, b=0):
        self.report(x, y, b, up=True)

    def click(self, x, y, b=0):
        self.report(x, y, b, settle=False)
        self.report(x, y, b, up=True)

    def double(self, x, y):
        self.click(x, y)
        self.click(x, y)

    def drag(self, *pts, drop=True):
        self.press(*pts[0])
        for p in pts[1:]:
            self.move(*p)
        if drop:
            self.release(*pts[-1])

    def wheel(self, x, y, down=True, n=1):
        for _ in range(n):
            self.report(x, y, 65 if down else 64)

    def resize(self, w, h):
        self.w, self.h = w, h
        self.grid.resize(w, h)
        fcntl.ioctl(self.slave, termios.TIOCSWINSZ, struct.pack("HHHH", h, w, 0, 0))
        os.killpg(self.p.pid, signal.SIGWINCH)
        self.settle()

    # ---------- the end ----------
    def ended(self, timeout=5.0) -> bool:
        end = time.monotonic() + timeout
        while self.p.poll() is None and time.monotonic() < end:
            self.pump(.05)
        while self.pump(.05):
            pass
        return self.p.poll() is not None

    def close(self):
        if self.fd < 0:   # closed already: its number may be another file's by now
            return
        if self.p.poll() is None:
            self.p.kill()
            self.p.wait()
        os.close(self.fd)
        self.fd = -1
        os.close(self.slave)
        self.dir.cleanup()
