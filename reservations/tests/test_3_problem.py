"""문제 3 픽업 예약 — 재현 테스트. 고치기 전에는 실패가 정상이고, 고친 뒤 통과해야 한다.

지금 화면의 결과(월요일 예약 완료 · 한도를 넘긴 예약 완료)를 정답으로 옮기지 않는다. 정답은 docs/rules-3.md의 RP1 · RP6이다.
공통 조건: 본점 08:00~20:00, 월요일 휴무, 호두 깜빠뉴(본점 하루 한도 12개), 지금 = 2026-12-01(화) 14:00 서울 시각.
"""

import re

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity, Notification, Reservation
from reservations.tests.flow import at, frozen_now, make_pickup_store, reserve, saved_counts

NOW = "2026-12-01 14:00"  # 화요일
SLUG = "walnut-campagne"
MSG_CLOSED = "선택한 날(월요일)은 본점 휴무일입니다."
CODE = re.compile(r"^예약 완료: 확인 번호 P\d{5}$")


def msg_over(left):
    return f"선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 {left}개)."


class PickupProblemTest(TestCase):
    def setUp(self):
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)
        self.product = make_product("호두 깜빠뉴", make_category("빵", "bread"), slug=SLUG)
        DailyCapacity.objects.create(store=self.store, product=self.product, daily_limit=12)

    def clear(self):
        Notification.objects.all().delete()
        Reservation.objects.all().delete()

    def prior(self, when, quantity):
        Reservation.objects.create(store=self.store, product=self.product, quantity=quantity, pickup_at=at(when), created_at=at(NOW))

    def attempt(self, quantity, date, time):
        with frozen_now(NOW):
            return reserve(self.client, self.store, SLUG, quantity, date, time)

    # 기능: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-008 · T-PICKUP-008-REG-001
    def test_c1_closed_weekday_rejected_other_weekdays_accepted(self):
        # Given: 본점 월요일 휴무, 수량 2, 11:00 (E2 · E3)
        for date, accepted in [("2026-12-07", False), ("2026-12-06", True)]:  # 월요일 · 일요일
            with self.subTest(date=date):
                self.clear()
                # When: 그 날짜로 예약하기
                result = self.attempt(2, date, "11:00")
                # Then: 월요일은 휴무 안내 + 저장 0건, 일요일은 예약 1건 · 알림 1건
                if accepted:
                    self.assertRegex(result["message"], CODE)
                    self.assertEqual(saved_counts(), {"reservations": 1, "notifications": 1})
                else:
                    self.assertEqual(result["message"], MSG_CLOSED)
                    self.assertEqual(saved_counts(), {"reservations": 0, "notifications": 0})

    # 기능: 하루 한도는 시각이 달라도 그날 합계로 센다 (C2) · F-PICKUP-009 · T-PICKUP-009-REG-001
    def test_c2_daily_limit_counts_all_times_of_the_day(self):
        # Given: 한도 12개, 같은 날 11:00에 10개가 이미 있다 (E8 · E9)
        for quantity, accepted, left in [(3, False, 2), (2, True, 2)]:
            with self.subTest(quantity=quantity):
                self.clear()
                self.prior("2026-12-02 11:00", 10)
                before = saved_counts()
                # When: 12:00에 이번 수량으로 예약하기
                result = self.attempt(quantity, "2026-12-02", "12:00")
                # Then: 3개는 「남은 수량 2개」 안내 + 저장 그대로, 2개는 예약 완료(예약 1건 · 알림 1건 늘어난다)
                if accepted:
                    self.assertRegex(result["message"], CODE)
                    self.assertEqual(saved_counts(), {"reservations": before["reservations"] + 1, "notifications": before["notifications"] + 1})
                else:
                    self.assertEqual(result["message"], msg_over(left))
                    self.assertEqual(saved_counts(), before)

    # 기능: 하루 한도는 시각이 달라도 그날 합계로 센다 (C2) · F-PICKUP-009 · T-PICKUP-009-REG-002
    def test_c2_reservations_of_other_days_are_not_counted(self):
        # Given: 다른 날(12-03) 11:00에 10개 (E9의 짝: 다른 날은 세지 않는다)
        self.prior("2026-12-03 11:00", 10)
        # When: 12-02 12:00에 10개 예약하기
        result = self.attempt(10, "2026-12-02", "12:00")
        # Then: 예약 완료
        self.assertRegex(result["message"], CODE)
