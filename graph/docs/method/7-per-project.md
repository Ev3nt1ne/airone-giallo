# 7. What a project configures

The method is general: every project that uses it reads the same terms, kinds, states, link families, contracts and
diagnostics. A project configures only what differs between projects, in its graph file's `meta` block, which every
tool reads, and in its documents for what no tool reads (the labels). *The tools carry no project's vocabulary, so the
same code serves any project, and graphs from different projects can be read the same way.*

| Fixed by the method | Chosen by each project |
|---|---|
| the terms | the **places** |
| the kinds and their attributes | the **parameters**, such as watch intervals |
| the states, and the holding rule | the **labels**, such as who the outside agents are |
| the four link families and their effects | the **profile**: which rows of the method it uses |
| each kind's contract | the ID prefixes |
| the diagnostics | |

## Places

A node holds *somewhere*. A project with no places has one, and the holding rule is the plain one; a project whose
statements differ between environments, editions or platforms declares **axes** in `meta.axes`, and the engine then
evaluates every combination of their values, with the boundaries and the moves between them. A node's `domain` names
the places where it is asserted to hold. *Places are opt-in: a project that does not need them pays nothing.*

The rover could declare where it drives (the bench, the field) and on what ground (rock, sand): the requirement backed
by a bench test is then measured on the bench and, without a bridge, not argued yet in the field ([page 5](5-links.md)).
How cells, boundaries, moves and wildcards are written is in [the rules document](../spec-graph.md).

## Parameters and labels

- **Watch intervals**: how many days a given assumption, or a paper or proof, lasts before its review is due. A
  project sets them per node, in `watch`, to suit how fast its world changes.
- **Labels**: who the outside agents are (operators, users, an adversary), so that an assumption about an agent names
  someone real. Labels live in the project's documents, not in the graph file: no tool reads them, and an assumption
  names its agent in its statement.
- **ID prefixes**: `meta.prefixes`, by default `OBJ`, `GOAL`, `REQ`, `DEC`, `ASM`, `ATK`, `EVD`, `OPEN`. An ID is an
  address; no rule reads its prefix.
- **Excused decisions**: `meta.premise_ok` lists the decisions that rest on no premise, each with its reason, so the
  check for a chosen decision with no premise stays quiet about them.
- **Documents the sweep by ID leaves out**: `meta.sweep_skip` lists path prefixes, and `meta.sweep_skip_frontmatter`
  maps a frontmatter key to the values that skip a document (`{type: [log]}`), so a dated record that names an ID is
  not read as prose gone stale.

## The profile

A **profile** is the part of the method a project uses: its kinds and link families (`meta.families`, each with the
kinds it may join). A profile may only **leave rows out** of the general method, never add one. A small project can
start with requirements, decisions, assumptions and threats, and add ends, evidence and opens as it grows; growing is
a matter of widening the `meta` block, never of rewriting nodes. *A profile that added its own rows would be a
different method, and the shared tools would misread it.*

## Living with it

- **Checks warn lightly** and never block ([page 6](6-writing.md)). *Too many warnings become the floor.*
- **History lives in git.** The tools read the graph at a past revision and compare outcomes between revisions, so the
  graph needs no history of its own.
- **A graph is shown to people, not only checked.** The method asks of any view of it: kinds by column, outcome and
  state by colour, defended on credit shown apart from defended by design, and the neighbourhood of one node on
  demand. *A graph nobody can read is checked by nobody.* `specgraph page` writes such a view, as one offline page;
  `specgraph draw ID…` prints one node's neighbourhood as the chandelier, in Mermaid a Markdown file renders, and with
  `--batch FILE` the same neighbourhood after a change, what the change adds, alters or removes marked on it.

Back to [the index](README.md).
