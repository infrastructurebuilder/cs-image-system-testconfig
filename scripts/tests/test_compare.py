"""The comparison of two takes (specification 002, task T032).

Data model "Comparison"; research R9; FR-007; SC-001; reading Q.

What these cases ask of ``account_inventory.compare`` (T043):

- ``compare.compare_takes(newer, older)``: two take directories; gives the
  Comparison as a mapping: ``newer``, ``older``, ``added``, ``removed`` (lists of
  keys), ``changed`` (each ``key`` and ``fields``: the six that differ, each with
  ``old`` and ``new``), ``moved`` (each ``key`` and ``fields``: names), ``settings``
  (the settings that differ, each with ``moved``), ``catalogue_moved`` (``yes`` or
  ``no``), ``differences``.
- ``compare.write(store, comparison, against=True)``: writes
  ``comparison-against-<older>.json`` into the newer take (``comparison.json`` with
  ``against=False``) through the store's one write function; gives the path.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from account_inventory import compare, store
from tests.conftest import PLACES, git_env, resource, store_of, synthetic_resources, write_take

OLDER = "20261212T000000Z"
NEWER = "20261212T010000Z"


def _pair(checkout: Path, newer: list[dict[str, Any]], **newer_take: Any) -> tuple[Path, Path]:
    s = store_of(checkout)
    return write_take(s, take_id=NEWER, resources=newer, **newer_take), write_take(s, take_id=OLDER)


def test_two_takes_of_the_same_fixture_give_no_differences(checkout: Path) -> None:
    newer, older = _pair(checkout, synthetic_resources())
    result = compare.compare_takes(newer, older)
    assert (result["newer"], result["older"]) == (NEWER, OLDER)
    assert result["differences"] == 0
    assert result["added"] == result["removed"] == result["changed"] == result["moved"] == []
    assert result["catalogue_moved"] == "no"


def test_identity_is_the_key_and_added_removed_are_by_key(checkout: Path) -> None:
    resources = synthetic_resources()
    gone = resources.pop(0)
    new = resource(
        PLACES[0], "us-east-2", "aws:ec2:DescribeVolumes:Volumes", "vol-0aaaaaaaaaaaaaaa1"
    )
    newer, older = _pair(checkout, [*resources, new])
    result = compare.compare_takes(newer, older)
    assert result["added"] == [new["key"]]
    assert result["removed"] == [gone["key"]]
    assert result["differences"] == 2


def test_each_of_the_six_fields_makes_a_change_with_old_and_new(checkout: Path) -> None:
    six = {
        "marks": {"Name": "renamed"},
        "name": "renamed",
        "belongs_to": "aws:111122223333/us-east-2/aws:ec2:DescribeInstances:Instances/i-0fff",
        "creator": "arn:aws:iam::111122223333:user/pat",
        "record_ref": "meta-state/storage.yaml storages.example (made)",
        "bills": "no",
    }
    for field_name, value in six.items():
        resources = synthetic_resources()
        old = dict(resources[1])
        resources[1] = {**old, field_name: value}
        root = checkout.parent / f"c-{field_name}"
        root.mkdir()
        s = store_of(root)
        result = compare.compare_takes(
            write_take(s, take_id=NEWER, resources=resources), write_take(s, take_id=OLDER)
        )
        assert result["differences"] == 1, field_name
        (changed,) = result["changed"]
        assert changed["key"] == old["key"]
        assert changed["fields"] == {field_name: {"old": old[field_name], "new": value}}


def test_power_state_size_or_time_alone_is_moved_and_never_counts(checkout: Path) -> None:
    resources = synthetic_resources()
    instance = resources[2]
    other = {**instance["other"], "State": {"Name": "stopped"}}
    resources[2] = resource(
        instance["place"],
        instance["region"],
        instance["kind"],
        instance["identifier"],
        name=instance["name"],
        marks=instance["marks"],
        record_ref=instance["record_ref"],
        bills=instance["bills"],
        created="2026-12-03T00:00:00Z",
        other=other,
    )
    newer, older = _pair(checkout, resources)
    result = compare.compare_takes(newer, older)
    assert result["differences"] == 0
    assert result["changed"] == []
    assert result["moved"] == [{"key": instance["key"], "fields": ["State", "created"]}]


def test_a_setting_that_differs_is_listed_with_moved(checkout: Path) -> None:
    newer, older = _pair(
        checkout,
        synthetic_resources(),
        settings=[
            {
                "call": "aws:ec2:GetEbsEncryptionByDefault",
                "region": "us-east-2",
                "answer": {"EbsEncryptionByDefault": False},
            }
        ],
    )
    result = compare.compare_takes(newer, older)
    assert result["differences"] == 0
    assert result["settings"] == [
        {"call": "aws:ec2:GetEbsEncryptionByDefault", "region": "us-east-2", "moved": True}
    ]


def test_catalogue_moved_says_whether_the_catalogues_differ(checkout: Path) -> None:
    versions = {
        "script": "0" * 64,
        "botocore": "1.44.23",
        "catalogue": "9" * 64,
        "overrides": "2" * 64,
        "would_bill": "3" * 64,
        "outcomes": "4" * 64,
    }
    newer, older = _pair(checkout, synthetic_resources(), take={"versions": versions})
    assert compare.compare_takes(newer, older)["catalogue_moved"] == "yes"


def test_the_result_is_written_beside_the_newer_take(checkout: Path) -> None:
    newer, older = _pair(checkout, synthetic_resources())
    result = compare.compare_takes(newer, older)
    env = git_env()
    for name in ("CI", "GITHUB_ACTIONS"):
        env.pop(name, None)
    opened = store.open_store(checkout, env)
    path = compare.write(opened, result, against=True)
    assert path == (newer / f"comparison-against-{OLDER}.json").resolve()
    assert json.loads(path.read_text(encoding="utf-8"))["differences"] == 0
    # A view, replaced whole by a later comparison.
    compare.write(opened, result, against=True)


# ============================================ the classified inventory (T060)
#
# Data model "Classified inventory"; research R9 "The acceptance flow"; FR-015,
# FR-007; SC-005. "It changes only by `accept`, on the operator's word."
#
# What these cases ask of ``account_inventory.compare`` (T063):
#
# - ``compare.current(store_dir)`` is the take id ``classified/current`` names, or None.
# - ``compare.accept(store, take_dir, classes, *, accepted_on, counts)`` makes the take
#   the classified inventory: ``classified/<take-id>/`` (``classes.jsonl``, and
#   ``decisions.yaml`` and ``shared.yaml`` as they stand), one line more in
#   ``classified/history.jsonl`` (``take``, ``accepted_on``, ``replaces``, ``counts``),
#   then ``classified/current``. It refuses (exit 6) a take that is unsettled, a take
#   that is not the latest, and a classification with any resource unclassified or
#   unconfirmed, saying how many. Gives the frozen directory.

import datetime  # noqa: E402

import pytest  # noqa: E402

from account_inventory import cli  # noqa: E402
from account_inventory.store import Refusal  # noqa: E402

SETTLED_ROW = {
    "class": "not this configuration's", "status": "settled", "proposed_class": None,
    "rule": 7, "evidence": "no record, mark, name, declaration or list entry",
    "carried_from": None, "teardown": None,
}  # fmt: skip
SEVEN_COUNTS = ["0", "0", "0", "0", "0", "0", "0"]


def _opened(checkout: Path) -> store.Store:
    env = git_env()
    for name in ("CI", "GITHUB_ACTIONS"):
        env.pop(name, None)
    return store.open_store(checkout, env)


def _rows(resources: list[dict[str, Any]], **override: Any) -> list[dict[str, Any]]:
    return [{**SETTLED_ROW, "resource": r["key"], **override} for r in resources]


def _accept(st: store.Store, take_dir: Path, rows: list[dict[str, Any]]) -> Path:
    return compare.accept(
        st,
        take_dir,
        rows,
        accepted_on=datetime.datetime(2026, 12, 12, 3, 0, 0, tzinfo=datetime.UTC),
        counts=SEVEN_COUNTS,
    )


def _tree(directory: Path) -> dict[str, bytes]:
    return {
        str(p.relative_to(directory)): p.read_bytes() for p in directory.rglob("*") if p.is_file()
    }


def test_with_no_classified_inventory_there_is_no_comparison(
    checkout: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    write_take(store_of(checkout), take_id=OLDER)
    assert compare.current(store_of(checkout)) is None
    monkeypatch.chdir(checkout)
    for name in ("CI", "GITHUB_ACTIONS"):
        monkeypatch.delenv(name, raising=False)
    capsys.readouterr()
    assert cli.main(["compare"]) == 0
    out = capsys.readouterr().out
    assert out.splitlines()[-1] == "differences: -"
    assert not (store_of(checkout) / "takes" / OLDER / "comparison.json").exists()


def test_acceptance_freezes_the_classification_and_the_two_files(checkout: Path) -> None:
    st = _opened(checkout)
    take_dir = write_take(st.path, take_id=OLDER)
    st.decisions.write_text("version: 1\n", encoding="utf-8")
    st.shared.write_text("version: 1\nshared:\n", encoding="utf-8")
    rows = _rows(synthetic_resources())
    frozen = _accept(st, take_dir, rows)
    assert frozen == (st.classified / OLDER).resolve()
    lines = (frozen / "classes.jsonl").read_text(encoding="utf-8").splitlines()
    assert [json.loads(line) for line in lines] == rows
    assert (frozen / "decisions.yaml").read_bytes() == st.decisions.read_bytes()
    assert (frozen / "shared.yaml").read_bytes() == st.shared.read_bytes()
    assert (st.classified / "current").read_text(encoding="utf-8") == OLDER + "\n"
    (line,) = (st.classified / "history.jsonl").read_text(encoding="utf-8").splitlines()
    assert json.loads(line) == {
        "take": OLDER,
        "accepted_on": "2026-12-12T03:00:00Z",
        "replaces": None,
        "counts": SEVEN_COUNTS,
    }
    assert compare.current(st.path) == OLDER


def test_the_inventory_it_replaces_is_left_exactly_as_it_was(checkout: Path) -> None:
    st = _opened(checkout)
    first = write_take(st.path, take_id=OLDER)
    _accept(st, first, _rows(synthetic_resources()))
    before = _tree(st.classified / OLDER)
    history = (st.classified / "history.jsonl").read_bytes()
    second = write_take(st.path, take_id=NEWER)
    _accept(st, second, _rows(synthetic_resources()))
    assert _tree(st.classified / OLDER) == before
    grown = (st.classified / "history.jsonl").read_bytes()
    assert grown.startswith(history) and grown.count(b"\n") == 2  # it only grows
    assert json.loads(grown.splitlines()[-1])["replaces"] == OLDER
    assert compare.current(st.path) == NEWER


def test_a_retake_with_nothing_changed_reports_no_difference(checkout: Path) -> None:
    st = _opened(checkout)
    first = write_take(st.path, take_id=OLDER)
    _accept(st, first, _rows(synthetic_resources()))
    retake = write_take(st.path, take_id=NEWER)
    result = compare.compare_takes(retake, st.take(str(compare.current(st.path))))
    assert result["differences"] == 0


def test_a_resource_made_since_is_named_as_added(checkout: Path) -> None:
    st = _opened(checkout)
    first = write_take(st.path, take_id=OLDER)
    _accept(st, first, _rows(synthetic_resources()))
    made = resource(PLACES[0], "us-east-2", "aws:ec2:DescribeVolumes:Volumes",
                    "vol-0aaaaaaaaaaaaaaa1")  # fmt: skip
    retake = write_take(st.path, take_id=NEWER, resources=[*synthetic_resources(), made])
    result = compare.compare_takes(retake, st.take(OLDER))
    assert result["added"] == [made["key"]] and result["differences"] == 1


@pytest.mark.parametrize(
    ("case", "sentence"),
    [
        ("unsettled", "the take is unsettled"),
        ("not the latest", "that is not the latest take"),
        ("unclassified", "2 unclassified, 1 unconfirmed"),
    ],
)
def test_acceptance_is_refused(checkout: Path, case: str, sentence: str) -> None:
    st = _opened(checkout)
    resources = synthetic_resources()
    rows = _rows(resources)
    if case == "unsettled":
        take_dir = write_take(st.path, take_id=OLDER, settled=False)
    elif case == "not the latest":
        take_dir = write_take(st.path, take_id=OLDER)
        write_take(st.path, take_id=NEWER)
    else:
        take_dir = write_take(st.path, take_id=OLDER)
        rows[0] = {**rows[0], "class": None, "status": "proposed"}
        rows[1] = {**rows[1], "class": None, "status": "none"}
        rows[2] = {**rows[2], "class": None, "status": "unconfirmed"}
    with pytest.raises(Refusal) as refused:
        _accept(st, take_dir, rows)
    assert (refused.value.code, refused.value.sentence) == (6, sentence)
    assert not st.classified.exists()


def test_a_resource_with_no_classification_is_unclassified_at_acceptance(checkout: Path) -> None:
    st = _opened(checkout)
    take_dir = write_take(st.path, take_id=OLDER)
    rows = _rows(synthetic_resources())[:-1]
    with pytest.raises(Refusal) as refused:
        _accept(st, take_dir, rows)
    assert refused.value.sentence == "1 unclassified, 0 unconfirmed"


def test_it_changes_only_by_accept(
    checkout: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    st = _opened(checkout)
    first = write_take(st.path, take_id=OLDER)
    _accept(st, first, _rows(synthetic_resources()))
    write_take(st.path, take_id=NEWER)
    before = _tree(st.classified)
    monkeypatch.chdir(checkout)
    for name in ("CI", "GITHUB_ACTIONS"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "/dev/null")
    for argv in (["classify"], ["compare"], ["compare", "--against", OLDER], ["check"],
                 ["teardown-list"]):  # fmt: skip
        try:
            cli.main(argv)
        except SystemExit:
            pass
        assert _tree(st.classified) == before, argv
