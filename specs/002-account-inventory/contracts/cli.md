# Contract: the command `scripts/inventory`

**Specification**: [../spec.md](../spec.md) | **Plan**:
[../plan.md](../plan.md) | **Data model**:
[../data-model.md](../data-model.md) | **Files**: [files.md](files.md)

The command is this repository's own (FR-007). It is run on the
operator's local machine, from the root of the main checkout, and
never in CI. This page is what its tests hold it to.

```text
scripts/inventory <subcommand> [arguments]
```

| Subcommand | What it does | Calls a cloud |
| --- | --- | --- |
| [`take`](#take) | sweeps both places, reads the records, applies the rules, compares | yes, reading only |
| [`classify`](#classify) | applies the rules and the operator's two files again | no |
| [`compare`](#compare) | sets a take beside the classified inventory, or beside another take | no |
| [`accept`](#accept) | makes a take the classified inventory, on the operator's word | no |
| [`check`](#check) | the specification's acceptance (FR-013) | no |
| [`proof`](#proof) | the read-only proof of a take (SC-004) | AWS's audit record, reading only |
| [`teardown-list`](#teardown-list) | derives specification 001's list (FR-009) | no |
| [`catalogue`](#catalogue) | builds or verifies the committed catalogue | public documents only; no account |

## Rules every subcommand keeps

### What reaches the terminal

**Standard output** carries the seven lines below, all seven, in this
order, and nothing else. A subcommand that reports prints them once.

```text
this configuration's, recorded: N
this configuration's foundation, kept: N
this configuration's, unrecorded: N
shared, kept: N
unread: N
unclassified: N
differences: N
```

- `N` is a whole number.
- `unread` counts what asks for the operator's decision and has none
  (FR-004 as amended on 2026-12-16): a call of the committed table
  `data/asking-calls.yaml` left unread, a state file not read, a
  recorded resource its call did not find. An unread thing that asks
  for nothing is not counted here; the take counts it by its reason
  in `findings.json` ([files.md](files.md)), inside the store.
- `differences: -` when there is no classified inventory to compare
  with.
- Every `N` is `-` when the latest take is unsettled or there is no
  take: the script does not vouch for numbers from a take it would not
  accept.
- These are the only counts a public record may carry (FR-012).
  `scripts/inventory check 2>/dev/null` prints exactly them.

**Standard error** carries only lines of these shapes:

| Line | When |
| --- | --- |
| `urgent: N` | after the seven lines, from every subcommand that prints them (FR-010); N counts the findings that ask and have no decision: those on a resource that is this configuration's, "shared, kept" or not yet classified |
| `regions: restricted` | after `urgent: N`, when the take the lines are about was restricted by an account's `regions` in the settings (FR-002, FR-012 and FR-013 as amended on 2026-12-16); it names no region. From `teardown-list`, also when the accepted take the list is drawn from was restricted (T145) |
| `urgent details: <path>` | when N is above 0 |
| `to decide: <path>` | when anything awaits the operator |
| `comparison: <path>` | when a comparison was written |
| `take: <path>` | the take's directory |
| `take: settled` or `take: unsettled: <reason>` | at the end of `take` |
| `took: HH:MM:SS` | at the end of `take` and `proof` |
| `progress: NN% HH:MM:SS` | during `take`, only when standard error is a terminal |
| `waiting for a session: <aws or gcp>, MM of MM minutes` | while the sweep is paused (FR-018) |
| `waiting for the network: <aws or gcp>, MM of MM minutes` | while the sweep is paused for this machine's network (T111) |
| `stale: N decisions, N shared entries` | when entries match nothing |
| `check: passed` or `check: failed: <reasons>` | `check` |
| `proof: passed` or `proof: failed: <reason>` | `proof` |
| `catalogue: matches` or `catalogue: differs: <committed file>` | `catalogue` |
| `no outside copy: settings.copy_to is not set` | from every subcommand that would make the outside copy, when `copy_to` is not set (decision D7) |
| `refused: <sentence>` | a refusal; the sentences are listed below |
| `fault: <type>; exit 70` or `fault: <type> (caused by <type>); exit 70` | a fault in the script; `<type>` is the name of the error's class, never its message (T103) |
| `  <file>:<line> in <function>` | after a `fault:` line, one for each of the script's own frames, deepest first |
| `fault: a refusal off the closed list; exit 70` | a refusal whose sentence or code is not listed below; the sentence is not printed |

Every `<path>` is inside the store. Every `<reason>` and `<sentence>`
is fixed wording from this page. No line on either stream is built
from a resource's name, identifier, region or tag, and none carries a
count of "not this configuration's" (FR-012). `urgent: N` is not a
public count and is never copied into a public record (FR-010).

One exception, added on 2026-12-16: the two refusals about an
account's `regions` in the settings name regions, so that the
operator can mend the list (the operator's decision: "Stop at once,
name the region"). The names are the ones the operator wrote under
`settings.<type>.accounts`, or the regions this configuration's
committed, public `cfg/` declares for its runtimes; never a region
taken from a resource, and never a resource's name. They are for the
operator's terminal: a refusal's sentence is not copied into a public
record, and a public record of a restricted take says "restricted"
and names no region (FR-012). No refusal names an account or a
project: the one about an account the inventory does not read gives
the line of its entry in `decisions.yaml`.

### Exit codes

| Code | Meaning |
| ---: | --- |
| 0 | done; for `check`, passed |
| 1 | `check` failed |
| 2 | the command line is wrong |
| 3 | refused: a run of this repository's workflow is in progress, or the workflow could not be read; no take was started |
| 4 | the take ended unsettled |
| 5 | refused: the store |
| 6 | refused: acceptance |
| 7 | refused: no session for a place, or signed in to another account or project |
| 8 | `proof` failed |
| 9 | refused: the operator's files, or the mark |
| 70 | a fault in the script: the `fault:` lines name its type and where in the script it happened, never what it was about |

### Refusals

| Code | Sentence |
| ---: | --- |
| 3 | `a run of this repository's workflow is in progress` |
| 3 | `the workflow's runs could not be read` |
| 5 | `the store is not ignored by git` |
| 5 | `something under _private is tracked by git` |
| 5 | `this is a linked worktree; run from the main checkout` |
| 5 | `this is CI; the inventory is never taken in CI` |
| 5 | `generated/account-inventory exists; the store's name is taken` |
| 5 | `the repository's root could not be found` |
| 6 | `the take is unsettled` |
| 6 | `N unclassified, N unconfirmed` |
| 6 | `that is not the latest take` |
| 7 | `no session: <aws or gcp>` |
| 7 | `signed in to another account or project: <aws or gcp>` |
| 9 | `decisions.yaml does not read: line N` |
| 9 | `shared.yaml does not read: line N` |
| 9 | `two decisions about the same thing: <ref> and <ref>` |
| 9 | `no recorded resource carries the mark this script computed` |
| 9 | `a decision approves for teardown what nothing shows this configuration made: <ref>` |
| 9 | `a decision approves for teardown what this configuration keeps: <ref>` |
| 9 | `a decision approves for teardown a part of what stays: <ref>` |
| 9 | `settings.<type>.accounts names an account the inventory does not read: line N` |
| 9 | `settings.<type>.accounts names a region the account does not have: <regions>` |
| 9 | `settings.<type>.accounts leaves out a declared region: <regions>` |
| 2 | `the environment is missing; run: just scripts/init` |

`<ref>` is a reference the operator wrote in a file of the store; it
and the region names of the settings are the only things a refusal
repeats from there. `<type>` is `aws` or `gcp`, the key of the
settings the entry is under. `<regions>` is one region's name or
several, separated by a comma and a space, in the order of the
alphabet.

**The approval that is refused** (FR-009 as amended on 2026-12-16;
SC-007): a `place` decision with `teardown: approved` puts a resource
on specification 001's list, the list of what its reset would delete.
Every subcommand that applies the rules (`take`, `classify`,
`accept`) refuses the decisions file while such a decision names a
resource that nothing shows this configuration made
([files.md](files.md), "Rules"). No entry of `decisions.yaml` can put
another's resource on that list.

It is refused as well, by its own sentence, while such a decision
names something this configuration keeps: its foundation, or what its
declarations name and do not create (rules 1 and 3; the operator's
answer of 2026-12-17 to T144), or what an entry of `shared.yaml` names
(T150). That this configuration made it, or that it carries the mark,
does not help: those two classes are never on the list (FR-009,
FR-016).

The third sentence is for a part of several resources that this
configuration did make (its mark or a record shows it), when all of
them are classified and one is not on the list: removing the part
would take it from the one that stays (T151). Two edits answer it:
write the part `teardown: not approved`, or approve the other
resource, if this configuration made it. While one of those resources
is itself unclassified, or was not seen by the take, nothing is
refused: the part is unclassified with it, so that the question is
asked. An approved part that nothing but its parent shows was made
waits for an unclassified parent in the same way.

### What every subcommand refuses first

Before it reads or writes anything in the store, every subcommand
proves, by asking git, that the store is ignored and that nothing
under `_private` is tracked; that it is in the main checkout; and that
it is not in CI. It writes only inside the store and, for the copy
of the operator's hand-written files, inside the directory
`settings.copy_to` names (decision D7, research R10). It deletes
nothing.

### Which sign-in, and the outside copy

- **AWS sign-in (decision D5)**: the profile that the AWS account's
  entry under `settings.aws.accounts` in `decisions.yaml` names by
  its `profile`, a read-only sign-in the operator already holds; when
  the entry has none, or the account has no entry, the profile the
  runtime declares. The session must be the declared account
  (exit 7).
- **Google Cloud sign-in (T112)**: the access token in the
  environment's `GOOGLE_OAUTH_ACCESS_TOKEN` when the environment has
  that variable: the operator's own, made by `gcloud auth
  print-access-token`. Without the variable, the application-default
  sign-in. The sign-in must read the declared project (exit 7).
  - The token is used as it stands and nothing renews it. A take that
    outlives it waits for a session as for any ended sign-in
    (`--session-wait`) and then ends unsettled (`session lost`): a
    token in the environment cannot come back.
  - The variable set and blank is `no session: gcp` (exit 7), never
    the application-default sign-in: the command that was to make the
    token failed, and reading with another sign-in would hide that.
  - The application-default sign-in is asked for the scope
    `cloud-platform.read-only`. A sign-in that takes its scopes from
    the asker (a service account, or one acted as) then reads only
    the APIs that accept that scope, 61 of the catalogue's 913 Google
    calls; the rest are unread, `access-refused`.
  - The take keeps which of the two it read with (`signed_in_as`),
    never the token and never whose it is.
- **The outside copy (decision D7)**: every subcommand that reads
  `decisions.yaml` and `shared.yaml`, and `accept`, copies them and
  the classified inventory's pointer to `settings.copy_to` when they
  changed since the last copy. With no `copy_to`, it says so on
  standard error and goes on.

### The four allow-lists every AWS request passes

Every AWS request the script sends goes through one guarded sender,
and passes exactly one of four allow-lists (research R2), whose name
is written with the request in the take's `requests.jsonl`
([files.md](files.md)):

| Allow-list | What it lets through | Sent by |
| --- | --- | --- |
| `catalogue` | the committed catalogue's operations whose `send` is `yes`, and the `would-bill` ones the decisions file allows | `take`'s sweep |
| `state-files` | `s3:GetObject` on the buckets and keys the records name, and the same read with `IfNoneMatch` for the entity-tag re-check | `take`, reading the records |
| `audit-record` | `cloudtrail:LookupEvents` alone (decision D10) | `proof` alone |
| `session-probe` | `sts:GetCallerIdentity`, and the region read (`account:ListRegions`, `ec2:DescribeRegions`) | `take`'s session probes and region read |

Not every AWS request is a catalogue operation: the state-file reads,
the audit record and the probes are allowed by name on their own
lists. Every Google request is a GET, recorded with the list `get`.
The sign-in libraries' own requests (AWS credentials and token
renewal, Google's token refresh) and their credential caches on disk
are theirs, not the script's, and are a named limit of the proof
(research R13). With the token in `GOOGLE_OAUTH_ACCESS_TOKEN` there
is no token refresh: the script's only requests to Google are its
GETs. That token can write, as the operator can; what keeps the take
read-only on Google Cloud is the sender, which can send GET and
nothing else, and the take's own record of every request it sent.

## `take`

```text
scripts/inventory take [--session-wait MINUTES] [--network-wait MINUTES] [--workers N]
```

| Argument | Default | Meaning |
| --- | --- | --- |
| `--session-wait` | 30 | how long the sweep waits for a session to come back before it stops (FR-018) |
| `--network-wait` | 60 | how long the sweep waits for this machine's network to come back before it stops (T111, research R5) |
| `--workers` | 24 | calls in flight at once; never more than one for one service in one region |

**Does**, in order:

1. Reads and checks `decisions.yaml` and `shared.yaml` (exit 9).
   - 1a. Checks that each account under `settings.<type>.accounts` is
     a place of this tree: the AWS account, or the Google Cloud
     project, that `bootstrap.yaml` names and a runtime declares. An
     entry for any other account is refused (exit 9) by its line. The
     tree alone is read: no session is asked for and no call made.
2. Probes a session for each place, AWS under the sign-in decision
   D5 chooses, through the `session-probe` allow-list, and checks it
   is the declared account and project (exit 7).
3. Asks GitHub for this repository's workflow runs (exit 3).
   - 3a. Only when an account of the settings has its `regions`:
     makes step 5's reading now, before the take's directory exists,
     and lays each account's list over its own place (below, "The
     regions a take reads"). A list it refuses (exit 9) starts no
     take and leaves nothing in the store.
4. Makes the take's directory and writes its start.
5. Reads the regions and their status, and the project's enabled
   services (already read, when step 3a ran). An AWS region reading
   the account refuses
   (`account:ListRegions` or `ec2:DescribeRegions`) is a limit of the
   take, and the regions are read by the other; when both are refused,
   every regional call is unread at `-` (every region) by the
   refusal's reason, as for a Google project whose regions cannot be
   read (FR-004; tasks.md, T102).
6. Reads `meta-state/`, the declarations, and the state files the
   decisions file allows.
7. Makes every listing call of the catalogue in every region that is
   on and that the settings did not leave out: every one ends
   as answered, answered and empty, or unread (data model,
   "Listing-call outcome"). A call on the would-bill list is sent
   only when the decisions file allows it.
8. Checks the state files' entity tags again, and asks GitHub again.
9. Writes its end and its state, settled or unsettled.
10. When settled: applies the rules, compares with the classified
    inventory, finds what is urgent, writes what awaits the operator.

**The regions a take reads** (FR-002 as amended on 2026-12-16; the
operator: "By default, if no restrictions are provided, go ahead and
read every region. But if I constrain the read, then only read the
constrained whitelist of regions."):

- With no account in the settings, or none that has `regions`, every
  region that is on is read, as before.
- An account whose entry has `regions` is read in the listed regions
  alone, and their zones. Each account's list is its own: an account
  with no entry, or an entry with no `regions`, is read whole, so
  restricting AWS does not restrict Google Cloud.
- The calls that answer for every region at once (`global`) are
  always made.
- A region left out is neither read nor unread: no call is made
  there, none is counted as unread, and nothing asks about it.
  `take.json` records the restriction and marks each region left out
  ([files.md](files.md)).
- Refused before the take starts (exit 9), naming the type and the
  regions: a name on an account's list that is no region of that
  account (a region of the other cloud among them); and a list that
  leaves out a region in which this configuration's `cfg/` declares
  a runtime of that account (a runtime that names the account's id,
  or the project's). A record or a declaration names something
  there, so the take would be blind to this configuration's own
  resources (the operator's decision: "Stop at once, name the
  region"). The accounts are judged in the order they are written,
  and the first that cannot be followed is the one named.
- An account whose regions could not be read (step 5) cannot be
  restricted: the take says so in its limits, and that account's
  regional calls are unread as step 5 says.
- A recorded resource that a restricted take does not find among the
  regions it read is still unread as `recorded-not-found`, and asks.

**Reads**: the tree (`cfg/`, `bootstrap.yaml`, `meta-state/`,
`generated/bootstrap/providers.tf`); the store's `decisions.yaml`,
`shared.yaml`, `classified/`.

**Writes**: `takes/<take-id>/` whole ([files.md](files.md)).

**Prints**: the seven lines when settled, nothing on standard output
when unsettled or when step 10 refuses (Exits); on standard error `urgent: N`, `regions: restricted`
when the take was restricted, the paths, `take: settled` or `take:
unsettled: <reason>`, `took:`.

**Unsettled reasons**: `a workflow run started`; `the workflow could
not be read`; `session lost`; `network lost`; `records moved`;
`interrupted`.

**Exits**: 0 settled; 4 unsettled; 3, 5, 7, 9 refused before
starting; 9 as well at step 10, after the sweep, when the rules
refuse: the mark, or an approval for teardown that cannot stand.
Nothing is then on standard output, and the last line is `refused:
…`, not `take: settled`. The take itself is settled, and it is kept:
mend what the line names and run `classify`, which does step 10
again. Another take is not needed. For an approval that is the entry
the line names; for the mark, whatever made the value differ: the
`id` of `cfg/_config.yml`, or the script's copy of the system's rule
(research R7, "The mark").

A take is never continued. A second `take` makes a new one.

## `classify`

```text
scripts/inventory classify [--take TAKE-ID]
```

Applies the rules (research R7) and the operator's two files to a
settled take, the latest unless one is named. Makes no call.

**Reads**: the take; `decisions.yaml`; `shared.yaml`; `classified/`.

**Writes**: a new classification in the take's directory beside the
earlier ones (`classes-<n>.jsonl`), `to-decide.yaml`, `urgent.json`,
`findings.json`, `comparison.json`.

**Prints**: the seven lines; `urgent: N`; `regions: restricted` when
the take was restricted; the paths.

**Exits**: 0; 5, 9 refused; 6 with `the take is unsettled`.

`to-decide.yaml` holds only what asks (FR-004, FR-010 and FR-015 as
amended on 2026-12-16; [files.md](files.md)). The accounts of the
settings and their `regions` are used by `take` alone: `classify`
reads the take as it was made, and a change of a list changes
nothing until the next take.

## `compare`

```text
scripts/inventory compare [--take TAKE-ID] [--against TAKE-ID]
```

Sets a take (the latest unless named) beside the classified inventory,
or beside the take `--against` names. The second form is the
same-twice test of SC-001.

Two takes are compared over the regions both read (FR-015 as amended
on 2026-12-16): what only one of them holds, in a region the other's
restriction left out, is no difference, and the comparison names the
regions it could not compare (`regions_not_compared`,
[files.md](files.md)). A restricted take can therefore be set beside
an unrestricted one, and SC-001's same-twice test holds for two takes
of the same restriction.

**Writes**: `comparison.json`, or `comparison-against-<take-id>.json`.

**Prints**: the seven lines, `differences` being this comparison's;
`comparison: <path>`.

**Exits**: 0 whatever the number: `compare` reports, `check` judges.

## `accept`

```text
scripts/inventory accept TAKE-ID
```

Makes the named take the classified inventory (FR-015). The take's id
is typed out, so that accepting is never a slip of the hand; it must
be the latest take.

**Refused** (exit 6) while the take is unsettled, any resource is
unclassified, or any changed resource, or one held like it, is
unconfirmed; the refusal says how many. A changed resource that was
"not this configuration's" and still is needs no confirmation (FR-015
as amended on 2026-12-16); one the operator approved for teardown does
(T155), and so does an unchanged one the rules would newly put on the
teardown list (T160). It applies the rules once more before it freezes
anything, so an approval for teardown that nothing supports, or of
something this configuration or the operator keeps, or of a part of
what stays, is refused here too (exit 9).

**Writes**: `classified/<take-id>/` (the frozen classification and
copies of `decisions.yaml` and `shared.yaml` as they stood), one line
more in `classified/history.jsonl`, `classified/current`, and the
take's `urgent.json` again, judged beside the classes just frozen
(T145). The inventory it replaces is left exactly as it was.

**Prints**: the seven lines, now with `differences: 0`; `urgent: N`;
`regions: restricted` when the take was restricted; `stale: …` when
an entry of the operator's files matches nothing, and so took no
effect (T153).

**A decision written after an acceptance** changes nothing in the
classified inventory, nor in the list drawn from it, until the next
take is accepted. The take that already is the classified inventory is
accepted again by writing nothing (exit 0). So an approval that is
withdrawn, or a new entry of `shared.yaml`, takes a resource off the
list only through a new take, classified and accepted. Once a take
made after the accepted one says that something is off the list,
`check` fails, and `teardown-list` with it, until that take is
accepted (T161). `classify` on the accepted take judges its urgent
findings beside the frozen classes: a decision written since silences
none of them by moving the resource's class (T156).

**To withdraw an approval**, change its entry to `teardown: not
approved`, or give the resource another class: it stays placed and
asks nothing. Deleting the entry withdraws it as well, and the rules
judge the resource again at the next take (T149): one with this
configuration's mark asks, but a part of something on the list, with
nothing of its own that asks, follows its parent and is still on it.
To keep such a part off the list, write `not approved`. An entry of
`shared.yaml` about an approved resource does not withdraw the
approval by itself: the approval is refused until it is changed or
removed (T150).

## `check`

```text
scripts/inventory check
```

The specification's acceptance (FR-013, constitution II). Makes no
call and writes nothing.

**Passes** (exit 0) only when all of these hold:

- there is a take, and the latest one is settled;
- there is a classified inventory;
- `unread`, `unclassified` and `differences` are 0;
- `urgent` is 0;
- the latest take takes nothing off the list: no resource on the list
  drawn from the classified inventory has, in the latest take's own
  classification, a settled class that is off it (FR-013 as amended
  on 2026-12-17; T161).

`unread` and `urgent` are the counts of what asks (above): an unread
call outside the table of calls that ask, and a finding on a resource
that is "not this configuration's", fail nothing. A restricted take
can pass: the regions it left out are neither read nor unread, and
the line `regions: restricted` says, each time, that the inventory
is of the regions the operator chose and not of the whole account
(FR-013 as amended on 2026-12-16).

A settled take whose step 10 was refused (`take`, Exits) has no
classification yet: each of its resources counts as `unclassified`,
in `check` and in `compare` alike, until `classify` runs without a
refusal.

The last condition is for what can move a class while the resource
itself does not change: `decisions.yaml` and `shared.yaml`, and this
repository's `cfg/`, `bootstrap.yaml` and `meta-state/`. `accept`
answers it. It speaks of nothing else: a resource that still waits
for the operator is `unclassified`; one the latest take does not hold
is in `differences`, unless that take left its region out; one that
take newly puts on the list fails nothing, since the list in use does
not have it; and the take that is the classified inventory is judged
by its frozen classes, so it never fails for this.

**Prints**: the seven lines; on standard error `urgent: N`, `regions:
restricted` when the take was restricted, and one status line, `check:
passed` or `check: failed: <reasons>`, the reasons being any of: `no
take`; `the latest take is unsettled`; `no classified inventory`;
`unread`; `unclassified`; `differences`; `urgent`; `the latest take
takes something off the list and is not accepted`. They are in this
order, separated by a comma and a space. The status line carries no
count and names no resource: the reasons are named, never counted
(FR-013, the operator's decision F2 at the analysis).

**Exits**: 0 or 1; 5 refused.

## `proof`

```text
scripts/inventory proof [--take TAKE-ID] [--wait MINUTES]
```

The read-only proof of a take (research R13).

1. Reads the take's `requests.jsonl`: every AWS request must be on
   the allow-list its line names (a catalogue operation the take could
   send, a state-file read of a bucket and key the records name, a
   session probe), and every Google request a GET.
2. Asks CloudTrail's event history, in every region that is on, for
   the events made with the access keys the take used, between the
   take's start and its end: every one that carries the take's id in
   its user agent must be read-only, or a reading CloudTrail labels
   otherwise: its source and name a line of the reviewed table
   `data/cloudtrail-labels.yaml` (research R13; tasks.md T106), and
   named in `proof.json` under `labelled`. Events can take some
   minutes to appear; `--wait` (default 15) is how long `proof` waits
   after the take's end before it looks.

**Writes**: `proof.json` in the take's directory.

**Prints**: nothing on standard output; `proof: passed` or `proof:
failed: <reason>`, the reason being `a request outside its
allow-list`, `a request that is not a GET`, `a write in the audit
record`, or `the audit record could not be read`. Its own requests to
the audit record are written in `proof.json`, in the form of
`requests.jsonl`.

**Exits**: 0; 8; 7 with no AWS session.

When the decision D10 of the plan is "no", step 2 is not built and
`proof` is step 1 alone.

## `teardown-list`

```text
scripts/inventory teardown-list
```

Derives specification 001's list, the list of what its reset would
delete, from the classified inventory, and from nothing else
(FR-009): every resource "this configuration's, recorded", and each
"this configuration's, unrecorded" resource whose decision says
`teardown: approved`. "This configuration's foundation, kept",
"shared, kept" and "not this configuration's" are never on it.

Nothing is on the list unless something shows this configuration made
it (FR-009 as amended on 2026-12-16, the operator: "We only control
what we create"; SC-007): a record of this configuration, or, for an
approved resource without one, this configuration's own mark or a
listed resource it is a part of; a part of several is on it only when
every one of them is, whatever else shows that it was made (T151).
Each row carries that evidence. Making the list deletes nothing:
specification 001 reads it, and deletes only on the operator's word.

**Refused** (exit 1, with the check's reasons) unless `check` would
pass: a list drawn from a stale inventory is a guess, and one that
holds what a later take keeps is wrong (T161). A refusal writes
nothing and removes nothing, so a list written before is left as it
was: it is not to be used. Specification 001 takes its list from
this command, run when the list is needed, never from an older file.

**Writes**: `teardown/teardown-<take-id>.json`.

**Prints**: the seven lines; `urgent: N`; `regions: restricted` when
the latest take was restricted, or the accepted one the list is drawn
from; the path. The file says the same of the accepted take
(`restricted`, [files.md](files.md)).

## `catalogue`

```text
scripts/inventory catalogue build
scripts/inventory catalogue verify [--offline]
```

`build` derives the catalogue from the pinned service models and API
descriptions, reads AWS's public Service Authorization Reference for
the access levels, and writes the committed files
([catalogue.md](catalogue.md)). `verify` derives it again and fails
when the committed files differ; `--offline` skips the public
reference and checks the rest. Neither touches an account or the
store. `just scripts/test` runs `verify --offline`; `just
scripts/full-test` runs `verify`.

These files are committed and public: they name the clouds'
operations, never anything in an account.
