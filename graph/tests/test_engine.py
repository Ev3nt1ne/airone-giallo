"""The engine's rules new in version 2, each on a small graph: evidence that contradicts (a statement can be false),
evidence that bounds a claim to its reach, stale evidence read as absent (it neither bounds, measures nor
contradicts), a bridge that carries only standing evidence, and what the
cascade says when a contradiction comes to stand or is lifted."""
from specgraph.engine import Logic, build_indexes, grid_of, node_domains, read_as_logic
from helpers import META, edge, node, run, section


def logic(nodes, edges, stale=None):
    meta = dict(META)
    byid, _, _ = build_indexes(nodes, edges)
    grid = grid_of(meta)
    return Logic(meta, nodes, edges, byid, grid, node_domains(nodes, grid), stale or {})


def assert_reads_as_without(stale, without):
    """Every assertion and threat reads, place by place, as it does in the graph without the stale evidence's links:
    outcome, knowledge and what keeps it from holding."""
    for e in stale.elements:
        for n in without.at(e)[0]:
            if stale.is_assertion(n) or stale.kind(n) == "threat":
                assert (stale.outcome(n, e), stale.knowledge(n, e), stale.why_not(n, e)) == \
                    (without.outcome(n, e), without.knowledge(n, e), without.why_not(n, e)), (n, e)


def row(nid, reason):
    return f"{nid:<22} [{reason}]"


class TestContradicts:
    """Evidence that stands makes what it contradicts fail on the evidence's own places; whatever its satisfiers."""

    def graph(self):
        nodes = [node("DEC-a", ["all"]), node("REQ-01", ["all"]), node("ASM-01", ["all"]),
                 node("EVD-01", ["Z2.BETA"]), node("ARG-01", ["all"])]
        edges = [edge("DEC-a", "satisfies", "REQ-01"), edge("EVD-01", "requires", "ASM-01"),
                 edge("EVD-01", "contradicts", "REQ-01"), edge("ARG-01", "requires", "REQ-01")]
        return nodes, edges

    def test_it_fails_on_the_evidence_places_and_the_failure_spreads(self):
        lg = logic(*self.graph())
        assert lg.outcome("REQ-01", "Z2.BETA") == "fails"                 # its satisfier does not save it
        assert lg.why_not("REQ-01", "Z2.BETA") == ["contradicted by EVD-01"]
        assert lg.outcome("ARG-01", "Z2.BETA") == "fails"
        assert lg.outcome("REQ-01", "Z2.PROD") == "holds"                 # elsewhere the evidence says nothing
        # a boundary of the evidence's cell is read; a cell across that boundary is not
        assert lg.outcome("REQ-01", "Z1.BETA~Z2.BETA") == "fails"
        assert lg.outcome("REQ-01", "Z1.BETA") == "holds"

    def test_evidence_whose_standing_is_not_argued_yet_leaves_it_not_argued_yet(self):
        nodes, edges = self.graph()
        nodes.append(node("OPEN-01", ["all"]))
        edges.append(edge("ASM-01", "awaits", "OPEN-01"))               # the bridge itself awaits an argument
        lg = logic(nodes, edges)
        assert lg.outcome("REQ-01", "Z2.BETA") == "not argued yet"
        assert lg.why_not("REQ-01", "Z2.BETA")[0] == \
            "contradicted by EVD-01 if it stands (what it requires is not argued yet here)"

    def test_evidence_may_await_an_open_and_then_does_not_stand(self):
        # evidence may await an open (a row of the full profile's families): no W0; while the open misses an argument
        # the evidence does not stand and what it contradicts is not argued yet; an open that misses evidence moves
        # nothing
        nodes, edges = self.graph()
        nodes.append(node("OPEN-01", ["all"]))
        edges.append(edge("EVD-01", "awaits", "OPEN-01"))
        code, out = run(nodes, edges, "--today", "2024-06-01")
        assert "W0" not in out and code == 0, out
        lg = logic(nodes, edges)
        assert lg.outcome("EVD-01", "Z2.BETA") == "does not stand"
        assert lg.outcome("REQ-01", "Z2.BETA") == "not argued yet"
        assert "contradicted by EVD-01 if it stands (it awaits an open here)" in lg.why_not("REQ-01", "Z2.BETA")
        nodes[-1]["missing"] = "evidence"
        lg = logic(nodes, edges)
        assert lg.outcome("EVD-01", "Z2.BETA") == "stands"
        assert lg.outcome("REQ-01", "Z2.BETA") == "fails"

    def test_stale_evidence_contradicts_nothing(self):
        # stale evidence is read as absent: what it contradicts reads as if it had never been contradicted
        nodes, edges = self.graph()
        lg = logic(nodes, edges, stale={"EVD-01": "its code changed"})
        assert lg.outcome("EVD-01", "Z2.BETA") == "stale"
        assert lg.outcome("REQ-01", "Z2.BETA") == "holds" and lg.why_not("REQ-01", "Z2.BETA") == []
        assert_reads_as_without(lg, logic(nodes, [x for x in edges if x["from"] != "EVD-01"]))

    def test_a_contradiction_that_depends_on_a_contradiction_is_read_well_founded(self):
        # EVD-02 contradicts ASM-01, the bridge EVD-01 stands on: EVD-01 no longer stands, so REQ-01 holds again
        nodes, edges = self.graph()
        nodes += [node("EVD-02", ["Z2.BETA"]), node("ASM-02", ["all"])]
        edges += [edge("EVD-02", "requires", "ASM-02"), edge("EVD-02", "contradicts", "ASM-01")]
        lg = logic(nodes, edges)
        assert lg.outcome("ASM-01", "Z2.BETA") == "fails"
        assert lg.outcome("EVD-01", "Z2.BETA") == "does not stand"
        assert lg.outcome("REQ-01", "Z2.BETA") == "holds"

    def test_with_no_contradiction_nothing_changes(self):
        nodes, edges = self.graph()
        lg0 = logic(nodes, [e for e in edges if e["family"] != "attacks"])
        lg1 = logic(nodes, [e for e in edges if e["family"] != "attacks"] + [edge("EVD-01", "contradicts", "ARG-01",
                                                                                 domain=["Z2.BETA"])])
        for e in lg0.elements:
            if e not in ("Z2.BETA",) and "Z2.BETA" not in lg0.grid.sides(e):
                assert {n: lg0.outcome(n, e) for n in lg0.live} == {n: lg1.outcome(n, e) for n in lg1.live}, e

    def test_the_cascade_says_when_a_contradiction_comes_to_stand_and_when_it_is_lifted(self):
        nodes, edges = self.graph()
        nodes.append(node("OPEN-01", ["all"]))
        edges.append(edge("ASM-01", "awaits", "OPEN-01"))
        # answering the open (it changes) lets the contradiction stand; the cascade flags what awaits it
        code, out = run(nodes, edges, "--what-if", "OPEN-01")
        assert row("ASM-01", "awaits OPEN-01, which changed: re-review") in section(out, "flagged")
        # the evidence changed: the contradiction is lifted where it stood
        code, out = run(*self.graph(), "--what-if", "EVD-01")
        lifted = section(out, "come to hold")
        assert row("REQ-01", "fails -> holds: contradiction by EVD-01 lifted") in lifted
        assert row("ARG-01", "fails -> holds: rests on what the change lifted") in lifted

    def test_the_summary_counts_the_contradicted(self):
        code, out = run(*self.graph(), "--today", "2024-06-01")
        assert "2 assertion(s) fail somewhere (1 contradicted by evidence)" in out


class TestBounds:
    """Evidence bounds what it backs: the claim holds only where its backing (or the bridge it requires) reaches;
    beyond, it is not argued yet, never failed."""

    def graph(self, evidence_domain=("Z2.BETA",), bridge_domain=("Z2.BETA",)):
        nodes = [node("ARG-01", ["all"]), node("ASM-01", ["all"]), node("EVD-01", list(evidence_domain)),
                 node("ASM-09", list(bridge_domain))]
        edges = [edge("ARG-01", "requires", "ASM-01"), edge("EVD-01", "backs", "ARG-01"),
                 edge("EVD-01", "requires", "ASM-09")]
        return nodes, edges

    def test_beyond_its_evidence_a_claim_is_not_argued_yet(self):
        lg = logic(*self.graph())
        assert (lg.outcome("ARG-01", "Z2.BETA"), lg.knowledge("ARG-01", "Z2.BETA")) == ("holds", "measured")
        assert lg.outcome("ARG-01", "Z1.BETA") == "not argued yet"
        assert lg.why_not("ARG-01", "Z1.BETA") == [
            "beyond its evidence here: EVD-01 does not reach this place, nor does an assumption it requires"]

    def test_the_bridge_carries_the_evidence_to_its_places(self):
        lg = logic(*self.graph(bridge_domain=("Z2.BETA", "Z3.*")))
        assert lg.outcome("ARG-01", "Z3.SCALE") == "holds"
        assert lg.knowledge("ARG-01", "Z3.SCALE") == "measured"
        assert lg.outcome("ARG-01", "Z1.SCALE") == "not argued yet"

    def test_a_bridge_carries_only_evidence_that_stands(self):
        # EVD-01 awaits an open that misses an argument, so it stands nowhere; where only its bridge reaches, the
        # decision it backs is still taken as given and the threat it defends is defended on credit, not measured
        nodes, edges = self.graph(bridge_domain=("Z2.BETA", "Z3.*"))
        nodes += [node("OPEN-01"), node("DEC-a", ["all"]), node("ATK-01", ["all"]), node("REQ-01", ["all"])]
        edges += [edge("EVD-01", "awaits", "OPEN-01"), edge("EVD-01", "backs", "DEC-a"),
                  edge("DEC-a", "defends", "ATK-01"), edge("ATK-01", "obstructs", "REQ-01"),
                  edge("DEC-a", "satisfies", "REQ-01")]
        lg = logic(nodes, edges)
        for e in ("Z2.BETA", "Z3.SCALE"):
            assert lg.knowledge("DEC-a", e) == "given", e
            assert lg.outcome("ATK-01", e) == "defended on credit", e
        # the open answered, the evidence stands, and the bridge carries it again
        lg = logic(nodes, edges[:-5] + edges[-4:])
        assert lg.knowledge("DEC-a", "Z3.SCALE") == "measured"
        assert lg.outcome("ATK-01", "Z3.SCALE") == "defended"
        # evidence that stands on one of its places and not on another is carried by no bridge: which of its places
        # would the bridge stand for?
        nodes[2]["domain"] = ["Z2.BETA", "Z2.PROD"]
        nodes[3]["domain"] = ["Z2.BETA", "Z2.PROD", "Z3.*"]   # the bridge holds on all of them
        edges[3]["domain"] = ["Z2.PROD"]                       # the open is missing on Z2.PROD only
        lg = logic(nodes, edges)
        assert (lg.outcome("EVD-01", "Z2.BETA"), lg.outcome("EVD-01", "Z2.PROD")) == ("stands", "does not stand")
        assert lg.knowledge("DEC-a", "Z2.BETA") == "measured"
        assert lg.knowledge("DEC-a", "Z3.SCALE") == "given"

    def test_the_links_own_domain_narrows_the_reach(self):
        nodes, edges = self.graph(evidence_domain=("all",), bridge_domain=("all",))
        edges[1]["domain"] = ["Z1.*"]
        lg = logic(nodes, edges)
        assert lg.outcome("ARG-01", "Z1.DEV") == "holds"
        assert lg.outcome("ARG-01", "Z2.DEV") == "not argued yet"

    def test_stale_backing_is_read_as_absent(self):
        # a claim whose only evidence is stale is argued and unbounded, as if it had never been measured
        nodes, edges = self.graph()
        lg = logic(nodes, edges, stale={"EVD-01": "past its watch"})
        for e in ("Z2.BETA", "Z1.BETA"):
            assert (lg.outcome("ARG-01", e), lg.knowledge("ARG-01", e), lg.why_not("ARG-01", e)) == \
                ("holds", "argued", []), e
        assert_reads_as_without(lg, logic(nodes, [x for x in edges if x["from"] != "EVD-01"]))
        # beside evidence that counts, stale evidence adds nothing: the claim is bounded by the other alone
        nodes.append(node("EVD-02", ["Z2.BETA"]))
        edges += [edge("EVD-02", "backs", "ARG-01"), edge("EVD-02", "requires", "ASM-09")]
        lg = logic(nodes, edges, stale={"EVD-01": "past its watch"})
        assert lg.outcome("ARG-01", "Z1.BETA") == "not argued yet"
        assert lg.why_not("ARG-01", "Z1.BETA") == [
            "beyond its evidence here: EVD-02 does not reach this place, nor does an assumption it requires"]

    def test_an_unbacked_claim_is_not_bounded_and_retired_evidence_unbounds(self):
        nodes, edges = self.graph()
        assert logic(nodes, edges[:1]).outcome("ARG-01", "Z1.BETA") == "holds"
        nodes[2]["status"] = "retired"
        assert logic(nodes, edges).outcome("ARG-01", "Z1.BETA") == "holds"


class TestRecords:
    """Staleness is read from the record against git: a test of `evidence.records` in a throwaway repository."""

    def test_a_run_goes_stale_when_its_code_changes_and_a_review_past_its_watch(self, tmp_path):
        import datetime
        import subprocess
        from specgraph.evidence import records

        def git(*a):
            return subprocess.run(["git", "-C", str(tmp_path), *a], capture_output=True, text=True, check=True).stdout
        git("init", "-q")
        git("config", "user.email", "t@example.invalid")
        git("config", "user.name", "t")
        (tmp_path / "code.py").write_text("x = 1\n")
        git("add", ".")
        git("commit", "-qm", "one")
        sha = git("rev-parse", "HEAD").strip()
        nodes = [{"id": "EVD-01", "kind": "evidence", "commit": sha, "paths": ["code.py"]},
                 {"id": "EVD-02", "kind": "evidence", "reviewed": datetime.date(2024, 1, 1), "watch": 30},
                 {"id": "EVD-03", "kind": "evidence"},
                 {"id": "EVD-04", "kind": "evidence", "commit": "0" * 40, "paths": ["code.py"]},
                 {"id": "EVD-05", "kind": "evidence", "commit": 1234567, "paths": ["code.py"]},
                 {"id": "EVD-06", "kind": "evidence", "reviewed": "2024-01-01T10:00", "watch": True}]
        r = records(nodes, tmp_path, datetime.date(2024, 1, 31))
        assert r["stale"] == {} and r["unrecorded"] == ["EVD-03"]
        assert "EVD-04" in r["unchecked"]                       # a commit this clone lacks: not checkable, no error
        assert [nid for nid, _ in r["errors"]] == ["EVD-05", "EVD-06"]
        (tmp_path / "code.py").write_text("x = 2\n")
        r = records(nodes, tmp_path, datetime.date(2024, 2, 1))
        assert r["stale"]["EVD-01"].startswith(f"its code changed since it ran at {sha}: code.py")
        assert r["stale"]["EVD-02"] == "past its watch: reviewed 2024-01-01, due 2024-01-31"
        # outside a repository a run is not checkable
        assert "EVD-01" in records(nodes, None, datetime.date(2024, 1, 2))["unchecked"]

    def test_read_as_logic_judges_staleness_from_the_records(self):
        import datetime
        nodes = [node("ARG-01", ["all"]), node("ASM-01", ["all"]),
                 node("EVD-01", ["all"], source="paper", reviewed=datetime.date(2024, 1, 1), watch=10)]
        edges = [edge("ARG-01", "requires", "ASM-01"), edge("EVD-01", "requires", "ASM-01"),
                 edge("EVD-01", "backs", "ARG-01")]
        assert read_as_logic(META, nodes, edges, today=datetime.date(2024, 1, 5)).outcome("ARG-01", "Z1.DEV") == "holds"
        assert read_as_logic(META, nodes, edges, today=datetime.date(2024, 1, 5)).knowledge("ARG-01", "Z1.DEV") == \
            "measured"
        lg = read_as_logic(META, nodes, edges, today=datetime.date(2024, 1, 12))
        assert lg.outcome("EVD-01", "Z1.DEV") == "stale"
        assert (lg.outcome("ARG-01", "Z1.DEV"), lg.knowledge("ARG-01", "Z1.DEV")) == ("holds", "argued")
