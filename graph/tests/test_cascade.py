"""The cascade (--what-if) and the read side on version 2 files: what a change makes stop holding, what still holds
on fewer legs, what is flagged, and how `at`, `why`, `show` and `draw` show what the engine computes."""
import re

from specgraph.engine import read_as_logic
from helpers import META, edge, graph, node, report, run, section


def row(nid, reason):
    return f"{nid:<22} [{reason}]"


class TestCascadeRule:
    """A premise lost spreads; a satisfier lost spreads once every satisfier is lost, and otherwise warns; backing
    flags; a warning or a flag stops where it lands; defenders warn or flag their threat. Place by place, on what the
    graph makes hold rather than on declared statuses."""

    def test_necessary_fails_and_spreads(self):
        nodes = [node("ASM-01", ["all"]), node("ARG-01", ["all"]), node("ARG-02", ["all"])]
        edges = [edge("ARG-01", "requires", "ASM-01"), edge("ARG-02", "requires", "ARG-01")]
        code, out = run(nodes, edges, "--what-if", "ASM-01")
        lost = section(out, "stop holding")
        assert row("ARG-01", "requires ASM-01") + " on every cell" in lost
        assert row("ARG-02", "requires ARG-01 (failed)") + " on every cell" in lost
        assert "suspect" not in out          # a status version 2 dropped: the report names outcomes only

    def test_sufficient_every_supporter_lost_fails_and_spreads(self):
        nodes = [node("DEC-a", ["all"]), node("REQ-01", ["all"]), node("ARG-01", ["all"])]
        edges = [edge("DEC-a", "satisfies", "REQ-01"), edge("ARG-01", "requires", "REQ-01")]
        code, out = run(nodes, edges, "--what-if", "DEC-a")
        lost = section(out, "stop holding")
        assert row("REQ-01", "UNSATISFIED — every satisfier lost (DEC-a)") in lost
        assert row("ARG-01", "requires REQ-01 (failed)") in lost

    def test_sufficient_judged_when_nothing_more_fails(self):
        # DEC-a fails at the first step, DEC-b at the second: REQ-01 loses both and fails, not a warning
        nodes = [node("ASM-01", ["all"]), node("DEC-a", ["all"]), node("DEC-b", ["all"]),
                 node("ARG-02", ["all"]), node("REQ-01", ["all"])]
        edges = [edge("DEC-a", "requires", "ASM-01"), edge("ARG-02", "requires", "ASM-01"),
                 edge("DEC-b", "requires", "ARG-02"), edge("DEC-a", "satisfies", "REQ-01"),
                 edge("DEC-b", "satisfies", "REQ-01")]
        code, out = run(nodes, edges, "--what-if", "ASM-01")
        assert row("REQ-01", "UNSATISFIED — every satisfier lost (DEC-a, DEC-b)") in section(out, "stop holding")
        assert "REQ-01" not in section(out, "still hold")

    def test_sufficient_some_supporters_left_warns_and_stops(self):
        nodes = [node("DEC-a", ["all"]), node("DEC-b", ["all"]), node("REQ-01", ["all"]), node("ARG-01", ["all"])]
        edges = [edge("DEC-a", "satisfies", "REQ-01"), edge("DEC-b", "satisfies", "REQ-01"),
                 edge("ARG-01", "requires", "REQ-01")]
        code, out = run(nodes, edges, "--what-if", "DEC-a")
        assert row("REQ-01", "satisfier DEC-a lost (others remain: DEC-b)") in section(out, "still hold")
        assert "cascade: 0 node(s) stop holding" in out
        assert "ARG-01 " not in report(out)

    def test_backing_changed_bounds_what_it_alone_reached(self):
        # the evidence is the only backing of ARG-01: changed, it stops counting, and ARG-01 is beyond its evidence
        nodes = [node("ASM-01", ["all"]), node("EVD-01", ["all"]), node("ARG-01", ["all"]), node("ARG-02", ["all"])]
        edges = [edge("ARG-01", "requires", "ASM-01"), edge("EVD-01", "requires", "ASM-01"),
                 edge("EVD-01", "backs", "ARG-01"), edge("ARG-02", "requires", "ARG-01")]
        code, out = run(nodes, edges, "--what-if", "EVD-01")
        lost = section(out, "stop holding")
        assert row("ARG-01", "its evidence EVD-01 changed: beyond what its other evidence reaches (now not argued "
                             "yet)") in lost
        assert row("ARG-02", "requires ARG-01 (now not argued yet)") in lost
        # with a second backing reaching the same places, the claim stays, and is flagged
        nodes.append(node("EVD-02", ["all"]))
        edges += [edge("EVD-02", "requires", "ASM-01"), edge("EVD-02", "backs", "ARG-01")]
        code, out = run(nodes, edges, "--what-if", "EVD-01")
        assert "cascade: 0 node(s) stop holding" in out
        assert row("ARG-01", "evidence EVD-01 lost") in section(out, "flagged")

    def test_evidence_falls_with_its_bridge(self):
        # EVD-01 stands for the system only while ASM-02 holds: losing ASM-02 flags the evidence and what it backs
        nodes = [node("ASM-01", ["all"]), node("ASM-02", ["all"]), node("EVD-01", ["all"]), node("ARG-01", ["all"])]
        edges = [edge("ARG-01", "requires", "ASM-01"), edge("EVD-01", "backs", "ARG-01"),
                 edge("EVD-01", "requires", "ASM-02")]
        code, out = run(nodes, edges, "--what-if", "ASM-02")
        flagged = section(out, "flagged")
        assert row("EVD-01", "rests on ASM-02, lost") in flagged
        assert row("ARG-01", "evidence EVD-01 lost") in flagged
        assert "cascade: 0 node(s) stop holding" in out

    def test_defender_lost_warns_then_flags_the_threat(self):
        nodes = [node("ASM-01", ["all"]), node("ARG-01", ["all"]), node("ARG-02", ["all"]),
                 node("ATK-01", ["all"]), node("REQ-01", ["all"])]
        edges = [edge("ARG-01", "requires", "ASM-01"), edge("ARG-02", "requires", "ASM-01"),
                 edge("ARG-01", "defends", "ATK-01"), edge("ARG-02", "defends", "ATK-01")]
        code, out = run(nodes, edges, "--what-if", "ARG-01")
        assert row("ATK-01", "defender ARG-01 lost (others remain: ARG-02)") in section(out, "still hold")
        code, out = run(nodes, edges[:3], "--what-if", "ARG-01")
        assert row("ATK-01", "UNDEFENDED — defender ARG-01 lost, none remains") in section(out, "flagged")
        # the other defender is not argued yet (it rests on a requirement nothing satisfies): named as such
        code, out = run(nodes, edges + [edge("ARG-02", "requires", "REQ-01")], "--what-if", "ARG-01")
        assert row("ATK-01", "UNDEFENDED — defender ARG-01 lost; left, not argued yet: ARG-02") \
            in section(out, "flagged")

    def test_fails_only_where_the_edge_holds(self):
        nodes = [node("ASM-01", ["all"]), node("ARG-01", ["Z1.*"])]
        edges = [edge("ARG-01", "requires", "ASM-01", domain=["Z1.PROD"])]
        code, out = run(nodes, edges, "--what-if", "ASM-01")
        assert row("ARG-01", "requires ASM-01") + " on Z1.PROD\n" in section(out, "stop holding") + "\n"

    def test_each_cell_has_its_own_satisfiers(self):
        nodes = [node("REQ-01", ["Z2.BETA", "Z2.SCALE"]), node("DEC-a", ["Z2.BETA", "Z2.SCALE"]),
                 node("DEC-b", ["Z2.BETA", "Z2.SCALE"])]
        edges = [edge("DEC-a", "satisfies", "REQ-01", domain=["Z2.BETA"]),
                 edge("DEC-b", "satisfies", "REQ-01", domain=["Z2.SCALE"])]
        code, out = run(nodes, edges, "--what-if", "DEC-a")
        assert row("REQ-01", "UNSATISFIED — every satisfier lost (DEC-a)") + " on Z2.BETA" in section(out, "stop holding")
        assert "REQ-01" not in section(out, "still hold")

    def test_a_satisfier_that_does_not_hold_is_no_leg(self):
        # DEC-b rests on a requirement nothing satisfies: it is not argued yet, so losing DEC-a leaves REQ-01 with
        # no satisfier that holds, not "on fewer legs"
        nodes = [node("DEC-a", ["all"]), node("DEC-b", ["all"]), node("REQ-01", ["all"]), node("REQ-02", ["all"])]
        edges = [edge("DEC-a", "satisfies", "REQ-01"), edge("DEC-b", "satisfies", "REQ-01"),
                 edge("DEC-b", "requires", "REQ-02")]
        code, out = run(nodes, edges, "--what-if", "DEC-a")
        assert row("REQ-01", "no satisfier holds; what is left is not argued yet") in section(out, "stop holding")
        assert "REQ-01" not in section(out, "still hold")

    def test_not_argued_yet_is_not_a_failure(self):
        nodes = [node("ASM-01", ["all"]), node("ARG-01", ["all"]), node("REQ-01", ["all"])]
        edges = [edge("ARG-01", "requires", "ASM-01"), edge("ARG-01", "requires", "REQ-01")]
        code, out = run(nodes, edges, "--what-if", "ASM-01")
        assert "cascade: 0 node(s) stop holding" in out
        assert row("ARG-01", "not argued yet there") in section(out, "did not hold")

    def test_a_required_node_absent_from_a_place_is_not_argued_yet(self):
        nodes = [node("ARG-01", ["all"]), node("ASM-01", ["Z2.*"])]
        lg = read_as_logic(dict(META), nodes, [edge("ARG-01", "requires", "ASM-01")])
        assert lg.outcome("ARG-01", "Z2.BETA") == "holds"
        assert lg.outcome("ARG-01", "Z1.BETA") == "not argued yet"
        assert lg.why_not("ARG-01", "Z1.BETA") == ["requires ASM-01, not stated for this place"]

    def test_a_retired_premise_is_named_with_its_status(self):
        nodes = [node("ARG-01", ["all"]), node("ASM-01", ["all"], status="retired")]
        lg = read_as_logic(dict(META), nodes, [edge("ARG-01", "requires", "ASM-01")])
        assert lg.outcome("ARG-01", "Z1.BETA") == "not argued yet"
        assert lg.why_not("ARG-01", "Z1.BETA") == ["requires ASM-01, which is retired"]

    def test_a_start_that_does_not_hold_is_said(self):
        nodes = [node("ARG-01", ["all"]), node("REQ-01", ["all"]), node("ATK-01", ["all"])]
        edges = [edge("ARG-01", "requires", "REQ-01"), edge("ARG-01", "defends", "ATK-01")]
        code, out = run(nodes, edges, "--what-if", "ARG-01")
        assert "note: ARG-01, on every cell: not argued yet there" in out
        assert "cascade: nothing changes downstream — where something rests on it, it does not hold now" in out

    def test_what_still_holds_shields_what_rests_on_it(self):
        nodes = [node("DEC-a", ["all"]), node("DEC-b", ["all"]), node("REQ-01", ["all"]),
                 node("REQ-02", ["all"]), node("ARG-01", ["all"])]
        edges = [edge("DEC-a", "satisfies", "REQ-01"), edge("DEC-b", "satisfies", "REQ-01"),
                 edge("ARG-01", "requires", "REQ-01"), edge("ARG-01", "requires", "REQ-02")]
        code, out = run(nodes, edges, "--what-if", "DEC-a")
        assert "REQ-01" in section(out, "still hold")
        assert "ARG-01" not in report(out)

    def test_support_through_itself_fails(self):
        # DEC-a holds only if REQ-01 does, and REQ-01 only because of DEC-a: neither holds
        nodes = [node("ASM-01", ["all"]), node("DEC-a", ["all"]), node("REQ-01", ["all"])]
        edges = [edge("DEC-a", "requires", "ASM-01"), edge("DEC-a", "requires", "REQ-01"),
                 edge("DEC-a", "satisfies", "REQ-01")]
        code, out = run(nodes, edges, "--what-if", "ASM-01")
        assert row("DEC-a", "fails there already") in section(out, "did not hold")


class TestBase:
    """The base is fixed by the kind (and by `support` on an assumption): a decision is chosen; an objective, a
    goal and a requirement need a satisfier; a goal refined into required sub-goals is argued from them."""

    def test_the_kind_decides_the_base(self):
        nodes = [node("ASM-01", ["all"]), node("ARG-01", ["all"]), node("REQ-01", ["all"]),
                 node("EXP-01", ["all"]), node("DEC-a", ["all"])]
        edges = [edge("ARG-01", "requires", "ASM-01"), edge("REQ-01", "requires", "ASM-01"),
                 edge("EXP-01", "requires", "ASM-01"), edge("DEC-a", "requires", "ASM-01")]
        out = graph(nodes, edges, "at", "Z2.BETA")
        held, open_ = out.split("  not argued yet (2)")
        assert "ARG-01" in held and "DEC-a" in held and "ASM-01" in held
        assert "REQ-01" in open_ and "EXP-01" in open_
        assert "↳ no satisfier yet" in open_

    def test_a_goal_refined_into_required_sub_goals_is_argued_from_them(self):
        nodes = [node("GOAL-01", ["all"]), node("GOAL-02", ["all"]), node("GOAL-03", ["all"]),
                 node("REQ-01", ["all"]), node("DEC-a", ["all"])]
        edges = [edge("GOAL-01", "requires", "GOAL-02"), edge("GOAL-01", "requires", "GOAL-03"),
                 edge("REQ-01", "satisfies", "GOAL-02"), edge("DEC-a", "satisfies", "REQ-01")]
        lg = read_as_logic(dict(META), nodes, edges)
        assert lg.outcome("GOAL-02", "Z1.BETA") == "holds"
        assert lg.outcome("GOAL-03", "Z1.BETA") == "not argued yet"            # no satisfier yet
        assert lg.outcome("GOAL-01", "Z1.BETA") == "not argued yet"
        assert lg.why_not("GOAL-01", "Z1.BETA") == ["requires GOAL-03 (not argued yet)"]
        lg = read_as_logic(dict(META), nodes, edges + [edge("REQ-01", "satisfies", "GOAL-03")])
        assert lg.outcome("GOAL-01", "Z1.BETA") == "holds"
        # a goal with a satisfier too is read by its satisfier: an alternative refinement
        nodes.append(node("REQ-02", ["all"]))
        lg = read_as_logic(dict(META), nodes, edges + [edge("REQ-01", "satisfies", "GOAL-03"),
                                                       edge("REQ-02", "satisfies", "GOAL-01")])
        assert lg.outcome("GOAL-01", "Z1.BETA") == "not argued yet"
        assert "no satisfier holds (REQ-02 not argued yet)" in lg.why_not("GOAL-01", "Z1.BETA")

    def test_a_goal_is_refined_only_where_a_link_to_a_sub_goal_counts(self):
        # GOAL-01 requires its sub-goal on zone Z1 only: there it is argued from it; on Z2 nothing refines it and,
        # with no satisfier, it is not argued yet, never held on no footing at all
        nodes = [node("GOAL-01", ["all"]), node("GOAL-02", ["all"]), node("REQ-01", ["all"]), node("DEC-a", ["all"])]
        edges = [edge("GOAL-01", "requires", "GOAL-02", domain=["Z1.*"]), edge("REQ-01", "satisfies", "GOAL-02"),
                 edge("DEC-a", "satisfies", "REQ-01")]
        lg = read_as_logic(dict(META), nodes, edges)
        assert lg.outcome("GOAL-01", "Z1.BETA") == "holds"
        assert lg.outcome("GOAL-01", "Z2.BETA") == "not argued yet"
        assert lg.why_not("GOAL-01", "Z2.BETA") == ["no satisfier yet"]

    def test_a_goal_with_neither_is_not_argued_yet(self):
        lg = read_as_logic(dict(META), [node("GOAL-01", ["all"]), node("OBJ-01")], [])
        assert lg.outcome("GOAL-01", "Z1.BETA") == "not argued yet"
        assert lg.outcome("OBJ-01", "Z1.BETA") == "not argued yet"
        assert lg.why_not("GOAL-01", "Z1.BETA") == ["no satisfier yet"]


class TestObstruction:
    """A threat that obstructs a node keeps it from holding until one of its defenders holds; it never makes it
    fail."""

    @staticmethod
    def base(defenders=("ARG-02",)):
        nodes = [node("DEC-a", ["all"]), node("REQ-01", ["all"]), node("ARG-01", ["all"]), node("ATK-01", ["all"]),
                 node("ASM-01", ["all"]), node("ASM-02", ["all"])]
        edges = [edge("DEC-a", "satisfies", "REQ-01"), edge("ARG-01", "requires", "REQ-01"),
                 edge("ATK-01", "obstructs", "REQ-01")]
        for i, d in enumerate(defenders):
            nodes.append(node(d, ["all"]))
            edges += [edge(d, "defends", "ATK-01"), edge(d, "requires", f"ASM-0{i + 1}")]
        return nodes, edges

    def test_no_defender_yet_is_not_argued_yet(self):
        nodes, edges = self.base(defenders=())
        out = graph(nodes, edges, "at", "Z2.BETA")
        assert "↳ obstructed by ATK-01, no defender yet" in out
        open_ = out.split("  not argued yet (2)")[1]
        assert "REQ-01" in open_
        assert "ARG-01" in open_

    def test_a_defence_lost_leaves_the_target_not_argued_yet(self):
        nodes, edges = self.base()
        code, out = run(nodes, edges, "--what-if", "ASM-01")
        lost = section(out, "stop holding")
        assert row("REQ-01", "obstructed by ATK-01: defender ARG-02 lost") in lost
        assert row("ARG-01", "requires REQ-01 (now not argued yet)") in lost
        assert "UNDEFENDED — defender ARG-02 lost" in out

    def test_a_failing_defender_never_fails_the_target(self):
        # the defender fails (its premise is contradicted by evidence that stands): the threat is undefended, and
        # the requirement it obstructs is not argued yet, not failed
        nodes, edges = self.base()
        nodes.append(node("EVD-01", ["all"]))
        nodes.append(node("ASM-03", ["all"]))
        edges += [edge("EVD-01", "requires", "ASM-03"), edge("EVD-01", "contradicts", "ASM-01")]
        lg = read_as_logic(dict(META), nodes, edges)
        assert lg.outcome("ASM-01", "Z1.BETA") == "fails"
        assert lg.outcome("ARG-02", "Z1.BETA") == "fails"
        assert lg.outcome("ATK-01", "Z1.BETA") == "undefended"
        assert lg.outcome("REQ-01", "Z1.BETA") == "not argued yet"
        assert lg.why_not("REQ-01", "Z1.BETA") == ["obstructed by ATK-01, no defender holds (ARG-02 fails)"]

    def test_a_defender_left_keeps_the_target(self):
        nodes, edges = self.base(defenders=("ARG-02", "ARG-03"))
        code, out = run(nodes, edges, "--what-if", "ASM-01")
        assert "REQ-01" not in section(out, "stop holding")
        assert "defender ARG-02 lost (others remain: ARG-03)" in out

    def test_what_rests_on_a_defence_is_listed_where_it_did_not_hold(self):
        nodes, edges = self.base()
        nodes = [n for n in nodes if n["id"] != "DEC-a"]
        edges = [e for e in edges if e["from"] != "DEC-a"]
        code, out = run(nodes, edges, "--what-if", "ARG-02")
        assert row("REQ-01", "not argued yet there") in section(out, "did not hold")

    def test_a_defence_resting_on_its_target_is_circular(self):
        nodes, edges = self.base()
        edges.append(edge("ARG-02", "requires", "REQ-01"))
        code, out = run(nodes, edges)
        assert "L-7 circular argument" in out
        code, out = run(*self.base())
        assert "L-7" not in out

    def test_a_threat_changed_sets_its_defence_aside(self):
        nodes, edges = self.base()
        code, out = run(nodes, edges, "--what-if", "ATK-01")
        lost = section(out, "stop holding")
        assert row("REQ-01", "obstructed by ATK-01: its defence set aside") in lost
        assert row("ARG-01", "requires REQ-01 (now not argued yet)") in lost
        nodes, edges = self.base(defenders=())
        code, out = run(nodes, edges, "--what-if", "ATK-01")
        assert "note: ATK-01, on every cell: undefended there already" in out

    def test_a_defence_on_credit_is_shown_apart(self):
        # a chosen decision and an assumption taken as given are known only on credit; an argued defender is not
        nodes = [node("ATK-01", ["all"]), node("DEC-a", ["all"]), node("ARG-01", ["all"]), node("ASM-01", ["all"]),
                 node("REQ-01", ["all"]), node("DEC-b", ["all"]), node("EVD-01", ["all"])]
        edges = [edge("DEC-a", "defends", "ATK-01")]
        lg = read_as_logic(dict(META), nodes, edges)
        assert lg.outcome("ATK-01", "Z1.BETA") == "defended on credit"
        lg = read_as_logic(dict(META), nodes, edges + [edge("ASM-01", "defends", "ATK-01")])
        assert lg.outcome("ATK-01", "Z1.BETA") == "defended on credit"
        more = edges + [edge("ARG-01", "requires", "ASM-01"), edge("ARG-01", "defends", "ATK-01")]
        lg = read_as_logic(dict(META), nodes, more)
        assert lg.outcome("ATK-01", "Z1.BETA") == "defended"
        # a decision backed by evidence that stands is measured, not taken on credit
        backed = edges + [edge("EVD-01", "requires", "ASM-01"), edge("EVD-01", "backs", "DEC-a")]
        lg = read_as_logic(dict(META), nodes, backed)
        assert lg.knowledge("DEC-a", "Z1.BETA") == "measured"
        assert lg.outcome("ATK-01", "Z1.BETA") == "defended"


class TestGraphView:
    """The read side shows what the engine computes, not what a domain or a status declares."""

    def test_at_groups_by_what_holds_there(self):
        nodes = [node("DEC-a", ["Z2.BETA"]), node("REQ-01", ["Z2.BETA"]), node("REQ-02", ["Z2.BETA"]),
                 node("ARG-01", ["Z2.BETA"]), node("DEC-old", ["Z2.BETA"], status="retired"),
                 node("OPEN-01", ["Z2.BETA"])]
        edges = [edge("DEC-a", "satisfies", "REQ-01"), edge("ARG-01", "requires", "REQ-02")]
        out = graph(nodes, edges, "at", "Z2.BETA")
        assert "computed there: 2 holds, 2 not argued yet, 0 fails" in out
        held, open_ = out.split("  not argued yet (2)")
        assert "DEC-a" in held and "REQ-01" in held
        assert "ARG-01" not in held
        assert "↳ requires REQ-02 (not argued yet)" in open_
        assert "↳ no satisfier yet" in open_
        rest = open_.split("no truth value")[1]
        assert "DEC-old" in rest and "OPEN-01" in rest

    def test_a_failure_is_said_with_its_cause(self):
        # ARG-01 and ARG-02 rest on each other, so neither holds; REQ-01's only satisfier rests on ARG-01
        nodes = [node("ARG-01", ["Z2.BETA"]), node("ARG-02", ["Z2.BETA"]), node("REQ-01", ["Z2.BETA"]),
                 node("DEC-a", ["Z2.BETA"])]
        edges = [edge("ARG-01", "requires", "ARG-02"), edge("ARG-02", "requires", "ARG-01"),
                 edge("DEC-a", "requires", "ARG-01"), edge("DEC-a", "satisfies", "REQ-01")]
        out = graph(nodes, edges, "at", "Z2.BETA")
        assert "computed there: 0 holds, 0 not argued yet, 4 fails" in out
        assert "↳ no satisfier holds (DEC-a fails)" in out
        assert "↳ requires ARG-02 (fails)" in out

    def test_why_says_where_it_holds_and_why_not(self):
        nodes = [node("DEC-a", ["Z2.BETA"]), node("REQ-01", ["Z2.BETA", "Z2.PROD"])]
        edges = [edge("DEC-a", "satisfies", "REQ-01")]
        out = graph(nodes, edges, "why", "REQ-01")
        assert re.search(r"\n      holds, argued on [^\n]*\bZ2\.BETA\b", out)
        assert re.search(r"\n      not argued yet, argued on [^\n]*\bZ2\.PROD\b[^\n]*: no satisfier yet", out)
        assert "computed: holds, given on every place of its domain" in graph(nodes, edges, "show", "DEC-a")

    def test_a_threat_is_read_by_its_defence(self):
        # ATK-01's defender rests on a requirement nothing satisfies; ATK-02 has none and awaits OPEN-01;
        # DEC-a defends ATK-03
        nodes = [node("ATK-01", ["Z2.BETA"]), node("ATK-02", ["Z2.BETA"]), node("ATK-03", ["Z2.BETA"]),
                 node("ARG-01", ["Z2.BETA"]), node("REQ-01", ["Z2.BETA"]), node("DEC-a", ["Z2.BETA"]),
                 node("OPEN-01", ["Z2.BETA"])]
        edges = [edge("ARG-01", "defends", "ATK-01"), edge("ARG-01", "requires", "REQ-01"),
                 edge("ATK-02", "awaits", "OPEN-01"), edge("DEC-a", "defends", "ATK-03")]
        out = graph(nodes, edges, "at", "Z2.BETA")
        assert "1 defended on credit, 2 undefended" in out
        assert "↳ no defender holds (ARG-01 not argued yet)" in out
        assert "↳ no defender; awaits OPEN-01" in out
        assert "ATK-03" in out.split("  defended on credit (1)")[1].split("  undefended (2)")[0]
        assert "computed: defended on credit on every place of its domain" in graph(nodes, edges, "show", "ATK-03")

    def test_show_prints_each_link_by_its_verb(self):
        nodes = [node("DEC-a", ["all"]), node("REQ-01", ["all"]), node("ATK-01", ["all"]), node("EVD-01", ["all"]),
                 node("ASM-01", ["all"])]
        edges = [edge("DEC-a", "satisfies", "REQ-01"), edge("ATK-01", "obstructs", "REQ-01"),
                 edge("DEC-a", "defends", "ATK-01"), edge("EVD-01", "backs", "REQ-01"),
                 edge("EVD-01", "requires", "ASM-01")]
        out = graph(nodes, edges, "show", "REQ-01")
        for line in ("← DEC-a satisfies it", "← ATK-01 obstructs it", "← EVD-01 backs it"):
            assert line in out
        assert "→ defends ATK-01" in graph(nodes, edges, "show", "DEC-a")
        assert "needs-one" not in out and "attacks" not in out


class TestDraw:
    def test_draw_prints_the_neighbourhood_with_verbs_and_outcomes(self):
        nodes = [node("ARG-01", ["all"]), node("ASM-01", ["all"]), node("ATK-01", ["all"]), node("REQ-01", ["all"]),
                 node("DEC-x", ["all"])]
        edges = [edge("ARG-01", "requires", "ASM-01"), edge("ARG-01", "defends", "ATK-01"),
                 edge("ATK-01", "obstructs", "REQ-01"), edge("DEC-x", "satisfies", "REQ-01")]
        out = graph(nodes, edges, "draw", "ARG-01", "--depth", "1")
        assert "graph LR" in out
        assert "ARG_01 -->|requires| ASM_01" in out
        assert "ARG_01 -->|defends| ATK_01" in out
        assert "REQ_01" not in out            # two edges away: outside depth 1
        assert "assumption: holds" in out      # ASM-01, taken as given
        out = graph(nodes, edges, "draw", "ARG-01", "--dot")
        assert "digraph" in out
        assert '"ATK-01" -> "REQ-01" [label="obstructs"]' in out   # depth 2 reaches it
        assert '"DEC-x"' not in out                                  # three edges away
        out = graph(nodes, edges, "draw", "ARG-01", "--dot", "--depth", "3")
        assert '"DEC-x" -> "REQ-01" [label="satisfies"]' in out


class TestEdgeWhy:
    def test_show_prints_an_edge_why(self):
        nodes = [node("ARG-01", ["all"]), node("ASM-01", ["all"])]
        edges = [edge("ARG-01", "requires", "ASM-01", why="the claim leans on the assumption")]
        assert "why: the claim leans on the assumption" in graph(nodes, edges, "show", "ARG-01")
        assert "why: the claim leans on the assumption" in graph(nodes, edges, "why", "ARG-01")
        code, out = run(nodes, edges, "--today", "2024-06-01")
        assert code == 0, out
