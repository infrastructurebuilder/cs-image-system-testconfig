"""The CI guard (specification 002, T041).

Research R8; FR-017. Before the sweep and after it the script asks GitHub for this
repository's workflow runs through ``gh``: ``gh api --method GET
repos/<owner>/<repo>/actions/runs -f per_page=100``, with ``GH_PAGER=cat`` and
prompts off. ``--method GET`` is always written out, because ``gh api`` turns a call
with fields into a POST. It only reads: one GET, to GitHub, about a public
repository. ``gh`` is found on ``PATH``; ``INVENTORY_GH`` names another.
"""

from __future__ import annotations

import datetime
import json
import os
import shutil
import subprocess
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import yaml

from account_inventory.store import Refusal

IN_PROGRESS = frozenset({"queued", "in_progress", "requested", "waiting", "pending"})
RUNNING = "a run of this repository's workflow is in progress"
UNREADABLE_AT_START = "the workflow's runs could not be read"
RUN_STARTED = "a workflow run started"
UNREADABLE_AT_END = "the workflow could not be read"
_KEPT = ("id", "name", "head_branch", "status", "conclusion", "created_at", "run_started_at")
_TIMEOUT = 60


def repository(root: Path) -> str:
    with (root / "bootstrap.yaml").open(encoding="utf-8") as handle:
        bootstrap = yaml.safe_load(handle) or {}
    name = ((bootstrap.get("sections") or {}).get("github") or {}).get("repository")
    if not isinstance(name, str) or name.count("/") != 1:
        raise Refusal(3, UNREADABLE_AT_START)
    return name


def _gh(environ: Mapping[str, str]) -> str | None:
    named = environ.get("INVENTORY_GH")
    if named:
        return named
    return shutil.which("gh", path=environ.get("PATH"))


def _ask(root: Path, environ: Mapping[str, str]) -> dict[str, Any] | None:
    """GitHub's answer, kept to the runs' identifying fields; None when it cannot be
    asked."""
    try:
        name = repository(root)
    except (OSError, Refusal, yaml.YAMLError):
        return None
    gh = _gh(environ)
    if not gh:
        return None
    env = dict(environ)
    env["GH_PAGER"] = "cat"
    env["GH_PROMPT_DISABLED"] = "1"
    argv = [gh, "api", "--method", "GET", f"repos/{name}/actions/runs", "-f", "per_page=100"]
    try:
        done = subprocess.run(
            argv, env=env, capture_output=True, text=True, timeout=_TIMEOUT, check=False
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if done.returncode != 0:
        return None
    try:
        answer = json.loads(done.stdout)
    except json.JSONDecodeError:
        return None
    runs = answer.get("workflow_runs") if isinstance(answer, Mapping) else None
    if not isinstance(runs, list):
        return None
    kept = [{k: run.get(k) for k in _KEPT} for run in runs if isinstance(run, Mapping)]
    return {"read": True, "repository": name, "runs": kept}


def before(root: Path, environ: Mapping[str, str] | None = None) -> dict[str, Any]:
    """The reading at the start; refuses (exit 3) a run in progress or no answer."""
    reading = _ask(root, os.environ if environ is None else environ)
    if reading is None:
        raise Refusal(3, UNREADABLE_AT_START)
    if any(run.get("status") in IN_PROGRESS for run in reading["runs"]):
        raise Refusal(3, RUNNING)
    return reading


def _time(value: Any) -> datetime.datetime | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        return datetime.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def after(
    root: Path, environ: Mapping[str, str] | None, started: str
) -> tuple[dict[str, Any], str | None]:
    """The reading at the end, and why the take is unsettled, if it is."""
    reading = _ask(root, os.environ if environ is None else environ)
    if reading is None:
        return {"read": False, "runs": []}, UNREADABLE_AT_END
    start = _time(started)
    if start is None:
        return reading, UNREADABLE_AT_END
    for run in reading["runs"]:
        for name in ("created_at", "run_started_at"):
            when = _time(run.get(name))
            if when is not None and when >= start:
                return reading, RUN_STARTED
    return reading, None
