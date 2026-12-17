"""The derivation of specification 001's list (specification 002, task T057).

FR-009; data model "Class", "Classified inventory"; reading H: the derivation is
built with User Story 2, its subcommand ``teardown-list`` with User Story 3 (T065).

The list holds every "this configuration's, recorded" resource, and every "this
configuration's, unrecorded" one whose decision says ``teardown: approved``, each with
its key, kind, record, parent and the evidence its class was given on (FR-009 as
amended on 2026-12-16: nothing is on the list unless something shows this
configuration made it; ``classify`` refuses a decision that says otherwise). It is
derived from the classified inventory (the frozen
``classified/<take-id>/classes.jsonl`` and that take's own resources, which are
written once) and from nothing else: a later take, or a later classification of the
same take, does not change it. ``taken_off`` says what of it a later take keeps, for
``check``, which then fails until that take is accepted (FR-013 as amended on
2026-12-17; T161). Nothing here writes, and making the list deletes nothing.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from account_inventory.records import is_named

RECORDED = "this configuration's, recorded"
UNRECORDED = "this configuration's, unrecorded"
APPROVED = "approved"
_TAKE_ID = re.compile(r"^[0-9]{8}T[0-9]{6}Z$")


def _on_the_list(row: Mapping[str, Any]) -> bool:
    if row.get("status") != "settled":
        return False
    if row.get("class") == RECORDED:
        return True
    return row.get("class") == UNRECORDED and row.get("teardown") == APPROVED


def derive(
    classes: Iterable[Mapping[str, Any]], resources: Iterable[Mapping[str, Any]]
) -> list[dict[str, Any]]:
    """The list, in the classification's order."""
    by_key = {str(r.get("key")): r for r in resources}
    listed: list[dict[str, Any]] = []
    for row in classes:
        if "resource" not in row or not _on_the_list(row):
            continue
        key = str(row["resource"])
        found = by_key.get(key, {})
        listed.append(
            {
                "key": key,
                "kind": found.get("kind"),
                "record": None if is_named(found) else found.get("record_ref"),
                "parent": found.get("belongs_to"),
                # FR-009 as amended (T123): what shows this configuration made it
                "evidence": row.get("evidence"),
            }
        )
    return listed


def _jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            row = json.loads(line)
            if isinstance(row, dict):
                rows.append(row)
    return rows


def _accepted(store_dir: Path) -> tuple[str, list[dict[str, Any]]] | None:
    """The classified inventory's take id and its frozen classes, or None when there is
    no classified inventory."""
    pointer = Path(store_dir) / "classified" / "current"
    if not pointer.is_file():
        return None
    take_id = pointer.read_text(encoding="utf-8").strip()
    frozen = Path(store_dir) / "classified" / take_id / "classes.jsonl"
    if not _TAKE_ID.match(take_id) or not frozen.is_file():
        return None
    return take_id, _jsonl(frozen)


def from_store(store_dir: Path) -> tuple[str, list[dict[str, Any]]] | None:
    """The classified inventory's take id and its list, or None when there is no
    classified inventory."""
    accepted = _accepted(store_dir)
    if accepted is None:
        return None
    take_id, classes = accepted
    resources_file = Path(store_dir) / "takes" / take_id / "resources.jsonl"
    resources = _jsonl(resources_file) if resources_file.is_file() else []
    return take_id, derive(classes, resources)


def taken_off(store_dir: Path, later: Iterable[Mapping[str, Any]]) -> list[str]:
    """The keys, in the list's order, of what the classified inventory puts on the list
    and a later take's classification settles off it. One the later take does not hold
    is a difference, and one that waits for the operator is unclassified: neither is
    here."""
    accepted = _accepted(store_dir)
    if accepted is None:
        return []
    off = {
        str(row["resource"])
        for row in later
        if "resource" in row and row.get("status") == "settled" and not _on_the_list(row)
    }
    return [str(row["key"]) for row in derive(accepted[1], []) if row["key"] in off]
