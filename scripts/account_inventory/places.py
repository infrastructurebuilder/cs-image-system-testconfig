"""The two places, the sign-in and the session probes (specification 002, T040).

Data model "Place" and "Region"; research R2 "Which AWS sign-in a take uses", R3, R4,
R5; decision D5; reading W (tasks.md).

- ``read_places(root)``: a place is one that ``bootstrap.yaml`` names in a wanted
  section **and** a runtime of ``cfg/runtime-builders.yml`` declares. The example
  accounts of the declarations are never places.
- ``declared_regions(root, places)``: the regions the runtimes of each place
  declare, which a restricted take may not leave out.
- ``aws_profile(place, setting)``: the ``profile`` of the account's entry in the
  decisions file's ``settings.aws.accounts`` when set, else the profile the runtime
  declares. No identity is made for the inventory.
- ``probe_aws`` and ``probe_gcp``: the start-of-take probes, also the probes of a
  paused sweep. Each asks a fresh sender (a fresh reading of the sign-in cache on
  disk). The script never signs in for the operator.
- ``read_regions(sender, place)``: the account's own list of its regions; a reading
  refused is handed back, the regions are read by the other (T102), and None when
  both are refused.
- ``enabled_services(getter, place)`` and ``gcp_regions(getter, place)``: the
  project's enabled services (the probe's own question, every page) and its regions
  with their zones; a Google region is always ``on``.

Nothing here sends a request itself: the AWS probes and the region read are handed to
the guarded sender with the allow-list ``session-probe``, the Google probe to the
GET-only sender.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

import yaml

from account_inventory import outcomes
from account_inventory.store import Refusal

SESSION_PROBE = "session-probe"
NO_SESSION = "no session: {cloud}"
ANOTHER = "signed in to another account or project: {cloud}"
SERVICE_USAGE = "https://serviceusage.googleapis.com/v1/projects/{number}/services"
COMPUTE = "https://compute.googleapis.com/compute/v1/projects/{project}/{what}"
# The region whose endpoints the account-wide reads use.
HOME_REGION = "us-east-1"


class CloudError(Exception):
    """An answer that is not a success: an AWS error code, an exception's name, or a
    Google status; ``http_status`` when there was one."""

    def __init__(self, code: str, http_status: int | None = None) -> None:
        super().__init__(code)
        self.code = code
        self.http_status = http_status


class AwsSend(Protocol):
    def call(
        self,
        service: str,
        operation: str,
        *,
        allow_list: str,
        region: str,
        parameters: dict[str, Any] | None = None,
    ) -> dict[str, Any]: ...


class GcpGet(Protocol):
    def get(
        self, url: str, *, params: dict[str, Any], api: str, method: str, region: str
    ) -> tuple[int, Any]: ...


@dataclass
class Place:
    id: str
    cloud: str
    declared_by: str
    number: str | None = None
    signed_in_as: str | None = None
    runtime: dict[str, Any] = field(default_factory=dict)
    section: dict[str, Any] = field(default_factory=dict)

    @property
    def name(self) -> str:
        """The account id or the project id."""
        return self.id.split(":", 1)[1]

    def to_json(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "cloud": self.cloud,
            "declared_by": self.declared_by,
            "number": self.number,
            "signed_in_as": self.signed_in_as,
        }


def _read(path: Path) -> Any:
    if not path.is_file():
        return None
    with path.open(encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def _wanted(sections: Mapping[str, Any], name: str) -> Mapping[str, Any] | None:
    section = sections.get(name)
    if isinstance(section, Mapping) and section.get("wanted") is True:
        return section
    return None


def read_places(root: Path) -> list[Place]:
    """The places of the tree at ``root``, sorted by id."""
    bootstrap = _read(root / "bootstrap.yaml") or {}
    sections = bootstrap.get("sections") or {} if isinstance(bootstrap, Mapping) else {}
    builders = _read(root / "cfg" / "runtime-builders.yml") or {}
    runtimes = builders.get("runtime_builders") or [] if isinstance(builders, Mapping) else []
    found: list[Place] = []
    aws = _wanted(sections, "aws")
    if aws is not None and aws.get("account_id"):
        account = str(aws["account_id"])
        for runtime in runtimes:
            if (
                isinstance(runtime, Mapping)
                and runtime.get("type") == "aws"
                and str(runtime.get("account_id")) == account
            ):
                found.append(
                    Place(
                        id=f"aws:{account}",
                        cloud="aws",
                        declared_by=(
                            f"bootstrap.yaml sections.aws; "
                            f"cfg/runtime-builders.yml runtime {runtime.get('name')}"
                        ),
                        runtime=dict(runtime),
                        section=dict(aws),
                    )
                )
                break
    gcp = _wanted(sections, "gcp")
    if gcp is not None and gcp.get("project"):
        project = str(gcp["project"])
        for runtime in runtimes:
            if (
                isinstance(runtime, Mapping)
                and runtime.get("type") == "gcloud"
                and str(runtime.get("project_id")) == project
            ):
                number = gcp.get("project_number")
                found.append(
                    Place(
                        id=f"gcp:{project}",
                        cloud="gcp",
                        declared_by=(
                            f"bootstrap.yaml sections.gcp; "
                            f"cfg/runtime-builders.yml runtime {runtime.get('name')}"
                        ),
                        number=str(number) if number not in (None, "") else None,
                        runtime=dict(runtime),
                        section=dict(gcp),
                    )
                )
                break
    return sorted(found, key=lambda p: p.id)


def declared_regions(root: Path, places: Iterable[Place]) -> dict[str, set[str]]:
    """For each place, the regions in which a runtime of this configuration is
    declared (``cfg/runtime-builders.yml``): every runtime of the place's account or
    project, not the first alone. A restricted take may not leave one of them out
    (FR-002 as amended; T124)."""
    builders = _read(root / "cfg" / "runtime-builders.yml") or {}
    runtimes = builders.get("runtime_builders") or [] if isinstance(builders, Mapping) else []
    found: dict[str, set[str]] = {}
    for place in places:
        kind, named_by = ("aws", "account_id") if place.cloud == "aws" else ("gcloud", "project_id")
        found[place.id] = {
            str(runtime["region"])
            for runtime in runtimes
            if isinstance(runtime, Mapping)
            and runtime.get("type") == kind
            and str(runtime.get(named_by)) == place.name
            and runtime.get("region")
        }
    return found


def aws_profile(place: Place, setting: str | None) -> tuple[str | None, str]:
    """The AWS profile a take uses, and where it was named (decision D5): the
    ``profile`` of the account's entry in the settings, else the runtime's."""
    if setting:
        return setting, "settings.aws.accounts"
    credentials = place.runtime.get("credentials") or {}
    profile = credentials.get("profile_name") if isinstance(credentials, Mapping) else None
    return (
        str(profile) if profile else None
    ), f"cfg/runtime-builders.yml runtime {place.runtime.get('name')}"


def probe_aws(new_sender: Callable[[], AwsSend], place: Place) -> str:
    """``sts:GetCallerIdentity`` on a fresh sender; the identity's ARN."""
    try:
        sender = new_sender()
        answer = sender.call(
            "sts", "GetCallerIdentity", allow_list=SESSION_PROBE, region=HOME_REGION
        )
    except CloudError as failed:
        raise Refusal(7, NO_SESSION.format(cloud="aws")) from failed
    if str(answer.get("Account")) != place.name:
        raise Refusal(7, ANOTHER.format(cloud="aws"))
    return str(answer.get("Arn"))


def probe_gcp(new_getter: Callable[[], GcpGet], place: Place) -> str:
    """The Service Usage list of the project's enabled services, on a fresh getter.

    Reading W: a Google sign-in belongs to a person or an account, not to a project;
    a 401 or a sign-in that cannot be read is no session, and a 403 on the declared
    project is a sign-in to another account or project. The answer names which sign-in
    read the project when the getter says (its ``sign_in``, T112), never whose it is.
    """
    try:
        getter = new_getter()
        status, _ = getter.get(
            SERVICE_USAGE.format(number=place.number or place.name),
            params={"filter": "state:ENABLED", "pageSize": 200},
            api="serviceusage.v1",
            method="serviceusage.services.list",
            region="global",
        )
    except CloudError as failed:
        raise Refusal(7, NO_SESSION.format(cloud="gcp")) from failed
    if status == 401:
        raise Refusal(7, NO_SESSION.format(cloud="gcp"))
    if status != 200:
        raise Refusal(7, ANOTHER.format(cloud="gcp"))
    named = getattr(getter, "sign_in", None)
    which = named if isinstance(named, str) and named else "a sign-in"
    return f"{which} that reads {place.id}"


def _all_pages(
    sender: AwsSend, service: str, operation: str, parameters: dict[str, Any] | None
) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    token: str | None = None
    seen: set[str] = set()
    while True:
        given = dict(parameters or {})
        if token:
            given["NextToken"] = token
        answer = sender.call(
            service,
            operation,
            allow_list=SESSION_PROBE,
            region=HOME_REGION,
            parameters=given or None,
        )
        items.extend(dict(r) for r in answer.get("Regions") or [] if isinstance(r, Mapping))
        token = answer.get("NextToken")
        if not token or token in seen:
            return items
        seen.add(token)


def _reading(
    sender: AwsSend,
    service: str,
    operation: str,
    parameters: dict[str, Any] | None,
    status_key: str,
    refused: list[tuple[str, CloudError]],
) -> dict[str, str] | None:
    """One of the two region readings, by name; None, with the refusal handed back in
    ``refused``, when the account does not answer it (T102)."""
    try:
        pages = _all_pages(sender, service, operation, parameters)
    except CloudError as error:
        refused.append((f"{service}:{operation}", error))
        return None
    return {str(r["RegionName"]): str(r.get(status_key)) for r in pages}


def read_regions(
    sender: AwsSend,
    place: Place,
    *,
    when: str = "",
    refused: list[tuple[str, CloudError]] | None = None,
) -> list[dict[str, Any]] | None:
    """Every region the account lists, with its ``status`` (reading K). A reading the
    account refuses is added to ``refused`` and the regions are read by the other
    (T102; FR-004); None when both are refused."""
    failed: list[tuple[str, CloudError]] = [] if refused is None else refused
    listed = _reading(sender, "account", "ListRegions", None, "RegionOptStatus", failed)
    described = _reading(
        sender, "ec2", "DescribeRegions", {"AllRegions": True}, "OptInStatus", failed
    )
    if listed is None and described is None:
        return None
    said = {call: f"refused: {error.code}" for call, error in failed}
    regions = []
    for name in sorted(set(listed or {}) | set(described or {})):
        status = outcomes.region_status(
            None if listed is None else listed.get(name),
            None if described is None else described.get(name),
        )
        first = said.get("account:ListRegions") or (listed or {}).get(name, "not listed")
        second = said.get("ec2:DescribeRegions") or (described or {}).get(name, "not listed")
        source = f"account:ListRegions {first}; ec2:DescribeRegions {second}"
        regions.append(
            {
                "place": place.id,
                "name": name,
                "status": status,
                "status_source": source + (f"; {when}" if when else ""),
            }
        )
    return regions


_TIMEOUTS = ("Timeout", "ReadTimeout", "ConnectTimeout")


def _gcp_pages(
    getter: GcpGet,
    url: str,
    params: dict[str, Any],
    api: str,
    method: str,
    at: str,
    answers: list[dict[str, Any]] | None = None,
) -> list[Any] | None:
    """Every page of one Google list; None when any page is not a success or says that
    it left something out, and then that answer is added to ``answers``, in the closed
    table's form."""
    items: list[Any] = []
    seen: set[str] = set()
    given = dict(params)
    while True:
        try:
            status, body = getter.get(
                url, params=dict(given), api=api, method=method, region="global"
            )
        except CloudError as error:
            if answers is not None:
                answers.append(
                    {"type": "timeout", "exception": error.code}
                    if error.code in _TIMEOUTS
                    else {"type": "exception", "name": error.code}
                )
            return None
        # a list that says it is not whole would leave regions out unseen (T143)
        if status != 200 or not isinstance(body, Mapping) or outcomes.unreached(body, "global"):
            if answers is not None:
                answers.append({"type": "http", "status": status, "body": body})
            return None
        items.extend(body.get(at) or [])
        token = body.get("nextPageToken")
        if not token or token in seen:
            return items
        seen.add(str(token))
        given["pageToken"] = token


def enabled_services(getter: GcpGet, place: Place) -> set[str] | None:
    """The project's enabled services by name (``compute.googleapis.com``), or None
    when the list could not be read."""
    found = _gcp_pages(
        getter,
        SERVICE_USAGE.format(number=place.number or place.name),
        {"filter": "state:ENABLED", "pageSize": 200},
        "serviceusage.v1",
        "serviceusage.services.list",
        "services",
    )
    if found is None:
        return None
    names = set()
    for service in found:
        config = service.get("config") if isinstance(service, Mapping) else None
        if isinstance(config, Mapping) and config.get("name"):
            names.add(str(config["name"]))
    return names


def gcp_regions(
    getter: GcpGet,
    place: Place,
    *,
    when: str = "",
    answers: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]] | None:
    """The project's regions, each ``on`` with its zones (data model "Region"); None
    when Compute Engine's lists could not be read, and then the answer that was not a
    success is added to ``answers``."""
    regions = _gcp_pages(
        getter,
        COMPUTE.format(project=place.name, what="regions"),
        {},
        "compute.v1",
        "compute.regions.list",
        "items",
        answers,
    )
    zones = _gcp_pages(
        getter,
        COMPUTE.format(project=place.name, what="zones"),
        {},
        "compute.v1",
        "compute.zones.list",
        "items",
        answers,
    )
    if regions is None or zones is None:
        return None
    by_region: dict[str, list[str]] = {}
    for zone in zones:
        if isinstance(zone, Mapping) and zone.get("name"):
            region = str(zone.get("region") or "").rsplit("/", 1)[-1]
            by_region.setdefault(region, []).append(str(zone["name"]))
    found = []
    for region in regions:
        if not isinstance(region, Mapping) or not region.get("name"):
            continue
        name = str(region["name"])
        found.append(
            {
                "place": place.id,
                "name": name,
                "status": "on",
                "status_source": "compute.regions.list" + (f"; {when}" if when else ""),
                "zones": sorted(by_region.get(name, [])),
            }
        )
    return sorted(found, key=lambda r: r["name"])
