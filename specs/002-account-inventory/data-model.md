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
| `number` | text, Google only | the project number; a `SERVICE_DISABLED` answer is about this project when it names this number or the project's id (T113) |
| `signed_in_as` | text | what the start-of-take probe answered; kept in the take only. For Google Cloud it says which sign-in read the project, the token in `GOOGLE_OAUTH_ACCESS_TOKEN` or the application-default sign-in (T112), never the token and never whose it is |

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
| `left_out` | `true`, or absent | the `regions` of this account's entry in the operator's settings left this region out of the take (FR-002 as amended on 2026-12-16) |

**Rules**

- `on`: every regional listing call is made there (FR-002), unless
  the region is `left_out`.
- `left_out`: no call is sent there, and there is no outcome there
  at all: the region is neither read nor unread, and nothing asks
  about it. The take says how many regions of each restricted place
  it read and left out among its limits. A region in which this
  configuration's `cfg/` declares a runtime cannot be left out of a
  list that names another region of the same place: the take is
  refused before it starts ([contracts/cli.md](contracts/cli.md),
  "The regions a take reads").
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
- Every `unread` outcome is written and kept, whatever its reason.
  It **asks** for the operator's decision, and counts in **unread**,
  only when its call is on the committed table `asking-calls.yaml`:
  the calls that list a kind a record or a declaration of this
  configuration can name, or the parts and leftovers of such a kind
  (FR-004 as amended on 2026-12-16;
  [contracts/catalogue.md](contracts/catalogue.md)). Every other
  unread outcome is reported: counted by its reason in the take's
  `findings.json`, and asking for nothing.
- An outcome that asks stops counting only by a decision in the
  decisions file (FR-004). A decision covers one call, one reason,
  and the regions it names. See Decision, below. The form that
  accepted every unread outcome of one reason by its count (decision
  B1) was retired on 2026-12-16: what it accepted no longer asks.
- A pair of call and region exists only for a region the take reads:
  a region `left_out` has no outcome.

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
names that no call lists. An AWS instance already terminated, which
AWS lists for about an hour after, is no resource (T164, research
R6).

| Field | Type | Notes |
| --- | --- | --- |
| `key` | text | `<place>/<region>/<kind>/<identifier>`; the identity for comparing |
| `place`, `region` | | `region` is `global` when it has none |
| `kind` | text | the call that listed it and the list it was in, for example `aws:ec2:DescribeVolumes:Volumes` |
| `identifier` | text | the ARN when the item has one; else the member the catalogue names; else the item itself when it is text; else a digest of the item, flagged |
| `seen_by` | list of Listing call ids, or `record only`, or `state-file read` | `state-file read` for a state file found by its read (decision C1b; research R6) |
| `name` | text or none | compared |
| `marks` | map, or `not readable` | tags or labels; compared. A complete Tagging API answer without its ARN gives an empty map, "no mark"; `not readable` sends the resource to rule 7 (decision C2) |
| `belongs_to` | Resource key, a list of them, or none | its parent (FR-003): one key, or every parent's key, sorted, when it has several (a volume attached to two instances, a snapshot behind two images; T141). Of several, one the take did not see is kept too, by the key it would have (T151); compared |
| `creator` | text or `unknown` | what the item says of who made or owns it; compared |
| `record_ref` | text or none | the record or state file that names it, and in which sense, `made` or `used` (research R6). A third sense, `named`, marks a record that gives only this resource's name, where the resource does not carry this configuration's mark or the record holds an identifier of its own, which is another's: it is no record of it and places nothing (T139); compared, but for the place it gives in a list of `meta-state/` (Comparison, below) |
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
  record only`. It is written as unread, reason `record-only`, and it
  is reported: it asks for nothing and does not count in **unread**
  (FR-004 as amended on 2026-12-16; the operator's decision: "No
  entries; just list them"). Its class is still given by its record
  (research R6). An `unread` decision that names it by `resource:`
  (decision C1a) is still read, and is not needed.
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
| `carried_from` | take id or none | the classified inventory's take, when an unchanged resource was judged again and given the same class, status and teardown by the same rule, a placement the operator's entry still makes among them (its evidence is then as the rules find it now), or when the operator's placement is kept without its entry, with the evidence it had (Classified inventory, below) |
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
- No resource has `teardown: approved` unless something shows that
  this configuration made it: a record in the sense `made`, its own
  mark (`csis_config` with this configuration's value), or a parent
  that is on the teardown list and is itself shown to have been made.
  A decision that approves anything else is a refusal that names its
  `ref` (FR-009 as amended on 2026-12-16; SC-007). What showed it is
  added to the line of evidence after `made:`.
- A part of several resources is on the teardown list only when every
  one of them is, whatever else shows that it was made: a record, the
  mark, or nothing but its parents (T141, T151). While every one of
  them that is off the list is unclassified, the part waits for them,
  approved or not, and asks nothing of its own: their answers decide
  the part's. When one was not seen by the take, or one is settled
  and off the list, no answer of the operator's can put the part on
  it: the part is unclassified and asks at once, and an approval of it
  is not refused yet (`to-decide.yaml` says that the entry waits).
  Once every one is settled and one of them is off the list, an
  approval of the part is a refusal, and a part a record names is the
  operator's to place.
- No resource that rule 1 or rule 3 settles, and none an entry of
  `shared.yaml` names, has `teardown: approved`, whatever shows that
  it was made: what this configuration or the operator keeps is never
  on the teardown list (FR-009, FR-016; T144, T150).
- What the bootstrap root makes is "foundation": a resource whose
  record is the bootstrap root's own state file is needed to run the
  system at all (FR-016; mended on 2026-12-16, when five such parts
  were found counted as "recorded").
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
| the foundation list | what makes it needed | `… ; needed: bootstrap.yaml sections.aws`, or `… ; needed: the bootstrap root makes it` |
| a declaration | file and field | `the configuration: cfg/runtime-builders.yml networking.subnets[<n>]` |
| the operator's list | entry | `the operator's list: shared.yaml <ref>` |
| a mark | tag and value | `mark: csis_config is this configuration's` |
| a name | which name | `name: equals declared instance <name>`, or, for a record that gives only a name, `name: equals the one in record <file and field>` |
| a parent | the parent's key and class | `part of <key>, which is <class>`; with several parents, one such line for each, with ` ; ` between them; `part of <key>, which the take did not see` (T151) |
| the operator's decision | entry and date | `decision: decisions.yaml <ref> of <date>` |
| what shows an approved resource was made (FR-009) | the record, the mark, or the listed parent | `… ; made: record: …`, `… ; made: mark: csis_config is this configuration's`, or `… ; made: part of <key>, which is on the teardown list` |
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
| `unread` | one call, one reason, some regions; or, for the reasons `record-only`, `recorded-not-found` and `state-file-unread` only, one resource or state file (decision C1a) | those outcomes, or that resource, stop counting in **unread** (FR-004); needed only for what asks |
| `place` | one resource | gives its class; for "unrecorded", carries `teardown` (FR-005, FR-009) |
| `confirm` | one changed resource in one take, or an unchanged one that is held like it (Classified inventory, below) | the resource takes the class the rules now give it, or the one your approval gives it (FR-015; T155); not needed for a resource that was and stays "not this configuration's", nor for one a `place` decision puts anywhere but on the teardown list |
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
- The two counted forms were retired on 2026-12-16 and are refused
  when written: an `unread` decision with `all_with_reason` and
  `count` (decision B1), and a `confirm` decision with `all_of_class`
  and `count` (decision D6). What they accepted asks for nothing any
  more.
- A `place` decision with `teardown: approved` is refused, by its
  `ref`, unless something shows that this configuration made the
  resource, when the resource is one this configuration keeps or
  `shared.yaml` names, and when it is a part of something that stays
  (Class, above; FR-009). `teardown: not approved` is never refused.
  Neither deletes anything.
- An approval lasts as long as its entry. Changed to `teardown: not
  approved`, or given another class, it is withdrawn, and the
  resource stays placed. Deleted, it is withdrawn too, and the rules
  judge the resource again (T149): one that only its mark or its name
  links to this configuration asks; a part with nothing of its own
  follows its parent, onto the teardown list when the parent is on
  it. Either reaches the teardown list with the next take that is
  accepted.

### The decisions file's settings

The settings sit beside the entries, without a `ref`, each optional.
One is a single value: `copy_to`, the directory outside every
repository that receives the copy of the operator's hand-written
files (decision D7; absent, no copy, said on each run).

The others are the accounts, one key for each type of cloud the
inventory reads (the operator, 2026-12-16: "The settings: element
should have a type (gcp, aws, azure, etc...) and an account
configuraton including whatever identifiers are needed for that
cloud under that, and then a "regions:" field under accounts"):

| Field | Type | Notes |
| --- | --- | --- |
| `settings.aws.accounts` | list of account entries | the AWS accounts; at least one entry when the key is written |
| `settings.gcp.accounts` | list of account entries | the Google Cloud projects; at least one entry when the key is written |
| an entry's `account_id` | text, twelve digits | AWS's identifier; required under `aws`; read as written, whether quoted or not |
| an entry's `project_id` | text | Google Cloud's identifier, the project's id; required under `gcp` |
| an entry's `profile` | text, or absent; AWS only | the read-only AWS sign-in the operator already holds, by its profile's name (decision D5; the operator, 2026-12-16: "aws_profile: should become a "profile" element under a given account"); absent, the runtime's profile |
| an entry's `regions` | list of region names, or absent | the regions a take reads in that account (FR-002 as amended on 2026-12-16); each written once, at least one; absent, every region; it stays until the operator removes it |

An entry is one Place, named as the Place's `id` names it (`aws:` and
the account id; `gcp:` and the project id). An entry that is no
Place of this tree is refused when a take starts: the settings never
add an account to what the inventory reads. An account is written
once in its type. No setting is a decision about the accounts, and
changing one changes no class of a take already made. An entry's
`regions` changes what the next take reads in that account, and so
what it can find.

## The operator's list of shared things

`shared.yaml`: the shared resources the configuration does not name
(FR-014).

| Field | Type | Notes |
| --- | --- | --- |
| `ref` | text | unique |
| `match` | an identifier or an ARN, or a kind and a name | exact; no pattern (T153) |
| `why` | text | whose it is, and how the operator knows |
| `on` | date | |

**Rules**

- An entry that matches nothing in the latest take is reported as
  stale, not as an error.
- An entry that matches a recorded resource is a conflict; the
  resource is unclassified until a `place` decision settles it. That
  decision cannot approve the resource for teardown (T150).

## Take

One sweep of both places and one reading of the records.

| Field | Type | Notes |
| --- | --- | --- |
| `id` | text | its start, in UTC, as `YYYYMMDDTHHMMSSZ` |
| `started`, `ended` | times | every take records both (FR-017); a take with no `ended` is unsettled |
| `state` | `settled` or `unsettled` | |
| `unsettled_because` | `a workflow run started`, `the workflow could not be read`, `session lost`, `network lost`, `records moved`, `interrupted` | |
| `commit` | text | the commit of the tree the declarations and `meta-state/` were read at; whether the tree was clean |
| `versions` | map | the script, botocore, the catalogue, overrides, would-bill list and outcome table by digest |
| `ci_before`, `ci_after` | what GitHub answered | FR-017 |
| `regions` | list of Region | |
| `restriction` | none, or, for each place the settings restricted, the regions read (that account's list) | FR-002 as amended on 2026-12-16; a place that is not there was read whole |
| `session_pauses` | list | when, how long, which cloud (FR-018) |
| `network_pauses` | list | when, how long, which cloud: the sweep waiting for this machine's network (T111) |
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
- A take does not start when an account of the settings is no place
  of this tree; when an account's `regions` names a region that
  account does not have; or when it leaves out a region in which a
  runtime that names that account is declared (FR-002 as amended).
  The first refusal names the entry's line, the other two the
  regions, and no take is made.
- A restricted take is a take like any other: it can be settled,
  classified, compared and accepted. Every report about it says
  `regions: restricted`, and its public record says "restricted" and
  names no region (FR-012, FR-013).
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
  unclassified, or any changed resource, or one held like it, is
  unconfirmed; the refusal says how many. A changed resource that was
  "not this configuration's" and still is needs no confirmation
  (FR-015 as amended on 2026-12-16). One the operator approved for
  teardown does (T155).
- Every unchanged resource is judged again in each re-take, as a
  first take would judge it (FR-015 as amended on 2026-12-17; T160).
  Given the same class, status and teardown by the same rule it is
  carried over, its evidence as the rules find it now. A re-take
  differs from a first take in three things alone:
  - What the operator placed off the teardown list stays where it was
    placed after its entry is gone, with the line of evidence it had,
    until an entry of `shared.yaml` names the resource (T142) or,
    when it was placed as "not this configuration's", this
    configuration keeps it (T154): its foundation or a declaration
    names it, or the bootstrap root's record says it made it, as they
    stand at the run. An approval does not outlive its entry (T149).
  - A resource that was off the teardown list, and that the rules now
    put on it, is held as a changed one is: it needs a `confirm`. Two
    examples: a role `bootstrap.yaml` names no more, and that a
    record says was made; a volume of an approved machine whose own
    entry in `shared.yaml` is gone. Only a resource whose class came
    from its parents already (rule 6) follows them onto the list with
    no `confirm` of its own.
  - A part whose class came from its parents, none of which the take
    sees any more, is held before it becomes "not this
    configuration's" (T151), unless it was that already.
- A part follows its parents only while nothing names the part itself:
  one the configuration or the operator's list names is kept, whatever
  its parent is (FR-009, T144).
- Nothing else resets the differences.
- The teardown list (FR-009), the list of what specification 001's
  reset would delete, is derived from it and from nothing else: every
  "recorded" resource, and the "unrecorded" ones whose decision says
  `teardown: approved`. Each row carries the evidence that this
  configuration made the resource, and nothing is on the list
  without it (SC-007). Making the list deletes nothing.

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
| `regions_not_compared` | list of place, region, and which take left it out (`newer`, `older` or `both`) | FR-015 as amended on 2026-12-16 |
| `differences` | number | added + removed + changed |

**Rules**

- A resource is changed only when `marks`, `name`, `belongs_to`,
  `creator`, `record_ref` or `bills` differs (FR-007).
- A `record_ref` into a file of `meta-state/` is compared without the
  positions it gives: `builds[3].build_id` becomes `builds[2].build_id`
  when an earlier build is disposed of, and is the same record (FR-007
  as amended on 2026-12-17; T159). Such a move alone is neither in
  `changed` nor in `moved`; the resource is judged again like any
  other, and its evidence gives the position of today. The address a
  state file gives is compared whole, its index with it.
- `moved` never counts (FR-007).
- Two takes are compared over the regions both read. A resource, or
  a setting, that only one take holds is not added and not removed
  when the other take's restriction left its region out and that
  take made none of its calls for every region at once (FR-015 as
  amended).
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
| `asks` | yes or no | no for a finding on a resource that is "not this configuration's" (FR-010 as amended on 2026-12-16) |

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
- A finding that asks counts in N until a decision about it is
  recorded. The script does nothing about the resource.
- A finding asks when its resource is this configuration's (any of
  the three classes), "shared, kept", or not yet classified. A
  finding on a resource settled as "not this configuration's" is
  kept in the file, is not counted and is not offered for a
  decision: the resource is another's, and so is the problem. A
  resource that bills and has no owner at all is nearly always
  such a resource, so `billing-no-owner` mostly reports.
- The file names the rules it ran and what they cannot see (a
  bucket's public access needs a call with an input, which the take
  does not make).
- `urgent: N` is not a public count (FR-010, FR-012).
