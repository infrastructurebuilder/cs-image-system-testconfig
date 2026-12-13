"""The store and its guards (specification 002, tasks T009 and T010).

Research R10; contracts/cli.md "What every subcommand refuses first"; contracts/files.md;
FR-007, FR-008, SC-006; decision D7 (the outside copy). Every case runs in a scratch
checkout under ``tmp_path`` (T008's ``make_checkout``); none touches the real checkout.

What these cases ask of ``account_inventory.store`` (T014, T015):

- ``store.open_store(cwd, environ)`` makes the store's proofs and gives a store object;
  it writes nothing. ``environ`` is the environment the proofs read (``CI``,
  ``GITHUB_ACTIONS``) and the one every git command of the store runs with. A refusal
  is raised as an exception carrying ``code`` (the exit code, an int) and ``sentence``
  (the fixed sentence of contracts/cli.md, a str).
- The store object has ``path``, the store's directory, and ``write(target, data)``,
  the one function that makes every write: ``target`` is an absolute path, ``data`` a
  str or bytes. The first write of a run also writes ``README.txt`` and ``key`` when
  they are not there. ``write(target, data, append=True)`` adds whole lines to the
  files contracts/files.md lets grow: ``classified/history.jsonl``, and a take's line
  files in the run that made them.
- ``copy_outside(copy_to)`` makes the outside copy (T010, below).
"""

from __future__ import annotations

import ast
import re
import shutil
import stat
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from account_inventory import store
from tests.conftest import DEFAULT_TAKE_ID, TREE, git, git_env, store_of, write_take

PACKAGE = Path(__file__).resolve().parents[1] / "account_inventory"

NOT_IGNORED = "the store is not ignored by git"
TRACKED = "something under _private is tracked by git"
WORKTREE = "this is a linked worktree; run from the main checkout"
IN_CI = "this is CI; the inventory is never taken in CI"
NAME_TAKEN = "generated/account-inventory exists; the store's name is taken"
NO_ROOT = "the repository's root could not be found"

# The files `take` writes in a take's directory (contracts/files.md), and the
# classification, which is never rewritten either (a new `n` instead).
TAKE_FILES = (
    "take.json",
    "requests.jsonl",
    "calls.jsonl",
    "empty-answers.jsonl",
    "unread.jsonl",
    "resources.jsonl",
    "settings.jsonl",
    "records.json",
    "declarations.json",
    "classes-1.jsonl",
)

# The views contracts/files.md names, each replaced whole.
VIEWS = (
    "to-decide.yaml",
    "urgent.json",
    "comparison.json",
    "comparison-against-20261211T000000Z.json",
    "findings.json",
    "proof.json",
)


# ------------------------------------------------------------------------ helpers


def environ(**extra: str) -> dict[str, str]:
    """The environment of a run outside CI, with git reading neither the user's nor
    the system's configuration (a global ignore file would hide case 1)."""
    env = git_env()
    for name in ("CI", "GITHUB_ACTIONS"):
        env.pop(name, None)
    env.update(extra)
    return env


def open_in(cwd: Path, **extra: str) -> Any:
    return store.open_store(cwd, environ(**extra))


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


def refused(call: Callable[[], object]) -> None:
    """``call`` is refused by an exception of the script's own, not by a mistake in
    calling it."""
    try:
        call()
    except (TypeError, AttributeError, NameError) as exc:
        raise AssertionError(f"a mistake, not a refusal: {exc!r}") from exc
    except Exception:
        return
    raise AssertionError("it was not refused")


def mode(path: Path) -> int:
    return stat.S_IMODE(path.lstat().st_mode)


def for_owner_alone(path: Path) -> bool:
    return mode(path) & 0o077 == 0


def take_path(checkout: Path, name: str) -> Path:
    return store_of(checkout) / "takes" / DEFAULT_TAKE_ID / name


def files_under(root: Path) -> dict[str, bytes]:
    if not root.exists():
        return {}
    return {
        str(p.relative_to(root)): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()
    }


# -------------------------------------------------------------- the proofs (T009)


def test_opens_in_a_main_checkout_that_ignores_the_store(checkout: Path) -> None:
    st = open_in(checkout)
    assert Path(st.path).resolve() == store_of(checkout).resolve()


def test_the_store_is_under_the_root_git_gives_from_a_subdirectory(checkout: Path) -> None:
    st = open_in(checkout / "cfg")
    assert Path(st.path).resolve() == store_of(checkout).resolve()


def test_proving_writes_nothing(checkout: Path) -> None:
    open_in(checkout)
    assert not (checkout / "_private").exists()
    assert git(checkout, "status", "--porcelain", "--ignored") == ""


def test_refused_when_the_store_is_not_ignored(make_checkout: Callable[..., Path]) -> None:
    root = make_checkout(ignore_private=False)
    assert refusal(lambda: open_in(root)) == (5, NOT_IGNORED)
    assert not (root / "_private").exists()


def test_refused_when_something_under_private_is_tracked(checkout: Path) -> None:
    other = checkout / "_private" / "other.txt"
    other.parent.mkdir()
    other.write_text("tracked by mistake\n", encoding="utf-8")
    git(checkout, "add", "-f", "_private/other.txt")
    git(checkout, "commit", "-q", "-m", "a file under _private, forced")
    assert refusal(lambda: open_in(checkout)) == (5, TRACKED)
    assert not store_of(checkout).exists()


def test_refused_when_something_under_private_is_staged(checkout: Path) -> None:
    other = checkout / "_private" / "other.txt"
    other.parent.mkdir()
    other.write_text("staged by mistake\n", encoding="utf-8")
    git(checkout, "add", "-f", "_private/other.txt")
    assert refusal(lambda: open_in(checkout)) == (5, TRACKED)


def test_refused_in_a_linked_worktree(checkout: Path, tmp_path: Path) -> None:
    linked = tmp_path / "linked"
    git(checkout, "worktree", "add", "-q", "-b", "elsewhere", str(linked))
    assert (linked / "cfg" / "_config.yml").exists()
    assert refusal(lambda: open_in(linked)) == (5, WORKTREE)
    assert not (linked / "_private").exists()


@pytest.mark.parametrize("variable", ["CI", "GITHUB_ACTIONS"])
def test_refused_in_ci(checkout: Path, variable: str) -> None:
    assert refusal(lambda: open_in(checkout, **{variable: "true"})) == (5, IN_CI)
    assert not (checkout / "_private").exists()


def test_refused_when_the_stores_name_is_taken_in_generated(checkout: Path) -> None:
    (checkout / "generated" / "account-inventory").mkdir(parents=True)
    assert refusal(lambda: open_in(checkout)) == (5, NAME_TAKEN)
    assert not (checkout / "_private").exists()


def test_refused_when_there_is_no_git_root(tmp_path: Path) -> None:
    plain = tmp_path / "plain"
    shutil.copytree(TREE, plain)
    code_sentence = refusal(lambda: open_in(plain, GIT_CEILING_DIRECTORIES=str(tmp_path)))
    assert code_sentence == (5, NO_ROOT)
    assert not (plain / "_private").exists()


def test_refused_when_the_root_holds_no_config(checkout: Path) -> None:
    (checkout / "cfg" / "_config.yml").unlink()
    assert refusal(lambda: open_in(checkout)) == (5, NO_ROOT)
    assert not (checkout / "_private").exists()


# ------------------------------------------------------- the one write function (T009)


def test_write_creates_a_file_in_the_store_for_the_owner_alone(checkout: Path) -> None:
    st = open_in(checkout)
    target = take_path(checkout, "calls.jsonl")
    st.write(target, '{"call": "aws:ec2:DescribeVolumes"}\n')
    assert target.read_text(encoding="utf-8") == '{"call": "aws:ec2:DescribeVolumes"}\n'
    assert for_owner_alone(target)
    for directory in (store_of(checkout), store_of(checkout) / "takes", target.parent):
        assert for_owner_alone(directory), directory


def test_write_takes_bytes(checkout: Path) -> None:
    st = open_in(checkout)
    target = take_path(checkout, "records.json")
    st.write(target, b"{}\n")
    assert target.read_bytes() == b"{}\n"


def test_write_refuses_a_path_through_dotdot(checkout: Path) -> None:
    st = open_in(checkout)
    st.write(take_path(checkout, "take.json"), "{}\n")
    escape = store_of(checkout) / "takes" / ".." / ".." / "escape.txt"
    refused(lambda: st.write(escape, "out\n"))
    assert not (checkout / "_private" / "escape.txt").exists()
    into_tree = store_of(checkout) / ".." / ".." / "cfg" / "written.yml"
    refused(lambda: st.write(into_tree, "out\n"))
    assert not (checkout / "cfg" / "written.yml").exists()


def test_write_refuses_a_symbolic_link_leading_out(checkout: Path, tmp_path: Path) -> None:
    st = open_in(checkout)
    st.write(take_path(checkout, "take.json"), "{}\n")
    outside = tmp_path / "outside"
    outside.mkdir()
    (store_of(checkout) / "out-link").symlink_to(outside, target_is_directory=True)
    refused(lambda: st.write(store_of(checkout) / "out-link" / "written.txt", "out\n"))
    refused(
        lambda: st.write(store_of(checkout) / "out-link" / "history.jsonl", "out\n", append=True)
    )
    assert list(outside.iterdir()) == []

    victim = tmp_path / "victim.txt"
    victim.write_text("unchanged\n", encoding="utf-8")
    (store_of(checkout) / "file-link").symlink_to(victim)
    refused(lambda: st.write(store_of(checkout) / "file-link", "out\n"))
    assert victim.read_text(encoding="utf-8") == "unchanged\n"


def test_write_refuses_an_absolute_path_elsewhere(checkout: Path, tmp_path: Path) -> None:
    st = open_in(checkout)
    refused(lambda: st.write(tmp_path / "elsewhere.txt", "out\n"))
    assert not (tmp_path / "elsewhere.txt").exists()
    refused(lambda: st.write(checkout / "cfg" / "written.yml", "out\n"))
    assert not (checkout / "cfg" / "written.yml").exists()
    refused(lambda: st.write(checkout / "_private" / "beside-the-store.txt", "out\n"))
    assert not (checkout / "_private" / "beside-the-store.txt").exists()


@pytest.mark.parametrize("name", TAKE_FILES)
def test_a_take_file_is_created_new_and_never_written_again(checkout: Path, name: str) -> None:
    st = open_in(checkout)
    target = take_path(checkout, name)
    st.write(target, "first\n")
    refused(lambda: st.write(target, "second\n"))
    assert target.read_text(encoding="utf-8") == "first\n"
    again = open_in(checkout)
    refused(lambda: again.write(target, "third\n"))
    assert target.read_text(encoding="utf-8") == "first\n"


def test_a_take_file_already_there_is_not_written(checkout: Path) -> None:
    directory = write_take(store_of(checkout))
    before = (directory / "resources.jsonl").read_bytes()
    st = open_in(checkout)
    refused(lambda: st.write(directory / "resources.jsonl", "rewritten\n"))
    assert (directory / "resources.jsonl").read_bytes() == before


@pytest.mark.parametrize("name", VIEWS)
def test_a_view_is_replaced_whole(checkout: Path, name: str) -> None:
    st = open_in(checkout)
    target = take_path(checkout, name)
    st.write(target, "the first view, which is longer than the second\n")
    st.write(target, "the second\n")
    assert target.read_text(encoding="utf-8") == "the second\n"
    assert for_owner_alone(target)


# ------------------------------------------ the files that grow (contracts/files.md)

# `classified/history.jsonl` "only grows": each `accept` adds one line. A take's own
# line files (`requests.jsonl`, written "before its answer is read", and the others)
# grow while the take runs and are "never [rewritten], once the take has ended". Both
# grow through the same write function, `write(target, data, append=True)`: one whole
# line or more at a time, never a file rewritten.

HISTORY = ("classified", "history.jsonl")
TAKE_LINES = (
    "requests.jsonl",
    "calls.jsonl",
    "empty-answers.jsonl",
    "unread.jsonl",
    "resources.jsonl",
    "settings.jsonl",
)


def test_history_grows_by_a_line_for_each_acceptance(checkout: Path) -> None:
    history = store_of(checkout).joinpath(*HISTORY)
    open_in(checkout).write(history, '{"take": "first"}\n', append=True)
    assert for_owner_alone(history)
    open_in(checkout).write(history, '{"take": "second"}\n', append=True)
    open_in(checkout).write(history, '{"take": "third"}\n', append=True)
    assert history.read_text(encoding="utf-8").splitlines() == [
        '{"take": "first"}',
        '{"take": "second"}',
        '{"take": "third"}',
    ]
    assert for_owner_alone(history)


def test_history_is_never_rewritten(checkout: Path) -> None:
    history = store_of(checkout).joinpath(*HISTORY)
    st = open_in(checkout)
    st.write(history, '{"take": "first"}\n', append=True)
    refused(lambda: st.write(history, '{"take": "instead"}\n'))
    assert history.read_text(encoding="utf-8") == '{"take": "first"}\n'


@pytest.mark.parametrize("name", TAKE_LINES)
def test_a_take_line_file_grows_while_its_take_runs(checkout: Path, name: str) -> None:
    st = open_in(checkout)
    target = take_path(checkout, name)
    st.write(target, '{"n": 1}\n', append=True)
    st.write(target, '{"n": 2}\n{"n": 3}\n', append=True)
    assert target.read_text(encoding="utf-8") == '{"n": 1}\n{"n": 2}\n{"n": 3}\n'
    assert for_owner_alone(target)


@pytest.mark.parametrize("name", TAKE_LINES)
def test_a_take_line_file_is_not_written_once_its_take_has_ended(
    checkout: Path, name: str
) -> None:
    # The run that made the file has ended: a later run neither adds to it nor
    # rewrites it.
    target = take_path(checkout, name)
    open_in(checkout).write(target, '{"n": 1}\n', append=True)
    later = open_in(checkout)
    refused(lambda: later.write(target, '{"n": 2}\n', append=True))
    refused(lambda: later.write(target, '{"n": 2}\n'))
    assert target.read_text(encoding="utf-8") == '{"n": 1}\n'


def test_a_take_line_file_written_whole_does_not_grow(checkout: Path) -> None:
    st = open_in(checkout)
    target = take_path(checkout, "calls.jsonl")
    st.write(target, '{"n": 1}\n')
    refused(lambda: st.write(target, '{"n": 2}\n', append=True))
    assert target.read_text(encoding="utf-8") == '{"n": 1}\n'


def test_a_take_line_file_already_there_does_not_grow(checkout: Path) -> None:
    directory = write_take(store_of(checkout))
    before = (directory / "resources.jsonl").read_bytes()
    st = open_in(checkout)
    refused(lambda: st.write(directory / "resources.jsonl", '{"n": 2}\n', append=True))
    assert (directory / "resources.jsonl").read_bytes() == before


@pytest.mark.parametrize(
    "relative",
    [
        ("takes", DEFAULT_TAKE_ID, "take.json"),
        ("takes", DEFAULT_TAKE_ID, "records.json"),
        ("takes", DEFAULT_TAKE_ID, "classes-1.jsonl"),
        ("takes", DEFAULT_TAKE_ID, "to-decide.yaml"),
        ("classified", "current"),
        ("classified", DEFAULT_TAKE_ID, "classes.jsonl"),
        ("decisions.yaml",),
        ("README.txt",),
        ("key",),
    ],
)
def test_only_the_files_that_grow_take_a_line(checkout: Path, relative: tuple[str, ...]) -> None:
    st = open_in(checkout)
    target = store_of(checkout).joinpath(*relative)
    if target.name in ("README.txt", "key"):
        st.write(take_path(checkout, "take.json"), "{}\n")  # the first write makes both
    before = target.read_bytes() if target.exists() else None
    refused(lambda: st.write(target, '{"n": 1}\n', append=True))
    assert (target.read_bytes() if target.exists() else None) == before


def test_a_line_is_whole(checkout: Path) -> None:
    st = open_in(checkout)
    history = store_of(checkout).joinpath(*HISTORY)
    refused(lambda: st.write(history, '{"take": "no end of line"}', append=True))
    refused(lambda: st.write(history, "", append=True))
    assert not history.exists()


def test_growing_refuses_a_link(checkout: Path, tmp_path: Path) -> None:
    st = open_in(checkout)
    st.write(take_path(checkout, "take.json"), "{}\n")
    victim = tmp_path / "victim.jsonl"
    victim.write_text("unchanged\n", encoding="utf-8")
    history = store_of(checkout).joinpath(*HISTORY)
    history.parent.mkdir(mode=0o700)
    history.symlink_to(victim)
    refused(lambda: st.write(history, '{"take": "x"}\n', append=True))
    assert victim.read_text(encoding="utf-8") == "unchanged\n"
    # A link inside the store, to a file that does not grow, is refused too.
    history.unlink()
    history.symlink_to(store_of(checkout) / "key")
    key_before = (store_of(checkout) / "key").read_bytes()
    refused(lambda: st.write(history, '{"take": "x"}\n', append=True))
    assert (store_of(checkout) / "key").read_bytes() == key_before


def test_readme_and_key_are_written_once(checkout: Path) -> None:
    st = open_in(checkout)
    st.write(take_path(checkout, "take.json"), "{}\n")
    readme, key = store_of(checkout) / "README.txt", store_of(checkout) / "key"
    assert readme.read_text(encoding="utf-8").strip()
    assert key.read_bytes().strip()
    assert for_owner_alone(readme) and for_owner_alone(key)
    before = {p: (p.read_bytes(), p.stat().st_ino, p.stat().st_mtime_ns) for p in (readme, key)}

    later = open_in(checkout)
    later.write(store_of(checkout) / "takes" / "20261213T000000Z" / "take.json", "{}\n")
    refused(lambda: later.write(readme, "rewritten\n"))
    refused(lambda: later.write(key, "rewritten\n"))
    after = {p: (p.read_bytes(), p.stat().st_ino, p.stat().st_mtime_ns) for p in (readme, key)}
    assert after == before


def test_the_key_is_random(make_checkout: Callable[..., Path]) -> None:
    keys = []
    for name in ("one", "two"):
        root = make_checkout(name=name)
        open_in(root).write(take_path(root, "take.json"), "{}\n")
        keys.append((store_of(root) / "key").read_bytes())
    assert keys[0] != keys[1]


# ------------------------------------------------------------ nothing is deleted (T009)

# Calls that remove a file or a directory, by module and name; and the methods of a
# path that do (`Path.unlink`, `Path.rmdir`). `list.remove` is not one: `remove` and
# `rmtree` count only on `os` and `shutil`.
_REMOVING = {
    "os": {"remove", "unlink", "rmdir", "removedirs"},
    "shutil": {"rmtree", "move"},
    "tempfile": {"TemporaryDirectory", "NamedTemporaryFile", "TemporaryFile"},
}
_REMOVING_METHODS = {"unlink", "rmdir", "rmtree", "removedirs"}


def _removals(source: str) -> list[str]:
    found: list[str] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.ImportFrom) and node.module in _REMOVING:
            found += [
                f"from {node.module} import {a.name}"
                for a in node.names
                if a.name in _REMOVING[node.module]
            ]
        if isinstance(node, ast.Attribute):
            owner = node.value
            if isinstance(owner, ast.Name) and node.attr in _REMOVING.get(owner.id, set()):
                found.append(f"{owner.id}.{node.attr}")
            elif node.attr in _REMOVING_METHODS:
                found.append(f".{node.attr}")
    return found


def test_no_module_calls_a_function_that_removes_a_file_or_a_directory() -> None:
    modules = sorted(PACKAGE.rglob("*.py"))
    names = {p.name for p in modules}
    assert "store.py" in names, "the store is not written yet"
    found = {
        str(p.relative_to(PACKAGE)): calls
        for p in modules
        if (calls := _removals(p.read_text(encoding="utf-8")))
    }
    assert found == {}


def test_the_removal_scan_sees_what_it_looks_for() -> None:
    sample = (
        "import os, shutil\nfrom pathlib import Path\n"
        "os.remove('a')\nshutil.rmtree('b')\nPath('c').unlink()\nitems = [1]\nitems.remove(1)\n"
    )
    assert sorted(_removals(sample)) == [".unlink", "os.remove", "shutil.rmtree"]



# --------------------------------------------------------- the outside copy (T010)

# `copy_outside(copy_to)` copies `decisions.yaml`, `shared.yaml` and the take id
# `classified/current` holds to `<copy_to>/<YYYY-MM-DDTHH-MM-SS>/` when any of them
# changed since the last copy (decision D7; research R10). It is given the directory
# (or None) and does not read `decisions.yaml` itself.

COPY_NAME = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}-\d{2}-\d{2}$")
NO_COPY = "no outside copy: settings.copy_to is not set"

DECISIONS = """version: 1
place:
  - ref: p-0001
    resource: "aws:111122223333/us-east-2/aws:ec2:DescribeVolumes:Volumes/vol-0123456789abcdef0"
    class: "not this configuration's"
    why: "a synthetic decision"
    on: 2026-12-12
"""

SHARED = """version: 1
shared:
  - ref: s-0001
    match:
      id: "vpc-0123456789abcdef0"
    why: "a synthetic shared network"
    on: 2026-12-12
"""


def operator_files(root: Path, *, current: str = DEFAULT_TAKE_ID) -> Path:
    """A store holding a take, the classified inventory's pointer and the operator's
    two files, written as the operator and `accept` would leave them."""
    st = store_of(root)
    write_take(st, store_files=True)
    frozen = st / "classified" / current
    frozen.mkdir(parents=True)
    for path, text in (
        (st / "decisions.yaml", DECISIONS),
        (st / "shared.yaml", SHARED),
        (st / "classified" / "current", current + "\n"),
        (frozen / "classes.jsonl", '{"resource": "x", "class": "shared, kept"}\n'),
        (frozen / "decisions.yaml", DECISIONS),
        (frozen / "shared.yaml", SHARED),
    ):
        path.write_text(text, encoding="utf-8")
        path.chmod(0o600)
    return st


def copy_environ(tmp_path: Path) -> dict[str, str]:
    """No git repository above ``tmp_path`` is found, whatever holds the tests."""
    return environ(GIT_CEILING_DIRECTORIES=str(tmp_path.resolve()))


def copies(copy_to: Path) -> list[Path]:
    return sorted(p for p in copy_to.iterdir())


@pytest.fixture
def copy_to(tmp_path: Path) -> Path:
    directory = tmp_path / "outside-copies"
    directory.mkdir()
    return directory


def test_the_three_are_copied_to_a_new_dated_directory(
    checkout: Path, tmp_path: Path, copy_to: Path
) -> None:
    st_path = operator_files(checkout)
    st = store.open_store(checkout, copy_environ(tmp_path))
    st.copy_outside(copy_to)
    made = copies(copy_to)
    assert len(made) == 1 and made[0].is_dir()
    assert COPY_NAME.match(made[0].name), made[0].name
    copied = files_under(made[0])
    assert copied["decisions.yaml"] == (st_path / "decisions.yaml").read_bytes()
    assert copied["shared.yaml"] == (st_path / "shared.yaml").read_bytes()
    others = ("decisions.yaml", "shared.yaml")
    pointer = {name: data for name, data in copied.items() if name not in others}
    assert [data.decode().strip() for data in pointer.values()] == [DEFAULT_TAKE_ID]
    for path in made[0].rglob("*"):
        assert for_owner_alone(path), path


def test_no_directory_is_made_when_nothing_changed(
    checkout: Path, tmp_path: Path, copy_to: Path
) -> None:
    operator_files(checkout)
    store.open_store(checkout, copy_environ(tmp_path)).copy_outside(copy_to)
    before = files_under(copy_to)
    time.sleep(1.1)
    store.open_store(checkout, copy_environ(tmp_path)).copy_outside(copy_to)
    assert len(copies(copy_to)) == 1
    assert files_under(copy_to) == before


@pytest.mark.parametrize(
    ("name", "text"),
    [
        ("decisions.yaml", DECISIONS.replace("a synthetic decision", "a changed decision")),
        ("shared.yaml", SHARED.replace("a synthetic shared network", "a changed reason")),
        ("classified/current", "20261213T000000Z\n"),
    ],
)
def test_a_change_makes_a_new_copy_and_every_earlier_copy_stays(
    checkout: Path, tmp_path: Path, copy_to: Path, name: str, text: str
) -> None:
    st_path = operator_files(checkout)
    store.open_store(checkout, copy_environ(tmp_path)).copy_outside(copy_to)
    earlier = files_under(copy_to)
    time.sleep(1.1)
    (st_path / name).write_text(text, encoding="utf-8")
    store.open_store(checkout, copy_environ(tmp_path)).copy_outside(copy_to)
    made = copies(copy_to)
    assert len(made) == 2
    assert all(COPY_NAME.match(p.name) for p in made)
    assert {k: v for k, v in files_under(copy_to).items() if k in earlier} == earlier
    newest = files_under(made[-1])
    assert text.strip() in {data.decode().strip() for data in newest.values()}


def test_the_inventory_itself_is_never_copied(
    checkout: Path, tmp_path: Path, copy_to: Path
) -> None:
    st_path = operator_files(checkout)
    store.open_store(checkout, copy_environ(tmp_path)).copy_outside(copy_to)
    (made,) = copies(copy_to)
    assert [p for p in made.iterdir() if p.is_dir()] == []
    copied = files_under(made)
    assert len(copied) == 3
    assert {"decisions.yaml", "shared.yaml"} <= set(copied)
    # The frozen copies of the operator's two files under classified/<take-id>/ hold
    # the same bytes as the live ones, which are copied; the frozen classes stand for
    # the classified inventory.
    frozen = "classified/" + DEFAULT_TAKE_ID + "/"
    inventory = {
        data
        for rel, data in files_under(st_path).items()
        if rel.startswith("takes/")
        or rel == frozen + "classes.jsonl"
        or rel in ("key", "README.txt")
    }
    assert not inventory & set(copied.values())


def test_the_write_function_allows_only_the_store_and_that_directory(
    checkout: Path, tmp_path: Path, copy_to: Path
) -> None:
    operator_files(checkout)
    st = store.open_store(checkout, copy_environ(tmp_path))
    st.copy_outside(copy_to)
    third = tmp_path / "third"
    third.mkdir()
    refused(lambda: st.write(third / "written.txt", "out\n"))
    refused(lambda: st.write(tmp_path / "beside-the-copies.txt", "out\n"))
    (made,) = copies(copy_to)
    refused(lambda: st.write(made / "history.jsonl", "out\n", append=True))
    assert not (made / "history.jsonl").exists()
    assert list(third.iterdir()) == []
    assert not (tmp_path / "beside-the-copies.txt").exists()


def test_a_relative_copy_to_is_refused(
    checkout: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    operator_files(checkout)
    elsewhere = tmp_path / "cwd"
    elsewhere.mkdir()
    (elsewhere / "copies").mkdir()
    monkeypatch.chdir(elsewhere)
    st = store.open_store(checkout, copy_environ(tmp_path))
    refused(lambda: st.copy_outside(Path("copies")))
    assert list((elsewhere / "copies").iterdir()) == []


def test_a_copy_to_inside_a_working_tree_is_refused(checkout: Path, tmp_path: Path) -> None:
    operator_files(checkout)
    inside = checkout / "copies"
    inside.mkdir()
    other_repo = tmp_path / "other-repo"
    (other_repo / "copies").mkdir(parents=True)
    git(other_repo, "init", "-q")
    st = store.open_store(checkout, copy_environ(tmp_path))
    for directory in (inside, other_repo / "copies", other_repo):
        refused(lambda directory=directory: st.copy_outside(directory))
    assert list(inside.iterdir()) == []
    assert list((other_repo / "copies").iterdir()) == []
    assert sorted(p.name for p in other_repo.iterdir()) == [".git", "copies"]


def test_a_copy_to_that_does_not_exist_is_refused_not_made(
    checkout: Path, tmp_path: Path
) -> None:
    operator_files(checkout)
    missing = tmp_path / "not-made"
    st = store.open_store(checkout, copy_environ(tmp_path))
    refused(lambda: st.copy_outside(missing))
    assert not missing.exists()


def test_with_no_copy_to_it_says_so_and_goes_on(
    checkout: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    st_path = operator_files(checkout)
    before = files_under(st_path)
    st = store.open_store(checkout, copy_environ(tmp_path))
    st.copy_outside(None)
    captured = capsys.readouterr()
    assert captured.err == NO_COPY + "\n"
    assert captured.out == ""
    assert files_under(st_path) == before


def test_the_script_never_restores_from_the_copy(
    make_checkout: Callable[..., Path], tmp_path: Path, copy_to: Path
) -> None:
    first = make_checkout(name="first")
    first_store = operator_files(first)
    store.open_store(first, copy_environ(tmp_path)).copy_outside(copy_to)

    # A newer copy that differs from the store: the store is not brought in line.
    time.sleep(1.1)
    newer = copy_to / "2099-01-01T00-00-00"
    newer.mkdir()
    (newer / "decisions.yaml").write_text("version: 1\n", encoding="utf-8")
    before = files_under(first_store)
    st = store.open_store(first, copy_environ(tmp_path))
    try:
        st.copy_outside(copy_to)
    except Exception:
        pass
    assert files_under(first_store) == before

    # A store the operator's files are gone from (after `just mirror-clean`), with
    # copies outside: nothing comes back by itself.
    second = make_checkout(name="second")
    write_take(store_of(second), store_files=True)
    st = store.open_store(second, copy_environ(tmp_path))
    try:
        st.copy_outside(copy_to)
    except Exception:
        pass
    assert not (store_of(second) / "decisions.yaml").exists()
    assert not (store_of(second) / "shared.yaml").exists()
    assert not (store_of(second) / "classified").exists()
