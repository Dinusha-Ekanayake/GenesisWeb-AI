from typing import List

from ....models.outputs import FileArtifact
from ...validators.tsx_validator import TsxValidator
from ..app_meta import NavItem, ts_string


def _nav_array(items: List[NavItem], with_description: bool) -> List[str]:
    lines = []
    for item in items:
        fields = [f"href: {ts_string(item.href)}", f"label: {ts_string(item.label)}"]
        if with_description:
            fields.append(f"description: {ts_string(item.description)}")
        lines.append("  { " + ", ".join(fields) + " },")
    return lines


def generate_layout_code(name: str, description: str, items: List[NavItem]) -> str:
    lines = [
        "import type { ReactNode } from 'react'",
        "import Link from 'next/link'",
        "import './globals.css'",
        "",
        "export const metadata = {",
        f"  title: {ts_string(name)},",
        f"  description: {ts_string(description)},",
        "}",
        "",
        "const NAV_ITEMS = [",
        *_nav_array(items, with_description=False),
        "]",
        "",
        "export default function RootLayout({ children }: { children: ReactNode }) {",
        "  return (",
        '    <html lang="en">',
        "      <body>",
        '        <header className="app-header">',
        '          <Link href="/" className="app-brand">',
        f"            {{{ts_string(name)}}}",
        "          </Link>",
        '          <nav className="app-nav" aria-label="Main navigation">',
        "            {NAV_ITEMS.map((item) => (",
        '              <Link key={item.href} href={item.href} className="nav-link">',
        "                {item.label}",
        "              </Link>",
        "            ))}",
        "          </nav>",
        "        </header>",
        '        <main className="app-main">{children}</main>',
        "      </body>",
        "    </html>",
        "  )",
        "}",
        "",
    ]
    return "\n".join(lines)


def generate_home_page_code(name: str, description: str, items: List[NavItem]) -> str:
    lines = [
        "import Link from 'next/link'",
        "",
        "const SECTIONS = [",
        *_nav_array(items, with_description=True),
        "]",
        "",
        "export default function HomePage() {",
        "  return (",
        '    <div className="page-container">',
        '      <section className="home-hero">',
        f'        <h1 className="page-title">{{{ts_string(name)}}}</h1>',
        f'        <p className="home-description">{{{ts_string(description)}}}</p>',
        "      </section>",
        "      {SECTIONS.length === 0 ? (",
        '        <p className="empty-state">No sections have been planned for this app yet.</p>',
        "      ) : (",
        '        <div className="card-grid">',
        "          {SECTIONS.map((section) => (",
        '            <Link key={section.href} href={section.href} className="card">',
        '              <span className="card-title">{section.label}</span>',
        '              <span className="card-text">{section.description}</span>',
        "            </Link>",
        "          ))}",
        "        </div>",
        "      )}",
        "    </div>",
        "  )",
        "}",
        "",
    ]
    return "\n".join(lines)


def generate_shell_files(name: str, description: str, items: List[NavItem], include_home: bool) -> List[FileArtifact]:
    artifacts = []
    layout_code = generate_layout_code(name, description, items)
    is_valid, err = TsxValidator.validate(layout_code, filename="frontend/app/layout.tsx")
    if not is_valid:
        raise ValueError(f"Generation Error (NextJsMinimalGenerator): {err}")
    artifacts.append(FileArtifact(path="frontend/app/layout.tsx", content=layout_code))

    if include_home:
        home_code = generate_home_page_code(name, description, items)
        is_valid, err = TsxValidator.validate(home_code, filename="frontend/app/page.tsx")
        if not is_valid:
            raise ValueError(f"Generation Error (NextJsMinimalGenerator): {err}")
        artifacts.append(FileArtifact(path="frontend/app/page.tsx", content=home_code))
    return artifacts
