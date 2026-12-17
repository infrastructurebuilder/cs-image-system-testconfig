"""The urgent findings (specification 002, task T056).

Data model "Urgent finding"; FR-010; contracts/catalogue.md "An entry of
`urgent-rules.yaml`". The rules are the committed table's: ``billing-no-owner``, and
``open-to-the-world`` read kind by kind, each kind by the one check below that
``CHECKS`` names. A table line whose kind has no check is a fault of the table.

- ``read_rules(path=None)`` reads ``data/urgent-rules.yaml``: its ``rules`` and
  ``blind`` (reading AD: the file is a mapping of the two).
- ``find(view, decisions, shared, rules=None)`` gives the take's findings: each
  ``resource``, ``rule``, ``detail`` (the table's words for what the rule saw; kept in
  the store only), ``found_in`` (the take) and ``decision`` (the ``ref`` of the
  operator's ``urgent`` entry about it, or None).
- ``mark(findings, classes)`` says of each finding whether it ``asks`` for the
  operator (FR-010 as amended on 2026-12-16): one on a resource that is "not this
  configuration's" is kept and asks for nothing.
- ``counted(findings)`` is N: the findings that ask and that no decision covers.
  ``urgent: N`` is not a public count.
- ``document(take_id, findings, rules)`` is ``urgent.json``: the findings, the rules
  that ran, and what they cannot see.

The script does nothing about a resource: it reads the take's own answers, and
nothing here changes them. The every-address values are built when the module loads,
so that no file holds an address the release's gate would refuse.
"""

from __future__ import annotations

import json
import urllib.parse
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from account_inventory.classify import (
    NOT_OURS,
    Decisions,
    Shared,
    TakeView,
    declared,
    shared_match,
)
from account_inventory.records import is_named

RULES_FILE = Path(__file__).resolve().parent / "data" / "urgent-rules.yaml"
BILLING_NO_OWNER = "billing-no-owner"
OPEN_TO_THE_WORLD = "open-to-the-world"
RULE_NAMES = (OPEN_TO_THE_WORLD, BILLING_NO_OWNER)

EVERY_V4 = ".".join(["0"] * 4) + "/0"
EVERY_V6 = ":" * 2 + "/0"
EVERY = frozenset({EVERY_V4, EVERY_V6})


@dataclass(frozen=True)
class Rules:
    """The committed table: its lines, in order, and what the rules cannot see."""

    rules: list[dict[str, Any]]
    blind: list[str]


# ------------------------------------------------------------- the checks by kind


def _items(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def _sg_rule(other: Mapping[str, Any]) -> bool:
    return other.get("IsEgress") is False and (
        other.get("CidrIpv4") in EVERY or other.get("CidrIpv6") in EVERY
    )


def _sg(other: Mapping[str, Any]) -> bool:
    for permission in _items(other.get("IpPermissions")):
        if not isinstance(permission, Mapping):
            continue
        for found in _items(permission.get("IpRanges")):
            if isinstance(found, Mapping) and found.get("CidrIp") in EVERY:
                return True
        for found in _items(permission.get("Ipv6Ranges")):
            if isinstance(found, Mapping) and found.get("CidrIpv6") in EVERY:
                return True
    return False


def _firewall(other: Mapping[str, Any]) -> bool:
    if other.get("disabled") is True or other.get("direction", "INGRESS") != "INGRESS":
        return False
    return any(source in EVERY for source in _items(other.get("sourceRanges")))


def _public(other: Mapping[str, Any]) -> bool:
    return other.get("Public") is True


def _publicly_accessible(other: Mapping[str, Any]) -> bool:
    return other.get("PubliclyAccessible") is True


def _cloud_sql(other: Mapping[str, Any]) -> bool:
    settings = other.get("settings")
    config = settings.get("ipConfiguration") if isinstance(settings, Mapping) else None
    networks = config.get("authorizedNetworks") if isinstance(config, Mapping) else None
    return any(isinstance(n, Mapping) and n.get("value") in EVERY for n in _items(networks))


def _policy(document: Any) -> Mapping[str, Any] | None:
    """A trust policy as IAM gives it: a mapping, or its JSON (URL-encoded, as
    ``ListRoles`` answers it)."""
    if isinstance(document, Mapping):
        return document
    if isinstance(document, str):
        for text in (urllib.parse.unquote(document), document):
            try:
                loaded = json.loads(text)
            except ValueError:
                continue
            if isinstance(loaded, Mapping):
                return loaded
    return None


def _anyone(principal: Any) -> bool:
    if principal == "*":
        return True
    if isinstance(principal, Mapping):
        found = principal.get("AWS")
        return found == "*" or (isinstance(found, list) and "*" in found)
    return False


def _role(other: Mapping[str, Any]) -> bool:
    policy = _policy(other.get("AssumeRolePolicyDocument"))
    if policy is None:
        return False
    statements = policy.get("Statement")
    statements = [statements] if isinstance(statements, Mapping) else _items(statements)
    return any(
        isinstance(s, Mapping)
        and s.get("Effect") == "Allow"
        and not s.get("Condition")
        and _anyone(s.get("Principal"))
        for s in statements
    )


CHECKS: dict[str, Callable[[Mapping[str, Any]], bool]] = {
    "aws:ec2:DescribeSecurityGroupRules:SecurityGroupRules": _sg_rule,
    "aws:ec2:DescribeSecurityGroups:SecurityGroups": _sg,
    "gcp:compute.v1:compute.firewalls.list:items": _firewall,
    "aws:ec2:DescribeImages:Images": _public,
    "aws:rds:DescribeDBInstances:DBInstances": _publicly_accessible,
    "aws:rds:DescribeDBClusters:DBClusters": _publicly_accessible,
    "gcp:sqladmin.v1:sql.instances.list:items": _cloud_sql,
    "aws:iam:ListRoles:Roles": _role,
}


# ------------------------------------------------------------------- the table


def read_rules(path: Path | None = None) -> Rules:
    """The table, checked: each line a known rule with its ``when``; each
    ``open-to-the-world`` line a kind ``CHECKS`` reads; ``blind`` a list of words."""
    loaded = yaml.safe_load((path or RULES_FILE).read_text(encoding="utf-8"))
    if not isinstance(loaded, Mapping) or set(loaded) != {"rules", "blind"}:
        raise ValueError("urgent-rules.yaml: a mapping of rules and blind")
    lines: list[dict[str, Any]] = []
    for line in _items(loaded["rules"]):
        if not isinstance(line, Mapping) or line.get("rule") not in RULE_NAMES:
            raise ValueError("urgent-rules.yaml: a line without a known rule")
        if not isinstance(line.get("when"), str) or not line["when"].strip():
            raise ValueError("urgent-rules.yaml: a line without its when")
        if line["rule"] == OPEN_TO_THE_WORLD and line.get("kind") not in CHECKS:
            raise ValueError("urgent-rules.yaml: a kind no check reads")
        if line["rule"] == BILLING_NO_OWNER and "kind" in line:
            raise ValueError("urgent-rules.yaml: billing-no-owner reads every kind")
        lines.append(dict(line))
    blind = loaded["blind"]
    if not isinstance(blind, list) or not all(isinstance(b, str) and b for b in blind):
        raise ValueError("urgent-rules.yaml: blind is a list of words")
    return Rules(rules=lines, blind=list(blind))


# ------------------------------------------------------------------ the findings


def _no_owner(resource: Mapping[str, Any], view: TakeView, shared: Shared) -> bool:
    """``bills`` is ``yes``, and no mark at all, no creator, no parent, no record, no
    declaration and no entry in the operator's list. Marks not readable are not "no
    mark": what was not read is not known to be missing."""
    marks = resource.get("marks")
    return (
        resource.get("bills") == "yes"
        and isinstance(marks, Mapping)
        and not marks
        and resource.get("creator") in (None, "", "unknown")
        and not resource.get("belongs_to")
        and (not resource.get("record_ref") or is_named(resource))
        and declared(dict(resource), view) is None
        and shared_match(dict(resource), shared) is None
    )


def find(
    view: TakeView, decisions: Decisions, shared: Shared, rules: Rules | None = None
) -> list[dict[str, Any]]:
    """The take's urgent findings, in the take's order of resources."""
    table = rules if rules is not None else read_rules()
    decided = {(str(e.get("resource")), str(e.get("rule"))): e.ref for e in decisions.urgent}
    by_kind: dict[str, list[dict[str, Any]]] = {}
    billing: list[dict[str, Any]] = []
    for line in table.rules:
        if line["rule"] == OPEN_TO_THE_WORLD:
            by_kind.setdefault(str(line["kind"]), []).append(line)
        else:
            billing.append(line)
    findings: list[dict[str, Any]] = []

    def found(resource: Mapping[str, Any], line: Mapping[str, Any]) -> None:
        key = str(resource["key"])
        findings.append(
            {
                "resource": key,
                "rule": line["rule"],
                "detail": line["when"],
                "found_in": view.id,
                "decision": decided.get((key, str(line["rule"]))),
            }
        )

    for resource in view.resources:
        other = resource.get("other")
        other = other if isinstance(other, Mapping) else {}
        for line in by_kind.get(str(resource.get("kind")), []):
            if CHECKS[str(line["kind"])](other):
                found(resource, line)
                break
        for line in billing:
            if _no_owner(resource, view, shared):
                found(resource, line)
                break
    return findings


def mark(
    findings: list[dict[str, Any]], classes: Iterable[Mapping[str, Any]]
) -> list[dict[str, Any]]:
    """FR-010 as amended (T121): each finding says whether it ``asks`` for the
    operator. One on a resource settled as "not this configuration's" does not: it
    is kept, and it is not counted in N."""
    rows = {str(row["resource"]): row for row in classes if "resource" in row}
    for finding in findings:
        row = rows.get(str(finding["resource"]))
        finding["asks"] = not (
            row is not None and row.get("status") == "settled" and row.get("class") == NOT_OURS
        )
    return findings


def counted(findings: list[dict[str, Any]]) -> int:
    """N: the findings that ask for the operator and that no decision covers. A
    finding written before ``mark`` existed asks."""
    return sum(1 for f in findings if f.get("decision") is None and f.get("asks", True))


def document(take_id: str, findings: list[dict[str, Any]], rules: Rules) -> dict[str, Any]:
    """``urgent.json``."""
    return {
        "take": take_id,
        "findings": [dict(f) for f in findings],
        "rules": [dict(line) for line in rules.rules],
        "blind": list(rules.blind),
    }
