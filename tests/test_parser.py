from pathlib import Path

from mvno_alert.config import SourceConfig
from mvno_alert.parser import parse_detail, parse_list


FIXTURES = Path(__file__).parent / "fixtures"


def test_parse_fmkorea_hotdeal_search_list():
    source = SourceConfig(
        id="fmkorea_hotdeal",
        name="펨코 핫딜",
        type="fmkorea_hotdeal",
        list_url="https://www.fmkorea.com/index.php?mid=hotdeal",
    )

    posts = parse_list((FIXTURES / "fmkorea_list.html").read_text(encoding="utf-8"), source, limit=10)

    assert [post.post_id for post in posts] == ["9911738094", "9902211586"]
    assert posts[0].title == "알뜰폰 SKT LTE 5G+300분+문자100건 평생"
    assert posts[0].meta["쇼핑몰"] == "조이텔"
    assert posts[0].meta["가격"] == "790원"
    assert posts[0].reply_count == 13


def test_parse_fingpu_mvno_list_skips_notice():
    source = SourceConfig(
        id="fingpu_mvno",
        name="핑프 알뜰폰",
        type="fingpu_mvno",
        list_url="https://www.fingpu.com/bbs/board.php?bo_table=mvno",
    )

    posts = parse_list((FIXTURES / "fingpu_list.html").read_text(encoding="utf-8"), source, limit=10)

    assert [post.post_id for post in posts] == ["59", "58"]
    assert posts[1].title == "[더원] ONE 5G 5GB 100분 / 평생 (660원)"
    assert posts[1].created_at == "06-01"
    assert posts[1].views == 123


def test_parse_fmkorea_detail_extracts_table_body_and_external_link():
    source = SourceConfig(id="fmkorea_hotdeal", name="펨코 핫딜", type="fmkorea_hotdeal", list_url="")
    summary = parse_list((FIXTURES / "fmkorea_list.html").read_text(encoding="utf-8"), source, limit=1)[0]

    detail = parse_detail((FIXTURES / "fmkorea_detail.html").read_text(encoding="utf-8"), summary)

    assert detail.meta["상품명"] == "알뜰폰 SKT LTE 5G+300분+문자100건 평생"
    assert detail.meta["가격"] == "790원"
    assert detail.external_url == "https://www.joytel.co.kr/rateplan_view.do?&no=484"
    assert "알뜰폰 SKT LTE" in detail.body


def test_parse_fingpu_detail_extracts_body_and_pros():
    source = SourceConfig(id="fingpu_mvno", name="핑프 알뜰폰", type="fingpu_mvno", list_url="")
    summary = parse_list((FIXTURES / "fingpu_list.html").read_text(encoding="utf-8"), source, limit=2)[1]

    detail = parse_detail((FIXTURES / "fingpu_detail.html").read_text(encoding="utf-8"), summary)

    assert "장점" in detail.meta
    assert "평생" in detail.meta["장점"]
    assert not detail.meta["장점"].startswith("장점:")
    assert "프로모션" in detail.body
