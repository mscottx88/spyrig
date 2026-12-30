"""Text and JSON from outside the app, read without the terminal codes in them. Self-contained: it imports nothing of the
app, so every reader can use it."""
from __future__ import annotations

import json
import re

# What a terminal acts on instead of showing: a control sequence (colors, the cursor), a string one (a title, a link; to
# its end, else the line's), any other escape, and the control characters but the tab and the line ends. Left in a line
# shown, the terminal draws it shorter than it was measured and the border after it shifts. One cut off goes too.
CODES = re.compile(r"(?:\x1b\[|\x9b)[0-?]*[ -/]*[@-~]?"
                   r"|(?:\x1b[\]PX^_]|[\x90\x98\x9d-\x9f])[^\x07\x1b\x9c\r\n]*(?:\x07|\x1b\\|\x9c)?"
                   r"|\x1b[ -/]*[0-~]?|[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]")
RAW_CODES = re.compile(rb"\xc2[\x80-\x9f]")   # those a JSON file may hold as they are, with \x7f (it escapes the others)


def no_codes(v: str) -> str:
    """Text from outside the app without terminal codes (CODES)."""
    return v if v.isprintable() else CODES.sub("", v)


def _clean(v):
    """A parsed JSON value with no terminal codes in its strings."""
    if isinstance(v, str):
        return no_codes(v)
    if isinstance(v, list):
        return [_clean(x) for x in v]
    return {k: _clean(x) for k, x in v.items()} if isinstance(v, dict) else v


def json_line(raw: bytes):
    """json.loads(raw) for one transcript line, minus its encoding sniffing: a line that starts like a JSON object or
    array with no NUL in its first bytes is UTF-8, exactly what json.loads would pick; anything else takes json.loads.
    The strings of a line with a control character in it are read without terminal codes (no_codes)."""
    if raw[:1] in (b"{", b"[") and b"\x00" not in raw[:4]:
        got = json.loads(raw.decode("utf-8", "surrogatepass"))
    else:
        got = json.loads(raw)
    # (the plain searches first: the slow one is left to the few lines that can hold such a character as it is)
    if b"\\u00" in raw or b"\\b" in raw or b"\\f" in raw or b"\x7f" in raw or b"\xc2" in raw and RAW_CODES.search(raw):
        return _clean(got)
    return got
