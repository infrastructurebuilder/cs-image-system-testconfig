# Quickstart: taking, classifying and accepting the inventory

**Specification**: [spec.md](spec.md) | **Plan**: [plan.md](plan.md) |
**Command**: [contracts/cli.md](contracts/cli.md) | **Files**:
[contracts/files.md](contracts/files.md)

This is the walk that shows the specification done. You run it on
your local machine, in the main checkout of this repository, never in
CI and never in a linked worktree. It reads both places and changes
nothing in either. It ends in the acceptance: `scripts/inventory
check` exits 0, and `just state-query --strict` passes before and
after.

How to read it:

- Every command is in a box. Boxes are numbered across the whole walk
  (`box N of 22`), so you always know where you are.
- The last line of a box is the command whose output you check; what
  to look for is written under the box.
- A box that may run longer than 30 seconds says how long, or says
  that nobody knows yet.
- A choice that is yours is marked **YOUR DECISION**, with the default.
- Each box starts by going to the repository's root, so a box can be
  run from any directory inside the checkout.

Three things to hold to for the whole walk:

1. **Do not run `just mirror-clean`.** It removes all of `_private/`,
   and with it the inventory and the two files you write by hand
   ([contracts/files.md](contracts/files.md), "A hazard"). The two
   files have a copy outside every repository once box 7 sets
   `copy_to` (decision D7); the inventory itself has none.
2. **While a take runs, start nothing else**: no real run, no cycle,
   no push. A run of this repository's CI that starts during a take
   makes the take unsettled, and it must be taken again (FR-017).
3. **Copy only the seven count lines into any public record**
   (`tasks.md`, a commit message). Box 21 prints exactly those, and
   then the check's exit code. The `urgent:` line, and everything
   under `_private/`, stays on your local machine (FR-012).

Your sign-ins: for AWS, a read-only sign-in you already have, named
in box 7 (decision D5), or else the profile the runtime declares; for
Google Cloud, your own `gcloud` account's access token, which each
take box makes with `gcloud auth print-access-token` and hands to the
script in `GOOGLE_OAUTH_ACCESS_TOKEN` (T112). The script never signs
in for you, and no new identity is made for it. If the AWS session ends during a
take, the take waits for it to come back and then goes on (FR-018).

About the Google token:

- It is yours, so it reads what you can read. Without the variable
  the script reads Google Cloud with your application-default
  sign-in, which on a machine set up for this system may act as a
  service account that can read almost nothing of the project: the
  take then settles with most of Google Cloud unread.
- It can also write, as you can. The script cannot: its Google sender
  sends GET and nothing else, and every request it sends is written
  in the take's `requests.jsonl`.
- It lasts about an hour and is not renewed, so each take box makes a
  new one. A take that outlives it waits for a session and ends
  `take: unsettled: session lost`; run the box again.
- The script never writes it to a file, and the box never shows it.
  The take keeps only the words "the token in
  GOOGLE_OAUTH_ACCESS_TOKEN".

## Before the first take

```sh
# before the first take -- box 1 of 22 -- v2
cd "$(git rev-parse --show-toplevel)"
git rev-parse --git-dir
git status --short
git rev-parse --abbrev-ref HEAD
git diff --stat origin/main -- meta-state
```

Check: the first line printed is `.git` (the main checkout, not a
linked worktree), nothing is listed as changed, the next line is
`feature/002-inventory`, and the last command prints nothing: the
branch holds the records CI last pushed to `main` (`git fetch` and the
merge of `develop` into the branch were made when the branch was
moved here; tasks.md, T074). If it prints anything, stop: the take
would read stale records. (**YOUR DECISION D8** in the plan: the walk
is made on the feature branch before the merge; the default is yes.)

```sh
# before the first take -- box 2 of 22 -- v1
# time: I don't know how long this will take (it downloads the
# script's pinned packages once, into your cache, outside the tree)
cd "$(git rev-parse --show-toplevel)"
just scripts/init
```

Check: the last line says the environment is ready and names its
directory, which is outside the repository.

```sh
# before the first take -- box 3 of 22 -- v1
# time: I don't know how long this will take (the fast tests are
# written to finish within a minute; this run measures it)
cd "$(git rev-parse --show-toplevel)"
just scripts/test
```

Check: lint, type-check and the fast tests all pass, with 0 errors.
Among them are the first part of the read-only proof: the tests that
try to send a write, and a call outside the catalogue, and pass only
because both are refused (research R13).

```sh
# before the first take -- box 4 of 22 -- v1
# time: I don't know how long this will take
cd "$(git rev-parse --show-toplevel)"
just test
```

Check: the acceptance tests of the tree pass (`validate` and
`public-safe`). The script's own files are in the tree, so
`public-safe` has read them too.

```sh
# before the first take -- box 5 of 22 -- v1
cd "$(git rev-parse --show-toplevel)"
just preflight
```

Check: a session is shown for the AWS runtime and for the Google
Cloud runtime. If one is missing, sign in the way you do every day,
then run the box again.

Note: `just preflight` probes the runtimes' own sign-ins. It does not
probe the read-only AWS profile you name in box 7 (decision D5), nor
the Google token the take boxes make from your own `gcloud` account.
If either is missing or signed in to another account or project, the
take's step 2 refuses with exit 7 (`refused: no session: …` or
`refused: signed in to another account or project: …`) before
anything is read; sign in and run the take again. For Google Cloud,
`refused: no session: gcp` with an error from `gcloud` above it means
`gcloud` could not make the token: sign in with `gcloud auth login`,
then run the box again.

```sh
# before the first take -- box 6 of 22 -- v1
# time: I don't know how long this will take
cd "$(git rev-parse --show-toplevel)"
just state-query --strict && echo "strict: passed (before)"
```

Check: the last line is `strict: passed (before)`. This is the
"before" of SC-004. If it does not pass, stop: reality and the records
disagree, and that is settled first, by the system's own means.

## Your decisions before the first take

**YOUR DECISION D3: the reads that bill.** The inventory makes no
call that bills unless you allow it by name. Two kinds matter before
the first take:

- *The state files* (FR-006). Each is one S3 read and one re-check
  at the end of the take, about twenty requests a take, about
  $0.000008 a take in all. Without them nothing can be "recorded".
  **Allowed** (decision D3). Box 7 writes that line.
- *The bucket listings* (`aws:s3:ListBuckets`,
  `gcp:storage.v1:storage.buckets.list`): one priced request each a
  take. Without them no bucket is in the inventory. **Default: leave
  them out of the first take**; they will be named unread, reason
  `would-bill`, and you decide from that list (box 14). To allow them
  from the first take, add the two `allow` entries shown in
  [contracts/files.md](contracts/files.md) after running box 7.

Cost Explorer's calls ($0.01 each) are never recommended.

**YOUR DECISION: which AWS sign-in.** If your AWS sign-in portal gives
you a read-only permission set, put its profile's name in box 7's
`AWS_RO_PROFILE` (decision D5). The box writes it as the `profile`
of the AWS account's entry in the settings (`settings.aws.accounts`),
which is where it lives: a profile signs in to one account. **Default:
leave it empty**, and the runtime's profile is used, with the script's
guards as the protection.

**YOUR DECISION: where the outside copy goes.** Box 7's `COPY_TO` is
an absolute directory outside every repository that receives a copy
of your hand-written files after each change (decision D7). **Default:
`$HOME/.local/share/csis-account-inventory`.**

```sh
# your decisions before the first take -- box 7 of 22 -- v4
cd "$(git rev-parse --show-toplevel)"
# YOUR DECISION D5: a read-only profile you already have; empty = the runtime's profile
AWS_RO_PROFILE=""
# YOUR DECISION D7: a directory outside every repository
COPY_TO="$HOME/.local/share/csis-account-inventory"
# the AWS account that profile signs in to: the one bootstrap.yaml names
ACCOUNT_ID="$(awk '$1 == "aws:" {f=1} f && $1 == "account_id:" {gsub(/[^0-9]/, "", $2); print $2; exit}' bootstrap.yaml)"
mkdir -p _private/account-inventory && chmod 700 _private/account-inventory
mkdir -p "$COPY_TO" && chmod 700 "$COPY_TO"
f=_private/account-inventory/decisions.yaml
if [ -e "$f" ]; then echo "decisions.yaml exists: left as it is"; else
cat > "$f" <<EOF
version: 1
settings:
  copy_to: "$COPY_TO"
$( [ -n "$AWS_RO_PROFILE" ] && printf '  aws:\n    accounts:\n      - account_id: "%s"\n        profile: "%s"\n' "$ACCOUNT_ID" "$AWS_RO_PROFILE" )
allow:
  - ref: a-0001
    call: state-files
    why: "FR-006 needs the state files: about twenty S3 requests a take"
    on: $(date +%F)
EOF
fi
git check-ignore -v "$f"
```

Check: the last line starts `.gitignore:25:_private`. That is git
saying the file can never be committed. If the box prints nothing on
its last line, stop: the store is not ignored, and the script would
refuse too.

**YOUR DECISION: which regions a take reads.** A take reads every
region of the AWS account and of the Google Cloud project unless you
restrict it (FR-002 as amended on 2026-12-16). You restrict one
account at a time. Under `settings:` in
`_private/account-inventory/decisions.yaml`, write the type of cloud
(`aws` or `gcp`), under it `accounts:`, and under that one entry for
the account: the identifier its cloud needs, and `regions:`, the
regions you want read there:

```yaml
settings:
  aws:
    accounts:
      - account_id: "<the AWS account's id, twelve digits>"
        # profile: "<your read-only profile>", if box 7 wrote one: keep it
        regions: ["<a region>", "<another region>"]
  gcp:
    accounts:
      - project_id: "<the Google Cloud project's id>"
        regions: ["<a region>"]
```

The account id is the `account_id` of `sections.aws` in
`bootstrap.yaml`, and the project id the `project` of `sections.gcp`
there. Write only the type you want to restrict: an account with no
entry, or an entry with no `regions:`, is read whole, so restricting
AWS does not restrict Google Cloud. An account is written once: if
box 7 already wrote the AWS account's entry for your profile, add
`regions:` to that entry and do not write a second one. The file is
private and is never committed, so the real identifiers may be
written in it.

A list stays in force for every take until you remove it. In an
account with a list, only the listed regions are read; what belongs
to no region is always read. A region left out is neither read nor
unread, and nothing asks you about it. The take is refused before it
starts when an entry is for an account the inventory does not read
(the refusal gives the entry's line), when a list names a region its
account does not have, or when a list leaves out a region in which
`cfg/` declares a runtime that names that account (these two name
the regions). Every report of a restricted take says `regions:
restricted`: its inventory is of the regions you chose, and not of
the whole account. **Default: no entry; every region is read.**

**YOUR DECISION: the shared things you already know.** If you know of
shared resources the configuration does not name, they go in
`shared.yaml` (its form is in
[contracts/files.md](contracts/files.md)). **Default: start with an
empty list** and add entries when box 14 shows what was found.

```sh
# your decisions before the first take -- box 8 of 22 -- v1
cd "$(git rev-parse --show-toplevel)"
f=_private/account-inventory/shared.yaml
if [ -e "$f" ]; then echo "shared.yaml exists: left as it is"; else
printf 'version: 1\nshared: []\n' > "$f"
fi
git check-ignore -v "$f"
```

Check: the last line starts `.gitignore:25:_private`.

## The first take

```sh
# the first take -- box 9 of 22 -- v3
# time: I don't know how long this will take. It makes about 39,000
# calls to AWS and some thousands to Google Cloud. By arithmetic it
# is somewhere between a quarter of an hour and two hours; this take
# measures it, and its "took:" line is the estimate for every later
# take. If your AWS session ends, it waits up to 30 minutes for it.
cd "$(git rev-parse --show-toplevel)"
GOOGLE_OAUTH_ACCESS_TOKEN="$(gcloud auth print-access-token)" \
  scripts/inventory take
```

Check: the seven count lines are printed, and among the lines after
them is `take: settled`. Note the `took:` line. With a list of
regions in the settings, the line `regions: restricted` is there
too, and the take makes fewer calls than the figure above. How long
it takes depends on your lists: the one restricted take made so far
(2026-12-16) took 12 minutes 24 seconds.

- `refused: settings.aws.accounts …` or `refused:
  settings.gcp.accounts …`: an entry is for an account the inventory
  does not read (the line gives the entry's line in
  `decisions.yaml`), or a list names a region the account does not
  have, or leaves out a region in which a runtime that names that
  account is declared (the line names the regions). Mend the entry
  in `decisions.yaml` and run the box again; no take was started.
- `refused: a run of this repository's workflow is in progress`: CI
  is running. Wait for it to finish, then run the box again.
- `take: unsettled: …`: this take cannot be used. Run the box again;
  a take is never continued.
- `refused: a decision approves for teardown …`, at the end and with
  no count lines: the take itself is good and is kept. Mend the entry
  that line names in `decisions.yaml`, then run `scripts/inventory
  classify` (box 14) in place of this box: no new take is needed.
- `urgent: N` above 0: something is billing with no owner, or open to
  the world. The line `urgent details:` names the file to read now.
  Doing anything about it is your decision and no part of this walk
  (FR-010).

## The read-only proof (SC-004)

```sh
# the read-only proof -- box 10 of 22 -- v1
# time: at least 15 minutes (it waits that long for AWS's audit
# record to catch up); beyond that I don't know how long this will
# take
cd "$(git rev-parse --show-toplevel)"
scripts/inventory proof
```

Check: the last line is `proof: passed`. It means two things: every
AWS request in the take's own record (`requests.jsonl`) passed the
one of the script's four allow-lists it names, and every Google
request was a GET; and AWS's own audit record holds no write made by
this take. (**YOUR
DECISION D10** in the plan: whether the proof asks the audit record;
the default is yes.)

```sh
# the read-only proof -- box 11 of 22 -- v1
# time: I don't know how long this will take
cd "$(git rev-parse --show-toplevel)"
just state-query --strict && echo "strict: passed (after)"
```

Check: the last line is `strict: passed (after)`. This is the "after"
of SC-004: the take changed nothing the records name.

## The same-twice test (SC-001)

Take the inventory a second time, with nothing changed in between and
no run of CI during either.

```sh
# the same-twice test -- box 12 of 22 -- v2
# time: about what the first take's "took:" line said
cd "$(git rev-parse --show-toplevel)"
GOOGLE_OAUTH_ACCESS_TOKEN="$(gcloud auth print-access-token)" \
  scripts/inventory take
```

Check: `take: settled`.

```sh
# the same-twice test -- box 13 of 22 -- v1
# time: I don't know how long this will take (it reads two takes
# from your disk; no call is made)
cd "$(git rev-parse --show-toplevel)"
earlier=$(ls _private/account-inventory/takes | sort | tail -2 | head -1)
scripts/inventory compare --against "$earlier" 2>/dev/null | tail -1
```

Check: the line is `differences: 0`. Two settled takes listed the
same resources.

If it is not 0, read the file the comparison wrote (run the last line
again without `2>/dev/null` to see its path). Other work in the AWS
account may have made or removed something between the two takes;
that is a change, not a fault. In an account other work uses all day
a third take differs again, for the same reason, so the test does not
wait for two takes that agree: it is met when every difference is
shown to be such a change (a resource made after the earlier take,
one that stood then and is gone, or one that moved with it; SC-001 as
clarified on 2026-12-16). A kind of call whose answer differs every
time is a fault in the catalogue's table of answer kinds (research
R2), to be fixed before going on.

## Classify, and your decisions

The take already applied the rules. This step is yours: reading what
the rules could not settle, and deciding.

```sh
# classify -- box 14 of 22 -- v1
# time: I don't know how long this will take (no call is made)
cd "$(git rev-parse --show-toplevel)"
scripts/inventory classify
```

Check: the seven lines, then `urgent: N`, then `to decide:` with the
path of a file. Open that file. It holds, ready to copy:

The file holds only what asks for your decision (amended on
2026-12-16). An unread call asks only when it lists a kind that a
record or a declaration of this configuration can name, or the parts
and leftovers of such a kind (the committed table
`scripts/account_inventory/data/asking-calls.yaml`). Every other
unread call is reported and asks nothing: the take counts those by
their reason in its `findings.json`, and the lines are in its
`unread.jsonl`. You do not decide them.

- **each unread call that asks**, with its reason. **YOUR DECISION**,
  one call at a time: `decision: accept` with your reason (the kind
  stays unread and stops counting), or, for a `would-bill` call, an
  `allow` entry (the next take makes it). **Default: accept** a
  refusal you cannot lift; **allow** the bucket listings; never
  allow Cost Explorer.
- **each resource a record names that was not found** (reason
  `recorded-not-found`), and **each state file not read**
  (`state-file-unread`), as an `unread` entry naming the resource
  (decision C1a). Accepting a state file means nothing it would have
  recorded counts as recorded: read again if you can. **YOUR
  DECISION**, one resource at a time: `decision: accept` with your
  reason. There is no default: read each one. A thing only a record
  names, of a kind no call lists (`record-only`), is not here: it is
  listed in the take and asks nothing.
- **each resource the rules could only propose**, with the proposal
  and the evidence. **YOUR DECISION**, one resource at a time: its
  class, and for "this configuration's, unrecorded" whether `teardown`
  is `approved`. `approved` puts the resource on the list of what
  specification 001's reset would delete, and the script refuses it
  (`refused: a decision approves for teardown what nothing shows this
  configuration made`) unless the resource carries this
  configuration's own mark or is a part of a resource already on that
  list: only what this configuration made can be on it (FR-009). It
  refuses as well what the configuration or `shared.yaml` keeps, and a
  part of something that stays. To take an approval back later, change
  it to `not approved`. **Default: `not approved`**; nothing
  unrecorded is removed by specification 001 without your word, and
  neither answer deletes anything here.
- **each urgent finding that asks.** **YOUR DECISION**: `decision:
  noted`, with what you did or whom you told. There is no default:
  read each one. A finding on a resource that is "not this
  configuration's" is kept in `urgent.json` and is not here: it is
  another's to mend.
- **shared things the configuration does not name**: add them to
  `shared.yaml`. After box 15, a line `stale: … shared entries` with
  a number above 0 says that an entry matched nothing: mend its `id`
  or its `kind` and `name`.

Copy each entry you decide into
`_private/account-inventory/decisions.yaml`, fill in its `why`, and
save. Then apply your decisions:

```sh
# classify -- box 15 of 22 -- v1
# time: I don't know how long this will take (no call is made)
cd "$(git rev-parse --show-toplevel)"
scripts/inventory classify
```

Check: `unread: 0`, `unclassified: 0`, and `urgent: 0`. If one is
above 0, the `to decide:` file lists what is left; decide and run
this box again. If you allowed a would-bill call, run box 12 once
more first, so that a take makes the call.

## Accept

```sh
# accept -- box 16 of 22 -- v1
cd "$(git rev-parse --show-toplevel)"
ls _private/account-inventory/takes | sort | tail -1
```

Check: one line, the id of the latest take: a date and a time.

**YOUR DECISION: accept this take as the classified inventory.** This
is the inventory specification 001 will start from. **Default: accept
only when box 15 showed three zeros.** Type the id from box 16 in
place of `TAKE-ID`:

```sh
# accept -- box 17 of 22 -- v1
cd "$(git rev-parse --show-toplevel)"
scripts/inventory accept TAKE-ID
```

Check: the seven lines, with `differences: 0`. If it prints `refused:
N unclassified, N unconfirmed`, go back to box 14.

## The acceptance

```sh
# the acceptance -- box 18 of 22 -- v1
cd "$(git rev-parse --show-toplevel)"
scripts/inventory check && echo "check: exit 0"
```

Check: the last line is `check: exit 0`, and above it `check: passed`
with `unread: 0`, `unclassified: 0`, `differences: 0` and `urgent: 0`.
This is the specification's acceptance (FR-013).

```sh
# the acceptance -- box 19 of 22 -- v1
# time: I don't know how long this will take
cd "$(git rev-parse --show-toplevel)"
just state-query --strict && echo "strict: passed (at the end)"
```

Check: the last line is `strict: passed (at the end)`.

```sh
# the acceptance -- box 20 of 22 -- v1
cd "$(git rev-parse --show-toplevel)"
git status --short
git ls-files _private | wc -l
```

Check: `git status` lists nothing of the inventory, and the last line
is `0`: no line of it is known to git (SC-006).

```sh
# the acceptance -- box 21 of 22 -- v2
cd "$(git rev-parse --show-toplevel)"
scripts/inventory check 2>/dev/null; echo "check: exit $?"
```

Check: exactly seven count lines, then `check: exit 0`. The seven
count lines, and nothing else from this walk, are what a task's
record may carry (FR-012); the exit line shows they are the counts
of a check that passed.

## The list for specification 001

```sh
# the list for specification 001 -- box 22 of 22 -- v1
cd "$(git rev-parse --show-toplevel)"
scripts/inventory teardown-list
```

Check: the seven lines, and the path of the list under `_private/`.
The list holds every resource "this configuration's, recorded" and
the "unrecorded" ones you approved, and nothing else (FR-009). Each
row carries the evidence that this configuration made the resource;
nothing is on the list without it (SC-007). Making the list deletes
nothing. It is read on your local machine and has no committed copy.

## Later: the re-take before each destructive run of 001

Time passes between this walk and the reset. Before each destructive
run of specification 001, take the inventory again and see what
changed (user story 3).

```sh
# the re-take -- box 1 of 4 -- v4
# time: about what the first take's "took:" line said
cd "$(git rev-parse --show-toplevel)"
GOOGLE_OAUTH_ACCESS_TOKEN="$(gcloud auth print-access-token)" \
  scripts/inventory take
```

Check: `take: settled`, and the line `differences: N`. Go to box 4
only if N is 0, `unread`, `unclassified` and `urgent` are 0, **and**
nothing that gives a resource its class has changed since the last
acceptance: not your `decisions.yaml` or `shared.yaml`, and not this
repository's `cfg/`, `bootstrap.yaml` or `meta-state/`. If one of
them has (an approval withdrawn, a new shared thing, a subnet
declared, a build disposed of), go on to box 2 even when every number
is 0: a change reaches the list that `teardown-list` writes only
through box 3's `accept`. When in doubt, go on: accepting a take that
changed nothing does no harm. A line `refused: a decision approves
for teardown …` is answered as under box 9 of the walk, and box 2 is
the `classify` it speaks of.

Otherwise the `comparison:` and `to decide:` files say what is new,
gone or changed. **YOUR DECISION**, for each: place each new resource;
confirm each changed one, or place it again; decide each new unread
call and urgent finding that asks. A changed resource that was "not
this configuration's" and still is needs no confirmation and is not in
the file (FR-015 as amended on 2026-12-16; the counted line of
decision D6 is retired). One you approved for teardown is in it:
confirm it, or change its approval to `not approved`. So is a resource
that did not change and that the rules would newly put on the list of
what the reset would delete, because what kept it off is gone: confirm
it, or place it to keep it off. A take made with different lists of
regions from the accepted one is compared over the regions both read;
the comparison names the others.

```sh
# the re-take -- box 2 of 4 -- v1
# time: I don't know how long this will take (no call is made)
cd "$(git rev-parse --show-toplevel)"
scripts/inventory classify
```

Check: `unread: 0`, `unclassified: 0`, `urgent: 0`.

**YOUR DECISION: accept the re-take.** **Default: accept only after
reading the comparison.** Type the latest take's id (box 16 shows how
to print it) in place of `TAKE-ID`:

```sh
# the re-take -- box 3 of 4 -- v1
cd "$(git rev-parse --show-toplevel)"
scripts/inventory accept TAKE-ID
```

Check: `differences: 0`. The inventory this one replaces is still in
`_private/account-inventory/classified/`, untouched.

```sh
# the re-take -- box 4 of 4 -- v2
cd "$(git rev-parse --show-toplevel)"
scripts/inventory check && echo "check: exit 0"
```

Check: the last line is `check: exit 0`. Only now may a destructive
run of specification 001 start, from the list `scripts/inventory
teardown-list` derives. If the last line is instead `check: failed:
...` and its reasons end in `the latest take takes something off the
list and is not accepted`, the new take was not accepted yet: run
box 3, then this box again.

## What each result shows

| Box | Shows | Requirement |
| ---: | --- | --- |
| 3 | the sender refuses anything but a proven read | FR-001, SC-004 |
| 6, 11, 19 | reality matches the records before, after and at the end | SC-004 |
| 7, 8, 20 | nothing of the inventory can be, or is, committed | FR-008, SC-006 |
| 9 | every listing call answered or was named unread; the take is settled | FR-002, FR-017, SC-001 |
| 10 | the take wrote nothing in either place | FR-001, SC-004 |
| 13 | two takes list the same resources | SC-001 |
| 15 | every resource has one class and its evidence; nothing that asks is unread, or urgent, without a decision | FR-004, FR-005, FR-010, SC-002, SC-003 |
| 17 | the classified inventory changes only on your word | FR-015 |
| 18 | the acceptance | FR-013, SC-005 |
| 21 | the only words that leave your local machine | FR-012 |
| 22 | specification 001's list is derived from the inventory, and holds only what this configuration made | FR-009, SC-007 |
