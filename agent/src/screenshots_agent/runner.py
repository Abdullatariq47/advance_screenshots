"""Async runner, streaming turn handler, structured copy planning, and interactive REPL."""

from __future__ import annotations

import asyncio
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Optional

from google.antigravity import Agent, types

from .factory import BuiltAgentResources, build_agent_config
from .schemas import DeckCopyPlan
from .settings import AgentSettings
from .tools.deck_tools import create_deck_tools


@dataclass
class TurnResult:
    """Captured output, stop reason, and token telemetry for a single agent turn."""

    text: str
    stop_reason: str = "UNSPECIFIED"
    conversation_id: Optional[str] = None
    prompt_tokens: int = 0
    candidates_tokens: int = 0
    thoughts_tokens: int = 0
    total_tokens: int = 0
    structured_data: Optional[dict[str, Any]] = None
    cancelled: bool = False
    thoughts: list[str] = field(default_factory=list)


def format_stop_reason(reason: Optional[types.StopReason]) -> str:
    """Return a human-friendly description for an SDK `StopReason`."""
    if reason is None or reason == types.StopReason.UNSPECIFIED:
        return "UNSPECIFIED"
    mapping = {
        types.StopReason.MAX_MODEL_CALLS_EXCEEDED: "Stopped: session reached max_model_calls budget.",
        types.StopReason.MAX_TOOL_CALLS_EXCEEDED: "Stopped: session reached max_tool_calls budget.",
        types.StopReason.MAX_INPUT_TOKENS_EXCEEDED: "Stopped: prompt exceeded max_input_tokens budget.",
        types.StopReason.MAX_OUTPUT_TOKENS_EXCEEDED: "Stopped: output exceeded max_output_tokens budget.",
        types.StopReason.MAX_TOTAL_TOKENS_EXCEEDED: "Stopped: session exhausted max_total_tokens budget.",
        types.StopReason.QUOTA_EXHAUSTED: "Stopped: API quota or rate limit exhausted.",
    }
    return mapping.get(reason, str(reason.name))


def extract_usage_counts(usage: Any) -> dict[str, int]:
    """Safely extract integer token counts from `UsageMetadata` or None."""
    if usage is None:
        return {
            "prompt_tokens": 0,
            "candidates_tokens": 0,
            "thoughts_tokens": 0,
            "total_tokens": 0,
        }
    return {
        "prompt_tokens": int(getattr(usage, "prompt_token_count", 0) or 0),
        "candidates_tokens": int(getattr(usage, "candidates_token_count", 0) or 0),
        "thoughts_tokens": int(getattr(usage, "thoughts_token_count", 0) or 0),
        "total_tokens": int(getattr(usage, "total_token_count", 0) or 0),
    }


async def terminal_approval_handler(tool_call: types.ToolCall) -> bool:
    """Prompt the terminal user before allowing a guarded tool invocation."""
    name = getattr(tool_call, "name", "tool")
    args = getattr(tool_call, "args", {})
    print(f"\n[Approval Required] Tool `{name}` requested with args: {args}")
    try:
        answer = await asyncio.to_thread(input, "Allow execution? [y/N]: ")
    except EOFError:
        return False
    return answer.strip().lower() in {"y", "yes"}


class ScreenshotAgentRunner:
    """High-level async lifecycle and conversation runner for the Screenshots Agent."""

    def __init__(
        self,
        settings: AgentSettings,
        *,
        response_schema: Any = None,
        enforce_stop_summary: bool = False,
        approval_handler: Any = None,
    ) -> None:
        self.settings = settings
        self.response_schema = response_schema
        self.enforce_stop_summary = enforce_stop_summary
        self.approval_handler = approval_handler or (
            terminal_approval_handler if settings.mode == "interactive" else None
        )
        self._resources: Optional[BuiltAgentResources] = None
        self._agent: Optional[Agent] = None

    @property
    def resources(self) -> BuiltAgentResources:
        if self._resources is None:
            self._resources = build_agent_config(
                self.settings,
                approval_handler=self.approval_handler,
                response_schema=self.response_schema,
                enforce_stop_summary=self.enforce_stop_summary,
            )
        return self._resources

    async def __aenter__(self) -> "ScreenshotAgentRunner":
        self._agent = Agent(self.resources.config)
        await self._agent.__aenter__()
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        if self._agent is not None:
            await self._agent.__aexit__(exc_type, exc, tb)
            self._agent = None

    @property
    def conversation_id(self) -> Optional[str]:
        if self._agent is None:
            return self.settings.conversation_id
        return self._agent.conversation_id

    async def run_turn(
        self,
        prompt: str,
        *,
        images: Optional[list[Path]] = None,
        stream: bool = True,
        show_thoughts: bool = False,
        on_token: Optional[Callable[[str], None]] = None,
    ) -> TurnResult:
        """Execute a single prompt turn with optional image attachments and streaming."""
        if self._agent is None:
            raise RuntimeError("ScreenshotAgentRunner must be entered via `async with`.")

        payload: Any
        if images:
            parts: list[Any] = [prompt]
            for img_path in images:
                resolved = img_path.resolve()
                if not resolved.is_file():
                    raise FileNotFoundError(f"Image file not found: {resolved}")
                parts.append(types.Image.from_file(str(resolved)))
            payload = parts
        else:
            payload = prompt

        response = await self._agent.chat(payload)
        collected_thoughts: list[str] = []
        collected_chunks: list[str] = []
        cancelled = False

        try:
            if show_thoughts:
                async for thought in response.thoughts:
                    text_thought = str(thought)
                    collected_thoughts.append(text_thought)
                    sys.stdout.write(text_thought)
                    sys.stdout.flush()

            if stream:
                async for chunk in response:
                    token = str(chunk)
                    collected_chunks.append(token)
                    if on_token is not None:
                        on_token(token)
                    else:
                        sys.stdout.write(token)
                        sys.stdout.flush()
                if on_token is None and collected_chunks:
                    sys.stdout.write("\n")
                    sys.stdout.flush()
                final_text = "".join(collected_chunks)
            else:
                final_text = await response.text()
        except types.AntigravityCancelledError:
            cancelled = True
            final_text = "".join(collected_chunks)
        except KeyboardInterrupt:
            await response.cancel()
            cancelled = True
            final_text = "".join(collected_chunks)

        structured_data: Optional[dict[str, Any]] = None
        if self.response_schema is not None and not cancelled:
            structured_data = await response.structured_output()

        usage_source = None
        if self._agent.conversation is not None:
            usage_source = self._agent.conversation.total_usage
        if usage_source is None:
            usage_source = response.usage_metadata
        usage = extract_usage_counts(usage_source)

        stop_label = format_stop_reason(response.stop_reason)
        self.resources.audit_logger.write_event(
            "turn_complete",
            {
                "conversation_id": self._agent.conversation_id,
                "stop_reason": stop_label,
                "cancelled": cancelled,
                **usage,
            },
        )

        return TurnResult(
            text=final_text,
            stop_reason=stop_label,
            conversation_id=self._agent.conversation_id,
            structured_data=structured_data,
            cancelled=cancelled,
            thoughts=collected_thoughts,
            **usage,
        )

    async def start_interactive_chat(self, *, show_thoughts: bool = False) -> None:
        """Run an interactive terminal chat loop with session commands and clean interrupts."""
        if self._agent is None:
            raise RuntimeError("ScreenshotAgentRunner must be entered via `async with`.")

        print(
            "\nAdvance Screenshots Agent (Interactive Mode)\n"
            f"Backend: {self.settings.backend} | Session ID: {self.conversation_id}\n"
            "Commands: /usage, /id, /validate, /exit, /quit\n"
        )
        validate_fn = next(
            fn for fn in create_deck_tools(self.settings.repo_root) if fn.__name__ == "validate_deck_integrity"
        )

        while True:
            try:
                user_input = await asyncio.to_thread(input, "You> ")
            except (EOFError, KeyboardInterrupt):
                print("\nEnding interactive session.")
                break

            cmd = user_input.strip()
            if not cmd:
                continue
            if cmd.lower() in {"/exit", "/quit", "exit", "quit"}:
                print(f"Session saved. Resume later with: --resume {self.conversation_id}")
                break
            if cmd.lower() == "/id":
                print(f"Conversation ID: {self.conversation_id}")
                continue
            if cmd.lower() == "/usage":
                usage = extract_usage_counts(
                    self._agent.conversation.total_usage if self._agent.conversation else None
                )
                print(json.dumps(usage, indent=2))
                continue
            if cmd.lower() == "/validate":
                print(validate_fn())
                continue

            try:
                print("Agent> ", end="", flush=True)
                result = await self.run_turn(
                    cmd, stream=True, show_thoughts=show_thoughts
                )
                if result.cancelled:
                    print("\n[Turn cancelled; conversation history preserved.]")
                elif result.stop_reason != "UNSPECIFIED":
                    print(f"\n[{result.stop_reason}]")
            except types.AntigravityConnectionError as exc:
                print(f"\n[Connection Error] {exc}")
            except types.AntigravityValidationError as exc:
                print(f"\n[Validation Error] {exc}")


async def generate_structured_copy_plan(
    settings: AgentSettings,
    *,
    app_name: str,
    app_id: str,
    screenshot_paths: list[Path],
    style: str = "",
) -> Optional[dict[str, Any]]:
    """Run a multimodal structured-output turn returning a `DeckCopyPlan` dict."""
    prompt = (
        f"Analyze these {len(screenshot_paths)} captured app screenshots for '{app_name}' "
        f"(package/bundle id: `{app_id}`).\n"
        f"Requested visual style: {style or 'auto-select best matching style from style-prompts.md'}.\n"
        "Consult `skills/advance-screenshots/copy-ideas.md` and produce a conversion-focused "
        "`DeckCopyPlan` following the Iron Rules (one idea per headline, 3-5 words/line, "
        "intentional newline breaks, varied layouts across slides, and 1-2 inverted slides)."
    )
    async with ScreenshotAgentRunner(
        settings,
        response_schema=DeckCopyPlan,
    ) as runner:
        result = await runner.run_turn(
            prompt,
            images=screenshot_paths,
            stream=False,
        )
        return result.structured_data
