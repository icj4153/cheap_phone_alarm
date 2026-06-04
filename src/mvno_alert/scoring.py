from __future__ import annotations

import re

from .config import Rules
from .models import PriceSignal, ScoreResult

WON_RE = re.compile(r"(?<!\d)(?:월\s*)?(\d{1,3}(?:,\d{3})+|\d{3,6})\s*원")
DATA_RE = re.compile(r"\d+(?:\.\d+)?\s*(?:gb|기가|mbps|명박)", re.IGNORECASE)
UNLIMITED_RE = re.compile(r"무제한|기본제공")


class Scorer:
    def __init__(self, rules: Rules) -> None:
        self.rules = rules
        alias_pattern = "|".join(re.escape(alias) for alias in sorted(rules.price_aliases, key=len, reverse=True))
        self.alias_re = re.compile(rf"(?<!\d)({alias_pattern})(?!\d)") if alias_pattern else None

    def is_candidate_title(self, title: str) -> bool:
        text = _normalize(title)
        if self.extract_prices(title):
            return True
        return any(keyword.lower() in text for keyword in self.rules.candidate_title_keywords)

    def score(self, title: str, body: str) -> ScoreResult:
        full_text = f"{title}\n{body}"
        normalized = _normalize(full_text)
        prices = self.extract_prices(full_text)

        score = 0
        evidence: list[str] = []
        if prices:
            score += 3
            evidence.append("가격 신호")
            price_bonus = _price_bonus(min(price.amount_krw for price in prices))
            if price_bonus:
                score += price_bonus
                evidence.append(f"저가 보너스 +{price_bonus}")

        has_plan_terms = self.has_plan_terms(full_text)
        if has_plan_terms:
            score += 3
            evidence.append("요금제 조건")
        if DATA_RE.search(full_text):
            score += 2
            evidence.append("데이터량/속도")
        if UNLIMITED_RE.search(full_text):
            score += 2
            evidence.append("무제한/기본제공")

        positive_hits = _keyword_hits(normalized, self.rules.positive_keywords)
        negative_hits = _keyword_hits(normalized, self.rules.negative_keywords)
        for hit in positive_hits:
            score += self.rules.positive_keywords[hit]
        for hit in negative_hits:
            score += self.rules.negative_keywords[hit]

        should_alert = score >= self.rules.score_threshold and bool(prices) and has_plan_terms
        return ScoreResult(
            score=score,
            should_alert=should_alert,
            has_price=bool(prices),
            has_plan_terms=has_plan_terms,
            prices=prices,
            positive_hits=positive_hits,
            negative_hits=negative_hits,
            evidence=evidence,
        )

    def extract_prices(self, text: str) -> list[PriceSignal]:
        prices: list[PriceSignal] = []
        seen: set[tuple[str, int]] = set()

        if self.alias_re is not None:
            for match in self.alias_re.finditer(text):
                raw = match.group(1)
                amount = self.rules.price_aliases[raw]
                key = (raw, amount)
                if key not in seen:
                    seen.add(key)
                    prices.append(PriceSignal(raw=raw, amount_krw=amount))

        for match in WON_RE.finditer(text):
            raw = match.group(0)
            amount = int(match.group(1).replace(",", ""))
            key = (raw, amount)
            if key not in seen:
                seen.add(key)
                prices.append(PriceSignal(raw=raw, amount_krw=amount))

        return prices

    def has_plan_terms(self, text: str) -> bool:
        normalized = _normalize(text)
        if DATA_RE.search(text):
            return True
        concrete_terms = ["데이터", "전화", "통화", "문자", "무제한", "기본제공"]
        hit_count = sum(1 for term in concrete_terms if term in normalized)
        return hit_count >= 2


def _keyword_hits(normalized_text: str, keywords: dict[str, int]) -> list[str]:
    return [keyword for keyword in keywords if keyword.lower() in normalized_text]


def _price_bonus(amount: int) -> int:
    if amount <= 5_000:
        return 4
    if amount <= 10_000:
        return 3
    if amount <= 20_000:
        return 2
    if amount <= 30_000:
        return 1
    return 0


def _normalize(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip().lower()
