"""Style catalog and Next.js visual editor lifecycle tools."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable

from ._runner import resolve_node_bin, run_node_script


def _check_http_ready(url: str, timeout: float = 1.0) -> tuple[bool, int | None]:
    req = urllib.request.Request(url, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return (resp.status in (200, 304), resp.status)
    except urllib.error.HTTPError as exc:
        return (exc.code in (200, 304), exc.code)
    except Exception:
        return (False, None)


def create_editor_tools(repo_root: Path) -> list[Callable]:
    """Create style discovery and Next.js editor server management tools."""

    def list_available_styles() -> str:
        """List all named visual style specs available under `skills/advance-screenshots/style-prompts/`."""
        styles_dir = repo_root / "skills" / "advance-screenshots" / "style-prompts"
        styles: list[dict[str, str]] = []
        if styles_dir.is_dir():
            for md_file in sorted(styles_dir.glob("*.md")):
                if md_file.name.startswith("_"):
                    continue
                title = md_file.stem.replace("-", " ").title()
                try:
                    for line in md_file.read_text(encoding="utf-8").splitlines():
                        if line.startswith("# "):
                            title = line[2:].strip()
                            break
                except OSError:
                    pass
                styles.append(
                    {
                        "slug": re.sub(r"^\d+-", "", md_file.stem),
                        "fileSlug": md_file.stem,
                        "title": title,
                        "path": str(md_file),
                    }
                )
        return json.dumps(
            {
                "ok": True,
                "count": len(styles),
                "qualityBarPath": str(styles_dir / "_QUALITY_BAR.md"),
                "styles": styles,
            },
            indent=2,
        )

    def get_editor_status(port: int = 3000) -> str:
        """Check whether the Next.js visual editor is currently serving at `http://localhost:<port>`.

        Args:
            port: Local HTTP port (default 3000).
        """
        url = f"http://localhost:{port}"
        running, status_code = _check_http_ready(url)
        return json.dumps(
            {
                "ok": True,
                "running": running,
                "statusCode": status_code,
                "url": url,
            },
            indent=2,
        )

    def start_editor_server(port: int = 3000) -> str:
        """Start the Next.js connected-canvas visual editor in the background if not already running.

        Args:
            port: Local port for the Next.js dev server (default 3000).
        """
        url = f"http://localhost:{port}"
        running, _ = _check_http_ready(url)
        if running:
            return json.dumps(
                {"ok": True, "alreadyRunning": True, "url": url},
                indent=2,
            )

        template_dir = repo_root / "template"
        next_bin = template_dir / "node_modules" / "next" / "dist" / "bin" / "next"
        if next_bin.is_file():
            cmd = [resolve_node_bin(), str(next_bin), "dev", "-p", str(port)]
        else:
            npm_bin = shutil.which("npm.cmd" if os.name == "nt" else "npm") or "npm"
            cmd = [npm_bin, "run", "dev", "--", "-p", str(port)]

        popen_kwargs: dict[str, Any] = {
            "cwd": str(template_dir),
            "stdout": subprocess.DEVNULL,
            "stderr": subprocess.DEVNULL,
            "stdin": subprocess.DEVNULL,
        }
        if os.name == "nt":
            popen_kwargs["creationflags"] = (
                subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
            )
        else:
            popen_kwargs["start_new_session"] = True

        proc = subprocess.Popen(cmd, **popen_kwargs)

        deadline = time.monotonic() + 10.0
        ready = False
        while time.monotonic() < deadline:
            ready, _ = _check_http_ready(url, timeout=0.8)
            if ready:
                break
            if proc.poll() is not None:
                break
            time.sleep(0.5)

        return json.dumps(
            {
                "ok": True,
                "alreadyRunning": False,
                "pid": proc.pid,
                "ready": ready,
                "url": url,
            },
            indent=2,
        )

    def stop_editor_server(port: int = 3000) -> str:
        """Stop any running Next.js editor server processes on ports 3000/3001.

        Args:
            port: Target port (informational; uses `scripts/kill-server.ts`).
        """
        res = run_node_script(repo_root, "scripts/kill-server.ts", timeout=30)
        return json.dumps(
            {
                "ok": res["ok"],
                "port": port,
                "stdout": res["stdout"],
                "stderr": res["stderr"],
            },
            indent=2,
        )

    return [
        list_available_styles,
        get_editor_status,
        start_editor_server,
        stop_editor_server,
    ]
