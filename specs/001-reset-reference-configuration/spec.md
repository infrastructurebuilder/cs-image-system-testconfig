# Feature Specification: The reference configuration starts again from basics, with Okta untouched and its history kept

**Feature Directory**: `specs/001-reset-reference-configuration`

**Feature Branch**: `feature/001-reset-plan`, then `feature/001-teardown`, `feature/001-rewrite` and `feature/001-standing` (the plan's D1; the first name given here, `feature/001-reset-reference-configuration`, is over this repository's 38-character limit)

**Created**: 2026-12-06

**Status**: In progress, 2026-12-19: 6 of 80 tasks done ([tasks.md](tasks.md)); the plan and tasks on `develop`. Tasks ready 2026-12-18, rewritten after `/speckit-analyze 001` the same day, its remedies applied on the operator's word. Planned 2026-12-17 ([plan.md](plan.md)); its twelve decisions answered 2026-12-18, every one with its default; "eleven image series" corrected to ten (D11). Clarified, 2026-12-11: five more questions answered (Clarifications); it waits for an inventory of both accounts, a specification of its own (FR-000). Drafted 2026-12-06, with two questions answered the same day

**Input**: User description: "specify the reference reset" (the operator, 2026-12-06), after asking "How much effort would it be to reset cs-image-system-testconfig from scratch? We have existing images, but they feel somewhat legacy for the changes that have happened and will happen soon", and deciding the same day: the reset is in place ("I want to retain the history of what came before"); the configuration is rewritten entirely and stripped "down to basics so that we could move forward more methodically"; the storage, the images and the instances that stand are expendable ("we aren't actually using any of those at the moment"); "the okta part must not be altered, as it is in use outside of this system".

**Users served**: operators, who get a configuration small enough to
read whole, in which everything declared is declared on purpose, and to
which each later thing is added by a specification of its own; an
adopting team, which reads the reference as the worked example of a
configuration after its first cycle; a plugin author and whoever
releases the system, whose releases are proven against this tree and
who must be told which proofs lose their target. No modeller is served
or harmed: nobody but the operator uses the machines today (the
operator, 2026-12-06).

**Advances (GOALS.md)**: "Operate as one or more lifecycles": the reset
walks every lifecycle to its end for real (an instance decommissioned,
every image disposed, every storage destroyed) and then from its
beginning (a first bake, a first launch, a first release) on the
released system, with the identity lifecycle held still throughout.

## Clarifications

### Session 2026-12-06

- Q: The five OPA groups are managed in this configuration's identity
  state, so dropping their declarations would plan their destruction.
  How does the reset keep Okta untouched? → A: They are carried over
  unchanged: the group and user declarations, the identity records and
  the two identity state workspaces stay exactly as they are; the
  rewrite covers everything else, and the identity plan reads "no
  changes" before and after.
- Q: What does the stripped-down configuration still declare when the
  reset is done? → A: Three runtimes (`aws-east2-runtime`,
  `gcloud-east1` and the local docker runtime), one base image and one
  instance image on AWS proven by an ephemeral instance, and one small
  standing AWS instance with OPA login and no storage, so that CI's
  login proof on `main` keeps a target. No storage, and nothing on
  Google Cloud.

### Session 2026-12-11

- Q: Before any teardown step deletes anything in AWS or Google Cloud,
  what decides which resources it may touch, and who approves the list?
  → A: Stop first (the operator, "C"): a separate specification
  inventories everything in both accounts and classifies it, and this
  reset starts only after that specification is complete.
- Q: After the reset, do this configuration's records start empty, with
  everything before read through the tag, or are the old records kept as
  live history? → A: They start again (the operator, "A"): the run
  journal and the lineage records hold no entry of the old configuration,
  which is read behind the tag (FR-002); only the alias pool's spent
  names carry over (FR-011).
- Q: Which of the system's starter configurations does the rewritten
  configuration begin from? → A: None (the operator, "C"): each
  declaration is written by hand from the system's documents, and the
  plan gives the reason for each.
- Q: Which release of the system does the reset run on, from start to
  end? → A: The newest release this repository has taken when the reset
  starts, after the inventory (the operator, "A"); no release is taken
  until the reset is done, and one published meanwhile is taken after it.
- Q: After the proof, does the standing AWS instance stay running, or is
  its power state the operator's? → A: The operator's (the operator,
  "A"): it runs for the proof, a member and CI log in, and CI's push to
  `main` is made while it runs; afterwards a push that finds it stopped
  skips the login proof and says so, as for any machine.

## Why

The reference configuration grew while the system was being built. It
declares ten image series, two instances, six storages and five
runtimes; 41 machine images stand on AWS and one on Google Cloud, with
a standing machine, a volume, two shared filesystems, two buckets and a
disk (the strict state query of 2026-12-06, which found reality and the
records in agreement). Most of it was declared to prove one stage or
another of the system, and none of it is in use: the operator does the
modelling work by hand. The system's providers are now released from
repositories of their own, its words are changing, and the first real
model images are ahead. Carrying the old declarations through those
changes costs a bake, a proof and a reading at each one, for things
nobody needs.

The parts that are stable are few: the AWS account and its networking,
where the state is kept, and the Okta identities, which other projects
use too. The reset keeps exactly those, removes everything else from
the clouds through the system's own recorded paths, and writes the
configuration again as the smallest one that still proves the system
end to end. What came before stays in this repository's history.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - The clouds hold only what the configuration declares (Priority: P1)

An operator ends the old configuration: the standing machine is
decommissioned, every recorded image is disposed of, every declared
storage is destroyed, each through the path the system records, and
only then are the records of those things dropped.

**Why this priority**: this is the part that cannot be undone, and the
part where a wrong order leaves things running that no record knows.
It could also reach resources in the shared accounts that are outside
this system's scope, so it starts only from the completed inventory of
both accounts (FR-000; Clarifications, 2026-12-11).

**Independent Test**: after the teardown and before anything new is
baked, the strict state query passes with nothing recorded but the
identities; the Google Cloud runtime's emptiness check passes; nothing
carrying this configuration's mark remains on AWS.

**Acceptance Scenarios**:

1. **Given** reality and the records in agreement, **When** the teardown
   starts, **Then** each thing is removed through its recorded path (a
   decommission, a disposal, a declared destruction), one kind at a time,
   and after each step the strict state query still passes.
2. **Given** a teardown step that fails, **When** it is looked at,
   **Then** the records still say what stands, the step can be run
   again, and no record has been dropped to get past it.
3. **Given** the teardown finished, **When** the clouds are asked,
   **Then** no instance, image, image snapshot, disk, filesystem or
   bucket of this configuration remains on AWS or Google Cloud, and
   Google Cloud bills for nothing of it.
4. **Given** everything gone, **When** the records are dropped,
   **Then** they are dropped by the system's own commands where one
   exists, and what was recorded before remains readable in the
   repository's history behind a tag.

---

### User Story 2 - Okta is exactly as it was (Priority: P1)

Everyone who uses the Okta and OPA objects this configuration names,
inside this system and outside it, finds them unchanged after the
reset.

**Why this priority**: the identities are in use outside this system; a
change here changes them for people who have never heard of this
repository.

**Independent Test**: the identity plan, run dry before the reset and
after it, proposes no change; the strict state query's view of the five
groups (their ids, their members, their policies, their enrollment
tokens) is the same before and after.

**Acceptance Scenarios**:

1. **Given** the identity plan run dry before anything else, **When**
   it proposes any change, **Then** the reset stops there and the
   operator decides; nothing is torn down.
2. **Given** the rewritten configuration, **When** the identity plan is
   run dry, **Then** it proposes nothing to add, change or destroy.
3. **Given** the reset finished, **When** the identity state is looked
   at, **Then** its two workspaces are where they were, holding what
   they held.

---

### User Story 3 - The smallest configuration proves the system end to end (Priority: P2)

An operator, or an adopting team reading over their shoulder, runs the
rewritten configuration from its first bake to a standing machine
somebody can log into.

**Why this priority**: an empty configuration proves nothing; the reset
is done when the small one works.

**Independent Test**: on the released system, the base image and the
instance image bake, an ephemeral instance launches from the instance
image, passes its tests and is torn down, the build is released, the
standing instance launches from the released build, a member of its
group and CI's workload both log into it, and the strict state query
passes at the end.

**Acceptance Scenarios**:

1. **Given** the rewritten configuration, **When** it is validated and
   run dry, **Then** every rule passes and the committed emission is
   current.
2. **Given** the first real cycle, **When** it finishes, **Then** one
   base image and one instance image exist on AWS, the instance image's
   tests have a passing record, and the build is released.
3. **Given** the standing instance, **When** a member of its group logs
   in through OPA and CI logs in as its workload, **Then** both
   succeed, and the instance holds no storage of this configuration.
4. **Given** a push of the finished configuration to `main`, **When**
   CI performs, **Then** every job passes and each job's summary shows
   its steps ran.

---

### User Story 4 - Nothing is left saying what is no longer true (Priority: P3)

A reader of this repository, of cs-image-system's documents, or of a
provider family's live proofs finds statements that match the reset
configuration.

**Why this priority**: the reference is described in several
repositories, and several live proofs read it.

**Independent Test**: a search of this repository and of the system's
other repositories finds no statement naming a machine, an image or a
storage the reset removed as something that stands; every live proof
that read one says what it finds now.

**Acceptance Scenarios**:

1. **Given** this repository's `README.md`, **When** it is read after
   the reset, **Then** "What stands" matches the records, and the open
   decision about `efs-storage` is closed.
2. **Given** a live proof elsewhere that read something the reset
   removed, **When** it runs afterwards, **Then** it neither fails nor
   passes without running: it says what it found, or its own repository
   carries the change that names the new target.

### Edge Cases

- A storage that must be emptied before it can be destroyed (a bucket,
  a filesystem with data) is emptied: its contents are expendable by the
  operator's word of 2026-12-06. That word covers this configuration's
  declared storages and nothing else in the account.
- A build that is released is disposed of like any other; the release
  records go with the builds they name.
- The volume is in use by the standing machine: the machine goes first.
- The AWS runtime cannot list its own inventory, so the system's
  emptiness check does not run there (it fails saying so, 2026-12-06).
  Emptiness on AWS is shown by the strict state query and by a re-take
  of 002's inventory whose list of what the reset would delete is empty
  (amended 2026-12-18, the analysis's M10); nothing off that list is
  touched.
- The AWS account and its networking are shared: nothing is removed
  that the records do not name.
- A machine that enrolls in OPA when it launches, and one that leaves
  when it is decommissioned, is the ordinary life of a machine under a
  carried group; it is not a change to the identity objects. The plan
  records what a decommission leaves behind in OPA today, and adds no
  write of its own.
- Names already spent from the alias pool stay spent: the new machines
  take names nobody has had.
- CI's `perform` job guards the Google Cloud runtime: a change of its
  declarations fails the job until the operator has run that runtime's
  cycle by hand and recorded it. The Google Cloud teardown is the
  operator's own run, recorded before `main` is pushed.
- The containers and volumes on the local docker daemon that carry no
  mark of this configuration are not its own and are left alone.
- A group that is not an OPA group (the POSIX proof group) is not
  carried unless the basics need it; it holds nothing in Okta.
- A record that no command of the system can drop is listed in the
  plan and dropped only with the operator's approval, as a named
  exception to the constitution's Principle IV.
- The reset is made on one release of the system from start to end: the
  newest one this repository has taken when it starts. A release
  published meanwhile is taken only after the reset is done.

## Requirements *(mandatory)*

### Functional Requirements

**Before anything is removed**

- **FR-000**: The reset MUST NOT start until a specification of its own
  ([002](../002-account-inventory/spec.md)), completed before this one,
  has inventoried everything in the AWS account and the Google Cloud
  project this configuration uses and placed each resource in one of
  its classes. The teardown touches only the teardown list 002 derives
  (its FR-009): the resources classified "this configuration's,
  recorded", and the "this configuration's, unrecorded" ones the
  operator approves. Everything else is left alone, including "this
  configuration's foundation, kept" (what the configuration needs to
  run at all, 002's FR-016) and "shared, kept".
- **FR-001**: The reset MUST start only when the strict state query
  passes and the identity plan, run dry, proposes no change. If either
  fails, nothing is torn down until the operator decides.
- **FR-002**: The commit before the reset MUST be marked with a tag, so
  that the configuration, its emission and its records as they stood are
  one checkout away.
- **FR-003**: The plan MUST list every live proof, in this repository's
  CI, in cs-image-system and in the provider families' repositories,
  that reads something the reset removes, and say what each finds
  afterwards.

**The teardown**

- **FR-004**: Every instance, image and storage the old configuration
  recorded MUST be removed through the system's recorded path for its
  kind: the standing instance decommissioned, every recorded image on
  every runtime disposed of, every declared storage destroyed by
  declaration. Nothing is deleted directly in a cloud.
- **FR-005**: The order MUST keep the records true at every step: what
  uses a thing goes before the thing, the strict state query passes
  after each kind is removed, and a record is dropped only after what it
  records is gone.
- **FR-006**: After the teardown, nothing of this configuration MUST
  remain on AWS or Google Cloud except the identity state, the state
  backends, what 002 classes "this configuration's foundation, kept",
  and, if the instance root keeps it, that root's own security group,
  which the new machine reuses; on Google Cloud the runtime's emptiness
  check MUST pass. (Amended 2026-12-18, the analysis's H7 and H9.)
- **FR-007**: Nothing outside what the records name MUST be changed or
  removed: not the account's networking, not another project's
  resources, not anything unmarked.

**Okta**

- **FR-008**: The declarations of the five OPA groups and of the users
  they name, the identity records and the two identity state workspaces
  MUST be carried over unchanged.
- **FR-009**: No Okta or OPA object (a group, a resource group, a
  policy, an enrollment token, a user, a membership) MUST be created,
  changed or destroyed by the reset; the identity plan MUST propose no
  change after the rewrite.

**The rewritten configuration**

- **FR-010**: The configuration MUST declare three runtimes
  (`aws-east2-runtime`, `gcloud-east1`, the local docker runtime), one
  base image and one instance image on AWS, one ephemeral instance that
  proves the instance image, and one small standing instance on AWS
  that belongs to a carried group, is reached through OPA and holds no
  storage. It MUST declare no storage and nothing on Google Cloud.
- **FR-011**: The AWS account, its networking and the state backends
  MUST be declared as they are now; the alias pool MUST keep every name
  already spent.
- **FR-012**: Every new declaration MUST be written by hand for the
  released system the reference pins, from that release's documents and
  not from a starter, and each one MUST have its reason in the plan;
  what FR-008 and FR-011 carry keeps its text. (Amended 2026-12-18, the
  analysis's M7.)
- **FR-013**: The records after the reset MUST describe only what
  exists: no build, instance, storage, pin, release or proof of the old
  configuration remains as a live entry: the run journal, the lineage
  records, the pins, the release records and the proofs start empty.
  What carries over is the alias pool's spent names, and the ledgers the
  system never deletes from (closed instance generations, storage
  tombstones, ids, state locations), none of which is a live entry of the
  old configuration. (Amended 2026-12-18, the analysis's H8.)

**The proof**

- **FR-014**: On the pinned release, the base image and the instance
  image MUST bake, the ephemeral instance MUST launch, pass the
  instance image's tests and be torn down, the build MUST be released,
  and the standing instance MUST launch from the released build.
- **FR-015**: A member of the standing instance's group, and CI as its
  workload, MUST each log into it.
- **FR-016**: `just test`, `just config-drift` and `just state-query
  --strict` MUST pass at the end, and CI on `main` MUST pass with every
  job's steps shown to have run, on a push made while the standing
  instance runs. After that push its power state is the operator's: a
  later push that finds it stopped skips the login proof and says so.

**What the reset makes false**

- **FR-017**: This repository's `README.md` MUST say what stands after
  the reset, and close the open decision about `efs-storage`.
- **FR-018**: Every statement in cs-image-system's documents, starters
  and reminders, and every live proof in it or in a provider family's
  repository, that names something the reset removed MUST be corrected,
  or the change in that repository that will correct it MUST be named.

### Key Entities

- **The carried parts**: the AWS account and its networking, the state
  backends, the OPA groups and users with their records and state, the
  alias pool, the parts the release owns.
- **The old configuration**: ten image series, two instances, six
  storages, five runtimes, and their builds, pins, releases and proofs.
- **The basics**: three runtimes, one base image, one instance image,
  one ephemeral instance, one standing instance.
- **A recorded path**: the system's own way of ending a thing (a
  decommission, a disposal, a declared destruction), which updates the
  record as it goes.
- **The tag**: the mark on the last commit of the old configuration.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Declared image series go from 10 to 2, declared storages
  from 6 to 0, declared runtimes from 5 to 3, and declared instances
  stay at 2 (one ephemeral, one standing).
- **SC-002**: Machine images of this configuration on AWS go from 41 to
  the builds of the new chain; on Google Cloud, images, disks and
  buckets of this configuration go to zero.
- **SC-003**: The identity plan proposes zero additions, zero changes
  and zero destructions before the reset and after it, and the five
  groups' ids, members, policies and enrollment tokens read the same.
- **SC-004**: The strict state query reports zero missing, zero foreign
  and zero changed after each kind is removed and at the end.
- **SC-005**: One member and CI's workload each log into the standing
  instance; one build is released.
- **SC-006**: Zero statements in this repository or the system's other
  repositories name something the reset removed as standing, and zero
  live proofs in this repository fail or pass without running because of
  it; those in other repositories are named with the change that will
  correct them (FR-018). (Amended 2026-12-18, the analysis's M8.)
- **SC-007**: The old configuration, its emission and its records are
  recoverable from one tag.

## Assumptions

- The inventory that FR-000 requires is this repository's
  specification 002 (drafted 2026-12-11); this one is not planned until
  that one is complete.
- The words a configuration writes for Google Cloud are to change
  (`gcloud` to `gcp`, the Google Cloud family's specification 002); that
  change is taken when it is released and is no part of this reset.
- The one base image and the one instance image are the smallest that
  prove a bake, a launch, a login and a release; the plan names them.
  The model images, the Cloud Sandbox workflow work ("cloudflow", its
  phase 3) among them, come by later specifications, each adding what it
  needs: a storage, a group's machine, a Google Cloud chain.
- The destructions are the operator's to start: each real run of the
  teardown is made when the operator asks for it, from `develop`.
- Google Cloud holds nothing afterwards, so its monthly cost for this
  configuration is nothing until a later specification declares
  something there.
- The local docker runtime stays declared and holds nothing of this
  configuration until a later specification uses it.
