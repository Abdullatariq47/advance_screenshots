"""MCP bridge connecting the agent to `tools/mobile-capture-mcp`."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

from google.antigravity import types

from .tools._runner import resolve_node_bin

logger = logging.getLogger("screenshots_agent.mcp")


def get_mcp_entrypoint(repo_root: Path) -> Path:
    """Return the built `mobile-capture-mcp` entrypoint path."""
    return (repo_root / "tools" / "mobile-capture-mcp" / "dist" / "index.js").resolve()


def build_mobile_capture_mcp(repo_root: Path) -> Optional[types.McpStdioServer]:
    """Build `McpStdioServer` for `mobile_capture` if `dist/index.js` exists."""
    entry = get_mcp_entrypoint(repo_root)
    if not entry.is_file():
        logger.warning(
            "mobile-capture-mcp build missing at %s. Run `npm run mcp:build` to enable MCP capture tools.",
            entry,
        )
        return None

    return types.McpStdioServer(
        name="mobile_capture",
        command=resolve_node_bin(),
        args=[str(entry)],
    )
