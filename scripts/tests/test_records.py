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
- ``records.link(resources, found, listed_calls)``: sets each resource's
  ``record_ref``; gives ``(resources, record_only, findings)``.
"""

from __future__ import annotations

import builtins
import json
from typing import Any

import pytest

from account_inventory import places, records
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
        [instance, volume, vpc, *found.resources], found, listed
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
        [role, disk, volume, machine, *found.resources], found, listed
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
    # and a volume of the storage's own kind and place, named like it, is joined
    named = resource(
        AWS, "us-east-2", "aws:ec2:DescribeVolumes:Volumes", "vol-0aaaaaaaaaaaaaaa0",
        name="example-volume",
    )  # fmt: skip
    linked, _, _ = records.link([named], found, listed)
    assert linked[0]["record_ref"].startswith("meta-state/storage")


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
