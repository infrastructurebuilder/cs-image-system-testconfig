"""The terminal's contract (specification 002, task T012).

contracts/cli.md "Rules every subcommand keeps"; research R11; FR-010, FR-012, FR-013;
reading G. Every case runs in a scratch checkout under ``tmp_path``; none calls a cloud,
and the environment is set so that nothing could reach one.

What these cases ask of ``account_inventory.cli`` (T017):

- ``cli.main(argv)`` runs one command line from the current directory, with the
  process's environment, and gives the exit code (or raises ``SystemExit`` with it).
- ``cli.print_seven_lines(store)`` prints the seven lines on standard output from the
  latest take's latest classification under the store directory ``store``.
- ``cli.refuse(code, sentence)`` prints ``refused: <sentence>`` on standard error and
  exits with ``code``; a sentence that is not on contracts/cli.md's closed list is a
  fault of the script (exit 70) and is not printed.

Cases for subcommands built later (``classify``, ``compare``, ``accept``, ``check``,
``teardown-list``) fail until their tasks; the leak test is extended to each
subcommand as it is built (T034, T053, T062).
"""

from __future__ import annotations

import io
import json
import os
import re
import subprocess
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

import pytest

from account_inventory import classify, cli, store, teardown
from tests.conftest import (
    DEFAULT_TAKE_ID,
    MARKER_ID,
    MARKER_NAME,
    MARKERS,
    resource,
    store_of,
    synthetic_resources,
    write_take,
)

LAUNCHER = Path(__file__).resolve().parents[1] / "inventory"
OLDER_TAKE = "20261211T000000Z"
NEWER_TAKE = DEFAULT_TAKE_ID

SEVEN = (
    "this configuration's, recorded",
    "this configuration's foundation, kept",
    "this configuration's, unrecorded",
    "shared, kept",
    "unread",
    "unclassified",
    "differences",
)

# The closed list of refusals (contracts/cli.md), as patterns, with their codes.
REFUSALS: tuple[tuple[int, str], ...] = (
    (3, r"a run of this repository's workflow is in progress"),
    (3, r"the workflow's runs could not be read"),
    (5, r"the store is not ignored by git"),
    (5, r"something under _private is tracked by git"),
    (5, r"this is a linked worktree; run from the main checkout"),
    (5, r"this is CI; the inventory is never taken in CI"),
    (5, r"generated/account-inventory exists; the store's name is taken"),
    (5, r"the repository's root could not be found"),
    (6, r"the take is unsettled"),
    (6, r"[0-9]+ unclassified, [0-9]+ unconfirmed"),
    (6, r"that is not the latest take"),
    (7, r"no session: (aws|gcp)"),
    (7, r"signed in to another account or project: (aws|gcp)"),
    (9, r"decisions\.yaml does not read: line [1-9][0-9]*"),
    (9, r"shared\.yaml does not read: line [1-9][0-9]*"),
    (9, r"two decisions about the same thing: \S+ and \S+"),
    (9, r"no recorded resource carries the mark this script computed"),
    (9, r"a decision approves for teardown what nothing shows this configuration made: \S+"),
    (9, r"a decision approves for teardown what this configuration keeps: \S+"),
    (9, r"a decision approves for teardown a part of what stays: \S+"),
    (
        9,
        r"settings\.(aws|gcp)\.accounts names an account the inventory does not read: "
        r"line [1-9][0-9]*",
    ),
    (
        9,
        r"settings\.(aws|gcp)\.accounts names a region the account does not have: "
        r"[a-z0-9-]+(, [a-z0-9-]+)*",
    ),
    (
        9,
        r"settings\.(aws|gcp)\.accounts leaves out a declared region: "
        r"[a-z0-9-]+(, [a-z0-9-]+)*",
    ),
    (2, r"the environment is missing; run: just scripts/init"),
)

# One filled-in sentence for each row of the closed list.
SENTENCES: tuple[tuple[int, str], ...] = (
    (3, "a run of this repository's workflow is in progress"),
    (3, "the workflow's runs could not be read"),
    (5, "the store is not ignored by git"),
    (5, "something under _private is tracked by git"),
    (5, "this is a linked worktree; run from the main checkout"),
    (5, "this is CI; the inventory is never taken in CI"),
    (5, "generated/account-inventory exists; the store's name is taken"),
    (5, "the repository's root could not be found"),
    (6, "the take is unsettled"),
    (6, "2 unclassified, 1 unconfirmed"),
    (6, "that is not the latest take"),
    (7, "no session: aws"),
    (7, "no session: gcp"),
    (7, "signed in to another account or project: aws"),
    (7, "signed in to another account or project: gcp"),
    (9, "decisions.yaml does not read: line 3"),
    (9, "shared.yaml does not read: line 4"),
    (9, "two decisions about the same thing: p-0001 and p-0002"),
    (9, "no recorded resource carries the mark this script computed"),
    (9, "a decision approves for teardown what nothing shows this configuration made: p-0001"),
    (9, "a decision approves for teardown what this configuration keeps: p-0001"),
    (9, "a decision approves for teardown a part of what stays: p-0001"),
    (9, "settings.aws.accounts names an account the inventory does not read: line 5"),
    (9, "settings.gcp.accounts names an account the inventory does not read: line 12"),
    (9, "settings.aws.accounts names a region the account does not have: us-nowhere-9"),
    (9, "settings.gcp.accounts names a region the account does not have: us-east-2"),
    (9, "settings.aws.accounts leaves out a declared region: us-east-2, us-west-1"),
    (9, "settings.gcp.accounts leaves out a declared region: us-east1"),
    (2, "the environment is missing; run: just scripts/init"),
)

CHECK_REASONS = (
    "no take",
    "the latest take is unsettled",
    "no classified inventory",
    "unread",
    "unclassified",
    "differences",
    "urgent",
    "the latest take takes something off the list and is not accepted",
)
UNSETTLED_REASONS = (
    "a workflow run started",
    "the workflow could not be read",
    "session lost",
    "network lost",
    "records moved",
    "interrupted",
)
PROOF_REASONS = (
    "a request outside its allow-list",
    "a request that is not a GET",
    "a write in the audit record",
    "the audit record could not be read",
)

# Standard error's shapes (contracts/cli.md); `path` must be inside the store.
_PATHS = ("urgent details: ", "to decide: ", "comparison: ", "teardown: ")
_SHAPES = (
    r"urgent: ([0-9]+|-)",
    r"regions: restricted",  # it names no region (FR-012 as amended on 2026-12-16)
    r"took: [0-9]{2}:[0-9]{2}:[0-9]{2}",
    r"progress: [0-9]{1,3}% [0-9]{2}:[0-9]{2}:[0-9]{2}",
    r"waiting for a session: (aws|gcp), [0-9]{2} of [0-9]{2} minutes",
    r"waiting for the network: (aws|gcp), [0-9]{2} of [0-9]{2} minutes",
    r"stale: [0-9]+ decisions, [0-9]+ shared entries",
    r"check: passed",
    r"proof: passed",
    r"catalogue: matches",
    r"catalogue: differs: \S.*",
    r"no outside copy: settings\.copy_to is not set",
    r"take: settled",
    r"take: unsettled: (" + "|".join(map(re.escape, UNSETTLED_REASONS)) + ")",
    r"proof: failed: (" + "|".join(map(re.escape, PROOF_REASONS)) + ")",
    r"fault: [A-Za-z_][A-Za-z0-9_]*( \(caused by [A-Za-z_][A-Za-z0-9_]*\))?; exit 70",
    r"fault: a refusal off the closed list; exit 70",
    r"  [a-z_]+\.py:[0-9]+ in [A-Za-z_<>][A-Za-z0-9_<>]*",
)

SUBCOMMANDS: tuple[tuple[str, ...], ...] = (
    ("take",),
    ("classify",),
    ("compare",),
    ("accept", DEFAULT_TAKE_ID),
    ("check",),
    ("proof",),
    ("teardown-list",),
    ("catalogue", "verify", "--offline"),
)
STORE_SUBCOMMANDS = tuple(argv for argv in SUBCOMMANDS if argv[0] != "catalogue")
# The subcommands that call no cloud, run over a synthetic take in the leak test.
OFFLINE_SUBCOMMANDS: tuple[tuple[str, ...], ...] = (
    ("classify",),
    ("compare",),
    ("compare", "--against", OLDER_TAKE),
    ("check",),
    ("teardown-list",),
    ("accept", NEWER_TAKE),
)


# ------------------------------------------------------------------------ helpers


@pytest.fixture(autouse=True)
def _no_ci_no_cloud(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Outside CI; git reads no configuration of the machine; and no sign-in, profile
    or route that could reach either cloud or GitHub."""
    for name in (
        "CI",
        "GITHUB_ACTIONS",
        "AWS_PROFILE",
        "AWS_ACCESS_KEY_ID",
        "AWS_SECRET_ACCESS_KEY",
        "AWS_SESSION_TOKEN",
        "GOOGLE_CLOUD_PROJECT",
        "GOOGLE_OAUTH_ACCESS_TOKEN",
    ):
        monkeypatch.delenv(name, raising=False)
    nowhere = tmp_path / "nowhere"
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.resolve()))
    monkeypatch.setenv("AWS_CONFIG_FILE", str(nowhere / "aws-config"))
    monkeypatch.setenv("AWS_SHARED_CREDENTIALS_FILE", str(nowhere / "aws-credentials"))
    monkeypatch.setenv("CLOUDSDK_CONFIG", str(nowhere / "gcloud"))
    monkeypatch.setenv("GOOGLE_APPLICATION_CREDENTIALS", str(nowhere / "adc.json"))
    monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:9")
    monkeypatch.setenv("HTTP_PROXY", "http://127.0.0.1:9")
    monkeypatch.setenv("INVENTORY_GH", str(nowhere / "gh"))


def run(
    argv: Sequence[str],
    cwd: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[int, str, str]:
    """Run ``cli.main(argv)`` from ``cwd``: its exit code, standard output and error."""
    monkeypatch.chdir(cwd)
    capsys.readouterr()
    try:
        code = cli.main(list(argv))
    except SystemExit as stop:
        code = stop.code
    captured = capsys.readouterr()
    if code is None:
        code = 0
    assert isinstance(code, int), f"exit code {code!r}"
    return code, captured.out, captured.err


def refusal_code(sentence: str) -> int | None:
    for code, pattern in REFUSALS:
        if re.fullmatch(pattern, sentence):
            return code
    return None


def _check_failed(reasons: str) -> bool:
    """The reasons of `check: failed:` are named from the contract's list, never
    counted, and there is at least one."""
    rest = reasons
    for reason in sorted(CHECK_REASONS, key=len, reverse=True):
        rest = rest.replace(reason, "")
    return rest != reasons and re.fullmatch(r"(?:[\s,;]|and)*", rest) is not None


def assert_streams(out: str, err: str, store_dir: Path, *, code: int | None = None) -> None:
    """Standard output is the seven lines or nothing; standard error carries only the
    contract's shapes; every path is inside the store; a refusal's code is its own;
    no marker string and no count of "not this configuration's" is on either."""
    if out:
        assert_seven_lines(out)
    for line in err.splitlines():
        if line.startswith("refused: "):
            sentence = line.removeprefix("refused: ")
            assert refusal_code(sentence) is not None, line
            if code is not None:
                assert refusal_code(sentence) == code, (line, code)
        elif line.startswith("check: failed: "):
            assert _check_failed(line.removeprefix("check: failed: ")), line
            assert not re.search(r"[0-9]", line), line
        elif line.startswith(_PATHS) or (
            line.startswith("take: ") and not line.startswith(("take: settled", "take: unsettled"))
        ):
            path = Path(line.split(": ", 1)[1])
            assert (Path.cwd() / path).resolve().is_relative_to(store_dir.resolve()), line
        else:
            assert any(re.fullmatch(shape, line) for shape in _SHAPES), line
        assert not line.startswith("progress: "), "standard error is not a terminal here"
    for stream in (out, err):
        for marker in MARKERS:
            assert marker not in stream
        assert "not this configuration's" not in stream


def assert_seven_lines(out: str) -> list[str]:
    """The seven lines, all seven, in order, and nothing else; each value."""
    lines = out.splitlines()
    assert out.endswith("\n")
    assert len(lines) == 7, out
    values = []
    for line, label in zip(lines, SEVEN, strict=True):
        assert line.startswith(label + ": "), line
        value = line.removeprefix(label + ": ")
        assert re.fullmatch(r"[0-9]+|-", value), line
        values.append(value)
    return values


def classification(
    resources: Sequence[dict[str, Any]], classes: Sequence[str | None]
) -> list[dict[str, Any]]:
    """A ``classes-<n>.jsonl``, by the data model's "classification": a class for each
    resource, or None for one the rules could only propose."""
    rows = []
    for item, cls in zip(resources, classes, strict=True):
        rows.append(
            {
                "resource": item["key"],
                "class": cls,
                "status": "settled" if cls else "proposed",
                "proposed_class": None if cls else "shared, kept",
                "rule": 1 if cls else None,
                "evidence": f"name: equals declared instance {MARKER_NAME}",
                "carried_from": None,
                "teardown": None,
            }
        )
    return rows


# The default synthetic resources (T008), in order: the marked volume, a volume, an
# instance, a state file, a Google disk.
CLASSES = (
    "not this configuration's",
    "this configuration's, recorded",
    "this configuration's, recorded",
    "this configuration's foundation, kept",
    None,
)


def classified_take(st: Path, take_id: str = NEWER_TAKE, **kwargs: Any) -> Path:
    rows = classification(synthetic_resources(), CLASSES)
    extra = {"classes-1.jsonl": rows, **kwargs.pop("extra", {})}
    return write_take(st, take_id=take_id, extra=extra, **kwargs)


def accepted(st: Path, take_id: str) -> None:
    """A classified inventory of ``take_id``, as ``accept`` leaves it."""
    frozen = st / "classified" / take_id
    frozen.mkdir(parents=True)
    rows = classification(synthetic_resources()[:4], CLASSES[:4])
    (frozen / "classes.jsonl").write_text(
        "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows), encoding="utf-8"
    )
    (st / "classified" / "current").write_text(take_id + "\n", encoding="utf-8")
    (st / "classified" / "history.jsonl").write_text(
        json.dumps({"take": take_id, "accepted_on": "2026-12-12T01:00:00Z"}) + "\n",
        encoding="utf-8",
    )


# -------------------------------------------------------------- the seven lines


def test_seven_lines_from_the_latest_classification(
    checkout: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    st = store_of(checkout)
    classified_take(st)
    cli.print_seven_lines(st)
    captured = capsys.readouterr()
    values = assert_seven_lines(captured.out)
    assert values[:4] == ["2", "1", "0", "0"]
    assert re.fullmatch(r"[0-9]+", values[4])
    assert values[5] == "1"
    assert values[6] == "-", "there is no classified inventory to compare with"
    assert_streams(captured.out, captured.err, st)


def test_the_latest_classification_of_the_latest_take_is_counted(
    checkout: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    st = store_of(checkout)
    resources = synthetic_resources()
    write_take(
        st,
        take_id=OLDER_TAKE,
        extra={"classes-1.jsonl": classification(resources, ["shared, kept"] * 5)},
    )
    later = ["this configuration's, unrecorded"] * 2 + ["shared, kept"] * 3
    classified_take(st, extra={"classes-2.jsonl": classification(resources, later)})
    cli.print_seven_lines(st)
    values = assert_seven_lines(capsys.readouterr().out)
    assert values[:4] == ["0", "0", "2", "3"]
    assert values[5] == "0"


def test_unread_counts_only_what_asks_and_has_no_decision(
    checkout: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # FR-012 as amended on 2026-12-16 (T117, T119): "Unread" there is the unread
    # things that ask for the operator's decision (FR-004) and have none
    st = store_of(checkout)
    marks = [
        {"unread": 0, "ref": None, "asks": True},
        {"unread": 1, "ref": None, "asks": False},  # reported: asks for nothing
        {"unread": 2, "ref": "u-0001", "asks": True},  # decided
        {"unread": 3, "ref": None},  # written before the amendment: it asks
    ]
    rows = classification(synthetic_resources(), CLASSES)
    write_take(st, take_id=OLDER_TAKE, extra={"classes-1.jsonl": [*rows, *marks]})
    cli.print_seven_lines(st)
    assert assert_seven_lines(capsys.readouterr().out)[4] == "2"
    # with no run of the rules yet, the take's own unread lines are counted the same way
    calls = [
        {"call": "aws:iam:ListRoles", "region": "global", "outcome": "unread",
         "reason": "access-refused"},
        {"call": "aws:ec2:DescribeHosts", "region": "us-east-2", "outcome": "unread",
         "reason": "access-refused"},
        {"call": "aws:s3:ListBuckets", "region": "global", "outcome": "would-bill",
         "reason": "would-bill"},
    ]  # fmt: skip
    write_take(st, take_id=NEWER_TAKE, calls=calls)
    cli.print_seven_lines(st)
    assert assert_seven_lines(capsys.readouterr().out)[4] == "2"


def test_every_n_is_a_dash_when_there_is_no_take(
    checkout: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    cli.print_seven_lines(store_of(checkout))
    assert assert_seven_lines(capsys.readouterr().out) == ["-"] * 7


def test_every_n_is_a_dash_when_the_latest_take_is_unsettled(
    checkout: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    st = store_of(checkout)
    classified_take(st, take_id=OLDER_TAKE)
    accepted(st, OLDER_TAKE)
    write_take(st, take_id=NEWER_TAKE, settled=False)
    cli.print_seven_lines(st)
    assert assert_seven_lines(capsys.readouterr().out) == ["-"] * 7


def test_differences_is_a_whole_number_with_a_classified_inventory(
    checkout: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    st = store_of(checkout)
    classified_take(st, take_id=OLDER_TAKE)
    accepted(st, OLDER_TAKE)
    comparison = {
        "newer": NEWER_TAKE,
        "older": OLDER_TAKE,
        "added": [synthetic_resources()[4]["key"]],
        "removed": [],
        "changed": [],
        "moved": [],
        "catalogue_moved": False,
        "differences": 1,
    }
    classified_take(st, extra={"comparison.json": comparison})
    cli.print_seven_lines(st)
    values = assert_seven_lines(capsys.readouterr().out)
    assert re.fullmatch(r"[0-9]+", values[6])


# ------------------------------------------------------------------- refusals


@pytest.mark.parametrize(("code", "sentence"), SENTENCES)
def test_a_refusal_prints_its_sentence_and_exits_with_its_code(
    code: int, sentence: str, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as stop:
        cli.refuse(code, sentence)
    assert stop.value.code == code
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == f"refused: {sentence}\n"


def test_a_sentence_off_the_closed_list_is_a_fault_not_a_refusal(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit) as stop:
        cli.refuse(9, f"the resource {MARKER_ID} looks odd")
    assert stop.value.code == 70
    captured = capsys.readouterr()
    assert MARKER_ID not in captured.out + captured.err
    assert "refused:" not in captured.err
    assert captured.err == "fault: a refusal off the closed list; exit 70\n"  # T103


def test_every_sentence_of_the_closed_list_has_one_code() -> None:
    for code, sentence in SENTENCES:
        assert refusal_code(sentence) == code, sentence


# ---------------------------------------------------------------- exit codes


@pytest.mark.parametrize(
    "argv",
    [
        [],
        ["no-such-subcommand"],
        ["take", "--workers", "many"],
        ["take", "--session-wait", "soon"],
        ["accept"],
        ["catalogue"],
        ["catalogue", "rebuild"],
        ["check", "--no-such-option"],
    ],
)
def test_a_wrong_command_line_exits_2(
    argv: list[str],
    checkout: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    code, out, err = run(argv, checkout, capsys, monkeypatch)
    assert code == 2
    assert out == ""
    for marker in MARKERS:
        assert marker not in err
    assert not store_of(checkout).exists()


@pytest.mark.parametrize("variable", ["CI", "GITHUB_ACTIONS"])
@pytest.mark.parametrize("argv", SUBCOMMANDS, ids=lambda a: " ".join(a))
def test_ci_is_refused_first_by_every_subcommand(
    argv: tuple[str, ...],
    variable: str,
    make_checkout: Callable[..., Path],
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = make_checkout(ignore_private=False)  # a store fault too: CI comes first
    monkeypatch.setenv(variable, "true")
    code, out, err = run(argv, root, capsys, monkeypatch)
    assert (code, out, err) == (5, "", "refused: this is CI; the inventory is never taken in CI\n")
    assert not (root / "_private").exists()


@pytest.mark.parametrize("argv", STORE_SUBCOMMANDS, ids=lambda a: " ".join(a))
def test_the_stores_proofs_come_next_for_every_subcommand_but_catalogue(
    argv: tuple[str, ...],
    make_checkout: Callable[..., Path],
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = make_checkout(ignore_private=False)
    code, out, err = run(argv, root, capsys, monkeypatch)
    assert (code, out, err) == (5, "", "refused: the store is not ignored by git\n")
    assert not (root / "_private").exists()


def test_a_fault_inside_the_script_exits_70_and_prints_no_part_of_a_resource(
    checkout: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    classified_take(store_of(checkout))

    def fault(*args: object, **kwargs: object) -> object:
        raise RuntimeError(f"{MARKER_NAME} {MARKER_ID} broke")

    monkeypatch.setattr(store, "open_store", fault)
    if hasattr(cli, "open_store"):
        monkeypatch.setattr(cli, "open_store", fault)
    code, out, err = run(["check"], checkout, capsys, monkeypatch)
    assert code == 70
    assert "Traceback" not in err
    assert_streams(out, err, store_of(checkout))
    # T103: the fault's type and the script's own frames, deepest first; no message
    lines = err.splitlines()
    assert lines[0] == "fault: RuntimeError; exit 70"
    assert lines[1:] and all(line.startswith("  ") for line in lines[1:])
    assert "test_cli.py" not in err  # the script's own frames only
    assert lines[-1].startswith("  cli.py:") and lines[-1].endswith(" in main")
    assert "broke" not in err


def test_the_launcher_with_no_environment_exits_2(tmp_path: Path) -> None:
    env = {k: v for k, v in os.environ.items() if k != "UV_PROJECT_ENVIRONMENT"}
    env["XDG_CACHE_HOME"] = str(tmp_path / "empty-cache")
    env["GIT_CEILING_DIRECTORIES"] = str(tmp_path.resolve())
    # Run from a scratch directory, so that the real checkout is never where `check`
    # would look, whatever the launcher's guard does.
    scratch = tmp_path / "elsewhere"
    scratch.mkdir()
    done = subprocess.run(
        [str(LAUNCHER), "check"],
        cwd=scratch,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert done.returncode == 2
    assert done.stdout == ""
    assert done.stderr == "refused: the environment is missing; run: just scripts/init\n"


# ------------------------------------------------- what the subcommands print


def test_check_with_no_take_prints_seven_dashes_and_fails(
    checkout: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    code, out, err = run(["check"], checkout, capsys, monkeypatch)
    assert code == 1
    assert assert_seven_lines(out) == ["-"] * 7
    failed = [line for line in err.splitlines() if line.startswith("check: failed: ")]
    assert len(failed) == 1 and "no take" in failed[0]
    assert_streams(out, err, store_of(checkout), code=code)


def test_a_refusal_repeats_only_the_refs_from_the_store(
    checkout: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    st = store_of(checkout)
    classified_take(st)
    marked = synthetic_resources()[0]["key"]
    (st / "decisions.yaml").write_text(
        "version: 1\nplace:\n"
        f'  - ref: p-0001\n    resource: "{marked}"\n'
        '    class: "not this configuration\'s"\n    why: "one"\n    on: 2026-12-12\n'
        f'  - ref: p-0002\n    resource: "{marked}"\n'
        '    class: "shared, kept"\n    why: "two"\n    on: 2026-12-12\n',
        encoding="utf-8",
    )
    code, out, err = run(["classify"], checkout, capsys, monkeypatch)
    assert code == 9
    assert "refused: two decisions about the same thing: p-0001 and p-0002\n" in err
    assert_streams(out, err, st, code=code)


# -------------------------------------------------------------------- the leak test

MARKER_TAG_DETAIL = f"tag owner={MARKERS[2]} on {MARKER_NAME}"


@pytest.mark.parametrize("argv", OFFLINE_SUBCOMMANDS, ids=lambda a: " ".join(a))
def test_no_subcommand_prints_a_marker_string(
    argv: tuple[str, ...],
    checkout: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    st = store_of(checkout)
    classified_take(st, take_id=OLDER_TAKE)
    classified_take(
        st,
        extra={
            "to-decide.yaml": {"place": [{"ref": "p-0001", "resource": MARKER_ID, "why": ""}]},
            "urgent.json": {"findings": [{"resource": MARKER_ID, "detail": MARKER_TAG_DETAIL}]},
        },
    )
    code, out, err = run(argv, checkout, capsys, monkeypatch)
    assert_streams(out, err, st, code=code)


def test_the_seven_lines_carry_no_marker_string(
    checkout: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    st = store_of(checkout)
    classified_take(st)
    cli.print_seven_lines(st)
    captured = capsys.readouterr()
    assert_streams(captured.out, captured.err, st)


# ============================================================ the take (T034)
#
# contracts/cli.md "`take`", "`proof`", "`compare`"; data model "Take"; FR-017,
# FR-012; SC-001. The clouds are synthetic: ``cli.CLOUDS`` gives the real guarded
# senders' code (``sender_aws.AwsSender``, ``sender_gcp.GcpSender``) with every
# answer canned from ``fixtures/answers/``, so each request still passes the guard
# and is written to ``requests.jsonl``; the catalogues are a few calls of the
# committed ones; the clock moves a second at each reading and nothing sleeps.

import datetime  # noqa: E402

import botocore.session  # noqa: E402

from account_inventory import sender_aws, sender_gcp  # noqa: E402
from account_inventory.places import CloudError  # noqa: E402
from tests.conftest import (  # noqa: E402
    ACCOUNT_ID,
    EXAMPLE_ACCOUNT_ID,
    OTHER_ACCOUNT_ID,
    PROJECT_ID,
    FakeGh,
    load_answers,
    load_json,
    workflow_runs,
)

AWS_CALLS = (
    "aws:ec2:DescribeVolumes",
    "aws:ec2:DescribeInstances",
    "aws:iam:ListRoles",
    "aws:resourcegroupstaggingapi:GetResources",
    "aws:s3:ListBuckets",
    "aws:ec2:GetEbsEncryptionByDefault",
)
GCP_CALLS = (
    "gcp:compute.v1:compute.disks.aggregatedList",
    "gcp:compute.v1:compute.regions.list",
    "gcp:file.v1:file.projects.locations.instances.list",
)
STEP_TAKE_KEYS = {
    "id", "started", "ended", "state", "unsettled_because", "commit", "versions",
    "ci_before", "ci_after", "regions", "restriction", "session_pauses",
    "access_keys_used", "limits", "took",
}  # fmt: skip
ALLOW_STATE_FILES = (
    "version: 1\nallow:\n  - ref: a-0001\n    call: state-files\n"
    '    why: "the records are read"\n    on: 2026-12-12\n'
)


class World:
    """The synthetic clouds' answers, and what reached them."""

    def __init__(self) -> None:
        self.aws_lists = load_answers("aws", "lists")
        self.probes = load_answers("aws", "probes")
        self.state = load_answers("aws", "state-files")
        self.gcp: dict[str, list[dict[str, Any]]] = {}
        for name in ("lists", "probes"):
            for entry in load_answers("gcp", name).values():
                if isinstance(entry, dict) and "url" in entry:
                    self.gcp.setdefault(entry["url"], entry["pages"])
        self.account = ACCOUNT_ID
        self.interrupt_on: str | None = None
        self.refused: set[str] = set()  # calls the account refuses (T102)
        self.moved = False
        self.profiles: list[str | None] = []  # the profile each AWS sender was made for

    def aws(
        self, service: str, operation: str, region: str, params: dict[str, Any], page: int
    ) -> dict[str, Any]:
        if f"{service}:{operation}" == self.interrupt_on:
            raise KeyboardInterrupt
        if f"{service}:{operation}" in self.refused:
            raise CloudError("AccessDeniedException", 400)
        if (service, operation) == ("sts", "GetCallerIdentity"):
            answer = dict(self.probes["caller-identity"]["pages"][0]["response"])
            answer["Account"] = self.account
            answer["Arn"] = f"arn:aws:sts::{self.account}:assumed-role/ExampleReadOnly/pat"
            return answer
        if (service, operation) == ("account", "ListRegions"):
            return self.probes["list-regions"]["pages"][0]["response"]
        if (service, operation) == ("ec2", "DescribeRegions"):
            return self.probes["describe-regions-all"]["pages"][0]["response"]
        if (service, operation) == ("cloudtrail", "LookupEvents"):
            return {"Events": []}
        if (service, operation) == ("s3", "GetObject"):
            if "IfNoneMatch" in params:
                if self.moved:
                    return {"ETag": '"fedcba9876543210fedcba9876543210"'}
                raise CloudError("304", 304)
            name = {
                "statefiles/example/aws_ebs.tfstate": "aws-ebs.json",
                "statefiles/example/gcp_pd.tfstate": "gcp-pd.json",
            }.get(str(params.get("Key")), "bootstrap.json")
            body = json.dumps(load_json("state", name)).encode("utf-8")
            return {"Body": body, "ETag": '"0123456789abcdef0123456789abcdef"'}
        for entry in self.aws_lists.values():
            if not isinstance(entry, dict) or "expired" in str(entry) or entry.get("repeat_last"):
                continue
            if (entry["service"], entry["operation"]) == (service, operation) and entry.get(
                "region"
            ) == region:
                pages = entry["pages"]
                got = pages[min(page, len(pages)) - 1]
                if "error" in got:
                    raise CloudError(got["error"]["code"], got["error"]["http_status"])
                return dict(got["response"])
        return {}


class SyntheticAws(sender_aws.AwsSender):
    """The real guarded sender; only the network is canned."""

    def __init__(self, world: World, place: Any, profile: str | None, **kwargs: Any) -> None:
        session = botocore.session.Session()
        session.set_credentials("example-access-key-id", "example-secret-not-real")
        super().__init__(session=session, place=place.id, **kwargs)
        self.world = world
        world.profiles.append(profile)

    def call(
        self,
        service: str,
        operation: str,
        *,
        allow_list: str,
        region: str,
        parameters: Mapping[str, Any] | None = None,
        page: int = 1,
    ) -> dict[str, Any]:
        params = dict(parameters or {})
        self._refuse_unless_listed(allow_list, service, operation, params)
        line: dict[str, Any] = {
            "time": "2026-12-12T00:00:00Z",
            "place": self.place,
            "region": region,
            "service": service,
            "operation": operation,
            "http_method": "POST",
            "allow_list": allow_list,
            "page": page,
        }
        if allow_list == sender_aws.STATE_FILES:
            line.update(
                bucket=str(params.get("Bucket")), key=str(params.get("Key")), http_method="GET"
            )
        try:
            answer = self.world.aws(service, operation, region, params, page)
        except CloudError as refused:
            self.log({**line, "status": refused.http_status})
            raise
        self.log({**line, "status": 200})
        return answer


class SyntheticTransport:
    def __init__(self, world: World) -> None:
        self.world = world

    def get(self, url: str, *, params: Any, headers: Any) -> tuple[int, Any]:
        query = "&".join(f"{k}={v}" for k, v in dict(params).items())
        for asked in (f"{url}?{query}" if query else url, url):
            pages = self.world.gcp.get(asked)
            if pages:
                page = pages[0]
                return page["status"], page["body"]
        return 200, {}


class Clock:
    def __init__(self, start: datetime.datetime) -> None:
        self.now = start

    def __call__(self) -> datetime.datetime:
        self.now += datetime.timedelta(seconds=1)
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += datetime.timedelta(seconds=seconds)


@pytest.fixture
def world() -> World:
    return World()


@pytest.fixture
def clouds(world: World, monkeypatch: pytest.MonkeyPatch) -> Clock:
    aws_catalogue, gcp_catalogue = cli.committed_catalogues()
    clock = Clock(datetime.datetime(2026, 12, 12, 0, 0, 0, tzinfo=datetime.UTC))

    def made() -> cli.Clouds:
        return cli.Clouds(
            aws_sender=lambda place, profile, **kw: SyntheticAws(world, place, profile, **kw),
            gcp_sender=lambda place, **kw: sender_gcp.GcpSender(
                transport=SyntheticTransport(world), place=place.id, project=place.name, **kw
            ),
            catalogues=lambda: (
                {i: aws_catalogue[i] for i in AWS_CALLS},
                {i: gcp_catalogue[i] for i in GCP_CALLS},
            ),
            clock=clock,
            sleep=clock.sleep,
        )

    monkeypatch.setattr(cli, "CLOUDS", made)
    return clock


@pytest.fixture
def gh(make_fake_gh: Callable[..., FakeGh], monkeypatch: pytest.MonkeyPatch) -> FakeGh:
    made = make_fake_gh(workflow_runs({"status": "completed"}))
    monkeypatch.setenv("INVENTORY_GH", str(made.path))
    return made


def _takes(st: Path) -> list[Path]:
    return sorted(p for p in (st / "takes").iterdir()) if (st / "takes").is_dir() else []


def _lines_of(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def test_take_does_the_steps_in_order_and_ends_settled(
    checkout: Path,
    clouds: Clock,
    gh: FakeGh,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    st = store_of(checkout)
    st.mkdir(parents=True)
    (st / "decisions.yaml").write_text(ALLOW_STATE_FILES, encoding="utf-8")
    code, out, err = run(["take"], checkout, capsys, monkeypatch)
    assert code == 0, err
    (directory,) = _takes(st)
    sent = [
        (r["service"], r["operation"], r["allow_list"])
        for r in _lines_of(directory / "requests.jsonl")
    ]
    first = {
        k: next(i for i, s in enumerate(sent) if s[:2] == k)
        for k in [
            ("sts", "GetCallerIdentity"),
            ("account", "ListRegions"),
            ("s3", "GetObject"),
            ("ec2", "DescribeVolumes"),
        ]
    }
    last_get = max(i for i, s in enumerate(sent) if s[:2] == ("s3", "GetObject"))
    # 2 the probes, 5 the regions, 6 the state files, 7 the sweep, 8 the re-check
    assert (
        first[("sts", "GetCallerIdentity")]
        < first[("account", "ListRegions")]
        < first[("s3", "GetObject")]
        < first[("ec2", "DescribeVolumes")]
        < last_get
    )
    assert sent[1][0] == "serviceusage.v1"  # the Google probe, step 2
    assert len(gh.calls()) == 2  # 3 and 8: GitHub asked before and after
    # every AWS request passed one of the four lists; every Google one was a GET
    for line in _lines_of(directory / "requests.jsonl"):
        assert line["allow_list"] in ("catalogue", "state-files", "session-probe", "get")
        if line["allow_list"] == "get":
            assert line["http_method"] == "GET"
    values = assert_seven_lines(out)
    resources = _lines_of(directory / "resources.jsonl")
    # step 10 (T058): the rules applied, the urgent findings found
    classes = [r for r in _lines_of(directory / "classes-1.jsonl") if "resource" in r]
    assert [r["resource"] for r in classes] == [r["key"] for r in resources] and resources
    counted = [
        str(sum(1 for r in classes if r["status"] == "settled" and r["class"] == label))
        for label in SEVEN[:4]
    ]
    assert values[:4] == counted
    assert values[5] == str(sum(1 for r in classes if r["status"] != "settled"))
    assert (directory / "urgent.json").is_file()
    assert any(re.fullmatch(r"urgent: [0-9]+", line) for line in err.splitlines())
    assert err.splitlines()[-2:] == ["take: settled", err.splitlines()[-1]]
    assert re.fullmatch(r"took: [0-9]{2}:[0-9]{2}:[0-9]{2}", err.splitlines()[-1])
    assert f"take: {os.path.relpath(directory, checkout)}" in err.splitlines()
    assert_streams(out, err, st, code=code)


def test_every_access_key_the_take_used_is_recorded(
    checkout: Path,
    clouds: Clock,
    gh: FakeGh,
    world: World,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # T146: the probes', the early region reading's and the state files' readers' too,
    # not the sweep's alone. Each sender here signs with a key of its own
    st = store_of(checkout)
    st.mkdir(parents=True)
    (st / "decisions.yaml").write_text(_restricted_to(aws=("us-east-2",)), encoding="utf-8")
    used: dict[str, set[str]] = {}
    plain = SyntheticAws.call

    def call(self: Any, service: str, operation: str, **kwargs: Any) -> dict[str, Any]:
        key = f"example-key-{id(self)}"
        self.access_keys.add(key)
        used.setdefault(str(kwargs["allow_list"]), set()).add(key)
        kept.append(self)
        return plain(self, service, operation, **kwargs)

    kept: list[Any] = []
    monkeypatch.setattr(SyntheticAws, "call", call)
    code, _, err = run(["take"], checkout, capsys, monkeypatch)
    assert code == 0, err
    (directory,) = _takes(st)
    take = json.loads((directory / "take.json").read_text(encoding="utf-8"))
    assert {"catalogue", "session-probe", "state-files"} <= set(used)
    assert set().union(*used.values()) <= set(take["access_keys_used"])


def test_take_json_holds_the_data_models_take(
    checkout: Path,
    clouds: Clock,
    gh: FakeGh,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run(["take"], checkout, capsys, monkeypatch)
    (directory,) = _takes(store_of(checkout))
    take = json.loads((directory / "take.json").read_text(encoding="utf-8"))
    assert STEP_TAKE_KEYS <= set(take)
    assert re.fullmatch(r"[0-9]{8}T[0-9]{6}Z", take["id"]) and take["id"] == directory.name
    assert take["started"] < take["ended"]
    assert (take["state"], take["unsettled_because"]) == ("settled", None)
    assert take["commit"]["clean"] is True and len(take["commit"]["sha"]) == 40
    assert set(take["versions"]) == {
        "script",
        "botocore",
        "catalogue",
        "overrides",
        "would_bill",
        "outcomes",
    }
    assert take["ci_before"]["runs"] is not None and take["ci_after"]["runs"] is not None
    statuses = {r["name"]: r["status"] for r in take["regions"] if r["place"] == PLACES_AWS}
    assert (statuses["us-east-2"], statuses["af-south-1"], statuses["ap-east-1"]) == (
        "on",
        "off",
        "changing",
    )
    assert any(r["place"] == PLACES_GCP and r["zones"] for r in take["regions"])
    assert take["session_pauses"] == []
    assert take["access_keys_used"] == ["example-access-key-id"]  # the session's own
    assert any("af-south-1" in limit for limit in take["limits"])
    assert any("would-bill" in limit for limit in take["limits"])
    assert re.fullmatch(r"[0-9]{2}:[0-9]{2}:[0-9]{2}", take["took"])
    # what each call ended as
    calls = _lines_of(directory / "calls.jsonl")
    assert {(c["call"], c["region"]) for c in calls if c["outcome"] == "would-bill"} == {
        ("aws:s3:ListBuckets", "global")
    }
    assert any(c["reason"] == "truncated" for c in calls)


def test_google_calls_where_the_regions_were_not_read_are_unread(
    checkout: Path,
    world: World,
    clouds: Clock,
    gh: FakeGh,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # T092: the project's regions cannot be read; its regional call is unread at
    # `-`, by the reason the regions' list was given, and the take counts it
    regional = "gcp:compute.v1:compute.regionDiskTypes.list"
    monkeypatch.setitem(globals(), "GCP_CALLS", (*GCP_CALLS, regional))
    world.gcp["https://compute.googleapis.com/compute/v1/projects/example-project/regions"] = [
        {"status": 403, "body": {"error": {"status": "PERMISSION_DENIED", "details": []}}}
    ]
    st = store_of(checkout)
    st.mkdir(parents=True)
    (st / "decisions.yaml").write_text(ALLOW_STATE_FILES, encoding="utf-8")
    code, out, err = run(["take"], checkout, capsys, monkeypatch)
    assert code == 0, err
    (directory,) = _takes(st)
    calls = {(c["call"], c["region"]): c for c in _lines_of(directory / "calls.jsonl")}
    assert (calls[(regional, "-")]["outcome"], calls[(regional, "-")]["reason"]) == (
        "unread",
        "access-refused",
    )
    unread = _lines_of(directory / "unread.jsonl")
    assert any(u["call"] == regional and u["region"] == "-" for u in unread)
    # FR-004 as amended on 2026-12-16: the seven lines count what asks; the regional
    # call no record or declaration can name is reported, in the store alone
    asking = [u for u in unread if classify.asks(u)]
    assert f"unread: {len(asking)}" in out and 0 < len(asking) < len(unread)
    assert not classify.asks(next(u for u in unread if u.get("call") == regional))
    findings = json.loads((directory / "findings.json").read_text(encoding="utf-8"))
    assert sum(findings["reported_unread"].values()) == len(unread) - len(asking)
    take = json.loads((directory / "take.json").read_text(encoding="utf-8"))
    assert any("regions of gcp:example-project" in limit for limit in take["limits"])


def test_a_google_service_that_is_off_names_the_project_by_its_id_and_is_not_unread(
    checkout: Path,
    world: World,
    clouds: Clock,
    gh: FakeGh,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # T113: a service that is not enabled answers SERVICE_DISABLED naming the project
    # by the id the request was counted against; the take knows the project by its id
    # as well as its number, so the call is answered-empty and not unread
    accounts = "gcp:iam.v1:iam.projects.serviceAccounts.list"
    monkeypatch.setitem(globals(), "GCP_CALLS", (*GCP_CALLS, accounts))
    world.gcp["https://iam.googleapis.com/v1/projects/example-project/serviceAccounts"] = [
        {
            "status": 403,
            "body": {
                "error": {
                    "code": 403,
                    "status": "PERMISSION_DENIED",
                    "details": [
                        {
                            "@type": "type.googleapis.com/google.rpc.ErrorInfo",
                            "reason": "SERVICE_DISABLED",
                            "domain": "googleapis.com",
                            "metadata": {"consumer": "projects/example-project"},
                        }
                    ],
                }
            },
        }
    ]
    st = store_of(checkout)
    st.mkdir(parents=True)
    (st / "decisions.yaml").write_text(ALLOW_STATE_FILES, encoding="utf-8")
    code, _, err = run(["take"], checkout, capsys, monkeypatch)
    assert code == 0, err
    (directory,) = _takes(st)
    calls = {(c["call"], c["region"]): c for c in _lines_of(directory / "calls.jsonl")}
    assert (calls[(accounts, "global")]["outcome"], calls[(accounts, "global")]["reason"]) == (
        "answered-empty",
        "service-not-enabled",
    )
    assert not any(u.get("call") == accounts for u in _lines_of(directory / "unread.jsonl"))


def test_a_google_call_whose_api_has_only_the_location_global_is_read_there(
    checkout: Path,
    world: World,
    clouds: Clock,
    gh: FakeGh,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # T114: the workload identity pools are asked for at `global`, not with the
    # wildcard IAM refuses; the pool the project holds is listed as a resource
    pools = "gcp:iam.v1:iam.projects.locations.workloadIdentityPools.list"
    monkeypatch.setitem(globals(), "GCP_CALLS", (*GCP_CALLS, pools))
    iam = "https://iam.googleapis.com/v1/projects/example-project/locations"
    name = "projects/111111111111/locations/global/workloadIdentityPools/example-pool"
    world.gcp[f"{iam}/global/workloadIdentityPools"] = [
        {"status": 200, "body": {"workloadIdentityPools": [{"name": name, "state": "ACTIVE"}]}}
    ]
    world.gcp[f"{iam}/-/workloadIdentityPools"] = [
        {"status": 400, "body": {"error": {"code": 400, "status": "INVALID_ARGUMENT"}}}
    ]
    st = store_of(checkout)
    st.mkdir(parents=True)
    (st / "decisions.yaml").write_text(ALLOW_STATE_FILES, encoding="utf-8")
    code, _, err = run(["take"], checkout, capsys, monkeypatch)
    assert code == 0, err
    (directory,) = _takes(st)
    calls = {(c["call"], c["region"]): c for c in _lines_of(directory / "calls.jsonl")}
    assert calls[(pools, "global")]["outcome"] == "answered"
    found = [r for r in _lines_of(directory / "resources.jsonl") if r["identifier"] == name]
    assert [r["region"] for r in found] == ["global"]


def test_a_region_reading_the_account_refuses_is_read_by_the_other(
    checkout: Path,
    world: World,
    clouds: Clock,
    gh: FakeGh,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # T102: `account:ListRegions` refused; the regions are read by
    # `ec2:DescribeRegions` alone, the take says so, and it settles
    world.refused = {"account:ListRegions"}
    st = store_of(checkout)
    st.mkdir(parents=True)
    (st / "decisions.yaml").write_text(ALLOW_STATE_FILES, encoding="utf-8")
    code, _, err = run(["take"], checkout, capsys, monkeypatch)
    assert code == 0, err
    (directory,) = _takes(st)
    take = json.loads((directory / "take.json").read_text(encoding="utf-8"))
    assert take["state"] == "settled"
    assert any(
        limit.startswith(f"account:ListRegions could not be read for {PLACES_AWS}: ")
        and "AccessDeniedException" in limit
        and limit.endswith("the regions' status is read by the other reading alone")
        for limit in take["limits"]
    )
    aws_regions = [r for r in take["regions"] if r["place"] == PLACES_AWS]
    assert any(r["name"] != "global" for r in aws_regions)
    assert all(
        "account:ListRegions refused: AccessDeniedException" in r["status_source"]
        for r in aws_regions
        if r["name"] != "global"
    )
    calls = _lines_of(directory / "calls.jsonl")
    assert not any(c["region"] == "-" and c["call"].startswith("aws:") for c in calls)


def test_aws_calls_where_neither_region_reading_answers_are_unread(
    checkout: Path,
    world: World,
    clouds: Clock,
    gh: FakeGh,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # T102: both region readings refused; the global calls are made, every regional
    # call is unread at `-` by the refusal's reason, and the take counts them
    world.refused = {"account:ListRegions", "ec2:DescribeRegions"}
    st = store_of(checkout)
    st.mkdir(parents=True)
    (st / "decisions.yaml").write_text(ALLOW_STATE_FILES, encoding="utf-8")
    code, out, err = run(["take"], checkout, capsys, monkeypatch)
    assert code == 0, err
    (directory,) = _takes(st)
    calls = {(c["call"], c["region"]): c for c in _lines_of(directory / "calls.jsonl")}
    regional = "aws:ec2:DescribeVolumes"
    assert (calls[(regional, "-")]["outcome"], calls[(regional, "-")]["reason"]) == (
        "unread",
        "access-refused",
    )
    assert calls[("aws:iam:ListRoles", "global")]["attempts"] >= 1  # the global call is made
    assert not any(c["call"] == regional and c["region"] != "-" for c in calls.values())
    unread = _lines_of(directory / "unread.jsonl")
    assert any(u["call"] == regional and u["region"] == "-" for u in unread)
    # a record can name a volume: its call left unread asks for the operator
    asking = [u for u in unread if classify.asks(u)]
    assert classify.asks(next(u for u in unread if u.get("call") == regional))
    assert f"unread: {len(asking)}" in out and 0 < len(asking) < len(unread)
    take = json.loads((directory / "take.json").read_text(encoding="utf-8"))
    assert take["state"] == "settled"
    assert sum("every regional call is unread" in limit for limit in take["limits"]) == 2


# ----------------------------- the regions a take reads (T117, T124, T129)
#
# FR-002 as amended on 2026-12-16; the operator: "By default, if no restrictions are
# provided, go ahead and read every region. But if I constrain the read, then only
# read the constrained whitelist of regions." And, of where the list is written:
# "The settings: element should have a type (gcp, aws, azure, etc...) and an account
# configuraton including whatever identifiers are needed for that cloud under that,
# and then a "regions:" field under accounts". The synthetic AWS account has eight
# regions and the Google project two; the fixture tree declares a runtime in
# `us-east-2` and one in `us-east1`.

REGIONAL = "gcp:compute.v1:compute.regionDiskTypes.list"
ZONAL = "gcp:compute.v1:compute.instantSnapshotGroups.list"
VOLUMES_CALL = "aws:ec2:DescribeVolumes"


def _restricted_to(
    aws: tuple[str, ...] | None = None,
    gcp: tuple[str, ...] | None = None,
    *,
    account: str = ACCOUNT_ID,
    project: str = PROJECT_ID,
    profile: str | None = None,
) -> str:
    """``decisions.yaml`` whose settings name the AWS account, the Google Cloud
    project, or both, each with the regions given (``()``: the entry alone, with no
    ``regions``), the AWS account with its ``profile`` when one is given. The first
    entry is on line 5; with both and no ``profile``, the second is on line 9 when
    the first has its ``regions`` and on line 8 when it has none."""

    def entry(named_by: str, name: str, regions: tuple[str, ...]) -> list[str]:
        lines = [f'      - {named_by}: "{name}"']
        if profile is not None and named_by == "account_id":
            lines.append(f'        profile: "{profile}"')
        if regions:
            listed = ", ".join(f'"{region}"' for region in regions)
            lines.append(f"        regions: [{listed}]")
        return lines

    lines = ["settings:"]
    if aws is not None:
        lines += ["  aws:", "    accounts:", *entry("account_id", account, aws)]
    if gcp is not None:
        lines += ["  gcp:", "    accounts:", *entry("project_id", project, gcp)]
    return ALLOW_STATE_FILES.replace("version: 1\n", "version: 1\n" + "\n".join(lines) + "\n")


def _regions_of(directory: Path, call: str) -> set[str]:
    return {c["region"] for c in _lines_of(directory / "calls.jsonl") if c["call"] == call}


def test_with_no_list_a_take_reads_every_region(
    checkout: Path,
    clouds: Clock,
    gh: FakeGh,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(globals(), "GCP_CALLS", (*GCP_CALLS, REGIONAL, ZONAL))
    code, out, err = run(["take"], checkout, capsys, monkeypatch)
    assert code == 0, err
    (directory,) = _takes(store_of(checkout))
    take = json.loads((directory / "take.json").read_text(encoding="utf-8"))
    assert take["restriction"] is None
    assert not any(r.get("left_out") for r in take["regions"])
    assert len(_regions_of(directory, VOLUMES_CALL)) == 8
    assert _regions_of(directory, REGIONAL) == {"us-east1", "us-west1"}
    assert _regions_of(directory, ZONAL) == {"us-east1-b", "us-east1-c", "us-west1-a"}
    assert "regions: restricted" not in err.splitlines()


def test_a_restricted_take_makes_its_per_region_calls_in_the_listed_regions_alone(
    checkout: Path,
    clouds: Clock,
    gh: FakeGh,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(globals(), "GCP_CALLS", (*GCP_CALLS, REGIONAL, ZONAL))
    st = store_of(checkout)
    st.mkdir(parents=True)
    (st / "decisions.yaml").write_text(
        _restricted_to(aws=("us-east-2",), gcp=("us-east1",)), encoding="utf-8"
    )
    code, out, err = run(["take"], checkout, capsys, monkeypatch)
    assert code == 0, err
    (directory,) = _takes(st)
    assert _regions_of(directory, VOLUMES_CALL) == {"us-east-2"}
    assert _regions_of(directory, REGIONAL) == {"us-east1"}
    assert _regions_of(directory, ZONAL) == {"us-east1-b", "us-east1-c"}  # zones follow
    # what belongs to no region, and a call that answers for every region, are read
    assert _regions_of(directory, "aws:iam:ListRoles") == {"global"}
    assert _regions_of(directory, "gcp:compute.v1:compute.disks.aggregatedList") == {"global"}
    take = json.loads((directory / "take.json").read_text(encoding="utf-8"))
    # each restricted place with its own regions; there is no one list over both
    assert take["restriction"] == {
        "places": {PLACES_AWS: ["us-east-2"], PLACES_GCP: ["us-east1"]},
    }
    left_out = {(r["place"], r["name"]) for r in take["regions"] if r.get("left_out")}
    assert (PLACES_GCP, "us-west1") in left_out and len(left_out) == 8
    assert not any(name in ("global", "us-east-2", "us-east1") for _, name in left_out)
    # a region left out is neither read nor unread: no line of the take names it
    names = {name for _, name in left_out} | {"us-west1-a"}
    for file in ("calls.jsonl", "unread.jsonl", "empty-answers.jsonl", "resources.jsonl"):
        assert not [row for row in _lines_of(directory / file) if row.get("region") in names]
    assert not any("is off" in limit for limit in take["limits"])  # af-south-1 is left out
    for cloud in ("aws", "gcp"):
        said = [x for x in take["limits"] if f"restricted by settings.{cloud}.accounts" in x]
        assert len(said) == 1, cloud
    # the take, and every later subcommand, says that it was restricted, and no more
    lines = err.splitlines()
    urgent_at = next(n for n, line in enumerate(lines) if line.startswith("urgent: "))
    assert lines[urgent_at + 1] == "regions: restricted"
    assert_streams(out, err, st, code=code)
    for argv in (["classify"], ["check"], ["compare"], ["teardown-list"]):
        code, out, err = run(argv, checkout, capsys, monkeypatch)
        lines = err.splitlines()
        urgent_at = next(n for n, line in enumerate(lines) if line.startswith("urgent: "))
        assert lines[urgent_at + 1] == "regions: restricted", argv
        assert_streams(out, err, st, code=code)
    for stream in (out, err):
        assert "us-west1" not in stream and "af-south-1" not in stream


@pytest.mark.parametrize(
    "gcp",
    [
        pytest.param(None, id="no entry for the project"),
        pytest.param((), id="an entry with no regions"),
    ],
)
def test_an_account_with_no_entry_or_no_regions_is_read_whole(
    gcp: tuple[str, ...] | None,
    checkout: Path,
    clouds: Clock,
    gh: FakeGh,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # each account's list is its own: restricting AWS does not restrict Google Cloud
    monkeypatch.setitem(globals(), "GCP_CALLS", (*GCP_CALLS, REGIONAL))
    st = store_of(checkout)
    st.mkdir(parents=True)
    (st / "decisions.yaml").write_text(
        _restricted_to(aws=("us-east-2", "us-east-1"), gcp=gcp), encoding="utf-8"
    )
    code, _, err = run(["take"], checkout, capsys, monkeypatch)
    assert code == 0, err
    (directory,) = _takes(st)
    assert _regions_of(directory, VOLUMES_CALL) == {"us-east-1", "us-east-2"}
    assert _regions_of(directory, REGIONAL) == {"us-east1", "us-west1"}
    take = json.loads((directory / "take.json").read_text(encoding="utf-8"))
    assert take["restriction"] == {"places": {PLACES_AWS: ["us-east-1", "us-east-2"]}}
    assert not any(r.get("left_out") for r in take["regions"] if r["place"] == PLACES_GCP)
    assert "regions: restricted" in err.splitlines()


def test_accounts_with_no_regions_restrict_nothing(
    checkout: Path,
    clouds: Clock,
    gh: FakeGh,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(globals(), "GCP_CALLS", (*GCP_CALLS, REGIONAL))
    st = store_of(checkout)
    st.mkdir(parents=True)
    (st / "decisions.yaml").write_text(_restricted_to(aws=(), gcp=()), encoding="utf-8")
    code, _, err = run(["take"], checkout, capsys, monkeypatch)
    assert code == 0, err
    (directory,) = _takes(st)
    assert len(_regions_of(directory, VOLUMES_CALL)) == 8
    assert _regions_of(directory, REGIONAL) == {"us-east1", "us-west1"}
    take = json.loads((directory / "take.json").read_text(encoding="utf-8"))
    assert take["restriction"] is None
    assert not any(r.get("left_out") for r in take["regions"])
    assert "regions: restricted" not in err.splitlines()


@pytest.mark.parametrize(
    ("aws", "gcp", "sentence"),
    [
        (
            ("us-east-2", "us-nowhere-9", "moon-base-1"),
            None,
            "settings.aws.accounts names a region the account does not have: "
            "moon-base-1, us-nowhere-9",
        ),
        # a region of the other cloud is no region of this account
        (
            ("us-east-2", "us-east1"),
            ("us-east1",),
            "settings.aws.accounts names a region the account does not have: us-east1",
        ),
        (
            None,
            ("us-east1", "us-east-2"),
            "settings.gcp.accounts names a region the account does not have: us-east-2",
        ),
        (
            ("global",),
            None,
            "settings.aws.accounts names a region the account does not have: global",
        ),
        (("us-east-1",), None, "settings.aws.accounts leaves out a declared region: us-east-2"),
        (None, ("us-west1",), "settings.gcp.accounts leaves out a declared region: us-east1"),
        # the first entry the take cannot follow, in the file's order
        (
            ("us-east-1",),
            ("us-nowhere1",),
            "settings.aws.accounts leaves out a declared region: us-east-2",
        ),
        (
            ("us-east-2",),
            ("us-west1",),
            "settings.gcp.accounts leaves out a declared region: us-east1",
        ),
    ],
)
def test_a_list_the_take_cannot_follow_is_refused_and_no_take_is_made(
    aws: tuple[str, ...] | None,
    gcp: tuple[str, ...] | None,
    sentence: str,
    checkout: Path,
    clouds: Clock,
    gh: FakeGh,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # the operator's decision of 2026-12-16: "Stop at once, name the region"
    st = store_of(checkout)
    st.mkdir(parents=True)
    (st / "decisions.yaml").write_text(_restricted_to(aws=aws, gcp=gcp), encoding="utf-8")
    code, out, err = run(["take"], checkout, capsys, monkeypatch)
    assert (code, out) == (9, "")
    assert err.splitlines()[-1] == f"refused: {sentence}"
    assert _takes(st) == []  # no take is started
    assert_streams(out, err, st, code=code)


@pytest.mark.parametrize(
    ("settings", "sentence"),
    [
        # a runtime of the fixture tree names this account; bootstrap.yaml does not
        (
            {"aws": ("us-east-2",), "account": EXAMPLE_ACCOUNT_ID},
            "settings.aws.accounts names an account the inventory does not read: line 5",
        ),
        (
            {"aws": (), "account": EXAMPLE_ACCOUNT_ID},
            "settings.aws.accounts names an account the inventory does not read: line 5",
        ),
        (
            {"gcp": ("us-east1",), "project": "another-project"},
            "settings.gcp.accounts names an account the inventory does not read: line 5",
        ),
        (
            {"aws": ("us-east-2",), "gcp": (), "project": "another-project"},
            "settings.gcp.accounts names an account the inventory does not read: line 9",
        ),
    ],
)
def test_an_account_the_inventory_does_not_read_is_refused_before_any_call(
    settings: dict[str, Any],
    sentence: str,
    checkout: Path,
    world: World,
    clouds: Clock,
    gh: FakeGh,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # were a session asked for first, this one, signed in elsewhere, would be the
    # refusal (exit 7): the settings are checked against the tree alone, before it
    world.account = OTHER_ACCOUNT_ID
    st = store_of(checkout)
    st.mkdir(parents=True)
    (st / "decisions.yaml").write_text(_restricted_to(**settings), encoding="utf-8")
    code, out, err = run(["take"], checkout, capsys, monkeypatch)
    assert (code, out) == (9, "")
    assert err.splitlines()[-1] == f"refused: {sentence}"
    # the refusal names the line, never the account or the project
    assert EXAMPLE_ACCOUNT_ID not in err and "another-project" not in err
    assert _takes(st) == []
    assert_streams(out, err, st, code=code)


@pytest.mark.parametrize(
    ("profile", "named_by"),
    [
        pytest.param("example-readonly", "settings.aws.accounts", id="the account's profile"),
        pytest.param(None, "cfg/runtime-builders.yml runtime", id="the runtime's profile"),
    ],
)
def test_a_take_signs_in_to_aws_under_its_accounts_profile(
    profile: str | None,
    named_by: str,
    checkout: Path,
    world: World,
    clouds: Clock,
    gh: FakeGh,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # decision D5, and the operator of 2026-12-16: "aws_profile: should become a
    # "profile" element under a given account". The probe, the regions, the state
    # files and the sweep all go under it; with none, under the runtime's, as before
    st = store_of(checkout)
    st.mkdir(parents=True)
    (st / "decisions.yaml").write_text(
        _restricted_to(aws=("us-east-2",), profile=profile), encoding="utf-8"
    )
    code, _, err = run(["take"], checkout, capsys, monkeypatch)
    assert code == 0, err
    (directory,) = _takes(st)
    take = json.loads((directory / "take.json").read_text(encoding="utf-8"))
    (aws,) = [p for p in take["places"] if p["id"] == PLACES_AWS]
    assert aws["profile"] == (profile or "example-profile")
    assert aws["profile_from"].startswith(named_by)
    assert world.profiles and set(world.profiles) == {profile or "example-profile"}
    state_files = [r for r in _lines_of(directory / "requests.jsonl") if r.get("bucket")]
    assert state_files  # the records were read, under that same sign-in


def test_a_restriction_is_not_laid_over_a_place_whose_regions_were_not_read(
    checkout: Path,
    world: World,
    clouds: Clock,
    gh: FakeGh,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # T102 beside T124: both region readings refused; the list cannot be checked
    # against the account's regions, every regional call is unread at `-` as before,
    # and the take says so among its limits
    world.refused = {"account:ListRegions", "ec2:DescribeRegions"}
    st = store_of(checkout)
    st.mkdir(parents=True)
    (st / "decisions.yaml").write_text(
        _restricted_to(aws=("us-east-2",), gcp=("us-east1",)), encoding="utf-8"
    )
    code, _, err = run(["take"], checkout, capsys, monkeypatch)
    assert code == 0, err
    (directory,) = _takes(st)
    assert _regions_of(directory, VOLUMES_CALL) == {"-"}
    take = json.loads((directory / "take.json").read_text(encoding="utf-8"))
    assert take["restriction"] == {"places": {PLACES_GCP: ["us-east1"]}}
    assert any("settings.aws.accounts could not be laid over" in limit for limit in take["limits"])


class _Terminal(io.StringIO):
    def isatty(self) -> bool:
        return True


def test_progress_is_shown_only_on_a_terminal() -> None:
    # T096: `progress: NN% HH:MM:SS`, each place an equal share, never backwards
    start = datetime.datetime(2026, 12, 12, tzinfo=datetime.UTC)
    clock = Clock(start)
    terminal = _Terminal()
    shown = cli._Progress(2, start, clock, terminal)
    first, second = shown.of_place(0), shown.of_place(1)
    assert first is not None and second is not None
    for done in range(1, 5):
        first(done, 4)
    for done in range(1, 3):
        second(done, 2)
    lines = terminal.getvalue().splitlines()
    assert [line.split()[1] for line in lines] == ["12%", "25%", "37%", "50%", "75%", "100%"]
    shape = next(s for s in _SHAPES if s.startswith("progress"))
    assert all(re.fullmatch(shape, line) for line in lines)
    piped = io.StringIO()
    assert cli._Progress(2, start, clock, piped).of_place(0) is None


PLACES_AWS = f"aws:{ACCOUNT_ID}"
PLACES_GCP = "gcp:example-project"


def test_a_workflow_run_started_leaves_the_take_unsettled(
    checkout: Path,
    clouds: Clock,
    gh: FakeGh,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    gh.answer(
        workflow_runs({"status": "completed"}),
        workflow_runs(
            {
                "status": "in_progress",
                "created_at": "2026-12-12T00:00:30Z",
                "run_started_at": "2026-12-12T00:00:30Z",
            }
        ),
    )
    code, out, err = run(["take"], checkout, capsys, monkeypatch)
    assert code == 4
    assert out == ""
    assert "take: unsettled: a workflow run started" in err.splitlines()
    (directory,) = _takes(store_of(checkout))
    take = json.loads((directory / "take.json").read_text(encoding="utf-8"))
    assert (take["state"], take["unsettled_because"]) == ("unsettled", "a workflow run started")
    assert_streams(out, err, store_of(checkout), code=code)
    # the seven lines of an unsettled take are dashes
    assert cli.seven_counts(store_of(checkout)) == ["-"] * 7


def test_records_that_moved_leave_the_take_unsettled(
    checkout: Path,
    clouds: Clock,
    gh: FakeGh,
    world: World,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    st = store_of(checkout)
    st.mkdir(parents=True)
    (st / "decisions.yaml").write_text(ALLOW_STATE_FILES, encoding="utf-8")
    world.moved = True
    code, _, err = run(["take"], checkout, capsys, monkeypatch)
    assert (code, "take: unsettled: records moved" in err.splitlines()) == (4, True)


def test_an_interrupted_take_is_unsettled_with_no_end(
    checkout: Path,
    clouds: Clock,
    gh: FakeGh,
    world: World,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    world.interrupt_on = "ec2:DescribeVolumes"
    code, out, err = run(["take"], checkout, capsys, monkeypatch)
    assert (code, out) == (4, "")
    assert "take: unsettled: interrupted" in err.splitlines()
    (directory,) = _takes(store_of(checkout))
    take = json.loads((directory / "take.json").read_text(encoding="utf-8"))
    assert take["ended"] is None
    assert (take["state"], take["unsettled_because"]) == ("unsettled", "interrupted")
    assert not cli.is_settled(directory)


@pytest.mark.parametrize("why", ["ci", "session", "operator", "store"])
def test_refusals_come_before_a_takes_directory(
    why: str,
    make_checkout: Callable[..., Path],
    clouds: Clock,
    gh: FakeGh,
    world: World,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = make_checkout(ignore_private=(why != "store"))
    st = store_of(root)
    if why == "ci":
        gh.answer(workflow_runs({"status": "in_progress"}))
    elif why == "session":
        world.account = OTHER_ACCOUNT_ID
    elif why == "operator":
        st.mkdir(parents=True)
        (st / "decisions.yaml").write_text("version: 1\nallow: [\n", encoding="utf-8")
    code, out, err = run(["take"], root, capsys, monkeypatch)
    assert code == {"ci": 3, "session": 7, "operator": 9, "store": 5}[why]
    assert out == ""
    assert _takes(st) == []
    assert_streams(out, err, st, code=code)


def test_a_second_take_is_a_new_one_and_the_first_is_not_rewritten(
    checkout: Path,
    clouds: Clock,
    gh: FakeGh,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run(["take"], checkout, capsys, monkeypatch)
    (first,) = _takes(store_of(checkout))
    before = {p.name: p.read_bytes() for p in first.iterdir()}
    code, _, _ = run(["take"], checkout, capsys, monkeypatch)
    assert code == 0
    older, newer = _takes(store_of(checkout))
    assert older == first and newer != first
    assert {p.name: p.read_bytes() for p in first.iterdir()} == before


def test_take_makes_the_outside_copy_or_says_there_is_none(
    checkout: Path,
    tmp_path: Path,
    clouds: Clock,
    gh: FakeGh,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    code, _, err = run(["take"], checkout, capsys, monkeypatch)
    assert code == 0 and "no outside copy: settings.copy_to is not set" in err.splitlines()
    outside = tmp_path / "outside"
    outside.mkdir()
    st = store_of(checkout)
    (st / "decisions.yaml").write_text(
        f"version: 1\nsettings:\n  copy_to: {outside}\n", encoding="utf-8"
    )
    code, _, err = run(["take"], checkout, capsys, monkeypatch)
    assert code == 0 and "no outside copy" not in err
    (copy,) = list(outside.iterdir())
    assert (copy / "decisions.yaml").read_bytes() == (st / "decisions.yaml").read_bytes()


def test_the_same_clouds_twice_compare_to_no_differences(
    checkout: Path,
    clouds: Clock,
    gh: FakeGh,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run(["take"], checkout, capsys, monkeypatch)
    run(["take"], checkout, capsys, monkeypatch)
    older, newer = _takes(store_of(checkout))
    code, out, err = run(["compare", "--against", older.name], checkout, capsys, monkeypatch)
    assert code == 0
    assert assert_seven_lines(out)[6] == "0"  # SC-001
    path = newer / f"comparison-against-{older.name}.json"
    assert f"comparison: {os.path.relpath(path, checkout)}" in err.splitlines()
    assert json.loads(path.read_text(encoding="utf-8"))["differences"] == 0
    assert_streams(out, err, store_of(checkout), code=code)


def test_compare_exits_0_whatever_the_number(
    checkout: Path,
    clouds: Clock,
    gh: FakeGh,
    world: World,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run(["take"], checkout, capsys, monkeypatch)
    for entry in world.aws_lists.values():
        if isinstance(entry, dict) and entry.get("operation") == "DescribeVolumes":
            entry["pages"] = [{"response": {"Volumes": []}}]
    run(["take"], checkout, capsys, monkeypatch)
    older, _ = _takes(store_of(checkout))
    code, out, _ = run(["compare", "--against", older.name], checkout, capsys, monkeypatch)
    assert code == 0
    assert int(assert_seven_lines(out)[6]) > 0


def test_proof_of_a_take_passes(
    checkout: Path,
    clouds: Clock,
    gh: FakeGh,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run(["take"], checkout, capsys, monkeypatch)
    code, out, err = run(["proof"], checkout, capsys, monkeypatch)
    assert (code, out) == (0, "")
    assert err.splitlines()[0] == "proof: passed"
    (directory,) = _takes(store_of(checkout))
    assert json.loads((directory / "proof.json").read_text(encoding="utf-8"))["result"] == "passed"
    assert_streams(out, err, store_of(checkout), code=code)


@pytest.mark.parametrize(
    "argv", [("take",), ("proof",), ("compare",), ("compare", "--against")], ids=" ".join
)
def test_no_cloud_subcommand_prints_a_marker_string(
    argv: tuple[str, ...],
    checkout: Path,
    clouds: Clock,
    gh: FakeGh,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run(["take"], checkout, capsys, monkeypatch)
    run(["take"], checkout, capsys, monkeypatch)
    older, _ = _takes(store_of(checkout))
    assert any(
        m in (_takes(store_of(checkout))[1] / "resources.jsonl").read_text(encoding="utf-8")
        for m in MARKERS
    )
    full = [*argv, older.name] if argv[-1] == "--against" else list(argv)
    code, out, err = run(full, checkout, capsys, monkeypatch)
    assert_streams(out, err, store_of(checkout), code=code)


# ======================================================== classify (T053)
#
# contracts/cli.md "`classify`", `take` step 10; FR-010, FR-012; decision D7.


def _unowned() -> dict[str, Any]:
    """A resource that bills and that nothing owns: an urgent finding."""
    return resource(
        PLACES_AWS, "us-east-2", "aws:ec2:DescribeVolumes:Volumes", "vol-0ccccccccccccccc1",
        bills="yes", marks={},
    )  # fmt: skip


def _no_cloud(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """``cli.CLOUDS`` whose senders are never to be made: each one made is noted."""
    made: list[str] = []

    def sender(name: str) -> Callable[..., Any]:
        def make(*_args: Any, **_kwargs: Any) -> Any:
            made.append(name)
            raise AssertionError(f"a {name} sender was made")

        return make

    monkeypatch.setattr(
        cli,
        "CLOUDS",
        lambda: cli.Clouds(
            aws_sender=sender("aws"),
            gcp_sender=sender("gcp"),
            catalogues=cli.committed_catalogues,
        ),
    )
    return made


STALE_PLACE = (
    "version: 1\nplace:\n  - ref: p-0001\n"
    f'    resource: "{PLACES_AWS}/us-east-2/aws:ec2:DescribeVolumes:Volumes/'
    'vol-0ffffffffffffff00"\n'
    '    class: "shared, kept"\n    why: "gone"\n    on: 2026-12-12\n'
)
# The unowned volume kept as shared: a finding on it counts (FR-010 as amended).
KEPT_PLACE = (
    "  - ref: p-0002\n"
    f'    resource: "{PLACES_AWS}/us-east-2/aws:ec2:DescribeVolumes:Volumes/'
    'vol-0ccccccccccccccc1"\n'
    '    class: "shared, kept"\n    why: "kept"\n    on: 2026-12-12\n'
)


def test_classify_makes_no_call_and_prints_what_awaits_the_operator(
    checkout: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    made = _no_cloud(monkeypatch)
    st = store_of(checkout)
    directory = write_take(st, resources=[*synthetic_resources(), _unowned()])
    (st / "decisions.yaml").write_text(STALE_PLACE + KEPT_PLACE, encoding="utf-8")
    code, out, err = run(["classify"], checkout, capsys, monkeypatch)
    assert code == 0, err
    assert made == []
    values = assert_seven_lines(out)
    assert values[6] == "-"
    lines = err.splitlines()
    assert "urgent: 1" in lines
    assert f"urgent details: {os.path.relpath(directory / 'urgent.json', checkout)}" in lines
    assert f"to decide: {os.path.relpath(directory / 'to-decide.yaml', checkout)}" in lines
    assert "stale: 1 decisions, 0 shared entries" in lines
    assert lines.index("urgent: 1") < lines.index("stale: 1 decisions, 0 shared entries")
    assert (directory / "classes-1.jsonl").is_file()
    assert_streams(out, err, st, code=code)
    # a second run writes a new classification beside the first
    code, _, _ = run(["classify"], checkout, capsys, monkeypatch)
    assert code == 0 and (directory / "classes-2.jsonl").is_file()


def test_an_urgent_finding_on_what_is_not_this_configurations_is_kept_and_not_counted(
    checkout: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    # FR-010 as amended on 2026-12-16 (T117, T121): the unowned volume is "not this
    # configuration's" by the rules; its finding is written and asks for nothing
    _no_cloud(monkeypatch)
    st = store_of(checkout)
    directory = write_take(st, resources=[*synthetic_resources(), _unowned()])
    code, out, err = run(["classify"], checkout, capsys, monkeypatch)
    assert code == 0, err
    lines = err.splitlines()
    assert "urgent: 0" in lines
    assert not any(line.startswith("urgent details: ") for line in lines)
    found = json.loads((directory / "urgent.json").read_text(encoding="utf-8"))
    (finding,) = [f for f in found["findings"] if f["resource"] == _unowned()["key"]]
    assert (finding["asks"], finding["decision"]) == (False, None)
    to_decide = (directory / "to-decide.yaml").read_text(encoding="utf-8")
    assert _unowned()["identifier"] not in to_decide
    code, _, err = run(["check"], checkout, capsys, monkeypatch)
    assert "urgent: 0" in err.splitlines() and "urgent" not in _status(err)[1]
    assert_streams(out, err, st, code=code)


def test_classify_prints_no_urgent_details_when_n_is_0(
    checkout: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _no_cloud(monkeypatch)
    st = store_of(checkout)
    write_take(st, calls=[])
    code, out, err = run(["classify"], checkout, capsys, monkeypatch)
    assert code == 0, err
    lines = err.splitlines()
    assert "urgent: 0" in lines
    assert not any(line.startswith(("urgent details: ", "stale: ")) for line in lines)
    assert_streams(out, err, st, code=code)


def test_classify_of_an_unsettled_take_is_refused(
    checkout: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _no_cloud(monkeypatch)
    st = store_of(checkout)
    write_take(st, settled=False)
    code, out, err = run(["classify"], checkout, capsys, monkeypatch)
    assert (code, out) == (6, "")
    assert err.splitlines()[-1] == "refused: the take is unsettled"
    assert not list((st / "takes" / DEFAULT_TAKE_ID).glob("classes-*.jsonl"))


@pytest.mark.parametrize("why", ["store", "operator", "mark"])
def test_classify_refusals(
    why: str,
    make_checkout: Callable[..., Path],
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _no_cloud(monkeypatch)
    root = make_checkout(ignore_private=(why != "store"))
    st = store_of(root)
    resources = synthetic_resources()
    if why == "mark":
        for item in resources:
            if item.get("record_ref") and isinstance(item.get("marks"), dict):
                item["marks"] = {**item["marks"], "csis_config": "another-config"}
    write_take(st, resources=resources)
    if why == "operator":
        (st / "decisions.yaml").write_text("version: 1\nplace: [\n", encoding="utf-8")
    code, out, err = run(["classify"], root, capsys, monkeypatch)
    assert code == {"store": 5, "operator": 9, "mark": 9}[why]
    assert out == ""
    if why == "mark":
        assert err.splitlines()[-1] == (
            "refused: no recorded resource carries the mark this script computed"
        )
    assert_streams(out, err, st, code=code)


def test_classify_names_a_take_or_takes_the_latest(
    checkout: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _no_cloud(monkeypatch)
    st = store_of(checkout)
    older = write_take(st, take_id=OLDER_TAKE)
    newer = write_take(st, take_id=NEWER_TAKE)
    code, _, _ = run(["classify", "--take", OLDER_TAKE], checkout, capsys, monkeypatch)
    assert code == 0
    assert (older / "classes-1.jsonl").is_file() and not (newer / "classes-1.jsonl").exists()
    code, _, _ = run(["classify"], checkout, capsys, monkeypatch)
    assert code == 0 and (newer / "classes-1.jsonl").is_file()
    code, out, err = run(["classify", "--take", "20261101T000000Z"], checkout, capsys, monkeypatch)
    assert (code, out, err) == (2, "", "")


def test_classify_copies_the_operators_files_outside_when_they_changed(
    checkout: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _no_cloud(monkeypatch)
    st = store_of(checkout)
    write_take(st)
    code, _, err = run(["classify"], checkout, capsys, monkeypatch)
    assert code == 0 and "no outside copy: settings.copy_to is not set" in err.splitlines()
    outside = tmp_path / "outside"
    outside.mkdir()
    (st / "decisions.yaml").write_text(
        f"version: 1\nsettings:\n  copy_to: {outside}\n", encoding="utf-8"
    )
    run(["classify"], checkout, capsys, monkeypatch)
    run(["classify"], checkout, capsys, monkeypatch)  # nothing changed: no second copy
    (copy,) = list(outside.iterdir())
    assert (copy / "decisions.yaml").read_bytes() == (st / "decisions.yaml").read_bytes()


# ============================== compare, accept, check, teardown-list (T062)
#
# contracts/cli.md "`compare`", "`accept`", "`check`", "`teardown-list`"; FR-013,
# FR-009, FR-010, FR-012, FR-015; SC-005; decision D7. The status line of `check`
# names its reasons, separated by ", ", and counts nothing. `teardown-list` prints
# the list's path on standard error as `teardown: <path>`.

import copy  # noqa: E402

import yaml  # noqa: E402

from tests.conftest import MARK_VALUE  # noqa: E402

DECIDED_ON = datetime.date(2026, 12, 12)
SETTLED_CLASS = "shared, kept"


def _settled_rows(resources: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "resource": item["key"], "class": SETTLED_CLASS, "status": "settled",
            "proposed_class": None, "rule": 4, "evidence": "the operator's list: shared.yaml s-1",
            "carried_from": None, "teardown": None,
        }
        for item in resources
    ]  # fmt: skip


def _frozen(st: Path, take_id: str, rows: Sequence[Mapping[str, Any]]) -> None:
    """A classified inventory of ``take_id`` holding ``rows``, as ``accept`` leaves it."""
    frozen = st / "classified" / take_id
    frozen.mkdir(parents=True)
    (frozen / "classes.jsonl").write_text(
        "".join(json.dumps(dict(r), sort_keys=True) + "\n" for r in rows), encoding="utf-8"
    )
    (st / "classified" / "current").write_text(take_id + "\n", encoding="utf-8")


def _passing(st: Path) -> Path:
    """A store where `check` passes: the latest take settled, every resource settled,
    nothing unread, no urgent finding, and the take is the classified inventory."""
    rows = _settled_rows(synthetic_resources())
    directory = write_take(
        st, take_id=NEWER_TAKE, calls=[],
        extra={"classes-1.jsonl": rows, "urgent.json": {"take": NEWER_TAKE, "findings": []}},
    )  # fmt: skip
    _frozen(st, NEWER_TAKE, rows)
    return directory


def _beside(st: Path, *, differences: int, rows: list[dict[str, Any]] | None = None) -> Path:
    """The classified inventory of the older take, and a settled re-take beside it whose
    comparison found ``differences``."""
    settled = _settled_rows(synthetic_resources())
    write_take(st, take_id=OLDER_TAKE, calls=[], extra={"classes-1.jsonl": settled})
    _frozen(st, OLDER_TAKE, settled)
    comparison = {
        "newer": NEWER_TAKE, "older": OLDER_TAKE, "added": [], "removed": [],
        "changed": [], "moved": [], "differences": differences,
    }  # fmt: skip
    return write_take(
        st, take_id=NEWER_TAKE, calls=[],
        extra={
            "classes-1.jsonl": rows if rows is not None else settled,
            "urgent.json": {"take": NEWER_TAKE, "findings": []},
            "comparison.json": comparison,
        },
    )  # fmt: skip


TAKEN_OFF = CHECK_REASONS[-1]


def _status(err: str) -> tuple[str, list[str]]:
    """The status line of `check`, and its reasons."""
    (line,) = [x for x in err.splitlines() if x.startswith("check: ")]
    if line == "check: passed":
        return line, []
    return line, line.removeprefix("check: failed: ").split(", ")


def _tree(directory: Path) -> dict[str, bytes]:
    if not directory.is_dir():
        return {}
    return {
        str(p.relative_to(directory)): p.read_bytes() for p in directory.rglob("*") if p.is_file()
    }


def test_compare_sets_the_take_beside_the_classified_inventory(
    checkout: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _no_cloud(monkeypatch)
    st = store_of(checkout)
    write_take(st, take_id=OLDER_TAKE)
    _frozen(st, OLDER_TAKE, _settled_rows(synthetic_resources()))
    made = resource(PLACES_AWS, "us-east-2", "aws:ec2:DescribeVolumes:Volumes",
                    "vol-0aaaaaaaaaaaaaaa9")  # fmt: skip
    newer = write_take(st, take_id=NEWER_TAKE, resources=[*synthetic_resources()[1:], made])
    code, out, err = run(["compare"], checkout, capsys, monkeypatch)
    assert code == 0, err  # whatever the number: `compare` reports, `check` judges
    assert assert_seven_lines(out)[6] == "2"
    path = newer / "comparison.json"
    assert f"comparison: {os.path.relpath(path, checkout)}" in err.splitlines()
    found = json.loads(path.read_text(encoding="utf-8"))
    assert (found["older"], found["added"]) == (OLDER_TAKE, [made["key"]])
    assert_streams(out, err, st, code=code)


def test_accept_makes_the_take_the_classified_inventory(
    checkout: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _no_cloud(monkeypatch)
    st = store_of(checkout)
    directory = write_take(st, take_id=NEWER_TAKE, calls=[])
    run(["classify"], checkout, capsys, monkeypatch)
    outside = tmp_path / "outside"
    outside.mkdir()
    _decide_all(st, directory, copy_to=outside)
    code, out, err = run(["accept", NEWER_TAKE], checkout, capsys, monkeypatch)
    assert code == 0, err
    values = assert_seven_lines(out)
    assert values[5:] == ["0", "0"]  # nothing unclassified, now with `differences: 0`
    assert any(re.fullmatch(r"urgent: [0-9]+", line) for line in err.splitlines())
    assert (st / "classified" / "current").read_text(encoding="utf-8") == NEWER_TAKE + "\n"
    frozen = st / "classified" / NEWER_TAKE
    assert (frozen / "decisions.yaml").read_bytes() == (st / "decisions.yaml").read_bytes()
    (line,) = (st / "classified" / "history.jsonl").read_text(encoding="utf-8").splitlines()
    assert json.loads(line)["counts"] == values
    # decision D7: the operator's files and the pointer, copied outside
    latest = sorted(outside.iterdir())[-1]
    assert (latest / "current").read_text(encoding="utf-8") == NEWER_TAKE + "\n"
    assert_streams(out, err, st, code=code)
    # accepted again, it writes nothing
    before = _tree(st)
    code, out, err = run(["accept", NEWER_TAKE], checkout, capsys, monkeypatch)
    assert code == 0 and _tree(st) == before
    assert_streams(out, err, st, code=code)


@pytest.mark.parametrize("case", ["unclassified", "not the latest", "unsettled", "no id"])
def test_accept_refusals(
    case: str,
    checkout: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _no_cloud(monkeypatch)
    st = store_of(checkout)
    unowned = resource(PLACES_AWS, "us-east-2", "aws:ec2:DescribeVolumes:Volumes",
                       "vol-0aaaaaaaaaaaaaaa9", marks={"csis_config": MARK_VALUE})  # fmt: skip
    write_take(st, take_id=OLDER_TAKE, calls=[], settled=(case != "unsettled"),
               resources=[*synthetic_resources(), unowned])  # fmt: skip
    if case == "not the latest":
        write_take(st, take_id=NEWER_TAKE, calls=[])
    argv = ["accept"] if case == "no id" else ["accept", OLDER_TAKE]
    code, out, err = run(argv, checkout, capsys, monkeypatch)
    if case == "no id":
        assert (code, out, err) == (2, "", "")  # the take's id is typed out
        return
    assert (code, out) == (6, "")
    last = err.splitlines()[-1]
    if case == "unclassified":
        assert re.fullmatch(r"refused: [1-9][0-9]* unclassified, 0 unconfirmed", last), last
    else:
        assert last == {"not the latest": "refused: that is not the latest take",
                        "unsettled": "refused: the take is unsettled"}[case]  # fmt: skip
    assert not (st / "classified").exists()
    assert_streams(out, err, st, code=code)


def test_check_makes_no_call_and_writes_nothing(
    checkout: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    made = _no_cloud(monkeypatch)
    st = store_of(checkout)
    _beside(st, differences=1)
    outside = tmp_path / "outside"
    outside.mkdir()
    (st / "decisions.yaml").write_text(
        f"version: 1\nsettings:\n  copy_to: {outside}\n", encoding="utf-8"
    )
    before = (_tree(st), _tree(outside))
    code, out, err = run(["check"], checkout, capsys, monkeypatch)
    assert code == 1 and made == []
    assert (_tree(st), _tree(outside)) == before
    assert_streams(out, err, st, code=code)


def test_check_passes_when_all_hold(
    checkout: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _no_cloud(monkeypatch)
    st = store_of(checkout)
    _passing(st)
    code, out, err = run(["check"], checkout, capsys, monkeypatch)
    assert code == 0, err
    assert assert_seven_lines(out)[4:] == ["0", "0", "0"]
    # beside `urgent: N`, the status line is the only line `check` prints
    assert err.splitlines() == ["urgent: 0", "check: passed"]
    assert_streams(out, err, st, code=code)


@pytest.mark.parametrize(
    "reason",
    ["no take", "the latest take is unsettled", "no classified inventory", "unread",
     "unclassified", "differences", "urgent", TAKEN_OFF],
)  # fmt: skip
def test_check_fails_naming_each_reason(
    reason: str,
    checkout: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _no_cloud(monkeypatch)
    st = store_of(checkout)
    rows = _settled_rows(synthetic_resources())
    expected = [reason]
    if reason == "no take":
        expected = ["no take", "no classified inventory"]
    elif reason == "the latest take is unsettled":
        write_take(st, take_id=OLDER_TAKE, calls=[], extra={"classes-1.jsonl": rows})
        _frozen(st, OLDER_TAKE, rows)
        write_take(st, take_id=NEWER_TAKE, settled=False)
    elif reason == "no classified inventory":
        write_take(st, take_id=NEWER_TAKE, calls=[],
                   extra={"classes-1.jsonl": rows, "urgent.json": {"findings": []}})  # fmt: skip
    elif reason == "unread":
        write_take(st, take_id=NEWER_TAKE,
                   extra={"classes-1.jsonl": rows, "urgent.json": {"findings": []}})  # fmt: skip
        _frozen(st, NEWER_TAKE, rows)
    elif reason == "unclassified":
        rows[1] = {**rows[1], "class": None, "status": "unconfirmed"}
        _beside(st, differences=0, rows=rows)
    elif reason == "differences":
        _beside(st, differences=1)
    elif reason == TAKEN_OFF:
        _beside(st, differences=0)
        rows[1] = {**rows[1], "class": "this configuration's, recorded", "rule": 2}
        (st / "classified" / OLDER_TAKE / "classes.jsonl").write_text(
            "".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8"
        )
    else:
        directory = _passing(st)
        found = {"resource": rows[0]["resource"], "rule": "billing-no-owner",
                 "detail": "a kind that bills, and no owner", "decision": None}  # fmt: skip
        (directory / "urgent.json").write_text(
            json.dumps({"take": NEWER_TAKE, "findings": [found]}), encoding="utf-8"
        )
    code, out, err = run(["check"], checkout, capsys, monkeypatch)
    assert code == 1
    line, reasons = _status(err)
    assert reasons == expected, line
    assert not re.search(r"[0-9]", line)  # named, never counted
    assert err.splitlines()[-1] == line and len(err.splitlines()) == 2
    if reason in ("no take", "the latest take is unsettled"):
        assert assert_seven_lines(out) == ["-"] * 7  # `check 2>/dev/null`: the seven alone
    assert_streams(out, err, st, code=code)


def test_teardown_list_is_refused_unless_check_would_pass(
    checkout: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _no_cloud(monkeypatch)
    st = store_of(checkout)
    _beside(st, differences=1)
    code, out, err = run(["teardown-list"], checkout, capsys, monkeypatch)
    assert code == 1
    assert _status(err)[1] == ["differences"]
    assert not (st / "teardown").exists()
    assert_streams(out, err, st, code=code)


def test_teardown_list_writes_the_list_and_prints_its_path(
    checkout: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _no_cloud(monkeypatch)
    st = store_of(checkout)
    directory = _passing(st)
    rows = _settled_rows(synthetic_resources())
    rows[1] = {**rows[1], "class": "this configuration's, recorded", "rule": 2}
    (st / "classified" / NEWER_TAKE / "classes.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8"
    )
    code, out, err = run(["teardown-list"], checkout, capsys, monkeypatch)
    assert code == 0, err
    assert_seven_lines(out)
    path = st / "teardown" / f"teardown-{NEWER_TAKE}.json"
    assert f"teardown: {os.path.relpath(path, checkout)}" in err.splitlines()
    listed = json.loads(path.read_text(encoding="utf-8"))
    assert listed["take"] == NEWER_TAKE
    assert [r["key"] for r in listed["resources"]] == [rows[1]["resource"]]
    assert directory.is_dir()
    assert_streams(out, err, st, code=code)


RESTRICTION = {"restriction": {"places": {PLACES_AWS: ["us-east-2"]}}}


@pytest.mark.parametrize("which", ["the accepted take", "the latest take", "neither"])
def test_teardown_list_says_when_the_inventory_it_is_drawn_from_was_restricted(
    which: str,
    checkout: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # T145: the list is the accepted take's, the counts above it the latest take's
    _no_cloud(monkeypatch)
    st = store_of(checkout)
    _beside(st, differences=0)
    take_id = {"the accepted take": OLDER_TAKE, "the latest take": NEWER_TAKE}.get(which)
    if take_id is not None:
        file = st / "takes" / take_id / "take.json"
        take = json.loads(file.read_text(encoding="utf-8"))
        file.write_text(json.dumps({**take, **RESTRICTION}), encoding="utf-8")
    code, out, err = run(["teardown-list"], checkout, capsys, monkeypatch)
    assert code == 0, err
    assert err.splitlines().count("regions: restricted") == (0 if take_id is None else 1)
    listed = json.loads((st / "teardown" / f"teardown-{OLDER_TAKE}.json").read_text("utf-8"))
    assert listed["restricted"] is (which == "the accepted take")
    assert_streams(out, err, st, code=code)


OPEN_RULE = resource(
    PLACES_AWS, "us-east-2", "aws:ec2:DescribeSecurityGroupRules:SecurityGroupRules",
    "sgr-0aaaaaaaaaaaaaaa1", marks={"csis_config": MARK_VALUE},
    other={"IsEgress": False, "CidrIpv4": "0.0.0.0/0", "FromPort": 22, "ToPort": 22},
)  # fmt: skip


def _placed(st: Path, *entries: tuple[str, str, str]) -> None:
    """``decisions.yaml`` with a ``place`` for each resource: its key, its class, and
    ``teardown`` when it is not empty."""
    lines = ["version: 1"] + (["place:"] if entries else [])
    for n, (key, cls, teardown_) in enumerate(entries, 1):
        lines += [f"  - ref: p-{n:04d}", f'    resource: "{key}"', f'    class: "{cls}"',
                  '    why: "the case decides"', f"    on: {DECIDED_ON}"]  # fmt: skip
        lines += [f"    teardown: {teardown_}"] if teardown_ else []
    (st / "decisions.yaml").write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_accept_judges_the_urgent_findings_again(
    checkout: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    # T145: placed "not this configuration's" when the rules ran, its finding did not
    # count; placed "shared, kept" at the acceptance, it does, and the check sees it
    _no_cloud(monkeypatch)
    st = store_of(checkout)
    directory = write_take(st, take_id=NEWER_TAKE, calls=[], resources=[OPEN_RULE])
    _placed(st, (OPEN_RULE["key"], "not this configuration's", ""))
    code, _, err = run(["classify"], checkout, capsys, monkeypatch)
    assert code == 0 and "urgent: 0" in err.splitlines(), err
    _placed(st, (OPEN_RULE["key"], SETTLED_CLASS, ""))
    code, out, err = run(["accept", NEWER_TAKE], checkout, capsys, monkeypatch)
    assert code == 0 and "urgent: 1" in err.splitlines(), err
    (found,) = json.loads((directory / "urgent.json").read_text(encoding="utf-8"))["findings"]
    assert found["resource"] == OPEN_RULE["key"]
    assert_streams(out, err, st, code=code)
    code, _, err = run(["check"], checkout, capsys, monkeypatch)
    assert code == 1 and _status(err)[1] == ["urgent"]


def _withdrawals() -> list[tuple[str, str, str]]:
    return [
        ("not approved", "this configuration's, unrecorded", "not approved"),
        ("shared, kept", SETTLED_CLASS, ""),
        ("not this configuration's", "not this configuration's", ""),
    ]


@pytest.mark.parametrize(
    ("cls", "teardown"), [w[1:] for w in _withdrawals()], ids=[w[0] for w in _withdrawals()]
)
def test_what_is_withdrawn_leaves_the_list_with_its_parts(
    cls: str,
    teardown: str,
    checkout: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # T138: through the commands. The machine is approved by its mark, its volume
    # follows it; the approval is withdrawn before the next take
    _no_cloud(monkeypatch)
    st = store_of(checkout)
    machine = resource(PLACES_AWS, "us-east-2", "aws:ec2:DescribeInstances:Instances",
                       "i-0aaaaaaaaaaaaaaa1", marks={"csis_config": MARK_VALUE})  # fmt: skip
    disk = resource(PLACES_AWS, "us-east-2", "aws:ec2:DescribeVolumes:Volumes",
                    "vol-0aaaaaaaaaaaaaaa1", belongs_to=machine["key"])  # fmt: skip

    def listed(take_id: str) -> list[str]:
        for argv in (["classify"], ["accept", take_id], ["check"], ["teardown-list"]):
            code, out, err = run(argv, checkout, capsys, monkeypatch)
            assert code == 0, (argv, err)
            assert_streams(out, err, st, code=code)
        file = st / "teardown" / f"teardown-{take_id}.json"
        return [r["key"] for r in json.loads(file.read_text(encoding="utf-8"))["resources"]]

    write_take(st, take_id=OLDER_TAKE, calls=[], resources=[machine, disk])
    _placed(st, (machine["key"], "this configuration's, unrecorded", "approved"))
    assert listed(OLDER_TAKE) == [machine["key"], disk["key"]]
    write_take(st, take_id=NEWER_TAKE, calls=[], resources=[machine, disk])
    _placed(st, (machine["key"], cls, teardown))
    assert listed(NEWER_TAKE) == []


@pytest.mark.parametrize("how", ["deleted", "pointed elsewhere", "the whole file gone"])
def test_an_approval_whose_entry_is_gone_leaves_the_list(
    how: str,
    checkout: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # T149: through the commands. The machine asks again, nothing can be accepted until
    # it is placed, and the list it was on is not written again
    _no_cloud(monkeypatch)
    st = store_of(checkout)
    machine = resource(PLACES_AWS, "us-east-2", "aws:ec2:DescribeInstances:Instances",
                       "i-0aaaaaaaaaaaaaaa1", marks={"csis_config": MARK_VALUE})  # fmt: skip
    disk = resource(PLACES_AWS, "us-east-2", "aws:ec2:DescribeVolumes:Volumes",
                    "vol-0aaaaaaaaaaaaaaa1", belongs_to=machine["key"])  # fmt: skip
    other = resource(PLACES_AWS, "us-east-2", "aws:ec2:DescribeVolumes:Volumes",
                     "vol-0aaaaaaaaaaaaaaa2", marks={"csis_config": MARK_VALUE})  # fmt: skip
    items = [machine, disk, other]
    approved = ("this configuration's, unrecorded", "approved")
    off = ("this configuration's, unrecorded", "not approved")

    def step(*argv: str) -> tuple[int, str]:
        code, out, err = run([*argv], checkout, capsys, monkeypatch)
        assert_streams(out, err, st, code=code)
        return code, err

    def listed(take_id: str) -> list[str]:
        for argv in (["classify"], ["accept", take_id], ["check"], ["teardown-list"]):
            assert step(*argv)[0] == 0, argv
        file = st / "teardown" / f"teardown-{take_id}.json"
        return [r["key"] for r in json.loads(file.read_text(encoding="utf-8"))["resources"]]

    write_take(st, take_id=OLDER_TAKE, calls=[], resources=items)
    _placed(st, (machine["key"], *approved), (other["key"], *off))
    assert listed(OLDER_TAKE) == [machine["key"], disk["key"]]
    write_take(st, take_id=NEWER_TAKE, calls=[], resources=items)
    if how == "deleted":
        _placed(st, (other["key"], *off))
    elif how == "pointed elsewhere":
        _placed(st, (other["key"], *approved))
    else:
        (st / "decisions.yaml").unlink()
    assert step("classify")[0] == 0
    to_decide = yaml.safe_load(
        (st / "takes" / NEWER_TAKE / "to-decide.yaml").read_text(encoding="utf-8")
    )
    assert [e["resource"] for e in to_decide["place"]] == [machine["key"]]
    code, err = step("accept", NEWER_TAKE)
    assert code == 6 and "refused: 2 unclassified, 0 unconfirmed" in err
    code, err = step("teardown-list")
    assert code == 1 and "unclassified" in _status(err)[1]
    assert not (st / "teardown" / f"teardown-{NEWER_TAKE}.json").exists()
    _placed(st, (machine["key"], *off), (other["key"], *off))
    assert listed(NEWER_TAKE) == []


def _recorded_machine() -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """A machine a record says was made, its volume, and a role another root records."""
    machine = resource(
        PLACES_AWS, "us-east-2", "aws:ec2:DescribeInstances:Instances", "i-0aaaaaaaaaaaaaaa1",
        record_ref="meta-state/instance-state.yaml instances.example.current.instance_id (made)",
    )  # fmt: skip
    disk = resource(PLACES_AWS, "us-east-2", "aws:ec2:DescribeVolumes:Volumes",
                    "vol-0aaaaaaaaaaaaaaa1", belongs_to=machine["key"])  # fmt: skip
    role = resource(
        PLACES_AWS, "global", "aws:iam:ListRoles:Roles",
        f"arn:aws:iam::{ACCOUNT_ID}:role/example-ci-read", name="example-ci-read",
        record_ref="state file meta-state/state-locations.yaml workspaces.example "
                   "aws_iam_role.read (made)",
    )  # fmt: skip
    return machine, disk, role


@pytest.mark.parametrize("by", ["shared.yaml", "bootstrap.yaml", "decisions.yaml"])
def test_the_list_is_not_used_while_a_later_take_says_something_is_off_it(
    by: str,
    checkout: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # T161: what moves a class moves without the resource changing, so `differences` is
    # 0, and the accepted list still holds what the latest take keeps
    _no_cloud(monkeypatch)
    st = store_of(checkout)
    machine, disk, role = _recorded_machine()
    marked = resource(PLACES_AWS, "us-east-2", "aws:ec2:DescribeVolumes:Volumes",
                      "vol-0aaaaaaaaaaaaaaa2", marks={"csis_config": MARK_VALUE})  # fmt: skip
    items = [machine, disk, role, marked]
    approved = (marked["key"], "this configuration's, unrecorded", "approved")

    def step(*argv: str) -> tuple[int, str]:
        code, out, err = run([*argv], checkout, capsys, monkeypatch)
        assert_streams(out, err, st, code=code)
        return code, err

    def listed(take_id: str) -> list[str]:
        assert step("teardown-list")[0] == 0
        file = st / "teardown" / f"teardown-{take_id}.json"
        return [r["key"] for r in json.loads(file.read_text(encoding="utf-8"))["resources"]]

    nothing: dict[str, Any] = {"declarations": [], "foundation": [], "names": []}
    write_take(st, take_id=OLDER_TAKE, calls=[], resources=items, declarations=nothing)
    _placed(st, approved)
    assert step("accept", OLDER_TAKE)[0] == 0
    accepted = teardown.from_store(st)
    assert accepted is not None and [r["key"] for r in accepted[1]] == [i["key"] for i in items]
    assert step("classify")[0] == 0 and step("check")[0] == 0
    directory = write_take(st, take_id=NEWER_TAKE, calls=[], resources=items, declarations=nothing)
    assert step("classify")[0] == 0 and step("check")[0] == 0  # the same again
    if by == "shared.yaml":
        off = disk
        (st / "shared.yaml").write_text(
            "version: 1\nshared:\n  - ref: s-0001\n    match:\n"
            f"      id: {disk['identifier']}\n"
            '    why: "kept for another project"\n    on: 2026-12-12\n',
            encoding="utf-8",
        )
    elif by == "bootstrap.yaml":
        off = role
        need = {"value": "example-ci-read", "place": PLACES_AWS, "calls": ["aws:iam:ListRoles"],
                "needed": "bootstrap.yaml sections.aws.read_role_name"}  # fmt: skip
        (directory / "declarations.json").write_text(
            json.dumps({**nothing, "foundation": [need]}), encoding="utf-8"
        )
    else:
        off = marked
        _placed(st, (marked["key"], approved[1], "not approved"))
    assert step("classify")[0] == 0
    code, err = step("check")
    assert (code, _status(err)[1]) == (1, [TAKEN_OFF])
    code, err = step("teardown-list")
    assert (code, _status(err)[1]) == (1, [TAKEN_OFF])
    assert not (st / "teardown").exists()
    # one acceptance answers it
    assert step("accept", NEWER_TAKE)[0] == 0 and step("check")[0] == 0
    assert listed(NEWER_TAKE) == [i["key"] for i in items if i is not off]


def test_the_accepted_take_never_fails_for_what_was_withdrawn_since(
    checkout: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    # T161: accepting it again writes nothing, so a check that failed on it would have
    # no answer but a new take (contracts/cli.md, "A decision written after")
    _no_cloud(monkeypatch)
    st = store_of(checkout)
    marked = resource(PLACES_AWS, "us-east-2", "aws:ec2:DescribeVolumes:Volumes",
                      "vol-0aaaaaaaaaaaaaaa2", marks={"csis_config": MARK_VALUE})  # fmt: skip
    write_take(st, take_id=NEWER_TAKE, calls=[], resources=[marked])
    _placed(st, (marked["key"], "this configuration's, unrecorded", "approved"))
    assert run(["accept", NEWER_TAKE], checkout, capsys, monkeypatch)[0] == 0
    _placed(st, (marked["key"], "this configuration's, unrecorded", "not approved"))
    for argv in (["classify"], ["check"], ["teardown-list"]):
        code, out, err = run(argv, checkout, capsys, monkeypatch)
        assert code == 0, (argv, err)
        assert_streams(out, err, st, code=code)


def test_what_a_later_take_puts_on_the_list_fails_nothing(
    checkout: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    # T161: the list in use does not hold it yet, so it lists nothing wrong
    _no_cloud(monkeypatch)
    st = store_of(checkout)
    marked = resource(PLACES_AWS, "us-east-2", "aws:ec2:DescribeVolumes:Volumes",
                      "vol-0aaaaaaaaaaaaaaa2", marks={"csis_config": MARK_VALUE})  # fmt: skip
    for take_id, teardown_ in ((OLDER_TAKE, "not approved"), (NEWER_TAKE, "approved")):
        write_take(st, take_id=take_id, calls=[], resources=[marked])
        _placed(st, (marked["key"], "this configuration's, unrecorded", teardown_))
        assert run(["classify"], checkout, capsys, monkeypatch)[0] == 0
        if take_id == OLDER_TAKE:
            assert run(["accept", take_id], checkout, capsys, monkeypatch)[0] == 0
    code, _, err = run(["teardown-list"], checkout, capsys, monkeypatch)
    assert code == 0, err
    listed = json.loads((st / "teardown" / f"teardown-{OLDER_TAKE}.json").read_text("utf-8"))
    assert listed["resources"] == []


def test_accept_says_that_an_entry_matches_nothing(
    checkout: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    # T153: the last moment the operator can see that a shared entry took no effect
    _no_cloud(monkeypatch)
    st = store_of(checkout)
    item = resource(PLACES_AWS, "us-east-2", "aws:ec2:DescribeVolumes:Volumes",
                    "vol-0aaaaaaaaaaaaaaa1")  # fmt: skip
    write_take(st, take_id=NEWER_TAKE, calls=[], resources=[item])
    (st / "shared.yaml").write_text(
        "version: 1\nshared:\n  - ref: s-0001\n    match:\n      id: vol-0aaaaaaaaaaaaaaa9\n"
        '    why: "a slip of the hand"\n    on: 2026-12-12\n',
        encoding="utf-8",
    )
    line = "stale: 0 decisions, 1 shared entries"
    for argv in (["classify"], ["accept", NEWER_TAKE]):
        code, out, err = run(argv, checkout, capsys, monkeypatch)
        assert code == 0 and line in err.splitlines(), (argv, err)
        assert_streams(out, err, st, code=code)


def test_the_accepted_takes_findings_are_judged_by_its_frozen_classes(
    checkout: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    # T156: a decision written after the acceptance changes no class of the accepted
    # inventory, so it does not silence a finding on what is still on the list
    _no_cloud(monkeypatch)
    st = store_of(checkout)
    write_take(st, take_id=NEWER_TAKE, calls=[], resources=[OPEN_RULE])
    _placed(st, (OPEN_RULE["key"], "this configuration's, unrecorded", "approved"))
    assert run(["accept", NEWER_TAKE], checkout, capsys, monkeypatch)[0] == 0
    _placed(st, (OPEN_RULE["key"], "not this configuration's", ""))
    code, out, err = run(["classify"], checkout, capsys, monkeypatch)
    assert code == 0 and "urgent: 1" in err.splitlines(), err
    assert_streams(out, err, st, code=code)
    code, _, err = run(["check"], checkout, capsys, monkeypatch)
    assert code == 1 and _status(err)[1] == ["urgent"]


def test_a_group_declared_after_the_acceptance_counts_its_open_port(
    checkout: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    # T154: accepted as another's, then named in cfg/: "shared, kept" from the next take
    # on, and its open port is the operator's to decide (FR-010)
    _no_cloud(monkeypatch)
    st = store_of(checkout)
    anywhere = [{"IpRanges": [{"CidrIp": "0.0.0.0/0"}]}]
    group = resource(PLACES_AWS, "us-east-2", "aws:ec2:DescribeSecurityGroups:SecurityGroups",
                     "sg-0aaaaaaaaaaaaaaa1", other={"IpPermissions": anywhere})  # fmt: skip
    write_take(st, take_id=OLDER_TAKE, calls=[], resources=[group])
    code, _, err = run(["accept", OLDER_TAKE], checkout, capsys, monkeypatch)
    assert code == 0 and "urgent: 0" in err.splitlines(), err
    directory = write_take(st, take_id=NEWER_TAKE, calls=[], resources=[group])
    line = {
        "value": "sg-0aaaaaaaaaaaaaaa1", "place": PLACES_AWS, "file": "cfg/runtime-builders.yml",
        "field": "runtime_builders[0].networking.addl_security_groups[0]",
        "calls": ["aws:ec2:DescribeSecurityGroups"],
    }  # fmt: skip
    (directory / "declarations.json").write_text(
        json.dumps({"declarations": [line], "foundation": [], "names": []}), encoding="utf-8"
    )
    code, _, err = run(["classify"], checkout, capsys, monkeypatch)
    assert code == 0 and "urgent: 1" in err.splitlines(), err
    (found,) = _lines_of(directory / "classes-1.jsonl")[:1]
    assert (found["class"], found["rule"]) == ("shared, kept", 3)


def _decide_all(st: Path, take_dir: Path, *, copy_to: Path | None = None) -> None:
    """``decisions.yaml`` as the operator writes it from the latest run of the rules
    over ``take_dir``, the entries already there kept: each unread outcome accepted,
    each resource the rules left unplaced placed as "shared, kept", each changed one
    confirmed, each urgent finding noted."""
    path = st / "decisions.yaml"
    loaded = yaml.safe_load(path.read_text(encoding="utf-8")) if path.is_file() else None
    doc: dict[str, Any] = loaded or {"version": 1}
    for kind in ("allow", "unread", "place", "confirm", "urgent"):
        for entry in doc.get(kind) or []:
            if True in entry:  # YAML 1.1 reads the key `on` as true
                entry["on"] = entry.pop(True)
    if copy_to is not None:
        doc["settings"] = {"copy_to": str(copy_to)}
    taken = sum(len(doc.get(k) or []) for k in ("allow", "unread", "place", "confirm", "urgent"))

    def add(kind: str, **fields: Any) -> None:
        nonlocal taken
        taken += 1
        doc.setdefault(kind, [])
        doc[kind] = [*(doc[kind] or []), {"ref": f"d-{taken:04d}", **fields,
                                          "why": "the case decides", "on": DECIDED_ON}]  # fmt: skip

    classes = cli.latest_classification(take_dir)
    assert classes is not None
    rows = _lines_of(classes)
    lines = _lines_of(take_dir / "unread.jsonl")
    for mark in (r for r in rows if "unread" in r and not r.get("ref")):
        line = lines[mark["unread"]]
        if "resource" in line:
            add("unread", resource=line["resource"], reason=line["reason"], decision="accept")
        else:
            add("unread", call=line["call"], reason=line["reason"], regions=[line["region"]],
                decision="accept")  # fmt: skip
    for row in (r for r in rows if "resource" in r and r["status"] != "settled"):
        if row["status"] == "unconfirmed":
            add("confirm", take=take_dir.name, resource=row["resource"])
        else:
            add("place", resource=row["resource"], **{"class": SETTLED_CLASS})
    found = json.loads((take_dir / "urgent.json").read_text(encoding="utf-8"))
    for finding in found["findings"]:
        if finding.get("decision") is None:
            add("urgent", resource=finding["resource"], rule=finding["rule"], decision="noted")
    path.write_text(yaml.safe_dump(doc, sort_keys=False), encoding="utf-8")


def test_the_whole_flow_on_the_synthetic_clouds(
    checkout: Path,
    clouds: Clock,
    gh: FakeGh,
    world: World,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    st = store_of(checkout)
    st.mkdir(parents=True)
    (st / "decisions.yaml").write_text(ALLOW_STATE_FILES, encoding="utf-8")
    code, out, err = run(["take"], checkout, capsys, monkeypatch)
    assert code == 0, err
    (first,) = _takes(st)
    code, _, err = run(["classify"], checkout, capsys, monkeypatch)
    assert code == 0, err
    _decide_all(st, first)
    code, _, err = run(["classify"], checkout, capsys, monkeypatch)
    assert code == 0, err
    code, out, err = run(["accept", first.name], checkout, capsys, monkeypatch)
    assert code == 0, err
    assert assert_seven_lines(out)[6] == "0"
    code, out, err = run(["check"], checkout, capsys, monkeypatch)
    assert (code, _status(err)[0]) == (0, "check: passed"), err
    assert_streams(out, err, st, code=code)

    # a re-take: one volume removed, one changed (a tag more), one made
    (volumes,) = [
        e["pages"][0]["response"]["Volumes"]
        for e in world.aws_lists.values()
        if isinstance(e, dict) and e.get("operation") == "DescribeVolumes"
        and "Volumes" in e["pages"][0].get("response", {}) and e["pages"][0]["response"]["Volumes"]
    ]  # fmt: skip
    removed, changed = volumes[0]["VolumeId"], volumes[1]["VolumeId"]
    ours = next(t["Value"] for t in volumes[1]["Tags"] if t["Key"] == "csis_config")
    added = copy.deepcopy(volumes[1])
    added.update(VolumeId="vol-0aaaaaaaaaaaaaaa9", Attachments=[], State="available",
                 Tags=[{"Key": "csis_config", "Value": ours}])  # fmt: skip
    volumes[1]["Tags"] = [*volumes[1]["Tags"], {"Key": "team", "Value": "example-team"}]
    volumes[:] = [volumes[1], added]
    code, out, err = run(["take"], checkout, capsys, monkeypatch)
    assert code == 0, err
    newer = _takes(st)[-1]
    assert newer != first
    # the comparison named the added, the removed and the changed resource in one command
    path = newer / "comparison.json"
    assert f"comparison: {os.path.relpath(path, checkout)}" in err.splitlines()
    found = json.loads(path.read_text(encoding="utf-8"))
    name = lambda keys: [k.rsplit("/", 1)[1] for k in keys]  # noqa: E731
    assert name(found["added"]) == ["vol-0aaaaaaaaaaaaaaa9"]
    assert name(found["removed"]) == [removed]
    assert name([c["key"] for c in found["changed"]]) == [changed]
    assert assert_seven_lines(out)[6] == "3"
    code, out, err = run(["check"], checkout, capsys, monkeypatch)
    assert code == 1
    assert {"unclassified", "differences"} <= set(_status(err)[1])
    code, _, err = run(["accept", newer.name], checkout, capsys, monkeypatch)
    # the made one is unclassified, the changed one unconfirmed; the rest came over
    assert code == 6 and re.fullmatch(
        r"refused: [1-9][0-9]* unclassified, 1 unconfirmed", err.splitlines()[-1]
    )
    latest = cli.latest_classification(newer)
    assert latest is not None
    rows = {r["resource"]: r for r in _lines_of(latest) if "resource" in r}
    assert rows[found["changed"][0]["key"]]["status"] == "unconfirmed"
    assert any(r["carried_from"] == first.name for r in rows.values())
    _decide_all(st, newer)
    code, _, err = run(["classify"], checkout, capsys, monkeypatch)
    assert code == 0, err
    code, out, err = run(["accept", newer.name], checkout, capsys, monkeypatch)
    assert code == 0, err
    code, out, err = run(["check"], checkout, capsys, monkeypatch)
    assert (code, _status(err)[0]) == (0, "check: passed"), err  # SC-005
    assert_streams(out, err, st, code=code)
    history = (st / "classified" / "history.jsonl").read_text(encoding="utf-8").splitlines()
    assert [json.loads(h)["replaces"] for h in history] == [None, first.name]


# The review of T161 (2026-12-17) planted faults that no test above caught; these catch them.


def test_check_names_its_reasons_in_the_contracts_order(
    checkout: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _no_cloud(monkeypatch)
    st = store_of(checkout)
    rows = _settled_rows(synthetic_resources())
    directory = _beside(st, differences=1)
    rows[1] = {**rows[1], "class": "this configuration's, recorded", "rule": 2}
    (st / "classified" / OLDER_TAKE / "classes.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8"
    )
    found = {"resource": rows[0]["resource"], "rule": "billing-no-owner",
             "detail": "a kind that bills, and no owner", "decision": None}  # fmt: skip
    (directory / "urgent.json").write_text(
        json.dumps({"take": NEWER_TAKE, "findings": [found]}), encoding="utf-8"
    )
    code, _, err = run(["check"], checkout, capsys, monkeypatch)
    assert code == 1 and _status(err)[1] == ["differences", "urgent", TAKEN_OFF]


def test_an_unsettled_take_is_judged_for_nothing_else(
    checkout: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _no_cloud(monkeypatch)
    st = store_of(checkout)
    rows = _settled_rows(synthetic_resources())
    listed = [{**rows[1], "class": "this configuration's, recorded", "rule": 2}]
    write_take(st, take_id=OLDER_TAKE, calls=[], extra={"classes-1.jsonl": listed})
    _frozen(st, OLDER_TAKE, listed)
    write_take(st, take_id=NEWER_TAKE, settled=False, extra={"classes-1.jsonl": rows})
    code, _, err = run(["check"], checkout, capsys, monkeypatch)
    assert code == 1 and _status(err)[1] == ["the latest take is unsettled"]
