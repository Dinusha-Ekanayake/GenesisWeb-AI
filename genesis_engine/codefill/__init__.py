"""AI code fill: lets a language model write the content of placeholder pages and components.

Off by default. It runs only when a generation asks for it (or GENESIS_CODE_FILL=1)
and OPENAI_API_KEY is set, because every call costs money on the key owner's account.
"""

from .models import CodeFillResult, FillTask, RejectedFile
from .targets import find_targets, PAGE_MARKER, COMPONENT_MARKER
from .safety import check_fill
from .fill import (
    CodeFillAgent,
    CodeFillStep,
    OpenAICodeFillAgent,
    build_code_fill_agent_from_env,
    code_fill_requested_by_env,
    restore_files,
)

__all__ = [
    "CodeFillResult", "FillTask", "RejectedFile",
    "find_targets", "PAGE_MARKER", "COMPONENT_MARKER",
    "check_fill",
    "CodeFillAgent", "CodeFillStep", "OpenAICodeFillAgent",
    "build_code_fill_agent_from_env", "code_fill_requested_by_env", "restore_files",
]
