from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class PostSummary:
    source_id: str
    source_name: str
    post_id: str
    title: str
    url: str
    created_at: str | None = None
    author: str | None = None
    views: int | None = None
    recommend: int | None = None
    reply_count: int = 0
    meta: dict[str, str] = field(default_factory=dict)

    @property
    def key(self) -> str:
        return f"{self.source_id}:{self.post_id}"


@dataclass(frozen=True)
class PostDetail:
    summary: PostSummary
    body: str
    external_url: str | None = None
    meta: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class PlanFacts:
    prices: list[str] = field(default_factory=list)
    data: list[str] = field(default_factory=list)
    calls: list[str] = field(default_factory=list)
    texts: list[str] = field(default_factory=list)
    periods: list[str] = field(default_factory=list)
