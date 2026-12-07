"""The read side: look the graph up before saying anything about it. Read-only.

Each node is printed with its kind, declared status, domain, statement and `where`, what the engine computes for it
on each place of its domain (and, for an assertion, how it is known there), then every link that leaves it and every
link that reaches it, read by its verb, with the other end's statement and the link's `why` where one is recorded. A
domain says where a node is meant to hold; whether it holds there is computed from the graph, never declared.

`reach ID` is a structural lookup, no words read: what else the node bears on through what it is linked to.
"""
import re
import sys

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
    out = ['%%{init: {"theme": "base", "fontFamily": "Helvetica,Arial,sans-serif", '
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


def draw(nids, nodes, edges, logic, depth, dot, change=None, fenced=True):
    """The neighbourhood of nids, within DEPTH links, as the chandelier: Mermaid (fenced, with its one-line legend
    under it), or Graphviz with dot. With a change, the graph after a batch, what the batch did marked."""
    pic = picture(list(nids), nodes, edges, logic, depth, change)
    print(graphviz(pic) if dot else mermaid(pic, fenced))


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


def run(mode, args, data, graph_file_name, logic, at=None, depth=2, dot=False, change=None, fenced=True):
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
        draw(args, nodes, edges, logic, depth, dot, change, fenced)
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
