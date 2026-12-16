"""문제 3 픽업 예약 — 지킬 기능(회귀 테스트). 고치기 전후 모두 통과해야 한다.

맞다고 볼 값은 docs/rules-3.md(RP1~RP6 · 제약 · 결정 테이블)로 계산한 값이다(지금 화면 값을 베끼지 않는다).
화면 결과 문구(#result-message)와 저장된 예약 · 알림 수로만 확인한다.
공통 조건: 본점 08:00~20:00, 월요일 휴무, 호두 깜빠뉴(본점 하루 한도 12개), 지금 = 2026-12-01(화) 14:00 서울 시각.
픽업 날짜는 화~토요일로 잡는다(월 · 일은 재현 테스트 C1이 맡는다).
"""

import re

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity, Notification, Reservation
from reservations.tests.flow import at, frozen_now, make_pickup_store, reserve, saved_counts

NOW = "2026-12-01 14:00"  # 화요일
SLUG = "walnut-campagne"

MSG_QTY = "한 번에 1~10개까지 예약할 수 있습니다."
MSG_RANGE = "픽업은 오늘부터 7일 이내로만 예약할 수 있습니다."
MSG_HOURS = "픽업 시각은 08:00~19:30 사이여야 합니다."
MSG_LEAD = "픽업은 지금부터 2시간 뒤부터 예약할 수 있습니다."
CODE = re.compile(r"^예약 완료: 확인 번호 P\d{5}$")

STATUS_ROW = re.compile(
    r'<td data-col="date">(.*?)</td>\s*<td data-col="store">(.*?)</td>\s*<td data-col="product">(.*?)</td>\s*'
    r'<td class="num" data-col="total">(.*?)</td>\s*<td class="num" data-col="limit">(.*?)</td>\s*'
    r'<td data-col="state">(.*?)</td>',
    re.S,
)


def msg_over(left):
    return f"선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 {left}개)."


def status_rows(client):
    """예약 현황 표의 행을 화면 글자 그대로 읽는다: (날짜, 매장, 상품, 합계, 한도, 상태)."""
    html = client.get("/reservations/new/").content.decode("utf-8")
    return [tuple(re.sub(r"<[^>]+>", "", cell).strip() for cell in row) for row in STATUS_ROW.findall(html)]


class PickupFeaturesTest(TestCase):
    def setUp(self):
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)
        self.product = make_product("호두 깜빠뉴", make_category("빵", "bread"), slug=SLUG)
        DailyCapacity.objects.create(store=self.store, product=self.product, daily_limit=12)

    def clear(self):
        """subTest 한 행마다 저장된 예약 · 알림을 비운다(앞 행이 뒤 행의 하루 합계에 섞이지 않게)."""
        Notification.objects.all().delete()
        Reservation.objects.all().delete()

    def prior(self, when, quantity):
        """그날 이미 있던 예약(표의 「그날 이미 예약」)."""
        Reservation.objects.create(store=self.store, product=self.product, quantity=quantity, pickup_at=at(when), created_at=at(NOW))

    def attempt(self, quantity, date, time, now=NOW):
        with frozen_now(now):
            return reserve(self.client, self.store, SLUG, quantity, date, time)

    def assert_done(self, result, saved):
        self.assertTrue(CODE.match(result["message"]), f"화면 「{result['message']}」, 정답 「예약 완료: 확인 번호 P…」")
        self.assertEqual(saved_counts(), saved)

    def assert_rejected(self, result, message, saved):
        self.assertEqual(result["message"], message)
        self.assertFalse(result["ok"])
        self.assertEqual(saved_counts(), saved, "거절하면 아무것도 저장하지 않는다")

    # ---- OK -------------------------------------------------------------

    # 기능: 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 (OK) · F-PICKUP-001 · T-PICKUP-001-FUNC-001
    def test_ok_valid_reservation_saves_reservation_and_notification(self):
        # Given: 수요일 11:00, 2개, 그날 예약 0건 / 한도 12 (E1)
        # When: 예약하기
        result = self.attempt(2, "2026-12-02", "11:00")
        # Then: 「예약 완료: 확인 번호 P00001」 · 예약 1건 · 알림 1건
        self.assertEqual(result["message"], "예약 완료: 확인 번호 P00001")
        self.assertEqual(saved_counts(), {"reservations": 1, "notifications": 1})

    # ---- RP2 ------------------------------------------------------------

    # 기능: 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 (RP2) · F-PICKUP-002 · T-PICKUP-002-FUNC-001
    def test_rp2_pickup_time_within_business_hours_until_30min_before_closing(self):
        # Given: 수요일, 본점 08:00~20:00 → 정답 데이터셋 한 줄이 한 행 (E4 포함)
        rows = [("19:30", True), ("19:31", False), ("08:00", True), ("07:59", False), ("19:45", False)]
        for time, accepted in rows:
            with self.subTest(time=time):
                self.clear()
                # When: 그 시각으로 예약하기
                result = self.attempt(2, "2026-12-02", time)
                # Then: 받는 시각은 예약 1건 · 알림 1건, 한 칸 넘은 시각은 안내 문구 + 저장 0건
                if accepted:
                    self.assert_done(result, {"reservations": 1, "notifications": 1})
                else:
                    self.assert_rejected(result, MSG_HOURS, {"reservations": 0, "notifications": 0})

    # ---- RP3 ------------------------------------------------------------

    # 기능: 픽업은 지금부터 2시간 뒤부터 받는다 (RP3) · F-PICKUP-003 · T-PICKUP-003-FUNC-001
    def test_rp3_pickup_from_two_hours_after_now(self):
        # Given: 지금 14:00, 같은 날(화) 픽업 → 16:00은 정확히 2시간 뒤 (E5 포함)
        rows = [("16:00", True), ("15:59", False), ("15:30", False)]
        for time, accepted in rows:
            with self.subTest(time=time):
                self.clear()
                # When: 오늘 그 시각으로 예약하기
                result = self.attempt(2, "2026-12-01", time)
                # Then: 16:00은 받고, 15:59 · 15:30은 안내 문구 + 저장 0건
                if accepted:
                    self.assert_done(result, {"reservations": 1, "notifications": 1})
                else:
                    self.assert_rejected(result, MSG_LEAD, {"reservations": 0, "notifications": 0})

    # ---- RP4 ------------------------------------------------------------

    # 기능: 픽업 날짜는 오늘부터 7일 이내만 받는다 (RP4) · F-PICKUP-004 · T-PICKUP-004-FUNC-001
    def test_rp4_pickup_date_within_seven_days(self):
        # Given: 오늘 12-01(화), 7일째 = 12-08(화), 8일째 = 12-09(수) (E6 포함)
        rows = [("2026-12-08", True), ("2026-12-09", False)]
        for date, accepted in rows:
            with self.subTest(date=date):
                self.clear()
                # When: 11:00, 2개로 예약하기
                result = self.attempt(2, date, "11:00")
                # Then: 7일째는 받고, 8일째는 안내 문구 + 저장 0건
                if accepted:
                    self.assert_done(result, {"reservations": 1, "notifications": 1})
                else:
                    self.assert_rejected(result, MSG_RANGE, {"reservations": 0, "notifications": 0})

    # ---- RP5 ------------------------------------------------------------

    # 기능: 한 번에 1~10개만 받는다 (RP5) · F-PICKUP-005 · T-PICKUP-005-FUNC-001
    def test_rp5_quantity_one_to_ten(self):
        # Given: 수요일 11:00, 수량만 바꾼다 (E7 포함)
        rows = [(1, True), (10, True), (0, False), (11, False)]
        for quantity, accepted in rows:
            with self.subTest(quantity=quantity):
                self.clear()
                # When: 그 수량으로 예약하기
                result = self.attempt(quantity, "2026-12-02", "11:00")
                # Then: 1 · 10개는 받고, 0 · 11개는 안내 문구 + 저장 0건
                if accepted:
                    self.assert_done(result, {"reservations": 1, "notifications": 1})
                else:
                    self.assert_rejected(result, MSG_QTY, {"reservations": 0, "notifications": 0})

    # ---- RP6 ------------------------------------------------------------

    # 기능: 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 (RP6) · F-PICKUP-006 · T-PICKUP-006-FUNC-001
    def test_rp6_same_time_crowd_over_daily_limit_is_rejected_with_remaining(self):
        # Given: 한도 12개, 같은 시각(11:00)에 이미 N개 → (이미, 이번 수량, 받나, 남은 수량)
        rows = [(10, 2, True, 2), (10, 3, False, 2), (12, 1, False, 0), (0, 10, True, 12)]
        for already, quantity, accepted, left in rows:
            with self.subTest(already=already, quantity=quantity):
                self.clear()
                if already:
                    self.prior("2026-12-02 11:00", already)
                before = saved_counts()
                # When: 같은 11:00에 이번 수량으로 예약하기 (rules RP6: 이미 + 이번 ≤ 한도)
                result = self.attempt(quantity, "2026-12-02", "11:00")
                # Then: 한도를 딱 채우면 받고(알림 1건 추가), 넘으면 「남은 수량 N개」 안내 + 저장 그대로
                if accepted:
                    self.assert_done(result, {"reservations": before["reservations"] + 1, "notifications": before["notifications"] + 1})
                else:
                    self.assert_rejected(result, msg_over(left), before)

    # ---- PRIO -----------------------------------------------------------

    # 기능: 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 (PRIO) · F-PICKUP-007 · T-PICKUP-007-FUNC-001
    def test_prio_highest_priority_message_only(self):
        # Given: (수량, 날짜, 시각, 그 날 이미 예약, 규칙대로의 안내) — 수량 → 날짜 범위 → 영업시간 → 2시간 → 한도 순서
        rows = [
            (11, "2026-12-09", "07:59", 0, MSG_QTY),      # 수량 + 8일째 + 영업시간 → 수량
            (2, "2026-12-09", "07:59", 0, MSG_RANGE),     # 8일째 + 영업시간 → 날짜 범위
            (2, "2026-12-01", "07:59", 0, MSG_HOURS),     # 오늘 07:59(영업시간 밖 + 2시간 안) → 영업시간
            (3, "2026-12-01", "15:00", 12, MSG_LEAD),     # 2시간 안 + 한도 초과 → 2시간
        ]
        for quantity, date, time, already, expected in rows:
            with self.subTest(quantity=quantity, date=date, time=time):
                self.clear()
                if already:
                    self.prior(f"{date} 18:00", already)
                before = saved_counts()
                # When: 규칙을 함께 어긴 값으로 예약하기
                result = self.attempt(quantity, date, time)
                # Then: 우선순위 가장 높은 안내 하나만 보이고 저장은 그대로
                self.assert_rejected(result, expected, before)

    # ---- ST (예약 현황 표 — 체크리스트에 없는 기능, 새로 더함) ----------

    # 기능: 예약 현황 표에 날짜 · 매장 · 상품별 예약 합계 · 하루 한도 · 상태가 보인다 (ST) · F-PICKUP-010 · T-PICKUP-010-FUNC-001
    def test_st_status_table_shows_total_limit_and_state(self):
        # Given: 12-02에 11:00 10개 + 12:00 2개(합계 12 = 한도 12), 다른 날 12-03 11:00 1개
        self.assert_done(self.attempt(10, "2026-12-02", "11:00"), {"reservations": 1, "notifications": 1})
        self.assert_done(self.attempt(2, "2026-12-02", "12:00"), {"reservations": 2, "notifications": 2})
        self.assert_done(self.attempt(1, "2026-12-03", "11:00"), {"reservations": 3, "notifications": 3})
        # When: 예약 화면을 연다
        rows = status_rows(self.client)
        # Then: 날짜별 한 줄, 합계 · 한도 · 상태가 보이고 한도를 딱 채운 날은 「정상」
        store_label = "본점 (08:00~20:00, 월요일 휴무)"
        self.assertEqual(
            rows,
            [
                ("12-02(수)", store_label, "호두 깜빠뉴", "12개", "12개", "정상"),
                ("12-03(목)", store_label, "호두 깜빠뉴", "1개", "12개", "정상"),
            ],
        )

    # 기능: 예약 현황 표에 날짜 · 매장 · 상품별 예약 합계 · 하루 한도 · 상태가 보인다 (ST) · F-PICKUP-010 · T-PICKUP-010-FUNC-002
    def test_st_status_table_marks_over_limit_and_empty(self):
        # Given: 예약이 없을 때
        html = self.client.get("/reservations/new/").content.decode("utf-8")
        # Then: 「아직 예약이 없습니다.」
        self.assertIn("아직 예약이 없습니다.", html)
        # Given: 이미 한도(12)를 넘겨 저장된 예약 13개(표시 규칙만 본다: 표는 저장된 합계 > 한도면 「한도 초과」)
        self.prior("2026-12-02 11:00", 13)
        # When / Then: 합계 13개 · 한도 12개 · 「한도 초과」
        self.assertEqual(
            status_rows(self.client),
            [("12-02(수)", "본점 (08:00~20:00, 월요일 휴무)", "호두 깜빠뉴", "13개", "12개", "한도 초과")],
        )
