"""The reading of the records (specification 002, task T031).

Research R6, R7; FR-006, FR-014, FR-016; SC-003; decisions D3, D4, D5, and C1a and
C1b of the analysis; readings B, C and X. The state-file reads are handed to a fake
guarded sender that records the allow-list and the buckets and keys it was given.

What these cases ask of ``account_inventory.records`` (T042):

- ``records.read_meta_state(root, places)``: one mapping for each value the field
  map names: ``file``, ``at`` (the field, its wildcards filled in), ``value``,
  ``sense``, ``place``, ``stands``.
- ``records.state_file_locations(root)``: each state file the records name:
  ``record_ref``, ``bucket``, ``key``, ``region``, ``profile``; the workspaces of
  ``state-locations.yaml`` and the bootstrap root's ``backend`` block.
- ``records.parse_state(body)``: ``(resources, skipped)``: the AWS and Google
  provider's resources (``mode``, ``type``, ``address``, ``attributes`` on the
  short list), and how many of other providers were skipped.
- ``records.read_records(root, places, *, new_sender, allowed, profile_setting)``:
  a ``Records`` (``meta_state``, ``state_files``, ``resources``, ``unread``,
  ``to_json()``). ``new_sender(profile, region)`` gives the guarded sender; it is
  asked ``permit_state_files(pairs)`` before any read, then ``call("s3",
  "GetObject", allow_list="state-files", ...)``.
- ``records.recheck(found, new_sender)``: whether a state file read at the start
  moved (reason ``records moved``); each ``etag_end`` filled in.
- ``records.read_declarations(root, places, found)``: ``{"declarations": [...],
  "foundation": [...]}``.
- ``records.link(resources, found, listed_calls, *, mark)``: sets each resource's
  ``record_ref``; gives ``(resources, record_only, findings)``. ``mark`` is the value
  this configuration's ``csis_config`` carries: a match by name alone is a record only
  on a resource that carries it (T139).
"""

from __future__ import annotations

import builtins
import json
from typing import Any

import pytest

from account_inventory import compare, places, records
from tests.conftest import (
    PLACES,
    PROFILE,
    STATE_BUCKET,
    TREE,
    resource,
    state_file_bytes,
)

AWS, GCP = PLACES
EBS_KEY = "statefiles/example/aws_ebs.tfstate"
PD_KEY = "statefiles/example/gcp_pd.tfstate"
BOOT_KEY = "statefiles/example/bootstrap.tfstate"
ETAG = '"0123456789abcdef0123456789abcdef"'
MOVED = '"fedcba9876543210fedcba9876543210"'
BODIES = {EBS_KEY: "aws-ebs.json", PD_KEY: "gcp-pd.json", BOOT_KEY: "bootstrap.json"}
MARK = "example-config-tree"


class FakeStateSender:
    """S3 GetObject only; records what it is handed."""

    def __init__(
        self,
        log: list[Any],
        *,
        refuse: dict[str, tuple[str, int]] | None = None,
        moved: bool = False,
    ) -> None:
        self.log = log
        self.refuse = refuse or {}
        self.moved = moved

    def permit_state_files(self, pairs: set[tuple[str, str]]) -> None:
        self.log.append(("permit", frozenset(pairs)))

    def call(
        self,
        service: str,
        operation: str,
        *,
        allow_list: str,
        region: str,
        parameters: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        params = dict(parameters or {})
        self.log.append(("call", service, operation, allow_list, region, params))
        key = params["Key"]
        if key in self.refuse:
            code, status = self.refuse[key]
            raise places.CloudError(code, status)
        if "IfNoneMatch" in params:
            if not self.moved:
                raise places.CloudError("304", 304)
            return {"ETag": MOVED, "Body": state_file_bytes(BODIES[key])}
        return {"ETag": ETAG, "Body": state_file_bytes(BODIES[key])}


@pytest.fixture
def two() -> list[places.Place]:
    return places.read_places(TREE)


def _senders(log: list[Any], **kwargs: Any) -> Any:
    made: list[tuple[str | None, str]] = []

    def new_sender(profile: str | None, region: str) -> FakeStateSender:
        made.append((profile, region))
        return FakeStateSender(log, **kwargs)

    new_sender.made = made  # type: ignore[attr-defined]
    return new_sender


# ------------------------------------------------------------------ meta-state


def test_each_mapped_file_yields_its_sense(two: list[places.Place]) -> None:
    found = records.read_meta_state(TREE, two)
    by = {(r["file"], r["value"]): r for r in found}
    assert by[("meta-state/lineage.yaml", "ami-0123456789abcdef0")]["sense"] == "made"
    instance = by[("meta-state/instance-state.yaml", "i-0123456789abcdef0")]
    assert instance["sense"] == "made"
    assert instance["place"] == AWS
    assert instance["at"] == "instances.example-node.current.instance_id"
    # history is closed: an old generation is no record
    assert ("meta-state/instance-state.yaml", "i-0fedcba9876543210") not in by
    assert by[("meta-state/storage.yaml", "example-volume")]["sense"] == "made"
    assert by[("meta-state/storage-state.yaml", "example-project-example-bucket")]["place"] == GCP
    for value in (
        "vpc-0123456789abcdef0",
        "subnet-0123456789abcdef0",
        "sg-0123456789abcdef0",
        "default",
    ):
        assert by[("meta-state/runtime-facts.yaml", value)]["sense"] == "used"


def test_a_destroyed_storage_is_no_record(two: list[places.Place]) -> None:
    found = records.read_meta_state(TREE, two)
    scratch = [r for r in found if r["value"] == "old-scratch"]
    assert scratch
    assert all(r["stands"] is False for r in scratch)
    assert all(r["stands"] for r in found if r["value"] == "example-volume")


def test_only_made_counts_as_a_record(two: list[places.Place]) -> None:
    found = records.read_meta_state(TREE, two)
    assert {r["sense"] for r in found} == {"made", "used"}
    assert all(r["sense"] == "used" for r in found if r["file"] == "meta-state/runtime-facts.yaml")


def test_meta_state_and_generated_are_never_opened_for_writing(
    two: list[places.Place], monkeypatch: pytest.MonkeyPatch
) -> None:
    opened: list[tuple[str, str]] = []
    real_open = builtins.open

    def watching_open(file: Any, mode: str = "r", *args: Any, **kwargs: Any) -> Any:
        opened.append((str(file), mode))
        return real_open(file, mode, *args, **kwargs)

    monkeypatch.setattr(builtins, "open", watching_open)
    records.read_records(TREE, two, new_sender=_senders([]), allowed=True, profile_setting=None)
    read = [(f, m) for f, m in opened if "/meta-state/" in f or "/generated/" in f]
    assert read  # they were read
    assert all(not set(m) & set("wax+") for _, m in read)


# ------------------------------------------------------------------ state files


def test_the_state_files_are_the_workspaces_and_the_bootstrap_backend() -> None:
    found = {s["key"]: s for s in records.state_file_locations(TREE)}
    assert set(found) == {EBS_KEY, PD_KEY, BOOT_KEY}
    assert found[EBS_KEY]["bucket"] == STATE_BUCKET
    assert (
        found[EBS_KEY]["record_ref"] == "meta-state/state-locations.yaml workspaces.aws-ebs (made)"
    )
    assert found[BOOT_KEY]["record_ref"] == 'generated/bootstrap/providers.tf backend "s3" (made)'
    assert found[BOOT_KEY]["region"] == "us-east-2"


def test_each_state_file_is_one_get_object_on_the_state_files_list(two: list[places.Place]) -> None:
    log: list[Any] = []
    new_sender = _senders(log)
    found = records.read_records(
        TREE, two, new_sender=new_sender, allowed=True, profile_setting=None
    )
    permits = [entry[1] for entry in log if entry[0] == "permit"]
    assert permits and permits[0] == {
        (STATE_BUCKET, EBS_KEY),
        (STATE_BUCKET, PD_KEY),
        (STATE_BUCKET, BOOT_KEY),
    }
    calls = [entry for entry in log if entry[0] == "call"]
    assert {(c[1], c[2], c[3]) for c in calls} == {("s3", "GetObject", "state-files")}
    keys = sorted(c[5]["Key"] for c in calls)
    assert keys == sorted([EBS_KEY, PD_KEY, BOOT_KEY])  # one read each, no lock object
    assert not any(k.endswith(".tflock") for k in keys)
    # the profile is the one state-locations.yaml gives, the setting absent (D5)
    assert {p for p, _ in new_sender.made} == {PROFILE}
    assert all(s.read for s in found.state_files)


def test_the_setting_names_the_profile_of_the_state_file_reads(two: list[places.Place]) -> None:
    new_sender = _senders([])
    records.read_records(
        TREE, two, new_sender=new_sender, allowed=True, profile_setting="example-readonly"
    )
    assert {p for p, _ in new_sender.made} == {"example-readonly"}


def test_without_allow_state_files_each_is_unread_would_bill(two: list[places.Place]) -> None:
    log: list[Any] = []
    found = records.read_records(
        TREE, two, new_sender=_senders(log), allowed=False, profile_setting=None
    )
    assert not [e for e in log if e[0] == "call"]
    assert {u["reason"] for u in found.unread} == {"would-bill"}
    assert len(found.unread) == 3
    assert found.resources == []


def test_a_state_file_keeps_only_the_short_list_and_skips_other_providers() -> None:
    kept, skipped = records.parse_state(state_file_bytes("aws-ebs.json"))
    assert skipped == 2  # okta_group and the enrollment token, dropped unread
    assert {r["type"] for r in kept} == {"aws_ebs_volume", "aws_s3_bucket", "aws_vpc"}
    for r in kept:
        assert set(r) == {"mode", "type", "address", "attributes"}
        assert set(r["attributes"]) <= {"id", "arn", "self_link", "name", "bucket"}
    volume = next(r for r in kept if r["type"] == "aws_ebs_volume")
    assert volume["address"] == "module.storage.aws_ebs_volume.storage"
    assert volume["mode"] == "managed"
    text = json.dumps(kept)
    assert "token" not in text and "okta" not in text


def test_managed_is_made_and_data_is_used(two: list[places.Place]) -> None:
    found = records.read_records(
        TREE, two, new_sender=_senders([]), allowed=True, profile_setting=None
    )
    senses = {(r["type"], r["sense"]) for s in found.state_files for r in s.record_values()}
    assert ("aws_ebs_volume", "made") in senses
    assert ("aws_iam_role", "made") in senses  # the CI roles the bootstrap root makes (D4)
    for data_type in (
        "google_iam_workload_identity_pool",
        "google_iam_workload_identity_pool_provider",
        "google_service_account",
        "aws_iam_openid_connect_provider",
        "aws_vpc",
    ):
        assert (data_type, "used") in senses


def test_each_state_file_read_is_itself_a_resource(two: list[places.Place]) -> None:
    found = records.read_records(
        TREE, two, new_sender=_senders([]), allowed=True, profile_setting=None
    )
    by = {r["identifier"]: r for r in found.resources}
    arn = f"arn:aws:s3:::{STATE_BUCKET}/{EBS_KEY}"
    state = by[arn]
    assert state["kind"] == "aws:s3:GetObject:state-file"
    assert state["region"] == "global"
    assert state["place"] == AWS
    assert state["seen_by"] == "state-file read"
    assert state["record_ref"] == "meta-state/state-locations.yaml workspaces.aws-ebs (made)"
    assert (
        by[f"arn:aws:s3:::{STATE_BUCKET}/{BOOT_KEY}"]["record_ref"]
        == 'generated/bootstrap/providers.tf backend "s3" (made)'
    )
    assert state["key"] == f"{AWS}/global/aws:s3:GetObject:state-file/{arn}"


def test_a_state_file_refused_or_missing_is_unread_and_no_resource(two: list[places.Place]) -> None:
    for code, status in (("AccessDenied", 403), ("NoSuchKey", 404)):
        found = records.read_records(
            TREE,
            two,
            new_sender=_senders([], refuse={PD_KEY: (code, status)}),
            allowed=True,
            profile_setting=None,
        )
        (unread,) = found.unread
        assert unread["reason"] == "state-file-unread"
        assert unread["cloud_said"] == code
        assert (
            unread["resource"]
            == f"{AWS}/global/aws:s3:GetObject:state-file/arn:aws:s3:::{STATE_BUCKET}/{PD_KEY}"
        )
        assert not any(r["identifier"].endswith(PD_KEY) for r in found.resources)


def test_a_state_file_whose_tag_moved_unsettles_the_take(two: list[places.Place]) -> None:
    found = records.read_records(
        TREE, two, new_sender=_senders([]), allowed=True, profile_setting=None
    )
    assert records.recheck(found, _senders([])) is False
    assert all(s.etag_end == ETAG for s in found.state_files)
    again = records.read_records(
        TREE, two, new_sender=_senders([]), allowed=True, profile_setting=None
    )
    assert records.recheck(again, _senders([], moved=True)) is True
    assert any(s.etag_end == MOVED for s in again.state_files)


class RecheckSender(FakeStateSender):
    """The first reads answer; the re-checks of one key answer in turn from
    ``answers`` (a ``(code, status)`` raised), then 304."""

    def __init__(self, log: list[Any], answers: list[tuple[str, int | None]]) -> None:
        super().__init__(log)
        self.answers = answers

    def call(self, service: str, operation: str, **kwargs: Any) -> dict[str, Any]:
        params = kwargs.get("parameters") or {}
        if "IfNoneMatch" in params and params["Key"] == EBS_KEY and self.answers:
            code, status = self.answers.pop(0)
            raise places.CloudError(code, status)
        return super().call(service, operation, **kwargs)


def _rechecked(
    two: list[places.Place], answers: list[tuple[str, int | None]], wait: Any = None
) -> tuple[bool, records.Records, list[str]]:
    found = records.read_records(
        TREE, two, new_sender=_senders([]), allowed=True, profile_setting=None
    )
    log: list[Any] = []
    limits: list[str] = []
    moved = records.recheck(
        found,
        lambda profile, region: RecheckSender(log, answers),
        wait=wait,
        limits=limits,
    )
    return moved, found, limits


def test_an_expired_session_in_the_recheck_is_waited_for(two: list[places.Place]) -> None:
    # T093: an expired session is no move; the re-check waits and asks again
    waited: list[int] = []
    answers: list[tuple[str, int | None]] = [("ExpiredToken", 400)]
    moved, found, limits = _rechecked(two, answers, wait=lambda: waited.append(1))
    assert moved is False and waited == [1] and limits == []
    assert all(s.etag_end == ETAG for s in found.state_files if s.read)


def test_a_session_that_does_not_come_back_ends_the_recheck(two: list[places.Place]) -> None:
    def lost() -> None:
        raise RuntimeError("session lost")

    with pytest.raises(RuntimeError):
        _rechecked(two, [("ExpiredToken", 400)], wait=lost)


def test_only_a_changed_tag_or_a_gone_object_counts_as_moved(two: list[places.Place]) -> None:
    moved, found, limits = _rechecked(two, [("AccessDenied", 403)])
    assert moved is False
    (line,) = limits
    assert EBS_KEY in line and "AccessDenied" in line
    ebs = next(s for s in found.state_files if s.key == EBS_KEY)
    assert ebs.etag_end is None
    moved, _, limits = _rechecked(two, [("NoSuchKey", 404)])
    assert moved is True and limits == []


def test_records_json_holds_only_what_the_contract_names(two: list[places.Place]) -> None:
    found = records.read_records(
        TREE, two, new_sender=_senders([]), allowed=True, profile_setting=None
    )
    written = found.to_json()
    assert set(written) == {"meta_state", "state_files"}
    for state in written["state_files"]:
        assert set(state) == {
            "record_ref",
            "bucket",
            "key",
            "read",
            "etag_start",
            "etag_end",
            "skipped_other_providers",
            "resources",
        }
    assert "max_session_duration" not in json.dumps(written)


# ------------------------------------------------------------------ declarations


def test_declarations_name_what_the_configuration_uses_and_does_not_create(
    two: list[places.Place],
) -> None:
    found = records.read_records(
        TREE, two, new_sender=_senders([]), allowed=True, profile_setting=None
    )
    declared = records.read_declarations(TREE, two, found)
    values = {(d["value"], d["file"]) for d in declared["declarations"]}
    assert ("vpc-0123456789abcdef0", "cfg/runtime-builders.yml") in values
    assert ("subnet-0123456789abcdef1", "cfg/runtime-builders.yml") in values
    assert ("runner@example-project.iam.gserviceaccount.com", "cfg/runtime-builders.yml") in values
    assert ("example-state-bucket", "cfg/state-backends.yml") in values
    assert ("example-ci-read", "bootstrap.yaml") in values
    assert ("vpc-0123456789abcdef0", "meta-state/runtime-facts.yaml") in values
    # every data resource of a state file, with the state file and its address
    from_state = [d for d in declared["declarations"] if d["file"].startswith("state file ")]
    assert any("data.google_iam_workload_identity_pool.ci" in d["field"] for d in from_state)
    assert any("data.aws_iam_openid_connect_provider.github" in d["field"] for d in from_state)
    assert not any(
        ".aws_ebs_volume." in d["field"] for d in from_state
    )  # managed is no declaration
    # the runtime on an account that is no place is not read
    assert not any("vpc-0fedcba9876543210" == d["value"] for d in declared["declarations"])
    for d in declared["declarations"]:
        assert d["field"]


def test_the_foundation_list_is_bootstrap_and_the_state_objects_only(
    two: list[places.Place],
) -> None:
    found = records.read_records(
        TREE, two, new_sender=_senders([]), allowed=True, profile_setting=None
    )
    foundation = records.read_declarations(TREE, two, found)["foundation"]
    values = {f["value"] for f in foundation}
    assert {"example-ci-read", "example-ci-apply", "example-pool", "example-provider"} <= values
    for key in (EBS_KEY, PD_KEY, BOOT_KEY):
        assert f"arn:aws:s3:::{STATE_BUCKET}/{key}" in values
    needed = {f["needed"].split(" ")[0] for f in foundation}
    assert needed <= {
        "bootstrap.yaml",
        "meta-state/state-locations.yaml",
        "generated/bootstrap/providers.tf",
    }


# ------------------------------------------------------------------ the link


def test_link_sets_record_ref_and_writes_the_two_findings(two: list[places.Place]) -> None:
    found = records.read_records(
        TREE, two, new_sender=_senders([]), allowed=True, profile_setting=None
    )
    instance = resource(
        AWS, "us-east-2", "aws:ec2:DescribeInstances:Instances", "i-0123456789abcdef0"
    )
    volume = resource(AWS, "us-east-2", "aws:ec2:DescribeVolumes:Volumes", "vol-0123456789abcdef0")
    vpc = resource(AWS, "us-east-2", "aws:ec2:DescribeVpcs:Vpcs", "vpc-0123456789abcdef0")
    listed = {
        "aws:ec2:DescribeInstances",
        "aws:ec2:DescribeVolumes",
        "aws:ec2:DescribeVpcs",
        "aws:ec2:DescribeImages",
    }
    linked, record_only, findings = records.link(
        [instance, volume, vpc, *found.resources], found, listed, mark=MARK
    )
    by = {r["identifier"]: r for r in linked}
    assert (
        by["i-0123456789abcdef0"]["record_ref"]
        == "meta-state/instance-state.yaml instances.example-node.current.instance_id (made)"
    )
    assert by["vol-0123456789abcdef0"]["record_ref"].endswith("(made)")
    assert by["vpc-0123456789abcdef0"]["record_ref"].endswith("(used)")
    # the image the lineage names is of a listed kind and was not found
    assert any(
        f["value"] == "ami-0123456789abcdef0" and f["reason"] == "recorded-not-found"
        for f in findings
    )
    # a storage's name, which no call lists, enters as a record-only resource
    names = {r["identifier"]: r for r in record_only}
    assert names["example-volume"]["seen_by"] == "record only"
    assert names["example-volume"]["record_ref"].endswith("(made)")
    # the destroyed storage is no record, and enters as nothing
    assert "old-scratch" not in names
    # a used record that is not found is neither
    assert not any(f["value"] == "default" for f in findings)
    assert "default" not in names
    for finding in findings:
        assert set(finding) == {"value", "file", "at", "place", "reason", "listed_by"}


def test_a_record_joins_only_in_its_own_place_and_by_what_its_field_names(
    two: list[places.Place],
) -> None:
    # T091 (reading AG): another project's resource that merely shares a recorded
    # name or identifier is no record of this configuration's
    found = records.read_records(
        TREE, two, new_sender=_senders([]), allowed=True, profile_setting=None
    )
    # a role named like the storage: a kind no storage is
    role = resource(
        AWS, "global", "aws:iam:ListRoles:Roles", f"arn:aws:iam::{AWS[4:]}:role/example-volume"
    )
    # a disk named like the storage, in the Google place, while the storage is AWS's
    disk = resource(
        GCP,
        "us-central1-a",
        "gcp:compute.v1:compute.disks.aggregatedList:items",
        "projects/example-project/zones/us-central1-a/disks/example-volume",
    )
    # a volume and a Google instance that carry the recorded instance's identifier
    # as a name; the recorded instance itself is not there
    volume = resource(
        AWS, "us-east-2", "aws:ec2:DescribeVolumes:Volumes", "vol-0fedcba9876543210",
        name="i-0123456789abcdef0",
    )  # fmt: skip
    machine = resource(
        GCP,
        "us-central1-a",
        "gcp:compute.v1:compute.instances.aggregatedList:items",
        "projects/example-project/zones/us-central1-a/instances/i-0123456789abcdef0",
    )
    listed = {
        "aws:ec2:DescribeInstances",
        "aws:ec2:DescribeVolumes",
        "aws:iam:ListRoles",
        "gcp:compute.v1:compute.disks.aggregatedList",
        "gcp:compute.v1:compute.instances.aggregatedList",
    }
    linked, record_only, findings = records.link(
        [role, disk, volume, machine, *found.resources], found, listed, mark=MARK
    )
    for other in (role, disk, volume, machine):
        assert "record_ref" not in other or other["record_ref"] is None
    # the recorded instance, of a listed kind, is reported missing
    assert any(
        f["value"] == "i-0123456789abcdef0"
        and f["reason"] == "recorded-not-found"
        and f["listed_by"] == "aws:ec2:DescribeInstances"
        and f["place"] == AWS
        for f in findings
    )
    # the storage, by a name no call lists, still enters as record only
    assert any(r["identifier"] == "example-volume" for r in record_only)
    # and a volume of the storage's own kind and place, named like it, is joined only
    # when it carries this configuration's mark (T139); without it, it is only named
    for marks, sense in (({"csis_config": MARK}, "(made)"), ({}, "(named)")):
        named = resource(
            AWS, "us-east-2", "aws:ec2:DescribeVolumes:Volumes", "vol-0aaaaaaaaaaaaaaa0",
            name="example-volume", marks=marks,
        )  # fmt: skip
        linked, _, _ = records.link([named], found, listed, mark=MARK)
        assert linked[0]["record_ref"].startswith("meta-state/storage")
        assert linked[0]["record_ref"].endswith(sense)


def test_each_declaration_carries_its_place_and_what_its_field_names(
    two: list[places.Place],
) -> None:
    found = records.read_records(
        TREE, two, new_sender=_senders([]), allowed=True, profile_setting=None
    )
    declared = records.read_declarations(TREE, two, found)
    by = {(d["value"], d["file"]): d for d in declared["declarations"]}
    subnet = by[("subnet-0123456789abcdef1", "cfg/runtime-builders.yml")]
    assert "aws:ec2:DescribeSubnets" in subnet["calls"]
    assert subnet["place"] in (AWS, GCP)
    role = next(d for d in declared["declarations"] if d["field"] == "sections.aws.read_role_name")
    assert role["place"] == AWS and role["calls"] == ["aws:iam:ListRoles"]
    # a bootstrap value of no field that names a resource names nothing by itself
    for d in declared["declarations"]:
        if d["file"] == "bootstrap.yaml" and d["field"].endswith(".region"):
            assert d["calls"] == []
    for need in declared["foundation"]:
        assert set(need) == {"value", "needed", "place", "calls"}
    # a declared name joins only a resource of a kind its field names, in its place
    named_role = resource(
        AWS, "global", "aws:iam:ListRoles:Roles", f"arn:aws:iam::{AWS[4:]}:role/example-ci-read"
    )
    bucket = resource(AWS, "global", "aws:s3:ListBuckets:Buckets", "example-ci-read")
    elsewhere = resource(
        GCP, "global", "gcp:iam.v1:iam.projects.serviceAccounts.list:accounts", "example-ci-read"
    )
    assert records.names(role["value"], role["place"], role["calls"], named_role)
    assert not records.names(role["value"], role["place"], role["calls"], bucket)
    assert not records.names(role["value"], role["place"], role["calls"], elsewhere)


# T139: a name is not an identity. A record's bare name, or the last part of an
# identifier that names its resource only within a zone, a region or a location, makes
# a resource "recorded" only when the resource carries this configuration's mark;
# without the mark its reference ends in "(named)" and the operator is asked.

VOLUME_KIND = "aws:ec2:DescribeVolumes:Volumes"
DISK_KIND = "gcp:compute.v1:compute.disks.aggregatedList:disks"
COMPUTE = f"https://www.googleapis.com/compute/v1/projects/{GCP[4:]}"
OURS = {"csis_config": MARK}


def _state(two: list[places.Place], *kept: tuple[str, dict[str, str]]) -> records.Records:
    """Records of one state file that holds the given resources, each a type and its
    identifying values."""
    state = records.StateFile(
        record_ref="meta-state/state-locations.yaml workspaces.example (made)",
        bucket=STATE_BUCKET,
        key=EBS_KEY,
        region="us-east-2",
        profile=None,
        read=True,
        resources=[
            {"mode": "managed", "type": t, "address": f"{t}.this[{n}]", "attributes": values}
            for n, (t, values) in enumerate(kept)
        ],
    )
    return records.Records(meta_state=[], state_files=[state], resources=[], unread=[], places=two)


def _meta(two: list[places.Place], file: str, at: str, value: str, place: str) -> records.Records:
    line = {"file": file, "at": at, "value": value, "sense": "made", "place": place, "stands": True}
    return records.Records(meta_state=[line], state_files=[], resources=[], unread=[], places=two)


def _volume(number: int, region: str = "us-east-2", **fields: Any) -> dict[str, Any]:
    return resource(AWS, region, VOLUME_KIND, f"vol-0aaaaaaaaaaaaaaa{number}", **fields)


def _disk(zone: str, **fields: Any) -> dict[str, Any]:
    return resource(GCP, zone, DISK_KIND, f"{COMPUTE}/zones/{zone}/disks/scratch",
                    name="scratch", **fields)  # fmt: skip


def test_of_two_things_of_one_name_only_the_marked_one_is_recorded(
    two: list[places.Place],
) -> None:
    found = _meta(two, "meta-state/storage.yaml", "storages.scratch", "scratch", AWS)
    ours = _volume(1, name="scratch", marks=OURS)
    theirs = _volume(2, "us-west-1", name="scratch")
    unreadable = _volume(3, name="scratch", marks="not readable")
    others = _volume(4, name="scratch", marks={"csis_config": "another-config"})
    _, record_only, findings = records.link(
        [ours, theirs, unreadable, others], found, {"aws:ec2:DescribeVolumes"}, mark=MARK
    )
    ref = "meta-state/storage.yaml storages.scratch"
    assert ours["record_ref"] == f"{ref} (made)"
    for other in (theirs, unreadable, others):
        assert other["record_ref"] == f"{ref} (named)"
    assert (record_only, findings) == ([], [])


def test_a_record_whose_own_thing_is_gone_is_not_met_by_a_namesake(
    two: list[places.Place],
) -> None:
    # by a name only: the namesake, unmarked, does not stand in for it
    found = _meta(two, "meta-state/storage.yaml", "storages.scratch", "scratch", AWS)
    theirs = _volume(2, name="scratch")
    _, record_only, _ = records.link([theirs], found, {"aws:ec2:DescribeVolumes"}, mark=MARK)
    assert [r["identifier"] for r in record_only] == ["scratch"]
    assert theirs["record_ref"].endswith("(named)")
    # by its own identifier and a name: not even a marked namesake stands in for it,
    # for the record says which volume it made
    found = _state(two, ("aws_ebs_volume", {"id": "vol-0aaaaaaaaaaaaaaa1", "name": "scratch"}))
    for marks in ({}, OURS):
        theirs = _volume(2, name="scratch", marks=marks)
        _, record_only, findings = records.link(
            [theirs], found, {"aws:ec2:DescribeVolumes"}, mark=MARK
        )
        assert theirs["record_ref"].endswith("(named)"), marks
        assert [f["reason"] for f in findings] == ["recorded-not-found"], marks
        assert record_only == []


def test_the_last_part_of_a_zonal_identifier_is_a_name(two: list[places.Place]) -> None:
    here, there = _disk("us-east1-b", marks=OURS), _disk("us-west1-a")
    found = _meta(two, "meta-state/storage.yaml", "storages.scratch", "scratch", GCP)
    records.link([here, there], found, set(), mark=MARK)
    assert here["record_ref"].endswith("(made)") and there["record_ref"].endswith("(named)")
    # a self link, and the id without a host, name the one disk whatever its marks
    for value in (f"{COMPUTE}/zones/us-east1-b/disks/scratch",
                  f"projects/{GCP[4:]}/zones/us-east1-b/disks/scratch"):  # fmt: skip
        here, there = _disk("us-east1-b"), _disk("us-west1-a")
        found = _state(two, ("google_compute_disk", {"id": value, "name": "scratch"}))
        records.link([here, there], found, set(), mark=MARK)
        assert here["record_ref"].endswith("(made)"), value
        assert there["record_ref"].endswith("(named)"), value


@pytest.mark.parametrize(
    ("file", "at", "value", "place", "kind", "identifier"),
    [
        ("meta-state/lineage.yaml", "builds[0].build_id", "example-image", GCP,
         "gcp:compute.v1:compute.images.list:items", f"{COMPUTE}/global/images/example-image"),
        ("meta-state/storage-state.yaml", "storages.b.facts.bucket_name", "example-bucket", AWS,
         "aws:s3:ListBuckets:Buckets", "arn:aws:s3:::example-bucket"),
        ("meta-state/storage-state.yaml", "storages.b.facts.bucket_name", "example-bucket", GCP,
         "gcp:storage.v1:storage.buckets.list:items",
         "https://www.googleapis.com/storage/v1/b/example-bucket"),
    ],
    ids=["a global image", "an AWS bucket", "a Google bucket"],
)  # fmt: skip
def test_a_name_that_is_the_only_one_of_its_kind_needs_no_mark(
    two: list[places.Place], file: str, at: str, value: str, place: str, kind: str,
    identifier: str,
) -> None:  # fmt: skip
    thing = resource(place, "global", kind, identifier)
    records.link([thing], _meta(two, file, at, value, place), set(), mark=MARK)
    assert thing["record_ref"].endswith("(made)")


@pytest.mark.parametrize("file", ["meta-state/storage.yaml", "meta-state/storage-state.yaml"])
@pytest.mark.parametrize(
    ("place", "kind", "identifier"),
    [
        (AWS, "aws:s3:ListBuckets:Buckets", "arn:aws:s3:::scratch"),
        (GCP, "gcp:storage.v1:storage.buckets.list:items", "scratch"),
    ],
    ids=["AWS", "Google"],
)
def test_a_storages_key_is_never_a_buckets_identity(
    two: list[places.Place], file: str, place: str, kind: str, identifier: str
) -> None:
    # T152: the key is a name this configuration gives, not the bucket's own: another
    # team's bucket of that name is the operator's to place
    theirs = resource(place, "global", kind, identifier, name="scratch")
    found = _meta(two, file, "storages.scratch", "scratch", place)
    _, record_only, findings = records.link([theirs], found, {kind.rsplit(":", 1)[0]}, mark=MARK)
    assert theirs["record_ref"] == f"{file} storages.scratch (named)"
    assert [r["identifier"] for r in record_only] == ["scratch"] and findings == []
    ours = resource(place, "global", kind, identifier, name="scratch", marks=OURS)
    _, record_only, _ = records.link([ours], found, set(), mark=MARK)
    assert ours["record_ref"] == f"{file} storages.scratch (made)" and record_only == []


# T158: a name is none of AWS's ids because it looks like one: a word, a hyphen and
# eight or more hexadecimal characters, so a date too.


@pytest.mark.parametrize("name", ["data-20261201", "vol-20261201", "i-20261201"])
def test_a_google_name_that_looks_like_an_id_is_a_name(two: list[places.Place], name: str) -> None:
    def disk(zone: str, **fields: Any) -> dict[str, Any]:
        link = f"{COMPUTE}/zones/{zone}/disks/{name}"
        return resource(GCP, zone, DISK_KIND, link, name=name, **fields)

    call = DISK_KIND.rsplit(":", 1)[0]
    listed = {call, "aws:ec2:DescribeVolumes", "aws:ec2:DescribeInstances"}
    by_key = _meta(two, "meta-state/storage.yaml", f"storages.{name}", name, GCP)
    own = f"{COMPUTE}/zones/us-east1-b/disks/{name}"
    by_link = _state(two, ("google_compute_disk", {"self_link": own, "name": name}))
    for found in (by_key, by_link):
        # both disks stand: ours is recorded, the other team's only bears the name
        ours, theirs = disk("us-east1-b", marks=OURS), disk("us-west1-a")
        _, record_only, findings = records.link([ours, theirs], found, listed, mark=MARK)
        assert ours["record_ref"].endswith("(made)")
        assert theirs["record_ref"].endswith("(named)")
        assert (record_only, findings) == ([], [])
        # ours is gone: the other does not stand in for it, and something says so
        theirs = disk("us-west1-a")
        _, record_only, findings = records.link([theirs], found, listed, mark=MARK)
        assert theirs["record_ref"].endswith("(named)")
        if found is by_link:
            assert [(f["reason"], f["listed_by"]) for f in findings] == [
                ("recorded-not-found", call)
            ]
            assert record_only == []
        else:  # a storage's key, which no call lists
            assert [r["identifier"] for r in record_only] == [name] and findings == []


@pytest.mark.parametrize(
    ("file", "at", "name", "kind", "path"),
    [
        ("meta-state/lineage.yaml", "builds[0].build_id", "ami-20261201",
         "gcp:compute.v1:compute.images.list:items", "global/images"),
        ("meta-state/instance-state.yaml", "instances.node.current.instance_id", "i-20261201",
         "gcp:compute.v1:compute.instances.aggregatedList:items", "zones/us-east1-b/instances"),
    ],
    ids=["an image", "an instance"],
)  # fmt: skip
def test_a_recorded_google_name_that_looks_like_an_id_is_looked_for_in_its_own_cloud(
    two: list[places.Place], file: str, at: str, name: str, kind: str, path: str
) -> None:
    found = _meta(two, file, at, name, GCP)
    call = kind.rsplit(":", 1)[0]
    every = {call, "aws:ec2:DescribeImages", "aws:ec2:DescribeInstances"}
    thing = resource(GCP, "global", kind, f"{COMPUTE}/{path}/{name}", name=name, marks=OURS)
    _, record_only, findings = records.link([thing], found, every, mark=MARK)
    assert thing["record_ref"].endswith("(made)")
    assert (record_only, findings) == ([], [])
    _, record_only, findings = records.link([], found, every, mark=MARK)
    assert [(f["value"], f["listed_by"], f["place"]) for f in findings] == [(name, call, GCP)]
    assert record_only == []


def test_a_declared_google_name_that_looks_like_an_id_names_its_network(
    two: list[places.Place],
) -> None:
    kind = "gcp:compute.v1:compute.networks.list:items"
    network = resource(GCP, "global", kind, f"{COMPUTE}/global/networks/vpc-20261201",
                       name="vpc-20261201")  # fmt: skip
    calls = records.declared_calls("cfg/runtime-builders.yml", "x[0].networking.network")
    assert records.names("vpc-20261201", GCP, calls, network)
    assert not records.names("vpc-20261201", AWS, calls, network)


def test_a_storages_key_that_looks_like_an_id_is_still_a_name(two: list[places.Place]) -> None:
    # in AWS too: the key is a name this configuration gives (T152)
    key = "vol-20261201"
    found = _meta(two, "meta-state/storage.yaml", f"storages.{key}", key, AWS)
    listed = {"aws:ec2:DescribeVolumes", "aws:s3:ListBuckets"}
    bucket = resource(AWS, "global", "aws:s3:ListBuckets:Buckets", f"arn:aws:s3:::{key}",
                      name=key, marks=OURS)  # fmt: skip
    for ours in (_volume(1, name=key, marks=OURS), bucket):
        theirs = _volume(2, name=key)
        _, record_only, findings = records.link([ours, theirs], found, listed, mark=MARK)
        assert ours["record_ref"].endswith("(made)")
        assert theirs["record_ref"].endswith("(named)")
        assert (record_only, findings) == ([], [])
    _, record_only, findings = records.link([], found, listed, mark=MARK)
    assert [r["identifier"] for r in record_only] == [key] and findings == []


# T158, its second half: "never for a kind that has names alone (a role)". Where the
# field names such kinds, the value is a name in AWS too, whatever it looks like.

ROLE_KIND = "aws:iam:ListRoles:Roles"
INSTANCE_KIND = "aws:ec2:DescribeInstances:Instances"


def test_a_roles_name_that_looks_like_an_id_names_the_role(two: list[places.Place]) -> None:
    name = "i-20261201"
    arn = f"arn:aws:iam::{AWS[4:]}:role/{name}"
    found = _state(two, ("aws_iam_role", {"arn": arn, "id": name, "name": name}))
    role = resource(AWS, "global", ROLE_KIND, arn, name=name)
    instance = resource(AWS, "us-east-2", INSTANCE_KIND, name)
    listed = {"aws:iam:ListRoles", "aws:ec2:DescribeInstances"}
    _, record_only, findings = records.link([role, instance], found, listed, mark=MARK)
    assert role["record_ref"].endswith("(made)")
    assert instance.get("record_ref") is None  # it bears the role's name, and no more
    assert (record_only, findings) == ([], [])
    # declared by bootstrap.yaml: the role, never the instance
    calls = records.declared_calls("bootstrap.yaml", "sections.aws.read_role_name")
    assert records.names(name, AWS, calls, role)
    assert not records.names(name, AWS, calls, instance)


def test_a_buckets_name_that_looks_like_an_id_is_looked_for_as_a_bucket(
    two: list[places.Place],
) -> None:
    name = "vol-20261201"
    found = _meta(two, "meta-state/storage-state.yaml", "storages.x.bucket_name", name, AWS)
    listed = {"aws:s3:ListBuckets", "aws:ec2:DescribeVolumes"}
    bucket = resource(AWS, "global", "aws:s3:ListBuckets:Buckets", f"arn:aws:s3:::{name}",
                      name=name)  # fmt: skip
    _, record_only, findings = records.link([bucket], found, listed, mark=MARK)
    assert bucket["record_ref"].endswith("(made)")
    assert (record_only, findings) == ([], [])
    # gone: it is the bucket that is not found, by the call that lists buckets
    _, record_only, findings = records.link([], found, listed, mark=MARK)
    assert [(f["value"], f["reason"], f["listed_by"]) for f in findings] == [
        (name, "recorded-not-found", "aws:s3:ListBuckets")
    ]
    assert record_only == []


def test_an_id_still_names_its_own_kind_where_the_field_allows_it_or_says_nothing(
    two: list[places.Place],
) -> None:
    volume = _volume(1)
    value = volume["identifier"]
    assert records.names(value, AWS, (), volume)  # a field with no line of its own
    assert records.names(value, AWS, ("aws:ec2:DescribeVolumes", "aws:s3:ListBuckets"), volume)
    assert not records.names(value, AWS, ("aws:s3:ListBuckets",), volume)


GROUP_ARN = f"arn:aws:ec2:us-east-2:{AWS[4:]}:security-group/sg-0123456789abcdef0"
GROUP_KIND = "aws:ec2:DescribeSecurityGroups:SecurityGroups"
INSTANCE_ARN = f"arn:aws:ec2:us-east-2:{AWS[4:]}:instance/i-0123456789abcdef0"


@pytest.mark.parametrize(
    ("written", "place", "region", "kind", "identifier", "same"),
    [
        # T153: an id AWS gives once, beside the ARN the take holds, and the other way
        ("sg-0123456789abcdef0", AWS, "us-east-2", GROUP_KIND, GROUP_ARN, True),
        (GROUP_ARN, AWS, "us-east-2", GROUP_KIND, GROUP_ARN, True),
        (INSTANCE_ARN, AWS, "us-east-2", "aws:ec2:DescribeInstances:Instances",
         "i-0123456789abcdef0", True),
        ("example-bucket", AWS, "global", "aws:s3:ListBuckets:Buckets",
         "arn:aws:s3:::example-bucket", True),
        ("arn:aws:s3:::example-bucket", AWS, "global", "aws:s3:ListBuckets:Buckets",
         "example-bucket", True),
        (f"arn:aws:sns:us-east-2:{AWS[4:]}:example-bucket", AWS, "global",
         "aws:s3:ListBuckets:Buckets", "example-bucket", False),
        ("arn:aws:s3:::example-bucket", AWS, "global", "aws:iam:ListRoles:Roles",
         "example-bucket", False),
        ("reader@example.invalid", GCP, "global",
         "gcp:iam.v1:iam.projects.serviceAccounts.list:accounts",
         f"projects/{GCP[4:]}/serviceAccounts/reader@example.invalid", True),
        (f"projects/{GCP[4:]}/global/images/example", GCP, "global",
         "gcp:compute.v1:compute.images.list:items", f"{COMPUTE}/global/images/example", True),
        ("arn:aws:ec2:us-east-2::image/ami-0123456789abcdef0", AWS, "us-east-2",
         "aws:ec2:DescribeImages:Images", "ami-0123456789abcdef0", True),
        # another region's or account's ARN is another thing's
        (INSTANCE_ARN.replace("us-east-2", "us-west-1"), AWS, "us-east-2",
         "aws:ec2:DescribeInstances:Instances", "i-0123456789abcdef0", False),
        (INSTANCE_ARN.replace(AWS[4:], "0" * 12), AWS, "us-east-2",
         "aws:ec2:DescribeInstances:Instances", "i-0123456789abcdef0", False),
        # a bare name is no identifier: it goes with its kind (FR-014)
        ("example", AWS, "global", "aws:iam:ListRoles:Roles",
         f"arn:aws:iam::{AWS[4:]}:role/example", False),
        ("example", GCP, "global", "gcp:compute.v1:compute.images.list:items",
         f"{COMPUTE}/global/images/example", False),
        # T158: nor is one that looks like an id, whatever the kind and the cloud
        ("app-20261201", AWS, "global", "aws:iam:ListRoles:Roles",
         f"arn:aws:iam::{AWS[4:]}:role/app-20261201", False),
        ("app-20261201", GCP, "global", "gcp:compute.v1:compute.images.list:items",
         f"{COMPUTE}/global/images/app-20261201", False),
        ("app-20261201", GCP, "us-east1-b", "gcp:compute.v1:compute.disks.aggregatedList:disks",
         f"{COMPUTE}/zones/us-east1-b/disks/app-20261201", False),
        ("i-0123456789abcdef0", AWS, "us-east-2", "aws:logs:DescribeLogGroups:logGroups",
         f"arn:aws:logs:us-east-2:{AWS[4:]}:log-group:i-0123456789abcdef0", False),
        ("deploy-20261201", AWS, "us-east-2", "aws:ec2:DescribeKeyPairs:KeyPairs",
         f"arn:aws:ec2:us-east-2:{AWS[4:]}:key-pair/deploy-20261201", False),
        # and the ARN of a thing named after an id is not the id's
        (f"arn:aws:logs:us-east-2:{AWS[4:]}:log-group:i-0123456789abcdef0", AWS, "us-east-2",
         "aws:ec2:DescribeInstances:Instances", "i-0123456789abcdef0", False),
        (f"arn:aws:ec2:us-east-2:{AWS[4:]}:key-pair/i-0123456789abcdef0", AWS, "us-east-2",
         "aws:ec2:DescribeInstances:Instances", "i-0123456789abcdef0", False),
        # the ids of EC2 and EFS, whichever of the two the take holds
        ("fsap-0123456789abcdef0", AWS, "us-east-2", "aws:efs:DescribeAccessPoints:AccessPoints",
         f"arn:aws:elasticfilesystem:us-east-2:{AWS[4:]}:access-point/fsap-0123456789abcdef0",
         True),
        (f"arn:aws:elasticfilesystem:us-east-2:{AWS[4:]}:file-system/fs-0123456789abcdef0", AWS,
         "us-east-2", "aws:efs:DescribeFileSystems:FileSystems", "fs-0123456789abcdef0", True),
        ("tgw-attach-0123456789abcdef0", AWS, "us-east-2",
         "aws:ec2:DescribeTransitGatewayAttachments:TransitGatewayAttachments",
         f"arn:aws:ec2:us-east-2:{AWS[4:]}:transit-gateway-attachment/"
         "tgw-attach-0123456789abcdef0", True),
    ],
)  # fmt: skip
def test_the_forms_an_identifier_is_written_in(
    written: str, place: str, region: str, kind: str, identifier: str, same: bool
) -> None:
    thing = resource(place, region, kind, identifier, name="example")
    assert records.is_written_as(written, thing) is same


def test_a_path_names_only_a_resource_of_a_kind_its_field_names(
    two: list[places.Place],
) -> None:
    # two of Google's services name an instance in a location by the same path
    path = f"projects/{GCP[4:]}/locations/us-east1/instances/share"
    ours = resource(
        GCP, "us-east1", "gcp:file.v1:file.projects.locations.instances.list:instances", path
    )
    cache = resource(
        GCP, "us-east1", "gcp:redis.v1:redis.projects.locations.instances.list:instances", path
    )
    records.link([ours, cache], _state(two, ("google_filestore_instance", {"id": path})), set(),
                 mark=MARK)  # fmt: skip
    assert ours["record_ref"].endswith("(made)")
    assert cache["record_ref"] is None


# T140: a recorded resource of a kind a call lists, that the call did not find, asks,
# whatever the type and whichever of its values comes first (FR-004, SC-003).

_POOL = "workloadIdentityPools/example-pool"
LISTED_TYPES = [
    ("aws_ebs_volume", {"arn": "arn:aws:ec2:us-east-2:000000000000:volume/vol-0aaaaaaaaaaaaaaa1",
                        "id": "vol-0aaaaaaaaaaaaaaa1"}, "aws:ec2:DescribeVolumes"),
    ("aws_instance", {"arn": "arn:aws:ec2:us-east-2:000000000000:instance/i-0aaaaaaaaaaaaaaa1",
                      "id": "i-0aaaaaaaaaaaaaaa1"}, "aws:ec2:DescribeInstances"),
    ("aws_security_group",
     {"arn": "arn:aws:ec2:us-east-2:000000000000:security-group/sg-0aaaaaaaaaaaaaaa1",
      "id": "sg-0aaaaaaaaaaaaaaa1", "name": "example-group"}, "aws:ec2:DescribeSecurityGroups"),
    ("aws_efs_file_system",
     {"arn": "arn:aws:elasticfilesystem:us-east-2:000000000000:file-system/fs-0aaaaaaaaaaaaaaa1",
      "id": "fs-0aaaaaaaaaaaaaaa1"}, "aws:efs:DescribeFileSystems"),
    ("aws_efs_access_point",
     {"arn": "arn:aws:elasticfilesystem:us-east-2:000000000000:access-point/"
             "fsap-0aaaaaaaaaaaaaaa1",
      "id": "fsap-0aaaaaaaaaaaaaaa1"}, "aws:efs:DescribeAccessPoints"),
    ("google_compute_firewall",
     {"self_link": f"{COMPUTE}/global/firewalls/example-rule",
      "id": f"projects/{GCP[4:]}/global/firewalls/example-rule", "name": "example-rule"},
     "gcp:compute.v1:compute.firewalls.list"),
    ("google_filestore_instance",
     {"id": f"projects/{GCP[4:]}/locations/us-east1/instances/share", "name": "share"},
     "gcp:file.v1:file.projects.locations.instances.list"),
    ("google_service_account",
     {"id": f"projects/{GCP[4:]}/serviceAccounts/ci@{GCP[4:]}.iam.example.invalid"},
     "gcp:iam.v1:iam.projects.serviceAccounts.list"),
    ("google_storage_bucket",
     {"self_link": "https://www.googleapis.com/storage/v1/b/example-bucket",
      "id": "example-bucket", "name": "example-bucket"}, "gcp:storage.v1:storage.buckets.list"),
    ("google_iam_workload_identity_pool",
     {"id": f"projects/{GCP[4:]}/locations/global/{_POOL}"},
     "gcp:iam.v1:iam.projects.locations.workloadIdentityPools.list"),
]  # fmt: skip


@pytest.mark.parametrize(
    ("tf_type", "values", "call"), LISTED_TYPES, ids=[t for t, _, _ in LISTED_TYPES]
)
def test_a_recorded_resource_its_call_did_not_find_is_not_found(
    two: list[places.Place], tf_type: str, values: dict[str, str], call: str
) -> None:
    found = _state(two, (tf_type, values))
    _, record_only, findings = records.link([], found, {call}, mark=MARK)
    assert record_only == []
    (finding,) = findings
    assert (finding["reason"], finding["listed_by"]) == ("recorded-not-found", call)
    assert finding["place"] == (GCP if tf_type.startswith("google_") else AWS)
    assert finding["value"] == next(
        values[n] for n in ("arn", "self_link", "id", "name") if n in values
    )
    # a call that did not answer found nothing out: the record enters as a record only
    _, record_only, findings = records.link([], found, set(), mark=MARK)
    assert findings == [] and len(record_only) == 1
    # the same resource, listed, is recorded and nothing asks
    identifier = values.get("self_link") or values["id"]
    region = "global" if "/global/" in identifier else "us-east-2"
    thing = resource(finding["place"], region, f"{call}:items", identifier)
    _, record_only, findings = records.link([thing], found, {call}, mark=MARK)
    assert (record_only, findings) == ([], [])
    assert thing["record_ref"].endswith("(made)")


def test_a_google_pool_listed_by_the_projects_number_is_the_recorded_one(
    two: list[places.Place],
) -> None:
    call = "gcp:iam.v1:iam.projects.locations.workloadIdentityPools.list"
    pool = resource(GCP, "global", f"{call}:items", f"projects/1234/locations/global/{_POOL}")
    found = _state(
        two,
        ("google_iam_workload_identity_pool",
         {"id": f"projects/{GCP[4:]}/locations/global/{_POOL}"}),
    )  # fmt: skip
    _, record_only, findings = records.link([pool], found, {call}, mark=MARK)
    assert (record_only, findings) == ([], [])
    assert pool["record_ref"].endswith("(made)")


@pytest.mark.parametrize(
    ("file", "at", "value", "call"),
    [
        ("meta-state/lineage.yaml", "builds[0].build_id", "example-image",
         "gcp:compute.v1:compute.images.list"),
        ("meta-state/instance-state.yaml", "instances.node.current.instance_id",
         "1234567890123456789", "gcp:compute.v1:compute.instances.aggregatedList"),
        ("meta-state/storage-state.yaml", "storages.b.facts.bucket_name", "example-bucket",
         "gcp:storage.v1:storage.buckets.list"),
    ],
    ids=["a Google image", "a Google instance's number", "a bucket"],
)  # fmt: skip
def test_a_recorded_name_its_fields_call_did_not_find_is_not_found(
    two: list[places.Place], file: str, at: str, value: str, call: str
) -> None:
    found = _meta(two, file, at, value, GCP)
    _, record_only, findings = records.link([], found, {call}, mark=MARK)
    assert record_only == []
    assert [(f["value"], f["reason"], f["listed_by"]) for f in findings] == [
        (value, "recorded-not-found", call)
    ]
    # the other cloud's call of the same field finds nothing out about this one
    aws = {"aws:ec2:DescribeImages", "aws:ec2:DescribeInstances", "aws:s3:ListBuckets"}
    _, record_only, findings = records.link([], found, aws, mark=MARK)
    assert findings == [] and len(record_only) == 1


@pytest.mark.parametrize(
    ("tf_type", "values"),
    [
        ("aws_iam_role_policy", {"id": "example-role:example-policy", "name": "example-policy"}),
        ("aws_efs_mount_target", {"id": "fsmt-0aaaaaaaaaaaaaaa1"}),
        ("aws_security_group_rule", {"id": "sgrule-1234567890"}),
        ("aws_s3_bucket_versioning", {"id": "example-bucket", "bucket": "example-bucket"}),
        ("google_storage_bucket_iam_member", {"id": "b/example-bucket/roles/x/y"}),
        ("google_project_iam_member", {"id": "example-project/roles/viewer/someone"}),
    ],
)
def test_what_no_call_lists_stays_a_record_only(
    two: list[places.Place], tf_type: str, values: dict[str, str]
) -> None:
    every = {call for _, _, call in LISTED_TYPES} | {"aws:s3:ListBuckets", "aws:iam:ListRoles"}
    _, record_only, findings = records.link([], _state(two, (tf_type, values)), every, mark=MARK)
    assert findings == []
    assert [r["kind"] for r in record_only] == [f"record:{tf_type}"]


def test_a_storages_name_stays_a_record_only(two: list[places.Place]) -> None:
    for file in ("meta-state/storage.yaml", "meta-state/storage-state.yaml"):
        found = _meta(two, file, "storages.scratch", "scratch", AWS)
        every = {"aws:ec2:DescribeVolumes", "aws:efs:DescribeFileSystems", "aws:s3:ListBuckets"}
        _, record_only, findings = records.link([], found, every, mark=MARK)
        assert findings == [] and len(record_only) == 1


# T159: disposing of one build moves every later one up the list; none of them changed.


def _lineage(two: list[places.Place], *builds: str) -> records.Records:
    """A lineage of the given builds, in order, as ``read_meta_state`` gives it."""
    lines = [
        {"file": "meta-state/lineage.yaml", "at": f"builds[{n}].build_id", "value": value,
         "sense": "made", "place": AWS, "stands": True}
        for n, value in enumerate(builds)
    ]  # fmt: skip
    return records.Records(meta_state=lines, state_files=[], resources=[], unread=[], places=two)


def test_disposing_of_a_build_changes_none_of_the_later_ones(two: list[places.Place]) -> None:
    kind = "aws:ec2:DescribeImages:Images"
    ids = [f"ami-0aaaaaaaaaaaaaaa{n}" for n in range(4)]

    def taken(*builds: str) -> list[dict[str, Any]]:
        images = [resource(AWS, "us-east-2", kind, i) for i in builds]
        records.link(images, _lineage(two, *builds), {kind.rsplit(":", 1)[0]}, mark=MARK)
        return images

    older, newer = taken(*ids), taken(ids[0], ids[2], ids[3])
    added, removed, changed, moved = compare.compare_resources(newer, older)
    assert (added, changed, moved) == ([], [], [])
    assert removed == [older[1]["key"]]
    # the position itself is kept, as it is today: one record is told from another by it
    assert [r["record_ref"] for r in newer] == [
        f"meta-state/lineage.yaml builds[{n}].build_id (made)" for n in range(3)
    ]


# The review of T158 (2026-12-17) planted faults that no test above caught; these catch them.


def test_an_id_names_no_other_kind_its_field_names() -> None:
    # reading AG (T158): a value of an id's form names only that id's kind, also where its
    # field names other kinds as well
    volume = _volume(1)
    value = volume["identifier"]
    bucket = resource(AWS, "global", "aws:s3:ListBuckets:Buckets", f"arn:aws:s3:::{value}",
                      name=value)  # fmt: skip
    calls = ("aws:ec2:DescribeVolumes", "aws:s3:ListBuckets")
    assert records.names(value, AWS, calls, volume)
    assert not records.names(value, AWS, calls, bucket)


def test_a_marked_namesake_is_no_record_when_the_record_holds_a_link(
    two: list[places.Place],
) -> None:
    # research R6: a record that holds an identifier of its own (here a self link) names
    # only that resource; a marked one of the same name elsewhere is "named", not "made"
    kind = "gcp:compute.v1:compute.subnetworks.aggregatedList:items"
    call = kind.rsplit(":", 1)[0]
    own = f"{COMPUTE}/regions/us-east1/subnetworks/sub-a"
    found = _state(two, ("google_compute_subnetwork", {"self_link": own, "name": "sub-a"}))
    theirs = resource(GCP, "us-west1", kind, f"{COMPUTE}/regions/us-west1/subnetworks/sub-a",
                      name="sub-a", marks=OURS)  # fmt: skip
    _, record_only, findings = records.link([theirs], found, {call}, mark=MARK)
    assert theirs["record_ref"].endswith("(named)")
    assert [f["listed_by"] for f in findings] == [call] and record_only == []


AN_INSTANCE = "i-0123456789abcdef0"


@pytest.mark.parametrize(
    ("written", "place", "region", "kind", "identifier"),
    [
        # the EC2 ARNs that end in a name, not an id: a group, a placement group, a role
        (AN_INSTANCE, AWS, "us-east-2", "aws:ec2:DescribeX:X",
         f"arn:aws:ec2:us-east-2:{AWS[4:]}:group/{AN_INSTANCE}"),
        (AN_INSTANCE, AWS, "us-east-2", "aws:ec2:DescribePlacementGroups:PlacementGroups",
         f"arn:aws:ec2:us-east-2:{AWS[4:]}:placement-group/{AN_INSTANCE}"),
        (AN_INSTANCE, AWS, "us-east-2", "aws:ec2:DescribeX:X",
         f"arn:aws:ec2:us-east-2:{AWS[4:]}:role/{AN_INSTANCE}"),
        # an EC2 ARN is not another service's thing that bears its last part
        (f"arn:aws:ec2:us-east-2:{AWS[4:]}:instance/example", AWS, "us-east-2",
         "aws:elb:DescribeLoadBalancers:LoadBalancerDescriptions", "example"),
        # another bucket's name, another service account's address
        ("other-bucket", AWS, "global", "aws:s3:ListBuckets:Buckets",
         "arn:aws:s3:::example-bucket"),
        ("other@example.invalid", GCP, "global",
         "gcp:iam.v1:iam.projects.serviceAccounts.list:accounts",
         f"projects/{GCP[4:]}/serviceAccounts/reader@example.invalid"),
    ],
)  # fmt: skip
def test_more_forms_an_identifier_is_not_written_in(
    written: str, place: str, region: str, kind: str, identifier: str
) -> None:
    thing = resource(place, region, kind, identifier, name="example")
    assert not records.is_written_as(written, thing)
