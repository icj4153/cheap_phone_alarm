from pathlib import Path

from mvno_alert.config import load_rules
from mvno_alert.scoring import Scorer


ROOT = Path(__file__).resolve().parents[1]


def scorer() -> Scorer:
    return Scorer(load_rules(ROOT / "config" / "rules.yml"))


def test_extracts_gallery_price_aliases_and_won_prices():
    prices = scorer().extract_prices("253 대란, 더원 198대란, 핀다 2970, 월 19,800원, 25,300원")

    assert [price.amount_krw for price in prices] == [25300, 19800, 2970, 19800, 25300]


def test_user_examples_alert():
    cases = [
        (
            "253 대란",
            "5g 150gb 데이터 전화, 문자 무제한 25,300원 평생 이용가능",
        ),
        (
            "더원 198대란",
            "데이터 5g 11gb + 일2gb + 3Mbps + 밀리의 서재(평생) 전화 문자 기본제공 월 19,800원 평생 이용가능",
        ),
        (
            "핀다 2970 대란",
            "전화 문자 무제한에 월 5gb lte + 1Mbps 평생 이용가능",
        ),
    ]

    for title, body in cases:
        result = scorer().score(title, body)
        assert result.should_alert, (title, result)
        assert result.has_price
        assert result.has_plan_terms


def test_question_discussion_posts_do_not_alert():
    result = scorer().score(
        "10기가 이상 요금제 질문입니다.",
        "과거 아이즈 kt에서 10기가 1900원에 나온 것이 역대가인가요? "
        "통화 300분 이상, 데이터 10기가 이상으로는 지금 아이즈 400분 10기가 2900이 "
        "역대가 모두 고려해도 제일 저렴한지 궁금합니다.",
    )

    assert not result.should_alert
    assert result.score < 10


def test_price_only_discussion_title_does_not_alert():
    bot = scorer()

    assert bot.is_candidate_title("요즘은 198같은거 안나오나")
    assert not bot.score("요즘은 198같은거 안나오나", "").should_alert


def test_unlimited_discussion_without_concrete_plan_terms_does_not_alert():
    result = scorer().score("그 근데 253내고 가짜무제한 쓸바엔", "황족 스크 적자 에어쓰는게 낫지않나")

    assert not result.should_alert
    assert not result.has_plan_terms
