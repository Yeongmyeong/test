# 원인 분석 2 — 골드 회원가가 화면마다 다르다

방법: `diagnosing-bugs`(가설 → 예측 → 역추적). 되풀이 명령 `harness\measure.py 2 --label repro`. 코드는 고치지 않았다.

## 측정 사실
목록 3,910원 · 상세 3,910원 · 장바구니 3,920원 / 7,840원 · 주문 7,820원 · 배너 「골드 회원 10% 할인」. 할인율을 15%로 덮어쓰면 목록 · 상세만 따라간다(2/5).

## 가설과 결과
| # | 가설 | 결과 |
|---|---|---|
| H1 | 장바구니만 끝자리를 반올림한다 | 확인 — `catalog/shop_views.py:70`이 `quantize(Decimal("1E1"), ROUND_HALF_UP)`. 3,915 → 3,920 |
| H2 | 장바구니 · 주문이 설정 대신 `0.9`를 쓴다 | 확인 — `shop_views.py:70`, `:92` |
| H3 | 상세 · 목록은 설정을 읽는 정상 경로다 | 확인 — `shop_views.py:17-19`, `catalog/templatetags/member.py:16-18` |
| H4 | 배너 문구가 템플릿에 고정이다 | 확인 — `templates/partials/header_extra.html:11` |
| H5 | 주문 계산에도 버그가 있다 | 기각 — `int(4350*0.9)//10*10` = 3,910원, 규칙과 같다. 하드코딩만 문제 |

## 원인
같은 회원가 계산이 상세 · 목록 필터 · 장바구니 · 주문에 따로 복사되어 있고 공용 계산이 없다. 장바구니만 끝자리 규칙이 다르고(반올림), 장바구니 · 주문은 설정 대신 `0.9`를 쓰며, 배너는 「10%」를 글자로 적었다(제약 1 · 2 위반).

## 15%로 바꾸려면 지금 코드로 몇 곳
설정 1 + 따라가지 않는 화면 3 = 4곳: `bakery/settings.py:69`(운영팀) · `shop_views.py:70` · `shop_views.py:92` · `header_extra.html:11`.

## 추측 · 확인 못한 것
`4350*0.9`의 부동소수 표현이 3915.0000000000005인지는 직접 찍어 보지 않았다(추측). 어느 쪽이든 측정상 장바구니는 3,920원이다.

## 매핑 행 초안(`notes/FEATURE_MAP.md`는 아직 없다)
| 기능 ID | 기능 | 코드 |
|---|---|---|
| F-PRICING-001 | 일반 등급에는 모든 화면에서 정가가 보인다 (P1) | shop_views.py:71-72,93-94 · context_processors.py:11 · templatetags/member.py:14 |
| F-PRICING-002 | 골드 회원가 = 할인 후 10원 미만 버림 (P2) | shop_views.py:17-19,70,92 · templatetags/member.py:16-18 · bakery/settings.py:69 |
| F-PRICING-003 | 줄 금액 · 합계 (P3) | shop_views.py:73-74,95-98 |
| F-PRICING-004 | 헤더 배너 할인율 = 실제 할인율 (P4) | header_extra.html:11 · context_processors.py |
