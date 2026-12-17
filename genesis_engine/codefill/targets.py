"""Finds the placeholder files the generator leaves for custom pages and components."""

from pathlib import Path
from typing import List

from .models import FillTask

PAGE_MARKER = "This page is ready for content."
COMPONENT_MARKER = 'className="component-placeholder"'
# Each target is one model call, so this also caps the cost of a run.
MAX_TARGETS = 12


def _route_for(page_path: Path, app_dir: Path) -> str:
    rel = page_path.parent.relative_to(app_dir).as_posix()
    return "/" if rel == "." else f"/{rel}"


def find_targets(project_dir: Path, limit: int = MAX_TARGETS) -> List[FillTask]:
    project_dir = Path(project_dir)
    frontend = project_dir / "frontend"
    tasks: List[FillTask] = []
    app_dir = frontend / "app"
    if app_dir.is_dir():
        for page in sorted(app_dir.rglob("page.tsx")):
            text = page.read_text(encoding="utf-8")
            if PAGE_MARKER not in text:
                continue
            route = _route_for(page, app_dir)
            name = route.strip("/").split("/")[-1].replace("-", " ").replace("_", " ").title() or "Home"
            tasks.append(FillTask(path=page.relative_to(project_dir).as_posix(), kind="page",
                                  name=name, route=route, current=text))
    comp_dir = frontend / "components"
    if comp_dir.is_dir():
        for comp in sorted(comp_dir.glob("*.tsx")):
            text = comp.read_text(encoding="utf-8")
            if COMPONENT_MARKER not in text:
                continue
            tasks.append(FillTask(path=comp.relative_to(project_dir).as_posix(), kind="component",
                                  name=comp.stem, current=text))
    return tasks[:limit]
