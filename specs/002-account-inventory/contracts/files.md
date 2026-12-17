# Contract: the files under `_private/account-inventory/`

**Specification**: [../spec.md](../spec.md) | **Plan**:
[../plan.md](../plan.md) | **Data model**:
[../data-model.md](../data-model.md) | **Command**: [cli.md](cli.md)

This directory is the store: the only place the script writes
(FR-008). `_private` is ignored by line 25 of
[.gitignore](../../../.gitignore), and the release's public-safe gate
refuses any path that holds it. Nothing here is ever committed, and no
line of it is copied into a public record; only the seven counts of
[cli.md](cli.md) are.

Every identifier on this page is a placeholder.

## Layout

```text
_private/account-inventory/
├── README.txt               what this directory is; written once by the script
├── key                      random; keys the digests of sensitive values
├── decisions.yaml           the operator's decisions      (written by the operator)
├── shared.yaml              the operator's shared things  (written by the operator)
├── takes/
│   └── <take-id>/           one directory for each take, named by its start
│       ├── take.json            start, end, state, versions, regions, limits
│       ├── requests.jsonl       one line for each HTTP request sent to either cloud
│       ├── calls.jsonl          one line for each listing call in each region
│       ├── empty-answers.jsonl  the calls answered "nothing can exist here", with the cloud's reason
│       ├── unread.jsonl         what was left unread, with the reason
│       ├── resources.jsonl      one line for each resource
│       ├── settings.jsonl       the answers that are settings, whole
│       ├── records.json         what meta-state and each state file name
│       ├── declarations.json    what the declarations name and do not create
│       ├── classes-<n>.jsonl    the classification, one file for each run of the rules
│       ├── to-decide.yaml       what awaits the operator, ready to copy
│       ├── comparison.json      beside the classified inventory
│       ├── comparison-against-<take-id>.json   beside another take
│       ├── urgent.json          the urgent findings, with details
│       ├── findings.json        recorded and not found; record only; stale entries; the unread things that ask for nothing, counted by reason
│       └── proof.json           the read-only proof
├── classified/
│   ├── current              one line: the take-id of the classified inventory
│   ├── history.jsonl        one line for each acceptance
│   └── <take-id>/           frozen at acceptance
│       ├── classes.jsonl
│       ├── decisions.yaml
│       └── shared.yaml
└── teardown/
    └── teardown-<take-id>.json   specification 001's list (FR-009)
```

`<take-id>` is the take's start in UTC, `YYYYMMDDTHHMMSSZ`. No file's
name holds anything found in an account.

## Who writes what

| File | Written by | Rewritten |
| --- | --- | --- |
| `decisions.yaml`, `shared.yaml` | the operator, by hand | by the operator, at will |
| everything under `takes/<take-id>/` but the next three | `take` | never, once the take has ended |
| `classes-<n>.jsonl`, `to-decide.yaml`, `urgent.json`, `comparison*.json`, `findings.json` | `take`, `classify`, `compare` | `classes-<n>` never (a new `n`); the others are the latest view of them |
| `urgent.json`, once more | `accept` | judged beside the classes it has just frozen (T145) |
| `proof.json` | `proof` | by a later `proof` of the same take |
| `classified/<take-id>/`, `history.jsonl` | `accept` | never; `history.jsonl` only grows |
| `classified/current` | `accept` | replaced whole, after the new directory is complete |
| `teardown/…` | `teardown-list` | by a later run for the same take |

The script removes nothing. A classified inventory that was replaced
stays in `classified/` beside the new one (FR-015).

Files are readable by their owner alone.

## A hazard

`just mirror-clean` is the release's recipe and runs `rm -rf
_private`. It removes this directory with the system's mirror. A take
can be made again; `decisions.yaml` and `shared.yaml` cannot. Do not
run `just mirror-clean` between the first decision and the end of
specification 001 (plan, Principle X).

**The outside copy (decision D7).** `decisions.yaml`, `shared.yaml`
and the name of the classified inventory `classified/current` points
to are copied to `<copy_to>/<YYYY-MM-DDTHH-MM-SS>/` whenever they
changed since the last copy (research R10). Earlier copies are kept.
`<copy_to>` is absolute and outside every git working tree. After a
`mirror-clean`, copy the latest one back into
`_private/account-inventory/` by hand, then re-take; the script never
restores by itself.

## `decisions.yaml`

Written by the operator. The script reads it, checks it, and never
changes it. `to-decide.yaml` in each take holds ready-made entries to
copy from, each with its `ref`, the facts and the rules' proposal.

```yaml
version: 1

# Settings (decisions D5 and D7; the accounts and their regions,
# FR-002 as amended on 2026-12-16). Each optional.
settings:
  copy_to: "/absolute/path/outside/every/repository"     # D7; absent: no outside copy, said each run
  # One key for each type of cloud the inventory reads, `aws` and
  # `gcp`. Under it, `accounts`: one entry for each account, named by
  # the identifier that cloud needs, with its own `regions` and, for
  # AWS, its own `profile`.
  aws:
    accounts:
      - account_id: "<the AWS account's id, twelve digits>"
        profile: "<a read-only profile you already have>"   # D5; absent: the runtime's profile
        regions: ["us-east-2", "us-east-1"]   # absent: every region of this account is read
  gcp:
    accounts:
      - project_id: "<the Google Cloud project's id>"
        regions: ["us-east1"]                 # absent: every region of this project is read

# Would-bill reads the operator allows (FR-002, research R2 and R6).
allow:
  - ref: a-0001
    call: state-files              # the S3 reads FR-006 needs
    why: "<why>"
    on: 2026-12-12
  - ref: a-0002
    call: "aws:s3:ListBuckets"     # a listing call on the would-bill list
    why: "<why>"
    on: 2026-12-12

# Calls and resources left unread, decided (FR-004). Only what asks
# needs an entry: `to-decide.yaml` lists it.
unread:
  - ref: u-0001
    call: "aws:<service>:<Operation>"
    reason: access-refused         # the reason the take gave, exactly
    regions: all                   # or a list of regions
    decision: accept               # the one word allowed here
    why: "<why>"
    on: 2026-12-12
  # Decision C1a: a resource a record names, or a state file not read,
  # by resource, one to a line; only for the reasons record-only,
  # recorded-not-found and state-file-unread. Copy `resource` from
  # `to-decide.yaml`.
  - ref: u-0002
    resource: "<the value the record gives>"   # no resource key: no call found it
    reason: recorded-not-found
    decision: accept
    why: "<why>"
    on: 2026-12-12
  - ref: u-0003
    resource: "<resource key>"
    reason: state-file-unread      # or: record-only
    decision: accept
    why: "<why>"
    on: 2026-12-12

# Resources placed by the operator (FR-005).
place:
  - ref: p-0001
    resource: "<resource key>"
    class: "this configuration's, unrecorded"
    teardown: approved             # or: not approved   (FR-009); approved
                                   # is refused unless something shows
                                   # this configuration made the resource
    why: "<why>"
    on: 2026-12-12
  - ref: p-0002
    resource: "<resource key>"
    class: "not this configuration's"
    why: "<why>"
    on: 2026-12-12

# Changed resources confirmed (FR-015).
confirm:
  - ref: c-0001
    take: "<take-id>"
    resource: "<resource key>"
    why: "<why>"
    on: 2026-12-12

# Urgent findings decided (FR-010).
urgent:
  - ref: g-0001
    resource: "<resource key>"
    rule: open-to-the-world        # or: billing-no-owner
    decision: noted                # the one word allowed here
    why: "<why>"
    on: 2026-12-12
```

**Rules**

- `version`, and every entry's `ref`, `why` and `on`, are required. A
  `ref` is unique in the file. `settings` has no `ref`.
- What YAML cannot read is refused by its line (exit 9,
  `decisions.yaml does not read: line N`; `shared.yaml` the same): a
  date that does not exist, a tag whose value does not fit it, a byte
  that is not UTF-8, a character YAML does not allow (T146).
- `settings.copy_to`, when present, is an absolute path outside every
  git working tree, or the file is refused (exit 9).
- `settings.aws` and `settings.gcp`, each optional, hold the accounts
  of one type of cloud (the operator, 2026-12-16: "The settings:
  element should have a type (gcp, aws, azure, etc...) and an account
  configuraton including whatever identifiers are needed for that
  cloud under that, and then a "regions:" field under accounts"). A
  type has one key, `accounts`, a list of at least one entry. An
  entry names its account by the identifier its cloud needs:
  `account_id` for AWS, twelve digits, read as written whether quoted
  or not; `project_id` for Google Cloud, the project's id. These are
  the keys `cfg/runtime-builders.yml` uses. An account is written
  once in its type. The inventory reads AWS and Google Cloud alone:
  any other type (`azure`, say) is a key the file does not have, and
  is refused like any other (exit 9).
- An AWS entry's `profile`, when present, names a profile in the
  operator's AWS configuration, the read-only sign-in of decision D5;
  a take signs in to that account under it, and is refused (exit 7)
  when the session under it is not the declared account. Absent, the
  profile the runtime declares is used. It was first one flat key,
  `settings.aws_profile`; the operator, 2026-12-16: "aws_profile:
  should become a "profile" element under a given account". The flat
  key is retired and does not read. A Google Cloud entry has no
  `profile`: its sign-in is the environment's ([cli.md](cli.md),
  "Which sign-in").
- An entry's `regions`, when present, is a list of region names, each
  written once, at least one; anything else is refused (exit 9). It
  restricts every take of that account until it is removed (FR-002 as
  amended on 2026-12-16; the operator's decision: "In a settings
  file, until removed"). An entry with no `regions`, and an account
  with no entry, are read whole. There is no list over both clouds:
  the flat `settings.regions` this file first had was retired the day
  it was written, and does not read. What a take does with the lists
  is in [cli.md](cli.md), "take".
- The settings never widen what the inventory reads. Its places are
  the account and the project the committed configuration declares
  (data model, "Place"); an entry for any other account is refused
  when a take starts (exit 9), by its line and not by its name.
- `class` is one of the five names, written exactly. A decision
  cannot place a resource in "this configuration's, recorded" or
  "this configuration's foundation, kept": those need a record
  (SC-002).
- `teardown` is required for "this configuration's, unrecorded" and
  refused for any other class.
- `teardown: approved` puts the resource on specification 001's list,
  the list of what its reset would delete. It is refused (exit 9,
  naming the entry's `ref`) unless something shows that this
  configuration made the resource: a record of this configuration says
  it made it, or it carries this configuration's own mark
  (`csis_config` with this configuration's value), or it is a part of
  a resource that is itself on the list and shown to have been made
  (FR-009 as amended on 2026-12-16; SC-007). A part of several
  resources needs every one of them on the list, whatever else shows
  that it was made; when every one is classified and one is not on
  it, the approval is refused (T151): in a sentence of its own when
  the part's mark or a record shows it was made. While one is
  unclassified, or was not seen by the take, the approval is not
  refused: the part is unclassified, and it asks at once when one was
  not seen or another is already off the list (data model, "Class").
  The system's older `csis_` tags without
  `csis_config` show nothing: another configuration's run writes them
  too. What showed it is added to the resource's evidence (`made: …`).
- `teardown: approved` is refused as well (exit 9, with the entry's
  `ref`, in a sentence of its own) for what this configuration keeps:
  its foundation (rule 1), and what its declarations name and do not
  create (rule 3), made by it or not, marked or not (the operator's
  answer of 2026-12-17 to T144; FR-009, FR-016); and for whatever an
  entry of `shared.yaml` names, with a record or without, whichever of
  the two was written first (T150).
- `teardown: not approved` is never refused, and writing either
  deletes nothing.
- An approval lasts as long as its entry (T149). To withdraw one,
  change it to `teardown: not approved`. Deleted, or pointed at
  another resource, it is withdrawn too, and the rules judge the
  resource it named again: a resource with this configuration's mark
  asks. A part of something on the list, with nothing of its own that
  asks, follows its parent instead and is still on the list: only
  `teardown: not approved`, or another class, keeps it off. Either
  takes effect with the next take that is accepted
  ([cli.md](cli.md), "`accept`"). An entry that places a resource
  anywhere but on the list may be deleted after an acceptance: the
  class is carried over, until an entry of `shared.yaml` names the
  resource (T142) or the configuration names one it called another's
  (T154).
- An `unread` entry has one of two forms (decision C1a of the
  analysis):
  - `call`, `reason` and `regions`: one call, one reason, the regions
    named. Not for `record-only`, `recorded-not-found` or
    `state-file-unread`.
  - `resource` and `reason`, in place of `call` and `regions`: one
    resource, for the reasons `record-only`, `recorded-not-found` and
    `state-file-unread` only; those three reasons are decided only in
    this form, one resource to an entry. For `recorded-not-found`,
    `resource` is the value the record gives (an ARN, an id, a name),
    as the take's unread line and `to-decide.yaml` write it: no call
    found the resource, so it has no key. For `state-file-unread`,
    `resource` is the key the state file has when it is read (its
    object's ARN, from `state-locations.yaml` or the bootstrap
    `backend` block); accepting it accepts that nothing that state
    file would have recorded counts as recorded, and a later take that
    reads it makes the decision stale.

  Each has `decision: accept`. An entry is needed only for what asks
  (FR-004 as amended on 2026-12-16): a call of the committed table
  `data/asking-calls.yaml` left unread, a state file not read, a
  recorded resource its call did not find. An entry about a thing
  that asks for nothing (any other call; a `record-only` resource)
  still reads and covers its line; it is not stale and it is not
  needed.
- **Retired on 2026-12-16** and no longer read (exit 9): the `unread`
  form with `take`, `all_with_reason` and `count` (decision B1 of the
  analysis), and the `confirm` form with `all_of_class` and `count`
  (decision D6 at planning). What they accepted asks for nothing any
  more: an unread call outside the table is reported, and a changed
  resource that was and stays "not this configuration's" needs no
  confirmation (FR-015).
- A `confirm` entry names one take and one resource. A changed
  resource that a `place` entry approves for teardown waits for one
  (T155); a changed one that a `place` entry puts anywhere else does
  not, and a `confirm` of it is stale. An approval that is refused is
  refused first, changed or not. An unchanged resource waits for one
  as well when the rules would newly put it on the list, because what
  kept it off is gone, or when nothing it is a part of was seen any
  more (T151, T160; data model, "Classified inventory"). To keep such
  a resource off the list, write a `place` entry for it in place of
  the `confirm`.
- An entry that names a call, a resource or a take the latest take
  does not hold has no effect and is counted as stale.
- Two entries about the same thing are a refusal (exit 9).
- The script never records a decision by itself. Deciding is the
  operator writing a line.

## `shared.yaml`

The shared resources the configuration does not name (FR-014),
written by the operator.

```yaml
version: 1
shared:
  - ref: s-0001
    match:
      id: "<identifier or ARN>"    # exact
    why: "<whose it is, and how the operator knows>"
    on: 2026-12-12
  - ref: s-0002
    match:
      kind: "<kind>"               # exact
      name: "<name>"               # exact
    why: "<why>"
    on: 2026-12-12
```

**Rules**

- A match is exact: an identifier, or a kind and a name. There are no
  patterns; the script guesses at nothing (FR-014).
- `id` is the resource's identifier as the take holds it, or one of
  its other whole forms (T153):
  - for what EC2 and EFS make, its id (`sg-…`, `vol-…`, `fs-…`) or
    the ARN that ends in it, in the resource's own account and
    region, whichever of the two the take holds;
  - a bucket's name, or its ARN;
  - a Google Cloud path with the project's id, with its host or
    without, whether the take holds the project's id or its number.
    One with the number matches only as the take holds it, character
    for character: write the id;
  - a Google service account's address.

  A bare name that something of another kind could bear (a role's, an
  image's, a disk's) is no identifier, also when it looks like an id
  (`data-20261201`; T158): write it with its `kind`.
- A part of a listed resource takes its class through its parent
  (research R7, rule 6); it needs no entry of its own.
- An entry that matches a resource a record names is a conflict: the
  resource is unclassified until a `place` decision settles it. That
  decision cannot approve it for teardown: to approve it, remove the
  entry here (T150).
- An entry takes effect at the next run of the rules, whenever it was
  written. A resource it matches does not keep the class the accepted
  inventory gave it: the rules judge it again, beside the entry (the
  operator's answer of 2026-12-17 to T142; FR-015). So an entry
  written after an acceptance about a recorded resource is a
  conflict too, and asks.
- Removing an entry takes effect in the same way (T160): the rules
  judge the resource again without it, as a first take would. It asks
  when it carries a mark (a `csis_config`, or `csis_` tags without
  one) or a name this configuration gives, also when it is a part;
  otherwise a part takes its parent's class, and anything else that
  nothing links to this configuration is "not this configuration's".
  When that puts it on the list of what the reset would delete (a
  part of something on it), it waits for a `confirm` first.
- An entry that matches nothing is counted as stale: `classify` and
  `accept` print the line `stale: …`. It has no effect, so read that
  line after writing one.

## `requests.jsonl`

One line for each HTTP request the take sent to either cloud (data
model, "Request"; the analysis's finding C5), written before its
answer is read: `time`, `place`, `region`, `service`, `operation` (the
AWS operation or the Google method id), `http_method`, `allow_list`
(`catalogue`, `state-files` or `session-probe` for AWS, `get` for
Google), `status` (the HTTP status code) and `page`. A line holds no
part of an answer, no header and no credential. `proof` reads it
(research R13); `proof`'s own requests, through the `audit-record`
allow-list, are written in `proof.json` in the same form.

## `take.json`

The take's own account of itself (data model, "Take"): its id, start
and end, state and reason, the commit of the tree, the digests of the
script, the pinned models, the catalogue, the overrides, the
would-bill list and the outcome table, both readings of the workflow's
runs, the regions and their status, the session pauses, how long it
took, and its limits in words: the regions that are off, the services
that are disabled, the kinds that exist only in an API's beta, the
calls on the would-bill list that were not made.

`restriction` is `null` when the take read every region. When an
account's `regions` in the settings restricted it (FR-002 as amended
on 2026-12-16) it holds `places`: for each place restricted, the
regions of that place the take read, which are that account's list; a
place that is not there was read whole. Each region the restriction left
out has `left_out: true` in `regions`, and a sentence of `limits`
says, for each restricted place, how many regions were read and how
many left out. A region left out is neither read nor unread: no line
of `calls.jsonl`, `empty-answers.jsonl` or `unread.jsonl` names it.

## `calls.jsonl`, `empty-answers.jsonl`, `unread.jsonl`

One line for each listing call in each region (data model,
"Listing-call outcome"). `empty-answers.jsonl` is FR-002's record of
empty answers: the call, the region, the reason from the closed
table, and what the cloud said. `unread.jsonl` is FR-004's list: the
call, the region, the reason, and the `ref` of the decision that
covers it, if one does; and, by `resource` in place of `call` and
`region`, each state file not read, each recorded resource its call
did not find, and each thing only a record names.

## `classes-<n>.jsonl`

One line for each resource (data model, "Classification"), then one
for each line of `unread.jsonl`, in its order: `unread`, the line's
number; `ref`, the decision that covers it, or `null`; and `asks`,
whether the line asks for the operator's decision (FR-004 as amended
on 2026-12-16). The `unread` of the seven lines counts the lines that
ask and have no decision. A file written before the amendment has no
`asks`: each of its lines asks.

## `resources.jsonl`, `settings.jsonl`

One line for each resource (data model, "Resource"). A value the
model marks sensitive is held as a keyed digest, never as itself.
`settings.jsonl` holds the answers that are settings: kept, compared,
never classified.

## `records.json`, `declarations.json`

What the records name (FR-006): from `meta-state/` by the committed
field map, and from each state file its resources' mode, type,
address and identifying attributes, and nothing else; for each state
file whether it was read, its entity tag at the start and at the end,
and how many resources of other providers were skipped.
`declarations.json` holds what the declarations name and do not
create, each with the file and field that names it, and the
foundation list.

## `to-decide.yaml`

What awaits the operator after a run of the rules, in the shape of
`decisions.yaml`, and nothing that asks for nothing (amended
2026-12-16): each unread call of the table `data/asking-calls.yaml`
without a decision; each resource unread as `recorded-not-found`, and
each state file unread as `state-file-unread`, without a decision, as
an `unread` entry by `resource:` (decision C1a); the `allow` entry for
`state-files` when a state file was left unread because reading it
would bill; each resource the rules could only propose, with the
proposal and the evidence; each changed resource to confirm, with what
changed and whether the rules or your own approval place it, unless it
was and stays "not this configuration's"; each unchanged resource held
like a changed one (data model, "Classified inventory"), with what
kept it off the teardown list until now, or what became of the thing
it is a part of; each urgent finding that asks (below). Each entry has
its `ref` filled in and its `why` empty. The operator copies an entry
into `decisions.yaml` and completes it.

A resource that has a `place` entry already and waits (a part of
several, above) is listed with a note that says so: change that entry;
a second one about the same resource is refused.

## `findings.json`

The take's findings: `recorded_not_found`, `record_only`, and, from
the latest run of the rules, `stale` (the decisions and the shared
entries that match nothing) and `reported_unread`: the unread things
that ask for nothing, counted by their reason (FR-004 as amended: "the
take names it and counts it by its reason, in `_private/`"). The
lines themselves are in `unread.jsonl`. None of these counts is one
of the seven, and none reaches a public record.

## `urgent.json`

FR-010's file: each finding's resource, rule and detail, the take it
was found in, the `ref` of its decision if it has one, and `asks`;
the rules that ran; and what they cannot see. `asks` is `false` for a
finding on a resource that is "not this configuration's" (FR-010 as
amended on 2026-12-16): it is kept here, it is not counted in
`urgent: N`, and `to-decide.yaml` offers no entry for it. A finding
on a resource that is this configuration's, "shared, kept" or not yet
classified asks. A file written before the amendment has no `asks`:
each of its findings asks. `accept` judges the findings again beside
the classes it freezes and writes this file again, so that a resource
placed since the last `classify` counts by the class it now has
(T145).

## `comparison.json`

Data model, "Comparison": added, removed, changed (with which of the
six fields, old and new), and, apart, the resources whose other
fields moved, with the names of those fields. A `record_ref` into a
file of `meta-state/` is compared without the positions it gives, so
that disposing of one build changes none of those after it (T159).

Two takes are compared over the regions both read (FR-015 as amended
on 2026-12-16). A resource, or a setting, that only one take holds is
no difference when the other take's restriction left its region out
and that take made none of the resource's calls for every region at
once. `regions_not_compared` names each such region: its `place`, its
`region`, and `left_out_by` (`newer`, `older` or `both`).

## `teardown-<take-id>.json`

FR-009's list, for specification 001, the list of what its reset
would delete: each resource "this configuration's, recorded", and
each "this configuration's, unrecorded" resource whose decision
approves it, with its key, kind, record, parent and `evidence`: the
line its class was given on, which says what shows that this
configuration made it (a record, the listed resource it is a part
of, or, after `made:`, the mark or the listed parent behind an
approval). Nothing is on the list without it (SC-007). `parent` is
one key, or a list of keys when the resource is a part of several.
`record` is `null` when a record gives only the resource's name (data
model, `record_ref`, the sense `named`): that is no record of it.

Beside `take` and `resources`, the file has `restricted`: `true` when
the accepted take was restricted, so that whoever reads the list
knows it says nothing of the regions left out (FR-013; T145). A file
written before 2026-12-17 has no `restricted`.

Making the list deletes nothing. It is read by the operator on the
operator's local machine and has no committed copy.
