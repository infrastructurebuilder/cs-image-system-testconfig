# Data model: the reset of the reference configuration

The reset writes no program. Its entities are the things a run ends
or makes, the records that say so, and the checks that show each
step held. Names below are this configuration's declared names,
which are public; no cloud identifier, account number or bucket name
appears here.

## How the entities fit together

```text
the list of things the reset would delete (002, teardown-list)
   │ each row reached by exactly one
   ▼
the teardown's declarations (merged first: undeclare, then remove)
   │
   ▼
recorded path ──── run from develop, dry first ───► records changed by the run
   │                                                     │
   └── after each kind: record, drift, strict query ◄────┘
                                   │
the tag (before) ─────────────────►│◄──── identity checks (before, after, end)
                                   ▼
            the emptiness checks (state query, cloud-empty, re-take)
                                   │
                                   ▼
   the records' exception (one commit) ──► the basics ──► the proof
```

## The old configuration

What the reset ends. Counted from the declarations and records at
`88b4f14`.

| Part | Declared | Recorded | Stands in a cloud |
| --- | --- | --- | --- |
| Runtimes | 5: `aws-east2-runtime`, `gcloud-east1`, `aws-east1`, `west1`, `docker-orbstack` | facts for 4 (none for docker) | (accounts, not resources) |
| Base-image series | 3: `my-deb-11`, `basic-rhel-9`, `basic-rh-10` | builds of 4 names (with `basic-rhel-8`, the old name of `basic-rh-10`) | images on AWS |
| Instance-image series | 7: `imgfile-basic-cloudflow`, `imgfile-basic-dask`, `imgfile-coops-model`, `imgfile-data-science`, `imgfile-basic-cloudflow-two`, `imgfile-basic-dask-two`, `imgfile-basic-cloudflow-notdocker` | builds of all 7 | 41 images on AWS (all series together), 1 on Google Cloud |
| Instances | 2: `coops-model` (standing, AWS, stopped), `gce-test` (ephemeral, Google Cloud, not launched) | both, plus `posix-proof` (decommissioned 2026-10-04) | one machine on AWS |
| Storages | 6: `mnt_data` (EBS), `default-bucket` (S3), `efs-storage`, `efs-scratch` (EFS), `gce_data` (disk), `gce_bucket` (bucket) | all 6 `active`, plus 2 tombstones | the same 6 |
| Releases | 2 models: `coops`, `default` | 10 release records; `current.default` names the Google Cloud build | (cloud tags only) |
| Groups | 5 OPA groups and `pxproof` | the same; 19 users | in Okta: carried, never touched |

## The list, kind by kind

The rows of 002's `teardown-list`, by kind, with the recorded path
that removes each. The counts by kind stay in `_private/` (002's
FR-012); this table is the rule the walk checks the list against.

| Kind of row | Its parent on the list | Recorded path | Step |
| --- | --- | --- | --- |
| AWS image | none | disposal, `aws-east2-runtime` | images |
| EBS snapshot | an AWS image | the same disposal (it deletes the image's snapshots) | images |
| EC2 instance | none | decommission of `coops-model` | machines |
| network interface, root volume | the instance | the same decommission | machines |
| EBS volume of `mnt_data` | the instance | storage run | storages |
| volume attachment (a record) | none | decommission | machines |
| security group and its rules, of a storage root | none, or a group | storage run | storages |
| security group of the instance root, and its rules | none, or the group | the decommission of `coops-model`: the group goes with the root's last instance (T005 b) | machines |
| EFS filesystem, access point, mount target | none | storage run | storages |
| S3 bucket | none | storage run (wiped first) | storages |
| Google Cloud image | none | disposal, `gcloud-east1` | images |
| Google Cloud disk, bucket | none | storage run (the bucket wiped first) | storages |
| storage record in `meta-state/` | none | the storage run's transitions | storages |

**Rule**: a row whose kind is not in this table, or whose step
finished without removing it, is reported to the operator by kind
and by step and is left standing. The reset is not complete while
one remains, until the operator decides.

## Recorded path

The system's own way of ending a thing, which updates the records as
it goes ([contracts/recorded-paths.md](contracts/recorded-paths.md)).

| Field | Meaning |
| --- | --- |
| recipe | the `just` recipe, from the release's `Justfile` |
| dry form | the same recipe with `yes`; plans nothing, forgets nothing |
| gate line | what the dry form's runner script must show (the `--allow-destroy` addresses) |
| real plan | the counts the real run's log shows (`N to add, N to change, N to destroy`) |
| records written | the `meta-state/` files the run changes, committed by the run (`--commit`) |
| refuses when | the conditions under which it stops before changing anything |

**State transitions** of a thing on the list:

```text
standing ──(dry form read)──► standing ──(real run)──► gone, record closed
    │                                       │
    │                                       └─(fails)─► standing, record unchanged;
    │                                                   the step is run again
    └── a row left after its step ──► reported; the operator decides
```

## Step

One unit of the walk ([quickstart.md](quickstart.md)).

| Field | Meaning |
| --- | --- |
| name | before, teardown declarations, machines, images, storages, emptiness, rewrite, proof, standing, dispatch and `main` (in that order, research R4) |
| where | `develop` (a real run) or a feature branch (declarations and the dry emission) |
| runs | the recipes, dry first |
| after | `just record && just config-drift && just state-query --strict`, all exit 0; `develop` pushed (from the machines step on), `main` not |
| record | a row in tasks.md's records: the date, the commit the run made, the plan's counts, the query's counts, the CI run id of the push and its result |

**Validation**: a step starts only when the one before it is
recorded; a real step runs only from `develop`, caught up with
`origin/main` by fast-forward; no step touches identity (the identity
checks after the teardown and at the end show it).

## The tag

| Field | Value |
| --- | --- |
| name | D8's default `001-reset-before` |
| kind | annotated, with the operator as tagger |
| on | the `develop` commit the reset starts from, after the checks of research R2 |
| message | the specification, the release pinned (`0.1.23.dev1`), the seven counts of the inventory the list was drawn from, the strict state query's result |
| pushed | to `origin`, before the first real step |

**Validation**: `git show "001-reset-before^{commit}":meta-state/lineage.yaml`
and `git show "001-reset-before^{commit}":generated/run-summary.json`
read the old configuration (SC-007); the first holds builds (`grep -c
build_id` is not 0) before the records' exception is made.

## Identity baseline

What is compared before and after (research R5).

| Field | Where it is kept | Compared by |
| --- | --- | --- |
| the identity files | the tag | `git diff --exit-code "001-reset-before^{commit}" -- groups/ cfg/group-builders.yml meta-state/ids.yaml bootstrap.yaml generated/bootstrap/ generated/identity/oktagroups/ generated/identity/okta-tf-users/` prints nothing; `meta-state/identity.yaml` and the identity entries of `meta-state/state-locations.yaml` match the tag's with their `run:` lines stripped; `generated/identity/run-identity.sh` left out (it carries the run id). "Unchanged" means unchanged apart from the run id (the analysis's H4) |
| the strict query's view of the groups | a copy of the query's JSON report, under `_private/reset-001/` | the same fields read again after the teardown and at the end |
| the identity plan | its exit code and its summary line, in tasks.md's records | `tofu plan -lock=false -detailed-exitcode` exit 0, for each of the two identity roots (D2) |

## The records' exception

One commit, made by hand on the operator's approval
([contracts/records.md](contracts/records.md)).

| Field | Meaning |
| --- | --- |
| files | the list of research R6, and nothing else |
| each file's content after | the shape the system writes for an empty file of that kind |
| approved by | the operator's words, quoted in the commit message |
| checked by | `just validate`, `just record` (the dry emission is unchanged apart from what the empty records change), `just state-query --strict` |

## The basics

What the rewritten configuration declares
([contracts/declarations.md](contracts/declarations.md)).

| Part | Count | Names (D7's defaults) |
| --- | ---: | --- |
| Runtimes | 3 | `aws-east2-runtime`, `gcloud-east1`, `docker-orbstack` |
| Base-image series | 1 | `base-alma10` |
| Instance-image series | 1 | `imgfile-login` |
| Modifications | 1 | `login-tools` (bash, D10) |
| Instances | 2 | `login-proof` (ephemeral), `login-node` (standing) |
| Storages | 0 | |
| Groups | 6, carried | the five OPA groups and `pxproof` (D6) |
| Release models | 1 | `default` |

**Validation**: `just validate` passes; the standing instance's group
is a carried OPA group; no storage and nothing on Google Cloud or
docker is declared (FR-010); SC-001's counts hold.

## Live proof

| Field | Meaning |
| --- | --- |
| where | repository and file |
| reads | what it reads at run time |
| after | passes, fails, says what it found, or passes without running |
| corrected by | nothing needed, this specification, or a named change elsewhere |

The list is research R11.
