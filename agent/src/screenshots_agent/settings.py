"""Environment-driven settings and runtime credential validation."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Literal, Optional

from dotenv import dotenv_values
from pydantic import BaseModel, Field

BackendType = Literal["gemini", "vertex", "litert", "local_openai"]
ExecutionMode = Literal["autonomous", "interactive"]

GOOGLE_AI_STUDIO_KEY_URL = "https://aistudio.google.com/app/api-keys"


def discover_repo_root(start: Optional[Path] = None) -> Path:
    """Resolve the repository root containing `template/` and `scripts/`."""
    candidate = (start or Path(__file__).resolve()).resolve()
    if candidate.is_file():
        candidate = candidate.parent
    for parent in (candidate, *candidate.parents):
        if (parent / "template").is_dir() and (parent / "scripts").is_dir():
            return parent
    return Path.cwd().resolve()


def _parse_bool(value: Optional[str], default: bool) -> bool:
    if value is None or value.strip() == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _parse_int(value: Optional[str], default: int) -> int:
    if value is None or value.strip() == "":
        return default
    try:
        return int(value.strip())
    except ValueError:
        return default


class AgentSettings(BaseModel):
    """Configuration values for constructing a Google Antigravity SDK agent."""

    repo_root: Path
    backend: BackendType = "gemini"
    mode: ExecutionMode = "autonomous"
    # Keep unset unless explicitly provided so SDK defaults apply.
    model: Optional[str] = None
    api_key: Optional[str] = None
    vertex_project: Optional[str] = None
    vertex_location: str = "us-central1"
    litert_model_path: Optional[Path] = None
    litert_backend: Literal["gpu", "npu"] = "gpu"
    local_openai_base_url: str = "http://localhost:11434/v1"
    local_openai_model: str = "gemma4:26b"
    app_data_dir: Path
    save_dir: Path
    audit_dir: Path
    skills_dir: Path
    enable_mcp: bool = True
    enable_subagents: bool = True
    enable_shell_commands: bool = False
    max_model_calls: int = Field(default=40, ge=1)
    max_tool_calls: int = Field(default=80, ge=1)
    max_total_tokens: int = Field(default=300_000, ge=1)
    compaction_token_threshold: Optional[int] = Field(default=None, ge=1)
    conversation_id: Optional[str] = None
    log_level: str = "INFO"

    @classmethod
    def from_env(
        cls,
        repo_root: Optional[Path] = None,
        *,
        backend: Optional[BackendType] = None,
        mode: Optional[ExecutionMode] = None,
        model: Optional[str] = None,
        api_key: Optional[str] = None,
        vertex_project: Optional[str] = None,
        vertex_location: Optional[str] = None,
        litert_model_path: Optional[str | Path] = None,
        litert_backend: Optional[Literal["gpu", "npu"]] = None,
        local_openai_base_url: Optional[str] = None,
        local_openai_model: Optional[str] = None,
        enable_mcp: Optional[bool] = None,
        enable_subagents: Optional[bool] = None,
        enable_shell_commands: Optional[bool] = None,
        conversation_id: Optional[str] = None,
        log_level: Optional[str] = None,
    ) -> "AgentSettings":
        """Load settings from `.env` + OS environment with explicit overrides."""
        resolved_root = (repo_root or discover_repo_root()).resolve()
        env_file = resolved_root / ".env"
        file_env: dict[str, str] = {}
        if env_file.is_file():
            file_env = {
                k: v for k, v in dotenv_values(env_file).items() if v is not None
            }

        def get_env(key: str) -> Optional[str]:
            val = os.environ.get(key)
            if val is not None and val != "":
                return val
            val = file_env.get(key)
            return val if val not in (None, "") else None

        raw_backend = (backend or get_env("AGENT_BACKEND") or "gemini").strip().lower()
        if raw_backend not in {"gemini", "vertex", "litert", "local_openai"}:
            raise ValueError(
                f"Unsupported AGENT_BACKEND '{raw_backend}'. "
                "Expected one of: gemini, vertex, litert, local_openai."
            )

        raw_mode = (mode or get_env("AGENT_MODE") or "autonomous").strip().lower()
        if raw_mode not in {"autonomous", "interactive"}:
            raise ValueError(
                f"Unsupported AGENT_MODE '{raw_mode}'. Expected autonomous or interactive."
            )

        resolved_model = model if model not in (None, "") else get_env("AGENT_MODEL")
        resolved_api_key = api_key if api_key not in (None, "") else get_env("GEMINI_API_KEY")
        resolved_project = (
            vertex_project
            or get_env("VERTEX_PROJECT")
            or get_env("GOOGLE_CLOUD_PROJECT")
        )
        resolved_location = vertex_location or get_env("VERTEX_LOCATION") or "us-central1"

        raw_litert_path = litert_model_path or get_env("LITERT_MODEL_PATH")
        resolved_litert_path = (
            Path(os.path.expanduser(str(raw_litert_path))).resolve()
            if raw_litert_path
            else None
        )
        raw_litert_backend = (
            litert_backend or get_env("LITERT_BACKEND") or "gpu"
        ).strip().lower()
        if raw_litert_backend not in {"gpu", "npu"}:
            raise ValueError("LITERT_BACKEND must be 'gpu' or 'npu'.")

        resolved_openai_url = (
            local_openai_base_url
            or get_env("LOCAL_OPENAI_BASE_URL")
            or "http://localhost:11434/v1"
        )
        resolved_openai_model = (
            local_openai_model
            or get_env("LOCAL_OPENAI_MODEL")
            or "gemma4:26b"
        )

        agent_data_root = (resolved_root / "agent" / ".agent-data").resolve()
        raw_app_data = get_env("AGENT_APP_DATA_DIR")
        raw_save_dir = get_env("AGENT_SAVE_DIR")
        raw_audit_dir = get_env("AGENT_AUDIT_DIR")
        raw_skills_dir = get_env("AGENT_SKILLS_DIR")

        app_data_dir = (
            Path(os.path.expanduser(raw_app_data)).resolve()
            if raw_app_data
            else (agent_data_root / "brain").resolve()
        )
        save_dir = (
            Path(os.path.expanduser(raw_save_dir)).resolve()
            if raw_save_dir
            else (agent_data_root / "sessions").resolve()
        )
        audit_dir = (
            Path(os.path.expanduser(raw_audit_dir)).resolve()
            if raw_audit_dir
            else (agent_data_root / "audit").resolve()
        )
        skills_dir = (
            Path(os.path.expanduser(raw_skills_dir)).resolve()
            if raw_skills_dir
            else (resolved_root / "skills" / "advance-screenshots").resolve()
        )

        raw_compaction = get_env("AGENT_COMPACTION_THRESHOLD")
        compaction_threshold = (
            _parse_int(raw_compaction, 0) if raw_compaction else None
        )
        if compaction_threshold is not None and compaction_threshold <= 0:
            compaction_threshold = None

        return cls(
            repo_root=resolved_root,
            backend=raw_backend,  # type: ignore[arg-type]
            mode=raw_mode,  # type: ignore[arg-type]
            model=resolved_model,
            api_key=resolved_api_key,
            vertex_project=resolved_project,
            vertex_location=resolved_location,
            litert_model_path=resolved_litert_path,
            litert_backend=raw_litert_backend,  # type: ignore[arg-type]
            local_openai_base_url=resolved_openai_url,
            local_openai_model=resolved_openai_model,
            app_data_dir=app_data_dir,
            save_dir=save_dir,
            audit_dir=audit_dir,
            skills_dir=skills_dir,
            enable_mcp=(
                enable_mcp
                if enable_mcp is not None
                else _parse_bool(get_env("AGENT_ENABLE_MCP"), True)
            ),
            enable_subagents=(
                enable_subagents
                if enable_subagents is not None
                else _parse_bool(get_env("AGENT_ENABLE_SUBAGENTS"), True)
            ),
            enable_shell_commands=(
                enable_shell_commands
                if enable_shell_commands is not None
                else _parse_bool(get_env("AGENT_ALLOW_SHELL"), False)
            ),
            max_model_calls=_parse_int(get_env("AGENT_MAX_MODEL_CALLS"), 40),
            max_tool_calls=_parse_int(get_env("AGENT_MAX_TOOL_CALLS"), 80),
            max_total_tokens=_parse_int(get_env("AGENT_MAX_TOTAL_TOKENS"), 300_000),
            compaction_token_threshold=compaction_threshold,
            conversation_id=conversation_id,
            log_level=(log_level or get_env("AGENT_LOG_LEVEL") or "INFO").upper(),
        )

    def ensure_runtime_dirs(self) -> None:
        """Create required local runtime directories."""
        self.app_data_dir.mkdir(parents=True, exist_ok=True)
        self.save_dir.mkdir(parents=True, exist_ok=True)
        self.audit_dir.mkdir(parents=True, exist_ok=True)

    def validate_runtime_credentials(self) -> list[str]:
        """Return human-readable credential or path readiness issues."""
        issues: list[str] = []
        if self.backend == "gemini" and not self.api_key:
            issues.append(
                "GEMINI_API_KEY is missing. Get an API key from Google AI Studio "
                f"({GOOGLE_AI_STUDIO_KEY_URL}), add GEMINI_API_KEY=... to .env or your "
                "environment, or switch to --backend litert / --backend local_openai."
            )
        elif self.backend == "vertex" and not self.api_key and not self.vertex_project:
            issues.append(
                "Vertex AI backend requires either GEMINI_API_KEY (Express Mode) or "
                "VERTEX_PROJECT + `gcloud auth application-default login` (Standard Mode)."
            )
        elif self.backend == "litert":
            if not self.litert_model_path:
                issues.append(
                    "LITERT_MODEL_PATH is required for the LiteRT backend "
                    "(e.g. ~/.litert-lm/models/gemma4-26b/model.litertlm)."
                )
            elif not self.litert_model_path.exists():
                issues.append(
                    f"LiteRT model file does not exist at {self.litert_model_path}."
                )
        return issues
