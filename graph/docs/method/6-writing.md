# 6. Writing one well

## The rover, complete

The rover of the earlier pages, as a graph file. The project's documents are a short `design.md` beside it, which each
node's `where` cites.

```yaml
nodes:
  - {id: OBJ-01, kind: objective, statement: "The rover returns science from the surface of Mars.", where: "design.md §1"}
  - {id: GOAL-01, kind: goal, statement: "The rover survives its traverse.", where: "design.md §1"}
  - {id: REQ-01, kind: requirement, statement: "The rover never drives off a cliff.", where: "design.md §1"}
  - {id: ASM-01, kind: assumption, about: world, settleable: falsifiable, support: given, reviewed: 2026-10-01, watch: 365, statement: "In daylight the camera sees every cliff edge ahead.", where: "design.md §2"}
  - {id: ASM-02, kind: assumption, about: agent, settleable: falsifiable, support: given, reviewed: 2026-10-01, watch: 90, statement: "The operators route the rover around every mapped cliff.", where: "design.md §2"}
  - {id: ASM-03, kind: assumption, about: world, settleable: falsifiable, support: given, reviewed: 2026-10-01, watch: 180, statement: "The test bench's camera model degrades its images as dust does.", where: "design.md §4"}
  - {id: ASM-04, kind: assumption, about: world, settleable: falsifiable, support: given, reviewed: 2026-10-01, watch: 365, statement: "A degraded image can be told from a clear one by its contrast.", where: "design.md §2"}
  - {id: DEC-daylight, kind: decision, statement: "The rover drives only in daylight.", where: "design.md §2"}
  - {id: DEC-blind-stop, kind: decision, statement: "When the camera's image degrades, the rover stops, and moves again only once the image is clear.", where: "design.md §2"}
  - {id: ATK-01, kind: threat, statement: "A dust storm blinds the camera.", where: "design.md §3"}
  - {id: EVD-01, kind: evidence, source: test, stand_in: "the hardware-in-the-loop bench", commit: "4f2e9a1", paths: [tests/test_blind_stop.py], statement: "On the bench, the rover stops within half a second of a degraded image.", where: "design.md §4"}
  - {id: OPEN-01, kind: open, missing: evidence, home: "plan/field-trials.md", statement: "No field trial has measured the stop on real terrain.", where: "design.md §4"}
edges:
  - {from: GOAL-01, family: needs-one, to: OBJ-01}
  - {from: REQ-01, family: needs-one, to: GOAL-01}
  - {from: ASM-02, family: needs-one, to: GOAL-01}
  - {from: DEC-daylight, family: needs-one, to: REQ-01}
  - {from: DEC-daylight, family: needs-all, to: ASM-01}
  - {from: DEC-blind-stop, family: needs-all, to: ASM-04}
  - {from: ATK-01, family: attacks, to: REQ-01}
  - {from: DEC-blind-stop, family: attacks, to: ATK-01}
  - {from: EVD-01, family: bounds, to: DEC-blind-stop}
  - {from: EVD-01, family: needs-all, to: ASM-03}
  - {from: REQ-01, family: needs-all, to: OPEN-01}
```

The fields left out are filled or defaulted: `status` is `active` unless written, the lint writes each `fingerprint`,
and `domain` is needed once the project declares places. The evidence's `commit` is illustrative: in a real project it
names the commit the test ran on, quoted, and the lint checks it against git.

**Reading it.** The objective holds through the goal, which has two satisfiers: the requirement, and the operators'
routing. The requirement holds through the daylight decision, which requires the camera assumption; the dust storm
obstructs it, and the decision to stop when blind defends it. That decision is *measured*: the bench test backs it,
and stands because its bridge, the bench's camera model, is given. So the dust storm is **defended**, not on credit.
The requirement awaits a field trial that is missing evidence: it holds, *argued*, not *measured*.

**A change, before it is made.** Suppose a field run shows the camera missing an edge at low sun: evidence that
contradicts `ASM-01`. The camera assumption fails; the daylight decision, which requires it, fails; the requirement
loses its only satisfier and fails. The goal still holds, through the operators' routing, an assumption that is
*given*: the graph shows that the rover's survival now rests on the operators alone, which nobody wrote down. The
lint's `--what-if` prints that cascade before anyone edits the design.

## How to write one

1. **Start from the objective and refine downward.** The objective into goals; each goal into requirements on our
   system and assumptions about other agents; each requirement into the decisions that bring it about. *Design runs
   downward; writing it in that order puts every node under a purpose.*
2. **One statement per node, in one sentence.** If it needs two, it is two nodes. *A node with two claims cannot be
   half false, and nothing can point at the half.*
3. **Enter a statement only if something would change were it to flip.** *A graph of everything is read like a graph
   of nothing.*
4. **Give each decision its premises**, the assumptions and requirements it rests on. *A decision with no premise is
   chosen on nothing the reader can check.*
5. **Aim each threat at a leaf**: a requirement or an assumption about an agent that nothing refines further. Then name
   its defenders.
6. **Back what can be measured**, with evidence that names its record, its places (what it measured), and, where it
   is carried beyond them (always, when it was measured on a stand-in it names in `stand_in`), its bridge.
7. **Mark each known hole with an open**, with the plan item that will answer it, rather than leaving a node
   unsupported.

## Each kind's contract

What each kind stands on, what it serves, what can attack it, and what can change its outcome.

| Kind | Stands on | Serves, or acts on | Attacked by | Changed by |
|---|---|---|---|---|
| objective | one of: its goals | nothing (a root) | nothing | its goals |
| goal | one of: requirements, assumptions about agents, sub-goals; or, with no satisfier, all of its required sub-goals · all of: its premises · backing: evidence that it is the right thing (validation) | the objective, or a parent goal | nothing (see the diagnostics) | its satisfiers, premises, backing |
| requirement | one of: decisions · all of: its premises · backing: evidence that it is built right (verification) | a goal, or evidence it bridges | threats, evidence | its defenders, satisfiers, premises, backing, staleness |
| decision | given (chosen) · all of: its premises, at least one · backing | what it satisfies or defends | evidence | its premises, backing, staleness |
| assumption about an agent | given (dated, watched), or one of: decisions (incentives) · all of: its premises · backing | what it is a premise, satisfier, bridge or defender of: something must use it | threats, evidence | its defenders, satisfiers, backing, staleness, its watch |
| assumption about the world | given (dated, watched), or all of: its premises (derived) · backing | what it is a premise, a bridge or a defender of: something must use it | evidence | its premises, backing, staleness, its watch |
| threat | no truth of its own; its defence stands on one of its defenders | obstructs at least one requirement or assumption about an agent; each target needs all its threats defended | its defenders (`defends`) | its defenders |
| evidence | its bridges, if it is carried beyond the places it measured (one at least, if measured on a stand-in) · its record | backs or contradicts at least one assertion, never the objective | nothing | changes to what it measured, its watch |
| open | nothing | awaited by at least one node · its home, a plan item | nothing | being answered |

## Diagnostics: a misplaced link is a modelling mistake

The method's precision has a purpose: a link that does not fit is not a syntax error, it is a diagnosis. When the
link you are about to write is one of these, the model is telling you something.

![Three diagnostics: a misplaced link, and the model it points to](figures/diagnostics.svg)

| If you are about to write … | it means … |
|---|---|
| a threat on a goal | a refinement is missing: a requirement, or an assumption about an agent, under the goal; aim the threat at it |
| a threat on a decision | either the decision is not enough (aim the threat at what the decision serves, and make the decision its defender), or the decision is wrong (that is evidence, which `contradicts` it) |
| a threat on an assumption about the world | if someone can make it false, it is about an agent; if no one can, what you have is evidence |
| a partial defence | split the threat: the defended part, and the remainder, undefended or an open |
| a goal as a premise of a footing node | the link is inverted: the node serves the goal (a goal requiring its own sub-goals is refinement, and allowed) |
| evidence on the objective | aim it at the goal it validates |
| evidence as a premise or a satisfier | write the claim it supports (what the number means, and where); the evidence backs that claim |

## The checks

The lint reports two kinds of finding. **Errors** are what makes the file unreadable, or a link or a record
meaningless: an ID that breaks its grammar or repeats, an unknown kind, a link whose family does not join
those kinds, a domain that names no place, a `where` that cannot be resolved, a `retired_by` that names no node, a
`contradicts` link that counts on no place or evidence that both backs and contradicts one node (W13: the evidence's
places or its reading are wrong), an evidence record that cannot be read or that names a commit or a path git does not
hold (W14). **Warnings** are modelling smells, and they are light: one count line each, never blocking, with
`--list CODE` naming the nodes. *Too many warnings become the floor everyone stands on; light ones stay read.*

| Code | It warns about | What it usually means |
|---|---|---|
| W5 | an active assertion argued from its premises that no evidence checks | the claim was reasoned to and never measured, so a wrong premise under it would go unseen: link the evidence that checks it |
| W12 | a chosen decision with no premise | a premise was not written down; `meta.premise_ok` excuses a decision that truly rests on nothing, with its reason |
| W15 | a requirement or goal that serves nothing: it satisfies nothing, defends nothing, and nothing requires it (asked of requirements where the profile has goals, of goals where it has objectives) | a purpose is missing, or the node is not needed |
| W16 | a threat aimed at a node that is not a leaf | a refinement is missing (the first diagnostic) |
| evidence line | how much evidence is stale, not checkable, or has no record (the stale and the unrecorded count in the warning tally) | `--list stale`, `--list unchecked` and `--list unrecorded` name it |

The lint also prints, on a line of its own that never counts as a warning, what the engine computed: how many
assertions fail somewhere (and how many of them evidence contradicts, by name), how many more are not argued yet
somewhere (and how many of them their evidence holds back, by name), how
many threats are undefended somewhere, and how many more are defended only on credit. *Those numbers are what the design
argues today: read them, and never invent a node to shorten them.*

Next: [what a project configures](7-per-project.md).
