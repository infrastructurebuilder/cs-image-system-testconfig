"""The GET-only Google Cloud sender (specification 002, T045).

Research R3, R4, R13; C5 of the analysis; data model "Request" and "Resource"; FR-001,
FR-002; SC-004; reading Y (tasks.md).

It can send GET and nothing else: ``request`` refuses any other method before anything
leaves, and the transport it is given has nothing but a ``get``. Nothing is enabled.
Every request carries the project as its quota project (``x-goog-user-project``) and
the take's id in its user agent, and is written, before its answer is read, as one
line of the take's ``requests.jsonl`` with ``http_method`` ``GET`` and ``allow_list``
``get``. The one request that is not a GET is the token refresh ``google-auth`` makes
to Google's sign-in service, which is not a call to the project: the sender has no way
to send it, it is not written, and with ``google-auth``'s own credential file it is a
named limit of the proof (research R13).

Which sign-in (T112): the access token in ``GOOGLE_OAUTH_ACCESS_TOKEN`` when the
environment has that variable, else ``google-auth``'s default sign-in. The token is the
operator's own (``gcloud auth print-access-token``) and is used as it stands: nothing
renews it, so with it not even the token refresh is made, and the script's only
requests to Google are its GETs. The variable set and blank is no sign-in at all: the
command that was to make the token failed, and the default sign-in is not read in its
place.

A URL is built from the pinned API description of the call (its ``rootUrl``,
``servicePath`` and ``path``): the project fills ``project``, ``projectId`` and a
``parent`` or ``name`` of ``projects/<project>``; a location (``-`` for every one, where
the API takes it) fills a ``parent`` or ``name`` of ``projects/<project>/locations/
<location>``; a region or zone fills ``region`` or ``zone``.
"""

from __future__ import annotations

import datetime
import json
import os
import re
import threading
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any, Protocol

from account_inventory import outcomes
from account_inventory.places import CloudError
from account_inventory.sender_aws import (
    MAX_ATTEMPTS,
    TRIPWIRE,
    Listing,
    SendRefused,
    keyed_digest,
    redact,
    singular,
)

GET = "get"
TOKEN_VARIABLE = "GOOGLE_OAUTH_ACCESS_TOKEN"
TOKEN_SIGN_IN = f"the token in {TOKEN_VARIABLE}"
DEFAULT_SIGN_IN = "the application-default sign-in"
EVERY_PAGE = frozenset({"resources", "scoped", "tags"})
_CREATED = ("creationTimestamp", "createTime", "timeCreated", "createdAt")
_PROJECT_PARAMETERS = ("project", "projectId", "projectsId")


class Transport(Protocol):
    def get(
        self, url: str, *, params: Mapping[str, Any], headers: Mapping[str, str]
    ) -> tuple[int, Any]: ...


def _now() -> datetime.datetime:
    return datetime.datetime.now(datetime.UTC)


def _iso(when: datetime.datetime) -> str:
    return when.astimezone(datetime.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def discovery_documents() -> Path:
    import googleapiclient  # the pinned descriptions travel with the pinned client

    return Path(googleapiclient.__file__).resolve().parent / "discovery_cache" / "documents"


def _methods(resources: Mapping[str, Any]) -> Any:
    for resource in resources.values():
        yield from (resource.get("methods") or {}).values()
        yield from _methods(resource.get("resources") or {})


class Descriptions:
    """The pinned API descriptions, read when a call needs one."""

    def __init__(self, directory: Path | None = None) -> None:
        self.directory = directory or discovery_documents()
        self._documents: dict[str, dict[str, Any]] = {}

    def method(self, api: str, method_id: str) -> tuple[dict[str, Any], dict[str, Any]]:
        document = self._documents.get(api)
        if document is None:
            document = json.loads((self.directory / f"{api}.json").read_text(encoding="utf-8"))
            self._documents[api] = document
        for method in _methods(document.get("resources") or {}):
            if method.get("id") == method_id:
                return document, method
        raise KeyError(f"{api} {method_id}")


def url_of(
    document: Mapping[str, Any], method: Mapping[str, Any], project: str, where: str | None
) -> str:
    """The method's URL for the project, at ``where`` (a location, region or zone)."""
    path = str(method.get("path") or "")

    def fill(match: re.Match[str]) -> str:
        name = match.group(1).lstrip("+")
        parameter = (method.get("parameters") or {}).get(name) or {}
        pattern = str(parameter.get("pattern") or "")
        if name in _PROJECT_PARAMETERS:
            return project
        if name in ("parent", "name"):
            if "locations" in pattern:
                return f"projects/{project}/locations/{where or '-'}"
            return f"projects/{project}"
        if name in ("region", "zone", "location", "locationsId"):
            return str(where)
        raise ValueError(f"a path parameter the sender cannot fill: {name}")

    filled = re.sub(r"\{([^}]+)\}", fill, path)
    return f"{document.get('rootUrl', '')}{document.get('servicePath', '')}{filled}"


def _short(text: Any) -> str | None:
    return str(text).rsplit("/", 1)[-1] if isinstance(text, str) and text else None


def identifier_of(item: Any, member: str, identity: str | None, key: bytes) -> tuple[str, bool]:
    """Reading Y for Google: the item's ``selfLink``; else its full resource name
    (``projects/...``); else the member the catalogue names; else its id or name;
    else the item itself when it is text; else a digest, flagged."""
    if isinstance(item, str):
        return item, False
    if isinstance(item, Mapping):
        if isinstance(item.get("selfLink"), str):
            return str(item["selfLink"]), False
        if isinstance(item.get("name"), str) and str(item["name"]).startswith("projects/"):
            return str(item["name"]), False
        if identity and isinstance(item.get(identity), (str, int)):
            return str(item[identity]), False
        one = singular(member)
        for name in (f"{one}Id", "id", "name"):
            if isinstance(item.get(name), (str, int)) and str(item[name]):
                return str(item[name]), False
    return keyed_digest(key, item), True


def _region_of(item: Any, scope_key: str | None, where: str | None) -> str:
    if scope_key and "/" in scope_key:
        return scope_key.split("/", 1)[1]
    if isinstance(item, Mapping):
        for name in ("zone", "region", "location"):
            short = _short(item.get(name))
            if short:
                return short
        found = re.search(r"/locations/([^/]+)/", str(item.get("name", "")))
        if found and found.group(1) != "-":
            return found.group(1)
    return where if where and where != "-" else "global"


class GcpSender:
    """The GET-only sender of the Google Cloud place."""

    def __init__(
        self,
        *,
        transport: Transport,
        place: str,
        project: str,
        take_id: str,
        log: Callable[[dict[str, Any]], None],
        key: bytes,
        descriptions: Descriptions | None = None,
        table: outcomes.Table | None = None,
        clock: Callable[[], datetime.datetime] = _now,
        sleep: Callable[[float], None] = lambda seconds: None,
    ) -> None:
        self.transport = transport
        self.place = place
        self.project = project
        self.take_id = take_id
        self.log = log
        self.key = key
        self.descriptions = descriptions or Descriptions()
        self.table = table or outcomes.load_table()
        self.clock = clock
        self.sleep = sleep
        self._lock = threading.Lock()

    @property
    def sign_in(self) -> str | None:
        """Which sign-in the transport reads with, when the transport says (T112)."""
        named = getattr(self.transport, "sign_in", None)
        return named if isinstance(named, str) and named else None

    def request(
        self,
        method: str,
        url: str,
        *,
        params: Mapping[str, Any],
        api: str,
        method_id: str,
        region: str,
        page: int = 1,
    ) -> tuple[int, Any]:
        """One request. Any method but GET raises ``SendRefused`` and nothing is sent."""
        if method.upper() != "GET":
            raise SendRefused(f"the Google sender sends GET only, not {method}")
        line = {
            "time": _iso(self.clock()),
            "place": self.place,
            "region": region,
            "service": api,
            "operation": method_id,
            "http_method": "GET",
            "allow_list": GET,
            "status": None,
            "page": page,
        }
        headers = {
            "x-goog-user-project": self.project,
            "x-goog-api-client": f"account-inventory/{self.take_id}",
            "User-Agent": f"account-inventory/{self.take_id}",
        }
        try:
            status, body = self.transport.get(url, params=dict(params), headers=headers)
        except CloudError:
            with self._lock:
                self.log(line)
            raise
        line["status"] = status
        with self._lock:
            self.log(line)
        return status, body

    def get(
        self,
        url: str,
        *,
        params: Mapping[str, Any],
        api: str,
        method: str,
        region: str,
        page: int = 1,
    ) -> tuple[int, Any]:
        return self.request(
            "GET", url, params=params, api=api, method_id=method, region=region, page=page
        )

    def _page(
        self,
        url: str,
        params: Mapping[str, Any],
        api: str,
        method_id: str,
        region: str,
        page: int,
        listing: Listing,
    ) -> tuple[int, Any]:
        attempt = 0
        while True:
            attempt += 1
            listing.attempts += 1
            status, body = self.get(
                url, params=params, api=api, method=method_id, region=region, page=page
            )
            if status == 200:
                return status, body
            verdict = self.table.judge("gcp", {"type": "http", "status": status, "body": body})
            if verdict.kind != "retry":
                return status, body
            if attempt >= MAX_ATTEMPTS:
                listing.retries_spent = True
                return status, body
            self.sleep(min(20.0, 0.5 * 2 ** (attempt - 1)))

    def list_call(self, entry: Mapping[str, Any], where: str | None = None) -> Listing:
        """One catalogue call at ``where`` (None for a global call), by its answer
        kind; every page for ``resources``."""
        call = str(entry["id"])
        _, api, method_id = call.split(":", 2)
        region = where if where else "global"
        kind = str(entry.get("answer_kind", "resources"))
        listing = Listing(call=call, region=region, answer_kind=kind)
        document, method = self.descriptions.method(api, method_id)
        url = url_of(document, method, self.project, where)
        params: dict[str, Any] = dict(entry.get("parameters") or {})
        if any(
            name in _PROJECT_PARAMETERS
            for name, p in (method.get("parameters") or {}).items()
            if p.get("location") == "query"
        ):
            for name in _PROJECT_PARAMETERS:
                if name in (method.get("parameters") or {}):
                    params[name] = self.project
        seen: set[str] = set()
        page = 0
        while True:
            page += 1
            try:
                status, body = self._page(url, params, api, method_id, region, page, listing)
            except CloudError as error:
                listing.error = error
                listing.cloud_answer = {"type": "exception", "name": error.code}
                if error.code in ("Timeout", "ReadTimeout", "ConnectTimeout"):
                    listing.cloud_answer = {"type": "timeout", "exception": error.code}
                return listing
            if status != 200:
                if page > 1 and not listing.retries_spent:
                    listing.truncated = True  # the list cannot be read to its end
                    listing.items = []
                    return listing
                listing.error = CloudError(f"HTTP {status}", status)
                listing.cloud_answer = {"type": "http", "status": status, "body": body}
                return listing
            if not isinstance(body, Mapping):  # a success that says nothing (T143)
                listing.items = []
                if page > 1:
                    listing.truncated = True
                    return listing
                listing.error = CloudError(f"HTTP {status}", status)
                listing.cloud_answer = {"type": "http", "status": status, "body": body}
                return listing
            listing.pages = page
            listing.unreachable.extend(outcomes.unreached(body, region))
            if kind not in EVERY_PAGE:
                return listing
            for wrapped in self._items(entry, body):
                if outcomes.is_placeholder(wrapped["__item"]):
                    listing.unreachable.append(str(wrapped["__item"]["name"]))
                else:
                    listing.items.append(wrapped)
            if len(listing.items) > TRIPWIRE:
                listing.items = []
                listing.oversized = True
                return listing
            token = body.get("nextPageToken")
            if not token:
                return listing
            if token in seen:
                listing.truncated = True
                listing.items = []
                return listing
            seen.add(str(token))
            params["pageToken"] = token

    def _items(self, entry: Mapping[str, Any], body: Mapping[str, Any]) -> list[Any]:
        at = str(entry.get("items_at") or "items")
        found = body.get(at)
        if isinstance(found, list):
            return [{"__item": item, "__scope": None} for item in found]
        if isinstance(found, Mapping):  # an aggregated list: a map from scope to its list
            items: list[Any] = []
            for scope, group in found.items():
                if not isinstance(group, Mapping):
                    continue
                for name, value in group.items():
                    if name != "warning" and isinstance(value, list):
                        items.extend(
                            {"__item": item, "__scope": str(scope), "__member": name}
                            for item in value
                        )
            return items
        return []

    def resources(self, entry: Mapping[str, Any], listing: Listing) -> list[dict[str, Any]]:
        """Each item as a Resource, its labels as ``marks``."""
        out = []
        for wrapped in listing.items:
            item = wrapped["__item"]
            member = wrapped.get("__member") or str(entry.get("items_at") or "items")
            kind = f"{listing.call}:{member}"
            safe = redact(item, None, self.key)
            identifier, flagged = identifier_of(item, member, entry.get("identity"), self.key)
            labels = item.get("labels") if isinstance(item, Mapping) else None
            marks = (
                {str(k): str(v) for k, v in labels.items()} if isinstance(labels, Mapping) else {}
            )
            other = (
                {k: v for k, v in safe.items() if k != "labels"}
                if isinstance(safe, Mapping)
                else {"value": safe}
            )
            created = next(
                (str(item[n]) for n in _CREATED if isinstance(item, Mapping) and item.get(n)), None
            )
            name = None
            if isinstance(item, Mapping):
                name = _short(item.get("name")) or (
                    str(item["displayName"]) if item.get("displayName") else None
                )
            out.append(
                outcomes.make_resource(
                    self.place,
                    _region_of(item, wrapped.get("__scope"), listing.region),
                    kind,
                    identifier,
                    seen_by=[listing.call],
                    name=name,
                    marks=marks,
                    created=created,
                    other=other,
                    flagged=flagged,
                )
            )
        return out


class AuthTransport:
    """The real transport, behind a ``get`` and nothing else. Its sign-in is read fresh
    each time one is made: the access token in ``GOOGLE_OAUTH_ACCESS_TOKEN`` when the
    environment has that variable (T112), else ``google-auth``'s default sign-in.

    The token is used as it stands. Nothing renews it: ``google-auth`` has nothing to
    renew it with, so no request is made to Google's sign-in service, and when Google
    stops taking the token the answer is the ``RefreshError`` an ended sign-in gives.
    The variable set and blank is ``CloudError("NoToken")``, never the default sign-in:
    whatever was to make the token failed, and reading with another sign-in would hide
    it. ``SCOPES`` is asked of the default sign-in only; a token carries its own."""

    SCOPES = ("https://www.googleapis.com/auth/cloud-platform.read-only",)

    def __init__(self, timeout: float = 60.0, environ: Mapping[str, str] | None = None) -> None:
        import google.auth
        from google.auth.exceptions import DefaultCredentialsError, RefreshError
        from google.auth.transport.requests import AuthorizedSession
        from google.oauth2.credentials import Credentials

        given = (os.environ if environ is None else environ).get(TOKEN_VARIABLE)
        credentials: Any
        if given is not None:
            if not given.strip():
                raise CloudError("NoToken")
            credentials = Credentials(token=given.strip())
            self.sign_in = TOKEN_SIGN_IN
        else:
            try:
                credentials, _ = google.auth.default(scopes=list(self.SCOPES))
            except DefaultCredentialsError as missing:
                raise CloudError("DefaultCredentialsError") from missing
            self.sign_in = DEFAULT_SIGN_IN
        self._session = AuthorizedSession(credentials)
        self._refresh_error = RefreshError
        self._timeout = timeout

    def get(
        self, url: str, *, params: Mapping[str, Any], headers: Mapping[str, str]
    ) -> tuple[int, Any]:
        import requests

        try:
            answer = self._session.get(
                url, params=dict(params), headers=dict(headers), timeout=self._timeout
            )
        except self._refresh_error as expired:
            raise CloudError("RefreshError") from expired
        except requests.Timeout as late:
            raise CloudError("Timeout") from late
        except requests.RequestException as failed:
            raise CloudError(type(failed).__name__) from failed
        try:
            body = answer.json()
        except ValueError:
            body = None
        return answer.status_code, body


class ProbeGetter:
    """The Google probe's getter: a fresh sign-in, on the GET-only sender's path."""

    def __init__(self, sender_factory: Callable[[], GcpSender]) -> None:
        self._factory = sender_factory

    def get(
        self, url: str, *, params: dict[str, Any], api: str, method: str, region: str
    ) -> tuple[int, Any]:
        return self._factory().get(url, params=params, api=api, method=method, region=region)
