"""The read side's structural lookup (`reach`) and the history told by git (`history`, `--as-of`, `actual`), on
throwaway graphs and throwaway repositories."""
import re
import subprocess
import tempfile
from pathlib import Path

import pytest

from helpers import call, edge, graph, node

GRAPH_V2 = """meta: {version: 2, prefixes: [DEC, REQ, ASM, ATK], slug_prefixes: [DEC], axes: [],
  kinds: [requirement, decision, assumption, threat],
  families: {needs-all: [{from: [assertion], to: [footing]}], needs-one: [{from: [decision], to: [requirement]}],
    attacks: [{from: [threat], to: [requirement]}, {from: [footing], to: [threat]}]}}
nodes:
  - {id: REQ-01, kind: requirement, statement: "The rover never drives off a cliff.", where: "spec.md §1"}
  - {id: DEC-daylight, kind: decision, statement: "The rover drives only in daylight.", where: "spec.md §1"}
edges:
  - {from: DEC-daylight, family: needs-one, to: REQ-01}
"""
GRAPH_V1 = """meta: {version: 1, prefixes: [DEC, REQ], slug_prefixes: [DEC], axes: [],
  assertion_kinds: [requirement, decision], other_kinds: [], supports: [chosen, satisfier]}
nodes:
  - {id: REQ-01, kind: requirement, support: satisfier, statement: "The rover never drives off a cliff.", where: "spec.md §1"}
edges: []
"""


class TestReach:
    def nodes_edges(self):
        nodes = [node("REQ-01", ["all"]), node("DEC-a", ["all"]), node("DEC-b", ["all"]), node("ATK-01", ["all"]),
                 node("ARG-01", ["all"]), node("REQ-02", ["all"]), node("ASM-01", ["all"]), node("DEC-z", ["Z1.DEV"]),
                 node("REQ-09", ["Z3.SCALE"])]
        edges = [edge("DEC-a", "satisfies", "REQ-01"), edge("ATK-01", "obstructs", "REQ-01"),
                 edge("ARG-01", "requires", "REQ-01"), edge("DEC-a", "satisfies", "REQ-02"),
                 edge("DEC-a", "requires", "ASM-01"), edge("DEC-b", "defends", "ATK-01"),
                 edge("DEC-z", "satisfies", "REQ-09"), edge("ATK-01", "obstructs", "REQ-09")]
        return nodes, edges

    def test_a_new_threat_reaches_the_legs_and_dependants_of_what_it_obstructs(self):
        # ATK-01 obstructs REQ-01 and REQ-09; DEC-b already defends it. Ring 1: DEC-a (a leg of REQ-01), ARG-01
        # (rests on REQ-01), DEC-z (a leg of REQ-09, sharing no place with ATK-01? it does: ATK-01 is everywhere).
        # Ring 2: what the leg DEC-a also satisfies (REQ-02) and requires (ASM-01).
        nodes, edges = self.nodes_edges()
        out = graph(nodes, edges, "reach", "ATK-01")
        assert "linked to it already: DEC-b, REQ-01, REQ-09" in out
        order = [line.split(".", 1)[1].split()[0] for line in out.splitlines() if line.strip()[:3].strip().rstrip(".").isdigit()]
        assert order == ["DEC-a", "DEC-z", "ARG-01", "ASM-01", "REQ-02"], out
        assert "satisfies REQ-01   [ATK-01 obstructs REQ-01]" in out
        assert "DEC-a requires it, and DEC-a satisfies REQ-01" in out
        assert "DEC-b" not in out.split("linked to it already")[1].split("\n", 1)[1]

    def test_a_node_sharing_no_place_ranks_last(self):
        # ATK-05 is placed on Z3.SCALE; of REQ-01's two satisfiers, DEC-q holds on Z1.DEV only: a leg, but where
        # ATK-05 never is, so it cannot bear on it there
        nodes = [node("REQ-01", ["all"]), node("DEC-a", ["all"]), node("DEC-q", ["Z1.DEV"]),
                 node("ATK-05", ["Z3.SCALE"])]
        edges = [edge("DEC-q", "satisfies", "REQ-01"), edge("DEC-a", "satisfies", "REQ-01"),
                 edge("ATK-05", "obstructs", "REQ-01")]
        out = graph(nodes, edges, "reach", "ATK-05")
        first, rest = out.split("legs: satisfy or defend a node it is linked to, sharing no place with it:")
        assert "DEC-a" in first and "DEC-q" not in first
        assert "DEC-q" in rest

    def test_backing_is_resting_and_words_play_no_part(self):
        nodes = [node("ARG-01", ["all"], statement="cliffs"), node("EVD-01", ["all"], statement="cliffs"),
                 node("ARG-02", ["all"], statement="cliffs"), node("ASM-01", ["all"], statement="cliffs")]
        edges = [edge("EVD-01", "backs", "ARG-01"), edge("EVD-01", "backs", "ARG-02"),
                 edge("EVD-01", "requires", "ASM-01")]
        out = graph(nodes, edges, "reach", "ARG-01")
        assert "ARG-02" in out and "backed by EVD-01" in out
        assert "ASM-01" not in out.split("linked to it already")[1]      # same words, no structural path

    def test_an_unknown_node(self):
        assert "not in the graph: REQ-77" in graph([node("REQ-01", ["all"])], [], "reach", "REQ-77")


def git(d, *a):
    return subprocess.run(["git", "-C", str(d), *a], capture_output=True, text=True, check=True).stdout


def repo(tmp_path, versions):
    """A repository whose graph.yml went through VERSIONS, one commit each, dated a day apart from 2026-01-01."""
    git(tmp_path, "init", "-q")
    git(tmp_path, "config", "user.email", "t@example.invalid")
    git(tmp_path, "config", "user.name", "t")
    (tmp_path / "spec.md").write_text("# Spec\n\n## 1. One\n")
    shas = []
    for i, text in enumerate(versions):
        (tmp_path / "graph.yml").write_text(text)
        git(tmp_path, "add", ".")
        date = f"2026-01-0{i + 1}T12:00:00"
        subprocess.run(["git", "-C", str(tmp_path), "commit", "-qm", f"step {i + 1}"], check=True,
                       env={"GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date, "PATH": "/usr/bin:/bin",
                            "HOME": str(tmp_path)})
        shas.append(git(tmp_path, "rev-parse", "HEAD").strip())
    return shas


class TestHistory:
    def versions(self):
        v3 = GRAPH_V2.replace('"The rover drives only in daylight."', '"The rover drives only in full daylight."')
        v4 = v3.replace("edges:\n  - {from: DEC-daylight, family: needs-one, to: REQ-01}\n", "edges: []\n")
        return [GRAPH_V1, GRAPH_V2, v3, v4]

    def test_every_change_to_a_node_and_its_outcome_at_each_step(self, tmp_path):
        shas = repo(tmp_path, self.versions())
        code, out = call(["history", "REQ-01", "--graph", str(tmp_path / "graph.yml")])
        assert code == 0, out
        steps = re.split(r"\n  (?=[0-9a-f]{10} )", out)[1:]
        assert len(steps) == 3, out                                  # step 3 changed neither REQ-01 nor its links
        assert steps[0].startswith(shas[0][:10]) and "added" in steps[0] and "not argued yet 1" in steps[0]
        assert "+ DEC-daylight needs-one REQ-01" in steps[1] and "holds 1 (of 1 places)" in steps[1]
        assert "- DEC-daylight needs-one REQ-01" in steps[2] and "not argued yet 1" in steps[2]

    def test_a_changed_stand_in_is_named_as_a_change_like_a_statement(self, tmp_path):
        bench = GRAPH_V2.replace("kinds: [requirement, decision, assumption, threat]",
                                 "kinds: [requirement, decision, assumption, threat, evidence]").replace(
            "prefixes: [DEC, REQ, ASM, ATK]", "prefixes: [DEC, REQ, ASM, ATK, EVD]").replace(
            "{from: [footing], to: [threat]}]}", "{from: [footing], to: [threat]}], bounds: [{from: [evidence], "
                                                 "to: [assertion]}]}").replace(
            "edges:\n", '  - {id: EVD-01, kind: evidence, source: run, stand_in: "a bench", statement: "It stopped.", '
                        'where: "spec.md §1"}\nedges:\n  - {from: EVD-01, family: bounds, to: REQ-01}\n')
        repo(tmp_path, [bench, bench.replace('stand_in: "a bench"', 'stand_in: "a simulator"')])
        code, out = call(["history", "EVD-01", "--graph", str(tmp_path / "graph.yml")])
        assert code == 0 and "stand_in changed" in out, out

    def test_as_of_a_commit_or_a_date(self, tmp_path):
        repo(tmp_path, self.versions())
        g = str(tmp_path / "graph.yml")
        code, out = call(["show", "REQ-01", "--graph", g, "--as-of", "2026-01-02"])
        assert code == 0 and "as of " in out and "computed: holds" in out
        code, out = call(["show", "REQ-01", "--graph", g, "--as-of", "2026-01-01"])
        assert "a version 1 file, read through the converter" in out and "computed: not argued yet" in out
        code, out = call(["show", "DEC-daylight", "--graph", g, "--as-of", "HEAD~1"])
        assert "only in full daylight" in out
        code, out = call(["history", "REQ-01", "--graph", g, "--as-of", "2026-01-02"])
        assert len(re.findall(r"\n  [0-9a-f]{10} ", out)) == 2      # the steps up to that day
        code, out = call(["show", "REQ-01", "--graph", g, "--as-of", "2026-12-31"])
        assert "is after the last commit (2026-01-04): reading the last commit" in out
        # what the working file says now is not read
        (tmp_path / "graph.yml").write_text("not: [yaml")
        assert "computed: holds" in call(["show", "REQ-01", "--graph", g, "--as-of", "2026-01-02"])[1]

    @pytest.mark.parametrize("spec, says", [("2026-02-30", "not a date"), ("2025-12-31", "no commit on or before"),
                                            ("nosuchref", "no commit 'nosuchref'")])
    def test_a_date_or_commit_that_does_not_resolve_is_refused(self, tmp_path, spec, says):
        repo(tmp_path, self.versions())
        code, out = call(["show", "REQ-01", "--graph", str(tmp_path / "graph.yml"), "--as-of", spec])
        assert code == 2 and says in out

    def test_refused_outside_a_repository_and_in_a_shallow_clone(self, tmp_path):
        outside = tmp_path / "outside"
        outside.mkdir()
        (outside / "graph.yml").write_text(GRAPH_V2)
        code, out = call(["history", "REQ-01", "--graph", str(outside / "graph.yml")])
        assert code == 2 and "not inside a git repository" in out
        origin = tmp_path / "origin"
        origin.mkdir()
        repo(origin, self.versions())
        shallow = tmp_path / "shallow"
        subprocess.run(["git", "clone", "-q", "--depth", "1", f"file://{origin}", str(shallow)], check=True)
        code, out = call(["history", "REQ-01", "--graph", str(shallow / "graph.yml")])
        assert code == 2 and "shallow" in out
        code, out = call(["show", "REQ-01", "--graph", str(shallow / "graph.yml"), "--as-of", "HEAD"])
        assert code == 2 and "shallow" in out

    def test_as_of_a_commit_whose_graph_file_is_unreadable_is_refused(self, tmp_path):
        repo(tmp_path, [GRAPH_V2, "meta: {version: 2\nnodes: [\n"])
        code, out = call(["show", "REQ-01", "--graph", str(tmp_path / "graph.yml"), "--as-of", "HEAD"])
        assert code == 2 and "graph.yml is unreadable at " in out and "Traceback" not in out

    @pytest.mark.parametrize("argv", [["show", "REQ-01"], ["why", "REQ-01"], ["at", "all"], ["near", "rover"],
                                      ["draw", "REQ-01"], ["reach", "REQ-01"]])
    def test_the_read_side_refuses_a_version_1_file(self, tmp_path, argv):
        (tmp_path / "graph.yml").write_text(GRAPH_V1)
        code, out = call([*argv, "--graph", str(tmp_path / "graph.yml")])
        assert code == 2 and "this file is format v1: run `" in out and "convert" in out, out

    def test_the_commit_that_converts_the_file_is_no_change_of_a_node(self, tmp_path):
        # a version 1 file with places, then the same file converted: one step for REQ-01, its places kept
        v1 = GRAPH_V1.replace("axes: []", "axes: [{name: env, values: [DEV, PROD], ordered: true}]").replace(
            'where: "spec.md §1"}', 'where: "spec.md §1", domain: [PROD]}\n'
            '  - {id: DEC-day, kind: decision, support: chosen, statement: "Daylight only.", where: "spec.md §1", '
            'domain: [all]}').replace("edges: []", "edges:\n  - {from: DEC-day, type: satisfies, to: REQ-01}")
        repo(tmp_path, [v1])
        from specgraph.convert import convert_file
        convert_file(tmp_path / "graph.yml", tmp_path / "graph.yml")
        git(tmp_path, "commit", "-qam", "converted")
        code, out = call(["history", "REQ-01", "--graph", str(tmp_path / "graph.yml")])
        assert code == 0 and "1 step(s)" in out, out
        assert "support" not in out and "needs-one" in out and "satisfies" not in out
        assert "holds 2 (of 2 places)" in out                     # PROD, and the move DEV>PROD: its places kept
        code, out = call(["at", "PROD", "--graph", str(tmp_path / "graph.yml"), "--as-of", "HEAD~1"])
        assert code == 0 and "read by today's engine" in out and "computed there: 2 holds" in out, out

    def test_actual_refuses_what_does_not_resolve_plainly(self, tmp_path):
        repo(tmp_path, self.versions()[:2])
        g = str(tmp_path / "graph.yml")
        for rev, says in (("nosuchref", "no commit 'nosuchref'"), ("2025-12-31", "no commit on or before")):
            code, out = call(["actual", rev, "--graph", g])
            assert code == 2 and says in out and "Traceback" not in out, out
        code, out = call(["actual", "2026-01-01", "--graph", g])           # a date is a revision too
        assert code == 0 and "REQ-01                   not argued yet -> holds on all" in out
        (tmp_path / "sub").mkdir()
        (tmp_path / "sub" / "graph.yml").write_text(GRAPH_V2)                # a graph file git never held
        code, out = call(["actual", "HEAD", "--graph", str(tmp_path / "sub" / "graph.yml")])
        assert code == 2 and "sub/graph.yml did not exist at " in out and "Traceback" not in out
        with tempfile.TemporaryDirectory() as outside:
            (Path(outside) / "graph.yml").write_text(GRAPH_V2)
            code, out = call(["actual", "HEAD", "--graph", str(Path(outside) / "graph.yml")])
            assert code == 2 and "not inside a git repository" in out

    def test_actual_reads_a_version_1_revision_through_the_converter(self, tmp_path):
        repo(tmp_path, self.versions()[:2])
        code, out = call(["actual", "HEAD~1", "--graph", str(tmp_path / "graph.yml")])
        assert "REQ-01                   not argued yet -> holds on all" in out
        assert "DEC-daylight             absent -> holds on all" in out
