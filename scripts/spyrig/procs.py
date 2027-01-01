"""The machine: /proc (proc_scan, live_session_ids, open_files, children), locks and the test lock, a session's state
from its transcript's tail, stories, and acting on the host (editor, clipboard)."""
from __future__ import annotations

import json, os, re, subprocess, sys, time
import base64, platform, shutil
from pathlib import Path
from spyrig.codes import no_codes
from spyrig.common import tilde, one_line, ASK_TOOL, TERMINAL, UUID, transcript_of, last_activity


PROC_TTL = 0.15   # seconds one walk of /proc serves: a refresh's readers share it (refreshes are 0.25 s apart or more)
_proc_walk: dict = {}   # {"at": monotonic time, "procs": proc_scan()'s result, and what was derived from it}


def proc_scan() -> dict[int, tuple[bool, bytes, list[str]]]:
    """pid -> (this user's process, its command line, where each open fd points) for every process, from one walk of
    /proc shared by the readers of one refresh (live_session_ids, open_files, proc_cmdlines: they each walked it,
    with a Path per entry, ~15 ms a refresh). The fds are read for this user's processes and for Claude Code's."""
    now = time.monotonic()
    if _proc_walk and now - _proc_walk["at"] < PROC_TTL:
        return _proc_walk["procs"]
    uid, procs = os.getuid(), {}
    try:
        names = os.listdir("/proc")
    except OSError:
        names = []
    for name in names:
        if not name.isdigit():
            continue
        base = "/proc/" + name
        try:
            own = os.stat(base).st_uid == uid
            with open(base + "/cmdline", "rb") as f:
                cmd = f.read()
        except OSError:
            continue   # gone (or not ours to read)
        links: list[str] = []
        if own or b"claude" in cmd.lower():
            fd_dir = base + "/fd/"
            try:
                fds = os.listdir(fd_dir)
            except OSError:
                fds = []
            for fd in fds:
                try:
                    links.append(os.readlink(fd_dir + fd))
                except OSError:
                    pass
        procs[int(name)] = (own, cmd, links)
    _proc_walk.clear()
    _proc_walk.update(at=now, procs=procs)
    return procs


def _proc_derived(key: str, make):
    """What a reader derives from the current walk, made once per walk (callers get the same object: never change it)."""
    procs = proc_scan()
    if key not in _proc_walk:
        _proc_walk[key] = make(procs)
    return _proc_walk[key]


def live_session_ids() -> set[str]:
    """Session ids some running Claude Code process holds open (its transcript or tasks files)."""
    def make(procs):
        ids: set[str] = set()
        for own, cmd, links in procs.values():
            if b"claude" in cmd.lower():
                for link in links:
                    ids.update(UUID.findall(link))
        return ids
    return set(_proc_derived("live", make))


QUIET = 120   # seconds without output before a running process counts as inactive


def open_files() -> dict[str, list[int]]:
    """Resolved path -> pids of this user's processes that hold it open (a pid once per fd, as before)."""
    def make(procs):
        held: dict[str, list[int]] = {}
        for pid, (own, _cmd, links) in procs.items():
            if own:
                for link in links:
                    held.setdefault(link, []).append(pid)
        return held
    return _proc_derived("held", make)


def proc_cmdlines() -> dict[int, bytes]:
    """pid -> command line of this user's processes that run a shell command the way Claude Code's Bash and Monitor
    tools do (`bash -c "source <snapshot> ... eval '<command>' ..."`)."""
    return _proc_derived("evals", lambda procs: {pid: cmd for pid, (own, cmd, _l) in procs.items() if own and b"eval '" in cmd})


def command_pids(command: str, cmdlines: dict[int, bytes]) -> list[int]:
    """The processes running this tool command (a monitor has no output file held open, so this is how it is
    seen alive): its text, single-quoted as the harness passes it to `eval`, in their command line."""
    if not command.strip():
        return []
    needle = ("eval '" + command.replace("'", "'\\''") + "'").encode()[:400]
    return sorted(pid for pid, raw in cmdlines.items() if needle in raw)


def queued_on_lock(pids: list[int]) -> bool:
    """One of these processes is test-lock.sh still blocked in its `flock` child."""
    for pid in pids:
        try:
            argv = Path(f"/proc/{pid}/cmdline").read_bytes()
        except OSError:
            continue
        if b"test-lock.sh" in argv and any(comm(c) == "flock" for c in children(Path(f"/proc/{pid}"))):
            return True
    return False


def tail_memo(fn):
    """A transcript reader whose answer depends only on the file's bytes, remembered while the file's size, mtime and
    inode stay: the other sessions' transcripts are asked about on every refresh (a 256 KB tail parsed each time)."""
    memo: dict = {}

    def wrapper(transcript):
        try:
            st = os.stat(transcript)
        except OSError:
            return fn(transcript)
        sig, key = (st.st_size, st.st_mtime_ns, st.st_ino), str(transcript)
        hit = memo.get(key)
        if hit is not None and hit[0] == sig:
            return hit[1]
        v = fn(transcript)
        if len(memo) >= 512:
            memo.clear()
        memo[key] = (sig, v)
        return v
    wrapper.__name__, wrapper.__doc__, wrapper.__wrapped__ = fn.__name__, fn.__doc__, fn
    wrapper.cache_clear = memo.clear
    return wrapper


@tail_memo
def last_turn_ended(transcript: Path) -> bool:
    """True when the transcript's last message is the assistant's text: the turn is over."""
    try:
        with transcript.open("rb") as f:
            f.seek(max(0, transcript.stat().st_size - 256 * 1024))
            tail = f.read().split(b"\n")
    except OSError:
        return False
    for raw in reversed(tail):
        try:
            m = (json.loads(raw).get("message") or {})
        except ValueError:
            continue
        role, c = m.get("role"), m.get("content")
        if role not in ("assistant", "user"):
            continue
        if role == "user":
            return False   # a prompt or a tool result: the model is working on it
        kinds = {b.get("type") for b in c} if isinstance(c, list) else {"text"}
        return "tool_use" not in kinds and "text" in kinds
    return False


@tail_memo
def pending_question(transcript: Path) -> bool:
    """True when the transcript's tail holds an AskUserQuestion call that has no result yet."""
    try:
        with transcript.open("rb") as f:
            f.seek(max(0, transcript.stat().st_size - 256 * 1024))
            tail = f.read()
    except OSError:
        return False
    if ASK_TOOL.encode() not in tail:
        return False
    asked: list[str] = []
    answered: set[str] = set()
    for raw in tail.split(b"\n"):
        try:
            c = (json.loads(raw).get("message") or {}).get("content")
        except (ValueError, AttributeError):
            continue
        for b in c if isinstance(c, list) else []:
            if not isinstance(b, dict):
                continue
            if b.get("type") == "tool_use" and b.get("name") == ASK_TOOL:
                asked.append(b.get("id", ""))
            elif b.get("type") == "tool_result":
                answered.add(b.get("tool_use_id", ""))
    return any(a not in answered for a in asked)


def session_state(sess: Path, live: set[str], now: float) -> str:
    """asking (a question waits for you) · active · input (waiting for input) · idle (inactive) · dead."""
    if sess.name not in live:
        return "dead"
    transcript = transcript_of(sess)
    if pending_question(transcript):
        return "asking"
    quiet = now - last_activity(sess)
    if not last_turn_ended(transcript) or quiet < 60:
        return "active"
    return "input" if quiet < 30 * 60 else "idle"


STORY_KEY = re.compile(r"(?<![\d.])(?<!\d-)(\d{1,3}-\d{1,3})(?![\d.]|-\d)")
REPO_WORD = re.compile(r"\b(api|web)\b", re.I)
FIBONACCI = (1, 2, 3, 5, 8, 13, 21, 34, 55, 89, 144, 233)
GATE_WORD = re.compile(r"gate|\btests?\b|test:|e2e|playwright|vitest|pytest|unittest", re.I)   # a finish alert says "gate"


def story_key(text: str) -> str:
    """`54-17` in an agent's description ("Review API 54-20 (Sonnet)" -> "API 54-20"); "" when it names none.
    Epic numbers repeat across repos, so a lone "API" or "web" in the text qualifies the key."""
    m = STORY_KEY.search(text or "")
    if not m:
        return ""
    repos = {r.lower() for r in REPO_WORD.findall(text)}
    return ({"api": "API ", "web": "web "}[repos.pop()] if len(repos) == 1 else "") + m.group(1)


def story_points(agent_hours: float) -> int:
    """1 point = 10 agent-hours, rounded up to the next Fibonacci number, at least 1."""
    need = agent_hours / 10
    return next((f for f in FIBONACCI if f >= need), FIBONACCI[-1])


def proc_start(pid_dir: Path, proc_stat: Path = Path("/proc/stat")) -> float | None:
    """Epoch at which a process started (/proc/<pid>/stat field 22 over the boot time), None if it is gone."""
    try:
        start = int((pid_dir / "stat").read_text().rsplit(")", 1)[1].split()[19])
        btime = next(int(l.split()[1]) for l in proc_stat.read_text().splitlines() if l.startswith("btime"))
        return btime + start / os.sysconf("SC_CLK_TCK")
    except (OSError, ValueError, IndexError, StopIteration):
        return None


def last_line(path: str | None, limit: int = 100) -> str:
    """The last non-empty line of a file (its last 4 KB read), terminal codes dropped; never from a .env* file."""
    if not path:
        return ""
    p = Path(path)
    try:
        if p.name.startswith(".env") or p.resolve().name.startswith(".env"):
            return ""
        with p.open("rb") as f:
            f.seek(max(0, p.stat().st_size - 4096))
            tail = f.read().decode("utf-8", "replace")
    except OSError:
        return ""
    for line in reversed(tail.splitlines()):
        line = no_codes(line).replace("\r", "").strip()
        if line:
            return one_line(line, limit)
    return ""


def children(pid_dir: Path) -> list[str]:
    try:
        return (pid_dir / "task" / pid_dir.name / "children").read_text().split()
    except OSError:
        return []


def comm(pid: str) -> str:
    try:
        return Path(f"/proc/{pid}/comm").read_text().strip()
    except OSError:
        return ""


def cwd_name(pid_dir: Path) -> str:
    try:
        return os.path.basename(os.readlink(pid_dir / "cwd"))
    except OSError:
        return "?"


AGENT_ENV = (b"SPYRIG_AGENT=",)   # a test-lock process's name


def agent_env(pid_dir: Path) -> str:
    """The name a process gives itself for the test-lock queue: $SPYRIG_AGENT."""
    try:
        env = (pid_dir / "environ").read_bytes().split(b"\0")
    except OSError:
        return ""
    for name in AGENT_ENV:
        for kv in env:
            if kv.startswith(name):
                return kv[len(name):].decode("utf-8", "replace")
    return ""


def open_in_editor(path: Path) -> bool:
    """Open a file in VS Code (`code -g <path>`; in WSL the `code` on PATH opens it through the remote). False when
    there is no `code` on PATH or it could not start."""
    exe = shutil.which("code")
    if not exe:
        return False
    try:
        subprocess.Popen([exe, "-g", str(path)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        return False
    return True


def is_wsl() -> bool:
    return bool(os.environ.get("WSL_DISTRO_NAME")) or "microsoft" in platform.release().lower()


def osc52(text: str) -> str:
    """The OSC 52 sequence that sets the system clipboard (xterm.js, so VS Code's terminal, honours it)."""
    return "\x1b]52;c;" + base64.b64encode(text.encode()).decode("ascii") + "\x07"


def copy_to_clipboard(text: str, out=None) -> None:
    """Copy through the terminal (OSC 52, written past rich's stdout capture), and in WSL also through clip.exe
    (UTF-16 with a BOM, so non-ASCII text survives), so it lands even where the terminal ignores OSC 52."""
    out = out or sys.__stdout__
    try:
        with TERMINAL.whole():
            out.write(osc52(text))
            out.flush()
    except (OSError, ValueError, AttributeError):
        pass
    if is_wsl() and (clip := shutil.which("clip.exe")):
        try:
            subprocess.run([clip], input=("\ufeff" + text).encode("utf-16-le"), timeout=5,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except (OSError, subprocess.SubprocessError):
            pass


def test_lock_file() -> Path:
    """The test lock's file: $SPYRIG_TEST_LOCK, else the default."""
    return Path(os.environ.get("SPYRIG_TEST_LOCK") or "/tmp/spyrig-tests.lock")


def scan_test_lock(proc: Path = Path("/proc")) -> list[tuple]:
    """Every test-lock.sh process under `proc`: (mode, who, what, age in s or None, queued). It blocks in a child
    `flock` while it waits, so no such child means it holds the lock; its start time is when it began to wait.
    Undecodable argv or environ bytes are replaced, never raised; a process that goes mid-scan is skipped."""
    out = []
    for pid_dir in proc.glob("[0-9]*"):
        try:
            argv = (pid_dir / "cmdline").read_bytes().split(b"\0")
        except OSError:
            continue
        i = next((k for k, a in enumerate(argv[:2]) if a.endswith(b"test-lock.sh")), None)
        if i is None:
            continue
        mode = argv[i + 1].decode("utf-8", "replace") if len(argv) > i + 1 else "?"
        who = agent_env(pid_dir) or cwd_name(pid_dir)
        what = one_line(tilde(" ".join(a.decode("utf-8", "replace") for a in argv[i + 2:] if a)), 200)
        started = proc_start(pid_dir, proc / "stat")
        age = time.time() - started if started is not None else None
        kids = children(pid_dir)
        queued = any(_comm_at(proc, c) == "flock" for c in kids)
        out.append((mode, who, what, age, queued))
    return out


def _comm_at(proc: Path, pid: str) -> str:
    try:
        return (proc / pid / "comm").read_text().strip()
    except OSError:
        return ""
