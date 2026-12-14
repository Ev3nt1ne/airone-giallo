"""Convert a version 1 graph file to version 2, and report what could not be carried over unchanged.

Version 1 stored each link by its relation (`type: requires`); version 2 stores it by its family and derives the verb.
The kinds change too: an expectation is an assumption about an agent, a version 1 assumption one about the world, a
check is evidence from a test, a question an open that misses an argument; justifications and records leave the
graph (they are prose, listed for the documents). `support` stays on assumptions only: every other kind's base is
fixed by the kind.

Everything the method still has is carried over unchanged (IDs, statements, fingerprints, `where`, domains, `why`,
the places and the project's values in `meta`). What is not, the report lists:
  - the nodes that left the graph, for the documents, each with the assertions it rested on, which the document that
    keeps it cites by ID (a gate's or a milestone's exit criteria stay in the plan; the graph holds only the claims
    they point to);
  - where version 2 may compute another outcome on purpose: a goal, requirement or objective whose version 1 support
    was not `satisfier` (version 2 asks it for a satisfier, unless a goal is refined into required sub-goals, and
    then only where none of those links counts); a goal that waited for a satisfier and requires sub-goals (version
    2 argues it from them, so it may now hold); a decision that needed a satisfier (version 2: chosen); evidence and
    checks, which now bound what they back;
  - the attributes the method asks for that version 1 never had (`settleable`, an evidence's `source`): never
    guessed, the lint lists them (W10);
  - a field version 2 does not know, kept as it was; an evidence's `system` among them, which version 2 calls
    `stand_in` and never reads as it, since version 1's named the places themselves as often as a stand-in;
  - the links no row of the version 2 families allows: written as they were, so the engine reads them as version 1
    did, and the lint reports each (W0) with its diagnosis;
  - the statuses version 2 drops (`suspect`, `open`) and renames (`superseded` -> `retired`).
"""
from pathlib import Path

import yaml

from .graph_file import fingerprint, flow, read_graph_file, scalar
from .schema import KINDS, NODE_FIELDS, RENAMED, family_allows, verb

KIND_MAP = {"expectation": "assumption", "check": "evidence", "question": "open"}
GONE_KINDS = ("justification", "record")
FAMILY_OF = {"requires": "needs-all", "awaits": "needs-all", "satisfies": "needs-one", "mitigates": "attacks",
             "obstructs": "attacks", "contradicts": "attacks", "evidenced-by": "bounds", "verified-by": "bounds"}
REVERSED = ("evidenced-by", "verified-by")      # stored the other way round in version 2: evidence -> assertion
SCHEMA_KEYS = ("version", "profile", "assertion_kinds", "other_kinds", "supports", "domain_kinds", "outside_kinds",
               "relations", "edge_types")
CARRIED_KEYS = ("prefixes", "slug_prefixes", "id_digits", "axes", "where_aliases", "where_forms", "orphan_ok",
                "orphan_exempt", "premise_ok", "sweep_skip")
FIRST_FIELDS = ("id", "kind", "about", "settleable", "support", "source", "missing", "home")


class ConvertError(Exception):
    pass


def profile_meta(name):
    from importlib import resources
    text = resources.files("specgraph").joinpath("profiles", f"{name}.yml").read_text(encoding="utf-8")
    return yaml.safe_load(text)["meta"]


def convert(data):
    """(version 2 data, report) from version 1 data ({meta, nodes, edges}); the report is {section: [lines]}."""
    meta1, nodes1, edges1 = data["meta"], data["nodes"], data["edges"]
    if meta1.get("version") == 2:
        raise ConvertError("the file is already version 2")
    report = {k: [] for k in ("left the graph", "kinds", "outcome may differ", "attributes to state",
                              "links no row allows", "statuses", "could not map", "meta")}
    kind1 = {n["id"]: n.get("kind") for n in nodes1}
    byid1 = {n["id"]: n for n in nodes1}

    # the checks whose every link is a planned one were never built: each becomes the open it is
    planned_only = set()
    for n in nodes1:
        if n.get("kind") == "check":
            links = [e for e in edges1 if e.get("type") == "verified-by" and e.get("to") == n["id"]]
            if links and all(e.get("planned") for e in links):
                planned_only.add(n["id"])

    nodes, removed, counts = [], set(), {}
    and_refined = {n["id"] for n in nodes1 if n.get("kind") == "goal"
                   and any(e.get("type") == "requires" and e.get("from") == n["id"] and kind1.get(e.get("to")) == "goal"
                           for e in edges1)
                   and not any(e.get("type") == "satisfies" and e.get("to") == n["id"] for e in edges1)}
    # a link with no domain of its own counts wherever its source is present; one with its own may leave places
    # where no link to a sub-goal counts, and there version 2 asks the goal for a satisfier
    narrowly_refined = {g for g in and_refined
                        if all(e.get("domain") for e in edges1 if e.get("type") == "requires" and e.get("from") == g
                               and kind1.get(e.get("to")) == "goal")}
    for n in nodes1:
        nid, k = n["id"], n.get("kind")
        if k in GONE_KINDS:
            removed.add(nid)
            rests = sorted(e["to"] for e in edges1 if e.get("from") == nid and e.get("type") == "requires")
            line = f"{nid} ({k}): {n.get('statement', '')} [{n.get('where', '')}]"
            if rests:
                line += f" — rested on {', '.join(rests)}: the document that keeps it cites them by ID"
            report["left the graph"].append(line)
            continue
        m = {key: v for key, v in n.items()}
        new_kind = KIND_MAP.get(k, k)
        if nid in planned_only:
            new_kind = "open"
        if new_kind not in KINDS:
            report["could not map"].append(f"{nid}: kind {k!r} is not one of the method's, kept as it was (W10)")
            nodes.append(m)
            continue
        m["kind"] = new_kind
        sp = m.pop("support", None)
        if new_kind != k:
            counts.setdefault(f"{k} -> {new_kind}", []).append(nid)
        if k == "expectation":
            m["about"] = "agent"
        elif k == "assumption":
            m["about"] = "agent" if sp == "satisfier" else "world"
            if sp == "satisfier":
                report["kinds"].append(f"{nid}: an assumption argued from a satisfier is about an agent "
                                       "(`about: agent`): only an agent's behaviour can be brought about")
        if new_kind == "assumption":
            if sp == "chosen":
                sp = "given"
                report["outcome may differ"].append(f"{nid}: an assumption `chosen` in version 1 is `given` here "
                                                    "(its base is the same); L-9 asks it for `reviewed` and `watch`")
            if sp not in ("given", "premises", "satisfier"):
                report["could not map"].append(f"{nid}: support {sp!r} on an assumption; written as it was (W10)")
            m["support"] = sp
        elif k == "check":
            if nid in planned_only:
                m["missing"] = "evidence"
                report["kinds"].append(f"{nid}: a check whose every link was planned was never built: an open that "
                                       "misses evidence")
            else:
                m["source"] = "test"
        elif k == "question":
            m["missing"] = "argument"
        elif new_kind in ("objective", "requirement") or (new_kind == "goal" and nid not in and_refined):
            if sp not in (None, "satisfier"):
                report["outcome may differ"].append(
                    f"{nid}: a {new_kind} with support `{sp}` in version 1; version 2 asks it for one satisfier, so "
                    "where it had none it is not argued yet (no satisfier yet)")
        elif new_kind == "goal" and sp == "satisfier":
            report["outcome may differ"].append(
                f"{nid}: a goal that waited for a satisfier in version 1 and requires sub-goals; version 2 argues it "
                "from them where one of those links counts (it may now hold)")
        elif new_kind == "goal" and nid in narrowly_refined:
            report["outcome may differ"].append(
                f"{nid}: a goal with support `{sp}` in version 1 that requires sub-goals only through links with "
                "their own domain; version 2 argues it from them where one of those links counts, and elsewhere asks "
                "it for one satisfier (not argued yet where it has none)")
        elif new_kind == "decision" and sp == "satisfier":
            report["outcome may differ"].append(f"{nid}: a decision that needed a satisfier in version 1; a "
                                                "decision is chosen in version 2, and what satisfies it is refused (W0)")
        st = m.get("status")
        if st == "superseded":
            m["status"] = "retired"
            report["statuses"].append(f"{nid}: superseded -> retired")
        elif st in ("suspect", "open"):
            del m["status"]
            homed = m.pop("homed_by", None)
            report["statuses"].append(
                f"{nid}: status `{st}` dropped (active now)" + (f"; it waited on {homed}: to keep the hole, mint an "
                                                                "open (missing: argument, home: that item) it awaits"
                                                                if homed else ""))
        nodes.append({key: m[key] for key in FIRST_FIELDS if key in m}
                     | {key: v for key, v in m.items() if key not in FIRST_FIELDS})
    for label, ids in sorted(counts.items()):
        report["kinds"].insert(0, f"{label}: {len(ids)} ({', '.join(ids)})")
    world = [n["id"] for n in nodes if n.get("kind") == "assumption" and n.get("about") == "world"]
    if world:
        report["kinds"].insert(0, f"assumption -> assumption about the world: {len(world)} ({', '.join(world)})")
    for attr, kind_ in (("settleable", "assumption"), ("source", "evidence")):
        missing = [n["id"] for n in nodes if n.get("kind") == kind_ and attr not in n]
        if missing:
            report["attributes to state"].append(f"`{attr}` on {len(missing)} {kind_}(s): {', '.join(missing)}")
    unknown = {}
    for n in nodes:
        for k in n:
            if k not in NODE_FIELDS:
                unknown.setdefault(k, []).append(n["id"])
    for k, ids in sorted(unknown.items()):
        if k in RENAMED:
            # version 1's `system` named whatever produced the evidence, the places themselves as often as a stand-in:
            # read as `stand_in` it would ask a bridge of evidence that needs none, so it is mapped to nothing
            report["could not map"].append(
                f"`{k}` on {len(ids)} node(s): now `{RENAMED[k]}`, and not read as it: kept as it was, read by no "
                f"tool (W10); where it names a stand-in the evidence was measured on, write it as `{RENAMED[k]}` and "
                f"give the evidence a bridge (W6): {', '.join(ids)}")
            continue
        report["could not map"].append(f"`{k}` on {len(ids)} node(s), a field version 2 does not know: kept as it "
                                       f"was, read by no tool (W10): {', '.join(ids)}")
    if any(n.get("kind") == "evidence" for n in nodes):
        report["outcome may differ"].append("evidence now bounds what it backs: a claim holds only where its backing "
                                            "reaches, and stale evidence keeps its bound and reaches no place")

    # the links
    nodes_by = {n["id"]: n for n in nodes}
    edges, minted = [], {}
    prefixes = list(meta1.get("prefixes") or [])
    digits = (meta1.get("id_digits") or [2, 3])[0]

    def mint_open(check):
        if check not in minted:
            used = {n["id"] for n in nodes}
            i = 1
            while f"OPEN-{i:0{digits}d}" in used:
                i += 1
            oid = f"OPEN-{i:0{digits}d}"
            c = byid1[check]
            o = {"id": oid, "kind": "open", "missing": "evidence",
                 "statement": f"A planned test, not built yet: {c.get('statement', '')}", "where": c.get("where", "")}
            if "domain" in c:
                o["domain"] = c["domain"]
            o["fingerprint"] = fingerprint(o["statement"])
            nodes.append(o)
            nodes_by[oid] = o
            minted[check] = oid
            report["kinds"].append(f"{oid}: minted for the planned links to {check}, an open that misses evidence")
        return minted[check]

    for e in edges1:
        t, a, b = e.get("type"), e.get("from"), e.get("to")
        if a in removed or b in removed:
            continue
        fam = FAMILY_OF.get(t)
        if fam is None:
            report["could not map"].append(f"{a} {t} {b}: no family for the relation `{t}`; dropped")
            continue
        extra = {k: v for k, v in e.items() if k not in ("from", "type", "to", "planned")}
        if t == "verified-by" and e.get("planned"):
            target = b if b in planned_only else mint_open(b)
            new = {"from": a, "family": "needs-all", "to": target}
        elif t in REVERSED:
            new = {"from": b, "family": fam, "to": a}
        else:
            new = {"from": a, "family": fam, "to": b}
        if t in REVERSED and "domain" in extra:
            report["could not map"].append(f"{a} {t} {b}: its domain is kept on the reversed link; the lint asks it "
                                           f"to lie within {b}'s (W0)")
        new.update(extra)
        edges.append((new, f"{a} {t} {b}"))

    # the meta: the version 2 profile's schema, the project's own values carried over
    used_kinds = {n.get("kind") for n in nodes}
    name = meta1.get("profile") if meta1.get("profile") in ("lite", "full") else "full"
    lite = profile_meta("lite")
    if name == "lite" and not used_kinds <= set(lite["kinds"]):
        name = "full"
        report["meta"].append("the graph uses kinds the lite profile leaves out: written with the full profile")
    meta = profile_meta(name)
    for key in CARRIED_KEYS:
        if key in meta1:
            meta[key] = meta1[key]
    if minted and "OPEN" not in prefixes:
        meta["prefixes"] = prefixes + ["OPEN"]
    exempt = []
    for k in meta.get("orphan_exempt") or []:
        k2 = KIND_MAP.get(k, k)
        if k2 in KINDS and k2 not in exempt:
            exempt.append(k2)
    meta["orphan_exempt"] = exempt
    ok = {nid: why for nid, why in (meta.get("orphan_ok") or {}).items() if nid not in removed}
    meta["orphan_ok"] = ok
    for key in meta1:
        if key not in SCHEMA_KEYS and key not in CARRIED_KEYS:
            meta[key] = meta1[key]
            report["meta"].append(f"meta.{key} is not a version 1 key the converter knows: kept as it was")
    report["meta"].insert(0, f"profile {name}; version 2")
    for new, was in edges:
        na, nb = nodes_by.get(new["from"]), nodes_by.get(new["to"])
        if na is not None and nb is not None and not family_allows(meta, new["family"], na, nb):
            v = verb(new["family"], na.get("kind"), nb.get("kind"))
            report["links no row allows"].append(f"{new['from']} {new['family']} ({v}) {new['to']}, from {was}")
    edges = [new for new, _ in edges]
    report["links no row allows"].sort()
    for k in ("left the graph", "statuses", "could not map"):
        report[k].sort()
    return {"meta": meta, "nodes": nodes, "edges": edges}, report


def text_of(data, header):
    """The graph file's text: a header comment, the meta block (each row of the families on one line, as the
    profiles write them), then one line per node and one per edge."""
    meta = dict(data["meta"])
    families = meta.get("families")
    if isinstance(families, dict):
        meta["families"] = "FAMILIES"
    text = yaml.safe_dump({"meta": meta}, sort_keys=False, default_flow_style=None, width=120, allow_unicode=True)
    if isinstance(families, dict):
        rows = ["  families:"] + [line for fam, rs in families.items()
                                  for line in [f"    {fam}:"] + [f"      - {scalar(r)}" for r in rs]]
        text = text.replace("  families: FAMILIES\n", "\n".join(rows) + "\n")
    lines = [f"# {line}" for line in header] + [text.rstrip("\n")]
    for key in ("nodes", "edges"):
        lines.append(f"{key}:" if data[key] else f"{key}: []")
        lines += [f"  - {flow(x)}" for x in data[key]]
    return "\n".join(lines) + "\n"


def report_lines(report, path_in, path_out):
    titles = {
        "meta": "meta",
        "kinds": "kinds mapped",
        "left the graph": "left the graph (prose: put them in the documents, referenced by ID)",
        "outcome may differ": "where version 2 may compute another outcome, on purpose",
        "attributes to state": "attributes the method asks for that version 1 never had (not guessed; lint W10)",
        "links no row allows": "links no row of the version 2 families allows (written as they were; lint W0)",
        "statuses": "statuses",
        "could not map": "could not map",
    }
    out = [f"converted {path_in} (version 1) -> {path_out} (version 2)"]
    for key, title in titles.items():
        items = report[key]
        out.append(f"  {title}: {len(items) if key not in ('meta', 'kinds') else ''}".rstrip())
        out += [f"    {x}" for x in items] or ["    none"]
    return out


def convert_file(path_in, path_out):
    """Convert one file; returns the report's lines."""
    data = read_graph_file(path_in)
    new, report = convert(data)
    header = ["A specification graph: one file, one line per node and one per edge. `meta` is the schema every tool "
              "reads.", "Converted from version 1 by `specgraph convert`."]
    Path(path_out).write_text(text_of(new, header), encoding="utf-8")
    return report_lines(report, path_in, path_out)
