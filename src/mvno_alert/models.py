from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class PostSummary:
    post_id: str
    subject: str
    title: str
    url: str
    author: str | None = None
    created_at: str | None = None
    views: int | None = None
    recommend: int | None = None
    reply_count: int = 0


@dataclass(frozen=True)
class PostDetail:
    post_id: str | None
    title: str
    body: str
    url: str
    created_at: str | None = None


@dataclass(frozen=True)
class PriceSignal:
    raw: str
    amount_krw: int


@dataclass(frozen=True)
class ScoreResult:
    score: int
    should_alert: bool
    has_price: bool
    has_plan_terms: bool
    prices: list[PriceSignal] = field(default_factory=list)
    positive_hits: list[str] = field(default_factory=list)
    negative_hits: list[str] = field(default_factory=list)
    evidence: list[str] = field(default_factory=list)
