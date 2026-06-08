from mvno_alert.cli import extract_plan_facts, format_alert_message
from mvno_alert.models import PostDetail, PostSummary


def test_extract_plan_facts_from_title_and_body():
    facts = extract_plan_facts("알뜰폰 SKT LTE 5G+300분+문자100건 평생 790원")

    assert "790원" in facts.prices
    assert "5G" in facts.data
    assert "300분" in facts.calls
    assert "문자100건" in facts.texts
    assert "평생" in facts.periods


def test_format_alert_message_summarizes_post():
    summary = PostSummary(
        source_id="fmkorea_hotdeal",
        source_name="펨코 핫딜",
        post_id="9911738094",
        title="알뜰폰 SKT LTE 5G+300분+문자100건 평생",
        url="https://www.fmkorea.com/9911738094",
        meta={"쇼핑몰": "조이텔", "가격": "790원", "배송": "무료"},
    )
    detail = PostDetail(
        summary=summary,
        body="알뜰폰 SKT LTE 5G+300분+문자100건 평생",
        external_url="https://www.joytel.co.kr/rateplan_view.do?&no=484",
    )

    message = format_alert_message(detail)

    assert "알뜰폰 새 글" in message
    assert "가격 790원" in message
    assert "신청/원문 링크" in message


def test_format_alert_message_ignores_overage_prices_in_detail_tables():
    summary = PostSummary(
        source_id="fingpu_mvno",
        source_name="핑프 알뜰폰",
        post_id="41",
        title="[조이텔] 조이 음성자유 5GB 통무/100건/5GB (2,750원)",
        url="https://www.fingpu.com/bbs/board.php?bo_table=mvno&wr_id=41",
    )
    detail = PostDetail(
        summary=summary,
        body="요금제 상세설명 초과요율 안내 음성(초) 문자(건) 1.98원 22원",
        meta={"장점": "SKT, 통화무제한"},
    )

    message = format_alert_message(detail)

    summary_line = next(line for line in message.splitlines() if line.startswith("요약:"))
    assert "가격 2,750원" in summary_line
    assert "98원" not in summary_line
    assert "22원" not in summary_line
