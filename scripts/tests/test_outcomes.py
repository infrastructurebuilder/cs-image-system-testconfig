"""The closed table of answers (specification 002, task T025).

contracts/catalogue.md "`outcomes.yaml`: the closed table" is its one source;
research R5 gives the reasoning; FR-002, FR-004, FR-018; finding A1 of the analysis.
Every case is fed a canned answer from ``fixtures/answers/closed-table.json``.

What these cases ask of ``account_inventory.outcomes`` (T039):

- ``outcomes.load_table(path=None)`` reads ``data/outcomes.yaml`` (or ``path``) and
  gives a ``Table``. ``Table.lines`` is every line, each a mapping with ``group``,
  ``cloud``, ``when``, ``source`` and, in the groups ``empty`` and ``unread``,
  ``reason``.
- ``Table.judge(cloud, answer, *, project_number=None, project_id=None,
  refused_before=False)`` gives a ``Verdict``: ``kind`` (``final``, ``held``,
  ``held-while-probed`` or ``retry``), and for a final one ``outcome``, ``reason``
  and ``cloud_said``. A Google answer names this project by its number or by its id
  (T113): the consumer is this project when it is either.
  ``refused_before`` says the same call was refused the same way once already while
  the session probe answers (research R5).
- An answer is a mapping by its ``type``: ``error`` (AWS: ``code``,
  ``http_status``), ``http`` (Google: ``status``, ``body``), ``exception``
  (``name``), ``timeout`` (``exception``), ``not-sent`` (``send``),
  ``region-status`` (``list_regions``, ``describe_regions``),
  ``endpoint-unresolved`` (``control_resolves``), ``location-not-listed``,
  ``record`` (``kind_listed``, ``found``), and ``situation`` (``situation``), the
  form the senders and the sweep use for what they observe themselves.
- ``outcomes.situation(name)`` gives the answer of ``type`` ``situation``.
- ``outcomes.CallOutcome`` is the data model's "Listing-call outcome": it refuses an
  outcome that is not one of the four final ones, and a missing reason on any
  outcome but ``answered``.
"""

from __future__ import annotations

from typing import Any

import pytest

from account_inventory import outcomes
from tests.conftest import PROJECT_ID, PROJECT_NUMBER, closed_table_answers

TABLE = closed_table_answers()

# The rows whose canned answer is a whole list (or a generated one): the senders'
# own cases (T027, T028, T031) follow those lists. Here each is fed as the
# situation the sender reports when it has followed one.
SITUATION_OF = {
    "throttled": "throttled-after-retries",
    "truncated": "truncated",
    "oversized": "oversized",
    "unreachable-location": "unreachable-location",
    "state-file-unread": "state-file-unread",
}


def _answer_of(row: dict[str, Any]) -> dict[str, Any]:
    answer = row["answer"]
    if answer["type"] in ("list", "generated-list"):
        return outcomes.situation(SITUATION_OF[row["reason"]])
    return answer


def _label(row: dict[str, Any]) -> str:
    answer = row["answer"]
    what = answer.get("code") or answer.get("name") or answer.get("status") or answer["type"]
    return f"{row['cloud']}-{row['reason']}-{what}"


@pytest.fixture(scope="module")
def table() -> outcomes.Table:
    return outcomes.load_table()


@pytest.mark.parametrize("row", TABLE["rows"], ids=[_label(r) for r in TABLE["rows"]])
def test_each_row_of_the_table_gives_its_outcome_and_reason(
    table: outcomes.Table, row: dict[str, Any]
) -> None:
    refused_before = row["reason"] == "credentials-refused-here"
    verdict = table.judge(
        row["cloud"],
        _answer_of(row),
        project_number=PROJECT_NUMBER,
        refused_before=refused_before,
    )
    assert verdict.kind == "final"
    assert verdict.outcome == row["outcome"]
    # "written in the store exactly" as the table has it
    assert verdict.reason == row["reason"]
    if "cloud_said" in row["answer"]:
        assert verdict.cloud_said == row["answer"]["cloud_said"]


@pytest.mark.parametrize(
    "row", TABLE["not_in_the_table"], ids=[r["cloud"] for r in TABLE["not_in_the_table"]]
)
def test_an_answer_the_table_does_not_hold_is_unread_unknown(
    table: outcomes.Table, row: dict[str, Any]
) -> None:
    verdict = table.judge(row["cloud"], row["answer"], project_number=PROJECT_NUMBER)
    assert (verdict.kind, verdict.outcome, verdict.reason) == (
        "final",
        "unread",
        "unknown-answer",
    )


def _service_disabled(consumer: str) -> dict[str, Any]:
    return {
        "type": "http",
        "status": 403,
        "body": {
            "error": {
                "code": 403,
                "message": "synthetic message",
                "status": "PERMISSION_DENIED",
                "details": [
                    {
                        "@type": "type.googleapis.com/google.rpc.ErrorInfo",
                        "reason": "SERVICE_DISABLED",
                        "domain": "googleapis.com",
                        "metadata": {"consumer": consumer},
                    }
                ],
            }
        },
    }


def test_service_disabled_is_read_by_the_consumer_it_names(table: outcomes.Table) -> None:
    here = table.judge(
        "gcp", _service_disabled(f"projects/{PROJECT_NUMBER}"), project_number=PROJECT_NUMBER
    )
    assert (here.outcome, here.reason) == ("answered-empty", "service-not-enabled")
    other = table.judge(
        "gcp", _service_disabled("projects/222222222222"), project_number=PROJECT_NUMBER
    )
    assert (other.outcome, other.reason) == ("unread", "quota-project")


def test_service_disabled_naming_this_project_by_its_id_is_this_project(
    table: outcomes.Table,
) -> None:
    """T113: a request counted against the project by its id (the sender's
    ``x-goog-user-project``) is answered with the id as the consumer, not the number.
    The walk's first take that read Google Cloud filed every such answer
    ``quota-project``, unread."""
    by_id = _service_disabled(f"projects/{PROJECT_ID}")
    here = table.judge("gcp", by_id, project_number=PROJECT_NUMBER, project_id=PROJECT_ID)
    assert (here.outcome, here.reason) == ("answered-empty", "service-not-enabled")
    # the number still is this project when the id is known too
    by_number = _service_disabled(f"projects/{PROJECT_NUMBER}")
    same = table.judge("gcp", by_number, project_number=PROJECT_NUMBER, project_id=PROJECT_ID)
    assert (same.outcome, same.reason) == ("answered-empty", "service-not-enabled")
    # another project's id is another consumer
    other = table.judge(
        "gcp",
        _service_disabled("projects/another-project"),
        project_number=PROJECT_NUMBER,
        project_id=PROJECT_ID,
    )
    assert (other.outcome, other.reason) == ("unread", "quota-project")
    # and an id is not this project to a judge that was not told the id
    untold = table.judge("gcp", by_id, project_number=PROJECT_NUMBER)
    assert (untold.outcome, untold.reason) == ("unread", "quota-project")


@pytest.mark.parametrize(
    ("named", "reason"),
    [
        (PROJECT_ID, "service-not-enabled"),
        (PROJECT_NUMBER, "service-not-enabled"),
        ("another-project", "quota-project"),
        ("222222222222", "quota-project"),
    ],
)
def test_the_documented_sentence_names_the_project_by_id_or_number(
    table: outcomes.Table, named: str, reason: str
) -> None:
    """With no ``metadata.consumer`` the project is read from the documented sentence
    "in project N", where N is a number or an id (T113)."""
    answer = _service_disabled("unused")
    error = answer["body"]["error"]
    del error["details"][0]["metadata"]
    error["message"] = f"Example API has not been used in project {named} before or it is disabled."
    verdict = table.judge("gcp", answer, project_number=PROJECT_NUMBER, project_id=PROJECT_ID)
    assert verdict.reason == reason


def test_a_google_404_is_unknown_and_the_cloud_said_http_404(table: outcomes.Table) -> None:
    answer = {
        "type": "http",
        "status": 404,
        "body": {"error": {"code": 404, "status": "NOT_FOUND"}},
    }
    verdict = table.judge("gcp", answer, project_number=PROJECT_NUMBER)
    assert (verdict.outcome, verdict.reason, verdict.cloud_said) == (
        "unread",
        "unknown-answer",
        "HTTP 404",
    )
    # A 404 has no line of its own (A1).
    assert not any(line["when"].get("http_status") == 404 for line in table.lines)


@pytest.mark.parametrize(
    "row", TABLE["held"], ids=[_label({**r, "reason": "held"}) for r in TABLE["held"]]
)
def test_each_held_answer_is_held_and_never_unread(
    table: outcomes.Table, row: dict[str, Any]
) -> None:
    verdict = table.judge(row["cloud"], row["answer"], project_number=PROJECT_NUMBER)
    assert verdict.kind == "held"
    assert verdict.outcome is None
    assert verdict.reason is None


@pytest.mark.parametrize(
    "row",
    TABLE["held_while_probed"],
    ids=[_label({**r, "reason": "probed"}) for r in TABLE["held_while_probed"]],
)
def test_a_refusal_of_the_credentials_is_held_while_the_probe_is_asked(
    table: outcomes.Table, row: dict[str, Any]
) -> None:
    first = table.judge(row["cloud"], row["answer"], project_number=PROJECT_NUMBER)
    assert first.kind == "held-while-probed"
    second = table.judge(
        row["cloud"], row["answer"], project_number=PROJECT_NUMBER, refused_before=True
    )
    assert (second.kind, second.outcome, second.reason) == (
        "final",
        "unread",
        "credentials-refused-here",
    )


@pytest.mark.parametrize(
    "row", TABLE["retried"], ids=[_label({**r, "reason": "retried"}) for r in TABLE["retried"]]
)
def test_each_retried_answer_is_retried(table: outcomes.Table, row: dict[str, Any]) -> None:
    verdict = table.judge(row["cloud"], row["answer"], project_number=PROJECT_NUMBER)
    assert verdict.kind == "retry"


def test_every_line_names_where_its_meaning_comes_from(table: outcomes.Table) -> None:
    assert table.lines
    for line in table.lines:
        assert isinstance(line["source"], str)
        assert line["source"].strip()


def test_the_table_holds_the_rows_of_its_source_and_nothing_else(table: outcomes.Table) -> None:
    rows = {(r["cloud"], r["reason"]) for r in TABLE["rows"]}
    pairs = {(line["cloud"], line["reason"]) for line in table.lines if "reason" in line}
    # unknown-answer is the fall-through, with no line: Google's 404 is one (A1).
    fall_through = {("gcp", "unknown-answer"), ("aws", "unknown-answer")}
    assert rows - fall_through <= pairs
    # The source names a reason once for both clouds where it names no cloud; the
    # table holds the same reasons, no more.
    assert {reason for _, reason in pairs} == {reason for _, reason in rows - fall_through}
    # The AWS rows of service-not-enabled start empty (T035), and Google has no
    # operation-not-offered or not-subscribed.
    assert ("aws", "service-not-enabled") not in pairs
    assert ("gcp", "operation-not-offered") not in pairs
    assert ("gcp", "not-subscribed") not in pairs


def test_a_call_outcome_has_one_of_the_four_and_a_reason_unless_answered() -> None:
    fine = outcomes.CallOutcome(
        call="aws:ec2:DescribeVolumes", region="us-east-1", outcome="answered"
    )
    assert fine.to_json()["reason"] is None
    with pytest.raises(ValueError):
        outcomes.CallOutcome(call="aws:ec2:DescribeVolumes", region="us-east-1", outcome="unread")
    with pytest.raises(ValueError):
        outcomes.CallOutcome(
            call="aws:ec2:DescribeVolumes",
            region="us-east-1",
            outcome="retried-after-expiry",
            reason="session expired",
        )
    keys = set(
        outcomes.CallOutcome(
            call="aws:ec2:DescribeVolumes", region="us-east-1", outcome="unread", reason="throttled"
        ).to_json()
    )
    assert keys == {
        "call",
        "region",
        "outcome",
        "reason",
        "cloud_said",
        "pages",
        "items",
        "attempts",
        "retried_after_expiry",
        "started",
        "ended",
    }


def test_unread_and_would_bill_count_as_unread() -> None:
    assert outcomes.counts_as_unread("unread")
    assert outcomes.counts_as_unread("would-bill")
    assert not outcomes.counts_as_unread("answered")
    assert not outcomes.counts_as_unread("answered-empty")
