"""Non-visual output for spyrig: --plain, --announce and --json.

All three are built from one model-to-data function, snapshot(), which reads the dashboard's nodes (the same
data the boxes are drawn from), never the rich render. Nothing here draws boxes, moves the cursor or uses colour.

  --plain     the whole state as linear text, re-printed every refresh (a screen reader reads it top to bottom)
  --announce  one line per meaningful change: session state, questions, permission prompts, started, finished,
              failed, new errors, context near auto-compact
  --json      one JSON object per refresh (one per line), or a single one with --once

The --json schema (version 1; keys are always present, a value that is not known is null):

  schema_version  1
  generated_at    ISO 8601 UTC time of the snapshot
  session         id, short_id, project, cwd, title, state, state_text, processes (live ones), waiting_on_you,
                  cost_usd, interval_s, usage_windows [{label, percent, resets_in_s}],
                  system {cpu_percent, load, mem_used_bytes, mem_total_bytes, disk_percent, windows_disk_percent}
  waiting         what waits on you, most urgent first: {kind, box, text}; kind is question | permission |
                  other_session_question | your_turn | unread_report (a question also has `questions`:
                  [{header, question, options}], an unread report `count`)
  boxes           every process in tree order (main session first, each child under its parent):
                  id, kind (main | agent | shell | monitor | workflow), title, parent, depth, state, state_text, finished, live,
                  age_s, progress {done, total, failed}, permission, asking, your_turn, unread,
                  gauge {ctx_percent, ctx_level (ok | high | near_compact), tokens, compact_at, window, tokens_out,
                         tokens_in, cache_hit_percent, replies_to_compact, counting},
                  badges {model, effort, cost_usd, errors, same_file [{path, with}], cache_left_s, cpu_percent,
                          rss_bytes},
                  last_lines (the box's newest lines, plain text, oldest first; steps marked as the ascii icon set
                  marks them: ">> you:", "> " a tool call, "- " what was said),
                  note (what its bottom border says after the progress, a workflow run's: its current phase, agents
                  running, tokens; "" for most boxes)
  test_lock       {holders, waiters: [{mode, who, command, age_s}]} when a test-lock file exists, else null
  deploys         {repo: [{state, text} or {message}]} for each --gh repo ({} without --gh)

States (box `state`): running, active, idle, input, asking, waiting, queued, reported, done, failed, dead, stopped.
Additions to the schema add keys; a change to an existing key's meaning bumps schema_version.
"""
from __future__ import annotations

import json, os, re, sys, time
from datetime import datetime, timezone

from spyrig.theme import SESSION_LABEL
from spyrig.usage import ctx_level, ctx_pct, short_model

SCHEMA_VERSION = 1
LAST_LINES = 5

# A box's state in words (no glyphs): what --plain and --announce say, and the JSON's state_text.
STATE_WORDS = {"running": "running", "active": "active", "idle": "inactive", "input": "waiting for input",
               "asking": "question for you", "waiting": "waiting on its background work",
               "queued": "queued on the test lock", "reported": "finished", "done": "done", "failed": "failed",
               "dead": "dead", "stopped": "stopped"}
KIND_WORDS = {"main": "main session", "agent": "agent", "shell": "command", "monitor": "monitor", "workflow": "workflow"}
CTX_LEVEL = {"fg": "ok", "warn": "high", "fail": "near_compact"}


def _plain(line) -> str:
    return getattr(line, "plain", str(line))


STEP_MARK = re.compile(r"^(\d\d:\d\d:\d\d )?(>> you: |> |- )")   # the ascii set's step marks (run() picks that set)
STEP_WORD = {">> you: ": "you: ", "> ": "tool: ", "- ": "said: "}


def _words(line: str) -> str:
    """A box line for reading aloud: the step mark as a word ("tool:", "said:", "you:")."""
    return STEP_MARK.sub(lambda m: (m.group(1) or "") + STEP_WORD[m.group(2)], line, count=1)


def _num(v, nd: int = 1):
    return None if v is None else round(float(v), nd)


def _gauge(d, n) -> dict | None:
    if not d.has_gauge(n):
        return None
    u, c = n.usage, d.ctx(n)
    return {"ctx_percent": ctx_pct(u.last, c.compact_at), "ctx_level": CTX_LEVEL[ctx_level(c.frac(u.last))],
            "tokens": u.last, "compact_at": c.compact_at, "window": c.window, "tokens_out": u.out,
            "tokens_in": u.tokens_in, "cache_hit_percent": _num(None if u.hit_rate is None else u.hit_rate * 100),
            "replies_to_compact": u.runway(c.compact_at), "counting": not u.caught_up}


def _badges(d, n, now: float) -> dict:
    u = n.usage
    out = {"model": None, "effort": None, "cost_usd": None, "errors": 0, "same_file": [], "cache_left_s": None,
           "cpu_percent": None, "rss_bytes": None}
    if u is not None and u.messages:
        model = u.model or n.model
        out.update(model=short_model(model) if model else None, effort=u.effort or None, cost_usd=_num(u.cost, 2))
    elif n.model:
        out["model"] = short_model(n.model)
    if u is not None:
        out["errors"] = len(u.recent_errors(now))
        if n.state in d.IDLE_STATES:
            out["cache_left_s"] = _num(u.cache_left(now), 0)
    out["same_file"] = [{"path": p, "with": list(w)} for p, w in n.same]
    if n.proc is not None:
        out["cpu_percent"], out["rss_bytes"] = _num(n.proc[0]), n.proc[1]
    return out


def _order(d, ns: dict) -> list[tuple[str, int]]:
    """(id, depth) in the sidebar's order: the main session, then each node's children under it."""
    out = []
    def walk(nid: str, depth: int):
        out.append((nid, depth))
        for k in d.kids(ns, nid):
            walk(k.id, depth + 1)
    if "main" in ns:
        walk("main", 0)
    return out


def snapshot(d, ns: dict | None = None, now: float | None = None) -> dict:
    """The dashboard's state as plain data (the --json schema above). `ns`: the nodes (default: the last read)."""
    now = time.time() if now is None else now
    ns = ns if ns is not None else (d.__dict__.get("_ns") or d.nodes())
    st = getattr(d, "state", "active")
    main = d.__dict__.get("main")
    usages = [u for u in (d.__dict__.get("usage") or {}).values() if getattr(u, "messages", 0)]
    sess = {"id": d.tasks.parent.name, "short_id": d.tasks.parent.name[:8], "project": d.project_name(),
            "cwd": getattr(main, "cwd", "") or None, "title": (main.title() if main is not None else "") or None,
            "state": st, "state_text": SESSION_LABEL.get(st, st).lower(), "processes": d.live_count(ns),
            "waiting_on_you": d.waiting_count(), "cost_usd": _num(sum(u.cost for u in usages), 2) if usages else None,
            "interval_s": getattr(d, "interval", None), "usage_windows": [], "system": None}
    if d.opt("usage_window"):
        sess["usage_windows"] = [{"label": lb, "percent": _num(p), "resets_in_s": _num(left, 0)}
                                 for lb, p, left in (d.__dict__.get("_rl") or [])]
    sy = d.__dict__.get("sys")
    if sy is not None and d.system_level() != "off":
        mem = getattr(sy, "mem", None)
        sess["system"] = {"cpu_percent": _num(sy.cpu), "load": _num(sy.load, 2),
                          "mem_used_bytes": mem[0] if mem else None, "mem_total_bytes": mem[1] if mem else None,
                          "disk_percent": _num(sy.disk), "windows_disk_percent": _num(getattr(sy, "win_disk", None))}

    waiting = []
    if d.asking() and main is not None and main.asking:
        qs = [{"header": q.get("header") or None, "question": str(q.get("question", "")),
               "options": [str(o.get("label", "")) for o in q.get("options") or [] if isinstance(o, dict)]}
              for q in main.asking.get("questions") or [] if isinstance(q, dict)]
        waiting.append({"kind": "question", "box": "main", "text": qs[0]["question"] if qs else "", "questions": qs})
    elif d.asking():
        waiting.append({"kind": "question", "box": "main", "text": "", "questions": []})
    boxes = []
    for nid, depth in _order(d, ns):
        n = ns[nid]
        if n.perm:
            waiting.append({"kind": "permission", "box": n.id, "text": n.perm})
        boxes.append({"id": n.id, "kind": n.kind, "title": n.title, "parent": n.owner, "depth": depth,
                      "state": n.state, "state_text": STATE_WORDS.get(n.state, n.state), "finished": n.finished,
                      "live": n.live, "age_s": _num(n.age, 0),
                      "progress": {"done": n.prog[0], "total": n.prog[1], "failed": n.prog[2]} if n.prog and n.prog[1] else None,
                      "permission": n.perm or None, "asking": n.state == "asking", "your_turn": bool(n.idle),
                      "unread": n.unread, "gauge": _gauge(d, n), "badges": _badges(d, n, now),
                      "last_lines": [_plain(x) for x in n.lines[-LAST_LINES:]], "note": n.note})
    for sid in getattr(d, "others_asking", []) or []:
        waiting.append({"kind": "other_session_question", "box": None, "text": f"session {sid} is waiting for your answer"})
    if "main" in ns and ns["main"].idle:
        waiting.append({"kind": "your_turn", "box": "main", "text": "Claude finished its turn and waits for you"})
    for b in boxes:
        if b["unread"]:
            waiting.append({"kind": "unread_report", "box": b["id"], "text": "subagent report not acted on yet",
                            "count": b["unread"]})

    lock = d.__dict__.get("lock_info")
    test_lock = None if not lock else {
        k: [{"mode": m, "who": w, "command": c, "age_s": _num(a, 0)} for m, w, c, a in lock.get(k, [])]
        for k in ("holders", "waiters")}
    deploys = {repo: [{"state": r[0], "text": r[1]} if isinstance(r, tuple) else {"message": str(r)} for r in rows]
               for repo, rows in (d.__dict__.get("deploys") or {}).items()}
    return {"schema_version": SCHEMA_VERSION,
            "generated_at": datetime.fromtimestamp(now, timezone.utc).isoformat(timespec="seconds"),
            "session": sess, "waiting": waiting, "boxes": boxes, "test_lock": test_lock, "deploys": deploys}


# ---------- --json ----------
def to_json(snap: dict) -> str:
    return json.dumps(snap, ensure_ascii=False)


# ---------- --plain ----------
def _ago(s) -> str:
    s = int(s or 0)
    return f"{s}s" if s < 60 else f"{s // 60}m" if s < 3600 else f"{s // 3600}h{s % 3600 // 60:02d}m"


def _clock(snap: dict) -> str:
    t = datetime.fromisoformat(snap["generated_at"]).astimezone()
    return f"{t:%H:%M:%S}"


def _wait_text(w: dict, titles: dict) -> str:
    where = titles.get(w.get("box"), "")
    if w["kind"] == "question":
        parts = []
        for q in w.get("questions") or [{"header": None, "question": w["text"], "options": []}]:
            head = f"[{q['header']}] " if q.get("header") else ""
            opts = ", ".join(f"{k} {o}" for k, o in enumerate(q.get("options") or [], 1))
            parts.append(head + q["question"] + (f" Options: {opts}." if opts else ""))
        return "question for you (answer it in Claude Code): " + " ".join(parts)
    if w["kind"] == "permission":
        return f"permission needed by {where}: {w['text']} (approve or deny it in Claude Code)"
    if w["kind"] == "unread_report":
        if w.get("box") == "main":
            k = w.get("count", 1)
            return f"{k} subagent report{'s' if k > 1 else ''} the main session has not acted on yet"
        return f"report not acted on yet: {where}"
    if w["kind"] == "your_turn":
        return "your turn: Claude finished and waits for you"
    return w["text"]


def _box_text(b: dict) -> str:
    parts = [f"{b['state_text']}: {KIND_WORDS.get(b['kind'], b['kind'])}" + ("" if b["kind"] == "main" else f" {b['title']}")]
    if b["progress"]:
        p = b["progress"]
        parts.append(f"{p['done']} of {p['total']}" + (f", {p['failed']} failed" if p["failed"] else ""))
    parts.append(f"{_ago(b['age_s'])} ago")
    if b["permission"]:
        parts.append(f"permission needed: {b['permission']}")
    if b["unread"]:
        parts.append("report unread")
    g, bd = b["gauge"], b["badges"]
    if g:
        parts.append(f"context {g['ctx_percent']}% of auto-compact" + (", near auto-compact" if g["ctx_level"] == "near_compact" else ""))
        if g["replies_to_compact"] is not None:
            parts.append(f"compacts in about {g['replies_to_compact']} replies")
    if bd["errors"]:
        parts.append(f"{bd['errors']} error{'s' if bd['errors'] > 1 else ''} in 15 minutes")
    for s in bd["same_file"]:
        parts.append(f"same file as {', '.join(s['with'])}: {s['path']}")
    if bd["model"]:
        parts.append(bd["model"].replace("·", " ") + (f" {bd['effort']}" if bd["effort"] and bd["effort"] not in bd["model"] else ""))
    if bd["cost_usd"] is not None:
        parts.append(f"about ${bd['cost_usd']:,.2f}")
    if bd["cpu_percent"] is not None or bd["rss_bytes"] is not None:
        parts.append(" ".join(x for x in (f"cpu {bd['cpu_percent']:.0f}%" if bd["cpu_percent"] is not None else "",
                                          f"memory {bd['rss_bytes'] / 2 ** 20:.0f} MB" if bd["rss_bytes"] else "") if x))
    if b["kind"] == "workflow":   # a run: its phase, agents and tokens, not its box's last line (its result's tail)
        if b.get("note"):
            parts.append(b["note"])
        return " · ".join(parts)
    last = next((x.strip() for x in reversed(b["last_lines"]) if x.strip()), "")
    if last:
        last = _words(last)
        parts.append("last: " + (last if len(last) <= 140 else last[:139] + "…"))
    return " · ".join(parts)


def plain_text(snap: dict) -> str:
    """The snapshot as linear, colourless text: a heading line, the session, what waits on you, then one line per
    process (state first), indented under its parent."""
    s = snap["session"]
    head = f"spyrig {_clock(snap)} · {s['project']}" + (f" · {s['title']}" if s["title"] else "")
    info = [f"session {s['state_text']}", f"{s['processes']} process{'es' if s['processes'] != 1 else ''} running"]
    if s["waiting_on_you"]:
        info.append(f"waiting on you: {s['waiting_on_you']}")
    if s["cost_usd"] is not None:
        info.append(f"cost about ${s['cost_usd']:,.2f}")
    for w in s["usage_windows"]:
        info.append(f"{w['label']} window {w['percent']:.0f}% used, resets in {_ago(w['resets_in_s'])}")
    if sy := s["system"]:
        if sy["cpu_percent"] is not None:
            info.append(f"cpu {sy['cpu_percent']:.0f}%")
        if sy["mem_total_bytes"]:
            info.append(f"memory {sy['mem_used_bytes'] / 2 ** 30:.1f} of {sy['mem_total_bytes'] / 2 ** 30:.1f} GiB")
        if sy["disk_percent"] is not None:
            info.append(f"disk {sy['disk_percent']:.0f}%")
    out = [head, " · ".join(info)]
    titles = {b["id"]: (KIND_WORDS[b["kind"]] if b["kind"] == "main" else f"{KIND_WORDS.get(b['kind'], b['kind'])} {b['title']}")
              for b in snap["boxes"]}
    if snap["waiting"]:
        out.append("waiting on you:")
        out += [f"  {_wait_text(w, titles)}" for w in snap["waiting"]]
    out += ["  " * b["depth"] + _box_text(b) for b in snap["boxes"]]
    if lock := snap["test_lock"]:
        held = "; ".join(f"{h['mode']} {h['who']}: {h['command']}" for h in lock["holders"]) or "free"
        out.append(f"test lock: {held}" + (f" · {len(lock['waiters'])} waiting" if lock["waiters"] else ""))
    for repo, rows in snap["deploys"].items():
        out.append(f"deploys {repo}: " + "; ".join(f"{r['state']} {r['text']}" if "text" in r else r["message"]
                                                  for r in rows[:3]))
    return "\n".join(out) + "\n"


# ---------- --announce ----------
def _label(b: dict) -> str:
    return KIND_WORDS["main"] if b["kind"] == "main" else f"{KIND_WORDS.get(b['kind'], b['kind'])} {b['title']}"


def _wkey(w: dict) -> tuple:
    return (w["kind"], w.get("box"), w["text"])


def announce_lines(prev: dict | None, cur: dict) -> list[str]:
    """One line per meaningful change from `prev` to `cur` (the first snapshot: a summary and what waits now)."""
    t, s = _clock(cur), cur["session"]
    titles = {b["id"]: _label(b) for b in cur["boxes"]}
    out = []
    if prev is None:
        out.append(f"{t} watching {s['project']}" + (f" · {s['title']}" if s["title"] else "") +
                   f": session {s['state_text']}, {s['processes']} process{'es' if s['processes'] != 1 else ''} running")
    elif prev["session"]["state"] != s["state"] and s["state"] != "asking":   # the question has its own line
        out.append(f"{t} session now {s['state_text']}")
    before = {_wkey(w) for w in prev["waiting"]} if prev else set()
    now_ = {_wkey(w) for w in cur["waiting"]}
    for w in cur["waiting"]:
        if _wkey(w) not in before and w["kind"] != "unread_report":   # a report shows as the agent finishing
            out.append(f"{t} {_wait_text(w, titles)}")
    if prev:
        for w in prev["waiting"]:
            if _wkey(w) not in now_:
                if w["kind"] == "question":
                    out.append(f"{t} question answered")
                elif w["kind"] == "permission":
                    out.append(f"{t} permission prompt closed: {w['text']}")
        old = {b["id"]: b for b in prev["boxes"]}
        for b in cur["boxes"]:
            o = old.get(b["id"])
            if o is None:
                if not b["finished"]:
                    out.append(f"{t} started: {_label(b)}")
                elif b["state"] in ("failed", "dead"):
                    out.append(f"{t} {b['state']}: {_label(b)}")
                continue
            if o["state"] != b["state"] and b["kind"] != "main":
                word = {"failed": "FAILED", "dead": "dead"}.get(b["state"], b["state_text"])
                out.append(f"{t} {word}: {_label(b)}")
            if b["badges"]["errors"] > o["badges"]["errors"]:
                k = b["badges"]["errors"] - o["badges"]["errors"]
                out.append(f"{t} {k} new error{'s' if k > 1 else ''}: {_label(b)}")
            g, og = b["gauge"], o["gauge"]
            if g and g["ctx_level"] == "near_compact" and (not og or og["ctx_level"] != "near_compact"):
                out.append(f"{t} context near auto-compact ({g['ctx_percent']}%): {_label(b)}")
    else:
        for b in cur["boxes"]:
            if b["state"] in ("failed", "dead"):
                out.append(f"{t} {b['state']}: {_label(b)}")
    return out


# ---------- the loop ----------
def run(d, mode: str, once: bool = False, out=None, sleep=time.sleep, frames: int | None = None) -> None:
    """Print `mode` (plain | announce | json) every refresh, or once. `frames`: stop after that many (tests)."""
    out = out or sys.stdout
    d.a.icons = "ascii"   # box lines in plain ASCII marks: _words() reads them as words, the JSON stays stable
    prev, n = None, 0
    while True:
        d.poll()
        ns = d._ns = d.nodes()
        d.lock_line()   # fills lock_info when a test-lock file exists
        snap = snapshot(d, ns)
        if mode == "json":
            text = to_json(snap) + "\n"
        elif mode == "plain":
            text = plain_text(snap) + ("" if once else "\n")
        else:
            lines = announce_lines(prev, snap)
            text = "".join(line + "\n" for line in lines)
        if text:
            out.write(text)
            out.flush()
        prev, n = snap, n + 1
        if once or (frames is not None and n >= frames):
            return
        sleep(d.interval)


def main(d, mode: str, once: bool = False) -> None:
    """Entry from main(): no bell in JSON (it would corrupt the stream); Ctrl+C or a closed pipe ends quietly."""
    if mode == "json":
        d.a.bell = False
    try:
        run(d, mode, once)
    except KeyboardInterrupt:
        pass
    except BrokenPipeError:   # e.g. piped into head: silence the flush at exit (the Python docs' recipe)
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
