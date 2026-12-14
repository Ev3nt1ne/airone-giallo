# 4. How truth is computed

Nothing on this page is written in the graph file. The file holds nodes and links; the engine computes every state
below from them, on every place, each time it runs. *A state that is computed cannot drift from the graph it is
computed from.*

## Three outcomes

On each place, an assertion **holds**, is **not argued yet**, or **fails**.

- **Holds**: everything it needs is in place there.
- **Not argued yet**: only a hole stops it, and filling every hole would make it hold. A hole is an open that is
  missing an argument, a threat that no defender holds against, an assertion with no satisfier, or a place beyond the
  reach of its evidence. *A hole is work to do, not a defect in what is written.*
- **Fails**: a contradiction reaches it. Evidence that stands contradicts it, or something it needs fails.

*The two ways of not holding call for different work, so they are kept apart: a hole is filled, a contradiction is
resolved.*

## The states of each kind

| Kind | Outcome | Knowledge |
|---|---|---|
| objective | holds / not argued yet / fails, once (it has no places) | argued |
| goal, requirement | holds / not argued yet / fails, per place | argued / measured |
| decision | holds / not argued yet / fails, per place | given (chosen) / measured |
| assumption | holds / not argued yet / fails, per place | given / argued / measured |
| threat | defended / defended on credit / undefended, per place | |
| evidence | stands / does not stand / stale | |
| open | open, until it is answered and retired | |

## Knowledge: how we know it

![Knowledge: given hangs on a hook, argued hangs from what it stands on, measured is anchored to the ceiling](figures/knowledge.svg)

An assertion's outcome says *whether* it holds; its **knowledge state** says *how we know*.

- **Given**: taken as true. An assumption with `support: given`, declared with the date it was last reviewed and how
  long that review lasts; and a decision that no standing evidence backs, which holds because we chose it.
- **Argued**: it rests on what it stands on, neither taken as given nor measured.
- **Measured**: standing evidence backs it on the place in question.

Only *given* is declared; *argued* and *measured* are computed from the links. The knowledge state is read beside the
outcome, whatever the outcome: where the assertion holds it says how it is known, and where it does not, how it would
be known once it held, so "not argued yet, argued" is no contradiction. The knowledge state changes over a node's life
as evidence arrives and goes stale; its kind does not.

## A threat's defence

![A threat's defence: defended by a defender that is argued or measured, on credit by one that is given, or undefended](figures/defence.svg)

A threat is **defended** on a place where one of its defenders holds. The defence is **on credit** when every defender
that holds there is *given*: a chosen decision nothing has tested, or an assumption nothing backs. One argued or
measured defender is enough to make it defended by design. Where no defender holds, the threat
is **undefended**, and the node it obstructs is not argued yet there. A threat never makes its target fail.

*Security often rests on assumptions about the world, and rightly (a hash function's collision resistance is one); the
graph allows it, and shows such a defence apart, so that hope is never read as design.*

## Evidence: stands, does not stand, stale

- **Stands**: on the places where everything it requires holds, which includes its bridge, the assumption that its
  system stands for those places, and where it awaits no open that misses an argument.
- **Does not stand**: where its bridge, or another of its premises, does not hold, or where it awaits such an open.
- **Stale**: its record is out of date: its watch has passed, or what it measured has changed since it was taken.

Where only its bridge reaches, evidence measures a place only if it stands on every place of its own. *A bridge
carries a result to other places; evidence that stands nowhere has no result to carry.*

**Stale evidence keeps its bound and stops counting.** It still bounds what it backs, and reaches no place, its
bridge's included: a claim whose only evidence is stale is *not argued yet* wherever it is present, never failed, and
beside evidence that counts it holds only where that evidence reaches. It measures nothing. What it contradicts is at
best not argued yet where the link counts, never failed by it: stale evidence never falsifies. The lint counts it as
stale, so it is renewed or retired. *A stale record says that what was measured has moved since; reading the evidence
as absent would unbound the claim and let it hold on places no measurement ever reached.*

🔻 *Changed in SpecGraph 0.4.3 (2026-12-14): until then stale evidence was read as absent, which unbounded what it
alone backed. The rules' change note says why.*

## The holding rule

For any assertion X, on one place:

```text
holds(X)  ⇔  base(X)
          ∧  every premise of X holds                       (needs all)
          ∧  every threat against X is defended             (attacks: all of its threats)
          ∧  no evidence that stands contradicts X          (attacks; stale evidence holds X back)
          ∧  the place is within the reach of X's backing   (bounds, when X is backed)

base(X)   =  true                               when X is given, chosen, or argued from its premises
          =  some satisfier of X holds          when X must be brought about              (needs one)
          =  every sub-goal X requires holds    when X is a goal refined into sub-goals,
                                                nothing satisfies it directly, and a link
                                                to one of them counts on the place

defended(T), on a place  ⇔  some defender of T holds there                                (needs one)
```

- **Where "needs one" lives.** It is in the base, because it answers where X's truth comes from at all; "needs all"
  lists what every X must also meet. *A decision or an assumption about the world already has its base (our choice,
  the world): a satisfier there would be `true ∨ anything`, which changes nothing. Ends, requirements and assumptions
  about agents must be brought about, so one of their satisfiers decides.*
- **A goal is refined one of two ways.** Into alternatives, each of which would be enough: each one `satisfies` the
  goal, and one is enough. Or into parts, all of which are needed: the goal `requires` each sub-goal, and with no
  satisfier of its own it holds where they all hold. *Both are refinement; the two logics keep "any of these" and "all
  of these" from being confused.* A goal refined into parts on some places only (its links to its sub-goals carry a
  domain of their own) is not refined on the others, and there, with no satisfier, it is not argued yet. *An absent
  footing never reads as a pass.*
- **All of, one of, for threats too.** A target needs *all* its threats defended; a threat is defended by *one* of its
  defenders. *The attack family is built from the same two logics as the support families, so nothing new has to be
  learned to read it.*
- **Beyond its evidence, a backed assertion is not argued yet, never failed.** *A bound withholds support; it proves
  nothing false. Only `contradicts` makes an assertion fail.*

## When an assumption is shown false

Evidence that contradicts an assumption starts a short life with three stages:

1. **Falsified**: the assumption stays in the graph, live and failing where the evidence stands, and its cascade is
   visible.
2. **Ruled**: the project responds, by narrowing the assumption's places to where it still holds, or by replacing it
   with a new node.
3. **Retired**: the old node takes `status: retired`, and `retired_by` names the evidence that refuted it, or the
   node that replaced it.

The evidence always stays; only its reach shrinks. *The evidence happened; removing it would let the same false
assumption be written again.*

Next: [the links](5-links.md), the four families this rule is built from.
