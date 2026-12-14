"""Lifecycle hooks, JSONL audit logging, error recovery, and stop verification."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from google.antigravity import types
from google.antigravity.hooks import hooks

from .settings import AgentSettings

logger = logging.getLogger("screenshots_agent.hooks")


class AgentAuditLogger:
    """Append-only JSONL logger for session and tool execution telemetry."""

    def __init__(self, audit_dir: Path, session_label: str = "default") -> None:
        self.audit_dir = audit_dir
        self.audit_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        safe_label = "".join(c if c.isalnum() or c in "-_" else "_" for c in session_label)
        self.log_path = self.audit_dir / f"session-{safe_label}-{stamp}.jsonl"

    def write_event(self, event_type: str, payload: dict[str, Any] | None = None) -> None:
        record = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event": event_type,
            "payload": payload or {},
        }
        with self.log_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, default=str) + "\n")


class ToolErrorRecoveryHook(hooks.OnToolErrorHook):
    """Intercepts common tool failures and provides actionable recovery guidance."""

    def __init__(self, audit_logger: AgentAuditLogger) -> None:
        self.audit_logger = audit_logger

    async def run(self, context: hooks.HookContext, data: Any) -> Optional[str]:
        err_text = str(data)
        self.audit_logger.write_event(
            "tool_error",
            {"error_type": type(data).__name__, "message": err_text},
        )

        if isinstance(data, FileNotFoundError):
            return (
                f"[Recovery Hint] File not found ({err_text}). Call "
                "`list_project_screenshots` or `inspect_deck_state` to verify exact workspace paths."
            )
        if isinstance(data, TimeoutError):
            return (
                "[Recovery Hint] The operation timed out. Check connected devices with "
                "`list_connected_devices` or retry with a smaller scope."
            )
        if isinstance(data, json.JSONDecodeError):
            return (
                f"[Recovery Hint] Invalid JSON payload ({err_text}). Ensure `slides_json` "
                "is valid JSON matching the deck schema and re-run."
            )
        lowered = err_text.lower()
        if "adb" in lowered or "device" in lowered or "offline" in lowered:
            return (
                "[Recovery Hint] Mobile device communication failed. Call `list_connected_devices` "
                "to confirm an emulator/phone is online, or ask the user to connect/unlock their device."
            )
        if "mobile-capture-mcp" in lowered:
            return (
                "[Recovery Hint] MCP server entrypoint missing. Remind the user to run `npm run mcp:build`."
            )
        return None


def build_hooks(
    settings: AgentSettings,
    audit_logger: AgentAuditLogger,
    *,
    enforce_stop_summary: bool = False,
) -> list[Any]:
    """Build session, tool, error-recovery, and optional stop-verification hooks."""

    @hooks.on_session_start
    async def on_session_start() -> None:
        audit_logger.write_event(
            "session_start",
            {"backend": settings.backend, "mode": settings.mode},
        )

    @hooks.on_session_end
    async def on_session_end() -> None:
        audit_logger.write_event("session_end", {})

    @hooks.post_tool_call
    async def post_tool_call(data: Any) -> None:
        summary = str(data)
        if len(summary) > 500:
            summary = summary[:500] + "...[truncated]"
        audit_logger.write_event("post_tool_call", {"result": summary})

    registered: list[Any] = [
        on_session_start,
        on_session_end,
        post_tool_call,
        ToolErrorRecoveryHook(audit_logger),
    ]

    if enforce_stop_summary:

        @hooks.stop
        async def verify_before_stop(data: types.StopArgs) -> types.StopHookResult:
            text_lower = (data.response_text or "").lower()
            if (
                data.continuation_count == 0
                and "validate_deck_integrity" not in text_lower
                and "valid" not in text_lower
                and "error" not in text_lower
            ):
                return types.StopHookResult(
                    decision=types.StopDecision.CONTINUE,
                    reason=(
                        "Before concluding, verify deck state with `validate_deck_integrity` "
                        "(if any deck files exist/changed) and provide a concise summary with exact paths."
                    ),
                )
            return types.StopHookResult(decision=types.StopDecision.ALLOW_STOP)

        registered.append(verify_before_stop)

    return registered
