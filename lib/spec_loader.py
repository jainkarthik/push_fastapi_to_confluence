from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

import requests


def load_spec(source: str, timeout: float = 15.0) -> Dict[str, Any]:
    """Load an OpenAPI document from an http(s) URL or a local file path."""
    if source.startswith("http://") or source.startswith("https://"):
        resp = requests.get(source, timeout=timeout)
        resp.raise_for_status()
        return resp.json()

    path = Path(source)
    if not path.exists():
        raise FileNotFoundError(f"OpenAPI spec not found: {source}")
    return json.loads(path.read_text(encoding="utf-8"))
