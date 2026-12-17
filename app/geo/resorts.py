"""Curated resorts catalog (~220 resorts & travel hubs) for Vacation & Solar Return modes."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

RESORTS_PATH = Path(__file__).parent / "data" / "resorts_catalog.json"

_RESORTS_CACHE: List[Dict[str, Any]] = []
_RESORTS_BY_ID: Dict[str, Dict[str, Any]] = {}


def get_resorts_catalog() -> List[Dict[str, Any]]:
    global _RESORTS_CACHE, _RESORTS_BY_ID
    if _RESORTS_CACHE:
        return _RESORTS_CACHE
    if not RESORTS_PATH.exists():
        return []
    try:
        with open(RESORTS_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, list):
                _RESORTS_CACHE = data
                _RESORTS_BY_ID = {str(r["id"]): r for r in data if r.get("id")}
    except Exception as exc:
        print(f"ERROR loading resorts_catalog.json: {exc}")
        _RESORTS_CACHE = []
    return _RESORTS_CACHE


def get_resort_by_id(resort_id: str) -> Optional[Dict[str, Any]]:
    if not _RESORTS_CACHE:
        get_resorts_catalog()
    return _RESORTS_BY_ID.get(str(resort_id or "").strip())
