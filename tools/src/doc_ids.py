#!/usr/bin/env python3
"""Documents and sections cited by identity: draw an ID, anchor a section, resolve an ID, write the index, check
the IDs, and move a repository over.

    doc-ids new                         print a fresh document ID, unique in the tracked tree
    doc-ids new FILE...                 write one into each file's frontmatter that has none, and print it
    doc-ids section ID HEADING          give that heading of the document a section ID; print it and the link
    doc-ids where ID                    the path an ID names now; a section's with its anchor
    doc-ids index [--stage] [--create]  write every ID.md of the tree again; --stage adds each to the commit,
                                        --create starts one at the repository's top
    doc-ids check [--cut RUNG | --public DIR]   the IDs' rules, the ladder's included, as check-links runs them
    doc-ids adopt [--apply]             an ID for every document and index links for path links; a dry run first
    python3 doc_ids.py ...              from the clone, without installing

A document's ID is `ID-` and 10 random lowercase hexadecimal digits, drawn once, in its frontmatter as `id:`, and
never changed; a folder's README.md stands for its folder. A section gets an ID only when it is first linked: `SEC-`
and 10 random hexadecimal digits, unique across the project, written as an empty HTML anchor before the heading's text
(`## <a id="sec-3f9a1c04b2"></a>Retry on timeout`), where it leaves the heading's own anchor as it was. Adding either
is not an edit of the document's content: `updated:` stays, and check-frontmatter does not ask for it.

A link cites the ID only, through the index: `[Retry on timeout](/ID.md#sec-3f9a1c04b2)`. ID.md, at the top of each
repository that adopted IDs, lists every ID with the path it names now, the documents and sections of the repositories
nested in it included; it is generated, committed, and regenerated at every commit, so a move changes one row and no
link. A bare ID in prose (`ID-a91c04e7f2`, outside code blocks) is a citation too, resolved across the workspace's
repositories; another project's is `<project>:ID-…`, resolved through `id-projects.txt` at the workspace's top, one
line a project: its name, the folder of its checkout (absolute, or from the file's folder) and, optionally, the URL of
its ID.md on the forge, so a link to that URL is checked too. A project with no line, or whose checkout is not on this
machine, is cited unchecked.

The checks run when a repository of the tree holds an ID.md: every document of a repository holding one has one ID
of the right form; no two documents share an ID and no two anchors a section ID; every ID cited resolves; every ID.md
is what `doc-ids index` would write. check-links runs them with its own, and holds an ID's citation to the ladder as
it holds a path's. Which files are documents is check-frontmatter's reading: the agent layer, the owner's notes, the
sources and the forge's templates have no ID, and an archived file keeps the one it had and needs none.

`adopt` stops, changing nothing, at a document whose `id:` is not an ID of this kit (another tool's field, such as a
site generator's `id: intro`), and names each such file with its value: it never overwrites one nor passes it over.
The project's owner frees the field and adopt runs again, or the project does not adopt IDs.

Exit 1 on a finding, a refusal or an ID not found, 2 on a bad argument or a tree that cannot be read. Standard library
only; check-frontmatter's scope and check-links' ladder are read from those tools, beside this file.
"""

import argparse
import posixpath
import re
import secrets
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import airone_tree as at
import check_frontmatter as cf

INDEX = "ID.md"
PROJECTS = "id-projects.txt"
DIGITS = 10
# A citation in prose: an ID, a section ID, or either behind a project's name and a colon.
TOKEN_RE = re.compile(r"(?<![A-Za-z0-9_-])(?:([A-Za-z0-9][A-Za-z0-9_.-]*):)?((?:ID|SEC)-[0-9a-f]{10})(?![A-Za-z0-9_-])")
# A link's anchor into an index.
ANCHOR_RE = re.compile(r"^(id|sec)-[0-9a-f]{10}$")
SEC_ID_RE = re.compile(r"\bid\s*=\s*[\"'](sec-[0-9a-f]{10})[\"']")
PROJECT_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")
# The agent layer's files whose links `adopt` rewrites with the documents': they cite documents too.
AGENT_FILES = ("AGENTS.md", "CLAUDE.md", "RATIONALE.md")


class Refusal(Exception):
    """What was asked cannot be done as asked: exit 1, nothing written."""


def token_of(anchor):
    """`ID-…` or `SEC-…` from an index's anchor `id-…` or `sec-…`."""
    kind, _, digits = anchor.partition("-")
    return f"{kind.upper()}-{digits}"


def anchor_of(token):
    return token.lower()


def draw(prefix, taken):
    """A fresh ID: the prefix and 10 random hexadecimal digits, none of `taken`. Random, so no allocator and no two
    branches handing out the same one; a collision the draw cannot see is refused by the check."""
    while True:
        token = f"{prefix}-{secrets.token_hex(DIGITS // 2)}"
        if token not in taken:
            return token


def heading_text(raw):
    """A heading's text as a reader sees it: section anchors taken out."""
    return at.SEC_TAG_RE.sub("", raw or "").strip()


def cell(text):
    return text.replace("|", "\\|").strip()


def link_path(path):
    return f"<{path}>" if " " in path else path


# ---------------------------------------------------------------- the index

@dataclass
class Entry:
    token: str        # ID-… or SEC-…
    path: str         # the file, from the root
    line: int
    label: str        # a document's title, a section's heading


class Index:
    """Every ID the tracked tree carries, read from the documents themselves; and what breaks the IDs' rules."""

    def __init__(self, root, files, subs, archives=None, exempt=(), read=None, force=False):
        self.root, self.files, self.subs = Path(root), files, subs
        self.file_set = set(files)
        self.scope = cf.Scope(subs, archives, exempt)
        self.read = read or self._read_file
        # The tops of the repositories that adopted IDs: each holds an index.
        self.tops = [t for t in [""] + list(subs) if at.join(t, INDEX) in self.file_set]
        self.entries, self.dupes = {}, {}
        self.doc_ids = {}                 # path -> its document ID
        self.secs = {}                    # path -> [Entry] of its sections, in order
        self.missing, self.malformed = [], []
        self.html_ids = set()
        if self.tops or force:
            for f in files:
                kind = self.scope.kind(f)
                if kind is not None:
                    text = self.read(f)
                    if text is not None:
                        self._scan(f, kind, text)

    @classmethod
    def from_texts(cls, texts, subs=(), archives=None):
        """The index of files not yet in git, {path from the root: text}, every one read as tracked: what the setup
        writes, before anything is staged."""
        return cls(".", sorted(texts), list(subs), archives, read=texts.get, force=True)

    def _read_file(self, path):
        try:
            return (self.root / path).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return None

    @property
    def active(self):
        return bool(self.tops)

    def index_files(self):
        return {at.join(t, INDEX) for t in self.tops}

    def _add(self, entry):
        if entry.token in self.entries:
            self.dupes.setdefault(entry.token, [self.entries[entry.token]]).append(entry)
        else:
            self.entries[entry.token] = entry

    def _scan(self, path, kind, text):
        fm = at.frontmatter(text)
        value = fm.fields.get("id", "").strip() if fm else ""
        title = (fm.fields.get("title") if fm else "") or ""
        if value:
            if at.DOC_ID_RE.match(value):
                self.doc_ids[path] = value
                self._add(Entry(value, path, fm.lines["id"], title or path))
            else:
                self.malformed.append((path, fm.lines["id"], value))
        elif kind == "document" and at.repo_of(path, self.subs) in self.tops:
            self.missing.append(path)
        labels = None
        for n, line in at.prose_lines(text):
            for found in at.HTML_ID_RE.findall(line) + at.HTML_ANCHOR_RE.findall(line):
                self.html_ids.add(found.lower())
            for sec in SEC_ID_RE.findall(line):
                if labels is None:  # a heading's label, ATX or setext; read only for a file that anchors a section
                    labels = {hn: heading_text(raw) for hn, raw, _ in at.heading_anchors(text)}
                label = labels.get(n) or f"line {n}"
                entry = Entry(token_of(sec), path, n, label)
                self.secs.setdefault(path, []).append(entry)
                self._add(entry)

    def taken(self):
        return set(self.entries) | {token_of(h) for h in self.html_ids if ANCHOR_RE.match(h)}

    def render(self, top):
        """The text of the index at the top of the repository `top`: its documents and sections and those of the
        repositories nested in it, by path, each section under its document; nothing in it changes unless an ID or a
        path or a title did, so regenerating it leaves no diff."""
        rows = []
        paths = sorted({e.path for e in self.entries.values() if at.under(e.path, top)})
        for path in paths:
            rel = path[len(top) + 1:] if top else path
            doc = self.doc_ids.get(path)
            if doc and self.entries.get(doc) and self.entries[doc].path == path:
                e = self.entries[doc]
                rows.append(f"| <a id=\"{anchor_of(doc)}\"></a>`{doc}` | [{cell(rel)}]({link_path(rel)}) | "
                            f"{cell(e.label)} |")
            for s in self.secs.get(path, []):
                if self.entries.get(s.token) is not s:
                    continue
                rows.append(f"| <a id=\"{anchor_of(s.token)}\"></a>`{s.token}` | [{cell(rel)} § {cell(s.label)}]"
                            f"({link_path(rel)}#{anchor_of(s.token)}) | {cell(s.label)} |")
        head = ("<!-- Written by `doc-ids index`, never by hand; the commit's hook writes it again. -->\n\n"
                "# The IDs and where they are\n\n"
                "Every document's ID and every linked section's, with the path each names now. A link cites the ID "
                "through this file, `[a title](/ID.md#id-…)`: one click lands on its row, a second on the file.\n\n"
                "| ID | Where | Title |\n|---|---|---|\n")
        return head + "\n".join(rows) + ("\n" if rows else "")

    def findings(self):
        """The rules on the IDs themselves, the citations aside."""
        out = []
        for path in self.missing:
            out.append(f"{path}: no `id:` in its frontmatter; draw one: doc-ids new {path}")
        for path, n, value in self.malformed:
            out.append(f"{path}:{n}: `id:` {value!r} is not `ID-` and {DIGITS} lowercase hexadecimal digits")
        for token, entries in sorted(self.dupes.items()):
            where = ", ".join(f"{e.path}:{e.line}" for e in entries)
            what = "section ID" if token.startswith("SEC-") else "ID"
            out.append(f"{token}: one {what} in {len(entries)} places, {where}; keep it where it was first given and "
                       f"draw a fresh one for the other: delete its line, then doc-ids "
                       f"{'section' if what == 'section ID' else 'new'}")
        for top in self.tops:
            path = at.join(top, INDEX)
            if self.read(path) != self.render(top):
                out.append(f"{path}: not what the documents say now; write it again: doc-ids index"
                           + (f" --root {top}" if top else ""))
        return out


def load(root, archives=None, exempt=(), force=False):
    files, subs = at.tracked(root)
    return Index(root, files, subs, archives, exempt, force=force)


def refresh(root, create=False, stage=False, archives=None, exempt=()):
    """Write every index of the tree again, the root's created when `create`; [(the index's path, written)]."""
    index = load(root, archives, exempt, force=create)
    tops = list(index.tops)
    if create and "" not in tops:
        tops.insert(0, "")
    out = []
    for top in tops:
        path = at.join(top, INDEX)
        text = index.render(top)
        target = Path(root) / path
        old = target.read_text(encoding="utf-8") if target.is_file() else None
        if old != text:
            target.write_text(text, encoding="utf-8")
        if stage:
            at.git(Path(root) / top if top else root, "add", INDEX, check=True)
        out.append((path, old != text))
    return out


# ---------------------------------------------------------------- the citations

@dataclass
class Citation:
    line: int
    shown: str            # as written
    target: str = None    # the file it names in this tree, when it resolves here
    problem: str = None   # why it does not resolve


def read_projects(root):
    """{name: (the checkout's folder, the URL of its index or None)} from id-projects.txt at the root; {} without
    one."""
    path = Path(root) / PROJECTS
    if not path.is_file():
        return {}
    out = {}
    for n, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        parts = line.split()
        if len(parts) not in (2, 3) or not PROJECT_NAME_RE.match(parts[0]):
            raise at.Usage(f"{PROJECTS}:{n}: expected NAME FOLDER [URL of its ID.md]; got {line!r}")
        folder = Path(parts[1]).expanduser()
        out[parts[0]] = ((folder if folder.is_absolute() else Path(root) / folder), parts[2] if len(parts) == 3
                         else None)
    return out


class Checker:
    """The IDs' rules on a tree, for check-links and `doc-ids check`: the citations file by file, and the rules on
    the IDs themselves."""

    def __init__(self, root, files, subs, archives=None, exempt=(), read=None):
        self.index = Index(root, files, subs, archives, exempt, read)
        self.root, self.subs = Path(root), subs
        self.projects = read_projects(root) if self.index.active else {}
        self.others = {}
        self.cited = 0
        self.unchecked = 0

    @property
    def active(self):
        return self.index.active

    def index_files(self):
        return self.index.index_files()

    def other(self, name):
        """Another project's index, or None when its checkout cannot be read on this machine."""
        if name not in self.others:
            folder = self.projects[name][0]
            try:
                root = at.top(folder)
                self.others[name] = load(root, force=True)
            except at.Usage:
                self.others[name] = None
        return self.others[name]

    def lookup(self, token, project=None):
        """(the entry, or None; whether the lookup could run)."""
        if project is None:
            return self.index.entries.get(token), True
        if project not in self.projects:
            return None, False
        other = self.other(project)
        if other is None:
            return None, False
        return other.entries.get(token), True

    def index_link(self, src, target):
        """When the link goes to an index with an ID's anchor: (the index's path, the token); else None."""
        if not self.active or not target or at.is_external(target):
            return None
        path, anchor = at.split_target(target)
        if not path or not anchor or not ANCHOR_RE.match(anchor):
            return None
        resolved = at.resolve_link(src, path, self.subs)
        # Only an index the tree holds: a link to an ID.md that is not there is a dead path, checked as one.
        if resolved not in self.index_files():
            return None
        return resolved, token_of(anchor)

    def forge_link(self, target):
        """When the link goes to a configured project's index on the forge: (the project, the token); else None."""
        if not self.active or not at.is_external(target) or "#" not in target:
            return None
        url, _, anchor = target.partition("#")
        if not ANCHOR_RE.match(anchor):
            return None
        for name, (_, prefix) in self.projects.items():
            if prefix and url == prefix:
                return name, token_of(anchor)
        return None

    def handles(self, src, target):
        """Whether a link is an ID's citation, checked here rather than as a path."""
        return self.index_link(src, target) is not None or self.forge_link(target) is not None

    def citations(self, src, text):
        if not self.active or src in self.index_files():
            return []
        out = []
        for link in at.links(text):
            hit = self.index_link(src, link.target)
            if hit:
                index_path, token = hit
                out.append(self._local(link.line, link.target, token, index_path))
                continue
            forge = self.forge_link(link.target)
            if forge:
                out.append(self._other(link.line, link.target, forge[1], forge[0]))
        for n, line in at.prose_lines(text):
            for m in TOKEN_RE.finditer(line):
                project, token = m.group(1), m.group(2)
                if project:
                    out.append(self._other(n, m.group(0), token, project))
                else:
                    out.append(self._local(n, token, token, None))
        return [c for c in out if c is not None]

    def _local(self, n, shown, token, index_path):
        self.cited += 1
        entry = self.index.entries.get(token)
        what = "section" if token.startswith("SEC-") else "document"
        if entry is None:
            return Citation(n, shown, problem=f"cites {token}, and no {what} carries it")
        if index_path is not None:
            top = posixpath.dirname(index_path)
            if not at.under(entry.path, top):
                return Citation(n, shown, entry.path,
                                problem=f"cites {token} through {index_path}, which cannot list it: {entry.path} is "
                                        f"outside that repository")
        return Citation(n, shown, entry.path)

    def _other(self, n, shown, token, project):
        entry, ran = self.lookup(token, project)
        if not ran:
            self.unchecked += 1
            return None
        self.cited += 1
        if entry is None:
            return Citation(n, shown, problem=f"cites {token} in the project {project}, which carries no such ID")
        return Citation(n, shown)

    def findings(self):
        return self.index.findings() if self.active else []


# ---------------------------------------------------------------- writing IDs into files

EMPTY_ID_RE = re.compile(r"^id:[ \t]*(?:\"\"|'')?[ \t]*(?:#.*)?$")
TOP_KEY_RE = re.compile(r"^[A-Za-z_][\w-]*:(?:\s|$)")


def insert_id(text, token):
    """The text with `id:` written into its frontmatter: an empty `id:` filled where it stands, else a line after
    `title:` and every line its value continues on; a block holding only it when the file has none. A byte-order mark
    stays first."""
    bom = "\ufeff" if text.startswith("\ufeff") else ""
    text = text[len(bom):]
    lines = text.splitlines(keepends=True)
    end = at.frontmatter_end([ln.rstrip("\r\n") for ln in lines])
    if end is None:
        return f"{bom}---\nid: {token}\n---\n\n" + text
    nl = "\r\n" if lines[0].endswith("\r\n") else "\n"
    for i in range(1, end):
        if EMPTY_ID_RE.match(lines[i].rstrip("\r\n")):
            lines[i] = f"id: {token}{nl}"
            return bom + "".join(lines)
    at_line = 1
    for i in range(1, end):
        if re.match(r"^title:", lines[i]):
            # A folded, wrapped or quoted title goes on until the next key: the ID goes after its last line.
            at_line = i + 1
            while at_line < end and not TOP_KEY_RE.match(lines[at_line]) and not lines[at_line].startswith("#"):
                at_line += 1
            break
    return bom + "".join(lines[:at_line]) + f"id: {token}{nl}" + "".join(lines[at_line:])


def anchor_heading(line, sec):
    """The heading's line with the section's anchor written before its text: after the hashes of an ATX heading, at
    the start of a setext heading's text line."""
    tag = f"<a id=\"{anchor_of(sec)}\"></a>"
    if at.ATX_RE.match(line.rstrip("\r\n")):
        return re.sub(r"^( {0,3}#{1,6}[ \t]+)", lambda m: m.group(1) + tag, line, count=1)
    return re.sub(r"^( {0,3})", lambda m: m.group(1) + tag, line, count=1)


def new_ids(root, paths, out):
    index = load(root, force=True)
    taken = index.taken()
    wrote = False
    # Every file is read and judged before any is written, so a refusal leaves the tree as it was.
    todo = []
    for p in paths:
        path = Path(p).resolve()
        try:
            rel = path.relative_to(root).as_posix()
        except ValueError:
            raise at.Usage(f"{p}: not inside {root}")
        if not path.is_file():
            raise at.Usage(f"{p}: no such file")
        text = path.read_text(encoding="utf-8")
        fm = at.frontmatter(text)
        if not (fm and fm.fields.get("id")) and index.scope.kind(rel) == "archived":
            raise Refusal(f"{rel} is archived: it is frozen, and keeps the ID it had, or none")
        todo.append((path, rel, text, fm))
    for path, rel, text, fm in todo:
        if fm and fm.fields.get("id"):
            print(f"{rel}: has {fm.fields['id']}, kept: an ID is never changed", file=out)
            continue
        token = draw("ID", taken)
        taken.add(token)
        path.write_text(insert_id(text, token), encoding="utf-8")
        wrote = True
        print(f"{rel}: {token}", file=out)
    if wrote and index.active:
        report_refresh(refresh(root), out)


def report_refresh(written, out):
    for path, changed in written:
        print(f"{path}: {'written again' if changed else 'already current'}", file=out)


def add_section(root, doc, heading, out):
    index = load(root)
    if not index.active:
        raise Refusal(f"no {INDEX} in {root}: the repository has not adopted IDs (doc-ids adopt)")
    entry = index.entries.get(doc)
    if entry is None or not doc.startswith("ID-"):
        raise Refusal(f"{doc}: no document carries it")
    if index.scope.kind(entry.path) != "document":
        raise Refusal(f"{entry.path} cannot be edited (archived, or outside the documents): cite it by {doc} and name "
                      f"the section in prose, unchecked")
    path = Path(root) / entry.path
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines(keepends=True)
    wanted = heading.strip()
    anchor = wanted[1:] if wanted.startswith("#") else None
    headings = [h for h in heading_anchors(text) if h[3]]
    if anchor is not None:
        # By its anchor as forges make it, a repeated heading numbered -1, -2: the one way to tell twins apart.
        found = [(n, label) for n, name, _, label in headings if name == anchor.lower()]
    else:
        found = [(n, label) for n, name, _, label in headings
                 if label == wanted or at.slug(label) == at.slug(wanted)]
    if not found:
        raise Refusal(f"{entry.path} has no heading {wanted!r}; its headings, with their anchors:\n  "
                      + "\n  ".join(f"{n}: {label}  (#{name})" for n, name, _, label in headings))
    if len(found) > 1:
        lines_found = {n for n, _ in found}
        names = [f"#{name}" for n, name, _, _ in headings if n in lines_found]
        raise Refusal(f"{entry.path} has {len(found)} headings {wanted!r}, at lines "
                      f"{', '.join(str(n) for n, _ in found)}; name one by its anchor: {', '.join(names)}")
    n, label = found[0]
    have = SEC_ID_RE.findall(lines[n - 1])
    if have:
        sec = token_of(have[0])
        print(f"{sec}\n[{label}](/{INDEX}#{have[0]})", file=out)
        print(f"{entry.path}:{n}: already anchored; a section ID once given is never removed", file=out)
        return
    sec = draw("SEC", index.taken())
    lines[n - 1] = anchor_heading(lines[n - 1], sec)
    path.write_text("".join(lines), encoding="utf-8")
    print(f"{sec}\n[{label}](/{INDEX}#{anchor_of(sec)})", file=out)
    print(f"{entry.path}:{n}: anchored; not an edit of the document's content, so `updated:` stays", file=out)
    report_refresh(refresh(root), out)


def where(root, given, out):
    text = given.strip()
    if "#" in text:
        text = text.rsplit("#", 1)[1]
    project, sep, token = text.rpartition(":") if ":" in text else (None, "", text)
    if ANCHOR_RE.match(token):
        token = token_of(token)
    if not TOKEN_RE.fullmatch(token):
        raise at.Usage(f"{given}: not an ID (ID-… or SEC-…, {DIGITS} hexadecimal digits)")
    if project:
        projects = read_projects(root)
        if project not in projects:
            raise at.Usage(f"{project}: no such project in {PROJECTS}")
        try:
            other_root = at.top(projects[project][0])
        except at.Usage as e:
            raise at.Usage(f"{project}: its checkout cannot be read here: {e}")
        index, base = load(other_root, force=True), other_root
    else:
        index, base = load(root, force=True), None
    entry = index.entries.get(token)
    if entry is None:
        print(f"{token}: no document carries it", file=out)
        return 1
    place = str(base / entry.path) if base else entry.path
    if token.startswith("SEC-"):
        doc = index.doc_ids.get(entry.path, "no ID")
        print(f"{place}#{anchor_of(token)}\t{entry.label}\t(in {doc})", file=out)
    else:
        print(place, file=out)
    return 0


# ---------------------------------------------------------------- moving a repository over

@dataclass
class Adoption:
    ids: dict = field(default_factory=dict)          # path -> the ID drawn for it
    secs: dict = field(default_factory=dict)         # (path, line) -> (SEC, heading)
    edits: dict = field(default_factory=dict)        # path -> [(line, start, end, new, before)]
    left: list = field(default_factory=list)         # (path, line, target, why)
    foreign: list = field(default_factory=list)      # (path, line, value): an `id:` not of this kit's form, kept


def link_spans(text):
    """(line, start, end, target) of every link and reference definition outside code that is not an image, the
    span the target's text takes on its line; a line a comment cuts is left to a reader."""
    raw_lines = text.splitlines()
    for n, line in at.prose_lines(text):
        if raw_lines[n - 1] != line:
            continue
        masked = at.mask_code(line)
        m = at.REFDEF_RE.match(masked)
        if m:
            yield n, m.start(1), m.end(1), m.group(1).strip("<>")
            continue
        for m in at.INLINE_RE.finditer(masked):
            if m.group(1).startswith("!"):
                continue
            target = at.clean_target(m.group(2))
            start = line.index(target, m.start(2)) if target else m.start(2)
            yield n, start, start + len(target), target.strip("<>")


def document_of(src, target, files, folders, subs):
    """(the Markdown file a relative link's path names, its anchor) or None: a folder stands for its README.md."""
    if not target or at.is_external(target) or target.startswith("#"):
        return None
    path, anchor = at.split_target(target)
    resolved = at.resolve_link(src, path, subs)
    if resolved is None:
        return None
    resolved = resolved.rstrip("/")
    if posixpath.basename(resolved) == INDEX:
        return None
    if resolved in folders and at.join(resolved, "README.md") in files:
        resolved = at.join(resolved, "README.md")
    if resolved not in files or not resolved.lower().endswith((".md", ".markdown")):
        return None
    return resolved, anchor


def replace_spans(text, edits):
    """The text with each (line, start, end, new) replaced, right to left on each line."""
    lines = text.splitlines(keepends=True)
    by_line = {}
    for n, start, end, new in edits:
        by_line.setdefault(n, []).append((start, end, new))
    for n, changes in by_line.items():
        body = lines[n - 1]
        for start, end, new in sorted(changes, reverse=True):
            body = body[:start] + new + body[end:]
        lines[n - 1] = body
    return "".join(lines)


def linked_by_id(src, text, doc_ids, subs=()):
    """The text with every link to a document of `doc_ids` ({path: ID}), anchorless, made an index link: how the
    setup writes its documents' links to each other. A link with an anchor, or to anything else, stays."""
    files = set(doc_ids)
    folders = at.folders_of(files)
    edits = []
    for n, start, end, target in link_spans(text):
        hit = document_of(src, target, files, folders, subs)
        if hit and not hit[1]:
            edits.append((n, start, end, f"/{INDEX}#{anchor_of(doc_ids[hit[0]])}"))
    return replace_spans(text, edits)


def heading_anchors(text):
    """[(the line of its text, its anchor as forges make it, the section ID it carries or None, its text)] of every
    heading, ATX and setext, numbered as check-links and the forges number them."""
    out = []
    for n, raw, name in at.heading_anchors(text):
        sec = SEC_ID_RE.findall(raw)
        out.append((n, name, token_of(sec[0]) if sec else None, heading_text(raw)))
    return out


def adopt_plan(root, archives=None, exempt=()):
    """What moving the repository at `root` over changes: its own files only, a nested repository being moved over
    on its own, first, so its IDs exist when this one's links are rewritten."""
    index = load(root, archives, exempt, force=True)
    plan = Adoption()
    taken = index.taken()
    folders = at.folders_of(index.files)

    def own(path):
        return at.repo_of(path, index.subs) == ""

    foreign = {m[0]: m for m in index.malformed}
    for f in index.files:
        if own(f) and index.scope.kind(f) == "document" and f not in index.doc_ids:
            if f in foreign:  # another tool's `id:`: never overwritten, never passed over unsaid; adopt stops
                plan.foreign.append(foreign[f])
                continue
            plan.ids[f] = draw("ID", taken)
            taken.add(plan.ids[f])
    texts = {}

    def text_of(path):
        if path not in texts:
            texts[path] = index.read(path)
        return texts[path]

    def doc_id(path):
        return index.doc_ids.get(path) or plan.ids.get(path)

    def section(doc, anchor):
        """(the SEC for the anchor in the document, or None; why not)."""
        if ANCHOR_RE.match(anchor) and anchor.startswith("sec-") and token_of(anchor) in index.entries:
            return token_of(anchor), None
        text = text_of(doc) or ""
        for n, name, sec, label in heading_anchors(text):
            if name == anchor or name == anchor.lower():
                if sec:
                    return sec, None
                if (doc, n) in plan.secs:
                    return plan.secs[(doc, n)][0], None
                if index.scope.kind(doc) != "document" or not own(doc):
                    return None, "its section cannot be anchored from here (archived, or in another repository)"
                token = draw("SEC", taken)
                taken.add(token)
                plan.secs[(doc, n)] = (token, label)
                return token, None
        return None, f"no heading of {doc} has the anchor #{anchor}"

    for src in index.files:
        if not own(src) or not src.lower().endswith((".md", ".markdown")) or posixpath.basename(src) == INDEX:
            continue
        kind = index.scope.kind(src)
        if kind != "document" and src not in AGENT_FILES:
            continue
        text = text_of(src)
        if text is None:
            continue
        for n, start, end, target in link_spans(text):
            hit = document_of(src, target, index.file_set, folders, index.subs)
            if hit is None:
                continue
            resolved, anchor = hit
            token = doc_id(resolved)
            if token is None:
                kind_of = index.scope.kind(resolved)
                why = ("archived, with no ID: an archived file is never edited" if kind_of == "archived" else
                       "in another repository with no ID yet: move that one over first" if not own(resolved) else
                       "not a document (the agent layer, the owner's notes, the sources, or exempt)")
                plan.left.append((src, n, target, why))
                continue
            if anchor:
                sec, why = section(resolved, anchor)
                if sec is None:
                    plan.left.append((src, n, target, why))
                    continue
                new = f"/{INDEX}#{anchor_of(sec)}"
            else:
                new = f"/{INDEX}#{anchor_of(token)}"
            plan.edits.setdefault(src, []).append((n, start, end, new, target))
    return index, plan


def stamp_updated(text, now):
    """The text with its frontmatter's `updated:` set to `now`; as it was when the block has none."""
    lines = text.splitlines(keepends=True)
    end = at.frontmatter_end([ln.rstrip("\r\n") for ln in lines])
    for i in range(1, end or 0):
        if re.match(r"^updated:", lines[i]):
            nl = "\r\n" if lines[i].endswith("\r\n") else "\n"
            lines[i] = f"updated: {now}{nl}"
    return "".join(lines)


def adopt_texts(index, plan, now):
    """{path: its new text}: the links rewritten, the sections anchored, the IDs written. A file whose links were
    rewritten changed what it says, so its `updated:` is stamped; an ID or an anchor alone is no edit (markdown-docs
    §1, §6)."""
    paths = set(plan.edits) | set(plan.ids) | {p for p, _ in plan.secs}
    out = {}
    for path in sorted(paths):
        text = replace_spans(index.read(path), [e[:4] for e in plan.edits.get(path, [])])
        if plan.edits.get(path):
            text = stamp_updated(text, now)
        lines = text.splitlines(keepends=True)
        for (p, n), (sec, _) in plan.secs.items():
            if p == path:
                lines[n - 1] = anchor_heading(lines[n - 1], sec)
        text = "".join(lines)
        if path in plan.ids:
            text = insert_id(text, plan.ids[path])
        out[path] = text
    return out


def adopt(root, apply, archives, exempt, out):
    index, plan = adopt_plan(root, archives, exempt)
    print(f"doc-ids adopt: {root}", file=out)
    if plan.foreign:
        # Another tool may own the field (a site generator's `id: intro`): overwriting it breaks that tool, keeping it
        # leaves a document without an ID. Only the project's owner can choose, so nothing is planned or written.
        lines = "\n  ".join(f"{path}:{n}: `id:` {value!r}" for path, n, value in plan.foreign)
        count = len(plan.foreign)
        raise Refusal(f"{count} document{'s' if count != 1 else ''} with an `id:` that is not an ID of this kit, "
                      f"which adopt never overwrites:\n  {lines}\nnothing was changed. Ask the project's owner: "
                      f"either they free the `id:` field themselves (move that value to a field of its own) and run adopt again, "
                      f"or the project does not adopt IDs and keeps its links by path")
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S+00:00")
    texts = adopt_texts(index, plan, now)
    print(f"IDs to draw: {len(plan.ids)}", file=out)
    for path, token in sorted(plan.ids.items()):
        print(f"  {path}  {token}", file=out)
    print(f"sections to anchor: {len(plan.secs)}", file=out)
    for (path, n), (sec, label) in sorted(plan.secs.items()):
        print(f"  {path}:{n}  {sec}  {label}", file=out)
    count = sum(len(v) for v in plan.edits.values())
    print(f"links to rewrite: {count} in {len(plan.edits)} file(s), each file's `updated:` stamped", file=out)
    for path in sorted(plan.edits):
        for n, _, _, new, before in sorted(plan.edits[path]):
            print(f"  {path}:{n}: {before} -> {new}", file=out)
    print(f"links left as they are: {len(plan.left)}", file=out)
    for path, n, target, why in plan.left:
        print(f"  {path}:{n}: {target}: {why}", file=out)
    has_index = (Path(root) / INDEX).is_file()
    print(f"{INDEX}: {'written again' if has_index else 'created'} at the repository's top", file=out)
    if not apply:
        print("dry run: nothing changed; the IDs are drawn again by --apply; --apply to do it", file=out)
        return 0
    dirty = [p for p in texts if at.git(root, "diff", "--name-only", "--", p).stdout.strip()]
    if dirty:
        raise Refusal(f"changes not staged in {', '.join(dirty)}: stage or commit them first, so a checkout can undo "
                      f"this run alone; nothing was written")
    for path, text in texts.items():
        (Path(root) / path).write_text(text, encoding="utf-8")
    refresh(root, create=True, archives=archives, exempt=exempt)
    print(f"applied: review with git diff; add {INDEX} with git add; git checkout undoes the rest", file=out)
    return 0


# ---------------------------------------------------------------- the command

def parser():
    def common(parser, default):
        """The options every verb shares, given before the verb or after it (`doc-ids adopt --root DIR`)."""
        parser.add_argument("--root", metavar="DIR", default=default(None),
                            help="the repository (default: the one holding the current folder)")
        parser.add_argument("--archive", metavar="DIR", action="append", default=default(None),
                            help="the archive folder, from the root; repeatable (default: archive/ at each "
                                 "repository's top)")
        parser.add_argument("--exempt", metavar="PATH", action="append", default=default([]),
                            help="a folder or a glob, from the root, whose files are not documents; repeatable")

    p = argparse.ArgumentParser(description="Documents and sections cited by identity: draw, anchor, resolve, index, "
                                            "check, and move a repository over.")
    common(p, lambda value: value)
    shared = argparse.ArgumentParser(add_help=False)
    common(shared, lambda value: argparse.SUPPRESS)  # after the verb, only what is given overrides
    sub = p.add_subparsers(dest="verb", required=True)
    s = sub.add_parser("new", parents=[shared], help="a fresh document ID; with files, written into each one's "
                                                     "frontmatter")
    s.add_argument("files", nargs="*", metavar="FILE")
    s = sub.add_parser("section", parents=[shared], help="give a heading a section ID, and print it and the link")
    s.add_argument("doc", metavar="ID", help="the document's ID")
    s.add_argument("heading", metavar="HEADING", help="the heading's text, or its anchor")
    s = sub.add_parser("where", parents=[shared], help="the path an ID names now")
    s.add_argument("token", metavar="ID", help="ID-…, SEC-…, <project>:ID-…, or a link /ID.md#id-…")
    s = sub.add_parser("index", parents=[shared], help=f"write every {INDEX} of the tree again")
    s.add_argument("--stage", action="store_true", help="add each index written to the next commit (the hook's call)")
    s.add_argument("--create", action="store_true", help=f"start {INDEX} at the repository's top when it has none")
    s = sub.add_parser("check", parents=[shared], help="the IDs' rules, as check-links runs them")
    s.add_argument("--cut", metavar="RUNG", help="the last public rung, in one repository")
    s.add_argument("--public", metavar="DIR", help="the public repository's folder, in the two-repository form")
    s.add_argument("--rung", metavar="NAME=PATH", action="append", help="place a rung elsewhere; repeatable")
    s = sub.add_parser("adopt", parents=[shared], help="an ID for every document and index links for path links; a "
                                                       "dry run first")
    s.add_argument("--apply", action="store_true", help="write; without it nothing is changed")
    return p


def main(argv=None):
    args = parser().parse_args(argv)
    out = sys.stdout
    try:
        root = at.top(args.root or ".")
        if args.verb == "new":
            if not args.files:
                print(draw("ID", load(root, args.archive, args.exempt, force=True).taken()), file=out)
                return 0
            new_ids(root, args.files, out)
            return 0
        if args.verb == "section":
            add_section(root, args.doc, args.heading, out)
            return 0
        if args.verb == "where":
            return where(root, args.token, out)
        if args.verb == "index":
            written = refresh(root, create=args.create, stage=args.stage, archives=args.archive, exempt=args.exempt)
            if not written:
                # The hook's call in a project that has not adopted IDs: nothing to write, and nothing adopted for it.
                print(f"no {INDEX} in the tree: IDs not adopted; doc-ids adopt moves a repository over, "
                      f"doc-ids index --create starts an empty index", file=out)
                return 0
            report_refresh(written, out)
            if not args.stage and at.git(root, "ls-files", "--error-unmatch", INDEX).returncode != 0:
                print(f"{INDEX} is not tracked yet, so no link through it resolves: git add {INDEX}", file=out)
            return 0
        if args.verb == "check":
            import check_links  # check-links imports this module; read at call time, not at load
            cl_args = ["--root", str(root), "--ids-only"]
            for flag, value in (("--cut", args.cut), ("--public", args.public)):
                if value:
                    cl_args += [flag, value]
            for value in args.rung or []:
                cl_args += ["--rung", value]
            for value in args.archive or []:
                cl_args += ["--archive", value]
            for value in args.exempt:
                cl_args += ["--exempt", value]
            return check_links.main(cl_args)
        if args.verb == "adopt":
            return adopt(root, args.apply, args.archive, args.exempt, out)
    except Refusal as e:
        print(f"refused: {e}", file=out)
        return 1
    except at.Usage as e:
        print(e, file=sys.stderr)
        return 2
    return 2


if __name__ == "__main__":
    sys.exit(main())
