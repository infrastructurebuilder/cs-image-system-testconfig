# Contract: the recorded paths the reset uses

Each path is a recipe of the release's `Justfile` (`0.1.23.dev1`),
run from the repository's root on `develop`, caught up with
`origin/main`. Only `cloud-decommission` depends on
`cloud-preflight` (the strict state query). `cloud-dispose-images`
and `dry`/`run storage` do not, so `just state-query --strict` is run
by hand before each of their real runs and must pass (the analysis's
C2, 2026-12-18). Every dry form is read before its real run. Every
recorded step ends with `just record && just config-drift && just
state-query --strict` before `develop` is pushed (research R4).

Sources: cs-image-system at `v0.1.23.dev1`, `docs/OPERATIONS.md`
("The apply gate", "Procedures", "Retention and disposal",
"Storages", "The cloud change cycle"), `docs/DAILY_DRIVER.md` §4.1;
the families at their pinned tags. See [research.md](../research.md)
R3.

## The decommission of a machine

```text
just cloud-decommission <runtime> <instance> yes   # dry
just cloud-decommission <runtime> <instance>       # real
```

| Field | Value |
| --- | --- |
| runs | `--undeclare instance:<instance> run instance-image --only none --apply-runtime <runtime> --commit` |
| gate line (dry) | `gate-plan` with `--allow-destroy module.instance_<name>` |
| real plan | for `coops-model`: `0 to add, 0 to change, 3 to destroy`: the machine, its volume attachment of `mnt_data`, and the root's own security group, which goes with the root's last instance (T005 b); for `gce-test`, never launched: nothing to destroy |
| records written | `instance-state.yaml` (the generation closed, `why: decommission`), `launch-params.yaml` (entry removed), `pins.yaml` (instance pin removed; `op: decommission` appended to the history); the run journal; committed by the run |
| OPA | one write: the machine's server registration retired (`DELETE` per server under its recorded hostname; 404 is gone). Groups, resource groups, projects, tokens, policies, users and memberships untouched |
| refuses when | the strict state query fails (`cloud-preflight`) |
| beforehand | the instance's declaration is already removed, on the teardown's branch merged before the machines step (research R4). Whether `--undeclare` accepts an instance that is no longer declared is read first (T005 e); if it refuses, `just cloud-launch <runtime> yes`, read, then `just cloud-launch <runtime>` is the declarative form: the root plans the undeclared instance's destruction through the same gate |

**The fallback for `gce-test`** (D9's other choice), if its real
decommission leaves its pin in place because the root applied
nothing:

```text
just cli forget instance gce-test   # its declaration already removed; no dry form, no --commit
just record
grep -c '^  gce-test:' meta-state/pins.yaml meta-state/launch-params.yaml   # 0 for both
```

It drops the pin and the launch parameters, closes no generation and
retires nothing (it never registered). It runs from `develop`, before
the images are disposed: a pin left at the Google Cloud build makes
that runtime's disposal refuse. The upgrade history in `pins.yaml`
keeps the name (26 entries today), so the check counts the instance
keys only (the analysis's H3).

## The disposal of a runtime's images

```text
just cloud-dispose-images <runtime> yes   # dry
just cloud-dispose-images <runtime>       # real
```

| Field | Value |
| --- | --- |
| runs | `dispose image --runtime <runtime> --all --commit` |
| order | `aws-east2-runtime`, then `gcloud-east1`, with `just state-query --strict` passing before each real disposal (the recipe does not run `cloud-preflight`) |
| what it deletes | AWS: each image deregistered and every snapshot in its block device mappings deleted. Google Cloud: each image deleted. Children before parents; released builds included |
| records written | `lineage.yaml` (each build's record removed; `builds: []` at the end), `pins.yaml` (image pins at the builds removed, `op: dispose`); committed |
| records not written | `releases.yaml`, `image-tests.yaml`, `mod-tests.yaml` (see [records.md](records.md)) |
| refuses when | any build in the selection is pinned to or launched from by a recorded instance, or is unrecorded, or the runtime is not configured: before anything is deleted |
| afterwards | the counts disposed, by kind, compared privately with the list's counts by kind (in `_private/`); tasks.md records only "equal" or "differs" (the analysis's M5) |

## The destruction of a storage by declaration

On the teardown's branch (merged before the machines step), each of
the six storages gets:

```yaml
state: destroyed
```

merged, and then from `develop`:

```text
just state-query --strict
just dry storage    # read the gate lines
just run storage    # real
```

| Field | Value |
| --- | --- |
| gate line (dry) | one `--allow-destroy` per destroyed storage's module, in its builder's root |
| contents | S3: a generated `aws s3 rm --recursive` runs first. Google Cloud Storage: the generated `wipe-<name>.sh` runs first. EFS: destroyed with what it holds. EBS and the Google Cloud disk: a plain destroy |
| records written | `storage-state.yaml` (a `destroyed` transition, a tombstone kept by design), `storage.yaml` (regenerated); the run journal; committed |
| refuses when | a storage leaving `active` is still attached (the machines go first), or its builder is no longer declared. Whether validation accepts `state: destroyed` on the teardown's branch while an instance still attaches the storage is read first (T005 f); if it refuses, the storages' change is a branch of its own, merged after the images |
| afterwards | the entries and their builders are removed on the rewrite's branch, after the tombstones exist |

## What T005 confirmed (2026-12-18)

Read from the installed release (`0.1.23.dev1`, families aws 0.2.0,
gcloud 0.2.3) by two independent readers; paths are under
`cs_image_system/`. Nothing was run.

| | Question | Answer | Read in |
| --- | --- | --- | --- |
| a | Does a real decommission of the never-launched `gce-test` drop its pin and launch parameters? | **Yes.** The forget fires for every instance that is recorded and no longer declared, once that runtime's instance root was allowed to apply; it needs no open generation and no destroy. The GCE root stays emitted while the instance is in the records, and an empty plan passes the gate. It also asks the group's builder to retire the instance's recorded hostname (a 404 counts as gone) | `base/launch_params.py` `forget_decommissioned`; `tofu_roots/tofu_instance_builder.py` `_root_has_work`, `_decommission_whitelist`; `engine/commands/run_lifecycles.py` `apply_lifecycles`; `engine/meta_state.py` `close_generation` |
| b | Does the AWS instance root's security group stay when the root declares no instance? | **No.** It is made once per root (`aws_security_group.csis_instances`), emitted only while an instance is declared, and allowed to go when none is. The decommission of `coops-model` therefore plans **3 to destroy**; the group is made again with `login-proof`'s first launch. The re-take after the teardown holds no row of it, so T038 accepts no row at all | `aws_tofu_ebs_instance_plugin/tf_instance_builder.py` `_own_resources_to_let_go`; `engine/commands/gate.py` `gate_plan` (prefix match) |
| c | Does a decommission record the detachment of `mnt_data`, `efs-scratch`, `gce_data`? | **No, and none is needed.** The guard on leaving `active` counts attachments from the instance declarations only, so once `instances: []` is merged the storages count as unattached. The EBS attachment is destroyed with the machine (it sits under `module.instance_coops_model`); a GCE disk attachment is part of the instance | `engine/storage_state.py` `attachments`, `validate_transitions`; `base/launch_params.py` `record_detachments` |
| d | May a storage builder be undeclared once its storages are `destroyed` tombstones? | **Yes, if their entries leave `storages/` too** (T045 removes both together): a still-declared entry naming a builder that is not configured fails the load. A tombstone record never needs its builder | `engine/storage_state.py` `undeclared_transitions`; `engine/config_loader.py` (the item reader); `tofu_roots/tofu_storage_builder.py` `_has_work` |
| e | Is `--undeclare instance:<name>` accepted for an instance no longer declared, and do `validate` and `record` accept records of undeclared instances and series? | **Yes to both.** The flag logs a warning and changes nothing; the destroy is planned and the records forgotten anyway, because the allow list comes from the records minus the declarations. Every validator of pins and launch parameters loops over declared instances only; `just record` binds declared instances only. Two things would still refuse: a pin to a build `lineage.yaml` does not record, and a pinned build missing from the cloud (the disposal refuses while a pin exists anyway). **Consequence**: once the teardown's branch is merged, any applying instance-image run of a runtime forgets every undeclared instance there, which is why `develop` is not pushed until T026 | `engine/config_loader.py` `apply_overlays`; `engine/release.py` `validate_released_pins`; `base/launch_params.py` `validate_immutability`; `engine/state_query.py` `pin_drift`, `image_drift` |
| f | Does validation accept `state: destroyed` on a storage a recorded machine still attaches, and does the strict query pass meanwhile? | **Yes to both.** Validation reads declared attachments only. The strict query compares the records with the cloud, never the declared state: recorded `active` and present is no drift; recorded `destroyed` and still present is `stale`, which `--strict` ignores. T017 stays on the teardown's branch; T032 is not needed. Whether a provider refuses a destroy at apply time is not settled by the code; the machines are gone by then | `engine/storage_state.py` `attachments`; `engine/validation_rules.py` `validate_storages`; `engine/state_query.py` `storage_drift`; `system/cli.py` `state_query_command` |
| g | How does the ephemeral `login-proof` launch a build that is not yet released, under `require_released_builds: true`? | **Only by the order inside one run.** There is no exemption for ephemerals and no grace before a first launch; the real `just cloud-launch` validates first (the ephemeral has no pin yet), then binds it to the series head while generating, launches, verifies, records the post-bake result and tears it down, dropping the pin (`op: ephemeral`). **Any run that generates the instance-image lifecycle between the bake and the release binds the pin first**, and every later run, `just run release` included, then refuses: `just record`, `just dry`, **the dry form `just cloud-launch <runtime> yes`**, or `cloud-bake` run again after the bake. The dry bake before the bake does not bind (the series is due), nor does the real bake (it skips ephemerals); `just dry release` and `just run release` generate the release lifecycle only | `engine/commands/run_lifecycles.py` `_run_requested`; `base/lineage.py` `pinned_instance_build`; `engine/release.py` `release_grace`; `base/launch_params.py` `forget_ephemerals` |

`cloud-decommission`, `cloud-launch`, `cloud-bake` and
`cloud-preflight` are recipes of this repository's `Justfile` (lines
369 to 402), each run behind `cloud-preflight` except `dry`, `run`
and `record`.

## The checks between steps

| Check | Command | Passes when |
| --- | --- | --- |
| strict state query | `just state-query --strict` | exit 0: no missing, foreign or changed; `stale` alone does not fail it |
| the step's end | `just record && just config-drift && just state-query --strict` | all three exit 0, then `develop` pushed |
| Google Cloud emptiness | `just cloud-empty gcloud-east1` | exit 0: no instance, custom image, disk or bucket of this configuration in the project or zone, and the strict query agreeing |
| AWS emptiness | a re-take: `scripts/inventory take`, accepted, `scripts/inventory check`, `scripts/inventory teardown-list` | `check` exit 0 and the list holds no row, or only the instance root's own security group and its rules if T005 b found that root keeps them (research R9) |
| Okta unchanged | `git diff --exit-code "001-reset-before^{commit}" -- groups/ cfg/group-builders.yml meta-state/ids.yaml bootstrap.yaml generated/bootstrap/ generated/identity/oktagroups/ generated/identity/okta-tf-users/`; `meta-state/identity.yaml` and the identity entries of `meta-state/state-locations.yaml` compared with their `run:` lines stripped | the diff prints nothing and the stripped files match (research R5) |
| the identity plan | `tofu plan -lock=false -detailed-exitcode` on a private copy of each identity root (D2) | exit 0 for both |
| the emission | `just config-drift` | exit 0 |
| the tree | `just test` | exit 0 |

## What the walk never runs

- `just cloud-cycle`, `just cloud-stand`, `just run --all` or any
  real run that includes the identity lifecycle, before
  `apply_identity` is `false` (D3), and not during the teardown
  even after.
- `just mirror-clean` (it removes all of `_private/`, the inventory
  with it).
- Any command that deletes in a cloud directly (the console, `aws`,
  `gcloud`, `tofu destroy`).
- `git push origin develop:main` before the dry dispatch of CI on
  `develop` has passed (research R4, R10).
- `just record` or a push between the bake and the release (research
  R10, the analysis's M6).
