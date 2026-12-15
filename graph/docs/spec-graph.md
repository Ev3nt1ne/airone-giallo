# The specification graph: rules

This document states the rules of the graph: what a node is, what the links mean, how the engine decides what holds
and where, what a change does, and what the lint checks. Each rule carries one sentence of reason. The tools follow
this document; where they disagree, one of them is wrong. It describes the graph file's format version 2; §15 says how
a version 1 file is converted, and the change note at the end what changed.

## 1. What the graph is for

The graph is a formal store of a project's truths and of what each one depends on, including what is now known to be
false. *A claim can be checked in the graph; in prose it can only be re-read.* The documents carry the reasoning and
the prose; a conflict between a document and the graph is a review, never a silent edit of either.

The graph is not a log of discussion, a history (git is one), a replacement for the documents, complete by
construction, or a reassurance: *an output that can never change is no check.* A rule that costs more than the errors
it catches goes. A project keeps **one graph**; each objective is a root, and roots may share nodes. *Two graphs of one
project disagree about the nodes they share, and nothing tells which is current.*

## 2. The graph file

The graph lives in one YAML file, `graph.yml` by default, with three parts:

- `meta`: the schema, with `version: 2`. Every project-specific value the tools need is here: the ID prefixes, the
  kinds a profile uses, the link families and the kinds each may join, the axes, how `where` is resolved, the
  exemptions. *The tools carry no project's vocabulary, so the same code serves any project.*
- `nodes`: one line per node, in YAML flow style. *One line per entry keeps diffs readable and lets the batch tool
  edit an entry without rewriting the file.*
- `edges`: one line per edge, `{from: X, family: F, to: Y}`, optionally with `domain` and `why`.

The graph file is the only place an ID is allocated: an ID not in it does not exist. IDs are never renumbered and
never reused; a node that is withdrawn keeps its line with status `retired`. *A reference written anywhere else must
keep meaning the same thing.*

An ID is an address: a prefix from `meta.prefixes` (by default `OBJ`, `GOAL`, `REQ`, `DEC`, `ASM`, `ATK`, `EVD`,
`OPEN`), a dash, and two or three digits (`meta.id_digits`), or a lowercase slug for the prefixes in
`meta.slug_prefixes` (`DEC-daylight`). No rule but the ID grammar reads a prefix. *What a node is belongs to its kind,
which can be corrected without renaming anything.*

## 3. Terms

| Term | Meaning |
| :--- | :--- |
| **assertion** | a node that is true or not on each place: an objective, a goal, a requirement, a decision, an assumption |
| **end** | an assertion wanted for itself: an objective or a goal |
| **footing** | an assertion other nodes can stand on: a requirement, a decision, an assumption |
| **place** | where a node is asserted to hold (§9); a project without axes has one place, `all` |
| **premise** | a node that another `requires`: all of a node's premises must hold for it to hold |
| **satisfier** | a node that `satisfies` another: one satisfier that holds is enough for the other's base |
| **backing** | evidence that `backs` an assertion |
| **bridge** | an assertion that evidence `requires`: it carries the evidence beyond the places it measured (§5.2) |
| **attacker** | a threat that `obstructs` a node, or evidence that `contradicts` one |
| **defender** | a footing assertion that `defends` a threat |
| **gap** | an `open` node that an assertion `awaits` |
| **outcome** | what the engine computes for an assertion on a place: holds, not argued yet, or fails (§6) |
| **knowledge state** | how an assertion is known on a place: given, argued, or measured (§4.2) |
| **on credit** | holding because something is taken as given, neither argued nor measured: the knowledge state *given* (an assumption with `support: given`, a decision with no backing that stands); a defence is on credit when every defender that holds there is *given*. A requirement or a goal with no backing is *argued*, not on credit |

*Premise, satisfier, backing, attacker and defender are roles a node plays on one link, never kinds: the same
requirement may be a premise of one node and the defender of a threat.*

## 4. A node

A node is **one proposition, written as one sentence**. *Two claims in one node cannot be supported, attacked or
withdrawn separately.* Split a node when its parts would be read apart: they hold on different places, each needs its
own support, or a threat or a gap bears on one part only. A proposition enters the graph only if something downstream
would change were it to flip. *A node nothing could rest on is bookkeeping, and bookkeeping goes stale.*

A node needs a **purpose**, what it serves, and a **footing**, what it stands on. *Without a purpose a node is
noise; without a footing it is unsupported, and an absent footing must never read as a pass.*

### 4.1 The kinds

The kinds are eight, fixed by the method; a project never adds its own. *A kind of one project's own makes its graph
unreadable to the shared tools, and the graphs of two projects drift apart.*

| Group | Kind | What it is | Attributes |
| :--- | :--- | :--- | :--- |
| ends | `objective` | why the project exists; a root; it carries no places | — |
| | `goal` | something wanted that several parties bring about together | — |
| footing, ours | `requirement` | something wanted that the system we build brings about | — |
| | `decision` | a choice the project made | — |
| footing, not ours | `assumption` | something we rely on and do not control | `about`, `settleable`, `support` (§4.3) |
| change truth | `threat` | what an adversary or the world may do against what we want | — |
| | `evidence` | something outside our reasoning that tells how things are | `source`, `stand_in` if measured on a stand-in, the record (§4.3) |
| gap marker | `open` | a known missing piece | `missing`, `home` (§4.3) |

- **A technical means toward a target is a decision, never a requirement.** *It is wanted only for what it achieves,
  and it should be replaceable without touching the target.*
- **An assumption is about an agent if someone can act to make it false, about the world if no one can.** *Only an
  agent's behaviour can be attacked by a threat or brought about by our decisions (incentives); the world is shown
  false by evidence alone.* An adversary is an agent.
- **Evidence is any measurement or record**: a test, a run, a paper, a proof, data such as official statistics, a
  register, a document. *What makes it evidence is that it tells how things are from outside our reasoning, not the
  way it was taken; the way it was taken decides only how it goes stale (§5.3).*
- **A test that ran is evidence; a test still to write is an `open`, `missing: evidence`.** *A planned test checks
  nothing yet, and counting it as a check reads a promise as a measurement.*
- **Justifications and records are not nodes.** A decision's reason is its links, and its prose lives in the
  documents; a lesson, a milestone or a project risk is a document, which cites nodes by ID. *A node nothing can rest
  on and that computes nothing is a second copy of the documents, edited once.* A gate's or a milestone's exit is
  not a node either: its criteria stay in the plan, and the graph holds the claims they point to (§16).

### 4.2 What is computed

The engine computes, on each place:

- an assertion's **outcome**: holds, not argued yet, or fails (§6);
- a threat's **defence**: defended, defended on credit, or undefended;
- evidence's **standing**: stands, does not stand, or stale (§5.3);
- an assertion's **knowledge state**: **given** (an assumption with `support: given`, or a decision with no backing
  that stands), **measured** (backing that stands reaches the place, and the assertion awaits no `missing: evidence`
  gap there), **argued** otherwise.

| Kind | Outcome on a place | Knowledge states it can take |
| :--- | :--- | :--- |
| objective | one outcome, for it has no places | argued |
| goal, requirement | holds / not argued yet / fails | argued, measured |
| decision | holds / not argued yet / fails | given (chosen), measured |
| assumption | holds / not argued yet / fails | given, argued, measured |
| threat | defended / defended on credit / undefended | — |
| evidence | stands / does not stand / stale | — |
| open | live, until it is retired when answered | — |

*A declared truth can disagree with the graph and a computed one cannot*, so only *given* is declared, with the date
it was last confirmed and how long it may go unchecked. The knowledge state changes over a node's life; the kind does
not. It is printed beside every outcome: where the assertion holds it says how it is known, where it does not, how it
would be known once it held (`not argued yet, argued`). *The outcome says whether; the knowledge state says on what.*

### 4.3 Attributes

| Field | On | Values | Why |
| :--- | :--- | :--- | :--- |
| `about` | assumption | `agent` or `world` | it decides whether threats or only evidence can make the assumption false (§4.1) |
| `settleable` | assumption | `falsifiable` (some evidence could settle it) or `trust` (nothing can) | an assumption nothing can settle is held on trust forever, and the reader should see which ones are |
| `support` | assumption | `given`; `premises` (derived from what it requires); `satisfier` (brought about by decisions: `about: agent` only) | an assumption may be taken as given, derived, or brought about; the engine reads which |
| `reviewed`, `watch` | assumption with `support: given`; evidence not produced by the project's code (a paper, a proof, data, a record) | a date `YYYY-MM-DD`; a number of days | what is taken as given decays silently, and a date makes the decay visible |
| `source` | evidence | what kind of measurement or record it is: `test`, `run`, `paper`, `proof`, `data`, `record`, `document` or `other` | the reader sees how it was taken, and a closed list reads the same in every graph and catches a misspelt value (W10), while `other` takes what fits none; no tool reads which value, since how evidence goes stale is read from its record |
| `stand_in` | evidence measured on a stand-in, optional | the stand-in it was measured on (a test bench, a simulator, a model, a sample of another population), when that is not the places it reports on | a figure measured on a stand-in says something about the places only through a bridge that says so (§5.2, W6) |
| `commit`, `paths` | evidence from a test or a run, optional | the commit it ran on (quoted); the paths of the code its result depends on | the engine can then tell when the code under a result changed |
| `missing` | open | `argument` or `evidence` | a missing argument leaves its assertion unargued; missing evidence only leaves it unmeasured |
| `home` | open, optional | the plan item that will answer it | a gap with no home is answered by nobody |

The other kinds' base is fixed by the kind and is not written: an objective and a requirement must be brought about
by a satisfier; a goal too, unless it is refined into sub-goals that are all needed (§6); a decision is chosen. *A
field the engine would read differently from what the kind says is a contradiction waiting in the file.*

Evidence that records neither `commit` and `paths` nor `reviewed` and `watch` is not judged for staleness; the lint
counts it (§12). *An unrecorded run cannot be found stale, and the count says how many cannot.*

### 4.4 Status: declared, never truth

`active` (the default), `candidate` (asserted, not yet adopted), `retired`. A retired node may name what retired it,
`retired_by: ID`: the evidence that refuted it, or the node that replaced it. Whether a node holds is computed (§6),
never read from its status; a status only leaves retired nodes out of the logic. *A status that says "done" while the
decision under it was withdrawn is the error the graph exists to prevent.*

A condition that is not done yet is not a status: it is an `open` node the condition `awaits`. *A gap that is a node
can be computed with; a status cannot.*

### 4.5 Other fields

- `statement`: the sentence. `fingerprint`: the first eight hex digits of a hash of the statement, written by
  `lint --fix`. *A statement that changes without review is caught by the fingerprint, and its cascade is printed.*
- `where`: the document that defines the node, with the sections and IDs it cites (§13). *An attribute nobody can
  follow is no attribute.*
- `domain`: where the node is asserted to hold (§9); every kind but the objective carries one once axes are declared.

An edge may carry `domain` (§9) and `why`, one line on the reason the dependency holds, which the read side prints with
the edge. *A reason stored as a comment cannot be read back by any tool.*

## 5. The links

### 5.1 Four families; the verb is derived

An edge stores its **family**. The verb a reader sees is derived from the family and the kinds at the two ends, and is
never stored. *A stored verb can disagree with the kinds it joins; a derived one cannot.* The kinds each family may
join are data, `meta.families`, which the profiles carry (W0).

| Family | From | To | Verb | Read from the target | Effect on the target |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `needs-all` | an assertion | footing; or a goal, from its parent goal (sub-goals) | `requires` | it is a premise of the source | the source holds only where every premise holds |
| `needs-all` | evidence | footing: an assumption (about the world or an agent), a requirement, or a decision | `requires` | it bridges the evidence (§5.2) | the evidence stands only where it holds, and reaches its places |
| `needs-all` | an assertion | an open | `awaits` | it is a gap in the source | `missing: argument`: the source is at best not argued yet; `missing: evidence`: no effect on the outcome, the source is not measured |
| `needs-all` | evidence | an open | `awaits` | it is a gap in the evidence | `missing: argument`: the evidence does not stand, so what it contradicts is at best not argued yet and what it backs is not measured by it; `missing: evidence`: no effect |
| `needs-one` | a goal → an objective; a requirement, an assumption about an agent, or a sub-goal → a goal; a decision → a requirement; a decision → an assumption about an agent | | `satisfies` | it is satisfied by the source | the target's base holds where one satisfier holds |
| `bounds` | evidence | an assertion, never the objective | `backs` | it is backed by the evidence | the target holds only where the evidence reaches, and is measured there; stale evidence keeps its bound and reaches no place (§5.3) |
| `attacks` | a threat | a requirement, an assumption about an agent | `obstructs` | it is obstructed by the threat | the target holds only where the threat is defended; elsewhere it is not argued yet, never failing for it |
| `attacks` | evidence | an assertion, never the objective | `contradicts` | it is contradicted by the evidence | the target fails where the evidence stands; where it is stale, the target is at best not argued yet (§5.3) |
| `attacks` | footing | a threat | `defends` | it is defended by the source | the threat is defended where one defender holds; on credit where every defender that holds there is given |

- **Four families, not three.** *Removing a claim's evidence does not weaken the claim, it unbounds it: evidence limits
  where a claim holds, which is neither "all of" nor "one of".*
- **Evidence is never a premise and never a satisfier; it bounds or contradicts.** *Evidence is always true about
  itself (that run, on that commit, on that machine, gave that figure), so as a premise it would add nothing and read
  one machine as everywhere, and as a satisfier it would make a claim hold on every place the claim names.* Bounds is
  the safe form of "evidence is enough": enough, but only where it reaches.
- **Premises are footing, with one exception: a goal requires its own sub-goals** when all of them are needed. *Nothing
  rests on an end, things serve ends; a goal needing every one of its sub-goals is refinement, from the end
  downward.* Alternative sub-goals each `satisfies` the goal.
- **A requirement may require a requirement; only a decision satisfies one.** *A requirement that holds only where
  another holds is a premise; a requirement brought about by another would hide the choice that brings it about.*
- **A requirement names the condition it needs, not the decision that provides it today.** *Then replacing the
  decision withdraws one satisfaction and leaves the requirement standing, waiting for a new satisfier, instead of
  retracting everything above it.*
- **Only nodes are attacked, never a link.** An inference worth attacking ("this decision achieves that goal") becomes
  a node, and the attack aims at that node. *Attacking nodes only loses nothing and keeps the logic simple.*
- **A defence is all or nothing.** A partial defence is written as two threats: the part defended, and the remainder,
  undefended or awaiting an open (§8). *A defence that "lessens" a threat leaves the reader to guess what is left.*
- **Defenders are footing only**, never a goal or the objective; any footing may defend, an assumption about the world
  included, and the defence is on credit where every defender that holds is given. *Security often rests on what the
  world is taken to be, and the viewer must not show a hope as a design.*
- **Being a premise of a node does not defend the node's threats; only `defends` does.** *A threat answered by a
  premise nobody linked to the threat reads as defended to nobody, and the engine agrees.*
- **`awaits` is `needs-all` aimed at an open**, kept as its own verb for reading; **`defends` is an attack on an
  attacker**, shown with its family so it is not read as support.

### 5.2 Evidence's reach and its bridges

Evidence **measured** its own places, its domain (the one place `all` in a graph with no axes), and **reaches** them
with nothing more: a test of the code on the places it ran on, the number of people alive taken from a government's
statistics for the country they count, a register read for what it records. *Evidence used for what it measured needs
nothing between it and the claim it bears on.*

Evidence is carried beyond the places it measured only by a **bridge**: an assertion it `requires` that says the
result stands for other places too. A bridge may be an assumption about the world ("the bench's camera model
degrades images as dust does") or about an agent ("the test users behave as the real users do", which the users can
make false), a requirement or a decision ("our module is the only path to the store", which the graph checks through
its satisfier and its own evidence). The evidence then reaches the bridge's places as well, within the link's own
domain where the link has one. Every assertion evidence requires is a bridge, and the evidence stands only where its
bridges hold, its own places included, so a bridge that fails takes the result with it (§5.3). *A figure measured on
one place says something about another only through a statement that says so, which can then be dated, watched,
argued and attacked by evidence.* A premise of the measurement alone ("the scale was calibrated") is written on the
evidence's own places, so it carries the evidence nowhere further.

Evidence **measured on a stand-in** (a test bench, a simulator, a model, a sample of another population) names it in
`stand_in`, and requires a bridge covering its places, which says the stand-in stands for them (W6). *A measurement of
a stand-in read as a measurement of the places would carry one stand-in to everything it reports on.* Evidence that
names no stand-in measured its places themselves, and W6 asks it for nothing.

Only the evidence's own bridges count. *An assumption the claim itself requires says
nothing about where the measurement was taken, and would carry one run to every place.* An assertion backed by
evidence holds only where some backing that counts reaches; beyond, it is at best **not argued yet** (*beyond its
evidence*), never failing for it, *since a new run or a new bridge would fill the gap.* Of the links from evidence,
only `contradicts` makes an assertion fail. An assertion with no backing is not bounded; one whose every backing is
stale is bounded everywhere, since stale evidence reaches no place (§5.3).

Where only the bridge reaches, the evidence measures the place only if it stands on every place of its own and the
bridge holds there. *A bridge carries a result to other places; evidence that stands nowhere has no result to carry.*

### 5.3 Standing and staleness

Evidence **stands** where it awaits no open that misses an argument and what it requires holds. Evidence is **stale**
when a test or a run's `paths` changed between its `commit` and the working tree, or a paper or a proof is past
`reviewed` plus `watch`. **Stale evidence keeps its bound and stops counting.** It still bounds what it backs, and
reaches no place, its bridge's places included: what it backs holds only where other backing that counts reaches, so
a claim whose only evidence is stale is not argued yet wherever it is present, never failed, until a new run or review
renews the record. It measures nothing. What it contradicts is at best not argued yet where the link counts, wherever
the evidence would stand were every gap filled, and never fails by it: *stale evidence never falsifies.* The evidence
line counts it as stale (§12). *A stale record says that what was measured has moved since: the claim is no better
known than before it was measured, and reading the evidence as absent would unbound the claim and let it hold on
places no measurement ever reached.* A claim is unbounded on purpose by retiring its evidence or removing the link, a
change the batch preview shows. A record git cannot check because the history is not here (no repository, or a commit
a shallow clone does not hold) is counted as not checkable, never as stale. A record git shows wrong (a commit a full
clone does not hold, a path that did not exist at its commit) is an error (W14): *the history is all here, so the
record names a run that never happened as written, and no change to its code could ever make it stale.* Name the
paths narrowly: *any change to them, a comment included, makes the run stale.*

### 5.4 A statement can be false

A measurement that refutes an assertion enters as evidence that `contradicts` it. The assertion **fails** where that
evidence stands, whatever its satisfiers, and the failure spreads to what requires it. *A satisfier claims to be
enough, and the measurement shows on those places that it was not;* the satisfiers keep their own outcome. A falsified
assumption passes through three stages: **falsified** (it fails where the evidence stands, live and visible, and `why`
names the evidence), **ruled** (narrowed to the places the evidence did not measure, or replaced, by an ordinary
change), **retired** (`retired_by` names the evidence or the replacement). The evidence stays through all three; only
what it reaches shrinks. *Deleting the evidence that refuted a claim invites the claim back.*

## 6. The holding rule

For any assertion X on one place:

```
holds(X)  ⇔  base(X)
           ∧  every premise of X holds                    (needs-all)
           ∧  every threat against X is defended           (attacks: all of its threats)
           ∧  no evidence that stands contradicts X        (attacks; stale evidence holds X back, §5.3)
           ∧  the place is within the reach of X's backing (bounds, when X is backed)
           ∧  X awaits no open with missing: argument      (needs-all)

base(X)   =  true                              if X is a decision, or an assumption given or derived from premises,
                                               or a goal that nothing satisfies, on a place where a link
                                               to one of its required sub-goals counts (refined: all needed)
          =  some satisfier of X holds         if X must be brought about: an objective, a goal, a requirement,
                                               an assumption with support: satisfier                  (needs-one)

defended(T) on a place  ⇔  some defender of T holds there                                            (needs-one)
```

- *"Needs one" lives in the base because it answers where X's truth comes from at all; "needs all" lists what every X
  must meet regardless.* A decision or a world assumption already has its base (our choice, the world), so a
  satisfier there would change nothing, and the families do not allow one.
- *A goal is refined in one of two ways: into alternatives, each of which `satisfies` it, or into parts that are all
  needed, which it `requires`.* A goal with satisfiers takes its base from them, and its required sub-goals gate it as
  premises; a goal with no satisfier and at least one required sub-goal is argued from its sub-goals alone, on the
  places where one of those links counts. On a place where none counts, nothing refines it there, and with no
  satisfier it is not argued yet. *An absent footing must never read as a pass.*
- *A target needs all its threats defended, and a threat is defended by one of its defenders:* the attack family is
  built of the same two logics as the support families. **A threat never makes its target fail**: undefended, the
  target is not argued yet. *A threat is what may happen, not what was shown to happen; only evidence that contradicts
  a node shows it false.*
- *When only a combination of satisfiers is enough, the combination is a node of its own that requires its parts and
  satisfies the target;* written flat, the graph would claim that each part is enough alone.

An assertion that does not hold is **not argued yet** where it would hold if every open with `missing: argument` were
answered, every assertion without a satisfier were satisfied, every threat were defended, every required node absent
from the place held, every piece of evidence whose standing is not argued yet were settled (stale evidence among them),
and every backing reached the place. Otherwise it **fails**. *"Not argued yet" is a hole someone has to fill; "fails"
is a contradiction in what is written or in what was measured. The two call for different work, so they are kept
apart.*

Both readings are least fixpoints, so **an assertion supported only through itself fails**. Whether evidence stands
may rest on what other evidence contradicts, so the two readings, what holds and what could hold, are computed in
rounds until neither moves (the well-founded reading of negation). *A graph with no `contradicts` link and no
assertion beyond its evidence computes exactly what it would without either rule.*

A node that requires a retired node is not argued yet there, and the reason says so. *A withdrawn statement can no
longer be relied on, but withdrawing it is not a proof of the opposite.*

## 7. Each kind's contract

| Kind | Stands on | Serves | Attacked by | Changed by |
| :--- | :--- | :--- | :--- | :--- |
| objective | one of its goals | nothing: it is a root | nothing | its goals |
| goal | one of: requirements, assumptions about agents, sub-goals; or, with none of those, all of its required sub-goals; all of: its premises (sub-goals included); its backing (validation: the right thing was built) | an objective, or a parent goal | nothing (§8) | satisfiers, premises, backing |
| requirement | one of: decisions; all of: its premises; its backing (verification: it was built right) | a goal, a requirement that requires it, or evidence it bridges | threats, evidence | defenders, satisfiers, premises, backing, staleness |
| decision | chosen; all of: its premises, one at least (W12); its backing | what it satisfies or defends (W4) | evidence | premises, backing, staleness |
| assumption about an agent | given (dated and watched, L-9), or one of: decisions (incentives); all of: its premises; its backing | what it is a premise, satisfier, bridge or defender of (L-8) | threats, evidence | defenders, satisfiers, backing, staleness, its watch |
| assumption about the world | given (dated and watched, L-9), or all of: its premises (derived); its backing | what it is a premise, a bridge or a defender of (L-8) | evidence | premises, backing, staleness, its watch |
| threat | no truth of its own; its defence stands on one of its defenders | it obstructs at least one requirement or assumption about an agent; each target needs all its threats defended | its defenders (`defends`) | its defenders |
| evidence | its bridges, where it has any (one at least where it was measured on a stand-in, W6); its record (W14) | it backs or contradicts at least one assertion, never the objective | nothing | changes to its paths, its watch |
| open | nothing | at least one assertion awaits it; its `home` names the plan item that will answer it | nothing | being answered |

*A contract per kind turns a misplaced link into a visible mistake, which the diagnostics below name.*

## 8. Diagnostics: a misplaced link is a modelling mistake

Before writing a link, read this table. *A link the families refuse, or the lint warns about, usually says the model
is missing a node, not that the rule is in the way.*

| If you are about to write … | it means … |
| :--- | :--- |
| a threat on a goal | a refinement is missing: a requirement or an assumption about an agent under the goal, which the threat obstructs |
| a threat on a decision | either the decision is not enough (aim the threat at what the decision serves, and make the decision its defender), or the decision is wrong (that is evidence that contradicts it) |
| a threat on an assumption about the world | if someone can make it false, the assumption is about an agent; if no one can, what you hold is evidence |
| a threat on a node that is refined further (W16) | aim it at the refining node it actually hits |
| a partial defence | split the threat: the part defended, and the remainder, undefended or awaiting an open |
| a goal as a premise of a footing node | it is inverted: the node serves the goal (a goal requiring its own sub-goals is refinement, and allowed) |
| a requirement satisfying a requirement | a decision is missing between them, or the first is a premise of the second |
| evidence on the objective | aim it at the goal it validates |
| evidence as a premise or a satisfier | write the claim the evidence supports (what the number means, and where), and let the evidence back that claim |
| a decision with no premise (W12) | the choice rests on something nobody wrote: name it, or excuse the node in `meta.premise_ok` with the reason |
| a defender, or a satisfier, that only restates the requirement it serves | it argues nothing: name what makes the threat fail, or what makes the requirement true |

**A number worth relying on becomes a claim.** A figure from a run is written as an assertion that says what the
number means and where it holds, and the run's evidence backs that assertion. *Evidence is true of itself only; the
claim is what can be wrong, so the claim is what the graph must carry.*

## 9. Places

A node holds *somewhere*. The places come from the axes in `meta.axes`:

```yaml
axes:
  - {name: env, values: [DEV, STAGING, PROD], ordered: true}
  - {name: side, values: [CLIENT, SERVER], interfaces: true}
```

- A **cell** is one value per axis, joined by dots in axis order: `PROD.SERVER`.
- An **interface** is the boundary between two values of an axis marked `interfaces`, on the same values of the
  other axes: `PROD.CLIENT~PROD.SERVER`. *What crosses a boundary often needs an argument of its own.*
- A **transition** is the move from one value to the next on an axis marked `ordered` (values listed bottom to
  top), on the same values of the others: `STAGING.SERVER>PROD`. *What holds before and after a move can fail
  during it.*

With **no axes** there is exactly one place, `all`, and the holding rule is the plain one. *Places are opt-in: a
project that does not need them pays nothing.* A value names one axis only, so a transition's target is never
ambiguous.

A **domain** is a list of tokens: a place; a wildcard, where `*` stands for every value of one axis (`PROD.*`,
`*.SERVER`, `*.CLIENT~*.SERVER` for that interface on every environment, `STAGING.*>PROD` for that move on every
side; the axis an interface or a transition is on takes a value, never `*`); or `all` for every cell. Once a graph
declares axes, every live node but the objective has a domain (W1); an objective carries none.

The **sides** of an interface or a transition are the two cells it joins. A domain **covers** a place when the place
is in it; when the place is a boundary and the domain holds on one of its sides; or when the place is a cell and the
domain holds on a boundary of it. *A statement about a cell is read on that cell's boundaries, and a rule about a
boundary may rest on statements about either side.*

A node is **present** on a place its domain covers; a node without a domain is present everywhere. An edge
**counts** on a place when its source is present, its domain (its own, else its source's) covers the place and,
except for `needs-all`, its target is present. A `contradicts` link counts, besides, only on its own cells where its
target is present and on the boundaries of those cells, never on a merely adjacent cell. *A run on one cell says
nothing of a node held only on its neighbour, though both are read on the boundary between them.* An edge may carry a
domain within its source's (W0) when the dependency holds on part of the source's domain only. Every place is
evaluated, whichever domains exist. *A boundary that no domain names is still a place where something may fail.*

Tags or groupings that do not change what holds where are not axes.

## 10. Reading the graph

- `near WORD…` finds nodes by the words of their statements; `show ID…` prints nodes whole, with their outcome on
  every place of their domain; `why ID` prints whether a node holds, where, on what, and what keeps it from holding
  (an undefended threat, a missing satisfier, an open gap, contradicting evidence, the bound of its backing);
  `at PLACE` lists the nodes on one place grouped by outcome; `draw ID…` prints the neighbourhood as the chandelier,
  in Mermaid (`--dot` for Graphviz), and with `--batch FILE` the neighbourhood after a batch, what it adds, changes
  or removes marked.
- **`reach ID`** lists, by structure alone, the links nobody wrote yet that the node might need. Its anchors are the
  nodes ID is linked to. Ring 1: every live node that satisfies or defends an anchor (a leg), and every node that rests
  on one (requires it, awaits it, is backed by it); ring 2: what each ring-1 leg sharing a place with ID also
  satisfies, defends or requires. Nodes already linked to ID are left out. The list is ranked: sharing a place with ID
  first, legs before dependants before ring 2, then by the number of paths, then by ID. *The engine carries a failure
  up a premise but never down to a satisfier or a defender, so a leg nobody linked is where a dependency hides; and
  two nodes that share no word can still be one link apart.*
- **`history ID`** prints every change to the node in git and its outcome at each step; **`--as-of
  <commit|YYYY-MM-DD>`** reads the graph file as it was then, with that commit's own date for staleness, and with
  today's engine. Both refuse plainly in a shallow clone or outside a repository; an impossible date is refused, and so
  is a commit whose graph file cannot be read. *The history lives in git, so the graph needs no second store of it,
  only a way to read it.* `--as-of`, `history` and `actual` read a past version 1 file through the converter, and
  `history` compares each step in version 2's terms, so the commit that converted the file is no change of a node.
  None of them runs the engine of that commit: *the tool's code is not in the project's repository, so a commit does
  not say which version of it read the file; a past outcome is read by today's rules, and the header says so.*
- The read side reads format version 2 only: on a version 1 working file it refuses plainly and names `convert`
  (§15). *Read as version 2, a version 1 file loses every link silently.*

## 11. The cascade

`lint --what-if NODE` simulates a change: the node is made to fail (a threat: its defence is set aside; evidence: it
stops standing) and the graph is read again, place by place. Compared with before:

| Link to what changed | What happens to the node | Spreads? |
| :--- | :--- | :--- |
| `requires` (it was a premise) | **fails** | yes |
| `satisfies`, and every satisfier that held is lost | **fails** (unsatisfied) | yes |
| `satisfies`, and a satisfier that holds remains | **warning**: still holds, on fewer legs | no |
| `defends` | **warning** if a defender that holds remains; else the threat is **flagged** undefended, and what it obstructs is **not argued yet** where it held through that defence | the flag no; what it obstructs, yes |
| `backs`, and other backing still reaches the place | **flag**: lost backing | no |
| `backs`, and the changed evidence was the only backing reaching the place | **not argued yet** there: beyond its evidence | yes |
| `contradicts`, from evidence that comes to stand | **fails**: contradicted | yes |
| `contradicts`, from evidence that changed or stopped standing | **lifted**: it holds, or is not argued yet, where it failed; listed for re-review | no: nothing fails |
| `requires`, from evidence (its bridge failed) | **flag** on the evidence and on what it backs | no |
| `awaits` (the open is answered or changed) | **flag**: re-review | no |
| the changed node is a threat | what it obstructs is **not argued yet** where it held through that defence | yes |

"Every satisfier is lost" is judged when nothing more fails, *since two satisfiers can fail a step apart.* The report
lists what comes to fail apart from what comes to be not argued yet, each in its own section, *since a hole to fill is
not a failure and is reviewed differently*. It also lists what rests on the change but did not hold there before, what the change lifts, and where the changed node
itself did not hold. A cascade can start from a place (`--what-if PROD.SERVER`): every node whose domain covers it
fails there, and the cascade is evaluated at that place.

The cascade computes the *potential* impact; a person's review decides the actual one. A node the change makes fail
is shown failing by the engine until it is re-argued; no status marks it by hand. *A tool can show that the graph is
consistent; only a reader can say whether a satisfier is in fact enough, and a computed failure cannot be forgotten
the way a hand-set mark can.*

## 12. The lint

The lint checks the graph file's form. Whether a node holds is the engine's, printed on a line of its own, never a
check. Each check reads a node's kind and attributes, never its prefix.

**Errors** are kept for what makes the file unreadable, or a link or a record meaningless; the lint exits non-zero on
any.
**Warnings are light**: each code prints one count line, `--list CODE` names the nodes behind it, and none blocks a
commit. *Too many warnings become the floor and hide the one that matters, so a warning is something to read, never a
gate.*

| Rule | Check | Level | Why |
| :--- | :--- | :--- | :--- |
| L-1 | the file reads as YAML with no key given twice; `meta.version` is 2; every ID matches the grammar; IDs unique; statuses and families known; every edge's ends exist; a `retired_by` names a node | error | a duplicated key is silently dropped by YAML, and a dangling edge or retirement argues nothing |
| L-2 | no prefix is a prefix of another | error | an ID must be readable without knowing the list |
| L-3 | an assumption with `support: premises` requires at least one node | error | a claim derived from nothing is trivial or hides its premise |
| L-6 | every statement matches its fingerprint; a mismatch prints its cascade | error until `--fix` | a statement edited without review changes the meaning of everything resting on it |
| L-7 | on each place, the edges that count there form no cycle, read in the direction of dependence (a node depends on its premises, its satisfiers, the defenders of the threats against it, its backing and the evidence that contradicts it) | error | a circular argument proves nothing, and a node's falsity resting on itself decides nothing |
| L-8 | every live node has an edge, unless listed in `meta.orphan_ok` with a reason or of a kind in `meta.orphan_exempt`; an `orphan_ok` entry that names no node or gives no reason is an error | warning / error | an unlinked node is either noise or a dependency nobody recorded |
| L-9 | an assumption with `support: given` carries `reviewed` and `watch`; past the date, a warning | error / warning | the world changes under an assumption without notice |
| W0 | every edge's family joins kinds `meta.families` allows (§5.1); an edge's domain lies within its source's | error | a link the method does not allow is a modelling mistake (§8), and the engine can only read it as the old format did |
| W1 | once axes are declared, every live node but the objective has a domain; the objective carries none | error | a node with no place is read everywhere, which is rarely what was meant |
| W2 | if X requires Y, Y's domain covers every place of the edge's domain | error | a premise must hold wherever the claim relies on it |
| W4 | every decision satisfies or defends something | error | a choice with no purpose cannot be weighed when it is challenged |
| W5 | an active assertion argued from its premises (an assumption with `support: premises`, or a goal argued from its sub-goals) that no live evidence backs or contradicts; asked where the profile has evidence, never of a `candidate` | warning | a claim reasoned to and never measured is where a wrong premise hides, and the count says how many there are |
| W6 | evidence that backs or contradicts something and names a `stand_in`, what it was measured on, requires a bridge covering its places (§5.2); evidence that names no stand-in measured its own places and is not asked | error | a figure measured on a stand-in supports a claim about the places only through a statement that says so |
| W7 | `meta.orphan_exempt` names kinds only, and a kind leaves once its nodes are linked | error / warning | a temporary exemption that never shrinks becomes permanent |
| W10 | every live node has a known kind; an attribute it carries has a known value (`about`, `settleable`, `support`, `satisfier` only with `about: agent`; `missing`; an evidence's `source`, one of its list, §4.3); no node carries another kind's `about`, `settleable`, `support` or `missing`: error. An attribute the engine reads and the node lacks (`support` on an assumption, `missing` on an open): error. On one count line: another attribute the kind requires and the node lacks (as after a conversion: `settleable`, `source`, an `about` that could not be guessed); a field the method does not know (§4.3, §4.5; an evidence's old `system`, now `stand_in`, says so and is not read as `stand_in`), or another attribute (`reviewed`, `watch`, `source`, `stand_in`, `commit`, `paths`, `home`) on a kind that does not carry it | error / count | the engine reads kind and attributes, and an unknown value is silently misread; a missing attribute is a question for a person, and a field no tool reads, often a misspelt attribute, is one too, not a broken file |
| W11 | every live node's `where` resolves (§13); a `where` naming no document is a warning | error / warning | a cross-reference to a section that does not exist is easy to write and cheap to catch |
| W12 | a live decision requires nothing, unless excused in `meta.premise_ok: {ID: reason}` (an entry with no reason, or naming no node, or excusing nothing, is itself a warning) | warning | a choice with no stated premise rests on something nobody wrote |
| W13 | a `contradicts` link counts on no place, or one piece of evidence both backs and contradicts one node | error | such a link reads as a finding while the engine computes nothing from it, or says two opposite things |
| W14 | an evidence record cannot be read: a `commit` that is not a quoted hex name, `paths` that are not a list of paths inside the repository, a `reviewed` that is not a date, a `watch` that is not a number of days; or git shows it wrong: a `commit` the repository does not hold, or a path that did not exist at that commit (in a shallow clone a commit outside its history is counted as not checkable, §5.3) | error | a record nobody can read, or that names a run git never saw, cannot make its evidence stale, and staleness is the record's purpose |
| W15 | a live requirement or goal serves nothing: it satisfies nothing, defends nothing, and nothing requires it; asked of a requirement where the profile has goals, of a goal where it has objectives | warning | a wanted thing that serves no end is either a missing link or something nobody wants |
| W16 | a threat obstructs a node that is not a leaf: a goal, a node that requires a requirement or a goal, or one that something other than a decision satisfies (an assumption the node requires is a premise, not a refining part) | warning | the threat hits one of the refining parts, and aimed above them it hides which (§8) |

The lint prints the errors, then one count line per warning, then two lines of their own, then the tally.
**The evidence line** counts the pieces of evidence that are stale, not checkable here, or record nothing
(`--list stale`, `--list unchecked` and `--list unrecorded` name them); the stale and the unrecorded are added to the
warning tally. **The engine's line** prints counts: the assertions that fail somewhere and how many of them evidence
contradicts, the assertions not argued yet somewhere and how many of them their evidence holds back (beyond the reach
of their backing, or contradicted by evidence that is stale or whose standing is not argued yet), the threats
undefended somewhere and those defended only on credit. It names the contradicted and the held back, since a
measurement is what moved them; `why ID` says why for any node. *What the graph argues is not a defect of its form, so
the engine's line is never counted as a warning; what evidence decided is named, because a reader acts on it first.*

The rule numbers are an index and are not consecutive. *Run the lint in the commit hook and in CI: a graph without
its checker is stale bookkeeping.*

## 13. Resolving `where`

A `where` is one or more references separated by `;`. In each reference:

- a **file token** has a slash, ends in `.md`, or is a short name in `meta.where_aliases`. It resolves under the
  graph file's folder (or `--root`) to the file itself, the file with `.md` added, a folder's files
  (`where_forms.folder_files`, globs inside the folder), and the one file a prefix names (`notes/part-3` reads
  `notes/part-3-*.md`);
- a **section token** starts with the section mark (`§4.2`; several may share one token: `§4.1/§7`), and must start
  a heading in those files, or be a bold lead, or a numbered item under a numbered heading (`1.` under `## 3.` is
  `3.1`);
- an **ID token** matches `where_forms.id`, and must occur in those files;
- every other word is prose and is not read.

All of these forms are data in `meta.where_forms` (`section_mark`, `id`, `heading`, `lead`, `item`,
`folder_files`), with plain Markdown conventions as the default. *Projects cite their documents in their own ways;
the resolver should follow the project, not the other way round.*

## 14. Changing the graph in batches

A batch is a YAML file of operations on the graph file's lines (add a node or an edge, change a statement, a domain,
a status or any other field, remove an edge, replace a text). A batch that would leave the graph file unreadable (a
key given twice, broken YAML) is refused with the reason, and the file is not touched. `batch FILE` previews it on a
copy and prints the review the batch needs, read from the operations and the outcomes, never declared:

- **review A, additive**: only new nodes, none a decision, and edges that each touch a new node; no existing node
  changes outcome on any place. *Nothing already argued can move, so it may be applied directly (`--apply
  --additive` refuses anything else) and reported.*
- **review B, neutral links**: only new `bounds` or `awaits` links between existing nodes, and no outcome moves.
  *Harmless to the argument, but each says something about content, so they are confirmed together.*
- **review C, each change alone**: everything else: a changed statement, domain, kind, attribute or status; a removed
  edge; a retired node; a new decision; any outcome that moves. *These can change what was decided, so each is
  reviewed on its own.*

The preview prints, besides the lint's verdict, every node whose outcome changes on some place and the cascade of
each node the batch touches:

- **What each change leaves missing**: per operation, every link it removes (with its `why`), every link it leaves
  pointing at a node it retires (a `requires` to a retired node still counts and leaves its source not argued yet),
  the W12 nodes it touches (listed before, newly listed, or new), and the `reach` legs of each node it adds or
  restates. *A dependency removed in passing is the one nobody reviews.*
- **The sweep by ID**: every line in the documents and the node statements that names an ID whose outcome or
  statement the batch changes, by exact ID, never by prefix (`REQ-1` is not `REQ-12`). *A restated outcome in prose
  goes stale at the next change, and only a search by ID finds it.* It leaves out the documents under a path prefix
  listed in `meta.sweep_skip`, and those whose frontmatter gives a key one of the values `meta.sweep_skip_frontmatter`
  lists for it (`{type: [log]}`). *A dated record may say what held on its date (§16), so naming the ID there is
  not stale prose.*
- **Review owed**: a change that makes a premise newly hold names the nodes that rest on it but did not hold there
  before; each is owed a review, since nothing was counted on it. **Review occasions**: nodes that newly hold on a
  place where some threat is undefended. *The engine shows the graph consistent there; only a review says whether the
  new support is enough.*

After applying, `actual REV` prints the outcomes that changed against a git revision, in the preview's form, so the
two can be compared.

## 15. Converting a version 1 file

`specgraph convert --graph PATH` writes the version 2 file (beside it as `NAME.v2.yml`, or at `--out PATH`, or over
it with `--in-place`) and a short report of everything it could not map. *A conversion
that drops what it cannot place silently loses the reasons the old file held.* Everything else maps without loss:

| Version 1 | Version 2 |
| :--- | :--- |
| `expectation` | `assumption`, `about: agent`, its support kept |
| `assumption` | `assumption`, `about: world`, its support kept |
| `check` | `evidence`, `source: test` |
| `system` on evidence | mapped to nothing: kept as it was, never read as `stand_in`, listed in the report and counted by W10; where it names a stand-in, a reader writes it as `stand_in` and gives the evidence a bridge. *Version 1's `system` named whatever produced the evidence, the places themselves as often as a stand-in, and read as `stand_in` it would ask a bridge of evidence that needs none* |
| `question` | `open`, `missing: argument` |
| `justification`, `record` | out of the graph, listed in the report for the documents, each with the assertions it rested on, which the document that keeps it cites by ID (§16) |
| `support` on any kind but an assumption | dropped: the kind fixes the base; a node whose old support differs from what its kind now fixes is listed, since its outcome may change; so is a goal that waited for a satisfier and requires sub-goals (version 2 argues it from them, so it may now hold), and a goal argued from premises whose links to sub-goals all carry their own domain (where none counts, version 2 asks it for a satisfier) |
| status `superseded` | `retired` |
| status `suspect` | dropped, the node listed |
| status `open`, with `homed_by` | the node active, awaiting a new `open` whose `home` is the old `homed_by` |
| `requires` | `needs-all` |
| `satisfies` | `needs-one` |
| `mitigates` | `attacks` (`defends`) |
| `obstructs` | `attacks` (`obstructs`) |
| `evidenced-by` (X to E) | `bounds`, reversed: E to X |
| `verified-by` (X to a check) | `bounds` from the check's evidence to X; a link marked `planned: true` becomes an `open`, `missing: evidence`, that X awaits |
| `awaits` | `needs-all` to the open |
| `meta.version: 1`, `meta.relations` | `meta.version: 2`, `meta.families` |

A link version 2 does not allow (a goal as a premise of a footing node, a requirement satisfying a requirement, a
threat on a goal, a goal defending a threat, a threat or a piece of evidence awaiting a question) is kept in family
form and read as version 1 read it, listed in the report, and reported by W0 until it is remodelled; §8 says what each
such link usually means. An attribute version 1 never carried (`settleable`, `source`, an `about` that cannot be
guessed) is left unset and counted on W10's line; a field version 2 does not know is kept as it was, listed in the
report, and counted there too. *The converter can place a link; only a reader can say what a misplaced one meant,
and dropping it would change outcomes nobody reviewed.*

## 16. What the graph holds, and what it does not

The graph holds the design's dependencies: propositions whose change would make another proposition need re-arguing.
A choice that nothing technical rests on (a name, a licence, how the work is organized) stays in the documents. *A
node nothing rests on adds a line to keep true and argues nothing.*

**A gate's or a milestone's exit is not in the graph.** Its criteria belong to the timeline: they say when the work may
move on, the plan keeps them, and whoever rules on the gate reads them there. The graph holds the claims those
criteria point to, and the plan cites each by ID; whether it holds is `specgraph why ID`. *Nothing in the design rests
on a gate, so as a node it would argue nothing the claims it cites do not, and it would put the plan's sequencing
inside the argument.*

A question, a leaning or an example is not a decision; a decision is recorded once it is made, at the strength it was
made with, and its source is checked first. *A graph that records more than was decided gives false authority to what
was only said.*

**Prose names the node; it does not restate its outcome.** A document writes the ID and points at `specgraph why ID`,
never "REQ-04 now holds on PROD". *A copied outcome goes stale at the next change, and nothing warns.* A dated record
may say what held on its date.

## 17. General, and what a project configures

**General and fixed**: the terms, the kinds and their attributes, the states, the four families and their effects,
the contracts, the diagnostics, the checks. *If a project could change them, the graphs of two projects would read the
same words differently, and the shared tools would break.*

**Per project**, in `meta`: the places (no axes, one axis, or a grid), the prefixes, the watch intervals each node
states, `meta.premise_ok` and `meta.orphan_ok` with their reasons, the `where` forms, the documents the sweep by ID
leaves out (`meta.sweep_skip`, `meta.sweep_skip_frontmatter`), and the **profile**, which may leave out rows of the
general method but never add one.

Two profiles are shipped:

- **lite**: kinds requirement, decision, assumption, threat; families `needs-all`, `needs-one`, `attacks`; no axes;
  prefixes `REQ`, `DEC`, `ASM`, `ATK`. *Enough to record what is needed, what is assumed, what was chosen, and what
  could go wrong.*
- **full**: every kind and family above.

Every kind, family and prefix of lite is in full, with the same reading, so **a lite graph is valid under the full meta
unchanged**; growing is a matter of replacing the `meta` block. Declaring axes later is a modelling step, not a
migration: the nodes then say where they hold (W1).

## Change note

- 2026-12-07: rewritten for the graph file's format version 2 and the method it carries. Kinds: `expectation` merged
  into `assumption` (`about: agent`), the former assumption is `about: world`, `check` is evidence with `source: test`,
  `question` is `open`; justifications and records left the graph for the documents. `support` survives on
  assumptions only, since every other kind's base is fixed by the kind. Links are stored by four families
  (`needs-all`, `needs-one`, `bounds`, `attacks`) and their verbs derived, because a stored verb could disagree with
  the kinds it joins; `bounds` is new, since evidence limits where a claim holds rather than supporting it; evidence
  may contradict an assertion, which then fails, and stale evidence stops counting without falsifying; outside its
  backing's reach an assertion is not argued yet. A threat whose defenders all fail now leaves its target not argued
  yet, where it failed before, since only evidence shows a node false; a goal may be argued from sub-goals that are
  all needed. Statuses `suspect`, `open` and `superseded` went: a failure is computed, a condition not met is an
  `open` node, a withdrawn node is `retired`, with `retired_by`. Added: the terms (§3), the knowledge state and on
  credit (§4.2), the contracts per kind (§7), the diagnostics (§8), `reach` and the history commands (§10), the batch preview's missing links,
  sweep by ID and review owed (§14), the new checks W12 to W16 and the evidence line, light warnings (§12), the
  conversion from version 1 (§15), and what is general and what a project configures (§17).
- 2026-12-07, after the reviews of the version 2 build: stale evidence is read as absent (it neither bounds, nor
  measures, nor contradicts), since otherwise a measurement that went stale left its claim worse off than none (§5.3;
  ✏️ replaced on 2026-12-14, below);
  a goal is argued from its sub-goals only on the places where a link to one counts (§6); a bridge carries only
  evidence that stands on its own places (§5.2); evidence may await an open (§5.1); on credit is the knowledge state
  *given*, and a defence is on credit only when every defender that holds is given (§3, §5.1). The rule that a
  candidate decision becomes active only once evidence backs it is dropped: the method has no such rule, and a chosen
  decision stands on being chosen. W5 is dropped (the lint has no such check; ✏️ W5 returns on 2026-12-14, in
  SpecGraph 0.4.4, below); the rows of L-8, W10, W14, W15 and W16
  and the lines after the table say what the lint checks and prints (§12). The read side refuses a version 1 file
  (§10), and `convert` is written in its real form (§15).
- 2026-12-14, SpecGraph 0.4.3: **stale evidence keeps its bound and stops counting** (§5.1's `bounds` and
  `contradicts` rows, §5.2, §5.3, §6), replacing "read as absent". Read as absent, a claim whose only evidence went
  stale lost its bound and came to hold on places its evidence had never reached, more than it held while the evidence
  was fresh. Stale evidence now still bounds what it backs and reaches no place, its bridge included, so what it alone
  backs is not argued yet until it is renewed or retired; it measures nothing; and what it contradicts is at best not
  argued yet where the link counts, never failed by it. Retiring the evidence, or removing the link, still unbounds.
- 2026-12-14, SpecGraph 0.4.4: stricter checks, the engine's line names what evidence decided, and defects of the
  batch tool and the history commands fixed. **W5** counts the active assertions argued from their premises that no evidence checks (§12), a light warning:
  dropping it left no count of what was reasoned to and never measured. **The engine's line names** the assertions
  evidence contradicts and those their evidence holds back, beside the counts (§12). **W13 and W14 are errors**:
  a link the engine reads nothing from, or a record git shows wrong (a commit a full clone does not hold, a path that
  did not exist at the commit), makes the file say what it does not argue; a commit a shallow clone does not hold
  stays *not checkable* (§5.3, §12). **W10 counts a field no tool reads** on a live node (one the method does not
  know, or a free attribute on a kind that does not carry it), a light warning: a misspelt attribute was silently read
  as absent, and a field nothing reads is a question, not a broken file; `convert` lists such fields it carries over
  (§15). **The sweep by ID**
  can leave out a document by its frontmatter (`meta.sweep_skip_frontmatter`), beside the path prefixes of
  `meta.sweep_skip` (§14, §17). **The batch tool**'s `set_fields` gives a field the node already has its new value in
  place (a re-kind, a new `reviewed`), and a batch that would leave the file unreadable is refused with its reason
  (§14). **History**: `actual` refuses a revision that does not resolve with a message and takes a date, `history`
  compares each step in version 2's terms, and §10 no longer says that `--as-of` reads the tools as they were then:
  it never did, and cannot, since the tool's code is not in the project's repository (§10).
- 2026-12-14, SpecGraph 0.4.5: evidence is any measurement or record, a bridge is needed only to carry evidence beyond
  what it measured, and a gate's exit leaves the graph. **`source` is free text** (§4.3; ✏️ a closed list again,
  wider, later in 0.4.5, below): the closed list (`test`,
  `run`, `paper`, `proof`) refused official statistics, a register or a document, and no tool read its value; how
  evidence goes stale is read from its record. **`system` is optional** and names a stand-in (§4.3; ✏️ renamed
  `stand_in` later in 0.4.5, below): evidence that names none measured its own places. **W6** asks for a bridge only of evidence measured on a stand-in (§5.2, §12):
  every piece of evidence had to require a given assumption about the world, even one used for exactly what it
  measured. **A bridge may be an assumption, a requirement or a decision**, given or argued (§5.1, §5.2), and every
  assertion evidence requires is a bridge: a statement about the project's own code that carries a result is
  something the project brings about, which the graph already checks, never something taken from the world; and an
  assumption about an agent ("the test users behave as the real users do") carries a result as one about the world
  does, while saying who could make it false. A bridge that fails does what it did: the evidence does not stand
  there. **A gate's or a milestone's exit is not a node** (§4.1, §16), and `convert` lists a record that rested on
  assertions with those assertions, no longer as a candidate gate assertion (§15): gates are the timeline, and
  nothing in the design rests on them. *What breaks:* a `source` outside the old list is no longer an error (✏️ it is
  again unless it is one of the new list, below), and one
  on another kind is a light warning; an evidence's missing `system` is no longer counted on W10's line; W6 no longer
  fires on evidence that names no system; an existing graph's `meta.families` keeps its old row for evidence's
  `requires` until it is widened to `[footing]`, so a requirement, a decision or an assumption about an agent as a
  bridge is refused there (W0) until then; evidence that required an assumption about the world argued from its
  premises now reaches that assumption's places too, so what it backs may hold on more places; a graph that holds a
  gate's exit as a goal or a requirement still lints, and the method no longer asks for one.

  Later in 0.4.5, two more changes. **`system` is renamed `stand_in`** (§4.3, §5.2, §12), its meaning unchanged: the
  stand-in the evidence was measured on, optional, and W6 asks for a bridge covering its places when it is there.
  *The name says what the field holds, a stand-in, where `system` also read as the places themselves.* An old
  `system` is a field the method does not know: W10 counts it with a message that names `stand_in`, and it is never
  read as `stand_in`, so a reader decides, node by node, whether it named a stand-in. `convert` maps a version 1
  `system` to nothing: it keeps the field as it was and says so in its report (§15). **`source` is a closed list
  again**, wider than before: `test`, `run`, `paper`, `proof`, `data`, `record`, `document`, `other` (§4.3, §12).
  *One list reads the same in every graph and catches a misspelt value; `data`, `record` and `document` take what
  the old four refused, and `other` what fits none.* *What breaks:* every piece of evidence written with `system` (each
  one, in a graph written for 0.4.4, which asked every piece to name one) is counted on W10's line and is no longer
  asked for a bridge by W6 until its field is renamed `stand_in`; a `source` outside the list is an error (W10), as
  in 0.4.4, so free text written for the first form of 0.4.5 (`official statistics`, `a register`) is refused until
  it is one of the list; a `source` on a kind that does not carry it stays a light warning; `history` names a
  changed `stand_in` as it names a changed statement, and shows a changed `system` value by value, as any other
  field.
- 2026-12-14, SpecGraph 0.4.6: **drawings readable when opened, with the fewest crossing links.** `draw --svg` writes
  an SVG that SpecGraph lays out itself: layers ordered to cut crossing links, the count exact, text at a readable
  size, and a wide picture that scrolls rather than shrinks; the Mermaid output declares its nodes in that order and
  keeps its own size. The page's neighbourhood and focus views use the same layout and open at the cards' own size,
  centred on the selected node, with a button to fit the whole drawing. Self-links are drawn everywhere, the same
  graph lays out the same whatever the order of its links in the file, and with `--as-of` the header line of
  `--svg`, `--dot` and `--bare` goes to stderr, so the file written holds the drawing alone. The graph's format and
  what the engine computes do not change.
- 2026-12-15, SpecGraph 0.4.7: **the cascade report keeps failing apart from not argued yet.** `lint --what-if`
  listed both under one heading, "stop holding there (they fail, or are not argued yet)"; it now prints "fail there"
  and "are not argued yet there" as two sections, so a requirement whose defence is lost is no longer read as failing
  (§11). A reason no longer repeats "(now not argued yet)" for the node itself. The graph's format and what the
  engine computes do not change.
