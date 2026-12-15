---
name: markdown-docs
description: How to write, find, move and correct a project's Markdown documents. Load when creating or editing any .md file in a project's docs.
---

# Markdown documents that stay useful

For the `.md` files inside a project: design notes, decision records, plans, logs, runbooks, READMEs. The aim is
documents that can be found again, trusted and corrected. Each rule carries its reason in italics. `DOCS` (in a project
laid out by Airone Giallo, `docs/` or `ai-docs/`) stands for the documentation folder the project names in its
instruction file.

## 1. Frontmatter

```markdown
---
title: Crash-safe saving
id: ID-a91c04e7f2
description: How the editor keeps a saved document through a crash, and the two designs that were rejected.
type: design
status: active                       # only on types with a lifecycle
created: 2025-03-04
updated: 2025-03-11T09:42:17+00:00
tags: [saving, journal]
---
```

- `title:` is what tools display and a fuzzy search matches.
- `id:` `ID-` and 10 random lowercase hexadecimal digits, drawn when the document is created (`doc-ids new`, in
  Airone Giallo's `tools/`), written once and never changed, not on a move, a rename or a rewrite. *Every link cites
  the ID (§6), so a document keeps its links wherever it moves, the archive included.* One prefix for every
  document: the kind stays in `type:`, and a folder's `README.md` stands for its folder.
- `description:` is the line a reader uses to decide whether to open the file. Write it last.
- `type:` answers "every decision record" without reading anything. The project fixes the list.
- `status:` is the document's lifecycle (`active`, `closed`, `superseded` by default), only on types that can be
  finished. *It answers "which plans are live" without opening a file, if nobody invents a fourth value.* It is never
  a work item's status: that lives in the project's one status file.
- `tags:` prefer an existing tag to a new one. *Two tags for one subject split every query.*
- `created:` `YYYY-MM-DD`, written once, never changed, not on a move or a rewrite. *It is what makes "what did we
  think in spring?" answerable.*
- `updated:` `YYYY-MM-DDTHH:MM:SS+00:00`, set on every substantive edit, in the same edit. *A date alone cannot say
  which of six documents touched today was touched last.* One format and one offset across the corpus, UTC: *tools
  sort the field as text, and a local offset breaks the order around daylight saving.* Take the stamp from the clock
  inside the command that writes it, since an agent has no clock of its own:

  ```sh
  sed -i "s/^updated: .*/updated: $(date -u +%Y-%m-%dT%H:%M:%S+00:00)/" DOCS/the-document.md
  ```

- `archived:` `YYYY-MM-DDTHH:MM:SS+00:00`, the time a file was moved into `archive/`, present only on files there,
  written once, in the commit that moves it, and never changed. *The renames that apply to an archived file are those
  dated after it, and a rename and an archiving on the same day still order.*

A project without frontmatter need not start; where it has it, keep it complete. *A half-annotated corpus returns a
subset that looks complete.*

## 2. Read the index before the documents

Three steps, cheapest first; stop at the first that answers the question: the list (`title`, `type`, `tags`),
then the summaries (add `description`), then the bodies of the few documents the first two picked. *Two orders of
magnitude separate scanning the index from reading the folder.* Standard tools do it:

```sh
# the list; add description to the pattern for the summaries
find DOCS -name '*.md' -exec awk 'FNR == 1 && !/^---$/ { nextfile }
  FNR > 1 && /^---$/ { nextfile }
  /^(title|type|tags):/ { print FILENAME ": " $0 }' {} +
```

An index helps only if it is true: *a stale `description:` makes the right document skipped with confidence.*
Below about fifteen documents, list and read them; above a few hundred, add a ranked full-text search.

## 3. Drafting

1. Search first (§2). *A second document on a subject splits the answer, and neither half is trusted.*
2. State the question the document answers in its first three lines; if you cannot, it is not ready.
3. Mark what is measured (with date and method) and what is inferred, never both in one unmarked sentence. *That
   is how a guess becomes a fact nobody checks again.*
4. No document carries a table of item states: work and its state live in the status file, and a document that
   reports on items cites them by ID (`doc-discipline` §1).
5. Write `description:` last.

## 4. Editing: correct in place, never silently

- A claim that turned out false gets a correction entry (✏️): what was claimed, what is true, how it was found.
  *The history is part of the value: without it the bad conclusion is worked out again.*
- A changed approach gets a CHANGE OF PLAN heading (🔻). *Buried in a paragraph, it is missed.*
- A rejected option keeps its reason (❌). *Without it the option comes back.*
- A state written anywhere but the status file is a copy: cite the item instead. *A table of states in two places is
  updated in one, and the reader cannot tell which.*
- Never write a count: "the suite has 212 tests", "nine items are open", "the three services". *It is wrong by the
  next commit and nobody edits a design document to fix an integer.* Cite the command that counts, not its answer.
- A document that reasons does not report progress: "done", "landed", "not yet implemented", "the code currently does".
  *Such words are true for one commit and the prose around them for months, so they go stale on a different schedule.*
  Progress lives in the status file (`ai-docs/status.md` in a project laid out by Airone Giallo); a plan or log may
  record what it delivered, dated and in the past tense.
- Operational documents (runbooks, setup, recovery) change in the same session as the change they describe. *An
  out-of-date one is trusted.*
- Do not restructure a document you were asked to add one line to. *A rewrite hides the change in a diff nobody
  can review.*

## 5. Status markers

One meaning each, placed where a reader scans. *A marker on every line is a marker on none.*

Airone Giallo's default, for state: ✅ done and verified · ⬜ not started · 🟡 partial, or done but unverified · 🔴 a
problem or risk; for corrections (§4): ✏️ CORRECTION of an earlier claim · 🔻 CHANGE OF PLAN · ❌ considered and rejected.
The project fixes its own markers, one meaning each, in its instruction file.

## 6. Paths, links, moving

- A link to a document cites its ID through the index: `[crash-safe saving](/ID.md#id-a91c04e7f2)`, the anchor the
  ID in lower case. *A path breaks when the file moves, and inside the frozen archive or another repository nobody can
  repair it; an ID never moves.* `ID.md`, at the repository's top, lists every ID with the path it names now; one
  click lands on its row, a second on the file. It is written by `doc-ids index` and the commit's hook, never by hand.
- Documents are always linked by ID; the choice between a link and prose is for sections only. *Linking a document
  costs no more than naming it, and only the link is checked.*
- Link a section by its `SEC-` ID when the reference matters and must not break; name it in prose when you are only
  saying roughly where something is. *A link is checked and survives a move; prose is neither, which is fine for a
  pointer nobody depends on.*
- A section gets its ID when it is first linked, `doc-ids section ID-… "Its heading"`, which writes the anchor
  before the heading's text and prints the link: `[retry on timeout](/ID.md#sec-3f9a1c04b2)`. Adding it is not a
  substantive edit: `updated:` stays, and it may go into a document you do not own. *An anchor changes nothing a
  reader sees, and the section's author loses nothing to it.*
- A section ID once given is never removed, even when nothing cites it any more. *An archived document may still
  cite it, and an archived document is never edited.*
- A section in a document that cannot be edited (archived, the owner's notes, another repository) is cited by the
  document's ID and named in prose, unchecked. *Its anchor would be an edit nobody may make.*
- Another project's document is cited as `<project>:ID-…`, resolved and checked through `id-projects.txt` (a line
  per project: its name and where its checkout lives), or as a link to its `ID.md` on the forge. *Random IDs are
  unique across projects, so the name says where to look and the ID what to find.*
- A file that is not a document (a script, an image, a data file) is linked by path. A path in prose is written from
  the project root (`DOCS/design.md`). A link's target follows the renderer, on most forges relative to the linking
  file.
- Move with `git mv`, or Airone Giallo's `move-paths`, which also re-points the path links. A link by ID needs
  nothing: the index is written again at the commit, and `check-links` fails on one that no longer matches. *The
  index is the one place a path is written, so it is the one place a move changes.*
- Archiving moves the file and keeps its `id:`, so every link to it still lands, from live documents and from the
  archive alike. *An archived document's own links are frozen, and only an ID still points at the right file when
  their targets move later.*
- Where the documents are linked by path (a project that has not adopted IDs; `doc-ids adopt` moves one over, a dry
  run first), a move is followed by fixing the links that point in: `rg -n 'old-name.md' -g '*.md'`, ripgrep because
  it honours the `.ignore` that keeps the archive out, where a plain `grep -r` would list frozen links to repair. *A
  bare move leaves every inbound link dead, and nothing warns.*
- Run anything that rewrites files on a clean tree, so `git checkout -- .` undoes it.
- A frozen folder (an archive kept unchanged) gets its dead links reported, not repaired.
- Finish every move by proving no local link is dead. Airone Giallo's `check-links` (in `tools/`) does it, anchors,
  IDs and the ladder's sides included; without it, this loop, no output being the bar:

```sh
find . -name '*.md' -not -path './.git/*' | while read -r f; do
  awk '/^ *```/ { c = !c; next } !c' "$f" | grep -oE '\]\([^)]+\)' |
  sed 's/^](//; s/)$//; s/[ #].*//' | grep -vE '^([a-z]+:|$)' |
  while read -r t; do
    case $t in /*) p=".$t" ;; *) p="$(dirname "$f")/$t" ;; esac
    [ -e "$p" ] || echo "DEAD: $f -> $t"
  done
done
```

## 7. Optional: the `iwe` tool

Where the documents are an `iwe` workspace (`.iwe/` is present), `iwe` does §2 faster; setup, the commands and
the one hazard (`rename` and `normalize` rewrite every file they touch) are in [references/iwe.md](references/iwe.md).
Read it before the first `iwe` call in a project.

## 8. Prose and secrets

- Lead with the finding, then the evidence, not the story of finding it.
- Tables for more than two dimensions; prose for reasoning.
- A word is written in one of three ways, never mixed: a defined term, capitalised and in italics (*Order*), is the
  concept exactly as the project's glossary defines it; a code name in backticks (`Order`) is a name in the code,
  something called, passed or returned; the plain word (order) is the ordinary word, used only where no defined term
  could be meant, and a sentence where it could be read as the term is rephrased. *The reader never guesses which is
  meant: the capital marks the term in mid-sentence, the italics tell it from a word capitalised because it opens a
  sentence, and bold stays free for emphasis.*
- Only a word the glossary defines is written as a term; coining one adds it to the glossary in the same change. *A
  term with no entry promises a definition the reader cannot find.*
- Where a term and a code name share a spelling, the form follows what the sentence is about: the concept is *Order*,
  the value in the code is `Order`. *Both are right somewhere, and only the form says which one this sentence means.*
- In Airone Giallo's skills italics also carry each rule's reason: a term is a capitalised word or short noun phrase
  inside a sentence, a reason is a whole sentence. *Without the difference, a reader of a skill takes an italic reason
  for a term.*
- Never write a key, token, password, credential or hash into a document, note, pasted log or commit message.
  *A secret in a Markdown file is in every clone and every copy of the history.* Write the form of the command
  that hides it.
