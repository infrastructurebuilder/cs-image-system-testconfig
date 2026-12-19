# Research: the reset of the reference configuration

This file resolves what the specification leaves to the plan: how
each thing is ended, in what order, how Okta is shown untouched, how
the records start again, what the basics declare and why, and what
the reset makes untrue elsewhere. Each section ends in a decision, its
reason and the alternatives weighed. Where the choice is the
operator's, the section names the decision (D1 to D12 in
[plan.md](plan.md)) and the default the design assumes.

## Sources read

Everything below was read, not run: no cloud was called and nothing
was changed.

- This repository at `88b4f14` (`develop`, the closing records of
  002): `cfg/`, `groups/`, `images/`, `instances/`, `storages/`,
  `base_images/`, `meta-state/`, `generated/`, `bootstrap.yaml`, the
  `Justfile`, `.github/workflows/`, `README.md`, `CI_SETUP.md`,
  `tfmodules/`.
- The release this repository pins, `0.1.23.dev1` (`.csis-version`,
  taken in `1be5c09`), read at cs-image-system's tag `v0.1.23.dev1`,
  the newest release: its `docs/OPERATIONS.md`, `docs/DAILY_DRIVER.md`,
  `docs/CONFIGURATION.md`, `docs/GLOSSARY.md`, and the code behind
  each command named here. The families it pins are read at their own
  tags: aws 0.2.0, gcloud 0.2.3, okta-opa 0.2.1, packer 0.2.0; docker
  is the release's own.
- The accepted inventory of specification 002: its list of what the
  reset would delete, read for its kinds and the parent each part
  has. The counts by kind stay in `_private/` (002's FR-012); this
  file names kinds only.
- cs-image-system and the families' repositories, searched for every
  name the reset removes (R11, R12).

## R1. What the reset is allowed to touch (FR-000, FR-007)

**Decision**: the reset touches only what 002's `scripts/inventory
teardown-list` prints, drawn when the teardown starts from an
inventory whose `check` passes (D4). Every row on that list is
reached by one of three recorded paths (R3), and the plan maps each
kind of row to its path ([data-model.md](data-model.md), "The list,
kind by kind"). A row no recorded path reaches is reported and left
standing: nothing is deleted directly in a cloud (FR-004).

**Rationale**: the list is drawn from the accepted classified
inventory and nothing else, and holds only what this configuration
made (002's FR-009 as amended on 2026-12-16, the operator: "We only
control what we create"). Read by kind, every kind on it today has a
recorded path:

| Kind on the list | Its parent on the list | Ended by |
| --- | --- | --- |
| AWS machine images | none | image disposal on `aws-east2-runtime` |
| EBS snapshots | an image on the list, each one | the same disposal: it deletes every snapshot in the image's block device mappings |
| the standing machine | none | the decommission of `coops-model` |
| its network interface, its root volume | the machine | the same decommission |
| the EBS volume of `mnt_data` | the machine | the storage run, after the decommission detaches it |
| security groups and their rules | none, or a group on the list | the storage run (the EFS roots' groups); the instance root's own group, see R3 |
| EFS filesystems, access points, mount targets | none | the storage run |
| the S3 bucket of `default-bucket` | none | the storage run, after its wipe |
| the GCE image, disk and bucket | none | the disposal on `gcloud-east1`; the storage run |
| the instance root's volume attachment | none | the decommission |
| the storage records in `meta-state/` | none | the storage run's transitions |

The specification's edge case ("Emptiness on AWS is shown by the
strict state query and by asking AWS for what carries this
configuration's mark") is replaced by a re-take after the teardown
(R9): a record names a resource as this configuration's with or
without the mark, which 002's Principle X list already said (its
row 7).

**Alternatives considered**: deriving the targets from the records
alone, as the system's commands do. Rejected: it is what FR-000
exists to prevent; the records do not see an unrecorded part that
this configuration made, and the list does.

## R2. Before anything is removed (FR-001, FR-002)

**Decision**: four things, in this order, each recorded with its
result; any one failing stops the reset until the operator decides.

1. **The inventory** (D4): a take on the operator's word, accepted,
   `scripts/inventory check` exiting 0, then `scripts/inventory
   teardown-list` written. Its seven counts go into tasks.md's
   records; the list stays in `_private/`.
2. **The strict state query**, `just state-query --strict`, exit 0.
   A stopped machine is a note, not drift.
3. **The identity plan, run dry** (R5, D2): it proposes no change.
4. **The tag** (FR-002, D8): an annotated tag on the `develop`
   commit the reset starts from, pushed.

**Rationale**: FR-001 and the specification's order. The tag comes
last so that it marks the commit the checks were made on.

The tag cannot come from the system. `just take` makes a tag
`v<version>-before` only for a final version; `0.1.23.dev1` is a
development version, so no such tag exists for it (`Justfile`, the
`take` recipe, step 2). The tag is a plain git tag. Its name must
not look like the take's: the reference's tags of that form are the
release process's (the release takes only `v<ver>-before` tags into
this repository).

**Alternatives considered**: a lightweight tag (no author, no date,
no message: rejected, the tag is the record of why the history
stops); a branch (rejected: a branch moves).

## R3. The recorded path for each kind (FR-004, FR-005)

**Decision**: three recorded paths, each through the system's own
recipe, each with a dry form read before its real run.

Only the decommission runs `cloud-preflight` before it (it depends on
it in the `Justfile`). The disposal of images and the storage run do
not: before each of them the strict state query is run by hand and
must pass (the analysis's C2), so that neither starts on records that
disagree with the cloud.

### The decommission

`just cloud-decommission <runtime> <instance> [yes]` runs
`--undeclare instance:<name> run instance-image --only none
--apply-runtime <runtime> --commit` after `cloud-preflight`. The
instance is undeclared for that invocation alone; the gate allows the
destruction of `module.instance_<name>`. `yes` is the dry form: it
writes the emission and the runner script and lists the gate line,
plans nothing, and forgets nothing, so it can be run as often as
needed (OPERATIONS, "Procedures", "Decommission an instance"). The
real plan reads `0 to add, 0 to change, 3 to destroy` for
`coops-model`: the machine, its volume attachment, and the root's own
security group, which goes with the root's last instance (T005 b).

After a real apply, `forget_decommissioned` closes the generation in
`instance-state.yaml` (`why: decommission`), removes the launch
parameters and the instance pin (`op: decommission` in the upgrade
history), retires the machine's server registration, and commits. It
leaves the alias spent and touches no storage.

**What a decommission leaves behind in OPA** (the specification's
edge case asks the plan to record it): one write, the retirement of
the machine's server registration, a `DELETE` of each server
registered under the machine's recorded hostname in its group's
login project; a 404 counts as gone (okta-opa 0.2.1,
`opa_gids.py`, `retire_server`). The group, its resource group, its
project, its enrollment token, its policies, its users and their
memberships are not touched: the identity lifecycle never destroys,
and the decommission does not run it. The reset adds no OPA write of
its own.

### The disposal of images

`just cloud-dispose-images <runtime> [yes]` runs `dispose image
--runtime <runtime> --all --commit`. On AWS it deregisters each image
and deletes every snapshot in its block device mappings; on Google
Cloud it deletes the image. Children are disposed before their
parents. It refuses the whole selection, before deleting anything,
when any build is pinned to or launched from by a recorded instance,
or is unrecorded. It removes each build's lineage record and the
image pins at it; disposing every build leaves `builds: []`.

A released build is disposed like any other by `--all` (the
specification's edge case); retention would keep it, but disposal by
name or by `--all` does not. **Disposal does not touch
`releases.yaml`, `image-tests.yaml` or `mod-tests.yaml`**: no command
drops a release record (R6).

### The destruction of a storage by declaration

Each declared storage is given `state: destroyed` in its entry, the
change is merged, and then `just dry storage` shows the gate line and
`just run storage` destroys it (OPERATIONS, "Storages", "Retire a
storage"; CONFIGURATION §11.4). A storage leaves `active` only when
nothing is attached to it, so the machines go first. The storage's
builder stays declared until its storage is a tombstone: the destroy
is planned through the builder's root.

The declarations that give the storages `state: destroyed` are merged
before the machines go (R4, the analysis's C4). Whether validation
accepts `state: destroyed` on a storage a declared or pinned instance
still attaches is read first (T005 f); if it refuses, the storages'
change is a branch of its own, merged after the images, and the
order in R4 says so.

What each kind does with its contents (the specification's edge
case: the operator's word of 2026-12-06 makes them expendable, and
covers these six storages and nothing else):

| Storage | Kind | Its contents |
| --- | --- | --- |
| `default-bucket` | S3 | a generated wipe (`aws s3 rm --recursive`) runs before the destroy |
| `efs-storage`, `efs-scratch` | EFS | no wipe step: the filesystem and its access points are destroyed with what they hold, in one gated run; both were created by the module, so both are destroyed (an adopted filesystem would only be read) |
| `mnt_data` | EBS | a plain destroy |
| `gce_data` | Google Cloud disk | a plain destroy |
| `gce_bucket` | Google Cloud Storage | the generated `wipe-<name>.sh` (`gcloud storage rm --recursive`) runs first; an empty bucket is accepted |

The transition stays in `storage-state.yaml` as a tombstone, by the
system's design.

### What is not a recorded path

- **`forget instance <name>`** drops an instance's pin and launch
  parameters when the instance no longer exists. It has no dry run
  and no `--commit`, closes no generation and retires no
  registration. It is the fallback for `gce-test` only (D9), run
  from `develop` after the teardown's declarations are merged and
  before the images are disposed, because a pin left at a build makes
  the disposal refuse. Its commit is checked by counting the instance
  in the records: `grep -c '^  gce-test:' meta-state/pins.yaml
  meta-state/launch-params.yaml` prints 0 for both (the analysis's
  H3; the upgrade history keeps the name, so a plain search would not
  do).
- **The emptiness check**, `just cloud-empty <runtime>`, removes
  nothing: it asserts.

### The instance root's own security group

The instance root (`open-tofu`) holds a security group as well as
the machine. The system's documents say that after the machines go
"the instance root stays emitted, empty, so its security group goes
through the gate" (DAILY_DRIVER §4.1). Whether the group is destroyed
when the root holds no instance, or stays because the root keeps it,
is decided before the walk, from the instance root's emission and
its state's addresses (T005 b), and confirmed by the real
decommission's plan (the walk records the plan's counts). If it
stays, it is the same root's group that the new standing instance
uses (R8), and the re-take after the teardown shows it as "this
configuration's, recorded", which is true; the emptiness check
accepts that row and its rules and no other (R9, the analysis's H9).
Nothing is done to it by hand.

**Decided by T005 b (2026-12-18)**: the group is made once per root
and only while an instance is declared; with none left it is allowed
to go, so the decommission of `coops-model` destroys it (3 to
destroy), and `login-proof`'s first launch makes it again. The re-take
after the teardown holds no row of it.

**Rationale**: FR-004 names these three paths; each updates the
records as it goes, so a failed step leaves the records saying what
stands (acceptance scenario 2), and running it again is safe.

**Alternatives considered**: `just cloud-cycle` or `just cloud-stand`
for the teardown. Rejected: both run `run --all`, which includes the
identity lifecycle; with `apply_identity: true` (R5) a real one would
apply the identity roots and reconcile CI policies.

## R4. The order (FR-005)

**Decision**: the system's own order for taking a configuration down
(DAILY_DRIVER §4.1, "Taking a configuration down": undeclare first,
then let the gated runs remove what is no longer declared), without
its fourth step (groups made unmanaged: Okta is carried). Amended
2026-12-18 by the analysis (C4, H1): the teardown's declarations come
first, so no recorded run between the machines and the storages
re-emits a configuration that still declares what is being removed.

1. **Before** (R1, R2): the take, the tag, the identity baseline.
2. **The teardown's declarations**, on a feature branch, merged into
   `develop` locally and **not pushed** until the machines step ends:
   `instances: []`, the image and base-image series removed, the six
   storages given `state: destroyed` (unless T005 f says otherwise),
   and `apply_identity: false` (D3), with the dry emission.
3. **Machines**, from `develop`: `coops-model` on
   `aws-east2-runtime`, then `gce-test` on `gcloud-east1` (D9), each
   by its dry form and then its real run, as separate steps. If the
   decommission refuses `gce-test`, the `forget` fallback runs here,
   before the images (R3). Each machine's pin must be gone before its
   runtime's images can be disposed.
4. **Images**, from `develop`: `aws-east2-runtime` first, then
   `gcloud-east1`, each by its dry form and then its real run, with
   the strict state query passing before each real disposal (C2).
5. **Storages**, from `develop`: `just dry storage`, read, then one
   storage run.
6. **The emptiness checks** (R9).
7. **The rewrite**, on a feature branch, merged (R7, R8), with the
   records' exception (R6) made before `test-mods` runs on the new
   declarations (the analysis's L3).
8. **The proof**, from `develop` (R10): bake, launch the ephemeral
   instance, the strict query, the release, with no `just record`
   and no push between the bake and the release.
9. **The standing machine**, declared, merged, launched, logged into.
10. **The dry CI dispatch and `main`** (R10, step 9).

**Every recorded step ends the same way** (the analysis's C1): `just
record && just config-drift && just state-query --strict`, all
passing, and then `develop` alone is pushed (from step 3 on). A run
commits its records itself and leaves `generated/` part written for
the runtimes it did not touch; `just record` writes the whole
emission again, so `config-drift` can pass on the commit that is
pushed. The run's own commits between are named as a deviation in
[plan.md](plan.md), Complexity Tracking: `config-drift` is not run
on them one by one.

**`main` is not pushed until the end** (step 10). Pushing it earlier
would let `perform` bake what the reset disposed: the last dry run
shows `imgfile-coops-model` due on AWS and `basic-rh-10` due on
Google Cloud. `develop` is the repository's default branch (T001
confirms it) and CI runs on its pushes; the scheduled run reads the
default branch, not `main` (the analysis's M3). Which of CI's runs on
`develop` fail while the reset is under way, and why, is recorded at
each step (each push's run id and its result); a failure that the
step explains is recorded, not fixed.

The Google Cloud steps (the decommission or forgetting of `gce-test`,
the disposal on `gcloud-east1`, the destruction of `gce_data` and
`gce_bucket`) are the operator's own runs, recorded and committed
before `main` is pushed, so that `perform`'s guard on `gcloud-east1`
finds the emission it compares already committed (the specification's
edge case; `.github/workflows/ci.yml`, the guard step).

No cs-image-system release is made while the reset is under way: the
release's legs read this tree in place (R11), and would read it half
done.

**Rationale**: what uses a thing goes before it (the machine before
its volume and its image; the images before the builders that made
them are undeclared; each storage before its builder), a record is
dropped only by the run that removes its thing, and the declarations
say what is wanted before any run acts on it (DAILY_DRIVER §4.1).

**Alternatives considered**: undeclaring everything in one commit and
running one real `run --all`. Rejected: one gated run would destroy
machines, storages and images together, identity would run with it,
and a failure in the middle would leave no step that can be run
again on its own. The plan's first order (machines and images before
the declarations change). Rejected by the analysis: each recorded run
in between re-emitted a configuration that still declared the
removed machines and images, so `config-drift` and the next run's
plan would have asked for them back.

## R5. Okta stays as it was (FR-008, FR-009, SC-003)

**Decision**: four things carry Okta through unchanged, and four
checks show it.

**Carried, unchanged apart from the run id**: `groups/` (the five OPA groups, the POSIX
proof group `pxproof` (D6) and `users.yaml`), `cfg/group-builders.yml`
(`oktagroups`, its `posix:` delegate `posix-local`, and
`okta-tf-users`), `meta-state/identity.yaml`, `meta-state/ids.yaml`,
the two identity workspaces in `meta-state/state-locations.yaml`
(`oktagroups`, `okta-tf-users`) and their state files, and
`bootstrap.yaml` with the bootstrap root (it holds the CI roles and
the workload connection; 002 classes them "this configuration's
foundation, kept").

**Shown**:

1. `git diff --exit-code "001-reset-before^{commit}" -- groups/
   cfg/group-builders.yml meta-state/ids.yaml bootstrap.yaml
   generated/bootstrap/ generated/identity/oktagroups/
   generated/identity/okta-tf-users/` prints nothing, after the
   teardown and at the end. `meta-state/identity.yaml` and the
   identity entries of `meta-state/state-locations.yaml` are compared
   with their `run:` lines stripped: every run writes its run id
   there, so a plain diff would always differ (the analysis's H4).
   `generated/identity/run-identity.sh` is left out for the same
   reason.
2. The strict state query's view of the groups (gid, memberships,
   enrollment tokens, each group's resource group and its user and
   admin policies, the workload role, the CI policy, the connection)
   reads the same before and after. The query's report is kept under
   `_private/` before the reset and compared at the end; its ids go
   in no public file.
3. The identity plan, run dry, proposes no change (D2), before the
   reset (FR-001), after the teardown, and at the end.
4. The identity workspaces in `state-locations.yaml` and their keys
   in `generated/identity/*/*.tfbackend.hcl` are unchanged (covered by
   check 1, with the run ids stripped).

**There is no dry identity plan in the system** (the gap D2
answers). A dry run never plans against state: it runs `init
-backend=false`. The identity group root's own preview runs only in
a real run, and a real run with `apply_identity: true` applies; even
with applying turned off, the identity roots' `prune-attachments`
step may remove addresses from the state. The default (D2) is a
plan made by hand on a private copy of each identity root, against
its state, without a lock: `tofu plan -lock=false
-detailed-exitcode`, exit 0 meaning no change. It writes nothing to
the state and nothing to Okta.

What the hand plan needs (the analysis's M1): `.envrc` loaded (the
age identity that opens the emission's ciphertexts, the OPA and Okta
credentials the providers read), the pinned `cs-image-system` on
`PATH` (`PATH="$(dirname "$CSIS"):$PATH"`) for the `data "external"`
programs the roots call, which T002 reads first, and its summary kept
by `-no-color | tail -3` so that no value of the plan is shown.

**`apply_identity` becomes `false`** (D3) in the first declarations
the reset merges. With it, no run of the reset, and no later run that
includes the identity lifecycle (`cloud-cycle`, `cloud-stand`,
`run --all`), can apply an identity root; the `apply-check` step
re-reads the flag when the runner executes. The machine's enrollment
and its server registration are the instance lifecycle's, not the
identity lifecycle's, so the new standing instance still enrolls.
The CI policy for each group already exists.

**The instance and storage roots read identity's outputs** (the gid,
the enrollment token) through remote state from the `oktagroups`
workspace. The new standing instance depends on those outputs being
there and unchanged, which check 2 shows.

**Rationale**: FR-008, FR-009 and Principle III; the specification's
first clarification (carried over unchanged, the identity plan
reading "no changes" before and after).

**Alternatives considered**: (b) for D2, no plan at all: check 1
(the identity emission unchanged since the tag) and check 2 (the
query's view unchanged) together imply an unchanged plan for the
same provider versions, and make no call beyond the query's own
reads; (c) wait for a read-only identity plan in cs-image-system, a
change of its own there. For D3, leaving `apply_identity: true` and
keeping every identity-including recipe out of the walk by
discipline alone.

## R6. The records start again (FR-013, Principle IV)

**Decision**: the records start again by three means, file by file
([contracts/records.md](contracts/records.md)):

- **Emptied by the runs**: `lineage.yaml` (every build disposed),
  the image and instance pins in `pins.yaml`, `launch-params.yaml`.
  No exception is needed.
- **Kept, because the system keeps them by design and they say
  nothing false**: `instance-state.yaml` (closed generations; the
  system deletes nothing from it, and a hostname is claimed once),
  `storage-state.yaml` (tombstones), `ids.yaml` and `identity.yaml`
  (carried, R5), `aliases.txt` (its spent names, FR-011),
  `state-locations.yaml` (every state file it names still exists;
  the storage roots' and `tofu-gce`'s hold nothing after the reset;
  its entries carry the last run's id, which every run rewrites, so
  it is compared with those lines stripped, R5).
- **Emptied by one commit made by hand, a named exception to
  Principle IV, on the operator's approval** (D5): `runs.yaml` (the
  run journal), `releases.yaml` (release records and `current`; no
  command removes them, and `current` would go on naming disposed
  builds), `image-tests.yaml`, `mod-tests.yaml` (its results are
  cached by content: an old result would answer for a re-declared
  modification without a run), `verifications.yaml`,
  `login-proofs.yaml`, the upgrade history in `pins.yaml`, and the
  facts of the two runtimes the rewrite removes in
  `runtime-facts.yaml` (facts are merged per runtime and never
  dropped).

The exception commit is made after the teardown and its checks, on
the rewrite's branch, with nothing else in it: the files it touches,
each emptied to the shape the system writes for an empty file, and a
message naming the specification and the operator's approval. `just
validate`, `just record` and the strict state query run after it. The
old entries are read behind the tag (FR-002).

**Rationale**: the system has no command that empties a journal or
drops a release, proof or verdict (the release's
`packages/engine/.../release.py`, `meta_state.py` `record_run`,
OPERATIONS's meta-state table), so FR-013 cannot be met by runs
alone. The specification foresees this case: "A record that no
command of the system can drop is listed in the plan and dropped
only with the operator's approval, as a named exception to the
constitution's Principle IV." The kept files are kept because
emptying them would make the system forget something it relies on
(a hostname claimed, a storage destroyed, an id given) and because
none of them holds a live entry of the old configuration.

**Alternatives considered**: (b) no exception: FR-013 narrowed by an
amendment to what runs empty, the rest kept as history; (c) the
exception widened to `instance-state.yaml` and `storage-state.yaml`
as well, which the system's design argues against; (d) a records
command in cs-image-system first, a specification of its own there,
and the reset waiting for it.

## R7. What the rewritten configuration keeps (FR-011)

**Decision**, by file:

| Kept as it is now | Why |
| --- | --- |
| `cfg/_config.yml`, except `apply_identity` (D3) and the two meaningless keys `some_key` and `another_key` | the configuration's id, its encryption recipients, the public-safe allowances and the flags; `admin_public_keys` is mandatory for every base image (CONFIGURATION §2.3, §5) and stays as it is |
| `cfg/executables.yml` | the tools the runs call |
| `aws-east2-runtime` in `cfg/runtime-builders.yml` | the account, its profile and its networking, declared as they are now (FR-011); the shared networking is never changed from here |
| `gcloud-east1` | FR-010; it declares nothing to run, and stays `ephemeral: true` |
| `docker-orbstack` | FR-010; it holds nothing of this configuration |
| `cfg/state-backends-2.yml` (`s3-east2`) | the one state backend every workspace uses (FR-011) |
| `cfg/group-builders.yml`, `groups/` | Okta, carried (R5) |
| `bootstrap.yaml` | the CI roles and the workload connection, carried |
| `pckr-ebs-ans` (image builder), `open-tofu` (instance builder), `bash-remote` (mod builder) | what the basics need on AWS (R8) |

| Removed | Why |
| --- | --- |
| the runtimes `aws-east1` and `west1` | FR-010 declares three runtimes; neither holds a build or a record of anything standing |
| `some-other-builder`, `pckr-gce-ans`, `packer-docker`; `tofu-gce`, `tofu-docker` | they serve only removed series and instances; nothing is declared on Google Cloud or docker |
| every storage builder (`aws-efs`, `aws-ebs`, `aws-s3`, `gcp-pd`, `gcp-gcs`, `docker-volumes`) | no storage is declared (FR-010); removed only after their storages are tombstones (R3) |
| the mod builder `ansible-default` and the modification files (`setup_dask.yml`, `mod_image.sh`, `playbooks/`, `setup_data_science.yml`, `modify_image.yml`) | the basics' one modification is a bash one (R8, D10); `bash-remote` stays in `cfg/mod-builders.yml`, made the default, and needs no Ansible install |
| `cfg/state-backends.yml` | a placeholder bucket nothing binds |
| `cfg/state-gcm.yml` | wholly commented out |
| `base_images/` | marked deprecated; the system does not load it, and it names a runtime that does not exist |
| `images/`, `instances/`, `storages/` contents | replaced by the basics (R8) |

**Rationale**: FR-010, FR-011, and Principle VII (removing a
declaration needs no further reason). Everything kept is either the
account's foundation, Okta, or what the basics use.

**Alternatives considered**: keeping the unused builders declared
"for later". Rejected: a later specification adds what it needs
(the specification's assumption), and a declared builder pulls its
plugin's extra into every install.

## R8. The basics, and the reason for each (FR-010, FR-012)

**Decision** (names and sizes are D7's defaults):

| Declaration | What | Its reason, from the release's documents |
| --- | --- | --- |
| base-image series `base-alma10` | one OS-builder series in `cfg/os-builders.yml`, AlmaLinux 10, on `aws-east2-runtime` only, built by `pckr-ebs-ans` | a base image is what an instance image is baked from (CONFIGURATION §5, §5.1; DAILY_DRIVER §3.3). AlmaLinux 10 is the family the AWS chain already builds (`basic-rh-10` today); `identity_types: [okta]` so the machine can enroll; no `storage_types` |
| instance-image series `imgfile-login` | one image in `images/`, `source_image: base-alma10`, `group: coops`, `runtimes: [{image_builder: pckr-ebs-ans}]` (the AWS builder, whose runtime is `aws-east2-runtime`), `release: {model: default}`, one modification, a post-bake test | the group is required for an instance and gives its machines their OPA login (CONFIGURATION §11.2); `release` declares that a build whose tests pass is released by the release lifecycle (§11.2.1, OPERATIONS "Post-bake tests and releases") |
| its modification `login-tools` | one `bash-remote` modification that installs one package a member would use (`tmux`), guarded by `unless: rpm -q tmux`; `test-mods` tests it by applying it twice (a modification item has no test field of its own; T004) | without any modification `just test-mods --strict`, in CI's `live` job and in `just full-test`, reports nothing tested and passes **without running**, which SC-006 forbids (R11, row 3). A bash modification is the smallest that keeps that proof running: it needs no Ansible install (CONFIGURATION §7; the bash plugin's README). D10 |
| its post-bake test | asserts what a member logging in would meet: the package is present and answers (`tmux -V`), and the launch was applied (`/var/lib/csis/launch-applied` present) | Principle IX ("a package present, a command answering"); a release needs a passing post-bake record (`require_image_tests`, CONFIGURATION §2.3). The commands' exact form is taken from CONFIGURATION §5.3 and §11.2 at the tasks |
| ephemeral instance `login-proof` | `image: imgfile-login`, `runtime: aws-east2-runtime`, `ephemeral: true`, `on_failure: teardown`, no storage | an ephemeral instance launches, verifies, records the post-bake result and is torn down in the same run (CONFIGURATION §11.3; OPERATIONS "Ephemeral instances"); it is what proves the image before the release |
| standing instance `login-node` | `image: imgfile-login`, `runtime: aws-east2-runtime`, `machine_type: t3.small`, `storages: []`, declared only after the build is released (D1) | the target of CI's login proof on `main` and of a member's login (the specification's second clarification); `require_released_builds: true` refuses a standing pin to an unreleased build outside the first-launch grace (the release's `release.py`, `validate_released_pins`), so declaring it after the release keeps FR-014's order without leaning on the grace |
| the group `coops` | carried, not declared anew | the group the current standing machine uses, whose CI policy CI's login proof has used (46 recorded proofs) |

`apply_instances` stays `false`: CI's `perform` never applies an
instance root, and the operator's `just cloud-launch` applies one for
its runtime alone (`--apply-runtime`).

The new names are names nobody has had (the specification's edge
case for aliases applies to series and instances by the same
reasoning): a search for an old name then finds only history, and no
image left in a cloud under an old series can be taken for a new one.
The aliases the new machines draw are the pool's first free names;
the ephemeral instance draws none.

**Rationale**: the specification's second clarification and FR-010;
FR-012 asks for each declaration's reason.

**Alternatives considered**: keeping `basic-rh-10` as the base
series' name (it would make every earlier reference to it ambiguous,
and Google Cloud's state query asks about images by series name);
`basic` as the group (it is the root group, `is_root`); no
modification at all (the smallest image, but `test-mods` then passes
without running: D10's other choice, with SC-006 amended for it); an
Ansible modification (it adds an Ansible install for nothing the bash
one does not prove); `t3.medium`, the current machine's type (more
than a login needs).

## R9. Showing the clouds empty (FR-006, SC-002, acceptance scenario 3)

**Decision**: after the storage run and before the rewrite:

1. `just state-query --strict` passes with nothing recorded but the
   identities: zero missing, foreign and changed (SC-004).
2. `just cloud-empty gcloud-east1` passes: no instance in the zone,
   no custom image in the project, no disk and no bucket beyond the
   declared storages' (there are none). It also catches an image of
   an old series that the state query would no longer ask about,
   since Google Cloud's query asks only about series in lineage or
   declared.
3. **A re-take** (on the operator's word), accepted, `check`
   passing, and `teardown-list` empty. On AWS this replaces the
   emptiness check the AWS runtime cannot run (`empty` exits 2 there:
   the runtime does not implement `inventory()`). An instance AWS
   still lists as `terminated` is not counted (002, T164). A row left
   on the list is reported to the operator with its kind and the step
   that should have removed it, and the teardown is not complete
   until the operator decides; nothing is deleted by hand. The one
   row accepted is the instance root's own security group and its
   rules, if T005 b found that the root keeps them (R3, the
   analysis's H9): they are this configuration's, recorded, and the
   new standing instance uses them. The specification's FR-006 was
   amended for it on 2026-12-18. T005 b found that the group goes with
   `coops-model`, so no row is accepted.
4. The identity checks of R5.

This re-take is the second and last take of the reset: one before
(R1) and one after the teardown. 002's runbook asks for a take
before each destructive run; the reset takes one before the first
and one after the last, and says so in [plan.md](plan.md),
Complexity Tracking (the analysis's M4, the default answer).

**Rationale**: FR-006 and the edge case on AWS; 002 makes the third
check possible.

**Alternatives considered**: asking AWS by tag for what carries the
mark (the specification's first wording). Rejected: the take already
asks every listing call and classifies by record and by mark
together.

## R10. The proof (FR-014, FR-015, FR-016)

**Decision**, from `develop`, after the rewrite is merged (the
release and the standing machine's launch with their dry forms read
first, the analysis's H6; the first launch without one, T005 g and
the operator's answer E1):

1. `just cloud-bake aws-east2-runtime yes`, read, then `just
   cloud-bake aws-east2-runtime`: the base image and the instance
   image bake; the instance root plans and gates only.
2. `just cloud-launch aws-east2-runtime`, with **no dry form**
   (T005 g; the operator's answer E1, 2026-12-19): `login-proof`
   launches, verifies, records its post-bake result in
   `image-tests.yaml`, and is torn down. The real run validates
   before it pins the ephemeral to the series head; a dry launch
   before it would pin it first, and every later run, the release
   included, would refuse it as pinned to an unreleased build.
3. `just state-query --strict`, passing.
4. `just dry release`, read, then `just run release`: the build is
   released (`releases.yaml`). **No `just record` and no push between
   the bake and the release** (the analysis's M6): a record would
   bind pins and re-emit while the build is unreleased.
5. `just record && just config-drift && just state-query --strict`,
   then `develop` pushed.
6. The standing instance is declared on its own branch, merged (D1).
7. `just cloud-launch aws-east2-runtime yes`, read, then `just
   cloud-launch aws-east2-runtime`: `login-node` launches from the
   released build (the ephemeral instance runs again in the same run
   and is torn down again).
8. A member of `coops` logs in through OPA (`just cloud-verify
   aws-east2-runtime login-node sft`, which logs in as the operator's
   enrolled client); then `just record`, `just test`, `just
   config-drift`, `just state-query --strict`, all passing; the
   identity checks of R5; `develop` pushed.
9. **The dry CI dispatch** (the operator's action): `gh workflow run
   ci.yml --ref develop -f mode=dry`, its run watched by its id, each
   job's summary read: the guard passes and `cloud-perform` would
   bake nothing. Only then is `develop` pushed to `main` by the
   operator while `login-node` runs; CI's run on `main` passes, each
   job's summary read: `perform`'s guard passes, `cloud-perform` bakes
   nothing (nothing is due), and its login proof logs into
   `login-node` as the workload. After that push the machine's power
   state is the operator's. A later push that finds `login-node`
   stopped is the operator's choice (FR-016's stopped-machine clause,
   the analysis's L5).

**Rationale**: the specification's user story 3; the order keeps
`require_released_builds` and FR-014 together.

**Alternatives considered**: `just release aws-east2-runtime` for
steps 1 to 3 (it runs `full-test` first and then bakes, releases and
applies retention in one run; the ephemeral launch is not in it, since
`apply_instances` is off, so the post-bake record would be missing
and the release refused); the first-launch grace (declare both
instances at once, launch, verify, release: the system's documented
order for a new image, DAILY_DRIVER §3.5, which leaves the standing
machine on a build that is released only after it launched).

## R11. Live proofs that read what the reset removes (FR-003)

**Decision**: the list, with what each finds afterwards:

| # | Where | What it reads | After the reset |
| ---: | --- | --- | --- |
| 1 | this repository, `ci.yml`, `perform`'s guard on `gcloud-east1` | that runtime's emission against the previous record | passes if the Google Cloud teardown was recorded before `main` is pushed (R4); fails otherwise |
| 2 | this repository, `ci.yml`, `live` and `perform`: `just state-query --strict` | every recorded instance, image and storage, and the groups | passes on `develop` after each step's `just record` (R4); `main` is not pushed until the end, and the scheduled run reads the default branch, `develop` (T001 confirms it) |
| 3 | this repository, `ci.yml`, `live`: `just test-mods --strict`; `just full-test` | every declared image's modifications | tests the one modification of `imgfile-login` (`login-tools`, D10). With no modification declared it would report nothing tested and pass **without running a test**; D10's default keeps it running. Its cached results are emptied first (R6), so the new modification is tested, not answered from an old result |
| 4 | this repository, `ci.yml`, `just validate` and `just config-drift` | the declarations and `generated/` | pass on each recorded commit |
| 5 | this repository, `ci.yml`, `perform`: `just cloud-perform aws-east2-runtime` | due bakes, releases, retention | runs on the new chain; nothing is due after the proof |
| 6 | this repository, `ci.yml`, `perform`: `just ci-login-proof --runtime aws-east2-runtime` | every standing instance on the runtime | logs into `login-node`. While no standing instance exists (between the decommission and the proof) it prints "no standing instance to log into" and exits 0, recording nothing: it would **pass without running**. No push to `main` happens in that window (R4), so it does not arise |
| 7 | this repository, `opa-workload-probe.yml` (by hand only) | a standing machine of a managed group | with `login-node` standing, judges the role; with none, says "role: not judged" and exits 0 |
| 8 | this repository, `scripts/inventory` | `cfg/runtime-builders.yml` and the records | the operator's own command, never CI; after the teardown its `check` fails until a new take is accepted, by 002's design (R9) |
| 9 | cs-image-system, its `Justfile` (`config_root`) and `scripts/release.py` legs `test-mods`, `dry-run-all`, `state-query-strict`, and the release-take preflight | this tree, copied or in place | they run on whatever the tree holds; mid-reset they would read a half-done tree, so no release is made during the reset (R4). Afterwards `test-mods` no longer exercises the retired-Debian archive case (`imgfile-data-science` on `my-deb-11`, which cs-image-system's specification 014 relied on): that case **passes without running** there. Owed in cs-image-system (R12, row 9) |
| 10 | cs-image-system, `scripts/release-watch` | this tree's `main` `perform` log: the guard and what was baked | reads the first push after the reset; correct if R4's order holds |
| 11 | cs-image-system, specification 010, open task T047 | `just record` here, expecting `servers.yaml` to list every launched POSIX-owned machine | after the reset no POSIX-owned machine stands, so it would **pass without running**. Owed in cs-image-system (R12, row 10) |
| 12 | the families (aws, google-cloud, okta) live tests | their own fixtures; the okta CI counts OPA resource groups | unaffected: the VPCs are not touched, and the groups are carried |

The packer, mkosi, ansible-mod, azure and starter-tree repositories
hold no live proof that reads this tree or a cloud object by these
names.

**Rationale**: FR-003, SC-006, Principle X.

## R12. Statements the reset makes untrue (FR-017, FR-018, Principle X)

**Decision**: this repository's own statements are corrected by the
reset; those in cs-image-system are corrected there, by a change of
its own named here and made on the operator's word (D12). The table
is in [plan.md](plan.md), "Principle X".

**Rationale**: a configuration repository does not edit another
repository's documents from its own branches; cs-image-system's
documents are a change there, under its own constitution. The
specification allows either: "corrected, or the change in that
repository that will correct it named".

**Alternatives considered**: making the cs-image-system corrections
in the same session, on a branch there, before this specification is
done (D12's other choice).

## R13. The release the reset runs on

**Decision**: `0.1.23.dev1`, which `.csis-version` pins and which is
cs-image-system's newest release (tagged 2026-12-11). No release is
taken until the reset is done; one published meanwhile is taken
after (the specification's fourth clarification of 2026-12-11).

## What the specification leaves open or sets against itself

1. **"Eleven image series"** (Why, Key Entities, SC-001). The tree
   declares ten (three base-image series, seven instance-image
   series). The records hold eleven names because `lineage.yaml`
   keeps one build of `basic-rhel-8`, the old name of `basic-rh-10`.
   SC-001's "from 11 to 2" counted declared series, so it reads "from
   10 to 2" (D11). Corrected in the specification on 2026-12-18, on
   the operator's answer.
2. **The POSIX proof group** (edge case: "not carried unless the
   basics need it") against FR-008 (the identity records carried
   unchanged). `pxproof` is unmanaged and could be removed without
   failing validation, but its id would move to `ids.yaml`'s retired
   list, which changes a carried identity record; its file also says
   a once-managed group "never leaves the configuration", and
   `posix-local`, its builder, is `oktagroups`' `posix:` delegate and
   must stay either way. The default is to carry it (D6).
3. **"The identity plan, run dry"** (FR-001, FR-009, SC-003) names a
   thing the system does not have (R5, D2).
4. **FR-013** asks for records no command can empty (R6, D5).
5. **README's "What stands"** (FR-017) and Principle VIII ("a
   document here says nothing a record can say"). The page after the
   reset names what is declared to stand by design and points to the
   records for what stands; it repeats no record.
6. **The emptiness on AWS** (edge case) is shown by 002's re-take
   (R9), not by asking for the mark.
7. **The smallest image** (assumption: "the smallest that prove a
   bake, a launch, a login and a release") against SC-006 ("zero live
   proofs ... pass without running"): an image with no modification
   leaves `test-mods` with nothing to run. The default adds one bash
   modification (R8, D10).
8. **The analysis of 2026-12-18** (28 findings) changed the order
   (R4), the identity checks (R5), the proof's dry forms (R10) and
   the emptiness check's one accepted row (R9), and amended the
   specification's FR-006, FR-012, FR-013, SC-006 and its edge case
   on AWS. Its two questions were answered with their defaults: four
   branches (A1) and one take before and one after (A2), both named
   in [plan.md](plan.md), Complexity Tracking.
