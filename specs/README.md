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
| 1 | [002 Everything in the AWS account and the Google Cloud project is listed and classified before anything is torn down](002-account-inventory/spec.md) | ❌ | operators; a plugin author and whoever releases the system (and, protected by it, the other work in the shared AWS account) | every resource in both places, in every region, listed and placed in one of five classes with its evidence, taken by one command of this repository's own that changes nothing and can be re-taken and compared, its check exiting 0 (nothing unread, unclassified, different or urgent), with the strict state query passing before and after | [in progress (95 of 109 tasks) 2026-12-14](#002-everything-in-the-aws-account-and-the-google-cloud-project-is-listed-and-classified-before-anything-is-torn-down) | nothing | `feature/002-inventory` | 109 |  | 2026-12-12 |
| 2 | [001 The reference configuration starts again from basics, with Okta untouched and its history kept](001-reset-reference-configuration/spec.md) | ❌ | operators; an adopting team; a plugin author and whoever releases the system | the old instances, images and storages gone through their recorded paths, the identity plan proposing no change before and after, and the smallest configuration (three runtimes, one AWS image chain, one standing instance) baked, released and logged into, with the strict state query and CI on `main` passing | [clarified 2026-12-11](#001-the-reference-configuration-starts-again-from-basics-with-okta-untouched-and-its-history-kept) | 002 (FR-000) | `feature/001-reset-reference-configuration` |  |  | never |

## Working on a specification

`/speckit-specify`, then `/speckit-clarify` to settle open points,
`/speckit-plan`, `/speckit-tasks`, `/speckit-implement`, then
`/speckit-converge`. One feature branch per specification,
`feature/<name>` from `develop`; a real run is made from `develop`
after the merge (the constitution, Development Workflow).

## Where each spec stands

### [002 Everything in the AWS account and the Google Cloud project is listed and classified before anything is torn down](002-account-inventory/spec.md)

- in progress (95 of 109 tasks) 2026-12-14
  - drafted 2026-12-11: the operator's words: "an inventory of both accounts", after answering "C" to 001's first clarify question the same day (an inventory of both accounts before the reset)
  - its two open questions answered the same day ("Q1: A, Q2: B"): every kind of resource in every region (FR-002); no part of the inventory committed, all of it kept in `_private/` (FR-008)
  - `/speckit-clarify` the same day, five questions answered "A, C, A, A, C": nothing switched on to read with, a kind only such a service could list is named unread (FR-001, FR-004); public records carry only the counts of this configuration's classes, "shared, kept", unread, unclassified and differences (FR-012); the command is this repository's own script, run on the operator's machine, never in CI, its check the acceptance (FR-007, FR-013); urgent findings as "urgent: N" with details in `_private/`, failing the check until the operator decides (FR-010); "shared, kept" from the configuration's declarations plus the operator's list in `_private/` (FR-014)
  - a second `/speckit-clarify` the same day, five questions answered "A, A, C, A, A" (the third first answered "A", changed to "C"): "every kind" is every read-only listing call that needs no input, in every region (FR-002, SC-001); a re-take becomes the classified inventory only on the operator's acceptance, the old one kept (FR-015); a fifth class, "this configuration's foundation, kept", for what is recorded and needed to run, kept by 001's reset and counted in public (FR-016, FR-005, FR-012); the records are `meta-state/` and the OpenTofu state files it names (FR-006); no take starts while this repository's CI runs, and a run during the sweep marks it unsettled (FR-017)
  - a third `/speckit-clarify` the same day, four questions answered "A, A, A, A", then stopped with nothing critical left: a call the cloud answers "nothing can exist here" is answered and empty, not unread (FR-002, FR-004); a call that bills is not made, but named unread as "would bill" (FR-002); a call refused by an expired sign-in is retried once a session is back, and a take with no session after the wait stops unsettled (FR-018); only changes bearing on a resource's class or cost are differences (FR-007)
  - clarified 2026-12-11, three clarify runs in all (`c76dde9`)
  - planned 2026-12-11 on `feature/002-inventory` ([plan](002-account-inventory/plan.md), written by Fable): one script of this repository's own, `scripts/inventory`, deriving its listing calls by rule (2,692 AWS operations in 383 services, and Google's list methods); ten decisions D1-D10 await the operator before `/speckit-tasks`; two constitution deviations carried as justified (D9)
  - the operator's answers to D1-D10 the same day: A, A, A, A, B, A, B, A, B, A (D5 a read-only sign-in already held, else the runtime's profile; D7 a copy of the hand-written files outside every repository; D9 the constitution amended before the tasks); FR-002, FR-006, FR-008, FR-015 and the Cost edge case gained the decisions' sentences
  - the plan brought in line with D5, D7 and D9 the same day: the decisions file's `settings` (`aws_profile`, `copy_to`), the outside copy of the hand-written files, the constitution check read under 1.0.1 and the two deviations out of Complexity Tracking
  - the constitution amended to 1.0.1 for D9 on `develop` (`42207e1`), before the tasks
  - planned 2026-12-11 (`5a3c9f7`)
  - tasks ready 2026-12-11: 88 tasks ([tasks](002-account-inventory/tasks.md), written by Fable): Setup T001-T007, Foundational T008-T024, US1 T025-T049, US2 T050-T059, US3 T060-T066, Polish T067-T088 (the operator's walk T075-T084); readings A-Q taken where the design files left a gap
  - `/speckit-analyze` the same day, read independently and checked by a
    refuter: 24 findings stood (none critical, two high); the operator's
    eight answers "A, A, A, A, A, A, A, A" (C1a, C1b/F3, C2, C3, B1, C4,
    D2, F2) written into the plan, the spec, the design files and the
    tasks with the sixteen plain fixes; one task added, T089 (the
    would-bill list derived from the public price lists): 89 tasks
  - two gaps the application found, fixed the same day on the operator's
    word: the spec's examples of "shared, kept" no longer name the CI
    roles (foundation under D4 and C1b) but the identity pool CI signs
    in through; an unread state file is decided by `resource:` like
    C1a's two reasons (FR-006, T011, T031, T050, T055)
  - built before 001, which waits for it (001's FR-000)
  - tasks ready 2026-12-11, 89 tasks
  - implemented 2026-12-12 on `feature/002-inventory`, on synthetic data
    alone (no cloud account called): Phase 1 committed (`a75ff96`),
    Phases 2 to 6 not yet committed; `just scripts/test` 660 passed, 0
    skipped, at T066 ([tasks](002-account-inventory/tasks.md))
  - its first `/speckit-converge` run, 2026-12-12 (T071, by an
    independent reader and a refuter): appended T090 to T101, all done
    the same day; the gate run again (T070's second run: 676 passed, 0
    skipped, `full-test` and `just test` at the root passed); not
    converged: the run appended tasks
  - in progress (85 of 101 tasks) 2026-12-12, then committed the same day
    (`30724f1`, T073); the branch pushed 2026-12-13
  - in progress (86 of 101 tasks) 2026-12-12; moved to the main checkout
    2026-12-13 for the walk (T074); box 1's records read as the
    branch's, newer than `main`'s, on the operator's word (reading AH)
  - in progress (87 of 101 tasks) 2026-12-13; the walk's first take
    ended in a fault (an AWS region reading refused); T102 (the regions
    read by the other reading, or unread) and T103 (a fault line) added
    and done 2026-12-14 on the operator's word, "apply both"
  - in progress (89 of 103 tasks) 2026-12-14; the second take settled,
    its classification slow; T104 (the keys looked up, not copied) added
    and done the same day on the operator's word, "fix the classify
    slowdown"
  - in progress (90 of 104 tasks) 2026-12-14; the proof failed on
    CloudTrail's events not marked read-only, one call among them
    (`iot:DescribeEndpoint`) creating an endpoint on its first call;
    T105 (left out of the catalogue) added and done the same day on the
    operator's word, "exclude DescribeEndpoint"
  - in progress (91 of 105 tasks) 2026-12-14; T106 (the proof passes a
    reading CloudTrail labels otherwise only by a reviewed table) added
    and done on the operator's word, "proof option A"; T107 (the table's
    lines, from the re-run proof) added
  - in progress (92 of 107 tasks) 2026-12-14; a new take made with the
    corrected catalogue; T107's 20 lines accepted by the operator
    ("accept the table"), and the proof passed on that take
  - in progress (93 of 107 tasks) 2026-12-14; the same-twice test gave
    differences, all of them not this configuration's; T108 (six answers
    that follow other resources made views) added and done on the
    operator's word, "add the six views"; the test is owed again
  - in progress (95 of 109 tasks) 2026-12-14; the same-twice test again
    gave differences, all not this configuration's: machines started by
    other work, and swaps of items keyed by a digest of the whole item;
    54 kinds were so keyed; T109 (53 overrides lines: an identity of its
    own or its answer kind, two left as they are) added and done on the
    operator's word, "accept the T109 table"; the test is owed again

### [001 The reference configuration starts again from basics, with Okta untouched and its history kept](001-reset-reference-configuration/spec.md)

- clarified 2026-12-11
  - drafted 2026-12-06, its two questions answered the same day (Okta carried over unchanged; the basics: three runtimes, one AWS image chain proven by an ephemeral instance, one small standing instance, no storage, nothing on Google Cloud); committed `40e260f` and merged to `develop` that day
  - the operator's note of 2026-12-10 (`c1ca8d3`): check the existing resources before proceeding, since the teardown could reach resources outside this system's scope
  - `/speckit-clarify` 2026-12-11 answered five more questions (`68363b5`): an inventory and classification of everything in both accounts comes first, as a specification of this repository's own, not yet drafted (FR-000); the records start again; no starter; the newest release taken when the reset starts; the standing instance's power state the operator's after the proof
  - not yet converged: `/speckit-converge` has never been run on it
  - 2026-12-11: its FR-000 names 002 as the inventory it waits for
  - 2026-12-11: its FR-000 limits the teardown to the list 002 derives (002's FR-009), leaving 002's "this configuration's foundation, kept" and "shared, kept" alone, after 002's clarify runs added the foundation class
