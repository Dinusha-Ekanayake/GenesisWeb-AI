"""
Genesis Engine quality gate
===========================
Runs the same checks as CI, in order, and stops at the first failure.

Usage:
    python scripts/quality_gate.py            # all checks except the browser end-to-end test
    python scripts/quality_gate.py --e2e      # also run the Playwright test (needs the app running)

The OpenAI API is never called: the environment forces OPENAI_API_KEY to empty and
turns off the optional AI repair and AI code fill steps.
"""
import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
FRONTEND_DIR = ROOT_DIR / "frontend"

OFFLINE_ENV = {"OPENAI_API_KEY": "", "GENESIS_REPAIR_WITH_LLM": "0", "GENESIS_CODE_FILL": "0"}


def npm(*args: str) -> list:
    # npm is npm.cmd on Windows, so resolve it instead of relying on a shell.
    return [shutil.which("npm") or "npm", *args]


def build_steps(include_e2e: bool) -> list:
    py = sys.executable
    steps = [
        ("Engine tests", [py, "-m", "pytest", "-q", "genesis_engine/tests"], ROOT_DIR),
        ("Backend tests", [py, "-m", "pytest", "-q"], BACKEND_DIR),
        ("Contract verification", [py, "scripts/verify_contracts.py"], ROOT_DIR),
        ("Determinism check", [py, "scripts/test_determinism.py"], ROOT_DIR),
        ("Frontend lint", npm("run", "lint"), FRONTEND_DIR),
        ("Frontend type check", npm("run", "typecheck"), FRONTEND_DIR),
        ("Frontend unit tests", npm("test"), FRONTEND_DIR),
        ("Frontend build", npm("run", "build"), FRONTEND_DIR),
    ]
    if include_e2e:
        steps.append(("Frontend end-to-end test", npm("run", "test:e2e"), FRONTEND_DIR))
    return steps


def run_step(name: str, cmd: list, cwd: Path, env: dict) -> bool:
    print(f"\n[{name}] {' '.join(str(c) for c in cmd)}")
    try:
        result = subprocess.run(cmd, cwd=str(cwd), env=env)
    except OSError as error:
        print(f"[{name}] FAILED: {error}")
        return False
    if result.returncode != 0:
        print(f"[{name}] FAILED (exit code {result.returncode})")
        return False
    print(f"[{name}] PASSED")
    return True


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--e2e", action="store_true", help="also run the Playwright end-to-end test")
    args = parser.parse_args(argv)

    env = {**os.environ, **OFFLINE_ENV}
    print("Genesis Engine quality gate")
    for name, cmd, cwd in build_steps(args.e2e):
        if not run_step(name, cmd, cwd, env):
            print("\nQUALITY GATE: FAILED")
            return 1
    print("\nQUALITY GATE: PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
