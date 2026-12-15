---
name: setup
description: Install Airone Giallo into an existing project, once, from its root - ask the few questions a template cannot answer, then run the scaffold script. Load only when asked to set Airone Giallo up.
---

# Setting Airone Giallo up in a project

Run once, in the project's own session, from its workspace root. The skill carries the judgement (what to ask, what to
recommend, what to check); `scaffold.py` beside it carries the mechanics and writes the files. Nothing of this skill
is copied into the project: what stays there is what the script writes. Each rule carries its reason in italics.

## 1. Before asking anything

- **Start on a clean tree.** `git status` must be empty in the owner's repository before the dry run; when the
  history is published or kept private (B2), the script refuses a repository that is not. Afterwards it
  shows exactly what the setup added, and `git stash -u` or a checkout undoes it. *An install mixed into uncommitted
  work cannot be reviewed or reverted on its own.*
- **Read the repository first, and ask only what it cannot answer.** Look for an existing `AGENTS.md`, `CLAUDE.md`,
  `.gitignore`, a docs folder, a specification, a plan, a glossary, a findings folder, folders kept frozen,
  generated or vendored copies, the owner's own notes, and the test and lint commands. Take the Claude Code version
  from `claude --version` and the model from the session's own environment. Put to the owner, as one list and not as
  questions, only what stops the setup and the facts it will write that no question asks (§2), one line each; details
  only when asked. *A question the repository answers costs the owner a turn and tells them the agent did not look, and
  a finding that changes nothing is one more line to read past.*
- **When the history stays private (B2), the owner's folder stays where it is and becomes the private repository; the
  public repository is born inside it, `<folder>/<public_dir>/`, from one commit made after a gate.** Only the paths
  declared public move into it, with the ignored entries declared `local`; everything else, the history included,
  stays. *A history once published cannot be called back, and a folder that keeps its path keeps every tool, record and
  session that knows it.* The whole split runs in one session started in the owner's folder, which never moves.
- **When the whole history may be public (B2), the owner's folder moves, whole, into a new workspace, and the move,
  with the two commits after it, is the setup's last act.** The workspace, `<folder>-nido` beside it, is a new private repository, and the folder becomes its public side,
  registered as a submodule where it is: one copy, with its ignored files (dependencies, `.env` files) kept. *A clone
  carries only committed files, and leaves a second copy beside the first that drifts from it unseen.* The whole setup
  runs in one session started in the owner's folder; the folder moves after the real run and the checks, with the
  owner's yes, by commands with absolute paths (§4). *A Claude Code session is bound to the folder it started in: moved
  in the middle of the setup, it has nowhere left to run.*
- **An existing `AGENTS.md`, `CLAUDE.md` or `.claude/CLAUDE.md` is read before anything is written**, and gets its own
  step before A1 (§2). *A project's instruction file holds rulings that exist nowhere else.*

## 2. The questions

Each question has a label: its group's letter, its place, and its name, as in `A1 · Name and purpose`. The groups are
A · The project, B · What is public, C · What the agent does alone, and what it asks, and D · Others, for what fits none
of them; they follow the order the answers rest on each other, and the skill names a question by its label's code. *The
cut can only place the files the tools add, and the rules on acting alone read what the cut made public.*

- **The first message holds only the opening findings** and, when the repository has an old instruction file, that
  file's step (below); no question of any group. *The findings and the old file are what the questions' proposals rest
  on; asked beside them, a question is answered before they are read.*
- **Each later message holds questions of one group only, never of two**, in this run: A1, A2 and A3; B1; B2; C1 and
  C2; C3; D1; then the dry run (§3). B2 is asked only when the repository has commits. *B1, B2 and C3 have the most to
  read, so each comes alone, and a message that mixes groups
  comes back answered in part.*
- **Every question has the same frame, and the agent writes what goes in it from this repository.** The question's
  label in bold on a line of its own, never as a heading, then four parts, each opened by its name in bold and a colon,
  in this order:
  - **What it is**: what is being decided and what for, in plain words. A term of Airone Giallo's (the status file, the
    handoff, a stage, the graph and its profiles, a family, a rung, the cut, gated) is explained in a few words where it
    first appears: the owner has not read this skill.
  - **Options**: one line each, the option and what choosing it does. Left out where the answer is the owner's own
    words, as in A1 and A3.
  - **Suggestion**: what the agent would choose for this repository and why, with where the reason comes from; where
    the repository gives no grounds, that it gives none.
  - **Watch out**: only when this repository warrants it, what an option would expose, break or destroy here, such as
    personal data in a folder that would become public, a command that publishes, a script that deletes. Absent
    otherwise.

  *The same four parts in the same order let the owner find the recommendation and the risk at a glance in every
  question; what fills them is this repository's, which no skill can write in advance.*
- **Each part is short, and says a thing once.** What it is, two sentences, or one line for each thing it has to
  explain; Options, one line an option, saying what the option does for the owner and nothing a part above already
  said; Suggestion, one line for each thing the owner decides; Watch out, two lines. As a measure, a question takes
  about a hundred words, and A2 and B1 about two hundred beside B1's table. Outside the frames a message holds one
  thing at most, in a sentence or two at its head: what the answer just given means here. An answer that takes an
  option a Watch out warned about is met that way, with what it means now and what the owner can do, and is not argued
  again. A message does not say what was checked, sum up the answers or announce the next message. *A question is read
  at the length of its longest part, and a warning worth giving is lost in a message that explains everything.*
- **Propose whenever the repository gives grounds, write only what the owner confirmed, and say plainly when there are
  no grounds.** A proposal says where it comes from (the README, the old instruction file, the folders, the repository's
  name); with no grounds, say so and ask. *A bare question costs the owner a draft the agent could have made, and a
  proposal written without the owner's yes is a decision nobody took.*
- **A question left unanswered is reminded in one line at the end of the next message** (`Still open: A2 families`),
  never asked again in full. *A question restated every round buries the new ones under it.*

**The opening findings** have a frame too, two parts under their names in bold:

- **What I found**: one line per fact the repository has, as "<what>: <where>", among the facts the setup writes that
  no question asks: the specification, the plan, the glossary, the findings, the owner's own notes, the folders never
  edited, the generated or vendored copies, the test and lint commands. A kind the repository lacks gets no line, and a
  repository with none of them one line saying so. It opens by saying that these are what AGENTS.md will record, to
  confirm or correct.
- **Watch out**: only when warranted, two lines at most each: what stops the setup, such as uncommitted changes or a
  command to install, with what the owner does about it; and what in this repository the questions will turn on, such
  as personal data in tracked files or a site that is live.

The message starts at What I found. What was checked and found in order is not reported, what the repository lacks is
not listed, and what bears on one question waits for that question. *A list
of everything the agent read hides the few lines the owner has to check.*

**The old instruction file, before A1.** When the repository has one, its step comes right after the opening findings:
in the first message, show the file's sections, one line each, with where each would go, and say what happens to the
file itself; the owner confirms or changes any line, once, and it is not asked again. A section is one line, named by
its heading; one whose parts go to different places gets a line for each place, saying which parts, and no two lines
share a section and a place. *A line for each sentence of the old file is the old file again, and nobody confirms it
line by line.* Said to the owner, the frame filled at each run from the file:

> Your existing CLAUDE.md. The setup replaces it with a one-line `@AGENTS.md`, and each part of it is carried to where
> Airone Giallo keeps that kind of thing.
>
> Your CLAUDE.md is backed up, unchanged, as `archive/CLAUDE-before-setup.md`.
>
> Here is where each part would go: [numbered, one line per section: "<section>" → <place>]. Confirm, or change any
> line.

In the two-repository form the first sentence says instead that the setup removes the file from the public folder after
backing it up in the workspace's archive. The places a line chooses from:

- `AGENTS.md`: rules for how agents work here;
- `docs/invariants.md`: rules the code depends on, as the file states them;
- `docs/`: what the system is, its architecture, layout, data model;
- `ai-docs/guides/`: how a thing is done here, its commands, its deploy steps;
- the status file or `plan/`: open work;
- `RATIONALE.md`: where a rule came from;
- dropped: what no longer holds, with why;
- elsewhere: a place the agent names, with why, for a part that fits none of these.

The parts placed in `docs/invariants.md` go into `invariants`, word for word, one paragraph each, and the script writes
them; every confirmed line goes into `carry` as said, and the session carries the other parts from the backup after the
run (§4). *A part left in a file no session loads is a ruling nobody reads.* Never place as an invariant what the file
does not state as one, such as a convention or a rule inferred from the code. *Finding new invariants is later work,
proposed one by one under the rule AGENTS.md gives; at setup it opens a discussion nobody asked for.*

The table gives each question's matter: what fills the frame comes from it and from the repository. The names in
backticks are the answers file's (§3) and the last column is the agent's own; neither is said to the owner unless they
ask. *The owner answers a question, and the script's field names are one more thing to read past.*

| Question | What it is, its terms in plain words | The options | Recommend, and why | What the answer changes |
|---|---|---|---|---|
| A1 · Name and purpose | The project's name, and what it is and for whom in one line; AGENTS.md, the instruction file every session reads, opens with them. Each on its own line, so that a one-word answer fills exactly one | the **name** (`name`); the **purpose** (`purpose`) | drafts of both, taken from the README, the old instruction file or the repository's name and said with their source, for the owner to confirm or replace; where none gives grounds, say so and ask | the opening paragraph of AGENTS.md |
| A2 · Tools to add | Three tools, each optional and chosen on its own. The status file is the one list of the open work, each item under an ID that never changes. The handoff is the state a new session starts from, with a log each session adds to when it closes; its first log is named after the stage, the stretch of the work it covers. The specification graph holds decisions, requirements, assumptions and threats as nodes that rest on each other, checked by a command | the status file, yes or no (`status`, with its `families`, proposed in the same question as the paragraph on families below says); the handoff, yes or no (`handoff`, with the first log's `stage`, proposed with it); the graph (`graph`): `none`, `lite` with those four kinds, `full` with evidence, checks and open questions too | the status file and the handoff for any project worked over many sessions; the graph's `lite` profile once decisions and requirements rest on each other, `full` when evidence, checks and open questions need nodes too | the files written, the map's rows, the identifier families and the checks |
| A3 · This machine | This device, for `local-machine.md`, a file git ignores and each device has its own, so that a test or a long run fits what the device can take: its resources, what else runs on it, the run limits, whether timings measured here count as results | one line each (`machine`: `resources`, `load`, `limits`, `timings`) | what the session can see (`nproc`, `free -h`, `df -h .`), for the owner to confirm: it is measured, not guessed | `local-machine.md`, git-ignored, one per device |
| B1 · What is public | Which rungs of the ladder are public: the ladder's table below, then the cut in the sentences under it, then the form each cut gives. In the same question, three smaller choices: on which side the two folders the setup adds beside the ladder go unless the cut is `none`, `human-docs/` for the owner's own notes and `sources/` for downloaded sources, and in the two-repository form whether contributors get a short public instruction file | the highest public rung (`cut`: `none`, `docs`, `graph`, `plan`, `ai-docs`, `all`); each `private` or `public`, the owner's notes (`human_docs`) and the downloaded sources (`sources`); the agent layer (`agent_layer`: `private`, `both`) | `plan`: the system public, the work private; `private` for both elements and no contributors' file; say what the repository already shows, such as a public remote or a licence | the form: `all` is one public repository, `none` one private repository, any other cut two, the public rungs in the submodule folder; where each file is written; the ladder rule and the map of AGENTS.md |
| B2 · The history | Asked only when the repository has commits: whether every commit, tag and ref of it may be public. With a no, the public repository is born new inside the owner's folder, and four smaller answers come in the same question: the side of each of the project's own paths, the owner's markers, the public commits' identity, and the public folder's name, which can be chosen | **publish**: the folder, its whole history with it, becomes the public side (`history: publish`); **private**: the folder stays private with its history, and the public repository starts from one gated commit (`history: private`, with `sides`, `markers`, `public_author`, `public_dir`, `old_email_ok`) | `private` unless the owner says plainly that every commit may be public; the sides proposed from the tree as one table, each ignored entry under a public path `local` or `private`; the markers drafted from what the repository shows of the owner (names, handles, e-mails, home paths, machine names) | the direction; what moves, what stays; the gate's lists, kept on the private side; the public identity |
| C1 · How you work | How the owner works with the agent; it sets which working rules AGENTS.md gets | **Conductor (directing)**: the owner directs, wants explanations and recommendations, seldom the technical detail; or **Four-Hands (pairing)**: the owner works beside the agent, judges every line, gives prototypes and directions (`mode`: `conductor`, `four-hands`) | no default: the repository cannot show how the owner works, so say so and ask, after describing both | Four-Hands adds the choices list after building, the scope rule, the tool-clash rule and the structure rule; Conductor adds the sentence on directions as leads to explore |
| C2 · What the agent sends out on your behalf | Pushes, tags, releases, issues, pull requests, comments, posts: whether the owner sees each before it goes out | **gated**, prepared as a branch or a draft for the owner to send, or **free**, done and reported, with an attribution trailer, a line naming the agent, if they want one (`outward`, `attribution`) | `gated`: an act outside the repository cannot be taken back | the outward rule |
| C3 · Actions asked first | Actions the agent always stops and asks about before doing them, said in the words below in place of the frame | Propose candidates: actions found in the repository that can do damage, one line each with why. Do not propose an action that `session` §2 already leaves to the owner in every project (scope, priorities, cost, anything irreversible or public, a change to a recorded ruling); when a candidate is already covered by B1 or C2, say which, as the text below does. The owner keeps some by number, adds their own, or answers none (`reserved`) | the candidates the repository suggests; none is an answer too, and more are added as they surface | the list becomes one sentence in AGENTS.md, in the first rule on deciding |
| D1 · Opinionated rules | Whether the project takes the more opinionated, less general rules of Airone Giallo's author, as one block, asked as the paragraph on D1 below says | yes or no (`opinionated`) | no, unless the owner wants them: never assumed | the author's rules, appended to AGENTS.md under their own heading |

A family of the status file is a code of 2 to 5 capitals or digits starting with a capital, or two joined by a hyphen,
and a line saying what it covers; each item's ID starts with its family's code. Declare one per area of the work (the
application, the documentation), never one per repository. *An item's family says what the work is about, and the work
on one area often crosses both repositories.* A family, once declared, keeps its meaning. *A code chosen in haste is
cited for the life of the project.* In A2, after saying in a line what a family is, propose families from the areas of
work found in the repository, one line each with its code, and write only those the owner confirms; never take them
from memory or from another project. *A family written without the owner's yes reads as answered, so nobody checks it,
and the script refuses a status file with none; proposed beside the status file, they cost the owner no round of their
own.*

B1 shows the owner the ladder of `doc-discipline` §1 as this table, copied rather than paraphrased. *The cut is a choice
among these rungs, and the owner can only choose among what is in front of them.*

| Rung | Folder | What it holds |
|---|---|---|
| 1 | `docs/` | the specification, the glossary, studies, change notes: what the system is |
| 2 | `graph.yml` | the specification graph: requirements, decisions, assumptions, threats and their relations, checked by `specgraph` |
| 3 | `plan/` | phases, milestones, their order and status: what gets done when |
| 4 | `ai-docs/` | what agents write: the status file, the handoff, design notes, findings, guides |
| 5 | the workspace root | the agent layer, `AGENTS.md`, `CLAUDE.md`, `RATIONALE.md` and the project's skills: how sessions are run |

Under the table, B1 explains the cut in two sentences: the cut names the highest rung that is public, so it and every
rung below it are public and every rung above it is private. `none` keeps everything private, `plan` makes the
specification, the graph and the plan public and keeps the agents' documents and the instruction files private, and
`all` makes everything public. Then the form, in one sentence: `none` and `all` keep one repository, and a cut between
them makes two, whose direction B2 asks when the repository has commits; when the history stays private, even `none`
gives a public repository, holding only the project's own public paths. The three smaller choices are always asked, in one line with their suggestion,
whatever cut is suggested: the owner may choose another. B1's Watch out says what in this repository a cut would make
public that the owner may not want public. The rest is said when the owner asks. A rung cites only rungs at or below it,
so one cut is enough. *One cut instead of a side per document keeps every public text free of links into the private
side.* A doubtful rung starts private: *a file moved from public to private keeps its public history.* The archive is
beside the ladder and has no side to answer: each repository gets its own, `archive/` at its top, so an archived
document stays on the side it was on. With `cut: all` the agent layer is public and RATIONALE.md drops the owner's words
from its form; `agent_layer: both` keeps the full layer private and adds a contributors' `AGENTS.md` that cites only
public rungs.

**B2 decides what a push can never undo, so anything but a clear yes keeps the history private.** *A history kept
private costs only the public repository's past; one published cannot be called back.* With `private`:

- **Every one of the project's own paths gets a side, shown as one table:** `public` for what goes into the public
  repository, `private` for what stays, and for each ignored entry under a public path `local` (an environment file,
  installed dependencies, build output: it travels with the code and stays ignored there) or `private` (a backup, the
  owner's data: it stays where it is). The longest matching path wins, and a path no rule covers is private; a
  `private` path inside a `local` folder stays where it is while the rest of the folder travels. *A side remembered at
  the moment of a commit is a side forgotten once; a side written per path is checked by a tool at every commit and
  push.* Never `public` for the agent tool's files or an instruction file: the script refuses it.
- **A path published under another name is written `public as <name>`**: a public README kept beside the private
  one (`"README.public.md": "public as README.md"`), or the public repository's ignore rules kept in a file of their
  own (`"public-root.gitignore": "public as .gitignore"`). The private repository's own `.gitignore`, `.gitmodules`
  and `.gitattributes` never move: git reads them where they are. Two sources for one public name are refused. *A
  file renamed by hand after the split is a change the gate never saw.*
- **What is ignored on the private side stays ignored there.** When the rule that ignores a private file lives in a
  `.gitignore` that moves with a public folder, the setup gives the private side's root `.gitignore` that rule, and
  the dry run says so (`IGNORE  .gitignore`); the private commit refuses to add anything that was ignored before the
  run. *A rule that leaves with the public code would otherwise let the private commit take an environment file, a
  secret, into the history the owner keeps.*
- **The markers are the owner's words that must never be published**, drafted from what the repository shows and
  confirmed one by one; an empty list is written only as the owner's answer, and the gate then says no markers were
  given. *A secret scanner knows the shapes of keys, never the owner's name.*
- **The public identity is asked, never taken from git's configuration**, and an e-mail the old history used is
  refused unless the owner says yes to it. *The configured identity is the one every private commit carries.*
- **The public folder's name can be chosen** (`public_dir`); its default is the project's name. Say so in one line.

The two lists are written at the private repository's root, `public-paths.txt` and `public-markers.txt`, beside the
agent layer, the one place no cut makes public; the setup adds to the first a `setup` line for each file it writes on
the public side, one by one, and an explicit `private` rule wins over them. The markers file holds the markers and
nothing else, one a line: it has no comment syntax, so no header is written into it, and `public-paths.txt`'s header
says what both files are for. It is read as UTF-8, a byte-order mark and CRLF line ends handled, each line stripped,
by one function for the setup and the gate. A marker holding a line break, or folding to fewer than 3 characters, is
refused. *The pre-push
hook and every later session read them there, and a folder declared for the setup's sake would let anything into it.*

C3 and D1 have no frame: each is said under its label in the words given here. C3 is said to the owner as written
here, the bracket filled at each run with the candidates found in the repository, numbered:
"Actions I always ask you about first. You already decided which parts of the repository are public (B1), and what I may
send out under your name (C2). Here you can name actions in this repository that I must never take on my own; your list
becomes one line in AGENTS.md. From the repository, these look worth naming: [the candidates, one line each with why;
when one is already covered by an earlier answer, say which]. Keep any by number, add your own, or answer none." *An
owner who is not told what reserving does, and what earlier answers already cover, cannot tell a new candidate from one
already decided.*

**D1 is a closed box.** Ask it as one yes or no, in words such as "Do you want Airone Giallo's author's more
opinionated, less general rules for this project?", saying that without a yes they are left out, and without describing
what the rules say or how many there are. *The layer is the author's and may change; a question that summarised it
would drift from it, and the owner would answer the summary.*

**The answers no question asks.** The facts of §1 go in as `spec`, `plan`, `glossary`, `findings` (each a path or a
short phrase, written into the map as given; a path is written from the workspace root and in backticks, as the defaults
are, `` `<name>/docs/spec.md` ``), `owner_notes`, `frozen`, `copies`, `checks` (the project's own test and lint
commands) and `prune_after` (how long a rule may go unneeded); `spec`, `plan`, `glossary` and `findings` default to the
tree's own paths, and `public_dir` to the name in lower case. Anything not answered is written as a visible
`[to fill: …]` slot, never guessed. The invariants leave no slot: without any, `docs/invariants.md` says none is
recorded yet, and AGENTS.md has the agent propose one when the work shows it. *An invariant is found by the work that
depends on it; one demanded on the first day is a guess, written into the file every session reads.*

## 3. Running the script

Write the answers as one JSON object to a file in the session's scratch folder, not in the project:

```json
{"name": "Larder", "purpose": "a recipe book for people who cook for others, with what each dish contains",
 "mode": "conductor", "cut": "plan", "graph": "lite",
 "families": {"APP": "the application", "DOC": "the documentation"}, "outward": "gated",
 "claude_code_version": "<from claude --version>", "model": "<the session's model>",
 "machine": {"resources": "8 cores, 16 GB", "load": "nothing else", "limits": "one run at a time", "timings": "yes"}}
```

In the two-repository form add `move_from`, the owner's folder.

**Before the script, offer to move the owner's documents over to IDs** when their repository holds Markdown documents
without an ID (`markdown-docs` §1). Their documents must be committed or staged first, since `adopt` reads the tracked
tree. Run `doc-ids adopt --root <their repository>`, which writes nothing and lists each one: an ID for each document,
each path link to a document made an index link, a link to a heading made the heading's section ID, what it leaves and
why. Show its output whole, ask in one line, and end the turn there.
With a yes, `doc-ids adopt --root <their repository> --apply`, then commit it by the project's own rules (the
private-history direction refuses an unclean folder): the script then finds no document without an ID and writes the
full form, the index listing the owner's documents and its own, and its documents linked by ID. With a no, the script
still gives its own documents an ID but keeps every link by path and writes no index, and the handoff names `adopt`
as open for the owner. *Adopting rewrites the owner's documents, which the script never does unasked; asked before
the script, it lets the project start in one form instead of two.*

**When `adopt` stops at an `id:` that is not an ID of the kit** (another tool's field, such as a site generator's
`id: intro`), it has changed nothing and names each such file with its value; show that output whole, then ask the
owner, first and before any offer, to choose one of two answers: they free the `id:` field themselves (moving that
value to a field of its own, as that tool allows) and `adopt` runs again; or the project does not adopt IDs, and the
script keeps every link by path and writes no index, as after a no. *Overwriting the value breaks the tool that owns
it and keeping it leaves a document without an ID, so the choice is the owner's, and it holds for the whole project:
there is no other key and no exception per file.*

Then run the script, in four steps, with `--target` the workspace root: the project in the one-repository form; in the two-repository form `<folder>-nido`, beside the folder.
Both runs find the folder where it is: the real run writes the public side into it there, and the workspace's files into
`<folder>-nido`, as they must be once the folder has moved in:

1. The dry run, which writes nothing. Its first line says so; in the two-repository form the move, done last, and the
   new workspace follow, each a short line with its explanation below it, and when the history is published
   `HISTORY`, what goes public with the folder: its commits, branches, tags, replace refs and other refs. Then each
   repository has its own section, the owner's first: the files it already has, each line starting with what the real
   run does to it (`BACKUP`, `REPLACE`, `APPEND`, `REMOVE`, `MOVE`, `KEEP`), with `LISTED` for each link of the owner's
   documents to a file the run removes or moves, and the new files, `CREATE`, grouped by folder. Last, in a section of
   its own, the lines of `carry`, which the session carries over after the run:

   ```sh
   python3 <airone-giallo>/skills/setup/scaffold.py --answers ANSWERS.json --target <root> --dry-run
   ```

2. Show the owner the dry run's output whole and as it printed, in a code block, say in one line what a yes starts,
   and end the turn there: the real run waits for the owner's word and never runs in the same turn as the dry run.
   *The preview is where a wrong answer costs nothing, and only if the owner reads it before anything is written.* An
   answer the owner changes goes into ANSWERS.json, and the dry run is shown again.
3. In the two-repository form, with the owner's yes, the workspace: `git init <folder>-nido`, beside the folder. *The
   real run writes into it; the folder itself moves only at the end (§4).*
4. With the owner's word, the real run, which lists every file by the same sections, with what happened to it first:
   `DONE`, `KEPT`, `SKIPPED` or `FAILED`. *Before the run the question is what will be done, after it whether it was.*

   ```sh
   python3 <airone-giallo>/skills/setup/scaffold.py --answers ANSWERS.json --target <root>
   ```

**When the history stays private, `--target` is the owner's folder itself, and the steps are these.** No `move_from`,
no new workspace and no move of the folder: the script does every deterministic step, and each yes stays the owner's.

1. **The dry run** says that the folder stays and that the public repository is created inside it, then lists the
   project's own paths: `MOVE` for each public path and each `local` entry, `STAYS` for a private entry under a public
   path, `IGNORE` for a rule the public repository must get because the one that ignores an entry now stays private,
   and `LISTED` for private code that reaches public code. Then the setup's own files as above, and **the gate** on the
   files that would be public, read where they are: the declared paths, the agent tool's files, the markers, the
   secret scan, the ignore rules, the identity, and the images and binary files, listed and not read. *A gate that
   runs only after the move finds a problem when the files it would fix are no longer tracked where they were.*
2. **A gate that finds anything stops here.** Each finding is fixed in the project's own content, as commits in the
   private repository, where the history records why; then the dry run again, until the gate is clean. *The fresh
   public commit is the clean tree, and the private history keeps every scrubbed version where it does no harm.*
3. **The owner's yes to the dry run, then the real run.** It runs the gate again and refuses before writing anything
   if it fails, or while a `core.hooksPath` is in effect (git would run the hooks from there and never the public
   repository's gate; the refusal names the command that unsets it, and `--first-commit` checks again); then it moves the paths, writes the setup's files and the two lists, creates the public repository
   with the public identity and a root `.gitignore` that ignores the agent tool's files whatever their case, stages
   both repositories, and runs the gate on what is staged and
   `check-links` across both. It records every act as it goes, in the private repository's `.git` folder. A finding on
   the public side, or a public file citing the private side, stops it before any commit, and its last line is the
   one command that undoes it, `scaffold.py --target <root> --undo`: run it first, then fix, then run again. The undo
   checks the whole record before it changes anything: every path in it must lie inside the project, symlinks
   resolved, or it refuses the record as one the run did not write; every path must be as the run left it, every
   place a thing returns to must hold nothing, and a folder the run made must hold nothing else. An empty folder the
   run did not make is never removed, anywhere: at a return place, in the public folder or inside a moved folder, it
   is an obstacle like any other. On any obstacle it lists them all,
   changes nothing and exits non-zero; once the owner has dealt with them, it is run again. A run stopped between an
   act and its record is settled from the disk: the thing is whole at its old place, whole at its new one, or an
   obstacle named as such. The index is the one thing the undo does not check after such a stop: a run stopped while
   it stages leaves an index its record cannot tell from one changed since, so the undo puts back the index kept
   before the run whatever it holds then, and what was staged or unstaged after the stop is undone in the index,
   never in the files. *Staging is one git command the run cannot record halfway, and the run starts from a clean
   tree, so the index kept before it is the one the owner had.* The undo then compares the tree with the state
   recorded before the run, every file by its content hash and mode except under the `local` entries, compared by
   name, size and time; every folder; the index by its entries; and the status; and its last line says so. A
   private document whose link to the code the move changed is listed for the session, never a stop: it now links to
   `<public_dir>/…`, a private-to-public link.
4. **The gate's report goes to the owner whole, and the first commit waits for their yes**, given after reading it:

   ```sh
   python3 <airone-giallo>/skills/setup/scaffold.py --answers ANSWERS.json --target <root> --first-commit
   ```

   It refuses when what is staged is not what the gate passed, writes the public repository's `pre-push` hook first,
   which runs `check-public` on every object a push sends, runs the gate once more, makes the public repository's
   first commit, registers it as a submodule, and commits the private side, refusing a private commit that would add
   anything ignored before the run. A run that failed midway, a private pre-commit hook refusing the private commit
   for one, is finished by running it again: each step already done is checked and kept. Once it is done, the record
   of the real run is removed. *The gate runs on what is staged and the hook on what is pushed, so nothing reaches a
   remote that no gate read, and no public commit exists without its hook.*

What it writes, the dry run lists file by file: at the workspace root the agent layer (`AGENTS.md`, `CLAUDE.md`,
`RATIONALE.md`, the git-ignored `local-machine.md`) and the `.gitignore`, an allowlist in the two-repository form; at
the top of each repository `.ignore` with `archive/`, `archive/README.md` and the archive's log `archive/LOG.md`; on
each rung's side `ai-docs/` with the status file, the handoff (a first state written from the answers, a first log
with no entry yet) and a README for each of its places, a README in `docs/` and in `plan/` when the folder is new,
`docs/glossary.md` when absent and no other glossary is answered, `docs/invariants.md` when absent, and `graph.yml`;
`human-docs/README.md` and the `sources/README.md` manifest on their chosen sides; at the top of each repository
`ID.md`, the index of the documents' IDs, the owner's listed with its own; and for each old instruction file of the
owner's repository its backup in the workspace's archive, then the file replaced by the setup's own or removed. Every
document it writes is born with its own `id:` (`markdown-docs` §1), and links to the others it writes, and the
instruction file to them, through the index (§6). *A document linked by path from its first day is one more link to
rewrite when the project moves over later.* When the owner's repository still holds a document without an ID (the
move before the script declined), the index is not written (`KEPT`, with the reason) and every link stays a path. An
existing `ID.md` is written again, never refused: it holds only what the documents say.

`--help` lists every answer as a flag; a flag overrides the file.

- **The private history needs the `gitleaks` command.** The gate's secret scan is gitleaks, never reimplemented;
  without it the script refuses before writing and names the install. Ask the owner to install it; do not work around
  it. *A gate that skips its secret scan reports a clean tree it never read.*
- **The graph step needs the `specgraph` command.** The script runs `specgraph init` from the PATH, and only when no
  command is there `python -m specgraph init` with its own interpreter, if the module is importable there; with
  neither it reports the step SKIPPED with the install command, and exits 1. Ask the owner to install it; do not work
  around it. *A tool installer puts the command on the PATH and keeps the module out of every other Python, so the
  command is the one looked for first.*
- **The exit code is the report.** 0: every step done or kept. 1: a step was refused, skipped or failed, each named
  in the report. 2: the answers are invalid. *A setup that says "done" over a step it skipped is the failure this
  script exists to prevent.*
- **An old instruction file of the owner's repository is backed up, then replaced or removed.** Each `AGENTS.md`,
  `CLAUDE.md` and `.claude/CLAUDE.md` there is copied into the workspace's archive as `archive/<NAME>-before-setup.md`,
  a name no tool loads, with only the `archived:` stamp the archive requires added; the copy is read back and compared
  with the original before the file is replaced by the setup's own or removed, and a copy that differs leaves the file
  as it was and fails the step. A backup of that name already there stops the run, even with `--force`. *Once the file
  is replaced the backup is the only copy of the original, and a copy nobody compared is the one that is lost.*
- **In the two-repository form the agent tool's files move to the workspace's root.** When the owner's folder has
  `.claude/` (settings, commands, agents, skills) or `.mcp.json`, the real run moves each to the workspace's root,
  before the folder itself moves; a `.claude/CLAUDE.md` in it is the old instruction file's, backed up and removed
  first, so it never moves. They stay tracked there: the allowlist names them, and only `.claude/settings.local.json`
  stays personal. The same holds with `agent_layer: both`, since the contributors' layer is their short `AGENTS.md` and
  the rest of the agent layer is private. A file of either name already at the workspace's root stops the run. In the
  one-repository forms they stay where they are. *They belong to the agent layer, which this form keeps private, and
  Claude Code reads the project's `.claude/settings.json` from the folder a session starts in, which is now the
  workspace's root.*
- **Any other existing file stops the whole run before anything is written.** `--force` replaces the other instruction
  files (the machine file, the workspace's own AGENTS.md and CLAUDE.md, the workspace's allowlist `.gitignore`); a
  record (RATIONALE.md, the status file, the closed file, the handoff, the archive's log, the graph file, the folders'
  READMEs, the invariants file) is never replaced, even then, and is reported KEPT. An existing `docs/` or `plan/` gets
  no index and only the files it lacks (the glossary, the invariants file), which changes none of its own; `.ignore` and
  a one-repository `.gitignore` only get the lines they lack. *An empty status file written over a full one deletes the
  project's history.* A project's own `docs/invariants.md` is loaded as it is, so invariants carried over from its old
  instruction file stop the run: add them to that file with the owner, and leave `invariants` empty. *The script never
  writes into a file of the project's, and paragraphs it dropped would be lost unseen.*

The templates in `templates/` use the syntax the script implements: `{{name}}` is a value, `{{#name}}…{{/name}}`
keeps its body when the answer is true or non-empty, `{{^name}}…{{/name}}` when it is false or empty; a tag alone on a
line takes the line with it. A slot with no answer stops the script, so a template and its answers cannot drift apart
unnoticed. `templates/tree/` mirrors the folders the script writes. To change what a project gets, edit the template
and the answer it reads, with a test.

## 4. After the script

First, with an old instruction file, carry each part from its backup to the place its line in `carry` names, in that
document's own form (the frontmatter of `markdown-docs`, the status file's identifiers), and leave out what was
confirmed dropped; the parts placed in `docs/invariants.md` are already there. The setup is not done before every line
is carried; each line's part carried, delete that line from the handoff's next step, where the script wrote them all.
*The backup keeps the content, but a part nobody carries is a ruling no session reads, and the handoff tells a session
that opens before the end what is left.*

The checks are Airone Giallo's installed commands, never copies in the project: `uv tool install ./graph` and
`uv tool install ./tools`, from the clone or from the plugin's copy of it, give `specgraph`, `check-status`,
`check-archive`, `check-links`, `check-frontmatter` and `doc-ids`, with the tools' other commands; `pipx install` takes the same
arguments, and `pip install` works inside a project's own venv. Ask the owner to install them. *A copied script
is a second copy that the next version does not reach.* The two document checks read the tracked tree, so first
stage what the script wrote, `git add` in each repository it wrote into; staging is undone by `git reset`. Run each
check and read its output; the script's report is a claim, these measure the files. In the two-repository form the
folder is still at its own path while they run: a public path written `<name>/…` below is in the folder, which is the
session's own, and a workspace command runs from `<folder>-nido` (`cd <folder>-nido && …`, or the check's `--root`). The
one check that needs the folder inside the workspace, the links across both repositories, runs with the move (below).

0. When the script reported `ID.md` as `KEPT`, not written (the owner declined the move before the script), the
   documents link by path and the link check holds no ID; the move stays open for the owner, as the handoff says.
   When they rule it later, it is the same `doc-ids adopt`, dry run first: the public repository first,
   `--root <folder>`, then the workspace, so the public IDs exist when the workspace's links are rewritten; it gives
   the setup's documents their index links too. *An index written beside documents without IDs would make the link
   check refuse each of them, so the script leaves the whole move to one ruling.*
1. With the graph: `specgraph lint` reports 0 errors; in the two-repository form, with the graph public, it runs in the
   folder, where `graph.yml` is.
2. With the status file: `check-status ai-docs/status.md ai-docs/closed.md`, adding `--graph` and the graph's path
   with the graph, reports 0 errors and prints the first free ID of each family.
3. `check-archive` reports 0 errors; in the two-repository form `check-archive` in the folder for the public
   repository's own archive, and `check-archive --archive <folder>-nido/archive` for the workspace's, which holds the
   backup.
4. `check-links --cut <cut>` reports 0 errors; in the two-repository form `check-links` in the folder, which holds the
   public repository on its own, and after the move `check-links --root <folder>-nido --public <name> --cut <cut>`,
   which walks both and holds each side to the cut.
5. `check-frontmatter --all` reports 0 errors; in the two-repository form in each repository, `--root <folder>-nido` for
   the workspace.
6. `git check-ignore local-machine.md` prints the file's name (`git -C <folder>-nido` in the two-repository form, whose
   `git status` after the move's commit is clean).
7. With the handoff, replace the **Checks** line of its state with what steps 1 to 6 reported, each result beside its
   command. *The script writes the state before any check runs, so it says they have not run; only the agent that ran
   them can record what they measured.*
8. `grep -n 'to fill' AGENTS.md local-machine.md`, adding the handoff's state at its path in the map and, with
   `agent_layer: both`, the contributors' `<name>/AGENTS.md`, lists the slots left; give them to the owner as one
   list. *Name the files: an agent's shell may wrap `grep` in a search that skips what git ignores, and
   `local-machine.md` is ignored.*
9. Read the written AGENTS.md and `docs/invariants.md` whole with the owner. *They will be bound by them; the first
   reading is theirs.*

Then, in either mode, list for the owner the choices the setup made that they did not: how something was numbered or
named, where a document's content was placed, a wording carried over or changed, what of an old file was dropped; each
with its why where it is not obvious, and each a choice until the owner confirms it. *The owner confirmed the answers,
not what the agent made of them, and a choice nobody lists is a decision nobody took.*

Then propose a local commit of what was installed, by the project's own commit rules: in the two-repository form one in
the public repository first and the workspace's after it, with the updated gitlink, *so the gitlink names a commit that
exists.* When the whole history may be public, both are made after the move and after the link check across both
repositories (below). *A public commit made before the check that can stop it is one more commit in a history that
becomes public.* First fix, with the owner, each link the run reported `LISTED`. *The script never edits the owner's
documents, so a link it leaves dead stays dead until a session fixes it.* The public commit removes the old instruction
file; its earlier versions stay in that repository's history, which the owner should know before anything is pushed.
Anything outward follows the answer to C2. When the history stays private the two commits are the script's
(`--first-commit`, §3), after the gate and the owner's yes; the checks above then run from the owner's folder, which
is the workspace, and the links across both repositories have already been checked by the real run. Nothing moves
afterwards.

**In the two-repository form the move and the two commits come last** when the whole history may be public, with the
owner's yes, once the checks, the choices and the fixes of the listed links are done. Before the yes, say plainly that
the folder's path changes from `<folder>` to `<folder>-nido/<folder>`, that the editor, scripts and Claude Code's
per-path memory do not follow, and that moving the folder back undoes it. Then, with absolute paths only (`<dir>` the
folder's parent), since the session's own folder is the one that moves:

```sh
mv <dir>/<folder> <dir>/<folder>-nido/<folder>
git -C <dir>/<folder>-nido config -f .gitmodules submodule.<folder>.path <folder>
check-links --root <dir>/<folder>-nido --public <folder> --cut <cut>
git -C <dir>/<folder>-nido/<folder> add -A
git -C <dir>/<folder>-nido/<folder> commit -m "Install Airone Giallo"
git -C <dir>/<folder>-nido submodule add <its remote URL, or ./<folder> without one> <folder>
git -C <dir>/<folder>-nido add -A
git -C <dir>/<folder>-nido commit -m "Install Airone Giallo; add <folder> as a submodule"
git -C <dir>/<folder>-nido status --short
```

`git submodule add` on a path that already holds a repository adopts it where it is ("Adding existing repo"); never
`git submodule absorbgitdirs`, which moves the folder's `.git` into the workspace. *With its `.git` inside, the folder
is still a repository of its own, so moving it back undoes the move.* The `.gitmodules` line declares the folder
before any commit, so the link check reads it as the public repository, and `git submodule add` comes after the public
commit. *`git submodule add` needs a commit in the folder, and a folder with no commit yet would stop it with the
folder already moved.* A link check that reports errors stops there, before either commit, and the errors go to the
owner. Nothing after these commands needs the session: close by giving the owner the new path,
`<folder>-nido/<folder>`, and telling them to open the next session at `<folder>-nido`. *The editor, scripts and Claude
Code's per-path memory still point at the old path, where nothing is left.*

## 5. What the script does not do

When the whole history may be public, it runs no `git submodule` and no other git command that changes anything,
commits nothing, and moves nothing of the owner's but the agent tool's `.claude/` and `.mcp.json` to the workspace's
root (the move of the folder itself is the session's, with the owner's yes). When the history stays private, it moves
the paths declared public and `local`, runs `git init`, `git add` (which records the moved files as gone from the
private side) and the gate, and with `--first-commit` writes the public repository's `pre-push` hook, then makes the
two commits and runs `git submodule add`: each a
step the dry run names, refused before writing when its precondition fails, and, in the real run, recorded so that
`--undo` can reverse it. In either direction it deletes nothing but an old instruction file of the owner's repository
once its backup has been read back equal to it (the undo puts the original back from its record), copies no script
into the project, writes no CI workflow (the lines a project copies into its own are in Airone Giallo's
`tools/README.md`), and carries no document's content into the tree: that is a session's work with the owner, file by
file, and so is the scrub of what the gate finds. Not done yet: injecting the agent layer into the public checkout,
several public folders under one workspace, `.git/info/exclude` in place of a visible ignore block, and a gate on a
whole history for the direction that publishes it.
