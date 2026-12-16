"""The catalogue's derivation (specification 002, task T013).

Research R2 and R3; contracts/catalogue.md; FR-001, FR-002; decision D2; decision C4 of
the analysis; finding C6; reading G. Every case runs over T008's small models
(``fixtures/models/``: two botocore services, a small Service Authorization Reference,
and API descriptions) and tables written here; nothing reads the network.

What these cases ask of ``account_inventory.catalogue`` (T020):

- ``catalogue.Sources(botocore_data=..., discovery=..., reference=..., data=...)``:
  where the inputs are. ``botocore_data`` is laid out as botocore's ``data``
  directory; ``discovery`` holds API descriptions named ``<api>.<version>.json``;
  ``reference`` is the Service Authorization Reference laid out as
  ``fixtures/models/reference/`` (``index.json``, ``mapping.json``, one document for
  each service), or None; ``data`` holds the tables (``aws-overrides.yaml``,
  ``gcp-overrides.yaml``, ``would-bill.yaml``, ``not-a-listing.yaml``) and the two
  committed catalogues.
- ``catalogue.derive_aws(sources)`` and ``catalogue.derive_gcp(sources)``: the
  entries, each a mapping with the keys of contracts/catalogue.md "An entry of a
  catalogue". A table line that breaks a rule raises ``ValueError``.
- ``catalogue.build(sources)`` writes ``aws-catalogue.json`` and
  ``gcp-catalogue.json`` into ``sources.data``.
- ``catalogue.verify(sources, offline=...)`` gives the names of the committed files
  that differ from a new derivation, none when they match; offline it reads no
  reference.
- ``catalogue.pinned_sources()`` gives the pinned packages' sources; the subcommand
  ``catalogue`` of ``cli.main`` asks it for them when it runs.

The table ``not-a-listing.yaml`` is written here as a list of lines, each with
``call`` and ``why``: the design files give its lines a reason and name no keys.
"""

from __future__ import annotations

import json
import os
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

import botocore.session
import pytest

from account_inventory import catalogue, cli, sender_aws
from tests.conftest import MODELS, git, store_of

READ_ON = "2026-12-12"
SOURCE = "https://docs.example.invalid/reference"

AWS_OVERRIDES = f"""- call: "aws:widgets:DescribeWidgetHistory"
  answer_kind: history
  why: "it lists a history of events, not things that stand"
  source: "{SOURCE}/widgets/DescribeWidgetHistory"
  read_on: {READ_ON}
- call: "aws:widgets:ListWidgetsByOwner"
  answer_kind: scoped
  parameters: {{Owner: "self"}}
  why: "with no owner it lists every public widget in the region"
  source: "{SOURCE}/widgets/ListWidgetsByOwner"
  read_on: {READ_ON}
"""

WOULD_BILL = f"""bills:
  - call: "aws:widgets:ListPricedWidgets"
    price: "$0.01 for each request"
    source: "{SOURCE}/widgets/pricing"
    read_on: {READ_ON}
not_priced: []
"""

NOT_A_LISTING_WHY = "it makes up a registration code; it lists nothing"
NOT_A_LISTING = f"""- call: "aws:widgets:GetWidgetRegistrationCode"
  why: "{NOT_A_LISTING_WHY}"
"""

W = "aws:widgets:"
G = "aws:gizmos:"

AWS_IDS = {
    W + "DescribeGadgets",
    W + "DescribeWidgetHistory",
    W + "GetWidgetRegistrationCode",
    W + "GetWidgetSettings",
    W + "GetWidgetToken",
    W + "ListOrphans",
    W + "ListPricedWidgets",
    W + "ListWidgetGrants",
    W + "ListWidgetSecrets",
    W + "ListWidgetTags",
    W + "ListWidgets",
    W + "ListWidgetsByOwner",
    W + "ListWidgetsMixed",
    W + "ListWidgetsMulti",
    G + "DescribeGizmoEvents",
    G + "GetGizmoAccount",
    G + "ListGizmos",
}

SEND = {
    W + "ListWidgets": "yes",
    W + "DescribeGadgets": "yes",
    W + "ListWidgetsMulti": "yes",
    W + "ListWidgetSecrets": "yes",
    W + "GetWidgetSettings": "yes",
    W + "DescribeWidgetHistory": "yes",
    W + "ListWidgetsByOwner": "yes",
    G + "DescribeGizmoEvents": "yes",
    G + "ListGizmos": "yes",
    G + "GetGizmoAccount": "not-proven",
    W + "ListOrphans": "not-proven",
    W + "ListPricedWidgets": "would-bill",
    W + "GetWidgetRegistrationCode": "excluded",
    W + "GetWidgetToken": "excluded",
    W + "ListWidgetGrants": "excluded",
    W + "ListWidgetTags": "excluded",
    W + "ListWidgetsMixed": "excluded",
}

GCP_IDS = {
    "gcp:widgets.v1:widgets.projects.locations.list",
    "gcp:widgets.v1:widgets.projects.locations.widgets.list",
    "gcp:widgets.v2:widgets.projects.locations.list",
    "gcp:widgets.v2:widgets.projects.locations.widgets.list",
    "gcp:gadgets.v1beta2:gadgets.projects.gadgets.list",
    "gcp:machines.v1:machines.instances.aggregatedList",
    "gcp:machines.v1:machines.subnetworks.list",
    "gcp:machines.v1:machines.firewalls.list",
    "gcp:boxes.v1:boxes.buckets.list",
}

ENTRY_KEYS = {"id", "scope", "proof", "send", "answer_kind", "items_at", "paging", "sensitive"}
SCOPES = {"global", "regional", "zonal", "location"}
PAGING = {"model", "token", "none"}
ANSWER_KINDS = {"resources", "scoped", "offerings", "history", "view", "caller", "tags", "setting"}


# ------------------------------------------------------------------------ helpers


def write_tables(
    data: Path,
    *,
    aws_overrides: str = AWS_OVERRIDES,
    gcp_overrides: str = "[]\n",
    would_bill: str = WOULD_BILL,
    not_a_listing: str = NOT_A_LISTING,
) -> Path:
    data.mkdir(parents=True, exist_ok=True)
    for name, text in (
        ("aws-overrides.yaml", aws_overrides),
        ("gcp-overrides.yaml", gcp_overrides),
        ("would-bill.yaml", would_bill),
        ("not-a-listing.yaml", not_a_listing),
    ):
        (data / name).write_text(text, encoding="utf-8")
    return data


def sources_for(data: Path, *, reference: Path | None = MODELS / "reference") -> Any:
    return catalogue.Sources(
        botocore_data=MODELS / "botocore",
        discovery=MODELS / "discovery",
        reference=reference,
        data=data,
    )


@pytest.fixture
def data(tmp_path: Path) -> Path:
    return write_tables(tmp_path / "data")


@pytest.fixture
def aws(data: Path) -> dict[str, dict[str, Any]]:
    return {entry["id"]: entry for entry in catalogue.derive_aws(sources_for(data))}


@pytest.fixture
def gcp(data: Path) -> dict[str, dict[str, Any]]:
    return {entry["id"]: entry for entry in catalogue.derive_gcp(sources_for(data))}


def run_cli(
    argv: list[str],
    cwd: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[int, str, str]:
    monkeypatch.chdir(cwd)
    capsys.readouterr()
    try:
        code = cli.main(argv)
    except SystemExit as stop:
        code = stop.code
    captured = capsys.readouterr()
    code = 0 if code is None else code
    assert isinstance(code, int)
    return code, captured.out, captured.err


@pytest.fixture(autouse=True)
def _outside_ci(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("CI", "GITHUB_ACTIONS"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.resolve()))
    monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:9")
    monkeypatch.setenv("HTTP_PROXY", "http://127.0.0.1:9")


# ------------------------------------------------------------------ AWS: the rule


def test_aws_an_operation_named_as_a_reading_that_needs_no_input_is_in(
    aws: dict[str, dict[str, Any]],
) -> None:
    assert set(aws) == AWS_IDS
    assert W + "CreateWidget" not in aws, "its name does not start with List, Describe or Get"
    assert W + "GetWidget" not in aws, "its input has a required member"


@pytest.mark.parametrize(("call", "send"), sorted(SEND.items()))
def test_aws_send_by_the_reference_and_the_tables(
    aws: dict[str, dict[str, Any]], call: str, send: str
) -> None:
    assert aws[call]["send"] == send


def test_aws_the_proof_names_the_actions_and_their_level(
    aws: dict[str, dict[str, Any]],
) -> None:
    assert aws[W + "ListWidgets"]["proof"] == {"actions": ["widgets:ListWidgets"], "level": "List"}
    assert aws[W + "DescribeGadgets"]["proof"] == {
        "actions": ["widgets:DescribeGadgets"],
        "level": "Read",
    }
    multi = aws[W + "ListWidgetsMulti"]["proof"]
    assert set(multi["actions"]) == {"widgets:ListWidgets", "widgets:ReadWidgetDetails"}
    assert multi["level"] in ("List", "Read")


def test_aws_with_no_operation_mapping_the_same_name_under_the_prefix_is_used(
    aws: dict[str, dict[str, Any]],
) -> None:
    # mapping.json gives the prefix `gizmo` for the SDK name `gizmos`.
    assert aws[G + "ListGizmos"]["proof"] == {"actions": ["gizmo:ListGizmos"], "level": "List"}
    assert aws[G + "DescribeGizmoEvents"]["proof"] == {
        "actions": ["gizmo:DescribeGizmoEvents"],
        "level": "Read",
    }
    assert aws[G + "GetGizmoAccount"]["send"] == "not-proven"


def _action_line(call: str, action: str) -> str:
    return (
        f"- call: {json.dumps(call)}\n"
        f"  action: {json.dumps(action)}\n"
        '  why: "the reference names its action otherwise"\n'
        f"  source: {json.dumps(SOURCE)}\n"
        f"  read_on: {READ_ON}\n"
    )


@pytest.mark.parametrize(
    ("action", "send", "level"),
    [
        ("gizmo:DescribeGizmoEvents", "yes", "Read"),
        ("gizmo:DeleteGizmo", "excluded", "Write"),
    ],
)
def test_aws_an_override_action_maps_a_call_the_reference_does_not(
    tmp_path: Path, action: str, send: str, level: str
) -> None:
    # `gizmo` has no operation mapping and no action named `GetGizmoAccount`: with no
    # line the call is not-proven; an override's `action` maps it (contracts/catalogue.md,
    # `not-proven`: "the reference has no action for it, and no override maps one").
    data = write_tables(
        tmp_path / "data", aws_overrides=AWS_OVERRIDES + _action_line(G + "GetGizmoAccount", action)
    )
    entries = {e["id"]: e for e in catalogue.derive_aws(sources_for(data))}
    assert entries[G + "GetGizmoAccount"]["proof"] == {"actions": [action], "level": level}
    assert entries[G + "GetGizmoAccount"]["send"] == send


def test_aws_excluded_names_the_not_a_listing_reason(aws: dict[str, dict[str, Any]]) -> None:
    assert NOT_A_LISTING_WHY in json.dumps(aws[W + "GetWidgetRegistrationCode"])


def test_aws_answer_kinds(aws: dict[str, dict[str, Any]]) -> None:
    assert aws[W + "ListWidgets"]["answer_kind"] == "resources"
    assert aws[W + "DescribeWidgetHistory"]["answer_kind"] == "history"
    scoped = aws[W + "ListWidgetsByOwner"]
    assert scoped["answer_kind"] == "scoped"
    assert "Owner" in json.dumps(scoped["parameters"]) and "self" in json.dumps(
        scoped["parameters"]
    )
    # No top-level list in the answer: a setting, by rule, with no line.
    assert aws[W + "GetWidgetSettings"]["answer_kind"] == "setting"
    assert all(entry["answer_kind"] in ANSWER_KINDS for entry in aws.values())


def test_aws_every_entry_carries_the_contracts_keys(aws: dict[str, dict[str, Any]]) -> None:
    for call, entry in aws.items():
        assert ENTRY_KEYS <= set(entry), call
        assert entry["scope"] in SCOPES, call
        assert entry["paging"] in PAGING, call
        assert isinstance(entry["sensitive"], bool), call
        if entry["send"] == "yes":
            assert entry["proof"]["level"] in ("List", "Read"), call


def test_aws_scope_paging_items_and_sensitive(aws: dict[str, dict[str, Any]]) -> None:
    assert aws[W + "ListWidgets"]["scope"] == "regional"
    assert aws[G + "ListGizmos"]["scope"] == "global"
    assert aws[W + "ListWidgets"]["paging"] == "model"
    assert aws[W + "DescribeGadgets"]["paging"] == "token"
    assert aws[W + "GetWidgetSettings"]["paging"] == "none"
    assert aws[W + "ListWidgets"]["items_at"] == "Widgets"
    assert aws[W + "DescribeGadgets"]["items_at"] == "Gadgets"
    assert aws[W + "ListWidgetSecrets"]["sensitive"] is True
    assert aws[W + "ListWidgets"]["sensitive"] is False


# --------------------------------------------------------------- AWS: the overrides


def _line(call: str, kind: str, *, drop: str = "") -> str:
    fields = {
        "call": json.dumps(call),
        "answer_kind": kind,
        "why": '"a synthetic reason"',
        "source": json.dumps(SOURCE),
        "read_on": READ_ON,
    }
    lines = [f"{k}: {v}" for k, v in fields.items() if k != drop]
    return "- " + "\n  ".join(lines) + "\n"


@pytest.mark.parametrize("missing", ["why", "source", "read_on"])
def test_an_override_line_without_why_source_or_read_on_is_refused(
    tmp_path: Path, missing: str
) -> None:
    data = write_tables(
        tmp_path / "data", aws_overrides=_line(W + "DescribeWidgetHistory", "history", drop=missing)
    )
    with pytest.raises(ValueError):
        catalogue.derive_aws(sources_for(data))


@pytest.mark.parametrize(
    ("call", "kind"),
    [
        (W + "ListWidgets", "resources"),
        (W + "GetWidgetSettings", "setting"),
        (W + "ListWidgets", "tags"),
        (W + "ListWidgets", "everything"),
    ],
)
def test_an_override_line_with_an_answer_kind_it_may_not_write_is_refused(
    tmp_path: Path, call: str, kind: str
) -> None:
    # `resources` and `setting` are the default and the rule, never written; `tags` is
    # `tag:GetResources`'s alone (decision C4).
    data = write_tables(tmp_path / "data", aws_overrides=_line(call, kind))
    with pytest.raises(ValueError):
        catalogue.derive_aws(sources_for(data))


@pytest.mark.parametrize("kind", ["offerings", "view", "caller"])
def test_an_override_line_gives_its_answer_kind(tmp_path: Path, kind: str) -> None:
    data = write_tables(tmp_path / "data", aws_overrides=_line(W + "ListWidgets", kind))
    entries = {e["id"]: e for e in catalogue.derive_aws(sources_for(data))}
    assert entries[W + "ListWidgets"]["answer_kind"] == kind


# --------------------------------------------------------------- Google Cloud: the rule


def test_gcp_a_list_method_that_needs_only_the_project_and_one_location_is_in(
    gcp: dict[str, dict[str, Any]],
) -> None:
    assert set(gcp) == GCP_IDS


def test_gcp_a_required_project_query_parameter_is_the_project(
    gcp: dict[str, dict[str, Any]],
) -> None:
    # The operator's decision A of 2026-12-12: `project` as a required query
    # parameter is the project (Cloud Storage's bucket list), not an input.
    assert gcp["gcp:boxes.v1:boxes.buckets.list"]["scope"] == "global"


@pytest.mark.parametrize(
    ("left_out", "because"),
    [
        ("gcp:widgets.v1:widgets.projects.locations.reports.list", "a required query parameter"),
        ("gcp:boxes.v1:boxes.objects.list", "a required query parameter beyond the project"),
        ("gcp:widgets.v1:widgets.projects.locations.exports.list", "its HTTP method is POST"),
        ("gcp:widgets.v1:widgets.projects.locations.jobs.search", "it is not named list"),
        ("gcp:widgets.v1:widgets.projects.locations.widgets.parts.list", "a path beyond one"),
        ("gcp:widgets.v1beta1:widgets.projects.locations.previews.list", "only in a beta"),
        ("gcp:widgets.preview:widgets.projects.locations.previews.list", "no stable version"),
        ("gcp:widgets.preview:widgets.projects.locations.list", "no stable version"),
        ("gcp:gadgets.v1beta1:gadgets.projects.gadgets.list", "not the newest beta"),
        ("gcp:machines.v1:machines.instances.list", "aggregatedList is wider"),
        ("gcp:machines.v1:machines.instances.get", "it is not named list"),
    ],
)
def test_gcp_what_the_rule_leaves_out(
    gcp: dict[str, dict[str, Any]], left_out: str, because: str
) -> None:
    assert left_out not in gcp, because


def test_gcp_every_entry_carries_the_contracts_keys(gcp: dict[str, dict[str, Any]]) -> None:
    for method, entry in gcp.items():
        assert ENTRY_KEYS <= set(entry), method
        assert entry["scope"] in SCOPES, method
        assert entry["paging"] in PAGING, method
        assert entry["send"] == "yes", method
        assert entry["answer_kind"] == "resources", method
        assert "GET" in json.dumps(entry["proof"]), method


def test_gcp_scopes(gcp: dict[str, dict[str, Any]]) -> None:
    assert gcp["gcp:machines.v1:machines.firewalls.list"]["scope"] == "global"
    assert gcp["gcp:machines.v1:machines.subnetworks.list"]["scope"] == "regional"
    assert gcp["gcp:widgets.v1:widgets.projects.locations.widgets.list"]["scope"] == "location"


# ------------------------------------------- Google Cloud: a call's one location (T114)

WIDGETS = "gcp:widgets.v1:widgets.projects.locations.widgets.list"


def _location_line(call: str, location: Any = "global") -> str:
    return (
        f"- call: {json.dumps(call)}\n"
        f"  location: {json.dumps(location)}\n"
        '  why: "a synthetic reason"\n'
        f"  source: {json.dumps(SOURCE)}\n"
        f"  read_on: {READ_ON}\n"
    )


def test_gcp_an_override_names_the_one_location_a_call_is_sent_to(tmp_path: Path) -> None:
    # T114: an API that refuses the location wildcard and has one location alone
    data = write_tables(tmp_path / "data", gcp_overrides=_location_line(WIDGETS))
    entries = {e["id"]: e for e in catalogue.derive_gcp(sources_for(data))}
    assert entries[WIDGETS]["location"] == "global"
    assert entries[WIDGETS]["scope"] == "location"
    assert entries[WIDGETS]["answer_kind"] == "resources"
    others = [call for call, entry in entries.items() if call != WIDGETS and "location" in entry]
    assert others == []


@pytest.mark.parametrize(
    ("call", "location", "because"),
    [
        ("gcp:machines.v1:machines.firewalls.list", "global", "the call takes no location"),
        ("gcp:machines.v1:machines.subnetworks.list", "global", "the call takes a region"),
        (WIDGETS, "-", "the wildcard is not a location"),
        (WIDGETS, "", "no location is written"),
        (WIDGETS, 7, "not a written text"),
        (WIDGETS, "us east", "not one location's name"),
    ],
)
def test_gcp_a_location_that_cannot_hold_is_refused(
    tmp_path: Path, call: str, location: Any, because: str
) -> None:
    data = write_tables(tmp_path / "data", gcp_overrides=_location_line(call, location))
    with pytest.raises(ValueError):
        catalogue.derive_gcp(sources_for(data))


def test_a_location_is_for_google_cloud_alone(tmp_path: Path) -> None:
    line = _location_line(W + "ListWidgets")
    data = write_tables(tmp_path / "data", aws_overrides=line)
    with pytest.raises(ValueError):
        catalogue.derive_aws(sources_for(data))


# The calls the walk found refused with the wildcard and answering at `global`.
ONLY_GLOBAL = {
    "gcp:dataplex.v1:dataplex.projects.locations.dataDomains.list",
    "gcp:iam.v1:iam.projects.locations.oauthClients.list",
    "gcp:iam.v1:iam.projects.locations.workloadIdentityPools.list",
    "gcp:logging.v2:logging.projects.locations.logScopes.list",
    "gcp:networkmanagement.v1:networkmanagement.projects.locations.networkMonitoringProviders.list",
}


def test_the_calls_whose_api_has_only_the_location_global_are_sent_there() -> None:
    # T114: the workload identity pools, a kind this configuration uses, were among
    # them, and the take did not see the project's pools
    committed = (COMMITTED / "gcp-catalogue.json").read_text(encoding="utf-8")
    entries = {str(e["id"]): e for e in json.loads(committed)}
    assert {call for call, entry in entries.items() if "location" in entry} == ONLY_GLOBAL
    for call in ONLY_GLOBAL:
        assert entries[call]["location"] == "global", call
        assert entries[call]["scope"] == "location", call
        assert entries[call]["send"] == "yes", call


# --------------------------------------------------------- build, verify, same bytes


def test_the_derivation_gives_the_same_bytes_twice(tmp_path: Path) -> None:
    built = []
    for name in ("one", "two"):
        data = write_tables(tmp_path / name)
        catalogue.build(sources_for(data))
        built.append(
            {f: (data / f).read_bytes() for f in ("aws-catalogue.json", "gcp-catalogue.json")}
        )
    assert built[0] == built[1]
    data = tmp_path / "one"
    assert catalogue.derive_aws(sources_for(data)) == catalogue.derive_aws(sources_for(data))
    assert catalogue.derive_gcp(sources_for(data)) == catalogue.derive_gcp(sources_for(data))


def test_verify_offline_matches_what_build_wrote_without_the_reference(
    data: Path, tmp_path: Path
) -> None:
    catalogue.build(sources_for(data))
    nowhere = tmp_path / "no-reference"
    assert catalogue.verify(sources_for(data, reference=nowhere), offline=True) == []
    assert catalogue.verify(sources_for(data, reference=None), offline=True) == []
    assert catalogue.verify(sources_for(data), offline=False) == []


def _alter(path: Path) -> None:
    """Change one committed file by one entry's field."""
    entries = json.loads(path.read_text(encoding="utf-8"))
    rows = entries if isinstance(entries, list) else next(iter(entries.values()))
    rows[0]["answer_kind"] = "offerings" if rows[0]["answer_kind"] != "offerings" else "view"
    path.write_text(json.dumps(entries, indent=2, sort_keys=True) + "\n", encoding="utf-8")


@pytest.mark.parametrize("name", ["aws-catalogue.json", "gcp-catalogue.json"])
def test_verify_names_the_committed_file_that_differs(data: Path, name: str) -> None:
    catalogue.build(sources_for(data))
    _alter(data / name)
    assert catalogue.verify(sources_for(data, reference=None), offline=True) == [name]


def test_the_subcommand_prints_matches(
    data: Path,
    checkout: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    catalogue.build(sources_for(data))
    monkeypatch.setattr(catalogue, "pinned_sources", lambda: sources_for(data))
    code, out, err = run_cli(["catalogue", "verify", "--offline"], checkout, capsys, monkeypatch)
    assert (code, out, err) == (0, "", "catalogue: matches\n")


def test_the_subcommand_prints_differs_and_exits_1(
    data: Path,
    checkout: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    catalogue.build(sources_for(data))
    _alter(data / "aws-catalogue.json")
    monkeypatch.setattr(catalogue, "pinned_sources", lambda: sources_for(data))
    code, out, err = run_cli(["catalogue", "verify", "--offline"], checkout, capsys, monkeypatch)
    assert code == 1
    assert out == ""
    lines = err.splitlines()
    assert len(lines) == 1
    assert lines[0].startswith("catalogue: differs: ")
    assert lines[0].endswith("aws-catalogue.json")


# ------------------------------------------------------ reading G: no store, no account


@pytest.mark.parametrize("where", ["plain directory", "store not ignored", "linked worktree"])
def test_the_subcommand_makes_none_of_the_stores_proofs(
    where: str,
    data: Path,
    tmp_path: Path,
    make_checkout: Callable[..., Path],
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    catalogue.build(sources_for(data))
    monkeypatch.setattr(catalogue, "pinned_sources", lambda: sources_for(data))
    if where == "plain directory":
        cwd = tmp_path / "plain"
        cwd.mkdir()
    elif where == "store not ignored":
        cwd = make_checkout(ignore_private=False)
    else:
        main = make_checkout()
        cwd = tmp_path / "linked"
        git(main, "worktree", "add", "-q", "-b", "elsewhere", str(cwd))
    code, out, err = run_cli(["catalogue", "verify", "--offline"], cwd, capsys, monkeypatch)
    assert (code, out, err) == (0, "", "catalogue: matches\n")
    assert not (cwd / "_private").exists()
    assert not store_of(cwd).exists()


def test_the_subcommand_refuses_in_ci(
    data: Path,
    checkout: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    catalogue.build(sources_for(data))
    monkeypatch.setattr(catalogue, "pinned_sources", lambda: sources_for(data))
    monkeypatch.setenv("CI", "true")
    code, out, err = run_cli(["catalogue", "verify", "--offline"], checkout, capsys, monkeypatch)
    assert (code, out, err) == (5, "", "refused: this is CI; the inventory is never taken in CI\n")


# ------------------------------------------------ would-bill: a line that names nothing


def _bills(*calls: str) -> str:
    lines = "".join(
        f'  - call: "{call}"\n'
        '    price: "$0.01 for each request"\n'
        f'    source: "{SOURCE}/pricing"\n'
        f"    read_on: {READ_ON}\n"
        for call in calls
    )
    return "bills:\n" + lines + "not_priced: []\n"


@pytest.mark.parametrize(
    ("call", "derive"),
    [
        (W + "ListNothingAtAll", "aws"),
        (W + "GetWidget", "aws"),  # its input has a required member: not in the catalogue
        ("gcp:widgets.v1:widgets.projects.locations.reports.list", "gcp"),  # left out by C6
        ("gcp:machines.v1:machines.instances.list", "gcp"),  # aggregatedList is kept instead
    ],
)
def test_a_bills_call_the_catalogue_does_not_hold_is_refused(
    tmp_path: Path, call: str, derive: str
) -> None:
    # As for the overrides and not-a-listing: a line that names no call of the
    # catalogue would hold nothing back, unseen.
    data = write_tables(tmp_path / "data", would_bill=_bills(W + "ListPricedWidgets", call))
    with pytest.raises(ValueError):
        if derive == "aws":
            catalogue.derive_aws(sources_for(data))
        else:
            catalogue.derive_gcp(sources_for(data))


def test_a_bills_line_for_a_whole_service_or_the_state_files_is_not_a_call(
    tmp_path: Path,
) -> None:
    data = write_tables(
        tmp_path / "data",
        would_bill=_bills(
            W + "ListPricedWidgets",
            "aws:widgets:*",
            "state-files",
            "gcp:machines.v1:machines.firewalls.list",
        ),
    )
    aws = {e["id"]: e for e in catalogue.derive_aws(sources_for(data))}
    gcp = {e["id"]: e for e in catalogue.derive_gcp(sources_for(data))}
    assert aws[W + "ListWidgets"]["send"] == "would-bill"
    assert gcp["gcp:machines.v1:machines.firewalls.list"]["send"] == "would-bill"


# ------------------------------------- T089: every catalogue service is priced or not

COMMITTED = catalogue.DATA


def _service(call: str) -> str:
    """A catalogue id's service, as `would-bill.yaml` names it: `aws:<service>` or
    `gcp:<api>.<version>`, the id before its last colon."""
    return call.rsplit(":", 1)[0]


def test_every_committed_catalogue_service_has_a_bills_entry_or_a_not_priced_line() -> None:
    # contracts/catalogue.md, "An entry of `would-bill.yaml`", Test; task T089. Offline,
    # over the committed tables; it fails until T021 writes the catalogues and T089
    # derives the rest of the list.
    import yaml

    table = yaml.safe_load((COMMITTED / "would-bill.yaml").read_text(encoding="utf-8"))
    catalogue.read_would_bill(COMMITTED / "would-bill.yaml")  # the table's own rules
    billed = {_service(line["call"]) for line in table["bills"] or [] if ":" in line["call"]}
    not_priced = {line["service"] for line in table["not_priced"] or []}
    missing: dict[str, list[str]] = {}
    for name in (catalogue.AWS_CATALOGUE, catalogue.GCP_CATALOGUE):
        path = COMMITTED / name
        assert path.is_file(), f"{name} is not committed yet (T021)"
        entries = json.loads(path.read_text(encoding="utf-8"))
        services = {_service(entry["id"]) for entry in entries}
        missing[name] = sorted(services - billed - not_priced)
    assert missing == {catalogue.AWS_CATALOGUE: [], catalogue.GCP_CATALOGUE: []}


# ------------------------------------------------ the committed catalogue (T105)

CREATES = re.compile(r"\bor creates\b|\bfirst time [^.]{0,60}\bis called\b", re.IGNORECASE)


def test_no_call_the_take_sends_creates_what_it_reads() -> None:
    # T105: `iot:DescribeEndpoint` "returns or creates" the account's endpoint, the
    # first call creating it; it is left out by name, and no call the committed
    # catalogue sends says, in the pinned botocore's own text, that it creates
    committed = (COMMITTED / "aws-catalogue.json").read_text(encoding="utf-8")
    entries = {str(e["id"]): e for e in json.loads(committed)}
    assert entries["aws:iot:DescribeEndpoint"]["send"] == "excluded"
    loader = botocore.session.get_session().get_component("data_loader")
    models: dict[str, Any] = {}
    creating = []
    for call, entry in entries.items():
        if entry.get("send") != "yes":
            continue
        _, service, operation = call.split(":", 2)
        if service not in models:
            models[service] = loader.load_service_model(service, "service-2")
        text = models[service]["operations"][operation].get("documentation", "")
        if CREATES.search(re.sub(r"<[^>]+>", " ", text)):
            creating.append(call)
    assert creating == []


def test_the_answers_the_same_twice_test_found_moving_are_views() -> None:
    # T108: six calls whose items follow other calls' resources, or change on every
    # take, were listed as resources; the same-twice test found them and each is a view
    committed = (COMMITTED / "aws-catalogue.json").read_text(encoding="utf-8")
    entries = {str(e["id"]): e for e in json.loads(committed)}
    for call in (
        "aws:autoscaling:DescribeAutoScalingInstances",
        "aws:config:GetComplianceSummaryByResourceType",
        "aws:ec2:DescribeInstanceImageMetadata",
        "aws:ec2:DescribeInstanceTopology",
        "aws:ec2:DescribeTags",
        "aws:resource-explorer-2:ListResources",
    ):
        assert entries[call]["answer_kind"] == "view", call
        assert entries[call]["lists_what"], call


def test_the_programs_visible_to_the_account_are_offerings() -> None:
    # T110: AWS added a trusted access program in every region between two takes;
    # the call lists what providers offer, not the account's resources
    committed = (COMMITTED / "aws-catalogue.json").read_text(encoding="utf-8")
    entries = {str(e["id"]): e for e in json.loads(committed)}
    assert entries["aws:bedrock:ListTrustedAccessPrograms"]["answer_kind"] == "offerings"


# T109: the kinds a take of the reference keyed by a digest of the whole item, as
# <call>:<list member>; a digest moves whenever any field of the item moves.
KEYED_BY_A_DIGEST = (
    "aws:securityhub:ListSecurityControlDefinitions:SecurityControlDefinitions",
    "aws:ec2:DescribeVpcEndpointServices:ServiceDetails",
    "aws:dms:DescribeOrderableReplicationInstances:OrderableReplicationInstances",
    "aws:opensearch:DescribePackages:PackageDetailsList",
    "aws:es:DescribePackages:PackageDetailsList",
    "aws:bedrock:ListFoundationModels:modelSummaries",
    "aws:bedrock:ListInferenceProfiles:inferenceProfileSummaries",
    "aws:config:DescribeComplianceByConfigRule:ComplianceByConfigRules",
    "aws:config:DescribeComplianceByResource:ComplianceByResources",
    "aws:codepipeline:ListActionTypes:actionTypes",
    "aws:ec2:DescribeIdFormat:Statuses",
    "aws:ec2:DescribeAggregateIdFormat:Statuses",
    "aws:sagemaker:ListModelMetadata:ModelMetadataSummaries",
    "aws:elb:DescribeLoadBalancerPolicies:PolicyDescriptions",
    "aws:codebuild:ListCuratedEnvironmentImages:platforms",
    "aws:inspector2:ListAccountPermissions:permissions",
    "aws:ec2:DescribeAccountAttributes:AccountAttributes",
    "aws:autoscaling:DescribeTags:Tags",
    "aws:invoicing:ListProcurementPortals:ProcurementPortals",
    "aws:autoscaling:DescribeNotificationConfigurations:NotificationConfigurations",
    "aws:ec2:DescribeIamInstanceProfileAssociations:IamInstanceProfileAssociations",
    "aws:emr:GetSystemTablesConfiguration:Configurations",
    "aws:athena:ListApplicationDPUSizes:ApplicationDPUSizes",
    "aws:bedrock:ListPromptRouters:promptRouterSummaries",
    "aws:ec2:DescribeInstanceCreditSpecifications:InstanceCreditSpecifications",
    "aws:xray:GetSamplingRules:SamplingRuleRecords",
    "aws:sagemaker:ListHubs:HubSummaries",
    "aws:redshift:DescribeAccountAttributes:AccountAttributes",
    "aws:lambda-microvms:ListManagedMicrovmImages:items",
    "aws:imagebuilder:ListImageScanFindingAggregations:responses",
    "aws:ec2:DescribeDhcpOptions:DhcpOptions",
    "aws:cloudtrail:ListPublicKeys:PublicKeyList",
    "aws:athena:ListSystemTableStatuses:Items",
    "aws:athena:ListDataCatalogs:DataCatalogsSummary",
    "aws:cloudformation:ListStacks:StackSummaries",
    "aws:backup:ListProtectedResources:Results",
    "aws:ec2:DescribePlacementGroups:PlacementGroups",
    "aws:sagemaker:ListArtifacts:ArtifactSummaries",
    "aws:resource-groups:ListGroups:GroupIdentifiers",
    "aws:sagemaker:ListTrialComponents:TrialComponentSummaries",
    "aws:ec2:DescribeVolumesModifications:VolumesModifications",
    "aws:ec2:DescribeTransitGatewayVpcAttachments:TransitGatewayVpcAttachments",
    "aws:ec2:DescribeTransitGatewayPeeringAttachments:TransitGatewayPeeringAttachments",
    "aws:backup:ListBackupVaults:BackupVaultList",
    "aws:backup:ListBackupPlans:BackupPlansList",
    "aws:taxsettings:ListTaxRegistrations:accountDetails",
    "aws:sagemaker:ListLineageGroups:LineageGroupSummaries",
    "aws:elb:DescribeLoadBalancers:LoadBalancerDescriptions",
    "aws:ec2:DescribeIpv6Pools:Ipv6Pools",
    "aws:cost-optimization-hub:ListEnrollmentStatuses:items",
    "aws:cloudformation:ListStackSets:Summaries",
    "aws:backup:ListBackupJobSummaries:BackupJobSummaries",
    "aws:autoscaling:DescribeScheduledActions:ScheduledUpdateGroupActions",
    "aws:acm:ListCertificates:CertificateSummaryList",
)
# The kinds left keyed by a digest: `identity` names a member of the item itself,
# and these items' identifiers are inside one (xray's RuleARN in SamplingRule;
# codepipeline's id is a structure of category, owner, provider and version).
STILL_A_DIGEST = frozenset(
    {
        "aws:xray:GetSamplingRules:SamplingRuleRecords",
        "aws:codepipeline:ListActionTypes:actionTypes",
    }
)


def test_no_kind_the_take_keyed_by_a_digest_still_is() -> None:
    # T109: each such kind is now a kind whose items are not resources, or its
    # items (the account's own, for a scoped call) have an identifier of their own:
    # an item built from the call's own output shape gets that member's value as
    # its identifier, never a digest
    committed = (COMMITTED / "aws-catalogue.json").read_text(encoding="utf-8")
    entries = {str(e["id"]): e for e in json.loads(committed)}
    session = botocore.session.get_session()
    for kind in KEYED_BY_A_DIGEST:
        cloud, service, operation, member = kind.split(":")
        entry = entries[f"{cloud}:{service}:{operation}"]
        if kind in STILL_A_DIGEST or entry["answer_kind"] not in ("resources", "scoped"):
            continue
        shape: Any = session.get_service_model(service).operation_model(operation).output_shape
        item = {name: f"value-of-{name}" for name in shape.members[member].member.members}
        identifier, flagged = sender_aws.identifier_of(item, member, entry.get("identity"), b"key")
        assert not flagged, kind
        assert identifier == item[entry["identity"]], kind
    assert len(KEYED_BY_A_DIGEST) == 54
