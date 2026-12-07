# 3. The kinds

## The words

The method uses a small vocabulary, each word with one meaning. The words for roles (premise, satisfier, defender)
name what a node does on one link, not what it is: the same node can be a premise of one node and the defender of a
threat.

| Word | Meaning |
|---|---|
| **assertion** | a node that is true or not on each place: an objective, goal, requirement, decision or assumption |
| **end** | an assertion wanted for itself: an objective or a goal |
| **footing** | an assertion other nodes can stand on: a requirement, decision or assumption |
| **place** | where a node is asserted to hold; each project defines its places ([page 7](7-per-project.md)) |
| **premise** | a footing assertion that a node `requires`; all of a node's premises must hold |
| **satisfier** | an assertion that is enough for a node (`satisfies`); one satisfier is enough |
| **backing** | evidence that `backs` an assertion |
| **attacker** | a threat (`obstructs`) or evidence (`contradicts`) aimed at a node |
| **defender** | a footing assertion that `defends` a threat |
| **gap** | an open that a node `awaits` |
| **on credit** | holding because something is taken as given, neither argued nor measured: the knowledge state *given* |

## Eight kinds, five groups

![The eight kinds in five groups: assertions (ends and footing) and the three that are not assertions](figures/kinds.svg)

| Group | Kind | What it is | Attributes |
|---|---|---|---|
| ends | `objective` | why the project exists; a root of the graph; it has no places | none |
| | `goal` | something wanted that several parties bring about together | none |
| ours | `requirement` | something wanted that the system we build brings about | none |
| | `decision` | a choice the project made | none |
| not ours | `assumption` | something we rely on and do not control | `about`, `settleable`, `support` (below) |
| change truth | `threat` | what an adversary or the world may do against what we want | none |
| | `evidence` | something outside our reasoning that tells how things are | `source`, `system`, its record (below) |
| gap marker | `open` | a known missing piece | `missing`, `home` (below) |

**The kinds are fixed by the method; a project never adds its own.** *Otherwise the graphs of different projects drift
apart and the shared tools stop reading them.*

### An assumption: about whom, settled how, standing on what

![Two tests on an assumption: can someone act to make it false (agent or world), and could evidence settle it](figures/agent-or-world.svg)

- **`about: agent` or `about: world`.** The test is whether **someone can act** to make it false. If someone can (an
  adversary is an agent), it is about an agent: threats can obstruct it, and our decisions can bring it about, through
  incentives. If no one can, it is about the world, and only evidence can show it false. *Only an agent's behaviour
  can be brought about by our decisions, so the two take different links.*
- **`settleable: falsifiable` or `settleable: trust`.** Whether some evidence could settle it. *A trusted assumption is
  never going to be measured, and the reader should know that before relying on it.*
- **`support`**: how it comes to hold. `given`: taken as true, with `reviewed: YYYY-MM-DD` and `watch: <days>`, after
  which it is due for review; `premises`: derived from what it requires; `satisfier`: brought about by a decision,
  which only an assumption about an agent can be. *An assumption decays silently; a date and a watch make the decay
  visible.*

No other kind carries `support`: the others' base is fixed by their kind. An objective, a goal and a requirement hold
from their satisfiers; a decision is chosen, given by us.

### Evidence: its source and its record

- **`source`**: `test`, `run`, `paper` or `proof`.
- **`system`**: what produced it (the test bench, the simulator, the paper's experiment).
- **Its record**, which lets a reader check it: for a test or a run, `commit` and `paths`; for a paper or a proof,
  `reviewed` and `watch`. Each part is optional; evidence with no record is counted on one line by the checks, as not
  judged.
- **Its bridge**: a `needs-all` link to a given assumption about the world, that its system stands for the places the
  evidence speaks of. The lint refuses evidence with no system or no bridge. *A bench is not the field; the bridge is
  where that gap is written down and can be reviewed.*

Evidence is always true about itself: the run happened. What can be wrong is what we conclude from it, which is why it
backs or contradicts assertions and never stands in for one ([page 5](5-links.md)).

### An open: what is missing, and where it will be answered

- **`missing: argument`**: a step of reasoning nobody has supplied. The node that awaits it is at best *not argued
  yet*. Evidence may await one too (an unanswered question about how it was taken); it then does not stand, so what
  it contradicts is at best not argued yet, and what it backs is not measured by it.
- **`missing: evidence`**: a measurement nobody has made. The node that awaits it keeps its outcome and is not
  *measured*.
- **`home`** (optional): the plan item that will answer it. *An open with no home is a question nobody is going to
  answer.*

## What every node carries

| Field | Meaning |
|---|---|
| `id` | the node's address, never renumbered or reused; no rule reads its prefix |
| `kind` | one of the eight kinds |
| `statement` | the one sentence the node asserts |
| `where` | the document, and the section, that defines it |
| `domain` | the places where it is asserted to hold (every kind but the objective) |
| `status` | `active`, `candidate` (asserted, not yet adopted) or `retired`; a retired node may name what retired it in `retired_by`: the evidence that refuted it, or the node that replaced it |
| `fingerprint` | a short hash of the statement, written by the lint, so an unreviewed edit to the statement is noticed |

The status is declared; whether a node holds is never declared. *A declared truth can disagree with the graph; a
computed one cannot.*

## What is not a node

- **A justification** is prose: it lives in the documents. A decision's real reasons are its links: what it
  satisfies, what it defends, what it requires.
- **A record** (a lesson, a milestone, a project risk, a choice nothing technical rests on) lives in the documents too,
  citing nodes by ID. *A node nothing could rest on is bookkeeping, and bookkeeping goes stale.*
- **A gate** (a milestone's exit criteria) becomes an assertion: a goal or requirement, "its exit criteria hold", that
  requires its conditions. Each condition not yet met is an open it awaits. *As an assertion, the gate gets an
  outcome and a cascade like everything else.*

Next: [how truth is computed](4-truth.md).
