"""The reader of the operator's two files (specification 002, task T011; reading A).

Data model "Decision", "The decisions file's settings", "The operator's list of shared
things"; contracts/files.md "decisions.yaml" and "shared.yaml"; readings E and F. "The
script reads the file and never writes it." The rules that use the entries are T055's;
the counts of `all_with_reason` and `all_of_class` are T050's and T061's.

What these cases ask of ``account_inventory.classify`` (T016):

- ``classify.read_decisions(path, *, would_bill=...)`` reads and checks
  ``decisions.yaml`` and hands it back: ``settings`` (with ``aws_profile`` and
  ``copy_to``, each None when absent) and one list for each kind of entry, ``allow``,
  ``unread``, ``place``, ``confirm`` and ``urgent``, whose entries carry their ``ref``
  (as an attribute or a key). ``would_bill`` is the would-bill list's call ids, which
  an ``allow`` entry may name beside ``state-files``.
- ``classify.read_shared(path)`` reads and checks ``shared.yaml`` and hands back
  ``shared``, its entries, each with its ``ref``.
- A refusal is an exception carrying ``code`` (9) and ``sentence``, one of
  contracts/cli.md's closed list.

The files are written here as the operator writes them, after contracts/files.md:
``on:`` unquoted, as in its examples (PyYAML's ``safe_load`` reads that key as the
boolean ``True``; the reader must still find ``on``).
"""

from __future__ import annotations

import json
import re
import stat
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

import pytest
import yaml

from account_inventory import classify
from tests.conftest import ACCOUNT_ID, MARKER_ID, PROFILE, git

ON = "2026-12-12"
WOULD_BILL = (
    "aws:s3:ListBuckets",
    "aws:s3:ListDirectoryBuckets",
    "gcp:storage.v1:storage.buckets.list",
)
VOLUME = f"aws:{ACCOUNT_ID}/us-east-2/aws:ec2:DescribeVolumes:Volumes/vol-0123456789abcdef0"
MARKED = f"aws:{ACCOUNT_ID}/us-east-2/aws:ec2:DescribeVolumes:Volumes/{MARKER_ID}"
STATE_FILE = (
    f"aws:{ACCOUNT_ID}/global/aws:s3:GetObject:state-file/"
    "arn:aws:s3:::example-state-bucket/statefiles/example/aws_ebs.tfstate"
)
TAKE = "20261212T000000Z"

DOES_NOT_READ = re.compile(r"^decisions\.yaml does not read: line ([1-9][0-9]*)$")
SHARED_DOES_NOT_READ = re.compile(r"^shared\.yaml does not read: line ([1-9][0-9]*)$")

Entry = dict[str, Any]


# ------------------------------------------------------------------------ helpers


@pytest.fixture(autouse=True)
def _git_finds_no_repository_above(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The reader asks git about ``copy_to``: no repository above ``tmp_path`` (or the
    user's configuration) may answer for it."""
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.resolve()))
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "/dev/null")
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")


def _value(key: str, value: Any) -> str:
    if key == "on" and isinstance(value, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return value
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    return json.dumps(value)


def render(
    entries: Mapping[str, Sequence[Entry]] | None = None,
    *,
    settings: Mapping[str, Any] | None = None,
    version: int | None = 1,
    top: str = "",
) -> str:
    """A decisions file as the operator writes one: keys bare, strings quoted."""
    lines: list[str] = []
    if version is not None:
        lines.append(f"version: {version}")
    if settings is not None:
        lines.append("settings:")
        lines += [f"  {k}: {_value(k, v)}" for k, v in settings.items()]
    for kind, rows in (entries or {}).items():
        lines.append(f"{kind}:")
        for row in rows:
            for n, (k, v) in enumerate(row.items()):
                lines.append(("  - " if n == 0 else "    ") + f"{k}: {_value(k, v)}")
    return "\n".join(lines) + "\n" + top


def write(tmp_path: Path, text: str, name: str = "decisions.yaml") -> Path:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    path.chmod(0o600)
    return path


def read(tmp_path: Path, text: str) -> Any:
    return classify.read_decisions(write(tmp_path, text), would_bill=WOULD_BILL)


def refusal(call: Callable[[], object]) -> tuple[int, str]:
    """The ``(code, sentence)`` of the refusal ``call`` raises."""
    try:
        call()
    except Exception as exc:
        code = getattr(exc, "code", None)
        sentence = getattr(exc, "sentence", None)
        assert isinstance(code, int), f"not a refusal: {exc!r}"
        assert isinstance(sentence, str), f"not a refusal: {exc!r}"
        return code, sentence
    raise AssertionError("it was not refused")


def assert_does_not_read(tmp_path: Path, text: str, *, shared: bool = False) -> None:
    if shared:
        code, sentence = refusal(lambda: classify.read_shared(write(tmp_path, text, "shared.yaml")))
        pattern = SHARED_DOES_NOT_READ
    else:
        code, sentence = refusal(lambda: read(tmp_path, text))
        pattern = DOES_NOT_READ
    assert code == 9
    match = pattern.match(sentence)
    assert match, sentence
    assert int(match.group(1)) <= text.count("\n") + 1


def field(item: Any, name: str) -> Any:
    if isinstance(item, Mapping):
        return item.get(name)
    return getattr(item, name)


def refs(items: Any) -> list[str]:
    return [field(item, "ref") for item in items]


def entry(ref: str, **fields: Any) -> Entry:
    return {"ref": ref, **fields, "why": "a synthetic reason", "on": ON}


def allow(ref: str = "a-0001", call: str = "state-files") -> Entry:
    return entry(ref, call=call)


def unread_call(
    ref: str = "u-0001", reason: str = "access-refused", regions: Any = "all", **more: Any
) -> Entry:
    return entry(
        ref, call="aws:iam:ListRoles", reason=reason, regions=regions, decision="accept", **more
    )


def unread_resource(
    ref: str = "u-0002", reason: str = "record-only", resource: str = VOLUME, **more: Any
) -> Entry:
    return entry(ref, resource=resource, reason=reason, decision="accept", **more)


def unread_take(ref: str = "u-0003", reason: str = "access-refused", **more: Any) -> Entry:
    return entry(ref, take=TAKE, all_with_reason=reason, count=2, decision="accept", **more)


def place(
    ref: str = "p-0001",
    cls: str = "this configuration's, unrecorded",
    resource: str = VOLUME,
    **more: Any,
) -> Entry:
    fields: dict[str, Any] = {"resource": resource, "class": cls}
    if cls == "this configuration's, unrecorded" and "teardown" not in more:
        fields["teardown"] = "approved"
    fields.update(more)
    return entry(ref, **fields)


def confirm(ref: str = "c-0001", **more: Any) -> Entry:
    fields: dict[str, Any] = {"take": TAKE, "resource": VOLUME}
    fields.update(more)
    return entry(ref, **{k: v for k, v in fields.items() if v is not None})


def confirm_all(ref: str = "c-0002", cls: str = "not this configuration's") -> Entry:
    return entry(ref, take=TAKE, all_of_class=cls, count=3)


def urgent(ref: str = "g-0001", rule: str = "open-to-the-world", decision: str = "noted") -> Entry:
    return entry(ref, resource=VOLUME, rule=rule, decision=decision)


def without(row: Entry, *keys: str) -> Entry:
    return {k: v for k, v in row.items() if k not in keys}


@pytest.fixture
def outside(tmp_path: Path) -> Path:
    """A directory outside every git working tree, for ``copy_to``."""
    directory = tmp_path / "outside"
    directory.mkdir()
    return directory


# ----------------------------------------------------------- decisions.yaml reads


def test_a_whole_file_reads(tmp_path: Path, outside: Path) -> None:
    text = render(
        {
            "allow": [allow("a-0001"), allow("a-0002", "aws:s3:ListBuckets")],
            "unread": [
                unread_call("u-0001"),
                unread_call("u-0004", "throttled", ["us-east-2", "eu-west-1"]),
                unread_resource("u-0002", "record-only"),
                unread_resource("u-0005", "recorded-not-found", MARKED),
                unread_resource("u-0006", "state-file-unread", STATE_FILE),
                unread_take("u-0003"),
            ],
            "place": [
                place("p-0001"),
                place("p-0002", "not this configuration's", MARKED),
                place("p-0003", "shared, kept", STATE_FILE),
            ],
            "confirm": [confirm("c-0001"), confirm_all("c-0002")],
            "urgent": [urgent("g-0001"), urgent("g-0002", "billing-no-owner")],
        },
        settings={"aws_profile": PROFILE, "copy_to": str(outside)},
    )
    decisions = read(tmp_path, text)
    assert refs(field(decisions, "allow")) == ["a-0001", "a-0002"]
    assert refs(field(decisions, "unread")) == [
        "u-0001",
        "u-0004",
        "u-0002",
        "u-0005",
        "u-0006",
        "u-0003",
    ]
    assert refs(field(decisions, "place")) == ["p-0001", "p-0002", "p-0003"]
    assert refs(field(decisions, "confirm")) == ["c-0001", "c-0002"]
    assert refs(field(decisions, "urgent")) == ["g-0001", "g-0002"]
    settings = field(decisions, "settings")
    assert field(settings, "aws_profile") == PROFILE
    assert str(field(settings, "copy_to")) == str(outside)


def test_both_settings_are_optional(tmp_path: Path) -> None:
    decisions = read(tmp_path, render({"place": [place()]}))
    settings = field(decisions, "settings")
    assert field(settings, "aws_profile") is None
    assert field(settings, "copy_to") is None
    assert refs(field(decisions, "place")) == ["p-0001"]


def test_a_file_of_its_version_alone_reads(tmp_path: Path) -> None:
    decisions = read(tmp_path, render())
    for kind in ("allow", "unread", "place", "confirm", "urgent"):
        assert list(field(decisions, kind)) == []


@pytest.mark.parametrize("reason", ["record-only", "recorded-not-found", "state-file-unread"])
def test_an_unread_resource_reads_for_its_three_reasons(tmp_path: Path, reason: str) -> None:
    decisions = read(tmp_path, render({"unread": [unread_resource(reason=reason)]}))
    assert refs(field(decisions, "unread")) == ["u-0002"]


@pytest.mark.parametrize("teardown", ["approved", "not approved"])
def test_unrecorded_reads_with_either_teardown(tmp_path: Path, teardown: str) -> None:
    decisions = read(tmp_path, render({"place": [place(teardown=teardown)]}))
    assert refs(field(decisions, "place")) == ["p-0001"]


# ------------------------------------------------- decisions.yaml does not read: line N


REFUSED: dict[str, Callable[[Path], str]] = {
    "no version": lambda _: render({"place": [place()]}, version=None),
    "an entry without its ref": lambda _: render({"place": [without(place(), "ref")]}),
    "an allow without its ref": lambda _: render({"allow": [without(allow(), "ref")]}),
    "an entry without its why": lambda _: render({"urgent": [without(urgent(), "why")]}),
    "an entry without its on": lambda _: render({"confirm": [without(confirm(), "on")]}),
    "a ref twice": lambda _: render({"place": [place("x-0001")], "urgent": [urgent("x-0001")]}),
    "settings with a ref": lambda _: render(settings={"ref": "s-0001", "aws_profile": PROFILE}),
    "a sixth kind of entry": lambda _: render({"ignore": [entry("i-0001", resource=VOLUME)]}),
    "a file that is not YAML": lambda _: "version: 1\nplace:\n  - ref: [p-0001\n",
    "copy_to relative": lambda _: render(settings={"copy_to": "relative/copies"}),
    "copy_to inside a working tree": lambda p: render(settings={"copy_to": str(p / "repo")}),
    "copy_to that does not exist": lambda p: render(settings={"copy_to": str(p / "not-made")}),
    "allow a call not on the would-bill list": lambda _: render(
        {"allow": [allow(call="aws:ec2:DescribeVolumes")]}
    ),
    "unread by call for record-only": lambda _: render(
        {"unread": [unread_call(reason="record-only")]}
    ),
    "unread by call for recorded-not-found": lambda _: render(
        {"unread": [unread_call(reason="recorded-not-found")]}
    ),
    "unread by call for state-file-unread": lambda _: render(
        {"unread": [unread_call(reason="state-file-unread")]}
    ),
    "unread by resource for access-refused": lambda _: render(
        {"unread": [unread_resource(reason="access-refused")]}
    ),
    "unread by resource for would-bill": lambda _: render(
        {"unread": [unread_resource(reason="would-bill")]}
    ),
    "unread by count for would-bill": lambda _: render(
        {"unread": [unread_take(reason="would-bill")]}
    ),
    "unread by count for record-only": lambda _: render(
        {"unread": [unread_take(reason="record-only")]}
    ),
    "unread by count for recorded-not-found": lambda _: render(
        {"unread": [unread_take(reason="recorded-not-found")]}
    ),
    "unread by count for state-file-unread": lambda _: render(
        {"unread": [unread_take(reason="state-file-unread")]}
    ),
    "unread by count without its count": lambda _: render(
        {"unread": [without(unread_take(), "count")]}
    ),
    "unread mixing call and resource": lambda _: render({"unread": [unread_call(resource=VOLUME)]}),
    "unread mixing all_with_reason and call": lambda _: render(
        {"unread": [unread_take(call="aws:iam:ListRoles")]}
    ),
    "unread by call without its regions": lambda _: render(
        {"unread": [without(unread_call(), "regions")]}
    ),
    "unread with regions neither all nor a list": lambda _: render(
        {"unread": [unread_call(regions="everywhere")]}
    ),
    "unread with a decision other than accept": lambda _: render(
        {"unread": [{**unread_call(), "decision": "accepted"}]}
    ),
    "place in a class that is not one of the five": lambda _: render(
        {"place": [place(cls="shared")]}
    ),
    "place in a class not written exactly": lambda _: render(
        {"place": [place(cls="This configuration's, unrecorded")]}
    ),
    "place in recorded, which needs a record": lambda _: render(
        {"place": [place(cls="this configuration's, recorded")]}
    ),
    "place in foundation, which needs a record": lambda _: render(
        {"place": [place(cls="this configuration's foundation, kept")]}
    ),
    "place in unrecorded without teardown": lambda _: render(
        {"place": [without(place(), "teardown")]}
    ),
    "place with teardown in another class": lambda _: render(
        {"place": [place(cls="not this configuration's", teardown="approved")]}
    ),
    "place with a teardown that is neither value": lambda _: render(
        {"place": [place(teardown="yes")]}
    ),
    "confirm without its take": lambda _: render({"confirm": [confirm(take=None)]}),
    "confirm all of a class other than not this configuration's": lambda _: render(
        {"confirm": [confirm_all(cls="shared, kept")]}
    ),
    "confirm all of a class without its count": lambda _: render(
        {"confirm": [without(confirm_all(), "count")]}
    ),
    "urgent with a rule that is not one of the two": lambda _: render(
        {"urgent": [urgent(rule="public-bucket")]}
    ),
    "urgent with a decision other than noted": lambda _: render(
        {"urgent": [urgent(decision="accept")]}
    ),
}


@pytest.mark.parametrize("case", sorted(REFUSED))
def test_decisions_that_do_not_read_are_refused(tmp_path: Path, case: str) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-q")  # for "copy_to inside a working tree"
    assert_does_not_read(tmp_path, REFUSED[case](tmp_path))


# ------------------------------------------------- two decisions about the same thing


SAME_THING: dict[str, list[tuple[str, Entry]]] = {
    "two places of one resource": [
        ("place", place("p-0001", "not this configuration's", MARKED)),
        ("place", place("p-0002", "shared, kept", MARKED)),
    ],
    "two urgent decisions of one finding": [
        ("urgent", {**urgent("g-0001"), "resource": MARKED}),
        ("urgent", {**urgent("g-0002"), "resource": MARKED}),
    ],
    "two unread decisions of one resource": [
        ("unread", unread_resource("u-0001", "record-only", MARKED)),
        ("unread", unread_resource("u-0002", "record-only", MARKED)),
    ],
    "two unread decisions of one call and reason": [
        ("unread", unread_call("u-0001")),
        ("unread", unread_call("u-0002")),
    ],
    "two confirmations of one resource in one take": [
        ("confirm", confirm("c-0001", resource=MARKED)),
        ("confirm", confirm("c-0002", resource=MARKED)),
    ],
}


@pytest.mark.parametrize("case", sorted(SAME_THING))
def test_two_decisions_about_the_same_thing_are_refused_by_their_refs(
    tmp_path: Path, case: str
) -> None:
    (kind_a, first), (kind_b, second) = SAME_THING[case]
    assert kind_a == kind_b
    text = render({kind_a: [first, second]})
    code, sentence = refusal(lambda: read(tmp_path, text))
    assert (code, sentence) == (
        9,
        f"two decisions about the same thing: {first['ref']} and {second['ref']}",
    )
    assert MARKER_ID not in sentence


# -------------------------------------------------------------------- shared.yaml


def shared_entry(ref: str, match: Mapping[str, str]) -> str:
    """One entry of shared.yaml as the operator writes one."""
    lines = [f"  - ref: {json.dumps(ref)}", "    match:"]
    lines += [f"      {k}: {json.dumps(v)}" for k, v in match.items()]
    lines += ['    why: "a synthetic shared thing"', f"    on: {ON}"]
    return "\n".join(lines) + "\n"


def shared_file(*entries: str, version: bool = True) -> str:
    return ("version: 1\n" if version else "") + "shared:\n" + "".join(entries)


def test_shared_reads_by_identifier_and_by_kind_and_name(tmp_path: Path) -> None:
    text = shared_file(
        shared_entry("s-0001", {"id": "vpc-0123456789abcdef0"}),
        shared_entry("s-0002", {"kind": "aws:ec2:DescribeVpcs:Vpcs", "name": "example-shared"}),
    )
    shared = classify.read_shared(write(tmp_path, text, "shared.yaml"))
    assert refs(field(shared, "shared")) == ["s-0001", "s-0002"]


SHARED_REFUSED: dict[str, str] = {
    "no version": shared_file(shared_entry("s-0001", {"id": "vpc-1"}), version=False),
    "an entry without its ref": shared_file(
        shared_entry("s-0001", {"id": "vpc-1"}).replace('  - ref: "s-0001"\n    ', "  - ")
    ),
    "a ref twice": shared_file(
        shared_entry("s-0001", {"id": "vpc-1"}), shared_entry("s-0001", {"id": "vpc-2"})
    ),
    "an entry without its match": 'version: 1\nshared:\n  - ref: "s-0001"\n'
    f'    why: "a synthetic shared thing"\n    on: {ON}\n',
    "an entry without its why": 'version: 1\nshared:\n  - ref: "s-0001"\n'
    f'    match:\n      id: "vpc-1"\n    on: {ON}\n',
    "an entry without its on": 'version: 1\nshared:\n  - ref: "s-0001"\n'
    '    match:\n      id: "vpc-1"\n    why: "a synthetic shared thing"\n',
    "a match by name alone": shared_file(shared_entry("s-0001", {"name": "example-shared"})),
    "a match by kind alone": shared_file(
        shared_entry("s-0001", {"kind": "aws:ec2:DescribeVpcs:Vpcs"})
    ),
    "a match by pattern": shared_file(shared_entry("s-0001", {"pattern": "vpc-*"})),
    "a file that is not YAML": "version: 1\nshared:\n  - ref: [s-0001\n",
}


@pytest.mark.parametrize("case", sorted(SHARED_REFUSED))
def test_shared_that_does_not_read_is_refused(tmp_path: Path, case: str) -> None:
    assert_does_not_read(tmp_path, SHARED_REFUSED[case], shared=True)


# ---------------------------------------------------------- neither file is written


def test_neither_file_is_ever_opened_for_writing(tmp_path: Path, outside: Path) -> None:
    folder = tmp_path / "store"
    folder.mkdir()
    decisions = write(
        folder,
        render({"place": [place()]}, settings={"copy_to": str(outside)}),
    )
    shared = write(folder, shared_file(shared_entry("s-0001", {"id": "vpc-1"})), "shared.yaml")
    before = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in (decisions, shared)}
    for path in (decisions, shared):
        path.chmod(stat.S_IRUSR)
    folder.chmod(stat.S_IRUSR | stat.S_IXUSR)
    try:
        classify.read_decisions(decisions, would_bill=WOULD_BILL)
        classify.read_shared(shared)
        assert {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in (decisions, shared)} == before
        assert sorted(p.name for p in folder.iterdir()) == ["decisions.yaml", "shared.yaml"]
    finally:
        folder.chmod(stat.S_IRWXU)


# ================================================================ the rules (T050)
#
# Research R7; data model "Class", "Evidence", "Decision"; FR-005, FR-014, FR-016;
# SC-002; decision D4, and C1a, C1b, C2 and B1 of the analysis. "The first that
# settles a resource gives its class and its one line of evidence."
#
# What these cases ask of ``account_inventory.classify`` (T055):
#
# - ``classify.mark_value(config_id)`` gives the mark's value; ``classify.read_config_id
#   (root)`` reads ``cfg/_config.yml``'s ``id``.
# - ``classify.TakeView(id, resources, unread, calls, declarations)`` is what the rules
#   read of a take; ``classify.read_take(take_dir)`` reads it from the take's files.
# - ``classify.apply_rules(view, decisions, shared, *, mark)`` gives a result whose
#   ``classes`` holds one classification for each resource, in the take's order,
#   whose ``unread`` holds, for each line of ``unread.jsonl`` in order, the ``ref`` of
#   the decision that covers it (or None), and whose ``stale`` holds the refs of the
#   decisions and of the shared entries that match nothing.
# - ``classify.write_run(store, take_dir, result, *, urgent=(), on=date)`` writes a new
#   ``classes-<n>.jsonl``, ``to-decide.yaml`` and ``findings.json``, and gives their
#   paths by name (``classes``, ``to_decide``, ``findings``).

from datetime import date as _date  # noqa: E402

from account_inventory import store as store_module  # noqa: E402
from tests.conftest import (  # noqa: E402
    CONFIG_ID,
    MARK_VALUE,
    PROJECT_ID,
    STATE_BUCKET,
    TREE,
    resource,
    write_take,
)

AWS = f"aws:{ACCOUNT_ID}"
GCP = f"gcp:{PROJECT_ID}"
VOLUMES = "aws:ec2:DescribeVolumes:Volumes"
INSTANCES = "aws:ec2:DescribeInstances:Instances"
ROLES = "aws:iam:ListRoles:Roles"
SUBNETS = "aws:ec2:DescribeSubnets:Subnets"
OIDC = "aws:iam:ListOpenIDConnectProviders:OpenIDConnectProviderList"
QUEUES = "aws:sqs:ListQueues:QueueUrls"
STATE_KIND = "aws:s3:GetObject:state-file"
STATE_ARN = f"arn:aws:s3:::{STATE_BUCKET}/statefiles/example/aws_ebs.tfstate"
STATE_REF = "meta-state/state-locations.yaml workspaces.aws-ebs"
VOLUME_REF = f"state file {STATE_REF} module.storage.aws_ebs_volume.storage"
BOOTSTRAP_REF = 'generated/bootstrap/providers.tf backend "s3"'
ROLE_REF = f"state file {BOOTSTRAP_REF} aws_iam_role.read"
BUILD_REF = "meta-state/lineage.yaml builds[0].build_id"

RECORDED = "this configuration's, recorded"
FOUNDATION = "this configuration's foundation, kept"
UNRECORDED = "this configuration's, unrecorded"
SHARED_KEPT = "shared, kept"
NOT_OURS = "not this configuration's"
FIVE = (RECORDED, FOUNDATION, UNRECORDED, SHARED_KEPT, NOT_OURS)
NOTHING = "no record, mark, name, declaration or list entry"

# The data model's ten forms of an evidence line; a line the rules could not settle
# sets two of them side by side, separated by " ; ".
EVIDENCE_FORMS = (
    r"record: meta-state/\S+ \S+",
    r"record: state \S+ \S+",
    r'record: generated/bootstrap/providers\.tf backend "s3"',
    r"needed: \S.*",
    r"the configuration: \S+ \S+",
    r"the operator's list: shared\.yaml \S+",
    r"mark: csis_config is (this|another) configuration's",
    r"mark: csis_ tags and no csis_config",
    r"name: equals (recorded|declared) [a-z ]+ \S+",
    r"part of \S+, which is (" + "|".join(map(re.escape, FIVE)) + r"|unclassified)",
    r"decision: decisions\.yaml \S+ of [0-9]{4}-[0-9]{2}-[0-9]{2}",
    re.escape(NOTHING) + r"(; a kind this system never makes)?",
    r"no record, name, declaration or list entry, and its marks were not readable"
    r"(; a kind this system never makes)?",
)


def vol(identifier: str = "vol-0aaaaaaaaaaaaaaa1", **fields: Any) -> dict[str, Any]:
    return resource(AWS, "us-east-2", VOLUMES, identifier, **fields)


def state_file(**fields: Any) -> dict[str, Any]:
    fields.setdefault("record_ref", f"{STATE_REF} (made)")
    return resource(AWS, "global", STATE_KIND, STATE_ARN, seen_by="state-file read", **fields)


def role(name: str = "example-ci-read", **fields: Any) -> dict[str, Any]:
    return resource(AWS, "global", ROLES, f"arn:aws:iam::{ACCOUNT_ID}:role/{name}", **fields)


# what each field these tests declare can name (reading AG), by its last word
FIELD_CALLS = {
    "subnet_id": ["aws:ec2:DescribeSubnets"],
    "network": ["aws:ec2:DescribeVpcs"],
    "read_role_name": ["aws:iam:ListRoles"],
    "oidc_provider_exists": ["aws:iam:ListOpenIDConnectProviders"],
    "pool": ["gcp:iam.v1:iam.projects.locations.workloadIdentityPools.list"],
}


def _line(value: str, field: str) -> dict[str, Any]:
    """Where a declared value stands and what its field can name."""
    last = field.rsplit(".", 1)[-1]
    place = GCP if ".gcp." in f".{field}" else AWS
    return {"value": value, "place": place, "calls": FIELD_CALLS.get(last, [])}


def declarations(
    declared: Sequence[tuple[str, str, str]] = (),
    foundation: Sequence[tuple[str, str]] = (),
    names: Sequence[tuple[str, str]] = (),
) -> dict[str, Any]:
    return {
        "declarations": [{**_line(v, w), "file": f, "field": w} for v, f, w in declared],
        "foundation": [{**_line(v, n), "needed": n} for v, n in foundation],
        "names": [
            {"name": n, "what": w, "file": "meta-state/instance-state.yaml", "field": "x"}
            for n, w in names
        ],
    }


def view(
    resources: Sequence[Mapping[str, Any]],
    *,
    unread: Sequence[Mapping[str, Any]] = (),
    calls: Sequence[Mapping[str, Any]] = (),
    declared: Mapping[str, Any] | None = None,
    take_id: str = TAKE,
) -> Any:
    return classify.TakeView(
        id=take_id,
        resources=[dict(r) for r in resources],
        unread=[dict(u) for u in unread],
        calls=[dict(c) for c in calls],
        declarations=dict(declared) if declared is not None else declarations(),
    )


def rules(
    tmp_path: Path,
    resources: Sequence[Mapping[str, Any]],
    *,
    entries: Mapping[str, Sequence[Entry]] | None = None,
    shared: Sequence[str] = (),
    mark: str = MARK_VALUE,
    **kwargs: Any,
) -> Any:
    decisions = read(tmp_path, render(entries or {}))
    listed = classify.read_shared(write(tmp_path, shared_file(*shared), "shared.yaml"))
    return classify.apply_rules(view(resources, **kwargs), decisions, listed, mark=mark)


def test_the_parents_are_looked_up_in_one_set_of_keys_not_a_copy_per_resource(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # T104: a copy of every key for each unplaced resource made step ten grow with
    # the square of the take's resources; the keys are handed over once, by reference
    handed: list[int] = []
    looked_up = classify._parents

    def counting(resource: dict[str, Any], keys: Any) -> list[str]:
        handed.append(id(keys))
        return looked_up(resource, keys)

    monkeypatch.setattr(classify, "_parents", counting)
    parent = vol("vol-0aaaaaaaaaaaaaaa0")
    parts = [vol(f"vol-0bbbbbbbbbbbbb{n:03d}", belongs_to=parent["key"]) for n in range(50)]
    result = rules(tmp_path, [parent, *parts])
    assert len(field(result, "classes")) == 51
    assert len(handed) >= 50 and len(set(handed)) == 1


def row(result: Any, item: Mapping[str, Any]) -> dict[str, Any]:
    (found,) = [r for r in field(result, "classes") if r["resource"] == item["key"]]
    return found


def settled(found: Mapping[str, Any], cls: str, rule: Any, evidence: str) -> None:
    assert (found["status"], found["class"], found["rule"], found["evidence"]) == (
        "settled",
        cls,
        rule,
        evidence,
    ), found


def unsettled(found: Mapping[str, Any], status: str = "none") -> None:
    assert found["status"] == status, found
    assert found["class"] is None, found


def stale(result: Any) -> dict[str, list[str]]:
    return dict(field(result, "stale"))


def unread_refs(result: Any) -> list[str | None]:
    return [line["ref"] for line in field(result, "unread")]


def assert_evidence_form(line: str) -> None:
    assert "\n" not in line and line.strip() == line
    for part in line.split(" ; "):
        assert any(re.fullmatch(form, part) for form in EVIDENCE_FORMS), line


# ------------------------------------------------------------------- the mark


@pytest.mark.parametrize(
    ("config_id", "value"),
    [
        (CONFIG_ID, MARK_VALUE),
        ("x_y-Z9", "x_y-z9"),
        ("a.b/c d", "a-b-c-d"),
        ("Ü", "-"),
        ("A" * 70, "a" * 63),
    ],
)
def test_the_marks_value_is_the_systems_rule(config_id: str, value: str) -> None:
    assert classify.mark_value(config_id) == value


def test_the_configurations_id_is_read_from_cfg(tmp_path: Path) -> None:
    assert classify.read_config_id(TREE) == CONFIG_ID


def test_classify_refuses_when_no_recorded_resource_carries_the_computed_mark(
    tmp_path: Path,
) -> None:
    other = vol(record_ref=f"{VOLUME_REF} (made)", marks={"csis_config": "another-config"})
    assert refusal(lambda: rules(tmp_path, [other])) == (
        9,
        "no recorded resource carries the mark this script computed",
    )
    ours = vol("vol-0aaaaaaaaaaaaaaa2", record_ref=f"{BUILD_REF} (made)",
               marks={"csis_config": MARK_VALUE})  # fmt: skip
    rules(tmp_path, [other, ours])  # one of them carries it: no refusal
    unmarked = vol(record_ref=f"{VOLUME_REF} (made)", marks={})
    rules(tmp_path, [unmarked])  # no recorded resource carries a csis_config at all


# ------------------------------------------------------------- the seven rules


def test_rule_1_a_made_record_on_the_foundation_list_is_foundation(tmp_path: Path) -> None:
    state = state_file()
    ci_role = role(record_ref=f"{ROLE_REF} (made)")
    result = rules(
        tmp_path,
        [state, ci_role],
        declared=declarations(
            foundation=[
                (STATE_ARN, STATE_REF),
                ("example-ci-read", "bootstrap.yaml sections.aws.read_role_name"),
            ]
        ),
    )
    settled(row(result, state), FOUNDATION, 1, f"record: {STATE_REF} ; needed: {STATE_REF}")
    settled(
        row(result, ci_role),
        FOUNDATION,
        1,
        "record: state bootstrap aws_iam_role.read ; needed: bootstrap.yaml "
        "sections.aws.read_role_name",
    )


def test_rule_2_a_made_record_names_it(tmp_path: Path) -> None:
    volume = vol(record_ref=f"{VOLUME_REF} (made)")
    image = resource(
        AWS, "us-east-2", "aws:ec2:DescribeImages:Images", "ami-0123456789abcdef0",
        record_ref=f"{BUILD_REF} (made)",
    )  # fmt: skip
    state = state_file()  # a state file that is not on the foundation list
    result = rules(tmp_path, [volume, image, state])
    settled(row(result, volume), RECORDED, 2,
            "record: state aws-ebs module.storage.aws_ebs_volume.storage")  # fmt: skip
    settled(row(result, image), RECORDED, 2, f"record: {BUILD_REF}")
    settled(row(result, state), RECORDED, 2, f"record: {STATE_REF}")


def test_a_used_record_never_makes_a_resource_recorded(tmp_path: Path) -> None:
    used = vol(record_ref="meta-state/runtime-facts.yaml runtimes.aws-example.network (used)")
    result = rules(tmp_path, [used])
    assert row(result, used)["class"] not in (RECORDED, FOUNDATION)
    assert row(result, used)["rule"] == 7


def test_rule_3_what_the_declarations_name_and_do_not_create(tmp_path: Path) -> None:
    subnet = resource(AWS, "us-east-2", SUBNETS, "subnet-0123456789abcdef0")
    provider = resource(
        AWS, "global", OIDC,
        f"arn:aws:iam::{ACCOUNT_ID}:oidc-provider/token.actions.githubusercontent.com",
    )  # fmt: skip
    pool = resource(GCP, "global", "gcp:iam.v1:iam.projects.locations.workloadIdentityPools"
                    ".list:workloadIdentityPools", "example-pool")  # fmt: skip
    field_ = "runtime_builders[0].networking.subnets[0].subnet_id"
    result = rules(
        tmp_path,
        [subnet, provider, pool],
        declared=declarations(
            declared=[
                ("subnet-0123456789abcdef0", "cfg/runtime-builders.yml", field_),
                ("example-pool", "bootstrap.yaml", "sections.gcp.pool"),
            ],
            foundation=[
                (
                    "token.actions.githubusercontent.com",
                    "bootstrap.yaml sections.aws.oidc_provider_exists",
                ),
                ("example-pool", "bootstrap.yaml sections.gcp.pool"),
            ],
        ),  # fmt: skip
        shared=[shared_entry("s-0001", {"id": "subnet-0123456789abcdef0"})],
    )
    settled(row(result, subnet), SHARED_KEPT, 3, f"the configuration: cfg/runtime-builders.yml"
            f" {field_}")  # fmt: skip
    # on the foundation list and named by no record: "shared, kept" by rule 3 (C1b)
    settled(row(result, provider), SHARED_KEPT, 3,
            "the configuration: bootstrap.yaml sections.aws.oidc_provider_exists")  # fmt: skip
    settled(row(result, pool), SHARED_KEPT, 3,
            "the configuration: bootstrap.yaml sections.gcp.pool")  # fmt: skip


def test_a_declaration_names_only_its_own_kind_in_its_own_place(tmp_path: Path) -> None:
    # T091 (reading AG): a resource that only shares a declared name is not shared
    volume = resource(AWS, "us-east-2", VOLUMES, "vol-0fedcba9876543210",
                      name="subnet-0123456789abcdef0")  # fmt: skip
    gcp_role = resource(GCP, "global", "gcp:iam.v1:iam.projects.serviceAccounts.list:accounts",
                        "example-ci-read")  # fmt: skip
    ci_role = role(record_ref=f"{ROLE_REF} (made)")
    field_ = "runtime_builders[0].networking.subnets[0].subnet_id"
    result = rules(
        tmp_path,
        [volume, gcp_role, ci_role],
        declared=declarations(
            declared=[("subnet-0123456789abcdef0", "cfg/runtime-builders.yml", field_)],
            foundation=[("example-ci-read", "bootstrap.yaml sections.aws.read_role_name")],
        ),
    )
    assert row(result, volume)["class"] != SHARED_KEPT
    assert row(result, gcp_role)["class"] != SHARED_KEPT
    settled(
        row(result, ci_role),
        FOUNDATION,
        1,
        "record: state bootstrap aws_iam_role.read ; needed: bootstrap.yaml "
        "sections.aws.read_role_name",
    )


def test_rule_4_the_operators_list_matches_exactly(tmp_path: Path) -> None:
    by_id = vol("vol-0aaaaaaaaaaaaaaa1")
    by_name = vol("vol-0aaaaaaaaaaaaaaa2", name="example-shared")
    near = vol("vol-0aaaaaaaaaaaaaaa3", name="Example-Shared")
    other_kind = resource(AWS, "us-east-2", SUBNETS, "subnet-0aaaaaaaaaaaaaaa4",
                          name="example-shared")  # fmt: skip
    result = rules(
        tmp_path,
        [by_id, by_name, near, other_kind],
        shared=[
            shared_entry("s-0001", {"id": "vol-0aaaaaaaaaaaaaaa1"}),
            shared_entry("s-0002", {"kind": VOLUMES, "name": "example-shared"}),
        ],
    )
    settled(row(result, by_id), SHARED_KEPT, 4, "the operator's list: shared.yaml s-0001")
    settled(row(result, by_name), SHARED_KEPT, 4, "the operator's list: shared.yaml s-0002")
    assert row(result, near)["rule"] == 7  # no pattern, no case folded
    assert row(result, other_kind)["rule"] == 7


def test_rule_5_a_mark_or_a_name_only_proposes(tmp_path: Path) -> None:
    marked = vol("vol-0aaaaaaaaaaaaaaa1", marks={"csis_config": MARK_VALUE})
    named = resource(AWS, "us-east-2", INSTANCES, "i-0aaaaaaaaaaaaaaa2", name="example-node-002")
    dated = vol("vol-0aaaaaaaaaaaaaaa3", creator="example-builder", created="2026-12-01T00:00:00Z")
    result = rules(
        tmp_path,
        [marked, named, dated],
        declared=declarations(names=[("example-node-002", "recorded hostname")]),
    )
    for item, evidence in (
        (marked, "mark: csis_config is this configuration's"),
        (named, "name: equals recorded hostname example-node-002"),
    ):
        found = row(result, item)
        unsettled(found, "proposed")
        assert (found["proposed_class"], found["rule"], found["evidence"]) == (
            UNRECORDED,
            5,
            evidence,
        )
    # a creation date and a creator never place a resource
    assert row(result, dated)["rule"] == 7


def test_rule_6_a_part_takes_its_parents_class(tmp_path: Path) -> None:
    instance = resource(AWS, "us-east-2", INSTANCES, "i-0123456789abcdef0",
                        record_ref="meta-state/instance-state.yaml instances.example-node"
                        ".current.instance_id (made)")  # fmt: skip
    attached = vol("vol-0aaaaaaaaaaaaaaa1", belongs_to=instance["key"])
    inner = resource(AWS, "us-east-2", "aws:ec2:DescribeSnapshots:Snapshots",
                     "snap-0aaaaaaaaaaaaaaa2", belongs_to=attached["key"])  # fmt: skip
    own = vol("vol-0aaaaaaaaaaaaaaa3", belongs_to=instance["key"])
    proposed = vol("vol-0aaaaaaaaaaaaaaa4", marks={"csis_config": MARK_VALUE})
    under = resource(AWS, "us-east-2", "aws:ec2:DescribeSnapshots:Snapshots",
                     "snap-0aaaaaaaaaaaaaaa5", belongs_to=proposed["key"])  # fmt: skip
    result = rules(
        tmp_path,
        [instance, attached, inner, own, proposed, under],
        shared=[shared_entry("s-0001", {"id": "vol-0aaaaaaaaaaaaaaa3"})],
    )
    settled(row(result, attached), RECORDED, 6, f"part of {instance['key']}, which is {RECORDED}")
    settled(row(result, inner), RECORDED, 6, f"part of {attached['key']}, which is {RECORDED}")
    # a part with evidence of its own keeps it
    settled(row(result, own), SHARED_KEPT, 4, "the operator's list: shared.yaml s-0001")
    # a part of what is not placed yet is not placed either
    found = row(result, under)
    unsettled(found)
    assert (found["rule"], found["evidence"]) == (
        6,
        f"part of {proposed['key']}, which is unclassified",
    )


def test_rule_7_nothing_links_it(tmp_path: Path) -> None:
    queue = resource(AWS, "us-east-2", QUEUES, "https://sqs.example.invalid/queue-1",
                     marks={})  # fmt: skip
    unmarked = vol("vol-0aaaaaaaaaaaaaaa1", marks={})
    unreadable = vol("vol-0aaaaaaaaaaaaaaa2", marks="not readable")
    recorded = vol("vol-0aaaaaaaaaaaaaaa3", record_ref=f"{VOLUME_REF} (made)")
    result = rules(tmp_path, [queue, unmarked, unreadable, recorded])
    settled(row(result, queue), NOT_OURS, 7, f"{NOTHING}; a kind this system never makes")
    settled(row(result, unmarked), NOT_OURS, 7, NOTHING)  # a volume is a kind it makes
    # C2: marks not readable fall to rule 7, settled, and the evidence says so
    settled(
        row(result, unreadable),
        NOT_OURS,
        7,
        "no record, name, declaration or list entry, and its marks were not readable",
    )


def test_a_complete_tagging_answer_without_the_arn_is_no_mark(tmp_path: Path) -> None:
    empty = vol("vol-0aaaaaaaaaaaaaaa1", marks={})
    other = vol("vol-0aaaaaaaaaaaaaaa2", marks={"Name": "example-thing"})
    result = rules(tmp_path, [empty, other])
    assert row(result, empty)["evidence"] == row(result, other)["evidence"] == NOTHING


@pytest.mark.parametrize(
    "case",
    [
        "another configuration's mark",
        "csis_ tags and no csis_config",
        "a record and the operator's list",
        "a record and another configuration's mark",
        "parents of different classes",
    ],
)
def test_what_the_evidence_cannot_settle_is_never_placed(tmp_path: Path, case: str) -> None:
    shared: list[str] = []
    extra: list[dict[str, Any]] = []
    if case == "another configuration's mark":
        item = vol(marks={"csis_config": "another-config"})
    elif case == "csis_ tags and no csis_config":
        item = vol(marks={"csis_series": "example-series", "csis_run": "r-1"})
    elif case == "a record and the operator's list":
        item = vol(record_ref=f"{VOLUME_REF} (made)", marks={"csis_config": MARK_VALUE})
        shared = [shared_entry("s-0001", {"id": item["identifier"]})]
    elif case == "a record and another configuration's mark":
        item = vol(record_ref=f"{VOLUME_REF} (made)", marks={"csis_config": "another-config"})
        extra = [vol("vol-0aaaaaaaaaaaaaaa9", record_ref=f"{BUILD_REF} (made)",
                     marks={"csis_config": MARK_VALUE})]  # fmt: skip
    else:
        recorded = vol("vol-0aaaaaaaaaaaaaaa7", record_ref=f"{VOLUME_REF} (made)")
        kept = vol("vol-0aaaaaaaaaaaaaaa8")
        shared = [shared_entry("s-0001", {"id": kept["identifier"]})]
        item = resource(AWS, "us-east-2", "aws:ec2:DescribeSnapshots:Snapshots",
                        "snap-0aaaaaaaaaaaaaaa1")  # fmt: skip
        item["belongs_to"] = [recorded["key"], kept["key"]]
        extra = [recorded, kept]
    result = rules(tmp_path, [item, *extra], shared=shared)
    found = row(result, item)
    unsettled(found)
    assert_evidence_form(found["evidence"])
    assert " ; " in found["evidence"] or case.startswith(("another", "csis_"))


# ------------------------------------------------------------- the decisions


def test_a_place_decision_gives_the_class_with_rule_decision(tmp_path: Path) -> None:
    marked = vol("vol-0aaaaaaaaaaaaaaa1", marks={"csis_config": MARK_VALUE})
    recorded = vol("vol-0aaaaaaaaaaaaaaa2", record_ref=f"{VOLUME_REF} (made)",
                   marks={"csis_config": MARK_VALUE})  # fmt: skip
    conflict = vol("vol-0aaaaaaaaaaaaaaa3", record_ref=f"{BUILD_REF} (made)")
    result = rules(
        tmp_path,
        [marked, recorded, conflict],
        entries={
            "place": [
                place("p-0001", resource=marked["key"], teardown="not approved"),
                place("p-0002", cls=NOT_OURS, resource=recorded["key"]),
                place("p-0003", cls=SHARED_KEPT, resource=conflict["key"]),
            ]
        },
        shared=[shared_entry("s-0001", {"id": conflict["identifier"]})],
    )
    found = row(result, marked)
    settled(found, UNRECORDED, "decision", f"decision: decisions.yaml p-0001 of {ON}")
    assert found["teardown"] == "not approved"
    # it can move a recorded resource out ...
    settled(row(result, recorded), NOT_OURS, "decision", f"decision: decisions.yaml p-0002 of {ON}")
    # ... and settle a conflict
    settled(row(result, conflict), SHARED_KEPT, "decision",
            f"decision: decisions.yaml p-0003 of {ON}")  # fmt: skip


def test_a_decision_or_shared_entry_naming_nothing_is_stale_and_has_no_effect(
    tmp_path: Path,
) -> None:
    item = vol(marks={"csis_config": MARK_VALUE})
    gone = f"{AWS}/us-east-2/{VOLUMES}/vol-0ffffffffffffff00"
    result = rules(
        tmp_path,
        [item],
        entries={
            "place": [place("p-0001", resource=gone)],
            "urgent": [entry("g-0001", resource=gone, rule="open-to-the-world", decision="noted")],
        },  # fmt: skip
        shared=[shared_entry("s-0001", {"id": "vol-0ffffffffffffff00"})],
    )
    assert stale(result) == {"decisions": ["p-0001", "g-0001"], "shared": ["s-0001"]}
    unsettled(row(result, item), "proposed")


def _unread_lines() -> list[dict[str, Any]]:
    return [
        {"call": "aws:iam:ListRoles", "region": "global", "reason": "access-refused", "ref": None},
        {"call": "aws:ec2:DescribeHosts", "region": "us-east-2", "reason": "access-refused",
         "ref": None},
        {"call": "aws:ec2:DescribeHosts", "region": "us-west-2", "reason": "access-refused",
         "ref": None},
        {"call": "aws:ec2:DescribeHosts", "region": "us-west-2", "reason": "truncated",
         "ref": None},
        {"call": "aws:s3:ListBuckets", "region": "global", "reason": "would-bill", "ref": None},
        {"resource": VOLUME, "reason": "record-only", "cloud_said": None, "ref": None},
        {"resource": STATE_FILE, "reason": "state-file-unread", "cloud_said": "AccessDenied",
         "ref": None},
        {"resource": "vol-0bbbbbbbbbbbbbbb1", "reason": "recorded-not-found",
         "cloud_said": "aws:ec2:DescribeVolumes answered without it", "ref": None},
    ]  # fmt: skip


def test_a_state_file_left_unread_as_would_bill_is_offered_its_allow_entry(
    tmp_path: Path, checkout: Path
) -> None:
    # T095: no `unread` form covers a state file that would bill; the `allow`
    # entry for `state-files` does, and the copied entry reads
    lines = [{"resource": STATE_FILE, "reason": "would-bill", "cloud_said": None, "ref": None}]
    result = rules(tmp_path, [], unread=lines)
    text, count = classify.to_decide(result, [], _date(2026, 12, 12))
    to_decide = yaml.safe_load(text)
    assert not to_decide.get("unread")
    (allowed,) = to_decide["allow"]
    assert allowed["call"] == "state-files" and allowed["why"] == "" and count == 1
    assert "would bill" in text and STATE_ARN in text
    # the operator copies the entry as it stands and writes its why
    copied = text.split("allow:\n", 1)[1].split("\nunread:", 1)[0]
    copied = "version: 1\nallow:\n" + copied.replace('why: ""', 'why: "the records are read"')
    decisions = classify.read_decisions(write(checkout, copied), would_bill=WOULD_BILL)
    assert [e.fields["call"] for e in decisions.allow] == ["state-files"]


def test_an_unread_call_decision_covers_one_call_one_reason_and_its_regions(
    tmp_path: Path,
) -> None:
    result = rules(
        tmp_path,
        [],
        unread=_unread_lines(),
        entries={
            "unread": [
                entry(
                    "u-0001",
                    call="aws:ec2:DescribeHosts",
                    reason="access-refused",
                    regions=["us-west-2"],
                    decision="accept",
                ),
                entry(
                    "u-0002",
                    call="aws:iam:ListRoles",
                    reason="access-refused",
                    regions="all",
                    decision="accept",
                ),
                entry(
                    "u-0003",
                    call="aws:s3:ListBuckets",
                    reason="would-bill",
                    regions="all",
                    decision="accept",
                ),
            ]
        },  # fmt: skip
    )
    assert unread_refs(result) == [
        "u-0002", None, "u-0001", None, "u-0003", None, None, None
    ]  # fmt: skip
    assert stale(result) == {"decisions": [], "shared": []}


def test_an_unread_call_decision_that_covers_nothing_is_stale(tmp_path: Path) -> None:
    result = rules(
        tmp_path,
        [],
        unread=_unread_lines(),
        entries={
            "unread": [
                entry(
                    "u-0001",
                    call="aws:ec2:DescribeHosts",
                    reason="throttled",
                    regions="all",
                    decision="accept",
                )
            ]
        },  # fmt: skip
    )
    assert unread_refs(result) == [None] * 8
    assert stale(result)["decisions"] == ["u-0001"]


@pytest.mark.parametrize(
    ("reason", "what", "index"),
    [
        ("record-only", VOLUME, 5),
        ("state-file-unread", STATE_FILE, 6),
        ("recorded-not-found", "vol-0bbbbbbbbbbbbbbb1", 7),
    ],
)
def test_an_unread_resource_decision_stops_one_resource(
    tmp_path: Path, reason: str, what: str, index: int
) -> None:
    result = rules(
        tmp_path,
        [],
        unread=_unread_lines(),
        entries={"unread": [unread_resource("u-0009", reason=reason, resource=what)]},
    )
    refs_ = unread_refs(result)
    assert refs_[index] == "u-0009"
    assert [r for n, r in enumerate(refs_) if n != index] == [None] * 7


def test_a_state_file_read_later_makes_its_decision_stale(tmp_path: Path) -> None:
    read_now = [line for line in _unread_lines() if line.get("reason") != "state-file-unread"]
    result = rules(
        tmp_path,
        [state_file()],
        unread=read_now,
        entries={
            "unread": [unread_resource("u-0009", reason="state-file-unread", resource=STATE_FILE)]
        },  # fmt: skip
    )
    assert stale(result)["decisions"] == ["u-0009"]
    assert all(ref is None for ref in unread_refs(result))


def test_an_accepted_state_file_makes_nothing_recorded(tmp_path: Path) -> None:
    volume = vol()  # what the unread state file would have recorded: no record here
    result = rules(
        tmp_path,
        [volume],
        unread=_unread_lines(),
        entries={
            "unread": [unread_resource("u-0009", reason="state-file-unread", resource=STATE_FILE)]
        },  # fmt: skip
    )
    assert row(result, volume)["class"] not in (RECORDED, FOUNDATION)


def counted(count: int, *, take: str = TAKE, ref: str = "u-0005") -> Entry:
    return entry(ref, take=take, all_with_reason="access-refused", count=count, decision="accept")


def test_the_counted_line_accepts_every_outcome_only_with_the_right_count(
    tmp_path: Path,
) -> None:
    result = rules(tmp_path, [], unread=_unread_lines(), entries={"unread": [counted(3)]})
    assert unread_refs(result) == ["u-0005"] * 3 + [None] * 5
    for wrong in (2, 4):
        text = render({"unread": [counted(wrong)]})
        code, sentence = refusal(
            lambda text=text: classify.apply_rules(
                view([], unread=_unread_lines()),
                read(tmp_path, text),
                classify.read_shared(write(tmp_path, shared_file(), "shared.yaml")),
                mark=MARK_VALUE,
            )
        )
        assert code == 9
        match = DOES_NOT_READ.match(sentence)
        assert match and int(match.group(1)) == text.splitlines().index('  - ref: "u-0005"') + 1


def test_the_counted_line_naming_an_earlier_take_is_stale(tmp_path: Path) -> None:
    result = rules(
        tmp_path,
        [],
        unread=_unread_lines(),
        entries={"unread": [counted(99, take="20261201T000000Z")]},
    )
    assert unread_refs(result) == [None] * 8
    assert stale(result)["decisions"] == ["u-0005"]


def test_the_counted_line_beside_a_call_decision_of_its_reason_is_refused(
    tmp_path: Path,
) -> None:
    code, sentence = refusal(
        lambda: rules(
            tmp_path,
            [],
            unread=_unread_lines(),
            entries={
                "unread": [
                    entry(
                        "u-0001",
                        call="aws:iam:ListRoles",
                        reason="access-refused",
                        regions="all",
                        decision="accept",
                    ),
                    counted(3),
                ]
            },  # fmt: skip
        )
    )
    assert (code, sentence) == (9, "two decisions about the same thing: u-0001 and u-0005")


@pytest.mark.parametrize(
    "reason", ["would-bill", "record-only", "recorded-not-found", "state-file-unread"]
)
def test_the_counted_line_is_refused_for_the_four_reasons(tmp_path: Path, reason: str) -> None:
    text = render({"unread": [entry("u-0005", take=TAKE, all_with_reason=reason, count=1,
                                    decision="accept")]})  # fmt: skip
    assert_does_not_read(tmp_path, text)


# ---------------------------------------------------- every resource, one class


def _mixed() -> list[dict[str, Any]]:
    instance = resource(
        AWS,
        "us-east-2",
        INSTANCES,
        "i-0123456789abcdef0",
        record_ref="meta-state/instance-state.yaml instances.example-node.current.instance_id"
        " (made)",
        marks={"csis_config": MARK_VALUE},
    )
    return [
        instance,
        vol("vol-0aaaaaaaaaaaaaaa1", belongs_to=instance["key"]),
        vol("vol-0aaaaaaaaaaaaaaa2", marks={"csis_config": MARK_VALUE}),
        vol("vol-0aaaaaaaaaaaaaaa3", marks={"csis_config": "another-config"}),
        vol("vol-0aaaaaaaaaaaaaaa4", marks="not readable"),
        vol("vol-0aaaaaaaaaaaaaaa5", name="example-shared"),
        state_file(),
        role(record_ref=f"{ROLE_REF} (made)"),
        resource(AWS, "us-east-2", SUBNETS, "subnet-0123456789abcdef0"),
        resource(AWS, "us-east-2", QUEUES, "https://sqs.example.invalid/queue-1"),
    ]


def _mixed_result(tmp_path: Path) -> tuple[list[dict[str, Any]], Any]:
    items = _mixed()
    result = rules(
        tmp_path,
        items,
        declared=declarations(
            declared=[
                (
                    "subnet-0123456789abcdef0",
                    "cfg/runtime-builders.yml",
                    "runtime_builders[0].networking.subnets[0].subnet_id",
                )
            ],
            foundation=[
                (STATE_ARN, STATE_REF),
                ("example-ci-read", "bootstrap.yaml sections.aws.read_role_name"),
            ],
        ),  # fmt: skip
        shared=[shared_entry("s-0001", {"kind": VOLUMES, "name": "example-shared"})],
        entries={"place": [place("p-0001", resource=items[2]["key"])]},
    )
    return items, result


def test_every_resource_has_one_class_and_one_line_of_evidence(tmp_path: Path) -> None:
    items, result = _mixed_result(tmp_path)
    classes = field(result, "classes")
    assert [r["resource"] for r in classes] == [i["key"] for i in items]
    for found in classes:
        assert set(found) >= {
            "resource", "class", "status", "proposed_class", "rule", "evidence",
            "carried_from", "teardown",
        }  # fmt: skip
        assert found["status"] in ("settled", "proposed", "unconfirmed", "none")
        assert found["rule"] in (1, 2, 3, 4, 5, 6, 7, "decision")
        assert found["class"] in (*FIVE, None) and found["proposed_class"] in (*FIVE, None)
        assert (found["class"] is not None) == (found["status"] == "settled")
        assert_evidence_form(found["evidence"])
        assert found["carried_from"] is None
        if found["teardown"] is not None:
            assert found["class"] == UNRECORDED
            assert found["teardown"] in ("approved", "not approved")


def test_nothing_is_this_configurations_without_a_record_or_a_decision(tmp_path: Path) -> None:
    items, result = _mixed_result(tmp_path)
    by_key = {i["key"]: i for i in items}
    classes = {r["resource"]: r for r in field(result, "classes")}
    for key, found in classes.items():
        if found["class"] in (RECORDED, FOUNDATION):
            owner = by_key[key]
            if found["rule"] == 6:
                owner = by_key[str(owner["belongs_to"])]
            assert str(owner["record_ref"]).endswith("(made)"), found  # SC-002
        if found["class"] == UNRECORDED:
            assert found["rule"] == "decision", found
    # a mark alone places nothing
    assert classes[items[3]["key"]]["class"] is None


def test_a_shared_classification_says_which_of_the_two_placed_it(tmp_path: Path) -> None:
    _, result = _mixed_result(tmp_path)
    for found in field(result, "classes"):
        if found["class"] == SHARED_KEPT and found["rule"] != "decision":
            assert found["evidence"].startswith(("the configuration: ", "the operator's list: "))


# ------------------------------------------------------------- the files written


def test_each_run_writes_a_new_classification_and_the_views(checkout: Path) -> None:
    st = store_module.Store(checkout, {})
    lines = _unread_lines()
    take_dir = write_take(
        st.path,
        take_id=TAKE,
        resources=_mixed(),
        calls=[],
        extra={"unread.jsonl": lines},
        declarations=declarations(
            foundation=[
                (STATE_ARN, STATE_REF),
                ("example-ci-read", "bootstrap.yaml sections.aws.read_role_name"),
            ]
        ),  # fmt: skip
    )
    taken = classify.read_take(take_dir)
    assert taken.id == TAKE and len(taken.resources) == 10 and len(taken.unread) == len(lines)
    decisions = classify.read_decisions(
        write(checkout, render({"place": [place("p-0001", resource=f"{AWS}/x/y/z")]})),
        would_bill=WOULD_BILL,
    )
    listed = classify.read_shared(write(checkout, shared_file(), "shared.yaml"))
    result = classify.apply_rules(taken, decisions, listed, mark=MARK_VALUE)
    first = classify.write_run(st, take_dir, result, on=_date(2026, 12, 12))
    assert first["classes"].name == "classes-1.jsonl"
    kept = first["classes"].read_bytes()
    second = classify.write_run(st, take_dir, result, on=_date(2026, 12, 12))
    assert second["classes"].name == "classes-2.jsonl"
    assert first["classes"].read_bytes() == kept  # beside the earlier one, unchanged
    rows = [json.loads(line) for line in kept.decode("utf-8").splitlines()]
    assert [r["resource"] for r in rows if "resource" in r] == [i["key"] for i in _mixed()]

    to_decide = yaml.safe_load(second["to_decide"].read_text(encoding="utf-8"))
    assert set(to_decide) <= {"version", "unread", "place", "confirm", "urgent"}
    entries = [e for kind in ("unread", "place", "urgent") for e in to_decide.get(kind) or []]
    assert entries and all(e["ref"] and e["why"] == "" for e in entries)
    refs_ = [e["ref"] for e in entries]
    assert len(set(refs_)) == len(refs_)
    by_resource = {(e.get("resource"), e.get("reason")) for e in to_decide["unread"]}
    assert {
        (VOLUME, "record-only"),
        (STATE_FILE, "state-file-unread"),
        ("vol-0bbbbbbbbbbbbbbb1", "recorded-not-found"),
    } <= by_resource
    by_count = {
        e["all_with_reason"]: e["count"] for e in to_decide["unread"] if "all_with_reason" in e
    }
    assert by_count == {"access-refused": 3, "truncated": 1}  # never would-bill
    assert all(e["take"] == TAKE for e in to_decide["unread"] if "all_with_reason" in e)
    calls = {(e["call"], e["reason"]): e["regions"] for e in to_decide["unread"] if "call" in e}
    assert calls[("aws:ec2:DescribeHosts", "access-refused")] == ["us-east-2", "us-west-2"]
    assert ("aws:s3:ListBuckets", "would-bill") in calls
    placed = {e["resource"]: e for e in to_decide.get("place") or []}
    assert _mixed()[2]["key"] in placed and _mixed()[3]["key"] in placed
    assert placed[_mixed()[2]["key"]]["class"] == UNRECORDED  # the rules' proposal

    findings = json.loads(second["findings"].read_text(encoding="utf-8"))
    assert findings["stale"] == {"decisions": ["p-0001"], "shared": []}


def test_an_entry_of_to_decide_completed_reads_as_a_decision(checkout: Path) -> None:
    st = store_module.Store(checkout, {})
    take_dir = write_take(st.path, take_id=TAKE, resources=_mixed(), calls=[],
                          extra={"unread.jsonl": _unread_lines()})  # fmt: skip
    empty = classify.read_decisions(write(checkout, render({})), would_bill=WOULD_BILL)
    listed = classify.read_shared(write(checkout, shared_file(), "shared.yaml"))
    result = classify.apply_rules(classify.read_take(take_dir), empty, listed, mark=MARK_VALUE)
    written = classify.write_run(st, take_dir, result, on=_date(2026, 12, 12))
    to_decide = yaml.safe_load(written["to_decide"].read_text(encoding="utf-8"))
    completed: dict[str, Any] = {"version": 1}
    for kind in ("unread", "place"):
        rows_ = []
        for item in to_decide.get(kind) or []:
            if kind == "unread" and "all_with_reason" in item:
                continue  # in place of the single entries, not beside them
            # PyYAML's safe loader reads the key `on` as true; the operator's file has `on`
            item = {("on" if k is True else k): v for k, v in item.items()}
            item = {**item, "why": "the operator's reason"}
            if kind == "place":
                item["class"] = NOT_OURS
                item.pop("teardown", None)
            rows_.append(item)
        completed[kind] = rows_
    path = checkout / "completed.yaml"
    path.write_text(yaml.safe_dump(completed, sort_keys=False), encoding="utf-8")
    classify.read_decisions(path, would_bill=WOULD_BILL)  # reads, without a refusal


# ============================================ carried over, confirmed (T061)
#
# FR-015; research R9 "The acceptance flow"; decision D6; contracts/files.md. What
# these cases ask of ``account_inventory.classify`` (T064): ``apply_rules`` takes
# ``classified=classify.Classified(take, classes, resources)``, the classified
# inventory's take id, its frozen classification and that take's resources; and
# ``classify.read_classified(store_dir)`` reads it, or gives None.

OLDER_TAKE = "20261211T000000Z"


def _frozen(
    items: Sequence[Mapping[str, Any]], classes: Sequence[tuple[str, int | str, str]]
) -> Any:
    rows = [
        {
            "resource": item["key"], "class": cls, "status": "settled", "proposed_class": None,
            "rule": rule, "evidence": evidence, "carried_from": None, "teardown": None,
        }
        for item, (cls, rule, evidence) in zip(items, classes, strict=True)
    ]  # fmt: skip
    return classify.Classified(take=OLDER_TAKE, classes=rows, resources=[dict(i) for i in items])


def retake(
    tmp_path: Path,
    newer: Sequence[Mapping[str, Any]],
    classified: Any,
    *,
    entries: Mapping[str, Sequence[Entry]] | None = None,
    shared: Sequence[str] = (),
) -> Any:
    decisions = read(tmp_path, render(entries or {}))
    listed = classify.read_shared(write(tmp_path, shared_file(*shared), "shared.yaml"))
    return classify.apply_rules(
        view(newer), decisions, listed, mark=MARK_VALUE, classified=classified
    )


NOT_OURS_LINE = (NOT_OURS, 7, NOTHING)
LISTED_LINE = (SHARED_KEPT, 4, "the operator's list: shared.yaml s-0001")


def test_an_unchanged_resource_keeps_its_class_and_evidence(tmp_path: Path) -> None:
    item = vol("vol-0aaaaaaaaaaaaaaa1")
    # placed by an entry the operator's list no longer holds: the rules would now say
    # "not this configuration's", but nothing changed, so nothing resets
    result = retake(tmp_path, [item], _frozen([item], [LISTED_LINE]))
    found = row(result, item)
    settled(found, SHARED_KEPT, 4, "the operator's list: shared.yaml s-0001")
    assert found["carried_from"] == OLDER_TAKE


def test_an_added_resource_has_no_class_until_placed(tmp_path: Path) -> None:
    kept = vol("vol-0aaaaaaaaaaaaaaa1")
    added = vol("vol-0aaaaaaaaaaaaaaa2", marks={"csis_config": MARK_VALUE})
    result = retake(tmp_path, [kept, added], _frozen([kept], [NOT_OURS_LINE]))
    found = row(result, added)
    unsettled(found, "proposed")
    assert found["carried_from"] is None


def test_a_changed_resource_is_held_unconfirmed_until_confirmed(tmp_path: Path) -> None:
    old = vol("vol-0aaaaaaaaaaaaaaa1", record_ref=f"{VOLUME_REF} (made)", name="before")
    new = {**old, "name": "after"}
    frozen = _frozen([old], [(RECORDED, 2, "record: state aws-ebs x")])
    result = retake(tmp_path, [new], frozen)
    found = row(result, new)
    unsettled(found, "unconfirmed")
    assert (found["proposed_class"], found["rule"]) == (RECORDED, 2)
    assert found["carried_from"] is None
    confirmed = retake(tmp_path, [new], frozen,
                       entries={"confirm": [confirm("c-0001", resource=new["key"])]})  # fmt: skip
    settled(row(confirmed, new), RECORDED, 2,
            "record: state aws-ebs module.storage.aws_ebs_volume.storage")  # fmt: skip
    elsewhere = retake(
        tmp_path, [new], frozen,
        entries={"confirm": [confirm("c-0001", resource=new["key"], take=OLDER_TAKE)]},
    )  # fmt: skip
    unsettled(row(elsewhere, new), "unconfirmed")
    assert stale(elsewhere)["decisions"] == ["c-0001"]


def test_a_confirm_of_what_did_not_change_is_stale(tmp_path: Path) -> None:
    item = vol("vol-0aaaaaaaaaaaaaaa1")
    result = retake(tmp_path, [item], _frozen([item], [NOT_OURS_LINE]),
                    entries={"confirm": [confirm("c-0001", resource=item["key"])]})  # fmt: skip
    assert stale(result)["decisions"] == ["c-0001"]


def _d6() -> tuple[list[dict[str, Any]], list[dict[str, Any]], Any]:
    olds = [
        vol("vol-0aaaaaaaaaaaaaaa1", name="a"),
        vol("vol-0aaaaaaaaaaaaaaa2", name="b"),
        vol("vol-0aaaaaaaaaaaaaaa3", name="c"),  # was "shared, kept": its class moves
        vol("vol-0aaaaaaaaaaaaaaa4", name="d", record_ref=f"{VOLUME_REF} (made)"),
        vol("vol-0aaaaaaaaaaaaaaa5", name="e"),  # unchanged
    ]
    news = [{**o, "name": o["name"] + "2"} for o in olds[:4]] + [olds[4]]
    frozen = _frozen(
        olds,
        [NOT_OURS_LINE, NOT_OURS_LINE, LISTED_LINE, (RECORDED, 2, "record: x"), NOT_OURS_LINE],
    )
    return olds, news, frozen


def all_of_class(count: int, *, take: str = TAKE) -> Entry:
    return entry("c-0002", take=take, all_of_class=NOT_OURS, count=count)


def test_the_counted_confirm_takes_not_ours_whose_class_did_not_change(tmp_path: Path) -> None:
    _, news, frozen = _d6()
    result = retake(tmp_path, news, frozen, entries={"confirm": [all_of_class(2)]})
    settled(row(result, news[0]), NOT_OURS, 7, NOTHING)
    settled(row(result, news[1]), NOT_OURS, 7, NOTHING)
    unsettled(row(result, news[2]), "unconfirmed")  # its class by the rules moved
    unsettled(row(result, news[3]), "unconfirmed")  # another class
    assert row(result, news[4])["carried_from"] == OLDER_TAKE


@pytest.mark.parametrize("count", [1, 3])
def test_the_counted_confirm_with_a_wrong_count_is_refused(tmp_path: Path, count: int) -> None:
    _, news, frozen = _d6()
    text = render({"confirm": [all_of_class(count)]})
    code, sentence = refusal(
        lambda: classify.apply_rules(
            view(news),
            read(tmp_path, text),
            classify.read_shared(write(tmp_path, shared_file(), "shared.yaml")),
            mark=MARK_VALUE,
            classified=frozen,
        )
    )
    assert code == 9
    assert (
        sentence
        == f"decisions.yaml does not read: line {text.splitlines().index('  - ref: "c-0002"') + 1}"
    )


def test_the_counted_confirm_naming_another_take_is_stale(tmp_path: Path) -> None:
    _, news, frozen = _d6()
    result = retake(tmp_path, news, frozen,
                    entries={"confirm": [all_of_class(9, take=OLDER_TAKE)]})  # fmt: skip
    assert stale(result)["decisions"] == ["c-0002"]
    unsettled(row(result, news[0]), "unconfirmed")


def test_the_classified_inventory_is_read_from_the_store(tmp_path: Path) -> None:
    st = tmp_path / "_private" / "account-inventory"
    assert classify.read_classified(st) is None
    items = [vol("vol-0aaaaaaaaaaaaaaa1")]
    write_take(st, take_id=OLDER_TAKE, resources=items)
    frozen = st / "classified" / OLDER_TAKE
    frozen.mkdir(parents=True)
    rows = _frozen(items, [NOT_OURS_LINE]).classes
    (frozen / "classes.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8"
    )
    (st / "classified" / "current").write_text(OLDER_TAKE + "\n", encoding="utf-8")
    found = classify.read_classified(st)
    assert found is not None
    assert (found.take, found.classes, found.resources) == (OLDER_TAKE, rows, items)


def test_to_decide_gives_each_changed_resource_to_confirm(tmp_path: Path) -> None:
    # contracts/files.md "to-decide.yaml": "each changed resource to confirm, with what
    # changed"; and decision D6's line, with the take and the count filled in
    _, news, frozen = _d6()
    result = retake(tmp_path, news, frozen)
    text, count = classify.to_decide(result, [], _date(2026, 12, 12))
    loaded = yaml.safe_load(text)
    singles = [e for e in loaded["confirm"] if "resource" in e]
    assert [e["resource"] for e in singles] == [n["key"] for n in news[:4]]
    assert {e["take"] for e in loaded["confirm"]} == {TAKE}
    assert "# changed: name" in text
    (counted,) = [e for e in loaded["confirm"] if "all_of_class" in e]
    assert (counted["all_of_class"], counted["count"]) == (NOT_OURS, 2)
    assert count == 5
    # completed and copied whole, the entries read and confirm every one of them
    entries = [{("on" if k is True else k): v for k, v in e.items()} for e in loaded["confirm"]]
    for entry in entries:
        entry["why"] = "the operator's reason"
    path = tmp_path / "completed.yaml"
    path.write_text(yaml.safe_dump({"version": 1, "confirm": entries}), encoding="utf-8")
    decisions = classify.read_decisions(path, would_bill=WOULD_BILL)
    listed = classify.read_shared(write(tmp_path, shared_file(), "shared.yaml"))
    confirmed = classify.apply_rules(
        view(news), decisions, listed, mark=MARK_VALUE, classified=frozen
    )
    assert [row(confirmed, n)["status"] for n in news] == ["settled"] * 5
