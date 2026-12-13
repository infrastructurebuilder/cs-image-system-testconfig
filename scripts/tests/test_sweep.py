"""The sweep (specification 002, task T029).

Data model "Region", "Listing-call outcome", "Resource"; research R4, R5, R12; FR-002,
FR-003, FR-004, FR-018; SC-001; readings B, I, J and K. The clock is injected: no case
sleeps but the one that measures how many calls are in flight.

What these cases ask of ``account_inventory.sweep`` (T047):

- ``Sweep(cloud=, sender=, probe=, allowed=, workers=, session_wait=, clock=, sleep=,
  stderr=, project_number=)``; ``run(tasks, regions)`` gives a ``Swept`` (``calls``,
  ``listings``, ``settings``, ``session_pauses``, ``limits``, ``stopped``).
- ``aws_tasks(entries, regions)``, ``gcp_tasks(entries, regions, zones)``,
  ``gcp_disabled_first(sweep, tasks, enabled)``.
- ``assemble(resources, tag_answers, billing=, parents=)``.
"""

from __future__ import annotations

import datetime
import io
import threading
import time
from collections import Counter
from typing import Any

import pytest

from account_inventory import outcomes, sweep
from account_inventory.places import CloudError
from account_inventory.sender_aws import Listing
from tests.conftest import ACCOUNT_ID, PLACES, resource

AWS, GCP = PLACES


def entry(
    call: str, *, scope: str = "regional", send: str = "yes", kind: str = "resources"
) -> dict[str, Any]:
    return {"id": call, "scope": scope, "send": send, "answer_kind": kind, "items_at": "Items"}


VOLUMES = entry("aws:ec2:DescribeVolumes")
ROLES = entry("aws:iam:ListRoles", scope="global")
BUCKETS = entry("aws:s3:ListBuckets", scope="global", send="would-bill")
HSM = entry("aws:cloudhsm:DescribeHsm", send="not-proven")
TOKEN = entry("aws:ecr:GetAuthorizationToken", send="excluded")
REGIONS = {
    "us-east-2": {
        "name": "us-east-2",
        "status": "on",
        "status_source": "account:ListRegions ENABLED_BY_DEFAULT",
    },
    "xx-future-1": {
        "name": "xx-future-1",
        "status": "on",
        "status_source": "account:ListRegions ENABLED",
    },
    "af-south-1": {
        "name": "af-south-1",
        "status": "off",
        "status_source": "account:ListRegions DISABLED",
    },
    "ap-east-1": {
        "name": "ap-east-1",
        "status": "changing",
        "status_source": "account:ListRegions ENABLING",
    },
    "global": {"name": "global", "status": "on", "status_source": "no region"},
}


def ok(call: str, region: str, items: int = 0) -> Listing:
    return Listing(
        call=call, region=region, answer_kind="resources", pages=1, attempts=1, items=[{}] * items
    )


def refused(call: str, region: str, code: str, status: int | None = 400) -> Listing:
    error = CloudError(code, status)
    answer = (
        {"type": "error", "code": code, "http_status": status}
        if status
        else {"type": "exception", "name": code}
    )
    return Listing(
        call=call,
        region=region,
        answer_kind="resources",
        attempts=1,
        error=error,
        cloud_answer=answer,
    )


class FakeSender:
    """Answers each (call, region) from a script of listings, the last repeated."""

    def __init__(
        self, script: dict[tuple[str, str], list[Listing]] | None = None, delay: float = 0.0
    ) -> None:
        self.script = script or {}
        self.delay = delay
        self.made: list[tuple[str, str | None]] = []
        self._lock = threading.Lock()
        self.in_flight: Counter[tuple[str, str | None]] = Counter()
        self.most_per_key = 0
        self.most = 0

    def list_call(self, e: dict[str, Any], region: str | None) -> Listing:
        key = (str(e["id"]).split(":")[1], region)
        with self._lock:
            self.made.append((str(e["id"]), region))
            self.in_flight[key] += 1
            self.most_per_key = max(self.most_per_key, self.in_flight[key])
            self.most = max(self.most, sum(self.in_flight.values()))
        if self.delay:
            time.sleep(self.delay)
        with self._lock:
            self.in_flight[key] -= 1
        queue = self.script.get((str(e["id"]), str(region)))
        if not queue:
            return ok(str(e["id"]), str(region))
        return queue.pop(0) if len(queue) > 1 else queue[0]


class Clock:
    def __init__(self) -> None:
        self.now = datetime.datetime(2026, 12, 12, tzinfo=datetime.UTC)
        self.slept: list[float] = []

    def __call__(self) -> datetime.datetime:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.now += datetime.timedelta(seconds=seconds)


def make(
    sender: FakeSender, *, probe: Any = lambda: True, cloud: str = "aws", **kwargs: Any
) -> tuple[sweep.Sweep, Clock, io.StringIO]:
    clock = Clock()
    err = io.StringIO()
    s = sweep.Sweep(
        cloud=cloud,
        sender=sender,
        probe=probe,
        clock=clock,
        sleep=clock.sleep,
        stderr=err,
        **kwargs,
    )
    return s, clock, err


def by_pair(result: sweep.Swept) -> dict[tuple[str, str], outcomes.CallOutcome]:
    pairs: dict[tuple[str, str], outcomes.CallOutcome] = {}
    for line in result.calls:
        assert (line.call, line.region) not in pairs, "two outcomes for one pair"
        pairs[(line.call, line.region)] = line
    return pairs


@pytest.mark.parametrize(
    ("listed", "described", "status"),
    [
        ("ENABLED_BY_DEFAULT", "opt-in-not-required", "on"),
        ("ENABLED", "opted-in", "on"),
        ("DISABLED", "not-opted-in", "off"),
        ("ENABLING", "not-opted-in", "changing"),
        ("DISABLING", "opted-in", "changing"),
        ("DISABLED", "opted-in", "changing"),  # reading K: they disagree (T094)
        ("ENABLED", "not-opted-in", "changing"),
    ],
)
def test_a_regions_status(listed: str, described: str, status: str) -> None:
    assert outcomes.region_status(listed, described) == status


def test_each_pair_has_exactly_one_final_outcome_by_region_status() -> None:
    sender = FakeSender()
    s, _, _ = make(sender, allowed=set())
    tasks = sweep.aws_tasks([VOLUMES, ROLES, BUCKETS, HSM, TOKEN], REGIONS)
    result = s.run(tasks, REGIONS)
    pairs = by_pair(result)
    assert pairs[("aws:ec2:DescribeVolumes", "us-east-2")].outcome == "answered"
    # a region the pinned botocore does not know is swept all the same
    assert pairs[("aws:ec2:DescribeVolumes", "xx-future-1")].outcome == "answered"
    off = pairs[("aws:ec2:DescribeVolumes", "af-south-1")]
    assert (off.outcome, off.reason) == ("answered-empty", "region-not-switched-on")
    changing = pairs[("aws:ec2:DescribeVolumes", "ap-east-1")]
    assert (changing.outcome, changing.reason) == ("unread", "region-changing")
    # what belongs to no region is read once
    assert [r for c, r in sender.made if c == "aws:iam:ListRoles"] == ["global"]
    assert pairs[("aws:s3:ListBuckets", "global")].outcome == "would-bill"
    assert pairs[("aws:cloudhsm:DescribeHsm", "us-east-2")].reason == "not-proven-read-only"
    assert not any(c == "aws:ecr:GetAuthorizationToken" for c, _ in pairs)  # excluded: no outcome
    # nothing is sent to a region that is off or changing
    assert not any(r in ("af-south-1", "ap-east-1") for _, r in sender.made)
    assert any("af-south-1" in limit for limit in result.limits)
    for line in result.calls:
        assert line.outcome in outcomes.FINAL
        assert line.outcome == "answered" or line.reason


def test_a_would_bill_call_allowed_is_sent() -> None:
    sender = FakeSender()
    s, _, _ = make(sender, allowed={"aws:s3:ListBuckets"})
    result = s.run(sweep.aws_tasks([BUCKETS], REGIONS), REGIONS)
    assert by_pair(result)[("aws:s3:ListBuckets", "global")].outcome == "answered"


def test_an_expired_session_is_waited_for_and_the_call_sent_again() -> None:
    sender = FakeSender(
        {
            ("aws:ec2:DescribeVolumes", "us-east-2"): [
                refused("aws:ec2:DescribeVolumes", "us-east-2", "ExpiredTokenException"),
                ok("aws:ec2:DescribeVolumes", "us-east-2", 1),
            ]
        }
    )
    answers = iter([False, False, True])
    s, clock, err = make(sender, probe=lambda: next(answers))
    result = s.run([sweep.Task(VOLUMES, "us-east-2")], REGIONS)
    line = by_pair(result)[("aws:ec2:DescribeVolumes", "us-east-2")]
    assert (line.outcome, line.retried_after_expiry) == ("answered", 1)
    assert clock.slept == [60, 60, 60]  # the probe once a minute
    assert "waiting for a session: aws, 01 of 30 minutes" in err.getvalue()
    assert "waiting for a session: aws, 03 of 30 minutes" in err.getvalue()
    (pause,) = result.session_pauses
    assert (pause["cloud"], pause["minutes"]) == ("aws", 3)
    assert result.stopped is None


def test_when_the_wait_runs_out_the_take_stops_session_lost() -> None:
    sender = FakeSender(
        {
            ("aws:ec2:DescribeVolumes", "us-east-2"): [
                refused("aws:ec2:DescribeVolumes", "us-east-2", "ExpiredToken")
            ]
        }
    )
    s, clock, err = make(sender, probe=lambda: False, session_wait=5)
    result = s.run([sweep.Task(VOLUMES, "us-east-2")], REGIONS)
    assert result.stopped == "session lost"
    assert len(clock.slept) == 5
    assert "05 of 05 minutes" in err.getvalue()
    # the held call never becomes unread because of the expiry
    assert not any(c.outcome == "unread" for c in result.calls)


def test_a_credentials_refusal_is_tried_once_more_when_the_probe_answers() -> None:
    sender = FakeSender(
        {
            ("aws:ec2:DescribeVolumes", "us-east-2"): [
                refused("aws:ec2:DescribeVolumes", "us-east-2", "AuthFailure", 401)
            ]
        }
    )
    s, _, _ = make(sender, probe=lambda: True)
    result = s.run([sweep.Task(VOLUMES, "us-east-2")], REGIONS)
    line = by_pair(result)[("aws:ec2:DescribeVolumes", "us-east-2")]
    assert (line.outcome, line.reason) == ("unread", "credentials-refused-here")
    assert len(sender.made) == 2


def test_a_throttled_call_is_put_back_once_and_tried_alone() -> None:
    throttled = refused("aws:ec2:DescribeVolumes", "us-east-2", "ThrottlingException")
    throttled.retries_spent = True
    sender = FakeSender({("aws:ec2:DescribeVolumes", "us-east-2"): [throttled]})
    s, _, _ = make(sender)
    result = s.run([sweep.Task(VOLUMES, "us-east-2")], REGIONS)
    line = by_pair(result)[("aws:ec2:DescribeVolumes", "us-east-2")]
    assert (line.outcome, line.reason) == ("unread", "throttled")
    assert len(sender.made) == 2
    later = FakeSender(
        {
            ("aws:ec2:DescribeVolumes", "us-east-2"): [
                throttled,
                ok("aws:ec2:DescribeVolumes", "us-east-2"),
            ]
        }
    )
    s, _, _ = make(later)
    assert (
        by_pair(s.run([sweep.Task(VOLUMES, "us-east-2")], REGIONS))[
            ("aws:ec2:DescribeVolumes", "us-east-2")
        ].outcome
        == "answered"
    )


def test_truncated_and_oversized_are_unread_and_cloud_said_is_no_data() -> None:
    cut = ok("aws:ec2:DescribeVolumes", "us-east-2")
    cut.truncated = True
    big = ok("aws:iam:ListRoles", "global")
    big.oversized = True
    sender = FakeSender(
        {("aws:ec2:DescribeVolumes", "us-east-2"): [cut], ("aws:iam:ListRoles", "global"): [big]}
    )
    s, _, _ = make(sender)
    result = s.run([sweep.Task(VOLUMES, "us-east-2"), sweep.Task(ROLES, "global")], REGIONS)
    pairs = by_pair(result)
    assert pairs[("aws:ec2:DescribeVolumes", "us-east-2")].reason == "truncated"
    assert pairs[("aws:iam:ListRoles", "global")].reason == "oversized"


def test_never_more_than_one_call_for_one_service_in_one_region() -> None:
    entries = [entry(f"aws:ec2:Describe{n}") for n in range(6)] + [
        entry(f"aws:rds:Describe{n}") for n in range(6)
    ]
    sender = FakeSender(delay=0.01)
    s, _, _ = make(sender, workers=4)
    regions = {"us-east-2": REGIONS["us-east-2"], "xx-future-1": REGIONS["xx-future-1"]}
    s.run(sweep.aws_tasks(entries, regions), regions)
    assert sender.most_per_key == 1
    assert sender.most <= 4


def test_the_sweep_tells_its_progress_as_each_call_ends() -> None:
    # T096: (done, of) for each call to be sent; the last is (of, of)
    told: list[tuple[int, int]] = []
    s, _, _ = make(FakeSender(), progress=lambda done, of: told.append((done, of)))
    entries = [entry(f"aws:ec2:Describe{n}") for n in range(3)] + [HSM, TOKEN]
    s.run(sweep.aws_tasks(entries, {"us-east-2": REGIONS["us-east-2"]}), REGIONS)
    assert [d for d, _ in told] == [1, 2, 3] and {of for _, of in told} == {3}


class InterruptingSender(FakeSender):
    """Ctrl-C arrives while one call is being made."""

    def __init__(self, on: str) -> None:
        super().__init__()
        self.on = on

    def list_call(self, e: dict[str, Any], region: str | None) -> Listing:
        listing = super().list_call(e, region)
        if str(e["id"]) == self.on:
            raise KeyboardInterrupt
        return listing


def test_an_interrupt_cancels_what_is_queued_and_sends_nothing_after() -> None:
    # T098: one worker, six groups; the interrupt comes in the first
    entries = [entry(f"aws:svc{n}:DescribeThings") for n in range(6)]
    sender = InterruptingSender(on="aws:svc0:DescribeThings")
    s, _, _ = make(sender, workers=1)
    with pytest.raises(KeyboardInterrupt):
        s.run(sweep.aws_tasks(entries, {"us-east-2": REGIONS["us-east-2"]}), REGIONS)
    assert [c for c, _ in sender.made] == ["aws:svc0:DescribeThings"]


def test_google_asks_one_call_of_a_service_that_is_not_enabled() -> None:
    disks = entry("gcp:compute.v1:compute.disks.aggregatedList", scope="global")
    shares = entry("gcp:file.v1:file.projects.locations.instances.list", scope="location")
    backups = entry("gcp:file.v1:file.projects.locations.backups.list", scope="location")
    disabled = Listing(
        call="gcp:file.v1:file.projects.locations.backups.list",
        region="global",
        answer_kind="resources",
        error=CloudError("HTTP 403", 403),
        cloud_answer={
            "type": "http",
            "status": 403,
            "body": {
                "error": {
                    "status": "PERMISSION_DENIED",
                    "details": [
                        {
                            "@type": "type.googleapis.com/google.rpc.ErrorInfo",
                            "reason": "SERVICE_DISABLED",
                            "domain": "googleapis.com",
                            "metadata": {"consumer": "projects/111111111111"},
                        }
                    ],
                }
            },
        },
    )
    sender = FakeSender({("gcp:file.v1:file.projects.locations.backups.list", "-"): [disabled]})
    s, _, _ = make(sender, cloud="gcp", project_number="111111111111")
    tasks = sweep.gcp_tasks([disks, shares, backups], ["us-east1"], ["us-east1-b"])
    left = sweep.gcp_disabled_first(s, tasks, {"compute.googleapis.com"})
    result = s.run(left, {"global": {"status": "on"}})
    pairs = by_pair(result)
    assert (
        pairs[("gcp:file.v1:file.projects.locations.instances.list", "global")].reason
        == "service-not-enabled"
    )
    assert (
        pairs[("gcp:file.v1:file.projects.locations.backups.list", "global")].reason
        == "service-not-enabled"
    )
    assert [c for c, _ in sender.made if c.startswith("gcp:file")] == [
        "gcp:file.v1:file.projects.locations.backups.list"
    ]
    assert pairs[("gcp:compute.v1:compute.disks.aggregatedList", "global")].outcome == "answered"
    assert any("file.googleapis.com" in limit for limit in result.limits)


def test_google_calls_in_places_not_read_are_unread_not_missing() -> None:
    # T092: the project's regions or zones could not be read; every regional and
    # zonal call is unread at `-`, with the reason the regions' list was given
    regional = entry("gcp:compute.v1:compute.subnetworks.list", scope="regional")
    zonal = entry("gcp:compute.v1:compute.instances.list", scope="zonal")
    billed = entry("gcp:compute.v1:compute.machineImages.list", scope="zonal", send="would-bill")
    whole = entry("gcp:compute.v1:compute.networks.list", scope="global")
    sender = FakeSender()
    s, _, _ = make(sender, cloud="gcp", project_number="111111111111")
    refused_answer = {
        "type": "http",
        "status": 403,
        "body": {"error": {"status": "PERMISSION_DENIED", "details": []}},
    }
    entries = [regional, zonal, billed, whole]
    written = sweep.gcp_places_unread(s, entries, refused_answer)
    tasks = sweep.gcp_tasks(entries, [], [])
    result = s.run(tasks, {"global": {"status": "on"}})
    pairs = by_pair(result)
    assert written == 3
    assert pairs[(regional["id"], "-")].outcome == "unread"
    assert pairs[(regional["id"], "-")].reason == "access-refused"
    assert pairs[(zonal["id"], "-")].reason == "access-refused"
    assert pairs[(billed["id"], "-")].outcome == "would-bill"
    assert pairs[(whole["id"], "global")].outcome == "answered"
    assert {c for c, _ in sender.made} == {whole["id"]}  # nothing sent at `-`
    unread = {(u["call"], u["region"]) for u in result.unread_lines()}
    assert {(regional["id"], "-"), (zonal["id"], "-"), (billed["id"], "-")} <= unread
    # an answer the table holds no unread reason for is `unknown-answer`
    t, _, _ = make(FakeSender(), cloud="gcp", project_number="111111111111")
    sweep.gcp_places_unread(t, [regional], {"type": "http", "status": 418, "body": {}})
    assert by_pair(t.result)[(regional["id"], "-")].reason == "unknown-answer"


def test_a_settings_answer_is_kept_and_unreachable_locations_are_unread() -> None:
    setting = entry("aws:ec2:GetEbsEncryptionByDefault", kind="setting")
    answered = Listing(
        call=setting["id"],
        region="us-east-2",
        answer_kind="setting",
        pages=1,
        attempts=1,
        answer={"EbsEncryptionByDefault": True},
    )
    shares = entry("gcp:file.v1:file.projects.locations.instances.list", scope="location")
    reached = Listing(
        call=shares["id"],
        region="global",
        answer_kind="resources",
        pages=1,
        attempts=1,
        unreachable=["projects/example-project/locations/europe-west9-a"],
    )
    s, _, _ = make(FakeSender({(setting["id"], "us-east-2"): [answered]}))
    result = s.run([sweep.Task(setting, "us-east-2")], REGIONS)
    assert result.settings == [
        {"call": setting["id"], "region": "us-east-2", "answer": {"EbsEncryptionByDefault": True}}
    ]
    g, _, _ = make(FakeSender({(shares["id"], "-"): [reached]}), cloud="gcp")
    pairs = by_pair(g.run([sweep.Task(shares, "global", where="-")], {"global": {"status": "on"}}))
    assert pairs[(shares["id"], "europe-west9-a")].reason == "unreachable-location"
    assert pairs[(shares["id"], "global")].outcome == "answered"


# ------------------------------------------------------------------ the resources


ARN_VOL = f"arn:aws:ec2:us-east-2:{ACCOUNT_ID}:volume/vol-0123456789abcdef0"


def _bare(r: dict[str, Any]) -> dict[str, Any]:
    r["marks"] = None  # the item carried no tag member
    return r


def test_marks_from_the_item_else_joined_else_empty_or_not_readable() -> None:
    tagged = resource(
        AWS, "us-east-2", "aws:ec2:DescribeVolumes:Volumes", "vol-1", marks={"Name": "own"}
    )
    joined = _bare(resource(AWS, "us-east-2", "aws:x:ListThings:Things", ARN_VOL))
    absent = _bare(
        resource(
            AWS,
            "us-east-2",
            "aws:x:ListThings:Things",
            f"arn:aws:x:us-east-2:{ACCOUNT_ID}:thing/none",
        )
    )
    unread_region = _bare(
        resource(
            AWS, "us-west-1", "aws:x:ListThings:Things", f"arn:aws:x:us-west-1:{ACCOUNT_ID}:thing/a"
        )
    )
    tags = {
        "us-east-2": (True, {ARN_VOL: {"csis_config": "example-config-tree"}}),
        "us-west-1": (False, {}),
    }
    out = {
        r["identifier"]: r
        for r in sweep.assemble(
            [tagged, joined, absent, unread_region], tags, billing={}, parents=[]
        )
    }
    assert out["vol-1"]["marks"] == {"Name": "own"}
    assert out[ARN_VOL]["marks"] == {"csis_config": "example-config-tree"}
    assert out[f"arn:aws:x:us-east-2:{ACCOUNT_ID}:thing/none"]["marks"] == {}  # no mark
    assert out[f"arn:aws:x:us-west-1:{ACCOUNT_ID}:thing/a"]["marks"] == "not readable"


def test_the_same_arn_from_two_calls_is_one_resource_of_the_first_kind() -> None:
    a = resource(AWS, "us-east-2", "aws:b:ListB:Bs", ARN_VOL, seen_by=["aws:b:ListB"])
    b = resource(AWS, "us-east-2", "aws:a:ListA:As", ARN_VOL, seen_by=["aws:a:ListA"])
    (one,) = sweep.assemble([a, b], {}, billing={}, parents=[])
    assert one["kind"] == "aws:a:ListA:As"
    assert one["seen_by"] == ["aws:a:ListA", "aws:b:ListB"]


def test_belongs_to_and_bills_come_from_the_tables() -> None:
    instance = resource(
        AWS, "us-east-2", "aws:ec2:DescribeInstances:Instances", "i-0123456789abcdef0"
    )
    volume = resource(
        AWS,
        "us-east-2",
        "aws:ec2:DescribeVolumes:Volumes",
        "vol-0123456789abcdef0",
        other={"Attachments": [{"InstanceId": "i-0123456789abcdef0"}]},
    )
    image = resource(
        AWS,
        "us-east-2",
        "aws:ec2:DescribeImages:Images",
        "ami-0123456789abcdef0",
        other={"BlockDeviceMappings": [{"Ebs": {"SnapshotId": "snap-0123456789abcdef0"}}]},
    )
    snapshot = resource(
        AWS, "us-east-2", "aws:ec2:DescribeSnapshots:Snapshots", "snap-0123456789abcdef0"
    )
    other = resource(AWS, "us-east-2", "aws:x:ListThings:Things", "thing-1")
    out = {
        r["identifier"]: r
        for r in sweep.assemble(
            [instance, volume, image, snapshot, other], {}, parents=None, billing=None
        )
    }
    assert out["vol-0123456789abcdef0"]["belongs_to"] == out["i-0123456789abcdef0"]["key"]
    assert out["snap-0123456789abcdef0"]["belongs_to"] == out["ami-0123456789abcdef0"]["key"]
    assert out["vol-0123456789abcdef0"]["bills"] == "yes"
    assert out["ami-0123456789abcdef0"]["bills"] == "no"
    assert out["thing-1"]["bills"] == "unknown"  # a kind with no entry is unknown, never no
