from __future__ import annotations

import argparse
import os
import re
from textwrap import shorten

from .config import load_config
from .crawler import HttpClient, SourceCrawler
from .models import PlanFacts, PostDetail, PostSummary
from .state import load_state, save_state
from .telegram import TelegramClient


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="mvno_alert")
    subparsers = parser.add_subparsers(dest="command", required=True)

    run_parser = subparsers.add_parser("run", help="Check MVNO sources and send Telegram alerts")
    run_parser.add_argument("--state", required=True, help="Path to JSON state file")
    run_parser.add_argument("--config", required=True, help="Path to rules.yml")
    run_parser.add_argument("--dry-run", action="store_true", help="Print messages without sending Telegram alerts")
    run_parser.add_argument(
        "--alert-existing",
        action="store_true",
        help="Evaluate current list posts even if the source is not bootstrapped; useful for manual live tests",
    )
    run_parser.add_argument("--max-alerts", type=int, default=None, help="Maximum alerts to send this run")

    args = parser.parse_args(argv)
    if args.command == "run":
        return run(args)
    return 1


def run(args: argparse.Namespace) -> int:
    dry_run = args.dry_run or os.environ.get("DRY_RUN", "").lower() in {"1", "true", "yes", "on"}
    alert_existing = args.alert_existing or os.environ.get("ALERT_EXISTING", "").lower() in {"1", "true", "yes", "on"}

    config = load_config(args.config)
    max_alerts = config.max_alerts_per_run if args.max_alerts is None else max(0, int(args.max_alerts))
    state, _ = load_state(args.state)
    crawler = SourceCrawler(config, HttpClient(config))

    new_posts: list[PostSummary] = []
    bootstrapped_sources: list[str] = []
    failed_sources: list[str] = []

    for source in config.sources:
        try:
            posts = crawler.fetch_list(source)
        except Exception as exc:
            failed_sources.append(source.name)
            print(f"{source.name}: failed to fetch list: {exc}")
            continue

        print(f"{source.name}: parsed {len(posts)} posts")

        if not alert_existing and source.id not in state.initialized_sources:
            for post in posts:
                state.seen_ids.add(post.key)
            state.initialized_sources.add(source.id)
            bootstrapped_sources.append(source.name)
            print(f"{source.name}: bootstrapped existing posts without alerts")
            continue

        for post in posts:
            if post.key not in state.seen_ids:
                new_posts.append(post)

    alerted = 0
    telegram: TelegramClient | None = None
    for post in sorted(new_posts, key=_sort_post):
        try:
            detail = crawler.fetch_detail(post)
        except Exception as exc:
            print(f"{post.source_name}: failed to fetch detail for {post.post_id}: {exc}")
            detail = PostDetail(
                summary=post,
                body="본문을 읽지 못했습니다. 원문 링크에서 직접 확인해 주세요.",
            )

        message = format_alert_message(detail)
        telegram = send_or_print(message, dry_run=dry_run, telegram=telegram)
        state.seen_ids.add(post.key)
        state.notified_ids.add(post.key)
        alerted += 1

        if max_alerts and alerted >= max_alerts:
            print(f"Max alerts reached: {max_alerts}")
            break

    state.touch()
    if not dry_run:
        save_state(args.state, state)

    print(
        f"Done: {alerted} alerted, {len(new_posts)} new posts found, "
        f"{len(bootstrapped_sources)} sources bootstrapped, {len(failed_sources)} sources failed."
    )
    return 0


def send_or_print(message: str, *, dry_run: bool, telegram: TelegramClient | None) -> TelegramClient | None:
    if dry_run:
        print("\n--- DRY RUN TELEGRAM MESSAGE ---")
        print(message)
        print("--- END MESSAGE ---\n")
        return telegram

    if telegram is None:
        telegram = TelegramClient.from_env()
    telegram.send_message(message)
    return telegram


def format_alert_message(detail: PostDetail) -> str:
    post = detail.summary
    facts = extract_plan_facts(_facts_text(detail))
    snippet = shorten(detail.body.replace("\n", " "), width=420, placeholder="...")
    meta = {**post.meta, **detail.meta}

    lines = [
        "알뜰폰 새 글",
        "",
        f"[{post.source_name}] {post.title}",
    ]
    if post.created_at:
        lines.append(f"작성: {post.created_at}")

    summary_parts = []
    if facts.prices:
        summary_parts.append(f"가격 {', '.join(facts.prices[:3])}")
    if facts.data:
        summary_parts.append(f"데이터 {', '.join(facts.data[:3])}")
    if facts.calls:
        summary_parts.append(f"통화 {', '.join(facts.calls[:2])}")
    if facts.texts:
        summary_parts.append(f"문자 {', '.join(facts.texts[:2])}")
    if facts.periods:
        summary_parts.append(f"기간 {', '.join(facts.periods[:2])}")
    if summary_parts:
        lines.extend(["", "요약: " + " / ".join(summary_parts)])

    meta_lines = _meta_lines(meta)
    if meta_lines:
        lines.extend(["", *meta_lines])

    if snippet:
        lines.extend(["", snippet])

    if detail.external_url:
        lines.extend(["", f"신청/원문 링크: {detail.external_url}"])
    lines.append(post.url)
    return "\n".join(lines)


def extract_plan_facts(text: str) -> PlanFacts:
    normalized = text.replace("ｍ", "m").replace("Ｍ", "M")
    prices = _unique(re.findall(r"(?<![\d.])(?:월\s*)?\d{1,3}(?:,\d{3})*\s*원|(?<![\d.])\d{2,5}\s*원", normalized))
    data = _unique(
        re.findall(
            r"\d+(?:\.\d+)?\s*(?:GB|G\b|기가|MBPS|Mbps|mbps|mb\b|명박)|매일\s*\d+(?:\.\d+)?\s*(?:GB|기가)",
            normalized,
            flags=re.IGNORECASE,
        )
    )
    calls = _unique(
        re.findall(r"통화\s*\d+\s*분|음성\s*\d+\s*분|\d+\s*분|통화무제한|통화기본|통무|음성자유", normalized)
    )
    texts = _unique(re.findall(r"문자\s*\d+\s*건|\d+\s*건|문자무제한|문자기본|문무|기본제공", normalized))
    periods = _unique(re.findall(r"평생|무약정|\d+\s*개월|\d+\s*일차", normalized))
    return PlanFacts(
        prices=[_compact(value) for value in prices],
        data=[_compact(value) for value in data],
        calls=[_compact(value) for value in calls],
        texts=[_compact(value) for value in texts],
        periods=[_compact(value) for value in periods],
    )


def _meta_text(detail: PostDetail) -> str:
    return " ".join([*detail.summary.meta.values(), *detail.meta.values()])


def _facts_text(detail: PostDetail) -> str:
    body_lead = re.split(r"요금제\s*상세설명|초과요율|유의사항", detail.body, maxsplit=1)[0]
    return f"{detail.summary.title}\n{_meta_text(detail)}\n{body_lead[:300]}"


def _meta_lines(meta: dict[str, str]) -> list[str]:
    lines = []
    for key in ["쇼핑몰", "가격", "배송", "장점", "단점"]:
        value = meta.get(key)
        if value:
            lines.append(f"{key}: {value}")
    return lines


def _sort_post(post: PostSummary) -> tuple[str, int, int | str]:
    if post.post_id.isdigit():
        return (post.source_id, 0, int(post.post_id))
    return (post.source_id, 1, post.post_id)


def _unique(values: list[str]) -> list[str]:
    seen = set()
    result = []
    for value in values:
        compact = _compact(value)
        key = compact.lower()
        if compact and key not in seen:
            seen.add(key)
            result.append(compact)
    return result


def _compact(value: str) -> str:
    return re.sub(r"\s+", "", value).strip()
