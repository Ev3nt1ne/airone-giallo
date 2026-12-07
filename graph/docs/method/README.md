# The method of the specification graph

These pages explain the method behind SpecGraph for someone meeting it for the first time: what a specification graph
is for, why it is built the way it is, and how to write one well. They follow one small example, a Mars rover that must
never drive off a cliff, from the first picture to a complete graph file.

The rules themselves, stated once with their reasons and followed by the tools, are in
[the rules document](../spec-graph.md). These pages explain the method behind those rules; they do not replace them.

## Reading order

| | Page | What it answers |
|---|---|---|
| 1 | [What the graph is for](1-purpose.md) | what a specification graph holds, and what it is not |
| 2 | [The picture: an upside-down chandelier](2-picture.md) | how design and truth run through the graph, in four figures |
| 3 | [The kinds](3-kinds.md) | the words of the method, and what each kind of node is |
| 4 | [How truth is computed](4-truth.md) | the outcomes, the knowledge states, and the holding rule |
| 5 | [The links](5-links.md) | the four link families and the verbs read from them |
| 6 | [Writing one well](6-writing.md) | a complete example, each kind's contract, the diagnostics and the checks |
| 7 | [What a project configures](7-per-project.md) | what is fixed by the method, and what each project chooses |

## The figures' language

Every figure on these pages uses the same shapes, lines and badges. A node's **shape** says its kind and its **colour**
its group; a link's **line** says its link family; a **badge** is a state the engine computes, which the file never
stores.

![Legend: the kinds' shapes, the link families' lines, the computed states' badges](figures/legend.svg)

Arrows run from a link's source to its target, as the graph file stores it. Truth does not always flow the same way:
a satisfier passes its truth along its arrow, while a node that `requires` a premise points at what it hangs from.
[The links](5-links.md) reads each family both ways.

The figures are SVG files in [figures/](figures/); each is plain, hand-readable SVG and can be edited directly.
