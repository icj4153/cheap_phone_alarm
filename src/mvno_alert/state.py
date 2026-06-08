from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path


@dataclass
class AlertState:
    seen_ids: set[str] = field(default_factory=set)
    notified_ids: set[str] = field(default_factory=set)
    initialized_sources: set[str] = field(default_factory=set)
    last_checked_at: str | None = None

    def touch(self) -> None:
        self.last_checked_at = datetime.now(timezone.utc).isoformat(timespec="seconds")

    def to_json(self) -> dict[str, object]:
        return {
            "seen_ids": _sorted_ids(self.seen_ids),
            "notified_ids": _sorted_ids(self.notified_ids),
            "initialized_sources": sorted(self.initialized_sources),
            "last_checked_at": self.last_checked_at,
        }


def load_state(path: str | Path) -> tuple[AlertState, bool]:
    state_path = Path(path)
    if not state_path.exists():
        return AlertState(), True

    content = state_path.read_text(encoding="utf-8").strip()
    if not content:
        return AlertState(), True

    data = json.loads(content)
    return (
        AlertState(
            seen_ids={str(value) for value in data.get("seen_ids", [])},
            notified_ids={str(value) for value in data.get("notified_ids", [])},
            initialized_sources={str(value) for value in data.get("initialized_sources", [])},
            last_checked_at=data.get("last_checked_at"),
        ),
        False,
    )


def save_state(path: str | Path, state: AlertState) -> None:
    state_path = Path(path)
    state_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = state_path.with_suffix(f"{state_path.suffix}.tmp")
    tmp_path.write_text(
        json.dumps(state.to_json(), ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    tmp_path.replace(state_path)


def _sorted_ids(values: set[str]) -> list[str]:
    return sorted(values, key=_id_sort_key)


def _id_sort_key(value: str) -> tuple[int, str, int | str]:
    source, _, post_id = value.partition(":")
    if post_id.isdigit():
        return (0, source, int(post_id))
    if value.isdigit():
        return (0, "", int(value))
    return (1, source, post_id or value)
