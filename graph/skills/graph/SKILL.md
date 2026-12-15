---
name: graph
description: Reading, extending and checking a project's specification graph (graph.yml) with the specgraph command - what holds and why, minting a node and its links by family, the diagnostics of a misplaced link, a measurement put in the graph, the cascade before a change, a batch previewed by the review it needs, lint to zero errors. Load when the project has a graph.yml, when a design statement or a measurement is added or changed, or when asked what depends on what.
---

# Working with the specification graph

For a project that keeps its design as a graph: one YAML file, `graph.yml`, where each statement is a node with a
kind and each dependency an edge stored by its family, and an engine computes, for every node, whether it holds, is
not argued yet, or fails. The rules of the graph, each with its reason, are in the package's `docs/spec-graph.md`;
this skill is what an agent does with it. Each rule carries its reason in italics.

**The invariant: whether a node holds is computed from the graph, never declared.** *A status can say "done" while
the decision under it was withdrawn; a computed truth cannot disagree with the graph.* Never write a status as a
truth, never report a node as holding without `specgraph why`, and never bend the graph to fit a document: a
contradiction is raised, not edited away.

## 1. The command

- `specgraph` is a Python package. Installed with
  `uv tool install 'git+https://github.com/Ev3nt1ne/airone-giallo.git#subdirectory=graph'` (`pipx install` takes the
  same argument), or run without installing, at the commit this skill was written for, with
  `uvx --from 'git+https://github.com/Ev3nt1ne/airone-giallo.git@4b6426c7da923bd0a6537dc4189c45c993b88e81#subdirectory=graph' specgraph …`.
  If neither works, ask the owner to install it; do not reimplement a check. *The tools follow `docs/spec-graph.md`; a
  check written in the session follows memory.*
- Every command takes `--graph PATH`; the default is `graph.yml` in the current folder. Each has `--help`.
- A project without a graph gets one only at the owner's word: `specgraph init --profile lite` writes an empty
  `graph.yml` whose `meta` block is the schema every command reads. *Lite (requirement, decision, assumption, threat;
  the families `needs-all`, `needs-one`, `attacks`) is valid under the full profile unchanged, so starting small costs
  nothing later.*
- A graph in the old format (`meta.version: 1`) is converted with `specgraph convert --graph PATH` (it writes
  `NAME.v2.yml` beside the file, or overwrites it with `--in-place`), and its report read whole: each line it could
  not map, and each node whose outcome may differ, is a modelling question for the owner, never a line to drop. The
  read-side commands refuse an old-format file until it is converted.

## 2. Read before writing

- `specgraph near WORD…` finds nodes by words in their statements; `show ID…` prints nodes whole; `why ID` prints
  whether a node holds, where, and what keeps it from holding; `at PLACE` lists what holds on one place; `draw ID…`
  prints the neighbourhood as the chandelier, in Mermaid (`--dot` for Graphviz, `--svg` for an SVG SpecGraph lays
  out itself with the fewest crossing links); `reach ID` lists, by structure
  alone, the nodes one link away that nobody linked; `history ID` and `--as-of REV` read the past from git. *A node
  that already says it is found by its words, not by its number; a node it should be linked to is found by `reach`,
  which needs no shared word.*
- **Show the picture with the answer.** An answer about the graph, or a proposed change to it, carries the output of
  `specgraph draw` for the nodes concerned; a change carries two, before (`draw ID…`) and after
  (`draw ID… --batch FILE`). *A neighbourhood is checked at a glance in a picture and rebuilt by hand from a list of
  IDs, and the after picture marks what the change touches and nothing else.*
- **A picture the reader opens is the SVG.** Where the pictures go into a file or a page the reader opens, rather
  than Markdown that renders Mermaid, write each with `--svg` into its own `.svg` file and give its path. *Mermaid
  lays the nodes out again by its own rules and may cross links the SVG does not, and a page that loads Mermaid
  shrinks a wide picture until its labels cannot be read; the SVG keeps its text at a readable size and scrolls.*
- `specgraph lint` prints the errors, one count line per warning, the evidence line (stale, not checkable, recording
  nothing), and the engine's line (how many assertions fail somewhere, naming those evidence contradicts; how many
  are not argued yet, naming those their own evidence alone holds back; how many threats are undefended or defended
  only on credit); `lint --list CODE` names the nodes behind a count, and `why ID` says
  why. Stale evidence keeps its bound and reaches no place: what it alone backs is not argued yet, and what it
  contradicts is held back, never failed, until it is renewed or retired. **Zero errors is the bar;
  warnings are read, not zeroed.** *An error is a contradiction in the file; a warning is a judgement the lint cannot
  make.*
- "Not argued yet" and "fails" are different work: the first is a hole someone has to fill (a satisfier, a defender,
  an answer to an open, a backing that reaches), the second a contradiction in what is written or measured. Report
  them apart. *A hole reported as a failure sends the reader looking for an error that is not there.*

## 3. Minting a node

1. **Check it is not there**: `specgraph near` with the statement's words. *A second node for one claim splits its
   support and its threats between two addresses.*
2. **One proposition, one sentence.** Split what would be read apart: parts that hold on different places, that need
   their own support, or that a threat bears on alone. A proposition enters only if something downstream would change
   were it to flip. *A node nothing could rest on is bookkeeping, and bookkeeping goes stale.*
3. **The kind, then its attributes.** A requirement is what the system we build brings about; a decision is a choice;
   an assumption is what we rely on and do not control, `about: agent` if someone can act to make it false, `about:
   world` if no one can, with `settleable` and `support`; a threat is what may go against what we want; evidence is
   any measurement or record that exists (a test or a run, a paper, a proof, published data, a register, a document);
   an `open` is a known missing piece. A technical means toward a
   target is a decision, never a requirement. *The kind fixes how the engine reads the node; a wrong kind is a wrong
   argument, not a wrong label.*
4. **The next free ID under the prefix**, never a reused or renumbered one: `grep -o 'REQ-[0-9]*' graph.yml | sort
   -uV | tail -1`. *A reference written anywhere else must keep meaning the same thing.*
5. **`where` names the document and section that defines the node**, in a form the resolver reads (`design.md
   §2`). *An attribute nobody can follow is no attribute.*
6. **Each link, by naming its family first.** `needs-all` (all of these must hold: its premises, or an `open` it
   awaits), `needs-one` (one of these is enough: what satisfies it), `bounds` (evidence that backs it), `attacks` (a
   threat on it, evidence that contradicts it, or a defender of a threat). The verb follows from the family and the
   two kinds, so write `{from: DEC-daylight, family: needs-one, to: REQ-01}` and read "satisfies". *Naming the family
   first forces the question the engine will ask: all of, one of, how far, or against.*
7. **A decision names its premise.** What the choice rests on (a world assumption, a requirement) is linked
   `needs-all`; a decision that truly rests on nothing written gets an entry in `meta.premise_ok` with its reason.
   *A choice with no stated premise rests on something nobody wrote, and the cascade cannot reach it (W12).*
8. **Run `specgraph reach ID` and link each leg it lists, or say why not**, in the batch's `why` or in the reply.
   *A leg nobody linked is where a dependency hides: the engine carries a failure up a premise, never down to a
   satisfier or a defender.*
9. **For a condition a decision satisfies, or a threat a node defends, ask whether the condition says anything the
   decision does not.** A defence or a satisfaction that only restates its target argues nothing; name what makes
   the threat fail or the condition true. *A circular argument passes every check and proves nothing.*
10. **Anything taken as given carries `reviewed` and `watch`** (days). *Assumptions about the world decay silently;
    a date makes the decay visible.*
11. **`specgraph lint --fix`, then `specgraph lint`**, to zero errors, and the new node's count lines read. The first
    writes each new statement's fingerprint. *A statement edited later without review is then caught, and its
    cascade printed.*

## 4. The self-check: a misplaced link is a modelling mistake

Before writing a link, run down this table. *A link the families refuse is almost always a node missing from the
model, not a rule in the way, and forcing the link hides the missing node.*

| If you are about to write … | it means … |
| :--- | :--- |
| a threat on a goal | a refinement is missing: a requirement or an assumption about an agent under the goal |
| a threat on a decision | the decision is not enough (aim the threat at what it serves, and make the decision its defender), or it is wrong (that is evidence that contradicts it) |
| a threat on an assumption about the world | if someone can make it false, it is about an agent; if no one can, you hold evidence |
| a threat on a node refined further | aim it at the refining part it actually hits |
| a partial defence | split the threat: the part defended, and the remainder, undefended or awaiting an open |
| a goal as a premise of a footing node | it is inverted: the node serves the goal (a goal requiring its own sub-goals is allowed) |
| a requirement satisfying a requirement | a decision is missing between them, or the first is a premise of the second |
| evidence on the objective | aim it at the goal it validates |
| evidence as a premise or a satisfier | write the claim the evidence supports, and let the evidence back it |

**A number worth relying on becomes a claim; the evidence backs the claim and is never its premise.** Write what the
figure means and where it holds as an assertion (an assumption about the world, or a requirement it verifies), and
link the run's evidence to it with `bounds`. *Evidence is always true about itself; what can be wrong is what we
conclude from it, so the conclusion is the node.*

## 5. A measurement into the graph

After recording a figure (the project's verify method says how a figure is established), put it in the graph:

1. Find the nodes it bears on: `specgraph near` with the claim's words, then `specgraph reach ID` from each hit.
2. Add the evidence node: `source` (what kind of measurement or record it is: `test`, `run`, `paper`, `proof`,
   `data`, `record`, `document` or `other`; the lint refuses any other word) and its record, `commit:` (quoted,
   the commit the run ran on) and `paths:` (the code its result depends on, named narrowly) for a run of the
   project's code, or `reviewed:` and `watch:` for anything else. Its `domain` is the places it measured. If it
   was measured on a stand-in (a bench, a simulator, a model), name the stand-in in `stand_in` and require a bridge:
   an assumption, a requirement or a decision that says the stand-in stands for those places. Any evidence carried
   beyond what it measured needs such a bridge. *Evidence used for what it measured needs nothing more; carried
   further, it needs a statement that can be watched and attacked.*
3. Link it with `bounds` where it supports a node, or `attacks` where it shows the node false on the places it
   measured.
4. Each link is a graph change: a batch, previewed (§6).

*A measurement the graph does not hold changes no outcome, and a record without its paths can never go stale.*

## 6. Changing what is there

- **Run the cascade first**: `specgraph lint --what-if ID` (or a place, `--what-if PROD.SERVER`) prints what
  fails, what still holds on fewer legs, what is lifted, and what should be re-read, before anything is edited. Put
  the result to the owner with the change. *The tool shows what could move; a person decides whether a remaining
  satisfier is in fact enough.*
- **Write the change as a batch**, a YAML file of operations on the graph's lines, and preview it:
  `specgraph batch FILE`. The preview prints the lint's verdict, every node whose outcome moves, the cascade of each
  touched node, what each change leaves missing (links removed, links left pointing at a retired node, the W12 nodes
  it touches, the `reach` legs of each node it adds or restates), the sweep by ID, and the review the batch needs,
  read from the operations, never declared:

  ```yaml
  ops:
    - {op: add_node, after: DEC-daylight, line: '{id: ATK-01, kind: threat, statement: "…", where: "design.md §3"}'}
    - {op: add_edge, after_edge: [DEC-daylight, needs-one, REQ-01], line: "{from: ATK-01, family: attacks, to: REQ-01}"}
    - {op: set_statement, id: REQ-01, statement: "…"}
    - {op: set_status, id: DEC-daylight, status: retired}
    - {op: set_fields, id: ASM-02, fields: "about: agent, support: satisfier"}   # a field it has is changed in place
    - {op: remove_edge, from: A, family: needs-all, to: B}
  ```

  Review A (additive: new nodes, none a decision, and edges that each touch a new node, no outcome moving) may be
  applied directly, `specgraph batch FILE --apply --additive`, and reported. Review B (new neutral links between
  existing nodes) is confirmed as a group. Review C (a changed statement, domain, kind, attribute or status, a removed
  edge, a retired node, a new decision, any outcome that moves) is put to the owner one change at a time. *Nothing
  already argued moves under review A; everything else can change what was decided.*
- **Before confirming a batch, read each line its sweep by ID lists, and each node its *review owed* line names.**
  *A document that restated an outcome is now wrong, and a node that newly rests on a holding premise was never
  checked against it.*
- **After applying**, `specgraph actual REV` prints the outcomes that changed against a git revision, in the
  preview's form. Compare the two; a difference is a finding.
- **A node that fails after a change stays failing until it is re-argued**: the engine shows it, and no status marks
  it by hand. A node withdrawn keeps its line, `retired`, never deleted, with `retired_by` naming what retired it.
  *A withdrawn statement can no longer be relied on, and withdrawing it is not a proof of the opposite.*
- **The statement changes with the document, in the same commit.** A `where` that no longer resolves is an error
  (W11); a statement that no longer matches its document is a lie the fingerprint cannot see. *The graph and the
  documents are read as one argument.*

## 7. What goes in the graph, and how prose cites it

- A decision is recorded once it is made, at the strength it was made with, and its source is checked first. A
  question, a leaning or an example is not a decision. *A graph that records more than was decided gives false
  authority to what was only said.*
- A choice that nothing technical rests on (a name, a licence, how the work is organized) stays in the documents.
  A gate's or a milestone's exit criteria stay in the plan, which cites by ID the claims they point to; the graph
  holds those claims, never the gate. *A gate is a point on the timeline, and nothing in the design rests on it.*
- **Prose names the node; it does not restate its outcome.** Write the ID and point at `specgraph why ID`, never
  "REQ-04 now holds on PROD". *A copied outcome goes stale at the next change, and nothing warns.* A dated record may
  say what held on its date.
- Tags and groupings that do not change what holds where are not axes. Declare axes (`meta.axes`) only when a
  statement holds in one environment, edition or side and not another; then every node says where it holds (W1).

## 8. In the commit hook and in CI

`specgraph lint` exits non-zero on any error; run it where the project runs its checks. *A graph without its
checker is stale bookkeeping.* Where the project also keeps a status file or several design documents, the
`doc-discipline` skill of Airone Giallo says how the graph, the documents and the work items stay true together;
this skill is the graph alone.
