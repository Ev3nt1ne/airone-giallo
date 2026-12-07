"""A version 1 graph, converted, computes what version 1 computed: the version 2 engine on the converted file against
version 1's brute-force reference on the original, node by node and place by place, on random graphs (cycles,
threats, questions, retired nodes, domains and edge domains).

The graphs carry none of version 2's new features (no evidence, no contradiction, no open that misses evidence) and
state each node's support as version 2 fixes it by kind (a decision chosen; a requirement and a goal from a
satisfier). Where version 2 differs on purpose, the test says exactly how:
  - a goal that waits for a satisfier and requires sub-goals is argued from them in version 2, on the places where
    one of those links counts: it may hold where version 1 left it not argued yet. The converter's report names each
    such goal, and the engine equals version 1's reference with that goal read from its premises on those places;
  - a threat never makes its target fail: version 1 could, through a defender that fails, which on a graph without
    evidence only a circular argument (L-7) produces. The reference with version 2's threat rule equals the engine
    everywhere; the reference with version 1's differs only by "fails" read as "not argued yet", and only on graphs
    with a threat and a circle;
  - a threat defended only by chosen decisions or given assumptions reads "defended on credit", which version 1 read
    "defended": compared as "defended".
"""
import random

import pytest

from specgraph.convert import convert
from specgraph.engine import read_as_logic
from v1_reference import META, random_graph, reference

V2_SUPPORT = {"requirement": "satisfier", "goal": "satisfier", "decision": "chosen", "assumption": "given"}


def v2_shaped(rng, n):
    """A random version 1 graph whose supports are those version 2 fixes by kind."""
    nodes, edges = random_graph(rng, n, support=V2_SUPPORT)
    for x in nodes:
        if x["kind"] == "decision":
            x["support"] = "chosen"
        elif x["kind"] == "goal":
            x["support"] = "satisfier"
    # a node argued from premises is satisfied by nothing (version 1 would refuse the link, W0)
    premises = {x["id"] for x in nodes if x.get("support") != "satisfier"}
    edges = [e for e in edges if not (e["type"] == "satisfies" and e["to"] in premises)]
    return nodes, edges


def refined_goals(nodes, edges):
    """The goals version 2 argues from their sub-goals: one requires a goal, and nothing satisfies it."""
    kind = {x["id"]: x["kind"] for x in nodes}
    return {x["id"] for x in nodes if x["kind"] == "goal"
            and any(e["type"] == "requires" and e["from"] == x["id"] and kind[e["to"]] == "goal" for e in edges)
            and not any(e["type"] == "satisfies" and e["to"] == x["id"] for e in edges)}


def read_by_version_2(grid, nodes, edges, refined, e):
    """The version 1 graph as version 2 reads it at e: a refined goal is argued from its premises where one of its
    links to a sub-goal counts (its source present, its own domain, else its source's, covering e)."""
    kind = {x["id"]: x["kind"] for x in nodes}
    dom = {x["id"]: grid.domain(x["domain"]) for x in nodes if "domain" in x}
    live = {x["id"] for x in nodes if x.get("status") not in ("retired", "superseded")}

    def counts(link):
        d = grid.domain(link["domain"]) if link.get("domain") else dom.get(link["from"])
        present = link["from"] in live and (link["from"] not in dom or grid.covers(dom[link["from"]], e))
        return present and (d is None or grid.covers(d, e))

    here = {g for g in refined if any(x["type"] == "requires" and x["from"] == g and kind[x["to"]] == "goal"
                                      and counts(x) for x in edges)}
    return [dict(x, support="premises") if x["id"] in here else x for x in nodes]


def read(outcome):
    return "defended" if outcome == "defended on credit" else outcome


@pytest.mark.parametrize("seed", [1, 2, 3, 4])
def test_a_converted_graph_computes_what_version_1_computed(seed):
    rng = random.Random(seed)
    compared = moved = 0
    for _ in range(30):
        nodes1, edges1 = v2_shaped(rng, rng.randint(4, 8))
        data, report = convert({"meta": dict(META, version=1), "nodes": nodes1, "edges": edges1})
        refined = refined_goals(nodes1, edges1)
        said = report["outcome may differ"]
        assert sorted(line.split(":")[0] for line in said) == sorted(refined), said
        assert all("waited for a satisfier in version 1 and requires sub-goals" in line for line in said)
        meta = dict(data["meta"], axes=META["axes"])
        lg = read_as_logic(meta, data["nodes"], data["edges"])
        for e in lg.elements:
            as_v2 = read_by_version_2(lg.grid, nodes1, edges1, refined, e)
            v2_rule = reference(lg.grid, as_v2, edges1, e, threats_refute=False)
            got = {n: read(lg.outcome(n, e)) for n in v2_rule}
            assert got == v2_rule, (seed, e, nodes1, edges1)
            # against version 1 itself: a refined goal the report named, or the threat rule
            as_v1 = reference(lg.grid, nodes1, edges1, e, threats_refute=False)
            assert as_v1 == v2_rule or refined
            for n, o in reference(lg.grid, nodes1, edges1, e).items():
                if o != as_v1[n]:
                    assert (o, as_v1[n]) == ("fails", "not argued yet"), (n, e, o, as_v1[n])
                    assert any(x["type"] == "obstructs" for x in edges1)
            compared += len(v2_rule)
            moved += sum(1 for o in v2_rule.values() if o not in ("holds", "defended", None))
    assert compared > 1000 and moved > 100        # the graphs exercise more than the trivial case


def test_a_goal_refined_into_sub_goals_may_now_hold_and_the_report_says_so():
    # the difference the random graphs above rarely reach: GOAL waits for a satisfier in version 1, and version 2
    # argues it from its sub-goal, which holds
    nodes = [{"id": "N0", "kind": "goal", "support": "satisfier"}, {"id": "N1", "kind": "goal", "support": "satisfier"},
             {"id": "N2", "kind": "requirement", "support": "satisfier"}, {"id": "N3", "kind": "decision",
                                                                           "support": "chosen"}]
    edges = [{"from": "N0", "type": "requires", "to": "N1"}, {"from": "N2", "type": "satisfies", "to": "N1"},
             {"from": "N3", "type": "satisfies", "to": "N2"}]
    data, report = convert({"meta": dict(META, version=1), "nodes": nodes, "edges": edges})
    lg = read_as_logic(dict(data["meta"], axes=META["axes"]), data["nodes"], data["edges"])
    assert reference(lg.grid, nodes, edges, "A.S1")["N0"] == "not argued yet"
    assert lg.outcome("N0", "A.S1") == "holds"
    assert [line.split(":")[0] for line in report["outcome may differ"]] == ["N0"]


def test_the_threat_rule_is_the_only_difference_and_it_shows():
    # the difference exists (so the test above can see it): a defender resting on itself through the target
    nodes = [{"id": "N0", "kind": "requirement", "support": "satisfier"},
             {"id": "N1", "kind": "decision", "support": "chosen"},
             {"id": "N2", "kind": "decision", "support": "chosen"},
             {"id": "T0", "kind": "threat"}]
    edges = [{"from": "N1", "type": "satisfies", "to": "N0"}, {"from": "T0", "type": "obstructs", "to": "N0"},
             {"from": "N2", "type": "mitigates", "to": "T0"}, {"from": "N2", "type": "requires", "to": "N0"}]
    data, _ = convert({"meta": dict(META, version=1), "nodes": nodes, "edges": edges})
    lg = read_as_logic(dict(data["meta"], axes=META["axes"]), data["nodes"], data["edges"])
    assert reference(lg.grid, nodes, edges, "A.S1")["N0"] == "fails"
    assert lg.outcome("N0", "A.S1") == "not argued yet"
