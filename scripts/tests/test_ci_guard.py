"""The CI guard (specification 002, task T030).

Research R8; FR-017. T008's fake ``gh``, named by ``INVENTORY_GH``, stands for
GitHub.

What these cases ask of ``account_inventory.ci_guard`` (T041):

- ``ci_guard.repository(root)``: ``sections.github.repository`` of
  ``bootstrap.yaml``.
- ``ci_guard.before(root, environ)``: the reading at the start, a mapping with the
  runs GitHub answered; raises ``store.Refusal(3, ...)`` when a run is in progress
  or GitHub cannot be asked.
- ``ci_guard.after(root, environ, started)``: ``(reading, unsettled_because)`` at
  the end; ``unsettled_because`` is None, ``a workflow run started`` or
  ``the workflow could not be read``.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from account_inventory import ci_guard, store
from tests.conftest import REPOSITORY, TREE, FakeGh, workflow_runs

STARTED = "2026-12-12T00:00:00Z"


def _env(gh: FakeGh) -> dict[str, str]:
    return {"INVENTORY_GH": str(gh.path), "PATH": "/usr/bin:/bin"}


def test_the_repository_is_read_from_bootstrap() -> None:
    assert ci_guard.repository(TREE) == REPOSITORY


def test_the_call_is_one_get_written_out_with_no_pager_and_no_prompt(
    make_fake_gh: Callable[..., FakeGh],
) -> None:
    gh = make_fake_gh(workflow_runs({"status": "completed"}))
    reading = ci_guard.before(TREE, _env(gh))
    (call,) = gh.calls()
    assert call.argv[:4] == ["api", "--method", "GET", f"repos/{REPOSITORY}/actions/runs"]
    assert "per_page=100" in call.argv
    assert call.env["GH_PAGER"] == "cat"
    assert call.env["GH_PROMPT_DISABLED"] == "1"
    assert reading["runs"][0]["status"] == "completed"


@pytest.mark.parametrize("status", ["queued", "in_progress", "requested", "waiting", "pending"])
def test_a_run_in_progress_stops_the_take_before_it_starts(
    make_fake_gh: Callable[..., FakeGh], status: str
) -> None:
    gh = make_fake_gh(workflow_runs({"status": "completed"}, {"status": status}))
    with pytest.raises(store.Refusal) as refused:
        ci_guard.before(TREE, _env(gh))
    assert (refused.value.code, refused.value.sentence) == (
        3,
        "a run of this repository's workflow is in progress",
    )


def test_github_that_cannot_be_asked_at_the_start_refuses(
    make_fake_gh: Callable[..., FakeGh],
) -> None:
    gh = make_fake_gh()
    gh.fail(1)
    with pytest.raises(store.Refusal) as refused:
        ci_guard.before(TREE, _env(gh))
    assert (refused.value.code, refused.value.sentence) == (
        3,
        "the workflow's runs could not be read",
    )


def test_no_gh_at_all_refuses(tmp_path: Path) -> None:
    env = {"INVENTORY_GH": str(tmp_path / "no-such-gh"), "PATH": str(tmp_path)}
    with pytest.raises(store.Refusal) as refused:
        ci_guard.before(TREE, env)
    assert refused.value.code == 3


@pytest.mark.parametrize("field", ["created_at", "run_started_at"])
def test_a_run_at_or_after_the_start_marks_the_take_unsettled(
    make_fake_gh: Callable[..., FakeGh], field: str
) -> None:
    gh = make_fake_gh(workflow_runs({"status": "completed", field: STARTED}))
    reading, because = ci_guard.after(TREE, _env(gh), STARTED)
    assert because == "a workflow run started"
    assert reading["runs"]


def test_runs_before_the_start_leave_the_take_settled(make_fake_gh: Callable[..., FakeGh]) -> None:
    gh = make_fake_gh(workflow_runs({"status": "completed"}))
    _, because = ci_guard.after(TREE, _env(gh), STARTED)
    assert because is None


def test_github_that_cannot_be_asked_at_the_end_unsettles(
    make_fake_gh: Callable[..., FakeGh],
) -> None:
    gh = make_fake_gh()
    gh.fail(1)
    reading, because = ci_guard.after(TREE, _env(gh), STARTED)
    assert because == "the workflow could not be read"
    assert reading["read"] is False


def test_the_guard_sends_nothing_but_that_get(make_fake_gh: Callable[..., FakeGh]) -> None:
    gh = make_fake_gh(workflow_runs())
    ci_guard.before(TREE, _env(gh))
    ci_guard.after(TREE, _env(gh), STARTED)
    for call in gh.calls():
        assert call.argv[:3] == ["api", "--method", "GET"]
        assert not {"-X", "--input", "POST", "PATCH", "PUT", "DELETE"} & set(call.argv)
