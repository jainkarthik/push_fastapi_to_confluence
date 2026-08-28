"""Render IR blocks into a standalone, styled HTML page for local preview."""
from __future__ import annotations

import re
from html import escape as esc
from typing import List

from .ir import (
    Block,
    BulletList,
    CodeBlock,
    Divider,
    Expand,
    Heading,
    Panel,
    Paragraph,
    Runs,
    TOC,
    Table,
)

_BADGE_CLASS = {"Green": "green", "Blue": "blue", "Yellow": "yellow", "Purple": "purple", "Red": "red", "Grey": "grey"}
_PANEL_CLASS = {"info": "info", "note": "note", "warning": "warning", "success": "success"}


def slugify(s: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "-", s).strip("-").lower()
    return s or "section"


def runs_to_text(runs: Runs) -> str:
    return "".join(r.text for r in runs)


def render_runs(runs: Runs) -> str:
    parts = []
    for r in runs:
        if r.kind == "bold":
            parts.append(f"<strong>{esc(r.text)}</strong>")
        elif r.kind == "code":
            parts.append(f"<code>{esc(r.text)}</code>")
        elif r.kind == "link":
            parts.append(f'<a href="{esc(r.href)}" target="_blank" rel="noopener">{esc(r.text)}</a>')
        elif r.kind == "badge":
            cls = _BADGE_CLASS.get(r.color or "Grey", "grey")
            parts.append(f'<span class="badge badge-{cls}">{esc(r.text)}</span>')
        else:
            parts.append(esc(r.text))
    return "".join(parts)


def render_blocks(blocks: List[Block]) -> str:
    return "".join(render_block(b) for b in blocks)


def render_block(b: Block) -> str:
    if isinstance(b, Heading):
        heading_text = runs_to_text(b.runs)
        id_attr = f' id="{esc(slugify(heading_text))}"' if b.level == 2 else ""
        return f"<h{b.level}{id_attr}>{render_runs(b.runs)}</h{b.level}>"
    if isinstance(b, Paragraph):
        return f"<p>{render_runs(b.runs)}</p>"
    if isinstance(b, BulletList):
        items = "".join(f"<li>{render_runs(r)}</li>" for r in b.items)
        return f"<ul>{items}</ul>"
    if isinstance(b, Table):
        head = "".join(f"<th>{esc(h)}</th>" for h in b.headers)
        rows = "".join(
            "<tr>" + "".join(f"<td>{render_runs(c)}</td>" for c in row) + "</tr>" for row in b.rows
        )
        return f'<div class="table-wrap"><table><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table></div>'
    if isinstance(b, CodeBlock):
        return f'<pre class="code code-{esc(b.language)}"><code>{esc(b.text)}</code></pre>'
    if isinstance(b, Expand):
        return f"<details class=\"expand\"><summary>{esc(b.title)}</summary><div class=\"expand-body\">{render_blocks(b.blocks)}</div></details>"
    if isinstance(b, Panel):
        cls = _PANEL_CLASS.get(b.kind, "info")
        title_html = f'<div class="panel-title">{esc(b.title)}</div>' if b.title else ""
        return f'<div class="panel panel-{cls}">{title_html}<div class="panel-body">{render_blocks(b.blocks)}</div></div>'
    if isinstance(b, Divider):
        return "<hr/>"
    if isinstance(b, TOC):
        return '<div id="toc-marker"></div>'
    return ""


_STYLE = """
:root {
  --bg: #ffffff;
  --bg-alt: #f7f8fa;
  --text: #172b4d;
  --text-muted: #5e6c84;
  --border: #dfe1e6;
  --accent: #0052cc;
  --code-bg: #f4f5f7;
  --header-bg: #0b1f3a;
  --header-text: #f4f7fc;
}
@media (prefers-color-scheme: dark) {
  :root {
    --bg: #131826;
    --bg-alt: #1a2233;
    --text: #e4e8f1;
    --text-muted: #9aa5b8;
    --border: #2a3348;
    --accent: #4c9aff;
    --code-bg: #0f1522;
    --header-bg: #0a0f1c;
    --header-text: #eef2fb;
  }
}
* { box-sizing: border-box; }
body {
  margin: 0;
  background: var(--bg);
  color: var(--text);
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  line-height: 1.55;
}
header.topbar {
  background: var(--header-bg);
  color: var(--header-text);
  padding: 28px 32px;
}
header.topbar h1 { margin: 0 0 6px; font-size: 1.6rem; }
header.topbar .meta { color: #b9c4dd; font-size: 0.9rem; }
nav.toc {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  padding: 14px 32px;
  background: var(--bg-alt);
  border-bottom: 1px solid var(--border);
  position: sticky;
  top: 0;
  z-index: 5;
}
nav.toc a {
  color: var(--accent);
  text-decoration: none;
  font-size: 0.85rem;
  padding: 4px 10px;
  border: 1px solid var(--border);
  border-radius: 14px;
  white-space: nowrap;
}
nav.toc a:hover { background: var(--bg); }
main { max-width: 960px; margin: 0 auto; padding: 32px; }
h2 { margin-top: 2.6em; padding-top: 0.4em; border-top: 1px solid var(--border); font-size: 1.4rem; }
h3 { margin-top: 2em; font-size: 1.05rem; display: flex; align-items: center; gap: 10px; }
p { color: var(--text); }
code { background: var(--code-bg); padding: 1px 6px; border-radius: 4px; font-size: 0.88em; font-family: ui-monospace, SFMono-Regular, Consolas, Menlo, monospace; }
a { color: var(--accent); }
hr { border: none; border-top: 1px solid var(--border); margin: 1.6em 0; }
.badge {
  display: inline-block;
  font-size: 0.72rem;
  font-weight: 700;
  letter-spacing: 0.02em;
  padding: 3px 9px;
  border-radius: 4px;
  text-transform: uppercase;
}
.badge-green  { background: #dcfce7; color: #14532d; }
.badge-blue   { background: #dbeafe; color: #1e3a8a; }
.badge-yellow { background: #fef3c7; color: #78350f; }
.badge-purple { background: #ede9fe; color: #4c1d95; }
.badge-red    { background: #fee2e2; color: #7f1d1d; }
.badge-grey   { background: #e5e7eb; color: #374151; }
@media (prefers-color-scheme: dark) {
  .badge-green  { background: #0f3324; color: #86efac; }
  .badge-blue   { background: #10233f; color: #93c5fd; }
  .badge-yellow { background: #3a2e08; color: #fde68a; }
  .badge-purple { background: #2a1f47; color: #d8b4fe; }
  .badge-red    { background: #3a1414; color: #fca5a5; }
  .badge-grey   { background: #29303f; color: #cbd5e1; }
}
.table-wrap { overflow-x: auto; margin: 0.8em 0; }
table { border-collapse: collapse; width: 100%; font-size: 0.9rem; }
th, td { border: 1px solid var(--border); padding: 7px 10px; text-align: left; vertical-align: top; }
th { background: var(--bg-alt); font-weight: 600; }
pre.code { background: var(--code-bg); border: 1px solid var(--border); border-radius: 6px; padding: 14px; overflow-x: auto; font-size: 0.83rem; }
pre.code code { background: none; padding: 0; }
details.expand { border: 1px solid var(--border); border-radius: 6px; margin: 0.8em 0; background: var(--bg-alt); }
details.expand summary { cursor: pointer; padding: 9px 14px; font-weight: 600; font-size: 0.9rem; }
details.expand .expand-body { padding: 4px 16px 14px; }
.panel { border-left: 4px solid var(--accent); background: var(--bg-alt); border-radius: 0 6px 6px 0; padding: 14px 18px; margin: 1em 0; }
.panel-title { font-weight: 700; font-size: 1.1rem; margin-bottom: 6px; }
.panel-warning { border-left-color: #d97706; }
.panel-success { border-left-color: #16a34a; }
.panel-note { border-left-color: #6366f1; }
ul { padding-left: 22px; }
footer.pagefoot { max-width: 960px; margin: 0 auto; padding: 10px 32px 40px; color: var(--text-muted); font-size: 0.8rem; }
"""


def render_html_page(blocks: List[Block], title: str, meta: str) -> str:
    nav_items = []
    for b in blocks:
        if isinstance(b, Heading) and b.level == 2:
            heading_text = runs_to_text(b.runs)
            nav_items.append((slugify(heading_text), heading_text))

    nav_html = "".join(f'<a href="#{sid}">{esc(t)}</a>' for sid, t in nav_items)
    body_html = render_blocks(blocks)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>{esc(title)}</title>
<style>{_STYLE}</style>
</head>
<body>
<header class="topbar">
  <h1>{esc(title)}</h1>
  <div class="meta">{esc(meta)}</div>
</header>
<nav class="toc">{nav_html}</nav>
<main>{body_html}</main>
<footer class="pagefoot">Generated automatically from the OpenAPI specification. Do not edit by hand — changes will be overwritten on the next sync.</footer>
</body>
</html>"""
