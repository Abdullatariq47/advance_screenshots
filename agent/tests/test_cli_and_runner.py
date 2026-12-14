"""Tests for CLI doctor, config-check, and runner telemetry helpers."""

from __future__ import annotations

import json
from pathlib import Path

from google.antigravity import types

from screenshots_agent.cli import main
from screenshots_agent.runner import extract_usage_counts, format_stop_reason

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_cli_doctor_outputs_valid_json(capsys) -> None:
    code = main(["doctor", "--repo-root", str(REPO_ROOT)])
    assert code == 0
    out = json.loads(capsys.readouterr().out)
    assert out["googleAntigravityVersion"] != "not-installed"
    assert out["skillsDirPresent"] is True
    assert out["templateDeckPresent"] is True
    assert out["mcpServerBuilt"] is True


def test_cli_config_check_outputs_resolved_config(capsys) -> None:
    code = main(
        [
            "config-check",
            "--repo-root",
            str(REPO_ROOT),
            "--backend",
            "local_openai",
        ]
    )
    assert code == 0
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] is True
    assert out["configClass"] == "LocalOpenAIAgentConfig"
    assert out["customToolCount"] == 14
    assert out["mcpEnabled"] is True


def test_stop_reason_and_usage_extraction() -> None:
    assert format_stop_reason(None) == "UNSPECIFIED"
    assert "max_tool_calls" in format_stop_reason(types.StopReason.MAX_TOOL_CALLS_EXCEEDED)
    assert "quota" in format_stop_reason(types.StopReason.QUOTA_EXHAUSTED).lower()

    zero = extract_usage_counts(None)
    assert zero == {
        "prompt_tokens": 0,
        "candidates_tokens": 0,
        "thoughts_tokens": 0,
        "total_tokens": 0,
    }
