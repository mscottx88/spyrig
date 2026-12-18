# spyrig navigation model (owner 2026-12-01: "make sure all navigation is consistent")

The rules live in the comment block beside `KEY_SCREENS` in `scripts/spyrig/helptext.py`. `test_navigation_model.py` and
`test_group_nav.py` check them on rendered frames. `h j k l`, `n p`, `G` and `<` reach every handler as ← ↓ ↑ →,
PgDn PgUp, End and Home (KeyDecoder), so the aliases work wherever their keys do.

## Screen × key: before → after

Only cells that changed show "→". An empty cell means the key does nothing on that screen.

| Screen | ↑↓ | Tab / Shift+Tab | Home / End | PgUp / PgDn | ← → | Space | Enter | Esc | q | - / = | wheel | view follows the cursor |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| grid | box above / below | next / previous box, wrap | first / last box | page of boxes | box left / right | pause | zoom | clear filter | quit | | scroll the box under it | (pages) |
| process tree sidebar | row, clamp | the ring: the sidebar, then the boxes as drawn | first / last | ±10 rows → a page | fold / parent, unfold / first child | pause | zoom | clear filter | quit | - folds agents, again folds main → all or nothing (again: nothing); = all | row | recentered each move → follow_view |
| box beside the sidebar | scroll | next in the ring | oldest / newest | a page → a page less one (scroll_delta) | | pause | zoom | the keys back to the boxes | quit | | scroll | |
| zoom lines → a process window's listing | line | to the full text | first / live → oldest / newest (follows) | ±15 → a page | | pause | leave → back (zoom opened it: close; else restore) | clear search, leave → clear search, back | quit → close the window | | 3 lines | (own, no margin) → follow_view |
| zoom full text → a process window's details | scroll | to the lines (→ ends a find being typed) | top / bottom | ±15 → a page | | pause | next match (find) / leave | clear find, leave zoom → clear find, back to the lines, back | quit → close the window | | 3 lines | |
| help | group to group, or scroll when taller → key row to row (cursor ▶, lit), open headings skipped | next / previous heading (view jumped it to the top → follow_view); with a kept search: closed help → one row | first / last group → first / last row | scroll → a page of rows (from a heading: the ends → a page) | fold / unfold the group → on a heading fold / unfold (open: into its first row); on a row ← folds its group | toggle the group → heading: toggle; row: fold its group | toggle → heading: toggle; row: nothing | clear search, close | quit → close | all; again nothing | scroll → scroll, cursor kept in view | (scroll) → follow_view |
| settings | row to row, open headings skipped | next / previous heading (searching: one row) | first / last (also `g`) → first / last (`<` `G`) | a page | change value (exception) / heading: fold, unfold | row: fold its section; heading: toggle | row: change; heading: toggle | clear search, close | close | all; again nothing | row | recentered each move → follow_view |
| info list | task to task, open headings skipped | next / previous heading (searching: one row) | first / last | a page | heading: fold / unfold; task ←: fold its section | fold / toggle | zoom (no box: details) / toggle | clear search, close | close | all; again nothing | scrolled the list → moves the selection | minimal, no margin → follow_view |
| info details | scroll | back to the list | oldest / newest | a page (rows in view less one) | | | next match (find) | clear find, back to the list | close | | scroll | |
| session list `s` | row, clamp | row, wrap | first / last | → a page | | | switch | clear search, close | close (→ Q too) | | row | recentered each move → follow_view |
| overview `m` | row, clamp | row, wrap | first / last | → a page | | | switch | clear search, close | close | | row | recentered each move → follow_view |
| waiting `w` | row, clamp | row, wrap | → first / last | → a page | | | jump | clear search, close | close | | row | recentered each move → follow_view |
| history `H` | scroll | | top / bottom (newest / oldest: positional) | ±10 → a page | | | | clear search, close | close | | 3 lines | |
| viewer `e` | scroll | | top / follow (oldest / newest) | a page | | | next match (find) | clear find, close | close | | 3 lines | |
| filter prompt `/` | (typed) → moves the selection | → cycles the focus | → first / last | → a page | → as on the screen | typed | keep → done | clear | typed | typed | | |

## The rules after

- **Every screen:**
  - `q` closes the open screen and quits only from the main screen. The key that opened a screen closes it too.
    In a process window `q` closes that window (owner 2026-12-03, plan-v2 §5.3; until 2026-12-07 zoom was a view of the
    main screen and `q` quit from it too: redesign phase 2 made it a process window).
  - Esc steps back one level: it clears a kept search, then leaves a focused second pane, then closes the screen. A
    process window that zoom opened maximized closes; one maximized from a window goes back to its place (one docked
    into another window, which zoom maximized alone, docked there again: owner 2026-12-07); a floating
    one closes; a placed one (docked, tiled) gives the keys back (redesign phase 2, 2026-12-07).
  - The view follows the cursor with `follow_view`: it scrolls only as far as needed, with one line to spare, never recenters and never jumps a heading to the top.
  - The wheel moves a selection where there is one and scrolls text where there is not.
- **Plain lists** (`list_step`): ↑↓ one row, clamped; Tab and Shift+Tab one row, wrapping; Home and End the ends; PgUp and PgDn a page; Enter acts on the row; 1–9 pick a numbered row.
- **Grouped lists** (help, settings, info, and the sidebar's folds):
  - ↑↓ go item to item. An open heading is never a stop, a folded one is, and a blank line never is.
  - Tab and Shift+Tab go heading to heading.
  - On a heading, ← folds, → unfolds, and Space or Enter toggle. On an item, Space folds its group.
  - `-` / `=` fold and unfold everything, all or nothing; a second `-` changes nothing. `-` puts an item's cursor on
    its heading; `=` leaves the cursor where it was (on a folded heading: onto that group's first item).
  - One stepper, `grouped_step` (on top of `list_step`): PgUp and PgDn a page from wherever the cursor is, a heading
    included; while a `/` search shows its matches no heading is a stop and Tab moves one item.
  - One search, `Search` (as every screen's): Enter keeps, Esc clears, a pasted `esc` is text, a click ends the typing.
  - Footers via `fit_keys`: position first (`range_note`), the Esc hint last (`Esc close`, `Esc clear` while a search
    is typed or kept, `Esc back` in info's details).
- **Plain lists share one handler and one look** (`plain_list_key`, `list_body`, `clamp_listed`): the search line on
  top, "no … matches" under the table, a scroll bar and `12–42 of 101` in the footer when the rows overflow; Esc, `q`,
  `Q` and the opening key close each.
- **Text panes:** ↑↓ a line, PgUp and PgDn a page (`scroll_delta`: the rows in view less one), Home and End the top and
  bottom. They are positional: End is the newest line where the newest is at the bottom (a process window, the viewer,
  the box beside the sidebar); history lists newest first, so there Home is the newest and End the oldest. A scroll bar and
  `range_note` when they overflow.
- **One find in a pane** (`find_key`, `find_matches`, `seek_match`, `light_found`): a process window's details, the viewer and
  info's details match a line holding every word typed and light each word in it; `match 2 of 7` or `no match`.
- **Footers** (`footer` over `fit_keys`): where the view is first, then the hints that fit, the Esc hint always last and
  right-aligned. `Esc close` closes an overlay, `Esc back` leaves a focused pane, `Esc clear` while a search is typed or
  kept; `↑↓ move` on lists, `↑↓ scroll` on panes; `/ search` filters a list, `/ find` finds in a pane; `⏎ switch`
  changes session; `•` marks the session on screen (▶ is the cursor only).
- **Keys row:** every screen names its own (`screen_name`, `KEY_SCREENS`): the overview, history and zoom's full text
  have rows of their own now (they showed the grid's, or zoom's line keys); a process window's are `process` and
  `process:detail` (they were `zoom` and `zoom:detail`).

## Exceptions kept (owner decisions)

- **Settings:** ←→ on a row change its value, so a section folds from its heading (reached with Tab) or with Space.
- **Main screen:**
  - Tab and Shift+Tab cycle the focus: one ring that follows the screen (owner 2026-12-08: "Tab follows the screen"), also after boxes were dragged: the process tree sidebar when it is on, then the boxes left to right, top to bottom, page by page; Shift+Tab is the reverse.
  - Space pauses.
  - In the grid, ← → move between boxes.
- **Finds:** with a kept find in a process window's details, the viewer or info's details, Enter and `]` go to the next match and `[` to the previous (one rule for all three: a line holding every word, each word lit). `n` is PgDn, so it can't be "next match". Elsewhere `]` and `[` switch session.
- **Help:** any key that is not a navigation key closes it, `q` included.
