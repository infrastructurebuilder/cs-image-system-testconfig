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
| `urgent: N` | after the seven lines, from every subcommand that prints them (FR-010) |
| `urgent details: <path>` | when N is above 0 |
| `to decide: <path>` | when anything awaits the operator |
| `comparison: <path>` | when a comparison was written |
| `take: <path>` | the take's directory |
| `take: settled` or `take: unsettled: <reason>` | at the end of `take` |
| `took: HH:MM:SS` | at the end of `take` and `proof` |
| `progress: NN% HH:MM:SS` | during `take`, only when standard error is a terminal |
| `waiting for a session: <aws or gcp>, MM of MM minutes` | while the sweep is paused (FR-018) |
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
| 2 | `the environment is missing; run: just scripts/init` |

`<ref>` is a reference the operator wrote in a file of the store; it
is the one thing a refusal repeats from there.

### What every subcommand refuses first

Before it reads or writes anything in the store, every subcommand
proves, by asking git, that the store is ignored and that nothing
under `_private` is tracked; that it is in the main checkout; and that
it is not in CI. It writes only inside the store and, for the copy
of the operator's hand-written files, inside the directory
`settings.copy_to` names (decision D7, research R10). It deletes
nothing.

### Which sign-in, and the outside copy

- **AWS sign-in (decision D5)**: the profile `settings.aws_profile`
  in `decisions.yaml` names, a read-only sign-in the operator already
  holds; when it is absent, the profile the runtime declares. The
  session must be the declared account (exit 7).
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
(research R13).

## `take`

```text
scripts/inventory take [--session-wait MINUTES] [--workers N]
```

| Argument | Default | Meaning |
| --- | --- | --- |
| `--session-wait` | 30 | how long the sweep waits for a session to come back before it stops (FR-018) |
| `--workers` | 24 | calls in flight at once; never more than one for one service in one region |

**Does**, in order:

1. Reads and checks `decisions.yaml` and `shared.yaml` (exit 9).
2. Probes a session for each place, AWS under the sign-in decision
   D5 chooses, through the `session-probe` allow-list, and checks it
   is the declared account and project (exit 7).
3. Asks GitHub for this repository's workflow runs (exit 3).
4. Makes the take's directory and writes its start.
5. Reads the regions and their status, and the project's enabled
   services. An AWS region reading the account refuses
   (`account:ListRegions` or `ec2:DescribeRegions`) is a limit of the
   take, and the regions are read by the other; when both are refused,
   every regional call is unread at `-` (every region) by the
   refusal's reason, as for a Google project whose regions cannot be
   read (FR-004; tasks.md, T102).
6. Reads `meta-state/`, the declarations, and the state files the
   decisions file allows.
7. Makes every listing call of the catalogue in every region that is
   on: every one ends as answered, answered and empty, or unread
   (data model, "Listing-call outcome"). A call on the would-bill
   list is sent only when the decisions file allows it.
8. Checks the state files' entity tags again, and asks GitHub again.
9. Writes its end and its state, settled or unsettled.
10. When settled: applies the rules, compares with the classified
    inventory, finds what is urgent, writes what awaits the operator.

**Reads**: the tree (`cfg/`, `bootstrap.yaml`, `meta-state/`,
`generated/bootstrap/providers.tf`); the store's `decisions.yaml`,
`shared.yaml`, `classified/`.

**Writes**: `takes/<take-id>/` whole ([files.md](files.md)).

**Prints**: the seven lines when settled, nothing on standard output
when unsettled; on standard error `urgent: N`, the paths, `take:
settled` or `take: unsettled: <reason>`, `took:`.

**Unsettled reasons**: `a workflow run started`; `the workflow could
not be read`; `session lost`; `records moved`; `interrupted`.

**Exits**: 0 settled; 4 unsettled; 3, 5, 7, 9 refused before starting.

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
`comparison.json`.

**Prints**: the seven lines; `urgent: N`; the paths.

**Exits**: 0; 5, 9 refused; 6 with `the take is unsettled`.

## `compare`

```text
scripts/inventory compare [--take TAKE-ID] [--against TAKE-ID]
```

Sets a take (the latest unless named) beside the classified inventory,
or beside the take `--against` names. The second form is the
same-twice test of SC-001.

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
unclassified, or any changed resource is unconfirmed; the refusal
says how many.

**Writes**: `classified/<take-id>/` (the frozen classification and
copies of `decisions.yaml` and `shared.yaml` as they stood), one line
more in `classified/history.jsonl`, and `classified/current`. The
inventory it replaces is left exactly as it was.

**Prints**: the seven lines, now with `differences: 0`; `urgent: N`.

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
- `urgent` is 0.

**Prints**: the seven lines; on standard error `urgent: N` and one
status line, `check: passed` or `check: failed: <reasons>`, the
reasons being any of: `no take`; `the latest take is unsettled`; `no
classified inventory`; `unread`; `unclassified`; `differences`;
`urgent`. The status line carries no count and names no resource:
the reasons are named, never counted (FR-013, the operator's
decision F2 at the analysis).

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

Derives specification 001's list from the classified inventory, and
from nothing else (FR-009): every resource "this configuration's,
recorded", and each "this configuration's, unrecorded" resource whose
decision says `teardown: approved`. "This configuration's foundation,
kept" and "shared, kept" are never on it.

**Refused** (exit 1, with the check's reasons) unless `check` would
pass: a list drawn from a stale inventory is a guess.

**Writes**: `teardown/teardown-<take-id>.json`.

**Prints**: the seven lines; the path.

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
