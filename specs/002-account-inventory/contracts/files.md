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
│       ├── unread.jsonl         the calls left unread, with the reason
│       ├── resources.jsonl      one line for each resource
│       ├── settings.jsonl       the answers that are settings, whole
│       ├── records.json         what meta-state and each state file name
│       ├── declarations.json    what the declarations name and do not create
│       ├── classes-<n>.jsonl    the classification, one file for each run of the rules
│       ├── to-decide.yaml       what awaits the operator, ready to copy
│       ├── comparison.json      beside the classified inventory
│       ├── comparison-against-<take-id>.json   beside another take
│       ├── urgent.json          the urgent findings, with details
│       ├── findings.json        recorded and not found; record only; stale entries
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

# Settings (decisions D5 and D7). Both optional.
settings:
  aws_profile: "<a read-only profile you already have>"  # D5; absent: the runtime's profile
  copy_to: "/absolute/path/outside/every/repository"     # D7; absent: no outside copy, said each run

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

# Calls and resources left unread, decided (FR-004).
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
  # recorded-not-found and state-file-unread.
  - ref: u-0002
    resource: "<resource key>"
    reason: record-only            # or: recorded-not-found, state-file-unread
    decision: accept
    why: "<why>"
    on: 2026-12-12
  # Decision B1: every unread call of one take with one reason, with
  # the count written out; never for would-bill.
  - ref: u-0003
    take: "<take-id>"
    all_with_reason: access-refused
    count: 0                       # must equal the number the take holds
    decision: accept
    why: "<why>"
    on: 2026-12-12

# Resources placed by the operator (FR-005).
place:
  - ref: p-0001
    resource: "<resource key>"
    class: "this configuration's, unrecorded"
    teardown: approved             # or: not approved   (FR-009)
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
  # Decision D6: many at once, for other work's resources alone,
  # with the count written out.
  - ref: c-0002
    take: "<take-id>"
    all_of_class: "not this configuration's"
    count: 0                       # must equal the number the take holds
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
- `settings.aws_profile`, when present, names a profile in the
  operator's AWS configuration; a take whose session under it is not
  the declared account is refused (exit 7). `settings.copy_to`, when
  present, is an absolute path outside every git working tree, or the
  file is refused (exit 9).
- `class` is one of the five names, written exactly. A decision
  cannot place a resource in "this configuration's, recorded" or
  "this configuration's foundation, kept": those need a record
  (SC-002).
- `teardown` is required for "this configuration's, unrecorded" and
  refused for any other class.
- An `unread` entry has one of three forms (decisions C1a and B1 of
  the analysis):
  - `call`, `reason` and `regions`: one call, one reason, the regions
    named. Not for `record-only`, `recorded-not-found` or
    `state-file-unread`.
  - `resource` and `reason`, in place of `call` and `regions`: one
    resource, for the reasons `record-only`, `recorded-not-found` and `state-file-unread`
    only; those three reasons are decided only in this form, one
    resource to an entry. For `state-file-unread`, `resource` is the
    key the state file has when it is read (its object's ARN, from
    `state-locations.yaml` or the bootstrap `backend` block); accepting
    it accepts that nothing that state file would have recorded counts
    as recorded, and a later take that reads it makes the decision
    stale.
  - `take`, `all_with_reason` and `count`: every pair of call and
    region in that take left unread with that reason, accepted
    together, only when `count` equals their number. A wrong count is
    a refusal: the operator states how many outcomes the line
    accepts. Never for `would-bill`, which is decided call by call,
    nor for `record-only`, `recorded-not-found` or
    `state-file-unread`. A `call` entry with
    the same reason in the same take beside it is two entries about
    the same thing.

  Each has `decision: accept`.
- `all_of_class` is accepted only for "not this configuration's", only
  for resources whose class by the rules did not change, and only
  when `count` equals the number of such resources in that take. A
  wrong count is a refusal: the operator states how many resources
  the line confirms.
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
- A part of a listed resource takes its class through its parent
  (research R7, rule 6); it needs no entry of its own.
- An entry that matches a resource a record names is a conflict: the
  resource is unclassified until a `place` decision settles it.
- An entry that matches nothing is counted as stale.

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

## `calls.jsonl`, `empty-answers.jsonl`, `unread.jsonl`

One line for each listing call in each region (data model,
"Listing-call outcome"). `empty-answers.jsonl` is FR-002's record of
empty answers: the call, the region, the reason from the closed
table, and what the cloud said. `unread.jsonl` is FR-004's list: the
call, the region, the reason, and the `ref` of the decision that
covers it, if one does.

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
`decisions.yaml`: each unread call without a decision; each resource
unread as `record-only` or `recorded-not-found`, and each state file
unread as `state-file-unread`, without a decision, as an `unread`
entry by `resource:` (decision C1a); each resource the
rules could only propose, with the proposal and the evidence; each
changed resource to confirm, with what changed; each urgent finding.
For each reason other than `would-bill`, `record-only`,
`recorded-not-found` and `state-file-unread`, it also gives the counted line of decision B1,
with the take and the count filled in, for the operator to use in
place of the single entries.
Each entry has its `ref` filled in and its `why` empty. The operator
copies an entry into `decisions.yaml` and completes it.

## `urgent.json`

FR-010's file: each finding's resource, rule and detail, the take it
was found in, and the `ref` of its decision if it has one; the rules
that ran; and what they cannot see.

## `comparison.json`

Data model, "Comparison": added, removed, changed (with which of the
six fields, old and new), and, apart, the resources whose other
fields moved, with the names of those fields.

## `teardown-<take-id>.json`

FR-009's list, for specification 001: each resource "this
configuration's, recorded", and each "this configuration's,
unrecorded" resource whose decision approves it, with its key, kind,
record and parent. It is read by the operator on the operator's
machine and has no committed copy.
