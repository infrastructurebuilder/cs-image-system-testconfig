# Contract: the rewritten declarations

What the configuration declares after the reset, file by file, with
the reason for each part (FR-012). Every field is written by hand
from the documents of the release `.csis-version` pins
(`0.1.23.dev1`) and of the families it pins, not from a starter. Each
section names the documents its fields come from; the documents are
not restated here (Principle VIII). Names are D7's defaults.

## Carried unchanged

| File | Holds | Reason |
| --- | --- | --- |
| `cfg/_config.yml` | the configuration's id, encryption recipients, public-safe allowances, flags, `admin_public_keys` | FR-011; changed in two places only: `apply_identity: false` (D3) and the meaningless keys `some_key` and `another_key` removed |
| `cfg/executables.yml` | the tools | what the runs call |
| `cfg/runtime-builders.yml`: `aws-east2-runtime`, `gcloud-east1`, `docker-orbstack` | the three runtimes as they are now | FR-010, FR-011; the networking is shared and never changed from here |
| `cfg/state-backends-2.yml` | `s3-east2` | the one backend every workspace uses (FR-011) |
| `cfg/group-builders.yml`, `groups/*` | the identity | FR-008 |
| `bootstrap.yaml` | the CI roles and workload connection | carried with the identity (research R5) |

Their documents: cs-image-system `docs/CONFIGURATION.md` §2.3, §4.1,
§4.2, §4.5, §4.6, §9, §10, §11.5, §11.6; aws `docs/CONFIGURATION.md`
("The `aws` runtime", "The `s3` state backend"); gcloud
`docs/CONFIGURATION.md` ("The `gcloud` runtime"); okta
`docs/CONFIGURATION.md` §1 to §3.

## Builders

| File | Entry | Reason |
| --- | --- | --- |
| `cfg/image-builders.yml` | `pckr-ebs-ans` only, as it is now | the builder of both AWS images; Packer on AWS answers with an `amazon-ebs` source (cs-image-system CONFIGURATION §6; packer `docs/CONFIGURATION.md`) |
| `cfg/instance-builders.yml` | `open-tofu` only, as it is now | the instance builder of AWS machines, with its backend `s3-east2` (CONFIGURATION §8.1; aws "The `tofu` instance builder") |
| `cfg/storage-builders.yml` | removed | no storage (FR-010); removed only after the six storages are tombstones |
| `cfg/mod-builders.yml` | `bash-remote` only, made the default; `ansible-default` removed | the builder of the one bash modification (D10; CONFIGURATION §7) |

## The base image: `cfg/os-builders.yml`

Fixed by T004 (2026-12-18) from cs-image-system `docs/CONFIGURATION.md`
at `v0.1.23.dev1` and the installed models; taken field by field from
today's `basic-rh-10` where it applies (its AWS entry only).

```yaml
os_builders:
  - name: base-alma10                # §5
    type: rhel                       # §5
    family: alma-linux               # §5, as basic-rh-10
    family_version: 10               # §5
    is_default: true                 # §5: the only series
    identity_types: [okta]           # §5: group coops enrolls through Okta
    # no storage_types: no storage after the reset (FR-010)
    tests:                           # §5.3, in-bake
      files:
        - path: /etc/yum.repos.d/oktapam-stable.repo
          contains: "dist.scaleft.com"
    update:                          # §5.2, as basic-rh-10
      policy: security
      packages: [openssl]
      exclude: ["kernel*"]
    runtimes:                        # §5, §5.1
      - image_builder: pckr-ebs-ans  # its runtime is the default, aws-east2-runtime
        default_machine_type: t3.medium
        owners: ["self", "<as in basic-rh-10, owners[1]>"]
        query:                       # §5.1, §5a, as basic-rh-10
          filters:
            name: "AlmaLinux OS 10*x86_64"
            state: available
            root_device_type: ebs
            architecture: x86_64
            virtualization_type: hvm
```

Two differences from `basic-rh-10`, each with its reason: its in-bake
test `packages: [nfs-utils]` is dropped (that package comes from the
EFS storage prerequisite, and `base-alma10` declares no storage type,
so the test would fail every bake); the runtime entry's `name` label
is left out (optional). An OS-builder runtime entry names an image
builder, not a runtime: the bake's runtime is the builder's.

Reason: the instance image is baked from it (DAILY_DRIVER §3.3).

## The instance image: `images/login.yaml`

```yaml
images:
  - name: imgfile-login              # §11.2
    group: coops                     # §11.2: required for an instance's image
    source_image: base-alma10        # §11.2
    type: pckr-ebs-ans               # §11.2
    runtimes:                        # §11.2.1: each entry names an image builder
      - image_builder: pckr-ebs-ans
        machine_type: t3.medium      # the bake machine
    tests:
      packages: [tmux]               # §5.3, in-bake: compiles to `rpm -q tmux`
      post_bake:                     # §5.3, §11.2: what a member logging in meets
        commands:
          - run: "tmux -V"
            contains: "tmux"
        files:
          - path: /var/lib/csis/launch-applied
    release:
      model: default                 # §11.2
    modifications:
      - name: login-tools            # §7.3
        type: bash-remote
        ensure:                      # §7.3, the bash plugin's README: idempotent, declared
          commands:
            - run: "sudo dnf -y install tmux"
              unless: "rpm -q tmux"
```

A modification item has no test field of its own (the bash item
accepts `name`, `type`, `description`, `aliases`, `tags`, `config`,
`script`, `scripts` and `ensure`, and refuses anything else). Its
test is `just test-mods` itself: the item is applied twice in a
container and the second run must change nothing (the bash plugin's
README, "What it tests and verifies"). "`rpm -q tmux`" therefore lives
in the `unless` guard and in the image's in-bake `tests.packages`.
`parent_policy` is left at its default, `pinned`.

Reason: CONFIGURATION §7, §11.2 and §11.2.1; OPERATIONS "Post-bake
tests and releases"; Principle IX for the tests. The modification
keeps `just test-mods --strict` running a test (SC-006, D10).

## The instances: `instances/instances.yaml`

```yaml
instances:
  - name: login-proof                # §11.3
    image: imgfile-login
    runtime: aws-east2-runtime
    type: open-tofu
    ephemeral: true                  # §11.3
    on_failure: teardown             # §11.3, §4.2: the runtime declares none, so the default would be keep
  # added on its own branch after the build is released (D1)
  - name: login-node
    image: imgfile-login
    runtime: aws-east2-runtime
    type: open-tofu
    machine_type: t3.small           # §11.3
    storages: []
```

Only `name` is required, and `image` for generation; the rest is
written out so a reader need not know the defaults. `login-proof`
leaves out `machine_type` and so runs on the runtime's `t3.medium`.
No `groups` key: the group lives on the image.

Reason: CONFIGURATION §11.3; OPERATIONS "Ephemeral instances",
"Instance generations", "The power state belongs to the operator";
the specification's second clarification.

## The modification builder: `cfg/mod-builders.yml`

```yaml
mod_builders:
  - name: bash-remote                # §4.1, §7.2
    type: bash-remote
    is_default: true
    executable: bash                 # names the cfg/executables.yml entry
```

Its current `config` key is deleted: the bash plugin's README says a
builder's `config` is "accepted, not read". `aliases` goes with it.

## Storages: `storages/`

No file declares a storage after the rewrite.

## Removed

`base_images/`, `cfg/state-backends.yml`, `cfg/state-gcm.yml`, the
runtimes `aws-east1` and `west1`, the image builders
`some-other-builder`, `pckr-gce-ans`, `packer-docker`, the instance
builders `tofu-gce`, `tofu-docker`, every storage builder, the mod
builder `ansible-default`, the old modification files (`setup_dask.yml`, `mod_image.sh`, `playbooks/`,
`setup_data_science.yml`, `modify_image.yml`), and `images/image1.yaml`,
`images/image2.yaml`, `images/image3.yaml`,
`storages/storage0.yaml`, `storages/gce.yaml`.

## The counts (SC-001, Principle VII)

| | Before | After |
| --- | ---: | ---: |
| Declared image series | 10 | 2 |
| Declared instances | 2 | 2 |
| Declared storages | 6 | 0 |
| Declared runtimes | 5 | 3 |
| Declared groups | 6 | 6 |
| Series and runtime pairs a full bake builds | 12 | 2 |
