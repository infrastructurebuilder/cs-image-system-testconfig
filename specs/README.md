# Specifications

Changes to the reference configuration are specified here with Spec
Kit, under the [constitution](../.specify/memory/constitution.md). A
specification says what changes and why, for a named user, names the
cs-image-system
[GOALS.md](https://github.com/infrastructurebuilder/cs-image-system-3/blob/develop/GOALS.md)
requirement it advances (or says it advances none and why), and ends in
an acceptance that a command or a CI job can pass or fail. The
configuration as it stood when Spec Kit was adopted (2026-12-06) is not
specified here; its declarations, its records under `meta-state/` and
its history describe it.

Each specification is one directory: `spec.md` says what and why,
`plan.md` how, and `tasks.md` the steps, each ticked when it is done and
recorded with its evidence. A specification is **complete** only when
the constitution's definition of done holds (Development Workflow: every
task checked and recorded, `/speckit-converge` run after the last
implementation, its quickstart walked, its branch squash-merged, the
real runs its plan names finished with their records pushed and the
strict state query passing, and its status line saying so); until then a
merged one is **merged**.

The **State** cell holds only a specification's latest state and its
date, linked to its entry under [Where each spec stands](#where-each-spec-stands),
which holds what led there.

**Converged** is ✅ when the last `/speckit-converge` run on the
specification appended no task, and ❌ when it appended tasks or has
never been run. **Last converge check** is the date of that run, or
`never`. **Pin** is the cs-image-system release (`.csis-version`) the
specification's acceptance ran against; this repository makes no
releases of its own, so the table has no "Released in".

| # | Spec | Converged | Serves | Ends in | State | Needs first | Branch | Tasks | Pin | Last converge check |
| ---: | --- | --- | --- | --- | --- | --- | --- | ---: | --- | --- |
| 1 | [001 The reference configuration starts again from basics, with Okta untouched and its history kept](001-reset-reference-configuration/spec.md) | ❌ | operators; an adopting team; a plugin author and whoever releases the system | the old instances, images and storages gone through their recorded paths, the identity plan proposing no change before and after, and the smallest configuration (three runtimes, one AWS image chain, one standing instance) baked, released and logged into, with the strict state query and CI on `main` passing | [clarified 2026-12-11](#001-the-reference-configuration-starts-again-from-basics-with-okta-untouched-and-its-history-kept) | an inventory and classification of everything in both accounts, a specification of this repository's own (not yet drafted; FR-000) | `feature/001-reset-reference-configuration` |  |  | never |

## Working on a specification

`/speckit-specify`, then `/speckit-clarify` to settle open points,
`/speckit-plan`, `/speckit-tasks`, `/speckit-implement`, then
`/speckit-converge`. One feature branch per specification,
`feature/<name>` from `develop`; a real run is made from `develop`
after the merge (the constitution, Development Workflow).

## Where each spec stands

### [001 The reference configuration starts again from basics, with Okta untouched and its history kept](001-reset-reference-configuration/spec.md)

- clarified 2026-12-11
  - drafted 2026-12-06, its two questions answered the same day (Okta carried over unchanged; the basics: three runtimes, one AWS image chain proven by an ephemeral instance, one small standing instance, no storage, nothing on Google Cloud); committed `40e260f` and merged to `develop` that day
  - the operator's note of 2026-12-10 (`c1ca8d3`): check the existing resources before proceeding, since the teardown could reach resources outside this system's scope
  - `/speckit-clarify` 2026-12-11 answered five more questions (`68363b5`): an inventory and classification of everything in both accounts comes first, as a specification of this repository's own, not yet drafted (FR-000); the records start again; no starter; the newest release taken when the reset starts; the standing instance's power state the operator's after the proof
  - not yet converged: `/speckit-converge` has never been run on it
