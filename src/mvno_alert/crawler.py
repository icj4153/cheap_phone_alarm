from __future__ import annotations

import time
from urllib.parse import urlencode

import requests

from .config import Rules
from .models import PostDetail, PostSummary
from .parser import BASE_URL, parse_detail, parse_list


class DcinsideClient:
    def __init__(self, rules: Rules) -> None:
        self.rules = rules
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": rules.user_agent,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7",
            }
        )

    def fetch_list_pages(self) -> list[PostSummary]:
        posts: list[PostSummary] = []
        seen: set[str] = set()

        for page in range(1, self.rules.pages + 1):
            html = self.fetch_text(self.list_url(page))
            for post in parse_list(html, self.rules.gallery_id):
                if post.post_id in seen:
                    continue
                seen.add(post.post_id)
                posts.append(post)

        return posts

    def fetch_detail(self, post: PostSummary) -> PostDetail:
        return parse_detail(self.fetch_text(post.url), post.url)

    def list_url(self, page: int) -> str:
        query = urlencode({"id": self.rules.gallery_id, "page": page})
        return f"{BASE_URL}/mgallery/board/lists/?{query}"

    def fetch_text(self, url: str) -> str:
        last_error: Exception | None = None
        for attempt in range(1, 4):
            try:
                response = self.session.get(url, timeout=self.rules.request_timeout_seconds)
                if response.status_code in {429, 500, 502, 503, 504} and attempt < 3:
                    time.sleep(attempt)
                    continue
                response.raise_for_status()
                response.encoding = response.encoding or "utf-8"
                return response.text
            except requests.RequestException as exc:
                last_error = exc
                if attempt < 3:
                    time.sleep(attempt)

        raise RuntimeError(f"Failed to fetch {url}: {last_error}") from last_error
