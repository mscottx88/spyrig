"""Saved layouts: the windows' places, sizes and states kept under a name, switched to, copied, renamed and deleted;
the list window (L) and the Window menu's Saved layouts."""
from __future__ import annotations

from pathlib import Path
from rich import box
from rich.console import Group
from rich.table import Table
from rich.text import Text
from spyrig import panes
from spyrig import windows
from spyrig import menu as menus
from spyrig.keyboard import Typed, TEXT_ENTRY
from spyrig.lists import clamp_listed, follow_view, footer, range_note
from spyrig.named import KEEP_NAMED, clean_name, free_name, load_named, named_file, same_name, save_named

DEFAULT = "Default"      # the one built-in layout: what W r gives


def read_layout(rec) -> dict:
    """A saved layout, read leniently: what cannot be read is left out, so a file edited by hand never stops the app."""
    rec = rec if isinstance(rec, dict) else {}
    strings = lambda v: [x for x in v if isinstance(x, str) and x] if isinstance(v, list) else []
    table = lambda v: v if isinstance(v, dict) else {}

    def free(v):
        ok = isinstance(v, list) and len(v) == 4 and all(
            isinstance(x, (int, float)) and not isinstance(x, bool) and 0 <= x <= 1 for x in v)
        return list(v) if ok else None
    rows = []
    for row in rec["wins"] if isinstance(rec.get("wins"), list) else ():
        if isinstance(row, dict) and (tabs := strings(row.get("panes"))):
            rows.append({"panes": tabs, "on": row.get("on"), "members": strings(row.get("members")),
                         "dock": windows.read_dock(row.get("dock")), "free": free(row.get("free")),
                         **{k: row.get(k) is True for k in ("max", "min", "default")}})
    v = table(rec.get("viewer"))
    return {"wins": rows,
            "groups": {h: {**js, "panes": strings(js.get("panes"))} for h, js in table(rec.get("groups")).items()
                       if isinstance(js, dict)},
            "boxes": strings(rec.get("boxes")), "closed": strings(rec.get("closed")),
            "pages": [p if isinstance(p, dict) else None for p in rec["pages"]] if isinstance(rec.get("pages"), list) else [],
            "room": room if (room := rec.get("room")) and free([0, 0, *room] if isinstance(room, list) else None) else None,
            "procs": {k: js for k, js in table(rec.get("procs")).items() if isinstance(js, dict)},
            "viewer": v if isinstance(v.get("file"), str) and v["file"] else None,
            "tree": rec.get("tree") is True, "info_shut": rec.get("info_shut") is True,
            "beside": rec["beside"] if isinstance(rec.get("beside"), str) else None,
            "sel": rec["sel"] if isinstance(rec.get("sel"), str) else None,
            "page": rec["page"] if type(rec.get("page")) is int and 0 <= rec["page"] < 1000 else 0,
            "apart": {p: at for p, r in table(rec.get("apart")).items() if (at := free(r))},
            "front": rec["front"] if isinstance(rec.get("front"), str) else None}


class LayoutsMixin:
    """Part of Dashboard (spyrig/main.py): methods and class attributes only; the state is the Dashboard's own
    (SessionMixin.__init__)."""

    # The list is one for every session: a file beside the settings (named.py), read again when it is asked for, so two
    # spyrigs open at once see each other's and neither writes over the other's. With --fresh nothing is read or
    # written: the list is this run's. A process window is saved without its session's name, so a layout works in any
    # session that lists that process.
    LAYOUTS = "layouts"
    layouts = None           # the list window, open: {"i", "names", "search", "ask": the name typed, "sure": to delete}

    # ---------- the list ----------
    def layouts_saved(self) -> dict | None:
        """{name: layout}, the user's own, in the order saved; None: their file cannot be read (load_named)."""
        lead = self.together()[0]
        if not getattr(getattr(self, "a", None), "remember", False):
            return dict(lead.__dict__.get("_layouts_run") or {})
        return load_named(self.LAYOUTS)

    def layouts_write(self, items: dict) -> bool:
        lead = self.together()[0]
        if not getattr(getattr(self, "a", None), "remember", False):
            lead._layouts_run = dict(items)
            return True
        return save_named(self.LAYOUTS, items)

    def layout_names(self) -> list[str]:
        """Every layout there is to choose: the built-in one, then the user's own."""
        return [DEFAULT, *(self.layouts_saved() or {})]

    def layout_on(self, name: str | None) -> None:
        """The layout chosen last (the list's mark), for every session of the frame."""
        for m in self.together():
            m._layout_on = name

    def layout_change(self, do: str, name: str, new: str = "") -> bool:
        """save (the windows as they are, under `new`), copy, rename (`name` to `new`) or delete: into the list as the
        file has it now. False: nothing changed (it says why)."""
        items = self.layouts_saved()
        if items is None:
            self.flash(f"{named_file(self.LAYOUTS).name} cannot be read: nothing changed. Mend it or move it away")
            return False
        old = same_name(items, name) if name else None
        if do != "save" and old is None:
            self.flash(f"{name}: no longer there")
            return False
        if do in ("save", "copy") and len(items) >= KEEP_NAMED and same_name(items, new) is None:
            self.flash(f"{KEEP_NAMED} layouts is the most: delete one first")
            return False
        if do == "save":
            took = same_name(items, new)
            items = {(new if k == took else k): v for k, v in items.items()}
            items[new] = self.layout_record()
        elif do == "copy":
            items[new] = items[old]
        elif do == "rename":
            items = {(new if k == old else k): v for k, v in items.items()}
        else:
            del items[old]
        if not self.layouts_write(items):
            self.flash("the layouts could not be saved")
            return False
        if do == "save" or (do == "rename" and self.__dict__.get("_layout_on") == old):
            self.layout_on(new)
        elif do == "delete" and self.__dict__.get("_layout_on") == old:
            self.layout_on(None)
        self.flash({"save": f"layout saved: {new}", "copy": f"copied to {new}", "rename": f"renamed to {new}",
                    "delete": f"deleted {name}"}[do])
        return True

    # ---------- what is saved ----------
    def layout_id(self, p) -> str | None:
        """A window's id as a layout has it: a process window's without its session. None: not saved (the list itself)."""
        if p == self.LAYOUTS:
            return None
        mine = self.proc_wid("")
        if isinstance(p, str) and p.startswith(self.PROC):
            return self.PROC + p[len(mine):] if p.startswith(mine) else None
        return p

    def layout_here(self, name: str) -> str:
        """The id, in this session, of a window as a layout has it."""
        return self.proc_wid(name[len(self.PROC):]) if name.startswith(self.PROC) else name

    def layout_record(self) -> dict:
        """Everything a layout brings back, as saved: every window (Desk.layout_json), the pages of boxes, the boxes there
        were and those closed, each process window's split, the file in the viewer, the tree open or not, the process
        beside the tree, and the window with the keys."""
        desk = self.desk()
        grids = (self.__dict__.get("box_grids") or [])[:len(self.__dict__.get("per_page") or [])]
        rec = {**desk.layout_json(self.layout_id), "tree": bool(self.__dict__.get("sidebar")),
               "boxes": [*(getattr(self, "order", None) or []), *(["deploys"] if getattr(self, "deploys", None) else [])],
               "closed": list(self.shut())[-windows.KEEP:],
               "pages": [g.to_json() if g.moved() else None for g in grids], "procs": {},
               "sel": getattr(self, "sel", "main"), "page": getattr(self, "page", 0)}   # (they say which page shows, and which box is maximized there)
        for wid in self.proc_windows() if self.__dict__.get("_procs") else ():
            own = {f"{wid}/{k}": f"{self.layout_id(wid)}/{k}" for k in self.PROC_PARTS}
            rec["procs"][self.layout_id(wid)] = {**panes.renamed(self.grid_of(wid).to_json(), own),
                                                 "focus": self._procs[wid]["z"].get("focus")}   # (the part a small one shows)
        v = self.__dict__.get("viewer")
        if v:
            rec["viewer"] = {"file": str(v["fv"].path), "what": v["what"]}
        if (stand := self.proc_standing()) is not None:
            rec["beside"] = self.layout_id(stand)
        shown = lambda n: not n or ((w := desk.win_of(n)) is not None and not w.min)
        front = next((n for n in reversed(self.__dict__.get("_recent") or []) if n != self.LAYOUTS and shown(n)), "")
        rec["info_shut"] = bool((self.__dict__.get("info") or {}).get("shut"))   # (not there with nothing listed: not closed)
        rec["apart"] = {n: [round(max(0.0, min(1.0, v / size)), 5) for v, size in zip(at, (desk.W, desk.H) * 2)]
                        for p, at in (self.__dict__.get("_part_shut") or {}).items() if (n := self.layout_id(p))}
        rec["room"] = self.layout_room()
        rec["front"] = self.layout_id(front or self.DOC)
        return rec

    # ---------- switching ----------
    # A layout is put in place by the next frame (workspace): layout_open opens what it has and is not open, the frame
    # lays those out, layout_place puts every window where the layout has it, all of it one undo step.
    def use_layout(self, name: str) -> None:
        """Switch to a layout: Default resets as W r does; another puts its windows back. A window that is not there now
        is skipped and one it does not name stays as it is, without a message."""
        if name == DEFAULT:
            self.reset_layout()
            return
        items = self.layouts_saved() or {}
        got = same_name(items, name)
        if got is None:
            self.flash(f"{name}: no longer there")
            return
        self._layout_next = read_layout(items[got])
        self.layout_on(got)

    def reset_layout(self) -> None:
        """W r: the windows and the panes as they open, one undo step (the layouts saved stay)."""
        with self.one_undo():
            self.desk().command("r")
            self.procs_home()
            self.flash(self.arrange_panes("r"))
        self.layout_on(DEFAULT)

    def layout_open(self, ns: dict) -> dict:
        """The windows the layout chosen has, opened or brought home, before the frame lays them out: what layout_place
        puts in place."""
        rec, desk = self.__dict__.pop("_layout_next"), self.desk()
        before, keys = desk.layout_step(), self.front_window()
        rec["ids"] = ids = {n: self.layout_here(n) for r in rec["wins"] for n in (*r["panes"], *r["members"])}
        want = {*ids.values(), *([self.layout_here(rec["beside"])] if rec["beside"] else [])}
        stand = self.proc_standing()
        if stand is not None:                    # (beside the tree: out while the windows move, back there after)
            desk.stand_out(self.DOC, self._procs[stand]["rect"])
        self.grid_boxes(ns)
        procs = self.__dict__.get("_procs") or {}
        was = (*self.pane_undo(), self.parts_now(), {w: r["grid"].to_json() for w, r in procs.items()})
        info = self.__dict__.get("info")
        extra = {"tree": bool(self.__dict__.get("sidebar")), "opened": [], "sel": getattr(self, "sel", "main"), "page": getattr(self, "page", 0), "keys": keys, "room": self.layout_room(),
                 "shut": bool((info or {}).get("shut")),
                 "besides": {w: r.get("beside") for w, r in procs.items()},
                 "pages": [g.to_json() if g.moved() else None for g in self.__dict__.get("box_grids") or []]}
        recent = list(self.__dict__.setdefault("_recent", []))
        recent = recent if "" in recent else ["", *recent]
        self.sidebar = rec["tree"]
        self.layout_boxes(rec, want)
        extra["opened"] += self.layout_dialogs(rec, want)
        extra["opened"] += self.layout_procs(rec, want, ns)
        if rec["sel"] in self.order:
            self.sel, self.page = rec["sel"], rec["page"]
        self.layout_pages(rec["pages"], rec["room"], ns)
        opened = [n for n in want if n not in recent and n != self.DOC and self.window_open(n)]
        self._recent[:] = [*opened, *recent]     # (behind the windows there were: they have not had the keys)
        self._show = [n for n in self.__dict__.get("_show") or [] if n not in opened]
        self._was_open = [*self.__dict__.get("_was_open", []), *opened]   # (not brought to the front as just opened)
        return {"rec": rec, "before": before, "step": (*was, extra), "keys": keys, "want": want, "stand": stand}

    def layout_pages(self, pages: list, room: list | None, ns: dict) -> None:
        """The pages of boxes as a layout has them, from the next frame on. Tiled at once in the room they had (fractions
        of the workspace), as what gives way to the session's window depends on what its boxes need."""
        page, desk = self.page, self.desk()
        for again in (True, False) if room and ns else (False,):
            self._layout_pages, self._pages_key, self.page = pages, None, page
            if again:
                self.box_pages(ns, (0, 0, max(1, round(room[0] * desk.W)), max(1, round(room[1] * desk.H))))

    def layout_room(self) -> list | None:
        at, desk = self.__dict__.get("_box_rect"), self.desk()
        return [round(min(1.0, at[2] / desk.W), 5), round(min(1.0, at[3] / desk.H), 5)] if at is not None else None

    def window_open(self, n: str) -> bool:
        return n in self.open_overlays() or n in (self.__dict__.get("_procs") or {}) or n in (self.__dict__.get("_parts") or {}) \
            or (n == self.TREE and bool(self.__dict__.get("sidebar")))

    def layout_boxes(self, rec: dict, want: set) -> None:
        """The boxes closed, at home or in windows of their own as the layout has them; one it never knew stays as it is."""
        known = {*rec["boxes"], *rec["closed"], *(n.partition("/")[2] for n in rec["ids"] if n.startswith(self.DOC + "/"))}
        was = list(self.shut())
        shut = {**{p: None for p in was if p not in known}, **{p: None for p in rec["closed"]}}
        self.shut().clear()
        self.shut().update(shut)
        places = self.__dict__.setdefault("_part_shut", {})
        for p in [p for p in places if p in known]:
            del places[p]
        places.update({p: self.layout_apart(at) for p, at in rec["apart"].items() if p in shut})
        parts, rects = self.__dict__.setdefault("_parts", {}), self.__dict__.setdefault("_part_rects", {})
        for wid in [w for w in parts if w.startswith(self.DOC + "/")]:
            if self.part_of(wid) in known and wid not in want:
                self.close_part(wid, home=True)
        listed = {*(self.__dict__.get("_boxes") or {}), *(["deploys"] if getattr(self, "deploys", None) else [])}
        for wid in sorted(w for w in want if w.startswith(self.DOC + "/")):
            p = wid[len(self.DOC) + 1:]
            if p in listed and wid not in parts:
                self.shut().pop(p, None)
                parts[wid], rects[wid] = "grid", tuple(self.proc_rect())
        self.order = [b for b in self.__dict__.get("_boxes") or {} if b not in self.shut()]

    def layout_apart(self, at: list) -> tuple:
        """Where a window closed in the layout opens again (_part_shut: close_part), of its fractions of the workspace."""
        desk = self.desk()
        return tuple(round(v * size) for v, size in zip(at, (desk.W, desk.H) * 2))

    def layout_dialogs(self, rec: dict, want: set) -> list:
        """The dialogs the layout has, open; those opened."""
        out, open_ = [], self.open_overlays()
        for n in self.OVERLAYS:
            if n not in want or n in open_ or n == self.LAYOUTS or n == self.DETAILS:
                continue
            v = rec["viewer"]
            if n == "viewer" and not (v and Path(v["file"]).is_file()):
                continue
            if self.open_saved(n, rec):
                out.append(n)
        info = self.__dict__.get("info")
        if info is not None and "info" in want:
            info.pop("shut", None)
            if rec["info_shut"]:
                info["shut"], info["focus"] = True, "list"
        return out

    def layout_procs(self, rec: dict, want: set, ns: dict) -> list:
        """The process windows the layout has whose process is listed, open and split as saved, the part that was in a
        window of its own out again; those opened."""
        out, sel = [], getattr(self, "sel", None)
        self._ns_all = self.__dict__.get("_ns_all") or ns
        for name in list(dict.fromkeys([*rec["procs"], *([rec["beside"]] if rec["beside"] else [])])):
            nid = name[len(self.PROC):]
            wid = self.proc_wid(nid)
            if not name.startswith(self.PROC) or nid == "finished" or nid not in self._ns_all:
                continue
            if wid not in (self.__dict__.get("_procs") or {}):
                if self.open_proc(nid, place=None) != wid:
                    continue
                out.append(wid)
            else:
                self._procs[wid].update(docked=None, born_max=False)
            g = self.grid_of(wid)
            for part in (f"{wid}/{k}" for k in self.PROC_PARTS):
                (self.__dict__.get("_part_shut") or {}).pop(part, None)
                if self.part_window(part) == part and part not in want:
                    self.close_part(part, home=True)
                if (at := rec["apart"].get(f"{name}/{part[len(wid) + 1:]}")) is not None and part not in want:
                    self.__dict__.setdefault("_part_shut", {})[part] = self.layout_apart(at)
            if (js := rec["procs"].get(name)) is not None:
                if js.get("focus") in ("list", "detail"):
                    self._procs[wid]["z"]["focus"] = js["focus"]
                g.from_json(panes.renamed(js, {f"{name}/{k}": f"{wid}/{k}" for k in self.PROC_PARTS}))
            for k in self.PROC_PARTS:            # (one of the two at a time is out)
                part = f"{wid}/{k}"
                if part in want and self.proc_out(wid) in (None, part):
                    g.open(part)
                    if g.close(part):
                        self.__dict__.setdefault("_parts", {})[part] = wid
                        self.__dict__.setdefault("_part_rects", {})[part] = tuple(self.proc_rect())
                elif part in want or (js is not None and part in g.closed and self.part_window(part) is None and k == "list"):
                    g.open(part)
        self.sel = sel
        return out

    def layout_place(self, got: dict) -> None:
        """The windows put where the layout has them, now that the frame has laid them all out (layout_keys does the rest)."""
        rec, desk, ids = got["rec"], self.desk(), got["rec"]["ids"]
        here = {**ids, **{h: self.layout_here(h) for h in rec["groups"]}}
        move = lambda names: [here[n] for n in names]
        rows = [{**r, "panes": move(r["panes"]), "members": move(r["members"]), "on": here.get(r["on"])
                 if isinstance(r["on"], str) else None} for r in rec["wins"]]
        groups = {here[h]: panes.renamed(js, here) for h, js in rec["groups"].items()}
        if self.TREE in desk.panes:
            desk.mins[self.TREE] = self.SIDE_MIN
            self._tree_loaded = True             # (it is placed here, not where the settings had it)
        with self.one_undo():
            desk.place_layout(rows, groups, got["before"])
            self.pane_undo(got["step"])
        self._tree_host = desk.host_of(self.TREE)   # (docked at the width saved, not at the default one)

    def layout_keys(self, got: dict) -> None:
        """Once the frame has laid the windows out there: the process beside the tree again, and the keys."""
        rec, desk = got["rec"], self.desk()
        self._frame_memo = {} if self.__dict__.get("_frame_memo") is not None else None
        self.layout_beside(rec, got["stand"], got["want"])
        if got["step"][-1]["tree"] != rec["tree"]:
            self.remember()                      # (the tree open or closed is a setting)
        keys = got["keys"]
        if keys in got["want"] or not keys or not self.window_open(keys):   # (else a window it does not name keeps them)
            keys = self.layout_here(rec["front"]) if rec["front"] else self.DOC
        w = desk.win_of(keys)
        if w is not None and not w.min:
            self.focus_pane(keys)

    def layout_beside(self, rec: dict, stand: str | None, want: set) -> None:
        """The process that stood in for the boxes beside the tree: the layout's, else the one that did, which stays, but
        for one the layout has in a place of its own (`want`)."""
        beside = self.layout_here(rec["beside"]) if rec["beside"] else None
        procs = self.__dict__.get("_procs") or {}
        if stand in procs and stand != beside and (beside in procs or stand in want):
            procs[stand].pop("beside", None)     # (W z brings it back: layout_back)
            self.desk().mins.pop(stand, None)
            stand = None
        wid = beside if beside in procs else stand
        if wid is None or wid not in procs:
            return
        old, desk = procs[wid].pop("beside", None), self.desk()
        desk.mins[wid] = self.BOX_MIN
        if desk.stand_in(wid, self.DOC, squeeze=True):
            procs[wid].update(born_max=False, docked=None, beside=old or {"born": True, "was": None, "from": self.TREE})
        else:
            desk.mins.pop(wid, None)

    def layout_back(self, extra: dict) -> None:
        """W z after a switch: the tree open or closed as it was, the pages of boxes, what the switch opened closed."""
        self.sidebar, self.sel, self.page = extra["tree"], extra["sel"], extra["page"]
        self.layout_pages(extra["pages"], extra["room"], self.__dict__.get("_ns") or {})
        for n in extra["opened"]:
            if n in self.open_overlays():
                self.close_overlay(n)
            elif n in (self.__dict__.get("_procs") or {}):
                self.close_proc(n)
        if (info := self.__dict__.get("info")) is not None:
            info["shut"] = extra["shut"]
        desk, stands = self.desk(), self.desk().stand_in_for(self.DOC)
        for wid, came in extra["besides"].items():   # (what Esc does with the process beside the tree: proc_unstand)
            if (r := (self.__dict__.get("_procs") or {}).get(wid)) is None:
                continue
            r.pop("beside", None)
            desk.mins.pop(wid, None)
            if came is not None and wid == stands:
                r["beside"], desk.mins[wid] = came, self.BOX_MIN
        self._tree_host = desk.host_of(self.TREE)
        desk.active = extra["keys"] if extra["keys"] and self.window_open(extra["keys"]) else self.DOC   # (after_desk)
        self.remember()

    # ---------- the list window (L) ----------
    def layouts_listed(self) -> list[int]:
        """The rows the / search leaves (indexes into its names), every one without a search."""
        v = self.__dict__.get(self.LAYOUTS) or {}
        names, s = v.setdefault("names", self.layout_names()), v.get("search")
        return [n for n, name in enumerate(names) if s is None or not s.kept or s.matches(name)]

    def open_layouts(self) -> None:
        names, on = self.layout_names(), self.__dict__.get("_layout_on")
        self.layouts = {"i": names.index(on) if on in names else 0, "names": names}

    def layouts_again(self, name: str | None = None) -> None:
        """The list read again (after a change, or at a data refresh: another spyrig may have changed it), the cursor on
        `name`, else on the name it was on."""
        v = self.layouts
        was = name or (v["names"][v["i"]] if v["i"] < len(v["names"]) else DEFAULT)
        v["names"] = names = self.layout_names()
        v["i"] = names.index(was) if was in names else min(v["i"], len(names) - 1)

    def layouts_ask(self, do: str, of: str = "") -> None:
        """The name asked for in the list window: to save under, to copy to, or the new one."""
        names = self.layout_names()
        q = "" if do == "save" else of if do == "rename" else free_name(names, f"{of} copy")
        self.layouts.pop("sure", None)
        self.layouts["ask"] = {"do": do, "of": of, "q": q, "note": ""}
        TEXT_ENTRY.set()

    def layouts_ask_end(self) -> None:
        """The name's prompt closed, nothing done (Esc, a click)."""
        v = self.__dict__.get(self.LAYOUTS)
        if v and v.pop("ask", None) is not None:
            TEXT_ENTRY.clear()

    def layout_save_as(self) -> None:
        """Window > Save the layout as…: the list window, asking for the name."""
        self.open_dialog(self.LAYOUTS)
        self.front(self.LAYOUTS)
        self.layouts_ask("save")

    def layouts_ask_key(self, k) -> bool:
        """A key while a name is typed."""
        ask = self.layouts["ask"]
        if isinstance(k, Typed) or (len(k) == 1 and k.isprintable()):
            ask["q"], ask["note"] = (ask["q"] + k)[:200], ""
        elif k in ("\x7f", "\x08"):
            ask["q"], ask["note"] = ask["q"][:-1], ""
        elif k == "esc":
            self.layouts_ask_end()
        elif k == "enter":
            self.layouts_ask_done(ask)
        return True

    def layouts_ask_done(self, ask: dict) -> None:
        """Enter on the name: done when it can be; else the prompt stays and says why. A name taken by another layout is
        saved over by a second Enter, never copied or renamed onto."""
        name, names = clean_name(ask["q"]), self.layout_names()
        took = same_name(names, name) if name else None
        if ask["do"] == "rename" and took == ask["of"]:
            took = None                          # (its own name: another case of it, or as it was)
        if not name:
            ask["note"] = "type a name"
        elif took == DEFAULT:
            ask["note"] = f"{DEFAULT} is built in: another name"
        elif took is not None and (ask["do"] != "save" or ask["note"] != self.SAVE_OVER):
            ask["note"] = self.SAVE_OVER if ask["do"] == "save" else "there is one: another name"
        else:
            self.layouts_ask_end()
            if self.layout_change(ask["do"], ask["of"], name):
                self.layouts_again(name)
            else:
                self.layouts_again()

    SAVE_OVER = "there is one: Enter again saves over it"

    def layouts_key(self, k) -> bool:
        """The list window's keys (plain_list_key): Enter, 1–9 or a double-click use a layout; s saves the windows as
        they are, c copies, r renames, d deletes (d again: sure)."""
        v = self.layouts
        if v.get("ask") is not None:
            return self.layouts_ask_key(k)
        if (sure := v.pop("sure", None)) is not None:   # asked whether to delete it: d does, any other key keeps it
            if k == "d":
                self.layout_change("delete", sure)
                self.layouts_again()
            return True
        names = v.setdefault("names", self.layout_names())
        got = self.plain_list_key(self.LAYOUTS, k, self.layouts_listed, "L", lambda n: self.use_layout(names[n]))
        if got is not None:
            return got
        listed = self.layouts_listed()
        name = names[v["i"]] if v["i"] in listed else None
        if k == "s":
            self.layouts_ask("save")
        elif k in ("c", "r", "d") and name is not None:
            if name == DEFAULT:
                self.flash(f"{DEFAULT} is built in: it stays as it is")
            elif k == "d":
                v["sure"] = name
            else:
                self.layouts_ask("copy" if k == "c" else "rename", name)
        return True

    def layouts_size(self, H: int, W: int) -> tuple[int, int]:
        """The list window's size: as low as its rows, the prompt's row always there."""
        return min(W - 4, 76), max(6, min(H - 2, len(self.layouts.get("names") or ()) + 4))

    def layouts_panel(self, w: int, h: int, fresh: bool = False):
        v = self.layouts
        if fresh and v.get("ask") is None and "sure" not in v:
            self.layouts_again()
        listed, names = clamp_listed(v, self.layouts_listed()), v["names"]
        s, ask, sure = v.get("search"), v.get("ask"), v.get("sure")
        searching, cur, on = s is not None and s.active, self.ic("current"), self.__dict__.get("_layout_on")
        t = Table.grid(expand=True, padding=(0, 2))
        for col in ("#", "name", "what"):
            t.add_column(no_wrap=True, overflow="ellipsis", ratio=1 if col == "what" else None,
                         justify="right" if col == "#" else "left")
        room = max(1, h - 3 - searching)         # (the borders and the last row: the prompt's)
        v["room"] = room
        at = listed.index(v["i"]) if v["i"] in listed else 0
        top = v["top"] = follow_view(v.get("top", 0), at, at, room, len(listed))
        pad = " " * (len(cur) + 1)
        for pos, n in enumerate(listed[top:top + room], top):
            name = names[n]
            cells = [Text(str(pos + 1), style=self.th["dim"]),
                     Text((f"{cur} " if name == on else pad) + name, style=self.th["main"] if name == on else self.th["fg"]),
                     Text("built in, as W r" if n == 0 else "", style=self.th["dim"])]
            if s is not None:
                cells[1] = self.mark(cells[1], s)
            if n == v["i"]:
                cells[1] = self.lit_name(cells[1])
            t.add_row(*cells, style=self.row_style(None, ("layout", n)))
        body = self.list_body(t, s, len(listed), len(names), "layout", room, top, self.LAYOUTS, header=False)
        if ask is not None or sure is not None:
            body = self.layouts_prompt(body, ask, sure, room - max(min(room, len(listed)), 0 if listed else 1))
        up, ent = self.ic("updown"), self.ic("enter")
        hints, last = [f"{up} move", f"{ent} use", "s save", "c copy", "r rename", "d delete", "/ search", "1–9 use"], \
            self.list_esc(s, self.LAYOUTS)
        if ask is not None:
            hints, last = [f"{ent} done"], "Esc cancel"
        elif sure is not None:
            hints, last = ["d delete"], "Esc keep"
        sub = footer(hints, last, w - 6, range_note(top, room, len(listed)))
        return self.overlay_box(body, win=self.LAYOUTS, title=Text(" saved layouts ", style=self.th["title"]), title_align="left",
                                subtitle=Text(f" {sub} ", style=self.th["dim"]), subtitle_align="right",
                                border_style=self.frame(self.th["main"]), box=getattr(box, self.th["box"]), style=self.base,
                                padding=(0, 1))

    def layouts_prompt(self, body, ask: dict | None, sure: str | None, gap: int):
        """The list over the row that asks: a name being typed, or whether to delete."""
        if ask is None:
            t = Text(f"delete {sure}? d again deletes it, any other key keeps it", style=self.th["warn"])
        else:
            lead = {"save": "save as ", "copy": f"copy {ask['of']} to ", "rename": f"rename {ask['of']} to "}[ask["do"]]
            t = Text.assemble((lead, self.th["title"]), (f"{ask['q']}_", self.th["warn"]))
            if ask["note"]:
                t.append(f"  {ask['note']}", style=self.th["fail"])
        t.no_wrap, t.overflow = True, "ellipsis"
        return Group(body, *[Text("")] * max(0, gap), t)

    # ---------- the Window menu ----------
    def layout_items(self) -> list:
        """Window > Saved layouts: Default and the user's own, the one chosen last marked; the list window, for the rest."""
        use = lambda name: (lambda: self.use_layout(name))
        names = self.layout_names()
        return [*[menus.Item(n.replace("&", "&&"), action=use(n), radio=lambda n=n: self.__dict__.get("_layout_on") == n)
                  for n in names], menus.SEP,
                menus.Item("&Copy, rename or delete…", "L", ("main", "L"))]
