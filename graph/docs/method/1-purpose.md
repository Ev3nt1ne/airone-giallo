# 1. What the graph is for

A **specification graph** is a formal store of a project's truths and of what each one depends on. Each truth is a
node: one statement, in one sentence. Each dependency is a typed link between two nodes. An engine reads the graph as
logic and computes, for every node, whether it holds, and where.

## What it holds

- **The current truth**, including what is now known to be false. *A statement shown false stays in the graph, failing
  and visible, so the reason it failed is not rediscovered.*
- **The dependencies**, not the reasoning. The project's documents carry the prose and the argument; each node names
  the document that defines it. A conflict between the graph and the documents is a review, never a silent edit to
  either. *The graph is where a claim is checked; prose cannot be checked.*
- **One graph per project.** Each objective is a root, and a project may have several roots sharing nodes. *Two graphs
  for one project would hold two versions of the same truth.*

## What it is not

| It is not | Because |
|---|---|
| an argument tracker | it records what was decided, at the strength it was decided with, not the discussion |
| a history store | git is; the tools read the graph at any past revision |
| a replacement for the documents | the documents explain; the graph is what the explanation is checked against |
| complete by construction | a hole is shown as a hole (*not argued yet*), never filled in for the sake of a clean output |
| a reassurance | an output that can never change is no check |
| an end in itself | a rule that costs more than the errors it catches goes |

## Every node needs a purpose and a footing

![A node needs a footing, what it stands on, and a purpose, what it serves](figures/purpose-and-footing.svg)

A node needs a **footing**, what it stands on, and a **purpose**, what it serves. *Without a purpose a node is
purposeless and nothing would change if it flipped; without a footing it is unsupported, and an absent footing must
never read as a pass.*

The second half of that rule is the one most stores get wrong. A status field that says "done" cannot tell whether
what it rests on still holds; the graph computes the answer from the links every time, so a node whose footing has
gone does not hold, and says why.

## A first example

The pages that follow use one example throughout: a Mars rover, whose mission is to return science from the surface,
and which must survive its traverse. Survival rests, among other things, on never driving off a cliff; the rover
drives only in daylight, when its camera sees every cliff edge; a dust storm can blind the camera, so the rover stops
as soon as its image degrades. Each of those clauses is a node, and each "rests on", "because" and "unless" is a link.

Next: [the picture](2-picture.md).
