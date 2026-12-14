"""Tests for custom tools: styles, deck inspection/validation/updates, and runner guards."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from screenshots_agent.tools._runner import ensure_within_workspace, sanitize_app_id
from screenshots_agent.tools.deck_tools import create_deck_tools, validate_deck_dict
from screenshots_agent.tools.editor_tools import create_editor_tools
from screenshots_agent.tools.media_tools import create_media_tools

REPO_ROOT = Path(__file__).resolve().parents[2]


def _tool_map(tools):
    return {fn.__name__: fn for fn in tools}


def test_list_available_styles_finds_repo_specs() -> None:
    tools = _tool_map(create_editor_tools(REPO_ROOT))
    payload = json.loads(tools["list_available_styles"]())
    assert payload["ok"] is True
    assert payload["count"] >= 10
    slugs = {s["slug"] for s in payload["styles"]}
    assert "swiss-grid-bold" in slugs


def test_inspect_and_validate_repo_template_deck() -> None:
    tools = _tool_map(create_deck_tools(REPO_ROOT))
    inspected = json.loads(tools["inspect_deck_state"]())
    assert inspected["ok"] is True
    assert inspected["schemaVersion"] in (2, 3)
    assert "iphone" in inspected["slidesByDevice"]

    validated = json.loads(tools["validate_deck_integrity"]())
    assert validated["valid"] is True


def test_validate_deck_catches_errors_and_warnings() -> None:
    bad_state = {
        "schemaVersion": 1,
        "locales": ["en", "invalid locale!"],
        "locale": "fr",
        "slidesByDevice": {
            "iphone": [
                {
                    "id": "dup",
                    "layout": "hero",
                    "headline": {"en": "One"},
                    "screenshot": "/screenshots/does-not-exist-xyz.png",
                },
                {
                    "id": "dup",
                    "layout": "hero",
                    "headline": {"en": "Two"},
                },
                {
                    "id": "third",
                    "layout": "hero",
                    "headline": {"en": "This headline has way more than ten words so it warns"},
                },
            ]
        },
    }
    report = validate_deck_dict(REPO_ROOT, bad_state)
    assert report.valid is False
    messages = "\n".join(issue.message for issue in report.issues)
    assert "schemaVersion" in messages
    assert "Duplicate slide id" in messages
    assert "Invalid locale code" in messages
    assert "Consecutive slides share layout" in messages


def test_update_deck_slides_on_isolated_workspace(tmp_path: Path) -> None:
    fake_repo = tmp_path / "repo"
    (fake_repo / "template" / "public" / "screenshots").mkdir(parents=True)
    (fake_repo / "projects" / "com.demo.app").mkdir(parents=True)
    shutil.copy2(
        REPO_ROOT / "template" / "app-store-screenshots.json",
        fake_repo / "template" / "app-store-screenshots.json",
    )

    tools = _tool_map(create_deck_tools(fake_repo))
    new_slides = [
        {
            "id": "s_1",
            "layout": "hero",
            "label": {"en": "HERO"},
            "headline": {"en": "Ship faster\nwith clarity."},
            "screenshot": "",
        },
        {
            "id": "s_2",
            "layout": "device-bottom",
            "label": {"en": "SPEED"},
            "headline": {"en": "Zero clutter."},
            "screenshot": "",
            "inverted": True,
        },
    ]
    res = json.loads(
        tools["update_deck_slides"](
            device="iphone",
            slides_json=json.dumps(new_slides),
            app_name="Demo App",
            theme_id="swiss-grid-bold",
            connected_canvas=True,
            sync_app_id="com.demo.app",
        )
    )
    assert res["ok"] is True
    assert res["validation"]["valid"] is True
    assert (fake_repo / "projects" / "com.demo.app" / "app-store-screenshots.json").is_file()

    # Invalid update must not overwrite existing deck
    bad_res = json.loads(
        tools["update_deck_slides"](
            device="iphone",
            slides_json=json.dumps([{"id": "", "layout": "unknown"}]),
        )
    )
    assert bad_res["ok"] is False
    persisted = json.loads(
        (fake_repo / "template" / "app-store-screenshots.json").read_text(encoding="utf-8")
    )
    assert persisted["appName"] == "Demo App"


def test_list_project_screenshots_and_workspace_guard(tmp_path: Path) -> None:
    tools = _tool_map(create_media_tools(REPO_ROOT))
    listed = json.loads(tools["list_project_screenshots"]())
    assert listed["ok"] is True
    assert isinstance(listed["projects"], list)

    with pytest.raises(ValueError):
        ensure_within_workspace(REPO_ROOT, REPO_ROOT.parent / "outside.txt")
    with pytest.raises(ValueError):
        sanitize_app_id("../escape")
