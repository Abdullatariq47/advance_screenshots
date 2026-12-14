"""Google Antigravity SDK agent package for App Store & Google Play screenshots."""

from .factory import build_agent_config
from .runner import ScreenshotAgentRunner, TurnResult
from .schemas import (
    DeckCopyPlan,
    DeckValidationIssue,
    DeckValidationReport,
    PipelineRunSummary,
    SlideCopyProposal,
)
from .settings import AgentSettings, BackendType, ExecutionMode

__all__ = [
    "AgentSettings",
    "BackendType",
    "DeckCopyPlan",
    "DeckValidationIssue",
    "DeckValidationReport",
    "ExecutionMode",
    "PipelineRunSummary",
    "ScreenshotAgentRunner",
    "SlideCopyProposal",
    "TurnResult",
    "build_agent_config",
]

__version__ = "1.0.0"
