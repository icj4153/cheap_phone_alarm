from __future__ import annotations

import argparse
import os
from textwrap import shorten

from .config import load_rules
from .crawler import DcinsideClient
from .models import PostDetail, PostSummary, ScoreResult
from .scoring import Scorer
from .state import load_state, save_state
from .telegram import TelegramClient


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="mvno_alert")
    subparsers = parser.add_subparsers(dest="command", required=True)

    run_parser = subparsers.add_parser("run", help="Check DCInside posts and send Telegram alerts")
    run_parser.add_argument("--state", required=True, help="Path to JSON state file")
    run_parser.add_argument("--config", required=True, help="Path to rules.yml")
    run_parser.add_argument("--dry-run", action="store_true", help="Print messages without sending Telegram alerts")
    run_parser.add_argument("--max-alerts", type=int, default=0, help="Stop after sending this many alerts; 0 means no limit")
    run_parser.add_argument(
        "--alert-existing",
        action="store_true",
        help="Evaluate current list posts even if they were already seen; useful for a one-time manual live alert test",
    )

    args = parser.parse_args(argv)
    if args.command == "run":
        return run(args)
    return 1


def run(args: argparse.Namespace) -> int:
    dry_run = args.dry_run or os.environ.get("DRY_RUN", "").lower() in {"1", "true", "yes", "on"}
    alert_existing = args.alert_existing or os.environ.get("ALERT_EXISTING", "").lower() in {"1", "true", "yes", "on"}
    max_alerts = max(0, int(args.max_alerts))
    rules = load_rules(args.config)
    state, first_run = load_state(args.state)
    client = DcinsideClient(rules)
    scorer = Scorer(rules)

    posts = client.fetch_list_pages()
    if not posts:
        raise RuntimeError("No posts were parsed from DCInside list pages")

    if first_run and not dry_run and not alert_existing:
        for post in posts:
            state.seen_ids.add(post.post_id)
        state.touch()
        save_state(args.state, state)
        print(f"Bootstrap complete: recorded {len(posts)} existing posts without alerts.")
        return 0

    if alert_existing:
        print("Alert existing mode: evaluating current list posts.")
        new_posts = posts
    elif first_run and dry_run:
        print("Dry run first run: evaluating existing posts without saving state.")
        new_posts = posts
    else:
        new_posts = [post for post in posts if post.post_id not in state.seen_ids]
    if not new_posts:
        state.touch()
        if not dry_run:
            save_state(args.state, state)
        print("No new posts.")
        return 0

    alerted = 0
    skipped = 0
    telegram: TelegramClient | None = None

    for post in sorted(new_posts, key=lambda item: int(item.post_id)):
        result: ScoreResult | None = None
        detail: PostDetail | None = None

        if scorer.is_candidate_title(post.title):
            detail = client.fetch_detail(post)
            result = scorer.score(post.title, detail.body)
            print(f"Candidate {post.post_id}: score={result.score}, alert={result.should_alert}, title={post.title}")
        else:
            print(f"Skip {post.post_id}: title has no price/plan signal, title={post.title}")

        if result and detail and result.should_alert and post.post_id not in state.notified_ids:
            message = format_alert_message(post, detail, result)
            if dry_run:
                print("\n--- DRY RUN TELEGRAM MESSAGE ---")
                print(message)
                print("--- END MESSAGE ---\n")
            else:
                if telegram is None:
                    telegram = TelegramClient.from_env()
                telegram.send_message(message)
            state.notified_ids.add(post.post_id)
            alerted += 1
            if max_alerts and alerted >= max_alerts:
                print(f"Max alerts reached: {max_alerts}")
                state.seen_ids.add(post.post_id)
                break
        else:
            skipped += 1

        state.seen_ids.add(post.post_id)

    state.touch()
    if not dry_run:
        save_state(args.state, state)

    print(f"Done: {alerted} alerted, {skipped} skipped, {len(new_posts)} new posts checked.")
    return 0


def format_alert_message(post: PostSummary, detail: PostDetail, result: ScoreResult) -> str:
    prices = ", ".join(_format_price(price.amount_krw) for price in result.prices)
    positive = ", ".join(result.positive_hits[:8]) or "없음"
    negative = ", ".join(result.negative_hits[:8]) or "없음"
    evidence = ", ".join(result.evidence) or "없음"
    snippet = shorten(detail.body.replace("\n", " "), width=500, placeholder="...")

    lines = [
        "알뜰폰 요금제 후보",
        "",
        post.title,
        f"점수: {result.score}",
        f"가격: {prices or '감지 실패'}",
        f"가산 신호: {positive}",
        f"감점 신호: {negative}",
        f"근거: {evidence}",
    ]
    if post.created_at:
        lines.append(f"작성: {post.created_at}")
    if post.views is not None:
        lines.append(f"조회/추천/댓글: {post.views}/{post.recommend or 0}/{post.reply_count}")
    if snippet:
        lines.extend(["", snippet])
    lines.extend(["", post.url])
    return "\n".join(lines)


def _format_price(amount: int) -> str:
    return f"{amount:,}원"
