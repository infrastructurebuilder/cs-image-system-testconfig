<!--
Sync Impact Report (the amendments' record)

Version change: 1.0.0 -> 1.0.1 (PATCH, wording), 2026-12-11, by the
  operator's decision D9 at the planning of specification 002 ("B":
  amend before the tasks are written).
Modified: Principle II (its list of acceptance commands gains the check
  of a tool of this repository's own); Additional Constraints (the
  "single entry point" bullet says how such a tool keeps a `Justfile`
  of its own). No principle added, removed or renamed; no section
  added or removed.
Why PATCH: both sentences already allowed "a command that passes or
  fails"; the change names a case the wording left unclear, and no rule
  is loosened for the configuration itself. (Read as a material
  expansion it would be MINOR, 1.1.0; the operator's D9 answer took it
  as wording.)
Templates: unchanged; they read this file at run time.
Deferred items: none new.

Version change: none -> 1.0.0
Ratified: 2026-12-06, by the operator ("setup cs-image-system-testconfig
  as a speckit enable repo like all these others").
Source: cs-image-system's constitution 1.4.0 (cs-image-system-3,
  .specify/memory/constitution.md), carried over in the shape the
  provider families' repositories took it: its users, principles,
  constraints, workflow and governance. Those repositories hold code;
  this one holds a configuration, so each principle is fitted to a
  configuration repository: what is declared, what a run records, what
  the release owns. Where this file is silent, that one holds
  (Governance).
Sections: Users; Core Principles I-X; Additional Constraints; Development
  Workflow; Governance.
Templates: plan, spec and tasks templates read this file at run time and
  were not modified.
Deferred items: the release's `.gitignore` ignores every dot-named file,
  so `.specify/` and `.claude/` are tracked by adding them by force
  (Principle VI) until a release's `.gitignore` names them.
-->

# cs-image-system-testconfig Constitution

## Users

Every specification names which of these it serves.

- **Operators** add and change the entries here (images, instances,
  storages, groups) and keep the environment working through this
  repository's CI.
- **An adopting team** reads this repository as the worked example of a
  configuration: the first one `cs-image-system init-config` wrote,
  driven the way the system's daily driver says.
- **A plugin author**, and whoever releases the system, proves a release
  against this tree: the system's and the families' live proofs read it.
- **Modellers and scientists** log into the instances this configuration
  declares, as members of its groups. They never touch the repository.

## Core Principles

### I. Purpose first

This repository is a real, working configuration of cs-image-system:
the reference each release is taken into and proven against, and the
environment its groups' members log into. Every specification MUST name
the user it serves from the list above. Work that serves none of them
MUST state its reason in its specification.

The system's founding requirements are cs-image-system's
[GOALS.md](https://github.com/infrastructurebuilder/cs-image-system-3/blob/develop/GOALS.md).
Every specification MUST name the `GOALS.md` requirement it advances,
or say that it advances none and why, as a header line after **Users
served**: `**Advances (GOALS.md)**: <requirement>` or
`**Advances (GOALS.md)**: none: <why>`.

Rationale: a named user and a named requirement keep the configuration
pointed at the payload, an image correct for a given HPC model, and not
at exercising the system for its own sake.

### II. Acceptance is executable

Every specification MUST end in a command or CI job that passes or
fails: `just test`, `just config-drift`, `just state-query --strict`,
`just full-test`, a cycle recipe, the check of a tool of this
repository's own (Additional Constraints), or a job of this repository's
workflow. A review, a reading or a document is not acceptance. A
skipped check is a failed check: a green job is not proof that its
steps ran, so its summary is read.

Rationale: a gate that skipped and passed lets a change through
unproven.

### III. Nothing irreversible by default

A run is a dry run unless told otherwise, and a real run passes the
plan gate. A specification MUST name every standing thing it destroys
(an instance, a storage, an image that is released); nothing is
destroyed that no declaration and no specification names.

The Okta and OPA objects this configuration names (its groups, their
resource groups, policies and enrollment tokens, and its users) are in
use outside this system. No change here may alter or destroy one. A
plan that would change or destroy one is not applied, and a declaration
that would produce such a plan is not merged, until a specification the
operator has approved for that purpose says otherwise.

Rationale: a destroyed volume takes its data with it, and an identity
object changed here changes it for people who have never heard of this
repository.

### IV. Records and emission are written by runs

`meta-state/` is the system's memory of what exists. It MUST NOT be
edited by hand; the one exception is appending names to
`meta-state/aliases.txt`. `generated/` is the emission of the
declarations at HEAD: `just config-drift` MUST pass on every commit of
`develop`, and a change of the emission is read file by file, never
accepted wholesale.

A record is dropped only after what it records is gone, through the
recorded path (a disposal, a decommission, a declared `destroyed`), or
by `forget` for something that no longer exists. Reality MUST match
the records before a real run starts (`just state-query --strict`).

Rationale: the records are how the system knows what it owns. A record
edited by hand, or dropped while its resource stands, leaves something
running that nothing will ever clean up.

### V. Public by construction

This repository is public. Every commit MUST pass the public-safe gate
(the pre-commit hook; it is never bypassed). A secret value appears
only as its ciphertext (`ENC[age:...]`); credentials arrive through the
environment and are never in the tree; `_private/` and `_uncommitted/`
are never committed. What the gate may let through is a decision,
listed with its reason in `cfg/_config.yml` `public_safe.allow`.

Rationale: the tree, its emission and its records are published as they
are committed.

### VI. The release owns its parts

The files `cs-image-system init-config` writes are the release's, byte
for byte: the `Justfile`, the workflows under `.github/workflows/`,
`CI_SETUP.md`, the pre-commit hook, `.gitignore`, `tfmodules/` and
`.csis-version`. They MUST NOT be edited here. They change by taking a
release (`just take <version>`); a change one of them needs is made in
cs-image-system and taken.

The configuration writes only words a released plugin registers. A
plugin comes from the package index, by the extra its `type:` word
needs; nothing here reads another repository's checkout.

The release's `.gitignore` ignores every dot-named file, so Spec Kit's
own directories (`.specify/`, `.claude/`) are tracked by adding their
files by force (`git add -f`), and a new file under either is added the
same way.

Rationale: a release-owned file edited here is refused by the next
take, and a configuration that needs a development checkout proves
nothing about the release an adopting team installs.

### VII. A budget, and subtraction preferred

Every plan MUST state its expected effect on the number of declared
images, instances, storages and groups, on what stands in each cloud
afterwards, and on what a full bake of the tree takes. Growth in any of
them MUST carry a reason written in the plan. Removing a declaration is
a first-class outcome and needs no further justification.

Rationale: every declaration is baked, stored, proven on each release
and paid for.

### VIII. One source per fact

A fact about the environment is declared once, in the YAML. What exists
is in the records, and a document here says nothing a record can say.
What a file or a field means is cs-image-system's own documents, linked
by URL, never restated here.

Rationale: a fact kept by hand beside its record drifts, and the state
query cannot check a sentence.

### IX. Tests guard what a user would meet

A test declared here (an image's post-bake test, a modification's test)
MUST assert something a user of the image would meet: a package
present, a command answering, a mount in place. It MUST NOT assert
wording or ordering. A build is released only on a passing record of
its tests.

Rationale: an image is correct for a model when the model runs on it,
and only a test on the built image can see that.

### X. What a change makes false is part of the change

Every plan MUST list the statements elsewhere that the change makes
untrue (this repository's `README.md`, cs-image-system's documents and
starters that name this tree, the families' live proofs that read it),
and the change MUST correct them, or name the change in the other
repository that will.

Rationale: this tree is described in several repositories, and each
change opens a seam between them.

## Additional Constraints

- The `Justfile` is the single entry point, and it is the release's
  (Principle VI): `init`, `build`, `test`, `full-test`, `release`.
  `just test` is the local acceptance tests (every rule of `validate`,
  and public-safe); `just full-test` runs before `just release
  <runtime>`. A tool of this repository's own, kept outside the
  release's files (Principle VI) and run on the operator's machine,
  keeps a `Justfile` of its own under its directory with the same five
  targets (`just <directory>/test`); the release's `Justfile` stays the
  single entry point for the configuration, and `just test` at the
  root still covers the tool's files for the public-safe gate.
- The command is the release `.csis-version` pins, installed from the
  package index. A record committed here is written by that release,
  not by a development checkout. Until cs-image-system's 1.0 the release
  is taken from TestPyPI, by the install form the `take` recipe uses.
- `develop` is where work is committed; `main` is what CI performs on,
  and CI pushes its records back to `main`. `develop` catches up from
  `origin/main`, by fast-forward only, before anything is committed.
  `main` moves only by the operator's push of `develop`. Neither is
  force-pushed.
- Credentials arrive through the environment only (`README.md`,
  "Credentials, secrets and people").
- Google Cloud spending is the operator's own money. Nothing stands
  there between cycles beyond what the records say stands by decision; a
  cycle tears down what it creates, and a run that leaves a billable
  resource standing says so.
- The AWS account and its networking are shared with other projects.
  Existing networking is never changed from here.
- The configuration carries no overlay files (`README.md`, "No
  overlays").

## Development Workflow

- Work is specified with Spec Kit: a specification (what and why, for a
  named user), then a plan, tasks, implementation and convergence.
- A specification describes changes only. The configuration as it stood
  when this constitution was ratified is not specified here; its
  declarations, its records and its history describe it.
- One feature branch per specification, `feature/<name>` from `develop`,
  finished by a squash-merge with the branch kept. A feature branch
  carries declarations, documents and the dry emission (`just record`).
  A real run is made from `develop`, caught up with `origin/main`, after
  the merge, so that no record is written on a branch whose records are
  behind. Nothing is committed to `main` directly. Nothing is committed
  or pushed unless the operator asks, and no real run starts unless the
  operator asks.
- A specification is **done** when all of the following hold, each shown
  by a command or a record, not by a reading:
  1. Every task in its `tasks.md` is checked, and each has a record of
     what was done and the evidence (a commit, a run, a count).
  2. `/speckit-converge` was run after the last implementation and
     appended nothing, or every task it appended is itself done.
  3. The acceptance it ends in (Principle II) was run at the end and
     passed: its quickstart walked step by step, each result recorded.
  4. Its branch is squash-merged into `develop`, the branch kept.
  5. When its plan names real runs (a bake, a cycle, a release on a
     runtime), each finished, its records are committed and pushed, and
     `just state-query --strict` passes afterwards. When the plan names
     none, the records say that none applies.
  6. Its `spec.md` status line and its row in `specs/README.md` say
     **complete**, with the date.

  Until all six hold, a specification is **in progress**; one that is
  merged but not yet done is **merged**. A step that does not apply is
  named as not applying in its tasks' records rather than left out.

  Rationale: a merge proves the declarations moved, not that the
  environment did.
- A defect that does not block a named user waits until its declaration
  is touched for another reason.

## Governance

This constitution is derived from cs-image-system's constitution
(1.4.0). Where this one is silent, that one holds; where they disagree,
this one holds for this repository, and the difference is named in an
amendment.

- **Amendment.** The operator amends the constitution. Each amendment is
  recorded with a version bump: MAJOR when a principle is removed or
  redefined, MINOR when a principle or section is added or materially
  expanded, PATCH for wording.
- **Compliance.** Every plan carries a constitution check against
  Principles I to X. A violation MUST be justified in the plan's
  complexity section, or the plan changes.
- **Review.** A specification is reviewed against Principles I and II
  before it is planned: it names its user and its requirement, and ends
  in an executable acceptance.

**Version**: 1.0.1 | **Ratified**: 2026-12-06 | **Last Amended**: 2026-12-11
