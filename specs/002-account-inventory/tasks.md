# Tasks: Everything in the AWS account and the Google Cloud project is listed and classified before anything is torn down

**Input**: [spec.md](spec.md), [plan.md](plan.md),
[research.md](research.md), [data-model.md](data-model.md),
[contracts/cli.md](contracts/cli.md),
[contracts/files.md](contracts/files.md),
[contracts/catalogue.md](contracts/catalogue.md),
[quickstart.md](quickstart.md)

**Prerequisites**: the operator's answers to D1 to D10 (plan, "The
operator's answers (2026-12-11)") and the eight answers to the
analysis (plan, "The operator's answers to the analysis
(2026-12-11)": C1a, C1b and F3, C2, C3, B1, C4, D2, F2), which are
binding, and the
[constitution](../../.specify/memory/constitution.md) at 1.0.1, which
T001 brings onto this branch.

**Tests**: requested. The plan names `scripts/tests/test_*.py`, one
file for each module, over synthetic fixtures, run through the
script's own `scripts/Justfile` (decision D1). Each test task is
written before the module it guards and is seen to fail first.

**Organization**: by user story, in the plan's order ("The order of
the work"): foundations, the three stories, what the change makes
untrue, the walk, and the definition of done.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: can run in parallel (a different file, and nothing
  unfinished that it depends on)
- **[Story]**: the user story it serves (US1, US2, US3); only on the
  stories' phases
- Every path is relative to this repository's root.
- A task's first line carries its checkbox, its ID and its labels; the
  indented lines under it are the same task.

## Working rules

- **Where.** The code is written in the linked worktree
  `.claude/worktrees/002`, on `feature/002-inventory`. The walk (T075
  to T084) is made in the main checkout on the same branch (decision
  D8), so T074 moves the branch there first. After T074 the linked
  worktree is detached: a fix made during the walk is made in the main
  checkout, on `feature/002-inventory`, and the gate (T070) is run
  there. Every command is run from the repository's root.
- **Nothing is committed or pushed** except by a task marked **The
  operator's word**, and then only what the word covers. Each phase's
  checkpoint is a place to offer a commit. Commits are made as the
  noreply address the repository is configured with (never
  `-c user.email`), with the session's `Co-Authored-By` trailer last.
  The pre-commit hook is the public-safe gate and is never bypassed.
  `main` is never pushed from here.
- **No cloud account before the walk.** No task before T075 calls the
  AWS account or the Google Cloud project, signs in, or reads a
  sign-in. Some tasks use the network with no account: T007 (the
  package index), T021 and T024 (AWS's public Service Authorization
  Reference), T019, T022, T023 and T038 (public pricing and API
  reference pages), and T089 (AWS's public Price List bulk offer
  files and Google's pricing pages, read once by the implementer; its
  test stays offline).
- **The store is the operator's.** No agent opens `_private/`,
  `_uncommitted/` or `.envrc`, in any repository. No test touches the
  real checkout: every case works in a scratch checkout under pytest's
  `tmp_path`.
- **Verification.** Every task that writes code ends with
  `just scripts/test` (lint, type-check and the fast tests, all
  blocking). `pytest`, `ruff` and `pyright` are never called by hand;
  `just scripts/test-one <file>` is for working on one file.
  - A test task records its new cases failing, and nothing else
    failing, except that the catalogue leg of `just scripts/test`
    may fail until T021 writes the catalogue. A module or a name not
    yet written counts as that failure, whether the fast tests or the
    type-check reports it.
  - A module task records its own cases passing, and names the cases
    still failing by design (those of modules later in the same
    block).
  - Each phase's checkpoint records `just scripts/test` passing whole:
    lint clean, 0 type errors, 0 failed, 0 skipped.
- **The acceptance tests.** `just test` at the root (`validate` and
  `public-safe`) runs after every task that adds or changes a file git
  will hold, and its exit goes in the task's record. The tasks name it
  where a new kind of file first meets the gate. When the gate refuses
  a file of this work, the file is changed first (a value built when
  the test runs, a shorter token). An allowance by decision in
  `cfg/_config.yml` (`public_safe.allow`) is made only on the
  operator's word. A failure caused by the environment (the pinned
  command not installed, a credential missing) is recorded as
  environmental, apart from a failure of the tree.
- **What is never edited** (Principles IV and VI): the release's
  `Justfile`, `.github/workflows/`, `CI_SETUP.md`, `.githooks/`,
  `.gitignore`, `tfmodules/`, `.csis-version`; and `meta-state/` and
  `generated/`, which are read and never written.
- **Public repository.** No real account, project, profile, bucket,
  role or person is named in a committed file. The fixtures use
  `111122223333`, `123456789012`, `example-project`,
  `example-org/example-config` and personas on `example.invalid`;
  and, as Google project numbers, `111111111111` and `222222222222`
  (the operator's "A" of 2026-12-12).
- **Tests assert what the operator meets** (Principle IX): a refusal,
  a count, a class, an exit code. Wording is asserted only where the
  contract fixes it: the seven lines, the refusals, the reasons.
- **Time.** A task that may run longer than five minutes says how
  long, or says "I don't know how long this will take".
- **A fault found in a design file** is reported to the operator and
  recorded below. No task edits `spec.md`, `plan.md` or the other
  design files, except T072 and T088 (the status line).

## Readings taken while these tasks were written

Each is a point the design files leave open or set against
themselves. The reading taken is the conservative one. The operator
may change any of them before the task that builds it.

| | Reading | Tasks |
| --- | --- | --- |
| A | The reader of the operator's two files is built in Phase 2, in `classify.py`, though the plan's order lists "the operator's two files" under User Story 2: the outside copy (D7), the sign-in (D5) and the state-file allowance (D3) need it before `take`. | T011, T016 |
| B | The plan names no module that builds a Resource. Items become resources in the two senders; the tag join, `belongs_to` and `bills` are `sweep.py`'s; `record_ref` and the two findings are `records.py`'s. | T042, T044, T045, T047 |
| C | **Settled at the analysis (F1, F13).** A state file is read by `s3:GetObject`, which needs input and so is not in the catalogue: it passes the guarded sender's `state-files` allow-list, one of the four every AWS request passes (`catalogue`, `state-files`, `audit-record`, `session-probe`; research R2), limited to the buckets and keys the records name, and each request is written to `requests.jsonl` with its list. The check at the end of a take is the same operation with `IfNoneMatch`: two priced requests for each state file a take, about twenty in all, as the plan, the spec and research R6 now say. | T031, T033, T042, T044, T046 |
| D | `check` "writes nothing", so it makes no outside copy. The copy is made by `take`, `classify` and `accept`. | T034, T053, T062 |
| E | A fault in `decisions.yaml` for which the contract's closed list has no sentence (a `copy_to` that is relative, missing or inside a working tree; a wrong `count`; a class or a `teardown` not allowed) is refused as `decisions.yaml does not read: line N`, exit 9. | T011, T061 |
| F | A `copy_to` directory that does not exist is refused, not made: the operator makes it (quickstart box 7). | T010, T011 |
| G | `catalogue` makes the CI refusal and none of the store's other proofs: it touches neither the store nor an account, and `just scripts/test` runs it in a linked worktree. `catalogue verify` exits 1 when a file differs; the contract names no code for it. | T013, T017, T020 |
| H | `teardown-list` is split: its derivation with User Story 2, its subcommand with User Story 3, because the contract refuses it "unless `check` would pass". | T052, T057, T062, T065 |
| I | A catalogue entry whose `send` is `excluded` has no outcome in a take: it is not one of FR-002's listing calls. The final outcomes are four: `answered`, `answered-empty`, `unread` and `would-bill`; the last two count as unread. | T029, T039 |
| J | When two calls list one thing by the same ARN, the one resource takes its `kind` from the call whose id sorts first, so that two takes agree. **Settled in part by C4 at the analysis**: `tag:GetResources` is of the answer kind `tags`, lists no resource, and plays no part in this reading. | T029, T047 |
| K | A region is `off` only when both readings of research R4 say so; when they disagree it is `changing`. | T029, T047 |
| L | A walk task's record is the date, the boxes walked, each box's pass or exit code in the recorder's own words, and the seven count lines. Nothing else from the walk is written (SC-006, FR-012). | T075 to T084 |
| M | `/speckit-converge` runs before the walk, so that the operator walks converged code. A change to code or a committed table made during the walk is made in the main checkout, on `feature/002-inventory`, after T074 (the linked worktree is then detached; F10 at the analysis), and is followed there by T070 again and a converge run over that change. | T070, T071, T079 |
| N | `scripts/Justfile` has one target beyond D1's five, `test-one`. Amended 2026-12-12 at T097, on the operator's word ("keep format and lint"): it also has `format` and `lint`, so that formatting and the lint run go through `just` and never through the tools by hand. | T005 |
| O | The script's environment is kept in a directory named for the checkout, so that the linked worktree and the main checkout do not share one editable install. | T005, T006 |
| P | The quickstart's "Later" section (the re-take) is walked once now, since nothing else shows User Story 3 and SC-005 against the accounts. The operator may leave it to specification 001 instead. | T084 |
| Q | An answer of kind `setting` that differs between two takes is listed apart, with `moved`, and is not a difference: the data model's Comparison counts resources only. | T032, T043 |
| R | A `ref` in `decisions.yaml` or `shared.yaml` is a short word, `[A-Za-z0-9][A-Za-z0-9._-]{0,63}`, though contracts/files.md asks only that it be present and unique: a refusal that repeats refs (`two decisions about the same thing: <ref> and <ref>`) then keeps its shape, and no ref carries a space or a line break to the terminal. A file with another `ref` is refused, exit 9. Taken after the review of part A (contract-F6); **kept by the operator's "A" of 2026-12-12**. | T011, T016, T017 |
| S | A take's line files (`requests.jsonl` and the five others of its calls and resources) grow only in the run that made them: that run is the take, and a later run neither adds to nor rewrites them, as contracts/files.md says ("never, once the take has ended"). `classified/history.jsonl` grows by a line for each `accept`. Both grow through the store's one write function. Taken after the review of part A (contract-F1). | T009, T014, T048, T063 |
| T | An operation the Service Authorization Reference lists under `Operations` with no `AuthorizedActions` is read as unmapped: the action of the same name under the service's prefix is used when the service's document has it, as for a service with no operation mapping. The real reference lists many operations that way; read strictly, they were all `not-proven` (99 before, 42 after). Taken at T021. | T020, T021 |
| U | A Google API version named `preview` (Compute Engine ships one beside `v1`) is not stable, like `alpha` and `beta`: rule 5 reads every stable version, and `preview` is not one. Taken at T021. | T020, T021 |
| V | `ec2:DescribeInstances` answers reservations; its items are the instances under `Reservations[].Instances`, each keeping its reservation's `ReservationId` in `other`. Taken at T044. | T027, T044 |
| W | A Google sign-in belongs to a person or an account, not to a project: the probe's 401, or a sign-in that cannot be read, is `no session: gcp`; any other answer than 200 on the declared project (a 403) is `signed in to another account or project: gcp`. Taken at T040. | T026, T040 |
| X | Whether a recorded value could have been listed is read from its form, by a fixed map from the identifier's form to the call that lists it (`i-` to `aws:ec2:DescribeInstances`, `vol-` to `aws:ec2:DescribeVolumes`, an IAM role's ARN to `aws:iam:ListRoles`, and so on). A recorded value not found is `recorded-not-found` only when that call answered (or answered empty) in the take; otherwise it is `record-only`. **For the operator to confirm.** Taken at T042. | T031, T042 |
| Y | An item's identifier when the catalogue names none: for AWS the item's ARN, else `<Singular>Id`, `<Singular>Name`, `Id`, `id`, `Name`, `name`; for Google its `selfLink`, else a `projects/...` name, else `<Singular>Id`, `id`, `name`; else a keyed digest of the item, flagged. botocore's own retries are off, so each request is one line of `requests.jsonl`; the sender tries a throttled page again by the closed table's `retried` rows, five attempts at most. A Google call that takes a location is made once, with the wildcard `-`. **For the operator to confirm.** Taken at T044 and T045. | T027, T028, T044, T045 |
| Z | A `state-files` line of `requests.jsonl` also carries the `bucket` and `key` it read (the records name them; neither is part of an answer, a header or a credential), so that `proof` can check the object against the records: with the data model's nine fields alone it could not. `take.json` also holds `places` (each with what its probe answered and the profile used) and `allowed` (the decisions file's allowances at the take), so that `proof` judges a take by what it was allowed and reads no operator file. Taken at T046 and T048. | T033, T046, T048 |
| AA | `take.json` is written once, at step 9, since the store writes a take's files once; the take's start is its directory's name, made at step 4 by the first lines of `requests.jsonl`. A take stopped by the operator (Ctrl-C) writes `take.json` with no `ended`, reason `interrupted`; a take killed outright leaves no `take.json`, and a take with no `take.json` is unsettled. Taken at T048. | T034, T048 |
| AB | Until T058 builds FR-010's findings, `take` and `compare` print `urgent: -` after the seven lines: no number is vouched for before it is computed. `progress:` is not printed yet. `compare` naming a take that does not exist, and `proof` with no take, exit 2 as a wrong command line. Taken at T048. | T034, T048 |
| AC | Three points the rules need and the design leaves open. (1) A take's `unread.jsonl` is written once, so the decisions that cover its lines are written by each run of the rules: `classes-<n>.jsonl` holds one line for each resource, then one line for each line of `unread.jsonl`, `{"unread": n, "ref": ...}`, and **unread** is counted from the latest classification (from `unread.jsonl` when no classification has such lines). (2) "A kind this system never makes" has no table: a kind counts as one the system makes when, in the take, a record in the sense `made` names a resource of it, a resource of it carries a `csis_` mark, or `parents.yaml` names it; rule 7 writes "a kind this system never makes" for every other kind. (3) "A name this configuration gives" is read from the records (`meta-state/`: instance names, recorded hostnames, build names, image series, storage names), into `declarations.json` as `names`; the tree declares no instance, storage or image series in `cfg/`, and the system's build-name form is a pattern, so neither is matched. **For the operator to confirm.** Taken at T055 and T058. | T050, T055, T058 |
| AD | `urgent-rules.yaml` is a mapping of `rules` (each entry as contracts/catalogue.md writes it) and `blind`: the contract's example sets a list and a key side by side, which one YAML document cannot hold. Each `open-to-the-world` line names a kind, and `urgent.py` holds the one check that reads it; a line whose kind has no check is a fault of the table. `billing-no-owner` does not fire on marks that were not readable: what was not read is not known to be missing, and `blind` says so. Taken at T054 and T056. | T051, T054, T056 |
| AE | `classify` with no take prints seven dashes and `urgent: -` and exits 0 (nothing to classify); a take it names that does not exist exits 2. Its outside copy is made after the operator's files are read, before the take is judged settled. When step 10 of a settled `take` is refused (the mark, or a counted line's count), the take stays settled on disk and the refusal exits 9; `classify` runs it again once the cause is mended. `to-decide.yaml` is written on each run, empty when nothing awaits (the `to decide:` line is printed only when it holds an entry); each entry has its `ref` (`u-`, `p-` or `g-`, the take's id, a number), `why` empty, `on` the run's date, and its facts (evidence, creator, creation date, what the cloud said) as comments beside it. A part whose parent is not placed yet is `none`, rule 6, and is not listed in `to-decide.yaml`: it follows its parent. `confirm`, `unconfirmed` and `carried_from` stay T061's and T065's: until then `carried_from` is always none and no `confirm` entry is judged stale. Taken at T055 and T058. | T050, T053, T055, T058 |
| AF | Points of User Story 3 the design leaves open. (1) `accept` applies the rules and the operator's two files once more, beside the classified inventory, and freezes that result (its unread lines with it) with the two files as they stand, so that the frozen classification and the frozen files always agree; it writes no new `classes-<n>.jsonl`. (2) For the take that is the classified inventory, the seven lines count its frozen classification, which changes only by `accept`; for any other take, its latest classification. (3) Accepting the take that already is the classified inventory writes nothing and exits 0 (nothing to accept); a take that is not the latest is refused first by `that is not the latest take`. In `N unclassified, N unconfirmed`, the first number counts `proposed`, `none` and resources with no classification, the second `unconfirmed`. (4) The classified inventory carries nothing over to itself: classifying the accepted take again is a plain run of the rules. A `place` decision comes before a carried class. A changed resource the rules only propose stays `proposed`; only a settled class by the rules is held `unconfirmed`. A `confirm` that confirms nothing (another take, a resource that did not change, one placed by a decision) is stale; since 2026-12-17 (T155) a changed resource that a `place` approves for teardown is held `unconfirmed` like any other and a `confirm` of it is used, so "one placed by a decision" reads "one a decision places anywhere but on the teardown list"; since T160 a resource that did not change is held the same way when the rules would newly put it on the teardown list, and a `confirm` of it is used; decision D6's line for the latest take is never stale, and its count is the number of changed resources that were and stay "not this configuration's", whether or not single entries also name them. (5) `to-decide.yaml` gives each unconfirmed resource as a `confirm` entry (`c-`, the take's id, a number) with the names of the fields that changed, and D6's line with its count while any of those awaits. (6) `check`'s status line separates its reasons by ", "; with no take or an unsettled latest take, the reasons that are counts are not named. `teardown-list` prints the list's path on standard error as `teardown: <path>`, the contract's "the path"; the list is `{take, resources}`. | T060 to T065 |
| AG | What a record's or a declaration's field can name (research R7, "A match is exact: an identifier, or a kind and a name"; FR-009). A value names a resource only in the value's own place: an ARN or a self link the resource whose identifier it is; a value of a form reading X knows only a resource of that call's kind; any other value only a resource of a kind its field names, by identifier, the identifier's last part or name. The fields and what each names are a table in `records.py` beside reading X's; a field with no line names nothing by a bare value. Taken at T091. **Amended at T139** (2026-12-17, the operator: "use the defaults and do T138 to T147"): a match by name alone is a record only of a resource that carries this configuration's mark, and only when the record holds no identifier of its own; any other resource of the name is proposed by rule 5 and asks, and the record's own resource is still looked for. An identifier's last part is an identity only where one resource of the kind in the place can have it. **Amended at T158** (2026-12-17): a value has the form of an AWS id, as reading X knows them, only in an AWS place, and only from a field that can name that id's kind or has no line of its own; an id is an identity only where it ends an ARN of EC2 or EFS. A Google Cloud name of that form is a name like any other, and so is the name of a role or a bucket in AWS, and a storage's key. | T091, T139, T158 |
| AH | Box 1 (v2) of the quickstart, its last line: `git diff --stat origin/main -- meta-state` may print the records `develop` carries beyond `main` (runs, release evidence and dry runs `main` has not received). They are newer, not stale, when `origin/main` is an ancestor of the branch (`git merge-base --is-ancestor origin/main HEAD` exits 0); the take then reads the branch's records. If `origin/main` is not an ancestor, the box's stop holds. The operator's word, 2026-12-13: "walk 002 on the branch's records". Taken at T074. | T074, T075 |

## Records

Filled in as tasks complete. A record says what was done and the
evidence: a commit, a run, a count.

**What a record may hold of the inventory** (FR-012, SC-006): only
the seven count lines, as `scripts/inventory check 2>/dev/null` prints
them. Never `urgent: N`; never a count of "not this configuration's";
never a resource's name, identifier, region or tag; never a path
under `_private/`, a take's id, a profile's name or the outside
copy's directory; never a `ref` or a `why` from the operator's files.

The records of T107 to T114 each carry a take's id, against that rule
(found by the converge run of 2026-12-16, T147). An id is the time a
take started and says nothing of what it found, so they are left as
they were written; no later record carries one.

| Task | Record |
| --- | --- |
| D1-D10 (decided) | 2026-12-11, the operator: A, A, A, A, B, A, B, A, B, A (plan, "The operator's answers"). D5, D7 and D9 differ from the plan's first defaults |
| The constitution | amended to 1.0.1 on `develop` (`42207e1`), 2026-12-11; this branch reads 1.0.0 until T001 |
| The analysis (decided) | 2026-12-11, the operator: C1a, C1b and F3, C2, C3, B1, C4, D2, F2, each A (plan, "The operator's answers to the analysis"); the sixteen plain fixes applied the same day; T089 added |
| T001 | 2026-12-12, on the operator's word "merge develop into 002": the tree read clean at `d0912c5`; `git merge develop` made `861d738`; the constitution's last line reads `**Version**: 1.0.1`, and `git diff develop -- .specify/memory/constitution.md` prints nothing. Nothing pushed |
| T002 | 2026-12-12, start commit `861d738`, `git status --short` empty; `.csis-version` pins `0.1.23.dev1`. `just test` at the root exit 0 (validate and public-safe, 269 files), run with `CSIS` set to the installed release: the tool shell's `PATH` first finds a development checkout's command without the `aws` extra, which failed `validate` (environmental, not the tree). `just config-drift` exit 2, environmental: it queries AWS for an image and the sign-in had expired (`Token has expired and refresh failed`). This recipe reaches the AWS account, which the working rule "No cloud account before the walk" does not foresee; it is not run again before the walk |
| T003 | 2026-12-12: `specs/001-reset-reference-configuration/spec.md` line 267 names this specification (FR-000); `grep -c "002 (FR-000)" specs/README.md` prints `1` |
| T004 | 2026-12-12: `scripts/pyproject.toml` (Python `>=3.12`; `botocore==1.44.23`, the latest on the package index today, not R2's measured 1.44.19; `google-auth[requests]`; `PyYAML`; no `boto3`; the `dev` group `pytest`, `ruff`, `pyright[nodejs]` (node from the package index, no system node), `google-api-python-client==2.204.1`; built by `uv_build`, the package installed editable; `ruff` and `pyright` (standard mode, exit 1 on any error) configured there), `scripts/account_inventory/__init__.py`, `scripts/tests/__init__.py`; no licence header. `just test` at the root exit 0 (validate and public-safe, 274 files, run after T004 to T006 were written) |
| T005 | 2026-12-12: `scripts/Justfile` with `init`, `build`, `test`, `full-test`, `release` and `test-one` (reading N); the environment under `${XDG_CACHE_HOME:-$HOME/.cache}/account-inventory/` in a directory named for the checkout, its base name and the `cksum` of its path (reading O); `test` runs all four legs and fails if any failed. `just test` at the root exit 0 (the run of T004). Corrected 2026-12-12 after review (contract-P1-1): `uv run --no-sync` makes an empty environment when none exists, so `test` and `test-one` now first look the package up in the environment (`python -I`, `importlib.util.find_spec`) and, if it is not installed, print T006's refusal and exit 2 before any `uv run`. With an empty cache directory `just scripts/test` and `just scripts/test-one tests` each printed the refusal and exited 2, and no environment was made |
| T006 | 2026-12-12: `scripts/inventory`, POSIX `sh`, mode 755, the same environment path as T005; with no environment it printed `refused: the environment is missing; run: just scripts/init` and exited 2; run from `/` it found the environment. `just test` at the root exit 0 (the run of T004). Corrected 2026-12-12 after review (contract-P1-1): the first version tested only that `bin/python` was executable, which an empty environment made by `uv run --no-sync` passes, and then failed with `No module named account_inventory`, exit 1. It now refuses unless the package is installed in the environment (`python -I`, `importlib.util.find_spec`, the package not run). Shown: no environment, exit 2 with the sentence; an empty environment made by `uv run --no-sync`, exit 2 with the sentence; the installed environment, run from `/`, passes the check. `just scripts/test` exit 1 as T007 records; `just test` at the root exit 0 (validate and public-safe, 275 files) |
| T007 | 2026-12-12: `just scripts/init` exit 0 in about 10 seconds, its last line naming the environment outside the tree; a second run exit 0 (`uv sync --locked`). `scripts/uv.lock` written, 38 packages: `botocore` 1.44.23, `google-api-python-client` 2.204.1 (also `google-auth` 2.63.5, `PyYAML` 6.0.4, `pytest` 9.2.0, `ruff` 0.17.7, `pyright` 1.1.414). `python -m account_inventory` resolves from `/`. `just test` at the root exit 0 (validate and public-safe, 275 files): the gate let the lock through, no allowance needed. `just scripts/test` exit 1, by design: lint clean, 0 type errors, the fast tests collect no case (pytest exit 5) until T009, and the catalogue leg fails (no `account_inventory.__main__`) until T020 and T021 |
| T008 | 2026-12-12: 35 files under `scripts/tests/` (`conftest.py` and 34 fixtures), nothing from an account. `fixtures/tree/`: `cfg/_config.yml` (id `Example Config Tree`), `cfg/runtime-builders.yml` (three runtimes: `111122223333`, `example-project`, and `123456789012`, which `bootstrap.yaml` does not name), `cfg/state-backends.yml` (one backend, for rule 3's bucket; beyond the task's list), `bootstrap.yaml` (`aws`, `gcp` with its `project_number`, `github`, each wanted), `meta-state/` (`lineage.yaml`, `instance-state.yaml`, `storage.yaml`, `storage-state.yaml` with one storage destroyed, `runtime-facts.yaml`, `state-locations.yaml` naming two workspaces), `generated/bootstrap/providers.tf` with a `backend` block; `fixtures/state/`: three state files named `*.json` (`managed` and `data` resources of both providers, two of the Okta providers); `fixtures/answers/`: AWS and Google lists of one page and of three, a truncated list of each, a `tag:GetResources` answer of three pages, an expired session and a throttled call of each, the probes and region readings, a `GetObject` answer with its entity tag (and the re-check, refused and missing), and `closed-table.json` (40 answers over every row of the closed table, 10 held, 3 held while probed, 21 retried, 2 the table does not hold); the AWS answers pass botocore's stubber validation; `fixtures/models/`: two small botocore models (one global), a small Service Authorization Reference (one service with an operation mapping, one without, and `mapping.json`), and API descriptions (stable, beta-only, and a list method with a query parameter `required: true`). Helpers: `make_checkout`, `write_take`, `make_fake_gh`, the three markers. `just scripts/test` exit 1 as expected: lint clean, 0 type errors, the fast tests collect no case (until T009), the catalogue leg fails (until T021). `just test` at the root exit 0 (validate and public-safe, 310 files), after one change: the gate's high-entropy rule refused two Google pool names holding the project number, which now hold the project id |
| T009 | 2026-12-12: `scripts/tests/test_store.py` written first, 23 test functions, 38 cases with their parameters: the six refusals of exit 5 by their fixed sentences (not ignored; tracked, committed and staged; linked worktree; `CI` and `GITHUB_ACTIONS`; `generated/account-inventory`; no git root and a root without `cfg/_config.yml`), proving writes nothing, the one write function (owner-only files and directories; `..`, a link leading out to a directory and to a file, absolute paths elsewhere, all refused), ten take files created new and never written again, six views replaced whole, `README.txt` and `key` written once (bytes, inode and time unchanged) and the key random, and the scan that fails when a module removes a file or a directory (with a case proving the scan sees `os.remove`, `shutil.rmtree`, `Path.unlink`). The cases ask `store.open_store(cwd, environ)`, a refusal carrying `code` and `sentence`, and the store's `path` and `write(target, data)`. `just scripts/test` exit 1, for the expected reason only: lint clean; the type-check's one error is `"store" is unknown import symbol`; the fast tests stop at collection on `cannot import name 'store'`; the catalogue leg fails until T020 and T021. `just test` at the root exit 0 (validate and public-safe, 311 files) Corrected 2026-12-12 after review (contract-F1): the store could only create a file once or replace a view, so the second `accept` could not add its line to `classified/history.jsonl` ("only grows"), and `requests.jsonl` could not be written line by line, "before its answer is read". Added 9 test functions, 27 cases: `history.jsonl` grows by a line for each of three runs and is never rewritten; each of the six take line files (`requests.jsonl`, `calls.jsonl`, `empty-answers.jsonl`, `unread.jsonl`, `resources.jsonl`, `settings.jsonl`) grows in the run that made it, and a later run neither adds to it nor rewrites it; a file written whole, or already there, does not grow; nine files that do not grow are refused a line (`take.json`, `records.json`, `classes-1.jsonl`, `to-decide.yaml`, `classified/current`, a frozen `classes.jsonl`, `decisions.yaml`, `README.txt`, `key`); a line must be whole; a link leading out, or to `key`, is refused; and growing is refused through a link to a directory outside and in the outside copy. Seen failing first: 29 failed (the 27, and the two extended cases), all on the unknown keyword `append`. This task's words "created new and never opened for writing again" conflict with contracts/files.md ("never, once the take has ended"; "`history.jsonl` only grows"): reported, see "Faults reported" below |
| T010 | 2026-12-12: the outside copy written first in `scripts/tests/test_store.py`, 10 test functions, 12 cases: the three copied to a new `<copy_to>/<YYYY-MM-DDTHH-MM-SS>/`, files for the owner alone; no directory when nothing changed; a change to each of `decisions.yaml`, `shared.yaml` and `classified/current` makes a new copy and the earlier one stays byte for byte; no take, class or other store file in a copy (three files, no directory); a third target refused by the write function after a copy; a relative `copy_to`, one inside the checkout, one inside another repository and one that does not exist (reading F: not made) each refused with nothing copied; with no `copy_to` standard error is exactly `no outside copy: settings.copy_to is not set` and the store is unchanged; nothing restored from the copies, neither over a store that differs nor into a store whose operator's files are gone. The cases ask the store's `copy_outside(copy_to)`, given the directory or `None`. `just scripts/test` exit 1, for the expected reason only: lint clean; the type-check's one error is `"store" is unknown import symbol`; the fast tests stop at collection on `cannot import name 'store'`; the catalogue leg fails until T020 and T021. `just test` at the root exit 0 (validate and public-safe, 311 files) |
| T011 | 2026-12-12: `scripts/tests/test_classify.py` written first, 10 test functions, 65 cases, over files written as the operator writes them (`on:` unquoted). Reads: a whole file with both settings, the five kinds and the three `unread` forms; both settings optional; a file of its version alone; the `resource` form for each of its three reasons; `teardown` `approved` and `not approved`; `shared.yaml` by identifier and by kind and name. Refused, exit 9, `decisions.yaml does not read: line N` (N a line of the file): 40 cases, among them no `version`, an entry without `ref`, `why` or `on`, a `ref` twice, `settings` with a `ref`, a sixth kind, a file that is not YAML, `copy_to` relative, inside a working tree and not existing (readings E and F), an `allow` off the would-bill list, the `call` form for the three resource reasons, the `resource` form for other reasons, the counted form for `would-bill` and the three, mixed forms, a decision other than `accept`, the five class rules and `teardown`, `confirm` without `take` or with `all_of_class` other than "not this configuration's", `urgent` with another rule or decision. `two decisions about the same thing: <ref> and <ref>`, 5 cases, the sentence holding no resource. `shared.yaml does not read: line N`, 10 cases. Neither file opened for writing (both read-only, in a read-only folder; bytes and time unchanged). The cases ask `classify.read_decisions(path, would_bill=...)` and `classify.read_shared(path)`. `just scripts/test` exit 1, for the expected reason only: lint clean; the type-check's two errors are `"store"` and `"classify" is unknown import symbol`; the fast tests stop at collection on those two imports; the catalogue leg fails until T020 and T021. `just test` at the root exit 0 (validate and public-safe, 312 files) |
| T012 | 2026-12-12: `scripts/tests/test_cli.py` written first, 17 test functions, 69 cases, in scratch checkouts whose environment reaches no cloud and no GitHub (no profile or key, sign-in files and `INVENTORY_GH` pointed at nothing, a proxy that goes nowhere). The seven lines, all seven, in order: counted from the latest classification of the latest take, each `N` whole, `differences: -` with no classified inventory and a whole number with one, every `N` a dash with no take and when the latest take is unsettled. Standard error checked line by line against the contract's shapes (a path inside the store, a refusal's code its own, `check: failed:` reasons named and never counted, no `progress:` when it is not a terminal), and no marker string and no count of "not this configuration's" on either stream. `refuse` prints each of 20 filled sentences of the closed list with its code; a sentence off the list exits 70 unprinted. A wrong command line exits 2 (8 cases); CI is refused first by all eight subcommands (16 cases, with a store fault beside it); the store's proofs next for the seven but `catalogue`; a fault exits 70 with no marker and no traceback; the launcher with no environment exits 2 with T006's sentence (it passes on T006's launcher once the file collects); `check` with no take, a refusal repeating only the refs, and the leak test over `classify`, `compare` (both forms), `check`, `teardown-list` and `accept` fail until those subcommands are built (T034, T053, T062). The cases ask `cli.main(argv)`, `cli.print_seven_lines(store)` and `cli.refuse(code, sentence)`. `just scripts/test` exit 1, for the expected reason only: lint clean; the type-check's four errors are the unknown import symbols `store` (twice), `classify` and `cli`; the fast tests stop at collection on those imports; the catalogue leg fails until T020 and T021. `just test` at the root exit 0 (validate and public-safe, 313 files) Corrected 2026-12-12 after review (safety-F7): the launcher case ran `scripts/inventory check` with the working directory left at the real checkout; it now runs from a scratch directory under `tmp_path`, with `GIT_CEILING_DIRECTORIES` there, so a regressed guard could not reach the real tree |
| T013 | 2026-12-12: `scripts/tests/test_catalogue.py` written first, 22 test functions, 55 cases, over T008's small models and tables written in the case (overrides, would-bill, not-a-listing), with no network. AWS: the 17 operations named as a reading with no required input are in (`CreateWidget` and `GetWidget` out); `send` for each of the 17 (9 `yes`, 2 `not-proven`, 1 `would-bill`, 5 `excluded`: not-a-listing, a write, permissions, tagging, one action of two that writes); the proof's actions and level, the same name under the prefix `mapping.json` gives where a service has no operation mapping; `excluded` carrying the not-a-listing reason; answer kinds `resources`, `history` and `scoped` (with its parameter) from the overrides and `setting` by rule; every entry's keys, scope, paging (`model`, `token`, `none`), `items_at` and `sensitive`; an override line refused without `why`, `source` or `read_on`, or writing `resources`, `setting`, `tags` for a call that is not `tag:GetResources`, or an unknown kind, and giving `offerings`, `view` and `caller`. Google Cloud: the 8 methods the rule keeps (both stable versions, the newest beta of an API with no stable one, `aggregatedList` over `list`) and 8 it leaves out (a required query parameter, POST, not named list, a deeper path, beta only, an older beta, the narrower list, a get); keys, `send`, `GET` proof and three scopes. `build` gives the same bytes twice; `verify --offline` matches without the reference, and names the committed file that differs; the subcommand prints `catalogue: matches` (exit 0) and `catalogue: differs: <file>` (exit 1), makes none of the store's proofs (a plain directory, a store not ignored, a linked worktree) and refuses in CI (reading G). The cases ask `catalogue.Sources`, `derive_aws`, `derive_gcp`, `build`, `verify(..., offline=...)`, `pinned_sources` and `cli.main`. `just scripts/test` exit 1, for the expected reason only: lint clean; the type-check's six errors are the unknown import symbols `store` (twice), `classify`, `cli` (twice) and `catalogue`; the fast tests stop at collection on those imports; the catalogue leg fails until T020 and T021. `just test` at the root exit 0 (validate and public-safe, 314 files) Corrected 2026-12-12 after review: 4 test functions, 7 cases added. contract-F3: an override's `action` on a service with no operation mapping, for an operation whose same-name action the document lacks (`aws:gizmos:GetGizmoAccount` mapped to a Read action gives `yes`, to a Write action `excluded`); seen failing first (`not-proven`). tests-F1: a `bills` line naming a call the catalogue does not hold is refused (`ValueError`) as the overrides and not-a-listing lines already were: an AWS call not in the models, an AWS call with a required input member, a Google method left out by C6 and a `list` that `aggregatedList` replaces; seen failing first; a line for a whole service (`aws:<service>:*`) and `state-files` are not refused |
| T014 | 2026-12-12: `scripts/account_inventory/store.py`, the only writer. `open_store(cwd, environ)` makes the proofs before any write, in order: `CI` or `GITHUB_ACTIONS` set; the root from `git rev-parse --show-toplevel` (absolute, holding `cfg/_config.yml`); the main checkout (`--git-dir` equal to `--git-common-dir`); `generated/account-inventory` absent; `git check-ignore -q` on a path in the store; `git ls-files -z _private` empty; each failure raises `Refusal` with exit 5 and the contract's sentence, and nothing is written. `Store.write(target, data)` is the one write function: the target resolved, links followed, refused (`WriteRefused`, a fault) outside the store or the outside copy's directory; directories made `0700`, files created `0600` with `O_EXCL` and `O_NOFOLLOW`; only the views (`to-decide.yaml`, `urgent.json`, `comparison*.json`, `findings.json`, `proof.json`, `classified/current`, `teardown/teardown-<take-id>.json`) are replaced whole, by a file written beside them in the store and renamed over them; the first write of a run into the store writes `README.txt` and a random `key` (`secrets.token_hex(32)`) when they are not there. The layout's paths and `new_take_id` (`YYYYMMDDTHHMMSSZ`, UTC). No call that removes a file or a directory. `just scripts/test-one tests/test_store.py`: 50 passed, T009's 38 among them (T010's 12 pass too: `copy_outside` was written in the same file in this step; see T015). `just scripts/test` exit 1, for the expected reason only: lint clean; the type-check's four errors are the unknown import symbols `classify`, `cli` (twice) and `catalogue`; the fast tests stop at collection on those imports; the catalogue leg fails until T020 and T021. `just test` at the root exit 0 (validate and public-safe, 315 files) Corrected 2026-12-12 after review (contract-F1): `Store.write(target, data, append=True)`, through the same function, adds whole lines (the data ends in a newline) with `O_APPEND` and `O_NOFOLLOW`, to a plain file for the owner alone: `classified/history.jsonl`, made when it is not there; a take's line file, made by the first such call and grown afterwards only by the same run (reading S); refused before anything is written for every other file, for a file already there that this run did not make, and in the outside copy. `just scripts/test-one tests/test_store.py`: 77 passed |
| T015 | 2026-12-12: `Store.copy_outside(copy_to)` in `scripts/account_inventory/store.py`, given the directory or `None` (it reads no setting). With `None` it prints `no outside copy: settings.copy_to is not set` on standard error and does nothing. Otherwise `copy_to` must be absolute, an existing directory, and one where `git rev-parse --git-dir` does not answer, else `WriteRefused` and nothing copied (not made when missing, reading F). The three (`decisions.yaml`, `shared.yaml`, and `classified/current`'s take id as `current`), each when present, are compared with the latest copy by name (read only to compare); when they differ, a new `<copy_to>/<YYYY-MM-DDTHH-MM-SS>/` (UTC) is written through the one write function, whose allow-list then holds the store and that directory alone; files `0600`, the directory `0700`, created new; earlier copies untouched; nothing read back into the store. One fault found in T010's own case and fixed in the test, not the module: `test_the_inventory_itself_is_never_copied` counted the frozen `classified/<take-id>/decisions.yaml` and `shared.yaml` as inventory, though its fixture gives them the same bytes as the live files the copy must hold byte for byte; the case now takes the frozen `classes.jsonl` for the classified inventory. `just scripts/test-one tests/test_store.py`: 50 passed, T010's 12 among them. `just scripts/test` exit 1, for the expected reason only (as T014: four unknown import symbols, collection stopped, the catalogue leg). `just test` at the root exit 0 (validate and public-safe, 315 files) |
| T016 | 2026-12-12: `scripts/account_inventory/classify.py`, the reader of the operator's two files (reading A): `read_decisions(path, *, would_bill=...)` gives `Decisions` (`settings` with `aws_profile` and `copy_to`, each `None` when absent, and the lists `allow`, `unread`, `place`, `confirm`, `urgent`), `read_shared(path)` gives `Shared`; each entry an `Entry` with `kind`, `ref`, `why`, `on`, `line` and its other `fields`. The files are read as YAML nodes (PyYAML's safe loader, opened for reading alone), so a key stays as written (`on`) and every fault names its line: `decisions.yaml does not read: line N` or `shared.yaml does not read: line N`, exit 9, also for the faults without a sentence of their own (reading E: `copy_to` relative, missing (reading F) or where `git rev-parse --git-dir` answers; a class or `teardown` not allowed; an `unread` form or reason not allowed; a key outside an entry's form; a key twice). A ref is unique in the file and a short word (`[A-Za-z0-9][A-Za-z0-9._-]{0,63}`, so a refusal keeps its shape). `two decisions about the same thing: <ref> and <ref>` for two entries of one kind about one call (`allow`), resource (`place`, `unread` by resource), finding (`urgent`), take and reason (`unread` counted), call and reason with regions that meet, or take and resource (`confirm`); an overlap only a take can show is left to the rules (T050, T061). The rules themselves are T055's. `just scripts/test-one tests/test_classify.py`: 65 passed, all of T011's. `just scripts/test` exit 1, for the expected reason only: lint clean; the type-check's three errors are the unknown import symbols `cli` (twice) and `catalogue`; the fast tests stop at collection on those imports (115 cases collected beside them); the catalogue leg fails until T020 and T021. `just test` at the root exit 0 (validate and public-safe, 316 files) Review (contract-F6): the format of a `ref` (`[A-Za-z0-9][A-Za-z0-9._-]{0,63}`) is this task's, not the contract's; kept, and taken as reading R for the operator to confirm |
| T017 | 2026-12-12: `scripts/account_inventory/cli.py` and `scripts/account_inventory/__main__.py` (which calls `cli.main`). The parser of the eight subcommands (`take [--session-wait M] [--workers N]`, `classify [--take]`, `compare [--take] [--against]`, `accept TAKE-ID`, `check`, `proof [--take] [--wait M]`, `teardown-list`, `catalogue build|verify [--offline]`; take ids checked as `YYYYMMDDTHHMMSSZ`); a wrong command line exits 2 and prints nothing, since no line of argparse's is a shape the contract allows (no `--help`). `print_seven_lines(store)` prints the seven lines from the latest take's latest `classes-<n>.jsonl`: the four classes and `unclassified` (no settled class) over the take's resources, `unread` the unread outcomes no decision's `ref` covers, `differences` `0` when the latest take is the classified one, the comparison's number when `comparison.json` stands beside the classified inventory, else `-`; every value `-` with no take or an unsettled one. `refuse(code, sentence)` prints `refused: <sentence>` and exits with the code; a sentence off the closed list, or under another code, exits 70 unprinted. `main`: CI refused first for every subcommand, then `store.open_store` for all but `catalogue` (reading G); a `Refusal` goes through `refuse`; any other exception exits 70 and prints nothing. The subcommands themselves are not built yet and exit 70 (`catalogue` until T020; the others until their tasks); `scripts/inventory catalogue verify --offline` exit 70, no `_private` made. `just scripts/test-one` over `test_store.py`, `test_classify.py`, `test_cli.py`: 182 passed, 2 failed by design (`check` with no take, T034; the refusal repeating only the refs, through `classify`, T053); the leak test over the offline subcommands passes for now only because they print nothing (exit 70) until built. `just scripts/test` exit 1, for the expected reason only: lint clean; the type-check's one error is the unknown import symbol `catalogue`; the fast tests stop at collection on that import (184 cases collected beside it); the catalogue leg exits 70 until T020 and T021. `just test` at the root exit 0 (validate and public-safe, 318 files) |
| T018 | 2026-12-12: `scripts/account_inventory/data/not-a-listing.yaml`, 6 lines, each with `call` (the catalogue's form `aws:<botocore service>:<Operation>`) and `why`: `aws:sts:GetSessionToken` and `aws:sts:GetScopedCredentials` (the two STS operations of the pinned botocore 1.44.23 that return credentials and pass rules 1 and 2; `GetFederationToken`, `GetDelegatedAccessToken` and the `AssumeRole` family need input and are out by rule 2), `aws:ecr:GetAuthorizationToken`, `aws:ecr-public:GetAuthorizationToken`, `aws:secretsmanager:GetRandomPassword`, `aws:iot:GetRegistrationCode`; each checked in the pinned models to be named as a reading with no required input. `just scripts/test` exit 1, for the expected reason only: lint clean; the type-check's one error is the unknown import symbol `catalogue`; the fast tests stop at collection on that import (184 cases collected beside it); the catalogue leg exits 70 until T020 and T021. `just test` at the root exit 0 (validate and public-safe, 319 files) Corrected 2026-12-12 after review (contract-F4): the six lines were the task's names alone. A scan of the pinned botocore 1.44.23 (rules 1 and 2, then the operations' names and the members of their answers) found seven more operations that hand out credentials or make something up: `aws:lakeformation:GetTemporaryDataLocationCredentials`, `aws:redshift:GetClusterCredentialsWithIAM`, `aws:redshift-serverless:GetCredentials`, `aws:waf:GetChangeToken`, `aws:waf-regional:GetChangeToken`, `aws:kinesis-video-archived-media:GetHLSStreamingSessionURL` and `GetDASHStreamingSessionURL` (a URL carrying a session token). Each added with its reason, 13 lines in all, left out whatever the reference rates it (the conservative reading); T021 reads their levels in the fetched reference. Offline over the pinned packages the 13 are all held by rules 1 and 2 and marked `excluded` |
| T019 | 2026-12-12: `scripts/account_inventory/data/would-bill.yaml`, `bills` 12 entries and `not_priced` empty (T089's), each with `call`, `price`, `source`, `read_on` 2026-12-12; every price read that day on the public pricing page named as its source, with no account (US East (N. Virginia) figures; where a page draws its table from its own price data, the figure that table shows). `aws:ce:*` $0.01 for each request (https://aws.amazon.com/aws-cost-management/aws-cost-explorer/pricing/); `aws:s3:ListBuckets` $0.005 per 1,000 LIST requests (S3 Standard's rate, which LIST pays in every storage class), `aws:s3:ListDirectoryBuckets` $0.00113 per 1,000 (S3 Express One Zone's PUT, COPY, POST, LIST rate) and `state-files` $0.0004 per 1,000 GET requests (https://aws.amazon.com/s3/pricing/; the S3 list rate confirmed, as the task asked); `aws:kms:*` $0.03 per 10,000 requests beyond 20,000 a month free (https://aws.amazon.com/kms/pricing/); `aws:secretsmanager:*` $0.05 per 10,000 API calls (https://aws.amazon.com/secrets-manager/pricing/); `aws:sqs:*` $0.40 per million beyond 1 million a month free (https://aws.amazon.com/sqs/pricing/); `aws:sns:*` $0.50 per million beyond the first million (https://aws.amazon.com/sns/pricing/); `aws:cloudwatch:*` $0.01 per 1,000 API requests beyond 1 million a month (https://aws.amazon.com/cloudwatch/pricing/; the page prices every API request, so the whole service is held, the metric and dashboard calls among them); `aws:glue:*` $1.00 per million Data Catalog requests beyond the first million (https://aws.amazon.com/glue/pricing/; the page does not say which listing calls are Data Catalog requests, so every Glue listing call is held: the conservative reading, which sends nothing that may bill); `gcp:storage.v1:storage.buckets.list` and `gcp:storage.v1:storage.projects.hmacKeys.list` $0.005 per 1,000 Class A operations (Standard storage, single region; $0.01 dual- or multi-region), 5,000 a month free in three US regions; the page lists both methods as Class A (https://cloud.google.com/storage/pricing; the Cloud Storage list rate confirmed). `just scripts/test` exit 1, for the expected reason only: lint clean; the type-check's one error is the unknown import symbol `catalogue`; the fast tests stop at collection on that import (184 cases collected beside it); the catalogue leg exits 70 until T020 and T021. `just test` at the root exit 0 (validate and public-safe, 320 files) |
| T020 | 2026-12-12: `scripts/account_inventory/catalogue.py` and the `catalogue` subcommand in `scripts/account_inventory/cli.py`; no network used (`catalogue build` not run: T021). `Sources(botocore_data, discovery, reference, data)`; `pinned_sources()` (the pinned botocore's `data`, `googleapiclient`'s `discovery_cache/documents`, the reference's public address, the package's `data/`). `derive_aws`: botocore's own loader over `botocore_data` alone (no default or user search path); rule 1 (`List`, `Describe`, `Get`), rule 2 (no required input member); the proof from the Service Authorization Reference (the operation's `AuthorizedActions` by SDK name and method; with no operation mapping the action of the same name under the prefix `mapping.json` gives; an override's `action` for a call the reference does not map), its level `List`, `Read`, `Write`, `Permissions management` or `Tagging` from the action's properties, None when an action is not found; `send` in order: `excluded` (not-a-listing, its reason in `send_why`; or an action that writes, manages permissions or tags), `not-proven`, `would-bill` (exact call or `<service>:*`, the price in `send_why`), `yes`; `scope` `global` when the aws partition of `endpoints.json` marks the endpoint prefix not regionalised or an override says `global`; `paging` `model` (paginators), `token` (an output member holding Token or Marker that the input takes, the names kept in `tokens`), `none`; `items_at` the paginator's result key or the first top-level list; `setting` by rule when the answer has no top-level list; `sensitive` over every shape the answer reaches; an override line's `why`, `parameters`, `identity`, `lists_what` copied. `derive_gcp`: every stable version, else the newest prerelease; `list`/`aggregatedList`, GET, path parameters only the project (`project`, `projectId`, or `parent`/`name` of `projects/[^/]+`) and at most one location (`parent`/`name` of `projects/[^/]+/locations/[^/]+`, `region`, `zone`), no query parameter with `required: true`; `aggregatedList` over `list` in one collection; proof `{http: GET}`. Table rules (each a `ValueError`): an override line without `call`, `why`, `source` or `read_on`, a key off the contract's list, a kind other than the six, `tags` but for `aws:resourcegroupstaggingapi:GetResources`, `scoped` with no `parameters`, `lists_what` but for `view`, a call twice or not in the catalogue; a not-a-listing line other than `call` and `why`, or naming a call rules 1 and 2 do not keep; `would-bill.yaml` other than `bills` and `not_priced` with their keys. Files written sorted (`indent=2`, keys sorted). `verify(offline=True)` (or with no reference) takes each AWS operation's actions and level from the committed catalogue and derives the rest again. The reference is read into memory, never to disk; nothing in the module removes a file. The subcommand: `build` prints nothing, exit 0; `verify` prints `catalogue: matches` (exit 0) or `catalogue: differs: <file>` for each file (exit 1). `just scripts/test-one tests/test_catalogue.py`: 55 passed, all of T013's. `just scripts/test` exit 1, for the expected reasons only: lint clean; 0 type errors; the fast tests 237 passed, 2 failed by design (`check` with no take, T034; the refusal repeating only the refs, through `classify`, T053); the catalogue leg prints `catalogue: differs:` for both files, which do not exist until T021. Offline, over the pinned packages and no reference, the rules keep 2,698 AWS operations in 384 services (botocore 1.44.23; research: 2,692 in 383 on 1.44.19), 307 `setting`, paging 1,840 `model`, 386 `token`, 472 `none`, 219 `sensitive`; and 1,027 Google Cloud methods in 161 APIs (research's floor: 872 in 145); T021 records the figures with the reference. `just test` at the root exit 0 (validate and public-safe, 321 files) Corrected 2026-12-12 after review. contract-F3: with no operation mapping, the action of the same name is used only when the service's document has it; otherwise none is found, and an override's `action` maps the call (before, the same-name action was always given, so an override's `action` was never read and the call stayed `not-proven`). tests-F1: `derive_aws` and `derive_gcp` refuse a `bills` line that names a single call the catalogue does not hold (not `<service>:*`, not `state-files`). Over the committed tables this refuses `gcp:storage.v1:storage.buckets.list`, which rule C6 leaves out (its query parameter `project` is required): `catalogue verify --offline` now exits 70 rather than printing `catalogue: differs:`, until the operator settles the fault reported below. `just scripts/test-one tests/test_catalogue.py`: 62 passed, 1 failed by design (T089's offline test) |
| T089 (its offline test only) | 2026-12-12, after review (contract-F2, safety-F1, tests-F2): in `scripts/tests/test_catalogue.py`, `test_every_committed_catalogue_service_has_a_bills_entry_or_a_not_priced_line`, over the committed `data/would-bill.yaml`, `aws-catalogue.json` and `gcp-catalogue.json`, no network. A service is a catalogue id before its last colon (`aws:<service>`, `gcp:<api>.<version>`), and it is covered by any `bills` line of that service (a call or `<service>:*`) or a `not_priced` line naming it. Recorded failing: `aws-catalogue.json is not committed yet (T021)`. T089 stays unticked: its price lists are read after T021. After every correction of this review: `just scripts/test` exit 1, for the expected reasons only: lint clean; 0 type errors; the fast tests 271 passed, 3 failed by design (this test; `check` with no take, T034; the refusal repeating only the refs, through `classify`, T053); the catalogue leg exits 70 (the committed `would-bill.yaml` line refused, fault (2) below; the catalogues are not there until T021). `just test` at the root exit 0 (validate and public-safe, 321 files) |
| Faults reported (Phase 2 part A review) | 2026-12-12, reported to the operator, no design file edited. (1) contract-F1: T009's "created new and never opened for writing again" against contracts/files.md's "never, once the take has ended" and "`history.jsonl` only grows"; the store follows files.md (reading S). (2) safety-F3, tests-F1: rule C6 (contracts/catalogue.md, research R3) leaves out a method with a required query parameter, and Cloud Storage's `storage.buckets.list` (path `b`) takes the project as one, so the catalogue never lists a bucket, while decision C3 puts that call on `would-bill.yaml` for certain; one way, for the operator: C6 takes a required query parameter that is the project (`project`, `projectId`) as it takes the path's project. Until then the committed `would-bill.yaml` line is refused by `catalogue` (T020's record). (3) safety-F8: the fixtures use the Google project numbers `111111111111` and `222222222222`, which the working rules' placeholders do not name; the operator to approve them or name one |
| Decision on fault (3) | 2026-12-12, the operator: "A". `111111111111` and `222222222222` are the Google project-number placeholders, added to the working rule "Public repository"; the fixtures are unchanged |
| Decision on fault (2) | 2026-12-12, the operator: "A". Rule C6 takes a required query parameter named `project` or `projectId` as the project, filled with the configuration's project id when sent; written into contracts/catalogue.md (the Google rule) and research R3 rule 4 as the operator's decision A of 2026-12-12 (a design-file edit on the operator's word). Of the 612 API descriptions the pinned `google-api-python-client` ships, only `storage.buckets.list` has such a parameter. `catalogue.py`'s `_gcp_scope` follows; the fixture `boxes.v1.json` and two cases in `test_catalogue.py` hold it (the bucket list in, a list that also needs a bucket left out): `just scripts/test-one tests/test_catalogue.py` 64 passed, 1 failed by design (T089's offline test, until T021) |
| T021 | 2026-12-12: `scripts/inventory catalogue build` read the Service Authorization Reference over the network with no account and wrote both catalogues. Two faults of `catalogue.py` found against the real reference and fixed, each with its fixture and case: the real `mapping.json` nests the names as `SDK.Python.Boto3.<service>.service` (the fixture had assumed a flat map; `_boto3_prefixes`); and reading T (an operation listed with no `AuthorizedActions`). Reading U. AWS, botocore 1.44.23: 2,698 operations in 384 services (research: 2,692 in 383 on 1.44.19); levels List 1,793, Read 855, Write 8, none found 42; `setting` 306 after T022 (307 by rule; `iam:GetUser` is `caller`; research: 304); paging `model` 1,840, `token` 386, `none` 472 (research: 1,837 and 391); `sensitive` 219; `global` 168. Google Cloud, `google-api-python-client` 2.204.1: 913 methods in 161 APIs (research's floor: 872 in 145; T020's offline 1,027 came before reading U). `send` after T024: AWS `yes` 2,492, `would-bill` 147, `not-proven` 42, `excluded` 17 (13 not a listing, 4 an action that can write); Google `yes` 892, `would-bill` 21. `just scripts/test`: the catalogue leg prints `catalogue: matches`. `just test` at the root: first refused by the public-safe gate ("Fault reported (Phase 2 part B)"); after the operator's allowance, exit 0 (validate and public-safe, 327 files) |
| T022 | 2026-12-12: `scripts/account_inventory/data/aws-overrides.yaml`, 348 lines, each with `why`, `source` (the operation's page, `https://docs.aws.amazon.com/goto/WebAPI/<uid>/<Operation>`) and `read_on` 2026-12-12. The candidates, from `aws-catalogue.json`: 468 operations whose names end in one of 42 words (`Jobs` 85, `Versions` 38, `Types` 33, `Templates` 33, `Event` 31, `Recommendations` 20, `Events` 18, `Status` 18, `Offerings` 14, `Reports` 13, `Usage` 12, `History` 12, `Executions` 10, and 29 more, each under 10: `Insights`, `Findings`, `Options`, `Report`, `Statuses`, `Metrics`, `Regions`, `Catalog`, `Blueprints`, `Available`, `Limits`, `Locations`, `Runs`, `Products`, `Statistics`, `Activities`, `Zones`, `Quota`, `Supported`, `Pricing`, `Offering`, `Categories`, `Capabilities`, `Engines`, `Logs`, `Features`, `Prices`, `Quotas`, `Languages`), and 45 with an optional owner or scope parameter: 506 in all (research: 344 and 59, with its own words). Each judged on the operation's own text in the pinned botocore (the API reference's text); 343 got a line, 163 none (a list of things the account made, or text that did not confirm). By kind: `history` 183, `offerings` 121, `scoped` 21, `view` 18 (each naming the call that lists what it reports on, checked to be in the catalogue), `caller` 1 (`iam:GetUser`), `tags` 1 (`aws:resourcegroupstaggingapi:GetResources`, the catalogue's id for `tag:GetResources`). The design's lines all there: `scoped` `ec2:DescribeImages` `Owners=[self]`, `ec2:DescribeSnapshots` `OwnerIds=[self]`, `iam:ListPolicies` `Scope=Local`; `ec2:DescribeInstanceTypes` offerings; `ec2:DescribeSpotPriceHistory` history; `ec2:DescribeInstanceStatus` view of `ec2:DescribeInstances`; `s3:ListBuckets` `global`; `glue:GetConnections` `HidePassword=true`; `ec2:DescribeRegions` `AllRegions=true` (offerings). `scoped` only where the reference names the value that limits the answer to the account and the default does not already (an `IncludeShared` that defaults to false, or an owner that defaults to the account's own, got no line); an owner parameter with no documented value (`apigatewayv2:ListPortalProducts`, `medialive`'s `Scope`, `workspaces:DescribeApplications`, `redshift:DescribeEndpointAccess`, `codeguru-reviewer`, `iam:ListDelegationRequests`) got none. One `action`: `s3:ListDirectoryBuckets` maps to `s3express:ListAllMyDirectoryBuckets`, which the operation's text names and the reference has at level List; it is now proven. `aws:cognito-sync:ListIdentityPoolUsage` reports on identity pools whose own list needs input and is not in the catalogue: left a `resources` call, so the pools still show. Seen, not changed: `aws:personalize-runtime:GetRecommendations` and `GetActionRecommendations` are in the catalogue as readings (level Read) with no required input; sent with none, they are refused by the service (a campaign or recommender is needed). `just scripts/test` exit 1, for the expected reasons only: lint clean; 0 type errors; the fast tests 276 passed, 2 failed by design (T034, T053); `catalogue: matches` |
| T023 | 2026-12-12: `scripts/account_inventory/data/gcp-overrides.yaml`, 291 lines, each with `why`, `source` (the API's documentation link from its discovery document) and `read_on` 2026-12-12. The candidates, from `gcp-catalogue.json`: the list methods whose collection's name matches one of 59 patterns for offerings (types, versions, `locations`, `regions`, `zones`, tiers, shapes, character sets, descriptors and the like), histories (operations, jobs, builds, batches, runs, executions, findings, occurrences, histories, traces and the like) or reports (`usableSubnetworks`, discovered things, insights): 327. Each judged on the method's description in the pinned discovery document; the 105 operations methods and 96 locations methods by their answer's shape as well (`ListOperationsResponse`, `ListLocationsResponse`), since Dialogflow's six carry no description. By kind: `history` 146 (105 operations), `offerings` 144 (96 locations), `view` 1 (`container`'s `usableSubnetworks.list`, of `compute.subnetworks.aggregatedList`); 36 got no line (things the project made: Cloud Run and Scheduler jobs, custom images, custom roles, rules, templates; or a mix, as Vertex AI's voices, custom with Google's). `just scripts/test` as T022 |
| T089 | 2026-12-12, with no account. AWS's Price List index named 276 offers; each of 50,000,000 bytes or less read whole, seven larger ones in their US East (Ohio) file. An offer prices requests when a product whose `productFamily` is exactly `API Request` has an on-demand price above zero: 19 offers (listed in `would-bill.yaml`'s head). A catalogue service matched to its offer by the offer's service name against the model's full name, by hand where they differ (Pricing Calculator, Systems Manager, Keyspaces, Managed Service for Prometheus, Payment Cryptography), and the data-plane and streams services with their offer. Amazon EC2's offer (9.2 GB; 442 MB for US East (Ohio)) was read in its 72 smallest region files of 108 (Local and Wavelength Zones, and Asia Pacific (Taipei), 52.2 MB: over the 50,000,000 bytes used for the others, which I note); none has an `API Request` product; its one request-priced family, `EBS direct API Requests`, is the EBS direct APIs, none in the catalogue (each needs a snapshot id); the 36 larger region files were not read, so EC2's `not_priced` line says so. Google: each catalogue API's pricing page read for a price on the API's own requests. `bills` 36 (T019's 12, then 14 AWS and 10 Google by rule), `not_priced` 524. The offline test passes. `just scripts/test` as T022. `just test` at the root: refused by the gate, then exit 0 after the allowance (below) |
| T024 (built; checkpoint not passed) | 2026-12-12: `scripts/inventory catalogue build` again (37 seconds, the reference over the network): both catalogues carry T022's and T023's kinds and T089's entries; AWS kinds `resources` 2,047, `setting` 306, `history` 183, `offerings` 121, `scoped` 21, `view` 18, `caller` 1, `tags` 1; Google `resources` 622, `history` 146, `offerings` 144, `view` 1; `send` as T021's record. The checkpoint does not pass: `just scripts/test` exit 1 (the two by-design failures of T034 and T053, which pass only when those subcommands are built), so `just scripts/full-test`, which runs `test` first, has not reached its online leg; and `just test` at the root, first refused by the gate, exit 0 after the allowance (327 files) | Passed 2026-12-12 at T066's run and T070's second run, once every subcommand was built: `just scripts/test` passed whole (676 passed, 0 failed, 0 skipped), `just scripts/full-test` passed (`catalogue: matches` against the public reference), and `just test` at the root passed over `scripts/account_inventory/data/` (T100) |
| Fault reported (Phase 2 part B) | 2026-12-12, reported to the operator, nothing allowed and no file reshaped to pass. `just test` at the root: `public-safe: REFUSED -- 28 findings in 327 files`, every one the soft rule `high-entropy` (forty or more letters, digits and slashes holding all three) on a public web address: 11 `goto/WebAPI` pages in `aws-overrides.yaml` whose version date and long operation name join (`15/DescribeCapacityBlockExtensionHistory`), 5 Price List offer addresses in `would-bill.yaml` (`0/aws/AWSElementalMediaStore/current/index`), and the same 12 times in `aws-catalogue.json`, which copies a price's source into `send_why`. The remedy T007 names: an allowance by decision in `cfg/_config.yml` (`public_safe.allow`), on the operator's word, followed by `just config-drift`, which reaches the accounts and is otherwise not run before the walk |
| Decision on the gate (Phase 2 part B) | 2026-12-12, the operator: "allow the three data files". Three `path:` entries added to `public_safe.allow` in `cfg/_config.yml`, with their reason: `scripts/account_inventory/data/aws-catalogue.json`, `aws-overrides.yaml` and `would-bill.yaml`; the gate no longer scans those three files. `just config-drift` not run: it reaches the accounts, and is left to the walk. `just test` at the root exit 0 (validate and public-safe, 327 files) |
| Fault reported (Phase 3) | 2026-12-12, reported to the operator, nothing allowed and no file reshaped to pass. `just test` at the root: `public-safe: REFUSED -- 3 findings in 349 files`, each `aws-access-key`: the made-up key the fast tests handed botocore, written in the shape of an AWS access key id, in `scripts/tests/test_cli.py` (twice) and `scripts/tests/test_sender_aws.py` (once) |
| Decision on the gate (Phase 3) | 2026-12-12, the operator: "use a plain fake key". The made-up key is now `example-access-key-id` in both files (botocore takes any text); nothing allowed in `cfg/_config.yml` |
| T025 | 2026-12-12: `scripts/tests/test_outcomes.py` written first, 82 cases: every line of contracts/catalogue.md's closed table for both clouds, its groups tried in order (held, held while probed, retried, empty, unread), anything matched by no line `unread` `unknown-answer`, a would-bill answer `would-bill`, the region status of reading K, and Google's features (ErrorInfo reasons, the older `errors[].reason`, the consumer). All pass after T035 and T039 |
| T026 | 2026-12-12: `scripts/tests/test_places.py` written first, 11 cases: exactly two places from the fixture tree, a section not wanted is no place, the sign-in (the setting, else the runtime's profile), each probe on a fresh sender through `session-probe`, exit 7 for no session and for another account or project (reading W), the region read. Four added at T048 for the project's enabled services and regions with their zones: 15, all pass |
| T027 | 2026-12-12: `scripts/tests/test_sender_aws.py` written first, 34 cases, on botocore's Stubber and a session with example keys, no network: each of the four lists lets through what it holds and nothing else, a refused request is neither sent nor written, every page followed, the tripwire, truncation, retries by the table, redaction of sensitive members as keyed digests, one line for each request with the take in its user agent. At T046 the state-file line's `bucket` and `key` (reading Z). All pass |
| T028 | 2026-12-12: `scripts/tests/test_sender_gcp.py` written first, 13 cases over a fake transport answering from `fixtures/answers/gcp/`: GET and nothing else, the aggregated list the widest, the quota project and the take in every request, the location wildcard, unreachable locations kept, labels as marks. All pass |
| T029 | 2026-12-12: `scripts/tests/test_sweep.py` written first, 19 cases with an injected clock: the region status (reading K), one final outcome for each call and region, off and changing regions sent nothing, an unknown region swept, a global call once, would-bill and not-proven and excluded (reading I), the wait for a session with its standard-error lines and `session lost`, `credentials-refused-here`, a throttled call put back once, truncated and oversized, never more than one call for a service in a region, Google's one call for a service not enabled, settings kept, and the resources' assembly (marks from the item, joined, `{}` or `not readable`; one resource for one ARN, reading J; `belongs_to` and `bills`). All pass |
| T030 | 2026-12-12: `scripts/tests/test_ci_guard.py` written first, 14 cases over the fake gh: one GET with `GH_PAGER` and `GH_PROMPT_DISABLED`, a run in progress or no answer refused with exit 3 before a take, a run started during the take or no answer at its end unsettling it. All pass |
| T031 | 2026-12-12: `scripts/tests/test_records.py` written first, 17 cases: the field map over `meta-state/`, the state files read through `state-files` only for the buckets and keys the records name, a state file not allowed or refused left unread with its reason, the entity-tag re-check (304 unchanged, anything else moved), the declarations and the foundation, the linking of resources to records with `record-only` and `recorded-not-found` (reading X), files opened for reading alone. All pass |
| T032 | 2026-12-12: `scripts/tests/test_compare.py` written first, 7 cases: added, removed, changed and moved by the six fields, settings that moved (reading Q), the catalogue moved, the comparison's file beside a take or the classified inventory. All pass |
| T033 | 2026-12-12: `scripts/tests/test_proof.py` written first, 29 cases, no cloud: a take whose lines pass (with state-file reads and probes among them) passes; thirteen lines outside their allow-list fail (a catalogue call not sent by rule, a state-file read of another bucket or key or naming none, a probe not one of the three, `audit-record` in a take, an unknown list, AWS on Google's list and Google on AWS's); a Google line not a GET fails; the audit record asked in every region that was on and in `us-east-1`, for the take's keys and window, every page, two lookups a second at most, after `--wait`; a write of the take fails, an event without the take's id is not judged, a refused lookup is `the audit record could not be read`; no session exit 7 before `proof.json`; Google has no second step; the `audit-record` list holds `LookupEvents` alone. All pass after T046 |
| T034 | 2026-12-12: added to `scripts/tests/test_cli.py`, 13 test functions, 18 cases, over synthetic clouds: `cli.CLOUDS` gives the real guarded senders' code with every answer canned from `fixtures/answers/`, a few calls of the committed catalogues, a clock that moves a second at each reading, the fake gh. `take` does steps 1 to 9 in order (read from `requests.jsonl` and the gh calls) and ends settled with the seven lines, every resource unclassified; `take.json` holds the data model's "Take"; a workflow run started, records that moved, and an interruption leave it unsettled (exit 4, nothing on standard output); exits 3, 5, 7 and 9 come before a take's directory; a second take is a new one and the first is not rewritten; the outside copy or the no-copy line; the same clouds twice compare to `differences: 0` (SC-001); `compare` exits 0 whatever the number; `proof` of a take passes; the leak test over `take`, `proof`, `compare` and `compare --against`. All pass after T048 |
| T035 | 2026-12-12: `scripts/account_inventory/data/outcomes.yaml`, the closed table with each line's source; no Google 404 line; `quota-project` before Google's `access-refused`; no AWS `service-not-enabled` line; the unread reasons for both clouds where the contract names no cloud |
| T036 | 2026-12-12: `scripts/account_inventory/data/record-fields.yaml`: lineage, `instance-state` (current), storage and storage-state, runtime-facts' network, subnets and security groups (used), `state-locations` (`workspaces.*.key`), and the bootstrap's `providers.tf` backend; paths with `*`, `[]` and `@key`, `place_from`, `stands_when` |
| T037 | 2026-12-12: `scripts/account_inventory/data/parents.yaml`, four lines: a volume to its instance, a network interface to its instance, an image to its snapshots (the parent names the child), a Google disk to its users |
| T038 | 2026-12-12: `scripts/account_inventory/data/billing.yaml`, 13 kinds, each with its pricing page and `read_on` 2026-12-12; a kind with no line bills `unknown` |
| T039 | 2026-12-12: `scripts/account_inventory/outcomes.py`: the table loaded and checked, `judge` for both clouds, the region status, the Listing-call outcome and its checks, `make_resource` (reading B), `digest`. T025's 82 cases pass |
| T040 | 2026-12-12: `scripts/account_inventory/places.py`: `read_places`, `aws_profile` (decision D5), `probe_aws` and `probe_gcp` (reading W), `read_regions` through `session-probe`; at T048 `enabled_services` and `gcp_regions`. T026's cases pass |
| T041 | 2026-12-12: `scripts/account_inventory/ci_guard.py`: one `gh api --method GET` of the workflow's runs, `before` (exit 3) and `after` (the unsettled reasons). T030's cases pass |
| T042 | 2026-12-12: `scripts/account_inventory/records.py`: the field map, the state files through the guarded sender's `state-files` list (reading C), each read state file a resource, the re-check with `IfNoneMatch`, the declarations and the foundation, the link of resources to records (reading X); tree files opened for reading alone. T031's cases pass |
| T043 | 2026-12-12: `scripts/account_inventory/compare.py`: the six fields, settings (reading Q), the catalogue moved, `comparison.json` or `comparison-against-<take>.json` through the store. T032's cases pass |
| T044 | 2026-12-12: `scripts/account_inventory/sender_aws.py`: the guard registered first on `provide-client-params` of every client it makes, the four lists, the line written at `after-call` and `after-call-error`, botocore's retries off and the table's retries here, every page by answer kind, truncation and the tripwire, redaction, identifiers (readings V and Y), the Tagging API's marks. T027's cases pass |
| T045 | 2026-12-12: `scripts/account_inventory/sender_gcp.py`: GET alone, URLs from the pinned API descriptions, the quota project, the location wildcard, every page, unreachable locations, labels as marks (reading Y). T028's cases pass |
| T046 | 2026-12-12: `scripts/account_inventory/proof.py`: step 1 over `requests.jsonl` against the committed catalogue, the take's allowances and the records' state files (reading Z); step 2 through `audit-record` alone, in every region that was on and `us-east-1`, for the take's keys between its start and end, after `--wait`, two lookups a second at most; `proof.json` with the result and its own requests. The guarded sender's `state-files` lines now carry `bucket` and `key`. T033's cases pass |
| T047 | 2026-12-12: `scripts/account_inventory/sweep.py`: the regions, the workers (never two for a service in a region), the wait for a session, the throttled calls put back, Google's services not enabled asked once each (the same call each take: the first by id), the resources' assembly. T029's cases pass |
| T048 | 2026-12-12: `take`, `proof` and `compare` in `scripts/account_inventory/cli.py`. `take`: the operator's files (an unwritten one is empty), the outside copy, a probe for each place on the sign-in decision D5 chooses, GitHub, the take's directory, the regions and the project's services and regions, the records and declarations, the sweep of each place, the assembly and the link, the re-check and GitHub again, then `take.json` (readings Z and AA) and the line files whole; every request of the take, from the first probe, in `requests.jsonl`. Unread lines also carry each state file unread, each record-only resource, and each `recorded-not-found` value by `resource:`. `compare` beside the classified inventory or `--against` a take; `proof` on the real senders. `urgent: -` until T058 (reading AB). The real senders are reached through `cli.CLOUDS`, which the fast tests replace. T034's cases pass |
| T049 (checkpoint not passed) | 2026-12-12, synthetic data only, no cloud account called. `just scripts/test`: lint clean; 0 type errors; the fast tests 524 passed, 2 failed, 0 skipped: the failures are the two by design, `check` with no take (T053's `check`) and the refusal repeating only the refs (through `classify`, T053), which pass only when Phase 4 builds those subcommands; `catalogue: matches`. From `scripts/tests/test_cli.py`: two takes of the same synthetic clouds compare to `differences: 0` (SC-001); every recorded resource of the fixture is found or reported, as `record-only` or `recorded-not-found` (SC-003, T031's cases and the take's unread lines); every AWS request passed one of the four lists and every Google request was a GET, each in `requests.jsonl`, and a write was refused unsent and unwritten (SC-004, T027's and T033's cases). `just test` at the root: exit 0 after the operator's decision on the gate (validate and public-safe, 349 files) | Passed 2026-12-12 at T066's run, once Phase 4 built `classify` and T065 built `check`: `just scripts/test` passed whole (660 passed, 0 failed, 0 skipped; 676 at T070's second run), and `just test` at the root exit 0 (T100) |
| T050 | 2026-12-12: `scripts/tests/test_classify.py`, 42 cases added beside T011's 65: the mark's value (5 cases) and the configuration's id; the refusal `no recorded resource carries the mark this script computed`; rules 1 to 7 each with its class and its evidence line (the state file and the CI role as foundation, C1b and D4; a `used` record never recorded; the OIDC provider and the pool on the foundation list with no record, "shared, kept" by rule 3; the operator's list exact, no case folded; a mark or a name only proposing, a creator and a creation date placing nothing; a part taking its parent's class, keeping evidence of its own, and waiting on a parent not placed; rule 7 with "a kind this system never makes" and, C2, marks not readable; a complete Tagging answer without the ARN as no mark); five cases the evidence cannot settle; `place` with rule `decision`, moving a recorded resource out and settling a conflict; stale decisions and shared entries; `unread` by call (one call, one reason, its regions), by resource (C1a, its three reasons; a state file read later makes it stale; an accepted state file makes nothing recorded), and counted (B1: the right count accepts all, one too low and one too high refused at the entry's line, an earlier take stale, beside a call decision of its reason refused by both refs, refused for the four reasons); every resource one class and one line in one of the ten forms; nothing "this configuration's" without a record or a decision; a new `classes-<n>.jsonl` beside the earlier, `to-decide.yaml` in the decisions file's shape (C1a by resource, B1 counted, never would-bill), `findings.json` with the stale entries. Recorded failing: 38 failed, 69 passed (T011's 65, and the four refusals of the counted line, which the reader already makes) |
| T051 | 2026-12-12: `scripts/tests/test_urgent.py`, 36 cases: the table's two rules and `blind`, no address in it, a kind with no check a fault; `billing-no-owner` with no owner, and none with any of the six owners, with `bills` `unknown` or `no`, or with marks not readable (reading AD); `open-to-the-world` over 11 open and 9 closed answers (security group rules and groups, firewall rules, a public image, public databases and a Cloud SQL instance, roles anyone may assume, as a mapping and URL-encoded); a decision stopping its finding only; `urgent.json`'s fields; the resource unchanged. Every-address values built when the tests run. Recorded failing at collection (no `urgent` module) |
| T052 | 2026-12-12: `scripts/tests/test_teardown.py`, 10 cases: the recorded and the approved unrecorded with key, kind, record and parent; never foundation, shared, not ours, not approved, proposed, unconfirmed or none; from the classified inventory alone (a later take and a later classification of the accepted take change nothing); none without a classified inventory. Recorded failing at collection (no `teardown` module) |
| T053 | 2026-12-12: `scripts/tests/test_cli.py`, 8 cases added: `classify` makes no call (no sender made), prints the seven lines, `urgent: 1`, `urgent details:`, `to decide:`, `stale: 1 decisions, 0 shared entries`, and a second run writes `classes-2.jsonl`; `urgent: 0` with no details; 6 `the take is unsettled`; 5, 9 (the file) and 9 (the mark); `--take` named, latest, and one that does not exist (exit 2); the outside copy made once when the files changed. The take's case now holds step 10: `classes-1.jsonl` over every resource, the seven lines from it, `urgent.json`, `urgent: N`. The leak test over `classify` was T012's. Recorded failing: 10 failed (these 8, the take's case, and T012's refusal through `classify`; `check` with no take is T062's) |
| T054 | 2026-12-12: `scripts/account_inventory/data/urgent-rules.yaml`: `rules`, eight `open-to-the-world` lines (each a kind and its `when` in words) and `billing-no-owner`; `blind`, four lines, the bucket's first. No address written (reading AD). `just scripts/test`, then `just test` at the root: below, T059 |
| T055 | 2026-12-12: the seven rules in `scripts/account_inventory/classify.py`: `mark_value`, `read_config_id`, `TakeView`, `read_take`, `apply_rules` (the mark check; `place` first; rules 1 to 5; rule 6 through each part's parents, a chain followed, a cycle cut; rule 7), the `unread` decisions (C1a, B1) and the stale entries, `write_run` and `to_decide` (readings AC, AE). `records.read_names` gives the names (reading AC). T050's cases pass |
| T056 | 2026-12-12: `scripts/account_inventory/urgent.py`: `read_rules`, `CHECKS` (one check to a kind), `find`, `counted`, `document`. T051's cases pass |
| T057 | 2026-12-12: `scripts/account_inventory/teardown.py`: `derive` and `from_store`; it writes nothing. T052's cases pass |
| T058 | 2026-12-12: `classify` and step 10 of `take` in `scripts/account_inventory/cli.py`: the operator's files read (an unwritten `shared.yaml` empty), the outside copy, the rules, the urgent findings, `classes-<n>.jsonl`, `to-decide.yaml`, `findings.json`, `urgent.json`; then the seven lines, `urgent: N`, `urgent details:`, `to decide:`, `stale:`. **unread** is counted from the latest classification (reading AC). `compare` prints `urgent: N` from the take's `urgent.json` (`urgent: -` when none was written). T053's cases pass |
| T059 | 2026-12-12, synthetic data only, no cloud account called. `just scripts/test`: lint clean; 0 type errors; the fast tests 621 passed, 1 failed, 0 skipped: the failure is by design, `check` with no take, which passes only when T062 builds `check`; `catalogue: matches`. From `scripts/tests/test_classify.py`: every resource of the synthetic take has exactly one class and one line of evidence once settled, in one of the ten forms; 0 resources are "this configuration's" without a record in the sense `made` (its own, or its parent's under rule 6) or a decision (SC-002); a mark alone places nothing (rule 5 proposes; another configuration's mark leaves it unplaced). `just test` at the root: exit 0 (validate and public-safe, 354 files) | Passed 2026-12-12 at T066's run, once T065 built `check`: `just scripts/test` passed whole (660 passed, 0 failed, 0 skipped) |
| T060 | 2026-12-12: `scripts/tests/test_compare.py`, 10 cases added: with no classified inventory, `compare` prints `differences: -` and writes no `comparison.json`; `accept` freezes `classified/<take-id>/` (`classes.jsonl`, and `decisions.yaml` and `shared.yaml` byte for byte), adds one line to `history.jsonl` (`take`, `accepted_on`, `replaces`, `counts`) and writes `current`; the inventory it replaces is byte for byte the same and `history.jsonl` only grows; a re-take with nothing changed has 0 differences, a resource made since is added; refused, exit 6: `the take is unsettled`, `that is not the latest take`, `2 unclassified, 1 unconfirmed`, `1 unclassified, 0 unconfirmed` (a resource with no row), with nothing under `classified/`; no subcommand but `accept` writes under `classified/`. Recorded failing: 10 failed (no `compare.current`, no `compare.accept`) |
| T061 | 2026-12-12: `scripts/tests/test_classify.py`, 10 cases added: an unchanged resource keeps its class and evidence, `carried_from` the classified take; an added one has no class until placed; a changed one is `unconfirmed`, the rules' class proposed, settled by a `confirm` of the latest take, still held by one naming another take (stale); a `confirm` of what did not change is stale; D6's line confirms the 2 that were and stay "not this configuration's" and not the one whose class by the rules moved or the recorded one; a count one too low and one too high are each refused, exit 9, `decisions.yaml does not read: line N`, no count printed; D6's line naming another take is stale; `read_classified` reads the store; `to-decide.yaml` gives each changed resource as a `confirm` entry with the fields that changed, and D6's line with its count, which completed and copied whole confirm them all. Not run before T064's code was written, against the plan's order: the first run was after it, 117 passed. Before T064 they could not have passed: `classify.Classified`, `classify.read_classified` and the `classified` argument did not exist |
| T062 | 2026-12-12: `scripts/tests/test_cli.py`, 18 cases added: `compare` beside the classified inventory exits 0 with its number and `comparison: <path>`; `accept TAKE-ID` prints the seven lines with `unclassified: 0` and `differences: 0`, and `urgent: N`, freezes the files, its `counts` are the printed values, the outside copy holds the new pointer (D7), and accepted again it writes nothing; `accept` refused: unclassified (exit 6), not the latest, unsettled, and with no id (exit 2, silent); `check` makes no call and leaves the store and the outside copy byte for byte the same; `check` passes with exactly `urgent: 0` and `check: passed` on standard error; one case for each of the seven reasons, named and never counted, the status line last; `teardown-list` refused (exit 1, the check's reasons) and written (`teardown: <path>`, the recorded resource alone); the whole flow on the synthetic clouds. `teardown: ` joins the leak test's path shapes; the leak test runs over every subcommand. Recorded failing: 17 failed (16 of these, and T012's `check` with no take), 96 passed |
| T063 | 2026-12-12: `scripts/account_inventory/compare.py`: `current`, `how_many` and `accept` (reading AF). `accept` refuses, exit 6, an unsettled take, a take that is not the latest, and any resource unclassified or unconfirmed, saying how many; then writes `classified/<take-id>/classes.jsonl` and the two files as they stand, the history line (`replaces`: the earlier take or none), and `current` last; the take that already is the classified inventory writes nothing. T060's cases pass, 17 in the file |
| T064 | 2026-12-12: `scripts/account_inventory/classify.py`: `Classified`, `read_classified`, and `apply_rules(..., classified=)`. Beside the classified inventory, by `compare_resources`' six fields: an unchanged resource carries its frozen row (`carried_from`), a `place` coming first; a changed one whose rules give a settled class is held `unconfirmed` (the class proposed) until a `confirm` of the latest take names it, or D6's line covers it (were and stay "not this configuration's"); D6's count checked after the run, a wrong one exit 9; unused `confirm` entries stale. A part follows a held parent under rule 6. `to-decide.yaml` gains the `confirm` entries and D6's line (reading AF). T061's cases pass |
| T065 | 2026-12-12: `scripts/account_inventory/cli.py`: `accept`, `check` and `teardown-list` built (no subcommand is left unbuilt, and the stub is gone); step 10 of `take` and `classify` now applies the rules beside the classified inventory, writes `comparison.json` and prints `comparison: <path>`; the seven lines of the classified take come from its frozen classification (reading AF). `check` judges from what is on disk alone; `teardown-list` writes `teardown/teardown-<take-id>.json`. T062's cases pass |
| T066 | 2026-12-12, synthetic data only, no cloud account called. `just scripts/test`: lint clean, 0 type errors, 660 passed, 0 failed, 0 skipped, `catalogue: matches` (a first run found 3 type errors in a T061 case, mended by asserting the classified inventory was read). `just scripts/full-test`: passed, `catalogue verify` against the pinned public sources `catalogue: matches`. `just test` at the root: exit 0 (validate and public-safe, 354 files: public-safe reads the tracked files, and Phases 2 to 5 are not committed yet, so their files were not among them). From the whole-flow case: the re-take's own `comparison.json`, written by `take` in one command, named the added, the removed and the changed volume (`differences: 3`); `accept` was refused with `N unclassified, 1 unconfirmed` while the made volume was unplaced and the changed one unconfirmed, and the unchanged ones came over with `carried_from`; after the decisions, `classify` and `accept`, `check` exited 0 with `check: passed` (SC-005). The leak test passed for all eight subcommands (FR-012): `take`, `proof` and `compare` over the synthetic clouds, `classify`, `compare`, `accept`, `check` and `teardown-list` over a synthetic take holding the marker strings, and `catalogue verify --offline`, whose streams `scripts/tests/test_catalogue.py` holds to their exact fixed lines |
| T067 | 2026-12-12: `README.md`. Its first sentence now says the repository is a configuration, not a program, with one exception: a command of its own under `scripts/`, not the release's, never run in CI. "How it is driven": the parts are the release's byte for byte "all but the last row of the table, which is this repository's own"; the new last row, `scripts/`, names `scripts/inventory`, specification 002 and `scripts/Justfile`'s targets, and says it runs only on the operator's local machine and never in CI or by the release's `Justfile`. A new subsection, "The account inventory (`scripts/`)", says how a take is made and kept (read only; the five classes and the line of evidence; `_private/account-inventory/`, never committed; only the seven count lines in a public record; the quickstart linked), with four commands, and "This page says how the inventory is taken, never what one found" (FR-008). `just test` at the root: exit 0 |
| T068 | 2026-12-12: `README.md`, the three places: the `.gitignore` row (`_private/`: the private mirror, and the account inventory beside it); "What a run writes here" (its last sentence, and a paragraph after it: `just mirror-clean` removes all of `_private/`, the inventory with the mirror; the mirror is written again by the next run, the inventory is not; `decisions.yaml` and `shared.yaml` cannot be made again, so they are copied, with the pointer, to `settings.copy_to` outside every repository (D7), and copied back by hand; the recipe is the release's and unchanged); "Credentials, secrets and people" (`_private/` also holds the inventory, and `mirror-clean` removes both). The `Justfile` is not edited. `just test` at the root: exit 0 |
| T069 (owed elsewhere, not made here) | 2026-12-12. Row 4, owed in cs-image-system: its `docs/GLOSSARY.md` ("mirror": "`just mirror-clean` removes it") and `docs/OPERATIONS.md` (the recipes' table: "`mirror-clean` … remove `_private/`") are incomplete now that `_private/` holds the account inventory as well (and the system's own `_private/state-backups/` already made them so). The change owed: `mirror-clean` removes what the mirror wrote and leaves what else `_private/` holds, or the documents say what else it may hold; to be raised there as a reminder or a specification on the operator's word. Row 7, owed to specification 001's own plan: its edge case that shows emptiness on AWS by the mark is corrected there, after this specification (a re-take shows emptiness; a resource a record names is this configuration's with or without the mark). No file of another repository, and no file of specification 001, was changed |
| T070 | 2026-12-12, in the linked worktree, each run to a log in the session's scratch directory. `just scripts/full-test` (which runs `just scripts/test` first): lint `All checks passed!`, `0 errors, 0 warnings, 0 informations`, 660 passed, 0 failed, 0 skipped, `catalogue: matches` offline, then `./inventory catalogue verify` against the pinned public sources `catalogue: matches`, exit 0. `just test` at the root: exit 0. `git diff --stat develop -- Justfile .github CI_SETUP.md .githooks .gitignore tfmodules .csis-version` printed nothing (Principle VI). `git diff --stat develop -- cfg groups images instances storages generated meta-state` printed only `cfg/_config.yml | 6 ++++++`: the three `public_safe.allow` lines for the committed data files, made on the operator's word of 2026-12-12 ("allow the three data files"; Principles IV and VII). `git ls-files _private | wc -l` printed `0` (FR-008, SC-006). `git status --short` listed `README.md`, `cfg/_config.yml` (the allowance above) and files under `scripts/` and `specs/002-account-inventory/` alone. No task up to here called either cloud account |
| T071 (first run) | 2026-12-12: `/speckit-converge 002` by an independent reader (a fresh agent that had not written the code, read only, wrap-aware searches, over FR-001 to FR-018, SC-001 to SC-006, every acceptance scenario, D1 to D10, Principles I to X and readings A to AF) and a refuter (a second fresh agent that checked each finding against the code and the design, and ran two offline snippets on the real `AwsSender` with made-up keys and nothing sent). 13 found; 12 stood (R4 and R7 with changes, R4, R5 and R6 lowered); R13 (two AWS offering lists read as resources) refuted: `resources` is research R2's deliberate default and those items fall to rule 7. Appended Phase 7, T090 to T101: 1 CRITICAL (R1: botocore's endpoint discovery for five Timestream calls is refused by the guard and every real take would exit 70), 1 HIGH (R2: records joined to resources by bare name across kind and place), 1 MEDIUM, 9 LOW. Not met yet: the converge condition needs T090 to T101 done, and T070 run again since they change code |
| T097 | 2026-12-12: the operator's word, "keep format and lint": `scripts/Justfile` keeps `format` and `lint` beside `test-one`; reading N amended to say so. No code changed |
| T090 | 2026-12-12: `scripts/account_inventory/sender_aws.py`. A request botocore makes from inside a call, of the same service (endpoint discovery's `DescribeEndpoints` for the five Timestream calls), passes the guard only if the catalogue sends it (`timestream-query:DescribeEndpoints` and `timestream-write:DescribeEndpoints` are `send: yes`), on the `catalogue` list, and is written as its own `requests.jsonl` line; another service's request inside a call is refused. A `SendRefused` raised inside a call becomes that call's `CloudError` `NestedRequestRefused`, which the closed table reads as `unread` `unknown-answer`: never a fault. A request that was not sent writes no line (`before-send` marks it sent; `after-call-error` writes only what was sent). S3's redirect `HeadBucket`, looked at the same way: it is no catalogue entry, so a redirect inside an S3 call is refused unsent and becomes that call's unread outcome. Two cases in `scripts/tests/test_sender_aws.py` on a real botocore client with discovery left on, answered at `before-send` so that nothing leaves the machine: discovery passes with both lines; with `DescribeEndpoints` shut, the call's outcome is unread and nothing is written |
| T091 | 2026-12-12: `scripts/account_inventory/records.py`, reading AG (an in-code table, as reading X's): a record or a declaration names a resource only in its own place, and then only as research R7 allows: an ARN or a self link names the resource whose identifier it is; a value of a form `_LISTED_BY` knows names only that call's kind; any other value names only a resource of a kind its field can name (meta-state by file and field, a state file's resource by its Terraform type, a declaration by file and field; storages name volumes, file systems, buckets, disks and Filestore instances), by identifier, the identifier's last part or name. A field with no line names nothing by a bare value (a bootstrap value such as a region or a profile no longer names anything). `records.link` uses it; every declaration and foundation line now carries its `place` and `calls`, and `classify.declared` and `_foundation` use the same test. Cases: in `scripts/tests/test_records.py`, a role and a Google disk named like the storage, and a volume and a Google instance carrying the recorded instance's identifier as a name, stay unmatched, and the recorded instance, of a listed kind, is reported `recorded-not-found`; a volume of the storage's kind and place named like it is still joined; each declaration's place and calls; in `scripts/tests/test_classify.py`, a declared subnet's identifier as a volume's name, and an AWS role's name on a Google service account, are not "shared, kept". The tests' declaration helpers give each line its place and calls |
| T092 | 2026-12-12: `places.gcp_regions` hands back the answer that was not a success; when the project's regions or zones cannot be read, `sweep.gcp_places_unread` writes every regional and zonal Google call `unread` at `-` (Google's word for every location), by its own reason when it is not sent (would-bill, not proven), else by the reason the closed table gives that answer when it is an unread one, else `unknown-answer`. Nothing is sent at `-`. Cases: `scripts/tests/test_sweep.py` (access refused, would-bill kept, a global call still made, the unread lines; an answer with no unread reason is `unknown-answer`), `scripts/tests/test_places.py` (the answer handed back), and `scripts/tests/test_cli.py` (a take whose regions answer 403: the regional call is unread `access-refused`, counted in `unread: N`, and the limit is named) |
| T093 | 2026-12-12: `records.recheck`: an expired-session answer (the closed table's `held`) is waited for as the sweep waits, through the new `sweep.wait_for_session` (which the sweep's own wait now uses), and the request is made again on a fresh sender; the wait running out ends the take `session lost`. Only a changed entity tag or an object that is gone (`NoSuchKey`, `NotFound`, 404) counts as `records moved`; any other answer leaves that file's `etag_end` empty and adds a line to the take's limits. Three cases in `scripts/tests/test_records.py` |
| T094 | 2026-12-12: `outcomes.region_status` gives `changing` when `account:ListRegions` and `ec2:DescribeRegions` disagree (reading K); a region only one of them lists is read by that one. `scripts/tests/test_sweep.py`'s case (`DISABLED`, `opted-in`) now expects `changing`, with the opposite pair added |
| T095 | 2026-12-12: `classify.to_decide`: a state file left unread as `would-bill` gets no `unread` entry by `resource:`; `to-decide.yaml` offers instead one `allow` entry for `state-files`, with the state files it would read beside it as comments. A case in `scripts/tests/test_classify.py` copies the entry as written, gives it its why, and `decisions.yaml` reads |
| T096 | 2026-12-12: `scripts/account_inventory/cli.py`: `progress: NN% HH:MM:SS` on standard error during `take`, only when standard error is a terminal: each place an equal share, the sweep telling each call it ends (`Sweep(progress=)`), a line when the whole percentage moves, the time since the take began. Cases: `scripts/tests/test_sweep.py` (the sweep tells `(done, of)`), `scripts/tests/test_cli.py` (on a terminal the lines match the contract's shape and never go back; piped, none). The leak test still asserts no `progress:` line, standard error not being a terminal there |
| T098 | 2026-12-12: `Sweep.run`: on an interrupt (or any exception) while the groups run, a stop flag is set, the queued groups are cancelled (`shutdown(cancel_futures=True)`), and a running group stops before its next call; then the interrupt goes on to `take`, which writes `interrupted`. A call already being made ends its own pages. A case in `scripts/tests/test_sweep.py`: one worker, six groups, Ctrl-C in the first: one call made, nothing after |
| T099 | 2026-12-12: `AwsSender.call`: a botocore error while the client is made (`ProfileNotFound` for a `settings.aws_profile` that names no profile) is a `CloudError`, so the probe refuses `no session: aws`, exit 7. A case in `scripts/tests/test_sender_aws.py` with the machine's AWS config out of reach |
| T101 | 2026-12-12: `README.md`: every AWS request passes an allow-list of list, describe and get operations, the state files' reads and the sign-in checks, or, for `scripts/inventory proof` alone, the audit record's event lookup (`cloudtrail:LookupEvents`) |
| T070 (second run) | 2026-12-12, after T090 to T101, in the linked worktree, each run to a log in the session's scratch directory. `just scripts/test`: lint `All checks passed!`, `0 errors, 0 warnings, 0 informations`, 676 passed, 0 failed, 0 skipped, `catalogue: matches`. `just scripts/full-test`: the same, then `./inventory catalogue verify` against the pinned public sources `catalogue: matches`, exit 0. `just test` at the root: exit 0, `public-safe: 354 files … hold nothing that must not be public`. The scan reads tracked files and untracked files that are not ignored (`git ls-files -co --exclude-standard`): the 354 are 275 tracked and 79 untracked, `scripts/account_inventory/data/`'s 11 files among them; T066's note that the uncommitted files were not among them was mistaken. `git diff --stat develop -- Justfile .github CI_SETUP.md .githooks .gitignore tfmodules .csis-version` printed nothing (Principle VI). `git diff --stat develop -- cfg groups images instances storages generated meta-state` printed only `cfg/_config.yml | 6 ++++++`, the allowance made on the operator's word (Principles IV and VII). `git ls-files _private | wc -l` printed `0` (FR-008, SC-006). `git status --short` listed `README.md`, `cfg/_config.yml` and files under `scripts/` and `specs/002-account-inventory/` alone. No task up to here called either cloud account |
| T100 | 2026-12-12: T024 and T049 closed from T066's and T070's runs, as T059 was; each record gains its last cell. T024: the catalogues were built at its record; `just scripts/test` has passed whole since T066 (660, then 676 at T070's second run, 0 failed, 0 skipped), `just scripts/full-test` passed with `catalogue: matches` against the public reference, and `just test` at the root passed over `scripts/account_inventory/data/` (T070's second run). T049: `just scripts/test` passed whole and `just test` at the root passed; its SC-001, SC-003 and SC-004 cases are those its record names, all passing. Both ticked |
| T071 (condition met) | 2026-12-12: every task its first run appended, T090 to T101, is done and recorded; they changed code, so T070 was run again and recorded (its second run). The condition T071 names, "Appended tasks all done is the condition met", is met. Ticked |
| T072 | 2026-12-12: `spec.md`'s status line: in progress, 85 of 101 tasks, the converge run and what remains. `specs/README.md` row 002: State `in progress (85 of 101 tasks) 2026-12-12`, linked to its history entry; Tasks 101; Converged ❌ (the run appended tasks); Last converge check 2026-12-12; the history entry gains the implementation and the converge run with what it appended. Counts of tasks only, nothing of an inventory. `just test` at the root: exit 0 (validate, and public-safe over 354 files) |
| T073 | 2026-12-12: the operator's word, "commit the 002 branch": `30724f1` on `feature/002-inventory`, 87 files (Phases 2 to 6, Phase 7, `README.md`, `cfg/_config.yml`'s allowances, the records), the pre-commit public-safe gate passed over every staged file, not bypassed; nothing under `.specify/` or `.claude/` had changed; the message carries nothing of an inventory. This record is its own commit (`cd4be10`). Pushed to `origin` 2026-12-13 on the operator's word, "push the 002 branch", with this line |
| T074 | 2026-12-13: the operator's word, "move 002 to the main" (the task's "move 002 to the main checkout"). Both checkouts read first (`git reflog -5 --date=iso`, `git status --short`): clean, nothing but this work. `git fetch`; in the main checkout on `develop`, `git merge --ff-only origin/main`: `Already up to date` (`origin/main` is 0 commits beyond `develop`, which is 48 beyond it); in the worktree on `feature/002-inventory`, `git merge develop`: `Already up to date`. Nothing pushed. The worktree detached at `a6bfc4d` (not removed); the main checkout switched to `feature/002-inventory`, up to date with `origin/feature/002-inventory`. Box 1 (v2): `.git`; nothing changed; `feature/002-inventory`; its last line printed 12 files of `meta-state/` (557 insertions, 276 deletions): `origin/main` last moved 2026-11-16 and is an ancestor of the branch, and the difference is `develop`'s own records since (the runs of 2026-11-20, release evidence to 0.1.23.dev1, dry runs to 2026-12-11). Stopped and asked; the operator's word, "walk 002 on the branch's records" (reading AH). `develop` stands at `42207e1`, the branch at `a6bfc4d` before this record |
| The walk's bound (the operator's word) | 2026-12-13: "we cannot delete or change any resources, especially in AWS or Okta, for this process". As built, 002 holds to it: every AWS request passes one of four allow-lists (the catalogue's list, describe and get calls; the state files' reads; the sign-in checks; `proof`'s `cloudtrail:LookupEvents`) and anything else is refused before it is sent; every Google request is a GET; Okta is not a place and is never called (a state file's Okta resources are skipped, only the AWS and Google providers' kept); `teardown-list` writes a file under `_private/` and deletes nothing. The walk's other commands read: `just state-query --strict` (reality against the records, read-only), `just preflight` (the sessions, from the caches). Nothing in the walk pushes `main`, whose push is what starts CI's `perform` job |
| T102 | 2026-12-14, found in the walk (T075, box 9): the first take ended in a fault, exit 70, with nothing printed; a diagnostic wrapper (type names and frames only, in the session's scratch directory) showed `account:ListRegions` refused with `AccessDeniedException` by the AWS sign-in the take uses, raised from `places.read_regions` through `_read_where`. The operator's word, "apply both". `places.read_regions` reads each reading on its own: a refused one is handed back and the regions are read by the other (`outcomes.region_status` already reads a region by the one reading it has, T094), its `status_source` naming the refusal; both refused gives None. `cli._read_where` writes one limit for each refused reading (`<call> could not be read for <place>: <code>; …`) and, when both are refused, hands the refusal's answer to `sweep.places_unread` (renamed from `gcp_places_unread`, now for either cloud), so every regional call is unread at `-` by the closed table's reason and the global calls are still made. contracts/cli.md's step 5 says so. Tests: `test_places.py` (each reading refused, both refused), `test_cli.py` (a take with `account:ListRegions` refused settles with its limit; a take with both refused settles with the regional calls unread at `-`, `access-refused`). Nothing was changed in either place: both takes only read |
| T103 | 2026-12-14: the operator's word, "add a fault line", then "apply both". `cli.main`: a fault prints `fault: <type> (caused by <type>); exit 70`, then one line for each of the script's own frames, deepest first (`  <file>:<line> in <function>`); class names and the script's own code only, never a message, argument or value, so FR-012 and the contract's "no line built from a resource" hold. `cli.refuse` off the closed list prints `fault: a refusal off the closed list; exit 70`, the sentence still unprinted. contracts/cli.md: the three shapes in the standard-error table and the exit-70 row. Tests: `test_cli.py`'s fault case (the type, the frames, no message, no test frame) and off-list case; the leak shapes gain the three. Gate for T102 and T103: `just scripts/test` 679 passed, 0 errors, `catalogue: matches`; `just scripts/full-test` passed; `just test` at the root passed (354 files) |
| T104 | 2026-12-14, found in the walk (T075, box 9's second take): after its last call the take ran on for more than half an hour at one core, with no connection open; a native sample of the process showed a set built from a dict and freed, over and over. `classify._classify_all` handed `set(by_key)`, a copy of every key of the take, to `_parents` for each resource no record or decision places, so step ten grew with the square of the take's resources (the synthetic takes are too small to show it). The operator's word, "fix the classify slowdown". `_parents` now takes the keys as a `Collection` and is handed `by_key` itself. Test: `test_classify.py`, the keys handed to `_parents` are one object for every resource. `just scripts/test` 680 passed, 0 errors, `catalogue: matches`. The take finished on its own before the fix (settled); the fix shortens every later `classify` and step ten |
| T105 | 2026-12-14, found in the walk (T075, box 10): `proof` failed, "a write in the audit record": some of the take's CloudTrail events were not marked read-only (FR-012: their counts are not public), each a List, Get or Describe the Service Authorization Reference rates `List` or `Read`. One of them, `iot:DescribeEndpoint` (sent once in each region where the service answers), is not a reading alone: its API reference says it "returns or creates" the account's endpoint, the first call creating it. **Against the operator's bound** ("we cannot delete or change any resources"): where the account had no IoT endpoint in a region, take `20261214T112627Z` created one; whether any was created is not known (CloudTrail's 90 days of history would show earlier calls). An IoT endpoint is an address of the account, not billed, never grows (later calls return the same one), and AWS has no call that deletes it: it cannot be undone. The two earlier takes ended before the sweep and sent it nowhere. The operator's word, "exclude DescribeEndpoint": a line in `data/not-a-listing.yaml` with its reason; `catalogue build` changed only that entry (`send: excluded`). A scan of the pinned botocore's text for every call still sent found no other "or creates" or "the first time … is called" (`iam:GetLoginProfile` matched a looser search and only reads). Test: `test_catalogue.py`, the committed catalogue excludes `iot:DescribeEndpoint` and sends no call whose text says it creates. `just scripts/full-test` passed: 681 passed, 0 errors, `catalogue: matches` offline and against the reference. The other events, CloudTrail's own labels on reads, are the next decision (the proof's rule) |
| T106 | 2026-12-14: the operator's word, "proof option A". `proof.read_audit`: an event CloudTrail does not mark read-only (or does not mark at all) passes only when its `(EventSource, EventName)` is a line of the reviewed table `scripts/account_inventory/data/cloudtrail-labels.yaml`; it is named in `proof.json` under `labelled`, and every event judged names its source. `proof.read_labels` reads the table: each line `event_source`, `event`, `why`, `source`, `read_on` and nothing else, its pair once; a table that breaks this is a fault. The table starts empty: its lines are T107's, from the sources the next proof names. research.md R13 (proof 3) and contracts/cli.md `proof` step 2 say so. Tests: `test_proof.py`, a labelled event passes and is named; the same name from another source, and an event with no `ReadOnly`, fail; the committed table reads and never names `iot:DescribeEndpoint`; three broken tables are faults. `just scripts/test` 683 passed, 0 errors, `catalogue: matches`. The proof re-run on take `20261214T112627Z` after T105 fails at step 1, "a request outside its allow-list": that take sent `iot:DescribeEndpoint`, which the catalogue now leaves out, so it never reaches the audit record; that is the proof judging rightly, and SC-004's proof falls to a take made with the corrected catalogue (box 9 again, which the same-twice test needs in any case) |
| T107 | 2026-12-14: a new take, `20261214T134624Z` (box 9 again, settled; its classification no longer slow, T104), made with `iot:DescribeEndpoint` left out. Its proof passed step 1 and failed step 2 on CloudTrail's labels, now with each event's source: 20 pairs in 10 services (ram, both License Manager subscription services, amplifybackend, sagemaker, iot, securityagent, appflow, chime-sdk-voice, migrationhub-strategy), no `DescribeEndpoint`. A line of `scripts/account_inventory/data/cloudtrail-labels.yaml` for each: each an operation of the committed catalogue sent (`send: yes`), rated List or Read by the Service Authorization Reference, whose botocore text describes a reading; the five least expected (IoT `ListDomainConfigurations`, SageMaker `ListMlflowApps`, AppFlow `ListConnectors`, RAM's two) read again on their live API reference pages, none naming a side effect. Asked whether more should go, the operator kept all 20: "accept the table". Test: `test_proof.py`, each line is an operation the committed catalogue sends, rated List or Read. `just scripts/test` 683 passed, 0 errors, `catalogue: matches`. The two RAM lines cite RAM's own API reference pages: the `goto/WebAPI` form of `ListReplacePermissionAssociationsWork`'s address tripped `public-safe`'s high-entropy check, and the root `just test` then passed (355 files). Box 10 on the new take: `proof: passed` |
| T108 | 2026-12-14, found in the walk (T075, boxes 12 and 13): a second take, `20261214T154824Z`, settled with the same seven counts; compared with `20261214T134624Z` it gave differences above 0, every one a resource "not this configuration's" (their number is left out: with that, it would count that class, FR-012) (none recorded, foundation or shared moved). Most are other work in the shared account: instances, volumes and network interfaces that came and went, volumes moved between instances, one classic load balancer replaced. Six calls listed as resources answers that follow those or change on every take: `ec2:DescribeTags`, `resource-explorer-2:ListResources`, `ec2:DescribeInstanceImageMetadata`, `ec2:DescribeInstanceTopology`, `config:GetComplianceSummaryByResourceType`, `autoscaling:DescribeAutoScalingInstances` (research R2: a call whose answers differ with nothing of ours changed is reviewed). `emr:GetSystemTablesConfiguration` (three regions answered in one take alone) is left as it is, to be watched. The operator's word, "add the six views": six `view` lines in `data/aws-overrides.yaml`, each with `lists_what`, its reason and the operation's page; `catalogue build` changed those six entries alone. Test: `test_catalogue.py`, the six are views with `lists_what`. `just scripts/full-test`: the tests passed (684, 0 errors, `catalogue: matches` offline); its online check first ended in a fault, `URLError (caused by TimeoutError)` fetching AWS's public reference (environmental, the network), then matched when run again, and a second `just scripts/full-test` passed whole; the root `just test` passed (355 files). The same-twice test is owed again: two takes made with this catalogue, then box 13 |
| T109 | 2026-12-14, found in the walk (T075, box 13 on takes `20261214T180638Z` and `20261214T184001Z`, both made with T108's catalogue): the differences, every one a resource "not this configuration's" (their number left out, FR-012), were of two sorts: additions alone in one region (instances, volumes, network interfaces: other work in the shared account starting machines between the takes), and swaps, as many removed as added, of VPC endpoint services and one classic load balancer, every one keyed `digest:`. An item with no ARN, no `identity` and no member the rule knows (`<Thing>Id`, `<Thing>Name`, `Id`, `Name`) is keyed by a digest of the whole item (`sender_aws.identifier_of`), so its key moves whenever any field moves (research R9 keeps such a field a move, never a difference). A count of the kinds the second take keyed so found 54. The operator's word, "accept the T109 table": 53 lines in `data/aws-overrides.yaml`, each with its reason and the operation's page, each checked against the operation's text in the pinned botocore: `identity` for 30 (the account's resources, such as CloudFormation stacks, backup vaults and plans, certificates, DHCP option sets, placement groups, transit gateway attachments, classic load balancers; and its settings, such as account attributes and ID formats); `offerings` for 11 (VPC endpoint services, Security Hub's control definitions, orderable replication instances, foundation models and others AWS makes available); `history` for 3; `scoped` for 3 (the two Bedrock ones with an `identity` too); `view` for 7, each with `lists_what`. Against the table as offered, the text changed four: `invoicing:ListProcurementPortals` and `inspector2:ListAccountPermissions` are offerings, `autoscaling:DescribeTags` is a view (`tags` is the tagging API's alone), `cloudtrail:ListPublicKeys` is a history. Two stay keyed by a digest, their identifier inside a member: `xray:GetSamplingRules` (`RuleARN` in `SamplingRule`) and `codepipeline:ListActionTypes` (its `id` a structure). `catalogue build` changed those 53 entries alone. Test: `test_catalogue.py`, for each of the 54 an item built from the call's own output shape gets a member's value as its identifier, never a digest, unless its kind lists no resources or it is one of the two. `just scripts/test` 685 passed, 0 errors, `catalogue: matches`; the root `just test` passed (355 files). The same-twice test is owed again: two takes made with this catalogue, then box 13 |
| T110 | 2026-12-14, found in the walk (T075, boxes 12 and 13 with T109's catalogue): take `20261214T200544Z` settled; the next, `20261214T203800Z`, ended unsettled after three minutes (`the workflow could not be read`: GitHub could not be asked at its end); the one after, `20261214T204843Z`, settled, but in its first twelve minutes many calls, in every region, failed at their first attempt with neither the endpoint nor the region's control name resolving (unread, `unknown-answer`, nothing said by the cloud): this machine's network was lost, and its comparison counted what those calls did not see as removed. A third, `20261214T213448Z`, settled, with 5 fewer unread than the first. Compared with the first it gave differences, every one a resource "not this configuration's" (their number left out, FR-012), and no swap of a key made from a digest (T109 held): other work in one region (machines, network interfaces and volumes gone, volumes moved between instances); AWS-managed prefix lists AWS added in one region; two calls unread in the first take (`ValidationException`, `QueryTimeoutException`) and read in the third; and `bedrock:ListTrustedAccessPrograms`, one item more in every region, AWS having added a program: its text lists "programs visible to your account", which providers offer (research R2). `proof` on the third take: passed (the three calls T109 scoped among its requests). The operator's word, "T110, then retake": an `offerings` line in `data/aws-overrides.yaml` with its reason and page; `catalogue build` changed that entry alone. Test: `test_catalogue.py`, the call is offerings. `just scripts/test` 686 passed, 0 errors, `catalogue: matches`. Then three takes with this catalogue, all settled with the same seven counts but for one unread: `20261214T235908Z`, `20261215T003125Z` and, about ten hours later, `20261215T105919Z` (the operator's word, "take a third"). Box 13 on the second against the first, and on the third against the second: differences above 0 each time (their number left out, FR-012), every one a resource "not this configuration's" in one region, of a few EC2 kinds (instances, network interfaces, volumes gone, come or moved between instances): other work in the shared account; no key made from a digest, no offering, no view among them; nothing recorded, foundation or shared moved; the calls that answered otherwise between takes (time-outs, throttling, refusals, one each) moved no resource. The operator's word, "SC-001 met": SC-001 is met on these three takes, the differences being other work's changes, not the take's |
| T111 | 2026-12-15, found in the walk (T075, the take `20261214T204843Z` of T110's record): a loss of this machine's network inside a take made every call it met unread, `unknown-answer`, with nothing said by the cloud (research R5 matched an unreached endpoint only while the region's control name resolved: "otherwise the network itself is in question, and no line holds that"), and the take settled, its comparison counting what those calls did not see as removed. Offered: wait as for a session; end the take unsettled at once; leave it. The operator's word, "network option A but wait for up to 60 minutes". `sweep.Sweep`: a call whose endpoint is not reached at all (`EndpointConnectionError` for AWS, `ConnectionError` for Google) while the control name is not reached either (a connection to port 443 of `sts.<region>.amazonaws.com`, us-east-1's for what belongs to no region, or of `www.googleapis.com`, closed at once, nothing sent on it) is held: the sweep waits, the control name tried once a minute (`waiting for the network: <cloud>, MM of MM minutes`), one worker waiting for all, and sends the call again; past `network_wait` minutes the take stops, unsettled, `network lost`. `take --network-wait MINUTES`, default 60; `take.json` gains `network_pauses`. contracts/cli.md, data-model.md ("Take") and research.md R5 say so. Tests: `test_sweep.py`, a lost network waited for and the call answered after, the wait running out (`network lost`, nothing unread for it), an unreached endpoint with the network up judged as before, the control names of a global call and a Google call; `test_cli.py`'s shapes gain the new line and reason. Not covered: a loss met in the regions' reading (step 5) or the state files' re-check (step 8), which read few calls. Met in the walk the same day: the take `20261215T160258Z` lost the network for a minute inside its sweep, waited (`waiting for the network: aws, 01 of 60 minutes`; one entry in `network_pauses`), went on, and ended settled |
| T112 | 2026-12-15, found in the walk (T075, box 14, the decision step): every settled take of the walk left nearly all of Google Cloud unread, `access-refused`. Two causes. The application-default sign-in of the operator's local machine is one that acts as a service account, which can read almost nothing of the project (`generated/bootstrap/README.md` already tells the operator to set that sign-in aside for an apply, with `GOOGLE_OAUTH_ACCESS_TOKEN`); and, being a sign-in that takes its scopes from the asker, it was held to the scope `sender_gcp.AuthTransport` asks for, `cloud-platform.read-only`, which 61 of the catalogue's 913 Google calls accept. Offered: read with the operator's own token; widen the scope alone; leave Google Cloud unread. The operator's word, "read Google as me". `sender_gcp.AuthTransport`: when the environment has `GOOGLE_OAUTH_ACCESS_TOKEN` the sign-in is that access token (the operator's own, `gcloud auth print-access-token`) and the default sign-in is not read; without the variable, the application-default sign-in as before, its scope left as it was; the variable set and blank is `CloudError("NoToken")`, so the take's step 2 refuses `no session: gcp` (exit 7) and never reads with the other sign-in in its place. The token is used as it stands: `google-auth` has nothing to renew it with, no request goes to Google's sign-in service, and a token Google stops taking is the `RefreshError` of an ended sign-in (waited for, then `session lost`). `AuthTransport.sign_in` and `GcpSender.sign_in` name which sign-in it is, and `places.probe_gcp` answers with it (`the token in GOOGLE_OAUTH_ACCESS_TOKEN that reads <place>`), which is what `take.json` keeps as `signed_in_as`: never the token, never whose it is. contracts/cli.md ("Which sign-in"), data-model.md ("Place"), research.md R3 and the quickstart ("Your sign-ins", the preflight note, boxes 9 and 12 and the re-take's box 1, each now `v2`, making the token) say so. Tests, with every send of the `requests` library replaced by a fake that records it: `test_sender_gcp.py`, the token as the sign-in and the default sign-in not read, the request a GET carrying it; a 401 answered `RefreshError` with one GET sent and nothing else; a blank variable `NoToken` with nothing sent; no variable, the default sign-in asked for its scope; no sign-in at all; the sender naming its transport's sign-in; `test_places.py`, the probe's answer with and without a named sign-in; `test_cli.py` clears the variable. What it does not change: the token is the operator's own account's, so no identity, role or key is made for the inventory, but unlike the AWS sign-in (decision D5) it is not limited to reading; on Google Cloud the take's read-only rests on the sender, which sends GET and nothing else, and on the take's own `requests.jsonl`, as research R3 and R13 already said (the proof has no audit-record step for Google Cloud). Not covered: the scope asked of the application-default sign-in, left as it was; a token that ends inside a take is waited for the whole of `--session-wait` although it cannot come back. Verified: `just scripts/test` (lint, the type-check with 0 errors, 700 tests) and `just test`, both passing. Met in the walk the same day: the take `20261215T172556Z`, made with the token as the new box 12 makes it, passed step 2 (`signed_in_as` names the token), read the project's regions, and ended settled; every Google request in its `requests.jsonl` is a GET on the list `get`; Compute Engine, Cloud Storage and IAM answered, and the bucket, the disk and the image the records name were found. Reading the project for the first time showed two more faults, both put to the operator and neither mended here. A service that is not enabled answers `SERVICE_DISABLED` naming this project by its id, where `outcomes._consumer` knows the project only by its number, so every call of such a service is filed `quota-project` (unread) and not `service-not-enabled`. And a call sent with the location wildcard `-` to an API that has only the location `global` is answered `HTTP 400` and filed `unknown-answer`; `iam.projects.locations.workloadIdentityPools.list` is one, and answers when asked for `global` |
| T113 | 2026-12-15, found in the walk (T075, box 14; the take `20261215T172556Z` of T112's record, the first to read the project): every call of a Google service that is not enabled was filed `quota-project`, unread, where the closed table gives `service-not-enabled`, answered and empty. The cause, read by asking three such services again, each with one GET: asked with the project's id as the quota project (`x-goog-user-project`, research R3), Google answers `SERVICE_DISABLED` with `metadata.consumer` `projects/<project id>` and a sentence that names the id, and `outcomes._consumer` compared the consumer with the project's number alone, so an answer about this project was read as an answer about another. Put to the operator with T114's fault; the operator's word, "fix both Google faults, then retake". `outcomes._consumer` takes the project's number and its id and answers `this-project` for either, `another` for any other; `_IN_PROJECT` reads an id as well as a number from Google's documented sentence, for an answer that carries no `metadata.consumer`; `Table.judge` and `_features` take `project_id`; `Sweep` keeps it and gives it at both of its judgings; `cli` takes it from the place's name, the project id `bootstrap.yaml` declares. `data/outcomes.yaml` keeps its two rows as they were (its note on `consumer` now says number or id). contracts/catalogue.md (the rows `service-not-enabled` and `quota-project`), data-model.md (`number`) and research.md R3 and R5 say so. Tests: `test_outcomes.py`, a `SERVICE_DISABLED` naming this project by its id is `service-not-enabled`, by its number still is, another project's id is `quota-project`, and so is this project's id to a judge that was not told the id; the documented sentence with this project's id, its number, another id and another number; `test_sweep.py`, a service that is not enabled and names the project by its id; `test_cli.py`, a whole take with such a service files its call `answered-empty`, `service-not-enabled`, with no unread line. What it does not change: a consumer that is neither this project's number nor its id is `quota-project`, unread, as before. Verified with T114: `just scripts/test` (lint, the type-check with 0 errors, 719 tests, the catalogue offline), `just scripts/full-test` (the same, and `catalogue verify` against AWS's public reference: `catalogue: matches`) and `just test`, all passing. Met in the walk the same day: the take `20261215T183136Z`, made with the token, ended settled; it files no call `quota-project`, and every call of a service that is not enabled is `service-not-enabled`, answered and empty, so none of them waits for a decision |
| T114 | 2026-12-15, found in the walk (T075, box 14; the same take): a Google call that takes a location is sent once, with the location wildcard `-` (research R3), and some APIs refuse the wildcard. Each Google call the take filed `unknown-answer` with `HTTP 400` was asked again, with `-` and with `global`, each time with one GET: five answered `INVALID_ARGUMENT` for `-` and answered for `global`, the one location their APIs have: `iam.projects.locations.workloadIdentityPools.list`, `iam.projects.locations.oauthClients.list`, `logging.projects.locations.logScopes.list`, `dataplex.projects.locations.dataDomains.list` and `networkmanagement.projects.locations.networkMonitoringProviders.list`. The first lists a kind this configuration uses (`bootstrap.yaml` names the pool its CI signs in through), so the take could not see a resource the configuration depends on, and a counted line for `unknown-answer` would have accepted that without naming it. The operator's word, "fix both Google faults, then retake". `catalogue.py`: an overrides line may carry `location` (`OVERRIDE_KEYS`, `Override.location`), one location's name and never `-`, on a Google call alone; `derive_gcp` refuses it on a call whose scope is not `location` and writes it to the entry. `sweep.gcp_tasks` sends a location call to its entry's `location` when it has one, else with `-` as before; either way it is one pair, at `global`. `gcp-overrides.yaml`: its header says what a `location` line is, and five lines, each with its `why` (what the API answered both ways), its `source` and its `read_on`. `scripts/inventory catalogue build` ran: in `gcp-catalogue.json` those five entries gained `location` (and the line's `why`) and no other entry moved. The build also read AWS's public reference again, which had moved since T110's build: `aws:endusermessaging:ListAgreementAcceptances` and `aws:endusermessaging:ListAgreements`, until then `not-proven` ("the Service Authorization Reference has no action for it"), now map to `end-user-messaging:ListAgreementAcceptances` and `end-user-messaging:ListAgreements`, access level List, so `aws-catalogue.json` gives them `send: yes` and the next take sends them, in each region. Read before keeping that: no other entry of the file differs from T110's (compared entry by entry); botocore's own text for both is a paged list with no required input; `would-bill.yaml` has the service among those not priced by the request; and the committed file has to match the reference for `catalogue verify` (`just scripts/full-test`) to pass. contracts/catalogue.md (the entry's `location`, the overrides' key and its rule) and research.md R3 ("Where the wildcard is refused") say so. Tests: `test_catalogue.py`, a `location` line gives its entry the location and no other entry one; it is refused on a global call, on a regional call, for `-`, for an empty value, for a value that is not text, for one that is not one name, and on an AWS line; the committed catalogue has `location: "global"` on exactly those five calls, each `scope: location` and `send: yes`; `test_sweep.py`, a call with a location is sent there and one without is sent with `-`, both the pair at `global`; `test_sender_gcp.py`, the committed pools entry asks `.../locations/global/workloadIdentityPools` with one GET and gives the pool, its region `global`; `test_cli.py`, a whole take lists a pool that answers at `global` where `-` answers `HTTP 400`. Not covered: research R3's last step, a call listed once for each location of its service's `locations.list`, is not built, so a call whose API refuses the wildcard and has several locations is still unread, `unknown-answer`; and a `proof` of a take made with this catalogue may meet CloudTrail events of the two AWS calls that are not marked read-only, each then needing its line in `cloudtrail-labels.yaml` (T106). Verified with T113: `just scripts/test` (lint, the type-check with 0 errors, 719 tests, the catalogue offline), `just scripts/full-test` (the same, and `catalogue verify` against AWS's public reference: `catalogue: matches`) and `just test`, all passing. Met in the walk the same day: in the take `20261215T183136Z` each of the five calls answered at `global`; the pool `bootstrap.yaml` names was listed, and rule 3 placed it "shared, kept"; the two AWS calls were sent in every region that is on and refused there, `access-refused`, so they moved from one unread reason to another and listed nothing |
| T115 | 2026-12-16, the amendment's tests, written first and seen to fail against the code as it stood. `test_classify.py`: an unread call asks only when the table names it, and a call outside it is reported with `asks: false` and counted by its reason in `findings.json`; a `record-only` thing never asks, `recorded-not-found` and `state-file-unread` do; `to-decide.yaml` holds only what asks and no counted line; the committed table holds every call `records.py`'s three tables, `parents.yaml` and the tags call name, each an id of a committed catalogue, and a table that is empty, is not a list, lacks a reason, has a reason off its two words or names a call twice is a fault that names the file; the two counted forms do not read; a decision about a line that asks for nothing still reads and is not stale; a state file left unread because reading it would bill asks; a changed resource that was and stays "not this configuration's" is not held, and one that is this configuration's still is; what the bootstrap root's state file records as made is foundation with the need `the bootstrap root makes it`; an approval for teardown is refused, by its `ref`, for a resource with neither this configuration's mark nor a parent on the list, and accepted, with `made:` in its evidence, for one with the mark, for a part of a recorded resource, and for a part of an approved part, whatever the order of the entries; a part of a resource that is not on the list, and two approvals that lean only on each other, are refused; `not approved` is never refused; `settings.regions` reads as a list of names and is refused when empty, repeated, not a list or not a region's form. The 15 earlier tests that asserted the retired forms or the old counts failed, as expected, and were rewritten for the amended requirements |
| T116 | 2026-12-16. `test_urgent.py`: `mark` sets `asks` false for a finding on a resource settled as "not this configuration's" and true for one that is this configuration's, "shared, kept" or not yet classified; `counted` leaves out what does not ask and what has a decision; a finding with no `asks` (a file written before the amendment) asks. `test_teardown.py`: each row of the list carries the line of evidence its class was given on |
| T117 | 2026-12-16. `test_sweep.py`: a security group rule belongs to its group; written first with a bare group id as the group's identifier, which passed and proved nothing, since a real take's group identifier is its ARN while a rule names the group's id (see T122); written again with ARN identifiers and the same group id in two regions, so that a rule takes the group of its own region. `test_places.py`: the regions the runtimes of a place declare are read from `cfg/runtime-builders.yml`, by the place's account or project. `test_cli.py`: with `settings.regions` a whole take makes its regional and zonal calls in the listed regions alone and its global calls as ever; a place with none of its regions listed is read whole; `take.json` names the restriction and marks each region left out; no line of `calls.jsonl`, `unread.jsonl`, `empty-answers.jsonl` or `resources.jsonl` names a region left out; `regions: restricted` follows `urgent:` from `take`, `classify`, `check`, `compare` and `teardown-list`, and neither stream names a region; with no list a take reads every region and prints no such line; a restriction is not laid over a place whose regions could not be read, and the take says so in its limits; a name that is a region of no place, and a list that leaves out a declared region, are refused (exit 9) with the regions named, and no take's directory is made; `unread` on the seven lines counts only what asks, for a new classification and for one written before the amendment; a finding on another's resource is kept and not counted |
| T118 | 2026-12-16. `test_compare.py`: a restricted take beside an unrestricted one: the resources and the settings of the regions left out are neither added nor removed, whichever of the two is the newer; a resource a global call lists is still compared; `regions_not_compared` names the place, the region and which take left it out (`newer`, `older`, and `both`, named once); two unrestricted takes compare as before |
| T119 | 2026-12-16. `data/asking-calls.yaml`, the reviewed table: 29 calls, 22 for the reason `names` and 7 for `parts`, each with its comment. `classify.asking_calls()` reads it (cached; a bad table is a fault that names the file), `classify.asks()` judges one unread line, `_apply_unread` writes `asks` on each mark of `classes-<n>.jsonl`, `to_decide` and `awaits` take only what asks, `write_run` writes `reported_unread` into `findings.json`, and `cli._six` counts the asking marks without a decision (a mark with no `asks`, from an older file, asks). The take itself is unchanged: it still makes every call of the catalogue and writes every unread outcome |
| T120 | 2026-12-16. `classify.py`: `_unread` reads two forms and `_confirm` one; a counted line is a key the section does not know, so `decisions.yaml does not read: line N`. `_Carry.hold` returns a changed row unheld when it was and stays "not this configuration's"; a single `confirm` is still used first, so an entry written for such a resource is not stale. `Result.not_ours_count` and the counted lines of `to_decide` are gone |
| T121 | 2026-12-16. `urgent.mark(findings, classes)` and `urgent.counted`; `cli._step_ten` marks the findings with the classes of the same run before it writes `urgent.json`, prints `urgent: N` and offers entries. One effect is stated in research R15: `billing-no-owner` fires on a resource with no owner at all, which the rules nearly always settle as "not this configuration's", so that rule now mostly reports |
| T122 | 2026-12-16, two faults against the requirements as they stood. FR-016: `classify._base` gives "this configuration's foundation, kept", rule 1, with the need `the bootstrap root makes it`, to a resource whose record is the bootstrap root's own state file. FR-003: `data/parents.yaml` gains the line by which a security group rule names its group. The first form of it did not work on real data and its test did not show it (T117): a check in memory on the latest take, writing nothing, linked no rule, because the group's identifier is its ARN and a rule names the group's id. `parents.yaml` lines may now carry `named_by`, the field of the other kind's item that holds the value, and `sweep.assemble` matches the two within one place and one region; the same check then linked every rule of the take to its group. It changes what a take assembles, so it shows only in a take made after it |
| T123 | 2026-12-16; the operator: "We only control what we create." `classify._check_made`, run by `apply_rules` after every resource has its class and so by `take`, `classify` and `accept`: a `place` decision that puts a resource on the teardown list is refused, `a decision approves for teardown what nothing shows this configuration made: <ref>` (exit 9; the sentence is on `cli.py`'s closed list), unless the resource has a record in the sense `made`, this configuration's mark, or a parent that is on the list and is itself shown to have been made (searched until nothing more is shown). What showed it is added to the evidence after `made:`. `teardown.derive` gives each row its `evidence`. The system's older `csis_` tags without `csis_config` show nothing. On the latest take every approval already in the operator's decisions file passes the check |
| T124 | 2026-12-16; the operator: "By default, if no restrictions are provided, go ahead and read every region. But if I constrain the read, then only read the constrained whitelist of regions." `classify.Settings.regions` (a list of names, each once, at least one, each of a region's form); `places.declared_regions`; in `cli.py`, when the setting is there, the regions are read before the take's directory is made (step 3a) and `_restrict` lays the list over them: the two refusals (exit 9, on the closed list), each region left out marked `left_out` and its zones dropped, a place with none of its regions named read whole, a place whose regions could not be read left as it is with a limit that says so; `_sweep_place` makes regional and zonal tasks for the kept regions alone; `take.json` gains `restriction`; `regions: restricted` is printed after `urgent:` by every subcommand that prints the seven lines. No take was made with it: a take is the operator's to order, and the list is the operator's to choose |
| T125 | 2026-12-16. `compare.py`: `left_out(take)` and `not_read_by(take, calls)` say what a take did not read; `compare_resources` and `compare_settings` pass over what only one take holds when the other left its region out (for a zone, the zone's region) and made none of its calls at `global`; `compare_takes` reads both takes' calls and writes `regions_not_compared` |
| T126 | 2026-12-16. `contracts/files.md` (the settings, the two forms of an `unread` entry, the retired forms, the approval's evidence, `take.json`'s `restriction` and `left_out`, `classes-<n>.jsonl`'s `asks`, `to-decide.yaml`, `findings.json`, `urgent.json`, `comparison.json`, the teardown list's `evidence`); `contracts/cli.md` (what `unread` and `urgent` count, `regions: restricted`, the three new refusals and the one exception by which a refusal names regions, step 3a and "The regions a take reads", `classify`, `compare`, `accept`, `check`, `teardown-list`); `contracts/catalogue.md` (the table's entry and its row, which unread things ask, `named_by`); `data-model.md` (Region, Listing-call outcome, Resource, Class, Evidence, Decision and its settings, Take, Classified inventory, Comparison, Urgent finding); `research.md` (R4, R7, R9, a new R15, and point 10 of what the specification leaves open); `plan.md` (B1 and D6 marked retired, a section "The amendment of 2026-12-16" with the constitution check made again); `quickstart.md` (the decision of the regions, the take's check, the decision step, the re-take, the list); `checklists/requirements.md` validated again, 16 of 16. There is no `scripts/README.md`, so nothing there says otherwise. The private page was written again for the process as it now is; it is in `_private/` and is not committed. `specs/README.md` carries the state and the history |
| T127 | 2026-12-16. The first full run failed, at the type-check: T122's `named_by` lookup, the last change made, had been run through `tests/test_sweep.py` alone, which does not type-check; `sweep.assemble` now keeps the two lookups apart (by identifier; by place, region and field), each with its own type. The second run passed `just scripts/test` and failed the online leg, `catalogue: differs: aws-catalogue.json`: AWS's public Service Authorization Reference had moved since T114's build. Derived again in memory and compared entry by entry: one entry differs, `aws:appmonetization:ListApps`, until then `not-proven` ("the Service Authorization Reference has no action for it"), now mapped to `appmonetization:ListApps`, access level Read. `scripts/inventory catalogue build` ran: that entry has `send: yes`, no other entry of `aws-catalogue.json` moved, and `gcp-catalogue.json` is unchanged; its service was already among those `would-bill.yaml` says are not priced by the request. So the next take sends that one call more in each region it reads. The third run, `just scripts/full-test`, passed: lint clean, the type-check with 0 errors, 749 tests, the catalogue offline, and `catalogue verify` against AWS's public reference, `catalogue: matches`. The root `just test` passed. `scripts/inventory classify` on the latest take, which makes no call, prints: `this configuration's, recorded: 70`; `this configuration's foundation, kept: 16`; `this configuration's, unrecorded: 42`; `shared, kept: 21`; `unread: 0`; `unclassified: 13`; `differences: -`. Before the amendment the same take read 75, 11, 42, 21, 23177, 13 and `-`: five parts the bootstrap root makes moved from recorded to foundation, and the unread calls that ask for nothing stopped counting. Not done here, and the operator's: the resources still unclassified, a new take (which the security group rules' parents need, T122, and at which a list of regions first takes effect), and the rest of the walk |
| T128 | 2026-12-16. `spec.md` gains the section "Proposed amendment, not adopted: a take makes only the calls that can name this configuration's resources": why, what would change (FR-002, FR-004, FR-005, FR-010, FR-012, SC-001, the title and the first user story), what it would give up, what it would gain, and the four decisions it would need. Nothing is built from it. It is adopted only on the operator's word |
| T129 | 2026-12-16, found after the build, by the operator: T124 wrote the regions as one flat list, `settings.regions`, and the operator said "That's not quite right. The settings: element should have a type (gcp, aws, azure, etc...) and an account configuraton including whatever identifiers are needed for that cloud under that, and then a "regions:" field under accounts"; shown three forms, the operator chose "Type, then accounts". The tests, written first and seen to fail (28 of them) against the code as it stood. `test_classify.py`: `settings.aws.accounts` and `settings.gcp.accounts` read as entries with `cloud`, `name`, `line` and `regions`; an entry with no `regions` reads and restricts nothing; an account id is read as written, where YAML alone would read one as an octal number and another as a whole number; 22 forms do not read, the flat `settings.regions`, a type that is not `aws` or `gcp`, a type with no `accounts` or another key, an `accounts` that is empty or not a list, an entry without its identifier or with the other cloud's, an identifier of the wrong form, the same account twice, and the five faults of a `regions` among them. `test_cli.py`: the closed list's three new sentences in place of T124's two; a take restricted account by account; an account with no entry, or an entry with no `regions`, read whole; entries with no `regions` restrict nothing; eight lists a take cannot follow, refused with the type and the regions named, in the file's order, a region of the other cloud among them; four entries for an account the inventory does not read, refused by line before a session is asked for (the synthetic session is signed in elsewhere, which would otherwise be the refusal), the account and the project never printed. `test_compare.py`: the restricted take's `restriction` in its new form |
| T130 | 2026-12-16. `classify.py`: `Account` (`cloud`, `name`, `line`, `regions`, and `place`, the id of the place it is) and `Settings.accounts`, in the file's order; `_accounts` reads one type, `_identifier` takes an identifier's written text, quoted or not; the types are a table, `aws` with `account_id` (twelve digits) and `gcp` with `project_id` (a project id's form), so that a cloud added later adds a line; `Settings.regions` is gone, and the flat key, like any type the inventory cannot read, is a key the settings do not have (`decisions.yaml does not read: line N`). `cli.py`: step 1a, `_known_accounts`, matches each entry to a place of the tree by cloud and identifier and refuses another by its line, from the tree alone; step 3a runs when an account has its `regions`; `_restrict` lays each account's list over its own place and refuses the first account, in the file's order, that cannot be followed; the three sentences `settings.<type>.accounts names an account the inventory does not read: line <n>`, `settings.<type>.accounts names a region the account does not have: <regions>` and `settings.<type>.accounts leaves out a declared region: <regions>` replace T124's two on the closed list; `take.json`'s `restriction` is `{"places": {...}}`, the one list over both clouds being gone; the take's limits name the type. The rule "a place with none of its regions named is read whole" is no longer needed and is gone: an account with no list is read whole. `compare.py` and `sweep.py` are unchanged (they read each region's `left_out`). Three choices made in the building, said to the operator: the types are `aws` and `gcp` alone; `aws_profile` and `copy_to` stay where they were; a type the inventory cannot read is refused, not passed over |
| T131 | 2026-12-16. `spec.md` (FR-002: the regions are restricted account by account, and the settings never add an account; one more Clarification of 2026-12-16, with the operator's words; the amendment's summary), `contracts/files.md` (the settings' form and rules, `take.json`'s `restriction`), `contracts/cli.md` (the three sentences, step 1a, step 3a, "The regions a take reads", the one exception by which a refusal names regions and never an account), `data-model.md` (the settings' fields, Region's `left_out`, Take's `restriction` and rules), `quickstart.md` (the decision "which regions a take reads", and the refusals of box 12), `research.md` (R4; R15, with why the list is by account), `plan.md`; no public file holds an account's or a project's identifier. The private page `_private/account-inventory/README.md`: sections 1, 2, 3, 4, 6.4, 6.5, 6.6, 8, 9.3, 10 (box 1, v3), 11 and 14. The operator's own `decisions.yaml`: its flat line written again as an entry under `settings.aws.accounts`, a copy of the file kept first; read with the new code and laid over the latest take in memory, with no call and nothing written: its account is the place the inventory reads, neither refusal fires, AWS is restricted and Google Cloud, which has no entry, is read whole |
| T132 | 2026-12-16. `just scripts/full-test`: lint clean, the type-check 0 errors, 782 tests passed (749 before T129), `catalogue: matches` offline and online. The root `just test`: passed. `scripts/inventory classify` on the latest take, which makes no call: this configuration's, recorded 70; this configuration's foundation, kept 16; this configuration's, unrecorded 42; shared, kept 21; unread 0; unclassified 13; differences `-`, as at T127. No take was made |
| T133 | 2026-12-16, found after T130, by the operator: "aws_profile: should become a "profile" element under a given account". The tests, written first and seen to fail (6 of them) against the code as it stood. `test_classify.py`: an entry of `settings.aws.accounts` carries `profile`, read onto that account, and None when the entry has none; the flat `settings.aws_profile`, a `profile` under a Google Cloud account, and a `profile` that is empty or not a name do not read. `test_places.py`: the profile is said to be named by `settings.aws.accounts`. `test_cli.py`: a whole take signs in under the profile of the AWS account's entry, for the probe, the regions, the state files and the sweep alike (the synthetic senders record the profile each was made for), and `take.json` names where it came from; with no `profile` the runtime's is used, which passed before the change, as it should |
| T134 | 2026-12-16. `classify.py`: `Account.profile`; the table of types gives each cloud the keys its entries may carry (`aws`: `profile`, `regions`; `gcp`: `regions`), so a `profile` under `gcp` is a key the entry does not have; `Settings.aws_profile` is gone, and the flat key no longer reads (`decisions.yaml does not read: line N`). `cli.py`: `_profile(accounts, place)` gives the profile of the entry that is the place; step 2's sign-in and the state-file reads of steps 6 and 8 take it. `places.aws_profile` says `settings.aws.accounts` for where the profile was named (`take.json`'s `profile_from`). What a take does with the profile (decision D5, research R2) is unchanged |
| T135 | 2026-12-16. `spec.md` (one more Clarification, with the operator's words), `contracts/files.md` (the settings' form; the rule of `profile`), `contracts/cli.md` ("Which sign-in"), `data-model.md` (the settings' fields), `research.md` (R2, R15), `quickstart.md` (the decision "which AWS sign-in"; box 7, now v4, writes the profile as an entry of `settings.aws.accounts`, reading the account's id from `bootstrap.yaml`; an account is written once, so the regions go on that same entry). The private page: sections 6.4 and 8. The operator's own `decisions.yaml` had no `aws_profile` line and none was written. The same hour the operator asked "Where is the gcp setting in decisions.yaml ?": T131 had written the AWS account's entry alone, Google Cloud having no list. An entry for the project was added under `settings.gcp.accounts`, a copy of the file kept first, with its `project_id` and no `regions`, which restricts nothing (read with the new code and laid over the latest take in memory, with no call: AWS restricted as before, Google Cloud read whole) |
| T136 | 2026-12-16. `just scripts/full-test`: lint clean, the type-check 0 errors, 788 tests passed (782 before T133), `catalogue: matches` offline and online. The root `just test`: passed. `scripts/inventory classify` on the latest take, which makes no call: this configuration's, recorded 70; this configuration's foundation, kept 16; this configuration's, unrecorded 42; shared, kept 21; unread 0; unclassified 13; differences `-`, as at T127. No take was made |
| T137 | 2026-12-16, found in the walk (T079, boxes 12 and 13 on the first two takes of the amended script): the two takes differed, and every difference was a change made in the shared AWS account between them, as on the three takes of 2026-12-15 (T110's record). The operator's word, "record the same-twice test as changes by other work". `spec.md`: SC-001 gains the sentence for an account other work changes between every two takes, and one more Clarification of 2026-12-16 gives the rule, with the operator's words of both days; `quickstart.md`: the text under box 13 says the test is met when every difference is shown to be a change made between the two takes, and no longer that a third take should agree (the box itself is unchanged, v1); `research.md` R2: the same; the private page brought up to date. No code and no test changed: `compare` reports and `check` judges, as before. The root `just test`: passed |
| T079 | 2026-12-16: the operator's word, "retake", then "record the same-twice test as changes by other work". Boxes 12 and 13 walked on two takes of the amended script, both restricted (`regions: restricted`) to the same regions, about two and a quarter hours apart; both settled (FR-017), the second with no pause for a session or the network. The second's lines: this configuration's, recorded 76; this configuration's foundation, kept 16; this configuration's, unrecorded 55; shared, kept 34; unread 0; unclassified 0: the same six as the first take's. Box 13: differences above 0 (their number left out, FR-012, as in T110's record: every one is a resource "not this configuration's"). Each was read against both takes: every machine added was made after the first take ended, and every other resource added is a part of one of them or names one, but for tag keys that came into use between the takes; every machine removed was running at the first take, and every other resource removed was a part of one of them; every resource changed had belonged to a machine that was removed. Nothing recorded, foundation, unrecorded or shared is among them, no key made from a digest, no offering and no view; what each take could not read is the same, reason by reason. Other work's changes, not the take's: SC-001 is met as clarified that day (T137), as it was on the three takes of 2026-12-15 on the operator's word "SC-001 met" (T110's record) |
| T075 | 2026-12-13 and 2026-12-14. Boxes 1 to 6 walked by the operator. Box 1 (v2): T074's record; its last line listed `develop`'s own records, and the operator ruled "walk 002 on the branch's records" (reading AH). Box 4 failed once, because another copy of the system, with none of the cloud families, came first on the terminal's path (environmental, no fault of the tree), then passed with the pinned release (354 files). Box 6: `strict: passed (before)`, before the first take that settled. The output of boxes 4 and 6 was seen; boxes 2, 3 and 5 rest on the operator's word (2026-12-16: "I've done up to box 22"). What box 3 runs has passed in the same checkout after every fix since (T102 to T136). SC-004's "before" and the first half of proof 4 |
| T076 | 2026-12-14. Boxes 7 and 8 walked by the operator, the last line of box 8 naming `.gitignore:25:_private`. D3 (the `allow` entry for `state-files`), D5 and D7 carried out; `shared.yaml` starts with an empty list, and is still empty at the end of the walk. Box 7 has had newer versions since (T129 to T136 moved the sign-in and the regions onto each account's entry); the operator's file was brought to that form on the operator's word |
| T077 | 2026-12-14. Box 9 walked by the operator, more than once: the first run ended in a fault (T102, T103), one was refused because a run of this repository's workflow was in progress (FR-017, as written), and the next settled, `took: 00:31:37` (its classification slow, T104). Its lines: this configuration's, recorded 79; this configuration's foundation, kept 11; this configuration's, unrecorded 0; shared, kept 17; unread 23944; unclassified 152; differences `-`. SC-001's first half. That take is not the accepted one: the walk's faults (T102 to T114) and the amendment (T115 to T136) changed what a take reads and what asks |
| T078 | 2026-12-14. Boxes 10 and 11 walked by the operator. Box 10 failed on the first settled take (T105: one request that is not a reading alone, left out of the catalogue since) and, on the next take, on labels of AWS's audit record (T106, T107); with the reviewed table it ended `proof: passed`, and passed again the same day on a later take (T110's record). Box 11: `strict: passed (after)`. The four proofs of research R13: (1) by construction, box 3; (2) the take's own record and (3) the account's audit record, box 10; (4) the system's own query, boxes 6 and 11. For Google Cloud proof 3 has no equal part. The catalogue and the script changed after those two proofs (T110 to T136), so on 2026-12-16, on the operator's word "run the proof", Claude ran box 10 again, on the re-take the operator had accepted as the inventory (T084): `proof: passed`, `took: 00:01:19` (a restricted take makes far fewer requests). No write in the account's audit record, and the reviewed table needed no new line: the two AWS calls T114's record warned of were not among the events AWS does not label read-only |
| T080 | 2026-12-15 and 2026-12-16. Boxes 14 and 15 walked. The decisions are the operator's, given one at a time in the session; the entries were typed into `decisions.yaml` by Claude on the operator's word, not by the operator's hand as this task says. D3's second half: the two bucket listings allowed and read by the next takes; Cost Explorer never allowed. The step was stopped by the operator on 2026-12-16 for its size, and taken up again after the amendment (T115 to T128). At its end: this configuration's, recorded 76; this configuration's foundation, kept 16; this configuration's, unrecorded 55; shared, kept 34; unread 0; unclassified 0; differences `-` (`regions: restricted`) |
| T081 | 2026-12-16. Boxes 16 and 17 walked by the operator, who accepted the take as the classified inventory after box 15 showed the zeros; `classified/history.jsonl` has its one line. The inventory was taken with its regions restricted (`regions: restricted`; FR-012, added at T147). this configuration's, recorded 76; this configuration's foundation, kept 16; this configuration's, unrecorded 55; shared, kept 34; unread 0; unclassified 0; differences 0 |
| T082 | 2026-12-16. Boxes 18 to 21 walked by the operator ("I've done up to box 22"). The inventory was taken with its regions restricted (`regions: restricted`; FR-012, added at T147). Box 18, and box 21 run once more by Claude within the hour: this configuration's, recorded 76; this configuration's foundation, kept 16; this configuration's, unrecorded 55; shared, kept 34; unread 0; unclassified 0; differences 0; `check: exit 0`. Box 19, the strict state query: its closing line was not seen here; the report it wrote in the minute after the acceptance has 0 changed, 0 missing, 0 foreign, 0 stale, no drift and nothing unavailable. Box 20: nothing of the inventory in `git status`, and 0 files of `_private` known to git. The specification's acceptance, on the take accepted that day; a re-take made later the same day is T084's |
| T083 | 2026-12-16. Box 22 walked by the operator: the list is written in the store and has no committed copy (FR-009, SC-006). The inventory was taken with its regions restricted (`regions: restricted`; FR-012, added at T147). this configuration's, recorded 76; this configuration's foundation, kept 16; this configuration's, unrecorded 55; shared, kept 34; unread 0; unclassified 0; differences 0. Every row carries its evidence (SC-007). Writing it deleted nothing |
| T084 | 2026-12-16. Walked now, the default (reading P). Box 1: the operator's word, "retake"; the take was made by Claude on it, restricted as the accepted one was, and settled, `took: 00:12:10`. Its lines were the accepted take's but for `differences`, above 0 (the number left out, FR-012: every one is a resource "not this configuration's"; T079's record says what they are). With that the check failed on the differences alone, as written: it judges the latest take against the accepted one. Box 2: `classify` gave 0 unread and 0 unclassified; nothing was to place or to confirm. Box 3: the operator accepted the re-take after reading what the comparison held; the inventory it replaces is kept. Box 4, run by Claude after it: this configuration's, recorded 76; this configuration's foundation, kept 16; this configuration's, unrecorded 55; shared, kept 34; unread 0; unclassified 0; differences 0; `check: exit 0`. The list for specification 001 was written again from the newly accepted take and names the same resources as the first. User Story 3 and SC-005 are shown against the accounts |
| T085 | 2026-12-16: the operator's word, "commit, merge and push 002". The walk's records committed on the branch (`652fe81`); `just scripts/full-test` passed there (788 tests, 0 errors, `catalogue: matches`). `git fetch`: `develop` already held all of `origin/main`. `git flow feature finish 002-inventory --squash --keep` (git-flow-next 2.1.0): one commit on `develop`, `4335008`, its message the outcome, then the plan; `git diff develop feature/002-inventory` empty; the branch kept. `develop` and the branch pushed, with the three commits `develop` had that were not yet published; `main` not pushed. No take was running |
| T087 | 2026-12-16. Point 5 of the definition of done does not apply: the plan "names **no real run**. A take reads both places and writes no record of the system". No bake, cycle or release was made; the squash commit changes nothing under `meta-state/` or `generated/`; the strict state query passed before, after and at the end of the walk (T075, T078, T082), and again in the workflow's run on `develop` after the merge |
| T086 | 2026-12-16, on `develop` at `4335008` in the main checkout. Root `just test` exit 0. `just config-drift` exit 0 in 5 min 29 s: the committed emission is current with the configuration; it notes that a vendor's newest image moved under a base not baked here, nothing of this repository's. The workflow's run on that commit, 49937452072, read job by job: `verify` and `live` passed, every step of each ran and none was skipped; `perform` did not run, because it runs only on `main` or when started by hand. Box 21 (v2) from `develop`, on the accepted inventory (`regions: restricted`), run by the operator ("box 21 passed", said against the lines expected here) and before that by Claude: this configuration's, recorded 76; this configuration's foundation, kept 16; this configuration's, unrecorded 55; shared, kept 34; unread 0; unclassified 0; differences 0; `check: exit 0`. The seven equal T082's, so the store is where specification 001 will look for it (D8) |
| T071 (second run) | 2026-12-16, on the operator's word ("run converge on 002"), over the merged code (`4335008`), because T102 to T136 changed code after the first run. An independent reader that had not written the code (read only, its own worktree, no network, nothing private opened; the fast tests passed there, 788): 15 findings in behaviour, 8 in documents. A refuter, a second fresh agent, tested each with its own offline runs through the real commands: A11, A13, B3 and B7 refuted; A4, A6, A7 and A15 stood with changes; two more found, N1 and N2. Appended Phase 10, T138 to T148: 2 CRITICAL (T138, T139), 3 HIGH, 4 MEDIUM, 1 LOW, and the gate with a new acceptance (T148). Claude then read the accepted inventory's own files, with no cloud call, for the cases that can be seen there (A1, A2, A3, A6, A7, N1): none stands in it; what Google may have left out of an answer (A4, A5) cannot be seen there. Not met yet: the converge condition needs T138 to T148 done |
| T138 | 2026-12-17, on `feature/002-converge-fixes`. The operator's word for T138 to T147: "use the defaults and do T138 to T147"; no cloud account was called, and nothing is committed. Tests first, seen to fail: `test_classify.py` (a part leaves the list when its parent's approval is withdrawn, in each of three ways; waits for its parent when the parent's record is gone; is carried as before while its parent stands) and `test_cli.py` (each withdrawal through `classify`, `accept`, `check` and `teardown-list`). `classify._classify_all`: a row rule 6 gave is never carried; it is worked out again from the parents as they now are, and is still a carried row when it comes out the same. A carried row that puts a resource on the teardown list stands only while something shows that this configuration made it and this configuration does not keep it. `quickstart.md`: the re-take's box 1 (v3) goes to box 4 only when neither of the operator's files changed since the last acceptance. Written down with it in `contracts/cli.md`: the take that already is the classified inventory is accepted again by writing nothing, so a withdrawal reaches the list through a new take alone |
| T139 | 2026-12-17. The operator's answer: the default. `records.link` joins a record to a resource by identifier (`is_identity`); by name alone only to one that carries the mark, and only when the record holds no identifier of its own. That second condition is stricter than the default as it was put: a marked resource with the name of a record whose identifier is another's is asked about, not listed. Every other resource of the name keeps the reference in a third sense, `named`: rule 5 proposes it, `urgent` and `teardown-list` treat it as having no record, and the record's own resource is still looked for. Tests: two of one name, one of them marked; ours gone and the other still there; a zone's name against a global one; the join by name that `test_records.py` required is now required of a marked resource alone. A Google path written without its host, or with the project's number, is now read as the resource it is; before, it joined nothing. Reading AG, research R6 and R7 and the data model say it |
| T140 | 2026-12-17. `records.link`: an unmatched record is looked up by the form of every value it holds, then by what its field or its Terraform type names (`record_lists`, `type_lists`), in its own cloud. Each of the ten types of the finding, and the names and numeric ids in `meta-state/`, ends as `recorded-not-found` and asks; a storage by its key, a role's inline policy, a mount target and a security group rule stay `record-only`. One parametrised case for each. Over the accepted inventory's own files, offline, nothing new is found missing |
| T141 | 2026-12-17. `sweep.assemble` keeps every parent, sorted: `belongs_to` is one key, or a list when there are several. Rule 6 reads them all: parents of different classes, or one approved for teardown and another not, leave the part to the operator, and its evidence names each parent; an approval of the part needs every parent to be on the list. Tested through `assemble`, with the items in both orders |
| T142 | 2026-12-17. The operator's answer: the default, the entry wins. A resource an entry of `shared.yaml` matches is never carried as it was: the rules judge it again beside the entry, so a recorded one becomes a conflict and asks; one the entry itself had placed comes out the same and is still carried. FR-015's sentence, the Clarifications, the data model and `contracts/files.md` amended |
| T143 | 2026-12-17. `outcomes.unreached` reads every field by which the pinned descriptions say a list is not whole: the four of the finding, and `failedLocation`, a count of skipped profiles, Compute Engine's `warning` of an answer or of one scope, Cloud SQL's `warnings`, and the item Memorystore lists for a location it could not read. A test holds the fields to the descriptions. A success whose body is no object is `unknown-answer`, or `truncated` on a later page. The place asked, when it is the one not reached, is unread with its items kept. A place the operator's `regions` left out writes no unread line. The list of regions or zones itself, when it says it is not whole, leaves the project's regions unread (`places.py`). Research R4 says each |
| T144 | 2026-12-17. The operator's answer: the default. `classify._check_made` refuses (exit 9, `a decision approves for teardown what this configuration keeps: <ref>`) an approval of anything rule 1 or rule 3 settles, made by this configuration or not, marked or not; the sentence is on the closed list. Tested for a foundation role, for a part the bootstrap root makes, and for a declared network that carries the mark. FR-009, the Clarifications, `contracts/files.md`, `contracts/cli.md` and the data model amended |
| T145 | 2026-12-17. `accept` judges the urgent findings again beside the classes it freezes and writes the take's `urgent.json`. `teardown-list` prints `regions: restricted` when the latest take or the accepted one was restricted, and its file holds `restricted`, of the accepted take. Tested with the accepted take restricted, the latest one, and neither |
| T146 | 2026-12-17. An impossible date, a tag whose value does not fit it, a byte that is not UTF-8 and a NUL are each refused by their line (exit 9), in either of the operator's files. Every AWS sender of a take (the probes', the region reading's, the state files' readers', the sweep's) gives the access keys its requests were signed with, read from each signed request, so that one renewed in the middle of a take is recorded too; a key stays in the store |
| T147 | 2026-12-17. The records of T081, T082 and T083 here, and 002's history in `specs/README.md`, say that the inventory was taken with its regions restricted. `contracts/catalogue.md` says which tables' digests a take records and lists `cloudtrail-labels.yaml`. Research R3: an unread call waits for a decision only when it is one that asks. The docstring of `cli.refuse`. The note above on the records that carry a take's id |
| T070 (third run) | 2026-12-17, after T138 to T147, in the main checkout on `feature/002-converge-fixes`, not committed, each run to a log in the session's scratch directory. `just scripts/full-test`: lint `All checks passed!`, `0 errors, 0 warnings, 0 informations`, 887 passed, 0 failed, 0 skipped (788 before T138), `catalogue: matches` offline and against the public sources, exit 0. `just test` at the root: exit 0, 356 files hold nothing that must not be public. `git diff --stat develop -- Justfile .github CI_SETUP.md .githooks .gitignore tfmodules .csis-version` printed nothing (Principle VI); the same for `cfg groups images instances storages generated meta-state` (Principles IV and VII). `git ls-files _private | wc -l` printed `0` (FR-008, SC-006). `git status --short` listed files under `scripts/` and `specs/` alone. The new rules were then put over the accepted inventory's own files, offline, in counts alone, nothing written: this configuration's, recorded 76; this configuration's foundation, kept 16; this configuration's, unrecorded 55; shared, kept 34; unread 0; unclassified 1 (restricted, as the accepted inventory is). The one is a subnetwork `cfg/runtime-builders.yml` declares by a path with no host, which no take had joined to it: the rules now give it "shared, kept", and the next take asks the operator to confirm that. No task called either cloud account. What T148 still asks (the commit and merge, the new take, its acceptance) waits for the operator |
| T148 | 2026-12-17, the acceptance (a restricted take, `regions: restricted`). The gate on the finished code is T070's third run. On the operator's word ("commit, merge and push the fixes then retake"): committed on `feature/002-converge-fixes` (`781f1ee`), one squash commit on `develop` (`8a84822`), the branch kept, `git diff develop feature/002-converge-fixes` empty, both pushed, `main` not; the workflow's run on `develop`, 50052603761, passed job by job (`verify` and `live`, the strict state query among its steps; `perform` runs only on `main` or by hand). Then one take, made after the run had ended: settled, `took: 00:12:10`, no pause. It asked one question, the one the replay in T070's third run foretold: the subnetwork `cfg/runtime-builders.yml` declares for the Google Cloud runtime, "not this configuration's" before and "shared, kept" now (unclassified 1). The operator confirmed it ("confirm the subnetwork"). Every other difference is a resource "not this configuration's" that other work in the shared account changed since the accepted take (their number left out, FR-012). `classify` then gave 0 unread and 0 unclassified. The operator accepted the take, ran the check and wrote the list from it ("accepted the new take"). Run once more by Claude after it: this configuration's, recorded 76; this configuration's foundation, kept 16; this configuration's, unrecorded 55; shared, kept 35; unread 0; unclassified 0; differences 0; `check: exit 0`. The list says that its take was restricted, every row carries its evidence (SC-007), and it has no committed copy. The read-only proof, not asked for by this task, was run on the accepted take because the senders had changed, and passed (SC-004). Specification 001 uses this list, or a later one, and none made before it |
| T088 | 2026-12-17, the definition of done (constitution 1.0.1), point by point. (1) All 148 tasks are checked and each has a record above, shown by a script over this file that lists the tasks with none: it prints none but this one, written last. (2) `/speckit-converge` ran on 2026-12-16 over the merged code (T071's second run); it appended T138 to T148 and all are done. (3) The quickstart was walked step by step and each result recorded (T075 to T084), box 21 from `develop` (T086), and the acceptance run at the end, on the finished code: `check: exit 0` (T148). (4) `develop` holds the two squash commits, `4335008` and `8a84822`; `feature/002-inventory` and `feature/002-converge-fixes` are kept and pushed. (5) Does not apply: the plan names no real run (T087); nothing under `meta-state/` or `generated/` changed, and the strict state query passed in the workflow's run on `8a84822`. (6) The status line of `spec.md`, and row 002 of `specs/README.md` with its history entry, say **complete**, 2026-12-17 |
| T071 (third run) | 2026-12-17, on the operator's word ("converge 002 again"), over the finished code (`8a84822`), after T148 and T088 were recorded. An independent reader that had not written the code (read only, its own worktree, no network, nothing private opened; the fast tests passed there, 887): six findings in behaviour, two in documents. A refuter, a second fresh agent, tested each with its own offline runs through the real commands: none refuted, A4 lowered to MEDIUM, A5 a question for the operator, B2 behaviour and not only a document, B1 closed by A1 and A2; one more found, N1. Claude then read each in the code. Appended Phase 11, T149 to T157: four CRITICAL (T149, T150: an approval that survives its deletion, or the operator's own shared entry; T151, T152: a part of several resources, and a bucket named as a storage's key, both unlikely), three MEDIUM, one LOW, and the gate (T157). Claude read the accepted inventory's own files for every one of them, with no cloud call: none stands in it. With tasks open again, 002 is **merged**, not complete, until they are done |
| T149 | 2026-12-17, on `feature/002-converge-fixes-2`. The operator's word for T149 to T157: "use the defaults and do T149 to T157"; no cloud account was called, and nothing is committed. Tests came first for every task and were seen to fail on the code as it was. The operator's answer: the default, deleting an approval withdraws it. `classify._classify_all` does not carry a row an approval put on the teardown list once no entry names the resource: the rules judge it again, with its parts, and it asks. A placement that keeps a resource off the list is still carried without its entry. Tested through `classify`, `accept`, `check` and `teardown-list`: the entry deleted, pointed at another resource, and the whole file gone. FR-015, the Clarifications, the data model, `contracts/cli.md` and the quickstart amended. The end of `test_a_carried_approval_stands_only_while_something_shows_it_was_made`, which expected the opposite for a part, changed as the task says |
| T150 | 2026-12-17. The operator's answer: the default, the list of shared things wins. `classify._check_made` refuses (exit 9, the sentence of T144) an approval of anything an entry of `shared.yaml` matches, with a record or without, whichever of the two was written first. Tested in both orders, by `id` and by `kind` and `name`. FR-009, the Clarifications and `contracts/files.md` amended |
| T151 | 2026-12-17. The operator's answer: the default, every resource a part belongs to must be on the list, whatever else shows that this configuration made the part. An approval of it is refused when one of them stays (exit 9, `a decision approves for teardown a part of what stays: <ref>`, added to the closed list); one a record names is left to the operator. `sweep.assemble` keeps a parent that is named and was not seen beside the others, by the key it would have. The review changed one thing: while a parent itself waits for the operator, or was not seen, the part waits too and nothing is refused, because the refusal hid the question its parent asks. A parent that was not seen matters only to a part that would otherwise be on the list. Tested: a marked part, a recorded one, a parent that waits, a parent absent and one seen again. FR-009, research R7, the data model and the contracts amended |
| T152 | 2026-12-17. `records.link`: a value that comes from a storage's key is a name and never more, so it joins a resource only when that one carries the mark. Both real buckets are still joined, by the state file's ARN and by `facts.bucket_name`. Tested with a namesake bucket in each cloud |
| T153 | 2026-12-17. `classify.shared_match` compares an entry's `id` by a new `records.is_written_as`: the take's own identifier, the id a security group or an instance goes by, a bucket's name, a service account's address, or the ARN, which must be of this account and region and, for a bucket, of the service S3. It is stricter than `is_identity`, which the task named: that one takes more values for an identity than a list of things to keep should match by. `accept` prints a `stale:` line for an entry that matches nothing, as `classify` does. Each form is tested, and the same value in another account, region or service. The bucket's ARN was found missing by the review |
| T154 | 2026-12-17. Every row of rule 7 is judged again. It comes out the same, and is carried, unless a declaration, a record's name or the mark now names the resource. The review added two cases: a resource the operator placed as another's, and one that was a part of such a thing, are judged again too when this configuration now declares it. Tested with a security group declared after the acceptance, whose open port then counts as urgent, and with a name a record gives later. FR-015 and the data model amended |
| T155 | 2026-12-17. The operator's answer: the default. A changed resource that an approval puts on the teardown list is `unconfirmed` until a `confirm` names it; one placed anywhere else needs none. The refusal of an approval that nothing supports still comes first. A fault of the code as it was, found by these tests, is mended with it: an approved part was refused while its recorded parent waited for a `confirm`. Tested: a change of name, of marks and of parent. Reading AF, the Clarifications, FR-015 and the data model amended. Left as the default says it: a resource that was not on the accepted list, changed, and is now approved needs the approval and the `confirm`, two entries |
| T156 | 2026-12-17. `classify` on the take that is the classified inventory marks its urgent findings by the frozen classes, so a decision written after the acceptance changes neither the count nor the check. Tested through the command |
| T070 (fourth run) | 2026-12-17, after T149 to T156 and the mends of their review, in the main checkout on `feature/002-converge-fixes-2`, not committed, each run to a log in the session's scratch directory. `just scripts/full-test`: lint `All checks passed!`, `0 errors, 0 warnings, 0 informations`, 940 passed, 0 failed, 0 skipped (887 before T149), `catalogue: matches` offline and against the public sources, exit 0. The run before it failed on one comment line longer than the limit, its tests passing; the line was shortened and the whole gate run again. `just test` at the root: exit 0, 356 files hold nothing that must not be public. `git diff --stat develop -- Justfile .github CI_SETUP.md .githooks .gitignore tfmodules .csis-version` printed nothing (Principle VI); the same for `cfg groups images instances storages generated meta-state` (Principles IV and VII). `git ls-files _private` lists no file (FR-008, SC-006). The code was also reviewed by an independent agent that had not written it, read only of this checkout, in its own worktree, on synthetic data: its findings are in the records of T151, T153 and T154, and after the mends its random runs through the real rules put nothing on the list that the rules above keep off it. Two questions it raised, both about what the specification allows as it stands, are put to the operator and change nothing here. No task called either cloud account |
| T157 | 2026-12-17. The gate is T070's fourth run. The whole classification was run again by the new code over the accepted inventory's own files, offline, nothing written: every class, its evidence, every part's parent and the list come out the same, and nothing asks. So the accepted inventory stands and no new take is made for this. `scripts/inventory check` on it (a restricted take, `regions: restricted`): this configuration's, recorded 76; this configuration's foundation, kept 16; this configuration's, unrecorded 55; shared, kept 35; unread 0; unclassified 0; differences 0; `check: exit 0`. Specification 001 takes a new one before its first destructive run in any case. Then, on the operator's word ("commit, merge and push the fixes"): committed on `feature/002-converge-fixes-2` (`c7ae83a`), one squash commit on `develop` (`6cb5dc5`), the branch kept, `git diff develop feature/002-converge-fixes-2` empty, both pushed, `main` not; the workflow's run on `develop`, 50091469623, passed job by job (`verify` and `live`, the strict state query among its steps; `perform` runs only on `main` or by hand). From `develop` after it: `just test` and `just config-drift` at the root exit 0, and `scripts/inventory check` gives the same seven counts, `check: exit 0` |
| T088 (second time) | 2026-12-17, the definition of done (constitution 1.0.1) again, point by point. (1) All 157 tasks are checked and each has a record above, shown by a script over this file. (2) `/speckit-converge` ran on 2026-12-17 over the merged code (T071's third run); it appended T149 to T157 and all are done, which is the condition met. (3) The quickstart was walked step by step (T075 to T084); the acceptance ran at the end, on the finished code, from `develop`: `check: exit 0` (T157), a restricted take. (4) `develop` holds the three squash commits, `4335008`, `8a84822` and `6cb5dc5`; their branches are kept and pushed. (5) Does not apply: the plan names no real run (T087); nothing under `meta-state/` or `generated/` changed, and the strict state query passed in the workflow's run on `6cb5dc5`. (6) The status line of `spec.md`, and row 002 of `specs/README.md` with its history entry, say **complete**, 2026-12-17 |
| T071 (fourth run) | 2026-12-17, on the operator's word ("converge again"), over the finished code (`6cb5dc5`), after T157 and T088's second record. An independent reader that had not written the code (read only, its own worktree, no network, nothing private opened; the fast tests passed there, 940): six findings in behaviour, three in documents; its random runs through the real rules put nothing on the list against the specification, except by A1. A refuter, a second fresh agent, tested each with its own offline runs through the real commands: half of A2 and half of A6 refuted, A3 a question for the operator, A5 lowered to LOW; one more found, N1. Claude then read each in the code. Appended Phase 12, T158 to T163: one CRITICAL by definition and very unlikely (T158: a Google Cloud name that looks like one of AWS's ids), three MEDIUM (T159: a disposal makes every later image "changed"; T160, T161), one for the documents (T162) and the gate (T163). Claude read the accepted inventory's own files for every one of them, with no cloud call: none puts anything on its list that should not be there. With tasks open again, 002 is **merged**, not complete, until they are done |
| T158 | 2026-12-17, on `feature/002-converge-fixes-3`. The operator's word for T158 to T163: "use the defaults and do T158 to T163"; no cloud account was called, and nothing is committed. Tests came first for every task and were seen to fail on the code as it was. `records.listed_by` honours the form of an AWS id only in an AWS place, and a new `records._form_call` honours it only from a field that can name that id's kind or has no line of its own: a Google Cloud disk named like an id, a role or a bucket named like one, and a storage's key are names. `records._ARN` reads the service, so an EC2 ARN that ends in a name (a group, a placement group, a role, a key pair) gives no id. `records.is_written_as` takes a bare `id` of `shared.yaml` only where one resource of its kind can bear it. A Google Cloud path in `shared.yaml` matches by the project's id, with its host or without, whether the take holds the id or the number. Tested in both clouds: both disks standing, ours gone, N1's entry, a role and a bucket named like ids. FR-006, research R6, reading AG and `contracts/files.md` amended. The review left one case as the documents allow it: a value of an id's form held by a Terraform type with no line of its own (a log group named like an instance) still counts as that id |
| T159 | 2026-12-17. `compare` compares a `record_ref` that starts with `meta-state/` without its positions; `record_ref` itself keeps them, and a carried row takes today's evidence, so the list never cites another build's line. Tested with a disposal in the middle of the list: nothing changed, nothing asked, the evidence right. A list that became a mapping, and a position in any other field, are still differences |
| T160 | 2026-12-17. The operator's answer: the default. `classify._classify_all` judges every unchanged resource again, as a first take would, and carries the row (`carried_from`) only when class, status, rule and teardown come out the same, with today's evidence, a row a standing `place` entry places included. A placement off the list whose entry is gone is kept with the line it had, until `shared.yaml` names the resource or, placed as "not this configuration's", this configuration keeps it (its foundation, a declaration, or the bootstrap root's record). What would newly reach the teardown list waits, `unconfirmed`, for a `confirm` of its own, and `to-decide.yaml` says what kept it off until then; only a part whose class came from its parents already (rule 6) follows them. Tested: each removal from `shared.yaml` and `cfg/`, the refuter's two (a role `bootstrap.yaml` no longer names, another's volume on our approved machine once its entry is gone), chains of parts, and two re-takes with nothing changed. FR-015, the Clarifications, the data model and `contracts/files.md` amended; `test_an_unchanged_resource_keeps_its_class_and_evidence` changed as the task says |
| T161 | 2026-12-17. The operator's answer: the default. `teardown.taken_off` names what the latest take, classified, settles off the list that the accepted list holds. While that take is not accepted, `check` fails with the reason `the latest take takes something off the list and is not accepted`, last in the contract's order, and `teardown-list` refuses and writes nothing. A take whose classification was refused counts as unclassified. Tested through the commands: a role `bootstrap.yaml` comes to name, a withdrawn approval, the remedy `accept`, a take with nothing taken off, and an unsettled take. FR-013, `contracts/cli.md` and the quickstart's re-take amended; the re-take now names the configuration's files and `meta-state/` too |
| T162 | 2026-12-17. `contracts/files.md`: a Google Cloud path in `shared.yaml` matches by the project's id (A5; how records are joined is unchanged), and a `recorded-not-found` entry's `resource` is the value the record gives (B2). `contracts/cli.md` and `contracts/files.md`: a part whose own approval is deleted follows its parent, and only `not approved` keeps it off (B1); the review found the specification's Clarification still saying the opposite, and it carries the same note now. `contracts/cli.md` and the quickstart's box for a take: an approval nothing supports is refused after the sweep, with exit 9, the take settled on disk; the operator mends the entry and runs `classify` (B3) |
| T070 (fifth run) | 2026-12-17, after T158 to T162 and the mends of their review, in the main checkout on `feature/002-converge-fixes-3`, not committed, each run to a log in the session's scratch directory. `just scripts/full-test`: lint `All checks passed!`, `0 errors, 0 warnings, 0 informations`, 1003 passed, 0 failed, 0 skipped (940 before T158), `catalogue: matches` offline and against the public sources, exit 0. `just test` at the root: exit 0. `git diff --stat develop -- Justfile .github CI_SETUP.md .githooks .gitignore tfmodules .csis-version` printed nothing (Principle VI); the same for `cfg groups images instances storages generated meta-state` (Principles IV and VII). `git ls-files _private` lists no file (FR-008, SC-006). The change was checked four ways by agents that had not written it, on synthetic data, each in its own worktree: tests written from the amended documents alone (490; 252 of them failed on the code as it was, none on the new); a random world of 4,000 seeds through the real rules and commands (on the code as it was, 98 kinds of failure that T158 to T161 explain; on the new, none, and nothing on an accepted list that this configuration did not make, that something keeps, or whose parent is off it); four readers, each checked by a refuter (one finding refuted, four in the documents confirmed and mended); and 84 planted faults, of which the tests caught 59, 8 changed nothing, and the other 17 are caught by 18 tests added. No task called either cloud account |
| T163 | 2026-12-17. The gate is T070's fifth run. The whole classification was run again by the new code over the accepted inventory's own files, offline, nothing written: every class, its evidence, every part's parent and the list come out the same, and nothing asks. So the accepted inventory stands and no new take is made for this. `scripts/inventory check` on it (a restricted take, `regions: restricted`): this configuration's, recorded 76; this configuration's foundation, kept 16; this configuration's, unrecorded 55; shared, kept 35; unread 0; unclassified 0; differences 0; exit 0. Then, on the operator's word ("commit, merge and push the fixes"): committed on `feature/002-converge-fixes-3` (`5d3649c`), one squash commit on `develop` (`8ed32eb`), the branch kept, `git diff develop feature/002-converge-fixes-3` empty, both pushed, `main` not; the workflow's run on `develop`, 50158875765, passed job by job (`verify` and `live`, the strict state query among its steps; `perform` runs only on `main` or by hand). From `develop` after it: `just test` at the root exits 0, `just config-drift` exits 0 (its one note is the vendor's newer base image, nothing of this specification's), and `scripts/inventory check` gives the same seven counts, exit 0 |
| T088 (third time) | 2026-12-17, the definition of done (constitution 1.0.1) again, point by point. (1) All 163 tasks are checked and each has a record above. (2) `/speckit-converge` ran on 2026-12-17 over the merged code (T071's fourth run); it appended T158 to T163 and all are done, which is the condition met. (3) The quickstart was walked step by step (T075 to T084); the acceptance ran at the end, on the finished code, from `develop`: `check` exit 0 (T163), a restricted take. (4) `develop` holds the four squash commits, `4335008`, `8a84822`, `6cb5dc5` and `8ed32eb`; their branches are kept and pushed. (5) Does not apply: the plan names no real run (T087); nothing under `meta-state/` or `generated/` changed, and the strict state query passed in the workflow's run on `8ed32eb`. (6) The status line of `spec.md`, and row 002 of `specs/README.md` with its history entry, say **complete**, 2026-12-17 |
| T071 (fifth run) | 2026-12-17, on the operator's word ("converge and ignore wording and very unlikely cases"), over the finished code (`8ed32eb`), after T163 and T088's third record. An independent reader that had not written the code (read only, its own worktree, no network, nothing private opened, synthetic data alone), told to leave out wording and very unlikely cases and what was already reported: two findings, and seven cases it named and dropped by that filter. A refuter, a second fresh agent, tested each with its own offline runs: C2 refuted (deliberate, tested, nothing on the list depends on it), C1 upheld and lowered to LOW. Claude then read the code for it and counted, in the takes' own files, the terminated instances AWS still listed, with no cloud call. Appended Phase 13: T164 (LOW: a terminated AWS instance that carried the mark asks a needless question) and the gate (T165). Nothing in it puts anything on the accepted inventory's list or keeps anything off it. With tasks open again, 002 is **merged**, not complete, until they are done |
| T164 | 2026-12-17, on `feature/002-converge-fixes-4`. The operator's word for T164 and T165: "do T164 and T165"; no cloud account was called, and nothing is committed. Tests came first and were seen to fail on the code as it was, all four on what the code did. `sender_aws.resources()` leaves out an item of `aws:ec2:DescribeInstances:Instances` whose `State.Name` is `terminated`; the listing keeps it, so the call is still `answered`. Every other state stays a resource, and Google Cloud is not touched. Tested: an upgraded machine still listed as terminated (nothing proposed, the current one joined by its record), every other state kept, a region whose only instance is terminated, and a recorded instance terminated outside the system (`recorded-not-found` at once). Research R6 and the data model's Resource amended |
| T070 (sixth run) | 2026-12-17, after T164, in the main checkout on `feature/002-converge-fixes-4`, not committed, each run to a log in the session's scratch directory. `just scripts/full-test`: lint `All checks passed!`, `0 errors, 0 warnings, 0 informations`, 1007 passed, 0 failed, 0 skipped (1003 before T164), `catalogue: matches` offline and against the public sources, exit 0. The run before it failed on one lint finding in the new test, its tests passing; it was mended and the whole gate run again. `just test` at the root: exit 0. `git diff --stat develop -- Justfile .github CI_SETUP.md .githooks .gitignore tfmodules .csis-version` printed nothing (Principle VI); the same for `cfg groups images instances storages generated meta-state` (Principles IV and VII). `git ls-files _private` lists no file (FR-008, SC-006). No task called either cloud account |
| T165 | 2026-12-17. The gate is T070's sixth run. The whole classification was run again by the new code over the accepted inventory's own files, offline, nothing written: every class, its evidence, every part's parent and the list come out the same, and nothing asks; the accepted take holds no terminated instance. So the accepted inventory stands and no new take is made for this. `scripts/inventory check` on it (a restricted take, `regions: restricted`): this configuration's, recorded 76; this configuration's foundation, kept 16; this configuration's, unrecorded 55; shared, kept 35; unread 0; unclassified 0; differences 0; exit 0. Then, on the operator's word ("commit, merge and push the fixes, then converge again with the same filter"): committed on `feature/002-converge-fixes-4` (`b454436`), one squash commit on `develop` (`0c52344`), the branch kept, `git diff develop feature/002-converge-fixes-4` empty, both pushed, `main` not; the workflow's run on `develop`, 50187846399, passed job by job (`verify` and `live`, the strict state query among its steps; `perform` runs only on `main` or by hand). From `develop` after it: `just test` at the root exits 0, and `scripts/inventory check` gives the same seven counts, exit 0. `just config-drift` could not run: the AWS sign-in had expired and had not renewed, twice, 30 minutes apart (`Token has expired and refresh failed`), a failure of the environment, not of the code; it passed from `8ed32eb` earlier that day, and `0c52344` changes nothing it reads |
| T071 (sixth run) | 2026-12-17, on the operator's word ("converge again with the same filter"), over the finished code (`0c52344`), after T165. An independent reader that had not written the code (read only, its own worktree, no network, nothing private opened, synthetic data alone; the fast tests passed there, 1007), told to leave out wording and very unlikely cases and everything already reported or decided: nothing passes that filter. Nothing can put on the list what this configuration did not make, keep off it what it made and the operator approved, or make the routine re-take ask or fail without cause; no requirement, scenario or principle is unmet. It named ten cases it dropped as designed or very unlikely. With no finding there was nothing for a refuter to test. Nothing was appended: **converged** |
| T088 (fourth time) | 2026-12-17, the definition of done (constitution 1.0.1) again, point by point. (1) All 165 tasks are checked and each has a record above. (2) `/speckit-converge` ran on 2026-12-17 over the merged code (T071's sixth run) and appended nothing: converged. (3) The quickstart was walked step by step (T075 to T084); the acceptance ran at the end, on the finished code, from `develop`: `check` exit 0 (T165), a restricted take. (4) `develop` holds the five squash commits, `4335008`, `8a84822`, `6cb5dc5`, `8ed32eb` and `0c52344`; their branches are kept and pushed. (5) Does not apply: the plan names no real run (T087); nothing under `meta-state/` or `generated/` changed, and the strict state query passed in the workflow's run on `0c52344`. (6) The status line of `spec.md`, and row 002 of `specs/README.md` with its history entry, say **complete** and **converged**, 2026-12-17 |

## Phase 1: Setup

**Purpose**: the branch under the amended constitution, the starting
figures, and the script's own project with its justfile.

- [X] T001 **The operator's word** (say "merge develop into 002"): in
  the linked worktree `.claude/worktrees/002`, on
  `feature/002-inventory`, read the shared tree first
  (`git status --short` lists nothing; `git log --oneline -1`), then
  `git merge develop`. It brings the constitution's amendment
  (`42207e1`, 1.0.0 to 1.0.1, decision D9) onto the branch before any
  code relies on it. Check: the last line of
  `.specify/memory/constitution.md` starts `**Version**: 1.0.1`, and
  `git diff develop -- .specify/memory/constitution.md` prints
  nothing. Nothing is pushed. Record the merge commit
- [X] T002 Record the starting point, before any change, in the linked
  worktree: `git status --short` lists nothing; the start commit; the
  release `.csis-version` pins; `just test` at the root to a log (the
  tree's acceptance tests; time: I don't know how long this will
  take) and its exit; `just config-drift` and its exit. T070 and T086
  are read against these. A result that is not 0 on today's tree is
  recorded as it stands: it is not this work's
- [X] T003 [P] Show FR-011 met by a command, changing nothing:
  `grep -n "002-account-inventory" specs/001-reset-reference-configuration/spec.md`
  shows 001's FR-000 naming this specification, and
  `grep -c "002 (FR-000)" specs/README.md` prints `1` (row 001, "Needs
  first"). Record the line numbers. If either prints nothing, stop and
  tell the operator: the correction is 001's and the index's, and no
  task here makes it
- [X] T004 Create the script's own project in `scripts/pyproject.toml`
  (research R1), touching nothing at the repository's root:
  - Python 3.12 or later;
  - the dependencies `botocore`, pinned to one exact version,
    `google-auth` with its `requests` transport, and `PyYAML`; no
    `boto3`, and no generated Google client at run time;
  - a development group with `pytest`, `ruff`, `pyright` and
    `google-api-python-client`, pinned to one exact version;
  - the package `account_inventory` installed into the environment in
    editable form, so that `python -m account_inventory` resolves from
    any directory;
  - `ruff` and `pyright` configured there, `pyright` failing on any
    error.

  Research R2's figures were measured on botocore 1.44.19; if another
  version is pinned, the record says which. Create
  `scripts/account_inventory/__init__.py` and
  `scripts/tests/__init__.py`. No file carries a licence header:
  `REUSE.toml`'s first annotation covers them
- [X] T005 [P] Write `scripts/Justfile` (decision D1; research R14; the
  constitution's Additional Constraints as amended): the five contract
  targets, run from the root as `just scripts/<target>`.
  - `init`: makes the environment outside the tree
    (`UV_PROJECT_ENVIRONMENT` under the user's cache directory, in a
    directory named for this checkout: reading O), installs the locked
    packages with the development group, is safe to run twice, and
    ends with one line saying the environment is ready and naming its
    directory (quickstart box 2).
  - `build`: `@echo "nothing to build"`.
  - `just` runs every recipe in `scripts/`, the justfile's own
    directory, so each recipe names its paths relative to `scripts/`
    (`./inventory`, `tests`, `.`), never `scripts/…`.
  - `test`: lint (`ruff` over `.`), type-check (`pyright` over `.`, 0
    errors), the fast tests (`tests`, no network), and
    `./inventory catalogue verify --offline`. All four run, and the
    target fails if any failed.
  - `full-test: test`, plus `./inventory catalogue verify`, which
    reads AWS's public reference over the network and touches no
    account.
  - `release: full-test`, then `@echo "nothing to release"`.
  - `test-one *ARGS`: the fast tests named, for working on one file
    (reading N).

  No recipe calls a cloud account. The release's `Justfile` at the
  root is not edited (Principle VI)
- [X] T006 Write `scripts/inventory`, a POSIX `sh` launcher with its
  executable bit set (research R1; after T005, whose environment path
  it repeats). It finds `scripts/` from its own path, sets the same
  `UV_PROJECT_ENVIRONMENT` as T005's recipes, and runs
  `uv run --no-sync --quiet --project scripts python -m
  account_inventory "$@"`. It installs nothing. With no environment it
  prints `refused: the environment is missing; run: just scripts/init`
  on standard error and exits 2 (contracts/cli.md, "Refusals")
- [X] T007 Run `just scripts/init`, the first use of the script's own
  justfile (decision D1). Time: I don't know how long this will take;
  it downloads the pinned packages once from the package index and
  calls no cloud account. It writes `scripts/uv.lock`. Then
  `just test` at the root: the gate now reads `scripts/pyproject.toml`,
  `scripts/Justfile`, `scripts/inventory` and `scripts/uv.lock`. If
  the gate's soft rule refuses a line of the lock (research R1, "Open
  point"), stop and tell the operator: the remedy is an allowance by
  decision in `cfg/_config.yml` (`public_safe.allow`, a `path:` entry
  with its reason), made on the operator's word and followed by
  `just config-drift`; never a bypass of the hook. Record the versions
  the lock pins for `botocore` and `google-api-python-client`, and
  both exits

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: the store and its guards, the outside copy (D7), the
reader of the operator's two files, the terminal's contract, and the
catalogue with its tables. Nothing here calls a cloud.

**⚠️ CRITICAL**: no user story starts before T024.

- [X] T008 Write the synthetic fixtures every test reads, under
  `scripts/tests/fixtures/`, and their helpers in
  `scripts/tests/conftest.py`. Nothing in them comes from an account.
  - A small configuration tree, `scripts/tests/fixtures/tree/`:
    - `cfg/_config.yml` with an `id` holding a capital letter and a
      space (for the mark's rule);
    - `cfg/runtime-builders.yml` with three runtimes: an AWS one on
      account `111122223333`, a Google Cloud one on project
      `example-project`, and an example one on `123456789012` that
      `bootstrap.yaml` does not name;
    - `bootstrap.yaml` with `sections.aws`, `sections.gcp` (its
      `project_number`) and `sections.github`
      (`repository: example-org/example-config`), each `wanted`;
    - a `meta-state/` with one record of each file that T036 maps, and
      a `state-locations.yaml` naming two workspaces;
    - `generated/bootstrap/providers.tf` with a `backend` block.
  - Synthetic OpenTofu state files, named `*.json` and never
    `*.tfstate` (the release's `.gitignore` ignores that name, and the
    gate refuses state by name). They hold `managed` and `data`
    resources of the AWS and the Google providers, and two resources
    of another provider that must be skipped.
  - Canned answers of both clouds: lists of one page and of several, a
    truncated list, one answer for each row of the closed table in
    [contracts/catalogue.md](contracts/catalogue.md), an expired
    session, a throttled call, a `tag:GetResources` answer of several
    pages, and a state file's `GetObject` answer with its entity
    tag.
  - A small service model, a small Service Authorization Reference
    document and a small API description, for T013; the API
    description holds one list method with a query parameter marked
    `required: true` (C6).
  - People only as personas on `example.invalid`; identifiers only as
    the placeholders above.
  - Helpers: a scratch git checkout under `tmp_path` that sets its own
    git identity, holds the tree and ignores `_private`; a builder
    that writes a synthetic take directory by the field names of
    [data-model.md](data-model.md) and the layout of
    [contracts/files.md](contracts/files.md), without importing the
    package; a fake `gh` program; three marker strings (a name, an
    identifier, a tag value) seeded into the synthetic resources for
    T012's leak test.

  Verify: `just scripts/test`. Lint and the type-check pass on the
  helpers; the fast-test leg has no case yet and the catalogue leg has
  no catalogue, both expected until T009 and T021. Then `just test` at
  the root, since the gate reads every fixture

### Tests for the foundations (written first)

- [X] T009 [P] Write first, in `scripts/tests/test_store.py`, the
  store's guards (research R10; contracts/cli.md "What every
  subcommand refuses first"; FR-008, FR-007, SC-006). Each case runs
  in a scratch checkout and asserts the exit code and the fixed
  sentence.
  - Exit 5, `the store is not ignored by git`: `git check-ignore -q`
    on a path in the store does not say ignored.
  - Exit 5, `something under _private is tracked by git`:
    `git ls-files _private` lists a file.
  - Exit 5, `this is a linked worktree; run from the main checkout`.
  - Exit 5, `this is CI; the inventory is never taken in CI`: `CI` or
    `GITHUB_ACTIONS` is set.
  - Exit 5, `generated/account-inventory exists; the store's name is
    taken`.
  - Exit 5, `the repository's root could not be found`:
    `git rev-parse --show-toplevel` gives an empty or a relative path,
    or one that holds no `cfg/_config.yml`.
  - The one write function resolves its target, links followed, and
    refuses a target outside the store: a path through `..`, a
    symbolic link leading out, an absolute path elsewhere.
  - "Files are created for the owner alone."
  - The files `take` writes in a take's directory are created new and
    never opened for writing again. The views contracts/files.md names
    (`to-decide.yaml`, `urgent.json`, `comparison*.json`,
    `findings.json`, `proof.json`) are replaced whole.
  - `README.txt` and `key` are written once and never rewritten.
  - Nothing is deleted: a case reads every module under
    `scripts/account_inventory/` and fails if one calls a function
    that removes a file or a directory.

  Verify: `just scripts/test`; record the new cases failing and
  nothing else
- [X] T010 Write first, in the same `scripts/tests/test_store.py`
  (after T009: one file), the outside copy (decision D7; research
  R10; FR-008).
  - When `decisions.yaml`, `shared.yaml` or the name
    `classified/current` holds changed since the last copy, the three
    are copied to a new directory
    `<copy_to>/<YYYY-MM-DDTHH-MM-SS>/`, files for the owner alone, and
    every earlier copy is still there, unchanged.
  - When none changed, no directory is made.
  - No take, class, comparison or other file of the store is ever in
    a copy: "The inventory itself ... is never copied".
  - "the write function's allow-list holds exactly the store and that
    directory": a third target is refused.
  - `copy_to` "must be absolute and outside every git working tree
    (the script asks `git rev-parse` there and refuses when it
    answers)". A relative one, one inside a working tree and one that
    does not exist (reading F) are each refused, and nothing is
    copied.
  - With no `copy_to`, standard error carries `no outside copy:
    settings.copy_to is not set`, and the command goes on.
  - "the script never restores on its own": no function reads from
    `copy_to` into the store.

  Verify: `just scripts/test`; record the new cases failing
- [X] T011 [P] Write first, in `scripts/tests/test_classify.py`, the
  reading of the operator's two files (data model "Decision", "The
  decisions file's settings", "The operator's list of shared things";
  contracts/files.md; reading A). "The script reads the file and never
  writes it."
  - `decisions.yaml`: "`version`, and every entry's `ref`, `why` and
    `on`, are required. A `ref` is unique in the file. `settings` has
    no `ref`."
  - Five kinds of entry, and no other: `allow`, `unread`, `place`,
    `confirm`, `urgent`.
  - `settings.aws_profile` and `settings.copy_to`, "Both optional"
    (decisions D5 and D7). `copy_to`, "when present, is an absolute
    path outside every git working tree, or the file is refused (exit
    9)".
  - `allow`: `call` is `state-files` or the id of a call on the
    would-bill list (decision D3).
  - `unread`, in its three forms (contracts/files.md; decisions C1a
    and B1 of the analysis), each with `decision: accept`, "the one
    word allowed here", and `reason`, "the reason the take gave,
    exactly":
    - `call` and `regions` (`all` "or a list of regions"); refused
      for the reasons `record-only`, `recorded-not-found` and `state-file-unread`;
    - `resource` in place of `call` and `regions`, accepted only for
      the reasons `record-only`, `recorded-not-found` and `state-file-unread`;
    - `take`, `all_with_reason` and `count`; refused for
      `would-bill`, `record-only`, `recorded-not-found` and
      `state-file-unread` (the count
      itself is T050's).
    An entry that mixes the forms (`call` with `resource`,
    `all_with_reason` with `call`) is refused.
  - `place`: "`class` is one of the five names, written exactly."
    "`teardown` is required for "this configuration's, unrecorded" and
    refused for any other class"; its values are `approved` and
    `not approved`. "A decision cannot place a resource in "this
    configuration's, recorded" or "this configuration's foundation,
    kept": those need a record (SC-002)."
  - `confirm`: `take` and `resource`; or `take`, `all_of_class` and
    `count`, where "`all_of_class` is accepted only for "not this
    configuration's"" (decision D6; the count itself is T061's).
  - `urgent`: `resource`; `rule`, `open-to-the-world` or
    `billing-no-owner`; `decision: noted`, "the one word allowed
    here".
  - `shared.yaml`: `version`; each entry's `ref` (unique), `match`,
    `why` and `on`. "A match is exact: an identifier, or a kind and a
    name. There are no patterns".
  - Refusals, exit 9: `decisions.yaml does not read: line N`;
    `shared.yaml does not read: line N`; `two decisions about the same
    thing: <ref> and <ref>`. A fault with no sentence of its own takes
    the first (reading E).
  - Neither file is ever opened for writing.

  Verify: `just scripts/test`; record the new cases failing
- [X] T012 [P] Write first, in `scripts/tests/test_cli.py`, the
  terminal's contract (contracts/cli.md "Rules every subcommand
  keeps"; research R11; FR-012, FR-013, FR-010).
  - Standard output carries these seven lines, "all seven, in this
    order, and nothing else":
    `this configuration's, recorded: N`,
    `this configuration's foundation, kept: N`,
    `this configuration's, unrecorded: N`, `shared, kept: N`,
    `unread: N`, `unclassified: N`, `differences: N`.
  - "`N` is a whole number." "`differences: -` when there is no
    classified inventory to compare with." "Every `N` is `-` when the
    latest take is unsettled or there is no take".
  - No line on either stream counts "not this configuration's".
  - Standard error carries only the shapes of the contract's table:
    `urgent: N`; `urgent details: <path>`; `to decide: <path>`;
    `comparison: <path>`; `take: <path>`; `take: settled` or
    `take: unsettled: <reason>`; `took: HH:MM:SS`;
    `progress: NN% HH:MM:SS`, "only when standard error is a
    terminal"; `waiting for a session: <aws or gcp>, MM of MM
    minutes`; `stale: N decisions, N shared entries`; `check: passed`
    or `check: failed: <reasons>`; `proof: passed` or
    `proof: failed: <reason>`; `catalogue: matches` or
    `catalogue: differs: <committed file>`;
    `no outside copy: settings.copy_to is not set` (T010; F2 of the
    analysis's plain fixes); `refused: <sentence>`. "Every `<path>` is
    inside the store."
  - The exit codes, exactly: 0 "done; for `check`, passed"; 1 "`check`
    failed"; 2 "the command line is wrong"; 3 "refused: a run of this
    repository's workflow is in progress, or the workflow could not be
    read; no take was started"; 4 "the take ended unsettled"; 5
    "refused: the store"; 6 "refused: acceptance"; 7 "refused: no
    session for a place, or signed in to another account or project";
    8 "`proof` failed"; 9 "refused: the operator's files, or the
    mark"; 70 "a fault in the script".
  - A refusal's sentence is one of the contract's closed list; `<ref>`
    "is the one thing a refusal repeats" from the store.
  - The leak test: with T008's marker strings in a synthetic take, no
    subcommand prints one on either stream. It is extended to each
    subcommand as it is built (T034, T053, T062).
  - A fault inside the script exits 70 and prints no part of a
    resource.
  - The launcher `scripts/inventory` with no environment exits 2 with
    T006's sentence.

  Verify: `just scripts/test`; record the new cases failing
- [X] T013 [P] Write first, in `scripts/tests/test_catalogue.py`, the
  catalogue's derivation over T008's small models (research R2, R3;
  contracts/catalogue.md; FR-002, FR-001; decision D2).
  - AWS: an operation is in the catalogue "when its name starts with
    `List`, `Describe` or `Get`, and its input has no required
    member".
  - Its `send` is `yes` when "every IAM action it is authorised by is
    List or Read in AWS's Service Authorization Reference" (`IsWrite`,
    `IsPermissionManagement` and `IsTaggingOnly` all false);
    `not-proven` when "the reference has no action for it, and no
    override maps one"; `would-bill` when "it is on `would-bill.yaml`";
    `excluded` when "it is on `not-a-listing.yaml`, or an action it
    maps to can write, manage permissions or tag".
  - Where a service gives no operation mapping, the action of the same
    name under the service's prefix is used.
  - `answer_kind` is `resources` unless an override line says
    `scoped`, `offerings`, `history`, `view`, `caller` or `tags`
    (`tags` for `tag:GetResources` alone: decision C4). `setting` is
    decided by rule (the answer's shape has no top-level list).
    "`resources` and `setting` are never written, they are the default
    and the rule".
  - An override line without `why`, `source` and `read_on` is refused.
  - Each entry carries `id`, `scope` (`global`, `regional`, `zonal`,
    `location`), `proof` (its `actions`, and `level`: `List` or
    `Read`), `send`, `answer_kind`, `items_at`, `paging` (`model`,
    `token`, `none`) and `sensitive`.
  - Google Cloud: a method is in the catalogue "when it is named
    `list` or `aggregatedList`, its HTTP method is GET, its path needs
    only the project and at most one location, and it has no required
    query parameter" (C6): a method with a query parameter marked
    `required: true` in the small API description is left out. Every
    stable version of an API is read, and an API with no stable
    version at its newest. For each collection the widest method is kept:
    `aggregatedList`, else `list` with the location wildcard `-`, else
    `list` for each location.
  - `verify --offline` derives both again without the network and
    prints `catalogue: matches`; when a committed file differs it
    prints `catalogue: differs: <committed file>` and exits 1 (reading
    G).
  - The derivation gives the same bytes twice from the same input.

  Verify: `just scripts/test`; record the new cases failing

### Implementation of the foundations

- [X] T014 Build `scripts/account_inventory/store.py`, "the only
  writer" (plan), to T009's cases.
  - The store is `_private/account-inventory/` under the root that
    `git rev-parse --show-toplevel` gives.
  - Its proofs are made "Before the first write of every run".
  - One function makes every write.
  - It writes `README.txt` ("what this directory is; written once by
    the script") and `key` ("random; keys the digests of sensitive
    values").
  - The layout is contracts/files.md's; a take's directory is named by
    its id, `YYYYMMDDTHHMMSSZ`.
  - "The script deletes nothing: it holds no call that removes a file
    or a directory."

  Verify: `just scripts/test`; T009's cases pass
- [X] T015 Add the outside copy to `scripts/account_inventory/store.py`
  (decision D7), to T010's cases. The function is given the directory
  and does not read `decisions.yaml` itself. Verify:
  `just scripts/test`; T010's cases pass
- [X] T016 [P] Build the reader of the operator's two files in
  `scripts/account_inventory/classify.py`, to T011's cases (reading
  A). It parses and checks `decisions.yaml` (its `settings` and its
  five kinds of entry) and `shared.yaml`, hands them back, and opens
  neither for writing. The rules themselves are T055's. Verify:
  `just scripts/test`; T011's cases pass
- [X] T017 Build the terminal's contract in
  `scripts/account_inventory/cli.py`, with
  `scripts/account_inventory/__main__.py` calling it, to T012's cases
  (after T014: it calls the store's proofs).
  - The parser of the eight subcommands of contracts/cli.md: `take`,
    `classify`, `compare`, `accept`, `check`, `proof`,
    `teardown-list`, `catalogue`. A wrong command line exits 2.
  - One function prints the seven lines from the latest take's latest
    classification.
  - One function prints a refusal from the closed list and exits with
    its code.
  - The first refusals, in order: CI, for every subcommand; then, for
    every subcommand but `catalogue`, the store's proofs (reading G).

  Verify: `just scripts/test`; T012's cases pass, but those of
  subcommands not yet built
- [X] T018 [P] Write `scripts/account_inventory/data/not-a-listing.yaml`
  (research R2, rule 4; contracts/catalogue.md), each line with its
  reason: the STS operations that return credentials (`GetSessionToken`
  and its like), `ecr:GetAuthorizationToken`,
  `ecr-public:GetAuthorizationToken`,
  `secretsmanager:GetRandomPassword`, `iot:GetRegistrationCode`. "They
  list nothing, so leaving them out leaves nothing unread." Verify:
  `just scripts/test`, then `just test` at the root
- [X] T019 [P] Write `scripts/account_inventory/data/would-bill.yaml`
  (decision D3; research R2; FR-002). Each entry has `call`, `price`,
  `source` and `read_on`. "A call is here when the service's pricing
  page prices the request itself, whether or not a monthly allowance
  might cover it."
  - `aws:ce:*`: "$0.01 for each request" (read 2026-12-11).
  - `aws:s3:ListBuckets` and `aws:s3:ListDirectoryBuckets`.
  - `state-files`, which "stands for the S3 reads of the state files"
    ($0.0004 per 1,000 GET requests, read 2026-12-11).
  - `gcp:storage.v1:storage.buckets.list` and the Cloud Storage HMAC
    keys' list.
  - The S3 and Cloud Storage list rates are "to confirm at
    implementation": read each public pricing page and write the price
    and the date.
  - On the list for certain (the operator's decision C3 at the
    analysis): the listing calls of KMS, Secrets Manager, SQS, SNS,
    CloudWatch (the metric and dashboard calls) and the Glue Data
    Catalog, each with its pricing page and the date it was read.
  - The file's two lists, `bills` and `not_priced`
    (contracts/catalogue.md); the rest of both is T089's.

  "Nothing on this list is sent unless `decisions.yaml` allows it by
  name." Verify: `just scripts/test`, then `just test` at the root
- [X] T089 Derive the rest of the would-bill list by rule, into
  `scripts/account_inventory/data/would-bill.yaml` (decision C3 of
  the analysis; research R2 "The rest of the list, by rule";
  contracts/catalogue.md "An entry of `would-bill.yaml`"; after T019
  and T021, whose catalogue names the services).
  - First, in `scripts/tests/test_catalogue.py`, the offline test over
    the committed tables: it fails when a service in
    `aws-catalogue.json` or `gcp-catalogue.json` has neither a `bills`
    entry nor a reasoned `not_priced` line ("not priced per request",
    with its source and date). It reads no network. Record it failing.
  - Then, once, with no account and no sign-in, read AWS's public
    Price List bulk offer files: every catalogue service whose offer
    has a priced usage type for API requests (a product for requests
    whose price per unit is above zero) gets a `bills` entry, with the
    offer file as its `source` and the date as `read_on`. Read the
    pricing pages of the Google services in the catalogue the same
    way. Each service that prices no request gets a `not_priced` line
    with its reason. Record how each catalogue service was matched to
    its offer, and the counts of `bills` and `not_priced`. Time: I
    don't know how long this will take.
  - The network work is the implementer's, once; nothing in the
    script or its tests reads a price list.

  Verify: `just scripts/test` (the new test passes; the catalogue leg
  may print `catalogue: differs` until T024 builds the catalogue again
  with these entries), then `just test` at the root
- [X] T020 Build `scripts/account_inventory/catalogue.py`, and the
  `catalogue` subcommand in `scripts/account_inventory/cli.py` (after
  T017: one file), to T013's cases.
  - `catalogue build` "derives the catalogue from the pinned service
    models and API descriptions, reads AWS's public Service
    Authorization Reference for the access levels, and writes the
    committed files".
  - `catalogue verify [--offline]`. "Neither touches an account or the
    store."
  - The entity it builds is the data model's "Listing call":
    - `id`: `aws:<service>:<Operation>` or
      `gcp:<api>.<version>:<method id>`;
    - `scope`: `global`, `regional`, `zonal`, `location`;
    - `proof`: "AWS: the IAM actions and their access level. Google:
      `GET`";
    - `answer_kind`: `resources`, `scoped`, `offerings`, `history`,
      `view`, `caller`, `tags`, `setting`;
    - `parameters`: "only for `scoped`, and to withhold secrets; each
      with its reason";
    - `send`: `yes`, `would-bill`, `not-proven`, `excluded`;
      "`excluded` names the not-a-listing reason";
    - `items_at`: "where the list is in the answer";
    - `identity`: "which member of an item identifies it, when the
      rule of Resource does not find one".
  - "Every entry that is not `resources`, `setting` or `yes` carries a
    written reason."
  - The files are written sorted, so that the same input gives the
    same bytes.

  Verify: `just scripts/test`; T013's cases pass; the recipe's
  catalogue leg still fails until T021
- [X] T021 Run `scripts/inventory catalogue build`. It reads public
  documents over the network (AWS's Service Authorization Reference),
  with no account and no sign-in; time: I don't know how long this
  will take. It writes
  `scripts/account_inventory/data/aws-catalogue.json` and
  `scripts/account_inventory/data/gcp-catalogue.json`. Record, as
  public figures about the clouds' interfaces:
  - the AWS operations and services (research: 2,692 in 383, on
    botocore 1.44.19);
  - how many are `yes`, `not-proven`, `would-bill` and `excluded`;
  - how many are `setting` by rule (research: 304);
  - how many page by `model`, by `token`, and not at all (research:
    1,837 and 391);
  - the Google Cloud methods and APIs (research's floor: 872 in 145).

  A figure that differs from research is recorded with the pinned
  version that gave it; research is not edited here. Then
  `just scripts/test` (the catalogue leg prints `catalogue: matches`)
  and `just test` at the root over the two files; a refusal by the
  gate is handled as in T007
- [X] T022 [P] Write `scripts/account_inventory/data/aws-overrides.yaml`,
  the table of answer kinds (decision D2; research R2 "What an
  answer's items are"; contracts/catalogue.md "An entry of the
  overrides"). Time: I don't know how long this will take; it is some
  four hundred pages of public API reference, read with no account.
  - The default stays the widest: "a call nobody has looked at lists
    resources."
  - The candidates come from `aws-catalogue.json`: the operations
    whose names hold the words that usually mark offerings, histories
    and views (`Offerings`, `History`, `Events`, `Status`, `Types`,
    `Versions`, `Limits`, "and the like": research counted 344), and
    those with an optional owner or scope parameter (research: 59).
    Record the words used and the counts they give.
  - "Each is confirmed against its API reference before it gets a
    line." One that is not confirmed gets no line.
  - A line's `answer_kind` is `scoped`, `offerings`, `history`,
    `view`, `caller` or `tags`. "Every line has `why`, `source` and
    `read_on`."
  - The other keys: `parameters`, `identity`, `global`, `lists_what`
    (for `view`), `action` (for a call the reference does not map,
    "with the page that says so").
  - Lines the design already names: `ec2:DescribeImages` with
    `Owners=self`, `ec2:DescribeSnapshots` with `OwnerIds=self`,
    `iam:ListPolicies` with `Scope=Local` (`scoped`);
    `ec2:DescribeInstanceTypes` (`offerings`);
    `ec2:DescribeSpotPriceHistory` (`history`);
    `ec2:DescribeInstanceStatus` (`view`); `iam:GetUser` (`caller`);
    `tag:GetResources` (`tags`: every page read, joined to the
    resources by ARN, never a resource itself; decision C4);
    `s3:ListBuckets` (`global`); `glue:GetConnections` with
    `HidePassword=true`; `ec2:DescribeRegions` with `AllRegions=true`.

  Verify: `just scripts/test`
- [X] T023 [P] Write `scripts/account_inventory/data/gcp-overrides.yaml`,
  the same table for Google Cloud (decision D2; research R2, R3), with
  the same keys and the same rule: the default is `resources`, and
  each other line has `why`, `source` and `read_on`. The candidates
  come from `gcp-catalogue.json`: the list methods that list what
  Google offers (machine types, disk types, regions, zones, a
  service's `locations`), those that list a history (operations), and
  those that report on things another method lists. Record how the
  candidates were found and their count; research gives no figure for
  them. Time: I don't know how long this will take. Verify:
  `just scripts/test`
- [X] T024 Run `scripts/inventory catalogue build` again, so that both
  catalogues carry T022's and T023's answer kinds and T089's
  would-bill entries. Then the
  checkpoint: `just scripts/test` passes whole;
  `just scripts/full-test` passes (the public reference is read again
  over the network, with no account: `catalogue: matches`);
  `just test` at the root passes over
  `scripts/account_inventory/data/`. Record, for each cloud, how many
  calls there are of each answer kind and of each `send`

**Checkpoint**: the foundations hold, and nothing has called a cloud.

---

## Phase 3: User Story 1 - An operator sees everything in both places (Priority: P1) 🎯 MVP

**Goal**: one command takes the inventory of both places, in every
region, reading only; a take can be proven read-only and set beside
another take.

**Independent Test**: on the synthetic clouds, the inventory is taken
twice with nothing changed and `compare --against` prints
`differences: 0`; every resource the synthetic records name is in it
or is reported; no AWS request is sent but through one of the four
allow-lists, and no Google request but a GET, each written to
`requests.jsonl` (T049). Against the accounts, the same is shown
by the walk (T077 to T079).

### Tests for User Story 1 (written first)

- [X] T025 [P] [US1] Write first, in `scripts/tests/test_outcomes.py`,
  the closed table of answers (contracts/catalogue.md
  "`outcomes.yaml`: the closed table", its one source; research R5;
  FR-002, FR-004, FR-018).
  - One case for each answer that table lists, fed as a canned answer
    and checked for its outcome and for its reason, "written in the
    store exactly" as the table has it.
  - An answer the table does not hold is `unread`, reason
    `unknown-answer`.
  - A Google `SERVICE_DISABLED` whose `metadata.consumer` is this
    project is `answered-empty`, reason `service-not-enabled`; one
    naming any other consumer is `unread`, reason `quota-project`.
  - A Google HTTP 404 on a method's path is `unread`, reason
    `unknown-answer`, with `HTTP 404` as what the cloud said (A1).
  - Each "Held" answer is held and never unread; each "Retried" answer
    is retried.
  - Every line of the file names where its meaning comes from.

  Verify: `just scripts/test`; record the new cases failing
- [X] T026 [P] [US1] Write first, in `scripts/tests/test_places.py`,
  the two places and the sign-in (data model "Place"; research R2
  "Which AWS sign-in a take uses"; decision D5).
  - The fixture tree gives exactly two places, `aws:111122223333` and
    `gcp:example-project`. The runtime on `123456789012` is not one:
    "A place is read only when `bootstrap.yaml` names it **and** a
    runtime declares it."
  - The AWS sign-in is the profile `settings.aws_profile` names; "when
    the setting is absent, the profile the runtime declares". "No
    identity is made for the inventory".
  - "The take records which profile it used (by name, in `_private/`)
    and that the session's account is the declared one (exit 7 if
    not)."
  - Exit 7, `no session: <aws or gcp>`; exit 7, `signed in to another
    account or project: <aws or gcp>`.
  - The probes are `sts:GetCallerIdentity` for AWS and the Service
    Usage list for Google Cloud, "each time with a fresh reading of
    the sign-in cache on disk". "The script never signs in for the
    operator."
  - The AWS probes, and the region read (`account:ListRegions`,
    `ec2:DescribeRegions`), are handed to the guarded sender with the
    allow-list `session-probe` (F1), here a fake that records the
    list it was given; the Google probe to the GET-only sender. No
    probe is sent any other way.
  - The Google project's `number` is read from `bootstrap.yaml`
    (`sections.gcp.project_number`).

  Verify: `just scripts/test`; record the new cases failing
- [X] T027 [P] [US1] Write first, in
  `scripts/tests/test_sender_aws.py`, over botocore's stubber
  (research R2, R13 proof 1; FR-001, FR-002, FR-003; SC-004; decision
  D2).
  - The guarded sender has four allow-lists and no other way out
    (F1; research R2): `catalogue`, `state-files`, `audit-record`,
    `session-probe`. Each request is handed over with the name of one
    list, and is sent only when that list holds it.
  - It refuses, before anything leaves: a write
    (`ec2:TerminateInstances`); an operation outside the committed
    catalogue on the `catalogue` list; a catalogue entry whose `send`
    is `would-bill` and not allowed, `not-proven` or `excluded`; on
    `state-files`, any operation but `s3:GetObject`, and a bucket or
    key the list was not given; on `audit-record`, any operation but
    `cloudtrail:LookupEvents`; on `session-probe`, any operation but
    `sts:GetCallerIdentity`, `account:ListRegions` and
    `ec2:DescribeRegions`. The hook on botocore's request path raises,
    and no request is made.
  - A `would-bill` call that the decisions file allows by name is
    sent.
  - `resources`: every page is read and each item is a resource.
    `scoped`: sent with its parameters. `offerings`, `history`,
    `view`: "the first page, to prove the call answers. They add no
    resource." `caller`: made once. `tags`: every page is read, and
    its items are handed back as marks by ARN, never as resources
    (C4). `setting`: "kept whole, compared, never classified".
  - Paging by the model's description, and by the continuation token
    where the model describes none. An answer that says there is more
    and cannot be followed is `unread`, reason `truncated`: "a partial
    answer is never taken for a whole one".
  - The size tripwire: "A `resources` call that returns more than
    10,000 items in one region is stopped and is unread, reason
    `oversized`". None of its items is kept.
  - A value whose shape is marked `sensitive`, and every member named
    `password`, `secret`, `token`, `userdata`, `credential` or
    `privatekey`, is written only as a digest keyed by the store's
    `key`. The same value gives the same digest in two takes. The
    value itself is in no file.
  - Every request carries the take's id in its user agent, and is
    written, before its answer is read, as one line of the take's
    `requests.jsonl` (C5; data model "Request"): `time`, `place`,
    `region`, `service`, `operation`, `http_method`, `allow_list`,
    `status`, `page`. A refused request is not written. No line holds
    a part of an answer, a header or a credential.
  - An item's `identifier`: "the ARN when the item has one; else the
    member the catalogue names; else the item itself when it is text;
    else a digest of the item, flagged".

  Verify: `just scripts/test`; record the new cases failing
- [X] T028 [P] [US1] Write first, in
  `scripts/tests/test_sender_gcp.py`, over a fake HTTP transport
  (research R3, R4; FR-001, FR-002; SC-004).
  - "it can send GET and nothing else": a POST, PUT, PATCH or DELETE
    handed to the sender raises, and nothing is sent. Nothing is
    enabled.
  - "Every request carries the project as its quota project
    (`x-goog-user-project`)."
  - The widest method: `aggregatedList` where there is one, else
    `list` with `-`, else `list` "once for each location the service's
    own `locations.list` returns".
  - Paging by the page token; a list that cannot be read to its end is
    `unread`, reason `truncated`.
  - "A list answer that names locations it could not reach
    (`unreachable`) leaves those locations unread", reason
    `unreachable-location`.
  - Labels are read as `marks`. The tripwire and the keyed digests
    hold as in T027.
  - Every request is written, before its answer is read, as one line
    of the take's `requests.jsonl` (C5), with `http_method` `GET` and
    `allow_list` `get`; the Service Usage probe too.

  Verify: `just scripts/test`; record the new cases failing
- [X] T029 [P] [US1] Write first, in `scripts/tests/test_sweep.py`,
  the sweep (data model "Region", "Listing-call outcome", "Resource";
  research R4, R5, R12; FR-002, FR-003, FR-004, FR-018; SC-001). The
  clock is injected: no case sleeps.
  - A region's `status` is `on`, `off` or `changing`.
    `ENABLED_BY_DEFAULT` and `ENABLED` are `on`; `DISABLED` is `off`;
    `ENABLING` and `DISABLING` are `changing`. The two readings are
    `account:ListRegions` and `ec2:DescribeRegions` with
    `AllRegions=true`; a region is `off` only when both say so
    (reading K).
  - `on`: "every regional listing call is made there". `off`: "no call
    is sent; every outcome there is `answered-empty`, reason
    `region-not-switched-on`", and the region is among the take's
    limits. `changing`: "every outcome there is `unread`, reason
    `region-changing`".
  - "A region the account lists that the pinned botocore does not know
    is swept all the same".
  - "What belongs to no region is read once"; a call marked `global`
    is made once.
  - Google Cloud: the enabled services are asked first. For a service
    that is not enabled "one call is made", and its answer is the
    reason for all of that service's calls.
  - "Every pair of call and region in the catalogue has exactly one
    final outcome in a settled take" (SC-001). The final outcomes are
    `answered`, `answered-empty`, `unread` and `would-bill` (reading
    I). `reason` is "required for every outcome but `answered`".
    `cloud_said` is "never a resource's data".
  - A session that expires mid-sweep (FR-018): the call is held, the
    sweep pauses, the probe runs once a minute, and standard error
    says `waiting for a session: <aws or gcp>, MM of MM minutes`. When
    the probe answers, the held calls are sent again:
    "`retried-after-expiry` never becomes `unread` because of the
    expiry". When the wait runs out (30 minutes, or `--session-wait`),
    the take stops unsettled, reason `session lost`. "A stopped or
    unsettled take is never continued".
  - `UnrecognizedClientException`, `InvalidClientTokenId` or
    `AuthFailure` in a region that is on: the probe is asked; if it
    answers, the call is tried once more, and a second refusal is
    `unread`, reason `credentials-refused-here`.
  - Throttling: a call still throttled after its retries "is put back
    once, to be tried alone when the sweep is otherwise done; if it
    fails again it is unread, reason "throttled"".
  - `--workers` (default 24) calls in flight, "never more than one for
    one service in one region".
  - The resources' assembly (reading B): tags are read from the item,
    and otherwise by joining the `tags` answer of `tag:GetResources`
    on the ARN (C4): every page of it is read in each region, and none
    of its items becomes a resource. A complete Tagging API answer
    for the region (every page read) that lacks a resource's ARN gives
    it an empty map, "no mark" (C2); `marks` is `not readable` only
    when the item has none and the region's Tagging API answer was not
    read whole. `belongs_to` comes from `parents.yaml`. `bills` is
    `yes`, `no` or `unknown`, from `billing.yaml`: "A kind with no
    entry is `unknown`, never `no`."
  - "The same thing listed by two calls is one resource when both give
    its ARN"; its `kind` is the one whose call id sorts first (reading
    J). A `tags` item with the same ARN changes neither the count of
    resources nor any resource's `kind`.
  - The sweep's own record: its start and end, the time of every call,
    `session_pauses`, `regions`, `limits`, `took`.

  Verify: `just scripts/test`; record the new cases failing
- [X] T030 [P] [US1] Write first, in `scripts/tests/test_ci_guard.py`,
  the CI guard (research R8; FR-017), with T008's fake `gh` named by
  `INVENTORY_GH`.
  - The call is `gh api --method GET
    repos/<owner>/<repo>/actions/runs` with `per_page=100`,
    `GH_PAGER=cat` and prompts off. "`--method GET` is always written
    out". The repository's name is read from `bootstrap.yaml`
    (`sections.github.repository`).
  - A run whose status is `queued`, `in_progress`, `requested`,
    `waiting` or `pending` stops the take before it starts: exit 3,
    `a run of this repository's workflow is in progress`.
  - GitHub cannot be asked at the start: exit 3, `the workflow's runs
    could not be read`; no take is made.
  - At the end, a run whose `created_at` or `run_started_at` "is at or
    after the take's start" marks the take unsettled, reason
    `a workflow run started`. If GitHub cannot be asked at the end:
    unsettled, reason `the workflow could not be read`.
  - Both readings are handed back for the take (`ci_before`,
    `ci_after`).
  - The guard sends nothing but that GET.

  Verify: `just scripts/test`; record the new cases failing
- [X] T031 [P] [US1] Write first, in `scripts/tests/test_records.py`,
  the reading of the records (research R6, R7; FR-006, FR-014, FR-016;
  SC-003; decisions D3, D4, D5, and C1b of the analysis).
  - `meta-state/` is read by `record-fields.yaml`: one synthetic
    record of each mapped file yields its sense, `made` or `used`.
    "Only "made" counts as a record for "this configuration's,
    recorded"." A storage whose state is destroyed is no record. The
    networks and subnets of `runtime-facts.yaml` are `used`.
  - `meta-state/` and `generated/` are never opened for writing
    (Principle IV).
  - Each state file `state-locations.yaml` names is read "with one S3
    `GetObject` on the bucket and key the file gives", handed to the
    guarded sender with the allow-list `state-files` and the buckets
    and keys the records name (reading C, settled), here a fake that
    records the list. The lock object `<key>.tflock` "is neither read
    nor written". No `tofu` runs.
  - The profile is `settings.aws_profile` when it is set, "otherwise
    the one `state-locations.yaml` gives" (decision D5).
  - The reads are made only when the decisions file holds `allow`
    `state-files` (decision D3). Without it each state file is unread,
    reason `would-bill`.
  - The bootstrap root's state (decision D4): its bucket and key are
    read from the `backend` block of
    `generated/bootstrap/providers.tf`, and it is read as a record
    like the others.
  - "A state file is parsed in memory and never written to disk." From
    each resource of the AWS or the Google provider the script keeps
    "its mode (`managed` or `data`), type, address, and the
    identifying attributes on a short list (`id`, `arn`, `self_link`,
    `name`, `bucket`). Every other attribute is dropped."
  - "A `managed` resource is a record in the sense "made"; a `data`
    resource is something the root reads and does not create", in the
    sense `used`: a synthetic Google identity pool, its provider, a
    read service account and an AWS OIDC provider read as data
    sources each come out `used` (C1b).
  - Each state file whose read answers, the bootstrap root's among
    them, is itself a resource (C1b): kind
    `aws:s3:GetObject:state-file`, its ARN as identifier, no region,
    `seen_by` `state-file read`, and `record_ref` its
    `state-locations.yaml` key or the bootstrap `backend` block, in
    the sense `made`. A state file whose read does not answer is no
    resource; it is unread, as below.
  - Resources of any other provider "are counted and dropped unread";
    none of their attributes is in any file.
  - A state file refused or missing is unread, reason
    `state-file-unread`, decided only by an `unread` decision naming
    it by `resource:` (C1a, widened after the analysis). Its entity tag is read again at the end; one
    that moved marks the take unsettled, reason `records moved`.
  - `record_ref` is set on each resource a record names, with the
    sense. A record that names something no call lists enters as a
    resource with `seen_by: record only`, unread, reason
    `record-only`. A recorded resource "of a kind that is listed, and
    that the take did not find, is written as a finding" and counts as
    unread, reason `recorded-not-found` (SC-003).
  - What the declarations name and do not create is read "from, and
    only from": `cfg/runtime-builders.yml` for the runtimes that are
    places; the state backends in `cfg/` a root is bound to;
    `bootstrap.yaml`, "everything a wanted section names";
    `meta-state/runtime-facts.yaml` and every `data` resource in a
    state file. Each is kept with the file and the field that names
    it.
  - The foundation list holds "what a wanted section of
    `bootstrap.yaml` names" and "the state objects themselves (every
    key `state-locations.yaml` names, and the bootstrap root's)", and
    nothing else.

  Verify: `just scripts/test`; record the new cases failing
- [X] T032 [P] [US1] Write first, in `scripts/tests/test_compare.py`,
  the comparison of two takes (data model "Comparison"; research R9;
  FR-007; SC-001).
  - A resource's identity is its `key`,
    `<place>/<region>/<kind>/<identifier>`.
  - `added`: in the newer and not in the older. `removed`: in the
    older and not in the newer.
  - "A resource is changed only when `marks`, `name`, `belongs_to`,
    `creator`, `record_ref` or `bills` differs". Each changed resource
    is listed with which of the six, old and new.
  - A resource whose power state, size or timestamp alone moved is in
    `moved`, with the names of the fields. "`moved` never counts".
  - A `setting` that differs is listed with `moved` (reading Q).
  - `differences` is "added + removed + changed".
  - `catalogue_moved` says "whether the two takes used different
    catalogues".
  - Two takes of the same fixture give `differences` 0.
  - The result is written to `comparison-against-<take-id>.json`.

  Verify: `just scripts/test`; record the new cases failing
- [X] T033 [P] [US1] Write first, in `scripts/tests/test_proof.py`,
  the read-only proof (research R13; contracts/cli.md "`proof`";
  decision D10; FR-001; SC-004).
  - Step 1, the take's own record, `requests.jsonl` (C5). An AWS line
    whose operation is not on the allow-list it names (a catalogue
    operation the take could not send; a state-file read of a bucket
    or key the records do not name; a probe that is not one of the
    three; any line naming `audit-record` in a take):
    `proof: failed: a request outside its allow-list`, exit 8. A
    Google line that is not a GET:
    `proof: failed: a request that is not a GET`, exit 8. A take whose
    lines all pass gives `proof: passed`, with state-file reads and
    probes among them (F1).
  - Step 2, the account's audit record (decision D10).
    `cloudtrail:LookupEvents` is sent through the guarded sender's
    `audit-record` allow-list, which holds exactly that one
    operation; any other handed over with that list raises. `proof`'s
    own requests are written in `proof.json`, in the form of
    `requests.jsonl`, and the take's own files are not rewritten.
  - It asks "in every region that is on, for the events made with the
    access keys the take used, between the take's start and its end:
    every one that carries the take's id in its user agent must be
    read-only".
  - An event of the take that is not read-only:
    `proof: failed: a write in the audit record`, exit 8. The lookup
    refused or unreadable:
    `proof: failed: the audit record could not be read`, exit 8. An
    event without the take's id is not judged.
  - `--wait` (default 15) is "how long `proof` waits after the take's
    end before it looks", by the injected clock. No more than two
    lookups a second for each region.
  - No AWS session: exit 7. Nothing on standard output;
    `proof: passed` and `took:` on standard error; `proof.json` in the
    take's directory.
  - For Google Cloud there is no step 2: "the audit log is read with a
    POST, which the sender cannot send."

  Verify: `just scripts/test`; record the new cases failing
- [X] T034 [P] [US1] Add to `scripts/tests/test_cli.py` the
  subcommands of this story (contracts/cli.md "`take`", "`proof`",
  "`compare`"; data model "Take"; FR-017, FR-012; SC-001).
  - `take` over the synthetic clouds does the contract's steps 1 to 9
    in order.
  - `take.json` holds the data model's "Take": `id` ("its start, in
    UTC, as `YYYYMMDDTHHMMSSZ`"); `started`, `ended`; `state`
    (`settled` or `unsettled`); `unsettled_because` (`a workflow run
    started`, `the workflow could not be read`, `session lost`,
    `records moved`, `interrupted`); `commit` (and whether the tree
    was clean); `versions` ("the script, botocore, the catalogue,
    overrides, would-bill list and outcome table by digest");
    `ci_before`, `ci_after`; `regions`; `session_pauses`;
    `access_keys_used`; `limits`; `took`.
  - "a take with no `ended` is unsettled"; an interrupted take is
    unsettled, reason `interrupted`.
  - Settled: the seven lines, `take: settled`, `took:`, exit 0.
    Unsettled: "nothing on standard output",
    `take: unsettled: <reason>`, exit 4.
  - Exits 3, 5, 7 and 9 happen before a take's directory is made.
  - "A take is never continued. A second `take` makes a new one." No
    later command rewrites a file `take` wrote.
  - `take` copies the operator's files outside when they changed, and
    says the no-copy line when `copy_to` is not set (decision D7).
  - Until T058, a settled take has no classification, and the seven
    lines count every resource as unclassified.
  - `compare --against TAKE-ID` prints the seven lines, "`differences`
    being this comparison's", and `comparison: <path>`. It exits 0
    "whatever the number".
  - The same-twice case: two takes of the same synthetic clouds, then
    `compare --against`: `differences: 0`.
  - The leak test over `take`, `proof` and `compare`.

  Verify: `just scripts/test`; record the new cases failing

### The tables of User Story 1

- [X] T035 [P] [US1] Write
  `scripts/account_inventory/data/outcomes.yaml`, the closed table,
  from its one source, contracts/catalogue.md "`outcomes.yaml`: the
  closed table" (the analysis's finding A1; research R5 gives the
  reasoning; FR-002, FR-004, FR-018). Every row there becomes a line
  here, and nothing else: the answered-and-empty reasons, the unread
  reasons, the answers that are held and the answers that are retried.
  "Reasons are written in the store exactly as" there. Every line
  names where its meaning comes from. A Google HTTP 404 gets no line
  of its own: it is `unknown-answer`, as the table says. The AWS rows
  of `service-not-enabled` start empty: a row enters only with its
  service, its code and its documented sentence. Verify:
  `just scripts/test`, then `just test` at the root
- [X] T036 [P] [US1] Write
  `scripts/account_inventory/data/record-fields.yaml`: which fields of
  which file of `meta-state/` name a cloud resource, and in which
  sense (contracts/catalogue.md "An entry of `record-fields.yaml`";
  research R6; FR-006). Its keys are `file`, `at`, `sense` (`made` or
  `used`), `place_from` and `stands_when`.
  - `made`: "a build in `lineage.yaml`, an instance's current
    generation in `instance-state.yaml`, a storage in `storage.yaml`
    and `storage-state.yaml` whose state is not destroyed".
  - `used`: "the networks and subnets in `runtime-facts.yaml`".
  - `made`, for the state files themselves (decision C1b of the
    analysis): every key `meta-state/state-locations.yaml` names, and
    the bootstrap root's `backend` block in
    `generated/bootstrap/providers.tf`, so that each state file found
    by its read is a record of itself.
  - "`made` ... counts for "this configuration's, recorded". `used`
    ... counts for "shared, kept" and never for "recorded"".
  - "What each file means is the system's own documents; this map
    names fields": read `meta-state/README.md` and the system's
    configuration reference by its public address, and no other
    repository's checkout.
  - A file of `meta-state/` that names no cloud resource gets no line.

  "Getting this wrong would put the account's shared networking on the
  teardown list, so the map has a test for each file" (T031). Verify:
  `just scripts/test`
- [X] T037 [P] [US1] Write
  `scripts/account_inventory/data/parents.yaml`: which field of which
  kind names its parent (contracts/catalogue.md "An entry of
  `parents.yaml`"; research R7 "Things inside things"; FR-003). Its
  keys are `kind`, `field`, `parent_kind` and `direction`
  (`child-names-parent` or `parent-names-child`). The lines the design
  names: "a volume's attachment names its instance; a network
  interface's attachment names its instance; a machine image's block
  devices name its snapshots; a disk's `users` name its instance". A
  kind is written as a Resource's `kind`, for example
  `aws:ec2:DescribeVolumes:Volumes`. Verify: `just scripts/test`
- [X] T038 [P] [US1] Write
  `scripts/account_inventory/data/billing.yaml`: which kinds bill
  (contracts/catalogue.md "An entry of `billing.yaml`"; research R9;
  FR-003). Its keys are `kind`, `bills` (`yes` or `no`), `source` and
  `read_on`. "A kind with no entry is `unknown`, never `no`." It "does
  not look at power state". Start with the kinds the AWS family and
  the Google Cloud family make (machine images and their snapshots,
  instances, volumes, disks, filesystems, buckets), each with its
  public pricing page. No amount is written: the plan delivers whether
  a kind bills, not what it costs. Verify: `just scripts/test`

### Implementation for User Story 1

First block: five modules, none needing another.

- [X] T039 [P] [US1] Build `scripts/account_inventory/outcomes.py` to
  T025's cases (after T035). It reads `outcomes.yaml` and maps an
  answer to the data model's "Listing-call outcome".
  - Fields: `call`; `region`; `outcome`, "exactly one"; `reason`,
    "required for every outcome but `answered`"; `cloud_said`, "the
    error code or status the cloud gave; never a resource's data";
    `pages`, `items`; `attempts`; `retried_after_expiry`; `started`,
    `ended`.
  - `answered`: "the cloud answered; what it listed is in the take".
  - `answered-empty`: "the cloud said nothing of that kind can exist
    there".
  - `unread`: "refused, throttled past its retries, truncated,
    oversized, not proven read-only, region changing, unknown". It
    counts in **unread**.
  - `would-bill`: "not sent; a kind of `unread` whose reason is "would
    bill"". It counts in **unread**, "until the decisions file allows
    the call or accepts it unread".
  - `retried-after-expiry`: "not a final outcome".
  - "An answer not in the closed table is `unread`". "Nothing is
    inferred from wording, except in the rows that name a service's
    own documented sentence."

  Verify: `just scripts/test`; T025's cases pass
- [X] T040 [P] [US1] Build `scripts/account_inventory/places.py` to
  T026's cases (decision D5). The entity is the data model's "Place":
  - `id`: "`aws:<account id>` or `gcp:<project id>`";
  - `cloud`: "`aws` or `gcp`";
  - `declared_by`: "the `bootstrap.yaml` section and the runtime in
    `cfg/runtime-builders.yml` that name it";
  - `number`: "the project number, used to check `SERVICE_DISABLED`
    answers";
  - `signed_in_as`: "what the start-of-take probe answered; kept in
    the take only".

  "The take refuses to start when the signed-in identity belongs to
  another account or project than the declared one." The module also
  holds the choice of the AWS sign-in and the two session probes. It
  sends no request itself: the AWS probes and the region read are
  handed to the guarded sender with the allow-list `session-probe`
  (F1), the Google probe to the GET-only sender; until T044 and T045
  are built, T026's fakes stand for them, and T048 wires the real
  ones.
  Verify: `just scripts/test`; T026's cases pass
- [X] T041 [P] [US1] Build `scripts/account_inventory/ci_guard.py` to
  T030's cases (FR-017). It only reads: one GET, to GitHub, about a
  public repository. Verify: `just scripts/test`; T030's cases pass
- [X] T042 [P] [US1] Build `scripts/account_inventory/records.py` to
  T031's cases (after T036; decisions D3, D4; readings B and C).
  - It reads `meta-state/` by the field map, the state files (and the
    bootstrap root's) by handing `s3:GetObject` to the guarded sender
    with the allow-list `state-files` and the buckets and keys the
    records name (until T044 is built, T031's fake stands for it, and
    T048 wires the real one), and the declarations.
  - Each state file whose read answers becomes a resource with
    `seen_by` `state-file read` and a `made` record of itself (C1b).
  - It hands back what the take writes as `records.json` and
    `declarations.json`: "from each state file its resources' mode,
    type, address and identifying attributes, and nothing else; for
    each state file whether it was read, its entity tag at the start
    and at the end, and how many resources of other providers were
    skipped"; and "what the declarations name and do not create, each
    with the file and field that names it, and the foundation list".
  - It sets each resource's `record_ref`: "the record or state file
    that names it, and in which sense, `made` or `used`".
  - It writes the two findings of T031 (`record-only`,
    `recorded-not-found`).
  - It is given its session; it makes no sign-in.

  Verify: `just scripts/test`; T031's cases pass
- [X] T043 [P] [US1] Build the comparison of two takes in
  `scripts/account_inventory/compare.py`, to T032's cases. The entity
  is the data model's "Comparison":
  - `newer`, `older`: take ids;
  - `added`, `removed`: lists of Resource keys;
  - `changed`: "list of key, and which of the six fields differ, old
    and new";
  - `moved`: "list of key, and the names of the other fields that
    moved"; "kept apart; not differences";
  - `catalogue_moved`: "yes or no";
  - `differences`: "added + removed + changed".

  Verify: `just scripts/test`; T032's cases pass

Second block: after T039 and T040. T044 and T045 together; T046
after both.

- [X] T044 [P] [US1] Build `scripts/account_inventory/sender_aws.py`
  to T027's cases: the guarded sender, with its four allow-lists
  (`catalogue`, `state-files`, `audit-record`, `session-probe`;
  research R2, F1) and no other way out, writing each request it
  sends as one line of the take's `requests.jsonl` (C5; data model
  "Request"); paging; digests. Each item becomes the data model's
  "Resource" (reading B):
  - `key`: "`<place>/<region>/<kind>/<identifier>`; the identity for
    comparing";
  - `place`, `region`: "`region` is `global` when it has none";
  - `kind`: "the call that listed it and the list it was in, for
    example `aws:ec2:DescribeVolumes:Volumes`";
  - `identifier`: as T027 quotes it;
  - `seen_by`: "list of Listing call ids, or `record only`";
  - `name`: "text or none"; `marks`: "map, or `not readable`";
  - `belongs_to`: "Resource key or none"; `creator`: "text or
    `unknown`"; `record_ref`: "text or none"; `bills`: "`yes`, `no`,
    `unknown`";
  - `created`: "time or none", "evidence only";
  - `other`: "every other field of the item, sensitive values as keyed
    digests; kept, not a difference"; `other_digest`: "one digest of
    `other`".

  The sender fills what the item itself gives; `belongs_to`, `bills`,
  the joined marks and `record_ref` are T047's and T042's. "A value
  the model marks sensitive, or whose member name is on the short
  list, is never written; its keyed digest is". The AWS sign-in's own
  requests (botocore asking the sign-in portal for credentials,
  renewing its token) and its credential caches on disk are
  botocore's, not the sender's: they are not in `requests.jsonl`, and
  are a named limit of the proof (research R13), the counterpart of
  the Google token refresh (T045). Verify: `just scripts/test`;
  T027's cases pass
- [X] T045 [P] [US1] Build `scripts/account_inventory/sender_gcp.py`
  to T028's cases: it "sends GET only" (plan), pages, and digests, and
  builds the same "Resource" as T044 from each item, its labels as
  `marks`. Each request it sends is written as one line of the take's
  `requests.jsonl` (C5), with `allow_list` `get`. The one request that
  is not a GET is the token refresh `google-auth` makes to Google's
  sign-in service, "which is not a call to the project"; the sender
  itself has no way to send it, it is not in `requests.jsonl`, and,
  with `google-auth`'s own credential file, it is a named limit of
  the proof (research R13). Verify: `just scripts/test`; T028's cases
  pass
- [X] T046 [US1] Build `scripts/account_inventory/proof.py` to T033's
  cases (decision D10; after T042, whose state-file reads it must
  know, and after T044 and T045, whose request record it reads). Step
  1 reads the take's `requests.jsonl` and checks each line against
  the allow-list it names. Step 2 asks CloudTrail's event history
  through the guarded sender's `audit-record` allow-list, the one
  operation `cloudtrail:LookupEvents`, sent by `proof` alone. It
  writes `proof.json`, with its own requests in the form of
  `requests.jsonl`. Verify: `just scripts/test`; T033's cases pass

Then, in order:

- [X] T047 [US1] Build `scripts/account_inventory/sweep.py` to T029's
  cases (after T044 and T045; readings B, I, J, K): the regions, the
  workers, the wait for a session, the throttling, and the resources'
  assembly. The entity it builds is the data model's "Region":
  - `place`: a Place id;
  - `name`: "the cloud's name for it; `global` for what belongs to no
    region";
  - `status`: "`on`, `off`, `changing`"; "AWS: from the account's own
    list (research R4). Google: always `on`";
  - `status_source`: "the call that said so, and when";
  - `zones`: "list of text, Google only".

  It hands back, for the take: `calls.jsonl`, `empty-answers.jsonl`
  ("the call, the region, the reason from the closed table, and what
  the cloud said"), `unread.jsonl`, `resources.jsonl` and
  `settings.jsonl`. Verify: `just scripts/test`; T029's cases pass
- [X] T048 [US1] Build `take` (steps 1 to 9), `proof` and
  `compare --against` in `scripts/account_inventory/cli.py`, to T034's
  cases (after T017, T020 and every module of this story).
  - `take [--session-wait MINUTES] [--workers N]`: defaults 30 and 24.
  - It writes `takes/<take-id>/` whole, with `take.json` as T034
    quotes it, and its limits in words: "the regions that are off, the
    services that are disabled, the kinds that exist only in an API's
    beta, the calls on the would-bill list that were not made".
  - The sign-in is the one decision D5 chooses; a would-bill call "is
    sent only when the decisions file allows it" (decision D3); the
    outside copy is made after the operator's files are read (decision
    D7).
  - It wires the real senders into `places.py` and `records.py`: the
    probes and the region read through `session-probe`, the state
    files through `state-files` (F1); every request of the take ends
    in its `requests.jsonl`.
  - A take that cannot end settled writes its reason and exits 4.
  - Step 10 is T058's and T065's.

  Verify: `just scripts/test`; T034's cases pass
- [X] T049 [US1] Checkpoint for User Story 1, on synthetic data only:
  `just scripts/test` passes whole, and `just test` at the root
  passes. Record, from the cases of `scripts/tests/test_cli.py`: two
  takes compare to `differences: 0` (SC-001); every recorded resource
  of the fixture is found or reported (SC-003); every AWS request sent
  passed one of the four allow-lists and every Google request was a
  GET, each written to `requests.jsonl`, and a write was refused
  (SC-004). Record the number of cases passed and 0 skipped.
  No cloud account has been called

**Checkpoint**: User Story 1 holds on its own, on synthetic data. It
is not walked against the accounts until every story is built.

---

## Phase 4: User Story 2 - Every resource has a class and a reason (Priority: P1)

**Goal**: every resource of a take is placed in one of five classes,
with one line of evidence, by seven ordered rules and the operator's
two files; urgent findings are counted; specification 001's list can
be derived.

**Independent Test**: over a synthetic take, every resource carries
exactly one class and one line of evidence, and no resource is "this
configuration's" without a record or the operator's decision behind
it (T059). Against the accounts, the walk shows it (T080).

### Tests for User Story 2 (written first)

- [X] T050 [P] [US2] Add to `scripts/tests/test_classify.py` the seven
  rules, in order: "the first that settles a resource gives its class
  and its one line of evidence" (research R7; data model "Class",
  "Evidence"; FR-005, FR-014, FR-016; SC-002; decision D4, and C1a,
  C1b, C2 and B1 of the analysis).
  - Rule 1: "A record in the sense "made" names it (R6), and it is on
    the foundation list": "this configuration's foundation, kept"; the
    evidence names "the record, and the need". A state file found by
    its read, the bootstrap root's among them, is foundation (C1b); so
    are the CI sign-in roles the bootstrap root makes (D4).
  - Rule 2: "A record in the sense "made" names it": "this
    configuration's, recorded"; the evidence names the record.
  - Rule 3: "The declarations name it and do not create it": "shared,
    kept"; the evidence names "the configuration", and the file and
    field. A resource on the foundation list that no record names is
    "shared, kept" by this rule: the Google identity pool, its
    provider, the read service account and the AWS OIDC provider,
    when a state file only reads them as data sources (C1b).
  - Rule 4: "The operator's list of shared things names it": "shared,
    kept"; the evidence names "the operator's list", and the entry.
    The match is exact, by identifier or by kind and name.
  - Rule 5: "It carries this configuration's mark, or a name this
    configuration gives, and no record names it": "proposed: this
    configuration's, unrecorded". Its `status` is `proposed`, it has
    no class, and it counts as unclassified until a `place` decision.
  - Rule 6: "It is a part of another resource and nothing above
    settled it": "its parent's class"; the evidence names "part of"
    and the parent. A part with evidence of its own keeps it.
  - Rule 7: "Nothing links it to this configuration": "not this
    configuration's"; the evidence names "what was looked for and not
    found", and, for a kind the system never makes, that.
  - Marks `not readable` (C2): a resource whose marks are not readable
    and that no rule above settles falls to rule 7, settled, and its
    evidence notes that its marks were not readable. A resource that a
    complete Tagging API answer did not hold has "no mark", the same
    as an empty map.
  - The mark is the tag or label `csis_config` whose value is the `id`
    of `cfg/_config.yml`, "lower-cased, every character outside `a-z`,
    `0-9`, `_` and `-` replaced by `-`, cut to 63 characters".
  - Exit 9, `no recorded resource carries the mark this script
    computed`: "`classify` refuses when recorded resources carry a
    `csis_config` and none of them carries the value it computed".
  - "A name this configuration gives is an exact name from its
    declarations or records". "No other pattern is matched."
  - What the evidence cannot settle is never placed: another
    configuration's `csis_config`; other `csis_` tags and no
    `csis_config`; a record names it and the operator's list calls it
    shared; a record names it and it carries another configuration's
    mark; its parents have different classes.
  - A class is one of five, by its exact name: "this configuration's,
    recorded"; "this configuration's foundation, kept"; "this
    configuration's, unrecorded"; "shared, kept"; "not this
    configuration's".
  - "Every resource has exactly one class and one line of evidence
    once it is `settled`". `status` is `settled`, `proposed`,
    `unconfirmed` or `none`; "`proposed`, `unconfirmed` and `none`
    count as **unclassified**". `rule` is "1 to 7, or `decision`".
  - "No resource is "this configuration's, unrecorded" without a
    decision of the operator behind it; none is "recorded" or
    "foundation" without a record in the sense `made`". A creation
    date and a creator "never place a resource".
  - "A "shared, kept" classification says which of the two placed it:
    the configuration or the operator's list".
  - Decisions: `place` gives the class, with rule `decision`; it "can
    move a recorded resource out, to settle a conflict". An `unread`
    decision by `call` "covers one call, one reason, and the regions
    it names", and no more. A decision or a shared entry that names
    what the latest take does not hold "is reported as stale and has
    no effect". An entry of `shared.yaml` that matches a recorded
    resource "is a conflict; the resource is unclassified until a
    `place` decision settles it".
  - An `unread` decision by `resource` (C1a) stops one resource that
    is unread as `record-only` or `recorded-not-found`, or one state
    file unread as `state-file-unread`, counting in **unread**, and
    no other; an accepted state file makes nothing it would have
    recorded "recorded", and a later take that reads it makes the
    decision stale.
  - The counted `unread` line (B1): `all_with_reason` and `count`
    accept every pair of call and region of the named take left
    unread with that reason, only when `count` equals their number. A
    count one too low and one too high are each refused (exit 9,
    reading E), and the right count accepts them all. It is refused
    for `would-bill`, `record-only`, `recorded-not-found` and
    `state-file-unread`. Beside a
    `call` decision with the same reason in the same take it is a
    refusal, `two decisions about the same thing`. Naming an earlier
    take, it is stale. The refusal prints no count.
  - Each evidence line has one of the data model's ten forms (T055
    lists them).
  - The files written: a new `classes-<n>.jsonl` beside the earlier
    ones; `to-decide.yaml`, "in the shape of `decisions.yaml`", each
    entry with "its `ref` filled in and its `why` empty", listing each
    `record-only` and `recorded-not-found` resource and each
    `state-file-unread` state file as an `unread` entry by
    `resource:` (C1a), and, for each other reason but
    `would-bill`, the counted line with the take and the count filled
    in (B1); `findings.json` with the stale entries.

  Verify: `just scripts/test`; record the new cases failing
- [X] T051 [P] [US2] Write first, in `scripts/tests/test_urgent.py`,
  the urgent findings (data model "Urgent finding"; FR-010).
  - `rule` is `billing-no-owner` or `open-to-the-world`.
  - `billing-no-owner`: "`bills` is `yes`, and the resource has no
    mark at all, no creator, no parent, no record, no declaration and
    no entry in the operator's list". With any one of them present, or
    with `bills` `unknown`, there is no finding.
  - `open-to-the-world`: "a security group or firewall rule that
    admits every address; a machine image marked public; a database
    marked publicly accessible; a role any principal may assume".
  - "A finding counts in N until a decision about it is recorded. The
    script does nothing about the resource."
  - `urgent.json` holds each finding's `resource`, `rule`, `detail`,
    `found_in` and `decision`, "the rules that ran; and what they
    cannot see".
  - The every-address values these cases need are built when the test
    runs, so that no fixture file holds an address the gate would
    refuse.

  Verify: `just scripts/test`; record the new cases failing
- [X] T052 [P] [US2] Write first, in `scripts/tests/test_teardown.py`,
  the derivation of specification 001's list (FR-009; data model
  "Class", "Classified inventory"; reading H), over a synthetic frozen
  classification.
  - The list holds "every "recorded" resource, and the "unrecorded"
    ones whose decision says `teardown: approved`", each "with its
    key, kind, record and parent".
  - "this configuration's foundation, kept" and "shared, kept" are
    never on it.
  - Nor is an "unrecorded" resource marked `not approved`, a resource
    "not this configuration's", or one that is `proposed`,
    `unconfirmed` or `none`.
  - It is derived from the classified inventory "and from nothing
    else": changing the latest take's files does not change it.

  Verify: `just scripts/test`; record the new cases failing
- [X] T053 [P] [US2] Add to `scripts/tests/test_cli.py` the
  subcommand of this story (contracts/cli.md "`classify`", `take` step
  10; FR-010, FR-012).
  - `classify [--take TAKE-ID]` "Makes no call": the synthetic clouds
    record none.
  - It prints the seven lines; `urgent: N`; `urgent details: <path>`
    "when N is above 0"; `to decide: <path>` "when anything awaits the
    operator"; `stale: N decisions, N shared entries` "when entries
    match nothing".
  - Exits: 0; 6 with `the take is unsettled`; 5 and 9 refused.
  - A settled `take` now applies the rules and finds what is urgent
    before it prints.
  - `classify` copies the operator's files outside when they changed
    (decision D7).
  - The leak test over `classify`.

  Verify: `just scripts/test`; record the new cases failing

### The table of User Story 2

- [X] T054 [P] [US2] Write
  `scripts/account_inventory/data/urgent-rules.yaml`
  (contracts/catalogue.md "An entry of `urgent-rules.yaml`"; FR-010):
  the two rules of T051, each `open-to-the-world` line with its `kind`
  and its `when`, and the list `blind` of what the rules cannot see
  ("whether a bucket is public: needs a call with the bucket as
  input"). "`blind` is copied into every take's `urgent.json`". No
  address is written in the file: a `when` is in words. Verify:
  `just scripts/test`, then `just test` at the root

### Implementation for User Story 2

- [X] T055 [P] [US2] Build the seven rules in
  `scripts/account_inventory/classify.py`, to T050's cases (after
  T016: one file; decision D4). A resource's classification is the
  data model's:
  - `resource`: a Resource key;
  - `class`: "one of the five, or none";
  - `status`: "`settled`, `proposed`, `unconfirmed`, `none`";
  - `proposed_class`: "one of the five, or none";
  - `rule`: "1 to 7, or `decision`";
  - `evidence`: "one line";
  - `carried_from`: "take id or none";
  - `teardown`: "`approved`, `not approved`, or none", "only for "this
    configuration's, unrecorded"".

  The evidence line "names its source and a pointer into it; it is
  never a guess". Its ten forms:
  - `record: meta-state/lineage.yaml builds[<n>]`
  - `record: state <workspace> <address>`
  - `… ; needed: bootstrap.yaml sections.aws`
  - `the configuration: cfg/runtime-builders.yml networking.subnets[<n>]`
  - `the operator's list: shared.yaml <ref>`
  - `mark: csis_config is this configuration's`
  - `name: equals declared instance <name>`
  - `part of <key>, which is <class>`
  - `decision: decisions.yaml <ref> of <date>`
  - `no record, mark, name, declaration or list entry; a kind this
    system never makes`

  It applies the decisions as T050 holds them, the `unread` decision
  by `resource` (C1a) and the counted `unread` line (B1) among them,
  and sends a resource whose marks are not readable to rule 7, with
  that noted in its evidence (C2). The rule for the mark's value is
  the system's, written again here (plan, Complexity Tracking); the
  script imports none of the system's code. Verify:
  `just scripts/test`; T050's cases pass
- [X] T056 [P] [US2] Build `scripts/account_inventory/urgent.py` to
  T051's cases (after T054). The entity is the data model's "Urgent
  finding": `resource` (a Resource key); `rule` (`billing-no-owner` or
  `open-to-the-world`); `detail` ("what the rule saw; kept in the
  store only"); `found_in` (a take id); `decision` (a decision's `ref`
  or none). "`urgent: N` is not a public count". Verify:
  `just scripts/test`; T051's cases pass
- [X] T057 [P] [US2] Build the derivation in
  `scripts/account_inventory/teardown.py`, to T052's cases (reading
  H). It reads a frozen classification and hands back the list; its
  subcommand is T065's. Verify: `just scripts/test`; T052's cases pass
- [X] T058 [US2] Build `classify`, and step 10 of `take` as far as the
  rules, the urgent findings and what awaits the operator, in
  `scripts/account_inventory/cli.py`, to T053's cases (after T048 and
  T055 to T057). `classify` reads the take, `decisions.yaml`,
  `shared.yaml` and `classified/`, and writes "a new classification in
  the take's directory beside the earlier ones (`classes-<n>.jsonl`),
  `to-decide.yaml`, `urgent.json`". The comparison with the classified
  inventory is T065's. Verify: `just scripts/test`; T053's cases pass
- [X] T059 [US2] Checkpoint for User Story 2, on synthetic data only:
  `just scripts/test` passes whole, and `just test` at the root
  passes. Record, from the cases of `scripts/tests/test_classify.py`:
  every resource of the synthetic take has exactly one class and one
  line of evidence once settled; 0 resources are "this
  configuration's" without a record or a decision (SC-002); a mark
  alone places nothing. Record the number of cases passed and 0
  skipped

**Checkpoint**: User Stories 1 and 2 hold on synthetic data.

---

## Phase 5: User Story 3 - The inventory is still true when the teardown starts (Priority: P2)

**Goal**: a re-take is set beside the classified inventory; it becomes
the classified inventory only on the operator's word; the check passes
or fails.

**Independent Test**: on the synthetic clouds, a re-take with one
resource added, one removed and one changed is compared in one
command, and the comparison names all three; the added one has no
class until classified; once every one is classified and the re-take
accepted, `check` exits 0 with `differences: 0` (T066). Against the
accounts, the walk shows it (T081, T082, T084).

### Tests for User Story 3 (written first)

- [X] T060 [P] [US3] Add to `scripts/tests/test_compare.py` the
  classified inventory and its acceptance (data model "Classified
  inventory"; research R9 "The acceptance flow"; FR-015, FR-007;
  SC-005).
  - A take set beside the classified inventory gives
    `comparison.json`. "With no classified inventory there is no
    comparison, and the terminal line reads `differences: -`".
  - A re-take with nothing changed reports no difference (scenario 1).
    A resource made since is named as added and has no class (scenario
    2).
  - Acceptance writes `classified/<take-id>/` ("the frozen
    classification and copies of `decisions.yaml` and `shared.yaml` as
    they stood"), "one line more in `classified/history.jsonl`", and
    `classified/current`, "replaced whole, after the new directory is
    complete".
  - "The inventory it replaces is left exactly as it was": every byte
    under the earlier `classified/<take-id>/` is the same afterwards.
    `history.jsonl` "only grows".
  - Refused, exit 6: `the take is unsettled`; `N unclassified, N
    unconfirmed`, with the two numbers (scenario 3); `that is not the
    latest take`.
  - "It changes only by `accept`": no other subcommand writes under
    `classified/`.

  Verify: `just scripts/test`; record the new cases failing
- [X] T061 [P] [US3] Add to `scripts/tests/test_classify.py` what a
  re-take carries over and what the operator confirms (FR-015;
  research R9; decision D6; contracts/files.md).
  - "An unchanged resource keeps its class and evidence";
    `carried_from` names the take it came from.
  - An added resource "has no class until the rules and, where they
    only propose, the operator place it".
  - A changed resource "has the class the rules now give it, held as
    unconfirmed". It counts as unclassified until a `confirm` decision
    names it and the take. A `confirm` that names another take is
    stale.
  - The counted line (decision D6): "`all_of_class` is accepted only
    for "not this configuration's", only for resources whose class by
    the rules did not change, and only when `count` equals the number
    of such resources in that take. A wrong count is a refusal".
  - A count one too low and one too high are each refused (exit 9,
    reading E). The right count confirms them all.
  - A changed resource of any other class is still unconfirmed after
    the line, and so is one whose class by the rules moved.
  - The refusal prints no count of "not this configuration's".

  Verify: `just scripts/test`; record the new cases failing
- [X] T062 [P] [US3] Add to `scripts/tests/test_cli.py` the
  subcommands of this story (contracts/cli.md "`compare`", "`accept`",
  "`check`", "`teardown-list`"; FR-013, FR-009, FR-010, FR-012;
  SC-005).
  - `compare [--take TAKE-ID]` sets a take beside the classified
    inventory and exits 0 "whatever the number: `compare` reports,
    `check` judges".
  - `accept TAKE-ID`: the id is typed out; it prints the seven lines,
    "now with `differences: 0`", and `urgent: N`; it copies the
    operator's files and the pointer outside (decision D7).
  - `check` "Makes no call and writes nothing": the store and the
    outside copy's directory are byte for byte the same afterwards
    (reading D).
  - `check` passes, exit 0, "only when all of these hold": "there is a
    take, and the latest one is settled"; "there is a classified
    inventory"; "`unread`, `unclassified` and `differences` are 0";
    "`urgent` is 0".
  - Otherwise it exits 1 with `check: failed: <reasons>`, "the reasons
    being any of": `no take`; `the latest take is unsettled`; `no
    classified inventory`; `unread`; `unclassified`; `differences`;
    `urgent`. One case for each reason. Exit 5 when refused.
  - The status line is one line with no count and no resource:
    `check: passed`, or `check: failed:` and the reasons by name
    (FR-013; F2). Beside `urgent: N`, it is the only line `check`
    prints beyond the seven.
  - `scripts/inventory check 2>/dev/null` prints exactly the seven
    lines. With no settled take it prints dashes and exits 1.
  - `teardown-list` is "Refused (exit 1, with the check's reasons)
    unless `check` would pass". It writes
    `teardown/teardown-<take-id>.json` and prints the seven lines and
    the path.
  - The whole flow on the synthetic clouds: `take`, `classify`,
    decisions written by the case, `classify`, `accept`, `check` exit
    0. Then a re-take with one resource added, one removed and one
    changed: `check` exits 1, naming `unclassified` and `differences`.
    Then decisions, `classify`, `accept`, `check` exit 0.
  - The leak test over every subcommand.

  Verify: `just scripts/test`; record the new cases failing

### Implementation for User Story 3

- [X] T063 [US3] Add the classified inventory and its acceptance to
  `scripts/account_inventory/compare.py`, to T060's cases (after
  T043: one file). The entity is the data model's "Classified
  inventory":
  - `take`: a take id; `accepted_on`: a time;
  - `replaces`: "Take id or none"; "kept beside it, never overwritten
    (FR-015)";
  - `classification`: "frozen copy"; "every resource `settled`";
  - `decisions`, `shared`: "frozen copies"; "the two files as they
    stood";
  - `counts`: "the seven numbers"; "as printed".

  "A stopped or unsettled take is never continued and never accepted".
  "nothing else resets the differences". Verify: `just scripts/test`;
  T060's cases pass
- [X] T064 [US3] Add to `scripts/account_inventory/classify.py` the
  carrying over of classes, the `unconfirmed` status and the `confirm`
  decisions, the counted line of decision D6 among them, to T061's
  cases (after T055 and T063). Verify: `just scripts/test`; T061's
  cases pass
- [X] T065 [US3] Build `compare` (beside the classified inventory),
  `accept`, `check` and `teardown-list`, and the comparison in step 10
  of `take` and in `classify`, in `scripts/account_inventory/cli.py`,
  to T062's cases (after T058, T063 and T064; readings D and H).
  `check` is the specification's acceptance (FR-013, Principle II).
  `take` and `classify` now print `comparison: <path>` when a
  comparison was written. Verify: `just scripts/test`; T062's cases
  pass
- [X] T066 [US3] Checkpoint for User Story 3, on synthetic data only:
  `just scripts/test` passes whole; `just scripts/full-test` passes
  (network to AWS's public reference; no account); `just test` at the
  root passes. Record, from the whole-flow case of
  `scripts/tests/test_cli.py`: the comparison named the added, the
  removed and the changed resource in one command; `accept` was
  refused while one was unclassified; `check` exited 0 at the end
  (SC-005); the leak test passed for all eight subcommands (FR-012).
  Record the number of cases passed and 0 skipped

**Checkpoint**: all three stories hold on synthetic data. No cloud
account has been called.

---

## Phase 6: Polish & Cross-Cutting Concerns

### What this change makes untrue (Principle X)

- [X] T067 Correct `README.md` (Principle X, rows 1 and 2 of the
  plan's table).
  - Its first line, "This repository is a configuration, not a
    program.", now says that the repository also holds one command of
    its own, under `scripts/`, which is not the release's and never
    runs in CI.
  - "How it is driven" gains one row, for `scripts/`, marked as the
    repository's own: it names `scripts/inventory`,
    `just scripts/test` and this specification. The sentence that the
    parts above it "are the release's byte for byte" stays true of
    those rows.
  - The page says how the inventory is taken, never what one found
    (FR-008).

  Verify: `just test` at the root
- [X] T068 Correct `README.md` (Principle X, row 3; decision D7; after
  T067: one file). Wherever the page calls `_private/` only "the
  private mirror", it now says that `_private/` also holds the account
  inventory, that `just mirror-clean` removes all of `_private/` and
  the inventory with it, and that the operator's hand-written files
  have a copy outside every repository (`settings.copy_to`). The
  places: the `.gitignore` row of "How it is driven"; "Credentials,
  secrets and people"; and the last sentence of "What a run writes
  here", which says the same and which the plan's row does not list.
  The `mirror-clean` recipe is the release's and is not edited.
  Verify: `just test` at the root
- [X] T069 [P] Record what is owed elsewhere and is not made here
  (Principle X, rows 4 and 7), in the Records table of
  `specs/002-account-inventory/tasks.md`, and tell the operator in the
  report.
  - Row 4, owed in cs-image-system: its `docs/GLOSSARY.md` ("mirror":
    "`just mirror-clean` removes it") and its `docs/OPERATIONS.md`
    (the recipes' table: "`mirror-clean` … remove `_private/`") are
    incomplete now that `_private/` holds more than the mirror. The
    change owed: "`mirror-clean` removes what the mirror wrote and
    leaves what else `_private/` holds, or the documents say what else
    it may hold". "To be raised as a reminder or a specification
    there, on the operator's word." No file of another repository is
    changed by this task.
  - Row 7, owed to specification 001's own plan: the edge case of
    `specs/001-reset-reference-configuration/spec.md` that shows
    emptiness on AWS by the mark is corrected there, after this
    specification. It is not edited here.

### Before the walk

- [X] T070 The gate on the finished code, each run to a log: in the
  linked worktree before T074; when it is run again for a fix made
  during the walk (reading M), in the main checkout, on
  `feature/002-inventory`, where that fix is made (F10):
  `just scripts/test` (lint, 0 type errors, every fast test, 0
  skipped, `catalogue: matches`); `just scripts/full-test`
  (network to AWS's public reference; no account); `just test` at the
  root. Then show by commands what this work did not touch:
  - `git diff --stat develop -- Justfile .github CI_SETUP.md .githooks
    .gitignore tfmodules .csis-version` prints nothing (Principle VI);
  - `git diff --stat develop -- cfg groups images instances storages
    generated meta-state` prints nothing, or only an allowance T007
    made on the operator's word (Principles IV and VII);
  - `git ls-files _private | wc -l` prints `0` (FR-008, SC-006);
  - `git status --short` lists only `README.md` and files under
    `scripts/` and `specs/002-account-inventory/`.

  Record each line, and that no task up to here called either cloud
  account
- [X] T071 Run `/speckit-converge 002` after the last implementation
  task (T070), by an independent reader and a refuter (reading M).
  - The reader has not written this code. It reads only, and checks
    against the tree every requirement (FR-001 to FR-018), every
    success criterion, every acceptance scenario, D1 to D10,
    Principles I to X, and each reading in the table above. Its
    searches must find text that is wrapped across lines.
  - The refuter checks each finding before it is appended to
    `specs/002-account-inventory/tasks.md`.
  - Every task it appends is completed, and what it found is recorded.
    Appended tasks all done is the condition met.
  - If an appended task changes code or a committed table, T070 is run
    again and recorded.
- [X] T072 Bring the specification's own records up to date after the
  converge run: the status line of
  `specs/002-account-inventory/spec.md`, and row 002 of
  `specs/README.md` (State `in progress (N of M tasks)` with its date
  and its link; Tasks; Converged ✅ or ❌ from the run; Last converge
  check) with its history entry (the run and what it appended). They
  hold counts of tasks only, and nothing of an inventory. Verify:
  `just test` at the root
- [X] T073 **The operator's word** (say "commit the 002 branch"):
  commit the work on `feature/002-inventory`. A changed file under
  `.specify/` or `.claude/` is added by force (Principle VI). The
  pre-commit hook `.githooks/pre-commit` runs the public-safe gate
  over every staged file and is never bypassed (SC-006). The message
  carries nothing of an inventory. The branch is pushed only if the
  operator says "push the 002 branch". Record the commit
- [X] T074 **The operator's word** (say "move 002 to the main
  checkout"; decision D8, and D2 of the analysis). The walk is made
  "in the main checkout, on `feature/002-inventory`, before the
  merge", and "Never in a worktree, whose `_private/` goes when the
  worktree is removed". Read the shared tree first, in both checkouts
  (`git reflog -5 --date=iso`, `git status --short`); anything that
  is not this work's: stop and ask.
  - First, so that the walk reads the records CI last pushed (D2):
    `git fetch`; in the main checkout, on `develop` (if it is on
    another branch, stop and ask), `git merge --ff-only origin/main`;
    then, in the linked worktree `.claude/worktrees/002`, on
    `feature/002-inventory`, `git merge develop`. A fast-forward that
    is refused, or a merge that stops on a conflict: stop and tell the
    operator. Nothing is pushed.
  - Then, in the linked worktree: `git switch --detach`, which frees
    the branch; the worktree itself is not removed by this task. In
    the main checkout: `git switch feature/002-inventory`.

  Check: box 1 (v2) of `specs/002-account-inventory/quickstart.md`:
  `.git`; nothing changed; `feature/002-inventory`; and its last
  line, `git diff --stat origin/main -- meta-state`, prints nothing.
  Record the commits `develop` and the branch now stand at

### The walk (the operator's)

The operator walks [quickstart.md](quickstart.md) on their local
machine, in the main checkout, on `feature/002-inventory`, before the
merge (decision D8). An agent runs none of these boxes and opens no
file under `_private/`. Three rules hold for the whole walk
(quickstart, "Three things to hold to"): no `just mirror-clean`;
nothing else started while a take runs (no real run, no cycle, no
push); only the seven count lines copied into a record. Each task's
record is written as reading L and the Records section say.

- [X] T075 **The operator's**: walk "Before the first take", boxes 1
  to 6 of `specs/002-account-inventory/quickstart.md`.
  - Box 1 (v2): the main checkout, nothing changed, the branch
    (decision D8), and `git diff --stat origin/main -- meta-state`
    printing nothing (D2 of the analysis).
  - Box 2: `just scripts/init` (time: I don't know how long this will
    take).
  - Box 3: `just scripts/test`. Among its cases are the first of
    research R13's four proofs, by construction: a write and a call
    outside the catalogue are each refused (T027, T028).
  - Box 4: `just test`, the tree's acceptance tests.
  - Box 5: `just preflight` shows a session for each place. It does
    not probe the read-only AWS profile of decision D5 or the Google
    application-default sign-in; if either is wrong, the take's step
    2 refuses with exit 7 (T077), and the operator signs in and takes
    again (the quickstart's note under box 5; F12).
  - Box 6: `just state-query --strict` ends `strict: passed (before)`.
    This is SC-004's "before" and the first half of proof 4. If it
    does not pass, the walk stops: that is settled first, by the
    system's own means.

  Record: the date, boxes 1 to 6 walked and passed. No count is
  printed here
- [X] T076 **The operator's**: walk "Your decisions before the first
  take", boxes 7 and 8 of
  `specs/002-account-inventory/quickstart.md`. Each is a **YOUR
  DECISION**, already answered at planning; the box carries it out.
  - Decision D5, the sign-in: `AWS_RO_PROFILE` is a read-only sign-in
    the operator already holds, or is left empty for the runtime's
    profile. No identity is made for the inventory. If the read-only
    sign-in cannot read the state bucket, the state files come out
    unread (`state-file-unread`) and nothing can be "recorded": the
    operator then decides and takes again.
  - Decision D7, the outside copy: `COPY_TO` is an absolute directory
    outside every repository; the default is
    `$HOME/.local/share/csis-account-inventory`.
  - Decision D3, the reads that bill: box 7 writes the `allow` entry
    for `state-files`. The bucket listings are left out of the first
    take and decided from its list (T080). Cost Explorer is never
    allowed.
  - Box 8: `shared.yaml`; the default is to start with an empty list.
  - Each box's last line starts `.gitignore:25:_private`.

  Record: the date, boxes 7 and 8 walked and passed, and that D3, D5
  and D7 were carried out; never the profile's name or the directory
- [X] T077 **The operator's**: walk "The first take", box 9 of
  `specs/002-account-inventory/quickstart.md`: `scripts/inventory
  take`. Time: I don't know how long this will take; by arithmetic it
  is between a quarter of an hour and two hours, and this take
  measures it (research R12). If the AWS session ends, the take waits
  up to 30 minutes for it (FR-018).
  - Check: the seven count lines, and `take: settled`.
  - `refused: a run of this repository's workflow is in progress`:
    wait for CI, then run the box again (FR-017).
  - `take: unsettled: …`: run the box again; a take is never
    continued.
  - `urgent: N` above 0: the operator reads the file it names now.
    What is done about it is the operator's decision and no part of
    this walk (FR-010).

  Record: the date, box 9 walked, `take: settled`, and the seven count
  lines (FR-002, FR-017, SC-001's first half)
- [X] T078 **The operator's**: walk "The read-only proof (SC-004)",
  boxes 10 and 11 of `specs/002-account-inventory/quickstart.md`.
  - Box 10: `scripts/inventory proof`. Time: at least 15 minutes (it
    waits that long for AWS's audit record); beyond that I don't know
    how long this will take. Check: `proof: passed`.
  - Box 11: `just state-query --strict` ends `strict: passed (after)`.
  - With these, the four proofs of research R13 are shown: (1) by
    construction, box 3 (T075); (2) by the take's own record and (3)
    by the account's audit record through the one-operation allow-list
    (decision D10), both box 10; (4) by the system's own query, boxes
    6 and 11.
  - For Google Cloud, proof 3 has no equal part; proofs 1, 2 and 4
    stand for it.

  Record: the date, boxes 10 and 11 walked and passed, the four proofs
  named. No count is printed here (FR-001, SC-004)
- [X] T079 **The operator's**: walk "The same-twice test (SC-001)",
  boxes 12 and 13 of `specs/002-account-inventory/quickstart.md`: a
  second take with nothing changed and no run of CI during either
  (time: about what the first take's `took:` line said), then
  `compare --against`. Check: `take: settled`, then `differences: 0`.
  - If it is not 0 because other work changed something, a third take
    should agree with the second.
  - If one kind of call answers differently every time, that is "a
    fault in the catalogue's table of answer kinds", "to be fixed
    before going on" (decision D2). The fix is a new task appended
    here, made in the main checkout, on `feature/002-inventory` (the
    linked worktree is detached since T074; F10): one reasoned line in
    `aws-overrides.yaml` or `gcp-overrides.yaml`, naming the call by
    its id (which is public) and nothing of what it answered; then
    T070 there, a converge run over the change (reading M), a commit
    on the operator's word, and box 12 again.

  Record: the date, boxes 12 and 13 walked, and the seven count lines
  with `differences: 0` (SC-001)
- [X] T080 **The operator's**: walk "Classify, and your decisions",
  boxes 14 and 15 of `specs/002-account-inventory/quickstart.md`. The
  decisions are the operator's, one at a time, written by the operator
  into `decisions.yaml` and `shared.yaml`.
  - Each unread call: `decision: accept` with the reason, or, for a
    `would-bill` call, an `allow` entry. Decision D3's second half:
    allow the two bucket listings; never allow Cost Explorer (its
    calls are accepted as unread).
  - Each resource the rules could only propose: its class, and for
    "this configuration's, unrecorded" whether `teardown` is
    `approved`. The default is `not approved`.
  - Each urgent finding: `decision: noted`. There is no default.
  - Shared things the configuration does not name go in
    `shared.yaml`.
  - If a would-bill call was allowed, box 12 is run once more first,
    so that a take makes the call.
  - Check: `unread: 0`, `unclassified: 0` and `urgent: 0`.

  Record: the date, boxes 14 and 15 walked, and the seven count lines
  (FR-004, FR-005, FR-010, SC-002, SC-003); never the `urgent:` line,
  a `ref` or a `why`
- [X] T081 **The operator's**: walk "Accept", boxes 16 and 17 of
  `specs/002-account-inventory/quickstart.md`. **YOUR DECISION**:
  accept this take as the classified inventory, the one specification
  001 starts from. The default: accept only when box 15 showed three
  zeros. The take's id is typed out. Check: the seven lines, with
  `differences: 0`; `refused: N unclassified, N unconfirmed` sends the
  walk back to box 14. Record: the date, boxes 16 and 17 walked, and
  the seven count lines (FR-015); never the take's id
- [X] T082 **The operator's**: walk "The acceptance", boxes 18 to 21
  of `specs/002-account-inventory/quickstart.md`. This is the
  specification's acceptance (FR-013; Principle II).
  - Box 18: `scripts/inventory check && echo "check: exit 0"`. Check:
    `check: passed` and `check: exit 0`, with `unread: 0`,
    `unclassified: 0`, `differences: 0` and `urgent: 0`.
  - Box 19: `just state-query --strict` ends `strict: passed (at the
    end)`. With boxes 6 and 11, the strict state query passed before
    and after (SC-004).
  - Box 20: `git status --short` lists nothing of the inventory, and
    `git ls-files _private | wc -l` prints `0` (SC-006).
  - Box 21 (v2), whose last line is
    `scripts/inventory check 2>/dev/null; echo "check: exit $?"`,
    prints exactly seven count lines, then `check: exit 0` (F11).

  Record: the date, boxes 18 to 21 walked, `check` exit 0, the strict
  state query passed, and box 21's seven count lines, which are the
  record, with its `check: exit 0` (FR-012, SC-005)
- [X] T083 **The operator's**: walk "The list for specification 001",
  box 22 of `specs/002-account-inventory/quickstart.md`:
  `scripts/inventory teardown-list`. Check: the seven lines, and the
  path of the list under `_private/`. The list is read on the
  operator's local machine and has no committed copy (FR-009). Record:
  the date, box 22 walked, and the seven count lines; never the path
- [X] T084 **The operator's**: walk "Later: the re-take before each
  destructive run of 001", boxes 1 to 4 of 4 of
  `specs/002-account-inventory/quickstart.md`, once now (reading P).
  **YOUR DECISION**: walk it now, which is the default, since it is
  what shows User Story 3 and SC-005 against the accounts; or leave it
  to specification 001's first destructive run.
  - Box 1: a take (time: about what the first take's `took:` line
    said). If `differences`, `unread`, `unclassified` and `urgent` are
    0, go to box 4.
  - Otherwise each new resource is placed, and each changed one is
    confirmed or placed again. Decision D6: changed resources are
    confirmed one at a time, except those that were and stay "not this
    configuration's", which one line may confirm by stating their
    count.
  - Box 2: `classify`. Box 3: `accept`, after reading the comparison.
    Box 4: `scripts/inventory check && echo "check: exit 0"`.

  Record: the date, the boxes walked and box 4's seven count lines
  (FR-007, FR-015, SC-005); or, if it is left to 001, that it does not
  apply here and why

### Done (the constitution's six points)

- [X] T085 **The operator's word** (say "merge 002", or "merge and
  push 002"): squash-merge `feature/002-inventory` into `develop`,
  with the branch kept (point 4).
  - First, on the operator's word, commit the walk's records in
    `specs/002-account-inventory/tasks.md` on the branch.
  - `git fetch`; `develop` catches up from `origin/main` by
    fast-forward only before anything is committed on it (the
    constitution).
  - `git flow feature finish 002-inventory --squash --keep
    --squash-message "<message>"`, with `--push` only for "merge and
    push 002". Check `git flow version` first: it must be
    git-flow-next. Never `--no-squash` or `--no-keep`.
  - If the squash stops on a conflict, use the manual fallback, not
    the continue: `git checkout develop`, `git merge --squash
    feature/002-inventory`, `git commit`.
  - `git diff develop feature/002-inventory` prints nothing.
  - The branch is never deleted. With "merge and push 002", `develop`
    and the branch are pushed; `main` is not.
  - The message: the outcome, then `---`, then the plan as it ended,
    then the trailer. Of the inventory it carries only the seven count
    lines.
  - No take is running when anything is pushed (FR-017).

  Record the squash commit
- [X] T086 After the merge, on `develop` in the main checkout:
  `just test` at the root and `just config-drift` both exit 0 (the
  constitution: the drift check passes on every commit of `develop`),
  read against T002's figures. If `develop` was pushed, its CI run in
  `.github/workflows/ci.yml` is read to each job's summary: every step
  ran, and a skipped step is a failed check. Then **the operator**
  runs box 21 (v2) once more from `develop`: the seven count lines
  equal T082's and the last line is `check: exit 0`, which shows the
  store is where specification 001 will look for it (decision D8).
  Record each exit, the run, the seven lines and the exit line
- [X] T087 Record, in the Records table of
  `specs/002-account-inventory/tasks.md`, that point 5 of the
  definition of done does not apply: the plan "names **no real run**.
  A take reads both places and writes no record of the system". No
  bake, cycle or release was made; `meta-state/` and `generated/` are
  as they were (T070, T086); `just state-query --strict` passed
  before, after and at the end of the walk (T075, T078, T082)
- [X] T088 The definition of done (constitution 1.0.1, Development
  Workflow), each point shown by a command or a record:
  - (1) every task here is checked and has its record;
  - (2) `/speckit-converge` was run after the last implementation, and
    every task it appended is done (T071);
  - (3) the acceptance was run at the end and passed, the quickstart
    walked step by step and each result recorded (T075 to T084);
  - (4) the branch is squash-merged into `develop` and kept (T085);
  - (5) does not apply (T087);
  - (6) the status line of `specs/002-account-inventory/spec.md`, and
    row 002 of `specs/README.md` with its history entry, say
    **complete**, with the date.

  In `specs/README.md`: State `complete <date>`, linked to the entry,
  and the link checked to land; Tasks; Converged and Last converge
  check from the last run; Pin, the release `.csis-version` named
  during the walk. In the history entry, `complete` becomes the first
  bullet and the earlier states move down. These are committed on
  `develop` only on the operator's word (say "commit the 002
  records"), and before that commit `develop` catches up: `git fetch`,
  then, on `develop`, `git merge --ff-only origin/main` (constitution
  1.0.1, Additional Constraints); a refused fast-forward: stop and
  tell the operator. Tell the operator that specification 001's
  FR-000 is now met

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: T001 first, on the operator's word. T002 after
  it, with T003 beside it. T004, with T005 beside it; T006 after T005
  (it repeats T005's environment path). T007 after T004 to T006.
- **Foundational (Phase 2)**: T008 first. Then the tests T009, T011,
  T012 and T013 in parallel; T010 after T009 (one file). Then T014,
  T015 (one file), with T016 beside them; T017 after T014; T018 and
  T019 at any time after T008; T020 after T013 and T017 to T019; T021
  after T020; T022, T023 and T089 after T021 (T089 also after T019:
  one file); T024 last. Every story waits for T024.
- **User Story 1 (Phase 3)**: after T024. The tests T025 to T034 and
  the tables T035 to T038 in parallel. Then T039 to T043 in parallel;
  then T044 and T045 in parallel; then T046, T047, T048, T049 in
  order (T046 reads the request record T044 and T045 write).
- **User Story 2 (Phase 4)**: after T049. The tests T050 to T053 and
  the table T054 in parallel; then T055 to T057 in parallel; then
  T058, T059.
- **User Story 3 (Phase 5)**: after T059. The tests T060 to T062 in
  parallel; then T063, T064, T065, T066 in order.
- **Polish (Phase 6)**: T067, then T068 (one file), with T069 beside
  them. Then T070, T071, T072, T073, T074 in order. Then the walk,
  T075 to T084, in order. Then T085, T086, T087, T088 in order.

### User Story Dependencies

- **User Story 1 (P1)**: needs only the foundations.
- **User Story 2 (P1)**: reads the files a take writes. Its modules
  (`classify.py`, `urgent.py`, `teardown.py`) and their tests can be
  written beside User Story 1's, over T008's synthetic takes. Its
  subcommand (T053, T058) waits for T048, because `cli.py` and
  `test_cli.py` are shared by all three stories.
- **User Story 3 (P2)**: needs the two-take comparison of User Story 1
  (T043) and the rules of User Story 2 (T055). Its subcommands wait
  for T058.

### Within Each User Story

- A test task is written, and seen to fail, before the module it
  guards.
- A table is written before the module that reads it.
- Modules before the subcommands in `cli.py` that call them.
- The checkpoint is the last task of the story.

### Why the converge run comes before the walk

The constitution asks that `/speckit-converge` run after the last
implementation, and that the acceptance be run at the end. The walk is
hours of the operator's time and is the acceptance. So the converge
run (T071) and every task it appends come first, and the operator
walks the converged code. If the walk itself leads to a change of code
or of a committed table (T079), T070 and a converge run over that
change follow before the merge (reading M).

### Parallel Opportunities

- T003 beside T002; T005 beside T004 (T006 waits for T005).
- T009, T011, T012, T013: four test files. T018 and T019: two tables.
  T022, T023 and T089: the two tables of answer kinds, and the
  would-bill list derived by rule.
- T025 to T034: ten test files. T035 to T038: four tables.
- T039 to T043: five modules. T044 and T045: two modules (T046 after
  them).
- T050 to T053: four test files, and T054. T055 to T057: three
  modules.
- T060 to T062: three test files.
- T069 beside T067 and T068.

---

## Parallel Example: User Story 1

```text
# The tests of User Story 1, together (ten files):
Task: "T025 the closed table of answers in scripts/tests/test_outcomes.py"
Task: "T026 the two places and the sign-in in scripts/tests/test_places.py"
Task: "T027 the AWS sender in scripts/tests/test_sender_aws.py"
Task: "T028 the Google Cloud sender in scripts/tests/test_sender_gcp.py"
Task: "T029 the sweep in scripts/tests/test_sweep.py"
Task: "T030 the CI guard in scripts/tests/test_ci_guard.py"
Task: "T031 the records in scripts/tests/test_records.py"
Task: "T032 the comparison of two takes in scripts/tests/test_compare.py"
Task: "T033 the read-only proof in scripts/tests/test_proof.py"
Task: "T034 take, proof and compare in scripts/tests/test_cli.py"

# The four tables, together:
Task: "T035 scripts/account_inventory/data/outcomes.yaml"
Task: "T036 scripts/account_inventory/data/record-fields.yaml"
Task: "T037 scripts/account_inventory/data/parents.yaml"
Task: "T038 scripts/account_inventory/data/billing.yaml"

# Then the first block of modules, together:
Task: "T039 scripts/account_inventory/outcomes.py"
Task: "T040 scripts/account_inventory/places.py"
Task: "T041 scripts/account_inventory/ci_guard.py"
Task: "T042 scripts/account_inventory/records.py"
Task: "T043 scripts/account_inventory/compare.py"

# Then the second block, together:
Task: "T044 scripts/account_inventory/sender_aws.py"
Task: "T045 scripts/account_inventory/sender_gcp.py"

# Then T046 (scripts/account_inventory/proof.py), which reads the
# request record both senders write; then T047, T048, T049 in order.
```

## Parallel Example: User Story 2

```text
# The tests and the table of User Story 2, together:
Task: "T050 the seven rules in scripts/tests/test_classify.py"
Task: "T051 the urgent findings in scripts/tests/test_urgent.py"
Task: "T052 the teardown list in scripts/tests/test_teardown.py"
Task: "T053 classify in scripts/tests/test_cli.py"
Task: "T054 scripts/account_inventory/data/urgent-rules.yaml"

# Then the three modules, together:
Task: "T055 the rules in scripts/account_inventory/classify.py"
Task: "T056 scripts/account_inventory/urgent.py"
Task: "T057 scripts/account_inventory/teardown.py"
```

## Parallel Example: User Story 3

```text
# The tests of User Story 3, together (three files):
Task: "T060 the classified inventory in scripts/tests/test_compare.py"
Task: "T061 carry-over and confirmation in scripts/tests/test_classify.py"
Task: "T062 compare, accept, check, teardown-list in scripts/tests/test_cli.py"

# The modules follow in order: T063, T064, T065 (each needs the last).
```

---

## Implementation Strategy

### MVP First (Setup, Foundational and User Story 1)

1. Phase 1: the branch under constitution 1.0.1, the project and its
   justfile.
2. Phase 2: the store, the outside copy, the operator's files, the
   terminal's contract, the catalogue and its tables.
3. Phase 3: `take`, `proof` and `compare --against`.
4. **Stop and validate** at T049, on synthetic data: two takes agree,
   and nothing but a read can be sent.

The MVP is not walked against the accounts. A take with no classes
would count every resource as unclassified, and the plan keeps both
accounts untouched until the walk.

### Incremental Delivery

1. Setup and Foundational: the foundations hold, the would-bill list
   derived by rule among them (T089, T024).
2. User Story 1: everything is listed (T049).
3. User Story 2: everything has a class and a reason (T059).
4. User Story 3: a re-take is compared, accepted and checked (T066).
5. What the change makes untrue, the gate, the converge run, the
   commit.
6. The operator's walk, then the merge and the definition of done.

### Parallel Team Strategy

After T024, one worker can take User Story 1's modules while another
writes User Story 2's three modules and their tests over the synthetic
takes. `cli.py` and `test_cli.py` are single files: the subcommands
are built in story order, by one worker at a time.

---

## Coverage

Every requirement, success criterion and decision, and the tasks that
build or show it.

| Requirement | Tasks |
| --- | --- |
| FR-001 reads only, switches nothing on; the four allow-lists and the request record | T013, T026, T027, T028, T031, T033, T040, T042, T044, T045, T046, T078 |
| FR-002 every listing call, every region; answers by kind; would-bill | T013, T018 to T025, T027 to T029, T035, T039, T044, T045, T047, T077, T089 |
| FR-003 what every resource carries | T027, T029, T037, T038, T042, T044, T045, T047 |
| FR-004 unread is named and decided | T011, T025, T029, T035, T039, T050, T055, T080 |
| FR-005 five classes, each with evidence | T050, T055, T059, T080 |
| FR-006 the records, read without a lock | T031, T036, T042, T080 |
| FR-007 one command; six fields; own script; never in CI | T006, T009, T032, T043, T060, T063, T084 |
| FR-008 nothing committed; the outside copy | T009, T010, T014, T015, T067, T068, T070, T082 |
| FR-009 specification 001's list | T052, T057, T062, T065, T083 |
| FR-010 urgent findings | T012, T051, T053, T054, T056, T058, T062, T077, T080 |
| FR-011 001 names this specification | T003 |
| FR-012 public records carry only the counts | T012, T017, T034, T053, T062, T066, T082, the Records section |
| FR-013 the check, and its one status line | T012, T062, T065, T082 |
| FR-014 "shared, kept" on two pieces of evidence | T011, T031, T042, T050, T055 |
| FR-015 acceptance on the operator's word | T060, T061, T063, T064, T081, T084 |
| FR-016 the foundation class; state files as records of themselves | T031, T036, T042, T050, T055 |
| FR-017 no take while CI runs | T030, T034, T041, T048, T077, T085 |
| FR-018 an expired sign-in is waited for | T025, T029, T035, T047, T077 |
| SC-001 every call answered or unread; the same twice | T029, T032, T034, T047, T049, T077, T079 |
| SC-002 one class and its evidence; none without a record or a decision | T011, T050, T055, T059, T080 |
| SC-003 every recorded resource found or reported | T031, T042, T049, T080 |
| SC-004 nothing changed; the strict state query before and after | T027, T028, T033, T046, T049, T075, T078, T082 |
| SC-005 compared in one command; the check exits 0 | T060, T062, T066, T082, T084 |
| SC-006 nothing of the inventory in a commit; the gate; counts only | T009, T070, T073, T082, T085, the Records section |

| Decision | Tasks |
| --- | --- |
| D1 `scripts/Justfile`, `just scripts/test` | T005, T007 |
| D2 the answer-kind table, the size tripwire, the same-twice test | T013, T022, T023, T024, T027, T028, T044, T079 |
| D3 the state-file allowance and the would-bill list | T011, T019, T031, T042, T048, T076, T080, T089 |
| D4 the bootstrap root's state as a record | T031, T042, T050, T055 |
| D5 the `settings.aws_profile` sign-in | T011, T026, T031, T040, T048, T076 |
| D6 the counted bulk confirmation | T011, T061, T064, T084 |
| D7 the outside copy, `settings.copy_to`, with its guards | T010, T011, T015, T034, T048, T053, T062, T068, T076 |
| D8 the walk in the main checkout, before the merge | T074, T075, T086 |
| D9 the constitution at 1.0.1 before the code | T001 |
| D10 the CloudTrail proof and its one-operation allow-list | T033, T046, T078 |

| Answer to the analysis | Tasks |
| --- | --- |
| C1a an `unread` decision by `resource` for `record-only` and `recorded-not-found`, widened after the analysis to `state-file-unread` | T011, T031, T050, T055 |
| C1b, F3 state files as `made` records of themselves; data sources "shared, kept" | T031, T036, T042, T050, T055 |
| C2 marks not readable fall to rule 7; a complete Tagging answer without the ARN is "no mark" | T029, T050, T055 |
| C3 the would-bill list: six services for certain, the rest by rule, and its offline test | T019, T089, T024 |
| B1 the counted `unread` line, never for `would-bill` | T011, T050, T055 |
| C4 the answer kind `tags` for `tag:GetResources` | T013, T020, T022, T027, T029, T044, T047 |
| D2 `develop` caught up and merged before the walk; box 1's check against `origin/main` | T074, T075 |
| F2 the check's one status line | T012, T062 |

| Principle X (plan's rows) | Tasks |
| --- | --- |
| Rows 1 to 3: `README.md` | T067, T068 |
| Row 4: cs-image-system's documents on `mirror-clean`, owed | T069 |
| Rows 5 and 6: the constitution's two sentences | T001 |
| Row 7: specification 001's edge case, owed to 001's plan | T069 |

| Definition of done | Tasks |
| --- | --- |
| 1 every task checked and recorded | the Records section, T088 |
| 2 `/speckit-converge` after the last implementation | T071 |
| 3 the acceptance run at the end, the quickstart walked | T075 to T084 |
| 4 squash-merged into `develop`, the branch kept | T085 |
| 5 real runs: none named, recorded as not applying | T087 |
| 6 status line and index say complete, with the date | T088 |

---

## Notes

- **Nothing is committed or pushed except on the operator's word.**
  The tasks that commit, push, merge or move a branch are T001, T073,
  T074, T085 and T088, each with the words to say. T074 and T088
  first bring `develop` up to `origin/main` by fast-forward only.
- No task before the walk calls either cloud account. The takes, the
  proof and the strict state query are the operator's (T075 to T084).
- The root's `just full-test` is not in the plan and is not a task
  here: it reads both clouds and writes a modification-test record,
  and this change moves no declaration. The script's own
  `just scripts/full-test` and the root's `just test` are the checks.
  To add it after the merge, say "add the root full-test to 002".
- Tasks marked [P] are in different files and wait for nothing
  unfinished.
- A story label ties a task to its user story; only story phases carry
  one.
- A test is seen to fail before the module that makes it pass.
- A task's record never holds what an inventory found, beyond the
  seven count lines.
- A fault found in a design file is reported, not fixed, by these
  tasks.

## Phase 7: Convergence

Appended 2026-12-12 by T071's converge run: an independent reader that did
not write the code, then a refuter that checked each finding (13 found, 12
stood, R13 refuted). Each task names the reader's finding.

- [X] T090 CRITICAL: let botocore's own nested requests pass the AWS guard
  as the calls they are, so that a take never ends in a fault, per US1/AC1,
  SC-001, FR-002 and contracts/cli.md "`take`" exits (contradicts; R1). The
  five catalogue calls that need endpoint discovery
  (`timestream-query:DescribeAccountSettings`, `ListScheduledQueries`;
  `timestream-write:ListBatchLoadTasks`, `ListDatabases`, `ListTables`)
  make botocore send `DescribeEndpoints` from inside the call, which
  `AwsSender._guard` refuses as "not handed to the sender", and nothing
  catches `SendRefused`: every real take exits 70 with no `take.json`.
  Let the nested `DescribeEndpoints` (a catalogue `send: yes` call) pass
  and write its own `requests.jsonl` line; turn any other `SendRefused`
  raised inside a call into that call's recorded outcome, never a fault;
  write no `requests.jsonl` line for a request that was not sent; and test
  it on a real botocore client with discovery left on (not the Stubber),
  with nothing leaving the machine. Look at S3's redirect `HeadBucket` the
  same way
- [X] T091 Join a record to a resource only within the record's own place
  and by what the record's field can name, per FR-009, SC-002, SC-003,
  research R7 ("A match is exact: an identifier, or a kind and a name";
  the spec's "Removing something on the strength of a name … could remove
  another project's resource") (contradicts, HIGH; R2). `records.link`
  matches every record value against a resource's identifier, the
  identifier's last segment and its name in any place and of any kind, so
  another project's resource named like a storage becomes "recorded" and
  reaches the teardown list. Apply the same limit to `classify.declared`
  and `_foundation` (which only lead to "shared, kept"). Test that a
  same-named resource of another kind or another place stays unmatched,
  and that the real recorded thing missing is then reported
  (`recorded-not-found`)
- [X] T092 Write an unread line, with a fixed reason, for every regional
  and zonal Google call when the place's regions or zones cannot be read,
  per FR-004 and SC-001 (partial, MEDIUM; R3). Today they get no task and
  no outcome, and the take settles with `unread: 0`
- [X] T093 In `records.recheck`, treat an expired-session answer as the
  sweep does (wait for a session, or end the take `session lost`) and
  count as `records moved` only a changed entity tag or an object that is
  gone, per data-model "Take" unsettled reasons and FR-017 (partial, LOW;
  R4)
- [X] T094 Make `outcomes.region_status` give `changing` when the two
  readings of research R4 disagree, and correct the case in
  `scripts/tests/test_sweep.py` that asserts `on`, per reading K
  (contradicts, LOW; R5)
- [X] T095 Stop `to-decide.yaml` offering a `resource:` entry for a state
  file left unread as `would-bill` (no decision form covers it, and the
  copied entry is refused, exit 9); point to the `allow` entry for
  `state-files` instead, per contracts/files.md "to-decide.yaml" and the
  `unread` forms (contradicts, LOW; R6)
- [X] T096 Print `progress: NN% HH:MM:SS` during `take`, only when
  standard error is a terminal, per contracts/cli.md "What reaches the
  terminal" and research R11 (reading AB left it for later; no task built
  it) (missing, LOW; R7)
- [X] T097 Settle `scripts/Justfile`'s `format` and `lint` targets
  against reading N ("one target beyond D1's five, `test-one`"): keep them
  on the operator's word and record that, or remove them, per reading N
  and D1 (unrequested, LOW; R8)
- [X] T098 On Ctrl-C during a take, stop the sweep: cancel the queued
  groups (a stop flag the workers check, `shutdown(cancel_futures=True)`)
  so that no request is sent after the interrupt, then write
  `interrupted`, per reading AA and FR-018 (partial, LOW; R9)
- [X] T099 Treat a botocore error raised while a client is made (a
  `settings.aws_profile` that names no profile: `ProfileNotFound`) as a
  `CloudError`, so that it is refused `no session: aws`, exit 7, not a
  fault, per contracts/files.md `settings.aws_profile`, contracts/cli.md
  exit 7 and D5 (partial, LOW; R10)
- [X] T100 Close T024 and T049 from T066's and T070's evidence (660
  passed, 0 failed, 0 skipped; `full-test` passed; `just test` exit 0),
  as T059 was, and tick them, per the converge condition (partial, LOW;
  R11)
- [X] T101 Correct `README.md`'s sentence that "every AWS request passes
  an allow-list of list, describe and get operations": it also names the
  audit record's event lookup that `proof` makes (`cloudtrail:
  LookupEvents`), per Principle X (partial, LOW; R12)

## Phase 8: Found in the walk

Found 2026-12-14 in the operator's walk (T075, box 9), fixed on the
operator's word, "apply both"; code on `feature/002-inventory` only,
nothing changed in either place.

- [X] T102 Read the AWS regions by the other reading when the account
  refuses `account:ListRegions` or `ec2:DescribeRegions`, a limit naming
  the refusal; when both are refused, make the global calls and mark
  every regional call unread at `-` by the refusal's reason, in
  `scripts/account_inventory/places.py`, `cli.py` and `sweep.py`, per
  FR-004, US1/AC2 and research R4 (contradicts: a refusal ended the take
  in a fault)
- [X] T103 Print the fault's type and the script's own frames on exit 70
  (`fault: <type> (caused by <type>); exit 70`, then `  <file>:<line> in
  <function>`), never a message, and `fault: a refusal off the closed
  list; exit 70` for an off-list refusal, in
  `scripts/account_inventory/cli.py` and contracts/cli.md, per the
  operator's word "add a fault line" and FR-012
- [X] T104 Hand `_parents` the take's keys by reference, not a copy of
  every key for each unplaced resource, in
  `scripts/account_inventory/classify.py`, per SC-001 and the walk's
  box 9 (contradicts: step ten grew with the square of the resources)
- [X] T105 Leave `iot:DescribeEndpoint` out of the AWS catalogue by name
  (it creates the account's IoT endpoint on its first call in a region),
  in `scripts/account_inventory/data/not-a-listing.yaml` and the rebuilt
  `aws-catalogue.json`, with a test that no call the catalogue sends says
  it creates, per FR-001, Principle III and the operator's bound for the
  walk (contradicts: a take could create an endpoint)
- [X] T106 Let `proof` pass an event CloudTrail does not mark read-only
  only when its source and name are a line of a reviewed, committed
  table (`scripts/account_inventory/data/cloudtrail-labels.yaml`), named
  in `proof.json` all the same, in `scripts/account_inventory/proof.py`,
  research.md R13 and contracts/cli.md, per SC-004 and the operator's
  word "proof option A" (partial: every reading CloudTrail labels
  otherwise failed the proof)
- [X] T107 Write a line of `cloudtrail-labels.yaml` for each source and
  name the proof of the next take reports (take `20261214T112627Z` sent
  `iot:DescribeEndpoint` and now fails step 1, see T106's record), each
  checked against the operation's reference text and its access level,
  none an operation that makes something; then the proof again on that
  take (T075, box 10), per SC-004
- [X] T108 Make the six answers the same-twice test found moving
  (`ec2:DescribeTags`, `resource-explorer-2:ListResources`,
  `ec2:DescribeInstanceImageMetadata`, `ec2:DescribeInstanceTopology`,
  `config:GetComplianceSummaryByResourceType`,
  `autoscaling:DescribeAutoScalingInstances`) views in
  `scripts/account_inventory/data/aws-overrides.yaml`, the catalogue
  rebuilt, per SC-001 and research R2 (partial: they were listed as
  resources)
- [X] T109 Give each kind a take keyed by a digest of the whole item an
  identifier of its own (`identity`) or the answer kind its text gives
  (`offerings`, `history`, `scoped`, `view`), two left as they are with
  their reason, in `scripts/account_inventory/data/aws-overrides.yaml`,
  the catalogue rebuilt, with a test, per SC-001, research R2 and R9 and
  the operator's word "accept the T109 table" (partial: a key that moved
  with any field of its item)
- [X] T110 Make `bedrock:ListTrustedAccessPrograms` (the programs
  visible to the account, which AWS added to between two takes) an
  offering in `scripts/account_inventory/data/aws-overrides.yaml`, the
  catalogue rebuilt, with a test, per SC-001, research R2 and the
  operator's word "T110, then retake" (partial: it was listed as
  resources)
- [X] T111 Wait for this machine's network as for a session when an
  endpoint and the control name are both unreached, up to 60 minutes
  (`--network-wait`), then end the take unsettled, `network lost`, in
  `scripts/account_inventory/sweep.py` and `cli.py`, contracts/cli.md,
  data-model.md and research.md R5, per FR-018, SC-001 and the
  operator's word "network option A but wait for up to 60 minutes"
  (missing: a lost network made calls unread and the take settled)
- [X] T112 Read Google Cloud with the operator's own access token when
  the environment has `GOOGLE_OAUTH_ACCESS_TOKEN` (made by `gcloud auth
  print-access-token`), with the application-default sign-in without
  it, and refuse `no session: gcp` when it is set and blank, in
  `scripts/account_inventory/sender_gcp.py` and `places.py`,
  contracts/cli.md, data-model.md, research.md R3 and the quickstart's
  take boxes, with tests, per FR-002, FR-004 and the operator's word
  "read Google as me" (partial: the application-default sign-in of the
  operator's local machine left nearly all of Google Cloud unread)
- [X] T113 Know this Google project by its id as well as its number
  when a `SERVICE_DISABLED` answer names its consumer, in
  `scripts/account_inventory/outcomes.py`, `sweep.py` and `cli.py`,
  `data/outcomes.yaml`, contracts/catalogue.md, data-model.md and
  research.md R3 and R5, with tests, per FR-002, FR-004 and the
  operator's word "fix both Google faults, then retake" (contradicts:
  every call of a service that is not enabled was filed unread,
  `quota-project`, where the closed table gives `service-not-enabled`)
- [X] T114 Send a Google call to the one location its catalogue entry
  names when the API refuses the location wildcard, by a `location`
  line of `scripts/account_inventory/data/gcp-overrides.yaml`, in
  `scripts/account_inventory/catalogue.py` and `sweep.py`, the
  catalogues rebuilt, contracts/catalogue.md and research.md R3, with
  tests, per FR-002, FR-004 and the operator's word "fix both Google
  faults, then retake" (partial: five calls, the workload identity
  pools among them, were sent with `-`, answered `HTTP 400` and left
  unread)

## Phase 9: The amendment of 2026-12-16

**Purpose**: build the amendment the operator adopted on 2026-12-16
([spec.md](spec.md), "Amendment, 2026-12-16: only resources ask for a
decision", and the Clarifications of that day): only what a record or
a declaration can name asks for the operator; the regions a take
reads can be restricted; nothing is listed for deletion that this
system did not make. Tests are written first, as in every phase.

### Tests for the amendment (written first)

- [X] T115 [P] [US2] In `scripts/tests/test_classify.py`: an unread
  call asks only when `data/asking-calls.yaml` names it, a
  `record-only` thing never asks, `recorded-not-found` and
  `state-file-unread` ask; `to-decide.yaml` holds only what asks and
  no counted line; the table holds every call `records.py`'s three
  tables, `parents.yaml` and the tags call name, each a catalogue id;
  the counted forms (`take`, `all_with_reason`, `count`; and
  `all_of_class`, `count`) do not read; a changed resource that was
  and stays "not this configuration's" is not held; what the
  bootstrap root's state file makes is foundation (FR-016); an
  approval for teardown of a resource with neither this
  configuration's mark nor a parent on the list is refused (FR-009);
  `settings.regions` reads as a list of names and is refused when
  empty, repeated or not a list.
- [X] T116 [P] [US2] In `scripts/tests/test_urgent.py` and
  `scripts/tests/test_teardown.py`: a finding on a resource that is
  "not this configuration's" is kept, marked, and not counted in N;
  each row of the teardown list carries the evidence its class was
  given on.
- [X] T117 [P] [US1] In `scripts/tests/test_sweep.py`,
  `scripts/tests/test_places.py` and `scripts/tests/test_cli.py`: a
  security group rule belongs to its group (FR-003); the regions the
  runtimes of a place declare are read from `cfg/`; with
  `settings.regions` a take makes its per-region calls in the listed
  regions alone, a place with none of its regions listed is read
  whole, `take.json` names the restriction and the regions left out,
  and `regions: restricted` is printed; a name that is no region of
  either place, and a list that leaves out a declared region, are
  refused (exit 9) with the regions named and no take made; `unread`
  on the seven lines counts only what asks.
- [X] T118 [P] [US3] In `scripts/tests/test_compare.py`: two takes
  are compared over the pairs of call and region both made; a
  resource of a region only one of them read is neither added nor
  removed, and the comparison names those regions.

### Implementation of the amendment

- [X] T119 [US2] What asks: `scripts/account_inventory/data/asking-calls.yaml`
  (the reviewed table), `classify.asking_calls()` and
  `classify.asks()`; `_apply_unread` marks each unread line with
  `asks`; `to_decide` and `awaits` take only what asks;
  `findings.json` counts the reported lines by reason;
  `cli._six` counts the asking lines without a decision (FR-004,
  FR-012, FR-013).
- [X] T120 [US2] Retire the counted forms in
  `scripts/account_inventory/classify.py`: the `unread` form `take`,
  `all_with_reason`, `count` and the `confirm` form `all_of_class`,
  `count` do not read; `_Carry.hold` no longer holds a changed
  resource that was and stays "not this configuration's" (FR-015).
- [X] T121 [US2] Urgent findings by class in
  `scripts/account_inventory/urgent.py` and
  `scripts/account_inventory/cli.py`: `mark(findings, classes)` sets
  `asks`; `counted` and `to-decide.yaml` take only what asks
  (FR-010).
- [X] T122 [US2] Two faults: in `scripts/account_inventory/classify.py`
  a resource the bootstrap root's state file records as made is
  "this configuration's foundation, kept" (FR-016); in
  `scripts/account_inventory/data/parents.yaml` a security group
  rule names its group (FR-003).
- [X] T123 [US2] Only what this system made (FR-009, SC-007): in
  `scripts/account_inventory/classify.py` an approval of a resource
  with no evidence is refused, `a decision approves for teardown what
  nothing shows this configuration made: <ref>` (exit 9), a sentence
  added to the closed list of `scripts/account_inventory/cli.py`;
  `scripts/account_inventory/teardown.py` gives each row its
  evidence.
- [X] T124 [US1] The regions a take reads: `settings.regions` in
  `scripts/account_inventory/classify.py`;
  `places.declared_regions` in `scripts/account_inventory/places.py`;
  in `scripts/account_inventory/cli.py` the regions are read before
  the take's directory is made, the two refusals (exit 9) are added
  to the closed list, the sweep's tasks are made for the listed
  regions alone, `take.json` gains `restriction` and each region's
  `left_out`, and `regions: restricted` is printed after `urgent:`
  (FR-002, FR-013).
- [X] T125 [US3] In `scripts/account_inventory/compare.py`: resources
  and settings are compared over the pairs of call and region both
  takes made, and the comparison gains `regions_not_compared`
  (FR-015).
- [X] T126 The design's documents and the operator's page:
  `contracts/cli.md`, `contracts/files.md`, `contracts/catalogue.md`,
  `data-model.md`, `research.md` (R7, R9 and a new entry for the
  amendment), `plan.md`, `quickstart.md`, `scripts/README.md` where
  they say otherwise; the private page
  `_private/account-inventory/README.md` written again for the
  process as it now is; `specs/README.md`.
- [X] T127 Verify: `just scripts/full-test` and the root `just test`
  pass; `scripts/inventory classify` on the latest take, which makes
  no call; its seven counts recorded here.
- [X] T128 Write the second amendment the operator asked for
  ("Propose cutting to the ~30"): a take makes only the calls of
  `data/asking-calls.yaml`. Proposed in `spec.md`, and nothing built
  from it until the operator adopts it.

### The settings' shape, corrected (2026-12-16)

T124 wrote the regions as one flat list, `settings.regions`, laid
over both clouds. The operator, the same day: "That's not quite
right. The settings: element should have a type (gcp, aws, azure,
etc...) and an account configuraton including whatever identifiers
are needed for that cloud under that, and then a "regions:" field
under accounts". Asked which form, the operator chose "Type, then
accounts": `settings.<type>.accounts`, a list, each entry with the
identifier its cloud needs (`account_id` for AWS, `project_id` for
Google Cloud) and its own optional `regions`. What a restricted take
does is unchanged; where the operator writes the list is what
changes. Tests first.

- [X] T129 [P] [US1] In `scripts/tests/test_classify.py`,
  `scripts/tests/test_cli.py` and `scripts/tests/test_compare.py`:
  `settings.aws.accounts` and `settings.gcp.accounts` read as lists of
  entries, each with its identifier (`account_id`, twelve digits, read
  as written whether quoted or not; `project_id`) and its optional
  `regions`; an entry with no `regions` restricts nothing; the flat
  `settings.regions`, a type other than `aws` and `gcp`, a type with
  no `accounts`, an empty `accounts`, an entry without its identifier
  or with another cloud's, an identifier of the wrong form, the same
  account twice, and a `regions` that is empty, repeated or not a list
  do not read; a take restricts each account by its own list and
  reads whole an account with no entry or no `regions`; an entry for
  an account the inventory does not read is refused before any call
  (exit 9), naming the line and not the account; a region the account
  does not have, and a list that leaves out a declared region, are
  refused (exit 9) with the type and the regions named and no take
  made; `take.json`'s `restriction` names each restricted place with
  its regions.
- [X] T130 [US1] In `scripts/account_inventory/classify.py`:
  `Settings.accounts`, a tuple of `Account` (`cloud`, `name`, `line`,
  `regions`), read from `settings.<type>.accounts`; `settings.regions`
  is no longer a key. In `scripts/account_inventory/cli.py`: each
  entry is matched to its place by cloud and identifier before a
  session is asked for; `_restrict` lays each account's list over its
  own place; the three refusals `settings.<type>.accounts names an
  account the inventory does not read: line <n>`,
  `settings.<type>.accounts names a region the account does not have:
  <regions>` and `settings.<type>.accounts leaves out a declared
  region: <regions>` replace the two of T124 on the closed list;
  `take.json`'s `restriction` is `{"places": {...}}` (FR-002).
- [X] T131 The documents and the operator's file: `spec.md` (FR-002,
  the Clarifications of 2026-12-16, the amendment's section),
  `contracts/files.md`, `contracts/cli.md`, `data-model.md`,
  `quickstart.md`, `research.md` (R4, R15), `plan.md`; the private
  page `_private/account-inventory/README.md`; and, on the operator's
  word
  ("I will ... convert the line I wrote today" was the offer they
  answered), the flat line of the operator's own
  `_private/account-inventory/decisions.yaml` written again in the
  new shape, a copy of the file kept first.
- [X] T132 Verify: `just scripts/full-test` and the root `just test`
  pass; `scripts/inventory classify` on the latest take, which makes
  no call, gives the seven counts of T127 again.

### The sign-in's place, corrected (2026-12-16)

T130 left `aws_profile` directly under `settings:`, and said so. The
operator, the same day: "aws_profile: should become a "profile"
element under a given account". The profile is one of "whatever
identifiers are needed for that cloud": it belongs to the AWS account
it signs in to. What a take does with it (decision D5) is unchanged;
where the operator writes it is what changes. Tests first.

- [X] T133 [P] [US1] In `scripts/tests/test_classify.py`,
  `scripts/tests/test_places.py` and `scripts/tests/test_cli.py`: an
  entry of `settings.aws.accounts` may carry `profile`, a name, read
  onto that account, and None when absent; the flat
  `settings.aws_profile`, a `profile` under a Google Cloud account,
  and a `profile` that is empty or not a name do not read; a take
  signs in to AWS, and reads the state files, under the profile of
  the AWS account's entry, and `take.json` says the profile was named
  by `settings.aws.accounts`; with no `profile` the runtime's profile
  is used, as before.
- [X] T134 [US1] In `scripts/account_inventory/classify.py`:
  `Account.profile`, read from an AWS entry's `profile`;
  `Settings.aws_profile` is gone and `settings.aws_profile` is no
  longer a key. In `scripts/account_inventory/cli.py` and
  `scripts/account_inventory/places.py`: the sign-in of step 2 and
  the state-file reads of steps 6 and 8 take the profile of the
  entry that is the AWS place; `profile_from` reads
  `settings.aws.accounts` (decision D5).
- [X] T135 The documents: `spec.md` (one more Clarification of
  2026-12-16), `contracts/files.md`, `contracts/cli.md`,
  `data-model.md`, `research.md` (R2, R15), `quickstart.md` (box 7,
  which writes the first `decisions.yaml`, a new version); the private
  page `_private/account-inventory/README.md`. The operator's own
  `decisions.yaml` has no `aws_profile` line and is not changed.
- [X] T136 Verify: `just scripts/full-test` and the root `just test`
  pass; `scripts/inventory classify` on the latest take, which makes
  no call, gives the seven counts of T127 again.

### The same-twice test in an account other work uses (2026-12-16)

Box 13 asks for `differences: 0` between two takes with nothing
changed between them. In the shared AWS account something has changed
between every two takes of the walk: other work starts and stops
machines there all day. The operator ruled on it twice: on three
takes, 2026-12-15, "SC-001 met" (T110's record); and on the first two
takes of the amended script, 2026-12-16, "record the same-twice test
as changes by other work". The rule is written down, so that the next
reader of box 13 does not wait for two takes that agree. No code
changes, so no test comes first.

- [X] T137 The documents: `spec.md` (SC-001, and one more
  Clarification of 2026-12-16, with the operator's words of both
  days), `quickstart.md` (what box 13's check means when it is not
  0), `research.md` (R2, the same-twice test); the private page
  `_private/account-inventory/README.md`. Then T079's record, by the
  rule.

## Phase 10: Convergence

Appended 2026-12-16 by the converge run over the merged code
(`4335008`): an independent reader that did not write it (15 findings
in what the code does, 8 in documents), then a refuter that tested
each one with its own offline runs through the real commands. The
refuter refuted A11, A13, B3 and B7 and found N1 and N2. Each task
names its findings. Three need an answer of the operator first (T139,
T142, T144); each carries a default. Tests come before code, and T070
is run again at the end (reading M).

- [X] T138 CRITICAL: take a part off the teardown list when its parent
  leaves it, per FR-009 ("a part of one that is on the list"; "never
  on the list, whatever a decision says") and SC-007 (contradicts;
  A1, N2). `classify._classify_all` carries the frozen row of every
  unchanged resource, a part's too, so a volume keeps "approved" or
  "recorded" after its instance's approval is withdrawn or its record
  is gone, with evidence that is no longer true; the check passes. Do
  not carry a row settled by rule 6: work it out again from its
  parents. Test each withdrawal ("not approved", "shared, kept", "not
  this configuration's", a record gone) through classify, accept,
  check and teardown-list. In `quickstart.md`, the re-take's box 1:
  go to box 4 only if no decision and no `shared.yaml` entry changed
  since the last acceptance, since a withdrawn approval reaches the
  list only by `accept`
- [X] T139 CRITICAL: stop a record's bare name from claiming another
  project's resource, per FR-009 and the spec's "Removing something
  on the strength of a name, a tag or a guess could remove another
  project's resource" (contradicts; N1). `records.names` joins by
  name alone, in any region: where a storage is named `scratch`,
  every volume whose Name tag is `scratch` becomes "recorded" and is
  listed, and it hides that the real one is gone. T091 limited the
  place and the kind, not this. **The operator's decision**, because
  reading AG allows a match by name. Default: a match by name alone
  counts as a record only on a resource that carries this
  configuration's mark; without the mark it is proposed and asks, as
  rule 5 does. Amend reading AG and the assertion in
  `scripts/tests/test_records.py` that requires the name join. Test
  two resources of one name, one of them ours; and ours gone, the
  other still there
- [X] T140 Make a recorded resource that its call did not find ask, for
  every type a call lists, per FR-004 ("of a kind a call does list,
  that the call did not find"), SC-003 and US1/AC3 (contradicts,
  HIGH; A3). `records.link` tests only a record's first value, its
  ARN or self link, against the forms of `_LISTED_BY`, so ten types
  end as `record-only`, ask nothing and stay listed:
  `aws_ebs_volume`, `aws_instance`, `aws_security_group`,
  `aws_efs_file_system`, `aws_efs_access_point`,
  `google_compute_firewall`, `google_filestore_instance`,
  `google_service_account`, `google_storage_bucket` and
  `google_iam_workload_identity_pool`; so do a Google image's name and
  a numeric instance id in `meta-state/`. Try every value's form, then
  the type's own calls (`type_calls`, `record_calls`). Storage keys,
  role policies, mount targets and security group rules stay
  `record-only`. One parametrised case for each type
- [X] T141 Keep every parent of a part, per research R7 ("its parents
  have different classes" leaves it unclassified) and the edge case
  "Things inside things" (contradicts, HIGH; A2, B4).
  `sweep.assemble` stops at the first parent, so a volume or disk
  attached to our instance and to somebody else's, or a snapshot
  behind two images, takes whichever class comes first. Keep them all,
  sorted; say so in `data-model.md` (`belongs_to`); test through
  `assemble`, since the present test uses a form a take never makes
- [X] T142 Let a `shared.yaml` entry written after an acceptance take
  effect, per `contracts/files.md` ("An entry that matches a resource
  a record names is a conflict: the resource is unclassified until a
  `place` decision settles it") and FR-014 (contradicts, HIGH; A6).
  Today the carried class wins: the resource stays listed and the
  entry is not reported as stale. **The operator's decision**, because
  FR-015 says "an unchanged resource keeps its class and evidence".
  Default: the entry wins; a row that an entry now matches is not
  carried, unless that entry gave it its class. Amend FR-015's
  sentence; test an entry added after acceptance
- [X] T143 Read what Google says it could not reach, per research R4
  and `data-model.md` ("A partial answer is `unread`, never
  `answered`") and FR-002 (contradicts, MEDIUM; A4, A5, A10).
  `sender_gcp.list_call` reads only the field `unreachable`: read
  `unreachables`, `unreachableLocations`, `missingZones` and
  `failedLocations` too, and a scope's own `UNREACHABLE` warning, with
  a test that holds the list of fields to the pinned API
  descriptions. A 200 whose body is not an object is
  `unknown-answer`, not an empty list. And `sweep` writes no unread
  line for a location the operator's `regions` left out ("nothing in
  it asks")
- [X] T144 Refuse an approval of what this configuration keeps, per
  FR-009 (foundation and "shared, kept" "are never on it") and FR-016
  (contradicts, MEDIUM; A7). A `place` entry can today approve a
  foundation role, or a declared shared network that carries our
  mark. **The operator's decision**, because `contracts/files.md`
  allows an approval that a record supports. Default: refuse it (exit
  9) for anything rule 1 or rule 3 settles, in
  `classify._check_made`; amend `contracts/files.md`; test both
- [X] T145 Judge the urgent findings again in `accept`, and say
  `regions: restricted` of the inventory the list is drawn from, per
  FR-010 and FR-013, and `contracts/cli.md` "`teardown-list`" and
  `data-model.md` ("Every report about it says `regions:
  restricted`") (contradicts and partial, MEDIUM; A8, A9). `accept`
  applies the rules again but leaves `urgent.json` as it was, so a
  resource just placed "shared, kept" can have a finding the check
  does not see; `teardown-list` asks the latest take, not the accepted
  one, whether it was restricted. The list's file says it too
- [X] T146 End a malformed operator file as a refusal, and record every
  access key a take used, per `contracts/cli.md` (exit 9,
  "`decisions.yaml does not read: line N`"; `proof`, "the access keys
  the take used") (contradicts and partial, LOW; A12, A14). An
  impossible date, an unknown tag, a byte that is not UTF-8 and a NUL
  each end in exit 70 today; the keys of the probes, the region
  reading and the state files' readers are not recorded
- [X] T147 Correct the documents, each a line or two, per Principle X
  and FR-012 (partial, MEDIUM; A15, B1, B2, B5, B6, B8). FR-012: the
  records of T081, T082 and T083, and the history entry of 002 in
  `specs/README.md`, give the seven counts without saying that the
  inventory is restricted. `contracts/catalogue.md`: which tables'
  digests a take records, and `cloudtrail-labels.yaml` in its table.
  `research.md` R3: an unread call "waits for the operator's
  decision" only when it is an asking one. The docstring of
  `cli.refuse`. Beside this file's rule on a take's id in a record:
  that T107 to T114 carry one
- [X] T148 The gate and the acceptance again, per the definition of
  done, points 2 and 3, and reading M. T070 on the finished code, then
  its commit and merge on the operator's word. Then, on the operator's
  word "retake", one new take, classified; **the operator** places what
  it asks, accepts it and runs the check: the seven counts and `check:
  exit 0`, recorded, with the list written from it. Specification 001
  uses no list made before this one

## Phase 11: Convergence

Appended 2026-12-17 by the converge run over the code merged that day
(`8a84822`): an independent reader that did not write it (six findings
in what the code does, A1 to A6, and two in documents, B1 and B2),
then a refuter that tested each one with its own offline runs through
the real commands. None was refuted; A4 was lowered, A5 is a question
for the operator, B2 is behaviour; the refuter found N1. Claude then
read each in the code, and read the accepted inventory's own files for
them, with no cloud call: none stands in it. Each task names its
findings. Four need an answer of the operator first (T149, T150, T151
and T155); each carries a default. Tests come before code, and T070 is
run again at the end (reading M).

- [X] T149 CRITICAL: withdraw an approval when its entry is deleted, per
  FR-009 ("the … resources the operator approves, and nothing else"),
  FR-015 ("while what gave them still stands"), SC-002 and
  `data-model.md` ("No resource is "this configuration's, unrecorded"
  without a decision of the operator behind it") (contradicts; A2,
  B1). In `classify._classify_all` a carried row of rule `decision`
  stands while the mark shows, though no entry names the resource any
  more: after the entry is deleted, or pointed at another resource to
  mend a slip, the resource and its parts stay listed, the check
  passes, and the evidence cites a line that is gone. Do not carry a
  listed row of rule `decision`; the rules then judge the resource
  again and it asks. **The operator's decision**, because FR-015's
  list of what is judged again does not name this case. Default:
  deleting an approval withdraws it. Amend FR-015, `data-model.md` and
  `contracts/cli.md`, which then say how an approval is withdrawn; the
  last lines of
  `test_a_carried_approval_stands_only_while_something_shows_it_was_made`
  expect the opposite for a part and change. Test through classify,
  accept, check and teardown-list: deleted, pointed elsewhere, the
  whole file gone
- [X] T150 CRITICAL: do not list what the operator's own list calls
  shared, per FR-009 ("shared, kept" is "never on it … whatever a
  decision says"), US2/AC3, the Clarification of 2026-12-17 ("The
  entry wins") and `contracts/cli.md` (contradicts; A1). A `place`
  entry is read before `shared.yaml`, and `classify._check_made` asks
  rules 1 and 3, never rule 4: an approved resource that the operator
  then writes in `shared.yaml` stays listed with its parts, and
  nothing is said, in whichever order the two were written. **The
  operator's decision**, because `contracts/files.md` lets a `place`
  entry settle a conflict between the shared list and a record.
  Default: an approval of anything `shared.yaml` names is refused
  (exit 9, the sentence of T144), with a record or without; to put
  such a thing back on the list the operator removes the shared entry.
  Amend FR-009 and `contracts/files.md`. Test both orders, by `id` and
  by `kind` and `name`, with and without a record
- [X] T151 CRITICAL: hold a part of several resources to every one of
  them, whatever else shows that it was made, per FR-009 ("A part of
  several resources is on it only when every one of them is") and
  research R7 ("an approval of it needs every parent to be on the
  teardown list") (contradicts; N1). `classify._made_evidence` returns
  on the mark, or on a record, before it looks at the parents, so an
  approved, marked snapshot behind our image and somebody else's is
  listed. **The operator's decision**, because `contracts/files.md`
  holds only what is shown through its parents to that rule, and R7
  lets a part with evidence of its own keep it. Default: the sentence
  of FR-009 holds for every part of several: an approval is refused
  while one of them is not on the list, and a recorded one is left for
  the operator to place. With it (LOW): `sweep.assemble` drops a
  parent that is named and was not seen in the take, so that the part
  follows the one that remains; such a part waits for the operator.
  Amend `contracts/files.md` and R7. Test a marked part, a recorded
  one, and a parent that is absent
- [X] T152 CRITICAL by definition, very unlikely: never take a storage's
  key for a bucket's identity, per FR-006 ("a record of a resource of
  that name only when the resource carries this configuration's mark")
  (contradicts, T139 partial; A3). `records.is_identity` takes the
  last part of a bucket's identifier for an identity, and a storage's
  key in `meta-state/` may name a bucket, so another team's bucket
  named exactly as one of five of the six standing keys would be
  "recorded" and listed. In `records.link` a value from a storage's
  key is a name and never more: it needs the mark. Nothing real is
  lost: both real buckets are joined by their own names, from the
  state file's ARN and from `facts.bucket_name`. Test a namesake
  bucket in each cloud
- [X] T153 Match `shared.yaml`'s `id` in each form the contract allows,
  per `contracts/files.md` (`id: "<identifier or ARN>"`) and FR-014
  (contradicts, MEDIUM; B2). `classify.shared_match` compares it only
  with the take's own identifier: a security group written as
  `sg-…`, the form `cfg/` uses, or an instance written as its ARN,
  matches nothing, the resource stays listed, and only `classify`
  says so, as a stale entry. Match by `records.is_identity`, and an
  ARN whose last part is the item's id; let `accept` print the
  `stale:` line too. Test each form
- [X] T154 Judge again what was "not this configuration's" when a
  declaration, a record's name or the mark now names it, per FR-015
  ("while what gave them still stands"), FR-014 and FR-010
  (contradicts, MEDIUM; A4). A row of rule 7 is carried as it was, so
  a group that stood in the accepted inventory as another's, and that
  `cfg/` now declares, stays "not this configuration's", its open
  port does not count as urgent, and its evidence says no declaration
  names it. Judge every row of rule 7 again: it comes out the same,
  and is carried, unless something now names the resource. Amend
  FR-015's sentence and `data-model.md`. Test a declaration added
  after the acceptance, with its urgent finding, and a name a record
  later gives
- [X] T155 Ask when an approved resource changed, per FR-015 ("A changed
  one takes the class the rules now give it, and only when the
  operator confirms it") and `contracts/cli.md`, "`accept`" (partial,
  MEDIUM; A5). An approved resource that is renamed and gains another
  owner's tag, its mark still on it, stays listed and nothing asks.
  **The operator's decision**, because reading AF calls a `confirm` of
  a placed resource stale. Default: a changed resource that a `place`
  entry puts on the list waits for its `confirm`; any other placed
  one does not. The refusal of an approval that nothing supports comes
  first, as now. Amend reading AF and `data-model.md`. Test a change
  of name, of marks and of parent
- [X] T156 Count the urgent findings of the accepted take beside its
  frozen classes, per FR-010 and `contracts/files.md` ("judged … beside
  the classes it freezes") (contradicts, LOW; A6). `classify` on the
  take that is the classified inventory writes `urgent.json` beside a
  fresh run of the rules, so a new decision can bring `urgent` to 0
  and let the check pass while the resource is still on the list. Mark
  the findings by the frozen classes for that take. Test it
- [X] T157 The gate and the acceptance again, per the definition of done,
  points 1 to 4 and 6, and reading M: T070 on the finished code; then
  the whole classification run again by the new code over the accepted
  inventory's own files, offline, in counts alone, with the list it
  gives. When every class and the list come out the same, the accepted
  inventory stands and no new take is made for this: `check` is run
  and recorded, and specification 001 takes a new one before its first
  destructive run in any case. When one differs, a new take, on the
  operator's word. Then the commit and merge, on the operator's word,
  and the six points of T088 again

## Phase 12: Convergence

Appended 2026-12-17 by the converge run over the code merged that day
(`6cb5dc5`): an independent reader that did not write it (six findings
in what the code does, A1 to A6, and three in documents, B1 to B3),
then a refuter that tested each one with its own offline runs through
the real commands. Half of A2 and half of A6 were refuted, A3 is a
question for the operator, A5 was lowered; the refuter found N1.
Claude then read each in the code, and read the accepted inventory's
own files for them, with no cloud call: none puts anything on its list
that should not be there. Two need an answer of the operator first
(T160, T161); each carries a default. Tests come before code, and T070
is run again at the end (reading M).

- [x] T158 CRITICAL by definition, very unlikely: never take a Google
  Cloud name for an identifier because it looks like one of AWS's, per
  FR-006 ("a record of a resource of that name only when the resource
  carries this configuration's mark"), FR-009 and reading AG
  (contradicts, T139 partial; A1, N1). `records._AWS_ID` (a word, a
  hyphen, eight or more hexadecimal characters, so a date too) is
  asked of every cloud: where a record names the disk
  `data-20261201`, another team's disk of that name in another zone
  is "recorded" and listed, also when ours is gone, and nothing says
  that ours was not found. By the same form a bare name written as an
  `id` in `shared.yaml` matches things of several kinds (N1; it errs
  towards keeping). Honour the form only in an AWS place, and never
  for a kind that has names alone (a role). Test both clouds: both
  disks standing, ours gone, and N1's entry. No recorded name has the
  form today
- [x] T159 Do not call a resource changed because its record moved up a
  list, per FR-007 ("changed only when something that could change its
  class or its cost changed") and SC-005 (contradicts, MEDIUM; A4).
  `records.link` writes the position into `record_ref`
  (`lineage.yaml builds[3].build_id`) and `compare` compares the text.
  Disposing of a build drops its line, so every later build moves up
  by one, is "changed", and needs a `confirm` in each take after a
  disposal: up to 41 of them with the 42 builds of today, at the
  re-take before each destructive run of specification 001. Compare a
  `meta-state/` reference without its positions, and refresh the
  evidence of a carried row, so that the list never cites another
  build's line; keep the position in `record_ref` itself, because
  `link` tells one record from another by it. Test a disposal in the
  middle of the list: nothing changed, nothing asked, the evidence
  right
- [x] T160 Judge every unchanged resource again and carry the row only
  when it comes out the same, per FR-015 ("keeps its class and
  evidence while what gave them still stands") (partial, MEDIUM; A3,
  A6). `classify._classify_all` carries a row and lists the cases it
  judges again (T138, T142, T149, T154); two more are missing. A
  resource whose entry in `shared.yaml` was removed, or whose
  declaration left `cfg/`, stays "shared, kept" on the evidence of a
  line that is gone, and nobody is asked (A3); a part of another's
  thing stays another's when a record later gives its name (A6).
  Neither puts anything on the list. **The operator's decision**,
  because FR-015 and the data model list the cases and these are not
  among them. Default: judge all of them again; a placement off the
  list whose entry is gone is still carried; and whatever would newly
  reach the teardown list, except as a part that follows its parent,
  waits for a `confirm`. It replaces the list of cases and does not
  lengthen it. Amend FR-015, `data-model.md` and
  `contracts/files.md`;
  `test_an_unchanged_resource_keeps_its_class_and_evidence` expects
  the opposite for one case and changes. Test each removal, and the
  two the refuter found a simpler change would list without a word: a
  role `bootstrap.yaml` no longer names, and another's volume on our
  approved machine once `shared.yaml` is gone
- [x] T161 Do not let the list be used when the latest take says that
  something is off it, per FR-009 ("never on it"), FR-013 and
  `contracts/cli.md` ("a list drawn from a stale inventory is a
  guess") (partial, MEDIUM; A2). When `bootstrap.yaml` comes to name
  a role another root records, the next take calls it "foundation,
  kept", the resource itself has not changed, and the accepted list
  still holds it: `check` passes, and the quickstart's re-take sends
  the operator straight to box 4, because it names only
  `decisions.yaml` and `shared.yaml`. Name the configuration's files
  and `meta-state/` there too. **The operator's decision**: should
  `check`, and `teardown-list` with it, fail until the take is
  accepted when the latest take, classified, puts something on the
  accepted list off it? Default: yes, with a reason of its own in
  `contracts/cli.md`; the remedy is one `accept`. It covers a
  withdrawn approval whose take was not accepted as well. Amend
  FR-013. Test both
- [x] T162 Correct four sentences that would mislead, per Principle X
  and reading AE (contradicts, LOW; A5, B1, B2, B3).
  `contracts/files.md`: a Google Cloud path in `shared.yaml` is
  matched by the project's id, not by its number, unless the take
  holds the number (A5; do not loosen `records._itself`, which joins
  records too); the example of a `recorded-not-found` entry takes the
  value the record gives, as `to-decide.yaml` writes it, not a
  resource's key (B2). `contracts/cli.md` and `contracts/files.md`: a
  part whose own approval is deleted still follows its parent, and
  `not approved` keeps it off the list (B1). `contracts/cli.md` and
  the quickstart's box for a take: an approval that nothing supports
  is refused after the sweep, with exit 9 and nothing on standard
  output, and the take is settled on disk, so the operator mends the
  entry and runs `classify`, not another take (B3)
- [x] T163 The gate and the acceptance again, per the definition of done,
  points 1 to 4 and 6, and reading M, as T157 was done: T070 on the
  finished code; the whole classification run again by the new code
  over the accepted inventory's own files, offline, in counts alone,
  with the list it gives. When every class and the list come out the
  same, the accepted inventory stands and no new take is made for
  this; when one differs, a new take, on the operator's word. Then the
  commit and merge, on the operator's word, and the six points of T088
  again

## Phase 13: Convergence

Appended 2026-12-17 by the converge run over the code merged that day
(`8ed32eb`), on the operator's word ("converge and ignore wording and
very unlikely cases"): an independent reader that did not write it
reported only what matters in ordinary use (two findings, C1 and C2,
and seven cases it dropped as very unlikely or as designed), then a
refuter that tested each with its own offline runs on synthetic data.
C2 (a record in the sense "used" whose resource is gone is not
reported) was refuted: it is deliberate and tested, nothing on the
list depends on it, and what is left is wording. C1 stands, lowered.
Claude read the code for it, and the takes' own files in counts
alone, with no cloud call: AWS still listed terminated instances in
half of the takes so far, none of them this configuration's. Tests
come before code, and T070 is run again at the end (reading M).

- [x] T164 Do not list an AWS instance that is already terminated, per
  User Story 3 and the quickstart's re-take ("the re-take before each
  destructive run"), FR-015 and Principle X (unrequested, LOW; C1).
  `sender_aws.resources()` makes a resource of every item of
  `DescribeInstances`, and AWS goes on listing a terminated instance
  for about an hour. One that carried this configuration's mark and
  whose record moved to `history` (an upgrade, a destroyed test
  machine, the reset of specification 001) is then proposed "this
  configuration's, unrecorded" by rule 5: `unclassified: 1`, a
  `place` question about a machine that no longer exists, and
  `check` and `accept` fail until it is answered. Specification
  001's re-take straight after its reset would meet it for every
  machine it ended. Leave out of the resources an item of
  `aws:ec2:DescribeInstances:Instances` whose `State.Name` is
  `terminated`, in `resources()`, not in `_items()`, so the call's
  outcome stays as it is; keep `pending`, `running`, `stopping`,
  `stopped` and `shutting-down`, and leave Google Cloud alone (its
  `TERMINATED` is a stopped machine that still bills for its disks).
  Say it in research R1 or R6 and in `data-model.md`'s Resource.
  Test an upgraded machine still listed as terminated, a region
  whose only instance is terminated (the call still answered), and
  a current record whose instance was terminated outside the system
  (`recorded-not-found` at once)
- [x] T165 The gate and the acceptance again, per the definition of done,
  points 1 to 4 and 6, and reading M, as T163 was done: T070 on the
  finished code; the whole classification run again by the new code
  over the accepted inventory's own files, offline, in counts alone,
  with the list it gives. When every class and the list come out the
  same, the accepted inventory stands and no new take is made for
  this; when one differs, a new take, on the operator's word. Then the
  commit and merge, on the operator's word, and the six points of T088
  again
