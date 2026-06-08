from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


@dataclass(frozen=True)
class SourceConfig:
    id: str
    name: str
    type: str
    list_url: str


@dataclass(frozen=True)
class AppConfig:
    user_agent: str
    request_timeout_seconds: int
    max_posts_per_source: int
    max_alerts_per_run: int
    sources: list[SourceConfig]


def load_config(path: str | Path) -> AppConfig:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    sources = [_source_config(item) for item in data.get("sources", [])]
    if not sources:
        raise ValueError("config must define at least one source")

    return AppConfig(
        user_agent=str(data.get("user_agent", "Mozilla/5.0")),
        request_timeout_seconds=int(data.get("request_timeout_seconds", 15)),
        max_posts_per_source=int(data.get("max_posts_per_source", 40)),
        max_alerts_per_run=int(data.get("max_alerts_per_run", 10)),
        sources=sources,
    )


def _source_config(value: Any) -> SourceConfig:
    if not isinstance(value, dict):
        raise ValueError("each source must be a mapping")

    return SourceConfig(
        id=str(value["id"]),
        name=str(value["name"]),
        type=str(value["type"]),
        list_url=str(value["list_url"]),
    )
