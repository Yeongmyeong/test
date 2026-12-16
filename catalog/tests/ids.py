"""기능 · 테스트 ID 검사의 공통 로직 — notes/FEATURE_MAP.md와 테스트 파일의 ID가 어긋나지 않는지 본다.

ID 규칙은 CLAUDE.md 「기능 · 테스트 ID」. 테스트 칸이 빈 행(테스트를 만들기 전인 기능)은 건너뛴다.
"""

import re
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
FEATURE_RE = re.compile(r"^F-(CATALOG|PRICING|PICKUP|COMMON)-\d{3}$")
TEST_RE = re.compile(r"^T-(CATALOG|PRICING|PICKUP|COMMON)-(\d{3})-(FUNC|REG|INT|PERF)-\d{3}$")


def map_rows(domain):
    """FEATURE_MAP.md에서 그 도메인의 행을 [(기능 ID, [(테스트 ID, 이름)])]로 읽는다."""
    rows = []
    for line in (APP / "notes" / "FEATURE_MAP.md").read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 4 and cells[0].startswith(f"F-{domain}-"):
            pairs = re.findall(r"(T-[A-Z]+-\d{3}-[A-Z]+-\d{3})\s*→\s*(test_\w+)", cells[3])
            rows.append((cells[0], pairs))
    return rows


def comment_ids(test_dir):
    """테스트 파일 주석 끝의 `F-… · T-…`와 그 바로 아래 함수 이름을 {테스트 ID: (기능 ID, 함수 이름)}로 읽는다."""
    found = {}
    for path in sorted(Path(test_dir).glob("test_*.py")):
        lines = path.read_text(encoding="utf-8").splitlines()
        for index, line in enumerate(lines):
            match = re.search(r"#.*?(F-[A-Z]+-\d{3})\s*·\s*(T-[A-Z]+-\d{3}-[A-Z]+-\d{3})\s*$", line)
            if match:
                name = next((re.match(r"\s*def (test_\w+)", l).group(1) for l in lines[index + 1:index + 4] if re.match(r"\s*def test_", l)), None)
                found[match.group(2)] = (match.group(1), name)
    return found


def problems(domain, test_dir):
    """어긋난 곳을 글로 돌려준다(없으면 빈 목록): (형식, 중복, 매핑과 주석)."""
    rows = map_rows(domain)
    comments = comment_ids(test_dir)
    fmt, dup, link = [], [], []
    seen_features, seen_tests = set(), set()
    for feature, pairs in rows:
        if not FEATURE_RE.match(feature):
            fmt.append(f"기능 ID 형식: {feature}")
        if feature in seen_features:
            dup.append(f"기능 ID 중복: {feature}")
        seen_features.add(feature)
        number = feature.rsplit("-", 1)[1]
        for test_id, name in pairs:
            match = TEST_RE.match(test_id)
            if not match:
                fmt.append(f"테스트 ID 형식: {test_id}")
            elif match.group(1) != domain or match.group(2) != number:
                fmt.append(f"테스트 ID가 기능과 다르다: {test_id} ← {feature}")
            if test_id in seen_tests:
                dup.append(f"테스트 ID 중복(매핑): {test_id}")
            seen_tests.add(test_id)
            got = comments.get(test_id)
            if got is None:
                link.append(f"매핑의 {test_id}가 테스트 주석에 없다")
            elif got != (feature, name):
                link.append(f"{test_id}: 매핑 {(feature, name)} ≠ 주석 {got}")
    for test_id in comments:
        if test_id not in seen_tests:
            link.append(f"주석의 {test_id}가 매핑에 없다")
    return fmt, dup, link
