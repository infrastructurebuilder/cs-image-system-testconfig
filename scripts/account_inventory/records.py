"""The reading of the records (specification 002, T042).

Research R6, R7; FR-006, FR-014, FR-016; SC-003; decisions D3, D4, D5, C1a and C1b of
the analysis; readings B, C and X (tasks.md).

- ``read_meta_state(root, places)``: ``meta-state/`` by the committed field map,
  ``data/record-fields.yaml``; each value in the sense ``made`` or ``used``.
- ``state_file_locations(root)``: every key ``state-locations.yaml`` names, and the
  bootstrap root's ``backend`` block in ``generated/bootstrap/providers.tf`` (D4).
- ``read_records(...)``: reads each state file with one S3 ``GetObject``, handed to
  the guarded sender with the allow-list ``state-files`` and the buckets and keys the
  records name (reading C), only when the decisions file allows the reads (D3). A
  state file is parsed in memory and never written to disk; from each resource of the
  AWS or the Google provider only its mode, type, address and the identifying
  attributes on a short list are kept, and resources of any other provider are
  counted and dropped unread. Each state file whose read answers is itself a resource
  (C1b). The lock object beside it is neither read nor written; no ``tofu`` runs.
- ``recheck(found, new_sender)``: each state file read at the start is read again
  with ``IfNoneMatch``; one whose entity tag moved means "records moved".
- ``read_declarations(root, places, found)``: what the declarations name and do not
  create, and the foundation list (research R7).
- ``link(resources, found, listed_calls)``: sets each resource's ``record_ref``, and
  writes the two findings: ``record-only`` and ``recorded-not-found``.

It is given its sender; it makes no sign-in. ``meta-state/`` and ``generated/`` are
only ever opened for reading.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

import yaml

from account_inventory import outcomes
from account_inventory.outcomes import make_resource
from account_inventory.places import CloudError, Place
from account_inventory.sender_aws import answer_of

DATA = Path(__file__).resolve().parent / "data"
RECORD_FIELDS = DATA / "record-fields.yaml"
STATE_FILES = "state-files"
STATE_KIND = "aws:s3:GetObject:state-file"
STATE_SEEN_BY = "state-file read"
RECORD_ONLY = "record only"
STATE_LOCATIONS = "meta-state/state-locations.yaml"
BOOTSTRAP_PROVIDERS = "generated/bootstrap/providers.tf"
BOOTSTRAP_REF = f'{BOOTSTRAP_PROVIDERS} backend "s3" (made)'
SHORT_LIST = ("id", "arn", "self_link", "name", "bucket")
KEPT_PROVIDERS = ("hashicorp/aws", "hashicorp/google")
RECORDS_MOVED = "records moved"
MARK_TAG = "csis_config"

# Reading X: which listing call lists a recorded identifier, by the identifier's own
# form (EC2's documented resource-ID prefixes, an ARN's service and resource type, a
# Compute Engine self link's collection). A record whose identifier has no form here is
# of a kind no call lists: it enters as `record only`.
_LISTED_BY: tuple[tuple[re.Pattern[str], str], ...] = tuple(
    (re.compile(pattern), call)
    for pattern, call in (
        (r"^i-[0-9a-f]{8,17}$", "aws:ec2:DescribeInstances"),
        (r"^vol-[0-9a-f]{8,17}$", "aws:ec2:DescribeVolumes"),
        (r"^snap-[0-9a-f]{8,17}$", "aws:ec2:DescribeSnapshots"),
        (r"^ami-[0-9a-f]{8,17}$", "aws:ec2:DescribeImages"),
        (r"^sg-[0-9a-f]{8,17}$", "aws:ec2:DescribeSecurityGroups"),
        (r"^subnet-[0-9a-f]{8,17}$", "aws:ec2:DescribeSubnets"),
        (r"^vpc-[0-9a-f]{8,17}$", "aws:ec2:DescribeVpcs"),
        (r"^eni-[0-9a-f]{8,17}$", "aws:ec2:DescribeNetworkInterfaces"),
        (r"^fs-[0-9a-f]{8,17}$", "aws:efs:DescribeFileSystems"),
        (r"^arn:aws:iam::[0-9]{12}:role/", "aws:iam:ListRoles"),
        (r"^arn:aws:iam::[0-9]{12}:instance-profile/", "aws:iam:ListInstanceProfiles"),
        (r"^arn:aws:iam::[0-9]{12}:oidc-provider/", "aws:iam:ListOpenIDConnectProviders"),
        (r"^arn:aws:s3:::[^/]+$", "aws:s3:ListBuckets"),
        (
            r"/compute/v1/projects/[^/]+/zones/[^/]+/disks/",
            "gcp:compute.v1:compute.disks.aggregatedList",
        ),
        (
            r"/compute/v1/projects/[^/]+/zones/[^/]+/instances/",
            "gcp:compute.v1:compute.instances.aggregatedList",
        ),
        (r"/compute/v1/projects/[^/]+/global/images/", "gcp:compute.v1:compute.images.list"),
    )
)


class StateSend(Protocol):
    def permit_state_files(self, pairs: set[tuple[str, str]]) -> None: ...

    def call(
        self,
        service: str,
        operation: str,
        *,
        allow_list: str,
        region: str,
        parameters: dict[str, Any] | None = None,
    ) -> dict[str, Any]: ...


# ------------------------------------------------------------------ reading files


def _read_text(path: Path) -> str | None:
    """A file of the tree, opened for reading only (Principle IV)."""
    if not path.is_file():
        return None
    with open(path, encoding="utf-8") as handle:  # noqa: PTH123 - the one way in
        return handle.read()


def _read_yaml(path: Path) -> Any:
    text = _read_text(path)
    return yaml.safe_load(text) if text is not None else None


def read_record_fields(path: Path | None = None) -> list[dict[str, Any]]:
    loaded = yaml.safe_load((path or RECORD_FIELDS).read_text(encoding="utf-8"))
    if not isinstance(loaded, list):
        raise ValueError("record-fields.yaml: not a list")
    lines = []
    for raw in loaded:
        if not isinstance(raw, Mapping) or raw.get("sense") not in ("made", "used"):
            raise ValueError(f"record-fields.yaml: a line without its sense: {raw}")
        if set(raw) - {"file", "at", "sense", "place_from", "stands_when"}:
            raise ValueError(f"record-fields.yaml: keys it does not know: {raw}")
        lines.append(dict(raw))
    return lines


# ------------------------------------------------------------------ the field map


def _walk(
    node: Any, parts: list[str], path: list[str], entry: tuple[Any, str | None] | None
) -> Iterator[tuple[str, Any, Any, str | None]]:
    """Each value at ``parts`` below ``node``: (filled-in path, value, the entry node
    the first wildcard stands for, that entry's key)."""
    if not parts:
        yield ".".join(path), node, entry[0] if entry else None, entry[1] if entry else None
        return
    head, rest = parts[0], parts[1:]
    if head == "@key":
        if entry is not None and entry[1] is not None:
            yield ".".join(path), entry[1], entry[0], entry[1]
        return
    if head == "*":
        if isinstance(node, Mapping):
            for key, value in node.items():
                here = entry if entry is not None else (value, str(key))
                yield from _walk(value, rest, [*path, str(key)], here)
        return
    if head.endswith("[]"):
        name = head[:-2]
        items = node.get(name) if (name and isinstance(node, Mapping)) else node
        if isinstance(items, list):
            for n, item in enumerate(items):
                here = entry if entry is not None else (item, None)
                yield from _walk(item, rest, [*path, f"{name}[{n}]"], here)
        return
    if isinstance(node, Mapping) and head in node:
        yield from _walk(node[head], rest, [*path, head], entry)


def _get(node: Any, dotted: str) -> Any:
    for part in dotted.split("."):
        if not isinstance(node, Mapping):
            return None
        node = node.get(part)
    return node


def _place_of(word: Any, places: list[Place], runtimes: Mapping[str, str]) -> str | None:
    by_cloud = {p.cloud: p.id for p in places}
    if word is None:
        return by_cloud.get("aws")
    text = str(word)
    if text in runtimes:
        return by_cloud.get(runtimes[text])
    first = re.split(r"[-_\s]", text, maxsplit=1)[0].lower()
    if first in ("aws", "s3"):
        return by_cloud.get("aws")
    if first in ("gcp", "gcloud", "gcs", "google"):
        return by_cloud.get("gcp")
    return None


def _runtimes(root: Path) -> dict[str, str]:
    builders = _read_yaml(root / "cfg" / "runtime-builders.yml") or {}
    found = {}
    for runtime in builders.get("runtime_builders") or []:
        if isinstance(runtime, Mapping) and runtime.get("name"):
            found[str(runtime["name"])] = "aws" if runtime.get("type") == "aws" else "gcp"
    return found


def _stands(entry: Any, condition: str | None) -> bool:
    if not condition:
        return True
    match = re.fullmatch(r"\s*([\w.]+)\s*(!=|==)\s*(\S+)\s*", condition)
    if not match:
        raise ValueError(f"record-fields.yaml: a stands_when it cannot read: {condition}")
    value = _get(entry, match.group(1))
    same = str(value) == match.group(3)
    return not same if match.group(2) == "!=" else same


def read_meta_state(
    root: Path, places: list[Place], fields: list[dict[str, Any]] | None = None
) -> list[dict[str, Any]]:
    """Each value the field map names in ``meta-state/``."""
    runtimes = _runtimes(root)
    found: list[dict[str, Any]] = []
    for line in fields if fields is not None else read_record_fields():
        if not str(line["file"]).startswith("meta-state/") or line["file"] == STATE_LOCATIONS:
            continue  # the state files are read as state files
        document = _read_yaml(root / line["file"])
        if document is None:
            continue
        for at, value, entry, key in _walk(document, str(line["at"]).split("."), [], None):
            if value in (None, "") or isinstance(value, (Mapping, list)):
                continue
            place_from = line.get("place_from")
            word = (
                key if place_from == "@key" else (_get(entry, place_from) if place_from else None)
            )
            found.append(
                {
                    "file": line["file"],
                    "at": at,
                    "value": str(value),
                    "sense": line["sense"],
                    "place": _place_of(word, places, runtimes),
                    "stands": _stands(entry, line.get("stands_when")),
                }
            )
    return found


# ------------------------------------------------------------------ state files


_BACKEND = re.compile(r'backend\s+"s3"\s*\{(?P<body>[^}]*)\}', re.S)
_ASSIGN = re.compile(r'^\s*(\w+)\s*=\s*"([^"]*)"\s*$', re.M)


def bootstrap_backend(root: Path) -> dict[str, str] | None:
    """The bucket, key, region and profile of the bootstrap root's ``backend`` block."""
    text = _read_text(root / BOOTSTRAP_PROVIDERS)
    match = _BACKEND.search(text or "")
    if not match:
        return None
    values = dict(_ASSIGN.findall(match.group("body")))
    if not values.get("bucket") or not values.get("key"):
        return None
    return values


def state_file_locations(root: Path) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    locations = _read_yaml(root / STATE_LOCATIONS) or {}
    for name, workspace in sorted((locations.get("workspaces") or {}).items()):
        if (
            not isinstance(workspace, Mapping)
            or not workspace.get("bucket")
            or not workspace.get("key")
        ):
            continue
        if workspace.get("type", "s3") != "s3":
            continue
        found.append(
            {
                "record_ref": f"{STATE_LOCATIONS} workspaces.{name} (made)",
                "bucket": str(workspace["bucket"]),
                "key": str(workspace["key"]),
                "region": str(workspace.get("region") or "us-east-1"),
                "profile": workspace.get("profile"),
            }
        )
    backend = bootstrap_backend(root)
    if backend is not None:
        found.append(
            {
                "record_ref": BOOTSTRAP_REF,
                "bucket": backend["bucket"],
                "key": backend["key"],
                "region": backend.get("region") or "us-east-1",
                "profile": backend.get("profile"),
            }
        )
    return found


def _address(resource: Mapping[str, Any], index: Any) -> str:
    parts = []
    if resource.get("module"):
        parts.append(str(resource["module"]))
    if resource.get("mode") == "data":
        parts.append("data")
    parts.append(f"{resource.get('type')}.{resource.get('name')}")
    address = ".".join(parts)
    if index is not None:
        address += f"[{json.dumps(index)}]"
    return address


def parse_state(body: bytes) -> tuple[list[dict[str, Any]], int]:
    """The kept resources of a state file and how many of other providers were
    skipped. Parsed in memory; never written to disk."""
    state = json.loads(body.decode("utf-8"))
    kept: list[dict[str, Any]] = []
    skipped = 0
    for resource in state.get("resources") or []:
        if not isinstance(resource, Mapping):
            continue
        provider = str(resource.get("provider", ""))
        instances = [i for i in resource.get("instances") or [] if isinstance(i, Mapping)]
        if not any(name in provider for name in KEPT_PROVIDERS):
            skipped += max(1, len(instances))
            continue
        for instance in instances:
            attributes = instance.get("attributes") or {}
            kept.append(
                {
                    "mode": "data" if resource.get("mode") == "data" else "managed",
                    "type": str(resource.get("type")),
                    "address": _address(resource, instance.get("index_key")),
                    "attributes": {
                        k: attributes[k]
                        for k in SHORT_LIST
                        if k in attributes and isinstance(attributes[k], (str, int))
                    },
                }
            )
    return kept, skipped


@dataclass
class StateFile:
    record_ref: str
    bucket: str
    key: str
    region: str
    profile: str | None
    read: bool = False
    etag_start: str | None = None
    etag_end: str | None = None
    skipped_other_providers: int = 0
    resources: list[dict[str, Any]] = field(default_factory=list)

    @property
    def arn(self) -> str:
        return f"arn:aws:s3:::{self.bucket}/{self.key}"

    @property
    def address(self) -> str:
        return self.record_ref.removesuffix(" (made)")

    def record_values(self) -> Iterator[dict[str, Any]]:
        """Each identifying value of each kept resource, with its sense: ``managed``
        is made, ``data`` is used."""
        for resource in self.resources:
            sense = "made" if resource["mode"] == "managed" else "used"
            for name, value in resource["attributes"].items():
                yield {
                    "type": resource["type"],
                    "address": resource["address"],
                    "attribute": name,
                    "value": str(value),
                    "sense": sense,
                    "file": f"state file {self.address}",
                }

    def to_json(self) -> dict[str, Any]:
        return {
            "record_ref": self.record_ref,
            "bucket": self.bucket,
            "key": self.key,
            "read": self.read,
            "etag_start": self.etag_start,
            "etag_end": self.etag_end,
            "skipped_other_providers": self.skipped_other_providers,
            "resources": self.resources,
        }


@dataclass
class Records:
    meta_state: list[dict[str, Any]]
    state_files: list[StateFile]
    resources: list[dict[str, Any]]
    unread: list[dict[str, Any]]
    places: list[Place] = field(default_factory=list)

    def to_json(self) -> dict[str, Any]:
        """What the take writes as ``records.json``."""
        return {
            "meta_state": self.meta_state,
            "state_files": [s.to_json() for s in self.state_files],
        }


def _aws_place(places: list[Place]) -> str | None:
    return next((p.id for p in places if p.cloud == "aws"), None)


def _state_key(place: str, arn: str) -> str:
    return f"{place}/global/{STATE_KIND}/{arn}"


def read_records(
    root: Path,
    places: list[Place],
    *,
    new_sender: Callable[[str | None, str], StateSend],
    allowed: bool,
    profile_setting: str | None,
) -> Records:
    meta = read_meta_state(root, places)
    found = [StateFile(**{k: v for k, v in s.items()}) for s in state_file_locations(root)]
    place = _aws_place(places) or "aws:unknown"
    resources: list[dict[str, Any]] = []
    unread: list[dict[str, Any]] = []
    pairs = {(s.bucket, s.key) for s in found}
    senders: dict[tuple[str | None, str], StateSend] = {}
    for state in found:
        if not allowed:
            unread.append(
                {
                    "resource": _state_key(place, state.arn),
                    "reason": "would-bill",
                    "cloud_said": None,
                }
            )
            continue
        profile = profile_setting or state.profile
        sender = senders.get((profile, state.region))
        if sender is None:
            sender = new_sender(profile, state.region)
            sender.permit_state_files(pairs)
            senders[(profile, state.region)] = sender
        try:
            answer = sender.call(
                "s3",
                "GetObject",
                allow_list=STATE_FILES,
                region=state.region,
                parameters={"Bucket": state.bucket, "Key": state.key},
            )
            body: Any = answer.get("Body")
            reader = getattr(body, "read", None)
            if callable(reader):
                body = reader()
            if not isinstance(body, (bytes, bytearray)):
                raise CloudError("no body")
            state.resources, state.skipped_other_providers = parse_state(bytes(body))
        except CloudError as refused:
            unread.append(
                {
                    "resource": _state_key(place, state.arn),
                    "reason": "state-file-unread",
                    "cloud_said": refused.code,
                }
            )
            continue
        except (ValueError, UnicodeDecodeError):
            unread.append(
                {
                    "resource": _state_key(place, state.arn),
                    "reason": "state-file-unread",
                    "cloud_said": "not a state file",
                }
            )
            continue
        state.read = True
        state.etag_start = answer.get("ETag")
        resources.append(
            make_resource(
                place,
                "global",
                STATE_KIND,
                state.arn,
                seen_by=STATE_SEEN_BY,
                record_ref=state.record_ref,
                bills="yes",
            )
        )
    return Records(
        meta_state=meta, state_files=found, resources=resources, unread=unread, places=list(places)
    )


GONE = ("NoSuchKey", "NotFound", "404")


def recheck(
    found: Records,
    new_sender: Callable[[str | None, str], StateSend],
    *,
    profile_setting: str | None = None,
    wait: Callable[[], object] | None = None,
    limits: list[str] | None = None,
) -> bool:
    """Whether any state file read at the start moved; fills in ``etag_end``. Only a
    changed entity tag or an object that is gone counts as moved (T093). An expired
    session is waited for as the sweep waits (``wait`` returns when the session is
    back and raises when the wait runs out); any other answer leaves the file's
    ``etag_end`` empty and adds a line to ``limits``."""
    table = outcomes.load_table()
    moved = False
    pairs = {(s.bucket, s.key) for s in found.state_files}
    senders: dict[tuple[str | None, str], StateSend] = {}
    for state in found.state_files:
        if not state.read:
            continue
        profile = profile_setting or state.profile
        while True:
            sender = senders.get((profile, state.region))
            if sender is None:
                sender = new_sender(profile, state.region)
                sender.permit_state_files(pairs)
                senders[(profile, state.region)] = sender
            try:
                answer = sender.call(
                    "s3",
                    "GetObject",
                    allow_list=STATE_FILES,
                    region=state.region,
                    parameters={
                        "Bucket": state.bucket,
                        "Key": state.key,
                        "IfNoneMatch": state.etag_start or "*",
                    },
                )
            except CloudError as answered:
                if answered.code == "304" or answered.http_status == 304:
                    state.etag_end = state.etag_start
                    break
                verdict = table.judge("aws", answer_of(answered))
                if verdict.kind == "held" and wait is not None:
                    wait()
                    senders.pop((profile, state.region), None)  # a fresh session
                    continue
                if answered.code in GONE or answered.http_status == 404:
                    moved = True
                elif limits is not None:
                    limits.append(
                        f"the state file {state.arn} could not be read again: {answered.code}"
                    )
                break
            state.etag_end = answer.get("ETag")
            if state.etag_end != state.etag_start:
                moved = True
            break
    return moved


# ------------------------------------------------------------------ declarations


def _declare(
    found: list[dict[str, Any]],
    value: Any,
    file: str,
    where: str,
    place: str | None,
    calls: tuple[str, ...] | None = None,
) -> None:
    """One declaration, with the place it stands in and the calls whose resources its
    field can name (reading AG)."""
    if isinstance(value, str) and value:
        found.append(
            {
                "value": value,
                "file": file,
                "field": where,
                "place": place,
                "calls": list(declared_calls(file, where) if calls is None else calls),
            }
        )


def _need(value: str, needed: str, place: str | None, calls: tuple[str, ...]) -> dict[str, Any]:
    return {"value": value, "needed": needed, "place": place, "calls": list(calls)}


def read_declarations(root: Path, places: list[Place], found: Records) -> dict[str, Any]:
    """What the declarations name and do not create, each with the file and field
    that names it; and the foundation list (research R7). Each line also carries the
    place it stands in and the calls whose resources it can name (reading AG)."""
    declared: list[dict[str, Any]] = []
    by_cloud = {p.cloud: p.id for p in places}
    by_runtime = {str(p.runtime.get("name")): p.id for p in places}
    builders = _read_yaml(root / "cfg" / "runtime-builders.yml") or {}
    for n, runtime in enumerate(builders.get("runtime_builders") or []):
        if not isinstance(runtime, Mapping) or str(runtime.get("name")) not in by_runtime:
            continue
        place = by_runtime[str(runtime.get("name"))]
        base = f"runtime_builders[{n}]"
        builders_file = "cfg/runtime-builders.yml"
        networking = runtime.get("networking") or {}
        _declare(
            declared,
            networking.get("network"),
            builders_file,
            f"{base}.networking.network",
            place,
        )
        for m, subnet in enumerate(networking.get("subnets") or []):
            if isinstance(subnet, Mapping):
                _declare(
                    declared,
                    subnet.get("subnet_id"),
                    builders_file,
                    f"{base}.networking.subnets[{m}].subnet_id",
                    place,
                )
        for group_field in ("ssh_ingress_security_group_ids", "addl_security_groups"):
            for m, group in enumerate(networking.get(group_field) or []):
                _declare(
                    declared,
                    group,
                    builders_file,
                    f"{base}.networking.{group_field}[{m}]",
                    place,
                )
        _declare(
            declared,
            runtime.get("session_instance_profile"),
            builders_file,
            f"{base}.session_instance_profile",
            place,
        )
        _declare(
            declared,
            runtime.get("service_account_email"),
            builders_file,
            f"{base}.service_account_email",
            place,
        )
    backends = _read_yaml(root / "cfg" / "state-backends.yml") or {}
    for n, backend in enumerate(backends.get("state_backends") or []):
        if isinstance(backend, Mapping):
            _declare(
                declared,
                backend.get("bucket"),
                "cfg/state-backends.yml",
                f"state_backends[{n}].bucket",
                _place_of(backend.get("type") or backend.get("name"), places, {}),
            )
    bootstrap = _read_yaml(root / "bootstrap.yaml") or {}
    sections = bootstrap.get("sections") or {}
    for name, section in sorted(sections.items()):
        if not isinstance(section, Mapping) or section.get("wanted") is not True:
            continue
        place = by_cloud.get(name) if name in ("aws", "gcp") else None
        for key, value in sorted(section.items()):
            _declare(declared, value, "bootstrap.yaml", f"sections.{name}.{key}", place)
    for record in found.meta_state:
        if record["file"] == "meta-state/runtime-facts.yaml":
            _declare(
                declared,
                record["value"],
                record["file"],
                record["at"],
                record["place"],
                record_calls(record["file"], record["at"]),
            )
    for state in found.state_files:
        for value in state.record_values():
            if value["sense"] == "used":
                cloud = "gcp" if value["type"].startswith("google_") else "aws"
                _declare(
                    declared,
                    value["value"],
                    value["file"],
                    f"{value['address']}.{value['attribute']}",
                    by_cloud.get(cloud),
                    type_calls(value["type"]),
                )
    foundation: list[dict[str, Any]] = []
    aws = sections.get("aws") if isinstance(sections.get("aws"), Mapping) else None
    gcp = sections.get("gcp") if isinstance(sections.get("gcp"), Mapping) else None
    if aws and aws.get("wanted") is True:
        for key, calls in (
            ("read_role_name", _ROLES),
            ("write_role_name", _ROLES),
            ("instance_profile", _PROFILES),
        ):
            if aws.get(key):
                foundation.append(
                    _need(
                        str(aws[key]),
                        f"bootstrap.yaml sections.aws.{key}",
                        by_cloud.get("aws"),
                        calls,
                    )
                )
        if aws.get("oidc_provider_exists"):
            foundation.append(
                _need(
                    "token.actions.githubusercontent.com",
                    "bootstrap.yaml sections.aws.oidc_provider_exists",
                    by_cloud.get("aws"),
                    _OIDC,
                )
            )
    if gcp and gcp.get("wanted") is True:
        for key, calls in (("pool", _POOLS), ("provider", ()), ("read_account", _ACCOUNTS)):
            if gcp.get(key):
                foundation.append(
                    _need(
                        str(gcp[key]),
                        f"bootstrap.yaml sections.gcp.{key}",
                        by_cloud.get("gcp"),
                        calls,
                    )
                )
    for state in found.state_files:
        foundation.append(_need(state.arn, state.address, by_cloud.get("aws"), ()))
    return {"declarations": declared, "foundation": foundation}


# Where the names this configuration gives are read (research R7, "A name this
# configuration gives"; reading AC): exact names from the records, each with what it
# names. The tree declares no instance, storage or image series in cfg/, so no
# declared name is read; the build-name form is a pattern and is not matched.
NAME_SOURCES = (
    ("meta-state/instance-state.yaml", "instances.*.@key", "recorded instance"),
    (
        "meta-state/instance-state.yaml",
        "instances.*.current.launch_params.hostname",
        "recorded hostname",
    ),
    (
        "meta-state/instance-state.yaml",
        "instances.*.history[].launch_params.hostname",
        "recorded hostname",
    ),
    ("meta-state/lineage.yaml", "builds[].name", "recorded build name"),
    ("meta-state/lineage.yaml", "builds[].series", "recorded image series"),
    ("meta-state/storage.yaml", "storages.*.@key", "recorded storage"),
)


def read_names(root: Path) -> list[dict[str, Any]]:
    """Each exact name this configuration gives, from its records: ``name``,
    ``what`` it names, and the ``file`` and ``field`` that hold it."""
    names: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for file, at, what in NAME_SOURCES:
        document = _read_yaml(root / file)
        if document is None:
            continue
        for where, value, _, _ in _walk(document, at.split("."), [], None):
            if not isinstance(value, str) or not value or (value, what) in seen:
                continue
            seen.add((value, what))
            names.append({"name": value, "what": what, "file": file, "field": where})
    return names


# ------------------------------------------------------------------ the link


def candidates(resource: Mapping[str, Any]) -> set[str]:
    """The values a record, a declaration or a list may name a resource by: its
    identifier, the identifier's last part after ``/`` or ``:``, and its name."""
    return _candidates(resource)


def _candidates(resource: Mapping[str, Any]) -> set[str]:
    identifier = str(resource.get("identifier") or "")
    values = {identifier, identifier.rsplit("/", 1)[-1], identifier.rsplit(":", 1)[-1]}
    if resource.get("name"):
        values.add(str(resource["name"]))
    return {v for v in values if v}


def listed_by(value: str, place: str | None) -> str | None:
    """The listing call that lists a recorded identifier of this form (reading X), in
    its own cloud alone: a name Google Cloud holds may look like an id of EC2 (T158)."""
    cloud = str(place or "").split(":", 1)[0]
    for pattern, call in _LISTED_BY:
        if call.split(":", 1)[0] == cloud and pattern.search(value):
            return call
    return None


def _form_call(
    value: str, place: str | None, calls: Iterable[str], *, is_key: bool = False
) -> str | None:
    """The call whose id a value has the form of, where the form counts (T158): in its
    own cloud, and only from a field that can name that call's kind, or from one with
    no line of its own. A field that names kinds with names alone (a role, a bucket)
    gives a name, whatever it looks like; so does a storage's key (T152)."""
    if is_key:
        return None
    call, fields = listed_by(value, place), set(calls)
    return None if call is None or (fields and call not in fields) else call


# Reading AG (T091): what a record's or a declaration's field can name. A value joins
# a resource only in the value's own place, and only as research R7 allows ("A match
# is exact: an identifier, or a kind and a name"): an ARN or a self link names only
# the resource whose identifier it is; a value of a form `_LISTED_BY` knows in that
# place names only a resource of that call's kind, where its field can name that kind
# or has no line here (T158: a role's name may look like an instance's id); any other
# value names only one of a kind its field can name, by the resource's identifier, the
# identifier's last part or its name. A field with no line here names nothing by a bare
# value, so another project's resource that merely shares a name is never "recorded"
# nor "shared".
_STORAGE = (
    "aws:ec2:DescribeVolumes",
    "aws:efs:DescribeFileSystems",
    "aws:s3:ListBuckets",
    "gcp:compute.v1:compute.disks.aggregatedList",
    "gcp:file.v1:file.projects.locations.instances.list",
    "gcp:storage.v1:storage.buckets.list",
)
_BUCKETS = ("aws:s3:ListBuckets", "gcp:storage.v1:storage.buckets.list")
_IMAGES = ("aws:ec2:DescribeImages", "gcp:compute.v1:compute.images.list")
_INSTANCES = ("aws:ec2:DescribeInstances", "gcp:compute.v1:compute.instances.aggregatedList")
_NETWORKS = ("aws:ec2:DescribeVpcs", "gcp:compute.v1:compute.networks.list")
_SUBNETS = ("aws:ec2:DescribeSubnets", "gcp:compute.v1:compute.subnetworks.aggregatedList")
_FIREWALLS = ("aws:ec2:DescribeSecurityGroups", "gcp:compute.v1:compute.firewalls.list")
_ROLES = ("aws:iam:ListRoles",)
_PROFILES = ("aws:iam:ListInstanceProfiles",)
_OIDC = ("aws:iam:ListOpenIDConnectProviders",)
_ACCOUNTS = ("gcp:iam.v1:iam.projects.serviceAccounts.list",)
_POOLS = ("gcp:iam.v1:iam.projects.locations.workloadIdentityPools.list",)

# meta-state: by file, then by the field's last part (an index dropped); "" is the
# file's `@key` line, a storage by its name in the configuration
_RECORD_NAMES: dict[str, dict[str, tuple[str, ...]]] = {
    "meta-state/lineage.yaml": {"build_id": _IMAGES},
    "meta-state/instance-state.yaml": {"instance_id": _INSTANCES},
    "meta-state/storage.yaml": {"": _STORAGE},
    "meta-state/storage-state.yaml": {"bucket_name": _BUCKETS, "": _STORAGE},
    "meta-state/runtime-facts.yaml": {
        "network": _NETWORKS,
        "subnets": _SUBNETS,
        "security_groups": _FIREWALLS,
    },
}

# a state file's resources: by Terraform type; a last `*` is the type's family, whose
# identifier is the parent's (an `aws_s3_bucket_versioning`'s id is the bucket's name)
_TYPE_NAMES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("aws_s3_bucket*", ("aws:s3:ListBuckets",)),
    ("aws_iam_role", _ROLES),
    ("aws_iam_instance_profile", _PROFILES),
    ("aws_iam_openid_connect_provider", _OIDC),
    ("aws_instance", ("aws:ec2:DescribeInstances",)),
    ("aws_ebs_volume", ("aws:ec2:DescribeVolumes",)),
    ("aws_efs_file_system", ("aws:efs:DescribeFileSystems",)),
    ("aws_efs_access_point", ("aws:efs:DescribeAccessPoints",)),
    ("aws_security_group", ("aws:ec2:DescribeSecurityGroups",)),
    ("aws_vpc", ("aws:ec2:DescribeVpcs",)),
    ("aws_subnet", ("aws:ec2:DescribeSubnets",)),
    ("aws_ami", ("aws:ec2:DescribeImages",)),
    ("google_storage_bucket*", ("gcp:storage.v1:storage.buckets.list",)),
    ("google_compute_instance", ("gcp:compute.v1:compute.instances.aggregatedList",)),
    ("google_compute_disk", ("gcp:compute.v1:compute.disks.aggregatedList",)),
    ("google_compute_image", ("gcp:compute.v1:compute.images.list",)),
    ("google_compute_network", ("gcp:compute.v1:compute.networks.list",)),
    ("google_compute_subnetwork", ("gcp:compute.v1:compute.subnetworks.aggregatedList",)),
    ("google_compute_firewall", ("gcp:compute.v1:compute.firewalls.list",)),
    ("google_filestore_instance", ("gcp:file.v1:file.projects.locations.instances.list",)),
    ("google_service_account", _ACCOUNTS),
    ("google_iam_workload_identity_pool", _POOLS),
)

# the declarations: by file and field
_DECLARED_NAMES: tuple[tuple[str, re.Pattern[str], tuple[str, ...]], ...] = tuple(
    (file, re.compile(pattern), calls)
    for file, pattern, calls in (
        ("cfg/runtime-builders.yml", r"\.networking\.network$", _NETWORKS),
        ("cfg/runtime-builders.yml", r"\.subnet_id$", _SUBNETS),
        (
            "cfg/runtime-builders.yml",
            r"\.(ssh_ingress_security_group_ids|addl_security_groups)\[\d+\]$",
            _FIREWALLS,
        ),
        ("cfg/runtime-builders.yml", r"\.session_instance_profile$", _PROFILES),
        ("cfg/runtime-builders.yml", r"\.service_account_email$", _ACCOUNTS),
        ("cfg/state-backends.yml", r"\.bucket$", _BUCKETS),
        ("bootstrap.yaml", r"^sections\.\w+\.state_bucket$", _BUCKETS),
        ("bootstrap.yaml", r"^sections\.aws\.(read|write)_role_name$", _ROLES),
        ("bootstrap.yaml", r"^sections\.aws\.instance_profile$", _PROFILES),
        ("bootstrap.yaml", r"^sections\.gcp\.pool$", _POOLS),
        ("bootstrap.yaml", r"^sections\.gcp\.(read|write)_account$", _ACCOUNTS),
    )
)


def record_calls(file: str, at: str) -> tuple[str, ...]:
    """The calls whose resources a meta-state field can name (reading AG)."""
    lines = _RECORD_NAMES.get(file) or {}
    last = re.sub(r"\[\d+\]$", "", at.rsplit(".", 1)[-1])
    return lines.get(last) or lines.get("", ())


def record_lists(file: str, at: str) -> tuple[str, ...]:
    """The calls that list what a meta-state field records (T140): those of the field's
    own line. A storage's key (the ``""`` line) is a name in the configuration, which
    no call lists."""
    last = re.sub(r"\[\d+\]$", "", at.rsplit(".", 1)[-1])
    return (_RECORD_NAMES.get(file) or {}).get(last, ()) if last else ()


def is_storage_key(file: str, at: str) -> bool:
    """Whether a meta-state value is a storage's key (the ``""`` line): the name this
    configuration gives it, never the cloud's own (T152)."""
    lines = _RECORD_NAMES.get(file) or {}
    return "" in lines and re.sub(r"\[\d+\]$", "", at.rsplit(".", 1)[-1]) not in lines


def type_calls(tf_type: str) -> tuple[str, ...]:
    """The calls whose resources a state file's resource of this type can name."""
    for pattern, calls in _TYPE_NAMES:
        if tf_type == pattern or (pattern.endswith("*") and tf_type.startswith(pattern[:-1])):
            return calls
    return ()


def type_lists(tf_type: str) -> tuple[str, ...]:
    """The calls that list a state file's resource of this very type (T140); none for
    another member of a type's family, which only bears its parent's name."""
    return next((calls for pattern, calls in _TYPE_NAMES if pattern.rstrip("*") == tf_type), ())


def declared_calls(file: str, field: str) -> tuple[str, ...]:
    """The calls whose resources a declaration's field can name."""
    for name, pattern, calls in _DECLARED_NAMES:
        if file == name and pattern.search(field):
            return calls
    return ()


def _qualified(value: str) -> bool:
    """An ARN or a self link: a value that carries its own account or project."""
    return value.startswith(("arn:", "projects/", "//")) or "://" in value


# A Google resource's path, from its project on. Google lists one resource by its self
# link, its path, or its path with the project's number; a state file holds the first
# two.
_GOOGLE_PATH = re.compile(r"(?:^|/)projects/(?P<project>[^/]+)/(?P<rest>.+)$")


def _itself(value: str, resource: Mapping[str, Any]) -> bool:
    """Whether a qualified value is the resource's own identifier; for Google, also the
    same path in the place's project, written by its id or by its number."""
    identifier = str(resource.get("identifier") or "")
    if value == identifier:
        return True
    mine, its = _GOOGLE_PATH.search(value), _GOOGLE_PATH.search(identifier)
    if mine is None or its is None or mine["rest"] != its["rest"]:
        return False
    return f"gcp:{mine['project']}" == resource.get("place") and (
        its["project"] == mine["project"] or its["project"].isdigit()
    )


# T139: an identifier whose last part is a name that only its zone, region or location
# holds once: a Google path below one of those, or an ARN that carries a region. The
# last part of any other identifier (a global image's, a role's, a bucket's) is the
# only one of its kind in the place.
_WITHIN = re.compile(r"/(?:zones|regions|locations)/(?!global/)[^/]+/|^arn:[^:]*:[^:]*:[^:]+:")
# T158: the ARNs that end in an id AWS gives once: those of EC2 and EFS, but for four of
# EC2's types, which end in a name (AWS's Service Authorization Reference, 2026-12-17).
# How a value looks says nothing: `data-20261201` has the form of an id, and is a name.
_GIVES_AN_ID = re.compile(
    r"^arn:[^:]*:(?:ec2|elasticfilesystem):[^:]*:[^:]*:"
    r"(?!(?:group|key-pair|placement-group|role)/)"
)


def _ends_in(arn: str, an_id: str) -> bool:
    """Whether an ARN ends in an id AWS gives once, and this is that id."""
    return _GIVES_AN_ID.match(arn) is not None and re.split(r"[:/]", arn)[-1] == an_id


def is_identity(value: str, resource: Mapping[str, Any]) -> bool:
    """Whether a value that names the resource names that one only: its identifier, or
    its identifier's last part where no other resource of the kind can have the same.
    Anything else that ``names`` joins is a match by name alone (T139)."""
    if _itself(value, resource):
        return True
    identifier = str(resource.get("identifier") or "")
    if value not in {identifier.rsplit("/", 1)[-1], identifier.rsplit(":", 1)[-1]}:
        return False
    return _ends_in(identifier, value) or _WITHIN.search(identifier) is None


_ARN = re.compile(
    r"^arn:[^:]*:(?P<service>[^:]*):(?P<region>[^:]*):(?P<account>[^:]*):(?P<rest>.+)$"
)


def is_written_as(value: str, resource: Mapping[str, Any]) -> bool:
    """Whether an identifier or an ARN the operator wrote is this resource's (T153;
    contracts/files.md, ``id`` of ``shared.yaml``). Beside the take's own identifier:
    the id EC2 or EFS gave (``sg-…``), a bucket's name, or a service account's address,
    where the take holds an ARN or a path; and the ARN, in the resource's own account
    and region, where the take holds that id (an image's or a snapshot's ARN names no
    account) or a bucket's name. A bare name that another kind could bear is no
    identifier (FR-014), also when it looks like an id (T158): it goes with its kind."""
    if _itself(value, resource):
        return True
    identifier, call = str(resource.get("identifier") or ""), call_of(resource)
    arn = _ARN.match(value)
    if arn is None:
        alone = _ends_in(identifier, value) or call in (*_BUCKETS, *_ACCOUNTS)
        return alone and is_identity(value, resource)
    if call == "aws:s3:ListBuckets":
        return arn["service"] == "s3" and arn["rest"] == identifier
    return (
        call.startswith(("aws:ec2:", "aws:efs:"))
        and _ends_in(value, identifier)
        and (not arn["account"] or resource.get("place") == f"aws:{arn['account']}")
        and resource.get("region") == arn["region"]
    )


def call_of(resource: Mapping[str, Any]) -> str:
    """The call that listed a resource: its kind without the member."""
    return ":".join(str(resource.get("kind") or "").split(":")[:3])


def names(
    value: str,
    place: str | None,
    calls: Iterable[str],
    resource: Mapping[str, Any],
    *,
    is_key: bool = False,
) -> bool:
    """Whether a recorded or declared value, from ``place`` and a field that can name
    ``calls``' resources, names this resource (reading AG). A Google path without a
    host does not say which service it is of, so it names only a resource of those
    calls. A storage's key (``is_key``) is a name, whatever it looks like (T152), and
    so is a value with the form of an id of a kind the field cannot name (T158)."""
    if not value or place is None or resource.get("place") != place:
        return False
    fields = set(calls)
    if _qualified(value) and _itself(value, resource):
        return not (fields and value.startswith("projects/")) or call_of(resource) in fields
    call = _form_call(value, place, fields, is_key=is_key)
    allowed = {call} if call is not None else fields
    return call_of(resource) in allowed and value in _candidates(resource)


NAMED = "(named)"


def is_named(resource: Mapping[str, Any]) -> bool:
    """Whether a record gives only this resource's name, and the resource does not
    carry this configuration's mark: a question for the operator, not a record."""
    return str(resource.get("record_ref") or "").endswith(NAMED)


def _marked(resource: Mapping[str, Any], mark: str) -> bool:
    marks = resource.get("marks")
    return isinstance(marks, Mapping) and marks.get(MARK_TAG) == mark


def _lookups(value: str) -> set[str]:
    """What a value is looked up by: itself, and a Google path without its project."""
    path = _GOOGLE_PATH.search(value)
    return {value} if path is None else {value, f"projects/-/{path['rest']}"}


def _missing_from(record: Mapping[str, Any], values: Iterable[str], place: str) -> str | None:
    """The call that lists what an unmatched record names (T140): by the form of any of
    its values, where its field can name that form's kind (T158), else by what its
    field or its Terraform type names, in its own cloud. None for what no call lists:
    a storage by its key, and a part that only bears its parent's name (an
    ``aws_s3_bucket_versioning``)."""
    if record["is_key"]:
        return None
    for value in values:
        call = _form_call(value, place, record["calls"])
        if call is not None:
            return call
    cloud = place.split(":", 1)[0]
    return next((c for c in record["lists"] if c.split(":", 1)[0] == cloud), None)


_PRIORITY = {"arn": 0, "self_link": 1, "id": 2, "name": 3, "bucket": 4}


def link(
    resources: list[dict[str, Any]], found: Records, listed_calls: set[str], *, mark: str
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Set each resource's ``record_ref``; give the resources, the record-only
    resources and the findings (``recorded-not-found``). ``listed_calls`` holds the
    calls that answered (or answered empty) in the take; ``mark`` is the value this
    configuration's ``csis_config`` carries.

    A record of what the system made joins a resource by its identifier. By name alone
    it joins only one that carries the mark, and only when the record holds no
    identifier that says which one it made; any other namesake's reference ends in
    ``(named)``, which is no record: the operator is asked, and the record's own
    resource is still looked for (T139). A storage's key is always a name, also where
    it equals a bucket's identifier (T152)."""
    by_cloud = {p.cloud: p.id for p in found.places}
    named: list[dict[str, Any]] = []
    for record in found.meta_state:
        if record["stands"]:
            named.append(
                {
                    "value": record["value"],
                    "ref": f"{record['file']} {record['at']} ({record['sense']})",
                    "sense": record["sense"],
                    "place": record["place"],
                    "file": record["file"],
                    "at": record["at"],
                    "kind": f"record:{record['file']}",
                    "calls": record_calls(record["file"], record["at"]),
                    "lists": record_lists(record["file"], record["at"]),
                    "is_key": is_storage_key(record["file"], record["at"]),
                    "priority": 0,
                }
            )
    for state in found.state_files:
        for value in state.record_values():
            cloud = "gcp" if value["type"].startswith("google_") else "aws"
            named.append(
                {
                    "value": value["value"],
                    "ref": f"{value['file']} {value['address']} ({value['sense']})",
                    "sense": value["sense"],
                    "place": by_cloud.get(cloud),
                    "file": value["file"],
                    "at": f"{value['address']}.{value['attribute']}",
                    "kind": f"record:{value['type']}",
                    "calls": type_calls(value["type"]),
                    "lists": type_lists(value["type"]),
                    "is_key": False,
                    "priority": _PRIORITY.get(value["attribute"], 9),
                }
            )
    by_value: dict[str, list[dict[str, Any]]] = {}
    values_of: dict[str, list[str]] = {}
    for record in sorted(named, key=lambda r: (r["ref"], r["priority"])):
        values_of.setdefault(record["ref"], []).append(record["value"])
        for value in _lookups(record["value"]):
            by_value.setdefault(value, []).append(record)
    identified = {
        r["ref"]
        for r in named
        if _qualified(r["value"])
        or _form_call(r["value"], r["place"], r["calls"], is_key=r["is_key"]) is not None
    }
    matched_refs: set[str] = set()
    for resource in resources:
        looked = _candidates(resource) | _lookups(str(resource.get("identifier") or ""))
        hits: list[dict[str, Any]] = []
        only_named: list[dict[str, Any]] = []
        for record in (r for v in sorted(looked) for r in by_value.get(v, [])):
            if not names(
                record["value"],
                record["place"],
                record["calls"],
                resource,
                is_key=record["is_key"],
            ):
                continue
            sure = record["sense"] != "made" or (
                not record["is_key"] and is_identity(record["value"], resource)
            )
            if sure or (record["ref"] not in identified and _marked(resource, mark)):
                hits.append(record)
            else:
                only_named.append(record)
        matched_refs.update(r["ref"] for r in hits)
        if resource.get("record_ref"):
            continue
        made = sorted(r["ref"] for r in hits if r["sense"] == "made")
        namesakes = sorted(r["ref"] for r in only_named)
        used = sorted(r["ref"] for r in hits if r["sense"] != "made")
        if made:
            resource["record_ref"] = made[0]
        elif namesakes:
            resource["record_ref"] = f"{namesakes[0].removesuffix('(made)')}{NAMED}"
        elif used:
            resource["record_ref"] = used[0]
    record_only: list[dict[str, Any]] = []
    findings: list[dict[str, Any]] = []
    done: set[str] = set()
    default_place = by_cloud.get("aws") or next((r["place"] for r in resources), "aws:unknown")
    for record in sorted(named, key=lambda r: (r["ref"], r["priority"])):
        if record["sense"] != "made" or record["ref"] in matched_refs or record["ref"] in done:
            continue
        done.add(record["ref"])
        place = record["place"] or default_place
        call = _missing_from(record, values_of[record["ref"]], place)
        if call is not None and call in listed_calls:
            findings.append(
                {
                    "value": record["value"],
                    "file": record["file"],
                    "at": record["at"],
                    "place": place,
                    "reason": "recorded-not-found",
                    "listed_by": call,
                }
            )
            continue
        record_only.append(
            make_resource(
                place,
                "global",
                record["kind"],
                record["value"],
                seen_by=RECORD_ONLY,
                record_ref=record["ref"],
            )
        )
    return resources, record_only, findings
