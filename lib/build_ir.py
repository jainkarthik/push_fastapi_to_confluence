from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional, Tuple

from .ir import (
    Block,
    BulletList,
    CodeBlock,
    Divider,
    Expand,
    Heading,
    Panel,
    Paragraph,
    Run,
    Runs,
    TOC,
    Table,
    badge,
    bold,
    code,
    link,
    text,
)

METHOD_ORDER = ["get", "post", "put", "patch", "delete", "options", "head"]

METHOD_COLOR = {
    "get": "Green",
    "post": "Blue",
    "put": "Yellow",
    "patch": "Purple",
    "delete": "Red",
    "options": "Grey",
    "head": "Grey",
}

_INLINE_RE = re.compile(r"(\*\*[^*]+\*\*|`[^`]+`)")


def status_color(status: str) -> str:
    if status.startswith("2"):
        return "Green"
    if status.startswith("3"):
        return "Blue"
    if status.startswith("4"):
        return "Yellow"
    if status.startswith("5"):
        return "Red"
    return "Grey"


def parse_inline(s: str) -> Runs:
    runs: Runs = []
    for part in _INLINE_RE.split(s):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            runs.append(bold(part[2:-2]))
        elif part.startswith("`") and part.endswith("`"):
            runs.append(code(part[1:-1]))
        else:
            runs.append(text(part))
    return runs


def markdown_lite(md: str) -> List[Block]:
    """Very small markdown subset: paragraphs, blank-line breaks, `* `/`- ` bullets
    (with wrapped continuation lines), **bold** and `code` spans. Enough to render
    FastAPI/OpenAPI descriptions cleanly without pulling in a full markdown lib."""
    blocks: List[Block] = []
    lines = md.strip("\n").split("\n")
    para_lines: List[str] = []
    bullet_items: List[Runs] = []
    mode: Optional[str] = None

    def flush_para():
        nonlocal para_lines
        if para_lines:
            joined = " ".join(l.strip() for l in para_lines).strip()
            if joined:
                blocks.append(Paragraph(parse_inline(joined)))
        para_lines = []

    def flush_bullets():
        nonlocal bullet_items
        if bullet_items:
            blocks.append(BulletList(bullet_items))
        bullet_items = []

    for raw in lines:
        stripped = raw.strip()
        if not stripped:
            flush_para()
            flush_bullets()
            mode = None
            continue
        if stripped.startswith("* ") or stripped.startswith("- "):
            flush_para()
            bullet_items.append(parse_inline(stripped[2:].strip()))
            mode = "bullet"
        elif mode == "bullet" and bullet_items:
            bullet_items[-1].extend(parse_inline(" " + stripped))
        else:
            flush_bullets()
            para_lines.append(stripped)
            mode = "para"
    flush_para()
    flush_bullets()
    return blocks


def deref(spec: Dict[str, Any], schema: Optional[dict]) -> Tuple[dict, Optional[str]]:
    """Follow a single $ref hop and return (resolved_schema, ref_name_or_None)."""
    if not isinstance(schema, dict):
        return {}, None
    if "$ref" in schema:
        ref = schema["$ref"]
        name = ref.rsplit("/", 1)[-1]
        target = spec.get("components", {}).get("schemas", {}).get(name, {})
        return target, name
    return schema, None


def type_str(spec: Dict[str, Any], schema: Optional[dict]) -> str:
    if not schema:
        return "any"
    if "$ref" in schema:
        _, name = deref(spec, schema)
        return name or "object"
    for combinator, sep in (("allOf", " & "), ("oneOf", " | "), ("anyOf", " | ")):
        if combinator in schema:
            return sep.join(type_str(spec, s) for s in schema[combinator])

    t = schema.get("type")
    if isinstance(t, list):
        non_null = [x for x in t if x != "null"]
        base = non_null[0] if non_null else "any"
        suffix = "?" if "null" in t else ""
    else:
        base = t or "object"
        suffix = "?" if schema.get("nullable") else ""

    if base == "array":
        return f"array<{type_str(spec, schema.get('items', {}))}>{suffix}"

    if schema.get("enum") is not None:
        vals = ", ".join(str(v) for v in schema["enum"])
        return f"{base} (enum: {vals}){suffix}"

    fmt = schema.get("format")
    if fmt:
        return f"{base} ({fmt}){suffix}"
    return f"{base}{suffix}"


def compact_schema_json(schema: dict) -> str:
    """Pretty-print a schema without modifying $ref paths."""
    return json.dumps(schema, indent=2, ensure_ascii=False)


def generate_sample_value(spec: Dict[str, Any], schema: Optional[dict]) -> Any:
    """Generate a sample value from a schema."""
    if not schema:
        return None

    schema = schema or {}

    if "$ref" in schema:
        resolved, ref_name = deref(spec, schema)
        return generate_sample_value(spec, resolved)

    s_type = schema.get("type")

    if schema.get("enum"):
        return schema["enum"][0]

    if s_type == "string":
        if "examples" in schema and schema["examples"]:
            return schema["examples"][0]
        fmt = schema.get("format")
        if fmt == "email":
            return "user@example.com"
        if fmt == "uuid":
            return "550e8400-e29b-41d4-a716-446655440000"
        if fmt == "date":
            return "2024-01-15"
        if fmt == "date-time":
            return "2024-01-15T10:30:00Z"
        title = schema.get("title", "").lower()
        if "password" in title:
            return "password123"
        if "token" in title:
            return "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
        return "string"

    if s_type == "integer":
        return schema.get("default", 0)

    if s_type == "number":
        return schema.get("default", 0.0)

    if s_type == "boolean":
        return schema.get("default", True)

    if s_type == "array":
        items = schema.get("items", {})
        return [generate_sample_value(spec, items)]

    if s_type == "object":
        props = schema.get("properties", {})
        result = {}
        for name, pschema in props.items():
            result[name] = generate_sample_value(spec, pschema)
        return result

    if isinstance(s_type, list) and "null" in s_type:
        non_null = [t for t in s_type if t != "null"]
        if non_null:
            schema_copy = dict(schema)
            schema_copy["type"] = non_null[0]
            return generate_sample_value(spec, schema_copy)
        return None

    return None


def get_json_schema(content: Optional[dict]) -> Optional[dict]:
    if not content:
        return None
    media = content.get("application/json") or next(iter(content.values()), None)
    if not media:
        return None
    return media.get("schema")


def parameters_table(spec: Dict[str, Any], parameters: list) -> Optional[Table]:
    if not parameters:
        return None
    rows = []
    for p in parameters:
        schema = p.get("schema", {}) or {}
        rows.append(
            [
                [code(p.get("name", ""))],
                [text(p.get("in", ""))],
                [text(type_str(spec, schema))],
                [text("Yes" if p.get("required") else "No")],
                parse_inline(p.get("description") or ""),
            ]
        )
    return Table(["Name", "In", "Type", "Required", "Description"], rows)


def schema_fields_table(spec: Dict[str, Any], schema: Optional[dict]) -> Optional[Table]:
    if not schema:
        return None
    resolved, _ = deref(spec, schema) if "$ref" in schema else (schema, None)
    resolved = resolved or {}
    props = resolved.get("properties")
    if not props:
        return None
    required = set(resolved.get("required") or [])
    rows = []
    for name, pschema in props.items():
        pschema = pschema or {}
        rows.append(
            [
                [code(name)],
                [text(type_str(spec, pschema))],
                [text("Yes" if name in required else "No")],
                parse_inline(pschema.get("description") or ""),
            ]
        )
    return Table(["Field", "Type", "Required", "Description"], rows)


def build_endpoint_blocks(spec: Dict[str, Any], path: str, method: str, op: dict) -> List[Block]:
    blocks: List[Block] = []
    method_u = method.upper()
    blocks.append(Heading(3, [badge(method_u, METHOD_COLOR.get(method, "Grey")), text("  "), code(path)]))

    if op.get("deprecated"):
        blocks.append(Panel([Paragraph([bold("Deprecated"), text(" — this operation is deprecated and may be removed in a future version.")])], kind="warning"))

    summary = op.get("summary")
    if summary:
        blocks.append(Paragraph([bold(summary)]))

    description = op.get("description")
    if description:
        blocks.extend(markdown_lite(description))

    if op.get("security"):
        blocks.append(Paragraph([badge("AUTH REQUIRED", "Red"), text("  Requires a valid bearer token.")]))

    params = op.get("parameters") or []
    ptable = parameters_table(spec, params)
    if ptable:
        blocks.append(Paragraph([bold("Parameters")]))
        blocks.append(ptable)

    rb = op.get("requestBody")
    if rb:
        schema = get_json_schema(rb.get("content"))
        sub_blocks: List[Block] = []
        if rb.get("description"):
            sub_blocks.extend(markdown_lite(rb["description"]))
        if schema:
            ftable = schema_fields_table(spec, schema)
            if ftable:
                sub_blocks.append(ftable)
            sample = generate_sample_value(spec, schema)
            sub_blocks.append(CodeBlock(json.dumps(sample, indent=2, ensure_ascii=False), "json"))
        if sub_blocks:
            title = "Request Body" + (" (required)" if rb.get("required") else " (optional)")
            blocks.append(Expand(title, sub_blocks))

    responses = op.get("responses") or {}
    if responses:
        blocks.append(Paragraph([bold("Responses")]))
        rows = []
        for status, rinfo in responses.items():
            rows.append([[badge(status, status_color(status))], parse_inline((rinfo or {}).get("description", ""))])
        blocks.append(Table(["Status", "Description"], rows))

        for status, rinfo in responses.items():
            rinfo = rinfo or {}
            schema = get_json_schema(rinfo.get("content"))
            if schema:
                sub_blocks: List[Block] = []
                if rinfo.get("description"):
                    sub_blocks.extend(markdown_lite(rinfo["description"]))
                if schema:
                    ftable = schema_fields_table(spec, schema)
                    if ftable:
                        sub_blocks.append(ftable)
                    sample = generate_sample_value(spec, schema)
                    sub_blocks.append(CodeBlock(json.dumps(sample, indent=2, ensure_ascii=False), "json"))
                if sub_blocks:
                    blocks.append(Expand(f"Response {status} schema", sub_blocks))

    blocks.append(Divider())
    return blocks


def build_ir(spec: Dict[str, Any], source: str) -> List[Block]:
    info = spec.get("info", {}) or {}
    title = info.get("title", "API Documentation")
    version = info.get("version", "")
    openapi_ver = spec.get("openapi", "")

    blocks: List[Block] = []

    header_blocks: List[Block] = [
        Paragraph([bold("Version: "), text(version), text("    "), bold("OpenAPI: "), text(openapi_ver)]),
        Paragraph([bold("Source: "), link(source, source)]),
    ]
    blocks.append(Panel(header_blocks, kind="info", title=title))

    if info.get("description"):
        blocks.extend(markdown_lite(info["description"]))

    security_schemes = (spec.get("components", {}) or {}).get("securitySchemes") or {}
    if security_schemes:
        sec_blocks: List[Block] = []
        for name, sch in security_schemes.items():
            sch = sch or {}
            detail = sch.get("scheme") or sch.get("type", "")
            sec_blocks.append(Paragraph([bold(name), text(": "), code(f"{sch.get('type', '')} {detail}".strip())]))
        blocks.append(Expand("Authentication", sec_blocks))

    blocks.append(TOC())

    tag_order: List[str] = []
    grouped: Dict[str, list] = {}
    for path, item in (spec.get("paths", {}) or {}).items():
        if not isinstance(item, dict):
            continue
        for method in METHOD_ORDER:
            op = item.get(method)
            if not op:
                continue
            tags = op.get("tags") or ["Other"]
            for tag in tags:
                if tag not in grouped:
                    grouped[tag] = []
                    tag_order.append(tag)
                grouped[tag].append((path, method, op))

    for tag in tag_order:
        blocks.append(Heading(2, [text(tag)]))
        for path, method, op in grouped[tag]:
            blocks.extend(build_endpoint_blocks(spec, path, method, op))

    schemas = (spec.get("components", {}) or {}).get("schemas") or {}
    if schemas:
        blocks.append(Heading(2, [text("Data Models")]))
        for name in sorted(schemas.keys()):
            schema = schemas[name] or {}
            sub: List[Block] = []
            if schema.get("description"):
                sub.extend(markdown_lite(schema["description"]))
            ftable = schema_fields_table(spec, schema)
            if ftable:
                sub.append(ftable)
            else:
                sub.append(CodeBlock(compact_schema_json(schema), "json"))
            blocks.append(Expand(name, sub))

    return blocks
