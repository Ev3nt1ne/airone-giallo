"""The two shipped profiles: `init` writes them; an empty one lints clean; lite leaves out rows of the full profile
and adds none (a lite graph grows into a full one without migration); and the README's version 1 example, converted
under each profile's meta, lints with no error and computes what version 1 computed."""
import tempfile
from pathlib import Path

import yaml

from specgraph import cli
from specgraph.schema import FAMILIES, KINDS
from helpers import FIXTURES, call


def test_init_writes_each_profile_and_it_lints_clean(tmp_path):
    for profile in ("lite", "full"):
        p = tmp_path / f"{profile}.yml"
        code, out = call(["init", "--profile", profile, "--graph", str(p)])
        assert code == 0 and p.exists()
        meta = yaml.safe_load(p.read_text())["meta"]
        assert meta["profile"] == profile and meta["version"] == 2
        code, out = call(["lint", "--graph", str(p)])
        assert code == 0 and "0 error(s), 0 warning(s)" in out, out


def test_init_never_overwrites(tmp_path):
    p = tmp_path / "graph.yml"
    p.write_text("keep me")
    code, out = call(["init", "--graph", str(p)])
    assert code == 1 and p.read_text() == "keep me"


def test_the_lite_profile_leaves_out_rows_and_adds_none():
    lite = yaml.safe_load(cli.profile_text("lite"))["meta"]
    full = yaml.safe_load(cli.profile_text("full"))["meta"]
    assert set(full["kinds"]) == set(KINDS) and set(full["families"]) == set(FAMILIES)
    assert set(lite["kinds"]) <= set(full["kinds"])
    assert set(lite["prefixes"]) <= set(full["prefixes"])
    for family, rows in lite["families"].items():
        for row in rows:
            assert row in full["families"][family], (family, row)


def readme_v1(d, profile):
    """The README's version 1 example (frozen in the fixtures), under a version 1 profile's meta, in folder d."""
    meta1 = yaml.safe_load((FIXTURES / f"v1_profile_{profile}.yml").read_text())["meta"]
    text = "meta: " + yaml.safe_dump(meta1, default_flow_style=True, width=10**6)
    text += (FIXTURES / "readme_v1" / "nodes_edges.yml").read_text()
    p = Path(d) / "graph.yml"
    p.write_text(text)
    (Path(d) / "design.md").write_text((FIXTURES / "readme_v1" / "design.md").read_text())
    return p


def test_the_readme_example_converts_and_lints_with_no_error_in_lite_and_full():
    for profile in ("lite", "full"):
        with tempfile.TemporaryDirectory() as d:
            p = readme_v1(d, profile)
            code, out = call(["convert", "--graph", str(p)])
            assert code == 0, out
            v2 = Path(d) / "graph.v2.yml"
            assert yaml.safe_load(v2.read_text())["meta"]["profile"] == profile
            call(["lint", "--graph", str(v2), "--fix"])
            code, out = call(["lint", "--graph", str(v2), "--today", "2026-11-01"])
            assert code == 0 and "0 error(s)" in out, (profile, out)
            # the outcomes version 1 computed: everything holds, the storm defended (on credit: a chosen decision)
            assert "0 assertion(s) fail somewhere (0 contradicted by evidence), 0 more not argued yet somewhere; " \
                   "0 threat(s) undefended somewhere, 1 more defended on credit somewhere" in out
            # what version 1 never stated is asked lightly: the assumption's settleable, the stop without a premise
            assert "WARN  W10 1" in out and "WARN  W12 1" in out
            code, out = call(["lint", "--graph", str(v2), "--what-if", "ASM-01", "--today", "2026-11-01"])
            assert "UNSATISFIED — every satisfier lost (DEC-daylight)" in out, out
