"""Media sanitization, palette auto-theming, and screenshot inventory tools."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Callable

from ._runner import ensure_within_workspace, run_inline_tsx, run_node_script, sanitize_app_id


def _extract_last_json(stdout: str) -> Any:
    for line in reversed(stdout.splitlines()):
        stripped = line.strip()
        if stripped.startswith("{") or stripped.startswith("["):
            return json.loads(stripped)
    raise ValueError("No JSON payload found in command output.")


def create_media_tools(repo_root: Path) -> list[Callable]:
    """Create screenshot sanitization, theme detection, and listing tools."""

    def sanitize_screenshots_cross_platform(app_id: str) -> str:
        """Sanitize captured slides into clean iOS (9:41 safe-area) and Android variants and sync template state.

        Args:
            app_id: Project folder name under `projects/<app_id>/`.
        """
        clean_id = sanitize_app_id(app_id)
        project_shots = ensure_within_workspace(
            repo_root, repo_root / "projects" / clean_id / "screenshots"
        )
        if not project_shots.is_dir():
            return json.dumps(
                {
                    "ok": False,
                    "error": f"Screenshots directory does not exist: {project_shots}",
                },
                indent=2,
            )

        res = run_node_script(
            repo_root,
            "scripts/reprocess-existing-slides.ts",
            args=[clean_id],
            timeout=120,
        )
        return json.dumps(
            {
                "ok": res["ok"],
                "appId": clean_id,
                "stdout": res["stdout"],
                "stderr": res["stderr"],
            },
            indent=2,
        )

    def detect_app_theme_palette(app_id: str, apply_to_project: bool = False) -> str:
        """Analyze captured screenshots to extract dominant brand colors and a matching theme preset.

        Args:
            app_id: Project folder name under `projects/<app_id>/`.
            apply_to_project: When True, writes the detected `themeId` into `template/app-store-screenshots.json` and `projects/<app_id>/app-store-screenshots.json`.
        """
        clean_id = sanitize_app_id(app_id)
        project_dir = ensure_within_workspace(repo_root, repo_root / "projects" / clean_id)
        shots_dir = project_dir / "screenshots"
        if not shots_dir.is_dir():
            return json.dumps(
                {"ok": False, "error": f"Screenshots directory not found: {shots_dir}"},
                indent=2,
            )

        ts_code = (
            'import { detectAppPalette, applyAutoThemeToProject } from "./scripts/auto-theme-detector.js";\n'
            "const projectDir = process.env.PROJECT_DIR!;\n"
            "const templateDir = process.env.TEMPLATE_DIR!;\n"
            'const apply = process.env.APPLY_THEME === "1";\n'
            "const palette = apply\n"
            "  ? await applyAutoThemeToProject(projectDir, templateDir)\n"
            '  : await detectAppPalette(`${projectDir}/screenshots`);\n'
            "console.log(JSON.stringify({ ok: true, applied: apply, palette }));\n"
        )
        res = run_inline_tsx(
            repo_root,
            ts_code,
            env_extra={
                "PROJECT_DIR": str(project_dir),
                "TEMPLATE_DIR": str(repo_root / "template"),
                "APPLY_THEME": "1" if apply_to_project else "0",
            },
            timeout=45,
        )
        if not res["ok"]:
            return json.dumps({"ok": False, "error": res["stderr"] or res["stdout"]}, indent=2)
        try:
            return json.dumps(_extract_last_json(res["stdout"]), indent=2)
        except Exception as exc:
            return json.dumps({"ok": False, "error": str(exc), "raw": res["stdout"]}, indent=2)

    def list_project_screenshots(app_id: str = "") -> str:
        """List available screenshots in `projects/<app_id>/screenshots` and `template/public/screenshots`.

        Args:
            app_id: Optional project folder name. Leave empty to list all discovered projects and template screenshots.
        """
        projects_root = repo_root / "projects"
        discovered_projects: list[str] = []
        if projects_root.is_dir():
            discovered_projects = sorted(
                p.name for p in projects_root.iterdir() if p.is_dir() and not p.name.startswith(".")
            )

        project_files: list[dict[str, Any]] = []
        if app_id.strip():
            clean_id = sanitize_app_id(app_id)
            p_shots = ensure_within_workspace(repo_root, projects_root / clean_id / "screenshots")
            if p_shots.is_dir():
                for f in sorted(p_shots.glob("*.png")):
                    project_files.append(
                        {
                            "name": f.name,
                            "path": str(f),
                            "sizeBytes": f.stat().st_size,
                        }
                    )

        template_shots = ensure_within_workspace(
            repo_root, repo_root / "template" / "public" / "screenshots"
        )
        template_files: list[dict[str, Any]] = []
        if template_shots.is_dir():
            for f in sorted(template_shots.rglob("*.png")):
                rel = f.relative_to(repo_root / "template" / "public").as_posix()
                template_files.append(
                    {
                        "publicPath": f"/{rel}",
                        "sizeBytes": f.stat().st_size,
                    }
                )

        raw_slides = [
            item["name"]
            for item in project_files
            if re.match(r"^slide-\d+\.png$", item["name"])
        ]

        return json.dumps(
            {
                "ok": True,
                "projects": discovered_projects,
                "requestedAppId": app_id or None,
                "projectRawSlideCount": len(raw_slides),
                "projectScreenshots": project_files,
                "templateScreenshots": template_files,
            },
            indent=2,
        )

    return [
        sanitize_screenshots_cross_platform,
        detect_app_theme_palette,
        list_project_screenshots,
    ]
