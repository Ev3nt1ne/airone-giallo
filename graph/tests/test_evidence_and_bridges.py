"""Evidence is any measurement or record, and a bridge is needed only to carry it beyond what it measured (0.4.5).

Evidence names its kind in `source`, one of a closed list (`test`, `run`, `paper`, `proof`, `data`, `record`,
`document`, `other`). Evidence that names no `stand_in` measured its own places and needs no bridge there; evidence
that names one was measured on a stand-in and requires a bridge (W6). A bridge is any assertion the evidence requires
that the profile's row allows (an assumption, about the world or about an agent, a requirement, a decision): the evidence
stands only where it holds, and reaches its places. A record that rested on assertions leaves the graph for the
documents, never as a candidate gate assertion.
"""
import pytest
import yaml

from specgraph.convert import convert
from specgraph.engine import Logic, build_indexes, grid_of, node_domains
from helpers import FIXTURES, META, edge, node, run

TODAY = ("--today", "2024-06-01")


def logic(nodes, edges, **meta_over):
    meta = dict(META, **meta_over)
    byid, _, _ = build_indexes(nodes, edges)
    grid = grid_of(meta)
    return Logic(meta, nodes, edges, byid, grid, node_domains(nodes, grid), {})


def statistics(nid="EVD-01", domain=None):
    """Evidence of the statistics kind: a figure an office published, reviewed and watched, measured on no stand-in."""
    return node(nid, domain, source="data", stand_in=None, reviewed="2024-03-01", watch=365)


class TestAnyMeasurement:
    def nodes(self, evidence):
        return [node("REQ-01"), node("DEC-a"), node("ASM-01"), evidence]

    def edges(self):
        return [edge("DEC-a", "satisfies", "REQ-01"), edge("DEC-a", "requires", "ASM-01"),
                edge("EVD-01", "backs", "ASM-01")]

    def test_statistics_used_for_what_they_measured_need_no_bridge(self):
        # no axes: one place, which the statistics measured; no stand-in, no bridge, and the lint is clean
        code, out = run(self.nodes(statistics()), self.edges(), *TODAY, axes=[])
        assert code == 0, out
        assert "W6" not in out and "W10" not in out, out
        lg = logic(self.nodes(statistics()), self.edges(), axes=[])
        assert (lg.outcome("ASM-01", "all"), lg.knowledge("ASM-01", "all")) == ("holds", "measured")
        assert lg.outcome("EVD-01", "all") == "stands"

    def test_on_places_statistics_measure_their_own_and_reach_no_further_without_a_bridge(self):
        both = ["Z1.*", "Z2.*"]
        nodes = [node("REQ-01", both), node("DEC-a", both), node("ASM-01", both), statistics(domain=["Z1.*"])]
        code, out = run(nodes, self.edges(), *TODAY)
        assert code == 0, out
        assert "W6" not in out and "ERROR W10" not in out, out
        lg = logic(nodes, self.edges())
        assert (lg.outcome("ASM-01", "Z1.PROD"), lg.knowledge("ASM-01", "Z1.PROD")) == ("holds", "measured")
        # beyond what it measured the claim is not argued yet, a hole, never an error of the file
        assert lg.outcome("ASM-01", "Z2.PROD") == "not argued yet"
        assert lg.why_not("ASM-01", "Z2.PROD") == [
            "beyond its evidence here: EVD-01 does not reach this place, nor does a bridge it requires"]

    def test_source_is_one_of_a_closed_list_and_stand_in_is_optional(self):
        for source in ("test", "run", "paper", "proof", "data", "record", "document", "other"):
            ev = node("EVD-01", source=source, stand_in=None, reviewed="2024-03-01", watch=365)
            code, out = run(self.nodes(ev), self.edges(), *TODAY, axes=[])
            assert code == 0 and "W10" not in out, (source, out)
        # any other value is flagged as an unknown attribute value is: an error naming the list
        for source in ("a register of births", "statistics", "Test"):
            ev = node("EVD-01", source=source, stand_in=None, reviewed="2024-03-01", watch=365)
            code, out = run(self.nodes(ev), self.edges(), *TODAY, axes=[])
            assert code == 1, (source, out)
            assert f"ERROR W10 EVD-01's `source` is {source!r}; one of test, run, paper, proof, data, record, " \
                   "document, other" in out, out
        # a `source` on a kind that carries none is read by no tool: a light warning, never an error
        nodes = self.nodes(statistics())
        nodes[1]["source"] = "a meeting"
        code, out = run(nodes, self.edges(), *TODAY, axes=[])
        assert code == 0, out
        assert "W10 DEC-a is a decision, which carries no `source`: no tool reads it there" in out


class TestBridges:
    def nodes(self, bridge):
        return [node("ARG-01", ["all"]), node("ASM-01", ["all"]), node("EVD-01", ["Z2.BETA"]), bridge,
                node("DEC-b", ["all"]), node("REQ-02", ["all"])]

    def edges(self, bridge_id):
        return [edge("ARG-01", "requires", "ASM-01"), edge("EVD-01", "backs", "ARG-01"),
                edge("EVD-01", "requires", bridge_id), edge("DEC-b", "satisfies", "REQ-02")]

    BRIDGES = {
        "a given assumption about the world": (lambda d: node("ASM-09", d), []),
        "a given assumption about an agent": (lambda d: node("EXP-09", d, support="given"), []),
        "a requirement": (lambda d: node("REQ-09", d), [edge("DEC-b", "satisfies", "REQ-09")]),
        "a decision": (lambda d: node("DEC-c", d), [edge("DEC-c", "satisfies", "REQ-02")]),
    }

    def bridged(self, kind, domain=("Z2.BETA", "Z3.*")):
        make, extra = self.BRIDGES[kind]
        bridge = make(list(domain))
        return self.nodes(bridge), self.edges(bridge["id"]) + extra

    def test_evidence_measured_on_a_stand_in_needs_a_bridge(self):
        nodes, edges = self.bridged("a requirement")
        code, out = run(nodes, edges[:2] + edges[3:], *TODAY)          # the bench test, and no bridge
        assert "ERROR W6 EVD-01 was measured on 'the test bench' and requires no bridge covering its places" in out
        assert code == 1
        nodes[3]["domain"] = ["Z3.*"]                                  # a bridge that misses its own place
        assert "ERROR W6 EVD-01 was measured on 'the test bench'" in run(nodes, edges, *TODAY)[1]

    @pytest.mark.parametrize("kind", sorted(BRIDGES))
    def test_each_kind_the_row_allows_is_a_bridge_the_lint_accepts(self, kind):
        code, out = run(*self.bridged(kind), *TODAY)
        assert "W6" not in out and "W0" not in out, out

    def test_an_assumption_about_an_agent_is_a_bridge_the_row_allows(self):
        # "the test users behave as the real users do": someone can make it false, and it still carries the result
        nodes, edges = self.bridged("a given assumption about an agent")
        assert nodes[3]["about"] == "agent"
        code, out = run(nodes, edges, *TODAY)
        assert code == 0, out
        assert "W0" not in out and "W6" not in out, out

    @pytest.mark.parametrize("kind", sorted(BRIDGES))
    def test_each_bridge_carries_the_evidence_to_its_places(self, kind):
        lg = logic(*self.bridged(kind))
        assert (lg.outcome("ARG-01", "Z2.BETA"), lg.knowledge("ARG-01", "Z2.BETA")) == ("holds", "measured")
        assert (lg.outcome("ARG-01", "Z3.SCALE"), lg.knowledge("ARG-01", "Z3.SCALE")) == ("holds", "measured")
        assert lg.outcome("ARG-01", "Z1.SCALE") == "not argued yet"

    @pytest.mark.parametrize("kind", sorted(BRIDGES))
    def test_a_bridge_that_fails_does_what_it_did_before(self, kind):
        # evidence on Z3.SCALE contradicts the bridge there: the claim keeps its reach (the bound does not read
        # standing) and is no longer measured there; on the evidence's own place nothing moves
        nodes, edges = self.bridged(kind)
        bridge = nodes[3]["id"]
        nodes.append(statistics("EVD-02", domain=["Z3.SCALE"]))
        edges.append(edge("EVD-02", "contradicts", bridge))
        lg = logic(nodes, edges)
        assert lg.outcome(bridge, "Z3.SCALE") == "fails"
        assert (lg.outcome("ARG-01", "Z3.SCALE"), lg.knowledge("ARG-01", "Z3.SCALE")) == ("holds", "argued")
        assert lg.knowledge("ARG-01", "Z2.BETA") == "measured"
        # contradicted on the evidence's own place, the bridge leaves the evidence standing nowhere
        nodes[-1]["domain"] = ["Z2.BETA"]
        lg = logic(nodes, edges)
        assert lg.outcome("EVD-01", "Z2.BETA") == "does not stand"
        assert lg.knowledge("ARG-01", "Z2.BETA") == "argued"


class TestGateExitsLeaveTheGraph:
    def test_a_record_resting_on_assertions_is_listed_for_the_documents_and_never_as_a_gate(self):
        v1 = yaml.safe_load((FIXTURES / "v1_profile_full.yml").read_text())["meta"]
        nodes = [{"id": "REQ-01", "kind": "requirement", "support": "satisfier", "statement": "s", "where": "w"},
                 {"id": "DEC-a", "kind": "decision", "support": "chosen", "statement": "s", "where": "w"},
                 {"id": "REC-01", "kind": "record", "statement": "The first milestone is passed.", "where": "plan.md"}]
        edges = [{"from": "REC-01", "type": "requires", "to": "REQ-01"},
                 {"from": "DEC-a", "type": "satisfies", "to": "REQ-01"}]
        data, report = convert({"meta": v1, "nodes": nodes, "edges": edges})
        left = "\n".join(report["left the graph"])
        assert "REC-01 (record): The first milestone is passed. [plan.md] — rested on REQ-01: the document that " \
               "keeps it cites them by ID" in left
        assert "gate" not in left
        assert {n["id"] for n in data["nodes"]} == {"REQ-01", "DEC-a"}
