"""The converter, version 1 to version 2: what it maps, what it reports, and that it loses nothing else."""
import tempfile
from pathlib import Path

import pytest
import yaml

from specgraph.convert import ConvertError, convert
from specgraph.graph_file import fingerprint, flow, read_graph_file
from helpers import FIXTURES, call

V1_FULL = yaml.safe_load((FIXTURES / "v1_profile_full.yml").read_text())["meta"]
V1_LITE = yaml.safe_load((FIXTURES / "v1_profile_lite.yml").read_text())["meta"]


def n1(nid, kind, support=None, **kw):
    n = {"id": nid, "kind": kind, "statement": f"statement of {nid}", "where": "spec.md §1"}
    if support:
        n["support"] = support
    n.update(kw)
    return n


def e1(a, t, b, **kw):
    return dict({"from": a, "type": t, "to": b}, **kw)


def lines(report, key):
    return "\n".join(report[key])


class TestKinds:
    def test_each_kind_is_mapped_and_support_stays_on_assumptions_only(self):
        nodes = [n1("REQ-01", "requirement", "satisfier"), n1("EXP-01", "expectation", "satisfier"),
                 n1("ASM-01", "assumption", "given", reviewed="2024-01-10", watch=30),
                 n1("ASM-02", "assumption", "satisfier"), n1("CHK-01", "check"), n1("QST-01", "question"),
                 n1("DEC-a", "decision", "chosen"), n1("EVD-01", "evidence", system="a bench")]
        data, report = convert({"meta": V1_FULL, "nodes": nodes, "edges": []})
        got = {n["id"]: {k: v for k, v in n.items() if k in ("kind", "about", "support", "source", "missing")}
               for n in data["nodes"]}
        assert got == {"REQ-01": {"kind": "requirement"},
                       "EXP-01": {"kind": "assumption", "about": "agent", "support": "satisfier"},
                       "ASM-01": {"kind": "assumption", "about": "world", "support": "given"},
                       "ASM-02": {"kind": "assumption", "about": "agent", "support": "satisfier"},
                       "CHK-01": {"kind": "evidence", "source": "test"},
                       "QST-01": {"kind": "open", "missing": "argument"},
                       "DEC-a": {"kind": "decision"},
                       "EVD-01": {"kind": "evidence"}}
        assert "ASM-02: an assumption argued from a satisfier is about an agent" in lines(report, "kinds")
        # never guessed: settleable, an evidence's source; a stand-in is optional, and never asked
        said = lines(report, "attributes to state")
        assert "`settleable` on 3 assumption(s): EXP-01, ASM-01, ASM-02" in said
        assert "`source` on 1 evidence(s): EVD-01" in said
        assert "`system`" not in said and "`stand_in`" not in said

    def test_a_version_1_system_is_mapped_to_nothing_and_said(self):
        # version 1's `system` named whatever produced the evidence, a stand-in or the places themselves: it is not
        # read as `stand_in`, kept as it was, and the report says so
        nodes = [n1("REQ-01", "requirement", "satisfier"), n1("EVD-01", "evidence", system="a bench"),
                 n1("EVD-02", "evidence", system="the fleet")]
        data, report = convert({"meta": V1_FULL, "nodes": nodes, "edges": []})
        got = {n["id"]: n for n in data["nodes"]}
        assert got["EVD-01"]["system"] == "a bench" and "stand_in" not in got["EVD-01"]
        assert "stand_in" not in got["EVD-02"]
        assert "`system` on 2 node(s): now `stand_in`, and not read as it: kept as it was, read by no tool (W10); " \
               "where it names a stand-in the evidence was measured on, write it as `stand_in` and give the " \
               "evidence a bridge (W6): EVD-01, EVD-02" in lines(report, "could not map")
        assert "a field version 2 does not know" not in lines(report, "could not map")

    def test_justifications_and_records_leave_the_graph_with_what_they_rested_on(self):
        nodes = [n1("REQ-01", "requirement", "satisfier"), n1("JUS-01", "justification"), n1("REC-01", "record"),
                 n1("DEC-a", "decision", "chosen")]
        edges = [e1("REC-01", "requires", "REQ-01"), e1("DEC-a", "satisfies", "REQ-01")]
        data, report = convert({"meta": V1_FULL, "nodes": nodes, "edges": edges})
        assert {n["id"] for n in data["nodes"]} == {"REQ-01", "DEC-a"}
        assert [e["from"] for e in data["edges"]] == ["DEC-a"]
        left = lines(report, "left the graph")
        assert "JUS-01 (justification): statement of JUS-01" in left
        assert "REC-01 (record): statement of REC-01 [spec.md §1] — rested on REQ-01: the document that keeps it " \
               "cites them by ID" in left


class TestLinks:
    def test_each_relation_is_stored_by_its_family_and_evidence_points_at_what_it_backs(self):
        nodes = [n1("REQ-01", "requirement", "satisfier"), n1("DEC-a", "decision", "chosen"),
                 n1("ASM-01", "assumption", "given"), n1("ATK-01", "threat"), n1("EVD-01", "evidence"),
                 n1("CHK-01", "check"), n1("QST-01", "question")]
        edges = [e1("DEC-a", "satisfies", "REQ-01", why="the reason"), e1("DEC-a", "requires", "ASM-01"),
                 e1("ATK-01", "obstructs", "REQ-01"), e1("DEC-a", "mitigates", "ATK-01"),
                 e1("REQ-01", "evidenced-by", "EVD-01", domain=["all"]), e1("REQ-01", "verified-by", "CHK-01"),
                 e1("REQ-01", "awaits", "QST-01"), e1("EVD-01", "requires", "ASM-01")]
        data, report = convert({"meta": V1_FULL, "nodes": nodes, "edges": edges})
        assert data["edges"] == [
            {"from": "DEC-a", "family": "needs-one", "to": "REQ-01", "why": "the reason"},
            {"from": "DEC-a", "family": "needs-all", "to": "ASM-01"},
            {"from": "ATK-01", "family": "attacks", "to": "REQ-01"},
            {"from": "DEC-a", "family": "attacks", "to": "ATK-01"},
            {"from": "EVD-01", "family": "bounds", "to": "REQ-01", "domain": ["all"]},
            {"from": "CHK-01", "family": "bounds", "to": "REQ-01"},
            {"from": "REQ-01", "family": "needs-all", "to": "QST-01"},
            {"from": "EVD-01", "family": "needs-all", "to": "ASM-01"}]
        assert report["links no row allows"] == []
        assert "evidence now bounds what it backs" in lines(report, "outcome may differ")

    def test_a_planned_check_is_an_open_that_misses_evidence(self):
        nodes = [n1("REQ-01", "requirement", "satisfier"), n1("REQ-02", "requirement", "satisfier"),
                 n1("CHK-01", "check"), n1("CHK-02", "check")]
        edges = [e1("REQ-01", "verified-by", "CHK-01", planned=True),       # never built: CHK-01 is the gap
                 e1("REQ-01", "verified-by", "CHK-02"), e1("REQ-02", "verified-by", "CHK-02", planned=True)]
        data, report = convert({"meta": dict(V1_FULL, prefixes=V1_FULL["prefixes"]), "nodes": nodes, "edges": edges})
        byid = {n["id"]: n for n in data["nodes"]}
        assert (byid["CHK-01"]["kind"], byid["CHK-01"]["missing"]) == ("open", "evidence")
        assert byid["CHK-02"]["kind"] == "evidence"
        minted = [n for n in data["nodes"] if n["id"].startswith("OPEN-")]
        assert len(minted) == 1 and minted[0]["missing"] == "evidence"
        assert minted[0]["fingerprint"] == fingerprint(minted[0]["statement"])
        assert {"from": "REQ-01", "family": "needs-all", "to": "CHK-01"} in data["edges"]
        assert {"from": "CHK-02", "family": "bounds", "to": "REQ-01"} in data["edges"]
        assert {"from": "REQ-02", "family": "needs-all", "to": minted[0]["id"]} in data["edges"]
        assert "OPEN" in data["meta"]["prefixes"]

    def test_a_link_no_row_allows_is_kept_and_reported(self):
        nodes = [n1("REQ-01", "requirement", "satisfier"), n1("GOAL-01", "goal", "satisfier"), n1("ATK-01", "threat"),
                 n1("QST-01", "question"), n1("REQ-02", "requirement", "satisfier")]
        edges = [e1("REQ-01", "requires", "GOAL-01"), e1("ATK-01", "awaits", "QST-01"),
                 e1("REQ-02", "satisfies", "REQ-01")]
        data, report = convert({"meta": V1_FULL, "nodes": nodes, "edges": edges})
        assert len(data["edges"]) == 3
        assert report["links no row allows"] == [
            "ATK-01 needs-all (awaits) QST-01, from ATK-01 awaits QST-01",
            "REQ-01 needs-all (requires) GOAL-01, from REQ-01 requires GOAL-01",
            "REQ-02 needs-one (satisfies) REQ-01, from REQ-02 satisfies REQ-01"]

    def test_an_unknown_relation_could_not_be_mapped(self):
        nodes = [n1("REQ-01", "requirement", "satisfier"), n1("REQ-02", "requirement", "satisfier")]
        data, report = convert({"meta": V1_FULL, "nodes": nodes, "edges": [e1("REQ-01", "refines", "REQ-02")]})
        assert data["edges"] == []
        assert "REQ-01 refines REQ-02: no family for the relation `refines`; dropped" in lines(report, "could not map")

    def test_a_field_version_2_does_not_know_is_kept_and_reported(self):
        # `homed_by` outside an open status, and a field of the project's own: kept, and W10 will count them
        nodes = [n1("REQ-01", "requirement", "satisfier", homed_by="the next release"),
                 n1("REQ-02", "requirement", "satisfier", owner_note="x")]
        data, report = convert({"meta": V1_FULL, "nodes": nodes, "edges": []})
        assert data["nodes"][0]["homed_by"] == "the next release"
        said = lines(report, "could not map")
        assert "`homed_by` on 1 node(s), a field version 2 does not know: kept as it was, read by no tool (W10): " \
               "REQ-01" in said
        assert "`owner_note` on 1 node(s)" in said


class TestOutcomesThatMayDiffer:
    def test_a_base_version_2_fixes_otherwise_is_reported(self):
        nodes = [n1("REQ-01", "requirement", "premises"), n1("DEC-a", "decision", "satisfier"),
                 n1("GOAL-01", "goal", "premises"), n1("GOAL-02", "goal", "premises"), n1("GOAL-03", "goal", "satisfier"),
                 n1("ASM-01", "assumption", "chosen")]
        edges = [e1("GOAL-02", "requires", "GOAL-03")]       # GOAL-02 is refined into a required sub-goal
        data, report = convert({"meta": V1_FULL, "nodes": nodes, "edges": edges})
        said = lines(report, "outcome may differ")
        assert "REQ-01: a requirement with support `premises`" in said
        assert "DEC-a: a decision that needed a satisfier" in said
        assert "GOAL-01: a goal with support `premises`" in said
        assert "GOAL-02" not in said and "GOAL-03" not in said
        assert "ASM-01: an assumption `chosen` in version 1 is `given` here" in said

    def test_a_goal_that_waited_for_a_satisfier_and_requires_sub_goals_is_reported(self):
        # version 1: GOAL-01 waits for a satisfier (not argued yet); version 2 argues it from GOAL-02, so it holds
        nodes = [n1("GOAL-01", "goal", "satisfier"), n1("GOAL-02", "goal", "satisfier"),
                 n1("REQ-01", "requirement", "satisfier"), n1("DEC-a", "decision", "chosen")]
        edges = [e1("GOAL-01", "requires", "GOAL-02"), e1("REQ-01", "satisfies", "GOAL-02"),
                 e1("DEC-a", "satisfies", "REQ-01")]
        data, report = convert({"meta": V1_FULL, "nodes": nodes, "edges": edges})
        said = lines(report, "outcome may differ")
        assert "GOAL-01: a goal that waited for a satisfier in version 1 and requires sub-goals" in said
        assert "GOAL-02" not in said

    def test_a_goal_refined_only_through_links_with_their_own_domain_is_reported(self):
        nodes = [n1("GOAL-01", "goal", "premises"), n1("GOAL-02", "goal", "premises"),
                 n1("GOAL-03", "goal", "satisfier")]
        edges = [e1("GOAL-01", "requires", "GOAL-03", domain=["all"]), e1("GOAL-02", "requires", "GOAL-03")]
        _, report = convert({"meta": V1_FULL, "nodes": nodes, "edges": edges})
        said = lines(report, "outcome may differ")
        assert "GOAL-01: a goal with support `premises` in version 1 that requires sub-goals only through links " \
               "with their own domain" in said
        assert "GOAL-02" not in said


class TestStatusesAndMeta:
    def test_statuses(self):
        nodes = [n1("REQ-01", "requirement", "satisfier", status="superseded"),
                 n1("REQ-02", "requirement", "satisfier", status="suspect"),
                 n1("REQ-03", "requirement", "satisfier", status="open", homed_by="the next release"),
                 n1("REQ-04", "requirement", "satisfier", status="candidate")]
        data, report = convert({"meta": V1_FULL, "nodes": nodes, "edges": []})
        st = {n["id"]: n.get("status") for n in data["nodes"]}
        assert st == {"REQ-01": "retired", "REQ-02": None, "REQ-03": None, "REQ-04": "candidate"}
        assert not any("homed_by" in n for n in data["nodes"])
        said = lines(report, "statuses")
        assert "REQ-01: superseded -> retired" in said
        assert "REQ-03: status `open` dropped (active now); it waited on the next release" in said

    def test_the_project_values_are_carried_and_the_profile_kept_or_widened(self):
        meta = dict(V1_LITE, axes=[{"name": "env", "values": ["DEV", "PROD"], "ordered": True}],
                    where_aliases={"d.md": "docs/d.md"}, orphan_ok={"ASM-01": "a reason"}, team="ours")
        nodes = [n1("ASM-01", "assumption", "given")]
        data, report = convert({"meta": meta, "nodes": nodes, "edges": []})
        m = data["meta"]
        assert m["version"] == 2 and m["profile"] == "lite"
        assert m["axes"] == meta["axes"] and m["where_aliases"] == {"d.md": "docs/d.md"}
        assert m["orphan_ok"] == {"ASM-01": "a reason"} and m["team"] == "ours"
        assert "meta.team is not a version 1 key the converter knows" in lines(report, "meta")
        assert "relations" not in m and "assertion_kinds" not in m
        data, report = convert({"meta": V1_LITE, "nodes": [n1("QST-01", "question")], "edges": []})
        assert data["meta"]["profile"] == "full"
        assert "uses kinds the lite profile leaves out" in lines(report, "meta")
        data, _ = convert({"meta": dict(V1_FULL, orphan_exempt=["check", "question", "record"]), "nodes": [],
                           "edges": []})
        assert data["meta"]["orphan_exempt"] == ["evidence", "open"]

    def test_a_version_2_file_is_refused(self):
        with pytest.raises(ConvertError):
            convert({"meta": {"version": 2}, "nodes": [], "edges": []})


class TestTheFile:
    def test_a_stand_in_is_written_quoted_as_prose_is(self):
        # a one-word stand-in too, which a plain field would write unquoted
        assert flow({"id": "EVD-01", "kind": "evidence", "stand_in": "simulator"}) == \
            '{id: EVD-01, kind: evidence, stand_in: "simulator"}'

    def test_the_written_file_is_one_line_per_entry_and_loses_nothing(self):
        nodes = [n1("REQ-01", "requirement", "satisfier", domain=["Z1.*"], fingerprint="0badf00d"),
                 n1("DEC-a", "decision", "chosen", statement='A "quoted" word: and a colon', reviewed=None),
                 n1("ASM-01", "assumption", "given", reviewed="2024-01-10", watch=365)]
        nodes[2]["statement"] = "yes"
        nodes[2]["note"] = "no"                  # a YAML word in a field written plain must stay a string
        edges = [e1("DEC-a", "satisfies", "REQ-01", why="because: reasons")]
        meta = dict(V1_FULL, axes=[{"name": "zone", "values": ["Z1", "Z2"], "interfaces": True}])
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "graph.yml"
            p.write_text(yaml.safe_dump({"meta": meta, "nodes": nodes, "edges": edges}, sort_keys=False))
            code, out = call(["convert", "--graph", str(p)])
            assert code == 0, out
            v2 = Path(d) / "graph.v2.yml"
            text = v2.read_text()
            assert '  - {id: REQ-01, kind: requirement, statement: "statement of REQ-01", where: "spec.md §1", ' \
                   'domain: ["Z1.*"], fingerprint: "0badf00d"}' in text
            back = read_graph_file(v2)
            byid = {n["id"]: n for n in back["nodes"]}
            assert byid["DEC-a"]["statement"] == 'A "quoted" word: and a colon'
            assert byid["ASM-01"]["statement"] == "yes" and str(byid["ASM-01"]["reviewed"]) == "2024-01-10"
            assert byid["ASM-01"]["note"] == "no"
            assert byid["REQ-01"]["domain"] == ["Z1.*"]
            assert back["edges"][0]["why"] == "because: reasons"
            # the batch tool and --fix find each line
            code, out = call(["lint", "--graph", str(v2), "--fix"])
            assert "--fix could not locate" not in out
            # the default output is never overwritten; --in-place rewrites the file
            code, out = call(["convert", "--graph", str(p)])
            assert code == 1 and "exists; not overwritten" in out
            code, out = call(["convert", "--graph", str(p), "--in-place"])
            assert code == 0 and yaml.safe_load(p.read_text())["meta"]["version"] == 2
            code, out = call(["convert", "--graph", str(p), "--in-place"])
            assert code == 1 and "already version 2" in out
