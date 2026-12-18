"""ETA for a counted progress bar (a Playwright log's done/total): from the current rate, and from how long the
last completed run of the same command took, kept in a small JSON history.

Standard library only; the dashboard calls it. The history lives next to the saved settings
(~/.claude/agent-dashboard/eta-history.json, or beside $SPYRIG_PREFS; $SPYRIG_ETA_HISTORY names the file itself).
It holds, per command, the start time, duration and item count of its last few completed runs; never output."""
from __future__ import annotations

import json, os, re, tempfile
from pathlib import Path

HISTORY_ENV = "SPYRIG_ETA_HISTORY"
KEEP = 5            # completed runs kept per command
MAX_KEYS = 200      # commands kept (the oldest-used are dropped)
MIN_FRAC = 0.05     # no ETA before 5 % of the items are counted
HIST_FRAC = 0.10    # the last run's duration is preferred once 10 % are counted
MIN_RATE_SECS = 20  # the rate needs this long between its first and latest sample...
MIN_RATE_ITEMS = 3  # ...and this many items counted in between
SCALE = (0.5, 2.0)  # a last run whose item count differs by more than this factor is a different run: not used
COMPLETE = 0.95     # a run counts as complete (worth remembering) once this share of its items were counted

# timestamps, pids and commit shas in a log name or command (gate-web-bbf7946c.log, run-20261130-1412.log) vary per
# run; they are folded so two runs of the same command share a key
VARYING = re.compile(r"\b(?=[0-9a-f]*\d)[0-9a-f]{7,40}\b|\d{4,}")


def history_path(prefs: Path | None = None) -> Path:
    """$SPYRIG_ETA_HISTORY, else eta-history.json beside the saved settings file."""
    if os.environ.get(HISTORY_ENV):
        return Path(os.environ[HISTORY_ENV])
    base = prefs.parent if prefs is not None else Path.home() / ".claude/agent-dashboard"
    return base / "eta-history.json"


def run_key(log: Path | None, command: str) -> str:
    """The identity two runs of one command share: the log's file name when it writes one, else the command text."""
    if log is not None:
        return "log:" + VARYING.sub("#", log.name)
    return "cmd:" + VARYING.sub("#", " ".join((command or "").split()))[:300]


class History:
    """Completed runs per key, read lazily and again when another dashboard rewrote the file."""

    def __init__(self, path: Path):
        self.path, self.runs, self._mtime = path, {}, None

    def _load(self) -> None:
        try:
            mtime = self.path.stat().st_mtime
        except OSError:
            if self._mtime is not None:   # deleted since it was read; never read: keep what this run learned
                self.runs, self._mtime = {}, None
            return
        if mtime == self._mtime:
            return
        try:
            data = json.loads(self.path.read_text())
        except (OSError, ValueError):
            data = {}
        runs = data.get("runs") if isinstance(data, dict) else None
        self.runs = {k: [r for r in v if _valid(r)] for k, v in runs.items() if isinstance(v, list)} \
            if isinstance(runs, dict) else {}
        self._mtime = mtime

    def last(self, key: str) -> dict | None:
        """The most recent completed run of this command: {started, duration, total}."""
        self._load()
        runs = self.runs.get(key)
        return runs[-1] if runs else None

    def record(self, key: str, started: float, duration: float, total: int, save: bool = True) -> bool:
        """Remember a completed run (once per start time); False when it was already known or is not usable."""
        if started <= 0 or duration <= 0 or total <= 0:
            return False
        self._load()
        runs = self.runs.setdefault(key, [])
        if any(abs(r["started"] - started) < 1 for r in runs):
            return False
        runs.append({"started": round(started, 3), "duration": round(duration, 1), "total": int(total)})
        runs.sort(key=lambda r: r["started"])
        del runs[:-KEEP]
        if len(self.runs) > MAX_KEYS:
            for k in sorted(self.runs, key=lambda k: self.runs[k][-1]["started"] if self.runs[k] else 0)[:len(self.runs) - MAX_KEYS]:
                del self.runs[k]
        if save:
            self.save()
        return True

    def save(self) -> None:
        """Write atomically (a temp file renamed over it); a failure is ignored (the ETA is only a nicety)."""
        tmp = None
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(prefix=".eta-", dir=self.path.parent)
            with os.fdopen(fd, "w") as f:
                json.dump({"version": 1, "runs": self.runs}, f, indent=1, sort_keys=True)
            os.replace(tmp, self.path)
            self._mtime = self.path.stat().st_mtime
        except OSError:
            if tmp:
                try:
                    os.unlink(tmp)
                except OSError:
                    pass


def _valid(r) -> bool:
    return isinstance(r, dict) and all(isinstance(r.get(k), (int, float)) and not isinstance(r.get(k), bool)
                                       for k in ("started", "duration", "total"))


class Rate:
    """The first sample seen of one running count, so the rate needs no start time (the dashboard may start
    mid-run, or the counted part may begin late in the command)."""

    def __init__(self):
        self.t0 = self.d0 = self.total = None

    def update(self, now: float, done: int, total: int) -> None:
        if self.t0 is None or total != self.total or done < self.d0:   # a new count began (or the log was reset)
            self.t0, self.d0, self.total = now, done, total

    def seconds_left(self, now: float, done: int, total: int) -> float | None:
        if self.t0 is None:
            return None
        dt, dd = now - self.t0, done - self.d0
        if dt < MIN_RATE_SECS or dd < MIN_RATE_ITEMS:
            return None
        return (total - done) * dt / dd


def estimate(now: float, done: int, total: int, started: float, rate: Rate | None, last: dict | None) -> float | None:
    """Seconds left, or None while there is nothing sensible to say: no count, finished, under MIN_FRAC done, or no
    rate yet and no usable last run. The last run (scaled to this run's item count) wins once HIST_FRAC is done
    and the run is still inside it; past it, or without one, the current rate."""
    if total <= 0 or done <= 0 or done >= total:
        return None
    frac = done / total
    if frac < MIN_FRAC:
        return None
    if last and started > 0 and frac >= HIST_FRAC:
        scale = total / last["total"] if last.get("total") else 1.0
        if SCALE[0] <= scale <= SCALE[1]:
            left = last["duration"] * scale - (now - started)
            if left > 0:
                return left
    return rate.seconds_left(now, done, total) if rate is not None else None


def fmt(seconds: float | None) -> str:
    """`ETA ~4m`, `ETA ~1h05m`, `ETA <1m`; "" for None."""
    if seconds is None or seconds < 0:
        return ""
    if seconds < 60:
        return "ETA <1m"
    m = round(seconds / 60)
    return f"ETA ~{m}m" if m < 60 else f"ETA ~{m // 60}h{m % 60:02d}m"
