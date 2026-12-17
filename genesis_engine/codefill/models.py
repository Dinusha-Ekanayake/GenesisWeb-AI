from typing import Dict, List, Optional

from pydantic import BaseModel, Field


class FillTask(BaseModel):
    """One placeholder file for the model to write."""

    path: str                      # workspace-relative, e.g. frontend/app/dashboard/page.tsx
    kind: str                      # "page" or "component"
    name: str                      # e.g. "Dashboard" or "StatsCard"
    route: Optional[str] = None    # pages only, e.g. "/dashboard"
    current: str                   # the placeholder the generator wrote
    context: Dict[str, str] = Field(default_factory=dict)


class RejectedFile(BaseModel):
    path: str
    reason: str


class CodeFillResult(BaseModel):
    """What the code fill step did. Stored in the planning report and artifacts/code_fill.json.

    status:
      skipped      asked for, but no agent could be built (for example no API key)
      applied      every target was written
      partial      some targets were written, some were rejected
      failed       nothing usable came back
      rolled_back  files were written but the build failed with them, so they were removed
      no_targets   the app has no placeholder pages or components to fill
    """

    status: str
    agent: Optional[str] = None
    model: Optional[str] = None
    targets: List[str] = Field(default_factory=list)
    files_written: List[str] = Field(default_factory=list)
    files_rejected: List[RejectedFile] = Field(default_factory=list)
    note: str = ""
