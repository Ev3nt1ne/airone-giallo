"""The lint: the graph file's form, checked rule by rule. Whether a node holds is the engine's, reported apart.

Errors make the file unreadable or the argument wrong in form, and block (exit 1). Warnings never block: each code is
one count line, and `--list CODE` names its nodes.

Rule index (the full text is in docs/spec-graph.md):
  errors    L-1 grammar, uniqueness, statuses, families, endpoints, `retired_by`   L-2 no prefix is a prefix of another
            L-3 an assumption argued from premises names them    L-6 fingerprint drift    L-7 no circular argument
            L-8 meta.orphan_ok entries    L-9 an assumption taken as given is dated and watched
            W0 a family joins the kinds its rows allow    W1 domains    W2 a premise covers its user's places
            W4 a decision serves something    W6 evidence measured on a stand-in has a bridge    W7 orphan_exempt kinds
            W10 kinds and attributes    W11 `where` resolves
            W13 a `contradicts` link counting nowhere, or evidence both backing and contradicting one node
            W14 an evidence record that cannot be read, or names a commit the repository does not hold or a path
            absent at its commit
  warnings  L-6 no fingerprint yet   L-8 orphans   L-9 past its watch   W5 an active assertion argued from its
            premises that no evidence checks   W7 an exemption left over   W10 an attribute the method asks for is
            missing, or a field no tool reads (unknown, or on a kind that does not carry it)   W11 `where` names
            no document   W12 a chosen decision with no premise   W15 a requirement or goal serving nothing   W16 a
            threat aimed at a node that is not a leaf   and the evidence line: stale, not checkable, no record
"""
import datetime
import re
from pathlib import Path

from . import evidence as evidence_records
from .engine import Logic, build_indexes, edge_verb, grid_of, node_domains
from .places import DomainError
from .graph_file import GONE, fingerprint
from .schema import ASSERTIONS, CARRIED, CLOSED, ENUMS, FAMILIES, KINDS, NODE_FIELDS, RENAMED, REQUIRED, STATUSES, \
    family_allows, kinds_in
from .where import Forms, check_where

WARNING_TITLES = {
    "L-6": "node(s) with no fingerprint yet (run --fix)",
    "L-8": "orphan node(s), or meta.orphan_ok entries that have an edge now",
    "L-9": "assumption(s) taken as given, past their watch",
    "W5": "active assertion(s) argued from their premises that no evidence checks",
    "W7": "kind(s) in meta.orphan_exempt with no orphan left",
    "W10": "node(s) missing an attribute the method asks for, or carrying a field no tool reads",
    "W11": "node(s) whose `where` names no document",
    "W12": "chosen decision(s) with no premise, or meta.premise_ok entries to fix",
    "W15": "requirement(s) or goal(s) serving nothing",
    "W16": "threat(s) aimed at a node that is not a leaf (a refinement is missing)",
}
EVIDENCE_LISTS = ("stale", "unchecked", "unrecorded")

# the method's diagnostics: a link a family refuses, read as the modelling mistake it usually is
DIAGNOSIS = {
    ("obstructs", "goal"): "a threat on a goal: a refinement is missing, a requirement or an agent assumption under it",
    ("obstructs", "objective"): "a threat on the objective: aim it at the requirement or agent assumption it defeats",
    ("obstructs", "decision"): "a threat on a decision: aim it at what the decision serves and make the decision its "
                               "defender; or, if the decision is wrong, that is evidence (`contradicts`)",
    ("obstructs", "assumption"): "a threat on a world assumption: if someone can make it false it is about an agent; "
                                 "if no one can, it is evidence",
    ("requires", "goal"): "a goal as a premise of a footing node is inverted: the node serves the goal",
    ("requires", "objective"): "nothing rests on the objective: things serve it",
    ("requires", "evidence"): "evidence as a premise: write the claim it supports; the evidence backs that claim",
    ("satisfies", "evidence"): "evidence as a satisfier: write the claim it supports; the evidence backs that claim",
    ("backs", "objective"): "evidence on the objective: aim it at the goal it validates",
    ("contradicts", "objective"): "evidence on the objective: aim it at the goal it validates",
    ("defends", "goal"): "defenders are footing only: a requirement, a decision or an assumption",
    ("defends", "objective"): "defenders are footing only: a requirement, a decision or an assumption",
}


class Result:
    def __init__(self, **kw):
        self.__dict__.update(kw)

    @property
    def warning_count(self):
        return sum(len(v) for v in self.warnings.values()) + len(self.evidence["stale"]) \
            + len(self.evidence["unrecorded"])


def id_pattern(meta):
    """The ID grammar from meta: `PREFIX-NN` for numbered prefixes (`id_digits`, default 2 to 3 digits),
    `PREFIX-slug` for the prefixes in `slug_prefixes`."""
    lo, hi = (meta.get("id_digits") or [2, 3])[:2]
    slugs = set(meta.get("slug_prefixes", []) or [])
    numbered = [p for p in meta.get("prefixes", []) or [] if p not in slugs]
    parts = []
    if numbered:
        parts.append(r"^(" + "|".join(numbered) + r")-[0-9]{" + f"{lo},{hi}" + r"}$")
    if slugs:
        parts.append(r"^(" + "|".join(sorted(slugs)) + r")-[a-z0-9][a-z0-9-]*$")
    return re.compile("|".join(parts) if parts else r"(?!)")


def a_(word):
    """The word with its indefinite article."""
    return f"{'an' if str(word)[:1] in 'aeiou' else 'a'} {word}"


def has_premise(nid, out, byid):
    """Does the node require some footing (a `needs-all` link to anything but an open)?"""
    return any(f == "needs-all" and to in byid and byid[to].get("kind") != "open" for f, to in out.get(nid, []))


def unpremised(meta, nodes, edges):
    """W12's list: the live decisions that state no premise and that meta.premise_ok does not excuse, sorted."""
    byid, out, _ = build_indexes(nodes, edges)
    ok = meta.get("premise_ok") if isinstance(meta.get("premise_ok"), dict) else {}
    return sorted(n["id"] for n in nodes if n.get("kind") == "decision" and n.get("status", "active") not in GONE
                  and n["id"] not in ok and not has_premise(n["id"], out, byid))


def live_links(edges, byid, live):
    """(from, verb, to, edge) for every edge between two live nodes whose verb the method gives."""
    out = []
    for e in edges:
        if e.get("from") in live and e.get("to") in live:
            v = edge_verb(byid, e)
            if v:
                out.append((e["from"], v, e["to"], e))
    return out


def check_schema(meta, nodes, edges, byid, errors, warn):
    """W0, W1, W2, W4, W6, W10. Returns (grid, {id: domain})."""
    grid = grid_of(meta)
    used = set(kinds_in(meta))
    live_nodes = [n for n in nodes if n.get("status", "active") not in GONE]
    live = {n["id"] for n in live_nodes}
    dom = node_domains(nodes, grid, errors)
    links = live_links(edges, byid, live)
    out_v, in_v = {}, {}
    for a, v, b, _ in links:
        out_v.setdefault(a, []).append((v, b))
        in_v.setdefault(b, []).append((v, a))

    # W10: every live node has a kind of the profile; attributes are on the kind that carries them, with a value the
    # method allows; `support` (assumption) and `missing` (open) are read by the engine, the others only by people.
    # A field the method does not know, or a free attribute on a kind that does not carry it, is read by no tool: a
    # light warning, so a misspelt attribute is seen, and a field nothing reads never blocks; a renamed field (`system`,
    # now `stand_in`) says its new name and is never read as it. An evidence's `source` is one of a closed list
    for n in live_nodes:
        nid, k = n["id"], n.get("kind")
        if k not in used:
            errors.append(f"W10 {nid} has no kind, or one not in meta.kinds: {k}")
            continue
        for attr in n:
            if attr in RENAMED:
                warn("W10", nid, f"{nid} carries `{attr}`, which is now `{RENAMED[attr]}`: it is not read as "
                                 f"`{RENAMED[attr]}`, and no tool reads it (rename the field)")
            elif attr not in NODE_FIELDS:
                warn("W10", nid, f"{nid} carries `{attr}`, a field the method does not know: no tool reads it "
                                 "(a misspelt attribute?)")
            elif attr in CARRIED and k not in CARRIED[attr]:
                warn("W10", nid, f"{nid} is {a_(k)}, which carries no `{attr}`: no tool reads it there")
            elif attr in CLOSED and n[attr] not in CLOSED[attr]:
                errors.append(f"W10 {nid}'s `{attr}` is {n[attr]!r}; one of {', '.join(CLOSED[attr])}")
        for attr, (carrier, values) in ENUMS.items():
            if attr in n and k != carrier:
                errors.append(f"W10 {nid} is {a_(k)}, which carries no `{attr}`")
            elif attr in n and n[attr] not in values:
                errors.append(f"W10 {nid}'s `{attr}` is {n[attr]!r}; one of {', '.join(values)}")
        if k == "assumption" and n.get("support") == "satisfier" and n.get("about") == "world":
            errors.append(f"W10 {nid} is about the world and argued from a satisfier: only an agent's behaviour can "
                          "be brought about (`about: agent`), a world assumption is given or argued from premises")
        for attr in REQUIRED.get(k, ()):
            if attr not in n:
                if attr in ("support", "missing"):
                    errors.append(f"W10 {nid} is {a_(k)} with no `{attr}`, which the engine reads")
                else:
                    warn("W10", nid, f"{nid} is {a_(k)} with no `{attr}`")

    # W0: every link joins kinds its family's rows allow; `needs-one` ends at a node whose base is a satisfier; a
    # link's domain lies within its source's
    for e in edges:
        a, b = byid.get(e.get("from")), byid.get(e.get("to"))
        if a is None or b is None or e.get("family") not in FAMILIES:
            continue
        v = edge_verb(byid, e)
        if not family_allows(meta, e["family"], a, b):
            # read by the target's kind; a satisfier and a defender by their source's
            diag = DIAGNOSIS.get((v, a.get("kind") if v in ("satisfies", "defends") else b.get("kind")))
            errors.append(f"W0 {e['family']} ({v or 'no verb'}) may not join {a_(a.get('kind'))} to "
                          f"{a_(b.get('kind'))}: {e['from']} -> {e['to']}" + (f" — {diag}" if diag else ""))
        if v == "satisfies" and b.get("kind") == "assumption" and b.get("support") != "satisfier":
            errors.append(f"W0 {e['from']} satisfies {e['to']}, whose support is not `satisfier`: the engine would "
                          "not read it")
        if "domain" in e:
            try:
                ed = grid.domain(e["domain"])
            except DomainError as ex:
                errors.append(f"W0 edge {e['from']} -> {e['to']} has an unreadable domain: {ex}")
                continue
            src = dom.get(e["from"])
            if src is None or not ed <= src:
                errors.append(f"W0 edge {e['from']} {e['family']} {e['to']}: its domain is not within "
                              f"{e['from']}'s")

    # W1: where there are axes, every node but the objective has a domain; the objective, none
    for n in live_nodes:
        k = n.get("kind")
        if k == "objective" and "domain" in n:
            errors.append(f"W1 {n['id']} is an objective, which holds everywhere and carries no domain")
        elif k in KINDS and k != "objective" and "domain" not in n and grid.axes:
            errors.append(f"W1 {n['id']} has no domain: every {k} says where it holds")

    # W2: X requires P => every place of the link's domain is covered by P's
    for e in edges:
        if edge_verb(byid, e) != "requires":
            continue
        try:
            dx = grid.domain(e["domain"]) if "domain" in e else dom.get(e["from"])
        except DomainError:
            continue
        dy = dom.get(e["to"])
        if dx is None or dy is None:
            continue
        bad = sorted(x for x in dx if not grid.covers(dy, x))
        if bad:
            errors.append(f"W2 {e['from']} requires {e['to']}, which does not hold on {', '.join(bad)}")

    # W4: every decision serves something: it satisfies a node or defends against a threat
    for n in live_nodes:
        if n.get("kind") == "decision" and not any(v in ("satisfies", "defends") for v, _ in out_v.get(n["id"], [])):
            errors.append(f"W4 {n['id']} serves nothing: a decision says what it satisfies or defends")

    # W6: evidence that backs or contradicts, and names a `stand_in` (what it was measured on, not the places it
    # reports on), requires a bridge covering its places: an assertion that says the stand-in stands for them.
    # Evidence that names no stand-in measured its own places, and needs no bridge for them
    for n in live_nodes:
        nid = n["id"]
        if n.get("kind") != "evidence" or not n.get("stand_in") or \
                not any(v in ("backs", "contradicts") for v, _ in out_v.get(nid, [])):
            continue
        bridges = [to for v, to in out_v.get(nid, []) if v == "requires" and byid[to].get("kind") in ASSERTIONS]
        if not any(nid not in dom or (to in dom and dom[nid] <= dom[to]) for to in bridges):
            errors.append(f"W6 {nid} was measured on {n['stand_in']!r} and requires no bridge covering its places: "
                          "an assertion that this stand-in stands for them")
    return grid, dom, links


def run_lint(meta, nodes, edges, *, root, today=None, fixing=False, rev=None):
    """Every check. Returns a Result with errors, warnings ({code: [(id, message)]}), evidence (the records),
    drifted, logic, grid, dom, byid."""
    byid, out, inc = build_indexes(nodes, edges)
    errors, warnings = [], {}

    def warn(code, nid, text):
        warnings.setdefault(code, []).append((nid, text))

    # L-1: the file's version, ID grammar, uniqueness, statuses, `retired_by`, families, endpoints
    if meta.get("version") != 2:
        errors.append(f"L-1 meta.version is {meta.get('version')!r}: this tool reads version 2 "
                      "(a version 1 file: specgraph convert)")
    slugs = set(meta.get("slug_prefixes", []) or [])
    prefixes = list(meta.get("prefixes", []) or [])
    id_re = id_pattern(meta)
    seen = set()
    for n in nodes:
        if not id_re.match(str(n["id"])):
            errors.append(f"L-1 bad id grammar: {n['id']}")
        if n["id"] in seen:
            errors.append(f"L-1 duplicate id: {n['id']}")
        seen.add(n["id"])
        if n.get("status", "active") not in STATUSES:
            errors.append(f"L-1 bad status on {n['id']}: {n.get('status')} (one of {', '.join(STATUSES)})")
        if "retired_by" in n:
            rb = n["retired_by"]
            if n.get("status") != "retired":
                errors.append(f"L-1 {n['id']} names `retired_by` and is not retired")
            elif not isinstance(rb, str) or rb not in byid or rb == n["id"]:
                errors.append(f"L-1 {n['id']}'s `retired_by` does not name another node: {rb!r}")
    for e in edges:
        if "type" in e:
            errors.append(f"L-1 edge with a `type` (a version 1 link; version 2 stores its family): {e}")
        elif e.get("family") not in FAMILIES:
            errors.append(f"L-1 bad family: {e} (one of {', '.join(FAMILIES)})")
        for end in (e.get("from"), e.get("to")):
            if end not in byid:
                errors.append(f"L-1 dangling edge endpoint: {end} in {e}")
    for p_ in slugs - set(prefixes):
        errors.append(f"L-1 meta.slug_prefixes names {p_}, which is not in meta.prefixes")

    # L-2: prefix closure (no prefix is a prefix of another)
    for a in prefixes:
        for b in prefixes:
            if a != b and b.startswith(a):
                errors.append(f"L-2 prefix collision: {a} prefixes {b}")

    live_nodes = [n for n in nodes if n.get("status", "active") not in GONE]

    # L-3: an assumption argued from its premises names them
    for n in live_nodes:
        if n.get("kind") == "assumption" and n.get("support") == "premises" and not any(
                f == "needs-all" and byid.get(to, {}).get("kind") != "open" for f, to in out.get(n["id"], [])):
            errors.append(f"L-3 {n['id']} is argued from its premises and states none (no premise it requires)")

    # L-6: fingerprint drift
    drifted = []
    for n in nodes:
        fp = fingerprint(n["statement"])
        if "fingerprint" in n and str(n["fingerprint"]) != fp:
            drifted.append(n["id"])
        elif "fingerprint" not in n and not fixing:
            warn("L-6", n["id"], f"{n['id']} has no fingerprint (run --fix)")
    if drifted:
        errors.append(f"L-6 {len(drifted)} node(s) changed — re-review the cascade above, then run --fix")

    # L-8: orphans (no edge at all), a warning; single nodes in meta.orphan_ok with a reason; kinds in
    # meta.orphan_exempt while they are being linked (W7)
    ok = meta.get("orphan_ok") or {}
    for nid, why in ok.items():
        if nid not in byid:
            errors.append(f"L-8 meta.orphan_ok names {nid}, which is not a node")
        elif not str(why or "").strip():
            errors.append(f"L-8 meta.orphan_ok gives {nid} no reason")
        elif nid in out or nid in inc:
            warn("L-8", nid, f"{nid} has an edge now: remove it from meta.orphan_ok")
    exempt = set(meta.get("orphan_exempt", []) or [])
    for n in live_nodes:
        nid = n["id"]
        if nid not in out and nid not in inc and nid not in ok and n.get("kind") not in exempt:
            warn("L-8", nid, f"orphan node: {nid}")
    for k in sorted(exempt):
        if k not in KINDS:
            errors.append(f"W7 meta.orphan_exempt names {k}, which is not a kind")
        elif not any(n.get("kind") == k and n["id"] not in ok and n["id"] not in out and n["id"] not in inc
                     for n in live_nodes):
            warn("W7", k, f"{k} has no orphan left: remove it from meta.orphan_exempt")

    # L-9: an assumption taken as given carries the date it was last confirmed and how many days it may go unchecked
    today = today or datetime.date.today()
    for n in live_nodes:
        if n.get("kind") != "assumption" or n.get("support") != "given":
            continue
        dates = evidence_records.review_dates(n.get("reviewed"), n.get("watch"))
        if dates is None:
            errors.append(f"L-9 {n['id']} is taken as given and needs `reviewed: YYYY-MM-DD` and `watch: <days>`")
            continue
        rv, due = dates
        if today > due:
            warn("L-9", n["id"], f"{n['id']} last reviewed {rv}, due {due}: is it still true of the world?")

    # W11: `where` resolves under root
    forms = Forms(meta)
    for n in live_nodes:
        problems, named = check_where(n.get("where", ""), root, forms)
        if not named:
            warn("W11", n["id"], f"{n['id']}: `where` names no document: {n.get('where')!r}")
        for kind_, tok in problems:
            what = {"file": "names a document that does not resolve",
                    "section": "cites a section no heading starts with",
                    "id": "cites an ID the document does not contain"}[kind_]
            errors.append(f"W11 {n['id']}: `where` {what}: {tok} (in {n.get('where')!r})")

    grid, dom, links = check_schema(meta, nodes, edges, byid, errors, warn)
    out_v, in_v = {}, {}
    for a, v, b, _ in links:
        out_v.setdefault(a, []).append((v, b))
        in_v.setdefault(b, []).append((v, a))

    # the evidence's records (W14, and the evidence line)
    rec = evidence_records.records(nodes, root, today, rev)
    for nid, text in rec["errors"]:
        errors.append(f"W14 {nid} {text}")
    logic = Logic(meta, nodes, edges, byid, grid, dom, rec["stale"])

    # W12: a chosen decision that states no premise; meta.premise_ok excuses one node, with its reason
    premise_ok = meta.get("premise_ok") or {}
    if not isinstance(premise_ok, dict):
        warn("W12", "meta", f"meta.premise_ok is not a mapping of ID to reason: {premise_ok!r}")
    else:
        for nid, why in premise_ok.items():
            if nid not in byid:
                warn("W12", nid, f"meta.premise_ok names {nid}, which is not a node")
            elif not isinstance(why, str) or not why.strip():
                warn("W12", nid, f"meta.premise_ok gives {nid} no reason")
            elif byid[nid].get("kind") != "decision" or has_premise(nid, out, byid):
                warn("W12", nid, f"meta.premise_ok excuses {nid}, which is not a decision without a premise")
    for nid in unpremised(meta, nodes, edges):
        warn("W12", nid, f"{nid}: a chosen decision that states no premise")

    # W5: an active assertion argued from its premises (an assumption with `support: premises`, or a goal argued from
    # its sub-goals) that no evidence checks: no live evidence backs or contradicts it; asked where the profile has
    # evidence. A `candidate` is asserted, not yet adopted, and is not asked.
    if "evidence" in kinds_in(meta):
        checked = {b for a, v, b, _ in links if v in ("backs", "contradicts")}
        for n in live_nodes:
            nid = n["id"]
            derived = (n.get("kind") == "assumption" and n.get("support") == "premises") or (
                n.get("kind") == "goal" and nid in logic.and_refined)
            if derived and n.get("status", "active") == "active" and nid not in checked:
                warn("W5", nid, f"{nid}: {a_(n['kind'])} argued from its premises that no evidence checks")

    # W13: a `contradicts` link that counts on no place; evidence that both backs and contradicts one node
    for a, v, b, _ in links:
        if v == "contradicts" and not any((a, b) in logic.at(e)[1].get("contradicts", []) for e in logic.elements):
            errors.append(f"W13 {a} contradicts {b} on no place (their places do not meet)")
    pairs = {(a, v, b) for a, v, b, _ in links}
    for a, v, b in sorted(pairs):
        if v == "backs" and (a, "contradicts", b) in pairs:
            errors.append(f"W13 {a} both backs and contradicts {b}")

    # W15: a requirement or goal that serves nothing: it satisfies nothing, defends nothing and nothing requires it
    # (asked only where the profile has something for it to serve)
    used = set(kinds_in(meta))
    asked = {"requirement"} if "goal" in used else set()
    asked |= {"goal"} if "objective" in used else set()
    for n in live_nodes:
        nid = n["id"]
        if n.get("kind") in asked and not any(v in ("satisfies", "defends") for v, _ in out_v.get(nid, [])) \
                and not any(v == "requires" for v, _ in in_v.get(nid, [])):
            warn("W15", nid, f"{nid}: {a_(n['kind'])} that serves nothing (satisfies nothing, defends nothing, "
                             "and nothing requires it)")

    # W16: a threat aimed at a node that is not a leaf: a goal, a node refined into required requirements or goals,
    # or one satisfied by something other than a decision
    for a, v, b, _ in links:
        if v != "obstructs":
            continue
        refined = byid[b].get("kind") == "goal" or any(
            v2 == "requires" and byid[t].get("kind") in ("requirement", "goal") for v2, t in out_v.get(b, [])) or any(
            v2 == "satisfies" and byid[s].get("kind") != "decision" for v2, s in in_v.get(b, []))
        if refined:
            warn("W16", a, f"{a} obstructs {b}, which is refined further: aim it at the leaf it defeats")

    # L-7: no circular argument, place by place; a node depends on what it requires, on what satisfies it, on the
    # defenders of the threats that obstruct it, and on the evidence that contradicts it (which depends on what it
    # requires)
    cycles = {}
    for el in logic.elements:
        _, rel = logic.at(el)
        dep = {}
        for frm, to in rel.get("requires", []):
            dep.setdefault(frm, []).append(to)
        for frm, to in rel.get("satisfies", []):
            dep.setdefault(to, []).append(frm)
        for frm, to in rel.get("contradicts", []):
            dep.setdefault(to, []).append(frm)
        defenders = {}
        for frm, to in rel.get("defends", []):
            defenders.setdefault(to, []).append(frm)
        for frm, to in rel.get("obstructs", []):
            dep.setdefault(to, []).extend(defenders.get(frm, []))
        color = {}

        def dfs(u, stack):
            color[u] = 1
            stack.append(u)
            for w in dep.get(u, []):
                if color.get(w) == 1:
                    cyc = stack[stack.index(w):] + [w]
                    cycles.setdefault(frozenset(cyc), (cyc, set()))[1].add(el)
                elif not color.get(w):
                    dfs(w, stack)
            stack.pop()
            color[u] = 2
        for u in list(dep):
            if not color.get(u):
                dfs(u, [])
    for cyc, els in cycles.values():
        errors.append(f"L-7 circular argument: {' -> '.join(cyc)} (on {', '.join(sorted(els))})")

    return Result(errors=errors, warnings=warnings, evidence=rec, drifted=drifted, logic=logic, grid=grid, dom=dom,
                  byid=byid)


def engine_summary(logic):
    """How many assertions fail (and how many of those are contradicted by evidence, named), or are not argued yet, on
    some place (and how many of those their own evidence alone holds back on some place, named: `Logic.held_back`);
    how many threats are undefended, or defended only on credit, there. A name list is printed only where its count
    is not zero."""
    fails, open_, contra, held, undefended, credit = set(), set(), set(), set(), set(), set()
    for e in logic.elements:
        held |= logic.held_back(e)
        for n in logic.at(e)[0]:
            o = logic.outcome(n, e)
            if o == "fails":
                fails.add(n)
                if logic.contradicted(n, e)[0]:
                    contra.add(n)
            elif o == "not argued yet":
                open_.add(n)
            elif o == "undefended":
                undefended.add(n)
            elif o == "defended on credit":
                credit.add(n)

    def named(ids):
        return f": {', '.join(sorted(ids))}" if ids else ""
    held -= fails
    return (f"{len(fails)} assertion(s) fail somewhere ({len(contra)} contradicted by evidence{named(contra)}), "
            f"{len(open_ - fails)} more not argued yet somewhere"
            + (f" ({len(held)} held back by their evidence{named(held)})" if held else "")
            + f"; {len(undefended)} threat(s) undefended somewhere, {len(credit - undefended)} more defended on credit "
            "somewhere")


def short_places(logic, nid, elems):
    """The places of a report line, written short: only those in the node's own domain when there are any; every
    cell as "every cell"; with two axes or more, every cell of one first-axis value as `V.*`."""
    own = logic.dom.get(nid)
    shown = (elems & own) if own and elems & own else elems
    cells = shown & logic.cells
    rest = sorted(shown - cells)
    if cells == logic.cells:
        return ", ".join(["every cell"] + rest)
    axes = logic.grid.axes
    if len(axes) < 2:
        return ", ".join(sorted(cells) + rest)
    per_value = len(logic.cells) // len(axes[0].values)
    words = []
    for v in sorted(axes[0].values):
        mine = {c for c in cells if c.split(".")[0] == v}
        if mine and len(mine) == per_value:
            words.append(v + ".*" * (len(axes) - 1))
        else:
            words += sorted(mine)
    return ", ".join(words + rest)


CASCADE_TITLES = (
    ("fails", "fail there: re-review them (the loss spreads)"),
    ("unargued", "are not argued yet there, a hole to fill and not a failure: re-review them (the loss spreads)"),
    ("warned", "still hold, on fewer legs: warning (stops there)"),
    ("flagged", "flagged for re-review (stops there): lost backing, or what they rest on, await or are contradicted "
                "by changed"),
    ("lifted", "come to hold, or to be not argued yet, where they did not: re-review (nothing fails through this)"),
    ("before", "rest on it but did not hold there before the change (not counted)"),
)


def report_cascade(logic, start_ids, elements=None):
    """The cascade report, as lines."""
    lines = []
    found = logic.what_if(set(start_ids), elements)
    for nid, reasons in found["start"].items():
        for reason, elems in reasons.items():
            lines.append(f"  note: {nid}, on {short_places(logic, nid, elems)}: {reason}")
    if not any(v for k, v in found.items() if k != "start"):
        if found["start"]:
            lines.append("  cascade: nothing changes downstream — where something rests on it, it does not hold now")
        else:
            lines.append("  cascade: nothing downstream — no assertion rests on this node")
        return lines
    lines.append(f"  cascade: {len(found['fails'])} node(s) {CASCADE_TITLES[0][1]}:")
    for key, title in CASCADE_TITLES:
        if key != "fails":
            if not found[key]:
                continue
            lines.append(f"  {len(found[key])} node(s) {title}:")
        for nid, reasons in found[key].items():
            for reason, elems in reasons.items():
                lines.append(f"    {nid:<22} [{reason}] on {short_places(logic, nid, elems)}")
            lines.append(f"    {'':<22}  \"{logic.byid[nid]['statement']}\"")
    return lines


def what_if_lines(res, target):
    """--what-if from a node or from a place token: (lines, exit code or None)."""
    logic, byid, grid, dom = res.logic, res.byid, res.grid, res.dom
    if target in byid:
        return ([f"\n=== WHAT-IF: {target} is revised/retired ===", f"    ({byid[target]['statement']})"]
                + report_cascade(logic, [target])), None
    try:
        elems = grid.domain([target])
    except DomainError as ex:
        return [f"not a node and not a place: {target} ({ex})"], 2
    every = grid.everywhere()
    start = [nid for nid, d in dom.items() if any(grid.covers(d, x) for x in elems)]
    specific = [nid for nid in start if not every <= dom[nid]]
    general = [nid for nid in start if every <= dom[nid]]
    lines = [f"\n=== WHAT-IF: what we believe about {target} changes ===",
             f"  holding there ({len(specific)} specific, {len(general)} on every cell):"]
    for nid in specific:
        lines.append(f"    {nid:<22} {byid[nid]['statement'][:100]}")
    if general:
        lines.append(f"    on every cell: {', '.join(general)}")
    if not start:
        lines.append("    (no node carries a domain covering it yet)")
    else:
        lines += report_cascade(logic, start, sorted(elems))
    return lines, None


def evidence_line(res):
    """One line on the evidence's records, or None where the graph has no evidence."""
    logic = res.logic
    if not any(logic.kind(n) == "evidence" for n in logic.live):
        return None
    ev = res.evidence
    return (f"  evidence: {len(ev['stale'])} stale (keeps its bound, reaches no place), "
            f"{len(ev['unchecked'])} not checkable here, "
            f"{len(ev['unrecorded'])} with no record (--list stale, --list unchecked, --list unrecorded)")


def summary_lines(res, n_nodes, n_edges, prog="lint"):
    lines = [f"\n{n_nodes} nodes, {n_edges} edges"]
    lines += [f"  ERROR {e}" for e in res.errors]
    for code in WARNING_TITLES:
        if res.warnings.get(code):
            lines.append(f"  WARN  {code} {len(res.warnings[code])} {WARNING_TITLES[code]} (--list {code})")
    ev = evidence_line(res)
    if ev:
        lines.append(ev)
    lines.append(f"  engine (computed, not warnings): {engine_summary(res.logic)}")
    lines.append(f"{prog}: {len(res.errors)} error(s), {res.warning_count} warning(s)")
    return lines


def list_lines(res, code):
    """`--list CODE`: the warning's nodes, one line each; (lines, exit code or None)."""
    if code in EVIDENCE_LISTS:
        ev = res.evidence[code]
        items = sorted(ev.items()) if isinstance(ev, dict) else [(nid, "") for nid in sorted(ev)]
        return [f"{code}: {len(items)}"] + [f"  {nid}" + (f": {why}" if why else "") for nid, why in items], None
    if code not in WARNING_TITLES:
        return [f"--list takes a warning code ({', '.join(WARNING_TITLES)}) or one of {', '.join(EVIDENCE_LISTS)}: "
                f"{code}"], 2
    items = res.warnings.get(code, [])
    return [f"{code} {WARNING_TITLES[code]}: {len(items)}"] + [f"  {code} {text}" for _, text in items], None


def where_root(graph_path, root=None):
    return Path(root).resolve() if root else Path(graph_path).resolve().parent


ASSERTION_KINDS = ASSERTIONS   # for readers of the engine's vocabulary
