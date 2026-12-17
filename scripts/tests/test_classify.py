"""The reader of the operator's two files (specification 002, task T011; reading A).

Data model "Decision", "The decisions file's settings", "The operator's list of shared
things"; contracts/files.md "decisions.yaml" and "shared.yaml"; readings E and F. "The
script reads the file and never writes it." The rules that use the entries are T055's.
The counted forms (`all_with_reason` and `count`; `all_of_class` and `count`) were
retired by the amendment of 2026-12-16 and no longer read (T115, T120); the same
amendment added the regions a take may read (T124), written since T129 as
`settings.<type>.accounts`, each account with its own `regions`; since T133 an AWS
account's entry also carries the sign-in, `profile`, which was `settings.aws_profile`.

What these cases ask of ``account_inventory.classify`` (T016):

- ``classify.read_decisions(path, *, would_bill=...)`` reads and checks
  ``decisions.yaml`` and hands it back: ``settings`` (with ``copy_to``, None when
  absent, and ``accounts``, empty when no type is written, each with its ``cloud``,
  its ``name``, its ``line``, its ``profile``, None when the entry names none, and
  its ``regions``, None when the account is read whole) and one list for each kind of
  entry, ``allow``, ``unread``, ``place``, ``confirm`` and ``urgent``, whose entries
  carry their ``ref``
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
from tests.conftest import ACCOUNT_ID, MARKER_ID, PROFILE, PROJECT_ID, git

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


def accounts(cloud: str = "aws", *entries: Mapping[str, Any]) -> dict[str, Any]:
    """``settings.<type>``: the type's ``accounts``, one entry by default."""
    named_by = "account_id" if cloud == "aws" else "project_id"
    name = ACCOUNT_ID if cloud == "aws" else PROJECT_ID
    return {cloud: {"accounts": list(entries) or [{named_by: name}]}}


def aws_account(**more: Any) -> dict[str, Any]:
    return {"account_id": ACCOUNT_ID, **more}


def gcp_account(**more: Any) -> dict[str, Any]:
    return {"project_id": PROJECT_ID, **more}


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


def unread_counted(ref: str = "u-0003", reason: str = "access-refused", **more: Any) -> Entry:
    """The counted form decision B1 gave ``unread``: retired on 2026-12-16 (T120)."""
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


def confirm_counted(ref: str = "c-0002", cls: str = "not this configuration's") -> Entry:
    """The counted form decision D6 gave ``confirm``: retired on 2026-12-16 (T120)."""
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
            ],
            "place": [
                place("p-0001"),
                place("p-0002", "not this configuration's", MARKED),
                place("p-0003", "shared, kept", STATE_FILE),
            ],
            "confirm": [confirm("c-0001"), confirm("c-0002", resource=MARKED)],
            "urgent": [urgent("g-0001"), urgent("g-0002", "billing-no-owner")],
        },
        settings={
            "copy_to": str(outside),
            **accounts("aws", aws_account(profile=PROFILE, regions=["us-east-2", "us-east-1"])),
            **accounts("gcp", gcp_account(regions=["us-east1"])),
        },
    )
    decisions = read(tmp_path, text)
    assert refs(field(decisions, "allow")) == ["a-0001", "a-0002"]
    assert refs(field(decisions, "unread")) == [
        "u-0001",
        "u-0004",
        "u-0002",
        "u-0005",
        "u-0006",
    ]
    assert refs(field(decisions, "place")) == ["p-0001", "p-0002", "p-0003"]
    assert refs(field(decisions, "confirm")) == ["c-0001", "c-0002"]
    assert refs(field(decisions, "urgent")) == ["g-0001", "g-0002"]
    settings = field(decisions, "settings")
    assert str(field(settings, "copy_to")) == str(outside)
    aws, gcp = field(settings, "accounts")
    assert (field(aws, "cloud"), field(aws, "name")) == ("aws", ACCOUNT_ID)
    assert field(aws, "regions") == ("us-east-2", "us-east-1")
    # the operator, 2026-12-16: "aws_profile: should become a "profile" element under
    # a given account"
    assert field(aws, "profile") == PROFILE
    assert (field(gcp, "cloud"), field(gcp, "name")) == ("gcp", PROJECT_ID)
    assert field(gcp, "profile") is None
    assert field(gcp, "regions") == ("us-east1",)
    # each entry knows the line it was written on, which a refusal may name
    lines = text.splitlines()
    assert "aws:" in lines[field(aws, "line") - 1] and "gcp:" in lines[field(gcp, "line") - 1]


def test_every_setting_is_optional(tmp_path: Path) -> None:
    decisions = read(tmp_path, render({"place": [place()]}))
    settings = field(decisions, "settings")
    assert field(settings, "copy_to") is None
    assert field(settings, "accounts") == ()  # no account: a take reads every region
    assert refs(field(decisions, "place")) == ["p-0001"]


def test_an_account_with_no_regions_is_read_whole(tmp_path: Path) -> None:
    # the operator, 2026-12-16: "The settings: element should have a type (gcp, aws,
    # azure, etc...) and an account configuraton including whatever identifiers are
    # needed for that cloud under that, and then a "regions:" field under accounts"
    text = render(
        settings={**accounts("aws"), **accounts("gcp", gcp_account(regions=["us-east1"]))}
    )
    aws, gcp = field(field(read(tmp_path, text), "settings"), "accounts")
    assert field(aws, "regions") is None  # no list: every region of the account
    assert field(aws, "profile") is None  # no profile: the runtime's is used
    assert field(gcp, "regions") == ("us-east1",)


def test_the_settings_are_read_as_the_operator_writes_them(tmp_path: Path) -> None:
    # block style, each account on its own lines; an account id is twelve digits and
    # is read as written, whether quoted or not: YAML alone would read the first of
    # these as an octal number and the second as a whole number
    text = (
        "version: 1\n"
        "settings:\n"
        "  aws:\n"
        "    accounts:\n"
        "      - account_id: 012345670123\n"
        '        regions: ["us-east-1", "us-east-2"]\n'
        "      - account_id: 111122223333\n"
        "        profile: example-readonly\n"
        "  gcp:\n"
        "    accounts:\n"
        "      - project_id: example-project\n"
        "        regions:\n"
        "          - us-east1\n"
    )
    first, second, gcp = field(field(read(tmp_path, text), "settings"), "accounts")
    assert (field(first, "name"), field(first, "line")) == ("012345670123", 5)
    assert field(first, "regions") == ("us-east-1", "us-east-2")
    assert (field(second, "name"), field(second, "line")) == ("111122223333", 7)
    assert field(second, "regions") is None
    assert (field(first, "profile"), field(second, "profile")) == (None, "example-readonly")
    assert (field(gcp, "cloud"), field(gcp, "name"), field(gcp, "line")) == (
        "gcp",
        "example-project",
        11,
    )
    assert field(gcp, "regions") == ("us-east1",)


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
    "settings with a ref": lambda _: render(settings={"ref": "s-0001", **accounts("aws")}),
    "the flat aws_profile of decision D5, retired": lambda _: render(
        settings={"aws_profile": PROFILE}
    ),
    "a Google Cloud account with a profile": lambda _: render(
        settings=accounts("gcp", gcp_account(profile=PROFILE))
    ),
    "a profile that is empty": lambda _: render(settings=accounts("aws", aws_account(profile=""))),
    "a profile that is not a name": lambda _: render(
        settings=accounts("aws", aws_account(profile=[PROFILE]))
    ),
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
    "the counted unread form, retired": lambda _: render({"unread": [unread_counted()]}),
    "the counted unread form for would-bill": lambda _: render(
        {"unread": [unread_counted(reason="would-bill")]}
    ),
    "unread mixing call and resource": lambda _: render({"unread": [unread_call(resource=VOLUME)]}),
    "the counted unread form beside a call": lambda _: render(
        {"unread": [unread_counted(call="aws:iam:ListRoles")]}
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
    "confirm without its resource": lambda _: render({"confirm": [confirm(resource=None)]}),
    "the counted confirm form, retired": lambda _: render({"confirm": [confirm_counted()]}),
    "the flat regions of T124, retired": lambda _: render(
        settings={"regions": ["us-east-2", "us-east1"]}
    ),
    "a type the inventory cannot read": lambda _: render(
        settings={"azure": {"accounts": [{"subscription_id": "example"}]}}
    ),
    "a type that is not a mapping": lambda _: render(settings={"aws": [aws_account()]}),
    "a type without its accounts": lambda _: render(settings={"aws": {}}),
    "a type with a key that is not accounts": lambda _: render(
        settings={"aws": {"accounts": [aws_account()], "regions": ["us-east-2"]}}
    ),
    "accounts that is not a list": lambda _: render(settings={"aws": {"accounts": aws_account()}}),
    "accounts empty": lambda _: render(settings={"aws": {"accounts": []}}),
    "an account that is not a mapping": lambda _: render(
        settings={"aws": {"accounts": [ACCOUNT_ID]}}
    ),
    "an AWS account without its account_id": lambda _: render(
        settings=accounts("aws", {"regions": ["us-east-2"]})
    ),
    "a Google Cloud account without its project_id": lambda _: render(
        settings=accounts("gcp", {"regions": ["us-east1"]})
    ),
    "an AWS account named by a project_id": lambda _: render(
        settings=accounts("aws", gcp_account())
    ),
    "a Google Cloud account named by an account_id": lambda _: render(
        settings=accounts("gcp", aws_account())
    ),
    "an account with a key it does not have": lambda _: render(
        settings=accounts("aws", aws_account(role="reader"))
    ),
    "an account_id that is not twelve digits": lambda _: render(
        settings=accounts("aws", {"account_id": "1111-2222-3333"})
    ),
    "an account_id that is a list": lambda _: render(
        settings=accounts("aws", {"account_id": [ACCOUNT_ID]})
    ),
    "a project_id no project has": lambda _: render(
        settings=accounts("gcp", {"project_id": "Example Project"})
    ),
    "the same account twice": lambda _: render(
        settings=accounts("aws", aws_account(regions=["us-east-2"]), aws_account())
    ),
    "regions that is not a list": lambda _: render(
        settings=accounts("aws", aws_account(regions="us-east-2"))
    ),
    "regions empty": lambda _: render(settings=accounts("aws", aws_account(regions=[]))),
    "regions naming one twice": lambda _: render(
        settings=accounts("aws", aws_account(regions=["us-east-2", "us-east-2"]))
    ),
    "regions with a name no region has": lambda _: render(
        settings=accounts("gcp", gcp_account(regions=["US-EAST1"]))
    ),
    "regions holding what is not a name": lambda _: render(
        settings=accounts("aws", aws_account(regions=[["us-east-2"]]))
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


# What the parser itself cannot take (T146): each was a fault of the script (exit 70)
# that named no line. It stands on the fourth line, in an entry otherwise whole.
MALFORMED: dict[str, bytes] = {
    "an impossible date": b"    on: 2026-02-31",
    "an unknown tag": b"    why: !mine x",
    "a tag its value cannot take": b"    on: !!timestamp soon",
    "a number that is none": b"    why: !!int x",
    "a byte that is not UTF-8": b"    why: caf\xe9",
    "a NUL": b"    why: a\x00b",
    "a list inside itself": b"    why: &a [*a]",
}


@pytest.mark.parametrize("case", sorted(MALFORMED))
@pytest.mark.parametrize("name", ["decisions.yaml", "shared.yaml"])
def test_what_the_parser_cannot_take_is_refused_by_its_line(
    tmp_path: Path, name: str, case: str
) -> None:
    rest = ['    why: "a reason"' if b"on:" in MALFORMED[case] else "    on: 2026-12-12"]
    if name == "shared.yaml":
        kind, rest = "shared", [*rest, "    match: {id: vpc-1}"]
    else:
        kind, rest = "place", [*rest, f'    resource: "{VOLUME}"', f'    class: "{SHARED_KEPT}"']
    path = tmp_path / name
    path.write_bytes(
        f"version: 1\n{kind}:\n  - ref: x-0001\n".encode()
        + MALFORMED[case]
        + ("\n" + "\n".join(rest) + "\n").encode()
    )
    code, sentence = refusal(
        lambda: (
            classify.read_shared(path)
            if name == "shared.yaml"
            else classify.read_decisions(path, would_bill=WOULD_BILL)
        )
    )
    assert (code, sentence) == (9, f"{name} does not read: line 4")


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

from account_inventory import cli, records, sweep, teardown  # noqa: E402
from account_inventory import store as store_module  # noqa: E402
from tests.conftest import (  # noqa: E402
    CONFIG_ID,
    MARK_VALUE,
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
    r"name: equals the one in record (meta-state/\S+|state \S+) \S+",
    r"part of \S+, which is (" + "|".join(map(re.escape, FIVE)) + r"|unclassified)",
    r"part of \S+, which the take did not see",
    r"decision: decisions\.yaml \S+ of [0-9]{4}-[0-9]{2}-[0-9]{2}",
    # FR-009 as amended on 2026-12-16: what shows this configuration made a resource
    # a decision approves for teardown (T123)
    r"made: record: \S.*",
    r"made: mark: csis_config is this configuration's",
    r"made: part of \S+, which is on the teardown list",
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


def test_rule_5_a_record_that_gives_only_the_name_proposes(tmp_path: Path) -> None:
    # T139: `records.link` found a record of this name and not of this volume, and the
    # volume does not carry this configuration's mark
    ref = "meta-state/storage.yaml storages.scratch (named)"
    state_ref = "state file meta-state/state-locations.yaml workspaces.efs aws_ebs_volume.x (named)"
    plain = vol("vol-0aaaaaaaaaaaaaaa1", name="scratch", record_ref=ref)
    of_state = vol("vol-0aaaaaaaaaaaaaaa2", name="scratch", record_ref=state_ref)
    marked = vol("vol-0aaaaaaaaaaaaaaa3", name="scratch", record_ref=state_ref,
                 marks={"csis_config": MARK_VALUE})  # fmt: skip
    foreign = vol("vol-0aaaaaaaaaaaaaaa4", name="scratch", record_ref=ref,
                  marks={"csis_config": "another-config"})  # fmt: skip
    result = rules(tmp_path, [plain, of_state, marked, foreign])
    for item, evidence in (
        (plain, "name: equals the one in record meta-state/storage.yaml storages.scratch"),
        (of_state, "name: equals the one in record state efs aws_ebs_volume.x"),
        (marked, "mark: csis_config is this configuration's"),
    ):
        found = row(result, item)
        unsettled(found, "proposed")
        assert (found["proposed_class"], found["rule"], found["evidence"]) == (
            UNRECORDED,
            5,
            evidence,
        )
        assert found in result.to_decide()
    unsettled(row(result, foreign), "none")
    # the name shows nobody made it: an approval of the unmarked one is refused
    with pytest.raises(classify.Refusal) as refused:
        rules(tmp_path, [plain], entries={"place": [place("p-0007", resource=plain["key"])]})
    assert str(refused.value) == classify.NOT_MADE.format(ref="p-0007")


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


# ------------------------------------------- what asks (the amendment; T115, T119)
#
# FR-004 as amended on 2026-12-16: "It needs the operator's decision ... only when it
# is one of these": a call of the reviewed table left unread, a state file that could
# not be read, a recorded resource its call did not find. "Every other unread thing is
# reported: the take names it and counts it by its reason ... and it asks for nothing."


def test_an_unread_line_asks_only_when_a_record_or_a_declaration_can_name_it(
    tmp_path: Path,
) -> None:
    result = rules(tmp_path, [], unread=_unread_lines())
    assert [line["asks"] for line in field(result, "unread")] == [
        True,  # aws:iam:ListRoles: a call of the table
        False,  # aws:ec2:DescribeHosts, refused in two regions: reported
        False,
        False,  # and truncated in one
        True,  # aws:s3:ListBuckets, known to bill: a call of the table
        False,  # a thing only a record names: listed, and asks for nothing
        True,  # a state file that was not read
        True,  # a recorded resource its call did not find
    ]
    assert result.counted_unread() == 4
    assert result.reported_unread() == {"access-refused": 2, "record-only": 1, "truncated": 1}


def test_a_decision_about_a_line_that_asks_for_nothing_still_reads(tmp_path: Path) -> None:
    # the decisions the operator wrote before the amendment stay valid: one that
    # covers a reported line is neither refused nor stale
    result = rules(
        tmp_path,
        [],
        unread=_unread_lines(),
        entries={
            "unread": [
                unread_resource("u-0009", reason="record-only", resource=VOLUME),
                entry(
                    "u-0010",
                    call="aws:ec2:DescribeHosts",
                    reason="truncated",
                    regions="all",
                    decision="accept",
                ),
            ]
        },
    )
    assert unread_refs(result) == [None, None, None, "u-0010", None, "u-0009", None, None]
    assert stale(result)["decisions"] == []
    assert result.counted_unread() == 4


def test_a_state_file_left_unread_as_would_bill_asks(tmp_path: Path) -> None:
    lines = [{"resource": STATE_FILE, "reason": "would-bill", "cloud_said": None, "ref": None}]
    result = rules(tmp_path, [], unread=lines)
    assert [line["asks"] for line in field(result, "unread")] == [True]


def test_the_counted_unread_form_is_retired(tmp_path: Path) -> None:
    # decision B1's line accepted every unread pair of one reason by its count;
    # nothing it covered asks any more
    for reason in ("access-refused", "truncated", "would-bill", "record-only"):
        assert_does_not_read(tmp_path, render({"unread": [unread_counted(reason=reason)]}))


def test_the_table_of_asking_calls_holds_what_records_and_declarations_can_name() -> None:
    lines = yaml.safe_load(classify.ASKING_CALLS.read_text(encoding="utf-8"))
    names = {line["call"] for line in lines if line["why"] == "names"}
    parts = {line["call"] for line in lines if line["why"] == "parts"}
    assert classify.asking_calls() == names | parts
    assert not names & parts and len(lines) == len(names) + len(parts)
    # `names`: every call a record of meta-state/, a state file's resource or a
    # declaration can name, and no other
    can_name = {
        call
        for calls in (
            *(calls for by_field in records._RECORD_NAMES.values() for calls in by_field.values()),
            *(calls for _, calls in records._TYPE_NAMES),
            *(calls for _, _, calls in records._DECLARED_NAMES),
        )
        for call in calls
    }
    assert names == can_name
    # `parts`: the parts and the leftovers of such kinds; every kind parents.yaml ties
    # to one of them is there, and so is the listing of tags
    tied = {
        str(line[side]).rsplit(":", 1)[0]
        for line in sweep.parents_table()
        for side in ("kind", "parent_kind")
    }
    assert tied - names <= parts and tied & names
    assert sweep.TAGS_CALL in parts
    # each is a call of a committed catalogue
    aws_catalogue, gcp_catalogue = cli.committed_catalogues()
    assert names | parts <= set(aws_catalogue) | set(gcp_catalogue)


def test_a_table_of_asking_calls_that_is_not_one_is_a_fault(tmp_path: Path) -> None:
    for text_ in (
        "",
        "calls: []\n",
        '- call: "aws:iam:ListRoles"\n',
        '- call: "aws:iam:ListRoles"\n  why: "because"\n',
        '- call: "aws:iam:ListRoles"\n  why: "names"\n' * 2,
    ):
        table = tmp_path / "asking-calls.yaml"
        table.write_text(text_, encoding="utf-8")
        with pytest.raises(ValueError, match=r"asking-calls\.yaml"):
            classify.asking_calls.__wrapped__(table)


# -------------------------- only what this configuration made (FR-009; T115, T123)
#
# The operator, 2026-12-16: "The existing resources that we didn't make AREN'T OURS.
# They cannot be deleted or part of any teardown unless we specifically created them
# within the execution of this software. We only control what we create."

NOT_MADE = "a decision approves for teardown what nothing shows this configuration made: {ref}"
IMAGES = "aws:ec2:DescribeImages:Images"
SNAPSHOTS = "aws:ec2:DescribeSnapshots:Snapshots"


@pytest.mark.parametrize(
    "marks",
    [{}, {"csis_config": "another-config"}, {"csis_role": "storage"}, "not readable"],
    ids=["no mark", "another configuration's mark", "old tags alone", "marks not readable"],
)
def test_an_approval_of_what_nothing_shows_this_configuration_made_is_refused(
    tmp_path: Path, marks: Any
) -> None:
    stranger = vol("vol-0ccccccccccccccc1", marks=marks)
    approval = {"place": [place("p-0007", resource=stranger["key"])]}
    assert refusal(lambda: rules(tmp_path, [stranger], entries=approval)) == (
        9,
        NOT_MADE.format(ref="p-0007"),
    )


def test_a_part_of_a_resource_that_is_not_on_the_list_is_not_shown_to_be_made(
    tmp_path: Path,
) -> None:
    owner = vol("vol-0ccccccccccccccc1")  # not this configuration's
    part = vol("vol-0ccccccccccccccc2", belongs_to=owner["key"])
    approval = {"place": [place("p-0007", resource=part["key"])]}
    assert refusal(lambda: rules(tmp_path, [owner, part], entries=approval)) == (
        9,
        NOT_MADE.format(ref="p-0007"),
    )
    # two approvals that lean on each other show nothing either
    one = vol("vol-0ccccccccccccccc3")
    other = vol("vol-0ccccccccccccccc4", belongs_to=one["key"])
    one["belongs_to"] = other["key"]
    both = {"place": [place("p-0008", resource=one["key"]), place("p-0009", resource=other["key"])]}
    code, sentence = refusal(lambda: rules(tmp_path, [one, other], entries=both))
    assert (code, sentence) == (9, NOT_MADE.format(ref="p-0008"))


def test_what_is_not_approved_is_never_refused(tmp_path: Path) -> None:
    stranger = vol("vol-0ccccccccccccccc1")
    kept = {"place": [place("p-0007", resource=stranger["key"], teardown="not approved")]}
    result = rules(tmp_path, [stranger], entries=kept)
    settled(
        row(result, stranger), UNRECORDED, "decision", f"decision: decisions.yaml p-0007 of {ON}"
    )
    others = {"place": [place("p-0007", NOT_OURS, stranger["key"])]}
    assert row(rules(tmp_path, [stranger], entries=others), stranger)["class"] == NOT_OURS


def test_an_approval_stands_on_this_configurations_mark_or_on_a_listed_parent(
    tmp_path: Path,
) -> None:
    image = resource(AWS, "us-east-2", IMAGES, "ami-0123456789abcdef0",
                     record_ref=f"{BUILD_REF} (made)")  # fmt: skip
    marked = vol("vol-0ccccccccccccccc1", marks={"csis_config": MARK_VALUE})
    snapshot = resource(AWS, "us-east-2", SNAPSHOTS, "snap-0123456789abcdef0",
                        marks={"csis_role": "image"}, belongs_to=image["key"])  # fmt: skip
    chained = vol("vol-0ccccccccccccccc3", belongs_to=snapshot["key"])
    result = rules(
        tmp_path,
        [image, marked, snapshot, chained],
        entries={
            "place": [
                place("p-0001", resource=marked["key"]),
                # named before the part it leans on: the order of the file is no rule
                place("p-0003", resource=chained["key"]),
                place("p-0002", resource=snapshot["key"]),
            ]
        },
    )
    decided = "decision: decisions.yaml {ref} of " + ON
    settled(
        row(result, marked),
        UNRECORDED,
        "decision",
        decided.format(ref="p-0001") + " ; made: mark: csis_config is this configuration's",
    )
    settled(
        row(result, snapshot),
        UNRECORDED,
        "decision",
        decided.format(ref="p-0002")
        + f" ; made: part of {image['key']}, which is on the teardown list",
    )
    settled(
        row(result, chained),
        UNRECORDED,
        "decision",
        decided.format(ref="p-0003")
        + f" ; made: part of {snapshot['key']}, which is on the teardown list",
    )
    for found in field(result, "classes"):
        assert_evidence_form(found["evidence"])


def test_what_the_bootstrap_roots_state_file_makes_is_foundation(tmp_path: Path) -> None:
    # FR-016, "the other parts its bootstrap root makes" (T122): the foundation list
    # names no inline policy and no binding, and the reset must keep them all the same
    part = role(
        "example-other", record_ref=f"state file {BOOTSTRAP_REF} aws_iam_role_policy.read (made)"
    )
    elsewhere = vol(record_ref=f"{VOLUME_REF} (made)")
    result = rules(tmp_path, [part, elsewhere])
    settled(
        row(result, part),
        FOUNDATION,
        1,
        "record: state bootstrap aws_iam_role_policy.read ; needed: the bootstrap root makes it",
    )
    settled(row(result, elsewhere), RECORDED, 2,
            "record: state aws-ebs module.storage.aws_ebs_volume.storage")  # fmt: skip


def test_to_decide_offers_an_urgent_entry_only_for_a_finding_that_asks(tmp_path: Path) -> None:
    # FR-010 as amended: a finding on a resource that is "not this configuration's"
    # is kept in urgent.json and asks for nothing (T116, T121)
    item = vol()
    result = rules(tmp_path, [item])
    finding = {
        "resource": item["key"],
        "rule": "open-to-the-world",
        "detail": "synthetic",
        "found_in": TAKE,
        "decision": None,
    }
    quiet = {**finding, "asks": False}
    text_, count = classify.to_decide(result, [dict(finding), quiet], _date(2026, 12, 12))
    assert count == 1 and len(yaml.safe_load(text_)["urgent"]) == 1
    assert not classify.awaits(result, [quiet], _date(2026, 12, 12))
    assert classify.awaits(result, [dict(finding)], _date(2026, 12, 12))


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
    # FR-004 as amended on 2026-12-16: only what asks is offered a decision
    by_resource = {
        (e.get("resource"), e.get("reason")) for e in to_decide["unread"] if "resource" in e
    }
    assert by_resource == {
        (STATE_FILE, "state-file-unread"),
        ("vol-0bbbbbbbbbbbbbbb1", "recorded-not-found"),
    }  # never the thing only a record names
    assert not [e for e in to_decide["unread"] if "all_with_reason" in e or "count" in e]
    calls = {(e["call"], e["reason"]): e["regions"] for e in to_decide["unread"] if "call" in e}
    assert calls == {
        ("aws:iam:ListRoles", "access-refused"): ["global"],
        ("aws:s3:ListBuckets", "would-bill"): ["global"],
    }  # never aws:ec2:DescribeHosts, which no record or declaration can name
    placed = {e["resource"]: e for e in to_decide.get("place") or []}
    assert _mixed()[2]["key"] in placed and _mixed()[3]["key"] in placed
    assert placed[_mixed()[2]["key"]]["class"] == UNRECORDED  # the rules' proposal

    findings = json.loads(second["findings"].read_text(encoding="utf-8"))
    assert findings["stale"] == {"decisions": ["p-0001"], "shared": []}
    # what asks for nothing is counted by its reason, in the store alone
    assert findings["reported_unread"] == {
        "access-refused": 2,
        "record-only": 1,
        "truncated": 1,
    }
    unread_rows = [r for r in rows if "unread" in r]
    assert [r["asks"] for r in unread_rows] == [True, False, False, False, True, False, True, True]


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
# FR-015; research R9 "The acceptance flow"; contracts/files.md (decision D6's
# counted line was retired by the amendment of 2026-12-16; T115, T120). What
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
    declared: Mapping[str, Any] | None = None,
) -> Any:
    decisions = read(tmp_path, render(entries or {}))
    listed = classify.read_shared(write(tmp_path, shared_file(*shared), "shared.yaml"))
    return classify.apply_rules(
        view(newer, declared=declared), decisions, listed, mark=MARK_VALUE, classified=classified
    )


SUBNET_AT = "runtime_builders[0].networking.subnets[0].subnet_id"
ROLE_NEEDED = "bootstrap.yaml sections.aws.read_role_name"
NOT_OURS_LINE = (NOT_OURS, 7, NOTHING)
LISTED_LINE = (SHARED_KEPT, 4, "the operator's list: shared.yaml s-0001")


def test_an_unchanged_resource_keeps_its_class_and_evidence(tmp_path: Path) -> None:
    # FR-015: judged again, and given the same class by the same rule, whichever it is
    needed = role(record_ref=f"{VOLUME_REF} (made)")
    recorded = vol("vol-0aaaaaaaaaaaaaaa1", record_ref=f"{VOLUME_REF} (made)")
    part = resource(AWS, "us-east-2", SNAPSHOTS, "snap-0123456789abcdef0",
                    belongs_to=recorded["key"])  # fmt: skip
    subnet = resource(AWS, "us-east-2", SUBNETS, "subnet-0123456789abcdef0")
    kept, stranger = vol("vol-0aaaaaaaaaaaaaaa2"), vol("vol-0aaaaaaaaaaaaaaa3")
    placed = vol("vol-0aaaaaaaaaaaaaaa4", marks={"csis_config": MARK_VALUE})
    items = [needed, recorded, part, subnet, kept, stranger, placed]
    given: dict[str, Any] = {
        "shared": [shared_entry("s-0001", {"id": kept["identifier"]})],
        "declared": declarations(
            [(subnet["identifier"], "cfg/runtime-builders.yml", SUBNET_AT)],
            foundation=[("example-ci-read", ROLE_NEEDED)],
        ),
    }
    entries = {"place": [place("p-0001", resource=placed["key"])]}
    first = rules(tmp_path, items, entries=entries, **given)
    assert [row(first, i)["rule"] for i in items] == [1, 2, 6, 3, 4, 7, "decision"]
    result = retake(tmp_path, items, _as_classified(first, items), entries=entries, **given)
    for item in items:
        new = {**row(first, item), "carried_from": OLDER_TAKE}
        assert row(result, item) == new, item["key"]
    assert result.to_decide() == [] and stale(result) == {"decisions": [], "shared": []}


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


def test_a_changed_resource_that_was_and_stays_not_ours_is_not_held(tmp_path: Path) -> None:
    # FR-015 as amended on 2026-12-16: "A changed resource that was and stays "not
    # this configuration's" needs no confirmation; the comparison still names it"
    _, news, frozen = _d6()
    result = retake(tmp_path, news, frozen)
    settled(row(result, news[0]), NOT_OURS, 7, NOTHING)
    settled(row(result, news[1]), NOT_OURS, 7, NOTHING)
    unsettled(row(result, news[2]), "unconfirmed")  # its class by the rules moved
    unsettled(row(result, news[3]), "unconfirmed")  # another class
    assert row(result, news[4])["carried_from"] == OLDER_TAKE
    assert sorted(field(result, "changed")) == sorted(n["key"] for n in news[:4])


def test_a_confirm_of_one_that_stays_not_ours_is_used_and_not_stale(tmp_path: Path) -> None:
    _, news, frozen = _d6()
    result = retake(tmp_path, news, frozen,
                    entries={"confirm": [confirm("c-0001", resource=news[0]["key"])]})  # fmt: skip
    settled(row(result, news[0]), NOT_OURS, 7, NOTHING)
    assert stale(result)["decisions"] == []


def test_the_counted_confirm_form_is_retired(tmp_path: Path) -> None:
    assert_does_not_read(tmp_path, render({"confirm": [confirm_counted()]}))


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
    # changed"; the two that were and stay "not this configuration's" are not asked
    _, news, frozen = _d6()
    result = retake(tmp_path, news, frozen)
    text, count = classify.to_decide(result, [], _date(2026, 12, 12))
    loaded = yaml.safe_load(text)
    assert [e["resource"] for e in loaded["confirm"]] == [n["key"] for n in news[2:4]]
    assert {e["take"] for e in loaded["confirm"]} == {TAKE}
    assert "# changed: name" in text
    assert not [e for e in loaded["confirm"] if "all_of_class" in e or "count" in e]
    assert count == 2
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


# ------------- a carried class is kept only while it stands (T138, T142, T144)
#
# FR-009: "the resource is a part of one that is on the list"; nothing else "is ever on
# the list, whatever a decision says". FR-015's "an unchanged resource keeps its class
# and evidence" gives way to it: the evidence must still be true.

KEEPS = "a decision approves for teardown what this configuration keeps: {ref}"
MADE_BY_MARK = "made: mark: csis_config is this configuration's"


def _listed(result: Any) -> list[str]:
    return sorted(r["resource"] for r in field(result, "classes") if classify._on_the_list(r))


def _machine(**fields: Any) -> dict[str, Any]:
    fields.setdefault("marks", {"csis_config": MARK_VALUE})
    return resource(AWS, "us-east-2", INSTANCES, "i-0123456789abcdef0", **fields)


def _as_classified(result: Any, items: Sequence[Mapping[str, Any]]) -> Any:
    """What ``accept`` freezes of a run of the rules."""
    return classify.Classified(
        take=OLDER_TAKE,
        classes=[dict(r) for r in field(result, "classes")],
        resources=[dict(i) for i in items],
    )


def _approved_machine(tmp_path: Path) -> tuple[dict[str, Any], dict[str, Any], Any]:
    """A marked machine the operator approved, and its volume, which follows it."""
    machine = _machine()
    disk = vol("vol-0aaaaaaaaaaaaaaa1", belongs_to=machine["key"])
    first = rules(
        tmp_path, [machine, disk], entries={"place": [place("p-0001", resource=machine["key"])]}
    )
    assert _listed(first) == sorted([machine["key"], disk["key"]])
    return machine, disk, _as_classified(first, [machine, disk])


@pytest.mark.parametrize(
    "withdrawn",
    [
        place("p-0001", teardown="not approved", resource="{machine}"),
        place("p-0001", SHARED_KEPT, "{machine}"),
        place("p-0001", NOT_OURS, "{machine}"),
    ],
    ids=["not approved", "shared, kept", "not this configuration's"],
)
def test_a_part_leaves_the_list_when_its_parents_approval_is_withdrawn(
    tmp_path: Path, withdrawn: Entry
) -> None:
    machine, disk, frozen = _approved_machine(tmp_path)
    entry_ = {**withdrawn, "resource": machine["key"]}
    result = retake(tmp_path, [machine, disk], frozen, entries={"place": [entry_]})
    assert _listed(result) == []
    cls = str(withdrawn["class"])
    settled(row(result, disk), cls, 6, f"part of {machine['key']}, which is {cls}")


def test_a_part_waits_for_its_parent_when_the_parents_record_is_gone(tmp_path: Path) -> None:
    machine = _machine(marks={}, record_ref="meta-state/instance-state.yaml instances.example-node"
                       ".current.instance_id (made)")  # fmt: skip
    disk = vol("vol-0aaaaaaaaaaaaaaa1", belongs_to=machine["key"])
    frozen = _as_classified(rules(tmp_path, [machine, disk]), [machine, disk])
    gone = {**machine, "record_ref": None}
    result = retake(tmp_path, [gone, disk], frozen)
    unsettled(row(result, gone), "unconfirmed")
    unsettled(row(result, disk))
    confirmed = retake(tmp_path, [gone, disk], frozen,
                       entries={"confirm": [confirm("c-0001", resource=gone["key"])]})  # fmt: skip
    assert _listed(confirmed) == []
    assert row(confirmed, disk)["class"] == NOT_OURS


def test_a_part_whose_parent_stands_is_carried_as_before(tmp_path: Path) -> None:
    machine, disk, frozen = _approved_machine(tmp_path)
    entries = {"place": [place("p-0001", resource=machine["key"])]}
    result = retake(tmp_path, [machine, disk], frozen, entries=entries)
    found = row(result, disk)
    settled(found, UNRECORDED, 6, f"part of {machine['key']}, which is {UNRECORDED}")
    assert (found["teardown"], found["carried_from"]) == ("approved", OLDER_TAKE)


def test_a_carried_approval_stands_only_while_something_shows_it_was_made(tmp_path: Path) -> None:
    # the snapshot was approved as a part of the machine; its entry is gone since, and
    # the machine is kept: what showed the snapshot was made no longer does
    machine = _machine()
    snapshot = resource(AWS, "us-east-2", SNAPSHOTS, "snap-0123456789abcdef0",
                        marks={"csis_role": "image"}, belongs_to=machine["key"])  # fmt: skip
    both = [place("p-0001", resource=machine["key"]), place("p-0002", resource=snapshot["key"])]
    items = [machine, snapshot]
    frozen = _as_classified(rules(tmp_path, items, entries={"place": both}), items)
    kept = {"place": [place("p-0001", SHARED_KEPT, machine["key"])]}
    result = retake(tmp_path, items, frozen, entries=kept)
    assert _listed(result) == []
    unsettled(row(result, snapshot))  # its own old tags ask again
    # with the machine's approval standing, deleting the snapshot's entry withdraws the
    # snapshot's own approval (T149), and its old tags ask
    still = retake(tmp_path, items, frozen, entries={"place": both[:1]})
    unsettled(row(still, snapshot))
    assert _listed(still) == [machine["key"]]


def test_a_recorded_resource_the_foundation_now_needs_leaves_the_list(tmp_path: Path) -> None:
    made = role(record_ref=f"{VOLUME_REF} (made)")
    frozen = _as_classified(rules(tmp_path, [made]), [made])
    needed = declarations(foundation=[("example-ci-read", "bootstrap.yaml sections.aws"
                                       ".read_role_name")])  # fmt: skip
    result = classify.apply_rules(
        view([made], declared=needed),
        read(tmp_path, render({})),
        classify.empty_shared(),
        mark=MARK_VALUE,
        classified=frozen,
    )
    assert row(result, made)["class"] == FOUNDATION


def test_a_shared_entry_written_after_the_acceptance_takes_effect(tmp_path: Path) -> None:
    # contracts/files.md: "An entry that matches a resource a record names is a
    # conflict: the resource is unclassified until a `place` decision settles it"
    recorded = vol("vol-0aaaaaaaaaaaaaaa1", record_ref=f"{VOLUME_REF} (made)")
    stranger = vol("vol-0aaaaaaaaaaaaaaa2")
    items = [recorded, stranger]
    frozen = _as_classified(rules(tmp_path, items), items)
    entries = [
        shared_entry("s-0001", {"id": "vol-0aaaaaaaaaaaaaaa1"}),
        shared_entry("s-0002", {"id": "vol-0aaaaaaaaaaaaaaa2"}),
    ]
    result = retake(tmp_path, items, frozen, shared=entries)
    unsettled(row(result, recorded))
    assert _listed(result) == []
    settled(row(result, stranger), SHARED_KEPT, 4, "the operator's list: shared.yaml s-0002")
    settles = {"place": [place("p-0001", SHARED_KEPT, recorded["key"])]}
    placed = retake(tmp_path, items, frozen, shared=entries, entries=settles)
    assert row(placed, recorded)["class"] == SHARED_KEPT


def test_a_class_a_shared_entry_gave_is_still_carried(tmp_path: Path) -> None:
    item = vol("vol-0aaaaaaaaaaaaaaa1")
    result = retake(tmp_path, [item], _frozen([item], [LISTED_LINE]),
                    shared=[shared_entry("s-0001", {"id": item["identifier"]})])  # fmt: skip
    found = row(result, item)
    settled(found, SHARED_KEPT, 4, "the operator's list: shared.yaml s-0001")
    assert found["carried_from"] == OLDER_TAKE


@pytest.mark.parametrize("case", ["foundation", "the bootstrap root's", "declared and marked"])
def test_an_approval_of_what_this_configuration_keeps_is_refused(tmp_path: Path, case: str) -> None:
    # FR-009: foundation and "shared, kept" "are never on it"; the operator's answer of
    # 2026-12-17 (T144): whatever rule 1 or rule 3 settles cannot be approved
    declared = declarations()
    if case == "foundation":
        item = role(record_ref=f"{VOLUME_REF} (made)")
        declared = declarations(foundation=[("example-ci-read", "bootstrap.yaml sections.aws"
                                             ".read_role_name")])  # fmt: skip
    elif case == "the bootstrap root's":
        item = role("example-other", record_ref=f"{ROLE_REF} (made)")
    else:
        item = resource(AWS, "us-east-2", SUBNETS, "subnet-0123456789abcdef0",
                        marks={"csis_config": MARK_VALUE})  # fmt: skip
        at = "runtime_builders[0].networking.subnets[0].subnet_id"
        declared = declarations([("subnet-0123456789abcdef0", "cfg/runtime-builders.yml", at)])
    approval = {"place": [place("p-0007", resource=item["key"])]}
    assert refusal(lambda: rules(tmp_path, [item], entries=approval, declared=declared)) == (
        9,
        KEEPS.format(ref="p-0007"),
    )
    # placed off the list, it is the operator's to say
    other = {"place": [place("p-0007", SHARED_KEPT, item["key"])]}
    result = rules(tmp_path, [item], entries=other, declared=declared)
    assert row(result, item)["class"] == SHARED_KEPT


def test_a_part_of_two_approvals_that_differ_is_not_placed(tmp_path: Path) -> None:
    # T141: one parent approved for teardown and another not: the part has no one fate
    one = _machine()
    two = resource(AWS, "us-east-2", INSTANCES, "i-0123456789abcdef1",
                   marks={"csis_config": MARK_VALUE})  # fmt: skip
    disk = vol("vol-0aaaaaaaaaaaaaaa1")
    disk["belongs_to"] = [one["key"], two["key"]]
    entries = [place("p-0001", resource=one["key"]),
               place("p-0002", resource=two["key"], teardown="not approved")]  # fmt: skip
    unsettled(row(rules(tmp_path, [one, two, disk], entries={"place": entries}), disk))
    # nor is an approval of it shown to be of something this configuration made
    asked = [*entries, place("p-0003", resource=disk["key"])]
    assert refusal(lambda: rules(tmp_path, [one, two, disk], entries={"place": asked})) == (
        9,
        NOT_MADE.format(ref="p-0003"),
    )


# ------------- what the converge run of 2026-12-17 found (T149 to T155)

PART_STAYS = "a decision approves for teardown a part of what stays: {ref}"
GROUPS = "aws:ec2:DescribeSecurityGroups:SecurityGroups"


def test_deleting_an_approval_withdraws_it(tmp_path: Path) -> None:
    # T149: "the ... resources the operator approves, and nothing else" (FR-009): with
    # no entry behind it, the resource is judged again, and its volume waits with it
    machine, disk, frozen = _approved_machine(tmp_path)
    result = retake(tmp_path, [machine, disk], frozen)
    unsettled(row(result, machine), "proposed")
    unsettled(row(result, disk))
    assert _listed(result) == []
    assert [r["resource"] for r in result.to_decide()] == [machine["key"]]


def test_an_approval_pointed_at_another_resource_leaves_the_first(tmp_path: Path) -> None:
    # T149: a slip of the key, mended: the machine first named is judged again
    machine, disk, _ = _approved_machine(tmp_path)
    meant = resource(AWS, "us-east-2", INSTANCES, "i-0123456789abcdef1",
                     marks={"csis_config": MARK_VALUE})  # fmt: skip
    items = [machine, disk, meant]
    slip = [place("p-0001", resource=machine["key"]),
            place("p-0002", resource=meant["key"], teardown="not approved")]  # fmt: skip
    frozen = _as_classified(rules(tmp_path, items, entries={"place": slip}), items)
    mended = {"place": [place("p-0001", resource=meant["key"])]}
    result = retake(tmp_path, items, frozen, entries=mended)
    assert _listed(result) == [meant["key"]]
    unsettled(row(result, machine), "proposed")


def test_a_placement_off_the_list_is_still_carried_without_its_entry(tmp_path: Path) -> None:
    # T149 is about the list alone: what the operator placed off it asks nothing again
    machine = _machine()
    for entry_ in (place("p-0001", resource=machine["key"], teardown="not approved"),
                   place("p-0001", NOT_OURS, machine["key"])):  # fmt: skip
        frozen = _as_classified(
            rules(tmp_path, [machine], entries={"place": [entry_]}), [machine]
        )  # fmt: skip
        found = row(retake(tmp_path, [machine], frozen), machine)
        assert (found["class"], found["carried_from"]) == (entry_["class"], OLDER_TAKE)


@pytest.mark.parametrize("form", ["by id", "by kind and name"])
@pytest.mark.parametrize("recorded", [False, True], ids=["marked", "recorded"])
def test_an_approval_of_what_the_shared_list_names_is_refused(
    tmp_path: Path, form: str, recorded: bool
) -> None:
    # T150: "shared, kept" is never on the list, "whatever a decision says" (FR-009)
    record = {"record_ref": f"{VOLUME_REF} (made)"} if recorded else {}
    item = vol(name="example-shared", marks={"csis_config": MARK_VALUE}, **record)
    match = (
        {"id": item["identifier"]}
        if form == "by id"
        else {"kind": VOLUMES, "name": "example-shared"}
    )
    listed = [shared_entry("s-0001", match)]
    approval = {"place": [place("p-0007", resource=item["key"])]}
    refused = (9, KEEPS.format(ref="p-0007"))
    # the entry first, then the approval
    assert refusal(lambda: rules(tmp_path, [item], entries=approval, shared=listed)) == refused
    # the approval first, accepted, then the entry
    frozen = _as_classified(rules(tmp_path, [item], entries=approval), [item])
    assert _listed(_as_result(frozen)) == [item["key"]]
    assert (
        refusal(lambda: retake(tmp_path, [item], frozen, entries=approval, shared=listed))
        == refused
    )
    # any other placement is still the operator's to write (a conflict is settled so)
    other = {"place": [place("p-0007", resource=item["key"], teardown="not approved")]}
    assert _listed(rules(tmp_path, [item], entries=other, shared=listed)) == []


def _as_result(classified: Any) -> Any:
    return {"classes": classified.classes}


def _two_parents(**fields: Any) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """An image of ours, recorded; somebody else's; and a snapshot behind both."""
    ours = resource(AWS, "us-east-2", IMAGES, "ami-0123456789abcdef0",
                    record_ref=f"{BUILD_REF} (made)")  # fmt: skip
    theirs = resource(AWS, "us-east-2", IMAGES, "ami-0123456789abcdef1")
    snapshot = resource(AWS, "us-east-2", SNAPSHOTS, "snap-0123456789abcdef0", **fields)
    snapshot["belongs_to"] = sorted([ours["key"], theirs["key"]])
    return ours, theirs, snapshot


def test_a_marked_part_of_something_that_stays_cannot_be_approved(tmp_path: Path) -> None:
    # T151: "A part of several resources is on it only when every one of them is"
    ours, theirs, snapshot = _two_parents(marks={"csis_config": MARK_VALUE})
    items = [ours, theirs, snapshot]
    approval = {"place": [place("p-0007", resource=snapshot["key"])]}
    assert refusal(lambda: rules(tmp_path, items, entries=approval)) == (
        9,
        PART_STAYS.format(ref="p-0007"),
    )
    # with both images on the list, it stands on its own mark
    theirs["record_ref"] = f"{BUILD_REF} (made)"
    result = rules(tmp_path, items, entries=approval)
    assert _listed(result) == sorted(r["key"] for r in items)
    assert row(result, snapshot)["evidence"].endswith(MADE_BY_MARK)


def test_a_recorded_part_of_something_that_stays_is_the_operators(tmp_path: Path) -> None:
    # T151: the record says it was made; removing it would take a part from the other
    record = "meta-state/storage.yaml storages.example (made)"
    ours, theirs, snapshot = _two_parents(record_ref=record)
    items = [ours, theirs, snapshot]
    result = rules(tmp_path, items)
    found = row(result, snapshot)
    unsettled(found)
    assert found["evidence"] == (
        f"record: meta-state/storage.yaml storages.example ; part of {theirs['key']},"
        f" which is {NOT_OURS}"
    )
    assert_evidence_form(found["evidence"])
    assert found in result.to_decide()
    assert _listed(result) == [ours["key"]]
    # off the list, it is the operator's to place
    kept = {"place": [place("p-0001", resource=snapshot["key"], teardown="not approved")]}
    assert _listed(rules(tmp_path, items, entries=kept)) == [ours["key"]]
    # every one of them on the list: it is recorded, and on it
    theirs["record_ref"] = f"{BUILD_REF} (made)"
    frozen = _as_classified(rules(tmp_path, items), items)
    assert _listed(_as_result(frozen)) == sorted(r["key"] for r in items)
    # and a carried class does not outlive that: the operator keeps the second image
    kept = {"place": [place("p-0002", SHARED_KEPT, theirs["key"])]}
    again = retake(tmp_path, items, frozen, entries=kept)
    assert _listed(again) == [ours["key"]]
    assert row(again, snapshot) in again.to_decide()


def test_a_recorded_part_waits_for_a_parent_that_waits(tmp_path: Path) -> None:
    # T151: the second image asks by itself; the part asks nothing of its own meanwhile
    ours, theirs, snapshot = _two_parents(record_ref="meta-state/storage.yaml storages.x (made)")
    theirs["marks"] = {"csis_config": MARK_VALUE}
    result = rules(tmp_path, [ours, theirs, snapshot])
    unsettled(row(result, snapshot))
    assert [r["resource"] for r in result.to_decide()] == [theirs["key"]]


def test_a_part_of_a_parent_the_take_did_not_see_waits(tmp_path: Path) -> None:
    # T151: named, and not seen: nothing says the other one may lose its part
    machine = _machine(marks={}, record_ref="meta-state/instance-state.yaml instances.example-node"
                       ".current.instance_id (made)")  # fmt: skip
    unseen = f"{AWS}/us-east-2/{INSTANCES}/i-0123456789abcdef9"
    disk = vol("vol-0aaaaaaaaaaaaaaa1")
    disk["belongs_to"] = sorted([machine["key"], unseen])
    result = rules(tmp_path, [machine, disk])
    found = row(result, disk)
    unsettled(found)
    assert found["evidence"] == (
        f"part of {machine['key']}, which is {RECORDED}"
        f" ; part of {unseen}, which the take did not see"
    )
    assert_evidence_form(found["evidence"])
    assert found in result.to_decide()
    # with a mark of its own, its approval waits the same way, and says whose entry it is
    disk["marks"] = {"csis_config": MARK_VALUE}
    approval = {"place": [place("p-0007", resource=disk["key"])]}
    result = rules(tmp_path, [machine, disk], entries=approval)
    unsettled(row(result, disk))
    assert row(result, disk)["evidence"] == (
        f"decision: decisions.yaml p-0007 of {ON} ; part of {unseen}, which the take did not see"
    )
    text, count = classify.to_decide(result, [], _date(2026, 12, 12))
    assert count == 1 and "# your own entry about it waits: change that one" in text


def test_a_part_of_what_is_not_ours_asks_nothing_for_an_unseen_parent(tmp_path: Path) -> None:
    # T151: off the list either way, so there is nothing to ask the operator
    stranger = _machine(marks={})
    disk = vol("vol-0aaaaaaaaaaaaaaa1")
    disk["belongs_to"] = [stranger["key"], f"{AWS}/us-east-2/{INSTANCES}/i-0123456789abcdef9"]
    result = rules(tmp_path, [stranger, disk])
    assert row(result, disk)["class"] == NOT_OURS
    assert result.to_decide() == []


def _group() -> dict[str, Any]:
    arn = f"arn:aws:ec2:us-east-2:{ACCOUNT_ID}:security-group/sg-0123456789abcdef0"
    return resource(AWS, "us-east-2", GROUPS, arn, name="example-shared",
                    record_ref=f"{VOLUME_REF} (made)")  # fmt: skip


def _instance() -> dict[str, Any]:
    return _machine(marks={}, record_ref="meta-state/instance-state.yaml instances.example-node"
                    ".current.instance_id (made)")  # fmt: skip


def test_an_approved_part_waits_while_a_parent_of_it_asks(tmp_path: Path) -> None:
    # the review of T151: a refusal would keep to-decide.yaml from being written, and
    # with it the one question there is: whose the second image is
    ours, theirs, snapshot = _two_parents(marks={"csis_config": MARK_VALUE})
    theirs["marks"] = {"csis_config": MARK_VALUE}
    approval = {"place": [place("p-0007", resource=snapshot["key"])]}
    result = rules(tmp_path, [ours, theirs, snapshot], entries=approval)
    unsettled(row(result, snapshot))
    assert_evidence_form(row(result, snapshot)["evidence"])
    assert [r["resource"] for r in result.to_decide()] == [theirs["key"]]
    assert _listed(result) == [ours["key"]]
    # answered one way it stands, the other way it is refused
    both = {"place": [*approval["place"], place("p-0008", resource=theirs["key"])]}
    assert snapshot["key"] in _listed(rules(tmp_path, [ours, theirs, snapshot], entries=both))
    kept = {"place": [*approval["place"], place("p-0008", NOT_OURS, theirs["key"])]}
    assert refusal(lambda: rules(tmp_path, [ours, theirs, snapshot], entries=kept)) == (
        9,
        PART_STAYS.format(ref="p-0007"),
    )


def test_a_part_that_leans_on_a_withdrawn_approval_waits_with_it(tmp_path: Path) -> None:
    # the same with one parent (T149): the machine's approval is deleted, and its
    # snapshot's, which stands on nothing else, must not hide that the machine asks
    machine = _machine()
    snapshot = resource(AWS, "us-east-2", SNAPSHOTS, "snap-0123456789abcdef0",
                        marks={"csis_role": "image"}, belongs_to=machine["key"])  # fmt: skip
    both = [place("p-0001", resource=machine["key"]), place("p-0002", resource=snapshot["key"])]
    items = [machine, snapshot]
    frozen = _as_classified(rules(tmp_path, items, entries={"place": both}), items)
    result = retake(tmp_path, items, frozen, entries={"place": both[1:]})
    assert [r["resource"] for r in result.to_decide()] == [machine["key"]]
    unsettled(row(result, snapshot))
    assert _listed(result) == []


def test_a_part_whose_every_parent_is_gone_from_sight_asks(tmp_path: Path) -> None:
    # the review of T151: a volume of two machines, both listed; the next take sees
    # neither. It must not turn into somebody else's without a word
    one, two = _machine(), resource(AWS, "us-east-2", INSTANCES, "i-0123456789abcdef1",
                                    marks={"csis_config": MARK_VALUE})  # fmt: skip
    disk = vol("vol-0aaaaaaaaaaaaaaa1")
    disk["belongs_to"] = sorted([one["key"], two["key"]])
    entries = {"place": [place("p-0001", resource=one["key"]),
                         place("p-0002", resource=two["key"])]}  # fmt: skip
    items = [one, two, disk]
    frozen = _as_classified(rules(tmp_path, items, entries=entries), items)
    assert disk["key"] in _listed(_as_result(frozen))
    result = retake(tmp_path, [disk], frozen)
    unsettled(row(result, disk), "unconfirmed")
    assert row(result, disk)["proposed_class"] == NOT_OURS
    text, _ = classify.to_decide(result, [], _date(2026, 12, 12))
    assert "# changed: nothing it is a part of was seen" in text
    confirmed = retake(tmp_path, [disk], frozen,
                       entries={"confirm": [confirm("c-0001", resource=disk["key"])]})  # fmt: skip
    assert row(confirmed, disk)["class"] == NOT_OURS
    assert stale(confirmed)["decisions"] == []
    # accepted so, and the machines are seen again: it does not come back onto the list
    # without a word either
    without = _as_classified(confirmed, [disk])
    back = retake(tmp_path, items, without, entries=entries)
    assert _listed(back) == sorted([one["key"], two["key"]])
    unsettled(row(back, disk), "unconfirmed")
    assert (
        "# changed: what it is a part of was seen again"
        in (classify.to_decide(back, [], _date(2026, 12, 12))[0])
    )
    said = {**entries, "confirm": [confirm("c-0002", resource=disk["key"])]}
    assert disk["key"] in _listed(retake(tmp_path, items, without, entries=said))


def test_a_listed_part_the_configuration_now_declares_leaves_the_list(tmp_path: Path) -> None:
    # a part follows its parent only while nothing names the part itself (FR-009, T144)
    machine = _instance()
    part = resource(AWS, "us-east-2", SUBNETS, "subnet-0123456789abcdef0",
                    belongs_to=machine["key"])  # fmt: skip
    items = [machine, part]
    frozen = _as_classified(rules(tmp_path, items), items)
    assert part["key"] in _listed(_as_result(frozen))
    at = "runtime_builders[0].networking.subnets[0].subnet_id"
    result = classify.apply_rules(
        view(items, declared=declarations(
            [("subnet-0123456789abcdef0", "cfg/runtime-builders.yml", at)]
        )),
        read(tmp_path, render({})),
        classify.empty_shared(),
        mark=MARK_VALUE,
        classified=frozen,
    )  # fmt: skip
    assert row(result, part)["class"] == SHARED_KEPT
    assert _listed(result) == [machine["key"]]


@pytest.mark.parametrize(
    ("item", "written"),
    [
        (_group(), "sg-0123456789abcdef0"),
        (_group(), f"arn:aws:ec2:us-east-2:{ACCOUNT_ID}:security-group/sg-0123456789abcdef0"),
        (_instance(), "i-0123456789abcdef0"),
        (_instance(), f"arn:aws:ec2:us-east-2:{ACCOUNT_ID}:instance/i-0123456789abcdef0"),
    ],
    ids=["a group's id", "a group's ARN", "an instance's id", "an instance's ARN"],
)
def test_the_shared_list_names_a_resource_by_its_id_or_its_arn(
    tmp_path: Path, item: dict[str, Any], written: str
) -> None:
    # T153: contracts/files.md, `id: "<identifier or ARN>"`
    result = rules(tmp_path, [item], shared=[shared_entry("s-0001", {"id": written})])
    unsettled(row(result, item))  # a record and the operator's list: a conflict
    assert "shared.yaml s-0001" in row(result, item)["evidence"]
    assert stale(result)["shared"] == []


def test_an_approved_resource_that_changed_waits_for_its_confirm(tmp_path: Path) -> None:
    # T155: "A changed one takes the class the rules now give it, and only when the
    # operator confirms it" (FR-015), an approval being no exception
    machine, disk, frozen = _approved_machine(tmp_path)
    approval = {"place": [place("p-0001", resource=machine["key"])]}
    for changed in ({"name": "renamed"}, {"marks": {**machine["marks"], "Owner": "another"}},
                    {"creator": "another"}):  # fmt: skip
        new = {**machine, **changed}
        result = retake(tmp_path, [new, disk], frozen, entries=approval)
        found = row(result, new)
        unsettled(found, "unconfirmed")
        assert found["proposed_class"] == UNRECORDED
        assert MADE_BY_MARK in found["evidence"]
        unsettled(row(result, disk))  # its volume waits with it
        assert _listed(result) == []
        text, count = classify.to_decide(result, [], _date(2026, 12, 12))
        loaded = yaml.safe_load(text)
        assert count == 1 and [e["resource"] for e in loaded["confirm"]] == [new["key"]]
        assert "# your entry says: this configuration's, unrecorded, teardown approved" in text
        both = {**approval, "confirm": [confirm("c-0001", resource=new["key"])]}
        confirmed = retake(tmp_path, [new, disk], frozen, entries=both)
        assert _listed(confirmed) == sorted([new["key"], disk["key"]])
        assert stale(confirmed)["decisions"] == []


def test_an_approved_part_that_changed_parent_waits_for_its_confirm(tmp_path: Path) -> None:
    # T155: a volume approved on its own mark, moved from one machine to another
    one, two = _machine(), resource(AWS, "us-east-2", INSTANCES, "i-0123456789abcdef1")
    disk = vol(marks={"csis_config": MARK_VALUE}, belongs_to=one["key"])
    entries = {"place": [place("p-0001", resource=one["key"]),
                         place("p-0002", resource=disk["key"])]}  # fmt: skip
    items = [one, two, disk]
    frozen = _as_classified(rules(tmp_path, items, entries=entries), items)
    moved = {**disk, "belongs_to": two["key"]}
    result = retake(tmp_path, [one, two, moved], frozen, entries=entries)
    unsettled(row(result, moved), "unconfirmed")
    assert _listed(result) == [one["key"]]


def test_a_changed_resource_placed_off_the_list_needs_no_confirm(tmp_path: Path) -> None:
    # T155: only what would stand on the list waits; a confirm of any other is stale
    machine = _machine()
    entries: dict[str, Any] = {
        "place": [place("p-0001", resource=machine["key"], teardown="not approved")]
    }
    frozen = _as_classified(rules(tmp_path, [machine], entries=entries), [machine])
    new = {**machine, "name": "renamed"}
    entries["confirm"] = [confirm("c-0001", resource=new["key"])]
    result = retake(tmp_path, [new], frozen, entries=entries)
    assert row(result, new)["class"] == UNRECORDED
    assert stale(result)["decisions"] == ["c-0001"]


def test_a_changed_approval_nothing_supports_is_refused_before_it_asks(tmp_path: Path) -> None:
    # T155: the refusal comes first: the machine lost the mark that showed it was made
    machine, disk, frozen = _approved_machine(tmp_path)
    approval = {"place": [place("p-0001", resource=machine["key"])]}
    bare = {**machine, "marks": {"Owner": "another"}}
    assert refusal(lambda: retake(tmp_path, [bare, disk], frozen, entries=approval)) == (
        9,
        NOT_MADE.format(ref="p-0001"),
    )


def test_an_approved_part_of_a_recorded_parent_that_changed_is_not_refused(
    tmp_path: Path,
) -> None:
    # T155: the parent waits for its confirm, and to-decide.yaml must be written to
    # offer it; a refusal of the part would hide the one question there is
    machine = _instance()
    snapshot = resource(AWS, "us-east-2", SNAPSHOTS, "snap-0123456789abcdef0",
                        marks={"csis_role": "image"}, belongs_to=machine["key"])  # fmt: skip
    items = [machine, snapshot]
    approval = {"place": [place("p-0001", resource=snapshot["key"])]}
    frozen = _as_classified(rules(tmp_path, items, entries=approval), items)
    new = {**machine, "name": "renamed"}
    result = retake(tmp_path, [new, snapshot], frozen, entries=approval)
    unsettled(row(result, new), "unconfirmed")
    assert [r["resource"] for r in result.to_decide()] == [new["key"]]


def test_what_was_not_ours_is_judged_again(tmp_path: Path) -> None:
    # T154: nothing named it when it was accepted; a declaration, or a name a record
    # gives, does now
    group = resource(AWS, "us-east-2", SUBNETS, "subnet-0123456789abcdef0")
    named = vol("vol-0aaaaaaaaaaaaaaa1", name="example-data")
    stranger = vol("vol-0aaaaaaaaaaaaaaa2")
    items = [group, named, stranger]
    frozen = _as_classified(rules(tmp_path, items), items)
    assert {r["class"] for r in frozen.classes} == {NOT_OURS}
    at = "runtime_builders[0].networking.subnets[0].subnet_id"
    result = classify.apply_rules(
        view(items, declared=declarations(
            [("subnet-0123456789abcdef0", "cfg/runtime-builders.yml", at)],
            names=[("example-data", "recorded storage")],
        )),
        read(tmp_path, render({})),
        classify.empty_shared(),
        mark=MARK_VALUE,
        classified=frozen,
    )  # fmt: skip
    settled(row(result, group), SHARED_KEPT, 3,
            f"the configuration: cfg/runtime-builders.yml {at}")  # fmt: skip
    unsettled(row(result, named), "proposed")
    # what nothing names comes out the same, and is carried
    found = row(result, stranger)
    assert (found["class"], found["rule"], found["carried_from"]) == (NOT_OURS, 7, OLDER_TAKE)


def test_what_the_operator_placed_as_anothers_and_cfg_now_declares_is_shared(
    tmp_path: Path,
) -> None:
    # the review of T154: the entry that placed it is gone since, and cfg/ names it now
    group = resource(AWS, "us-east-2", SUBNETS, "subnet-0123456789abcdef0")
    entries = {"place": [place("p-0001", NOT_OURS, group["key"])]}
    frozen = _as_classified(rules(tmp_path, [group], entries=entries), [group])
    at = "runtime_builders[0].networking.subnets[0].subnet_id"
    declared = declarations([("subnet-0123456789abcdef0", "cfg/runtime-builders.yml", at)])
    for given, cls in (({}, SHARED_KEPT), (entries, NOT_OURS)):
        result = classify.apply_rules(
            view([group], declared=declared),
            read(tmp_path, render(given)),
            classify.empty_shared(),
            mark=MARK_VALUE,
            classified=frozen,
        )
        assert row(result, group)["class"] == cls  # an entry that stands comes first


# ------------- every unchanged resource is judged again (T160)
#
# Data model "Classified inventory": "as a first take would judge it", but for three
# things: what the operator placed off the list stays there; what would newly reach it
# waits for a `confirm`, but for a part that follows its parents; and a part none of
# whose parents is seen is held.

KEPT_OFF = "# changed: what kept it off the list is gone: "
INSTEAD = "# confirmed, it is on the list of what the reset would delete; to keep it off"


def test_a_shared_entry_that_is_removed_places_nothing_any_more(tmp_path: Path) -> None:
    # A3: each was "shared, kept" on the word of a line that is gone
    marked = vol("vol-0aaaaaaaaaaaaaaa1", marks={"csis_config": MARK_VALUE})
    named = vol("vol-0aaaaaaaaaaaaaaa2", name="example-data")
    stranger = vol("vol-0aaaaaaaaaaaaaaa3")
    items = [marked, named, stranger]
    entries = [shared_entry(f"s-{n:04d}", {"id": i["identifier"]}) for n, i in enumerate(items)]
    names = declarations(names=[("example-data", "recorded storage")])
    frozen = _as_classified(rules(tmp_path, items, shared=entries, declared=names), items)
    assert {r["class"] for r in frozen.classes} == {SHARED_KEPT}
    result = retake(tmp_path, items, frozen, declared=names)
    unsettled(row(result, marked), "proposed")
    unsettled(row(result, named), "proposed")
    settled(row(result, stranger), NOT_OURS, 7, NOTHING)
    assert row(result, stranger)["carried_from"] is None  # it has another class now
    assert [r["resource"] for r in result.to_decide()] == [marked["key"], named["key"]]
    # the entry written again gives the class again, and nothing asks
    again = retake(tmp_path, items, frozen, declared=names, shared=entries)
    assert again.to_decide() == [] and {r["class"] for r in again.classes} == {SHARED_KEPT}


def test_a_declaration_that_left_cfg_places_nothing_any_more(tmp_path: Path) -> None:
    subnet = resource(AWS, "us-east-2", SUBNETS, "subnet-0123456789abcdef0")
    provider = role("example-ci-read")
    items = [subnet, provider]
    declared = declarations([(subnet["identifier"], "cfg/runtime-builders.yml", SUBNET_AT)],
                            foundation=[("example-ci-read", ROLE_NEEDED)])  # fmt: skip
    frozen = _as_classified(rules(tmp_path, items, declared=declared), items)
    assert [(r["class"], r["rule"]) for r in frozen.classes] == [(SHARED_KEPT, 3)] * 2
    result = retake(tmp_path, items, frozen)
    for item in items:
        settled(row(result, item), NOT_OURS, 7, f"{NOTHING}; a kind this system never makes")
    assert result.to_decide() == []


def test_a_part_of_anothers_thing_that_a_record_comes_to_name_is_proposed(tmp_path: Path) -> None:
    # A6: rule 5 comes before rule 6, in a re-take as in a first take
    stranger = _machine(marks={})
    disk = vol("vol-0aaaaaaaaaaaaaaa1", name="example-data", belongs_to=stranger["key"])
    items = [stranger, disk]
    frozen = _as_classified(rules(tmp_path, items), items)
    assert row(_as_result(frozen), disk)["rule"] == 6
    named = declarations(names=[("example-data", "recorded storage")])
    result = retake(tmp_path, items, frozen, declared=named)
    unsettled(row(result, disk), "proposed")
    assert row(result, disk)["proposed_class"] == UNRECORDED


def _needed_no_more(tmp_path: Path) -> tuple[list[dict[str, Any]], Any]:
    """A role another root records, that bootstrap.yaml named at the acceptance; its
    instance profile; and a role nothing names."""
    needed = role(record_ref=f"{VOLUME_REF} (made)")
    profile = resource(AWS, "global", "aws:iam:ListInstanceProfiles:InstanceProfiles",
                       f"arn:aws:iam::{ACCOUNT_ID}:instance-profile/example-ci-read",
                       belongs_to=needed["key"])  # fmt: skip
    items = [needed, profile, role("example-other")]
    declared = declarations(foundation=[("example-ci-read", ROLE_NEEDED)])
    frozen = _as_classified(rules(tmp_path, items, declared=declared), items)
    assert [r["class"] for r in frozen.classes] == [FOUNDATION, FOUNDATION, NOT_OURS]
    return items, frozen


def test_what_would_newly_reach_the_list_waits_for_a_confirm(tmp_path: Path) -> None:
    items, frozen = _needed_no_more(tmp_path)
    needed, profile, _ = items
    record = "record: state aws-ebs module.storage.aws_ebs_volume.storage"
    result = retake(tmp_path, items, frozen)
    found = row(result, needed)
    unsettled(found, "unconfirmed")
    assert (found["proposed_class"], found["rule"], found["evidence"]) == (RECORDED, 2, record)
    assert found["carried_from"] is None
    unsettled(row(result, profile))  # its part waits with it, and asks nothing of its own
    assert _listed(result) == []
    assert [r["resource"] for r in result.to_decide()] == [needed["key"]]
    # to-decide.yaml says what kept it off, what the rules say, and the other way out
    text, count = classify.to_decide(result, [], _date(2026, 12, 12))
    assert count == 1 and f"{KEPT_OFF}{record} ; needed: {ROLE_NEEDED}" in text
    assert f"# the rules now say: {RECORDED}" in text and INSTEAD in text
    # confirmed, it is on the list, and its part follows it; the entry is not stale
    said = {"confirm": [confirm("c-0001", resource=needed["key"])]}
    confirmed = retake(tmp_path, items, frozen, entries=said)
    assert _listed(confirmed) == sorted([needed["key"], profile["key"]])
    assert stale(confirmed)["decisions"] == [] and confirmed.to_decide() == []
    # placed off the list in place of the confirm, it is settled so
    placed = {"place": [place("p-0001", SHARED_KEPT, needed["key"])]}
    kept = retake(tmp_path, items, frozen, entries=placed)
    assert _listed(kept) == [] and kept.to_decide() == []
    # and once accepted on the list, the next take asks nothing again
    after = retake(tmp_path, items, _as_classified(confirmed, items))
    assert _listed(after) == sorted([needed["key"], profile["key"]]) and after.to_decide() == []


@pytest.mark.parametrize("by", ["shared.yaml", "cfg/"])
def test_anothers_part_of_an_approved_machine_does_not_reach_the_list_by_itself(
    tmp_path: Path, by: str
) -> None:
    # another team's subnet behind our approved machine, kept off the list by its own
    # line; the line is removed, and nothing about either resource changed
    machine = _machine()
    theirs = resource(AWS, "us-east-2", SUBNETS, "subnet-0123456789abcdef0",
                      belongs_to=machine["key"])  # fmt: skip
    items = [machine, theirs]
    approval = {"place": [place("p-0001", resource=machine["key"])]}
    given: dict[str, Any] = (
        {"shared": [shared_entry("s-0001", {"id": theirs["identifier"]})]}
        if by == "shared.yaml"
        else {
            "declared": declarations(
                [(theirs["identifier"], "cfg/runtime-builders.yml", SUBNET_AT)]
            )
        }
    )
    first = rules(tmp_path, items, entries=approval, **given)
    assert _listed(first) == [machine["key"]]
    frozen = _as_classified(first, items)
    result = retake(tmp_path, items, frozen, entries=approval)
    unsettled(row(result, theirs), "unconfirmed")
    assert _listed(result) == [machine["key"]]
    text, count = classify.to_decide(result, [], _date(2026, 12, 12))
    assert count == 1 and f"{KEPT_OFF}{row(first, theirs)['evidence']}" in text
    both = {**approval, "confirm": [confirm("c-0001", resource=theirs["key"])]}
    confirmed = retake(tmp_path, items, frozen, entries=both)
    assert _listed(confirmed) == sorted(i["key"] for i in items)
    # with the machine off the list, there is nothing to ask: the part follows it
    off = {"place": [place("p-0001", NOT_OURS, machine["key"])]}
    followed = retake(tmp_path, items, frozen, entries=off)
    assert row(followed, theirs)["class"] == NOT_OURS and followed.to_decide() == []


def test_a_part_follows_its_parent_onto_the_list_without_a_word_of_its_own(
    tmp_path: Path,
) -> None:
    # its class came from its parent already: the one decision is the parent's
    machine = _machine()
    disk = vol("vol-0aaaaaaaaaaaaaaa1", belongs_to=machine["key"])
    items = [machine, disk]
    off = {"place": [place("p-0001", resource=machine["key"], teardown="not approved")]}
    frozen = _as_classified(rules(tmp_path, items, entries=off), items)
    assert row(_as_result(frozen), disk)["teardown"] == "not approved"
    on = {"place": [place("p-0001", resource=machine["key"])]}
    result = retake(tmp_path, items, frozen, entries=on)
    assert _listed(result) == sorted(i["key"] for i in items) and result.to_decide() == []


def test_the_evidence_of_a_carried_row_is_the_one_of_today(tmp_path: Path) -> None:
    # T159, T160: an earlier build was disposed of; its line is another build's now
    image = resource(AWS, "us-east-2", IMAGES, "ami-0123456789abcdef0",
                     record_ref="meta-state/lineage.yaml builds[3].build_id (made)")  # fmt: skip
    frozen = _as_classified(rules(tmp_path, [image]), [image])
    up = {**image, "record_ref": "meta-state/lineage.yaml builds[2].build_id (made)"}
    result = retake(tmp_path, [up], frozen)
    assert field(result, "changed") == {} and result.to_decide() == []
    found = row(result, up)
    settled(found, RECORDED, 2, "record: meta-state/lineage.yaml builds[2].build_id")
    assert found["carried_from"] == OLDER_TAKE
    (listed,) = teardown.derive(field(result, "classes"), [up])
    assert listed["record"] == up["record_ref"]
    assert listed["evidence"] == f"record: {listed['record'].removesuffix(' (made)')}"


def test_a_name_that_looks_like_an_id_matches_nothing_in_the_shared_list(tmp_path: Path) -> None:
    # T158: `app-20261201` is a role's name, an image's and a disk's; which one is meant
    # only its kind can say
    link = f"https://www.googleapis.com/compute/v1/projects/{PROJECT_ID}"
    name = "app-20261201"
    items = [
        resource(AWS, "global", ROLES, f"arn:aws:iam::{ACCOUNT_ID}:role/{name}", name=name),
        resource(GCP, "global", "gcp:compute.v1:compute.images.list:items",
                 f"{link}/global/images/{name}", name=name),
        resource(GCP, "us-east1-b", "gcp:compute.v1:compute.disks.aggregatedList:disks",
                 f"{link}/zones/us-east1-b/disks/{name}", name=name),
    ]  # fmt: skip
    result = rules(tmp_path, items, shared=[shared_entry("s-0001", {"id": name})])
    assert {r["class"] for r in field(result, "classes")} == {NOT_OURS}
    assert stale(result)["shared"] == ["s-0001"]
    one = [shared_entry("s-0001", {"kind": ROLES, "name": name})]
    result = rules(tmp_path, items, shared=one)
    assert [row(result, i)["class"] for i in items] == [SHARED_KEPT, NOT_OURS, NOT_OURS]


# The review of T160 (2026-12-17) planted faults that no test above caught; these catch them.


def test_a_placement_whose_entry_is_gone_yields_to_the_shared_list(tmp_path: Path) -> None:
    item = vol("vol-0aaaaaaaaaaaaaaa1")
    off = {"place": [place("p-0001", resource=item["key"], teardown="not approved")]}
    frozen = _as_classified(rules(tmp_path, [item], entries=off), [item])
    listed = [shared_entry("s-0001", {"id": item["identifier"]})]
    result = retake(tmp_path, [item], frozen, shared=listed)
    assert (row(result, item)["class"], row(result, item)["rule"]) == (SHARED_KEPT, 4)


def test_a_part_whose_parents_teardown_moved_is_not_carried(tmp_path: Path) -> None:
    machine = _machine()
    disk = vol("vol-0aaaaaaaaaaaaaaa1", belongs_to=machine["key"])
    items = [machine, disk]
    off = {"place": [place("p-0001", resource=machine["key"], teardown="not approved")]}
    frozen = _as_classified(rules(tmp_path, items, entries=off), items)
    on = {"place": [place("p-0001", resource=machine["key"])]}
    result = retake(tmp_path, items, frozen, entries=on)
    assert row(result, disk)["teardown"] == "approved"
    assert row(result, disk)["carried_from"] is None


def test_a_part_whose_own_approval_is_withdrawn_follows_its_parent_unasked(
    tmp_path: Path,
) -> None:
    machine = _machine()
    disk = vol("vol-0aaaaaaaaaaaaaaa1", belongs_to=machine["key"])
    items = [machine, disk]
    both = {"place": [place("p-0001", resource=machine["key"]),
                      place("p-0002", resource=disk["key"])]}  # fmt: skip
    first = rules(tmp_path, items, entries=both)
    assert _listed(first) == sorted(i["key"] for i in items)
    one = {"place": [place("p-0001", resource=machine["key"])]}
    result = retake(tmp_path, items, _as_classified(first, items), entries=one)
    found = row(result, disk)
    assert (found["status"], found["class"], found["rule"]) == ("settled", UNRECORDED, 6)
    assert result.to_decide() == []


def test_a_changed_resource_the_rules_can_only_propose_asks_for_a_place(
    tmp_path: Path,
) -> None:
    item = vol("vol-0aaaaaaaaaaaaaaa1")
    frozen = _as_classified(rules(tmp_path, [item]), [item])
    named = declarations(names=[("example-data", "recorded storage")])
    new = {**item, "name": "example-data"}
    result = retake(tmp_path, [new], frozen, declared=named)
    unsettled(row(result, new), "proposed")
    assert row(result, new)["proposed_class"] == UNRECORDED


def test_a_changed_approval_is_not_told_to_write_a_place_in_place_of_itself(
    tmp_path: Path,
) -> None:
    machine = _machine()
    approval = {"place": [place("p-0001", resource=machine["key"])]}
    frozen = _as_classified(rules(tmp_path, [machine], entries=approval), [machine])
    new = {**machine, "name": "renamed"}
    result = retake(tmp_path, [new], frozen, entries=approval)
    unsettled(row(result, new), "unconfirmed")
    text, _ = classify.to_decide(result, [], _date(2026, 12, 12))
    assert INSTEAD not in text


def test_a_part_none_of_whose_parents_is_seen_is_not_said_to_go_on_the_list(
    tmp_path: Path,
) -> None:
    one = _machine()
    other = resource(AWS, "us-east-2", INSTANCES, "i-0123456789abcdef1",
                     marks={"csis_config": MARK_VALUE})  # fmt: skip
    disk = vol("vol-0aaaaaaaaaaaaaaa1")
    disk["belongs_to"] = sorted([one["key"], other["key"]])
    entries = {"place": [place("p-0001", resource=one["key"]),
                         place("p-0002", resource=other["key"])]}  # fmt: skip
    items = [one, other, disk]
    frozen = _as_classified(rules(tmp_path, items, entries=entries), items)
    result = retake(tmp_path, [disk], frozen)
    assert row(result, disk)["proposed_class"] == NOT_OURS
    text, _ = classify.to_decide(result, [], _date(2026, 12, 12))
    assert "# changed: nothing it is a part of was seen" in text
    assert INSTEAD not in text
