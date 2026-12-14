"""Agent configuration factory supporting Gemini, Vertex AI, LiteRT, and Local OpenAI."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

from google.antigravity import (
    LiteRTAgentConfig,
    LocalAgentConfig,
    LocalOpenAIAgentConfig,
    types,
)
from google.antigravity.hooks.policy import AskUserHandler

from .hooks import AgentAuditLogger, build_hooks
from .mcp_bridge import build_mobile_capture_mcp
from .personas import build_orchestrator_instructions
from .policies import build_safety_policies
from .settings import AgentSettings
from .subagents import build_subagents
from .tools import CUSTOM_TOOL_NAMES, create_toolset


@dataclass(frozen=True)
class BuiltAgentResources:
    """Bundled SDK configuration and observability metadata."""

    config: LocalAgentConfig | LiteRTAgentConfig | LocalOpenAIAgentConfig
    audit_logger: AgentAuditLogger
    mcp_enabled: bool
    subagent_names: list[str]
    custom_tool_names: list[str]


def build_agent_config(
    settings: AgentSettings,
    *,
    approval_handler: Optional[AskUserHandler] = None,
    response_schema: Any = None,
    enforce_stop_summary: bool = False,
) -> BuiltAgentResources:
    """Construct the concrete Google Antigravity SDK config for `settings`."""
    settings.ensure_runtime_dirs()

    tools = create_toolset(settings.repo_root)
    mcp_server = build_mobile_capture_mcp(settings.repo_root) if settings.enable_mcp else None
    mcp_servers = [mcp_server] if mcp_server is not None else None

    policies = build_safety_policies(
        settings,
        CUSTOM_TOOL_NAMES,
        mcp_server=mcp_server,
        approval_handler=approval_handler,
    )

    audit_logger = AgentAuditLogger(
        settings.audit_dir,
        session_label=settings.conversation_id or settings.backend,
    )
    agent_hooks = build_hooks(
        settings,
        audit_logger,
        enforce_stop_summary=enforce_stop_summary,
    )
    subagents = build_subagents(settings)

    behavior = (
        types.AgentBehavior.INTERACTIVE
        if settings.mode == "interactive"
        else types.AgentBehavior.AUTONOMOUS
    )
    is_hosted = settings.backend in ("gemini", "vertex")

    capabilities = types.CapabilitiesConfig(
        agent_behavior=behavior,
        enable_subagents=bool(subagents) if is_hosted else False,
        max_subagent_depth=2 if (subagents and is_hosted) else None,
        allowed_subagents=[s.name for s in subagents] if (subagents and is_hosted) else None,
        run_command_config=types.RunCommandConfig(enable_sandbox=True),
    )

    budget_config = types.BudgetConfig(
        max_model_calls=settings.max_model_calls,
        max_tool_calls=settings.max_tool_calls,
        max_total_tokens=settings.max_total_tokens,
    )
    retry_config = types.RetryConfig(
        api_retry=types.ModelAPIRetryConfig(
            max_retries=3,
            initial_sleep_duration_ms=1000,
            exponential_multiplier=2.0,
            jitter_range=0.1,
        ),
        model_output_retry=types.ModelOutputRetryConfig(max_retries=4),
    )
    compaction_config = (
        types.CompactionConfig(token_threshold=settings.compaction_token_threshold)
        if settings.compaction_token_threshold is not None
        else None
    )

    skills_paths = [str(settings.skills_dir)] if settings.skills_dir.is_dir() else None
    system_instructions = build_orchestrator_instructions(settings.repo_root)

    common_kwargs: dict[str, Any] = {
        "system_instructions": system_instructions,
        "capabilities": capabilities,
        "tools": tools,
        "policies": policies,
        "hooks": agent_hooks,
        "mcp_servers": mcp_servers,
        "workspaces": [str(settings.repo_root)],
        "app_data_dir": str(settings.app_data_dir),
        "save_dir": str(settings.save_dir),
        "skills_paths": skills_paths,
        "retry_config": retry_config,
        "budget_config": budget_config,
    }
    if compaction_config is not None:
        common_kwargs["compaction_config"] = compaction_config
    if settings.conversation_id:
        common_kwargs["conversation_id"] = settings.conversation_id
    if response_schema is not None:
        common_kwargs["response_schema"] = response_schema

    if settings.backend == "gemini":
        if settings.model is not None:
            common_kwargs["model"] = settings.model
        if settings.api_key:
            common_kwargs["api_key"] = settings.api_key
        if subagents:
            common_kwargs["subagents"] = subagents
        config: LocalAgentConfig | LiteRTAgentConfig | LocalOpenAIAgentConfig = LocalAgentConfig(
            **common_kwargs
        )
    elif settings.backend == "vertex":
        common_kwargs["vertex"] = True
        if settings.model is not None:
            common_kwargs["model"] = settings.model
        if settings.api_key:
            common_kwargs["api_key"] = settings.api_key
        else:
            if settings.vertex_project:
                common_kwargs["project"] = settings.vertex_project
            common_kwargs["location"] = settings.vertex_location
        if subagents:
            common_kwargs["subagents"] = subagents
        config = LocalAgentConfig(**common_kwargs)
    elif settings.backend == "litert":
        if settings.litert_model_path is None:
            raise ValueError(
                "LITERT_MODEL_PATH must be set when using backend='litert'."
            )
        config = LiteRTAgentConfig(
            model_path=str(settings.litert_model_path),
            backend=settings.litert_backend,
            **common_kwargs,
        )
    elif settings.backend == "local_openai":
        config = LocalOpenAIAgentConfig(
            model=settings.local_openai_model,
            base_url=settings.local_openai_base_url,
            **common_kwargs,
        ).lightweight()
    else:
        raise ValueError(f"Unsupported backend: {settings.backend}")

    return BuiltAgentResources(
        config=config,
        audit_logger=audit_logger,
        mcp_enabled=mcp_server is not None,
        subagent_names=[s.name for s in subagents] if is_hosted else [],
        custom_tool_names=list(CUSTOM_TOOL_NAMES),
    )
