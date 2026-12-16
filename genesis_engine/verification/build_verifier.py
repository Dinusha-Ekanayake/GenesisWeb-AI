"""Builds and tests a generated project in a scratch copy of its workspace.

The checks run against a temporary copy so that compiled files, caches and
test databases never land in the workspace. The workspace hash that the
packager checks for tampering therefore stays exactly what generation wrote.
"""

import importlib.util
import os
import py_compile
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Callable, List, Optional

from ..plugins.validators.tsx_validator import TsxValidator
from .models import CheckStatus, VerificationCheck, VerificationResult

# Python packages the generated backend and its test suite import.
BACKEND_TEST_MODULES = ("fastapi", "sqlalchemy", "pydantic", "pytest", "httpx")

IGNORED_DIRS = {"artifacts", "node_modules", ".next", "__pycache__", ".pytest_cache", "dist"}

LOG_TAIL_CHARS = 4000


def verification_enabled() -> bool:
    """GENESIS_VERIFY_BUILD=0 turns verification off (for example on machines without the backend deps)."""
    return os.environ.get("GENESIS_VERIFY_BUILD", "1").strip().lower() not in {"0", "false", "no", "off"}


def frontend_build_enabled() -> bool:
    """The npm build takes minutes and needs network access, so it only runs when asked for."""
    return os.environ.get("GENESIS_VERIFY_FRONTEND", "0").strip().lower() in {"1", "true", "yes", "on"}


def _tail(text: str, limit: int = LOG_TAIL_CHARS) -> str:
    text = text or ""
    return text if len(text) <= limit else "..." + text[-limit:]


def _ms(start: float) -> int:
    return int((time.monotonic() - start) * 1000)


def _copy_ignore(_dir: str, names: List[str]) -> List[str]:
    return [n for n in names if n in IGNORED_DIRS or n.endswith(".pyc") or n.endswith(".db")]


class BuildVerifier:
    """Runs the build checks for one generated project.

    Checks, in order:
      backend_compile  every backend .py file byte-compiles
      backend_tests    the generated pytest suite passes (skipped when the deps are missing)
      frontend_syntax  every .tsx file has a default export and balanced brackets
      frontend_build   npm install && npm run build (only with GENESIS_VERIFY_FRONTEND=1)
    """

    def __init__(
        self,
        python_executable: Optional[str] = None,
        test_timeout_s: int = 300,
        build_timeout_s: int = 900,
        run_frontend_build: Optional[bool] = None,
        npm_executable: Optional[str] = None,
    ):
        self.python = python_executable or sys.executable
        self.test_timeout_s = test_timeout_s
        self.build_timeout_s = build_timeout_s
        self.run_frontend_build = frontend_build_enabled() if run_frontend_build is None else run_frontend_build
        self.npm = npm_executable or shutil.which("npm")

    # ------------------------------------------------------------------ public

    def verify(self, project_dir: Path) -> VerificationResult:
        project_dir = Path(project_dir)
        with tempfile.TemporaryDirectory(prefix="genesis_verify_") as tmp:
            work = Path(tmp) / "project"
            shutil.copytree(project_dir, work, ignore=_copy_ignore)
            checks = [
                self._backend_compile(work),
                self._backend_tests(work),
                self._frontend_syntax(work),
                self._frontend_build(work),
            ]
        return VerificationResult(status=VerificationResult.combine(checks), checks=checks)

    # ------------------------------------------------------------------ checks

    def _backend_compile(self, work: Path) -> VerificationCheck:
        start = time.monotonic()
        backend = work / "backend"
        if not backend.is_dir():
            return VerificationCheck(name="backend_compile", status=CheckStatus.SKIPPED,
                                     detail="No backend in this project.")
        errors: List[str] = []
        files: List[str] = []
        count = 0
        for path in sorted(backend.rglob("*.py")):
            count += 1
            try:
                py_compile.compile(str(path), cfile=str(path) + "c.tmp", doraise=True)
            except py_compile.PyCompileError as exc:
                rel = path.relative_to(work).as_posix()
                files.append(rel)
                errors.append(f"{rel}: {exc.msg}")
            finally:
                Path(str(path) + "c.tmp").unlink(missing_ok=True)
        if errors:
            return VerificationCheck(name="backend_compile", status=CheckStatus.FAILED,
                                     detail=f"{len(errors)} of {count} Python files failed to compile.",
                                     log=_tail("\n".join(errors)), files=files, duration_ms=_ms(start))
        return VerificationCheck(name="backend_compile", status=CheckStatus.PASSED,
                                 detail=f"{count} Python files compiled.", duration_ms=_ms(start))

    def _missing_test_modules(self) -> List[str]:
        if self.python == sys.executable:
            return [m for m in BACKEND_TEST_MODULES if importlib.util.find_spec(m) is None]
        probe = "import importlib.util,sys;print(','.join(m for m in sys.argv[1:] if importlib.util.find_spec(m) is None))"
        try:
            out = subprocess.run([self.python, "-c", probe, *BACKEND_TEST_MODULES],
                                 capture_output=True, text=True, timeout=60)
        except (OSError, subprocess.TimeoutExpired):
            return list(BACKEND_TEST_MODULES)
        return [m for m in out.stdout.strip().split(",") if m]

    def _backend_tests(self, work: Path) -> VerificationCheck:
        start = time.monotonic()
        backend = work / "backend"
        if not (backend / "tests").is_dir():
            return VerificationCheck(name="backend_tests", status=CheckStatus.SKIPPED,
                                     detail="No generated test suite.")
        missing = self._missing_test_modules()
        if missing:
            return VerificationCheck(name="backend_tests", status=CheckStatus.SKIPPED,
                                     detail="Python packages missing for the test run: " + ", ".join(missing))
        env = {k: v for k, v in os.environ.items() if not k.startswith("PYTEST_")}
        env.pop("DATABASE_URL", None)
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        try:
            proc = subprocess.run(
                [self.python, "-m", "pytest", "-q", "-p", "no:cacheprovider"],
                cwd=backend, capture_output=True, text=True, timeout=self.test_timeout_s, env=env,
            )
        except subprocess.TimeoutExpired:
            return VerificationCheck(name="backend_tests", status=CheckStatus.FAILED,
                                     detail=f"Test run timed out after {self.test_timeout_s}s.",
                                     duration_ms=_ms(start))
        output = (proc.stdout or "") + (proc.stderr or "")
        summary = next((line for line in reversed(output.strip().splitlines()) if line.strip()), "")
        if proc.returncode == 0:
            return VerificationCheck(name="backend_tests", status=CheckStatus.PASSED,
                                     detail=summary.strip("= "), duration_ms=_ms(start))
        return VerificationCheck(name="backend_tests", status=CheckStatus.FAILED,
                                 detail=summary.strip("= ") or f"pytest exited with {proc.returncode}",
                                 log=_tail(output), files=self._blamed_files(output, work),
                                 duration_ms=_ms(start))

    def _frontend_syntax(self, work: Path) -> VerificationCheck:
        start = time.monotonic()
        frontend = work / "frontend"
        if not frontend.is_dir():
            return VerificationCheck(name="frontend_syntax", status=CheckStatus.SKIPPED,
                                     detail="No frontend in this project.")
        errors: List[str] = []
        files: List[str] = []
        tsx_files = sorted(frontend.rglob("*.tsx"))
        for path in tsx_files:
            ok, msg = TsxValidator.validate(path.read_text(encoding="utf-8"), filename=path.name)
            if not ok:
                rel = path.relative_to(work).as_posix()
                files.append(rel)
                errors.append(f"{rel}: {msg}")
        if errors:
            return VerificationCheck(name="frontend_syntax", status=CheckStatus.FAILED,
                                     detail=f"{len(errors)} of {len(tsx_files)} TSX files failed the syntax check.",
                                     log=_tail("\n".join(errors)), files=files, duration_ms=_ms(start))
        return VerificationCheck(name="frontend_syntax", status=CheckStatus.PASSED,
                                 detail=f"{len(tsx_files)} TSX files checked.", duration_ms=_ms(start))

    def _frontend_build(self, work: Path) -> VerificationCheck:
        start = time.monotonic()
        frontend = work / "frontend"
        if not (frontend / "package.json").is_file():
            return VerificationCheck(name="frontend_build", status=CheckStatus.SKIPPED,
                                     detail="No frontend package.json.")
        if not self.run_frontend_build:
            return VerificationCheck(name="frontend_build", status=CheckStatus.SKIPPED,
                                     detail="Set GENESIS_VERIFY_FRONTEND=1 to run npm run build.")
        if not self.npm:
            return VerificationCheck(name="frontend_build", status=CheckStatus.SKIPPED,
                                     detail="npm is not installed.")
        env = dict(os.environ, NEXT_TELEMETRY_DISABLED="1", CI="1")
        output = ""
        for cmd in ([self.npm, "install", "--no-audit", "--no-fund"], [self.npm, "run", "build"]):
            try:
                proc = subprocess.run(cmd, cwd=frontend, capture_output=True, text=True,
                                      timeout=self.build_timeout_s, env=env)
            except subprocess.TimeoutExpired:
                return VerificationCheck(name="frontend_build", status=CheckStatus.FAILED,
                                         detail=f"'{' '.join(cmd[1:])}' timed out.", duration_ms=_ms(start))
            output += (proc.stdout or "") + (proc.stderr or "")
            if proc.returncode != 0:
                return VerificationCheck(name="frontend_build", status=CheckStatus.FAILED,
                                         detail=f"'npm {' '.join(cmd[1:])}' exited with {proc.returncode}.",
                                         log=_tail(output), files=self._blamed_files(output, work),
                                         duration_ms=_ms(start))
        return VerificationCheck(name="frontend_build", status=CheckStatus.PASSED,
                                 detail="npm install and npm run build succeeded.", duration_ms=_ms(start))

    # ------------------------------------------------------------------ helpers

    @staticmethod
    def _blamed_files(output: str, work: Path) -> List[str]:
        """Workspace files mentioned in tool output, so a repair agent knows where to look."""
        found: List[str] = []
        pattern = re.compile(r"((?:backend|frontend|app|tests|components|lib)/[\w./\-\[\]]+\.(?:py|tsx|ts))")
        for match in pattern.findall(output.replace("\\", "/")):
            candidates = [match, f"backend/{match}", f"frontend/{match}"]
            for rel in candidates:
                if (work / rel).is_file() and rel not in found:
                    found.append(rel)
                    break
        return found[:20]
