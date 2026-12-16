"""Repair loop: hands failing build checks to a repair agent and re-verifies.

The loop is opt-in. Without an agent it does nothing, so generation stays
deterministic and never spends API credit. An agent may only rewrite files that
generation already produced, inside backend/ or frontend/, and never the
generated tests, so a repair can't pass by weakening the checks. If the build
still fails after the last attempt, every change is rolled back.
"""

import json
import os
from pathlib import Path
from typing import Dict, List, Optional, Protocol, Tuple

from .build_verifier import BuildVerifier
from .models import CheckStatus, RepairAttempt, VerificationResult

EDITABLE_SUFFIXES = {".py", ".ts", ".tsx", ".css", ".json", ".js"}
EDITABLE_ROOTS = ("backend/", "frontend/")
PROTECTED_PARTS = ("backend/tests/", "backend/pytest.ini", "backend/requirements-dev.txt")
MAX_CONTEXT_FILES = 20
MAX_CONTEXT_CHARS = 60_000
MAX_FILE_CHARS = 40_000


class RepairAgent(Protocol):
    name: str

    def propose(self, result: VerificationResult, files: Dict[str, str]) -> Dict[str, str]:
        """Returns {workspace-relative path: full new content} for the files to change."""
        ...


def is_editable(rel_path: str) -> bool:
    rel = rel_path.replace("\\", "/").lstrip("/")
    if ".." in Path(rel).parts:
        return False
    if not rel.startswith(EDITABLE_ROOTS):
        return False
    if any(rel.startswith(p) for p in PROTECTED_PARTS):
        return False
    return Path(rel).suffix in EDITABLE_SUFFIXES


def _context_files(project_dir: Path, result: VerificationResult) -> Dict[str, str]:
    wanted: List[str] = []
    for check in result.failed_checks:
        wanted.extend(f for f in check.files if f not in wanted)
        if not check.files:
            root = "backend/app" if check.name.startswith("backend") else "frontend"
            pattern = "*.py" if check.name.startswith("backend") else "*.tsx"
            wanted.extend(
                p.relative_to(project_dir).as_posix()
                for p in sorted((project_dir / root).rglob(pattern))
                if "node_modules" not in p.parts and p.relative_to(project_dir).as_posix() not in wanted
            )
    files: Dict[str, str] = {}
    total = 0
    for rel in wanted:
        if len(files) >= MAX_CONTEXT_FILES or not is_editable(rel):
            continue
        path = project_dir / rel
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        if total + len(text) > MAX_CONTEXT_CHARS:
            break
        files[rel] = text
        total += len(text)
    return files


class RepairLoop:
    def __init__(self, verifier: BuildVerifier, agent: Optional[RepairAgent], max_attempts: int = 2):
        self.verifier = verifier
        self.agent = agent
        self.max_attempts = max(0, max_attempts)

    def run(self, project_dir: Path, result: VerificationResult) -> VerificationResult:
        project_dir = Path(project_dir)
        if result.status != CheckStatus.FAILED:
            return result
        if self.agent is None or self.max_attempts == 0:
            result.note = "Build checks failed. No repair agent is configured."
            return result

        originals: Dict[str, str] = {}
        repairs: List[RepairAttempt] = []
        current = result
        for attempt in range(1, self.max_attempts + 1):
            context = _context_files(project_dir, current)
            try:
                proposal = self.agent.propose(current, context) or {}
            except Exception as exc:  # an agent failure must not break generation
                repairs.append(RepairAttempt(attempt=attempt, agent=self.agent.name,
                                             status_after=CheckStatus.FAILED,
                                             note=f"Repair agent error: {type(exc).__name__}: {exc}"[:500]))
                break
            changed, rejected = self._apply(project_dir, proposal, originals)
            if not changed:
                repairs.append(RepairAttempt(attempt=attempt, agent=self.agent.name, rejected_files=rejected,
                                             status_after=CheckStatus.FAILED,
                                             note="The agent proposed no usable change."))
                break
            current = self.verifier.verify(project_dir)
            repairs.append(RepairAttempt(attempt=attempt, agent=self.agent.name, files_changed=changed,
                                         rejected_files=rejected, status_after=current.status))
            if current.status != CheckStatus.FAILED:
                current.repairs = repairs
                current.repaired = True
                current.note = f"Repaired after {attempt} attempt(s)."
                return current

        self._rollback(project_dir, originals)
        result.repairs = repairs
        result.note = "Repair did not fix the build; generated files were restored."
        return result

    @staticmethod
    def _apply(project_dir: Path, proposal: Dict[str, str], originals: Dict[str, str]) -> Tuple[List[str], List[str]]:
        changed: List[str] = []
        rejected: List[str] = []
        for raw_path, content in sorted(proposal.items()):
            rel = str(raw_path).replace("\\", "/").lstrip("/")
            path = project_dir / rel
            if (not is_editable(rel) or not path.is_file() or not isinstance(content, str)
                    or len(content) > MAX_FILE_CHARS
                    or project_dir.resolve() not in path.resolve().parents):
                rejected.append(rel)
                continue
            old = path.read_text(encoding="utf-8")
            if old == content:
                continue
            originals.setdefault(rel, old)
            with open(path, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(content)
            changed.append(rel)
        return changed, rejected

    @staticmethod
    def _rollback(project_dir: Path, originals: Dict[str, str]) -> None:
        for rel, text in originals.items():
            with open(project_dir / rel, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(text)


class OpenAIRepairAgent:
    """Asks an OpenAI chat model for whole-file fixes. Used only when explicitly enabled."""

    name = "openai"

    def __init__(self, model: Optional[str] = None):
        from langchain_openai import ChatOpenAI  # imported lazily: optional dependency

        kwargs = {"model": model or os.environ.get("GENESIS_REPAIR_MODEL", "gpt-4o-mini"), "temperature": 0}
        if os.environ.get("OPENAI_BASE_URL"):
            kwargs["base_url"] = os.environ["OPENAI_BASE_URL"]
        self._llm = ChatOpenAI(**kwargs)

    def propose(self, result: VerificationResult, files: Dict[str, str]) -> Dict[str, str]:
        failures = "\n\n".join(f"[{c.name}] {c.detail}\n{c.log}" for c in result.failed_checks)
        sources = "\n\n".join(f"=== {path} ===\n{text}" for path, text in files.items())
        prompt = (
            "You fix build failures in a generated FastAPI + Next.js project.\n"
            "Return only JSON of the form {\"files\": {\"<path>\": \"<full new file content>\"}}.\n"
            "Change as little as possible, only files listed below, and never the tests.\n\n"
            f"Failures:\n{failures}\n\nFiles:\n{sources}"
        )
        reply = self._llm.invoke(prompt)
        text = getattr(reply, "content", str(reply)).strip()
        if text.startswith("```"):
            text = text.strip("`")
            text = text[text.find("{"):]
        data = json.loads(text)
        return data.get("files", {}) if isinstance(data, dict) else {}


def build_repair_agent_from_env() -> Optional[RepairAgent]:
    """Returns the LLM repair agent only when GENESIS_REPAIR_WITH_LLM=1 and OPENAI_API_KEY are both set.

    An API key on its own is not enough, so a key that is present for planning
    never gets spent on repairs by surprise.
    """
    flag = os.environ.get("GENESIS_REPAIR_WITH_LLM", "0").strip().lower() in {"1", "true", "yes", "on"}
    if not flag or not os.environ.get("OPENAI_API_KEY"):
        return None
    try:
        return OpenAIRepairAgent()
    except Exception:
        return None
