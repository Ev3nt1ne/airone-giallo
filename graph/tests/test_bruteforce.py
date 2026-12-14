"""The version 2 engine against a brute-force reference on random graphs.

The reference reads the holding rule from its definition and shares no code with the engine: it counts the links on
a place itself, reads the verbs from the families itself, and takes each least fixpoint the long way, as the
intersection of every set of assertions the operator does not leave (Knaster and Tarski), by enumerating every
subset. With contradictions it alternates the two readings as the definition says (the well-founded reading): what
holds is computed with every assertion blocked that the last possible set might contradict, what is possible with
every one blocked that the last held set surely contradicts. Random graphs carry every kind but the objective, both
kinds of open, evidence that backs and contradicts (some of it stale, some bridged by an assertion it requires),
goals refined into required sub-goals, cycles, retired nodes, and domains and edge domains on a small grid with an
interface axis and an ordered axis. Outcomes, threats' defence (on credit or not), evidence's standing and every
assertion's knowledge are compared on every place.
"""
import itertools
import random

import pytest

from specgraph.engine import Logic, build_indexes, grid_of, node_domains

META = {"axes": [{"name": "side", "values": ["A", "B"], "interfaces": True},
                 {"name": "step", "values": ["S1", "S2", "S3"], "ordered": True}]}
CELLS = [f"{a}.{s}" for a in ("A", "B") for s in ("S1", "S2", "S3")]
ASSERTIONS = ("goal", "requirement", "decision", "assumption")


def random_graph(rng, n_assertions):
    def domain():
        r = rng.random()
        if r < 0.4:
            return None
        if r < 0.5:
            return ["A.S1~B.S1"] if rng.random() < 0.5 else ["A.S1>S2"]
        return sorted(rng.sample(CELLS, rng.randint(2, 6)))

    nodes = []
    for i in range(n_assertions):
        k = rng.choice(ASSERTIONS)
        n = {"id": f"N{i}", "kind": k}
        if k == "assumption":
            n["support"] = rng.choice(["given", "given", "premises", "satisfier"])
            n["about"] = "agent" if n["support"] == "satisfier" or rng.random() < 0.3 else "world"
        nodes.append(n)
    nodes += [{"id": f"T{i}", "kind": "threat"} for i in range(rng.randint(0, 2))]
    nodes += [{"id": f"E{i}", "kind": "evidence"} for i in range(rng.randint(0, 3))]
    nodes += [{"id": f"O{i}", "kind": "open", "missing": rng.choice(["argument", "evidence"])}
              for i in range(rng.randint(0, 2))]
    for n in nodes:
        d = domain()
        if d:
            n["domain"] = d
        if rng.random() < 0.05:
            n["status"] = "retired"
    a = [n["id"] for n in nodes if n["kind"] in ASSERTIONS]
    t = [n["id"] for n in nodes if n["kind"] == "threat"]
    ev = [n["id"] for n in nodes if n["kind"] == "evidence"]
    op = [n["id"] for n in nodes if n["kind"] == "open"]
    given = [n["id"] for n in nodes if n.get("support") == "given"]
    edges = []
    for _ in range(rng.randint(n_assertions, 2 * n_assertions + 4)):
        r = rng.random()
        if r < 0.3:
            e = {"from": rng.choice(a), "family": "needs-all", "to": rng.choice(a)}
        elif r < 0.5:
            e = {"from": rng.choice(a), "family": "needs-one", "to": rng.choice(a)}
        elif r < 0.58 and t:
            e = {"from": rng.choice(t), "family": "attacks", "to": rng.choice(a)}
        elif r < 0.66 and t:
            e = {"from": rng.choice(a), "family": "attacks", "to": rng.choice(t)}
        elif r < 0.74 and ev:
            e = {"from": rng.choice(ev), "family": "bounds", "to": rng.choice(a)}
        elif r < 0.82 and ev:
            e = {"from": rng.choice(ev), "family": "attacks", "to": rng.choice(a)}
        elif r < 0.9 and ev:
            e = {"from": rng.choice(ev), "family": "needs-all", "to": rng.choice(given if given and rng.random() < 0.5
                                                                                  else a)}
        elif op:
            e = {"from": rng.choice(a + t + ev), "family": "needs-all", "to": rng.choice(op)}
        else:
            continue
        if e["from"] == e["to"]:
            continue
        if rng.random() < 0.1:
            e["domain"] = sorted(rng.sample(CELLS, 3))
        edges.append(e)
    stale = {x: "stale" for x in ev if rng.random() < 0.25}
    return nodes, edges, stale


def VERB(family, fk, tk):
    return {("needs-all", True): "awaits", ("needs-all", False): "requires"}.get((family, tk == "open")) \
        or {"needs-one": "satisfies", "bounds": "backs"}.get(family) \
        or ("obstructs" if fk == "threat" else "contradicts" if fk == "evidence" else
            "defends" if tk == "threat" else None)


def reference(grid, nodes, edges, stale, e, standing_only=False):
    """{node: (outcome, knowledge)} at place e, from the definition, by enumeration; with `standing_only`, the
    standing of each evidence present at e alone."""
    byid = {n["id"]: n for n in nodes}
    dom = {n["id"]: grid.domain(n["domain"]) for n in nodes if "domain" in n}
    live = {n["id"] for n in nodes if n.get("status") != "retired"}
    cells = grid.everywhere()

    def present(n, p=e):
        return n in live and (n not in dom or grid.covers(dom[n], p))

    P = {n for n in live if present(n)}
    links = []
    for x in edges:
        v = VERB(x["family"], byid[x["from"]]["kind"], byid[x["to"]]["kind"])
        own = grid.domain(x["domain"]) if x.get("domain") else None
        d = own if own is not None else dom.get(x["from"])
        links.append((x["from"], v, x["to"], d, own))
    counted = set()
    for f, v, t, d, _ in links:
        if v == "contradicts" and d is not None:
            mine = {p for p in d if t not in dom or grid.covers(dom[t], p)}
            if not grid.covers(mine, e) or (e in cells and e not in mine):
                continue
        if f in P and (d is None or grid.covers(d, e)) and (v == "requires" or t in P):
            counted.add((f, v, t))

    def out_(f, v):
        return [t for a, w, t in counted if a == f and w == v]

    def in_(t, v):
        return [a for a, w, b in counted if b == t and w == v]

    A = sorted(n for n in P if byid[n]["kind"] in ASSERTIONS)
    waiting = {a for a, w, t in counted if w == "awaits" and byid[t].get("missing") != "evidence"}
    unmeasured = {a for a, w, t in counted if w == "awaits" and byid[t].get("missing") == "evidence"}
    # a goal is refined into its sub-goals on a place where a `requires` to a goal counts, if no satisfier is written
    refined = {f for f, v, t in counted if v == "requires" and byid[f]["kind"] == "goal" and byid[t]["kind"] == "goal"}
    satisfied = {t for f, v, t, _, _ in links if v == "satisfies"}

    def needs_satisfier(n):
        k = byid[n]["kind"]
        return k == "requirement" or (k == "goal" and not (n in refined and n not in satisfied)) or \
            (k == "assumption" and byid[n].get("support") == "satisfier")

    backing = {}
    bridge = {}
    for f, v, t, _, own in links:
        if f in live and t in live:
            if v == "backs" and byid[t]["kind"] in ASSERTIONS:
                backing.setdefault(t, []).append((f, own))
            if v == "requires" and byid[f]["kind"] == "evidence" and byid[t]["kind"] in ASSERTIONS:
                bridge.setdefault(f, []).append(t)

    def reaches(x, own):
        return (own is None or grid.covers(own, e)) and (present(x) or any(present(b) for b in bridge.get(x, [])))

    # stale evidence keeps its bound and reaches no place: a backed claim is bounded wherever no fresh backing reaches
    bounded = {n for n in A if backing.get(n) and not any(x not in stale and reaches(x, own) for x, own in backing[n])}

    def F(S, optimistic, blocked):
        out = set()
        for n in A:
            if n in blocked or (n in waiting and not optimistic):
                continue
            if not all(r in S or (optimistic and r not in P) for r in out_(n, "requires")):
                continue
            s = in_(n, "satisfies")
            if needs_satisfier(n) and not (any(x in S for x in s) or (optimistic and not s)):
                continue
            if not optimistic and not all(x not in waiting and any(d in S for d in in_(x, "defends"))
                                          for x in in_(n, "obstructs")):
                continue
            out.add(n)
        return out

    def lfp(optimistic, blocked):
        closed = [set(S) for k in range(len(A) + 1) for S in itertools.combinations(A, k)
                  if F(set(S), optimistic, blocked) <= set(S)]
        return set.intersection(*closed)

    # stale evidence never surely stands, so it fails nothing; it may stand, so what it contradicts is at best not
    # argued yet
    def stands(x, S, optimistic):
        return (optimistic or (x not in waiting and x not in stale)) and \
            all(r in S or (optimistic and r not in P) for r in out_(x, "requires"))

    contra = {n: in_(n, "contradicts") for n in A}
    holds = set()
    while True:
        sure = {n for n in A if any(stands(x, holds, False) for x in contra[n])}
        possible = lfp(True, sure)
        maybe = {n for n in A if any(stands(x, possible, True) for x in contra[n])}
        new = lfp(False, maybe | bounded)
        if new == holds:
            break
        holds = new

    def standing(x):
        return "stale" if x in stale else "stands" if x not in waiting and all(
            r in holds for r in out_(x, "requires")) else "does not stand"

    if standing_only:
        return {x: (standing(x), None) for x in P if byid[x]["kind"] == "evidence"}

    def stands_on_its_places(x):
        mine = [p for p in grid.places() if present(x, p)]
        return bool(mine) and all(reference(grid, nodes, edges, stale, p, True)[x][0] == "stands" for p in mine)

    def knowledge(n):
        def backs_here(x, own):
            if x in stale or not reaches(x, own):
                return False
            if present(x):
                return standing(x) == "stands"
            # a bridge carries evidence that stands on its own places, never evidence that stands nowhere
            return any(present(b) and b in holds for b in bridge.get(x, [])) and stands_on_its_places(x)
        if n not in unmeasured and any(backs_here(x, own) for x, own in backing.get(n, [])):
            return "measured"
        k = byid[n]
        return "given" if k["kind"] == "decision" or (k["kind"] == "assumption" and k.get("support") == "given") \
            else "argued"

    out = {}
    for n in P:
        k = byid[n]["kind"]
        if k in ASSERTIONS:
            out[n] = ("holds" if n in holds else "not argued yet" if n in possible else "fails", knowledge(n))
        elif k == "threat":
            held = [] if n in waiting else [d for d in in_(n, "defends") if d in holds]
            out[n] = ("undefended" if not held else "defended on credit"
                      if all(knowledge(d) == "given" for d in held) else "defended", None)
        elif k == "evidence":
            out[n] = (standing(n), None)
        else:
            out[n] = (None, None)
    return out


def logic(nodes, edges, stale):
    byid, _, _ = build_indexes(nodes, edges)
    grid = grid_of(META)
    return Logic(META, nodes, edges, byid, grid, node_domains(nodes, grid), stale)


@pytest.mark.parametrize("seed", [1, 2, 3, 4])
def test_the_engine_agrees_with_brute_force(seed):
    rng = random.Random(seed)
    compared = 0
    for _ in range(30):
        nodes, edges, stale = random_graph(rng, rng.randint(4, 7))
        lg = logic(nodes, edges, stale)
        for e in lg.elements:
            want = reference(lg.grid, nodes, edges, stale, e)
            got = {n: (lg.outcome(n, e), lg.knowledge(n, e)) for n in want}
            assert got == want, (seed, e, nodes, edges, stale)
            compared += len(want)
    assert compared > 2000


def test_the_random_graphs_exercise_every_state():
    # over the seeds compared above: every outcome, every knowledge state, a contradiction that stands and a bound
    seen = set()
    for seed in (1, 2, 3, 4):
        rng = random.Random(seed)
        for _ in range(30):
            nodes, edges, stale = random_graph(rng, rng.randint(4, 7))
            lg = logic(nodes, edges, stale)
            for e in lg.elements:
                for n in lg.at(e)[0]:
                    seen |= {lg.outcome(n, e), lg.knowledge(n, e)}
                    if lg.is_assertion(n) and lg.contradicted(n, e)[0]:
                        seen.add("contradicted")
                seen |= {"bounded"} if lg.bounded(e) else set()
    assert seen >= {"holds", "not argued yet", "fails", "defended", "defended on credit", "undefended", "stands",
                    "does not stand", "stale", "given", "argued", "measured", "contradicted", "bounded"}, seen


@pytest.mark.parametrize("seed", [5, 6])
def test_every_assertion_that_does_not_hold_has_a_reason(seed):
    rng = random.Random(seed)
    for _ in range(30):
        nodes, edges, stale = random_graph(rng, rng.randint(4, 7))
        lg = logic(nodes, edges, stale)
        for e in lg.elements:
            for n in sorted(lg.at(e)[0]):
                if lg.is_assertion(n):
                    held = lg.outcome(n, e) == "holds"
                    assert held == (not lg.why_not(n, e)), (n, e)


@pytest.mark.parametrize("seed", [7, 8])
def test_only_a_contradiction_or_a_lost_premise_or_satisfier_makes_an_assertion_fail(seed):
    # a threat and a bound withhold support and never refute: with every threat and every backing removed, nothing
    # that failed comes to be not argued yet or to hold unless a premise or satisfier changed too, so a failure seen
    # with them is seen without them
    rng = random.Random(seed)
    for _ in range(30):
        nodes, edges, stale = random_graph(rng, rng.randint(4, 7))
        kinds = {n["id"]: n["kind"] for n in nodes}
        plain = [x for x in edges if not (x["family"] == "bounds" or (x["family"] == "attacks"
                                                                       and kinds[x["from"]] == "threat"))]
        lg, lg0 = logic(nodes, edges, stale), logic(nodes, plain, stale)
        for e in lg.elements:
            for n in lg.at(e)[0]:
                if lg.is_assertion(n) and lg.outcome(n, e) == "fails":
                    assert lg0.outcome(n, e) == "fails", (n, e, nodes, edges)
