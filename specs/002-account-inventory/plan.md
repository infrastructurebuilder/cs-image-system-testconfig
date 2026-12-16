# Implementation Plan: Everything in the AWS account and the Google Cloud project is listed and classified before anything is torn down

**Branch**: `feature/002-inventory` | **Date**: 2026-12-11 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/002-account-inventory/spec.md`

**Note**: This template is filled in by the `/speckit-plan` command; its definition describes the execution workflow.

## Summary

The operator needs every resource in the AWS account and the Google
Cloud project listed and placed in one of five classes, on evidence,
before specification 001 removes anything.

The plan is one command of this repository's own, `scripts/inventory`,
written in Python and run with `uv` on the operator's local machine,
never in CI. It derives, by rule, the list of every read-only listing
call that needs no input (2,692 operations for AWS, proven read-only
against AWS's own reference; every `list` method that is an HTTP GET
for Google Cloud), makes each one in every region that is switched
on, and records for each whether it answered, answered that nothing
can exist there, or was left unread. It reads the system's records
(`meta-state/` and the OpenTofu state files, each by one S3 read that
takes no lock, checked again at the end), classifies every resource
by seven ordered rules, compares each take with the classified one on
the six fields the specification names, and changes the classified
inventory only on the operator's word. Everything it finds stays in
`_private/account-inventory/`. Its terminal output is seven counts.
Its `check` exits 0 only when nothing is unread, unclassified,
different or urgent.

The design is in [research.md](research.md); the entities in
[data-model.md](data-model.md); the command, the files and the
committed tables in [contracts/](contracts/); the walk in
[quickstart.md](quickstart.md).

This plan writes design only. Ten points are the operator's to decide
before the tasks are written; they are listed under "Decisions for
the operator".

The specification was amended on 2026-12-16, after the walk reached
its decision step; what that changed in this design is under "The
amendment of 2026-12-16", below, and in research R15.

## Technical Context

**Language/Version**: Python 3.12 or later, run with `uv`; a POSIX
`sh` launcher (`scripts/inventory`).

**Primary Dependencies**: `botocore` (one exact version, pinned: the
catalogue is derived from its service models); `google-auth` with its
`requests` transport; `PyYAML`. Development only: `pytest`, `ruff`,
`pyright`, and `google-api-python-client` (one exact version, for the
API descriptions it ships). Declared in `scripts/pyproject.toml`,
locked in `scripts/uv.lock`; nothing at the repository's root
(research R1).

**Storage**: files under `_private/account-inventory/` (JSON lines,
JSON and YAML), never committed. The catalogue and its tables are
committed under `scripts/account_inventory/data/`: they name the
clouds' operations, nothing found in an account.

**Testing**: `pytest` over synthetic fixtures, botocore's stubber and
a fake HTTP transport; no network and no account. Run through `just`
(decision D1). The tree's own acceptance tests (`just test`) still
run after every change.

**Target Platform**: the operator's local machine. Never CI: the
command refuses when it finds itself there (FR-007).

**Project Type**: a single command-line script.

**Performance Goals**: none set. How long a take runs is unknown
until the first take measures it (research R12); by arithmetic,
between a quarter of an hour and two hours. The fast tests are
written to finish within a minute.

**Constraints**: reads only, in both places (FR-001); switches
nothing on; makes no call that bills unless the operator allows it by
name (FR-002); prints only counts (FR-012, FR-013); its own writes
are only in the store and the outside copy (FR-008, D7), while the
clouds' sign-in libraries keep their own credential caches on disk,
which are theirs, not the script's (research R13); edits no file the
release owns (Principle VI); the repository is public.

**Scale/Scope**: about 39,100 AWS calls a take over the 17 regions
that are on by default (2,692 operations in 383 services), about
2,500 more for each further region; some thousands of Google Cloud
calls (at least 872 list methods in 145 APIs; the catalogue build
gives the exact figure). How many resources the two places hold is
unknown until the first take, and is never published.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

Checked against
[the constitution](../../.specify/memory/constitution.md), as amended
to 1.0.1 by the operator's decision D9: the amendment is made before
`/speckit-tasks`, and the tasks wait for it.

| Principle | Result | How |
| --- | --- | --- |
| **I. Purpose first** | passes | The specification names its users (operators; a plugin author and whoever releases the system) and its `GOALS.md` line ("Meta-workflow", its first step). |
| **II. Acceptance is executable** | passes (under 1.0.1) | It ends in a command that passes or fails: `scripts/inventory check` (exit 0 or 1), and `just state-query --strict` before and after. A check that could not run does not pass: with no settled take the check prints dashes and exits 1. The amended list names "the check of a tool of this repository's own (Additional Constraints)" (D9). |
| **III. Nothing irreversible by default** | passes | Nothing is destroyed, changed, started or stopped; no real run is made. No Okta or OPA object is read or touched: the identity root's state files are read by one GET each and their objects are skipped unread. |
| **IV. Records and emission are written by runs** | passes | `meta-state/` and `generated/` are read and never written. No record is dropped. The strict state query passes before and after. |
| **V. Public by construction** | passes | Everything found stays in `_private/`, which git ignores and the public-safe gate refuses; the script proves both before it writes. What is committed is code and public tables. The hook is never bypassed. If `scripts/uv.lock` trips the gate's soft rule, the remedy is an allowance by decision in `cfg/_config.yml` with its reason (research R1). |
| **VI. The release owns its parts** | passes | No release-owned file is edited: not the `Justfile`, the workflows, `CI_SETUP.md`, the hook, `.gitignore`, `tfmodules/` or `.csis-version`. The script, its dependencies and its justfile live under `scripts/`. Nothing here reads another repository's checkout. |
| **VII. A budget, and subtraction preferred** | passes | Stated below. Nothing declared grows. The repository gains one program, with its reason. |
| **VIII. One source per fact** | passes, with one duplication named below | The places, the repository's name, the state files' locations and the configuration's id are read from the declarations and the records, never written again in the script. What the inventory finds is in no document. The rule that makes the mark's value from the id is written again in the script. |
| **IX. Tests guard what a user would meet** | passes | No image or modification test is declared or changed. The script's own tests assert what the operator meets: a refusal, a count, a class, an exit code. Where they assert the wording of the seven lines, the wording is the requirement (FR-012, FR-013). |
| **X. What a change makes false is part of the change** | passes | Listed below, each with where it is corrected. |

### The additional constraints

| Constraint | Result |
| --- | --- |
| The `Justfile` is the single entry point, and it is the release's | holds under 1.0.1 (D9): the script is a tool of this repository's own, outside the release's files, with a `Justfile` of its own under `scripts/` (D1) |
| The command is the release `.csis-version` pins | holds: the walk's `just` recipes run the pinned release; the inventory needs no release |
| `develop` and `main` | holds: work on `feature/002-inventory`; nothing committed or pushed unless the operator asks |
| Credentials through the environment only | holds: the operator's own sign-ins; none created (edge case "Credentials") |
| Google Cloud spending is the operator's own money | holds: nothing is created; the reads that bill are named and are the operator's to allow |
| The AWS account and its networking are shared | holds: reads only; the networking is classed "shared, kept" |
| No overlays | holds |

**Development workflow**: this plan names **no real run**. A take
reads both places and writes no record of the system, so point 5 of
the definition of done is recorded as not applying. The walk is the
acceptance (point 3).

**Gates not passed cleanly**: none under 1.0.1. Against 1.0.0 the
"single entry point" constraint and Principle II's list would be
deviations; the operator chose to amend them before the tasks (D9),
so `/speckit-tasks` waits for the amendment.

### Principle VII: the budget

| What | Before | After |
| --- | --- | --- |
| Declared images | unchanged | no declaration is added, changed or removed |
| Declared instances | unchanged | the same |
| Declared storages | unchanged | the same |
| Declared groups | unchanged | the same |
| What stands on AWS | what stands today | exactly the same: nothing created, changed, started, stopped or deleted |
| What stands on Google Cloud | what stands today | exactly the same; nothing billable is created |
| What a take costs | | nothing standing. For each take, only the reads that bill and that the operator allowed: about twenty S3 requests for the state files, each file's read and its re-check at the end (about $0.000008 in all), and one request for each bucket listing if allowed. Cost Explorer's calls ($0.01 each) are never made by default. CloudTrail's event history is free to read. |
| A full bake of the tree | what it takes today | unchanged: no declaration and no emission moves; `just config-drift` reads the same `generated/`. The copy of the tree that `config-drift` and `full-test` make grows by the script's source, some hundreds of kilobytes; its environment is kept outside the tree. |
| Records | | none written, none dropped |

**Growth, and its reason**: the repository gains a program of its own
under `scripts/` (some fifteen modules, ten tables, their tests). It
is the one thing this plan adds. The reason is the specification's:
the inventory must be taken by a command of this repository's own,
outside the release's files and never in CI (FR-007), because a
public repository's job logs are public and the inventory needs no
release of the system.

**Subtraction**: none here. This specification is what makes
specification 001's subtraction safe.

### Principle X: what this change makes untrue

| # | Statement | Where | Corrected by |
| ---: | --- | --- | --- |
| 1 | "This repository is a configuration, not a program." | [README.md](../../README.md), first line | this change: the page says the repository also holds one command of its own, under `scripts/`, which is not the release's and never runs in CI |
| 2 | The parts beyond the YAML "came from the release … and are the release's byte for byte"; the `Justfile` is "the single entry point" | `README.md`, "How it is driven" | this change: one more row, for `scripts/`, marked as the repository's own |
| 3 | `_private/` is "the private mirror", and `just mirror-clean` removes only a copy the next run writes again | `README.md` (the `.gitignore` row; "Credentials, secrets and people"); the `Justfile`'s `mirror-clean` recipe | `README.md` by this change: `_private/` also holds the inventory, and `mirror-clean` removes it; the operator's hand-written files have a copy outside every repository (D7). The recipe is the release's and is not edited here. |
| 4 | "The mirror … is `_private/` … `just mirror-clean` removes it"; "`mirror-clean` … remove `_private/`" | cs-image-system, `docs/GLOSSARY.md` ("mirror") and `docs/OPERATIONS.md` (the recipes' table) | a change in cs-image-system, **not made here and owed**: `mirror-clean` removes what the mirror wrote and leaves what else `_private/` holds, or the documents say what else it may hold. The system's own `_private/state-backups/` already makes the sentence incomplete. To be raised as a reminder or a specification there, on the operator's word. |
| 5 | "The `Justfile` is the single entry point" | the constitution, Additional Constraints | the operator's amendment to 1.0.1 (decision D9), made before the tasks |
| 6 | The commands an acceptance may be (`just test` … "or a job of this repository's workflow") | the constitution, Principle II | the same amendment (decision D9) |
| 7 | "The AWS runtime cannot list its own inventory … Emptiness on AWS is shown by the strict state query and by asking AWS for what carries this configuration's mark; anything unmarked is not this configuration's" | [specification 001](../001-reset-reference-configuration/spec.md), Edge Cases | specification 001's own plan: after 002 a re-take shows emptiness on AWS, and a resource a record names is this configuration's with or without the mark |

Read and found still true: `CI_SETUP.md` and both workflows (the
script never runs in CI); `REUSE.toml` (its first annotation covers
every new file); cs-image-system's `docs/DAILY_DRIVER.md` ("its own
`Justfile`, the single entry point for everything below": still true
of what the system provides); the families' live proofs (none reads
`scripts/` or the store, and nothing declared changes, so no proof
loses its target). FR-011 is already met: specification 001's FR-000
and its row in [specs/README.md](../README.md) name 002.

## Decisions for the operator

Each is a **YOUR DECISION**. The default is what the plan assumes
until the operator says otherwise. The tasks are written after these
are answered.

| # | Decision | Default (recommended) | The other choices |
| ---: | --- | --- | --- |
| **D1** | How the script's own fast tests are run, given that the release's `Justfile` cannot gain a target here | A justfile of the script's own, `scripts/Justfile`, with the five contract targets, run from the root as `just scripts/test`. `just test` at the root stays the tree's acceptance tests. (research R14) | (b) a `selftest` subcommand of the script, no second justfile; (c) wait for a target in the release's `Justfile`, taken with a release |
| **D2** | What in an answer counts as a resource. A literal reading (every item of every answer) lists the clouds' catalogues and price histories and can never be the same twice. | The table of answer kinds: `resources` by default; an explicit, reasoned line for each call that lists offerings, history, a view or the caller; a size tripwire; the same-twice test. Calls of the other kinds are still made, first page only. Settings are kept and compared, not classified. (research R2) | (b) the literal reading, knowing SC-001 cannot pass |
| **D3** | The reads that bill | Allow the state-file reads (FR-006 needs them: about twenty S3 requests, each file's read and its re-check, about $0.000008 a take). Leave every would-bill listing call unread at the first take and decide each from the list; then allow the two bucket listings, and never Cost Explorer. (research R2, R6) | (b) allow nothing, and accept every state file as unread: nothing can then be "recorded"; (c) allow the bucket listings before the first take, to save a second take |
| **D4** | The bootstrap root's state file, which `state-locations.yaml` does not name and which is the only record of the CI sign-in roles | Read it as a record: its place is in the committed emission. The roles are then "this configuration's foundation, kept". (research R6) | (b) do not read it: the roles are then "shared, kept" by the declarations. They are kept either way; the class and the public counts differ. |
| **D5** | Which AWS sign-in the take uses | The profile the runtime declares, with the script's own allow-list as the guard | (b) a sign-in that IAM limits to reading, if the operator has one: the account then enforces what the script promises |
| **D6** | Confirming changed resources on a re-take (FR-015) when the changes are other work's | One at a time, except for resources that are and stay "not this configuration's": those may be confirmed by one line that states their count, refused if the count is wrong | (b) every one singly; (c) one line with no count |
| **D7** | A second copy of `decisions.yaml` and `shared.yaml`, given that `just mirror-clean` removes all of `_private/` | None: the specification keeps the inventory in `_private/` alone. The walk warns against `mirror-clean`, and Principle X names the change owed in cs-image-system. | (b) a copy in a directory the operator names outside every repository |
| **D8** | Where the walk is made | In the main checkout, on `feature/002-inventory`, before the merge: a take is not a real run, it changes nothing and writes no record | (b) after the merge, from `develop` |
| **D9** | The constitution's sentence "The `Justfile` is the single entry point", and Principle II's list of acceptance commands | Carry both as this plan's justified deviations now; the operator amends the two sentences (a PATCH) when convenient | (b) amend before the tasks are written |
| **D10** | Whether the read-only proof asks AWS's audit record (CloudTrail's event history) for writes made by the take. It is a read, it is free, and it is one operation outside the List, Describe and Get catalogue. | Yes (research R13) | (b) no: the proof is then the script's own record, its tests, and the strict state query |

### The operator's answers (2026-12-11)

- **D1**: A (the default): `scripts/Justfile` with the five contract
  targets, run from the root as `just scripts/test`.
- **D2**: A (the default): the reviewed table of answer kinds, the size
  tripwire and the same-twice test; spec FR-002 gains the sentence
  that answers are read by their kind.
- **D3**: A (the default): the state-file reads allowed; every other
  billed call unread as "would bill" at the first take and decided
  from that list; then the two bucket listings allowed; Cost Explorer
  never. Spec's Cost edge case says so.
- **D4**: A (the default): the bootstrap root's state file is read as
  a record, its place taken from the committed emission; the CI roles
  are "this configuration's foundation, kept". Spec FR-006 names it.
- **D5**: B (not the plan's default): a read-only sign-in the operator
  already has (a read-only permission set in the AWS sign-in portal,
  its profile named in the decisions file), with the script's own
  guard on as well; if none exists, the runtime's profile. No new
  identity is made (the spec's Credentials edge case).
- **D6**: A (the default): changed resources confirmed one at a time,
  except those that were and stay "not this configuration's", which
  one line of the decisions file may confirm by stating their count
  (refused if the count is wrong). Spec FR-015 says so.
  **Retired on 2026-12-16** by the specification's amendment: such
  a resource needs no confirmation at all, and the counted line is
  no longer read (research R15).
- **D7**: B (not the plan's default): after every change the script
  copies the operator's hand-written files (`decisions.yaml`,
  `shared.yaml`, the pointer to the classified inventory) to a
  directory the operator names outside every repository; the
  inventory itself stays in `_private/` alone. Spec FR-008 allows the
  copy.
- **D8**: A (the default): the walk is made in the main checkout, on
  `feature/002-inventory`, before the merge; its
  `_private/account-inventory/` stays there after the merge, where
  specification 001 runs. Never in a worktree, whose `_private/` goes
  when the worktree is removed.
- **D9**: B (not the plan's default): the constitution is amended
  before the tasks are written (1.0.0 to 1.0.1, wording): the "single
  entry point" constraint gains that a tool of this repository's own,
  outside the release's files, keeps a `Justfile` of its own under its
  directory; Principle II's list gains a check of such a tool (in
  1.0.1's words, "the check of a tool of this repository's own
  (Additional Constraints)"). Made
  by `/speckit-constitution` on the operator's word, as its own commit;
  this plan's two deviations are then removed from Complexity Tracking.
- **D10**: A (the default): `proof` also asks CloudTrail's event
  history, in each region that is on, for the take's events, through
  its own one-operation allow-list, and fails if any is not read-only.

Three answers differ from the defaults (D5, D7, D9). The research
(R2, R10), the contracts ([cli.md](contracts/cli.md),
[files.md](contracts/files.md)), the data model and the quickstart
were brought in line with them on 2026-12-11, and the two
constitution deviations were taken out of Complexity Tracking.

### The operator's answers to the analysis (2026-12-11)

The independent analysis of the tasks (a reader and a refuter) left
eight choices; the design files, spec and tasks follow these answers.

- **C1a**: A: for the reasons `record-only` and `recorded-not-found`
  only, an `unread:` decision may name `resource:` in place of `call:`
  and `regions:`; one decision covers one resource. Widened after the
  analysis, as a fix on the operator's word, to the reason
  `state-file-unread`, which had no decision form: an unread state
  file is decided by `resource:` the same way.
- **C1b, F3**: A: each state file `state-locations.yaml` names, and
  the bootstrap root's, is a `made` record and is found when its read
  answers, so the state files are "this configuration's foundation,
  kept"; something a state file only reads as a data source (the
  Google identity pool, its provider, the read account) is "shared,
  kept", and FR-016 says so.
- **C2**: A: a resource whose marks are not readable falls to rule 7,
  "not this configuration's", its evidence noting that its marks were
  not readable; a complete Tagging API answer without its ARN counts
  as "no mark". T050's "marks not readable" case is dropped.
- **C3**: A: KMS, Secrets Manager, SQS, SNS, CloudWatch and Glue go on
  the would-bill list for certain; a new task derives the rest by rule
  from AWS's public price-list files (any service with a priced usage
  type for requests) and checks the Google services' pricing pages the
  same way; a test fails when a catalogue service has neither an entry
  nor a reasoned "not priced per request" line.
- **B1**: A: one `unread:` line may accept every unread call with one
  reason by stating their count (`all_with_reason`, `count`), refused
  if the count is wrong; never for `would-bill`, which is decided call
  by call. **Retired on 2026-12-16** by the specification's
  amendment: an unread call asks only when it is on the table of
  calls that ask, the rest are reported, and the counted line is no
  longer read (research R15).
- **C4**: A: `tag:GetResources` gets an answer kind of its own,
  `tags`: every page read, joined to resources by ARN, never a
  resource itself, and no part of reading J.
- **D2**: A: T074, on the operator's word, first fast-forwards
  `develop` from `origin/main` and merges `develop` into the branch,
  then moves the branch to the main checkout; box 1 ends with a check
  that `git diff origin/main -- meta-state` prints nothing.
- **F2**: A: FR-013 allows one status line with no count and no
  resource: `check: passed`, or `check: failed:` and the reasons by
  name.

These answers are written into the plan here. The spec, the design
files and the tasks were brought in line with them, and with the
analysis's sixteen plain fixes, in a step of its own the same day:
the new task is T089 (the would-bill list derived by rule, C3).

## Project Structure

### Documentation (this feature)

```text
specs/002-account-inventory/
├── plan.md              # This file (/speckit-plan command output)
├── research.md          # Phase 0 output (/speckit-plan command)
├── data-model.md        # Phase 1 output (/speckit-plan command)
├── quickstart.md        # Phase 1 output (/speckit-plan command)
├── contracts/           # Phase 1 output (/speckit-plan command)
│   ├── cli.md           # the command: subcommands, output, exit codes
│   ├── files.md         # the store, decisions.yaml, shared.yaml
│   └── catalogue.md     # the committed catalogue and its tables
└── tasks.md             # Phase 2 output (/speckit-tasks command - NOT created by /speckit-plan)
```

### Source Code (repository root)

```text
scripts/                         # this repository's own; not the release's
├── Justfile                     # init, build, test, full-test, release (decision D1)
├── pyproject.toml               # the script's dependencies, pinned
├── uv.lock
├── inventory                    # the command: a POSIX sh launcher
├── account_inventory/
│   ├── __main__.py
│   ├── cli.py                   # subcommands, the seven lines, exit codes
│   ├── store.py                 # the only writer; the guards of research R10;
│   │                            # the outside copy of the operator's files (D7)
│   ├── places.py                # the two places; the sign-in (D5); the session probes,
│   │                            # sent through the guarded sender
│   ├── catalogue.py             # derives and verifies the catalogue (R2, R3)
│   ├── sender_aws.py            # the guarded sender: four allow-lists, each request
│   │                            # in requests.jsonl; paging; digests
│   ├── sender_gcp.py            # sends GET only, each request in requests.jsonl;
│   │                            # paging; digests
│   ├── outcomes.py              # the closed table of answers (contracts/catalogue.md)
│   ├── sweep.py                 # regions, workers, the session wait, throttling
│   ├── ci_guard.py              # the workflow's runs, before and after (R8)
│   ├── records.py               # meta-state, state files, declarations (R6)
│   ├── classify.py              # the seven rules, the operator's two files (R7)
│   ├── compare.py               # the six fields; acceptance (R9)
│   ├── urgent.py                # FR-010
│   ├── proof.py                 # the read-only proof (R13)
│   ├── teardown.py              # specification 001's list (FR-009)
│   └── data/                    # the committed tables (contracts/catalogue.md)
└── tests/
    ├── fixtures/                # synthetic: a small meta-state, state files,
    │                            # cloud answers; personas on example.invalid
    └── test_*.py                # one file for each module above

_private/account-inventory/      # the store: never committed (contracts/files.md)
```

**Structure Decision**: one directory, `scripts/`, holds everything
this specification commits outside `specs/` and `README.md`. It is a
`uv` project of its own, so that nothing at the repository's root
changes meaning and no release-owned file is touched. Its virtual
environment is kept outside the tree. `README.md` is the only
existing file that changes (Principle X, rows 1 to 3).

### The order of the work

For `/speckit-tasks`, by user story:

1. **Foundations**: the project and its justfile; the store and its
   guards; the copy of the operator's hand-written files outside
   every repository (D7); the terminal contract; the catalogue's
   derivation and its tables. Nothing here calls a cloud.
2. **User story 1** (sees everything): the two senders, the outcome
   table, the sweep with its session wait, the CI guard, the records,
   `take`, `proof`, `compare --against`.
3. **User story 2** (a class and a reason): the rules, the operator's
   two files, urgent findings, `classify`, `teardown-list`.
4. **User story 3** (still true at teardown): comparison with the
   classified inventory, `accept`, `check`.
5. **What this makes untrue**: `README.md` (Principle X).
6. **The walk**, by the operator, on the operator's local machine;
   each step's public record is the seven counts and nothing else
   (SC-006).

Every stage before the walk is proven with synthetic data. No task
before the walk calls either account.

## Complexity Tracking

> **Fill ONLY if Constitution Check has violations that must be justified**

| Violation | Why Needed | Simpler Alternative Rejected Because |
| --- | --- | --- |
| Tables kept by hand beside a catalogue derived by rule: answer kinds, would-bill, outcomes, parents, billing, urgent rules | "Every listing call" cannot be read literally (research R2); FR-002 itself asks for the would-bill list and for a closed meaning of "empty" | With no tables the inventory holds price histories and public images, and no two takes agree (SC-001) |
| The system's rule for the mark's value is written again in the script (Principle VIII) | The script must not import the system's code: the inventory needs no release | The released command has no subcommand that prints the value; `classify` refuses when no recorded resource carries what the script computed |

## Constitution Check, after the design

Checked again with the design written. Nothing changed the result:

- The design reads and never writes either place (I, III, IV); the
  senders can send nothing else, and the walk shows it four ways
  (research R13).
- Every file it writes is in the store; every committed file is code
  or a public table (V, VI).
- The budget is as stated: no declaration, no standing resource, no
  bake (VII).
- No deviation of the constitution stands under 1.0.1: the two that
  1.0.0 would have carried are settled by the amendment (D9), made
  before the tasks.

No gate fails without a justification. The plan stops here, at the
end of Phase 1; `tasks.md` is `/speckit-tasks`'s.

## The amendment of 2026-12-16

The operator stopped the walk at its decision step and adopted an
amendment of the specification ([spec.md](spec.md), "Amendment,
2026-12-16: only resources ask for a decision"). The summary above
is as it was planned; this is what the amendment changed in it. The
reasoning is research R15; the tasks are T115 to T128, and T129 to
T132 for the settings' shape (the regions were first one flat list;
the operator had them written by type of cloud and by account).

| What | Before | After | Where |
| --- | --- | --- | --- |
| What asks for a decision | every unread call, one by one or by a counted line (B1) | only a call of the committed table `data/asking-calls.yaml`, a state file not read, a recorded resource not found; the rest is reported | `classify.py`; [contracts/catalogue.md](contracts/catalogue.md) |
| A thing only a record names | an `unread` decision each | listed, asking nothing | `classify.py` |
| Urgent findings | every finding counts | only those on a resource that is this configuration's, "shared, kept" or unclassified | `urgent.py` |
| Changed resources on a re-take | each confirmed, or a counted line (D6) | none needed for what was and stays "not this configuration's" | `classify.py` |
| The regions a take reads | every region that is on | every region, or, for each account the operator's settings name (`settings.<type>.accounts`), that account's `regions` | `cli.py`, `places.py`, `sweep.py`; [contracts/cli.md](contracts/cli.md) |
| Two takes of different regions | not possible | compared over the regions both read | `compare.py` |
| The teardown list | "recorded", and what a decision approves | the same, and an approval is refused unless something shows this configuration made the resource; each row carries the evidence | `classify.py`, `teardown.py` |
| What the bootstrap root makes | "recorded" unless the foundation list named it | "foundation" | `classify.py` |
| A security group rule | no parent | a part of its group | `sweep.py`, `data/parents.yaml` |

The check's words are unchanged: it exits 0 only when nothing is
unread, unclassified, different or urgent. What changed is what
`unread` and `urgent` count: the things that ask.

**Constitution Check, after the amendment.** Nothing in it changes
the result above: the script still reads and never writes either
place; a restricted take makes fewer of the same calls and no new
one; every new file is a committed public table or inside the store;
no public record gains a count or a name (a restricted take's record
says "restricted" and names no region). Principle VII's budget is
unchanged or smaller.

**Not built**: the second amendment, under which a take would make
only the calls of the table. It is proposed in the specification
and waits for the operator's word (T128).

## What this plan did not do

- It implemented nothing and called neither account.
- The plan workflow's step that updates an agent context file was
  skipped, on the caller's instruction; no file outside this
  directory was changed.
- `specs/README.md` was not touched: moving 002's row to `planned` is
  the caller's.
