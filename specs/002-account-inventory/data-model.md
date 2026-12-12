# Data model: the inventory of both accounts

**Specification**: [spec.md](spec.md) | **Plan**: [plan.md](plan.md) |
**Research**: [research.md](research.md) | **Date**: 2026-12-11

Everything here is kept in the store, `_private/account-inventory/`,
and nowhere else (FR-008). The files that hold each entity are in
[contracts/files.md](contracts/files.md). Identifiers in the examples
are placeholders.

## How the entities fit together

```text
Place ──< Region ──< Listing-call outcome >── Listing call (catalogue)
                              │
                              └──< Resource ──(belongs_to)──> Resource
                                       │
Take ──< outcomes, resources, records, │ declarations
  ├──< Request (one per request sent)  │
  │                                    │
  └── Classification ──< Class + Evidence (one per resource)
            ▲                  ▲
            │                  └── Decision (the operator's file)
            │                  └── Operator's shared list
            │
Classified inventory = one accepted Take + its frozen Classification
            │
Comparison = a Take set beside the Classified inventory (or another Take)
Urgent finding = a Resource + a rule, counted until decided
```

## Place

One of the two the configuration declares.

| Field | Type | Notes |
| --- | --- | --- |
| `id` | text | `aws:<account id>` or `gcp:<project id>` |
| `cloud` | `aws` or `gcp` | |
| `declared_by` | text | the `bootstrap.yaml` section and the runtime in `cfg/runtime-builders.yml` that name it |
| `number` | text, Google only | the project number, used to check `SERVICE_DISABLED` answers |
| `signed_in_as` | text | what the start-of-take probe answered; kept in the take only |

**Rules**

- A place is read only when `bootstrap.yaml` names it **and** a runtime
  declares it. The example accounts in the declarations are never
  places (the specification's assumptions).
- The take refuses to start when the signed-in identity belongs to
  another account or project than the declared one.

## Region

A region of a place, or the place's "no region" (global).

| Field | Type | Notes |
| --- | --- | --- |
| `place` | Place id | |
| `name` | text | the cloud's name for it; `global` for what belongs to no region |
| `status` | `on`, `off`, `changing` | AWS: from the account's own list (research R4). Google: always `on` |
| `status_source` | text | the call that said so, and when |
| `zones` | list of text, Google only | |

**Rules**

- `on`: every regional listing call is made there (FR-002).
- `off`: no call is sent; every outcome there is `answered-empty`,
  reason `region-not-switched-on` (FR-002). The take lists these
  regions among its limits.
- `changing`: every outcome there is `unread`, reason
  `region-changing` (FR-004).
- What belongs to no region is read once (edge case "Global and
  per-region things").

## Listing call

One entry of the committed catalogue (research R2, R3). Not account
data: the catalogue is public and committed.

| Field | Type | Notes |
| --- | --- | --- |
| `id` | text | `aws:<service>:<Operation>` or `gcp:<api>.<version>:<method id>` |
| `scope` | `global`, `regional`, `zonal`, `location` | where it is made |
| `proof` | text | AWS: the IAM actions and their access level. Google: `GET` |
| `answer_kind` | `resources`, `scoped`, `offerings`, `history`, `view`, `caller`, `tags`, `setting` | research R2; `tags` is `tag:GetResources` alone (decision C4) |
| `parameters` | map | only for `scoped`, and to withhold secrets; each with its reason |
| `send` | `yes`, `would-bill`, `not-proven`, `excluded` | `excluded` names the not-a-listing reason |
| `items_at` | text | where the list is in the answer |
| `identity` | text | which member of an item identifies it, when the rule of Resource does not find one |

**Rules**

- Derived by rule from the pinned models; the committed file must
  equal the derivation (a fast test).
- Every entry that is not `resources`, `setting` or `yes` carries a
  written reason.
- A take records the digest of the catalogue, of the overrides and of
  the would-bill list it used (FR-002).

## Listing-call outcome

What happened to one listing call in one region during one take.

| Field | Type | Notes |
| --- | --- | --- |
| `call` | Listing call id | |
| `region` | Region name | |
| `outcome` | see below | exactly one |
| `reason` | text from the closed table | required for every outcome but `answered` |
| `cloud_said` | text | the error code or status the cloud gave; never a resource's data |
| `pages`, `items` | numbers | |
| `attempts` | number | |
| `retried_after_expiry` | number | how many times it was held for a session and sent again (FR-018) |
| `started`, `ended` | times | |

| Outcome | Meaning | Counts in |
| --- | --- | --- |
| `answered` | the cloud answered; what it listed is in the take | nothing |
| `answered-empty` | the cloud said nothing of that kind can exist there; reason from the closed table ([contracts/catalogue.md](contracts/catalogue.md)) | nothing; written to the record of empty answers |
| `unread` | refused, throttled past its retries, truncated, oversized, not proven read-only, region changing, unknown | **unread** |
| `would-bill` | not sent; a kind of `unread` whose reason is "would bill" | **unread**, until the decisions file allows the call or accepts it unread |
| `retried-after-expiry` | not a final outcome: a call held while the session was away; it ends as one of the others | nothing (FR-018) |

**Rules**

- Every pair of call and region in the catalogue has exactly one
  final outcome in a settled take (SC-001: 100%).
- An answer not in the closed table is `unread` (FR-002).
- A partial answer is `unread`, never `answered` (FR-002, edge case
  "A long sweep").
- `retried-after-expiry` never becomes `unread` because of the expiry
  (FR-018).
- An `unread` outcome stops counting only by a decision in the
  decisions file (FR-004). A decision covers one call, one reason,
  and the regions it names; or, by one line that states their count,
  every unread outcome of the take with one reason (decision B1;
  never for `would-bill`, which is decided call by call). See
  Decision, below.

## Request

One HTTP request a take sent to either cloud, written as one line of
`takes/<take-id>/requests.jsonl` (the analysis's finding C5). It is
what the read-only proof reads (research R13).

| Field | Type | Notes |
| --- | --- | --- |
| `time` | time | when it was sent |
| `place` | Place id | |
| `region` | Region name | `global` for a global endpoint |
| `service` | text | the AWS service, or the Google API and version |
| `operation` | text | the AWS operation, or the Google method id |
| `http_method` | text | `GET` for every Google request |
| `allow_list` | `catalogue`, `state-files`, `session-probe`, or `get` | the list it passed: the first three for AWS (research R2), `get` for Google |
| `status` | number | the HTTP status code of the answer |
| `page` | number | 1 for the first page of an answer, then 2, 3 … |

**Rules**

- Every request either cloud's sender lets through is written, before
  its answer is read; a request the guards refuse is never sent and
  never written.
- A line holds no part of an answer, no header and no credential.
- `proof`'s own requests (the `audit-record` allow-list) are made
  after the take has ended, and are written in `proof.json` in this
  same form, not in the take's file.
- The clouds' sign-in libraries' own requests (credentials, token
  refresh) are not the script's and are not written (research R13).

## Resource

One thing a cloud listed in a place (FR-003), or one thing a record
names that no call lists.

| Field | Type | Notes |
| --- | --- | --- |
| `key` | text | `<place>/<region>/<kind>/<identifier>`; the identity for comparing |
| `place`, `region` | | `region` is `global` when it has none |
| `kind` | text | the call that listed it and the list it was in, for example `aws:ec2:DescribeVolumes:Volumes` |
| `identifier` | text | the ARN when the item has one; else the member the catalogue names; else the item itself when it is text; else a digest of the item, flagged |
| `seen_by` | list of Listing call ids, or `record only`, or `state-file read` | `state-file read` for a state file found by its read (decision C1b; research R6) |
| `name` | text or none | compared |
| `marks` | map, or `not readable` | tags or labels; compared. A complete Tagging API answer without its ARN gives an empty map, "no mark"; `not readable` sends the resource to rule 7 (decision C2) |
| `belongs_to` | Resource key or none | its parent (FR-003); compared |
| `creator` | text or `unknown` | what the item says of who made or owns it; compared |
| `record_ref` | text or none | the record or state file that names it, and in which sense, `made` or `used` (research R6); compared |
| `bills` | `yes`, `no`, `unknown` | by kind; compared |
| `created` | time or none | evidence only |
| `other` | map | every other field of the item, sensitive values as keyed digests; kept, not a difference |
| `other_digest` | text | one digest of `other` |

**Rules**

- Every resource carries its kind, where it is, what it belongs to,
  whether it bills, and the evidence about who made it (FR-003).
- A value the model marks sensitive, or whose member name is on the
  short list, is never written; its keyed digest is (research R2).
- The same thing listed by two calls is one resource when both give
  its ARN; otherwise each listing is a resource of its own kind, and
  the rules place both the same way. An item of a `tags` answer is
  never a resource and lists nothing: it only gives marks, joined by
  ARN (decision C4).
- Each state file `state-locations.yaml` names, and the bootstrap
  root's, is a resource when its read answers: kind
  `aws:s3:GetObject:state-file`, its ARN as identifier, no region,
  `seen_by: state-file read`, and a `record_ref` in the sense `made`
  (decision C1b).
- A resource that a record names and no call lists has `seen_by:
  record only`; it counts as unread, reason `record-only`, until an
  `unread` decision names it by `resource:` (decision C1a; research
  R6).
- A resource a record names, of a kind that is listed, and that the
  take did not find, is written as a finding (FR-006, SC-003) and
  counts the same way, reason `recorded-not-found`, until an `unread`
  decision names it by `resource:` (decision C1a).

## Class

One of five, by its exact name (FR-005):

| Class | On 001's teardown list (FR-009) | In the public counts (FR-012) |
| --- | --- | --- |
| this configuration's, recorded | yes | yes |
| this configuration's foundation, kept | never | yes |
| this configuration's, unrecorded | only with the operator's approval | yes |
| shared, kept | never | yes |
| not this configuration's | never | **never** |

A resource's **classification** is:

| Field | Type | Notes |
| --- | --- | --- |
| `resource` | Resource key | |
| `class` | one of the five, or none | |
| `status` | `settled`, `proposed`, `unconfirmed`, `none` | |
| `proposed_class` | one of the five, or none | what the rules suggest when they cannot settle |
| `rule` | 1 to 7, or `decision` | research R7 |
| `evidence` | one line | Evidence, below |
| `carried_from` | take id or none | when the class came over unchanged from the classified inventory |
| `teardown` | `approved`, `not approved`, or none | only for "this configuration's, unrecorded" |

**Rules**

- Every resource has exactly one class and one line of evidence once
  it is `settled` (FR-005, SC-002).
- `proposed`, `unconfirmed` and `none` count as **unclassified** in
  the check (FR-013). Until placed, such a resource is treated as
  "not this configuration's" by the teardown list (FR-005).
- No resource is "this configuration's, unrecorded" without a
  decision of the operator behind it; none is "recorded" or
  "foundation" without a record in the sense `made` (SC-002).
- A resource that is both recorded and on the foundation list is
  "foundation", never "shared, kept" (FR-014, FR-016).
- A "shared, kept" classification says which of the two placed it:
  the configuration or the operator's list (FR-014).

## Evidence

The one line beside a class. It names its source and a pointer into
it; it is never a guess.

| Source | Pointer | Example of the line |
| --- | --- | --- |
| a record in `meta-state/`, or the bootstrap root's `backend` block (a state file's record of itself, decision C1b) | file and field | `record: meta-state/lineage.yaml builds[<n>]` |
| a state file | workspace and address | `record: state <workspace> <address>` |
| the foundation list | what makes it needed | `… ; needed: bootstrap.yaml sections.aws` |
| a declaration | file and field | `the configuration: cfg/runtime-builders.yml networking.subnets[<n>]` |
| the operator's list | entry | `the operator's list: shared.yaml <ref>` |
| a mark | tag and value | `mark: csis_config is this configuration's` |
| a name | which name | `name: equals declared instance <name>` |
| a parent | the parent's key and class | `part of <key>, which is <class>` |
| the operator's decision | entry and date | `decision: decisions.yaml <ref> of <date>` |
| nothing | what was looked for, and whether the marks were readable (decision C2) | `no record, mark, name, declaration or list entry; a kind this system never makes` |

A creation date and a creator are kept as facts on the resource and
shown to the operator beside a proposal. They never place a resource.

## Decision

One entry the operator writes in `decisions.yaml`
([contracts/files.md](contracts/files.md)). The script reads the file
and never writes it.

| Kind | About | Effect |
| --- | --- | --- |
| `allow` | a would-bill call, or the state-file reads | the call is sent from the next take on |
| `unread` | one call, one reason, some regions; or, for the reasons `record-only`, `recorded-not-found` and `state-file-unread` only, one resource or state file (decision C1a); or every unread outcome of one take with one reason, by its count (decision B1) | those outcomes, or that resource, stop counting in **unread** (FR-004) |
| `place` | one resource | gives its class; for "unrecorded", carries `teardown` (FR-005, FR-009) |
| `confirm` | one changed resource in one take | the changed resource takes the class the rules now give it (FR-015) |
| `urgent` | one finding | the finding stops counting in **urgent** (FR-010) |

Every decision has a `ref` (unique in the file), `why` and `on` (a
date).

**Rules**

- A decision that names a resource or a call the latest take does not
  hold is reported as stale and has no effect.
- A `place` decision cannot put a resource in "recorded" or
  "foundation": those need a record (SC-002). It can move a recorded
  resource out, to settle a conflict.
- Two decisions about the same thing are a refusal that names both
  `ref`s.
- An `unread` decision names `resource:` in place of `call:` and
  `regions:` for the reasons `record-only`, `recorded-not-found` and `state-file-unread`,
  and only for them; those three reasons are decided only so, one
  resource to a decision (decision C1a). For `state-file-unread` the
  resource is the state file, by the key it has when read; accepting
  it accepts that nothing it would have recorded counts as recorded.
- An `unread` decision with `all_with_reason` and `count` covers every
  outcome of the take it names that is unread with that reason; it is
  refused when `count` is not their number, and never accepted for
  `would-bill`, which is decided call by call, nor for `record-only`,
  `recorded-not-found` and `state-file-unread`, which are decided
  resource by resource
  (decision B1).

### The decisions file's settings

Two optional settings sit beside the entries, without a `ref`:
`aws_profile`, the read-only AWS sign-in the operator already holds
(decision D5; absent, the runtime's profile), and `copy_to`, the
directory outside every repository that receives the copy of the
operator's hand-written files (decision D7; absent, no copy, said on
each run). Neither is a decision about the accounts; changing one
changes no class.

## The operator's list of shared things

`shared.yaml`: the shared resources the configuration does not name
(FR-014).

| Field | Type | Notes |
| --- | --- | --- |
| `ref` | text | unique |
| `match` | an identifier, or a kind and a name | exact; no pattern |
| `why` | text | whose it is, and how the operator knows |
| `on` | date | |

**Rules**

- An entry that matches nothing in the latest take is reported as
  stale, not as an error.
- An entry that matches a recorded resource is a conflict; the
  resource is unclassified until a `place` decision settles it.

## Take

One sweep of both places and one reading of the records.

| Field | Type | Notes |
| --- | --- | --- |
| `id` | text | its start, in UTC, as `YYYYMMDDTHHMMSSZ` |
| `started`, `ended` | times | every take records both (FR-017); a take with no `ended` is unsettled |
| `state` | `settled` or `unsettled` | |
| `unsettled_because` | `a workflow run started`, `the workflow could not be read`, `session lost`, `records moved`, `interrupted` | |
| `commit` | text | the commit of the tree the declarations and `meta-state/` were read at; whether the tree was clean |
| `versions` | map | the script, botocore, the catalogue, overrides, would-bill list and outcome table by digest |
| `ci_before`, `ci_after` | what GitHub answered | FR-017 |
| `regions` | list of Region | |
| `session_pauses` | list | when, how long, which cloud (FR-018) |
| `access_keys_used` | list | for the audit-record proof; kept in the store only |
| `limits` | list | what the take could not see, in words: regions that are off, services disabled, beta-only kinds |
| `took` | duration | |

**State transitions**

```text
(not started) ── CI running, or no session ──> refused; no take is made
      │
      ▼
   sweeping ── a session expires ──> paused ── session back ──> sweeping
      │                                 │
      │                                 └── no session within the wait ──> unsettled
      ▼
 sweep ended ── a workflow run started, or the records moved ──> unsettled
      │
      ▼
   settled ──> classified (every resource settled) ──> accepted
      │                │
      │                └── decisions change ──> classified again (no call made)
      └── a later take is made ──> this one is no longer the latest
```

**Rules**

- A take does not start while a run of this repository's workflow is
  in progress (FR-017), without a session for each place, or when the
  store cannot be proven ignored.
- A stopped or unsettled take is never continued and never accepted
  (FR-018, FR-017). The check fails while the latest take is
  unsettled.
- A take's files are written once. Classifying it again writes a new
  classification beside the old one.

## Classified inventory

The accepted take and its frozen classification: what specification
001 starts from.

| Field | Type | Notes |
| --- | --- | --- |
| `take` | Take id | |
| `accepted_on` | time | |
| `replaces` | Take id or none | kept beside it, never overwritten (FR-015) |
| `classification` | frozen copy | every resource `settled` |
| `decisions`, `shared` | frozen copies | the two files as they stood |
| `counts` | the seven numbers | as printed |

**Rules**

- It changes only by `accept`, on the operator's word (FR-015).
- `accept` is refused while the take is unsettled, any resource is
  unclassified, or any changed resource is unconfirmed; the refusal
  says how many.
- An unchanged resource keeps its class and evidence; nothing else
  resets the differences.
- The teardown list (FR-009) is derived from it and from nothing
  else: every "recorded" resource, and the "unrecorded" ones whose
  decision says `teardown: approved`.

## Comparison

A take set beside the classified inventory, or beside another take.

| Field | Type | Notes |
| --- | --- | --- |
| `newer`, `older` | Take ids | |
| `added` | list of Resource keys | |
| `removed` | list of Resource keys | |
| `changed` | list of key, and which of the six fields differ, old and new | FR-007 |
| `moved` | list of key, and the names of the other fields that moved | kept apart; not differences |
| `catalogue_moved` | yes or no | whether the two takes used different catalogues |
| `differences` | number | added + removed + changed |

**Rules**

- A resource is changed only when `marks`, `name`, `belongs_to`,
  `creator`, `record_ref` or `bills` differs (FR-007).
- `moved` never counts (FR-007).
- With no classified inventory there is no comparison, and the
  terminal line reads `differences: -` (research R11).

## Urgent finding

A resource that is a problem now (FR-010).

| Field | Type | Notes |
| --- | --- | --- |
| `resource` | Resource key | |
| `rule` | `billing-no-owner` or `open-to-the-world` | |
| `detail` | text | what the rule saw; kept in the store only |
| `found_in` | Take id | |
| `decision` | Decision `ref` or none | |

**The rules**, held in a committed table (`urgent-rules.yaml`):

- `billing-no-owner`: `bills` is `yes`, and the resource has no mark
  at all, no creator, no parent, no record, no declaration and no
  entry in the operator's list.
- `open-to-the-world`: what the listing answers themselves show: a
  security group or firewall rule that admits every address; a
  machine image marked public; a database marked publicly accessible;
  a role any principal may assume.

**Rules**

- Reported when found: `take` and `classify` print `urgent: N` and
  the path of the file (FR-010).
- A finding counts in N until a decision about it is recorded. The
  script does nothing about the resource.
- The file names the rules it ran and what they cannot see (a
  bucket's public access needs a call with an input, which the take
  does not make).
- `urgent: N` is not a public count (FR-010, FR-012).
