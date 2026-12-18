# Feature Specification: Everything in the AWS account and the Google Cloud project is listed and classified before anything is torn down

**Feature Directory**: `specs/002-account-inventory`

**Feature Branch**: `feature/002-inventory` (short on purpose: a long
branch name fails the `live` job at the Google Cloud sign-in, as
`feature/001-reset-reference-configuration` did)

**Created**: 2026-12-11

**Status**: Complete and converged (165 of 165 tasks), 2026-12-17 ([tasks](tasks.md)).
How it got there:
T001 to T074 and T089 to T114 done, built and tested on synthetic data
alone, committed, and moved to the main checkout for the walk; its
converge run of 2026-12-12 appended T090 to T101, all done, and the
gate was run again; the walk's takes, its proof, its same-twice test
and its decision step found T102 to T114, all done; the proof passed on a new take, and
the same-twice test met SC-001 on three takes (the operator's word, 2026-12-15); on 2026-12-16 the operator stopped the walk at its decision step; an amendment was adopted the same day ([below](#amendment-2026-12-16-only-resources-ask-for-a-decision)) and its tasks, T115 to T128, added and done; the operator then had the regions' setting written by type of cloud and by account (T129 to T132, done the same day), and the AWS sign-in's profile moved onto its account's entry (T133 to T136, done the same day); a second amendment is proposed after it and not adopted; the same-twice test, walked again that day on two takes of the amended script, met SC-001 by the rule the operator gave for an account other work changes (T137; T079 done); the operator accepted the inventory the same day, its check passed and the list for specification 001 was written (T080 to T083), and a re-take was compared, accepted and checked the same way (T084). The walk is done and the branch is merged (`4335008`), and the check passed from `develop` (T086); the converge run of 2026-12-16 over the merged code appended T138 to T148; T138 to T147 were done and merged on 2026-12-17 (`8a84822`), and a new take was made, accepted and checked with them the same day (T148, T088); the converge run of 2026-12-17 over that code appended T149 to T157; they were done and merged the same day (`6cb5dc5`), and the accepted inventory stands; one more converge run that day, over that code, appended T158 to T163; T158 to T162 were done the same day, with the operator's default answers, and merged (`8ed32eb`), and the accepted inventory stands (T163, T088); a converge run that day over that code, told to ignore wording and very unlikely cases, appended T164 and T165; T164 was done and merged the same day (`0c52344`), and the accepted inventory stands (T165); one more converge run that day, with the same filter, appended nothing: converged. Tasks ready, 2026-12-11 (89, with the operator's answers to
the analysis applied the same day);
planned ([plan](plan.md)) and clarified the same day
(Clarifications; its two open questions answered at drafting, the
rest by three runs of `/speckit-clarify`)

**Input**: User description: "an inventory of both accounts" (the
operator, 2026-12-11). It follows the operator's answer "C" to the first
question of `/speckit-clarify` on specification 001, the same day:
before the reset deletes anything, "a separate specification
inventories everything in both accounts and classifies it", and the
reset starts only after that one is complete (001's FR-000). The
operator's note of 2026-12-10 on 001 gave the reason: the teardown
"could impact existing resources in the cloud that are outside the
scope of this tool".

**Users served**: operators, who will tear down the old configuration
(specification 001) and must know, before any destructive run, which
resources in the shared accounts are this configuration's and which are
not; a plugin author and whoever releases the system, whose live
proofs create and remove resources in the same accounts and who learn
from the inventory what those proofs left behind. The people and
projects that use the AWS account for other work are not users of this
repository, but they are the ones the inventory protects: nothing of
theirs is touched because it was mistaken for this configuration's.

**Advances (GOALS.md)**: "Meta-workflow", its first step: "Delete all
existing IaC from the configuration repository, so that the system can
start from a clean slate". The inventory is what makes that clean slate
safe to reach in accounts the system shares with other work.

## Clarifications

### Session 2026-12-11

- Q: How wide does the inventory reach: every kind of resource the two
  clouds can list, or only the kinds that bill or that this system can
  create? → A: Every kind, in every region (the operator, "Q1: A").
- Q: May the inventory, naming other projects' resources in the shared
  AWS account, be committed to this public repository? → A: No part of
  it is committed (the operator, "Q2: B"): the whole inventory, its
  classes and its comparisons stay in `_private/`, which is never
  committed.
- Q: May the inventory switch on a cloud's own free listing service
  (Google's Cloud Asset API, an AWS Resource Explorer index) to reach
  every kind, or use only what is already switched on? → A: Only what
  is already switched on (the operator, "A"). FR-001 has no exception:
  a kind or a region that cannot be listed without switching something
  on is named as unread (FR-004), and the operator decides about it.
- Q: What may the public records of this work (`tasks.md`, the specs
  index, commit messages) say about what the inventory found? → A:
  Counts only, and not of other work (the operator, "C"): the counts of
  "this configuration's, recorded", "this configuration's, unrecorded"
  and "shared, kept", and "unread: N", "unclassified: N",
  "differences: N". No count of "not this configuration's", and no
  resource's name, identifier, region or tag.
- Q: Which command, passing or failing, shows this specification done,
  given the `Justfile` is the release's and a CI job's logs are
  public? → A: A script of this repository's own (the operator, "A"),
  outside the release's files (for example `scripts/inventory`), run on
  the operator's machine and never in CI; its check exits 0 only when
  unread, unclassified and differences are all 0, and it prints only
  the FR-012 counts.
- Q: How does the script report an urgent finding (billing with no
  owner, open to the world) when its terminal output is only counts?
  → A: One more terminal line, "urgent: N", with the details in a file
  in `_private/` the script names; the check fails while N is above 0;
  "urgent: N" is not a public count (the operator, "A").
- Q: How does the script know a resource is "shared, kept"? → A: From
  the configuration first (what its declarations name but do not
  create), plus the operator's own list in `_private/` for shared
  things the configuration does not name; each resource's evidence
  says which of the two placed it (the operator, "C").
- Q: What counts as "every kind of resource", so that "100% listed"
  can be checked? → A: Every listing call (the operator, "A"): in every
  region, every read-only listing call the clouds' own command-line
  tools offer that needs no input; a call that fails or is refused is
  named unread (FR-004).
- Q: When a re-take shows differences from the classified inventory,
  how do they stop counting? → A: The operator accepts the re-take
  (the operator, "A"): once every new resource in it is classified,
  one command of the script, on the operator's word, makes it the new
  classified inventory; classes carry over for unchanged resources;
  the old classified inventory is kept in `_private/` beside it;
  differences return to 0.
- Q: When a resource is both named in this configuration's records or
  state and needed by the configuration to run at all (the CI sign-in
  roles and pool the bootstrap declares, its state files under its
  prefix in the shared state bucket), which class is it? → A: A fifth
  class, "this configuration's foundation, kept" (the operator, "A",
  then changed to "C" the same session): recorded and needed; kept by
  specification 001's reset; the public counts (FR-012) gain it.
- Q: Which of the system's records decide "this configuration's,
  recorded": only `meta-state/`, or also the OpenTofu state files of
  this configuration's roots? → A: Both (the operator, "A"):
  `meta-state/` and every state file `meta-state/state-locations.yaml`
  names, read without changing or locking them; one that cannot be
  read is named unread; the identity root's Okta and OPA objects are
  skipped.
- Q: What does the script do when the accounts change while the
  inventory is being taken? → A: It waits for this repository's CI
  (the operator, "A"): it does not start while a run of this
  repository's workflow is in progress, and checks again at the end; a
  run that started during the sweep marks the take unsettled and the
  check fails until it is re-taken; every take records its start and
  end; other changes appear at the next re-take.
- Q: When a listing call fails because the cloud says nothing of that
  kind can exist there (a region not switched on, a service not offered
  in the region, a Google service not enabled), is it unread? → A: No
  (the operator, "A"): it counts as answered and empty, its reason
  recorded in `_private/`; every other failure (refused, throttled
  past retries, unknown) is unread.
- Q: If a listing call costs money to make, does the script still make
  it? → A: No (the operator, "A"): a call known to bill is not made; it
  is named unread with the reason "would bill", for the operator's
  decision; the script keeps the list of such calls and the inventory
  names it.
- Q: If the operator's cloud sign-in expires partway through a take,
  what happens to the calls that fail because of it? → A: Wait and
  retry (the operator, "A"): such a call is retried once the session is
  back and never counts as unread; if no session comes back within a
  wait (for example 30 minutes), the take stops, is marked unsettled,
  and is started again later.
- Q: Which changes to a resource count as "changed" when a re-take is
  compared with the classified inventory? → A: What bears on its class
  or cost (the operator, "A"): its marks, name, parent, creator, the
  record or state file naming it, and whether it bills; power state,
  size, timestamps and other fields are compared and kept in
  `_private/` but are not differences.

### Session 2026-12-16

Asked when the operator adopted the amendment of 2026-12-16 (below,
"Amendment, 2026-12-16: only resources ask for a decision"), one at
a time.

- Q: Must a thing that only this system's records name, of a kind no
  cloud call lists, have the operator's written decision before the
  inventory is complete? → A: No. It is listed, and asks for nothing
  (the operator, "No entries; just list them").
- Q: Should a take keep making every listing call of FR-002? → A: Not
  for good: a second amendment is to be proposed that cuts a take to
  the calls of FR-004's table (the operator, "Propose cutting to the
  ~30"). Until it is adopted, a take makes every call.
- Q: How does the operator say which regions a take may read? → A: In
  the settings of the operator's private decisions file; the list
  holds for every take until it is removed (the operator, "In a
  settings file, until removed").
- Q: Is that one list for both clouds, or a list for each account? →
  A: A list for each account. The settings are written by type of
  cloud, then by account, each account with the identifiers its cloud
  needs and its own regions (the operator, correcting the first form,
  which was one list for both: "The settings: element should have a
  type (gcp, aws, azure, etc...) and an account configuraton
  including whatever identifiers are needed for that cloud under
  that, and then a "regions:" field under accounts"; and, of three
  forms shown, "Type, then accounts").
- Q: Where is the read-only sign-in of the AWS account named? → A: On
  that account's own entry in the settings, with its identifier and
  its regions, and no longer as a setting of its own (the operator:
  "aws_profile: should become a "profile" element under a given
  account").
- Q: What does a take do when the list of regions leaves out a region
  where this system's records say it made something? → A: It stops at
  once, before it reads anything, and names the region to add (the
  operator, "Stop at once, name the region").
- Q: What may be deleted, or put on the list of what the reset would
  delete? → A: Only what this system made (the operator: "The existing
  resources that we didn't make AREN'T OURS. They cannot be deleted or
  part of any teardown unless we specifically created them within the
  execution of this software. We only control what we create.").
- Q: When do two takes "list the same resources" (SC-001) in an
  account other work also uses, where something has changed between
  every two takes? → A: When every difference between them is shown
  to be a change made in the account between the two takes (a
  resource made after the earlier take, one that stood then and is
  gone, or one that moved with it), and none is an answer that
  differs every time. The test is then met, whatever the number, and
  it does not wait for two takes that agree (the operator, on three
  takes, 2026-12-15: "SC-001 met"; and on two takes of the amended
  script, 2026-12-16: "record the same-twice test as changes by
  other work").

### Session 2026-12-17

Three questions the converge run of 2026-12-16 left to the operator,
each with a default (tasks T139, T142 and T144). The operator: "use
the defaults and do T138 to T147".

- Q: When a record of this system gives only a name, is a resource of
  that name the one the record is of? → A: Only when the resource
  carries this configuration's mark. Without the mark it is proposed,
  and the operator is asked; the record's own resource is still
  looked for.
- Q: When the operator writes a resource on the list of shared things
  after an acceptance, does the resource keep the class the accepted
  inventory gave it? → A: No. The entry wins: the rules judge the
  resource again beside it, and when a record of this system names
  the resource the operator is asked.
- Q: May a decision approve for the reset something this
  configuration keeps (its foundation, or what its declarations name
  and do not create), when this system made it or it carries the
  mark? → A: No. Such an approval is refused.

Four more, left to the operator by the converge run of that day, each
with a default (tasks T149, T150, T151 and T155). The operator: "use
the defaults and do T149 to T157".

- Q: Does deleting the entry of an approval withdraw it? → A: Yes. At
  the next take the rules judge the resource again, and it asks, as
  if it had never been approved; but a part with nothing of its own
  that asks follows its parent instead, onto the list when the parent
  is on it, and only `teardown: not approved` keeps it off (amended
  2026-12-17, T162).
- Q: When the operator approves a resource and the list of shared
  things names it, which wins? → A: The list. The approval is
  refused, whether or not a record of this system names the resource
  and whichever was written first; to approve it, the operator takes
  it off the list of shared things.
- Q: May a part of several resources be on the teardown list when it
  carries this system's mark, or a record says this system made it,
  and one of those resources is not on the list? → A: No. An approval
  of it is refused, and one a record names is left to the operator.
  While one of those resources itself waits for the operator, or was
  not seen by the take, the part waits too and nothing is refused, so
  that the question is asked.
- Q: Which resources that an entry of the operator's placed ask for a
  confirmation when they change? → A: Those the entry puts on the
  teardown list. Any other stays where the operator placed it.

Two more, left to the operator by the converge run made over those
mends, each with a default (tasks T160 and T161). The operator: "use
the defaults and do T158 to T163".

- Q: Does an unchanged resource keep its class when what gave it is
  gone: its entry in the list of shared things, or its declaration?
  → A: No. The rules judge every unchanged resource again. One the
  operator placed anywhere but on the teardown list stays there after
  its entry is gone. One the rules would newly put on that list waits
  for the operator's confirmation, unless it is a part that already
  took its class from the resource it belongs to.
- Q: May the teardown list be used while the latest take says that
  something is off it, and that take is not accepted yet? → A: No.
  The check fails, and no list is written, until it is accepted.

## Why

The reference configuration has run for months in two places: an AWS
account that other work also uses, and a Google Cloud project. The
system's records say what this configuration made and still owns, and
the strict state query shows reality and the records in agreement for
those things. They say nothing about everything else in the two
places: what other projects made, what the networking and the state
backends are, what a live proof of a release or a provider family left
behind without a record, and what someone made by hand.

Specification 001 resets the configuration and removes what it owns.
Removing something on the strength of a name, a tag or a guess could
remove another project's resource, or leave one of this
configuration's running and billing with no record of it. So before the
reset, every resource in both places is listed once and given a class,
on evidence: this configuration's and recorded; this configuration's
foundation, recorded but needed for it to run at all, and kept; this
configuration's and unrecorded; shared infrastructure this
configuration uses but does not own; or not this configuration's at
all. The reset then touches only the first class, and the third only
on the operator's word.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - An operator sees everything in both places (Priority: P1)

The operator asks for the inventory and gets one list of every
resource in the AWS account and the Google Cloud project, across every
region, each with its kind, where it is, what it costs if it bills, and
the evidence of who made it (a record, a tag, a label, a name, a date).

**Why this priority**: nothing can be classified that has not been
found, and a resource missed here is one the reset can neither protect
nor remove.

**Independent Test**: the inventory is taken twice, minutes apart,
with nothing changed in between and no run of this repository's
workflow during either (FR-017); both list the same resources. Every
resource the system's records name appears in it, and the strict state
query still passes.

**Acceptance Scenarios**:

1. **Given** the operator's read access to both places, **When** the
   inventory is taken, **Then** it lists every resource of every kind
   in scope (FR-002) in every region it reads (every region, unless
   the operator restricts them), and changes nothing in either place.
2. **Given** a region or a kind the operator's access cannot read, or
   one that only a service not yet switched on could list, **When** the
   inventory is taken, **Then** it says so by name; when it is one
   of the things FR-004 says ask, the inventory is not counted as
   complete until the operator decides what to do about it, and
   otherwise it is reported and asks for nothing.
3. **Given** the system's records, **When** they are compared with the
   inventory, **Then** every recorded resource is found in it; a
   recorded resource the inventory does not find is reported as a
   finding, not ignored.

---

### User Story 2 - Every resource has a class and a reason (Priority: P1)

The operator reads the inventory and finds each resource placed in one
class, with the evidence that placed it there, so that specification
001's teardown can be limited to what is provably this configuration's.

**Why this priority**: the classes are the inventory's purpose; a list
with no classes leaves the teardown where it started.

**Independent Test**: every resource carries exactly one class and one
line of evidence; no resource is "this configuration's" without a
record or the operator's decision behind it.

**Acceptance Scenarios**:

1. **Given** a resource the system's records name, **When** it is
   classified, **Then** it is "this configuration's, recorded", unless
   the configuration needs it to run at all (scenario 5).
2. **Given** a resource that carries this configuration's mark or name
   but no record names, **When** it is classified, **Then** it is
   "this configuration's, unrecorded", and it is listed for the
   operator's decision; specification 001 removes it only on that
   decision.
3. **Given** a resource this configuration uses but did not make and
   does not own (the account's networking, the state backends, the
   identity state, the identity pool CI signs in through, which the
   configuration only reads), named by the
   configuration's declarations or by the operator's list of shared
   things in `_private/` (FR-014), **When** it is classified, **Then**
   it is "shared, kept", its evidence names which of the two placed
   it, and nothing in 001 may remove it.
4. **Given** a resource with no record, no mark and no other evidence
   linking it to this configuration, **When** it is classified,
   **Then** it is "not this configuration's", and it is never touched;
   a resource the evidence cannot settle is the operator's to place,
   and until the operator places it, it counts as "not this
   configuration's".
5. **Given** a resource the system's records or state record as made
   and that the configuration needs to run at all (the CI sign-in
   roles its bootstrap root makes, its state files), **When** it is
   classified, **Then** it is "this configuration's foundation,
   kept", its evidence names both the record and the need, and
   specification 001's reset keeps it.

---

### User Story 3 - The inventory is still true when the teardown starts (Priority: P2)

Between the inventory and the reset, time passes: a release is
proven, a proof leaves something behind, someone makes something by
hand. The operator re-takes the inventory just before each destructive
run of specification 001 and sees what changed since the classified
one.

**Why this priority**: a classification that has gone stale is a
guess again.

**Independent Test**: the inventory is re-taken and compared with the
classified one; the comparison names every resource added, removed or
changed since, and the added ones carry no class until classified.
When every one is classified and the operator accepts the re-take
(FR-015), it becomes the classified inventory and the check reports
"differences: 0".

**Acceptance Scenarios**:

1. **Given** the classified inventory, **When** it is re-taken with
   nothing changed, **Then** the comparison reports no difference.
2. **Given** a resource made since the classified inventory, **When**
   the inventory is re-taken, **Then** the comparison names it as new
   and unclassified, and 001's teardown does not start until it is
   classified and the operator has accepted the re-take (FR-015).
3. **Given** a re-take with a resource still unclassified, **When**
   the operator asks to accept it, **Then** the script refuses and
   names how many are unclassified.

### Edge Cases

- **Read-only, always.** Taking the inventory creates, changes,
  starts, stops and deletes nothing, in either place; it reads. A
  machine that is stopped stays stopped.
- **A listing that needs switching on.** Where a cloud lists a kind,
  or lists across regions, only through a service that is not switched
  on (Google's Cloud Asset API not enabled on the project; no AWS
  Resource Explorer index in the account), the inventory does not
  switch it on. It reads that kind another way, service by service and
  region by region, or names it as unread (FR-004).
- **Kinds the system never makes.** The account holds kinds of
  resources this system has never created (other projects' databases,
  functions, queues). They are listed and classified like any other;
  being of a kind the system never makes is evidence for "not this
  configuration's", not a reason to leave them out.
- **Global and per-region things.** Some resources belong to no region
  (identities, roles, buckets' names, DNS); they are listed once.
- **Things inside things.** A snapshot behind an image, a network
  interface on a machine, a disk on an instance: each is listed and
  classified, and the inventory says which resource it belongs to, so
  that the teardown removes the whole of a thing and nothing of a
  neighbour.
- **What a live proof left behind.** A release's or a provider
  family's live proof may have left resources with no record here.
  They carry the proof's mark or name; they are "this configuration's,
  unrecorded" when the mark is this configuration's, and otherwise the
  operator's to place.
- **The Okta and OPA objects** are not in either cloud and are outside
  this inventory. They are carried unchanged by 001 (its FR-008).
- **The local docker daemon** is not an account and is outside this
  inventory; 001 handles its containers by this configuration's mark.
- **Cost.** A listing call that bills when made (AWS's cost-reporting
  service charges for each request, for example) is not made, but
  named unread as "would bill" (FR-002), and making it is the
  operator's decision. The AWS account is shared, so its bill is not
  only the operator's. The operator's decision D3 at planning allows
  the reads of the state files (FR-006; about twenty priced requests
  a take, each state file's read and its re-check at the end, a small
  fraction of a cent) and, after the first take's list
  is seen, the two bucket listings; AWS's cost-reporting service is
  never called.
- **A long sweep.** Making every listing call in every region is many
  calls and takes time; the inventory says how long the take ran. A
  call the cloud throttles is retried, and one that still fails is
  named unread, never dropped.
- **Answers that nothing can exist.** Most of the listing calls fail
  in the normal way: a region the account has not switched on, a
  service a region does not offer, a Google service the project has
  not enabled. Each counts as answered and empty (FR-002), with the
  cloud's reason kept in `_private/`, so the unread list holds only
  what truly could not be read. A Google service that was disabled by
  force while it still held resources cannot be read without enabling
  it again (FR-001); the inventory cannot see such resources, and says
  so as a limit of the take.
- **The accounts change during the sweep.** A machine launched halfway
  through may be listed without its disk. The script does not start
  while this repository's CI is running and marks a take unsettled if
  a run began during it (FR-017); anything else that changed is a
  difference at the next re-take.
- **Nothing found is published.** The inventory stays in `_private/`
  (FR-008), so specification 001's teardown list, derived from it, is
  read by the operator on the operator's machine and has no committed
  copy; what 001 removed is recorded by 001's own runs.
- **Credentials.** The inventory is taken with the operator's own read
  access; no new identity, role or key is created for it.
- **A sign-in that expires mid-sweep.** The operator's AWS session
  lasts less than an hour and renews itself; a long sweep outlives it.
  A call refused because the session expired is retried once a session
  is back and never counts as unread (FR-018).
- **A finding that is a problem now.** A resource found billing with no
  owner, or exposed to the world, is reported to the operator at once,
  as "urgent: N" on the terminal and its details in `_private/`
  (FR-010); doing anything about it is the operator's decision and no
  part of this specification. Some of these may be other work's in the
  shared account; those are reported and ask for nothing (FR-010), and
  that is why the details never reach the terminal or a public record.
- **Evidence without disclosure.** A task's record proves its work by
  the FR-012 counts (for example "this configuration's, recorded: 14;
  unread: 0; unclassified: 0; differences: 0"); how much the other work
  in the shared account holds is never counted in public.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Taking the inventory MUST change nothing in either place:
  it reads, and it creates, changes, starts, stops and deletes nothing.
  It switches nothing on to read with, not even a cloud's own free
  listing service (an API enabled on the project, an index made in the
  account); it reads with what is already switched on.
- **FR-002**: The inventory MUST cover the AWS account and the Google
  Cloud project this configuration declares, in every region (unless
  the operator restricts the regions, as below), and every
  kind of resource the two clouds can list in them, not only the kinds
  this system can create or that bill. "Every kind" is every read-only
  listing call the clouds' own command-line tools offer that needs no
  input, made in every region (and once for what belongs to no
  region); each call either lists what it finds or, failing or
  refused, is named unread (FR-004). No list of kinds is chosen by
  hand. A call that fails with the cloud's own answer that nothing of
  that kind can exist there (the region is not switched on for the
  account, the service is not offered in the region, the Google
  service is not enabled on the project) counts as answered and empty,
  its reason recorded in `_private/`; any other failure (access
  refused, throttled past its retries, an unknown error) is unread. A
  call's answer is read by its kind, from a reviewed and committed
  table (the operator's decision D2 at planning): its items are
  resources unless a reasoned line says the call lists what the cloud
  offers, a history, a view of things another call lists, or the
  signed-in caller, in which case the call is still made, to prove it
  answers, and lists no resource; a call that can be limited to this
  account by an optional setting is made with it. A
  call known to bill when it is made is not made: it is named unread
  with the reason "would bill"; the operator MAY allow it, and it
  waits for a decision only when FR-004 says it asks; the
  script keeps the list of such calls, and the inventory names the
  list it used.
  **The operator MAY restrict the regions a take reads** (amended
  2026-12-16), account by account, in the operator's private
  settings: these name each account under the type of its cloud, by
  the identifiers that cloud needs, and give it its own list of
  regions, which holds for every take until it is removed. An account
  with no list is read in every region. For an account with a list:
  - the take makes its per-region calls in the listed regions alone; a
    Google Cloud zone is read when its region is listed;
  - what belongs to no region is always read, and so is a call that
    answers for every region in one request; what such a call lists
    is kept, wherever it sits;
  - a list restricts its own account and no other;
  - the settings never add an account to what the inventory reads: no
    take is started when they name an account that is not one of the
    places this configuration declares;
  - no take is started, and the refusal names the regions, when the
    list holds a name that is no region of its account, or when it
    leaves out a region in which a runtime of this configuration is
    declared for that account, so that a restriction never hides what
    this configuration's records name (the operator's decision of
    2026-12-16: "Stop at once, name the region");
  - a region left out is neither read nor unread: nothing in it is
    listed, nothing in it asks for a decision, and the take makes no
    statement about it. The take names its restriction and the
    regions it left out, in `_private/`.
- **FR-003**: Every resource listed MUST carry its kind, where it is,
  what it belongs to (for a part of another resource), whether it
  bills, and the evidence about who made it.
- **FR-004**: A region or a kind the operator's access cannot read,
  or that can be read only by switching something on (FR-001), MUST be
  named in the inventory, with its reason (an answer that nothing can
  exist there is not unread: FR-002). It needs the operator's
  decision, and the inventory MUST NOT be counted complete while it
  is left without one, only when it is one of these (amended
  2026-12-16):
  - a listing call whose resources this configuration's records or
    declarations can name, or that lists the parts and the leftovers
    of such kinds (snapshots, network interfaces, security group
    rules, the listing of tags), left unread in a region the take
    reads. These calls are named in one reviewed, committed table;
  - a state file the records name that could not be read (FR-006);
  - a resource a record names, of a kind a call does list, that the
    call did not find (FR-006's finding).

  Every other unread thing is reported: the take names it and counts
  it by its reason, in `_private/`, and it asks for nothing. That is
  every other call (refused, answered in a way the script has no line
  for, not proven read-only, known to bill, timed out, throttled),
  and a thing only a record names, of a kind no call lists (the
  operator's decision of 2026-12-16: "No entries; just list them").
- **FR-005**: Every resource MUST be placed in exactly one of five
  classes: "this configuration's, recorded"; "this configuration's
  foundation, kept"; "this configuration's, unrecorded"; "shared,
  kept"; or "not this configuration's", each with its evidence. A resource the evidence cannot settle is the operator's
  to place and counts as "not this configuration's" until placed.
- **FR-014**: A resource is "shared, kept" on one of two pieces of
  evidence, and its evidence names which: the configuration (its
  declarations name it and do not create it, such as the networking
  its machines launch into, its state backends, the identity pool CI
  signs in through, which it only reads), or the operator's list of shared things in `_private/`, for
  those the configuration does not name. The script reads both and
  guesses at neither. A resource the configuration needs to run at all
  that this configuration's records or state also record as made is
  not "shared, kept" but FR-016's class.
- **FR-016**: A resource that this configuration's records or state
  record as made (FR-006) and that the configuration needs to run at
  all (its CI sign-in roles, its state files, the other parts its
  bootstrap root makes) MUST be "this configuration's foundation,
  kept": its evidence names both the record and the need, and
  specification 001's reset keeps it. Each OpenTofu state file
  `meta-state/state-locations.yaml` names, and the bootstrap root's
  state file, is a record of itself as made, and is found when its
  read answers, so the state files are "this configuration's
  foundation, kept"; something a state file only reads as a data
  source (the Google identity pool and its provider, the read service
  account, the AWS OIDC provider CI signs in through, when it is read
  so) is "shared, kept" (the operator's decision C1b at the analysis).
- **FR-006**: Every resource the system's records name MUST be found in
  the inventory; one that is not is reported as a finding. The system's
  records are `meta-state/`, every OpenTofu state file
  `meta-state/state-locations.yaml` names, and the bootstrap root's
  state file, whose place the committed emission gives (the operator's
  decision D4 at planning), all read without changing or locking them.
  A record that gives only a name, one that several resources of a
  kind can bear (a disk's name, in each zone), is a record of a
  resource of that name only when the resource carries this
  configuration's mark; any other resource of the name is the
  operator's to place (amended 2026-12-17). A name that only one
  resource of its kind in the place can bear (a role's, a bucket's)
  is that resource's identifier, whatever it looks like (research
  R6). A state file that cannot be read is named unread
  (FR-004), and the operator decides it by name: accepting it accepts
  that nothing it would have recorded counts as recorded (a fix after
  the analysis, widening the operator's decision C1a); the
  identity root's Okta and OPA objects are not in either cloud and are
  skipped.
- **FR-007**: The inventory MUST be re-takeable by one command, and a
  re-taken inventory MUST be comparable with the classified one,
  naming every resource added, removed or changed since. A resource is
  changed only when something that could change its class or its cost
  changed: its marks (tags or labels), its name, what it belongs to,
  its creator, the record or state file that names it, or whether it
  bills. Its power state, size, timestamps and other fields are
  compared and kept in `_private/`, but are not differences. Nor is
  the place its record has in a list of `meta-state/`: disposing of
  one build moves every later one up, and changes none of them
  (amended 2026-12-17). The command is a script of this repository's
  own, outside the files the release owns (constitution VI), run on
  the operator's machine and never in CI (a public repository's job
  logs are public).
- **FR-017**: The script MUST NOT start a take while a run of this
  repository's workflow is in progress, and MUST look again when the
  sweep ends: if a run started during the sweep, the take is marked
  unsettled, and the check (FR-013) fails until the inventory is
  re-taken. Looking at the workflow's runs only reads. Every take
  records when it started and ended. Changes the script cannot see
  coming (a live proof, other work in the shared account) are found by
  the next re-take and accepted as any difference is (FR-015).
- **FR-018**: A listing call that fails because the operator's
  sign-in session expired MUST be retried once a session is back, and
  MUST NOT count as unread. If no session comes back within the
  script's wait (for example 30 minutes), the take stops and is marked
  unsettled, as in FR-017, and is started again later; a stopped take
  is never continued.
- **FR-015**: A re-take MUST become the classified inventory only by
  the operator's acceptance: one command of the script, run on the
  operator's word, and refused while any resource in the re-take is
  unclassified. On acceptance, an unchanged resource keeps its class
  while what gave it still stands: the rules judge every one again in
  each re-take, as a first take would, and it keeps its class when
  they give the same one, with its evidence as they find it now. One
  the operator placed anywhere but on specification 001's teardown
  list stays there after its entry is gone, with the evidence it had,
  until the operator's list of shared things names it or, when it was
  placed as "not this configuration's", the configuration keeps it.
  One the rules would newly put on that list reaches it only when the
  operator confirms it, unless it is a part that already took its
  class from the resource it belongs to (amended 2026-12-17). A
  changed one takes the class the rules now give it, and only when the
  operator confirms it, one at a time (aligned with the design by the
  analysis's finding F4); so does a changed one that the operator's
  approval puts on the teardown list. A changed resource that was and
  stays "not this configuration's" needs no confirmation; the
  comparison still names it (amended 2026-12-16; the counted line of
  the operator's decision D6 at planning is retired). Two takes are
  compared over the regions both read (FR-002): a resource in a region
  only one of them read is neither added nor removed, and the
  comparison names those regions. The classified inventory a re-take
  replaces is kept in `_private/` beside it, never overwritten.
  Nothing else resets the differences.
- **FR-013**: The script MUST have a check that passes (exit 0) only
  when the latest inventory has 0 unread, 0 unclassified and 0
  differences from the classified one, and fails otherwise; what it
  prints to the terminal is the FR-012 counts. This check is the
  specification's acceptance (constitution II). It also fails while
  "urgent: N" (FR-010) is above 0, and while the latest inventory, not
  yet accepted, takes something off specification 001's teardown list
  that the accepted one holds on it (amended 2026-12-17). Unread is
  counted as FR-012 says, and urgent as FR-010 says; for a take whose
  regions were restricted (FR-002) the check judges the regions it
  read. Beyond the FR-012 counts it prints only "urgent: N", a line
  that says so when the take's regions were restricted, and one status
  line with no count and no resource: `check: passed`, or `check:
  failed:` and the reasons by name (the operator's decision F2 at the
  analysis).
- **FR-008**: No part of the inventory MUST be committed: the
  inventory, its classes, its evidence and its comparisons are kept in
  `_private/`, which this repository never commits (constitution V).
  What is committed is how to take it (the command, its recipe and
  this specification), never what it found. The operator's own
  hand-written files (the decisions and the list of shared things)
  are also copied, after every change, to a directory the operator
  names outside every repository, so that `just mirror-clean`, which
  removes `_private/`, cannot erase them (the operator's decision D7
  at planning); that copy is never committed either.
- **FR-012**: The public records of this work (`tasks.md`, the specs
  index, commit messages) MAY carry only these counts as evidence: the
  number of resources "this configuration's, recorded", "this
  configuration's foundation, kept", "this configuration's,
  unrecorded" and "shared, kept", and the numbers
  unread, unclassified and different. "Unread" there is the unread
  things that ask for the operator's decision (FR-004) and have none.
  They MUST NOT carry a count of
  "not this configuration's", nor any resource's name, identifier,
  region or tag. A public record of an inventory taken with its
  regions restricted (FR-002) MUST say that it was restricted, and
  does not name the regions.
- **FR-009**: Specification 001's teardown list (the list of what its
  reset would delete) MUST be derivable from the inventory: the "this
  configuration's, recorded" class, plus the "this configuration's,
  unrecorded" resources the operator approves, and nothing else; "this
  configuration's foundation, kept" and "shared, kept" are never on
  it. Nothing is on it unless this system made it (the operator,
  2026-12-16: "We only control what we create"): a record this system
  wrote says it made the resource; or the resource is a part of one
  that is on the list; or it carries this configuration's own mark and
  the operator approved it. A part of several resources is on it only
  when every one of them is, whatever else shows that this system made
  it. The script refuses an approval of anything else, and an approval
  of what this configuration keeps or the operator's list of shared
  things names, even when this system made it (amended 2026-12-17);
  the list gives, for each resource, the evidence that this system
  made it. A resource that was there before, or that somebody else
  made, is never on the list, whatever a decision says. Making the
  list deletes nothing.
- **FR-010**: A resource found billing with no owner, or open to the
  world, MUST be reported to the operator when it is found: the script
  prints "urgent: N" and writes the details of every finding to a file
  in `_private/` whose path it prints. N counts, and the check
  (FR-013) fails on, only the findings on a resource that is this
  configuration's (recorded, foundation or unrecorded), is "shared,
  kept", or is not yet classified; a finding on a resource that is
  "not this configuration's" is in the same file, marked as such, and
  asks for nothing (amended 2026-12-16). Nothing is done about the
  resource here; a finding stops counting in N once the operator's
  decision about it is recorded in `_private/`. "urgent: N" is not one
  of the FR-012 counts and never reaches a public record.
- **FR-011**: Specification 001's FR-000 and its row in
  `specs/README.md` MUST name this specification as the one it waits
  for.

### Key Entities

- **A place**: the AWS account or the Google Cloud project this
  configuration declares, and its regions.
- **A resource**: one thing a cloud can list in a place, with its kind,
  its location, its parent (if it is a part of another), its cost, and
  the evidence about its maker.
- **A class**: one of the five: this configuration's and recorded;
  this configuration's foundation, kept; this configuration's and
  unrecorded; shared and kept; not this configuration's.
- **Evidence**: a record of this system (in `meta-state/` or an
  OpenTofu state file), a mark (tag or label), a name,
  a creation date, a creator, a declaration of the configuration, an
  entry in the operator's list of shared things, or the operator's
  decision.
- **The operator's list of shared things**: the shared resources the
  configuration does not name, written by the operator; kept in
  `_private/` only.
- **The classified inventory**: the inventory with every resource
  classified, the one specification 001 starts from; kept in
  `_private/` only. It changes only by the operator's acceptance of a
  re-take (FR-015); each one it replaces is kept beside it.
- **A comparison**: a re-taken inventory set beside the classified one:
  the resources added, removed and changed (FR-007's fields), and,
  apart, the other fields that moved, which are not differences.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% of FR-002's listing calls, in every region the
  take reads, either
  answered (and what they found is listed) or are named unread; two
  settled inventories (FR-017) taken with nothing changed between them
  list the same resources. Where other work changes the account
  between every two takes, the two list the same resources but for
  those changes, each difference shown to be one (Clarifications,
  2026-12-16).
- **SC-002**: 100% of the listed resources carry exactly one class and
  its evidence; 0 resources are "this configuration's" without a record
  or the operator's decision behind it.
- **SC-003**: 100% of the resources the system's records name are
  found in the inventory, or each one missing is reported.
- **SC-004**: 0 resources in either place are created, changed,
  started, stopped or deleted by taking the inventory; the strict state
  query passes before and after.
- **SC-005**: A re-taken inventory is compared with the classified one
  in one command, and the comparison names every difference; the
  script's check (FR-013) exits 0 at the end of this work.
- **SC-006**: 0 lines of the inventory, its classes or its comparisons
  reach a commit of this repository; the public-safe gate passes on
  every commit of this work; each task's evidence is the FR-012 counts
  and nothing more.
- **SC-007**: 0 resources are on the teardown list without evidence
  that this system made them (FR-009); an approval of anything else
  is refused.

## Assumptions

- "Both accounts" are the AWS account and the Google Cloud project the
  configuration declares today (its `aws-east2-runtime` and
  `gcloud-east1` runtimes). The example accounts in its declarations
  (`123456789012`) are not real and are not inventoried. Okta, OPA and
  the local docker daemon are not accounts in this sense.
- The operator's own access reads both places; for AWS that is the
  operator's signed-in session. If it cannot read something, FR-004
  says what happens.
- The inventory is taken on the system release this repository pins
  today; it needs no new release of the system. The command is this
  repository's own script (FR-007); how it reads each cloud, with what
  is already switched on (FR-001), is the plan's.
- The Google Cloud project may turn out to hold nothing but this
  configuration's resources and what it shares; the inventory shows it
  rather than assuming it.
- This specification removes nothing. Removing is specification 001's,
  run on the operator's word, after this one is complete.

## Amendment, 2026-12-16: only resources ask for a decision

**Adopted 2026-12-16**, on the operator's word, "adopt the amendment
and build it". It was proposed the same day on the operator's word,
"narrow 002 to resources", given when the walk reached its decision
step. The requirements above carry it; this section is the record of
why, and of what was given up.

### Why

The decision step asked the operator for a written decision on every
call-and-region pair the take could not read, and on every urgent
finding. At that step the seven lines read `unread: 23177` and
`unclassified: 13`. Nearly all of the unread pairs were listing calls
of services this configuration makes nothing in, and nearly all of the
urgent findings were on resources that are not this configuration's.
The operator's words: the process "is too labor intensive and
repetitive". Deciding them changed nothing in what specification
001's reset removes or keeps, and every re-take asked for the same
decisions again.

What the reset needs from this specification is narrower: every
resource that is, or may be, this configuration's has a class the
operator stands behind, nothing the records name is missing
unnoticed, and nothing is listed for deletion that this system did
not make.

### What changed

- **What asks** (FR-004, FR-012, FR-013): an unread thing asks for
  the operator only when a record or a declaration can name it. Every
  other unread call is reported.
- **Calls known to bill** (FR-002): not made, and listed; they no
  longer wait for a decision of their own.
- **Urgent findings** (FR-010): all reported; only those on a
  resource that is this configuration's, "shared, kept" or
  unclassified count and fail the check.
- **Re-takes** (FR-015): a changed resource that was and stays "not
  this configuration's" needs no confirmation. Two takes are compared
  over the regions both read.
- **Regions** (FR-002): the operator may restrict the regions a take
  reads, on the operator's words, "I want to be able to restrict
  which regions are read. By default, if no restrictions are
  provided, go ahead and read every region. But if I constrain the
  read, then only read the constrained whitelist of regions." The
  list is written for each account, under the type of its cloud (the
  Clarifications of 2026-12-16).
- **What may be deleted** (FR-009, SC-007): only what this system
  made, on the operator's words in the Clarifications of 2026-12-16.
- **Retired**: the decision that accepts every unread pair of one
  reason by its count (decision B1 of the analysis), and the counted
  confirmation (decision D6 at planning). Nothing they covered asks
  any more.

FR-001, FR-003, FR-005 and the seven rules, FR-007, FR-008, FR-011,
FR-014, FR-016, FR-017 and FR-018 did not change; nor did the five
classes, the operator's decisions that place a resource, or that no
part of the inventory is committed.

### What it gives up, stated explicitly

Before, an accepted inventory said: nothing in either place was left
unread without the operator's written decision. Now it says: every
kind this configuration's records or declarations can name was read
in every region the take read, and every resource found there was
classified; whatever else could not be read is listed, and nobody
decided it. A leftover of this configuration's would be missed when
it is of a kind outside the table and its call was refused. It would
have been missed before as well, under a decision that accepted the
refusal; the difference is the written acceptance.

A restricted take gives up more, and only when the operator restricts
it: an inventory accepted from one says nothing about the regions
left out. A leftover of this configuration's in one of them is not
seen, by that take or by the reset that follows it. The regions in
which this configuration declares a runtime cannot be left out.

### Faults the decision step showed, mended with it

These were against the requirements as they already stood.

- FR-016: the other parts the bootstrap root makes (the sign-in
  roles' inline policies, the read account's bindings) were classed
  "this configuration's, recorded", and so were on the teardown list.
  They are "this configuration's foundation, kept".
- FR-003: a security group rule did not carry the group it belongs
  to, so it never took its group's class.

### The second amendment

The operator asked for a second one on 2026-12-16 ("Propose cutting
to the ~30"): a take makes only the calls of FR-004's table. It is
proposed in the next section, written after this one was built
(T128). It is not adopted, and nothing is built from it.

## Proposed amendment, not adopted: a take makes only the calls that can name this configuration's resources

**Proposed 2026-12-16**, on the operator's word, "Propose cutting to
the ~30". **Not adopted.** No requirement above says what this
section says, no task builds it, and the script does none of it. It
is adopted only on the operator's word, and its tasks are written
then.

### Why

Since the amendment above, a take's listing calls are of two sorts:

- the calls of FR-004's table: 29 of them (16 of AWS, 13 of Google
  Cloud), which list every kind this configuration's records or
  declarations can name and the parts and leftovers of such kinds.
  Their unread outcomes ask for the operator;
- every other call of the catalogue: about 2,700 kinds of AWS call
  in each region and about 900 of Google Cloud. Their unread
  outcomes are reported and decided by nobody, and nearly all of
  what they list is "not this configuration's".

The second sort is nearly all of a take's calls and of its time, and
after the first amendment nothing the reset does depends on it. The
operator's words when the walk stopped: "I allowed this to happen
because I thought the scope was smaller than it actually is."

### What would change

- **FR-002**: "every kind of resource the two clouds can list"
  becomes "every kind this configuration's records or declarations
  can name, and the parts and leftovers of such kinds". A take makes
  the calls of FR-004's table, in every region it reads, and no
  other listing call. The list is still not chosen by hand: the
  table is held, by a test, to what the script's own reading of the
  records and the declarations can name, and each of its calls is
  still proven read-only by the rule the catalogue is derived by.
- **FR-004**: every call a take makes is then one that asks. An
  unread call is always the operator's to decide; the reported sort
  of unread call is gone. A thing only a record names is still
  listed, and asks nothing.
- **FR-005, FR-012**: "not this configuration's" then holds only
  resources of the table's kinds that are not this configuration's
  (other work's instances, images, snapshots, security groups,
  buckets). Other work's resources of any other kind are not listed
  at all, and the inventory says nothing about them.
- **FR-010**: the urgent rules see only the table's kinds. Open
  security groups and their rules, public machine images, open
  Google Cloud firewall rules and roles any principal may assume are
  on it. A database marked publicly accessible is not, and neither
  is a billing resource of any other kind with no owner.
- **SC-001**: "100% of FR-002's listing calls" reads the same and
  means the table's calls.
- **The title and User Story 1** ("everything in the AWS account and
  the Google Cloud project", "an operator sees everything in both
  places") are no longer true as written, and change with it:
  everything this configuration could have made or used is listed
  and classified.

FR-001, FR-003, FR-006 to FR-009, FR-011, FR-013 to FR-018, the five
classes, the seven rules, the operator's decisions, the restriction
of regions, and "only what this system made may be deleted" would
not change.

### What it would give up, stated explicitly

- **The wide look.** The inventory was specified to answer "what is
  in this account that the records do not know about?" for every
  kind. It would answer it for the table's kinds alone. Something
  made for this work by hand, of a kind the system never makes (a
  load balancer, a database, a queue), would not be listed. Today it
  is listed, as "not this configuration's" unless it carries this
  configuration's mark.
- **Other work's resources of other kinds** are no longer seen, so
  nothing about them can be reported: not that one bills with no
  owner, and not that one is open to the world.
- **A kind added to the system later** is seen only once its call is
  on the table. The test that holds the table to the records' tables
  fails when a record or a declaration comes to name a kind the
  table lacks; a kind the system makes and no record names would be
  missed, as it is today when its call is refused.
- **Comparing with an earlier, wide take**: two takes can be
  compared only over the calls both made, as they are compared today
  over the regions both read.

It would give up nothing of what the reset needs: every resource
that is, or may be, this configuration's has a class; nothing the
records name is missing unnoticed; nothing is listed for deletion
that this system did not make.

### What it would gain

A take would make 29 kinds of call where it now makes about 3,600.
How long such a take runs is not known until one is made. The
decision step would hold only resources, findings on them, and the
unread calls of the table.

### The operator's decisions it would need

Each is asked when the amendment is adopted, not before.

1. Whether the wide take stays available on the operator's word (a
   setting, as the regions are), so that the whole account can still
   be read once before a first reset. Recommended: yes, with the
   table as the default.
2. Whether the urgent rules' other kinds (a database marked publicly
   accessible) are added to the table, for a third reason, or left
   unseen. Recommended: left unseen, and said so wherever the
   urgent findings are written.
3. Whether an inventory accepted from a wide take stays the
   classified inventory when the next take is narrow, compared over
   the calls both made. Recommended: yes.
4. The specification's new title.
