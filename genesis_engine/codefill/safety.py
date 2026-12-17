"""Checks a model-written file before it is allowed into the generated project.

The model may only use what the generated app already has: React, Next.js,
the app's own API client and types, and its own components. Anything that
would pull in a new package, reach another server or inject raw HTML is
rejected, so a bad answer can't add a dependency or a security hole.
"""

import posixpath
import re
from pathlib import Path
from typing import Optional

from ..plugins.validators.tsx_validator import TsxValidator
from .targets import COMPONENT_MARKER, PAGE_MARKER

MAX_FILL_CHARS = 20_000
ALLOWED_PACKAGES = {"react", "next/link", "next/navigation", "next/image"}
FORBIDDEN = [
    (re.compile(r"dangerouslySetInnerHTML"), "uses dangerouslySetInnerHTML"),
    (re.compile(r"\beval\s*\("), "uses eval"),
    (re.compile(r"new\s+Function\s*\("), "uses new Function"),
    (re.compile(r"https?://"), "contains a web address; data must come from the app's own API client"),
    (re.compile(r"\bprocess\.env\b"), "reads environment variables"),
    (re.compile(r"\b(localStorage|sessionStorage|document\.cookie)\b"), "uses browser storage"),
    (re.compile(r"<script\b", re.I), "adds a script tag"),
    (re.compile(r"\brequire\s*\("), "uses require"),
    (re.compile(r"\bimport\s*\("), "uses a dynamic import"),
]
IMPORT_RE = re.compile(r"""^\s*import\s[^;'"]*?from\s+['"]([^'"]+)['"]|^\s*import\s+['"]([^'"]+)['"]""", re.M)


def strip_code_fences(text: str) -> str:
    text = text.strip()
    match = re.match(r"^```[a-zA-Z]*\s*\n(.*?)\n```\s*$", text, re.S)
    return match.group(1) if match else text


def _import_problem(project_dir: Path, rel_path: str, source: str) -> Optional[str]:
    if source in ALLOWED_PACKAGES:
        return None
    if not source.startswith("."):
        return f"imports '{source}', which the generated app does not include"
    base = posixpath.dirname(rel_path)
    target = posixpath.normpath(posixpath.join(base, source))
    if not (target.startswith("frontend/lib/") or target.startswith("frontend/components/")):
        return f"imports '{source}' from outside the app's lib and components folders"
    for suffix in ("", ".ts", ".tsx"):
        if (project_dir / (target + suffix)).is_file():
            return None
    return f"imports '{source}', which does not exist"


def check_fill(project_dir: Path, rel_path: str, content: object, expected_kind: str) -> Optional[str]:
    """Returns None when the content is acceptable, otherwise the reason it was rejected."""
    if not isinstance(content, str) or not content.strip():
        return "the model returned no code"
    if len(content) > MAX_FILL_CHARS:
        return f"the file is longer than {MAX_FILL_CHARS} characters"
    ok, error = TsxValidator.validate(content, rel_path)
    if not ok:
        return error
    if not re.search(r"export\s+default\s+function\s+[A-Z][A-Za-z0-9_]*\s*\(", content):
        return "it does not export a default function component"
    for pattern, reason in FORBIDDEN:
        if pattern.search(content):
            return reason
    for match in IMPORT_RE.finditer(content):
        problem = _import_problem(Path(project_dir), rel_path, match.group(1) or match.group(2))
        if problem:
            return problem
    uses_hooks = re.search(r"\buse(State|Effect|Reducer|Memo|Callback|Ref)\b", content)
    if uses_hooks and not re.match(r"""\s*['"]use client['"]""", content):
        return "it uses React hooks without 'use client' at the top"
    if PAGE_MARKER in content or COMPONENT_MARKER in content:
        return "it still contains the placeholder"
    return None
