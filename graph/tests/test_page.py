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
        # engine bounds it, which is everywhere (stale evidence keeps its bound and reaches no place), and is never
        # measured by it
        assert by["EVD-03"]["worst"] == "stale" and "stale" in by["EVD-03"]["at"]["Z1.DEV"][2][0]
        assert by["DEC-d"]["at"]
        for p, s in by["DEC-d"]["at"].items():
            assert s[0] == "beyond" and "DEC-d" in logic.bounded(p) and s[1] != "measured", (p, s)
        # a threat defended on credit (its only defender is chosen), defended, and undefended
        assert {s[0] for s in by["ATK-01"]["at"].values()} - {"undefended"} == {"defended on credit"}
        assert by["ATK-02"]["at"]["Z1.DEV"][0] == "defended" and by["ATK-02"]["at"]["Z2.DEV"][0] == "undefended"
        assert by["ATK-02"]["at"]["Z1.DEV"][2] == ["by DEC-c"]
        # an open carries no truth value; a retired node is kept, read as nothing
        assert {s[0] for s in by["OPEN-01"]["at"].values()} == {"none"}
        assert by["DEC-x"]["live"] is False and by["DEC-x"]["at"] == {}
        assert by["DEC-x"]["fields"]["retired_by"] == "DEC-a"
        # the stand-in evidence was measured on is shown as written
        assert by["EVD-01"]["fields"]["stand_in"] == "the test bench"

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


# ---------- the layout: the template's own layout block, run alone in node ----------
NODE = shutil.which("node")
needs_node = pytest.mark.skipif(NODE is None, reason="node is not installed: the page's layout is not run")
# the box sizes of a map, as the template's CFG gives them; both layouts are measured with the same ones
BOX = {"charW": 6.3, "boxPad": 26, "boxH": 18, "rowGap": 6, "colGap": 70}
KIND_ORDER = ["objective", "goal", "requirement", "threat", "decision", "assumption", "evidence", "open"]

# The map's layout before this one, as a reference to measure against: a column per kind, ordered by passes on each
# node's relative place in its column, then split into sub-columns of a number of rows chosen so the map's shape is
# nearest the view's, every column centred on the tallest.
PREVIOUS = r"""
function previousLayout(ids, kindOf, nbrsOf, order, width, view, B) {
  const cols = new Map();
  for (const id of ids) { const k = kindOf(id); if (!cols.has(k)) cols.set(k, []); cols.get(k).push(id); }
  const ks = order.filter(k => cols.has(k)).concat([...cols.keys()].filter(k => !order.includes(k)).sort());
  for (const k of ks) cols.get(k).sort(natural);
  const pos = new Map(), colOf = new Map(), inSet = new Set(ids);
  const setPos = () => { for (const k of ks) cols.get(k).forEach((id, i, a) => { pos.set(id, a.length > 1 ? i / (a.length - 1) : 0.5); colOf.set(id, k); }); };
  setPos();
  const nb = id => nbrsOf(id).filter(x => inSet.has(x) && colOf.get(x) !== colOf.get(id));
  for (let s = 0; s < 8; s++) {
    for (const k of ks) {
      const key = new Map(cols.get(k).map(id => { const ns = nb(id); return [id, ns.length ? ns.reduce((a, x) => a + pos.get(x), 0) / ns.length : pos.get(id)]; }));
      cols.get(k).sort((a, b) => (key.get(a) - key.get(b)) || natural(a, b));
    }
    setPos();
  }
  const geometry = rowsCap => {
    const rowH = B.boxH + B.rowGap;
    const lay = ks.map(k => { const c = cols.get(k), sub = Math.ceil(c.length / rowsCap); return { k, c, sub, rows: Math.ceil(c.length / sub), bw: width(k) }; });
    const maxRows = Math.max(1, ...lay.map(c => c.rows));
    const P = new Map(); let x = 0;
    for (const c of lay) {
      const y0 = 44 + (maxRows - c.rows) * rowH / 2;
      c.c.forEach((id, i) => P.set(id, { x: x + Math.floor(i / c.rows) * (c.bw + 8), y: y0 + (i % c.rows) * rowH, w: c.bw, h: B.boxH }));
      x += c.sub * c.bw + (c.sub - 1) * 8 + B.colGap;
    }
    return { P, w: Math.max(x - B.colGap + 20, 200), h: 44 + maxRows * rowH + 10 };
  };
  const tallest = Math.max(1, ...ks.map(k => cols.get(k).length)), want = Math.log(view[0] / view[1]);
  let best = null;
  for (let r = Math.min(8, tallest); r <= tallest; r++) {
    const g = geometry(r), d = Math.abs(Math.log(g.w / g.h) - want);
    if (!best || d < best.d - 1e-9) best = { d, g };
  }
  return best.g.P;
}
"""

DRIVER = r"""
const G = JSON.parse(require("fs").readFileSync(process.argv[2], "utf8"));
const kind = new Map(G.nodes.map(n => [n.id, n.kind])), nb = new Map(G.nodes.map(n => [n.id, []]));
for (const [a, b] of G.links) { nb.get(a).push(b); nb.get(b).push(a); }
const B = G.box, bw = new Map();
for (const n of G.nodes) bw.set(n.kind, Math.max(bw.get(n.kind) || 0, Math.ceil(B.boxPad + (n.id.length + 2) * B.charW)));
const ids = G.nodes.map(n => n.id), kindOf = id => kind.get(id), nbrsOf = id => nb.get(id), width = k => bw.get(k);
const cols = kindColumns(ids, kindOf, G.order);
const now = columnGeometry(cols, arrange(cols, nbrsOf, G.sweeps), width, B.boxH, B.rowGap, B.colGap, 44).P;
const before = previousLayout(ids, kindOf, nbrsOf, G.order, width, G.view, B);
const out = P => Object.fromEntries([...P].map(([id, p]) => [id, [p.x, p.y, p.w, p.h]]));
console.log(JSON.stringify({ now: out(now), before: out(before), columns: cols.map(c => [c.k, c.ids]),
  length: linkLength(now, G.links), before_length: linkLength(before, G.links),
  straight: linkLength(now, G.links, true), before_straight: linkLength(before, G.links, true) }));
"""


def layout_block():
    """The template's layout block: the pure functions between its two markers, which the page itself runs."""
    m = re.search(r"// ---------- layout:.*?\n(.*?)// ---------- end of layout", page.template_text(), re.S)
    assert m, "the template has no layout block between its markers"
    return m.group(1)


def lay_out(tmp_path, nodes, links, sweeps=8, view=(1100, 860)):
    """The page's map layout of the graph {id: kind} and links [(a, b)], today's and the previous one."""
    g = {"nodes": [{"id": i, "kind": k} for i, k in nodes.items()], "links": [list(x) for x in links],
         "order": KIND_ORDER, "box": BOX, "sweeps": sweeps, "view": list(view)}
    (tmp_path / "graph.json").write_text(json.dumps(g))
    js = tmp_path / "layout.js"
    js.write_text(layout_block() + PREVIOUS + DRIVER)
    r = subprocess.run([NODE, str(js), str(tmp_path / "graph.json")], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def rover():
    """The README's rover, in the full profile with an objective and a goal (as `draw`'s tests have it)."""
    nodes = {"OBJ-01": "objective", "GOAL-01": "goal", "REQ-01": "requirement", "ASM-01": "assumption",
             "DEC-daylight": "decision", "DEC-blind-stop": "decision", "ATK-01": "threat"}
    links = [("GOAL-01", "OBJ-01"), ("REQ-01", "GOAL-01"), ("DEC-daylight", "REQ-01"), ("DEC-daylight", "ASM-01"),
             ("ATK-01", "REQ-01"), ("DEC-blind-stop", "ATK-01")]
    return nodes, links


def generated(n=300, seed=7):
    """A generated graph of about N nodes in the method's shape: goals under an objective, requirements under goals,
    decisions satisfying requirements and resting on assumptions, threats on requirements and their defenders,
    evidence backing decisions and assumptions, opens awaited. Seeded, so every run draws the same graph."""
    import random
    rnd = random.Random(seed)
    share = {"goal": 0.08, "requirement": 0.22, "threat": 0.17, "decision": 0.14, "assumption": 0.11,
             "evidence": 0.17, "open": 0.1}
    nodes = {"OBJ-1": "objective"}
    by = {"objective": ["OBJ-1"]}
    for k, s in share.items():
        by[k] = [f"{k[:3].upper()}-{i}" for i in range(1, round(n * s) + 1)]
        nodes.update({i: k for i in by[k]})
    links = [(g, "OBJ-1") for g in by["goal"]]
    pick = lambda k, lo=1, hi=2: rnd.sample(by[k], rnd.randint(lo, hi))
    links += [(r, g) for r in by["requirement"] for g in pick("goal", 1, 1)]
    links += [(d, r) for d in by["decision"] for r in pick("requirement", 1, 3)]
    links += [(d, a) for d in by["decision"] for a in pick("assumption", 0, 2)]
    links += [(t, r) for t in by["threat"] for r in pick("requirement", 1, 2)]
    links += [(d, t) for t in by["threat"] for d in pick("decision", 0, 1)]
    links += [(e, x) for e in by["evidence"] for x in rnd.sample(by["decision"] + by["assumption"], 1)]
    links += [(r, o) for o in by["open"] for r in pick("requirement", 1, 1)]
    return nodes, sorted(set(links))


@needs_node
class TestTheLayout:
    @pytest.mark.parametrize("graph", [rover, generated])
    def test_one_column_per_kind_never_split_and_packed(self, tmp_path, graph):
        nodes, links = graph()
        out = lay_out(tmp_path, nodes, links)
        now = out["now"]
        assert sorted(now) == sorted(nodes)
        assert [k for k, _ in out["columns"]] == [k for k in KIND_ORDER if k in nodes.values()]
        pitch = BOX["boxH"] + BOX["rowGap"]
        for k, ids in out["columns"]:
            assert sorted(ids) == sorted(i for i, kk in nodes.items() if kk == k)
            assert len({now[i][0] for i in ids}) == 1, f"{k} is split into sub-columns"
            ys = [now[i][1] for i in ids]
            assert ys == [ys[0] + j * pitch for j in range(len(ys))], f"{k} is not packed in its order"
        xs = [now[ids[0]][0] for _, ids in out["columns"]]
        assert xs == sorted(xs) and len(set(xs)) == len(xs)
        assert min(p[1] for p in now.values()) == 44

    def test_the_same_graph_lays_out_the_same_whatever_its_order(self, tmp_path):
        nodes, links = generated()
        first = lay_out(tmp_path, nodes, links)["now"]
        import random
        rnd = random.Random(3)
        shuffled = dict(rnd.sample(list(nodes.items()), len(nodes)))
        again = lay_out(tmp_path, shuffled, rnd.sample(links, len(links)))["now"]
        assert again == first

    @pytest.mark.parametrize("graph", [rover, generated])
    @pytest.mark.parametrize("view", [(1100, 860), (1600, 860), (800, 860)])
    def test_links_are_shorter_than_the_previous_layouts(self, tmp_path, graph, view):
        out = lay_out(tmp_path, *graph(), view=view)
        assert out["length"] < out["before_length"], (out["length"], out["before_length"])
        assert out["straight"] <= out["before_straight"], (out["straight"], out["before_straight"])

    def test_the_ordering_passes_shorten_the_links(self, tmp_path):
        nodes, links = generated()
        unordered = lay_out(tmp_path, nodes, links, sweeps=0)["length"]
        assert lay_out(tmp_path, nodes, links)["length"] < 0.8 * unordered


# ---------- the page in a headless browser: which layout each view draws ----------
def chrome():
    """A Chromium or Chrome to run the page in, or None."""
    import glob
    import os
    for name in ("chromium", "chromium-browser", "google-chrome", "chrome"):
        if shutil.which(name):
            return shutil.which(name)
    found = sorted(glob.glob(os.path.expanduser("~/.cache/ms-playwright/chromium-*/chrome-linux*/chrome")))
    return found[-1] if found else None


CHROME = chrome()


@pytest.fixture(scope="module")
def rover_page(tmp_path_factory):
    """The rover's page, written once for the views' tests."""
    tmp = tmp_path_factory.mktemp("rover")
    nodes, links = rover()
    graph_nodes = [node(i, kind=k) for i, k in nodes.items()]
    verbs = ["satisfies", "satisfies", "satisfies", "requires", "obstructs", "defends"]    # rover()'s links, in order
    model, _, _ = built(tmp, graph_nodes, [edge(a, v, b) for (a, b), v in zip(links, verbs)], meta=dict(META, axes=[]))
    out = tmp / "page.html"
    out.write_text(page.render(model), encoding="utf-8")
    return out, nodes


@pytest.mark.skipif(CHROME is None, reason="no Chromium or Chrome: the page is not run")
class TestTheViews:
    def dom(self, path, hash_=""):
        r = subprocess.run([CHROME, "--headless=new", "--no-sandbox", "--disable-gpu", "--window-size=1400,900",
                            "--virtual-time-budget=3000", "--dump-dom", f"file://{path}{hash_}"],
                           capture_output=True, text=True, timeout=60)
        assert r.returncode == 0, r.stderr
        svg = re.search(r'<svg data-layout="(\w+)".*?</svg>', r.stdout, re.S)
        assert svg, "the view drew no layout"
        boxes = {m.group(2): (float(m.group(1).split(",")[0]), float(m.group(1).split(",")[1]))
                 for m in re.finditer(r'<g transform="translate\(([-\d.e]+,[-\d.e]+)\)" data-id="([^"]+)"', svg.group(0))}
        return svg.group(1), boxes

    def test_the_whole_map_without_a_selection(self, rover_page):
        path, nodes = rover_page
        layout, boxes = self.dom(path)
        assert layout == "map" and set(boxes) == set(nodes)

    def test_a_selection_draws_its_neighbourhood_alone_in_kind_columns(self, rover_page):
        path, nodes = rover_page
        layout, boxes = self.dom(path, "#sel=DEC-daylight")
        assert layout == "neighbourhood"
        assert set(boxes) == {"DEC-daylight", "REQ-01", "ASM-01"}         # one step out
        by_kind = {}
        for i, (x, y) in boxes.items():
            by_kind.setdefault(nodes[i], set()).add(x)
        assert all(len(xs) == 1 for xs in by_kind.values())              # a column per kind, left to right
        xs = [min(by_kind[k]) for k in KIND_ORDER if k in by_kind]
        assert xs == sorted(xs) and len(set(xs)) == len(xs) == 3

    def test_the_neighbourhood_off_draws_the_map_and_focus_its_own(self, rover_page):
        path, nodes = rover_page
        assert self.dom(path, "#sel=DEC-daylight&hood=0")[0] == "map"
        layout, boxes = self.dom(path, "#sel=REQ-01&view=focus")
        assert layout == "focus"
        # what it rests on to its left, what rests on it to its right: always side by side
        assert boxes["DEC-daylight"][0] < boxes["REQ-01"][0] < boxes["GOAL-01"][0]


def test_the_template_ships_with_the_package():
    """An installed package carries the template: without it in package-data, a wheel holds the module only and
    `specgraph page` cannot find its page."""
    data = tomllib.loads((GRAPH_DIR / "pyproject.toml").read_text(encoding="utf-8"))
    patterns = data["tool"]["setuptools"]["package-data"]["specgraph"]
    assert any(Path(page.TEMPLATE).match(p) for p in patterns), patterns
