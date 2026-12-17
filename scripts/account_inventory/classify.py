"""Classification (specification 002): the operator's two files, and the seven rules.

Reading A of tasks.md: the reader of ``decisions.yaml`` and ``shared.yaml`` is built
with the foundations (T016); the seven rules that use the entries, below the readers,
are T055's (``apply_rules``, ``write_run``).

Data model "Decision", "The decisions file's settings", "The operator's list of shared
things"; contracts/files.md "decisions.yaml" and "shared.yaml"; readings E and F.

- ``read_decisions(path, *, would_bill=...)`` reads and checks ``decisions.yaml`` and
  gives a ``Decisions``: its ``settings`` and one list for each of the five kinds of
  entry. ``would_bill`` holds the would-bill list's call ids, which an ``allow`` entry
  may name beside ``state-files``.
- ``read_shared(path)`` reads and checks ``shared.yaml`` and gives a ``Shared``.

A fault is a ``Refusal`` of exit 9: ``decisions.yaml does not read: line N``,
``shared.yaml does not read: line N`` or ``two decisions about the same thing: <ref>
and <ref>``. A fault the contract gives no sentence of its own takes the first
(reading E). The script reads both files and never writes them: each is opened for
reading alone.

The files are read as YAML nodes, so that each fault names its line, and a key is
read as it is written: ``on``, which YAML 1.1 reads as a boolean, stays ``on``.

The amendment of 2026-12-16 (T119 to T123): an unread line asks for the operator only
when ``asks`` says so (``data/asking-calls.yaml``; FR-004), the counted forms of
``unread`` and ``confirm`` are retired, what the bootstrap root's state file makes is
foundation (FR-016), and an approval for teardown needs evidence that this
configuration made the resource (FR-009).

Since the converge runs of 2026-12-16 and 2026-12-17 (T138 to T160): a re-take judges
every unchanged resource again, as a first take would, and carries the row over when the
class is the same; what would newly reach the teardown list waits for a ``confirm``; an
approval lasts as long as its entry, and one that changed waits for its ``confirm``; what
this configuration keeps or the operator's list names cannot be approved; and a part of
several is on the teardown list only with every one of them, whatever shows it was made.
"""

from __future__ import annotations

import functools
import json
import os
import re
from collections.abc import Callable, Collection, Iterator
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

import yaml
from yaml.constructor import SafeConstructor
from yaml.nodes import MappingNode, Node, ScalarNode, SequenceNode
from yaml.reader import ReaderError

from account_inventory import records
from account_inventory.compare import compare_resources
from account_inventory.store import Refusal, inside_a_working_tree

OPERATOR_EXIT = 9

CLASSES = (
    "this configuration's, recorded",
    "this configuration's foundation, kept",
    "this configuration's, unrecorded",
    "shared, kept",
    "not this configuration's",
)
RECORDED, FOUNDATION, UNRECORDED, SHARED_KEPT, NOT_OURS = CLASSES
# A decision cannot place a resource where a record is needed (SC-002).
NEEDS_A_RECORD = frozenset({RECORDED, FOUNDATION})
TEARDOWN_VALUES = ("approved", "not approved")

KINDS = ("allow", "unread", "place", "confirm", "urgent")
STATE_FILES = "state-files"
WOULD_BILL = "would-bill"
# The reasons decided one resource to an entry, and only so (decision C1a).
RESOURCE_REASONS = frozenset({"record-only", "recorded-not-found", "state-file-unread"})
# A thing only a record names, of a kind no call lists: listed, and asks for nothing
# (the operator's decision of 2026-12-16).
RECORD_ONLY = "record-only"
ASKING_CALLS = Path(__file__).resolve().parent / "data" / "asking-calls.yaml"
NOT_MADE = "a decision approves for teardown what nothing shows this configuration made: {ref}"
KEEPS = "a decision approves for teardown what this configuration keeps: {ref}"
PART_STAYS = "a decision approves for teardown a part of what stays: {ref}"
# Why a resource that did not change is held like one that did (T151, T160).
BACK_IN_SIGHT = "what it is a part of was seen again"
OUT_OF_SIGHT = "nothing it is a part of was seen"
KEPT_OFF = "what kept it off the list is gone: {evidence}"
URGENT_RULES = ("open-to-the-world", "billing-no-owner")

# A ref is the one thing a refusal repeats from the store (contracts/cli.md): a short
# word, so that a refusal's sentence keeps its shape.
_REF = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_TAKE_ID = re.compile(r"^[0-9]{8}T[0-9]{6}Z$")
_DATE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")

_COMMON = ("ref", "why", "on")
_UNREAD_CALL = frozenset({*_COMMON, "call", "reason", "regions", "decision"})
_UNREAD_RESOURCE = frozenset({*_COMMON, "resource", "reason", "decision"})
_REGION = re.compile(r"^[a-z][a-z0-9-]{0,62}$")
# ``settings.<type>``: the clouds the inventory reads, each with the key that names
# one of its accounts, the form of that identifier (an AWS account id; a Google
# Cloud project id), and the other keys an entry of that cloud may carry. The
# identifiers' keys are those of ``cfg/runtime-builders.yml``. ``profile`` is AWS's
# alone: the sign-in of decision D5, which belongs to the account it signs in to.
_ACCOUNT_TYPES: dict[str, tuple[str, re.Pattern[str], tuple[str, ...]]] = {
    "aws": ("account_id", re.compile(r"^[0-9]{12}$"), ("profile", "regions")),
    "gcp": ("project_id", re.compile(r"^[a-z][a-z0-9-]{4,28}[a-z0-9]$"), ("regions",)),
}
_WRITTEN = ("tag:yaml.org,2002:str", "tag:yaml.org,2002:int")
_FIELDS = {
    "allow": frozenset({*_COMMON, "call"}),
    "place": frozenset({*_COMMON, "resource", "class", "teardown"}),
    "urgent": frozenset({*_COMMON, "resource", "rule", "decision"}),
}
_CONFIRM_ONE = frozenset({*_COMMON, "take", "resource"})


# ------------------------------------------------------------------ what is handed back


@dataclass(frozen=True)
class Entry:
    """One entry of either file: its kind, ``ref``, ``why`` and ``on``, the line it
    starts on, and its other fields as written (``fields``)."""

    kind: str
    ref: str
    why: str
    on: date
    line: int
    fields: dict[str, Any] = field(default_factory=dict)

    def get(self, name: str, default: Any = None) -> Any:
        return self.fields.get(name, default)


@dataclass(frozen=True)
class Account:
    """One entry of ``settings.<type>.accounts``: the cloud's type (``aws``,
    ``gcp``), the identifier that cloud needs (``account_id``; ``project_id``), the
    line the entry starts on, the regions a take may read in it, None when it reads
    them all (FR-002 as amended), and, for AWS alone, the profile a take signs in to
    it under, None when the runtime's is used (decision D5)."""

    cloud: str
    name: str
    line: int
    regions: tuple[str, ...] | None = None
    profile: str | None = None

    @property
    def place(self) -> str:
        """The id of the place this account is, when the inventory reads it."""
        return f"{self.cloud}:{self.name}"


@dataclass(frozen=True)
class Settings:
    """The decisions file's settings: ``copy_to`` (decision D7), None when absent,
    and ``accounts``, empty when no type is written, each with its sign-in (decision
    D5) and the regions a take may read in it (FR-002 as amended)."""

    copy_to: Path | None = None
    accounts: tuple[Account, ...] = ()


@dataclass(frozen=True)
class Decisions:
    """``decisions.yaml``, read and checked."""

    version: int
    settings: Settings
    allow: list[Entry]
    unread: list[Entry]
    place: list[Entry]
    confirm: list[Entry]
    urgent: list[Entry]

    def entries(self) -> Iterator[Entry]:
        for kind in KINDS:
            yield from getattr(self, kind)


@dataclass(frozen=True)
class Shared:
    """``shared.yaml``, read and checked."""

    version: int
    shared: list[Entry]


# ---------------------------------------------------------------------- reading


class _Fault(Exception):
    """A fault at a line, before it becomes the file's refusal."""

    def __init__(self, line: int) -> None:
        super().__init__(line)
        self.line = max(1, line)


def _line(node: Node) -> int:
    return node.start_mark.line + 1


def _compose(path: Path) -> Node | None:
    """The file's single YAML document as nodes; opened for reading alone. A byte that
    is not UTF-8 and a character YAML does not allow (a NUL) are faults at their line."""
    with open(path, "rb") as handle:
        raw = handle.read()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise _Fault(raw.count(b"\n", 0, exc.start) + 1) from exc
    try:
        loader = yaml.SafeLoader(text)
    except ReaderError as exc:
        raise _Fault(text.count("\n", 0, exc.position) + 1) from exc
    try:
        return loader.get_single_node()
    except yaml.MarkedYAMLError as exc:
        mark = exc.problem_mark or exc.context_mark
        raise _Fault(mark.line + 1 if mark is not None else 1) from exc
    except yaml.YAMLError as exc:
        raise _Fault(1) from exc
    finally:
        loader.dispose()


# What PyYAML raises for a scalar its tag cannot take: an impossible date, ``!!int x``
# (ValueError), ``!!bool x`` (a LookupError), ``!!timestamp soon`` (AttributeError).
_NO_VALUE = (yaml.YAMLError, ValueError, LookupError, AttributeError, TypeError, ArithmeticError)


def _value(node: Node) -> Any:
    """A node's value, as YAML's safe loader gives it; one it cannot give is a fault at
    the node's line (T146)."""
    try:
        return SafeConstructor().construct_object(node, deep=True)
    except _NO_VALUE as exc:
        raise _Fault(_line(node)) from exc


def _mapping(node: Node | None, line: int) -> list[tuple[str, Node, Node]]:
    """A mapping's items as ``(key as written, key node, value node)``; a key that is
    not a plain word, or a key twice, is a fault at its line."""
    if not isinstance(node, MappingNode):
        raise _Fault(_line(node) if node is not None else line)
    items: list[tuple[str, Node, Node]] = []
    seen: set[str] = set()
    for key_node, value_node in node.value:
        if not isinstance(key_node, ScalarNode) or not isinstance(key_node.value, str):
            raise _Fault(_line(key_node))
        key = key_node.value
        if key in seen:
            raise _Fault(_line(key_node))
        seen.add(key)
        items.append((key, key_node, value_node))
    return items


def _sequence(node: Node) -> list[Node]:
    """A list's items; an empty value is an empty list."""
    if isinstance(node, ScalarNode) and node.tag == "tag:yaml.org,2002:null":
        return []
    if not isinstance(node, SequenceNode):
        raise _Fault(_line(node))
    return list(node.value)


def _text(node: Node) -> str:
    """A non-empty string."""
    value = _value(node)
    if not isinstance(value, str) or not value.strip():
        raise _Fault(_line(node))
    return value


def _whole(node: Node) -> int:
    """A whole number, not below 0."""
    value = _value(node)
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise _Fault(_line(node))
    return value


def _date(node: Node) -> date:
    value = _value(node)
    if isinstance(value, date):
        return value
    if isinstance(value, str) and _DATE.match(value):
        try:
            return date.fromisoformat(value)
        except ValueError:
            pass
    raise _Fault(_line(node))


def _version(top: dict[str, tuple[Node, Node]], line: int) -> int:
    if "version" not in top:
        raise _Fault(line)
    _, value_node = top["version"]
    value = _value(value_node)
    if value != 1 or isinstance(value, bool):
        raise _Fault(_line(value_node))
    return 1


def _entry(kind: str, node: Node, allowed: Collection[str] | None = None) -> tuple[Entry, dict]:
    """An entry's ``ref``, ``why`` and ``on``, and its other fields' nodes. A field
    outside ``allowed`` is a fault at its line."""
    items = _mapping(node, _line(node))
    nodes = {key: value for key, _, value in items}
    if allowed is not None:
        for key, key_node, _ in items:
            if key not in allowed:
                raise _Fault(_line(key_node))
    for required in _COMMON:
        if required not in nodes:
            raise _Fault(_line(node))
    ref = _text(nodes["ref"])
    if not _REF.match(ref):
        raise _Fault(_line(nodes["ref"]))
    why = _text(nodes["why"])
    on = _date(nodes["on"])
    others = {k: v for k, v in nodes.items() if k not in _COMMON}
    return Entry(kind=kind, ref=ref, why=why, on=on, line=_line(node)), others


def _with(entry: Entry, fields: dict[str, Any]) -> Entry:
    return Entry(
        kind=entry.kind,
        ref=entry.ref,
        why=entry.why,
        on=entry.on,
        line=entry.line,
        fields=fields,
    )


def _require(node: Node, nodes: dict[str, Node], *names: str) -> None:
    for name in names:
        if name not in nodes:
            raise _Fault(_line(node))


def _one_of(node: Node, allowed: Collection[str]) -> str:
    value = _text(node)
    if value not in allowed:
        raise _Fault(_line(node))
    return value


# ------------------------------------------------------------------ the five kinds


def _allow(node: Node, would_bill: Collection[str]) -> Entry:
    entry, nodes = _entry("allow", node, _FIELDS["allow"])
    _require(node, nodes, "call")
    call = _text(nodes["call"])
    if call != STATE_FILES and call not in would_bill:
        raise _Fault(_line(nodes["call"]))
    return _with(entry, {"call": call})


def _unread(node: Node) -> Entry:
    items = _mapping(node, _line(node))
    keys = {key for key, _, _ in items}
    forms = [
        name
        for name, marks in (("call", {"call", "regions"}), ("resource", {"resource"}))
        if keys & marks
    ]
    if len(forms) != 1:
        # no form, or forms mixed; the counted form of decision B1 is retired (T120)
        raise _Fault(_line(node))
    form = forms[0]
    allowed = {"call": _UNREAD_CALL, "resource": _UNREAD_RESOURCE}[form]
    entry, nodes = _entry("unread", node, allowed)
    _require(node, nodes, "decision")
    _one_of(nodes["decision"], ("accept",))
    fields: dict[str, Any] = {"form": form, "decision": "accept"}
    if form == "call":
        _require(node, nodes, "call", "reason", "regions")
        reason = _text(nodes["reason"])
        if reason in RESOURCE_REASONS:
            raise _Fault(_line(nodes["reason"]))
        fields.update(call=_text(nodes["call"]), reason=reason, regions=_regions(nodes["regions"]))
    else:
        _require(node, nodes, "resource", "reason")
        reason = _text(nodes["reason"])
        if reason not in RESOURCE_REASONS:
            raise _Fault(_line(nodes["reason"]))
        fields.update(resource=_text(nodes["resource"]), reason=reason)
    return _with(entry, fields)


def _regions(node: Node) -> str | tuple[str, ...]:
    """``all``, or a list of regions."""
    if isinstance(node, ScalarNode):
        if _value(node) == "all":
            return "all"
        raise _Fault(_line(node))
    items = _sequence(node)
    if not items:
        raise _Fault(_line(node))
    regions = tuple(_text(item) for item in items)
    if len(set(regions)) != len(regions):
        raise _Fault(_line(node))
    return regions


def _take(node: Node) -> str:
    value = _text(node)
    if not _TAKE_ID.match(value):
        raise _Fault(_line(node))
    return value


def _place(node: Node) -> Entry:
    entry, nodes = _entry("place", node, _FIELDS["place"])
    _require(node, nodes, "resource", "class")
    cls = _one_of(nodes["class"], CLASSES)
    if cls in NEEDS_A_RECORD:
        raise _Fault(_line(nodes["class"]))
    fields: dict[str, Any] = {"resource": _text(nodes["resource"]), "class": cls}
    if cls == UNRECORDED:
        _require(node, nodes, "teardown")
        fields["teardown"] = _one_of(nodes["teardown"], TEARDOWN_VALUES)
    elif "teardown" in nodes:
        raise _Fault(_line(nodes["teardown"]))
    return _with(entry, fields)


def _confirm(node: Node) -> Entry:
    """One changed resource of one take. The counted form of decision D6 is retired
    (T120): what it confirmed needs no confirmation (FR-015 as amended)."""
    entry, nodes = _entry("confirm", node, _CONFIRM_ONE)
    _require(node, nodes, "take", "resource")
    return _with(
        entry,
        {"form": "resource", "take": _take(nodes["take"]), "resource": _text(nodes["resource"])},
    )


def _urgent(node: Node) -> Entry:
    entry, nodes = _entry("urgent", node, _FIELDS["urgent"])
    _require(node, nodes, "resource", "rule", "decision")
    return _with(
        entry,
        {
            "resource": _text(nodes["resource"]),
            "rule": _one_of(nodes["rule"], URGENT_RULES),
            "decision": _one_of(nodes["decision"], ("noted",)),
        },
    )


def _settings(node: Node) -> Settings:
    if isinstance(node, ScalarNode) and node.tag == "tag:yaml.org,2002:null":
        return Settings()
    items = _mapping(node, _line(node))
    copy_to: Path | None = None
    accounts: list[Account] = []
    for key, key_node, value_node in items:
        if key == "copy_to":
            copy_to = _copy_to(value_node)
        elif key in _ACCOUNT_TYPES:
            accounts += _accounts(key, key_node, value_node)
        else:
            # `ref` among them: settings has none; so are a type the inventory
            # cannot read, T124's flat `regions`, retired by T130, and decision D5's
            # flat `aws_profile`, an account's `profile` since T134
            raise _Fault(_line(key_node))
    return Settings(copy_to=copy_to, accounts=tuple(accounts))


def _accounts(cloud: str, key_node: Node, node: Node) -> list[Account]:
    """``settings.<type>``: one key, ``accounts``, a list of at least one entry. Each
    entry names its account by the identifier its cloud needs, once, and may carry
    ``regions`` and, for AWS, ``profile``; it has no other key."""
    named_by, form, others = _ACCOUNT_TYPES[cloud]
    items = _mapping(node, _line(key_node))
    if [key for key, _, _ in items] != ["accounts"]:
        raise _Fault(_line(items[0][1] if items else node))
    entries = _sequence(items[0][2])
    if not entries:
        raise _Fault(_line(items[0][1]))
    found: list[Account] = []
    for entry in entries:
        nodes: dict[str, Node] = {}
        for key, entry_key, value in _mapping(entry, _line(entry)):
            if key != named_by and key not in others:
                raise _Fault(_line(entry_key))
            nodes[key] = value
        if named_by not in nodes:
            raise _Fault(_line(entry))
        name = _identifier(nodes[named_by], form)
        if any(other.name == name for other in found):
            raise _Fault(_line(nodes[named_by]))
        found.append(
            Account(
                cloud=cloud,
                name=name,
                line=_line(entry),
                regions=_region_names(nodes["regions"]) if "regions" in nodes else None,
                profile=_text(nodes["profile"]) if "profile" in nodes else None,
            )
        )
    return found


def _identifier(node: Node, form: re.Pattern[str]) -> str:
    """An account's identifier, as written: its text, not what YAML makes of it (an
    AWS account id written without quotes is a number to YAML, and one that starts
    with 0 an octal one)."""
    if not isinstance(node, ScalarNode) or node.tag not in _WRITTEN:
        raise _Fault(_line(node))
    written = str(node.value)
    if not form.match(written):
        raise _Fault(_line(node))
    return written


def _region_names(node: Node) -> tuple[str, ...]:
    """An account's ``regions``: the regions a take may read in it, each named once
    (FR-002 as amended). An empty list restricts nothing and says so by being a
    fault: no list is how every region is read."""
    names = tuple(_text(item) for item in _sequence(node))
    if not names or len(set(names)) != len(names) or not all(_REGION.match(n) for n in names):
        raise _Fault(_line(node))
    return names


def _copy_to(node: Node) -> Path:
    """An absolute directory that exists, outside every git working tree (decision D7;
    readings E and F: a missing one is refused, not made)."""
    path = Path(_text(node))
    if not path.is_absolute() or not path.is_dir():
        raise _Fault(_line(node))
    if inside_a_working_tree(path, os.environ):
        raise _Fault(_line(node))
    return path


# ----------------------------------------------------- two decisions about one thing


def _overlap(a: str | tuple[str, ...], b: str | tuple[str, ...]) -> bool:
    if a == "all" or b == "all":
        return True
    return bool(set(a) & set(b))


def _same_thing(first: Entry, second: Entry) -> bool:
    """Whether two entries of one kind decide the same thing."""
    a, b = first.fields, second.fields
    if first.kind == "allow":
        return a["call"] == b["call"]
    if first.kind == "place":
        return a["resource"] == b["resource"]
    if first.kind == "urgent":
        return (a["resource"], a["rule"]) == (b["resource"], b["rule"])
    if first.kind == "unread":
        if a["form"] != b["form"]:
            return False
        if a["form"] == "resource":
            return a["resource"] == b["resource"]
        return (a["call"], a["reason"]) == (b["call"], b["reason"]) and _overlap(
            a["regions"], b["regions"]
        )
    if first.kind == "confirm":
        return (a["take"], a["resource"]) == (b["take"], b["resource"])
    return False


def _first_pair(entries: list[Entry]) -> tuple[Entry, Entry] | None:
    for n, second in enumerate(entries):
        for first in entries[:n]:
            if _same_thing(first, second):
                return first, second
    return None


# ---------------------------------------------------------------------- the readers


def read_decisions(path: Path | str, *, would_bill: Collection[str]) -> Decisions:
    """Read and check ``decisions.yaml``; give it back, or refuse (exit 9)."""
    try:
        decisions = _read_decisions(Path(path), frozenset(would_bill))
    except _Fault as fault:
        raise Refusal(OPERATOR_EXIT, f"decisions.yaml does not read: line {fault.line}") from None
    for kind in KINDS:
        pair = _first_pair(getattr(decisions, kind))
        if pair is not None:
            first, second = pair
            raise Refusal(
                OPERATOR_EXIT, f"two decisions about the same thing: {first.ref} and {second.ref}"
            )
    return decisions


def _read_decisions(path: Path, would_bill: frozenset[str]) -> Decisions:
    root = _compose(path)
    items = _mapping(root, 1)
    top = {key: (key_node, value_node) for key, key_node, value_node in items}
    for key, key_node, _ in items:
        if key not in ("version", "settings", *KINDS):
            raise _Fault(_line(key_node))
    version = _version(top, 1)
    settings = _settings(top["settings"][1]) if "settings" in top else Settings()
    lists: dict[str, list[Entry]] = {kind: [] for kind in KINDS}
    readers = {
        "allow": lambda n: _allow(n, would_bill),
        "unread": _unread,
        "place": _place,
        "confirm": _confirm,
        "urgent": _urgent,
    }
    for kind in KINDS:
        if kind in top:
            lists[kind] = [readers[kind](item) for item in _sequence(top[kind][1])]
    seen: set[str] = set()
    for kind in KINDS:
        for entry in lists[kind]:
            if entry.ref in seen:
                raise _Fault(entry.line)
            seen.add(entry.ref)
    return Decisions(version=version, settings=settings, **lists)


def read_shared(path: Path | str) -> Shared:
    """Read and check ``shared.yaml``; give it back, or refuse (exit 9)."""
    try:
        return _read_shared(Path(path))
    except _Fault as fault:
        raise Refusal(OPERATOR_EXIT, f"shared.yaml does not read: line {fault.line}") from None


def _read_shared(path: Path) -> Shared:
    root = _compose(path)
    items = _mapping(root, 1)
    top = {key: (key_node, value_node) for key, key_node, value_node in items}
    for key, key_node, _ in items:
        if key not in ("version", "shared"):
            raise _Fault(_line(key_node))
    version = _version(top, 1)
    entries: list[Entry] = []
    seen: set[str] = set()
    for node in _sequence(top["shared"][1]) if "shared" in top else []:
        entry, nodes = _entry("shared", node, {*_COMMON, "match"})
        _require(node, nodes, "match")
        entry = _with(entry, {"match": _match(nodes["match"])})
        if entry.ref in seen:
            raise _Fault(entry.line)
        seen.add(entry.ref)
        entries.append(entry)
    return Shared(version=version, shared=entries)


def _match(node: Node) -> dict[str, str]:
    """An identifier, or a kind and a name; exact, no pattern (FR-014)."""
    items = _mapping(node, _line(node))
    match = {key: _text(value) for key, _, value in items}
    if set(match) not in ({"id"}, {"kind", "name"}):
        raise _Fault(_line(node))
    return match


# ================================================================ the seven rules
#
# Research R7; data model "Class", "Evidence", "Decision"; decision D4, and C1a, C1b,
# C2 and B1 of the analysis (task T055). The rules run in order; the first that
# settles a resource gives its class and its one line of evidence. A mark or a name
# only proposes; what the evidence cannot settle is never placed.

MARK_TAG = records.MARK_TAG
MARK_REFUSED = "no recorded resource carries the mark this script computed"
NOT_READABLE = "not readable"
SETTLED, PROPOSED, UNCONFIRMED, NONE = "settled", "proposed", "unconfirmed", "none"
STATUSES = (SETTLED, PROPOSED, UNCONFIRMED, NONE)
RULE_DECISION = "decision"
NOTHING = "no record, mark, name, declaration or list entry"
NOTHING_UNREADABLE = "no record, name, declaration or list entry, and its marks were not readable"
NEVER_MADE = "a kind this system never makes"
UNCLASSIFIED = "unclassified"
# The workspace a state file's record names, from its own record (records.py).
_WORKSPACE = re.compile(r"workspaces\.(?P<name>[^\s]+)$")
_BOOTSTRAP_BACKEND = 'generated/bootstrap/providers.tf backend "s3"'
BOOTSTRAP_MAKES = "the bootstrap root makes it"
_CONFIG = Path("cfg") / "_config.yml"


def mark_value(config_id: str) -> str:
    """The mark's value: the configuration's ``id``, lower-cased, every character
    outside ``a-z``, ``0-9``, ``_`` and ``-`` replaced by ``-``, cut to 63 characters.
    The system's own rule (``configuration_tag()``), written again here; the script
    imports none of the system's code (plan, Complexity Tracking)."""
    return re.sub(r"[^a-z0-9_-]", "-", config_id.lower())[:63]


def read_config_id(root: Path) -> str:
    """The ``id`` of ``cfg/_config.yml`` under ``root``."""
    with open(Path(root) / _CONFIG, encoding="utf-8") as handle:
        loaded = yaml.safe_load(handle)
    if not isinstance(loaded, dict) or not isinstance(loaded.get("id"), str):
        raise ValueError("cfg/_config.yml has no id")
    return str(loaded["id"])


@dataclass(frozen=True)
class TakeView:
    """What the rules read of one take: its id, its resources, its unread lines, its
    calls, and what the declarations name (``declarations``, ``foundation``,
    ``names``)."""

    id: str
    resources: list[dict[str, Any]]
    unread: list[dict[str, Any]]
    calls: list[dict[str, Any]]
    declarations: dict[str, Any]


def _jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    rows: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            row = json.loads(line)
            if not isinstance(row, dict):
                raise ValueError("a line that is not an object")
            rows.append(row)
    return rows


def read_take(take_dir: Path) -> TakeView:
    """The take's files the rules read; opened for reading alone."""
    declared_file = take_dir / "declarations.json"
    declared = (
        json.loads(declared_file.read_text(encoding="utf-8")) if declared_file.is_file() else {}
    )
    return TakeView(
        id=take_dir.name,
        resources=_jsonl(take_dir / "resources.jsonl"),
        unread=_jsonl(take_dir / "unread.jsonl"),
        calls=_jsonl(take_dir / "calls.jsonl"),
        declarations=declared if isinstance(declared, dict) else {},
    )


def empty_decisions() -> Decisions:
    """The decisions file the operator has not written yet."""
    return Decisions(
        version=1, settings=Settings(), allow=[], unread=[], place=[], confirm=[], urgent=[]
    )


def empty_shared() -> Shared:
    return Shared(version=1, shared=[])


@dataclass
class Result:
    """One run of the rules over one take."""

    take: str
    classes: list[dict[str, Any]]
    unread: list[dict[str, Any]]
    stale: dict[str, list[str]]
    unread_lines: list[dict[str, Any]] = field(default_factory=list)
    resources: list[dict[str, Any]] = field(default_factory=list)
    # Beside the classified inventory: the changed resources, with the names of the
    # six fields that changed, and the unchanged ones held like them, with why.
    changed: dict[str, list[str]] = field(default_factory=dict)
    held: dict[str, str] = field(default_factory=dict)

    def counted_unread(self) -> int:
        """The unread lines that ask for the operator and have no decision."""
        return sum(1 for line in self.unread if line["ref"] is None and line["asks"])

    def reported_unread(self) -> dict[str, int]:
        """The unread lines that ask for nothing, counted by their reason (FR-004 as
        amended): kept in the store, never printed."""
        counts: dict[str, int] = {}
        for mark, line in zip(self.unread, self.unread_lines, strict=True):
            if not mark["asks"]:
                reason = str(line.get("reason"))
                counts[reason] = counts.get(reason, 0) + 1
        return dict(sorted(counts.items()))

    def to_decide(self) -> list[dict[str, Any]]:
        """The classifications that await the operator: every one not settled, but
        a part that only waits for its parent."""
        return [row for row in self.classes if row["status"] != SETTLED and not row["follows"]]


def _row(
    key: str,
    *,
    cls: str | None,
    status: str,
    rule: int | str,
    evidence: str,
    proposed: str | None = None,
    teardown: str | None = None,
    follows: bool = False,
) -> dict[str, Any]:
    return {
        "resource": key,
        "class": cls,
        "status": status,
        "proposed_class": proposed,
        "rule": rule,
        "evidence": evidence,
        "carried_from": None,
        "teardown": teardown,
        "follows": follows,
    }


def _record_evidence(record_ref: str) -> str:
    """``record: …`` for a record: a file of ``meta-state/`` and its field, the
    bootstrap root's ``backend`` block, or a state file's workspace and address."""
    ref = re.sub(r" \((made|used|named)\)$", "", record_ref)
    if ref.startswith("state file "):
        head, _, address = ref.removeprefix("state file ").rpartition(" ")
        found = _WORKSPACE.search(head)
        workspace = (
            found.group("name") if found else ("bootstrap" if head == _BOOTSTRAP_BACKEND else head)
        )
        return f"record: state {workspace} {address}"
    return f"record: {ref}"


def _made(resource: dict[str, Any]) -> bool:
    return str(resource.get("record_ref") or "").endswith("(made)")


def _made_by_the_bootstrap(resource: dict[str, Any]) -> bool:
    """Whether the record that names the resource as made is the bootstrap root's
    state file: the root that makes what the configuration needs to run at all."""
    return str(resource.get("record_ref") or "").startswith(f"state file {_BOOTSTRAP_BACKEND} ")


def _marks(resource: dict[str, Any]) -> dict[str, str] | None:
    """The resource's marks, or None when they are not readable (decision C2)."""
    marks = resource.get("marks")
    if marks == NOT_READABLE:
        return None
    return dict(marks) if isinstance(marks, dict) else {}


def _mark_state(resource: dict[str, Any], mark: str) -> str | None:
    """``ours``, ``other``, ``old`` (``csis_`` tags and no ``csis_config``), or
    None."""
    marks = _marks(resource)
    if not marks:
        return None
    if MARK_TAG in marks:
        return "ours" if marks[MARK_TAG] == mark else "other"
    if any(str(k).startswith("csis_") for k in marks):
        return "old"
    return None


def shared_match(resource: dict[str, Any], shared: Shared) -> Entry | None:
    """The first entry of the operator's list that names the resource: exactly, by
    identifier in any of its forms (T153), or by kind and name (FR-014)."""
    for entry in shared.shared:
        match = entry.get("match") or {}
        if "id" in match and records.is_written_as(str(match["id"]), resource):
            return entry
        if (
            "kind" in match
            and match.get("kind") == resource.get("kind")
            and resource.get("name") is not None
            and match.get("name") == resource.get("name")
        ):
            return entry
    return None


def _names(line: Any, resource: dict[str, Any]) -> bool:
    """Whether a declaration or foundation line names the resource: in the line's own
    place and by what its field can name (reading AG)."""
    return isinstance(line, dict) and records.names(
        str(line.get("value") or ""),
        line.get("place"),
        line.get("calls") or (),
        resource,
    )


def declared(resource: dict[str, Any], view: TakeView) -> dict[str, Any] | None:
    """The first declaration that names the resource."""
    for line in view.declarations.get("declarations") or []:
        if _names(line, resource):
            return line
    return None


def _foundation(resource: dict[str, Any], view: TakeView) -> dict[str, Any] | None:
    for line in view.declarations.get("foundation") or []:
        if _names(line, resource):
            return line
    return None


def _keeps(resource: dict[str, Any], view: TakeView, shared: Shared) -> bool:
    """Whether the operator's own list names the resource (T150), or rule 1 or rule 3
    settles it: this configuration's foundation, or what its declarations name and do
    not create. None of these is ever on the teardown list, whatever a decision says
    (FR-009, FR-016; T144)."""
    if shared_match(resource, shared) is not None or _foundation(resource, view) is not None:
        return True
    if _made(resource):
        return _made_by_the_bootstrap(resource)
    return declared(resource, view) is not None


def _name(resource: dict[str, Any], view: TakeView) -> dict[str, Any] | None:
    """An exact name this configuration gives, equal to the resource's name."""
    name = resource.get("name")
    if not name:
        return None
    for line in view.declarations.get("names") or []:
        if isinstance(line, dict) and line.get("name") == name:
            return line
    return None


def _made_kinds(view: TakeView) -> set[str]:
    """The kinds this system makes, as far as the take shows (reading AC): a kind a
    record in the sense ``made`` names, a kind that carries a ``csis_`` mark, and the
    kinds ``parents.yaml`` names."""
    kinds: set[str] = set()
    for resource in view.resources:
        marks = _marks(resource) or {}
        if _made(resource) or any(str(k).startswith("csis_") for k in marks):
            kinds.add(str(resource.get("kind")))
    for line in _parents_table():
        kinds.update({str(line.get("kind")), str(line.get("parent_kind"))})
    return kinds


def _parents_table() -> list[dict[str, Any]]:
    path = Path(__file__).resolve().parent / "data" / "parents.yaml"
    loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
    return [line for line in loaded or [] if isinstance(line, dict)]


def _check_mark(view: TakeView, mark: str) -> None:
    """``classify`` refuses when recorded resources carry a ``csis_config`` and none
    of them carries the value it computed: a check on its own arithmetic."""
    carried = [
        (_marks(r) or {}).get(MARK_TAG)
        for r in view.resources
        if _made(r) and MARK_TAG in (_marks(r) or {})
    ]
    if carried and mark not in carried:
        raise Refusal(OPERATOR_EXIT, MARK_REFUSED)


def _decided(entry: Entry) -> str:
    return f"decision: decisions.yaml {entry.ref} of {entry.on.isoformat()}"


def _base(
    resource: dict[str, Any],
    view: TakeView,
    shared: Shared,
    places: dict[str, Entry],
    mark: str,
) -> dict[str, Any] | None:
    """Rules 1 to 5 and the operator's ``place``; None when rule 6 or 7 decides."""
    key = str(resource["key"])
    placed = places.get(key)
    if placed is not None:
        return _row(
            key,
            cls=placed.get("class"),
            status=SETTLED,
            rule=RULE_DECISION,
            evidence=_decided(placed),
            teardown=placed.get("teardown"),
        )
    state = _mark_state(resource, mark)
    listed = shared_match(resource, shared)
    if _made(resource):
        record = _record_evidence(str(resource["record_ref"]))
        if listed is not None:
            return _row(
                key,
                cls=None,
                status=NONE,
                rule=2,
                evidence=f"{record} ; the operator's list: shared.yaml {listed.ref}",
            )
        if state == "other":
            return _row(
                key,
                cls=None,
                status=NONE,
                rule=2,
                evidence=f"{record} ; mark: csis_config is another configuration's",
            )
        need = _foundation(resource, view)
        if need is not None:
            return _row(
                key,
                cls=FOUNDATION,
                status=SETTLED,
                rule=1,
                evidence=f"{record} ; needed: {need['needed']}",
            )
        if _made_by_the_bootstrap(resource):
            # FR-016: "the other parts its bootstrap root makes" (T122)
            return _row(
                key,
                cls=FOUNDATION,
                status=SETTLED,
                rule=1,
                evidence=f"{record} ; needed: {BOOTSTRAP_MAKES}",
            )
        return _row(key, cls=RECORDED, status=SETTLED, rule=2, evidence=record)
    line = declared(resource, view)
    if line is not None:
        return _row(
            key,
            cls=SHARED_KEPT,
            status=SETTLED,
            rule=3,
            evidence=f"the configuration: {line['file']} {line['field']}",
        )
    need = _foundation(resource, view)
    if need is not None:
        return _row(
            key,
            cls=SHARED_KEPT,
            status=SETTLED,
            rule=3,
            evidence=f"the configuration: {need['needed']}",
        )
    if listed is not None:
        return _row(
            key,
            cls=SHARED_KEPT,
            status=SETTLED,
            rule=4,
            evidence=f"the operator's list: shared.yaml {listed.ref}",
        )
    if state == "other":
        return _row(
            key,
            cls=None,
            status=NONE,
            rule=5,
            evidence="mark: csis_config is another configuration's",
        )
    if state == "old":
        return _row(
            key, cls=None, status=NONE, rule=5, evidence="mark: csis_ tags and no csis_config"
        )
    if state == "ours":
        return _row(
            key,
            cls=None,
            status=PROPOSED,
            rule=5,
            proposed=UNRECORDED,
            evidence="mark: csis_config is this configuration's",
        )
    name = _name(resource, view)
    if name is not None:
        return _row(
            key,
            cls=None,
            status=PROPOSED,
            rule=5,
            proposed=UNRECORDED,
            evidence=f"name: equals {name['what']} {name['name']}",
        )
    if records.is_named(resource):
        # a record gives this name and not this resource (T139)
        record = _record_evidence(str(resource["record_ref"])).removeprefix("record: ")
        return _row(
            key,
            cls=None,
            status=PROPOSED,
            rule=5,
            proposed=UNRECORDED,
            evidence=f"name: equals the one in record {record}",
        )
    return None


def _rule_seven(resource: dict[str, Any], made_kinds: set[str]) -> dict[str, Any]:
    evidence = NOTHING if _marks(resource) is not None else NOTHING_UNREADABLE
    if str(resource.get("kind")) not in made_kinds:
        evidence = f"{evidence}; {NEVER_MADE}"
    return _row(str(resource["key"]), cls=NOT_OURS, status=SETTLED, rule=7, evidence=evidence)


def _belongs_to(resource: dict[str, Any]) -> list[str]:
    """Every parent a resource names, whether the take saw it or not (T151)."""
    belongs = resource.get("belongs_to")
    found = [belongs] if isinstance(belongs, str) else list(belongs or [])
    return [str(p) for p in found if str(p) != resource["key"]]


def _parents(resource: dict[str, Any], keys: Collection[str]) -> list[str]:
    """The keys of the take's resources this one belongs to. ``keys`` is looked up,
    never copied: it is the take's whole set of keys (T104)."""
    return [p for p in _belongs_to(resource) if p in keys]


@dataclass(frozen=True)
class Classified:
    """The classified inventory as the rules read it (data model "Classified
    inventory"): its take's id, its frozen classification, one row for each
    resource, and that take's own resources, which are written once."""

    take: str
    classes: list[dict[str, Any]]
    resources: list[dict[str, Any]]


def read_classified(store_dir: Path | str) -> Classified | None:
    """The classified inventory ``classified/current`` names, or None when there is
    none. Opened for reading alone."""
    base = Path(store_dir)
    pointer = base / "classified" / "current"
    if not pointer.is_file():
        return None
    take_id = pointer.read_text(encoding="utf-8").strip()
    if not _TAKE_ID.match(take_id):
        return None
    frozen = base / "classified" / take_id / "classes.jsonl"
    if not frozen.is_file():
        return None
    return Classified(
        take=take_id,
        classes=[row for row in _jsonl(frozen) if "resource" in row],
        resources=_jsonl(base / "takes" / take_id / "resources.jsonl"),
    )


class _Carry:
    """What a re-take takes over from the classified inventory (FR-015; research R9
    "The acceptance flow"): the row of an unchanged resource, when the rules, run again,
    give it the same class (``over``; T160), or when the operator placed it (``kept``).
    A changed resource has the class the rules now give it, or the operator's approval
    (T155), held as unconfirmed until a ``confirm`` decision names it and the take,
    unless it was and stays "not this configuration's". An unchanged one is held the
    same way when it would newly be on the teardown list, unless it is a part that
    follows its parents, and when nothing it was a part of was seen (T151)."""

    def __init__(self, view: TakeView, classified: Classified | None, decisions: Decisions) -> None:
        self.take = classified.take if classified is not None else None
        self.frozen: dict[str, dict[str, Any]] = {}
        self.was: dict[str, Any] = {}
        self.changed: dict[str, list[str]] = {}
        self.held: dict[str, str] = {}
        if classified is not None:
            _, _, changed, _ = compare_resources(view.resources, classified.resources)
            self.changed = {str(c["key"]): sorted(c["fields"]) for c in changed}
            rows = {str(r["resource"]): r for r in classified.classes}
            older = {str(r["key"]) for r in classified.resources}
            for resource in view.resources:
                key = str(resource["key"])
                row = rows.get(key)
                if key not in older or row is None:
                    continue
                if key in self.changed:
                    self.was[key] = row.get("class")
                elif row.get("status") == SETTLED and isinstance(row.get("class"), str):
                    self.frozen[key] = row
        mine = [e for e in decisions.confirm if e.get("take") == view.id]
        self.singles = {str(e.get("resource")): e for e in mine}
        self.used: set[str] = set()

    def kept(
        self, resource: dict[str, Any], view: TakeView, shared: Shared
    ) -> dict[str, Any] | None:
        """The row of an unchanged resource the operator placed off the teardown list,
        whose entry is gone: it stands (FR-015; T149) until an entry of ``shared.yaml``
        names the resource (T142), or this configuration one placed as another's
        (T154)."""
        row = self.frozen.get(str(resource["key"]))
        if row is None or row["rule"] != RULE_DECISION or _on_the_list(row):
            return None
        if row["class"] == NOT_OURS:
            named = _keeps(resource, view, shared)
        else:
            named = shared_match(resource, shared) is not None
        return None if named else {**row, "carried_from": self.take, "follows": False}

    def over(self, key: str, row: dict[str, Any]) -> dict[str, Any]:
        """What an unchanged resource is now given (T160): carried over when it is the
        same class by the same rule, the evidence being today's; else marked to be held
        where the class docstring says so, unless an entry of the operator's gives it."""
        was = self.frozen.get(key)
        if was is None:
            return row
        if all(row[name] == was[name] for name in _THE_SAME):
            return {**row, "carried_from": self.take}
        if row["rule"] == RULE_DECISION:
            return row
        if _on_the_list(row) and not _on_the_list(was) and was["rule"] != 6:
            back = was["rule"] == 7
            self.held[key] = BACK_IN_SIGHT if back else KEPT_OFF.format(evidence=was["evidence"])
            self.was[key] = was["class"]
        elif (was["rule"], row["rule"]) == (6, 7):
            self.held[key] = OUT_OF_SIGHT
            self.was[key] = was["class"]
        return row

    def hold(self, key: str, row: dict[str, Any]) -> dict[str, Any]:
        """The row of a resource that changed, or is held like one, unless confirmed: by
        the rules, or by a ``place`` that puts it on the teardown list (T155). Any other
        ``place`` is the operator's own word already."""
        if key not in self.was or row["status"] != SETTLED:
            return row
        if row["rule"] == RULE_DECISION and not _on_the_list(row):
            return row
        single = self.singles.get(key)
        if single is not None:
            self.used.add(single.ref)
            return row
        if self.was[key] == NOT_OURS and row["class"] == NOT_OURS:
            # FR-015 as amended: it was and stays "not this configuration's"; the
            # comparison names it, and nothing asks (T120)
            return row
        return _row(
            key,
            cls=None,
            status=UNCONFIRMED,
            rule=row["rule"],
            evidence=row["evidence"],
            proposed=row["class"],
            teardown=row["teardown"],
        )

    def stale(self, decisions: Decisions) -> list[str]:
        return [entry.ref for entry in decisions.confirm if entry.ref not in self.used]


# What makes the class an unchanged resource is given again the same one.
_THE_SAME = ("class", "status", "rule", "teardown")


def _classify_all(
    view: TakeView, shared: Shared, places: dict[str, Entry], mark: str, carry: _Carry
) -> list[dict[str, Any]]:
    """One row for each resource: an entry of ``decisions.yaml``, else the rules, which
    run again in every take, for what names things (the declarations, the records, the
    operator's list, a part's parents) moves without the resource moving (T160).
    ``carry`` says what a re-take then keeps, carries over or holds."""
    made_kinds = _made_kinds(view)
    by_key = {str(r["key"]): r for r in view.resources}
    done: dict[str, dict[str, Any]] = {}

    def final(key: str, seen: frozenset[str]) -> dict[str, Any]:
        if key in done:
            return done[key]
        resource = by_key[key]

        def parents() -> list[tuple[str, dict[str, Any]]]:
            # by_key itself, not a copy of its keys for each resource (T104)
            return [
                (p, final(p, seen | {key})) for p in _parents(resource, by_key) if p not in seen
            ]

        got = None if key in places else carry.kept(resource, view, shared)
        if got is None:
            got = _base(resource, view, shared, places, mark) or _rule_six(key, parents())
            if got is None:
                got = _rule_seven(resource, made_kinds)
            got = carry.over(key, _with_every_parent(resource, got, parents, by_key, mark))
        got = carry.hold(key, got)
        done[key] = got
        return got

    return [final(str(r["key"]), frozenset()) for r in view.resources]


def _rule_six(key: str, parents: list[tuple[str, dict[str, Any]]]) -> dict[str, Any] | None:
    """A part takes its parent's class; parents of different classes, parents of which
    one is approved for teardown and another is not (T141), or a parent not placed
    yet, leave it unplaced."""
    if not parents:
        return None
    if any(row["status"] != SETTLED for _, row in parents):
        waiting = [(p, row) for p, row in parents if row["status"] != SETTLED]
        evidence = " ; ".join(f"part of {p}, which is {UNCLASSIFIED}" for p, _ in waiting)
        proposed = {row["proposed_class"] for _, row in waiting}
        return _row(
            key,
            cls=None,
            status=NONE,
            rule=6,
            evidence=evidence,
            proposed=proposed.pop() if len(proposed) == 1 else None,
            follows=True,
        )
    evidence = " ; ".join(f"part of {p}, which is {row['class']}" for p, row in parents)
    fates = {
        (row["class"], row["teardown"] if row["class"] == UNRECORDED else None)
        for _, row in parents
    }
    if len(fates) > 1:
        return _row(key, cls=None, status=NONE, rule=6, evidence=evidence)
    ((cls, teardown),) = fates
    return _row(key, cls=cls, status=SETTLED, rule=6, evidence=evidence, teardown=teardown)


def _with_every_parent(
    resource: dict[str, Any],
    row: dict[str, Any],
    parents: Callable[[], list[tuple[str, dict[str, Any]]]],
    keys: Collection[str],
    mark: str,
) -> dict[str, Any]:
    """FR-009, "A part of several resources is on it only when every one of them is"
    (T151): a row that would put such a part on the teardown list while one of its
    parents is not on it, or was not seen by the take, places nothing. The part waits
    while such a parent waits; else the operator places it.

    An approval waits only for a parent that is not settled or was not seen; so does
    the approval of a part that nothing but its one parent shows was made. Refusing it
    then would hide the question the parent asks. Once every parent is settled,
    ``_check_made`` judges it."""
    named = _belongs_to(resource)
    if not named or not _on_the_list(row):
        return row
    approved = row["rule"] == RULE_DECISION
    several = len(named) > 1
    if not several and not (approved and _made_evidence(resource, mark, [], ()) is None):
        return row
    above = dict(parents())
    off = [p for p in named if not _on_the_list(above.get(p))]
    waiting = {p for p in off if p in above and above[p]["status"] != SETTLED}
    unseen = {p for p in off if several and p not in keys}
    if not off or (approved and not waiting and not unseen):
        return row

    def said(parent: str) -> str:
        if parent in unseen:
            return f"part of {parent}, which the take did not see"
        cls = above[parent]["class"] if parent in above else None
        return f"part of {parent}, which is {cls or UNCLASSIFIED}"

    return _row(
        str(resource["key"]),
        cls=None,
        status=NONE,
        rule=row["rule"],
        evidence=" ; ".join([row["evidence"], *map(said, off)]),
        follows=waiting == set(off),
    )


def _covers_call(entry: Entry, line: dict[str, Any]) -> bool:
    regions = entry.get("regions")
    return (
        entry.get("call") == line.get("call")
        and entry.get("reason") == line.get("reason")
        and (regions == "all" or line.get("region") in (regions or ()))
    )


@functools.cache
def asking_calls(path: Path = ASKING_CALLS) -> frozenset[str]:
    """The calls of the reviewed table ``data/asking-calls.yaml`` (FR-004 as amended):
    the calls whose resources a record or a declaration can name, and the calls that
    list their parts and leftovers."""
    loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(loaded, list) or not loaded:
        raise ValueError("asking-calls.yaml: a list of calls")
    calls: list[str] = []
    for line in loaded:
        if (
            not isinstance(line, dict)
            or set(line) != {"call", "why"}
            or not isinstance(line["call"], str)
            or line["why"] not in ("names", "parts")
        ):
            raise ValueError("asking-calls.yaml: a line that is not a call and its why")
        calls.append(line["call"])
    if len(set(calls)) != len(calls):
        raise ValueError("asking-calls.yaml: a call twice")
    return frozenset(calls)


def asks(line: dict[str, Any], calls: Collection[str] | None = None) -> bool:
    """Whether an unread line asks for the operator's decision (FR-004 as amended): a
    call of the table; a state file that was not read; a recorded resource its call
    did not find. A thing only a record names, and every other call, is reported."""
    if "call" in line:
        return str(line["call"]) in (asking_calls() if calls is None else calls)
    return line.get("reason") != RECORD_ONLY


def _apply_unread(view: TakeView, decisions: Decisions, stale: list[str]) -> list[dict[str, Any]]:
    """For each unread line, the ``ref`` of the decision that covers it (decision
    C1a), and whether it asks; the decisions that cover nothing are stale."""
    lines = view.unread
    refs: list[str | None] = [None] * len(lines)
    calls = [e for e in decisions.unread if e.get("form") == "call"]
    by_resource = [e for e in decisions.unread if e.get("form") == "resource"]
    used: set[str] = set()
    for n, line in enumerate(lines):
        if "call" in line:
            for entry in calls:
                if _covers_call(entry, line):
                    refs[n] = entry.ref
                    break
        elif "resource" in line:
            for entry in by_resource:
                if entry.get("resource") == line.get("resource") and entry.get(
                    "reason"
                ) == line.get("reason"):
                    refs[n] = entry.ref
                    break
        if refs[n] is not None:
            used.add(str(refs[n]))
    stale.extend(entry.ref for entry in decisions.unread if entry.ref not in used)
    table = asking_calls()
    return [
        {"unread": n, "ref": ref, "asks": asks(line, table)}
        for n, (ref, line) in enumerate(zip(refs, lines, strict=True))
    ]


def _listed(cls: Any, teardown: Any) -> bool:
    """Whether a class, with what the operator said of it, is one the teardown list
    holds (FR-009)."""
    return cls == RECORDED or (cls == UNRECORDED and teardown == TEARDOWN_VALUES[0])


def _on_the_list(row: dict[str, Any] | None) -> bool:
    """Whether a classification puts its resource on the teardown list (FR-009)."""
    return row is not None and row["status"] == SETTLED and _listed(row["class"], row["teardown"])


def _held_from_the_list(row: dict[str, Any]) -> bool:
    """Whether a changed resource's classification would put it on the teardown list
    once the operator confirms it (T155)."""
    return row["status"] == UNCONFIRMED and _listed(row["proposed_class"], row["teardown"])


def _made_evidence(
    resource: dict[str, Any], mark: str, parents: list[str], shown: Collection[str]
) -> str | None:
    """What shows that this configuration made a resource (FR-009): a record that
    says so, this configuration's own mark, or its being a part of a resource that
    is on the teardown list and is shown to have been made. A part of several needs
    every one of them there, whatever else shows that it was made (T141, T151):
    removing it would take a part from the one that stays. ``parents`` holds every
    one it names, those the take did not see among them."""
    if len(parents) > 1 and not all(parent in shown for parent in parents):
        return None
    if _made(resource):
        return _record_evidence(str(resource["record_ref"]))
    if _mark_state(resource, mark) == "ours":
        return f"mark: {MARK_TAG} is this configuration's"
    if parents and all(parent in shown for parent in parents):
        return f"part of {parents[0]}, which is on the teardown list"
    return None


def _check_made(
    view: TakeView,
    shared: Shared,
    places: dict[str, Entry],
    classes: list[dict[str, Any]],
    mark: str,
) -> None:
    """FR-009, SC-007; the operator, 2026-12-16: "We only control what we create." A
    ``place`` that puts a resource on the teardown list (as recorded, or as
    unrecorded and approved) is refused unless something shows this configuration
    made the resource; what shows it is added to the row's evidence. It is refused as
    well for what this configuration keeps or the operator's list names, made by it or
    not (T144, T150), and for a part of something that stays (T151). A resource that
    changed and waits for its ``confirm`` is checked all the same: the refusal comes
    first (T155). A part that waits for its parent is judged once the parent is."""
    rows = {str(row["resource"]): row for row in classes}
    by_key = {str(r["key"]): r for r in view.resources}
    would = {k for k, row in rows.items() if _on_the_list(row) or _held_from_the_list(row)}
    decided = [key for key in places if key in would]
    for key in decided:
        if _keeps(by_key[key], view, shared):
            raise Refusal(OPERATOR_EXIT, KEEPS.format(ref=places[key].ref))
    # on the list by a rule, not by a decision: a record, or a part of such a one
    shown = {key for key in would if key not in places and _on_the_list(rows[key])}
    found: dict[str, str] = {}
    moved = True
    while moved:
        moved = False
        for key in decided:
            if key in found:
                continue
            resource = by_key[key]
            made = _made_evidence(resource, mark, _belongs_to(resource), shown)
            if made is not None:
                found[key] = made
                shown.add(key)
                moved = True
    for key in decided:
        if key not in found:
            # with no parent asked about, a record or a mark of its own still shows it
            alone = _made_evidence(by_key[key], mark, [], shown)
            sentence = NOT_MADE if alone is None else PART_STAYS
            raise Refusal(OPERATOR_EXIT, sentence.format(ref=places[key].ref))
        rows[key]["evidence"] = f"{rows[key]['evidence']} ; made: {found[key]}"


def apply_rules(
    view: TakeView,
    decisions: Decisions,
    shared: Shared,
    *,
    mark: str,
    classified: Classified | None = None,
) -> Result:
    """The seven rules and the operator's two files over one take, beside the
    classified inventory when one is given (and is another take). Makes no call.
    Refuses (exit 9) when the mark check fails, or when a decision approves for
    teardown what nothing shows this configuration made, what it or the operator's
    list keeps, or a part of something that stays."""
    _check_mark(view, mark)
    keys = {str(r["key"]) for r in view.resources}
    stale_decisions: list[str] = []
    for entry in decisions.allow:
        if entry.get("call") != STATE_FILES and entry.get("call") not in {
            str(c.get("call")) for c in view.calls
        }:
            stale_decisions.append(entry.ref)
    unread = _apply_unread(view, decisions, stale_decisions)
    places = {}
    for entry in decisions.place:
        if entry.get("resource") in keys:
            places[str(entry.get("resource"))] = entry
        else:
            stale_decisions.append(entry.ref)
    for entry in decisions.urgent:
        if entry.get("resource") not in keys:
            stale_decisions.append(entry.ref)
    if classified is not None and classified.take == view.id:
        classified = None  # the classified inventory itself carries nothing over
    carry = _Carry(view, classified, decisions)
    classes = _classify_all(view, shared, places, mark, carry)
    _check_made(view, shared, places, classes, mark)
    stale_decisions += carry.stale(decisions)
    stale_shared = [
        entry.ref
        for entry in shared.shared
        if not any(shared_match(r, Shared(version=1, shared=[entry])) for r in view.resources)
    ]
    order = {entry.ref: n for n, entry in enumerate(decisions.entries())}
    return Result(
        take=view.id,
        classes=classes,
        unread=unread,
        stale={
            "decisions": sorted(set(stale_decisions), key=lambda r: order.get(r, 0)),
            "shared": stale_shared,
        },
        unread_lines=list(view.unread),
        resources=list(view.resources),
        changed=carry.changed,
        held=carry.held,
    )


# ------------------------------------------------------------------ what is written


def _classes_name(take_dir: Path) -> Path:
    taken = [
        int(m.group(1))
        for p in take_dir.iterdir()
        if (m := re.fullmatch(r"classes-([1-9][0-9]*)\.jsonl", p.name))
    ]
    return take_dir / f"classes-{max(taken, default=0) + 1}.jsonl"


INSTEAD = (
    "confirmed, it is on the list of what the reset would delete; to keep it off, write"
    " a place entry for it in place of this one"
)


def _scalar(value: Any) -> str:
    if isinstance(value, date):
        return value.isoformat()
    return json.dumps(value)


def _yaml_entries(kind: str, entries: list[tuple[dict[str, Any], list[str]]]) -> list[str]:
    """One kind of ``to-decide.yaml``, written by hand so that each entry's facts
    stand beside it as comments; the entry itself is in ``decisions.yaml``'s shape."""
    if not entries:
        return []
    lines = [f"{kind}:"]
    for entry, notes in entries:
        lines += [f"  # {note}".replace("\n", " ") for note in notes]
        for n, (k, v) in enumerate(entry.items()):
            if isinstance(v, list):
                rendered = "[" + ", ".join(json.dumps(i) for i in v) + "]"
            else:
                rendered = _scalar(v)
            lines.append(("  - " if n == 0 else "    ") + f"{k}: {rendered}")
    return lines


def to_decide(result: Result, urgent: list[dict[str, Any]], on: date) -> tuple[str, int]:
    """``to-decide.yaml`` (contracts/files.md): its text and how many entries it
    holds. Each entry has its ``ref`` filled in and its ``why`` empty."""
    take = result.take
    unread: list[tuple[dict[str, Any], list[str]]] = []
    allow: list[tuple[dict[str, Any], list[str]]] = []
    seen_calls: dict[tuple[str, str], list[str]] = {}
    not_allowed: list[str] = []
    for mark, line in zip(result.unread, result.unread_lines, strict=True):
        if mark["ref"] is not None or not mark["asks"]:
            continue
        if "resource" in line and line.get("reason") == WOULD_BILL:
            # a state file the decisions do not allow to be read: no `unread` form
            # covers it; the `allow` entry for `state-files` does (T095)
            not_allowed.append(str(line["resource"]).split(f"{records.STATE_KIND}/", 1)[-1])
            continue
        if "call" in line:
            seen_calls.setdefault((str(line["call"]), str(line["reason"])), []).append(
                str(line["region"])
            )
        elif "resource" in line:
            unread.append(
                (
                    {
                        "ref": f"u-{take}-{len(unread) + 1:04d}",
                        "resource": line["resource"],
                        "reason": line["reason"],
                        "decision": "accept",
                        "why": "",
                        "on": on,
                    },
                    [f"the cloud said: {line['cloud_said']}"] if line.get("cloud_said") else [],
                )
            )
    for (call, reason), regions in sorted(seen_calls.items()):
        unread.append(
            (
                {
                    "ref": f"u-{take}-{len(unread) + 1:04d}",
                    "call": call,
                    "reason": reason,
                    "regions": sorted(set(regions)),
                    "decision": "accept",
                    "why": "",
                    "on": on,
                },
                [],
            )
        )
    if not_allowed:
        allow.append(
            (
                {"ref": f"a-{take}-0001", "call": STATE_FILES, "why": "", "on": on},
                [
                    f"the state files left unread, would bill: {', '.join(sorted(not_allowed))}",
                    "allowing state-files reads them in the next take",
                ],
            )
        )
    by_key = {str(r["key"]): r for r in result.resources}
    place: list[tuple[dict[str, Any], list[str]]] = []
    confirm: list[tuple[dict[str, Any], list[str]]] = []
    for row in result.to_decide():
        if row["status"] == UNCONFIRMED:
            held = result.held.get(str(row["resource"]), "")
            changed = ", ".join(result.changed.get(str(row["resource"]), [])) or held
            says = (
                f"your entry says: {row['proposed_class']}, teardown {row['teardown']}"
                if row["rule"] == RULE_DECISION
                else f"the rules now say: {row['proposed_class']}"
            )
            confirm.append(
                (
                    {
                        "ref": f"c-{take}-{len(confirm) + 1:04d}",
                        "take": take,
                        "resource": row["resource"],
                        "why": "",
                        "on": on,
                    },
                    [
                        f"changed: {changed}",
                        says,
                        f"evidence: {row['evidence']}",
                        *([INSTEAD] if held and _held_from_the_list(row) else []),
                    ],
                )
            )
            continue
        entry: dict[str, Any] = {
            "ref": f"p-{take}-{len(place) + 1:04d}",
            "resource": row["resource"],
            "class": row["proposed_class"] or "",
        }
        if row["proposed_class"] == UNRECORDED:
            entry["teardown"] = ""
        entry.update(why="", on=on)
        facts = by_key.get(str(row["resource"]), {})
        notes = [f"evidence: {row['evidence']}"]
        notes.append(f"creator: {facts.get('creator')}; created: {facts.get('created')}")
        if row["rule"] == RULE_DECISION:
            notes.append("your own entry about it waits: change that one, and copy nothing")
        place.append((entry, notes))
    noted: list[tuple[dict[str, Any], list[str]]] = []
    for finding in urgent:
        if finding.get("decision") is not None or not finding.get("asks", True):
            continue
        noted.append(
            (
                {
                    "ref": f"g-{take}-{len(noted) + 1:04d}",
                    "resource": finding["resource"],
                    "rule": finding["rule"],
                    "decision": "noted",
                    "why": "",
                    "on": on,
                },
                [f"detail: {finding['detail']}"],
            )
        )
    lines = [
        "# What awaits the operator after a run of the rules (contracts/files.md).",
        "# Copy an entry into decisions.yaml and complete it: its why, and its class",
        "# or teardown where they are empty. The script never records a decision.",
        "version: 1",
    ]
    lines += _yaml_entries("allow", allow)
    lines += _yaml_entries("unread", unread)
    lines += _yaml_entries("place", place)
    lines += _yaml_entries("confirm", confirm)
    lines += _yaml_entries("urgent", noted)
    counted = len(allow) + len(unread) + len(place) + len(confirm) + len(noted)
    return "\n".join(lines) + "\n", counted


def write_run(
    st: Any,
    take_dir: Path,
    result: Result,
    *,
    urgent: list[dict[str, Any]] | None = None,
    on: date,
) -> dict[str, Path]:
    """Write the run through the store: a new ``classes-<n>.jsonl`` (one line for
    each resource, then one for each unread line with the ``ref`` that covers it),
    and the views ``to-decide.yaml`` and ``findings.json``. Gives their paths by
    name: ``classes``, ``to_decide``, ``findings``."""
    rows = [{k: v for k, v in row.items() if k != "follows"} for row in result.classes]
    text = "".join(json.dumps(r, sort_keys=True) + "\n" for r in [*rows, *result.unread])
    classes = st.write(_classes_name(take_dir), text)
    written, _ = to_decide(result, list(urgent or []), on)
    path: Path = st.write(take_dir / "to-decide.yaml", written)
    findings_file = take_dir / "findings.json"
    findings = (
        json.loads(findings_file.read_text(encoding="utf-8")) if findings_file.is_file() else {}
    )
    if not isinstance(findings, dict):
        findings = {}
    findings["stale"] = result.stale
    findings["reported_unread"] = result.reported_unread()
    found = st.write(findings_file, json.dumps(findings, indent=2, sort_keys=True) + "\n")
    return {"classes": classes, "to_decide": path, "findings": found}


def awaits(result: Result, urgent: list[dict[str, Any]], on: date) -> bool:
    """Whether anything awaits the operator: an entry of ``to-decide.yaml``."""
    return to_decide(result, urgent, on)[1] > 0
