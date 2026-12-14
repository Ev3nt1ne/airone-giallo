# 5. The links

A link joins two nodes and belongs to one of **four families**. The file stores the family; the verb a reader sees
(`requires`, `satisfies`, `backs`, …) is read from the family and the kinds at the two ends. *One family per logic
keeps the engine small; a verb per reading keeps the graph readable in prose.*

![The four link families: needs all, needs one, bounds, attacks; the verb is read from the family and the kinds at its ends](figures/links.svg)

## In the file

```yaml
edges:
  - {from: DEC-daylight, family: needs-one, to: REQ-01}    # read: DEC-daylight satisfies REQ-01
  - {from: DEC-daylight, family: needs-all, to: ASM-01}    # read: DEC-daylight requires ASM-01
  - {from: ATK-01, family: attacks, to: REQ-01, why: "dust hides the edge from the camera"}
```

A link may also carry a `domain`, when the dependency holds on part of its source's places only, and a `why`, one line
on the reason it holds. *A reason kept as a comment cannot be read back by any tool.*

## Every link, read both ways

| Family | Verb | From | To | Read from the source | Read from the target | Effect on the target |
|---|---|---|---|---|---|---|
| needs all | `requires` | an assertion | a footing node; or a sub-goal, from its parent goal | X requires P | P is a premise of X | X holds only where every P holds |
| needs all | `requires` | evidence | an assumption (about the world or an agent), a requirement, or a decision | E requires B | B bridges E | E stands only where B holds, and reaches B's places as well as its own |
| needs all | `awaits` | an assertion, or evidence | an open | X awaits O | O is a gap in X | missing an argument: X is at best not argued yet (evidence does not stand); missing evidence: X keeps its outcome and is not measured |
| needs one | `satisfies` | see below | | S satisfies X | X is satisfied by S | X's base holds where one S holds |
| bounds | `backs` | evidence | an assertion, not the objective | E backs X | X is backed by E | X holds only where E reaches, and is measured there; beyond, not argued yet; stale E keeps its bound and reaches no place |
| attacks | `obstructs` | a threat | a requirement, or an assumption about an agent | T obstructs X | X is obstructed by T | X holds only where T is defended; elsewhere not argued yet |
| attacks | `contradicts` | evidence | an assertion, not the objective | E contradicts X | X is contradicted by E | X fails where E stands; stale E leaves X at best not argued yet |
| attacks | `defends` | a footing node | a threat | D defends T | T is defended by D | T is defended where D holds; on credit where every defender that holds is given |

What may satisfy what, exactly:

| Source | `satisfies` |
|---|---|
| a goal | the objective, or a parent goal (an alternative refinement) |
| a requirement | a goal |
| an assumption about an agent | a goal |
| a decision | a requirement, or an assumption about an agent (an incentive) |

## Why the links are built this way

- **Four families, and bounds is its own.** *Removing a claim's evidence does not weaken the claim, it unbounds it:
  evidence limits where a claim holds, which is neither "all of" nor "one of".*
- **Evidence is never a premise and never a satisfier**; it bounds or contradicts. *Evidence is always true about
  itself: on that commit, on that bench, the test took that long, and nothing makes that false. As a premise it would
  always hold and add nothing, while silently reading one bench as everywhere; as a satisfier it would make the claim
  hold on every place the claim names. Bounds is the safe form of "evidence satisfies": enough, but only where it
  reaches.* A number worth relying on becomes a claim of its own, which the evidence backs.
- **Evidence supports and attacks.** A test that passes, or a run that agrees, `backs`; a test that fails, or a run
  that disagrees, `contradicts`.
- **Roles are not kinds.** Premise, satisfier and defender are roles a node plays on one link. Being a premise of X does
  not defend X's threats; only a `defends` link does. *A role read from the kind would make every decision a defender
  of everything near it.*
- **Premises are footing only**, with one exception: a goal may require its own sub-goals. So a requirement may
  require another requirement (R1 holds only where R2 holds), while only decisions satisfy a requirement. *Nothing
  rests on an end; things serve ends.*
- **Defenders are footing only**, never a goal or the objective; any footing node may defend, an assumption about the
  world included, and the defence is then on credit if every defender that holds is given.
- **A defence is never partial.** The engine's defence is all or nothing; a threat that is only partly defended is
  split in two, the defended part and the remainder. *A partial defence would read as a defence.*
- **`defends` sits in the attack family**: it is an attack on an attacker, and it is drawn with its family so it is not
  read as support.
- **`awaits` is `requires` aimed at an open**, kept as its own verb because it reads differently.

## No edge cutting

![No edge cutting: an inference worth attacking becomes a node, and the attack cuts that node](figures/no-edge-cutting.svg)

Attacks cut nodes, never links. An inference worth attacking ("this decision achieves that goal") becomes a node of its
own, and the attack cuts that node. *Cutting nodes only loses nothing, since any link can be turned into a node, and
keeps the logic simple.*

## Places and reach

![Places and reach: evidence bounds a claim to the places it reaches; a bridge assumption extends the reach](figures/places.svg)

Where a project has several places ([page 7](7-per-project.md)), the `bounds` family is what keeps evidence honest
about them. In the figure, a requirement is backed by a bench test. On its own the test reaches the bench, and the
requirement is measured there and not argued yet in the field. Once the evidence also names the field on rock, and
requires a given assumption that the bench stands for it there, its reach, and the requirement's, grows to that place.
The sandy field is still beyond the evidence. A field trial on sand would reach the sandy field with no bridge at all:
it measured that place itself. *A bridge is needed only to carry a result beyond the places it was measured on.*

Next: [writing one well](6-writing.md).
