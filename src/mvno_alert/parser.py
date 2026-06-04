from __future__ import annotations

import json
import re
from html import unescape
from urllib.parse import urljoin, urlparse, parse_qs

from bs4 import BeautifulSoup

from .models import PostDetail, PostSummary

BASE_URL = "https://gall.dcinside.com"


def parse_list(html: str, gallery_id: str) -> list[PostSummary]:
    soup = BeautifulSoup(html, "html.parser")
    posts: list[PostSummary] = []

    for row in soup.select("tr.us-post[data-no]"):
        post_id = (row.get("data-no") or "").strip()
        if not post_id.isdigit():
            continue

        subject = _clean_text(_node_text(row.select_one("td.gall_subject")))
        data_type = row.get("data-type") or ""
        if "notice" in data_type or subject == "공지":
            continue

        title_link = _find_title_link(row)
        if title_link is None:
            continue

        href = title_link.get("href") or ""
        url = urljoin(BASE_URL, href)
        title = _clean_text(title_link.get_text(" ", strip=True))
        if not title:
            continue

        posts.append(
            PostSummary(
                post_id=post_id,
                subject=subject,
                title=title,
                url=url,
                author=(row.select_one("td.gall_writer") or {}).get("data-nick"),
                created_at=_date_value(row.select_one("td.gall_date")),
                views=_parse_int(_node_text(row.select_one("td.gall_count"))),
                recommend=_parse_int(_node_text(row.select_one("td.gall_recommend"))),
                reply_count=_parse_int(_node_text(row.select_one(".reply_num"))) or 0,
            )
        )

    return posts


def parse_detail(html: str, url: str = "") -> PostDetail:
    soup = BeautifulSoup(html, "html.parser")
    title = _detail_title(soup)
    body = _write_div_body(soup) or _json_ld_body(soup) or _meta_description(soup)
    return PostDetail(
        post_id=_post_id_from_url(url),
        title=title,
        body=_clean_text(body),
        url=url,
        created_at=_date_value(soup.select_one(".gall_date")),
    )


def _find_title_link(row) -> object | None:
    for link in row.select("td.gall_tit a[href]"):
        href = link.get("href") or ""
        if "/board/view/" in href:
            return link
    return None


def _detail_title(soup: BeautifulSoup) -> str:
    head = _node_text(soup.select_one(".title_headtext"))
    subject = _node_text(soup.select_one(".title_subject"))
    title = " ".join(part for part in [head, subject] if part)
    if title:
        return _clean_text(title)

    page_title = _node_text(soup.select_one("title"))
    return _clean_text(page_title.split(" - ")[0]) if page_title else ""


def _write_div_body(soup: BeautifulSoup) -> str:
    write_div = soup.select_one(".write_div")
    if write_div is None:
        return ""
    return write_div.get_text("\n", strip=True)


def _json_ld_body(soup: BeautifulSoup) -> str:
    for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
        raw = script.string or script.get_text()
        if not raw.strip():
            continue
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if isinstance(data, dict) and data.get("articleBody"):
            return str(data["articleBody"])
    return ""


def _meta_description(soup: BeautifulSoup) -> str:
    node = soup.select_one('meta[property="og:description"]') or soup.select_one('meta[name="description"]')
    if node is None:
        return ""
    return str(node.get("content") or "")


def _date_value(node) -> str | None:
    if node is None:
        return None
    title = node.get("title") if hasattr(node, "get") else None
    return _clean_text(title or _node_text(node)) or None


def _node_text(node) -> str:
    if node is None:
        return ""
    return node.get_text(" ", strip=True)


def _parse_int(value: str) -> int | None:
    digits = re.sub(r"[^0-9]", "", value or "")
    return int(digits) if digits else None


def _post_id_from_url(url: str) -> str | None:
    if not url:
        return None
    query = parse_qs(urlparse(url).query)
    value = query.get("no")
    return value[0] if value else None


def _clean_text(value: str | None) -> str:
    if not value:
        return ""
    return re.sub(r"\s+", " ", unescape(value)).strip()
