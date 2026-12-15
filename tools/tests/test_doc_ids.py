"""Tests for doc-ids: drawing an ID, anchoring a section, resolving, the index, the checks (alone and inside
check-links, the ladder included), other projects, and moving a repository over."""

import contextlib
import io
import re

import check_frontmatter as cf
import check_links as cl
import doc_ids as di
from conftest import Repo, run_tool

A, B, C = "ID-a91c04e7f2", "ID-0b1c2d3e4f", "ID-55aa66bb77"
S = "SEC-3f9a1c04b2"


def doc(title="x", id_=None, body=""):
    idl = f"id: {id_}\n" if id_ else ""
    return (f"---\ntitle: {title}\n{idl}description: d\ntype: design\ncreated: 2026-03-01\n"
            f"updated: 2026-03-01T10:00:00+00:00\n---\n\n{body}")


def ids(repo, *args):
    """(exit code, stdout) of doc-ids through main()."""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = di.main(["--root", str(repo.root), *args])
    return code, buf.getvalue()


def links(repo, *args):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = cl.main(["--root", str(repo.root), *args])
    lines = buf.getvalue().splitlines()
    return code, [x[7:] for x in lines if x.startswith("error: ")], [x[9:] for x in lines if x.startswith("warning: ")]


def adopted(repo, files):
    """The files committed with an index written by the tool."""
    repo.write(files).stage()
    assert ids(repo, "index", "--create", "--stage")[0] == 0
    repo.commit()
    return repo


# --- drawing ---------------------------------------------------------------------------------------------------------

def test_a_drawn_id_has_the_form_and_a_file_gets_it_after_its_title(repo):
    repo.write({"docs/a.md": doc(), "docs/b.md": doc(id_=A)}).commit()
    code, out = ids(repo, "new")
    assert code == 0 and re.fullmatch(r"ID-[0-9a-f]{10}\n", out)
    code, out = ids(repo, "new", str(repo.root / "docs/a.md"), str(repo.root / "docs/b.md"))
    assert code == 0 and f"docs/b.md: has {A}, kept" in out
    token = re.search(r"docs/a.md: (ID-[0-9a-f]{10})", out).group(1)
    assert repo.read("docs/a.md").startswith(f"---\ntitle: x\nid: {token}\ndescription:")
    assert repo.read("docs/b.md") == doc(id_=A)


def test_a_draw_never_repeats_an_id_it_can_see(monkeypatch):
    hexes = iter(["a91c04e7f2", "a91c04e7f2", "0000000001"])
    monkeypatch.setattr(di.secrets, "token_hex", lambda n: next(hexes))
    assert di.draw("ID", {A}) == "ID-0000000001"


# --- the index -------------------------------------------------------------------------------------------------------

def test_the_index_lists_each_document_and_its_sections_and_is_stable(repo):
    adopted(repo, {"docs/b.md": doc("Bee | two", B, f"## <a id=\"{S.lower()}\"></a>Retry on timeout\n"),
                   "docs/a.md": doc("Ay", A), "docs/plain.md": doc("No id yet")})
    text = repo.read("ID.md")
    rows = [line for line in text.splitlines() if line.startswith("| <a")]
    assert rows == [
        f"| <a id=\"{A.lower()}\"></a>`{A}` | [docs/a.md](docs/a.md) | Ay |",
        f"| <a id=\"{B.lower()}\"></a>`{B}` | [docs/b.md](docs/b.md) | Bee \\| two |",
        f"| <a id=\"{S.lower()}\"></a>`{S}` | [docs/b.md § Retry on timeout](docs/b.md#{S.lower()}) | Retry on timeout |",
    ]
    code, out = ids(repo, "index")
    assert code == 0 and "ID.md: already current" in out and repo.read("ID.md") == text


def test_without_an_index_nothing_is_checked_or_written_until_one_is_created(repo):
    repo.write({"docs/a.md": doc(body="See ID-0123456789.\n")}).commit()
    assert links(repo)[0] == 0
    code, out = ids(repo, "index", "--stage")
    assert code == 0 and "IDs not adopted" in out and not (repo.root / "ID.md").exists()
    code, out = ids(repo, "index", "--create")
    assert code == 0 and "ID.md: written again" in out and "git add ID.md" in out


# --- the checks ------------------------------------------------------------------------------------------------------

def test_a_clean_adopted_tree_passes_links_by_id_and_bare_ids(repo):
    adopted(repo, {"docs/a.md": doc("A", A, f"## <a id=\"{S.lower()}\"></a>Retry\n\nSee [b](/ID.md#{B.lower()}).\n"),
                   "docs/b.md": doc("B", B, f"[retry](/ID.md#{S.lower()}), [a](../ID.md#{A.lower()}), "
                                            f"[retry by name](a.md#retry), and {A} in prose; `{S}` too.\n")})
    code, errors, warnings = links(repo)
    assert (code, errors, warnings) == (0, [], [])
    code, out = ids(repo, "check")
    assert code == 0 and "IDs: 5 cited" in out


def test_a_document_without_an_id_or_with_a_bad_one_is_an_error(repo):
    adopted(repo, {"docs/a.md": doc("A", A), "docs/b.md": doc("B", "ID-12"),
                   "AGENTS.md": "# no id here\n", "human-docs/n.md": "notes\n"})
    repo.write({"docs/new.md": doc("N")}).stage()
    assert ids(repo, "index", "--stage")[0] == 0
    code, errors, _ = links(repo)
    assert code == 1 and len(errors) == 2, errors
    assert any("docs/new.md: no `id:`" in e and "doc-ids new docs/new.md" in e for e in errors)
    assert any("docs/b.md" in e and "'ID-12'" in e for e in errors)


def test_a_duplicate_id_or_section_id_is_refused(repo):
    sec = f"## <a id=\"{S.lower()}\"></a>Here\n"
    adopted(repo, {"docs/a.md": doc("A", A, sec), "docs/b.md": doc("B", A, sec)})
    code, errors, _ = links(repo)
    assert code == 1 and len(errors) == 2, errors
    assert any(e.startswith(f"{A}: one ID in 2 places") for e in errors)
    assert any(e.startswith(f"{S}: one section ID in 2 places") for e in errors)


def test_a_stale_index_is_an_error(repo):
    adopted(repo, {"docs/a.md": doc("A", A)})
    repo.write({"docs/b.md": doc("B", B)}).commit()
    code, errors, _ = links(repo)
    assert code == 1
    assert errors == ["ID.md: not what the documents say now; write it again: doc-ids index"]


def test_an_id_cited_that_nothing_carries_is_an_error_and_in_the_archive_information(repo):
    adopted(repo, {"docs/a.md": doc("A", A, f"[gone](/ID.md#{B.lower()}) and {C}; [sec](/ID.md#sec-0000000000)\n"),
                   "archive/old.md": "---\narchived: 2026-03-01T10:00:00+00:00\n---\n\nCited ID-9999999999.\n"})
    code, errors, _ = links(repo)
    assert code == 1 and len(errors) == 3, errors
    assert any(f"cites {B}, and no document carries it" in e for e in errors)
    assert any(f"cites {C}" in e for e in errors)
    assert any("cites SEC-0000000000, and no section carries it" in e for e in errors)
    code, out, _ = run_tool("check_links", cwd=repo.root)
    assert "archived: archive/old.md:5: cites ID-9999999999" in out


def test_a_link_through_an_index_that_does_not_exist_is_dead(repo):
    # `ID.md#…` from docs/ (the leading slash forgotten) names docs/ID.md, which no repository holds.
    adopted(repo, {"docs/a.md": doc("A", A, f"[b](ID.md#{B.lower()}), [b again](sub/../ID.md#{B.lower()})\n"),
                   "docs/b.md": doc("B", B)})
    code, errors, _ = links(repo)
    assert code == 1 and len(errors) == 2, errors
    assert all("ID.md" in e for e in errors)


def test_an_id_inside_code_is_an_example(repo):
    adopted(repo, {"docs/a.md": doc("A", A, "```\nID-0123456789\n```\n<!-- ID-0123456789 -->\n")})
    assert links(repo)[0] == 0


# --- the ladder and the two-repository form --------------------------------------------------------------------------

def test_each_index_lists_its_repository_and_the_ladder_holds_for_ids(repo):
    pub = repo.nest("pub", {"docs/spec.md": doc("Spec", A, f"## <a id=\"{S.lower()}\"></a>Retry\n")})
    assert ids(pub, "index", "--create", "--stage")[0] == 0
    pub.commit("the index")
    repo.git("add", "-A")
    repo.write({"ai-docs/s.md": doc("Status", B, f"Rests on [retry](/ID.md#{S.lower()}).\n")}).stage()
    assert ids(repo, "index", "--create", "--stage")[0] == 0
    repo.commit()
    assert f"pub/docs/spec.md" in repo.read("ID.md") and "ai-docs/s.md" in repo.read("ID.md")
    assert "ai-docs" not in pub.read("ID.md")
    assert links(repo, "--public", "pub")[0] == 0
    # A public document citing a private one: the ladder refuses it, by a bare ID or through an index.
    pub.write({"docs/leak.md": doc("Leak", C, f"See {B} and [it](/ID.md#{B.lower()}).\n")}).stage()
    assert ids(pub, "index", "--stage")[0] == 0
    assert ids(repo, "index", "--stage")[0] == 0
    code, errors, _ = links(repo, "--public", "pub")
    assert code == 1 and len(errors) == 2, errors
    assert any("the ladder: a public file cites ID-0b1c2d3e4f, on the private side" in e for e in errors)
    assert any("through pub/ID.md, which cannot list it" in e for e in errors)


# --- section ---------------------------------------------------------------------------------------------------------

def test_a_section_gets_its_anchor_before_the_heading_and_keeps_the_heading_anchor(repo):
    adopted(repo, {"docs/a.md": doc("A", A, "## Retry on timeout\n\n## Back off\n"),
                   "docs/b.md": doc("B", B, "[old](a.md#retry-on-timeout)\n")})
    code, out = ids(repo, "section", A, "Retry on timeout")
    assert code == 0
    sec = re.match(r"(SEC-[0-9a-f]{10})\n", out).group(1)
    assert f"[Retry on timeout](/ID.md#{sec.lower()})" in out and "`updated:` stays" in out
    assert f"## <a id=\"{sec.lower()}\"></a>Retry on timeout\n" in repo.read("docs/a.md")
    assert sec in repo.read("ID.md")
    repo.write({"docs/b.md": doc("B", B, f"[old](a.md#retry-on-timeout) [new](/ID.md#{sec.lower()})\n")}).commit()
    assert links(repo)[0] == 0
    # Again: the same ID, never a second one.
    code, out = ids(repo, "section", A, "#retry-on-timeout")
    assert code == 0 and out.startswith(sec) and "already anchored" in out
    assert repo.read("docs/a.md").count("<a id=") == 1


def test_section_refuses_what_it_cannot_do(repo):
    adopted(repo, {"docs/a.md": doc("A", A, "## Twice\n\n## Twice\n"),
                   "archive/old.md": "---\narchived: 2026-03-01T10:00:00+00:00\nid: ID-0b1c2d3e4f\n---\n\n## H\n"})
    assert "no heading 'Nope'" in ids(repo, "section", A, "Nope")[1]
    code, out = ids(repo, "section", A, "Twice")
    assert code == 1 and "2 headings 'Twice'" in out and "by its anchor: #twice, #twice-1" in out
    # The second twin, named by its anchor, is the one anchored.
    code, out = ids(repo, "section", A, "#twice-1")
    assert code == 0, out
    assert re.search(r"## Twice\n\n## <a id=\"sec-[0-9a-f]{10}\"></a>Twice\n", repo.read("docs/a.md"))
    code, out = ids(repo, "section", B, "H")
    assert code == 1 and "cannot be edited" in out and "prose" in out
    assert ids(repo, "section", C, "H")[0] == 1


# --- where -----------------------------------------------------------------------------------------------------------

def test_where_resolves_an_id_a_section_and_a_link(repo):
    adopted(repo, {"docs/a.md": doc("A", A, f"## <a id=\"{S.lower()}\"></a>Retry\n")})
    assert ids(repo, "where", A) == (0, "docs/a.md\n")
    assert ids(repo, "where", f"/ID.md#{A.lower()}") == (0, "docs/a.md\n")
    code, out = ids(repo, "where", S)
    assert code == 0 and out == f"docs/a.md#{S.lower()}\tRetry\t(in {A})\n"
    assert ids(repo, "where", C) == (1, f"{C}: no document carries it\n")
    assert ids(repo, "where", "not-an-id")[0] == 2


# --- other projects --------------------------------------------------------------------------------------------------

def test_another_projects_id_resolves_through_the_config(repo, tmp_path):
    other = Repo(tmp_path / "other")
    other.write({"docs/x.md": doc("X", C)}).commit()
    url = "https://forge.example/o/other/blob/main/ID.md"
    adopted(repo, {"docs/a.md": doc("A", A, f"other:{C}, [x]({url}#{C.lower()}); gone: other:{B}, "
                                             f"[gone]({url}#{B.lower()}); unknown:{B} unchecked.\n"),
                   "id-projects.txt": f"# name, checkout, its index on the forge\nother ../other {url}\n"})
    code, errors, _ = links(repo)
    assert code == 1 and len(errors) == 2, errors
    assert all(f"cites {B} in the project other" in e for e in errors)
    code, out = ids(repo, "check")
    assert "1 of other projects unchecked" in out
    assert ids(repo, "where", f"other:{C}") == (0, f"{other.root / 'docs/x.md'}\n")


def test_a_project_whose_checkout_is_missing_is_unchecked(repo):
    adopted(repo, {"docs/a.md": doc("A", A, f"far:{B}\n"), "id-projects.txt": "far /nowhere/at/all\n"})
    code, out = ids(repo, "check")
    assert code == 0 and "1 of other projects unchecked" in out


# --- adopt -----------------------------------------------------------------------------------------------------------

def test_adopt_gives_ids_rewrites_links_and_leaves_what_it_cannot(repo):
    repo.write({
        "docs/spec.md": doc("Spec", body="## Retry on timeout\n\n<a id=\"pinned\"></a>\n"),
        "docs/README.md": doc("Docs"),
        "docs/notes.md": doc("Notes", body="[spec](spec.md), [retry](spec.md#retry-on-timeout), [dir](./), "
                                           "[top](/docs/spec.md), [pinned](spec.md#pinned), [old](../archive/o.md), "
                                           "[run](../run.sh), [self](#here), ![pic](spec.md)\n\n```\n[x](spec.md)\n```\n"
                                           "## Here\n"),
        "AGENTS.md": "Read [the spec](docs/spec.md).\n",
        "human-docs/n.md": "[spec](../docs/spec.md)\n",
        "archive/o.md": "---\narchived: 2026-03-01T10:00:00+00:00\n---\n\n[spec](../docs/spec.md)\n",
        "run.sh": "echo\n",
    }).commit()
    before = {p: repo.read(p) for p in ("docs/spec.md", "docs/notes.md", "AGENTS.md")}
    code, out = ids(repo, "adopt")
    assert code == 0 and "IDs to draw: 3" in out and "sections to anchor: 1" in out
    assert "links to rewrite: 5 in 2 file(s)" in out and "dry run: nothing changed" in out
    assert {p: repo.read(p) for p in before} == before and not (repo.root / "ID.md").exists()
    code, out = ids(repo, "adopt", "--apply")
    assert code == 0, out
    spec_id = re.search(r"^id: (ID-[0-9a-f]{10})$", repo.read("docs/spec.md"), re.M).group(1).lower()
    readme_id = re.search(r"^id: (ID-[0-9a-f]{10})$", repo.read("docs/README.md"), re.M).group(1).lower()
    sec = re.search(r"## <a id=\"(sec-[0-9a-f]{10})\"></a>Retry on timeout", repo.read("docs/spec.md")).group(1)
    notes = repo.read("docs/notes.md")
    assert (f"[spec](/ID.md#{spec_id}), [retry](/ID.md#{sec}), [dir](/ID.md#{readme_id}), [top](/ID.md#{spec_id}), "
            f"[pinned](spec.md#pinned), [old](../archive/o.md), [run](../run.sh), [self](#here), ![pic](spec.md)"
            in notes)
    assert "```\n[x](spec.md)\n```" in notes
    assert repo.read("AGENTS.md") == f"Read [the spec](/ID.md#{spec_id}).\n"
    assert repo.read("human-docs/n.md") == "[spec](../docs/spec.md)\n"
    assert "links left as they are: 2" in out and "no heading of docs/spec.md has the anchor #pinned" in out
    assert "archived, with no ID" in out
    # A file whose links were rewritten says something else, so its stamp moves; an ID or an anchor alone is no edit.
    assert "updated: 2026-03-01T10:00:00+00:00" in repo.read("docs/spec.md")
    assert "updated: 2026-03-01T10:00:00+00:00" not in notes
    repo.stage()
    assert links(repo)[0] == 0
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        assert cf.main(["--root", str(repo.root)]) == 0, buf.getvalue()
    code, out = ids(repo, "adopt")
    assert "IDs to draw: 0" in out and "links to rewrite: 0" in out


def test_adopt_writes_the_id_after_a_title_that_spans_lines(repo):
    folded = "---\ntitle: >\n  A long title\n  continued\ndescription: d\n---\n\nBody.\n"
    wrapped = "---\ntitle: A plain title\n  wrapped onto a second line\n---\n\nBody.\n"
    repo.write({"docs/folded.md": folded, "docs/wrapped.md": wrapped}).commit()
    assert ids(repo, "adopt", "--apply")[0] == 0
    assert re.fullmatch(r"---\ntitle: >\n  A long title\n  continued\nid: ID-[0-9a-f]{10}\ndescription: d\n---\n\n"
                        r"Body\.\n", repo.read("docs/folded.md")), repo.read("docs/folded.md")
    assert re.fullmatch(r"---\ntitle: A plain title\n  wrapped onto a second line\nid: ID-[0-9a-f]{10}\n---\n\n"
                        r"Body\.\n", repo.read("docs/wrapped.md")), repo.read("docs/wrapped.md")


def test_an_empty_id_is_filled_where_it_stands_never_doubled(repo):
    repo.write({"docs/a.md": "---\ntitle: A\nid:\ndescription: d\n---\n\nBody.\n",
                "docs/b.md": "---\ntitle: B\nid: \"\"\n---\n\nBody.\n"}).commit()
    assert ids(repo, "adopt", "--apply")[0] == 0
    assert re.fullmatch(r"---\ntitle: A\nid: ID-[0-9a-f]{10}\ndescription: d\n---\n\nBody\.\n", repo.read("docs/a.md"))
    repo.stage()
    assert links(repo)[0] == 0
    # doc-ids new on a blank `id:` fills it too.
    repo.write({"docs/c.md": "---\ntitle: C\nid:\n---\n\nBody.\n"}).stage()
    assert ids(repo, "new", str(repo.root / "docs/c.md"))[0] == 0
    assert re.fullmatch(r"---\ntitle: C\nid: ID-[0-9a-f]{10}\n---\n\nBody\.\n", repo.read("docs/c.md"))
    assert re.findall(r"^id:", repo.read("docs/b.md"), re.M) == ["id:"]


def test_adopt_numbers_setext_headings_as_forges_do(repo):
    # Forges number a setext heading with the ATX ones: `Retry` / `=====` is #retry, the `## Retry` after it #retry-1.
    repo.write({"docs/setext.md": doc("S", body="Retry\n=====\n\n## Retry\n\nOverview\n--------\n"),
                "docs/n.md": doc("N", body="[first](setext.md#retry), [second](setext.md#retry-1), "
                                           "[over](setext.md#overview)\n")}).commit()
    code, out = ids(repo, "adopt", "--apply")
    assert code == 0 and "links left as they are: 0" in out, out
    text = repo.read("docs/setext.md")
    first = re.search(r"^<a id=\"(sec-[0-9a-f]{10})\"></a>Retry\n=====$", text, re.M).group(1)
    second = re.search(r"^## <a id=\"(sec-[0-9a-f]{10})\"></a>Retry$", text, re.M).group(1)
    over = re.search(r"^<a id=\"(sec-[0-9a-f]{10})\"></a>Overview\n--------$", text, re.M).group(1)
    assert (f"[first](/ID.md#{first}), [second](/ID.md#{second}), [over](/ID.md#{over})"
            in repo.read("docs/n.md"))
    assert "| Overview |" in repo.read("ID.md")
    repo.stage()
    assert links(repo)[0] == 0


def test_section_anchors_a_setext_heading(repo):
    adopted(repo, {"docs/a.md": doc("A", A, "Back off\n--------\n")})
    code, out = ids(repo, "section", A, "Back off")
    assert code == 0, out
    assert re.search(r"^<a id=\"sec-[0-9a-f]{10}\"></a>Back off\n--------$", repo.read("docs/a.md"), re.M)


def test_adopt_keeps_a_byte_order_mark_and_one_frontmatter(repo):
    repo.write({"docs/bom.md": "\ufeff---\ntitle: Bom\ndescription: d\n---\n\nBody.\n",
                "docs/bare.md": "\ufeffNo block.\n"}).commit()
    assert ids(repo, "adopt", "--apply")[0] == 0
    assert re.fullmatch("\ufeff" + r"---\ntitle: Bom\nid: ID-[0-9a-f]{10}\ndescription: d\n---\n\nBody\.\n",
                        repo.read("docs/bom.md")), repo.read("docs/bom.md")
    assert re.fullmatch("\ufeff" + r"---\nid: ID-[0-9a-f]{10}\n---\n\nNo block\.\n", repo.read("docs/bare.md"))
    repo.stage()
    assert links(repo)[0] == 0
    # The ID is read through the mark, so doc-ids new keeps it rather than writing a second.
    code, out = ids(repo, "new", str(repo.root / "docs/bom.md"))
    assert code == 0 and "kept" in out


def test_adopt_stops_at_an_id_that_is_not_the_kits_and_names_every_such_file(repo):
    # Another tool's `id:` (a site generator's `id: intro`): adopt never overwrites it nor passes it over; it stops.
    intro, guide = "---\ntitle: Intro\nid: intro\n---\n\nBody.\n", "---\ntitle: G\nid: getting-started\n---\n\nG.\n"
    files = {"docs/intro.md": intro, "docs/guide.md": guide, "docs/n.md": doc("N", body="[intro](intro.md)\n")}
    repo.write(files).commit()
    for args in (("adopt",), ("adopt", "--apply")):
        code, out = ids(repo, *args)
        assert code == 1 and "refused: 2 documents with an `id:` that is not an ID of this kit" in out, out
        assert "docs/intro.md:3: `id:` 'intro'" in out and "docs/guide.md:3: `id:` 'getting-started'" in out, out
        assert "nothing was changed" in out and "run adopt again" in out and "keeps its links by path" in out
        assert {p: repo.read(p) for p in files} == files and not (repo.root / "ID.md").exists()


def test_new_refuses_an_archived_file_before_writing_any(repo):
    repo.write({"docs/a.md": doc("A"), "archive/x.md": "---\narchived: 2026-03-01T10:00:00+00:00\n---\n\nOld.\n"})
    repo.commit()
    code, out = ids(repo, "new", str(repo.root / "docs/a.md"), str(repo.root / "archive/x.md"))
    assert code == 1 and "archive/x.md is archived" in out
    assert repo.read("docs/a.md") == doc("A")


def test_the_shared_options_may_follow_the_verb(repo):
    # `doc-ids adopt --root DIR`, as the setup skill writes it, means what `doc-ids --root DIR adopt` does.
    repo.write({"docs/a.md": doc("A")}).commit()
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = di.main(["adopt", "--root", str(repo.root), "--exempt", "nothing/"])
    assert code == 0 and "IDs to draw: 1" in buf.getvalue() and "docs/a.md" in buf.getvalue()


def test_adopt_refuses_over_changes_not_staged(repo):
    repo.write({"docs/a.md": doc("A")}).commit()
    repo.write({"docs/a.md": doc("A", body="edited\n")})
    code, out = ids(repo, "adopt", "--apply")
    assert code == 1 and "changes not staged in docs/a.md" in out
    assert "id:" not in repo.read("docs/a.md")
