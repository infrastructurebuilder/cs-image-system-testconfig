"""The guarded AWS sender (specification 002, T044).

Research R2, R13; F1, C4 and C5 of the analysis; data model "Request" and "Resource";
FR-001, FR-002, FR-003; SC-004; decision D2; readings B, V and Y (tasks.md).

Every AWS request of a take leaves through this one object, and only through one of
four allow-lists:

- ``catalogue``: an operation of the committed catalogue whose ``send`` is ``yes``, or
  ``would-bill`` and allowed by name in the decisions file;
- ``state-files``: ``s3:GetObject`` alone, on the buckets and keys the records name;
- ``audit-record``: ``cloudtrail:LookupEvents`` alone, sent by ``proof``;
- ``session-probe``: ``sts:GetCallerIdentity``, ``account:ListRegions`` and
  ``ec2:DescribeRegions``.

The guard is a hook on botocore's request path (``provide-client-params``, the first
event of every operation of every client this sender makes): it raises before the
parameters are built, so a refused request is never signed, never sent and never
written. A request made on one of these clients other than through ``call`` has no
allow-list, and is refused the same way.

Each request the guard lets through is written as one line of the take's
``requests.jsonl`` when botocore has its answer and before the sender reads it
(``after-call``; ``after-call-error`` when none came): ``time``, ``place``,
``region``, ``service``, ``operation``, ``http_method``, ``allow_list``, ``status``,
``page``; a ``state-files`` line adds the ``bucket`` and ``key`` it read, which the
records name, so that the proof can check them (reading Z). The line holds no part of
an answer, no header and no credential. botocore's
own retries are off (one attempt a request), so each request is one line (reading Y);
a throttled page is tried again here, by the closed table's ``retried`` rows. The
sign-in's own requests (the portal's credentials, a token's renewal) are botocore's,
not the sender's, and are a named limit of the proof (research R13).
"""

from __future__ import annotations

import datetime
import hashlib
import hmac
import json
import re
import threading
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

import jmespath
import jmespath.exceptions
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from account_inventory import outcomes
from account_inventory.places import CloudError

CATALOGUE = "catalogue"
STATE_FILES = "state-files"
AUDIT_RECORD = "audit-record"
SESSION_PROBE = "session-probe"
ALLOW_LISTS = (CATALOGUE, STATE_FILES, AUDIT_RECORD, SESSION_PROBE)
PROBES = frozenset(
    {("sts", "GetCallerIdentity"), ("account", "ListRegions"), ("ec2", "DescribeRegions")}
)
HOME_REGION = "us-east-1"
TRIPWIRE = 10_000
MAX_ATTEMPTS = 5
# Every member whose name holds one of these is written only as a keyed digest
# (research R2), whatever its shape says.
SECRET_WORDS = ("password", "secret", "token", "userdata", "credential", "privatekey")
# Kinds that read every page; the others read the first page only (research R2).
EVERY_PAGE = frozenset({"resources", "scoped", "tags"})
# Reading V: DescribeInstances lists reservations; each instance is the item.
NESTED_ITEMS = {"aws:ec2:DescribeInstances": ("Reservations", "Instances", "ReservationId")}
# An instance AWS goes on listing for about an hour after it ended (T164): it is gone, so it
# is no resource. Every other state is one: a stopped machine still bills for its volumes.
_GONE = {"aws:ec2:DescribeInstances": "terminated"}
_CREATOR = ("CreatedBy", "Creator", "OwnerId", "Owner", "OwnerAccount", "OwnerAccountId")
_CREATED = (
    "CreateTime",
    "CreationTime",
    "CreatedTime",
    "CreationDate",
    "CreateDate",
    "CreatedAt",
    "LaunchTime",
)
_TAGS = ("Tags", "TagList", "tags", "TagSet")


class SendRefused(Exception):
    """A request the guard refused: nothing left, nothing was written."""


# The code a call's outcome carries when botocore, inside the call, asked to send a
# request of its own that the guard refused: nothing of it left, and the call is
# unread by the closed table (an answer no line matches), never a fault (T090).
NESTED_REFUSED = "NestedRequestRefused"


@dataclass
class Listing:
    """What one listing call gave in one region."""

    call: str
    region: str
    answer_kind: str
    pages: int = 0
    attempts: int = 0
    items: list[Any] = field(default_factory=list)
    answer: Any = None
    truncated: bool = False
    oversized: bool = False
    error: CloudError | None = None
    retries_spent: bool = False
    # The error as the closed table reads it (outcomes.Table.judge), when there was one.
    cloud_answer: dict[str, Any] | None = None
    # Google: the locations a list answer says it could not reach.
    unreachable: list[str] = field(default_factory=list)


def _state_of(item: Any) -> str | None:
    """An EC2 instance's ``State.Name``, or None."""
    state = item.get("State") if isinstance(item, Mapping) else None
    return str(state.get("Name")) if isinstance(state, Mapping) else None


def _now() -> datetime.datetime:
    return datetime.datetime.now(datetime.UTC)


def _iso(when: datetime.datetime) -> str:
    return when.astimezone(datetime.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def singular(member: str) -> str:
    if member.endswith("ies"):
        return member[:-3] + "y"
    if member.endswith("sses") or member.endswith("xes"):
        return member[:-2]
    if member.endswith("s") and not member.endswith("ss"):
        return member[:-1]
    return member


def keyed_digest(key: bytes, value: Any) -> str:
    """A digest keyed by the store's ``key``: the same value gives the same digest in
    two takes of one store, and means nothing outside it."""
    text = json.dumps(value, sort_keys=True, default=str).encode("utf-8")
    return "digest:" + hmac.new(key, text, hashlib.sha256).hexdigest()


def _secret_name(name: str) -> bool:
    folded = re.sub(r"[^a-z]", "", name.lower())
    return any(word in folded for word in SECRET_WORDS)


def redact(value: Any, shape: Any, key: bytes) -> Any:
    """``value`` with every sensitive part replaced by its keyed digest: a shape the
    model marks ``sensitive``, and every member whose name is on the short list."""
    if shape is not None and getattr(shape, "metadata", {}).get("sensitive"):
        return keyed_digest(key, value)
    type_name = getattr(shape, "type_name", None)
    if isinstance(value, Mapping):
        out: dict[str, Any] = {}
        members = getattr(shape, "members", None) if type_name == "structure" else None
        value_shape = getattr(shape, "value", None) if type_name == "map" else None
        for name, item in value.items():
            if _secret_name(str(name)):
                out[str(name)] = keyed_digest(key, item)
                continue
            child = members.get(name) if members else value_shape
            out[str(name)] = redact(item, child, key)
        return out
    if isinstance(value, list):
        member = getattr(shape, "member", None) if type_name == "list" else None
        return [redact(item, member, key) for item in value]
    if isinstance(value, (datetime.datetime, datetime.date)):
        return value.isoformat()
    if isinstance(value, (bytes, bytearray)):
        return keyed_digest(key, value.hex())
    return value


def _marks(item: Mapping[str, Any]) -> dict[str, str] | None:
    """The item's own tags as a map; None when the item carries no tag member."""
    for name in _TAGS:
        if name not in item:
            continue
        tags = item[name]
        if isinstance(tags, Mapping):
            return {str(k): str(v) for k, v in tags.items()}
        if isinstance(tags, list):
            found: dict[str, str] = {}
            for tag in tags:
                if isinstance(tag, Mapping):
                    k = tag.get("Key", tag.get("key"))
                    v = tag.get("Value", tag.get("value"))
                    if k is not None:
                        found[str(k)] = "" if v is None else str(v)
            return found
    return None


def identifier_of(item: Any, member: str, identity: str | None, key: bytes) -> tuple[str, bool]:
    """The item's identifier, and whether it is a digest of the item (flagged): the ARN
    when the item has one; else the member the catalogue names; else (reading Y) the
    item's own id or name member by the list's name; else the item itself when it is
    text; else a digest of the item."""
    if isinstance(item, str):
        return item, False
    if isinstance(item, Mapping):
        for name in ("Arn", "ARN", "arn"):
            if isinstance(item.get(name), str) and str(item[name]).startswith("arn:"):
                return str(item[name]), False
        for name in sorted(item):
            if str(name).endswith(("Arn", "ARN")) and str(name)[:-3] == singular(member):
                if isinstance(item[name], str) and str(item[name]).startswith("arn:"):
                    return str(item[name]), False
        if identity and isinstance(item.get(identity), (str, int)):
            return str(item[identity]), False
        one = singular(member)
        for name in (f"{one}Id", f"{one}Name", "Id", "id", "Name", "name"):
            if isinstance(item.get(name), (str, int)) and str(item[name]):
                return str(item[name]), False
    return keyed_digest(key, item), True


def _name_of(item: Any, member: str, marks: Mapping[str, str] | None) -> str | None:
    if marks and marks.get("Name"):
        return marks["Name"]
    if isinstance(item, Mapping):
        for name in (f"{singular(member)}Name", "Name", "name"):
            if isinstance(item.get(name), str):
                return str(item[name])
    return None


_CREDENTIAL = re.compile(r"\bCredential=([^/,\s]+)/")


def _signed_with(request: Any) -> str | None:
    """The access key a signed request names in its ``Authorization`` header: a sign-in
    renewed during a take signs with another one (T146)."""
    header = getattr(request, "headers", {}).get("Authorization") if request is not None else None
    text = header.decode("latin-1") if isinstance(header, bytes) else str(header or "")
    found = _CREDENTIAL.search(text)
    return found.group(1) if found else None


class AwsSender:
    """The guarded sender of one place, on one botocore session."""

    def __init__(
        self,
        *,
        session: Any,
        place: str,
        catalogue: Mapping[str, Mapping[str, Any]],
        allowed: Iterable[str] = (),
        take_id: str,
        log: Callable[[dict[str, Any]], None],
        key: bytes,
        table: outcomes.Table | None = None,
        clock: Callable[[], datetime.datetime] = _now,
        sleep: Callable[[float], None] = lambda seconds: None,
    ) -> None:
        self.session = session
        self.place = place
        self.catalogue = catalogue
        self.allowed = frozenset(allowed)
        self.take_id = take_id
        self.log = log
        self.key = key
        self.table = table or outcomes.load_table()
        self.clock = clock
        self.sleep = sleep
        self.access_keys: set[str] = set()
        self._state_files: frozenset[tuple[str, str]] = frozenset()
        self._clients: dict[tuple[str, str], Any] = {}
        self._lock = threading.Lock()
        self._here = threading.local()

    # ------------------------------------------------------------------ the guard

    def permit_state_files(self, pairs: Iterable[tuple[str, str]]) -> None:
        """The buckets and keys the records name: the only objects ``state-files``
        lets through (reading C)."""
        self._state_files = frozenset((str(b), str(k)) for b, k in pairs)

    def _refuse_unless_listed(
        self, allow_list: str | None, service: str, operation: str, params: Mapping[str, Any]
    ) -> None:
        if allow_list not in ALLOW_LISTS:
            raise SendRefused(f"no allow-list: {service}:{operation}")
        if allow_list == CATALOGUE:
            entry = self.catalogue.get(f"aws:{service}:{operation}")
            if entry is None:
                raise SendRefused(f"not in the catalogue: {service}:{operation}")
            send = entry.get("send")
            if send == "would-bill" and entry["id"] in self.allowed:
                return
            if send != "yes":
                raise SendRefused(f"send is {send}: {service}:{operation}")
            return
        if allow_list == STATE_FILES:
            if (service, operation) != ("s3", "GetObject"):
                raise SendRefused(f"not a state-file read: {service}:{operation}")
            if (str(params.get("Bucket")), str(params.get("Key"))) not in self._state_files:
                raise SendRefused("a bucket or key the records do not name")
            return
        if allow_list == AUDIT_RECORD:
            if (service, operation) != ("cloudtrail", "LookupEvents"):
                raise SendRefused(f"not the audit record: {service}:{operation}")
            return
        if (service, operation) not in PROBES:
            raise SendRefused(f"not a session probe: {service}:{operation}")

    def _guard(self, params: Mapping[str, Any], model: Any, **_: Any) -> None:
        service = model.service_model.service_name
        operation = model.name
        here = getattr(self._here, "request", None)
        if here is None:
            raise SendRefused(f"not handed to the sender: {service}:{operation}")
        if (
            here.get("service") != service
            or here.get("operation") != operation
            or here.get("passed")
        ):
            # botocore's own request inside the call handed over (endpoint discovery's
            # DescribeEndpoints, S3's redirect): it passes only as a catalogue call
            # itself, of the same service, and is written as its own line (T090).
            if here.get("service") != service:
                raise SendRefused(f"not handed to the sender: {service}:{operation}")
            self._refuse_unless_listed(CATALOGUE, service, operation, params)
            nested = {
                "allow_list": CATALOGUE,
                "service": service,
                "operation": operation,
                "region": here["region"],
                "page": 1,
            }
            self._stamp(nested, model)
            self._nested().append(nested)
            return
        allow_list = here.get("allow_list")
        self._refuse_unless_listed(allow_list, service, operation, params)
        if allow_list == STATE_FILES:  # reading Z: the proof checks the object read
            here["object"] = {"bucket": str(params.get("Bucket")), "key": str(params.get("Key"))}
        self._stamp(here, model)

    def _stamp(self, request: dict[str, Any], model: Any) -> None:
        request["time"] = _iso(self.clock())
        request["http_method"] = str((getattr(model, "http", None) or {}).get("method", "POST"))
        request["passed"] = True

    def _nested(self) -> list[dict[str, Any]]:
        found = getattr(self._here, "nested", None)
        if found is None:
            found = []
            self._here.nested = found
        return found

    def _current(self) -> dict[str, Any] | None:
        """The request now in flight: botocore's own nested one while it lasts, else
        the one handed over."""
        nested = getattr(self._here, "nested", None)
        if nested:
            return nested[-1]
        return getattr(self._here, "request", None)

    def _sent(self, request: Any = None, **_: Any) -> None:
        signed = _signed_with(request)
        if signed is not None:
            self.access_keys.add(signed)
        here = self._current()
        if here is not None and here.get("passed"):
            here["sent"] = True

    def _failed(self, **_: Any) -> None:
        """``after-call-error``: written only when the request had left; one that
        failed before it was sent (a refusal inside the call) leaves no line (T090)."""
        nested = getattr(self._here, "nested", None)
        here = nested[-1] if nested else getattr(self._here, "request", None)
        if here is not None and not here.get("sent"):
            if nested:
                nested.pop()
            return
        self._written()

    def _written(self, http_response: Any = None, **_: Any) -> None:
        nested = getattr(self._here, "nested", None)
        here = nested.pop() if nested else getattr(self._here, "request", None)
        if not here or not here.get("passed") or here.get("written"):
            return
        status = getattr(http_response, "status_code", None)
        line = {
            "time": here["time"],
            "place": self.place,
            "region": here["region"],
            "service": here["service"],
            "operation": here["operation"],
            "http_method": here.get("http_method", "POST"),
            "allow_list": here["allow_list"],
            "status": status,
            "page": here["page"],
            **here.get("object", {}),
        }
        here["written"] = True
        with self._lock:
            self.log(line)

    def client(self, service: str, region: str) -> Any:
        """The client of ``service`` in ``region``, made once, with the guard on it."""
        with self._lock:
            made = self._clients.get((service, region))
            if made is not None:
                return made
            config = Config(
                user_agent_extra=f"account-inventory/{self.take_id}",
                retries={"total_max_attempts": 1, "mode": "standard"},
                connect_timeout=20,
                read_timeout=60,
            )
            made = self.session.create_client(service, region_name=region, config=config)
            events = made.meta.events
            events.register_first("provide-client-params", self._guard)
            events.register_last("before-send", self._sent)
            events.register_last("after-call", self._written)
            events.register_last("after-call-error", self._failed)
            self._clients[(service, region)] = made
            try:
                credentials = self.session.get_credentials()
                if credentials is not None and credentials.access_key:
                    self.access_keys.add(str(credentials.access_key))
            except BotoCoreError:
                pass
            return made

    # ------------------------------------------------------------------ one request

    def call(
        self,
        service: str,
        operation: str,
        *,
        allow_list: str,
        region: str,
        parameters: Mapping[str, Any] | None = None,
        page: int = 1,
    ) -> dict[str, Any]:
        """One request, one answer. Raises ``SendRefused`` before anything leaves, or
        ``CloudError`` when the cloud answered otherwise than with success."""
        params = dict(parameters or {})
        self._refuse_unless_listed(allow_list, service, operation, params)
        try:
            client = self.client(service, region if region != "global" else HOME_REGION)
        except BotoCoreError as error:
            # the client could not be made (a profile that is not there:
            # ProfileNotFound): no session, never a fault (T099)
            raise CloudError(type(error).__name__) from None
        method = getattr(client, _snake(client, operation) or "-", None)
        if method is None:
            raise SendRefused(f"no such operation: {service}:{operation}")
        self._here.request = {
            "allow_list": allow_list,
            "service": service,
            "operation": operation,
            "region": region,
            "page": page,
        }
        self._here.nested = []
        try:
            answer = method(**params)
        except ClientError as error:
            info = error.response.get("Error", {})
            status = error.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
            raise CloudError(str(info.get("Code") or status), status) from None
        except BotoCoreError as error:
            raise CloudError(type(error).__name__) from None
        except SendRefused:
            # refused inside the call: botocore's own request, not on the allow-list
            raise CloudError(NESTED_REFUSED) from None
        finally:
            self._here.request = None
            self._here.nested = []
        answer.pop("ResponseMetadata", None)
        return answer

    def _page(
        self,
        service: str,
        operation: str,
        region: str,
        params: Mapping[str, Any],
        page: int,
        listing: Listing,
    ) -> dict[str, Any]:
        """One page, tried again while the closed table says retry; the last refusal
        raised with ``retries_spent`` set."""
        attempt = 0
        while True:
            attempt += 1
            listing.attempts += 1
            try:
                return self.call(
                    service,
                    operation,
                    allow_list=CATALOGUE,
                    region=region,
                    parameters=params,
                    page=page,
                )
            except CloudError as error:
                verdict = self.table.judge("aws", answer_of(error))
                if verdict.kind != "retry":
                    raise
                if attempt >= MAX_ATTEMPTS:
                    listing.retries_spent = True
                    raise
                self.sleep(min(20.0, 0.5 * 2 ** (attempt - 1)))

    # ------------------------------------------------------------------ a listing call

    def _paging(
        self, service: str, operation: str, entry: Mapping[str, Any]
    ) -> dict[str, Any] | None:
        if entry.get("paging") == "model":
            try:
                return dict(self.session.get_paginator_model(service).get_paginator(operation))
            except Exception:  # noqa: BLE001 - a model with no paginator here
                return None
        tokens = entry.get("tokens")
        if entry.get("paging") == "token" and isinstance(tokens, Mapping):
            return {"input_token": tokens["input"], "output_token": tokens["output"]}
        return None

    def list_call(self, entry: Mapping[str, Any], region: str) -> Listing:
        """Make one catalogue call in one region by its answer kind."""
        call = str(entry["id"])
        _, service, operation = call.split(":", 2)
        kind = str(entry.get("answer_kind", "resources"))
        listing = Listing(call=call, region=region, answer_kind=kind)
        params: dict[str, Any] = dict(entry.get("parameters") or {})
        paging = self._paging(service, operation, entry) if kind in EVERY_PAGE else None
        seen_tokens: set[str] = set()
        page = 0
        while True:
            page += 1
            try:
                answer = self._page(service, operation, region, params, page, listing)
            except CloudError as error:
                listing.error = error
                listing.cloud_answer = answer_of(error)
                if page > 1 and listing.cloud_answer is not None:
                    verdict = self.table.judge("aws", listing.cloud_answer)
                    if (
                        verdict.kind == "final"
                        and verdict.outcome == "unread"
                        and verdict.reason == "unknown-answer"
                    ):
                        # a later page that cannot be read: the list is not read to its end
                        listing.truncated = True
                        listing.items = []
                return listing
            listing.pages = page
            if kind == "setting":
                listing.answer = redact(
                    answer, _output_shape(self.client(service, _home(region)), operation), self.key
                )
                return listing
            if kind in EVERY_PAGE:
                listing.items.extend(self._items(call, entry, answer))
                if kind != "tags" and len(listing.items) > TRIPWIRE:
                    listing.items = []
                    listing.oversized = True
                    return listing
            if kind not in EVERY_PAGE or paging is None:
                more = kind in EVERY_PAGE and paging is None and _says_more(answer)
                listing.truncated = bool(more)
                if more:
                    listing.items = []
                return listing
            inputs = _as_list(paging["input_token"])
            outputs = _as_list(paging["output_token"])
            values = [_search(o, answer) for o in outputs]
            more_results = paging.get("more_results")
            says_more = bool(_search(more_results, answer)) if more_results else any(values)
            if not says_more:
                return listing
            if not any(values):
                listing.truncated = True  # says there is more and gives nothing to follow
                listing.items = []
                return listing
            signature = json.dumps(values, sort_keys=True, default=str)
            if signature in seen_tokens:
                listing.truncated = True
                listing.items = []
                return listing
            seen_tokens.add(signature)
            for name, value in zip(inputs, values, strict=False):
                if value not in (None, ""):
                    params[name] = value
                else:
                    params.pop(name, None)

    def _items(self, call: str, entry: Mapping[str, Any], answer: Mapping[str, Any]) -> list[Any]:
        nested = NESTED_ITEMS.get(call)
        if nested is not None:
            outer, inner, keep = nested
            items = []
            for group in answer.get(outer) or []:
                for item in group.get(inner) or []:
                    items.append({**item, keep: group.get(keep)})
            return items
        at = entry.get("items_at")
        if not at:
            return []
        found = _search(str(at), answer)
        return list(found) if isinstance(found, list) else []

    def resources(self, entry: Mapping[str, Any], listing: Listing) -> list[dict[str, Any]]:
        """Each item of a ``resources`` or ``scoped`` listing as a Resource (reading
        B): what the item itself gives. ``belongs_to``, ``bills``, the joined marks
        and ``record_ref`` are the sweep's and the records'. ``marks`` is None when
        the item carries no tag member, for the sweep to join. An instance already
        terminated is left out (T164); the listing itself, and so the call's outcome,
        keeps it."""
        call = listing.call
        member = (
            NESTED_ITEMS[call][1]
            if call in NESTED_ITEMS
            else str(entry.get("items_at") or "items").split(".")[-1]
        )
        kind = f"{call}:{member}"
        _, service, operation = call.split(":", 2)
        shape = _item_shape(self.client(service, _home(listing.region)), operation, call, entry)
        region = "global" if entry.get("scope") == "global" else listing.region
        out = []
        for item in listing.items:
            if call in _GONE and _state_of(item) == _GONE[call]:
                continue
            safe = redact(item, shape, self.key)
            identifier, flagged = identifier_of(item, member, entry.get("identity"), self.key)
            marks = _marks(item) if isinstance(item, Mapping) else None
            other = (
                {k: v for k, v in safe.items() if k not in _TAGS}
                if isinstance(safe, Mapping)
                else {"value": safe}
            )
            creator = next(
                (
                    str(item[n])
                    for n in _CREATOR
                    if isinstance(item, Mapping) and isinstance(item.get(n), str)
                ),
                "unknown",
            )
            created = next(
                (
                    str(safe[n])
                    for n in _CREATED
                    if isinstance(safe, Mapping) and safe.get(n) is not None
                ),
                None,
            )
            resource = outcomes.make_resource(
                self.place,
                region,
                kind,
                identifier,
                seen_by=[call],
                name=_name_of(item, member, marks),
                creator=creator,
                created=created,
                other=other,
                flagged=flagged,
            )
            resource["marks"] = marks
            out.append(resource)
        return out

    def tag_marks(self, listing: Listing) -> dict[str, dict[str, str]]:
        """A ``tags`` listing's items as marks by ARN (decision C4); never resources."""
        marks: dict[str, dict[str, str]] = {}
        for item in listing.items:
            if isinstance(item, Mapping) and isinstance(item.get("ResourceARN"), str):
                marks[str(item["ResourceARN"])] = _marks(item) or {}
        return marks


TIMEOUTS = frozenset({"ReadTimeoutError", "ConnectTimeoutError", "ConnectionClosedError"})


def answer_of(error: CloudError) -> dict[str, Any]:
    """An AWS refusal as the closed table reads it."""
    if error.http_status is not None:
        return {"type": "error", "code": error.code, "http_status": error.http_status}
    if error.code in TIMEOUTS:
        return {"type": "timeout", "exception": error.code}
    return {"type": "exception", "name": error.code}


def _home(region: str) -> str:
    return HOME_REGION if region == "global" else region


def _snake(client: Any, operation: str) -> str:
    for snake, api in client.meta.method_to_api_mapping.items():
        if api == operation:
            return snake
    return ""


def _output_shape(client: Any, operation: str) -> Any:
    try:
        return client.meta.service_model.operation_model(operation).output_shape
    except Exception:  # noqa: BLE001
        return None


def _item_shape(client: Any, operation: str, call: str, entry: Mapping[str, Any]) -> Any:
    shape = _output_shape(client, operation)
    nested = NESTED_ITEMS.get(call)
    path = [nested[0], nested[1]] if nested else str(entry.get("items_at") or "").split(".")
    for part in path:
        if shape is None or getattr(shape, "type_name", None) != "structure":
            return None
        shape = shape.members.get(part)
        if shape is not None and getattr(shape, "type_name", None) == "list":
            shape = shape.member
    return shape


def _as_list(value: Any) -> list[str]:
    if value is None:
        return []
    return [str(v) for v in value] if isinstance(value, list) else [str(value)]


def _search(expression: str | None, answer: Any) -> Any:
    if not expression:
        return None
    try:
        return jmespath.search(expression, answer)
    except jmespath.exceptions.JMESPathError:
        return None


def _says_more(answer: Mapping[str, Any]) -> bool:
    """An answer whose model describes no paging and that says there is more."""
    if answer.get("IsTruncated") is True or answer.get("Truncated") is True:
        return True
    return any(
        isinstance(name, str) and re.search(r"(Token|Marker)$", name) and value not in (None, "")
        for name, value in answer.items()
    )


def endpoint_host(sender: AwsSender, service: str, region: str) -> str | None:
    """The host name of the endpoint ``service`` has in ``region``, by botocore's rule;
    no request is made."""
    try:
        url = sender.client(service, _home(region)).meta.endpoint_url
    except BotoCoreError:
        return None
    found = re.match(r"^https?://([^/:]+)", str(url))
    return found.group(1) if found else None
