"""Tests for safety policies, predicates, hooks, and JSONL audit logging."""

from __future__ import annotations

import json
from pathlib import Path

from google.antigravity import types
from google.antigravity.hooks import hooks, policy

from screenshots_agent.hooks import (
    AgentAuditLogger,
    ToolErrorRecoveryHook,
    build_hooks,
)
from screenshots_agent.policies import build_safety_policies, is_dangerous_command
from screenshots_agent.settings import AgentSettings
from screenshots_agent.tools import CUSTOM_TOOL_NAMES


def _make_settings(tmp_path: Path, **overrides) -> AgentSettings:
    repo_root = Path(__file__).resolve().parents[2]
    data_root = tmp_path / "agent_data"
    base = {
        "repo_root": repo_root,
        "app_data_dir": (data_root / "brain").resolve(),
        "save_dir": (data_root / "sessions").resolve(),
        "audit_dir": (data_root / "audit").resolve(),
        "skills_dir": (repo_root / "skills" / "advance-screenshots").resolve(),
    }
    base.update(overrides)
    return AgentSettings(**base)


def test_dangerous_command_predicate() -> None:
    assert is_dangerous_command({"CommandLine": "rm -rf /tmp/foo"}) is True
    assert (
        is_dangerous_command({"CommandLine": "Remove-Item -Recurse -Force C:\\temp"})
        is True
    )
    assert is_dangerous_command({"command": "git push --force origin main"}) is True
    assert is_dangerous_command({"CommandLine": "npx tsc --noEmit"}) is False


def test_policy_stack_is_flat_and_allows_custom_tools_and_mcp(tmp_path: Path) -> None:
    settings = _make_settings(tmp_path, enable_shell_commands=False)
    mcp_server = types.McpStdioServer(name="mobile_capture", command="node", args=["x.js"])
    policies = build_safety_policies(settings, CUSTOM_TOOL_NAMES, mcp_server=mcp_server)

    assert all(isinstance(rule, policy.Policy) for rule in policies)
    targets = {getattr(rule, "tool", None) for rule in policies}
    assert "*" in targets
    for name in CUSTOM_TOOL_NAMES:
        assert name in targets
    assert "mobile_capture/*" in targets


async def test_tool_error_recovery_hook_and_audit_log(tmp_path: Path) -> None:
    audit = AgentAuditLogger(tmp_path / "audit", session_label="test")
    hook = ToolErrorRecoveryHook(audit)
    ctx = hooks.HookContext()

    msg = await hook.run(ctx, FileNotFoundError("slide-1.png"))
    assert msg is not None and "list_project_screenshots" in msg

    adb_msg = await hook.run(ctx, RuntimeError("adb device offline"))
    assert adb_msg is not None and "list_connected_devices" in adb_msg

    unknown_msg = await hook.run(ctx, RuntimeError("unexpected failure"))
    assert unknown_msg is None

    lines = audit.log_path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 3
    parsed = [json.loads(line) for line in lines]
    assert parsed[0]["event"] == "tool_error"


async def test_stop_verification_hook_enforces_single_continuation(tmp_path: Path) -> None:
    settings = _make_settings(tmp_path)
    audit = AgentAuditLogger(tmp_path / "audit", session_label="stop")
    registered = build_hooks(settings, audit, enforce_stop_summary=True)
    stop_hook = registered[-1]

    ctx = hooks.HookContext()
    first = await stop_hook.run(
        ctx,
        types.StopArgs(
            response_text="Updated slides.",
            trajectory_id="t1",
            continuation_count=0,
        ),
    )
    assert first.decision == types.StopDecision.CONTINUE

    second = await stop_hook.run(
        ctx,
        types.StopArgs(
            response_text="Updated slides.",
            trajectory_id="t1",
            continuation_count=1,
        ),
    )
    assert second.decision == types.StopDecision.ALLOW_STOP
