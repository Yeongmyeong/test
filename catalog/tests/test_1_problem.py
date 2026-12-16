"""문제 1 상품 목록 — 재현 테스트. 고치기 전에는 실패하는 것이 맞고, 고친 뒤 통과해야 한다."""

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from catalog.tests.factories import make_category, make_products, make_store


class ListQueryCountTest(TestCase):
    def open_list_query_count(self):
        with CaptureQueriesContext(connection) as captured:
            response = self.client.get("/products/")
        self.assertEqual(response.status_code, 200)
        return len(captured.captured_queries)

    # 목록을 여는 쿼리 수가 상품 수와 무관하다
    def test_g1_query_count_does_not_grow_with_products(self):
        category = make_category("대량", "bulk", display_order=99)
        stores = [make_store(), make_store(), make_store(is_open=False)]
        make_products(5, category=category, stores=stores)
        small = self.open_list_query_count()
        make_products(20, category=category, stores=stores)
        large = self.open_list_query_count()
        growth = large - small
        message = f"상품 5개 → 쿼리 {small}개, 상품 25개 → 쿼리 {large}개({growth}개 증가)"
        self.assertEqual(growth, 0, message)
        self.assertLessEqual(large, 8, f"{message} — 8개 이하여야 한다")
