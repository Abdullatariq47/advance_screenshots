"""Safe Node.js / TypeScript subprocess runner and path guards."""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Optional


def resolve_node_bin() -> str:
    """Return the path to the Node.js binary on PATH."""
    return shutil.which("node") or "node"


def resolve_tsx_cli(repo_root: Path) -> Optional[Path]:
    """Return local `tsx` CLI entrypoint if installed in `node_modules`."""
    candidate = repo_root / "node_modules" / "tsx" / "dist" / "cli.mjs"
    if candidate.is_file():
        return candidate
    return None


def ensure_within_workspace(repo_root: Path, target: Path) -> Path:
    """Resolve `target` and verify it stays inside `repo_root`."""
    resolved_root = repo_root.resolve()
    resolved_target = target.resolve()
    try:
        resolved_target.relative_to(resolved_root)
    except ValueError as exc:
        raise ValueError(
            f"Path '{resolved_target}' is outside the workspace '{resolved_root}'."
        ) from exc
    return resolved_target


def sanitize_app_id(app_id: str) -> str:
    """Validate an Android package / iOS bundle ID or project folder name."""
    cleaned = app_id.strip()
    if not cleaned or any(sep in cleaned for sep in ("/", "\\", "..")):
        raise ValueError(f"Invalid app_id '{app_id}'.")
    return cleaned


def _build_tsx_command(repo_root: Path, args: list[str]) -> list[str]:
    tsx_cli = resolve_tsx_cli(repo_root)
    if tsx_cli is not None:
        return [resolve_node_bin(), str(tsx_cli), *args]
    npx_bin = shutil.which("npx") or "npx"
    return [npx_bin, "tsx", *args]


def run_node_script(
    repo_root: Path,
    script_rel_path: str,
    args: Optional[list[str]] = None,
    *,
    env_extra: Optional[dict[str, str]] = None,
    timeout: int = 120,
) -> dict[str, Any]:
    """Execute a TypeScript or JavaScript script inside `repo_root` safely."""
    script_path = ensure_within_workspace(repo_root, repo_root / script_rel_path)
    if not script_path.is_file():
        return {
            "ok": False,
            "exit_code": -1,
            "stdout": "",
            "stderr": f"Script not found: {script_path}",
            "command": [],
        }

    cmd = _build_tsx_command(repo_root, [str(script_path), *(args or [])])
    env = os.environ.copy()
    if env_extra:
        env.update(env_extra)

    try:
        proc = subprocess.run(
            cmd,
            cwd=str(repo_root),
            env=env,
            capture_output=True,
            text=True,
            timeout=timeout,
            shell=False,
        )
        return {
            "ok": proc.returncode == 0,
            "exit_code": proc.returncode,
            "stdout": proc.stdout.strip(),
            "stderr": proc.stderr.strip(),
            "command": cmd,
        }
    except subprocess.TimeoutExpired as exc:
        return {
            "ok": False,
            "exit_code": -1,
            "stdout": (exc.stdout or "").strip() if isinstance(exc.stdout, str) else "",
            "stderr": f"Command timed out after {timeout}s.",
            "command": cmd,
        }
    except OSError as exc:
        return {
            "ok": False,
            "exit_code": -1,
            "stdout": "",
            "stderr": f"Failed to execute Node/TSX command: {exc}",
            "command": cmd,
        }


def run_inline_tsx(
    repo_root: Path,
    ts_code: str,
    *,
    env_extra: Optional[dict[str, str]] = None,
    timeout: int = 90,
) -> dict[str, Any]:
    """Execute inline TypeScript code via a temporary ESM `.mts` file inside `repo_root`."""
    fd, tmp_name = tempfile.mkstemp(
        prefix=".tmp_agent_", suffix=".mts", dir=str(repo_root)
    )
    tmp_path = Path(tmp_name)
    cmd = _build_tsx_command(repo_root, [str(tmp_path)])
    env = os.environ.copy()
    if env_extra:
        env.update(env_extra)

    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(ts_code)
            if not ts_code.endswith("\n"):
                handle.write("\n")

        proc = subprocess.run(
            cmd,
            cwd=str(repo_root),
            env=env,
            capture_output=True,
            text=True,
            timeout=timeout,
            shell=False,
        )
        return {
            "ok": proc.returncode == 0,
            "exit_code": proc.returncode,
            "stdout": proc.stdout.strip(),
            "stderr": proc.stderr.strip(),
            "command": cmd,
        }
    except subprocess.TimeoutExpired:
        return {
            "ok": False,
            "exit_code": -1,
            "stdout": "",
            "stderr": f"Inline TSX timed out after {timeout}s.",
            "command": cmd,
        }
    except OSError as exc:
        return {
            "ok": False,
            "exit_code": -1,
            "stdout": "",
            "stderr": f"Failed to execute Node/TSX command: {exc}",
            "command": cmd,
        }
    finally:
        tmp_path.unlink(missing_ok=True)
