"""The method's fixed vocabulary: the eight kinds, their attributes, the four link families and the verb each link
reads as. A project's profile may leave out kinds and rows of the families (its `meta`), never add one.

A link is stored by its family, `{from: X, family: F, to: Y}`, and its verb is derived from the family and the kinds
at its two ends, never stored:

    needs-all   to an `open`: awaits (from an assertion, or from evidence, whose standing is then at best not argued
                yet while the open misses an argument); to anything else: requires
    needs-one   satisfies
    bounds      backs
    attacks     from a threat: obstructs; from evidence: contradicts; from footing to a threat: defends

The families' rows in `meta.families` say which kinds each family may join. A row's ends are lists of tokens: a kind;
`assertion` (objective, goal, requirement, decision, assumption); `footing` (requirement, decision, assumption); or
`assumption.agent` / `assumption.world`, an assumption by its `about`.
"""

KINDS = ("objective", "goal", "requirement", "decision", "assumption", "threat", "evidence", "open")
ENDS = ("objective", "goal")
FOOTING = ("requirement", "decision", "assumption")
ASSERTIONS = ENDS + FOOTING
FAMILIES = ("needs-all", "needs-one", "bounds", "attacks")
VERBS = ("requires", "awaits", "satisfies", "backs", "obstructs", "contradicts", "defends")
STATUSES = ("active", "candidate", "retired")          # declared, never truth

# attribute -> (the kinds that carry it, the values it may take, or None for free text)
ENUMS = {
    "about": ("assumption", ("agent", "world")),
    "settleable": ("assumption", ("falsifiable", "trust")),
    "support": ("assumption", ("given", "premises", "satisfier")),
    "missing": ("open", ("argument", "evidence")),
}
# the other attributes, each with the kinds that carry it. An evidence's `source` says what kind of measurement or
# record it is, one of SOURCES (no tool reads which: how evidence goes stale is read from its record). Its `stand_in`
# names the stand-in it was measured on, when that is not the places it reports on; W6 then asks for a bridge
CARRIED = {
    "reviewed": ("assumption", "evidence"),
    "watch": ("assumption", "evidence"),
    "source": ("evidence",),
    "stand_in": ("evidence",),
    "commit": ("evidence",),
    "paths": ("evidence",),
    "home": ("open",),
}
SOURCES = ("test", "run", "paper", "proof", "data", "record", "document", "other")
# the carried attributes whose value is one of a closed list; a value outside it, on the kind that carries the
# attribute, is an error (W10), as for ENUMS
CLOSED = {"source": SOURCES}
# fields the method renamed, each with its new name: the old one is a field the method does not know (W10), and is
# never read as the new one
RENAMED = {"system": "stand_in"}
# the fields any node may carry, whatever its kind
COMMON_FIELDS = ("id", "kind", "statement", "fingerprint", "where", "domain", "status", "retired_by")
# every field the method knows on a node; another on a live node is an error (W10), since no tool reads it
NODE_FIELDS = COMMON_FIELDS + tuple(ENUMS) + tuple(CARRIED)
# what the method asks each kind to state; a missing one is a light warning (W10), a value outside ENUMS an error
REQUIRED = {
    "assumption": ("about", "settleable", "support"),
    "evidence": ("source",),
    "open": ("missing",),
}


def verb(family, from_kind, to_kind):
    """The verb a link reads as, from its family and the kinds at its ends; None where the method gives none."""
    if family == "needs-all":
        return "awaits" if to_kind == "open" else "requires"
    if family == "needs-one":
        return "satisfies"
    if family == "bounds":
        return "backs"
    if family == "attacks":
        if from_kind == "threat":
            return "obstructs"
        if from_kind == "evidence":
            return "contradicts"
        if to_kind == "threat":
            return "defends"
    return None


def matches(token, node):
    """Does a row token name this node? A qualified token (`assumption.agent`) also matches an assumption whose
    `about` is missing or unreadable: that is W10's to report, not the family's."""
    k = node.get("kind")
    if token == k or (token == "assertion" and k in ASSERTIONS) or (token == "footing" and k in FOOTING):
        return True
    if "." in token:
        kind, about = token.split(".", 1)
        return k == kind and (node.get("about") == about or node.get("about") not in ("agent", "world"))
    return False


def row_allows(row, a, b):
    return any(matches(t, a) for t in row.get("from") or []) and any(matches(t, b) for t in row.get("to") or [])


def family_allows(meta, family, a, b):
    """Is a link of this family from node a to node b one of the profile's rows?"""
    rows = (meta.get("families") or {}).get(family)
    return isinstance(rows, list) and any(isinstance(r, dict) and row_allows(r, a, b) for r in rows)


def kinds_in(meta):
    """The kinds a profile uses: `meta.kinds`, every kind when it names none."""
    ks = meta.get("kinds")
    return [k for k in ks if k in KINDS] if isinstance(ks, list) else list(KINDS)
