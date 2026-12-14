"""Custom Python toolset bridging Google Antigravity SDK to repository workflows."""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from .deck_tools import create_deck_tools
from .device_tools import create_device_tools
from .editor_tools import create_editor_tools
from .media_tools import create_media_tools

CUSTOM_TOOL_NAMES: tuple[str, ...] = (
    "list_connected_devices",
    "launch_mobile_app",
    "capture_device_screen",
    "sanitize_screenshots_cross_platform",
    "detect_app_theme_palette",
    "list_project_screenshots",
    "inspect_deck_state",
    "update_deck_slides",
    "generate_deck_from_captures",
    "validate_deck_integrity",
    "list_available_styles",
    "get_editor_status",
    "start_editor_server",
    "stop_editor_server",
)


def create_toolset(repo_root: Path) -> list[Callable]:
    """Build all custom agent tools bound to `repo_root`."""
    return [
        *create_device_tools(repo_root),
        *create_media_tools(repo_root),
        *create_deck_tools(repo_root),
        *create_editor_tools(repo_root),
    ]


__all__ = ["CUSTOM_TOOL_NAMES", "create_toolset"]
