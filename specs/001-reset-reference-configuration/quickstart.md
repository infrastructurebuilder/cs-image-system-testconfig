# Quickstart: the walk of the reset

This is the walk the operator makes, step by step, and the check that
ends each box. It is the acceptance of specification 001 (the
constitution's definition of done, point 3). The commands and what
each writes are in [contracts/](contracts/); the reasons are in
[research.md](research.md). The tasks ([tasks.md](tasks.md)) turn
each box into tasks with their records; a box here is written again
there, at a higher version, when a task makes it exact.

Rewritten 2026-12-18 after the analysis (research R4): the teardown's
declarations come before the machines, the release and the standing
machine's launch have a dry box (the first launch has none: T005 g), every step ends with the records written again and
checked, and `main` is pushed only after a dry run of CI on
`develop`.

**Every real step deletes or makes something in a cloud, and every
one is yours to start.** Nothing in this walk runs without your word,
and each real run has a dry form you read first. Nothing outside the
list that 002's `teardown-list` prints is touched (FR-000).

All boxes run from the repository's root in your own terminal, with
this repository's `.envrc` loaded (your AWS profile, Google Cloud
credentials, the Okta and OPA variables and the age identity), and
with `CSIS="$HOME/.local/bin/cs-image-system"` exported, the release
the tree pins. **The export comes after `.envrc` is loaded**: this
repository's `.envrc` sets `CSIS` to a development checkout's venv,
which lacks the provider families (`just preflight` then says the
`aws` runtime plugin is not installed). direnv sets it again whenever
it reloads (a new shell, leaving and re-entering the directory, an
edit of `.envrc`), so step 1's box 1 is run again after any of them.

How long each step takes is not yet measured: "I don't know how long
this will take" applies to every box that calls a cloud, until the
walk's first run of that box records its time.

## The steps

| # | Step | Where | Deletes |
| ---: | --- | --- | --- |
| 1 | Before anything is removed | `develop` | nothing |
| 2 | The teardown's declarations | `feature/001-teardown`, merged into `develop`, not pushed yet | nothing (declarations and the dry emission) |
| 3 | Machines | `develop` | `coops-model`; the records of `gce-test` |
| 4 | Images | `develop` | every recorded image on both runtimes, with their snapshots |
| 5 | Storages | `develop` | the six storages, with their contents |
| 6 | The emptiness checks | `develop` | nothing |
| 7 | The rewrite and the records' exception | `feature/001-rewrite` | nothing in a cloud; old record entries (on your approval) |
| 8 | Bake, prove, release | `develop` | nothing (an ephemeral machine is made and torn down) |
| 9 | The standing machine | `feature/001-standing`, then `develop` | nothing |
| 10 | The dry run of CI, then `main` | `develop`, then `main` | nothing |

## The end of every recorded step

Steps 3, 4, 5, 8 and 9 end with this box. A run commits its records
itself but writes the emission only for the runtime it touched;
`just record` writes the whole emission again, so `config-drift`
passes on the commit you push (research R4).

```sh
# step end -- box 1 of 1 -- v1
just record && just config-drift && just state-query --strict \
  && git push origin develop
```

Check: every command exits 0 and `develop` is pushed. Never `main`.
Note the CI run the push starts and its result for the records:
`GH_PAGER=cat /usr/local/opt/gh/bin/gh run list --branch develop
--limit 1`.

## 1. Before anything is removed

```sh
# before -- box 1 of 6 -- v3
cd "$(git rev-parse --show-toplevel)"
export CSIS="$HOME/.local/bin/cs-image-system"   # after .envrc: the pinned release
git checkout develop && git fetch origin && git merge --ff-only origin/main
git status --short
"$CSIS" --version
just preflight 2>&1 | tail -1
git rev-parse --abbrev-ref HEAD
```

Check: the merge fast-forwards or says "Already up to date", nothing
is listed as changed, the version is `cs-image-system 0.1.23.dev1`,
preflight's last line is `preflight: every session present`, and the
last line is `develop`. If the merge is refused, stop.

```sh
# before -- box 2 of 6 -- v2
# time: about what the last take's "took:" line said
GOOGLE_OAUTH_ACCESS_TOKEN="$(gcloud auth print-access-token)" \
  scripts/inventory take
```

Check: `take: settled`. Then accept it as 002's quickstart says
("the re-take", boxes 2 to 4) (**YOUR DECISION D4**: default, a fresh
take before the teardown). This is the first of the reset's two
takes; the second is in step 6.

```sh
# before -- box 3 of 6 -- v2
scripts/inventory check
scripts/inventory teardown-list
```

Check: `check: passed`, and the last line names the list's file.
Every row's kind is one of the kinds in
[data-model.md](data-model.md) ("The list, kind by kind"); a kind not
there stops the walk.

```sh
# before -- box 4 of 6 -- v3
cd "$(git rev-parse --show-toplevel)"
export CSIS="$HOME/.local/bin/cs-image-system"   # after .envrc: the pinned release
mkdir -p _private/reset-001
just state-query --strict --json > _private/reset-001/state-before.json
just state-query --strict; echo "exit: $?"
```

Check: the last line is `exit: 0`, after the summary's counts. A
stopped machine is a note, not a failure.

```sh
# before -- box 5 of 6 -- v4
# the identity plan, run dry (YOUR DECISION D2: default, a plan by hand
# on a private copy of each identity root, without a lock).
# Needs .envrc: CSIS_CONFIG_IDENTITY (the copy's ciphertexts), the
# TF_VAR_ pair the OPA provider reads, the OKTA_API_ variables the Okta
# provider reads, and AWS_PROFILE (the state backend).
# Set `when` to before, teardown or end: each run gets a fresh copy.
when=before
cd "$(git rev-parse --show-toplevel)"
export CSIS="$HOME/.local/bin/cs-image-system"   # after .envrc: the pinned release
export PATH="$(dirname "$CSIS"):$PATH"
for g in oktagroups/group-generation okta-tf-users/user-generation; do
  r="${g%%/*}"; out="_private/reset-001/plan-$when-$r"; dst="$out/${g#*/}"
  [ -e "$out" ] && { echo "$r: $out exists, pick another name"; continue; }
  cs-image-system materialize "generated/identity/$g" "$dst" >/dev/null \
  && (cd "$dst" \
    && /usr/local/bin/tofu init -input=false -reconfigure -no-color \
         -backend-config="$(ls *.tfbackend.hcl)" >/dev/null \
    && /usr/local/bin/tofu plan -input=false -lock=false -detailed-exitcode \
         -no-color > ../plan.txt; rc=$?; tail -3 ../plan.txt; echo "$r: $rc")
done
```

Check: both last lines end in `: 0` (no change), each after its
plan's summary. `2` means the plan proposes a change: stop, nothing
is torn down (FR-001, user story 2, scenario 1). `1` is an error:
read it before going on. The plan's full text stays in `_private/`.

What T002 found (2026-12-18), so the box is exact:

- The roots are `generated/identity/oktagroups/group-generation/`
  (backend file `oktagroups-group-generation.tfbackend.hcl`; provider
  `okta/oktapam`) and `generated/identity/okta-tf-users/user-generation/`
  (`okta-tf-users-user-generation.tfbackend.hcl`; provider
  `okta/okta`). Both keep their state in the `s3-east2` backend.
- The emitted roots carry `ENC[age:...]` ciphertexts, so a plain copy
  would plan with ciphertext as values. The box copies each root with
  the system's own `cs-image-system materialize <root> <destination>`,
  the step every identity run takes first
  (`generated/identity/run-identity.sh`), into a destination of its
  own under `_private/reset-001/`. The destination is new each time,
  so nothing is synced back into `generated/` (materialize copies back
  only `.terraform.lock.hcl`, and only from a mirror that already
  holds one).
- `_private/reset-001/plan-<when>-<root>/<generation>/` sits four
  levels below the root, as `generated/identity/<root>/<generation>/`
  does, so the module source `../../../../tfmodules/okta_opa_module`
  resolves.
- Each root has one `data "external"` block whose program is
  `cs-image-system`: `identity export-gids` in the groups root (it
  reads each group's gid from OPA, read only by design:
  `engine/commands/identity_gids.py`) and `decrypt --json` in the users
  root. `PATH="$(dirname "$CSIS"):$PATH"` puts the pinned command
  first.
- The OPA provider reads the variables
  `nos_coastal_modeling_cloud_sandbox_key` and `..._secret` (as the
  `TF_VAR_` pair); the Okta provider reads the `OKTA_API_` variables;
  `.envrc` exports both, and `CSIS_CONFIG_IDENTITY` and `AWS_PROFILE`.
  No value was read.
- `init -reconfigure` writes only into the copy; `plan -lock=false`
  without `-out` writes nothing to the state and changes nothing in
  Okta or OPA.

```sh
# before -- box 6 of 6 -- v2
# YOUR DECISION D8: the tag's name; default 001-reset-before.
# The message is written by T012 into _private/reset-001/tag-message.txt:
# this specification, 0.1.23.dev1, the seven counts, the query's result.
git tag -a 001-reset-before -F _private/reset-001/tag-message.txt
git push origin 001-reset-before
git show "001-reset-before^{commit}":meta-state/lineage.yaml | grep -c build_id
git rev-parse "001-reset-before^{commit}" HEAD
```

Check: the count is not 0 (the tag holds the old builds), and the two
hashes printed last are the same.

## 2. The teardown's declarations

On `feature/001-teardown` (**YOUR DECISION D1**: one branch per
declaration change that must come before a real run):
`instances: []`, the series removed from `images/` and
`cfg/os-builders.yml`, `state: destroyed` on the six storages (unless
T005 f found that validation refuses it while a machine still
attaches them), `apply_identity: false` (**YOUR DECISION D3**). Then
`just validate`, `just record`, `just test`, and the branch
squash-merged into `develop` and kept. **Neither branch is pushed
yet**: both go with step 3's end.

```sh
# teardown declarations -- box 1 of 1 -- v2
git checkout develop && git fetch origin && git merge --ff-only origin/main
git log --oneline -1
just config-drift
```

Check: the fast-forward is accepted (the squash commit stays on top),
the log line is the teardown's squash commit, and `config-drift`
exits 0.

## 3. Machines

```sh
# machines -- box 1 of 5 -- v2
just cloud-decommission aws-east2-runtime coops-model yes
```

Check: the runner script shows the gate line with
`--allow-destroy module.instance_coops_model`, and nothing else is
allowed to be destroyed. If the recipe refuses an instance that is no
longer declared, T005 e gives the form to use instead.

```sh
# machines -- box 2 of 5 -- v2
just cloud-decommission aws-east2-runtime coops-model
```

Check: the log shows the plan `0 to add, 0 to change, 3 to destroy`
(the machine, its volume attachment, and the root's own security
group, which goes with the root's last instance: T005 b), the server
registration retired, and a commit made. Write the plan's summary line and "registrations retired: N"
in the records, nothing more of the OPA lines.

```sh
# machines -- box 3 of 5 -- v2
# YOUR DECISION D9: default, the recorded path, dry first
just cloud-decommission gcloud-east1 gce-test yes
```

Check: the gate line names `gce-test`'s module and nothing else.

```sh
# machines -- box 4 of 5 -- v2
just cloud-decommission gcloud-east1 gce-test
grep -c '^  gce-test:' meta-state/pins.yaml meta-state/launch-params.yaml
```

Check: the real run commits and the last command prints 0 for both
files. The upgrade history in `pins.yaml` keeps the name, so only the
instance keys are counted. If either count is 1, run box 5.

```sh
# machines -- box 5 of 5 -- v2
# only if box 4 counted 1: the fallback (no dry form, no --commit)
just cli forget instance gce-test
grep -c '^  gce-test:' meta-state/pins.yaml meta-state/launch-params.yaml
```

Check: 0 for both. The step's end commits it.

Then **the end of every recorded step**, and also `git push origin
feature/001-teardown`.

## 4. Images

```sh
# images -- box 1 of 4 -- v2
just cloud-dispose-images aws-east2-runtime yes
```

Check: it lists every recorded AWS build and refuses none.

```sh
# images -- box 2 of 4 -- v2
just state-query --strict && just cloud-dispose-images aws-east2-runtime
```

Check: the query exits 0, then the disposal commits. Compare the
counts disposed, by kind, with the list's counts by kind, privately
(T028); the records say only "equal" or "differs".

```sh
# images -- box 3 of 4 -- v2
just state-query --strict && just cloud-dispose-images gcloud-east1 yes
```

Check: the query exits 0, and the dry form lists the one recorded
Google Cloud build and refuses none.

```sh
# images -- box 4 of 4 -- v2
just cloud-dispose-images gcloud-east1
grep -c build_id meta-state/lineage.yaml
```

Check: the run commits and the count is 0 (`builds: []`).

Then **the end of every recorded step**.

## 5. Storages

If T005 f found that the storages' `state: destroyed` could not be
merged in step 2, it is merged now, on `feature/001-storages`, as
step 2 describes, before box 1.

```sh
# storages -- box 1 of 2 -- v2
just state-query --strict && just dry storage
```

Check: the query exits 0, and the runner scripts allow the
destruction of the six storages and nothing else.

```sh
# storages -- box 2 of 2 -- v2
just state-query --strict && just run storage
```

Check: the run commits; `meta-state/storage-state.yaml` shows eight
`destroyed` states.

Then **the end of every recorded step**.

## 6. The emptiness checks

```sh
# emptiness -- box 1 of 4 -- v2
just cloud-empty gcloud-east1
```

Check: exit 0.

```sh
# emptiness -- box 2 of 4 -- v2
GOOGLE_OAUTH_ACCESS_TOKEN="$(gcloud auth print-access-token)" \
  scripts/inventory take
```

Check: `take: settled`; accept it (002's quickstart, "the re-take").
This is the reset's second and last take.

```sh
# emptiness -- box 3 of 4 -- v2
scripts/inventory check
scripts/inventory teardown-list
```

Check: `check: passed`; the list holds no row (T005 b: the instance
root's own security group goes with `coops-model`). A row left is
reported by kind and step, and the walk stops for your decision.

```sh
# emptiness -- box 4 of 4 -- v2
# Okta unchanged apart from the run id (research R5)
git diff --exit-code "001-reset-before^{commit}" -- groups/ \
  cfg/group-builders.yml meta-state/ids.yaml bootstrap.yaml \
  generated/bootstrap/ generated/identity/oktagroups/ \
  generated/identity/okta-tf-users/ && echo "identity files: same"
blk() { awk -v k="  $1:" '$0==k{p=1;print;next} p&&/^  [^ ]/{p=0} p' | grep -v ' run: '; }
for w in oktagroups okta-tf-users; do
  diff <(git show "001-reset-before^{commit}":meta-state/state-locations.yaml | blk "$w") \
       <(blk "$w" < meta-state/state-locations.yaml) >/dev/null \
    && echo "state location $w: same" || echo "state location $w: differs"
done
diff <(git show "001-reset-before^{commit}":meta-state/identity.yaml | grep -v '^ *run: ') \
     <(grep -v '^ *run: ' meta-state/identity.yaml) >/dev/null \
  && echo "identity.yaml: same" || echo "identity.yaml: differs"
```

Check: four lines, each ending in `same`. Then step 1's box 5
again: both identity plans exit 0.

## 7. The rewrite and the records' exception

On `feature/001-rewrite`: the declarations of
[contracts/declarations.md](contracts/declarations.md), without
`login-node`; `README.md`'s "What stands" and the `efs-storage`
decision closed (FR-017); `just validate`, `just record`, `just
test`. Then, as its own commit, the records' exception of
[contracts/records.md](contracts/records.md) (**YOUR DECISION D5**,
made only on your approval in your own words). After it, `just
validate`, `just record`, `just state-query --strict`, and only then
`just test-mods --strict` (no cached result may answer for the new
modification). Squash-merged, kept, and the end of the step: `just
config-drift` on `develop`, then `develop` pushed.

## 8. Bake, prove, release

**No `just record`, no dry run and no push between box 2 and box 6**:
any run that generates the instance-image lifecycle would pin
`login-proof` to the build while it is not yet released, and every
later run, the release included, would refuse (research R10, T005 g).
The dry bake of box 1 comes before the bake and pins nothing.

```sh
# bake -- box 1 of 6 -- v2
just cloud-bake aws-east2-runtime yes
```

Check: the dry run plans `base-alma10` and `imgfile-login` on
`aws-east2-runtime` and nothing else.

```sh
# bake -- box 2 of 6 -- v2
just cloud-bake aws-east2-runtime
grep -c build_id meta-state/lineage.yaml
```

Check: the real run commits and the count is 2.

```sh
# bake -- box 3 of 6 -- v3
# no dry launch here (T005 g; your answer E1): it would pin login-proof
# to the unreleased build, and every later run would refuse
git status --short
git log --oneline -1
```

Check: nothing is listed as changed, and the last line is the bake's
commit: no run has been made since the bake.

```sh
# bake -- box 4 of 6 -- v2
just cloud-launch aws-east2-runtime
```

Check: `login-proof` launches, verifies, records a passing post-bake
result in `meta-state/image-tests.yaml`, and is torn down; the run
commits.

```sh
# bake -- box 5 of 6 -- v2
just state-query --strict && just dry release
```

Check: the query exits 0, and the dry release names the new
`imgfile-login` build for `default` and nothing else.

```sh
# bake -- box 6 of 6 -- v2
just run release
```

Check: the run commits; `meta-state/releases.yaml` names the new
build for `default`.

Then **the end of every recorded step**.

## 9. The standing machine

On `feature/001-standing`: `login-node` declared; `just validate`,
`just record` (it binds `login-node` to the released build), `just
test`; squash-merged, kept, both pushed. Then from `develop`:

```sh
# standing -- box 1 of 3 -- v2
just cloud-launch aws-east2-runtime yes
```

Check: the gate allows `login-node` (and the ephemeral `login-proof`,
which runs again) and nothing else; nothing is destroyed.

```sh
# standing -- box 2 of 3 -- v2
just cloud-launch aws-east2-runtime
grep -n '^#' meta-state/aliases.txt | tail -1
```

Check: `login-node` launches from the released build and the run
commits; the last line is the alias it spent, the pool's first free
name, commented out.

```sh
# standing -- box 3 of 3 -- v2
just cloud-verify aws-east2-runtime login-node sft
```

Check: the last line reads `cloud-verify: login through the managed
policy confirmed` (a member's login, as your enrolled client).

Then **the end of every recorded step**, with `just test` before it,
and the identity checks again: step 1's box 5 and step 6's box 4.

## 10. The dry run of CI, then `main`

```sh
# main -- box 1 of 2 -- v2
# login-node must be running; a dry dispatch on develop performs nothing
GH_PAGER=cat /usr/local/opt/gh/bin/gh workflow run ci.yml --ref develop -f mode=dry
sleep 10
id=$(GH_PAGER=cat /usr/local/opt/gh/bin/gh run list --workflow ci.yml --branch develop \
       --event workflow_dispatch --limit 1 --json databaseId -q '.[0].databaseId')
echo "run: $id"
GH_PAGER=cat /usr/local/opt/gh/bin/gh run watch "$id" --exit-status
```

Check: the run passes. Read each job's summary: the guard on
`gcloud-east1` passed, and `cloud-perform` would bake nothing.

```sh
# main -- box 2 of 2 -- v2
# login-node must be running
git push origin develop:main
sleep 10
id=$(GH_PAGER=cat /usr/local/opt/gh/bin/gh run list --workflow ci.yml --branch main \
       --event push --limit 1 --json databaseId -q '.[0].databaseId')
echo "run: $id"
GH_PAGER=cat /usr/local/opt/gh/bin/gh run watch "$id" --exit-status
```

Check: the run on `main` passes, and each job's summary shows its
steps ran: `perform`'s guard passed, `cloud-perform` baked nothing,
and the login proof logged into `login-node` as the workload. After
this push the machine's power state is yours. A later push that
finds it stopped skips the login proof and says so (FR-016); whether
to make one is your choice (T074).

## Afterwards

- The tasks' records hold each step's commit, counts, CI run and
  time.
- The changes owed in cs-image-system (plan, "Principle X") are made
  or raised there (**YOUR DECISION D12**).
- `/speckit-converge 001`, then the specification's status and its
  row in [specs/README.md](../README.md).
