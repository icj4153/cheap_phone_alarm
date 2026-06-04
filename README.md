# 알뜰폰 레전드 요금제 텔레그램 알림 봇

DCInside 알뜰폰 갤러리의 새 글을 주기적으로 확인하고, 가격/데이터/평생 조건이 강한 후보만 텔레그램으로 알립니다.

## 로컬 실행

```bash
python -m pip install -e ".[dev]"
DRY_RUN=true python -m mvno_alert run --state .cache/mvno-alert-state.json --config config/rules.yml
```

`DRY_RUN=true`이면 텔레그램으로 보내지 않고 콘솔에 미리보기를 출력합니다.
dry-run 첫 실행은 기존 글도 평가하지만 상태 파일을 저장하지 않습니다.

## GitHub Actions 설정

저장소 Secrets에 아래 값을 추가합니다.

- `TELEGRAM_BOT_TOKEN`
- `TELEGRAM_CHAT_ID`

워크플로는 매시간 17분쯤 실행되며 첫 실행에서는 기존 글을 기록만 하고 알림을 보내지 않습니다.
즉시 전송 테스트를 하려면 Actions의 `MVNO Alert` 워크플로를 수동 실행하면서 `send_test`를 체크합니다.
실제 크롤링 알림을 바로 테스트하려면 `alert_existing`을 체크합니다. 기본값으로 현재 후보 중 최대 1건만 보냅니다.
