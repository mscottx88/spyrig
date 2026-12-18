"""CPU, memory, disk and load (SysStats, parse_*), and the plan usage windows' file (rate limits)."""
from __future__ import annotations

import json, os, time
from pathlib import Path
from rich.text import Text
from spyrig.common import dash_dir, _number
from spyrig.theme import icon_sp


RATE_FILE_ENV = "SPYRIG_RATE"


def rate_file() -> Path:
    return Path(os.environ.get(RATE_FILE_ENV) or dash_dir() / "rate-limits.json")


def read_rate_limits(now: float, path: Path | None = None) -> list[tuple[str, float, float]] | None:
    """[(label, used %, seconds to reset)] from what spyrig/statusline.py saved, windows already reset dropped;
    None when the file is missing (the status line script is not installed)."""
    try:
        raw = json.loads(Path(path or rate_file()).read_text())
    except (OSError, ValueError):
        return None
    rl = raw.get("rate_limits") if isinstance(raw, dict) else None
    out = []
    for key, label in (("five_hour", "5h"), ("seven_day", "7d")):
        w = rl.get(key) if isinstance(rl, dict) else None
        if isinstance(w, dict) and _number(w.get("used_percentage")) and _number(w.get("resets_at")) and w["resets_at"] > now:
            out.append((label, float(w["used_percentage"]), w["resets_at"] - now))
    return out


# ---------- system indicators (stdlib only: /proc and statvfs, read once per refresh) ----------
SYSTEM = ("all", "header", "off")   # the setting: header + boxes, header only, off


def parse_cpu(stat_text: str) -> tuple[int, int] | None:
    """(busy, total) jiffies from /proc/stat's first `cpu` line (idle and iowait are not busy)."""
    for line in stat_text.splitlines():
        if line.startswith("cpu "):
            try:
                v = [int(x) for x in line.split()[1:9]]
            except ValueError:
                return None
            v += [0] * (8 - len(v))
            total = sum(v)
            return total - v[3] - v[4], total
    return None


def cpu_percent(prev: tuple[int, int] | None, cur: tuple[int, int] | None) -> float | None:
    """% busy between two samples; None without two samples or when no time passed."""
    if not prev or not cur or cur[1] <= prev[1]:
        return None
    return max(0.0, min(100.0, 100.0 * (cur[0] - prev[0]) / (cur[1] - prev[1])))


def parse_meminfo(text: str) -> tuple[int, int] | None:
    """(used, total) bytes: MemTotal − MemAvailable."""
    kb = {}
    for line in text.splitlines():
        k, _, rest = line.partition(":")
        if k in ("MemTotal", "MemAvailable") and rest.split():
            try:
                kb[k] = int(rest.split()[0])
            except ValueError:
                return None
    if "MemTotal" not in kb or "MemAvailable" not in kb or kb["MemTotal"] <= 0:
        return None
    return (kb["MemTotal"] - kb["MemAvailable"]) * 1024, kb["MemTotal"] * 1024


def parse_loadavg(text: str) -> float | None:
    try:
        return float(text.split()[0])
    except (ValueError, IndexError):
        return None


def disk_percent(path: str) -> float | None:
    """% used of the filesystem holding `path`, as df counts it (used over used + available to users)."""
    try:
        s = os.statvfs(path)
    except OSError:
        return None
    used = (s.f_blocks - s.f_bfree) * s.f_frsize
    avail = s.f_bavail * s.f_frsize
    return 100.0 * used / (used + avail) if used + avail > 0 else None


def sys_level(kind: str, pct: float) -> str:
    """The theme role for a reading: cpu warns at 85 %; memory and disk warn at 85 %, fail at 95 %."""
    if kind != "cpu" and pct >= 95:
        return "fail"
    return "warn" if pct >= 85 else "fg"


def gib(n: float) -> str:
    g = n / 2 ** 30
    return f"{g:.1f}" if g < 100 else f"{g:.0f}"


def size(n: float) -> str:
    """RSS: 820M · 1.2G"""
    return f"{gib(n)}G" if n >= 2 ** 30 else f"{n / 2 ** 20:.0f}M"


def parse_pid_stat(text: str) -> tuple[int, int, int] | None:
    """(ppid, utime + stime, starttime) jiffies from a /proc/<pid>/stat line."""
    try:
        f = text.rsplit(")", 1)[1].split()
        return int(f[1]), int(f[11]) + int(f[12]), int(f[19])
    except (IndexError, ValueError):
        return None


def parse_vmrss(text: str) -> int:
    """Bytes from /proc/<pid>/status's VmRSS (0 when absent: a kernel thread or a zombie)."""
    for line in text.splitlines():
        if line.startswith("VmRSS:"):
            try:
                return int(line.split()[1]) * 1024
            except (IndexError, ValueError):
                return 0
    return 0


def descendants(roots, children: dict[int, list[int]]) -> set[int]:
    out, todo = set(), list(roots)
    while todo:
        p = todo.pop()
        if p in out:
            continue
        out.add(p)
        todo.extend(children.get(p, []))
    return out


class SysStats:
    """Machine figures for the header and per-process CPU/RSS for boxes with real PIDs. CPU is the change
    since the previous sample, so the first sample has none."""

    def __init__(self, proc: Path = Path("/proc"), home: str | None = None, windows_drive: str = "/mnt/c"):
        self.proc, self.home, self.win = proc, home or str(Path.home()), windows_drive
        self.prev_cpu = None
        self.cpu = self.load = self.disk = self.win_disk = None
        self.mem: tuple[int, int] | None = None
        self.prev_ticks: dict[int, int] = {}
        self.prev_t: float | None = None
        self.btime = 0
        self.clk = os.sysconf("SC_CLK_TCK")
        # the Windows drive under WSL2: only when it is mounted and answers fast (it is a network-style mount)
        self.win_ok = None

    def read(self, name: str) -> str:
        try:
            return (self.proc / name).read_text()
        except OSError:
            return ""

    def sample(self) -> None:
        stat = self.read("stat")
        cur = parse_cpu(stat)
        self.cpu = cpu_percent(self.prev_cpu, cur)
        self.prev_cpu = cur or self.prev_cpu
        for line in stat.splitlines():
            if line.startswith("btime"):
                try:
                    self.btime = int(line.split()[1])
                except (IndexError, ValueError):
                    pass
        self.load = parse_loadavg(self.read("loadavg"))
        self.mem = parse_meminfo(self.read("meminfo"))
        self.disk = disk_percent(self.home)
        if self.win_ok is None:
            t0 = time.monotonic()
            self.win_ok = os.path.ismount(self.win) and disk_percent(self.win) is not None and time.monotonic() - t0 < 0.05
        self.win_disk = disk_percent(self.win) if self.win_ok else None

    def forms(self, th: dict, icons: str = "symbols", style: str = "numbers", meter=None) -> list[Text]:
        """The header segment, fullest first: drop the load average, then the Windows drive, then (bars) the bars, then
        the labels (cpu, mem, disk; the Windows drive under WSL2 is "C: drive", always labelled). `style` is the System
        style setting: numbers (memory as used/total), percent, or bars (meter(fraction, kind, role) -> Text, the ctx
        gauge's short bar, before each percent)."""
        parts = []   # (label, kind, percent, numbers text)
        if self.cpu is not None:
            parts.append((icon_sp("cpu", icons), "cpu", self.cpu, f"{self.cpu:.0f}%"))
        if self.load is not None:
            parts.append(("load ", "load", None, f"{self.load:.1f}"))
        if self.mem is not None:
            used, total = self.mem
            parts.append((icon_sp("mem", icons), "mem", 100 * used / total, f"{gib(used)}/{gib(total)}G"))
        if self.disk is not None:
            parts.append((icon_sp("disk", icons), "disk", self.disk, f"{self.disk:.0f}%"))
        if self.win_disk is not None:
            parts.append(("C: drive ", "win", self.win_disk, f"{self.win_disk:.0f}%"))

        def build(drop: set, labels: bool, bars: bool) -> Text:
            t = Text()
            for label, kind, pct, numbers in parts:
                if kind in drop:
                    continue
                if t.cell_len:
                    t.append(" · " if kind != "load" else " ", style=th["dim"])
                if labels or kind == "win":
                    t.append(label, style=th["dim"])
                if pct is None:
                    t.append(numbers, style=th["dim"])
                    continue
                role = th[sys_level("disk" if kind == "win" else kind, pct)]
                if bars and meter is not None:
                    t.append_text(meter(pct / 100, kind, role))
                    t.append(" ")
                t.append(numbers if style == "numbers" else f"{pct:.0f}%", style=role)
            return t

        steps = [(set(), True, True), ({"load"}, True, True), ({"load", "win"}, True, True)]
        if style == "bars":   # narrower: the percents without their bars
            steps += [({"load", "win"}, True, False)]
        steps += [({"load", "win"}, False, False)]
        out = []
        for drop, labels, bars in steps:
            t = build(drop, labels, bars and style == "bars")
            if t.cell_len and (not out or t.plain != out[-1].plain):
                out.append(t)
        return out

    def proc_figures(self, roots: dict[str, list[int]], now: float | None = None) -> dict[str, tuple[float | None, int]]:
        """node id -> (CPU % since the last sample, RSS bytes), summed over each root process and its descendants.
        Vanished processes count as nothing; a node none of whose processes is left gets no figures."""
        now = time.time() if now is None else now
        table: dict[int, tuple[int, int, int]] = {}
        base = str(self.proc)
        try:
            names = os.listdir(base)   # strings, not a Path per process: this runs every refresh
        except OSError:
            names = []
        for name in names:
            if not name.isdigit():
                continue
            try:
                with open(f"{base}/{name}/stat") as f:
                    row = parse_pid_stat(f.read())
            except OSError:
                continue
            if row is not None:
                table[int(name)] = row
        children: dict[int, list[int]] = {}
        for pid, (ppid, _, _) in table.items():
            children.setdefault(ppid, []).append(pid)
        out = {}
        dt = now - self.prev_t if self.prev_t is not None else 0
        for nid, pids in roots.items():
            tree = {p for p in descendants([p for p in pids if p in table], children) if p in table}
            if not tree:
                continue
            cpu = None
            if dt > 0:
                ticks = 0
                for p in tree:
                    started = self.btime + table[p][2] / self.clk
                    before = self.prev_ticks.get(p, 0 if started >= self.prev_t else table[p][1])
                    ticks += table[p][1] - before
                cpu = max(0.0, 100.0 * ticks / self.clk / dt)
            rss = 0
            for p in tree:
                try:
                    rss += parse_vmrss((self.proc / str(p) / "status").read_text())
                except OSError:
                    pass
            out[nid] = (cpu, rss)
        self.prev_ticks = {p: row[1] for p, row in table.items()}
        self.prev_t = now
        return out
