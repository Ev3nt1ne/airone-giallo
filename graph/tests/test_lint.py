"""The lint's rules (L-1 … L-9, W0 … W11), the engine and its cascade (from a node and from a place), and the read
side's view of what the engine computes, on version 2 files.

Each rule is run on a small throwaway graph twice: once with the defect it exists to catch (it must fire) and
once corrected (it must stay silent), so a rule that always fires or never fires fails here. The new checks of
version 2 (W12 … W16, the evidence line) are in test_checks.py; the engine's new rules in test_engine.py.
"""
import re
import tempfile
from pathlib import Path

import yaml

from specgraph.engine import read_as_logic
from helpers import META, call, edge, graph, node, report, run, section, write


def row(nid, reason):
    """One line of a cascade report, as the report pads it."""
    return f"{nid:<22} [{reason}]"


class TestSchemaRules:
    def test_w0_typing_by_kind(self):
        nodes = [node("REQ-01", ["all"]), node("ATK-01", ["all"]), node("GOAL-01", ["all"]), node("DEC-a", ["all"])]
        base = [edge("DEC-a", "satisfies", "REQ-01")]
        code, out = run(nodes, base + [edge("ATK-01", "obstructs", "GOAL-01")])
        assert "W0 attacks (obstructs) may not join a threat to a goal: ATK-01 -> GOAL-01 — a threat on a goal: a " \
               "refinement is missing" in out
        assert code == 1
        code, out = run(nodes, base + [edge("ATK-01", "obstructs", "REQ-01"), edge("DEC-a", "defends", "ATK-01")])
        assert "W0" not in out

    def test_w0_reads_the_kind_not_the_family(self):
        # a decision under the OPEN family may satisfy; an open may not
        nodes = [node("OPEN-01", ["all"], kind="decision"), node("REQ-01", ["all"])]
        edges = [edge("OPEN-01", "satisfies", "REQ-01")]
        code, out = run(nodes, edges)
        assert "W0" not in out
        nodes[0] = node("OPEN-01", ["all"])
        code, out = run(nodes, edges)
        assert "W0 needs-one (satisfies) may not join an open to a requirement: OPEN-01 -> REQ-01" in out

    def test_w0_satisfies_only_what_needs_a_satisfier(self):
        nodes = [node("DEC-a", ["all"]), node("EXP-01", ["all"], support="given")]
        edges = [edge("DEC-a", "satisfies", "EXP-01")]
        code, out = run(nodes, edges)
        assert "W0 DEC-a satisfies EXP-01, whose support is not `satisfier`" in out
        assert code == 1
        nodes[1] = node("EXP-01", ["all"])
        code, out = run(nodes, edges)
        assert "W0" not in out

    def test_w0_diagnoses_a_misplaced_link(self):
        nodes = [node("ATK-01", ["all"]), node("DEC-a", ["all"]), node("ASM-01", ["all"]), node("REQ-01", ["all"]),
                 node("GOAL-01", ["all"]), node("OBJ-01"), node("EVD-01", ["all"])]
        cases = [
            (edge("ATK-01", "obstructs", "DEC-a"), "a threat on a decision: aim it at what the decision serves"),
            (edge("ATK-01", "obstructs", "ASM-01"), "a threat on a world assumption: if someone can make it false"),
            (edge("REQ-01", "requires", "GOAL-01"), "a goal as a premise of a footing node is inverted"),
            (edge("EVD-01", "backs", "OBJ-01"), "evidence on the objective: aim it at the goal it validates"),
            (edge("EVD-01", "satisfies", "REQ-01"), "evidence as a satisfier: write the claim it supports"),
            (edge("REQ-01", "requires", "EVD-01"), "evidence as a premise: write the claim it supports"),
            (edge("GOAL-01", "defends", "ATK-01"), "defenders are footing only"),
        ]
        for e, diagnosis in cases:
            code, out = run(nodes, [e])
            assert diagnosis in out, (e, out)
        # a goal requiring its own sub-goal is refinement, and allowed
        code, out = run([node("GOAL-01", ["all"]), node("GOAL-02", ["all"])], [edge("GOAL-01", "requires", "GOAL-02")])
        assert "W0" not in out

    def test_w0_edge_domain_within_source(self):
        nodes = [node("ARG-01", ["Z1.*"]), node("ASM-01", ["all"])]
        code, out = run(nodes, [edge("ARG-01", "requires", "ASM-01", domain=["Z2.BETA"])])
        assert "its domain is not within ARG-01's" in out
        code, out = run(nodes, [edge("ARG-01", "requires", "ASM-01", domain=["Z1.SCALE"])])
        assert "W0" not in out

    def test_w1_a_node_says_where_it_holds(self):
        code, out = run([node("ASM-01")], [])
        assert "W1 ASM-01 has no domain: every assumption says where it holds" in out
        assert code == 1
        code, out = run([node("ASM-01", ["Z2.BETA"])], [])
        assert "W1" not in out
        assert code == 0
        # the objective and a retired node are not asked for one
        code, out = run([node("OBJ-01"), node("DEC-y", status="retired")], [])
        assert "W1" not in out
        # the objective carries none
        code, out = run([node("OBJ-01", ["all"])], [])
        assert "W1 OBJ-01 is an objective, which holds everywhere and carries no domain" in out

    def test_w1_unreadable_domain(self):
        code, out = run([node("DEC-x", ["Z4.BETA"])], [])
        assert "unreadable domain" in out

    def test_w2_inclusion(self):
        nodes = [node("ARG-01", ["Z1.*"]), node("ASM-01", ["Z2.*"])]
        code, out = run(nodes, [edge("ARG-01", "requires", "ASM-01")])
        assert "ERROR W2 ARG-01 requires ASM-01, which does not hold on Z1.BETA" in out
        assert code == 1
        nodes[1]["domain"] = ["all"]
        code, out = run(nodes, [edge("ARG-01", "requires", "ASM-01")])
        assert "W2" not in out

    def test_w2_edge_domain_narrows(self):
        nodes = [node("ARG-01", ["Z1.*", "Z2.SCALE"]), node("REQ-01", ["Z1.*"]), node("DEC-a", ["Z1.*"])]
        edges = [edge("DEC-a", "satisfies", "REQ-01")]
        code, out = run(nodes, edges + [edge("ARG-01", "requires", "REQ-01")])
        assert "does not hold on Z2.SCALE" in out
        code, out = run(nodes, edges + [edge("ARG-01", "requires", "REQ-01", domain=["Z1.*"])])
        assert "W2" not in out

    def test_status_is_declared_never_truth(self):
        for bad in ("unsatisfied", "superseded", "open", "suspect"):
            code, out = run([node("REQ-01", ["all"], status=bad)], [])
            assert f"L-1 bad status on REQ-01: {bad}" in out
        code, out = run([node("REQ-01", ["all"], status="candidate")], [])
        assert "L-1" not in out

    def test_l1_retired_by_resolves(self):
        nodes = [node("ASM-01", ["all"]), node("ASM-02", ["all"], status="retired", retired_by="EVD-09")]
        code, out = run(nodes, [])
        assert "L-1 ASM-02's `retired_by` does not name another node: 'EVD-09'" in out
        assert code == 1
        nodes[1]["retired_by"] = ["ASM-01"]                       # a list is not a name
        assert "L-1 ASM-02's `retired_by` does not name another node" in run(nodes, [])[1]
        nodes[1]["retired_by"] = "ASM-01"
        code, out = run(nodes, [])
        assert "L-1" not in out
        nodes[1]["status"] = "active"                             # only a retired node names what retired it
        assert "L-1 ASM-02 names `retired_by` and is not retired" in run(nodes, [])[1]

    def test_l1_the_version_and_the_stored_family(self):
        code, out = run([node("ASM-01", ["all"])], [], version=1)
        assert "L-1 meta.version is 1: this tool reads version 2" in out
        nodes = [node("DEC-a", ["all"]), node("REQ-01", ["all"])]
        code, out = run(nodes, [{"from": "DEC-a", "type": "satisfies", "to": "REQ-01"}])
        assert "L-1 edge with a `type` (a version 1 link" in out
        code, out = run(nodes, [{"from": "DEC-a", "family": "satisfies", "to": "REQ-01"}])
        assert "L-1 bad family" in out
        code, out = run(nodes, [edge("DEC-a", "needs-one", "REQ-01")])
        assert "L-1" not in out

    def test_w10_kinds_and_attributes(self):
        code, out = run([node("REQ-01", ["all"], kind=None)], [])
        assert "W10 REQ-01 has no kind" in out
        code, out = run([node("REQ-01", ["all"], kind="expectation")], [])     # a version 1 kind
        assert "W10 REQ-01 has no kind, or one not in meta.kinds: expectation" in out
        code, out = run([node("REQ-01", ["all"], support="satisfier")], [])
        assert "W10 REQ-01 is a requirement, which carries no `support`" in out
        code, out = run([node("ASM-01", ["all"], about="nobody")], [])
        assert "W10 ASM-01's `about` is 'nobody'" in out
        code, out = run([node("EXP-01", ["all"], about="world")], [])
        assert "W10 EXP-01 is about the world and argued from a satisfier" in out
        code, out = run([node("ARG-01", ["all"], support=None)], [])
        assert "ERROR W10 ARG-01 is an assumption with no `support`, which the engine reads" in out
        code, out = run([node("OPEN-01", ["all"], missing=None)], [])
        assert "ERROR W10 OPEN-01 is an open with no `missing`" in out
        # what only people read is asked lightly: a count line, the list on request
        code, out = run([node("ASM-01", ["all"], settleable=None)], [], "--today", "2024-06-01")
        assert code == 0
        assert "WARN  W10 1 node(s) missing an attribute the method asks for, or carrying a field no tool reads " \
               "(--list W10)" in out
        assert "ASM-01 is an assumption with no `settleable`" in out
        code, out = run([node("ASM-01", ["all"])], [], "--today", "2024-06-01")
        assert "W10" not in out

    def test_l9_what_is_taken_as_given_is_dated_and_watched(self):
        nodes = [node("ASM-01", ["all"])]
        code, out = run(nodes, [], "--today", "2025-01-09")      # 365 days after: due, not past
        assert "L-9" not in out
        code, out = run(nodes, [], "--today", "2025-01-10")
        assert "L-9 ASM-01 last reviewed 2024-01-10, due 2025-01-09" in out
        assert code == 0
        code, out = run([node("ASM-01", ["all"], watch=None)], [])
        assert "ERROR L-9 ASM-01 is taken as given and needs" in out
        assert code == 1
        for bad in (dict(watch=True), dict(watch=-1), dict(watch="soon"), dict(reviewed="2024-02-30")):
            code, out = run([node("ASM-01", ["all"], **bad)], [])
            assert "ERROR L-9 ASM-01 is taken as given and needs" in out, bad
        code, out = run([node("ASM-01", ["all"], status="retired")], [], "--today", "2030-01-01")
        assert "L-9" not in out
        # by support, not by family
        code, out = run([node("ARG-02", ["all"]), node("ASM-01", ["all"])], [edge("ARG-02", "requires", "ASM-01")])
        assert "L-9 ARG-02" not in out

    def test_w4_a_decision_serves_something(self):
        nodes = [node("DEC-a", ["all"]), node("REQ-01", ["all"])]
        code, out = run(nodes, [])
        assert "ERROR W4 DEC-a serves nothing" in out
        assert code == 1
        code, out = run(nodes, [edge("DEC-a", "satisfies", "REQ-01")])
        assert "W4" not in out
        code, out = run([node("DEC-a", ["all"]), node("ATK-01", ["all"])], [edge("DEC-a", "defends", "ATK-01")])
        assert "W4" not in out
        code, out = run([node("OPEN-01", ["all"], kind="decision")], [])     # by kind, not by family
        assert "ERROR W4 OPEN-01 serves nothing" in out

    def test_w6_evidence_measured_on_a_stand_in_requires_a_bridge(self):
        nodes = [node("EVD-01", ["Z2.BETA"], stand_in="a load test on one bench"),
                 node("ASM-01", ["Z2.BETA", "Z2.PROD"]), node("ARG-01", ["Z2.BETA"])]
        edges = [edge("ARG-01", "requires", "ASM-01"), edge("EVD-01", "backs", "ARG-01"),
                 edge("EVD-01", "requires", "ASM-01")]
        code, out = run(nodes, edges[:1])                  # evidence that backs nothing is not asked
        assert "W6" not in out
        code, out = run(nodes, edges[:2])                  # a stand-in and no bridge
        assert "ERROR W6 EVD-01 was measured on 'a load test on one bench' and requires no bridge" in out
        assert code == 1
        code, out = run(nodes, edges)
        assert "W6" not in out
        # evidence that names no stand-in measured its own places, and needs no bridge for them
        nodes[0]["stand_in"] = None
        code, out = run([{k: v for k, v in n.items() if v is not None} for n in nodes], edges[:2])
        assert "W6" not in out
        nodes[0]["stand_in"] = "a load test on one bench"
        nodes[1]["domain"] = ["Z2.PROD"]            # the bridge no longer covers the evidence
        assert "ERROR W6 EVD-01 was measured on" in run(nodes, edges)[1]
        # a bridge need not be taken as given: one argued from its premises carries the evidence as well
        nodes[1]["domain"] = ["Z2.BETA", "Z2.PROD"]
        nodes.append(node("ARG-02", ["Z2.BETA", "Z2.PROD"]))
        edges[2] = edge("EVD-01", "requires", "ARG-02")
        code, out = run(nodes, edges + [edge("ARG-02", "requires", "ASM-01")])
        assert "W6" not in out and "ERROR" not in out, out

    def test_l3_premises_are_named(self):
        code, out = run([node("ARG-01", ["all"])], [])
        assert "ERROR L-3 ARG-01 is argued from its premises and states none" in out
        code, out = run([node("ARG-01", ["all"]), node("ASM-01", ["all"])], [edge("ARG-01", "requires", "ASM-01")])
        assert "L-3" not in out
        # an open is a gap, not a premise
        code, out = run([node("ARG-01", ["all"]), node("OPEN-01", ["all"])], [edge("ARG-01", "awaits", "OPEN-01")])
        assert "ERROR L-3 ARG-01" in out

    def test_a_duplicate_key_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            p = write(dict(META, orphan_ok={}), [node("ASM-01", ["all"])], [], d)
            text = p.read_text().replace("  statement:", "  where: twice\n  statement:", 1)
            p.write_text(text)
            code, out = call(["lint", "--graph", str(p)])
        assert "ERROR L-1 graph.yml cannot be read" in out
        assert "duplicate key 'where'" in out
        assert code == 1

    def test_fix_leaves_one_fingerprint(self):
        # a placeholder written before another field is replaced, not kept beside the real one
        text = ('meta: ' + yaml.safe_dump(dict(META, orphan_ok={}), default_flow_style=True).strip() + '\n'
                'nodes:\n'
                '  - {id: ASM-01, kind: assumption, about: world, settleable: trust, support: given, statement: "s", '
                'where: "w", domain: [all], reviewed: 2024-01-10, fingerprint: "00000000", watch: 365}\n'
                'edges: []\n')
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "graph.yml"
            p.write_text(text)
            call(["lint", "--graph", str(p), "--fix"])
            line = [l for l in p.read_text().splitlines() if "ASM-01" in l][0]
            code, out = call(["lint", "--graph", str(p), "--today", "2024-06-01"])
        assert line.count("fingerprint") == 1
        assert line.endswith('fingerprint: "043a7187"}'), line
        assert "ERROR" not in out


class TestLightWarnings:
    """Warnings never block: one count line each, the nodes on request (`--list CODE`)."""

    def test_a_warning_is_one_count_line_and_its_list_on_request(self):
        nodes = [node("DEC-a", ["all"]), node("DEC-b", ["all"]), node("REQ-01", ["all"])]
        with tempfile.TemporaryDirectory() as d:
            p = write(dict(META, orphan_ok={}), nodes, [edge("DEC-a", "satisfies", "REQ-01")], d)
            code, out = call(["lint", "--graph", str(p), "--fix"])
            code, out = call(["lint", "--graph", str(p), "--today", "2024-06-01"])
            assert "WARN  L-8 1 orphan node(s)" in out
            assert "orphan node: DEC-b" not in out               # the count, not the list
            assert code == 1                                      # DEC-b serves nothing: W4, an error
            code, out = call(["lint", "--graph", str(p), "--list", "L-8"])
            assert "orphan node: DEC-b" in out
            code, out = call(["lint", "--graph", str(p), "--list", "W99"])
            assert code == 2 and "--list takes a warning code" in out

    def test_w7_exemption_list_names_kinds(self):
        nodes = [node("ATK-01", ["all"])]
        code, out = run(nodes, [], orphan_exempt=["threat"])
        assert "L-8 orphan node: ATK-01" not in out
        code, out = run(nodes, [], orphan_exempt=[])
        assert "L-8 orphan node: ATK-01" in out
        nodes[0]["status"] = "retired"            # kept for its ID: no edge is expected
        code, out = run(nodes, [], orphan_exempt=[])
        assert "L-8 orphan node: ATK-01" not in out
        code, out = run([node("ASM-01", ["all"])], [], orphan_exempt=["DEC"])
        assert "W7 meta.orphan_exempt names DEC, which is not a kind" in out
        code, out = run([node("ASM-01", ["all"])], [], orphan_exempt=["record"])     # left the graph
        assert "W7 meta.orphan_exempt names record, which is not a kind" in out

    def test_w7_a_linked_kind_leaves_the_list(self):
        nodes = [node("DEC-a", ["all"]), node("REQ-01", ["all"])]
        code, out = run(nodes, [edge("DEC-a", "satisfies", "REQ-01")], orphan_exempt=["decision"])
        assert "W7 decision has no orphan left" in out
        code, out = run(nodes, [], orphan_exempt=["decision"])
        assert "W7" not in out

    def test_l8_single_exemptions_carry_a_reason(self):
        nodes = [node("ATK-10", ["all"]), node("ARG-01", ["all"]), node("ASM-01", ["all"])]
        base = [edge("ARG-01", "requires", "ASM-01")]
        code, out = run(nodes, base, orphan_exempt=[], orphan_ok={"ATK-10": "nothing in the design answers it"})
        assert "L-8" not in out
        code, out = run(nodes, base, orphan_exempt=[])
        assert "L-8 orphan node: ATK-10" in out
        code, out = run(nodes, base, orphan_exempt=[], orphan_ok={"ATK-10": ""})
        assert "L-8 meta.orphan_ok gives ATK-10 no reason" in out
        assert code == 1
        code, out = run(nodes, base, orphan_exempt=[], orphan_ok={"ATK-12": "a reason"})
        assert "L-8 meta.orphan_ok names ATK-12, which is not a node" in out
        code, out = run(nodes, base + [edge("ARG-01", "defends", "ATK-10")], orphan_exempt=[],
                        orphan_ok={"ATK-10": "a reason"})
        assert "L-8 ATK-10 has an edge now: remove it from meta.orphan_ok" in out


class TestCascade:
    def test_place_what_if(self):
        nodes = [node("ARG-01", ["Z2.BETA", "Z2.PROD"]), node("ASM-01", ["all"]), node("DEC-a", ["Z1.SCALE"]),
                 node("REQ-01", ["Z1.SCALE"])]
        edges = [edge("ARG-01", "requires", "ASM-01"), edge("DEC-a", "satisfies", "REQ-01")]
        code, out = run(nodes, edges, "--what-if", "Z2.BETA")
        assert "1 specific, 1 on every cell" in out
        assert "ARG-01" in out
        assert "DEC-a " not in out.split("holding there")[1].split("cascade")[0]

    def test_boundary_what_if_reaches_side_nodes(self):
        nodes = [node("ARG-01", ["Z1.PROD~Z2.PROD"]), node("ASM-01", ["Z2.PROD"]), node("ASM-02", ["Z1.PROD"])]
        edges = [edge("ARG-01", "requires", "ASM-01"), edge("ARG-01", "requires", "ASM-02")]
        code, out = run(nodes, edges, "--what-if", "Z2.PROD")
        holding = out.split("holding there")[1].split("cascade:")[0]
        assert "ARG-01" in holding

    def test_w2_cell_rests_on_boundary_rule(self):
        nodes = [node("ARG-01", ["Z2.PROD"]), node("REQ-01", ["Z1.PROD~Z2.PROD"]),
                 node("DEC-a", ["Z1.PROD~Z2.PROD"])]
        edges = [edge("ARG-01", "requires", "REQ-01"), edge("DEC-a", "satisfies", "REQ-01")]
        code, out = run(nodes, edges)
        assert "W2" not in out
        nodes[1]["domain"] = ["Z1.SCALE~Z2.SCALE"]
        nodes[2]["domain"] = ["Z1.SCALE~Z2.SCALE"]
        code, out = run(nodes, edges)
        assert "W2 ARG-01 requires REQ-01, which does not hold on Z2.PROD" in out

    def test_place_cascade_walks_only_edges_holding_there(self):
        # ARG-01 and REQ-01 are not present at Z1.DEV; they must not be reported from there just because they rest
        # on nodes that hold everywhere. Evidence rests on ASM-01 everywhere: it is flagged there.
        nodes = [node("ASM-01", ["all"]), node("ARG-01", ["Z1.PROD"]), node("REQ-01", ["Z2.*"]),
                 node("DEC-a", ["all"]), node("EVD-01")]
        edges = [edge("ARG-01", "requires", "ASM-01"), edge("DEC-a", "satisfies", "REQ-01"),
                 edge("EVD-01", "requires", "ASM-01")]
        code, out = run(nodes, edges, "--what-if", "Z1.DEV")
        cascade = report(out)
        assert "ARG-01" not in cascade
        assert "REQ-01" not in cascade
        assert row("EVD-01", "rests on ASM-01, lost") in section(out, "flagged")

    def test_every_place_is_evaluated(self):
        # the places are the grid's, not the ones some domain happens to name: an interface nothing names is still a
        # place where a node holding on its sides is read
        nodes = [node("DEC-a", ["all"]), node("REQ-01", ["all"])]
        lg = read_as_logic(dict(META), nodes, [edge("DEC-a", "satisfies", "REQ-01")])
        assert len(lg.elements) == 33
        assert lg.outcome("REQ-01", "Z2.BETA~Z3.BETA") == "holds"


class TestOpens:
    """`awaits`: an open that misses an argument leaves what awaits it at best not argued yet, and a threat that
    awaits one undefended; an open that misses evidence moves no outcome; changing an open flags what awaits it."""

    def test_a_node_awaiting_an_open_argument_is_not_argued_yet(self):
        nodes = [node("ARG-01", ["all"]), node("ASM-01", ["all"]), node("OPEN-01", ["all"])]
        edges = [edge("ARG-01", "requires", "ASM-01")]
        out = graph(nodes, edges, "why", "ARG-01")
        assert "computed:" in out
        assert "not argued yet" not in out
        out = graph(nodes, edges + [edge("ARG-01", "awaits", "OPEN-01", domain=["Z2.BETA"])], "why", "ARG-01")
        assert re.search(r"not argued yet, argued on [^\n]*\bZ2\.BETA,[^\n]*: awaits OPEN-01", out)
        assert re.search(r"holds, argued on [^\n]*Z2\.PROD", out)

    def test_an_open_that_misses_evidence_moves_no_outcome_and_keeps_it_unmeasured(self):
        nodes = [node("ARG-01", ["all"]), node("ASM-01", ["all"]), node("OPEN-01", ["all"], missing="evidence"),
                 node("EVD-01", ["all"])]
        edges = [edge("ARG-01", "requires", "ASM-01"), edge("EVD-01", "requires", "ASM-01"),
                 edge("EVD-01", "backs", "ARG-01")]
        lg = read_as_logic(dict(META), nodes, edges)
        assert (lg.outcome("ARG-01", "Z2.BETA"), lg.knowledge("ARG-01", "Z2.BETA")) == ("holds", "measured")
        lg = read_as_logic(dict(META), nodes, edges + [edge("ARG-01", "awaits", "OPEN-01")])
        assert (lg.outcome("ARG-01", "Z2.BETA"), lg.knowledge("ARG-01", "Z2.BETA")) == ("holds", "argued")
        nodes[2]["status"] = "retired"                 # answered
        lg = read_as_logic(dict(META), nodes, edges + [edge("ARG-01", "awaits", "OPEN-01")])
        assert lg.knowledge("ARG-01", "Z2.BETA") == "measured"

    def test_a_threat_awaiting_an_open_is_undefended(self):
        # not a row of the families (W0), but read as version 1 read it, so a converted file computes the same
        nodes = [node("ATK-01", ["Z2.BETA"]), node("DEC-a", ["Z2.BETA"]), node("OPEN-01", ["Z2.BETA"])]
        edges = [edge("DEC-a", "defends", "ATK-01")]
        assert "computed: defended on credit" in graph(nodes, edges, "show", "ATK-01")
        assert "computed: undefended" in graph(nodes, edges + [edge("ATK-01", "awaits", "OPEN-01")], "show", "ATK-01")

    def test_what_a_threat_awaiting_an_open_obstructs_is_not_argued_yet(self):
        nodes = [node("ATK-01", ["Z2.BETA"]), node("DEC-a", ["Z2.BETA"]), node("OPEN-01", ["Z2.BETA"]),
                 node("DEC-b", ["Z2.BETA"]), node("REQ-01", ["Z2.BETA"])]
        edges = [edge("DEC-a", "defends", "ATK-01"), edge("DEC-b", "satisfies", "REQ-01"),
                 edge("ATK-01", "obstructs", "REQ-01")]
        out = graph(nodes, edges, "why", "REQ-01")
        assert "holds, argued on" in out
        assert "not argued yet" not in out
        out = graph(nodes, edges + [edge("ATK-01", "awaits", "OPEN-01")], "why", "REQ-01")
        assert re.search(r"not argued yet, argued on [^\n]*\bZ2\.BETA,[^\n]*: obstructed by ATK-01, whose defence "
                         r"awaits an open", out)

    def test_a_changed_open_flags_what_awaits_it(self):
        nodes = [node("REQ-01", ["all"]), node("OPEN-01", ["all"]), node("ARG-01", ["all"])]
        edges = [edge("REQ-01", "awaits", "OPEN-01"), edge("ARG-01", "requires", "REQ-01")]
        code, out = run(nodes, edges, "--what-if", "OPEN-01")
        assert row("REQ-01", "awaits OPEN-01, which changed: re-review") in section(out, "flagged")
        assert "cascade: 0 node(s) stop holding" in out
        code, out = run(nodes, edges[1:], "--what-if", "OPEN-01")
        assert "nothing downstream" in out


class TestCircularity:
    def test_l7_reads_satisfies_against_requires(self):
        # REQ-01 needs ARG-01, and ARG-01's only support is a decision that requires REQ-01
        nodes = [node("ASM-01", ["all"]), node("DEC-a", ["all"]), node("REQ-01", ["all"])]
        edges = [edge("DEC-a", "requires", "ASM-01"), edge("DEC-a", "satisfies", "REQ-01")]
        code, out = run(nodes, edges)
        assert "L-7" not in out
        code, out = run(nodes, edges + [edge("DEC-a", "requires", "REQ-01")])
        assert "ERROR L-7 circular argument: DEC-a -> REQ-01 -> DEC-a" in out
        assert code == 1

    def test_l7_is_checked_place_by_place(self):
        # the two halves of the circle hold on places that share no boundary: no place has the circle
        nodes = [node("ASM-01", ["all"]), node("DEC-a", ["all"]), node("REQ-01", ["all"])]
        edges = [edge("DEC-a", "requires", "ASM-01"), edge("DEC-a", "satisfies", "REQ-01", domain=["Z1.PROD"]),
                 edge("DEC-a", "requires", "REQ-01", domain=["Z2.SCALE"])]
        code, out = run(nodes, edges)
        assert "L-7" not in out
        edges[2]["domain"] = ["Z1.PROD"]
        code, out = run(nodes, edges)
        assert "L-7 circular argument: DEC-a -> REQ-01 -> DEC-a (on Z1.BETA>PROD, Z1.PROD," in out

    def test_l7_reads_a_contradiction_as_a_dependency(self):
        # EVD-01 stands only where ARG-01 holds, and contradicts it: a circle through `contradicts`
        nodes = [node("ARG-01", ["all"]), node("ASM-01", ["all"]), node("EVD-01", ["all"])]
        edges = [edge("ARG-01", "requires", "ASM-01"), edge("EVD-01", "requires", "ASM-01"),
                 edge("EVD-01", "contradicts", "ARG-01")]
        assert "L-7" not in run(nodes, edges)[1]
        code, out = run(nodes, edges + [edge("EVD-01", "requires", "ARG-01")])
        assert "L-7 circular argument: ARG-01 -> EVD-01 -> ARG-01" in out
