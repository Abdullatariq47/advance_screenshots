"""Tests for AgentSettings and build_agent_config across all 4 SDK backends."""

from __future__ import annotations

from pathlib import Path

from google.antigravity import (
    LiteRTAgentConfig,
    LocalAgentConfig,
    LocalOpenAIAgentConfig,
    types,
)

from screenshots_agent.factory import build_agent_config
from screenshots_agent.settings import AgentSettings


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


def test_gemini_config_leaves_model_unset_by_default(tmp_path: Path) -> None:
    settings = _make_settings(tmp_path, backend="gemini", api_key="test-key")
    built = build_agent_config(settings)
    cfg = built.config
    assert isinstance(cfg, LocalAgentConfig)
    assert cfg.model is None
    assert cfg.api_key == "test-key"
    assert Path(cfg.app_data_dir).is_absolute()
    assert Path(cfg.save_dir).is_absolute()
    assert all(Path(p).is_absolute() for p in (cfg.skills_paths or []))
    assert all(Path(p).is_absolute() for p in (cfg.workspaces or []))
    assert built.mcp_enabled is True
    assert cfg.mcp_servers is not None
    assert cfg.mcp_servers[0].name == "mobile_capture"
    assert cfg.mcp_servers[0].args[0].endswith("index.js")
    assert built.subagent_names == [
        "mobile_capturer",
        "copywriter_stylist",
        "deck_verifier",
    ]
    assert cfg.budget_config is not None
    assert cfg.retry_config is not None


def test_gemini_config_respects_explicit_model(tmp_path: Path) -> None:
    settings = _make_settings(tmp_path, backend="gemini", model="gemini-3.8-flash")
    cfg = build_agent_config(settings).config
    assert isinstance(cfg, LocalAgentConfig)
    assert cfg.model == "gemini-3.8-flash"


def test_vertex_express_and_standard_configs(tmp_path: Path) -> None:
    express_settings = _make_settings(tmp_path, backend="vertex", api_key="express-key")
    express_cfg = build_agent_config(express_settings).config
    assert isinstance(express_cfg, LocalAgentConfig)
    assert express_cfg.vertex is True
    assert express_cfg.api_key == "express-key"

    std_settings = _make_settings(
        tmp_path,
        backend="vertex",
        api_key=None,
        vertex_project="my-gcp-project",
        vertex_location="us-central1",
    )
    std_cfg = build_agent_config(std_settings).config
    assert isinstance(std_cfg, LocalAgentConfig)
    assert std_cfg.vertex is True
    assert std_cfg.project == "my-gcp-project"
    assert std_cfg.location == "us-central1"


def test_litert_and_local_openai_configs(tmp_path: Path) -> None:
    model_file = tmp_path / "model.litertlm"
    model_file.write_bytes(b"stub")

    litert_settings = _make_settings(
        tmp_path,
        backend="litert",
        litert_model_path=model_file,
        litert_backend="gpu",
    )
    litert_built = build_agent_config(litert_settings)
    assert isinstance(litert_built.config, LiteRTAgentConfig)
    assert litert_built.subagent_names == []
    assert litert_built.config.capabilities is not None
    assert litert_built.config.capabilities.enable_subagents is False

    openai_settings = _make_settings(
        tmp_path,
        backend="local_openai",
        local_openai_base_url="http://localhost:11434/v1",
        local_openai_model="gemma4:26b",
    )
    openai_built = build_agent_config(openai_settings)
    assert isinstance(openai_built.config, LocalOpenAIAgentConfig)
    assert openai_built.config.base_url == "http://localhost:11434/v1"
    assert openai_built.config.model == "gemma4:26b"
    assert openai_built.subagent_names == []


def test_interactive_mode_configures_agent_behavior(tmp_path: Path) -> None:
    settings = _make_settings(tmp_path, mode="interactive")
    cfg = build_agent_config(settings).config
    assert cfg.capabilities is not None
    assert cfg.capabilities.agent_behavior == types.AgentBehavior.INTERACTIVE


def test_credential_validation_messages(tmp_path: Path) -> None:
    missing_gemini = _make_settings(tmp_path, backend="gemini", api_key=None)
    issues = missing_gemini.validate_runtime_credentials()
    assert len(issues) == 1
    assert "https://aistudio.google.com/app/api-keys" in issues[0]

    local_openai = _make_settings(tmp_path, backend="local_openai", api_key=None)
    assert local_openai.validate_runtime_credentials() == []
