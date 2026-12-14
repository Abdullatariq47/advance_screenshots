"""Deny-by-default safety policies and command predicates."""

from __future__ import annotations

from typing import Any, Optional, Sequence

from google.antigravity import types
from google.antigravity.hooks import policy

from .settings import AgentSettings

DANGEROUS_COMMAND_PATTERNS: tuple[str, ...] = (
    "rm -rf",
    "remove-item -recurse -force",
    "del /s",
    "format ",
    "mkfs",
    "git push --force",
    "git reset --hard",
    "shutdown",
)


def is_dangerous_command(args: dict[str, Any]) -> bool:
    """Return True when a shell tool invocation matches a destructive command pattern."""
    raw = str(args.get("CommandLine") or args.get("command") or "").lower()
    return any(pattern in raw for pattern in DANGEROUS_COMMAND_PATTERNS)


def build_safety_policies(
    settings: AgentSettings,
    custom_tool_names: Sequence[str],
    mcp_server: Optional[types.McpStdioServer] = None,
    approval_handler: Optional[policy.AskUserHandler] = None,
) -> list[policy.Policy]:
    """Construct a flat, deny-by-default policy list compatible with all SDK configs."""
    rules: list[policy.Policy | Sequence[policy.Policy]] = [
        policy.deny_all(),
        policy.workspace_only([str(settings.repo_root), str(settings.app_data_dir)]),
        policy.allow(types.BuiltinTools.LIST_DIR.value),
        policy.allow(types.BuiltinTools.SEARCH_DIR.value),
        policy.allow(types.BuiltinTools.FIND_FILE.value),
        policy.allow(types.BuiltinTools.VIEW_FILE.value),
        policy.allow(types.BuiltinTools.CREATE_FILE.value),
        policy.allow(types.BuiltinTools.EDIT_FILE.value),
        policy.allow(types.BuiltinTools.FINISH.value),
        policy.deny(
            types.BuiltinTools.RUN_COMMAND.value,
            when=is_dangerous_command,
            name="deny_destructive_shell",
            reason="Destructive shell commands are blocked by safety policy.",
        ),
    ]

    if settings.enable_subagents and settings.backend in ("gemini", "vertex"):
        rules.append(policy.allow(types.BuiltinTools.INVOKE_SUBAGENT.value))

    if settings.mode == "interactive":
        rules.append(policy.allow(types.BuiltinTools.ASK_QUESTION.value))

    for tool_name in custom_tool_names:
        rules.append(policy.allow(tool_name))

    if mcp_server is not None:
        rules.append(policy.allow(mcp_server))

    if settings.enable_shell_commands:
        rules.append(policy.allow(types.BuiltinTools.RUN_COMMAND.value))
    elif settings.mode == "interactive" and approval_handler is not None:
        rules.append(
            policy.ask_user(
                types.BuiltinTools.RUN_COMMAND.value,
                handler=approval_handler,
                name="confirm_shell_command",
            )
        )

    return policy.flatten_policies(rules)
