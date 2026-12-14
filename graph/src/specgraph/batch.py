"""Preview, then apply, one batch of changes to the graph file; and compare a past revision with the working file.

A batch is a YAML file with an optional `name`, an optional `whatif` and an `ops` list of operations on the
graph file's one-line entries (one node or one edge per line, in YAML flow style):

    - {op: add_node, after: ID, line: "{id: ..., ...}"}        inserted after node ID's line
    - {op: set_statement, id: ID, statement: "..."}
    - {op: set_domain, id: ID, domain: "[Z2.PROD]"}           the node's domain, written as in the graph file
    - {op: set_fields, id: ID, fields: "status: retired, retired_by: EVD-03"}   a field the node has is given the
                                                              new value in place; one it lacks is inserted after its `id`
    - {op: drop_status, id: ID}                               the node becomes active
    - {op: set_status, id: ID, status: candidate}
    - {op: remove_edge, from: A, family: F, to: B}
    - {op: add_edge, after_edge: [A, F, B], line: "{from: ..., family: ..., to: ..., why: \"...\"}"}
    - {op: replace_text, old: "...", new: "..."}              an exact text, found once (the meta block)

The preview prints, on a changed copy (fingerprints refreshed):
  1. the lint's verdict;
  2. every node whose outcome changes on some place, the batch's REVIEW LEVEL, the review occasions, the review owed
     to the nodes that still do not hold where something they rest on newly holds (the cascade's "not counted"),
     the stale evidence before and after, and the contradictions the batch changes or touches;
  3. what each change leaves missing, beside the change: every link it removes (with its `why`), every link it sets
     aside by retiring an end, every `requires` left pointing at a node it retires (which the engine still reads),
     every node it touches that W12 lists; and, for each node it adds or restates, its legs from `reach`;
  4. the cascade (--what-if) of each node the batch touches;
  5. the sweep by ID: for each node whose outcome or statement the batch changes, the documents and the node
     statements that name it (exact ID, never a prefix), where prose restating it may now be stale. It leaves out the
     documents under a path prefix in `meta.sweep_skip`, and those whose frontmatter gives a key one of the values
     `meta.sweep_skip_frontmatter` lists for it (`{type: [log]}`: a dated record, true of its date).
A batch that would leave the graph file unreadable (a key given twice on a line, broken YAML) is refused, and the
file is not touched.
A batch with `whatif: false` (a schema change touching most nodes) replaces section 4 with a comparison, node by
node, of whether the engine reads it as needing a satisfier, before and after.

The review level is read from the operations and the outcomes, never declared:
    A  additive: only new nodes, none a decision, and links that each touch a new node; no existing node changes
       outcome on any place. Nothing decided can move, so it may be applied directly (--apply --additive).
    B  neutral links: only new `backs` or `awaits` links between existing nodes, and no outcome moves. Harmless to
       the argument, but each says something about content: confirm them as one list.
    C  everything else (an existing node's statement, domain, kind, attributes or status; a link removed; a node
       retired; a new decision; any outcome that moves): review this change alone before applying it.
"""
import io
import re
import sys
import tempfile
from collections import defaultdict
from contextlib import redirect_stdout
from pathlib import Path

import yaml

from .engine import edge_verb, read_as_logic
from .evidence import Git
from .graph_file import GONE, StrictLoader, fix_fingerprints, load, read_graph_file
from .lint import report_cascade, run_lint, summary_lines, unpremised, where_root
from . import view

NEUTRAL_VERBS = ("backs", "awaits")

REVIEW_TEXT = {
    "A": "review A, additive: new nodes (none a decision) and links touching them, no existing outcome moves; "
         "it may be applied directly (--apply --additive) and reported.",
    "B": "review B, neutral links between existing nodes: confirm them as one list, then --apply.",
    "C": "review C, each change alone: this change can move what was decided; review it on its own, then --apply "
         "and compare the actual change with this preview.",
}


def edge_re(a, f, b):
    return re.compile(r"^  - \{from: " + re.escape(a) + r", family: " + re.escape(f) + r", to: " + re.escape(b)
                      + r"[,}]")


def node_re(nid):
    return re.compile(r"^  - \{id: " + re.escape(nid) + r", ")


class BatchError(SystemExit):
    pass


def flow_items(text, start):
    """The top-level items of the YAML flow mapping that opens at text[start] (a `{`): [(key, item start, item end)],
    each span the item's text without the comma around it. Quotes, brackets and braces inside a value are skipped
    over, so a comma within them splits nothing. Raises BatchError where the mapping does not close."""
    items, depth, i, begin, quote = [], 0, start, start + 1, None
    while i < len(text):
        c = text[i]
        if quote:
            if c == "\\" and quote == '"':
                i += 1
            elif c == quote:
                quote = None
        elif c in "\"'":
            quote = c
        elif c in "[{":
            depth += 1
        elif c in "]}":
            depth -= 1
            if depth == 0:
                break
        elif c == "," and depth == 1:
            items.append((begin, i))
            begin = i + 1
        i += 1
    else:
        raise BatchError(f"not a one-line mapping: {text[start:start + 80]!r}")
    items.append((begin, i))
    out = []
    for a, b in items:
        while a < b and text[a] == " ":
            a += 1
        while b > a and text[b - 1] == " ":
            b -= 1
        if a < b:
            out.append((text[a:b].split(":", 1)[0].strip(), a, b))
    return out


def set_fields(line, fields):
    """The node's line with each field of `fields` (flow text, `key: value, …`) given its new value in place where the
    line has that field, and the others inserted after its `id`, in their order."""
    wanted = flow_items("{" + fields + "}", 0)
    if not wanted:
        raise BatchError(f"set_fields: no field in {fields!r}")
    if any(k == "id" for k, _, _ in wanted):
        raise BatchError("set_fields: a node's `id` is never changed (an ID is never renumbered)")
    have = {k: (a, b) for k, a, b in flow_items(line, line.index("{"))}
    text = "{" + fields + "}"
    new = []
    for k, a, b in sorted(wanted, key=lambda w: have.get(w[0], (-1,))[0], reverse=True):
        if k in have:
            s, t = have[k]
            line = line[:s] + text[a:b] + line[t:]
    for k, a, b in wanted:
        if k not in have:
            new.append(text[a:b])
    if new:
        line = re.sub(r"^(  - \{id: [^,]+, )", lambda m: m.group(1) + ", ".join(new) + ", ", line, count=1)
    return line


def unreadable(text):
    """Why the graph file's text cannot be read (a key given twice, broken YAML), or None."""
    try:
        yaml.load(text, Loader=StrictLoader)
    except yaml.YAMLError as ex:
        return " ".join(str(ex).split())
    return None


def apply_ops(text, ops):
    """The graph file's text after the operations. Raises BatchError for an operation that cannot be applied, and for
    a result the graph file's reader would refuse (a key given twice, broken YAML)."""
    try:
        text = _apply(text, ops)
    except KeyError as ex:
        raise BatchError(f"an operation lacks its {ex.args[0]!r}: see the batch format (specgraph's batch.py)")
    why = unreadable(text)
    if why:
        raise BatchError(f"the batch would leave the graph file unreadable, so it is refused: {why}")
    return text


def _apply(text, ops):
    for op in ops:
        if op["op"] == "replace_text":
            if text.count(op["old"]) != 1:
                raise BatchError(f"replace_text: {text.count(op['old'])} matches, expected 1: {op['old']!r}")
            text = text.replace(op["old"], op["new"])
    ops = [op for op in ops if op["op"] != "replace_text"]
    lines = text.split("\n")

    def find(rx, what):
        hits = [i for i, l in enumerate(lines) if rx.search(l)]
        if len(hits) != 1:
            raise BatchError(f"{what}: {len(hits)} matching lines, expected 1")
        return hits[0]

    def sub(nid, pattern, repl, what):
        i = find(node_re(nid), f"node {nid}")
        new, n = re.subn(pattern, repl, lines[i], count=1)
        if n != 1:
            raise BatchError(f"no {what} on {nid}")
        lines[i] = new

    for op in ops:
        k = op["op"]
        if k == "add_node":
            i = find(node_re(op["after"]), f"node {op['after']}")
            lines.insert(i + 1, "  - " + op["line"])
        elif k == "set_statement":
            sub(op["id"], r'statement: "[^"]*"', lambda m: 'statement: "' + op["statement"] + '"', "statement")
        elif k == "set_domain":
            sub(op["id"], r"domain: \[[^\]]*\]", lambda m: "domain: " + op["domain"], "domain")
        elif k == "set_fields":
            i = find(node_re(op["id"]), f"node {op['id']}")
            lines[i] = set_fields(lines[i], op["fields"])
        elif k == "drop_status":
            sub(op["id"], r", status: [a-z]+", "", "status")
        elif k == "set_status":
            sub(op["id"], r"status: [a-z]+", lambda m: "status: " + op["status"], "status")
        elif k == "remove_edge":
            del lines[find(edge_re(op["from"], op["family"], op["to"]), f"edge {op}")]
        elif k == "add_edge":
            i = find(edge_re(*op["after_edge"]), f"edge {op['after_edge']}")
            lines.insert(i + 1, "  - " + op["line"])
        else:
            raise BatchError(f"unknown op {k}")
    return "\n".join(lines)


def logic_of(path, root=None):
    """The engine's reading of a graph file, evidence judged in the repository holding `root`."""
    data = read_graph_file(Path(path))
    return read_as_logic(data["meta"], data["nodes"], data["edges"], root=root), data


def outcomes(lg):
    return {(n, e): view.outcome(lg, n, e)[0] for e in lg.elements for n in lg.at(e)[0]}


def ids_in(line):
    return set(re.findall(r"(?:id|from|to): ([A-Za-z0-9-]+)", line))


def touched(ops):
    ids = set()
    for op in ops:
        for key in ("id", "from", "to", "after"):
            if key in op and op["op"] not in ("add_node", "replace_text"):
                ids.add(op[key])
        if op["op"] in ("add_node", "add_edge"):
            ids |= ids_in(op["line"])
    return sorted(ids)


def new_node_ids(ops):
    out = []
    for op in ops:
        if op["op"] == "add_node":
            m = re.search(r"\{id: ([A-Za-z0-9-]+),", op["line"])
            if m:
                out.append(m.group(1))
    return out


def review_level(ops, moved_ids, after_nodes):
    """'A', 'B' or 'C', from the operations, the ids whose outcome the preview moved, and the nodes as they would be
    ({id: node}, to read each new node's kind and each new link's verb)."""
    kinds = {op["op"] for op in ops}
    new_nodes = set(new_node_ids(ops))
    if kinds <= {"add_node", "add_edge"} and new_nodes:
        if any(after_nodes.get(nid, {}).get("kind") == "decision" for nid in new_nodes):
            return "C"
        for op in ops:
            if op["op"] == "add_edge" and not ids_in(op["line"]) & new_nodes:
                return "C"
        return "A" if set(moved_ids) <= new_nodes else "C"
    if kinds == {"add_edge"}:
        for op in ops:
            try:
                e = yaml.safe_load(op["line"])
            except yaml.YAMLError:
                return "C"
            if not isinstance(e, dict) or edge_verb(after_nodes, e) not in NEUTRAL_VERBS:
                return "C"
        return "B" if not moved_ids else "C"
    return "C"


def review_occasions(before, after):
    """The nodes a batch makes newly hold on a place where some threat is undefended after it: the engine shows the
    graph consistent there, only a review says whether the new support is enough. {node: sorted places}."""
    undefended = {e for (n, e), o in after.items() if o == "undefended"}
    out = {}
    for (n, e), o in after.items():
        if o == "holds" and before.get((n, e), "absent") != "holds" and e in undefended:
            out.setdefault(n, []).append(e)
    return {n: sorted(es) for n, es in out.items()}


def rest_on_new_holds(before, after, lg):
    """{node: {(newly holding node, place)}}: the nodes that do not hold after the batch on a place where something
    they rest on, directly or through other nodes that do not hold, newly holds or is newly defended there. A change
    that makes a premise hold is where a node resting on the wrong premise shows: such nodes are what the cascade
    lists as "rest on it but did not hold there before (not counted)", and each is owed a review."""
    good = ("holds", "defended", "defended on credit")
    out = {}
    for e in lg.elements:
        new = {n for (n, p), o in after.items() if p == e and o in good and before.get((n, p)) not in good}
        if not new:
            continue
        _, rel = lg.at(e)
        up = {}
        for frm, to in rel.get("requires", []):
            up.setdefault(to, set()).add(frm)
        for verb in ("satisfies", "defends", "obstructs"):
            for frm, to in rel.get(verb, []):
                up.setdefault(frm, set()).add(to)
        for start in sorted(new):
            seen, todo = set(), [start]
            while todo:
                for d in up.get(todo.pop(), ()):
                    if d not in seen and d not in new and after.get((d, e)) not in good \
                            and (lg.is_assertion(d) or lg.kind(d) == "threat"):
                        seen.add(d)
                        todo.append(d)
                        out.setdefault(d, set()).add((start, e))
    return out


def moved_outcomes(before, after):
    moved = defaultdict(lambda: defaultdict(list))
    for k in set(before) | set(after):
        b, a = before.get(k, "absent"), after.get(k, "absent")
        if b != a:
            moved[k[0]][f"{b} -> {a}"].append(k[1])
    return moved


def print_moved(moved):
    print(f"2. outcomes that change: {len(moved)} node(s)")
    for n in sorted(moved):
        for change, es in sorted(moved[n].items()):
            print(f"   {n:<24} {change} on {', '.join(sorted(es))}")


def print_review_owed(found, after):
    if not found:
        return
    print(f"   review owed (not counted by the cascade): {len(found)} node(s) still do not hold where something they "
          f"rest on newly holds; does each rest on the right premise?")
    for nid in sorted(found):
        starts = sorted({s for s, _ in found[nid]})
        places = sorted({p for _, p in found[nid]})
        outs = sorted({after.get((nid, p)) for p in places})
        print(f"     {nid:<24} {', '.join(outs)} on {len(places)} place(s), resting on {', '.join(starts)}")


def contradictions(lg, data):
    """{(evidence, assertion): (places where the link counts, places where the evidence stands, so the assertion
    fails there)}."""
    out = {}
    for e in data["edges"]:
        if edge_verb(lg.byid, e) != "contradicts":
            continue
        x, a = e["from"], e["to"]
        counts = sorted(p for p in lg.elements if (x, a) in lg.at(p)[1].get("contradicts", []))
        out[(x, a)] = (counts, [p for p in counts if x in lg.contradicted(a, p)[0]])
    return out


def print_contradictions(ops, c0, c1):
    """The contradictions the batch changes, and those on a node it touches, before and after. Silent when neither
    graph has one."""
    if not c0 and not c1:
        return
    ids = set(touched(ops))
    keys = sorted(k for k in c0.keys() | c1.keys() if c0.get(k) != c1.get(k) or set(k) & ids)
    print(f"   contradictions (evidence that stands and contradicts an assertion, which fails there): {len(c0)} "
          f"link(s) before, {len(c1)} after; {len(keys)} changed by the batch or on a node it touches")

    def said(c):
        if c is None:
            return "no such link"
        counts, sure = c
        return (f"fails on {', '.join(sure)}" if sure else "fails nowhere") + (
            f" (counts but does not stand on {', '.join(p for p in counts if p not in sure)})"
            if len(sure) < len(counts) else "")
    for x, a in keys:
        b, f = c0.get((x, a)), c1.get((x, a))
        word = "new" if b is None else "removed" if f is None else "unchanged" if b == f else "moved"
        print(f"     {x} contradicts {a} [{word}]: before, {said(b)}; after, {said(f)}")


def edge_key(e):
    return (e["from"], e.get("family"), e["to"], tuple(e.get("domain") or ()))


def op_label(op):
    """One line naming an operation, as the preview prints it."""
    k = op["op"]
    if k == "remove_edge":
        return f"{k} {op['from']} {op['family']} {op['to']}"
    if k in ("add_node", "add_edge"):
        return f"{k} {op['line'][:90]}"
    if k == "replace_text":
        return f"replace_text {op['old'][:60]!r}"
    return f"{k} {op['id']}" + (f" -> {op['status']}" if k == "set_status" else "")


MISSING_KINDS = ("removed", "stopped", "blocks", "w12")


def status_set(op):
    """The node whose status the operation sets, or None."""
    if op["op"] in ("set_status", "drop_status"):
        return op["id"]
    if op["op"] == "set_fields" and re.search(r"\bstatus:", op["fields"]):
        return op["id"]
    return None


def missing(ops, before, after):
    """What each operation leaves missing, read from the graph before and after the whole batch (each a dict with
    meta, nodes and edges), each put beside the operation that did it:
      removed  every link the batch removes;
      stopped  every link the engine stops reading because the batch retires an end of it: any link from such a
               node, and any but `requires` to one (a link counts only where both ends are present, save `requires`);
      blocks   every `requires` link to a node the batch retires: the engine keeps reading it, so its source cannot
               hold where it counts (not argued yet at best);
      w12      every node the batch touches that W12 lists after it, once, beside the operation that removed one of
               its premises, else the first that touches it, with "listed before", "newly listed" or "a new node".
    Returns ([(op, {kind: [...]})], rest), rest holding what no single operation accounts for."""
    w0 = set(unpremised(before["meta"], before["nodes"], before["edges"]))
    w1 = set(unpremised(after["meta"], after["nodes"], after["edges"]))
    keys_after = {edge_key(e) for e in after["edges"]}
    status0 = {n["id"]: n.get("status", "active") for n in before["nodes"]}
    status1 = {n["id"]: n.get("status", "active") for n in after["nodes"]}
    byid1 = {n["id"]: n for n in after["nodes"]}
    retired = {nid for nid, s in status1.items() if s in GONE and status0.get(nid, "active") not in GONE}
    out = [(op, {k: [] for k in MISSING_KINDS}) for op in ops]
    rest = {k: [] for k in MISSING_KINDS}
    for e in before["edges"]:
        if edge_key(e) not in keys_after:
            by = [f for op, f in out if op["op"] == "remove_edge"
                  and (op["from"], op["family"], op["to"]) == (e["from"], e.get("family"), e["to"])]
            (by[0] if by else rest)["removed"].append(dict(e, verb=edge_verb({n["id"]: n for n in before["nodes"]},
                                                                             e)))
        elif retired & {e["from"], e["to"]}:
            end = e["from"] if e["from"] in retired else e["to"]
            v = edge_verb(byid1, e)
            kind = "blocks" if v == "requires" and end == e["to"] else "stopped"
            by = [f for op, f in out if status_set(op) == end]
            (by[0] if by else rest)[kind].append(dict(e, verb=v, end=end, status=status1[end],
                                                      source=byid1.get(e["from"], {}).get("kind")))
    existed = set(status0)

    def how(nid):
        return "listed before" if nid in w0 else "newly listed" if nid in existed else "a new node"

    seen = set()
    for first in (True, False):
        for op, f in out:
            if first and not (op["op"] == "remove_edge" and op["family"] == "needs-all"):
                continue
            for nid in touched([op]):
                if nid in w1 and nid not in seen and (not first or nid == op["from"]):
                    f["w12"].append((nid, how(nid)))
                    seen.add(nid)
    rest["w12"] = [(nid, how(nid)) for nid in sorted(w1 - w0 - seen)]
    return out, rest


def blocked_text(source_kind):
    """What a `requires` link to a retired node does to its source, by what the source is."""
    if source_kind == "evidence":
        return "cannot stand where it counts"
    return "cannot hold where it counts (not argued yet at best)"


def print_missing(out, rest):
    def lines(f):
        for e in f["removed"]:
            yield f"removes {e['from']} {e['verb'] or e.get('family')} {e['to']}" + (
                f" (why: {e['why']})" if e.get("why") else "")
        for e in f["stopped"]:
            yield f"stops counting: {e['from']} {e['verb']} {e['to']} ({e['end']} {e['status']} by the batch)"
        for e in f["blocks"]:
            yield (f"still counts: {e['from']} requires {e['to']}, {e['status']} by the batch; the engine keeps the "
                   f"link, so {e['from']} {blocked_text(e['source'])}")
        for nid, how in f["w12"]:
            yield f"W12 {nid}: a chosen decision that states no premise after the batch ({how})"
    total = 0
    for i, (op, f) in enumerate(out, 1):
        ls = list(lines(f))
        total += len(ls)
        if ls:
            print(f"   op {i}, {op_label(op)}")
            for line in ls:
                print(f"      {line}")
    ls = list(lines(rest))
    total += len(ls)
    if ls:
        print("   the batch as a whole (no single operation accounts for these)")
        for line in ls:
            print(f"      {line}")
    if not total:
        print("   nothing: no link removed, set aside or left pointing at a retired node, and no node it touches is a "
              "chosen decision without a premise")


def added_or_restated(ops):
    """The nodes a batch adds or restates, in the order the operations name them: where its reach is asked."""
    out = []
    for op in ops:
        nid = new_node_ids([op])[0] if op["op"] == "add_node" and new_node_ids([op]) else \
            op.get("id") if op["op"] == "set_statement" else None
        if nid and nid not in out:
            out.append(nid)
    return out


def print_reach_of_new(ops, lg, data):
    """For each node the batch adds or restates, its legs from `reach` after the batch (what satisfies or defends a
    node it is linked to, shares a place with it, and is not linked to it: the links the engine cannot make up)."""
    ids = added_or_restated(ops)
    if not ids:
        return
    byid = {n["id"]: n for n in data["nodes"]}
    print("   reach of each node added or restated (each a link to make, or a reason to leave it out):")
    for nid in ids:
        if nid not in lg.live:
            print(f"     {nid}: {byid.get(nid, {}).get('status', 'not in the graph')} by the batch, so it reaches "
                  "nothing")
            continue
        hits = view.reach(lg, byid, data["edges"], nid)
        legs = [h for h in hits if h["group"] == 0 and h["shares"]]
        print(f"     {nid}: {len(legs)} leg(s) of what it is linked to, not linked to it"
              + (f"; {len(hits) - len(legs)} more node(s) once applied: reach {nid}" if len(hits) > len(legs) else ""))
        for h in legs:
            print(f"       {h['id']:<26} {view.short(byid[h['id']].get('statement', ''), 80)}")
            for _, text in h["paths"]:
                print(f"       {'':<26} {text}")


def id_re(nid):
    return re.compile(r"(?<![A-Za-z0-9-])" + re.escape(nid) + r"(?![A-Za-z0-9-])")


def sweep_files(root, skip=()):
    """The Markdown files the sweep reads, relative to root: git's tracked ones, or every one under root where git
    cannot list them; less those under a prefix of `meta.sweep_skip`. git lists the names NUL-separated (`-z`), so a
    name with characters outside ASCII comes unquoted, as it is on disk."""
    code, out = Git(root)("ls-files", "-z", "--", "*.md")
    files = out.split("\0") if code == 0 else [str(p.relative_to(root)) for p in Path(root).rglob("*.md")]
    return sorted(f for f in files if f and not f.startswith(tuple(skip)) and (Path(root) / f).is_file())


def frontmatter(text):
    """A Markdown document's frontmatter as a mapping: the YAML between a first line `---` and the next line `---`
    (or `...`); {} where there is none or it cannot be read."""
    lines = text.split("\n")
    if not lines or lines[0].rstrip() != "---":
        return {}
    for i, line in enumerate(lines[1:], 1):
        if line.rstrip() in ("---", "..."):
            try:
                fm = yaml.safe_load("\n".join(lines[1:i]))
            except yaml.YAMLError:
                return {}
            return fm if isinstance(fm, dict) else {}
    return {}


def skipped_by_frontmatter(text, rule):
    """Does the document's frontmatter give a key of `rule` ({key: [values]}) one of its values? A frontmatter value
    that is a list matches when one of its items does."""
    fm = frontmatter(text)
    for key, values in rule.items():
        have = fm.get(key)
        have = have if isinstance(have, list) else [have]
        if any(str(h) in values for h in have if h is not None):
            return True
    return False


def frontmatter_rule(meta):
    """`meta.sweep_skip_frontmatter` as {key: [values as text]}. Raises BatchError where it is not such a mapping."""
    rule = meta.get("sweep_skip_frontmatter") or {}
    if not isinstance(rule, dict) or not all(isinstance(v, (list, str)) for v in rule.values()):
        raise BatchError("meta.sweep_skip_frontmatter maps a frontmatter key to the values that skip a document "
                         f"(`{{type: [log]}}`): {rule!r}")
    return {str(k): [str(x) for x in (v if isinstance(v, list) else [v])] for k, v in rule.items()}


def sweep(ids, after, root):
    """{id: ([(file, count)], [node ids whose statement names it])}: where each id is named in the documents and in
    the other nodes' statements after the batch. The documents under a prefix of `meta.sweep_skip`, and those whose
    frontmatter `meta.sweep_skip_frontmatter` matches, are not read."""
    skip = [str(s) for s in (after["meta"].get("sweep_skip") or [])]
    rule = frontmatter_rule(after["meta"])
    texts = {f: (Path(root) / f).read_text(encoding="utf-8", errors="replace") for f in sweep_files(root, skip)}
    if rule:
        texts = {f: t for f, t in texts.items() if not skipped_by_frontmatter(t, rule)}
    out = {}
    for nid in ids:
        rx = id_re(nid)
        files = [(f, len(rx.findall(t))) for f, t in texts.items() if rx.search(t)]
        named = sorted(n["id"] for n in after["nodes"] if n["id"] != nid and rx.search(str(n.get("statement", ""))))
        out[nid] = (files, named)
    return out


def print_sweep(moved, before, after, root):
    said0 = {n["id"]: n.get("statement") for n in before["nodes"]}
    restated = {n["id"] for n in after["nodes"] if n["id"] in said0 and said0[n["id"]] != n.get("statement")}
    ids = sorted(set(moved) | restated)
    found = sweep(ids, after, root)
    hit = {nid: v for nid, v in found.items() if v[0] or v[1]}
    print(f"5. where the changed nodes are named (the sweep by ID, for review: prose that restates an outcome or a "
          f"statement may now be stale): {len(ids)} node(s) changed, {len(hit)} named somewhere")
    for nid in ids:
        files, named = found[nid]
        if not files and not named:
            continue
        what = ", ".join(w for w, on in (("outcome", nid in moved), ("statement", nid in restated)) if on)
        print(f"   {nid} ({what}): " + ", ".join(f"{f} {c}" for f, c in files)
              + (("; " if files else "") + f"in statements: {', '.join(named)}" if named else ""))


def lint_file(path, root, today=None, git_root=None):
    meta, nodes, edges = load(path)
    return run_lint(meta, nodes, edges, root=root, today=today), nodes, edges


def _fixed_copy(d, text):
    copy = Path(d) / "graph.yml"
    copy.write_text(text, encoding="utf-8")
    fix_fingerprints(copy, load(copy)[1])
    return copy


def read_batch(batch_path):
    """(the batch, its operations). Raises BatchError where the file cannot be read or lists no operations."""
    try:
        batch = yaml.load(Path(batch_path).read_text(encoding="utf-8"), Loader=StrictLoader)
    except (OSError, yaml.YAMLError) as ex:
        raise BatchError(f"batch {batch_path}: cannot be read: {' '.join(str(ex).split())}")
    ops = batch.get("ops") if isinstance(batch, dict) else None
    if not isinstance(ops, list) or not all(isinstance(op, dict) and "op" in op for op in ops):
        raise BatchError(f"batch {batch_path}: `ops` must list the operations, each a mapping with its `op`")
    return batch, ops


def run(batch_path, graph_path, root=None, apply=False, additive=False, today=None):
    batch, ops = read_batch(batch_path)
    graph_path = Path(graph_path)
    root = where_root(graph_path, root)
    new_text = apply_ops(graph_path.read_text(encoding="utf-8"), ops)
    if additive:
        with tempfile.TemporaryDirectory() as d:
            copy = _fixed_copy(d, new_text)
            lg0, _ = logic_of(graph_path, root)
            lg1, data1 = logic_of(copy, root)
        before, after = outcomes(lg0), outcomes(lg1)
        moved_ids = {k[0] for k in set(before) | set(after) if before.get(k, "absent") != after.get(k, "absent")}
        level = review_level(ops, moved_ids, {n["id"]: n for n in data1["nodes"]})
        if level != "A":
            raise BatchError(f"--additive refused: the preview reads this batch as review {level}, not A "
                             f"({REVIEW_TEXT[level]})")
    if apply:
        graph_path.write_text(new_text, encoding="utf-8")
        res, nodes, _ = lint_file(graph_path, root, today)   # before the fix: L-6 names the changed statements
        drifted = res.drifted
        fix_fingerprints(graph_path, nodes)
        res, nodes, edges = lint_file(graph_path, root, today)
        print(f"applied {len(ops)} operations to {graph_path.name} and refreshed fingerprints")
        print("   " + (f"statements changed: {', '.join(drifted)}" if drifted else "no statement changed"))
        print("   " + summary_lines(res, len(nodes), len(edges))[-1])
        return 1 if res.errors else 0
    with tempfile.TemporaryDirectory() as d:
        copy = _fixed_copy(d, new_text)
        res, nodes, edges = lint_file(copy, root, today)
        verdict = [f"ERROR {e}" for e in res.errors] + [summary_lines(res, len(nodes), len(edges))[-1]]
        print(f"batch {batch.get('name', batch_path)}: {len(ops)} operations")
        print("1. the lint on the changed copy:\n   " + "\n   ".join(verdict))
        lg0, data0 = logic_of(graph_path, root)
        lg1, data1 = logic_of(copy, root)
        before, after = outcomes(lg0), outcomes(lg1)
        moved = moved_outcomes(before, after)
        print_moved(moved)
        level = review_level(ops, set(moved), {n["id"]: n for n in data1["nodes"]})
        print(f"   {REVIEW_TEXT[level]}")
        occasions = review_occasions(before, after)
        if occasions:
            print(f"   review occasions: {len(occasions)} node(s) newly hold where a threat is undefended")
            for n, es in sorted(occasions.items()):
                print(f"     {n:<24} on {', '.join(es)}")
        print_review_owed(rest_on_new_holds(before, after, lg1), after)
        if lg0.stale or lg1.stale:
            print(f"   stale evidence (keeps its bound, reaches no place): before "
                  f"{', '.join(sorted(lg0.stale)) or 'none'}; after {', '.join(sorted(lg1.stale)) or 'none'}")
        print_contradictions(ops, contradictions(lg0, data0), contradictions(lg1, data1))
        print("3. what each change leaves missing: the links it removes, sets aside, or leaves pointing at a node it "
              "retires; the nodes it touches that W12 lists (a chosen decision that states no premise)")
        print_missing(*missing(ops, data0, data1))
        print_reach_of_new(ops, lg1, data1)
        if batch.get("whatif", True) is False:
            r0 = {n: lg0.needs_satisfier(n) for n in lg0.live}
            r1 = {n: lg1.needs_satisfier(n) for n in lg1.live}
            differ = sorted(n for n in r0.keys() | r1.keys() if r0.get(n) != r1.get(n))
            print(f"4. the engine's reading of each live node (needs a satisfier or not): {len(r0)} before, "
                  f"{len(r1)} after; differ on {differ or 'none'}")
        else:
            print("4. --what-if on the changed copy, for each node the batch touches")
            for nid in touched(ops):
                if nid not in res.byid:
                    continue
                body = [f"=== WHAT-IF: {nid} is revised/retired ===", f"    ({res.byid[nid]['statement']})"]
                body += report_cascade(res.logic, [nid])
                print("   " + "\n   ".join(body))
        print_sweep(set(moved), data0, data1, root)
    return 0


def actual(rev, graph_path):
    """The change a past batch made: outcomes on every place, the graph file at a git revision against the working
    file, printed as the preview prints its section 2, so the two can be compared line by line. A version 1 file at
    the revision is read through the converter. REV is a commit, or a date (the last commit on or before it); one that
    does not resolve, a graph file git does not hold there, or one that cannot be read, is refused plainly (exit 2)."""
    from .history import as_version_2, resolve_rev
    graph_path = Path(graph_path).resolve()
    top = Git(graph_path.parent).top()
    if not top:
        print(f"actual: {graph_path.name} is not inside a git repository", file=sys.stderr)
        return 2
    git = Git(top)
    rel = graph_path.relative_to(Path(top).resolve()).as_posix()
    try:
        sha, _ = resolve_rev(git, rev)
    except ValueError as ex:
        print(f"actual: {ex}", file=sys.stderr)
        return 2
    code, old_text = git("show", f"{sha}:{rel}")
    if code != 0:
        print(f"actual: {rel} did not exist at {sha[:10]}", file=sys.stderr)
        return 2
    try:
        with tempfile.TemporaryDirectory() as d:
            old = Path(d) / "graph.yml"
            old.write_text(old_text, encoding="utf-8")
            data, _ = as_version_2(read_graph_file(old))
        lg1, _ = logic_of(graph_path, graph_path.parent)
    except yaml.YAMLError as ex:
        print(f"actual: a graph file cannot be read: {' '.join(str(ex).split())}", file=sys.stderr)
        return 2
    lg0 = read_as_logic(data["meta"], data["nodes"], data["edges"], root=graph_path.parent, rev=sha)
    print_moved(moved_outcomes(outcomes(lg0), outcomes(lg1)))
    return 0


def capture(fn, *a, **kw):
    """Run fn and return (its result, what it printed)."""
    buf = io.StringIO()
    with redirect_stdout(buf):
        r = fn(*a, **kw)
    return r, buf.getvalue()
