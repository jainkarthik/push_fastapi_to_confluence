"""Render IR blocks into Confluence storage format (XHTML + ac:/ri: macros)."""
from __future__ import annotations

from typing import List
from xml.sax.saxutils import escape as _xml_escape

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

_PANEL_MACRO = {"info": "info", "note": "note", "warning": "warning", "success": "tip"}


def esc(s: str) -> str:
    return _xml_escape(s or "")


def cdata_safe(s: str) -> str:
    return (s or "").replace("]]>", "]]]]><![CDATA[>")


def render_runs(runs: Runs) -> str:
    parts = []
    for r in runs:
        if r.kind == "bold":
            parts.append(f"<strong>{esc(r.text)}</strong>")
        elif r.kind == "code":
            parts.append(f"<code>{esc(r.text)}</code>")
        elif r.kind == "link":
            parts.append(f'<a href="{esc(r.href)}">{esc(r.text)}</a>')
        elif r.kind == "badge":
            parts.append(
                '<ac:structured-macro ac:name="status" ac:schema-version="1">'
                f'<ac:parameter ac:name="colour">{esc(r.color or "Grey")}</ac:parameter>'
                f'<ac:parameter ac:name="title">{esc(r.text)}</ac:parameter>'
                "</ac:structured-macro>"
            )
        else:
            parts.append(esc(r.text))
    return "".join(parts)


def render_blocks(blocks: List[Block]) -> str:
    return "".join(render_block(b) for b in blocks)


def render_block(b: Block) -> str:
    if isinstance(b, Heading):
        return f"<h{b.level}>{render_runs(b.runs)}</h{b.level}>"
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
        return f"<table><tbody><tr>{head}</tr>{rows}</tbody></table>"
    if isinstance(b, CodeBlock):
        return (
            '<ac:structured-macro ac:name="code" ac:schema-version="1">'
            f'<ac:parameter ac:name="language">{esc(b.language)}</ac:parameter>'
            '<ac:parameter ac:name="collapse">true</ac:parameter>'
            f"<ac:plain-text-body><![CDATA[{cdata_safe(b.text)}]]></ac:plain-text-body>"
            "</ac:structured-macro>"
        )
    if isinstance(b, Expand):
        return (
            '<ac:structured-macro ac:name="expand" ac:schema-version="1">'
            f'<ac:parameter ac:name="title">{esc(b.title)}</ac:parameter>'
            f"<ac:rich-text-body>{render_blocks(b.blocks)}</ac:rich-text-body>"
            "</ac:structured-macro>"
        )
    if isinstance(b, Panel):
        macro_name = _PANEL_MACRO.get(b.kind, "info")
        title_param = f'<ac:parameter ac:name="title">{esc(b.title)}</ac:parameter>' if b.title else ""
        return (
            f'<ac:structured-macro ac:name="{macro_name}" ac:schema-version="1">'
            f"{title_param}"
            f"<ac:rich-text-body>{render_blocks(b.blocks)}</ac:rich-text-body>"
            "</ac:structured-macro>"
        )
    if isinstance(b, Divider):
        return "<hr/>"
    if isinstance(b, TOC):
        return '<ac:structured-macro ac:name="toc" ac:schema-version="1"/>'
    return ""


def render_storage(blocks: List[Block]) -> str:
    return render_blocks(blocks)
