"""The command line. Its name is set in one place, pyproject.toml's [project.scripts]; the code reads it from argv."""
import argparse
import datetime
import os
import sys
import tempfile
from importlib import resources
from pathlib import Path

import yaml

from . import batch, history, page, view
from .convert import ConvertError, convert_file
from .engine import read_as_logic
from .graph_file import fix_fingerprints, load, read_graph_file
from .lint import list_lines, report_cascade, run_lint, summary_lines, what_if_lines, where_root

PROFILES = ("lite", "full")
READ_SIDE = ("near", "show", "why", "at", "draw", "reach")


def prog_name():
    name = os.path.basename(sys.argv[0] or "")
    return "python -m specgraph" if name in ("", "__main__.py", "-c") else name


def _graph_arg(p):
    p.add_argument("--graph", metavar="PATH", default="graph.yml",
                   help="the graph file (default: graph.yml in the current folder)")


def _as_of_arg(p):
    p.add_argument("--as-of", metavar="COMMIT|YYYY-MM-DD",
                   help="read the graph file as it was at a commit, or at the last commit on or before a date")


def date_arg(text):
    """A strict date: YYYY-MM-DD and a real calendar day."""
    try:
        if not history.DATE_RE.match(text):
            raise ValueError
        return datetime.date.fromisoformat(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a date YYYY-MM-DD: {text!r}")


def parser():
    ap = argparse.ArgumentParser(prog=prog_name(), description="A specification graph whose truth is computed "
                                 "place by place: the lint, the read side, the batch tool.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("init", help="write an empty graph file with its meta")
    p.add_argument("--profile", choices=PROFILES, default="lite")
    _graph_arg(p)

    p = sub.add_parser("lint", help="check the graph; with --what-if, simulate a change")
    _graph_arg(p)
    p.add_argument("--fix", action="store_true", help="write fingerprints back into the graph file")
    p.add_argument("--what-if", metavar="ID|PLACE", help="simulate revising a node, or what we believe about a place")
    p.add_argument("--list", metavar="CODE", help="name the nodes behind one warning's count line (W12, stale, …)")
    p.add_argument("--today", metavar="YYYY-MM-DD", type=date_arg,
                   help="the date watches are measured to (default: today)")
    p.add_argument("--root", metavar="DIR", help="the folder `where` resolves under (default: the graph file's)")

    p = sub.add_parser("convert", help="convert a version 1 graph file to version 2 and report what changed")
    _graph_arg(p)
    p.add_argument("--out", metavar="PATH", help="where to write version 2 (default: beside it, NAME.v2.yml)")
    p.add_argument("--in-place", action="store_true", help="overwrite the graph file (its version 1 stays in git)")

    p = sub.add_parser("near", help="nodes whose id, statement or `where` holds every word")
    p.add_argument("words", nargs="+")
    p.add_argument("--at", metavar="PLACE", help="only nodes whose domain covers PLACE")
    p = sub.add_parser("show", help="those nodes, with what the engine computes and their links")
    p.add_argument("ids", nargs="+")
    p = sub.add_parser("why", help="what a node serves, requires, awaits, and why it holds or not")
    p.add_argument("id")
    p = sub.add_parser("at", help="the nodes placed on a place, grouped by what holds there")
    p.add_argument("place")
    p = sub.add_parser("draw", help="the neighbourhood of nodes as the chandelier, in Mermaid (Graphviz with --dot); "
                       "with --batch, after a batch, its changes marked")
    p.add_argument("ids", nargs="+", metavar="ID")
    p.add_argument("--depth", type=int, default=2, help="how many links out from the nodes (default: 2)")
    fmt = p.add_mutually_exclusive_group()
    fmt.add_argument("--dot", action="store_true", help="Graphviz's DOT instead of Mermaid")
    fmt.add_argument("--svg", action="store_true",
                     help="an SVG SpecGraph lays out itself instead of Mermaid: fewest crossing links, its text "
                          "readable at the size it declares (a wide picture scrolls); write it to a .svg file")
    p.add_argument("--bare", action="store_true",
                   help="the Mermaid diagram alone, its legend as a comment (default: a fenced block, the legend under it)")
    p.add_argument("--batch", metavar="FILE", help="draw the graph after this batch, what it adds, changes or "
                   "removes marked, and reach's legs for what it adds; the graph file is not touched")
    p = sub.add_parser("reach", help="what else a node bears on through what it is linked to (structure, no words)")
    p.add_argument("id")
    for name in READ_SIDE:
        _graph_arg(sub.choices[name])
        _as_of_arg(sub.choices[name])

    p = sub.add_parser("page", help="write the graph as one interactive HTML page, offline, and print its path")
    _graph_arg(p)
    _as_of_arg(p)
    p.add_argument("--out", metavar="PATH", help="where to write the page (default: the system's temporary folder)")
    p.add_argument("--title", help="the page's title (default: the graph file's folder and name)")
    p.add_argument("--open", action="store_true", help="open the page in the default browser")
    p.add_argument("--today", metavar="YYYY-MM-DD", type=date_arg,
                   help="the date watches are measured to (default: today)")

    p = sub.add_parser("history", help="every change to a node in git, with its outcome at each step")
    p.add_argument("id")
    _graph_arg(p)
    _as_of_arg(p)

    p = sub.add_parser("batch", help="preview a batch of changes; --apply to apply it")
    p.add_argument("batch")
    p.add_argument("--apply", action="store_true")
    p.add_argument("--additive", action="store_true", help="apply only if the preview reads the batch as review A")
    p.add_argument("--root", metavar="DIR")
    p.add_argument("--today", metavar="YYYY-MM-DD", type=date_arg)
    _graph_arg(p)
    p = sub.add_parser("actual", help="what changed since a git revision: outcomes on every place")
    p.add_argument("rev")
    _graph_arg(p)
    return ap


def profile_text(name):
    return resources.files("specgraph").joinpath("profiles", f"{name}.yml").read_text(encoding="utf-8")


def cmd_init(a):
    path = Path(a.graph)
    if path.exists():
        print(f"{path} exists; not overwritten", file=sys.stderr)
        return 1
    path.write_text(profile_text(a.profile), encoding="utf-8")
    print(f"wrote {path} ({a.profile} profile)")
    return 0


def cmd_lint(a):
    graph_path = Path(a.graph)
    try:
        meta, nodes, edges = load(graph_path)
    except yaml.YAMLError as ex:
        print(f"  ERROR L-1 {graph_path.name} cannot be read: {' '.join(str(ex).split())}")
        print(f"{prog_name()} lint: 1 error(s), 0 warning(s)")
        return 1
    res = run_lint(meta, nodes, edges, root=where_root(graph_path, a.root), today=a.today, fixing=a.fix)
    if a.list:
        lines, code = list_lines(res, a.list)
        print("\n".join(lines))
        return code or 0
    if res.drifted:
        print(f"L-6 CHANGED since last review: {', '.join(res.drifted)}")
        print("\n".join(report_cascade(res.logic, res.drifted)))
    if a.what_if:
        lines, code = what_if_lines(res, a.what_if)
        print("\n".join(lines))
        if code is not None:
            return code
    if a.fix:
        missing = fix_fingerprints(graph_path, nodes)
        res.errors += [f"--fix could not locate node line for {m}" for m in missing]
        print(f"--fix: fingerprints written for {len(nodes)} nodes")
    print("\n".join(summary_lines(res, len(nodes), len(edges), prog=f"{prog_name()} lint")))
    return 1 if res.errors else 0


def cmd_convert(a):
    src = Path(a.graph)
    out = src if a.in_place else Path(a.out) if a.out else src.with_name(src.stem + ".v2" + src.suffix)
    if out.exists() and out != src:
        print(f"{out} exists; not overwritten", file=sys.stderr)
        return 1
    try:
        lines = convert_file(src, out)
    except ConvertError as ex:
        print(f"convert: {src}: {ex}", file=sys.stderr)
        return 1
    print("\n".join(lines))
    return 0


def cmd_history(a):
    try:
        upto = history.resolve_rev(history.repository(a.graph)[0], a.as_of)[0] if a.as_of else "HEAD"
        rows = history.history(a.graph, a.id, upto)
    except (history.GitUnavailable, ValueError) as ex:
        print(f"history: {ex}", file=sys.stderr)
        return 2
    if not rows:
        print(f"{a.id}: no commit of the graph file names it")
        return 1
    print(f"history of {a.id}: {len(rows)} step(s), oldest first; outcome as today's engine reads each commit")
    for sha, date, subject, changed, out in rows:
        print(f"  {sha[:10]} {date} {subject[:80]}")
        for c in changed:
            print(f"      {c}")
        print(f"      -> {out}")
    return 0


def cmd_page(a):
    header = None
    if a.as_of:
        try:
            data, logic, header = history.as_of(a.graph, a.as_of)
        except (history.GitUnavailable, ValueError) as ex:
            print(f"--as-of: {ex}", file=sys.stderr)
            return 2
    else:
        try:
            data = read_graph_file(a.graph)
        except (OSError, yaml.YAMLError) as ex:
            print(f"page: {a.graph} cannot be read: {' '.join(str(ex).split())}", file=sys.stderr)
            return 1
        logic = read_as_logic(data["meta"], data["nodes"], data["edges"], root=Path(a.graph).resolve().parent,
                              today=a.today)
    graph_path = Path(a.graph).resolve()
    title = a.title or f"{graph_path.parent.name}/{graph_path.name}"
    model = page.build(data, logic, title, graph_path, header)
    out = page.write(model, a.out or page.default_out(graph_path))
    live = sum(1 for n in model["nodes"] if n["live"])
    if header:
        print(header)
    print(f"{len(model['nodes'])} nodes ({live} live), {len(model['edges'])} links, {len(model['places'])} place(s)"
          + (f"; {model['dangling']} link(s) name a node not in the file, left out (the lint reports them)"
             if model["dangling"] else ""))
    print(f"engine: {model['summary']}")
    print(f"page: {out}")
    if a.open:
        how = page.open_page(out)
        print(f"opened with {how}" if how else "no browser opener found (wslview, xdg-open, open): open the path")
    return 0


def graph_after(graph, batch_file):
    """The graph file and the engine's reading of it after a batch, on a copy; the file itself is not touched."""
    _, ops = batch.read_batch(batch_file)
    text = batch.apply_ops(Path(graph).read_text(encoding="utf-8"), ops)
    with tempfile.TemporaryDirectory() as d:
        copy = Path(d) / "graph.yml"
        copy.write_text(text, encoding="utf-8")
        data = read_graph_file(copy)
    return data, read_as_logic(data["meta"], data["nodes"], data["edges"], root=Path(graph).resolve().parent)


def cmd_read(a):
    if a.cmd == "draw" and a.batch and a.as_of:
        print("draw: --batch applies to the graph file as it is now; it does not combine with --as-of", file=sys.stderr)
        return 2
    if a.as_of:
        try:
            data, logic, header = history.as_of(a.graph, a.as_of)
        except (history.GitUnavailable, ValueError) as ex:
            print(f"--as-of: {ex}", file=sys.stderr)
            return 2
        # a picture another program reads (SVG, DOT, the bare Mermaid) holds nothing else: its header goes beside it
        machine = a.cmd == "draw" and (a.svg or a.dot or a.bare)
        print(header, file=sys.stderr if machine else sys.stdout)
    else:
        try:
            data = read_graph_file(a.graph)
        except yaml.YAMLError as ex:
            print(f"{a.cmd}: {a.graph} cannot be read: {' '.join(str(ex).split())}", file=sys.stderr)
            return 2
        version = (data.get("meta") or {}).get("version")
        if version != 2:
            if version in (1, None):
                print(f"{a.cmd}: {a.graph}: this file is format v1: run `{prog_name()} convert --graph {a.graph}` "
                      "(the read side reads format v2 only; --as-of reads a past version 1 file through the "
                      "converter)", file=sys.stderr)
            else:
                print(f"{a.cmd}: {a.graph}: this file is format v{version}; this tool reads format v2",
                      file=sys.stderr)
            return 2
        logic = read_as_logic(data["meta"], data["nodes"], data["edges"], root=Path(a.graph).resolve().parent)
    name = Path(a.graph).name
    if a.cmd == "near":
        return view.run("near", a.words, data, name, logic, at=a.at)
    if a.cmd == "show":
        return view.run("show", a.ids, data, name, logic)
    if a.cmd == "at":
        return view.run("at", [a.place], data, name, logic)
    if a.cmd == "draw":
        change = None
        if a.batch:
            try:
                after, logic_after = graph_after(a.graph, a.batch)
            except (batch.BatchError, OSError, yaml.YAMLError, KeyError, TypeError) as ex:
                print(f"draw: --batch {a.batch}: {ex}", file=sys.stderr)
                return 1
            change = view.Change(data, logic, after, logic_after)
            data, logic = after, logic_after
        return view.run("draw", a.ids, data, name, logic, depth=a.depth, dot=a.dot, change=change,
                        fenced=not a.bare, as_svg=a.svg)
    return view.run(a.cmd, [a.id], data, name, logic)


def main(argv=None):
    a = parser().parse_args(argv)
    if a.cmd == "init":
        return cmd_init(a)
    if a.cmd == "lint":
        return cmd_lint(a)
    if a.cmd == "convert":
        return cmd_convert(a)
    if a.cmd == "history":
        return cmd_history(a)
    if a.cmd == "page":
        return cmd_page(a)
    if a.cmd == "batch":
        try:
            return batch.run(a.batch, a.graph, a.root, a.apply, a.additive, a.today)
        except batch.BatchError as ex:
            print(ex, file=sys.stderr)
            return 1
    if a.cmd == "actual":
        return batch.actual(a.rev, a.graph)
    return cmd_read(a)


if __name__ == "__main__":
    sys.exit(main())
