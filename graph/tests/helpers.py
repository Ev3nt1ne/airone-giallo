"""Fixtures shared by the tests: a full-profile meta read with two neutral axes, and small graph files written to a
temporary folder and run through the command line in-process."""
import contextlib
import io
import re
import tempfile
from pathlib import Path

import yaml

from specgraph import cli

AXES = [{"name": "zone", "values": ["Z1", "Z2", "Z3"], "interfaces": True},
        {"name": "stage", "values": ["DEV", "BETA", "PROD", "SCALE"], "ordered": True}]
FULL = yaml.safe_load(cli.profile_text("full"))["meta"]
LITE = yaml.safe_load(cli.profile_text("lite"))["meta"]
META = dict(FULL, axes=AXES, orphan_exempt=["open"], prefixes=FULL["prefixes"] + ["EXP", "ARG"])
FIXTURES = Path(__file__).resolve().parent / "fixtures"

# The fixtures' default kind and attributes by ID prefix: a convenience of these tests only. The lint never reads a
# prefix; tests that say so give the kind explicitly. EXP is an assumption about an agent, ASM one about the world
# taken as given, ARG one about the world argued from its premises.
DEFAULT_KIND = {
    "OBJ": ("objective", {}), "GOAL": ("goal", {}), "REQ": ("requirement", {}),
    "EXP": ("assumption", {"about": "agent", "settleable": "falsifiable", "support": "satisfier"}),
    "ASM": ("assumption", {"about": "world", "settleable": "falsifiable", "support": "given"}),
    "ARG": ("assumption", {"about": "world", "settleable": "falsifiable", "support": "premises"}),
    "DEC": ("decision", {}), "ATK": ("threat", {}),
    "EVD": ("evidence", {"source": "run", "stand_in": "the test bench"}),
    "OPEN": ("open", {"missing": "argument"}),
}

# a test writes a link by the verb it reads as; the file stores its family
FAMILY = {"requires": "needs-all", "awaits": "needs-all", "satisfies": "needs-one", "backs": "bounds",
          "obstructs": "attacks", "contradicts": "attacks", "defends": "attacks", "mitigates": "attacks"}

SPEC = ("# Spec\n\n## 1. One\n\nATK-01 and #7 are named here.\n\n### 1.2 Two\n\n## 7. Choices\n\n"
        "1. **First problem.** text\n2. **Second.** text\n\n## 8. Runs\n\n**8.3 On one machine.** text\n")
WARNING_CODES = ("L-6", "L-8", "L-9", "W5", "W7", "W10", "W11", "W12", "W15", "W16", "stale", "unchecked",
                 "unrecorded")


def write(meta, nodes, edges, d):
    """The graph file, and beside it the one document the fixtures' `where` values point at."""
    p = Path(d) / "graph.yml"
    p.write_text(yaml.safe_dump({"meta": meta, "nodes": nodes, "edges": edges}, sort_keys=False))
    (Path(d) / "spec.md").write_text(SPEC)
    return p


def call_streams(argv):
    """Run the command line in-process: (exit code, stdout, stderr), kept apart."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = cli.main(argv)
        except SystemExit as ex:
            code = ex.code
    return code, out.getvalue(), err.getvalue()


def call(argv):
    """Run the command line in-process: (exit code, stdout + stderr)."""
    code, out, err = call_streams(argv)
    return code, out + err


def lint_with_lists(p, extra):
    """The lint, followed by the `--list` of every warning whose count line it printed (what a reader would ask)."""
    code, out = call(["lint", "--graph", str(p), *extra])
    if "--list" in extra:
        return code, out
    dated = [x for i, x in enumerate(extra) if x in ("--today", "--root") or (i and extra[i - 1] in ("--today",
                                                                                                    "--root"))]
    for c in WARNING_CODES:
        if re.search(rf"--list {re.escape(c)}\b", out):
            out += "\n" + call(["lint", "--graph", str(p), "--list", c, *dated])[1]
    return code, out


def run(nodes, edges, *extra, base=None, **meta_over):
    """The lint on a throwaway graph, each warning listed."""
    meta = dict(base or META, orphan_ok={})
    meta.update(meta_over)
    with tempfile.TemporaryDirectory() as d:
        p = write(meta, nodes, edges, d)
        return lint_with_lists(p, list(extra))


def graph(nodes, edges, *args, base=None, **meta_over):
    """A read-side command on a throwaway graph."""
    meta = dict(base or META, orphan_ok={})
    meta.update(meta_over)
    with tempfile.TemporaryDirectory() as d:
        p = write(meta, nodes, edges, d)
        return call([*args, "--graph", str(p)])[1]


def node(nid, domain=None, **kw):
    prefix = nid.split("-")[0]
    n = {"id": nid, "statement": f"statement of {nid}", "where": "spec.md §1"}
    kind, attrs = DEFAULT_KIND[prefix]
    n["kind"] = kw.pop("kind", kind)
    if n["kind"] == kind:
        n.update(attrs)
    if domain is not None:
        n["domain"] = domain
    if n.get("support") == "given" or kw.get("support") == "given":
        n.update(reviewed="2024-01-10", watch=365)
    n.update(kw)
    return {k: v for k, v in n.items() if v is not None}


def edge(a, t, b, **kw):
    """A link, written by the verb it reads as (or by its family, which is kept)."""
    e = {"from": a, "family": FAMILY.get(t, t), "to": b}
    e.update(kw)
    return e


def report(out):
    """A cascade report alone, without the lint's own lines after it."""
    return out.split("cascade:")[1].split("\n\n")[0]


def section(out, title):
    """The lines of one part of a cascade report: "fail there", "are not argued yet there", "still hold", "flagged",
    "come to hold" or "did not hold"."""
    lines = report(out).splitlines()
    heads = [i for i, line in enumerate(lines) if "node(s)" in line] + [len(lines)]
    for a, b in zip(heads, heads[1:]):
        if title in lines[a]:
            return "\n".join(lines[a + 1:b])
    return ""


# ---------- crossings measured on a drawing's own curves, to check the count a layout gives ----------
def path_points(d, steps=24):
    """A path's points along its M, L and C commands (absolute), each curve sampled."""
    toks = re.findall(r"[MLC]|-?[\d.]+(?:e-?\d+)?", d)
    pts, i, cmd = [], 0, None
    while i < len(toks):
        if toks[i] in "MLC":
            cmd, i = toks[i], i + 1
            continue
        if cmd in "ML":
            pts.append((float(toks[i]), float(toks[i + 1])))
            i += 2
        else:
            (x0, y0), c = pts[-1], [float(t) for t in toks[i:i + 6]]
            for s in range(1, steps + 1):
                t = s / steps
                b = ((1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t * t, t ** 3)
                pts.append((b[0] * x0 + b[1] * c[0] + b[2] * c[2] + b[3] * c[4],
                            b[0] * y0 + b[1] * c[1] + b[2] * c[3] + b[3] * c[5]))
            i += 6
    return pts


def drawn_crossings(paths):
    """Where drawn links cross, measured on their sampled curves (`paths`: each one's d): a pair counts once for each
    point where they cross away from both their ends. Two curves that only touch on a point both are sampled at count
    as crossing there; the drawings measured here never touch that way (two pieces meet at most once, and cross)."""
    import itertools
    import math

    def hit(p, q, r, s):
        d = (q[0] - p[0]) * (s[1] - r[1]) - (q[1] - p[1]) * (s[0] - r[0])
        if abs(d) < 1e-12:
            return None
        t = ((r[0] - p[0]) * (s[1] - r[1]) - (r[1] - p[1]) * (s[0] - r[0])) / d
        u = ((r[0] - p[0]) * (q[1] - p[1]) - (r[1] - p[1]) * (q[0] - p[0])) / d
        # half-open, so a crossing on a point both curves are sampled at is found once, not lost between two segments
        return (p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])) if 0 <= t < 1 and 0 <= u < 1 else None

    polys = [path_points(d) for d in paths]
    total = 0
    for a, b in itertools.combinations(polys, 2):
        ends = (a[0], a[-1], b[0], b[-1])
        found = []
        for p, q in zip(a, a[1:]):
            for r, s in zip(b, b[1:]):
                x = hit(p, q, r, s)
                if x and all(math.dist(x, e) > 3 for e in ends) and all(math.dist(x, f) > 3 for f in found):
                    found.append(x)
        total += len(found)
    return total
