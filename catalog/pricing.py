"""회원가 계산 — 할인율은 운영 설정에서 한 곳으로만 읽고, 모든 화면이 이 함수를 쓴다.

상세 · 목록 · 장바구니 · 주문 · 헤더 배너가 같은 값을 보이도록 계산을 여기에만 둔다(업무 규칙 P2 · P4, 제약 1 · 2).
"""

from django.conf import settings


def discount_rate(tier):
    """회원 등급의 할인율(%). 운영 설정에서만 읽는다."""
    return settings.MEMBER_DISCOUNT_RATES[tier]


def member_price(price, tier):
    """정가와 회원 등급으로 화면에 보일 단가(원). 할인이 있으면 정수로 계산하고 10원 미만을 버린다."""
    rate = discount_rate(tier)
    if not rate:
        return price  # 할인이 없는 등급은 정가 그대로(끝자리를 버리지 않는다)
    discounted = price * (100 - rate) // 100
    return discounted - discounted % 10
