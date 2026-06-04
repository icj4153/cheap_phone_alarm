from pathlib import Path

from mvno_alert.parser import parse_detail, parse_list


FIXTURES = Path(__file__).parent / "fixtures"


def test_parse_list_skips_notices_and_extracts_posts():
    posts = parse_list((FIXTURES / "list.html").read_text(encoding="utf-8"), "mvnogallery")

    assert [post.post_id for post in posts] == ["450710", "450682"]
    assert posts[0].title == "만약 253이 얼마에 평생 나왔으면 메뚜기 안하고 탐?"
    assert posts[0].url == "https://gall.dcinside.com/mgallery/board/view/?id=mvnogallery&no=450710&page=1"
    assert posts[0].created_at == "2026-06-04 22:52:17"
    assert posts[0].views == 24
    assert posts[0].reply_count == 2


def test_parse_detail_prefers_write_div_body():
    detail = parse_detail(
        (FIXTURES / "detail_write_div.html").read_text(encoding="utf-8"),
        "https://gall.dcinside.com/mgallery/board/view/?id=mvnogallery&no=450705&page=1",
    )

    assert detail.post_id == "450705"
    assert detail.title == "[질문] 10기가 이상 요금제 질문입니다."
    assert "1900원" in detail.body
    assert "json ld fallback body" not in detail.body


def test_parse_detail_uses_json_ld_without_write_div():
    detail = parse_detail(
        (FIXTURES / "detail_jsonld.html").read_text(encoding="utf-8"),
        "https://gall.dcinside.com/mgallery/board/view/?id=mvnogallery&no=1&page=1",
    )

    assert detail.title == "핀다 2970 대란"
    assert detail.body == "전화 문자 무제한에 월 5gb lte + 1Mbps 평생 이용가능"
