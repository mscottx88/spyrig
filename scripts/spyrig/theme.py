"""The themes (THEMES, as_border, FINISHED), the icon sets (ICONS, icon, state_icon), a session's state words
(SESSION_LABEL, session_mark) and the small markdown renderer (md_inline, md_block)."""
from __future__ import annotations

import io, re
from rich.console import Console
from rich.text import Text
from rich.cells import cell_len


# Retro palettes. Roles: bg/fg base, dim secondary, main/agent/cmd/wait/done/fail box borders,
# title text, warn for the lock holder. Monochrome themes mark failures bold and italic: reverse video is the
# selection's look (a failed row in reverse read as a second selected row, owner screenshot) and bold
# underline is a search match's. Borders and scroll bars drop the italic (as_border).
# Contrast (tests/test_a11y.py): every hex role reaches WCAG 4.5:1 against its background (the border roles
# also colour the state words), `code` against its own; mono and terminal use the terminal's palette.
def as_border(style: str) -> str:
    """A role's style for a border or a scroll bar: no reverse and no italic (a failure's text marks)."""
    return style.replace("reverse ", "").replace("italic ", "")


THEMES = {
    "phosphor": dict(bg="#071207", fg="#33ff66", dim="#219f45", main="bold #66ff99", agent="#33ff66", cmd="#2bd957",
                     wait="#219f45", done="#1f8f3e", fail="bold italic #66ff99", title="bold #99ffbb", warn="bold #ccff66", code="bold #ccffdd on #10301a", box="SQUARE"),
    "amber":    dict(bg="#140b00", fg="#ffb000", dim="#b77e00", main="bold #ffcc4d", agent="#ffb000", cmd="#e69e00",
                     wait="#b77e00", done="#a57100", fail="bold italic #ffcc4d", title="bold #ffd27a", warn="bold #ffd27a", code="bold #ffe2a0 on #332000", box="SQUARE"),
    "dos":      dict(bg="#0000aa", fg="#aaaaaa", dim="#8c8cff", main="bold #ffffff", agent="#55ffff", cmd="#ffff55",
                     wait="#8c8cff", done="#55ff55", fail="bold #ff6565", title="bold #ffff55", warn="bold #ffff55", code="#000000 on #aaaaaa", box="DOUBLE"),
    "neon":     dict(bg="#1a1033", fg="#e0d7ff", dim="#8879b1", main="bold #ff2a6d", agent="#05d9e8", cmd="#f9c80e",
                     wait="#b967ff", done="#01c38d", fail="bold #ff2a6d", title="bold #ffffff", warn="bold #f9c80e", code="#05d9e8 on #2d1f55", box="ROUNDED"),
    "mono":     dict(bg="default", fg="default", dim="dim", main="bold", agent="default", cmd="default",
                     wait="dim", done="dim", fail="bold italic", title="bold", warn="bold", code="reverse", box="ASCII"),
    "solarized": dict(bg="#002b36", fg="#93a1a1", dim="#7c929a", main="bold #3295da", agent="#2aa198", cmd="#b58900",
                      wait="#8589ce", done="#859900", fail="bold #e56765", title="bold #eee8d5", warn="bold #e96731",
                      code="#eee8d5 on #073642", box="SQUARE"),
    "nord":     dict(bg="#2e3440", fg="#d8dee9", dim="#81a1c1", main="bold #88c0d0", agent="#a3be8c", cmd="#ebcb8b",
                     wait="#b792b0", done="#939eb2", fail="bold #ef7a85", title="bold #eceff4", warn="bold #d28c75",
                     code="#88c0d0 on #3b4252", box="ROUNDED"),
    "dracula":  dict(bg="#282a36", fg="#f8f8f2", dim="#8692b9", main="bold #bd93f9", agent="#8be9fd", cmd="#f1fa8c",
                     wait="#ff79c6", done="#50fa7b", fail="bold #ff5858", title="bold #f8f8f2", warn="bold #ffb86c",
                     code="#50fa7b on #44475a", box="ROUNDED"),
    "gruvbox":  dict(bg="#282828", fg="#ebdbb2", dim="#9b8e80", main="bold #fabd2f", agent="#83a598", cmd="#8ec07c",
                     wait="#d3869b", done="#b8bb26", fail="bold #fb5845", title="bold #fbf1c7", warn="bold #fe8019",
                     code="#fabd2f on #3c3836", box="SQUARE"),
    # Catppuccin Mocha
    "catppuccin": dict(bg="#1e1e2e", fg="#cdd6f4", dim="#82879e", main="bold #cba6f7", agent="#89b4fa", cmd="#f9e2af",
                       wait="#94e2d5", done="#a6e3a1", fail="bold #f38ba8", title="bold #b4befe", warn="bold #fab387",
                       code="#f5c2e7 on #313244", box="ROUNDED"),
    # Light: dark ink on paper, for light terminals.
    "paper":    dict(bg="#fbf8ef", fg="#262626", dim="#5f5f5f", main="bold #0b5cad", agent="#1a7f37", cmd="#8a5a00",
                     wait="#6f42c1", done="#707070", fail="bold #c62828", title="bold #111111", warn="bold #b34700",
                     code="#0b3d91 on #ebe4d3", box="ROUNDED"),
    # High contrast: pure black/white, one saturated hue per state, failures white on red.
    "contrast": dict(bg="#000000", fg="#ffffff", dim="#d0d0d0", main="bold #00ffff", agent="#00ff00", cmd="#ffff00",
                     wait="#ff5fff", done="#8a8a8a", fail="bold #ffffff on #d70000", title="bold #ffffff",
                     warn="bold #ff8700", code="bold #000000 on #d0d0d0", box="HEAVY"),
    # The terminal's own 16-colour palette (follows whatever scheme the terminal uses).
    "terminal": dict(bg="default", fg="default", dim="bright_black", main="bold cyan", agent="green", cmd="yellow",
                     wait="magenta", done="bright_black", fail="bold red", title="bold", warn="bold bright_yellow",
                     code="bold bright_white on bright_black", box="ROUNDED"),
}

FINISHED = {"completed", "failed", "killed", "stopped", "error"}

# Markdown in what the session and its agents say: `code`, **bold**, *italic*, [label](target).
# Single * needs a non-space inside both markers and no word character outside, so globs (a*b) stay text.
MD_INLINE = re.compile(r"`([^`\n]+)`|\*\*(?=\S)(.+?)(?<=\S)\*\*|(?<![\w*])\*(?=[^\s*])([^*\n]+?)(?<=[^\s*])\*(?![\w*])"
                       r"|\[([^\]\n]+)\]\(([^)\s]+)\)")
MD_HEAD = re.compile(r"^#{1,6}\s+(.*)")
MD_BULLET = re.compile(r"^(\s*)[-*+]\s+(.*)")
MD_FENCE = re.compile(r"^\s*```")


class MD(str):
    """A step's full text that is markdown (what was said), so a details pane renders it."""


# Wraps the detail pane's styled text; it never prints.
WRAP_CONSOLE = Console(file=io.StringIO(), width=1000, color_system=None)


def md_inline(src: str, style: str, th: dict) -> Text:
    """One line of inline markdown as styled text, with the markers dropped."""
    out = Text(style=style)
    pos = 0
    for m in MD_INLINE.finditer(src):
        out.append(src[pos:m.start()])
        code, bold, ital, label, _ = m.groups()
        if code is not None:
            out.append(code, style=th["code"])
        elif bold is not None:
            out.append_text(md_inline(bold, "bold", th))
        elif ital is not None:
            out.append(ital, style="italic")
        else:
            out.append(label, style="underline")
        pos = m.end()
    out.append(src[pos:])
    return out


def md_block(src: str, style: str, th: dict) -> Text:
    """A whole message: headings bold, bullets as •, fenced blocks in the code style, inline markdown in the rest."""
    lines, fenced = [], False
    for raw in src.splitlines() or [""]:
        if MD_FENCE.match(raw):
            fenced = not fenced
            continue
        if fenced:
            lines.append(Text(raw or " ", style=th["code"]))
        elif m := MD_HEAD.match(raw):
            lines.append(md_inline(m.group(1), f"bold {th['title']}", th))
        elif m := MD_BULLET.match(raw):
            line = Text(m.group(1) + "• ", style=style)
            line.append_text(md_inline(m.group(2), style, th))
            lines.append(line)
        else:
            lines.append(md_inline(raw, style, th))
    return Text("\n", style=style).join(lines)


# ---------- icons (the `icons` setting) ----------
# One table, keyed by meaning, one column per set: emoji (the default; the emoji chosen,
# else the symbols glyph), symbols (the look before the setting existed) and ascii (plain ASCII). Every state
# glyph, badge mark and key hint is read from here (icon(), state_icon(), Dashboard.ic()); an empty entry draws
# nothing, nor the space after it (that meaning had no mark before). Never put U+FE0F (VS16) in a glyph: VS Code's
# terminal ignores it, so a text-default symbol + VS16 is drawn 1 column wide while rich counts 2; use the bare
# codepoint, and list every non-ASCII glyph's width in XTERM_WIDTH below.
ICON_SETS = ("emoji", "symbols", "ascii")
ICON_DEFAULT = "emoji"
ICONS = {
    # states: box borders, the tree, the header, the session list, the info panel
    "running":         ("🏃", "●", "*"),     # an agent or the main session working
    "cmd_running":     ("🏃", "●", "*"),     # a background command (a gate, a test run) working
    "active":          ("🏃", "●", "*"),     # a session: working
    "waiting":         ("⏳", "◌", "~"),     # an agent waiting on its own background work
    "reported":        ("✅", "✓", "+"),
    "done":            ("✅", "✓", "+"),
    "failed":          ("❌", "✗", "x"),
    "dead":            ("💀", "✕", "X"),
    "idle":            ("💤", "○", "o"),     # inactive: quiet 2 min+ (an agent mid-turn, the session)
    "input":           ("◆", "◆", "="),      # a session waiting for your input
    "queued":          ("🔒", "◆", "="),     # a command waiting on the test lock
    "asking":          ("❓", "?", "?"),
    "permission":      ("!", "!", "!"),
    "your_turn":       ("◇", "◇", "<>"),
    "unread":          ("◈", "◈", "(+)"),
    "lock_held":       ("🧪", "■", "#"),     # a test run holding the test lock
    "monitor":         ("👀", "◷", "@"),     # a monitor watching (Monitor tool), in the tree and the info panel
    "cancelled":       ("⊘", "⊘", "/"),      # a deploy run cancelled
    "compacted":       ("⟲", "⟲", "(c)"),
    # badges (a box's border) and header items
    "errors":          ("✗", "✗", "x"),
    "same_file":       ("⇆", "⇆", "<->"),
    "compaction_soon": ("🗜", "", ""),
    "cache":           ("⏲", "", ""),
    "model":           ("🧠", "", ""),
    "cost":            ("💲", "≈$", "~$"),
    # words in every set: 🖥 and 🗄 drew as ▯ in VS Code's terminal font (owner screenshot), and 💾 reads as a disk
    "cpu":             ("cpu", "cpu", "cpu"),
    "mem":             ("mem", "mem", "mem"),
    "disk":            ("disk", "disk", "disk"),
    "bell_on":         ("🔔", "", ""),
    "bell_off":        ("🔕", "", ""),
    "paused":          ("⏸", "⏸", "||"),
    "recording":       ("●", "●", "*"),      # the header while R records the screen
    "resets":          ("↻", "↻", "in "),
    # key hints: the keys row and the overlays' hint lines
    "key_cycle":       ("🔀", "", ""),
    "key_zoom":        ("🔍", "", ""),
    "key_settings":    ("⚙", "", ""),
    "key_info":        ("ℹ", "", ""),
    "key_gauge":       ("📊", "", ""),
    "key_theme":       ("🎨", "", ""),
    "key_quit":        ("👋", "", ""),
    "arrows":          ("↑↓←→", "↑↓←→", "arrows"),
    "updown":          ("↑↓", "↑↓", "up/down"),
    "leftright":       ("←→", "←→", "left/right"),
    "enter":           ("⏎", "⏎", "Enter"),
    "up":              ("↑", "↑", "Up"),     # the help screen's key column
    "down":            ("↓", "↓", "Down"),
    "left":            ("←", "←", "Left"),
    "right":           ("→", "→", "Right"),
    # markers
    "selected":        ("▶", "▶", ">"),      # the selected box's title
    "pointer": ("▶", "▶", "*"),      # the cursor: the selected settings, help or info row (not ▸: that is a folded group)
    "current":         ("•", "•", "*"),      # the session list: where you were; the overview: the one on screen (▶ is the cursor only)
    "value_open":      ("‹", "‹", "<"),
    "value_close":     ("›", "›", ">"),
    "you":             ("»", "»", ">>"),     # a message you sent
    "tool":            ("▸", "▸", ">"),      # a tool call step
    "say":             ("•", "•", "-"),      # what was said
    "gauge_full":      ("▓", "▓", "#"),      # every bar: the ctx gauge and progress (meter, progress_text)
    "bar_empty":       ("░", "░", "."),
    "close":           ("✕", "✕", "x"),      # an overlay's close mark (top border, right; shown while the mouse is on)
    "maximize":        ("□", "□", "+"),      # a window's maximize button; restore while it is maximized (owner
    "restore":         ("❐", "❐", "="),      # "windows need a maximize / restore button"; it was + for both)
    # a group that folds (help's key groups, settings and info sections, a tree node with children)
    "fold_open":       ("▾", "▾", "v"),
    "fold_closed":     ("▸", "▸", ">"),
    # the process tree's branches and the scroll bars (the
    # ascii set drew them in box drawing, which is not plain ASCII)
    "tree_branch":     ("├─ ", "├─ ", "|- "),   # a child with a sibling under it
    "tree_last":       ("└─ ", "└─ ", "`- "),   # the last child
    "tree_pipe":       ("│  ", "│  ", "|  "),   # under a child with a sibling under it: its line goes on
    "bar_track":       ("│", "│", "|"),         # a scroll bar's track (scrollbar)
    "bar_thumb":       ("█", "█", "#"),         # its thumb (scrollbar, hscrollbar)
    "hbar_track":      ("─", "─", "-"),         # a sideways bar's track (hscrollbar)
}
# How many columns VS Code's terminal (xterm.js with Unicode 11 widths) draws each non-ASCII glyph above:
# 2 for an emoji with Emoji_Presentation=Yes (emoji-data.txt; all of these are also East Asian Width W and in
# Unicode <= 11, so the Unicode 11 table has them), 1 for everything else, text-default emoji included
# (Emoji_Presentation=No: ⚙ ℹ 🗜 ⏲ 🖥 🗄; East Asian Width N). Python's unicodedata has no Emoji_Presentation,
# so the table is hardcoded; verified against emoji-data.txt, unicodedata.east_asian_width and VS
# Code's own @xterm/addon-unicode11 (0.10.0-beta.301) wcwidth(). tests/test_icons.py asserts rich's cell_len
# agrees for every glyph: one where they disagree would misalign the borders and must be dropped.
XTERM_WIDTH = {
    **dict.fromkeys("🏃⏳✅❌💀🔒❓🧪💲💾🔔🔕🔀🔍📊🎨👋🧠👀💤", 2),
    **dict.fromkeys("⚙ℹ🗜⏲🖥🗄", 1),
    **dict.fromkeys("●◌✓✗✕○◆◇◈■□❐◷⊘⟲⇆≈⏸↻↑↓←→⏎▶▸▾‹›»•█▓░", 1),
    **dict.fromkeys("━┃┏┓┗┛┣┫┳┻╋", 1),   # heavy box drawing: the comet's head (spyrig.motion.HEAVY)
    **dict.fromkeys("─│├└", 1),         # the tree's branches and the scroll bars' tracks (symbols, emoji)
    **dict.fromkeys("⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏⣾⣷⣯⣟⡿⢿⣻⣽", 1),   # spinner frames (spyrig.motion.SPINNERS): braille, East Asian Width N
    # the other spinner styles (spyrig.motion.SPINNER_STYLES): one cell, and the emoji ones (Emoji_Presentation=Yes) two
    **dict.fromkeys("◜◠◝◞◡◟◐◓◑◒◴◷◶◵⠈⠐⠠⢀⡀⠄⠂⠁▁▃▄▅▆▇✶✸✹✺✷", 1),
    # an inactive box falling asleep (spyrig.motion.SNOOZES)
    **dict.fromkeys("🙂😐😑😪🥱😌😴", 2), **dict.fromkeys("◉◒–", 1),
    **dict.fromkeys("🌑🌒🌓🌔🌕🌖🌗🌘🕛🕐🕑🕒🕓🕔🕕🕖🕗🕘🕙🕚🌍🌎🌏", 2),
}


def icon(meaning: str, icons: str = "symbols") -> str:
    """The glyph for a meaning in an icon set (an unknown set: the default)."""
    return ICONS[meaning][ICON_SETS.index(icons if icons in ICON_SETS else ICON_DEFAULT)]


def icon_sp(meaning: str, icons: str = "symbols") -> str:
    """The glyph and a space, or nothing when the set has no glyph for it."""
    g = icon(meaning, icons)
    return g + " " if g else ""


# A task notice's raw status (the info panel shows it when no box is left for the task). The symbols and
# ASCII sets keep their old look for these (the running mark); the emoji show what the status means.
STATUS_MEANING = {"completed": "done", "error": "failed", "killed": "dead", "stopped": "dead"}


def state_icon(state: str, icons: str = "symbols", kind: str = "") -> str:
    """A state's glyph; a running command gets its own (🏃 in emoji), a running monitor its (👀); an unlisted state
    draws as running."""
    if state == "stopped" and kind in ("workflow", "agent"):
        state = "cancelled"   # a workflow run (or its agent) stopped before it ended: ⊘ in every set
    if icons == "emoji":
        state = STATUS_MEANING.get(state, state)
    if state not in ICONS:
        state = "running"
    if state == "running" and kind == "shell":
        state = "cmd_running"
    if state == "running" and kind == "monitor":
        state = "monitor"
    return icon(state, icons)


SESSION_LABEL = {"active": "active", "input": "waiting for input", "idle": "inactive", "dead": "dead",
                 "asking": "QUESTION FOR YOU"}

def session_mark(state: str, icons: str = "symbols") -> str:
    """A session state's glyph, padded to the set's widest session glyph so the labels after it line up."""
    w = max(cell_len(icon(k, icons)) for k in SESSION_LABEL)
    g = icon(state, icons)
    return g + " " * (w - cell_len(g))


SESSION_ROLE = {"active": "agent", "input": "warn", "idle": "dim", "dead": "done", "asking": "warn"}
