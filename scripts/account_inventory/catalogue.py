"""The catalogue: every listing call of both clouds, derived by rule (specification 002).

Research R2 (AWS) and R3 (Google Cloud); contracts/catalogue.md; data-model.md "Listing
call"; FR-001, FR-002; decision D2; decisions C3 and C4 and finding C6 of the analysis;
reading G.

- ``Sources`` says where the inputs are: the pinned botocore's ``data`` directory, the
  pinned API descriptions (``<api>.<version>.json``), AWS's public Service
  Authorization Reference (a directory laid out as the reference is served, an
  ``https://`` address, or None), and ``data``, the directory of the committed tables
  and the two committed catalogues.
- ``derive_aws(sources)`` and ``derive_gcp(sources)`` give the entries, sorted by id.
  A table line that breaks a rule raises ``ValueError``.
- ``build(sources)`` writes ``aws-catalogue.json`` and ``gcp-catalogue.json`` into
  ``sources.data``, sorted, so that the same input gives the same bytes.
- ``verify(sources, offline=...)`` gives the names of the committed files that differ
  from a new derivation. Offline it reads no reference: each AWS operation's IAM
  actions and their access level are taken from the committed catalogue, and
  everything else is derived again from the pinned packages and the tables.
- ``pinned_sources()`` gives the pinned packages' sources and the public reference.

Neither touches an account or the store. The reference is read into memory, never
written to disk.
"""

from __future__ import annotations

import datetime
import importlib.util
import json
import re
import urllib.request
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

AWS_CATALOGUE = "aws-catalogue.json"
GCP_CATALOGUE = "gcp-catalogue.json"
AWS_OVERRIDES = "aws-overrides.yaml"
GCP_OVERRIDES = "gcp-overrides.yaml"
WOULD_BILL = "would-bill.yaml"
NOT_A_LISTING = "not-a-listing.yaml"

REFERENCE_URL = "https://servicereference.us-east-1.amazonaws.com/"

DATA = Path(__file__).resolve().parent / "data"

# The one call of the answer kind `tags` (decision C4): the Resource Groups Tagging
# API's `GetResources`, whose IAM action is `tag:GetResources`.
TAGS_CALL = "aws:resourcegroupstaggingapi:GetResources"
STATE_FILES = "state-files"

# The answer kinds an override line may write; `resources` and `setting` are the
# default and the rule, never written.
WRITTEN_KINDS = frozenset({"scoped", "offerings", "history", "view", "caller", "tags"})
OVERRIDE_KEYS = frozenset(
    {
        "call",
        "answer_kind",
        "parameters",
        "identity",
        "global",
        "location",
        "lists_what",
        "action",
        "why",
        "source",
        "read_on",
    }
)
REQUIRED_OVERRIDE_KEYS = ("call", "why", "source", "read_on")

READING_NAMES = ("List", "Describe", "Get")

# The access levels of the Service Authorization Reference, by the properties of an
# action. An operation is proven read-only when every action it maps to is List or
# Read.
LIST = "List"
READ = "Read"
WRITE = "Write"
PERMISSIONS = "Permissions management"
TAGGING = "Tagging"
READ_ONLY = (LIST, READ)
_NOT_READ_ONLY = (WRITE, PERMISSIONS, TAGGING)
_WHY_EXCLUDED = {
    WRITE: "an action it maps to can write",
    PERMISSIONS: "an action it maps to manages permissions",
    TAGGING: "an action it maps to tags",
}
WHY_NOT_PROVEN = (
    "the Service Authorization Reference has no action for it, and no override maps one"
)

# Members of an answer that carry a continuation token, when the model describes no
# paging (research R2, "Paging").
_TOKEN_WORDS = ("token", "marker")

# Google Cloud: a path parameter that is the project, and the forms of `parent` and
# `name` that need only the project or the project and one location.
_PROJECT_PARAMETERS = frozenset({"project", "projectId"})
_PROJECT_ONLY = re.compile(r"^\^?projects/\[\^/\]\+\$?$")
_PROJECT_LOCATION = re.compile(r"^\^?projects/\[\^/\]\+/locations/\[\^/\]\+\$?$")
_GCP_LISTS = ("list", "aggregatedList")
_PRERELEASE = re.compile(r"^v(\d+)(?:p(\d+))?(alpha|beta)(\d*)$")


@dataclass(frozen=True)
class Sources:
    """Where the inputs of a derivation are."""

    botocore_data: Path
    discovery: Path
    reference: Path | str | None
    data: Path


def pinned_sources() -> Sources:
    """The pinned packages' models and descriptions, the public reference, and the
    committed tables."""
    botocore_spec = importlib.util.find_spec("botocore")
    google_spec = importlib.util.find_spec("googleapiclient")
    if botocore_spec is None or google_spec is None:
        raise RuntimeError("the pinned packages are not installed")
    botocore_dir = Path(next(iter(botocore_spec.submodule_search_locations or [])))
    google_dir = Path(next(iter(google_spec.submodule_search_locations or [])))
    return Sources(
        botocore_data=botocore_dir / "data",
        discovery=google_dir / "discovery_cache" / "documents",
        reference=REFERENCE_URL,
        data=DATA,
    )


# ------------------------------------------------------------------- the tables


def _read_yaml(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def _text(value: Any, what: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{what}: not a written text")
    return value


def _date(value: Any, what: str) -> str:
    if isinstance(value, datetime.date):
        return value.isoformat()
    if isinstance(value, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        datetime.date.fromisoformat(value)
        return value
    raise ValueError(f"{what}: read_on is not a date")


def _lines(path: Path, what: str) -> list[Mapping[str, Any]]:
    loaded = _read_yaml(path) if path.is_file() else None
    if loaded is None:
        return []
    if not isinstance(loaded, list) or not all(isinstance(x, Mapping) for x in loaded):
        raise ValueError(f"{what}: not a list of lines")
    return loaded


@dataclass(frozen=True)
class Override:
    """One line of an overrides table."""

    call: str
    why: str
    answer_kind: str | None
    parameters: Mapping[str, Any] | None
    identity: str | None
    is_global: bool
    lists_what: str | None
    actions: tuple[str, ...]
    location: str | None = None  # Google: the one location the call is sent to (T114)


def read_overrides(path: Path, cloud: str) -> dict[str, Override]:
    """The overrides table of ``cloud`` (``aws`` or ``gcp``), by call; a line that
    breaks a rule raises ``ValueError``."""
    found: dict[str, Override] = {}
    for n, line in enumerate(_lines(path, path.name), start=1):
        what = f"{path.name} line {n}"
        unknown = set(line) - OVERRIDE_KEYS
        if unknown:
            raise ValueError(f"{what}: keys it may not have: {sorted(unknown)}")
        for key in REQUIRED_OVERRIDE_KEYS:
            if key not in line:
                raise ValueError(f"{what}: no {key}")
        call = _text(line["call"], what)
        if not call.startswith(f"{cloud}:"):
            raise ValueError(f"{what}: not a call of {cloud}")
        if call in found:
            raise ValueError(f"{what}: {call} twice")
        _text(line["why"], what)
        _text(line["source"], what)
        _date(line["read_on"], what)
        kind = line.get("answer_kind")
        if kind is not None:
            if kind not in WRITTEN_KINDS:
                raise ValueError(f"{what}: an answer kind it may not write: {kind!r}")
            if kind == "tags" and call != TAGS_CALL:
                raise ValueError(f"{what}: tags is {TAGS_CALL}'s alone")
        parameters = line.get("parameters")
        if parameters is not None and not isinstance(parameters, Mapping):
            raise ValueError(f"{what}: parameters is not a map")
        if kind == "scoped" and not parameters:
            raise ValueError(f"{what}: scoped names the parameter that limits the answer")
        identity = line.get("identity")
        if identity is not None:
            _text(identity, what)
        is_global = line.get("global", False)
        if not isinstance(is_global, bool):
            raise ValueError(f"{what}: global is true or false")
        lists_what = line.get("lists_what")
        if lists_what is not None:
            _text(lists_what, what)
            if kind != "view":
                raise ValueError(f"{what}: lists_what is for view alone")
        location = line.get("location")
        if location is not None:
            if cloud != "gcp":
                raise ValueError(f"{what}: location is for Google Cloud alone")
            if not re.fullmatch(r"[a-z][a-z0-9-]*", _text(location, what)):
                raise ValueError(f"{what}: location is one location's name")
        action = line.get("action")
        actions: tuple[str, ...] = ()
        if action is not None:
            if cloud != "aws":
                raise ValueError(f"{what}: action is for AWS alone")
            listed = [action] if isinstance(action, str) else action
            if not isinstance(listed, list) or not all(
                isinstance(a, str) and re.fullmatch(r"[a-z0-9-]+:[A-Za-z0-9]+", a) for a in listed
            ):
                raise ValueError(f"{what}: action is <prefix>:<Action>")
            actions = tuple(sorted(listed))
        found[call] = Override(
            call=call,
            why=line["why"],
            answer_kind=kind,
            parameters=dict(parameters) if parameters else None,
            identity=identity,
            is_global=is_global,
            lists_what=lists_what,
            actions=actions,
            location=location,
        )
    return found


def read_not_a_listing(path: Path) -> dict[str, str]:
    """``not-a-listing.yaml``: each call left out, with its reason."""
    found: dict[str, str] = {}
    for n, line in enumerate(_lines(path, path.name), start=1):
        what = f"{path.name} line {n}"
        if set(line) != {"call", "why"}:
            raise ValueError(f"{what}: a line has call and why, and nothing else")
        call = _text(line["call"], what)
        if not call.startswith("aws:") or call in found:
            raise ValueError(f"{what}: not an AWS call, or a call twice")
        found[call] = _text(line["why"], what)
    return found


@dataclass(frozen=True)
class WouldBill:
    """``would-bill.yaml``: the calls that bill, each with its price and source."""

    bills: Mapping[str, str]  # call or `<cloud>:<service>:*` -> its price and source

    def calls_named(self, cloud: str) -> set[str]:
        """The single calls of ``cloud`` the ``bills`` list names: not a whole
        service (``<cloud>:<service>:*``) and not ``state-files``."""
        return {
            call for call in self.bills if call.startswith(f"{cloud}:") and not call.endswith(":*")
        }

    def match(self, call: str) -> str | None:
        """The price line that covers ``call``, or None."""
        if call in self.bills:
            return self.bills[call]
        service = call.rsplit(":", 1)[0] + ":*"
        return self.bills.get(service)


def read_would_bill(path: Path) -> WouldBill:
    """``would-bill.yaml``, checked: every line has its price or its reason, its source
    and its date."""
    loaded = _read_yaml(path) if path.is_file() else None
    if loaded is None:
        return WouldBill(bills={})
    if not isinstance(loaded, Mapping) or set(loaded) != {"bills", "not_priced"}:
        raise ValueError(f"{path.name}: two lists, bills and not_priced")
    bills: dict[str, str] = {}
    for n, line in enumerate(loaded["bills"] or [], start=1):
        what = f"{path.name} bills line {n}"
        if not isinstance(line, Mapping) or set(line) != {"call", "price", "source", "read_on"}:
            raise ValueError(f"{what}: a line has call, price, source and read_on")
        call = _text(line["call"], what)
        if call != STATE_FILES and not re.fullmatch(r"(aws|gcp):[^:\s]+:[^:\s]+", call):
            raise ValueError(f"{what}: not a call")
        if call in bills:
            raise ValueError(f"{what}: {call} twice")
        price = _text(line["price"], what)
        source = _text(line["source"], what)
        read_on = _date(line["read_on"], what)
        bills[call] = f"on would-bill.yaml: {price} ({source}, read {read_on})"
    services: set[str] = set()
    for n, line in enumerate(loaded["not_priced"] or [], start=1):
        what = f"{path.name} not_priced line {n}"
        if not isinstance(line, Mapping) or set(line) != {"service", "why", "source", "read_on"}:
            raise ValueError(f"{what}: a line has service, why, source and read_on")
        service = _text(line["service"], what)
        if service in services:
            raise ValueError(f"{what}: {service} twice")
        services.add(service)
        _text(line["why"], what)
        _text(line["source"], what)
        _date(line["read_on"], what)
    return WouldBill(bills=bills)


# ----------------------------------------------------------- the reference (R2)

_Document = Mapping[str, Any]


class Reference:
    """AWS's Service Authorization Reference, read into memory: a directory laid out
    as the reference is served (``mapping.json`` and ``<service>.json``), or its
    public address (the index at the address itself)."""

    def __init__(self, location: Path | str) -> None:
        self._location = location
        self._documents: dict[str, _Document | None] = {}
        self._urls: dict[str, str] | None = None
        self._mapping: dict[str, str] | None = None

    def _is_url(self) -> bool:
        return isinstance(self._location, str) and self._location.startswith("https://")

    @staticmethod
    def _get(url: str) -> Any:
        request = urllib.request.Request(url, headers={"Accept": "application/json"})
        with urllib.request.urlopen(request, timeout=60) as answer:  # noqa: S310
            return json.loads(answer.read().decode("utf-8"))

    def _index(self) -> dict[str, str]:
        if self._urls is None:
            assert isinstance(self._location, str)
            listed = self._get(self._location)
            self._urls = {
                str(item["service"]): str(item["url"])
                for item in listed
                if isinstance(item, Mapping) and "service" in item and "url" in item
            }
        return self._urls

    def mapping(self) -> dict[str, str]:
        """The prefix for each SDK service name (``mapping.json``), when it is there."""
        if self._mapping is None:
            loaded: Any = None
            if self._is_url():
                assert isinstance(self._location, str)
                try:
                    loaded = self._get(self._location.rstrip("/") + "/v1/mapping.json")
                except OSError:
                    loaded = None
            else:
                path = Path(self._location) / "mapping.json"
                if path.is_file():
                    loaded = json.loads(path.read_text(encoding="utf-8"))
            self._mapping = _boto3_prefixes(loaded)
        return self._mapping

    def has(self, prefix: str) -> bool:
        if self._is_url():
            return prefix in self._index()
        return (Path(self._location) / f"{prefix}.json").is_file()

    def document(self, prefix: str) -> _Document | None:
        """The service's document, or None when the reference has none."""
        if prefix not in self._documents:
            document: Any = None
            if self.has(prefix):
                if self._is_url():
                    document = self._get(self._index()[prefix])
                else:
                    path = Path(self._location) / f"{prefix}.json"
                    document = json.loads(path.read_text(encoding="utf-8"))
            self._documents[prefix] = document if isinstance(document, Mapping) else None
        return self._documents[prefix]

    def level_of(self, action: str) -> str | None:
        """The access level of ``<prefix>:<Action>``, or None when it is not there."""
        prefix, _, name = action.partition(":")
        document = self.document(prefix)
        if document is None:
            return None
        for item in document.get("Actions") or []:
            if isinstance(item, Mapping) and item.get("Name") == name:
                props = (item.get("Annotations") or {}).get("Properties") or {}
                if props.get("IsWrite"):
                    return WRITE
                if props.get("IsPermissionManagement"):
                    return PERMISSIONS
                if props.get("IsTaggingOnly"):
                    return TAGGING
                return LIST if props.get("IsList") else READ
        return None


def _boto3_prefixes(loaded: Any) -> dict[str, str]:
    """``mapping.json`` as the reference serves it, ``{"SDK": {"Python": {"Boto3":
    {<sdk name>: {"service": <prefix>, "url": ...}}}}}``, as a map from SDK name to
    prefix; empty when it is not that shape."""
    boto3: Any = loaded
    for key in ("SDK", "Python", "Boto3"):
        boto3 = boto3.get(key) if isinstance(boto3, Mapping) else None
    if not isinstance(boto3, Mapping):
        return {}
    return {
        str(name): str(entry["service"])
        for name, entry in boto3.items()
        if isinstance(entry, Mapping) and isinstance(entry.get("service"), str)
    }


def _level(levels: Iterable[str | None]) -> str | None:
    """One level for an operation: None when an action is not found; the first level
    that is not read-only; else Read when any action is Read; else List."""
    listed = list(levels)
    if not listed or any(level is None for level in listed):
        return None
    for level in _NOT_READ_ONLY:
        if level in listed:
            return level
    return READ if READ in listed else LIST


def _snake(name: str) -> str:
    from botocore import xform_name

    return xform_name(name)


def _reference_actions(
    reference: Reference, sdk_name: str, metadata: Mapping[str, Any], operation: str
) -> list[str]:
    """The IAM actions the reference gives for one operation, as ``<prefix>:<Action>``;
    none when it gives none."""
    prefix = reference.mapping().get(sdk_name)
    if prefix is None:
        for candidate in (metadata.get("signingName"), metadata.get("endpointPrefix"), sdk_name):
            if isinstance(candidate, str) and reference.has(candidate):
                prefix = candidate
                break
    if prefix is None:
        return []
    document = reference.document(prefix)
    if document is None:
        return []
    operations = document.get("Operations")
    if operations:
        method = _snake(operation)
        for item in operations:
            if not isinstance(item, Mapping):
                continue
            sdks = item.get("SDK") or []
            named = any(
                isinstance(s, Mapping) and s.get("Name") == sdk_name and s.get("Method") == method
                for s in sdks
            )
            if named or (not sdks and item.get("Name") == operation):
                authorised = sorted(
                    f"{a.get('Service')}:{a.get('Name')}"
                    for a in item.get("AuthorizedActions") or []
                    if isinstance(a, Mapping)
                )
                if authorised:
                    return authorised
                break  # listed with no actions: no mapping for it (reading T)
        else:
            return []  # the reference maps this service's operations, but not this one
    # No operation mapping (none for the service, or this operation listed with no
    # `AuthorizedActions`): the action of the same name under the service's prefix,
    # when the document has one; else none, and an override's `action` may map it.
    named_actions = {
        item.get("Name") for item in document.get("Actions") or [] if isinstance(item, Mapping)
    }
    return [f"{prefix}:{operation}"] if operation in named_actions else []


# ------------------------------------------------------------------ AWS (R2)

ProofOf = Callable[[str, str, Mapping[str, Any], str, Override | None], dict[str, Any]]


def _online_proof(reference: Reference) -> ProofOf:
    def proof(
        call: str, sdk: str, metadata: Mapping[str, Any], op: str, line: Override | None
    ) -> dict[str, Any]:
        actions = _reference_actions(reference, sdk, metadata, op)
        if not actions and line is not None and line.actions:
            actions = list(line.actions)
        level = _level(reference.level_of(a) for a in actions) if actions else None
        return {"actions": actions, "level": level}

    return proof


def _committed(data: Path, name: str) -> dict[str, dict[str, Any]]:
    path = data / name
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    rows = loaded if isinstance(loaded, list) else []
    return {
        row["id"]: row for row in rows if isinstance(row, dict) and isinstance(row.get("id"), str)
    }


def _offline_proof(data: Path) -> ProofOf:
    committed = _committed(data, AWS_CATALOGUE)

    def proof(
        call: str, sdk: str, metadata: Mapping[str, Any], op: str, line: Override | None
    ) -> dict[str, Any]:
        found = committed.get(call, {}).get("proof")
        if not isinstance(found, dict):
            return {"actions": [], "level": None}
        return {"actions": list(found.get("actions") or []), "level": found.get("level")}

    return proof


def _loader(botocore_data: Path) -> Any:
    from botocore.loaders import Loader

    return Loader(extra_search_paths=[str(botocore_data)], include_default_search_paths=False)


def _shape(model: Mapping[str, Any], name: str | None) -> Mapping[str, Any]:
    if name is None:
        return {}
    return model["shapes"].get(name, {})


def _sensitive(model: Mapping[str, Any], name: str | None) -> bool:
    seen: set[str] = set()
    todo = [name] if name else []
    while todo:
        current = todo.pop()
        if current in seen:
            continue
        seen.add(current)
        shape = _shape(model, current)
        if shape.get("sensitive"):
            return True
        for member in (shape.get("members") or {}).values():
            todo.append(member.get("shape"))
        for key in ("member", "key", "value"):
            if isinstance(shape.get(key), Mapping):
                todo.append(shape[key].get("shape"))
    return False


def _top_level_lists(model: Mapping[str, Any], output: Mapping[str, Any]) -> list[str]:
    return [
        name
        for name, member in (output.get("members") or {}).items()
        if _shape(model, member.get("shape")).get("type") == "list"
    ]


def _token_members(
    input_shape: Mapping[str, Any], output: Mapping[str, Any]
) -> dict[str, str] | None:
    """The input and output members that carry a continuation token, by name."""
    inputs = set((input_shape.get("members") or {}).keys())
    for name in (output.get("members") or {}).keys():
        if not any(word in name.lower() for word in _TOKEN_WORDS):
            continue
        for candidate in (name, name[4:] if name.lower().startswith("next") else None):
            if candidate and candidate in inputs:
                return {"input": candidate, "output": name}
    return None


def _global_services(loader: Any) -> set[str]:
    """The endpoint prefixes the aws partition marks as not regionalised."""
    try:
        endpoints = loader.load_data("endpoints")
    except Exception:
        return set()
    found: set[str] = set()
    for partition in endpoints.get("partitions", []):
        if partition.get("partition") != "aws":
            continue
        for name, service in (partition.get("services") or {}).items():
            if service.get("isRegionalized") is False:
                found.add(name)
    return found


def _aws_candidates(loader: Any) -> list[tuple[str, str, Mapping[str, Any], str, Any]]:
    """Rules 1 and 2: each operation named as a reading whose input has no required
    member, as (id, SDK name, metadata, operation, model)."""
    found = []
    for sdk in sorted(loader.list_available_services("service-2")):
        model = loader.load_service_model(sdk, "service-2")
        for op, spec in sorted(model["operations"].items()):
            if not op.startswith(READING_NAMES):
                continue
            input_name = (spec.get("input") or {}).get("shape")
            if _shape(model, input_name).get("required"):
                continue
            found.append((f"aws:{sdk}:{op}", sdk, model["metadata"], op, model))
    return found


def derive_aws(sources: Sources, *, offline: bool = False) -> list[dict[str, Any]]:
    """The AWS catalogue's entries, by rule (research R2), sorted by id. Offline, or
    with no reference, each operation's actions and level come from the committed
    catalogue."""
    data = Path(sources.data)
    overrides = read_overrides(data / AWS_OVERRIDES, "aws")
    not_a_listing = read_not_a_listing(data / NOT_A_LISTING)
    would_bill = read_would_bill(data / WOULD_BILL)
    if offline or sources.reference is None:
        proof_of = _offline_proof(data)
    else:
        proof_of = _online_proof(Reference(sources.reference))

    loader = _loader(sources.botocore_data)
    global_prefixes = _global_services(loader)
    paginators: dict[str, Mapping[str, Any]] = {}
    candidates = _aws_candidates(loader)
    ids = {c[0] for c in candidates}
    for table, calls in (
        (AWS_OVERRIDES, set(overrides)),
        (NOT_A_LISTING, set(not_a_listing)),
        (WOULD_BILL, would_bill.calls_named("aws")),
    ):
        unknown = sorted(calls - ids)
        if unknown:
            raise ValueError(f"{table}: names calls the catalogue does not hold: {unknown}")

    entries = []
    for call, sdk, metadata, op, model in candidates:
        spec = model["operations"][op]
        line = overrides.get(call)
        if sdk not in paginators:
            try:
                paginators[sdk] = loader.load_service_model(sdk, "paginators-1").get(
                    "pagination", {}
                )
            except Exception:
                paginators[sdk] = {}
        output = _shape(model, (spec.get("output") or {}).get("shape"))
        input_shape = _shape(model, (spec.get("input") or {}).get("shape"))
        lists = _top_level_lists(model, output)

        entry: dict[str, Any] = {"id": call}
        is_global = metadata.get("endpointPrefix") in global_prefixes
        entry["scope"] = (
            "global" if is_global or (line is not None and line.is_global) else ("regional")
        )

        paginator = paginators[sdk].get(op)
        tokens = _token_members(input_shape, output)
        if paginator is not None:
            entry["paging"] = "model"
            result = paginator.get("result_key")
            items_at = result if isinstance(result, str) else (result or [None])[0]
            entry["items_at"] = items_at if items_at else (lists[0] if lists else None)
        else:
            entry["paging"] = "token" if tokens else "none"
            if tokens:
                entry["tokens"] = tokens
            entry["items_at"] = lists[0] if lists else None
        entry["sensitive"] = _sensitive(model, (spec.get("output") or {}).get("shape"))

        if line is not None and line.answer_kind is not None:
            entry["answer_kind"] = line.answer_kind
        else:
            entry["answer_kind"] = "resources" if lists else "setting"
        if line is not None:
            entry["why"] = line.why
            if line.parameters:
                entry["parameters"] = line.parameters
            if line.identity:
                entry["identity"] = line.identity
            if line.lists_what:
                entry["lists_what"] = line.lists_what

        proof = proof_of(call, sdk, metadata, op, line)
        entry["proof"] = proof
        level = proof["level"]
        price = would_bill.match(call)
        if call in not_a_listing:
            entry["send"], entry["send_why"] = "excluded", f"not a listing: {not_a_listing[call]}"
        elif level in _NOT_READ_ONLY:
            entry["send"], entry["send_why"] = "excluded", _WHY_EXCLUDED[level]
        elif level not in READ_ONLY:
            entry["send"], entry["send_why"] = "not-proven", WHY_NOT_PROVEN
        elif price is not None:
            entry["send"], entry["send_why"] = "would-bill", price
        else:
            entry["send"] = "yes"
        entries.append(entry)
    return sorted(entries, key=lambda e: e["id"])


# ------------------------------------------------------------- Google Cloud (R3)


def _version_key(version: str) -> tuple[int, int, int, int]:
    match = _PRERELEASE.match(version)
    if match is None:
        return (-1, -1, -1, -1)
    major, point, stage, number = match.groups()
    return (int(major), int(point or 0), 1 if stage == "beta" else 0, int(number or 0))


def _descriptions(discovery: Path) -> dict[str, dict[str, Mapping[str, Any]]]:
    """The API descriptions, by API and version."""
    found: dict[str, dict[str, Mapping[str, Any]]] = {}
    for path in sorted(Path(discovery).glob("*.json")):
        document = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(document, Mapping) or "resources" not in document:
            continue
        name = document.get("name")
        version = document.get("version")
        if not isinstance(name, str) or not isinstance(version, str):
            continue
        found.setdefault(name, {})[version] = document
    return found


def _versions_read(versions: Iterable[str]) -> list[str]:
    """Rule 5: every stable version; an API with none, at its newest. A version named
    for an alpha, a beta or a preview is not stable (Compute Engine ships a `preview`
    beside `v1`)."""
    listed = sorted(versions)
    stable = [v for v in listed if not any(w in v for w in ("alpha", "beta", "preview"))]
    if stable:
        return stable
    return [max(listed, key=_version_key)] if listed else []


def _methods(resources: Mapping[str, Any]) -> Iterable[tuple[str, Mapping[str, Any]]]:
    for resource in resources.values():
        yield from (resource.get("methods") or {}).items()
        yield from _methods(resource.get("resources") or {})


def _gcp_scope(method: Mapping[str, Any]) -> str | None:
    """Rules 3 and 4: the method's scope when its path needs only the project and at
    most one location and it has no required query parameter but the project itself
    (`project` or `projectId`, the operator's decision A of 2026-12-12); else None."""
    project = False
    places: list[str] = []
    for name, parameter in (method.get("parameters") or {}).items():
        where = parameter.get("location")
        if where == "query":
            if parameter.get("required") is True:
                if name not in _PROJECT_PARAMETERS:
                    return None
                project = True
            continue
        if where != "path":
            continue
        pattern = parameter.get("pattern") or ""
        if name in _PROJECT_PARAMETERS:
            project = True
        elif name in ("parent", "name") and _PROJECT_ONLY.match(pattern):
            project = True
        elif name in ("parent", "name") and _PROJECT_LOCATION.match(pattern):
            project = True
            places.append("location")
        elif name == "region":
            places.append("regional")
        elif name == "zone":
            places.append("zonal")
        else:
            return None
    if not project or len(places) > 1:
        return None
    return places[0] if places else "global"


def _gcp_items_at(document: Mapping[str, Any], method: Mapping[str, Any]) -> str | None:
    ref = (method.get("response") or {}).get("$ref")
    schema = (document.get("schemas") or {}).get(ref) or {}
    properties = schema.get("properties") or {}
    arrays = [n for n, p in properties.items() if p.get("type") == "array"]
    of_things = [
        n
        for n in arrays
        if "$ref" in (properties[n].get("items") or {})
        or (properties[n].get("items") or {}).get("type") == "object"
    ]
    if of_things:
        return of_things[0]
    if "items" in properties and properties["items"].get("type") == "object":
        return "items"  # an aggregated list: a map from location to its list
    return arrays[0] if arrays else None


def derive_gcp(sources: Sources) -> list[dict[str, Any]]:
    """The Google Cloud catalogue's entries, by rule (research R3), sorted by id."""
    data = Path(sources.data)
    overrides = read_overrides(data / GCP_OVERRIDES, "gcp")
    would_bill = read_would_bill(data / WOULD_BILL)
    entries: dict[str, dict[str, Any]] = {}
    collections: dict[tuple[str, str], set[str]] = {}
    for api, versions in sorted(_descriptions(sources.discovery).items()):
        for version in _versions_read(versions):
            document = versions[version]
            for name, method in _methods(document.get("resources") or {}):
                if name not in _GCP_LISTS or method.get("httpMethod") != "GET":
                    continue
                scope = _gcp_scope(method)
                method_id = method.get("id")
                if scope is None or not isinstance(method_id, str):
                    continue
                call = f"gcp:{api}.{version}:{method_id}"
                collection = method_id.rsplit(".", 1)[0]
                collections.setdefault((f"{api}.{version}", collection), set()).add(name)
                parameters = method.get("parameters") or {}
                entries[call] = {
                    "id": call,
                    "scope": scope,
                    "proof": {"http": "GET"},
                    "answer_kind": "resources",
                    "items_at": _gcp_items_at(document, method),
                    "paging": "token" if "pageToken" in parameters else "none",
                    "sensitive": False,
                    "_collection": (f"{api}.{version}", collection, name),
                }
    # For each collection the widest method: aggregatedList over list.
    kept = {}
    for call, entry in entries.items():
        where, collection, name = entry.pop("_collection")
        if name == "list" and "aggregatedList" in collections[(where, collection)]:
            continue
        kept[call] = entry
    for table, calls in (
        (GCP_OVERRIDES, set(overrides)),
        (WOULD_BILL, would_bill.calls_named("gcp")),
    ):
        unknown = sorted(calls - set(kept))
        if unknown:
            raise ValueError(f"{table}: names calls the catalogue does not hold: {unknown}")
    for call, entry in kept.items():
        line = overrides.get(call)
        if line is not None:
            if line.answer_kind is not None:
                entry["answer_kind"] = line.answer_kind
            entry["why"] = line.why
            if line.parameters:
                entry["parameters"] = line.parameters
            if line.identity:
                entry["identity"] = line.identity
            if line.lists_what:
                entry["lists_what"] = line.lists_what
            if line.is_global:
                entry["scope"] = "global"
            if line.location:
                # The API refuses the wildcard `-` and has this one location (T114).
                if entry["scope"] != "location":
                    raise ValueError(
                        f"{GCP_OVERRIDES}: location is for a call that takes a location: {call}"
                    )
                entry["location"] = line.location
        price = would_bill.match(call)
        if price is not None:
            entry["send"], entry["send_why"] = "would-bill", price
        else:
            entry["send"] = "yes"
    return sorted(kept.values(), key=lambda e: e["id"])


# -------------------------------------------------------- build and verify


def _serialise(entries: list[dict[str, Any]]) -> bytes:
    text = json.dumps(sorted(entries, key=lambda e: e["id"]), indent=2, sort_keys=True)
    return (text + "\n").encode("utf-8")


def _derived(sources: Sources, *, offline: bool) -> dict[str, bytes]:
    return {
        AWS_CATALOGUE: _serialise(derive_aws(sources, offline=offline)),
        GCP_CATALOGUE: _serialise(derive_gcp(sources)),
    }


def build(sources: Sources) -> None:
    """Derive both catalogues and write the committed files into ``sources.data``."""
    files = _derived(sources, offline=sources.reference is None)
    data = Path(sources.data)
    for name, content in files.items():
        (data / name).write_bytes(content)


def verify(sources: Sources, *, offline: bool) -> list[str]:
    """The names of the committed files that differ from a new derivation; none when
    they match. Offline, the reference is not read."""
    files = _derived(sources, offline=offline or sources.reference is None)
    data = Path(sources.data)
    differ = []
    for name, content in files.items():
        path = data / name
        if not path.is_file() or path.read_bytes() != content:
            differ.append(name)
    return differ
