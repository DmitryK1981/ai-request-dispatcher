from __future__ import annotations

from app.cli import _case_matches


def test_next_action_list_accepts_each_allowed_value() -> None:
    expected = {"next_action": ["create_task", "request_clarification"]}
    for action in expected["next_action"]:
        ok, failures = _case_matches(
            expected,
            {"next_action": action},
            {"task": {"id": 1}},
        )
        assert ok, failures


def test_next_action_list_rejects_other_action() -> None:
    ok, failures = _case_matches(
        {"next_action": ["create_task", "request_clarification"]},
        {"next_action": "route_to_human"},
        {"task": {"id": 1}},
    )
    assert not ok
    assert "not in" in failures[0]


def test_omitted_escalate_is_not_checked() -> None:
    ok, failures = _case_matches(
        {"category": "complaint", "next_action": "route_to_human"},
        {
            "category": "complaint",
            "next_action": "route_to_human",
            "escalate": True,
        },
        {"task": {"id": 1}},
    )
    assert ok, failures


def test_escalate_is_checked_when_present() -> None:
    ok, failures = _case_matches(
        {"escalate": False},
        {"escalate": True},
        {"task": {"id": 1}},
    )
    assert not ok
    assert "escalate" in failures[0]
