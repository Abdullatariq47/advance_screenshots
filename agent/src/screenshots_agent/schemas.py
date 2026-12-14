"""Pydantic schemas for structured agent outputs and validation reports."""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field


SlideLayoutType = Literal[
    "hero",
    "device-bottom",
    "device-top",
    "two-devices",
    "no-device",
    "split-landscape",
    "feature-graphic",
]


class SlideCopyProposal(BaseModel):
    """Structured App Store / Google Play slide copy and layout proposal."""

    slide_index: int = Field(ge=1, description="1-based slide index.")
    top_label: str = Field(
        min_length=1,
        max_length=32,
        description="Short uppercase eyebrow label (1-3 words).",
    )
    headline: str = Field(
        min_length=2,
        max_length=90,
        description="Benefit-driven headline with intentional newline breaks (3-5 words per line).",
    )
    subtext: str = Field(
        default="",
        max_length=140,
        description="Optional concise supporting line.",
    )
    layout: SlideLayoutType = Field(
        default="device-bottom",
        description="Visual layout template for this slide.",
    )
    inverted: bool = Field(
        default=False,
        description="Use dark/inverted contrast surface for visual rhythm.",
    )
    emphasis_word: Optional[str] = Field(
        default=None,
        description="Single emphasis word inside the headline.",
    )
    callout_focus_x: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    callout_focus_y: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    callout_zoom: Optional[float] = Field(default=None, ge=1.5, le=5.0)


class DeckCopyPlan(BaseModel):
    """Structured copy and art-direction plan across an entire screenshot deck."""

    app_name: str = Field(min_length=1)
    theme_id: str = Field(min_length=1)
    narrative_arc: str = Field(
        description="Short summary of the story from Hero slide to Closer slide."
    )
    slides: list[SlideCopyProposal] = Field(min_length=1)
    cross_screen_pair: Optional[tuple[int, int]] = Field(
        default=None,
        description="Optional adjacent 1-based slide indices sharing a cross-screen visual.",
    )


class DeckValidationIssue(BaseModel):
    """Single validation finding for a screenshot deck JSON file."""

    severity: Literal["error", "warning"]
    device: str = ""
    slide_id: str = ""
    message: str


class DeckValidationReport(BaseModel):
    """Full validation report for `app-store-screenshots.json`."""

    valid: bool
    schema_version: Optional[int] = None
    app_name: str = ""
    theme_id: str = ""
    connected_canvas: bool = False
    device_counts: dict[str, int] = Field(default_factory=dict)
    issues: list[DeckValidationIssue] = Field(default_factory=list)


class PipelineRunSummary(BaseModel):
    """Final machine-readable summary emitted after an autonomous pipeline run."""

    app_id: str
    app_name: str
    screenshots_captured: int = Field(ge=0)
    theme_id: str
    editor_url: str
    deck_valid: bool
    next_steps: list[str] = Field(default_factory=list)
