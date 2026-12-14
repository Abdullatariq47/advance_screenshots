"""Deck state inspection, update, pipeline generation, and validation tools."""

from __future__ import annotations

import json
import re
import shutil
import tempfile
from pathlib import Path
from typing import Any, Callable

from ..schemas import DeckValidationIssue, DeckValidationReport
from ._runner import ensure_within_workspace, run_inline_tsx, sanitize_app_id

VALID_LAYOUTS = {
    "hero",
    "device-bottom",
    "device-top",
    "two-devices",
    "no-device",
    "split-landscape",
    "feature-graphic",
}

VALID_DEVICE_KEYS = {
    "iphone",
    "ipad",
    "duo-outer",
    "duo-outer-landscape",
    "duo-inner",
    "duo-inner-landscape",
    "tvos",
    "watchos",
    "carplay",
    "mac",
    "android",
    "android-7",
    "android-10",
    "feature-graphic",
    "creative-universal",
    "creative-header",
    "creative-search",
}

LOCALE_RE = re.compile(r"^[a-zA-Z0-9]+(?:[-_][a-zA-Z0-9]+)*$")


def _atomic_write_json(target: Path, data: dict[str, Any]) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=".deck_", suffix=".tmp", dir=str(target.parent)
    )
    tmp_path = Path(tmp_name)
    try:
        with open(fd, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(data, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
        tmp_path.replace(target)
    finally:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)


def validate_deck_dict(repo_root: Path, state: dict[str, Any]) -> DeckValidationReport:
    """Validate an `app-store-screenshots.json` payload against editor invariants."""
    issues: list[DeckValidationIssue] = []
    schema_version = state.get("schemaVersion")
    if schema_version not in (2, 3):
        issues.append(
            DeckValidationIssue(
                severity="error",
                message=f"Expected schemaVersion 2 or 3, got {schema_version!r}.",
            )
        )

    locales = state.get("locales")
    if not isinstance(locales, list) or not locales:
        issues.append(
            DeckValidationIssue(
                severity="error",
                message="`locales` must be a non-empty list of locale codes.",
            )
        )
        locales = ["en"]
    else:
        for loc in locales:
            if not isinstance(loc, str) or not LOCALE_RE.match(loc):
                issues.append(
                    DeckValidationIssue(
                        severity="error",
                        message=f"Invalid locale code: {loc!r}.",
                    )
                )

    active_locale = state.get("locale")
    if active_locale not in locales:
        issues.append(
            DeckValidationIssue(
                severity="error",
                message=f"Active `locale` ({active_locale!r}) must be listed in `locales`.",
            )
        )

    slides_by_device = state.get("slidesByDevice")
    device_counts: dict[str, int] = {}
    if not isinstance(slides_by_device, dict) or not slides_by_device:
        issues.append(
            DeckValidationIssue(
                severity="error",
                message="`slidesByDevice` must be a non-empty object mapping device keys to slide arrays.",
            )
        )
    else:
        public_dir = repo_root / "template" / "public"
        for device_key, slides in slides_by_device.items():
            if device_key not in VALID_DEVICE_KEYS:
                issues.append(
                    DeckValidationIssue(
                        severity="warning",
                        device=device_key,
                        message=f"Unknown device deck key '{device_key}'.",
                    )
                )
            if not isinstance(slides, list):
                issues.append(
                    DeckValidationIssue(
                        severity="error",
                        device=device_key,
                        message="Device slide list must be an array.",
                    )
                )
                continue

            device_counts[device_key] = len(slides)
            seen_ids: set[str] = set()
            prev_layout: str | None = None

            for idx, slide in enumerate(slides):
                if not isinstance(slide, dict):
                    issues.append(
                        DeckValidationIssue(
                            severity="error",
                            device=device_key,
                            message=f"Slide at index {idx} must be an object.",
                        )
                    )
                    continue

                sid = slide.get("id")
                if not isinstance(sid, str) or not sid.strip():
                    issues.append(
                        DeckValidationIssue(
                            severity="error",
                            device=device_key,
                            message=f"Slide at index {idx} has an empty or non-string `id`.",
                        )
                    )
                elif sid in seen_ids:
                    issues.append(
                        DeckValidationIssue(
                            severity="error",
                            device=device_key,
                            slide_id=sid,
                            message=f"Duplicate slide id '{sid}' in '{device_key}'.",
                        )
                    )
                else:
                    seen_ids.add(sid)

                layout = slide.get("layout")
                if layout not in VALID_LAYOUTS:
                    issues.append(
                        DeckValidationIssue(
                            severity="error",
                            device=device_key,
                            slide_id=str(sid or idx),
                            message=f"Invalid slide layout {layout!r}.",
                        )
                    )
                elif prev_layout == layout and len(slides) >= 3:
                    issues.append(
                        DeckValidationIssue(
                            severity="warning",
                            device=device_key,
                            slide_id=str(sid or idx),
                            message=f"Consecutive slides share layout '{layout}'. Vary layouts for visual rhythm.",
                        )
                    )
                prev_layout = layout if isinstance(layout, str) else None

                screenshot = slide.get("screenshot")
                if isinstance(screenshot, str) and screenshot.strip():
                    rel_asset = screenshot.lstrip("/")
                    asset_path = (public_dir / rel_asset).resolve()
                    if not asset_path.is_file():
                        issues.append(
                            DeckValidationIssue(
                                severity="warning",
                                device=device_key,
                                slide_id=str(sid or idx),
                                message=f"Referenced screenshot missing on disk: {screenshot}",
                            )
                        )

                headline = slide.get("headline")
                if isinstance(headline, dict) and isinstance(active_locale, str):
                    text = headline.get(active_locale, "")
                    if isinstance(text, str) and len(text.replace("\n", " ").split()) > 10:
                        issues.append(
                            DeckValidationIssue(
                                severity="warning",
                                device=device_key,
                                slide_id=str(sid or idx),
                                message=f"Headline exceeds 10 words and may look cramped at thumbnail scale: {text!r}",
                            )
                        )

    has_errors = any(issue.severity == "error" for issue in issues)
    return DeckValidationReport(
        valid=not has_errors,
        schema_version=schema_version if isinstance(schema_version, int) else None,
        app_name=str(state.get("appName") or ""),
        theme_id=str(state.get("themeId") or ""),
        connected_canvas=bool(state.get("connectedCanvas", False)),
        device_counts=device_counts,
        issues=issues,
    )


def create_deck_tools(repo_root: Path) -> list[Callable]:
    """Create deck inspection, update, generation, and validation tools."""

    def _resolve_deck_path(app_id: str = "", deck_path: str = "") -> Path:
        if deck_path.strip():
            raw = Path(deck_path.strip())
            candidate = raw if raw.is_absolute() else (repo_root / raw)
            return ensure_within_workspace(repo_root, candidate)
        if app_id.strip():
            clean_id = sanitize_app_id(app_id)
            return ensure_within_workspace(
                repo_root, repo_root / "projects" / clean_id / "app-store-screenshots.json"
            )
        return ensure_within_workspace(
            repo_root, repo_root / "template" / "app-store-screenshots.json"
        )

    def inspect_deck_state(app_id: str = "") -> str:
        """Read and summarize `template/app-store-screenshots.json` or a specific project deck.

        Args:
            app_id: Optional project identifier under `projects/<app_id>/`. Empty reads `template/app-store-screenshots.json`.
        """
        target = _resolve_deck_path(app_id=app_id)
        if not target.is_file():
            return json.dumps(
                {"ok": False, "error": f"Deck file not found: {target}"},
                indent=2,
            )
        try:
            state = json.loads(target.read_text(encoding="utf-8"))
        except Exception as exc:
            return json.dumps({"ok": False, "error": f"Invalid JSON in {target}: {exc}"}, indent=2)

        summary_decks: dict[str, list[dict[str, Any]]] = {}
        for dev, slides in (state.get("slidesByDevice") or {}).items():
            if not isinstance(slides, list):
                continue
            summary_decks[dev] = [
                {
                    "id": s.get("id"),
                    "layout": s.get("layout"),
                    "label": s.get("label"),
                    "headline": s.get("headline"),
                    "screenshot": s.get("screenshot"),
                    "screenshotSecondary": s.get("screenshotSecondary"),
                    "inverted": bool(s.get("inverted", False)),
                }
                for s in slides
                if isinstance(s, dict)
            ]

        return json.dumps(
            {
                "ok": True,
                "path": str(target),
                "schemaVersion": state.get("schemaVersion"),
                "appName": state.get("appName"),
                "themeId": state.get("themeId"),
                "connectedCanvas": state.get("connectedCanvas"),
                "device": state.get("device"),
                "locale": state.get("locale"),
                "locales": state.get("locales"),
                "scene": state.get("scene"),
                "slidesByDevice": summary_decks,
            },
            indent=2,
        )

    def update_deck_slides(
        device: str,
        slides_json: str,
        app_name: str = "",
        theme_id: str = "",
        connected_canvas: bool | None = None,
        sync_app_id: str = "",
    ) -> str:
        """Update a device deck in `template/app-store-screenshots.json` atomically and validate it.

        Args:
            device: Target device deck key (e.g. "iphone", "android", "ipad", "mac").
            slides_json: JSON array string of slide objects to set for `device`.
            app_name: Optional new `appName` to set at deck root.
            theme_id: Optional new `themeId` to set at deck root.
            connected_canvas: Optional boolean to toggle `connectedCanvas`.
            sync_app_id: Optional project id under `projects/<sync_app_id>/` to keep synced.
        """
        if device not in VALID_DEVICE_KEYS:
            return json.dumps(
                {"ok": False, "error": f"Unsupported device key '{device}'."},
                indent=2,
            )

        try:
            parsed_slides = json.loads(slides_json)
        except json.JSONDecodeError as exc:
            return json.dumps({"ok": False, "error": f"Invalid slides_json: {exc}"}, indent=2)

        if not isinstance(parsed_slides, list) or not parsed_slides:
            return json.dumps(
                {"ok": False, "error": "slides_json must decode to a non-empty JSON array."},
                indent=2,
            )

        target = _resolve_deck_path()
        if not target.is_file():
            return json.dumps({"ok": False, "error": f"Deck file missing: {target}"}, indent=2)

        state = json.loads(target.read_text(encoding="utf-8"))
        if app_name.strip():
            state["appName"] = app_name.strip()
        if theme_id.strip():
            state["themeId"] = theme_id.strip()
        if connected_canvas is not None:
            state["connectedCanvas"] = connected_canvas

        slides_by_device = state.setdefault("slidesByDevice", {})
        slides_by_device[device] = parsed_slides

        report = validate_deck_dict(repo_root, state)
        if not report.valid:
            return json.dumps(
                {
                    "ok": False,
                    "error": "Validation failed; deck file was not modified.",
                    "validation": report.model_dump(),
                },
                indent=2,
            )

        _atomic_write_json(target, state)

        synced_path: str | None = None
        if sync_app_id.strip():
            clean_id = sanitize_app_id(sync_app_id)
            proj_json = ensure_within_workspace(
                repo_root, repo_root / "projects" / clean_id / "app-store-screenshots.json"
            )
            proj_json.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target, proj_json)
            synced_path = str(proj_json)

        return json.dumps(
            {
                "ok": True,
                "updatedPath": str(target),
                "syncedProjectPath": synced_path,
                "validation": report.model_dump(),
            },
            indent=2,
        )

    def generate_deck_from_captures(
        app_id: str,
        app_name: str,
        theme_preset: str = "clean-light",
        accent_color: str = "#4F46E5",
        use_vision_copywriter: bool = True,
    ) -> str:
        """Build `template/app-store-screenshots.json` from captured slides in `projects/<app_id>/screenshots/`.

        Args:
            app_id: Project folder name under `projects/<app_id>/`.
            app_name: Display name of the mobile application.
            theme_preset: Initial theme preset slug (e.g. "clean-light", "swiss-grid-bold").
            accent_color: Hex accent color (e.g. "#4F46E5").
            use_vision_copywriter: Run `vision-copywriter.ts` (uses Vision API if configured, else offline UI XML engine).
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
            'import * as fs from "fs";\n'
            'import * as path from "path";\n'
            'import { generateVisionMarketingCopy } from "./scripts/vision-copywriter.js";\n'
            'import { buildAppStoreScreenshotsJson } from "./scripts/generate-project-state.js";\n'
            'import { applyAutoThemeToProject } from "./scripts/auto-theme-detector.js";\n'
            "const appId = process.env.TARGET_APP_ID!;\n"
            "const appName = process.env.TARGET_APP_NAME!;\n"
            "const themePreset = process.env.THEME_PRESET!;\n"
            "const accentColor = process.env.ACCENT_COLOR!;\n"
            'const useVision = process.env.USE_VISION === "1";\n'
            "const projectDir = process.env.PROJECT_DIR!;\n"
            "const shotsDir = path.join(projectDir, 'screenshots');\n"
            "const templateDir = process.env.TEMPLATE_DIR!;\n"
            "const files = fs.readdirSync(shotsDir)\n"
            "  .filter((f) => /^slide-\\d+\\.png$/.test(f))\n"
            '  .sort((a, b) => parseInt(a.replace(/[^\\d]/g, ""), 10) - parseInt(b.replace(/[^\\d]/g, ""), 10));\n'
            "if (files.length === 0) {\n"
            '  console.log(JSON.stringify({ ok: false, error: "No slide-N.png captures found." }));\n'
            "  process.exit(0);\n"
            "}\n"
            "const cfgPath = path.join(projectDir, 'pipeline.config.json');\n"
            "let cfg: any = { app: { appId, platform: 'android' }, marketing: { appName, themePreset, accentColor }, captureGoals: [] };\n"
            "if (fs.existsSync(cfgPath)) {\n"
            "  try { cfg = { ...cfg, ...JSON.parse(fs.readFileSync(cfgPath, 'utf-8')) }; } catch {}\n"
            "}\n"
            "cfg.marketing = { ...(cfg.marketing || {}), appName, themePreset, accentColor };\n"
            "const slides = useVision\n"
            "  ? await generateVisionMarketingCopy(files, shotsDir, cfg)\n"
            "  : files.map((file, idx) => ({\n"
            "      id: `slide_${idx + 1}`,\n"
            "      order: idx,\n"
            "      screenshotFileName: file,\n"
            "      topLabel: `FEATURE ${idx + 1}`,\n"
            "      headline: `Discover\\n${appName}`,\n"
            "      subtext: '',\n"
            "      layoutVariant: idx === 0 ? 'hero' : 'device-bottom',\n"
            "    }));\n"
            "buildAppStoreScreenshotsJson(appName, themePreset, accentColor, slides, appId);\n"
            "let palette = null;\n"
            "try { palette = await applyAutoThemeToProject(projectDir, templateDir); } catch {}\n"
            "const templateJson = path.join(templateDir, 'app-store-screenshots.json');\n"
            "const projectJson = path.join(projectDir, 'app-store-screenshots.json');\n"
            "if (fs.existsSync(templateJson)) fs.copyFileSync(templateJson, projectJson);\n"
            "console.log(JSON.stringify({ ok: true, slideCount: slides.length, themeId: palette?.themeId || themePreset, projectJson }));\n"
        )

        res = run_inline_tsx(
            repo_root,
            ts_code,
            env_extra={
                "TARGET_APP_ID": clean_id,
                "TARGET_APP_NAME": app_name.strip() or clean_id,
                "THEME_PRESET": theme_preset.strip() or "clean-light",
                "ACCENT_COLOR": accent_color.strip() or "#4F46E5",
                "USE_VISION": "1" if use_vision_copywriter else "0",
                "PROJECT_DIR": str(project_dir),
                "TEMPLATE_DIR": str(repo_root / "template"),
            },
            timeout=120,
        )
        if not res["ok"]:
            return json.dumps({"ok": False, "error": res["stderr"] or res["stdout"]}, indent=2)

        for line in reversed(res["stdout"].splitlines()):
            s = line.strip()
            if s.startswith("{"):
                return s
        return json.dumps({"ok": True, "stdout": res["stdout"]}, indent=2)

    def validate_deck_integrity(deck_path: str = "") -> str:
        """Validate `template/app-store-screenshots.json` (or a given deck path) against editor rules.

        Args:
            deck_path: Optional workspace-relative or absolute path to an `app-store-screenshots.json` file.
        """
        target = _resolve_deck_path(deck_path=deck_path)
        if not target.is_file():
            report = DeckValidationReport(
                valid=False,
                issues=[
                    DeckValidationIssue(
                        severity="error",
                        message=f"Deck JSON file does not exist: {target}",
                    )
                ],
            )
            return report.model_dump_json(indent=2)

        try:
            state = json.loads(target.read_text(encoding="utf-8"))
        except Exception as exc:
            report = DeckValidationReport(
                valid=False,
                issues=[
                    DeckValidationIssue(
                        severity="error",
                        message=f"Failed to parse JSON in {target}: {exc}",
                    )
                ],
            )
            return report.model_dump_json(indent=2)

        report = validate_deck_dict(repo_root, state)
        return report.model_dump_json(indent=2)

    return [
        inspect_deck_state,
        update_deck_slides,
        generate_deck_from_captures,
        validate_deck_integrity,
    ]
