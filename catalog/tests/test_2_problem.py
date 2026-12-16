"""문제 2 골드 회원 금액이 화면마다 다르다 — 재현 테스트. 고치기 전에는 실패하는 것이 맞고, 고친 뒤 통과해야 한다.

맞다고 볼 값은 docs/rules-2.md로 계산한 값이다(지금 화면 값을 베끼지 않는다).
"""

from django.test import TestCase, override_settings

from catalog.tests.factories import make_category, make_product
from catalog.tests.pricing_flow import screen_prices
from harness.problems.p2_member_price import describe_follow, follow_report, source_report


class PricingProblemTest(TestCase):
    def setUp(self):
        bread = make_category("식빵", "bread", display_order=1)
        make_product("호두 깜빠뉴", bread, price=4350, slug="walnut-campagne")

    # 기능: 장바구니 단가도 상세 화면의 회원가와 같다 (C1) · F-PRICING-005 · T-PRICING-005-REG-001
    def test_c1_cart_unit_equals_detail_price(self):
        # Given: 골드, 호두 깜빠뉴(4,350원) 2개 — 규칙값 4,350×90÷100=3,915 → 3,910원
        # When: 상세 · 장바구니 · 주문 완료를 따라 본다
        seen = screen_prices(self.client, "walnut-campagne", quantity=2, tier="gold")
        # Then: 장바구니 단가 = 상세 회원가
        self.assertEqual(seen["detail"], "3,910원", f"상세 회원가 {seen['detail']!r}, 정답 3,910원")
        self.assertEqual(seen["cart_unit"], seen["detail"], f"장바구니 단가 {seen['cart_unit']!r} ≠ 상세 회원가 {seen['detail']!r}")

    # 기능: 장바구니 단가도 상세 화면의 회원가와 같다 (C1) · F-PRICING-005 · T-PRICING-005-REG-002
    def test_c1_cart_total_equals_order_total(self):
        # Given: 같은 흐름 (규칙값 합계 3,910×2=7,820원)
        seen = screen_prices(self.client, "walnut-campagne", quantity=2, tier="gold")
        # When / Then: 장바구니 합계 = 주문 금액 = 7,820원
        self.assertEqual(seen["order_total"], "7,820원", f"주문 금액 {seen['order_total']!r}, 정답 7,820원")
        self.assertEqual(seen["cart_total"], seen["order_total"], f"장바구니 합계 {seen['cart_total']!r} ≠ 주문 금액 {seen['order_total']!r}")

    # 기능: 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다 (G1) · F-PRICING-006 · T-PRICING-006-REG-001
    def test_g1_all_five_screens_follow_setting(self):
        # Given: 테스트 안에서만 골드 할인율을 15%로 덮어쓴다 (규칙값 4,350×85÷100=3,697.5 → 3,690원, 배너 15%)
        with override_settings(MEMBER_DISCOUNT_RATES={"basic": 0, "gold": 15}):
            # When: 골드로 다섯 화면을 따라 본다
            report = follow_report(screen_prices(self.client, "walnut-campagne", quantity=2, tier="gold"))
        # Then: 다섯 곳 모두 따른다 (5/5)
        following = sum(ok for ok, _ in report.values())
        self.assertEqual(following, 5, describe_follow(report))

    # 기능: 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다 (G2) · F-PRICING-007 · T-PRICING-007-REG-001
    def test_g2_one_setting_read_and_no_hardcoded_rate(self):
        # Given: 앱 코드(catalog/ .py · templates/ .html)
        # When: 설정 참조와 하드코딩 위치를 센다
        report = source_report()
        # Then: 설정 참조 1곳, 하드코딩 0곳
        self.assertEqual(len(report["setting_reads"]), 1, f"설정 참조 {report['setting_reads']}, 정답 1곳")
        self.assertEqual(len(report["literals"]), 0, f"하드코딩 {report['literals']}, 정답 0곳")
