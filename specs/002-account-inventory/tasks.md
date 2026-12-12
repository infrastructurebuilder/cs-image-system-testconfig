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
  `example-org/example-config` and personas on `example.invalid`.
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
| N | `scripts/Justfile` has one target beyond D1's five, `test-one`. | T005 |
| O | The script's environment is kept in a directory named for the checkout, so that the linked worktree and the main checkout do not share one editable install. | T005, T006 |
| P | The quickstart's "Later" section (the re-take) is walked once now, since nothing else shows User Story 3 and SC-005 against the accounts. The operator may leave it to specification 001 instead. | T084 |
| Q | An answer of kind `setting` that differs between two takes is listed apart, with `moved`, and is not a difference: the data model's Comparison counts resources only. | T032, T043 |

## Records

Filled in as tasks complete. A record says what was done and the
evidence: a commit, a run, a count.

**What a record may hold of the inventory** (FR-012, SC-006): only
the seven count lines, as `scripts/inventory check 2>/dev/null` prints
them. Never `urgent: N`; never a count of "not this configuration's";
never a resource's name, identifier, region or tag; never a path
under `_private/`, a take's id, a profile's name or the outside
copy's directory; never a `ref` or a `why` from the operator's files.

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

- [ ] T008 Write the synthetic fixtures every test reads, under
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

- [ ] T009 [P] Write first, in `scripts/tests/test_store.py`, the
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
- [ ] T010 Write first, in the same `scripts/tests/test_store.py`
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
- [ ] T011 [P] Write first, in `scripts/tests/test_classify.py`, the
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
- [ ] T012 [P] Write first, in `scripts/tests/test_cli.py`, the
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
- [ ] T013 [P] Write first, in `scripts/tests/test_catalogue.py`, the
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

- [ ] T014 Build `scripts/account_inventory/store.py`, "the only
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
- [ ] T015 Add the outside copy to `scripts/account_inventory/store.py`
  (decision D7), to T010's cases. The function is given the directory
  and does not read `decisions.yaml` itself. Verify:
  `just scripts/test`; T010's cases pass
- [ ] T016 [P] Build the reader of the operator's two files in
  `scripts/account_inventory/classify.py`, to T011's cases (reading
  A). It parses and checks `decisions.yaml` (its `settings` and its
  five kinds of entry) and `shared.yaml`, hands them back, and opens
  neither for writing. The rules themselves are T055's. Verify:
  `just scripts/test`; T011's cases pass
- [ ] T017 Build the terminal's contract in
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
- [ ] T018 [P] Write `scripts/account_inventory/data/not-a-listing.yaml`
  (research R2, rule 4; contracts/catalogue.md), each line with its
  reason: the STS operations that return credentials (`GetSessionToken`
  and its like), `ecr:GetAuthorizationToken`,
  `ecr-public:GetAuthorizationToken`,
  `secretsmanager:GetRandomPassword`, `iot:GetRegistrationCode`. "They
  list nothing, so leaving them out leaves nothing unread." Verify:
  `just scripts/test`, then `just test` at the root
- [ ] T019 [P] Write `scripts/account_inventory/data/would-bill.yaml`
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
- [ ] T089 Derive the rest of the would-bill list by rule, into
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
- [ ] T020 Build `scripts/account_inventory/catalogue.py`, and the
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
- [ ] T021 Run `scripts/inventory catalogue build`. It reads public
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
- [ ] T022 [P] Write `scripts/account_inventory/data/aws-overrides.yaml`,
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
- [ ] T023 [P] Write `scripts/account_inventory/data/gcp-overrides.yaml`,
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
- [ ] T024 Run `scripts/inventory catalogue build` again, so that both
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

- [ ] T025 [P] [US1] Write first, in `scripts/tests/test_outcomes.py`,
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
- [ ] T026 [P] [US1] Write first, in `scripts/tests/test_places.py`,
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
- [ ] T027 [P] [US1] Write first, in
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
- [ ] T028 [P] [US1] Write first, in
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
- [ ] T029 [P] [US1] Write first, in `scripts/tests/test_sweep.py`,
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
- [ ] T030 [P] [US1] Write first, in `scripts/tests/test_ci_guard.py`,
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
- [ ] T031 [P] [US1] Write first, in `scripts/tests/test_records.py`,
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
- [ ] T032 [P] [US1] Write first, in `scripts/tests/test_compare.py`,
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
- [ ] T033 [P] [US1] Write first, in `scripts/tests/test_proof.py`,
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
- [ ] T034 [P] [US1] Add to `scripts/tests/test_cli.py` the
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

- [ ] T035 [P] [US1] Write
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
- [ ] T036 [P] [US1] Write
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
- [ ] T037 [P] [US1] Write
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
- [ ] T038 [P] [US1] Write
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

- [ ] T039 [P] [US1] Build `scripts/account_inventory/outcomes.py` to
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
- [ ] T040 [P] [US1] Build `scripts/account_inventory/places.py` to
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
- [ ] T041 [P] [US1] Build `scripts/account_inventory/ci_guard.py` to
  T030's cases (FR-017). It only reads: one GET, to GitHub, about a
  public repository. Verify: `just scripts/test`; T030's cases pass
- [ ] T042 [P] [US1] Build `scripts/account_inventory/records.py` to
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
- [ ] T043 [P] [US1] Build the comparison of two takes in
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

- [ ] T044 [P] [US1] Build `scripts/account_inventory/sender_aws.py`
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
- [ ] T045 [P] [US1] Build `scripts/account_inventory/sender_gcp.py`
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
- [ ] T046 [US1] Build `scripts/account_inventory/proof.py` to T033's
  cases (decision D10; after T042, whose state-file reads it must
  know, and after T044 and T045, whose request record it reads). Step
  1 reads the take's `requests.jsonl` and checks each line against
  the allow-list it names. Step 2 asks CloudTrail's event history
  through the guarded sender's `audit-record` allow-list, the one
  operation `cloudtrail:LookupEvents`, sent by `proof` alone. It
  writes `proof.json`, with its own requests in the form of
  `requests.jsonl`. Verify: `just scripts/test`; T033's cases pass

Then, in order:

- [ ] T047 [US1] Build `scripts/account_inventory/sweep.py` to T029's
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
- [ ] T048 [US1] Build `take` (steps 1 to 9), `proof` and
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
- [ ] T049 [US1] Checkpoint for User Story 1, on synthetic data only:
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

- [ ] T050 [P] [US2] Add to `scripts/tests/test_classify.py` the seven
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
- [ ] T051 [P] [US2] Write first, in `scripts/tests/test_urgent.py`,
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
- [ ] T052 [P] [US2] Write first, in `scripts/tests/test_teardown.py`,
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
- [ ] T053 [P] [US2] Add to `scripts/tests/test_cli.py` the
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

- [ ] T054 [P] [US2] Write
  `scripts/account_inventory/data/urgent-rules.yaml`
  (contracts/catalogue.md "An entry of `urgent-rules.yaml`"; FR-010):
  the two rules of T051, each `open-to-the-world` line with its `kind`
  and its `when`, and the list `blind` of what the rules cannot see
  ("whether a bucket is public: needs a call with the bucket as
  input"). "`blind` is copied into every take's `urgent.json`". No
  address is written in the file: a `when` is in words. Verify:
  `just scripts/test`, then `just test` at the root

### Implementation for User Story 2

- [ ] T055 [P] [US2] Build the seven rules in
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
- [ ] T056 [P] [US2] Build `scripts/account_inventory/urgent.py` to
  T051's cases (after T054). The entity is the data model's "Urgent
  finding": `resource` (a Resource key); `rule` (`billing-no-owner` or
  `open-to-the-world`); `detail` ("what the rule saw; kept in the
  store only"); `found_in` (a take id); `decision` (a decision's `ref`
  or none). "`urgent: N` is not a public count". Verify:
  `just scripts/test`; T051's cases pass
- [ ] T057 [P] [US2] Build the derivation in
  `scripts/account_inventory/teardown.py`, to T052's cases (reading
  H). It reads a frozen classification and hands back the list; its
  subcommand is T065's. Verify: `just scripts/test`; T052's cases pass
- [ ] T058 [US2] Build `classify`, and step 10 of `take` as far as the
  rules, the urgent findings and what awaits the operator, in
  `scripts/account_inventory/cli.py`, to T053's cases (after T048 and
  T055 to T057). `classify` reads the take, `decisions.yaml`,
  `shared.yaml` and `classified/`, and writes "a new classification in
  the take's directory beside the earlier ones (`classes-<n>.jsonl`),
  `to-decide.yaml`, `urgent.json`". The comparison with the classified
  inventory is T065's. Verify: `just scripts/test`; T053's cases pass
- [ ] T059 [US2] Checkpoint for User Story 2, on synthetic data only:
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

- [ ] T060 [P] [US3] Add to `scripts/tests/test_compare.py` the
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
- [ ] T061 [P] [US3] Add to `scripts/tests/test_classify.py` what a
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
- [ ] T062 [P] [US3] Add to `scripts/tests/test_cli.py` the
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

- [ ] T063 [US3] Add the classified inventory and its acceptance to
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
- [ ] T064 [US3] Add to `scripts/account_inventory/classify.py` the
  carrying over of classes, the `unconfirmed` status and the `confirm`
  decisions, the counted line of decision D6 among them, to T061's
  cases (after T055 and T063). Verify: `just scripts/test`; T061's
  cases pass
- [ ] T065 [US3] Build `compare` (beside the classified inventory),
  `accept`, `check` and `teardown-list`, and the comparison in step 10
  of `take` and in `classify`, in `scripts/account_inventory/cli.py`,
  to T062's cases (after T058, T063 and T064; readings D and H).
  `check` is the specification's acceptance (FR-013, Principle II).
  `take` and `classify` now print `comparison: <path>` when a
  comparison was written. Verify: `just scripts/test`; T062's cases
  pass
- [ ] T066 [US3] Checkpoint for User Story 3, on synthetic data only:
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

- [ ] T067 Correct `README.md` (Principle X, rows 1 and 2 of the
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
- [ ] T068 Correct `README.md` (Principle X, row 3; decision D7; after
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
- [ ] T069 [P] Record what is owed elsewhere and is not made here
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

- [ ] T070 The gate on the finished code, each run to a log: in the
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
- [ ] T071 Run `/speckit-converge 002` after the last implementation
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
- [ ] T072 Bring the specification's own records up to date after the
  converge run: the status line of
  `specs/002-account-inventory/spec.md`, and row 002 of
  `specs/README.md` (State `in progress (N of M tasks)` with its date
  and its link; Tasks; Converged ✅ or ❌ from the run; Last converge
  check) with its history entry (the run and what it appended). They
  hold counts of tasks only, and nothing of an inventory. Verify:
  `just test` at the root
- [ ] T073 **The operator's word** (say "commit the 002 branch"):
  commit the work on `feature/002-inventory`. A changed file under
  `.specify/` or `.claude/` is added by force (Principle VI). The
  pre-commit hook `.githooks/pre-commit` runs the public-safe gate
  over every staged file and is never bypassed (SC-006). The message
  carries nothing of an inventory. The branch is pushed only if the
  operator says "push the 002 branch". Record the commit
- [ ] T074 **The operator's word** (say "move 002 to the main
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

- [ ] T075 **The operator's**: walk "Before the first take", boxes 1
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
- [ ] T076 **The operator's**: walk "Your decisions before the first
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
- [ ] T077 **The operator's**: walk "The first take", box 9 of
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
- [ ] T078 **The operator's**: walk "The read-only proof (SC-004)",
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
- [ ] T079 **The operator's**: walk "The same-twice test (SC-001)",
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
- [ ] T080 **The operator's**: walk "Classify, and your decisions",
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
- [ ] T081 **The operator's**: walk "Accept", boxes 16 and 17 of
  `specs/002-account-inventory/quickstart.md`. **YOUR DECISION**:
  accept this take as the classified inventory, the one specification
  001 starts from. The default: accept only when box 15 showed three
  zeros. The take's id is typed out. Check: the seven lines, with
  `differences: 0`; `refused: N unclassified, N unconfirmed` sends the
  walk back to box 14. Record: the date, boxes 16 and 17 walked, and
  the seven count lines (FR-015); never the take's id
- [ ] T082 **The operator's**: walk "The acceptance", boxes 18 to 21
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
- [ ] T083 **The operator's**: walk "The list for specification 001",
  box 22 of `specs/002-account-inventory/quickstart.md`:
  `scripts/inventory teardown-list`. Check: the seven lines, and the
  path of the list under `_private/`. The list is read on the
  operator's local machine and has no committed copy (FR-009). Record:
  the date, box 22 walked, and the seven count lines; never the path
- [ ] T084 **The operator's**: walk "Later: the re-take before each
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

- [ ] T085 **The operator's word** (say "merge 002", or "merge and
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
- [ ] T086 After the merge, on `develop` in the main checkout:
  `just test` at the root and `just config-drift` both exit 0 (the
  constitution: the drift check passes on every commit of `develop`),
  read against T002's figures. If `develop` was pushed, its CI run in
  `.github/workflows/ci.yml` is read to each job's summary: every step
  ran, and a skipped step is a failed check. Then **the operator**
  runs box 21 (v2) once more from `develop`: the seven count lines
  equal T082's and the last line is `check: exit 0`, which shows the
  store is where specification 001 will look for it (decision D8).
  Record each exit, the run, the seven lines and the exit line
- [ ] T087 Record, in the Records table of
  `specs/002-account-inventory/tasks.md`, that point 5 of the
  definition of done does not apply: the plan "names **no real run**.
  A take reads both places and writes no record of the system". No
  bake, cycle or release was made; `meta-state/` and `generated/` are
  as they were (T070, T086); `just state-query --strict` passed
  before, after and at the end of the walk (T075, T078, T082)
- [ ] T088 The definition of done (constitution 1.0.1, Development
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
