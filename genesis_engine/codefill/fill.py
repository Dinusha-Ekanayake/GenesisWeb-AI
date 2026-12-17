"""Code fill step: asks an agent to write each placeholder page and component."""

import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Protocol, Tuple

from .models import CodeFillResult, FillTask, RejectedFile
from .safety import check_fill, strip_code_fences
from .targets import find_targets

TRUE_VALUES = {"1", "true", "yes", "on"}
DEFAULT_MODEL = "gpt-4o-mini"
CSS_CLASS_RE = re.compile(r"^\.([a-z][a-z0-9-]*)\s*[{,:]", re.M)
EXPORT_RE = re.compile(r"export\s+(?:async\s+)?function\s+([A-Za-z0-9_]+)\s*(<[^>]*>)?\s*\(([^)]*)\)")


class CodeFillAgent(Protocol):
    name: str
    model: Optional[str]

    def write(self, task: FillTask) -> str:
        """Returns the full new content of task.path."""
        ...


def _spec_value(spec: Any, key: str, default: Any = "") -> Any:
    if spec is None:
        return default
    if isinstance(spec, dict):
        return spec.get(key, default)
    return getattr(spec, key, default)


def build_context(project_dir: Path, spec: Any) -> Dict[str, str]:
    """What the model is told about the app. Kept small: every character is paid for."""
    frontend = Path(project_dir) / "frontend"
    ctx: Dict[str, str] = {
        "app_name": str(_spec_value(spec, "name", "")),
        "description": str(_spec_value(spec, "description", "")),
        "target_users": str(_spec_value(spec, "target_users", "")),
    }
    api_file = frontend / "lib" / "api.ts"
    if api_file.is_file():
        sigs = [f"{m.group(1)}{m.group(2) or ''}({' '.join(m.group(3).split())})"
                for m in EXPORT_RE.finditer(api_file.read_text(encoding="utf-8"))]
        ctx["api_functions"] = "\n".join(sigs)
    types_file = frontend / "lib" / "types.ts"
    if types_file.is_file():
        ctx["types"] = types_file.read_text(encoding="utf-8")[:4000]
    css_file = frontend / "app" / "globals.css"
    if css_file.is_file():
        ctx["css_classes"] = ", ".join(sorted(set(CSS_CLASS_RE.findall(css_file.read_text(encoding="utf-8")))))
    routers = Path(project_dir) / "backend" / "app" / "routers"
    if routers.is_dir():
        ctx["api_resources"] = ", ".join(sorted(p.stem for p in routers.glob("*.py") if p.stem != "__init__"))
    comps = frontend / "components"
    if comps.is_dir():
        ctx["components"] = ", ".join(sorted(p.stem for p in comps.glob("*.tsx")))
    return ctx


def restore_files(project_dir: Path, originals: Dict[str, str]) -> None:
    for rel, text in originals.items():
        with open(Path(project_dir) / rel, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)


class CodeFillStep:
    def __init__(self, agent: CodeFillAgent):
        self.agent = agent

    def run(self, project_dir: Path, spec: Any = None) -> Tuple[CodeFillResult, Dict[str, str]]:
        """Writes every target it can. Returns the result and the original contents for rollback."""
        project_dir = Path(project_dir)
        tasks = find_targets(project_dir)
        result = CodeFillResult(status="no_targets", agent=self.agent.name,
                                model=getattr(self.agent, "model", None),
                                targets=[t.path for t in tasks])
        originals: Dict[str, str] = {}
        if not tasks:
            result.note = "The app has no placeholder pages or components to fill."
            return result, originals

        context = build_context(project_dir, spec)
        for task in tasks:
            task.context = context
            try:
                content = strip_code_fences(self.agent.write(task) or "")
            except Exception as exc:  # one bad call must not break generation
                result.files_rejected.append(RejectedFile(
                    path=task.path, reason=f"model call failed: {type(exc).__name__}: {exc}"[:300]))
                continue
            if content and not content.endswith("\n"):
                content += "\n"
            problem = check_fill(project_dir, task.path, content, task.kind)
            if problem:
                result.files_rejected.append(RejectedFile(path=task.path, reason=problem))
                continue
            originals[task.path] = task.current
            with open(project_dir / task.path, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(content)
            result.files_written.append(task.path)

        if result.files_written and not result.files_rejected:
            result.status = "applied"
            result.note = f"The model wrote {len(result.files_written)} file(s)."
        elif result.files_written:
            result.status = "partial"
            result.note = (f"The model wrote {len(result.files_written)} file(s); "
                           f"{len(result.files_rejected)} kept their placeholder.")
        else:
            result.status = "failed"
            result.note = "No model output passed the safety checks, so every placeholder was kept."
        return result, originals


SYSTEM_PROMPT = (
    "You write one file of a generated Next.js 14 (app router) + TypeScript + Tailwind app.\n"
    "Rules:\n"
    "- Return only the complete file content, no explanation and no code fences.\n"
    "- The file must `export default function <PascalCaseName>()`.\n"
    "- Import only from 'react', 'next/link', 'next/navigation', and the app's own files "
    "(relative paths to lib/api, lib/types and components). No other packages.\n"
    "- Load data only with the functions from lib/api. No fetch to other servers, no web addresses, "
    "no environment variables, no localStorage, no dangerouslySetInnerHTML.\n"
    "- If you use React hooks, the first line must be \"use client\".\n"
    "- Prefer the CSS classes that already exist in globals.css. Keep it under 150 lines.\n"
    "- Handle loading and errors when you load data, and show an empty state when there is none."
)


def _relative_import(from_path: str, target: str) -> str:
    rel = os.path.relpath(target, os.path.dirname(from_path)).replace("\\", "/")
    return rel if rel.startswith(".") else f"./{rel}"


def build_user_prompt(task: FillTask) -> str:
    ctx = task.context
    lines = [
        f"App: {ctx.get('app_name', '')}",
        f"What it does: {ctx.get('description', '')}",
    ]
    if ctx.get("target_users"):
        lines.append(f"Users: {ctx['target_users']}")
    if task.kind == "page":
        lines.append(f"Write the page at route {task.route} named '{task.name}' (file {task.path}).")
    else:
        lines.append(f"Write the reusable component '{task.name}' (file {task.path}). "
                     "It takes no required props, so it can be placed on any page.")
    if ctx.get("api_resources"):
        lines.append(f"API resources (use the plural name as `resource`): {ctx['api_resources']}")
        lines.append(f"Import API helpers as: import {{ listItems }} from "
                     f"\"{_relative_import(task.path, 'frontend/lib/api')}\"")
    if ctx.get("api_functions"):
        lines.append("lib/api exports:\n" + ctx["api_functions"])
    if ctx.get("types"):
        lines.append(f"lib/types.ts (import from \"{_relative_import(task.path, 'frontend/lib/types')}\"):\n"
                     + ctx["types"])
    if ctx.get("components"):
        lines.append(f"Components in frontend/components: {ctx['components']}")
    if ctx.get("css_classes"):
        lines.append(f"CSS classes: {ctx['css_classes']}")
    lines.append("Current placeholder:\n" + task.current)
    return "\n\n".join(lines)


class OpenAICodeFillAgent:
    """Writes placeholder files with an OpenAI chat model. Each call costs API credit."""

    name = "openai"

    def __init__(self, model: Optional[str] = None):
        from langchain_openai import ChatOpenAI  # imported lazily: optional dependency

        self.model = model or os.environ.get("GENESIS_CODE_FILL_MODEL", DEFAULT_MODEL)
        kwargs = {"model": self.model, "temperature": 0, "max_retries": 1, "timeout": 120}
        if os.environ.get("OPENAI_BASE_URL"):
            kwargs["base_url"] = os.environ["OPENAI_BASE_URL"]
        self._llm = ChatOpenAI(**kwargs)

    def write(self, task: FillTask) -> str:
        from langchain_core.messages import HumanMessage, SystemMessage

        reply = self._llm.invoke([SystemMessage(content=SYSTEM_PROMPT),
                                  HumanMessage(content=build_user_prompt(task))])
        return getattr(reply, "content", str(reply))


def code_fill_requested_by_env() -> bool:
    return os.environ.get("GENESIS_CODE_FILL", "0").strip().lower() in TRUE_VALUES


def build_code_fill_agent_from_env() -> Tuple[Optional[CodeFillAgent], str]:
    """Returns (agent, reason). The agent is None when no API key is set or the client can't start."""
    if not os.environ.get("OPENAI_API_KEY"):
        return None, "AI code fill was requested, but OPENAI_API_KEY is not set, so the placeholders were kept."
    try:
        return OpenAICodeFillAgent(), ""
    except Exception as exc:
        return None, f"AI code fill could not start: {type(exc).__name__}: {exc}"[:300]
