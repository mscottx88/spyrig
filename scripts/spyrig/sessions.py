"""Finding sessions: sessions, busy_sessions, find_session, list_sessions (--list)."""
from __future__ import annotations

import glob, os, re, sys, time
from pathlib import Path
from spyrig.common import claude_dir, claude_tmp_roots, ago, mtime_of, UUID, last_activity
from spyrig.theme import SESSION_LABEL, session_mark
from spyrig.procs import live_session_ids, session_state


SESSION_DAYS = 7


def sessions() -> list[Path]:
    """Session folders, most recently active first: every live tasks/ folder under Claude Code's temp folder
    (claude_tmp_roots), plus every transcript under <config folder>/projects (claude_dir) touched in the last
    SESSION_DAYS (ended sessions keep only that). A transcript-only session's folder is where its tasks/ would be;
    it may not exist."""
    roots = claude_tmp_roots()
    found = {Path(t).parent for r in roots for t in glob.glob(glob.escape(str(r)) + "/*/*/tasks")}
    cutoff = time.time() - SESSION_DAYS * 86400
    for t in glob.glob(glob.escape(str(claude_dir() / "projects")) + "/*/*.jsonl"):
        if mtime_of(Path(t)) >= cutoff and UUID.fullmatch(Path(t).stem):
            rel = Path(Path(t).parent.name) / Path(t).stem
            found.add(next((r / rel for r in roots if (r / rel).is_dir()), roots[0] / rel))
    return sorted(found, key=last_activity, reverse=True)


def project_slug(path: str) -> str:
    return re.sub(r"[^A-Za-z0-9]", "-", path)


def busy_sessions(alive: list[Path], live: set[str] | None = None) -> list[Path]:
    """The live sessions that are working, asking or waiting for input, in the given order. An idle one (a chat tab
    left open, quiet 30 minutes or more after its turn ended) still has a process but isn't counted: it shouldn't
    make the start-up session picker appear or win the default choice."""
    live = live_session_ids() if live is None else live
    now = time.time()
    return [s for s in alive if session_state(s, live, now) != "idle"]


def find_session(arg: str | None = None) -> Path:
    """--session as a folder, a list number or an id prefix; else this folder's latest session, else the latest."""
    all_ = sessions()
    if arg and Path(arg).is_dir():
        return Path(arg) / "tasks"
    if arg and arg.isascii() and arg.isdigit() and 1 <= int(arg) <= len(all_):
        return all_[int(arg) - 1] / "tasks"
    if arg:
        hits = [s for s in all_ if s.name.startswith(arg)]
        if not hits:
            sys.exit(f"no session matches {arg!r}; see --list")
        return hits[0] / "tasks"
    live = live_session_ids()
    alive = [s for s in all_ if s.name in live]
    busy = busy_sessions(alive, live)
    if len(busy) == 1:
        return busy[0] / "tasks"    # the one session working or waiting on you: open it, wherever spyrig was started
    if len(alive) == 1:
        return alive[0] / "tasks"   # the one session running: open it, wherever spyrig was started
    slug = project_slug(os.getcwd())
    here = [s for s in busy if s.parent.name == slug] or [s for s in alive if s.parent.name == slug] or \
           [s for s in all_ if s.parent.name == slug]
    if here or all_:
        return (here or busy or alive or all_)[0] / "tasks"
    sys.exit(f"no Claude Code session found under {' or '.join(map(str, claude_tmp_roots()))}; pass --session")


def list_sessions(icons: str = "symbols") -> None:
    now, live = time.time(), live_session_ids()
    for i, s in enumerate(sessions()[:25], 1):
        outs = list((s / "tasks").glob("*.output"))
        last = last_activity(s)
        agents = sum(1 for o in outs if o.name.startswith("a"))
        proj = s.parent.name.replace(project_slug(str(Path.home())), "~")
        st = session_state(s, live, now)
        print(f"{i:>2}  {s.name[:8]}  {session_mark(st, icons)} {SESSION_LABEL[st]:<17}  {ago(now - last):>6} ago  {agents:>2} agents  {proj}")
