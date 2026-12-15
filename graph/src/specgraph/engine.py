"""The graph read as logic, place by place: the holding rule of the method.

On one place, an ASSERTION X holds when
    base(X)                                    a decision is chosen; an assumption taken as given or argued from its
                                               premises stands on its own; an objective, a requirement, an assumption
                                               with `support: satisfier`, and a goal hold through ONE satisfier
                                               (`satisfies`) that holds; a goal with no satisfier at all is argued
                                               from its required sub-goals on the places where such a link counts
    every premise of X holds                   (`requires`)
    every threat against X is defended         (`obstructs`; a threat is defended where one defender, `defends`, holds)
    no evidence that stands contradicts X      (`contradicts`)
    X awaits no open that misses an argument   (`awaits`; an open that misses evidence moves no outcome)
    the place is within its backing's reach    (`backs`, when X is backed: the evidence's own places, the places it
                                               measured, and those of the assertions it requires, its bridges)
An assertion that does not hold is NOT ARGUED YET when it would hold if every gap were filled: every open answered,
every assertion still without a satisfier satisfied, every threat defended, every required node absent from the place
held, every bound lifted; otherwise it FAILS. A threat never makes its target fail, and neither does a bound: only a
failing premise, the loss of every satisfier, or evidence that contradicts it does. Both readings are least fixpoints,
so an assertion supported only through itself fails; with contradictions, the pessimistic and optimistic passes
alternate to a fixed point (the well-founded reading of negation).

EVIDENCE stands where it awaits no open that misses an argument and everything it requires holds; STALE evidence (its
record says the code it ran on changed, or its review is past its watch) keeps its bound and stops counting: it still
bounds what it backs but reaches no place, its bridge included, so a claim whose only evidence is stale is not argued
yet wherever it is present; it measures nothing; and what it contradicts is at best not argued yet where the link
counts, never failed by it. A THREAT is undefended,
defended, or defended ON CREDIT (every defender that holds there is taken as given). Each assertion's KNOWLEDGE on a
place is computed: measured (backing that stands reaches it, and it awaits no open that misses evidence), given (an
assumption taken as given, a decision), argued otherwise. What holds is computed from the graph, never read from a
status.
"""
from . import evidence as evidence_records
from .graph_file import GONE
from .places import DomainError, Grid
from .schema import ASSERTIONS, verb


def grid_of(meta):
    return Grid(meta.get("axes") or [])


def node_domains(nodes, grid, errors=None):
    """{id: set of places} for every node that carries a domain; an unreadable domain is reported (W1)."""
    dom = {}
    for n in nodes:
        if "domain" in n:
            try:
                dom[n["id"]] = grid.domain(n["domain"])
            except DomainError as ex:
                if errors is not None:
                    errors.append(f"W1 {n['id']} has an unreadable domain: {ex}")
    return dom


def edge_verb(byid, e):
    """The verb an edge of the file reads as, or None (an end that is not a node, a family the method lacks)."""
    a, b = byid.get(e.get("from")), byid.get(e.get("to"))
    if a is None or b is None:
        return None
    return verb(e.get("family"), a.get("kind"), b.get("kind"))


class Logic:
    """The places are every place of the grid. A node is present on a place its domain covers (a node without a
    domain is present everywhere), and a link counts there when its source is present, its domain (its own, else its
    source's) covers the place and, but for `requires`, its target is present. A `contradicts` link counts only on its
    own places where its target is present, and on the boundaries of such a cell (evidence from one cell says nothing
    of the cell across a boundary from it)."""

    def __init__(self, meta, nodes, edges, byid, grid, dom, stale=None):
        self.byid, self.dom, self.grid = byid, dom, grid
        self.live = {n["id"] for n in nodes if n.get("status", "active") not in GONE}
        self.stale = dict(stale or {})
        self.edges = []                      # (from, verb, to, domain it counts on, its own domain or None)
        self.evidence_of, self.bridges = {}, {}   # assertion -> [(evidence, own domain)]; evidence -> [its bridges]
        satisfied, sub_goals = set(), set()
        for e in edges:
            v = edge_verb(byid, e)
            if v is None:
                continue
            a, b = e["from"], e["to"]
            try:
                own = grid.domain(e["domain"]) if e.get("domain") else None
            except DomainError:
                own = None
            d = own if own is not None else dom.get(a)
            self.edges.append((a, v, b, d, own))
            if v == "satisfies":          # any satisfier written, even one retired since: the goal is not AND-refined
                satisfied.add(b)
            if v == "requires" and self.kind(a) == "goal" and self.kind(b) == "goal":
                sub_goals.add(a)
            if a in self.live and b in self.live:
                if v == "backs" and self.kind(a) == "evidence" and self.is_assertion(b):
                    self.evidence_of.setdefault(b, []).append((a, own))
                elif v == "requires" and self.kind(a) == "evidence" and self.is_assertion(b):
                    # every assertion evidence requires is a bridge, whatever its kind or support: the evidence
                    # stands only where it holds, and reaches its places
                    self.bridges.setdefault(a, []).append(b)
        # a goal that requires sub-goals and has no satisfier is argued from them (its base is true), on the places
        # where one of those links counts (`refined_at`)
        self.and_refined = sub_goals - satisfied
        self.elements = sorted(grid.places())
        self.cells = grid.everywhere()
        self._at, self._state, self._contra = {}, {}, {}

    # ---- the nodes ----------------------------------------------------------------------------------------------
    def covers(self, d, e):
        return self.grid.covers(d, e)

    def kind(self, nid):
        return self.byid[nid].get("kind")

    def is_assertion(self, nid):
        return self.kind(nid) in ASSERTIONS

    def needs_satisfier(self, nid, e=None):
        """Is the node's base one of its satisfiers (`needs-one`)? Fixed by its kind, and by `support` on an
        assumption; a goal with no satisfier that requires sub-goals is refined into them on the places where one of
        those links counts (on e; with no place, wherever one counts)."""
        k = self.kind(nid)
        if k in ("objective", "requirement"):
            return True
        if k == "goal":
            return nid not in (self.and_refined if e is None else self.refined_at(e))
        if k == "assumption":
            return self.byid[nid].get("support") == "satisfier"
        return False

    def refined_at(self, e):
        """The goals argued from their sub-goals at e: no satisfier written, and a `requires` to a goal counts there."""
        req = self.links(e)[0]
        return {n for n in self.and_refined if any(self.kind(r) == "goal" for r in req.get(n, []))}

    def present(self, nid, e):
        return nid in self.live and (nid not in self.dom or self.covers(self.dom[nid], e))

    # ---- the links that count on a place ------------------------------------------------------------------------
    def at(self, e):
        """The nodes present at e and the links that count there, by verb."""
        if e not in self._at:
            present = {n for n in self.live if self.present(n, e)}
            rel = {}
            for frm, v, to, d, _ in self.edges:
                if v == "contradicts" and d is not None:
                    own = {x for x in d if to not in self.dom or self.covers(self.dom[to], x)}
                    if not self.covers(own, e) or (e in self.cells and e not in own):
                        continue
                if frm in present and (d is None or self.covers(d, e)) and (v == "requires" or to in present):
                    rel.setdefault(v, []).append((frm, to))
            self._at[e] = (present, rel)
        return self._at[e]

    def links(self, e):
        """(requires, satisfiers, waiting, unmeasured) at e: what each node requires; what satisfies each node; the
        nodes that await an open missing an argument; those that await an open missing evidence."""
        _, rel = self.at(e)
        req, sat = {}, {}
        for frm, to in rel.get("requires", []):
            req.setdefault(frm, []).append(to)
        for frm, to in rel.get("satisfies", []):
            sat.setdefault(to, []).append(frm)
        waiting, unmeasured = set(), set()
        for frm, to in rel.get("awaits", []):
            (unmeasured if self.byid[to].get("missing") == "evidence" else waiting).add(frm)
        return req, sat, waiting, unmeasured

    def threats(self, e):
        """(obstructs, defenders) at e: the threats against each node present there, and each threat's defenders."""
        _, rel = self.at(e)
        obs, dfd = {}, {}
        for frm, to in rel.get("obstructs", []):
            obs.setdefault(to, []).append(frm)
        for frm, to in rel.get("defends", []):
            dfd.setdefault(to, []).append(frm)
        return obs, dfd

    def contradictions(self, e):
        """{assertion: [evidence]}: the `contradicts` links that count at e, stale evidence's included (`solve` reads
        a stale contradiction as one whose standing is not argued yet: it keeps its target from holding, never fails
        it)."""
        _, rel = self.at(e)
        con = {}
        for frm, to in rel.get("contradicts", []):
            if self.is_assertion(to):
                con.setdefault(to, []).append(frm)
        return con

    def reaches(self, x, e, own=None):
        """Does evidence x reach e: x, or an assertion x requires (its bridge), is present at e,
        within the link's own domain where it has one. Staleness is read by `bounded`: stale evidence reaches no
        place."""
        if own is not None and not self.covers(own, e):
            return False
        return self.present(x, e) or any(self.present(a, e) for a in self.bridges.get(x, []))

    def bounded(self, e, dropped=frozenset()):
        """{assertion: [its evidence]} for the assertions present at e that are backed and that none of their
        backing reaches while it counts (not stale, and not in `dropped`, which --what-if uses for changed evidence).
        Stale evidence keeps its bound and reaches no place: a claim whose only backing is stale is bounded on every
        place it is present."""
        out = {}
        for n, xs in self.evidence_of.items():
            if self.present(n, e) and not any(x not in dropped and x not in self.stale and self.reaches(x, e, own)
                                              for x, own in xs):
                out[n] = sorted({x for x, _ in xs})
        return out

    # ---- the holding rule ---------------------------------------------------------------------------------------
    def solve(self, e, forced=frozenset(), unbounded=False, lenient=False):
        """(holds, possible, sure, maybe) at e, with the `forced` assertions made to fail, the `forced` threats left
        undefended and the `forced` evidence made not to stand and to stop counting. `possible` is what holds or is
        not argued yet; `sure` maps each assertion to the contradicting evidence that stands there, `maybe` to the
        contradicting evidence that would stand were every gap filled. Stale evidence is never sure, so it fails
        nothing, and is maybe where it would stand, so what it contradicts is at best not argued yet.

        A contradicted assertion cannot hold where contradicting evidence might stand, and cannot even be possible
        where some stands. Whether evidence stands depends on what it requires, which may depend on other
        contradictions, so the passes alternate: `holds` with every assertion blocked that the last `possible` might
        contradict, `possible` with every one blocked that the last `holds` surely contradicts; `holds` only grows and
        `possible` only shrinks, so the rounds end. With no contradiction counting at e it is one round. A bounded
        assertion is kept out of the pessimistic pass only (at best not argued yet); `unbounded` reads the graph as if
        evidence bounded nothing. `lenient` returns, instead, the set that one more pessimistic pass holds once the
        rounds end, with nothing bounded and only the contradictions that surely stand blocking: what would hold were
        no evidence to hold anything back (`held_back`)."""
        present, _ = self.at(e)
        req, sat, waiting, _ = self.links(e)
        obs, dfd = self.threats(e)
        con = self.contradictions(e)
        assertions = {n for n in present if self.is_assertion(n)}
        bound = frozenset() if unbounded else frozenset(self.bounded(e, forced))
        refined = self.refined_at(e)

        def needs_satisfier(n):
            return n not in refined if self.kind(n) == "goal" else self.needs_satisfier(n)

        def defended(x, h):
            return x not in forced and x not in waiting and any(d in h for d in dfd.get(x, []))

        def fix(optimistic, blocked):
            h = set()
            changed = True
            while changed:
                changed = False
                for n in assertions - h - forced - blocked:
                    if n in waiting and not optimistic:
                        continue
                    if not all(r in h or (optimistic and r not in present) for r in req.get(n, [])):
                        continue
                    if needs_satisfier(n) and not (any(s in h for s in sat.get(n, []))
                                                    or (optimistic and not sat.get(n))):
                        continue
                    # a threat withholds support, never refutes: it is read in the pessimistic pass only
                    if not optimistic and not all(defended(x, h) for x in obs.get(n, [])):
                        continue
                    h.add(n)
                    changed = True
            return h

        # stale evidence never surely stands (it falsifies nothing) and may stand (what it contradicts is at best not
        # argued yet)
        def standing(h, optimistic):
            return {n: [x for x in xs if x not in forced
                        and (optimistic or (x not in waiting and x not in self.stale))
                        and all(r in h or (optimistic and r not in present) for r in req.get(x, []))]
                    for n, xs in con.items()}

        if not con:
            if lenient:
                return fix(False, frozenset())
            return fix(False, bound), fix(True, frozenset()), {}, {}
        holds = set()
        while True:
            sure = standing(holds, False)
            possible = fix(True, {n for n, xs in sure.items() if xs})
            maybe = standing(possible, True)
            new = fix(False, {n for n, xs in maybe.items() if xs} | bound)
            if new == holds:
                break
            holds = new
        if lenient:
            return fix(False, {n for n, xs in sure.items() if xs})
        return holds, possible, {n: xs for n, xs in sure.items() if xs}, {n: xs for n, xs in maybe.items() if xs}

    def state(self, e, forced=frozenset()):
        """(holds, not argued yet) at e over the assertions present there."""
        holds, possible, _, _ = self.solve(e, forced)
        return holds, possible - holds

    def _states(self, e):
        if e not in self._state:
            h, p, sure, maybe = self.solve(e)
            self._state[e] = (h, p - h)
            self._contra[e] = (sure, maybe)
        return self._state[e]

    def held_back(self, e):
        """The assertions not argued yet at e that their own evidence holds back there: each is beyond the reach of
        its backing at e, or contradicted by evidence that is stale or whose standing is not argued yet, and would hold
        at e were no evidence to bound it or hold it back (`solve`'s `lenient` reading). One that something else also
        keeps from holding (no satisfier, an undefended threat, an open) is not held back by its evidence alone, and
        is not listed."""
        _, unargued = self._states(e)
        _, maybe = self._contra[e]
        own = {n for n in unargued if n in self.bounded(e) or maybe.get(n)}
        return own & self.solve(e, lenient=True) if own else set()

    def contradicted(self, nid, e):
        """(sure, maybe) for an assertion at e: the contradicting evidence that stands there, and the contradicting
        evidence whose standing is not argued yet there, stale evidence among it."""
        self._states(e)
        sure, maybe = self._contra[e]
        s = sorted(sure.get(nid, []))
        return s, sorted(x for x in maybe.get(nid, []) if x not in s)

    # ---- what the engine says of one node on one place ----------------------------------------------------------
    def standing_of(self, x, e):
        """Evidence on a place where it is present: 'stale', 'stands' or 'does not stand'."""
        if x in self.stale:
            return "stale"
        h, _ = self._states(e)
        req, _, waiting, _ = self.links(e)
        return "stands" if x not in waiting and all(r in h for r in req.get(x, [])) else "does not stand"

    def outcome(self, nid, e):
        """On e: an assertion 'holds', is 'not argued yet' or 'fails'; a threat is 'defended', 'defended on credit'
        or 'undefended'; evidence 'stands', 'does not stand' or is 'stale'; None for an open, and where the node is
        not present."""
        if not self.present(nid, e):
            return None
        if self.is_assertion(nid):
            h, u = self._states(e)
            return "holds" if nid in h else "not argued yet" if nid in u else "fails"
        k = self.kind(nid)
        if k == "threat":
            held, _ = self.defence(nid, e)
            if not held:
                return "undefended"
            return "defended on credit" if all(self.knowledge(d, e) == "given" for d in held) else "defended"
        if k == "evidence":
            return self.standing_of(nid, e)
        return None

    def backing_stands(self, x, own, e):
        """Does evidence x, which backs a node, stand at e and reach it: not stale; within reach; standing where it
        is present, or, where only its bridge is, the bridge holding there and the evidence standing on every place
        of its own (a bridge carries a result; it never makes evidence that stands nowhere count)."""
        if x in self.stale or not self.reaches(x, e, own):
            return False
        if self.present(x, e):
            return self.standing_of(x, e) == "stands"
        return self.stands_wherever_present(x) and \
            any(self.present(a, e) and self.outcome(a, e) == "holds" for a in self.bridges.get(x, []))

    def stands_wherever_present(self, x):
        """Does evidence x stand on every place it is present, and is it present on one at least?"""
        own = [p for p in self.elements if self.present(x, p)]
        return bool(own) and all(self.standing_of(x, p) == "stands" for p in own)

    def knowledge(self, nid, e):
        """How an assertion is known at e: 'measured', 'given' or 'argued'; None where it is absent or not an
        assertion."""
        if not self.present(nid, e) or not self.is_assertion(nid):
            return None
        _, _, _, unmeasured = self.links(e)
        if nid not in unmeasured and any(self.backing_stands(x, own, e) for x, own in self.evidence_of.get(nid, [])):
            return "measured"
        n = self.byid[nid]
        if n.get("kind") == "decision" or (n.get("kind") == "assumption" and n.get("support") == "given"):
            return "given"
        return "argued"

    def why_not(self, nid, e):
        """What keeps an assertion from holding at e, one phrase each; empty where it holds or is absent."""
        if not self.is_assertion(nid) or self.outcome(nid, e) in (None, "holds"):
            return []
        req, sat, waiting, _ = self.links(e)
        out = []
        sure, maybe = self.contradicted(nid, e)
        if sure:
            out.append(f"contradicted by {', '.join(sure)}")
        for x in maybe:
            if x in self.stale:
                out.append(f"contradicted by {x}, which is stale: it fails nothing, and holds this back until it is "
                           "renewed or retired")
                continue
            why = "it awaits an open here" if x in waiting \
                else "what it requires is not argued yet here"
            out.append(f"contradicted by {x} if it stands ({why})")
        bound = self.bounded(e).get(nid)
        if bound:
            out.append("beyond its evidence here: " + "; ".join(
                f"{x} is stale, so it reaches no place until it is renewed or retired" if x in self.stale else
                f"{x} does not reach this place, nor does a bridge it requires" for x in bound))
        if nid in waiting:
            qs = sorted(to for frm, to in self.at(e)[1].get("awaits", [])
                        if frm == nid and self.byid[to].get("missing") != "evidence")
            out.append(f"awaits {', '.join(qs)}")
        for r in req.get(nid, []):
            o = self.outcome(r, e)
            if o not in ("holds", None):
                out.append(f"requires {r} ({o})")
        for r in self.required_absent(nid, e):
            out.append(f"requires {r}, not stated for this place")
        for r in self.required_gone(nid, e):
            out.append(f"requires {r}, which is {self.byid[r].get('status')}")
        if self.needs_satisfier(nid, e):
            s = sat.get(nid, [])
            if not s:
                out.append("no satisfier yet")
            elif not any(self.outcome(x, e) == "holds" for x in s):
                out.append("no satisfier holds (" + ", ".join(f"{x} {self.outcome(x, e)}" for x in sorted(s)) + ")")
        obs, dfd = self.threats(e)
        for x in sorted(obs.get(nid, [])):
            held, other = self.defence(x, e)
            if not held:
                if x in waiting:
                    out.append(f"obstructed by {x}, whose defence awaits an open")
                elif not dfd.get(x):
                    out.append(f"obstructed by {x}, no defender yet")
                else:
                    out.append(f"obstructed by {x}, no defender holds ({', '.join(other)})")
        return out

    def required_absent(self, nid, e):
        """What nid requires that is not stated for e (the link counts there, its target is absent)."""
        return [to for frm, v, to, d, _ in self.edges
                if frm == nid and v == "requires" and self.present(nid, e) and (d is None or self.covers(d, e))
                and not self.present(to, e) and to in self.live]

    def required_gone(self, nid, e):
        """What nid requires at e that is retired: never read as logic, so never held."""
        return [to for frm, v, to, d, _ in self.edges
                if frm == nid and v == "requires" and self.present(nid, e) and (d is None or self.covers(d, e))
                and to in self.byid and to not in self.live]

    def defence(self, nid, e):
        """(defenders that hold at e, the other defenders there with their outcome) for a threat; none hold where
        the threat awaits an open."""
        _, rel = self.at(e)
        _, _, waiting, _ = self.links(e)
        ds = sorted(frm for frm, to in rel.get("defends", []) if to == nid)
        h, _ = self._states(e)
        held = [] if nid in waiting else [d for d in ds if d in h]
        return held, [f"{d} {self.outcome(d, e)}" for d in ds if d not in held]

    # ---- the cascade --------------------------------------------------------------------------------------------
    def what_if(self, starts, elements=None):
        """What changing `starts` does, per place. An assertion is made to fail; a threat's defence is set aside;
        evidence is made not to stand and stops counting (what it contradicts is freed of it, what it alone reaches
        falls to not argued yet, what else rests on it is flagged); for an open, what awaits it is flagged. Returns
        {section: {node: {reason: places}}} with the sections fails (stop holding, and fail), unargued (stop holding,
        and are not argued yet: a hole, never a failure), warned (still hold on fewer legs),
        flagged, lifted (come to hold, or to be not argued yet, where they did not), before (reached, but not holding
        there before the change) and start (where a start node itself did not hold, or a threat was undefended)."""
        found = {k: {} for k in ("fails", "unargued", "warned", "flagged", "lifted", "before", "start")}

        def put(section, nid, reason, e):
            found[section].setdefault(nid, {}).setdefault(reason, set()).add(e)

        rank = {"fails": 0, "not argued yet": 1, "holds": 2}

        def read(n, h, u):
            return "holds" if n in h else "not argued yet" if n in u else "fails"

        for e in elements or self.elements:
            present, rel = self.at(e)
            s = {n for n in starts if n in present}
            if not s:
                continue
            forced = frozenset(n for n in s if self.is_assertion(n) or self.kind(n) in ("threat", "evidence"))
            h0, p0, sure0, maybe0 = self.solve(e)
            h1, p1, sure1, maybe1 = self.solve(e, forced)
            bounded0, bounded1 = self.bounded(e), self.bounded(e, forced)
            u0, u1 = p0 - h0, p1 - h1
            req, sat, waiting, _ = self.links(e)
            obs, dfd = self.threats(e)
            lost = (h0 - h1) | (forced & h0)

            def defended_in(x, h):
                return x not in forced and x not in waiting and any(d in h for d in dfd.get(x, []))

            def defended_before(x):
                return x not in waiting and any(d in h0 for d in dfd.get(x, []))

            for n in sorted(s):
                if self.is_assertion(n) and n not in h0:
                    put("start", n, "fails there already" if n not in u0 else "not argued yet there", e)
                elif self.kind(n) == "threat" and not defended_before(n):
                    put("start", n, "undefended there already", e)

            deps = {}
            for frm, to in rel.get("requires", []):
                deps.setdefault(to, set()).add(frm)
            for frm, to in rel.get("satisfies", []):
                deps.setdefault(frm, set()).add(to)
            for target, xs in obs.items():
                for x in xs:
                    deps.setdefault(x, set()).add(target)
                    for d in dfd.get(x, []):
                        deps.setdefault(d, set()).add(target)
            reached, todo = set(), list(forced)
            while todo:
                for d in deps.get(todo.pop(), ()):
                    if d not in reached and d not in forced and d not in h1:
                        reached.add(d)
                        todo.append(d)

            for n in sorted((h0 - h1) - forced):
                sec = "unargued" if n in u1 else "fails"
                gone = [r for r in req.get(n, []) if r in lost]
                bared = [x for x in obs.get(n, []) if defended_before(x) and not defended_in(x, h1)]
                if gone:
                    r = gone[0]
                    put(sec, n, f"requires {r}" + ("" if r in s else " (now not argued yet)" if r in u1
                                                         else " (failed)"), e)
                elif bared:
                    x = bared[0]
                    why = "its defence set aside" if x in forced else \
                        f"defender {', '.join(sorted(d for d in dfd.get(x, []) if d in lost))} lost"
                    put(sec, n, f"obstructed by {x}: {why}"
                                    + ("; left, not argued yet" if any(d in u1 for d in dfd.get(x, [])) else ""), e)
                elif set(maybe1.get(n, [])) - set(maybe0.get(n, [])):
                    xs = sorted(set(maybe1[n]) - set(maybe0.get(n, [])))
                    put(sec, n, f"contradicted by {', '.join(xs)}, which "
                                    + ("stands now" if set(xs) & set(sure1.get(n, [])) else "may stand now"), e)
                elif n in bounded1 and n not in bounded0:
                    put(sec, n, f"its evidence {', '.join(sorted(set(bounded1[n]) & forced))} changed: beyond "
                                    f"what its other evidence reaches", e)
                elif n in u1:
                    put(sec, n, "no satisfier holds; what is left is not argued yet", e)
                else:
                    put(sec, n, "UNSATISFIED — every satisfier lost ("
                                    + ", ".join(sorted(x for x in sat.get(n, []) if x in lost)) + ")", e)
            for n in sorted(reached - s - (h0 - h1)):
                if self.is_assertion(n) and n not in h0:
                    put("before", n, "fails there already" if n not in u0 else "not argued yet there", e)
            if rel.get("contradicts"):
                # a contradiction that comes to stand fails what was not argued yet, through a node the change freed,
                # which the walk above never crosses: such a node is found by its outcome
                for n in sorted((u0 - p1) - s - reached):
                    xs = sorted(set(maybe1.get(n, [])) - set(maybe0.get(n, [])))
                    if xs:
                        put("fails", n, f"contradicted by {', '.join(xs)}, which "
                                        + ("stands now" if set(xs) & set(sure1.get(n, [])) else "may stand now")
                                        + " (not argued yet before)", e)
                    else:
                        put("before", n, "not argued yet there", e)
            for n in sorted(h1 - forced):
                legs = [x for x in sat.get(n, []) if x in lost]
                if legs:
                    kept = sorted(x for x in sat[n] if x in h1)
                    put("warned", n, f"satisfier {', '.join(legs)} lost (others remain: {', '.join(kept)})", e)
            for t, ds in sorted(dfd.items()):
                legs = [d for d in ds if d in lost]
                if legs and t not in forced and t not in waiting:
                    kept = sorted(d for d in ds if d in h1)
                    if kept:
                        put("warned", t, f"defender {', '.join(legs)} lost (others remain: {', '.join(kept)})", e)
                    else:
                        open_ = sorted(d for d in ds if d in u1)
                        left = f"; left, not argued yet: {', '.join(open_)}" if open_ else ", none remains"
                        put("flagged", t, f"UNDEFENDED — defender {', '.join(legs)} lost{left}", e)
            changed = {n for n in s if not self.is_assertion(n) and self.kind(n) != "threat"} | lost
            sunk = {frm for frm, to in rel.get("requires", []) if to in lost and not self.is_assertion(frm)}
            for frm, to in rel.get("requires", []):
                if frm in sunk and to in lost:
                    put("flagged", frm, f"rests on {to}, lost", e)
            for x, n in rel.get("backs", []):
                if (x in changed or x in sunk) and n not in forced and (n in h1 or n in u0):
                    put("flagged", n, f"evidence {x} lost", e)
            for frm, to in rel.get("awaits", []):
                # changed evidence is in `forced` only so that it stops standing; it is still flagged for its open
                if to in s and (frm not in forced or self.kind(frm) == "evidence"):
                    put("flagged", frm, f"awaits {to}, which changed: re-review", e)
            # a change can free an assertion: evidence that contradicted it stops standing, or what it rests on is
            # freed. Nothing fails through this; it is listed for the re-review the change owes
            lifted = set()
            for n in sorted((p1 - forced) - h0):
                o0, o1 = read(n, h0, u0), read(n, h1, u1)
                if rank[o1] <= rank[o0]:
                    continue
                lifted.add(n)
                gone = sorted((set(sure0.get(n, [])) - set(sure1.get(n, [])))
                              | (set(maybe0.get(n, [])) - set(maybe1.get(n, []))))
                put("lifted", n, f"{o0} -> {o1}: " + (f"contradiction by {', '.join(gone)} lifted" if gone
                                                     else "rests on what the change lifted"), e)
            for frm, to in rel.get("contradicts", []):
                stopped = frm in sure0.get(to, []) and frm not in sure1.get(to, [])
                if (frm in s or stopped) and to not in lifted and to not in forced:
                    put("flagged", to, f"contradicted by {frm}, which "
                                       + ("changed" if frm in s else "no longer stands") + ": re-review", e)
        return found


def build_indexes(nodes, edges):
    """(byid, out, inc): each node by its ID; each node's outgoing (family, to) and incoming (family, from) links."""
    byid = {n["id"]: n for n in nodes}
    out, inc = {}, {}
    for e in edges:
        out.setdefault(e["from"], []).append((e.get("family"), e["to"]))
        inc.setdefault(e["to"], []).append((e.get("family"), e["from"]))
    return byid, out, inc


def read_as_logic(meta, nodes, edges, root=None, today=None, rev=None):
    """The Logic of a graph file, for tools that only read it; the schema's findings are dropped. Evidence is judged
    stale against the repository holding `root` (None: run records are not checkable) at `rev` (None: the working
    tree), on `today` (default: the date today)."""
    byid, _, _ = build_indexes(nodes, edges)
    grid = grid_of(meta)
    stale = evidence_records.records(nodes, root, today, rev)["stale"]
    return Logic(meta, nodes, edges, byid, grid, node_domains(nodes, grid), stale)
