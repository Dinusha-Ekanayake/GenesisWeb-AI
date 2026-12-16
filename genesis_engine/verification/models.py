from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field


class CheckStatus(str, Enum):
    PASSED = "PASSED"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"


class VerificationCheck(BaseModel):
    """Outcome of one build check (compile, tests, frontend syntax, frontend build)."""

    name: str
    status: CheckStatus
    detail: str = ""
    # Tail of the tool output, kept short so the planning report stays readable.
    log: str = ""
    # Workspace-relative files the check blamed, used by the repair loop.
    files: List[str] = Field(default_factory=list)
    duration_ms: int = 0


class RepairAttempt(BaseModel):
    attempt: int
    agent: str
    files_changed: List[str] = Field(default_factory=list)
    rejected_files: List[str] = Field(default_factory=list)
    status_after: CheckStatus
    note: str = ""


class VerificationResult(BaseModel):
    status: CheckStatus
    checks: List[VerificationCheck] = Field(default_factory=list)
    repairs: List[RepairAttempt] = Field(default_factory=list)
    repaired: bool = False
    note: Optional[str] = None

    @property
    def failed_checks(self) -> List[VerificationCheck]:
        return [c for c in self.checks if c.status == CheckStatus.FAILED]

    @staticmethod
    def combine(checks: List[VerificationCheck]) -> CheckStatus:
        if any(c.status == CheckStatus.FAILED for c in checks):
            return CheckStatus.FAILED
        if any(c.status == CheckStatus.PASSED for c in checks):
            return CheckStatus.PASSED
        return CheckStatus.SKIPPED

    def manifest_build_status(self) -> str:
        """Maps the verification outcome onto the deployment manifest's build_status."""
        return {
            CheckStatus.PASSED: "SUCCESS",
            CheckStatus.FAILED: "FAILED",
            CheckStatus.SKIPPED: "UNVERIFIED",
        }[self.status]
