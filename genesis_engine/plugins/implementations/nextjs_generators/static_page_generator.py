from typing import List
from ....models.outputs import FileArtifact
from ...validators.tsx_validator import TsxValidator
from ..app_meta import ts_string, is_shadowed_by_entity


def _page_label(name: str) -> str:
    return name[: -len(" Page")] if name.endswith(" Page") else name


def _component_name(name: str) -> str:
    cleaned = "".join(ch for ch in name if ch.isalnum())
    if not cleaned or not cleaned[0].isalpha():
        cleaned = f"Page{cleaned}"
    return cleaned


def generate_static_pages(page_graph, entity_routes: set) -> List[FileArtifact]:
    if not page_graph:
        return []
    artifacts = []
    for page in page_graph.pages:
        clean_route = page.route.strip("/")
        if clean_route and is_shadowed_by_entity(clean_route, entity_routes):
            continue
        path = f"frontend/app/{clean_route}/page.tsx" if clean_route else "frontend/app/page.tsx"
        comp_name = _component_name(page.name)
        label = _page_label(page.name)
        code = "\n".join([
            f"export default function {comp_name}() {{",
            "    return (",
            '        <div className="page-container">',
            f'            <h1 className="page-title">{{{ts_string(label)}}}</h1>',
            '            <p className="empty-state">This page is ready for content.</p>',
            "        </div>",
            "    );",
            "}",
            "",
        ])
        is_valid, err_msg = TsxValidator.validate(code, filename=path)
        if not is_valid:
            raise ValueError(f"Generation Error (NextJsMinimalGenerator): {err_msg}")
        artifacts.append(FileArtifact(path=path, content=code))
    return artifacts
