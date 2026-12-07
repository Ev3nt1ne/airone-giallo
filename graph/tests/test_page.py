"""The page (`specgraph page`): built from the engine's own reading and agreeing with it place by place, its places
laid out from the graph's own axes, self-contained and offline, its script valid, and written where it is told."""
import json
import re
import shutil
import subprocess
import tomllib
from pathlib import Path

import pytest
import yaml

from helpers import AXES, META, call, edge, node, write
from specgraph import page
from specgraph.engine import read_as_logic
from specgraph.graph_file import read_graph_file
from specgraph.places import Grid

GRAPH_DIR = Path(__file__).resolve().parent.parent
TODAY = "2026-12-07"

# the engine's outcome behind each state the page draws
ENGINE = {"contradicted": "fails", "beyond": "not argued yet", "none": None}


def nodes_edges():
    """A graph that puts every state on some place: a failure from contradicting evidence (ASM-01 on Z3.DEV, and what
    rests on it), a claim beyond its evidence (DEC-c outside Z1), stale evidence (EVD-03, past its watch), a threat
    defended on credit (ATK-01: its defender is a decision), defended (ATK-02 on Z1, its defender measured) and
    undefended (ATK-02 elsewhere), an open, and a retired node."""
    nodes = [node("REQ-01"), node("REQ-02"), node("REQ-03"), node("DEC-a"), node("DEC-b"), node("DEC-c"),
             node("DEC-d"), node("ASM-01"), node("ATK-01"), node("ATK-02"),
             node("EVD-01", ["Z1.*"]), node("EVD-02", ["Z3.DEV"]),
             node("EVD-03", source="paper", reviewed="2020-01-01", watch=30), node("OPEN-01"),
             node("DEC-x", status="retired", retired_by="DEC-a")]
    edges = [edge("DEC-a", "satisfies", "REQ-01"), edge("DEC-a", "requires", "ASM-01"),
             edge("ATK-01", "obstructs", "REQ-01"), edge("DEC-b", "defends", "ATK-01"),
             edge("DEC-c", "satisfies", "REQ-02"), edge("ATK-02", "obstructs", "REQ-02"),
             edge("DEC-c", "defends", "ATK-02"), edge("EVD-01", "backs", "DEC-c"),
             edge("EVD-02", "contradicts", "ASM-01", why="seen to fail there"),
             edge("DEC-d", "satisfies", "REQ-03"), edge("EVD-03", "backs", "DEC-d"),
             edge("REQ-03", "awaits", "OPEN-01"), edge("DEC-x", "satisfies", "REQ-03")]
    return nodes, edges


def built(tmp_path, nodes, edges, meta=None, title="a graph"):
    """(the model, the engine's Logic, the graph file's path), with nothing but the module's own `build`."""
    p = write(dict(meta or META, orphan_ok={}), nodes, edges, tmp_path)
    data = read_graph_file(p)
    import datetime
    logic = read_as_logic(data["meta"], data["nodes"], data["edges"], root=tmp_path,
                          today=datetime.date.fromisoformat(TODAY))
    return page.build(data, logic, title, p), logic, p


def embedded(html):
    """The model a page carries, read back from its JSON block."""
    m = re.search(r'<script id="data" type="application/json">(.*?)</script>', html, re.S)
    return json.loads(m.group(1))


def placed(layout):
    """Every place a layout holds, with repeats."""
    return [p for _, _, ps in layout["slots"] for p in ps] + layout["rest"]


class TestTheModel:
    def test_every_state_is_the_engines_on_every_place(self, tmp_path):
        nodes, edges = nodes_edges()
        model, logic, _ = built(tmp_path, nodes, edges)
        assert sorted(model["places"]) == sorted(logic.elements) == sorted(Grid(AXES).places())
        assert len(model["nodes"]) == len(nodes) and len(model["edges"]) == len(edges)
        checked = 0
        for n in model["nodes"]:
            nid = n["id"]
            assert n["live"] == (nid in logic.live), nid
            for p in model["places"]:
                if nid not in logic.live or not logic.present(nid, p):
                    assert p not in n["at"], (nid, p)
                    continue
                state, know, reasons = n["at"][p][:3]
                assert ENGINE.get(state, state) == logic.outcome(nid, p), (nid, p, state)
                assert know == logic.knowledge(nid, p), (nid, p)
                if logic.is_assertion(nid):
                    assert reasons == logic.why_not(nid, p), (nid, p)
                checked += 1
            if n["at"]:
                assert n["worst"] == min({a[0] for a in n["at"].values()}, key=page.WORST_FIRST.index)
        assert checked > 100

    def test_each_finding_is_marked_with_the_engines_reasons(self, tmp_path):
        model, logic, _ = built(tmp_path, *nodes_edges())
        by = {n["id"]: n for n in model["nodes"]}
        # a failure from evidence that contradicts: on the place the evidence stands, and only there
        a = by["ASM-01"]["at"]
        assert a["Z3.DEV"][0] == "contradicted" and a["Z3.DEV"][3] == ["EVD-02"]
        assert "contradicted by EVD-02" in a["Z3.DEV"][2]
        assert a["Z1.DEV"][0] == "holds" and logic.outcome("ASM-01", "Z1.DEV") == "holds"
        # what rests on it fails there too, plainly: no evidence contradicts it
        assert by["DEC-a"]["at"]["Z3.DEV"][0] == "fails" and by["REQ-01"]["at"]["Z3.DEV"][0] == "fails"
        # beyond its evidence: backed by evidence that reaches Z1 only, measured there
        c = by["DEC-c"]["at"]
        assert c["Z1.DEV"][:2] == ["holds", "measured"]
        assert c["Z2.DEV"][0] == "beyond" and c["Z2.DEV"][3] == ["EVD-01"]
        assert any("beyond its evidence" in r for r in c["Z2.DEV"][2])
        # stale evidence is marked with the engine's reason; what it alone backs is drawn beyond it exactly where the
        # engine bounds it, and is never measured by it
        assert by["EVD-03"]["worst"] == "stale" and "stale" in by["EVD-03"]["at"]["Z1.DEV"][2][0]
        for p, s in by["DEC-d"]["at"].items():
            assert (s[0] == "beyond") == ("DEC-d" in logic.bounded(p)) and s[1] != "measured", (p, s)
        # a threat defended on credit (its only defender is chosen), defended, and undefended
        assert {s[0] for s in by["ATK-01"]["at"].values()} - {"undefended"} == {"defended on credit"}
        assert by["ATK-02"]["at"]["Z1.DEV"][0] == "defended" and by["ATK-02"]["at"]["Z2.DEV"][0] == "undefended"
        assert by["ATK-02"]["at"]["Z1.DEV"][2] == ["by DEC-c"]
        # an open carries no truth value; a retired node is kept, read as nothing
        assert {s[0] for s in by["OPEN-01"]["at"].values()} == {"none"}
        assert by["DEC-x"]["live"] is False and by["DEC-x"]["at"] == {}
        assert by["DEC-x"]["fields"]["retired_by"] == "DEC-a"

    def test_links_keep_their_family_and_read_by_their_verb(self, tmp_path):
        model, logic, _ = built(tmp_path, *nodes_edges())
        verbs = {(e["from"], e["to"]): (e["family"], e["verb"]) for e in model["edges"]}
        assert verbs[("EVD-02", "ASM-01")] == ("attacks", "contradicts")
        assert verbs[("DEC-b", "ATK-01")] == ("attacks", "defends")
        assert verbs[("ATK-01", "REQ-01")] == ("attacks", "obstructs")
        assert verbs[("EVD-01", "DEC-c")] == ("bounds", "backs")
        assert verbs[("REQ-03", "OPEN-01")] == ("needs-all", "awaits")
        assert model["families"] == ["needs-all", "needs-one", "bounds", "attacks"]
        contra = next(e for e in model["edges"] if e["verb"] == "contradicts")
        # it counts on its cell and that cell's boundaries, as the engine reads it, and nowhere else
        assert contra["why"] == "seen to fail there" and "Z3.DEV" in contra["counts"]
        assert all(logic.covers({"Z3.DEV"}, p) for p in contra["counts"]), contra["counts"]
        assert next(e for e in model["edges"] if e["from"] == "DEC-x")["counts"] == []

    def test_a_link_to_a_node_not_in_the_file_is_left_out_and_counted(self, tmp_path):
        model, _, _ = built(tmp_path, [node("REQ-01"), node("DEC-a")],
                            [edge("DEC-a", "satisfies", "REQ-01"), edge("DEC-zz", "satisfies", "REQ-01")])
        assert len(model["edges"]) == 1 and model["dangling"] == 1


class TestPlaces:
    @pytest.mark.parametrize("axes", [
        [],
        [{"name": "env", "values": ["DEV", "PROD"], "ordered": True}],
        [{"name": "side", "values": ["A", "B", "C", "D"], "interfaces": True}],
        AXES,
        [{"name": "env", "values": ["DEV", "QA", "PROD"], "ordered": True, "interfaces": True},
         {"name": "side", "values": ["CLIENT", "SERVER"], "interfaces": True},
         {"name": "edition", "values": ["FREE", "PAID"], "ordered": True}],
    ])
    def test_every_place_of_the_axes_is_laid_out_once(self, axes):
        grid = Grid(axes)
        layout = page.place_layout(grid, grid.places())
        laid = placed(layout)
        assert sorted(laid) == sorted(grid.places())
        rows, cols = layout["rows"], layout["cols"]
        for r, c, ps in layout["slots"]:
            assert 0 <= r < len(rows) and 0 <= c < len(cols) and not (rows[r]["boundary"] and cols[c]["boundary"])
            for p in ps:      # a cell sits on a cell row and column, a boundary in a boundary slot
                assert (rows[r]["boundary"] or cols[c]["boundary"]) == bool(re.search(r"[~>]", p)), p

    def test_the_grid_is_the_graphs_own(self, tmp_path):
        meta = dict(META, axes=[{"name": "ground", "values": ["ROCK", "SAND", "ICE"], "interfaces": True}])
        model, _, _ = built(tmp_path, [node("REQ-01", ["SAND"])], [], meta=meta)
        assert model["axes"] == [{"name": "ground", "values": ["ROCK", "SAND", "ICE"], "interfaces": True,
                                  "ordered": False}]
        assert [r["label"] for r in model["layout"]["rows"]] == ["ROCK", "ROCK | SAND", "SAND", "SAND | ICE", "ICE"]
        assert model["layout"]["rest"] == ["ROCK~ICE"]            # two values that are not next to each other
        assert set(model["nodes"][0]["at"]) == {"SAND", "ROCK~SAND", "SAND~ICE", "ROCK~ICE"} - {"ROCK~ICE"}

    def test_no_axes_is_one_place(self, tmp_path):
        model, _, _ = built(tmp_path, [node("REQ-01")], [], meta=dict(META, axes=[]))
        assert model["places"] == ["all"] and placed(model["layout"]) == ["all"]
        assert model["nodes"][0]["at"]["all"][0] == "not argued yet"


class TestThePage:
    def page_text(self, tmp_path, nodes=None, edges=None):
        model, _, _ = built(tmp_path, *(nodes_edges() if nodes is None else (nodes, edges)))
        return page.render(model), model

    def test_it_carries_the_model_whole(self, tmp_path):
        html, model = self.page_text(tmp_path)
        assert embedded(html) == json.loads(json.dumps(model))
        assert "__DATA__" not in html and "__TITLE__" not in html

    def test_offline(self, tmp_path):
        html, _ = self.page_text(tmp_path)
        urls = set(re.findall(r"https?://[^\s\"'<>)`]+", html)) - {"http://www.w3.org/2000/svg"}
        assert not urls, urls
        for pattern in (r"<script[^>]+src=", r"<link[^>]+href=", r"@import", r"\bfetch\(", r"XMLHttpRequest",
                        r"<img[^>]+src=", r"<iframe", r"url\(['\"]?(?!#)"):
            assert not re.search(pattern, html), pattern

    def test_no_statement_can_break_out_of_the_data(self, tmp_path):
        evil = '</script><script>alert(1)</script> <!--   & "quotes" __TITLE__ __DATA__'
        html, _ = self.page_text(tmp_path, [node("REQ-01", statement=evil)], [])
        block = re.search(r'<script id="data" type="application/json">(.*?)</script>', html, re.S).group(1)
        assert "<" not in block and " " not in block
        assert embedded(html)["nodes"][0]["statement"] == evil
        model, _, _ = built(tmp_path, [node("REQ-01")], [], title="__DATA__ <b>& co</b>")
        out = page.render(model)
        assert "<title>__DATA__ &lt;b&gt;&amp; co&lt;/b&gt;</title>" in out and embedded(out)["title"] == model["title"]

    @pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
    def test_its_script_parses(self, tmp_path):
        html, _ = self.page_text(tmp_path)
        scripts = re.findall(r"<script>(.*?)</script>", html, re.S)
        assert len(scripts) == 1
        js = tmp_path / "page.js"
        js.write_text(scripts[0])
        r = subprocess.run(["node", "--check", str(js)], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr


class TestTheCommand:
    def test_writes_the_page_where_told_and_leaves_the_graph_alone(self, tmp_path):
        nodes, edges = nodes_edges()
        p = write(dict(META, orphan_ok={}), nodes, edges, tmp_path)
        before = p.read_bytes()
        out = tmp_path / "out" / "view.html"
        code, text = call(["page", "--graph", str(p), "--out", str(out), "--today", TODAY, "--title", "Rover"])
        assert code == 0, text
        places = len(Grid(AXES).places())
        assert f"page: {out}" in text and f"15 nodes (14 live), 13 links, {places} place(s)" in text
        assert "engine: " in text and p.read_bytes() == before
        model = embedded(out.read_text(encoding="utf-8"))
        assert model["title"] == "Rover" and model["source"] == str(p.resolve())

    def test_by_default_the_page_goes_to_the_temporary_folder(self, tmp_path, monkeypatch):
        monkeypatch.setattr(page.tempfile, "gettempdir", lambda: str(tmp_path / "tmp"))
        repo = tmp_path / "project"
        repo.mkdir()
        p = write(dict(META, orphan_ok={}), [node("REQ-01")], [], repo)
        code, text = call(["page", "--graph", str(p)])
        written = Path(re.search(r"page: (.*)", text).group(1))
        assert code == 0 and written.exists() and written.parent == tmp_path / "tmp" / "specgraph"
        assert not list(repo.glob("*.html")) and written.name.startswith("project-graph-")
        other = tmp_path / "elsewhere" / "project"
        other.mkdir(parents=True)
        assert page.default_out(write(META, [], [], other)) != written     # a second project never shares it

    @pytest.mark.parametrize("profile", ["lite", "full"])
    def test_an_empty_graph_of_either_profile(self, tmp_path, profile):
        g = tmp_path / "graph.yml"
        assert call(["init", "--profile", profile, "--graph", str(g)])[0] == 0
        code, text = call(["page", "--graph", str(g), "--out", str(tmp_path / "p.html")])
        assert code == 0 and "0 nodes (0 live), 0 links, 1 place(s)" in text, text
        model = embedded((tmp_path / "p.html").read_text(encoding="utf-8"))
        meta = yaml.safe_load(g.read_text())["meta"]
        assert model["kinds"] == meta["kinds"] and model["families"] == list(meta["families"])

    def test_an_unreadable_graph_file(self, tmp_path):
        g = tmp_path / "graph.yml"
        g.write_text("meta: [unclosed")
        code, text = call(["page", "--graph", str(g), "--out", str(tmp_path / "p.html")])
        assert code == 1 and "cannot be read" in text and not (tmp_path / "p.html").exists()

    def test_as_of_a_commit(self, tmp_path):
        def git(*args):
            return subprocess.run(["git", "-C", str(tmp_path), *args], check=True, capture_output=True,
                                  text=True).stdout
        p = write(dict(META, axes=[], orphan_ok={}), [node("REQ-01", statement="The first wording.")], [], tmp_path)
        git("init", "-q")
        git("-c", "user.email=t@example.invalid", "-c", "user.name=t", "add", ".")
        git("-c", "user.email=t@example.invalid", "-c", "user.name=t", "commit", "-qm", "first")
        p.write_text(p.read_text().replace("The first wording.", "The second wording."))
        code, text = call(["page", "--graph", str(p), "--as-of", "HEAD", "--out", str(tmp_path / "p.html")])
        assert code == 0 and "as of " in text, text
        model = embedded((tmp_path / "p.html").read_text(encoding="utf-8"))
        assert model["nodes"][0]["statement"] == "The first wording." and model["as_of"].startswith("as of ")


def test_the_template_ships_with_the_package():
    """An installed package carries the template: without it in package-data, a wheel holds the module only and
    `specgraph page` cannot find its page."""
    data = tomllib.loads((GRAPH_DIR / "pyproject.toml").read_text(encoding="utf-8"))
    patterns = data["tool"]["setuptools"]["package-data"]["specgraph"]
    assert any(Path(page.TEMPLATE).match(p) for p in patterns), patterns
