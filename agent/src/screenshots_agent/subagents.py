"""Specialized subagent definitions for multi-agent orchestration."""

from __future__ import annotations

from google.antigravity import types

from .personas import (
    COPYWRITER_STYLIST_PROMPT,
    DECK_VERIFIER_PROMPT,
    MOBILE_CAPTURER_PROMPT,
)
from .settings import AgentSettings


def build_subagents(settings: AgentSettings) -> list[types.SubagentConfig]:
    """Construct specialized subagents for hosted backends."""
    if not settings.enable_subagents or settings.backend not in ("gemini", "vertex"):
        return []

    inherit_skills = types.SubagentInheritSkillsConfig()

    mobile_capturer = types.SubagentConfig(
        name="mobile_capturer",
        description=(
            "Inspects connected Android/iOS devices, launches target mobile apps, "
            "navigates UI flows, and captures clean screenshots."
        ),
        system_instructions=MOBILE_CAPTURER_PROMPT,
        skills_config=inherit_skills,
        capabilities=types.SubagentCapabilities(
            agent_behavior=types.AgentBehavior.AUTONOMOUS,
            enabled_tools=[
                types.BuiltinTools.LIST_DIR,
                types.BuiltinTools.FIND_FILE,
                types.BuiltinTools.VIEW_FILE,
            ],
        ),
    )

    copywriter_stylist = types.SubagentConfig(
        name="copywriter_stylist",
        description=(
            "Reads `copy-ideas.md` and `style-prompts/*.md` to craft high-converting "
            "App Store headlines, narrative arcs, and matching style presets."
        ),
        system_instructions=COPYWRITER_STYLIST_PROMPT,
        skills_config=inherit_skills,
        capabilities=types.SubagentCapabilities(
            agent_behavior=types.AgentBehavior.AUTONOMOUS,
            enabled_tools=[
                types.BuiltinTools.LIST_DIR,
                types.BuiltinTools.FIND_FILE,
                types.BuiltinTools.SEARCH_DIR,
                types.BuiltinTools.VIEW_FILE,
            ],
        ),
    )

    deck_verifier = types.SubagentConfig(
        name="deck_verifier",
        description=(
            "Performs a read-only QA audit of `template/app-store-screenshots.json` "
            "and screenshot assets under `template/public/screenshots/`."
        ),
        system_instructions=DECK_VERIFIER_PROMPT,
        skills_config=inherit_skills,
        capabilities=types.SubagentCapabilities(
            agent_behavior=types.AgentBehavior.AUTONOMOUS,
            enabled_tools=[
                types.BuiltinTools.LIST_DIR,
                types.BuiltinTools.FIND_FILE,
                types.BuiltinTools.VIEW_FILE,
            ],
        ),
    )

    return [mobile_capturer, copywriter_stylist, deck_verifier]
