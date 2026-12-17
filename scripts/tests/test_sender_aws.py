"""The guarded AWS sender, over botocore's stubber (specification 002, task T027).

Research R2, R13 proof 1; FR-001, FR-002, FR-003; SC-004; decision D2; readings B, V
and Y. Nothing here reaches the network: every client is the sender's own, with a
``Stubber`` on it, and the session holds made-up keys and reads no file of the machine.

What these cases ask of ``account_inventory.sender_aws`` (T044):

- ``AwsSender(session=, place=, catalogue=, allowed=, take_id=, log=, key=, sleep=)``;
  ``client(service, region)`` gives the sender's client, for the stubber.
- ``call(service, operation, *, allow_list, region, parameters=None)``: one request;
  ``SendRefused`` before anything leaves, ``places.CloudError`` for an error answer.
- ``permit_state_files(pairs)``: the buckets and keys ``state-files`` lets through.
- ``list_call(entry, region)``: a ``Listing`` (``pages``, ``items``, ``answer``,
  ``truncated``, ``oversized``, ``error``); ``resources(entry, listing)`` the items
  as Resources; ``tag_marks(listing)`` a ``tags`` answer as marks by ARN.
"""

from __future__ import annotations

import datetime
import json
from collections.abc import Iterator
from typing import Any

import botocore.session
import pytest
from botocore.stub import Stubber

from account_inventory import catalogue as catalogue_module
from account_inventory import places, records, sender_aws, store
from tests.conftest import ACCOUNT_ID, MARKER_TAG, PLACES, TREE, load_answers

AWS = PLACES[0]
TAKE = "20261212T000000Z"
KEY = b"k" * 32
LINE_FIELDS = {
    "time",
    "place",
    "region",
    "service",
    "operation",
    "http_method",
    "allow_list",
    "status",
    "page",
}


@pytest.fixture(autouse=True)
def no_machine_aws(monkeypatch: pytest.MonkeyPatch, tmp_path: Any) -> None:
    for name in (
        "AWS_PROFILE",
        "AWS_DEFAULT_PROFILE",
        "AWS_ACCESS_KEY_ID",
        "AWS_SECRET_ACCESS_KEY",
        "AWS_SESSION_TOKEN",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("AWS_CONFIG_FILE", str(tmp_path / "no-config"))
    monkeypatch.setenv("AWS_SHARED_CREDENTIALS_FILE", str(tmp_path / "no-credentials"))
    monkeypatch.setenv("AWS_EC2_METADATA_DISABLED", "true")


@pytest.fixture(scope="module")
def catalogue() -> dict[str, dict[str, Any]]:
    entries = json.loads(
        (catalogue_module.DATA / catalogue_module.AWS_CATALOGUE).read_text(encoding="utf-8")
    )
    return {e["id"]: e for e in entries}


class Made:
    def __init__(self, sender: sender_aws.AwsSender, lines: list[dict[str, Any]]) -> None:
        self.sender = sender
        self.lines = lines

    def stub(self, service: str, region: str = "us-east-2") -> Stubber:
        return Stubber(self.sender.client(service, region))


def _session() -> Any:
    session = botocore.session.Session()
    session.set_credentials("example-access-key-id", "example-secret-not-real")
    return session


@pytest.fixture
def made(catalogue: dict[str, dict[str, Any]]) -> Iterator[Made]:
    lines: list[dict[str, Any]] = []
    clock = iter(datetime.datetime(2026, 12, 12, 0, 0, s, tzinfo=datetime.UTC) for s in range(60))
    sender = sender_aws.AwsSender(
        session=_session(),
        place=AWS,
        catalogue=catalogue,
        allowed={"aws:sqs:ListQueues"},
        take_id=TAKE,
        log=lines.append,
        key=KEY,
        clock=lambda: next(clock),
    )
    yield Made(sender, lines)


def _pages(name: str) -> list[dict[str, Any]]:
    return load_answers("aws", "lists")[name]["pages"]


# ------------------------------------------------------------------ the guard


@pytest.mark.parametrize(
    ("service", "operation", "allow_list", "parameters"),
    [
        (
            "ec2",
            "TerminateInstances",
            "catalogue",
            {"InstanceIds": ["i-0123456789abcdef0"]},
        ),  # a write
        ("ec2", "DescribeInstanceAttribute", "catalogue", None),  # outside the catalogue
        ("s3", "ListBuckets", "catalogue", None),  # would-bill, not allowed
        ("cloudhsm", "DescribeHsm", "catalogue", None),  # not-proven
        ("ecr", "GetAuthorizationToken", "catalogue", None),  # excluded
        ("s3", "ListObjectsV2", "state-files", {"Bucket": "example-state-bucket"}),
        (
            "s3",
            "GetObject",
            "state-files",
            {"Bucket": "elsewhere", "Key": "statefiles/example/aws_ebs.tfstate"},
        ),
        (
            "s3",
            "GetObject",
            "state-files",
            {"Bucket": "example-state-bucket", "Key": "other.tfstate"},
        ),
        ("ec2", "DescribeVolumes", "audit-record", None),
        ("iam", "ListRoles", "session-probe", None),
        ("ec2", "DescribeVolumes", "no-such-list", None),
    ],
)
def test_the_guard_refuses_before_anything_leaves(
    made: Made, service: str, operation: str, allow_list: str, parameters: dict[str, Any] | None
) -> None:
    made.sender.permit_state_files({("example-state-bucket", "statefiles/example/aws_ebs.tfstate")})
    region = "us-east-1" if service in ("s3", "iam") else "us-east-2"
    with made.stub(service, region):  # nothing queued: a request that went out would fail otherwise
        with pytest.raises(sender_aws.SendRefused):
            made.sender.call(
                service, operation, allow_list=allow_list, region=region, parameters=parameters
            )
    assert made.lines == []  # a refused request is not written


def test_a_request_made_on_the_client_directly_has_no_way_out(made: Made) -> None:
    client = made.sender.client("ec2", "us-east-2")
    with Stubber(client) as stub:
        stub.add_response("describe_volumes", {"Volumes": []})
        with pytest.raises(sender_aws.SendRefused):
            client.describe_volumes()
    assert made.lines == []


def test_each_list_lets_through_what_it_holds(made: Made) -> None:
    made.sender.permit_state_files({("example-state-bucket", "statefiles/example/aws_ebs.tfstate")})
    with made.stub("s3", "us-east-2") as stub:
        stub.add_response("get_object", {"ETag": '"0123"'})
        made.sender.call(
            "s3",
            "GetObject",
            allow_list="state-files",
            region="us-east-2",
            parameters={
                "Bucket": "example-state-bucket",
                "Key": "statefiles/example/aws_ebs.tfstate",
            },
        )
    with made.stub("cloudtrail") as stub:
        stub.add_response("lookup_events", {"Events": []})
        made.sender.call(
            "cloudtrail", "LookupEvents", allow_list="audit-record", region="us-east-2"
        )
    with made.stub("sts") as stub:
        stub.add_response(
            "get_caller_identity",
            load_answers("aws", "probes")["caller-identity"]["pages"][0]["response"],
        )
        made.sender.call("sts", "GetCallerIdentity", allow_list="session-probe", region="us-east-2")
    with made.stub("ec2") as stub:
        stub.add_response("describe_volumes", {"Volumes": []})
        made.sender.call("ec2", "DescribeVolumes", allow_list="catalogue", region="us-east-2")
    assert [line["allow_list"] for line in made.lines] == [
        "state-files",
        "audit-record",
        "session-probe",
        "catalogue",
    ]
    # reading Z: a state-file read names the object it read, so that the proof can
    # check it against the records; no other line carries more than the nine fields
    assert {k: made.lines[0][k] for k in ("bucket", "key")} == {
        "bucket": "example-state-bucket",
        "key": "statefiles/example/aws_ebs.tfstate",
    }
    assert set(made.lines[0]) == LINE_FIELDS | {"bucket", "key"}
    assert all(set(line) == LINE_FIELDS for line in made.lines[1:])


def test_a_would_bill_call_allowed_by_name_is_sent(
    made: Made, catalogue: dict[str, dict[str, Any]]
) -> None:
    with made.stub("sqs") as stub:
        stub.add_response(
            "list_queues",
            {"QueueUrls": ["https://sqs.us-east-2.amazonaws.com/111122223333/example"]},
        )
        listing = made.sender.list_call(catalogue["aws:sqs:ListQueues"], "us-east-2")
    assert listing.error is None
    # a list of text: each item is its own identifier
    (queue,) = made.sender.resources(catalogue["aws:sqs:ListQueues"], listing)
    assert queue["identifier"].endswith("/example")


# ------------------------------------------------------------------ answer kinds and paging


def test_resources_reads_every_page_paged_by_the_model(
    made: Made, catalogue: dict[str, dict[str, Any]]
) -> None:
    entry = catalogue["aws:ec2:DescribeInstances"]
    with made.stub("ec2") as stub:
        for page in _pages("describe-instances-several-pages"):
            stub.add_response("describe_instances", page["response"])
        listing = made.sender.list_call(entry, "us-east-2")
    assert listing.pages == 3
    found = made.sender.resources(entry, listing)
    # reading V: each instance is the item, its reservation kept in `other`
    assert {r["kind"] for r in found} == {"aws:ec2:DescribeInstances:Instances"}
    assert "i-0123456789abcdef0" in {r["identifier"] for r in found}
    assert all("ReservationId" in r["other"] for r in found)
    assert [line["page"] for line in made.lines] == [1, 2, 3]


def test_scoped_is_sent_with_its_parameters(
    made: Made, catalogue: dict[str, dict[str, Any]]
) -> None:
    entry = catalogue["aws:ec2:DescribeImages"]
    with made.stub("ec2") as stub:
        stub.add_response("describe_images", {"Images": []}, {"Owners": ["self"]})
        listing = made.sender.list_call(entry, "us-east-2")
    assert listing.error is None


def test_offerings_reads_the_first_page_only(
    made: Made, catalogue: dict[str, dict[str, Any]]
) -> None:
    entry = catalogue["aws:ec2:DescribeInstanceTypes"]
    with made.stub("ec2") as stub:
        stub.add_response(
            "describe_instance_types",
            {"InstanceTypes": [{"InstanceType": "t3.micro"}], "NextToken": "more"},
        )
        listing = made.sender.list_call(entry, "us-east-2")
    assert (listing.pages, listing.items, listing.truncated) == (1, [], False)


def test_tags_reads_every_page_and_gives_marks_never_resources(
    made: Made, catalogue: dict[str, dict[str, Any]]
) -> None:
    entry = catalogue["aws:resourcegroupstaggingapi:GetResources"]
    with made.stub("resourcegroupstaggingapi") as stub:
        for page in _pages("get-resources-several-pages"):
            stub.add_response("get_resources", page["response"])
        listing = made.sender.list_call(entry, "us-east-2")
    assert listing.pages == 3
    marks = made.sender.tag_marks(listing)
    assert marks[f"arn:aws:ec2:us-east-2:{ACCOUNT_ID}:volume/vol-0feedfacecafe0001"] == {
        "owner": MARKER_TAG
    }
    assert entry["answer_kind"] == "tags"


def test_a_setting_is_kept_whole(made: Made, catalogue: dict[str, dict[str, Any]]) -> None:
    entry = catalogue["aws:ec2:GetEbsEncryptionByDefault"]
    with made.stub("ec2") as stub:
        stub.add_response("get_ebs_encryption_by_default", {"EbsEncryptionByDefault": True})
        listing = made.sender.list_call(entry, "us-east-2")
    assert listing.answer == {"EbsEncryptionByDefault": True}
    assert listing.items == []


def test_caller_is_one_request(made: Made, catalogue: dict[str, dict[str, Any]]) -> None:
    entry = catalogue["aws:iam:GetUser"]
    with made.stub("iam", "us-east-1") as stub:
        stub.add_response(
            "get_user",
            {
                "User": {
                    "Path": "/",
                    "UserName": "pat",
                    "UserId": "AIDAEXAMPLE00000001",
                    "Arn": f"arn:aws:iam::{ACCOUNT_ID}:user/pat",
                    "CreateDate": datetime.datetime(2026, 1, 1),
                }
            },
        )
        listing = made.sender.list_call(entry, "global")
    assert listing.pages == 1
    assert len(made.lines) == 1
    assert made.lines[0]["region"] == "global"


def test_paging_by_the_token_where_the_model_has_none(
    made: Made, catalogue: dict[str, dict[str, Any]]
) -> None:
    entry = catalogue["aws:amplifybackend:ListS3Buckets"]
    assert entry["paging"] == "token"
    with made.stub("amplifybackend") as stub:
        stub.add_response("list_s3_buckets", {"Buckets": [{"Name": "one"}], "NextToken": "t1"})
        stub.add_response("list_s3_buckets", {"Buckets": [{"Name": "two"}]}, {"NextToken": "t1"})
        listing = made.sender.list_call(entry, "us-east-2")
    assert listing.pages == 2
    assert {r["identifier"] for r in made.sender.resources(entry, listing)} == {"one", "two"}


def test_more_that_cannot_be_followed_is_truncated(
    made: Made, catalogue: dict[str, dict[str, Any]]
) -> None:
    entry = catalogue["aws:iam:ListRoles"]
    with made.stub("iam", "us-east-1") as stub:
        stub.add_response("list_roles", _pages("list-roles-truncated")[0]["response"])
        listing = made.sender.list_call(entry, "global")
    assert listing.truncated is True
    assert listing.items == []  # a partial answer is never taken for a whole one


def test_a_token_that_repeats_is_truncated(
    made: Made, catalogue: dict[str, dict[str, Any]]
) -> None:
    entry = catalogue["aws:amplifybackend:ListS3Buckets"]
    with made.stub("amplifybackend") as stub:
        stub.add_response("list_s3_buckets", {"Buckets": [], "NextToken": "same"})
        stub.add_response("list_s3_buckets", {"Buckets": [], "NextToken": "same"})
        listing = made.sender.list_call(entry, "us-east-2")
    assert listing.truncated is True


def test_the_size_tripwire_stops_and_keeps_nothing(
    made: Made, catalogue: dict[str, dict[str, Any]]
) -> None:
    entry = catalogue["aws:ec2:DescribeVolumes"]
    volumes = [{"VolumeId": f"vol-{n:017x}", "Size": 1} for n in range(10_001)]
    with made.stub("ec2") as stub:
        stub.add_response("describe_volumes", {"Volumes": volumes})
        listing = made.sender.list_call(entry, "us-east-2")
    assert listing.oversized is True
    assert listing.items == []


def test_an_error_answer_is_handed_back(made: Made, catalogue: dict[str, dict[str, Any]]) -> None:
    entry = catalogue["aws:ec2:DescribeVolumes"]
    with made.stub("ec2") as stub:
        stub.add_client_error("describe_volumes", "UnauthorizedOperation", "synthetic", 403)
        listing = made.sender.list_call(entry, "us-east-2")
    assert isinstance(listing.error, places.CloudError)
    assert (listing.error.code, listing.error.http_status) == ("UnauthorizedOperation", 403)
    assert made.lines[0]["status"] == 403


def test_a_throttled_page_is_tried_again_then_handed_back(
    made: Made, catalogue: dict[str, dict[str, Any]]
) -> None:
    entry = catalogue["aws:ec2:DescribeVolumes"]
    with made.stub("ec2") as stub:
        for _ in range(sender_aws.MAX_ATTEMPTS):
            stub.add_client_error("describe_volumes", "ThrottlingException", "Rate exceeded", 400)
        listing = made.sender.list_call(entry, "us-east-2")
    assert listing.error is not None and listing.error.code == "ThrottlingException"
    assert listing.retries_spent is True
    assert listing.attempts == sender_aws.MAX_ATTEMPTS
    assert len(made.lines) == sender_aws.MAX_ATTEMPTS  # each request is one line


# ------------------------------------------------------------------ digests and lines


def test_sensitive_values_are_keyed_digests(
    made: Made, catalogue: dict[str, dict[str, Any]]
) -> None:
    entry = catalogue["aws:lambda:ListFunctions"]
    function = {
        "FunctionName": "example-fn",
        "FunctionArn": f"arn:aws:lambda:us-east-2:{ACCOUNT_ID}:function:example-fn",
        "Environment": {"Variables": {"API_URL": "value-that-must-not-be-written"}},
    }
    with made.stub("lambda") as stub:
        stub.add_response("list_functions", {"Functions": [function]})
        listing = made.sender.list_call(entry, "us-east-2")
    (fn,) = made.sender.resources(entry, listing)
    text = json.dumps(fn)
    assert "value-that-must-not-be-written" not in text
    digest = fn["other"]["Environment"]["Variables"]
    assert str(digest).startswith("digest:")
    assert digest == sender_aws.keyed_digest(KEY, {"API_URL": "value-that-must-not-be-written"})
    assert fn["identifier"] == function["FunctionArn"]


def test_a_member_named_on_the_short_list_is_a_digest() -> None:
    safe = sender_aws.redact(
        {"UserData": "c2VjcmV0", "Name": "x", "Inner": {"DbPassword": "p"}}, None, KEY
    )
    assert safe["Name"] == "x"
    assert str(safe["UserData"]).startswith("digest:")
    assert str(safe["Inner"]["DbPassword"]).startswith("digest:")
    assert safe["UserData"] == sender_aws.redact({"UserData": "c2VjcmV0"}, None, KEY)["UserData"]


def test_each_request_is_one_line_with_the_take_in_its_user_agent(
    made: Made, catalogue: dict[str, dict[str, Any]]
) -> None:
    client = made.sender.client("ec2", "us-east-2")
    assert TAKE in client.meta.config.user_agent_extra
    with Stubber(client) as stub:
        stub.add_response("describe_volumes", _pages("describe-volumes-one-page")[0]["response"])
        made.sender.list_call(catalogue["aws:ec2:DescribeVolumes"], "us-east-2")
    (line,) = made.lines
    assert set(line) == LINE_FIELDS
    assert line == {
        "time": "2026-12-12T00:00:00Z",
        "place": AWS,
        "region": "us-east-2",
        "service": "ec2",
        "operation": "DescribeVolumes",
        "http_method": "POST",
        "allow_list": "catalogue",
        "status": 200,
        "page": 1,
    }
    assert "vol-0feedfacecafe0001" not in json.dumps(line)


@pytest.mark.parametrize(
    ("item", "member", "identity", "expected", "flagged"),
    [
        (
            {"Arn": "arn:aws:iam::111122223333:role/x", "RoleName": "x"},
            "Roles",
            None,
            "arn:aws:iam::111122223333:role/x",
            False,
        ),
        ({"VolumeId": "vol-1", "Size": 1}, "Volumes", "Size", "1", False),
        ({"VolumeId": "vol-1", "Size": 1}, "Volumes", None, "vol-1", False),
        ("https://example.invalid/q", "QueueUrls", None, "https://example.invalid/q", False),
        ({"AttributeName": "x", "AttributeValues": []}, "AccountAttributes", None, None, True),
    ],
)
def test_an_items_identifier(
    item: Any, member: str, identity: str | None, expected: str | None, flagged: bool
) -> None:
    identifier, is_digest = sender_aws.identifier_of(item, member, identity, KEY)
    assert is_digest is flagged
    if expected is not None:
        assert identifier == expected
    else:
        assert identifier.startswith("digest:")


# ====================================== botocore's own requests inside a call (T090)
#
# A real client with endpoint discovery left on, as a take makes it; not the Stubber,
# which answers before the request is built. Every request is answered by a
# ``before-send`` handler of the case, so nothing leaves the machine; each one that
# reached it is noted.


class _Body:
    def __init__(self, data: bytes) -> None:
        self.data = data

    def stream(self, **_: Any) -> Iterator[bytes]:
        yield self.data


def _answering(client: Any, answers: dict[str, dict[str, Any]], sent: list[str]) -> None:
    from botocore.awsrequest import AWSResponse

    def answer(request: Any, **_: Any) -> Any:
        target = str(request.headers.get("X-Amz-Target", b""), "utf-8").rsplit(".", 1)[-1]
        sent.append(target)
        body = json.dumps(answers[target]).encode("utf-8")
        return AWSResponse(request.url, 200, {"Content-Type": "application/x-amz-json-1.0"},
                           _Body(body))  # fmt: skip

    client.meta.events.register_first("before-send", answer)


DISCOVERED = {
    "DescribeEndpoints": {
        "Endpoints": [
            {
                "Address": "ingest-cell1.timestream.us-east-2.amazonaws.com",
                "CachePeriodInMinutes": 1440,
            }
        ]  # fmt: skip
    },
    "ListDatabases": {"Databases": []},
}


def test_botocores_endpoint_discovery_passes_as_a_catalogue_call(made: Made) -> None:
    client = made.sender.client("timestream-write", "us-east-2")
    sent: list[str] = []
    _answering(client, DISCOVERED, sent)
    answer = made.sender.call(
        "timestream-write", "ListDatabases", allow_list="catalogue", region="us-east-2"
    )
    assert answer == {"Databases": []}
    assert sent == ["DescribeEndpoints", "ListDatabases"]
    # each request that left is its own line, on the catalogue's list
    assert [(x["operation"], x["allow_list"], x["status"]) for x in made.lines] == [
        ("DescribeEndpoints", "catalogue", 200),
        ("ListDatabases", "catalogue", 200),
    ]


def test_each_access_key_a_request_was_signed_with_is_kept(made: Made) -> None:
    # T146: the proof asks the audit record by these; a sign-in renewed during a take
    # signs with another key, on the clients already made
    _answering(made.sender.client("timestream-write", "us-east-2"), DISCOVERED, [])
    ask = ("timestream-write", "ListDatabases")
    made.sender.call(*ask, allow_list="catalogue", region="us-east-2")
    made.sender.session.set_credentials("example-renewed-key-id", "example-secret-not-real")
    signer = made.sender.client("timestream-write", "us-east-2")._request_signer
    signer._credentials = made.sender.session.get_credentials()
    made.sender.call(*ask, allow_list="catalogue", region="us-east-2")
    assert made.sender.access_keys == {"example-access-key-id", "example-renewed-key-id"}


def test_a_refused_request_inside_a_call_is_that_calls_outcome(
    catalogue: dict[str, dict[str, Any]],
) -> None:
    lines: list[dict[str, Any]] = []
    shut = {**catalogue, "aws:timestream-write:DescribeEndpoints": {
        **catalogue["aws:timestream-write:DescribeEndpoints"], "send": "no"}}  # fmt: skip
    sender = sender_aws.AwsSender(
        session=_session(), place=AWS, catalogue=shut, take_id=TAKE, log=lines.append, key=KEY
    )
    sent: list[str] = []
    _answering(sender.client("timestream-write", "us-east-2"), DISCOVERED, sent)
    listing = sender.list_call(catalogue["aws:timestream-write:ListDatabases"], "us-east-2")
    assert listing.error is not None and listing.error.code == sender_aws.NESTED_REFUSED
    assert sent == [] and lines == []  # nothing left; no line for what was not sent
    verdict = sender.table.judge("aws", sender_aws.answer_of(listing.error))
    assert (verdict.kind, verdict.outcome) == ("final", "unread")


def test_a_profile_that_is_not_there_is_no_session(
    catalogue: dict[str, dict[str, Any]],
) -> None:
    # T099: the client cannot be made (ProfileNotFound); that is a CloudError, so
    # the probe refuses `no session: aws` (exit 7), never a fault. The machine's
    # AWS config is out of reach (the autouse fixture points it at nothing).
    lines: list[dict[str, Any]] = []
    sender = sender_aws.AwsSender(
        session=botocore.session.Session(profile="example-no-such-profile"),
        place=AWS,
        catalogue=catalogue,
        take_id=TAKE,
        log=lines.append,
        key=KEY,
    )
    with pytest.raises(places.CloudError) as failed:
        sender.call(
            "sts", "GetCallerIdentity", allow_list=sender_aws.SESSION_PROBE, region="global"
        )
    assert failed.value.code == "ProfileNotFound" and lines == []
    place = next(p for p in places.read_places(TREE) if p.cloud == "aws")
    with pytest.raises(store.Refusal) as refused:
        places.probe_aws(lambda: sender, place)
    assert (refused.value.code, refused.value.sentence) == (7, "no session: aws")


# ------------------------------------------------------------------ T164: terminated

OLD_GENERATION = "i-0fedcba9876543210"  # the fixture tree's history: a closed generation
CURRENT = "i-0123456789abcdef0"  # the fixture tree's current generation


def _instances(*states: tuple[str, str]) -> dict[str, Any]:
    """A DescribeInstances answer: one reservation, an instance per (id, state)."""
    code = {"pending": 0, "running": 16, "shutting-down": 32, "terminated": 48,
            "stopping": 64, "stopped": 80}  # fmt: skip
    return {
        "Reservations": [
            {
                "ReservationId": "r-0123456789abcdef0",
                "OwnerId": ACCOUNT_ID,
                "Instances": [
                    {
                        "InstanceId": identifier,
                        "State": {"Code": code[state], "Name": state},
                        "Tags": [{"Key": "csis_config", "Value": MARKER_TAG}],
                    }
                    for identifier, state in states
                ],
            }
        ]
    }


def _listed(made: Made, catalogue: dict[str, dict[str, Any]], answer: dict[str, Any]) -> Any:
    entry = catalogue["aws:ec2:DescribeInstances"]
    with made.stub("ec2") as stub:
        stub.add_response("describe_instances", answer)
        listing = made.sender.list_call(entry, "us-east-2")
    return listing, made.sender.resources(entry, listing)


def test_an_instance_already_terminated_is_no_resource(
    made: Made, catalogue: dict[str, dict[str, Any]]
) -> None:
    # T164: AWS lists a terminated instance for about an hour after; it is gone, so it
    # is no resource. Every other state stays: a stopped machine still bills for its
    # volumes, and one shutting down may hang.
    others = ("pending", "running", "shutting-down", "stopping", "stopped")
    ids = [f"i-0aaaaaaaaaaaaaaa{n}" for n in range(len(others))]
    listing, found = _listed(
        made, catalogue, _instances((OLD_GENERATION, "terminated"), *zip(ids, others, strict=True))
    )
    assert len(listing.items) == len(others) + 1  # the answer itself is kept whole
    assert sorted(r["identifier"] for r in found) == sorted(ids)


def test_a_region_whose_only_instance_is_terminated_is_still_answered(
    made: Made, catalogue: dict[str, dict[str, Any]]
) -> None:
    listing, found = _listed(made, catalogue, _instances((OLD_GENERATION, "terminated")))
    assert listing.error is None and listing.pages == 1 and len(listing.items) == 1
    assert found == []


def _linked(found: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    tree = records.Records(
        meta_state=records.read_meta_state(TREE, places.read_places(TREE)),
        state_files=[],
        resources=[],
        unread=[],
    )
    linked, _, findings = records.link(found, tree, {"aws:ec2:DescribeInstances"}, mark=MARKER_TAG)
    return linked, findings


def test_an_upgraded_machine_still_listed_as_terminated_asks_nothing(
    made: Made, catalogue: dict[str, dict[str, Any]]
) -> None:
    # The old generation, marked and named in the record's history, is not in the take,
    # so nothing proposes it; the current one is joined by its record
    _, found = _listed(
        made, catalogue, _instances((OLD_GENERATION, "terminated"), (CURRENT, "running"))
    )
    linked, findings = _linked(found)
    assert [r["identifier"] for r in linked] == [CURRENT]
    assert str(linked[0]["record_ref"]).endswith("(made)")
    assert findings == []


def test_a_recorded_instance_terminated_outside_the_system_is_not_found_at_once(
    made: Made, catalogue: dict[str, dict[str, Any]]
) -> None:
    _, found = _listed(made, catalogue, _instances((CURRENT, "terminated")))
    _, findings = _linked(found)
    assert [(f["value"], f["reason"], f["listed_by"]) for f in findings] == [
        (CURRENT, "recorded-not-found", "aws:ec2:DescribeInstances")
    ]
