"""W11: a node's `where` names a document under the graph file's folder, and every section and ID it cites is there;
what counts as an ID and which files a folder reads are the graph file's data, not the lint's."""
import tempfile
from pathlib import Path

from helpers import META, call, edge, node, run, write


class TestWhere:
    def test_a_resolving_where_is_silent(self):
        code, out = run([node("ATK-01", ["all"], where="spec.md §1 ATK-01"),
                         node("DEC-a", ["all"], where="spec.md §1.2/§7; spec.md #7")],
                        [edge("DEC-a", "defends", "ATK-01")])
        assert "W11" not in out

    def test_a_missing_document_is_an_error(self):
        code, out = run([node("ATK-01", ["all"], where="missing.md §1")], [])
        assert "W11 ATK-01: `where` names a document that does not resolve: missing.md" in out
        assert code == 1

    def test_a_missing_section_is_an_error(self):
        code, out = run([node("ATK-01", ["all"], where="spec.md §1.3")], [])
        assert "W11 ATK-01: `where` cites a section no heading starts with: §1.3" in out
        assert code == 1
        code, out = run([node("ATK-01", ["all"], where="spec.md §1.2")], [])
        assert "W11" not in out

    def test_a_missing_id_is_an_error_and_prose_is_not_read(self):
        code, out = run([node("ATK-01", ["all"], where="spec.md §1 ATK-02 (the second threat)")], [])
        assert "W11 ATK-01: `where` cites an ID the document does not contain: ATK-02" in out
        assert out.count("W11") == 1      # the prose words are not looked up
        assert code == 1
        code, out = run([node("ATK-01", ["all"], where="spec.md §1.2/ATK-01")], [])
        assert "W11" not in out           # an ID after the slash is an ID, not a section

    def test_a_bold_lead_and_a_numbered_item_are_sections(self):
        code, out = run([node("ATK-01", ["all"], where="spec.md §8.3; spec.md §7.2")], [])
        assert "W11" not in out
        code, out = run([node("ATK-01", ["all"], where="spec.md §8.4")], [])
        assert "W11 ATK-01: `where` cites a section no heading starts with: §8.4" in out
        code, out = run([node("ATK-01", ["all"], where="spec.md §7.3")], [])
        assert "W11 ATK-01: `where` cites a section no heading starts with: §7.3" in out
        code, out = run([node("ATK-01", ["all"], where="spec.md §1.1")], [])   # an item counts under its own heading
        assert "§1.1" in out

    def test_no_document_named_is_a_warning(self):
        code, out = run([node("ATK-01", ["all"], where="implicit")], [])
        assert "WARN  W11 1 node(s) whose `where` names no document" in out
        assert "W11 ATK-01: `where` names no document" not in out.split("(--list W11)")[0]
        assert "ATK-01: `where` names no document: 'implicit'" in out       # the list, on request
        assert code == 0

    def test_an_alias_a_folder_and_a_prefix_resolve(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "docs").mkdir()
            (root / "docs" / "design.md").write_text("# A\n\n## 4. Four\n\n### 4.11 Eleven\n")
            (root / "notes" / "parts").mkdir(parents=True)
            (root / "notes" / "parts" / "part-10-testing.md").write_text("# P\n\n### 10.A — Catalog\n")
            (root / "notes" / "parts" / "part-00").mkdir()
            (root / "notes" / "parts" / "part-00" / "README.md").write_text("# R\n\nREQ-08 sizes\n")
            (root / "notes" / "parts" / "part-03").mkdir()
            (root / "notes" / "parts" / "part-03" / "n3-m.md").write_text("# M\n\n## 1. One\n")
            (root / "notes" / "parts" / "part-03" / "n3-m" / "log").mkdir(parents=True)
            (root / "notes" / "parts" / "part-03" / "n3-m" / "log" / "22.md").write_text("## 22. B\n")
            nodes = [node("ATK-01", ["all"], where="design.md §4.11/§4"),
                     node("ATK-02", ["all"], where="notes/parts/part-10 §10.A"),
                     node("ATK-03", ["all"], where="notes/parts/part-00 REQ-08"),
                     node("ATK-04", ["all"], where="notes/parts/part-03/n3-m §22")]
            forms = dict(META["where_forms"], folder_files=["README.md", "log/*.md"])
            meta = dict(META, orphan_ok={}, where_aliases={"design.md": "docs/design.md"}, where_forms=forms)
            p = write(meta, nodes, [], d)
            code, out = call(["lint", "--graph", str(p)])
            assert "W11" not in out
            # a copy of the graph file elsewhere resolves under --root, as the batch tool's copies do
            with tempfile.TemporaryDirectory() as d2:
                p2 = write(meta, nodes, [], d2)
                assert "W11 ATK-02" in call(["lint", "--graph", str(p2)])[1]
                assert "W11" not in call(["lint", "--graph", str(p2), "--root", str(root)])[1]
            # the alias is read from meta: without it, design.md does not resolve
            p = write(dict(META, orphan_ok={}, where_aliases={}), nodes[:1], [], d)
            code, out = call(["lint", "--graph", str(p)])
            assert "W11 ATK-01: `where` names a document that does not resolve: design.md" in out


class TestWhereFormsFromMeta:
    def test_the_id_form_is_read_from_meta(self):
        nodes = [node("ATK-01", ["all"], where="spec.md §1 #12")]
        code, out = run(nodes, [])
        assert "W11" not in out                                # by default '#12' is prose
        forms = dict(META["where_forms"], id=r"^#[0-9]+$")
        code, out = run(nodes, [], where_forms=forms)
        assert "W11 ATK-01: `where` cites an ID the document does not contain: #12" in out
        code, out = run([node("ATK-01", ["all"], where="spec.md §1 #7")], [], where_forms=forms)
        assert "W11" not in out

    def test_the_files_a_folder_reads_are_read_from_meta(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "notes" / "log").mkdir(parents=True)
            (Path(d) / "notes" / "README.md").write_text("# Notes\n\n## 1. One\n")
            (Path(d) / "notes" / "log" / "5.md").write_text("## 5. Five\n")
            nodes = [node("ATK-01", ["all"], where="notes/ §5")]
            p = write(dict(META, orphan_ok={}), nodes, [], d)
            assert "W11 ATK-01: `where` cites a section no heading starts with: §5" in call(["lint", "--graph", str(p)])[1]
            forms = dict(META["where_forms"], folder_files=["README.md", "log/*.md"])
            p = write(dict(META, orphan_ok={}, where_forms=forms), nodes, [], d)
            assert "W11" not in call(["lint", "--graph", str(p)])[1]
