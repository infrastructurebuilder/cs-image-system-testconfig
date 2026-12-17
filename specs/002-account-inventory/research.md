# Research: the inventory of both accounts

**Specification**: [spec.md](spec.md) | **Plan**: [plan.md](plan.md) |
**Date**: 2026-12-11

Each section settles one design question: the decision, why, and what
else was weighed. The figures were measured on 2026-12-11 from data on
disk or from public documents; no call was made to either account.
Where a figure could not be measured it says "unknown" and names what
will measure it.

Words used throughout:

- **a place**: the AWS account or the Google Cloud project
  [bootstrap.yaml](../../bootstrap.yaml) names, each of which a runtime
  in [cfg/runtime-builders.yml](../../cfg/runtime-builders.yml) also
  declares. The example accounts in the declarations are not places.
- **a listing call**: one read-only operation of a cloud's interface
  that lists or describes things and needs no input.
- **the catalogue**: the list of listing calls the script makes,
  derived by rule and committed, with the reason for every call left
  out.
- **a take**: one sweep of both places plus one reading of the
  records.
- **the store**: `_private/account-inventory/`, the only directory the
  script writes to.

## Sources measured

| What | Where it came from | Figure |
| --- | --- | --- |
| AWS service models | botocore 1.44.19, read from an installed copy on disk (`botocore/data`) | 456 services, 20,756 operations |
| AWS listing calls | the same models, by the rule of R2 | 2,692 operations in 383 services; 175 of them in services with one global endpoint |
| AWS regions | the same data, partition `aws` | 34 regions: 17 enabled by default, 17 opt-in |
| AWS calls per sweep | operations × regions | about 39,100 over the 17 default regions (42,964 if every regional call is tried in every one); each further region switched on adds about 2,500 |
| Paging | the same models | 1,837 of the 2,692 have a paging description; 391 more carry a continuation token with none |
| Answers that can hold secrets | shapes the models mark `sensitive` | 217 of the 2,692 |
| Google API descriptions | the 315 preferred documents of Google's public discovery directory | 13,189 methods; 2,368 named `list` or `aggregatedList`, all but one of them HTTP GET |
| Google listing calls | a strict filter over those documents (R3) | 872 in 145 APIs: a floor, the catalogue build gives the exact figure |
| Cost Explorer price | AWS's pricing page | $0.01 for each request |
| S3 request price | AWS's pricing page | GET requests $0.0004 per 1,000 |

## R1. Language and dependencies

**Decision**: Python 3.12 or later, run with `uv`. The AWS side uses
`botocore` alone (its clients, its service models, its paging and its
sign-in for an SSO profile); `boto3` adds nothing the script needs. The
Google side uses `google-auth` with its `requests` transport and plain
HTTP GET requests built from the catalogue; no generated client
library. `PyYAML` reads the configuration's YAML. The development
group adds `pytest`, `ruff`, `pyright`, and
`google-api-python-client`, whose only use is the API descriptions it
ships, read offline when the catalogue is built.

The dependencies are declared in `scripts/pyproject.toml`, a project of
the script's own, with `scripts/uv.lock` beside it. `botocore` and
`google-api-python-client` are pinned to one exact version each,
because the catalogue is derived from the models they ship: the pin is
part of what a take is, and a take records it. Nothing is declared at
the repository's root: a `pyproject.toml` there already has a meaning
to the release's `Justfile` (an install form for the system's own
command), and the root's files are not this specification's to shape.

The virtual environment is kept outside the tree
(`UV_PROJECT_ENVIRONMENT` under the user's cache directory, set by the
launcher and by the script's own `just` recipes). `just config-drift`
and `just full-test` copy the whole tree except `.git`, `generated/`,
`_private/` and the provider cache; an environment inside `scripts/`
would add some hundreds of megabytes to every such copy.

The command is `scripts/inventory`, a short POSIX `sh` launcher that
runs `uv run --no-sync --quiet --project scripts python -m
account_inventory "$@"`. It installs nothing when it runs: a missing
environment is a refusal that names `just scripts/init`.

**Rationale**:

- The AWS command-line tool is generated from botocore's service
  models, so reading the models is reading what the tool offers
  (FR-002) with no parsing of help text. The models also say, for each
  operation, which inputs are required, how it pages, and which parts
  of an answer are sensitive.
- 39,000 calls made by starting the `aws` program 39,000 times would
  take hours on process start-up alone, and a shell could not tell an
  expired session from a refusal with any certainty (FR-018).
- A session that expires mid-sweep (FR-018), throttling, paging and
  the fixed error table of R5 all need structured errors, which the
  libraries give and the command-line tools print as text.
- The Google side needs only GET requests. A generic sender that can
  send nothing but GET is itself the proof that it reads (R3).

**Alternatives considered**:

- *Shell over `aws` and `gcloud`*: rejected for the reasons above, and
  because `gcloud` list commands are written by hand per service and
  cover fewer kinds than the APIs behind them.
- *`boto3`*: a wrapper over botocore; one more pinned package for no
  gain.
- *`google-api-python-client` at run time*: it would build a client
  class per API from the same descriptions. The script needs the path
  and the parameters of each list method, which the committed
  catalogue already holds.
- *Inline script metadata (PEP 723) in one file*: no lock file to
  commit, but no place for tests, data files and several modules.
- *The system's own environment*: the script would then depend on the
  release's dependencies and move with every `just take`. The
  specification says the inventory needs no release of the system.

**Open point for implementation**: `scripts/uv.lock` is scanned by the
public-safe gate like any file. Its soft rule refuses a run of 40 or
more base64 characters holding upper case, lower case and a digit; a
wheel's address under `files.pythonhosted.org/packages/…/` is such a
run when the file's name carries a capital letter. If the lock trips
the rule, the remedy is an allowance by decision in `cfg/_config.yml`
(`public_safe.allow`, a `path:` entry with its reason), which
Principle V provides for; it is never a bypass of the hook.

## R2. Which AWS calls are "every read-only listing call that needs no input"

**Decision**: the catalogue is derived by rule from the pinned
botocore's service models and committed as
`scripts/account_inventory/data/aws-catalogue.json`. A fast test
derives it again and fails when the committed file differs. The rule:

1. **Named as a reading**: the operation's name starts with `List`,
   `Describe` or `Get`.
2. **Needs no input**: its input shape has no required member (or it
   has no input).
3. **Proven read-only**: every IAM action the operation is authorised
   by has the access level List or Read. The proof is AWS's own
   machine-readable Service Authorization Reference
   (`https://servicereference.us-east-1.amazonaws.com/`): each
   service's document lists its actions with the properties `IsList`,
   `IsWrite`, `IsPermissionManagement` and `IsTaggingOnly`, and, for
   many services, each operation's `AuthorizedActions`. An operation
   passes when every action it maps to has `IsWrite`,
   `IsPermissionManagement` and `IsTaggingOnly` all false. Where a
   service gives no operation mapping, the action of the same name
   under the service's prefix is used (the reference's `mapping.json`
   gives the prefix for each SDK service name).
4. **Not on the not-a-listing list**: an operation that passes 1 to 3
   but hands out credentials or makes something up is left out by
   name, with the reason: the STS operations that return credentials
   (`GetSessionToken` and its like), `ecr:GetAuthorizationToken` and
   `ecr-public:GetAuthorizationToken`,
   `secretsmanager:GetRandomPassword`, `iot:GetRegistrationCode`.
   They list nothing, so leaving them out leaves nothing unread.
5. **Not on the would-bill list**: an operation whose service prices
   the request itself is kept in the catalogue but is not sent; its
   outcome is unread, reason "would bill" (FR-002), until the
   operator's decision allows it.

An operation that passes 1 and 2 and cannot be proven by 3 (the
reference has no action for it) is kept in the catalogue and is not
sent: its outcome is unread, reason "not proven read-only". An
override line may map it to its action by hand, with the page that
says so; nothing is assumed.

A second guard stands at run time: the guarded sender (a hook on
botocore's request path) refuses every AWS request that is not on one
of four allow-lists, and writes each request it lets through, with
the name of its list, as one line of the take's `requests.jsonl`
(contracts/files.md):

| Allow-list | What it holds | Who sends through it |
| --- | --- | --- |
| `catalogue` | the committed catalogue's operations whose `send` is `yes`, and the `would-bill` ones the decisions file allows by name | the sweep |
| `state-files` | `s3:GetObject` on exactly the buckets and keys the records name, and the same read with `IfNoneMatch` for the entity-tag re-check at the end (R6) | `records.py` |
| `audit-record` | `cloudtrail:LookupEvents`, alone (R13, D10) | `proof`, and nothing else |
| `session-probe` | `sts:GetCallerIdentity` and the region read (`account:ListRegions`, `ec2:DescribeRegions` with `AllRegions=true`) | the start-of-take probe, the probe while the sweep waits for a session (R5), and the region read (R4) |

For Google Cloud, the Service Usage list of enabled services is the
probe; like every Google request it is a GET, sent by the GET-only
sender and written to `requests.jsonl` the same way. The script holds
no code path that could send anything else, and a fast test proves
each refusal.

**The would-bill list** is
`scripts/account_inventory/data/would-bill.yaml`. A call enters it
when the service's public pricing page prices that API request,
whether or not a monthly free allowance might cover it: the script
cannot see the bill, and the AWS account's bill is shared. Each entry
carries the price, the page and the date the page was read. Seeded
with:

| Calls | Price | Read |
| --- | --- | --- |
| Cost Explorer, all 8 listing calls (`ce:*`) | $0.01 for each request | verified 2026-12-11 |
| `s3:ListBuckets`, `s3:ListDirectoryBuckets` | S3 prices list requests per 1,000 | rate to confirm at implementation |
| The S3 GET of each state file (R6; not a listing call) | $0.0004 per 1,000 | verified 2026-12-11 |
| Listing calls of KMS, Secrets Manager, SQS, SNS, CloudWatch (the metric and dashboard calls) and the Glue Data Catalog | priced per request beyond a monthly allowance | on the list for certain (the operator's decision C3 at the analysis); each entry carries its page and date |
| `storage.buckets.list`, `storage.projects.hmacKeys.list` (Google) | Cloud Storage prices list operations as Class A | rate to confirm at implementation |

**The rest of the list, by rule** (decision C3). Beyond the seeded
entries, the list is derived once by the implementer (task T089) from
AWS's public Price List bulk offer files, which need no account: a
catalogue service whose offer has a priced usage type for API
requests (a product for requests whose price per unit is above zero)
enters the list, with the offer file as its source and the date it
was read. The pricing pages of the Google services in the catalogue
are read the same way. A catalogue service that prices no request
gets a reasoned line `not priced per request`, with its source and
date. An offline fast test over the committed tables fails when a
catalogue service has neither a would-bill entry nor such a line, so
a service added by a new botocore or a new API description cannot
pass unpriced and unlooked-at. The network is used once, by the
implementer; the test never uses it.

A take names the digest of the list it used (FR-002).

**What an answer's items are.** A literal reading (every item of every
answer is a resource) cannot be built: `ec2:DescribeImages` with no
input lists every public machine image in the region,
`ec2:DescribeSpotPriceHistory` lists ninety days of prices, and two
takes minutes apart would never list the same things (SC-001). So each
call has one **answer kind**, held in
`scripts/account_inventory/data/aws-overrides.yaml`:

| Answer kind | What the script does | Example |
| --- | --- | --- |
| `resources` (the default) | reads every page; each item is a resource | `ec2:DescribeVolumes` |
| `scoped` | as `resources`, with the optional parameter that limits the answer to this account | `ec2:DescribeImages` with `Owners=self`; `ec2:DescribeSnapshots` with `OwnerIds=self`; `iam:ListPolicies` with `Scope=Local` |
| `offerings` | reads the first page only, to prove the call answers; no resource | `ec2:DescribeInstanceTypes` |
| `history` | first page only; no resource | `ec2:DescribeSpotPriceHistory`, event and finding lists |
| `view` | first page only; no resource; names the call that lists the things it reports on | `ec2:DescribeInstanceStatus` |
| `caller` | made once; describes the signed-in identity, not the account | `iam:GetUser` |
| `tags` | reads every page; each item is joined to the resources by its ARN (R7) and is never a resource itself | `tag:GetResources` (the operator's decision C4 at the analysis) |
| `setting` | an answer with no list in it: kept whole, compared, never classified | `ec2:GetEbsEncryptionByDefault` |

`setting` is decided by rule (the answer's shape has no top-level
list: 304 of the 2,692). Every other entry that is not `resources` is
one explicit line with its reason. Three things keep the table from
being a list chosen by hand in the sense FR-002 forbids:

- The default is the widest: a call nobody has looked at lists
  resources.
- A **size tripwire**: a `resources` call that returns more than
  10,000 items in one region is stopped and named unread, reason
  "oversized: review its answer kind". Nothing floods the inventory
  unnoticed, and nothing is dropped unnoticed.
- The **same-twice test** (SC-001): a call whose answers differ between
  two takes with nothing changed is, on that evidence, not listing
  things that stand; it is reviewed. A difference that is a change
  made in the account between the two takes (other work's, in a
  shared account) is not that, and asks for no review (SC-001 as
  clarified on 2026-12-16).

As a first sieve, 344 operation names match the words that usually
mark offerings, histories and views (`Offerings`, `History`, `Events`,
`Status`, `Types`, `Versions`, `Limits`, and the like), and 59 have an
optional owner or scope parameter. Each is confirmed against its API
reference before it gets a line.

This table is **YOUR DECISION D2** in [plan.md](plan.md).

**Paging**: botocore's own paging description is used where the model
has one (1,837 operations). Where the answer carries a continuation
token and the model describes no paging (391), the script follows the
token by the member names the model gives. An answer that says there
is more, and whose continuation the script cannot follow, is unread,
reason "truncated": a partial answer is never taken for a whole one.

**Secrets in answers**: 217 of the calls can return a value the model
marks `sensitive` (a function's environment, a launch template's user
data). The inventory needs to know that such a value changed, never
what it is. Before anything is written, every value whose shape is
marked `sensitive`, and every member whose name matches a short list
(`password`, `secret`, `token`, `userdata`, `credential`,
`privatekey`), is replaced by a keyed digest. The key is a random file
in the store, so the digests mean nothing outside it. A call that has
a parameter to withhold secrets is sent with it
(`glue:GetConnections` with `HidePassword=true`).

**How many calls**: about 39,100 over the 17 default regions, plus the
pages after the first; about 2,500 more for each opt-in region the
account has switched on.

**Rationale**: the operator's answer was "every listing call". The
models are where the command-line tool's calls come from, so the rule
reads them all and chooses none. The proof of "read-only" comes from
AWS, not from the operation's name.

**Alternatives considered**:

- *The name alone as proof*: `Get` and `List` operations exist that
  return credentials or create what they return.
- *Cloud Control (`cloudcontrol:ListResources` per resource type)*:
  gives true resources in one shape, but every call needs a type name
  as input, many types need a parent, and it covers fewer kinds than
  the services' own calls. The operator's answer chose the listing
  calls.
- *AWS Resource Explorer, AWS Config's discovered resources*: both
  need something switched on (FR-001).
- *The Resource Groups Tagging API alone*: lists only what was ever
  tagged. It is in the catalogue as one of the calls, and R7 uses its
  answer to read tags the other calls do not return.
- *A read-only permission set enforced by IAM*: stronger than any
  guard in the script, when the operator has one.

**Which AWS sign-in a take uses (decision D5, answered B)**: a
read-only sign-in the operator already holds, such as a read-only
permission set in the AWS sign-in portal, named by its profile in
`decisions.yaml` (the `profile` of the account's entry under
`settings.aws.accounts`; until 2026-12-16 one flat key,
`settings.aws_profile`); when the entry names none,
the profile the runtime declares. No identity is made for the
inventory (the spec's Credentials edge case). The script's own guards
stay on either way: the account then enforces what the script
promises, and the script still refuses everything outside its
catalogue. A call the read-only sign-in is refused is unread, reason
`access-refused`, like any other refusal. The take records which
profile it used (by name, in `_private/`) and that the session's
account is the declared one (exit 7 if not). The state-file reads
(R6) use the same rule: the decisions file's profile when set,
otherwise the one `state-locations.yaml` gives.

The AWS sign-in itself makes requests the guarded sender does not see
(botocore asking the sign-in portal for the role's credentials, and
renewing its token), and botocore writes its own credential caches on
disk. They are the sign-in's, not the script's: the counterpart of
the Google token refresh (R3), and a named limit of the proof (R13).

## R3. The same for Google Cloud

**Decision**: the catalogue is derived by rule from the API
descriptions (discovery documents) that the pinned
`google-api-python-client` ships, and committed as
`scripts/account_inventory/data/gcp-catalogue.json`. The rule:

1. The method is named `list` or `aggregatedList`.
2. Its HTTP method is GET.
3. Its path needs nothing beyond the project and, at most, one
   location: `project`, a `parent` or `name` of the form
   `projects/<project>` or `projects/<project>/locations/<location>`,
   a `region`, or a `zone`.
4. It has no required query parameter: no parameter whose `location`
   is `query` carries `required: true` in the description (the
   analysis's finding C6), except one named `project` or `projectId`,
   which is the project and is filled with the configuration's
   project id (the operator's decision A of 2026-12-12; in the pinned
   descriptions only `storage.buckets.list` needs it).
5. Every stable version of each API is read (`v1`, `v2`); an API with
   no stable version is read at its newest. Kinds that exist only in
   an API's beta are a named limit of the take.

For each collection the widest method is used: `aggregatedList` where
there is one (one call covers every region and zone), else `list` with
the location wildcard `-` where the API accepts it, else `list` once
for each location the service's own `locations.list` returns.

**Where the wildcard is refused** (T114, found in the walk). Some APIs
take a location in the path and refuse the wildcard: asked with `-`
they answer `HTTP 400`, `INVALID_ARGUMENT`. Five of the catalogue's
calls belong to APIs that have the one location `global`: IAM's
workload identity pools and its OAuth clients, Cloud Logging's log
scopes, Dataplex's data domains and Network Management's monitoring
providers. Each has a `location: "global"` line in
`gcp-overrides.yaml`, written after the call was asked both ways (it
refused `-` and answered for `global`); the catalogue entry carries
the location, and the sweep sends the call there, once, as the pair at
`global`. The workload identity pools are a kind this configuration
uses (`bootstrap.yaml` names the pool its CI signs in through), so
until then the take could not see a resource the configuration depends
on. The last step of the rule above, a call listed once for each
location of its service's `locations.list`, is not built: a call whose
API refuses the wildcard and has several locations is unread, reason
`unknown-answer`, with `HTTP 400` kept as what the cloud said. Like
every other unread call it waits for the operator's decision only
when it is on the table of calls that ask (R15); otherwise it is
reported.

The proof of read-only is the sender: it can send GET and nothing
else. The one request that is not a GET is the token refresh that
`google-auth` makes to Google's sign-in service, which is not a call
to the project; `google-auth` may also rewrite its own credential
file on disk. Both are the sign-in's, not the script's, like the AWS
sign-in's own requests and caches (R2), and both are a named limit
of the proof (R13).

**Which sign-in** (T112, the operator's word "read Google as me",
2026-12-15): the access token in the environment's
`GOOGLE_OAUTH_ACCESS_TOKEN` when the environment has that variable,
else the application-default sign-in.

- *What the walk found.* The application-default sign-in of the
  operator's local machine was one that acts as a service account,
  the one `generated/bootstrap/README.md` tells the operator to set
  aside for an apply, with this same variable. That account can read
  almost nothing of the project. Being a sign-in that takes its
  scopes from the asker, it was also held to the scope the transport
  asks for, `cloud-platform.read-only`, which 61 of the catalogue's
  913 Google calls accept. Nearly every Google call of the walk's
  takes came back refused.
- *The token.* The operator's own (`gcloud auth print-access-token`)
  reads as the operator does. It is used as it stands: `google-auth`
  has nothing to renew it with, so the token refresh named above is
  not made at all, and the script's only requests to Google are its
  GETs.
- *What it does not change.* Such a token can write, as the operator
  can. What keeps the take read-only is the sender, as before; no
  scope and no role is relied on for it.
- *Its life.* About an hour, and a take is about half of one. A take
  that outlives it waits for a session and ends unsettled, `session
  lost`. Each take box of the quickstart makes a new token.
- *A blank variable.* `VARIABLE="$(a command that failed)"` hands the
  script the variable set and blank. That is `no session: gcp`, not
  the application-default sign-in: a take that quietly read with the
  other sign-in would spend half an hour and leave Google Cloud
  unread.
- *Left as it was.* The scope the application-default sign-in is
  asked for. Widening it is a separate decision.

**Enabled services**: the take first asks Service Usage
(`GET serviceusage.googleapis.com/v1/projects/<number>/services`, with
`filter=state:ENABLED`, 200 to a page) which services the project has
enabled. For a service that is enabled, every call of its catalogue is
made. For one that is not, one call is made, and its answer
`SERVICE_DISABLED` (R5) is recorded as the reason for all of that
service's calls. Nothing is enabled (FR-001).

Every request carries the project as its quota project
(`x-goog-user-project`). Without it, a signed-in person's request may
be counted against a Google-owned project and answered
`SERVICE_DISABLED` for that project, which would be read as an empty
answer about the wrong project. R5's rule checks the consumer the
answer names. Asked with the project's id as the quota project,
Google names that consumer by the id (`projects/<project id>`), not
by the project's number (read on three services that are not enabled,
2026-12-15). The rule therefore knows this project by both, its
number and its id (T113).

**How many calls**: unknown until the catalogue is built. A strict
filter over the 315 preferred documents found 872 list methods in 145
APIs that need only the project and one location (117 the project
alone, 690 a location, 45 a region, 20 a zone; 163 of them Compute
Engine's, 53 of those aggregated). The catalogue build reads every
stable version, so its figure will be higher. Most of the project's
services are not enabled and cost one call each, so a sweep is
expected to be a few thousand calls; if every service were enabled
and none took the wildcard, the ceiling would be near 30,000.

**Rationale**: Google's own command-line tool is written over these
same APIs, service by service; the API descriptions list more kinds
than the tool has commands for. Reading the descriptions is the wider
reading of "every listing call the clouds' own command-line tools
offer", and the wider reading protects more.

**Alternatives considered**:

- *`gcloud … list` commands*: there is no machine-readable list of
  them, they differ in shape per service, and some offer to enable an
  API when it is off.
- *Cloud Asset Inventory*: not enabled on the project (FR-001).
- *A read-only OAuth scope*: a signed-in person's credentials cannot
  be narrowed to a scope that was not granted at sign-in.
- *Acting as the read-only CI account*: it holds one viewer role, so
  most kinds would be refused; and taking a token for it is a write to
  the sign-in service.

## R4. Regions

**Decision (AWS)**: the take asks the account for its regions and each
one's status: `account:ListRegions`, and `ec2:DescribeRegions` with
`AllRegions=true` as the second reading. Neither needs a required
input.

| Status | What the take does |
| --- | --- |
| `ENABLED_BY_DEFAULT`, `ENABLED` | every regional call of the catalogue is made there |
| `DISABLED` | no call is sent; every call there is answered and empty, reason "region not switched on", with the account's own status as the evidence |
| `ENABLING`, `DISABLING` | every call there is unread, reason "region changing"; re-take later |

A region the account lists that the pinned botocore does not know is
swept all the same: endpoints resolve by rule for any region name.

Services with one endpoint for the whole account (IAM, Route 53,
CloudFront, Organizations and the others the partition data marks)
are read once. A call on a regional endpoint whose answer is
account-wide (`s3:ListBuckets`) is marked `global` in the overrides
and read once. A resource whose ARN has an empty region is recorded
once, with no region.

**A limit the take states**: a region that was switched on, used, and
switched off again can still hold resources that bill, and they cannot
be read. AWS's account guide says so: disabling a region "does not
delete the resources in that Region and charges … continue". The
account's status cannot tell such a region from one never used. The
take lists every region it did not read for this reason.

**Decision (Google Cloud)**: regions and zones come from
`compute.regions.list` and `compute.zones.list`; each other service's
locations from its own `locations.list`. Aggregated lists and the
location wildcard cover every location in one call where they exist.
A list answer that names locations it could not reach leaves those
locations unread.

**What "could not reach" looks like** (T143, 2026-12-17). Google's
APIs do not agree on one field, and an answer read for one field
alone would count what it left out as empty. The script reads every
field the pinned API descriptions have for it: `unreachable`,
`unreachables`, `unreachableLocations`, `missingZones`,
`failedLocations` and `failedLocation`; a count of skipped profiles;
Compute Engine's own `warning`, of the whole answer or of one scope
of an aggregated list, with the code `UNREACHABLE`, `PARTIAL_SUCCESS`
or `LIST_OVERHEAD_QUOTA_EXCEED`; Cloud SQL's `warnings` with
`REGION_UNREACHABLE`; and the item `…/-` that Memorystore lists in
the place of a location it could not read. A test holds the list of
fields to the pinned descriptions, so that a new one fails it.

- Each place named so is unread, reason `unreachable-location`. When
  the place asked is itself named, or the answer names no place, the
  call is unread there and the items it did give are kept.
- A place the operator's list of regions left out is named by no
  unread line (below).
- A success whose body is not an object says nothing: it is
  `unknown-answer`, never an empty list; on a later page the list is
  `truncated`.
- The list of regions or of zones itself, when it says it is not
  whole, is not used: the project's regions are then unread, since
  the ones left out could not be named.

**Restricting the regions** (FR-002 as amended on 2026-12-16; R15):
the `regions` of each account's entry in the operator's settings
(`settings.<type>.accounts`) is laid over this reading of that
account. A region it leaves out is marked so in the take and gets no
call; it is neither read nor unread.

**Rationale**: a region that is off answers with the same error codes
as a bad sign-in (R5). Asking the account for the status first is the
cloud's own answer, taken once, in place of 2,500 guesses.

**Alternatives considered**: *sending every call to every region and
reading the errors* (cannot tell "off" from "signed out");
*botocore's region list alone* (it says which regions exist, not which
are on for this account).

## R5. The answers that mean "nothing can exist here", an expired session, and throttling

**Decision**: one committed table,
`scripts/account_inventory/data/outcomes.yaml`, maps each answer to an
outcome. Its one source is
[contracts/catalogue.md](contracts/catalogue.md), "`outcomes.yaml`:
the closed table": every reason, the answers that mean it, the
answers that are held and the ones that are retried are written there
and nowhere else (the analysis's finding A1). An answer that is not
in the table is unread, reason `unknown-answer`. Nothing is inferred
from wording, except in the rows that name a service's own documented
sentence.

What the table rests on:

- **Answered and empty** (FR-002) is always the cloud's own answer: a
  region the account lists as disabled (R4); an endpoint whose name
  does not resolve while a control name in the same region does (so
  the network is up), with botocore's partition data kept beside it
  as a second witness when it lists the service; a Google service's
  `locations.list` that does not list the location; an operation the
  service says it does not offer, on a call sent with no parameters;
  a subscription the account lacks; a service not enabled.
- **A Google HTTP 404** on a method's path at the API's own host is
  unread, reason `unknown-answer`, with `HTTP 404` kept as what the
  cloud said. Google gives no code that means only "not offered
  here", so it has no reason of its own (A1).
- **`SERVICE_DISABLED`** counts as empty only when its
  `metadata.consumer` is this project, named by its number or by its
  id (T113: Google names it by the id the request gave as its quota
  project, and a rule that knew the number alone filed every call of
  a service that is not enabled as unread). An answer that carries no
  `metadata.consumer` is read by its documented sentence, "in project
  <number or id>", the same way. One that names any other consumer
  is unread, reason `quota-project`: it is about the sign-in, not
  about this project (R3).

**A limit the take states** (already in the specification): a Google
service disabled by force while it held resources cannot be read.

**An expired session** (FR-018). The call is held, the sweep pauses,
and the session is probed; which answers are held is the closed
table's. An answer that a bad token also gives
(`UnrecognizedClientException`, `InvalidClientTokenId`, `AuthFailure`
in a region that is on) is only suspected: the script asks
`sts:GetCallerIdentity`; if that fails, the session is gone; if it
answers, the call is tried once more and a second refusal is unread,
reason `credentials-refused-here`.

The probe is `sts:GetCallerIdentity` for AWS, through the guarded
sender's `session-probe` allow-list (R2), and the Service Usage list
for Google, once a minute, each time with a fresh reading of the
sign-in cache on disk. When the probe answers, the held calls are sent
again; they never count as unread. When the wait runs out (30 minutes
unless `--session-wait` says otherwise) the take stops and is
unsettled, reason "session lost". The script never signs in for the
operator.

**This machine's network** (T111, the operator's word "network option
A but wait for up to 60 minutes", 2026-12-15): an endpoint not reached
at all (botocore's `EndpointConnectionError`, requests'
`ConnectionError`) while a control name is not reached either (a
connection to port 443 of the region's STS endpoint, us-east-1's for
what belongs to no region, or of `www.googleapis.com`; nothing is sent
on it) is no answer of the cloud's: the sweep waits as for a session,
the control name tried once a minute (`waiting for the network: …`),
and sends the call again when it is reached; the call never counts as
unread because of the loss. When the wait runs out (60 minutes unless
`--network-wait` says otherwise) the take stops, unsettled, reason
"network lost". Before T111 such a call was unread, reason
`unknown-answer`, and a take could settle with a loss of the network
inside it (the walk's take `20261214T204843Z`).

**Throttling**: botocore's standard retry mode for AWS, and for Google
the codes the closed table lists; HTTP 500 and 503 are retried as
passing faults. A call still throttled after its retries is put back
once, to be tried alone when the sweep is otherwise done; if it fails
again it is unread, reason "throttled" (FR-002).

**Everything else is unread**: a refusal, a time-out, an error the
table does not hold.

**Rationale**: the specification makes "empty" a claim about what the
cloud said. A closed table keeps the claim checkable: every "answered
and empty" in a take points at a row.

**Alternatives considered**: *reading the error's sentence in general*
(sentences change; a refusal can be worded like an absence);
*counting every refusal in a default region as "service not
enabled"* (a true refusal would hide a kind that holds resources).

## R6. Reading the records

**Decision**:

- **`meta-state/`** is read from the working tree at the commit the
  take records. A small committed map,
  `scripts/account_inventory/data/record-fields.yaml`, says which
  fields of which file name a cloud resource, and in which of two
  senses:
  - **made**: the system made it and its record stands (a build in
    `lineage.yaml`, an instance's current generation in
    `instance-state.yaml`, a storage in `storage.yaml` and
    `storage-state.yaml` whose state is not destroyed);
  - **used**: a fact the system recorded about something it uses
    (the networks and subnets in `runtime-facts.yaml`).

  The map also holds, as **made**, every key `state-locations.yaml`
  names and the bootstrap root's `backend` block in
  `generated/bootstrap/providers.tf`: each state file is a record of
  itself (the operator's decision C1b at the analysis, below).

  Only "made" counts as a record for "this configuration's, recorded".
  "Used" is evidence for "shared, kept" (R7). Getting this wrong would
  put the account's shared networking on the teardown list, so the map
  has a test for each file. What a file means is the system's own
  documents; the map names fields and nothing more.
- **The OpenTofu state files** `meta-state/state-locations.yaml` names
  are each read with one S3 `GetObject` on the bucket and key the file
  gives, under the profile and region it gives. This is the answer to
  "which is safer": `GetObject`, never `tofu state pull`. The state
  object is read as it stands; the lock object beside it
  (`<key>.tflock`) is neither read nor written; no `tofu` runs, so no
  backend is initialised and nothing is written into the tree or the
  mirror. The Google Cloud family's state is in the same bucket, so it
  needs the AWS session too. The read goes through the guarded
  sender's `state-files` allow-list (R2).
- **A state file is itself a record** (decision C1b). Each state file
  `state-locations.yaml` names, and the bootstrap root's, enters the
  inventory as a resource when its `GetObject` read answers: kind
  `aws:s3:GetObject:state-file`, identified by the object's ARN, with
  no region, `seen_by` `state-file read`, and its `record_ref` the
  `state-locations.yaml` key or the bootstrap `backend` block, in the
  sense `made`. No listing call lists it (listing a bucket's objects
  needs the bucket as input), so this read is how it is found. Being
  on the foundation list as well (R7), each state file is "this
  configuration's foundation, kept". A state file whose read does not
  answer is unread, as below, and is not a resource of the take.
- A state file is parsed in memory and never written to disk. From
  each resource whose provider is the AWS or the Google provider the
  script keeps its mode (`managed` or `data`), type, address, and the
  identifying attributes on a short list (`id`, `arn`, `self_link`,
  `name`, `bucket`). Every other attribute is dropped. A `managed`
  resource is a record in the sense "made"; a `data` resource is
  something the root reads and does not create, in the sense "used",
  evidence for "shared, kept". So the Google identity pool, its
  provider, the read service account, and the AWS OIDC provider when a
  root reads it as a data source, are "shared, kept" (decision C1b),
  while the CI sign-in roles the bootstrap root makes stay "this
  configuration's foundation, kept" (decision D4).
- **The identity root's objects are skipped**: resources of any other
  provider (Okta, Okta Privileged Access) are counted and dropped
  unread. Their attributes, which include enrollment tokens, never
  reach the store.
- A state file that cannot be read (refused, missing) is unread
  (FR-006, FR-004), reason `state-file-unread`, and the operator
  decides it by an `unread` decision naming it by `resource:` (C1a,
  widened after the analysis); accepting it makes nothing it would
  have recorded "recorded". A state file read at the start is checked again at
  the end by its entity tag (the same read with `IfNoneMatch`); one
  that moved marks the take unsettled, reason "records moved".
- **The S3 reads bill** ($0.0004 per 1,000 GET requests: about twenty
  requests a take, each state file's read and its re-check at the
  end, about $0.000008; the analysis's finding F13). FR-002's rule
  about billing calls is about listing calls, and FR-006 requires
  these reads. The script still does not
  assume: the state files are read only when the decisions file
  allows them (`allow: state-files`), and are unread, reason "would
  bill", when it does not. **YOUR DECISION D3**.
- **The bootstrap root's state** is not named by
  `state-locations.yaml`; its place is in the committed emission
  (`generated/bootstrap/providers.tf`, the `backend` block). The roles
  CI signs in with are recorded there and nowhere else. Whether it is
  read as a record is **YOUR DECISION D4**; the default is to read it.
- **Named but not listed**: a record can name something no listing
  call lists (a state object in a bucket, a mount target, a role's
  inline policy: each needs its parent as input). Such a thing enters
  the inventory from the record, marked "record only", with its parent
  where an attribute names one. It counts as unread, reason
  `record-only`, until the operator decides by an `unread` decision
  that names it by `resource:` (the operator's decision C1a at the
  analysis; contracts/files.md) (FR-004, FR-006). A recorded resource
  of a kind that is listed, and is not found, is a finding (FR-006)
  and counts the same way, reason `recorded-not-found`. (Amended on
  2026-12-16, R15: `record-only` asks for nothing;
  `recorded-not-found` still asks.)
- **Which of the two a missing resource is** (T140, 2026-12-17) is
  read from every value its record holds, not from its ARN or self
  link alone: the form of any of them can say which call lists it
  (an instance's id, a security group's id), where the field or the
  Terraform type can name that call's kind, or has no line of its own
  (T158, reading AG). When none does, the
  Terraform type or the field says it (a storage bucket's name, a
  firewall rule's, a service account's). Only what no call lists is
  `record-only`: a storage by its key, a role's inline policy, a
  mount target, a security group rule.
- **An instance already terminated is gone** (T164, 2026-12-17). AWS
  goes on listing a terminated EC2 instance for about an hour; the
  take leaves it out of the resources, as it will be an hour later,
  and keeps it in the call's answer, so the call is still
  `answered`. A recorded instance terminated is then
  `recorded-not-found` at once, and an old generation of ours that
  still carries the mark asks nothing. Every other state is a
  resource (a stopped machine bills for its volumes), and so is every
  Google Cloud instance: its `TERMINATED` is a stopped machine.
- **A name is not an identity** (T139, 2026-12-17; the operator's
  answer). A record joins a resource by its identifier: the ARN, the
  self link, the id, or the last part of an identifier that only one
  resource of the kind in the place can have. Names that many can
  share (a Name tag; a disk's name, in each zone) are not that. Nor is
  a name that looks like an id: the id AWS gives once counts as one
  where it ends an ARN of EC2 or EFS, whose types end in an id but for
  four (AWS's Service Authorization Reference: `group`, `key-pair`,
  `placement-group`, `role`), and nowhere else. A Google Cloud disk
  called `data-20261201` has the form of one and is a name (T158), and
  so is an AWS role's or bucket's name of that form: the form says
  which kind a value names only where its field can name that kind,
  or has no line of its own (reading AG). By
  name alone a record joins a resource only when the resource carries
  this configuration's mark **and** the record holds no identifier of
  its own. Every other resource of the name has the record's reference
  in a third sense, `named`: rule 5 proposes it and the operator is
  asked; it is never "recorded", and the record's own resource is
  still looked for, and is `recorded-not-found` when it is gone.
  Before, a volume of another project whose Name tag was a storage's
  name was "recorded", and so was on the teardown list, and it hid
  that the real one was gone.

**Rationale**: one request for one object cannot take a lock, write a
lock file, migrate a state format or create a `.terraform/` directory.
The state files hold the identifiers the cloud itself uses, which is
what matching needs.

**Alternatives considered**:

- *`tofu state pull`*: needs an initialised root (the mirror, a
  provider download, a backend), and runs code whose side effects
  this specification would then have to prove absent.
- *`just state-query --json`*: the release's own reading of its
  records, but it covers only images, storages and groups, and writes
  a report into `generated/`.
- *Scanning every value in `meta-state/` for something that looks like
  an identifier*: cannot tell "made" from "used".

## R7. Classification rules for the five classes

**Decision**: the rules run in this order; the first that settles a
resource gives its class and its one line of evidence.

| # | Rule | Class | Evidence line names |
| --- | --- | --- | --- |
| 1 | A record in the sense "made" names it (R6), and it is on the foundation list | this configuration's foundation, kept | the record, and the need |
| 2 | A record in the sense "made" names it | this configuration's, recorded | the record |
| 3 | The declarations name it and do not create it | shared, kept | "the configuration", and the file and field |
| 4 | The operator's list of shared things names it | shared, kept | "the operator's list", and the entry |
| 5 | It carries this configuration's mark, or a name this configuration gives, and no record names it, or a record gives only its name (R6, `named`) | proposed: this configuration's, unrecorded | the mark or the name |
| 6 | It is a part of another resource and nothing above settled it | its parent's class | "part of" and the parent |
| 7 | Nothing links it to this configuration | not this configuration's | what was looked for and not found, and that its marks were not readable when they were not (C2) |

**The mark** is the tag or label `csis_config` whose value is this
configuration's id: the `id` of `cfg/_config.yml`, lower-cased, every
character outside `a-z`, `0-9`, `_` and `-` replaced by `-`, cut to 63
characters. That is the system's own rule (`configuration_tag()` in
its `lineage` module; the contract's `CONFIG_TAG`), and the AWS family
and the Google Cloud family both put the result on what they make:
the machine images (with the other `csis_` tags: series, parent, run,
fingerprint), the instances, the volumes, disks, filesystems and
buckets, and the instance root's security group. As a check on the
script's own arithmetic, `classify` refuses when recorded resources
carry a `csis_config` and none of them carries the value it computed.

Tags are read from the resource's own answer where it has them, and
otherwise by joining the Resource Groups Tagging API's answer on the
ARN. `tag:GetResources` is one of the catalogue's calls, of the
answer kind `tags` (the operator's decision C4 at the analysis): every
page of it is read in each region, each item is joined by its ARN to
the resource the other calls listed, and no item of it is ever a
resource itself; it plays no part in reading which call gives a
resource its kind. A complete Tagging API answer (every page read, in
that region) that does not hold a resource's ARN counts as "no mark"
for that resource. A resource whose marks are not readable (its own
answer has none, and the Tagging API answer for its region was not
read whole) is not held for the operator: unless a rule above rule 7
settles it, it falls to rule 7, "not this configuration's", and its
evidence notes that its marks were not readable (the operator's
decision C2 at the analysis).

**A name this configuration gives** is an exact name from its
declarations or records: a declared instance, storage or image
series; a recorded hostname or build name; the system's build-name
form for a declared series. No other pattern is matched.

**Rule 5 only proposes.** SC-002 allows no resource to be "this
configuration's" without a record or the operator's decision behind
it, so a mark or a name places nothing by itself: the resource is
listed for the operator, counts as unclassified in the check, and is
treated as "not this configuration's" (FR-005) by everything else
until a decision in the decisions file places it. The same holds for
every case the evidence cannot settle:

- it carries another configuration's `csis_config` (what a live proof
  left behind);
- it carries other `csis_` tags and no `csis_config` (made before the
  tag existed);
- two rules disagree: a record names it and the operator's list calls
  it shared; a record names it and it carries another configuration's
  mark; its parents have different classes.

**What the declarations name but do not create** (rule 3) is read
from, and only from:

- [cfg/runtime-builders.yml](../../cfg/runtime-builders.yml), for the
  two runtimes that are places: the network, the subnets, the security
  groups it lists as existing, the session instance profile, the
  service account the machines run as;
- the state backends in `cfg/` that a root is bound to: the bucket;
- [bootstrap.yaml](../../bootstrap.yaml): everything a wanted section
  names;
- `meta-state/runtime-facts.yaml` and every `data` resource in a state
  file (R6, "used").

**The foundation test** ("needed to run at all", FR-016) is a list
derived from two places and from nothing else: what a wanted section
of `bootstrap.yaml` names (the CI sign-in roles, the identity
provider, the pool and its provider, the read account), and the state
objects themselves (every key `state-locations.yaml` names, and the
bootstrap root's). A resource is foundation when it is on that list
**and** a record in the sense "made" names it. One that is on the list
and that no record names is "shared, kept" by rule 3: it is kept
either way, and the evidence says which. So (decision C1b): the state
files, each a `made` record of itself found by its read (R6), are
foundation; the CI sign-in roles the bootstrap root makes are
foundation (D4); and what a state file only reads as a `data` source
(the Google identity pool and its provider, the read service account,
the AWS OIDC provider when it is read so) is "used", recorded as made
by no record, and so "shared, kept".

**The operator's list** (rule 4) matches exactly: by the resource's
identifier, or by a kind and a name. The script guesses at neither
source (FR-014). An identifier is matched in each whole form it has
(T153, 2026-12-17): the take holds an ARN for some kinds and the bare
id for others, and the operator need not know which. A bare name that
several kinds could bear is not one of those forms, also when it
looks like an id (T158).

**Things inside things** (rule 6, FR-003): a committed table,
`scripts/account_inventory/data/parents.yaml`, says which field of
which kind names its parent (a volume's attachment names its
instance; a network interface's attachment names its instance; a
machine image's block devices name its snapshots; a disk's `users`
name its instance). Every resource carries its parent. A part with no
evidence of its own takes its parent's class, so that the teardown
removes the whole of a thing; a part with evidence of its own keeps
it, so that it removes nothing of a neighbour. (A part of several is
the exception, below.)

A part can have several parents: a volume attached to two instances, a
snapshot behind two images. Every one is kept, sorted, and rule 6
reads them all (T141, 2026-12-17). When they have different classes,
or one is approved for teardown and another is not, the part is left
to the operator, and an approval of it needs every parent to be on the
teardown list: removing it would take a part from the one that stays.
That holds whatever evidence the part has of its own (T151,
2026-12-17, the operator's answer): the mark or a record says who made
it, not who uses it. A marked part is refused approval, and a recorded
one is left to the operator, when a parent is classified and off the
list. A refusal stops the run before `to-decide.yaml` is written, so
it must not come while a parent still asks: the part then waits with
the parent (found by a review of the change on the day it was built).
A parent the items name and the take did not see is one that is not on
the list, and the part asks. It matters only there: when the parents
that were seen are off the list, the part follows them and nothing is
asked. A re-take works out a part's class again from its parents as
they now are, so that a part never stays on the list after its parent
has left it (T138).

A part usually names its parent by the parent's identifier. Where it
names it by another field, the table's line says which (`named_by`),
and the two are matched within one place and one region: an AWS
security group rule names its group by the group's id, while the
group's identifier in the take is its ARN. Until 2026-12-16 the
table had no line for rules, so a rule never took its group's class
(R15).

**What the bootstrap root makes is foundation** (rule 1, FR-016;
mended on 2026-12-16). The foundation list names what
`bootstrap.yaml`'s sections need. A resource whose record is the
bootstrap root's own state file is foundation too, with the need
"the bootstrap root makes it": the root makes what the system needs
before it can run at all (the sign-in provider and its roles'
parts), and removing a part of it removes the way in. Before the
mend, parts the bootstrap root made that the foundation list did not
name one by one were counted as "recorded", and so stood on the
teardown list.

**Only what this configuration made reaches the teardown list**
(FR-009 as amended on 2026-12-16; SC-007; R15). Rules 1 to 7 never
put another's resource there: "recorded" needs a record in the sense
"made". The one way round them was the operator's own `place`
decision with `teardown: approved`. That decision is now refused
unless the resource has a record in the sense "made", carries this
configuration's mark, or is a part of a resource that is on the list
and is itself shown to have been made (found by repeating the search
until nothing more is shown, so that a part of an approved part
counts). The older `csis_` tags without `csis_config` show nothing:
any configuration's run writes them. Since 2026-12-17 it is refused
as well for what rule 1 or rule 3 settles, whatever shows that it was
made: the foundation and what the declarations name are kept (T144;
the operator's answer). So is what the operator's own list names
(T150): two of the operator's files then say opposite things, and the
one that deletes nothing holds.

A storage's key in `meta-state/` is the name the configuration gives
it, not the cloud's: it joins a bucket of that name only when the
bucket carries this configuration's mark (T152). Both real buckets
are joined by their own names, which the records hold as well.

**Kinds the system never makes** are classified like any other; that
the system never makes the kind is written into rule 7's evidence.

**Rationale**: the order puts the strongest evidence first (the
system's own records), then what the configuration says in writing,
then what the operator says in writing, and lets a tag or a name do no
more than raise a question. That is the reading under which nothing
of another project's can reach the teardown list.

**Alternatives considered**: *the mark alone decides* (the mark can be
copied, and older things lack it); *name patterns* (a guess);
*placing by creation date or by creator* (kept as facts, used as
evidence the operator reads, never as a rule).

## R8. The CI guard

**Decision**: before the sweep the script asks GitHub for this
repository's workflow runs, through the `gh` program:
`gh api --method GET repos/<owner>/<repo>/actions/runs` with
`per_page=100`, run with `GH_PAGER=cat` and prompts off. `--method
GET` is always written out, because `gh api` turns a call with fields
into a POST. The repository's name comes from
`bootstrap.yaml` (`sections.github.repository`).

- A run whose status is `queued`, `in_progress`, `requested`,
  `waiting` or `pending` stops the take before it starts (exit 3).
- When the sweep ends the script asks again. A run whose `created_at`
  or `run_started_at` is at or after the take's start marks the take
  unsettled, reason "a workflow run started".
- If GitHub cannot be asked at the start, the take does not start. If
  it cannot be asked at the end, the take is unsettled, reason "the
  workflow could not be read".
- Both readings, and the take's start and end, are written into the
  take (FR-017).

`gh` is found on `PATH`; `INVENTORY_GH` names another. The guard reads
and nothing else: one GET, to GitHub, about a public repository.

**Rationale**: the endpoint is readable by anyone who can read the
repository, the operator's `gh` is already signed in, and both
workflows of this repository are covered by asking for all runs.

**Alternatives considered**: *`gh run list --json`* (the same data
through a friendlier command whose defaults could change);
*a direct HTTPS request* (a second place to hold a token);
*holding the take open until CI is idle* (the specification says the
script does not start).

## R9. The comparison fields and the acceptance flow

**Decision**: a resource's identity is its place, its region (or
none), its kind and its identifier. Two takes are compared by
identity:

- **added**: in the newer and not in the older;
- **removed**: in the older and not in the newer;
- **changed**: in both, and one of these six differs (FR-007):

  | Field | What it is |
  | --- | --- |
  | `marks` | the whole map of tags or labels |
  | `name` | its name |
  | `belongs_to` | its parent's identity |
  | `creator` | what the answer says of who made or owns it |
  | `record_ref` | the record or state file that names it; for a file of `meta-state/`, without the positions in its lists (T159) |
  | `bills` | whether its kind bills |

- **moved, not a difference**: every other field (power state, size,
  timestamps and the rest) is kept whole in the take and summarised as
  one digest; when the digest differs the comparison lists the
  resource and the names of the fields that moved, apart, and does not
  count it.

`bills` is `yes`, `no` or `unknown`, by kind, from a committed table
(`billing.yaml`). It does not look at power state, which FR-007 says
is not a difference. The specification's first user story speaks of
"what it costs"; FR-003 asks "whether it bills". An amount would need
a billing call, which is not made; the plan delivers FR-003's. A kind
not in the table is `unknown`, never `no`.

**The acceptance flow** (FR-015):

1. `take` sweeps, reads the records, applies the rules and compares. A
   resource unchanged since the classified inventory is judged again,
   because what names things (the declarations, the records, the
   operator's two files) moves without the resource moving; given the
   same class by the same rule, it carries it over (T160, which took
   the place of a list of cases that had grown to six and still lacked
   two). An added one has no class until the rules and, where they
   only propose, the operator place it. A changed one has the class
   the rules now give it, held as unconfirmed; one that an approval
   puts on the teardown list is held the same way (T155), and so is an
   unchanged one that the rules would newly put there.
2. The operator reads the lists in the store and writes decisions.
3. `classify` applies the rules and the decisions again; no call is
   made.
4. `accept` is refused while any resource is unclassified or any
   changed resource is unconfirmed, and says how many. Otherwise it
   freezes the take's classes with the decisions and the shared list
   as they stood, moves the pointer, and adds a line to the history.
   The inventory it replaces stays where it is; nothing is
   overwritten.
5. `check` now prints "differences: 0". Until then it fails on the
   differences, and also when there is none and the new take takes
   something off the teardown list (T161): the same files that move a
   class move it without a difference between the two takes.

Confirming changed resources one at a time is the rule. Whether many
resources of other work may be confirmed at once was **YOUR DECISION
D6**; the counted line it gave was retired on 2026-12-16, when the
specification was amended so that a changed resource that was "not
this configuration's" and still is needs no confirmation at all
(FR-015; R15).

**Takes of different regions** (FR-015 as amended on 2026-12-16).
Two takes are compared over the regions both read. A resource, or a
setting, that only one take holds is neither added nor removed when
the other take's restriction left its region out (for a zone, the
zone's region) and that take made none of the resource's calls for
every region at once. The comparison names the regions it could not
compare, and which take left each out. Without this, restricting a
take would show every resource of the regions left out as removed,
and each would ask for the operator's confirmation.

**Rationale**: the six fields are the specification's own list. A
digest for the rest shows that something moved without making a
difference of it.

**Alternatives considered**: *every field a difference* (a stopped
machine would block the reset); *dropping the other fields* (FR-007
keeps them).

## R10. The layout under `_private/`

**Decision**: everything is under `_private/account-inventory/`, laid
out in [contracts/files.md](contracts/files.md): each take in a
directory of its own named by its start time, never rewritten once it
has ended; the classified inventory as a pointer to one take plus a
frozen copy of its classes and of the two files the operator wrote;
the history of acceptances; the operator's `decisions.yaml` and
`shared.yaml`; and, inside each take, the record of requests sent,
of calls, of empty answers with their reasons, of unread calls, the
urgent findings and the comparison.

**`_private/` is ignored**: confirmed. Line 25 of
[.gitignore](../../.gitignore) is `_private`, with no slash, so it
matches at any depth; `git check-ignore -v` names that line for
`_private/account-inventory/`. The release's gate is a second wall:
`public-safe` refuses any path with `_private` in it, staged or
forced.

**How the script refuses to write anywhere else**:

- Every write goes through one function that resolves its target,
  links followed, and refuses anything not inside the store or the
  outside copy's directory (D7, below). The
  store's path is built from `git rev-parse --show-toplevel`, which
  must be an absolute path holding `cfg/_config.yml`; an empty or
  relative root is a refusal.
- Before the first write of every run the script asks git: `git
  check-ignore -q` on a path in the store must say "ignored", and
  `git ls-files _private` must list nothing. If the release's
  `.gitignore` ever stops ignoring `_private`, the script writes
  nothing (exit 5).
- It refuses in a linked worktree (the store would not be where
  specification 001 looks) and when `CI` or `GITHUB_ACTIONS` is set
  (FR-007: never in CI).
- It refuses when `generated/account-inventory` exists: the system's
  mirror puts each directory of `generated/` under `_private/` by the
  same name, and `state-backups` is taken already.
- Files are created for the owner alone. A take's files are created
  new and never opened for writing again. The script deletes nothing:
  it holds no call that removes a file or a directory.
- State files are parsed in memory. No temporary file is made outside
  the store.

**A hazard this plan names**: `just mirror-clean` is `rm -rf _private`.
It is the release's recipe and removes the inventory with the mirror.
The two files the operator writes cannot be made again by a re-take.

**The outside copy (decision D7, answered B)**: every subcommand that
reads `decisions.yaml` and `shared.yaml`, and `accept`, copies the
operator's hand-written files (`decisions.yaml`, `shared.yaml`, and
`classified/current`'s target name) to the directory
`settings.copy_to` names, when any of them changed since the last
copy: a new dated directory each time, earlier copies kept. That
directory must be absolute and outside every git working tree (the
script asks `git rev-parse` there and refuses when it answers); its
files are created for the owner alone. It is the one place outside
the store the script writes, and the write function's allow-list
holds exactly the store and that directory. With no `copy_to` set,
every subcommand says `no outside copy: settings.copy_to is not set`
on standard error and goes on; `check` does not fail for it. The
inventory itself (takes, classes, comparisons) is never copied: it
stays in `_private/` alone (FR-008). After a `mirror-clean`, the
operator copies the latest outside copy back by hand; the script
never restores on its own.

**Alternatives considered**: *no copy*, the walk only warning (the
plan's first default, not taken: one `mirror-clean` would erase the
operator's work); *the whole store copied outside* (FR-008 keeps the
inventory in `_private/`); *one file rewritten in place* (FR-015
forbids overwriting the classified inventory, and a take that was
rewritten could not be compared).

## R11. Output and exit codes

**Decision**: standard output carries exactly seven lines, always all
seven, always in this order, and nothing else, from every subcommand
that reports:

```text
this configuration's, recorded: N
this configuration's foundation, kept: N
this configuration's, unrecorded: N
shared, kept: N
unread: N
unclassified: N
differences: N
```

Standard error carries `urgent: N`, the paths in the store the script
names (FR-010), a progress line when it is a terminal (a percentage
and the time elapsed), `took: HH:MM:SS` after a take, and refusals,
each a fixed sentence from a closed list in
[contracts/cli.md](contracts/cli.md). No line on either stream is
built from a resource's name, identifier, region or tag, and none
carries a count of "not this configuration's". A fast test seeds a
synthetic inventory with marker strings and fails if one appears on
either stream.

So `scripts/inventory check 2>/dev/null` prints what a public record
may carry (FR-012) and nothing more, and `urgent: N`, which is not a
public count, is still on the operator's terminal.

Before a first acceptance there is nothing to compare with, and the
line reads `differences: -`. A number there would be the count of
everything in both places, which FR-012 keeps out of every public
record.

Exit codes are in [contracts/cli.md](contracts/cli.md): 0 for
success, 1 for a failed check, and one code for each kind of refusal.

**Rationale**: FR-013 says what the check prints; FR-010 lets the
script print the urgent count and the path of its file. Keeping the
seven lines alone on one stream makes "copy only the counts" something
the operator does with one redirection, not by eye.

**A reading taken here**: the clarification says the script's check
"prints only the FR-012 counts". The plan holds every subcommand to
that, not the check alone.

**Alternatives considered**: *all eight lines on one stream* (the
urgent count would be pasted into a task's record by accident);
*a table or JSON on the terminal* (more than the counts).

## R12. How long a take runs

**Decision**: unknown. It cannot be given from the call counts alone,
because the time of one call across 17 regions, the throttling of
2,692 kinds of call, and the number of pauses for the session are not
known until a take has been made.

What is known: about 39,100 AWS calls and some thousands of Google
calls, made by 24 workers at once (no more than one at a time for one
service in one region). At 0.4 to 1.5 seconds a call that is 11 to 41
minutes of waiting on answers, before paging, throttling and session
pauses. The operator's AWS session lasts less than an hour, so a take
may cross one renewal or more (FR-018).

**What the first take measures**, and writes into its own record: its
start and end; the time of every call; calls, pages and retries per
service and region; how many times the sweep paused for a session and
for how long. `took: HH:MM:SS` on standard error is the estimate for
every later take, and the walk's later boxes say so.

**Rationale**: the operator's rule is an estimate from a measured run,
or the plain statement that there is none.

**Alternatives considered**: *a single worker* (some five to sixteen
hours by the same arithmetic, crossing a dozen sessions); *more
workers* (more throttling in a shared account, where the limits are
shared too).

## R13. The read-only proof (SC-004)

**Decision**: four proofs, each of a different kind, each shown in the
walk ([quickstart.md](quickstart.md)):

1. **By construction.** The catalogue holds only operations AWS's own
   reference rates List or Read (R2) and only GET methods (R3). The
   guarded AWS sender refuses every request that is not on one of its
   four allow-lists (R2: `catalogue`, `state-files`, `audit-record`,
   `session-probe`), and the Google sender everything but GET. The
   fast tests try to send a write, a call outside the catalogue and a
   call outside each allow-list, and pass only when each is refused.
2. **By the take's own record.** Every HTTP request a take sends to
   either cloud is written as one line of its `requests.jsonl`
   (contracts/files.md), with the allow-list it passed.
   `scripts/inventory proof` reads that record and fails unless every
   AWS request is on the allow-list its line names (a catalogue
   operation the take could send, a state-file read of a bucket and
   key the records name, a session probe) and every Google request is
   a GET. Not every AWS request of a take is a catalogue operation:
   the state-file reads and the probes are not, and are allowed by
   name on their own lists.
3. **By the account's audit record.** Every AWS request of a take
   carries the take's id in its user agent. `proof` then asks
   CloudTrail's event history, in each region that is on, for the
   events made with the access keys the take used, and fails if any of
   them is not read-only. CloudTrail keeps ninety days of management
   events with nothing switched on, and looking them up is free; it
   allows two lookups a second for each region, and events can take
   some minutes to appear, so `proof` waits and says how long.
   `cloudtrail:LookupEvents` is a read, but its name does not start
   with `List`, `Describe` or `Get`, so it is outside the catalogue
   and is sent by `proof` alone, through the `audit-record`
   allow-list of that one operation; `proof` records its own requests
   in `proof.json`, in the form of `requests.jsonl`. **YOUR DECISION
   D10**. CloudTrail does not mark every reading read-only: some
   services label their List and Get calls otherwise (found in the
   walk, 2026-12-14). An event not marked read-only therefore passes
   only when its source and name are a line of a reviewed, committed
   table, `scripts/account_inventory/data/cloudtrail-labels.yaml`,
   each line with its reason and the operation's page; it is named in
   `proof.json` all the same, and any other such event fails the
   proof. An operation that makes something when it is read is never
   a line there: it is left out of the catalogue (`iot:DescribeEndpoint`,
   tasks.md T105). The operator's word, "proof option A" (T106).
4. **By the system's own query.** `just state-query --strict` passes
   before the take and after it.

For Google Cloud, proof 3 has no equal part: the audit log is read
with a POST, which the sender cannot send. Proofs 1, 2 and 4 stand
for it.

**Limits of the proof**: the clouds' sign-in libraries make requests
of their own that no sender of the script sees, and keep caches of
their own on disk: for AWS, botocore asking the sign-in portal for
the role's credentials and renewing its token, and writing its
credential caches; for Google, the token refresh `google-auth` makes
to Google's sign-in service, and its credential file. They are the
sign-in's, not the script's, and are not in `requests.jsonl`. The
script's own writes are only in the store and the outside copy
(R10).

**Rationale**: a guard in the script is a claim by the script. The
audit record is the account's own word, and the strict state query is
the system's.

**Alternatives considered**: *the strict state query alone* (it sees
only what the records name); *a sign-in that IAM limits to reading*
(D5: stronger still, when the operator has one).

## R14. How the script's own tests are run

**Decision**: a justfile of the script's own, `scripts/Justfile`, with
the five contract targets, run from the repository's root as
`just scripts/test` (when the first argument holds a slash, `just`
looks for the justfile in that directory). `just` runs a recipe in
its justfile's own directory, so the recipes name their paths
relative to `scripts/` (`./inventory`, `tests`, `.`), never
`scripts/…` (the analysis's finding F7). `test` is lint, type-check
and the fast tests, all blocking, with no network. `full-test` adds
the one check that needs the network and no account: that the
committed catalogue still matches AWS's public reference. `init`
makes the environment outside the tree; `build` and `release` say
there is nothing to build or release. **YOUR DECISION D1**.

`just test` at the root (the acceptance tests: `validate` and
`public-safe`) still runs after every change and still covers the
script's files for what must never be public.

**Rationale**: the release's `Justfile` cannot gain a target here
(Principle VI). The operator's rule is that checks run through a
named `just` target so that they do not drift between runs and
between people; a second justfile keeps that rule in the only place
this repository may write one.

**Alternatives considered**:

- *A `selftest` subcommand of the script*: a named entry point, but
  not `just`.
- *A target added to the release's `Justfile` in cs-image-system and
  taken*: the right home in the end, but it makes this specification
  wait for a release, which its assumptions say it does not need.
- *Running `pytest` by hand*: what the rule exists to prevent.

## R15. The amendment of 2026-12-16: only resources ask

The first decision step on the real accounts asked the operator for
far more decisions than the reset can use: nearly all of them were
about listing calls the account refused, kinds this configuration
can never hold, and other work's resources. The operator stopped the
walk (the process "is too labor intensive and repetitive") and
adopted an amendment of [spec.md](spec.md) on 2026-12-16. This entry
is how it was built.

**Decision (what asks)**: an unread thing asks for the operator's
decision only when a record or a declaration of this configuration
can name what was missed.

- A committed, reviewed table, `asking-calls.yaml`, names the
  listing calls that ask: those that list a kind the records' three
  tables can name (the fields of `meta-state/`, the Terraform types
  of a state file, the fields of the declarations), and those that
  list the parts or the leftovers of such a kind (the kinds of
  `parents.yaml`, the snapshots and backups a bake or a storage
  leaves behind, the tags call). It holds 29 calls: 22 for the first
  reason, 7 for the second. A test fails when one of those tables
  names a call the table lacks, or the table names a call no
  committed catalogue holds.
- A state file not read, and a recorded resource its call did not
  find, ask as before, each by its resource.
- Every other unread call, and each thing only a record names
  (`record-only`; the operator's decision: "No entries; just list
  them"), is reported: written in the take's `unread.jsonl` as
  before, counted by its reason in `findings.json`, and asking for
  nothing. Each line of the classification says whether it asks.
- The take still makes every call of the catalogue (FR-002). Making
  only the calls of the table is a second amendment, proposed in
  [spec.md](spec.md) and not adopted (the operator's decision:
  "Propose cutting to the ~30").

**Decision (urgent findings)**: a finding counts, and is offered for
a decision, only on a resource that is this configuration's, "shared,
kept" or not yet classified (FR-010). A finding on a resource settled
as "not this configuration's" is kept in `urgent.json` with `asks:
false`. One effect is stated plainly: `billing-no-owner` fires on a
resource with no mark, creator, parent, record, declaration or list
entry, and such a resource is nearly always "not this
configuration's", so that rule now mostly reports. It still counts
for a resource the operator places as "shared, kept" or as this
configuration's.

**Decision (the regions)**: the operator's lists are settings of the
decisions file, in force until removed (the operator's decision: "In
a settings file, until removed"). Each list belongs to one account:
`settings.<type>.accounts` is a list of entries, each with the
identifier its cloud needs (`account_id` for AWS, `project_id` for
Google Cloud) and its own `regions`.

- The first form, built the same day, was one flat list,
  `settings.regions`, laid over both clouds. The operator corrected
  it: "The settings: element should have a type (gcp, aws, azure,
  etc...) and an account configuraton including whatever identifiers
  are needed for that cloud under that, and then a "regions:" field
  under accounts"; and, shown three forms, chose "Type, then
  accounts". The flat key is retired and does not read.
- Why by account: a region's name means something only inside one
  cloud, and an account is what a take reads. With one list over
  both, a name of one cloud had to be passed over in the other, and
  a place with none of its regions named had to be read whole so
  that a list written for one cloud did not silently empty the
  other. With a list for each account neither rule is needed: an
  account with no list is read whole, and a name that is no region
  of its own account is a mistake, said at once.
- The types are `aws` and `gcp`, the names of `bootstrap.yaml`'s
  sections and of the places' ids; the identifiers' keys are those of
  `cfg/runtime-builders.yml`. The inventory reads no other cloud, so
  another type is a key the file does not have and is refused as
  such; when a cloud is added, its type and its identifier are added
  with it.
- An AWS account id is read as its written text, not as YAML's
  value: written without quotes it is a number to YAML, and one that
  starts with 0 can be an octal one, which would be another account.
- The sign-in follows the same rule. Decision D5's profile was one
  flat key, `settings.aws_profile`; the operator: "aws_profile:
  should become a "profile" element under a given account". A profile
  signs in to one account, so it is written on that account's entry,
  as `profile`, and the flat key is retired. Only an AWS entry has
  it: Google Cloud's sign-in is the environment's (R3), and a key the
  script would not use is refused, not passed over. What a take does
  with the profile (R2) is unchanged.
- The settings never widen the inventory: its places are still the
  ones the committed configuration declares (R4). An entry for
  another account is refused when a take starts, from the tree alone
  and before any session, by its line in the file: an account's id
  is never printed.
- The regions are read before the take's directory is made, when an
  account has a list, so that a list the take cannot honour is
  refused with nothing written (the operator's decision: "Stop at
  once, name the region").
- Two refusals name regions, and the type: a name on an account's
  list that is no region of that account; and a list that leaves out
  a region in which `cfg/runtime-builders.yml` declares a runtime
  that names that account. An account whose regions could not be
  read is not judged, so that it does not make a good name look
  wrong; the take says so in its limits.
- A region left out is neither read nor unread: no outcome is
  written for it, so nothing can ask about it. The calls that answer
  for every region at once are always made.
- What still protects this configuration's resources in a restricted
  take: a recorded resource not found among the regions read is
  unread as `recorded-not-found` and asks.
- The names of regions in those two refusals are the one exception
  to "no line is built from a region" (R11): they come from the
  operator's own settings or from the committed, public `cfg/`,
  never from a resource. No public record carries them.

**Decision (the two faults)**: R7 has both: what the bootstrap root
makes is foundation, and a security group rule belongs to its group.
The second changes what a take assembles, so it shows only in a take
made after it.

**Rationale**: the inventory exists to tell this configuration's
resources from everything else before a reset. A decision is worth
the operator's time only where a wrong answer could lose, or leave
behind, something this configuration made or needs. A refused call
that lists a kind no record can name cannot do either.

**Alternatives considered**: *keeping the counted lines (B1, D6) and
adding more of them* (the operator still reads and counts what means
nothing to the reset); *dropping the unread list* (FR-004 keeps
every outcome named, and a later table may come to ask about one);
*an entry in `decisions.yaml` for each `record-only` thing* (the
operator chose the list alone); *the region list as an argument of
`take`* (forgotten on the next take, which would then differ from
the accepted one by whole regions); *reading a left-out region's
status and marking its calls unread* (they would ask, which is what
the restriction is for).

## What the specification leaves open or sets against itself

These are reported, not edited into [spec.md](spec.md).

1. **"Every item is listed" against "the same twice" (FR-002,
   SC-001).** With no table of answer kinds the inventory would hold
   the clouds' catalogues and histories, and two takes would never
   agree. R2's table is the plan's answer; it is a judgement the
   specification did not make (D2).
2. **A call that bills against the records (FR-002, FR-006, "Taking
   the inventory costs nothing").** Reading a state file from S3 is a
   priced request. The cost of a take's twenty requests (each state
   file's read and its re-check) is about $0.000008, but it is not
   nothing (D3).
3. **The bootstrap root's state (FR-006, FR-016).** FR-016's own
   examples (the CI sign-in roles) are recorded in a state file that
   `state-locations.yaml` does not name (D4).
4. **"Counts as not this configuration's until placed" against "0
   unclassified" (FR-005, FR-013, SC-002).** The plan reads them
   together: an unsettled resource is treated as not this
   configuration's by the teardown list, and is counted as
   unclassified by the check, until the operator places it. And a
   mark places nothing without the operator's decision (SC-002).
5. **"What it costs" against "whether it bills" (user story 1,
   FR-003).** The plan delivers whether it bills, by kind, with
   "unknown" where no table says.
6. **A region switched off after use.** The clarification counts "a
   region not switched on" as "nothing can exist there". AWS keeps and
   bills what such a region holds. The take says so as a limit (R4),
   as the specification already does for a Google service.
7. **`_private/` and `just mirror-clean`.** The specification puts
   the inventory in the one directory a release recipe removes whole.
   Settled by D7 (B): the hand-written files have a copy outside
   every repository, and FR-008 now allows it (R10).
8. **"Prints only the FR-012 counts": the check, or the script?** The
   plan takes the stricter reading (R11).
9. **A recorded resource that is not found (FR-006)** is "reported as
   a finding"; the specification does not say whether the check
   fails. The plan counts it as unread until the operator decides
   (R6).
10. **Every changed resource needs the operator's confirmation
    (FR-015).** In an account other work uses, other work's resources
    change daily; each change is then a confirmation the operator
    owes before any destructive run (D6). Settled by the amendment
    of 2026-12-16: a changed resource that was and stays "not this
    configuration's" needs no confirmation (R15).
