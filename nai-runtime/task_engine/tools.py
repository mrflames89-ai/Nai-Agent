"""Allow-listed task tools with strict, side-effect-free planning.

The LLM never receives shell, filesystem, or arbitrary database execution.
Only names present in ``TOOL_DEFINITIONS`` can be planned, every argument is
validated explicitly, and mutating tools return a side-effect request that the
backend executes only after a separate confirmed request.
"""

from __future__ import annotations

import ast
import math
import operator
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

MAX_EXPRESSION_CHARS = 200
MAX_TEXT_CHARS = 2_000
MAX_MEMORY_TEXT_CHARS = 8_000
MAX_SUMMARY_ITEMS = 50
MAX_MAGNITUDE = 1e12
MAX_AST_DEPTH = 16
MEMORY_TYPES = ("fact", "preference", "instruction", "note")


class ToolInputError(ValueError):
    """Raised when an argument does not match an allow-listed tool contract."""


@dataclass(frozen=True)
class ToolDefinition:
    name: str
    description: str
    requires_confirmation: bool
    parameters: dict[str, dict[str, Any]]


@dataclass(frozen=True)
class ToolPlan:
    """Either an immediate read-only result or a side effect awaiting execution."""

    result: dict[str, Any] | None = None
    side_effect: dict[str, Any] | None = None


TOOL_DEFINITIONS: dict[str, ToolDefinition] = {
    tool.name: tool
    for tool in (
        ToolDefinition(
            name="clock",
            description="Return the current UTC time without changing anything.",
            requires_confirmation=False,
            parameters={},
        ),
        ToolDefinition(
            name="calculate",
            description="Evaluate a small arithmetic expression without Python evaluation.",
            requires_confirmation=False,
            parameters={
                "expression": {
                    "type": "string",
                    "required": True,
                    "description": f"Arithmetic expression, at most {MAX_EXPRESSION_CHARS} characters.",
                }
            },
        ),
        ToolDefinition(
            name="conversation.summary",
            description="Return a deterministic, extractive summary of recent owned messages.",
            requires_confirmation=False,
            parameters={
                "conversation_id": {
                    "type": "string",
                    "required": False,
                    "description": "Optional owned conversation ID.",
                },
                "limit": {
                    "type": "integer",
                    "required": False,
                    "description": f"Number of recent messages to include (1-{MAX_SUMMARY_ITEMS}).",
                },
            },
        ),
        ToolDefinition(
            name="reminder.create",
            description="Create a reminder for this user. Requires explicit confirmation.",
            requires_confirmation=True,
            parameters={
                "content": {
                    "type": "string",
                    "required": True,
                    "description": f"Reminder text, at most {MAX_TEXT_CHARS} characters.",
                },
                "due_at": {
                    "type": "string",
                    "required": False,
                    "description": "Optional ISO-8601 timestamp with timezone.",
                },
            },
        ),
        ToolDefinition(
            name="note.create",
            description="Create a user memory entry. Requires explicit confirmation.",
            requires_confirmation=True,
            parameters={
                "content": {
                    "type": "string",
                    "required": True,
                    "description": f"Note text, at most {MAX_MEMORY_TEXT_CHARS} characters.",
                },
                "memory_type": {
                    "type": "string",
                    "required": False,
                    "description": "One of fact, preference, instruction, note.",
                },
            },
        ),
    )
}


def list_tools() -> list[dict[str, Any]]:
    """Return a serialisable description of the allow-list."""

    return [
        {
            "name": tool.name,
            "description": tool.description,
            "requires_confirmation": tool.requires_confirmation,
            "parameters": tool.parameters,
        }
        for tool in TOOL_DEFINITIONS.values()
    ]


def get_definition(tool: str) -> ToolDefinition:
    try:
        return TOOL_DEFINITIONS[tool]
    except KeyError as exc:
        raise ToolInputError("Tool is not allow-listed") from exc


def _check_keys(arguments: Mapping[str, Any], required: set[str], optional: set[str]) -> None:
    allowed = required | optional
    unknown = set(arguments) - allowed
    if unknown:
        raise ToolInputError(f"Unexpected argument: {sorted(unknown)[0]}")
    missing = required - set(arguments)
    if missing:
        raise ToolInputError(f"Missing argument: {sorted(missing)[0]}")


def _string(
    arguments: Mapping[str, Any],
    key: str,
    *,
    max_chars: int,
    required: bool = True,
) -> str | None:
    if key not in arguments:
        if required:
            raise ToolInputError(f"Missing argument: {key}")
        return None
    value = arguments[key]
    if not isinstance(value, str):
        raise ToolInputError(f"{key} must be a string")
    value = value.strip()
    if not value:
        raise ToolInputError(f"{key} cannot be blank")
    if len(value) > max_chars:
        raise ToolInputError(f"{key} is too long")
    return value


def _integer(arguments: Mapping[str, Any], key: str, *, minimum: int, maximum: int) -> int | None:
    if key not in arguments:
        return None
    value = arguments[key]
    if isinstance(value, bool) or not isinstance(value, int):
        raise ToolInputError(f"{key} must be an integer")
    if not minimum <= value <= maximum:
        raise ToolInputError(f"{key} is out of range")
    return value


def _normalise_due_at(value: Any) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ToolInputError("due_at must be a string")
    text = value.strip()
    if not text:
        raise ToolInputError("due_at cannot be blank")
    if len(text) > 64:
        raise ToolInputError("due_at is too long")
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ToolInputError("due_at must be ISO-8601") from exc
    if parsed.tzinfo is None:
        raise ToolInputError("due_at must include a timezone")
    return parsed.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def validate_arguments(tool: str, arguments: Mapping[str, Any]) -> dict[str, Any]:
    """Validate and normalise arguments for an allow-listed tool."""

    definition = get_definition(tool)
    if not isinstance(arguments, Mapping):
        raise ToolInputError("arguments must be an object")

    if tool == "clock":
        _check_keys(arguments, set(), set())
        return {}
    if tool == "calculate":
        _check_keys(arguments, {"expression"}, set())
        expression = _string(arguments, "expression", max_chars=MAX_EXPRESSION_CHARS)
        assert expression is not None
        return {"expression": expression}
    if tool == "conversation.summary":
        _check_keys(arguments, set(), {"conversation_id", "limit"})
        conversation_id = _string(arguments, "conversation_id", max_chars=32, required=False)
        limit = _integer(arguments, "limit", minimum=1, maximum=MAX_SUMMARY_ITEMS)
        result: dict[str, Any] = {}
        if conversation_id is not None:
            result["conversation_id"] = conversation_id
        if limit is not None:
            result["limit"] = limit
        return result
    if tool == "reminder.create":
        _check_keys(arguments, {"content"}, {"due_at"})
        content = _string(arguments, "content", max_chars=MAX_TEXT_CHARS)
        assert content is not None
        return {
            "content": content,
            "due_at": _normalise_due_at(arguments.get("due_at")),
        }
    if tool == "note.create":
        _check_keys(arguments, {"content"}, {"memory_type"})
        content = _string(arguments, "content", max_chars=MAX_MEMORY_TEXT_CHARS)
        assert content is not None
        memory_type = arguments.get("memory_type", "note")
        if not isinstance(memory_type, str) or memory_type.strip().lower() not in MEMORY_TYPES:
            raise ToolInputError("memory_type is invalid")
        return {"content": content, "memory_type": memory_type.strip().lower()}

    raise ToolInputError("Tool is not allow-listed")


_BINARY_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}


def _checked_number(value: Any) -> int | float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ToolInputError("Only numeric constants are allowed")
    if not math.isfinite(float(value)) or abs(value) > MAX_MAGNITUDE:
        raise ToolInputError("Number is outside the supported range")
    return value


def _evaluate_node(node: ast.AST, depth: int) -> int | float:
    if depth > MAX_AST_DEPTH:
        raise ToolInputError("Expression is too complex")
    if isinstance(node, ast.Constant):
        return _checked_number(node.value)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        value = _evaluate_node(node.operand, depth + 1)
        return value if isinstance(node.op, ast.UAdd) else -value
    if isinstance(node, ast.BinOp):
        operation = _BINARY_OPERATORS.get(type(node.op))
        if operation is None:
            raise ToolInputError("Operator is not allowed")
        left = _evaluate_node(node.left, depth + 1)
        right = _evaluate_node(node.right, depth + 1)
        if isinstance(node.op, ast.Pow) and abs(right) > 32:
            raise ToolInputError("Exponent is too large")
        try:
            result = operation(left, right)
        except (ArithmeticError, ValueError, TypeError) as exc:
            raise ToolInputError("Expression could not be evaluated") from exc
        return _checked_number(result)
    raise ToolInputError("Expression contains an unsupported construct")


def evaluate_expression(expression: str) -> int | float:
    """Safely evaluate a small arithmetic expression without ``eval``."""

    if not isinstance(expression, str) or not expression.strip():
        raise ToolInputError("expression must be a non-empty string")
    if len(expression) > MAX_EXPRESSION_CHARS:
        raise ToolInputError("expression is too long")
    try:
        tree = ast.parse(expression, mode="eval")
    except (SyntaxError, ValueError) as exc:
        raise ToolInputError("expression is invalid") from exc
    return _evaluate_node(tree.body, 0)


def _summarise(messages: Any, limit: int) -> dict[str, Any]:
    if not isinstance(messages, list):
        raise ToolInputError("Conversation context is unavailable")
    selected = messages[-limit:]
    headlines: list[str] = []
    for item in selected:
        if not isinstance(item, Mapping):
            raise ToolInputError("Conversation context is invalid")
        role = str(item.get("role", "unknown"))
        content = str(item.get("content", "")).strip().replace("\n", " ")
        first_sentence = content.split(". ", 1)[0][:120]
        if first_sentence:
            headlines.append(f"{role}: {first_sentence}")
    return {
        "message_count": len(messages),
        "included": len(selected),
        "headlines": headlines,
    }


def plan_tool(
    tool: str,
    arguments: Mapping[str, Any],
    context: Mapping[str, Any] | None = None,
) -> ToolPlan:
    """Validate a tool call and produce either a result or a side-effect plan."""

    definition = get_definition(tool)
    normalised = validate_arguments(tool, arguments)
    context = context or {}

    if tool == "clock":
        now = context.get("now")
        if isinstance(now, datetime):
            stamp = now.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
        elif isinstance(now, str):
            stamp = now
        else:
            stamp = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        return ToolPlan(result={"utc": stamp})
    if tool == "calculate":
        return ToolPlan(
            result={
                "expression": normalised["expression"],
                "value": evaluate_expression(normalised["expression"]),
            }
        )
    if tool == "conversation.summary":
        return ToolPlan(
            result=_summarise(
                context.get("messages", []),
                int(normalised.get("limit", MAX_SUMMARY_ITEMS)),
            )
        )
    if tool == "reminder.create":
        return ToolPlan(
            side_effect={
                "type": "create_reminder",
                "content": normalised["content"],
                "due_at": normalised["due_at"],
            }
        )
    if tool == "note.create":
        return ToolPlan(
            side_effect={
                "type": "create_memory",
                "content": normalised["content"],
                "memory_type": normalised["memory_type"],
            }
        )
    raise ToolInputError("Tool is not allow-listed")
