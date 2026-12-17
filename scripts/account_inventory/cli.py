"""The terminal's contract (specification 002): subcommands, the seven lines, exit codes.

contracts/cli.md "Rules every subcommand keeps"; research R11; FR-010, FR-012, FR-013;
reading G.

- ``main(argv)`` parses one command line of the eight subcommands and runs it. A wrong
  command line exits 2. The first refusals, in order: CI, for every subcommand; then,
  for every subcommand but ``catalogue``, the store's proofs (``store.open_store``).
  A fault inside the script exits 70 and prints only ``fault_lines``: the type of
  the error (and of its cause) and the script's own frames, file, line and
  function, never a message, so that no part of a resource reaches either stream
  (T103).
- ``print_seven_lines(store)`` prints the seven lines on standard output from the
  latest take's latest classification, or, for the take that is the classified
  inventory, from its frozen classification.
- ``check`` is the specification's acceptance (FR-013): it makes no call and writes
  nothing, and its status line names its reasons, separated by ", ", never counted.
  ``accept`` makes the latest take the classified inventory; ``teardown-list`` writes
  specification 001's list only when ``check`` would pass, and prints its path as
  ``teardown: <path>``.
- ``refuse(code, sentence)`` prints ``refused: <sentence>`` on standard error and
  exits with ``code``; a sentence off the contract's closed list, or with another
  code, is a fault (exit 70): the sentence is not printed, only ``OFF_THE_LIST``.

Standard output carries the seven lines and nothing else; standard error carries
only the contract's shapes. argparse's own messages (usage, help) are therefore never
printed: a wrong command line exits 2 in silence.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import re
import sys
import threading
import time
import traceback
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, NoReturn

from account_inventory import (
    catalogue,
    ci_guard,
    classify,
    compare,
    proof,
    records,
    sender_aws,
    sender_gcp,
    store,
    sweep,
    teardown,
    urgent,
)
from account_inventory import places as places_module
from account_inventory.classify import Account
from account_inventory.places import Place
from account_inventory.store import TAKE_ID, Refusal, Store

# ------------------------------------------------------------------- exit codes

DONE = 0
CHECK_FAILED = 1
WRONG_COMMAND_LINE = 2
REFUSED_CI_RUNS = 3
UNSETTLED = 4
REFUSED_STORE = 5
REFUSED_ACCEPTANCE = 6
REFUSED_SESSION = 7
PROOF_FAILED = 8
REFUSED_OPERATOR = 9
FAULT = 70
FAULT_LINE = "fault: {name}; exit 70"
OFF_THE_LIST = "fault: a refusal off the closed list; exit 70"
_OWN = Path(__file__).resolve().parent

# ----------------------------------------------------------- the closed list

# The one thing of a place a refusal may name: regions, each a name the operator wrote
# under ``settings.<type>.accounts`` or a region the committed configuration declares
# (T124). An account is never named: the refusal gives its entry's line (T130).
_REGION_NAMES = r"[a-z][a-z0-9-]{0,62}(?:, [a-z][a-z0-9-]{0,62})*"
_ACCOUNTS = "settings.{cloud}.accounts"
NO_SUCH_ACCOUNT = _ACCOUNTS + " names an account the inventory does not read: line {line}"
NO_SUCH_REGION = _ACCOUNTS + " names a region the account does not have: {names}"
LEFT_OUT_DECLARED = _ACCOUNTS + " leaves out a declared region: {names}"
RESTRICTED = "regions: restricted"
REFUSALS: tuple[tuple[int, re.Pattern[str]], ...] = tuple(
    (code, re.compile(pattern))
    for code, pattern in (
        (3, r"a run of this repository's workflow is in progress"),
        (3, r"the workflow's runs could not be read"),
        (5, re.escape(store.NOT_IGNORED)),
        (5, re.escape(store.TRACKED)),
        (5, re.escape(store.WORKTREE)),
        (5, re.escape(store.IN_CI)),
        (5, re.escape(store.NAME_TAKEN)),
        (5, re.escape(store.NO_ROOT)),
        (6, r"the take is unsettled"),
        (6, r"[0-9]+ unclassified, [0-9]+ unconfirmed"),
        (6, r"that is not the latest take"),
        (7, r"no session: (?:aws|gcp)"),
        (7, r"signed in to another account or project: (?:aws|gcp)"),
        (9, r"decisions\.yaml does not read: line [1-9][0-9]*"),
        (9, r"shared\.yaml does not read: line [1-9][0-9]*"),
        (
            9,
            r"two decisions about the same thing: [A-Za-z0-9][A-Za-z0-9._-]{0,63}"
            r" and [A-Za-z0-9][A-Za-z0-9._-]{0,63}",
        ),
        (9, r"no recorded resource carries the mark this script computed"),
        (
            9,
            r"a decision approves for teardown what nothing shows this configuration made: "
            r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}",
        ),
        (
            9,
            r"a decision approves for teardown what this configuration keeps: "
            r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}",
        ),
        (
            9,
            r"a decision approves for teardown a part of what stays: "
            r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}",
        ),
        (
            9,
            r"settings\.(?:aws|gcp)\.accounts names an account the inventory does not read: "
            r"line [1-9][0-9]*",
        ),
        (
            9,
            r"settings\.(?:aws|gcp)\.accounts names a region the account does not have: "
            + _REGION_NAMES,
        ),
        (
            9,
            r"settings\.(?:aws|gcp)\.accounts leaves out a declared region: " + _REGION_NAMES,
        ),
        (2, r"the environment is missing; run: just scripts/init"),
    )
)


def on_the_closed_list(code: int, sentence: str) -> bool:
    """Whether ``sentence`` is on contracts/cli.md's closed list with ``code``."""
    return any(c == code and pattern.fullmatch(sentence) for c, pattern in REFUSALS)


def refuse(code: int, sentence: str) -> NoReturn:
    """Print ``refused: <sentence>`` on standard error and exit with ``code``. A
    sentence off the closed list, or with another code, is a fault of the script: a
    ``fault:`` line that does not repeat it is printed, and the exit is 70."""
    if not on_the_closed_list(code, sentence):
        print(OFF_THE_LIST, file=sys.stderr)
        raise SystemExit(FAULT)
    print(f"refused: {sentence}", file=sys.stderr)
    raise SystemExit(code)


# ------------------------------------------------------------- the seven lines

SEVEN = (
    "this configuration's, recorded",
    "this configuration's foundation, kept",
    "this configuration's, unrecorded",
    "shared, kept",
    "unread",
    "unclassified",
    "differences",
)
# The classes counted on the first four lines, in their order; "not this
# configuration's" is never counted on either stream (FR-012).
_COUNTED_CLASSES = SEVEN[:4]
_CLASSES_FILE = re.compile(r"^classes-([1-9][0-9]*)\.jsonl$")
DASH = "-"


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            row = json.loads(line)
            if not isinstance(row, dict):
                raise ValueError("a line that is not an object")
            rows.append(row)
    return rows


def _read_json(path: Path) -> Any:
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def latest_take(store_dir: Path) -> Path | None:
    """The latest take's directory: the greatest take id under ``takes/``."""
    takes = store_dir / store.TAKES
    if not takes.is_dir():
        return None
    ids = sorted(p.name for p in takes.iterdir() if TAKE_ID.match(p.name) and p.is_dir())
    return takes / ids[-1] if ids else None


def is_settled(take_dir: Path) -> bool:
    """A take is settled when its ``take.json`` says so and has its end."""
    take = _read_json(take_dir / "take.json")
    return isinstance(take, dict) and take.get("state") == "settled" and bool(take.get("ended"))


def latest_classification(take_dir: Path) -> Path | None:
    """The take's latest classification, ``classes-<n>.jsonl`` with the greatest n."""
    found = [
        (int(match.group(1)), p)
        for p in take_dir.iterdir()
        if (match := _CLASSES_FILE.match(p.name)) and p.is_file()
    ]
    return max(found)[1] if found else None


def seven_counts(
    store_dir: Path, take_dir: Path | None = None, differences: int | None = None
) -> list[str]:
    """The seven values, in order: every one ``-`` when there is no take or the latest
    is unsettled; ``differences`` ``-`` when there is no classified inventory to
    compare with (or no comparison beside it to vouch for).

    The four classes and ``unclassified`` are counted over the take's resources from
    its latest classification: a resource with no settled class is unclassified.
    ``unread`` counts the take's unread outcomes that ask for the operator (FR-004 as
    amended on 2026-12-16) and that no decision covers, as the latest classification's
    unread lines say (reading AC), else as ``unread.jsonl`` says.
    ``take_dir``
    names another take than the latest (``compare --take``); ``differences`` is a
    comparison's own number (``compare``).
    """
    take_dir = take_dir if take_dir is not None else latest_take(store_dir)
    if take_dir is None or not is_settled(take_dir):
        return [DASH] * 7
    shown = str(differences) if differences is not None else _differences(store_dir, take_dir)
    return [*_six(take_dir, _classification(store_dir, take_dir)), shown]


def _classification(store_dir: Path, take_dir: Path) -> list[dict[str, Any]]:
    """A take's classification in force: the frozen one when it is the classified
    inventory, else its latest."""
    file = _frozen_classification(store_dir, take_dir) or latest_classification(take_dir)
    return _read_jsonl(file) if file is not None else []


def _frozen_classification(store_dir: Path, take_dir: Path) -> Path | None:
    """The frozen classification, when the take is the classified inventory: it
    changes only by ``accept``."""
    if compare.current(store_dir) != take_dir.name:
        return None
    return store_dir / store.CLASSIFIED / take_dir.name / compare.FROZEN


def _six(take_dir: Path, rows_all: list[dict[str, Any]]) -> list[str]:
    """The first six values, from one classification's lines."""
    keys = [row.get("key") for row in _read_jsonl(take_dir / "resources.jsonl")]
    rows = {row.get("resource"): row for row in rows_all if "resource" in row}
    counts = dict.fromkeys(_COUNTED_CLASSES, 0)
    unclassified = 0
    for key in keys:
        row = rows.get(key)
        cls = row.get("class") if row is not None else None
        if row is None or row.get("status") != "settled" or not isinstance(cls, str):
            unclassified += 1
        elif cls in counts:
            counts[cls] += 1
    marks = [r for r in rows_all if "unread" in r]
    if marks:
        # reading AC: the latest run of the rules says which decision covers each line,
        # and whether the line asks for one (FR-004 as amended; a line written before
        # the amendment asks)
        unread = sum(1 for row in marks if not row.get("ref") and row.get("asks", True))
    else:
        unread = sum(
            1
            for row in _read_jsonl(take_dir / "unread.jsonl")
            if not row.get("ref") and classify.asks(row)
        )
    values = [str(counts[cls]) for cls in _COUNTED_CLASSES]
    return [*values, str(unread), str(unclassified)]


def _differences(store_dir: Path, take_dir: Path) -> str:
    pointer = store_dir / store.CLASSIFIED / store.CURRENT
    if not pointer.is_file():
        return DASH
    current = pointer.read_text(encoding="utf-8").strip()
    if not TAKE_ID.match(current):
        return DASH
    if current == take_dir.name:
        return "0"
    comparison = _read_json(take_dir / "comparison.json")
    if not isinstance(comparison, dict) or comparison.get("older") != current:
        return DASH
    number = comparison.get("differences")
    if isinstance(number, bool) or not isinstance(number, int) or number < 0:
        return DASH
    return str(number)


def print_seven_lines(
    store_dir: Path | str | Store, take_dir: Path | None = None, differences: int | None = None
) -> None:
    """Print the seven lines, all seven, in order, on standard output."""
    directory = store_dir.path if isinstance(store_dir, Store) else Path(store_dir)
    _print_values(seven_counts(directory, take_dir, differences))


def _print_values(values: Sequence[str]) -> None:
    for label, value in zip(SEVEN, values, strict=True):
        print(f"{label}: {value}")


# ------------------------------------------------------------ the command line


class _WrongCommandLine(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    """argparse, silent: a wrong command line raises instead of printing."""

    def error(self, message: str) -> NoReturn:
        raise _WrongCommandLine(message)

    def exit(self, status: int = 0, message: str | None = None) -> NoReturn:
        raise _WrongCommandLine(message or "")


def _take_id(text: str) -> str:
    if not TAKE_ID.match(text):
        raise argparse.ArgumentTypeError("a take's id is YYYYMMDDTHHMMSSZ")
    return text


def _minutes(text: str) -> int:
    if not text.isdigit():
        raise argparse.ArgumentTypeError("a whole number of minutes")
    return int(text)


def _workers(text: str) -> int:
    if not text.isdigit() or int(text) < 1:
        raise argparse.ArgumentTypeError("a whole number, 1 or more")
    return int(text)


SUBCOMMANDS = (
    "take",
    "classify",
    "compare",
    "accept",
    "check",
    "proof",
    "teardown-list",
    "catalogue",
)


def build_parser() -> argparse.ArgumentParser:
    """The parser of contracts/cli.md's eight subcommands."""
    parser = _Parser(prog="scripts/inventory", add_help=False, allow_abbrev=False)
    sub = parser.add_subparsers(dest="subcommand", required=True, parser_class=_Parser)

    def add(name: str) -> argparse.ArgumentParser:
        return sub.add_parser(name, add_help=False, allow_abbrev=False)

    take = add("take")
    take.add_argument("--session-wait", type=_minutes, default=30)
    take.add_argument("--network-wait", type=_minutes, default=60)
    take.add_argument("--workers", type=_workers, default=24)

    add("classify").add_argument("--take", type=_take_id)

    compare = add("compare")
    compare.add_argument("--take", type=_take_id)
    compare.add_argument("--against", type=_take_id)

    add("accept").add_argument("take_id", metavar="TAKE-ID", type=_take_id)

    add("check")

    proof = add("proof")
    proof.add_argument("--take", type=_take_id)
    proof.add_argument("--wait", type=_minutes, default=15)

    add("teardown-list")

    catalogue = add("catalogue")
    action = catalogue.add_subparsers(dest="action", required=True, parser_class=_Parser)
    action.add_parser("build", add_help=False, allow_abbrev=False)
    action.add_parser("verify", add_help=False, allow_abbrev=False).add_argument(
        "--offline", action="store_true"
    )
    return parser


def parse(argv: Sequence[str]) -> argparse.Namespace | None:
    """The command line parsed, or None when it is wrong."""
    try:
        return build_parser().parse_args(list(argv))
    except _WrongCommandLine:
        return None


# ------------------------------------------------------------------- the clouds


def _utc_now() -> datetime.datetime:
    return datetime.datetime.now(datetime.UTC)


@dataclass
class Clouds:
    """How ``take`` and ``proof`` reach the clouds: the guarded senders and the
    committed catalogues. ``CLOUDS`` gives the real ones; the fast tests give
    synthetic clouds in their place (T034).

    - ``aws_sender(place, profile, *, catalogue, allowed, take_id, log, key, clock,
      sleep)``: a guarded AWS sender on a fresh reading of the sign-in.
    - ``gcp_sender(place, *, take_id, log, key, clock, sleep)``: a GET-only sender on a
      fresh reading of the sign-in.
    - ``catalogues()``: the AWS and the Google catalogue, each by call id.
    """

    aws_sender: Callable[..., Any]
    gcp_sender: Callable[..., Any]
    catalogues: Callable[[], tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]]
    clock: Callable[[], datetime.datetime] = _utc_now
    sleep: Callable[[float], None] = time.sleep


def _real_aws_sender(
    place: Place,
    profile: str | None,
    *,
    catalogue: Mapping[str, Mapping[str, Any]],
    allowed: Iterable[str],
    take_id: str,
    log: Callable[[dict[str, Any]], None],
    key: bytes,
    clock: Callable[[], datetime.datetime],
    sleep: Callable[[float], None],
) -> Any:
    import botocore.session

    session = botocore.session.Session(profile=profile) if profile else botocore.session.Session()
    return sender_aws.AwsSender(
        session=session,
        place=place.id,
        catalogue=catalogue,
        allowed=allowed,
        take_id=take_id,
        log=log,
        key=key,
        clock=clock,
        sleep=sleep,
    )


def _real_gcp_sender(
    place: Place,
    *,
    take_id: str,
    log: Callable[[dict[str, Any]], None],
    key: bytes,
    clock: Callable[[], datetime.datetime],
    sleep: Callable[[float], None],
) -> Any:
    return sender_gcp.GcpSender(
        transport=sender_gcp.AuthTransport(),
        place=place.id,
        project=place.name,
        take_id=take_id,
        log=log,
        key=key,
        clock=clock,
        sleep=sleep,
    )


def committed_catalogues() -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    """The committed AWS and Google catalogues, each by call id."""

    def load(name: str) -> dict[str, dict[str, Any]]:
        entries = json.loads((catalogue.DATA / name).read_text(encoding="utf-8"))
        return {str(e["id"]): e for e in entries}

    return load(catalogue.AWS_CATALOGUE), load(catalogue.GCP_CATALOGUE)


def real_clouds() -> Clouds:
    return Clouds(
        aws_sender=_real_aws_sender,
        gcp_sender=_real_gcp_sender,
        catalogues=committed_catalogues,
    )


CLOUDS: Callable[[], Clouds] = real_clouds


# ------------------------------------------------------------------- take


TAKE_SETTLED = "take: settled"
TAKE_UNSETTLED = "take: unsettled: {reason}"
INTERRUPTED = "interrupted"
RECORDS_MOVED = "records moved"
URGENT_NONE = "urgent: -"  # no urgent findings were looked for in this take
UNSETTLED_TAKE = "the take is unsettled"
# The Google calls whose versions are prereleases: the kinds that exist only in a beta.
_PRERELEASE = re.compile(r"^gcp:[^:.]+\.v[0-9]+(?:p[0-9]+)?(?:alpha|beta)[0-9]*:")


class _Requests:
    """Every request of a run, in order: held until the take's directory is made,
    then each written as one line of ``requests.jsonl`` through the store."""

    def __init__(self) -> None:
        self.held: list[dict[str, Any]] = []
        self.target: Path | None = None
        self.store: Store | None = None
        self._lock = threading.Lock()

    def __call__(self, line: dict[str, Any]) -> None:
        with self._lock:
            if self.store is None or self.target is None:
                self.held.append(dict(line))
                return
            self.store.write(self.target, json.dumps(line, sort_keys=True) + "\n", append=True)

    def open(self, st: Store, target: Path) -> None:
        with self._lock:
            self.store, self.target = st, target
            held, self.held = self.held, []
            if held:
                text = "".join(json.dumps(line, sort_keys=True) + "\n" for line in held)
                st.write(target, text, append=True)


def _digest(*paths: Path) -> str:
    made = hashlib.sha256()
    for path in sorted(paths):
        made.update(path.name.encode("utf-8") + b"\0")
        made.update(path.read_bytes() if path.is_file() else b"")
    return made.hexdigest()


def _versions() -> dict[str, str]:
    import botocore

    data = catalogue.DATA
    return {
        "script": _digest(*Path(__file__).resolve().parent.glob("*.py")),
        "botocore": str(botocore.__version__),
        "catalogue": _digest(data / catalogue.AWS_CATALOGUE, data / catalogue.GCP_CATALOGUE),
        "overrides": _digest(data / catalogue.AWS_OVERRIDES, data / catalogue.GCP_OVERRIDES),
        "would_bill": _digest(data / catalogue.WOULD_BILL),
        "outcomes": _digest(data / "outcomes.yaml"),
    }


def _commit(root: Path, environ: Mapping[str, str]) -> dict[str, Any]:
    head = store._git(root, environ, "rev-parse", "HEAD")
    status = store._git(root, environ, "status", "--porcelain", "--untracked-files=no")
    return {
        "sha": head.stdout.strip() if head.returncode == 0 else None,
        "clean": status.returncode == 0 and not status.stdout.strip(),
    }


def _iso(when: datetime.datetime) -> str:
    return when.astimezone(datetime.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _took(seconds: float) -> str:
    whole = max(0, int(seconds))
    return f"{whole // 3600:02d}:{whole % 3600 // 60:02d}:{whole % 60:02d}"


PROGRESS = "progress: {percent}% {took}"


class _Progress:
    """``progress: NN% HH:MM:SS`` on standard error during ``take``, only when it is
    a terminal (contracts/cli.md "What reaches the terminal"; research R11; T096):
    the share of the places swept so far, each place an equal part, and the time since
    the take began. A line is printed when the whole percentage moves."""

    def __init__(
        self,
        places: int,
        began: datetime.datetime,
        clock: Callable[[], datetime.datetime],
        stream: Any,
    ) -> None:
        self.places = max(1, places)
        self.began = began
        self.clock = clock
        self.stream = stream
        self.last = -1

    def of_place(self, n: int) -> Callable[[int, int], None] | None:
        """What the sweep of the ``n``-th place tells, or None when standard error
        is no terminal."""
        isatty = getattr(self.stream, "isatty", None)
        if not callable(isatty) or not isatty():
            return None

        def told(done: int, of: int) -> None:
            percent = int(100 * (n + (done / of if of else 1)) / self.places)
            if percent <= self.last:
                return
            self.last = percent
            took = _took((self.clock() - self.began).total_seconds())
            print(PROGRESS.format(percent=percent, took=took), file=self.stream)

        return told


def _jsonl(rows: Iterable[Mapping[str, Any]]) -> str:
    return "".join(json.dumps(dict(row), sort_keys=True) + "\n" for row in rows)


def _shown(path: Path) -> str:
    """A path inside the store, as the operator's shell would reach it from here."""
    return os.path.relpath(path, Path.cwd())


def _session_back(probe: Callable[[], object]) -> Callable[[], bool]:
    def asked() -> bool:
        try:
            probe()
        except Refusal:
            return False
        return True

    return asked


@dataclass
class _Run:
    """What one take has gathered so far."""

    take_id: str
    began: datetime.datetime
    places: list[Place]
    allowed: set[str]
    profiles: dict[str, tuple[str | None, str]] = field(default_factory=dict)
    signed_in_as: dict[str, str] = field(default_factory=dict)
    regions: list[dict[str, Any]] = field(default_factory=list)
    restriction: dict[str, Any] = field(default_factory=dict)
    limits: list[str] = field(default_factory=list)
    session_pauses: list[dict[str, Any]] = field(default_factory=list)
    network_pauses: list[dict[str, Any]] = field(default_factory=list)
    calls: list[dict[str, Any]] = field(default_factory=list)
    empty: list[dict[str, Any]] = field(default_factory=list)
    unread: list[dict[str, Any]] = field(default_factory=list)
    settings: list[dict[str, Any]] = field(default_factory=list)
    resources: list[dict[str, Any]] = field(default_factory=list)
    findings: dict[str, Any] = field(default_factory=dict)
    records: Any = None
    declarations: dict[str, Any] = field(default_factory=dict)
    # every AWS sender the take made: its probes', the region reading's, the state
    # files' readers' and the sweep's, for the access keys they signed with (T146)
    aws_senders: list[Any] = field(default_factory=list)
    stopped: str | None = None


@dataclass
class _Where:
    """Step 5's reading of one place: its regions, and Google's zones and enabled
    services."""

    regions: list[dict[str, Any]]
    zones: list[str] = field(default_factory=list)
    enabled: set[str] = field(default_factory=set)
    # the answer that left the regions (or Google's zones) unread (T092, T102)
    places_unread: dict[str, Any] | None = None


def _read_where(run: _Run, place: Place, sender: Any, clouds: Clouds) -> _Where:
    """Step 5 for one place: AWS's regions and their status (reading K); Google's
    regions, each on, with their zones, and the project's enabled services."""
    when = _iso(clouds.clock())
    if place.cloud == "aws":
        refused: list[tuple[str, places_module.CloudError]] = []
        read = places_module.read_regions(sender, place, when=when, refused=refused)
        for call, error in refused:
            run.limits.append(
                f"{call} could not be read for {place.id}: {error.code}; "
                + (
                    "the regions' status is read by the other reading alone"
                    if read is not None
                    else "every regional call is unread"
                )
            )
        regions = [
            *(read or []),
            {"place": place.id, "name": "global", "status": "on", "status_source": "no region"},
        ]
        for region in regions:
            region.setdefault("zones", None)
        run.regions.extend(regions)
        # T102: both readings refused; the regional calls are unread at every region
        unread = sender_aws.answer_of(refused[0][1]) if read is None else None
        return _Where(regions, places_unread=unread)
    enabled = places_module.enabled_services(sender, place)
    answers: list[dict[str, Any]] = []
    found = places_module.gcp_regions(sender, place, when=when, answers=answers)
    if enabled is None:
        run.limits.append(f"the enabled services of {place.id} could not be read")
    if found is None:
        run.limits.append(f"the regions of {place.id} could not be read")
    regions = [
        {
            "place": place.id,
            "name": "global",
            "status": "on",
            "status_source": "no region",
            "zones": None,
        },
        *(found or []),
    ]
    run.regions.extend(regions)
    zones = [z for r in found or [] for z in (r.get("zones") or [])]
    unread = None
    if found is None:
        unread = answers[0] if answers else {"type": "exception", "name": "unknown"}
    return _Where(regions, zones, enabled or set(), unread)


def _known_accounts(accounts: Iterable[Account], places: list[Place]) -> None:
    """Each account of the settings is a place the inventory reads: the account or
    the project ``bootstrap.yaml`` names and a runtime declares. Another is refused
    (exit 9) by its entry's line, never by its name; the tree alone is read, so no
    session is asked for and no call made (T130)."""
    read = {place.id for place in places}
    for account in accounts:
        if account.place not in read:
            raise Refusal(
                REFUSED_OPERATOR,
                NO_SUCH_ACCOUNT.format(cloud=account.cloud, line=account.line),
            )


def _profile(accounts: Iterable[Account], place: Place | None) -> str | None:
    """The ``profile`` of the settings' entry that is ``place`` (decision D5; T134),
    None when it has none or the place has no entry: the runtime's is used."""
    if place is None:
        return None
    return next((a.profile for a in accounts if a.place == place.id and a.profile), None)


def _restrict(
    root: Path,
    accounts: Iterable[Account],
    places: list[Place],
    wheres: Mapping[str, _Where],
    limits: list[str],
) -> dict[str, Any]:
    """FR-002 as amended (T124, T130): each account's ``regions`` laid over what
    step 5 read of its own place. Refuses (exit 9), naming the type and the regions,
    the first account, in the file's order, whose list names a region the account
    does not have or leaves out one a runtime of this configuration declares. An
    account with no ``regions``, or with no entry, is read whole. Each region left
    out is marked ``left_out`` and its zones are not read; gives ``take.json``'s
    ``restriction``."""
    listed = [account for account in accounts if account.regions is not None]
    declared = places_module.declared_regions(root, places)
    for account in listed:
        where = wheres[account.place]
        if where.places_unread is not None:
            continue  # its regions were not read: the list cannot be checked
        names = set(account.regions or ())
        has = {str(r["name"]) for r in where.regions if r["name"] != "global"}
        said = {"cloud": account.cloud}
        if names - has:
            raise Refusal(
                REFUSED_OPERATOR,
                NO_SUCH_REGION.format(names=", ".join(sorted(names - has)), **said),
            )
        if declared[account.place] - names:
            raise Refusal(
                REFUSED_OPERATOR,
                LEFT_OUT_DECLARED.format(
                    names=", ".join(sorted(declared[account.place] - names)), **said
                ),
            )
    restricted_places: dict[str, list[str]] = {}
    for account in listed:
        setting = _ACCOUNTS.format(cloud=account.cloud)
        where = wheres[account.place]
        if where.places_unread is not None:
            limits.append(
                f"{setting} could not be laid over {account.place}: its regions were not read"
            )
            continue
        names = set(account.regions or ())
        left_out = 0
        kept_zones: set[str] = set()
        for region in where.regions:
            if region["name"] == "global":
                continue
            if region["name"] in names:
                kept_zones.update(str(z) for z in region.get("zones") or [])
            else:
                region["left_out"] = True
                left_out += 1
        where.zones = [z for z in where.zones if z in kept_zones]
        restricted_places[account.place] = sorted(names)
        limits.append(
            f"the regions of {account.place} were restricted by {setting}: "
            f"{len(names)} read, {left_out} left out, neither read nor unread"
        )
    return {"places": restricted_places} if restricted_places else {}


def _sweep_place(
    run: _Run,
    place: Place,
    where: _Where,
    clouds: Clouds,
    sender: Any,
    new_probe: Callable[[], object],
    catalogues: tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]],
    args: argparse.Namespace,
    progress: Callable[[int, int], None] | None = None,
) -> tuple[list[dict[str, Any]], dict[str, tuple[bool, dict[str, dict[str, str]]]]]:
    """Step 7 for one place; gives its resources before they are assembled and, for
    AWS, the Tagging API's answers by region (whether read whole, and the marks by
    ARN); fills in the run."""
    aws_catalogue, gcp_catalogue = catalogues
    # a region the operator's restriction left out is neither read nor unread (T124)
    by_name = {str(r["name"]): r for r in where.regions if not r.get("left_out")}
    left_out = [r for r in where.regions if r.get("left_out")]
    sweeper = sweep.Sweep(
        cloud=place.cloud,
        sender=sender,
        probe=_session_back(new_probe),
        allowed=run.allowed,
        workers=args.workers,
        session_wait=args.session_wait,
        network_wait=args.network_wait,
        clock=clouds.clock,
        sleep=clouds.sleep,
        stderr=sys.stderr,
        project_number=place.number,
        project_id=place.name if place.cloud == "gcp" else None,
        left_out={n for r in left_out for n in (str(r["name"]), *(r.get("zones") or []))},
        endpoint_host=(
            (lambda service, region: sender_aws.endpoint_host(sender, service, region))
            if place.cloud == "aws"
            else None
        ),
        progress=progress,
    )
    if place.cloud == "aws":
        if where.places_unread is not None:
            sweep.places_unread(sweeper, aws_catalogue.values(), where.places_unread)
        swept = sweeper.run(sweep.aws_tasks(aws_catalogue.values(), by_name), by_name)
    else:
        found = [name for name in by_name if name != "global"]
        tasks = sweep.gcp_tasks(gcp_catalogue.values(), found, where.zones)
        if where.places_unread is not None:
            sweep.places_unread(sweeper, gcp_catalogue.values(), where.places_unread)
        beta = sum(1 for e in gcp_catalogue.values() if _PRERELEASE.match(str(e["id"])))
        if beta:
            run.limits.append(f"{beta} calls of {place.id} exist only in an API's beta")
        try:
            left = sweep.gcp_disabled_first(sweeper, tasks, where.enabled)
            swept = sweeper.run(left, by_name)
        except sweep.SessionLost:
            swept = sweeper.result
    run.calls.extend(c.to_json() for c in swept.calls)
    run.empty.extend(swept.empty_lines())
    run.unread.extend(swept.unread_lines())
    run.settings.extend(swept.settings)
    run.session_pauses.extend(swept.session_pauses)
    run.network_pauses.extend(swept.network_pauses)
    run.limits.extend(swept.limits)
    if swept.stopped and not run.stopped:
        run.stopped = swept.stopped
    resources: list[dict[str, Any]] = []
    tags: dict[str, tuple[bool, dict[str, dict[str, str]]]] = {}
    for entry, listing in swept.listings:
        if str(entry.get("id")) == sweep.TAGS_CALL:
            tags[str(listing.region)] = (True, sender.tag_marks(listing))
        elif listing.answer_kind in sender_aws.EVERY_PAGE:
            resources.extend(sender.resources(entry, listing))
    return resources, tags


def _read_operator_files(
    st: Store, would_bill: set[str]
) -> tuple[classify.Decisions, classify.Shared]:
    """``decisions.yaml`` and ``shared.yaml`` read and checked (exit 9); a file the
    operator has not written yet is empty."""
    shared = classify.read_shared(st.shared) if st.shared.is_file() else classify.empty_shared()
    if st.decisions.is_file():
        return classify.read_decisions(st.decisions, would_bill=would_bill), shared
    return classify.empty_decisions(), shared


def _would_bill(
    catalogues: tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]],
) -> set[str]:
    aws_catalogue, gcp_catalogue = catalogues
    return {
        i for i, e in {**aws_catalogue, **gcp_catalogue}.items() if e.get("send") == "would-bill"
    }


def _urgent_line(take_dir: Path | None) -> str:
    """``urgent: N`` from the take's ``urgent.json``; ``urgent: -`` when none was
    written for it."""
    found = _read_json(take_dir / "urgent.json") if take_dir is not None else None
    if not isinstance(found, dict) or not isinstance(found.get("findings"), list):
        return URGENT_NONE
    return f"urgent: {urgent.counted([f for f in found['findings'] if isinstance(f, dict)])}"


def restricted(take_dir: Path | None) -> bool:
    """Whether the take's regions were restricted (``take.json``'s ``restriction``)."""
    take = _read_json(take_dir / "take.json") if take_dir is not None else None
    return isinstance(take, dict) and bool(take.get("restriction"))


def _after_urgent(*take_dirs: Path | None) -> None:
    """``regions: restricted``, the line that follows ``urgent:`` when the regions of a
    take it speaks of were restricted (FR-012, FR-013 as amended): it names no region."""
    if any(restricted(take_dir) for take_dir in take_dirs):
        print(RESTRICTED, file=sys.stderr)


def _write_urgent(
    st: Store,
    take_dir: Path,
    view: classify.TakeView,
    decisions: classify.Decisions,
    shared: classify.Shared,
    classes: Sequence[Mapping[str, Any]],
) -> tuple[list[dict[str, Any]], Path]:
    """The urgent findings beside the classes that hold for the take (a finding counts
    by its resource's class, FR-010), written as the take's ``urgent.json``."""
    table = urgent.read_rules()
    findings = urgent.mark(urgent.find(view, decisions, shared, table), classes)
    details = st.write(
        take_dir / "urgent.json",
        json.dumps(urgent.document(view.id, findings, table), indent=2, sort_keys=True) + "\n",
    )
    return findings, details


def _say_stale(result: classify.Result) -> None:
    """``stale: …``: how many entries of the operator's files name nothing the take
    holds, and so took no effect."""
    decided, listed = len(result.stale["decisions"]), len(result.stale["shared"])
    if decided or listed:
        print(f"stale: {decided} decisions, {listed} shared entries", file=sys.stderr)


def _step_ten(
    st: Store,
    take_dir: Path,
    decisions: classify.Decisions,
    shared: classify.Shared,
    on: datetime.date,
) -> None:
    """Step 10 of ``take``, and ``classify``: the rules beside the classified
    inventory, the urgent findings, what awaits the operator, the comparison; then
    the seven lines and the lines of standard error. Makes no call."""
    view = classify.read_take(take_dir)
    mark = classify.mark_value(classify.read_config_id(st.root))
    classified = classify.read_classified(st.path)
    result = classify.apply_rules(view, decisions, shared, mark=mark, classified=classified)
    # T156: the classified inventory's own classes are the frozen ones; a decision
    # written since changes none of them, and so silences no finding by its class
    accepted = classified is not None and classified.take == view.id
    classes = classified.classes if classified is not None and accepted else result.classes
    findings, details = _write_urgent(st, take_dir, view, decisions, shared, classes)
    written = classify.write_run(st, take_dir, result, urgent=findings, on=on)
    compared: Path | None = None
    if classified is not None and classified.take != view.id and st.take(classified.take).is_dir():
        comparison = compare.compare_takes(take_dir, st.take(classified.take))
        compared = compare.write(st, comparison, against=False)
    print_seven_lines(st, take_dir)
    n = urgent.counted(findings)
    print(f"urgent: {n}", file=sys.stderr)
    _after_urgent(take_dir)
    if n:
        print(f"urgent details: {_shown(details)}", file=sys.stderr)
    if classify.awaits(result, findings, on):
        print(f"to decide: {_shown(written['to_decide'])}", file=sys.stderr)
    if compared is not None:
        print(f"comparison: {_shown(compared)}", file=sys.stderr)
    _say_stale(result)


def _take(st: Store, args: argparse.Namespace) -> int:
    """``take`` (contracts/cli.md, steps 1 to 9)."""
    clouds = CLOUDS()
    began = clouds.clock()
    environ = dict(os.environ)
    catalogues = clouds.catalogues()
    aws_catalogue, gcp_catalogue = catalogues
    # 1. the operator's files, then their outside copy (decision D7)
    decisions, shared = _read_operator_files(st, _would_bill(catalogues))
    st.copy_outside(decisions.settings.copy_to)
    allowed = {str(entry.get("call")) for entry in decisions.allow}
    mark = classify.mark_value(classify.read_config_id(st.root))
    take_id = store.new_take_id(began)
    run = _Run(
        take_id=take_id, began=began, places=places_module.read_places(st.root), allowed=allowed
    )
    # 1a. the accounts of the settings are places of this tree (exit 9), read from
    # the tree alone, before a session is asked for
    _known_accounts(decisions.settings.accounts, run.places)
    requests = _Requests()
    key: list[bytes] = [b""]

    def aws_sender(place: Place, profile: str | None, user_agent_id: str = take_id) -> Any:
        made = clouds.aws_sender(
            place,
            profile,
            catalogue=aws_catalogue,
            allowed=allowed,
            take_id=user_agent_id,
            log=requests,
            key=key[0],
            clock=clouds.clock,
            sleep=clouds.sleep,
        )
        run.aws_senders.append(made)
        return made

    def gcp_sender(place: Place) -> Any:
        return clouds.gcp_sender(
            place, take_id=take_id, log=requests, key=key[0], clock=clouds.clock, sleep=clouds.sleep
        )

    def probe(place: Place) -> Callable[[], object]:
        if place.cloud == "aws":
            profile = run.profiles[place.id][0]
            return lambda: places_module.probe_aws(lambda: aws_sender(place, profile), place)
        return lambda: places_module.probe_gcp(lambda: gcp_sender(place), place)

    # 2. a session for each place, the declared account and project (exit 7)
    for place in run.places:
        if place.cloud == "aws":
            run.profiles[place.id] = places_module.aws_profile(
                place, _profile(decisions.settings.accounts, place)
            )
        run.signed_in_as[place.id] = str(probe(place)())
    # 3. the workflow's runs (exit 3)
    ci_before = ci_guard.before(st.root, environ)
    key_file = st.path / store.KEY

    def read_key() -> bytes:
        if not key_file.is_file():
            return b""
        return key_file.read_text(encoding="utf-8").strip().encode("ascii")

    # 3a. when an account of the settings has its ``regions``, step 5 is made here,
    # before the take is started, so that a list the take cannot follow starts no
    # take (exit 9; FR-002 as amended)
    early: dict[str, _Where] | None = None
    if any(account.regions is not None for account in decisions.settings.accounts):
        key[0] = read_key()
        early = {
            p.id: _read_where(
                run,
                p,
                aws_sender(p, run.profiles[p.id][0]) if p.cloud == "aws" else gcp_sender(p),
                clouds,
            )
            for p in run.places
        }
        run.restriction = _restrict(
            st.root, decisions.settings.accounts, run.places, early, run.limits
        )
    # 4. the take's directory, and its start
    directory = st.take(take_id)
    requests.open(st, directory / "requests.jsonl")
    key[0] = read_key()
    print(f"take: {_shown(directory)}", file=sys.stderr)
    ci_after: dict[str, Any] | None = None
    reason: str | None = None
    ended: datetime.datetime | None = None
    try:
        senders = {
            p.id: (aws_sender(p, run.profiles[p.id][0]) if p.cloud == "aws" else gcp_sender(p))
            for p in run.places
        }
        # 5. the regions and their status, and the project's enabled services
        wheres = early or {p.id: _read_where(run, p, senders[p.id], clouds) for p in run.places}
        # 6. the records, the declarations and the state files the decisions allow
        aws_place = next((p for p in run.places if p.cloud == "aws"), None)

        def state_sender(profile: str | None, _region: str) -> Any:
            if aws_place is None:
                raise RuntimeError("no AWS place reads state files")
            return aws_sender(aws_place, profile)

        run.records = records.read_records(
            st.root,
            run.places,
            new_sender=state_sender,
            allowed=catalogue.STATE_FILES in allowed,
            profile_setting=_profile(decisions.settings.accounts, aws_place),
        )
        run.declarations = records.read_declarations(st.root, run.places, run.records)
        run.declarations["names"] = records.read_names(st.root)
        # 7. every listing call of the catalogue in every region that is on
        listed: list[dict[str, Any]] = []
        tags: dict[str, tuple[bool, dict[str, dict[str, str]]]] = {}
        shown = _Progress(len(run.places), began, clouds.clock, sys.stderr)
        for n, place in enumerate(run.places):
            got, answers = _sweep_place(
                run,
                place,
                wheres[place.id],
                clouds,
                senders[place.id],
                probe(place),
                catalogues,
                args,
                shown.of_place(n),
            )
            listed.extend(got)
            tags.update(answers)
            if run.stopped:
                break
        resources = sweep.assemble(listed + list(run.records.resources), tags)
        answered = {
            str(c["call"]) for c in run.calls if c["outcome"] in ("answered", "answered-empty")
        }
        resources, record_only, recorded_not_found = records.link(
            resources, run.records, answered, mark=mark
        )
        run.resources = resources + record_only
        run.unread.extend(
            {
                "resource": u["resource"],
                "reason": u["reason"],
                "cloud_said": u.get("cloud_said"),
                "ref": None,
            }
            for u in run.records.unread
        )
        run.unread.extend(
            {"resource": r["key"], "reason": "record-only", "cloud_said": None, "ref": None}
            for r in record_only
        )
        run.unread.extend(
            {
                "resource": f["value"],
                "reason": "recorded-not-found",
                "cloud_said": f"{f['listed_by']} answered without it",
                "ref": None,
            }
            for f in recorded_not_found
        )
        run.findings = {
            "recorded_not_found": recorded_not_found,
            "record_only": [r["key"] for r in record_only],
            "stale": [],
        }

        # 8. the state files' entity tags again, and the workflow's runs again
        def wait() -> None:
            """An expired session met in the re-check is waited for as the sweep
            waits (T093); the wait running out ends the take ``session lost``."""
            if aws_place is None:
                raise sweep.SessionLost
            pause, back = sweep.wait_for_session(
                "aws",
                _session_back(probe(aws_place)),
                minutes=args.session_wait,
                sleep=clouds.sleep,
                stderr=sys.stderr,
                clock=clouds.clock,
            )
            run.session_pauses.append(pause)
            if not back:
                raise sweep.SessionLost

        if not run.stopped:
            try:
                if records.recheck(
                    run.records,
                    state_sender,
                    profile_setting=_profile(decisions.settings.accounts, aws_place),
                    wait=wait,
                    limits=run.limits,
                ):
                    reason = RECORDS_MOVED
            except sweep.SessionLost:
                run.stopped = sweep.SESSION_LOST
        ci_after, ci_reason = ci_guard.after(st.root, environ, _iso(began))
        reason = run.stopped or ci_reason or reason
        ended = clouds.clock()
    except KeyboardInterrupt:
        reason, ended = INTERRUPTED, None
    # 9. its end and its state
    return _write_take(
        st, run, directory, reason, ended, ci_before, ci_after, environ, clouds, decisions, shared
    )


def _write_take(
    st: Store,
    run: _Run,
    directory: Path,
    reason: str | None,
    ended: datetime.datetime | None,
    ci_before: dict[str, Any],
    ci_after: dict[str, Any] | None,
    environ: Mapping[str, str],
    clouds: Clouds,
    decisions: classify.Decisions,
    shared: classify.Shared,
) -> int:
    finished = clouds.clock()
    took = _took((finished - run.began).total_seconds())
    files: dict[str, str] = {
        "calls.jsonl": _jsonl(run.calls),
        "empty-answers.jsonl": _jsonl(run.empty),
        "unread.jsonl": _jsonl(run.unread),
        "resources.jsonl": _jsonl(run.resources),
        "settings.jsonl": _jsonl(run.settings),
    }
    if run.records is not None:
        files["records.json"] = json.dumps(run.records.to_json(), indent=2, sort_keys=True) + "\n"
        files["declarations.json"] = json.dumps(run.declarations, indent=2, sort_keys=True) + "\n"
    for name, text in files.items():
        st.write(directory / name, text)
    if run.findings:
        st.write(
            directory / "findings.json", json.dumps(run.findings, indent=2, sort_keys=True) + "\n"
        )
    take = {
        "id": run.take_id,
        "started": _iso(run.began),
        "ended": _iso(ended) if ended is not None else None,
        "state": "settled" if reason is None and ended is not None else "unsettled",
        "unsettled_because": reason,
        "commit": _commit(st.root, environ),
        "versions": _versions(),
        "ci_before": ci_before,
        "ci_after": ci_after,
        "places": [
            {
                **p.to_json(),
                "signed_in_as": run.signed_in_as.get(p.id),
                "profile": run.profiles.get(p.id, (None, None))[0],
                "profile_from": run.profiles.get(p.id, (None, None))[1],
            }
            for p in run.places
        ],
        "allowed": sorted(run.allowed),
        "regions": run.regions,
        # the places the settings' accounts restricted, each with the regions it
        # was read in; null when every region was read (FR-002 as amended)
        "restriction": run.restriction or None,
        "session_pauses": run.session_pauses,
        "network_pauses": run.network_pauses,
        "access_keys_used": sorted(
            {str(k) for s in run.aws_senders for k in getattr(s, "access_keys", ())}
        ),
        "limits": run.limits,
        "took": took,
    }
    st.write(directory / "take.json", json.dumps(take, indent=2, sort_keys=True) + "\n")
    if take["state"] == "settled":
        # 10. the rules, the urgent findings, what awaits the operator
        _step_ten(st, directory, decisions, shared, finished.date())
        print(TAKE_SETTLED, file=sys.stderr)
        print(f"took: {took}", file=sys.stderr)
        return DONE
    print(TAKE_UNSETTLED.format(reason=reason or INTERRUPTED), file=sys.stderr)
    print(f"took: {took}", file=sys.stderr)
    return UNSETTLED


# ------------------------------------------------------------------- compare


def _compare(st: Store, args: argparse.Namespace) -> int:
    """``compare [--take] [--against]``: beside the classified inventory, or beside
    another take; exits 0 whatever the number."""
    take_dir = st.take(args.take) if args.take else latest_take(st.path)
    if take_dir is not None and not take_dir.is_dir():
        return WRONG_COMMAND_LINE
    older: Path | None = None
    if args.against:
        older = st.take(args.against)
        if not older.is_dir():
            return WRONG_COMMAND_LINE
    else:
        pointer = st.classified / store.CURRENT
        current = pointer.read_text(encoding="utf-8").strip() if pointer.is_file() else ""
        if TAKE_ID.match(current) and st.take(current).is_dir():
            older = st.take(current)
    if take_dir is None or older is None:
        print_seven_lines(st, take_dir)
        print(_urgent_line(take_dir), file=sys.stderr)
        _after_urgent(take_dir)
        return DONE
    comparison = compare.compare_takes(take_dir, older)
    path = compare.write(st, comparison, against=bool(args.against))
    print_seven_lines(st, take_dir, int(comparison["differences"]))
    print(_urgent_line(take_dir), file=sys.stderr)
    _after_urgent(take_dir)
    print(f"comparison: {_shown(path)}", file=sys.stderr)
    return DONE


# ------------------------------------------------------------------- classify


def _classify(st: Store, args: argparse.Namespace) -> int:
    """``classify [--take]`` (contracts/cli.md): the rules and the operator's two
    files applied again to a settled take, the latest unless one is named. Makes no
    call. A take named that does not exist is a wrong command line (exit 2); with no
    take at all there is nothing to classify, and the seven lines are dashes."""
    take_dir = st.take(args.take) if args.take else latest_take(st.path)
    if take_dir is not None and not take_dir.is_dir():
        return WRONG_COMMAND_LINE
    decisions, shared = _read_operator_files(st, _would_bill(CLOUDS().catalogues()))
    st.copy_outside(decisions.settings.copy_to)
    if take_dir is None:
        print_seven_lines(st)
        print(URGENT_NONE, file=sys.stderr)
        return DONE
    if not is_settled(take_dir):
        refuse(REFUSED_ACCEPTANCE, UNSETTLED_TAKE)
    _step_ten(st, take_dir, decisions, shared, _utc_now().date())
    return DONE


# ------------------------------------------------------------------- accept


NOT_LATEST = "that is not the latest take"


def _accept(st: Store, args: argparse.Namespace) -> int:
    """``accept TAKE-ID`` (contracts/cli.md; FR-015): the rules and the operator's
    files applied once more, beside the classified inventory, and the result frozen
    as the new classified inventory with the two files as they stand. The take that
    already is the classified inventory is accepted again by writing nothing."""
    take_dir = st.take(args.take_id)
    if not take_dir.is_dir():
        return WRONG_COMMAND_LINE
    decisions, shared = _read_operator_files(st, _would_bill(CLOUDS().catalogues()))
    copy_to = decisions.settings.copy_to
    st.copy_outside(copy_to)
    if not is_settled(take_dir):
        refuse(REFUSED_ACCEPTANCE, UNSETTLED_TAKE)
    if latest_take(st.path) != take_dir:
        refuse(REFUSED_ACCEPTANCE, NOT_LATEST)
    result: classify.Result | None = None
    if compare.current(st.path) != take_dir.name:
        view = classify.read_take(take_dir)
        mark = classify.mark_value(classify.read_config_id(st.root))
        result = classify.apply_rules(
            view, decisions, shared, mark=mark, classified=classify.read_classified(st.path)
        )
        rows = [
            *({k: v for k, v in row.items() if k != "follows"} for row in result.classes),
            *result.unread,
        ]
        counts = [*_six(take_dir, rows), "0"]
        compare.accept(st, take_dir, rows, accepted_on=_utc_now(), counts=counts)
        _write_urgent(st, take_dir, view, decisions, shared, result.classes)  # T145
        if copy_to is not None:
            st.copy_outside(copy_to)  # decision D7: the pointer moved
    print_seven_lines(st, take_dir)
    print(_urgent_line(take_dir), file=sys.stderr)
    _after_urgent(take_dir)
    if result is not None:
        _say_stale(result)  # T153
    return DONE


# ------------------------------------------------------------- check, the list


CHECK_PASSED = "check: passed"
CHECK_FAILED_LINE = "check: failed: {reasons}"
TAKEN_OFF = "the latest take takes something off the list and is not accepted"


def _judge(st: Store) -> tuple[Path | None, list[str], str, list[str]]:
    """What ``check`` judges: the latest take, the seven values, the urgent line,
    and the reasons it fails, in the contract's order. Reads alone."""
    take_dir = latest_take(st.path)
    settled = take_dir is not None and is_settled(take_dir)
    reasons: list[str] = []
    if take_dir is None:
        reasons.append("no take")
    elif not settled:
        reasons.append("the latest take is unsettled")
    classified = compare.current(st.path) is not None
    if not classified:
        reasons.append("no classified inventory")
    values = seven_counts(st.path, take_dir)
    line = _urgent_line(take_dir if settled else None)
    if take_dir is not None and settled:
        for name, value in (("unread", values[4]), ("unclassified", values[5])):
            if value != "0":
                reasons.append(name)
        if classified and values[6] != "0":
            reasons.append("differences")
        if line != "urgent: 0":
            reasons.append("urgent")
        if teardown.taken_off(st.path, _classification(st.path, take_dir)):
            # what moves a class moves without the resource changing (T161)
            reasons.append(TAKEN_OFF)
    return take_dir, values, line, reasons


def _failed(reasons: list[str]) -> str:
    return CHECK_FAILED_LINE.format(reasons=", ".join(reasons))


def _check(st: Store, _args: argparse.Namespace) -> int:
    """``check`` (contracts/cli.md; FR-013, Principle II): makes no call and writes
    nothing."""
    take_dir, values, line, reasons = _judge(st)
    _print_values(values)
    print(line, file=sys.stderr)
    _after_urgent(take_dir)
    print(_failed(reasons) if reasons else CHECK_PASSED, file=sys.stderr)
    return CHECK_FAILED if reasons else DONE


def _teardown_list(st: Store, _args: argparse.Namespace) -> int:
    """``teardown-list`` (contracts/cli.md; FR-009): specification 001's list from
    the classified inventory alone, refused (exit 1, with the check's reasons)
    unless ``check`` would pass."""
    take_dir, values, line, reasons = _judge(st)
    accepted = compare.current(st.path)
    drawn_from = st.take(accepted) if accepted else None
    _print_values(values)
    print(line, file=sys.stderr)
    _after_urgent(take_dir, drawn_from)  # the counts' take, and the list's (T145)
    found = teardown.from_store(st.path)
    if reasons or found is None:
        print(_failed(reasons or ["no classified inventory"]), file=sys.stderr)
        return CHECK_FAILED
    take_id, listed = found
    path = st.write(
        st.teardown / f"teardown-{take_id}.json",
        json.dumps(
            {"take": take_id, "restricted": restricted(drawn_from), "resources": listed},
            indent=2,
            sort_keys=True,
        )
        + "\n",
    )
    print(f"teardown: {_shown(path)}", file=sys.stderr)
    return DONE


# ------------------------------------------------------------------- proof


def _proof(st: Store, args: argparse.Namespace) -> int:
    """``proof [--take] [--wait]`` (research R13, decision D10)."""
    clouds = CLOUDS()
    take_dir = st.take(args.take) if args.take else latest_take(st.path)
    if take_dir is None or not (take_dir / "take.json").is_file():
        return WRONG_COMMAND_LINE
    take = json.loads((take_dir / "take.json").read_text(encoding="utf-8"))
    aws_catalogue, _ = clouds.catalogues()
    found = places_module.read_places(st.root)
    profiles = {
        str(p.get("id")): p.get("profile") for p in take.get("places") or [] if isinstance(p, dict)
    }
    aws_place = next((p for p in found if p.cloud == "aws"), None)

    def new_sender(log: Callable[[dict[str, Any]], None]) -> Any:
        if aws_place is None:
            raise RuntimeError("no AWS place")
        return clouds.aws_sender(
            aws_place,
            profiles.get(aws_place.id),
            catalogue=aws_catalogue,
            allowed=(),
            take_id=f"proof-{take_dir.name}",
            log=log,
            key=b"",
            clock=clouds.clock,
            sleep=clouds.sleep,
        )

    return proof.prove(
        st,
        take_dir.name,
        places=found,
        catalogue=aws_catalogue,
        allowed=set(take.get("allowed") or []),
        new_sender=new_sender,
        clock=clouds.clock,
        sleep=clouds.sleep,
        wait=args.wait,
    )


# Each subcommand that touches the store, given the proven store and its arguments.
STORE_HANDLERS: dict[str, Callable[[Store, argparse.Namespace], int]] = {
    "take": _take,
    "classify": _classify,
    "compare": _compare,
    "accept": _accept,
    "check": _check,
    "proof": _proof,
    "teardown-list": _teardown_list,
}


def _catalogue(args: argparse.Namespace) -> int:
    """``catalogue build`` and ``catalogue verify [--offline]`` (contracts/cli.md).

    ``build`` writes the committed files and prints nothing. ``verify`` prints
    ``catalogue: matches`` (exit 0), or ``catalogue: differs: <committed file>`` for
    each file that differs (exit 1; reading G). Neither touches an account or the
    store; the sources are asked of ``catalogue.pinned_sources`` when it runs.
    """
    sources = catalogue.pinned_sources()
    if args.action == "build":
        catalogue.build(sources)
        return DONE
    differ = catalogue.verify(sources, offline=args.offline)
    if not differ:
        print("catalogue: matches", file=sys.stderr)
        return DONE
    for name in differ:
        print(f"catalogue: differs: {name}", file=sys.stderr)
    return CHECK_FAILED


def _run(args: argparse.Namespace) -> int:
    environ = dict(os.environ)
    if store.in_ci(environ):
        refuse(REFUSED_STORE, store.IN_CI)
    if args.subcommand == "catalogue":
        return _catalogue(args)  # reading G: neither the store nor an account
    proven = store.open_store(Path.cwd(), environ)
    return STORE_HANDLERS[args.subcommand](proven, args)


def main(argv: Sequence[str] | None = None) -> int:
    """Run one command line; give its exit code (a refusal raises ``SystemExit``)."""
    args = parse(sys.argv[1:] if argv is None else argv)
    if args is None:
        return WRONG_COMMAND_LINE
    try:
        return _run(args)
    except SystemExit:
        raise
    except Refusal as refusal:
        refuse(refusal.code, refusal.sentence)
    except Exception as fault:
        # A fault: only its type and where it happened are printed, never its
        # message, so that no part of a resource reaches either stream
        # (contracts/cli.md, FR-012; T103).
        for line in fault_lines(fault):
            print(line, file=sys.stderr)
        return FAULT


def fault_lines(fault: BaseException) -> list[str]:
    """``fault: <type> (caused by <type>); exit 70``, then one line for each of the
    script's own frames, deepest first: ``  <file>:<line> in <function>``. Type
    names and the script's own code only; no message, argument or value (T103)."""
    name = type(fault).__name__
    cause = fault.__cause__ or fault.__context__
    if cause is not None:
        name += f" (caused by {type(cause).__name__})"
    lines = [FAULT_LINE.format(name=name)]
    for frame in reversed(traceback.extract_tb(fault.__traceback__)):
        path = Path(frame.filename).resolve()
        if path.is_relative_to(_OWN):
            lines.append(f"  {path.name}:{frame.lineno} in {frame.name}")
    return lines
