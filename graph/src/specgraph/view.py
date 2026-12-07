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


def neighbourhood(nid, edges, depth):
    """The nodes within DEPTH edges of nid, either direction, and the edges among them."""
    seen, frontier = {nid}, {nid}
    for _ in range(depth):
        nxt = set()
        for e in edges:
            if e["from"] in frontier:
                nxt.add(e["to"])
            if e["to"] in frontier:
                nxt.add(e["from"])
        frontier = nxt - seen
        seen |= nxt
    return seen, [e for e in edges if e["from"] in seen and e["to"] in seen]


def worst(logic, nid):
    """The node's worst outcome over the places it is present, or None for a kind without one."""
    outs = [logic.outcome(nid, e) for e in logic.elements if logic.present(nid, e)]
    outs = [o for o in outs if o]
    return max(outs, key=ORDER.index) if outs else None


def draw(nid, nodes, edges, logic, depth, dot):
    """The neighbourhood as a Mermaid diagram, or Graphviz with dot; each edge labelled with its verb, each node with
    its kind and its worst outcome."""
    ids, es = neighbourhood(nid, edges, depth)
    label = {}
    for i in sorted(ids):
        n = nodes[i]
        o = worst(logic, i)
        label[i] = f"{i}\n{n.get('kind', '?')}" + (f": {o}" if o else "")
    lines = []
    if dot:
        lines.append("digraph graph_ {")
        lines.append("  rankdir=LR; node [shape=box, fontname=Helvetica, fontsize=10];")
        for i in sorted(ids):
            style = " style=bold" if i == nid else ""
            lines.append(f'  "{i}" [label="{label[i]}"{style}];')
        for e in es:
            lines.append(f'  "{e["from"]}" -> "{e["to"]}" [label="{read_verb(nodes, e)}"];')
        lines.append("}")
    else:
        lines.append("graph LR")
        key = {i: re.sub(r"[^A-Za-z0-9]", "_", i) for i in ids}
        for i in sorted(ids):
            text = label[i].replace("\n", "<br/>")
            lines.append(f'  {key[i]}["{text}"]')
        for e in es:
            lines.append(f"  {key[e['from']]} -->|{read_verb(nodes, e)}| {key[e['to']]}")
        lines.append(f"  style {key[nid]} stroke-width:3px")
    print("\n".join(lines))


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


def run(mode, args, data, graph_file_name, logic, at=None, depth=2, dot=False):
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

    if mode in ("draw", "why", "reach") and args[0] not in nodes:
        print(f"not in the graph: {args[0]}", file=sys.stderr)
        return 1

    if mode == "draw":
        draw(args[0], nodes, edges, logic, depth, dot)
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
