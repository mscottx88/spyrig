"""The explorer in the real app: the same actions and rules (explorer.py), played in a real pseudo-terminal by the bytes a
terminal sends for keys and the mouse, judged from the screen those bytes draw and from the window state the app writes
(SPYRIG_STATE), and recorded by the app's own recorder (--record), so a failure can be watched: spyrig --play FILE.

Run alone: python3 explorer_terminal.py [runs] [first seed] [steps] [folder for the recordings of failures]"""
import json, re, shutil, sys, tempfile, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
for p in (str(HERE.parent), str(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)
import contract_proof as cp
import explorer
from explorer import DOC, NO_BOX, Broken, Play
from pty_app import AGENTS, App

NAMES = {"main": "main session", "tree": "Process tree", "waits": "waiting", "timeline": "history", "overview": "live sessions",
         "help": "help", "settings": "settings", "info": "info", "keysets": "keysets", "layouts": "saved layouts",
         **{n: n for n in AGENTS}}


class TermPlay(Play):
    """One run of the real app; `folder`: where its recording is kept when a rule breaks."""
    previews = False   # (not in the window state: explorer.py judges them, in memory)

    def said(self):
        return next((row for row in map(self.a.line, range(self.H)) if "no room for" in row), "")

    def __init__(self, size=(160, 45), check=True, folder=None):
        self.W, self.H = size
        self.checking, self.folder, self.kept, self.now = check, folder, None, 0
        self.disk = cp.RowsDisk()        # (a background task, so info has details, and a wait)
        self.cast = Path(self.disk.root) / "run.cast"
        state = Path(self.disk.root) / "state.json"
        try:
            self.a = App(self.disk, *size, args=("--record", str(self.cast)), env={"SPYRIG_STATE": str(state)})
        except BaseException:
            self.disk.close()
            raise
        self.c = cp.Cell(self.a, cp.BY_LABEL["session window"], str(state))
        self.frame()

    def end(self):
        self.a.close()
        self.disk.close()

    # ---------- events: bytes to the terminal ----------
    def alive(self):
        if self.a.p.poll() is not None or "Traceback" in self.a.raw:
            tail = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", self.a.raw[self.a.raw.rfind("Traceback"):]).strip().splitlines()
            raise Broken("the app never fails", tail[-1] if tail else "it ended")

    def frame(self):
        self.a.settle()
        self.alive()
        self.st = self.c.st()
        if "error" in self.st:
            raise Broken("the app never fails", self.st["error"])

    def key(self, *keys):
        for k in keys:
            self.a.key({"next": "tab", "pgdn": "n"}.get(k, k))
            self.frame()

    def event(self, kind, x, y, button=0):
        {"press": self.a.press, "drag": self.a.move, "release": self.a.release}[kind](x, y)
        self.frame()

    def dash_proc(self, p):
        return str(self.keys_on()).startswith("proc:")

    def under_dialog(self, p):
        return any(w["state"] == "float" and w["on"] in explorer.DIALOGS for w in self.st["windows"])

    def click(self, at, n=1):
        time.sleep(.45)                              # (the click before is not this one's first half)
        for _ in range(n):
            self.a.click(*at)
        self.frame()

    # ---------- what is on the screen ----------
    def places(self):
        """{window or pane: its place} of what shows."""
        out = {}
        for w in self.st["windows"]:
            if w.get("rect") and w["on"] != DOC and w["state"] not in ("min", "closed"):
                out[w["on"]] = tuple(w["rect"])
        for p in self.st["panes"] + self.st.get("parts", []):
            if p.get("rect") and p["state"] != "closed":
                out[p["pane"]] = tuple(p["rect"])
        return out

    def shown(self):
        return [p for p in self.places() if p != NO_BOX]

    def spot(self, p):
        r = self.places().get(p) or (self.session_rect() if p == DOC else None)
        return None if r is None else (r[0], r[1] + self.st["ws"][0], r[2], r[3])

    def tab_cell(self, p):
        """The cell of the name of `p`, stacked behind another window, on that window's title line, after a bar."""
        name, top = NAMES.get(p, "prompt of session 0" if p == DOC else None), self.st["ws"][0]
        for w in self.st["windows"] if name else ():
            if p in w["panes"] and w["on"] != p and w.get("rect"):
                x, y, ww, _h = w["rect"]
                for n in range(len(name), 3, -1):    # (cut, or partly covered, it is still there to take)
                    at = self.a.find("\u2502 " + name[:n], top + y, top + y + 1)
                    if at and x < at[0] < x + ww:
                        return at[0] + 3, top + y
        return None

    def session_window(self):
        w = next(w for w in self.st["windows"] if DOC in w["panes"])
        return w["state"] == "min", w["members"]

    def tab_shown(self, p):
        return any(w["on"] == p for w in self.st["windows"]) and (p == DOC or self.keys_on() == p)

    def grab(self, p):
        if (at := self.tab_cell(p)) is not None:
            return at
        r = self.spot(p)
        if r is None:
            return None
        name = NAMES.get(p.removeprefix("session/"), "prompt of session 0" if p == DOC else None)
        x, y, w, _h = r
        for n in [name, *(name[:n] + "…" for n in range(len(name) - 1, 3, -1))] if name else ():
            at = self.a.find(n, y, y + 1)
            if at and x <= at[0] < x + w:
                return at[0] + 1, y
        return None

    def button(self, p, what):
        r = self.spot(p)
        if r is None or p in self.boxes():
            return None
        at = self.a.button_on(r[0], r[1], r[2], what)
        return at if at and r[0] <= at[0] < r[0] + r[2] else None

    def to(self, where, p):
        top, (W, H) = self.st["ws"][0], self.room()
        if where[0] == "edge":
            e = where[1]
            return 0 if "L" in e else W - 1 if "R" in e else W // 2, top + (0 if "T" in e else H - 1 if "B" in e else H // 2)
        if where[0] == "mid":
            return W // 2 + 3, top + H // 2 + 1
        r = self.places().get(where[1])
        if r is None or where[1] == p:
            return None
        x, y, w, h = r
        if where[0] == "title":
            return x + w // 2, top + y
        return {"left": (x + 2, top + y + h // 2), "right": (x + w - 3, top + y + h // 2), "top": (x + w // 2, top + y + 2),
                "bottom": (x + w // 2, top + y + h - 2)}[where[2]]

    def carry(self, p, where):
        at = self.grab(p)
        end = self.to(where, p) if at is not None else None
        if end is None:
            return None
        self.look = None
        W, H = self.room()
        mid = (W // 2, self.st["ws"][0] + H // 2)
        time.sleep(.45)
        self.event("press", *at)
        for x, y in ((at[0] + 3, at[1] + 1), mid, ((mid[0] + end[0]) // 2, (mid[1] + end[1]) // 2), end):
            self.event("drag", x, y)
        return end

    def preview(self):
        return None

    def layout(self):
        return {"rects": self.places(), "states": self.listed(), "out": sorted(self.pulled_out()), "page": 0}

    def keys_on(self):
        return self.st["keys"]

    def listed(self):
        return {**{w["on"]: w["state"] for w in self.st["windows"] if w["on"] != DOC},
                **{p["pane"]: p["state"] for p in self.st["panes"]}}

    def is_open(self, name):
        return self.listed().get(name, "closed") != "closed"

    def boxes(self):
        return {p["pane"]: p["state"] for p in self.st["panes"] if p.get("doc")}

    def pulled_out(self):
        return [p for p in self.listed() if p.startswith(DOC + "/") and self.listed()[p] != "closed"]

    def session_rect(self):
        w = next((w for w in self.st["windows"] if DOC in w["panes"]), None)
        return tuple(w["rect"]) if w and w.get("rect") else None

    def room(self):
        return self.W, self.st["ws"][1]

    def choose(self, p):
        at = cp.in_list(self.a, NAMES.get(p.removeprefix("session/"), p), window=p not in self.boxes())
        if at is None:
            raise AssertionError(f"{p} is behind the window list's +N")
        self.click(at)

    def shut(self, name):
        self.key("W", "w")
        self.leave()

    def leave(self):
        for _ in range(3):
            if "a layouts" in self.a.line(self.a.h - 2) or "Fill with" in self.a.text():
                self.key("esc")

    def top(self):
        return self.st["ws"][0]

    def visible(self, p):
        """Whether its name is on the screen, on its title line."""
        if p == DOC or p.startswith("proc:"):        # (named by their contents)
            return True
        return self.grab(p) is not None or self.grab(f"{DOC}/{p}") is not None

    def rules(self):
        self.alive()
        W, H = self.room()
        for w in self.st["windows"]:
            if w.get("rect") and w["state"] not in ("min", "closed"):
                x, y, ww, hh = w["rect"]
                self.rule(x >= 0 and y >= 0 and x + ww <= W and y + hh <= H, "every window is inside the workspace", str(w))
        names = [w["on"] for w in self.st["windows"] if w["on"] != DOC] + [p["pane"] for p in self.st["panes"] if p.get("doc")]
        twice = sorted({n for n in names if names.count(n) > 1})
        self.rule(not twice, "the window list names each window once", f"twice: {twice}")
        there = {p["pane"].removeprefix("session/") for p in self.st["panes"]}
        lost = [b for b in ("main", *AGENTS) if b not in there]
        self.rule(not lost, "every process's box is in the window list", f"missing: {lost}")
        keys = self.keys_on()
        if keys not in (None, NO_BOX) and self.places():   # (every window minimized: nothing shows to have them)
            self.rule(self.visible(keys), "the window with the keys is on the screen", f"{keys} has the keys, not visible")

    def keep(self, name):
        """The run's recording kept in the folder (the app quits first, so it is whole): its path."""
        if self.folder is None:
            return None
        if self.a.p.poll() is None:
            self.a.p.terminate()
            self.a.ended(5)
        Path(self.folder).mkdir(parents=True, exist_ok=True)
        to = Path(self.folder) / f"{name}.cast"
        if self.cast.exists():
            shutil.copy(self.cast, to)
            return to
        return None


def replay(size, acts, folder=None, name="run"):
    """`acts` in a fresh real app: (the rule broken or None, the recording's path or None)."""
    s = TermPlay(size, folder=folder)
    try:
        for act in acts:
            explorer.step(s, act)
    except Broken as b:
        return b, s.keep(name)
    except AssertionError as e:                      # (a helper that reads the screen found nothing to act on)
        return Broken("the driver finds what it acts on", str(e)), s.keep(name)
    finally:
        s.end()
    return None, None


def one(args):
    seed, steps, folder = args
    got = explorer.explore(seed, steps, make=TermPlay)
    if got is None:
        return None
    size, acts, b = got
    if b.rule == "the driver finds what it acts on":
        return None
    again, cast = replay(size, acts, folder, f"seed-{seed}")
    return seed, size, b.rule, b.seen, acts, again is not None and again.rule == b.rule, str(cast)


if __name__ == "__main__":
    from concurrent.futures import ThreadPoolExecutor
    runs, first, steps = (int(a) for a in [*sys.argv[1:4], *("16", "0", "12")[len(sys.argv[1:4]):]])
    folder = sys.argv[4] if len(sys.argv) > 4 else tempfile.mkdtemp(prefix="spyrig-explorer-")
    t = time.time()
    with ThreadPoolExecutor(6) as pool:
        got = [g for g in pool.map(one, [(first + i, steps, folder) for i in range(runs)]) if g]
    print(f"{runs} runs of {steps} steps in the terminal in {time.time() - t:.0f} s: {len(got)} broke a rule")
    for seed, size, rule, seen, acts, again, cast in got:
        print(f"## {rule}{'' if again else ' (not on the replay)'}\n  seed {seed} {size[0]}x{size[1]}: {seen[:300]}\n     {json.dumps(acts)}\n     {cast}")
