"""The read side: look the graph up before saying anything about it. Read-only.

Each node is printed with its kind, declared status, domain, statement and `where`, what the engine computes for it
on each place of its domain (and, for an assertion, how it is known there), then every link that leaves it and every
link that reaches it, read by its verb, with the other end's statement and the link's `why` where one is recorded. A
domain says where a node is meant to hold; whether it holds there is computed from the graph, never declared.

`reach ID` is a structural lookup, no words read: what else the node bears on through what it is linked to.
"""
import re
import sys

from . import layout
from .engine import edge_verb, grid_of
from .places import DomainError

# how `why` reads a node's outgoing links
WHY = [
    ("serves (what it is chosen to make hold, or to defend against)", ("satisfies", "defends")),
    ("obstructs (what it defeats unless one of its defenders holds)", ("obstructs",)),
    ("requires (what must hold for it to hold)", ("requires",)),
    ("evidence (what it backs or contradicts)", ("backs", "contradicts")),
    ("awaits (the gaps its argument depends on)", ("awaits",)),
]

ORDER = ("holds", "not argued yet", "fails", "defended", "defended on credit", "undefended", "stands",
         "does not stand", "stale")


def short(text, width=110):
    return text if len(text) <= width else text[: width - 1] + "…"


def fmt_domain(n):
    d = n.get("domain")
    return "domain: " + (", ".join(d) if isinstance(d, list) else str(d)) if d else "domain: (none)"


def read_verb(nodes, e):
    """The verb an edge reads as, or its family where the method gives none."""
    return edge_verb(nodes, e) or str(e.get("family"))


def outcome(logic, nid, e):
    """(outcome, what keeps it from holding) at e; for a threat, what defends it or why nothing does."""
    o = logic.outcome(nid, e)
    if logic.kind(nid) == "threat":
        held, other = logic.defence(nid, e)
        if held:
            return o, (f"by {', '.join(held)}",)
        opens = sorted(to for frm, to in logic.at(e)[1].get("awaits", []) if frm == nid)
        return o, ((f"no defender holds ({', '.join(other)})" if other else "no defender")
                   + (f"; awaits {', '.join(opens)}" if opens else ""),)
    if logic.kind(nid) == "evidence" and o == "stale":
        return o, (logic.stale[nid],)
    return o, tuple(logic.why_not(nid, e))


def computed(logic, nid, reasons):
    """What the engine computes for nid on each place it is present, grouped by outcome and, for an assertion, how
    it is known (and, with `reasons`, by what keeps it from holding, or for a threat by what defends it)."""
    if nid not in logic.live:
        return ["computed: not read as logic (retired)"]
    if not logic.is_assertion(nid) and logic.kind(nid) not in ("threat", "evidence"):
        return [f"computed: nothing (a {logic.kind(nid)} carries no truth value)"]
    places = [e for e in logic.elements if logic.present(nid, e)]
    where = "every place of its domain" if nid in logic.dom else "every place (it has no domain)"
    groups = {}
    for e in places:
        o, why = outcome(logic, nid, e)
        k = logic.knowledge(nid, e)
        groups.setdefault((o, k, why if reasons else ()), []).append(e)
    if len({(o, k) for o, k, _ in groups}) == 1 and not reasons:
        o, k, _ = next(iter(groups))
        return [f"computed: {o}{', ' + k if k else ''} on {where} ({len(places)} places, boundaries included)"]
    lines = ["computed:"]
    for (o, k, why), es in sorted(groups.items(), key=lambda kv: (ORDER.index(kv[0][0]), kv[0][1] or "", kv[1])):
        lines.append(f"  {o}{', ' + k if k else ''} on {', '.join(es)}" + (f": {'; '.join(why)}" if why else ""))
    return lines


def show(nid, nodes, edges, logic):
    n = nodes[nid]
    attrs = ", ".join(f"{a}: {n[a]}" for a in ("about", "settleable", "support", "source", "missing", "home") if a in n)
    print(f"{nid}  [{n.get('kind')}, {n.get('status', 'active')}{'; ' + attrs if attrs else ''}]  "
          f"{n.get('where', '')}")
    if n.get("retired_by"):
        print(f"    retired by {n['retired_by']}")
    print(f"    {fmt_domain(n)}")
    for line in computed(logic, nid, reasons=False):
        print(f"    {line}")
    print(f"    {n.get('statement', '')}")
    for e in edges:
        dom = f" (on {', '.join(e['domain'])})" if e.get("domain") else ""
        why = f"\n        why: {e['why']}" if e.get("why") else ""
        v = read_verb(nodes, e)
        if e["from"] == nid:
            other = nodes.get(e["to"], {}).get("statement", "?")
            print(f"    → {v} {e['to']}{dom}: {short(other)}{why}")
        if e["to"] == nid:
            other = nodes.get(e["from"], {}).get("statement", "?")
            print(f"    ← {e['from']} {v} it{dom}: {short(other)}{why}")
    print()


def neighbourhood(nids, edges, depth):
    """The nodes within DEPTH edges of any of nids, either direction, and the edges among them."""
    seen = frontier = set(nids)
    for _ in range(depth):
        nxt = set()
        for e in edges:
            if e["from"] in frontier:
                nxt.add(e["to"])
            if e["to"] in frontier:
                nxt.add(e["from"])
        frontier = nxt - seen
        seen = seen | nxt
    return seen, [e for e in edges if e["from"] in seen and e["to"] in seen]


def worst(logic, nid):
    """The node's worst outcome over the places it is present, or None for a kind without one."""
    outs = [logic.outcome(nid, e) for e in logic.elements if logic.present(nid, e)]
    outs = [o for o in outs if o]
    return max(outs, key=ORDER.index) if outs else None


# ---------- draw: a neighbourhood as the chandelier ----------
# The picture reads with gravity, as the docs' figures do: evidence is the ceiling, the footing (assumptions and
# decisions) hangs from it, threats and opens sit beside what they hit, then the requirements, the goals, and the
# objective at the bottom. Shapes and colours are the docs' legend (figures/legend.svg) and `specgraph page`'s.

# a kind's tier, top to bottom; an edge drawn from a lower tier to a higher one would pull the layout upside down
TIER = {"evidence": 0, "assumption": 1, "decision": 1, "threat": 2, "open": 2, "requirement": 3, "goal": 4,
        "objective": 5}
# the bands: (key, title, kinds, fill, border)
BANDS = (("ceiling", "EVIDENCE · THE CEILING", ("evidence",), "#fbeef0", "#e8c9cf"),
         ("footing", "FOOTING", ("assumption", "decision"), "#f1efe7", "#d8d5cc"),
         ("ends", "ENDS", ("goal", "objective"), "#f3eefb", "#d9ccf0"))
# a kind's colour is its family's (ends, ours, not ours, what changes truth, the gap marker)
KIND_COL = {"objective": "#6d3fc0", "goal": "#6d3fc0", "requirement": "#1f63c6", "decision": "#1f63c6",
            "assumption": "#178a5a", "threat": "#c8243f", "evidence": "#c8243f", "open": "#5f6670"}
# a kind's shape, after its icon in the legend: Mermaid's bracket pair, Graphviz's shape (and style)
SHAPE = {"objective": ("(((", ")))", "doublecircle", ""), "goal": ("((", "))", "circle", ""),
         "requirement": ("(", ")", "box", "rounded"), "decision": ("{", "}", "diamond", ""),
         "assumption": ("[/", "/]", "parallelogram", ""), "threat": ("[/", "\\]", "trapezium", ""),
         "evidence": ("{{", "}}", "hexagon", ""), "open": ("((", "))", "circle", "dashed")}
# each family's line: (Mermaid arrow, colour, width, dash, Graphviz arrowhead, Graphviz style)
LINE = {"needs-all": ("==>", "#14161b", 3, "", "normal", "solid"),
        "needs-one": ("-->", "#0e7c86", 1.6, "", "empty", "solid"),
        "bounds": ("-.->", "#c06a00", 1.6, "7 4", "tee", "dashed"),
        "attacks": ("-.-x", "#a3133a", 1.6, "2 3", "tee", "dotted")}
OTHER_LINE = ("-->", "#8a8d94", 1.2, "2 3", "normal", "dotted")
# a computed state's mark, as `specgraph page` and the legend's badges show it
STATE_MARK = {"holds": "✓", "not argued yet": "?", "fails": "✗", "defended": "◆", "defended on credit": "◇",
              "undefended": "!", "stands": "✓", "does not stand": "✗", "stale": "◌"}
CHANGE_COL, GONE_COL, NOTE_COL = "#e8590c", "#9a9ca2", "#9a9ca2"
# a needs-all link drawn in truth's direction, from the premise to what rests on it, reads by these words
TRUTH_WORD = {"requires": "premise of", "awaits": "awaited by"}
REACH_SHOWN = 3      # reach's suggestions drawn for each node a change adds; the rest are counted in the legend
LABEL_WIDTH, LABEL_LINES = 26, 2


def wrap(text, width=LABEL_WIDTH, lines=LABEL_LINES):
    """The statement on at most LINES lines of about WIDTH characters, trimmed with an ellipsis."""
    out, line = [], ""
    for word in str(text).split():
        if line and len(line) + 1 + len(word) > width:
            out.append(line)
            line = word
        else:
            line = f"{line} {word}".strip()
    if line:
        out.append(line)
    if len(out) > lines:
        out = out[:lines]
        last = out[-1]
        while len(last) + 1 > width and " " in last:
            last = last.rsplit(" ", 1)[0]
        out[-1] = last.rstrip(" ,.;:") + "…"
    return [short(o, width) for o in out]


def state_text(logic, nid):
    """What the engine computes for a node, as its label's last line: the worst outcome over its places (and on how
    many of them, where they differ), and, where it holds, how it is known there."""
    if nid not in logic.live:
        return "retired"
    places = [e for e in logic.elements if logic.present(nid, e)]
    w = worst(logic, nid)
    if w is None:
        return "no truth value" if logic.kind(nid) == "open" else ""
    at = [e for e in places if logic.outcome(nid, e) == w]
    know = sorted({k for k in (logic.knowledge(nid, e) for e in at) if k}) if w == "holds" else []
    spread = f" on {len(at)} of {len(places)} places" if len(at) < len(places) else ""
    return f"{STATE_MARK.get(w, '')} {w}{spread}" + (f" · {', '.join(know)}" if know else "")


def kind_text(n):
    k = str(n.get("kind", "?"))
    sub = n.get("about") or n.get("source")
    return f"{k}, {sub}" if sub else k


class Change:
    """What a batch does to the drawing: the nodes it adds or edits, the links it adds or removes, the nodes it
    retires; the worst outcome each node had before; reach's legs for each node it adds."""

    def __init__(self, before, logic_before, after, logic_after):
        b = {n["id"]: n for n in before["nodes"]}
        a = {n["id"]: n for n in after["nodes"]}
        same = lambda x, y: {k: v for k, v in x.items() if k != "fingerprint"} == \
            {k: v for k, v in y.items() if k != "fingerprint"}
        self.added = {i for i in a if i not in b}
        self.retired = {i for i in a if i in b and i in logic_before.live and i not in logic_after.live}
        self.changed = {i for i in a if i in b and not same(a[i], b[i])}
        eb = {edge_key(e): e for e in before.get("edges") or []}
        ea = {edge_key(e): e for e in after.get("edges") or []}
        self.added_edges = set(ea) - set(eb)
        self.removed_edges = [eb[k] for k in eb if k not in ea]
        self.was = {i: worst(logic_before, i) for i in b if i in logic_before.live}
        self.before_edges = before.get("edges") or []


def edge_key(e):
    return (e["from"], e.get("family"), e["to"], tuple(e.get("domain") or ()))


def suggestions(logic, nodes, edges, added):
    """For each node a change adds, reach's legs (what satisfies or defends a node it is linked to, shares a place
    with it, and is not linked to it): {added id: ([leg ids drawn], how many more)}."""
    out = {}
    for nid in sorted(added):
        if nid not in logic.live:
            continue
        legs = [h["id"] for h in reach(logic, nodes, edges, nid) if h["group"] == 0 and h["shares"]]
        out[nid] = (legs[:REACH_SHOWN], len(legs) - len(legs[:REACH_SHOWN]))
    return out


def picture(nids, nodes, edges, logic, depth, change=None):
    """The drawing, independent of its syntax: the nodes (each with its band, label lines, marks) and the lines
    (each with its family, its ends in drawing order, its words, and its mark)."""
    ids, es = neighbourhood(nids, edges, depth)
    gone = []
    if change:
        ids_before, _ = neighbourhood(nids, change.before_edges, depth)
        ids |= {i for i in ids_before if i in nodes}
        gone = [e for e in change.removed_edges if e["from"] in ids and e["to"] in ids]
        notes = suggestions(logic, nodes, edges, change.added & ids)
        ids |= {leg for legs, _ in notes.values() for leg in legs}
        es = [e for e in edges if e["from"] in ids and e["to"] in ids]
    else:
        notes = {}
    ids = sorted(i for i in ids if i in nodes)     # a link naming a node not in the file is left out (the lint's)
    es = [e for e in es if e["from"] in nodes and e["to"] in nodes]
    gone = [e for e in gone if e["from"] in nodes and e["to"] in nodes]
    pnodes = []
    for i in ids:
        n = nodes[i]
        mark = ""
        if change:
            mark = ("NEW" if i in change.added else "RETIRED" if i in change.retired
                    else "CHANGED" if i in change.changed else "")
        state = state_text(logic, i)
        was = change.was.get(i) if change and i not in change.added else None
        if was and i in logic.live and worst(logic, i) != was:
            state += f" (was {was})"
        pnodes.append({"id": i, "kind": n.get("kind"), "band": band_of(n.get("kind")), "focus": i in nids,
                       "mark": mark, "gone": i not in logic.live,
                       "state": worst(logic, i) if i in logic.live else "retired",
                       "lines": [f"{i} · {kind_text(n)}" + (f" · {mark}" if mark else ""), *wrap(n.get("statement", "")),
                                 state]})
    plines = []
    for e, how in [(e, "added" if change and edge_key(e) in change.added_edges else "") for e in es] + \
            [(e, "removed") for e in gone]:
        v = read_verb(nodes, e)
        a, b, words = e["from"], e["to"], v
        if v in TRUTH_WORD and tier(nodes, e["to"]) <= tier(nodes, e["from"]):
            a, b, words = e["to"], e["from"], TRUTH_WORD[v]
        if how:
            words = f"{'NEW' if how == 'added' else 'removed'} · {words}"
        elif e["from"] not in logic.live or e["to"] not in logic.live:
            how = "aside"         # the engine reads no link to a retired node
        plines.append({"from": a, "to": b, "family": e.get("family"), "words": words, "mark": how})
    for nid, (legs, _) in notes.items():
        for leg in legs:
            a, b = sorted((leg, nid), key=lambda x: tier(nodes, x))
            plines.append({"from": a, "to": b, "family": None, "words": "reach: consider", "mark": "note"})
    more = sum(m for _, m in notes.values())
    return {"nodes": pnodes, "lines": plines, "legend": legend(pnodes, plines, more, notes)}


def tier(nodes, nid):
    return TIER.get(nodes.get(nid, {}).get("kind"), 2)


def band_of(kind):
    return next((b[0] for b in BANDS if kind in b[2]), None)


def legend(pnodes, plines, more, notes):
    """One line under the picture: how to read what it shows, and only that."""
    fams = {p["family"] for p in plines if p["mark"] != "note"}
    words = {p["words"].split(" · ")[-1] for p in plines}
    parts = ["Top to bottom: evidence, the footing, threats and opens, requirements, goals, the objective"]
    if "needs-all" in fams:
        parts.append("thick: needs all, drawn from the premise to what rests on it"
                     + ("" if not words & {"requires", "awaits"} else " (or as stored where that would point up)"))
    if "needs-one" in fams:
        parts.append("plain: satisfies (needs one)")
    if "bounds" in fams:
        parts.append("dashed: backs (bounds)")
    if "attacks" in fams:
        parts.append("dotted with a cross: attacks")
    if any(p["lines"][-1].startswith(STATE_MARK["defended on credit"]) for p in pnodes):
        parts.append("◇ defended on credit: every defender holding is only taken as given")
    if any(p["mark"] in ("NEW", "CHANGED") for p in pnodes) or any(p["mark"] == "added" for p in plines):
        parts.append("orange: added or changed by the batch")
    if any(p["gone"] for p in pnodes) or any(p["mark"] == "removed" for p in plines):
        parts.append("grey: retired, or removed by the batch; a link to a retired node is set aside")
    if notes:
        parts.append("grey dotted, reach: a link to consider, not one that exists"
                     + (f" ({more} more: specgraph reach {', '.join(sorted(notes))})" if more else ""))
    return "; ".join(parts) + "."


def mermaid_text(text):
    """A label's text, safe inside Mermaid's double quotes (entity codes, no HTML)."""
    for a, b in (("#", "#35;"), ('"', "#quot;"), ("<", "#lt;"), (">", "#gt;")):
        text = text.replace(a, b)
    return text


def mermaid(pic, fenced=True):
    """The picture as a Mermaid flowchart GitHub renders: subgraphs for the bands, classDef for the kinds and the
    marks, linkStyle for the families; no HTML beyond the line break, no click handlers."""
    key, used = {}, set()
    for p in pic["nodes"]:
        k = "n_" + re.sub(r"[^A-Za-z0-9]", "_", p["id"])
        while k in used:
            k += "_"
        used.add(k)
        key[p["id"]] = k
    # nodes and links in the order SpecGraph's own layout found with the fewest crossings: Mermaid's layout starts
    # from the order a diagram declares them in, and keeps it where its own passes find nothing better
    lay = chandelier(pic)
    at = {k: (r, i) for r, row in enumerate(lay["order"]) for i, k in enumerate(row)}
    pic = dict(pic, nodes=sorted(pic["nodes"], key=lambda p: at[p["id"]]),
               lines=sorted(pic["lines"], key=lambda ln: (at[ln["from"]], at[ln["to"]], line_key(ln))))
    # useMaxWidth off: the diagram keeps its own size, and a wide one scrolls instead of shrinking to the page
    out = ['%%{init: {"theme": "base", "fontFamily": "Helvetica,Arial,sans-serif", '
           '"flowchart": {"useMaxWidth": false}, '
           '"themeVariables": {"fontFamily": "Helvetica,Arial,sans-serif", '
           '"fontSize": "13px", "primaryColor": "#ffffff", "primaryBorderColor": "#8a8d94", '
           '"primaryTextColor": "#14161b", "lineColor": "#14161b", "edgeLabelBackground": "#ffffff", '
           '"clusterBkg": "#f1efe7", "clusterBorder": "#d8d5cc", "titleColor": "#14161b"}}}%%',
           "flowchart TB"]

    def node_line(p, pad):
        o, c = SHAPE.get(p["kind"], ("[", "]", "box", ""))[:2]
        text = "<br/>".join(mermaid_text(t) for t in p["lines"] if t)
        return f'{pad}{key[p["id"]]}{o}"{text}"{c}'

    for b, title, kinds, fill, border in BANDS:
        inside = [p for p in pic["nodes"] if p["band"] == b]
        if inside:
            out.append(f'  subgraph {b}["{title}"]')
            out.append("    direction TB")
            out += [node_line(p, "    ") for p in inside]
            out.append("  end")
    out += [node_line(p, "  ") for p in pic["nodes"] if p["band"] is None]
    styles = []
    for i, ln in enumerate(pic["lines"]):
        arrow, col, w, dash, _, _ = LINE.get(ln["family"], OTHER_LINE)
        if ln["mark"] == "note":
            arrow, col, w, dash = "-.-", NOTE_COL, 1, "2 3"
        elif ln["mark"] in ("removed", "aside"):
            arrow, col, dash = arrow.replace("==>", "-.->").replace("-->", "-.->"), GONE_COL, "4 3"
        elif ln["mark"] == "added":
            col = CHANGE_COL
        out.append(f'  {key[ln["from"]]} {arrow}|"{mermaid_text(ln["words"])}"| {key[ln["to"]]}')
        styles.append(f"  linkStyle {i} stroke:{col},stroke-width:{w}px" + (f",stroke-dasharray:{dash}" if dash else ""))
    out += styles
    for kind, col in KIND_COL.items():
        dash = ",stroke-dasharray:3 2" if kind == "open" else ""
        out.append(f"  classDef {kind} fill:#ffffff,stroke:{col},stroke-width:1.7px,color:#14161b{dash}")
    out.append("  classDef focus stroke-width:3.5px")
    out.append(f"  classDef change stroke:{CHANGE_COL},stroke-width:3.5px")
    out.append(f"  classDef gone fill:#f4f4f2,stroke:{GONE_COL},color:{GONE_COL},stroke-dasharray:4 2")
    for kind in KIND_COL:
        members = [key[p["id"]] for p in pic["nodes"] if p["kind"] == kind]
        if members:
            out.append(f"  class {','.join(members)} {kind}")
    for cls, test in (("focus", lambda p: p["focus"]), ("change", lambda p: p["mark"] in ("NEW", "CHANGED")),
                      ("gone", lambda p: p["gone"])):
        members = [key[p["id"]] for p in pic["nodes"] if test(p)]
        if members:
            out.append(f"  class {','.join(members)} {cls}")
    for b, _, _, fill, border in BANDS:
        if any(p["band"] == b for p in pic["nodes"]):
            out.append(f"  style {b} fill:{fill},stroke:{border},color:#14161b")
    if not fenced:
        return "\n".join(out + [f"%% legend: {pic['legend']}"])
    return "\n".join(["```mermaid", *out, "```", "", pic["legend"]])


def dot_text(text):
    return text.replace("\\", "\\\\").replace('"', '\\"')


def graphviz(pic):
    """The picture in Graphviz's DOT, the same scheme: clusters for the bands, the legend as the graph's label."""
    out = ["digraph neighbourhood {",
           '  rankdir=TB; newrank=true; fontname="Helvetica"; fontsize=10; labelloc=b; labeljust=l;',
           f'  label="{dot_text(pic["legend"])}";',
           '  node [fontname="Helvetica", fontsize=10, style=filled, fillcolor="#ffffff", color="#8a8d94", '
           'fontcolor="#14161b", penwidth=1.7];',
           '  edge [fontname="Helvetica", fontsize=9, fontcolor="#474b54"];']

    def node_line(p, pad):
        _, _, shape, style = SHAPE.get(p["kind"], ("", "", "box", ""))
        col = CHANGE_COL if p["mark"] in ("NEW", "CHANGED") else GONE_COL if p["gone"] else \
            KIND_COL.get(p["kind"], "#8a8d94")
        styles = ",".join(s for s in ("filled", style, "dashed" if p["gone"] else "") if s)
        width = 3.5 if p["focus"] or p["mark"] in ("NEW", "CHANGED") else 1.7
        fill = "#f4f4f2" if p["gone"] else "#ffffff"
        text = "\\n".join(dot_text(t) for t in p["lines"] if t)
        return (f'{pad}"{dot_text(p["id"])}" [label="{text}", shape={shape}, style="{styles}", color="{col}", '
                f'fillcolor="{fill}", penwidth={width}' + (f', fontcolor="{GONE_COL}"' if p["gone"] else "") + "];")

    for b, title, kinds, fill, border in BANDS:
        inside = [p for p in pic["nodes"] if p["band"] == b]
        if inside:
            out.append(f"  subgraph cluster_{b} {{")
            out.append(f'    label="{title}"; labelloc=t; style=filled; fillcolor="{fill}"; color="{border}";')
            out += [node_line(p, "    ") for p in inside]
            out.append("  }")
    out += [node_line(p, "  ") for p in pic["nodes"] if p["band"] is None]
    for ln in pic["lines"]:
        _, col, w, _, head, style = LINE.get(ln["family"], OTHER_LINE)
        if ln["mark"] == "note":
            col, w, head, style = NOTE_COL, 1, "none", "dotted"
        elif ln["mark"] in ("removed", "aside"):
            col, style = GONE_COL, "dashed"
        elif ln["mark"] == "added":
            col = CHANGE_COL
        out.append(f'  "{dot_text(ln["from"])}" -> "{dot_text(ln["to"])}" [label="{dot_text(ln["words"])}", '
                   f'color="{col}", penwidth={w}, style={style}, arrowhead={head}];')
    out.append("}")
    return "\n".join(out)


# ---------- the chandelier laid out by SpecGraph itself: rows, an order that cuts crossings, positions ----------
def rows(pic):
    """Each node's row, top to bottom: its kind's tier; within a tier, a node sits below the nodes of that tier it is
    drawn from (an assumption above the decision it is a premise of), and a node drawn from none of them sits as low
    in its tier as the links within the tier allow. Returns {id: row}, the rows numbered from 0 with none empty."""
    tier = {p["id"]: TIER.get(p["kind"], 2) for p in pic["nodes"]}
    ids = [p["id"] for p in pic["nodes"]]
    out = {i: set() for i in ids}
    for ln in pic["lines"]:
        a, b = ln["from"], ln["to"]
        if a != b and tier[a] == tier[b]:
            out[a].add(b)
    # a cycle within a tier is broken at the link that closes it, found depth first in ID order
    state, keep = {}, {i: set() for i in ids}

    def visit(a):
        state[a] = 1
        for b in sorted(out[a]):
            if state.get(b) == 1:
                keep[b].add(a)                  # the closing link, read the other way
            else:
                keep[a].add(b)
                if b not in state:
                    visit(b)
        state[a] = 2

    for i in ids:
        if i not in state:
            visit(i)
    ins = {i: set() for i in ids}
    for a, bs in keep.items():
        for b in bs:
            ins[b].add(a)
    sub = {}

    def depth_of(i):                            # longest path from the tier's top
        if i not in sub:
            sub[i] = 0
            sub[i] = max((depth_of(a) + 1 for a in ins[i]), default=0)
        return sub[i]

    for i in ids:
        depth_of(i)
    for t in set(tier.values()):
        members = [i for i in ids if tier[i] == t]
        last = max(sub[i] for i in members)
        for i in sorted(members, key=lambda i: -sub[i]):
            if not ins[i]:                      # drawn from nothing in its tier: as low as what it is drawn to allows
                sub[i] = min((sub[b] - 1 for b in keep[i]), default=last)
    used = sorted({(tier[i], sub[i]) for i in ids})
    row = {key: r for r, key in enumerate(used)}
    return {i: row[(tier[i], sub[i])] for i in ids}


def line_key(ln):
    """A line's place in the one order every layout reads the lines in, whatever order the file lists them in."""
    return ln["from"], ln["to"], ln["family"] or "", ln["words"], ln["mark"]


def chandelier(pic):
    """The picture laid out: its rows, each row's keys in order (waypoints of long links included), each line's
    chain of keys from its drawn start to its end, and the crossings left. The lines are taken in `line_key` order,
    so the same graph lays out the same whatever order its file lists its links in. `rows` puts the two ends of every
    line on different rows, except a self-link (a node drawn from itself), which crosses no row: those are returned
    apart, in `loops`, and drawn beside their card."""
    rank = rows(pic)
    ordered = sorted(pic["lines"], key=line_key)
    lines = [ln for ln in ordered if ln["from"] != ln["to"]]
    loops = [ln for ln in ordered if ln["from"] == ln["to"]]
    chains, pieces = layout.split(rank, [(ln["from"], ln["to"]) for ln in lines])
    order = [[] for _ in range(max(rank.values(), default=-1) + 1)]
    for p in pic["nodes"]:
        order[rank[p["id"]]].append(p["id"])
    for chain in chains:
        for k in chain[1:-1]:
            order[k[2]].append(k)
    order, n = layout.order_layers(order, pieces)
    chains = [c if c[0] == ln["from"] else c[::-1] for c, ln in zip(chains, lines)]
    return {"rank": rank, "order": order, "lines": lines, "loops": loops, "chains": chains, "pieces": pieces,
            "crossings": n}


# the SVG's sizes, in CSS pixels at the browser's normal zoom: the file declares its own size, so it is never scaled
SVG_FONT = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
SVG_MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"
SVG_TEXT, SVG_HEAD, SVG_SMALL = 13, 12, 12          # a statement, a card's first line, a link's words and a pill
CARD_PAD, CARD_LINE, CARD_MIN = 12, 17, 170
ROW_GAP, NODE_GAP, WAYPOINT, MARGIN, BAND_HEAD = 76, 28, 14, 28, 26
LOOP = 26                    # how far a self-link's loop stands out from its card's right side, its words beyond it
# a computed state's pill: (fill, stroke, dash, text)
PILL = {"holds": ("#14161b", "#14161b", "", "#ffffff"), "stands": ("#14161b", "#14161b", "", "#ffffff"),
        "defended": ("#14161b", "#14161b", "", "#ffffff"),
        "defended on credit": ("#ece8dc", "#14161b", "4 2", "#14161b"),
        "not argued yet": ("#ffffff", "#6b6f78", "4 2", "#474b54"),
        "does not stand": ("#ffffff", "#6b6f78", "4 2", "#474b54"),
        "fails": ("#ffffff", "#a3133a", "", "#a3133a"), "undefended": ("#ffffff", "#a3133a", "", "#a3133a"),
        "stale": ("#ffffff", "#9a9ca2", "4 2", "#6b6f78"), "retired": ("#f4f4f2", "#d8d5cc", "", "#6b6f78")}
NO_PILL = ("#ffffff", "#c9ccd1", "", "#474b54")
# a kind's icon, the 24-unit icons of the documentation's legend (as `specgraph page` draws them)
ICON = {"objective": '<circle cx="12" cy="12" r="9.5" {s}/><circle cx="12" cy="12" r="4.5" fill="{c}"/>',
        "goal": '<circle cx="12" cy="12" r="9.5" {s}/>',
        "requirement": '<rect x="2.5" y="5" width="19" height="14" rx="3" {s}/>',
        "decision": '<path d="M12 2.2 L21.8 12 L12 21.8 L2.2 12 Z" {s}/>',
        "assumption": '<path d="M7.5 5 H22 L16.5 19 H2 Z" {s}/>',
        "threat": '<path d="M12 2.8 L22 20.5 H2 Z" {s}/><path d="M12 9 V14.5" stroke="{c}" stroke-width="2" '
                  'stroke-linecap="round"/><circle cx="12" cy="17.4" r="1.2" fill="{c}"/>',
        "evidence": '<path d="M7 3 H17 L22 12 L17 21 H7 L2 12 Z" {s}/>',
        "open": '<circle cx="12" cy="12" r="9.5" fill="#fff" stroke="{c}" stroke-width="1.8" stroke-dasharray="3 2.4"/>'
                '<text x="12" y="16.6" text-anchor="middle" font-size="13" font-weight="700" fill="{c}">?</text>'}
# each family's line end in the SVG: (path in a 10-unit box, filled)
END = {"needs-all": ("M0 0 L10 5 L0 10 Z", True), "needs-one": ("M1 1 L9 5 L1 9 Z", False),
       "bounds": ("M5 0 V10", False), "attacks": ("M8 0 V10", False)}


def text_width(text, size, mono=False):
    """A generous estimate of a line's width in pixels: no font is measured here, so the card is sized wider than its
    text rather than narrower."""
    return len(text) * size * (0.62 if mono else 0.6)


def xml(text):
    """Text safe in the SVG's text and attributes; a control character XML cannot hold is dropped."""
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", str(text))
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def svg(pic):
    """The picture as an SVG SpecGraph lays out itself: the chandelier's rows top to bottom, each row's order chosen
    to cut crossings (their count is the root's data-crossings), its text at least 12 pixels at the size the file
    declares, so a wide picture scrolls instead of shrinking. Bands, colours, shapes and lines are the docs'."""
    lay = chandelier(pic)
    by_id = {p["id"]: p for p in pic["nodes"]}

    def card_w(p):
        head = text_width(p["lines"][0], SVG_HEAD, mono=True) + 28
        body = max((text_width(t, SVG_TEXT) for t in p["lines"][1:-1]), default=0)
        pill = text_width(p["lines"][-1], SVG_SMALL, mono=True) + 16
        return max(CARD_MIN, round(max(head, body, pill) + 2 * CARD_PAD))

    width = {i: card_w(p) for i, p in by_id.items()}
    card_h = 2 * CARD_PAD + CARD_LINE * (1 + max(len(p["lines"]) - 2 for p in pic["nodes"])) + 22 if by_id else 0
    # a self-link is a loop on its card's right side, its words beside it: the room is kept along the row, so no
    # other card or link passes there and the count stays the crossings drawn
    loops = {}
    for ln in lay["loops"]:
        loops.setdefault(ln["from"], []).append(ln)
    extra = {i: LOOP + 6 + max(text_width(ln["words"], SVG_SMALL) for ln in lns) for i, lns in loops.items()}
    size = lambda k: WAYPOINT if layout.is_waypoint(k) else width[k] + extra.get(k, 0)
    x = layout.positions(lay["order"], lay["pieces"], size, NODE_GAP)
    # each row's top, a band's heading above its first row
    band_of_row = [next((by_id[k]["band"] for k in r if not layout.is_waypoint(k)), None) for r in lay["order"]]
    top, y = [], MARGIN
    for r, b in enumerate(band_of_row):
        if b and (r == 0 or band_of_row[r - 1] != b):
            y += BAND_HEAD
        top.append(y)
        y += card_h + ROW_GAP
    body_h = y - ROW_GAP + MARGIN
    body_w = max((x[k] + size(k) / 2 for k in x), default=0) + 2 * MARGIN
    pic_w = max(round(body_w), 720)
    shift = (pic_w - body_w) / 2 + MARGIN
    cx = {k: v + shift for k, v in x.items()}       # the middle of what a key takes along its row
    card_x = lambda i: cx[i] - extra.get(i, 0) / 2   # the middle of the card itself, its loops' room to its right
    legend_lines = wrap(pic["legend"], int((pic_w - 2 * MARGIN) / (SVG_TEXT * 0.6)), 99)
    total_h = round(body_h + len(legend_lines) * 18 + 12)

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{pic_w}" height="{total_h}" '
           f'viewBox="0 0 {pic_w} {total_h}" role="img" data-crossings="{lay["crossings"]}">',
           f"<title>{xml(', '.join(p['id'] for p in pic['nodes'] if p['focus']))}: the neighbourhood as the chandelier"
           f" ({lay['crossings']} crossing link{'' if lay['crossings'] == 1 else 's'})</title>",
           f"<style>text {{ font-family: {SVG_FONT}; }} .m {{ font-family: {SVG_MONO}; }} "
           f".w {{ paint-order: stroke; stroke: #ffffff; stroke-width: 4px; stroke-linejoin: round; }}</style>"]
    defs, used = [], set()

    def end_marker(fam, col):
        path, filled = END.get(fam, ("M0 0 L10 5 L0 10 Z", True))
        mid = f"m-{fam or 'other'}-{col[1:]}"
        if mid not in used:
            used.add(mid)
            paint = f'fill="{col}"' if filled else f'fill="#ffffff" stroke="{col}" stroke-width="1.6"'
            defs.append(f'<marker id="{mid}" viewBox="-1 -1 12 12" refX="9" refY="5" markerUnits="userSpaceOnUse" '
                        f'markerWidth="12" markerHeight="12" orient="auto"><path d="{path}" {paint}/></marker>')
        return mid

    out.append(f'<rect width="{pic_w}" height="{total_h}" fill="#ffffff"/>')
    for b, title, _, fill, border in BANDS:
        rs = [r for r, bb in enumerate(band_of_row) if bb == b]
        if rs:
            y0, y1 = top[rs[0]] - BAND_HEAD + 2, top[rs[-1]] + card_h + 12
            out.append(f'<rect x="10" y="{y0 - 6}" width="{pic_w - 20}" height="{y1 - y0 + 6}" rx="10" '
                       f'fill="{fill}" stroke="{border}"/>')
            out.append(f'<text class="m" x="22" y="{y0 + 12}" font-size="{SVG_SMALL}" font-weight="700" '
                       f'letter-spacing="1" fill="#474b54">{xml(title)}</text>')

    # the links: each piece a curve leaving and reaching its ends vertically, so two pieces between the same rows
    # cross only where their ends are in opposite orders (the count is exact); a waypoint is a straight drop
    def row_of(k):
        return k[2] if layout.is_waypoint(k) else lay["rank"][k]

    # a node's links leave its bottom edge and reach its top edge (or the other way for a link drawn upward), spread
    # along it in the order of their other ends, so links that share a node do not cross beside it
    ports = {}
    for j, chain in enumerate(lay["chains"]):
        for a, b in zip(chain, chain[1:]):
            down = row_of(b) > row_of(a)
            ports.setdefault((a, down), []).append((cx[b], j, b))
            ports.setdefault((b, not down), []).append((cx[a], j, a))
    port_x = {}
    for (k, down), others in ports.items():
        if not layout.is_waypoint(k):
            span = width[k] * 0.7
            for n, (_, j, o) in enumerate(sorted(others)):
                port_x[(k, j, o)] = card_x(k) - span / 2 + span * (n + 1) / (len(others) + 1)

    def point(k, toward, j):
        """Where line j leaves or reaches k, toward the key it joins."""
        y = top[row_of(k)] + (card_h if row_of(toward) > row_of(k) else 0)
        return (cx[k] if layout.is_waypoint(k) else port_x[(k, j, toward)]), y

    def line_look(ln):
        """A line's end mark, colour, width and dash, by its family and its mark."""
        fam = ln["family"] if ln["mark"] != "note" else None
        _, col, w, dash, _, _ = LINE.get(ln["family"], OTHER_LINE)
        if ln["mark"] == "note":
            col, w, dash = NOTE_COL, 1.4, "2 4"
        elif ln["mark"] in ("removed", "aside"):
            col, dash = GONE_COL, "6 4"
        elif ln["mark"] == "added":
            col = CHANGE_COL
        marker = "" if ln["mark"] == "note" else f' marker-end="url(#{end_marker(fam, col)})"'
        return marker, col, w, dash

    labels, label_boxes = [], []
    for j, (ln, chain) in enumerate(zip(lay["lines"], lay["chains"])):
        marker, col, w, dash = line_look(ln)
        d, curves = [], []
        for a, b in zip(chain, chain[1:]):
            (x0, y0), (x1, y1) = point(a, b, j), point(b, a, j)
            if not d:
                d.append(f"M{x0:.1f},{y0:.1f}")
            elif layout.is_waypoint(a):
                d.append(f"L{x0:.1f},{y0:.1f}")
            h = (y1 - y0) / 2
            d.append(f"C{x0:.1f},{y0 + h:.1f} {x1:.1f},{y1 - h:.1f} {x1:.1f},{y1:.1f}")
            curves.append(((x0, y0), (x1, y1)))
        out.append(f'<path data-edge="{xml(ln["from"])}|{xml(ln["to"])}" d="{" ".join(d)}" fill="none" '
                   f'stroke="{col}" stroke-width="{w}"' + (f' stroke-dasharray="{dash}"' if dash else "") + marker + "/>")
        labels.append((ln["words"], col, curves[len(curves) // 2]))

    loop_words = []
    for i, lns in loops.items():
        right, y0 = card_x(i) + width[i] / 2, top[lay["rank"][i]]
        for n, ln in enumerate(lns):
            marker, col, w, dash = line_look(ln)
            yc = y0 + card_h * (n + 1) / (len(lns) + 1)
            d = (f"M{right:.1f},{yc - 7:.1f} C{right + LOOP:.1f},{yc - 16:.1f} {right + LOOP:.1f},{yc + 16:.1f} "
                 f"{right + 2:.1f},{yc + 7:.1f}")
            out.append(f'<path data-edge="{xml(i)}|{xml(i)}" d="{d}" fill="none" stroke="{col}" stroke-width="{w}"'
                       + (f' stroke-dasharray="{dash}"' if dash else "") + marker + "/>")
            loop_words.append((ln["words"], col, right + LOOP + 4, yc))

    def at(curve, t):
        (x0, y0), (x1, y1) = curve               # the cubic with both control points halfway down, above its ends
        return x0 + (x1 - x0) * (3 * t * t - 2 * t ** 3), y0 + (y1 - y0) * (1.5 * t * (1 - t) + t ** 3)

    for words, col, curve in sorted(labels, key=lambda lb: (lb[2][0][1], lb[2][0][0])):
        lw, lh = text_width(words, SVG_SMALL) * 0.92 + 8, SVG_SMALL + 6
        for t in (0.5, 0.3, 0.7, 0.18, 0.82, 0.4, 0.6):
            px, py = at(curve, t)
            box = (px - lw / 2, py - lh / 2, px + lw / 2, py + lh / 2)
            if not any(box[0] < b[2] and b[0] < box[2] and box[1] < b[3] and b[1] < box[3] for b in label_boxes):
                break
        label_boxes.append(box)
        out.append(f'<text class="w" x="{px:.1f}" y="{py + 4:.1f}" font-size="{SVG_SMALL}" font-style="italic" '
                   f'text-anchor="middle" fill="{col if col != "#14161b" else "#474b54"}">{xml(words)}</text>')
    for words, col, px, py in loop_words:
        out.append(f'<text class="w" x="{px:.1f}" y="{py + 4:.1f}" font-size="{SVG_SMALL}" font-style="italic" '
                   f'fill="{col if col != "#14161b" else "#474b54"}">{xml(words)}</text>')

    for p in pic["nodes"]:
        i = p["id"]
        x0, y0 = card_x(i) - width[i] / 2, top[lay["rank"][i]]
        col = CHANGE_COL if p["mark"] in ("NEW", "CHANGED") else GONE_COL if p["gone"] else \
            KIND_COL.get(p["kind"], "#8a8d94")
        sw = 3.5 if p["focus"] or p["mark"] in ("NEW", "CHANGED") else 1.7
        dash = ' stroke-dasharray="5 3"' if p["gone"] or p["kind"] == "open" else ""
        out.append(f'<g data-id="{xml(i)}" transform="translate({x0:.1f},{y0})">')
        out.append(f'<rect width="{width[i]}" height="{card_h}" rx="8" fill="{"#f4f4f2" if p["gone"] else "#ffffff"}" '
                   f'stroke="{col}" stroke-width="{sw}"{dash}/>')
        kc = KIND_COL.get(p["kind"], "#8a8d94")
        s = f'fill="{kc}" fill-opacity=".16" stroke="{kc}" stroke-width="1.8" stroke-linejoin="round"'
        icon = ICON.get(p["kind"], '<rect x="4" y="4" width="16" height="16" rx="2" {s}/>').format(s=s, c=kc)
        out.append(f'<g class="icon" transform="translate({CARD_PAD - 2},{CARD_PAD - 4}) scale(0.75)">{icon}</g>')
        head = p["lines"][0]
        nid, _, rest = head.partition(" · ")
        out.append(f'<text class="m" x="{CARD_PAD + 22}" y="{CARD_PAD + 10}" font-size="{SVG_HEAD}">'
                   f'<tspan font-weight="700" fill="#14161b">{xml(nid)}</tspan>'
                   f'<tspan fill="#474b54"> · {xml(rest)}</tspan></text>')
        for j, t in enumerate(p["lines"][1:-1]):
            out.append(f'<text x="{CARD_PAD}" y="{CARD_PAD + 10 + CARD_LINE * (j + 1)}" font-size="{SVG_TEXT}" '
                       f'fill="{GONE_COL if p["gone"] else "#14161b"}">{xml(t)}</text>')
        state = p["lines"][-1]
        if state:
            fill, stroke, pd, tc = PILL.get(p["state"], NO_PILL)
            pw = text_width(state, SVG_SMALL, mono=True) + 14
            py = card_h - CARD_PAD - 16
            out.append(f'<rect x="{CARD_PAD}" y="{py}" width="{pw:.0f}" height="19" rx="9.5" fill="{fill}" '
                       f'stroke="{stroke}" stroke-width="1.3"' + (f' stroke-dasharray="{pd}"' if pd else "") + "/>")
            out.append(f'<text class="m" x="{CARD_PAD + 7}" y="{py + 14}" font-size="{SVG_SMALL}" font-weight="600" '
                       f'fill="{tc}">{xml(state)}</text>')
        out.append("</g>")
    for j, t in enumerate(legend_lines):
        out.append(f'<text x="{MARGIN}" y="{body_h + 18 * j + 6:.0f}" font-size="{SVG_TEXT}" fill="#474b54">'
                   f'{xml(t)}</text>')
    out.insert(3, f"<defs>{''.join(defs)}</defs>")
    out.append("</svg>")
    return "\n".join(out)


def draw(nids, nodes, edges, logic, depth, dot, change=None, fenced=True, as_svg=False):
    """The neighbourhood of nids, within DEPTH links, as the chandelier: Mermaid (fenced, with its one-line legend
    under it), Graphviz with dot, or an SVG SpecGraph lays out itself. With a change, the graph after a batch, what
    the batch did marked."""
    pic = picture(list(nids), nodes, edges, logic, depth, change)
    print(svg(pic) if as_svg else graphviz(pic) if dot else mermaid(pic, fenced))


# reach: how a node bears on what it is linked to. A LEG makes its target hold (a satisfier of a node, a defender of a
# threat); a node RESTS ON its target when it requires it or awaits it, and an assertion rests on the evidence that
# backs it
LEGS = ("satisfies", "defends")
RESTS = ("requires", "awaits")
REACH_GROUPS = (
    "legs: satisfy or defend a node it is linked to",
    "rest on a node it is linked to (require it, await it, or are backed by it)",
    "through those legs: what a leg also satisfies or defends, or what it requires",
)


def reach(logic, nodes, edges, nid):
    """What else a node reaches through the graph's structure, ranked; no words read. Its ANCHORS are the nodes it
    is linked to, by any link either way. Ring 1: every live node that is a leg of an anchor, or rests on one. Ring 2:
    for each leg of an anchor that shares a place with NID, what that leg also satisfies or defends, and what it
    requires: where that leg's force goes, the anchor's argument goes too. Nodes already linked to NID are left out.

    Ranked by: sharing a place with NID (where they share none, NID cannot bear on it); ring 1's legs, then ring 1's
    nodes that rest on an anchor, then ring 2 (the engine carries a loss up to what rests on a node, never down to its
    satisfier or defender, so a link missing to a leg is the one it cannot make up); how many paths lead to it; its ID.
    Returns [{id, group, shares, paths}], group an index of REACH_GROUPS, each path (anchor, how it reads)."""
    live = logic.live

    def shares(c):
        return any(logic.present(nid, x) and logic.present(c, x) for x in logic.elements)

    linked, anchors = {nid}, {}
    for e in edges:
        v = read_verb(nodes, e)
        if e["from"] == nid:
            linked.add(e["to"])
            anchors.setdefault(e["to"], []).append(f"{nid} {v} {e['to']}")
        elif e["to"] == nid:
            linked.add(e["from"])
            anchors.setdefault(e["from"], []).append(f"{e['from']} {v} {nid}")
    found, legs = {}, {}

    def put(c, group, anchor, text):
        if c in live and c not in linked:
            hit = found.setdefault(c, {"id": c, "group": group, "paths": []})
            hit["group"] = min(hit["group"], group)
            hit["paths"].append((anchor, text))

    for e in edges:
        v = read_verb(nodes, e)
        # (the node that bears, the anchor it bears on): a leg or a resting node points at its anchor, but an
        # assertion rests on the evidence that backs it, which points at the assertion
        c, a = (e["to"], e["from"]) if v == "backs" else (e["from"], e["to"])
        if a in anchors and a in live and v in LEGS + RESTS + ("backs",):
            via = "; ".join(anchors[a])
            text = f"backed by {a}" if v == "backs" else f"{v} {a}"
            put(c, 0 if v in LEGS else 1, a, f"{text}   [{via}]")
            if v in LEGS and c in live and shares(c):
                legs.setdefault(c, []).append((a, f"{c} {v} {a}   [{via}]"))
    for e in edges:
        v = read_verb(nodes, e)
        d, b = e["from"], e["to"]
        if d in legs and b not in anchors and v in LEGS + ("requires",):
            for a, leg in legs[d]:
                put(b, 2, a, f"{d} {v} it, and {leg}")
    for c, hit in found.items():
        hit["shares"] = shares(c)
    return sorted(found.values(), key=lambda h: (not h["shares"], h["group"], -len(h["paths"]), h["id"]))


def linked_to(edges, nid):
    return {e["to"] for e in edges if e["from"] == nid} | {e["from"] for e in edges if e["to"] == nid}


def print_reach(nodes, nid, hits, linked, limit=None):
    """The ranked list, one line a node and one a path; with `limit`, the first LIMIT nodes and a count of the rest."""
    print(f"reach of {nid} [{nodes[nid].get('kind')}]: {len(hits)} node(s) not linked to it, reached through the "
          f"{len(linked - {nid})} it is linked to")
    print(f"  linked to it already: {', '.join(sorted(linked - {nid})) or 'nothing'}")
    shown = hits if limit is None else hits[:limit]
    head = None
    for i, h in enumerate(shown, 1):
        if (h["shares"], h["group"]) != head:
            head = (h["shares"], h["group"])
            print(f"  {REACH_GROUPS[h['group']]}" + ("" if h["shares"] else ", sharing no place with it") + ":")
        print(f"    {i:>3}. {h['id']:<26} {short(nodes[h['id']].get('statement', ''), 90)}")
        for _, text in h["paths"]:
            print(f"         {'':<26} {text}")
    if len(hits) > len(shown):
        print(f"    … {len(hits) - len(shown)} more: reach {nid}")


def run(mode, args, data, graph_file_name, logic, at=None, depth=2, dot=False, change=None, fenced=True,
        as_svg=False):
    """One read-side command; returns the exit code."""
    meta = data.get("meta", {})
    grid = grid_of(meta)
    nodes = {n["id"]: n for n in data["nodes"]}
    edges = data.get("edges") or []

    def holds_on(n, elems):
        try:
            d = grid.domain(n["domain"]) if n.get("domain") else (grid.everywhere() if not grid.axes else set())
        except DomainError:
            return False
        return any(grid.covers(d, x) for x in elems)

    if mode == "at" or at:
        token = at or args[0]
        try:
            elems = grid.domain([token])
        except DomainError as ex:
            print(f"not a place: {token} ({ex})", file=sys.stderr)
            return 2

    if mode == "at":
        hits = [nid for nid, n in nodes.items() if holds_on(n, elems)]
        unplaced = sum(1 for nid, n in nodes.items() if n.get("kind") != "objective" and "domain" not in n
                       and nid in logic.live) if grid.axes else 0
        note = f"; {unplaced} node(s) have no domain, which the lint reports (W1)" if unplaced else ""
        groups, why = {}, {}
        for h in hits:
            outs = {e: outcome(logic, h, e) for e in sorted(elems) if logic.present(h, e)}
            if not outs or all(o is None for o, _ in outs.values()):
                groups.setdefault("no truth value (an open), or not live", []).append(h)
                continue
            w = max((o for o, _ in outs.values()), key=ORDER.index)
            groups.setdefault(w, []).append(h)
            by = {}
            for e, (o, r) in outs.items():
                if o not in ("holds", "defended", "stands"):
                    by.setdefault("; ".join(r), []).append(e)
            why[h] = [(f"on {', '.join(es)}: " if len(elems) > 1 else "") + r for r, es in by.items() if r]
        counts = ", ".join(f"{len(groups.get(o, []))} {o}" for o in ORDER if o in ORDER[:3] or groups.get(o))
        print(f"on {args[0]}: {len(hits)} node(s) whose domain covers it{note}; computed there: {counts}")
        for g in [o for o in ORDER if o in groups] + [g for g in groups if g not in ORDER]:
            print(f"  {g} ({len(groups[g])})")
            for t in sorted({str(nodes[h].get('kind')) for h in groups[g]}):
                print(f"    {t}")
                for h in groups[g]:
                    if str(nodes[h].get("kind")) == t:
                        print(f"      {h:<22} {short(nodes[h]['statement'], 100)}")
                        for r in why.get(h, []):
                            print(f"      {'':<22} ↳ {r}")
        return 0

    if mode == "draw" and any(a not in nodes for a in args):
        print(f"not in the graph: {', '.join(a for a in args if a not in nodes)}", file=sys.stderr)
        return 1

    if mode in ("why", "reach") and args[0] not in nodes:
        print(f"not in the graph: {args[0]}", file=sys.stderr)
        return 1

    if mode == "draw":
        draw(args, nodes, edges, logic, depth, dot, change, fenced, as_svg)
        return 0

    if mode == "reach":
        nid = args[0]
        print_reach(nodes, nid, reach(logic, nodes, edges, nid), linked_to(edges, nid) | {nid})
        return 0

    if mode == "why":
        nid = args[0]
        n = nodes[nid]
        print(f"{nid}  [{n.get('kind')}, {n.get('status', 'active')}]  {n.get('where', '')}")
        print(f"    {n.get('statement', '')}")
        print(f"    {fmt_domain(n)}")
        for line in computed(logic, nid, reasons=True):
            print(f"    {line}")
        for label, verbs in WHY:
            outs = [e for e in edges if e["from"] == nid and read_verb(nodes, e) in verbs]
            print(f"  {label}:")
            if not outs:
                print("    (none recorded)")
            for e in outs:
                dom = f" (on {', '.join(e['domain'])})" if e.get("domain") else ""
                print(f"    {read_verb(nodes, e)} {e['to']}{dom}: "
                      f"{short(nodes.get(e['to'], {}).get('statement', '?'))}"
                      + (f"\n        why: {e['why']}" if e.get("why") else ""))
        ins = [e for e in edges if e["to"] == nid]
        print(f"  reached by ({len(ins)}): " + (", ".join(f"{e['from']} {read_verb(nodes, e)}" for e in ins)
                                                 or "nothing"))
        return 0

    if mode == "near":
        words = [w.lower() for w in args]
        hits = [nid for nid, n in nodes.items()
                if all(w in f"{nid} {n.get('statement', '')} {n.get('where', '')}".lower() for w in words)
                and (at is None or holds_on(n, elems))]
    else:
        missing = [a for a in args if a not in nodes]
        if missing:
            print(f"not in the graph: {', '.join(missing)}", file=sys.stderr)
            return 1
        hits = args
    if not hits:
        print(f"no node matches {' '.join(args)!r}{' at ' + at if at else ''} ({graph_file_name}, {len(nodes)} nodes)")
        return 1
    for nid in hits:
        show(nid, nodes, edges, logic)
    print(f"{len(hits)} node(s)")
    return 0
