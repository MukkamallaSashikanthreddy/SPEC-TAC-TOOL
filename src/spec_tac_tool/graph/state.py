from __future__ import annotations
from typing import TypedDict, Any


class AnalysisState(TypedDict, total=False):
    request: dict[str, Any]
    dataset: dict[str, Any]
    dataset_profile: dict[str, Any]
    plan: dict[str, Any]
    warnings: list[str]
    errors: list[str]
    status: str
