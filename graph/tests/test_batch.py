"""The batch tool: its review level (A additive, B neutral links, C each change alone) from known operations and
outcomes; the review occasions and the review owed; what each change leaves missing; the reach of each node it adds;
the sweep by ID; and one preview and apply on a real file."""
import tempfile
from pathlib import Path

from specgraph import batch as gb
from helpers import call

NEW_ATK = {"op": "add_node", "after": "ATK-01",
           "line": '{id: ATK-99, kind: threat, statement: "x", where: "spec.md §1", domain: [all], fingerprint: "00000000"}'}
NEW_DEC = {"op": "add_node", "after": "DEC-a",
           "line": '{id: DEC-new, kind: decision, statement: "x", where: "spec.md §1", domain: [all], '
                   'fingerprint: "00000000"}'}
EDGE_TO_NEW = {"op": "add_edge", "after_edge": ["A", "needs-all", "B"],
               "line": "{from: ATK-99, family: attacks, to: REQ-01}"}
EDGE_OLD_OLD = {"op": "add_edge", "after_edge": ["A", "needs-all", "B"],
                "line": "{from: ARG-01, family: needs-all, to: ASM-01}"}
BACKS = {"op": "add_edge", "after_edge": ["A", "needs-all", "B"], "line": "{from: EVD-01, family: bounds, to: ARG-01}"}
AWAITS = {"op": "add_edge", "after_edge": ["A", "needs-all", "B"], "line": "{from: ARG-01, family: needs-all, to: OPEN-01}"}
KINDS = {"ATK-99": {"kind": "threat"}, "DEC-new": {"kind": "decision"}, "REQ-01": {"kind": "requirement"},
         "ARG-01": {"kind": "assumption"}, "ASM-01": {"kind": "assumption"}, "EVD-01": {"kind": "evidence"},
         "OPEN-01": {"kind": "open"}}


class TestReviewLevel:
    def test_additive(self):
        ops = [NEW_ATK, EDGE_TO_NEW]
        assert gb.review_level(ops, {"ATK-99"}, KINDS) == "A"      # only the new node's outcome moved
        assert gb.review_level(ops, set(), KINDS) == "A"

    def test_a_moved_existing_outcome_needs_review(self):
        assert gb.review_level([NEW_ATK, EDGE_TO_NEW], {"ATK-99", "REQ-01"}, KINDS) == "C"

    def test_a_new_decision_needs_review(self):
        ops = [NEW_DEC, {"op": "add_edge", "after_edge": ["A", "needs-all", "B"],
                         "line": "{from: DEC-new, family: needs-one, to: REQ-01}"}]
        assert gb.review_level(ops, {"DEC-new"}, KINDS) == "C"

    def test_a_link_between_existing_nodes_is_not_additive(self):
        assert gb.review_level([NEW_ATK, EDGE_OLD_OLD], set(), KINDS) == "C"

    def test_neutral_links_are_read_by_their_verb(self):
        assert gb.review_level([BACKS], set(), KINDS) == "B"
        assert gb.review_level([AWAITS], set(), KINDS) == "B"
        assert gb.review_level([BACKS, EDGE_OLD_OLD], set(), KINDS) == "C"   # requires is not a neutral link
        assert gb.review_level([BACKS], {"ARG-01"}, KINDS) == "C"             # an outcome moved

    def test_any_edit_needs_review(self):
        for op in ({"op": "set_statement", "id": "ARG-01", "statement": "y"},
                   {"op": "set_domain", "id": "ARG-01", "domain": "[all]"},
                   {"op": "drop_status", "id": "ARG-01"},
                   {"op": "remove_edge", "from": "A", "family": "needs-all", "to": "B"},
                   {"op": "replace_text", "old": "a", "new": "b"}):
            assert gb.review_level([NEW_ATK, op], set(), KINDS) == "C", op["op"]
        assert gb.review_level([], set(), {}) == "C"


class TestOccasions:
    def test_newly_holding_where_a_threat_is_undefended(self):
        before = {("REQ-01", "Z1.BETA"): "not argued yet", ("REQ-01", "Z2.BETA"): "not argued yet",
                  ("ATK-01", "Z1.BETA"): "undefended", ("ATK-01", "Z2.BETA"): "defended", ("ARG-01", "Z1.BETA"): "holds"}
        after = {**before, ("REQ-01", "Z1.BETA"): "holds", ("REQ-01", "Z2.BETA"): "holds", ("DEC-new", "Z1.BETA"): "holds"}
        assert gb.review_occasions(before, after) == {"REQ-01": ["Z1.BETA"], "DEC-new": ["Z1.BETA"]}
        assert gb.review_occasions(after, after) == {}
        assert gb.review_occasions(before, {**before, ("REQ-01", "Z2.BETA"): "holds"}) == {}


META = """meta: {version: 2, prefixes: [DEC, REQ, ASM, ATK, ARG], slug_prefixes: [DEC], axes: [],
  kinds: [requirement, decision, assumption, threat],
  families: {needs-all: [{from: [assertion], to: [footing]}], needs-one: [{from: [decision], to: [requirement]}],
    attacks: [{from: [threat], to: [requirement]}, {from: [footing], to: [threat]}]}}
"""
GRAPH_TEXT = META + """nodes:
  - {id: REQ-01, kind: requirement, statement: "The rover never drives off a cliff.", where: "spec.md §1"}
  - {id: DEC-daylight, kind: decision, statement: "The rover drives only in daylight.", where: "spec.md §1"}
  - {id: DEC-blind-stop, kind: decision, statement: "When the camera's image degrades, the rover stops.", where: "spec.md §1"}
  - {id: ASM-01, kind: assumption, about: world, settleable: falsifiable, support: given, statement: "In daylight the camera sees every edge.", where: "spec.md §1", reviewed: 2026-10-01, watch: 365}
edges:
  - {from: DEC-daylight, family: needs-one, to: REQ-01}
  - {from: DEC-daylight, family: needs-all, to: ASM-01, why: "the camera must see"}
"""


def setup_graph_file(d, text=GRAPH_TEXT, spec="# Spec\n\n## 1. One\n"):
    p = Path(d) / "graph.yml"
    p.write_text(text)
    (Path(d) / "spec.md").write_text(spec)
    call(["lint", "--graph", str(p), "--fix"])
    return p


def batch_file(d, ops_yaml):
    b = Path(d) / "b.yml"
    b.write_text("ops:\n" + ops_yaml)
    return b


class TestSetFields:
    """`set_fields` gives a field the node already has its new value in place, and inserts the others after the
    `id`; a batch that would leave the file unreadable is refused with a message, the file untouched."""

    def line(self, p, nid):
        return [x for x in p.read_text().splitlines() if f"{{id: {nid}," in x][0]

    def test_a_field_the_node_has_is_changed_in_place(self):
        with tempfile.TemporaryDirectory() as d:
            p = setup_graph_file(d)
            b = batch_file(d, '  - {op: set_fields, id: ASM-01, fields: "reviewed: 2026-12-01, settleable: trust, '
                              'status: candidate"}\n')
            code, out = call(["batch", str(b), "--graph", str(p), "--apply"])
            # the base graph's one error (W4 on DEC-blind-stop) stays; the batch adds none
            assert "applied 1 operations" in out and "1 error(s)" in out and "Traceback" not in out, out
            line = self.line(p, "ASM-01")
            assert line.startswith("  - {id: ASM-01, status: candidate, kind: assumption, about: world, "
                                   "settleable: trust, support: given, "), line
            assert "reviewed: 2026-12-01, watch: 365" in line and line.count("reviewed") == 1

    def test_a_node_is_re_kinded(self):
        with tempfile.TemporaryDirectory() as d:
            p = setup_graph_file(d)
            b = batch_file(d, '  - {op: set_fields, id: ASM-01, fields: "about: agent, support: satisfier"}\n')
            code, out = call(["batch", str(b), "--graph", str(p), "--apply"])
            assert "applied 1 operations" in out and "1 error(s)" in out, out
            assert "about: agent, settleable: falsifiable, support: satisfier," in self.line(p, "ASM-01")

    def test_a_quoted_value_with_commas_is_one_field(self):
        line = '  - {id: REQ-01, kind: requirement, statement: "a, b: c", where: "spec.md §1"}'
        assert gb.set_fields(line, 'where: "spec.md §1; §2"') == \
            '  - {id: REQ-01, kind: requirement, statement: "a, b: c", where: "spec.md §1; §2"}'

    def test_an_id_is_never_changed(self):
        try:
            gb.set_fields("  - {id: REQ-01, kind: requirement}", "id: REQ-02")
        except gb.BatchError as ex:
            assert "never changed" in str(ex)
        else:
            raise AssertionError("set_fields changed an id")

    def test_a_key_given_twice_is_refused_and_the_file_untouched(self):
        with tempfile.TemporaryDirectory() as d:
            p = setup_graph_file(d)
            before = p.read_text()
            b = batch_file(d, '  - {op: add_node, after: ASM-01, line: \'{id: ASM-02, kind: assumption, '
                              'kind: assumption, statement: "x", where: "spec.md §1"}\'}\n')
            for extra in ([], ["--apply"]):
                code, out = call(["batch", str(b), "--graph", str(p), *extra])
                assert code == 1 and "Traceback" not in out, out
                assert "the batch would leave the graph file unreadable" in out and "duplicate key 'kind'" in out
            assert p.read_text() == before

    def test_an_unreadable_batch_file_is_a_message(self):
        with tempfile.TemporaryDirectory() as d:
            p = setup_graph_file(d)
            b = Path(d) / "b.yml"
            for text, says in (("ops: [\n", "cannot be read"), ("name: x\n", "`ops` must list the operations"),
                               ("ops:\n  - {op: set_fields, id: ASM-01}\n", "an operation lacks its 'fields'")):
                b.write_text(text)
                code, out = call(["batch", str(b), "--graph", str(p)])
                assert code == 1 and says in out and "Traceback" not in out, (text, out)


class TestPreviewAndApply:
    def test_an_additive_batch_is_read_as_a_and_applied(self):
        with tempfile.TemporaryDirectory() as d:
            p = setup_graph_file(d)
            b = batch_file(d, '  - {op: add_node, after: DEC-blind-stop, line: \'{id: ATK-01, kind: threat, statement: '
                              '"A dust storm blinds the camera.", where: "spec.md §1"}\'}\n'
                              '  - {op: add_edge, after_edge: [DEC-daylight, needs-one, REQ-01], line: "{from: '
                              'DEC-blind-stop, family: attacks, to: ATK-01}"}\n')
            code, out = call(["batch", str(b), "--graph", str(p)])
            assert "\n   review A, additive" in out
            assert "ATK-01" in out.split("2. outcomes that change")[1]      # the new node's outcome appears
            assert "ATK-01" not in p.read_text()                             # a preview writes nothing
            code, out = call(["batch", str(b), "--graph", str(p), "--apply", "--additive"])
            assert "applied 2 operations" in out and code == 0, out
            assert "ATK-01" in p.read_text()

    def test_a_batch_that_moves_an_outcome_is_refused_as_additive(self):
        with tempfile.TemporaryDirectory() as d:
            p = setup_graph_file(d)
            b = batch_file(d, "  - {op: remove_edge, from: DEC-daylight, family: needs-one, to: REQ-01}\n")
            code, out = call(["batch", str(b), "--graph", str(p)])
            assert "REQ-01                   holds -> not argued yet on all" in out
            assert "review C, each change alone" in out
            code, out = call(["batch", str(b), "--graph", str(p), "--apply", "--additive"])
            assert code == 1 and "--additive refused: the preview reads this batch as review C" in out
            assert "needs-one" in p.read_text()


class TestWhatEachChangeLeavesMissing:
    def test_a_removed_link_is_named_with_its_why_beside_its_operation(self):
        with tempfile.TemporaryDirectory() as d:
            p = setup_graph_file(d)
            b = batch_file(d, "  - {op: remove_edge, from: DEC-daylight, family: needs-all, to: ASM-01}\n")
            code, out = call(["batch", str(b), "--graph", str(p)])
            missing = out.split("3. what each change leaves missing")[1].split("4. ")[0]
            assert "op 1, remove_edge DEC-daylight needs-all ASM-01" in missing
            assert "removes DEC-daylight requires ASM-01 (why: the camera must see)" in missing
            # the decision now states no premise: W12 lists it, newly
            assert "W12 DEC-daylight: a chosen decision that states no premise after the batch (newly listed)" \
                in missing

    def test_retiring_a_node_sets_links_aside_and_a_requires_to_it_still_counts(self):
        with tempfile.TemporaryDirectory() as d:
            p = setup_graph_file(d)
            b = batch_file(d, "  - {op: set_fields, id: ASM-01, fields: \"status: retired\"}\n")
            code, out = call(["batch", str(b), "--graph", str(p)])
            missing = out.split("3. what each change leaves missing")[1].split("4. ")[0]
            assert "still counts: DEC-daylight requires ASM-01, retired by the batch; the engine keeps the link, so " \
                   "DEC-daylight cannot hold where it counts (not argued yet at best)" in missing
            assert "DEC-daylight             holds -> not argued yet on all" in out

    def test_nothing_missing_is_said(self):
        with tempfile.TemporaryDirectory() as d:
            p = setup_graph_file(d)
            b = batch_file(d, '  - {op: set_statement, id: REQ-01, statement: "The rover never falls off a cliff."}\n')
            code, out = call(["batch", str(b), "--graph", str(p)])
            assert "nothing: no link removed" in out.split("3. what each change leaves missing")[1]

    def test_a_new_node_is_shown_the_legs_it_could_take(self):
        # a new threat on the requirement: what satisfies or defends the nodes it is linked to is listed as a leg
        with tempfile.TemporaryDirectory() as d:
            p = setup_graph_file(d)
            b = batch_file(d, '  - {op: add_node, after: ASM-01, line: \'{id: ATK-01, kind: threat, statement: "A '
                              'dust storm.", where: "spec.md §1"}\'}\n'
                              '  - {op: add_edge, after_edge: [DEC-daylight, needs-one, REQ-01], line: "{from: ATK-01, '
                              'family: attacks, to: REQ-01}"}\n')
            code, out = call(["batch", str(b), "--graph", str(p)])
            reach = out.split("reach of each node added or restated")[1].split("4. ")[0]
            assert "ATK-01: 1 leg(s) of what it is linked to, not linked to it" in reach
            assert "DEC-daylight" in reach and "satisfies REQ-01" in reach


class TestTheReviewOwedAndTheSweep:
    def test_a_premise_newly_holding_owes_a_review_to_what_still_does_not_hold(self):
        # ARG-01 rests on REQ-01 and on REQ-02; satisfying REQ-02 makes it hold, but REQ-03, which rests on REQ-02
        # and on a requirement nothing satisfies, still does not: it is owed a review
        text = META + """nodes:
  - {id: REQ-01, kind: requirement, statement: "one", where: "spec.md §1"}
  - {id: REQ-02, kind: requirement, statement: "two", where: "spec.md §1"}
  - {id: REQ-03, kind: requirement, statement: "three rests on REQ-02", where: "spec.md §1"}
  - {id: REQ-04, kind: requirement, statement: "four", where: "spec.md §1"}
  - {id: DEC-a, kind: decision, statement: "a", where: "spec.md §1"}
  - {id: DEC-b, kind: decision, statement: "b", where: "spec.md §1"}
edges:
  - {from: DEC-a, family: needs-one, to: REQ-01}
  - {from: REQ-03, family: needs-all, to: REQ-02}
  - {from: REQ-03, family: needs-all, to: REQ-04}
  - {from: DEC-a, family: needs-one, to: REQ-03}
"""
        with tempfile.TemporaryDirectory() as d:
            p = setup_graph_file(d, text, spec="# Spec\n\n## 1. One\n\nREQ-02 is named here, and REQ-021 is not it.\n")
            (Path(d) / "notes.md").write_text("REQ-02 twice: REQ-02.\n")
            b = batch_file(d, "  - {op: add_edge, after_edge: [DEC-a, needs-one, REQ-01], line: "
                              "\"{from: DEC-b, family: needs-one, to: REQ-02}\"}\n")
            code, out = call(["batch", str(b), "--graph", str(p)])
            assert "review owed (not counted by the cascade): 1 node(s)" in out
            assert "REQ-03                   not argued yet on 1 place(s), resting on REQ-02" in out
            sweep = out.split("5. where the changed nodes are named")[1]
            assert "REQ-02 (outcome): notes.md 2, spec.md 1; in statements: REQ-03" in sweep

    def test_the_sweep_reads_git_tracked_names_that_are_not_ascii(self):
        # inside a repository the sweep lists git's tracked files; a name git would quote is read all the same, and
        # an untracked file is left out (only the git branch does that)
        import subprocess
        with tempfile.TemporaryDirectory() as d:
            for args in (["init", "-q"], ["config", "user.email", "t@example.invalid"], ["config", "user.name", "t"]):
                subprocess.run(["git", "-C", d, *args], check=True)
            (Path(d) / "decisioni-è.md").write_text("REQ-01 qui.\n", encoding="utf-8")
            (Path(d) / "plain.md").write_text("REQ-01 here.\n")
            subprocess.run(["git", "-C", d, "add", "."], check=True)
            (Path(d) / "untracked.md").write_text("REQ-01 too.\n")
            assert gb.sweep_files(d) == ["decisioni-è.md", "plain.md"]
            texts = {"meta": {}, "nodes": [], "edges": []}
            assert gb.sweep(["REQ-01"], texts, d)["REQ-01"][0] == [("decisioni-è.md", 1), ("plain.md", 1)]

    def test_the_sweep_skips_what_meta_says(self):
        with tempfile.TemporaryDirectory() as d:
            p = setup_graph_file(d, GRAPH_TEXT.replace("axes: []", "axes: [], sweep_skip: [old/]"))
            (Path(d) / "old").mkdir()
            (Path(d) / "old" / "log.md").write_text("REQ-01 held once.\n")
            (Path(d) / "now.md").write_text("REQ-01 holds.\n")
            b = batch_file(d, "  - {op: remove_edge, from: DEC-daylight, family: needs-one, to: REQ-01}\n")
            code, out = call(["batch", str(b), "--graph", str(p)])
            sweep = out.split("5. where the changed nodes are named")[1]
            assert "REQ-01 (outcome): now.md 1" in sweep and "old/log.md" not in sweep

    def test_the_sweep_skips_a_document_by_its_frontmatter(self):
        with tempfile.TemporaryDirectory() as d:
            p = setup_graph_file(d, GRAPH_TEXT.replace("axes: []", "axes: [], sweep_skip_frontmatter: {type: [log]}"))
            (Path(d) / "diary.md").write_text("---\ntitle: a day\ntype: log\n---\n\nREQ-01 held on that day.\n")
            (Path(d) / "tagged.md").write_text("---\ntype: [note, log]\n---\nREQ-01 held.\n")
            (Path(d) / "design.md").write_text("---\ntype: design\n---\n\nREQ-01 holds.\n")
            (Path(d) / "bare.md").write_text("REQ-01 holds; type: log is only prose here.\n")
            b = batch_file(d, "  - {op: remove_edge, from: DEC-daylight, family: needs-one, to: REQ-01}\n")
            code, out = call(["batch", str(b), "--graph", str(p)])
            sweep = out.split("5. where the changed nodes are named")[1]
            assert "design.md 1" in sweep and "bare.md 1" in sweep, sweep
            assert "diary.md" not in sweep and "tagged.md" not in sweep
            # the rule is data: written wrong, it is refused with a message
            p.write_text(p.read_text().replace("{type: [log]}", "[log]"))
            code, out = call(["batch", str(b), "--graph", str(p)])
            assert code == 1 and "meta.sweep_skip_frontmatter maps a frontmatter key" in out and "Traceback" not in out
