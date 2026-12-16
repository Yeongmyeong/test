"""문제 1 상품 목록 — 지킬 기능(회귀 테스트). 고치기 전후 모두 통과해야 한다.

맞다고 볼 값은 docs/rules-1.md로 계산한 값이다(지금 화면 값을 베끼지 않는다). 화면에 보이는 글자로만 확인한다.
"""

import re

from django.test import TestCase

from catalog.models import Review, Stock
from catalog.tests.factories import make_category, make_product, make_store
from catalog.tests.pages import by_name, names, read_rows

RATING_HEAD = re.compile(r"<h2>리뷰\s*<span[^>]*>(.*?)</span>", re.S)


def list_rows(client, url="/products/"):
    return read_rows(client.get(url).content)


def list_row(client, name, url="/products/"):
    return by_name(list_rows(client, url))[name]


class ListFeaturesTest(TestCase):
    def setUp(self):
        # 종류 id 순서와 표시 순서가 일부러 반대가 되게 식빵을 먼저 만든다
        self.bread = make_category("식빵", "bread", display_order=2)
        self.cake = make_category("케이크", "cake", display_order=1)

    # ---- R1 -------------------------------------------------------------

    # 판매 중인 상품만 목록에 보인다
    def test_r1_only_active_products_are_listed(self):
        make_product("크림빵", self.bread)
        make_product("마늘빵", self.bread, is_active=False)  # 이름이 가운데라 끝에서 잘려 나가지 않는다
        make_product("소보로빵", self.bread)
        make_product("단팥빵", self.bread)
        actual = names(list_rows(self.client))
        self.assertEqual(actual, ["단팥빵", "소보로빵", "크림빵"], f"판매 중 3개 + 중지 1개 → 화면 {len(actual)}줄 {actual}, 정답 3줄")

    # ---- R2 -------------------------------------------------------------

    # 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다
    def test_r2_category_order_then_name_order(self):
        make_product("우유 식빵", self.bread)
        make_product("호두 롤", self.cake)
        make_product("녹차 롤", self.cake)
        actual = names(list_rows(self.client))
        self.assertEqual(actual, ["녹차 롤", "호두 롤", "우유 식빵"], f"화면 순서 {actual}")

    # 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다
    def test_r2_category_order_beats_name_order(self):
        make_product("가나 식빵", self.bread)  # 이름은 더 앞서지만 종류 순서가 뒤
        make_product("호두 롤", self.cake)
        actual = names(list_rows(self.client))
        self.assertEqual(actual, ["호두 롤", "가나 식빵"], f"화면 순서 {actual}")

    # ---- R3 -------------------------------------------------------------

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_three_ingredients_have_no_suffix(self):
        make_product("재료 상품", self.cake, ingredients=["호두", "버터", "밀가루"])
        actual = list_row(self.client, "재료 상품")["ingredients"]
        self.assertEqual(actual, "밀가루, 버터, 호두", f"재료 3개 → 화면 {actual!r}, 정답 '밀가루, 버터, 호두'(외 없음)")

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_four_ingredients_show_one_more(self):
        make_product("재료 상품", self.cake, ingredients=["호두", "버터", "밀가루", "설탕"])
        actual = list_row(self.client, "재료 상품")["ingredients"]
        self.assertEqual(actual, "밀가루, 버터, 설탕 외 1개", f"재료 4개 → 화면 {actual!r}")

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_five_ingredients_show_two_more(self):
        make_product("재료 상품", self.cake, ingredients=["호두", "버터", "밀가루", "설탕", "달걀"])
        actual = list_row(self.client, "재료 상품")["ingredients"]
        self.assertEqual(actual, "달걀, 밀가루, 버터 외 2개", f"재료 5개 → 화면 {actual!r}")

    # ---- R4 -------------------------------------------------------------

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_closed_store_stock_is_not_added(self):
        main, gangnam, suwon = make_store("본점"), make_store("강남점"), make_store("수원점", is_open=False)
        # 리뷰가 여럿 있어야 재고와 리뷰를 한 쿼리에서 합칠 때 합계가 부풀려지는 실수가 드러난다
        make_product("재고 상품", self.cake, stocks=[(main, 3), (gangnam, 4), (suwon, 10)], reviews=[4, 5, (1, True)])
        actual = list_row(self.client, "재고 상품")["stock"]
        self.assertEqual(actual, "7개", f"본점 3 + 강남점 4 + 수원점(휴업) 10 → 화면 {actual!r}, 정답 '7개'(3+4)")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_one_in_open_store_shows_count(self):
        main = make_store("본점")
        make_product("재고 상품", self.cake, stocks=[(main, 1)])
        actual = list_row(self.client, "재고 상품")["stock"]
        self.assertEqual(actual, "1개", f"영업 매장 재고 1개 → 화면 {actual!r}")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_zero_in_open_store_is_soldout(self):
        main = make_store("본점")
        make_product("재고 상품", self.cake, stocks=[(main, 0)])
        actual = list_row(self.client, "재고 상품")["stock"]
        self.assertEqual(actual, "품절", f"영업 매장 재고 0개 → 화면 {actual!r}")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_only_closed_store_stock_is_soldout(self):
        main, suwon = make_store("본점"), make_store("수원점", is_open=False)
        make_product("재고 상품", self.cake, stocks=[(main, 0), (suwon, 5)])
        actual = list_row(self.client, "재고 상품")["stock"]
        self.assertEqual(actual, "품절", f"영업 매장 0 + 휴업 매장 5 → 화면 {actual!r}, 정답 '품절'")

    # ---- R5 -------------------------------------------------------------

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_average_excludes_hidden_and_rounds_half_up(self):
        main, gangnam = make_store("본점"), make_store("강남점")
        # 매장 재고가 여럿 있어야 재고와 리뷰를 한 쿼리에서 합칠 때 리뷰 수가 부풀려지는 실수가 드러난다
        make_product("별점 상품", self.cake, stocks=[(main, 3), (gangnam, 4)], reviews=[4, 4, 5, 4, (1, True)])
        actual = list_row(self.client, "별점 상품")["rating"]
        self.assertEqual(actual, "4.3 (4)", f"보이는 리뷰 4,4,5,4 + 숨김 1 → 화면 {actual!r}, 정답 '4.3 (4)'(평균 4.25 → 4.3)")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_single_review_shows_one_decimal(self):
        make_product("별점 상품", self.cake, reviews=[5])
        actual = list_row(self.client, "별점 상품")["rating"]
        self.assertEqual(actual, "5.0 (1)", f"보이는 리뷰 5 한 개 → 화면 {actual!r}")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_only_hidden_review_is_no_review(self):
        make_product("별점 상품", self.cake, reviews=[(1, True)])
        actual = list_row(self.client, "별점 상품")["rating"]
        self.assertEqual(actual, "리뷰 없음", f"숨김 리뷰만 1개 → 화면 {actual!r}")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_no_review_is_no_review(self):
        make_product("별점 상품", self.cake)
        actual = list_row(self.client, "별점 상품")["rating"]
        self.assertEqual(actual, "리뷰 없음", f"리뷰 없음 → 화면 {actual!r}")

    # ---- R6 -------------------------------------------------------------

    # 상품명을 누르면 그 상품의 상세 화면으로 간다
    def test_r6_name_links_to_detail(self):
        make_product("링크 상품", self.cake, slug="cake-001")
        href = list_row(self.client, "링크 상품")["href"]
        self.assertEqual(href, "/products/cake-001/", f"slug cake-001 → 링크 {href!r}")
        self.assertEqual(self.client.get(href).status_code, 200, f"{href} 상세 화면이 열리지 않는다")

    # ---- R7 -------------------------------------------------------------

    # 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다
    def test_r7_stock_change_shows_on_next_request(self):
        main, gangnam = make_store("본점"), make_store("강남점")
        product = make_product("변경 상품", self.cake, stocks=[(main, 3), (gangnam, 4)])
        before = list_row(self.client, "변경 상품")["stock"]
        self.assertEqual(before, "7개", f"변경 전 화면 {before!r}, 정답 '7개'")
        Stock.objects.filter(product=product, store=main).update(quantity=8)
        after = list_row(self.client, "변경 상품")["stock"]
        self.assertEqual(after, "12개", f"본점 재고 3 → 8로 바꾼 뒤 화면 {after!r}, 정답 '12개'(8+4)")

    # 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다
    def test_r7_review_change_shows_on_next_request(self):
        product = make_product("변경 상품", self.cake, reviews=[4])
        before = list_row(self.client, "변경 상품")["rating"]
        self.assertEqual(before, "4.0 (1)", f"변경 전 화면 {before!r}, 정답 '4.0 (1)'")
        Review.objects.create(product=product, rating=5)
        after = list_row(self.client, "변경 상품")["rating"]
        self.assertEqual(after, "4.5 (2)", f"리뷰 5를 더한 뒤 화면 {after!r}, 정답 '4.5 (2)'")

    # ---- R8 (영향 범위 표에서 더한 기능) ---------------------------------

    def _detail_head(self, product):
        html = self.client.get(f"/products/{product.slug}/").content.decode("utf-8")
        found = RATING_HEAD.search(html)
        return " ".join(found.group(1).split()) if found else None

    # 상품 상세의 리뷰 머리에 별점이 목록과 같게 보인다
    def test_r8_detail_rating_matches_list(self):
        main, gangnam = make_store("본점"), make_store("강남점")
        product = make_product("별점 상품", self.cake, stocks=[(main, 3), (gangnam, 4)], reviews=[4, 4, 5, 4, (1, True)])
        detail = self._detail_head(product)
        listed = list_row(self.client, "별점 상품")["rating"]
        self.assertEqual(detail, "4.3 (4)", f"상세 화면 별점 {detail!r}, 정답 '4.3 (4)'")
        self.assertEqual(detail, listed, f"상세 {detail!r} ≠ 목록 {listed!r}")

    # 상품 상세의 리뷰 머리에 별점이 목록과 같게 보인다
    def test_r8_detail_without_visible_review(self):
        product = make_product("별점 상품", self.cake, reviews=[(1, True)])
        detail = self._detail_head(product)
        self.assertEqual(detail, "리뷰 없음", f"숨김 리뷰만 있는 상품의 상세 별점 {detail!r}")

    # ---- R9 (영향 범위 표에서 더한 기능) ---------------------------------

    # 종류를 고르면 그 종류의 판매 중인 상품만 보이고, 종류 이름 옆에 판매 중인 상품 수가 보인다
    def test_r9_category_filter_and_counts(self):
        for name in ["단팥 케이크", "녹차 롤", "호두 롤"]:
            make_product(name, self.cake)
        make_product("중지 케이크", self.cake, is_active=False)
        make_product("우유 식빵", self.bread)
        make_product("통밀 식빵", self.bread)
        response = self.client.get("/products/?category=cake")
        rows = read_rows(response.content)
        self.assertEqual(names(rows), ["녹차 롤", "단팥 케이크", "호두 롤"], f"케이크 선택 → 화면 {names(rows)}")
        self.assertEqual({row["category"] for row in rows}, {"케이크"})
        html = response.content.decode("utf-8")
        self.assertIn("케이크 (3)", html, "필터에 「케이크 (3)」(판매 중 3 + 중지 1)이 보이지 않는다")
        self.assertIn("식빵 (2)", html, "필터에 「식빵 (2)」가 보이지 않는다")
        bread_rows = list_rows(self.client, "/products/?category=bread")
        self.assertEqual(names(bread_rows), ["우유 식빵", "통밀 식빵"], f"식빵 선택 → 화면 {names(bread_rows)}")
