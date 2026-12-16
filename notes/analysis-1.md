# 문제 1 원인 분석 — 상품 목록이 점점 느려진다

코드는 고치지 않았다. 근거는 업무 문서(`docs/request-1.md` · `docs/rules-1.md`) · 내가 잰 숫자(`harness/CONTRACT-1.md` 「재현」, `harness/results/1/measure-repro.json`)와 직접 연 코드다.

## 1. 왜 느린가 — 요청 주소에서 따라간 길

| 단계 | 코드 | 읽은 것 |
|---|---|---|
| 주소 | `catalog/urls.py:9` | `products/` → `views.product_list` (서버 창 `[디버그]` 줄의 뷰 이름과 같다) |
| 뷰 | `catalog/views.py:29-40` | `Product.objects.filter(is_active=True).order_by(...)`만 만든다. `select_related` · `prefetch_related` · 집계가 없다. 종류 필터 때 `get_object_or_404(Category)` 1번, `category_nav()` 1번 |
| 공용 처리 | `catalog/context_processors.py:6-13` · `bakery/settings.py:31` | 회원 등급 · 장바구니를 세션에서 읽는다. 세션이 서명된 쿠키(`signed_cookies`)라서 DB 쿼리가 없다 |
| 템플릿 | `templates/catalog/product_list.html:5` | `products\|length`가 상품 쿼리를 한 번 실행하고 결과를 캐시한다(상품 쿼리 1번) |
| 템플릿 줄마다 | `product_list.html:17-28` | `product.category.name` · `product.ingredient_names` · `product.stock_total` · `product.rating_summary`(두 번 호출) |
| 모델 | `catalog/models.py:51-72` | `ingredient_names`는 `self.ingredients.order_by("name")`, `stock_total`은 `self.stocks.filter(...).aggregate(...)`, `rating_summary`는 `self.reviews.filter(...).aggregate(...)` — 부를 때마다 새로 조회한다 |

### 코드에서 읽은 대로 계산한 쿼리 수

상품 1개당: 종류 1 + 재료 1 + 재고 1 + 별점 2(템플릿이 두 번 부른다) = **5쿼리**.
고정: 상품 목록 쿼리 1 + `category_nav()` 1 = 2. 종류를 고르면 `get_object_or_404` 1이 더 붙어 3.

| 화면 | 상품 수 | 계산 | 계산값 | 잰 값 |
|---|---|---|---|---|
| `?category=cake` | 20 | 20×5 + 3 | 103 | 103 |
| `?category=bread` | 120 | 120×5 + 3 | 603 | 603 |
| `/products/` | 600 | 600×5 + 2 | 3,002 | 3,002 |

세 화면 모두 계산값과 잰 값이 정확히 같다. 상품마다 쿼리 5개를 내는 N+1이 원인이다. 시간도 상품 수와 함께 는다(80ms → 517ms → 2,770ms).

`.filter()` · `.order_by()`로 조회하는 프로퍼티는 prefetch 캐시를 쓰지 않는다. 그래서 뷰에 `prefetch_related`만 붙이면 재고 · 별점 쿼리는 줄지 않는다.

## 2. 어떻게 고칠까 — 방법 두 가지

둘 다 공통: 뷰에서 `select_related("category")`, 재료는 이름순 `Prefetch`, 재고 합계(영업 매장만)와 보이는 리뷰의 별점 합 · 개수는 `Subquery`로 상품 행에 붙인다(재고와 리뷰를 한 쿼리에서 JOIN해 집계하면 행이 곱해져 합이 틀린다). 쿼리는 상품 수와 무관하게 5개 안팎으로 고정된다.

| | 방법 A — 뷰 + 템플릿 | 방법 B — 뷰 + 모델 (추천) |
|---|---|---|
| 바꾸는 파일 | `catalog/views.py` · `templates/catalog/product_list.html` (2개) | `catalog/views.py` · `catalog/models.py` (2개) |
| 어떻게 | 템플릿이 프로퍼티 대신 뷰가 붙인 값을 읽는다. 별점 문장(소수 첫째 자리 · 「리뷰 없음」)과 재료 줄이기를 뷰나 템플릿에서 다시 만들어야 한다 | 프로퍼티 세 개가 뷰가 붙인 값이 있으면 그것으로 계산하고, 없으면 지금처럼 조회한다. 템플릿은 그대로다 |
| 장점 | 상품 상세는 코드가 안 바뀐다 | R3 · R4 · R5 규칙이 모델 한 곳에만 있다. 화면 값이 같을 수밖에 없다 |
| 약점 | 규칙(반올림 · 재료 3개)이 목록용으로 한 벌 더 생긴다. 규칙이 바뀌면 두 곳을 고쳐야 하고 상세와 어긋날 수 있다 | `Product.rating_summary`를 쓰는 상품 상세도 같은 코드를 지나간다 |

바꾸는 파일 수는 둘 다 2개로 같다. 그래서 파일 수로는 가릴 수 없다. **방법 B를 추천한다**: 템플릿이 그대로이고 규칙이 한 곳에만 있어, 화면에 보이는 값이 달라질 틈이 적다. 대신 상품 상세가 같은 프로퍼티를 쓰므로 그 화면도 테스트로 지켜야 한다.

제약: 제약 1(페이지 나누기 금지) · 제약 2(결과 저장 금지) 모두 지킨다. 요청마다 DB에서 읽으므로 R7도 지킨다. R4 영업 매장 필터 · R5 숨김 리뷰 제외 · `ROUND_HALF_UP`(`round()`로 바꾸지 않는다)은 그대로 옮긴다.

## 3. 고치면 어디까지 영향이 가나

- 수정: `catalog/views.py`(`product_list`) · `catalog/models.py`(`Product.ingredient_names` · `stock_total` · `rating_summary`)
- 건드리지 않음: `templates/` · `catalog/shop_views.py` · `catalog/templatetags/` · `catalog/context_processors.py` · `catalog/seeding.py` · `bakery/diagnostics.py` · `reservations/` · `harness/` · 제공 테스트 도구
- 함께 영향받는 화면: 상품 상세 `/products/<slug>/`의 별점(`templates/catalog/product_detail.html:21`이 `rating_summary`를 쓴다). 홈 `/`은 `category_nav()`만 쓰고 안 바뀐다.

| 바꿀 코드 | 영향받는 기능 (화면의 말) | 근거 |
|---|---|---|
| `views.py:product_list` | 판매 중인 상품만 보임(R1) · 종류 순서 · 상품명 가나다순(R2) · 종류 필터 · 재고/리뷰 변경이 다음 요청에 바로 보임(R7) | `urls.py:9`, `product_list.html:17` |
| `Product.ingredient_names` | 주요 재료 3개까지 · 「외 N개」(R3) | `product_list.html:23` |
| `Product.stock_total` | 영업 매장 재고 합 · 「품절」(R4) | `product_list.html:24` |
| `Product.rating_summary` | 목록의 별점 · 「리뷰 없음」(R5) | `product_list.html:27` |
| `Product.rating_summary` | 상품 상세의 리뷰 머리 별점 (새 기능) | `product_detail.html:21` |

### 지킬 기능 후보 (테스트로 지킨다)

`notes/keep-1.md`에는 예시 한 줄(재고 「품절」)뿐이다. 영향받는 기능 중 체크리스트에 없는 것을 알린다.

- ★ 판매 중인 상품만 보인다(R1) — 판매 중지 상품이 섞인 경우
- ★ 종류 순서 · 상품명 가나다순(R2)
- ★ 주요 재료 3개까지, 4개부터 「외 N개」(R3) — 경계 3개 / 4개
- ★ 영업 매장 재고만 더하고 0이면 「품절」(R4) — 휴업 매장 재고가 섞인 경우
- ★ 숨김 리뷰를 뺀 별점 평균, 4.25 → 4.3 반올림, 리뷰 없음(R5)
- 상품명 링크(R6)
- ★ 재고 · 리뷰 변경이 다음 요청에 바로 보인다(R7)
- ★ 상품 상세의 별점 (새 기능, 체크리스트에 없음)
- 종류 필터 `?category=` · 종류별 개수 (체크리스트에 없음)

## 직접 확인하지 못한 것

- 방법 B로 고쳤을 때 실제 쿼리 수(추측: 5개 안팎). 고치지 않았으므로 측정하지 않았다.
