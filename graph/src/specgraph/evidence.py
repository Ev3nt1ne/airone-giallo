"""Evidence against its record: is it stale?

An evidence node may record what it was produced from:
  a run or a test   `commit:` (the commit it ran at, quoted hex) and `paths:` (the code its result depends on, as paths
                    from the repository's top); STALE when one of those paths changed between the commit and the
                    revision read (the working tree, unless a revision is given);
  anything else     (a paper, a proof, data such as official statistics, a register, a document) `reviewed:
                    YYYY-MM-DD` and `watch: <days>`; STALE past its watch.
Which record applies is read from the fields written, never from `source`.
Stale evidence keeps its bound and stops counting: it reaches no place, measures nothing and fails nothing (the
engine). Evidence that records neither is not judged ("no record"). A run record git cannot judge here because the
history is not here (no repository, or a commit a shallow clone does not hold) is "not checkable", never an error. A
record that cannot be read (malformed), or that git shows wrong (a commit a full clone does not hold, a path that did
not exist at its commit), is W14, an error, and the evidence is then not judged either.
"""
import datetime
import re
import subprocess

RUN_FIELDS = ("commit", "paths")
REVIEW_FIELDS = ("reviewed", "watch")
COMMIT_RE = re.compile(r"^[0-9a-f]{7,40}$")


def review_dates(reviewed, watch):
    """(reviewed, due) from a date and a watch in whole days, or None where either cannot be read: a date written with
    a time, an impossible date, a watch that is a boolean, negative or not a whole number."""
    if isinstance(reviewed, datetime.datetime):
        return None
    try:
        rv = reviewed if isinstance(reviewed, datetime.date) else datetime.date.fromisoformat(str(reviewed))
    except ValueError:
        return None
    if type(watch) is not int or watch < 0:
        return None
    return rv, rv + datetime.timedelta(days=watch)


class Git:
    """git in one folder, each answer cached; (None, "") where git cannot run."""

    def __init__(self, root):
        self.root, self._cache = root, {}

    def __call__(self, *args):
        if args not in self._cache:
            try:
                r = subprocess.run(["git", "-C", str(self.root), *args], capture_output=True, text=True)
                self._cache[args] = (r.returncode, r.stdout)
            except OSError:
                self._cache[args] = (None, "")
        return self._cache[args]

    def top(self):
        code, out = self("rev-parse", "--show-toplevel")
        return out.strip() if code == 0 and out.strip() else None

    def shallow(self):
        code, out = self("rev-parse", "--is-shallow-repository")
        return code != 0 or out.strip() == "true"


def records(nodes, root=None, today=None, rev=None):
    """How each live evidence node stands against its record: {stale: {id: reason}, unchecked: {id: reason},
    unrecorded: [id], errors: [(id, message)]}. Git runs in the repository holding `root` (None: no repository, so
    every run record is not checkable); `rev` is the revision the code is read at (None: the working tree); `today`
    the date a review's watch is measured to (default: today)."""
    today = today or datetime.date.today()
    out = {"stale": {}, "unchecked": {}, "unrecorded": [], "errors": []}
    git = Git(root) if root is not None else None
    top = git.top() if git else None
    if top:
        git = Git(top)
    for n in nodes:
        if n.get("kind") != "evidence" or n.get("status", "active") == "retired":
            continue
        nid = n["id"]
        run = any(k in n for k in RUN_FIELDS)
        review = any(k in n for k in REVIEW_FIELDS)
        if not run and not review:
            out["unrecorded"].append(nid)
            continue
        if run:
            commit, paths = n.get("commit"), n.get("paths")
            if not isinstance(commit, str) or not COMMIT_RE.match(commit):
                out["errors"].append((nid, f"`commit` must be a commit's hex name, written quoted: {commit!r}"))
            elif not isinstance(paths, list) or not paths or not all(
                    isinstance(p, str) and p.strip() and not p.startswith("/") and ".." not in p.split("/")
                    for p in paths):
                out["errors"].append((nid, f"`paths` must list the code its result depends on, as paths inside the "
                                           f"repository: {paths!r}"))
            elif not top:
                out["unchecked"][nid] = "no repository here"
            else:
                code, _ = git("rev-parse", "--verify", "--quiet", commit + "^{commit}")
                if code != 0 and git.shallow():
                    out["unchecked"][nid] = f"commit {commit} is not in this clone (a shallow clone)"
                elif code != 0:
                    out["errors"].append((nid, f"`commit` {commit} is not in this repository, which is not a "
                                               "shallow clone"))
                else:
                    gone = [p for p in paths if git("cat-file", "-e", f"{commit}:{p}")[0] != 0]
                    if gone:
                        out["errors"].append((nid, f"`paths` name {', '.join(gone)}, which did not exist at "
                                                   f"{commit}"))
                    else:
                        code, changed = git("diff", "--name-only", commit, *([rev] if rev else []), "--", *paths)
                        if code != 0:
                            out["unchecked"][nid] = f"git could not compare {commit} with {rev or 'the working tree'}"
                        elif changed.strip():
                            files = changed.split()
                            out["stale"][nid] = (f"its code changed since it ran at {commit}: {', '.join(files[:3])}"
                                                 + (f" and {len(files) - 3} more" if len(files) > 3 else ""))
        if review:
            dates = review_dates(n.get("reviewed"), n.get("watch"))
            if dates is None:
                out["errors"].append((nid, "records a review and needs `reviewed: YYYY-MM-DD` (a date, no time) and "
                                           "`watch: <days>` (a whole number, zero or more)"))
                continue
            rv, due = dates
            if today > due:
                said = f"past its watch: reviewed {rv}, due {due}"
                out["stale"][nid] = out["stale"][nid] + "; " + said if nid in out["stale"] else said
    return out
