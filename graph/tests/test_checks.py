"""The checks new in version 2, run with the defect each exists to catch and corrected. Light (one count line,
`--list CODE`, never blocking): W5 an active assertion argued from its premises that no evidence checks; W12 a chosen
decision with no premise; W15 a requirement or goal serving nothing; W16 a threat aimed at a node that is not a leaf;
and the evidence line. Errors: W13 a contradiction counting nowhere, or evidence both backing and contradicting one
node; W14 an evidence record that cannot be read, or that git shows wrong."""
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


class TestW5:
    """An active assertion argued from its premises that no evidence checks: a count of what was reasoned to and
    never measured."""

    def graph(self):
        nodes = [node("ARG-01", ["all"]), node("ASM-01", ["all"]), node("EVD-01", ["all"]), node("ASM-02", ["all"])]
        edges = [edge("ARG-01", "requires", "ASM-01"), edge("EVD-01", "requires", "ASM-02")]
        return nodes, edges

    def test_an_assumption_argued_from_premises_with_no_check(self):
        nodes, edges = self.graph()
        code, out = run(nodes, edges, "--today", "2024-06-01")
        assert code == 0 and "WARN  W5 1 active assertion(s) argued from their premises that no evidence checks" in out
        assert "W5 ARG-01: an assumption argued from its premises that no evidence checks" in out
        for verb in ("backs", "contradicts"):         # any evidence bearing on it is a check
            code, out = run(nodes, edges + [edge("EVD-01", verb, "ARG-01")], "--today", "2024-06-01")
            assert "W5 ARG-01" not in out, verb

    def test_given_assumptions_requirements_and_candidates_are_not_asked(self):
        nodes, edges = self.graph()
        nodes += [node("REQ-01", ["all"]), node("DEC-a", ["all"])]
        edges += [edge("DEC-a", "satisfies", "REQ-01"), edge("REQ-01", "requires", "ASM-01")]
        nodes[0]["status"] = "candidate"
        out = run(nodes, edges, "--today", "2024-06-01")[1]
        assert not warned(out, "W5")

    def test_retired_evidence_checks_nothing(self):
        nodes, edges = self.graph()
        nodes[2]["status"] = "retired"
        out = run(nodes, edges + [edge("EVD-01", "backs", "ARG-01")], "--today", "2024-06-01")[1]
        assert "W5 ARG-01" in out

    def test_a_goal_argued_from_its_sub_goals(self):
        nodes = [node("GOAL-01", ["all"]), node("GOAL-02", ["all"]), node("DEC-a", ["all"]), node("REQ-01", ["all"]),
                 node("OBJ-01")]
        edges = [edge("GOAL-01", "requires", "GOAL-02"), edge("REQ-01", "satisfies", "GOAL-02"),
                 edge("DEC-a", "satisfies", "REQ-01"), edge("GOAL-01", "satisfies", "OBJ-01")]
        out = run(nodes, edges)[1]
        assert "W5 GOAL-01: a goal argued from its premises" in out and "W5 GOAL-02" not in out
        # with a satisfier of its own its base is that satisfier, not its sub-goals
        out = run(nodes, edges + [edge("REQ-01", "satisfies", "GOAL-01")])[1]
        assert "W5 GOAL-01" not in out

    def test_asked_only_where_the_profile_has_evidence(self):
        nodes = [node("ARG-01"), node("ASM-01")]
        out = run(nodes, [edge("ARG-01", "requires", "ASM-01")], "--today", "2024-06-01", base=LITE,
                  prefixes=LITE["prefixes"] + ["ARG"])[1]
        assert not warned(out, "W5")


class TestW10UnknownFields:
    """A field no tool reads is flagged on W10's count line: light, since nothing misreads it, and seen, since a
    misspelt attribute would otherwise pass as absent."""

    def test_a_field_the_method_does_not_know_is_flagged_on_a_live_node(self):
        nodes = [node("ARG-01", ["all"]), node("ASM-01", ["all"], setleable="trust")]
        edges = [edge("ARG-01", "requires", "ASM-01")]
        code, out = run(nodes, edges, "--today", "2024-06-01")
        assert code == 0 and "WARN  W10 1 node(s)" in out
        assert "W10 ASM-01 carries `setleable`, a field the method does not know" in out
        # a retired node keeps its line as it was: not asked
        nodes.append(node("ASM-02", ["all"], status="retired", note="kept for its ID"))
        del nodes[1]["setleable"]
        code, out = run(nodes, edges, "--today", "2024-06-01")
        assert code == 0 and "W10" not in out, out

    def test_a_free_attribute_on_a_kind_that_does_not_carry_it(self):
        nodes = [node("REQ-01", ["all"], home="the next item"), node("DEC-a", ["all"], stand_in="the bench")]
        code, out = run(nodes, [edge("DEC-a", "satisfies", "REQ-01")])
        assert "W10 REQ-01 is a requirement, which carries no `home`: no tool reads it there" in out
        assert "W10 DEC-a is a decision, which carries no `stand_in`: no tool reads it there" in out
        assert "ERROR W10" not in out

    def test_an_old_system_field_is_flagged_as_renamed_and_never_read_as_stand_in(self):
        # evidence written before the rename: `system` is a field the method no longer knows, a light warning that
        # names its new name; it is not read as `stand_in`, so W6 asks the evidence for no bridge
        ev = node("EVD-01", ["all"], stand_in=None, system="a bench in the lab")
        nodes = [node("ARG-01", ["all"]), node("ASM-01", ["all"]), ev]
        edges = [edge("ARG-01", "requires", "ASM-01"), edge("EVD-01", "backs", "ARG-01")]
        code, out = run(nodes, edges, "--today", "2024-06-01")
        assert code == 0 and "WARN  W10 1 node(s)" in out, out
        assert "W10 EVD-01 carries `system`, which is now `stand_in`: it is not read as `stand_in`" in out
        assert "W6" not in out and "ERROR" not in out, out
        # written as `stand_in`, the same value asks for a bridge
        ev.pop("system")
        ev["stand_in"] = "a bench in the lab"
        assert "ERROR W6 EVD-01 was measured on 'a bench in the lab'" in run(nodes, edges, "--today", "2024-06-01")[1]


class TestW13:
    """W13 is an error: a link the engine computes nothing from, read as a finding, makes the file say what it does
    not argue."""

    def test_a_contradiction_counting_nowhere(self):
        nodes = [node("ARG-01", ["Z1.*"]), node("ASM-01", ["all"]), node("EVD-01", ["Z2.BETA"])]
        edges = [edge("ARG-01", "requires", "ASM-01"), edge("EVD-01", "requires", "ASM-01"),
                 edge("EVD-01", "contradicts", "ARG-01")]
        code, out = run(nodes, edges)
        assert code == 1 and "ERROR W13 EVD-01 contradicts ARG-01 on no place" in out
        nodes[2]["domain"] = ["Z1.BETA"]
        code, out = run(nodes, edges)
        assert code == 0 and "W13" not in out

    def test_evidence_both_backing_and_contradicting_one_node(self):
        nodes = [node("ARG-01", ["all"]), node("ASM-01", ["all"]), node("EVD-01", ["all"])]
        edges = [edge("ARG-01", "requires", "ASM-01"), edge("EVD-01", "requires", "ASM-01"),
                 edge("EVD-01", "backs", "ARG-01")]
        code, out = run(nodes, edges)
        assert code == 0 and "W13" not in out
        code, out = run(nodes, edges + [edge("EVD-01", "contradicts", "ARG-01")])
        assert code == 1 and "ERROR W13 EVD-01 both backs and contradicts ARG-01" in out


class TestW14AndTheEvidenceLine:
    def test_an_unreadable_record_and_the_count_line(self):
        nodes = [node("ARG-01", ["all"]), node("ASM-01", ["all"]),
                 node("EVD-01", ["all"], reviewed="2024-01-01T10:00", watch=30),
                 node("EVD-02", ["all"], reviewed=datetime.date(2024, 1, 1), watch=30), node("EVD-03", ["all"])]
        edges = [edge("ARG-01", "requires", "ASM-01")] + [
            x for i in (1, 2, 3) for x in (edge(f"EVD-0{i}", "requires", "ASM-01"), edge(f"EVD-0{i}", "backs", "ARG-01"))]
        code, out = run(nodes, edges, "--today", "2024-06-01")
        assert code == 1                                  # an unreadable record is an error
        assert "ERROR W14 EVD-01 records a review and needs `reviewed: YYYY-MM-DD`" in out
        assert "evidence: 1 stale (keeps its bound, reaches no place), 0 not checkable here, 1 with no record" in out
        assert "stale: 1\n  EVD-02: past its watch" in out
        assert "unrecorded: 1\n  EVD-03" in out           # an unreadable record is W14's, and not judged either

    def test_a_record_git_shows_wrong_is_an_error_and_a_shallow_clone_is_not_checkable(self, tmp_path):
        import subprocess
        from helpers import lint_with_lists, write

        def git(d, *a):
            return subprocess.run(["git", "-C", str(d), *a], capture_output=True, text=True, check=True).stdout
        origin = tmp_path / "origin"
        origin.mkdir()
        git(origin, "init", "-q")
        git(origin, "config", "user.email", "t@example.invalid")
        git(origin, "config", "user.name", "t")
        (origin / "code.py").write_text("x = 1\n")
        git(origin, "add", ".")
        git(origin, "commit", "-qm", "one")
        first = git(origin, "rev-parse", "HEAD").strip()
        (origin / "more.py").write_text("y = 1\n")
        git(origin, "add", ".")
        git(origin, "commit", "-qm", "two")
        nodes = [node("ARG-01", ["all"]), node("ASM-01", ["all"]),
                 node("EVD-01", ["all"], commit=first, paths=["code.py"])]
        edges = [edge("ARG-01", "requires", "ASM-01"), edge("EVD-01", "requires", "ASM-01"),
                 edge("EVD-01", "backs", "ARG-01")]
        meta = dict(META, orphan_ok={})

        def lint(d, nodes):
            return lint_with_lists(write(meta, nodes, edges, d), ["--today", "2024-06-01"])
        code, out = lint(origin, nodes)
        assert code == 0 and "W14" not in out, out
        # a path that did not exist at the commit: an error
        code, out = lint(origin, [*nodes[:2], node("EVD-01", ["all"], commit=first, paths=["more.py"])])
        assert code == 1 and f"ERROR W14 EVD-01 `paths` name more.py, which did not exist at {first}" in out
        # a commit the repository does not hold, in a full clone: an error
        code, out = lint(origin, [*nodes[:2], node("EVD-01", ["all"], commit="0" * 40, paths=["code.py"])])
        assert code == 1 and "ERROR W14 EVD-01 `commit` 0000000000000000000000000000000000000000 is not in this " \
                             "repository" in out
        # in a shallow clone, a commit cut from its history is not checkable here, never an error
        shallow = tmp_path / "shallow"
        subprocess.run(["git", "clone", "-q", "--depth", "1", f"file://{origin}", str(shallow)], check=True)
        code, out = lint(shallow, nodes)
        assert code == 0 and "W14" not in out, out
        assert "0 stale (keeps its bound, reaches no place), 1 not checkable here" in out
        assert f"EVD-01: commit {first} is not in this clone (a shallow clone)" in out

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


def test_no_light_check_blocks():
    # every light check above fires at once on one graph and the exit code stays 0 where no error is present
    nodes = [node("DEC-a", ["all"]), node("REQ-01", ["all"]), node("REQ-02", ["all"]), node("ATK-01", ["all"]),
             node("ASM-01", ["all"]), node("ARG-01", ["Z1.*"]), node("GOAL-01", ["all"])]
    edges = [edge("DEC-a", "satisfies", "REQ-01"), edge("DEC-a", "satisfies", "REQ-02"),
             edge("REQ-01", "requires", "REQ-02"), edge("ATK-01", "obstructs", "REQ-01"),
             edge("ARG-01", "requires", "ASM-01")]
    code, out = run(nodes, edges, "--today", "2024-06-01")
    for c in ("W5", "W12", "W15", "W16"):
        assert warned(out, c), (c, out)
    assert code == 0, out
    assert dict(META)["kinds"]
