# cs-image-system-testconfig: the reference configuration

This repository is a configuration, not a program, with one exception: a
command of its own under `scripts/`, described below, which is not the
release's and never runs in CI. It is the tree that
[cs-image-system](https://github.com/infrastructurebuilder/cs-image-system-3)
reads to build and run a cloud compute environment: the declarations under
`cfg/`, `groups/`, `images/`, `instances/` and `storages/`, the provisioning
content the images are baked with (`setup_*.yml`, `modify_image.yml`,
`mod_image.sh`, `playbooks/`), the infrastructure-as-code the system emits
from them under `generated/`, and the system's own records of what exists
under `meta-state/` (never edited by hand; see `meta-state/README.md`).
The environment it describes is the NOAA NOS coastal-modeling cloud
sandbox on AWS and GCE, with SSH access governed by Okta Privileged
Access. What each file and field means is in the system's
[configuration reference](https://github.com/infrastructurebuilder/cs-image-system-3/blob/develop/docs/CONFIGURATION.md);
how a team works with such a repository, from the first command on, is
its [daily driver](https://github.com/infrastructurebuilder/cs-image-system-3/blob/develop/docs/DAILY_DRIVER.md).

It is also the system's REFERENCE configuration: the tree the system's own
live proofs run against, and the first repository ever written by
`cs-image-system init-config`.

## How it is driven

This repository stands alone (stage 64 of the system, 2026-09-26). The
parts a configuration repository needs beyond its YAML came from the
release through `cs-image-system init-config`, and are the release's byte
for byte, all but the last row of the table, which is this repository's
own:

| Part | What it is |
| --- | --- |
| `Justfile` | the single entry point: the five contract targets (`init`, `build`, `test`, `full-test`, `release`) and every daily and cycle recipe, each wrapping the `cs-image-system` command against this tree |
| `.github/workflows/ci.yml` | this repository's own CI: `verify` (no secrets), `live` (read-only against both clouds and OPA), `perform` (on `main`: the record, the guard on the GCE runtime, the performing run on `aws-east2-runtime` under the write role, the login proof as a workload, the closing record; records pushed back here) |
| `CI_SETUP.md` | how this repository's CI was set up, and how to set it up again from nothing: federation, the OPA workload objects, the secrets, the proofs (the release's, byte for byte) |
| `.github/workflows/opa-workload-probe.yml` | dispatch only: this repository's OIDC token presented to the team's workload connection |
| `.githooks/pre-commit` | the public-safe gate on every commit; `just init` installs it |
| `tfmodules/` | the terraform modules the emitted roots call, at `module_source_base: tfmodules` |
| `.gitignore` | the shell's exports, every credential file, `_private/` (the private mirror, and the account inventory beside it), tool residue; `generated/` and `meta-state/` ARE committed |
| `.csis-version` | the release that wrote these parts, which CI installs; move it when a new release is taken, then `cs-image-system init-config . --force` refreshes the parts |
| `scripts/` | **this repository's own, not the release's**: `scripts/inventory`, the account inventory of [specification 002](specs/002-account-inventory/spec.md), which lists what the AWS account and the Google Cloud project hold and says, for each thing, whether it is this configuration's; it has its own `scripts/Justfile` with the five contract targets (`just scripts/init`, `just scripts/test`, ...), runs only on the operator's local machine, and is never run by CI or by the release's `Justfile` |

The command comes from a release (`uv tool install cs-image-system`, or a
`pyproject.toml` depending on it with `CSIS="uv run cs-image-system"`).
Whoever develops the system drives this tree with the development
checkout instead. The checkout's venv does not hold the providers this
tree declares that are released from repositories of their own: the AWS
family, the Google Cloud family and the Okta identity plugin. So the
command goes through the checkout's `scripts/with-released-families`,
which layers them in from the package index for each command:

```sh
export CSIS="uv run --project <checkout> --no-sync python <checkout>/scripts/with-released-families cs-image-system"
```

The ignored `.envrc` here sets it. Pointing `CSIS` at
`<checkout>/.venv/bin/cs-image-system` alone no longer loads this tree
(`runtime type '<type>' is registered by no installed plugin`, for the
first of them it meets). Or run `just cli ...` from the system
repository, which points at this checkout beside it by default and
layers them in the same way.

```sh
just init                          # the hook, the plugin cache, a check that the command runs
just validate                      # the tree against every rule
just dry                           # a dry run of every lifecycle: generated/ and the runner scripts
just cloud-preflight               # reality matches the records (state query --strict)
just cloud-cycle gcloud-east1      # the GCE change cycle, committed here (the operator's money)
just cloud-perform aws-east2-runtime
```

`just` alone lists every recipe, the contract first.

### The account inventory (`scripts/`)

Before the reference configuration is torn down and rebuilt
(specification 001), the operator takes an inventory of both accounts
with `scripts/inventory`. It only reads: every AWS request passes an
allow-list of list, describe and get operations, the state files' reads
and the sign-in checks, or, for `scripts/inventory proof` alone, the
audit record's event lookup (`cloudtrail:LookupEvents`); and every Google
request is a GET. It sorts each thing it finds into one of five classes (this
configuration's and recorded, its foundation, this configuration's but
unrecorded, shared and kept, and not this configuration's) and gives,
for each, the one line of evidence that placed it. What it finds is kept
under `_private/account-inventory/` on the operator's local machine and
is never committed; a public record carries only the seven count lines
the command prints. How to take one, step by step, is the specification's
[quickstart](specs/002-account-inventory/quickstart.md).

```sh
just scripts/init                  # its own environment, once
just scripts/test                  # its lint, type check and fast tests, with no account
scripts/inventory take             # read both accounts (the operator's sign-ins)
scripts/inventory check            # passes once a settled take is accepted and nothing is unread, unclassified, changed or urgent
```

This page says how the inventory is taken, never what one found.

## What a run writes here

Every run writes `meta-state/` (read-models, lineage, pins, launch
parameters, the run journal) and regenerates `generated/<lifecycle>/`,
including one self-contained `run-<lifecycle>.sh` per lifecycle. With
`--commit` (`just record`, `just run ...`, the cycle recipes) the run
commits exactly those two trees into this repository, generated IaC
included, by design, and pushes nothing; pushing is the operator's act,
or CI's on `main`. `.gitignore` keeps only tool residue out of that commit
(`.terraform/`, plans, state files, and `_private/`: the private mirror
and the account inventory beside it).

`just mirror-clean` removes all of `_private/`, the account inventory
with the mirror. The mirror is written again by the next run; the
inventory is not. Its takes can be taken again, but the operator's two
hand-written files, `decisions.yaml` and `shared.yaml`, cannot: the
inventory copies them, with the pointer to the accepted take, to a
directory outside every repository that the operator names in
`decisions.yaml` (`settings.copy_to`), and the operator copies them back
by hand after a `mirror-clean`. The recipe is the release's and is not
changed here.

## What stands

The reference configuration keeps one durable machine on AWS (the
`coops-model` instance, the standing working node of the `coops` group),
one EBS volume mounted on it, two EFS filesystems, and an ephemeral GCE
instance (`gce-test`) that exists only within a cycle run. The records
under `meta-state/` are the memory of what stands, and they are the only
place this repository says so:

- `meta-state/instance-state.yaml`: every generation of every instance
  (its hostname, alias, image and instance id), with the `resized`,
  `decommissioned` and replacement events that make up its biography.
- `meta-state/storage.yaml` and `meta-state/storage-state.yaml`: each
  declared storage, its provider id, and where it is in its lifecycle.
- `meta-state/pins.yaml` and `meta-state/releases.yaml`: which build each
  instance follows and which builds are released.

The strict state query (`just state-query --strict`) reads the clouds and
the OPA API and reports every drift between those records and what
exists; `main`'s `perform` job runs it last, after logging in to the
machine by its bare name. A fact about what stands belongs in a record,
not in this page, so that the query can check it.

One open decision is recorded here because no record holds it:
`efs-storage` is declared, still holds what it held, and is mounted by no
machine (the machine mounts `efs-scratch`). Whether it stays as an
archive, is re-attached, or is deleted together with its filesystem is
the operator's decision, not yet taken.

## Branches and CI

`develop` is where the operator's cycles are committed and pushed; `main`
is what CI performs on. Every push runs `verify` and `live`; a push to
`main` (or a dispatch asking to record) runs `perform`, whose records are
pushed back to `main`. Each job is gated on the repository secrets it
names: none configured is SKIPPED and said so in the job summary, some
configured and some missing is a failure that names them. A green job is
not proof its steps ran; read the summary. The GCE runtime stays out of
CI by the cost decision (`GUARD_RUNTIME: gcloud-east1`): a declaration
change there fails `perform` before anything performs, and the operator
runs the GCE cycle by hand.

## Credentials, secrets and people

Credentials arrive through the environment only and are never in this
repository: an AWS session for the `noaa` profile, application-default
credentials for GCP, the OPA API pair as `TF_VAR_<team>_key` and
`TF_VAR_<team>_secret`, the Okta API key as `OKTA_API_*`, and the age
identity that opens the encrypted values as `CSIS_CONFIG_IDENTITY`. An
operator keeps them in a `.envrc` that is ignored here; CI reads them
from the repository secrets the workflow names; the full contract is the
system's [operating manual](https://github.com/infrastructurebuilder/cs-image-system-3/blob/develop/docs/OPERATIONS.md).

The user and group rosters under `groups/` are encrypted entry by entry
(`ENC[age:...]`) to the recipients listed in `cfg/_config.yml`; the system
decrypts them at load and the emitted IaC carries only the ciphertext,
which an execution materialises into the private mirror under
`_private/` (never committed). `_private/` also holds the account
inventory (`_private/account-inventory/`), and `just mirror-clean`
removes both; see "What a run writes here".

## No overlays

The live configuration carries **no overlay files**: a transient
undeclare is `--undeclare instance:<name>` on the command line, and an
overlay does nothing unless an invocation names one anyway. The tests of
`cs-image-system-3` never read this tree; they own a frozen, synthetic copy
under `tests/fixtures/config/`.

## Public-safe by construction

Every commit here is gated: `.githooks/pre-commit` runs
`cs-image-system public-safe --staged`, which refuses keys, tokens, PEM
bodies, an age identity, a service-account file, plans and state by name,
and, outside prose, addresses and long tokens. `just init` installs it
(`git config core.hooksPath .githooks`); `just public-safe` scans the
whole tree. What the gate may let through is listed by decision, with the
reason, in `cfg/_config.yml` `public_safe.allow`, never by bypassing the
hook. Encrypted values and the emission's references to them pass by
structure.

## How changes are specified

A change to this configuration is specified with Spec Kit before it is
made: one directory per specification under [specs/](specs/README.md),
governed by the [constitution](.specify/memory/constitution.md). The
configuration as it stood on 2026-12-06, when Spec Kit was adopted, is
not specified; its declarations, its records and its history describe
it. The release's `.gitignore` ignores every dot-named file, so the
files under `.specify/` and `.claude/` are tracked by `git add -f`.

## Licence

Apache-2.0 ([LICENSE](LICENSE)), copyright Mykel Alvis. Spec Kit's own
files (its scripts and templates under `.specify/` and its skills under
`.claude/skills/`) are GitHub's, under the MIT licence. Every file is
declared in [REUSE.toml](REUSE.toml).
