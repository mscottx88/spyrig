"""Cost (PRICES, price_of, money, short_model), the context window and the auto-compact point (Ctx, context_info,
ctx_pct, ctx_level, the Claude settings readers) and a transcript's token Usage."""
from __future__ import annotations

import json, math, os, re
from dataclasses import dataclass
from pathlib import Path
from spyrig import common
from spyrig.codes import json_line
from spyrig.common import claude_dir, dash_dir, READ_BLOCK, one_line, _number, epoch
from spyrig.theme import icon


# ---------- cost estimate ----------
# The one price table. $ per million tokens: (input, output, cache read), Anthropic first-party API rates
# from the claude-api skill (model table cached). Cache writes cost 1.25x input (5-minute TTL)
# or 2x input (1-hour TTL); fast mode (usage.speed "fast") costs 2x; Claude Haiku 5.5 costs 5x above a
# 100K-token prompt. Shown with the cost mark (≈$, 💲, ~$), no "est.": an estimate, since Claude Code subscriptions are not billed per token.
PRICES = {
    "claude-fable-5-2": (8.0, 40.0, 0.20), "claude-mythos-5-2": (8.0, 40.0, 0.20),
    "claude-fable-5-1": (10.0, 50.0, 0.25), "claude-mythos-5-1": (10.0, 50.0, 0.25),
    "claude-fable-5": (10.0, 50.0, 1.00), "claude-mythos-5": (10.0, 50.0, 1.00),
    "claude-opus-5-5": (4.0, 20.0, 0.20), "claude-opus-5": (5.0, 25.0, 0.50),
    "claude-opus-4-8": (5.0, 25.0, 0.50), "claude-opus-4-7": (5.0, 25.0, 0.50), "claude-opus-4-6": (5.0, 25.0, 0.50),
    "claude-sonnet-5-5": (2.0, 10.0, 0.10), "claude-sonnet-5": (2.0, 10.0, 0.20), "claude-sonnet-4-6": (3.0, 15.0, 0.30),
    "claude-haiku-5-5": (0.10, 0.50, 0.01), "claude-haiku-4-5": (1.0, 5.0, 0.10),
}
CACHE_WRITE_5M, CACHE_WRITE_1H, FAST_MULT = 1.25, 2.0, 2.0
LONG_PROMPT = {"claude-haiku-5-5": (100_000, 5.0)}   # model -> (prompt tokens, price multiplier above it)


def price_of(model: str) -> tuple[str, tuple] | None:
    """The table row for a model id (the longest key it starts with; a `[1m]` suffix or a date is ignored). Looked up
    once per model id: a transcript asks for the same few ids on every reply."""
    try:
        return _PRICE_ROWS[model]
    except (KeyError, TypeError):
        pass
    m = (model or "").removesuffix("[1m]")
    keys = [k for k in PRICES if m == k or m.startswith(k + "-") or m.startswith(k + "@")]
    row = (max(keys, key=len), PRICES[max(keys, key=len)]) if keys else None
    if isinstance(model, str) and len(_PRICE_ROWS) < 256:
        _PRICE_ROWS[model] = row
    return row


_PRICE_ROWS: dict[str, tuple[str, tuple] | None] = {}


def reply_cost(model: str, fresh: int, write_5m: int, write_1h: int, read: int, out: int, fast: bool = False) -> float | None:
    """≈ dollars for one reply, or None when the model is not in the table."""
    row = price_of(model)
    if row is None:
        return None
    key, (pin, pout, pread) = row
    mult = FAST_MULT if fast else 1.0
    if key in LONG_PROMPT and fresh + write_5m + write_1h + read > LONG_PROMPT[key][0]:
        mult *= LONG_PROMPT[key][1]
    usd = fresh * pin + write_5m * pin * CACHE_WRITE_5M + write_1h * pin * CACHE_WRITE_1H + read * pread + out * pout
    return usd * mult / 1e6


def money(usd: float, icons: str = "symbols") -> str:
    """≈$12.30 (symbols), 💲12.30 (emoji), ~$12.30 (ascii); whole dollars from $100."""
    return icon("cost", icons) + (f"{usd:,.2f}" if usd < 100 else f"{usd:,.0f}")


def short_model(model: str, effort: str = "") -> str:
    """claude-opus-5-5 + high -> Opus·high (Sonnet, Haiku, Fable, Mythos alike); unknown ids pass through, cut."""
    m = re.match(r"claude-([a-z]+)", (model or "").removesuffix("[1m]"))
    name = m.group(1).capitalize() if m else one_line(model or "", 16)
    return f"{name}·{effort}" if effort and name else name


# ---------- context window and the auto-compact point ----------
# The ctx gauge reads like Claude Code's own "N% until auto-compact": tokens of the last reply / the token count
# where auto-compact fires. Claude Code 2.1.332 (read from its installed binary) computes that point as
#   auto-compact window = CLAUDE_CODE_AUTO_COMPACT_WINDOW, else the settings' autoCompactWindow (modelSettings.<model>
#                         first, then the top level), else a server/model default; clamped to the model's window
#   threshold           = auto-compact window - min(max output tokens, 20k) - 13k
#   % until auto-compact = round((threshold - tokens) / threshold * 100), never below 0
# e.g. Opus 5.5 with autoCompactWindow 500k: 500k - 20k - 13k = 467k (local transcripts auto-compacted at 465.6k-488k).
# The model windows and default max output below are Claude Code 2.1.332's built-in model table (same source).
MODEL_WINDOWS = {
    "claude-3-5-haiku": (200_000, 32_000), "claude-3-5-sonnet": (200_000, 32_000),
    "claude-haiku-5-5": (1_000_000, 128_000),
    "claude-sonnet-4-5": (200_000, 32_000), "claude-sonnet-4-6": (200_000, 32_000),
    "claude-sonnet-5": (1_000_000, 64_000), "claude-sonnet-5-5": (1_000_000, 128_000),
    "claude-opus-4-0": (200_000, 32_000), "claude-opus-4-1": (200_000, 32_000), "claude-opus-4-5": (200_000, 32_000),
    "claude-opus-4-6": (200_000, 64_000), "claude-opus-4-7": (1_000_000, 64_000), "claude-opus-4-8": (1_000_000, 64_000),
    "claude-opus-5": (1_000_000, 64_000), "claude-opus-5-5": (1_000_000, 128_000),
    "claude-fable-5": (1_000_000, 64_000), "claude-fable-5-1": (1_000_000, 64_000), "claude-fable-5-2": (1_000_000, 128_000),
    "claude-mythos-5": (1_000_000, 64_000), "claude-mythos-5-1": (1_000_000, 64_000), "claude-mythos-5-2": (1_000_000, 128_000),
}
CTX_SMALL, CTX_LARGE = 200_000, 1_000_000
COMPACT_RESERVE, COMPACT_BUFFER = 20_000, 13_000   # Claude Code: min(max output, 20k) for the summary, then 13k more
MIN_COMPACT_WINDOW = 100_000                       # Claude Code ignores an autoCompactWindow below this
CLAUDE_SETTINGS_ENV = "SPYRIG_CLAUDE_SETTINGS"    # os.pathsep-separated settings files to read instead ("" = none)
CONTEXT_DIR_ENV = "SPYRIG_CONTEXT"                # the folder spyrig/statusline.py writes per-session context to
ERROR_WINDOW = 15 * 60   # seconds of errors counted on a box
EDIT_TOOLS = {"Edit", "Write", "NotebookEdit", "MultiEdit"}
TS_FIELD = re.compile(rb'"timestamp":\s*"([^"]{10,40})"')
USAGE_KINDS = (b'{"type":"system"', b'{"type":"user"', b'{"type":"assistant"')   # the entries Usage reads (a line led by its type)
IS_ERROR_TRUE = re.compile(rb'"is_error"\s*:\s*true')
CTX_WARN, CTX_FAIL = 0.70, 0.90   # ≥ 70 % warn; > 90 % fail-style (auto-compact is near), of the auto-compact point


def model_key(model: str) -> str | None:
    """The MODEL_WINDOWS key of a model id (`[1m]`, a date, a Bedrock/Vertex prefix or suffix ignored), else None
    (an alias such as `opus`, or a model this table does not know)."""
    m = (model or "").strip().lower().removesuffix("[1m]")
    m = re.sub(r"^(?:[a-z]{2,4}\.)?anthropic\.", "", m)
    m = re.sub(r"(?:-v\d+(?::\d+)?|@\d{8}|-\d{8})+$", "", m)
    return m if m in MODEL_WINDOWS else None


def compact_point(window: int, max_out: int | None = None) -> int:
    """Where Claude Code auto-compacts for an auto-compact window: window - min(max output, 20k) - 13k."""
    return max(1, int(window) - min(max_out or COMPACT_RESERVE, COMPACT_RESERVE) - COMPACT_BUFFER)


@dataclass
class Ctx:
    """The ctx gauge's scale for one transcript."""
    window: int        # the model's context window
    compact_at: int    # tokens where auto-compact fires: the gauge's 100 %
    window_src: str    # "setting" (spyrig's context window) | "status line" | "model table" | "estimate"
    compact_src: str   # "setting" | "autoCompactWindow <file>" | "window" (no autoCompactWindow found)
    compact_window: int = 0   # the auto-compact window the point came from

    def frac(self, tokens: int) -> float:
        return tokens / self.compact_at

    def source(self) -> str:
        """A short note on where the figures came from, for a process window's header."""
        if self.window_src == "setting":
            return "spyrig context window setting"
        if self.compact_src == "window":
            return f"window from {self.window_src}; no autoCompactWindow setting, so the whole window (an estimate)"
        return f"window from {self.window_src}; auto-compact window {compact(self.compact_window)} from {self.compact_src}"


def context_info(model: str, peak: int = 0, override: int | None = None, line_window: int | None = None,
                 compact_window: int | None = None, compact_src: str = "settings") -> Ctx:
    """The gauge's scale. The window: spyrig's own setting (wins over everything, used as the auto-compact
    window too), else the status line's context_window_size (main session), else Claude Code's model table (`[1m]`
    = 1M), else an estimate for a model the table does not know (200k; 1M once a reply went past 200k). The
    auto-compact window: Claude Code's autoCompactWindow setting for the model, clamped to the window, else the
    window. The point is then compact_point()."""
    if override:
        w = int(override)
        return Ctx(w, compact_point(w), "setting", "setting", w)
    key, long = model_key(model), (model or "").endswith("[1m]")
    if line_window:
        window, src = int(line_window), "status line"
    elif key:
        window, src = (CTX_LARGE if long else MODEL_WINDOWS[key][0]), "model table"
    else:
        window, src = (CTX_LARGE if long or peak > CTX_SMALL else CTX_SMALL), "estimate"
    max_out = MODEL_WINDOWS[key][1] if key else None
    if compact_window:
        cw = min(window, int(compact_window))
        return Ctx(window, compact_point(cw, max_out), src, compact_src, cw)
    return Ctx(window, compact_point(window, max_out), src, "window", window)


def ctx_pct(tokens: int, compact_at: int) -> int:
    """The used % Claude Code implies: 100 - its "% until auto-compact", the same expression it evaluates
    (Math.round((threshold - tokens) / threshold * 100), never below 0)."""
    return 100 - max(0, math.floor((compact_at - tokens) / compact_at * 100 + 0.5))


def _window_value(v) -> int | str | None:
    """An autoCompactWindow value: tokens (≥ 100k), "auto", or None when unusable."""
    if isinstance(v, str) and v.strip().lower() == "auto":
        return "auto"
    if isinstance(v, str) and (m := re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*([kKmM]?)\s*", v)):
        v = float(m.group(1)) * {"": 1, "k": 1e3, "m": 1e6}[m.group(2).lower()]
    if _number(v) and v >= MIN_COMPACT_WINDOW:
        return int(v)
    return None


_SETTINGS_CACHE: dict[str, tuple[float, dict]] = {}


def _settings_json(path: Path) -> dict:
    """A settings file's JSON object, cached by mtime ({} when missing or unreadable)."""
    try:
        mt = path.stat().st_mtime
    except OSError:
        return {}
    hit = _SETTINGS_CACHE.get(str(path))
    if hit and hit[0] == mt:
        return hit[1]
    try:
        raw = json.loads(path.read_text())
    except (OSError, ValueError):
        raw = {}
    raw = raw if isinstance(raw, dict) else {}
    _SETTINGS_CACHE[str(path)] = (mt, raw)
    return raw


def claude_settings_files(cwd: str = "") -> list[Path]:
    """Claude Code's settings files in its merge order (later wins): user, then the project's and local ones of
    the session's folder. $SPYRIG_CLAUDE_SETTINGS (os.pathsep-separated; empty = none) replaces the list."""
    env = os.environ.get(CLAUDE_SETTINGS_ENV)
    if env is not None:
        return [Path(p) for p in env.split(os.pathsep) if p]
    files = [claude_dir() / "settings.json"]
    if cwd:
        files += [Path(cwd) / ".claude" / "settings.json", Path(cwd) / ".claude" / "settings.local.json"]
    return files


def settings_compact_window(model: str, cwd: str = "", files: list[Path] | None = None) -> tuple[int | None, str]:
    """(the autoCompactWindow Claude Code's settings give this model, where from) or (None, "") when none does
    (or it is "auto"). Precedence as Claude Code's: env CLAUDE_CODE_AUTO_COMPACT_WINDOW (a settings file's env
    block), then modelSettings.<model>.autoCompactWindow, then the top-level autoCompactWindow; a file with a
    top-level value drops the per-model values of the files before it."""
    key = model_key(model) or (model or "").removesuffix("[1m]")
    env, default, by_model = None, None, {}
    for f in files if files is not None else claude_settings_files(cwd):
        s = _settings_json(f)
        e = s.get("env")
        if isinstance(e, dict) and "CLAUDE_CODE_AUTO_COMPACT_WINDOW" in e:
            env = (_window_value(e["CLAUDE_CODE_AUTO_COMPACT_WINDOW"]), f"env CLAUDE_CODE_AUTO_COMPACT_WINDOW ({f.name})")
        ms = s.get("modelSettings") if isinstance(s.get("modelSettings"), dict) else {}
        mine = {}
        for k, v in ms.items():
            if isinstance(v, dict) and "autoCompactWindow" in v:
                mine[model_key(k) or k] = (_window_value(v["autoCompactWindow"]), f"settings modelSettings ({f.name})")
        if "autoCompactWindow" in s:
            default, by_model = (_window_value(s["autoCompactWindow"]), f"settings autoCompactWindow ({f.name})"), mine
        else:
            by_model.update(mine)
    for v in (env, by_model.get(key), default):
        if v is not None and v[0] is not None:
            return (v[0], v[1]) if v[0] != "auto" else (None, "")
    return None, ""


def context_file(session: str) -> Path:
    return Path(os.environ.get(CONTEXT_DIR_ENV) or dash_dir() / "context") / f"{session}.json"


def read_line_context(session: str, path: Path | None = None) -> dict | None:
    """What spyrig/statusline.py saved for this session ({context_window_size, model_id, ...}), or None (no
    status line ran for it: e.g. the VS Code extension, which may never run the status-line command)."""
    try:
        raw = json.loads(Path(path or context_file(session)).read_text())
    except (OSError, ValueError):
        return None
    if not isinstance(raw, dict) or not _number(raw.get("context_window_size")) or raw["context_window_size"] <= 0:
        return None
    return raw


def ctx_level(frac: float) -> str:
    """The theme role for a context fill (of the auto-compact point): normal (fg), warn (70–90 %), fail (over 90 %)."""
    return "fail" if frac > CTX_FAIL else "warn" if frac >= CTX_WARN else "fg"


def compact(n: int) -> str:
    """12 · 4.2k · 48k · 3.1M · 1.2B"""
    for size, unit in ((10 ** 9, "B"), (10 ** 6, "M"), (10 ** 3, "k")):
        if n >= size:
            v = n / size
            return (f"{v:.1f}".rstrip("0").rstrip(".") if v < 10 else f"{v:.0f}") + unit
    return str(n)


class Usage:
    """Token totals for one transcript, kept up to date by reading only the bytes appended since the
    last poll (from byte 0, never just a tail), so a large transcript stays cheap after the first read.

    Each assistant reply is logged once per content block with the same message id and usage, so
    repeats of an id are counted once (a repeat with different numbers replaces the earlier ones)."""

    CHUNK = 32 * 1024 * 1024   # most read per poll; a huge transcript catches up over a few refreshes
    RECENT = 512               # message ids remembered for de-duplication (repeats are adjacent)

    def __init__(self, path: Path | None = None):
        self.path, self.offset, self.buf = path, 0, b""
        self.reset()

    def reset(self) -> None:
        self.offset, self.buf, self.behind = 0, b"", False
        self.messages = self.out = self.thinking = 0
        self.cost, self.unpriced = 0.0, 0    # ≈ dollars over the transcript; replies whose model has no price
        self.effort = ""                     # the last reply's effort (high, xhigh, …), when logged
        self.first_ts = self.last_ts = None  # epoch of the first / last timestamped entry (the agent's span)
        self.reply_ts = None                 # epoch of the last reply (the prompt cache's timer starts there)
        self.ttl = 300                       # the cache TTL the last write used: 3600 when it wrote 1 h entries
        self.ctx_hist: list[int] = []        # context of recent replies since the last compaction
        self.compactions: list[tuple] = []   # (epoch, trigger, tokens before)
        self.errors: list[tuple] = []        # (epoch, "api" | "tool", one line)
        self.files: dict[str, float] = {}    # file path -> epoch of its last Edit/Write/NotebookEdit
        self.fresh_in = self.cache_write = self.cache_read = 0   # input: uncached / written / read from cache
        self.last = 0        # context of the last reply: its input + cache write + cache read
        self.peak = 0        # the largest such context seen
        self.model = ""
        self.cwd = ""        # the session's folder (its project settings can set autoCompactWindow)
        self.start_cwd = ""  # where it started: the overview's project name
        self._recent: dict[str, tuple] = {}

    @property
    def tokens_in(self) -> int:
        return self.fresh_in + self.cache_write + self.cache_read

    @property
    def hit_rate(self) -> float | None:
        return self.cache_read / self.tokens_in if self.tokens_in else None

    @property
    def caught_up(self) -> bool:
        """False while a large transcript is still being read in CHUNK steps (the totals are partial)."""
        return not self.behind

    def poll(self) -> None:
        if self.path is None:
            return
        try:
            size = self.path.stat().st_size
        except OSError:
            return
        if size < self.offset:   # truncated or replaced: count again from the start
            self.reset()
        if size == self.offset:
            return
        with self.path.open("rb") as f:
            f.seek(self.offset)
            left = -1 if common.UNCAPPED else self.CHUNK   # uncapped: all of it in this poll
            while left:   # in READ_BLOCK pieces: a big first read never holds the whole CHUNK and its lines at once
                piece = f.read(READ_BLOCK if left < 0 else min(READ_BLOCK, left))
                if not piece:
                    break
                self.offset += len(piece)
                if left > 0:
                    left -= len(piece)
                self.feed(piece)
        self.behind = self.offset < size

    def feed(self, chunk: bytes) -> None:
        """Count the complete lines in `chunk`; a partial last line waits for the rest."""
        lines = (self.buf + chunk).split(b"\n")
        self.buf = lines.pop()
        for raw in lines:
            i = raw.rfind(b'"timestamp"')
            if i >= 0 and (mt := TS_FIELD.match(raw, i)) and (t := epoch(mt.group(1).decode("ascii", "ignore"))):
                self.first_ts = t if self.first_ts is None else min(self.first_ts, t)
                self.last_ts = t if self.last_ts is None else max(self.last_ts, t)
            # entry() reads only system, user and assistant entries: a line that starts with any other "type" (a
            # request blob, an api-request record, ...: a third of a big transcript's bytes) is never parsed
            if raw.startswith(b'{"type":"') and not raw.startswith(USAGE_KINDS):
                continue
            # most lines (tool results, user turns) carry no usage, compaction or error: skip the parse. A tool error
            # needs "is_error":true (every tool result says "is_error":false; an escaped mention in text never
            # matches); Claude Code's assistant entries always carry "usage"
            if not (b'"usage"' in raw or b"compact_boundary" in raw or b"api_error" in raw or b"isApiErrorMessage" in raw
                    or (b'"is_error"' in raw and IS_ERROR_TRUE.search(raw))):
                continue
            try:
                e = json_line(raw)
            except ValueError:
                continue
            if isinstance(e, dict):
                self.entry(e)

    def note_error(self, t: float | None, kind: str, text: str) -> None:
        self.errors.append((t or 0.0, kind, one_line(text or kind, 200)))
        del self.errors[:-50]

    def entry(self, e: dict) -> None:
        m = e.get("message")
        t = epoch(e.get("timestamp"))
        kind = e.get("type", "assistant")
        if kind == "system":
            if e.get("subtype") == "compact_boundary":
                meta = e.get("compactMetadata") if isinstance(e.get("compactMetadata"), dict) else {}
                self.compactions.append((t or 0.0, str(meta.get("trigger") or ""), meta.get("preTokens") if _number(meta.get("preTokens")) else 0))
                self.ctx_hist.clear()
                if _number(meta.get("postTokens")) and self.messages:   # the gauge drops now, not at the next reply
                    self.last = int(meta["postTokens"])
            elif e.get("subtype") == "api_error":
                err = e.get("error") if isinstance(e.get("error"), dict) else {}
                what = err.get("formatted") or err.get("message") or "API error"
                if _number(e.get("retryAttempt")):
                    what += f" · retry {e['retryAttempt']}" + (f"/{e['maxRetries']}" if _number(e.get("maxRetries")) else "")
                self.note_error(t, "api", str(what))
            return
        if kind == "user" and isinstance(m, dict) and isinstance(m.get("content"), list):
            for b in m["content"]:
                if isinstance(b, dict) and b.get("type") == "tool_result" and b.get("is_error") is True:
                    rc = b.get("content")
                    text = rc if isinstance(rc, str) else " ".join(x.get("text", "") for x in rc or [] if isinstance(x, dict))
                    self.note_error(t, "tool", text or "tool error")
            return
        if kind != "assistant" or not isinstance(m, dict) or m.get("role", "assistant") != "assistant":
            return
        if isinstance(e.get("cwd"), str) and e["cwd"]:
            self.cwd = e["cwd"]
            self.start_cwd = self.start_cwd or e["cwd"]
        if e.get("isApiErrorMessage"):
            c = m.get("content")
            text = " ".join(b.get("text", "") for b in c if isinstance(b, dict)) if isinstance(c, list) else str(c or "")
            self.note_error(t, "api", text or "API error")
        for b in m.get("content") if isinstance(m.get("content"), list) else []:
            if isinstance(b, dict) and b.get("type") == "tool_use" and b.get("name") in EDIT_TOOLS:
                i = b.get("input") if isinstance(b.get("input"), dict) else {}
                p = i.get("file_path") or i.get("notebook_path")
                if isinstance(p, str) and p:
                    self.files[p] = t or self.files.get(p, 0.0)
        eff = e.get("perTurnEffort") or e.get("effort")
        if isinstance(eff, str) and eff and not (m.get("model") or "").startswith("<"):
            self.effort = eff
        u = m.get("usage")
        if not isinstance(u, dict):
            return
        num = lambda k: u.get(k) if isinstance(u.get(k), int) and not isinstance(u.get(k), bool) else 0
        details = u.get("output_tokens_details")
        think = details.get("thinking_tokens", 0) if isinstance(details, dict) else 0
        vals = (num("input_tokens"), num("cache_creation_input_tokens"), num("cache_read_input_tokens"),
                num("output_tokens"), think if isinstance(think, int) else 0)
        if not any(vals):   # a synthetic message (an error or an interrupt) used nothing
            return
        cc = u.get("cache_creation") if isinstance(u.get("cache_creation"), dict) else {}
        w1h = cc.get("ephemeral_1h_input_tokens") if _number(cc.get("ephemeral_1h_input_tokens")) else 0
        w5m = vals[1] - w1h if w1h <= vals[1] else 0
        model = e.get("requestedModel") if isinstance(e.get("requestedModel"), str) and not m.get("model") else m.get("model")
        cost = reply_cost(str(model or ""), vals[0], w5m, w1h, vals[2], vals[3], u.get("speed") == "fast")
        vals = (*vals, cost)
        mid = m.get("id") or e.get("requestId") or ""
        old = self._recent.pop(mid, None) if mid else None
        if old is not None:
            if old == vals:
                self._recent[mid] = old
                return
            self._add(old, -1)   # the same reply logged again with other numbers: the later wins
        else:
            self.messages += 1
            ctx = vals[0] + vals[1] + vals[2]
            if self.ctx_hist and ctx < self.ctx_hist[-1] * 0.8:   # a big drop: compacted (or cleared) without a marker
                self.ctx_hist.clear()
            self.ctx_hist.append(ctx)
            del self.ctx_hist[:-40]
        self._add(vals, 1)
        if t is not None:
            self.reply_ts = max(self.reply_ts or t, t)
        if vals[1]:   # a write sets the entry's TTL; a read-only reply refreshes it at the TTL it had
            self.ttl = 3600 if w1h else 300
        if mid:
            self._recent[mid] = vals
            if len(self._recent) > self.RECENT:
                del self._recent[next(iter(self._recent))]
        self.last = vals[0] + vals[1] + vals[2]
        self.peak = max(self.peak, self.last)
        if isinstance(m.get("model"), str) and not m["model"].startswith("<"):
            self.model = m["model"]

    def _add(self, vals: tuple, sign: int) -> None:
        self.fresh_in += sign * vals[0]
        self.cache_write += sign * vals[1]
        self.cache_read += sign * vals[2]
        self.out += sign * vals[3]
        self.thinking += sign * vals[4]
        if len(vals) > 5:
            if vals[5] is None:
                self.unpriced += sign
            else:
                self.cost += sign * vals[5]

    def runway(self, compact_at: int) -> int | None:
        """Replies until auto-compaction (at `compact_at` tokens, Ctx.compact_at) at the recent growth rate, or None while the trend is unsteady
        (fewer than 6 replies since a compaction, a shrink, or the latest half growing at under half or
        over twice the overall rate)."""
        h = self.ctx_hist[-12:]
        if len(h) < 6 or any(b < a for a, b in zip(h, h[1:])):
            return None
        slope = (h[-1] - h[0]) / (len(h) - 1)
        half = h[len(h) // 2:]
        recent = (half[-1] - half[0]) / (len(half) - 1)
        if slope <= 0 or not 0.5 * slope <= recent <= 2 * slope:
            return None
        left = compact_at - h[-1]
        return 0 if left <= 0 else math.ceil(left / slope)

    def cache_left(self, now: float) -> float | None:
        """Seconds the prompt cache has left after the last reply (negative: cold), None before any reply."""
        return None if self.reply_ts is None else self.ttl - (now - self.reply_ts)

    def recent_errors(self, now: float, window: float = ERROR_WINDOW) -> list[tuple]:
        return [x for x in self.errors if now - x[0] <= window]
