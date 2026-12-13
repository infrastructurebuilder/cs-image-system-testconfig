"""The GET-only Google Cloud sender, over a fake transport (specification 002, T028).

Research R3, R4; FR-001, FR-002; SC-004; reading Y. The transport is a fake that
answers from ``fixtures/answers/gcp/`` by URL and records every request.

What these cases ask of ``account_inventory.sender_gcp`` (T045):

- ``GcpSender(transport=, place=, project=, take_id=, log=, key=)``;
  ``request(method, url, ...)`` refuses all but GET; ``get(url, ...)``.
- ``list_call(entry, where=None)``: a ``Listing``; ``resources(entry, listing)``.
- ``url_of(document, method, project, where)``: the widest method's URL.
"""

from __future__ import annotations

import json
from typing import Any

import pytest

from account_inventory import catalogue as catalogue_module
from account_inventory import sender_aws, sender_gcp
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
