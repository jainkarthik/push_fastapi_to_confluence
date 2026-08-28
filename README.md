# openapi-to-confluence

Turn any OpenAPI 3.x spec into a Confluence page — grouped by tag, with method/status
badges, collapsible request/response bodies, and a data-model reference — and keep it
in sync automatically as the API changes.

## Why

Swagger UI is great for local development, but it's not something you can hand to a
non-technical stakeholder or link from a wiki. This tool renders the same information
as a native-looking Confluence page (using Confluence's own macros — panels, expandable
sections, status badges, code blocks, a table of contents) instead of a giant wall of
raw JSON.

It also generates a standalone, styled HTML file with the same content, so you can
preview changes locally before pushing.

## How it works

1. Loads an OpenAPI document from a URL or local file.
2. Parses it into a small intermediate representation (headings, tables, badges,
   collapsible sections) — independent of the output format.
3. Renders that representation two ways:
   - **Confluence storage format** (XHTML + `ac:`/`ri:` macros), pushed to a page via
     the Confluence REST API.
   - **Standalone HTML** with its own CSS, for local preview in a browser.

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env
```

Fill in `.env`:

| Variable | Description |
|---|---|
| `OPENAPI_SOURCE` | URL or file path to the OpenAPI spec |
| `CONFLUENCE_URL` | e.g. `https://your-company.atlassian.net` |
| `CONFLUENCE_EMAIL` | Atlassian account email |
| `CONFLUENCE_API_TOKEN` | [Create one here](https://id.atlassian.com/manage-profile/security/api-tokens) |
| `CONFLUENCE_PAGE_ID` | The numeric ID of the page to update (visible in its URL) |
| `CONFLUENCE_SPACE_KEY` | The space the page lives in |
| `CONFLUENCE_PAGE_TITLE` | Optional — overrides the spec's `info.title` |

`.env` is gitignored — never commit real credentials.

## Usage

```bash
# Generate output/confluence_body.xml and output/preview.html only
python openapi_to_confluence.py --dry-run

# Generate and push to the configured Confluence page
python openapi_to_confluence.py

# Use a specific spec instead of $OPENAPI_SOURCE
python openapi_to_confluence.py --source path/to/openapi.json --dry-run
```

The push is idempotent: it fetches the page's current version before updating, so it's
safe to run repeatedly (e.g. from CI, or a git hook — see below).

## Automating the sync

`hooks/post-commit` is a template that pushes to Confluence whenever `openapi.json`
changes in a commit. Copy it into `.git/hooks/post-commit` (and `chmod +x` on Unix) in
the repo you want to automate.

For CI instead, just run `python openapi_to_confluence.py` as a build step with the
`CONFLUENCE_*` variables set as secrets.

## Project layout

```
openapi_to_confluence.py   CLI entry point
lib/
  spec_loader.py           Fetches/parses the OpenAPI document
  build_ir.py              OpenAPI -> intermediate representation
  render_storage.py        IR -> Confluence storage format
  render_html.py           IR -> standalone HTML preview
  confluence_client.py     Confluence REST API client
hooks/post-commit          Git hook template
```
