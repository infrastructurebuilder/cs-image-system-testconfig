"""The derivation of specification 001's list (specification 002, task T052).

FR-009; data model "Class", "Classified inventory"; reading H. The list holds "every
"recorded" resource, and the "unrecorded" ones whose decision says `teardown:
approved`", each "with its key, kind, record and parent", and it is derived from the
classified inventory "and from nothing else". FR-009 as amended on 2026-12-16 (T116,
T123): "the list gives, for each resource, the evidence that this system made it".

What these cases ask of ``account_inventory.teardown`` (T057):

- ``teardown.derive(classes, resources)`` gives the list from a frozen classification
  (``classes``, the rows of ``classes.jsonl``) and the accepted take's resources.
- ``teardown.from_store(store_dir)`` reads the classified inventory that
  ``classified/current`` names (its ``classes.jsonl`` and that take's
  ``resources.jsonl``) and gives ``(take_id, list)``, or None when there is none.
- ``teardown.taken_off(store_dir, later)`` gives the keys of the list drawn from the
  classified inventory that a later take's own classification, ``later``, settles off
  it (T161).
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import pytest

from account_inventory import teardown
from tests.conftest import ACCOUNT_ID, resource, write_take

AWS = f"aws:{ACCOUNT_ID}"
TAKE = "20261211T000000Z"
LATER = "20261212T000000Z"
VOLUMES = "aws:ec2:DescribeVolumes:Volumes"
RECORDED = "this configuration's, recorded"
FOUNDATION = "this configuration's foundation, kept"
UNRECORDED = "this configuration's, unrecorded"
SHARED_KEPT = "shared, kept"
NOT_OURS = "not this configuration's"


def vol(n: int, **fields: Any) -> dict[str, Any]:
    return resource(AWS, "us-east-2", VOLUMES, f"vol-0aaaaaaaaaaaaaa{n:02d}", **fields)


def classified(
    item: Mapping[str, Any],
    cls: str | None,
    *,
    status: str = "settled",
    teardown_: str | None = None,
    proposed: str | None = None,
) -> dict[str, Any]:
    return {
        "resource": item["key"],
        "class": cls,
        "status": status,
        "proposed_class": proposed,
        "rule": "decision" if cls == UNRECORDED else 2,
        "evidence": "record: meta-state/lineage.yaml builds[0].build_id",
        "carried_from": None,
        "teardown": teardown_,
    }


def _inventory() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    parent = vol(1, record_ref="meta-state/lineage.yaml builds[0].build_id (made)")
    items = [
        parent,
        vol(2, belongs_to=parent["key"]),
        vol(3),
        vol(4),
        vol(5, record_ref="meta-state/state-locations.yaml workspaces.aws-ebs (made)"),
        vol(6),
        vol(7),
        vol(8),
        vol(9),
        vol(10),
    ]
    rows = [
        classified(items[0], RECORDED),
        classified(items[1], RECORDED),
        classified(items[2], UNRECORDED, teardown_="approved"),
        classified(items[3], UNRECORDED, teardown_="not approved"),
        classified(items[4], FOUNDATION),
        classified(items[5], SHARED_KEPT),
        classified(items[6], NOT_OURS),
        classified(items[7], None, status="proposed", proposed=UNRECORDED),
        classified(items[8], None, status="unconfirmed", proposed=RECORDED),
        classified(items[9], None, status="none"),
    ]
    return items, rows


def test_the_list_holds_the_recorded_and_the_approved_unrecorded() -> None:
    items, rows = _inventory()
    listed = teardown.derive(rows, items)
    assert [e["key"] for e in listed] == [items[0]["key"], items[1]["key"], items[2]["key"]]
    first, second, third = listed
    assert first == {
        "key": items[0]["key"],
        "kind": VOLUMES,
        "record": "meta-state/lineage.yaml builds[0].build_id (made)",
        "parent": None,
        "evidence": "record: meta-state/lineage.yaml builds[0].build_id",
    }
    assert second["parent"] == items[0]["key"]
    assert third["record"] is None


def test_a_record_that_gives_only_the_name_is_not_shown_as_the_record() -> None:
    # T139: one the operator approved by its mark; the record of its name is not its own
    item = vol(1, record_ref="meta-state/storage.yaml storages.scratch (named)")
    listed = teardown.derive([classified(item, UNRECORDED, teardown_="approved")], [item])
    assert [e["record"] for e in listed] == [None]


def test_each_row_carries_the_evidence_its_class_was_given_on() -> None:
    # FR-009 as amended: what shows that this configuration made the resource, as the
    # classification wrote it (a record, a listed parent, the mark behind an approval)
    items, rows = _inventory()
    rows[1]["evidence"] = f"part of {items[0]['key']}, which is {RECORDED}"
    rows[2]["evidence"] = (
        "decision: decisions.yaml p-0001 of 2026-12-12 ; "
        "made: mark: csis_config is this configuration's"
    )
    listed = teardown.derive(rows, items)
    assert [e["evidence"] for e in listed] == [r["evidence"] for r in rows[:3]]
    assert all(isinstance(e["evidence"], str) and e["evidence"] for e in listed)


@pytest.mark.parametrize(
    "index",
    [3, 4, 5, 6, 7, 8, 9],
    ids=[
        "unrecorded, not approved",
        "foundation",
        "shared, kept",
        "not this configuration's",
        "proposed",
        "unconfirmed",
        "none",
    ],
)
def test_what_is_never_on_the_list(index: int) -> None:
    items, rows = _inventory()
    assert items[index]["key"] not in {e["key"] for e in teardown.derive(rows, items)}


def _jsonl(path: Path, rows: Sequence[Mapping[str, Any]]) -> None:
    path.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in rows), encoding="utf-8")


def _accept(st: Path, take_id: str, rows: Sequence[Mapping[str, Any]]) -> None:
    frozen = st / "classified" / take_id
    frozen.mkdir(parents=True)
    _jsonl(frozen / "classes.jsonl", rows)
    (st / "classified" / "current").write_text(take_id + "\n", encoding="utf-8")


def test_it_is_derived_from_the_classified_inventory_and_nothing_else(tmp_path: Path) -> None:
    st = tmp_path / "_private" / "account-inventory"
    items, rows = _inventory()
    write_take(st, take_id=TAKE, resources=items, extra={"classes-1.jsonl": rows})
    _accept(st, TAKE, rows)
    before = teardown.from_store(st)
    assert before is not None and before[0] == TAKE
    assert [e["key"] for e in before[1]] == [i["key"] for i in items[:3]]
    # a later take, classified otherwise, changes nothing of it
    everything = [classified(i, RECORDED) for i in items]
    write_take(st, take_id=LATER, resources=items, extra={"classes-1.jsonl": everything})
    # and neither does a later classification of the accepted take itself
    _jsonl(st / "takes" / TAKE / "classes-2.jsonl", everything)
    assert teardown.from_store(st) == before


def test_with_no_classified_inventory_there_is_no_list(tmp_path: Path) -> None:
    st = tmp_path / "_private" / "account-inventory"
    write_take(st, take_id=TAKE)
    assert teardown.from_store(st) is None


def test_a_later_take_takes_off_the_list_what_it_settles_off_it(tmp_path: Path) -> None:
    # T161: FR-013 as amended on 2026-12-17
    st = tmp_path / "_private" / "account-inventory"
    items, rows = _inventory()
    assert teardown.taken_off(st, rows) == []  # no classified inventory, no list
    write_take(st, take_id=TAKE, resources=items)
    _accept(st, TAKE, rows)
    assert teardown.taken_off(st, rows) == []
    off = [
        classified(items[0], FOUNDATION),
        classified(items[1], SHARED_KEPT),
        classified(items[2], UNRECORDED, teardown_="not approved"),
    ]
    assert teardown.taken_off(st, off) == [i["key"] for i in items[:3]]
    # what waits for the operator is unclassified, what a later take puts on the list is
    # not on the one in use, and what it does not hold is a difference: none of them is this
    waits = [
        classified(items[0], None, status="proposed", proposed=UNRECORDED),
        classified(items[1], None, status="none"),
        classified(items[3], RECORDED),
        {"unread": 0, "ref": None, "asks": True},
    ]
    assert teardown.taken_off(st, waits) == []
