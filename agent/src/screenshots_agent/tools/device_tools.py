"""Device discovery, app launch, and screen capture tools."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Callable

from ._runner import ensure_within_workspace, run_inline_tsx, sanitize_app_id


def _extract_last_json(stdout: str) -> object:
    for line in reversed(stdout.splitlines()):
        stripped = line.strip()
        if stripped.startswith("{") or stripped.startswith("["):
            return json.loads(stripped)
    raise ValueError("No JSON payload found in command output.")


def create_device_tools(repo_root: Path) -> list[Callable]:
    """Create device discovery, launch, and capture tools bound to `repo_root`."""

    def list_connected_devices() -> str:
        """List all connected Android devices/emulators and iOS simulators/devices."""
        ts_code = (
            'import { detectAllConnectedDevices } from "./scripts/device-detector.js";\n'
            "const devices = detectAllConnectedDevices();\n"
            "console.log(JSON.stringify({ count: devices.length, devices }));\n"
        )
        res = run_inline_tsx(repo_root, ts_code, timeout=30)
        if not res["ok"]:
            return json.dumps(
                {"ok": False, "error": res["stderr"] or res["stdout"], "devices": []},
                indent=2,
            )
        try:
            payload = _extract_last_json(res["stdout"])
            if isinstance(payload, dict):
                payload["ok"] = True
            return json.dumps(payload, indent=2)
        except Exception as exc:
            return json.dumps(
                {"ok": False, "error": f"Failed to parse device list: {exc}", "raw": res["stdout"]},
                indent=2,
            )

    def launch_mobile_app(app_id: str, platform: str = "android") -> str:
        """Launch a mobile app on the default connected device or simulator.

        Args:
            app_id: Android package name (e.g. "com.example.app") or iOS bundle ID.
            platform: Target platform, "android" or "ios".
        """
        clean_id = sanitize_app_id(app_id)
        plat = platform.strip().lower()
        if plat not in {"android", "ios"}:
            return json.dumps({"ok": False, "error": "platform must be 'android' or 'ios'."}, indent=2)

        ts_code = (
            'import { getDefaultDevice, launchDeviceApp } from "./scripts/device-detector.js";\n'
            "const appId = process.env.TARGET_APP_ID!;\n"
            'const platform = process.env.TARGET_PLATFORM as "android" | "ios";\n'
            "const device = getDefaultDevice(platform);\n"
            "if (!device) {\n"
            '  console.log(JSON.stringify({ ok: false, error: `No connected ${platform} device found.` }));\n'
            "  process.exit(0);\n"
            "}\n"
            "const launched = launchDeviceApp(device, appId);\n"
            "console.log(JSON.stringify({ ok: launched, device, appId }));\n"
        )
        res = run_inline_tsx(
            repo_root,
            ts_code,
            env_extra={"TARGET_APP_ID": clean_id, "TARGET_PLATFORM": plat},
            timeout=30,
        )
        if not res["ok"]:
            return json.dumps({"ok": False, "error": res["stderr"] or res["stdout"]}, indent=2)
        try:
            return json.dumps(_extract_last_json(res["stdout"]), indent=2)
        except Exception as exc:
            return json.dumps({"ok": False, "error": str(exc), "raw": res["stdout"]}, indent=2)

    def capture_device_screen(
        app_id: str,
        slide_index: int,
        platform: str = "android",
        sanitize: bool = True,
    ) -> str:
        """Capture a screenshot from the connected device and optionally sanitize it for iOS and Android.

        Args:
            app_id: Project / package identifier under `projects/<app_id>/`.
            slide_index: 1-based slide number (e.g. 1 -> `slide-1.png`).
            platform: Source device platform ("android" or "ios").
            sanitize: Whether to generate `-ios.png` and `-android.png` variants and copy them to `template/public/screenshots/`.
        """
        if slide_index < 1 or slide_index > 20:
            return json.dumps({"ok": False, "error": "slide_index must be between 1 and 20."}, indent=2)

        clean_id = sanitize_app_id(app_id)
        plat = platform.strip().lower()
        if plat not in {"android", "ios"}:
            return json.dumps({"ok": False, "error": "platform must be 'android' or 'ios'."}, indent=2)

        project_shots = ensure_within_workspace(
            repo_root, repo_root / "projects" / clean_id / "screenshots"
        )
        project_shots.mkdir(parents=True, exist_ok=True)
        raw_path = project_shots / f"slide-{slide_index}.png"

        ts_code = (
            'import { getDefaultDevice, captureDeviceScreenshot } from "./scripts/device-detector.js";\n'
            'import { processScreenshotCrossPlatform } from "./scripts/system-bar-cropper.js";\n'
            "const dest = process.env.DEST_RAW!;\n"
            'const platform = process.env.TARGET_PLATFORM as "android" | "ios";\n'
            'const sanitize = process.env.DO_SANITIZE === "1";\n'
            "const device = getDefaultDevice(platform);\n"
            "if (!device) {\n"
            '  console.log(JSON.stringify({ ok: false, error: `No connected ${platform} device found.` }));\n'
            "  process.exit(0);\n"
            "}\n"
            "const captured = await captureDeviceScreenshot(device, dest);\n"
            "if (!captured) {\n"
            '  console.log(JSON.stringify({ ok: false, device, error: "Screen capture failed or produced an empty file." }));\n'
            "  process.exit(0);\n"
            "}\n"
            "let variants = null;\n"
            "if (sanitize) {\n"
            "  variants = await processScreenshotCrossPlatform(\n"
            "    dest,\n"
            "    process.env.DEST_IOS!,\n"
            "    process.env.DEST_ANDROID!,\n"
            "    platform\n"
            "  );\n"
            "}\n"
            "console.log(JSON.stringify({ ok: true, device, rawPath: dest, variants }));\n"
        )

        ios_path = project_shots / f"slide-{slide_index}-ios.png"
        android_path = project_shots / f"slide-{slide_index}-android.png"
        res = run_inline_tsx(
            repo_root,
            ts_code,
            env_extra={
                "DEST_RAW": str(raw_path),
                "DEST_IOS": str(ios_path),
                "DEST_ANDROID": str(android_path),
                "TARGET_PLATFORM": plat,
                "DO_SANITIZE": "1" if sanitize else "0",
            },
            timeout=60,
        )
        if not res["ok"]:
            return json.dumps({"ok": False, "error": res["stderr"] or res["stdout"]}, indent=2)

        try:
            payload = _extract_last_json(res["stdout"])
        except Exception as exc:
            return json.dumps({"ok": False, "error": str(exc), "raw": res["stdout"]}, indent=2)

        if isinstance(payload, dict) and payload.get("ok") and sanitize:
            template_shots = ensure_within_workspace(
                repo_root, repo_root / "template" / "public" / "screenshots"
            )
            template_shots.mkdir(parents=True, exist_ok=True)
            copied: list[str] = []
            for src in (raw_path, ios_path, android_path):
                if src.is_file():
                    dst = template_shots / src.name
                    shutil.copy2(src, dst)
                    copied.append(str(dst))
            payload["templateScreenshots"] = copied

        return json.dumps(payload, indent=2)

    return [list_connected_devices, launch_mobile_app, capture_device_screen]
