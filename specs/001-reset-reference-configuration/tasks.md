# Tasks: The reference configuration starts again from basics, with Okta untouched and its history kept

**Input**: [spec.md](spec.md), [plan.md](plan.md),
[research.md](research.md), [data-model.md](data-model.md),
[contracts/recorded-paths.md](contracts/recorded-paths.md),
[contracts/records.md](contracts/records.md),
[contracts/declarations.md](contracts/declarations.md),
[quickstart.md](quickstart.md)

**Prerequisites**: the operator's answers to D1 to D12 (plan, "The
operator's answers (2026-12-18)"), every one the default, which are
binding; specification 002 complete and converged (FR-000); the
[constitution](../../.specify/memory/constitution.md) at 1.0.1.

**Rewritten 2026-12-18** after `/speckit-analyze 001` (28 findings),
on the operator's word "apply all remedies with the defaults": the
teardown's declarations now come before the machines (DAILY_DRIVER
§4.1), every recorded step ends with `just record`, `just
config-drift` and the strict state query before `develop` is pushed,
the release and the standing machine's launch have a dry task (not
the first launch: T005 g, E1), and `main` is pushed
only after a dry dispatch of CI on `develop`. The first version had
69 tasks; this one has 80.

**Tests**: none written. This specification writes no program; its
acceptance is the commands of Principle II, run in the walk:
`just state-query --strict`, `just cloud-empty gcloud-east1`,
`scripts/inventory check`, the identity plans, `just test`,
`just config-drift`, `just test-mods --strict`, and CI's runs on
`develop` and `main`.

**Organization**: by user story, in the walk's order. User stories 1
and 2 are both P1 but not independent in time: Okta's baseline is
taken before the teardown (Phase 2), `apply_identity: false` is set
on the teardown's branch (T018), and the checks are made after the
teardown (Phase 4) and at the end (T071). User story 4's corrections
in this repository are made on the rewrite's branch (T052, T053),
inside Phase 5, because they must be merged with it.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: can run in parallel (a different file, and nothing
  unfinished that it depends on)
- **[Story]**: the user story it serves (US1 to US4); only on the
  stories' phases
- Every path is relative to this repository's root.
- A task's first line carries its checkbox, its ID and its labels; the
  indented lines under it are the same task.
- "Step N, box M" means that box of
  [quickstart.md](quickstart.md); "the step's end" means its box
  "The end of every recorded step".

## Working rules

- **Every real step deletes or makes something in a cloud, and every
  one is the operator's.** A task marked **The operator's run** is
  run by the operator, in their own terminal, from `develop`, with
  `.envrc` loaded and `CSIS="$HOME/.local/bin/cs-image-system"`
  exported. Claude may prepare the box, read the output the operator
  pastes, and write the record; it never starts the run.
- **Dry first.** Every real run has its dry form run and read first,
  as a task of its own. A dry form that shows anything not in the
  task stops the walk.
- **The strict query before every real run.** `cloud-decommission`
  runs it through `cloud-preflight`; before a disposal, the storage
  run and the release it is run by hand in the same box (research
  R3).
- **Every recorded step ends the same way**: `just record && just
  config-drift && just state-query --strict`, all exit 0, then
  `develop` pushed (research R4). The run's own commits in between
  are not each `config-drift`-clean; plan.md names that under
  Complexity Tracking.
- **Nothing outside the list is touched** (FR-000): every row of the
  list `teardown-list` prints is reached by the step the table in
  [data-model.md](data-model.md) ("The list, kind by kind") names.
  Nothing is deleted directly in a cloud (FR-004).
- **Never run**: `just cloud-cycle`, `just cloud-stand`, a real `just
  run --all`, any real run that includes the identity lifecycle;
  `just mirror-clean`; anything that deletes in a cloud directly.
- **`main` is pushed once**, by the operator, at T073, after the dry
  dispatch of T072 has passed. Until then `develop` alone is pushed.
  `develop` is the repository's default branch (T001 confirms it):
  CI's push runs and its scheduled run read it, and every push of
  `develop` in the walk has its CI run id and result recorded. A
  failure the step explains is recorded, not fixed.
- **No `just record`, no dry run and no push between the bake and
  the release** (T058 to T064, research R10, T005 g): any run that
  generates the instance-image lifecycle there pins `login-proof` to
  the unreleased build, and every later run refuses.
- **No cs-image-system release** is made while the walk runs
  (research R4).
- **Nothing is committed or pushed** except by a task marked **The
  operator's word**, and then only what the word covers. Commits are
  made as the noreply address the repository is configured with
  (never `-c user.email`), with the session's `Co-Authored-By`
  trailer last; the pre-commit hook is never bypassed. Before any
  commit on `develop`: `git fetch` and `git merge --ff-only
  origin/main`; a refused fast-forward stops the task.
- **Branches** (D1, and the analysis's A1: four, named in plan.md's
  Complexity Tracking): `feature/001-reset-plan` (this plan),
  `feature/001-teardown`, `feature/001-rewrite`,
  `feature/001-standing`, and `feature/001-storages` only if T005 f
  requires it; each started with `git flow feature start <name>` from
  `develop`, finished with `git flow feature finish <name> --squash
  --keep --squash-message "$(cat <file>)"` (the outcome, `---`, the
  phase's tasks, the trailer last), then `git diff develop
  feature/<name>` empty and both branches pushed (the teardown's
  only at T026). Names stay within 38 characters.
- **A generated file is read file by file** before it is committed
  (Principle IV); `just config-drift` passes on every commit of
  `develop` that is pushed.
- **Quoting**: the tag is always written `"001-reset-before^{commit}"`
  in a command (zsh reads `^` and braces).

## Records

Filled in as tasks complete. A record says what was done and the
evidence: a commit, a run, a count, a plan's summary line, a CI run
id.

**What a record may hold of the inventory** (002's FR-012): only the
seven count lines, as `scripts/inventory check 2>/dev/null` prints
them. Never `urgent: N`, never a count of "not this configuration's",
never a take's id, never a resource's name, identifier, region or
tag, never a path under `_private/` other than this specification's
own `_private/reset-001/` file names. **Of the clouds**: never an
account number, an image, instance, volume or snapshot id, or a
bucket's cloud name; a declared name (`coops-model`, `mnt_data`) is
public and may be written. **Of OPA**: the count of registrations
retired, never a server's name or id.

| Task | Record |
| --- | --- |
| D1-D12 (decided) | 2026-12-18, the operator, one at a time: every answer the default (plan, "The operator's answers (2026-12-18)"); D11's wording made in spec.md the same day |
| E1 (decided) | 2026-12-19, the operator, on T005 g's finding: **no dry run of the first launch**; T060 checks that no run was made since the bake. The dry run of the standing machine's launch (T067), after the release, stays |
| analysis | 2026-12-18, `/speckit-analyze 001`: 28 findings (4 critical, 9 high, 15 medium or low); every remedy applied on the operator's word "apply all remedies with the defaults", A1 (four branches) and A2 (one take before, one after) at their defaults; the specification amended (Feature Branch, the AWS edge case, FR-006, FR-012, FR-013, SC-006); these tasks rewritten (69 → 80) |
| T001 | 2026-12-18: only this branch's files changed (spec.md and specs/README.md modified; plan.md, research.md, data-model.md, quickstart.md, contracts/, tasks.md new); `.csis-version` reads `0.1.23.dev1`, the newest cs-image-system tag; `develop` is at `88b4f14`, the commit this plan started from; the default branch is `develop`; `ci.yml` runs `live` on every push, `perform` only on `main` or a dispatch, and a dispatch off `main` is dry (`IS_RECORD` needs `refs/heads/main`) |
| T002 | 2026-12-18: step 1, box 5 written at v3 ([quickstart.md](quickstart.md), "What T002 found"): the roots `oktagroups/group-generation` and `okta-tf-users/user-generation`; the copy made by the system's own `materialize` into a fresh destination under `_private/reset-001/` (a plain copy would plan with ciphertext); module source `../../../../tfmodules/okta_opa_module` resolves at the same depth; the external programs `cs-image-system identity export-gids` (read only) and `cs-image-system decrypt --json`; the variables named, no value read. No call to Okta or AWS |
| T003 | 2026-12-18: the empty text of the eight files written into [contracts/records.md](contracts/records.md) ("The exception commit"), from the installed release (its `engine/meta_state.py` the same as the tag's); a key with nothing after it loads as null and breaks the writers, so `[]`/`{}` are written; with `runs.yaml` empty the standing check reads identity as never executed, which T056's strict query is to show harmless |
| T004 | 2026-12-18: the exact declarations written into [contracts/declarations.md](contracts/declarations.md), each field with its CONFIGURATION section. Three corrections to the design: an image's and an OS builder's `runtimes` name an image builder (`{image_builder: pckr-ebs-ans}`), not a runtime; a modification item has no test field (`test-mods` applies it twice; `rpm -q tmux` is the `unless` guard and the in-bake `tests.packages`); `basic-rh-10`'s in-bake test `packages: [nfs-utils]` is dropped (it comes from the EFS prerequisite). `bash-remote`'s `config` key is not read and goes |
| T005 | 2026-12-18: seven answers written into [contracts/recorded-paths.md](contracts/recorded-paths.md) ("What T005 confirmed"), by two independent readers of the installed release: (a) yes; (b) the security group goes with the last instance, so 3 to destroy and no row left for T038; (c) no detachment recorded and none needed; (d) yes, with the entries; (e) yes and yes, and any applying instance-image run forgets every undeclared instance; (f) yes and yes, T032 not needed; (g) the first launch works only if no run generates the instance-image lifecycle between the bake and the release, so a dry first launch would block the release: the operator's answer E1 |
| T006 | 2026-12-19: root `just test` exit 0 with `CSIS` exported; on the operator's word "commit, merge and push T006", the plan, research, data model, quickstart, contracts, tasks, the spec's amendments and `specs/README.md` committed on `feature/001-reset-plan` and squash-merged into `develop` (kept); `3918b9d` on the kept branch, its squash `1c16a15` on `develop`, `git diff develop feature/001-reset-plan` empty, both pushed, `main` not; CI run 50477911378 (push): `verify` and `live` passed, every step they started succeeded, `perform` skipped (not `main`) |
| T007 | 2026-12-19: `develop` at `1c16a15`, already up to date with `origin/main`, the tree clean, `.csis-version` `0.1.23.dev1`. `just preflight`: the AWS session (profile `noaa`) had lapsed on 2026-12-17; Google Cloud's refreshes itself; docker answers. The operator renewed the AWS session; their own preflight then said the `aws` runtime plugin was not installed, because this repository's `.envrc` sets `CSIS` to cs-image-system-3's development venv, which lacks the families; with the pinned release exported after `.envrc` (step 1, box 1 at v3) preflight reads every session present; the operator's own run of box 1 at v3 (2026-12-19): already up to date, only `quickstart.md` and `tasks.md` changed, `cs-image-system 0.1.23.dev1`, `preflight: every session present`, on `develop`. The operator's word, 2026-12-19: "no release until T073" |
| T008 | 2026-12-19: the operator's take, `take: settled`, 12 minutes 3 seconds, regions restricted; `classify` then `accept` (on the operator's run, after the comparison was read: every difference was a resource of no class of this configuration's), `check: passed`. The private README's figures updated (aggregates only) |
| T009 | 2026-12-19: `scripts/inventory check` exit 0; `teardown-list` wrote the list, the same resources as the list of 2026-12-17; every kind on it is in data-model.md's table, the instance root's own security group and its two rules going with the decommission (T005 b). The counts by kind kept privately for T028 and T030. The seven counts: `this configuration's, recorded: 76`, `this configuration's foundation, kept: 16`, `this configuration's, unrecorded: 55`, `shared, kept: 35`, `unread: 0`, `unclassified: 0`, `differences: 0` |
| T010 | 2026-12-19: the operator's run of step 1, box 4 at v3: `just state-query --strict` `exit: 0`, "no drift: meta-state agrees with reality"; the summary's four counts `changed: 0`, `foreign: 0`, `missing: 0`, `stale: 0`, nothing unavailable; 2 notes: `coops-model` stopped (switched off, not drift) and `gce-test` declared and not launched yet. The JSON kept privately as `_private/reset-001/state-before.json` |
| T011 | 2026-12-19: the operator's run of step 1, box 5 at v4: each root copied by `materialize` into a fresh folder under `_private/reset-001/` (`oktagroups` 11 files, none carrying ciphertext; `okta-tf-users` 4 files, 1 carrying ciphertext); both plans "found no differences, so no changes are needed": `oktagroups: 0`, `okta-tf-users: 0`. Okta's baseline is unchanged; nothing written to the state, Okta or OPA |
| T012 | 2026-12-19: the tag message written in `_private/reset-001/tag-message.txt` (this specification, `0.1.23.dev1`, the seven counts, T010's and T011's results; no take id, no resource id); the operator's run of step 1, box 6 at v2: the annotated tag `001-reset-before` on `develop`'s HEAD `1c16a15`, pushed (a new tag on GitHub, no branch pushed); 42 `build_id` lines in the tag's `meta-state/lineage.yaml`; the tag's commit equals HEAD |

## Phase 1: Setup

**Purpose**: confirm, by reading the release, the points the design
left to the tasks, and merge the plan.

- [X] T001 Confirm the starting point, read only, and record it in
  `specs/001-reset-reference-configuration/tasks.md` (Records):
  `git status --short` lists only this branch's files; `.csis-version`
  reads `0.1.23.dev1`; `git -C ../cs-image-system-3 tag -l 'v0.1.2*'`
  shows `v0.1.23.dev1` as the newest release (research R13);
  `git log --oneline -1 develop` is the commit this plan started from
  or a descendant of it; `GH_PAGER=cat /usr/local/opt/gh/bin/gh repo
  view --json defaultBranchRef -q .defaultBranchRef.name` prints
  `develop` (if it prints `main`, research R4's account of CI's
  scheduled run is corrected before T007); `.github/workflows/ci.yml`'s
  triggers read (push on every branch runs `live`; `perform` only on
  `main` or a dispatch; a dispatch off `main` is dry).
- [X] T002 [P] Make step 1, box 5 of
  `specs/001-reset-reference-configuration/quickstart.md` exact for
  this tree: from `generated/identity/oktagroups/` and
  `generated/identity/okta-tf-users/` read the generation directory's
  name, the `.tfbackend.hcl` file's name, and every relative `source`
  path to `tfmodules/`; confirm that a copy at
  `_private/reset-001/plan-<root>/<generation directory>/` sits at
  the same depth, so the relative module paths resolve; read every
  `data "external"` block and name the program it calls, confirming
  that `PATH="$(dirname "$CSIS"):$PATH"` finds it; name the
  environment variables the two roots' providers read (from their
  `variables.tf` and provider blocks, never their values), all set by
  `.envrc`. Write the box at `v3` with what was found, keeping its
  summary by `-no-color` and `tail -3`. Make no call to Okta or AWS.
- [X] T003 [P] Read the release's writers for each file the records'
  exception empties
  (`packages/engine/src/cs_image_system/engine/meta_state.py` and the
  writer of each of `runs.yaml`, `releases.yaml`, `image-tests.yaml`,
  `mod-tests.yaml`, `verifications.yaml`, `login-proofs.yaml`,
  `pins.yaml`, `runtime-facts.yaml`, by `git -C ../cs-image-system-3
  show v0.1.23.dev1:<path>`), and write into
  `specs/001-reset-reference-configuration/contracts/records.md`
  ("The exception commit") the exact text each file holds when empty,
  as the writer would write it.
- [X] T004 [P] Fix the exact fields of the basics in
  `specs/001-reset-reference-configuration/contracts/declarations.md`
  from the release's documents at `v0.1.23.dev1`
  (`docs/CONFIGURATION.md` §5, §5.1, §5.3, §5.5, §7, §11.2, §11.2.1,
  §11.3) and the bash plugin's README: the OS-builder entry of
  `base-alma10` (taken field by field from today's `basic-rh-10`
  where it applies, the AWS runtime entry only), `imgfile-login`
  with `login-tools` (`type: bash-remote`, its `script`, its test
  `rpm -q tmux`), its `tests.post_bake` (`tmux -V` answering, the
  file `/var/lib/csis/launch-applied` present), `login-proof` and
  `login-node` (`machine_type: t3.small`, `storages: []`). Each field
  names its section.
- [X] T005 Confirm seven behaviours from the release's code at
  `v0.1.23.dev1` and write each into
  `specs/001-reset-reference-configuration/contracts/recorded-paths.md`
  with the file and function read:
  (a) whether a real `cloud-decommission` of an instance that was
  never launched (`gce-test`) runs `forget_decommissioned` and drops
  its pin and launch parameters (`launch_params.py`); where no, T025
  applies.
  (b) whether the aws instance root's security group stays when the
  root holds no instance (the `aws_instance` module and the
  `open-tofu` emission); decided here, before the walk: the answer
  fixes the plan count T022 expects and whether T038 accepts that
  group and its rules as the one row left (research R3, R9).
  (c) whether a decommission records the detachment of `mnt_data`,
  `efs-scratch` and `gce_data`, so that they may leave `active`
  (`record_detachments`, `storage_state.py`); where no, a task is
  added before T033 to record the detachments by the system's own
  path.
  (d) whether a storage builder may be undeclared once every storage
  it built is a `destroyed` tombstone (`validation_rules.py`,
  `storage_state.py`).
  (e) whether `--undeclare instance:<name>` is accepted for an
  instance that is no longer declared, and whether `just validate`
  and `just record` accept records that still pin builds of
  undeclared instances and series; where the first is no, T021 to
  T024 use `just cloud-launch <runtime> yes` and then `just
  cloud-launch <runtime>` (the declarative form: the root plans the
  undeclared instance's destruction); where the second is no, stop
  for the operator's decision.
  (f) whether validation accepts `state: destroyed` on a storage that
  a recorded instance still attaches, and whether the strict state
  query passes while storages declared `destroyed` still stand;
  where either is no, T017 moves to T032 (`feature/001-storages`,
  after the images).
  (g) how an ephemeral instance pins and launches a build that is not
  yet released under `require_released_builds: true` (`release.py`
  `validate_released_pins` and `release_grace`, `lineage.py`
  `pinned_instance_build`); where the system refuses it, the walk
  stops at T060 for the operator's decision. (Answered: the order
  works only if no run generates the instance-image lifecycle between
  the bake and the release; the dry first launch is dropped, E1.)
- [X] T006 Run `just test` at the root, with `CSIS` exported (markdown
  only: the acceptance tests are enough), and record its exit code.
  **The operator's word**: commit spec.md, plan.md, research.md,
  data-model.md, quickstart.md, contracts/, tasks.md and
  `specs/README.md` on `feature/001-reset-plan`; finish it into
  `develop` (squash, keep), `git diff develop feature/001-reset-plan`
  empty, both pushed, `main` not. Record the commits and the CI run
  of the push.

**Checkpoint**: the plan and the tasks are on `develop`.

---

## Phase 2: Foundational (before anything is removed)

**Purpose**: FR-000, FR-001, FR-002. Nothing is removed until all six
pass.

**⚠️ CRITICAL**: no teardown step starts until this phase is
recorded.

- [X] T007 Step 1, box 1: `develop` caught up by fast-forward, the
  tree clean. Record that no cs-image-system release is planned
  before T073 (the operator's word) and that `.csis-version` still
  reads `0.1.23.dev1`.
- [X] T008 **The operator's run** (D4): step 1, box 2: a fresh take,
  `take: settled`, accepted by 002's quickstart ("the re-take",
  boxes 2 to 4). It is the first of the reset's two takes (the
  analysis's A2: one before, one after, T037). Update the figures in
  `_private/account-inventory/README.md` (aggregates only). Record
  the date and that it was accepted.
- [X] T009 Step 1, box 3: `scripts/inventory check` passes and
  `scripts/inventory teardown-list` writes the list. Compare every
  row's kind with the table "The list, kind by kind" in
  `specs/001-reset-reference-configuration/data-model.md`: a kind not
  there stops the walk. Keep the list's counts by kind in
  `_private/reset-001/list-before-by-kind.txt` for T028 and T030.
  Record the seven count lines only.
- [X] T010 **The operator's run**: step 1, box 4: `just state-query
  --strict --json` saved to `_private/reset-001/state-before.json`,
  then `just state-query --strict` exit 0. Record the summary's four
  counts and the notes' count (a stopped machine is a note).
- [X] T011 **The operator's run** (D2): step 1, box 5 at the version
  T002 wrote: the plan of each identity root (`oktagroups`,
  `okta-tf-users`) exits 0. Record each root's exit code and the
  plan's summary line. Exit 2 stops the reset for the operator's
  decision (user story 2, scenario 1).
- [X] T012 **The operator's run** (D8): write
  `_private/reset-001/tag-message.txt`: "Specification 001: the
  commit before the reset", the release `0.1.23.dev1`, T009's seven
  count lines, and T010's result. Then step 1, box 6: the annotated
  tag `001-reset-before` on `develop`'s HEAD with that message,
  pushed; `git show "001-reset-before^{commit}":meta-state/lineage.yaml
  | grep -c build_id` is not 0; `git rev-parse
  "001-reset-before^{commit}"` equals HEAD. Record the commit and the
  count.

**Checkpoint**: the inventory's list is written and matches the
model, the records agree with reality, Okta's baseline is taken, and
the old configuration is one tag away.

---

## Phase 3: User Story 1 - The clouds hold only what the configuration declares (Priority: P1) 🎯 MVP

**Goal**: every instance, image and storage of the old configuration
removed through its recorded path, one kind at a time, the records
true after each.

**Independent Test**: after T038, `just state-query --strict` passes
with nothing recorded but the identities, `just cloud-empty
gcloud-east1` passes, and the re-take's list holds no row (or only
the instance root's own security group, per T005 b).

### The teardown's declarations, on `feature/001-teardown` (step 2)

- [ ] T013 [US1] Start `feature/001-teardown` from `develop` (caught
  up), by `git flow feature start 001-teardown`.
- [ ] T014 [US1] In `instances/instances.yaml`, remove `gce-test` and
  `coops-model` and their comments, leaving `instances: []` with one
  comment naming this specification.
- [ ] T015 [P] [US1] Remove `images/image1.yaml`, `images/image2.yaml`
  and `images/image3.yaml` (the seven instance-image series).
- [ ] T016 [P] [US1] In `cfg/os-builders.yml`, remove the series
  `my-deb-11`, `basic-rhel-9` and `basic-rh-10`.
- [ ] T017 [P] [US1] Only if T005 f allows it: in
  `storages/storage0.yaml` and `storages/gce.yaml`, give each of
  `mnt_data`, `default-bucket`, `efs-storage`, `efs-scratch`,
  `gce_data` and `gce_bucket` the line `state: destroyed`, and nothing
  else changed; the storage builders stay declared (research R3).
  Otherwise record "moved to T032".
- [ ] T018 [P] [US2] In `cfg/_config.yml`, set `apply_identity: false`
  (D3), with a comment naming this specification; nothing else
  changed in this file on this branch.
- [ ] T019 [US1] `just validate`, `just record`, `just test`, each
  exit 0; read every changed file under `generated/` and
  `meta-state/` one by one; confirm that `just record` appended no
  `op: bind` to `meta-state/pins.yaml` (no instance is declared) and
  that the `gcloud-east1` roots' emission change is in this commit
  (the guard, research R4). Record the files changed by count and the
  three exit codes.
- [ ] T020 [US1] **The operator's word**: commit T014 to T019 on
  `feature/001-teardown`; finish it into `develop` (squash, keep,
  **without `--push`**), the diff empty; neither branch pushed (they
  go at T026). Then step 2's box: the fast-forward accepted, the log
  line the squash commit, `just config-drift` exit 0. Record both
  commits.

### Machines (step 3)

- [ ] T021 [US1] **The operator's run**: step 3, box 1: `just
  cloud-decommission aws-east2-runtime coops-model yes` (or T005 e's
  form). The runner script's gate line allows
  `module.instance_coops_model` and nothing else. Record the gate
  line's addresses.
- [ ] T022 [US1] **The operator's run**: step 3, box 2: the real
  `just cloud-decommission aws-east2-runtime coops-model`. Record the
  plan's summary line (`3 to destroy`: T005 b), "registrations
  retired: N" (the decommission's one OPA write, research R3; no
  server name or id), and the commit the run made.
- [ ] T023 [US1] **The operator's run** (D9): step 3, box 3: `just
  cloud-decommission gcloud-east1 gce-test yes`; the gate line names
  `gce-test`'s module and nothing else. Record.
- [ ] T024 [US1] **The operator's run**: step 3, box 4: the real
  `just cloud-decommission gcloud-east1 gce-test`; `grep -c '^
  gce-test:' meta-state/pins.yaml meta-state/launch-params.yaml`.
  Record the commit and both counts; a count of 1 sends T025 to the
  fallback.
- [ ] T025 [US1] Only if T024 counted 1: step 3, box 5: `just cli
  forget instance gce-test`, then both counts 0. Otherwise record
  "not needed". Either way before T027: a pin left at the Google
  Cloud build makes T030 refuse.
- [ ] T026 [US1] **The operator's run and word**: the step's end
  (`just record && just config-drift && just state-query --strict`,
  then `git push origin develop`), and `git push origin
  feature/001-teardown`. Record the four query counts, the pushed
  commit, and the CI run id of the push with its result.

### Images (step 4)

- [ ] T027 [US1] **The operator's run**: step 4, box 1: `just
  cloud-dispose-images aws-east2-runtime yes` lists every recorded
  AWS build and refuses none. Record the number listed (it equals
  the AWS builds in `meta-state/lineage.yaml`).
- [ ] T028 [US1] **The operator's run**: step 4, box 2: `just
  state-query --strict` exit 0, then the real `just
  cloud-dispose-images aws-east2-runtime`. Compare the images and
  snapshots disposed with `_private/reset-001/list-before-by-kind.txt`,
  privately. Record the number disposed, "equal" or "differs" (never
  the counts by kind), and the commit.
- [ ] T029 [US1] **The operator's run**: step 4, box 3: `just
  state-query --strict` exit 0, then `just cloud-dispose-images
  gcloud-east1 yes` lists the one recorded Google Cloud build and
  refuses none. Record.
- [ ] T030 [US1] **The operator's run**: step 4, box 4: the real
  `just cloud-dispose-images gcloud-east1`; `grep -c build_id
  meta-state/lineage.yaml` prints 0. Compare as T028. Record the
  commit and "equal" or "differs".
- [ ] T031 [US1] **The operator's run and word**: the step's end, as
  T026 (without the feature branch). Record the counts, the commit
  and the CI run.

### Storages (step 5)

- [ ] T032 [US1] Only if T017 recorded "moved to T032": on
  `feature/001-storages`, started from `develop`, T017's change;
  `just validate`, `just record`, `just test`, each exit 0, the
  changed files read; **the operator's word**: commit, finish (squash,
  keep), the diff empty, both pushed. Otherwise record "not needed".
- [ ] T033 [US1] **The operator's run**: step 5, box 1: `just
  state-query --strict` exit 0, then `just dry storage`: the runner
  scripts allow the destruction of the six storages and nothing else.
  Record the allowed addresses by root.
- [ ] T034 [US1] **The operator's run**: step 5, box 2: `just
  state-query --strict`, then `just run storage`; the run commits.
  Record the commit and `storage-state.yaml`'s eight `destroyed`
  states.
- [ ] T035 [US1] **The operator's run and word**: the step's end, as
  T031. Record.

### The emptiness checks (step 6)

- [ ] T036 [US1] **The operator's run**: step 6, box 1: `just
  cloud-empty gcloud-east1` exit 0. Record.
- [ ] T037 [US1] **The operator's run**: step 6, box 2: a re-take,
  settled and accepted, the reset's second and last take. Update the
  figures in `_private/account-inventory/README.md`. Record the date.
- [ ] T038 [US1] Step 6, box 3: `scripts/inventory check` passes and
  `scripts/inventory teardown-list` holds no row (T005 b found that
  the instance root's own security group goes with `coops-model`, so
  FR-006's allowance for it, amended 2026-12-18, is not needed). Any
  row is reported to the operator by kind and
  by the step that should have removed it, and the walk stops for
  their decision; nothing is deleted by hand. Record the seven count
  lines.

**Checkpoint**: user story 1 holds; nothing of the old configuration
stands but the identity state, the backends and, if T005 b says so,
the instance root's own security group (FR-006).

---

## Phase 4: User Story 2 - Okta is exactly as it was (Priority: P1)

**Goal**: show, after the teardown, that no Okta or OPA object moved.

**Independent Test**: the identity files are unchanged since the tag
apart from the run id, both identity plans exit 0, and the strict
query's view of the groups reads as it did in T010.

- [ ] T039 [P] [US2] Step 6, box 4: the `git diff --exit-code` of the
  identity files against `"001-reset-before^{commit}"` prints
  nothing; `meta-state/identity.yaml` and the `oktagroups` and
  `okta-tf-users` entries of `meta-state/state-locations.yaml` match
  the tag's with their `run:` lines stripped (research R5; "unchanged"
  means unchanged apart from the run id). Record the four lines.
- [ ] T040 [US2] **The operator's run**: step 1, box 5 again: both
  identity plans exit 0. Record each root's exit code.
- [ ] T041 [US2] **The operator's run**: `just state-query --strict
  --json` saved to `_private/reset-001/state-after-teardown.json`;
  compare its groups' view with `_private/reset-001/state-before.json`
  field by field (each group's gid, memberships, enrollment tokens,
  resource group, user and admin policies; the workload role, the CI
  policy, the connection), read only, on the operator's machine.
  Record "the same" or the names of the fields that differ, never
  their values.

**Checkpoint**: user story 2 holds after the teardown; T071 checks it
again at the end.

---

## Phase 5: User Story 3 - The smallest configuration proves the system end to end (Priority: P2)

**Goal**: the rewritten configuration bakes, proves, releases and
stands a machine a member and CI log into.

**Independent Test**: T073's run on `main` passes with each job's
steps shown to have run, after T058 to T072 each passed.

### The rewrite, on `feature/001-rewrite` (step 7)

- [ ] T042 [US3] Start `feature/001-rewrite` from `develop` (caught
  up), by `git flow feature start 001-rewrite`.
- [ ] T043 [P] [US3] In `cfg/runtime-builders.yml`, remove the
  runtimes `aws-east1` and `west1`; `aws-east2-runtime`,
  `gcloud-east1` and `docker-orbstack` unchanged.
- [ ] T044 [P] [US3] In `cfg/image-builders.yml`, keep `pckr-ebs-ans`
  only (remove `some-other-builder`, `pckr-gce-ans`, `packer-docker`);
  in `cfg/instance-builders.yml`, keep `open-tofu` only (remove
  `tofu-gce`, `tofu-docker`).
- [ ] T045 [P] [US3] Remove `cfg/storage-builders.yml`,
  `storages/storage0.yaml` and `storages/gce.yaml` (allowed by T005 d;
  if T005 d found otherwise, keep the builders and record why).
- [ ] T046 [P] [US3] In `cfg/mod-builders.yml`, keep `bash-remote`
  only, made `is_default: true`, its meaningless `config` keys
  removed; remove `setup_dask.yml`, `mod_image.sh`, `playbooks/`,
  `setup_data_science.yml` and `modify_image.yml`.
- [ ] T047 [P] [US3] Remove `cfg/state-backends.yml`,
  `cfg/state-gcm.yml` and `base_images/`.
- [ ] T048 [P] [US3] In `cfg/_config.yml`, remove `some_key` and
  `another_key`; nothing else changed.
- [ ] T049 [US3] In `cfg/os-builders.yml`, declare `base-alma10` as
  T004 wrote it in `contracts/declarations.md`, with a comment giving
  its reason (research R8; FR-012 asks it of every new declaration).
- [ ] T050 [US3] Write `images/login.yaml`: `imgfile-login` with
  `login-tools` and its tests as T004 wrote them, with a comment
  giving each part's reason (research R8, D7, D10).
- [ ] T051 [US3] In `instances/instances.yaml`, declare `login-proof`
  only (D1: `login-node` comes at T066), with its reason.
- [ ] T052 [P] [US4] In `README.md`: "What stands" says what is
  declared to stand by design (one standing machine, `login-node`,
  once T068 has launched it; nothing on Google Cloud; no storage) and
  points to the records for what stands; the `efs-storage` decision
  is closed (destroyed by specification 001, on the operator's word
  of 2026-12-06); the `just cloud-cycle gcloud-east1` example, "on AWS
  and GCE" and the provisioning files' names corrected (plan,
  Principle X rows 1 to 3) (FR-017).
- [ ] T053 [P] [US4] Search this repository, outside `specs/`,
  `meta-state/`, `generated/` and `scripts/` (002's inventory, whose
  fixtures name things of their own), for every name the reset
  removes (the series, instances, storages and runtimes of
  [data-model.md](data-model.md), "The old configuration") and
  correct each statement that names one as standing; record the
  search command and its count of hits left (history only).
- [ ] T054 [US3] `just validate` exit 0; `just record`; `just test`
  exit 0; read every changed file under `generated/` one by one.
  `just test-mods` is not run yet (T056). Record the exit codes.
- [ ] T055 [US3] The records' exception (D5), **only on the
  operator's approval in their own words**, asked for in its own
  last paragraph: one commit on `feature/001-rewrite` with nothing
  else in it, emptying exactly the files of
  [contracts/records.md](contracts/records.md) to the text T003
  wrote, and removing `aws-east1` and `west1` from
  `meta-state/runtime-facts.yaml`; its message names this
  specification, research R6, the approval quoted, and the tag the
  old entries are read behind (T012 showed it holds them). Record the
  commit and the approval's words.
- [ ] T056 [US3] After T055: `just validate`, `just record`, `just
  state-query --strict`, each exit 0; then `just test-mods --strict`
  (docker) tests `login-tools` and passes, one tested, with no cached
  result (the analysis's L3). Record the exit codes and the test-mods
  line.
- [ ] T057 [US3] **The operator's word**: commit T043 to T054 and
  T056's record (T055 is its own commit, before); finish
  `feature/001-rewrite` into `develop` (squash, keep; the squash
  message names T055's commit on the kept branch), the diff empty,
  both pushed, `main` not; on `develop`, `just config-drift` exit 0.
  Record both commits and the CI run of the push.

### Bake, prove, release (step 8)

No `just record` and no push from T058 to T064.

- [ ] T058 [US3] **The operator's run**: step 8, box 1: `just
  cloud-bake aws-east2-runtime yes` plans `base-alma10` and
  `imgfile-login` on `aws-east2-runtime` and nothing else. Record.
- [ ] T059 [US3] **The operator's run**: step 8, box 2: the real
  `just cloud-bake aws-east2-runtime`; `grep -c build_id
  meta-state/lineage.yaml` prints 2. Record the commit and the time
  it took.
- [ ] T060 [US3] **No dry form of the first launch** (T005 g; the
  operator's answer of 2026-12-19, E1): step 8, box 3: `git log
  --oneline -1` is T059's bake commit and `git status --short` is
  empty, so no run has been made since the bake. A dry launch here
  would pin `login-proof` to the unreleased build and every later
  run, the release included, would refuse. Record both lines.
- [ ] T061 [US3] **The operator's run**: step 8, box 4: the real
  `just cloud-launch aws-east2-runtime`: `login-proof` launches,
  verifies, records a passing post-bake result in
  `meta-state/image-tests.yaml`, and is torn down. Record the commit,
  the result, and that nothing of it stands.
- [ ] T062 [US3] **The operator's run**: step 8, box 5, first
  command: `just state-query --strict` exit 0. Record the counts.
- [ ] T063 [US3] **The operator's run**: step 8, box 5, second
  command: `just dry release` names the new `imgfile-login` build for
  `default` and nothing else. Record.
- [ ] T064 [US3] **The operator's run**: step 8, box 6: `just run
  release`; `meta-state/releases.yaml` names the new build for
  `default`. Record the commit.
- [ ] T065 [US3] **The operator's run and word**: the step's end, as
  T031. Record the counts, the commit and the CI run.

### The standing machine, on `feature/001-standing` (step 9)

- [ ] T066 [US3] Start `feature/001-standing` from `develop` (caught
  up); in `instances/instances.yaml`, declare `login-node` as T004
  wrote it, with its reason; `just validate`, `just record` (it binds
  `login-node` to the released build: `op: bind` in
  `meta-state/pins.yaml`), `just test`, each exit 0. **The operator's
  word**: commit, finish (squash, keep), the diff empty, both pushed,
  `main` not. Record the commits and the build `login-node` is bound
  to (its series and date, not an image id).
- [ ] T067 [US3] **The operator's run**: step 9, box 1: `just
  cloud-launch aws-east2-runtime yes`: the gate allows `login-node`
  and the ephemeral `login-proof`, and nothing is destroyed. Record.
- [ ] T068 [US3] **The operator's run**: step 9, box 2: the real
  `just cloud-launch aws-east2-runtime`: `login-node` launches from
  the released build and spends the pool's first free alias (the last
  commented line of `meta-state/aliases.txt`). Record the commit, the
  alias, and the plan's summary line.
- [ ] T069 [US3] **The operator's run**: step 9, box 3: `just
  cloud-verify aws-east2-runtime login-node sft` ends in
  `cloud-verify: login through the managed policy confirmed` (a
  member's login, FR-015). Record.
- [ ] T070 [US3] **The operator's run and word**: `just test`, then
  the step's end, as T031. Record the exit codes, the query's counts,
  the commit and the CI run.
- [ ] T071 [US2] At the end: T039's checks again (four lines, each
  `same`), both identity plans exit 0 (step 1, box 5), and the
  groups' view saved to `_private/reset-001/state-end.json` reads as
  in `_private/reset-001/state-before.json` (as T041). Record
  (SC-003).

### The dry run of CI, then `main` (step 10)

- [ ] T072 [US3] **The operator's run**, while `login-node` runs:
  step 10, box 1: `gh workflow run ci.yml --ref develop -f mode=dry`,
  its run found by id and watched to the end; it passes. Read each
  job's summary: the guard on `gcloud-east1` passed, and
  `cloud-perform aws-east2-runtime` would bake nothing. Record the run
  id and each job's verdict.
- [ ] T073 [US3] **The operator's word and run**, while `login-node`
  runs: step 10, box 2: `git push origin develop:main`; the run on
  `main`, found by id and watched, passes. Read each job's summary:
  `perform`'s guard on `gcloud-east1` passed, `just cloud-perform
  aws-east2-runtime` baked nothing, the login proof logged into
  `login-node` as the workload, the strict state query passed. Record
  the run id and each job's verdict (FR-016).
- [ ] T074 [US3] FR-016's last clause, at the operator's choice: if
  they later push `main` with `login-node` stopped, read that run's
  login proof: it skips and says so; record the run id and the line.
  If they make no such push, record "not exercised: the operator's
  choice" (the analysis's L5).

**Checkpoint**: user story 3 holds; after T073 `login-node`'s power
state is the operator's.

---

## Phase 6: User Story 4 - Nothing is left saying what is no longer true (Priority: P3)

**Goal**: every live proof says what it finds, and every statement
elsewhere is corrected or named.

**Independent Test**: each row of research R11 has its after-state
recorded from a run, and each owed row of the plan's Principle X
table has its change made or named in cs-image-system.

- [ ] T075 [US4] For each row of research R11, record in
  `specs/001-reset-reference-configuration/tasks.md` (Records) what it
  found after the reset, from T056, T070, T072 and T073's runs: the
  guard, the strict query, `test-mods` (one tested), `validate` and
  `config-drift`, `cloud-perform`, the login proof (into
  `login-node`); and, by the operator's hand if they choose, one run
  of `opa-workload-probe.yml` judging the role with `login-node`
  standing. A row that failed or passed without running becomes a
  task appended here (SC-006).
- [ ] T076 [US4] **The operator's word** (D12): in cs-image-system,
  by that repository's own process, the documents change for the
  plan's Principle X rows 6 to 14 and the `verify login` exit-code
  statement; this task records the change's branch or specification
  and its commit, or the reminder it became. Nothing is edited there
  from this repository's branches.
- [ ] T077 [US4] Confirm that T076's change raises cs-image-system's
  F44 review, whose trigger is this reset (cs-image-system
  `REMINDERS.md`), and record where.

**Checkpoint**: user story 4 holds.

---

## Phase 7: Polish & the definition of done

- [ ] T078 Fill every row of the Records above; set
  `specs/001-reset-reference-configuration/spec.md`'s status line and
  its row and history entry in `specs/README.md` (Tasks, State) to
  the state reached.
- [ ] T079 `/speckit-converge 001`, by an independent reader, after
  T078; every task it appends is done before T080.
- [ ] T080 Record the constitution's six points of done, each with
  its evidence: every task checked and recorded; converge appended
  nothing or its tasks are done; the quickstart walked (T007 to
  T073); every branch squash-merged and kept; every real run's
  records committed and pushed and `just state-query --strict`
  passing after (T070); the status line and the row saying
  **complete** with the date. **The operator's word**: commit and
  push the closing records on `develop` (caught up), `main` not.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: none; T006 needs T001 to T005.
- **Foundational (Phase 2)**: after T006 is merged; T007 → T008 →
  T009 → T010 → T011 → T012, in order.
- **User story 1 (Phase 3)**: after T012. The teardown's branch (T013
  to T020, merged, not pushed) → machines (T021 to T026; the
  teardown's branch and `develop` pushed at T026) → images (T027 to
  T031) → storages (T032 to T035) → emptiness (T036 to T038).
- **User story 2 (Phase 4)**: after T038. T018 is on the teardown's
  branch. T071 after T070.
- **User story 3 (Phase 5)**: after T041. The rewrite's branch (T042
  to T057; T055 before T056) → bake, prove, release (T058 to T065;
  no record or push before T065) → the standing machine (T066 to
  T070) → T071 → the dry dispatch (T072) → `main` (T073) → T074 at
  the operator's choice.
- **User story 4 (Phase 6)**: T052 and T053 inside the rewrite's
  branch; T075 after T073; T076 and T077 after T073.
- **Polish (Phase 7)**: after every story.

### User Story Dependencies

The stories are sequential in time: the teardown (US1) must finish
before Okta can be shown untouched by it (US2), the basics (US3) are
written only on an empty account, and the statements (US4) describe
the end state. Each is independently checked by its own test.

### Within each step

A declaration change → its branch merged → the dry form → its
reading → the strict query → the real run → the step's end (`just
record`, `just config-drift`, the strict query) → `develop` pushed
and its CI run recorded.

### Parallel Opportunities

- T002, T003 and T004 (different files, read only).
- T015, T016, T017 and T018 on the teardown's branch.
- T043 to T048, T052 and T053 on the rewrite's branch.
- No real run is parallel with another: each changes the records.

## Parallel Example: User Story 1

```text
On feature/001-teardown, after T014:
  T015 remove images/image1.yaml, image2.yaml, image3.yaml
  T016 remove the three series from cfg/os-builders.yml
  T017 state: destroyed in storages/storage0.yaml and storages/gce.yaml
  T018 apply_identity: false in cfg/_config.yml
```

## Parallel Example: User Story 3

```text
On feature/001-rewrite, after T042:
  T043 cfg/runtime-builders.yml     T046 cfg/mod-builders.yml and the old mod files
  T044 image and instance builders  T047 the placeholder files and base_images/
  T045 storage builders and files   T048 cfg/_config.yml keys
  T052 README.md                    T053 the search for removed names
```

## Implementation Strategy

### MVP first (Setup, Foundational and User Story 1)

The teardown is the part that cannot be undone. After T038 the clouds
hold nothing of the old configuration and the records say so; the
walk may pause there for as long as the operator wants, with
`develop` pushed and `main` waiting.

### Incremental delivery

1. Phases 1 and 2: the plan merged, the baseline taken, the tag.
2. Phase 3: the teardown's declarations, then the teardown, one kind
   at a time, each recorded.
3. Phase 4: Okta shown untouched.
4. Phase 5: the basics, the proof, the dry dispatch, `main`.
5. Phase 6: the statements.
6. Phase 7: done.

## Coverage

| Requirement | Tasks |
| --- | --- |
| FR-000 | T008, T009, T038 |
| FR-001 | T010, T011 |
| FR-002 | T012 |
| FR-003 | research R11, T075 |
| FR-004 | T017, T021 to T030, T032 to T034 |
| FR-005 | T026, T031, T035 (each step's end; the order of Phase 3) |
| FR-006 | T036 to T038 |
| FR-007 | T009, T021, T023, T033 (the gate lines), T028, T030 (the counts compared), T038 |
| FR-008 | T039, T071 |
| FR-009 | T018, T022 (registrations only), T040, T041, T071 |
| FR-010 | T043 to T051, T066 |
| FR-011 | T043, T047 (kept parts unchanged), T068 (the alias) |
| FR-012 | T004, T049 to T051, T066 |
| FR-013 | T028, T030, T034, T055, T056 |
| FR-014 | T058 to T068 |
| FR-015 | T069, T073 |
| FR-016 | T070, T072, T073, T074 |
| FR-017 | T052 |
| FR-018 | T053, T076 |
| SC-001 | T014 to T017, T043 to T051, T066 |
| SC-002 | T028, T030, T034 to T038, T059 |
| SC-003 | T011, T040, T041, T071 |
| SC-004 | T026, T031, T035, T062, T065, T070 |
| SC-005 | T064, T069, T073 |
| SC-006 | T053, T056, T075, T076 |
| SC-007 | T012 |
| D1 to D12 | D1: T013, T042, T066; D2: T002, T011, T040, T071; D3: T018; D4: T008, T037; D5: T003, T055; D6: T039 (`pxproof` unchanged); D7: T004, T049 to T051, T066; D8: T012; D9: T023 to T025; D10: T050, T056; D11: done 2026-12-18; D12: T076, T077 |
| The analysis's remedies | C1: T026, T031, T035, T065, T070; C2: T028, T029, T033, T034, T062; C3/A1: Working rules, plan's Complexity Tracking; C4/H1: Phase 3's order; T005 e-g; H3: T024, T025; H4: T039; H5: T022; H6: T023, T029, T063, T067, T072 (not the first launch: T060, E1); H9: T038; M1: T002; M2: T012; M3: T001, Working rules; M4/A2: T008, T037; M5: T028, T030; M6: T058 to T064; M9: T012; L1: T003; L3: T054 to T056; L4: T039, T068; L5: T074; L6: Working rules (quoting), T072, T073 (run ids), T053 |

## Notes

- A failed real run leaves the records saying what stands
  (acceptance scenario 2): the step is run again after the operator
  reads why; no record is dropped to get past it.
- How long each real step takes is unknown until it runs; each record
  gives the time it took, which becomes the estimate for the next.
- The account's networking, the state backends and anything not on
  the list are never touched (FR-007, FR-011).
