"""The sweep (specification 002, T047).

Data model "Region", "Listing-call outcome", "Resource"; research R4, R5, R7, R12;
FR-002, FR-003, FR-004, FR-018; SC-001; readings B, I, J and K (tasks.md).

``Sweep`` makes every catalogue call of a place in every region it belongs in, through
the place's sender, and gives one final outcome for each pair of call and region:

- a region that is ``off`` sends nothing: every outcome there is ``answered-empty``,
  reason ``region-not-switched-on``; one that is ``changing`` is ``unread``, reason
  ``region-changing``; what belongs to no region is read once (``global``);
- a call whose ``send`` is ``would-bill`` and not allowed is ``would-bill``; one that is
  ``not-proven`` is ``unread``, reason ``not-proven-read-only``; an ``excluded`` call
  has no outcome (reading I);
- an answer is judged by the closed table: a held answer pauses the sweep and waits for
  the session, probing once a minute, and the held call is sent again; a refusal of
  the credentials is held while the probe is asked; a call throttled past its retries
  is put back once and tried alone at the end;
- ``--workers`` calls are in flight, never more than one for one service in one region.

``assemble`` then builds the take's resources (reading B): marks from the item, else
joined from the Tagging API's answer by ARN (C4); the same ARN listed by two calls is
one resource (reading J); ``belongs_to`` from ``parents.yaml``, every parent the
items name (T141), one the take did not see too when there are several (T151);
``bills`` from ``billing.yaml``, ``unknown`` for a kind with no entry.
"""

from __future__ import annotations

import datetime
import socket
import sys
import threading
from collections.abc import Callable, Iterable, Mapping
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, TextIO

import jmespath
import jmespath.exceptions
import yaml

from account_inventory import outcomes
from account_inventory.sender_aws import Listing

DATA = Path(__file__).resolve().parent / "data"
SESSION_LOST = "session lost"
NETWORK_LOST = "network lost"
TAGS_CALL = "aws:resourcegroupstaggingapi:GetResources"
WAITING = "waiting for a session: {cloud}, {minute:02d} of {total:02d} minutes"
WAITING_FOR_NETWORK = "waiting for the network: {cloud}, {minute:02d} of {total:02d} minutes"
# The failures that may be this machine's network rather than the cloud (T111): an
# endpoint not reached at all. Which it is, the control name below tells.
NETWORK_FAILURES = {
    "aws": frozenset({"EndpointConnectionError"}),
    "gcp": frozenset({"ConnectionError"}),
}
GCP_CONTROL = "www.googleapis.com"
NOT_READABLE = "not readable"


class SessionLost(Exception):
    """The wait for a session, or for the network, ran out: the take stops, unsettled."""


def wait_for_session(
    cloud: str,
    probe: Callable[[], bool],
    *,
    minutes: int,
    sleep: Callable[[float], None],
    stderr: TextIO,
    clock: Callable[[], datetime.datetime],
    told: str = WAITING,
) -> tuple[dict[str, Any], bool]:
    """The wait for a session (FR-018), or for the network (T111, ``told`` then
    ``WAITING_FOR_NETWORK``): the probe once a minute, each minute told on standard
    error, for at most ``minutes``. Gives the pause, as ``take.json`` records it, and
    whether what was waited for came back."""

    def iso() -> str:
        return clock().astimezone(datetime.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")

    began = iso()
    for minute in range(1, minutes + 1):
        print(told.format(cloud=cloud, minute=minute, total=minutes), file=stderr)
        sleep(60)
        if probe():
            return {"cloud": cloud, "started": began, "ended": iso(), "minutes": minute}, True
    return {"cloud": cloud, "started": began, "ended": iso(), "minutes": minutes}, False


@dataclass
class Task:
    entry: Mapping[str, Any]
    region: str  # the region of the outcome; `global` for what belongs to no region
    where: str | None = None  # Google: the location, region or zone the call is made at
    retried_after_expiry: int = 0


@dataclass
class Swept:
    calls: list[outcomes.CallOutcome] = field(default_factory=list)
    listings: list[tuple[Mapping[str, Any], Listing]] = field(default_factory=list)
    settings: list[dict[str, Any]] = field(default_factory=list)
    session_pauses: list[dict[str, Any]] = field(default_factory=list)
    network_pauses: list[dict[str, Any]] = field(default_factory=list)
    limits: list[str] = field(default_factory=list)
    stopped: str | None = None

    def empty_lines(self) -> list[dict[str, Any]]:
        return [
            {"call": c.call, "region": c.region, "reason": c.reason, "cloud_said": c.cloud_said}
            for c in self.calls
            if c.outcome == "answered-empty"
        ]

    def unread_lines(self) -> list[dict[str, Any]]:
        return [
            {"call": c.call, "region": c.region, "reason": c.reason, "ref": None}
            for c in self.calls
            if outcomes.counts_as_unread(c.outcome)
        ]


def _resolves(host: str) -> bool:
    try:
        socket.getaddrinfo(host, 443)
    except OSError:
        return False
    return True


def _reachable(host: str) -> bool:
    """Whether this machine reaches ``host`` at all: its name resolves and a connection
    to its port 443 opens (and is closed at once; nothing is sent on it)."""
    try:
        with socket.create_connection((host, 443), timeout=10):
            return True
    except OSError:
        return False


def service_of(call: str) -> str:
    return call.split(":")[1]


class Sweep:
    """One sweep of one place."""

    def __init__(
        self,
        *,
        cloud: str,
        sender: Any,
        probe: Callable[[], bool],
        allowed: Iterable[str] = (),
        table: outcomes.Table | None = None,
        workers: int = 24,
        session_wait: int = 30,
        network_wait: int = 60,
        clock: Callable[[], datetime.datetime] | None = None,
        sleep: Callable[[float], None] | None = None,
        stderr: TextIO | None = None,
        project_number: str | None = None,
        project_id: str | None = None,
        left_out: Iterable[str] = (),
        resolves: Callable[[str], bool] = _resolves,
        reachable: Callable[[str], bool] = _reachable,
        endpoint_host: Callable[[str, str], str | None] | None = None,
        progress: Callable[[int, int], None] | None = None,
    ) -> None:
        self.cloud = cloud
        self.progress = progress  # told (done, of) as each call to be sent ends (T096)
        self._stop = threading.Event()  # set on an interrupt; no task starts after (T098)
        self.sender = sender
        self.probe = probe
        self.allowed = frozenset(allowed)
        self.table = table or outcomes.load_table()
        self.workers = max(1, workers)
        self.session_wait = session_wait
        self.network_wait = network_wait
        self.clock = clock or (lambda: datetime.datetime.now(datetime.UTC))
        self.sleep = sleep or (lambda seconds: None)
        self.stderr = stderr or sys.stderr
        self.project_number = project_number
        self.project_id = project_id  # Google names the project by either (T113)
        # the regions the operator's restriction left out, and their zones (T143)
        self.left_out = frozenset(left_out)
        self.resolves = resolves
        self.reachable = reachable
        self.endpoint_host = endpoint_host
        self.result = Swept()
        self._lock = threading.Lock()
        self._session = threading.Lock()
        self._session_generation = 0
        self._network = threading.Lock()
        self._network_generation = 0
        self._put_back: list[Task] = []

    # ------------------------------------------------------------------ helpers

    def _iso(self) -> str:
        return self.clock().astimezone(datetime.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")

    def _final(
        self,
        task: Task,
        outcome: str,
        reason: str | None,
        *,
        cloud_said: str | None = None,
        listing: Listing | None = None,
        started: str | None = None,
    ) -> None:
        line = outcomes.CallOutcome(
            call=str(task.entry["id"]),
            region=task.region,
            outcome=outcome,
            reason=reason,
            cloud_said=cloud_said,
            pages=listing.pages if listing else 0,
            items=len(listing.items) if listing else 0,
            attempts=listing.attempts if listing else 0,
            retried_after_expiry=task.retried_after_expiry,
            started=started,
            ended=self._iso() if started else None,
        )
        with self._lock:
            self.result.calls.append(line)

    def _wait_for_session(self, generation: int) -> None:
        """Pause: the probe once a minute, each time with a fresh reading of the
        sign-in; raises ``SessionLost`` when the wait runs out."""
        with self._session:
            if self._session_generation != generation:
                return  # another worker already waited, and the session is back
            if self.result.stopped:
                raise SessionLost
            pause, back = wait_for_session(
                self.cloud,
                self.probe,
                minutes=self.session_wait,
                sleep=self.sleep,
                stderr=self.stderr,
                clock=self.clock,
            )
            with self._lock:
                self.result.session_pauses.append(pause)
                if back:
                    self._session_generation += 1
                    return
                self.result.stopped = SESSION_LOST
            raise SessionLost

    def _control(self, task: Task) -> str:
        """A name this machine reaches whenever its network works: for AWS the region's
        STS endpoint (us-east-1's for what belongs to no region), for Google its API
        host."""
        if self.cloud == "aws":
            region = "us-east-1" if task.region == "global" else task.region
            return f"sts.{region}.amazonaws.com"
        return GCP_CONTROL

    def _network_lost(self, task: Task, listing: Listing) -> bool:
        """An endpoint not reached while the control name is not reached either: this
        machine's network, not the cloud's answer (T111)."""
        error = listing.error
        if error is None or error.code not in NETWORK_FAILURES.get(self.cloud, ()):
            return False
        return not self.reachable(self._control(task))

    def _wait_for_network(self, generation: int, control: str) -> None:
        """Pause as for a session (T111): the control name tried once a minute, for at
        most ``network_wait`` minutes; raises ``SessionLost`` when the wait runs out,
        the take then ``network lost``."""
        with self._network:
            if self._network_generation != generation:
                return  # another worker already waited, and the network is back
            if self.result.stopped:
                raise SessionLost
            pause, back = wait_for_session(
                self.cloud,
                lambda: self.reachable(control),
                minutes=self.network_wait,
                sleep=self.sleep,
                stderr=self.stderr,
                clock=self.clock,
                told=WAITING_FOR_NETWORK,
            )
            with self._lock:
                self.result.network_pauses.append(pause)
                if back:
                    self._network_generation += 1
                    return
                self.result.stopped = NETWORK_LOST
            raise SessionLost

    def _list(self, task: Task) -> Listing:
        if self.cloud == "aws":
            return self.sender.list_call(task.entry, task.region)
        return self.sender.list_call(task.entry, task.where)

    # ------------------------------------------------------------------ one call

    def run_task(self, task: Task, *, alone: bool = False) -> None:
        refused_before = False
        while True:
            if self.result.stopped:
                raise SessionLost
            if self._stop.is_set():
                return  # interrupted: nothing more is sent
            generation = self._session_generation
            network_generation = self._network_generation
            started = self._iso()
            listing = self._list(task)
            if listing.error is None and listing.cloud_answer is None:
                self._answered(task, listing, started)
                return
            if self._network_lost(task, listing):
                # this machine's network is gone: wait for it, then send the call again;
                # it never counts as unread because of the loss (T111)
                self._wait_for_network(network_generation, self._control(task))
                continue
            answer = listing.cloud_answer or {
                "type": "exception",
                "name": listing.error.code if listing.error else "unknown",
            }
            if (
                self.cloud == "aws"
                and listing.error is not None
                and listing.error.code == "EndpointConnectionError"
            ):
                answer = self._endpoint_answer(task)
            verdict = self.table.judge(
                self.cloud,
                answer,
                project_number=self.project_number,
                project_id=self.project_id,
                refused_before=refused_before,
            )
            if verdict.kind == "held":
                self._wait_for_session(generation)
                task.retried_after_expiry += 1
                continue
            if verdict.kind == "held-while-probed":
                if not self.probe():
                    self._wait_for_session(generation)
                    task.retried_after_expiry += 1
                    continue
                refused_before = True
                continue
            if verdict.kind == "retry":
                if not alone:
                    with self._lock:
                        self._put_back.append(task)
                    return
                verdict = self.table.judge(
                    self.cloud, outcomes.situation("throttled-after-retries")
                )
                self._final(
                    task,
                    str(verdict.outcome),
                    verdict.reason,
                    cloud_said=answer_said(answer),
                    listing=listing,
                    started=started,
                )
                return
            self._final(
                task,
                str(verdict.outcome),
                verdict.reason,
                cloud_said=verdict.cloud_said,
                listing=listing,
                started=started,
            )
            return

    def _endpoint_answer(self, task: Task) -> dict[str, Any]:
        host = (
            self.endpoint_host(service_of(str(task.entry["id"])), task.region)
            if self.endpoint_host
            else None
        )
        control = f"sts.{task.region}.amazonaws.com"
        unresolved = host is not None and not self.resolves(host) and self.resolves(control)
        return {
            "type": "endpoint-unresolved",
            "host": host,
            "control_host": control,
            "control_resolves": unresolved,
        }

    def _answered(self, task: Task, listing: Listing, started: str) -> None:
        if listing.truncated:
            verdict = self.table.judge(self.cloud, outcomes.situation("truncated"))
            self._final(
                task,
                "unread",
                verdict.reason,
                cloud_said="more, not followed",
                listing=listing,
                started=started,
            )
            return
        if listing.oversized:
            self._final(
                task,
                "unread",
                "oversized",
                cloud_said="more than 10000 items",
                listing=listing,
                started=started,
            )
            return
        # the places Google says it did not read: each is unread, the place asked with
        # what it did give, but one the operator's restriction left out (T143)
        places = [outcomes.place_named(named) for named in listing.unreachable]
        places = [task.region if place in ("", "-") else place for place in places]
        unread = [p for p in dict.fromkeys(places) if p not in self.left_out]
        if task.region in unread:
            self._final(
                task,
                "unread",
                "unreachable-location",
                cloud_said="unreachable",
                listing=listing,
                started=started,
            )
        else:
            self._final(task, "answered", None, listing=listing, started=started)
        with self._lock:
            self.result.listings.append((task.entry, listing))
            if listing.answer_kind == "setting":
                self.result.settings.append(
                    {"call": str(task.entry["id"]), "region": task.region, "answer": listing.answer}
                )
        for place in unread:
            if place != task.region:
                self._final(
                    Task(task.entry, place),
                    "unread",
                    "unreachable-location",
                    cloud_said="unreachable",
                )

    # ------------------------------------------------------------------ the whole place

    def _not_sent(self, task: Task) -> bool:
        send = task.entry.get("send")
        if send == "excluded":
            return True
        if send == "would-bill" and str(task.entry["id"]) not in self.allowed:
            self._final(task, "would-bill", "would-bill")
            return True
        if send == "not-proven":
            self._final(task, "unread", "not-proven-read-only")
            return True
        return False

    def run(self, tasks: list[Task], regions: Mapping[str, Mapping[str, Any]]) -> Swept:
        """Every task; ``regions`` by name, with their ``status``."""
        groups: dict[tuple[str, str], list[Task]] = {}
        for task in tasks:
            status = (regions.get(task.region) or {}).get("status", "on")
            if task.entry.get("send") == "excluded":
                continue
            if status == "off":
                self._final(
                    task,
                    "answered-empty",
                    "region-not-switched-on",
                    cloud_said=str(
                        (regions.get(task.region) or {}).get("status_source", "off")
                    ).split(";")[0],
                )
                continue
            if status == "changing":
                self._final(task, "unread", "region-changing", cloud_said="changing")
                continue
            if self._not_sent(task):
                continue
            groups.setdefault((service_of(str(task.entry["id"])), task.region), []).append(task)

        total = sum(len(group) for group in groups.values())
        done = [0]

        def work(group: list[Task]) -> None:
            for task in group:
                if self.result.stopped or self._stop.is_set():
                    return
                try:
                    self.run_task(task)
                except SessionLost:
                    return
                finally:
                    with self._lock:
                        done[0] += 1
                        if self.progress is not None:
                            self.progress(done[0], total)

        pool = ThreadPoolExecutor(max_workers=self.workers)
        try:
            for future in [pool.submit(work, group) for group in groups.values()]:
                future.result()
        except BaseException:
            # Ctrl-C (FR-018, reading AA): the queued groups are cancelled and the
            # running ones stop before their next call, so that nothing is sent after
            # the interrupt; the take then writes `interrupted`
            self._stop.set()
            pool.shutdown(wait=True, cancel_futures=True)
            raise
        pool.shutdown(wait=True)
        for task in list(self._put_back):
            if self.result.stopped or self._stop.is_set():
                break
            try:
                self.run_task(task, alone=True)
            except SessionLost:
                break
        for name, region in sorted(regions.items()):
            if region.get("status") == "off":
                self.result.limits.append(
                    f"region {name} is off ({str(region.get('status_source', '')).split(';')[0]})"
                )
        unsent = sum(1 for c in self.result.calls if c.outcome == "would-bill")
        if unsent:
            self.result.limits.append(f"{unsent} calls on the would-bill list were not made")
        return self.result


def answer_said(answer: Mapping[str, Any]) -> str | None:
    return str(answer.get("code") or answer.get("name") or answer.get("status") or "") or None


# ---------------------------------------------------------------- the tasks of a place


def aws_tasks(entries: Iterable[Mapping[str, Any]], regions: Iterable[str]) -> list[Task]:
    """Each AWS call in each region, a global call once."""
    names = [r for r in regions if r != "global"]
    tasks = []
    for entry in entries:
        if entry.get("scope") == "global":
            tasks.append(Task(entry, "global"))
        else:
            tasks.extend(Task(entry, name) for name in names)
    return tasks


def gcp_tasks(
    entries: Iterable[Mapping[str, Any]], regions: Iterable[str], zones: Iterable[str]
) -> list[Task]:
    """Each Google call at the widest place: global once; a location call once, with
    the wildcard ``-``, or at the one location its catalogue entry names when the API
    refuses the wildcard (T114); a regional call in each region; a zonal call in each
    zone."""
    tasks = []
    region_names = list(regions)
    zone_names = list(zones)
    for entry in entries:
        scope = entry.get("scope")
        if scope == "regional":
            tasks.extend(Task(entry, name, where=name) for name in region_names)
        elif scope == "zonal":
            tasks.extend(Task(entry, name, where=name) for name in zone_names)
        elif scope == "location":
            tasks.append(Task(entry, "global", where=str(entry.get("location") or "-")))
        else:
            tasks.append(Task(entry, "global"))
    return tasks


EVERY_LOCATION = "-"  # Google's own word for every location; for AWS, every region


def places_unread(
    sweep: Sweep, entries: Iterable[Mapping[str, Any]], answer: Mapping[str, Any]
) -> int:
    """When the regions could not be read (a Google project's regions or zones, T092;
    both of an AWS account's region readings, T102), each regional and zonal call is
    unread at ``-``, every location: by its own reason when it is not sent
    (would-bill, not proven), else by the reason the closed table gives the regions'
    list's answer when that is an unread one, else ``unknown-answer``. Gives how many
    calls it wrote."""
    verdict = sweep.table.judge(
        sweep.cloud, answer, project_number=sweep.project_number, project_id=sweep.project_id
    )
    unread = verdict.kind == "final" and verdict.outcome == "unread"
    reason = verdict.reason if unread and verdict.reason else outcomes.UNKNOWN
    written = 0
    for entry in entries:
        if entry.get("scope") not in ("regional", "zonal"):
            continue
        task = Task(entry, EVERY_LOCATION)
        if entry.get("send") == "excluded":
            continue
        written += 1
        if not sweep._not_sent(task):
            sweep._final(task, "unread", reason, cloud_said=verdict.cloud_said)
    return written


def api_service(call: str) -> str:
    """``gcp:compute.v1:...`` to ``compute.googleapis.com``."""
    return call.split(":")[1].split(".")[0] + ".googleapis.com"


def gcp_disabled_first(sweep: Sweep, tasks: list[Task], enabled: set[str]) -> list[Task]:
    """For each service that is not enabled one call is made; its answer is the reason
    for all of that service's calls (research R3). Gives the tasks still to make."""
    by_service: dict[str, list[Task]] = {}
    for task in tasks:
        by_service.setdefault(api_service(str(task.entry["id"])), []).append(task)
    left: list[Task] = []
    for service, group in sorted(by_service.items()):
        if service in enabled:
            left.extend(group)
            continue
        sendable = [t for t in group if t.entry.get("send") == "yes"]
        if not sendable:
            left.extend(group)
            continue
        first = min(sendable, key=lambda t: str(t.entry["id"]))  # the same call each take
        before = len(sweep.result.calls)
        sweep.run_task(first, alone=True)
        made = sweep.result.calls[before:]
        if not made or made[0].outcome == "answered":
            left.extend(t for t in group if t is not first)
            continue
        reason = made[0]
        sweep.result.limits.append(f"service {service} is not enabled ({reason.reason})")
        for task in group:
            if task is first:
                continue
            if task.entry.get("send") != "yes":
                left.append(task)  # would-bill and not-proven keep their own reason
                continue
            sweep._final(task, reason.outcome, reason.reason, cloud_said=reason.cloud_said)
    return left


# ---------------------------------------------------------------- the resources


def _read_table(name: str) -> list[dict[str, Any]]:
    loaded = yaml.safe_load((DATA / name).read_text(encoding="utf-8")) or []
    return [dict(x) for x in loaded if isinstance(x, Mapping)]


def billing_table() -> dict[str, str]:
    return {str(line["kind"]): str(line["bills"]) for line in _read_table("billing.yaml")}


def parents_table() -> list[dict[str, Any]]:
    return _read_table("parents.yaml")


def _values(item: Any, field_path: str) -> list[str]:
    expression = field_path.replace("[]", "[]")
    try:
        found = jmespath.search(expression, item)
    except jmespath.exceptions.JMESPathError:
        return []
    if found is None:
        return []
    flat: list[Any] = found if isinstance(found, list) else [found]
    out: list[str] = []
    for value in flat:
        if isinstance(value, list):
            out.extend(str(v) for v in value if v is not None)
        elif value is not None:
            out.append(str(value))
    return out


def assemble(
    resources: list[dict[str, Any]],
    tag_answers: Mapping[str, tuple[bool, Mapping[str, Mapping[str, str]]]],
    *,
    billing: Mapping[str, str] | None = None,
    parents: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """The take's resources, assembled (reading B). ``tag_answers`` holds, for each
    region, whether its Tagging API answer was read whole and its marks by ARN."""
    billing = billing_table() if billing is None else billing
    parents = parents_table() if parents is None else parents
    joined: dict[str, Mapping[str, str]] = {}
    for _, marks in tag_answers.values():
        joined.update(marks)
    # Reading J: the same ARN listed by two calls is one resource.
    merged: dict[tuple[str, str], dict[str, Any]] = {}
    out: list[dict[str, Any]] = []
    for resource in sorted(resources, key=lambda r: (str(r["seen_by"]), r["key"])):
        identifier = str(resource["identifier"])
        if identifier.startswith("arn:") and isinstance(resource.get("seen_by"), list):
            slot = (str(resource["place"]), identifier)
            first = merged.get(slot)
            if first is not None:
                first["seen_by"] = sorted(set(first["seen_by"]) | set(resource["seen_by"]))
                if first.get("marks") is None and resource.get("marks") is not None:
                    first["marks"] = resource["marks"]
                continue
            merged[slot] = resource
        out.append(resource)
    for resource in out:
        if resource.get("marks") is None:
            identifier = str(resource["identifier"])
            whole, _ = tag_answers.get(str(resource["region"]), (False, {}))
            if identifier in joined:
                resource["marks"] = dict(joined[identifier])
            elif whole:
                resource["marks"] = {}
            else:
                resource["marks"] = NOT_READABLE
        resource["bills"] = billing.get(str(resource["kind"]), "unknown")
        resource["key"] = (
            f"{resource['place']}/{resource['region']}/{resource['kind']}/{resource['identifier']}"
        )
    by_kind: dict[str, dict[str, dict[str, Any]]] = {}
    for resource in out:
        by_kind.setdefault(str(resource["kind"]), {})[str(resource["identifier"])] = resource
    # every parent of a part (T141): a volume attached to two machines, or a snapshot
    # behind two images, belongs to both, whatever order the cloud names them in. One
    # that is named and was not seen is kept beside the others (T151), by the key it
    # would have: dropped, the part would follow the parent that remains.
    belongs: dict[str, set[str]] = {}
    unseen: dict[str, set[str]] = {}
    for line in parents:
        kind, parent_kind = str(line["kind"]), str(line["parent_kind"])
        named_by = line.get("named_by")
        by_identifier = by_kind.get(parent_kind, {})
        by_field: dict[tuple[str, str, str], dict[str, Any]] = {}
        if named_by:
            # the value is a field of the other item, not its identifier (a security
            # group's identifier is its ARN, and its rule names its GroupId): looked
            # up in the same place and region (T122)
            by_field = {
                (str(other["place"]), str(other["region"]), value): other
                for other in by_identifier.values()
                for value in _values(other.get("other") or {}, str(named_by))
            }
        for resource in by_kind.get(kind, {}).values():
            values = _values(resource.get("other") or {}, str(line["field"]))
            if named_by:
                place, region = str(resource["place"]), str(resource["region"])
                found = [by_field.get((place, region, v)) for v in values]
            else:
                found = [by_identifier.get(v) for v in values]
            if line.get("direction") == "parent-names-child":
                for child in found:
                    if child is not None:
                        belongs.setdefault(child["key"], set()).add(resource["key"])
            else:
                where = f"{resource['place']}/{resource['region']}/{parent_kind}"
                for value, parent in zip(values, found, strict=True):
                    if parent is not None:
                        belongs.setdefault(resource["key"], set()).add(parent["key"])
                    else:
                        unseen.setdefault(resource["key"], set()).add(f"{where}/{value}")
    for resource in out:
        seen = belongs.get(resource["key"], set())
        every = seen | unseen.get(resource["key"], set())
        above = sorted(every if len(every) > 1 else seen)
        if above:
            resource["belongs_to"] = above[0] if len(above) == 1 else above
        resource["other_digest"] = outcomes.digest(resource.get("other") or {})
    return sorted(out, key=lambda r: r["key"])
