"""Command-line interface for the Advance Screenshots Google Antigravity Agent."""

from __future__ import annotations

import argparse
import asyncio
import importlib.metadata
import json
import logging
import platform
import shutil
import sys
from pathlib import Path
from typing import Optional

from google.antigravity import types

from .factory import build_agent_config
from .mcp_bridge import get_mcp_entrypoint
from .runner import ScreenshotAgentRunner
from .settings import (
    GOOGLE_AI_STUDIO_KEY_URL,
    AgentSettings,
    BackendType,
    discover_repo_root,
)
from .tools.device_tools import create_device_tools


def _configure_logging(level_name: str) -> None:
    level = getattr(logging, level_name.upper(), logging.INFO)
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    logging.getLogger("google.antigravity").setLevel(level)


def _add_common_flags(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=None,
        help="Path to the ScreenShots repository root (auto-detected by default).",
    )
    parser.add_argument(
        "--backend",
        choices=("gemini", "vertex", "litert", "local_openai"),
        default=None,
        help="Model backend override (default: gemini or AGENT_BACKEND).",
    )
    parser.add_argument(
        "--model",
        default=None,
        help="Explicit model override (leave unset to use the SDK default).",
    )
    parser.add_argument(
        "--resume",
        default=None,
        help="Conversation ID to resume from `agent/.agent-data/sessions`.",
    )
    parser.add_argument(
        "--allow-shell",
        action="store_true",
        default=None,
        help="Allow non-destructive `run_command` tool calls.",
    )
    parser.add_argument(
        "--no-mcp",
        action="store_true",
        help="Disable attaching `tools/mobile-capture-mcp`.",
    )
    parser.add_argument(
        "--no-subagents",
        action="store_true",
        help="Disable multi-agent delegation.",
    )
    parser.add_argument(
        "--thoughts",
        action="store_true",
        help="Stream model reasoning thoughts when available.",
    )
    parser.add_argument(
        "--log-level",
        default=None,
        help="Logging level (DEBUG, INFO, WARNING, ERROR).",
    )


def _settings_from_args(
    args: argparse.Namespace,
    *,
    mode: str,
) -> AgentSettings:
    backend: Optional[BackendType] = getattr(args, "backend", None)
    return AgentSettings.from_env(
        repo_root=getattr(args, "repo_root", None),
        backend=backend,
        mode=mode,  # type: ignore[arg-type]
        model=getattr(args, "model", None),
        enable_mcp=False if getattr(args, "no_mcp", False) else None,
        enable_subagents=False if getattr(args, "no_subagents", False) else None,
        enable_shell_commands=True if getattr(args, "allow_shell", None) else None,
        conversation_id=getattr(args, "resume", None),
        log_level=getattr(args, "log_level", None),
    )


def _cmd_doctor(args: argparse.Namespace) -> int:
    repo_root = (args.repo_root or discover_repo_root()).resolve()
    settings = _settings_from_args(args, mode="autonomous")

    try:
        sdk_version = importlib.metadata.version("google-antigravity")
    except importlib.metadata.PackageNotFoundError:
        sdk_version = "not-installed"

    mcp_entry = get_mcp_entrypoint(repo_root)
    tsx_cli = repo_root / "node_modules" / "tsx" / "dist" / "cli.mjs"

    device_fn = next(
        fn for fn in create_device_tools(repo_root) if fn.__name__ == "list_connected_devices"
    )
    try:
        devices_payload = json.loads(device_fn())
    except Exception as exc:
        devices_payload = {"ok": False, "error": str(exc), "devices": []}

    cred_issues = settings.validate_runtime_credentials()

    report = {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "googleAntigravityVersion": sdk_version,
        "repoRoot": str(repo_root),
        "backend": settings.backend,
        "explicitModel": settings.model,
        "nodeAvailable": shutil.which("node") is not None,
        "tsxCliPresent": tsx_cli.is_file(),
        "mcpServerBuilt": mcp_entry.is_file(),
        "mcpServerPath": str(mcp_entry),
        "skillsDirPresent": settings.skills_dir.is_dir(),
        "skillsDir": str(settings.skills_dir),
        "templateDeckPresent": (repo_root / "template" / "app-store-screenshots.json").is_file(),
        "connectedDevices": devices_payload,
        "credentialIssues": cred_issues,
        "readyForExecution": len(cred_issues) == 0,
        "apiKeySetupUrl": GOOGLE_AI_STUDIO_KEY_URL,
    }
    print(json.dumps(report, indent=2))
    return 0


def _cmd_config_check(args: argparse.Namespace) -> int:
    settings = _settings_from_args(args, mode=args.mode)
    resources = build_agent_config(settings)
    cfg = resources.config
    summary = {
        "ok": True,
        "configClass": type(cfg).__name__,
        "backend": settings.backend,
        "mode": settings.mode,
        "model": getattr(cfg, "model", None),
        "vertex": getattr(cfg, "vertex", None),
        "appDataDir": getattr(cfg, "app_data_dir", None),
        "saveDir": getattr(cfg, "save_dir", None),
        "skillsPaths": getattr(cfg, "skills_paths", None),
        "workspaces": getattr(cfg, "workspaces", None),
        "mcpEnabled": resources.mcp_enabled,
        "subagents": resources.subagent_names,
        "customToolCount": len(resources.custom_tool_names),
        "customTools": resources.custom_tool_names,
        "policyCount": len(getattr(cfg, "policies", None) or []),
        "hookCount": len(getattr(cfg, "hooks", None) or []),
        "budget": {
            "maxModelCalls": settings.max_model_calls,
            "maxToolCalls": settings.max_tool_calls,
            "maxTotalTokens": settings.max_total_tokens,
        },
        "credentialIssues": settings.validate_runtime_credentials(),
    }
    print(json.dumps(summary, indent=2))
    return 0


async def _run_single_turn(
    settings: AgentSettings,
    prompt: str,
    *,
    images: list[Path] | None = None,
    show_thoughts: bool = False,
    enforce_stop_summary: bool = False,
) -> int:
    cred_issues = settings.validate_runtime_credentials()
    if cred_issues:
        for issue in cred_issues:
            print(f"[Configuration Error] {issue}", file=sys.stderr)
        return 2

    try:
        async with ScreenshotAgentRunner(
            settings,
            enforce_stop_summary=enforce_stop_summary,
        ) as runner:
            result = await runner.run_turn(
                prompt,
                images=images,
                stream=True,
                show_thoughts=show_thoughts,
            )
            print(
                f"\n[Session {result.conversation_id} | Stop: {result.stop_reason} | "
                f"Tokens: {result.total_tokens} (thoughts: {result.thoughts_tokens})]"
            )
            return 0
    except types.AntigravityValidationError as exc:
        print(f"[Validation Error] {exc}", file=sys.stderr)
        return 1
    except types.AntigravityConnectionError as exc:
        print(f"[Connection Error] {exc}", file=sys.stderr)
        return 1


async def _run_interactive(
    settings: AgentSettings,
    *,
    show_thoughts: bool = False,
) -> int:
    cred_issues = settings.validate_runtime_credentials()
    if cred_issues:
        for issue in cred_issues:
            print(f"[Configuration Error] {issue}", file=sys.stderr)
        return 2

    async with ScreenshotAgentRunner(settings) as runner:
        await runner.start_interactive_chat(show_thoughts=show_thoughts)
    return 0


def _build_pipeline_prompt(args: argparse.Namespace) -> str:
    app_name = args.app_name or args.app_id.split(".")[-1].replace("-", " ").title()
    editor_step = (
        "Do NOT start the editor server (`--no-server` requested)."
        if args.no_server
        else "Start the Next.js visual editor (`start_editor_server`) and share the URL."
    )
    style_note = (
        f"Use visual style `{args.style}` (read its spec under `skills/advance-screenshots/style-prompts/`)."
        if args.style
        else "Run `detect_app_theme_palette` to select and apply the best matching theme."
    )
    return (
        f"Execute the complete App Store & Google Play screenshot pipeline for app `{args.app_id}` "
        f"(display name: `{app_name}`, target platform: `{args.platform}`).\n\n"
        "Steps:\n"
        "1. Call `list_connected_devices` and `list_project_screenshots` to inspect available devices and existing captures.\n"
        f"2. If a {args.platform} device is connected and captures are needed, launch `{args.app_id}` (`launch_mobile_app`) "
        "and capture key product screens (`capture_device_screen` or `mobile_capture` MCP tools). "
        "If an authentication/OTP screen blocks progress, stop and report clearly.\n"
        f"3. Run `sanitize_screenshots_cross_platform` for `{args.app_id}` to produce clean iOS 9:41 and Android variants.\n"
        f"4. Generate conversion-focused copy and deck state (`generate_deck_from_captures` or `update_deck_slides`). {style_note}\n"
        "5. Validate `template/app-store-screenshots.json` using `validate_deck_integrity`.\n"
        f"6. {editor_step}\n"
        "Return a concise report with captured file paths, applied theme, validation status, and next steps."
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="screenshots-agent",
        description="Advance Screenshots autonomous agent powered by the Google Antigravity SDK.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_doc = sub.add_parser("doctor", help="Check Python, SDK, Node/TSX, MCP, devices, and credentials.")
    _add_common_flags(p_doc)

    p_cfg = sub.add_parser("config-check", help="Build and print the resolved SDK configuration without calling an LLM.")
    _add_common_flags(p_cfg)
    p_cfg.add_argument("--mode", choices=("autonomous", "interactive"), default="autonomous")

    p_chat = sub.add_parser("chat", help="Start an interactive conversational agent session.")
    _add_common_flags(p_chat)

    p_run = sub.add_parser("run", help="Run a single autonomous prompt (optionally with screenshot images).")
    p_run.add_argument("prompt", help="Task prompt for the agent.")
    p_run.add_argument(
        "--image",
        action="append",
        type=Path,
        default=[],
        help="Optional screenshot/image path to attach as multimodal input (repeatable).",
    )
    _add_common_flags(p_run)

    p_pipe = sub.add_parser("pipeline", help="Run the end-to-end mobile screenshot capture, copywriting, and deck pipeline.")
    p_pipe.add_argument("--app-id", required=True, help="Android package name or iOS bundle identifier.")
    p_pipe.add_argument("--app-name", default="", help="Human-readable app name.")
    p_pipe.add_argument("--platform", choices=("android", "ios"), default="android")
    p_pipe.add_argument("--style", default="", help="Optional style slug from `style-prompts/`.")
    p_pipe.add_argument("--no-server", action="store_true", help="Skip starting the Next.js editor.")
    _add_common_flags(p_pipe)

    return parser


def main(argv: Optional[list[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "doctor":
        _configure_logging(args.log_level or "WARNING")
        return _cmd_doctor(args)
    if args.command == "config-check":
        _configure_logging(args.log_level or "WARNING")
        return _cmd_config_check(args)
    if args.command == "chat":
        settings = _settings_from_args(args, mode="interactive")
        _configure_logging(settings.log_level)
        return asyncio.run(_run_interactive(settings, show_thoughts=args.thoughts))
    if args.command == "run":
        settings = _settings_from_args(args, mode="autonomous")
        _configure_logging(settings.log_level)
        return asyncio.run(
            _run_single_turn(
                settings,
                args.prompt,
                images=args.image,
                show_thoughts=args.thoughts,
            )
        )
    if args.command == "pipeline":
        settings = _settings_from_args(args, mode="autonomous")
        _configure_logging(settings.log_level)
        prompt = _build_pipeline_prompt(args)
        return asyncio.run(
            _run_single_turn(
                settings,
                prompt,
                show_thoughts=args.thoughts,
                enforce_stop_summary=True,
            )
        )

    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
