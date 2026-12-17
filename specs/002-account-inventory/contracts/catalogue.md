# Contract: the committed catalogue and its tables

**Specification**: [../spec.md](../spec.md) | **Plan**:
[../plan.md](../plan.md) | **Research**:
[../research.md](../research.md) | **Command**: [cli.md](cli.md)

These files are committed under `scripts/account_inventory/data/`.
They are public: they name the clouds' operations, error codes and
kinds, and nothing found in an account. They are what "how to take
it" means in FR-008. A take records (`versions` in `take.json`) a
digest of the script's own modules, the version of botocore, and a
digest of each of these: the two catalogues together, the two
overrides files together, `would-bill.yaml`, and `outcomes.yaml`. The
other tables have no digest of their own in a take: the commit it
records (`commit`: its name, and whether the tree was clean) gives
them.

| File | Holds | Made by |
| --- | --- | --- |
| `aws-catalogue.json` | every AWS listing call, by rule | `catalogue build`, from the pinned botocore and AWS's public reference |
| `gcp-catalogue.json` | every Google Cloud listing call, by rule | `catalogue build`, from the pinned API descriptions |
| `aws-overrides.yaml`, `gcp-overrides.yaml` | answer kinds, scoping parameters, identities, global answers | by hand, each line with its reason |
| `would-bill.yaml` | the calls that bill when made, and the services that price no request | seeded by hand, the rest derived by rule from the clouds' public price lists (decision C3); each line with its price or its reason, its source and date |
| `not-a-listing.yaml` | operations left out because they hand out credentials or make something up | by hand, each line with its reason |
| `outcomes.yaml` | the closed table from an answer to an outcome | by hand, each line with its source |
| `record-fields.yaml` | which fields of `meta-state/` name a cloud resource, and in which sense | by hand, tested against a synthetic `meta-state/` |
| `parents.yaml` | which field of which kind names its parent | by hand |
| `asking-calls.yaml` | the listing calls whose unread outcomes ask for the operator's decision (FR-004 as amended on 2026-12-16) | by hand, each line with its reason; a test holds it to the script's own tables |
| `billing.yaml` | which kinds bill | by hand, each line with its page |
| `urgent-rules.yaml` | the urgent rules | by hand |
| `cloudtrail-labels.yaml` | the readings CloudTrail does not mark read-only, which `proof` passes by name (research R13; T106) | by hand, each line with its reason |

"By hand" means reviewed and committed, one line at a time, with the
evidence beside it. None of these files chooses which kinds are
listed: the two catalogues do that by rule (FR-002).

## The rule a catalogue is derived by

**AWS** (research R2). An operation of the pinned botocore's models is
in the catalogue when its name starts with `List`, `Describe` or
`Get`, and its input has no required member. Each entry then gets
`send`:

| `send` | When |
| --- | --- |
| `yes` | every IAM action it is authorised by is List or Read in AWS's Service Authorization Reference |
| `not-proven` | the reference has no action for it, and no override maps one |
| `would-bill` | it is on `would-bill.yaml` |
| `excluded` | it is on `not-a-listing.yaml`, or an action it maps to can write, manage permissions or tag |

**Google Cloud** (research R3). A method of the pinned API
descriptions, in every stable version of each API, is in the
catalogue when it is named `list` or `aggregatedList`, its HTTP
method is GET, its path needs only the project and at most one
location, and it has no required query parameter (no parameter whose
`location` is `query` carries `required: true`; the analysis's
finding C6) other than the project itself: a required query
parameter named `project` or `projectId` is the project, filled with
the configuration's project id when the call is sent (the operator's
decision A of 2026-12-12, so that `storage.buckets.list`, on the
would-bill list by decision C3, is in the catalogue; in the pinned
descriptions it is the only method this lets in).

**Test**: `catalogue verify --offline` derives both again from the
pinned packages and fails when a committed file differs. `catalogue
verify` also reads the public reference again and fails when an
access level moved.

## An entry of a catalogue

```yaml
id: "aws:<service>:<Operation>"
scope: regional                  # global | regional | zonal | location
proof:
  actions: ["<prefix>:<Action>"]
  level: List                    # List | Read
send: "yes"                      # yes | not-proven | would-bill | excluded
answer_kind: resources           # from the overrides; this is the default
items_at: "<member of the answer that holds the list>"
paging: model                    # model | token | none
sensitive: false                 # true when the answer can hold a value marked sensitive
location: "global"               # Google only, from the overrides: the one location the call is sent to
```

## An entry of the overrides

```yaml
- call: "aws:ec2:DescribeImages"
  answer_kind: scoped
  parameters: {Owners: ["self"]}
  why: "with no owner it lists every public image in the region"
  source: "<the operation's page in the API reference>"
  read_on: 2026-12-12
```

| Key | Meaning |
| --- | --- |
| `answer_kind` | `scoped`, `offerings`, `history`, `view`, `caller` or `tags`; `resources` and `setting` are never written, they are the default and the rule |
| `parameters` | optional inputs: to limit the answer to this account, or to withhold secrets |
| `identity` | the member that identifies an item, when the rule finds none |
| `global` | the answer is the same from every region; the call is made once |
| `lists_what` | for `view`: the call that lists the things it reports on |
| `action` | for a call the reference does not map: its IAM action, with the page that says so |
| `location` | Google only, on a call whose `scope` is `location`: the one location the call is sent to, in place of the wildcard `-`, when the API refuses the wildcard and has that location alone (T114) |

**Rules**

- Every line has `why`, `source` and `read_on`.
- A `location` line is written only after the call was asked both
  ways: with the wildcard `-` it answered `HTTP 400`, and with the
  location it answered. It names one location, never `-`, and it
  stands on a Google call whose `scope` is `location`; on an AWS call,
  or on a Google call that is global, regional or zonal, the build
  refuses it. The entry then carries `location`, and the sweep sends
  the call there, once (the pair at `global`). A call whose API
  refuses the wildcard and has several locations has no such line: it
  is unread, reason `unknown-answer` (research R3).
- A `resources` call that returns more than 10,000 items in one
  region is stopped and is unread, reason `oversized`, until a line
  here gives it an answer kind or the operator accepts it.
- `offerings`, `history`, `view` and `caller` calls are still made:
  the first page, to prove the call answers. They add no resource.
- `tags` is the answer kind of `tag:GetResources` alone (the
  operator's decision C4 at the analysis): every page is read, in each
  region; each item is joined to the resources the other calls listed
  by its ARN, to give their marks; no item is ever a resource itself,
  and it plays no part in which call gives a resource its kind.

## An entry of `would-bill.yaml`

```yaml
bills:
  - call: "aws:ce:*"
    price: "$0.01 for each request"
    source: "<the service's pricing page>"
    read_on: 2026-12-11
not_priced:
  - service: "aws:<service>"
    why: "not priced per request: <what the offer prices instead>"
    source: "<the offer file or pricing page>"
    read_on: 2026-12-12
```

A call is under `bills` when the service's pricing page or its price
list prices the request itself, whether or not a monthly allowance
might cover it. The entry `state-files` stands for the S3 reads of the
state files (research R6). Nothing under `bills` is sent unless
`decisions.yaml` allows it by name.

On the list for certain (the operator's decision C3 at the analysis):
Cost Explorer (`aws:ce:*`); `s3:ListBuckets` and
`s3:ListDirectoryBuckets`; the listing calls of KMS, Secrets Manager,
SQS, SNS, CloudWatch (the metric and dashboard calls) and the Glue
Data Catalog; Cloud Storage's bucket and HMAC key lists; and
`state-files`. Each carries its page and date.

The rest is derived by rule, once, by the implementer: from AWS's
public Price List bulk offer files, which need no account, any
catalogue service whose offer has a priced usage type for API
requests (a product for requests whose price per unit is above zero)
gets a `bills` entry, with the offer file as its `source`; the
pricing pages of the Google services in the catalogue are read the
same way. A catalogue service that prices no request gets a
`not_priced` line with its reason, source and date.

**Test**: offline, over the committed tables, a fast test fails when a
service in `aws-catalogue.json` or `gcp-catalogue.json` has neither a
`bills` entry nor a `not_priced` line. It reads no network.

## `outcomes.yaml`: the closed table

This section is the one source of the closed table (the analysis's
finding A1): research R5 gives its reasoning and points here, and the
table's task copies it from here. Reasons are written in the store
exactly as below. Nothing is inferred from wording, except in the
rows that name a service's own documented sentence.

**Answered and empty** (FR-002):

| Reason | The answer that means it |
| --- | --- |
| `region-not-switched-on` | the account lists the region as disabled; no call is sent |
| `service-not-in-region` | AWS: the endpoint's name does not resolve while a control name in the region does (so the network is up); botocore's partition data is kept beside it as a second witness when it lists the service. Google: the service's `locations.list` does not list the location, so no call is made there |
| `operation-not-offered` | AWS: `UnsupportedOperation`, `UnsupportedOperationException`, `UnknownOperationException`, `InvalidAction`, on a call sent with no parameters. Google: none (a 404 is `unknown-answer`, below) |
| `not-subscribed` | AWS: `OptInRequired`, `SubscriptionRequiredException` |
| `service-not-enabled` | Google: HTTP 403 with `ErrorInfo.reason` `SERVICE_DISABLED`, `domain` `googleapis.com`, and `metadata.consumer` this project, named by its number or by its id (T113); or `accessNotConfigured` naming this project. AWS: only the answers listed by service, code and documented sentence |

**Unread** (FR-004):

| Reason | When |
| --- | --- |
| `would-bill` | on the would-bill list and not allowed |
| `not-proven-read-only` | `send` is `not-proven` |
| `access-refused` | `AccessDenied`, `AccessDeniedException`, `UnauthorizedOperation`; Google `PERMISSION_DENIED` for any reason but the one above (`IAM_PERMISSION_DENIED`, `BILLING_DISABLED` among them) |
| `credentials-refused-here` | a token refused in a region that is on, twice, while the session probe answers |
| `quota-project` | `SERVICE_DISABLED` naming another consumer: neither this project's number nor its id |
| `throttled` | still throttled after its retries and one more try at the end |
| `truncated` | the answer says there is more and the rest could not be read |
| `oversized` | more than 10,000 items from a `resources` call in one region |
| `region-changing` | the account lists the region as enabling or disabling |
| `unreachable-location` | a Google list says it did not reach a place, or is not whole, in any of the ways research R4 lists |
| `timed-out` | no answer within the time allowed, after retries |
| `unknown-answer` | anything the table does not hold. A Google HTTP 404 on a method's path at the API's own host is this, with `HTTP 404` as what the cloud said: Google gives no code that means only "not offered here", so it has no reason of its own |
| `state-file-unread` | a state file refused or missing |
| `record-only` | a record names it and no listing call lists its kind |
| `recorded-not-found` | a record names it, its kind is listed, and it was not found |

**Which unread things ask** (FR-004 as amended on 2026-12-16). Every
unread outcome is written in the take's `unread.jsonl`, whatever its
reason. It asks for the operator's decision, and is counted in the
`unread` of the seven lines, only when a record or a declaration of
this configuration can name what was missed: a call of
`asking-calls.yaml` (below) left unread for any reason; a state file
not read (`state-file-unread`); a recorded resource its call did not
find (`recorded-not-found`). Every other unread call, and each thing
only a record names (`record-only`), is reported: the take counts it
by its reason in `findings.json`, inside the store, and it asks for
nothing.

**Held, never unread because of it** (FR-018): `ExpiredToken`,
`ExpiredTokenException`, `RequestExpired`; botocore's
`UnauthorizedSSOTokenError`, `SSOTokenLoadError`, `TokenRetrievalError`,
`NoCredentialsError`, `CredentialRetrievalError`; Google HTTP 401 and
`RefreshError`. `UnrecognizedClientException`, `InvalidClientTokenId`
and `AuthFailure` in a region that is on are held while the session
probe is asked.

**Retried** (throttling): botocore's standard list (`Throttling`,
`ThrottlingException`, `ThrottledException`,
`RequestThrottledException`, `TooManyRequestsException`,
`ProvisionedThroughputExceededException`,
`TransactionInProgressException`, `RequestLimitExceeded`,
`BandwidthLimitExceeded`, `LimitExceededException`, `RequestThrottled`,
`SlowDown`, `PriorRequestNotComplete`, `EC2ThrottledException`) and
HTTP 429; Google HTTP 429, `RESOURCE_EXHAUSTED`, `rateLimitExceeded`,
`userRateLimitExceeded`, `RATE_LIMIT_EXCEEDED`, and HTTP 500 and 503.

**Rule**: every line of this file names where the meaning comes from
(the service's error reference, botocore's source, the account
guide). A fast test feeds each listed answer to the sender and checks
the outcome; another feeds an answer the table does not hold and
checks that it is `unknown-answer`.

## An entry of `record-fields.yaml`

```yaml
- file: meta-state/lineage.yaml
  at: "builds[].build_id"
  sense: made                    # made | used
  place_from: "builds[].runtime"
  stands_when: "<the condition under which the record still stands>"
- file: meta-state/runtime-facts.yaml
  at: "runtimes.*.network"
  sense: used
```

`made` is a record of something the system made: it counts for "this
configuration's, recorded". `used` is a recorded fact about something
the system uses: it counts for "shared, kept" and never for
"recorded" (research R6). A test holds one synthetic record of each
file and checks the sense it yields. What each file means is the
system's own documents; this map names fields.

## An entry of `parents.yaml`

```yaml
- kind: "aws:ec2:DescribeVolumes:Volumes"
  field: "Attachments[].InstanceId"
  parent_kind: "aws:ec2:DescribeInstances:Instances"
  direction: child-names-parent  # or: parent-names-child
- kind: "aws:ec2:DescribeSecurityGroupRules:SecurityGroupRules"
  field: "GroupId"
  parent_kind: "aws:ec2:DescribeSecurityGroups:SecurityGroups"
  named_by: "GroupId"            # optional
  direction: child-names-parent
```

`field` names the other resource by its identifier. When it names it
by something else, `named_by` is the field of the other kind's item
that holds the same value, and the two are matched within one place
and one region: a security group rule names its group by the group's
id, while the group's identifier is its ARN, and the same id can
exist in two regions. Without the second entry a rule had no parent,
so no rule of a recorded or "shared, kept" group took its group's
class (FR-003; mended on 2026-12-16).

A resource the tables give several parents keeps every one (T141;
data model, `belongs_to`). Of several, one that is named and that the
take did not see is kept too, by the key it would have (T151); an
only parent that was not seen is no parent, and the resource is
judged on its own evidence.

## An entry of `asking-calls.yaml`

```yaml
- call: "aws:ec2:DescribeImages"
  why: names                     # names | parts
```

A call is on the table for one of two reasons. `names`: a record or
a declaration of this configuration can name a resource the call
lists (a field of `meta-state/`, a Terraform type of a state file, a
field of the declarations). `parts`: the call lists the parts or the
leftovers of such a kind, or the tags by which a leftover is known
(the kinds of `parents.yaml`, the snapshots and backups a bake or a
storage leaves behind, the tags call).

A test holds the table to the script: every call those tables,
`parents.yaml` and the tags call name is on it, and every call on it
is in a committed catalogue. A call added to one of them without a
line here fails `just scripts/test`. The table does not choose which
calls a take makes: a take still makes every call of the catalogue
(FR-002); the table says only which unread outcomes ask.

## An entry of `billing.yaml`

```yaml
- kind: "aws:ec2:DescribeVolumes:Volumes"
  bills: "yes"                   # yes | no
  source: "<the service's pricing page>"
  read_on: 2026-12-12
```

A kind with no entry is `unknown`, never `no`.

## An entry of `urgent-rules.yaml`

```yaml
- rule: open-to-the-world
  kind: "aws:ec2:DescribeSecurityGroupRules:SecurityGroupRules"
  when: "an ingress rule whose source is every address"
- rule: billing-no-owner
  when: "bills is yes, and no mark, creator, parent, record, declaration or list entry"
blind:
  - "whether a bucket is public: needs a call with the bucket as input"
```

`blind` is copied into every take's `urgent.json`, so that the file
says what the rules cannot see.
