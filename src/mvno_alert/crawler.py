from __future__ import annotations

import time

import requests

from .config import AppConfig, SourceConfig
from .models import PostDetail, PostSummary
from .parser import parse_detail, parse_list


class HttpClient:
    def __init__(self, config: AppConfig) -> None:
        self.config = config
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": config.user_agent,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7",
                "Referer": "https://www.google.com/",
            }
        )

    def fetch_text(self, url: str) -> str:
        last_error: Exception | None = None
        for attempt in range(1, 4):
            try:
                response = self.session.get(url, timeout=self.config.request_timeout_seconds)
                if response.status_code in {429, 430, 500, 502, 503, 504} and attempt < 3:
                    time.sleep(attempt * 2)
                    continue
                response.raise_for_status()
                response.encoding = response.encoding or "utf-8"
                return response.text
            except requests.RequestException as exc:
                last_error = exc
                if attempt < 3:
                    time.sleep(attempt * 2)

        raise RuntimeError(f"Failed to fetch {url}: {last_error}") from last_error


class SourceCrawler:
    def __init__(self, config: AppConfig, http: HttpClient) -> None:
        self.config = config
        self.http = http

    def fetch_list(self, source: SourceConfig) -> list[PostSummary]:
        html = self.http.fetch_text(source.list_url)
        return parse_list(html, source, self.config.max_posts_per_source)

    def fetch_detail(self, summary: PostSummary) -> PostDetail:
        html = self.http.fetch_text(summary.url)
        return parse_detail(html, summary)
