"""The store, `_private/account-inventory/`: the only writer (specification 002).

Research R10; contracts/files.md; contracts/cli.md "What every subcommand refuses
first"; FR-007, FR-008; decision D7 (the outside copy).

- ``open_store(cwd, environ)`` makes the store's proofs, by asking git, before the
  first write of every run, and gives a ``Store``. It writes nothing. A proof that
  fails raises ``Refusal`` with exit code 5 and the contract's fixed sentence.
- ``Store.write(target, data)`` is the one function that makes every write. It
  resolves its target, links followed, and refuses anything not inside the store or,
  once ``copy_outside`` has been given it, the outside copy's directory. Files and
  directories are created for the owner alone. A take's files are created new and
  never opened for writing again; only the views contracts/files.md names are
  replaced whole. ``Store.write(target, data, append=True)`` adds whole lines to the
  files contracts/files.md lets grow: ``classified/history.jsonl`` ("only grows"), and
  a take's line files (``requests.jsonl``, ``calls.jsonl``, ...) in the run that made
  them, "never [rewritten], once the take has ended". The first write of a run into
  the store writes ``README.txt`` and ``key`` when they are not there; neither is
  ever rewritten.
- ``Store.copy_outside(copy_to)`` copies the operator's hand-written files to a new
  dated directory under ``copy_to`` when they changed since the last copy (D7).

The script deletes nothing: no module holds a call that removes a file or a
directory.
"""

from __future__ import annotations

import os
import re
import secrets
import stat
import subprocess
import sys
import time
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path

# ------------------------------------------------------------------ the refusals


class Refusal(Exception):
    """A refusal of contracts/cli.md's closed list: its exit code and fixed sentence.

    The sentence is the whole message; the command prints it as
    ``refused: <sentence>`` and exits with ``code``.
    """

    def __init__(self, code: int, sentence: str) -> None:
        super().__init__(sentence)
        self.code = code
        self.sentence = sentence


class WriteRefused(Exception):
    """The write function refused a target. It is a fault of the script (exit 70),
    not a refusal the operator meets: no part of the target is in the message."""


NOT_IGNORED = "the store is not ignored by git"
TRACKED = "something under _private is tracked by git"
WORKTREE = "this is a linked worktree; run from the main checkout"
IN_CI = "this is CI; the inventory is never taken in CI"
NAME_TAKEN = "generated/account-inventory exists; the store's name is taken"
NO_ROOT = "the repository's root could not be found"

STORE_EXIT = 5

# ------------------------------------------------------------------ the layout

PRIVATE = "_private"
STORE_NAME = "account-inventory"

README = "README.txt"
KEY = "key"
DECISIONS = "decisions.yaml"
SHARED = "shared.yaml"
TAKES = "takes"
CLASSIFIED = "classified"
CURRENT = "current"
HISTORY = "history.jsonl"
TEARDOWN = "teardown"

# A take's id: its start in UTC (contracts/files.md).
TAKE_ID = re.compile(r"^[0-9]{8}T[0-9]{6}Z$")
TAKE_ID_FORMAT = "%Y%m%dT%H%M%SZ"

# The views of a take, replaced whole (contracts/files.md "Who writes what"); every
# other file of a take is created new and never written again.
TAKE_VIEWS = frozenset(
    {"to-decide.yaml", "urgent.json", "comparison.json", "findings.json", "proof.json"}
)
# The files that grow by whole lines (contracts/files.md "Who writes what"): a take's
# line files while the run that made them lasts, and the history of acceptances.
TAKE_LINES = frozenset(
    {
        "requests.jsonl",
        "calls.jsonl",
        "empty-answers.jsonl",
        "unread.jsonl",
        "resources.jsonl",
        "settings.jsonl",
    }
)
_COMPARISON_AGAINST = re.compile(r"^comparison-against-[0-9]{8}T[0-9]{6}Z\.json$")
_TEARDOWN_LIST = re.compile(r"^teardown-[0-9]{8}T[0-9]{6}Z\.json$")

# The outside copy (decision D7): its directory's name, and the three it holds.
COPY_NAME = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}-[0-9]{2}-[0-9]{2}$")
COPY_NAME_FORMAT = "%Y-%m-%dT%H-%M-%S"
NO_OUTSIDE_COPY = "no outside copy: settings.copy_to is not set"

README_TEXT = """\
This directory is the account inventory's store (specification 002).

It is written by scripts/inventory alone, and this file was written once, by the
script, when the store was first used. It holds each take of the AWS account and the
Google Cloud project, their classification, the classified inventory, and the
operator's two files, decisions.yaml and shared.yaml, which the operator writes by
hand. `key` is random and keys the digests of sensitive values.

Nothing here is ever committed: _private is ignored by git, and the script refuses
to write when it is not. The script deletes nothing.

`just mirror-clean` removes this directory. decisions.yaml and shared.yaml cannot be
made again by a new take: keep settings.copy_to set, and copy the latest outside copy
back by hand after a mirror-clean. The script never restores by itself.
"""

_FILE_MODE = 0o600
_DIR_MODE = 0o700


def new_take_id(now: datetime | None = None) -> str:
    """A take's id, ``YYYYMMDDTHHMMSSZ``, from its start in UTC."""
    moment = now or datetime.now(UTC)
    return moment.astimezone(UTC).strftime(TAKE_ID_FORMAT)


# ------------------------------------------------------------------- asking git


def _git(cwd: Path, environ: Mapping[str, str], *args: str) -> subprocess.CompletedProcess[str]:
    """Run git in ``cwd`` with ``environ``; never raises for git's own exit."""
    return subprocess.run(
        ["git", *args],
        cwd=cwd,
        env=dict(environ),
        capture_output=True,
        text=True,
        check=False,
    )


def inside_a_working_tree(directory: Path, environ: Mapping[str, str]) -> bool:
    """Whether git answers in ``directory``: inside a working tree, or a repository's
    own directory (research R10: "the script asks `git rev-parse` there and refuses
    when it answers")."""
    try:
        done = _git(directory, environ, "rev-parse", "--git-dir")
    except OSError:
        return True  # git could not be asked: nothing is proven outside
    return done.returncode == 0


def in_ci(environ: Mapping[str, str]) -> bool:
    """``CI`` or ``GITHUB_ACTIONS`` is set (FR-007: never in CI)."""
    return "CI" in environ or "GITHUB_ACTIONS" in environ


def _root(cwd: Path, environ: Mapping[str, str]) -> Path:
    """The repository's root, from ``git rev-parse --show-toplevel``: an absolute path
    that holds ``cfg/_config.yml``, or the refusal."""
    try:
        done = _git(cwd, environ, "rev-parse", "--show-toplevel")
    except OSError as exc:
        raise Refusal(STORE_EXIT, NO_ROOT) from exc
    text = done.stdout.strip() if done.returncode == 0 else ""
    if not text:
        raise Refusal(STORE_EXIT, NO_ROOT)
    root = Path(text)
    if not root.is_absolute() or not (root / "cfg" / "_config.yml").is_file():
        raise Refusal(STORE_EXIT, NO_ROOT)
    return root


def _linked_worktree(root: Path, environ: Mapping[str, str]) -> bool:
    done = _git(
        root, environ, "rev-parse", "--path-format=absolute", "--git-dir", "--git-common-dir"
    )
    lines = done.stdout.splitlines()
    if done.returncode != 0 or len(lines) != 2:
        return True  # not proven to be the main checkout
    git_dir, common_dir = (Path(line).resolve() for line in lines)
    return git_dir != common_dir


def open_store(cwd: Path | str, environ: Mapping[str, str]) -> Store:
    """Make the store's proofs and give the store; write nothing.

    In order: not in CI; the root found; the main checkout; the store's name not
    taken in ``generated/``; the store ignored by git; nothing under ``_private``
    tracked or staged. ``environ`` is the environment the proofs read and the one
    every git command of the store runs with.
    """
    env = dict(environ)
    if in_ci(env):
        raise Refusal(STORE_EXIT, IN_CI)
    root = _root(Path(cwd), env)
    if _linked_worktree(root, env):
        raise Refusal(STORE_EXIT, WORKTREE)
    taken = root / "generated" / STORE_NAME
    if taken.exists() or taken.is_symlink():
        raise Refusal(STORE_EXIT, NAME_TAKEN)
    probe = f"{PRIVATE}/{STORE_NAME}/{README}"
    if _git(root, env, "check-ignore", "-q", "--", probe).returncode != 0:
        raise Refusal(STORE_EXIT, NOT_IGNORED)
    listed = _git(root, env, "ls-files", "-z", "--", PRIVATE)
    if listed.returncode != 0 or listed.stdout:
        raise Refusal(STORE_EXIT, TRACKED)
    return Store(root, env)


# -------------------------------------------------------------------- the store


class Store:
    """The proven store. Made by ``open_store`` alone."""

    def __init__(self, root: Path, environ: Mapping[str, str]) -> None:
        self.root = root
        self.path = root / PRIVATE / STORE_NAME
        self._environ = dict(environ)
        self._copy_to: Path | None = None
        self._started = False
        # The take's line files this run made: only these grow (the take still runs).
        self._growing: set[Path] = set()

    # ---------------------------------------------------------------- the layout

    @property
    def decisions(self) -> Path:
        return self.path / DECISIONS

    @property
    def shared(self) -> Path:
        return self.path / SHARED

    @property
    def takes(self) -> Path:
        return self.path / TAKES

    @property
    def classified(self) -> Path:
        return self.path / CLASSIFIED

    @property
    def teardown(self) -> Path:
        return self.path / TEARDOWN

    def take(self, take_id: str) -> Path:
        """A take's directory, named by its id."""
        if not TAKE_ID.match(take_id):
            raise ValueError("a take's id is YYYYMMDDTHHMMSSZ")
        return self.takes / take_id

    # ------------------------------------------------------- the one write function

    def write(self, target: Path | str, data: str | bytes, *, append: bool = False) -> Path:
        """Write ``data`` to ``target``, the one function that makes every write.

        ``target`` is resolved, links followed, and must lie inside the store or the
        outside copy's directory. A file the layout does not name as a view is
        created new and never written again. With ``append``, ``data`` is one whole
        line or more (it ends in a newline) added to a file that grows:
        ``classified/history.jsonl``, made when it is not there; or a take's line
        file, made by this call when it is not there and grown afterwards only by
        the same run. Gives the resolved path.
        """
        payload = data.encode("utf-8") if isinstance(data, str) else bytes(data)
        resolved = Path(target).resolve()
        store = self.path.resolve()
        outside = self._copy_to.resolve() if self._copy_to is not None else None
        relative = resolved.relative_to(store) if _strictly_inside(resolved, store) else None
        if relative is not None:
            if append:
                self._may_grow(relative, resolved, payload)
            if not self._started:
                self._started = True
                self._start()
            replace = not append and self._is_view(relative)
            base = store
        elif outside is not None and _strictly_inside(resolved, outside):
            if append:
                raise WriteRefused("nothing grows in the outside copy")
            replace = False
            base = outside
        else:
            raise WriteRefused("a target outside the store")
        self._make_parents(resolved.parent, base)
        if append and relative is not None:
            self._grow(relative, resolved, payload)
        elif replace:
            _replace_whole(resolved, payload)
        else:
            _create_new(resolved, payload)
        return resolved

    def _may_grow(self, relative: Path, resolved: Path, payload: bytes) -> None:
        """Refuse, before anything is written, an ``append`` the layout does not
        allow."""
        if not payload.endswith(b"\n"):
            raise WriteRefused("a line added is whole")
        if relative.parts == (CLASSIFIED, HISTORY):
            return
        if not self._is_take_lines(relative):
            raise WriteRefused("this file does not grow")
        there = resolved.exists() or resolved.is_symlink()
        if there and resolved not in self._growing:
            raise WriteRefused("a take's file is not written once the take has ended")

    def _grow(self, relative: Path, resolved: Path, payload: bytes) -> None:
        if relative.parts == (CLASSIFIED, HISTORY):
            _append(resolved, payload, create=True)
        elif resolved in self._growing:
            _append(resolved, payload, create=False)
        else:
            _create_new(resolved, payload)
            self._growing.add(resolved)

    @staticmethod
    def _is_take_lines(relative: Path) -> bool:
        parts = relative.parts
        return (
            len(parts) == 3
            and parts[0] == TAKES
            and bool(TAKE_ID.match(parts[1]))
            and parts[2] in TAKE_LINES
        )

    def _start(self) -> None:
        """The first write of a run into the store: the store's directory, then
        ``README.txt`` and ``key`` when they are not there (written once)."""
        private = self.root / PRIVATE
        for directory in (private, self.path):
            if not directory.exists():
                directory.mkdir(mode=_DIR_MODE)
        store = self.path.resolve()
        if not _strictly_inside(store, self.root.resolve()):
            raise WriteRefused("the store is not inside the checkout")
        readme, key = store / README, store / KEY
        if not (readme.exists() or readme.is_symlink()):
            _create_new(readme, README_TEXT.encode("utf-8"))
        if not (key.exists() or key.is_symlink()):
            _create_new(key, (secrets.token_hex(32) + "\n").encode("ascii"))

    @staticmethod
    def _is_view(relative: Path) -> bool:
        """Whether a path in the store is one the layout replaces whole."""
        parts = relative.parts
        if len(parts) == 3 and parts[0] == TAKES and TAKE_ID.match(parts[1]):
            name = parts[2]
            return name in TAKE_VIEWS or bool(_COMPARISON_AGAINST.match(name))
        if parts == (CLASSIFIED, CURRENT):
            return True
        return len(parts) == 2 and parts[0] == TEARDOWN and bool(_TEARDOWN_LIST.match(parts[1]))

    @staticmethod
    def _make_parents(directory: Path, base: Path) -> None:
        """Make the directories from ``base`` down to ``directory``, for the owner
        alone; ``base`` itself must exist."""
        if not base.is_dir():
            raise WriteRefused("the base directory is missing")
        missing: list[Path] = []
        here = directory
        while here != base:
            if here.exists():
                if not here.is_dir():
                    raise WriteRefused("a parent is not a directory")
                break
            missing.append(here)
            here = here.parent
        for path in reversed(missing):
            path.mkdir(mode=_DIR_MODE)
            if not _strictly_inside(path.resolve(), base) or path.is_symlink():
                raise WriteRefused("a parent leads out")

    # ----------------------------------------------------- the outside copy (D7)

    def copy_outside(self, copy_to: Path | str | None) -> Path | None:
        """Copy ``decisions.yaml``, ``shared.yaml`` and the classified inventory's
        pointer ``classified/current`` to ``<copy_to>/<YYYY-MM-DDTHH-MM-SS>/`` when
        any of them changed since the last copy; give the new directory, or None.

        ``copy_to`` is given (the caller has read ``settings.copy_to``); this does
        not read ``decisions.yaml``'s settings. It must be an absolute directory
        that exists and is outside every git working tree. With None, standard error
        carries ``no outside copy: settings.copy_to is not set`` and nothing is done.
        Nothing is ever read back from the copies into the store.
        """
        if copy_to is None:
            print(NO_OUTSIDE_COPY, file=sys.stderr)
            return None
        given = Path(copy_to)
        if not given.is_absolute():
            raise WriteRefused("copy_to is not absolute")
        if not given.is_dir():
            raise WriteRefused("copy_to is not a directory that exists")
        directory = given.resolve()
        if inside_a_working_tree(directory, self._environ):
            raise WriteRefused("copy_to is inside a git working tree")
        if _strictly_inside(directory, self.path.resolve()) or directory == self.path.resolve():
            raise WriteRefused("copy_to is inside the store")

        current = self._operator_files()
        if not current:
            return None  # nothing the operator wrote: nothing to keep
        if current == _latest_copy(directory):
            return None
        self._copy_to = directory
        made = _fresh_copy_directory(directory)
        for name, payload in sorted(current.items()):
            self.write(made / name, payload)
        return made

    def _operator_files(self) -> dict[str, bytes]:
        """The three the outside copy holds, as they stand in the store: the
        operator's two files and the pointer's take id, each when present."""
        found: dict[str, bytes] = {}
        for name, path in (
            (DECISIONS, self.decisions),
            (SHARED, self.shared),
            (CURRENT, self.classified / CURRENT),
        ):
            if path.is_file():
                found[name] = path.read_bytes()
        return found


# ---------------------------------------------------------------------- helpers


def _strictly_inside(path: Path, base: Path) -> bool:
    return path != base and path.is_relative_to(base)


def _create_new(path: Path, payload: bytes) -> None:
    """Create ``path`` new, for the owner alone; refused when anything is there."""
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(path, flags, _FILE_MODE)
    except FileExistsError as exc:
        raise WriteRefused("a file written once is there already") from exc
    with os.fdopen(fd, "wb") as handle:
        handle.write(payload)
        handle.flush()
        os.fsync(handle.fileno())


def _append(path: Path, payload: bytes, *, create: bool) -> None:
    """Add ``payload`` at the end of ``path``, a plain file for the owner alone;
    with ``create``, made when it is not there. Nothing before the end is touched."""
    flags = os.O_WRONLY | os.O_APPEND | getattr(os, "O_NOFOLLOW", 0)
    if create:
        flags |= os.O_CREAT
    try:
        fd = os.open(path, flags, _FILE_MODE)
    except OSError as exc:
        raise WriteRefused("a file that grows could not be opened") from exc
    with os.fdopen(fd, "ab") as handle:
        status = os.fstat(handle.fileno())
        if not stat.S_ISREG(status.st_mode) or status.st_mode & 0o077:
            raise WriteRefused("a file that grows is not a plain file for the owner alone")
        handle.write(payload)
        handle.flush()
        os.fsync(handle.fileno())


def _replace_whole(path: Path, payload: bytes) -> None:
    """Replace a view whole: written beside it in the store, then renamed over it."""
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise WriteRefused("a view is not a plain file")
    partial = path.with_name(f".{path.name}.{secrets.token_hex(8)}.partial")
    _create_new(partial, payload)
    os.replace(partial, path)


def _latest_copy(directory: Path) -> dict[str, bytes] | None:
    """The three as the latest copy under ``directory`` holds them, to tell whether
    anything changed; None when there is no copy. Read only for comparing."""
    names = sorted(
        p.name for p in directory.iterdir() if COPY_NAME.match(p.name) and p.is_dir()
    )
    if not names:
        return None
    latest = directory / names[-1]
    return {
        name: (latest / name).read_bytes()
        for name in (DECISIONS, SHARED, CURRENT)
        if (latest / name).is_file()
    }


def _fresh_copy_directory(directory: Path) -> Path:
    """A name for a new copy, ``YYYY-MM-DDTHH-MM-SS`` in UTC, not yet taken; when the
    second's name is taken, the next second's."""
    for _ in range(5):
        made = directory / datetime.now(UTC).strftime(COPY_NAME_FORMAT)
        if not (made.exists() or made.is_symlink()):
            return made
        time.sleep(1.0 - (time.time() % 1.0) + 0.01)
    raise WriteRefused("no free name for the outside copy")
