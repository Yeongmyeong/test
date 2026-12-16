# 문제 3 코드 리뷰 (fixed-2 기준 · review-diff)

결론: 필수 수정 0건, 참고 2건. 수정은 `reservations/views.py` 두 줄이고 원인 분석과 맞다.

| 확인 | 결과 | 근거 |
|---|---|---|
| 범위: 바뀐 파일이 「수정 파일」 안 | 통과 | `git diff fixed-2 --stat` → `reservations/views.py | 4 ++--`뿐 |
| 범위: 테스트 · harness · seed · docs 그대로 | 통과 | diff · status에 없음 |
| 기능 유지: OK · RP2~RP6 · PRIO · ST | 통과 | `[회귀 테스트] 8개 중 8개 통과` |
| 기능 유지: 다른 문제 | 통과 | `check.py all` 문제 1 회귀 9/9 · 문제 2 회귀 6/6 |
| 업무 규칙: 휴무 요일은 `weekday()`(0=월요일)로 비교 | 통과 | `views.py:51` |
| 업무 규칙: 하루 한도는 그날 합계(서울 날짜) | 통과 | `views.py:66` `pickup_at__date=pickup_date`, `USE_TZ=True` · `Asia/Seoul` |
| 테스트 값에 맞춘 분기 · 상수 | 없음 | 일반적인 식 두 줄 |
| 요청 완료 | 통과 | `[재현 테스트] 2개 중 2개 통과` |

## 필수 수정
없음

## 참고
- `views.py:66` — 영업시간이 08:00~19:30이라 날짜가 어긋날 일이 없다(추측). 자정을 넘는 매장이 생기면 그 경우를 테스트에 더한다.
- `views.py` — `git diff`에 LF → CRLF 경고가 나온다. 커밋할 때 줄 끝 설정만 확인한다.
