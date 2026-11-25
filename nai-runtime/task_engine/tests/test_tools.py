"""Runtime-neutral tests for the Phase 8 allow-listed task tools."""

from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

RUNTIME_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RUNTIME_DIR))

from task_engine.tools import (  # noqa: E402
    ToolInputError,
    evaluate_expression,
    list_tools,
    plan_tool,
    validate_arguments,
)


def test_tool_catalog_is_explicit_and_sensitive_tools_are_flagged() -> None:
    tools = {item["name"]: item for item in list_tools()}
    assert set(tools) == {
        "clock",
        "calculate",
        "conversation.summary",
        "reminder.create",
        "note.create",
    }
    assert tools["reminder.create"]["requires_confirmation"] is True
    assert tools["note.create"]["requires_confirmation"] is True
    assert tools["clock"]["requires_confirmation"] is False
    assert tools["calculate"]["requires_confirmation"] is False


def test_unknown_tools_and_extra_arguments_are_rejected() -> None:
    with pytest.raises(ToolInputError, match="allow-listed"):
        validate_arguments("shell", {"command": "whoami"})
    with pytest.raises(ToolInputError, match="Unexpected argument"):
        validate_arguments("clock", {"anything": True})
    with pytest.raises(ToolInputError, match="Missing argument"):
        validate_arguments("calculate", {})


def test_calculate_uses_a_safe_ast_evaluator() -> None:
    assert evaluate_expression("2 + 3 * (4 - 1)") == 11
    assert evaluate_expression("7 / 2") == pytest.approx(3.5)
    for expression in (
        "__import__('os').system('echo unsafe')",
        "open('secret')",
        "2 ** 10000",
        "1 / 0",
        "1e309",
        "True + 1",
        "[1][0]",
    ):
        with pytest.raises(ToolInputError):
            evaluate_expression(expression)


def test_read_only_plans_return_results_without_side_effects() -> None:
    now = datetime(2026, 11, 25, 12, 30, tzinfo=timezone.utc)
    clock = plan_tool("clock", {}, {"now": now})
    assert clock.side_effect is None
    assert clock.result == {"utc": "2026-11-25T12:30:00Z"}

    calculation = plan_tool("calculate", {"expression": "6 * 7"})
    assert calculation.side_effect is None
    assert calculation.result == {"expression": "6 * 7", "value": 42}

    summary = plan_tool(
        "conversation.summary",
        {"limit": 2},
        {
            "messages": [
                {"role": "user", "content": "Hello there"},
                {"role": "assistant", "content": "Hi. How can I help?"},
                {"role": "user", "content": "Remember this"},
            ]
        },
    )
    assert summary.side_effect is None
    assert summary.result is not None
    assert summary.result["message_count"] == 3
    assert summary.result["included"] == 2
    assert summary.result["headlines"] == [
        "assistant: Hi",
        "user: Remember this",
    ]


def test_mutating_plans_only_describe_side_effects() -> None:
    reminder = plan_tool(
        "reminder.create",
        {"content": "  Call the lab  ", "due_at": "2026-11-26T09:00:00+01:00"},
    )
    assert reminder.result is None
    assert reminder.side_effect == {
        "type": "create_reminder",
        "content": "Call the lab",
        "due_at": "2026-11-26T08:00:00Z",
    }

    note = plan_tool("note.create", {"content": "Prefer short answers", "memory_type": " NOTE "})
    assert note.result is None
    assert note.side_effect == {
        "type": "create_memory",
        "content": "Prefer short answers",
        "memory_type": "note",
    }
