#!/usr/bin/env python3
"""Convert an OpenAPI spec into a Confluence page.

Generates two artifacts under --out-dir:
  - confluence_body.xml : Confluence storage format, pushed to the page via the REST API
  - preview.html        : standalone, styled HTML for viewing the same content locally

Usage:
  python openapi_to_confluence.py                 # fetch, render, and push to Confluence
  python openapi_to_confluence.py --dry-run        # render only, skip the Confluence push
  python openapi_to_confluence.py --source path/to/openapi.json --dry-run

Required environment variables for pushing to Confluence (see .env.example):
  CONFLUENCE_URL, CONFLUENCE_EMAIL, CONFLUENCE_API_TOKEN,
  CONFLUENCE_PAGE_ID, CONFLUENCE_SPACE_KEY
"""
from __future__ import annotations

import argparse
import os
import sys
from datetime import datetime
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

from lib.spec_loader import load_spec
from lib.build_ir import build_ir
from lib.render_storage import render_storage
from lib.render_html import render_html_page
from lib.confluence_client import ConfluenceClient

HERE = Path(__file__).parent


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Convert an OpenAPI spec to a Confluence page.")
    p.add_argument(
        "--source",
        default=os.environ.get("OPENAPI_SOURCE"),
        help="URL or file path to openapi.json (default: $OPENAPI_SOURCE)",
    )
    p.add_argument(
        "--fallback",
        default=str(HERE / "openapi.json"),
        help="Local file used if --source cannot be fetched (default: openapi.json next to this script)",
    )
    p.add_argument("--out-dir", default=str(HERE / "output"), help="Directory for generated output files")
    p.add_argument("--dry-run", action="store_true", help="Generate output files only, skip the Confluence push")
    p.add_argument("--title", default=os.environ.get("CONFLUENCE_PAGE_TITLE"), help="Override the Confluence page title")
    return p.parse_args()


def main() -> None:
    args = parse_args()
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.source is None:
        if args.fallback and Path(args.fallback).exists():
            spec = load_spec(args.fallback)
            used_source = args.fallback
        else:
            print("[error] No spec source given: pass --source, set $OPENAPI_SOURCE, or place a spec at --fallback.", file=sys.stderr)
            sys.exit(1)
    else:
        try:
            spec = load_spec(args.source)
            used_source = args.source
        except Exception as e:  # noqa: BLE001 - surface any fetch/parse failure the same way
            if args.fallback and Path(args.fallback).exists():
                print(f"[warn] Failed to fetch {args.source} ({e}); falling back to {args.fallback}", file=sys.stderr)
                spec = load_spec(args.fallback)
                used_source = args.fallback
            else:
                print(f"[error] Could not load OpenAPI spec: {e}", file=sys.stderr)
                sys.exit(1)

    info = spec.get("info", {}) or {}
    title = args.title or info.get("title") or "API Documentation"
    version = info.get("version", "")
    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    blocks = build_ir(spec, used_source)

    storage_html = render_storage(blocks)
    (out_dir / "confluence_body.xml").write_text(storage_html, encoding="utf-8")

    preview_html = render_html_page(blocks, title, f"v{version}  ·  generated {generated_at}")
    (out_dir / "preview.html").write_text(preview_html, encoding="utf-8")

    print(f"[ok] Loaded spec from {used_source} ({len(spec.get('paths', {}))} paths, {len(((spec.get('components') or {}).get('schemas') or {}))} schemas)")
    print(f"[ok] Wrote {out_dir / 'confluence_body.xml'}")
    print(f"[ok] Wrote {out_dir / 'preview.html'}")

    if args.dry_run:
        print("[info] --dry-run set, skipping Confluence push")
        return

    base_url = os.environ.get("CONFLUENCE_URL")
    email = os.environ.get("CONFLUENCE_EMAIL")
    token = os.environ.get("CONFLUENCE_API_TOKEN")
    page_id = os.environ.get("CONFLUENCE_PAGE_ID")
    space_key = os.environ.get("CONFLUENCE_SPACE_KEY")

    missing = [
        name
        for name, value in [
            ("CONFLUENCE_URL", base_url),
            ("CONFLUENCE_EMAIL", email),
            ("CONFLUENCE_API_TOKEN", token),
            ("CONFLUENCE_PAGE_ID", page_id),
            ("CONFLUENCE_SPACE_KEY", space_key),
        ]
        if not value
    ]
    if missing:
        print(f"[error] Missing required environment variables: {', '.join(missing)}", file=sys.stderr)
        print("[info] Copy .env.example to .env, fill in the values, and re-run. Use --dry-run to skip this step.", file=sys.stderr)
        sys.exit(1)

    client = ConfluenceClient(base_url, email, token)
    current = client.get_page(page_id)
    current_version = current["version"]["number"]
    print(f"[info] Current Confluence page version: {current_version}")

    result = client.update_page(
        page_id=page_id,
        title=title,
        space_key=space_key,
        storage_html=storage_html,
        current_version=current_version,
    )
    new_version = result["version"]["number"]
    webui = (result.get("_links") or {}).get("webui", "")
    print(f"[ok] Updated Confluence page to version {new_version}")
    print(f"[ok] {base_url}/wiki{webui}")


if __name__ == "__main__":
    main()
