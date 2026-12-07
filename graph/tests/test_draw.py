"""`draw`: a neighbourhood as the chandelier, in Mermaid GitHub renders or in Graphviz's DOT, and a batch's change
marked on the graph after it. The Mermaid is read back by a strict parser of the lines `draw` writes, so a line it
cannot read fails; `mmdc` and `dot`, where installed, parse the output too."""
import re
import shutil
import subprocess

import pytest

from specgraph import cli
from helpers import call, edge, graph, node

# ---------- a strict reader of the Mermaid `draw` writes ----------
SHAPES = {"(((": ")))", "((": "))", "(": ")", "{{": "}}", "{": "}", "[/": ("/]", "\\]"), "[": "]"}
NODE = re.compile(r'^(n_\w+)(\(\(\(|\(\(|\(|\{\{|\{|\[/|\[)"([^"]*)"(\)\)\)|\)\)|\)|\}\}|\}|/\]|\\\]|\])$')
EDGE = re.compile(r'^(n_\w+) (==>|-->|-\.->|-\.-x|-\.-)\|"([^"]*)"\| (n_\w+)$')
LINKSTYLE = re.compile(r"^linkStyle (\d+) stroke:#[0-9a-f]{6},stroke-width:[0-9.]+px(,stroke-dasharray:[0-9 ]+)?$")
CLASSDEF = re.compile(r"^classDef (\w+) [a-z-]+:[^ ,]+(,[a-z-]+:[^,]+)*$")
CLASS = re.compile(r"^class (n_\w+(?:,n_\w+)*) (\w+)$")
STYLE = re.compile(r"^style (\w+) fill:#[0-9a-f]{6},stroke:#[0-9a-f]{6},color:#[0-9a-f]{6}$")
SUBGRAPH = re.compile(r'^subgraph (\w+)\["([^"]*)"\]$')


def parse_mermaid(out):
    """The diagram's nodes {ID: {key, shape, lines, band}}, edges [(from ID, arrow, words, to ID)], classes
    {class: {ID}}, the band titles, and the legend line under the fence. Fails on any line it cannot read."""
    m = re.fullmatch(r"```mermaid\n(.*?)\n```\n\n(.+)\n", out, re.S)
    assert m, f"not a fenced Mermaid block with one legend line under it:\n{out}"
    body, legend = m.group(1).split("\n"), m.group(2)
    assert "\n" not in legend
    assert body[0].startswith("%%{init: ") and body[0].endswith("}%%") and body[1] == "flowchart TB"
    nodes, key_id, edges, styles, classes, defs, bands, band = {}, {}, [], {}, {}, set(), {}, None
    for raw in body[2:]:
        line = raw.strip()
        assert not re.search(r"<(?!br/>)|click |href|javascript:", line), f"HTML or a handler: {line}"
        if m := SUBGRAPH.match(line):
            assert band is None, "a band inside a band"
            band = m.group(1)
            bands[band] = m.group(2)
        elif line == "end":
            assert band is not None
            band = None
        elif line == "direction TB":
            assert band is not None
        elif m := NODE.match(line):
            k, o, text, c = m.groups()
            assert c in (SHAPES[o] if isinstance(SHAPES[o], tuple) else (SHAPES[o],)), f"brackets do not pair: {line}"
            lines = text.split("<br/>")
            nid = lines[0].split(" · ")[0]
            assert k not in key_id and nid not in nodes, f"defined twice: {line}"
            key_id[k] = nid
            nodes[nid] = {"key": k, "shape": o + c, "lines": lines, "band": band}
        elif m := EDGE.match(line):
            a, arrow, words, b = m.groups()
            assert a in key_id and b in key_id, f"an edge to a node never defined: {line}"
            edges.append((key_id[a], arrow, words, key_id[b]))
        elif m := LINKSTYLE.match(line):
            styles[int(m.group(1))] = line
        elif m := CLASSDEF.match(line):
            defs.add(m.group(1))
        elif m := CLASS.match(line):
            assert m.group(2) in defs, f"a class used before its classDef: {line}"
            members = m.group(1).split(",")
            assert all(x in key_id for x in members)
            classes.setdefault(m.group(2), set()).update(key_id[x] for x in members)
        elif m := STYLE.match(line):
            assert m.group(1) in bands
        else:
            raise AssertionError(f"a line draw should not write: {line!r}")
    assert band is None, "a band left open"
    assert sorted(styles) == list(range(len(edges))), "one linkStyle per edge, by its index"
    return {"nodes": nodes, "edges": edges, "classes": classes, "bands": bands, "legend": legend, "styles": styles}


def parse_dot(out):
    """The DOT's node IDs and edges [(from, to, label)], after a check that braces and quotes balance."""
    assert out.startswith("digraph neighbourhood {") and out.rstrip().endswith("}")
    text = re.sub(r'"(?:[^"\\]|\\.)*"', '""', out)
    assert text.count("{") == text.count("}")
    nodes = re.findall(r'^\s*"([^"]+)" \[label=', out, re.M)
    edges = re.findall(r'^\s*"([^"]+)" -> "([^"]+)" \[label="([^"]*)"', out, re.M)
    assert all(a in nodes and b in nodes for a, b, _ in edges)
    return nodes, edges


# ---------- the rover: the README's example in the full profile, with an objective and a goal ----------
ROVER = """\
nodes:
  - {id: OBJ-01, kind: objective, statement: "The rover explores the crater and comes back with its samples.", where: "design.md §1"}
  - {id: GOAL-01, kind: goal, statement: "The rover survives the traverse to the crater floor.", where: "design.md §1"}
  - {id: REQ-01, kind: requirement, statement: "The rover never drives off a cliff.", where: "design.md §1"}
  - {id: ASM-01, kind: assumption, about: world, settleable: falsifiable, support: given, reviewed: 2026-10-01, watch: 365, statement: "In daylight the camera sees every cliff edge ahead.", where: "design.md §1"}
  - {id: DEC-daylight, kind: decision, statement: "The rover drives only in daylight.", where: "design.md §2"}
  - {id: DEC-blind-stop, kind: decision, statement: "When the camera's image degrades, the rover stops.", where: "design.md §2"}
  - {id: ATK-01, kind: threat, statement: "A dust storm blinds the camera.", where: "design.md §3"}
edges:
  - {from: GOAL-01, family: needs-one, to: OBJ-01}
  - {from: REQ-01, family: needs-one, to: GOAL-01}
  - {from: DEC-daylight, family: needs-one, to: REQ-01}
  - {from: DEC-daylight, family: needs-all, to: ASM-01}
  - {from: ATK-01, family: attacks, to: REQ-01}
  - {from: DEC-blind-stop, family: attacks, to: ATK-01}
"""
# a new threat on the requirement, a new decision defending it, resting on a new assumption
EDGE_BATCH = """\
name: loose sand at a cliff edge
ops:
  - {op: add_node, after: ASM-01, line: '{id: ASM-02, kind: assumption, about: world, settleable: falsifiable, support: given, reviewed: 2026-12-07, watch: 365, statement: "The orbital map marks every cliff edge.", where: "design.md §1"}'}
  - {op: add_node, after: DEC-blind-stop, line: '{id: DEC-edge-margin, kind: decision, statement: "Near a mapped edge the rover crawls.", where: "design.md §2"}'}
  - {op: add_node, after: ATK-01, line: '{id: ATK-02, kind: threat, statement: "Loose sand slides under the wheels.", where: "design.md §3"}'}
  - {op: add_edge, after_edge: [ATK-01, attacks, REQ-01], line: '{from: ATK-02, family: attacks, to: REQ-01}'}
  - {op: add_edge, after_edge: [DEC-blind-stop, attacks, ATK-01], line: '{from: DEC-edge-margin, family: attacks, to: ATK-02}'}
  - {op: add_edge, after_edge: [DEC-daylight, needs-all, ASM-01], line: '{from: DEC-edge-margin, family: needs-all, to: ASM-02}'}
"""
# a statement restated, a defence removed, a decision retired
EDIT_BATCH = """\
ops:
  - {op: set_statement, id: ASM-01, statement: "In daylight the camera sees most cliff edges ahead."}
  - {op: remove_edge, from: DEC-blind-stop, family: attacks, to: ATK-01}
  - {op: set_fields, id: DEC-daylight, fields: "status: retired, retired_by: DEC-blind-stop"}
"""


@pytest.fixture
def rover(tmp_path):
    meta = cli.profile_text("full").split("\nnodes: []")[0]
    p = tmp_path / "graph.yml"
    p.write_text(meta + "\n" + ROVER, encoding="utf-8")
    (tmp_path / "design.md").write_text("# Design\n\n## 1. Goals\n\n## 2. Choices\n\n## 3. Risks\n", encoding="utf-8")
    (tmp_path / "edge.yml").write_text(EDGE_BATCH, encoding="utf-8")
    (tmp_path / "edit.yml").write_text(EDIT_BATCH, encoding="utf-8")
    return tmp_path


def draw(d, *args):
    code, out = call(["draw", *args, "--graph", str(d / "graph.yml")])
    assert code == 0, out
    return out


MARKED = re.compile(r" · (NEW|CHANGED|RETIRED)$")


class TestChandelier:
    def test_bands_shapes_and_the_focus(self, rover):
        pic = parse_mermaid(draw(rover, "REQ-01", "--depth", "3"))
        n = pic["nodes"]
        assert set(n) == {"OBJ-01", "GOAL-01", "REQ-01", "ASM-01", "DEC-daylight", "DEC-blind-stop", "ATK-01"}
        assert {i: v["band"] for i, v in n.items()} == {
            "OBJ-01": "ends", "GOAL-01": "ends", "ASM-01": "footing", "DEC-daylight": "footing",
            "DEC-blind-stop": "footing", "REQ-01": None, "ATK-01": None}
        assert pic["bands"] == {"footing": "FOOTING", "ends": "ENDS"}     # no evidence drawn: no ceiling
        assert {i: v["shape"] for i, v in n.items()} == {
            "OBJ-01": "((()))", "GOAL-01": "(())", "REQ-01": "()", "ASM-01": "[//]", "DEC-daylight": "{}",
            "DEC-blind-stop": "{}", "ATK-01": "[/\\]"}
        assert pic["classes"]["focus"] == {"REQ-01"}
        assert pic["classes"]["decision"] == {"DEC-daylight", "DEC-blind-stop"}
        assert "change" not in pic["classes"] and "gone" not in pic["classes"]
        assert not any(MARKED.search(v["lines"][0]) for v in n.values())     # no batch, no marks

    def test_labels_are_short_and_carry_the_engines_outcome(self, rover):
        n = parse_mermaid(draw(rover, "REQ-01"))["nodes"]
        assert n["ASM-01"]["lines"] == ["ASM-01 · assumption, world", "In daylight the camera", "sees every cliff edge…",
                                        "✓ holds · given"]
        assert n["ATK-01"]["lines"][-1] == "◇ defended on credit"
        assert n["REQ-01"]["lines"][-1] == "✓ holds · argued"
        assert all(len(t) <= 26 for v in n.values() for t in v["lines"][1:-1])

    def test_links_in_truths_direction_by_family(self, rover):
        pic = parse_mermaid(draw(rover, "REQ-01", "--depth", "3"))
        e = {(a, b): (arrow, words) for a, arrow, words, b in pic["edges"]}
        assert e[("ASM-01", "DEC-daylight")] == ("==>", "premise of")     # needs all: from the premise, thick
        assert ("DEC-daylight", "ASM-01") not in e
        assert e[("DEC-daylight", "REQ-01")] == ("-->", "satisfies")       # needs one: plain
        assert e[("ATK-01", "REQ-01")] == ("-.-x", "obstructs")            # attacks: dotted, a cross
        assert e[("DEC-blind-stop", "ATK-01")] == ("-.-x", "defends")
        assert "stroke-width:3px" in pic["styles"][pic["edges"].index(("ASM-01", "==>", "premise of", "DEC-daylight"))]
        assert "thick: needs all" in pic["legend"] and "dashed" not in pic["legend"]   # only what is drawn

    def test_evidence_is_the_ceiling_and_a_link_that_would_point_up_is_drawn_as_stored(self):
        nodes = [node("EVD-01", ["all"]), node("ASM-01", ["all"]), node("REQ-01", ["all"]), node("DEC-a", ["all"]),
                 node("OPEN-01", ["all"])]
        edges = [edge("EVD-01", "requires", "ASM-01"), edge("EVD-01", "backs", "REQ-01"),
                 edge("DEC-a", "satisfies", "REQ-01"), edge("DEC-a", "requires", "REQ-01"),
                 edge("REQ-01", "awaits", "OPEN-01")]
        pic = parse_mermaid(graph(nodes, edges, "draw", "REQ-01"))
        assert pic["nodes"]["EVD-01"]["band"] == "ceiling" and pic["bands"]["ceiling"] == "EVIDENCE · THE CEILING"
        assert pic["nodes"]["OPEN-01"]["band"] is None and pic["nodes"]["OPEN-01"]["shape"] == "(())"
        got = {(a, arrow, words, b) for a, arrow, words, b in pic["edges"]}
        assert ("EVD-01", "==>", "requires", "ASM-01") in got     # the bridge: the ceiling stays on top
        assert ("EVD-01", "-.->", "backs", "REQ-01") in got        # bounds: dashed
        assert ("DEC-a", "==>", "requires", "REQ-01") in got       # a requirement as a decision's premise
        assert ("OPEN-01", "==>", "awaited by", "REQ-01") in got   # an open, beside what it holds up

    def test_text_that_would_break_the_syntax_is_escaped(self):
        nodes = [node("REQ-01", ["all"], statement='A "quoted" #1 <b>bold</b> claim'), node("DEC-a", ["all"])]
        out = graph(nodes, [edge("DEC-a", "satisfies", "REQ-01")], "draw", "REQ-01")
        pic = parse_mermaid(out)
        assert "#quot;quoted#quot;" in " ".join(pic["nodes"]["REQ-01"]["lines"])
        assert "<b>" not in out

    def test_bare_is_the_diagram_alone_with_its_legend_as_a_comment(self, rover):
        out = draw(rover, "REQ-01", "--bare")
        assert not out.startswith("```") and out.splitlines()[1] == "flowchart TB"
        assert out.rstrip().splitlines()[-1].startswith("%% legend: Top to bottom")


class TestDepthAndSeveralNodes:
    CHAIN = [edge("ARG-01", "requires", "ASM-01"), edge("ARG-01", "defends", "ATK-01"),
             edge("ATK-01", "obstructs", "REQ-01"), edge("DEC-x", "satisfies", "REQ-01")]
    NODES = [node(i, ["all"]) for i in ("ARG-01", "ASM-01", "ATK-01", "REQ-01", "DEC-x")]

    @pytest.mark.parametrize("depth, ids", [
        ("0", {"ARG-01"}), ("1", {"ARG-01", "ASM-01", "ATK-01"}), ("2", {"ARG-01", "ASM-01", "ATK-01", "REQ-01"}),
        ("3", {"ARG-01", "ASM-01", "ATK-01", "REQ-01", "DEC-x"})])
    def test_the_depth_is_respected_in_both_syntaxes(self, depth, ids):
        assert set(parse_mermaid(graph(self.NODES, self.CHAIN, "draw", "ARG-01", "--depth", depth))["nodes"]) == ids
        nodes, edges = parse_dot(graph(self.NODES, self.CHAIN, "draw", "ARG-01", "--dot", "--depth", depth))
        assert set(nodes) == ids
        assert {(a, b) for a, b, _ in edges} == {(e["from"], e["to"]) if e["family"] != "needs-all" else
                                                 (e["to"], e["from"]) for e in self.CHAIN
                                                 if e["from"] in ids and e["to"] in ids}

    def test_several_nodes_draw_the_union_each_in_focus(self):
        pic = parse_mermaid(graph(self.NODES, self.CHAIN, "draw", "ASM-01", "DEC-x", "--depth", "1"))
        assert set(pic["nodes"]) == {"ASM-01", "ARG-01", "DEC-x", "REQ-01"}
        assert pic["classes"]["focus"] == {"ASM-01", "DEC-x"}

    def test_a_link_to_a_node_not_in_the_file_is_left_out(self):
        out = graph(self.NODES, self.CHAIN + [edge("DEC-x", "satisfies", "REQ-99")], "draw", "DEC-x")
        pic = parse_mermaid(out)
        assert "REQ-99" not in out and "REQ-01" in pic["nodes"]

    def test_an_unknown_node_is_refused(self):
        assert "not in the graph: NOPE" in graph(self.NODES, self.CHAIN, "draw", "ARG-01", "NOPE")


class TestChangeMarked:
    def test_a_batch_marks_exactly_what_it_adds(self, rover):
        before = (rover / "graph.yml").read_text()
        pic = parse_mermaid(draw(rover, "REQ-01", "--depth", "3", "--batch", str(rover / "edge.yml")))
        assert (rover / "graph.yml").read_text() == before            # the graph file is not touched
        n = pic["nodes"]
        marked = {i: MARKED.search(v["lines"][0]).group(1) for i, v in n.items() if MARKED.search(v["lines"][0])}
        assert marked == {"ASM-02": "NEW", "DEC-edge-margin": "NEW", "ATK-02": "NEW"}
        assert pic["classes"]["change"] == set(marked)
        new = {(a, b) for a, _, words, b in pic["edges"] if words.startswith("NEW · ")}
        assert new == {("ATK-02", "REQ-01"), ("DEC-edge-margin", "ATK-02"), ("ASM-02", "DEC-edge-margin")}
        for i, (a, _, words, b) in enumerate(pic["edges"]):
            assert ("#e8590c" in pic["styles"][i]) == ((a, b) in new)
        # reach's leg for the new threat: the requirement's other satisfier, a grey note, never a link drawn as one
        notes = [(a, arrow, b) for a, arrow, words, b in pic["edges"] if words == "reach: consider"]
        assert notes == [("DEC-daylight", "-.-", "ATK-02")]
        assert "#9a9ca2" in pic["styles"][[w for _, _, w, _ in pic["edges"]].index("reach: consider")]
        assert "orange: added or changed by the batch" in pic["legend"] and "reach" in pic["legend"]
        assert n["ATK-02"]["lines"][-1] == "◇ defended on credit"

    def test_a_batch_marks_what_it_changes_removes_and_retires(self, rover):
        pic = parse_mermaid(draw(rover, "REQ-01", "--depth", "3", "--batch", str(rover / "edit.yml")))
        n = pic["nodes"]
        marked = {i: MARKED.search(v["lines"][0]).group(1) for i, v in n.items() if MARKED.search(v["lines"][0])}
        assert marked == {"ASM-01": "CHANGED", "DEC-daylight": "RETIRED"}
        assert pic["classes"]["change"] == {"ASM-01"} and pic["classes"]["gone"] == {"DEC-daylight"}
        assert n["DEC-daylight"]["lines"][-1] == "retired"
        assert "sees most cliff" in " ".join(n["ASM-01"]["lines"])     # the statement after the batch
        removed = [(a, b) for a, _, words, b in pic["edges"] if words.startswith("removed · ")]
        assert removed == [("DEC-blind-stop", "ATK-01")]
        assert not any(w.startswith("NEW · ") for _, _, w, _ in pic["edges"])
        # what moved, without a mark of its own: the outcome says what it was
        assert n["REQ-01"]["lines"][-1] == "? not argued yet (was holds)"
        assert n["ATK-01"]["lines"][-1] == "! undefended (was defended on credit)"
        assert "grey: retired, or removed by the batch" in pic["legend"]
        assert "defended on credit:" not in pic["legend"]     # only a former outcome says it now
        # a link to the retired decision is set aside, as the engine reads it: grey, its words unmarked
        for i, (a, _, words, b) in enumerate(pic["edges"]):
            assert ("#9a9ca2" in pic["styles"][i]) == ("DEC-daylight" in (a, b) or words.startswith("removed · "))

    def test_the_dot_carries_the_same_marks(self, rover):
        out = draw(rover, "REQ-01", "--dot", "--batch", str(rover / "edge.yml"))
        nodes, edges = parse_dot(out)
        assert "ATK-02" in nodes and ("DEC-daylight", "ATK-02", "reach: consider") in edges
        orange = set(re.findall(r'^\s*"([^"]+)" \[label=[^\n]*color="#e8590c"', out, re.M))
        assert orange == {"ATK-02", "DEC-edge-margin"}
        assert "cluster_footing" in out and 'label="Top to bottom' in out

    def test_batch_errors_are_reported_not_raised(self, rover):
        (rover / "bad.yml").write_text("ops:\n  - {op: remove_edge, from: X, family: needs-all, to: Y}\n")
        code, out = call(["draw", "REQ-01", "--graph", str(rover / "graph.yml"), "--batch", str(rover / "bad.yml")])
        assert code == 1 and "0 matching lines" in out and "Traceback" not in out
        code, out = call(["draw", "REQ-01", "--graph", str(rover / "graph.yml"), "--batch", str(rover / "edge.yml"),
                          "--as-of", "HEAD"])
        assert code == 2 and "does not combine with --as-of" in out


# ---------- the real parsers, where installed (never installed by the tests) ----------
@pytest.mark.skipif(shutil.which("dot") is None, reason="Graphviz's dot is not installed: the DOT is checked by "
                    "structure only")
def test_dot_parses_the_dot(rover):
    out = draw(rover, "REQ-01", "--dot", "--batch", str(rover / "edge.yml"))
    subprocess.run(["dot", "-Tsvg"], input=out, text=True, check=True, capture_output=True)


@pytest.mark.skipif(shutil.which("mmdc") is None, reason="mermaid-cli's mmdc is not installed: the Mermaid is "
                    "checked by structure only")
def test_mmdc_parses_the_mermaid(rover, tmp_path):
    (tmp_path / "in.mmd").write_text(draw(rover, "REQ-01", "--bare", "--batch", str(rover / "edge.yml")))
    subprocess.run(["mmdc", "-i", str(tmp_path / "in.mmd"), "-o", str(tmp_path / "out.svg")], check=True,
                   capture_output=True)
