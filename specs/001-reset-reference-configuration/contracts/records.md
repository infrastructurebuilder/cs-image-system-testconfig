# Contract: the records after the reset

Every file under `meta-state/`, what the reset does to it, and by
what means. "By the runs" needs nothing from the operator but the
runs. "Kept" means unchanged by the reset except by the runs'
ordinary writes. "The exception" means the one commit made by hand
on the operator's approval, a named exception to the constitution's
Principle IV (D5; [research.md](../research.md) R6).

| File | What it holds today | After the reset | By |
| --- | --- | --- | --- |
| `lineage.yaml` | 42 builds | `builds: []` after the disposal; then the new chain's builds | the runs |
| `pins.yaml` `images:`, `instances:` | 7 image pins, 2 instance pins | empty after the teardown; then the new chain's | the runs |
| `pins.yaml` `pending_replacements:` | empty | empty | the runs |
| `pins.yaml` `upgrades:` | the upgrade history (101 events) | empty | **the exception** |
| `launch-params.yaml` | `coops-model`, `gce-test` | empty after the teardown; then `login-node` | the runs |
| `runs.yaml` | the run journal (200 runs, the last 200 kept) | empty; then the reset's own runs after the exception | **the exception** |
| `releases.yaml` | 10 release records; `current` for `coops` and `default` | empty; then the new build's release | **the exception** |
| `image-tests.yaml` | post-bake results of 12 builds | empty; then the new build's | **the exception** |
| `mod-tests.yaml` | 10 results, cached by content | empty; then the result of `login-tools` | **the exception** |
| `verifications.yaml` | 27 verdicts | empty; then the new instances' | **the exception** |
| `login-proofs.yaml` | 46 proofs | empty; then the new machine's | **the exception** |
| `runtime-facts.yaml` | facts of `aws-east1`, `aws-east2-runtime`, `gcloud-east1`, `west1` | the entries of `aws-east1` and `west1` removed; the others kept | **the exception** |
| `instance-state.yaml` | generations of `coops-model`, `gce-test`, `posix-proof` | kept: generations closed by the decommission; the system deletes nothing from it, and a hostname is claimed once | kept |
| `storage-state.yaml` | 6 active storages, 2 tombstones | 8 tombstones | the runs |
| `storage.yaml` | the read model of the 6 | regenerated: no storage | the runs |
| `identity.yaml` | the read model of the groups and users | unchanged apart from its `run:` line, which every run writes (FR-008) | kept |
| `ids.yaml` | the gid of `pxproof` | unchanged (FR-008, D6) | kept |
| `aliases.txt` | the pool; 5 names spent | unchanged by hand; the new standing machine spends the first free name (FR-011) | kept (the system comments out what it spends) |
| `state-locations.yaml` | 9 workspaces | unchanged apart from the run ids its entries carry (every run rewrites them): every state file it names still exists; the storage roots' and `tofu-gce`'s hold nothing | kept |

## The exception commit

- Made on the rewrite's branch, after the emptiness checks (research
  R9), as a commit with nothing else in it, and before `just
  test-mods` runs on the new declarations, so that no cached result
  answers for `login-tools` (the analysis's L3).
- Before it, the tag is shown to hold the old builds: `git show
  "001-reset-before^{commit}":meta-state/lineage.yaml | grep -c
  build_id` prints a number other than 0 (the analysis's M9).
- Each file emptied to the exact text below (T003, 2026-12-18, read
  from the installed release, whose `engine/meta_state.py` is the same
  as `v0.1.23.dev1`'s). Every file is written by `MetaState.write`:
  `yaml.safe_dump` with sorted keys, no header, one trailing newline.
  A missing or empty file loads as `{}`; **a key with nothing after it
  (`runs:` alone) loads as null and breaks the writers**, so the
  explicit `[]` or `{}` is written.

  | File | Its text when empty | Writer (installed release) |
  | --- | --- | --- |
  | `runs.yaml` | `runs: []` | `engine/meta_state.py` `record_run` |
  | `releases.yaml` | `current: {}` and `releases: []`, on two lines | `engine/release.py` `release` |
  | `image-tests.yaml` | `builds: {}` | `engine/meta_state.py` `record_image_test` |
  | `mod-tests.yaml` | `results: {}` | `engine/mod_tests.py` `run_mod_tests` (the one writer that writes this text itself) |
  | `verifications.yaml` | `verifications: []` | `engine/meta_state.py` `record_verification` |
  | `login-proofs.yaml` | `proofs: []` | `engine/meta_state.py` `record_login_proof` |
  | `pins.yaml` | `upgrades: []`, the other keys left as the runs left them: `images: {}`, `instances: {}` and `pending_replacements: {}` after the teardown | the pin writers of `engine/meta_state.py` (`_pins`) |
  | `runtime-facts.yaml` | the blocks of `aws-east1` and `west1` under `runtimes:` deleted; the others kept | `base/network_facts.py` `discover` |

- In `pins.yaml` only `upgrades` is emptied: nothing outside
  `meta_state.py` reads it. Any pin left would have to name a build
  `lineage.yaml` records, or the strict query reports it as hard
  drift (`engine/state_query.py` `pin_drift`); after the teardown
  none is left.
- In `runtime-facts.yaml`, the two runtimes' entries removed and
  nothing else changed. This is clean only because the same branch
  removes both runtimes from `cfg/runtime-builders.yml` first (T043):
  a configured runtime with no entry is reported by validation.
- With `runs.yaml` empty, `engine/standing.py` reads the identity read
  model as "never executed" and stops counting the groups and users as
  a workspace's standing records until the next run that includes
  identity. The strict query after the exception (T056) shows whether
  that changes its result; if it does, the walk stops there for the
  operator's decision, and no identity run is made to repair it.
- Its message names specification 001, research R6 and the
  operator's approval in their own words, and says that the old
  entries are read behind the tag.
- It passes the public-safe hook (never bypassed).
- After it: `just validate`, `just record`, `just state-query
  --strict`, each passing.

## What the exception never touches

`instance-state.yaml`, `storage-state.yaml`, `identity.yaml`,
`ids.yaml`, `aliases.txt` (except the system's own commenting out),
`state-locations.yaml`, `lineage.yaml`, and the pins the runs own.

Run ids are written by every run into `generated/identity/run-identity.sh`,
`meta-state/identity.yaml` (its `run:` line), `state-locations.yaml`,
`launch-params.yaml`, `storage.yaml` and `runs.yaml`. A comparison
of a kept file across the reset strips those lines first (research
R5).
