"""The urgent findings (specification 002, task T051).

Data model "Urgent finding"; FR-010; contracts/catalogue.md "An entry of
`urgent-rules.yaml`". "A finding counts in N until a decision about it is recorded.
The script does nothing about the resource."

What these cases ask of ``account_inventory.urgent`` (T056):

- ``urgent.read_rules(path=None)`` reads the committed ``data/urgent-rules.yaml`` (or
  ``path``) and gives its ``rules`` (each with ``rule``, and for
  ``open-to-the-world`` its ``kind``, and ``when``) and ``blind``.
- ``urgent.find(view, decisions, shared, rules=None)`` gives the findings of a take
  (``view`` is ``classify.TakeView``), each with ``resource``, ``rule``, ``detail``,
  ``found_in`` and ``decision``.
- ``urgent.mark(findings, classes)`` says of each finding whether it ``asks``
  (FR-010 as amended on 2026-12-16; T116): one on a resource that is "not this
  configuration's" is kept and asks for nothing.
- ``urgent.counted(findings)`` is N: the findings that ask and that no decision
  covers.
- ``urgent.document(take_id, findings, rules)`` is ``urgent.json``.

The every-address values are built when the tests run, so that no file holds an
address the release's gate would refuse.
"""

from __future__ import annotations

import datetime
import json
import re
import urllib.parse
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import pytest

from account_inventory import classify, urgent
from tests.conftest import ACCOUNT_ID, PROJECT_ID, resource

TAKE = "20261212T000000Z"
AWS = f"aws:{ACCOUNT_ID}"
GCP = f"gcp:{PROJECT_ID}"
EVERY_V4 = ".".join(["0"] * 4) + "/0"
EVERY_V6 = ":" * 2 + "/0"
ONE_V4 = ".".join(["192", "0", "2", "10"]) + "/32"  # a documentation address
VOLUMES = "aws:ec2:DescribeVolumes:Volumes"
SG_RULES = "aws:ec2:DescribeSecurityGroupRules:SecurityGroupRules"
SGS = "aws:ec2:DescribeSecurityGroups:SecurityGroups"
FIREWALLS = "gcp:compute.v1:compute.firewalls.list:items"
IMAGES = "aws:ec2:DescribeImages:Images"
DB_INSTANCES = "aws:rds:DescribeDBInstances:DBInstances"
DB_CLUSTERS = "aws:rds:DescribeDBClusters:DBClusters"
SQL = "gcp:sqladmin.v1:sql.instances.list:items"
ROLES = "aws:iam:ListRoles:Roles"


def no_decisions() -> Any:
    return classify.Decisions(
        version=1, settings=classify.Settings(), allow=[], unread=[], place=[], confirm=[],
        urgent=[],
    )  # fmt: skip


def no_shared() -> Any:
    return classify.Shared(version=1, shared=[])


def view(resources: Sequence[Mapping[str, Any]], declared: Sequence[str] = ()) -> Any:
    return classify.TakeView(
        id=TAKE,
        resources=[dict(r) for r in resources],
        unread=[],
        calls=[],
        declarations={
            "declarations": [
                {"value": v, "file": "cfg/x.yml", "field": "y", "place": AWS, "calls": []}
                for v in declared
            ],
            "foundation": [],
            "names": [],
        },
    )


def find(
    resources: Sequence[Mapping[str, Any]],
    *,
    decisions: Any = None,
    shared: Any = None,
    declared: Sequence[str] = (),
) -> list[dict[str, Any]]:
    return urgent.find(
        view(resources, declared),
        decisions if decisions is not None else no_decisions(),
        shared if shared is not None else no_shared(),
    )


def rules_of(findings: Sequence[Mapping[str, Any]], item: Mapping[str, Any]) -> list[str]:
    return [f["rule"] for f in findings if f["resource"] == item["key"]]


def billing(**fields: Any) -> dict[str, Any]:
    fields.setdefault("bills", "yes")
    fields.setdefault("marks", {})
    return resource(AWS, "us-east-2", VOLUMES, fields.pop("identifier", "vol-0aaaaaaaaaaaaaaa1"),
                    **fields)  # fmt: skip


# ------------------------------------------------------------------- the table


def test_the_table_holds_the_two_rules_and_what_they_cannot_see() -> None:
    table = urgent.read_rules()
    names = {r["rule"] for r in table.rules}
    assert names == {"billing-no-owner", "open-to-the-world"}
    for line in table.rules:
        assert isinstance(line["when"], str) and line["when"].strip()
        if line["rule"] == "open-to-the-world":
            assert isinstance(line["kind"], str) and line["kind"] in urgent.CHECKS
    assert any(line.get("kind") == SG_RULES for line in table.rules)
    assert "whether a bucket is public: needs a call with the bucket as input" in table.blind


def test_the_table_writes_no_address() -> None:
    text = urgent.RULES_FILE.read_text(encoding="utf-8")
    assert not re.search(r"\b[0-9]{1,3}(\.[0-9]{1,3}){3}\b", text)
    assert "::" not in text and "/0" not in text


def test_a_line_whose_kind_has_no_check_is_a_fault(tmp_path: Path) -> None:
    path = tmp_path / "urgent-rules.yaml"
    path.write_text(
        'rules:\n  - rule: open-to-the-world\n    kind: "aws:x:ListY:Y"\n    when: "a thing"\n'
        "blind: []\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError):
        urgent.read_rules(path)


# --------------------------------------------------------------- billing-no-owner


def test_billing_with_no_owner_at_all_is_a_finding() -> None:
    item = billing()
    findings = find([item])
    assert rules_of(findings, item) == ["billing-no-owner"]


def test_a_record_that_gives_only_the_name_is_no_owner() -> None:
    # T139: the record is of something else of that name
    item = billing(record_ref="meta-state/storage.yaml storages.scratch (named)")
    assert rules_of(find([item]), item) == ["billing-no-owner"]


@pytest.mark.parametrize(
    "present", ["mark", "creator", "parent", "record", "declaration", "list entry"]
)
def test_billing_with_any_owner_is_no_finding(present: str) -> None:
    fields: dict[str, Any] = {}
    shared = None
    declared: tuple[str, ...] = ()
    if present == "mark":
        fields["marks"] = {"team": "example-team"}
    elif present == "creator":
        fields["creator"] = "example-builder"
    elif present == "parent":
        fields["belongs_to"] = f"{AWS}/us-east-2/aws:ec2:DescribeInstances:Instances/i-0abc"
    elif present == "record":
        fields["record_ref"] = "meta-state/lineage.yaml builds[0].build_id (used)"
    elif present == "declaration":
        declared = ("vol-0aaaaaaaaaaaaaaa1",)
    else:
        shared = classify.Shared(
            version=1,
            shared=[
                classify.Entry(
                    kind="shared", ref="s-0001", why="w", on=datetime.date(2026, 12, 12),
                    line=3, fields={"match": {"id": "vol-0aaaaaaaaaaaaaaa1"}},
                )
            ],
        )  # fmt: skip
    item = billing(**fields)
    assert rules_of(find([item], shared=shared, declared=declared), item) == []


@pytest.mark.parametrize("bills", ["unknown", "no"])
def test_what_is_not_known_to_bill_is_no_billing_finding(bills: str) -> None:
    item = billing(bills=bills)
    assert rules_of(find([item]), item) == []


def test_marks_not_readable_are_not_no_mark() -> None:
    item = billing(marks="not readable")
    assert rules_of(find([item]), item) == []


# -------------------------------------------------------------- open-to-the-world


def sg_rule(identifier: str, **other: Any) -> dict[str, Any]:
    return resource(AWS, "us-east-2", SG_RULES, identifier, bills="no", marks={"o": "x"},
                    other=other)  # fmt: skip


def role(document: Any, identifier: str = "example-role") -> dict[str, Any]:
    return resource(
        AWS, "global", ROLES, f"arn:aws:iam::{ACCOUNT_ID}:role/{identifier}", bills="no",
        marks={"o": "x"}, other={"AssumeRolePolicyDocument": document},
    )  # fmt: skip


def anyone(principal: Any, *, condition: bool = False) -> dict[str, Any]:
    statement: dict[str, Any] = {
        "Effect": "Allow",
        "Principal": principal,
        "Action": "sts:AssumeRole",
    }
    if condition:
        statement["Condition"] = {"StringEquals": {"sts:ExternalId": "example"}}
    return {"Version": "2012-10-17", "Statement": [statement]}


OPEN: dict[str, dict[str, Any]] = {
    "an ingress rule from every v4 address": sg_rule(
        "sgr-01", IsEgress=False, CidrIpv4=EVERY_V4
    ),
    "an ingress rule from every v6 address": sg_rule(
        "sgr-02", IsEgress=False, CidrIpv6=EVERY_V6
    ),
    "a security group admitting every address": resource(
        AWS, "us-east-2", SGS, "sg-01", bills="no", marks={"o": "x"},
        other={"IpPermissions": [{"IpRanges": [{"CidrIp": EVERY_V4}], "Ipv6Ranges": []}]},
    ),
    "a firewall rule admitting every address": resource(
        GCP, "global", FIREWALLS, "fw-01", bills="no", marks={"o": "x"},
        other={"direction": "INGRESS", "sourceRanges": [EVERY_V4]},
    ),
    "a machine image marked public": resource(
        AWS, "us-east-2", IMAGES, "ami-01", bills="no", marks={"o": "x"},
        other={"Public": True},
    ),
    "a database marked publicly accessible": resource(
        AWS, "us-east-2", DB_INSTANCES, "db-01", bills="no", marks={"o": "x"},
        other={"PubliclyAccessible": True},
    ),
    "a database cluster marked publicly accessible": resource(
        AWS, "us-east-2", DB_CLUSTERS, "cluster-01", bills="no", marks={"o": "x"},
        other={"PubliclyAccessible": True},
    ),
    "a Cloud SQL instance open to every address": resource(
        GCP, "us-east1", SQL, "sql-01", bills="no", marks={"o": "x"},
        other={"settings": {"ipConfiguration": {"authorizedNetworks": [{"value": EVERY_V4}]}}},
    ),
    "a role anyone may assume": role(anyone("*")),
    "a role any AWS principal may assume": role(anyone({"AWS": "*"}), "example-role-2"),
    "a role anyone may assume, as the API writes it": role(
        urllib.parse.quote(json.dumps(anyone("*"))), "example-role-3"
    ),
}  # fmt: skip

CLOSED: dict[str, dict[str, Any]] = {
    "an egress rule to every address": sg_rule("sgr-11", IsEgress=True, CidrIpv4=EVERY_V4),
    "an ingress rule from one address": sg_rule("sgr-12", IsEgress=False, CidrIpv4=ONE_V4),
    "a firewall rule going out": resource(
        GCP, "global", FIREWALLS, "fw-11", bills="no", marks={"o": "x"},
        other={"direction": "EGRESS", "destinationRanges": [EVERY_V4]},
    ),
    "a firewall rule switched off": resource(
        GCP, "global", FIREWALLS, "fw-12", bills="no", marks={"o": "x"},
        other={"direction": "INGRESS", "sourceRanges": [EVERY_V4], "disabled": True},
    ),
    "a private machine image": resource(
        AWS, "us-east-2", IMAGES, "ami-11", bills="no", marks={"o": "x"},
        other={"Public": False},
    ),
    "a private database": resource(
        AWS, "us-east-2", DB_INSTANCES, "db-11", bills="no", marks={"o": "x"},
        other={"PubliclyAccessible": False},
    ),
    "a role one account may assume": role(
        anyone({"AWS": f"arn:aws:iam::{ACCOUNT_ID}:root"}), "example-role-11"
    ),
    "a role anyone may assume under a condition": role(
        anyone("*", condition=True), "example-role-12"
    ),
    "a volume, whatever it holds": resource(
        AWS, "us-east-2", VOLUMES, "vol-11", bills="no", marks={"o": "x"},
        other={"Public": True, "PubliclyAccessible": True},
    ),
}  # fmt: skip


@pytest.mark.parametrize("case", sorted(OPEN))
def test_what_admits_everyone_is_a_finding(case: str) -> None:
    item = OPEN[case]
    findings = find([item])
    assert rules_of(findings, item) == ["open-to-the-world"]
    (found,) = findings
    assert found["found_in"] == TAKE and found["decision"] is None
    assert isinstance(found["detail"], str) and found["detail"]


@pytest.mark.parametrize("case", sorted(CLOSED))
def test_what_does_not_admit_everyone_is_no_finding(case: str) -> None:
    item = CLOSED[case]
    assert rules_of(find([item]), item) == []


# ----------------------------------------------------------- decisions, the file


def _urgent_decision(item: Mapping[str, Any], rule: str) -> Any:
    entry = classify.Entry(
        kind="urgent", ref="g-0001", why="w", on=datetime.date(2026, 12, 12),
        line=3, fields={"resource": item["key"], "rule": rule, "decision": "noted"},
    )  # fmt: skip
    return classify.Decisions(
        version=1, settings=classify.Settings(), allow=[], unread=[], place=[], confirm=[],
        urgent=[entry],
    )  # fmt: skip


def test_a_finding_counts_until_a_decision_about_it_is_recorded() -> None:
    open_rule = OPEN["an ingress rule from every v4 address"]
    unowned = billing()
    findings = find([open_rule, unowned])
    assert urgent.counted(findings) == 2
    decided = find([open_rule, unowned], decisions=_urgent_decision(open_rule, "open-to-the-world"))
    by_resource = {f["resource"]: f for f in decided}
    assert by_resource[open_rule["key"]]["decision"] == "g-0001"
    assert by_resource[unowned["key"]]["decision"] is None
    assert urgent.counted(decided) == 1
    # a decision about the other rule decides nothing here
    other = find([open_rule], decisions=_urgent_decision(open_rule, "billing-no-owner"))
    assert urgent.counted(other) == 1


def _classed(item: Mapping[str, Any], cls: str | None, status: str = "settled") -> dict[str, Any]:
    return {"resource": item["key"], "class": cls, "status": status}


def test_a_finding_on_what_is_not_this_configurations_is_kept_and_not_counted() -> None:
    # FR-010 as amended on 2026-12-16: "N counts ... only the findings on a resource
    # that is this configuration's (recorded, foundation or unrecorded), is "shared,
    # kept", or is not yet classified; a finding on a resource that is "not this
    # configuration's" is in the same file, marked as such, and asks for nothing"
    open_rule = OPEN["an ingress rule from every v4 address"]
    unowned = billing()
    for cls in (
        "this configuration's, recorded",
        "this configuration's foundation, kept",
        "this configuration's, unrecorded",
        "shared, kept",
    ):
        findings = urgent.mark(find([open_rule, unowned]), [_classed(open_rule, cls)])
        assert [f["asks"] for f in findings] == [True, True]  # the other has no row yet
        assert urgent.counted(findings) == 2
    theirs = urgent.mark(
        find([open_rule, unowned]),
        [_classed(open_rule, "not this configuration's"), _classed(unowned, None, "proposed")],
    )
    by_resource = {f["resource"]: f for f in theirs}
    assert by_resource[open_rule["key"]]["asks"] is False  # kept, marked
    assert by_resource[unowned["key"]]["asks"] is True  # not yet classified
    assert urgent.counted(theirs) == 1
    # a class that is only proposed, or held unconfirmed, has settled nothing
    held = urgent.mark(find([open_rule]), [_classed(open_rule, None, "unconfirmed")])
    assert urgent.counted(held) == 1
    # the unread marks of a classification are no resource's row
    mixed = urgent.mark(find([open_rule]), [{"unread": 0, "ref": None, "asks": True}])
    assert urgent.counted(mixed) == 1
    document = urgent.document(TAKE, theirs, urgent.read_rules())
    assert [f["asks"] for f in document["findings"]] == [f["asks"] for f in theirs]


def test_a_finding_written_before_the_amendment_asks() -> None:
    findings = find([OPEN["an ingress rule from every v4 address"]])
    assert "asks" not in findings[0] and urgent.counted(findings) == 1


def test_urgent_json_holds_the_findings_the_rules_and_what_they_cannot_see() -> None:
    table = urgent.read_rules()
    findings = find([OPEN["an ingress rule from every v4 address"], billing()])
    document = urgent.document(TAKE, findings, table)
    assert document["take"] == TAKE
    assert len(document["findings"]) == 2
    for found in document["findings"]:
        assert set(found) == {"resource", "rule", "detail", "found_in", "decision"}
    assert [r["rule"] for r in document["rules"]] == [r["rule"] for r in table.rules]
    assert document["blind"] == table.blind


def test_the_script_does_nothing_about_the_resource() -> None:
    item = OPEN["an ingress rule from every v4 address"]
    before = json.dumps(item, sort_keys=True)
    find([item])
    assert json.dumps(item, sort_keys=True) == before
