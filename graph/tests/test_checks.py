"""The checks new in version 2, each light (one count line, `--list CODE`, never blocking), run with the defect it
exists to catch and corrected: W12 a chosen decision with no premise; W13 a contradiction counting nowhere, or
evidence both backing and contradicting one node; W14 an evidence record that cannot be read; W15 a requirement or
goal serving nothing; W16 a threat aimed at a node that is not a leaf; and the evidence line."""
import datetime

from helpers import LITE, META, edge, node, run


def warned(out, code):
    return f"WARN  {code} " in out


class TestW12:
    def nodes(self):
        return [node("DEC-a", ["all"]), node("REQ-01", ["all"]), node("ASM-01", ["all"])]

    def test_a_chosen_decision_names_its_premise_or_its_excuse(self):
        edges = [edge("DEC-a", "satisfies", "REQ-01")]
        code, out = run(self.nodes(), edges, "--today", "2024-06-01")
        assert code == 0 and warned(out, "W12") and "W12 DEC-a: a chosen decision that states no premise" in out
        code, out = run(self.nodes(), edges + [edge("DEC-a", "requires", "ASM-01")], "--today", "2024-06-01")
        assert not warned(out, "W12")
        code, out = run(self.nodes(), edges, "--today", "2024-06-01",
                        premise_ok={"DEC-a": "a convention of the field, nothing to rest on"})
        assert not warned(out, "W12")

    def test_an_open_is_no_premise_and_a_retired_decision_is_not_asked(self):
        nodes = self.nodes() + [node("OPEN-01", ["all"])]
        edges = [edge("DEC-a", "satisfies", "REQ-01"), edge("DEC-a", "awaits", "OPEN-01")]
        assert "W12 DEC-a" in run(nodes, edges)[1]
        nodes[0]["status"] = "retired"
        assert "W12 DEC-a" not in run(nodes, edges)[1]

    def test_premise_ok_is_checked_lightly(self):
        edges = [edge("DEC-a", "satisfies", "REQ-01"), edge("DEC-a", "requires", "ASM-01")]
        for ok, says in (({"DEC-a": ""}, "meta.premise_ok gives DEC-a no reason"),
                         ({"DEC-zz": "r"}, "meta.premise_ok names DEC-zz, which is not a node"),
                         ({"DEC-a": "r"}, "meta.premise_ok excuses DEC-a, which is not a decision without a premise"),
                         (["DEC-a"], "meta.premise_ok is not a mapping of ID to reason")):
            code, out = run(self.nodes(), edges, "--today", "2024-06-01", premise_ok=ok)
            assert code == 0 and says in out, (ok, out)


class TestW13:
    def test_a_contradiction_counting_nowhere(self):
        nodes = [node("ARG-01", ["Z1.*"]), node("ASM-01", ["all"]), node("EVD-01", ["Z2.BETA"])]
        edges = [edge("ARG-01", "requires", "ASM-01"), edge("EVD-01", "requires", "ASM-01"),
                 edge("EVD-01", "contradicts", "ARG-01")]
        code, out = run(nodes, edges)
        assert "W13 EVD-01 contradicts ARG-01 on no place" in out
        nodes[2]["domain"] = ["Z1.BETA"]
        assert not warned(run(nodes, edges)[1], "W13")

    def test_evidence_both_backing_and_contradicting_one_node(self):
        nodes = [node("ARG-01", ["all"]), node("ASM-01", ["all"]), node("EVD-01", ["all"])]
        edges = [edge("ARG-01", "requires", "ASM-01"), edge("EVD-01", "requires", "ASM-01"),
                 edge("EVD-01", "backs", "ARG-01")]
        assert not warned(run(nodes, edges)[1], "W13")
        code, out = run(nodes, edges + [edge("EVD-01", "contradicts", "ARG-01")])
        assert "W13 EVD-01 both backs and contradicts ARG-01" in out


class TestW14AndTheEvidenceLine:
    def test_an_unreadable_record_and_the_count_line(self):
        nodes = [node("ARG-01", ["all"]), node("ASM-01", ["all"]),
                 node("EVD-01", ["all"], reviewed="2024-01-01T10:00", watch=30),
                 node("EVD-02", ["all"], reviewed=datetime.date(2024, 1, 1), watch=30), node("EVD-03", ["all"])]
        edges = [edge("ARG-01", "requires", "ASM-01")] + [
            x for i in (1, 2, 3) for x in (edge(f"EVD-0{i}", "requires", "ASM-01"), edge(f"EVD-0{i}", "backs", "ARG-01"))]
        code, out = run(nodes, edges, "--today", "2024-06-01")
        assert code == 0
        assert "W14 EVD-01 records a review and needs `reviewed: YYYY-MM-DD`" in out
        assert "evidence: 1 stale (keeps its bound, reaches no place), 0 not checkable here, 1 with no record" in out
        assert "stale: 1\n  EVD-02: past its watch" in out
        assert "unrecorded: 1\n  EVD-03" in out           # an unreadable record is W14's, and not judged either

    def test_no_evidence_no_line(self):
        code, out = run([node("ASM-01", ["all"])], [])
        assert "evidence:" not in out


class TestW15:
    def test_a_requirement_or_goal_serving_nothing(self):
        nodes = [node("REQ-01", ["all"]), node("DEC-a", ["all"]), node("GOAL-01", ["all"]), node("OBJ-01")]
        edges = [edge("DEC-a", "satisfies", "REQ-01")]
        code, out = run(nodes, edges)
        assert "W15 REQ-01: a requirement that serves nothing" in out
        assert "W15 GOAL-01: a goal that serves nothing" in out
        edges += [edge("REQ-01", "satisfies", "GOAL-01"), edge("GOAL-01", "satisfies", "OBJ-01")]
        assert not warned(run(nodes, edges)[1], "W15")

    def test_being_required_or_defending_is_serving(self):
        nodes = [node("REQ-01", ["all"]), node("REQ-02", ["all"]), node("DEC-a", ["all"]), node("GOAL-01", ["all"]),
                 node("ATK-01", ["all"])]
        edges = [edge("DEC-a", "satisfies", "REQ-01"), edge("DEC-a", "satisfies", "REQ-02"),
                 edge("REQ-01", "satisfies", "GOAL-01"), edge("REQ-01", "requires", "REQ-02"),
                 edge("REQ-02", "defends", "ATK-01")]
        out = run(nodes, edges)[1]
        assert "W15 REQ-02" not in out
        # being required alone is serving
        out = run(nodes, edges[:-1])[1]
        assert "W15 REQ-02" not in out
        assert "W15 REQ-02" in run(nodes, edges[:3])[1]

    def test_asked_only_where_the_profile_has_something_to_serve(self):
        # the lite profile has no goal: a requirement there is not asked what it serves
        nodes = [node("REQ-01"), node("DEC-a")]
        out = run(nodes, [edge("DEC-a", "satisfies", "REQ-01")], base=LITE)[1]
        assert not warned(out, "W15")


class TestW16:
    def test_a_threat_on_a_node_refined_further(self):
        nodes = [node("REQ-01", ["all"]), node("REQ-02", ["all"]), node("DEC-a", ["all"]), node("ATK-01", ["all"])]
        edges = [edge("DEC-a", "satisfies", "REQ-01"), edge("DEC-a", "satisfies", "REQ-02"),
                 edge("REQ-01", "requires", "REQ-02"), edge("ATK-01", "obstructs", "REQ-02")]
        assert not warned(run(nodes, edges)[1], "W16")          # REQ-02 is a leaf
        code, out = run(nodes, edges[:3] + [edge("ATK-01", "obstructs", "REQ-01")])
        assert "W16 ATK-01 obstructs REQ-01, which is refined further" in out
        # satisfied by a requirement (a version 1 link the families refuse): refined too
        code, out = run(nodes, [edge("DEC-a", "satisfies", "REQ-02"), edge("REQ-02", "satisfies", "REQ-01"),
                                edge("ATK-01", "obstructs", "REQ-01")])
        assert "W16 ATK-01 obstructs REQ-01, which is refined further" in out

    def test_a_threat_on_a_goal_is_also_listed(self):
        nodes = [node("GOAL-01", ["all"]), node("ATK-01", ["all"])]
        code, out = run(nodes, [edge("ATK-01", "obstructs", "GOAL-01")])
        assert "ERROR W0" in out and "W16 ATK-01 obstructs GOAL-01" in out


def test_no_new_check_blocks():
    # every check above fires at once on one graph and the exit code stays 0 where no error is present
    nodes = [node("DEC-a", ["all"]), node("REQ-01", ["all"]), node("REQ-02", ["all"]), node("ATK-01", ["all"]),
             node("ASM-01", ["all"]), node("EVD-01", ["Z3.DEV"]), node("ARG-01", ["Z1.*"]), node("GOAL-01", ["all"])]
    edges = [edge("DEC-a", "satisfies", "REQ-01"), edge("DEC-a", "satisfies", "REQ-02"),
             edge("REQ-01", "requires", "REQ-02"), edge("ATK-01", "obstructs", "REQ-01"),
             edge("ARG-01", "requires", "ASM-01"), edge("EVD-01", "requires", "ASM-01"),
             edge("EVD-01", "contradicts", "ARG-01")]
    code, out = run(nodes, edges, "--today", "2024-06-01")
    for c in ("W12", "W13", "W15", "W16"):
        assert warned(out, c), (c, out)
    assert code == 0, out
    assert dict(META)["kinds"]
