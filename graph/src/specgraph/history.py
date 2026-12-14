"""The graph's history, told by git: one repository, no second store.

`history ID`: every commit of the graph file's history that changed the node's entry (its fingerprint aside) or a
link from or to it, or moved its outcome, with its outcome at that commit as today's engine reads that commit's file.
Each step is compared in version 2's terms, so the commit that converted a version 1 file shows no change of its own.
Both read the past with today's engine, never with the engine of that commit: the tool's code is not in the project's
repository, so a commit does not say which version of it read the file then.
`--as-of REV` (a commit, or a date YYYY-MM-DD: the last commit on or before that day's end): the read side on the graph
file as it was then, written from git into a temporary folder and read there; the working file is never touched.
In both, evidence is judged stale at that commit and on its committer date, and a version 1 file is read through the
converter. Both refuse plainly outside a repository and in a shallow clone: a cut history would show a wrong "added".
"""
import datetime
import re
import tempfile
from pathlib import Path

import yaml

from .convert import ConvertError, convert
from .engine import read_as_logic
from .evidence import Git
from .graph_file import read_graph_file

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ORDER = ("holds", "not argued yet", "fails", "defended", "defended on credit", "undefended", "stands",
         "does not stand", "stale")


class GitUnavailable(Exception):
    """git cannot give what the command needs (no repository, a shallow clone, an unreadable history)."""


def repository(graph_path):
    """(git at the repository's top, the graph file's path from the top). Raises GitUnavailable."""
    graph_path = Path(graph_path).resolve()
    top = Git(graph_path.parent).top()
    if not top:
        raise GitUnavailable(f"{graph_path.name} is not inside a git repository: its history is git's")
    git = Git(top)
    if git.shallow():
        raise GitUnavailable("this clone is shallow, so its history is cut (git fetch --unshallow)")
    return git, graph_path.relative_to(Path(top).resolve()).as_posix()


def resolve_rev(git, spec):
    """(full commit name, a note or "") for a commit name, or a date YYYY-MM-DD: the last commit of HEAD's history
    whose committer date falls on or before that day's end, local time. A date that is not a calendar date is
    refused, and so is one before the first commit. Raises ValueError with the reason."""
    if DATE_RE.match(spec):
        try:
            day = datetime.date.fromisoformat(spec)
        except ValueError:
            raise ValueError(f"{spec} is not a date")
        end = int(datetime.datetime.combine(day, datetime.time.max).timestamp())
        code, head = git("log", "-1", "--format=%H %ct %cs", "HEAD")
        if code != 0 or not head.strip():
            raise ValueError("git cannot read the history here")
        sha, when, date = head.split()
        if int(when) <= end:
            return sha, (f"{spec} is after the last commit ({date}): reading the last commit" if date < spec else "")
        code, out = git("rev-list", "-1", f"--before=@{end}", "HEAD")
        if code == 0 and out.strip():
            return out.strip(), ""
        _, first = git("log", "--reverse", "--format=%cs", "HEAD")
        raise ValueError(f"no commit on or before {spec}: the first is from {first.split()[0] if first else '?'}")
    code, out = git("rev-parse", "--verify", "--quiet", spec + "^{commit}")
    if code == 0 and out.strip():
        return out.strip(), ""
    raise ValueError(f"no commit {spec!r} in this repository")


def as_version_2(data):
    """(data read as version 2, a note): a version 1 file goes through the converter, in memory."""
    if (data.get("meta") or {}).get("version") == 2:
        return data, ""
    try:
        return convert(data)[0], "a version 1 file, read through the converter"
    except ConvertError as ex:
        return data, str(ex)


def as_of(graph_path, spec):
    """(data, logic, a header line) for the graph file as it was at SPEC. Raises GitUnavailable or ValueError."""
    git, rel = repository(graph_path)
    sha, note = resolve_rev(git, spec)
    code, text = git("show", f"{sha}:{rel}")
    if code != 0:
        raise ValueError(f"{rel} did not exist at {sha[:10]}")
    _, head = git("show", "-s", "--format=%cs %s", sha)
    date = head.split()[0]
    with tempfile.TemporaryDirectory() as d:
        copy = Path(d) / Path(rel).name
        copy.write_text(text, encoding="utf-8")
        try:
            data, read_note = as_version_2(read_graph_file(copy))
        except yaml.YAMLError as ex:
            raise ValueError(f"{rel} is unreadable at {sha[:10]}: {' '.join(str(ex).split())}") from None
    logic = read_as_logic(data["meta"], data["nodes"], data["edges"], root=git.root,
                          today=datetime.date.fromisoformat(date), rev=sha)
    notes = "; ".join(x for x in (note, read_note) if x)
    return data, logic, f"as of {sha[:10]} ({head.strip()[:100]}): {rel} of that commit, read by today's engine" + (
        f" ({notes})" if notes else "")


def summary(logic, nid):
    """A node's outcome over the places it is present on, counted: 'holds 10 · not argued yet 4 (of 14 places)'."""
    if nid not in logic.byid:
        return "not in the graph"
    if nid not in logic.live:
        return logic.byid[nid].get("status", "retired")
    outs = [logic.outcome(nid, e) for e in logic.elements if logic.present(nid, e)]
    if not any(outs):
        return f"no truth value (a {logic.kind(nid)})"
    counts = {o: outs.count(o) for o in ORDER if o in outs}
    return " · ".join(f"{o} {c}" for o, c in counts.items()) + f" (of {len(outs)} places)"


def link_text(e):
    rel = e.get("family") or e.get("type")
    return f"{e.get('from')} {rel} {e.get('to')}" + (f" (on {', '.join(map(str, e['domain']))})"
                                                       if e.get("domain") else "")


def history(graph_path, nid, upto="HEAD"):
    """[(commit, date, subject, [what changed], outcome)], oldest first, up to `upto`. Raises GitUnavailable."""
    git, rel = repository(graph_path)
    code, log = git("log", "--reverse", "--format=%H%x09%cs%x09%s", upto, "--", rel)
    if code != 0:
        raise GitUnavailable(f"git could not read the log of {rel}")
    rows, prev, prev_out = [], None, None
    for line in log.splitlines():
        sha, date, subject = line.split("\t", 2)
        code, text = git("show", f"{sha}:{rel}")
        if code != 0:
            raise GitUnavailable(f"git could not read {rel} at {sha[:10]}")
        try:
            raw = yaml.safe_load(text) or {}
            raw = {"meta": raw.get("meta") or {}, "nodes": raw.get("nodes") or [], "edges": raw.get("edges") or []}
        except yaml.YAMLError as ex:
            rows.append((sha, date, subject, [f"{rel} unreadable at this commit"], " ".join(str(ex).split())))
            continue
        # each step is compared in version 2's terms, so the commit that converted the file is no change of its own;
        # a node the converter leaves out (a version 1 record or justification) is compared as it was written
        try:
            data, _ = as_version_2(raw)
            failed = None
        except Exception as ex:   # a file the converter cannot read: compared as it is written
            data, failed = raw, ex
        n = next((x for x in data["nodes"] if x.get("id") == nid), None)
        written = data if n is not None else raw
        n = n if n is not None else next((x for x in raw["nodes"] if x.get("id") == nid), None)
        entry = {k: v for k, v in (n or {}).items() if k != "fingerprint"}
        links = {link_text(e) for e in written["edges"] if nid in (e.get("from"), e.get("to"))}
        changed = []
        if prev is None or prev[0] != entry:
            old = prev[0] if prev else {}
            if n and not old:
                changed.append("added")
            elif old and not n:
                changed.append("removed from the graph")
            else:
                for k in sorted(set(old) | set(entry)):
                    if old.get(k) != entry.get(k):
                        changed.append(f"{k} changed" if k in ("statement", "where", "stand_in")
                                       else f"{k}: {old.get(k, '(none)')} -> {entry.get(k, '(none)')}")
        old_links = prev[1] if prev else set()
        changed += [f"+ {x}" for x in sorted(links - old_links)] + [f"- {x}" for x in sorted(old_links - links)]
        try:
            if failed is not None:
                raise failed
            lg = read_as_logic(data["meta"], data["nodes"], data["edges"], root=git.root,
                               today=datetime.date.fromisoformat(date), rev=sha)
            out = summary(lg, nid)
        except Exception as ex:   # a version older than today's engine reads
            out = f"today's engine cannot read this version ({type(ex).__name__}: {ex})"
        if (changed and (n or (prev and prev[0]))) or (n and out != prev_out):
            rows.append((sha, date, subject, changed, out))
        prev, prev_out = (entry, links), out
    return rows
