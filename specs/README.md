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
| 1 | [002 Everything in the AWS account and the Google Cloud project is listed and classified before anything is torn down](002-account-inventory/spec.md) | ✅ | operators; a plugin author and whoever releases the system (and, protected by it, the other work in the shared AWS account) | every resource in both places, in every region, listed and placed in one of five classes with its evidence, taken by one command of this repository's own that changes nothing and can be re-taken and compared, its check exiting 0 (nothing unread, unclassified, different or urgent), with the strict state query passing before and after | [complete 2026-12-17](#002-everything-in-the-aws-account-and-the-google-cloud-project-is-listed-and-classified-before-anything-is-torn-down) | nothing | `feature/002-inventory` | 165 | 0.1.23.dev1 | 2026-12-17 |
| 2 | [001 The reference configuration starts again from basics, with Okta untouched and its history kept](001-reset-reference-configuration/spec.md) | ❌ | operators; an adopting team; a plugin author and whoever releases the system | the old instances, images and storages gone through their recorded paths, the identity plan proposing no change before and after, and the smallest configuration (three runtimes, one AWS image chain, one standing instance) baked, released and logged into, with the strict state query and CI on `main` passing | [in progress (12 of 80 tasks) 2026-12-19](#001-the-reference-configuration-starts-again-from-basics-with-okta-untouched-and-its-history-kept) | 002 (FR-000) | `feature/001-reset-plan` | 80 |  | never |

## Working on a specification

`/speckit-specify`, then `/speckit-clarify` to settle open points,
`/speckit-plan`, `/speckit-tasks`, `/speckit-implement`, then
`/speckit-converge`. One feature branch per specification,
`feature/<name>` from `develop`; a real run is made from `develop`
after the merge (the constitution, Development Workflow).

## Where each spec stands

### [002 Everything in the AWS account and the Google Cloud project is listed and classified before anything is torn down](002-account-inventory/spec.md)

- complete 2026-12-17, converged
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
  - in progress (96 of 110 tasks) 2026-12-14; with T109's catalogue a
    take hit a loss of this machine's network and a third was made; no
    key made from a digest moved; the proof passed on the third take;
    T110 (`bedrock:ListTrustedAccessPrograms` an offering) added and
    done on the operator's word, "T110, then retake"; the test is owed
    again
  - 2026-12-15: three takes with T110's catalogue differed only by
    other work in one region; SC-001 met on the operator's word, "SC-001
    met"
  - in progress (97 of 111 tasks) 2026-12-15; T111 (a lost network
    waited for up to 60 minutes, then the take unsettled, `network lost`)
    added and done on the operator's word, "network option A but wait for
    up to 60 minutes"
  - in progress (98 of 112 tasks) 2026-12-15; the walk's decision step
    found nearly all of Google Cloud unread: the application-default
    sign-in of the operator's local machine acts as a service account
    that reads almost nothing; T112 (Google Cloud read with the
    operator's own access token, `GOOGLE_OAUTH_ACCESS_TOKEN`) added and
    done on the operator's word, "read Google as me"
  - in progress (100 of 114 tasks) 2026-12-15; the first take that read
    Google Cloud showed two faults: every call of a service that is not
    enabled was filed unread, because Google names the project by its
    id where the script knew its number alone (T113), and five calls,
    the workload identity pools among them, were sent with the location
    wildcard to APIs that have only the location `global` (T114); both
    added and done on the operator's word, "fix both Google faults,
    then retake"
  - 2026-12-16: at the walk's decision step the operator found the
    process "too labor intensive and repetitive" and stopped the walk;
    an amendment is proposed in the spec, not adopted, on the operator's
    word, "narrow 002 to resources": only resources ask for a decision,
    and unread calls and other work's findings are reported
  - the same day the operator asked that a take's regions can be
    restricted (every region when nothing is said, else only the
    regions listed); added to the same proposal, not adopted
  - the same day the operator said that nothing may be deleted, or
    listed for deletion, that this system did not make ("We only
    control what we create"); added to the proposal (FR-009, SC-007)
  - the amendment adopted 2026-12-16, on the operator's word, "adopt
    the amendment and build it", after four questions asked one at a
    time: things only a record names are listed and need no entry; a
    second amendment, cutting a take to the calls that ask, is to be
    proposed and not built; the regions are a setting of the
    operator's private decisions file, in force until removed; a list
    that leaves out a declared region stops the take before it
    starts, naming the region. Its tasks, T115 to T128, were added
    ([tasks](002-account-inventory/tasks.md), 128)
  - in progress (114 of 128 tasks) 2026-12-16; T115 to T128 done the
    same day: an unread call asks only when a reviewed, committed
    table of 29 calls names it, the rest is reported; urgent findings
    count only on this configuration's, shared or unclassified
    resources; the two counted decision forms are retired; a take's
    regions can be restricted; an approval for teardown is refused
    unless something shows this configuration made the resource;
    what the bootstrap root makes is foundation; a security group
    rule belongs to its group. On the latest take, classified again
    with no call: recorded 70, foundation 16, unrecorded 42, shared
    21, unread 0, unclassified 13, differences `-`. No take was made
    with the amended script. The second amendment is proposed in the
    spec, not adopted. The rest of the operator's walk (T075 to
    T084), the merge and what follows it (T085 to T088) remain
  - in progress (118 of 132 tasks) 2026-12-16; T129 to T132
    added and done the same day, on the operator's correction of the
    regions' setting ("The settings: element should have a type (gcp,
    aws, azure, etc...) and an account configuraton including whatever
    identifiers are needed for that cloud under that, and then a
    "regions:" field under accounts"; of three forms shown, "Type,
    then accounts"): the one flat list over both clouds is retired;
    the settings name each account under the type of its cloud, by
    the identifier that cloud needs, each with its own list of
    regions; an entry for an account the inventory does not read is
    refused before any call, by its line; an account with no list is
    read whole. The seven counts are unchanged, and no take was made
    ([tasks](002-account-inventory/tasks.md), 132)
  - in progress (122 of 136 tasks) 2026-12-16; T133 to T136
    added and done the same day, on the operator's word ("aws_profile:
    should become a "profile" element under a given account"): the
    AWS sign-in of decision D5 is named on its account's entry in the
    settings, as `profile`, and the flat `settings.aws_profile` is
    retired. The seven counts are unchanged, and no take was made
    ([tasks](002-account-inventory/tasks.md), 136)
  - 2026-12-16, in the walk, on the operator's word ("retake"): the
    first take made with the amended script, a restricted one
    (`regions: restricted`); settled in 12 minutes 24 seconds, with
    no pause for a session or the network: recorded 76, foundation
    16, unrecorded 42, shared 34, unread 0, unclassified 13,
    differences `-`. Recorded and shared rose because a security
    group rule now belongs to its group (T122). The operator's
    decisions on what still asks, the acceptance and the rest of the
    walk remain
  - in progress (124 of 137 tasks) 2026-12-16; in the walk, on the
    operator's word ("retake"): a second restricted take, settled in
    12 minutes 10 seconds: recorded 76, foundation 16, unrecorded 55,
    shared 34, unread 0, unclassified 0 (the operator's decisions
    since the first take had placed what was unclassified). The two
    takes differed only by what other work changed in the shared
    account between them. On the operator's word ("record the
    same-twice test as changes by other work") T137 was added and
    done: SC-001 and the quickstart say the same-twice test is met
    when every difference is shown to be such a change. T079 done by
    that rule, as on the three takes of 2026-12-15
    ([tasks](002-account-inventory/tasks.md), 137)
  - in progress (133 of 137 tasks) 2026-12-16; the operator accepted
    the inventory, taken with its regions restricted, its check
    passed (recorded 76, foundation 16, unrecorded 55, shared 34,
    unread 0, unclassified 0, differences 0) and the list for
    specification 001 was written; then the re-take, restricted the
    same way, was accepted and checked, with the same seven counts.
    The walk is done, and its records T075 to T084 written on the
    operator's word ("record the walk"). The read-only proof, passed
    on 2026-12-14, was run again on the accepted inventory ("run the
    proof") and passed. Left: the merge and the closing records
    (T085 to T088)
  - merged 2026-12-16 (`4335008`), the branch kept, pushed with
    `develop`; the workflow's run on it passed, and so did
    the check run from `develop` (T086)
  - converge run of 2026-12-16 over the merged code, by an independent
    reader and a refuter: appended T138 to T148, two of them CRITICAL
    (a part that stays on the teardown list after its parent leaves
    it; a record's bare name that can claim another project's
    resource). None of the cases that the accepted inventory's files
    can show stands in it; three of the tasks waited for an answer
    of the operator ([tasks](002-account-inventory/tasks.md), 148)
  - 2026-12-17, on the operator's word ("use the defaults and do T138
    to T147"): T138 to T147 done on `feature/002-converge-fixes`, with
    no cloud call, and the gate passed (887 tests); 146 of 148
    tasks. Left: T148 (the commit and merge, a new take and its
    acceptance, each on the operator's word) and the closing record
    (T088). Until that take is accepted, specification 001 uses no
    list written before it
  - the fixes merged 2026-12-17 (`8a84822`), their branch
    `feature/002-converge-fixes` kept, both pushed; the workflow's
    run on `develop` passed
  - complete 2026-12-17: a new take, its regions restricted, made,
    accepted and checked with the merged script (T148): recorded 76,
    foundation 16, unrecorded 55, shared 35, unread 0, unclassified
    0, differences 0; the read-only proof passed on it, and the list
    for specification 001 was written from it. All 148 tasks were
    done
  - converge run of 2026-12-17 over that code, on the operator's
    word ("converge 002 again"), by an independent reader and a
    refuter: appended T149 to T157, four of them CRITICAL (an
    approval that outlives its deletion, or the operator's own entry
    on the shared list; a part of several resources; a bucket named
    as a storage's key). None stands in the accepted inventory. With
    tasks open again the specification is merged, not complete
    ([tasks](002-account-inventory/tasks.md), 157)
  - 2026-12-17, on the operator's word ("use the defaults and do T149
    to T157"): T149 to T156 done on `feature/002-converge-fixes-2`,
    with no cloud call, reviewed by an independent agent, and the
    gate passed (940 tests); 156 of 157 tasks. The new code gives
    the accepted inventory, taken with its regions restricted, the
    same classes and the same list, so no new take is made
  - complete 2026-12-17: the fixes merged (`6cb5dc5`), their branch
    `feature/002-converge-fixes-2` kept, both pushed; the workflow's
    run on `develop` passed, and so did the check run from `develop`
    (T157). All 157 tasks were done
  - one more converge run of 2026-12-17, over that code, on the
    operator's word ("converge again"), by an independent reader and
    a refuter: appended T158 to T163, one of them CRITICAL by
    definition and very unlikely (a Google Cloud name that looks like
    one of AWS's ids). None puts anything on the accepted
    inventory's list that should not be there. With tasks open again
    the specification is merged, not complete
    ([tasks](002-account-inventory/tasks.md), 163)
  - 2026-12-17, on the operator's word ("use the defaults and do T158
    to T163"): T158 to T162 done on `feature/002-converge-fixes-3`,
    with the default answers of T160 and T161 and no cloud call,
    checked by tests written from the documents alone, a random
    world, a review with refuters and planted faults, and the gate
    passed (1003 tests); 162 of 163 tasks. The new code gives the
    accepted inventory the same classes and the same list, so no new
    take is made
  - complete 2026-12-17: the fixes merged (`8ed32eb`), their branch
    `feature/002-converge-fixes-3` kept, both pushed; the workflow's
    run on `develop` passed, and so did the check run from `develop`
    (T163). All 163 tasks were done
  - converge run of 2026-12-17 over that code, on the operator's word
    ("converge and ignore wording and very unlikely cases"), by an
    independent reader and a refuter: one of two findings stood,
    lowered to LOW (a terminated AWS instance that carried the mark
    asks a needless question at a re-take within the hour); appended
    T164 and the gate T165. Nothing in it touches the accepted
    inventory's list. With tasks open again the specification is
    merged, not complete
    ([tasks](002-account-inventory/tasks.md), 165)
  - 2026-12-17, on the operator's word ("do T164 and T165"): T164
    done on `feature/002-converge-fixes-4`, with no cloud call, and
    the gate passed (1007 tests); 164 of 165 tasks. The new code
    gives the accepted inventory the same classes and the same list,
    so no new take is made
  - complete 2026-12-17: the fix merged (`0c52344`), its branch
    `feature/002-converge-fixes-4` kept, both pushed; the workflow's
    run on `develop` passed, and so did the check run from `develop`
    (T165). All 165 tasks were done
  - converge run of 2026-12-17 over that code, on the operator's word
    ("converge again with the same filter"), by an independent
    reader: nothing passed the filter, nothing was appended:
    **converged**

### [001 The reference configuration starts again from basics, with Okta untouched and its history kept](001-reset-reference-configuration/spec.md)

- in progress (12 of 80 tasks) 2026-12-19
  - drafted 2026-12-06, its two questions answered the same day (Okta carried over unchanged; the basics: three runtimes, one AWS image chain proven by an ephemeral instance, one small standing instance, no storage, nothing on Google Cloud); committed `40e260f` and merged to `develop` that day
  - the operator's note of 2026-12-10 (`c1ca8d3`): check the existing resources before proceeding, since the teardown could reach resources outside this system's scope
  - `/speckit-clarify` 2026-12-11 answered five more questions (`68363b5`): an inventory and classification of everything in both accounts comes first, as a specification of this repository's own, not yet drafted (FR-000); the records start again; no starter; the newest release taken when the reset starts; the standing instance's power state the operator's after the proof
  - not yet converged: `/speckit-converge` has never been run on it
  - 2026-12-11: its FR-000 names 002 as the inventory it waits for
  - 2026-12-11: its FR-000 limits the teardown to the list 002 derives (002's FR-009), leaving 002's "this configuration's foundation, kept" and "shared, kept" alone, after 002's clarify runs added the foundation class
  - clarified 2026-12-11 (the state before the plan)
  - planned 2026-12-17 on `feature/001-reset-plan` (the specification's own branch name is 41 characters, over this repository's limit of 38), by `/speckit-plan 001` after 002 was complete and converged: the walk of the release's recipes (`0.1.23.dev1`) from the inventory's list to the proof on `main`, Okta carried byte for byte with `apply_identity` off, and one named exception to Principle IV for the records no command empties ([plan](001-reset-reference-configuration/plan.md), [research](001-reset-reference-configuration/research.md), [quickstart](001-reset-reference-configuration/quickstart.md)); twelve decisions, D1 to D12, wait for the operator before the tasks
  - the plan found the tree declares 10 image series, not 11 (the records name 11: one build kept under the old name `basic-rhel-8`); D11 proposes the wording
  - 2026-12-18: the operator answered D1 to D12 one at a time, every one with its default; D11's wording made in the specification (ten series, "from 10 to 2")
  - planned 2026-12-17 (the state before the tasks)
  - tasks ready 2026-12-18: 69 tasks ([tasks](001-reset-reference-configuration/tasks.md)): Setup T001-T006 (four behaviours confirmed from the release's code, the plan merged), Foundational T007-T012 (the fresh take, the list, the strict query, the identity plans, the tag), US1 T013-T034 (machines, images, the teardown's branch, storages, the emptiness checks), US2 T035-T037 and T062, US3 T038-T063 (the rewrite with the records' exception, bake, prove, release, the standing machine, `main`), US4 T048-T049 and T064-T066, done T067-T069; every real run the operator's
  - `/speckit-analyze 001` 2026-12-18, an independent reader and my own checks: 28 findings (4 critical, 9 high, 15 medium or low), chiefly that the teardown's declarations must come before the machines (DAILY_DRIVER §4.1) and that a run's own commit leaves the emission part written
  - the remedies applied 2026-12-18 on the operator's word "apply all remedies with the defaults", A1 (four branches) and A2 (one take before, one after) at their defaults: the specification amended (Feature Branch, the AWS edge case, FR-006, FR-012, FR-013, SC-006), the plan, research, data model, contracts and quickstart brought to the new order, and the tasks rewritten from 69 to 80 ([tasks](001-reset-reference-configuration/tasks.md)): Setup T001-T006 (seven behaviours confirmed from the release's code), Foundational T007-T012, US1 T013-T038 (the teardown's branch first, then machines, images, storages, each ending with `just record`, `just config-drift` and the strict query; the emptiness checks), US2 T039-T041 and T071, US3 T042-T074 (the rewrite with the records' exception, bake, prove, release with dry forms, the standing machine, a dry dispatch of CI, `main`), US4 T052-T053 and T075-T077, done T078-T080; nothing committed
  - tasks ready 2026-12-18 (the state before the walk began)
  - T001-T005 done 2026-12-18 and 2026-12-19, read only ([tasks](001-reset-reference-configuration/tasks.md), Records): the starting point confirmed, `develop` the default branch; the identity plan's box made exact (the system's own `materialize` into a fresh copy); the empty records' text, the basics' exact declarations (three corrections to the design), and seven behaviours of the release confirmed by two independent readers; one of them (T005 g) showed that a dry first launch between the bake and the release would block the release, and the operator answered E1 on 2026-12-19: no dry run there
  - T006 done 2026-12-19: the acceptance tests passed and the plan and tasks were squash-merged into `develop` on the operator's word, `feature/001-reset-plan` kept
  - in progress (6 of 80 tasks) 2026-12-19 (the state before the foundation's tasks)
  - T007-T012 done 2026-12-19, the operator's runs from `develop` ([tasks](001-reset-reference-configuration/tasks.md), Records): the pinned release exported after `.envrc` (whose `CSIS` names a development venv); a fresh take accepted, its differences all other people's resources; the list of things the reset would delete unchanged at 118 rows, every kind in the data model; the strict query with no drift; both identity plans with no change; the annotated tag `001-reset-before` on `1c16a15`, pushed
