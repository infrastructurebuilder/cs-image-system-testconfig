# Implementation Plan: The reference configuration starts again from basics, with Okta untouched and its history kept

**Branch**: `feature/001-reset-plan` | **Date**: 2026-12-17 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/001-reset-reference-configuration/spec.md`

**Note**: This template is filled in by the `/speckit-plan` command; its definition describes the execution workflow.

## Summary

The operator ends the old configuration in the clouds and writes the
smallest one that still proves the system end to end, with Okta
untouched and the old configuration one tag away.

The plan writes no program. It is a walk of the release's own
recipes, on the release this repository pins (`0.1.23.dev1`), in an
order that keeps the records true at each step:

1. **Before**: a take of 002's inventory accepted, its `check`
   passing and its list of what the reset would delete written; the
   strict state query passing; the identity plan, run dry, proposing
   no change; an annotated tag on the commit the reset starts from.
2. **The teardown**: first a branch that removes the instances and
   series, marks the six storages `destroyed` and sets
   `apply_identity: false`, merged into `develop` (DAILY_DRIVER §4.1:
   undeclare, then let the gated runs remove); then, each step dry
   first and real second, from `develop`: the machines
   decommissioned, every recorded image disposed of on both runtimes,
   and one storage run. Every row on 002's list is reached by one of
   these three recorded paths; nothing is deleted directly in a
   cloud. Each step ends with `just record`, `just config-drift` and
   the strict state query passing, and `develop` pushed.
3. **The emptiness checks**: the strict state query, Google Cloud's
   emptiness check, a re-take whose list holds nothing, and the
   identity checks.
4. **The rewrite**: three runtimes, one AlmaLinux 10 base image, one
   instance image with one bash modification, an ephemeral instance
   that proves it, no storage, nothing on Google Cloud; then the
   records' exception, the one commit made by hand on the operator's
   approval, which empties the journals and release records no command
   can empty.
5. **The proof**: bake, the ephemeral proof, the strict state query,
   the release (the release and the standing machine's launch dry
   first; the first launch without a dry form, since a dry launch
   there would pin the ephemeral to the unreleased build: T005 g, E1;
   no record between the bake and the release), the standing instance declared
   and launched, a member's login, a dry dispatch of CI on `develop`,
   and CI's run on `main` with its workload login.

Okta is carried unchanged apart from the run id every run writes, `apply_identity` becomes `false`, and
no recipe that runs the identity lifecycle is used.

The design is in [research.md](research.md); the entities in
[data-model.md](data-model.md); the recorded paths, the records and
the declarations in [contracts/](contracts/); the walk in
[quickstart.md](quickstart.md).

This plan writes design only. Twelve points were the operator's to
decide before the tasks; the operator answered all twelve on
2026-12-18, each with its default ("Decisions for the operator",
"The operator's answers"). The analysis of the same day found 28
points in the plan and tasks; its remedies were applied on the
operator's word ("apply all remedies with the defaults"), with its
two questions answered by their defaults (A1, A2: Complexity
Tracking).

## Technical Context

**Language/Version**: none written. YAML declarations, read by
cs-image-system `0.1.23.dev1` with the families it pins (aws 0.2.0,
gcloud 0.2.3, okta-opa 0.2.1, packer 0.2.0, docker 0.1.23.dev1).

**Primary Dependencies**: the release's `Justfile` recipes
(`cloud-decommission`, `cloud-dispose-images`, `dry`/`run storage`,
`cloud-empty`, `cloud-bake`, `cloud-launch`, `run release`,
`cloud-verify`, `record`, `state-query`, `config-drift`, `test`);
002's `scripts/inventory` (`take`, `accept`, `check`,
`teardown-list`); OpenTofu, by hand, for the identity plan only (D2).

**Storage**: `meta-state/` (the records, written by runs; one
exception, D5), `generated/` (the emission), the S3 state backend
`s3-east2` (unchanged), `_private/` for what must not be published
(the inventory, the identity baseline).

**Testing**: the acceptance commands of Principle II: `just test`,
`just config-drift`, `just state-query --strict`, `just cloud-empty
gcloud-east1`, `scripts/inventory check`, and CI's run on `main`.

**Target Platform**: the AWS account and its region `us-east-2`; the
Google Cloud project; Okta and OPA (read, never changed); the
operator's local machine, where every real run is made.

**Project Type**: a configuration repository; the work is
declarations, records and runs.

**Performance Goals**: none. How long each step takes is unknown
until the walk measures it; the inventory's take took what its last
"took:" line said.

**Constraints**: nothing outside 002's list is touched (FR-000,
FR-007); nothing is deleted directly in a cloud (FR-004); no Okta or
OPA object is created, changed or destroyed (FR-009, Principle III);
every real run is the operator's, from `develop` (Development
Workflow); `main` is pushed only at the end, after a dry dispatch of
CI on `develop` (research R4, R10); one
release from start to end (R13); no cs-image-system release during
the reset (R4).

**Scale/Scope**: from 10 declared image series, 2 instances, 6
storages and 5 runtimes to 2, 2, 0 and 3; on AWS from 41 images
(with their snapshots), one machine, one volume, two filesystems and
one bucket to the new chain's two images and one small machine; on
Google Cloud from one image, one disk and one bucket to nothing.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

Checked against [the constitution](../../.specify/memory/constitution.md)
1.0.1.

| Principle | Result | How |
| --- | --- | --- |
| **I. Purpose first** | passes | The specification names its users (operators; an adopting team; a plugin author and whoever releases the system) and its `GOALS.md` line ("Operate as one or more lifecycles"). |
| **II. Acceptance is executable** | passes | It ends in commands that pass or fail: `just record`, `just config-drift` and `just state-query --strict` after each kind and at the end, `just cloud-empty gcloud-east1`, `scripts/inventory check` with an empty list, `just test`, `just config-drift`, the identity plan's exit code, and CI's run on `main` with each job's summary read. |
| **III. Nothing irreversible by default** | passes | Every real run has a dry form read first, passes the plan gate, and is the operator's. The things destroyed are named: the machine `coops-model`; every recorded image on both runtimes, released ones among them (the builds `current` names for `coops` and `default`); the six storages `mnt_data`, `default-bucket`, `efs-storage`, `efs-scratch`, `gce_data`, `gce_bucket`, with their contents (the operator's word of 2026-12-06). No Okta or OPA object is changed: the decommission's one OPA write retires the machine's own server registration, which the specification's edge case records as the ordinary life of a machine (research R3), and `apply_identity` becomes `false` (D3). |
| **IV. Records and emission are written by runs** | **one named exception** | Every record of a removed thing is dropped by the run that removes it. The run journal, the release records, the proofs and verdicts, the upgrade history and two runtimes' facts have no command that drops them; FR-013 asks for them to start empty. The specification provides for this case ("listed in the plan and dropped only with the operator's approval, as a named exception"), and the list is [contracts/records.md](contracts/records.md) (D5). Justified under Complexity Tracking. The strict state query passes before every real run: `cloud-decommission` runs it through `cloud-preflight`, and before the disposals, the storage run and the release it is run by hand, since those recipes do not (research R3). The run commits between the recorded steps are named under Complexity Tracking. |
| **V. Public by construction** | passes | No account number, cloud identifier or bucket name enters a public file: the list and its counts by kind stay in `_private/`, as does the identity baseline. The tag's message carries the seven public counts only. The hook is never bypassed. |
| **VI. The release owns its parts** | passes | No release-owned file is edited. The identity plan (D2) is OpenTofu run by hand on a private copy of the emitted roots; it edits nothing. Every word declared is one a released plugin registers. |
| **VII. A budget, and subtraction preferred** | passes | Stated below. Every count goes down or stays; the one thing added beyond the specification's list, a bash modification, carries its reason (D10). |
| **VIII. One source per fact** | passes | What stands is in the records; `README.md` names what is declared to stand by design and points to the records (research, "What the specification leaves open", 5). The declarations' meanings are cs-image-system's documents, linked in [contracts/declarations.md](contracts/declarations.md), not restated. |
| **IX. Tests guard what a user would meet** | passes | The new image's tests assert a package present and a command answering, and the launch applied; the modification's test asserts its package. A build is released only on its passing post-bake record. |
| **X. What a change makes false is part of the change** | passes | Listed below: this repository's statements are corrected by the reset; cs-image-system's are named as owed changes there (D12). |

### The additional constraints

| Constraint | Result |
| --- | --- |
| The `Justfile` is the single entry point, and it is the release's | holds: every step is a recipe, except the identity plan (D2) and the tag (`git`) |
| The command is the release `.csis-version` pins | holds: `0.1.23.dev1` from start to end; every record written by it |
| `develop` and `main` | holds: declarations on feature branches, real runs from `develop` caught up with `origin/main`; `main` pushed by the operator at the end only, after a dry dispatch of CI on `develop`; the teardown's branch is merged locally and `develop` is not pushed until the machines step has run |
| Credentials through the environment only | holds: the operator's `.envrc` |
| Google Cloud spending is the operator's own money | holds: nothing stands there afterwards; its monthly cost for this configuration goes to nothing |
| The AWS account and its networking are shared | holds: the networking is declared as it is and never changed; nothing off the list is touched |
| No overlays | holds: the decommission's undeclare is the transient `--undeclare`, not an overlay |

**Development workflow**: this plan names **real runs** (the
decommissions, the disposals, the storage run, the bakes, the
launches, the release). Point 5 of the definition of done applies:
each finishes, its records are committed and pushed, and the strict
state query passes afterwards. Each recorded step ends with `just
record && just config-drift && just state-query --strict` before
the push (research R4).

**Gates not passed cleanly**: Principle IV, for the records'
exception, justified below and made only on the operator's approval;
and three deviations from the workflow, each named below (the run
commits between recorded steps, four branches, two takes).

### Principle VII: the budget

| What | Before | After |
| --- | --- | --- |
| Declared image series | 10 (3 base, 7 instance) | 2 (1 base, 1 instance) |
| Declared instances | 2 (1 standing, 1 ephemeral) | 2 (1 standing, 1 ephemeral) |
| Declared storages | 6 | 0 |
| Declared groups | 6 (5 OPA, 1 POSIX) | 6, carried (D6) |
| Declared runtimes | 5 | 3 |
| Declared modifications | 5 | 1 (D10) |
| What stands on AWS | 41 images and their snapshots; one machine (stopped); one EBS volume; two EFS filesystems; one S3 bucket | two images and their snapshots; one `t3.small` machine, running at the proof and the operator's afterwards; its root volume |
| What stands on Google Cloud | one image, one disk, one bucket | nothing; the cost of this configuration there goes to nothing |
| A full bake of the tree | 12 series and runtime pairs | 2 |
| Records | 42 builds, 10 releases, 200 runs, 46 proofs, 27 verdicts, 12 post-bake results, 10 modification results | the new chain's only (D5); closed generations and tombstones kept |

**Growth, and its reason**: one modification, `login-tools`, beyond
the specification's list: without it `just test-mods --strict`
passes without running (SC-006, D10). One new standing machine
replaces the old one at a smaller size.

**Subtraction**: everything else.

### Principle X: what this change makes untrue

| # | Statement | Where | Corrected by |
| ---: | --- | --- | --- |
| 1 | "What stands": one durable machine (`coops-model`), one EBS volume, two EFS filesystems, an ephemeral GCE instance (`gce-test`) | [README.md](../../README.md), "What stands" | this specification, on the rewrite's branch (FR-017) |
| 2 | "`efs-storage` is declared, still holds what it held … the operator's decision, not yet taken" | `README.md` | this specification: closed, the storage destroyed by the reset (FR-017) |
| 3 | the `just cloud-cycle gcloud-east1` example; "on AWS and GCE"; the provisioning files named | `README.md` | this specification |
| 4 | "Emptiness on AWS is shown by the strict state query and by asking AWS for what carries this configuration's mark" | [spec.md](spec.md), Edge Cases | **done** 2026-12-18 (the analysis's remedies): the edge case now says a re-take of 002's list shows it (research R9) |
| 5 | the specification's branch, `feature/001-reset-reference-configuration` | spec.md, [specs/README.md](../README.md) | **done** 2026-12-18: the specification's Feature Branch line names the branches of D1 (the specification's name is 41 characters; this repository's live job fails on branch names over 38); specs/README.md names `feature/001-reset-plan` |
| 6 | GCP housekeeping: "What stands by decision: one released instance image and one base image … and the declared persistent disk `gce-data`"; the billing table naming `gce-test`, the released image, the `gce-data` disk | cs-image-system `REMINDERS.md` | **owed** in cs-image-system (D12) |
| 7 | F44's next review "once the entire reference set has been rebuilt" | cs-image-system `REMINDERS.md` | not false; the reset is its trigger: raised when the reset is done (D12) |
| 8 | the standing model node `coops-model` (a `c5n.4xlarge` standing 24/7 owning `mnt_data`) and its cost | cs-image-system `docs/OPERATIONS.md` | **owed** (D12) |
| 9 | `just cloud-cycle gcloud-east1`, `just cloud-decommission gcloud-east1 gce-test`; "the reference keeps its GCE roots on S3"; "The live subnets and `mnt_data` declare their zones" | cs-image-system `docs/OPERATIONS.md` | **owed** (D12) |
| 10 | `cd ../cs-image-system-testconfig && just cloud-cycle gcloud-east1` | cs-image-system `docs/DAILY_DRIVER.md` | **owed** (D12) |
| 11 | "The released `imgfile-basic-dask` image installs dask and git and nothing else" | cs-image-system `docs/DESCRIPTION.md` | **owed** (D12) |
| 12 | "reference deployment keeps its GCE roots' state in S3" | cs-image-system `docs/examples/standard-gce/` (its `cfg/state-backends.yml` and `README.md`) | **owed** (D12) |
| 13 | the `test-mods` leg's retired-Debian archive case, which specification 014 relied on (`imgfile-data-science` on `my-deb-11`) | cs-image-system `scripts/release.py` legs | **owed** (D12): the case loses its subject here; `test-bake-steps` still covers the archive with its own |
| 14 | specification 010's open task T047 ("done after the reference configuration's reset"), which expects launched POSIX-owned machines | cs-image-system `specs/010-posix-server-registry/` | **owed** (D12): after the reset no POSIX-owned machine stands, so as written it passes without running |

Read and found still true, or not claims about the reference:
cs-image-system's starters under `docs/examples/complete/` (their
own example names); the families' and cs-image-system's fixtures and
goldens (frozen data of their own); the aws family's README on the
reference's CI read-only role (true while `bootstrap.yaml` is
carried); every repository's constitution clause that live testing
uses this repository (true; the reference holds nothing on Google
Cloud, which the google-cloud family's live tests do not read);
`CI_SETUP.md` (generic); the workflows (the release's; they read
whatever is declared). One statement is false before the reset and is
not made false by it: cs-image-system `docs/OPERATIONS.md` says
`verify login` exits 2 with no standing instance, where the code
exits 0; it is named for the same owed change (D12).

## Decisions for the operator

Each is a **YOUR DECISION**. The default is what the plan assumes
until the operator says otherwise. The tasks are written after these
are answered.

| # | Decision | Default (recommended) | The other choices |
| ---: | --- | --- | --- |
| **D1** | How the work is split into branches | This plan on `feature/001-reset-plan`; then one short branch for each declaration change that must come before a real run: `feature/001-teardown` (instances and series removed, storages `destroyed`, `apply_identity: false`), `feature/001-rewrite` (the basics without the standing machine, the records' exception, `README.md`), `feature/001-standing` (the standing machine, after the release). Each squash-merged and kept. (research R4, R10) | (b) the standing machine on the rewrite's branch, launched with the ephemeral one by the release grace (launch, verify, release: the system's documented order for a new image), one branch fewer |
| **D2** | How "the identity plan, run dry" is made, since the system has none | A plan by hand on a private copy of each identity root, against its state, without a lock: `tofu plan -lock=false -detailed-exitcode`, exit 0 meaning no change. Reads Okta, writes nothing. Before, after the teardown, at the end. (research R5) | (b) no plan: the identity emission unchanged since the tag and the strict query's view of the groups unchanged, read as implying it; (c) a read-only identity plan in cs-image-system first, a change there, the reset waiting |
| **D3** | `apply_identity` | `false`, on the teardown's branch, so that no run can apply an identity root (research R5) | (b) `true` as now, with the identity-including recipes kept out of the walk by discipline |
| **D4** | Which inventory the list is drawn from | A fresh take, on your word, accepted, just before the teardown; another after it (the emptiness on AWS, research R9) | (b) the accepted take of 2026-12-17, if nothing has changed since; the re-take after the teardown stays |
| **D5** | The records no command can empty (FR-013) | One commit by hand, on your approval in your own words, emptying the files listed in [contracts/records.md](contracts/records.md): the run journal, the release records, the post-bake, modification, verification and login records, the upgrade history, and the facts of the two removed runtimes. `instance-state.yaml` and `storage-state.yaml` kept, by the system's design. (research R6) | (b) no exception: FR-013 amended to what runs empty, the rest kept as history; (c) the exception widened to `instance-state.yaml` and `storage-state.yaml`; (d) a records command in cs-image-system first, the reset waiting |
| **D6** | The POSIX proof group `pxproof` | Carried unchanged: removing it moves its id to `ids.yaml`'s retired list, a change to a carried identity record (FR-008); its file says it never leaves | (b) removed, as the specification's edge case allows ("not carried unless the basics need it"), accepting the change to `ids.yaml` |
| **D7** | The basics' names and size | Base series `base-alma10`; instance image `imgfile-login`; ephemeral `login-proof`; standing `login-node`, `t3.small`; group `coops`; release model `default` (research R8) | (b) other names, given in one line; (c) keep `basic-rh-10` as the base series' name; (d) `basic` as the group; (e) another machine type |
| **D8** | The tag's name | `001-reset-before`, annotated, pushed | (b) another name; a `v<version>-before` name is not offered, being the release process's form |
| **D9** | How `gce-test`'s records go (it is ephemeral and was never launched, but is pinned to the released Google Cloud build, which blocks that runtime's disposal) | `just cloud-decommission gcloud-east1 gce-test`, dry first: the recorded path. If it leaves the pin because the root applied nothing, the fallback is `forget instance gce-test` after its declaration is removed | (b) straight to the undeclaration and `forget instance gce-test` (no dry form, no `--commit`; `just record` commits it) |
| **D10** | Whether the instance image carries a modification | Yes, one bash modification, `login-tools`, installing `tmux` with its test, so that `just test-mods --strict` runs a test (SC-006) | (b) none, the smallest image, with SC-006 amended to accept that `test-mods` then has nothing to run |
| **D11** | SC-001's "from 11 to 2" (the tree declares 10 series; the records name 11 because of the renamed `basic-rhel-8`) | Amend the specification's wording to "from 10 to 2" before the tasks, a wording change | (b) leave it, read as counting the records' names |
| **D12** | The statements owed in cs-image-system (Principle X, rows 6 to 14) | Named here, and made in cs-image-system after the reset is done, as one documents change there on your word, before its next release; F44's review raised then | (b) made there now, before the reset starts, worded for the state after it; (c) only raised as a reminder in cs-image-system's `REMINDERS.md` |

### The operator's answers (2026-12-18)

Asked one at a time ("ask me the decisions one at a time"); every
answer is the default.

| # | Answer | What it fixes in the design |
| ---: | --- | --- |
| D1 | Three branches | `feature/001-teardown`, `feature/001-rewrite`, `feature/001-standing`, each squash-merged and kept; `login-node` declared only after its build is released |
| D2 | `tofu plan` by hand | `tofu plan -lock=false -detailed-exitcode` on a private copy of each identity root, exit 0, before, after the teardown and at the end |
| D3 | `apply_identity: false` | set on the teardown's branch |
| D4 | A fresh take first | a take accepted just before the teardown; the list drawn from it; a re-take after the teardown |
| D5 | One commit by hand | the named exception of [contracts/records.md](contracts/records.md); the commit itself is still made only on the operator's approval in their own words, at the walk |
| D6 | `pxproof` carried unchanged | `groups/group-pxproof.yaml` and `ids.yaml` unchanged |
| D7 | The default names and size | `base-alma10`, `imgfile-login`, `login-proof`, `login-node` (`t3.small`), group `coops`, model `default` |
| D8 | `001-reset-before` | annotated, pushed |
| D9 | The decommission, dry first | `just cloud-decommission gcloud-east1 gce-test`; `forget instance gce-test` only as the fallback |
| D10 | One bash modification | `login-tools`, installing `tmux`, with its test; `bash-remote` the only mod builder |
| D11 | Corrected to 10 | made in [spec.md](spec.md) on 2026-12-18: Why, Key Entities and SC-001 say ten, "from 10 to 2" |
| D12 | After the reset | one documents change in cs-image-system, on the operator's word, after the reset and before its next release; F44's review raised then |

## Project Structure

### Documentation (this feature)

```text
specs/001-reset-reference-configuration/
├── spec.md              # the specification (clarified 2026-12-11)
├── plan.md              # this file
├── research.md          # Phase 0: R1 to R13 and what the specification leaves open
├── data-model.md        # Phase 1: the entities, the list kind by kind
├── quickstart.md        # Phase 1: the walk, step by step
├── contracts/
│   ├── recorded-paths.md   # each recorded path: recipe, dry form, gate, records, refusals
│   ├── records.md          # every meta-state file, after the reset, and by what
│   └── declarations.md     # the rewritten declarations and the reason for each
├── checklists/
│   └── requirements.md  # the specification's quality checklist
└── tasks.md             # Phase 2 (/speckit-tasks, after the decisions)
```

### Source Code (repository root)

No program. The reset changes these, each by a run or on a branch:

```text
cfg/
├── _config.yml              # apply_identity: false; two meaningless keys removed
├── runtime-builders.yml     # aws-east1 and west1 removed
├── image-builders.yml       # pckr-ebs-ans only
├── instance-builders.yml    # open-tofu only
├── storage-builders.yml     # removed, after the tombstones
├── mod-builders.yml         # bash-remote only
├── os-builders.yml          # base-alma10 only
├── state-backends.yml       # removed (a placeholder)
├── state-gcm.yml            # removed (commented out)
├── group-builders.yml       # carried unchanged
├── state-backends-2.yml     # carried unchanged
└── executables.yml          # carried unchanged
groups/                      # carried unchanged
images/login.yaml            # imgfile-login (image1-3.yaml removed)
instances/instances.yaml     # login-proof, then login-node
storages/                    # emptied (storage0.yaml, gce.yaml removed)
base_images/                 # removed
<modification files>         # the old ones removed; login-tools added
meta-state/                  # written by the runs; one exception (D5)
generated/                   # the emission, recorded by each branch and run
README.md                    # "What stands", the efs-storage decision
```

**Structure Decision**: the configuration repository's own layout,
unchanged; the reset removes files and declarations and adds the
basics. Nothing under `scripts/` changes.

### The order of the work

1. **The decisions** D1 to D12: answered 2026-12-18, all defaults;
   D11 amended into the specification the same day.
2. **`/speckit-tasks`**, then this branch squash-merged into
   `develop` with the plan and the tasks.
3. **The walk**, step by step as [quickstart.md](quickstart.md) sets
   it out, each real step on the operator's word, each branch merged
   before the real step that needs it.
4. **The records** in tasks.md as each step finishes; the owed
   changes in cs-image-system (D12); `/speckit-converge 001`.

The walk's order, after the analysis (research R4): before → the
teardown's declarations → machines → images → storages → emptiness
→ the rewrite and the records' exception → bake, ephemeral proof,
release → the standing machine → the dry dispatch → `main`.

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
| --- | --- | --- |
| Principle IV: one commit by hand empties the records listed in [contracts/records.md](contracts/records.md) (D5) | FR-013 asks for the run journal and the old configuration's releases, proofs and verdicts to start empty, and no command of the system empties them; `releases.yaml`'s `current` would otherwise go on naming disposed builds, and `mod-tests.yaml`'s cached results would answer for a modification without a run | Amending FR-013 (D5's choice b) keeps live entries that name things which no longer exist; waiting for a command in cs-image-system (choice d) holds the reset for a change that only this reset needs. The specification itself provides for the exception |
| Run commits between the recorded steps are not each `config-drift`-clean (the analysis's C1) | A real run commits its records itself and re-emits only the runtimes it touched, so `generated/` is part written on that commit; the definition of done asks for the records committed and pushed and the checks passing | Each step ends with `just record && just config-drift && just state-query --strict` before `develop` is pushed, so every pushed commit passes; making every run commit clean would need a change to the run in cs-image-system |
| Four branches (`feature/001-reset-plan`, `-teardown`, `-rewrite`, `-standing`), the analysis's A1, default answer | The plan and tasks are reviewed and merged before anything runs; each declaration change must be merged before the real run that needs it; the standing machine is declared only after its build is released (D1) | Folding the plan into the teardown's branch would merge design and declarations in one squash, and putting the standing machine on the rewrite's branch leans on the first-launch grace (D1's choice b) |
| Two takes of the inventory, one before the teardown and one after (the analysis's A2, default answer) | 002's runbook asks for a take before each destructive run; between the steps of the reset only this configuration's own runs act, each followed by the strict state query, and each take needs the operator's word and Google's token | A take before each of the five destructive steps adds five operator steps and reads nothing the strict query and the records do not already show |
| The identity plan by hand (D2), outside the `Justfile` | FR-001 and SC-003 require a plan proposing no change, and the release has no recipe that plans an identity root without being able to apply it | Inferring the plan from the emission and the state query (choice b) checks no live Okta state against the declarations; a real identity run could apply, and its `prune-attachments` may change the state |

## Constitution Check, after the design

Re-checked against Principles I to X after Phase 1. Nothing in the
design changes a result above.

- **III**: every destructive step in [quickstart.md](quickstart.md)
  has a dry box before its real box, and the walk names what each
  deletes. The first launch of `login-proof` has none (T005 g, E1): it
  destroys nothing, its gate allows only the ephemeral, and a dry
  form there would block the release. The decommission's OPA write is the machine's own
  registration ([contracts/recorded-paths.md](contracts/recorded-paths.md)).
- **IV**: the exception is one commit with nothing else in it,
  made after the emptiness checks, on approval
  ([contracts/records.md](contracts/records.md)). Every other record
  is dropped by its run.
- **V**: the tag's message and tasks.md's records carry the seven
  public counts; the list, its kinds' counts, and the identity
  baseline stay in `_private/`.
- **VI**: the quickstart edits no release-owned file; its identity
  plan copies the emitted roots into `_private/` and plans there.
- **VII, VIII, IX, X**: as above.

**Result**: passes, with the five justified items under Complexity
Tracking. No gate fails.

## What this plan did not do

- It ran nothing in a cloud and changed no resource. The research
  read files, the release's documents and code, and the accepted
  inventory's list (by kind, in `_private/`).
- It changed no declaration or record. The tasks came after it
  (`/speckit-tasks`), and were rewritten after the analysis.
- It committed nothing.
