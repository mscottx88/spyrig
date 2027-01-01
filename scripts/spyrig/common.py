"""Where Claude Code keeps things (claude_dir, dash_dir, the temp roots, a session's transcript), times (epoch, hms,
ago), small text helpers (one_line, clip, tilde, bar), shared constants and the Resource limits (set_limits rebinds
UNCAPPED: other modules read it as common.UNCAPPED). Stdlib and spyrig.codes only."""
from __future__ import annotations

import contextlib, json, os, re, time
from datetime import datetime
from pathlib import Path

from spyrig.codes import no_codes


# ---------- where Claude Code keeps things (its own overrides honoured, as bin/spyrig does) ----------
class TerminalWrites:
    """What writes to the terminal does so inside whole(): a Ctrl+Z that comes meanwhile waits for its end (later()), as
    its handler writes there too, and Python refuses a write begun inside another's flush (RuntimeError: reentrant
    call), which ended the app. Signal handlers run in the main thread, where all of these writes are made."""

    def __init__(self):
        self.depth, self.waiting = 0, None

    @contextlib.contextmanager
    def whole(self):
        self.depth += 1
        try:
            yield
        finally:
            self.depth -= 1
            if not self.depth and self.waiting is not None:
                act, self.waiting = self.waiting, None
                act()

    def later(self, act) -> bool:
        """Have `act` run when the write going on ends; False: there is none."""
        if self.depth:
            self.waiting = act
        return bool(self.depth)


TERMINAL = TerminalWrites()


def claude_dir() -> Path:
    """Claude Code's config folder: $CLAUDE_CONFIG_DIR when set, else ~/.claude. Transcripts (projects/), the user
    settings.json and the dashboard's own files (agent-dashboard/) live under it."""
    env = os.environ.get("CLAUDE_CONFIG_DIR")
    return Path(env).expanduser() if env else Path.home() / ".claude"


def dash_dir() -> Path:
    """The dashboard's own folder (events, prefs, rate limits, status-line context): <config folder>/agent-dashboard."""
    return claude_dir() / "agent-dashboard"


def claude_tmp_roots() -> list[Path]:
    """Where Claude Code keeps sessions' tasks/ folders: <temp>/claude-<uid>, the temp folder being
    $CLAUDE_CODE_TMPDIR when set, else /tmp (Claude Code's default on Linux) and also $TMPDIR when that differs.
    The first one is where a session found only by its transcript is placed."""
    env = os.environ.get("CLAUDE_CODE_TMPDIR")
    out: list[Path] = []
    for base in ([env] if env else ["/tmp", os.environ.get("TMPDIR") or ""]):
        p = Path(base).expanduser() / f"claude-{os.getuid()}" if base else None
        if p is not None and p not in out:
            out.append(p)
    return out

_MANIFEST: list = []


def plugin_manifest() -> dict:
    """The plugin manifest beside the app (.claude-plugin/plugin.json), read once; {} when it cannot be read."""
    if not _MANIFEST:
        try:
            raw = json.loads((Path(__file__).resolve().parents[2] / ".claude-plugin" / "plugin.json").read_text("utf-8"))
        except (OSError, ValueError):
            raw = {}
        _MANIFEST.append(raw if isinstance(raw, dict) else {})
    return _MANIFEST[0]


def plugin_version() -> str:
    """spyrig's version, from the plugin manifest; "?" when it has none."""
    v = plugin_manifest().get("version")
    return v if isinstance(v, str) and v else "?"


def hms(t: float | None) -> str:
    return datetime.fromtimestamp(t).strftime("%H:%M:%S") if t else "--:--:--"


def local_hms(iso: str) -> str:
    """An ISO timestamp as local HH:MM:SS ("" when it does not parse). From epoch() (parsed once per string, cached)
    and time.localtime, which follows TZ / tzset like datetime.astimezone() did, at a fraction of the cost."""
    if not isinstance(iso, str):   # as before: a timestamp that is not a string fails the entry (str methods)
        raise AttributeError("timestamp is not a string")
    t = epoch(iso)
    return "" if t is None else time.strftime("%H:%M:%S", time.localtime(t))


def ago(seconds: float) -> str:
    s = int(max(0, seconds))
    return f"{s}s" if s < 60 else f"{s // 60}m" if s < 3600 else f"{s // 3600}h{s % 3600 // 60:02d}m"


def bar(frac: float, width: int = 16, full: str = "█", empty: str = "░") -> str:
    n = round(max(0.0, min(1.0, frac)) * width)
    return full * n + empty * (width - n)

# "Resource limits". capped (the default): the caps below; uncapped: none of them. The
# Dashboard sets it (set_limits) on every data refresh, so the readers here (Transcript, LogTail, FileView, Usage) see it.
LIMITS = ("capped", "uncapped")
UNCAPPED = False


def set_limits(mode: str) -> None:
    global UNCAPPED
    UNCAPPED = mode == "uncapped"


def poll_safe(reader) -> None:
    """reader.poll(), where the file may be deleted between its stat and its open (a session's folder going away)."""
    try:
        reader.poll()
    except OSError:
        pass


def mtime_of(path: Path) -> float:
    """A file's mtime, 0 when it is gone."""
    try:
        return path.stat().st_mtime
    except OSError:
        return 0


READ_BLOCK = 8 * 1024 * 1024   # bytes a transcript is read in at a time (a first read of a big one)


def clip(v: str, limit: int) -> str:
    return v if len(v) <= limit else v[:limit] + f"\n… ({len(v) - limit} more characters)"


def tilde(v: str) -> str:
    """The home folder as ~ in a title or a step: shorter, and the user name stays out of screenshots and the film
    (owner screenshot: `cd /home/<user>/...` rows). A process window's details keep the real path."""
    home = os.path.expanduser("~").rstrip("/")
    if not home or home == "~":
        return v
    return re.sub(r"(?<![\w/.-])" + re.escape(home) + r"(?![\w.-])", "~", v)


def one_line(v: str, limit: int = 160) -> str:
    """Tool inputs can be whole documents (an issue description, a file); a step is one line."""
    v = " ".join(no_codes(str(v)).split())
    return v if len(v) <= limit else v[: limit - 1] + "…"


def _number(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)
ASK_TOOL = "AskUserQuestion"
BLINK = 0.5   # seconds per half-cycle while a question waits
UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")


_EPOCHS: dict[str, float | None] = {}   # "…Z" timestamps parsed already (a transcript entry's is read 3 or 4 times)


def epoch(iso) -> float | None:
    if not isinstance(iso, str) or not iso:
        return None
    if iso[-1] == "Z":   # an explicit UTC time: the same instant whatever the time zone, so it can be cached
        try:
            return _EPOCHS[iso]
        except KeyError:
            pass
        if len(_EPOCHS) > 65536:
            _EPOCHS.clear()
        try:
            t = datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp()
        except ValueError:
            t = None
        _EPOCHS[iso] = t
        return t
    try:
        return datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def transcript_of(sess: Path) -> Path:
    return claude_dir() / "projects" / sess.parent.name / f"{sess.name}.jsonl"


def last_activity(sess: Path) -> float:
    try:
        times = [mtime_of(p) for p in (sess / "tasks").glob("*.output")]
    except OSError:   # the folder went away while it was listed
        times = []
    return max([*times, mtime_of(transcript_of(sess)), 0.0])
