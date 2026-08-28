from __future__ import annotations

import requests


class ConfluenceClient:
    """Thin wrapper around the Confluence Cloud REST API (v1, /wiki/rest/api)."""

    def __init__(self, base_url: str, email: str, api_token: str):
        self.base_url = base_url.rstrip("/")
        self.session = requests.Session()
        self.session.auth = (email, api_token)
        self.session.headers.update({"Content-Type": "application/json", "Accept": "application/json"})

    def get_page(self, page_id: str) -> dict:
        url = f"{self.base_url}/wiki/rest/api/content/{page_id}"
        resp = self.session.get(url, params={"expand": "version,space"})
        if not resp.ok:
            raise RuntimeError(f"Failed to fetch Confluence page {page_id} ({resp.status_code}): {resp.text[:2000]}")
        return resp.json()

    def update_page(self, page_id: str, title: str, space_key: str, storage_html: str, current_version: int) -> dict:
        url = f"{self.base_url}/wiki/rest/api/content/{page_id}"
        payload = {
            "id": page_id,
            "type": "page",
            "title": title,
            "space": {"key": space_key},
            "version": {"number": current_version + 1, "message": "Automated update: OpenAPI spec sync"},
            "body": {"storage": {"value": storage_html, "representation": "storage"}},
        }
        resp = self.session.put(url, json=payload)
        if not resp.ok:
            raise RuntimeError(f"Confluence update failed ({resp.status_code}): {resp.text[:2000]}")
        return resp.json()
