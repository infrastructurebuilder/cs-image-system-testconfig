"""The two places and the sign-in (specification 002, task T026).

Data model "Place"; research R2 "Which AWS sign-in a take uses", R3, R4, R5;
decision D5. The guarded sender is a fake here that records the allow-list each
request was handed with; T048 wires the real one.

What these cases ask of ``account_inventory.places`` (T040):

- ``places.read_places(root)`` gives the ``Place``s of the tree at ``root``: each
  with ``id``, ``cloud``, ``declared_by``, ``number`` (Google only) and
  ``signed_in_as`` (None until probed), sorted by id. A place is one that
  ``bootstrap.yaml`` names in a wanted section **and** a runtime of
  ``cfg/runtime-builders.yml`` declares. ``Place.runtime`` is that runtime.
- ``places.aws_profile(place, setting)``: ``(profile, source)``; the ``profile`` of
  the account's entry under ``settings.aws.accounts`` when given, else the runtime's
  profile.
- ``places.probe_aws(new_sender, place)``: asks ``sts:GetCallerIdentity`` of a
  fresh sender (``new_sender()`` is called for each probe: a fresh reading of the
  sign-in cache on disk), handing it the allow-list ``session-probe``. Gives the
  identity's ARN; raises ``store.Refusal(7, "no session: aws")`` when the probe
  fails, and ``store.Refusal(7, "signed in to another account or project: aws")``
  when the account is not the place's.
- ``places.probe_gcp(new_getter, place)``: asks Service Usage for the project's
  enabled services (a GET, on the GET-only sender); the same two refusals with
  ``gcp``. A 401 or a sign-in that cannot be read is no session; a 403 is a
  sign-in to another account or project (reading W).
- ``places.read_regions(sender, place)``: the AWS regions and their status from
  ``account:ListRegions`` and ``ec2:DescribeRegions`` with ``AllRegions=true``,
  both with the allow-list ``session-probe``.

A sender, here and in the real thing, has ``call(service, operation, *,
allow_list, region, parameters=None)`` giving one parsed answer, or raising
``places.CloudError(code)``; a getter has ``get(url, *, params, api, method,
region)`` giving ``(status, body)``.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from account_inventory import places, store
from tests.conftest import (
    ACCOUNT_ID,
    EXAMPLE_ACCOUNT_ID,
    PLACES,
    PROFILE,
    PROJECT_ID,
    PROJECT_NUMBER,
    TREE,
)


class FakeSender:
    """Records each request with the allow-list it was handed."""

    def __init__(self, answers: dict[str, Any]) -> None:
        self.answers = answers
        self.calls: list[tuple[str, str, str, str, dict[str, Any] | None]] = []

    def call(
        self,
        service: str,
        operation: str,
        *,
        allow_list: str,
        region: str,
        parameters: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        self.calls.append((service, operation, allow_list, region, parameters))
        answer = self.answers[f"{service}:{operation}"]
        if isinstance(answer, Exception):
            raise answer
        return answer


class FakeGetter:
    def __init__(self, status: int, body: Any = None, error: Exception | None = None) -> None:
        self.status = status
        self.body = body if body is not None else {}
        self.error = error
        self.urls: list[tuple[str, dict[str, Any]]] = []

    def get(
        self, url: str, *, params: dict[str, Any], api: str, method: str, region: str
    ) -> tuple[int, Any]:
        self.urls.append((url, params))
        if self.error is not None:
            raise self.error
        return self.status, self.body


def _caller(account: str) -> dict[str, Any]:
    return {
        "Account": account,
        "Arn": f"arn:aws:sts::{account}:assumed-role/ExampleReadOnly/pat",
        "UserId": "AROAEXAMPLEEXAMPLE:pat",
    }


@pytest.fixture
def two() -> dict[str, places.Place]:
    return {p.id: p for p in places.read_places(TREE)}


def test_the_fixture_tree_gives_exactly_two_places(two: dict[str, places.Place]) -> None:
    assert tuple(sorted(two)) == PLACES
    assert f"aws:{EXAMPLE_ACCOUNT_ID}" not in two
    aws = two[f"aws:{ACCOUNT_ID}"]
    assert aws.cloud == "aws"
    assert aws.number is None
    assert "bootstrap.yaml sections.aws" in aws.declared_by
    assert "aws-example" in aws.declared_by
    gcp = two[f"gcp:{PROJECT_ID}"]
    assert gcp.cloud == "gcp"
    # The project's number is read from bootstrap.yaml (sections.gcp.project_number).
    assert gcp.number == PROJECT_NUMBER
    assert "gcloud-example" in gcp.declared_by
    assert all(p.signed_in_as is None for p in two.values())


def test_the_declared_regions_are_those_of_every_runtime_of_the_place(
    tmp_path: Path, two: dict[str, places.Place]
) -> None:
    # FR-002 as amended on 2026-12-16 (T117, T124): "one in which a runtime of this
    # configuration is declared"; the example account's runtime is no place's
    assert places.declared_regions(TREE, two.values()) == {
        f"aws:{ACCOUNT_ID}": {"us-east-2"},
        f"gcp:{PROJECT_ID}": {"us-east1"},
    }
    # a place is tied to its first runtime; its declared regions are every runtime's
    root = tmp_path / "tree"
    (root / "cfg").mkdir(parents=True)
    (root / "bootstrap.yaml").write_bytes((TREE / "bootstrap.yaml").read_bytes())
    text = (TREE / "cfg" / "runtime-builders.yml").read_text(encoding="utf-8")
    assert f'account_id: "{EXAMPLE_ACCOUNT_ID}"' in text
    (root / "cfg" / "runtime-builders.yml").write_text(
        text.replace(f'account_id: "{EXAMPLE_ACCOUNT_ID}"', f'account_id: "{ACCOUNT_ID}"'),
        encoding="utf-8",
    )
    found = places.read_places(root)
    assert places.declared_regions(root, found) == {
        f"aws:{ACCOUNT_ID}": {"us-east-2", "us-west-1"},
        f"gcp:{PROJECT_ID}": {"us-east1"},
    }
    # with no declarations to read, no region is declared
    assert places.declared_regions(tmp_path, found) == {p.id: set() for p in found}


def test_a_section_that_is_not_wanted_is_no_place(tmp_path: Path) -> None:
    root = tmp_path / "tree"
    (root / "cfg").mkdir(parents=True)
    text = (TREE / "bootstrap.yaml").read_text(encoding="utf-8")
    (root / "bootstrap.yaml").write_text(
        text.replace("    wanted: true\n", "    wanted: false\n", 1), encoding="utf-8"
    )
    (root / "cfg" / "runtime-builders.yml").write_bytes(
        (TREE / "cfg" / "runtime-builders.yml").read_bytes()
    )
    assert [p.id for p in places.read_places(root)] == [f"gcp:{PROJECT_ID}"]


def test_the_aws_sign_in_is_the_setting_else_the_runtimes(two: dict[str, places.Place]) -> None:
    aws = two[f"aws:{ACCOUNT_ID}"]
    assert places.aws_profile(aws, "example-readonly") == (
        "example-readonly",
        "settings.aws.accounts",
    )
    profile, source = places.aws_profile(aws, None)
    assert profile == PROFILE
    assert "aws-example" in source


def test_the_aws_probe_goes_through_the_session_probe_list_each_time_fresh(
    two: dict[str, places.Place],
) -> None:
    made: list[FakeSender] = []

    def new_sender() -> FakeSender:
        sender = FakeSender({"sts:GetCallerIdentity": _caller(ACCOUNT_ID)})
        made.append(sender)
        return sender

    aws = two[f"aws:{ACCOUNT_ID}"]
    first = places.probe_aws(new_sender, aws)
    places.probe_aws(new_sender, aws)
    assert first.endswith(":assumed-role/ExampleReadOnly/pat")
    assert len(made) == 2  # a fresh reading of the sign-in each time
    for sender in made:
        assert [(s, o, a) for s, o, a, _, _ in sender.calls] == [
            ("sts", "GetCallerIdentity", "session-probe")
        ]


def test_no_aws_session_is_exit_7(two: dict[str, places.Place]) -> None:
    aws = two[f"aws:{ACCOUNT_ID}"]
    for failure in (places.CloudError("ExpiredToken"), places.CloudError("NoCredentialsError")):
        with pytest.raises(store.Refusal) as refused:
            places.probe_aws(lambda f=failure: FakeSender({"sts:GetCallerIdentity": f}), aws)
        assert (refused.value.code, refused.value.sentence) == (7, "no session: aws")


def test_an_aws_session_on_another_account_is_exit_7(two: dict[str, places.Place]) -> None:
    aws = two[f"aws:{ACCOUNT_ID}"]
    with pytest.raises(store.Refusal) as refused:
        places.probe_aws(
            lambda: FakeSender({"sts:GetCallerIdentity": _caller(EXAMPLE_ACCOUNT_ID)}), aws
        )
    assert (refused.value.code, refused.value.sentence) == (
        7,
        "signed in to another account or project: aws",
    )


def test_the_google_probe_is_one_get_of_service_usage(two: dict[str, places.Place]) -> None:
    gcp = two[f"gcp:{PROJECT_ID}"]
    getters: list[FakeGetter] = []

    def new_getter() -> FakeGetter:
        getter = FakeGetter(200, {"services": []})
        getters.append(getter)
        return getter

    places.probe_gcp(new_getter, gcp)
    places.probe_gcp(new_getter, gcp)
    assert len(getters) == 2
    url, params = getters[0].urls[0]
    assert url == f"https://serviceusage.googleapis.com/v1/projects/{PROJECT_NUMBER}/services"
    assert params["filter"] == "state:ENABLED"


def test_the_google_probe_answers_which_sign_in_read_the_project(
    two: dict[str, places.Place],
) -> None:
    """T112: the answer names the sign-in the getter says it reads with (the token
    in the environment, or the default sign-in), and never whose sign-in it is."""
    gcp = two[f"gcp:{PROJECT_ID}"]
    quiet = FakeGetter(200, {"services": []})
    assert places.probe_gcp(lambda: quiet, gcp) == f"a sign-in that reads gcp:{PROJECT_ID}"

    class Named(FakeGetter):
        sign_in = "the token in GOOGLE_OAUTH_ACCESS_TOKEN"

    named = Named(200, {"services": []})
    assert (
        places.probe_gcp(lambda: named, gcp)
        == f"the token in GOOGLE_OAUTH_ACCESS_TOKEN that reads gcp:{PROJECT_ID}"
    )


@pytest.mark.parametrize(
    ("getter", "sentence"),
    [
        (FakeGetter(401), "no session: gcp"),
        (FakeGetter(0, error=places.CloudError("RefreshError")), "no session: gcp"),
        (
            FakeGetter(403, {"error": {"status": "PERMISSION_DENIED"}}),
            "signed in to another account or project: gcp",
        ),
    ],
)
def test_the_google_probe_refuses_with_exit_7(
    two: dict[str, places.Place], getter: FakeGetter, sentence: str
) -> None:
    with pytest.raises(store.Refusal) as refused:
        places.probe_gcp(lambda: getter, two[f"gcp:{PROJECT_ID}"])
    assert (refused.value.code, refused.value.sentence) == (7, sentence)


def test_the_region_read_goes_through_the_session_probe_list(two: dict[str, places.Place]) -> None:
    sender = FakeSender(
        {
            "account:ListRegions": {
                "Regions": [
                    {"RegionName": "us-east-1", "RegionOptStatus": "ENABLED_BY_DEFAULT"},
                    {"RegionName": "af-south-1", "RegionOptStatus": "DISABLED"},
                    {"RegionName": "ap-east-1", "RegionOptStatus": "ENABLING"},
                    {"RegionName": "xx-new-1", "RegionOptStatus": "ENABLED"},
                ]
            },
            "ec2:DescribeRegions": {
                "Regions": [
                    {"RegionName": "us-east-1", "OptInStatus": "opt-in-not-required"},
                    {"RegionName": "af-south-1", "OptInStatus": "not-opted-in"},
                    {"RegionName": "ap-east-1", "OptInStatus": "not-opted-in"},
                    {"RegionName": "xx-new-1", "OptInStatus": "opted-in"},
                ]
            },
        }
    )
    read = places.read_regions(sender, two[f"aws:{ACCOUNT_ID}"])
    assert read is not None
    regions = {r["name"]: r for r in read}
    assert {n: r["status"] for n, r in regions.items()} == {
        "us-east-1": "on",
        "af-south-1": "off",
        "ap-east-1": "changing",
        "xx-new-1": "on",  # unknown to the pinned botocore, swept all the same
    }
    assert all(r["place"] == f"aws:{ACCOUNT_ID}" for r in regions.values())
    assert "account:ListRegions" in regions["af-south-1"]["status_source"]
    assert {(s, o, a) for s, o, a, _, _ in sender.calls} == {
        ("account", "ListRegions", "session-probe"),
        ("ec2", "DescribeRegions", "session-probe"),
    }
    described = [p for s, o, _, _, p in sender.calls if o == "DescribeRegions"]
    assert described == [{"AllRegions": True}]


def test_a_region_reading_refused_leaves_the_other_to_read_the_regions(
    two: dict[str, places.Place],
) -> None:
    # T102 (FR-004): the account refuses `account:ListRegions`; the regions are read
    # by `ec2:DescribeRegions` alone and the refusal is handed back, not raised
    sender = FakeSender(
        {
            "account:ListRegions": places.CloudError("AccessDeniedException", 400),
            "ec2:DescribeRegions": {
                "Regions": [
                    {"RegionName": "us-east-1", "OptInStatus": "opt-in-not-required"},
                    {"RegionName": "af-south-1", "OptInStatus": "not-opted-in"},
                ]
            },
        }
    )
    refused: list[tuple[str, places.CloudError]] = []
    read = places.read_regions(sender, two[f"aws:{ACCOUNT_ID}"], refused=refused)
    assert read is not None
    assert {r["name"]: r["status"] for r in read} == {"us-east-1": "on", "af-south-1": "off"}
    assert [(call, error.code) for call, error in refused] == [
        ("account:ListRegions", "AccessDeniedException")
    ]
    assert all(
        r["status_source"].startswith("account:ListRegions refused: AccessDeniedException; ")
        for r in read
    )
    # the other way round, and both refused: None, with both refusals handed back
    sender.answers = {
        "account:ListRegions": {
            "Regions": [{"RegionName": "us-east-1", "RegionOptStatus": "ENABLED_BY_DEFAULT"}]
        },
        "ec2:DescribeRegions": places.CloudError("UnauthorizedOperation", 403),
    }
    refused.clear()
    read = places.read_regions(sender, two[f"aws:{ACCOUNT_ID}"], refused=refused)
    assert read is not None and [r["status"] for r in read] == ["on"]
    assert [call for call, _ in refused] == ["ec2:DescribeRegions"]
    sender.answers["account:ListRegions"] = places.CloudError("AccessDeniedException", 400)
    refused.clear()
    assert places.read_regions(sender, two[f"aws:{ACCOUNT_ID}"], refused=refused) is None
    assert [call for call, _ in refused] == ["account:ListRegions", "ec2:DescribeRegions"]


# ------------------------------------------- the project's services and regions (T048)


class PagedGetter:
    """Answers each URL from a list of pages, in order; records every request."""

    def __init__(self, pages: dict[str, list[tuple[int, Any]]]) -> None:
        self.pages = pages
        self.asked: list[tuple[str, dict[str, Any], str]] = []

    def get(
        self, url: str, *, params: dict[str, Any], api: str, method: str, region: str
    ) -> tuple[int, Any]:
        self.asked.append((url, dict(params), method))
        return self.pages[url].pop(0)


SERVICES = f"https://serviceusage.googleapis.com/v1/projects/{PROJECT_NUMBER}/services"
REGIONS = f"https://compute.googleapis.com/compute/v1/projects/{PROJECT_ID}/regions"
ZONES = f"https://compute.googleapis.com/compute/v1/projects/{PROJECT_ID}/zones"


def _service(name: str) -> dict[str, Any]:
    return {"config": {"name": name}, "state": "ENABLED"}


def test_the_enabled_services_are_read_every_page(two: dict[str, places.Place]) -> None:
    getter = PagedGetter(
        {
            SERVICES: [
                (200, {"services": [_service("compute.googleapis.com")], "nextPageToken": "t1"}),
                (200, {"services": [_service("file.googleapis.com")]}),
            ]
        }
    )
    assert places.enabled_services(getter, two[PLACES[1]]) == {
        "compute.googleapis.com",
        "file.googleapis.com",
    }
    assert [p.get("pageToken") for _, p, _ in getter.asked] == [None, "t1"]
    assert all(p["filter"] == "state:ENABLED" for _, p, _ in getter.asked)


def test_the_enabled_services_unread_are_none(two: dict[str, places.Place]) -> None:
    getter = PagedGetter({SERVICES: [(403, {"error": {"status": "PERMISSION_DENIED"}})]})
    assert places.enabled_services(getter, two[PLACES[1]]) is None


def test_a_google_region_is_on_with_its_zones(two: dict[str, places.Place]) -> None:
    zone = f"https://compute.googleapis.com/compute/v1/projects/{PROJECT_ID}/regions/us-east1"
    getter = PagedGetter(
        {
            REGIONS: [(200, {"items": [{"name": "us-east1"}, {"name": "us-west1"}]})],
            ZONES: [
                (
                    200,
                    {
                        "items": [
                            {"name": "us-east1-c", "region": zone},
                            {"name": "us-east1-b", "region": zone},
                        ]
                    },
                )
            ],
        }
    )
    found = places.gcp_regions(getter, two[PLACES[1]])
    assert found == [
        {
            "place": PLACES[1],
            "name": "us-east1",
            "status": "on",
            "status_source": "compute.regions.list",
            "zones": ["us-east1-b", "us-east1-c"],
        },
        {
            "place": PLACES[1],
            "name": "us-west1",
            "status": "on",
            "status_source": "compute.regions.list",
            "zones": [],
        },
    ]


def test_google_regions_unread_are_none(two: dict[str, places.Place]) -> None:
    getter = PagedGetter({REGIONS: [(403, {})], ZONES: [(200, {"items": []})]})
    answers: list[dict[str, object]] = []
    assert places.gcp_regions(getter, two[PLACES[1]], answers=answers) is None
    # the answer that was not a success, for the calls it leaves unread (T092)
    assert answers == [{"type": "http", "status": 403, "body": {}}]


def test_google_regions_that_say_they_are_not_whole_are_unread(
    two: dict[str, places.Place],
) -> None:
    # T143: a region list that could not reach everything would leave regions out unseen
    body = {"items": [{"name": "us-east1"}], "warning": {"code": "UNREACHABLE"}}
    getter = PagedGetter({REGIONS: [(200, body)], ZONES: [(200, {"items": []})]})
    answers: list[dict[str, object]] = []
    assert places.gcp_regions(getter, two[PLACES[1]], answers=answers) is None
    assert answers == [{"type": "http", "status": 200, "body": body}]
