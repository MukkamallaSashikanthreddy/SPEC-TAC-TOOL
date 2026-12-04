from __future__ import annotations
import hashlib
import json
from typing import Any


def canonical_json(value: Any) -> str:
    if hasattr(value, "model_dump"):
        value = value.model_dump(mode="json")
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)


def hash_plan(plan: Any) -> str:
    return hashlib.sha256(canonical_json(plan).encode("utf-8")).hexdigest()
