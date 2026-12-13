"""The fast tests' fixtures and helpers (specification 002, task T008).

Everything here is synthetic: no value comes from an account. Identifiers are the
placeholders 111122223333, 123456789012, example-project and
example-org/example-config; people are personas on example.invalid.

The helpers never import the package `account_inventory`: a test that uses them
checks the package against files written from the data model's field names
(data-model.md) and the store's layout (contracts/files.md), not against the
package's own idea of them.

- ``fixture_path``, ``load_json``, ``load_answers``: the files under fixtures/.
- ``make_checkout``: a scratch git checkout under ``tmp_path`` that sets its own git
  identity, holds the configuration tree and ignores ``_private``.
- ``write_take``: a synthetic take directory under a store.
- ``make_fake_gh``: a fake ``gh`` program for the CI guard (``INVENTORY_GH``).
- ``MARKER_NAME``, ``MARKER_ID``, ``MARKER_TAG``: three strings seeded into the
  synthetic resources and canned answers; no line on either stream may carry one.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import stat
import subprocess
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest
import yaml

# ----------------------------------------------------------------- where things are

FIXTURES = Path(__file__).resolve().parent / "fixtures"
TREE = FIXTURES / "tree"
STATE_FILES = FIXTURES / "state"
ANSWERS = FIXTURES / "answers"
MODELS = FIXTURES / "models"

# --------------------------------------------------------------- the placeholders

ACCOUNT_ID = "111122223333"  # the AWS account bootstrap.yaml and a runtime both name
EXAMPLE_ACCOUNT_ID = "123456789012"  # a runtime's account bootstrap.yaml does not name
OTHER_ACCOUNT_ID = EXAMPLE_ACCOUNT_ID  # a session signed in elsewhere
PROJECT_ID = "example-project"
PROJECT_NUMBER = "111111111111"  # bootstrap.yaml sections.gcp.project_number
OTHER_PROJECT_NUMBER = "222222222222"  # a consumer that is not this project
REPOSITORY = "example-org/example-config"
PROFILE = "example-profile"
STATE_BUCKET = "example-state-bucket"
PLACES = (f"aws:{ACCOUNT_ID}", f"gcp:{PROJECT_ID}")

# cfg/_config.yml's id, with a capital letter and a space, and the value the mark's
# rule gives for it (research R7); the expected value is the tests' oracle, the rule
# itself is the script's.
CONFIG_ID = "Example Config Tree"
MARK_VALUE = "example-config-tree"

PERSONA_NAME = "Pat Example"
PERSONA_EMAIL = "pat@example.invalid"

# The three marker strings of T012's leak test: a name, an identifier, a tag value.
MARKER_NAME = "marker-name-k7q2"
MARKER_ID = "vol-0feedfacecafe0001"
MARKER_TAG = "marker-tag-value-w4z8"
MARKERS = (MARKER_NAME, MARKER_ID, MARKER_TAG)

DEFAULT_TAKE_ID = "20261212T000000Z"

# ------------------------------------------------------------------ fixture files


def fixture_path(*parts: str) -> Path:
    """A path under fixtures/; fails when it does not exist."""
    path = FIXTURES.joinpath(*parts)
    if not path.exists():
        raise FileNotFoundError(f"no fixture {path.relative_to(FIXTURES)}")
    return path


def load_json(*parts: str) -> Any:
    """A JSON fixture, parsed."""
    return json.loads(fixture_path(*parts).read_text(encoding="utf-8"))


def load_answers(cloud: str, name: str) -> dict[str, Any]:
    """The canned answers of one file: ``load_answers("aws", "lists")["..."]``.

    AWS entries hold ``service``, ``operation``, ``region``, optional ``parameters``,
    and ``pages``: each ``{"response": ...}`` (botocore's parsed answer) or
    ``{"error": {"code", "message", "http_status"}}``, in the order they are given;
    ``repeat_last`` means the last is given to every further request, and
    ``body_file`` names the state file that is an object's body. Google entries
    hold ``api``, ``method``, ``url`` and ``pages`` of ``{"status", "body"}``.
    """
    data = load_json("answers", cloud, f"{name}.json")
    assert isinstance(data, dict)
    return data


def closed_table_answers() -> dict[str, Any]:
    """One canned answer for each row of contracts/catalogue.md's closed table,
    with the outcome and reason it gives; then the held, the held-while-probed and
    the retried answers, and answers the table does not hold."""
    data = load_json("answers", "closed-table.json")
    assert isinstance(data, dict)
    return data


def state_file_bytes(name: str) -> bytes:
    """A synthetic OpenTofu state file, as the bytes an S3 GetObject would give."""
    return fixture_path("state", name).read_bytes()


# --------------------------------------------------------- a scratch git checkout


def git_env() -> dict[str, str]:
    """An environment in which git reads neither the user's nor the system's
    configuration: no hook, signing or template of the machine reaches a scratch
    checkout."""
    env = dict(os.environ)
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env.pop("GIT_DIR", None)
    env.pop("GIT_WORK_TREE", None)
    return env


def git(root: Path, *args: str) -> str:
    """Run git in ``root`` under ``git_env``; its standard output."""
    done = subprocess.run(
        ["git", "-C", str(root), *args],
        env=git_env(),
        capture_output=True,
        text=True,
        check=True,
    )
    return done.stdout


def make_checkout_at(
    root: Path,
    *,
    ignore_private: bool = True,
    commit: bool = True,
    tree: Path = TREE,
) -> Path:
    """Copy the configuration tree to ``root`` and make it a git checkout of its
    own, with its own identity (a persona) and, unless ``ignore_private`` is false,
    a ``.gitignore`` that ignores ``_private`` as the release's does."""
    shutil.copytree(tree, root)
    if ignore_private:
        (root / ".gitignore").write_text("_private\n", encoding="utf-8")
    git(root, "init", "-q", "-b", "develop")
    git(root, "config", "user.name", PERSONA_NAME)
    git(root, "config", "user.email", PERSONA_EMAIL)
    git(root, "config", "commit.gpgsign", "false")
    if commit:
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", "the synthetic configuration tree")
    return root.resolve()


@pytest.fixture
def make_checkout(tmp_path: Path) -> Callable[..., Path]:
    """A factory: ``make_checkout(name="checkout", ignore_private=True, commit=True)``
    makes a scratch checkout under ``tmp_path`` and gives its root."""

    def make(name: str = "checkout", **kwargs: Any) -> Path:
        return make_checkout_at(tmp_path / name, **kwargs)

    return make


@pytest.fixture
def checkout(make_checkout: Callable[..., Path]) -> Path:
    """The default scratch checkout: the tree committed, ``_private`` ignored."""
    return make_checkout()


def store_of(root: Path) -> Path:
    """The store's path under a checkout's root (contracts/files.md)."""
    return root / "_private" / "account-inventory"


# --------------------------------------------------------- a synthetic take directory


def _digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def _iso(take_id: str, minutes: int = 0) -> str:
    """The take id ``YYYYMMDDTHHMMSSZ`` as an ISO time, ``minutes`` later."""
    hh, mm = int(take_id[9:11]), int(take_id[11:13]) + minutes
    hh, mm = hh + mm // 60, mm % 60
    return f"{take_id[0:4]}-{take_id[4:6]}-{take_id[6:8]}T{hh:02d}:{mm:02d}:{take_id[13:15]}Z"


def resource(
    place: str,
    region: str,
    kind: str,
    identifier: str,
    *,
    seen_by: Sequence[str] | str | None = None,
    name: str | None = None,
    marks: Mapping[str, str] | str | None = None,
    belongs_to: str | None = None,
    creator: str = "unknown",
    record_ref: str | None = None,
    bills: str = "unknown",
    created: str | None = None,
    other: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """One Resource line, by the data model's field names; ``key`` is
    ``<place>/<region>/<kind>/<identifier>``."""
    other_map = dict(other or {})
    call = ":".join(kind.split(":")[:3])
    return {
        "key": f"{place}/{region}/{kind}/{identifier}",
        "place": place,
        "region": region,
        "kind": kind,
        "identifier": identifier,
        "seen_by": seen_by if seen_by is not None else [call],
        "name": name,
        "marks": dict(marks) if isinstance(marks, Mapping) else (marks or {}),
        "belongs_to": belongs_to,
        "creator": creator,
        "record_ref": record_ref,
        "bills": bills,
        "created": created,
        "other": other_map,
        "other_digest": _digest(other_map),
    }


def synthetic_resources() -> list[dict[str, Any]]:
    """The default resources of a synthetic take; the first carries the three
    marker strings."""
    aws, gcp = PLACES
    instance = resource(
        aws,
        "us-east-2",
        "aws:ec2:DescribeInstances:Instances",
        "i-0123456789abcdef0",
        name="example-node",
        marks={"csis_config": MARK_VALUE, "Name": "example-node"},
        record_ref="meta-state/instance-state.yaml instances.example-node.current (made)",
        bills="yes",
        created="2026-12-02T00:00:00Z",
        other={"InstanceType": "t3.medium", "State": {"Name": "running"}},
    )
    return [
        resource(
            aws,
            "us-east-2",
            "aws:ec2:DescribeVolumes:Volumes",
            MARKER_ID,
            name=MARKER_NAME,
            marks={"Name": MARKER_NAME, "owner": MARKER_TAG},
            bills="yes",
            created="2026-12-01T00:00:00Z",
            other={"Size": 10, "State": "available", "VolumeType": "gp3"},
        ),
        resource(
            aws,
            "us-east-2",
            "aws:ec2:DescribeVolumes:Volumes",
            "vol-0123456789abcdef0",
            name="example-volume",
            marks={"csis_config": MARK_VALUE, "Name": "example-volume"},
            belongs_to=instance["key"],
            bills="yes",
            created="2026-12-01T00:00:00Z",
            other={"Size": 10, "State": "in-use", "VolumeType": "gp3"},
        ),
        instance,
        resource(
            aws,
            "global",
            "aws:s3:GetObject:state-file",
            f"arn:aws:s3:::{STATE_BUCKET}/statefiles/example/aws_ebs.tfstate",
            seen_by="state-file read",
            record_ref="meta-state/state-locations.yaml workspaces.aws-ebs (made)",
            bills="yes",
        ),
        resource(
            gcp,
            "us-east1-b",
            "gcp:compute.v1:compute.disks.aggregatedList:disks",
            "https://www.googleapis.com/compute/v1/projects/example-project/zones/us-east1-b/disks/example-disk",
            name="example-disk",
            marks={"csis_config": MARK_VALUE},
            bills="yes",
            created="2026-12-01T00:00:00Z",
            other={"sizeGb": "10", "status": "READY"},
        ),
    ]


def outcome(
    call: str,
    region: str,
    result: str,
    reason: str | None = None,
    *,
    cloud_said: str | None = None,
    pages: int = 0,
    items: int = 0,
    attempts: int = 1,
    retried_after_expiry: int = 0,
    started: str = "2026-12-12T00:00:01Z",
    ended: str = "2026-12-12T00:00:02Z",
) -> dict[str, Any]:
    """One Listing-call outcome line, by the data model's field names."""
    return {
        "call": call,
        "region": region,
        "outcome": result,
        "reason": reason,
        "cloud_said": cloud_said,
        "pages": pages,
        "items": items,
        "attempts": attempts,
        "retried_after_expiry": retried_after_expiry,
        "started": started,
        "ended": ended,
    }


def synthetic_calls() -> list[dict[str, Any]]:
    """The default outcomes: answered, answered and empty, would-bill and unread."""
    return [
        outcome("aws:ec2:DescribeVolumes", "us-east-2", "answered", pages=1, items=2),
        outcome("aws:ec2:DescribeInstances", "us-east-2", "answered", pages=1, items=1),
        outcome(
            "aws:ec2:DescribeVolumes",
            "af-south-1",
            "answered-empty",
            "region-not-switched-on",
            cloud_said="DISABLED",
            attempts=0,
        ),
        outcome("aws:s3:ListBuckets", "global", "would-bill", "would-bill", attempts=0),
        outcome(
            "aws:iam:ListRoles", "global", "unread", "truncated", cloud_said="IsTruncated", pages=1
        ),
        outcome(
            "gcp:compute.v1:compute.disks.aggregatedList", "global", "answered", pages=1, items=1
        ),
    ]


def request_line(
    place: str,
    region: str,
    service: str,
    operation: str,
    allow_list: str,
    *,
    http_method: str = "POST",
    status: int = 200,
    page: int = 1,
    time: str = "2026-12-12T00:00:01Z",
    **extra: Any,
) -> dict[str, Any]:
    """One Request line of ``requests.jsonl``, by the data model's field names;
    ``extra`` adds a state-file read's ``bucket`` and ``key`` (reading Z)."""
    return {
        "time": time,
        "place": place,
        "region": region,
        "service": service,
        "operation": operation,
        "http_method": http_method,
        "allow_list": allow_list,
        "status": status,
        "page": page,
        **extra,
    }


def synthetic_requests() -> list[dict[str, Any]]:
    """The default requests: the probes, the region read, two catalogue calls, a
    state-file read, and Google's probe and one list."""
    aws, gcp = PLACES
    return [
        request_line(aws, "us-east-2", "sts", "GetCallerIdentity", "session-probe"),
        request_line(aws, "us-east-2", "account", "ListRegions", "session-probe"),
        request_line(aws, "us-east-2", "ec2", "DescribeRegions", "session-probe"),
        request_line(aws, "us-east-2", "ec2", "DescribeVolumes", "catalogue"),
        request_line(aws, "us-east-2", "ec2", "DescribeInstances", "catalogue"),
        request_line(aws, "global", "iam", "ListRoles", "catalogue"),
        request_line(
            aws,
            "us-east-2",
            "s3",
            "GetObject",
            "state-files",
            http_method="GET",
            bucket=STATE_BUCKET,
            key="statefiles/example/aws_ebs.tfstate",
        ),
        request_line(
            gcp, "global", "serviceusage.v1", "serviceusage.services.list", "get", http_method="GET"
        ),
        request_line(
            gcp, "global", "compute.v1", "compute.disks.aggregatedList", "get", http_method="GET"
        ),
    ]


def synthetic_regions() -> list[dict[str, Any]]:
    """The default regions, by the data model's "Region"."""
    aws, gcp = PLACES
    return [
        {
            "place": aws,
            "name": "us-east-2",
            "status": "on",
            "status_source": "account:ListRegions ENABLED_BY_DEFAULT",
            "zones": None,
        },
        {
            "place": aws,
            "name": "af-south-1",
            "status": "off",
            "status_source": "account:ListRegions DISABLED",
            "zones": None,
        },
        {
            "place": aws,
            "name": "global",
            "status": "on",
            "status_source": "no region",
            "zones": None,
        },
        {
            "place": gcp,
            "name": "us-east1",
            "status": "on",
            "status_source": "compute.regions.list",
            "zones": ["us-east1-b"],
        },
    ]


def _write_file(path: Path, content: Any) -> None:
    """Write ``content`` by the file's extension (``.json``, ``.jsonl``, ``.yaml``,
    else text), for the owner alone."""
    if path.suffix == ".jsonl":
        rows: Iterable[Any] = content
        text = "".join(json.dumps(row, sort_keys=True) + "\n" for row in rows)
    elif path.suffix == ".json":
        text = json.dumps(content, indent=2, sort_keys=True) + "\n"
    elif path.suffix == ".yaml":
        text = yaml.safe_dump(content, sort_keys=False)
    else:
        text = str(content)
    path.write_text(text, encoding="utf-8")
    path.chmod(stat.S_IRUSR | stat.S_IWUSR)


def _mkdir_private(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    path.chmod(stat.S_IRWXU)


def write_take(
    store: Path,
    *,
    take_id: str = DEFAULT_TAKE_ID,
    settled: bool = True,
    unsettled_because: str | None = None,
    resources: Sequence[Mapping[str, Any]] | None = None,
    calls: Sequence[Mapping[str, Any]] | None = None,
    requests: Sequence[Mapping[str, Any]] | None = None,
    regions: Sequence[Mapping[str, Any]] | None = None,
    settings: Sequence[Mapping[str, Any]] | None = None,
    records: Mapping[str, Any] | None = None,
    declarations: Mapping[str, Any] | None = None,
    take: Mapping[str, Any] | None = None,
    extra: Mapping[str, Any] | None = None,
    store_files: bool = False,
) -> Path:
    """Write a synthetic take directory, ``<store>/takes/<take_id>/``, and give it.

    The files and their fields are contracts/files.md's and data-model.md's:
    ``take.json`` ("Take"), ``requests.jsonl`` ("Request"), ``calls.jsonl``
    ("Listing-call outcome"), ``empty-answers.jsonl`` and ``unread.jsonl`` (taken
    from the calls), ``resources.jsonl`` ("Resource"), ``settings.jsonl``,
    ``records.json`` and ``declarations.json``. ``take`` overrides fields of
    ``take.json``; ``extra`` writes further files by name (``classes-1.jsonl``,
    ``to-decide.yaml``, ``urgent.json``, ``findings.json`` ...), each by its
    extension. ``settled=False`` writes an unsettled take (reason
    ``unsettled_because``, default ``interrupted``, which has no ``ended``).
    ``store_files`` also writes the store's ``README.txt`` and ``key``. Every file
    is for the owner alone. Nothing is imported from the package.
    """
    takes = store / "takes"
    for directory in (store.parent, store, takes):
        _mkdir_private(directory)
    directory = takes / take_id
    _mkdir_private(directory)
    if store_files:
        _write_file(store / "README.txt", "A synthetic store for the fast tests.\n")
        _write_file(store / "key", "0" * 64 + "\n")

    resource_rows = [
        dict(r) for r in (resources if resources is not None else synthetic_resources())
    ]
    call_rows = [dict(c) for c in (calls if calls is not None else synthetic_calls())]
    reason = None if settled else (unsettled_because or "interrupted")
    ended = None if reason == "interrupted" else _iso(take_id, 1)

    take_fields: dict[str, Any] = {
        "id": take_id,
        "started": _iso(take_id),
        "ended": ended,
        "state": "settled" if settled else "unsettled",
        "unsettled_because": reason,
        "commit": {"sha": "0" * 40, "clean": True},
        "versions": {
            "script": "0" * 64,
            "botocore": "1.44.23",
            "catalogue": "1" * 64,
            "overrides": "2" * 64,
            "would_bill": "3" * 64,
            "outcomes": "4" * 64,
        },
        "ci_before": {"workflow_runs": []},
        "ci_after": {"workflow_runs": []} if ended else None,
        "regions": [dict(r) for r in (regions if regions is not None else synthetic_regions())],
        "session_pauses": [],
        "access_keys_used": ["example-access-key-1"],
        "limits": ["region af-south-1 is off (account:ListRegions DISABLED)"],
        "took": "00:01:00" if ended else None,
    }
    take_fields.update(take or {})

    files: dict[str, Any] = {
        "take.json": take_fields,
        "requests.jsonl": [
            dict(r) for r in (requests if requests is not None else synthetic_requests())
        ],
        "calls.jsonl": call_rows,
        "empty-answers.jsonl": [
            {k: c[k] for k in ("call", "region", "reason", "cloud_said")}
            for c in call_rows
            if c["outcome"] == "answered-empty"
        ],
        "unread.jsonl": [
            {"call": c["call"], "region": c["region"], "reason": c["reason"], "ref": None}
            for c in call_rows
            if c["outcome"] in ("unread", "would-bill")
        ],
        "resources.jsonl": resource_rows,
        "settings.jsonl": [dict(s) for s in settings]
        if settings is not None
        else [
            {
                "call": "aws:ec2:GetEbsEncryptionByDefault",
                "region": "us-east-2",
                "answer": {"EbsEncryptionByDefault": True},
            }
        ],
        "records.json": records
        if records is not None
        else {
            "meta_state": [
                {
                    "file": "meta-state/instance-state.yaml",
                    "at": "instances.example-node.current.instance_id",
                    "value": "i-0123456789abcdef0",
                    "sense": "made",
                },
                {
                    "file": "meta-state/runtime-facts.yaml",
                    "at": "runtimes.aws-example.network",
                    "value": "vpc-0123456789abcdef0",
                    "sense": "used",
                },
            ],
            "state_files": [
                {
                    "workspace": "aws-ebs",
                    "bucket": STATE_BUCKET,
                    "key": "statefiles/example/aws_ebs.tfstate",
                    "read": True,
                    "etag_start": '"0123456789abcdef0123456789abcdef"',
                    "etag_end": '"0123456789abcdef0123456789abcdef"',
                    "skipped_other_providers": 2,
                    "resources": [
                        {
                            "mode": "managed",
                            "type": "aws_ebs_volume",
                            "address": "module.storage.aws_ebs_volume.storage",
                            "attributes": {
                                "id": "vol-0123456789abcdef0",
                                "arn": f"arn:aws:ec2:us-east-2:{ACCOUNT_ID}:volume/"
                                "vol-0123456789abcdef0",
                            },
                        }
                    ],
                }
            ],
        },
        "declarations.json": declarations
        if declarations is not None
        else {
            "declarations": [
                {
                    "value": "vpc-0123456789abcdef0",
                    "file": "cfg/runtime-builders.yml",
                    "field": "runtime_builders[0].networking.network",
                    "place": f"aws:{ACCOUNT_ID}",
                    "calls": ["aws:ec2:DescribeVpcs"],
                }
            ],
            "foundation": [
                {
                    "value": "example-ci-read",
                    "needed": "bootstrap.yaml sections.aws",
                    "place": f"aws:{ACCOUNT_ID}",
                    "calls": ["aws:iam:ListRoles"],
                },
            ],
        },
    }
    files.update(extra or {})
    for name, content in files.items():
        _write_file(directory / name, content)
    return directory


@pytest.fixture
def take_dir(checkout: Path) -> Path:
    """A settled synthetic take in the default scratch checkout's store."""
    return write_take(store_of(checkout))


# ------------------------------------------------------------------- a fake gh


_FAKE_GH = """#!/bin/sh
# A fake gh for the account inventory's fast tests (T008). It logs each call, one
# line: GH_PAGER, GH_PROMPT_DISABLED, then every argument, separated by tabs. The
# n-th call prints answer-<n>.json (else answer.json) and exits with exit-<n>
# (else exit, else 0); a call that exits non-zero prints nothing on standard output.
here=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd -P) || exit 70
log="$here/calls.log"
n=1
if [ -f "$log" ]; then n=$(( $(wc -l < "$log") + 1 )); fi
{
    printf 'GH_PAGER=%s\\t' "${GH_PAGER-<unset>}"
    printf 'GH_PROMPT_DISABLED=%s' "${GH_PROMPT_DISABLED-<unset>}"
    for a in "$@"; do printf '\\t%s' "$a"; done
    printf '\\n'
} >> "$log"
code=0
if [ -f "$here/exit-$n" ]; then code=$(cat "$here/exit-$n");
elif [ -f "$here/exit" ]; then code=$(cat "$here/exit"); fi
if [ "$code" -ne 0 ]; then echo "gh: a synthetic failure" >&2; exit "$code"; fi
if [ -f "$here/answer-$n.json" ]; then cat "$here/answer-$n.json";
elif [ -f "$here/answer.json" ]; then cat "$here/answer.json";
else echo '{"total_count": 0, "workflow_runs": []}'; fi
"""


@dataclass
class GhCall:
    """One call the fake gh received."""

    argv: list[str]
    env: dict[str, str] = field(default_factory=dict)


@dataclass
class FakeGh:
    """A fake ``gh`` in a directory of its own; name ``path`` by ``INVENTORY_GH``."""

    path: Path

    @property
    def directory(self) -> Path:
        return self.path.parent

    def answer(self, *payloads: Mapping[str, Any]) -> None:
        """The answer of every call, or one for each call in order."""
        if len(payloads) == 1:
            _write_file(self.directory / "answer.json", payloads[0])
        else:
            for n, payload in enumerate(payloads, start=1):
                _write_file(self.directory / f"answer-{n}.json", payload)

    def fail(self, code: int = 1, *, call: int | None = None) -> None:
        """Make every call, or the ``call``-th, fail with ``code``."""
        name = "exit" if call is None else f"exit-{call}"
        (self.directory / name).write_text(f"{code}\n", encoding="utf-8")

    def calls(self) -> list[GhCall]:
        """The calls received, in order."""
        log = self.directory / "calls.log"
        if not log.exists():
            return []
        out: list[GhCall] = []
        for line in log.read_text(encoding="utf-8").splitlines():
            pager, prompt, *argv = line.split("\t")
            env: dict[str, str] = {}
            for part in (pager, prompt):
                key, _, value = part.partition("=")
                env[key] = value
            out.append(GhCall(argv=argv, env=env))
        return out


def workflow_runs(*runs: Mapping[str, Any]) -> dict[str, Any]:
    """A GitHub answer to ``repos/<owner>/<repo>/actions/runs``: each run given as
    a mapping with at least ``status``; ``created_at`` and ``run_started_at``
    default to a time before the default take."""
    rows = []
    for n, run in enumerate(runs, start=1):
        row: dict[str, Any] = {
            "id": 1000 + n,
            "name": "ci",
            "head_branch": "develop",
            "status": "completed",
            "conclusion": "success",
            "created_at": "2026-12-11T00:00:00Z",
            "run_started_at": "2026-12-11T00:00:00Z",
        }
        row.update(run)
        if row["status"] != "completed":
            row["conclusion"] = None
        rows.append(row)
    return {"total_count": len(rows), "workflow_runs": rows}


@pytest.fixture
def make_fake_gh(tmp_path: Path) -> Callable[..., FakeGh]:
    """A factory: ``make_fake_gh(*payloads)`` writes a fake gh under ``tmp_path``,
    answering with ``payloads`` (see ``FakeGh.answer``), and gives it."""

    def make(*payloads: Mapping[str, Any], name: str = "fake-gh") -> FakeGh:
        directory = tmp_path / name
        directory.mkdir(parents=True)
        path = directory / "gh"
        path.write_text(_FAKE_GH, encoding="utf-8")
        path.chmod(stat.S_IRWXU)
        gh = FakeGh(path=path)
        if payloads:
            gh.answer(*payloads)
        return gh

    return make
