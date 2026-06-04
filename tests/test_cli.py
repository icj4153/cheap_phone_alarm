from pathlib import Path
from types import SimpleNamespace

from mvno_alert import cli
from mvno_alert.models import PostDetail, PostSummary
from mvno_alert.state import AlertState, save_state


ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config" / "rules.yml"


class FakeClient:
    posts: list[PostSummary] = []
    details: dict[str, PostDetail] = {}

    def __init__(self, rules):
        self.rules = rules

    def fetch_list_pages(self):
        return self.posts

    def fetch_detail(self, post):
        return self.details[post.post_id]


class FakeTelegram:
    sent: list[str] = []

    @classmethod
    def from_env(cls):
        return cls()

    def send_message(self, text):
        self.sent.append(text)


def args(state_path: Path, dry_run: bool = False, alert_existing: bool = False):
    return SimpleNamespace(
        state=str(state_path),
        config=str(CONFIG),
        dry_run=dry_run,
        alert_existing=alert_existing,
        max_alerts=0,
    )


def test_first_run_bootstraps_without_alerts(tmp_path, monkeypatch):
    state_path = tmp_path / "state.json"
    FakeClient.posts = [
        PostSummary(post_id="10", subject="일반", title="253 대란", url="https://example.test/10"),
    ]
    FakeClient.details = {}
    FakeTelegram.sent = []
    monkeypatch.setattr(cli, "DcinsideClient", FakeClient)
    monkeypatch.setattr(cli, "TelegramClient", FakeTelegram)
    monkeypatch.delenv("DRY_RUN", raising=False)

    assert cli.run(args(state_path)) == 0

    assert state_path.exists()
    assert FakeTelegram.sent == []
    assert '"10"' in state_path.read_text(encoding="utf-8")


def test_dry_run_prints_message_without_telegram_or_state_save(tmp_path, monkeypatch, capsys):
    state_path = tmp_path / "state.json"
    save_state(state_path, AlertState(seen_ids={"1"}))
    before = state_path.read_text(encoding="utf-8")
    FakeClient.posts = [
        PostSummary(post_id="2", subject="일반", title="핀다 2970 대란", url="https://example.test/2"),
    ]
    FakeClient.details = {
        "2": PostDetail(
            post_id="2",
            title="핀다 2970 대란",
            body="전화 문자 무제한에 월 5gb lte + 1Mbps 평생 이용가능",
            url="https://example.test/2",
        )
    }
    FakeTelegram.sent = []
    monkeypatch.setattr(cli, "DcinsideClient", FakeClient)
    monkeypatch.setattr(cli, "TelegramClient", FakeTelegram)
    monkeypatch.delenv("DRY_RUN", raising=False)

    assert cli.run(args(state_path, dry_run=True)) == 0

    output = capsys.readouterr().out
    assert "DRY RUN TELEGRAM MESSAGE" in output
    assert "핀다 2970 대란" in output
    assert FakeTelegram.sent == []
    assert state_path.read_text(encoding="utf-8") == before


def test_sends_telegram_and_records_state(tmp_path, monkeypatch):
    state_path = tmp_path / "state.json"
    save_state(state_path, AlertState(seen_ids={"1"}))
    FakeClient.posts = [
        PostSummary(post_id="2", subject="일반", title="253 대란", url="https://example.test/2"),
    ]
    FakeClient.details = {
        "2": PostDetail(
            post_id="2",
            title="253 대란",
            body="5g 150gb 데이터 전화, 문자 무제한 25,300원 평생 이용가능",
            url="https://example.test/2",
        )
    }
    FakeTelegram.sent = []
    monkeypatch.setattr(cli, "DcinsideClient", FakeClient)
    monkeypatch.setattr(cli, "TelegramClient", FakeTelegram)
    monkeypatch.delenv("DRY_RUN", raising=False)

    assert cli.run(args(state_path)) == 0

    assert len(FakeTelegram.sent) == 1
    saved = state_path.read_text(encoding="utf-8")
    assert '"2"' in saved
    assert "notified_ids" in saved


def test_alert_existing_sends_for_already_seen_post(tmp_path, monkeypatch):
    state_path = tmp_path / "state.json"
    save_state(state_path, AlertState(seen_ids={"2"}))
    FakeClient.posts = [
        PostSummary(post_id="2", subject="일반", title="핀다 2970 대란", url="https://example.test/2"),
    ]
    FakeClient.details = {
        "2": PostDetail(
            post_id="2",
            title="핀다 2970 대란",
            body="전화 문자 무제한에 월 5gb lte + 1Mbps 평생 이용가능",
            url="https://example.test/2",
        )
    }
    FakeTelegram.sent = []
    monkeypatch.setattr(cli, "DcinsideClient", FakeClient)
    monkeypatch.setattr(cli, "TelegramClient", FakeTelegram)
    monkeypatch.delenv("DRY_RUN", raising=False)

    assert cli.run(args(state_path, alert_existing=True)) == 0

    assert len(FakeTelegram.sent) == 1
    assert "핀다 2970 대란" in FakeTelegram.sent[0]


def test_max_alerts_stops_after_limit(tmp_path, monkeypatch):
    state_path = tmp_path / "state.json"
    save_state(state_path, AlertState(seen_ids={"1"}))
    FakeClient.posts = [
        PostSummary(post_id="2", subject="일반", title="253 대란", url="https://example.test/2"),
        PostSummary(post_id="3", subject="일반", title="핀다 2970 대란", url="https://example.test/3"),
    ]
    FakeClient.details = {
        "2": PostDetail(
            post_id="2",
            title="253 대란",
            body="5g 150gb 데이터 전화, 문자 무제한 25,300원 평생 이용가능",
            url="https://example.test/2",
        ),
        "3": PostDetail(
            post_id="3",
            title="핀다 2970 대란",
            body="전화 문자 무제한에 월 5gb lte + 1Mbps 평생 이용가능",
            url="https://example.test/3",
        ),
    }
    FakeTelegram.sent = []
    monkeypatch.setattr(cli, "DcinsideClient", FakeClient)
    monkeypatch.setattr(cli, "TelegramClient", FakeTelegram)
    monkeypatch.delenv("DRY_RUN", raising=False)

    run_args = args(state_path)
    run_args.max_alerts = 1
    assert cli.run(run_args) == 0

    assert len(FakeTelegram.sent) == 1
