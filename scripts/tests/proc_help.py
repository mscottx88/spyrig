"""Process windows in tests (redesign phase 2: zoom opens the process in a window of its own, maximized): what was zoom's
state is that window's. Not a test module (no test_ prefix): the others import it."""


def proc_wid(dash, nid=None):
    """The process window with the keys, else the last one opened (nid: that process's, in this session)."""
    if nid is not None:
        return dash.proc_wid(nid)
    return dash.front_proc() or (dash.proc_windows() or [None])[-1]


def zoomed(dash, nid=None):
    """The process window that has the keys, maximized (as zoom was): its id, else None."""
    wid = dash.front_proc()
    w = dash.desk().win_of(wid) if wid is not None else None
    if w is None or not w.max:
        return None
    return wid if nid is None or wid == dash.proc_wid(nid) else None


def proc_z(dash, nid=None):
    """Its listing's and details' state (what zoom's self.z was)."""
    return dash._procs[proc_wid(dash, nid)]["z"]


def zpart(dash, part="list", nid=None):
    """The id of its listing ("list") or its details ("detail"), as _rects and the comet name them (zoom:list and
    zoom:detail were)."""
    return f"{proc_wid(dash, nid)}/{part}"


def shown(dash):
    """What the screen shows: "zoom" while a maximized process window has the keys, else "grid" (the session window;
    there are no views since redesign phase 4)."""
    return "zoom" if zoomed(dash) else "grid"


def seen(dash, rects=None):
    """The parts on the screen, as zoom's _rects were: while a maximized process window has the keys, its listing and
    details only (the session window's boxes are behind it, unseen; the window's own rect is its parts'); else all."""
    rects = dash._rects if rects is None else rects
    wid = zoomed(dash)
    if wid is None:
        return dict(rects)
    return {p: r for p, r in rects.items() if p.startswith(wid + "/")}
