"""The read-only proof (specification 002, task T033).

Research R13; contracts/cli.md "`proof`"; decision D10; FR-001; SC-004; readings C and
Z. No case reaches a cloud: the audit record is a fake sender's, and the clock is
injected.

What these cases ask of ``account_inventory.proof`` (T046):

- ``check_requests(lines, *, clouds, catalogue, allowed, state_files)``: ``None`` when
  every line passes the allow-list it names, else the reason, fixed wording.
- ``prove(store, take_id, *, places, catalogue, allowed, new_sender, clock, sleep,
  wait, stderr)``: the exit code (0 or 8); ``Refusal(7, ...)`` with no AWS session.
  ``new_sender(log)`` gives the guarded sender whose requests ``log`` collects.
"""

from __future__ import annotations

import datetime
import io
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from account_inventory import catalogue, proof, sender_aws, store
from account_inventory.places import CloudError, Place
from account_inventory.store import Refusal
from tests.conftest import (
    ACCOUNT_ID,
    PLACES,
    STATE_BUCKET,
    git_env,
    request_line,
    store_of,
    synthetic_requests,
    write_take,
)

AWS, GCP = PLACES
TAKE = "20261212T000000Z"
STATE_KEY = "statefiles/example/aws_ebs.tfstate"
STATE = {(STATE_BUCKET, STATE_KEY)}
CLOUDS = {AWS: "aws", GCP: "gcp"}
CATALOGUE: dict[str, dict[str, Any]] = {
    "aws:ec2:DescribeVolumes": {"id": "aws:ec2:DescribeVolumes", "send": "yes"},
    "aws:ec2:DescribeInstances": {"id": "aws:ec2:DescribeInstances", "send": "yes"},
    "aws:iam:ListRoles": {"id": "aws:iam:ListRoles", "send": "yes"},
    "aws:s3:ListBuckets": {"id": "aws:s3:ListBuckets", "send": "would-bill"},
    "aws:cloudhsm:DescribeHsm": {"id": "aws:cloudhsm:DescribeHsm", "send": "not-proven"},
    "aws:ecr:GetAuthorizationToken": {"id": "aws:ecr:GetAuthorizationToken", "send": "excluded"},
}
PLACE_LIST = [
    Place(id=AWS, cloud="aws", declared_by="bootstrap.yaml sections.aws"),
    Place(id=GCP, cloud="gcp", declared_by="bootstrap.yaml sections.gcp", number="111111111111"),
]


def check(lines: list[dict[str, Any]], allowed: set[str] | None = None) -> str | None:
    return proof.check_requests(
        lines, clouds=CLOUDS, catalogue=CATALOGUE, allowed=allowed or set(), state_files=STATE
    )


# ------------------------------------------------------------- step 1, the take's record


def test_a_take_whose_lines_all_pass_passes_with_its_state_file_reads_and_probes() -> None:
    lines = synthetic_requests()
    assert any(line["allow_list"] == "state-files" for line in lines)
    assert any(line["allow_list"] == "session-probe" for line in lines)
    assert check(lines) is None


@pytest.mark.parametrize(
    "line",
    [
        request_line(
            AWS, "us-east-2", "ec2", "TerminateInstances", "catalogue"
        ),  # not in the catalogue
        request_line(AWS, "global", "s3", "ListBuckets", "catalogue"),  # would-bill, not allowed
        request_line(AWS, "us-east-2", "cloudhsm", "DescribeHsm", "catalogue"),  # not proven
        request_line(AWS, "us-east-2", "ecr", "GetAuthorizationToken", "catalogue"),  # excluded
        request_line(
            AWS, "us-east-2", "s3", "GetObject", "state-files", bucket="elsewhere", key=STATE_KEY
        ),
        request_line(
            AWS,
            "us-east-2",
            "s3",
            "GetObject",
            "state-files",
            bucket=STATE_BUCKET,
            key="other.tfstate",
        ),
        request_line(AWS, "us-east-2", "s3", "GetObject", "state-files"),  # names no object
        request_line(
            AWS,
            "us-east-2",
            "s3",
            "ListObjectsV2",
            "state-files",
            bucket=STATE_BUCKET,
            key=STATE_KEY,
        ),
        request_line(AWS, "us-east-2", "iam", "ListUsers", "session-probe"),  # not one of the three
        request_line(
            AWS, "us-east-2", "cloudtrail", "LookupEvents", "audit-record"
        ),  # never in a take
        request_line(AWS, "us-east-2", "ec2", "DescribeVolumes", "no-such-list"),
        request_line(
            AWS, "us-east-2", "ec2", "DescribeVolumes", "get", http_method="GET"
        ),  # AWS on Google's list
        request_line(
            GCP,
            "global",
            "compute.v1",
            "compute.disks.aggregatedList",
            "catalogue",
            http_method="GET",
        ),
    ],
)
def test_a_request_outside_its_allow_list_fails(line: dict[str, Any]) -> None:
    assert check([*synthetic_requests(), line]) == "a request outside its allow-list"


def test_a_would_bill_call_the_decisions_allow_passes() -> None:
    line = request_line(AWS, "global", "s3", "ListBuckets", "catalogue")
    assert check([*synthetic_requests(), line], allowed={"aws:s3:ListBuckets"}) is None


def test_a_google_request_that_is_not_a_get_fails() -> None:
    line = request_line(
        GCP, "global", "compute.v1", "compute.disks.aggregatedList", "get", http_method="POST"
    )
    assert check([*synthetic_requests(), line]) == "a request that is not a GET"


# ------------------------------------------------------------- step 2, the audit record


def event(
    name: str,
    *,
    read_only: bool = True,
    agent: str = f"Boto3/1.0 account-inventory/{TAKE}",
    key: str = "example-access-key-1",
    source: str = "ec2.amazonaws.com",
) -> dict[str, Any]:
    return {
        "EventId": f"example-event-{name}",
        "EventName": name,
        "EventSource": source,
        "ReadOnly": "true" if read_only else "false",
        "AccessKeyId": key,
        "EventTime": datetime.datetime(2026, 12, 12, 0, 0, 30, tzinfo=datetime.UTC),
        "CloudTrailEvent": json.dumps(
            {"eventName": name, "userAgent": agent, "readOnly": read_only}
        ),
    }


class Audit:
    """A fake guarded sender: the probe answers as the declared account; each
    region's event history is a list of pages, or an error."""

    def __init__(
        self,
        pages: dict[str, list[list[dict[str, Any]]] | CloudError] | None = None,
        *,
        session: bool = True,
        clock: Any = None,
    ) -> None:
        self.pages = pages or {}
        self.session = session
        self.clock = clock
        self.calls: list[dict[str, Any]] = []
        self.logs: list[list[dict[str, Any]]] = []

    def new_sender(self, log: Callable[[dict[str, Any]], None]) -> Audit.Sender:
        return Audit.Sender(self, log)

    class Sender:
        def __init__(self, audit: Audit, log: Callable[[dict[str, Any]], None]) -> None:
            self.audit = audit
            self.log = log

        def call(
            self,
            service: str,
            operation: str,
            *,
            allow_list: str,
            region: str,
            parameters: dict[str, Any] | None = None,
            page: int = 1,
        ) -> dict[str, Any]:
            when = self.audit.clock() if self.audit.clock else None
            self.audit.calls.append(
                {
                    "service": service,
                    "operation": operation,
                    "allow_list": allow_list,
                    "region": region,
                    "parameters": parameters or {},
                    "page": page,
                    "when": when,
                }
            )
            if (service, operation) == ("sts", "GetCallerIdentity"):
                if not self.audit.session:
                    raise CloudError("ExpiredToken", 400)
                self.log(request_line(AWS, region, service, operation, allow_list))
                return {
                    "Account": ACCOUNT_ID,
                    "Arn": f"arn:aws:sts::{ACCOUNT_ID}:assumed-role/example-read/example",
                }
            assert (service, operation, allow_list) == (
                "cloudtrail",
                "LookupEvents",
                "audit-record",
            )
            got = self.audit.pages.get(region, [[]])
            if isinstance(got, CloudError):
                raise got
            self.log(request_line(AWS, region, service, operation, allow_list))
            index = page - 1
            answer: dict[str, Any] = {"Events": got[index]}
            if index + 1 < len(got):
                answer["NextToken"] = f"token-{index + 1}"
            return answer


class Clock:
    def __init__(self, start: datetime.datetime) -> None:
        self.now = start
        self.slept: list[float] = []

    def __call__(self) -> datetime.datetime:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.now += datetime.timedelta(seconds=seconds)


def _take(checkout: Path, **kwargs: Any) -> tuple[store.Store, Path]:
    directory = write_take(store_of(checkout), take_id=TAKE, **kwargs)
    return store.open_store(checkout, git_env()), directory


def _ended(directory: Path) -> datetime.datetime:
    text = json.loads((directory / "take.json").read_text(encoding="utf-8"))["ended"]
    return datetime.datetime.fromisoformat(text.replace("Z", "+00:00"))


def run(
    checkout: Path,
    audit: Audit,
    *,
    wait: int = 15,
    late: float = 0,
    allowed: set[str] | None = None,
    labels: set[tuple[str, str]] | None = None,
    **take: Any,
) -> tuple[int, str, Path, Clock, Audit]:
    opened, directory = _take(checkout, **take)
    clock = Clock(_ended(directory) + datetime.timedelta(minutes=late))
    audit.clock = clock
    err = io.StringIO()
    code = proof.prove(
        opened,
        TAKE,
        places=PLACE_LIST,
        catalogue=CATALOGUE,
        allowed=allowed or set(),
        new_sender=audit.new_sender,
        clock=clock,
        sleep=clock.sleep,
        wait=wait,
        stderr=err,
        labels=labels,
    )
    return code, err.getvalue(), directory, clock, audit


def test_a_take_with_only_read_only_events_passes(
    checkout: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    audit = Audit(
        {
            "us-east-2": [[event("DescribeVolumes"), event("DescribeInstances")]],
            "us-east-1": [[event("ListRoles")]],
        }
    )
    same = write_take(
        tmp_path / "same" / "account-inventory", take_id=TAKE
    )  # the take as it was written
    before = {p.name: p.read_bytes() for p in same.iterdir()}
    code, err, directory, _, _ = run(checkout, audit)
    assert code == 0
    assert err.splitlines()[0] == "proof: passed"
    assert err.splitlines()[1].startswith("took: ")
    assert capsys.readouterr().out == ""
    written = json.loads((directory / "proof.json").read_text(encoding="utf-8"))
    assert written["result"] == "passed"
    # proof's own requests are in proof.json, in the form of requests.jsonl
    assert [(r["service"], r["operation"], r["allow_list"]) for r in written["requests"]][0] == (
        "sts",
        "GetCallerIdentity",
        "session-probe",
    )
    assert {r["allow_list"] for r in written["requests"][1:]} == {"audit-record"}
    # and the take's own files are not rewritten
    for name, content in before.items():
        assert (directory / name).read_bytes() == content, name


def test_it_asks_every_region_that_is_on_for_the_keys_and_the_window(checkout: Path) -> None:
    code, _, directory, _, audit = run(checkout, Audit())
    assert code == 0
    lookups = [c for c in audit.calls if c["operation"] == "LookupEvents"]
    # us-east-2 is on; global calls are made in us-east-1, where their events are; af-south-1 is off
    assert sorted(c["region"] for c in lookups) == ["us-east-1", "us-east-2"]
    take = json.loads((directory / "take.json").read_text(encoding="utf-8"))
    for c in lookups:
        assert c["parameters"]["LookupAttributes"] == [
            {"AttributeKey": "AccessKeyId", "AttributeValue": "example-access-key-1"}
        ]
        assert c["parameters"]["StartTime"] == datetime.datetime.fromisoformat(
            take["started"].replace("Z", "+00:00")
        )
        assert c["parameters"]["EndTime"] == datetime.datetime.fromisoformat(
            take["ended"].replace("Z", "+00:00")
        )


def test_a_write_of_the_take_fails(checkout: Path) -> None:
    audit = Audit({"us-east-2": [[event("DescribeVolumes"), event("CreateTags", read_only=False)]]})
    code, err, directory, _, _ = run(checkout, audit)
    assert code == 8
    assert err.splitlines()[0] == "proof: failed: a write in the audit record"
    assert (
        json.loads((directory / "proof.json").read_text(encoding="utf-8"))["result"]
        == "failed: a write in the audit record"
    )


def test_a_reading_cloudtrail_labels_otherwise_passes_by_the_reviewed_table(
    checkout: Path,
) -> None:
    # T106: an event not marked read-only passes only when its source and name are a
    # line of the table; it is named in proof.json all the same
    labelled = event("ListThings", read_only=False, source="iot.amazonaws.com")
    labels = {("iot.amazonaws.com", "ListThings")}
    code, err, directory, _, _ = run(checkout, Audit({"us-east-2": [[labelled]]}), labels=labels)
    assert (code, err.splitlines()[0]) == (0, "proof: passed")
    (aws,) = [
        a for a in json.loads((directory / "proof.json").read_text(encoding="utf-8"))[
            "audit_record"
        ] if a.get("read") is not None and "labelled" in a
    ]  # fmt: skip
    assert aws["writes"] == []
    assert [(f["source"], f["event"]) for f in aws["labelled"]] == [
        ("iot.amazonaws.com", "ListThings")
    ]
    # the same name from another source, and an event with no ReadOnly at all, fail
    other = event("ListThings", read_only=False, source="greengrass.amazonaws.com")
    code, err, directory, _, _ = run(checkout, Audit({"us-east-2": [[other]]}), labels=labels)
    assert (code, err.splitlines()[0]) == (8, "proof: failed: a write in the audit record")
    unmarked = event("ListThings", source="iot.amazonaws.com")
    del unmarked["ReadOnly"]
    code, _, _, _, _ = run(checkout, Audit({"us-east-2": [[unmarked]]}), labels=set())
    assert code == 8


def test_the_committed_table_of_labels_reads_and_holds_no_write(tmp_path: Path) -> None:
    # T106: the table reads by its own rules; no line names an operation the catalogue
    # leaves out (a making-on-read such as iot:DescribeEndpoint is never labelled)
    pairs = proof.read_labels()
    assert ("iot.amazonaws.com", "DescribeEndpoint") not in pairs
    # every line is an operation the committed catalogue sends, rated List or Read
    sent = {
        str(e["id"]): e
        for e in json.loads((catalogue.DATA / "aws-catalogue.json").read_text(encoding="utf-8"))
        if e.get("send") == "yes"
    }
    for source, name in pairs:
        prefix = source.removesuffix(".amazonaws.com")
        found = [
            sent[call]
            for call in (f"aws:{prefix}:{name}", f"aws:{prefix.replace('-', '')}:{name}")
            if call in sent
        ]
        assert found, (source, name)
        assert all(e["proof"]["level"] in ("List", "Read") for e in found), (source, name)
    for name, text in (
        ("not-a-list.yaml", "event: x\n"),
        ("short.yaml", '- {event_source: "a.amazonaws.com", event: "ListA"}\n'),
        (
            "twice.yaml",
            "".join(
                '- {event_source: "a.amazonaws.com", event: "ListA", why: "w", '
                'source: "s", read_on: 2026-12-14}\n'
                for _ in range(2)
            ),
        ),
    ):
        path = tmp_path / name
        path.write_text(text, encoding="utf-8")
        with pytest.raises(ValueError):
            proof.read_labels(path)


def test_an_event_without_the_takes_id_is_not_judged(checkout: Path) -> None:
    audit = Audit(
        {"us-east-2": [[event("CreateTags", read_only=False, agent="aws-cli/2.0 console")]]}
    )
    code, err, _, _, _ = run(checkout, audit)
    assert (code, err.splitlines()[0]) == (0, "proof: passed")


def test_a_write_on_a_later_page_is_found(checkout: Path) -> None:
    audit = Audit(
        {
            "us-east-2": [
                [event("DescribeVolumes")],
                [event("DescribeInstances")],
                [event("DeleteVolume", read_only=False)],
            ]
        }
    )
    code, err, _, _, audit = run(checkout, audit)
    assert code == 8
    pages = [c for c in audit.calls if c["region"] == "us-east-2"]
    assert [c["page"] for c in pages] == [1, 2, 3]
    assert pages[1]["parameters"]["NextToken"] == "token-1"


def test_no_more_than_two_lookups_a_second_in_a_region(checkout: Path) -> None:
    audit = Audit({"us-east-2": [[event("DescribeVolumes")]] * 5})
    run(checkout, audit, wait=0)
    times = [c["when"] for c in audit.calls if c["region"] == "us-east-2"]
    assert len(times) == 5
    for earlier, later in zip(times, times[1:], strict=False):
        assert (later - earlier).total_seconds() >= 0.5


def test_the_audit_record_refused_fails(checkout: Path) -> None:
    audit = Audit({"us-east-2": CloudError("AccessDeniedException", 400)})
    code, err, _, _, _ = run(checkout, audit)
    assert (code, err.splitlines()[0]) == (8, "proof: failed: the audit record could not be read")


def test_it_waits_after_the_takes_end_before_it_looks(checkout: Path) -> None:
    _, _, directory, _, audit = run(checkout, Audit(), wait=15, late=2)
    first = next(c for c in audit.calls if c["operation"] == "LookupEvents")
    assert first["when"] >= _ended(directory) + datetime.timedelta(minutes=15)


def test_a_late_proof_does_not_wait(checkout: Path) -> None:
    _, _, _, clock, _ = run(checkout, Audit(), wait=15, late=20)
    assert all(s <= 1 for s in clock.slept)


def test_no_aws_session_is_refused_with_seven(checkout: Path) -> None:
    with pytest.raises(Refusal) as refused:
        run(checkout, Audit(session=False))
    assert (refused.value.code, refused.value.sentence) == (7, "no session: aws")
    assert not (store_of(checkout) / "takes" / TAKE / "proof.json").exists()


def test_step_one_fails_before_any_request(checkout: Path) -> None:
    bad = [
        *synthetic_requests(),
        request_line(AWS, "us-east-2", "ec2", "TerminateInstances", "catalogue"),
    ]
    code, err, directory, _, audit = run(checkout, Audit(), requests=bad)
    assert (code, err.splitlines()[0]) == (8, "proof: failed: a request outside its allow-list")
    assert audit.calls == []
    assert json.loads((directory / "proof.json").read_text(encoding="utf-8"))["requests"] == []


def test_google_has_no_second_step(checkout: Path) -> None:
    code, _, directory, _, _ = run(checkout, Audit())
    assert code == 0
    written = json.loads((directory / "proof.json").read_text(encoding="utf-8"))
    (google,) = [s for s in written["audit_record"] if s["place"] == GCP]
    assert google["read"] is False
    assert google["why"] == "the audit log is read with a POST, which the sender cannot send"


def test_the_audit_record_list_holds_lookup_events_alone() -> None:
    sender = sender_aws.AwsSender(
        session=None, place=AWS, catalogue={}, take_id=TAKE, log=lambda line: None, key=b"k" * 32
    )
    sender._refuse_unless_listed(sender_aws.AUDIT_RECORD, "cloudtrail", "LookupEvents", {})
    for service, operation in (
        ("cloudtrail", "StopLogging"),
        ("cloudtrail", "GetTrail"),
        ("logs", "FilterLogEvents"),
    ):
        with pytest.raises(sender_aws.SendRefused):
            sender._refuse_unless_listed(sender_aws.AUDIT_RECORD, service, operation, {})
