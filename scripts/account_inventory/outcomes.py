"""The closed table of answers and the Listing-call outcome (specification 002, T039).

contracts/catalogue.md "`outcomes.yaml`: the closed table" (its one source, finding A1);
research R5; data-model.md "Listing-call outcome"; FR-002, FR-004, FR-018; reading I.

- ``load_table(path=None)`` reads ``data/outcomes.yaml``.
- ``Table.judge(cloud, answer, ...)`` maps one answer to a ``Verdict``: held, held
  while the session probe is asked, retried, or final with its outcome, its reason and
  what the cloud said. An answer that no line holds is ``unread``, reason
  ``unknown-answer``. Nothing is inferred from wording: a Google consumer is read from
  the ErrorInfo's ``metadata.consumer``, and only when that is missing from the
  documented sentence "in project N" that the rows of ``service-not-enabled`` and
  ``quota-project`` name. Google names a project by its number or by its id (the id
  when the request was counted against the project by id, as the sender's are): the
  consumer is this project when it is either (T113).
- ``unreached(body, where)``: the places a Google success says it did not read.
- ``CallOutcome`` is one line of ``calls.jsonl``.
- ``make_resource`` gives the data model's "Resource", the shape the senders, the
  records and the sweep all build.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

import yaml

OUTCOMES = Path(__file__).resolve().parent / "data" / "outcomes.yaml"

# The final outcomes (reading I). `unread` and `would-bill` count in **unread**.
FINAL = ("answered", "answered-empty", "unread", "would-bill")
UNREAD = frozenset({"unread", "would-bill"})
UNKNOWN = "unknown-answer"

# The order the groups are tried, and what a line of each gives.
GROUPS = ("held", "held_while_probed", "retried", "empty", "unread")
_KIND_OF = {"held": "held", "held_while_probed": "held-while-probed", "retried": "retry"}
_OUTCOME_OF = {"empty": "answered-empty", "unread": "unread"}
_WHEN_KEYS = frozenset(
    {
        "code",
        "exception",
        "http_status",
        "status",
        "error_reason",
        "domain",
        "consumer",
        "situation",
    }
)
_ERROR_INFO = "type.googleapis.com/google.rpc.ErrorInfo"
# Google's documented sentence for a disabled API names the project, by its number or
# by its id (6 to 30 lower-case letters, digits and hyphens, a letter first).
_IN_PROJECT = re.compile(r"\bin project ([a-z][a-z0-9-]{4,28}[a-z0-9]|\d+)(?![a-z0-9-])")


def counts_as_unread(outcome: str) -> bool:
    """Whether a final outcome counts in **unread** (``unread`` and ``would-bill``)."""
    return outcome in UNREAD


def situation(name: str) -> dict[str, str]:
    """The answer for a state the script observes itself, with no answer to read."""
    return {"type": "situation", "situation": name}


def region_status(list_regions: str | None, describe_regions: str | None) -> str:
    """A region's ``status``, ``on``, ``off`` or ``changing`` (data model "Region";
    reading K): ``off`` only when ``account:ListRegions`` and ``ec2:DescribeRegions``
    both say so; ``changing`` when the two disagree (T094). A region only one of them
    lists is read by that one."""
    if list_regions in ("ENABLING", "DISABLING"):
        return "changing"
    listed_off = list_regions == "DISABLED"
    described_off = describe_regions == "not-opted-in"
    if list_regions is None:
        return "off" if described_off else "on"
    if describe_regions is None:
        return "off" if listed_off else "on"
    if listed_off != described_off:
        return "changing"
    return "off" if listed_off else "on"


@dataclass(frozen=True)
class Verdict:
    kind: str  # final, held, held-while-probed, retry
    outcome: str | None = None
    reason: str | None = None
    cloud_said: str | None = None


@dataclass
class CallOutcome:
    """One Listing-call outcome (data model): ``outcome`` exactly one of the four
    final ones; ``reason`` required for every outcome but ``answered``;
    ``cloud_said`` never a resource's data."""

    call: str
    region: str
    outcome: str
    reason: str | None = None
    cloud_said: str | None = None
    pages: int = 0
    items: int = 0
    attempts: int = 0
    retried_after_expiry: int = 0
    started: str | None = None
    ended: str | None = None

    def __post_init__(self) -> None:
        if self.outcome not in FINAL:
            raise ValueError(f"not a final outcome: {self.outcome}")
        if self.outcome != "answered" and not self.reason:
            raise ValueError(
                f"an outcome {self.outcome} needs its reason: {self.call} {self.region}"
            )
        if self.outcome == "answered":
            self.reason = None

    def to_json(self) -> dict[str, Any]:
        return {
            "call": self.call,
            "region": self.region,
            "outcome": self.outcome,
            "reason": self.reason,
            "cloud_said": self.cloud_said,
            "pages": self.pages,
            "items": self.items,
            "attempts": self.attempts,
            "retried_after_expiry": self.retried_after_expiry,
            "started": self.started,
            "ended": self.ended,
        }


@dataclass(frozen=True)
class _Features:
    values: dict[str, Any] = field(default_factory=dict)
    reasons: frozenset[str] = frozenset()
    cloud_said: str | None = None


def _google_error(body: Any) -> Mapping[str, Any]:
    if isinstance(body, Mapping):
        error = body.get("error")
        if isinstance(error, Mapping):
            return error
    return {}


def _consumer(
    error: Mapping[str, Any],
    info: Mapping[str, Any],
    project_number: str | None,
    project_id: str | None,
) -> str | None:
    """``this-project`` when the consumer the answer names is this project, by its
    number or by its id; ``another`` when it names any other; None when it names
    none."""
    named: str | None = None
    metadata = info.get("metadata")
    if isinstance(metadata, Mapping) and isinstance(metadata.get("consumer"), str):
        named = str(metadata["consumer"]).rsplit("/", 1)[-1]
    else:
        found = _IN_PROJECT.search(str(error.get("message", "")))
        if found:
            named = found.group(1)
    if named is None:
        return None
    ours = {str(known) for known in (project_number, project_id) if known}
    return "this-project" if named in ours else "another"


def _features(
    cloud: str,
    answer: Mapping[str, Any],
    project_number: str | None,
    project_id: str | None = None,
) -> _Features:
    kind = answer.get("type")
    if kind == "error":
        code = answer.get("code")
        return _Features(
            {"code": code, "http_status": answer.get("http_status")},
            cloud_said=str(code) if code else None,
        )
    if kind == "http":
        status = answer.get("status")
        error = _google_error(answer.get("body"))
        reasons: set[str] = set()
        info: Mapping[str, Any] = {}
        for detail in error.get("details") or []:
            if isinstance(detail, Mapping) and detail.get("@type") == _ERROR_INFO:
                info = detail
                if isinstance(detail.get("reason"), str):
                    reasons.add(str(detail["reason"]))
        for legacy in error.get("errors") or []:
            if isinstance(legacy, Mapping) and isinstance(legacy.get("reason"), str):
                reasons.add(str(legacy["reason"]))
        values: dict[str, Any] = {"http_status": status, "status": error.get("status")}
        if info.get("domain"):
            values["domain"] = info.get("domain")
        values["consumer"] = (
            _consumer(error, info, project_number, project_id) if cloud == "gcp" else None
        )
        said = f"HTTP {status}" + (f" {sorted(reasons)[0]}" if reasons else "")
        return _Features(values, frozenset(reasons), said)
    if kind == "exception":
        return _Features({"exception": answer.get("name")}, cloud_said=str(answer.get("name")))
    if kind == "timeout":
        name = answer.get("exception")
        return _Features(
            {"situation": "timed-out", "exception": name}, cloud_said=str(name) if name else None
        )
    if kind == "not-sent":
        send = answer.get("send")
        observed = {"would-bill": "not-sent-would-bill", "not-proven": "not-sent-not-proven"}.get(
            str(send)
        )
        return _Features({"situation": observed})
    if kind == "region-status":
        status = region_status(answer.get("list_regions"), answer.get("describe_regions"))
        if status == "on":
            raise ValueError(
                f"a region that is on gives no outcome of its own: {answer.get('region')}"
            )
        observed = "region-disabled" if status == "off" else "region-changing"
        return _Features({"situation": observed}, cloud_said=str(answer.get("list_regions")))
    if kind == "endpoint-unresolved":
        # Only when a control name in the region resolves (research R5); otherwise
        # the network itself is in question, and no line holds that.
        return _Features(
            {"situation": "endpoint-unresolved" if answer.get("control_resolves") else None}
        )
    if kind == "location-not-listed":
        return _Features({"situation": "location-not-listed"})
    if kind == "record":
        if not answer.get("found"):
            observed = "recorded-not-found" if answer.get("kind_listed") else "record-only"
            return _Features({"situation": observed})
        return _Features({})
    if kind == "situation":
        return _Features({"situation": answer.get("situation")})
    return _Features({})


def _matches(when: Mapping[str, Any], features: _Features) -> bool:
    for key, wanted in when.items():
        if key == "error_reason":
            if wanted not in features.reasons:
                return False
        elif features.values.get(key) != wanted:
            return False
    return True


class Table:
    """The closed table, its lines in the order they are tried."""

    def __init__(self, lines: list[dict[str, Any]]) -> None:
        self.lines = lines

    def judge(
        self,
        cloud: str,
        answer: Mapping[str, Any],
        *,
        project_number: str | None = None,
        project_id: str | None = None,
        refused_before: bool = False,
    ) -> Verdict:
        features = _features(cloud, answer, project_number, project_id)
        for line in self.lines:
            if line["cloud"] != cloud or not _matches(line["when"], features):
                continue
            group = line["group"]
            if group == "held_while_probed" and refused_before:
                # The probe answered and the same refusal came again (research R5).
                second = self.judge(
                    cloud,
                    situation("refused-twice-while-the-probe-answers"),
                    project_number=project_number,
                    project_id=project_id,
                )
                return replace(second, cloud_said=features.cloud_said)
            if group in _KIND_OF:
                return Verdict(_KIND_OF[group], cloud_said=features.cloud_said)
            reason = line["reason"]
            # A would-bill call is its own final outcome, a kind of unread (reading I).
            result = "would-bill" if reason == "would-bill" else _OUTCOME_OF[group]
            return Verdict("final", result, reason, features.cloud_said)
        return Verdict("final", "unread", UNKNOWN, features.cloud_said)


def load_table(path: Path | None = None) -> Table:
    """Read the closed table; a line without its cloud, its ``when`` or its source, or
    with a key the table does not know, raises ``ValueError``."""
    with (path or OUTCOMES).open(encoding="utf-8") as handle:
        loaded = yaml.safe_load(handle)
    if not isinstance(loaded, Mapping):
        raise ValueError("outcomes.yaml: not a mapping of groups")
    unknown = set(loaded) - set(GROUPS)
    if unknown:
        raise ValueError(f"outcomes.yaml: groups it does not know: {sorted(unknown)}")
    lines: list[dict[str, Any]] = []
    for group in GROUPS:
        for raw in loaded.get(group) or []:
            if not isinstance(raw, Mapping):
                raise ValueError(f"outcomes.yaml: a line of {group} is not a mapping")
            when = raw.get("when")
            if raw.get("cloud") not in ("aws", "gcp") or not isinstance(when, Mapping) or not when:
                raise ValueError(
                    f"outcomes.yaml: a line of {group} lacks its cloud or its when: {raw}"
                )
            if set(when) - _WHEN_KEYS:
                raise ValueError(
                    f"outcomes.yaml: keys it does not know: {sorted(set(when) - _WHEN_KEYS)}"
                )
            source = raw.get("source")
            if not isinstance(source, str) or not source.strip():
                raise ValueError(f"outcomes.yaml: a line of {group} names no source: {raw}")
            line: dict[str, Any] = {
                "group": group,
                "cloud": raw["cloud"],
                "when": dict(when),
                "source": source,
            }
            if group in _OUTCOME_OF:
                if not isinstance(raw.get("reason"), str):
                    raise ValueError(f"outcomes.yaml: a line of {group} has no reason: {raw}")
                line["reason"] = raw["reason"]
            lines.append(line)
    return Table(lines)


# ------------------------------------------------------ a success that is not whole

# T143: the fields in which a list answer of the pinned API descriptions names the
# places it did not read (``scripts/tests/test_sender_gcp.py`` holds them to the
# descriptions): each a list of names, or of objects with a ``name``. Beside them, a
# count of what was skipped; Compute Engine's own ``warning``, of the answer or of one
# scope of an aggregated list, with a code of ``PARTIAL``; and Cloud SQL's ``warnings``.
UNREACHED = (
    "unreachable",
    "unreachables",
    "unreachableLocations",
    "missingZones",
    "failedLocations",
    "failedLocation",
)
SKIPPED = "skippedProfiles"
PARTIAL = frozenset({"UNREACHABLE", "PARTIAL_SUCCESS", "LIST_OVERHEAD_QUOTA_EXCEED"})
_SQL_UNREACHED = "REGION_UNREACHABLE"
_PLACE = re.compile(r"(?:^|/)(?:locations|regions|zones)/([^/]+)")
# the item Memorystore lists in the place of a location it could not read
_PLACEHOLDER = re.compile(r"^projects/[^/]+/locations/[^/]+/[^/]+/-$")


def place_named(text: str) -> str:
    """The location, region or zone a name or a resource's path is of."""
    found = _PLACE.search(text)
    return found.group(1) if found else text.rsplit("/", 1)[-1]


def is_placeholder(item: Any) -> bool:
    """Whether an item stands for a location that was not read, not for a resource."""
    return isinstance(item, Mapping) and bool(_PLACEHOLDER.match(str(item.get("name") or "")))


def _is_partial(node: Any) -> bool:
    warning = node.get("warning") if isinstance(node, Mapping) else None
    return isinstance(warning, Mapping) and warning.get("code") in PARTIAL


def unreached(body: Mapping[str, Any], where: str) -> list[str]:
    """The places a Google list's success says it did not read, as it names them;
    ``where``, the place asked, when it names none."""
    found: list[str] = []
    for name in UNREACHED:
        for one in body.get(name) or []:
            found.append(str(one.get("name") or where) if isinstance(one, Mapping) else str(one))
    if body.get(SKIPPED) or _is_partial(body):
        found.append(where)
    for warning in body.get("warnings") or []:
        if isinstance(warning, Mapping) and warning.get("code") == _SQL_UNREACHED:
            found.append(str(warning.get("region") or where))
    scopes = body.get("items")
    if isinstance(scopes, Mapping):
        found.extend(str(scope) for scope, group in scopes.items() if _is_partial(group))
    return found


# ---------------------------------------------------------------- the Resource shape


def digest(value: Any) -> str:
    """The digest of a value: SHA-256 of its JSON with sorted keys."""
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()


def make_resource(
    place: str,
    region: str,
    kind: str,
    identifier: str,
    *,
    seen_by: list[str] | str,
    name: str | None = None,
    marks: dict[str, str] | str | None = None,
    belongs_to: str | None = None,
    creator: str = "unknown",
    record_ref: str | None = None,
    bills: str = "unknown",
    created: str | None = None,
    other: Mapping[str, Any] | None = None,
    flagged: bool = False,
) -> dict[str, Any]:
    """One Resource (data model "Resource"), the shape every module builds: ``key``
    is ``<place>/<region>/<kind>/<identifier>``; ``other_digest`` one digest of
    ``other``. ``flagged`` marks an identifier that is a digest of the item."""
    other_map = dict(other or {})
    row: dict[str, Any] = {
        "key": f"{place}/{region}/{kind}/{identifier}",
        "place": place,
        "region": region,
        "kind": kind,
        "identifier": identifier,
        "seen_by": seen_by,
        "name": name,
        "marks": marks if marks is not None else {},
        "belongs_to": belongs_to,
        "creator": creator,
        "record_ref": record_ref,
        "bills": bills,
        "created": created,
        "other": other_map,
        "other_digest": digest(other_map),
    }
    if flagged:
        row["identifier_is_digest"] = True
    return row
