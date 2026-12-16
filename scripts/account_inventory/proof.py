"""The read-only proof of a take (specification 002, T046).

Research R13; contracts/cli.md "`proof`"; decision D10; FR-001; SC-004; readings C and
Z (tasks.md).

Step 1 reads the take's own record, ``requests.jsonl``, and checks each line against
the allow-list it names: a ``catalogue`` line is an operation of the committed
catalogue whose ``send`` is ``yes``, or ``would-bill`` and allowed by the decisions
file; a ``state-files`` line is ``s3:GetObject`` of a bucket and key the take's
records name (reading Z: the line carries them); a ``session-probe`` line is one of
the three probes; ``audit-record`` is never a take's. Every Google line is a GET on
the list ``get``.

Step 2 asks CloudTrail's event history, through the guarded sender's
``audit-record`` allow-list (``cloudtrail:LookupEvents`` alone), in every region
that was on, for the events made with the access keys the take used between its
start and its end; every event whose user agent carries the take's id must be
read-only. It waits ``wait`` minutes after the take's end before it looks, and makes
no more than two lookups a second in a region. An event CloudTrail does not mark
read-only passes only when its source and name are a line of the reviewed table
``data/cloudtrail-labels.yaml`` (T106: a reading CloudTrail labels otherwise, each
line with its reason and source); it is named in ``proof.json`` all the same. Google
Cloud has no second step: its audit log is read with a POST, which the sender cannot
send.

``proof.json`` holds the result, both steps, and ``proof``'s own requests in the form
of ``requests.jsonl``. The take's own files are not written.
"""

from __future__ import annotations

import datetime
import json
import sys
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any, Protocol, TextIO

import yaml

from account_inventory import places as places_module
from account_inventory.places import CloudError, Place
from account_inventory.sender_aws import (
    AUDIT_RECORD,
    CATALOGUE,
    HOME_REGION,
    PROBES,
    SESSION_PROBE,
    STATE_FILES,
)
from account_inventory.store import Store

PASSED = "proof: passed"
FAILED = "proof: failed: {reason}"
OUTSIDE = "a request outside its allow-list"
NOT_A_GET = "a request that is not a GET"
A_WRITE = "a write in the audit record"
UNREADABLE = "the audit record could not be read"
GOOGLE_WHY = "the audit log is read with a POST, which the sender cannot send"
GET = "get"
LOOKUPS_A_SECOND = 2
LABELS = Path(__file__).resolve().parent / "data" / "cloudtrail-labels.yaml"
_LABEL_FIELDS = {"event_source", "event", "why", "source", "read_on"}
MAX_PAGES = 1_000  # a tripwire: an event history that never ends is not read


class Audit(Protocol):
    def call(
        self,
        service: str,
        operation: str,
        *,
        allow_list: str,
        region: str,
        parameters: dict[str, Any] | None = None,
        page: int = 1,
    ) -> dict[str, Any]: ...


def _now() -> datetime.datetime:
    return datetime.datetime.now(datetime.UTC)


def _time(text: str | None) -> datetime.datetime | None:
    if not text:
        return None
    return datetime.datetime.fromisoformat(str(text).replace("Z", "+00:00"))


def _took(seconds: float) -> str:
    whole = max(0, int(seconds))
    return f"{whole // 3600:02d}:{whole % 3600 // 60:02d}:{whole % 60:02d}"


# ------------------------------------------------------------------ step 1


def _aws_line_passes(
    line: Mapping[str, Any],
    catalogue: Mapping[str, Mapping[str, Any]],
    allowed: Collection[str],
    state_files: Collection[tuple[str, str]],
) -> bool:
    allow_list = line.get("allow_list")
    service, operation = str(line.get("service")), str(line.get("operation"))
    if allow_list == CATALOGUE:
        entry = catalogue.get(f"aws:{service}:{operation}")
        if entry is None:
            return False
        send = entry.get("send")
        return send == "yes" or (send == "would-bill" and str(entry.get("id")) in allowed)
    if allow_list == STATE_FILES:
        if (service, operation) != ("s3", "GetObject"):
            return False
        return (str(line.get("bucket")), str(line.get("key"))) in state_files
    if allow_list == SESSION_PROBE:
        return (service, operation) in PROBES
    return False  # audit-record is proof's alone; any other list is no list


def check_requests(
    lines: Iterable[Mapping[str, Any]],
    *,
    clouds: Mapping[str, str],
    catalogue: Mapping[str, Mapping[str, Any]],
    allowed: Collection[str],
    state_files: Collection[tuple[str, str]],
) -> str | None:
    """Step 1: ``None`` when every line passes the allow-list it names; else the
    first failing line's reason."""
    pairs = {(str(b), str(k)) for b, k in state_files}
    for line in lines:
        cloud = clouds.get(str(line.get("place")))
        if cloud == "gcp":
            if line.get("allow_list") != GET:
                return OUTSIDE
            if str(line.get("http_method")).upper() != "GET":
                return NOT_A_GET
            continue
        if cloud != "aws" or not _aws_line_passes(line, catalogue, allowed, pairs):
            return OUTSIDE
    return None


# ------------------------------------------------------------------ step 2


def _of_the_take(event: Mapping[str, Any], take_id: str) -> bool:
    try:
        detail = json.loads(str(event.get("CloudTrailEvent") or "{}"))
    except json.JSONDecodeError:
        detail = {}
    agent = str(detail.get("userAgent") or "") if isinstance(detail, Mapping) else ""
    return f"account-inventory/{take_id}" in agent


def _read_only(event: Mapping[str, Any]) -> bool:
    return str(event.get("ReadOnly")).lower() == "true"


def _source(event: Mapping[str, Any]) -> str:
    """The event's source (``iot.amazonaws.com``): the lookup's own field, else the
    event's record."""
    if event.get("EventSource"):
        return str(event["EventSource"])
    try:
        detail = json.loads(str(event.get("CloudTrailEvent") or "{}"))
    except json.JSONDecodeError:
        return ""
    return str(detail.get("eventSource") or "") if isinstance(detail, Mapping) else ""


def read_labels(path: Path = LABELS) -> frozenset[tuple[str, str]]:
    """The reviewed table of readings CloudTrail does not mark read-only (T106): a
    set of ``(event_source, event)``. Every line carries ``event_source``, ``event``,
    ``why``, ``source`` and ``read_on`` and nothing else, and names its pair once; a
    table that breaks this is a fault of the script."""
    loaded = yaml.safe_load(path.read_text(encoding="utf-8")) or []
    if not isinstance(loaded, list):
        raise ValueError("cloudtrail-labels.yaml is not a list")
    pairs: set[tuple[str, str]] = set()
    for line in loaded:
        if not isinstance(line, Mapping) or set(line) != _LABEL_FIELDS:
            raise ValueError("a line of cloudtrail-labels.yaml has the wrong fields")
        if not all(str(line[k]).strip() for k in _LABEL_FIELDS):
            raise ValueError("a line of cloudtrail-labels.yaml has an empty field")
        pair = (str(line["event_source"]), str(line["event"]))
        if pair in pairs:
            raise ValueError("a pair is named twice in cloudtrail-labels.yaml")
        pairs.add(pair)
    return frozenset(pairs)


class _Pace:
    """No more than two lookups a second in one region, by the injected clock."""

    def __init__(
        self, clock: Callable[[], datetime.datetime], sleep: Callable[[float], None]
    ) -> None:
        self.clock = clock
        self.sleep = sleep
        self.last: dict[str, datetime.datetime] = {}

    def wait(self, region: str) -> None:
        last = self.last.get(region)
        if last is not None:
            gap = 1 / LOOKUPS_A_SECOND - (self.clock() - last).total_seconds()
            if gap > 0:
                self.sleep(gap)
        self.last[region] = self.clock()


def read_audit(
    sender: Audit,
    *,
    regions: Sequence[str],
    access_keys: Sequence[str],
    take_id: str,
    started: datetime.datetime,
    ended: datetime.datetime,
    clock: Callable[[], datetime.datetime],
    sleep: Callable[[float], None],
    labels: Collection[tuple[str, str]] = frozenset(),
) -> tuple[str | None, dict[str, Any]]:
    """Step 2 for one AWS place: the reason it failed, or ``None``; and what was
    read. An event not marked read-only whose ``(source, name)`` is in ``labels`` is
    named under ``labelled``, not ``writes`` (T106)."""
    pace = _Pace(clock, sleep)
    seen = of_take = 0
    writes: list[dict[str, Any]] = []
    labelled: list[dict[str, Any]] = []

    def summary() -> dict[str, Any]:
        return {
            "regions": list(regions),
            "events": seen,
            "of_the_take": of_take,
            "writes": writes,
            "labelled": labelled,
        }

    if not access_keys:
        return UNREADABLE, summary()
    for region in regions:
        for access_key in access_keys:
            token: str | None = None
            for page in range(1, MAX_PAGES + 1):
                parameters: dict[str, Any] = {
                    "LookupAttributes": [
                        {"AttributeKey": "AccessKeyId", "AttributeValue": access_key}
                    ],
                    "StartTime": started,
                    "EndTime": ended,
                }
                if token:
                    parameters["NextToken"] = token
                pace.wait(region)
                try:
                    answer = sender.call(
                        "cloudtrail",
                        "LookupEvents",
                        allow_list=AUDIT_RECORD,
                        region=region,
                        parameters=parameters,
                        page=page,
                    )
                except CloudError:
                    return UNREADABLE, summary()
                for event in answer.get("Events") or []:
                    if not isinstance(event, Mapping):
                        continue
                    seen += 1
                    if not _of_the_take(event, take_id):
                        continue  # not the take's: not judged
                    of_take += 1
                    if not _read_only(event):
                        when = event.get("EventTime")
                        found = {
                            "region": region,
                            "source": _source(event),
                            "event": str(event.get("EventName")),
                            "time": when.isoformat()
                            if isinstance(when, datetime.datetime)
                            else str(when),
                        }
                        pair = (found["source"], found["event"])
                        (labelled if pair in labels else writes).append(found)
                token = answer.get("NextToken")
                if not token:
                    break
            else:
                return UNREADABLE, summary()
    return (A_WRITE if writes else None), summary()


def regions_on(take: Mapping[str, Any], place: str) -> list[str]:
    """The regions of ``place`` that were on; ``global`` is asked where the take sent
    it (``us-east-1``), which is always asked."""
    names = {HOME_REGION}
    for region in take.get("regions") or []:
        if (
            not isinstance(region, Mapping)
            or region.get("place") != place
            or region.get("status") != "on"
        ):
            continue
        name = str(region.get("name"))
        names.add(HOME_REGION if name == "global" else name)
    return sorted(names)


# ------------------------------------------------------------------ the subcommand


def _read_lines(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    return [
        json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]


def _state_files(directory: Path) -> set[tuple[str, str]]:
    path = directory / "records.json"
    if not path.is_file():
        return set()
    records = json.loads(path.read_text(encoding="utf-8"))
    return {
        (str(s.get("bucket")), str(s.get("key")))
        for s in records.get("state_files") or []
        if isinstance(s, Mapping)
    }


def prove(
    store: Store,
    take_id: str,
    *,
    places: Sequence[Place],
    catalogue: Mapping[str, Mapping[str, Any]],
    allowed: Collection[str],
    new_sender: Callable[[Callable[[dict[str, Any]], None]], Audit],
    clock: Callable[[], datetime.datetime] = _now,
    sleep: Callable[[float], None] = lambda seconds: None,
    wait: int = 15,
    stderr: TextIO | None = None,
    labels: Collection[tuple[str, str]] | None = None,
) -> int:
    """The subcommand ``proof``: 0 passed, 8 failed; ``Refusal(7, ...)`` with no AWS
    session (raised before ``proof.json`` is written)."""
    err = stderr if stderr is not None else sys.stderr
    known = read_labels() if labels is None else labels
    begun = clock()
    directory = store.take(take_id)
    take = json.loads((directory / "take.json").read_text(encoding="utf-8"))
    lines = _read_lines(directory / "requests.jsonl")
    requests: list[dict[str, Any]] = []
    record: dict[str, Any] = {
        "take": take_id,
        "proved_at": begun.isoformat(),
        "record": {"lines": len(lines), "passed": False},
        "audit_record": [],
        "requests": requests,
    }

    reason = check_requests(
        lines,
        clouds={p.id: p.cloud for p in places},
        catalogue=catalogue,
        allowed=allowed,
        state_files=_state_files(directory),
    )
    record["record"]["passed"] = reason is None

    if reason is None:
        started = _time(take.get("started")) or begun
        ended = (
            _time(take.get("ended")) or _time(lines[-1].get("time") if lines else None) or started
        )
        for place in places:
            if place.cloud == "gcp":
                record["audit_record"].append({"place": place.id, "read": False, "why": GOOGLE_WHY})
                continue
            if place.cloud != "aws":
                continue

            def make(log: Callable[[dict[str, Any]], None] = requests.append) -> Audit:
                return new_sender(log)

            places_module.probe_aws(make, place)  # Refusal(7) with no session
            sender = make()
            look_at = ended + datetime.timedelta(minutes=wait)
            if clock() < look_at:
                sleep((look_at - clock()).total_seconds())
            failed, summary = read_audit(
                sender,
                regions=regions_on(take, place.id),
                access_keys=[str(k) for k in take.get("access_keys_used") or []],
                take_id=take_id,
                started=started,
                ended=ended,
                clock=clock,
                sleep=sleep,
                labels=known,
            )
            record["audit_record"].append(
                {"place": place.id, "read": failed != UNREADABLE, **summary}
            )
            if failed is not None and reason is None:
                reason = failed

    record["result"] = "passed" if reason is None else f"failed: {reason}"
    record["took"] = _took((clock() - begun).total_seconds())
    store.write(directory / "proof.json", json.dumps(record, indent=2, sort_keys=True) + "\n")
    print(PASSED if reason is None else FAILED.format(reason=reason), file=err)
    print(f"took: {record['took']}", file=err)
    return 0 if reason is None else 8
