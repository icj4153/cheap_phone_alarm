from __future__ import annotations

import re
from html import unescape
from urllib.parse import parse_qs, urljoin, urlparse

from bs4 import BeautifulSoup

from .config import SourceConfig
from .models import PostDetail, PostSummary

FMKOREA_BASE = "https://www.fmkorea.com"
FINGPU_BASE = "https://www.fingpu.com"


def parse_list(html: str, source: SourceConfig, limit: int) -> list[PostSummary]:
    if source.type == "fmkorea_hotdeal":
        return parse_fmkorea_hotdeal_list(html, source, limit)
    if source.type == "fingpu_mvno":
        return parse_fingpu_mvno_list(html, source, limit)
    raise ValueError(f"unknown source type: {source.type}")


def parse_detail(html: str, summary: PostSummary) -> PostDetail:
    if summary.source_id == "fmkorea_hotdeal":
        return parse_fmkorea_hotdeal_detail(html, summary)
    if summary.source_id == "fingpu_mvno":
        return parse_fingpu_mvno_detail(html, summary)
    return PostDetail(summary=summary, body=_meta_description(BeautifulSoup(html, "html.parser")))


def parse_fmkorea_hotdeal_list(html: str, source: SourceConfig, limit: int) -> list[PostSummary]:
    soup = BeautifulSoup(html, "html.parser")
    posts: list[PostSummary] = []
    seen: set[str] = set()

    for item in soup.select("li.li"):
        title_link = item.select_one("h3.title a[href]")
        title_node = item.select_one("h3.title .ellipsis-target")
        if title_link is None or title_node is None:
            continue

        href = title_link.get("href") or ""
        post_id = _fmkorea_post_id(href)
        if not post_id or post_id in seen:
            continue

        title = _clean_text(title_node.get_text(" ", strip=True))
        if "알뜰폰" not in title:
            continue

        meta = _fmkorea_hotdeal_meta(item)
        seen.add(post_id)
        posts.append(
            PostSummary(
                source_id=source.id,
                source_name=source.name,
                post_id=post_id,
                title=title,
                url=urljoin(FMKOREA_BASE, href),
                created_at=_clean_text(_node_text(item.select_one(".regdate"))) or None,
                author=_author_text(item),
                recommend=_parse_int(_node_text(item.select_one(".pc_voted_count .count"))),
                reply_count=_parse_int(_node_text(item.select_one(".comment_count"))) or 0,
                meta=meta,
            )
        )
        if len(posts) >= limit:
            break

    return posts


def parse_fingpu_mvno_list(html: str, source: SourceConfig, limit: int) -> list[PostSummary]:
    soup = BeautifulSoup(html, "html.parser")
    posts: list[PostSummary] = []

    for row in soup.select("#bo_list tbody tr"):
        if "bo_notice" in row.get("class", []):
            continue

        link = row.select_one("td.td_subject a[href]")
        if link is None:
            continue

        href = link.get("href") or ""
        post_id = _query_value(href, "wr_id")
        if not post_id:
            continue

        posts.append(
            PostSummary(
                source_id=source.id,
                source_name=source.name,
                post_id=post_id,
                title=_clean_text(link.get_text(" ", strip=True)),
                url=urljoin(FINGPU_BASE, href),
                created_at=_clean_text(_node_text(row.select_one("td.d_date"))) or None,
                author=_clean_text(_node_text(row.select_one("td.d_name"))) or None,
                views=_parse_int(_node_text(row.select_one("td.d_view"))),
                recommend=_parse_int(_node_text(row.select_one("td.d_good"))),
                meta={},
            )
        )
        if len(posts) >= limit:
            break

    return posts


def parse_fmkorea_hotdeal_detail(html: str, summary: PostSummary) -> PostDetail:
    soup = BeautifulSoup(html, "html.parser")
    body_node = soup.select_one(".rd_body article .xe_content")
    meta = dict(summary.meta)
    meta.update(_fmkorea_detail_table(soup))
    body = _clean_text(body_node.get_text(" ", strip=True) if body_node else _meta_description(soup))
    external_link = soup.select_one(".hotdeal_url[href]")
    return PostDetail(
        summary=summary,
        body=body,
        external_url=str(external_link.get("href")) if external_link else None,
        meta=meta,
    )


def parse_fingpu_mvno_detail(html: str, summary: PostSummary) -> PostDetail:
    soup = BeautifulSoup(html, "html.parser")
    body_node = soup.select_one("#bo_v_con")
    pros = _clean_text(_node_text(soup.select_one(".speech-bubble.pros")))
    cons = _clean_text(_node_text(soup.select_one(".speech-bubble.cons")))
    meta = dict(summary.meta)
    if pros:
        meta["장점"] = _strip_label(pros, "장점")
    if cons:
        meta["단점"] = _strip_label(cons, "단점")

    external_link = None
    for link in soup.select("#bo_v_con a[href]"):
        href = str(link.get("href") or "")
        if href.startswith("http") and "fingpu.com" not in href:
            external_link = href
            break

    return PostDetail(
        summary=summary,
        body=_clean_text(body_node.get_text(" ", strip=True) if body_node else _meta_description(soup)),
        external_url=external_link,
        meta=meta,
    )


def _fmkorea_hotdeal_meta(item) -> dict[str, str]:
    meta: dict[str, str] = {}
    info = _clean_text(_node_text(item.select_one(".hotdeal_info")))
    for label in ["쇼핑몰", "가격", "배송"]:
        match = re.search(rf"{label}:\s*([^/]+)", info)
        if match:
            meta[label] = _clean_text(match.group(1))
    return meta


def _fmkorea_detail_table(soup: BeautifulSoup) -> dict[str, str]:
    meta: dict[str, str] = {}
    for row in soup.select("table.hotdeal_table tr"):
        key = _clean_text(_node_text(row.select_one("th")))
        value = _clean_text(_node_text(row.select_one("td")))
        if key and value:
            meta[key] = value
    return meta


def _fmkorea_post_id(href: str) -> str | None:
    query_id = _query_value(href, "document_srl")
    if query_id:
        return query_id
    path = urlparse(href).path.strip("/")
    return path if path.isdigit() else None


def _query_value(url: str, key: str) -> str | None:
    values = parse_qs(urlparse(unescape(url)).query).get(key)
    return values[0] if values else None


def _author_text(item) -> str | None:
    text = _clean_text(_node_text(item.select_one(".author")))
    return text.lstrip("/ ").strip() or None


def _meta_description(soup: BeautifulSoup) -> str:
    node = soup.select_one('meta[property="og:description"]') or soup.select_one('meta[name="description"]')
    return str(node.get("content") or "") if node else ""


def _node_text(node) -> str:
    return node.get_text(" ", strip=True) if node else ""


def _parse_int(value: str) -> int | None:
    digits = re.sub(r"[^0-9-]", "", value or "")
    if not digits or digits == "-":
        return None
    return int(digits)


def _clean_text(value: str | None) -> str:
    if not value:
        return ""
    return re.sub(r"\s+", " ", unescape(value)).strip()


def _strip_label(value: str, label: str) -> str:
    cleaned = re.sub(r"^[^\w가-힣]+", "", value).strip()
    return re.sub(rf"^{re.escape(label)}\s*:\s*", "", cleaned).strip()
