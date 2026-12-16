"""문제 2 회원가 — 지킬 기능(회귀 테스트). 고치기 전후 모두 통과해야 한다.

맞다고 볼 값은 docs/rules-2.md로 계산한 값이다(지금 화면 값을 베끼지 않는다). 화면에 보이는 글자로만 확인한다.
장바구니 단가가 지금 틀리게 나오는 알려진 버그(4,350원 → 3,920원)는 재현 테스트 C1이 맡는다.
그래서 여기서는 그 끝자리(3,915)가 걸리는 값의 장바구니 단가를 정답으로 두지 않는다.
"""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product, make_store
from catalog.tests.pricing_flow import _rows, _text, screen_prices, set_tier

NO_BANNER = ""
GOLD_BANNER = "골드 회원 10% 할인"  # 규칙 P4: 할인율 10%면 「골드 회원 10% 할인」


def won(n):
    return f"{n:,}원"


def member_price(price, rate=10):
    """업무 규칙 P2: 정가 × (100 − 할인율) ÷ 100, 10원 미만 버림 (정수 연산)."""
    discounted = price * (100 - rate) // 100
    return discounted - discounted % 10


class PricingFeaturesTest(TestCase):
    def setUp(self):
        self.bread = make_category("식빵", "bread", display_order=1)
        self.walnut = make_product("호두 깜빠뉴", self.bread, price=4350, slug="walnut")  # 4,350 × 90 ÷ 100 = 3,915
        self.butter = make_product("버터 식빵", self.bread, price=5000, slug="butter")  # 5,000 × 90 ÷ 100 = 4,500
        self.cheap = make_product("우유 식빵", self.bread, price=2990, slug="milk")  # 2,990 × 90 ÷ 100 = 2,691
        self.odd = make_product("소금빵", self.bread, price=2995, slug="salt")  # 일반 등급 정가

    def _order_page(self, tier, items):
        """등급을 고르고 (slug, 수량)들을 담아 주문한 뒤 장바구니 화면과 주문 완료 화면을 돌려준다."""
        set_tier(self.client, tier)
        self.client.post("/cart/clear/")
        for slug, quantity in items:
            self.client.post(f"/cart/add/{slug}/", {"quantity": quantity})
        cart = self.client.get("/cart/").content.decode("utf-8")
        order = self.client.post("/order/", follow=True).content.decode("utf-8")
        return cart, order

    # ---- P1 -------------------------------------------------------------

    # 기능: 일반 등급에는 모든 화면에서 정가가 보인다 (P1) · F-PRICING-001 · T-PRICING-001-FUNC-001
    def test_p1_basic_sees_list_price_on_every_screen(self):
        # Given: 정가 4,350원 상품, 일반 등급
        # When: 목록 · 상세 · 장바구니 · 주문 완료를 따라 본다
        seen = screen_prices(self.client, "walnut", quantity=2, tier="basic")
        # Then: 모든 화면에 정가 4,350원, 줄 금액 8,700원, 배너 없음
        for key in ("list", "detail", "cart_unit", "order_unit"):
            with self.subTest(screen=key):
                self.assertEqual(seen[key], "4,350원", f"일반 등급 {key} 화면 {seen[key]!r}, 정답 '4,350원'(정가)")
        self.assertEqual(seen["cart_line"], "8,700원", f"장바구니 줄 금액 {seen['cart_line']!r}, 정답 4,350×2=8,700원")
        self.assertEqual(seen["cart_total"], "8,700원")
        self.assertEqual(seen["order_total"], "8,700원")
        self.assertEqual(seen["banner"], NO_BANNER, f"일반 등급 배너 {seen['banner']!r}, 정답: 배너 없음")

    # 기능: 일반 등급에는 모든 화면에서 정가가 보인다 (P1) · F-PRICING-001 · T-PRICING-001-FUNC-002
    def test_p1_gold_same_product_is_discounted_unlike_basic(self):
        # Given: 같은 상품(정가 4,350원)을 골드 등급으로 (일반과 갈리는 반대쪽 값)
        # When: 목록 · 상세 · 주문 완료를 본다
        seen = screen_prices(self.client, "walnut", quantity=1, tier="gold")
        # Then: 골드는 3,910원, 일반 정가 4,350원이 아니다
        for key in ("list", "detail", "order_unit"):
            with self.subTest(screen=key):
                self.assertEqual(seen[key], "3,910원", f"골드 {key} 화면 {seen[key]!r}, 정답 4,350×90÷100=3,915 → 3,910원")

    # 기능: 일반 등급에는 모든 화면에서 정가가 보인다 (P1) · F-PRICING-001 · T-PRICING-001-FUNC-003
    def test_p1_basic_three_items_unit_line_and_no_banner(self):
        # Given: 일반 등급, 정가 2,995원 상품 3개
        # When: 장바구니와 주문 완료를 본다
        cart, order = self._order_page("basic", [("salt", 3)])
        cart_row = _rows(cart, "data-line")[0]
        order_row = _rows(order, "data-line")[0]
        # Then: 단가 2,995원 · 줄 금액 8,985원(2,995×3) · 배너 없음
        self.assertEqual(cart_row["unit_price"], "2,995원")
        self.assertEqual(cart_row["line_total"], "8,985원")
        self.assertEqual(order_row["unit_price"], "2,995원")
        self.assertEqual(order_row["line_total"], "8,985원")
        self.assertEqual(_text(order, "order-total"), "8,985원")
        for name, html in (("장바구니", cart), ("주문 완료", order)):
            with self.subTest(screen=name):
                self.assertEqual(_text(html, "member-banner"), NO_BANNER, f"일반 등급 {name} 배너가 보인다")

    # ---- P2 -------------------------------------------------------------

    # 기능: 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 (P2) · F-PRICING-002 · T-PRICING-002-FUNC-001
    def test_p2_gold_price_floors_to_10won(self):
        # Given: 정답 데이터셋 한 줄 = 한 행 (슬러그, 정가, 정답) — 4,350 → 3,910(버릴 끝자리 있음) / 5,000 → 4,500(없음) / 2,990 → 2,690
        rows = [("walnut", 4350, "3,910원"), ("butter", 5000, "4,500원"), ("milk", 2990, "2,690원")]
        for slug, price, expected in rows:
            with self.subTest(price=price):
                self.assertEqual(won(member_price(price)), expected, "정답 데이터셋과 규칙 계산이 다르다")
                # When: 골드 등급으로 목록 · 상세 · 주문 완료를 연다
                seen = screen_prices(self.client, slug, quantity=1, tier="gold")
                # Then: 화면에 보이는 회원가가 규칙값이다
                self.assertEqual(seen["list"], expected, f"목록 {seen['list']!r}")
                self.assertEqual(seen["detail"], expected, f"상세 {seen['detail']!r}")
                self.assertEqual(seen["order_unit"], expected, f"주문 완료 단가 {seen['order_unit']!r}")

    # 기능: 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 (P2) · F-PRICING-002 · T-PRICING-002-FUNC-002
    def test_p2_gold_cart_unit_when_no_remainder_to_drop(self):
        # Given: 버릴 끝자리가 없는 정가 5,000원, 골드 (4,350원의 장바구니 단가는 C1이 맡는다)
        # When: 장바구니를 연다
        seen = screen_prices(self.client, "butter", quantity=1, tier="gold")
        # Then: 장바구니 단가도 4,500원
        self.assertEqual(seen["cart_unit"], "4,500원", f"장바구니 단가 {seen['cart_unit']!r}, 정답 4,500원")

    # ---- P3 -------------------------------------------------------------

    # 기능: 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 (P3) · F-PRICING-003 · T-PRICING-003-FUNC-001
    def test_p3_order_line_is_unit_times_quantity(self):
        # Given: 골드, 회원가 3,910원 상품 2개
        # When: 주문 완료 화면을 본다
        cart, order = self._order_page("gold", [("walnut", 2)])
        row = _rows(order, "data-line")[0]
        # Then: 줄 금액 3,910×2=7,820원, 주문 금액도 7,820원
        self.assertEqual(row["unit_price"], "3,910원")
        self.assertEqual(row["line_total"], "7,820원", f"주문 줄 금액 {row['line_total']!r}, 정답 7,820원")
        self.assertEqual(_text(order, "order-total"), "7,820원")

    # 기능: 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 (P3) · F-PRICING-003 · T-PRICING-003-FUNC-002
    def test_p3_order_total_sums_lines(self):
        # Given: 골드 주문, 3,910원 2개 + 4,500원 1개
        # When: 주문 완료 화면을 본다
        cart, order = self._order_page("gold", [("walnut", 2), ("butter", 1)])
        lines = {r["slug"]: r for r in _rows(order, "data-line")}
        # Then: 줄 금액 7,820원 · 4,500원, 주문 금액 12,320원
        self.assertEqual(lines["walnut"]["line_total"], "7,820원")
        self.assertEqual(lines["butter"]["line_total"], "4,500원")
        self.assertEqual(_text(order, "order-total"), "12,320원", f"주문 금액 {_text(order, 'order-total')!r}, 정답 7,820+4,500=12,320원")

    # 기능: 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 (P3) · F-PRICING-003 · T-PRICING-003-FUNC-003
    def test_p3_cart_line_is_shown_unit_times_quantity_and_total_sums_lines(self):
        # Given: 골드, 회원가 4,500원 상품 3개 + 회원가 2,690원 상품 2개
        # When: 장바구니를 연다
        set_tier(self.client, "gold")
        self.client.post("/cart/clear/")
        self.client.post("/cart/add/butter/", {"quantity": 3})
        self.client.post("/cart/add/milk/", {"quantity": 2})
        cart = self.client.get("/cart/").content.decode("utf-8")
        lines = {r["slug"]: r for r in _rows(cart, "data-line")}
        # Then: 줄 금액 = 보이는 단가 × 수량(규칙 P3), 합계 = 보이는 줄 금액의 합
        def amount(text):
            return int(text.replace(",", "").replace("원", ""))
        self.assertEqual(lines["butter"]["line_total"], "13,500원", "4,500×3=13,500원")
        for slug, quantity in (("butter", 3), ("milk", 2)):
            with self.subTest(slug=slug):
                self.assertEqual(
                    amount(lines[slug]["line_total"]), amount(lines[slug]["unit_price"]) * quantity,
                    f"{slug} 줄 금액 {lines[slug]['line_total']} ≠ 단가 {lines[slug]['unit_price']} × {quantity}",
                )
        expected_total = sum(amount(r["line_total"]) for r in lines.values())
        self.assertEqual(_text(cart, "cart-total"), won(expected_total), "장바구니 합계가 줄 금액의 합과 다르다")

    # ---- P4 -------------------------------------------------------------

    # 기능: 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 (P4) · F-PRICING-004 · T-PRICING-004-FUNC-001
    def test_p4_gold_banner_shows_applied_rate_on_every_screen(self):
        # Given: 할인율 10%인 골드 등급
        set_tier(self.client, "gold")
        self.client.post("/cart/add/walnut/", {"quantity": 1})
        # When: 헤더가 있는 화면들을 연다
        screens = {
            "홈": "/",
            "목록": "/products/",
            "상세": "/products/walnut/",
            "장바구니": "/cart/",
            "픽업 예약": "/reservations/new/",
        }
        # Then: 모든 화면에 「골드 회원 10% 할인」
        for name, url in screens.items():
            with self.subTest(screen=name):
                html = self.client.get(url).content.decode("utf-8")
                self.assertEqual(_text(html, "member-banner"), GOLD_BANNER, f"{name} 배너 {_text(html, 'member-banner')!r}")
        order = self.client.post("/order/", follow=True).content.decode("utf-8")
        self.assertEqual(_text(order, "member-banner"), GOLD_BANNER, "주문 완료 화면 배너")

    # 기능: 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 (P4) · F-PRICING-004 · T-PRICING-004-FUNC-002
    def test_p4_basic_has_no_banner(self):
        # Given: 일반 등급 (배너가 없어야 하는 반대쪽 값)
        set_tier(self.client, "basic")
        # When / Then: 어느 화면에도 할인 배너가 없다
        for url in ("/", "/products/", "/products/walnut/", "/cart/", "/reservations/new/"):
            with self.subTest(url=url):
                html = self.client.get(url).content.decode("utf-8")
                self.assertEqual(_text(html, "member-banner"), NO_BANNER)

    # ---- P5 (이번에 더한 기능) -------------------------------------------

    # 기능: 헤더에서 회원 등급을 고르면 선택이 유지되고 장바구니 개수가 맞게 보인다 (P5) · F-PRICING-008 · T-PRICING-008-FUNC-001
    def test_p5_header_tier_select_and_cart_count(self):
        # Given: 처음 접속(일반), 장바구니 비어 있음
        html = self.client.get("/products/").content.decode("utf-8")
        # Then: 일반이 선택돼 있고 장바구니 (0)
        self.assertIn('<option value="basic" selected>', html)
        self.assertNotIn('<option value="gold" selected>', html)
        self.assertEqual(_text(html, "nav-cart"), "장바구니 (0)")
        # When: 골드를 고르고 호두 2개 + 버터 1개를 담는다
        set_tier(self.client, "gold")
        self.client.post("/cart/add/walnut/", {"quantity": 2})
        self.client.post("/cart/add/butter/", {"quantity": 1})
        html = self.client.get("/products/").content.decode("utf-8")
        # Then: 골드가 선택돼 있고 장바구니 (3)
        self.assertIn('<option value="gold" selected>', html)
        self.assertNotIn('<option value="basic" selected>', html)
        self.assertEqual(_text(html, "nav-cart"), "장바구니 (3)")

    # ---- P6 (이번에 더한 기능) -------------------------------------------

    # 기능: 상품 상세의 별점 · 리뷰 · 재고 표시가 등급과 관계없이 그대로다 (P6) · F-PRICING-009 · T-PRICING-009-FUNC-001
    def test_p6_detail_rating_reviews_stock_unchanged(self):
        # Given: 영업 매장 재고 3개 · 휴업 매장 재고 10개, 리뷰 4 · 5 · 숨김 1
        open_store = make_store("본점")
        closed_store = make_store("수원점", is_open=False)
        product = make_product(
            "리뷰 빵", self.bread, price=4350, slug="reviewed",
            stocks=[(open_store, 3), (closed_store, 10)], reviews=[4, 5, (1, True)],
        )
        for tier in ("basic", "gold"):
            with self.subTest(tier=tier):
                set_tier(self.client, tier)
                # When: 상세 화면을 연다
                html = self.client.get(f"/products/{product.slug}/").content.decode("utf-8")
                # Then: 별점 4.5 (2), 보이는 리뷰 ★5 ★4(숨김 ★1 없음), 영업 매장 재고만
                self.assertIn("4.5 (2)", html)
                self.assertIn("★5", html)
                self.assertIn("★4", html)
                self.assertNotIn("★1", html)
                self.assertIn("본점: 3개", html)
                self.assertNotIn("수원점", html)
                self.assertNotIn("10개", html)
