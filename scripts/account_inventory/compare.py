"""The comparison of two takes (specification 002, T043), and the classified
inventory and its acceptance (T063).

Data model "Comparison", "Classified inventory"; research R9; FR-007, FR-015;
SC-001, SC-005; reading Q.

A resource's identity is its ``key``. ``changed`` holds the resources in both takes
whose ``marks``, ``name``, ``belongs_to``, ``creator``, ``record_ref`` or ``bills``
differ, with the old and new value of each; ``moved`` holds, apart, the resources whose
other fields alone moved, by name, and never counts. A ``setting`` that differs is
listed apart with ``moved``. ``differences`` is added + removed + changed. The place a
record has in a list of ``meta-state/`` is no difference (T159).

Two takes are compared over the regions both read (FR-015 as amended on 2026-12-16;
T125): a resource, or a setting, that only one take holds is no difference when the
other take's restriction left its region out and made no call that answers for every
region for it. ``regions_not_compared`` names those regions.

``current(store_dir)`` is the take id ``classified/current`` names. ``accept`` makes a
take the classified inventory: ``classified/<take-id>/`` (the frozen classification,
and ``decisions.yaml`` and ``shared.yaml`` as they stood), one line more in
``classified/history.jsonl``, then ``classified/current``, replaced whole once the
new directory is complete. The inventory it replaces is never written again. It
changes only by ``accept``, and nothing else resets the differences.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from account_inventory.store import Refusal, Store

SIX = ("marks", "name", "belongs_to", "creator", "record_ref", "bills")
# Fields of a resource that are its identity or derived from it, or what lists it:
# neither a difference nor a move.
_IDENTITY = ("key", "place", "region", "kind", "identifier", "other_digest")
COMPARISON = "comparison.json"
AGAINST = "comparison-against-{older}.json"

# The classified inventory (contracts/files.md).
CLASSIFIED = "classified"
CURRENT = "current"
HISTORY = "history.jsonl"
FROZEN = "classes.jsonl"
OPERATOR_FILES = ("decisions.yaml", "shared.yaml")
# The refusals of ``accept`` (contracts/cli.md), exit 6.
ACCEPTANCE_EXIT = 6
UNSETTLED = "the take is unsettled"
NOT_LATEST = "that is not the latest take"
HOW_MANY = "{unclassified} unclassified, {unconfirmed} unconfirmed"
_TAKE_ID = re.compile(r"^[0-9]{8}T[0-9]{6}Z$")


def _lines(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            row = json.loads(line)
            if isinstance(row, dict):
                rows.append(row)
    return rows


def _take(directory: Path) -> dict[str, Any]:
    path = directory / "take.json"
    loaded = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    return loaded if isinstance(loaded, dict) else {}


def _moved_fields(old: Mapping[str, Any], new: Mapping[str, Any]) -> list[str]:
    names: set[str] = set()
    old_other = old.get("other") or {}
    new_other = new.get("other") or {}
    if isinstance(old_other, Mapping) and isinstance(new_other, Mapping):
        for name in set(old_other) | set(new_other):
            if old_other.get(name) != new_other.get(name):
                names.add(str(name))
    elif old_other != new_other:
        names.add("other")
    for name in set(old) | set(new):
        if name in SIX or name in _IDENTITY or name == "other":
            continue
        if old.get(name) != new.get(name):
            names.add(name)
    return sorted(names)


def _compared(resource: Mapping[str, Any], name: str) -> Any:
    """One of the six as it is compared: a reference into ``meta-state/`` without the
    places it gives in that file's lists, which move when an earlier entry goes
    (``builds[3].build_id``; FR-007 as amended on 2026-12-17; T159). The address a
    state file gives is whole."""
    value = resource.get(name)
    if name == "record_ref" and str(value).startswith("meta-state/"):
        return re.sub(r"\[\d+\]", "[]", str(value))
    return value


Unseen = Callable[[Mapping[str, Any]], bool]


def _never(_: Mapping[str, Any]) -> bool:
    return False


def left_out(take: Mapping[str, Any]) -> set[tuple[str, str]]:
    """The regions a take's restriction left out, each with its place, and their
    zones (``take.json``'s ``regions``, FR-002 as amended)."""
    found: set[tuple[str, str]] = set()
    for region in take.get("regions") or []:
        if isinstance(region, Mapping) and region.get("left_out"):
            place = str(region.get("place"))
            found.add((place, str(region.get("name"))))
            found.update((place, str(zone)) for zone in region.get("zones") or [])
    return found


def not_read_by(take: Mapping[str, Any], calls: Iterable[Mapping[str, Any]]) -> Unseen:
    """Whether a take did not look where a resource or a setting is: its restriction
    left the region out, and it made none of the thing's calls for every region at
    once (what such a call lists is kept, wherever it sits)."""
    out = left_out(take)
    if not out:
        return _never
    everywhere = {str(c.get("call")) for c in calls if c.get("region") == "global"}
    places = {place for place, _ in out}

    def unseen(thing: Mapping[str, Any]) -> bool:
        region = str(thing.get("region"))
        place = thing.get("place")
        if place is None:
            # a setting names its call and its region; a region's name is one place's
            if not any((p, region) in out for p in places):
                return False
            return str(thing.get("call")) not in everywhere
        if (str(place), region) not in out:
            return False
        seen = thing.get("seen_by")
        return not any(str(c) in everywhere for c in (seen if isinstance(seen, list) else []))

    return unseen


def compare_resources(
    newer: Iterable[Mapping[str, Any]],
    older: Iterable[Mapping[str, Any]],
    *,
    newer_unseen: Unseen = _never,
    older_unseen: Unseen = _never,
) -> tuple[list[str], list[str], list[dict[str, Any]], list[dict[str, Any]]]:
    """``added``, ``removed``, ``changed`` and ``moved`` between two sets of
    resources. A resource only the newer holds is not added when ``older_unseen``
    says the older take did not look there, and one only the older holds is not
    removed when ``newer_unseen`` says so of the newer."""
    new_by_key = {str(r["key"]): r for r in newer}
    old_by_key = {str(r["key"]): r for r in older}
    added = sorted(k for k in set(new_by_key) - set(old_by_key) if not older_unseen(new_by_key[k]))
    removed = sorted(
        k for k in set(old_by_key) - set(new_by_key) if not newer_unseen(old_by_key[k])
    )
    changed: list[dict[str, Any]] = []
    moved: list[dict[str, Any]] = []
    for key in sorted(set(new_by_key) & set(old_by_key)):
        old, new = old_by_key[key], new_by_key[key]
        fields = {
            name: {"old": old.get(name), "new": new.get(name)}
            for name in SIX
            if _compared(old, name) != _compared(new, name)
        }
        if fields:
            changed.append({"key": key, "fields": fields})
            continue
        names = _moved_fields(old, new)
        if names:
            moved.append({"key": key, "fields": names})
    return added, removed, changed, moved


def compare_settings(
    newer: Iterable[Mapping[str, Any]],
    older: Iterable[Mapping[str, Any]],
    *,
    newer_unseen: Unseen = _never,
    older_unseen: Unseen = _never,
) -> list[dict[str, Any]]:
    """The settings that differ between two takes, each with ``moved`` (reading Q).
    A setting only one take holds, in a region the other left out, has not moved."""
    new_by = {(str(s.get("call")), str(s.get("region"))): s.get("answer") for s in newer}
    old_by = {(str(s.get("call")), str(s.get("region"))): s.get("answer") for s in older}
    found = []
    for call, region in sorted(set(new_by) | set(old_by)):
        if new_by.get((call, region)) == old_by.get((call, region)):
            continue
        setting = {"call": call, "region": region}
        if (call, region) not in old_by and older_unseen(setting):
            continue
        if (call, region) not in new_by and newer_unseen(setting):
            continue
        found.append({"call": call, "region": region, "moved": True})
    return found


def _regions_not_compared(
    newer: Mapping[str, Any], older: Mapping[str, Any]
) -> list[dict[str, str]]:
    """The regions one take's restriction, or both, left out; zones are not named."""

    def regions(take: Mapping[str, Any]) -> set[tuple[str, str]]:
        return {
            (str(r.get("place")), str(r.get("name")))
            for r in take.get("regions") or []
            if isinstance(r, Mapping) and r.get("left_out")
        }

    new, old = regions(newer), regions(older)
    return [
        {
            "place": place,
            "region": name,
            "left_out_by": "both"
            if (place, name) in new & old
            else ("newer" if (place, name) in new else "older"),
        }
        for place, name in sorted(new | old)
    ]


def compare_takes(newer: Path, older: Path) -> dict[str, Any]:
    """The Comparison of two take directories, over the regions both read."""
    newer_take, older_take = _take(newer), _take(older)
    newer_unseen = not_read_by(newer_take, _lines(newer / "calls.jsonl"))
    older_unseen = not_read_by(older_take, _lines(older / "calls.jsonl"))
    added, removed, changed, moved = compare_resources(
        _lines(newer / "resources.jsonl"),
        _lines(older / "resources.jsonl"),
        newer_unseen=newer_unseen,
        older_unseen=older_unseen,
    )
    new_catalogue = (newer_take.get("versions") or {}).get("catalogue")
    old_catalogue = (older_take.get("versions") or {}).get("catalogue")
    return {
        "newer": newer_take.get("id", newer.name),
        "older": older_take.get("id", older.name),
        "added": added,
        "removed": removed,
        "changed": changed,
        "moved": moved,
        "settings": compare_settings(
            _lines(newer / "settings.jsonl"),
            _lines(older / "settings.jsonl"),
            newer_unseen=newer_unseen,
            older_unseen=older_unseen,
        ),
        "catalogue_moved": "yes" if new_catalogue != old_catalogue else "no",
        "regions_not_compared": _regions_not_compared(newer_take, older_take),
        "differences": len(added) + len(removed) + len(changed),
    }


def write(store: Store, comparison: Mapping[str, Any], *, against: bool) -> Path:
    """Write the comparison into the newer take: ``comparison-against-<older>.json``
    beside another take, ``comparison.json`` beside the classified inventory."""
    name = AGAINST.format(older=comparison["older"]) if against else COMPARISON
    target = store.take(str(comparison["newer"])) / name
    return store.write(target, json.dumps(comparison, indent=2, sort_keys=True) + "\n")


# ------------------------------------------------------- the classified inventory


def current(store_dir: Path | str) -> str | None:
    """The take id of the classified inventory, or None when there is none."""
    base = Path(store_dir) / CLASSIFIED
    pointer = base / CURRENT
    if not pointer.is_file():
        return None
    take_id = pointer.read_text(encoding="utf-8").strip()
    if not _TAKE_ID.match(take_id) or not (base / take_id / FROZEN).is_file():
        return None
    return take_id


def _latest(store_dir: Path) -> str | None:
    takes = store_dir / "takes"
    if not takes.is_dir():
        return None
    ids = sorted(p.name for p in takes.iterdir() if _TAKE_ID.match(p.name) and p.is_dir())
    return ids[-1] if ids else None


def _settled(directory: Path) -> bool:
    take = _take(directory)
    return take.get("state") == "settled" and bool(take.get("ended"))


def how_many(take_dir: Path, classes: Iterable[Mapping[str, Any]]) -> tuple[int, int]:
    """The take's resources that are unclassified (proposed, none, or with no
    classification) and those that are unconfirmed."""
    rows = {str(r["resource"]): r for r in classes if "resource" in r}
    unclassified = unconfirmed = 0
    for resource in _lines(take_dir / "resources.jsonl"):
        row = rows.get(str(resource.get("key")))
        if row is not None and row.get("status") == "unconfirmed":
            unconfirmed += 1
        elif row is None or row.get("status") != "settled" or not isinstance(row.get("class"), str):
            unclassified += 1
    return unclassified, unconfirmed


def accept(
    store: Store,
    take_dir: Path,
    classes: Sequence[Mapping[str, Any]],
    *,
    accepted_on: datetime,
    counts: Sequence[str],
) -> Path:
    """Make the take the classified inventory and give its frozen directory.

    Refused (exit 6) while the take is unsettled, when it is not the latest take, and
    while any of its resources is unclassified or unconfirmed, saying how many. The
    take that already is the classified inventory is accepted again by writing
    nothing. ``counts`` are the seven values as printed.
    """
    take_id = take_dir.name
    if not _settled(take_dir):
        raise Refusal(ACCEPTANCE_EXIT, UNSETTLED)
    if _latest(store.path) != take_id:
        raise Refusal(ACCEPTANCE_EXIT, NOT_LATEST)
    unclassified, unconfirmed = how_many(take_dir, classes)
    if unclassified or unconfirmed:
        raise Refusal(
            ACCEPTANCE_EXIT, HOW_MANY.format(unclassified=unclassified, unconfirmed=unconfirmed)
        )
    frozen = store.classified / take_id
    replaces = current(store.path)
    if replaces == take_id:
        return frozen.resolve()
    text = "".join(json.dumps(dict(row), sort_keys=True) + "\n" for row in classes)
    store.write(frozen / FROZEN, text)
    for name in OPERATOR_FILES:
        source = store.path / name
        if source.is_file():
            store.write(frozen / name, source.read_bytes())
    line = {
        "take": take_id,
        "accepted_on": accepted_on.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "replaces": replaces,
        "counts": list(counts),
    }
    store.write(store.classified / HISTORY, json.dumps(line, sort_keys=True) + "\n", append=True)
    store.write(store.classified / CURRENT, take_id + "\n")
    return frozen.resolve()
