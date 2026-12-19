#!/usr/bin/env python3
"""실제 함쓰가계부 Excel 백업 구조(시트 `함쓰가계부`, A~T 20컬럼) 샘플 픽스처 생성.

- 날짜: 문자열 YYYYMMDD 8자리
- 구분: 지출/수입/이체
- 태그: 쉼표(,) 구분만 사용 — 값 안의 '#'/'/'는 태그 일부로 보존되는지 검증용
- 출금/입금자산(+유형), 보조통화, 할부(불리언), 등록자 포함
- 파일 내 중복 1행 + 금액 누락 오류 1행 포함
"""
from pathlib import Path

from openpyxl import Workbook

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "scripts" / "fixtures" / "hansseu_sample_20col.xlsx"

HEADERS = [
    "날짜", "구분", "기본통화", "기본통화금액", "내용", "분류그룹", "분류", "태그",
    "보조통화", "보조통화환율", "보조통화금액", "출금자산유형", "출금자산",
    "입금자산유형", "입금자산", "할부여부", "할부개월", "할부총개월", "메모", "등록자",
]

# A~T 20개 컬럼 순서 그대로
ROWS = [
    # 1) 지출 — 계좌, 태그에 '#'과 '/' 포함 (쉼표로만 분리되어야 함)
    ["20240305", "지출", "KRW", 12000, "테스트김밥집", "식비", "외식", "#점심/간단,테스트",
     "KRW", 1, 12000, "은행계좌", "생활비 통장", None, None,
     False, None, None, "가져오기 테스트 1", "소이"],
    # 2) 지출 — 카드(즉시결제 은호네이버), 보조통화 USD, 할부(불리언 True + 3/6개월), 신규 분류 자동 생성
    ["20240306", "지출", "KRW", 5500, "테스트카페", "함쓰신규분류", "함쓰테스트항목", "#카페/데이트",
     "USD", 1350.5, 4.07, "신용카드", "은호네이버", None, None,
     True, 3, 6, "가져오기 테스트 2", "은호"],
    # 3) 이체 — 출금자산 → 입금자산
    ["20240307", "이체", "KRW", 100000, "생활비 이체", None, None, "이체",
     "KRW", 1, 100000, "계좌", "은호 계좌", "계좌", "생활비 통장",
     False, None, None, None, "은호"],
    # 4) 파일 내 중복 (1번 행과 동일 → 중복 처리)
    ["20240305", "지출", "KRW", 12000, "테스트김밥집", "식비", "외식", "#점심/간단,테스트",
     "KRW", 1, 12000, "은행계좌", "생활비 통장", None, None,
     False, None, None, "가져오기 테스트 1", "소이"],
    # 5) 오류 — 금액 누락
    ["20240308", "지출", "KRW", None, "금액없음", "식비", "외식", "",
     "KRW", 1, None, "은행계좌", "생활비 통장", None, None,
     False, None, None, None, "소이"],
    # 6) 수입 — 입금자산 사용
    ["20240309", "수입", "KRW", 3200000, "급여 (소이)", "수입", "급여", "급여",
     "KRW", 1, 3200000, None, None, "계좌", "소이 계좌",
     False, None, None, "3월 급여", "소이"],
]


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    ws = wb.active
    ws.title = "함쓰가계부"
    ws.append(HEADERS)
    for row in ROWS:
        ws.append(row)
    # 날짜/태그 등은 문자열 셀로 저장되도록 명시(openpyxl 은 str 을 문자열 셀로 기록)
    wb.save(OUT)
    print(f"wrote {OUT} ({OUT.stat().st_size:,} bytes) rows={len(ROWS)}")


if __name__ == "__main__":
    main()
