"""The graph as one interactive page: a self-contained HTML file, offline, of the graph as the engine computes it.

`specgraph page` reads the graph file, asks the engine what holds on every place, and writes one HTML file holding
every node and link with what the engine computed for each node on each place: an assertion holds, is not argued yet
or fails, and is known as given, argued or measured; a threat is defended, defended on credit or undefended; evidence
stands, does not stand or is stale; an open carries no truth value. Two of the engine's findings get their own mark:
a failure from evidence that contradicts the assertion, and a node not argued yet because it lies beyond its evidence.
Every outcome other than a plain hold carries the engine's own reasons. Nothing is recomputed in the page: it lays out
and filters what this module took from the engine.

The page has four views: the neighbourhood of the selected node (its links, a chosen number of steps out), the map
(every node in a column by kind), the focus (what the node rests on to one side, what rests on it to the other) and
the places (the grid of the graph's own `meta.axes`, each place with its counts). The template beside this module,
`page.html`, holds the presentation and the layout (each column whole and packed, its nodes ordered by where their
neighbours sit, in a block of pure functions the tests run alone); the model is embedded in it as JSON.

Read-only: the graph file is never written. The page goes to the system's temporary folder unless `--out` names a
path, since a generated page inside a repository is one commit away from being mistaken for a source.
"""
import datetime
import hashlib
import itertools
import json
import re
import shutil
import subprocess
import tempfile
from importlib import resources
from pathlib import Path

from .engine import edge_verb
from .lint import engine_summary
from .schema import ASSERTIONS, FAMILIES, KINDS, kinds_in
from .view import outcome as engine_outcome

# The display state the page draws for a node on a place, from the engine's outcome: an assertion's failure from
# evidence that contradicts it and its "not argued yet" beyond its evidence are drawn apart from the plain ones, and a
# threat defended on credit apart from one defended by design. The order is the worst first, so a node's mark when no
# place is chosen is the worst of its places.
WORST_FIRST = ("contradicted", "fails", "not argued yet", "beyond", "holds",
               "undefended", "defended on credit", "defended",
               "stale", "does not stand", "stands",
               "none")

# the node fields the page shows as written, besides its kind, statement, where, domain and status
FIELDS = ("about", "settleable", "support", "source", "stand_in", "missing", "home", "reviewed", "watch", "commit",
          "paths", "retired_by", "fingerprint")

TEMPLATE = "page.html"


def natural_key(s):
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", str(s))]


def text(value):
    """A field's value as the page shows it: a list joined, a date in ISO form, anything else as a string."""
    if isinstance(value, list):
        return ", ".join(text(v) for v in value)
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)


def display(logic, nid, e, bounded):
    """The display state of a live node present at e (one of WORST_FIRST), from the engine's outcome there."""
    o = logic.outcome(nid, e)
    if o is None:
        return "none"
    if logic.is_assertion(nid):
        if o == "fails" and logic.contradicted(nid, e)[0]:
            return "contradicted"
        if o == "not argued yet" and nid in bounded:
            return "beyond"
    return o


def evidence_reasons(logic, nid, e):
    """Why evidence does not stand at e, in the engine's terms: what it requires that does not hold there, and the
    opens it awaits that miss an argument. (The engine's `why_not` reads assertions only.)"""
    req, _, waiting, _ = logic.links(e)
    out = []
    for r in req.get(nid, []):
        o = logic.outcome(r, e)
        if o != "holds":
            out.append(f"requires {r} ({o})" if o else f"requires {r}, not stated for this place")
    out += [f"requires {r}, which is {logic.byid[r].get('status')}" for r in logic.required_gone(nid, e)]
    if nid in waiting:
        opens = sorted(to for frm, to in logic.at(e)[1].get("awaits", [])
                       if frm == nid and logic.byid[to].get("missing") != "evidence")
        out.append(f"awaits {', '.join(opens)}")
    return out


def reasons(logic, nid, e, state):
    """The engine's reasons for a node's state at e: what keeps an assertion from holding, what defends a threat or
    why nothing does, why evidence is stale or does not stand. Empty where an assertion holds."""
    if state == "none":
        return []
    if logic.kind(nid) == "evidence":
        if state == "stale":
            return [f"stale, it stops counting: {logic.stale[nid]}"]
        return evidence_reasons(logic, nid, e) if state == "does not stand" else []
    return list(engine_outcome(logic, nid, e)[1])


def place_layout(grid, places):
    """Where each place sits in the page's grid, from the axes alone. Rows are the first axis's values; columns are
    every combination of the other axes' values. Between two rows sits the boundary of the first axis between them
    (its interface, its transition, or both); between two columns that differ on one axis by two adjacent values sits
    that axis's boundary. A place no slot holds (an interface between two values that are not adjacent) is listed in
    `rest`. Returns {rows, cols, slots, rest}: rows and cols are [{label, boundary}], slots [[row, col, [places]]]."""
    places = set(places)
    axes = grid.axes
    if not axes:
        return {"rows": [{"label": "", "boundary": False}], "cols": [{"label": "all", "boundary": False}],
                "slots": [[0, 0, sorted(places)]], "rest": []}
    first, others = axes[0], axes[1:]
    combos = list(itertools.product(*[a.values for a in others]))

    def cell(v, combo):
        return ".".join([v, *combo])

    def between(a_cell, b_cell, axis, hi):
        """The places on the boundary between two cells that differ on `axis` (hi: the upper value)."""
        found = []
        if axis.interfaces:
            found.append(f"{a_cell}~{b_cell}")
        if axis.ordered:
            found.append(f"{a_cell}>{hi}")
        return [p for p in found if p in places]

    rows = []        # (label, boundary, value or (lo, hi))
    for i, v in enumerate(first.values):
        rows.append((v, False, v))
        if i + 1 < len(first.values) and (first.interfaces or first.ordered):
            rows.append((f"{v} | {first.values[i + 1]}", True, (v, first.values[i + 1])))
    cols = []        # (label, boundary, combo or (combo, next combo, axis, hi))
    for j, combo in enumerate(combos):
        cols.append((".".join(combo), False, combo))
        if j + 1 < len(combos):
            nxt = combos[j + 1]
            differ = [k for k in range(len(others)) if combo[k] != nxt[k]]
            if len(differ) == 1:
                ax = others[differ[0]]
                lo, hi = combo[differ[0]], nxt[differ[0]]
                if (lo, hi) in ax.steps and (ax.interfaces or ax.ordered):
                    cols.append((f"{lo} | {hi}", True, (combo, nxt, ax, hi)))
    slots, used = [], set()
    for r, (_, rb, rv) in enumerate(rows):
        for c, (_, cb, cv) in enumerate(cols):
            if rb and cb:
                continue
            if not rb and not cb:
                got = [p for p in [cell(rv, cv)] if p in places]
            elif rb:
                got = between(cell(rv[0], cv), cell(rv[1], cv), first, rv[1])
            else:
                got = between(cell(rv, cv[0]), cell(rv, cv[1]), cv[2], cv[3])
            if got:
                slots.append([r, c, got])
                used.update(got)
    return {"rows": [{"label": lab, "boundary": b} for lab, b, _ in rows],
            "cols": [{"label": lab, "boundary": b} for lab, b, _ in cols],
            "slots": slots, "rest": sorted(places - used, key=natural_key)}


def build(data, logic, title, source, header=None):
    """Everything the page shows, as one JSON-ready dict, from the graph file's data and the engine's reading."""
    meta = data.get("meta") or {}
    nodes, edges = data.get("nodes") or [], data.get("edges") or []
    places = sorted(logic.elements, key=lambda p: (("~" in p or ">" in p), natural_key(p)))
    bounded = {e: logic.bounded(e) for e in places}

    out_nodes = []
    for n in nodes:
        nid = n["id"]
        at = {}
        if nid in logic.live:
            for e in places:
                if not logic.present(nid, e):
                    continue
                state = display(logic, nid, e, bounded[e])
                entry = [state, logic.knowledge(nid, e), reasons(logic, nid, e, state)]
                if state == "contradicted":
                    entry.append(logic.contradicted(nid, e)[0])
                elif state == "beyond":
                    entry.append(bounded[e][nid])
                at[e] = entry
        states = {a[0] for a in at.values()}
        dom = n.get("domain")
        out_nodes.append({
            "id": nid,
            "kind": n.get("kind"),
            "status": n.get("status", "active"),
            "live": nid in logic.live,
            "statement": str(n.get("statement", "")),
            "where": str(n.get("where", "")),
            "domain": [str(x) for x in dom] if isinstance(dom, list) else [str(dom)] if dom else None,
            "fields": {k: text(n[k]) for k in FIELDS if k in n},
            "worst": min(states, key=WORST_FIRST.index) if states else None,
            "at": at,
        })
    out_nodes.sort(key=lambda x: natural_key(x["id"]))

    counts = {}
    for e in places:
        for v, pairs in logic.at(e)[1].items():
            for frm, to in pairs:
                counts.setdefault((frm, v, to), []).append(e)
    byid = logic.byid
    out_edges, dangling = [], 0
    for e in edges:
        if e.get("from") not in byid or e.get("to") not in byid:
            dangling += 1
            continue
        v = edge_verb(byid, e)
        dom = e.get("domain")
        out_edges.append({
            "from": e["from"], "to": e["to"], "family": str(e.get("family")), "verb": v or str(e.get("family")),
            "domain": [str(x) for x in dom] if isinstance(dom, list) else [str(dom)] if dom else None,
            "why": e.get("why"),
            "counts": counts.get((e["from"], v, e["to"]), []),
        })

    present = {n.get("kind") for n in nodes}
    kinds = [k for k in KINDS if k in kinds_in(meta) or k in present]
    kinds += sorted(str(k) for k in present if k not in KINDS)
    families = [f for f in FAMILIES if f in (meta.get("families") or {}) or any(e["family"] == f for e in out_edges)]
    families += sorted({e["family"] for e in out_edges} - set(families))
    return {
        "title": title,
        "source": str(source),
        "as_of": header,
        "generated": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "summary": engine_summary(logic),
        "axes": [{"name": a.name, "values": a.values, "interfaces": a.interfaces, "ordered": a.ordered}
                 for a in logic.grid.axes],
        "places": places,
        "layout": place_layout(logic.grid, places),
        "kinds": kinds,
        "assertion_kinds": [k for k in kinds if k in ASSERTIONS],
        "families": families,
        "states": list(WORST_FIRST),
        "dangling": dangling,
        "nodes": out_nodes,
        "edges": out_edges,
    }


def template_text():
    return resources.files("specgraph").joinpath(TEMPLATE).read_text(encoding="utf-8")


def render(model):
    """The page: the template with the model embedded as JSON. `<` is escaped inside the JSON, so no string in the
    graph can close the script element or open a comment in it."""
    blob = json.dumps(model, ensure_ascii=False, separators=(",", ":"))
    blob = blob.replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    title = model["title"].replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    fill = {"__TITLE__": title, "__DATA__": blob}
    # one pass, so a title that happens to contain a marker is never filled in turn
    return re.sub("__TITLE__|__DATA__", lambda m: fill[m.group(0)], template_text())


def default_out(graph_path):
    """The page's default path: the system's temporary folder, named after the graph file's folder and name, with a
    short hash of its full path so that two projects never share a page."""
    p = Path(graph_path).resolve()
    tag = hashlib.sha256(str(p).encode()).hexdigest()[:6]
    name = re.sub(r"[^A-Za-z0-9_.-]+", "-", f"{p.parent.name}-{p.stem}").strip("-") or "graph"
    return Path(tempfile.gettempdir()) / "specgraph" / f"{name}-{tag}.html"


def open_page(path):
    """Open the page in the default browser; returns the opener used, or None."""
    for cmd in ("wslview", "xdg-open", "open"):
        if shutil.which(cmd):
            subprocess.Popen([cmd, str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return cmd
    return None


def write(model, out):
    out = Path(out).expanduser()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(model), encoding="utf-8")
    return out
