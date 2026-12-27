"""Named things the user saves (the layouts): one list for every session, in a file of its own beside the settings file.
Pure but for reading and writing that file."""
from __future__ import annotations

import json, os
from pathlib import Path
from rich.cells import cell_len
from spyrig.prefs import PREFS

NAME_CELLS = 40        # a name's longest
KEEP_NAMED = 200       # names kept in one list, at most (the file stays small)


def named_file(kind: str) -> Path:
    """Where the list `kind` ("layouts") is: beside the settings file, apart from it, because an older build writes that
    file whole and drops what it does not know."""
    return Path(PREFS).with_suffix(f".{kind}.json")


def clean_name(name) -> str:
    """A name as it is saved: printable, its spaces single, no wider than NAME_CELLS; "" is no name."""
    out = " ".join("".join(c if c.isprintable() else " " for c in name).split()) if isinstance(name, str) else ""
    while cell_len(out) > NAME_CELLS:
        out = out[:-1]
    return out.rstrip()


def same_name(names, name: str) -> str | None:
    """The one of `names` that is `name`, whatever the case; None: not there."""
    low = name.casefold()
    return next((n for n in names if n.casefold() == low), None)


def free_name(names, name: str) -> str:
    """`name`, or "name 2", "name 3" ... the first not in `names`."""
    n, out = 2, clean_name(name)
    while same_name(names, out) is not None:
        tail = f" {n}"
        base = clean_name(name)
        while cell_len(base + tail) > NAME_CELLS:
            base = base[:-1]
        out, n = base.rstrip() + tail, n + 1
    return out


def read_named(raw, kind: str) -> dict:
    """{name: what is saved under it} of a file's JSON, in the order saved; what cannot be read is left out."""
    got = raw.get(kind) if isinstance(raw, dict) else None
    out: dict = {}
    for name, rec in got.items() if isinstance(got, dict) else ():
        name = clean_name(name)
        if name and isinstance(rec, dict) and same_name(out, name) is None and len(out) < KEEP_NAMED:
            out[name] = rec
    return out


def load_named(kind: str) -> dict | None:
    """The list as the file has it: {} with no file yet; None when there is one that cannot be read (broken by an edit, or
    not ours to read), which is never written over: it may hold what the user saved."""
    try:
        text = named_file(kind).read_text(encoding="utf-8")
        raw = json.loads(text) if text.strip() else {kind: {}}
    except FileNotFoundError:
        return {}
    except (OSError, ValueError, RecursionError):
        return None
    return read_named(raw, kind) if isinstance(raw, dict) and isinstance(raw.get(kind), dict) else None


def save_named(kind: str, items: dict) -> bool:
    """Write the list whole, at once (never half a file). False: it could not be written."""
    p = named_file(kind)
    tmp = p.with_name(f"{p.name}.{os.getpid()}.tmp")
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_text(json.dumps({kind: items}, indent=1) + "\n", encoding="utf-8")
        tmp.replace(p)
        return True
    except (OSError, ValueError):
        return False
