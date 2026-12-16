# 기능 · 코드 · 테스트 매핑

고친 파일에서 돌릴 테스트를 찾는 표다. 한 행 = 기능 하나. 규칙은 CLAUDE.md 「기능 · 테스트 ID」 · 「공통 규칙」(선별 실행 · 매핑 유지)을 따른다.

- 코드 칸의 「공용」 = 모든 화면이 실행하는 코드다. 이 파일이 바뀌면 테스트를 전부 돌린다.
- 매핑에 없는 파일이 바뀌어도 전부 돌린다. 끝에는 늘 `check.py all`을 돌린다.
- 테스트 칸이 비어 있는 행은 아직 테스트를 만들기 전인 기능이다(ID 검사는 건너뛴다).

## 문제 1 — 상품 목록

| 기능 ID | 기능 | 코드(파일:함수) | 테스트(ID → 이름) | 검증 기준 번호 |
|---|---|---|---|---|
| F-CATALOG-001 | 판매 중인 상품만 목록에 보인다 | catalog/views.py:product_list | test_r1_only_active_products_are_listed | R1 |
| F-CATALOG-002 | 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다 | catalog/views.py:product_list | test_r2_category_order_then_name_order 외 | R2 |
| F-CATALOG-003 | 주요 재료는 가나다순 3개까지, 더 있으면 「외 N개」 | catalog/models.py:Product.ingredient_names | test_r3_* | R3 |
| F-CATALOG-004 | 재고는 영업 중인 매장만 더하고, 0이면 「품절」 | catalog/models.py:Product.stock_total | test_r4_* | R4 |
| F-CATALOG-005 | 별점은 숨김 리뷰를 뺀 평균과 리뷰 수, 없으면 「리뷰 없음」 | catalog/models.py:Product.rating_summary | test_r5_* | R5 |
| F-CATALOG-006 | 상품명을 누르면 그 상품의 상세 화면으로 간다 | templates/catalog/product_list.html | test_r6_name_links_to_detail | R6 |
| F-CATALOG-007 | 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다 | catalog/views.py:product_list | test_r7_* | R7 |
| F-CATALOG-008 | 상품 상세의 리뷰 머리에 별점이 목록과 같게 보인다 | catalog/shop_views.py:product_detail · templates/catalog/product_detail.html | test_r8_* | R8 |
| F-CATALOG-009 | 종류를 고르면 그 종류의 판매 중인 상품만 보이고 종류 옆에 상품 수가 보인다 | catalog/views.py:product_list | test_r9_category_filter_and_counts | R9 |
| F-CATALOG-010 | 목록을 여는 쿼리 수가 상품 수와 무관하다 (G1) | catalog/views.py:product_list | test_1_problem.py | G1 |

## 문제 2 — 회원가

| 기능 ID | 기능 | 코드(파일:함수) | 테스트(ID → 이름) | 검증 기준 번호 |
|---|---|---|---|---|
| F-PRICING-001 | 일반 등급에는 모든 화면에서 정가가 보인다 | catalog/shop_views.py:cart_view · order_create · catalog/templatetags/member.py · catalog/context_processors.py:member | T-PRICING-001-FUNC-001 → test_p1_basic_sees_list_price_on_every_screen · T-PRICING-001-FUNC-002 → test_p1_gold_same_product_is_discounted_unlike_basic · T-PRICING-001-FUNC-003 → test_p1_basic_three_items_unit_line_and_no_banner | P1 |
| F-PRICING-002 | 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 | catalog/pricing.py:member_price · catalog/shop_views.py:product_detail · cart_view · order_create · catalog/templatetags/member.py · bakery/settings.py:MEMBER_DISCOUNT_RATES | T-PRICING-002-FUNC-001 → test_p2_gold_price_floors_to_10won · T-PRICING-002-FUNC-002 → test_p2_gold_cart_unit_when_no_remainder_to_drop | P2 |
| F-PRICING-003 | 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 | catalog/shop_views.py:cart_view · order_create | T-PRICING-003-FUNC-001 → test_p3_order_line_is_unit_times_quantity · T-PRICING-003-FUNC-002 → test_p3_order_total_sums_lines · T-PRICING-003-FUNC-003 → test_p3_cart_line_is_shown_unit_times_quantity_and_total_sums_lines | P3 |
| F-PRICING-004 | 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 | 공용 templates/partials/header_extra.html · 공용 catalog/context_processors.py:member · catalog/pricing.py:discount_rate | T-PRICING-004-FUNC-001 → test_p4_gold_banner_shows_applied_rate_on_every_screen · T-PRICING-004-FUNC-002 → test_p4_basic_has_no_banner | P4 |
| F-PRICING-005 | 장바구니 단가도 상세 화면의 회원가와 같다 (C1) | catalog/shop_views.py:cart_view | T-PRICING-005-REG-001 → test_c1_cart_unit_equals_detail_price · T-PRICING-005-REG-002 → test_c1_cart_total_equals_order_total | C1 |
| F-PRICING-006 | 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다 (G1) | bakery/settings.py:MEMBER_DISCOUNT_RATES · 위 모든 곳 | T-PRICING-006-REG-001 → test_g1_all_five_screens_follow_setting | G1 |
| F-PRICING-007 | 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다 (G2) | catalog/pricing.py:discount_rate(설정을 읽는 유일한 곳) · catalog/ · templates/ 전체 | T-PRICING-007-REG-001 → test_g2_one_setting_read_and_no_hardcoded_rate | G2 |
| F-PRICING-008 | 헤더에서 회원 등급을 고르면 선택이 유지되고 장바구니 개수가 맞게 보인다 (P5) | 공용 catalog/context_processors.py:member · 공용 templates/partials/header_extra.html | T-PRICING-008-FUNC-001 → test_p5_header_tier_select_and_cart_count | P5 |
| F-PRICING-009 | 상품 상세의 별점 · 리뷰 · 재고 표시가 등급과 관계없이 그대로다 (P6) | catalog/shop_views.py:product_detail | T-PRICING-009-FUNC-001 → test_p6_detail_rating_reviews_stock_unchanged | P6 |

## 문제 3 — 픽업 예약

| 기능 ID | 기능 | 코드(파일:함수) | 테스트(ID → 이름) | 검증 기준 번호 |
|---|---|---|---|---|
| F-PICKUP-001 | 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 | reservations/views.py:reservation_new | T-PICKUP-001-FUNC-001 → test_ok_valid_reservation_saves_reservation_and_notification | OK |
| F-PICKUP-002 | 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 | reservations/views.py:reservation_new | T-PICKUP-002-FUNC-001 → test_rp2_pickup_time_within_business_hours_until_30min_before_closing | RP2 |
| F-PICKUP-003 | 픽업은 지금부터 2시간 뒤부터 받는다 | reservations/views.py:reservation_new | T-PICKUP-003-FUNC-001 → test_rp3_pickup_from_two_hours_after_now | RP3 |
| F-PICKUP-004 | 픽업 날짜는 오늘부터 7일 이내만 받는다 | reservations/views.py:reservation_new | T-PICKUP-004-FUNC-001 → test_rp4_pickup_date_within_seven_days | RP4 |
| F-PICKUP-005 | 한 번에 1~10개만 받는다 | reservations/views.py:reservation_new | T-PICKUP-005-FUNC-001 → test_rp5_quantity_one_to_ten | RP5 |
| F-PICKUP-006 | 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 | reservations/views.py:reservation_new | T-PICKUP-006-FUNC-001 → test_rp6_same_time_crowd_over_daily_limit_is_rejected_with_remaining | RP6 |
| F-PICKUP-007 | 여러 규칙을 함께 어겨도 안내는 우선순위가 가장 높은 하나만 보인다 | reservations/views.py:reservation_new | T-PICKUP-007-FUNC-001 → test_prio_highest_priority_message_only | PRIO |
| F-PICKUP-008 | 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) | reservations/views.py:reservation_new | T-PICKUP-008-REG-001 → test_c1_closed_weekday_rejected_other_weekdays_accepted | C1 |
| F-PICKUP-009 | 하루 한도는 시각이 달라도 그날 합계로 센다 (C2) | reservations/views.py:reservation_new | T-PICKUP-009-REG-001 → test_c2_daily_limit_counts_all_times_of_the_day · T-PICKUP-009-REG-002 → test_c2_reservations_of_other_days_are_not_counted | C2 |
| F-PICKUP-010 | 예약 현황 표에 날짜 · 매장 · 상품별 예약 합계 · 하루 한도 · 상태가 보인다 (ST) | reservations/status.py:daily_status · templates/reservations/_status.html | T-PICKUP-010-FUNC-001 → test_st_status_table_shows_total_limit_and_state · T-PICKUP-010-FUNC-002 → test_st_status_table_marks_over_limit_and_empty | ST |
