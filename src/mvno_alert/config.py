from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


@dataclass(frozen=True)
class Rules:
    gallery_id: str
    pages: int
    user_agent: str
    request_timeout_seconds: int
    score_threshold: int
    price_aliases: dict[str, int]
    candidate_title_keywords: list[str]
    positive_keywords: dict[str, int]
    negative_keywords: dict[str, int]
    required_plan_terms: list[str]


def load_rules(path: str | Path) -> Rules:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    return Rules(
        gallery_id=str(data.get("gallery_id", "mvnogallery")),
        pages=int(data.get("pages", 2)),
        user_agent=str(data.get("user_agent", "Mozilla/5.0")),
        request_timeout_seconds=int(data.get("request_timeout_seconds", 15)),
        score_threshold=int(data.get("score_threshold", 10)),
        price_aliases=_string_int_map(data.get("price_aliases", {})),
        candidate_title_keywords=[str(value) for value in data.get("candidate_title_keywords", [])],
        positive_keywords=_string_int_map(data.get("positive_keywords", {})),
        negative_keywords=_string_int_map(data.get("negative_keywords", {})),
        required_plan_terms=[str(value) for value in data.get("required_plan_terms", [])],
    )


def _string_int_map(value: Any) -> dict[str, int]:
    if not isinstance(value, dict):
        return {}
    return {str(key): int(score) for key, score in value.items()}
