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

from account_inventory import classify, outcomes, sweep
from account_inventory.places import CloudError
from account_inventory.sender_aws import Listing
from tests.conftest import ACCOUNT_ID, PLACES, PROJECT_ID, resource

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


def _unreached(call: str, region: str, code: str = "EndpointConnectionError") -> Listing:
    return refused(call, region, code, None)


def test_a_lost_network_is_waited_for_and_the_call_sent_again() -> None:
    # T111: an endpoint not reached while the region's control name is not reached
    # either is this machine's network; the sweep waits for it as for a session
    sender = FakeSender(
        {
            ("aws:ec2:DescribeVolumes", "us-east-2"): [
                _unreached("aws:ec2:DescribeVolumes", "us-east-2"),
                ok("aws:ec2:DescribeVolumes", "us-east-2", 1),
            ]
        }
    )
    asked: list[str] = []
    answers = iter([False, False, True])

    def reachable(host: str) -> bool:
        asked.append(host)
        return next(answers)

    s, clock, err = make(sender, reachable=reachable)
    result = s.run([sweep.Task(VOLUMES, "us-east-2")], REGIONS)
    line = by_pair(result)[("aws:ec2:DescribeVolumes", "us-east-2")]
    assert line.outcome == "answered"
    assert set(asked) == {"sts.us-east-2.amazonaws.com"}
    assert clock.slept == [60, 60]  # tried once a minute
    assert "waiting for the network: aws, 01 of 60 minutes" in err.getvalue()
    assert "waiting for the network: aws, 02 of 60 minutes" in err.getvalue()
    (pause,) = result.network_pauses
    assert (pause["cloud"], pause["minutes"]) == ("aws", 2)
    assert result.session_pauses == []
    assert result.stopped is None


def test_when_the_network_wait_runs_out_the_take_stops_network_lost() -> None:
    sender = FakeSender(
        {
            ("aws:ec2:DescribeVolumes", "us-east-2"): [
                _unreached("aws:ec2:DescribeVolumes", "us-east-2")
            ]
        }
    )
    s, clock, err = make(sender, reachable=lambda host: False, network_wait=4)
    result = s.run([sweep.Task(VOLUMES, "us-east-2")], REGIONS)
    assert result.stopped == "network lost"
    assert len(clock.slept) == 4
    assert "04 of 04 minutes" in err.getvalue()
    # the call never becomes unread because of the loss
    assert not any(c.outcome == "unread" for c in result.calls)


def test_an_unreached_endpoint_with_the_network_up_is_not_waited_for() -> None:
    # the control name reached: the cloud's answer, judged as before (research R5)
    sender = FakeSender(
        {
            ("aws:ec2:DescribeVolumes", "us-east-2"): [
                _unreached("aws:ec2:DescribeVolumes", "us-east-2")
            ]
        }
    )
    s, clock, _ = make(sender, reachable=lambda host: True, resolves=lambda host: True)
    result = s.run([sweep.Task(VOLUMES, "us-east-2")], REGIONS)
    assert result.network_pauses == []
    assert clock.slept == []
    assert by_pair(result)[("aws:ec2:DescribeVolumes", "us-east-2")].outcome == "unread"


def test_a_global_call_and_a_google_call_ask_their_own_control_names() -> None:
    asked: list[str] = []

    def reachable(host: str) -> bool:
        asked.append(host)
        return True

    aws = FakeSender({("aws:iam:ListRoles", "global"): [_unreached("aws:iam:ListRoles", "global")]})
    a, _, _ = make(aws, reachable=reachable, resolves=lambda host: True)
    a.run([sweep.Task(ROLES, "global")], REGIONS)
    google = entry("gcp:compute.v1:compute.disks.list")
    gcp = FakeSender(
        {(google["id"], "us-east1"): [_unreached(google["id"], "us-east1", "ConnectionError")]}
    )
    g, _, _ = make(gcp, cloud="gcp", reachable=reachable, project_number="111111111111")
    g.run([sweep.Task(google, "us-east1", where="us-east1")], {})
    assert asked == ["sts.us-east-1.amazonaws.com", "www.googleapis.com"]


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


def test_a_google_call_whose_api_has_one_location_is_sent_there_not_with_the_wildcard() -> None:
    # T114: the catalogue entry names the location; every other location call keeps
    # the wildcard, and both are one pair at `global`
    pools = {
        **entry("gcp:iam.v1:iam.projects.locations.workloadIdentityPools.list", scope="location"),
        "location": "global",
    }
    shares = entry("gcp:file.v1:file.projects.locations.instances.list", scope="location")
    tasks = sweep.gcp_tasks([pools, shares], ["us-east1"], ["us-east1-b"])
    assert [(t.entry["id"], t.region, t.where) for t in tasks] == [
        (pools["id"], "global", "global"),
        (shares["id"], "global", "-"),
    ]


def test_a_service_that_is_not_enabled_names_the_project_by_its_id() -> None:
    # T113: Google names the consumer by the id the request was counted against; the
    # sweep tells the judge the project's id as well as its number
    shares = entry("gcp:file.v1:file.projects.locations.instances.list", scope="location")
    backups = entry("gcp:file.v1:file.projects.locations.backups.list", scope="location")
    disabled = Listing(
        call=backups["id"],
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
                            "metadata": {"consumer": "projects/example-project"},
                        }
                    ],
                }
            },
        },
    )
    for project_id, reason, outcome in (
        ("example-project", "service-not-enabled", "answered-empty"),
        (None, "quota-project", "unread"),
    ):
        sender = FakeSender({(backups["id"], "-"): [disabled]})
        s, _, _ = make(sender, cloud="gcp", project_number="111111111111", project_id=project_id)
        tasks = sweep.gcp_tasks([shares, backups], [], [])
        left = sweep.gcp_disabled_first(s, tasks, set())
        result = s.run(left, {"global": {"status": "on"}})
        pairs = by_pair(result)
        for call in (shares["id"], backups["id"]):
            assert (pairs[(call, "global")].outcome, pairs[(call, "global")].reason) == (
                outcome,
                reason,
            )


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
    written = sweep.places_unread(s, entries, refused_answer)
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
    sweep.places_unread(t, [regional], {"type": "http", "status": 418, "body": {}})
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


def _not_reached(call: dict[str, Any], region: str, *places: str) -> Listing:
    return Listing(call=call["id"], region=region, answer_kind="resources", pages=1, attempts=1,
                   items=[{"__item": {"name": "one"}}], unreachable=list(places))  # fmt: skip


def test_a_location_the_restriction_left_out_is_not_unread() -> None:
    # T143: nothing in a region the operator's `regions` left out asks (FR-002)
    shares = entry("gcp:file.v1:file.projects.locations.instances.list", scope="location")
    reached = _not_reached(shares, "global", "projects/p/locations/europe-west9",
                           "projects/p/locations/europe-west9-a",
                           "projects/p/locations/us-east1-b")  # fmt: skip
    g, _, _ = make(FakeSender({(shares["id"], "-"): [reached]}), cloud="gcp",
                   left_out={"europe-west9", "europe-west9-a"})  # fmt: skip
    pairs = by_pair(g.run([sweep.Task(shares, "global", where="-")], {"global": {"status": "on"}}))
    assert set(pairs) == {(shares["id"], "global"), (shares["id"], "us-east1-b")}


def test_the_place_asked_when_not_reached_is_unread_and_what_it_gave_is_kept() -> None:
    addresses = entry("gcp:compute.v1:compute.addresses.list", scope="regional")
    for named in ("projects/p/regions/us-east1", "us-east1", "-"):
        g, _, _ = make(
            FakeSender({(addresses["id"], "us-east1"): [_not_reached(addresses, "us-east1",
                                                                      named, named)]}),
            cloud="gcp",
        )  # fmt: skip
        result = g.run(
            [sweep.Task(addresses, "us-east1", where="us-east1")], {"us-east1": {"status": "on"}}
        )
        (line,) = by_pair(result).values()
        assert (line.outcome, line.reason) == ("unread", "unreachable-location"), named
        assert [listing.items for _, listing in result.listings] == [[{"__item": {"name": "one"}}]]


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


def test_a_security_group_rule_belongs_to_its_group() -> None:
    # FR-003, "its parent (if it is a part of another)"; T117, T122: the rule did not
    # carry its group, so it never took its group's class. A group's identifier is its
    # ARN and the rule names its GroupId: `named_by` says which field is meant
    groups = "aws:ec2:DescribeSecurityGroups:SecurityGroups"
    rules = "aws:ec2:DescribeSecurityGroupRules:SecurityGroupRules"

    def group(region: str) -> dict[str, Any]:
        arn = f"arn:aws:ec2:{region}:{ACCOUNT_ID}:security-group/sg-0123456789abcdef0"
        return resource(AWS, region, groups, arn, other={"GroupId": "sg-0123456789abcdef0"})

    def rule(region: str, identifier: str, group_id: str) -> dict[str, Any]:
        arn = f"arn:aws:ec2:{region}:{ACCOUNT_ID}:security-group-rule/{identifier}"
        return resource(AWS, region, rules, arn, other={"GroupId": group_id, "IsEgress": False})

    here, elsewhere = group("us-east-2"), group("us-west-2")  # one id, two regions
    mine = rule("us-east-2", "sgr-0123456789abcdef0", "sg-0123456789abcdef0")
    theirs = rule("us-west-2", "sgr-0123456789abcdef1", "sg-0123456789abcdef0")
    orphan = rule("us-east-2", "sgr-0fedcba9876543210", "sg-0000000000000000f")  # not listed
    out = {
        r["key"]: r
        for r in sweep.assemble(
            [here, elsewhere, mine, theirs, orphan], {}, parents=None, billing=None
        )
    }
    assert out[mine["key"]]["belongs_to"] == here["key"]
    assert out[theirs["key"]]["belongs_to"] == elsewhere["key"]  # its own region's group
    assert out[orphan["key"]]["belongs_to"] is None
    assert out[here["key"]]["belongs_to"] is None


# T141: the fates a part can take come from every parent it has, so `assemble` keeps
# them all. These go through `assemble`, from the items as the two clouds list them:
# what the rules then say is asked of `classify` itself.

EC2_INSTANCES = "aws:ec2:DescribeInstances:Instances"
EC2_VOLUMES = "aws:ec2:DescribeVolumes:Volumes"
EC2_IMAGES = "aws:ec2:DescribeImages:Images"
EC2_SNAPSHOTS = "aws:ec2:DescribeSnapshots:Snapshots"
DISKS = "gcp:compute.v1:compute.disks.aggregatedList:disks"
MACHINES = "gcp:compute.v1:compute.instances.aggregatedList:instances"


def _shared_part(case: str, *, swapped: bool) -> tuple[list[dict[str, Any]], str]:
    """One of ours (recorded), one of somebody else's, and a part of both; the part's
    identifier. ``swapped`` turns round the order the cloud names them in."""
    if case == "a disk of two machines":
        zone = f"https://www.googleapis.com/compute/v1/projects/{PROJECT_ID}/zones/us-east1-b"
        links = [f"{zone}/instances/ours", f"{zone}/instances/theirs"]
        tops = [resource(GCP, "us-east1-b", MACHINES, link) for link in links]
        users = list(reversed(links)) if swapped else links
        part = resource(GCP, "us-east1-b", DISKS, f"{zone}/disks/both", other={"users": users})
    elif case == "a volume of two machines":
        ids = ["i-0aaaaaaaaaaaaaaa1", "i-0aaaaaaaaaaaaaaa2"]
        tops = [resource(AWS, "us-east-2", EC2_INSTANCES, i) for i in ids]
        named = list(reversed(ids)) if swapped else ids
        part = resource(AWS, "us-east-2", EC2_VOLUMES, "vol-0aaaaaaaaaaaaaaa1",
                        other={"Attachments": [{"InstanceId": i} for i in named]})  # fmt: skip
    else:
        blocks = {"BlockDeviceMappings": [{"Ebs": {"SnapshotId": "snap-0aaaaaaaaaaaaaaa1"}}]}
        ids = ["ami-0aaaaaaaaaaaaaaa1", "ami-0aaaaaaaaaaaaaaa2"]
        tops = [resource(AWS, "us-east-2", EC2_IMAGES, i, other=blocks) for i in ids]
        part = resource(AWS, "us-east-2", EC2_SNAPSHOTS, "snap-0aaaaaaaaaaaaaaa1")
    ours = tops[1] if swapped and case == "a snapshot of two images" else tops[0]
    ours["record_ref"] = "meta-state/lineage.yaml builds[0].build_id (made)"
    return [*tops, part], part["identifier"]


@pytest.mark.parametrize("swapped", [False, True], ids=["as named", "turned round"])
@pytest.mark.parametrize(
    "case", ["a volume of two machines", "a disk of two machines", "a snapshot of two images"]
)
def test_a_part_of_ours_and_of_somebody_elses_is_the_operators_to_place(
    case: str, swapped: bool
) -> None:
    items, identifier = _shared_part(case, swapped=swapped)
    out = sweep.assemble(items, {}, parents=None, billing=None)
    (part,) = [r for r in out if r["identifier"] == identifier]
    assert part["belongs_to"] == sorted(r["key"] for r in items if r["identifier"] != identifier)
    view = classify.TakeView(id="20261212T000000Z", resources=out, unread=[], calls=[],
                             declarations={})  # fmt: skip
    result = classify.apply_rules(
        view, classify.empty_decisions(), classify.empty_shared(), mark="example-config-tree"
    )
    (row,) = [r for r in result.classes if r["resource"] == part["key"]]
    assert (row["status"], row["class"], row["rule"]) == ("none", None, 6), row
    assert row in result.to_decide()


def test_a_part_of_two_of_ours_follows_them() -> None:
    items, identifier = _shared_part("a snapshot of two images", swapped=False)
    for top in items[:2]:
        top["record_ref"] = "meta-state/lineage.yaml builds[0].build_id (made)"
    out = sweep.assemble(items, {}, parents=None, billing=None)
    view = classify.TakeView(id="20261212T000000Z", resources=out, unread=[], calls=[],
                             declarations={})  # fmt: skip
    result = classify.apply_rules(
        view, classify.empty_decisions(), classify.empty_shared(), mark="example-config-tree"
    )
    (row,) = [r for r in result.classes if r["resource"].endswith(identifier)]
    assert (row["status"], row["class"]) == ("settled", "this configuration's, recorded")
    assert row["evidence"].count("part of ") == 2


def test_a_parent_that_is_named_and_was_not_seen_is_kept_beside_the_others() -> None:
    # T151: dropped, the part would follow the one that remains, on to the list
    ours = resource(AWS, "us-east-2", EC2_INSTANCES, "i-0aaaaaaaaaaaaaaa1")
    unseen = f"{AWS}/us-east-2/{EC2_INSTANCES}/i-0aaaaaaaaaaaaaaa2"

    def part(*ids: str) -> dict[str, Any]:
        return resource(AWS, "us-east-2", EC2_VOLUMES, "vol-0aaaaaaaaaaaaaaa1",
                        other={"Attachments": [{"InstanceId": i} for i in ids]})  # fmt: skip

    def above(*ids: str) -> Any:
        out = sweep.assemble([dict(ours), part(*ids)], {}, parents=None, billing=None)
        return next(r["belongs_to"] for r in out if r["kind"] == EC2_VOLUMES)

    assert above("i-0aaaaaaaaaaaaaaa1", "i-0aaaaaaaaaaaaaaa2") == sorted([ours["key"], unseen])
    # one parent only, and not seen: the part is judged on its own evidence, as before
    assert above("i-0aaaaaaaaaaaaaaa2") is None
    assert above("i-0aaaaaaaaaaaaaaa1") == ours["key"]
