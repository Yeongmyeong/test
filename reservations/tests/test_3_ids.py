"""문제 3 기능 · 테스트 ID 검사 — 매핑(notes/FEATURE_MAP.md)과 테스트 주석이 어긋나지 않는지 본다."""

from pathlib import Path
from unittest import TestCase

from catalog.tests.ids import problems

TESTS = Path(__file__).resolve().parent


class IdCheckTest(TestCase):
    def test_id_format(self):
        fmt, _, _ = problems("PICKUP", TESTS)
        self.assertEqual(fmt, [])

    def test_id_unique(self):
        _, dup, _ = problems("PICKUP", TESTS)
        self.assertEqual(dup, [])

    def test_map_matches_test_comments(self):
        _, _, link = problems("PICKUP", TESTS)
        self.assertEqual(link, [])
