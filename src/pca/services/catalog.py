"""Read-only reference data: departments and complaint categories (synthetic)."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=8)
def _load(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


class Catalog:
    def __init__(self, data_dir: Path):
        self.departments: dict = _load(str(data_dir / "departments.json"))
        self.categories: dict = _load(str(data_dir / "complaint_categories.json"))

    def department_name(self, key: str | None) -> str:
        return self.departments.get(key, {}).get("name", key or "?")

    def category_label(self, key: str | None) -> str:
        return self.categories.get(key, {}).get("label", key or "?")

    def normalise_department(self, value: str | None) -> str | None:
        """Map free text such as 'Heart clinic' or 'cardiology' to a department key."""
        if not value:
            return None
        v = value.strip().lower()
        if v in self.departments:
            return v
        for key, dept in self.departments.items():
            if v == dept["name"].lower() or v in dept["aliases"]:
                return key
        for key, dept in self.departments.items():
            if any(alias in v for alias in dept["aliases"] if len(alias) > 3):
                return key
        return None

    def normalise_category(self, value: str | None) -> str | None:
        if not value:
            return None
        v = value.strip().lower().replace(" ", "_").replace("/", "_")
        if v in self.categories:
            return v
        for key, cat in self.categories.items():
            if value.strip().lower() == cat["label"].lower():
                return key
        return None
