from pathlib import Path
from types import SimpleNamespace

from mvno_alert import cli
from mvno_alert.config import AppConfig, SourceConfig
from mvno_alert.models import PostDetail, PostSummary
from mvno_alert.state import AlertState, save_state


class FakeCrawler:
    lists: dict[str, list[PostSummary]] = {}
    details: dict[str, PostDetail] = {}

    def __init__(self, config, http):
        self.config = config
        self.http = http

    def fetch_list(self, source):
        value = self.lists[source.id]
        if isinstance(value, Exception):
            raise value
        return value

    def fetch_detail(self, summary):
        value = self.details[summary.key]
        if isinstance(value, Exception):
            raise value
        return value


class FakeTelegram:
    sent: list[str] = []

    @classmethod
    def from_env(cls):
        return cls()

    def send_message(self, text):
        self.sent.append(text)


def fake_config():
    return AppConfig(
        user_agent="test",
        request_timeout_seconds=1,
        max_posts_per_source=10,
        max_alerts_per_run=10,
        sources=[
            SourceConfig(id="fmkorea_hotdeal", name="펨코 핫딜", type="fmkorea_hotdeal", list_url=""),
            SourceConfig(id="fingpu_mvno", name="핑프 알뜰폰", type="fingpu_mvno", list_url=""),
        ],
    )


def args(state_path: Path, dry_run: bool = False, alert_existing: bool = False, max_alerts=None):
    return SimpleNamespace(
        state=str(state_path),
        config="ignored.yml",
        dry_run=dry_run,
        alert_existing=alert_existing,
        max_alerts=max_alerts,
    )


def post(source_id: str, source_name: str, post_id: str, title: str) -> PostSummary:
    return PostSummary(
        source_id=source_id,
        source_name=source_name,
        post_id=post_id,
        title=title,
        url=f"https://example.test/{post_id}",
    )


def setup_fakes(monkeypatch, lists, details):
    FakeCrawler.lists = lists
    FakeCrawler.details = details
    FakeTelegram.sent = []
    monkeypatch.setattr(cli, "load_config", lambda _: fake_config())
    monkeypatch.setattr(cli, "HttpClient", lambda config: object())
    monkeypatch.setattr(cli, "SourceCrawler", FakeCrawler)
    monkeypatch.setattr(cli, "TelegramClient", FakeTelegram)
    monkeypatch.delenv("DRY_RUN", raising=False)


def test_first_run_bootstraps_each_source_without_alerts(tmp_path, monkeypatch):
    state_path = tmp_path / "state.json"
    fm = post("fmkorea_hotdeal", "펨코 핫딜", "100", "알뜰폰 5GB 평생 790원")
    fp = post("fingpu_mvno", "핑프 알뜰폰", "59", "[아이즈] 5GB 800원")
    setup_fakes(
        monkeypatch,
        {"fmkorea_hotdeal": [fm], "fingpu_mvno": [fp]},
        {},
    )

    assert cli.run(args(state_path)) == 0

    assert FakeTelegram.sent == []
    saved = state_path.read_text(encoding="utf-8")
    assert "fmkorea_hotdeal" in saved
    assert "fingpu_mvno" in saved
    assert "fmkorea_hotdeal:100" in saved


def test_new_posts_send_summary_and_record_state(tmp_path, monkeypatch):
    state_path = tmp_path / "state.json"
    save_state(
        state_path,
        AlertState(
            seen_ids={"fmkorea_hotdeal:100"},
            initialized_sources={"fmkorea_hotdeal", "fingpu_mvno"},
        ),
    )
    fm_old = post("fmkorea_hotdeal", "펨코 핫딜", "100", "기존 글")
    fp_new = post("fingpu_mvno", "핑프 알뜰폰", "59", "[아이즈] 아이즈 (100분/5GB) (800원)")
    detail = PostDetail(summary=fp_new, body="100분 5GB 월 800원", meta={"장점": "싸다"})
    setup_fakes(
        monkeypatch,
        {"fmkorea_hotdeal": [fm_old], "fingpu_mvno": [fp_new]},
        {fp_new.key: detail},
    )

    assert cli.run(args(state_path)) == 0

    assert len(FakeTelegram.sent) == 1
    assert "핑프 알뜰폰" in FakeTelegram.sent[0]
    assert "800원" in FakeTelegram.sent[0]
    assert "fingpu_mvno:59" in state_path.read_text(encoding="utf-8")


def test_alert_existing_manual_mode_sends_current_posts(tmp_path, monkeypatch):
    state_path = tmp_path / "state.json"
    fm = post("fmkorea_hotdeal", "펨코 핫딜", "100", "알뜰폰 5GB 평생 790원")
    detail = PostDetail(summary=fm, body="5GB 300분 문자100건 평생 790원")
    setup_fakes(
        monkeypatch,
        {"fmkorea_hotdeal": [fm], "fingpu_mvno": []},
        {fm.key: detail},
    )

    assert cli.run(args(state_path, alert_existing=True, max_alerts=1)) == 0

    assert len(FakeTelegram.sent) == 1
    assert "알뜰폰 새 글" in FakeTelegram.sent[0]


def test_dry_run_does_not_save_state(tmp_path, monkeypatch):
    state_path = tmp_path / "state.json"
    save_state(state_path, AlertState(initialized_sources={"fmkorea_hotdeal", "fingpu_mvno"}))
    before = state_path.read_text(encoding="utf-8")
    fm = post("fmkorea_hotdeal", "펨코 핫딜", "100", "알뜰폰 5GB 평생 790원")
    detail = PostDetail(summary=fm, body="5GB 300분 문자100건 평생 790원")
    setup_fakes(
        monkeypatch,
        {"fmkorea_hotdeal": [fm], "fingpu_mvno": []},
        {fm.key: detail},
    )

    assert cli.run(args(state_path, dry_run=True)) == 0

    assert state_path.read_text(encoding="utf-8") == before


def test_max_alerts_limits_messages(tmp_path, monkeypatch):
    state_path = tmp_path / "state.json"
    save_state(state_path, AlertState(initialized_sources={"fmkorea_hotdeal", "fingpu_mvno"}))
    first = post("fingpu_mvno", "핑프 알뜰폰", "59", "첫 글 800원")
    second = post("fingpu_mvno", "핑프 알뜰폰", "60", "둘째 글 900원")
    setup_fakes(
        monkeypatch,
        {"fmkorea_hotdeal": [], "fingpu_mvno": [first, second]},
        {
            first.key: PostDetail(summary=first, body="5GB 800원"),
            second.key: PostDetail(summary=second, body="6GB 900원"),
        },
    )

    assert cli.run(args(state_path, max_alerts=1)) == 0

    assert len(FakeTelegram.sent) == 1
    saved = state_path.read_text(encoding="utf-8")
    assert "fingpu_mvno:59" in saved
    assert "fingpu_mvno:60" not in saved


def test_list_failure_does_not_stop_other_sources(tmp_path, monkeypatch):
    state_path = tmp_path / "state.json"
    save_state(state_path, AlertState(initialized_sources={"fmkorea_hotdeal", "fingpu_mvno"}))
    fp_new = post("fingpu_mvno", "핑프 알뜰폰", "59", "[아이즈] 5GB 800원")
    setup_fakes(
        monkeypatch,
        {"fmkorea_hotdeal": RuntimeError("blocked"), "fingpu_mvno": [fp_new]},
        {fp_new.key: PostDetail(summary=fp_new, body="5GB 800원")},
    )

    assert cli.run(args(state_path)) == 0

    assert len(FakeTelegram.sent) == 1
    assert "fingpu_mvno:59" in state_path.read_text(encoding="utf-8")


def test_detail_failure_sends_title_only_fallback(tmp_path, monkeypatch):
    state_path = tmp_path / "state.json"
    save_state(state_path, AlertState(initialized_sources={"fmkorea_hotdeal", "fingpu_mvno"}))
    fm = post("fmkorea_hotdeal", "펨코 핫딜", "100", "알뜰폰 5GB 평생 790원")
    setup_fakes(
        monkeypatch,
        {"fmkorea_hotdeal": [fm], "fingpu_mvno": []},
        {fm.key: RuntimeError("blocked")},
    )

    assert cli.run(args(state_path)) == 0

    assert len(FakeTelegram.sent) == 1
    assert "본문을 읽지 못했습니다" in FakeTelegram.sent[0]
    assert "fmkorea_hotdeal:100" in state_path.read_text(encoding="utf-8")
