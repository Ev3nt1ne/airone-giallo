<p align="center">
  <img src="https://raw.githubusercontent.com/Ev3nt1ne/airone-giallo/main/brand/specgraph.svg" alt="SpecGraph" width="160">
</p>

# SpecGraph

The specification graph: it keeps a project's decisions, requirements and assumptions as a graph and computes which of
them still hold.

A project's design is a web of conditional statements: *this requirement holds because that decision satisfies it,
provided this assumption about the world is true, and as long as that threat is defended*. Usually the web lives in
prose, and when one strand moves (a decision is loosened, an assumption turns out false) the statements that lose
their footing are found by re-reading everything, or not found at all.

This package keeps that web as data and computes it. Each statement is a **node** of one of a fixed set of kinds (an
objective, a goal, a requirement, a decision, an assumption, a threat, evidence, an open); each dependency is a
**link** in one of four families (needs all, needs one, bounds, attacks), read as a verb such as `requires`,
`satisfies`, `backs` or `obstructs`. An engine reads the graph as logic and says, for every node, whether it
**holds**, is **not argued yet**, or **fails**, and why. A lint keeps the file honest. A cascade shows what a change
would break before it is made.

It is the graph of Airone Giallo, described in the [repository](https://github.com/Ev3nt1ne/airone-giallo), and the
one part of it that stands alone: nothing here needs the rest.

## The picture

<p align="center">
  <img src="https://raw.githubusercontent.com/Ev3nt1ne/airone-giallo/main/graph/docs/method/figures/chandelier-1-base.svg" alt="The upside-down chandelier: evidence is the ceiling, the footing hangs from it, the objective is the last pearl" width="720">
</p>

A specification graph is an upside-down chandelier. Design refines downward from the objective, into goals, then
requirements and assumptions about other agents, then decisions. Truth flows the other way: the footing sits on top
and hangs down to the objective, and a node holds when what it hangs from holds. Evidence is the ceiling: an assertion
anchored to it is *measured*; one that is not is *argued* from what it hangs from; and what rests only on our word
(an assumption taken as given, a decision chosen and never tested) hangs from a hook, *on credit*.

The method behind the graph, page by page with figures, is in [docs/method/](docs/method/README.md): what the graph is
for, the picture, the kinds, how truth is computed, the links, how to write one well, and what a project configures.

## Why

- **Truth is computed, never declared.** A status field can say "done" while the decision under it was withdrawn
  last week. Here whether a node holds is derived from the graph every time, so it cannot drift from the graph.
- **A change has a known blast radius.** `lint --what-if NODE` lists what fails, apart from what is left not argued yet,
  what still holds on fewer legs, and what should be re-read, before anyone edits the design.
- **Requirements name what they need, not who provides it.** A decision satisfies a requirement; swap the decision and
  the requirement is untouched, waiting for a new satisfier, which keeps the cascade precise.
- **How we know is kept apart from whether it holds.** An assertion is *given*, *argued* or *measured*, and a threat
  defended by something only taken as given is shown as defended *on credit*, never as defended by design.
- **Evidence bounds a claim; it never stands in for one.** A test that passes backs a claim on the places it reaches,
  and the claim is not argued yet beyond them; a test that fails contradicts it.
- **Where a statement holds is part of the statement.** A project may declare axes (environments, editions,
  platforms); the engine then evaluates each place, including the boundary between two places and the move from one
  to the next. A project with no axes has one place, and the rule is the plain one.

The rules, each with its reason, are in [docs/spec-graph.md](docs/spec-graph.md).

## Install

Python 3.10 or newer; the only dependency is PyYAML.

```sh
uv tool install 'git+https://github.com/Ev3nt1ne/airone-giallo.git#subdirectory=graph'
```

or, from a clone of the repository, `uv tool install ./graph`; `pipx install` takes the same arguments, and
`pip install` works inside a project's own venv. This puts the command `specgraph` on the PATH; installed with `pip`,
the package is importable too, and `python -m specgraph` is the same command. For developing the graph,
`pip install -e graph` from the clone, in a venv, installs it editable, as under Tests. The examples below use the
command. With `uv`, the command runs with nothing installed:
`uvx --from 'git+https://github.com/Ev3nt1ne/airone-giallo.git#subdirectory=graph' specgraph …`; add `@COMMIT` after
`.git` to pin a commit.

In Claude Code, the skill that teaches an agent the graph ([skills/graph/SKILL.md](skills/graph/SKILL.md)) comes as
the plugin `specgraph`, from the repository's marketplace: `/plugin marketplace add Ev3nt1ne/airone-giallo`, then
`/plugin install specgraph@airone-giallo`. The plugin carries the skill only; the command is installed as above.

## Start

Create an empty graph in the lite profile (four kinds: requirement, decision, assumption, threat; three link
families: needs all, needs one, attacks; no axes):

```sh
specgraph init --profile lite
```

This writes `graph.yml`, in format version 2: a `meta` block, which is the schema every tool reads, and empty `nodes`
and `edges`. The `full` profile adds the other kinds (objectives, goals, evidence, opens) and the fourth family,
bounds; a lite graph is valid under the full meta unchanged, so growing is a matter of replacing the `meta` block.

A small example: a Mars rover must never drive off a cliff. Write a short design document beside the graph file,
`design.md`:

```markdown
# Design

## 1. Goals

## 2. Choices

## 3. Risks
```

Then replace the empty `nodes: []` and `edges: []` in `graph.yml` with five nodes and four edges:

```yaml
nodes:
  - {id: REQ-01, kind: requirement, statement: "The rover never drives off a cliff.", where: "design.md §1"}
  - {id: ASM-01, kind: assumption, about: world, settleable: falsifiable, support: given, reviewed: 2026-10-01, watch: 365, statement: "In daylight the camera sees every cliff edge ahead.", where: "design.md §1"}
  - {id: DEC-daylight, kind: decision, statement: "The rover drives only in daylight.", where: "design.md §2"}
  - {id: DEC-blind-stop, kind: decision, statement: "When the camera's image degrades, the rover stops, and moves again only once the image is clear.", where: "design.md §2"}
  - {id: ATK-01, kind: threat, statement: "A dust storm blinds the camera.", where: "design.md §3"}
edges:
  - {from: DEC-daylight, family: needs-one, to: REQ-01}
  - {from: DEC-daylight, family: needs-all, to: ASM-01}
  - {from: ATK-01, family: attacks, to: REQ-01}
  - {from: DEC-blind-stop, family: attacks, to: ATK-01}
```

Read it. An edge stores its family, and the verb is read from the family and the kinds at its ends: driving only in
daylight *satisfies* the requirement (needs one: one satisfier is enough) and *requires* the assumption about the
camera (needs all: every premise must hold), an assumption about the world, taken as given and due for review 365
days after its last one; the dust storm *obstructs* the requirement, which holds only where the storm is defended, and
stopping as soon as the image degrades *defends* it: it reacts to what the camera sees, so it needs no warning that a
storm has begun.

Check it. The first run writes each statement's fingerprint, so a later edit to a statement is noticed:

```sh
specgraph lint --fix
specgraph lint
```

```text
5 nodes, 4 edges
  WARN  W12 1 chosen decision(s) with no premise, or meta.premise_ok entries to fix (--list W12)
  engine (computed, not warnings): 0 assertion(s) fail somewhere (0 contradicted by evidence), 0 more not argued yet somewhere; 0 threat(s) undefended somewhere, 1 more defended on credit somewhere
specgraph lint: 0 error(s), 1 warning(s)
```

Every assertion holds, and the lint says two things worth reading. `specgraph lint --list W12` names the decision
with no premise:

```text
W12 chosen decision(s) with no premise, or meta.premise_ok entries to fix: 1
  W12 DEC-blind-stop: a chosen decision that states no premise
```

The blind stop rests on something nobody wrote down: that a degraded image can be told from a clear one. And the
storm is *defended on credit*: its only defender is a decision chosen and never tested, so the defence is taken as
given, and is shown apart from a defence that evidence backs. Neither is an error; both are what the design argues
today.

Ask what happens if the assumption about the camera is wrong:

```sh
specgraph lint --what-if ASM-01
```

The daylight decision stops holding, and the requirement loses its only satisfier, so it stops holding too: the lint
prints both, with the reason for each. Remove `DEC-blind-stop` and the dust storm is undefended: the requirement is
then *not argued yet*, which is not a failure but a hole someone has to fill.

Change the graph in reviewable steps. A batch file lists operations on the graph file's lines; this one writes down
the blind stop's premise:

```yaml
name: the blind stop's premise
ops:
  - {op: add_node, after: ASM-01, line: '{id: ASM-02, kind: assumption, about: world, settleable: falsifiable, support: given, reviewed: 2026-12-07, watch: 365, statement: "A degraded image can be told from a clear one by its contrast.", where: "design.md §2"}'}
  - {op: add_edge, after_edge: [DEC-daylight, needs-all, ASM-01], line: '{from: DEC-blind-stop, family: needs-all, to: ASM-02}'}
```

`specgraph batch premise.yml` previews it on a copy: the lint on the changed copy (`0 error(s), 0 warning(s)`), every
outcome that changes, and the batch's review level, read from the operations and the outcomes, never declared:

```text
   review A, additive: new nodes (none a decision) and links touching them, no existing outcome moves; it may be applied directly (--apply --additive) and reported.
```

A batch of **review A** (additive) may be applied directly with `--apply --additive`; **review B** (neutral links:
new `backs` or `awaits` links between existing nodes) is confirmed as one list; **review C** (each change alone:
everything that can move what was decided) is reviewed on its own before `--apply`. The other operations are
`set_statement`, `set_domain`, `set_fields`, `set_status`, `drop_status`, `remove_edge` and `replace_text`; the
docstring of `src/specgraph/batch.py` shows how each is written.

To look nodes up: `near WORD…`, `show ID…`, `why ID`, `at PLACE`, `draw ID…` (the neighbourhood as a picture, below),
and `reach ID`, what else a node bears on through what it is linked to. Each of them reads the graph as it was at a past
commit or date with `--as-of`; `history ID` lists every change to a node in git, with its outcome at each step, and
`actual REV` compares the outcomes with a git revision. `lint --list CODE` names the nodes behind one count line,
including `--list stale`, `--list unchecked` and `--list unrecorded` for evidence. Each command has `--help`.

A graph in format version 1 is converted with `specgraph convert`: it writes `graph.v2.yml` beside the file (or
overwrites it with `--in-place`; version 1 stays in git) and reports what it changed: the kinds it mapped, what left
the graph for the documents, where version 2 may compute another outcome, the attributes the method asks for that
version 1 never had, and anything it could not map. The read-side commands refuse a version 1 file and name
`convert`; `--as-of` and `history` read a past version 1 file through the converter.

## See it

```sh
specgraph page
```

writes the graph as one interactive HTML page and prints its path: a single file, with nothing to install and nothing
fetched from the network, so it opens offline and can be passed around as it is. It goes to the system's temporary
folder, never into the project (`--out PATH` puts it elsewhere, `--open` opens it in the browser, `--as-of` draws the
graph as it was at a commit or date). The page holds what the engine computed for every node on every place, and lays
it out in the documentation's visual language: a kind by its shape and its family's colour, a link by its family's
line and end, a state by its badge.

- **Click a node to see its neighbourhood alone**: the nodes within a chosen number of steps in their kind columns,
  each link read by its verb. The panel beside it says what the node is, how it is known (given, argued or measured)
  and, place by place, the engine's own reasons for what holds and what does not.
- **The map** shows every node in one column for its kind, never split: a tall map scrolls (Ctrl+wheel zooms). A
  column's nodes are ordered by where their neighbours sit, so links run short and mostly level. **The focus** shows
  what one node rests on to its left and what rests on it to its right; **the places** lay out the graph's own axes,
  each place with its counts, and list the nodes on the chosen one.
- **The neighbourhood and the focus are drawn to be read as they open**: cards at their own size, never shrunk, the
  selected one in view and a larger drawing a scroll away (**Whole drawing** fits it all on request). Their columns are
  ordered so that as few links cross as can be, and the view says how many still do: a link that skips a column passes
  through it between two cards, and a column whose nodes link to each other is drawn as two or more columns side by
  side, what a node rests on on the side of what it rests on. A node linked to itself, which the lint reads as a
  circular argument, has its link drawn as a loop under its card. The same graph always lays out the same, whatever
  order its file lists the links in.
- A failure from evidence that contradicts, a claim beyond its evidence, stale evidence, and a threat defended on
  credit each have their own mark. Search finds a node by its ID or words; filters keep a state, a kind, a knowledge
  state or a link family.

The page reads the graph and changes nothing: run it again after an edit to see the new outcomes.

```sh
specgraph draw REQ-01
specgraph draw REQ-01 --batch sand.yml
```

prints the neighbourhood of one or more nodes (`--depth N` links out, 2 by default) as the chandelier, in Mermaid that
GitHub renders in a Markdown file: a fenced block, then a one-line legend under it. Evidence is on top, then the
footing (assumptions and decisions), then threats and opens, requirements, goals, and the objective at the bottom, in
the bands and colours of the documentation's figures. Each node shows its ID, its kind, its statement trimmed, and
what the engine computes for it, with how it is known. A link is drawn by its family: *needs all* thick, from the
premise to what rests on it, read "premise of" (drawn as the file stores it, read by its verb, where that would point
up the picture); *needs one* plain; *bounds* dashed; *attacks* dotted with a cross.

With `--batch FILE`, the picture is the graph after that batch, drawn on a copy: what the batch adds or changes has an
orange border and says NEW or CHANGED, what it removes or retires is grey, an outcome the batch moves says what it
was, and each leg `reach` finds for a node it adds is a grey dotted line, a link to consider. The plain `draw` is the
picture before. `--dot` writes the same picture in Graphviz's DOT, the legend as its label; `--bare` writes the
Mermaid alone, for a tool that reads a `.mmd` file.

```sh
specgraph draw REQ-01 --batch sand.yml --svg > after.svg
```

writes the same picture as an SVG that SpecGraph lays out itself, for a reader who opens a file rather than a
Markdown page: the bands as rows, each row's nodes ordered so that as few links cross as can be (the count is in the
file's title), each node a card with its kind's icon as in the documentation's figures, a node linked to itself
with a loop beside its card, and every label at least 12 pixels at the size the file declares, so a wide picture
scrolls instead of shrinking. With `--as-of`, the line naming the commit goes to standard error for `--svg`, `--dot`
and `--bare`, so the file holds the picture alone; the fenced Mermaid keeps it above the block. The Mermaid declares
its nodes and links in the same order, which Mermaid's own layout starts from and keeps where it finds nothing better,
and keeps its own size where the page lets it.

## Tests

From the repository's root:

```sh
pip install -e 'graph[test]'
pytest graph/tests
```

## Licence

MIT; see [LICENSE](../LICENSE).
