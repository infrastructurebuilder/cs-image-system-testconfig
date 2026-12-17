"""The GET-only Google Cloud sender, over a fake transport (specification 002, T028).

Research R3, R4; FR-001, FR-002; SC-004; reading Y. The transport is a fake that
answers from ``fixtures/answers/gcp/`` by URL and records every request.

What these cases ask of ``account_inventory.sender_gcp`` (T045):

- ``GcpSender(transport=, place=, project=, take_id=, log=, key=)``;
  ``request(method, url, ...)`` refuses all but GET; ``get(url, ...)``.
- ``list_call(entry, where=None)``: a ``Listing``; ``resources(entry, listing)``.
- ``url_of(document, method, project, where)``: the widest method's URL.

And of the real transport, ``AuthTransport`` (T112), with nothing sent: every send
of the ``requests`` library is replaced by a fake that records it.

- The sign-in is the access token in ``GOOGLE_OAUTH_ACCESS_TOKEN`` when the
  environment has that variable, and then ``google-auth``'s default sign-in is not
  read; without the variable it is the default sign-in.
- The variable set and blank is ``CloudError("NoToken")``: what was to make the
  token failed, and the default sign-in is not read in its place.
- The token is used as it stands: when Google answers 401 nothing is asked of
  Google's sign-in service, and the answer is ``CloudError("RefreshError")``.
- ``AuthTransport.sign_in`` and ``GcpSender.sign_in`` name which of the two it is.
"""

from __future__ import annotations

import io
import json
import re
from typing import Any

import pytest
import requests
import requests.adapters

from account_inventory import catalogue as catalogue_module
from account_inventory import outcomes, sender_aws, sender_gcp
from account_inventory.places import CloudError
from tests.conftest import MARKER_NAME, MARKER_TAG, PLACES, PROJECT_ID, load_answers

GCP = PLACES[1]
TAKE = "20261212T000000Z"
KEY = b"k" * 32


class FakeTransport:
    def __init__(self, *names: str, cloud_file: str = "lists") -> None:
        answers = load_answers("gcp", cloud_file)
        self.pages: dict[str, list[dict[str, Any]]] = {}
        self.repeat: set[str] = set()
        for name in names:
            entry = answers[name]
            self.pages.setdefault(entry["url"], []).extend(entry["pages"])
            if entry.get("repeat_last"):
                self.repeat.add(entry["url"])
        self.requests: list[tuple[str, dict[str, Any], dict[str, str]]] = []

    def get(self, url: str, *, params: Any, headers: Any) -> tuple[int, Any]:
        self.requests.append((url, dict(params), dict(headers)))
        queue = self.pages[url]
        page = queue[0] if (url in self.repeat and len(queue) == 1) else queue.pop(0)
        return page["status"], page["body"]


@pytest.fixture(scope="module")
def catalogue() -> dict[str, dict[str, Any]]:
    entries = json.loads(
        (catalogue_module.DATA / catalogue_module.GCP_CATALOGUE).read_text(encoding="utf-8")
    )
    return {e["id"]: e for e in entries}


def _sender(transport: FakeTransport, lines: list[dict[str, Any]]) -> sender_gcp.GcpSender:
    return sender_gcp.GcpSender(
        transport=transport, place=GCP, project=PROJECT_ID, take_id=TAKE, log=lines.append, key=KEY
    )


@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE", "post"])
def test_it_sends_get_and_nothing_else(method: str) -> None:
    transport = FakeTransport()
    lines: list[dict[str, Any]] = []
    with pytest.raises(sender_aws.SendRefused):
        _sender(transport, lines).request(
            method,
            "https://serviceusage.googleapis.com/v1/projects/111111111111/services/compute.googleapis.com:enable",
            params={},
            api="serviceusage.v1",
            method_id="serviceusage.services.enable",
            region="global",
        )
    assert transport.requests == []
    assert lines == []


def test_the_aggregated_list_is_the_widest_and_carries_the_quota_project(
    catalogue: dict[str, dict[str, Any]],
) -> None:
    transport = FakeTransport("disks-aggregated-one-page")
    lines: list[dict[str, Any]] = []
    sender = _sender(transport, lines)
    entry = catalogue["gcp:compute.v1:compute.disks.aggregatedList"]
    listing = sender.list_call(entry)
    url, _, headers = transport.requests[0]
    assert (
        url == "https://compute.googleapis.com/compute/v1/projects/example-project/aggregated/disks"
    )
    assert headers["x-goog-user-project"] == PROJECT_ID
    assert TAKE in headers["User-Agent"]
    (disk, *_) = sender.resources(entry, listing)
    assert disk["kind"] == "gcp:compute.v1:compute.disks.aggregatedList:disks"
    assert disk["region"] == "us-east1-b"
    assert disk["name"] == MARKER_NAME
    assert MARKER_TAG in disk["marks"].values()  # labels are read as marks


def test_a_location_call_takes_the_wildcard(catalogue: dict[str, dict[str, Any]]) -> None:
    transport = FakeTransport("filestore-unreachable")
    sender = _sender(transport, [])
    listing = sender.list_call(catalogue["gcp:file.v1:file.projects.locations.instances.list"], "-")
    assert (
        transport.requests[0][0]
        == "https://file.googleapis.com/v1/projects/example-project/locations/-/instances"
    )
    # the locations it could not reach are left unread
    assert listing.unreachable == ["projects/example-project/locations/europe-west9-a"]
    (share,) = sender.resources(
        catalogue["gcp:file.v1:file.projects.locations.instances.list"], listing
    )
    assert (
        share["identifier"]
        == "projects/example-project/locations/us-east1-b/instances/example-share"
    )
    assert share["region"] == "us-east1-b"


def test_paging_by_the_page_token(catalogue: dict[str, dict[str, Any]]) -> None:
    transport = FakeTransport("firewalls-several-pages")
    lines: list[dict[str, Any]] = []
    listing = _sender(transport, lines).list_call(
        catalogue["gcp:compute.v1:compute.firewalls.list"]
    )
    assert listing.pages == 3
    assert len(listing.items) == 3
    assert [line["page"] for line in lines] == [1, 2, 3]
    assert "pageToken" not in transport.requests[0][1]
    assert transport.requests[1][1]["pageToken"]


def test_a_list_that_cannot_be_read_to_its_end_is_truncated(
    catalogue: dict[str, dict[str, Any]],
) -> None:
    transport = FakeTransport("images-truncated")
    listing = _sender(transport, []).list_call(catalogue["gcp:compute.v1:compute.images.list"])
    assert listing.truncated is True
    assert listing.items == []


def test_the_tripwire_holds(catalogue: dict[str, dict[str, Any]]) -> None:
    transport = FakeTransport()
    url = "https://compute.googleapis.com/compute/v1/projects/example-project/global/images"
    transport.pages[url] = [
        {"status": 200, "body": {"items": [{"name": f"i{n}"} for n in range(10_001)]}}
    ]
    listing = _sender(transport, []).list_call(catalogue["gcp:compute.v1:compute.images.list"])
    assert listing.oversized is True
    assert listing.items == []


def test_a_throttled_list_is_retried_then_handed_back(catalogue: dict[str, dict[str, Any]]) -> None:
    transport = FakeTransport("disks-throttled")
    listing = _sender(transport, []).list_call(
        catalogue["gcp:compute.v1:compute.disks.aggregatedList"]
    )
    assert listing.retries_spent is True
    assert listing.cloud_answer is not None and listing.cloud_answer["status"] == 429
    assert len(transport.requests) == sender_aws.MAX_ATTEMPTS


def test_a_secret_named_member_is_a_keyed_digest(catalogue: dict[str, dict[str, Any]]) -> None:
    transport = FakeTransport()
    url = "https://compute.googleapis.com/compute/v1/projects/example-project/global/images"
    transport.pages[url] = [
        {
            "status": 200,
            "body": {
                "items": [
                    {"name": "img", "selfLink": f"{url}/img", "rawDiskSecret": "must-not-appear"}
                ]
            },
        }
    ]
    sender = _sender(transport, [])
    entry = catalogue["gcp:compute.v1:compute.images.list"]
    (image,) = sender.resources(entry, sender.list_call(entry))
    assert "must-not-appear" not in json.dumps(image)
    assert image["identifier"] == f"{url}/img"


def test_a_call_sent_to_the_location_global_asks_for_that_location(
    catalogue: dict[str, dict[str, Any]],
) -> None:
    # T114: IAM refuses the wildcard `-` for the workload identity pools and has the
    # one location `global`; the committed entry names it and the sweep sends it there
    entry = catalogue["gcp:iam.v1:iam.projects.locations.workloadIdentityPools.list"]
    assert entry["location"] == "global"
    transport = FakeTransport()
    url = (
        "https://iam.googleapis.com/v1/projects/example-project/locations/global"
        "/workloadIdentityPools"
    )
    name = "projects/111111111111/locations/global/workloadIdentityPools/example-pool"
    transport.pages[url] = [
        {"status": 200, "body": {"workloadIdentityPools": [{"name": name, "state": "ACTIVE"}]}}
    ]
    lines: list[dict[str, Any]] = []
    sender = _sender(transport, lines)
    listing = sender.list_call(entry, where=entry["location"])
    (pool,) = sender.resources(entry, listing)
    assert [request[0] for request in transport.requests] == [url]
    assert pool["identifier"] == name
    assert pool["region"] == "global"
    assert [line["http_method"] for line in lines] == ["GET"]


def test_every_request_is_one_get_line_the_probe_too() -> None:
    transport = FakeTransport("enabled-services", cloud_file="probes")
    lines: list[dict[str, Any]] = []
    sender = _sender(transport, lines)
    url = "https://serviceusage.googleapis.com/v1/projects/111111111111/services?filter=state:ENABLED&pageSize=200"
    status, _ = sender.get(
        url, params={}, api="serviceusage.v1", method="serviceusage.services.list", region="global"
    )
    assert status == 200
    (line,) = lines
    assert line["http_method"] == "GET"
    assert line["allow_list"] == "get"
    assert set(line) == {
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
    assert line["status"] == 200


# ----------------------------------------------------- the real transport (T112)

SERVICES = "https://serviceusage.googleapis.com/v1/projects/111111111111/services"
MADE_UP_TOKEN = "not-a-real-token"


class Sends:
    """Every send of the ``requests`` library, recorded and answered here: nothing
    leaves the machine, and a request to Google's sign-in service would be seen."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch, status: int, body: Any) -> None:
        self.sent: list[requests.PreparedRequest] = []
        self.status = status
        self.body = body
        sends = self

        def send(
            adapter: requests.adapters.HTTPAdapter,
            request: requests.PreparedRequest,
            **kwargs: Any,
        ) -> requests.Response:
            sends.sent.append(request)
            answer = requests.Response()
            answer.status_code = sends.status
            answer.headers["Content-Type"] = "application/json"
            answer.raw = io.BytesIO(json.dumps(sends.body).encode("utf-8"))
            answer.request = request
            answer.url = str(request.url)
            return answer

        monkeypatch.setattr(requests.adapters.HTTPAdapter, "send", send)


def _no_default_sign_in(monkeypatch: pytest.MonkeyPatch) -> None:
    import google.auth

    def default(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("the default sign-in was read")

    monkeypatch.setattr(google.auth, "default", default)


def test_the_token_in_the_environment_is_the_sign_in(monkeypatch: pytest.MonkeyPatch) -> None:
    _no_default_sign_in(monkeypatch)
    sends = Sends(monkeypatch, 200, {"services": []})
    transport = sender_gcp.AuthTransport(environ={sender_gcp.TOKEN_VARIABLE: f" {MADE_UP_TOKEN}\n"})
    assert sender_gcp.TOKEN_VARIABLE == "GOOGLE_OAUTH_ACCESS_TOKEN"
    assert transport.sign_in == "the token in GOOGLE_OAUTH_ACCESS_TOKEN"
    answer = transport.get(
        SERVICES, params={"pageSize": 200}, headers={"x-goog-user-project": PROJECT_ID}
    )
    assert answer == (200, {"services": []})
    (request,) = sends.sent
    assert request.method == "GET"
    assert str(request.url).startswith(SERVICES)
    assert request.headers["authorization"] == f"Bearer {MADE_UP_TOKEN}"
    assert request.headers["x-goog-user-project"] == PROJECT_ID


def test_the_token_is_read_from_the_process_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    _no_default_sign_in(monkeypatch)
    monkeypatch.setenv(sender_gcp.TOKEN_VARIABLE, MADE_UP_TOKEN)
    assert sender_gcp.AuthTransport().sign_in == sender_gcp.TOKEN_SIGN_IN


def test_a_token_google_stops_taking_is_an_ended_sign_in_and_nothing_renews_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _no_default_sign_in(monkeypatch)
    sends = Sends(monkeypatch, 401, {"error": {"code": 401, "status": "UNAUTHENTICATED"}})
    transport = sender_gcp.AuthTransport(environ={sender_gcp.TOKEN_VARIABLE: MADE_UP_TOKEN})
    with pytest.raises(CloudError) as ended:
        transport.get(SERVICES, params={}, headers={})
    assert ended.value.code == "RefreshError"
    assert [request.method for request in sends.sent] == ["GET"]
    assert all(str(request.url).startswith(SERVICES) for request in sends.sent)


@pytest.mark.parametrize("blank", ["", "  ", "\n"])
def test_the_variable_set_and_blank_is_no_sign_in_not_the_default_one(
    monkeypatch: pytest.MonkeyPatch, blank: str
) -> None:
    """``VARIABLE="$(a command that failed)" scripts/inventory take`` hands the script a
    blank variable: the take must stop there, not read with another sign-in."""
    _no_default_sign_in(monkeypatch)
    sends = Sends(monkeypatch, 200, {})
    with pytest.raises(CloudError) as missing:
        sender_gcp.AuthTransport(environ={sender_gcp.TOKEN_VARIABLE: blank})
    assert missing.value.code == "NoToken"
    assert sends.sent == []


def test_without_the_variable_the_sign_in_is_the_default_one(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import google.auth
    from google.auth.credentials import AnonymousCredentials

    asked: list[Any] = []

    def default(*args: Any, **kwargs: Any) -> Any:
        asked.append(kwargs.get("scopes"))
        return AnonymousCredentials(), None

    monkeypatch.setattr(google.auth, "default", default)
    transport = sender_gcp.AuthTransport(environ={})
    assert transport.sign_in == "the application-default sign-in"
    assert asked == [list(sender_gcp.AuthTransport.SCOPES)]


def test_no_token_and_no_default_sign_in_is_no_sign_in(monkeypatch: pytest.MonkeyPatch) -> None:
    import google.auth
    from google.auth.exceptions import DefaultCredentialsError

    def default(*args: Any, **kwargs: Any) -> Any:
        raise DefaultCredentialsError("none")

    monkeypatch.setattr(google.auth, "default", default)
    with pytest.raises(CloudError) as missing:
        sender_gcp.AuthTransport(environ={})
    assert missing.value.code == "DefaultCredentialsError"


def test_the_sender_names_its_transports_sign_in() -> None:
    quiet = FakeTransport("enabled-services", cloud_file="probes")
    assert _sender(quiet, []).sign_in is None

    class Named(FakeTransport):
        sign_in = sender_gcp.TOKEN_SIGN_IN

    named = Named("enabled-services", cloud_file="probes")
    assert _sender(named, []).sign_in == "the token in GOOGLE_OAUTH_ACCESS_TOKEN"


# T143: what Google says it could not reach is read from every field that says it, so
# that a partial answer is never taken for a whole one (FR-002; research R4).

INSTANCES = "gcp:compute.v1:compute.instances.aggregatedList"


def _listed(catalogue: dict[str, dict[str, Any]], call: str, body: Any) -> Any:
    """What ``list_call`` gives for a first page of this body."""

    class One:
        def get(self, url: str, *, params: Any, headers: Any) -> tuple[int, Any]:
            return 200, body

    where = "-" if catalogue[call]["scope"] == "location" else None
    return _sender(One(), []).list_call(catalogue[call], where)  # type: ignore[arg-type]


_BASE = "projects/example-project"


@pytest.mark.parametrize(
    ("call", "body", "named"),
    [
        (INSTANCES, {"unreachables": [f"{_BASE}/zones/us-east1-b"]}, ["us-east1-b"]),
        ("gcp:apigateway.v1:apigateway.projects.locations.apis.list",
         {"unreachableLocations": [f"{_BASE}/locations/us-east1"]}, ["us-east1"]),
        ("gcp:container.v1:container.projects.locations.clusters.list",
         {"missingZones": ["us-east1-b", "us-east1-c"]}, ["us-east1-b", "us-east1-c"]),
        ("gcp:bigtableadmin.v2:bigtableadmin.projects.instances.list",
         {"failedLocations": [f"{_BASE}/locations/us-east1-b"]}, ["us-east1-b"]),
        ("gcp:dataflow.v1b3:dataflow.projects.jobs.list",
         {"failedLocation": [{"name": "us-east1"}]}, ["us-east1"]),
        ("gcp:sqladmin.v1:sql.instances.list",
         {"warnings": [{"code": "REGION_UNREACHABLE", "region": "us-east1"},
                       {"code": "MAX_RESULTS_EXCEEDS_LIMIT"}]}, ["us-east1"]),
        (INSTANCES,
         {"items": {"zones/us-east1-b": {"warning": {"code": "UNREACHABLE"}},
                    "zones/us-east1-c": {"warning": {"code": "NO_RESULTS_ON_PAGE"}}}},
         ["us-east1-b"]),
        ("gcp:compute.v1:compute.firewalls.list", {"warning": {"code": "UNREACHABLE"}},
         ["global"]),
        ("gcp:compute.v1:compute.firewalls.list", {"warning": {"code": "PARTIAL_SUCCESS"}},
         ["global"]),
        ("gcp:cloudprofiler.v2:cloudprofiler.projects.profiles.list", {"skippedProfiles": 2},
         ["global"]),
        # a resource's path names the place it is in, not itself
        ("gcp:file.v1:file.projects.locations.instances.list",
         {"unreachable": [f"{_BASE}/locations/us-east1/instances/share"]}, ["us-east1"]),
        # nothing was left out
        ("gcp:compute.v1:compute.firewalls.list", {"warning": {"code": "NO_RESULTS_ON_PAGE"}}, []),
        ("gcp:cloudprofiler.v2:cloudprofiler.projects.profiles.list", {"skippedProfiles": 0}, []),
        (INSTANCES, {"items": {}, "unreachables": []}, []),
    ],
)  # fmt: skip
def test_each_place_google_names_as_not_read_is_left_unread(
    catalogue: dict[str, dict[str, Any]], call: str, body: dict[str, Any], named: list[str]
) -> None:
    listing = _listed(catalogue, call, body)
    assert listing.error is None
    assert [outcomes.place_named(u) for u in listing.unreachable] == named


def test_a_placeholder_for_a_location_is_no_resource(
    catalogue: dict[str, dict[str, Any]],
) -> None:
    # Memorystore names a location it could not read by an item in the list itself
    call = "gcp:redis.v1:redis.projects.locations.instances.list"
    real = {"name": f"{_BASE}/locations/us-west1/instances/cache", "state": "READY"}
    body = {"instances": [{"name": f"{_BASE}/locations/us-east1/instances/-", "state": "ERROR"},
                          real]}  # fmt: skip
    listing = _listed(catalogue, call, body)
    assert [outcomes.place_named(u) for u in listing.unreachable] == ["us-east1"]
    assert [i["__item"] for i in listing.items] == [real]


def _said(text: str) -> bool:
    return bool(re.search(
        r"could not be (reached|retrieved)|unreachable|unavailable|failed to respond|"
        r"may be missing those|were skipped",
        " ".join(text.split()), re.IGNORECASE,
    ))  # fmt: skip


def test_the_fields_are_those_of_the_pinned_descriptions(
    catalogue: dict[str, dict[str, Any]],
) -> None:
    # every field of a list answer whose name or description tells of something that was
    # not read is one the sender reads; a new one in a later description is seen here
    descriptions = sender_gcp.Descriptions()
    known = {*outcomes.UNREACHED, outcomes.SKIPPED, "warning", "warnings"}
    found: set[str] = set()
    for entry in catalogue.values():
        if entry["send"] == "excluded":
            continue
        _, api, method_id = str(entry["id"]).split(":", 2)
        document, method = descriptions.method(api, method_id)
        answer = document["schemas"].get((method.get("response") or {}).get("$ref"), {})
        for name, field in (answer.get("properties") or {}).items():
            told = _said(str(field.get("description") or "")) and name != entry["items_at"]
            if told or re.search(r"unreach|missing|failed|skipped|^warnings?$", name):
                assert name in known, (entry["id"], name)
                found.add(name)
    assert found == known
    scope = descriptions.method("compute.v1", "compute.instances.aggregatedList")[0]["schemas"][
        "InstancesScopedList"
    ]
    codes = scope["properties"]["warning"]["properties"]["code"]
    said = dict(zip(codes["enum"], codes["enumDescriptions"], strict=True))
    partial = re.compile(r"cannot be reached|may be missing|can't be retrieved")
    assert {c for c, text in said.items() if partial.search(text)} == outcomes.PARTIAL


@pytest.mark.parametrize("body", [None, [], "a page", 7])
def test_a_success_whose_body_is_no_object_is_an_unknown_answer(
    catalogue: dict[str, dict[str, Any]], body: Any
) -> None:
    listing = _listed(catalogue, "gcp:compute.v1:compute.firewalls.list", body)
    assert listing.error is not None and listing.items == []
    verdict = outcomes.load_table().judge("gcp", listing.cloud_answer)
    assert (verdict.kind, verdict.outcome, verdict.reason) == ("final", "unread", "unknown-answer")


def test_a_later_page_that_is_no_object_truncates_the_list(
    catalogue: dict[str, dict[str, Any]],
) -> None:
    transport = FakeTransport()
    url = "https://compute.googleapis.com/compute/v1/projects/example-project/global/firewalls"
    transport.pages[url] = [
        {"status": 200, "body": {"items": [{"name": "one"}], "nextPageToken": "t"}},
        {"status": 200, "body": None},
    ]
    listing = _sender(transport, []).list_call(catalogue["gcp:compute.v1:compute.firewalls.list"])
    assert listing.truncated is True and listing.items == []
