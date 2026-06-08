# 알뜰폰 새 글 텔레그램 알림 봇

펨코 핫딜의 `알뜰폰` 제목 검색 결과와 핑프 알뜰폰 게시판을 30분마다 확인하고, 새 글이 생기면 요금제 정보를 요약해 텔레그램으로 보냅니다.

## 감시 대상

- 펨코 핫딜: https://www.fmkorea.com/hotdeal
- 펨코 핫딜 `알뜰폰` 제목 검색
- 핑프 알뜰폰 게시판: https://www.fingpu.com/bbs/board.php?bo_table=mvno

## 로컬 실행

```bash
python -m pip install -e ".[dev]"
DRY_RUN=true python -m mvno_alert run --state .cache/mvno-alert-state.json --config config/rules.yml
```

첫 실행은 기존 글을 상태 파일에 기록만 하고 알림을 보내지 않습니다. 현재 목록으로 실제 메시지 모양을 보고 싶으면 `--alert-existing --dry-run`을 붙입니다.

```bash
DRY_RUN=true python -m mvno_alert run --state .cache/mvno-alert-state.json --config config/rules.yml --alert-existing --max-alerts 2
```

## GitHub Actions 설정

저장소 Secrets에 아래 값을 추가합니다.

- `TELEGRAM_BOT_TOKEN`
- `TELEGRAM_CHAT_ID`

워크플로는 매시간 7분과 37분에 실행됩니다. 기존 글은 알림하지 않고, 각 실행 이후 새로 등장한 글만 알림합니다.

펨코가 일시적으로 보안 페이지나 `430` 응답을 반환하면 해당 실행에서는 펨코만 건너뛰고, 핑프 알뜰폰 게시판은 계속 확인합니다. 실패한 소스는 다음 실행에서 다시 시도합니다.
