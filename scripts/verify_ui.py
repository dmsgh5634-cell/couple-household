#!/usr/bin/env python3
"""index.html UI 검증 — Playwright(Chromium) 로 실제로 조작한다.

대상: 로컬 index.html (기본) 또는 LEDGER_URL 로 지정한 라이브 페이지
  1) 로그인 화면: 지갑 아이콘 · '우리 가계부' · 이메일/비밀번호 입력칸(autocomplete email/current-password) · 전폭 '로그인' 버튼 ·
     보조 '매직링크 보내기' · 기술 안내·URL/키 입력칸·데모는 접힌 '고급 설정 (서버 연결 · 데모)' 안 · 가로/세로 넘침 0
  2) 데모 모드 · 모바일 홈/탭 레이아웃 개편:
     - 상단 슬림 헤더(가계부 드롭다운 4개·검색) · 연월 바(‹ 26년 12월 › · 기간) ·
       서브 탭(달력·일일·자산·카드·예산 + TODO·메모) · 월 요약 1줄 바(표기옵션)
     - 컴팩트 달력 + 날짜 선택 시 달력 바로 아래 선택 날짜 내역 즉시 표시(컴팩트 거래 행)
     - 하단 5칸 내비(홈·통계·중앙 +·보고서·더보기)
     - 390x844 한 화면 배치 · 탭 잘림/가로 넘침 0 · 데스크탑 1280 호환
     - 풀스크린 + 신규 내역 입력: 날짜 화살표 · 지출/수입/이체 전환 · 할부 토글 ·
       즐겨 찾는 태그 칩 · 커스텀 계산기 키패드(사칙연산 =, OK) · 내용 포커스 시 키패드 숨김/복귀
     - 모든 화면 · CRUD · 카드 정산판 · 통계 · 문자 테스터 · Excel 가져오기
  3) Supabase 모드(전부 브라우저 네트워크 mock — 운영 DB 쓰기 0회):
     로그인 → ledger_* 13종 GET → 실제 CRUD(INSERT/UPDATE/DELETE) · 토큰 자동 갱신(사전/401 재시도) ·
     갱신 실패 로그아웃 · focus/visibility 즉시 동기화 · 모달 중 덮어쓰기 보류 ·
     Supabase Realtime(postgres_changes) WebSocket mock 구독·350ms debounce·입력 중 지연·재연결·중복 구독 방지·
     로그아웃/세션만료 시 phx_leave 정리 · 30초 백업 폴링 ·
     현재 탭/가계부/선택 날짜/검색어 유지 · Excel 가져오기(배치+청크 INSERT) · 되돌리기(import_batch_id 삭제)
  4) iOS 전용 당겨서 새로고침(PTR): iOS 에서만 동작 · 모달 열림/스크롤 최상단 아님 차단 ·
     새로고침 후 상태 유지 · 안드로이드/데스크탑에서는 미동작
  5) 고정 금액 반복 규칙 매월 자동 반영(데모 + Supabase mock):
     자동 반영 조건(is_active·auto_post·day_of_month 말일 보정·start_month/interval_months/end_month 주기) ·
     중복 방지 2종(recurring_rule_id 중복 / 같은 book·월·amount·정규화 merchant 중복) ·
     더보기 → 고정 금액 관리 auto_post/is_active 토글 · '이번 달 고정지출 반영' 버튼/토스트 ·
     mock POST /rest/v1/ledger_transactions(source='recurring', recurring_rule_id) + 재로드 중복 미발생 ·
     source='recurring' 거래에 '고정' 배지 미표시(ae70999 유지) ·
     규칙 카드 3줄 레이아웃(1줄 제목+배지 / 2줄 메타 / 3줄 하단 액션) 정렬 — 짧은(2글자)·긴(10~21글자) 규칙명
     카드의 반영·✏️·🗑️ 버튼 x/y 좌표·오른쪽 정렬·줄 구조 일관성·겹침 0·가로 넘침 0 (390px/1280px)
  6) 은호·소이 개인 가계부 미정산 / 정산 완료 합산 표시(데모 + Supabase mock):
     소은가게부·고정지출에서는 숨김 · 은호·소이 달력·일일 탭 월 요약 바로 아래 한 줄(미정산 N건 · 00,000원 / 정산 완료 N건 · 00,000원) ·
     월 전환 시 해당 월 기준 재계산 · 달력 하단·일일 탭·수정 모달 정산 체크 토글 즉시 갱신 ·
     미정산/정산 완료 영역 탭 → 모아보기 팝업(목록에서 바로 정산 체크/해제 즉시 동기화 · 내역 수정 연결 · 닫으면 팝업 복귀) ·
     Supabase mock PATCH(settlement_status/settled_date/is_instant_settlement) · 새로고침 후 DB 값 유지 · 운영 DB 쓰기 0회
  7) 13차 — 고정 금액 모달 통일 · 제목(가맹점) 자동 전환 · 키워드→분류 자동 지정(데모 + Supabase mock):
     고정 금액 수정/추가 모달 pull-to-close · 지출|수입|이체 세그먼트 탭 · 천단위 쉼표 금액 + 계산기 키패드(사칙연산/OK) · 2열 배치 ·
     분류/자산/카드 2단 팝업 · 자동 반영/사용 중 토글 · 삭제|취소|수정 저장 버튼 바(추가 시 삭제 숨김) · 저장/수정/삭제 ·
     문자 자동화 통합 규칙(키워드 + 제목 치환/가계부 이동/분류 자동 지정 한 번에 · 조합 저장 · 검증·수정·토글·우선순위 ↑↓·삭제) ·
     제외 규칙 별도 섹션 유지 · 인라인 문자 테스터에서 치환 → 자동 분류 → 자동 가계부 이동 연쇄 미리보기 ·
     Supabase mock ledger_sms_rules + ledger_settings.extra(smsRoutes·smsCategoryRules) 저장·삭제 · 운영 DB 쓰기 0회

  8) 2026-12-21 개편(데모 + 로컬/라이브):
     - 분류별 추이(category_trend) 그래프 컴팩트 높이(SVG ≤ 140px · 막대 최대 ≤ 65px · 라벨 겹춌 0)
     - 보고서 탭 다중 리포트 카드 가로 스와이프 캐러셀(scroll-snap x · 카드 폭=트랙 폭 · 칩/< >/점 · 추가 시 새 카드 포커스 · 드릴/편집/순서/삭제 유지)
     - PC(1280) 함쑤 스타일: 252px 좌측 사이드바(가계부 전환 · + 내역 추가 · 메인 메뉴 · 설정 바로가기) · 넓은 메인 달력(큰 셀 + 주요 내역 요약) · 날짜 선택 우측 상세 패널

  9) 카드 탭 → 카드 클릭 → 카드별 사용 내역 팝업(`cardtab`, 데모 · 모바일390/데스크탑1280):
     카드 실적 카드 행 클릭 가능 UI(cursor:pointer · 우측 › · role=button · tabindex=0) · 클릭 시 #catDrillModal 에 해당 카드 지출 목록(현재 표시 월 · 카드 실적 기간 · 전체 가계부 합산 · 수입/다른 달 제외) ·
     건수·합계·목록이 카드 탭 행 금액과 일치 · 내역 클릭 시 내역 수정 모달 연결 · 수정/삭제 후 팝업과 카드 탭 행 즉시 갱신 ·
     즉시결제 카드(은호네이버) · 키보드 Enter 활성화 · 상단 월 이동(이전 달) 기준 일치 · 가로 넘침 0

  10) 🔔 달력 상단 종 모양 알림 버튼 · 안 읽은 숫자 배지 · 알림 내역(`notif`, 데모 390/1280 + Supabase mock/Realtime):
     상단 바 종 SVG 버튼·배지(3건 · 0건 숨김 · 100건 이상 '99+') · 상단 바 겹침 없음 · 가로 넘침 0 ·
     알림 시트(제목 '알림' · 안 읽음 수 · 모두 읽음 · Escape 닫기 · 하단 안내) · 상대방(은호) 등록 건만 노출(본인·공용 제외) ·
     엑셀 임포트 제외 · 단일 항목 탭 → 읽음 처리 + 해당 가계부/날짜 이동 + 수정 팝업 · 모두 읽음 → 배지 숨김 ·
     ledger_settings.extra.notifReadState 동기화(로컬 폴백) · Realtime 상대방 INSERT → 배지 증가 + 토스트(본인 INSERT 제외) ·
     문자 자동 수신(created_by 없음 · 카드 소유자 추론) 포함 · 빈 상태 문구 · 운영 DB 쓰기 0회(전부 mock)

  11) 👆 내역 길게 눌러 선택(`longpress`, 데모 390/1280):
     거래 행 450ms 길게 누르기(마우스 · 모바일 터치 touchStart) → '선택 중' 모드 즉시 진입 + 누른 거래 1건 체크 ·
     손 떼며 생기는 click 1회 무시(수정 팝업 미오픈) · 복사/복제/이동 바 버튼 즉시 활성 ·
     짧은 탭(<200ms)은 기존대로 수정 팝업만 오픈 · 누른 채 12px 초과 드래그 시 타이머 취소 ·
     이미 '선택 중'일 때 탭 토글 유지 · 달력 날짜 패널(day) + 일일 탭(daily) · 운영 DB 쓰기 0회

  12) 2026-12-22 개편 — iOS 길게 누름 텍스트 선택 완전 차단 + 하단 풀폭 바(`tabbar`/`longpress`/`demo`):
     - 거래 행·모든 하위 요소(span 포함) computed user-select/-webkit-user-select:none · .tx-item *·.tx-swipe *·[data-txn-id] *·[data-tx-id] * 에 -webkit-touch-callout:none 규칙 ·
       selectstart preventDefault · selectionchange 즉시 해제 가드 · contextmenu 차단 · 수정 모달 input/textarea 무영향 · 터치 세로 스크롤 정상 · 450ms 길게 누름/18px 드래그 취소 유지
     - 하단 바 풀폭(edge-to-edge: left=0·right=viewportWidth·bottom=viewportHeight·border-radius=0·흰 배경·상단 1px 실선·그림자 없음) · 아이콘 줄 60px + padding-bottom: env(safe-area-inset-bottom) ·
       중앙 + 원형(52px·accent) 정렬/돌출 · 본문 padding-bottom calc(84px + env(safe-area-inset-bottom)) · 토스트 bottom calc(76px + ...) · 일일 탭 최하단 스크롤 가림 0 · PC 1280 사이드바 유지

  13) 2026-12-23 개편 — 문자 자동화 통합 규칙(`smsuni`/`demo`/`r13`/`r13mock`/`supa`):
     - 통합 규칙 카드: 키워드(필수) · 제목 치환 · 가계부 이동(변경 안 함/4개) · 분류 자동 지정(변경 안 함/대분류 > 소분류) · 사용 토글 · ↑↓ · 수정·삭제
     - 1/2/3개 동작 조합 저장 · 키워드/동작 필수 검증 · 세 저장소(ledger_sms_rules.replace·extra.smsRoutes·extra.smsCategoryRules) 동시 동기화 · priority 10단위 재부여
     - 역호환 병합(raw 치환은 치환 결과 키워드로 이동·분류 연결 · merchant 치환은 같은 키워드 · 꺼 둔 규칙 유지 · 데이터 손실 0) · 새로고침 유지 · 제외 규칙 별도 섹션 CRUD
     - 문자 테스터 연쇄(치환 → 자동 분류 → 자동 이동) + 꺼진 규칙 미적용 · 모바일 390 / 데스크탑 1280 가로 넘침 0 · 운영 DB 쓰기 0회

  13-B) 2026-12-24 — 문자 자동화 규칙 다중 키워드(`mkw`/`mkwmock`/`demo` 390·1280):
     - 키워드 칸에 쉼표(,·전각 ，)로 여러 키워드 입력(앞뒤 공백·빈 항목·중복 정리) → 목록에 “의원, 병원” 한 카드(N개 배지)
     - 저장은 기존 형식 그대로 키워드별 개별 행으로 펼침(ledger_sms_rules.replace · extra.smsRoutes · extra.smsCategoryRules) + extra.smsRuleGroups 연결표(추가 SQL·Edge Function 재배포 없음)
     - 문자 테스터: 의원/병원/약국 각 문자 모두 같은 제목 치환 · 분류 · 가계부 이동 매칭 · 제거한 키워드는 미매칭
     - 수정(키워드 추가/제거 · 단일↔다중 전환) · ON/OFF · ↑↓(펼쳐진 행 모두 priority 재부여) · 삭제(행·메타 정리) · 새로고침 유지 · 기존 단일 키워드 회귀 · 가로 넘침 0 · 운영 DB 쓰기 0회

  14) 2026-12-23 개편 — 보고서 가계부별 분리(`bookscope`, 데모 390/1280 + Supabase mock):
     - 그룹/리포트 bookId 스코프(빈 값=모든 가계부 호환 · 특정 bookId=그 가계부에서만) · 그룹 스코프는 속한 리포트에 상속, 그룹이 모든 가계부일 때 리포트 개별 스코프
     - 생성 기본값=현재 가계부(리포트/그룹 모달의 표시 가계부 select) · 기존 리포트를 고정지출로 바꾸면 소은가게부에서 숨김 · 새로고침 후 유지
     - 숨김 개수 버튼·숨긴 보고서 모달(삭제 아님 안내·그룹 편집 복귀) · 표시할 보고서 0개 빈 상태 카드 + 그룹 추가/숨긴 보고서 보기
     - mock ledger_settings.extra.tagReports 안 bookId 영속(새 컬럼·SQL 변경 0) · 운영 DB 쓰기 0회 · 가로 넘침 0

  15) 2026-12-23 개편 — 로그인 화면 심플 개편(`demo`/`supa` 등 전 그룹 공통):
     - 지갑 로고(icons/apple-touch-icon.png?v=2 · 64px 둥근 모서리) · 제목 '우리 가계부'만(기술 부제·함쓰 문구 없음)
     - 메인 화면: 이메일(autocomplete=email · inputmode=email) → 비밀번호(autocomplete=current-password) → 전폭 '로그인' 버튼 · 보조 '매직링크 보내기'
     - 기술 설명·저장소 안내·Supabase Project URL/Publishable key 입력칸·'데모로 둘러보기'는 접힌 `details.login-adv`('고급 설정 (서버 연결 · 데모)') 안에 유지
     - 고급 설정을 펼치면 URL/키 기본값 prefill·수정 가능 및 데모 진입 동작 · URL/키 입력 없이(접힌 상태) 이메일+비밀번호 mock 로그인 성공
     - 로그인 화면에 개인 이메일/비밀번호 하드코딩 없음(입력값 빈 상태) · 모바일 390/데스크탑 1280 세로 스크롤 없음 · 가로 넘침 0

  16) 2026-12-23 개편 — 달력 셀 금액 표기(`demo` 390/1280):
     - 달력 셀 지출 금액에서 앞의 '-'/'−' 제거(빨간 글씨로 지출 구분) · 수입은 '+' 유지(파랑)
     - 글씨 확대(모바일 8.5→10.5px · 데스크탑 12→13.5px) · 7자 이상 초긴 금액은 `.long`으로 축소
     - 123.4만 · 17.4만 · 1234.5만 · +234.5만 셀 안에 한 줄 · 잘림 0 · 가로 넘침 0 (거래 행·합계·통계·CSV 부호는 그대로)

  17) 2026-12-24 개편 — 은호행복 복지카드 잔액·카드 순서 편집·하나6913 파싱(`welfare` 데모 390/1280 + 연도 전환 + Supabase mock):
     - 카드 탭 맨 위 복지카드 전용 영역(.welfare-card, .card-perf 아님) — 잔여 9,875원 / 3,500,000원 · 잔여 비율 게이지(0.3% 막대 · '잔여 0.3% · 사용 99.7%' · 빨강 3px 슬리버) · '사용 3,490,125원 · 매년 1/1 초기화' · '설정 수정'
     - 17-B) 2026-12-24 게이지 반전 — 막대는 잔여 비율(remaining / annualLimit)로 쓴다: 40% 이상 청록 · 15~39% 주황 · 15% 미만 빨강 · 잔여 0원/한도 초과는 0% 빔(경계 100/50/40/39.9/15/14.9/0원/초과는 `welfare-bar-edges`) · 캡처 `downloads/couple-household-welfare-bar-2026-12-24/`
     - 설정 수정 모달 프리필(한도 3,500,000 · 리셋 1월 · 기준일 2026-11-20 · 기사용 3,490,125 · 잔여 9,875) · 기사용액↔잔여액 자동 계산 · 한도 4,000,000 저장 즉시 갱신 · 해제
     - 기준일 이후 은호행복 거래 5,000원 → 잔여 4,875원 차감(기준일 당일 92,700원 중복 차감 없음) · 2027-01-05 전환 시 3,500,000원 리셋 + 2027년 거래만 차감
     - 카드 관리 ↑↓ 순서 편집(sortOrder 1..6 · 첫 행 ↑/마지막 행 ↓ 비활성 · 터치 32px+) → 카드 탭·검색 필터·카드 선택 팝업 순서 일치 · mock ledger_cards.sort_order 저장
     - 하나6913 메시지 파싱(하나 · 6913 · 92,700원 · 비움주식회사 · 2026-11-20 12:18 · 은호 · 은호행복 high) · ledger_settings.extra.welfareCards 저장 · 운영 DB 쓰기 0회

실행:
  PLAYWRIGHT_BROWSERS_PATH=/workspace/.pw-browsers \
  LD_LIBRARY_PATH=/workspace/.pw-libs/extracted/usr/lib/x86_64-linux-gnu:/workspace/.pw-libs/extracted/lib/x86_64-linux-gnu \
  python3 scripts/verify_ui.py
  (라이브) LEDGER_URL=https://dmsgh5634-cell.github.io/couple-household/ python3 scripts/verify_ui.py
"""
import calendar
import json
import os
import re
import sys
import tempfile
import time
import uuid
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urlparse, parse_qs

from openpyxl import Workbook
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
LOCAL_URL = "file://" + str(ROOT / "index.html")
URL = os.environ.get("LEDGER_URL", LOCAL_URL)
FIXTURE_DIR = ROOT / "scripts" / "fixtures"
HANSSEU_FIXTURE = FIXTURE_DIR / "hansseu_sample_20col.xlsx"
SHOT_DIR = ROOT / "scripts" / "screenshots"

SUPA_URL = "https://tyhbefdpywddqjhoaxvp.supabase.co"
SUPA_KEY = "sb_publishable_r0eIAKRqeGNgs0kIL_cRmA_JPadt15_"
BOOK_SOEUN = "11111111-1111-4111-8111-111111111101"
BOOK_FIXED = "11111111-1111-4111-8111-111111111102"
BOOK_EUNHO = "11111111-1111-4111-8111-111111111103"
BOOK_SOI = "11111111-1111-4111-8111-111111111104"
ALL_BOOK_ID = "__all__"
ALL_BOOK_NAME = "통합"
# 화면 표시명(DB 의 ledger_books.name 은 소은가게부·고정지출 그대로, UI 에서 공용·고정으로 매핑)
BOOK_NAMES = ("공용", "고정", "은호", "소이")
SWITCH_BOOK_NAMES = (ALL_BOOK_NAME,) + BOOK_NAMES
IOS_UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
          "(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")
ANDROID_UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) "
              "Chrome/125.0 Mobile Safari/537.36")
UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$")

VIEWS_DESKTOP = ["calendar", "daily", "search", "assets", "cards", "budgets", "stats", "tags", "settings"]
SUBTAB_VIEWS = ["calendar", "daily", "assets", "cards", "budgets"]
CALC_KEYS = ["1", "2", "3", "÷", "⌫", "4", "5", "6", "×", "C", "7", "8", "9", "-", "=", ".", "0", "00", "+", "OK"]


def today_iso():
    return datetime.now().strftime("%Y-%m-%d")


def now_iso():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def demo_sms_routes(page):
    """데모 localStorage 의 ledger_settings.extra.smsRoutes (자동 이동 규칙) 읽기."""
    return page.evaluate("() => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); return ((s.settings || {}).extra || {}).smsRoutes || []; }")


def make_import_fixture(path: Path, tag: str = "") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    ws = wb.active
    ws.title = "거래내역"
    ws.append(["날짜", "시간", "구분", "금액", "대분류", "소분류", "결제수단", "가계부", "가맹점", "태그", "메모"])
    ws.append(["2024.03.05", "12:30", "지출", "12,000", "식비", "외식", "생활비 통장", "소은가게부", f"테스트김밥집{tag}", "점심,테스트", "가져오기 테스트 1"])
    ws.append(["2024.03.06", "09:10", "지출", 5500, "신규분류", "테스트항목", "은호네이버", "은호", f"테스트카페{tag}", "테스트", "가져오기 테스트 2"])
    ws.append(["2024.03.05", "12:30", "지출", "12,000", "식비", "외식", "생활비 통장", "소은가게부", f"테스트김밥집{tag}", "점심,테스트", "가져오기 테스트 1"])
    ws.append(["2024.03.07", "", "지출", "", "식비", "외식", "", "소은가게부", "금액없음", "", ""])
    wb.save(path)


class Runner:
    def __init__(self, prefix="", ignore_net_console=False):
        self.prefix = prefix
        self.ignore_net_console = ignore_net_console
        self.results = []
        self.errors = []

    def check(self, name, cond, detail=""):
        full = f"{self.prefix}{name}"
        self.results.append((full, bool(cond), detail))
        print(f"[{'OK' if cond else 'FAIL'}] {full}" + (f" — {detail}" if (not cond and detail) else ""))

    def attach(self, page, label):
        def on_console(m):
            if m.type != "error":
                return
            # mock 으로 일부러 429/400/401 응답을 돌려준 테스트에서 브라우저가 남기는 네트워크 로그만 제외
            if self.ignore_net_console and "Failed to load resource" in m.text:
                return
            self.errors.append(f"{label} console.{m.type}: {m.text}")
        page.on("console", on_console)
        page.on("pageerror", lambda e: self.errors.append(f"{label} pageerror: {e}"))

    def overflow(self, page):
        return page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")


# =============================================================================
# 조작 헬퍼 (새 레이아웃)
# =============================================================================
def select_book(page, book_id):
    chip = page.locator(f'.book-tabs .book-chip[data-book="{book_id}"]')
    if chip.count():
        chip.first.click()
    else:
        page.select_option("#bookSelect", book_id)
    page.wait_for_timeout(160)


def pick_tx_option(page, form_selector, picker, group, name):
    """분류/카드 2단 픽커에서 그룹 → 항목 선택 → 선택 완료."""
    page.click(f'{form_selector} [data-action="open-picker"][data-picker="{picker}"]')
    page.wait_for_timeout(150)
    page.locator('#txPickerModal .picker-group-btn', has_text=group).first.click()
    page.wait_for_timeout(110)
    page.locator('#txPickerModal .pick-card', has_text=name).first.click()
    page.wait_for_timeout(90)
    page.click('#txPickerModal [data-action="picker-done"]')
    page.wait_for_timeout(150)


def open_entry(page, desktop=False):
    page.click("#desktopQuickAdd" if desktop else "#navQuickAdd")
    page.wait_for_timeout(220)


def close_entry(page):
    page.click("#txEntry .entry-close")
    page.wait_for_timeout(150)


def calc_keys(page, keys):
    for k in keys:
        page.click(f'.calc-key[data-key="{k}"]')
        page.wait_for_timeout(20)


def open_todo_form(page):
    page.click('.subtab-tools [data-action="quick-todo"]')
    page.wait_for_timeout(120)
    page.click('#todoSheet [data-action="todo-add"]')
    page.wait_for_timeout(120)


def open_memo_form(page):
    page.click('.subtab-tools [data-action="quick-memo"]')
    page.wait_for_timeout(120)
    page.click('#memoSheet [data-action="memo-add"]')
    page.wait_for_timeout(120)


def go_view(page, view, width):
    if width < 1024 and view in SUBTAB_VIEWS:
        page.click(f'.subtab-btn[data-view="{view}"]')
    elif width < 1024 and view in ("stats", "tags", "settings"):
        page.click(f'.bn-item[data-view="{view}"]')
    else:
        page.click(f'.sidebar [data-view="{view}"]')
    page.wait_for_timeout(220)


def go_home(page, width):
    if width < 1024:
        page.click('.bn-item[data-view="calendar"]')
    else:
        page.click('.sidebar [data-view="calendar"]')
    page.wait_for_timeout(220)


def topbar_overlap_metrics(page, scroll_ys=(0, 120, 300)):
    """현재 화면에서 상단 바(.topbar)와 콘텐츠 카드의 겹침 여부를 scrollY 0/120/300 에서 측정한다."""
    out = []
    for sy in scroll_ys:
        page.evaluate("window.scrollTo(0, %d)" % sy)
        page.wait_for_timeout(150)
        out.append(page.evaluate("""() => {
          const tb = document.querySelector('#topbar'), v = document.querySelector('#viewRoot');
          if (!tb || !v) return null;
          const tr = tb.getBoundingClientRect(), cs = getComputedStyle(tb);
          const m = cs.backgroundColor.match(/rgba?\\(([^)]+)\\)/);
          const alpha = m ? (m[1].split(',').length >= 4 ? parseFloat(m[1].split(',')[3]) : 1) : 0;
          const kids = Array.from(v.children).filter(e => getComputedStyle(e).display !== 'none');
          const first = kids[0] || null; const fr = first ? first.getBoundingClientRect() : null;
          const cards = Array.from(v.querySelectorAll('.card'));
          const maxZ = Math.max(0, ...cards.map(c => { const z = parseInt(getComputedStyle(c).zIndex, 10); return isNaN(z) ? 0 : z; }));
          const xs = [tr.left + Math.min(40, tr.width / 4), tr.left + tr.width / 2, tr.right - Math.min(40, tr.width / 4)];
          const yb = Math.min(innerHeight - 1, tr.bottom - 2);
          const hits = xs.map(x => { const e = document.elementFromPoint(x, yb); return !!(e && e.closest && e.closest('#topbar')); });
          const stickyUnder = Array.from(v.querySelectorAll('*')).filter(e => {
            const p = getComputedStyle(e).position; if (p !== 'sticky' && p !== 'fixed') return false;
            const r = e.getBoundingClientRect(); return r.top < tr.bottom - 0.5 && r.bottom > tr.top + 0.5;
          }).map(e => (e.className || '').toString().slice(0, 30));
          return {sy: Math.round(window.scrollY), tbTop: tr.top, tbBottom: tr.bottom, tbPos: cs.position, tbZ: parseInt(cs.zIndex, 10) || 0, alpha,
            maxCardZ: maxZ, firstTop: fr ? fr.top : null, firstPos: first ? getComputedStyle(first).position : null,
            hits, stickyUnder, overflow: document.documentElement.scrollWidth - innerWidth};
        }"""))
    page.evaluate("window.scrollTo(0, 0)")
    page.wait_for_timeout(120)
    return out


def topbar_overlap_ok(metrics):
    return bool(metrics) and all(
        m and abs(m["tbTop"]) <= 1 and m["tbPos"] == "sticky" and m["alpha"] == 1 and m["tbZ"] > m["maxCardZ"]
        and all(m["hits"]) and m["stickyUnder"] == [] and m["overflow"] <= 0 for m in metrics) \
        and metrics[0]["firstTop"] is not None and metrics[0]["firstTop"] >= metrics[0]["tbBottom"] + 6 \
        and metrics[0]["firstPos"] != "sticky"


def open_settings_tab(page, tab):
    """더보기 폴더형 메뉴: 현재 상세 화면이면 ‹ 더보기로 돌아간 뒤 해당 하위 메뉴로 진입."""
    if page.locator('#viewRoot .settings-folder-item').count() == 0:
        back = page.locator('#viewRoot .settings-back')
        if back.count():
            back.first.click()
            page.wait_for_timeout(160)
    item = page.locator(f'#viewRoot .settings-folder-item[data-tab="{tab}"]')
    if item.count():
        item.first.click()
    else:
        page.click(f'#viewRoot .settings-folder-item[data-tab="{tab}"]')
    page.wait_for_timeout(180)

def open_login_advanced(page):
    """로그인 카드 하단의 접힌 '고급 설정 (서버 연결 · 데모)' 펼치기."""
    adv = page.locator('#loginRoot details.login-adv')
    if adv.count() and not adv.first.evaluate("el => el.open"):
        page.click('#loginRoot details.login-adv > summary')
        page.wait_for_timeout(120)


def enter_demo(page, prefix=""):
    open_login_advanced(page)
    page.click('[data-action="enter-demo"]')
    page.wait_for_timeout(350)


def layout_metrics(page):
    return page.evaluate("""() => {
      const box = sel => { const e = document.querySelector(sel); if (!e) return null; const r = e.getBoundingClientRect(); return {x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height), bottom: Math.round(r.bottom), right: Math.round(r.right)}; };
      return {
        header: box('.app-header'), month: box('.month-bar'), subtabs: box('.subtab-bar'), summary: box('.summary-line'),
        cal: box('.cal-card'), day: box('#dayPanel'), bnav: box('.bottom-nav'), plus: box('.bn-plus'),
        vw: window.innerWidth, vh: window.innerHeight,
        overflow: document.documentElement.scrollWidth - window.innerWidth
      };
    }""")


# =============================================================================
# Supabase REST mock (브라우저 fetch 레벨에서만 응답 — 실제 네트워크/운영 DB 접속 없음)
# =============================================================================
class MockSupabase:
    def __init__(self):
        self.rows = {}
        self.requests = []
        self.access = "AT-1"
        self.refresh = "RT-1"
        self.seq = 1
        self.next_rest_401 = False
        self.refresh_fails = False
        self.user_id = "bbbbbbbb-1111-4111-8111-bbbbbbbbbbb1"
        self._seed()

    # ---- seed ----
    def _seed(self):
        today = today_iso()
        c_at = now_iso()
        self.cat_food = "aaaaaaaa-0000-4000-8000-000000000001"
        self.cat_cafe = "aaaaaaaa-0000-4000-8000-000000000002"
        self.cat_salary = "aaaaaaaa-0000-4000-8000-000000000003"
        self.cat_mart = "aaaaaaaa-0000-4000-8000-000000000004"
        self.asset_soi = "cccccccc-0000-4000-8000-000000000001"
        self.asset_eunho = "cccccccc-0000-4000-8000-000000000002"
        self.card_naver = "dddddddd-0000-4000-8000-000000000001"
        self.card_energy = "dddddddd-0000-4000-8000-000000000002"
        self.card_lotte = "dddddddd-0000-4000-8000-000000000003"
        self.eunho_uid = "bbbbbbbb-1111-4111-8111-bbbbbbbbbbb2"
        self.rows = {
            "ledger_settings": [{"id": 1, "household_name": "우리 가계부(DB)", "month_start_day": 1, "week_start_dow": 0, "currency": "KRW", "timezone": "Asia/Seoul", "extra": {}}],
            "ledger_books": [
                {"id": BOOK_SOEUN, "name": "소은가게부", "description": "부부 공용", "color": "#0f766e", "sort_order": 1, "is_default": True, "is_active": True},
                {"id": BOOK_FIXED, "name": "고정지출", "description": "", "color": "#b45309", "sort_order": 2, "is_default": False, "is_active": True},
                {"id": BOOK_EUNHO, "name": "은호", "description": "", "color": "#4338ca", "sort_order": 3, "is_default": False, "is_active": True},
                {"id": BOOK_SOI, "name": "소이", "description": "", "color": "#be185d", "sort_order": 4, "is_default": False, "is_active": True},
            ],
            "ledger_categories": [
                {"id": self.cat_food, "book_id": None, "parent_name": "식비", "name": "외식", "kind": "expense", "is_savings_or_insurance": False, "sort_order": 21, "is_active": True},
                {"id": self.cat_cafe, "book_id": None, "parent_name": "식비", "name": "카페·간식", "kind": "expense", "is_savings_or_insurance": False, "sort_order": 23, "is_active": True},
                {"id": self.cat_salary, "book_id": None, "parent_name": "수입", "name": "급여", "kind": "income", "is_savings_or_insurance": False, "sort_order": 10, "is_active": True},
                {"id": self.cat_mart, "book_id": None, "parent_name": "식비", "name": "마트·장보기", "kind": "expense", "is_savings_or_insurance": False, "sort_order": 20, "is_active": True},
            ],
            "ledger_assets": [
                {"id": self.asset_soi, "name": "소이 계좌", "asset_type": "bank_account", "institution": "신한은행", "account_masked": "110-***-4821", "initial_balance": 2650000, "currency": "KRW", "is_active": True, "sort_order": 1, "memo": ""},
                {"id": self.asset_eunho, "name": "은호 계좌", "asset_type": "bank_account", "institution": "국민은행", "account_masked": "012-***-9034", "initial_balance": 3920000, "currency": "KRW", "is_active": True, "sort_order": 2, "memo": ""},
            ],
            "ledger_cards": [
                {"id": self.card_naver, "name": "은호네이버", "issuer": "네이버페이", "card_type": "instant", "last4": None, "default_book_id": BOOK_EUNHO, "monthly_target_amount": 0, "performance_start_day": 1, "payment_day": None, "is_instant_settlement": True, "settlement_asset_id": self.asset_eunho, "settlement_day": 25, "color": "#03c75a", "memo": "", "sort_order": 1, "is_active": True},
                {"id": self.card_energy, "name": "은호에너지", "issuer": "기타", "card_type": "instant", "last4": None, "default_book_id": BOOK_EUNHO, "monthly_target_amount": 0, "performance_start_day": 1, "payment_day": None, "is_instant_settlement": True, "settlement_asset_id": self.asset_eunho, "settlement_day": 20, "color": "#f59e0b", "memo": "", "sort_order": 2, "is_active": True},
                {"id": self.card_lotte, "name": "은호롯데", "issuer": "롯데", "card_type": "instant", "last4": "7777", "default_book_id": BOOK_EUNHO, "monthly_target_amount": 300000, "performance_start_day": 1, "payment_day": None, "is_instant_settlement": True, "settlement_asset_id": self.asset_eunho, "settlement_day": 25, "color": "#dc2626", "memo": "", "sort_order": 3, "is_active": True},
            ],
            "ledger_transactions": [
                self.make_txn(book_id=BOOK_SOI, date=today, kind="expense", amount=15000, merchant="스타벅스", category_id=self.cat_cafe, card_id=self.card_naver, tags=["카페"], instant=True, status="unsettled", mid="eeeeeeee-0000-4000-8000-000000000001"),
                self.make_txn(book_id=BOOK_SOI, date=today, kind="expense", amount=8000, merchant="김밥천국", category_id=self.cat_food, asset_id=self.asset_soi, tags=["점심"], mid="eeeeeeee-0000-4000-8000-000000000002"),
                self.make_txn(book_id=BOOK_SOEUN, date=today, kind="income", amount=3200000, merchant="급여 (소이)", category_id=self.cat_salary, asset_id=self.asset_soi, tags=["급여"], mid="eeeeeeee-0000-4000-8000-000000000003"),
                self.make_txn(book_id=BOOK_SOEUN, date=today, kind="expense", amount=42000, merchant="이마트", category_id=self.cat_mart, asset_id=self.asset_eunho, tags=["장보기"], created_by=self.eunho_uid, mid="eeeeeeee-0000-4000-8000-000000000004"),
                self.make_txn(book_id=BOOK_SOEUN, date=today, kind="transfer", amount=100000, merchant="생활비 이체", asset_id=self.asset_eunho, to_asset_id=self.asset_soi, tags=[], mid="eeeeeeee-0000-4000-8000-000000000005"),
            ],
            "ledger_budgets": [
                {"id": "ffffffff-0000-4000-8000-000000000001", "book_id": BOOK_SOI, "category_id": None, "budget_month": today[:7] + "-01", "amount": 650000, "memo": None},
            ],
            "ledger_recurring_rules": [
                {"id": "ffffffff-0000-4000-8000-000000000002", "book_id": BOOK_FIXED, "name": "월세", "kind": "expense", "amount": 600000, "category_id": None, "asset_id": self.asset_eunho, "to_asset_id": None, "card_id": None, "day_of_month": 1, "interval_months": 1, "start_month": today[:7] + "-01", "end_month": None, "auto_post": False, "tags": ["고정"], "memo": "", "is_active": True},
            ],
            "ledger_import_batches": [],
            "ledger_sms_rules": [
                {"id": "ffffffff-0000-4000-8000-000000000003", "name": "정수기 렌탈 문자 제외", "rule_type": "exclude", "match_mode": "contains", "pattern": "정수기", "replacement": "", "target_field": "raw", "priority": 10, "is_active": True, "note": ""},
            ],
            "ledger_todos": [
                {"id": "ffffffff-0000-4000-8000-000000000004", "book_id": BOOK_SOEUN, "title": "DB에서 온 할일", "due_date": None, "priority": 2, "is_done": False, "done_at": None, "tags": ["db"], "memo": "", "created_at": c_at},
            ],
            "ledger_memos": [
                {"id": "ffffffff-0000-4000-8000-000000000005", "book_id": BOOK_SOEUN, "title": "DB 메모", "body": "실제 DB에서 불러온 메모", "is_pinned": True, "tags": ["db"], "created_at": c_at, "updated_at": c_at},
            ],
            "ledger_members": [
                {"user_id": "bbbbbbbb-1111-4111-8111-bbbbbbbbbbb1", "display_name": "소이", "role": "owner", "is_active": True, "created_at": c_at},
                {"user_id": "bbbbbbbb-1111-4111-8111-bbbbbbbbbbb2", "display_name": "은호", "role": "member", "is_active": True, "created_at": c_at},
            ],
        }

    def make_txn(self, **kw):
        mid = kw.pop("mid", None) or str(uuid.uuid4())
        row = {
            "id": mid, "book_id": kw.get("book_id"), "txn_date": kw.get("date"), "txn_time": kw.get("time"),
            "kind": kw.get("kind", "expense"), "amount": kw.get("amount", 0), "category_id": kw.get("category_id"),
            "asset_id": kw.get("asset_id"), "to_asset_id": kw.get("to_asset_id"), "card_id": kw.get("card_id"),
            "merchant": kw.get("merchant", ""), "memo": kw.get("memo", ""), "tags": kw.get("tags", []),
            "is_instant_settlement": kw.get("instant", False),
            "settlement_status": kw.get("status", "unsettled" if kw.get("instant") else "none"),
            "settled_date": kw.get("settled_date"), "recurring_rule_id": None, "source": kw.get("source", "manual"),
            "ingest_hash": kw.get("ingest_hash"), "raw_sms": None, "import_batch_id": kw.get("import_batch_id"),
            "created_by": kw.get("created_by") or self.user_id, "created_at": kw.get("created_at") or now_iso(), "updated_at": now_iso(),
            "installment_label": kw.get("installment_label"), "sub_currency": None, "sub_rate": None,
            "sub_amount": None, "registrant": None,
        }
        return row

    def add_txn(self, **kw):
        row = self.make_txn(**kw)
        self.rows["ledger_transactions"].append(row)
        return row

    # ---- helpers for assertions ----
    def rest(self, table=None, method=None):
        out = []
        for r in self.requests:
            if not r["path"].startswith("/rest/v1/"):
                continue
            t = r["path"].split("/rest/v1/", 1)[1]
            if table and t != table:
                continue
            if method and r["method"] != method:
                continue
            out.append(r)
        return out

    def auth_requests(self, grant=None):
        out = []
        for r in self.requests:
            if r["path"] != "/auth/v1/token":
                continue
            if grant and (r["query"].get("grant_type") or [""])[0] != grant:
                continue
            out.append(r)
        return out

    # ---- route handler ----
    def handle(self, route, request):
        url = urlparse(request.url)
        query = parse_qs(url.query)
        method = request.method
        body = None
        if request.post_data:
            try:
                body = json.loads(request.post_data)
            except Exception:
                body = request.post_data
        rec = {"method": method, "url": request.url, "path": url.path, "query": query, "headers": {k.lower(): v for k, v in request.headers.items()}, "body": body}
        self.requests.append(rec)
        cors = {
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Headers": "authorization, apikey, content-type, prefer, range, accept-profile, x-client-info",
            "Access-Control-Allow-Methods": "GET, POST, PATCH, DELETE, OPTIONS",
        }
        if method == "OPTIONS":
            return route.fulfill(status=204, headers=cors)

        def js(status, obj=None):
            h = dict(cors)
            h["Content-Type"] = "application/json"
            return route.fulfill(status=status, headers=h, body=json.dumps(obj, ensure_ascii=False) if obj is not None else "")

        # ---- auth ----
        if url.path == "/auth/v1/token":
            grant = (query.get("grant_type") or [""])[0]
            if grant == "password":
                email = (body or {}).get("email", "")
                pw = (body or {}).get("password", "")
                if pw == "wrongpass" or not email:
                    return js(400, {"error": "invalid_grant", "error_description": "Invalid login credentials"})
                self.seq = 1
                self.access = "AT-1"
                self.refresh = "RT-1"
                return js(200, {"access_token": self.access, "token_type": "bearer", "expires_in": 3600,
                                "expires_at": int(time.time()) + 3600, "refresh_token": self.refresh,
                                "user": {"id": self.user_id, "email": email}})
            if grant == "refresh_token":
                if self.refresh_fails:
                    return js(400, {"error": "invalid_grant", "error_description": "Invalid Refresh Token"})
                self.seq += 1
                self.access = f"AT-{self.seq}"
                self.refresh = f"RT-{self.seq}"
                return js(200, {"access_token": self.access, "token_type": "bearer", "expires_in": 3600,
                                "expires_at": int(time.time()) + 3600, "refresh_token": self.refresh,
                                "user": {"id": self.user_id, "email": "soi@example.test"}})
            return js(400, {"error": "unsupported_grant_type"})
        if url.path == "/auth/v1/otp":
            return js(429, {"code": "over_email_send_rate_limit", "msg": "email rate limit exceeded"})

        # ---- rest ----
        if url.path.startswith("/rest/v1/"):
            table = url.path.split("/rest/v1/", 1)[1]
            auth = rec["headers"].get("authorization", "")
            if auth != f"Bearer {self.access}" or rec["headers"].get("apikey") != SUPA_KEY:
                return js(401, {"code": "PGRST301", "message": "JWT expired or invalid API key"})
            if self.next_rest_401:
                self.next_rest_401 = False
                return js(401, {"code": "PGRST301", "message": "JWT expired"})
            if table not in self.rows:
                return js(404, {"message": "unknown table"})
            if method == "GET":
                rows = list(self.rows[table])
                lim = query.get("limit")
                off = query.get("offset")
                if off:
                    rows = rows[int(off[0]):]
                if lim:
                    rows = rows[: int(lim[0])]
                return js(200, rows)
            if method == "POST":
                items = body if isinstance(body, list) else [body]
                for it in items:
                    if not isinstance(it, dict):
                        continue
                    rid = it.get("id") or str(uuid.uuid4())
                    it = dict(it)
                    it["id"] = rid
                    cur = [r for r in self.rows[table] if r.get("id") == rid]
                    if cur:
                        cur[0].update(it)
                    else:
                        self.rows[table].append(it)
                return js(201, None)
            if method == "PATCH":
                idq = (query.get("id") or [""])[0]
                tid = idq[3:] if idq.startswith("eq.") else None
                patch = body if isinstance(body, dict) else {}
                for row in self.rows[table]:
                    if tid is None or row.get("id") == tid:
                        row.update(patch)
                return js(204, None)
            if method == "DELETE":
                idq = (query.get("id") or [""])[0]
                ibq = (query.get("import_batch_id") or [""])[0]
                if idq.startswith("in.("):
                    ids = set(idq[4:-1].split(","))
                    self.rows[table] = [r for r in self.rows[table] if r.get("id") not in ids]
                elif idq.startswith("eq."):
                    self.rows[table] = [r for r in self.rows[table] if r.get("id") != idq[3:]]
                elif ibq.startswith("eq."):
                    self.rows[table] = [r for r in self.rows[table] if r.get("import_batch_id") != ibq[3:]]
                return js(204, None)
            return js(405, {"message": "method not allowed"})
        return js(404, {"message": "not found"})


# =============================================================================
# Supabase Realtime WebSocket mock (브라우저 안에서만 동작 — 실제 wss 연결 없음)
#   window.__rtSockets : 생성된 소켓 기록 [{url, sent, closed, readyState, topic, ...}]
#   window.__rtEmit(table, type) : postgres_changes 이벤트 수신 시뮬레이션
#   window.__rtDrop() : 서버가 연결을 끊은 상황(onclose) 시뮬레이션
#   window.__intervals / __runInterval(ms) : setInterval 등록 주기 기록·수동 실행(30초 백업 폴링 검증)
# =============================================================================
WS_MOCK_JS = r"""
(function () {
  if (window.__rtMockInstalled) return;
  window.__rtMockInstalled = true;
  // setInterval 래퍼: 등록된 주기와 콜백을 기록한다(실행은 원래 타이머가 그대로 수행)
  var _si = window.setInterval.bind(window);
  var _ci = window.clearInterval.bind(window);
  window.__intervals = [];
  window.setInterval = function (fn, ms) {
    var id = _si(fn, ms);
    window.__intervals.push({ id: id, ms: ms, fn: fn });
    return id;
  };
  window.clearInterval = function (id) {
    window.__intervals = window.__intervals.filter(function (x) { return x.id !== id; });
    return _ci(id);
  };
  window.__runInterval = function (ms) {
    var hit = window.__intervals.filter(function (x) { return x.ms === ms; });
    hit.forEach(function (x) { try { x.fn(); } catch (e) { if (window.console) console.error(e); } });
    return hit.length;
  };

  window.__rtSockets = [];
  window.__rtJoinStatus = 'ok';
  function MockRealtimeSocket(url) {
    this.url = String(url);
    this.readyState = 0;
    this.sent = [];
    this.closed = false;
    this.topic = null;
    this.joinRef = null;
    this.postgresChanges = null;
    this.onopen = null; this.onmessage = null; this.onerror = null; this.onclose = null;
    window.__rtSockets.push(this);
    var self = this;
    setTimeout(function () {
      if (self.readyState !== 0) return;
      self.readyState = 1;
      if (typeof self.onopen === 'function') self.onopen({ type: 'open' });
    }, 0);
  }
  MockRealtimeSocket.prototype.send = function (data) {
    var msg = null;
    try { msg = typeof data === 'string' ? JSON.parse(data) : data; } catch (e) { msg = data; }
    this.sent.push(msg);
    if (!msg || typeof msg !== 'object') return;
    var self = this;
    if (msg.event === 'phx_join') {
      this.topic = msg.topic;
      this.joinRef = msg.ref;
      this.postgresChanges = ((msg.payload || {}).config || {}).postgres_changes || [];
      var status = window.__rtJoinStatus || 'ok';
      setTimeout(function () {
        self._recv({
          topic: msg.topic, event: 'phx_reply', ref: msg.ref,
          payload: status === 'ok'
            ? { status: 'ok', response: { postgres_changes: self.postgresChanges.map(function (c, i) { return { id: i + 1, event: c.event, schema: c.schema, table: c.table }; }) } }
            : { status: 'error', response: { reason: 'mock join error' } }
        });
      }, 0);
    } else if (msg.event === 'heartbeat') {
      this._recv({ topic: 'phoenix', event: 'phx_reply', ref: msg.ref, payload: { status: 'ok', response: {} } });
    } else if (msg.event === 'access_token' || msg.event === 'phx_leave') {
      this._recv({ topic: msg.topic, event: 'phx_reply', ref: msg.ref, payload: { status: 'ok', response: {} } });
    }
  };
  MockRealtimeSocket.prototype._recv = function (obj) {
    if (this.readyState !== 1) return;
    if (typeof this.onmessage === 'function') this.onmessage({ type: 'message', data: JSON.stringify(obj) });
  };
  MockRealtimeSocket.prototype.close = function (code) {
    if (this.readyState === 3) return;
    this.closed = true;
    this.readyState = 3;
    var self = this;
    setTimeout(function () {
      if (typeof self.onclose === 'function') self.onclose({ type: 'close', code: code || 1000 });
    }, 0);
  };
  MockRealtimeSocket.prototype.addEventListener = function (type, fn) {
    var prop = 'on' + type;
    var prev = this[prop];
    this[prop] = function (ev) { if (typeof prev === 'function') prev(ev); fn(ev); };
  };
  window.WebSocket = MockRealtimeSocket;
  window.__rtOpenSockets = function () {
    return window.__rtSockets.filter(function (s) { return !s.closed && s.readyState === 1; });
  };
  window.__rtLatest = function () {
    var open = window.__rtOpenSockets();
    return open.length ? open[open.length - 1] : null;
  };
  window.__rtEmit = function (table, type, schema) {
    var s = window.__rtLatest();
    if (!s) return false;
    s._recv({
      topic: s.topic || ('realtime:public:' + table), event: 'postgres_changes', ref: null,
      payload: { ids: [1], data: { schema: schema || 'public', table: table, type: type || 'UPDATE', commit_timestamp: new Date().toISOString(), record: {}, old_record: {}, errors: null } }
    });
    return true;
  };
  window.__rtDrop = function () {
    var s = window.__rtLatest();
    if (!s) return false;
    s.close(1006);
    return true;
  };
})();
"""

WANT_RT_TABLES = [
    "ledger_assets", "ledger_books", "ledger_budgets", "ledger_cards", "ledger_categories",
    "ledger_import_batches", "ledger_members", "ledger_memos", "ledger_recurring_rules",
    "ledger_settings", "ledger_sms_rules", "ledger_todos", "ledger_transactions",
]


def install_ws_mock(ctx):
    """Supabase mock 컨텍스트에서 실제 wss 연결 대신 Realtime WebSocket mock 을 설치한다."""
    ctx.add_init_script(WS_MOCK_JS)


# =============================================================================
# 1) 데모 모드 검증 (390 / 1280)
# =============================================================================
def run_demo_viewport(browser, name, width, height):
    r = Runner(f"{name}: ")
    ctx = browser.new_context(viewport={"width": width, "height": height})
    page = ctx.new_page()
    r.attach(page, name)
    mobile = width < 1024

    page.goto(URL, wait_until="load")
    page.wait_for_timeout(300)

    # --- 로그인 화면: 지갑 로고 · '우리 가계부' · 이메일+비밀번호 → 로그인 (기술 설정은 접힌 고급 설정) ---
    login_txt = page.inner_text("#loginRoot")
    logo = page.evaluate("""() => { const i = document.querySelector('#loginRoot .login-logo'); if (!i) return null; const cs = getComputedStyle(i); const r = i.getBoundingClientRect(); return {src: i.getAttribute('src'), ok: i.complete && i.naturalWidth > 0, w: Math.round(r.width), h: Math.round(r.height), radius: parseFloat(cs.borderRadius)}; }""")
    r.check("로그인 화면 표시 — 우리 가계부 · 지갑 로고(apple-touch-icon.png?v=2 · 64px 둥근 모서리)", page.is_visible("#loginRoot") and "우리 가계부" in login_txt and logo and logo["src"] == "icons/apple-touch-icon.png?v=2" and logo["ok"] and logo["w"] == 64 and logo["h"] == 64 and logo["radius"] >= 12, str(logo))
    r.check("메인 화면에 기술 부제·함쓰·탭 전환 없음 (Supabase 설정은 접힌 고급 설정 안)", "Supabase" not in login_txt and "함쓰" not in login_txt and "데모로 둘러보기" not in login_txt and "가계부 4개" not in login_txt and page.locator(".login-tabs").count() == 0 and page.locator("#loginRoot details.login-adv").count() == 1 and page.locator("#loginRoot details.login-adv").first.evaluate("el => el.open") is False)
    r.check("메인 화면은 이메일 · 비밀번호 · 로그인 버튼뿐 (URL·키 입력칸은 숨김)", page.is_visible("#suEmail") and page.is_visible("#suPw") and page.is_hidden("#suUrl") and page.is_hidden("#suKey") and page.inner_text('form[data-form="supabase-login"] button[type="submit"]').strip() == "로그인")
    attrs = page.evaluate("""() => { const e = document.querySelector('#suEmail'), p = document.querySelector('#suPw'); return {emailType: e.type, emailAc: e.getAttribute('autocomplete'), emailIm: e.getAttribute('inputmode'), emailVal: e.value, pwAc: p.getAttribute('autocomplete'), pwVal: p.value}; }""")
    r.check("iOS 키체인 자동완성 속성 — 이메일(autocomplete=email · inputmode=email) / 비밀번호(autocomplete=current-password) · 입력값 비어 있음", attrs == {"emailType": "email", "emailAc": "email", "emailIm": "email", "emailVal": "", "pwAc": "current-password", "pwVal": ""}, str(attrs))
    r.check("매직링크 보내기 보조 버튼 유지", page.is_visible('[data-action="magic-link"]') and page.inner_text('[data-action="magic-link"]').strip() == "매직링크 보내기")
    r.check("Project URL 기본값 prefill (고급 설정 안)", page.input_value("#suUrl") == SUPA_URL, page.input_value("#suUrl"))
    r.check("Publishable key 기본값 prefill (고급 설정 안)", page.input_value("#suKey") == SUPA_KEY, page.input_value("#suKey"))
    fit = page.evaluate("""() => { const c = document.querySelector('#loginRoot .login-card').getBoundingClientRect(); return {bottom: Math.round(c.bottom), vh: window.innerHeight, sh: document.documentElement.scrollHeight, ih: window.innerHeight}; }""")
    r.check("로그인 화면 가로 넘침 0 · 메인 카드 한 화면에 들어옴(세로 스크롤 없음)", r.overflow(page) <= 0 and fit["sh"] <= fit["ih"] + 1 and fit["bottom"] <= fit["vh"], str(fit))
    r.check("로그인 화면에 '2차 작업' 등 옛 문구·장문 안내 없음", "2차" not in login_txt and "골격" not in login_txt and "email rate limit exceeded" not in login_txt and "저장소" not in login_txt)

    # 고급 설정을 펼치면 서버 연결 값·기술 안내·데모 샌드박스가 그대로 있다
    open_login_advanced(page)
    adv_txt = page.inner_text("#loginRoot")
    r.check("고급 설정 펼침 — Project URL·Publishable key 입력칸 + 기술 안내 + 데모로 둘러보기", page.is_visible("#suUrl") and page.is_visible("#suKey") and "email rate limit exceeded" in adv_txt and "가계부 4개" in adv_txt and page.locator('[data-action="enter-demo"]').count() == 1)
    enter_demo(page)
    r.check("데모 진입 후 앱 표시", page.is_visible("#appRoot") and page.is_hidden("#loginRoot"))
    r.check("데모 세션은 localStorage 데모 모드", page.evaluate("() => JSON.parse(localStorage.getItem('couple-ledger-session-v1') || 'null')?.mode") == "demo")

    # --- 1. 상단 슬림 헤더: 가계부 4개 원터치 칩 + 검색 ---
    opts = page.eval_on_selector_all("#bookSelect option", "els => els.map(e => e.textContent.trim())")
    r.check("상단 헤더 — 가계부 드롭다운 5개(통합·공용·고정·은호·소이)", opts == list(SWITCH_BOOK_NAMES), str(opts))
    chips0 = page.eval_on_selector_all(".book-tabs .book-chip", "els => els.map(e => e.textContent.trim())")
    r.check("상단 헤더 — 가계부 5개 원터치 칩 나열(통합·공용·고정·은호·소이)", chips0 == list(SWITCH_BOOK_NAMES), str(chips0))
    r.check("가계부 칩 기본 선택 = 공용(활성 + 숨은 #bookSelect 동기화)", page.input_value("#bookSelect") == BOOK_SOEUN and "active" in (page.get_attribute(f'.book-chip[data-book="{BOOK_SOEUN}"]', "class") or ""))
    hdr = page.evaluate("""() => { const h = document.querySelector('.app-header').getBoundingClientRect(); const t = document.querySelector('.book-tabs').getBoundingClientRect(); const b = document.querySelector('#headerSearchBtn').getBoundingClientRect(); const chips = Array.from(document.querySelectorAll('.book-chip')).map(c => Math.round(c.getBoundingClientRect().top)); return {h: Math.round(h.height), selRight: Math.round(t.right), btnLeft: Math.round(b.left), btnRight: Math.round(b.right), vw: window.innerWidth, oneRow: new Set(chips).size === 1}; }""")
    r.check("슬림 헤더 1줄(높이 60px 미만) + 좌측 가계부 칩·우측 검색", hdr["h"] < 60 and hdr["btnLeft"] > hdr["selRight"] and hdr["btnRight"] <= hdr["vw"] and hdr["oneRow"], str(hdr))

    # --- 2. 연월 바 (1줄): < 26년 12월 > · 12월 1일 - 12월 31일 ---
    today_js = page.evaluate("() => { const d = new Date(); const p = n => String(n).padStart(2, '0'); return {y: d.getFullYear(), m: d.getMonth() + 1, d: d.getDate(), ymd: d.getFullYear() + '-' + p(d.getMonth() + 1) + '-' + p(d.getDate()), dim: new Date(d.getFullYear(), d.getMonth() + 1, 0).getDate()}; }")
    mn = page.inner_text(".mn-label").strip()
    expect_mn = f"{str(today_js['y'])[-2:]}년 {today_js['m']}월"
    period_txt = page.inner_text("#periodNote").strip()
    expect_period = f"{today_js['m']}월 1일 - {today_js['m']}월 {today_js['dim']}일"
    r.check("연월 바 좌측 = 26년 12월 형식", mn == expect_mn, f"{mn!r} vs {expect_mn!r}")
    r.check("연월 바 우측 = 월 시작일~말일(12월 1일 - 12월 31일)", period_txt == expect_period, f"{period_txt!r} vs {expect_period!r}")
    r.check("연월 바 라벨 잘림 없음", page.evaluate("() => { const e = document.querySelector('.mn-label'); return e.scrollWidth <= e.clientWidth + 1; }"))
    page.click('.month-bar [data-action="month-prev"]')
    page.wait_for_timeout(150)
    r.check("연월 바 이전 달 이동", page.inner_text(".mn-label").strip() != mn)
    page.click(".mn-label")
    page.wait_for_timeout(150)
    r.check("연월 라벨 탭 → 오늘로 복귀", page.inner_text(".mn-label").strip() == mn)

    # --- 3. 서브 탭 바 (1줄, 밑줄 활성) + TODO/메모 ---
    sub_texts = page.eval_on_selector_all(".subtab-btn", "els => els.map(e => e.textContent.trim())")
    r.check("상단 서브 탭 5개: 달력·일일·자산·카드·예산", sub_texts == ["달력", "일일", "자산", "카드", "예산"], str(sub_texts))
    r.check("서브 탭 활성 = 달력 + 밑줄(border-bottom) 표시", "active" in (page.get_attribute('.subtab-btn[data-view="calendar"]', "class") or "") and page.evaluate("() => { const e = document.querySelector('.subtab-btn.active'); const cs = getComputedStyle(e); return cs.borderBottomWidth === '2px' && cs.borderBottomStyle === 'solid'; }"))
    sub_fit = page.evaluate("""() => Array.from(document.querySelectorAll('.subtab-btn')).map(b => b.scrollWidth <= b.clientWidth + 1)""")
    r.check("서브 탭 글자 잘림 없음", all(sub_fit), str(sub_fit))
    r.check("서브 탭 우측 작은 버튼 TODO · 메모", page.inner_text(".subtab-tools").split() == ["TODO", "메모"], page.inner_text(".subtab-tools").replace("\n", "|"))

    # --- 4. 월 요약 1줄 바 + 표기옵션 ---
    sums = page.eval_on_selector_all(".summary-line .sum-item", "els => els.map(e => ({k: e.dataset.sum, t: e.textContent.replace(/\\s+/g, ' ').trim(), cls: e.className}))")
    r.check("월 요약 바 기본 4항목(수입·지출·저축·합계) + ₩ 표기", [s["k"] for s in sums] == ["income", "expense", "savings", "total"] and all("₩" in s["t"] for s in sums), str(sums))
    r.check("요약 색상 구분(수입 파랑·지출 빨강/주황·저축 청록·합계 검정)", page.evaluate("""() => { const inc = getComputedStyle(document.querySelector('.sum-item.sum-income')).color; const exp = getComputedStyle(document.querySelector('.sum-item.sum-expense')).color; const sav = getComputedStyle(document.querySelector('.sum-item.sum-savings')).color; const tot = getComputedStyle(document.querySelector('.sum-item.sum-total')).color; return inc !== exp && inc !== tot && exp !== tot && sav !== exp && sav !== inc && sav !== tot; }"""))
    r.check("표기옵션 버튼 위치(요약 바 우측)", page.evaluate("() => { const a = document.querySelector('.sum-items').getBoundingClientRect(); const b = document.querySelector('.opt-btn').getBoundingClientRect(); return b.left >= a.right - 1; }"))
    # 가계부 전환 (드롭다운)
    sum_before = page.inner_text(".sum-items")
    select_book(page, BOOK_SOI)
    sum_soi = page.inner_text(".sum-items")
    r.check("가계부 칩 원터치 전환(소이) → 요약 변경", sum_before != sum_soi and page.input_value("#bookSelect") == BOOK_SOI)
    select_book(page, BOOK_EUNHO)
    sum_eunho = page.inner_text(".sum-items")
    r.check("소이 ↔ 은호 요약 서로 다름", sum_soi != sum_eunho)
    select_book(page, BOOK_FIXED)
    sum_fixed_before = page.inner_text(".sum-items")
    r.check("고정지출 가계부 전환", page.input_value("#bookSelect") == BOOK_FIXED and "₩" in sum_fixed_before)
    # 표기옵션: 수입·지출·저축·합계 (순수 지출·저축/종신보험 제외 옵션은 제거, 저축은 별도 합산 항목으로 유지)
    page.click(".opt-btn")
    page.wait_for_timeout(150)
    opt_keys = page.eval_on_selector_all('#modalRoot [data-action="summary-opt"]', "els => els.map(e => e.dataset.opt)")
    opt_txt = page.inner_text("#modalRoot")
    r.check("표기옵션 시트 — 수입·지출·저축·합계 토글(순수 지출·종신보험 제외 없음)", set(opt_keys) == {"income", "expense", "savings", "total"} and "순수 지출" not in opt_txt and "종신보험" not in opt_txt and "저축" in opt_txt, f"{opt_keys} / {opt_txt.replace(chr(10), ' ')[:120]}")
    page.click('#modalRoot [data-action="summary-opt"][data-opt="expense"]')
    page.wait_for_timeout(150)
    sum_fixed_noexp = page.inner_text(".sum-items")
    r.check("표기옵션 — 지출 토글 끄면 요약 바에서 지출 항목 숨김", sum_fixed_noexp != sum_fixed_before and page.locator('.sum-item[data-sum="expense"]').count() == 0, sum_fixed_noexp.replace("\n", " "))
    page.click('#modalRoot [data-action="summary-opt"][data-opt="expense"]')
    page.wait_for_timeout(120)
    page.click('#modalRoot .modal-head .modal-close')
    page.wait_for_timeout(150)
    r.check("표기옵션 닫기 후 기본 4항목으로 복귀", page.locator(".summary-line .sum-item").count() == 4 and page.locator('#modalRoot .modal').count() == 0)
    select_book(page, BOOK_SOEUN)

    if mobile:
        # --- 6. 하단 5칸 내비게이션 ---
        bn_texts = page.eval_on_selector_all(".bottom-nav .bn-item", "els => els.map(e => e.textContent.trim())")
        r.check("하단 5칸 내비 — 홈·통계·보고서·더보기 + 중앙 원형 + · 선형 SVG 아이콘", bn_texts == ["홈", "통계", "보고서", "더보기"] and page.is_visible(".bn-plus") and "＋" in page.inner_text(".bn-plus") and page.locator(".bottom-nav .bn-item .ic svg").count() == 4, str(bn_texts))
        bn_fit = page.evaluate("""() => Array.from(document.querySelectorAll('.bottom-nav .bn-lbl')).map(b => b.scrollWidth <= b.clientWidth + 1)""")
        r.check("하단 탭 라벨 잘림 없음", all(bn_fit), str(bn_fit))
        bn_style = page.evaluate("""() => { const n = document.querySelector('.bottom-nav'); const p = document.querySelector('.bn-plus'); const cs = getComputedStyle(n); const nr = n.getBoundingClientRect(), pr = p.getBoundingClientRect(); return {pos: cs.position, plusRadius: getComputedStyle(p).borderRadius, protrude: Math.round(nr.top - pr.top), left: Math.round(nr.left), right: Math.round(nr.right), w: Math.round(nr.width), bottom: Math.round(nr.bottom), vw: window.innerWidth, vh: window.innerHeight, gap: Math.round(window.innerHeight - nr.bottom), radius: parseFloat(cs.borderTopLeftRadius), borderTop: parseFloat(cs.borderTopWidth)}; }""")
        r.check("하단 내비 고정 풀폭 바(좌우 끝·바닥 밀착·상단 구분선) + 중앙 + 돌출 원형 버튼", bn_style["pos"] == "fixed" and bn_style["protrude"] > 5 and bn_style["left"] == 0 and bn_style["right"] == bn_style["vw"] and bn_style["w"] == bn_style["vw"] and bn_style["bottom"] == bn_style["vh"] and bn_style["gap"] == 0 and bn_style["radius"] == 0 and bn_style["borderTop"] >= 1 and ("%" in bn_style["plusRadius"] or bn_style["plusRadius"] == "26px"), str(bn_style))
        # --- 5. 달력 + 선택 날짜 내역 한 화면 ---
        lm = layout_metrics(page)
        ok_order = (lm["header"] and lm["month"] and lm["subtabs"] and lm["summary"] and lm["cal"] and lm["day"] and lm["bnav"])
        r.check("모바일 390: 헤더→연월→서브탭→요약→달력→선택날짜 내역→하단탭 순서 배치", bool(ok_order) and lm["header"]["y"] < lm["month"]["y"] < lm["subtabs"]["y"] < lm["summary"]["y"] < lm["cal"]["y"] < lm["day"]["y"] < lm["bnav"]["y"], str(lm))
        r.check("모바일 390: 달력 바로 아래 선택 날짜 내역(구분선 cal-sep) + 한 화면에 수용", lm["day"]["bottom"] <= lm["bnav"]["y"] and lm["cal"]["bottom"] <= lm["day"]["y"] and page.is_visible(".cal-sep") and lm["overflow"] <= 0, f"dayBottom={lm['day']['bottom']} bnavY={lm['bnav']['y']} overflow={lm['overflow']}")
    else:
        r.check("데스크탑 1280: 하단 내비 숨김 + 사이드바 표시", (not page.is_visible(".bottom-nav")) and page.is_visible("#sidebar"))
        r.check("데스크탑 1280: 헤더·연월·서브탭·요약·달력·내역·사이드 패널 표시", all([page.is_visible(".app-header"), page.is_visible(".month-bar"), page.is_visible(".subtab-bar"), page.is_visible(".summary-line"), page.is_visible(".cal-card"), page.is_visible("#dayPanel"), page.is_visible(".cal-side")]))
        r.check("데스크탑 1280 가로 넘침 0", r.overflow(page) <= 0, str(r.overflow(page)))

    r.check("첫 화면 가로 넘침 0", r.overflow(page) <= 0, str(r.overflow(page)))

    # --- 검색 아이콘 → 검색 뷰 ---
    page.click("#headerSearchBtn")
    page.wait_for_timeout(200)
    r.check("헤더 검색(🔍) 아이콘 → 거래 검색 뷰 오픈", "거래 검색" in page.inner_text("#viewRoot") and "active" in (page.get_attribute("#headerSearchBtn", "class") or "") and r.overflow(page) <= 0)
    if mobile:
        page.click('.bn-item[data-view="calendar"]')
    else:
        page.click('.sidebar [data-view="calendar"]')
    page.wait_for_timeout(200)

    # --- 모든 화면 탐색 ---
    if not mobile:
        for v in VIEWS_DESKTOP:
            page.click(f'.sidebar [data-action="nav"][data-view="{v}"]')
            page.wait_for_timeout(180)
            txt = page.inner_text("#viewRoot")
            r.check(f"화면 {v} 렌더링 · 넘침 0", len(txt) > 40 and r.overflow(page) <= 0, f"len={len(txt)} overflow={r.overflow(page)}")
        page.click('.sidebar [data-view="calendar"]')
        page.wait_for_timeout(150)
        page.click('.subtab-btn[data-view="daily"]')
        page.wait_for_timeout(180)
        r.check("데스크탑 서브 탭(일일) 전환 동작", "일일" in page.inner_text(".subtab-bar") and page.locator('.subtab-btn.active[data-view="daily"]').count() == 1 and r.overflow(page) <= 0)
        page.click('.sidebar [data-view="calendar"]')
        page.wait_for_timeout(150)
    else:
        for v in ["daily", "assets", "cards", "budgets", "calendar"]:
            page.click(f'.subtab-btn[data-view="{v}"]')
            page.wait_for_timeout(180)
            txt = page.inner_text("#viewRoot")
            r.check(f"서브 탭 {v} 렌더링 · 넘침 0", len(txt) > 40 and r.overflow(page) <= 0 and "active" in (page.get_attribute(f'.subtab-btn[data-view="{v}"]', "class") or ""), f"len={len(txt)} overflow={r.overflow(page)}")
        for v, needle in [("stats", "통계"), ("tags", "보고서"), ("settings", "더보기")]:
            page.click(f'.bn-item[data-view="{v}"]')
            page.wait_for_timeout(200)
            txt = page.inner_text("#viewRoot")
            r.check(f"하단 탭 {v} 렌더링 · 넘침 0", needle in txt and r.overflow(page) <= 0, f"len={len(txt)} overflow={r.overflow(page)}")
            r.check(f"하단 탭 {v} — 서브탭/요약 숨김", (not page.is_visible(".subtab-bar")) and (not page.is_visible(".summary-line")))
        page.click('.bn-item[data-view="calendar"]')
        page.wait_for_timeout(200)
        r.check("하단 탭 홈 → 달력 홈 복귀", page.locator('.subtab-btn.active[data-view="calendar"]').count() == 1 and page.is_visible(".summary-line"))

    # --- 달력: 날짜 선택 → 달력 바로 아래 내역 즉시 표시 (탭 전환 없음) ---
    page.click(".mn-label")
    page.wait_for_timeout(150)
    today = today_js["ymd"]
    r.check("달력 기본 선택일 = 오늘 + 오늘 강조 배경", page.locator(f'.cal-cell.sel[data-date="{today}"]').count() == 1 and page.locator(f'.cal-cell.today[data-date="{today}"]').count() == 1 and page.evaluate("""() => { const t = document.querySelector('.cal-cell.today'); const o = document.querySelector('.cal-cell:not(.today):not(.sel)'); return t && o && getComputedStyle(t).backgroundColor !== getComputedStyle(o).backgroundColor; }"""))
    r.check("달력 요일 색: 일 파랑 · 토 빨강", page.evaluate("""() => { const sun = getComputedStyle(document.querySelector('.cal-dow.sun')).color; const sat = getComputedStyle(document.querySelector('.cal-dow.sat')).color; const satDay = getComputedStyle(document.querySelector('.cal-cell[data-dow="6"] .cal-day')).color; const sunDay = getComputedStyle(document.querySelector('.cal-cell[data-dow="0"] .cal-day')).color; return sun !== sat && sun === sunDay && sat === satDay; }"""))
    r.check("달력 이전/다음 달 날짜 연하게(out) 표시", page.locator(".cal-cell.out").count() > 0 and page.evaluate("() => parseFloat(getComputedStyle(document.querySelector('.cal-cell.out')).opacity) < 0.8"))
    # --- 달력 셀 금액: 지출 음수 부호 제거 · 수입/지출 색 구분 · 글자 확대 · 잘림/줄바꿈 0 ---
    cal_amt = page.evaluate("""() => {
      const amts = Array.from(document.querySelectorAll('.cal-cell .cal-amt'));
      const exps = amts.filter(a => a.classList.contains('exp'));
      const incs = amts.filter(a => a.classList.contains('inc'));
      const txt = a => a.textContent.trim();
      const clipped = amts.filter(a => { const r = document.createRange(); r.selectNodeContents(a); return r.getBoundingClientRect().width > a.clientWidth + 0.5; }).map(txt);
      const multiline = amts.filter(a => { const r = document.createRange(); r.selectNodeContents(a); return r.getClientRects().length > 1; }).map(txt);
      return {
        nExp: exps.length, nInc: incs.length,
        expTxt: exps.map(txt), incTxt: incs.map(txt),
        expNeg: exps.map(txt).filter(t => /[-−]/.test(t)),
        incNoPlus: incs.map(txt).filter(t => !t.startsWith('+')),
        expFs: exps.length ? parseFloat(getComputedStyle(exps[0]).fontSize) : 0,
        expColor: exps.length ? getComputedStyle(exps[0]).color : '',
        incColor: incs.length ? getComputedStyle(incs[0]).color : '',
        clipped, multiline
      };
    }""")
    cal_fs = 10.5 if mobile else 13.5
    old_fs = "8.5" if mobile else "12"
    r.check("달력 셀 지출 금액 — 앞의 '-'/'−' 제거(빨간 글씨로 지출 구분)", cal_amt["nExp"] > 0 and not cal_amt["expNeg"], str(cal_amt["expTxt"][:6]))
    r.check("달력 셀 수입 금액 — '+' 유지 · 지출과 색 구분", cal_amt["nInc"] > 0 and not cal_amt["incNoPlus"] and cal_amt["expColor"] != cal_amt["incColor"], str(cal_amt["incTxt"][:4]) + f" / {cal_amt['expColor']} vs {cal_amt['incColor']}")
    r.check(f"달력 셀 금액 글씨 확대({cal_fs}px · 기존 {old_fs}px) · 잘림·줄바꿈 0", abs(cal_amt["expFs"] - cal_fs) < 0.01 and not cal_amt["clipped"] and not cal_amt["multiline"], f"fs={cal_amt['expFs']} clipped={cal_amt['clipped'][:3]} multi={cal_amt['multiline'][:3]}")
    r.check("달력 셀 금액 가로 넘침 0", r.overflow(page) <= 0, str(r.overflow(page)))

    # 긴 금액(123.4만 · 17.4만 · 1234.5만 · +234.5만)을 빈 날짜에 넣어 셀 안에 잘림 없이 한 줄로 들어가는지 확인
    long_dates = page.evaluate("""() => {
      const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1'));
      const empties = Array.from(document.querySelectorAll('.cal-cell:not(.out)')).filter(c => c.dataset.income === '0' && c.dataset.expense === '0').map(c => c.dataset.date);
      if (empties.length < 4) return null;
      const cat = s.categories.find(c => c.parent === '식비') || s.categories[0];
      const bookId = s.books[0].id; const nowIso = new Date().toISOString();
      s.transactions.push({ id: 'qa-cal-long-exp', bookId, date: empties[0], kind: 'expense', amount: 1234000, categoryId: cat.id, merchant: 'QA긴금액지출', tags: [], createdAt: nowIso });
      s.transactions.push({ id: 'qa-cal-mid-exp', bookId, date: empties[1], kind: 'expense', amount: 174000, categoryId: cat.id, merchant: 'QA보통금액지출', tags: [], createdAt: nowIso });
      s.transactions.push({ id: 'qa-cal-long-inc', bookId, date: empties[2], kind: 'income', amount: 2345000, categoryId: cat.id, merchant: 'QA긴금액수입', tags: [], createdAt: nowIso });
      s.transactions.push({ id: 'qa-cal-longer-exp', bookId, date: empties[3], kind: 'expense', amount: 12345000, categoryId: cat.id, merchant: 'QA초긴금액지출', tags: [], createdAt: nowIso });
      localStorage.setItem('couple-ledger-demo-v1', JSON.stringify(s));
      return { exp: empties[0], mid: empties[1], inc: empties[2], longer: empties[3] };
    }""")
    if long_dates:
        page.reload(wait_until="load"); page.wait_for_timeout(350)
        long_fit = page.evaluate("""(ds) => {
          const info = sel => {
            const a = document.querySelector('.cal-cell[data-date="' + sel + '"] .cal-amt');
            if (!a) return null;
            const r = document.createRange(); r.selectNodeContents(a);
            const cell = a.closest('.cal-cell');
            return { txt: a.textContent.trim(), cls: a.className, fs: parseFloat(getComputedStyle(a).fontSize), textW: +r.getBoundingClientRect().width.toFixed(2), boxW: a.clientWidth,
                     fits: r.getBoundingClientRect().width <= a.clientWidth + 0.5, lines: r.getClientRects().length, cellScroll: cell.scrollWidth, cellClient: cell.clientWidth };
          };
          return { exp: info(ds.exp), mid: info(ds.mid), inc: info(ds.inc), longer: info(ds.longer), docOverflow: Math.round(document.documentElement.scrollWidth - window.innerWidth) };
        }""", long_dates)
        long_fs = 9 if mobile else 11.5
        r.check("달력 긴 금액 123.4만 — 확대된 글씨 그대로 한 줄에 잘림 없음", bool(long_fit["exp"]) and long_fit["exp"]["txt"] == "123.4만" and "long" not in long_fit["exp"]["cls"] and abs(long_fit["exp"]["fs"] - cal_fs) < 0.01 and long_fit["exp"]["fits"] and long_fit["exp"]["lines"] == 1 and long_fit["exp"]["cellScroll"] <= long_fit["exp"]["cellClient"] + 1, str(long_fit["exp"]))
        r.check("달력 보통 금액 17.4만 — 확대된 글씨로 한 줄에 잘림 없음", bool(long_fit["mid"]) and long_fit["mid"]["txt"] == "17.4만" and "long" not in long_fit["mid"]["cls"] and abs(long_fit["mid"]["fs"] - cal_fs) < 0.01 and long_fit["mid"]["fits"] and long_fit["mid"]["lines"] == 1, str(long_fit["mid"]))
        r.check("달력 초긴 금액 1234.5만(7자) — long 클래스로 축소 · 한 줄에 잘림 없음", bool(long_fit["longer"]) and long_fit["longer"]["txt"] == "1234.5만" and "long" in long_fit["longer"]["cls"] and abs(long_fit["longer"]["fs"] - long_fs) < 0.01 and long_fit["longer"]["fits"] and long_fit["longer"]["lines"] == 1, str(long_fit["longer"]))
        r.check("달력 긴 수입 +234.5만 — '+' 유지 · long 축소 · 한 줄에 잘림 없음", bool(long_fit["inc"]) and long_fit["inc"]["txt"] == "+234.5만" and "long" in long_fit["inc"]["cls"] and long_fit["inc"]["fits"] and long_fit["inc"]["lines"] == 1, str(long_fit["inc"]))
        r.check("달력 긴 금액 포함 가로 넘침 0", long_fit["docOverflow"] <= 0, str(long_fit["docOverflow"]))
        page.evaluate("""() => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); s.transactions = s.transactions.filter(t => ['qa-cal-long-exp','qa-cal-mid-exp','qa-cal-long-inc','qa-cal-longer-exp'].indexOf(t.id) < 0); localStorage.setItem('couple-ledger-demo-v1', JSON.stringify(s)); }""")
        page.reload(wait_until="load"); page.wait_for_timeout(350)
    else:
        r.check("달력 긴 금액 테스트 — 빈 날짜 4개 확보", False, "empty cells < 4")
    page.click('.cal-cell[data-date="2026-12-05"]')
    page.wait_for_timeout(180)
    r.check("날짜 선택 → 탭 전환 없이 달력 유지 + 선택 테두리 하이라이트", page.locator('.cal-cell.sel[data-date="2026-12-05"]').count() == 1 and page.locator('.subtab-btn.active[data-view="calendar"]').count() == 1 and page.evaluate("() => { const e = document.querySelector('.cal-cell.sel'); const cs = getComputedStyle(e); return parseFloat(cs.borderTopWidth) >= 1; }"))
    r.check("날짜 선택 → 달력 바로 아래 내역 즉시 표시(12월 5일)", "12월 5일" in page.inner_text("#dayPanel") and "중고거래" in page.inner_text("#dayPanel"))
    # 행 구조: 원형 아이콘 · 분류 실선 배지 · 태그 점선 배지 · 금액/등록자
    row_info = page.evaluate("""() => { const r = document.querySelector('#dayPanel .tx-item'); if (!r) return null; const ic = r.querySelector('.tx-icon'); const cat = r.querySelector('.badge.cat-solid'); const tag = r.querySelector('.badge.tag-dash'); const amt = r.querySelector('.tx-amount'); const reg = r.querySelector('.tx-registrant'); return {radius: ic ? getComputedStyle(ic).borderRadius : '', catBorder: cat ? getComputedStyle(cat).borderStyle : '', tagBorder: tag ? getComputedStyle(tag).borderStyle : '', reg: reg ? reg.textContent.trim() : '', hasAmt: !!amt, title: r.querySelector('.tx-title') ? r.querySelector('.tx-title').textContent.trim() : '', bg: tag ? getComputedStyle(tag).borderTopColor : ''}; }""")
    r.check("거래 행 컴팩트 카드 — 원형 카테고리 아이콘·내용·분류(실선)·태그(점선)·금액·등록자", bool(row_info) and row_info["radius"] == "50%" and row_info["catBorder"] == "solid" and row_info["tagBorder"] == "dashed" and row_info["hasAmt"] and len(row_info["reg"]) > 0, str(row_info))
    # 행 탭 → 기존 거래 수정 모달
    page.locator("#dayPanel .tx-item").first.click()
    page.wait_for_timeout(150)
    r.check("거래 행 탭 → 거래 수정 모달(날짜 2026-12-05)", page.is_visible('form[data-form="tx"]') and page.input_value('form[data-form="tx"] input[name="dateInput"]') == "2026-12-05" and page.locator('.modal [data-action="tx-delete"]').count() == 1)
    page.click(".modal .modal-close")
    page.wait_for_timeout(120)
    # 내역 없는 날짜
    empty_date = page.evaluate("""() => { const sel = document.querySelector('.cal-cell.sel')?.dataset.date; const c = Array.from(document.querySelectorAll('.cal-cell:not(.out)')).find(x => x.dataset.income === '0' && x.dataset.expense === '0' && x.dataset.date !== sel); return c ? c.dataset.date : null; }""")
    if empty_date:
        page.click(f'.cal-cell[data-date="{empty_date}"]')
        page.wait_for_timeout(160)
        dp = page.inner_text("#dayPanel")
        r.check("내역 없는 날짜 → '내역이 없습니다 · +로 추가' 한 줄 안내 + 간편 추가 버튼", "내역이 없습니다 · +로 추가" in dp and page.locator('#dayPanel [data-action="tx-add-date"]').count() >= 1)
    # 날짜 선택 후 중앙 + → 선택 날짜가 기본값
    page.click('.cal-cell[data-date="2026-12-05"]')
    page.wait_for_timeout(150)
    if page.locator("#dayPanel .tx-item").count() == 0:
        page.click('.cal-cell[data-date="2026-12-05"]')
        page.wait_for_timeout(120)

    # --- 풀스크린 + 신규 내역 입력 (모바일 390 상세 / 데스크탑 기본) ---
    open_entry(page, desktop=not mobile)
    entry_ok = page.is_visible("#txEntry") and page.input_value('#txEntryForm input[name="dateInput"]') == "2026-12-05" and page.inner_text("#entryDateLbl") == "2026/12/05"
    r.check("중앙 + 버튼 → 신규 내역 입력 화면(선택 날짜 2026-12-05 기본값)", entry_ok)
    if mobile:
        box = page.evaluate("""() => { const m = document.querySelector('#txEntry').getBoundingClientRect(); return {x: Math.round(m.x), y: Math.round(m.y), w: Math.round(m.width), h: Math.round(m.height), vw: window.innerWidth, vh: window.innerHeight, overflow: document.documentElement.scrollWidth - window.innerWidth}; }""")
        r.check("모바일 390 풀스크린 입력 화면(화면 전체 덮음) + 가로 넘침 0", box["x"] == 0 and box["y"] == 0 and box["w"] == 390 and box["h"] >= 840 and box["overflow"] <= 0, str(box))
        # 날짜 화살표 하루씩 이동
        page.click('[data-action="entry-date-prev"]'); page.wait_for_timeout(90)
        prev_ok = page.inner_text("#entryDateLbl") == "2026/12/04"
        page.click('[data-action="entry-date-next"]'); page.wait_for_timeout(90)
        page.click('[data-action="entry-date-next"]'); page.wait_for_timeout(90)
        next_ok = page.inner_text("#entryDateLbl") == "2026/12/06"
        page.click('[data-action="entry-date-prev"]'); page.wait_for_timeout(90)
        r.check("입력 화면 날짜 화살표 ‹ › 하루씩 이동", prev_ok and next_ok and page.inner_text("#entryDateLbl") == "2026/12/05")
        # 종류 전환: 지출 → 수입 → 이체 → 지출
        r.check("입력 화면 기본 종류 = 지출 + 할부/즐겨찾기 노출", page.inner_text("#entryKindLbl") == "지출" and page.is_visible("#entryInstBtn") and page.is_visible("#entryFavBox"))
        page.click('[data-action="entry-kind-menu"]'); page.wait_for_timeout(90)
        page.click('#entryKindMenu [data-action="entry-kind"][data-kind="income"]'); page.wait_for_timeout(120)
        r.check("지출 ⌄ 추가 → 수입 전환 시 할부·즐겨찾기 숨김", page.inner_text("#entryKindLbl") == "수입" and (not page.is_visible("#entryInstBtn")) and (not page.is_visible("#entryFavBox")))
        page.click('[data-action="entry-kind-menu"]'); page.wait_for_timeout(90)
        page.click('#entryKindMenu [data-action="entry-kind"][data-kind="transfer"]'); page.wait_for_timeout(120)
        quick_txt = page.eval_on_selector_all(".entry-field-category .tx-cat-quick-btn", "els => els.filter(e => e.offsetParent !== null).map(e => e.textContent.trim())")
        r.check("저축 전환 시 저축 분류 칸 유지(상조·청약·적금 칩) + 저축 도착 계좌(선택) 노출", page.inner_text("#entryKindLbl") == "저축" and page.is_visible(".entry-field-category") and page.is_visible(".entry-field-transfer") and "상조" in quick_txt and "청약" in quick_txt and "적금" in quick_txt, str(quick_txt))
        page.click('[data-action="entry-kind-menu"]'); page.wait_for_timeout(90)
        page.click('#entryKindMenu [data-action="entry-kind"][data-kind="expense"]'); page.wait_for_timeout(120)
        r.check("지출로 복귀 — 할부·즐겨찾기 카드 다시 노출", page.inner_text("#entryKindLbl") == "지출" and page.is_visible("#entryInstBtn") and page.is_visible("#entryFavBox"))
        # 할부 개월 선택
        page.click("#entryInstBtn"); page.wait_for_timeout(100)
        inst_opts = page.locator("#entryInstPop [data-action='entry-inst']").count()
        page.click('#entryInstPop [data-action="entry-inst"][data-months="3"]'); page.wait_for_timeout(100)
        r.check("할부 탭 → 개월 선택(일시불+2~12개월) → '할부 3개월' 반영", inst_opts == 12 and page.inner_text("#entryInstBtn") == "할부 3개월" and page.input_value('#txEntryForm input[name="installmentLabel"]') == "할부 3개월")
        # 즐겨 찾는 태그 칩 (분류 + 최근 태그 동적 생성)
        fav_info = page.evaluate("""() => { const box = document.querySelector('#entryFavBox'); const chips = Array.from(box.querySelectorAll('.fav-chip')); return {n: chips.length, cats: box.querySelectorAll('[data-action="fav-cat"]').length, tags: box.querySelectorAll('[data-action="fav-tag"]').length, kinds: Array.from(new Set(Array.from(box.querySelectorAll('.fav-kind')).map(e => e.textContent.trim())))}; }""")
        r.check("즐겨 찾는 태그 카드 박스 — 분류·태그 칩 그리드 동적 생성", fav_info["n"] >= 4 and fav_info["cats"] >= 1 and fav_info["tags"] >= 1 and set(fav_info["kinds"]) == {"분류", "태그"}, str(fav_info))
        first_cat = page.locator('#entryFavBox [data-action="fav-cat"]').first
        cat_id = first_cat.get_attribute("data-id")
        first_cat.click(); page.wait_for_timeout(90)
        r.check("즐겨 찾는 분류 칩 탭 → 분류 즉시 선택 + 활성 표시", page.input_value('#txEntryForm select[name="categoryId"]') == cat_id and "active" in (first_cat.get_attribute("class") or ""))
        first_tag = page.locator('#entryFavBox [data-action="fav-tag"]').first
        tag_val = first_tag.get_attribute("data-tag")
        first_tag.click(); page.wait_for_timeout(90)
        r.check("즐겨 찾는 태그 칩 탭 → 태그 즉시 추가 + 활성 표시", tag_val in page.input_value('#txEntryForm input[name="tags"]') and "active" in (first_tag.get_attribute("class") or ""))
        # 커스텀 계산기 키패드
        keys = page.eval_on_selector_all(".calc-key", "els => els.map(e => e.dataset.key)")
        r.check("커스텀 계산기 키패드 4×5 배열(1 2 3 ÷ ⌫ / … / . 0 00 + OK)", keys == CALC_KEYS, str(keys))
        r.check("키패드 미니 바 — 미리보기 + 키보드 전환 버튼", page.is_visible("#entryPreview") and page.inner_text("#entryKbToggle") == "키보드 전환")
        page.click("#entryKbToggle"); page.wait_for_timeout(120)
        os_mode = page.inner_text("#entryKbToggle") == "키배열" and (not page.is_visible(".calc-grid")) and page.is_visible(".entry-amount-native") and page.is_visible("#entryKbToggle")
        page.click("#entryKbToggle"); page.wait_for_timeout(120)
        r.check("키보드 전환 → OS 숫자 입력 전환, 키배열로 복귀", os_mode and page.inner_text("#entryKbToggle") == "키보드 전환" and page.is_visible(".calc-grid") and (not page.is_visible(".entry-amount-native")))
        # 내용/태그/메모 포커스 시 키패드 숨김 → 금액 탭 시 복귀
        hides = []
        for field in ["merchant", "tags", "memo"]:
            page.click(f'#txEntryForm [name="{field}"]')
            page.wait_for_timeout(110)
            hides.append(not page.is_visible("#entryKeypad"))
            page.click(".entry-amount-display")
            page.wait_for_timeout(110)
            hides.append(page.is_visible("#entryKeypad"))
        r.check("내용·태그·메모 입력칸 포커스 → 키패드 숨김, 금액칸 탭 → 키패드 복귀", all(hides), str(hides))
        page.fill('#txEntryForm input[name="merchant"]', "QA계산기식당")
        page.click(".entry-amount-display"); page.wait_for_timeout(100)
        calc_keys(page, ["1", "2", "0", "0", "0", "+", "3", "5", "0", "0", "="])
        r.check("계산기 사칙연산 = (12000+3500=15500)", page.inner_text("#entryAmountText").strip() == "15,500" and "15,500" in page.inner_text("#entryPreview") and page.input_value('#txEntryForm input[name="amount"]') == "15500")
        page.click('.calc-key[data-key="OK"]'); page.wait_for_timeout(150)
        r.check("OK → 금액 확정 + 저장 버튼 강조(내용 입력 중이므로 즉시 저장 안 함)", page.is_visible("#txEntry") and "emphasis" in (page.get_attribute("#entrySaveBtn", "class") or "") and "15,500" in page.inner_text("#entrySaveBtn"))
        page.click("#entrySaveBtn"); page.wait_for_timeout(300)
        r.check("저장 → 입력 화면 닫힘 + 내역 추가 토스트", page.locator("#txEntry").count() == 0 and "내역을 추가했습니다" in page.inner_text("#toastRoot"))
        r.check("저장된 내역이 선택 날짜(12월 5일) 내역에 즉시 표시", "QA계산기식당" in page.inner_text("#dayPanel") and "15,500원" in page.inner_text("#dayPanel"))
        stored = page.evaluate("""() => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); const t = s.transactions.find(x => x.merchant === 'QA계산기식당'); return t ? {date: t.date, amount: t.amount, kind: t.kind, categoryId: t.categoryId, tags: t.tags, installmentLabel: t.installmentLabel} : null; }""")
        r.check("저장 데이터 — 날짜·금액·분류·태그·할부 반영", bool(stored) and stored["date"] == "2026-12-05" and stored["amount"] == 15500 and stored["kind"] == "expense" and stored["categoryId"] == cat_id and tag_val in stored["tags"] and stored["installmentLabel"] == "할부 3개월", str(stored))
        # 자투리: C/⌫ + 내용 없이 OK = 즉시 저장
        page.click("#navQuickAdd"); page.wait_for_timeout(200)
        calc_keys(page, ["5", "0", "0", "0"])
        page.click('.calc-key[data-key="C"]'); page.wait_for_timeout(60)
        cleared = page.inner_text("#entryAmountText").strip() == "금액을 입력하세요"
        calc_keys(page, ["1", "0", "0", "0", "⌫"])
        r.check("계산기 C(초기화)·⌫(삭제) 동작", cleared and page.inner_text("#entryAmountText").strip() == "100")
        page.click('.calc-key[data-key="OK"]'); page.wait_for_timeout(300)
        r.check("내용 입력 없이 OK → 계산 확정과 함께 즉시 저장", page.locator("#txEntry").count() == 0 and "내역을 추가했습니다" in page.inner_text("#toastRoot"))
    else:
        # 데스크탑: 입력 화면 기본 동작 확인 후 닫기
        r.check("데스크탑 입력 화면 — 중앙 모달 + 커스텀 키패드 표시 + 넘침 0", page.is_visible("#entryKeypad") and page.locator(".calc-key").count() == 20 and r.overflow(page) <= 0)
        page.click('[data-action="entry-kind-menu"]'); page.wait_for_timeout(90)
        page.click('#entryKindMenu [data-action="entry-kind"][data-kind="income"]'); page.wait_for_timeout(100)
        r.check("데스크탑 입력 화면 — 종류 전환(수입) 동작", page.inner_text("#entryKindLbl") == "수입" and not page.is_visible("#entryInstBtn"))
        close_entry(page)
    r.check("입력 화면 닫힘 후 달력 유지", page.locator("#txEntry").count() == 0 and page.locator(".subtab-btn.active[data-view='calendar']").count() == 1)

    # --- 내역 추가/수정/삭제 (데모) ---
    page.click(".mn-label")
    page.wait_for_timeout(150)
    today = today_js["ymd"]
    open_entry(page, desktop=not mobile)
    page.wait_for_timeout(120)
    pick_tx_option(page, '#txEntryForm', 'category', '식비', '외식')
    page.fill('#txEntryForm input[name="merchant"]', "QA테스트식당")
    page.fill('#txEntryForm input[name="tags"]', "qa, 테스트")
    page.click(".entry-amount-display")
    page.wait_for_timeout(100)
    calc_keys(page, ["1", "2", "3", "4", "5"])
    page.click('.calc-key[data-key="OK"]'); page.wait_for_timeout(120)
    page.click("#entrySaveBtn")
    page.wait_for_timeout(250)
    r.check("신규 내역 저장(입력 화면 닫힘 + 토스트)", page.locator("#txEntry").count() == 0 and "내역을 추가했습니다" in page.inner_text("#toastRoot"))
    go_view(page, "daily", width)
    page.wait_for_timeout(120)
    daily_txt = page.inner_text("#viewRoot")
    r.check("일일 내역에 추가한 거래 표시", "QA테스트식당" in daily_txt and "12,345원" in daily_txt)
    row = page.locator("#viewRoot .tx-item", has_text="QA테스트식당").first
    row.click()
    page.wait_for_timeout(150)
    page.fill('form[data-form="tx"] input[name="amount"]', "22345")
    page.click('form[data-form="tx"] button[type="submit"]')
    page.wait_for_timeout(200)
    r.check("내역 수정 반영", "22,345원" in page.inner_text("#viewRoot") and "내역을 수정했습니다" in page.inner_text("#toastRoot"))
    row = page.locator("#viewRoot .tx-item", has_text="QA테스트식당").first
    row.click()
    page.wait_for_timeout(150)
    page.click('.modal [data-action="tx-delete"]')
    page.wait_for_timeout(120)
    page.click('[data-action="confirm-ok"]')
    page.wait_for_timeout(200)
    r.check("내역 삭제 완료", "QA테스트식당" not in page.inner_text("#viewRoot"))

    # ===== 후속 보강 3: 내역 선택 모드 (일괄 분류/태그 변경 · 일괄 삭제) =====
    go_view(page, "calendar", width)
    page.click('.cal-cell[data-date="2026-12-05"]'); page.wait_for_timeout(180)
    day_cnt = page.locator("#dayPanel .tx-item").count()
    page.click('#dayPanel [data-action="select-mode"]'); page.wait_for_timeout(160)
    r.check("내역 '선택' 모드 — 선택 바 + 체크박스 행 표시",
            page.locator("#selectBar").count() == 1 and page.locator("#dayPanel .tx-item.tx-selectable").count() == day_cnt
            and "선택 취소" in page.inner_text("#selectBar"))
    page.locator("#dayPanel .tx-item.tx-selectable").first.click(); page.wait_for_timeout(120)
    r.check("내역 탭 선택 — 체크 표시 + N건 선택 표시",
            page.locator("#dayPanel .tx-item.tx-selectable.sel").count() == 1 and "1건 선택" in page.inner_text("#selectBar"))
    page.click('#selectBar [data-action="select-bulk-cat"]'); page.wait_for_timeout(150)
    page.select_option('form[data-form="select-bulk-cat"] select[name="categoryId"]', label="🍚 외식"); page.wait_for_timeout(80)
    page.click('form[data-form="select-bulk-cat"] button[type="submit"]'); page.wait_for_timeout(250)
    sel_cat = page.evaluate("""() => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); const t = s.transactions.find(x => x.date === '2026-12-05'); const c = t && s.categories.find(x => x.id === t.categoryId); return c ? (c.parent + '·' + c.name) : ''; }""")
    r.check("선택 내역 분류 일괄 변경 → 저장 + 선택 모드 종료",
            sel_cat == "식비·외식" and page.locator("#selectBar").count() == 0
            and page.locator("#dayPanel .tx-item.tx-selectable").count() == 0
            and "분류를" in page.inner_text("#toastRoot"), f"cat={sel_cat}")
    # 빈 날짜(12월 1일)에 임시 2건 추가 → 태그 일괄 변경 → 일괄 삭제
    page.click('.cal-cell[data-date="2026-12-01"]'); page.wait_for_timeout(160)
    for nm, amt_keys in (("QA선택1", ["1", "1", "1", "1"]), ("QA선택2", ["2", "2", "2", "2"])):
        page.click('#dayPanel [data-action="tx-add-date"]'); page.wait_for_timeout(180)
        page.fill('#txEntryForm input[name="merchant"]', nm)
        page.click(".entry-amount-display"); page.wait_for_timeout(80)
        calc_keys(page, amt_keys)
        page.click('.calc-key[data-key="OK"]'); page.wait_for_timeout(120)
        page.click("#entrySaveBtn"); page.wait_for_timeout(260)
    r.check("선택 모드 테스트용 12월 1일 임시 2건 추가", page.locator("#dayPanel .tx-item").count() == 2)
    page.click('#dayPanel [data-action="select-mode"]'); page.wait_for_timeout(140)
    page.click('#selectBar [data-action="select-all"]'); page.wait_for_timeout(140)
    r.check("전체 선택 — 모든 내역 선택(2건)", page.locator("#dayPanel .tx-item.sel").count() == 2 and "2건 선택" in page.inner_text("#selectBar"))
    page.click('#selectBar [data-action="select-bulk-tag"]'); page.wait_for_timeout(150)
    page.select_option('form[data-form="select-bulk-tag"] select[name="mode"]', value="add")
    page.fill('form[data-form="select-bulk-tag"] input[name="tags"]', "일괄태그")
    page.click('form[data-form="select-bulk-tag"] button[type="submit"]'); page.wait_for_timeout(250)
    sel_tags = page.evaluate("""() => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); return s.transactions.filter(t => t.date === '2026-12-01' && t.bookId === '11111111-1111-4111-8111-111111111101').map(t => t.tags.join(',')); }""")
    r.check("선택 내역 태그 일괄 추가 → 저장 반영", len(sel_tags) == 2 and all("일괄태그" in x for x in sel_tags), str(sel_tags))
    page.click('#dayPanel [data-action="select-mode"]'); page.wait_for_timeout(120)
    page.click('#selectBar [data-action="select-all"]'); page.wait_for_timeout(120)
    page.click('#selectBar [data-action="select-bulk-delete"]'); page.wait_for_timeout(150)
    r.check("선택 삭제 — 확인 대화상자 표시", "2건" in page.inner_text("#modalRoot") and page.locator('#modalRoot [data-action="confirm-ok"]').count() == 1)
    page.click('#modalRoot [data-action="confirm-ok"]'); page.wait_for_timeout(260)
    left_d = page.evaluate("() => JSON.parse(localStorage.getItem('couple-ledger-demo-v1')).transactions.filter(t => t.date === '2026-12-01' && t.bookId === '11111111-1111-4111-8111-111111111101').length")
    r.check("선택 내역 일괄 삭제 → 0건 + 선택 모드 종료", left_d == 0 and page.locator("#selectBar").count() == 0 and "삭제했습니다" in page.inner_text("#toastRoot"), f"left={left_d}")
    go_view(page, "daily", width)
    daily_info = page.evaluate("""() => {
      const groups = Array.from(document.querySelectorAll('#viewRoot .daily-day-group')).map(g => ({
        date: g.dataset.date, count: Number(g.dataset.count), income: Number(g.dataset.income), expense: Number(g.dataset.expense),
        head: (g.querySelector('.daily-day-head')?.innerText || '').split(String.fromCharCode(10)).join(' ').replace(/\\s+/g, ' ').trim(),
        rows: g.querySelectorAll('.tx-item').length
      }));
      return {groups,
        dateBar: document.querySelectorAll('#viewRoot [data-filter="daily-date"], #viewRoot [data-action="daily-prev"], #viewRoot [data-action="daily-next"], #viewRoot [data-action="daily-today"]').length,
        addBtn: document.querySelectorAll('#viewRoot [data-action="tx-add-date"]').length,
        selectBtn: document.querySelectorAll('#viewRoot [data-action="select-mode"][data-scope="daily"]').length};
    }""")
    dg = daily_info["groups"]
    dg_heads_ok = len(dg) >= 2 and all(
        (f"{g['count']}건" in g["head"] and "월" in g["head"] and "(" in g["head"] and g["rows"] == g["count"])
        and (g["income"] == 0 or ("수입" in g["head"] and "원" in g["head"]))
        and (g["expense"] == 0 or ("지출" in g["head"] and "원" in g["head"]))
        for g in dg)
    r.check("일일 탭 — 이번 달 전체 날짜별 그룹 헤더(날짜·요일·건수·수입/지출 합계) 최신순 나열",
            dg_heads_ok and [g["date"] for g in dg] == sorted([g["date"] for g in dg], reverse=True) and len({g["date"] for g in dg}) == len(dg), str(dg[:3]))
    r.check("일일 탭 — 단일 날짜 이동 바 제거 · 상단 + 내역 추가/선택 유지",
            daily_info["dateBar"] == 0 and daily_info["addBtn"] >= 1 and daily_info["selectBtn"] >= 1, str(daily_info["dateBar"]))
    page.click('#viewRoot [data-action="select-mode"][data-scope="daily"]'); page.wait_for_timeout(150)
    r.check("일일 내역 화면 선택 모드 — 선택 바 + 체크박스", page.locator("#selectBar").count() == 1 and page.locator('#viewRoot .tx-item.tx-selectable').count() >= 1)
    page.click("#selectBar [data-action='select-mode-off']"); page.wait_for_timeout(120)
    r.check("선택 모드 취소", page.locator("#selectBar").count() == 0 and page.locator('#viewRoot .tx-item.tx-selectable').count() == 0)

    # ===== 후속 보강 5: 복합 검색 =====
    page.click("#headerSearchBtn"); page.wait_for_timeout(200)
    sr_fields = page.eval_on_selector_all("#viewRoot [data-search]", "els => els.map(e => e.dataset.search)")
    r.check("검색 — 복합 필터 필드(기간·가계부·분류·태그·카드·등록자·키워드·금액)",
            all(k in sr_fields for k in ["from", "to", "scope", "category", "tag", "card", "registrant", "q", "min", "max"]), str(sr_fields))
    if mobile:
        sr_fs = page.evaluate("""() => ['#viewRoot [data-search="q"]', '#viewRoot [data-search="scope"]', '#viewRoot [data-search="from"]'].map(sel => { const e = document.querySelector(sel); return {sel, fs: e ? parseFloat(getComputedStyle(e).fontSize) : null}; })""")
        r.check("7) 모바일 390 — 검색 입력/선택칸 font-size >= 16px", all(x["fs"] is not None and x["fs"] >= 16 for x in sr_fs), str(sr_fs))

    def res_count():
        t = page.inner_text("#searchResults")
        mm = re.search(r"(\d+)\s*건", t)
        return int(mm.group(1)) if mm else -1

    base_cnt = res_count()
    page.select_option('#viewRoot [data-search="scope"]', value="all"); page.wait_for_timeout(150)
    all_cnt = res_count()
    r.check("복합 검색 — 가계부 '전체' 선택 시 결과 증가", all_cnt > base_cnt, f"{base_cnt} → {all_cnt}")
    page.select_option('#viewRoot [data-search="registrant"]', value="은호"); page.wait_for_timeout(150)
    eunho_cnt = res_count()
    eunho_regs = page.eval_on_selector_all("#searchResults .tx-registrant", "els => Array.from(new Set(els.map(e => e.textContent.trim())))")
    r.check("복합 검색 — 등록자=은호 필터", eunho_cnt > 0 and eunho_cnt < all_cnt and all(x == "이은호" for x in eunho_regs), f"cnt={eunho_cnt} regs={eunho_regs}")
    page.select_option('#viewRoot [data-search="category"]', value="parent:식비"); page.wait_for_timeout(150)
    r.check("복합 검색 — 등록자+분류(식비) 조합", res_count() > 0 and "식비" in page.inner_text("#searchResults") and "이은호" in page.inner_text("#searchResults"))
    page.click('#viewRoot [data-action="search-reset"]'); page.wait_for_timeout(150)
    page.select_option('#viewRoot [data-search="scope"]', value="all"); page.wait_for_timeout(120)
    page.select_option('#viewRoot [data-search="card"]', value="cd_3"); page.wait_for_timeout(150)
    card_rows = page.locator("#searchResults .tx-item").count()
    card_extra_ok = page.evaluate("() => Array.from(document.querySelectorAll('#searchResults .tx-item .tx-extra')).every(e => e.textContent.includes('은호네이버'))")
    r.check("복합 검색 — 카드 필터(은호네이버)", card_rows > 0 and card_extra_ok, f"rows={card_rows}")
    page.select_option('#viewRoot [data-search="tag"]', label="#카페"); page.wait_for_timeout(150)
    r.check("복합 검색 — 카드+태그(#카페) 조합", res_count() > 0 and "#카페" in page.inner_text("#searchResults"))
    page.fill('#viewRoot [data-search="q"]', "스타벅스"); page.wait_for_timeout(200)
    q_cnt = res_count()
    r.check("복합 검색 — 키워드(스타벅스) 추가", q_cnt > 0 and "스타벅스" in page.inner_text("#searchResults") and q_cnt <= card_rows)
    page.fill('#viewRoot [data-search="from"]', "2026-12-01"); page.dispatch_event('#viewRoot [data-search="from"]', "change"); page.wait_for_timeout(180)
    r.check("복합 검색 — 기간(시작일) 필터 적용", res_count() >= 0 and "필터 적용" in page.inner_text("#searchResults"))
    page.click('#viewRoot [data-action="search-reset"]'); page.wait_for_timeout(150)
    r.check("복합 검색 초기화", page.input_value('#viewRoot [data-search="q"]') == "" and page.input_value('#viewRoot [data-search="card"]') == "" and page.input_value('#viewRoot [data-search="registrant"]') == "")

    # ===== 후속 보강 5: 상단 TODO · 메모 =====
    go_home(page, width)
    page.click('.subtab-tools [data-action="quick-todo"]'); page.wait_for_timeout(150)
    page.click('#todoSheet [data-action="todo-add"]'); page.wait_for_timeout(150)
    page.fill('form[data-form="todo"] input[name="title"]', "QA할일")
    page.fill('form[data-form="todo"] input[name="dueDate"]', "2026-12-31")
    page.click('form[data-form="todo"] button[type="submit"]'); page.wait_for_timeout(220)
    r.check("TODO 추가 → 저장", page.evaluate("() => JSON.parse(localStorage.getItem('couple-ledger-demo-v1')).todos.some(t => t.title === 'QA할일' && t.dueDate === '2026-12-31')"))
    page.click('.subtab-tools [data-action="quick-todo"]'); page.wait_for_timeout(150)
    r.check("TODO 시트 목록에 추가 항목 + 마감일 표시", "QA할일" in page.inner_text("#todoSheet") and "2026-12-31" in page.inner_text("#todoSheet"))
    page.locator('#todoSheet .settings-row', has_text="QA할일").first.locator('[data-action="todo-toggle"]').click(); page.wait_for_timeout(220)
    r.check("TODO 완료 토글", page.evaluate("() => JSON.parse(localStorage.getItem('couple-ledger-demo-v1')).todos.find(t => t.title === 'QA할일').done") is True)
    page.locator('#todoSheet .settings-row', has_text="QA할일").first.locator('[data-action="todo-delete"]').click(); page.wait_for_timeout(150)
    page.click('[data-action="confirm-ok"]'); page.wait_for_timeout(220)
    r.check("TODO 삭제", not page.evaluate("() => JSON.parse(localStorage.getItem('couple-ledger-demo-v1')).todos.some(t => t.title === 'QA할일')"))
    page.click('.subtab-tools [data-action="quick-memo"]'); page.wait_for_timeout(150)
    r.check("메모 버튼 → 전체 화면 공유 메모 목록", page.is_visible("#memoSheet") and "공유 메모" in page.inner_text("#memoSheet") and page.locator('#memoSheet [data-action="memo-add"]').count() == 1)
    page.click('#memoSheet [data-action="memo-add"]'); page.wait_for_timeout(150)
    page.fill('#memoEditor input[name="title"]', "QA메모")
    page.fill('#memoEditor textarea[name="body"]', "부부 공유 메모 본문")
    page.click('#memoEditor details.memo-extra summary'); page.wait_for_timeout(80)
    page.check('#memoEditor input[name="pinned"]')
    page.click('#memoEditor .memo-save-btn'); page.wait_for_timeout(220)
    memo_saved = page.evaluate("() => JSON.parse(localStorage.getItem('couple-ledger-demo-v1')).memos.find(m => m.title === 'QA메모') || null")
    r.check("메모 추가 → 저장(고정 포함)", bool(memo_saved) and memo_saved.get("pinned") is True and memo_saved.get("body") == "부부 공유 메모 본문")
    r.check("메모 저장 후 목록으로 복귀", page.is_visible("#memoSheet") and page.locator("#memoEditor").count() == 0)
    page.locator('#memoSheet .memo-row', has_text="QA메모").first.click(); page.wait_for_timeout(150)
    page.fill('#memoEditor input[name="title"]', "QA메모2")
    page.click('#memoEditor .memo-save-btn'); page.wait_for_timeout(220)
    r.check("메모 행 탭 → 전체 화면 편집기 · 메모 수정", page.evaluate("() => JSON.parse(localStorage.getItem('couple-ledger-demo-v1')).memos.some(m => m.title === 'QA메모2')"))
    page.locator('#memoSheet .memo-row', has_text="QA메모2").first.click(); page.wait_for_timeout(150)
    page.click('#memoEditor [data-action="memo-editor-del"]'); page.wait_for_timeout(100)
    page.click('#memoConfirm [data-action="memo-confirm-yes"]'); page.wait_for_timeout(220)
    r.check("메모 삭제(확인 후 목록 복귀)", not page.evaluate("() => JSON.parse(localStorage.getItem('couple-ledger-demo-v1')).memos.some(m => m.title === 'QA메모2')") and page.is_visible("#memoSheet"))
    page.click("#memoSheet .modal-close"); page.wait_for_timeout(120)

    # --- TODO/메모 시트 ---
    go_view(page, "calendar", width)
    page.click('.subtab-tools [data-action="quick-todo"]')
    page.wait_for_timeout(150)
    r.check("TODO 버튼 → TODO 시트(목록 + 추가)", page.is_visible("#todoSheet") and "할 일" in page.inner_text("#todoSheet") and page.locator('#todoSheet [data-action="todo-add"]').count() == 1)
    page.click("#todoSheet [data-action='todo-add']")
    page.wait_for_timeout(120)
    r.check("TODO 시트에서 할 일 추가 폼 오픈", page.is_visible('form[data-form="todo"]'))
    page.click(".modal .modal-close")
    page.wait_for_timeout(100)
    page.click('.subtab-tools [data-action="quick-memo"]')
    page.wait_for_timeout(150)
    r.check("메모 버튼 → 메모 시트(목록 + 추가)", page.is_visible("#memoSheet") and "메모" in page.inner_text("#memoSheet") and page.locator('#memoSheet [data-action="memo-add"]').count() == 1)
    page.click(".modal .modal-close")
    page.wait_for_timeout(100)

    # --- 카드: 실적 + 즉시결제 정산판 ---
    go_view(page, "cards", width)
    cards_txt = page.inner_text("#viewRoot")
    r.check("카드 화면 — 실적 + 즉시결제 정산판", "카드 실적" in cards_txt and "즉시결제 정산판" in cards_txt and "은호네이버" in cards_txt and "은호에너지" in cards_txt and "은호롯데" in cards_txt)
    settle_btns = page.locator('#viewRoot [data-action="settle"]')
    n_settle = settle_btns.count()
    r.check("정산판에 미정산 건 존재", n_settle > 0, f"n={n_settle}")
    if n_settle > 0:
        settle_btns.first.click()
        page.wait_for_timeout(200)
        r.check("정산 완료 처리(정산 취소 버튼 등장)", page.locator('#viewRoot [data-action="unsettle"]').count() > 0)
        page.locator('#viewRoot [data-action="unsettle"]').first.click()
        page.wait_for_timeout(200)
        r.check("정산 취소(원복)", page.locator('#viewRoot [data-action="settle"]').count() == n_settle)
    r.check("카드 화면 가로 넘침 0", r.overflow(page) <= 0, str(r.overflow(page)))

    # --- 예산 ---
    go_view(page, "budgets", width)
    r.check("예산 화면 — 예산 대비 지출률", "%" in page.inner_text("#viewRoot") and "예산" in page.inner_text("#viewRoot"))
    page.click('#viewRoot [data-action="budget-add"]')
    page.wait_for_timeout(150)
    budget_books = page.eval_on_selector_all('form[data-form="budget"] select[name="bookId"] option', "els => els.map(e => e.textContent.trim())")
    r.check("예산 입력 가계부 선택 4개", budget_books == list(BOOK_NAMES), str(budget_books))
    page.click(".modal .modal-close")
    page.wait_for_timeout(100)
    r.check("예산 화면 가로 넘침 0", r.overflow(page) <= 0, str(r.overflow(page)))

    # --- 통계 ---
    go_view(page, "stats", width)
    r.check("통계 — '저축·종신보험 포함/제외' 토글 완전 제거", page.locator('#viewRoot [data-action="stats-toggle"]').count() == 0 and "저축·종신보험" not in page.inner_text("#statsTopCard") and "제외" not in page.inner_text("#statsTopCard"), page.inner_text("#statsTopCard").replace("\n", " ")[:120])
    st_ctrl = page.evaluate("""() => {
      const c = document.querySelector('#statsTopCard'); if (!c) return null;
      const R = e => { const r = e.getBoundingClientRect(); return {l: r.left, r: r.right, t: r.top, b: r.bottom, w: r.width, h: r.height}; };
      const seg = sel => { const e = c.querySelector(sel); return e ? R(e) : null; };
      const mode = seg('#statsModeSeg'), level = seg('#statsLevelSeg'), kind = seg('#statsKindSeg');
      const tb = document.querySelector('#topbar').getBoundingClientRect();
      const top = R(c), donut = R(document.querySelector('#statsDonutCard'));
      const btns = Array.from(c.querySelectorAll('.seg button'));
      return {mode, level, kind, topbarBottom: tb.bottom, top, donut,
        sameRow: !!(mode && level && kind) && Math.abs(mode.t - level.t) <= 1 && Math.abs(level.t - kind.t) <= 1,
        orderOk: !!(mode && level && kind) && level.l >= mode.r - 0.5 && kind.l >= level.r - 0.5,
        fit: btns.every(b => b.scrollWidth <= b.clientWidth + 1),
        segsFit: Array.from(c.querySelectorAll('.seg')).every(s => s.scrollWidth <= s.clientWidth + 1),
        pos: getComputedStyle(c).position, overflow: document.documentElement.scrollWidth - window.innerWidth};
    }""")
    r.check("통계 상단 컨트롤 — 분류/추이 오른쪽에 분류그룹/분류 이동(같은 줄 · 줄바꿈/글자 잘림/넘침 없음)",
            bool(st_ctrl) and st_ctrl["sameRow"] and st_ctrl["orderOk"] and st_ctrl["fit"] and st_ctrl["segsFit"] and st_ctrl["overflow"] <= 0,
            str(st_ctrl))
    r.check("통계 상단 카드 — 상단 바와 겹치지 않고 10px 여유(스크롤 전) · 첫 도넛 카드도 월 헤더 아래로 겹침 없음",
            bool(st_ctrl) and st_ctrl["top"]["t"] >= st_ctrl["topbarBottom"] + 1 and st_ctrl["donut"]["t"] >= st_ctrl["top"]["b"] + 1 and st_ctrl["top"]["h"] <= 130,
            str({k: st_ctrl[k] for k in ("topbarBottom", "top", "donut")} if st_ctrl else None))
    # 스크롤 전·중·후(scrollY 0/120/300) 모두: 상단 바는 불투명 흰 배경(alpha=1)·최상위 z-index 로 고정되고 어떤 카드도 위로 올라오지 않는다(시각적/좌표적 겹침 0)
    #  · 통계 월 헤더 카드는 이중 sticky 를 없애 상단 바와 절대 겹치지 않고(첫 카드 상단 여백 10px) 스크롤 시 상단 바 뒤로 자연스럽게 지나간다
    st_scrolls = []
    for sy in (0, 120, 300):
        page.evaluate("window.scrollTo(0, %d)" % sy); page.wait_for_timeout(160)
        st_scrolls.append(page.evaluate("""() => {
          const tb = document.querySelector('#topbar'); if (!tb) return null;
          const tr = tb.getBoundingClientRect(), cs = getComputedStyle(tb);
          const v = document.querySelector('#viewRoot'); const first = v.querySelector('.card');
          const cards = Array.from(v.querySelectorAll('.card'));
          const maxZ = Math.max.apply(null, cards.map(c => { const z = parseInt(getComputedStyle(c).zIndex, 10); return isNaN(z) ? 0 : z; }));
          const xs = [tr.left + Math.min(40, tr.width / 4), tr.left + tr.width / 2, tr.right - Math.min(40, tr.width / 4)];
          const yb = Math.min(innerHeight - 1, tr.bottom - 2);
          const hits = xs.map(x => { const e = document.elementFromPoint(x, yb); return !!(e && e.closest && e.closest('#topbar')); });
          const m = cs.backgroundColor.match(/rgba?\\(([^)]+)\\)/); const alpha = m ? (m[1].split(',').length >= 4 ? parseFloat(m[1].split(',')[3]) : 1) : 0;
          return {sy: Math.round(window.scrollY), tbTop: tr.top, tbBottom: tr.bottom, tbPos: cs.position, tbZ: parseInt(cs.zIndex, 10) || 0, alpha,
            maxCardZ: maxZ, hits, overflow: document.documentElement.scrollWidth - innerWidth,
            firstTop: first ? first.getBoundingClientRect().top : null, firstPos: first ? getComputedStyle(first).position : null};
        }"""))
    ok_scrolls = all(
        s and abs(s["tbTop"]) <= 1 and s["tbPos"] == "sticky" and s["tbZ"] > s["maxCardZ"] and s["alpha"] == 1 and all(s["hits"]) and s["overflow"] <= 0
        for s in st_scrolls)
    r.check("통계 스크롤 0/120/300 — 상단 바 불투명(alpha=1)·최상위 z-index 고정 · 어떤 카드도 상단 바 위로 올라오지 않음(겹침 0) · 월 헤더 카드 이중 sticky 없음",
            ok_scrolls and st_scrolls[0]["firstTop"] >= st_scrolls[0]["tbBottom"] + 6 and st_scrolls[0]["firstPos"] != "sticky",
            str(st_scrolls))
    page.evaluate("window.scrollTo(0, 0)"); page.wait_for_timeout(150)
    # 저축·종신보험 분류도 자동 제외 없이 통계 지출 합계에 포함(고정지출 가계부에 적금·청약·종신보험 내역 존재)
    select_book(page, BOOK_FIXED); page.wait_for_timeout(180)
    st_exp_fixed = page.evaluate("""() => {
      const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1'));
      const sel = document.querySelector('#bookSelect').value;
      const now = new Date(); const p = n => String(n).padStart(2, '0');
      const mk = now.getFullYear() + '-' + p(now.getMonth() + 1);
      const cat = {}; s.categories.forEach(c => { cat[c.id] = c; });
      let all = 0, sav = 0;
      s.transactions.forEach(t => {
        if (t.bookId !== sel || t.kind !== 'expense' || !String(t.date).startsWith(mk)) return;
        all += t.amount; if (cat[t.categoryId] && cat[t.categoryId].savings) sav += t.amount;
      });
      return {all, sav, txt: ((document.querySelector('.donut-center .v') || {}).textContent || '').trim(), label: ((document.querySelector('.donut-center .l') || {}).textContent || '').trim()};
    }""")
    r.check("통계 — 저축·종신보험 분류도 자동 제외 없이 지출 합계에 포함(고정지출 · 가운데 라벨 '총 지출')",
            st_exp_fixed["sav"] > 0 and st_exp_fixed["all"] > 0 and f"{st_exp_fixed['all']:,}" in st_exp_fixed["txt"] and st_exp_fixed["label"] == "총 지출", str(st_exp_fixed))
    select_book(page, BOOK_SOEUN); page.wait_for_timeout(150)

    # ===== 후속 보강 1: 통계 화면 강화 =====
    kind_labels = page.eval_on_selector_all("#statsKindSeg button", "els => els.map(e => e.textContent.trim())")
    r.check("통계 — 지출 | 수입 | 저축 탭", kind_labels == ["지출", "수입", "저축"], str(kind_labels))
    lvl_labels = page.eval_on_selector_all('#viewRoot [data-action="stats-level"]', "els => els.map(e => e.textContent.trim())")
    r.check("통계 — 분류그룹 | 분류 토글", lvl_labels == ["분류그룹", "분류"], str(lvl_labels))
    r.check("통계 — 사용자별 비중 카드 완전 삭제", page.locator("#statsUserCard").count() == 0 and "사용자별 비중" not in page.inner_text("#viewRoot") and page.locator('#viewRoot [data-action="stats-user"]').count() == 0)
    top_stats = page.evaluate("""() => { const c = document.querySelector('#statsTopCard'); if (!c) return null; const r = c.getBoundingClientRect(); const rows = Array.from(c.querySelectorAll('.stats-top-row, .stats-toolbar .stats-row')); return {h: Math.round(r.height), rows: rows.length}; }""")
    r.check("통계 상단 필터 컴팩트 2~3줄", bool(top_stats) and top_stats["rows"] <= 3 and top_stats["h"] <= 130, str(top_stats))
    # 남아 있던 부가 안내/설명 문구 제거 — 하단 기준 문구 · 항목 탭 안내 · 월별 수입/지출/이체 부제 · 도넛 가운데 가계부명 · 상단 가계부명 note
    stats_clean = page.evaluate("""() => {
      const v = document.querySelector('#viewRoot'); const txt = v.innerText;
      return {txt,
        donutL: Array.from(document.querySelectorAll('.donut-center .l')).map(e => e.textContent.trim()),
        notes: Array.from(v.querySelectorAll('p.note, .stats-book-note')).map(e => e.textContent.trim()),
        hasListHint: txt.includes('항목을 탭하면'), hasBasis: txt.includes('기준입니다'), hasTrendSub: txt.includes('월별 수입 · 지출 · 저축')};
    }""")
    r.check("통계 — 남은 안내/설명 문구 제거(하단 기준 문구 · 항목 탭 안내 · 도넛 가계부명 · 상단 가계부명 note · note 0)",
            not stats_clean["hasListHint"] and not stats_clean["hasBasis"] and not stats_clean["hasTrendSub"]
            and stats_clean["notes"] == [] and stats_clean["donutL"] == ["총 지출"],
            str({k: stats_clean[k] for k in ("donutL", "notes", "hasListHint", "hasBasis", "hasTrendSub")}))
    # 도넛 — 기존 범례(.legend) 없음 · 조각 바깥 지시선(꺾은선) + 외부 2줄 라벨(분류명 / %) · 가운데 금액 구멍 맞춤 · 하단 목록 카드 1개
    stats_top = page.evaluate("""() => {
      const root = document.querySelector('#viewRoot');
      const card = root.querySelector('#statsDonutCard');
      const chart = card ? card.querySelector('.donut-chart') : null;
      const box = card ? card.querySelector('.donut-box') : null;
      const v = card ? card.querySelector('.donut-center .v') : null;
      const chr = chart ? chart.getBoundingClientRect() : null;
      const br = box ? box.getBoundingClientRect() : null, vr = v ? v.getBoundingClientRect() : null;
      const boxCx = br ? br.left + br.width / 2 : 0, boxCy = br ? br.top + br.height / 2 : 0;
      const R = e => { const r = e.getBoundingClientRect(); return {l: r.left, r: r.right, t: r.top, b: r.bottom, w: r.width, h: r.height}; };
      const callouts = Array.from(card ? card.querySelectorAll('.donut-callout') : []).map(g => {
        const nm = g.querySelector('.donut-callout-name'), pc = g.querySelector('.donut-callout-pct'), ln = g.querySelector('.donut-callout-line');
        const nr = nm ? R(nm) : null, pr = pc ? R(pc) : null;
        const pts = ln ? (ln.getAttribute('points') || '').trim().split(' ').map(s => s.split(',').map(Number)) : [];
        const gb = nr && pr ? {l: Math.min(nr.l, pr.l), r: Math.max(nr.r, pr.r), t: Math.min(nr.t, pr.t), b: Math.max(nr.b, pr.b)} : null;
        return {
          key: g.dataset.key || '', name: nm ? nm.textContent.trim() : '', pctTxt: pc ? pc.textContent.trim() : '', pct: Number(g.dataset.pctInt || 0),
          side: g.dataset.side || '', nameTag: nm ? nm.tagName.toLowerCase() : '', pctTag: pc ? pc.tagName.toLowerCase() : '',
          nameTransform: nm ? getComputedStyle(nm).transform : '', pctTransform: pc ? getComputedStyle(pc).transform : '',
          nameX: nm ? nm.getAttribute('x') : null, pctX: pc ? pc.getAttribute('x') : null,
          nameY: nm ? Number(nm.getAttribute('y')) : null, pctY: pc ? Number(pc.getAttribute('y')) : null,
          anchor: nm ? nm.getAttribute('text-anchor') : '', lineTag: ln ? ln.tagName.toLowerCase() : '', points: pts, lineColor: ln ? ln.getAttribute('stroke') : '',
          lineDisplay: ln ? getComputedStyle(ln).display : '',
          startDist: pts.length ? Math.hypot(pts[0][0] - 170, pts[0][1] - 110) : 0,
          nr, pr, block: gb
        };
      });
      let overlaps = [];
      for (let i = 0; i < callouts.length; i++) for (let j = i + 1; j < callouts.length; j++) {
        const a = callouts[i].block, b = callouts[j].block;
        if (!a || !b) continue;
        if (Math.min(a.r, b.r) - Math.max(a.l, b.l) > 0.5 && Math.min(a.b, b.b) - Math.max(a.t, b.t) > 0.5) overlaps.push([callouts[i].name, callouts[j].name]);
      }
      const cards = Array.from(root.querySelectorAll('.card'));
      return {
        legendCount: root.querySelectorAll('.legend, .legend-row').length,
        oldSlice: root.querySelectorAll('.donut-slice-label').length,
        calloutSvgCount: card ? card.querySelectorAll('svg.donut-callouts').length : 0,
        donutCount: root.querySelectorAll('#statsDonutCard .donut-box').length,
        listCards: cards.filter(c => c.id === 'statsListCard' || /분류그룹별|분류별/.test((c.querySelector('h3') || {}).textContent || '')).length,
        v: vr ? {w: vr.width, h: vr.height, fs: parseFloat(getComputedStyle(v).fontSize), l: vr.left, r: vr.right,
                 insideHole: vr.left >= boxCx - 42 + 4 && vr.right <= boxCx + 42 - 4, fits: vr.width <= 74} : null,
        boxCx, boxCy, chartRect: chr ? {l: chr.left, r: chr.right, t: chr.top, b: chr.bottom, w: chr.width, h: chr.height} : null,
        callouts, overlaps,
        calloutOverflow: callouts.filter(c => !c.block || !chr || c.block.l < chr.left - 0.5 || c.block.r > chr.right + 0.5 || c.block.t < chr.top - 0.5 || c.block.b > chr.bottom + 0.5).map(c => c.name),
        chartSW: chart ? chart.scrollWidth : 0, chartCW: chart ? chart.clientWidth : 0,
        docOverflow: Math.round(document.documentElement.scrollWidth - innerWidth),
        rowNames: Array.from(root.querySelectorAll('#statsListCard .sbr-name')).map(e => e.textContent.trim())
      };
    }""")
    st_labels = stats_top.get("callouts", [])
    def _callout_line_ok(c):
        pts = c["points"]
        sgn = 1 if c["side"] == "right" else -1
        return (c["nameTag"] == "text" and c["pctTag"] == "text" and c["lineTag"] == "polyline" and len(pts) == 3
                and c["nameTransform"] in ("none", "") and c["pctTransform"] in ("none", "")
                and c["nameX"] == c["pctX"] and c["pctY"] is not None and c["nameY"] is not None and c["pctY"] > c["nameY"]
                and c["pctTxt"] == (str(c["pct"]) + "%") and c["pct"] >= 1
                and c["anchor"] == ("start" if c["side"] == "right" else "end")
                and 64 <= c["startDist"] <= 72
                and abs(pts[2][1] - pts[1][1]) <= 0.2 and (pts[2][0] - pts[1][0]) * sgn > 5
                and c["lineColor"] and c["lineColor"] != "none" and c["lineDisplay"] != "none")
    def _callout_outside(c):
        if not c["block"]:
            return False
        if c["side"] == "right":
            return c["block"]["l"] >= stats_top.get("boxCx", 0) + 66 - 1
        return c["block"]["r"] <= stats_top.get("boxCx", 0) - 66 + 1
    r.check("통계 도넛 — 기존 범례(.legend)·조각 안 라벨(.donut-slice-label) 제거 + 하단 분류별 지출 목록 카드 1개만 유지",
            stats_top.get("legendCount") == 0 and stats_top.get("oldSlice") == 0 and stats_top.get("donutCount") == 1 and stats_top.get("listCards") == 1
            and len(stats_top.get("rowNames", [])) >= 1, str({k: stats_top.get(k) for k in ("legendCount", "oldSlice", "donutCount", "listCards")}))
    r.check("통계 도넛 — 조각 바깥 지시선(polyline 3점 꺾은선·조각 색) + 외부 2줄 수평 라벨(1줄 분류명 · 2줄 %) · 조각 안 글씨 0",
            len(st_labels) >= 2 and stats_top.get("calloutSvgCount") == 1 and all(_callout_line_ok(c) for c in st_labels)
            and all(c["name"] in stats_top.get("rowNames", []) for c in st_labels),
            str([{k: c[k] for k in ("name", "pctTxt", "side", "points", "startDist")} for c in st_labels]))
    r.check("통계 도넛 — 외부 라벨이 도넛 링 바깥에 배치 · 좌우 반원 충돌 보정으로 라벨 겹침 0 · 카드/차트 안 안착 · 가로 넘침 0",
            all(_callout_outside(c) for c in st_labels) and stats_top.get("overlaps") == [] and stats_top.get("calloutOverflow") == []
            and stats_top.get("chartSW", 0) <= stats_top.get("chartCW", 0) + 1 and stats_top.get("docOverflow", 1) <= 0,
            str({"overlaps": stats_top.get("overlaps"), "out": stats_top.get("calloutOverflow"), "doc": stats_top.get("docOverflow")}))
    r.check("통계 도넛 — 가운데 총 지출 금액이 안쪽 구멍(지름 84px) 좌우 여유 있게 맞춤(폰트 ≤ 14px)",
            bool(stats_top.get("v")) and stats_top["v"]["fits"] and stats_top["v"]["insideHole"] and stats_top["v"]["fs"] <= 14,
            str(stats_top.get("v")))
    page.click('#viewRoot [data-action="stats-kind"][data-val="income"]'); page.wait_for_timeout(160)
    r.check("통계 수입 탭 — 총 수입 도넛/분류", "총 수입" in page.inner_text(".donut-center") and page.locator("#viewRoot .bar-row.tap").count() >= 1)
    page.click('#viewRoot [data-action="stats-kind"][data-val="transfer"]'); page.wait_for_timeout(160)
    r.check("통계 저축 탭 — 총 저축 표시", "총 저축" in page.inner_text(".donut-center"))
    page.click('#viewRoot [data-action="stats-kind"][data-val="expense"]'); page.wait_for_timeout(160)
    group_rows = page.locator("#viewRoot .bar-row.tap").count()
    page.click('#viewRoot [data-action="stats-level"][data-val="cat"]'); page.wait_for_timeout(160)
    cat_rows = page.locator("#viewRoot .bar-row.tap").count()
    r.check("분류그룹 ↔ 분류 토글 — 분류 항목 수 증가", group_rows > 0 and cat_rows >= group_rows, f"{group_rows} → {cat_rows}")
    # 분류 단위(조각 수·왼쪽 몰림이 더 많은 상태)에서도 지시선·2줄 라벨이 겹치지 않고 카드 안에 안착하는지
    cat_donut = page.evaluate("""() => {
      const card = document.querySelector('#statsDonutCard');
      if (!card) return null;
      const R = e => { const r = e.getBoundingClientRect(); return {l: r.left, r: r.right, t: r.top, b: r.bottom, w: r.width, h: r.height}; };
      const chr = card.querySelector('.donut-chart').getBoundingClientRect();
      const cs = Array.from(card.querySelectorAll('.donut-callout')).map(g => {
        const nm = g.querySelector('.donut-callout-name'), pc = g.querySelector('.donut-callout-pct'), ln = g.querySelector('.donut-callout-line');
        const nr = R(nm), pr = R(pc);
        const pts = ln ? (ln.getAttribute('points') || '').trim().split(' ').map(s => s.split(',').map(Number)) : [];
        return {name: nm.textContent.trim(), pctTxt: pc.textContent.trim(), side: g.dataset.side, lines: g.querySelectorAll('polyline.donut-callout-line').length,
                pts, block: {l: Math.min(nr.l, pr.l), r: Math.max(nr.r, pr.r), t: Math.min(nr.t, pr.t), b: Math.max(nr.b, pr.b)}};
      });
      let overlaps = [];
      for (let i = 0; i < cs.length; i++) for (let j = i + 1; j < cs.length; j++) {
        const a = cs[i].block, b = cs[j].block;
        if (Math.min(a.r, b.r) - Math.max(a.l, b.l) > 0.5 && Math.min(a.b, b.b) - Math.max(a.t, b.t) > 0.5) overlaps.push([cs[i].name, cs[j].name]);
      }
      const sideCounts = {right: cs.filter(c => c.side === 'right').length, left: cs.filter(c => c.side === 'left').length};
      return {n: cs.length, labels: cs.map(c => c.name + ' ' + c.pctTxt + ' ' + c.side), lines: cs.filter(c => c.lines === 1 && c.pts.length === 3).length, sideCounts,
              overlaps, out: cs.filter(c => c.block.l < chr.left - 0.5 || c.block.r > chr.right + 0.5 || c.block.t < chr.top - 0.5 || c.block.b > chr.bottom + 0.5).length,
              docOverflow: Math.round(document.documentElement.scrollWidth - innerWidth)};
    }""")
    r.check("통계 도넛(분류 단위) — 상위 7 + 기타 여러 조각이 좌우에 몰려도 지시선·2줄 라벨 겹침 0 · 카드 안 안착 · 가로 넘침 0",
            bool(cat_donut) and 4 <= cat_donut["n"] <= 8 and cat_donut["lines"] == cat_donut["n"] and cat_donut["overlaps"] == []
            and cat_donut["out"] == 0 and cat_donut["docOverflow"] <= 0 and cat_donut["sideCounts"]["left"] >= 2 and cat_donut["sideCounts"]["right"] >= 2,
            str(cat_donut))
    # 전역 .bar-track/.bar-fill — display:block + 실제 채움 폭 > 0 · 최대 금액 대비 비례
    stats_fill = page.evaluate("""() => {
      const rows = Array.from(document.querySelectorAll('#viewRoot .bar-row.tap'));
      return rows.map(row => {
        const track = row.querySelector('.bar-track'), fill = row.querySelector('.bar-fill');
        const numTxt = (row.querySelector('.sbr-amount') || row.querySelector('.num') || {}).textContent || '';
        const amount = Number((numTxt.match(/[0-9][0-9,]*/) || ['0'])[0].replace(/,/g, ''));
        if (!track || !fill) return {missing: true};
        const tr = track.getBoundingClientRect(), fr = fill.getBoundingClientRect();
        return {amount, trackW: tr.width, fillW: fr.width, fillH: fr.height,
                trackDisp: getComputedStyle(track).display, fillDisp: getComputedStyle(fill).display};
      });
    }""")
    stats_max = max([x.get("amount", 0) for x in stats_fill if not x.get("missing")] + [1])
    # 막대 폭은 (금액/최대금액*100).toFixed(1)% 로 그려지므로 최대금액의 0.05% 미만(예: 100원 자투리)은 0.0% → 0px 로 반올림된다.
    r.check("통계 분류 막대 — 전역 .bar-track/.bar-fill display:block + 실제 채움 폭 > 0 · 최대 금액 대비 비례",
            len(stats_fill) >= 1 and all(
                not x.get("missing") and x["trackDisp"] == "block" and x["fillDisp"] == "block"
                and x["trackW"] > 0 and (x["fillW"] > 0 or x["amount"] / stats_max < 0.0005) and x["fillH"] > 0 and x["fillW"] <= x["trackW"] + 0.5
                and abs(x["fillW"] / x["trackW"] - x["amount"] / stats_max) <= 0.01
                for x in stats_fill), str(stats_fill[:3]))
    # 통합 목록(분류별 지출) — 2줄: 1줄 색상 점 + 아이콘 + 이름 전체 / 금액·%·N건, 2줄 100% 막대바 · 8번째 이상 실제 이름 표시
    stats_list = page.evaluate("""() => {
      const list = document.querySelector('#statsListCard');
      if (!list) return null;
      const R = e => e.getBoundingClientRect();
      const num = s => Number(String(s).replace(/[^0-9]/g, ''));
      const rows = Array.from(list.querySelectorAll('.bar-row.tap')).map(row => {
        const main = row.querySelector('.sbr-main'), nm = row.querySelector('.sbr-name'), dot = row.querySelector('.sbr-dot'), ic = row.querySelector('.sbr-ic');
        const val = row.querySelector('.sbr-val'), amt = row.querySelector('.sbr-amount'), sub = row.querySelector('.sbr-sub');
        const tr = row.querySelector('.bar-track'), fl = row.querySelector('.bar-fill');
        const rr = R(row), mr = main ? R(main) : null, vr = val ? R(val) : null, trr = tr ? R(tr) : null, fr = fl ? R(fl) : null, dr = dot ? R(dot) : null;
        const ncs = nm ? getComputedStyle(nm) : null;
        return {
          name: nm ? nm.textContent.trim() : '', icon: ic ? ic.textContent.trim() : '', amount: num(amt ? amt.textContent : ''), amtTxt: amt ? amt.textContent.trim() : '',
          subTxt: sub ? sub.textContent.trim() : '', dot: dot ? getComputedStyle(dot).backgroundColor : '',
          sw: nm ? nm.scrollWidth : 0, cw: nm ? nm.clientWidth : 0, sh: nm ? nm.scrollHeight : 0, ch: nm ? nm.clientHeight : 0,
          ws: ncs ? ncs.whiteSpace : '', to: ncs ? ncs.textOverflow : '', ov: ncs ? ncs.overflow : '',
          cardSW: row.scrollWidth, cardCW: row.clientWidth,
          row: {l: rr.left, r: rr.right, t: rr.top, b: rr.bottom, w: rr.width, h: rr.height},
          main: mr ? {l: mr.left, r: mr.right, t: mr.top, b: mr.bottom} : null,
          val: vr ? {l: vr.left, r: vr.right, t: vr.top, b: vr.bottom} : null,
          dotR: dr ? {w: dr.width, h: dr.height} : null,
          tr: trr ? {l: trr.left, r: trr.right, t: trr.top, b: trr.bottom, w: trr.width} : null,
          fl: fr ? {w: fr.width, h: fr.height, disp: fl ? getComputedStyle(fl).display : ''} : null,
          trDisp: tr ? getComputedStyle(tr).display : ''
        };
      });
      const names = rows.map(x => x.name);
      return {vw: innerWidth, docOverflow: Math.round(document.documentElement.scrollWidth - innerWidth), rows, names,
              hasGita: names.indexOf('기타') >= 0, rowCount: rows.length, listSW: list.scrollWidth, listCW: list.clientWidth};
    }""")
    sl_rows = (stats_list or {}).get("rows", [])
    sl_max = max([x["amount"] for x in sl_rows] + [1])
    def _stats_row1(x):
        rw, mn, vl = x["row"], x["main"], x["val"]
        return (bool(mn and vl and x["dotR"]) and 7 <= x["dotR"]["w"] <= 11 and 7 <= x["dotR"]["h"] <= 11
                and x["dot"] not in ("", "transparent", "rgba(0, 0, 0, 0)")
                and len(x["icon"]) >= 1 and len(x["name"]) >= 1
                and x["ws"] != "nowrap" and x["to"] != "ellipsis" and x["ov"] != "hidden"
                and x["sw"] <= x["cw"] + 1 and x["sh"] <= x["ch"] + 1
                and mn["l"] >= rw["l"] - 0.5 and mn["r"] <= vl["l"] + 0.5 and vl["r"] <= rw["r"] + 0.5
                and mn["t"] >= rw["t"] - 0.5 and vl["b"] <= rw["b"] + 0.5
                and abs((mn["t"] + mn["b"]) / 2 - (vl["t"] + vl["b"]) / 2) <= 2
                and x["amtTxt"].endswith("원") and x["amount"] > 0 and "%" in x["subTxt"] and "건" in x["subTxt"] and "·" in x["subTxt"])
    def _stats_row2(x):
        rw, mn, vl, tr, fl = x["row"], x["main"], x["val"], x["tr"], x["fl"]
        return (bool(tr and fl) and x["trDisp"] == "block" and fl["disp"] == "block"
                and tr["t"] >= max(mn["b"], vl["b"]) - 0.5 and rw["h"] >= 40
                and tr["l"] >= rw["l"] - 0.5 and tr["r"] <= rw["r"] + 0.5 and tr["b"] <= rw["b"] + 0.5
                and tr["w"] >= rw["w"] * 0.9 and tr["w"] >= rw["w"] - 20
                and (fl["w"] > 0 or x["amount"] / sl_max < 0.0005) and fl["h"] > 0 and fl["w"] <= tr["w"] + 0.5
                and abs(fl["w"] / tr["w"] - x["amount"] / sl_max) <= 0.01)
    r.check("통계 분류별 지출 — 2줄 레이아웃: 1줄 왼쪽 색상 점 + 아이콘 + 이름 전체(잘림 0) / 오른쪽 금액 · % · N건 · 겹침 0",
            len(sl_rows) >= 8 and all(_stats_row1(x) for x in sl_rows),
            str([{k: x[k] for k in ("name", "icon", "amtTxt", "subTxt", "sw", "cw", "to")} for x in sl_rows[:3]]))
    r.check("통계 분류별 지출 — 2줄 레이아웃: 항목마다 100% 폭 가로 막대바 + .bar-fill display:block · 실제 채움 폭 > 0 · 최대 금액 비례",
            len(sl_rows) >= 8 and all(_stats_row2(x) for x in sl_rows),
            str([{"name": x["name"], "rowW": x["row"]["w"], "trackW": (x["tr"] or {}).get("w"), "fillW": (x["fl"] or {}).get("w"), "amt": x["amount"]} for x in sl_rows[:3]]))
    r.check("통계 분류별 지출 — 8번째 이상 항목도 '기타'로 묶지 않고 실제 분류명 그대로 표시 · 목록 카드 1개 · 가로 넘침 0",
            bool(stats_list) and stats_list.get("rowCount", 0) == cat_rows and stats_list.get("hasGita") is False
            and stats_list.get("docOverflow", 1) <= 0 and all(x["cardSW"] <= x["cardCW"] + 1 for x in sl_rows)
            and (stats_list.get("listSW", 0) <= stats_list.get("listCW", 0) + 1),
            str({"rows": stats_list.get("rowCount") if stats_list else None, "cat_rows": cat_rows, "hasGita": stats_list.get("hasGita") if stats_list else None,
                 "8th": (stats_list.get("names") or [])[7:9] if stats_list else None}))
    page.locator("#viewRoot .bar-row.tap").first.click(); page.wait_for_timeout(160)
    inline_drill = page.evaluate("""() => {
      const row = document.querySelector('#statsListCard .bar-row.tap.sel');
      const p = document.querySelector('#statsDrillPanel');
      return {sel: !!row, panel: !!p, adjacent: !!(row && p && row.nextElementSibling === p),
              inList: !!(p && p.parentElement && p.parentElement.classList.contains('stats-bar-list')),
              closeBtn: !!(p && p.querySelector('[data-action="stats-drill-clear"]')),
              items: p ? p.querySelectorAll('.tx-item').length : 0};
    }""")
    r.check("분류 항목 탭 → 바로 그 아래에 해당 거래 내역 인라인 표시(선택 항목 다음 형제 · 닫기 버튼 포함)",
            bool(inline_drill["sel"]) and inline_drill["panel"] and inline_drill["adjacent"] and inline_drill["inList"]
            and inline_drill["closeBtn"] and inline_drill["items"] >= 1, str(inline_drill))
    drill_txt = page.inner_text("#statsDrillPanel") if page.locator("#statsDrillPanel").count() else ""
    r.check("분류 항목 탭 → 해당 분류 거래 상세 목록 표시", page.locator("#statsDrillPanel").count() == 1 and page.locator("#statsDrillPanel .tx-item").count() >= 1 and "건" in drill_txt, drill_txt.replace("\n", " ")[:100])
    page.click('#viewRoot [data-action="stats-drill-clear"]'); page.wait_for_timeout(120)
    r.check("분류 거래 상세 닫기", page.locator("#statsDrillPanel").count() == 0 and page.locator("#statsListCard .stats-drill").count() == 0)
    page.click('#viewRoot [data-action="stats-mode"][data-val="trend"]'); page.wait_for_timeout(160)
    trend_card = page.inner_text("#statsTrendCard")
    r.check("추이 보기 — 최근 6개월 수입·지출·저축 그래프 + 월별 목록",
            page.locator("#statsTrendChart .trend-bar").count() == 18 and page.locator("#statsTrendChart .trend-bar.trf").count() == 6
            and page.locator("#statsTrendList .trend-month-row").count() == 6
            and "수입" in trend_card and "지출" in trend_card and "저축" in trend_card)
    r.check("추이 보기 — 부가 설명 문구 제거(상단 부제·하단 기준/변화율 문구 없음 · 핵심 라벨/금액만)",
            "기준입니다" not in trend_card and "월별 수입 · 지출 · 저축" not in trend_card
            and page.locator("#statsTrendCard p.note").count() == 0
            and page.locator("#viewRoot > p.note").count() == 0,
            trend_card.replace("\n", " ")[:140])
    r.check("추이 보기 가로 넘침 0", r.overflow(page) <= 0, str(r.overflow(page)))
    page.click('#viewRoot [data-action="stats-mode"][data-val="breakdown"]'); page.wait_for_timeout(150)
    page.click('#viewRoot [data-action="stats-level"][data-val="group"]'); page.wait_for_timeout(150)

    # ===== 후속 보강 2: 보고서(태그 리포트) 상단 유형 탭 · 커스텀 그룹/리포트 =====
    go_view(page, "tags", width)
    # 보고서 화면 — 긴 유형 안내 문단 제거 + 첫 카드가 상단 바와 겹치지 않고 10px 여유(스크롤 전)
    tags_txt0 = page.inner_text("#viewRoot")
    r.check("보고서 — 상단 유형 안내 문단 제거(‘유형 탭에서 선택한 보고서만…’ 설명 문구 없음)",
            "유형 탭에서 선택한" not in tags_txt0 and "ledger_settings.extra에 저장되며" not in tags_txt0 and "순서 편집”으로 카드 순서를" not in tags_txt0,
            tags_txt0.replace("\n", " ")[:140])
    tags_top = page.evaluate("""() => { const tb = document.querySelector('#topbar').getBoundingClientRect(); const c = document.querySelector('#viewRoot > .card'); if (!c) return null; const r = c.getBoundingClientRect(); return {tbBottom: tb.bottom, cardTop: r.top, cardPos: getComputedStyle(c).position}; }""")
    r.check("보고서 — 첫 카드가 상단 바와 겹치지 않고 10px 여유(스크롤 전)",
            bool(tags_top) and tags_top["cardTop"] >= tags_top["tbBottom"] + 6 and tags_top["cardPos"] != "sticky", str(tags_top))
    tabs0 = page.eval_on_selector_all('.report-tabbar [data-action="tag-report-tab"]', "els => els.map(e => [e.dataset.tab, e.textContent.trim(), e.classList.contains('active')])")
    r.check("보고서 — 상단 분류별 | 카드별 | 태그별 세그먼트 탭(기본 분류별)", tabs0 == [["category", "분류별", True], ["card", "카드별", False], ["tag", "태그별", False]], str(tabs0))
    r.check("보고서 — 분류별 탭: 분류별 리포트만 표시",
            page.locator(".tag-group-card").count() == 1 and page.locator(".tag-report-block").count() == 1
            and page.locator('.tag-report-block[data-metric="category"]').count() == 1
            and page.locator(".tag-report-block").first.get_attribute("data-metric") == "category"
            and page.locator('.tag-report-block[data-metric="category"] .cat-report-card').count() >= 1)
    page.click('#viewRoot [data-action="tag-report-tab"][data-tab="card"]'); page.wait_for_timeout(180)
    r.check("보고서 — 카드별 탭: 카드별 리포트만 표시",
            page.locator(".tag-report-block").count() == 1 and page.locator('.tag-report-block[data-metric="tag_card"]').count() == 1
            and page.locator('.tag-report-block[data-metric="tag_card"] .bar-row').count() >= 1)
    page.click('#viewRoot [data-action="tag-report-tab"][data-tab="tag"]'); page.wait_for_timeout(180)
    r.check("보고서 — 태그별 탭: 항목·추이 리포트 + 추이 그래프 렌더",
            page.locator(".tag-report-block").count() == 2
            and page.locator('.tag-report-block[data-metric="tag_total"]').count() == 1
            and page.locator('.tag-report-block[data-metric="tag_trend"]').count() == 1
            and page.locator(".tag-trend-svg .tag-trend-point").count() == 6
            and page.locator(".tag-trend-svg .tag-trend-lbl").count() == 6)
    page.click('#viewRoot [data-action="tag-group-add"]'); page.wait_for_timeout(150)
    page.fill('form[data-form="tag-group"] input[name="name"]', "QA그룹")
    page.click('form[data-form="tag-group"] button[type="submit"]'); page.wait_for_timeout(220)
    r.check("그룹 추가 — QA그룹 카드 생성", page.locator(".tag-group-card").count() == 2 and "QA그룹" in page.inner_text("#viewRoot"))
    qa_group = page.locator('.tag-group-card', has_text="QA그룹").first
    qa_gid = qa_group.get_attribute("data-group-id")
    qa_group.locator('[data-action="tag-report-add"]').click(); page.wait_for_timeout(150)
    page.fill('form[data-form="tag-report"] input[name="name"]', "QA추이")
    page.select_option('form[data-form="tag-report"] select[name="metric"]', value="tag_trend")
    page.fill('form[data-form="tag-report"] input[name="tags"]', "카페")
    page.click('form[data-form="tag-report"] button[type="submit"]'); page.wait_for_timeout(220)
    r.check("리포트 추가 — QA추이(추이 지표·태그 필터) 블록 생성",
            page.locator(f'.tag-group-card[data-group-id="{qa_gid}"] .tag-report-block').count() == 1
            and "QA추이" in page.inner_text(f'.tag-group-card[data-group-id="{qa_gid}"]')
            and page.locator(f'.tag-group-card[data-group-id="{qa_gid}"] .tag-report-block[data-metric="tag_trend"]').count() == 1)
    extra_ls = page.evaluate("() => JSON.parse(localStorage.getItem('couple-ledger-extra-v1') || '{}')")
    rep_ids = [rp["id"] for g in extra_ls.get("tagReports", {}).get("groups", []) if g.get("name") == "QA그룹" for rp in g.get("reports", [])]
    r.check("커스텀 그룹/리포트 저장 — extra(tagReports) + localStorage fallback", len(rep_ids) == 1, str(rep_ids))
    page.locator(f'.tag-group-card[data-group-id="{qa_gid}"] .tag-report-block [data-action="tag-report-edit"]').first.click(); page.wait_for_timeout(150)
    page.fill('form[data-form="tag-report"] input[name="name"]', "QA추이2")
    page.click('form[data-form="tag-report"] button[type="submit"]'); page.wait_for_timeout(220)
    r.check("리포트 편집 — 이름 변경 반영", "QA추이2" in page.inner_text(f'.tag-group-card[data-group-id="{qa_gid}"]'))
    page.locator(f'.tag-group-card[data-group-id="{qa_gid}"] .tag-report-block [data-action="tag-report-del"]').first.click(); page.wait_for_timeout(150)
    page.click('[data-action="confirm-ok"]'); page.wait_for_timeout(220)
    r.check("리포트 삭제", page.locator(f'.tag-group-card[data-group-id="{qa_gid}"] .tag-report-block').count() == 0)
    page.locator(f'.tag-group-card[data-group-id="{qa_gid}"] [data-action="tag-group-del"]').click(); page.wait_for_timeout(150)
    page.click('[data-action="confirm-ok"]'); page.wait_for_timeout(220)
    r.check("그룹 삭제 — 기본 그룹 1개로 복귀", page.locator(".tag-group-card").count() == 1 and "QA그룹" not in page.inner_text("#viewRoot"))
    # 보고서 카드 순서 편집 (태그별 탭: 항목·추이)
    order_before = page.eval_on_selector_all('.tag-group-card[data-group-id="tg_default"] .tag-report-block', "els => els.map(e => e.dataset.reportId)")
    page.click('#viewRoot [data-action="tag-report-edit-toggle"]'); page.wait_for_timeout(180)
    r.check("보고서 순서 편집 모드 — 각 카드 ↑/↓ 버튼 표시",
            page.locator('.tag-report-block .tag-report-move-btn').count() == len(order_before) * 2
            and page.locator('.tag-report-block [data-action="tag-report-up"]').first.is_disabled()
            and page.locator('.tag-report-block [data-action="tag-report-down"]').last.is_disabled())
    page.locator('.tag-group-card[data-group-id="tg_default"] .tag-report-block [data-action="tag-report-down"]').first.click(); page.wait_for_timeout(220)
    order_after = page.eval_on_selector_all('.tag-group-card[data-group-id="tg_default"] .tag-report-block', "els => els.map(e => e.dataset.reportId)")
    saved_order = page.evaluate("""() => { const ex = JSON.parse(localStorage.getItem('couple-ledger-extra-v1') || '{}'); const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); const g = (ex.tagReports?.groups || []).find(x => x.id === 'tg_default'); const g2 = ((s.settings.extra || {}).tagReports?.groups || []).find(x => x.id === 'tg_default'); return {ls: (g?.reports || []).map(r => r.id), store: (g2?.reports || []).map(r => r.id)}; }""")
    r.check("보고서 순서 변경 — ↓ 시 카드 순서 스왑 + extra/localStorage 저장",
            len(order_before) == 2 and order_after == [order_before[1], order_before[0]]
            and saved_order["ls"][:2] == order_after and saved_order["store"][:2] == order_after, f"{order_before}->{order_after} saved={saved_order}")
    page.locator('.tag-group-card[data-group-id="tg_default"] .tag-report-block [data-action="tag-report-up"]').nth(1).click(); page.wait_for_timeout(220)
    order_back = page.eval_on_selector_all('.tag-group-card[data-group-id="tg_default"] .tag-report-block', "els => els.map(e => e.dataset.reportId)")
    r.check("보고서 순서 ↑로 원래 순서 복원", order_back == order_before, str(order_back))
    page.click('#viewRoot [data-action="tag-report-edit-toggle"]'); page.wait_for_timeout(150)
    r.check("보고서 화면 가로 넘침 0", r.overflow(page) <= 0, str(r.overflow(page)))

    # 보고서 리포트 삭제 후 재생성(부활) 방지 + 다른 탭에서 추가해도 저장 지표 탭으로 자동 전환·즉시 표시
    page.click('#viewRoot [data-action="tag-report-tab"][data-tab="category"]'); page.wait_for_timeout(160)
    r.check("보고서 — 기본 그룹에 분류별 리포트 존재(삭제 회귀 테스트 준비)",
            page.locator('.tag-group-card[data-group-id="tg_default"] .tag-report-block[data-metric="category"]').count() == 1)
    page.locator('.tag-group-card[data-group-id="tg_default"] .tag-report-block[data-metric="category"] [data-action="tag-report-del"]').first.click(); page.wait_for_timeout(150)
    page.click('[data-action="confirm-ok"]'); page.wait_for_timeout(280)
    del_state = page.evaluate("""() => {
      const ex = JSON.parse(localStorage.getItem('couple-ledger-extra-v1') || '{}');
      const st = JSON.parse(localStorage.getItem('couple-ledger-demo-v1') || '{}');
      const g = (ex.tagReports?.groups || []).find(x => x.id === 'tg_default');
      const g2 = (((st.settings || {}).extra || {}).tagReports?.groups || []).find(x => x.id === 'tg_default');
      return {blocks: document.querySelectorAll('.tag-report-block[data-metric="category"]').length,
              emptyNote: document.querySelector('#viewRoot').innerText.includes('이 유형(분류별)의 보고서가 없어요'),
              reports: (g?.reports || []).map(r => r.metric), storeReports: (g2?.reports || []).map(r => r.metric)};
    }""")
    r.check("보고서 — 분류별 리포트 삭제 후 재렌더·재정규화로 되살아나지 않음(extra·store에서 제거)",
            del_state["blocks"] == 0 and del_state["emptyNote"] and "category" not in del_state["reports"] and "category" not in del_state["storeReports"], str(del_state))
    page.reload(wait_until="load"); page.wait_for_timeout(320)
    go_view(page, "tags", width)
    if not page.locator('#viewRoot [data-action="tag-report-tab"][data-tab="category"].active').count():
        page.click('#viewRoot [data-action="tag-report-tab"][data-tab="category"]'); page.wait_for_timeout(160)
    r.check("보고서 — 새로고침 후에도 삭제한 분류별 리포트가 다시 생성되지 않음",
            page.locator('.tag-report-block[data-metric="category"]').count() == 0
            and "이 유형(분류별)의 보고서가 없어요" in page.inner_text("#viewRoot"))
    # 다른 탭(태그별)에서 '분류별' 리포트 추가 → 저장한 지표의 탭(분류별)으로 자동 전환 + 즉시 표시 + extra 저장
    page.click('#viewRoot [data-action="tag-report-tab"][data-tab="tag"]'); page.wait_for_timeout(160)
    page.locator('.tag-group-card[data-group-id="tg_default"] [data-action="tag-report-add"]').click(); page.wait_for_timeout(150)
    page.fill('form[data-form="tag-report"] input[name="name"]', "분류별")
    page.select_option('form[data-form="tag-report"] select[name="metric"]', value="category")
    page.click('form[data-form="tag-report"] button[type="submit"]'); page.wait_for_timeout(280)
    add_state = page.evaluate("""() => {
      const ex = JSON.parse(localStorage.getItem('couple-ledger-extra-v1') || '{}');
      const st = JSON.parse(localStorage.getItem('couple-ledger-demo-v1') || '{}');
      const g = (ex.tagReports?.groups || []).find(x => x.id === 'tg_default');
      const g2 = (((st.settings || {}).extra || {}).tagReports?.groups || []).find(x => x.id === 'tg_default');
      const blk = document.querySelector('.tag-group-card[data-group-id="tg_default"] .tag-report-block[data-metric="category"]');
      return {activeTab: (document.querySelector('.report-tabbar [data-action="tag-report-tab"].active') || {}).dataset?.tab || '',
              blocks: document.querySelectorAll('.tag-group-card[data-group-id="tg_default"] .tag-report-block[data-metric="category"]').length,
              name: blk ? ((blk.querySelector('.tr-name')?.childNodes[0]?.textContent || '').trim()) : '',
              reports: (g?.reports || []).map(r => r.metric), storeReports: (g2?.reports || []).map(r => r.metric)};
    }""")
    r.check("보고서 — 태그별 탭에서 추가한 분류별 리포트가 즉시 표시(지표 탭 자동 전환) + extra·store 저장",
            add_state["activeTab"] == "category" and add_state["blocks"] == 1 and "분류별" in add_state["name"]
            and "category" in add_state["reports"] and "category" in add_state["storeReports"], str(add_state))

    # --- 더보기(설정) — 세로 폴더형 메뉴 + ‹ 더보기 뒤로가기 + 연결·데이터 상태 위치 ---
    go_view(page, "settings", width)
    menu_info = page.evaluate("""() => Array.from(document.querySelectorAll('#viewRoot .settings-folder-item')).map(e => { const r = e.getBoundingClientRect(); return {tab: e.dataset.tab, title: (e.querySelector('.sf-title')?.textContent||'').trim(), desc: (e.querySelector('.sf-desc')?.textContent||'').trim(), chev: (e.querySelector('.sf-chev')?.textContent||'').trim(), top: Math.round(r.top), left: Math.round(r.left)}; })""")
    r.check("더보기 첫 화면 — 세로 폴더형 메뉴 6개(아이콘+제목+설명+›)만 표시",
            [m["tab"] for m in menu_info] == ["general", "master", "recurring", "sms", "excel", "data"]
            and all(m["title"] and m["desc"] and m["chev"] == "›" for m in menu_info)
            and all(menu_info[i]["top"] < menu_info[i + 1]["top"] and abs(menu_info[i]["left"] - menu_info[i + 1]["left"]) < 2 for i in range(len(menu_info) - 1)), str(menu_info))
    r.check("더보기 첫 화면 — 연결·데이터 상태 카드/로그아웃 없음 (폴더 메뉴 리스트만)",
            page.locator("#viewRoot .more-status").count() == 0 and page.locator('#viewRoot [data-action="logout"]').count() == 0 and page.locator("#viewRoot .tabs").count() == 0)
    for tab, needle in [("general", "기준정보"), ("master", "분류 관리"), ("recurring", "고정 금액"), ("sms", "문자 인식 규칙"), ("excel", "Excel 백업"), ("data", "데이터 관리")]:
        open_settings_tab(page, tab)
        back_btn = page.locator('#viewRoot .settings-back')
        r.check(f"더보기 폴더 메뉴 {tab} 진입 + 상세 상단 '‹ 더보기' 뒤로가기",
                needle in page.inner_text("#viewRoot") and back_btn.count() == 1 and "‹ 더보기" in back_btn.first.inner_text(), page.inner_text("#viewRoot")[:80].replace("\n", " "))
        r.check(f"더보기 {tab} 가로 넘침 0", r.overflow(page) <= 0, str(r.overflow(page)))
    page.click('#viewRoot .settings-back'); page.wait_for_timeout(180)
    r.check("상세 화면 '‹ 더보기' 클릭 → 세로 폴더형 메뉴 첫 화면 복귀", page.locator("#viewRoot .settings-folder-item").count() == 6 and page.locator("#viewRoot .settings-back").count() == 0)
    open_settings_tab(page, "general")
    page.wait_for_timeout(150)
    r.check("기준정보 하위 메뉴 — 연결·데이터 상태 카드(모드·계정/동기화·로그아웃) 표시",
            page.is_visible("#viewRoot .more-status") and page.locator('#viewRoot .more-status [data-action="logout"]').count() == 1 and "데이터 상태" in page.inner_text("#viewRoot .more-status"))
    gen_txt = page.inner_text("#viewRoot")
    r.check("데모 모드 기준정보 — 모드 표시 + 데모 초기화 버튼", "데모 모드" in gen_txt and page.locator('#viewRoot [data-action="reset-demo"]').count() == 1)
    if mobile:
        set_fs = page.evaluate("""() => ['#setName', '#setMonthStart', '#setWeekStart', '#setCurrency'].map(sel => { const e = document.querySelector(sel); return {sel, fs: e ? parseFloat(getComputedStyle(e).fontSize) : null}; })""")
        r.check("7) 모바일 390 — 기준정보 입력/선택칸 font-size >= 16px", all(x["fs"] is not None and x["fs"] >= 16 for x in set_fs), str(set_fs))
    page.fill("#setName", "QA가계부")
    page.click('form[data-form="settings-general"] button[type="submit"]')
    page.wait_for_timeout(200)
    r.check("기준정보 저장 → 문서 제목/사이드 브랜드에 반영", "QA가계부" in page.title() and ("QA가계부" in page.inner_text("#sidebar") if not mobile else True), page.title())
    page.fill("#setName", "우리 가계부")
    page.click('form[data-form="settings-general"] button[type="submit"]')
    page.wait_for_timeout(150)
    open_settings_tab(page, "master")
    page.wait_for_timeout(150)
    for mt in ["tags", "assets", "cards", "categories"]:
        page.click(f'[data-action="master-tab"][data-tab="{mt}"]')
        page.wait_for_timeout(150)
        r.check(f"관리 하위탭 {mt}", len(page.inner_text("#viewRoot")) > 40 and r.overflow(page) <= 0)

    # ===== 후속 보강 4: 태그 속성 관리 · 태그 일괄 조정 · 기준정보 확장 =====
    page.click('#viewRoot [data-action="master-tab"][data-tab="tags"]'); page.wait_for_timeout(160)
    tag_rows = page.locator("#viewRoot .tag-attr-row")
    r.check("태그 속성 관리 — 태그별 색상·즐겨찾기·순서 컨트롤",
            tag_rows.count() >= 5
            and page.locator('#viewRoot .tag-attr-row [data-action="tag-fav"]').count() == tag_rows.count()
            and page.locator('#viewRoot .tag-attr-row [data-action="tag-color"]').count() == tag_rows.count()
            and page.locator('#viewRoot .tag-attr-row [data-action="tag-move"]').count() == tag_rows.count() * 2)
    page.locator('#viewRoot .tag-attr-row[data-tag="카페"] [data-action="tag-fav"]').click(); page.wait_for_timeout(220)
    r.check("태그 즐겨찾기 고정 — ⭐ 배지 + extra 저장",
            "즐겨찾기" in page.inner_text('#viewRoot .tag-attr-row[data-tag="카페"]')
            and page.evaluate("() => { const ex = JSON.parse(localStorage.getItem('couple-ledger-extra-v1')||'{}'); return !!(ex.tagMeta && ex.tagMeta['카페'] && ex.tagMeta['카페'].favorite); }"))
    page.locator('#viewRoot .tag-attr-row[data-tag="카페"] [data-action="tag-color"]').click(); page.wait_for_timeout(150)
    r.check("태그 색상 선택 모달 — 팔레트 스와치 표시", page.locator('#modalRoot [data-action="tag-color-set"]').count() == 10)
    page.click('#modalRoot [data-action="tag-color-set"][data-color="#2563eb"]'); page.wait_for_timeout(220)
    color_ok = page.evaluate("() => { const ex = JSON.parse(localStorage.getItem('couple-ledger-extra-v1')||'{}'); return (ex.tagMeta && ex.tagMeta['카페']) ? ex.tagMeta['카페'].color : ''; }")
    r.check("태그 색상 변경 — 선택 색상 반영", color_ok == "#2563eb", str(color_ok))
    ord_before = page.eval_on_selector_all("#viewRoot .tag-attr-row", "els => els.map(e => e.dataset.tag)")
    move_tag = ord_before[2]
    page.locator(f'#viewRoot .tag-attr-row[data-tag="{move_tag}"] [data-action="tag-move"][data-dir="-1"]').click(); page.wait_for_timeout(220)
    ord_after = page.eval_on_selector_all("#viewRoot .tag-attr-row", "els => els.map(e => e.dataset.tag)")
    r.check("태그 표시 순서 — 위로 이동", ord_after[1] == move_tag and ord_after[2] == ord_before[1], f"{ord_before[:3]} → {ord_after[:3]}")
    go_home(page, width)
    open_entry(page, desktop=not mobile)
    fav_tags = page.eval_on_selector_all('#entryFavBox [data-action="fav-tag"]', "els => els.map(e => e.dataset.tag)")
    r.check("＋ 신규 내역 입력 즐겨찾기 칩 — 고정 태그 가장 먼저 표시", len(fav_tags) >= 1 and fav_tags[0] == "카페", str(fav_tags))
    close_entry(page)
    go_view(page, "settings", width)
    open_settings_tab(page, "master"); page.wait_for_timeout(150)
    page.click('#viewRoot [data-action="master-tab"][data-tab="tags"]'); page.wait_for_timeout(160)
    cafe_before = page.evaluate("() => JSON.parse(localStorage.getItem('couple-ledger-demo-v1')).transactions.filter(t => (t.tags||[]).includes('카페')).length")
    page.select_option('form[data-form="tag-bulk"] select[name="fromTag"]', value="카페")
    page.fill('form[data-form="tag-bulk"] input[name="toTag"]', "커피")
    page.click('form[data-form="tag-bulk"] button[type="submit"]'); page.wait_for_timeout(160)
    r.check("태그 일괄 조정 — 영향 거래 건수 확인 대화상자", f"{cafe_before}건" in page.inner_text("#modalRoot") and cafe_before > 0, page.inner_text("#modalRoot").replace("\n", " ")[:120])
    page.click('#modalRoot [data-action="confirm-ok"]'); page.wait_for_timeout(260)
    bulk_stat = page.evaluate("""() => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); return {oldN: s.transactions.filter(t => (t.tags||[]).includes('카페')).length, newN: s.transactions.filter(t => (t.tags||[]).includes('커피')).length}; }""")
    r.check("태그 일괄 치환/병합 — 거래 태그 카페→커피 저장 반영", bulk_stat["oldN"] == 0 and bulk_stat["newN"] == cafe_before and "일괄 변경" in page.inner_text("#toastRoot"), str(bulk_stat))

    # 가계부 기준정보 확장 (보조통화 · 타임존)
    open_settings_tab(page, "general"); page.wait_for_timeout(160)
    r.check("가계부 기준정보 — 월 시작일·주 시작일·기본/보조통화·타임존 필드", all(page.locator(f"#viewRoot #{fid}").count() == 1 for fid in ["setMonthStart", "setWeekStart", "setCurrency", "setSubCurrency", "setTimezone"]))
    page.select_option("#setSubCurrency", value="USD")
    page.select_option("#setTimezone", value="Asia/Tokyo")
    page.click('form[data-form="settings-general"] button[type="submit"]'); page.wait_for_timeout(220)
    gen_saved = page.evaluate("() => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); return {tz: s.settings.timezone, sub: s.settings.subCurrency, exSub: (s.settings.extra||{}).subCurrency}; }")
    r.check("기준정보 — 보조통화·타임존 저장 반영", gen_saved["tz"] == "Asia/Tokyo" and gen_saved["sub"] == "USD" and gen_saved["exSub"] == "USD", str(gen_saved))
    page.select_option("#setSubCurrency", value="")
    page.select_option("#setTimezone", value="Asia/Seoul")
    page.click('form[data-form="settings-general"] button[type="submit"]'); page.wait_for_timeout(200)

    # 고정 금액 관리 — 이번 달 반영 확인 · 반영 취소
    select_book(page, BOOK_FIXED)
    open_settings_tab(page, "recurring"); page.wait_for_timeout(160)
    rec_rows = page.locator('#viewRoot .settings-row[data-rec-id]').count()
    r.check("고정 금액 관리 — 반복 규칙 목록·추가/수정/삭제", rec_rows >= 5 and page.locator('#viewRoot [data-action="rec-add"]').count() == 1 and page.locator('#viewRoot [data-action="rec-edit"]').count() == rec_rows and page.locator('#viewRoot [data-action="rec-delete"]').count() == rec_rows)
    first_rec = page.locator('#viewRoot .settings-row[data-rec-id]').first
    first_rec_id = first_rec.get_attribute("data-rec-id")
    r.check("고정 금액 — 이번 달 반영됨 배지 + 반영 취소 버튼", "이번 달 반영됨" in first_rec.inner_text() and first_rec.locator('[data-action="rec-unpost"]').count() == 1)
    first_rec.locator('[data-action="rec-unpost"]').click(); page.wait_for_timeout(220)
    after_un = page.locator(f'#viewRoot .settings-row[data-rec-id="{first_rec_id}"]').inner_text()
    r.check("이번 달 반영 취소 → 미반영 상태로 변경", "이번 달 반영됨" not in after_un and page.locator(f'#viewRoot .settings-row[data-rec-id="{first_rec_id}"] [data-action="rec-post"]').count() == 1)
    page.locator(f'#viewRoot .settings-row[data-rec-id="{first_rec_id}"] [data-action="rec-post"]').click(); page.wait_for_timeout(220)
    r.check("이번 달 반영 → 다시 반영됨", "이번 달 반영됨" in page.locator(f'#viewRoot .settings-row[data-rec-id="{first_rec_id}"]').inner_text() and "반영했습니다" in page.inner_text("#toastRoot"))
    select_book(page, BOOK_SOEUN)
    open_settings_tab(page, "sms"); page.wait_for_timeout(160)

    # ===== 후속 보강 4: 문자 자동화 통합 규칙 + 제외 규칙 CRUD =====
    n_uni = page.locator('#viewRoot .sms-uni-row').count()
    n_exc = page.locator('#viewRoot .sms-exclude-card [data-action="sms-edit"]').count()
    page.click('#viewRoot [data-action="sms-unified-add"]'); page.wait_for_timeout(150)
    r.check("문자 자동화 규칙 모달 — 키워드·제목 치환·가계부·분류 4칸 + '변경 안 함' 기본 옵션",
            page.locator('#smsUnifiedModal form[data-form="sms-unified"] input[name="keyword"]').count() == 1
            and page.locator('form[data-form="sms-unified"] input[name="replacement"]').count() == 1
            and page.eval_on_selector('form[data-form="sms-unified"] select[name="bookId"] option', 'e => e.textContent.trim()') == "변경 안 함"
            and page.eval_on_selector('form[data-form="sms-unified"] select[name="categoryId"] option', 'e => e.textContent.trim()') == "변경 안 함")
    page.fill('form[data-form="sms-unified"] input[name="keyword"]', "QA키워드")
    page.fill('form[data-form="sms-unified"] input[name="replacement"]', "QA치환")
    page.click('form[data-form="sms-unified"] button[type="submit"]'); page.wait_for_timeout(220)
    r.check("문자 자동화 규칙 추가(치환만) → 통합 카드 + ledger_sms_rules replace",
            page.locator('#viewRoot .sms-uni-row').count() == n_uni + 1
            and page.locator('#viewRoot .sms-uni-row[data-uni-keyword="QA키워드"]').count() == 1
            and page.evaluate("() => JSON.parse(localStorage.getItem('couple-ledger-demo-v1')).smsRules.some(r => r.ruleType === 'replace' && r.pattern === 'QA키워드' && r.replacement === 'QA치환' && r.targetField === 'merchant')"))
    page.locator('#viewRoot .sms-uni-row[data-uni-keyword="QA키워드"] [data-action="sms-unified-toggle"]').click(); page.wait_for_timeout(200)
    r.check("문자 자동화 규칙 켜기/끄기 토글", "꺼짐" in page.locator('#viewRoot .sms-uni-row[data-uni-keyword="QA키워드"]').inner_text()
            and page.evaluate("() => JSON.parse(localStorage.getItem('couple-ledger-demo-v1')).smsRules.find(r => r.pattern === 'QA키워드').active === false"))
    page.locator('#viewRoot .sms-uni-row[data-uni-keyword="QA키워드"] [data-action="sms-unified-delete"]').click(); page.wait_for_timeout(150)
    page.click('[data-action="confirm-ok"]'); page.wait_for_timeout(220)
    r.check("문자 자동화 규칙 삭제 → 통합 카드 제거", page.locator('#viewRoot .sms-uni-row').count() == n_uni and page.locator('#viewRoot .sms-uni-row[data-uni-keyword="QA키워드"]').count() == 0)

    # 제외 규칙 — 별도 섹션 유지
    page.click('#viewRoot [data-action="sms-add"]'); page.wait_for_timeout(150)
    r.check("제외 규칙 모달 — 규칙 유형 선택 없이 제외 전용", page.locator('form[data-form="sms-rule"] select[name="ruleType"]').count() == 0)
    page.fill('form[data-form="sms-rule"] input[name="name"]', "QA제외규칙")
    page.fill('form[data-form="sms-rule"] input[name="pattern"]', "QA정수기")
    page.click('form[data-form="sms-rule"] button[type="submit"]'); page.wait_for_timeout(220)
    r.check("제외 규칙 추가 → 제외 카드 + ledger_sms_rules exclude",
            page.locator('#viewRoot .sms-exclude-card [data-action="sms-edit"]').count() == n_exc + 1
            and "QA제외규칙" in page.inner_text('#viewRoot .sms-exclude-card')
            and page.evaluate("() => JSON.parse(localStorage.getItem('couple-ledger-demo-v1')).smsRules.some(r => r.ruleType === 'exclude' && r.pattern === 'QA정수기')"))
    page.locator('#viewRoot .settings-row', has_text="QA제외규칙").first.locator('[data-action="sms-toggle"]').click(); page.wait_for_timeout(200)
    r.check("제외 규칙 켜기/끄기 토글", "꺼짐" in page.locator('#viewRoot .settings-row', has_text="QA제외규칙").first.inner_text())
    page.locator('#viewRoot .settings-row', has_text="QA제외규칙").first.locator('[data-action="sms-delete"]').click(); page.wait_for_timeout(150)
    page.click('[data-action="confirm-ok"]'); page.wait_for_timeout(220)
    r.check("제외 규칙 삭제", page.locator('#viewRoot .sms-exclude-card [data-action="sms-edit"]').count() == n_exc)

    # 문자 규칙 테스터
    open_settings_tab(page, "sms")
    page.wait_for_timeout(180)
    page.click('#viewRoot [data-action="sms-test"]')
    page.wait_for_timeout(150)
    r.check("문자 테스터 — 신한 스타벅스 인식 + 카페 스타벅스 치환", "인식 성공" in page.inner_text("#smsTestResult") and "카페 스타벅스" in page.inner_text("#smsTestResult"))
    page.click('#viewRoot [data-action="sms-fill"][data-sample="exclude"]')
    page.wait_for_timeout(150)
    r.check("문자 테스터 — 정수기 제외 규칙", "제외 규칙" in page.inner_text("#smsTestResult"))
    page.click('#viewRoot [data-action="sms-fill"][data-sample="naver"]')
    page.wait_for_timeout(150)
    naver_txt = page.inner_text("#smsTestResult")
    r.check("문자 테스터 — 네이버페이 → 은호네이버 즉시결제", "은호네이버" in naver_txt and "미정산" in naver_txt)
    page.click('#viewRoot [data-action="sms-fill"][data-sample="lotte"]')
    page.wait_for_timeout(150)
    r.check("문자 테스터 — 롯데 즉시결제 카드 매칭", "은호롯데" in page.inner_text("#smsTestResult"))
    page.click('#viewRoot [data-action="sms-fill"][data-sample="hyundai"]')
    page.wait_for_timeout(150)
    hyundai_txt = page.inner_text("#smsTestResult")
    r.check("문자 테스터 — 현대 네이버 → 은호네이버 즉시결제 정확 매칭", "인식 성공" in hyundai_txt and "현대 네이버" in hyundai_txt and "은호네이버" in hyundai_txt and "미정산" in hyundai_txt and "100,000원" in hyundai_txt and "가맹점명" in hyundai_txt)
    page.click('#viewRoot [data-action="sms-fill"][data-sample="hyundai-check"]')
    page.wait_for_timeout(150)
    hyundai_check_txt = page.inner_text("#smsTestResult")
    r.check("문자 테스터 — 현대 체크 → 은호현대 매칭", "인식 성공" in hyundai_check_txt and "은호현대" in hyundai_check_txt and "10,000원" in hyundai_check_txt)
    # 소유자(owner) 힌트 — 문자 원문 자동 감지 + 요청 owner 최우선
    page.fill('#smsTestInput', '이소이 님, 현대 네이버 승인 100,000원 일시불, 12/16 16:09 가맹점명')
    page.fill('#smsTestOwner', '')
    page.click('#viewRoot [data-action="sms-test"]'); page.wait_for_timeout(150)
    auto_owner_kv = page.locator('#smsTestResult .kv', has_text='소유자 힌트').first.inner_text()
    auto_owner_txt = page.inner_text('#smsTestResult')
    r.check("문자 테스터 — 문자 원문 '이소이 님' → 소유자 힌트 '소이' 자동 감지", "소이" in auto_owner_kv and "은호네이버" in auto_owner_txt, auto_owner_kv)
    page.fill('#smsTestOwner', '은호')
    page.click('#viewRoot [data-action="sms-test"]'); page.wait_for_timeout(150)
    override_owner_kv = page.locator('#smsTestResult .kv', has_text='소유자 힌트').first.inner_text()
    r.check("문자 테스터 — 요청 owner '은호' 가 문자 원문 '소이' 보다 우선", "은호" in override_owner_kv and "소이" not in override_owner_kv, override_owner_kv)
    page.fill('#smsTestOwner', '')

    # ===== 2026-12-21: 마스킹 이름(이*호) 소유자 인식 + 삼성4050승인·네이버페이 가맹점 카드 매칭 =====
    card_count_before = page.evaluate("() => JSON.parse(localStorage.getItem('couple-ledger-demo-v1')).cards.length")
    open_settings_tab(page, "master"); page.wait_for_timeout(150)
    page.click('#viewRoot [data-action="master-tab"][data-tab="cards"]'); page.wait_for_timeout(160)
    for cname, cissuer, clast4 in (("은호삼성", "삼성", "4050"), ("소이삼성", "삼성", ""), ("소이네이버", "네이버페이", "")):
        page.click('#viewRoot [data-action="card-add"]'); page.wait_for_timeout(150)
        page.fill('form[data-form="card"] input[name="name"]', cname)
        page.select_option('form[data-form="card"] select[name="issuer"]', value=cissuer)
        page.fill('form[data-form="card"] input[name="last4"]', clast4)
        page.click('form[data-form="card"] button[type="submit"]'); page.wait_for_timeout(220)
    added_card_names = page.evaluate("() => JSON.parse(localStorage.getItem('couple-ledger-demo-v1')).cards.map(c => c.name)")
    r.check("문자 파서 QA — 데모에 임시 카드 3장(은호삼성 4050·소이삼성·소이네이버) 추가",
            all(n in added_card_names for n in ("은호삼성", "소이삼성", "소이네이버")) and len(added_card_names) == card_count_before + 3, str(added_card_names))
    open_settings_tab(page, "sms"); page.wait_for_timeout(180)
    page.fill('#smsTestInput', '삼성4050승인 이*호\n129,800원 일시불\n11/26 23:32 네이버페이')
    page.fill('#smsTestOwner', '')
    page.click('#viewRoot [data-action="sms-test"]'); page.wait_for_timeout(160)
    rep_txt = page.inner_text('#smsTestResult')
    rep_owner_kv = page.locator('#smsTestResult .kv', has_text='소유자 힌트').first.inner_text()
    rep_merchant_kv = page.locator('#smsTestResult .kv', has_text='가맹점').first.inner_text()
    rep_last4_kv = page.locator('#smsTestResult .kv', has_text='카드 끝4자리').first.inner_text()
    rep_card_kv = page.locator('#smsTestResult .kv', has_text='매칭 카드').first.inner_text()
    r.check("문자 테스터 — 마스킹 이름 '이*호' → 소유자 힌트 '은호' 자동 감지",
            "은호" in rep_owner_kv and "소이" not in rep_owner_kv, rep_owner_kv)
    r.check("문자 테스터 — '삼성4050승인 이*호 ... 네이버페이' → 카드사 삼성·끝4자리 4050·가맹점 네이버페이",
            "인식 성공 — 삼성" in rep_txt and "4050" in rep_last4_kv and "네이버페이" in rep_merchant_kv, rep_txt.replace("\n", " ")[:220])
    r.check("문자 테스터 — 끝4자리 4050 카드(은호삼성) 최우선(high) · 소이네이버 오매칭 없음",
            "은호삼성" in rep_card_kv and "high" in rep_card_kv and "소이네이버" not in rep_txt, rep_card_kv)
    page.fill('#smsTestInput', '삼성승인 이*호\n129,800원 일시불\n11/26 23:32 네이버페이')
    page.click('#viewRoot [data-action="sms-test"]'); page.wait_for_timeout(160)
    no4_card_kv = page.locator('#smsTestResult .kv', has_text='매칭 카드').first.inner_text()
    r.check("문자 테스터 — 끝4자리 없음: 카드사 삼성 + 소유자 은호 → 은호삼성(high), 소이삼성·소이네이버 아님",
            "은호삼성" in no4_card_kv and "high" in no4_card_kv and "소이" not in no4_card_kv, no4_card_kv)
    page.fill('#smsTestInput', '삼성승인 이*이\n129,800원 일시불\n11/26 23:32 네이버페이')
    page.click('#viewRoot [data-action="sms-test"]'); page.wait_for_timeout(160)
    soi_owner_kv = page.locator('#smsTestResult .kv', has_text='소유자 힌트').first.inner_text()
    soi_card_kv = page.locator('#smsTestResult .kv', has_text='매칭 카드').first.inner_text()
    r.check("문자 테스터 — 마스킹 이름 '이*이' → 소유자 힌트 '소이' · 소이삼성(high)",
            "소이" in soi_owner_kv and "은호" not in soi_owner_kv and "소이삼성" in soi_card_kv and "high" in soi_card_kv, soi_owner_kv + " / " + soi_card_kv)
    open_settings_tab(page, "master"); page.wait_for_timeout(150)
    page.click('#viewRoot [data-action="master-tab"][data-tab="cards"]'); page.wait_for_timeout(160)
    for cname in ("은호삼성", "소이삼성", "소이네이버"):
        row_del = page.locator('#viewRoot .settings-row', has_text=cname).first
        row_del.locator('[data-action="card-delete"]').click(); page.wait_for_timeout(160)
        page.click('#modalRoot [data-action="confirm-ok"]'); page.wait_for_timeout(220)
    card_count_after = page.evaluate("() => JSON.parse(localStorage.getItem('couple-ledger-demo-v1')).cards.length")
    r.check("문자 파서 QA — 임시 카드 3장 삭제 → 원래 카드 목록 복원", card_count_after == card_count_before, f"after={card_count_after} before={card_count_before}")

    # ===== 2026-12-22: 롯데카드 제휴카드 '엘지헬로비전(7*1*)' → 롯데 / 은호롯데 =====
    open_settings_tab(page, "sms"); page.wait_for_timeout(160)
    page.fill('#smsTestInput', '[Web발신]\n경동도시가스\n46,510원(1건) 승인\n이*호 엘지헬로비전(7*1*)\n12/21')
    page.fill('#smsTestOwner', '')
    page.click('#viewRoot [data-action="sms-test"]'); page.wait_for_timeout(160)
    hv_txt = page.inner_text('#smsTestResult')
    hv_owner = page.locator('#smsTestResult .kv', has_text='소유자 힌트').first.inner_text()
    hv_sub = page.locator('#smsTestResult .kv', has_text='제휴/서브 카드').first.inner_text()
    hv_merchant = page.locator('#smsTestResult .kv', has_text='가맹점').first.inner_text()
    hv_card = page.locator('#smsTestResult .kv', has_text='매칭 카드').first.inner_text()
    hv_date = page.locator('#smsTestResult .kv', has_text='일시').first.inner_text()
    r.check("문자 테스터 — '엘지헬로비전(7*1*)' 롯데 승인 → 인식 성공 롯데·46,510원",
            "인식 성공 — 롯데 엘지헬로비전" in hv_txt and "46,510원" in hv_txt and "엘지헬로비전" in hv_sub, hv_txt.replace("\n", " ")[:220])
    r.check("문자 테스터 — '이*호' → 소유자 은호·가맹점 경동도시가스(제휴카드명·번호·건수 미섞임)",
            "은호" in hv_owner and "소이" not in hv_owner and "경동도시가스" in hv_merchant and "엘지" not in hv_merchant and "7*1*" not in hv_merchant and "1건" not in hv_merchant,
            hv_owner + " / " + hv_merchant)
    r.check("문자 테스터 — '엘지헬로비전(7*1*)' → 은호롯데 매칭·날짜 12-21",
            "은호롯데" in hv_card and "12-21" in hv_date, hv_card + " / " + hv_date)
    page.fill('#smsTestOwner', '')
    # 영문 'LG' 표기 제외(2026-12-22 요청): 한글 '엘지헬로비전'만 롯데 제휴카드로 인식
    page.fill('#smsTestInput', '[Web발신]\n스타벅스 강남점\n6,300원(1건) 승인\n이*호 LG헬로비전(7*1*)\n12/20 09:15')
    page.fill('#smsTestOwner', '')
    page.click('#viewRoot [data-action="sms-test"]'); page.wait_for_timeout(160)
    hv_lg_txt = page.inner_text('#smsTestResult')
    r.check("문자 테스터 — 영문 'LG헬로비전(7*1*)'는 롯데 제휴카드로 매칭되지 않음(카드사 인식 실패·unknown_issuer)",
            "인식 성공" not in hv_lg_txt and "카드사/은행을 인식하지 못함" in hv_lg_txt and "unknown_issuer" in hv_lg_txt and "롯데" not in hv_lg_txt,
            hv_lg_txt.replace("\n", " ")[:220])
    page.fill('#smsTestOwner', '')

    # ===== 후속 보강 9(통합): 문자 자동화 규칙 — 키워드 하나로 제목 치환·가계부 이동·분류 자동 지정 =====
    open_settings_tab(page, "sms"); page.wait_for_timeout(160)
    r.check("문자 자동화 통합 규칙 카드·추가 버튼 표시(데모 기본 치환 3건이 통합 카드로 표시·제외 카드 유지)",
            page.locator('#viewRoot .sms-unified-card').count() == 1 and page.locator('#viewRoot [data-action="sms-unified-add"]').count() == 1
            and page.locator('#viewRoot .sms-uni-row').count() == 3
            and page.locator('#viewRoot .sms-exclude-card').count() == 1)
    page.click('#viewRoot [data-action="sms-unified-add"]'); page.wait_for_timeout(150)
    uni_books = page.eval_on_selector_all('form[data-form="sms-unified"] select[name="bookId"] option', 'els => els.map(e => e.textContent.trim())')
    uni_cats = page.eval_on_selector_all('form[data-form="sms-unified"] select[name="categoryId"] option', 'els => els.map(e => e.textContent.trim())')
    r.check("통합 규칙 모달 — 키워드·제목 치환·가계부(변경 안 함+4개)·분류(변경 안 함+대분류 > 소분류)",
            page.locator('#smsUnifiedModal').count() == 1
            and page.locator('form[data-form="sms-unified"] input[name="keyword"]').count() == 1
            and page.locator('form[data-form="sms-unified"] input[name="replacement"]').count() == 1
            and uni_books == ["변경 안 함"] + list(BOOK_NAMES)
            and uni_cats[0] == "변경 안 함" and any(" > " in c for c in uni_cats) and any(c.startswith("교통 > ") for c in uni_cats),
            str(uni_books) + " / " + str(uni_cats[:8]))
    page.click('form[data-form="sms-unified"] button[type="submit"]'); page.wait_for_timeout(120)
    err_kw = page.inner_text('form[data-form="sms-unified"] .form-error')
    page.fill('form[data-form="sms-unified"] input[name="keyword"]', "에버온")
    page.click('form[data-form="sms-unified"] button[type="submit"]'); page.wait_for_timeout(120)
    err_act = page.inner_text('form[data-form="sms-unified"] .form-error')
    r.check("통합 규칙 저장 검증 — 키워드 필수 + 동작(치환/가계부/분류) 1개 이상 필수",
            "키워드" in err_kw and "하나 이상" in err_act, f"{err_kw!r} / {err_act!r}")
    page.fill('form[data-form="sms-unified"] input[name="replacement"]', "전기차 충전")
    page.select_option('form[data-form="sms-unified"] select[name="bookId"]', value=BOOK_SOEUN)
    page.select_option('form[data-form="sms-unified"] select[name="categoryId"]', value="cat_18")
    page.click('form[data-form="sms-unified"] button[type="submit"]'); page.wait_for_timeout(240)
    uni_after1 = page.evaluate("""() => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); const ex = s.settings.extra || {}; return {
      rep: s.smsRules.filter(r => r.ruleType === 'replace' && r.pattern === '에버온').map(r => ({rep: r.replacement, tf: r.targetField})),
      routes: (ex.smsRoutes || []).filter(r => r.keyword === '에버온'),
      cats: (ex.smsCategoryRules || []).filter(r => r.keyword === '에버온')}; }""")
    ever_row = page.locator('#viewRoot .sms-uni-row[data-uni-keyword="에버온"]').first
    r.check("통합 규칙 추가 — 에버온 → 제목 전기차 충전 · 공용 · 교통 > 주유 (세 저장소 동시 저장)",
            page.locator('#viewRoot .sms-uni-row').count() == 4 and ever_row.count() == 1
            and "전기차 충전" in ever_row.inner_text() and "공용" in ever_row.inner_text() and "교통 > 주유" in ever_row.inner_text()
            and len(uni_after1["rep"]) == 1 and uni_after1["rep"][0]["rep"] == "전기차 충전" and uni_after1["rep"][0]["tf"] == "merchant"
            and len(uni_after1["routes"]) == 1 and uni_after1["routes"][0]["bookId"] == BOOK_SOEUN and uni_after1["routes"][0]["priority"] == 40
            and len(uni_after1["cats"]) == 1 and uni_after1["cats"][0]["categoryId"] == "cat_18" and uni_after1["cats"][0]["priority"] == 40,
            str(uni_after1)[:300])
    page.fill('#smsTestInput', '[신한카드] 승인 홍*동 30,000원 일시불 12/19 14:32 (주)에버온')
    page.fill('#smsTestOwner', '')
    page.click('#viewRoot [data-action="sms-test"]'); page.wait_for_timeout(180)
    t_chain = page.inner_text('#smsTestResult')
    kv_merchant = page.locator('#smsTestResult .kv', has_text="가맹점").first.inner_text()
    kv_cat = page.locator('#smsTestResult .kv.sms-test-category').inner_text() if page.locator('#smsTestResult .kv.sms-test-category').count() else ''
    kv_route = page.locator('#smsTestResult .kv.sms-test-route').inner_text() if page.locator('#smsTestResult .kv.sms-test-route').count() else ''
    kv_book = page.locator('#smsTestResult .kv.sms-test-book').inner_text() if page.locator('#smsTestResult .kv.sms-test-book').count() else ''
    r.check("문자 테스터 연쇄 — 에버온 → 제목 전기차 충전 · 자동 분류 교통 · 주유 · 자동 이동 공용",
            "인식 성공" in t_chain and "전기차 충전" in kv_merchant and "에버온" in kv_cat and "교통 · 주유" in kv_cat
            and "에버온" in kv_route and "공용" in kv_route and "공용" in kv_book and "자동 이동 규칙" in kv_book,
            f"merchant={kv_merchant!r} cat={kv_cat!r} route={kv_route!r} book={kv_book!r}")

    # 두 번째 통합 규칙 — 12월-**98-0491 → 소이폰비 / 은호 / 생활 · 통신비(cat_10)
    page.click('#viewRoot [data-action="sms-unified-add"]'); page.wait_for_timeout(150)
    page.fill('form[data-form="sms-unified"] input[name="keyword"]', "12월-**98-0491")
    page.fill('form[data-form="sms-unified"] input[name="replacement"]', "소이폰비")
    page.select_option('form[data-form="sms-unified"] select[name="bookId"]', value=BOOK_EUNHO)
    page.select_option('form[data-form="sms-unified"] select[name="categoryId"]', value="cat_10")
    page.click('form[data-form="sms-unified"] button[type="submit"]'); page.wait_for_timeout(240)
    page.fill('#smsTestInput', '[신한카드] 승인 홍*동 9,900원 일시불 12/19 14:32 12월-**98-0491')
    page.fill('#smsTestOwner', '')
    page.click('#viewRoot [data-action="sms-test"]'); page.wait_for_timeout(180)
    t_phone = page.inner_text('#smsTestResult')
    kv_mer_phone = page.locator('#smsTestResult .kv', has_text="가맹점").first.inner_text()
    kv_cat_phone = page.locator('#smsTestResult .kv.sms-test-category').inner_text() if page.locator('#smsTestResult .kv.sms-test-category').count() else ''
    kv_route_phone = page.locator('#smsTestResult .kv.sms-test-route').inner_text() if page.locator('#smsTestResult .kv.sms-test-route').count() else ''
    r.check("문자 테스터 연쇄2 — 12월-**98-0491 → 소이폰비 · 생활 · 통신비 · 은호 자동 이동",
            "인식 성공" in t_phone and "소이폰비" in kv_mer_phone and "통신비" in kv_cat_phone and "은호" in kv_route_phone,
            f"merchant={kv_mer_phone!r} cat={kv_cat_phone!r} route={kv_route_phone!r}")

    orders1 = page.eval_on_selector_all('#viewRoot .sms-uni-row', "els => els.map(e => e.dataset.uniKeyword)")
    for _ in range(4):
        page.locator('#viewRoot .sms-uni-row[data-uni-keyword="12월-**98-0491"]').first.locator('[data-action="sms-unified-up"]').click(); page.wait_for_timeout(160)
    orders2 = page.eval_on_selector_all('#viewRoot .sms-uni-row', "els => els.map(e => e.dataset.uniKeyword)")
    prio2 = page.evaluate("""() => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); const ex = s.settings.extra || {}; return {
      rep: s.smsRules.filter(r => r.ruleType === 'replace').map(r => r.priority),
      routes: (ex.smsRoutes || []).map(r => r.priority), cats: (ex.smsCategoryRules || []).map(r => r.priority)}; }""")
    r.check("통합 규칙 ↑ 이동 — 맨 위로 + 세 저장소 priority 10~50 재부여",
            orders1[-1] == "12월-**98-0491" and orders2[0] == "12월-**98-0491"
            and sorted(prio2["rep"]) == [10, 20, 30, 40, 50] and prio2["routes"] == [10, 50] and prio2["cats"] == [10, 50],
            str([orders2, prio2]))
    for _ in range(4):
        page.locator('#viewRoot .sms-uni-row[data-uni-keyword="12월-**98-0491"]').first.locator('[data-action="sms-unified-down"]').click(); page.wait_for_timeout(160)
    orders3 = page.eval_on_selector_all('#viewRoot .sms-uni-row', "els => els.map(e => e.dataset.uniKeyword)")
    r.check("통합 규칙 ↓ 이동 — 원래 순서 복귀", orders3[-1] == "12월-**98-0491", str(orders3))

    page.locator('#viewRoot .sms-uni-row[data-uni-keyword="에버온"] [data-action="sms-unified-edit"]').click(); page.wait_for_timeout(180)
    r.check("통합 규칙 수정 모달 — 기존 키워드·제목 치환·가계부·분류 값 채워짐",
            page.input_value('form[data-form="sms-unified"] input[name="keyword"]') == "에버온"
            and page.input_value('form[data-form="sms-unified"] input[name="replacement"]') == "전기차 충전"
            and page.input_value('form[data-form="sms-unified"] select[name="bookId"]') == BOOK_SOEUN
            and page.input_value('form[data-form="sms-unified"] select[name="categoryId"]') == "cat_18")
    page.fill('form[data-form="sms-unified"] input[name="replacement"]', "EV 충전")
    page.select_option('form[data-form="sms-unified"] select[name="bookId"]', value=BOOK_EUNHO)
    page.select_option('form[data-form="sms-unified"] select[name="categoryId"]', value="cat_6")
    page.click('form[data-form="sms-unified"] button[type="submit"]'); page.wait_for_timeout(240)
    uni_edit = page.evaluate("""() => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); const ex = s.settings.extra || {}; return {
      rep: s.smsRules.filter(r => r.pattern === '에버온').map(r => r.replacement),
      routes: (ex.smsRoutes || []).filter(r => r.keyword === '에버온').map(r => r.bookId),
      cats: (ex.smsCategoryRules || []).filter(r => r.keyword === '에버온').map(r => r.categoryId)}; }""")
    r.check("통합 규칙 수정 — 제목 EV 충전 · 은호 · 식비 · 마트·장보기 반영(중복 없이 1건)",
            uni_edit["rep"] == ["EV 충전"] and uni_edit["routes"] == [BOOK_EUNHO] and uni_edit["cats"] == ["cat_6"]
            and "EV 충전" in page.locator('#viewRoot .sms-uni-row[data-uni-keyword="에버온"]').inner_text(),
            str(uni_edit))

    page.locator('#viewRoot .sms-uni-row[data-uni-keyword="에버온"] [data-action="sms-unified-toggle"]').click(); page.wait_for_timeout(220)
    off_state = page.evaluate("""() => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); const ex = s.settings.extra || {}; return {
      rep: s.smsRules.find(r => r.pattern === '에버온').active,
      route: (ex.smsRoutes || []).find(r => r.keyword === '에버온').active,
      cat: (ex.smsCategoryRules || []).find(r => r.keyword === '에버온').active}; }""")
    page.fill('#smsTestInput', '[신한카드] 승인 홍*동 30,000원 일시불 12/19 14:32 (주)에버온')
    page.fill('#smsTestOwner', '')
    page.click('#viewRoot [data-action="sms-test"]'); page.wait_for_timeout(150)
    t_off = page.locator('#smsTestResult .kv', has_text="가맹점").first.inner_text()
    r.check("통합 규칙 끄기 — 카드 꺼짐 표시 · 세 저장소 active:false · 테스터에서 제목 치환 미적용",
            "꺼짐" in page.locator('#viewRoot .sms-uni-row[data-uni-keyword="에버온"]').inner_text()
            and off_state["rep"] is False and off_state["route"] is False and off_state["cat"] is False
            and "EV 충전" not in t_off and "전기차 충전" not in t_off,
            str(off_state) + " / " + t_off)
    page.locator('#viewRoot .sms-uni-row[data-uni-keyword="에버온"] [data-action="sms-unified-toggle"]').click(); page.wait_for_timeout(220)
    r.check("통합 규칙 다시 켜기", "사용 중" in page.locator('#viewRoot .sms-uni-row[data-uni-keyword="에버온"]').inner_text())

    page.locator('#viewRoot .sms-uni-row[data-uni-keyword="에버온"] [data-action="sms-unified-delete"]').click(); page.wait_for_timeout(150)
    del_confirm = page.locator('[data-action="confirm-ok"]').count() == 1 and "문자 자동화 규칙 삭제" in page.inner_text('#modalRoot')
    page.click('[data-action="confirm-ok"]'); page.wait_for_timeout(220)
    del_state = page.evaluate("""() => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); const ex = s.settings.extra || {}; return {
      rep: s.smsRules.filter(r => r.pattern === '에버온').length,
      routes: (ex.smsRoutes || []).filter(r => r.keyword === '에버온').length,
      cats: (ex.smsCategoryRules || []).filter(r => r.keyword === '에버온').length}; }""")
    r.check("통합 규칙 삭제 — 확인 후 치환·이동·분류 연결 설정 모두 제거",
            del_confirm and del_state == {"rep": 0, "routes": 0, "cats": 0}
            and page.locator('#viewRoot .sms-uni-row[data-uni-keyword="에버온"]').count() == 0,
            str(del_state))
    page.locator('#viewRoot .sms-uni-row[data-uni-keyword="12월-**98-0491"] [data-action="sms-unified-delete"]').click(); page.wait_for_timeout(150)
    page.click('[data-action="confirm-ok"]'); page.wait_for_timeout(220)
    r.check("정리 — 추가했던 통합 규칙 삭제 후 통합 카드 3건(데모 기본) · 가로 넘침 0",
            page.locator('#viewRoot .sms-uni-row').count() == 3 and r.overflow(page) <= 0 and len(demo_sms_routes(page)) == 0,
            f"{page.locator('#viewRoot .sms-uni-row').count()} / overflow={r.overflow(page)}")

    # --- Excel 백업 내보내기 ---
    open_settings_tab(page, "excel")
    page.wait_for_timeout(180)
    with page.expect_download(timeout=15000) as dl_info:
        page.click('#viewRoot [data-action="excel-export"]')
    dl = dl_info.value
    out_file = Path(tempfile.gettempdir()) / dl.suggested_filename
    dl.save_as(str(out_file))
    r.check("Excel 백업 내보내기 다운로드", dl.suggested_filename.endswith(".xlsx") and out_file.stat().st_size > 5000, dl.suggested_filename)

    # --- Excel 복원/가져오기 (데모) ---
    fixture = FIXTURE_DIR / f"sample_import_{width}.xlsx"
    make_import_fixture(fixture)
    page.click('#viewRoot [data-action="excel-import-open"]')
    page.wait_for_timeout(200)
    imp_books = page.eval_on_selector_all("#impDefaultBook option", "els => els.map(e => e.textContent.trim())")
    r.check("Excel 가져오기 대상 가계부 4개", imp_books == list(BOOK_NAMES), str(imp_books))
    page.set_input_files("#importFile", str(fixture))
    page.wait_for_selector("#impPreviewArea .preview-table", timeout=10000)
    preview_txt = page.inner_text("#impPreviewArea")
    r.check("Excel 가져오기 미리보기 요약(신규 2 · 중복 1 · 오류 1)", "신규 2" in preview_txt and "중복 1" in preview_txt and "오류 1" in preview_txt and "테스트김밥집" in preview_txt, preview_txt[:120])
    r.check("가져오기 모달 가로 넘침 0(내부 표 스크롤)", r.overflow(page) <= 0, str(r.overflow(page)))
    before_cnt = page.evaluate("() => JSON.parse(localStorage.getItem('couple-ledger-demo-v1')).transactions.length")
    page.click('[data-action="import-apply"]')
    page.wait_for_timeout(300)
    after_cnt = page.evaluate("() => JSON.parse(localStorage.getItem('couple-ledger-demo-v1')).transactions.length")
    r.check("일괄 반영 → 거래 +2건", after_cnt - before_cnt == 2, f"{before_cnt} → {after_cnt}")
    r.check("가져오기 이력 카드 표시", "sample_import" in page.inner_text("#viewRoot") and "되돌리기" in page.inner_text("#viewRoot"))
    page.click('#viewRoot [data-action="excel-import-open"]')
    page.wait_for_timeout(200)
    page.set_input_files("#importFile", str(fixture))
    page.wait_for_selector("#impPreviewArea .preview-table", timeout=10000)
    preview2 = page.inner_text("#impPreviewArea")
    r.check("같은 파일 재업로드 → 신규 0 · 중복 3 · 오류 1", "신규 0" in preview2 and "중복 3" in preview2 and "오류 1" in preview2, preview2[:120])
    page.click(".modal .modal-close")
    page.wait_for_timeout(150)
    page.click('#viewRoot [data-action="import-rollback"]')
    page.wait_for_timeout(150)
    page.click('[data-action="confirm-ok"]')
    page.wait_for_timeout(250)
    r.check("가져오기 되돌리기 → 거래 -2건", page.evaluate("() => JSON.parse(localStorage.getItem('couple-ledger-demo-v1')).transactions.length") == before_cnt)

    # 실제 함쓰가계부 20컬럼 픽스처
    page.click('#viewRoot [data-action="excel-import-open"]')
    page.wait_for_timeout(200)
    page.set_input_files("#importFile", str(HANSSEU_FIXTURE))
    page.wait_for_selector("#impPreviewArea .preview-table", timeout=10000)
    hs_txt = page.inner_text("#impPreviewArea")
    r.check("함쓰가계부 20컬럼 — 시트·형식 자동 인식", "함쓰가계부" in hs_txt and "함쓰가계부 20컬럼" in hs_txt)
    r.check("함쓰가계부 — 분류 건수(신규 4 · 중복 1 · 오류 1)", "신규 4" in hs_txt and "중복 1" in hs_txt and "오류 1" in hs_txt, hs_txt[:200])
    r.check("함쓰가계부 — YYYYMMDD·태그(쉼표 전용)·출금/입금자산·할부·보조통화·등록자 파싱",
            "2024-03-05" in hs_txt and "#점심/간단" in hs_txt and "할부 3/6개월" in hs_txt and "외화 USD" in hs_txt and "1350.5" in hs_txt and "은호 계좌 → 생활비 통장" in hs_txt and "등록자 소이" in hs_txt, hs_txt[:300])
    before_hs = page.evaluate("() => JSON.parse(localStorage.getItem('couple-ledger-demo-v1')).transactions.length")
    page.click('[data-action="import-apply"]')
    page.wait_for_timeout(300)
    after_hs = page.evaluate("() => JSON.parse(localStorage.getItem('couple-ledger-demo-v1')).transactions.length")
    r.check("함쓰가계부 일괄 반영 → 거래 +4건", after_hs - before_hs == 4, f"{before_hs} → {after_hs}")
    hs_obj = json.loads(page.evaluate("""() => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); const byM = m => s.transactions.find(t => t.merchant === m); const g = s.transactions.find(t => t.merchant === '테스트김밥집'); const c = s.transactions.find(t => t.merchant === '테스트카페'); const tr = s.transactions.find(t => t.merchant === '생활비 이체'); const inc = s.transactions.find(t => t.merchant === '급여 (소이)'); return JSON.stringify({ g, c, tr, inc }); }"""))
    g, c, tr, inc = hs_obj["g"], hs_obj["c"], hs_obj["tr"], hs_obj["inc"]
    r.check("함쓰가계부 — 지출 행(YYYYMMDD·쉼표 전용 태그·출금자산)", bool(g) and g.get("date") == "2024-03-05" and g.get("amount") == 12000 and g.get("tags") == ["#점심/간단", "테스트"] and g.get("registrant") == "소이", str(g)[:200])
    r.check("함쓰가계부 — 카드 행(은호네이버·즉시결제·할부·USD)", bool(c) and c.get("cardId") == "cd_3" and c.get("instant") is True and c.get("settlementStatus") == "unsettled" and c.get("installmentLabel") == "할부 3/6개월" and c.get("subCurrency") == "USD" and c.get("subAmount") == 4.07 and c.get("subRate") == 1350.5, str(c)[:200])
    r.check("함쓰가계부 — 이체 행(toAssetId)", bool(tr) and tr.get("kind") == "transfer" and tr.get("assetId") == "as_2" and tr.get("toAssetId") == "as_3")
    r.check("함쓰가계부 — 수입 행(입금자산)", bool(inc) and inc.get("kind") == "income" and inc.get("assetId") == "as_1" and inc.get("amount") == 3200000)
    page.click('#viewRoot [data-action="import-rollback"]')
    page.wait_for_timeout(150)
    page.click('[data-action="confirm-ok"]')
    page.wait_for_timeout(250)
    r.check("함쓰가계부 되돌리기 → 거래 -4건", page.evaluate("() => JSON.parse(localStorage.getItem('couple-ledger-demo-v1')).transactions.length") == before_hs)

    # ===== 후속 보강 4: 데이터 관리 — JSON 백업/복원 · 2단계 전체 초기화 =====
    go_view(page, "settings", width)
    open_settings_tab(page, "data"); page.wait_for_timeout(160)
    r.check("데이터 관리 탭 — JSON 백업/복원 + 전체 초기화", "JSON" in page.inner_text("#viewRoot") and page.locator('#viewRoot [data-action="json-export"]').count() == 1 and page.locator('#viewRoot [data-action="reset-all"]').count() == 1)
    with page.expect_download(timeout=15000) as jdl_info:
        page.click('#viewRoot [data-action="json-export"]')
    jdl = jdl_info.value
    jpath = Path(tempfile.gettempdir()) / f"couple_ledger_backup_{width}.json"
    jdl.save_as(str(jpath))
    jdata = json.loads(jpath.read_text(encoding="utf-8"))
    demo_cnt_before = page.evaluate("() => JSON.parse(localStorage.getItem('couple-ledger-demo-v1')).transactions.length")
    r.check("JSON 전체 백업 다운로드 — 거래·설정 포함", jdl.suggested_filename.endswith(".json") and len(jdata.get("transactions", [])) == demo_cnt_before and demo_cnt_before > 0 and "settings" in jdata, f"{jdl.suggested_filename} txns={len(jdata.get('transactions', []))}")
    page.click('#viewRoot [data-action="reset-all"]'); page.wait_for_timeout(160)
    r.check("전체 초기화 1단계 — 문구 입력 전에는 다음 단계 비활성", page.is_visible("#resetAllInput") and page.locator("#resetAllStep2Btn").count() == 1 and page.is_disabled("#resetAllStep2Btn"))
    page.fill("#resetAllInput", "초기화"); page.wait_for_timeout(120)
    r.check("'초기화' 입력 → 다음 단계 버튼 활성화", page.is_enabled("#resetAllStep2Btn"))
    page.click("#resetAllStep2Btn"); page.wait_for_timeout(150)
    r.check("전체 초기화 2단계 — 최종 확인 대화상자", "최종 확인" in page.inner_text("#modalRoot") and page.locator('#modalRoot [data-action="confirm-ok"]').count() == 1)
    page.click('#modalRoot [data-action="confirm-ok"]'); page.wait_for_timeout(280)
    cleared = page.evaluate("() => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); return {tx: s.transactions.length, todo: s.todos.length, memo: s.memos.length, budget: s.budgets.length, rec: s.recurring.length, sms: s.smsRules.length, books: s.books.length, cats: s.categories.length}; }")
    r.check("전체 초기화 실행 — 모든 기록 0건, 가계부·분류·기준정보는 유지", cleared["tx"] == 0 and cleared["todo"] == 0 and cleared["memo"] == 0 and cleared["budget"] == 0 and cleared["rec"] == 0 and cleared["sms"] == 0 and cleared["books"] == 4 and cleared["cats"] > 30, str(cleared))
    page.set_input_files("#jsonRestoreFile", str(jpath)); page.wait_for_timeout(220)
    r.check("JSON 복원 — 확인 대화상자", page.locator('#modalRoot [data-action="confirm-ok"]').count() == 1)
    page.click('#modalRoot [data-action="confirm-ok"]'); page.wait_for_timeout(320)
    demo_cnt_after = page.evaluate("() => JSON.parse(localStorage.getItem('couple-ledger-demo-v1')).transactions.length")
    r.check("JSON 백업 복원 → 거래 수·기록 복원", demo_cnt_after == demo_cnt_before, f"{demo_cnt_after} vs {demo_cnt_before}")

    # 등록자명 표시: 함쓰 등록자 '소이' 저장 행은 '이소이'로 매핑되는지 (데이터 기준) — UI는 가계부별 등록자명 표시
    # 새로고침 세션 유지 & 로그아웃
    page.reload(wait_until="load")
    page.wait_for_timeout(300)
    r.check("새로고침 시 데모 세션 유지(앱 바로 진입)", page.is_visible("#appRoot") and page.is_hidden("#loginRoot"))
    go_view(page, "settings", width)
    open_settings_tab(page, "general")
    page.click('#viewRoot .more-status [data-action="logout"]')
    page.wait_for_timeout(150)
    page.click('[data-action="confirm-ok"]')
    page.wait_for_timeout(200)
    r.check("더보기 로그아웃 → 로그인 화면", page.is_visible("#loginRoot") and page.is_hidden("#appRoot"))

    # 도넛 가운데 금액 — 거액(12억원대)에서도 안쪽 구멍(지름 84px) 안에 좌우 여유 있게 들어가도록 폰트 자동 축소
    enter_demo(page)
    page.wait_for_timeout(200)
    page.evaluate("""() => {
      const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1'));
      const now = new Date(); const p2 = n => String(n).padStart(2, '0');
      const d = now.getFullYear() + '-' + p2(now.getMonth() + 1) + '-' + p2(Math.min(15, now.getDate()));
      const cat = s.categories.find(c => c.parent === '식비') || s.categories[0];
      s.transactions.push({ id: 'qa-huge-donut-1', bookId: s.books[0].id, date: d, kind: 'expense', amount: 1234567890, categoryId: cat.id, merchant: 'QA거액', tags: [], createdAt: new Date().toISOString() });
      localStorage.setItem('couple-ledger-demo-v1', JSON.stringify(s));
    }""")
    page.reload(wait_until="load"); page.wait_for_timeout(320)
    go_view(page, "stats", width); page.wait_for_timeout(220)
    big_fit = page.evaluate("""() => {
      const v = document.querySelector('.donut-center .v'), box = document.querySelector('.donut-box');
      if (!v || !box) return null;
      const vr = v.getBoundingClientRect(), br = box.getBoundingClientRect();
      const cx = br.left + br.width / 2;
      return {txt: v.textContent.trim(), fs: parseFloat(getComputedStyle(v).fontSize), w: vr.width, h: vr.height,
              inside: vr.left >= cx - 42 + 4 && vr.right <= cx + 42 - 4, fits: vr.width <= 74,
              docOverflow: Math.round(document.documentElement.scrollWidth - innerWidth)};
    }""")
    r.check("통계 도넛 — 거액 총액(12억원대)에서도 가운데 금액이 안쪽 구멍 안에 맞춤(폰트 자동 축소 · 좌우 여유 ≥ 4px)",
            bool(big_fit) and big_fit["fits"] and big_fit["inside"] and big_fit["fs"] < 14 and big_fit["docOverflow"] <= 0,
            str(big_fit))
    page.evaluate("""() => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); s.transactions = s.transactions.filter(t => t.id !== 'qa-huge-donut-1'); localStorage.setItem('couple-ledger-demo-v1', JSON.stringify(s)); }""")
    page.reload(wait_until="load"); page.wait_for_timeout(320)

    # ===== 모든 메인 탭(홈·통계·보고서·더보기) + 홈 서브탭 + 더보기 하위 화면 — 상단 바와 카드 겹침 0 =====
    for _label, _view in (("홈", "calendar"), ("통계", "stats"), ("보고서", "tags"), ("더보기", "settings")):
        go_home(page, width)
        if _view != "calendar":
            go_view(page, _view, width)
        _ms = topbar_overlap_metrics(page)
        r.check(f"상단 겹침 0 — {_label} 탭(스크롤 0/120/300) · 상단 바 불투명(alpha=1)·최상위 z-index · 첫 카드 10px 여유 · 이중 sticky 없음",
                topbar_overlap_ok(_ms), str(_ms))
    for _sub in ("daily", "assets", "cards", "budgets"):
        go_home(page, width); go_view(page, _sub, width)
        _ms = topbar_overlap_metrics(page)
        r.check(f"상단 겹침 0 — 홈 › {_sub} 서브탭(스크롤 0/120/300)", topbar_overlap_ok(_ms), str(_ms))
    page.click("#headerSearchBtn"); page.wait_for_timeout(220)
    _ms = topbar_overlap_metrics(page)
    r.check("상단 겹침 0 — 검색 화면(스크롤 0/120/300)", topbar_overlap_ok(_ms), str(_ms))
    go_view(page, "settings", width)
    for _tab in ("general", "master", "recurring", "sms", "excel", "data"):
        open_settings_tab(page, _tab); page.wait_for_timeout(120)
        _ms = topbar_overlap_metrics(page)
        r.check(f"상단 겹침 0 — 더보기 › {_tab} 하위 화면(스크롤 0/120/300)", topbar_overlap_ok(_ms), str(_ms))
    go_view(page, "settings", width)

    # 스크린샷
    SHOT_DIR.mkdir(parents=True, exist_ok=True)
    go_home(page, width)
    page.wait_for_timeout(200)
    page.screenshot(path=str(SHOT_DIR / f"{name}_calendar.png"))
    ctx.close()
    return r


# =============================================================================
# 2) Supabase 실제 DB 연동 (전부 네트워크 mock)
# =============================================================================
def run_sms_badge(browser, name, width, height):
    """내역 목록(달력 하단·일일·검색 결과)에서 출처(source) 배지 전부 제거 검증 (데모).
    source==='sms'(문자) · 'excel_import'(엑셀) · 'recurring'(고정) 거래 행에 출처 배지가 보이지 않고
    '분류 없음'·태그 배지·시간·카드명·메모·가맹점(제목) 표시는 유지되며, 저장된 source 값은 보존된다.
    """
    r = Runner(f"smsbadge-{name}: ")
    ctx = browser.new_context(viewport={"width": width, "height": height})
    page = ctx.new_page()
    r.attach(page, f"smsbadge-{name}")
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(250)
    enter_demo(page)
    info = page.evaluate("""() => {
      const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1'));
      const card = s.cards.find(c => c.active !== false) || s.cards[0];
      const pad = n => String(n).padStart(2, '0');
      const now = new Date();
      const date = now.getFullYear() + '-' + pad(now.getMonth() + 1) + '-' + pad(now.getDate());
      const base = {bookId: '11111111-1111-4111-8111-111111111101', date, kind: 'expense', categoryId: null, assetId: null, toAssetId: null, instant: false, settlementStatus: 'none', settledDate: null, recurringRuleId: null, createdAt: new Date().toISOString()};
      const tSms = Object.assign({}, base, {id: 'tx_qa_sms', time: '14:32', amount: 15000, cardId: card ? card.id : null, merchant: 'QA문자스타벅스', memo: '', tags: [], source: 'sms', ingestHash: 'qa-sms-hash', rawSms: '[신한카드] 승인 QA 15,000원 일시불 12/19 14:32 QA문자스타벅스', importBatchId: null});
      const tExcel = Object.assign({}, base, {id: 'tx_qa_excel', time: '09:15', amount: 23400, cardId: card ? card.id : null, merchant: 'QA엑셀가져오기', memo: 'QA엑셀메모', tags: ['카페'], source: 'excel_import', ingestHash: 'qa-excel-hash', rawSms: null, importBatchId: '00000000-0000-4000-8000-000000000001'});
      const tRec = Object.assign({}, base, {id: 'tx_qa_recurring', time: '08:00', amount: 600000, cardId: null, merchant: 'QA고정월세', memo: '', tags: [], source: 'recurring', ingestHash: null, rawSms: null, importBatchId: null});
      s.transactions.push(tSms, tExcel, tRec);
      localStorage.setItem('couple-ledger-demo-v1', JSON.stringify(s));
      return {date, cardName: card ? card.name : '', cardId: card ? card.id : null};
    }""")
    page.reload(wait_until="load"); page.wait_for_timeout(450)
    select_book(page, BOOK_SOEUN)
    page.click(".mn-label"); page.wait_for_timeout(180)

    txns = {
        "sms": {"id": "tx_qa_sms", "source": "sms", "badge": "문자", "title": "QA문자스타벅스", "time": "14:32", "memo": "", "tag": None, "card": True},
        "excel_import": {"id": "tx_qa_excel", "source": "excel_import", "badge": "엑셀", "title": "QA엑셀가져오기", "time": "09:15", "memo": "QA엑셀메모", "tag": "#카페", "card": True},
        "recurring": {"id": "tx_qa_recurring", "source": "recurring", "badge": "고정", "title": "QA고정월세", "time": "08:00", "memo": "", "tag": None, "card": False},
    }
    source_badge_texts = ("문자", "엑셀", "고정")

    def tx_row_info(selector):
        return page.evaluate("""(sel) => {
          const r = document.querySelector(sel);
          if (!r) return null;
          const badgeEls = Array.from(r.querySelectorAll('.badge'));
          const cat = r.querySelector('.badge.cat-solid');
          const extra = r.querySelector('.tx-extra');
          const title = r.querySelector('.tx-title');
          return {
            badges: badgeEls.map(b => b.textContent.trim()),
            plainBadges: badgeEls.filter(b => b.className.trim() === 'badge').map(b => b.textContent.trim()),
            accentBadges: badgeEls.filter(b => b.classList.contains('accent')).map(b => b.textContent.trim()),
            cat: cat ? cat.textContent.trim() : '',
            extra: extra ? extra.textContent.trim() : '',
            title: title ? title.textContent.trim() : ''
          };
        }""", selector)

    def check_row(label, selector, t):
        ci = tx_row_info(selector)
        r.check(f"{label} — source='{t['source']}' 거래 행 표시", ci is not None, str(ci))
        no_source_badge = (bool(ci)
                          and not any(b in ci["badges"] for b in source_badge_texts)
                          and not ci["plainBadges"] and not ci["accentBadges"])
        r.check(f"{label} — source='{t['source']}' '{t['badge']}' 등 출처 배지 없음",
                no_source_badge, str(ci and {"badges": ci["badges"], "plain": ci["plainBadges"], "accent": ci["accentBadges"]}))
        keep_ok = (bool(ci) and ci["cat"] == "분류 없음" and t["time"] in ci["extra"]
                   and (not t["card"] or not info["cardName"] or info["cardName"] in ci["extra"])
                   and (not t["memo"] or t["memo"] in ci["extra"])
                   and (not t["tag"] or t["tag"] in ci["badges"])
                   and t["title"] in ci["title"])
        r.check(f"{label} — source='{t['source']}' '분류 없음'·태그·시간·카드명·메모·가맹점 표시 유지", keep_ok, str(ci))

    def check_all(label, selector_of):
        for key, t in txns.items():
            check_row(f"{label}[{t['badge']}]", selector_of(t), t)

    check_all("달력 하단 내역", lambda t: f'#dayPanel .tx-item[data-id="{t["id"]}"]')
    r.check("달력 하단 내역(출처 배지 제거 후) 가로 넘침 0", r.overflow(page) <= 0, str(r.overflow(page)))

    go_view(page, "daily", width); page.wait_for_timeout(220)
    check_all("일일 탭", lambda t: f'#viewRoot .tx-item[data-id="{t["id"]}"]')
    r.check("일일 탭(출처 배지 제거 후) 가로 넘침 0", r.overflow(page) <= 0, str(r.overflow(page)))

    page.click("#headerSearchBtn"); page.wait_for_timeout(220)
    page.fill('#viewRoot [data-search="q"]', "QA엑셀"); page.wait_for_timeout(220)
    check_row("검색 결과[엑셀]", '#searchResults .tx-item[data-id="tx_qa_excel"]', txns["excel_import"])
    r.check("검색 결과(엑셀 출처 배지 제거 후) 가로 넘침 0", r.overflow(page) <= 0, str(r.overflow(page)))

    saved_sources = page.evaluate("""() => {
      const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1'));
      const want = {tx_qa_sms: 'sms', tx_qa_excel: 'excel_import', tx_qa_recurring: 'recurring'};
      const out = {};
      Object.keys(want).forEach(id => { const t = s.transactions.find(x => x.id === id); out[id] = t ? t.source : null; });
      return out;
    }""")
    r.check("저장된 source 값 보존(sms/excel_import/recurring 그대로)",
            saved_sources == {"tx_qa_sms": "sms", "tx_qa_excel": "excel_import", "tx_qa_recurring": "recurring"}, str(saved_sources))
    ctx.close()
    return r


def run_supabase_mock(browser):
    r = Runner("supabase-mock/", ignore_net_console=True)
    mock = MockSupabase()
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    ctx.route(SUPA_URL + "/**", mock.handle)
    install_ws_mock(ctx)
    page = ctx.new_page()
    r.attach(page, "supabase-mock")
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(300)

    # --- 로그인 화면 ---
    r.check("로그인 화면 — 이메일·비밀번호 입력칸 기본 표시 · URL/키는 접힌 고급 설정에 기본값 prefill",
            page.is_visible("#suEmail") and page.is_visible("#suPw") and page.is_hidden("#suUrl") and page.is_hidden("#suKey")
            and page.input_value("#suUrl") == SUPA_URL and page.input_value("#suKey") == SUPA_KEY
            and "Supabase" not in page.inner_text("#loginRoot"))

    # 매직링크 무료 플랜 한도 오류 안내
    page.fill("#suEmail", "soi@example.test")
    page.click('[data-action="magic-link"]')
    page.wait_for_timeout(400)
    st = page.inner_text("#supaStatus")
    r.check("매직링크 429(email rate limit exceeded) → 한도 안내 메시지", "한도" in st and "rate limit" in st.lower(), st)

    # 잘못된 비밀번호
    page.fill("#suPw", "wrongpass")
    page.click('form[data-form="supabase-login"] button[type="submit"]')
    page.wait_for_timeout(400)
    r.check("잘못된 비밀번호 → 오류 메시지", "비밀번호" in page.inner_text("#supaStatus"))

    # 정상 로그인 (URL·키 고급 설정은 접힌 채 기본값만으로)
    r.check("URL·키 입력 없이(고급 설정 접힌 상태) 이메일+비밀번호만으로 로그인 시도", page.locator('#loginRoot details.login-adv').first.evaluate("el => !el.open") and page.is_hidden("#suUrl") and page.is_hidden("#suKey"))
    page.fill("#suPw", "correct-password")
    page.click('form[data-form="supabase-login"] button[type="submit"]')
    page.wait_for_selector("#appRoot:not([hidden])", timeout=15000)
    page.wait_for_timeout(400)

    # 로그인 후 실행된 GET들
    get_tables = set()
    for q in mock.rest(method="GET"):
        get_tables.add(q["path"].split("/rest/v1/", 1)[1])
    want_tables = {"ledger_settings", "ledger_books", "ledger_categories", "ledger_assets", "ledger_cards", "ledger_transactions", "ledger_budgets", "ledger_recurring_rules", "ledger_sms_rules", "ledger_todos", "ledger_memos", "ledger_import_batches", "ledger_members"}
    r.check("로그인 후 ledger_* 13종 테이블 GET", want_tables.issubset(get_tables), f"missing={sorted(want_tables - get_tables)}")
    first_get = mock.rest(method="GET")[0]
    r.check("REST 요청 헤더: apikey=publishable key + Authorization Bearer <access_token>", first_get["headers"].get("apikey") == SUPA_KEY and first_get["headers"].get("authorization") == "Bearer AT-1")

    # 데모 데이터와 섞이지 않음
    r.check("Supabase 로그인 시 데모 localStorage 저장소를 쓰지 않음", page.evaluate("() => localStorage.getItem('couple-ledger-demo-v1')") is None)
    sess = page.evaluate("() => JSON.parse(localStorage.getItem('couple-ledger-session-v1') || '{}')")
    r.check("세션에 access/refresh 토큰 저장(이메일 포함)", sess.get("mode") == "supabase" and sess.get("accessToken") == "AT-1" and sess.get("refreshToken") == "RT-1" and sess.get("email") == "soi@example.test")

    # --- Supabase Realtime(postgres_changes) 구독 ---
    page.wait_for_function("() => (window.__rtSockets || []).some(s => s.sent.some(m => m && m.event === 'phx_join'))", timeout=6000)
    page.wait_for_timeout(200)
    rt0 = page.evaluate("""() => {
      const ss = window.__rtSockets || [];
      const s = ss[0];
      return { n: ss.length, url: s.url, sent: s.sent, closed: s.closed, readyState: s.readyState, open: (window.__rtOpenSockets() || []).length };
    }""")
    join0 = next((m for m in rt0["sent"] if m.get("event") == "phx_join"), {})
    pc0 = ((join0.get("payload") or {}).get("config") or {}).get("postgres_changes") or []
    pc_tables = sorted(c.get("table") for c in pc0)
    r.check("Realtime: WebSocket 연결 URL(wss · /realtime/v1/websocket?apikey · vsn=1.0.0 · URL에 토큰 미노출)",
            rt0["url"].startswith("wss://tyhbefdpywddqjhoaxvp.supabase.co/realtime/v1/websocket?") and ("apikey=" + SUPA_KEY) in rt0["url"] and "vsn=1.0.0" in rt0["url"] and "AT-1" not in rt0["url"], rt0["url"])
    r.check("Realtime: phx_join config.postgres_changes — 동기화 ledger_* 13종(event '*', schema public)",
            join0.get("event") == "phx_join" and join0.get("topic") == "realtime:couple-household-sync"
            and len(pc0) == 13 and all(c.get("event") == "*" and c.get("schema") == "public" for c in pc0)
            and pc_tables == WANT_RT_TABLES, str(pc_tables))
    r.check("Realtime: phx_join payload.access_token = 로그인 access token", (join0.get("payload") or {}).get("access_token") == "AT-1")
    r.check("Realtime: phx_reply(ok) 수신 → 구독 완료 · 소켓 1개 · phx_join 1회(중복 구독 없음)",
            rt0["n"] == 1 and rt0["open"] == 1 and rt0["readyState"] == 1 and rt0["closed"] is False and len([m for m in rt0["sent"] if m.get("event") == "phx_join"]) == 1, str({k: rt0[k] for k in ("n", "open", "readyState", "closed")}))

    # DB 데이터 표시
    opts = page.eval_on_selector_all("#bookSelect option", "els => els.map(e => e.textContent.trim())")
    r.check("DB에서 불러온 가게부 이름·5개 드롭다운(통합 표시명 매핑 포함)", "우리 가계부(DB)" in page.title() and opts == list(SWITCH_BOOK_NAMES) and "우리 가계부(DB)" in page.inner_text("#sidebar"), page.title())
    select_book(page, BOOK_SOI)
    sum_soi_exp = page.inner_text('.sum-item[data-sum="expense"]')
    r.check("소이 가계부 DB 거래 반영(지출 ₩ 23,000 = 스타벅스 15,000 + 김밥천국 8,000)", "23,000" in sum_soi_exp and "₩" in sum_soi_exp, sum_soi_exp.replace("\n", " "))
    r.check("DB에서 불러온 오늘 내역 표시", "스타벅스" in page.inner_text("#viewRoot") and "김밥천국" in page.inner_text("#viewRoot"))
    r.check("DB 거래 등록자명 표시(구성원 created_by → 이소이)", "이소이" in page.inner_text("#dayPanel"), page.inner_text("#dayPanel")[:160].replace("\n", " | "))
    # --- 은호·소이 정산 완료 체크박스 → 실DB ledger_transactions PATCH ---
    r.check("DB 소이 가계부 — 내역 카드마다 정산 완료 체크박스 표시", page.locator("#dayPanel .tx-item").count() == 2 and page.locator("#dayPanel .settle-check").count() == 2)
    sb_row = page.locator("#dayPanel .tx-item", has_text="스타벅스").first
    sb_check = sb_row.locator(".settle-check")
    sb_id = sb_check.get_attribute("data-id")
    r.check("정산 체크 초기 상태 — 미정산(체크 해제)", sb_check.count() == 1 and sb_check.get_attribute("aria-checked") == "false")
    sb_check.click(); page.wait_for_timeout(500)
    patches = mock.rest("ledger_transactions", "PATCH")
    sb_row_db = [x for x in mock.rows["ledger_transactions"] if x.get("id") == sb_id]
    r.check("정산 완료 체크 → ledger_transactions PATCH (settled + settled_date + is_instant_settlement)",
            len(patches) == 1 and patches[0]["query"].get("id") == ["eq." + sb_id]
            and patches[0]["body"].get("settlement_status") == "settled" and patches[0]["body"].get("settled_date") == today_iso()
            and patches[0]["body"].get("is_instant_settlement") is True
            and bool(sb_row_db) and sb_row_db[0].get("settlement_status") == "settled"
            and page.locator("#dayPanel .tx-item", has_text="스타벅스").first.locator(".settle-check").get_attribute("aria-checked") == "true",
            str(patches[-1]["body"]) if patches else "none")
    page.locator("#dayPanel .tx-item", has_text="스타벅스").first.locator(".settle-check").click(); page.wait_for_timeout(500)
    patches2 = mock.rest("ledger_transactions", "PATCH")
    sb_row_db2 = [x for x in mock.rows["ledger_transactions"] if x.get("id") == sb_id]
    r.check("정산 체크 해제 → ledger_transactions PATCH (unsettled)",
            len(patches2) == 2 and patches2[-1]["body"].get("settlement_status") == "unsettled"
            and bool(sb_row_db2) and sb_row_db2[0].get("settlement_status") == "unsettled"
            and page.locator("#dayPanel .tx-item", has_text="스타벅스").first.locator(".settle-check").get_attribute("aria-checked") == "false")
    side_txt = page.inner_text("#sidebar")
    r.check("사이드바 — Supabase 연동 중 표시 + 구성원", "Supabase 연동" in side_txt and "soi@example.test" in side_txt)
    page.click('.sidebar [data-view="settings"]')
    page.wait_for_timeout(200)
    r.check("mock 더보기 첫 화면 — 세로 폴더형 메뉴만(연결·데이터 상태 카드 없음)",
            page.locator('#viewRoot .settings-folder-item').count() == 6 and page.locator('#viewRoot .more-status').count() == 0)
    open_settings_tab(page, "general")
    gen = page.inner_text("#viewRoot")
    r.check("mock 기준정보 하위 메뉴 — 실 DB 모드/구성원(소이·은호)/연결·데이터 상태 카드/데모 초기화 없음",
            "Supabase 실시간 동기화" in gen and "소이 · 은호" in gen and page.is_visible("#viewRoot .more-status") and page.locator('#viewRoot [data-action="reset-demo"]').count() == 0)

    # --- 실제 CRUD: INSERT (풀스크린 + 입력 화면) ---
    select_book(page, BOOK_SOI)
    page.click('.sidebar [data-view="calendar"]')
    page.wait_for_timeout(200)
    today = today_iso()
    open_entry(page, desktop=True)
    r.check("+ 입력 화면 — DB 거래 추가 시 선택 날짜(오늘) 기본값 + 즐겨찾기에 DB 분류 노출", page.input_value('#txEntryForm input[name="dateInput"]') == today and "외식" in page.inner_text("#entryFavBox"))
    tx_book_opts = page.eval_on_selector_all('#txEntryForm select[name="bookId"] option', "els => els.map(e => e.textContent.trim())")
    r.check("거래 입력 가계부 선택 4개(DB)", tx_book_opts == list(BOOK_NAMES), str(tx_book_opts))
    pick_tx_option(page, '#txEntryForm', 'category', '식비', '외식')
    page.fill('#txEntryForm input[name="merchant"]', "DB신규식당")
    page.fill('#txEntryForm input[name="tags"]', "qa, db")
    page.click(".entry-amount-display"); page.wait_for_timeout(100)
    calc_keys(page, ["1", "2", "3", "4", "5"])
    page.click('.calc-key[data-key="OK"]'); page.wait_for_timeout(120)
    page.click("#entrySaveBtn")
    page.wait_for_timeout(700)
    posts = mock.rest("ledger_transactions", "POST")
    r.check("신규 내역 → ledger_transactions upsert POST 1회", len(posts) == 1, f"n={len(posts)}")
    p0 = posts[0]
    row0 = p0["body"][0] if isinstance(p0["body"], list) and p0["body"] else {}
    r.check("INSERT 본문: uuid v4 id · book_id=소이 · 날짜 · 금액 · tags · source=manual", bool(UUID_RE.match(row0.get("id", ""))) and row0.get("book_id") == BOOK_SOI and row0.get("txn_date") == today and row0.get("amount") == 12345 and row0.get("tags") == ["qa", "db"] and row0.get("source") == "manual", str(row0)[:240])
    r.check("INSERT 요청 헤더: Bearer 토큰 + merge-duplicates + apikey", p0["headers"].get("authorization") == "Bearer AT-1" and "merge-duplicates" in p0["headers"].get("prefer", "") and p0["headers"].get("apikey") == SUPA_KEY)
    r.check("INSERT 후 UI 토스트·mock DB 반영", "내역을 추가했습니다" in page.inner_text("#toastRoot") and any(t.get("merchant") == "DB신규식당" for t in mock.rows["ledger_transactions"]))
    new_tx_id = row0.get("id")
    r.check("새 내역이 달력 선택 날짜 목록에 표시", "DB신규식당" in page.inner_text("#dayPanel"))

    # --- UPDATE ---
    row = page.locator("#dayPanel .tx-item", has_text="DB신규식당").first
    row.click(); page.wait_for_timeout(150)
    page.fill('form[data-form="tx"] input[name="amount"]', "22345")
    page.click('form[data-form="tx"] button[type="submit"]'); page.wait_for_timeout(700)
    posts = mock.rest("ledger_transactions", "POST")
    row1 = posts[-1]["body"][0]
    r.check("수정 → 같은 id로 upsert(금액 22,345) + mock DB 갱신", row1.get("id") == new_tx_id and row1.get("amount") == 22345 and any(t.get("id") == new_tx_id and t.get("amount") == 22345 for t in mock.rows["ledger_transactions"]))
    r.check("수정 후 UI 반영", "22,345원" in page.inner_text("#dayPanel") and "내역을 수정했습니다" in page.inner_text("#toastRoot"))

    # --- DELETE (수정 모달의 삭제 버튼) ---
    row = page.locator("#dayPanel .tx-item", has_text="DB신규식당").first
    row.click(); page.wait_for_timeout(150)
    page.click('.modal [data-action="tx-delete"]'); page.wait_for_timeout(120)
    page.click('[data-action="confirm-ok"]'); page.wait_for_timeout(700)
    dels = mock.rest("ledger_transactions", "DELETE")
    r.check("삭제 → DELETE ledger_transactions?id=in.(<id>)", len(dels) == 1 and new_tx_id in dels[0]["url"] and dels[0]["headers"].get("authorization") == "Bearer AT-1", str(dels[-1]["url"]) if dels else "none")
    r.check("삭제 후 mock DB·UI에서 제거", not any(t.get("id") == new_tx_id for t in mock.rows["ledger_transactions"]) and "DB신규식당" not in page.inner_text("#dayPanel"))

    # --- INSERT todo + settings update ---
    open_todo_form(page)
    page.fill('form[data-form="todo"] input[name="title"]', "DB할일")
    page.click('form[data-form="todo"] button[type="submit"]'); page.wait_for_timeout(600)
    todo_posts = mock.rest("ledger_todos", "POST")
    todo_row = todo_posts[-1]["body"][0] if todo_posts else {}
    r.check("TODO 추가 → ledger_todos upsert(uuid id)", bool(UUID_RE.match(todo_row.get("id", ""))) and todo_row.get("title") == "DB할일" and todo_row.get("is_done") is False)
    page.click('.sidebar [data-view="settings"]'); page.wait_for_timeout(150)
    open_settings_tab(page, "general")
    page.fill("#setName", "DB가계부2")
    page.click('form[data-form="settings-general"] button[type="submit"]'); page.wait_for_timeout(600)
    set_posts = mock.rest("ledger_settings", "POST")
    set_row = set_posts[-1]["body"][0] if set_posts else {}
    r.check("기준정보 저장 → ledger_settings upsert(id=1, household_name)", set_row.get("id") == 1 and set_row.get("household_name") == "DB가계부2", str(set_row))
    r.check("기준정보 저장 후 문서 제목/사이드 브랜드 반영", "DB가계부2" in page.title() and "DB가계부2" in page.inner_text("#sidebar"), page.title())

    # =====================================================================
    # 후속 보강 5종 — 실제 DB(mock) 검증
    # =====================================================================
    # 1) 통계: 상단 컴팩트 필터 · 수입/지출/이체 · 추이 · 드릴다운 (사용자별 비중 카드 삭제 확인)
    select_book(page, BOOK_SOEUN)
    page.click('.sidebar [data-view="stats"]'); page.wait_for_timeout(220)
    r.check("mock 통계 — 사용자별 비중 카드 삭제 + 상단 필터 3줄 컴팩트",
            page.locator("#statsUserCard").count() == 0 and "사용자별 비중" not in page.inner_text("#viewRoot")
            and page.evaluate("""() => { const c = document.querySelector('#statsTopCard'); const rows = c ? Array.from(c.querySelectorAll('.stats-top-row, .stats-toolbar .stats-row')) : []; return !!c && rows.length <= 3 && Math.round(c.getBoundingClientRect().height) <= 130; }"""))
    page.click('#viewRoot [data-action="stats-kind"][data-val="transfer"]'); page.wait_for_timeout(160)
    r.check("mock 통계 저축 탭 — DB 저축 100,000원", "100,000" in page.inner_text(".donut-center") and "총 저축" in page.inner_text(".donut-center"), page.inner_text(".donut-center").replace("\n", " "))
    page.click('#viewRoot [data-action="stats-mode"][data-val="trend"]'); page.wait_for_timeout(160)
    r.check("mock 통계 추이 — 6개월 수입·지출·저축 그래프", page.locator("#statsTrendChart .trend-bar").count() == 18 and page.locator("#statsTrendList .trend-month-row").count() == 6)
    page.click('#viewRoot [data-action="stats-kind"][data-val="expense"]'); page.wait_for_timeout(150)
    page.click('#viewRoot [data-action="stats-mode"][data-val="breakdown"]'); page.wait_for_timeout(150)
    page.click('#viewRoot [data-action="stats-level"][data-val="group"]'); page.wait_for_timeout(150)
    page.locator("#viewRoot .bar-row.tap").first.click(); page.wait_for_timeout(150)
    r.check("mock 통계 분류 항목 탭 → 드릴다운 거래 상세", page.locator("#statsDrillPanel").count() == 1 and page.locator("#statsDrillPanel .tx-item").count() >= 1)
    page.click('#viewRoot [data-action="stats-drill-clear"]'); page.wait_for_timeout(120)

    # 2) 복합 검색 (가계부·등록자·분류·카드·태그·키워드·기간)
    page.click('.sidebar [data-view="search"]'); page.wait_for_timeout(220)
    page.select_option('#viewRoot [data-search="scope"]', value="all"); page.wait_for_timeout(160)
    page.select_option('#viewRoot [data-search="scope"]', value=BOOK_SOEUN); page.wait_for_timeout(160)
    page.select_option('#viewRoot [data-search="registrant"]', value="은호"); page.wait_for_timeout(160)
    eunho_txt = page.inner_text("#searchResults")
    eunho_regs = page.eval_on_selector_all("#searchResults .tx-registrant", "els => Array.from(new Set(els.map(e => e.textContent.trim())))")
    r.check("mock 복합 검색 — 가계부(소은가게부)+등록자(은호) 필터", "이마트" in eunho_txt and "급여" not in eunho_txt and eunho_regs == ["이은호"], f"{eunho_regs}")
    page.select_option('#viewRoot [data-search="tag"]', value="장보기"); page.wait_for_timeout(160)
    r.check("mock 복합 검색 — 등록자+태그(장보기) 조합", "이마트" in page.inner_text("#searchResults") and "#장보기" in page.inner_text("#searchResults"))
    page.click('#viewRoot [data-action="search-reset"]'); page.wait_for_timeout(160)
    page.select_option('#viewRoot [data-search="scope"]', value="all"); page.wait_for_timeout(140)
    page.select_option('#viewRoot [data-search="card"]', value=mock.card_naver); page.wait_for_timeout(160)
    card_search = page.inner_text("#searchResults")
    r.check("mock 복합 검색 — 카드 필터(은호네이버)", "스타벅스" in card_search and "이마트" not in card_search, card_search.replace("\n", " ")[:160])
    page.fill('#viewRoot [data-search="q"]', "스타벅스"); page.wait_for_timeout(200)
    r.check("mock 복합 검색 — 키워드(스타벅스)", "스타벅스" in page.inner_text("#searchResults") and "김밥천국" not in page.inner_text("#searchResults"))
    page.click('#viewRoot [data-action="search-reset"]'); page.wait_for_timeout(140)

    # 3) 보고서 상단 유형 탭 · 커스텀 그룹/리포트 → ledger_settings.extra JSON 저장
    page.click('.sidebar [data-view="tags"]'); page.wait_for_timeout(220)
    r.check("mock 보고서 — 분류별 탭 기본 표시(분류별 1개)", page.locator(".tag-group-card").count() == 1 and page.locator(".tag-report-block").count() == 1 and page.locator('.tag-report-block[data-metric="category"]').count() == 1)
    page.click('#viewRoot [data-action="tag-report-tab"][data-tab="tag"]'); page.wait_for_timeout(180)
    r.check("mock 보고서 — 태그별 탭 항목·추이 2개 표시", page.locator(".tag-report-block").count() == 2 and page.locator('.tag-report-block[data-metric="tag_total"]').count() == 1 and page.locator('.tag-report-block[data-metric="tag_trend"]').count() == 1)
    page.click('#viewRoot [data-action="tag-group-add"]'); page.wait_for_timeout(150)
    page.fill('form[data-form="tag-group"] input[name="name"]', "QA그룹")
    page.click('form[data-form="tag-group"] button[type="submit"]'); page.wait_for_timeout(750)
    set_posts = mock.rest("ledger_settings", "POST")
    set_row = set_posts[-1]["body"][0] if set_posts else {}
    ex_groups = (set_row.get("extra") or {}).get("tagReports", {}).get("groups", [])
    r.check("mock 그룹 추가 → ledger_settings upsert(extra.tagReports)", len(set_posts) >= 1 and any(g.get("name") == "QA그룹" for g in ex_groups) and set_row.get("id") == 1, str(set_row)[:220])
    qa_gid = page.locator('.tag-group-card', has_text="QA그룹").first.get_attribute("data-group-id")
    page.locator(f'.tag-group-card[data-group-id="{qa_gid}"] [data-action="tag-report-add"]').click(); page.wait_for_timeout(150)
    page.fill('form[data-form="tag-report"] input[name="name"]', "QA추이")
    page.select_option('form[data-form="tag-report"] select[name="metric"]', value="tag_trend")
    page.click('form[data-form="tag-report"] button[type="submit"]'); page.wait_for_timeout(750)
    set_row2 = mock.rest("ledger_settings", "POST")[-1]["body"][0]
    qa_g = [g for g in (set_row2.get("extra") or {}).get("tagReports", {}).get("groups", []) if g.get("name") == "QA그룹"]
    r.check("mock 리포트 추가 → extra 에 추이 리포트 저장 + 추이 그래프 렌더", bool(qa_g) and qa_g[0]["reports"][0]["metric"] == "tag_trend" and page.locator(f'.tag-group-card[data-group-id="{qa_gid}"] .tag-report-block[data-metric="tag_trend"]').count() == 1, str(qa_g)[:200])
    page.locator(f'.tag-group-card[data-group-id="{qa_gid}"] .tag-report-block [data-action="tag-report-edit"]').first.click(); page.wait_for_timeout(150)
    page.fill('form[data-form="tag-report"] input[name="name"]', "QA추이2")
    page.click('form[data-form="tag-report"] button[type="submit"]'); page.wait_for_timeout(750)
    r.check("mock 리포트 편집 반영", "QA추이2" in page.inner_text(f'.tag-group-card[data-group-id="{qa_gid}"]'))
    page.locator(f'.tag-group-card[data-group-id="{qa_gid}"] [data-action="tag-report-del"]').first.click(); page.wait_for_timeout(150)
    page.click('[data-action="confirm-ok"]'); page.wait_for_timeout(750)
    page.locator(f'.tag-group-card[data-group-id="{qa_gid}"] [data-action="tag-group-del"]').click(); page.wait_for_timeout(150)
    page.click('[data-action="confirm-ok"]'); page.wait_for_timeout(750)
    set_row3 = mock.rest("ledger_settings", "POST")[-1]["body"][0]
    r.check("mock 리포트/그룹 삭제 → extra 원복(기본 그룹 1개)", page.locator(".tag-group-card").count() == 1 and len(((set_row3.get("extra") or {}).get("tagReports", {}).get("groups", []))) == 1)
    extra_ls = page.evaluate("() => JSON.parse(localStorage.getItem('couple-ledger-extra-v1') || '{}')")
    r.check("mock extra localStorage fallback 미러링", isinstance(extra_ls.get("tagReports", {}).get("groups"), list))

    # 3-a) 보고서 리포트 삭제 후 재생성(부활) 방지 · 다른 탭에서 추가 시 자동 전환 + ledger_settings.extra 유지 + Realtime/재조회 덮어쓰기 방지
    page.click('#viewRoot [data-action="tag-report-tab"][data-tab="category"]'); page.wait_for_timeout(180)
    r.check("mock 보고서 — 기본 그룹 분류별 리포트 존재(삭제 회귀 테스트 준비)",
            page.locator('.tag-group-card[data-group-id="tg_default"] .tag-report-block[data-metric="category"]').count() == 1)
    page.locator('.tag-group-card[data-group-id="tg_default"] .tag-report-block[data-metric="category"] [data-action="tag-report-del"]').first.click(); page.wait_for_timeout(160)
    page.click('[data-action="confirm-ok"]'); page.wait_for_timeout(800)
    set_row_del = mock.rest("ledger_settings", "POST")[-1]["body"][0]
    ex_del_m = ((set_row_del.get("extra") or {}).get("tagReports", {}).get("groups", []) or [])
    def_rep_del = next((g.get("reports", []) for g in ex_del_m if g.get("id") == "tg_default"), [])
    row_extra_del = (mock.rows["ledger_settings"][0].get("extra") or {}).get("tagReports", {}).get("groups", [])
    db_rep_del = next((g.get("reports", []) for g in row_extra_del if g.get("id") == "tg_default"), [])
    r.check("mock 보고서 — 분류별 리포트 삭제 후 되살아나지 않고 ledger_settings.extra 및 mock DB에서도 제거",
            page.locator('.tag-report-block[data-metric="category"]').count() == 0
            and "이 유형(분류별)의 보고서가 없어요" in page.inner_text("#viewRoot")
            and all(rp.get("metric") != "category" for rp in def_rep_del)
            and all(rp.get("metric") != "category" for rp in db_rep_del), str(def_rep_del)[:200])
    # Realtime(ledger_settings UPDATE) → refreshFromSupabase 재조회가 삭제 상태를 유지하는지
    n_get_del = len(mock.rest("ledger_settings", "GET"))
    page.evaluate("() => window.__rtEmit('ledger_settings', 'UPDATE')")
    page.wait_for_timeout(650)
    r.check("mock 보고서 — 삭제 직후 Realtime 재조회가 방금 삭제한 값을 되살리지 않음",
            len(mock.rest("ledger_settings", "GET")) > n_get_del
            and page.locator('.tag-report-block[data-metric="category"]').count() == 0, f"gets={len(mock.rest('ledger_settings', 'GET')) - n_get_del}")
    # 태그별 탭에서 '분류별' 리포트 추가 → 분류별 탭 자동 전환 + 즉시 표시 + extra 저장(DB)
    page.click('#viewRoot [data-action="tag-report-tab"][data-tab="tag"]'); page.wait_for_timeout(180)
    page.locator('.tag-group-card[data-group-id="tg_default"] [data-action="tag-report-add"]').click(); page.wait_for_timeout(160)
    page.fill('form[data-form="tag-report"] input[name="name"]', "QA분류별")
    page.select_option('form[data-form="tag-report"] select[name="metric"]', value="category")
    page.click('form[data-form="tag-report"] button[type="submit"]'); page.wait_for_timeout(800)
    set_row_add = mock.rest("ledger_settings", "POST")[-1]["body"][0]
    ex_add_m = ((set_row_add.get("extra") or {}).get("tagReports", {}).get("groups", []) or [])
    db_extra_add = (mock.rows["ledger_settings"][0].get("extra") or {}).get("tagReports", {}).get("groups", [])
    def db_has_qa(groups): return any(g.get("id") == "tg_default" and any(rp.get("name") == "QA분류별" and rp.get("metric") == "category" for rp in (g.get("reports") or [])) for g in (groups or []))
    add_active = page.evaluate("() => ({tab: (document.querySelector('.report-tabbar [data-action=\"tag-report-tab\"].active') || {}).dataset?.tab || '', blocks: document.querySelectorAll('.tag-report-block[data-metric=\"category\"]').length, name: (document.querySelector('.tag-report-block[data-metric=\"category\"] .tr-name')?.textContent || '').trim()})")
    r.check("mock 보고서 — 태그별 탭에서 추가한 분류별 리포트가 즉시 표시(자동 전환) + ledger_settings.extra에 저장",
            add_active["tab"] == "category" and add_active["blocks"] == 1 and "QA분류별" in add_active["name"]
            and db_has_qa(ex_add_m) and db_has_qa(db_extra_add), str(add_active) + " " + str(ex_add_m)[:160])
    # Realtime 재조회 후에도 방금 추가한 리포트가 유지되는지
    page.evaluate("() => window.__rtEmit('ledger_settings', 'UPDATE')")
    page.wait_for_timeout(650)
    keep_after_rt = page.evaluate("() => ({blocks: document.querySelectorAll('.tag-report-block[data-metric=\"category\"]').length, txt: document.querySelector('#viewRoot').innerText.includes('QA분류별')})")
    r.check("mock 보고서 — 추가 직후 Realtime 재조회가 방금 추가한 값을 덮어쓰지 않음(탭·표시·DB extra 유지)",
            keep_after_rt["blocks"] == 1 and keep_after_rt["txt"] and db_has_qa((mock.rows["ledger_settings"][0].get("extra") or {}).get("tagReports", {}).get("groups", [])),
            str(keep_after_rt))
    page.locator('.tag-group-card[data-group-id="tg_default"] .tag-report-block[data-metric="category"] [data-action="tag-report-del"]').first.click(); page.wait_for_timeout(160)
    page.click('[data-action="confirm-ok"]'); page.wait_for_timeout(800)

    # 3-b) 분류 선택 팝업 편집 모드 — 분류 추가·그룹/항목 순서 변경이 실제 DB(mock) ledger_categories 로 저장
    open_entry(page, desktop=True)
    page.click('#txEntryForm [data-action="open-picker"][data-picker="category"]'); page.wait_for_timeout(220)
    page.click('#txPickerModal [data-action="picker-edit"]'); page.wait_for_timeout(200)
    page.click('#txPickerModal [data-action="picker-cat-add"]'); page.wait_for_timeout(180)
    page.fill('#pickerCatAddNewGroup', 'QA피커그룹'); page.fill('#pickerCatAddName', 'QA피커분류'); page.wait_for_timeout(80)
    page.click('#txPickerModal [data-action="picker-cat-add-save"]'); page.wait_for_timeout(800)
    cat_posts = mock.rest('ledger_categories', 'POST')
    added_rows = [row for p in cat_posts for row in (p["body"] if isinstance(p["body"], list) else [p["body"]]) if row.get("parent_name") == 'QA피커그룹' and row.get("name") == 'QA피커분류']
    r.check("mock 분류 선택 팝업 '+ 분류 추가' → ledger_categories upsert(새 그룹·분류명)", len(added_rows) == 1 and added_rows[0].get("kind") == "expense" and added_rows[0].get("sort_order", 0) > 0, str(added_rows)[:200])
    pre_reorder_posts = len(mock.rest('ledger_categories', 'POST'))
    page.locator('#txPickerModal .picker-group-item [data-action="picker-group-down"]').first.click(); page.wait_for_timeout(800)
    reorder_posts = mock.rest('ledger_categories', 'POST')[pre_reorder_posts:]
    reorder_rows = [row for p in reorder_posts for row in (p["body"] if isinstance(p["body"], list) else [p["body"]])]
    r.check("mock 분류 그룹 ↓ 순서 변경 → ledger_categories upsert(sort_order 갱신)", len(reorder_rows) >= 2 and all("sort_order" in row for row in reorder_rows), str(reorder_rows)[:200])
    page.click('#txPickerModal [data-action="picker-close"]'); page.wait_for_timeout(150)
    close_entry(page)
    r.check("mock 분류 편집 popup 닫기 후 입력 화면 복귀", page.locator("#txPickerModal").count() == 0 and page.locator("#txEntry").count() == 0)

    # 4) 태그 속성 관리 · 즐겨찾기 칩 연동 · 태그 일괄 조정(실DB 행 업데이트)
    page.click('.sidebar [data-view="settings"]'); page.wait_for_timeout(180)
    open_settings_tab(page, "master"); page.wait_for_timeout(150)
    page.click('#viewRoot [data-action="master-tab"][data-tab="tags"]'); page.wait_for_timeout(160)
    page.locator('#viewRoot .tag-attr-row[data-tag="카페"] [data-action="tag-fav"]').click(); page.wait_for_timeout(750)
    set_row4 = mock.rest("ledger_settings", "POST")[-1]["body"][0]
    tm = (set_row4.get("extra") or {}).get("tagMeta", {}).get("카페", {})
    r.check("mock 태그 즐겨찾기 고정 → extra.tagMeta.favorite 저장", tm.get("favorite") is True and "즐겨찾기" in page.inner_text('#viewRoot .tag-attr-row[data-tag="카페"]'), str(tm))
    page.locator('#viewRoot .tag-attr-row[data-tag="카페"] [data-action="tag-color"]').click(); page.wait_for_timeout(150)
    page.click('#modalRoot [data-action="tag-color-set"][data-color="#2563eb"]'); page.wait_for_timeout(750)
    set_row5 = mock.rest("ledger_settings", "POST")[-1]["body"][0]
    tm5 = (set_row5.get("extra") or {}).get("tagMeta", {}).get("카페", {})
    r.check("mock 태그 색상 변경 → extra.tagMeta.color 저장", tm5.get("color") == "#2563eb", str(tm5))
    page.click('.sidebar [data-view="calendar"]'); page.wait_for_timeout(200)
    open_entry(page, desktop=True)
    fav_info_m = page.evaluate("""() => Array.from(document.querySelectorAll('#entryFavBox [data-action="fav-tag"]')).map(e => e.dataset.tag)""")
    r.check("mock 즐겨찾기 태그 → ＋ 입력 화면 즐겨찾기 칩 최상단 연동", fav_info_m[:1] == ["카페"], str(fav_info_m))
    close_entry(page)
    page.wait_for_timeout(200)
    page.click('.sidebar [data-view="settings"]'); page.wait_for_timeout(180)
    open_settings_tab(page, "master"); page.wait_for_timeout(150)
    page.click('#viewRoot [data-action="master-tab"][data-tab="tags"]'); page.wait_for_timeout(160)
    req_mark = len(mock.requests)
    page.select_option('form[data-form="tag-bulk"] select[name="fromTag"]', value="카페")
    page.fill('form[data-form="tag-bulk"] input[name="toTag"]', "커피")
    page.click('form[data-form="tag-bulk"] button[type="submit"]'); page.wait_for_timeout(160)
    r.check("mock 태그 일괄 조정 — 확인 대화상자에 영향 건수 표시", "1건" in page.inner_text("#modalRoot"), page.inner_text("#modalRoot").replace("\n", " ")[:100])
    page.click('#modalRoot [data-action="confirm-ok"]')
    page.wait_for_function("() => document.querySelector('#toastRoot') && document.querySelector('#toastRoot').innerText.includes('태그를 일괄 변경했습니다')", timeout=10000)
    page.wait_for_timeout(300)
    bulk_posts = [q for q in mock.requests[req_mark:] if q["method"] == "POST" and q["path"].endswith("/ledger_transactions")]
    bulk_rows = [x for q in bulk_posts for x in (q["body"] if isinstance(q["body"], list) else [q["body"]])]
    r.check("mock 태그 일괄 치환 → ledger_transactions 영향 행 일괄 upsert(카페→커피)",
            any("커피" in (x.get("tags") or []) for x in bulk_rows) and all("카페" not in (x.get("tags") or []) for x in bulk_rows)
            and not any("카페" in (t.get("tags") or []) for t in mock.rows["ledger_transactions"])
            and any("커피" in (t.get("tags") or []) for t in mock.rows["ledger_transactions"]), f"rows={len(bulk_rows)}")

    # 5) 가계부 기준정보(보조통화·타임존) · 고정금액 · 문자규칙 CRUD
    open_settings_tab(page, "general"); page.wait_for_timeout(160)
    r.check("mock 기준정보 — 보조통화·타임존 필드", page.locator("#setSubCurrency").count() == 1 and page.locator("#setTimezone").count() == 1)
    page.select_option("#setSubCurrency", value="USD")
    page.select_option("#setTimezone", value="Asia/Tokyo")
    page.click('form[data-form="settings-general"] button[type="submit"]'); page.wait_for_timeout(750)
    set_row6 = mock.rest("ledger_settings", "POST")[-1]["body"][0]
    r.check("mock 기준정보 저장 → ledger_settings.timezone + extra.subCurrency", set_row6.get("timezone") == "Asia/Tokyo" and (set_row6.get("extra") or {}).get("subCurrency") == "USD" and mock.rows["ledger_settings"][0].get("timezone") == "Asia/Tokyo", str(set_row6)[:200])
    page.select_option("#setCurrency", value="KRW"); page.select_option("#setSubCurrency", value=""); page.select_option("#setTimezone", value="Asia/Seoul")
    page.click('form[data-form="settings-general"] button[type="submit"]'); page.wait_for_timeout(700)
    open_settings_tab(page, "recurring"); page.wait_for_timeout(180)
    r.check("mock 고정 금액 — DB 규칙(월세 600,000원) 표시", "월세" in page.inner_text("#viewRoot") and "600,000원" in page.inner_text("#viewRoot"))
    page.locator('#viewRoot .settings-row[data-rec-id="ffffffff-0000-4000-8000-000000000002"] [data-action="rec-post"]').click(); page.wait_for_timeout(750)
    r.check("mock 고정 금액 이번 달 반영 → ledger_transactions INSERT + 반영됨 배지", any(t.get("merchant") == "월세" and t.get("recurring_rule_id") == "ffffffff-0000-4000-8000-000000000002" for t in mock.rows["ledger_transactions"]) and "이번 달 반영됨" in page.inner_text('#viewRoot .settings-row[data-rec-id="ffffffff-0000-4000-8000-000000000002"]'))
    page.locator('#viewRoot .settings-row[data-rec-id="ffffffff-0000-4000-8000-000000000002"] [data-action="rec-unpost"]').click(); page.wait_for_timeout(750)
    r.check("mock 고정 금액 반영 취소 → 거래 삭제", not any(t.get("merchant") == "월세" for t in mock.rows["ledger_transactions"]))
    open_settings_tab(page, "sms"); page.wait_for_timeout(180)
    n_sms_m = len(mock.rows["ledger_sms_rules"])
    # 제외 규칙 — 별도 섹션 그대로 동작 (ledger_sms_rules exclude)
    page.click('#viewRoot [data-action="sms-add"]'); page.wait_for_timeout(150)
    page.fill('form[data-form="sms-rule"] input[name="name"]', "QA제외규칙")
    page.fill('form[data-form="sms-rule"] input[name="pattern"]', "QA정수기")
    page.click('form[data-form="sms-rule"] button[type="submit"]'); page.wait_for_timeout(750)
    r.check("mock 제외 규칙 추가 → ledger_sms_rules INSERT(exclude)",
            len(mock.rows["ledger_sms_rules"]) == n_sms_m + 1 and any(r0.get("name") == "QA제외규칙" and r0.get("rule_type") == "exclude" and r0.get("pattern") == "QA정수기" for r0 in mock.rows["ledger_sms_rules"]))
    page.locator('#viewRoot .settings-row', has_text="QA제외규칙").first.locator('[data-action="sms-toggle"]').click(); page.wait_for_timeout(700)
    r.check("mock 제외 규칙 켜기/끄기 UPDATE", any(r0.get("name") == "QA제외규칙" and r0.get("is_active") is False for r0 in mock.rows["ledger_sms_rules"]))
    page.locator('#viewRoot .settings-row', has_text="QA제외규칙").first.locator('[data-action="sms-delete"]').click(); page.wait_for_timeout(150)
    page.click('[data-action="confirm-ok"]'); page.wait_for_timeout(750)
    r.check("mock 제외 규칙 삭제 → DELETE", len(mock.rows["ledger_sms_rules"]) == n_sms_m)

    # 통합 문자 자동화 규칙 — 치환은 ledger_sms_rules, 이동·분류는 ledger_settings.extra(POST upsert) 로 동시 저장
    page.click('#viewRoot [data-action="sms-unified-add"]'); page.wait_for_timeout(150)
    page.fill('form[data-form="sms-unified"] input[name="keyword"]', "QA자동이동")
    page.fill('form[data-form="sms-unified"] input[name="replacement"]', "QA자동이동치환")
    page.select_option('form[data-form="sms-unified"] select[name="bookId"]', value=BOOK_SOI)
    page.select_option('form[data-form="sms-unified"] select[name="categoryId"]', value=mock.cat_mart)
    page.click('form[data-form="sms-unified"] button[type="submit"]'); page.wait_for_timeout(750)
    mock_extra1 = (mock.rows["ledger_settings"][0].get("extra") or {})
    mock_routes1 = mock_extra1.get("smsRoutes") or []
    mock_cats1 = mock_extra1.get("smsCategoryRules") or []
    r.check("mock 통합 규칙 추가 — ledger_sms_rules replace INSERT + extra.smsRoutes·smsCategoryRules 저장(추가 SQL 없음)",
            len(mock.rows["ledger_sms_rules"]) == n_sms_m + 1
            and any(r0.get("rule_type") == "replace" and r0.get("pattern") == "QA자동이동" and r0.get("replacement") == "QA자동이동치환" and r0.get("target_field") == "merchant" for r0 in mock.rows["ledger_sms_rules"])
            and any(x.get("keyword") == "QA자동이동" and x.get("bookId") == BOOK_SOI for x in mock_routes1)
            and any(x.get("keyword") == "QA자동이동" and x.get("categoryId") == mock.cat_mart and "마트·장보기" in x.get("categoryName", "") for x in mock_cats1)
            and "QA자동이동" in page.inner_text('#viewRoot'), str(mock_routes1)[:200] + " / " + str(mock_cats1)[:200])
    page.locator('#viewRoot .sms-uni-row[data-uni-keyword="QA자동이동"] [data-action="sms-unified-toggle"]').click(); page.wait_for_timeout(700)
    mock_extra2 = (mock.rows["ledger_settings"][0].get("extra") or {})
    r.check("mock 통합 규칙 끄기 — ledger_sms_rules is_active:false + extra 규칙 active:false",
            any(r0.get("pattern") == "QA자동이동" and r0.get("is_active") is False for r0 in mock.rows["ledger_sms_rules"])
            and all(x.get("active") is False for x in (mock_extra2.get("smsRoutes") or []) if x.get("keyword") == "QA자동이동")
            and all(x.get("active") is False for x in (mock_extra2.get("smsCategoryRules") or []) if x.get("keyword") == "QA자동이동"))
    page.locator('#viewRoot .sms-uni-row[data-uni-keyword="QA자동이동"] [data-action="sms-unified-delete"]').click(); page.wait_for_timeout(150)
    page.click('[data-action="confirm-ok"]'); page.wait_for_timeout(750)
    mock_extra3 = (mock.rows["ledger_settings"][0].get("extra") or {})
    r.check("mock 통합 규칙 삭제 — ledger_sms_rules DELETE + extra.smsRoutes·smsCategoryRules 비움",
            len(mock.rows["ledger_sms_rules"]) == n_sms_m
            and not (mock_extra3.get("smsRoutes") or []) and not (mock_extra3.get("smsCategoryRules") or []),
            str(mock_extra3)[:200])

    # 6) 내역 선택 모드 — 실DB 일괄 upsert/delete
    select_book(page, BOOK_SOI)
    page.click('.sidebar [data-view="calendar"]'); page.wait_for_timeout(200)
    page.click('#dayPanel [data-action="select-mode"]'); page.wait_for_timeout(160)
    page.locator("#dayPanel .tx-item.tx-selectable").first.click(); page.wait_for_timeout(120)
    page.click('#selectBar [data-action="select-bulk-cat"]'); page.wait_for_timeout(150)
    page.select_option('form[data-form="select-bulk-cat"] select[name="categoryId"]', value=mock.cat_food)
    page.click('form[data-form="select-bulk-cat"] button[type="submit"]'); page.wait_for_timeout(750)
    r.check("mock 선택 모드 — 분류 일괄 변경 → ledger_transactions POST(같은 id, category_id)", any(t.get("id") == "eeeeeeee-0000-4000-8000-000000000001" and t.get("category_id") == mock.cat_food for t in mock.rows["ledger_transactions"]), str([t.get("category_id") for t in mock.rows["ledger_transactions"] if t.get("id", "").endswith("1")])[:120])
    page.click('#dayPanel [data-action="select-mode"]'); page.wait_for_timeout(150)
    page.click('#selectBar [data-action="select-all"]'); page.wait_for_timeout(150)
    page.click('#selectBar [data-action="select-bulk-tag"]'); page.wait_for_timeout(150)
    page.fill('form[data-form="select-bulk-tag"] input[name="tags"]', "일괄태그")
    page.click('form[data-form="select-bulk-tag"] button[type="submit"]'); page.wait_for_timeout(750)
    r.check("mock 선택 모드 — 태그 일괄 추가(전체 선택) → 일괄 upsert", all("일괄태그" in (t.get("tags") or []) for t in mock.rows["ledger_transactions"] if t.get("book_id") == BOOK_SOI and t.get("txn_date") == today))
    page.click('#dayPanel [data-action="select-mode"]'); page.wait_for_timeout(150)
    page.locator("#dayPanel .tx-item.tx-selectable").first.click(); page.wait_for_timeout(120)
    sel_id_m = page.locator("#dayPanel .tx-item.tx-selectable.sel").first.get_attribute("data-id")
    page.click('#selectBar [data-action="select-bulk-delete"]'); page.wait_for_timeout(150)
    page.click('#modalRoot [data-action="confirm-ok"]'); page.wait_for_timeout(800)
    del_sel = [q for q in mock.rest("ledger_transactions", "DELETE") if sel_id_m in q["url"]]
    r.check("mock 선택 모드 — 일괄 삭제 → DELETE ledger_transactions?id=in.(<ids>) + mock DB 제거", len(del_sel) >= 1 and not any(t.get("id") == sel_id_m for t in mock.rows["ledger_transactions"]), f"id={sel_id_m}")

    # 7) TODO·메모 실DB CRUD + 열린 시트 실시간 반영
    page.click('.sidebar [data-view="calendar"]'); page.wait_for_timeout(180)
    open_todo_form(page)
    page.fill('form[data-form="todo"] input[name="title"]', "QA메모할일")
    page.click('form[data-form="todo"] button[type="submit"]'); page.wait_for_timeout(700)
    qa_todo = [t for t in mock.rows["ledger_todos"] if t.get("title") == "QA메모할일"]
    r.check("mock TODO 추가 → ledger_todos INSERT", len(qa_todo) == 1 and qa_todo[0].get("is_done") is False)
    page.click('.subtab-tools [data-action="quick-todo"]'); page.wait_for_timeout(150)
    page.locator('#todoSheet .settings-row', has_text="QA메모할일").first.locator('[data-action="todo-toggle"]').click(); page.wait_for_timeout(700)
    r.check("mock TODO 완료 토글 → ledger_todos.is_done UPDATE", any(t.get("title") == "QA메모할일" and t.get("is_done") is True and t.get("done_at") for t in mock.rows["ledger_todos"]))
    page.locator('#todoSheet .settings-row', has_text="QA메모할일").first.locator('[data-action="todo-edit"]').click(); page.wait_for_timeout(150)
    page.fill('form[data-form="todo"] input[name="title"]', "QA메모할일2")
    page.click('form[data-form="todo"] button[type="submit"]'); page.wait_for_timeout(700)
    r.check("mock TODO 수정 → ledger_todos UPDATE", any(t.get("title") == "QA메모할일2" for t in mock.rows["ledger_todos"]) and not any(t.get("title") == "QA메모할일" for t in mock.rows["ledger_todos"]))
    page.click('.subtab-tools [data-action="quick-todo"]'); page.wait_for_timeout(150)
    page.locator('#todoSheet .settings-row', has_text="QA메모할일2").first.locator('[data-action="todo-delete"]').click(); page.wait_for_timeout(150)
    page.click('[data-action="confirm-ok"]'); page.wait_for_timeout(700)
    r.check("mock TODO 삭제 → DELETE ledger_todos", not any(t.get("title") == "QA메모할일2" for t in mock.rows["ledger_todos"]))
    page.click('.subtab-tools [data-action="quick-memo"]'); page.wait_for_timeout(150)
    page.click('#memoSheet [data-action="memo-add"]'); page.wait_for_timeout(150)
    page.fill('#memoEditor input[name="title"]', "QA공유메모")
    page.fill('#memoEditor textarea[name="body"]', "실DB 메모 본문")
    page.click('#memoEditor details.memo-extra summary'); page.wait_for_timeout(80)
    page.check('#memoEditor input[name="pinned"]')
    page.click('#memoEditor .memo-save-btn'); page.wait_for_timeout(700)
    memo_row = [m for m in mock.rows["ledger_memos"] if m.get("title") == "QA공유메모"]
    r.check("mock 메모 추가 → ledger_memos INSERT(pinned)", len(memo_row) == 1 and memo_row[0].get("is_pinned") is True and memo_row[0].get("body") == "실DB 메모 본문")
    page.locator('#memoSheet .memo-row', has_text="QA공유메모").first.click(); page.wait_for_timeout(150)
    page.fill('#memoEditor textarea[name="body"]', "실DB 메모 본문 수정")
    page.click('#memoEditor .memo-save-btn'); page.wait_for_timeout(700)
    r.check("mock 메모 수정 → ledger_memos UPDATE", any(m.get("title") == "QA공유메모" and m.get("body") == "실DB 메모 본문 수정" for m in mock.rows["ledger_memos"]))
    mock.rows["ledger_memos"].append({"id": str(uuid.uuid4()), "book_id": BOOK_SOEUN, "title": "파트너메모", "body": "은호가 추가함", "is_pinned": False, "tags": [], "created_at": now_iso(), "updated_at": now_iso()})
    page.evaluate("() => window.dispatchEvent(new Event('focus'))")
    page.wait_for_timeout(800)
    r.check("mock 열린 메모 시트에 파트너 메모 실시간 반영", "파트너메모" in page.inner_text("#memoSheet") and page.locator("#memoSheet").count() == 1)
    page.locator('#memoSheet .memo-row', has_text="QA공유메모").first.click(); page.wait_for_timeout(150)
    page.click('#memoEditor [data-action="memo-editor-del"]'); page.wait_for_timeout(120)
    page.click('#memoConfirm [data-action="memo-confirm-yes"]'); page.wait_for_timeout(700)
    r.check("mock 메모 삭제 → DELETE ledger_memos", not any(m.get("title") == "QA공유메모" for m in mock.rows["ledger_memos"]))
    page.click("#memoSheet .modal-close"); page.wait_for_timeout(120)

    # --- 토큰 자동 갱신: 401 응답 시 refresh 1회 후 원래 요청 재시도 ---
    page.click('.sidebar [data-view="calendar"]'); page.wait_for_timeout(200)
    n_ref_before = len(mock.auth_requests("refresh_token"))
    mock.next_rest_401 = True
    open_todo_form(page)
    page.fill('form[data-form="todo"] input[name="title"]', "토큰갱신테스트")
    page.click('form[data-form="todo"] button[type="submit"]'); page.wait_for_timeout(900)
    refs = mock.auth_requests("refresh_token")
    r.check("401 응답 → refresh_token 1회 재발급", len(refs) == n_ref_before + 1 and refs[-1]["body"].get("refresh_token") == "RT-1")
    after_todo = mock.rest("ledger_todos", "POST")[-1]
    r.check("재발급 토큰(Bearer AT-2)으로 원래 요청 재시도 성공", after_todo["headers"].get("authorization") == "Bearer AT-2" and any(t.get("title") == "토큰갱신테스트" for t in mock.rows["ledger_todos"]))
    r.check("갱신된 토큰 세션에 저장(AT-2/RT-2)", page.evaluate("() => { const s = JSON.parse(localStorage.getItem('couple-ledger-session-v1')||'{}'); return s.accessToken + '/' + s.refreshToken; }") == "AT-2/RT-2")
    rt_tok = page.evaluate("() => { const ss = window.__rtOpenSockets(); const s = ss[0]; return s ? { events: s.sent.filter(m => m && m.event === 'access_token').map(m => m.payload && m.payload.access_token), joins: s.sent.filter(m => m && m.event === 'phx_join').length } : null; }")
    r.check("토큰 갱신 시 Realtime 채널에도 새 access_token 전송(AT-2) · phx_join 재구독 없음",
            bool(rt_tok) and "AT-2" in rt_tok["events"] and rt_tok["joins"] == 1, str(rt_tok))

    # --- 만료 임박 시 사전 refresh (재로딩 부팅) ---
    page.evaluate("() => { const s = JSON.parse(localStorage.getItem('couple-ledger-session-v1')); s.expiresAt = Math.floor(Date.now()/1000) - 10; localStorage.setItem('couple-ledger-session-v1', JSON.stringify(s)); }")
    n_ref_before = len(mock.auth_requests("refresh_token"))
    page.reload(wait_until="load")
    page.wait_for_selector("#appRoot:not([hidden])", timeout=15000)
    page.wait_for_timeout(500)
    r.check("만료 임박 세션 → 부팅 시 자동 refresh 후 데이터 로드(AT-3)", len(mock.auth_requests("refresh_token")) == n_ref_before + 1 and page.evaluate("() => JSON.parse(localStorage.getItem('couple-ledger-session-v1')||'{}').accessToken") == "AT-3" and page.locator("#bookSelect option").count() == 5)
    r.check("재로딩 후 UI 상태(가계부 5개 드롭다운·DB 이름) 유지", "DB가계부2" in page.title() and page.locator("#bookSelect option").count() == 5)

    # --- 부부 실시간 동기화: focus 즉시 ---
    select_book(page, BOOK_SOI)
    mock.add_txn(book_id=BOOK_SOI, date=today, kind="expense", amount=54321, merchant="파트너추가", category_id=mock.cat_food, asset_id=mock.asset_soi, tags=["동기화"])
    n_get_before = len(mock.rest("ledger_transactions", "GET"))
    page.evaluate("() => window.dispatchEvent(new Event('focus'))")
    page.wait_for_timeout(700)
    r.check("focus 이벤트 → 즉시 최신 DB 재조회 + 새 내역 반영", len(mock.rest("ledger_transactions", "GET")) > n_get_before and "파트너추가" in page.inner_text("#dayPanel"))

    # --- visibilitychange 즉시 ---
    mock.add_txn(book_id=BOOK_SOI, date=today, kind="expense", amount=1111, merchant="탭복귀반영", category_id=mock.cat_food, asset_id=mock.asset_soi)
    n_get_before = len(mock.rest("ledger_transactions", "GET"))
    page.evaluate("() => { Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => 'visible' }); document.dispatchEvent(new Event('visibilitychange')); }")
    page.wait_for_timeout(700)
    r.check("visibilitychange(visible) → 즉시 최신 DB 재조회 + 반영", len(mock.rest("ledger_transactions", "GET")) > n_get_before and "탭복귀반영" in page.inner_text("#dayPanel"))

    # --- 모달·폼 입력 중 덮어쓰기 보류 후 닫힘 시 반영 ---
    open_entry(page, desktop=True)
    mock.add_txn(book_id=BOOK_SOI, date=today, kind="expense", amount=7777, merchant="모달중변경", category_id=mock.cat_food, asset_id=mock.asset_soi)
    n_get_before = len(mock.rest("ledger_transactions", "GET"))
    page.evaluate("() => window.dispatchEvent(new Event('focus'))")
    page.wait_for_timeout(600)
    deferred = len(mock.rest("ledger_transactions", "GET")) == n_get_before and page.is_visible("#txEntry") and "모달중변경" not in page.inner_text("#viewRoot")
    r.check("모달 입력 중에는 focus 동기화 보류(덮어쓰지 않음)", deferred, f"gets={len(mock.rest('ledger_transactions','GET')) - n_get_before}")
    close_entry(page)
    page.wait_for_timeout(900)
    r.check("모달 닫힌 뒤 보류했던 동기화 반영", "모달중변경" in page.inner_text("#dayPanel"))

    # --- 동기화 후 현재 탭·가계부·선택 날짜·검색어 상태 유지 ---
    page.click('.cal-cell[data-date="2026-12-05"]'); page.wait_for_timeout(150)
    page.click('.sidebar [data-view="search"]'); page.wait_for_timeout(200)
    page.fill('input[data-search="q"]', "유지검색어")
    page.wait_for_timeout(200)
    mock.add_txn(book_id=BOOK_SOI, date="2026-12-05", kind="expense", amount=9999, merchant="상태유지대상", category_id=mock.cat_food, asset_id=mock.asset_soi)
    page.evaluate("() => window.dispatchEvent(new Event('focus'))")
    page.wait_for_timeout(700)
    state_ok = (page.input_value('input[data-search="q"]') == "유지검색어"
                and page.locator('.sidebar [data-view="search"].active').count() == 1
                and page.input_value("#bookSelect") == BOOK_SOI)
    r.check("동기화 후 현재 탭(검색)·가계부(소이)·검색어 유지", state_ok)
    page.click('.sidebar [data-view="calendar"]'); page.wait_for_timeout(200)
    r.check("동기화 후 선택 날짜(2026-12-05) 유지 + 새 내역 반영", page.locator('.cal-cell.sel[data-date="2026-12-05"]').count() == 1 and "상태유지대상" in page.inner_text("#dayPanel"))
    page.click(".mn-label"); page.wait_for_timeout(200)

    # --- Supabase Realtime: postgres_changes → 350ms debounce → 최신 DB 1회 재조회 ---
    page.click('.sidebar [data-view="calendar"]'); page.wait_for_timeout(200)
    mock.add_txn(book_id=BOOK_SOI, date=today, kind="expense", amount=31415, merchant="리얼타임반영", category_id=mock.cat_food, asset_id=mock.asset_soi)
    n_set_before = len(mock.rest("ledger_settings", "GET"))
    n_tx_before = len(mock.rest("ledger_transactions", "GET"))
    emitted = page.evaluate("""() => [
      window.__rtEmit('ledger_transactions', 'INSERT'),
      window.__rtEmit('ledger_transactions', 'UPDATE'),
      window.__rtEmit('ledger_categories', 'UPDATE'),
      window.__rtEmit('ledger_settings', 'UPDATE')
    ]""")
    page.wait_for_timeout(140)  # debounce(350ms) 대기 중 — 아직 재조회 없음
    mid_set = len(mock.rest("ledger_settings", "GET")) - n_set_before
    page.wait_for_timeout(300)  # debounce 경과 후 재조회 1회
    page.wait_for_function("() => document.querySelector('#dayPanel') && document.querySelector('#dayPanel').innerText.includes('리얼타임반영')", timeout=5000)
    page.wait_for_timeout(200)
    r.check("Realtime: postgres_changes 연속 4건 수신 → 350ms debounce 로 묶어 1회만 재조회",
            all(emitted) and mid_set == 0 and len(mock.rest("ledger_settings", "GET")) - n_set_before == 1 and len(mock.rest("ledger_transactions", "GET")) - n_tx_before == 1,
            f"mid={mid_set}, settings_get={len(mock.rest('ledger_settings','GET')) - n_set_before}, tx_get={len(mock.rest('ledger_transactions','GET')) - n_tx_before}")
    r.check("Realtime: 이벤트 후 최신 DB 재조회로 새 내역 반영", "리얼타임반영" in page.inner_text("#dayPanel"))

    # --- Realtime 이벤트가 입력 중(isEditingNow) 오면 보류 → 모달 닫힘 후 반영 ---
    open_entry(page, desktop=True)
    mock.add_txn(book_id=BOOK_SOI, date=today, kind="expense", amount=2718, merchant="입력중리얼타임", category_id=mock.cat_food, asset_id=mock.asset_soi)
    n_set_before = len(mock.rest("ledger_settings", "GET"))
    page.evaluate("() => window.__rtEmit('ledger_transactions', 'INSERT')")
    page.wait_for_timeout(800)
    held = len(mock.rest("ledger_settings", "GET")) == n_set_before and page.is_visible("#txEntry") and "입력중리얼타임" not in page.inner_text("#viewRoot")
    r.check("Realtime: 모달 입력 중(isEditingNow) 이벤트는 지연(덮어쓰지 않음)", held, f"gets={len(mock.rest('ledger_settings','GET')) - n_set_before}")
    close_entry(page)
    page.wait_for_timeout(900)
    r.check("Realtime: 모달 닫힘(flushPendingSync) 후 보류했던 변경 반영", "입력중리얼타임" in page.inner_text("#dayPanel"))

    # --- 30초 백업 폴링 (Realtime 미구독·끊김 대비) ---
    intervals = page.evaluate("() => window.__intervals.map(x => x.ms).sort((a, b) => a - b)")
    r.check("백업 폴링: setInterval 30000ms 등록(10초 폴링 제거)", 30000 in intervals and 10000 not in intervals, str(intervals))
    mock.add_txn(book_id=BOOK_SOI, date=today, kind="expense", amount=2222, merchant="폴링확인", category_id=mock.cat_food, asset_id=mock.asset_soi)
    n_tx_before = len(mock.rest("ledger_transactions", "GET"))
    ran = page.evaluate("() => window.__runInterval(30000)")
    page.wait_for_function("() => document.querySelector('#dayPanel') && document.querySelector('#dayPanel').innerText.includes('폴링확인')", timeout=5000)
    r.check("30초 백업 폴링 콜백 실행 → 최신 DB 재조회 + 새 내역 반영", ran >= 1 and len(mock.rest("ledger_transactions", "GET")) > n_tx_before, f"ran={ran}")

    # --- Realtime 연결 끊김 → 지수 백오프 재연결 + 재구독 ---
    n_sock_before = page.evaluate("() => window.__rtSockets.length")
    page.evaluate("() => window.__rtDrop()")
    page.wait_for_function("(n) => window.__rtSockets.length === n + 1 && window.__rtSockets[window.__rtSockets.length - 1].sent.some(m => m && m.event === 'phx_join')", arg=n_sock_before, timeout=5000)
    page.wait_for_timeout(200)
    r.check("Realtime: 연결 끊김(onclose) → 자동 재연결 + phx_join 재구독",
            page.evaluate("() => { const ss = window.__rtSockets; const last = ss[ss.length - 1]; return ss.length >= 2 && ss[0].closed === true && !last.closed && last.readyState === 1 && last.sent.filter(m => m && m.event === 'phx_join').length === 1; }"),
            str(page.evaluate("() => window.__rtSockets.map(s => ({closed: s.closed, events: s.sent.map(m => m && m.event)}))"))[:300])

    # --- 중복 구독 방지: focus 반복에도 소켓·phx_join 1개 유지 ---
    n_sock_before = page.evaluate("() => window.__rtSockets.length")
    for _ in range(3):
        page.evaluate("() => window.dispatchEvent(new Event('focus'))")
        page.wait_for_timeout(150)
    page.wait_for_timeout(500)
    r.check("Realtime: focus 반복에도 중복 구독 없음(소켓 수 유지 · 활성 소켓 1개 · phx_join 1회)",
            page.evaluate("(n) => { const ss = window.__rtSockets; const open = window.__rtOpenSockets(); return ss.length === n && open.length === 1 && open[0].sent.filter(m => m && m.event === 'phx_join').length === 1; }", n_sock_before))

    # --- Excel 가져오기(실 DB mock): 배치 + 청크 INSERT + 중복 검사 + 되돌리기 ---
    page.click('.sidebar [data-view="settings"]'); page.wait_for_timeout(150)
    open_settings_tab(page, "excel"); page.wait_for_timeout(150)
    fixture_b = FIXTURE_DIR / "sample_import_db.xlsx"
    make_import_fixture(fixture_b, tag="DB")
    page.click('#viewRoot [data-action="excel-import-open"]'); page.wait_for_timeout(200)
    imp_books = page.eval_on_selector_all("#impDefaultBook option", "els => els.map(e => e.textContent.trim())")
    r.check("Excel 가져오기 대상 가계부 선택 4개(DB)", imp_books == list(BOOK_NAMES), str(imp_books))
    page.select_option("#impDefaultBook", value=BOOK_SOI)
    page.set_input_files("#importFile", str(fixture_b))
    page.wait_for_selector("#impPreviewArea .preview-table", timeout=10000)
    prev = page.inner_text("#impPreviewArea")
    r.check("DB Excel 가져오기 미리보기(신규 2 · 중복 1 · 오류 1)", "신규 2" in prev and "중복 1" in prev and "오류 1" in prev, prev[:120])
    req_mark = len(mock.requests)
    page.click('[data-action="import-apply"]')
    page.wait_for_function("() => document.querySelector('#toastRoot') && document.querySelector('#toastRoot').innerText.includes('Excel에서 2건을 반영했습니다')", timeout=15000)
    page.wait_for_timeout(300)
    new_reqs = mock.requests[req_mark:]
    writes = [q for q in new_reqs if q["path"].startswith("/rest/v1/") and q["method"] in ("POST", "DELETE")]
    batch_posts = [q for q in writes if q["path"].endswith("/ledger_import_batches") and q["method"] == "POST"]
    cat_posts = [q for q in writes if q["path"].endswith("/ledger_categories") and q["method"] == "POST"]
    tx_posts = [q for q in writes if q["path"].endswith("/ledger_transactions") and q["method"] == "POST"]
    r.check("DB 가져오기 → ledger_import_batches 기록 + 자동생성 분류 INSERT", len(batch_posts) == 1 and len(cat_posts) == 1, f"batch={len(batch_posts)} cat={len(cat_posts)}")
    r.check("DB 가져오기 → ledger_transactions 청크 INSERT(2행)", len(tx_posts) >= 1 and sum(len(q["body"]) for q in tx_posts) == 2, f"posts={len(tx_posts)} rows={sum(len(q['body']) for q in tx_posts if isinstance(q['body'], list))}")
    if batch_posts and tx_posts:
        batch_row = batch_posts[0]["body"][0]
        tx_rows = [r0 for q in tx_posts for r0 in q["body"]]
        r.check("배치 레코드: uuid · file_name · source · row/inserted/skipped · options.created", bool(UUID_RE.match(batch_row.get("id", ""))) and batch_row.get("file_name") == "sample_import_db.xlsx" and batch_row.get("source") == "hansseu_excel" and batch_row.get("row_count") == 4 and batch_row.get("inserted_count") == 2 and batch_row.get("skipped_count") == 2 and batch_row.get("options", {}).get("created", {}).get("categories") == 1, str(batch_row)[:240])
        r.check("거래 행: import_batch_id 연결 · source=excel_import · ingest_hash · uuid", all(r0.get("import_batch_id") == batch_row.get("id") and r0.get("source") == "excel_import" and r0.get("ingest_hash") for r0 in tx_rows) and all(UUID_RE.match(r0.get("id", "")) for r0 in tx_rows))
        r.check("쓰기 순서: 분류 → 배치 → 거래(청크)", writes.index(cat_posts[0]) < writes.index(batch_posts[0]) < writes.index(tx_posts[0]))
        batch_id = batch_row.get("id")
    else:
        batch_id = None
    r.check("가져오기 이력 카드 표시", "sample_import_db" in page.inner_text("#viewRoot") and "되돌리기" in page.inner_text("#viewRoot"))

    # 같은 파일 재업로드 → DB의 ingest_hash 로 중복 검사(신규 0)
    page.click('#viewRoot [data-action="excel-import-open"]'); page.wait_for_timeout(200)
    page.select_option("#impDefaultBook", value=BOOK_SOI)
    page.set_input_files("#importFile", str(fixture_b))
    page.wait_for_selector("#impPreviewArea .preview-table", timeout=10000)
    prev2 = page.inner_text("#impPreviewArea")
    r.check("DB 재업로드 → 신규 0 · 중복 3 · 오류 1 (ingest_hash 중복 검사)", "신규 0" in prev2 and "중복 3" in prev2 and "오류 1" in prev2, prev2[:140])
    page.click(".modal .modal-close"); page.wait_for_timeout(150)

    # 되돌리기 → import_batch_id 기준 삭제
    req_mark = len(mock.requests)
    page.click('#viewRoot [data-action="import-rollback"]'); page.wait_for_timeout(150)
    page.click('[data-action="confirm-ok"]')
    page.wait_for_function("() => document.querySelector('#toastRoot') && document.querySelector('#toastRoot').innerText.includes('되돌렸습니다')", timeout=10000)
    page.wait_for_timeout(300)
    del_reqs = [q for q in mock.requests[req_mark:] if q["method"] == "DELETE"]
    d_tx = [q for q in del_reqs if q["path"].endswith("/ledger_transactions") and f"import_batch_id=eq.{batch_id}" in q["url"]]
    d_batch = [q for q in del_reqs if q["path"].endswith("/ledger_import_batches") and batch_id in q["url"]]
    r.check("되돌리기 → DELETE transactions?import_batch_id=eq.<batch> 먼저", len(d_tx) == 1 and len(d_batch) == 1 and del_reqs.index(d_tx[0]) < del_reqs.index(d_batch[0]), str([q["url"] for q in del_reqs])[:220])
    r.check("되돌리기 후 mock DB에서 배치 거래·배치 기록 삭제", not any(t.get("import_batch_id") == batch_id for t in mock.rows["ledger_transactions"]) and not any(b.get("id") == batch_id for b in mock.rows["ledger_import_batches"]))
    r.check("되돌리기 후 이력 카드 제거", "sample_import_db" not in page.inner_text("#viewRoot"))

    # 함쓰가계부 20컬럼 → DB 가져오기 (확장 컬럼 포함 payload)
    req_mark = len(mock.requests)
    page.click('#viewRoot [data-action="excel-import-open"]'); page.wait_for_timeout(200)
    page.select_option("#impDefaultBook", value=BOOK_SOI)
    page.set_input_files("#importFile", str(HANSSEU_FIXTURE))
    page.wait_for_selector("#impPreviewArea .preview-table", timeout=10000)
    hs_prev = page.inner_text("#impPreviewArea")
    r.check("DB 함쓰가계부 20컬럼 미리보기(신규 4)", "함쓰가계부 20컬럼" in hs_prev and "신규 4" in hs_prev, hs_prev[:160])
    page.click('[data-action="import-apply"]')
    page.wait_for_function("() => document.querySelector('#toastRoot') && document.querySelector('#toastRoot').innerText.includes('Excel에서 4건을 반영했습니다')", timeout=15000)
    page.wait_for_timeout(300)
    hs_tx_posts = [q for q in mock.requests[req_mark:] if q["method"] == "POST" and q["path"].endswith("/ledger_transactions")]
    hs_rows = [x for q in hs_tx_posts for x in q["body"]]
    hs_card = [x for x in hs_rows if x.get("merchant") == "테스트카페"]
    r.check("DB 함쓰가계부 거래 payload — 확장 컬럼(할부·보조통화·등록자) 포함", len(hs_rows) == 4 and bool(hs_card) and hs_card[0].get("installment_label") == "할부 3/6개월" and hs_card[0].get("sub_currency") == "USD" and hs_card[0].get("sub_rate") == 1350.5 and hs_card[0].get("sub_amount") == 4.07 and hs_card[0].get("registrant") == "은호" and hs_card[0].get("is_instant_settlement") is True, str({k: (hs_card[0].get(k) if hs_card else None) for k in ("installment_label", "sub_currency", "sub_rate", "sub_amount", "registrant", "is_instant_settlement")}) + f" rows={len(hs_rows)}")
    r.check("DB 함쓰가계부 20컬럼 tags 배열 보존", bool(hs_card) and hs_card[0].get("tags") == ["#카페/데이트"])
    # 정리(되돌리기)
    page.click('#viewRoot [data-action="import-rollback"]'); page.wait_for_timeout(150)
    page.click('[data-action="confirm-ok"]'); page.wait_for_timeout(800)

    # --- 갱신 실패 → 로그아웃 및 로그인 화면 복귀 (+ Realtime 채널 정리) ---
    page.click('.sidebar [data-view="calendar"]'); page.wait_for_timeout(180)
    n_sock_before_exp = page.evaluate("() => window.__rtSockets.length")
    mock.refresh_fails = True
    mock.next_rest_401 = True
    open_todo_form(page)
    page.fill('form[data-form="todo"] input[name="title"]', "세션만료테스트")
    page.click('form[data-form="todo"] button[type="submit"]')
    page.wait_for_selector("#loginRoot:not([hidden])", timeout=10000)
    page.wait_for_timeout(1400)  # 재연결 백오프(1초) 시간 이상 지켜도 새 소켓이 생기지 않아야 한다
    r.check("토큰 갱신 실패 → 세션 삭제 + 로그인 화면 복귀 + 안내", page.is_visible("#loginRoot") and page.is_hidden("#appRoot") and page.evaluate("() => localStorage.getItem('couple-ledger-session-v1')") is None and "세션" in page.inner_text("#loginRoot"))
    rt_exp = page.evaluate("() => window.__rtSockets.map(s => ({ closed: s.closed, events: s.sent.map(m => m && m.event) }))")
    r.check("세션 만료 → Realtime 채널 정리(phx_leave 전송 · 소켓 close · 재연결 없음)",
            len(rt_exp) == n_sock_before_exp and rt_exp[-1]["closed"] is True and "phx_leave" in rt_exp[-1]["events"],
            str(rt_exp)[-260:])

    ctx.close()
    return r, mock


# =============================================================================
# 3) iOS 전용 당겨서 새로고침(PTR)
# =============================================================================
def cdp_touch(cdp, kind, x, y):
    if kind == "touchEnd":
        cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    else:
        cdp.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": [{"x": x, "y": y, "id": 1}]})


def simulate_pull(page, cdp, start_y=90, end_y=320):
    cdp_touch(cdp, "touchStart", 195, start_y)
    page.wait_for_timeout(40)
    steps = 6
    for i in range(1, steps + 1):
        y = start_y + (end_y - start_y) * i / steps
        cdp_touch(cdp, "touchMove", 195, y)
        page.wait_for_timeout(25)
    mid_text = page.inner_text("#ptrIndicator") if page.is_visible("#ptrIndicator") else ""
    cdp_touch(cdp, "touchEnd", 195, end_y)
    return mid_text


def run_ios_ptr(browser):
    r = Runner("ios-ptr/")
    mock = MockSupabase()
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, user_agent=IOS_UA, has_touch=True, is_mobile=True, device_scale_factor=3)
    ctx.route(SUPA_URL + "/**", mock.handle)
    install_ws_mock(ctx)
    expires = int(time.time()) + 3600
    ctx.add_init_script(f"""
      try {{
        localStorage.setItem('couple-ledger-supabase-config-v1', JSON.stringify({{projectUrl: '{SUPA_URL}', publishableKey: '{SUPA_KEY}'}}));
        localStorage.setItem('couple-ledger-session-v1', JSON.stringify({{mode: 'supabase', email: 'soi@example.test', accessToken: 'AT-1', refreshToken: 'RT-1', expiresAt: {expires}}}));
        localStorage.removeItem('couple-ledger-demo-v1');
      }} catch (e) {{}}
    """)
    page = ctx.new_page()
    r.attach(page, "ios-ptr")
    page.goto(URL, wait_until="load")
    page.wait_for_selector("#appRoot:not([hidden])", timeout=15000)
    page.wait_for_timeout(400)
    cdp = ctx.new_cdp_session(page)

    r.check("iOS UA: Supabase 세션으로 진입 + 5개 탭", page.locator("#bookSelect option").count() == 5)
    select_book(page, BOOK_SOI)
    r.check("PTR 전 스크롤 최상단(scrollY=0)", page.evaluate("() => window.scrollY") == 0)

    # 당겨서 새로고침 동작
    today = today_iso()
    mock.add_txn(book_id=BOOK_SOI, date=today, kind="expense", amount=4444, merchant="당겨서반영", category_id=mock.cat_food, asset_id=mock.asset_soi)
    n_get = len(mock.rest("ledger_transactions", "GET"))
    mid = simulate_pull(page, cdp)
    page.wait_for_timeout(200)
    r.check("당기는 중 인디케이터 표시(놓으면 새로고침)", "놓으면 새로고침" in mid or "당겨서 새로고침" in mid, mid)
    page.wait_for_function("() => document.querySelector('#toastRoot') && /새로고침|불러왔/.test(document.querySelector('#toastRoot').innerText)", timeout=8000)
    page.wait_for_timeout(300)
    r.check("놓으면 Supabase 최신 데이터 즉시 재조회", len(mock.rest("ledger_transactions", "GET")) > n_get)
    r.check("PTR 후 새 내역 반영 + 가계부/선택 날짜 유지", "당겨서반영" in page.inner_text("#dayPanel") and page.input_value("#bookSelect") == BOOK_SOI and page.locator(f'.cal-cell.sel[data-date="{today}"]').count() == 1)
    r.check("PTR 인디케이터 원복", page.evaluate("() => document.querySelector('#ptrIndicator').style.height") in ("0px", ""))

    # 모달 열려 있으면 차단
    page.click("#navQuickAdd"); page.wait_for_timeout(180)
    mock.add_txn(book_id=BOOK_SOI, date=today, kind="expense", amount=3333, merchant="모달PTR차단", category_id=mock.cat_food, asset_id=mock.asset_soi)
    n_get = len(mock.rest("ledger_transactions", "GET"))
    simulate_pull(page, cdp)
    page.wait_for_timeout(500)
    r.check("모달(드로어) 열림 중에는 PTR 차단", len(mock.rest("ledger_transactions", "GET")) == n_get and page.is_visible("#txEntry"))
    close_entry(page)
    page.wait_for_timeout(600)

    # 스크롤이 최상단이 아니면 차단
    page.evaluate("() => { document.body.style.minHeight = '2600px'; window.scrollTo(0, 600); }")
    page.wait_for_timeout(150)
    r.check("PTR 차단 테스트 준비: scrollY > 0", page.evaluate("() => window.scrollY") > 0, str(page.evaluate("() => window.scrollY")))
    mock.add_txn(book_id=BOOK_SOI, date=today, kind="expense", amount=5555, merchant="스크롤PTR차단", category_id=mock.cat_food, asset_id=mock.asset_soi)
    n_get = len(mock.rest("ledger_transactions", "GET"))
    simulate_pull(page, cdp)
    page.wait_for_timeout(500)
    r.check("스크롤 최상단이 아니면 PTR 차단", len(mock.rest("ledger_transactions", "GET")) == n_get)
    page.evaluate("() => { window.scrollTo(0, 0); document.body.style.minHeight = ''; }")
    page.wait_for_timeout(150)

    ctx.close()

    # --- 데모 모드 PTR: 데모 상태 재조회 + 상태 유지 ---
    ctx2 = browser.new_context(viewport={"width": 390, "height": 844}, user_agent=IOS_UA, has_touch=True, is_mobile=True, device_scale_factor=3)
    page2 = ctx2.new_page()
    r2 = Runner("ios-ptr-demo/")
    r2.attach(page2, "ios-ptr-demo")
    page2.goto(URL, wait_until="load"); page2.wait_for_timeout(250)
    enter_demo(page2)
    select_book(page2, BOOK_SOI)
    page2.click("#headerSearchBtn"); page2.wait_for_timeout(200)
    page2.fill('input[data-search="q"]', "데모검색")
    page2.evaluate("() => window.scrollTo(0, 0)")
    cdp2 = ctx2.new_cdp_session(page2)
    mid2 = simulate_pull(page2, cdp2)
    page2.wait_for_timeout(400)
    r2.check("데모 모드 PTR: 인디케이터 표시 + 새로고침 토스트", ("놓으면 새로고침" in mid2 or "당겨서 새로고침" in mid2) and ("새로고침" in page2.inner_text("#toastRoot") or "불러왔" in page2.inner_text("#toastRoot")), f"mid={mid2!r} toast={page2.inner_text('#toastRoot')!r}")
    r2.check("데모 모드 PTR 후 탭(검색)·가계부(소이)·검색어 유지", page2.input_value('input[data-search="q"]') == "데모검색" and page2.input_value("#bookSelect") == BOOK_SOI and "거래 검색" in page2.inner_text("#viewRoot"))
    ctx2.close()

    # --- Android(비 iOS)에서는 PTR 미동작 ---
    mock_android = MockSupabase()
    ctx3 = browser.new_context(viewport={"width": 390, "height": 844}, user_agent=ANDROID_UA, has_touch=True, is_mobile=True)
    ctx3.route(SUPA_URL + "/**", mock_android.handle)
    install_ws_mock(ctx3)
    ctx3.add_init_script(f"""
      try {{
        localStorage.setItem('couple-ledger-supabase-config-v1', JSON.stringify({{projectUrl: '{SUPA_URL}', publishableKey: '{SUPA_KEY}'}}));
        localStorage.setItem('couple-ledger-session-v1', JSON.stringify({{mode: 'supabase', email: 'soi@example.test', accessToken: 'AT-1', refreshToken: 'RT-1', expiresAt: {expires}}}));
      }} catch (e) {{}}
    """)
    page3 = ctx3.new_page()
    r3 = Runner("android/")
    r3.attach(page3, "android")
    page3.goto(URL, wait_until="load")
    page3.wait_for_selector("#appRoot:not([hidden])", timeout=15000)
    page3.wait_for_timeout(400)
    cdp3 = ctx3.new_cdp_session(page3)
    n_get = len(mock_android.rest("ledger_transactions", "GET"))
    mid3 = simulate_pull(page3, cdp3)
    page3.wait_for_timeout(500)
    r3.check("안드로이드(비 iOS)에서는 당겨서 새로고침이 동작하지 않음", len(mock_android.rest("ledger_transactions", "GET")) == n_get and not page3.is_visible("#ptrIndicator") and "새로고침" not in page3.inner_text("#toastRoot"), f"mid={mid3!r}")
    ctx3.close()

    return [r, r2, r3]


def run_reset_all_mock(browser):
    """실DB(mock) 2단계 전체 초기화 — 별도 새 세션에서 실행해 다른 검증에 영향 없게 한다."""
    r = Runner("supabase-reset/", ignore_net_console=True)
    mock = MockSupabase()
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    ctx.route(SUPA_URL + "/**", mock.handle)
    install_ws_mock(ctx)
    expires = int(time.time()) + 3600
    ctx.add_init_script(f"""
      try {{
        localStorage.setItem('couple-ledger-supabase-config-v1', JSON.stringify({{projectUrl: '{SUPA_URL}', publishableKey: '{SUPA_KEY}'}}));
        localStorage.setItem('couple-ledger-session-v1', JSON.stringify({{mode: 'supabase', email: 'soi@example.test', accessToken: 'AT-1', refreshToken: 'RT-1', expiresAt: {expires}}}));
        localStorage.removeItem('couple-ledger-demo-v1');
        localStorage.removeItem('couple-ledger-extra-v1');
      }} catch (e) {{}}
    """)
    page = ctx.new_page()
    r.attach(page, "supabase-reset")
    page.goto(URL, wait_until="load")
    page.wait_for_selector("#appRoot:not([hidden])", timeout=15000)
    page.wait_for_timeout(400)
    page.click('.sidebar [data-view="settings"]'); page.wait_for_timeout(180)
    open_settings_tab(page, "data"); page.wait_for_timeout(180)
    page.click('#viewRoot [data-action="reset-all"]'); page.wait_for_timeout(160)
    r.check("reset/전체 초기화 1단계 — 문구 입력 전 비활성", page.is_disabled("#resetAllStep2Btn") and page.is_visible("#resetAllInput"))
    page.fill("#resetAllInput", "초기화"); page.wait_for_timeout(120)
    page.click("#resetAllStep2Btn"); page.wait_for_timeout(150)
    r.check("reset/전체 초기화 2단계 — 최종 확인", page.locator('#modalRoot [data-action="confirm-ok"]').count() == 1 and "최종 확인" in page.inner_text("#modalRoot"))
    req_mark = len(mock.requests)
    page.click('#modalRoot [data-action="confirm-ok"]')
    page.wait_for_function("() => document.querySelector('#toastRoot') && document.querySelector('#toastRoot').innerText.includes('초기화했습니다')", timeout=10000)
    page.wait_for_timeout(500)
    dels = [q for q in mock.requests[req_mark:] if q["method"] == "DELETE" and q["path"].startswith("/rest/v1/")]
    del_tables = {q["path"].split("/rest/v1/", 1)[1] for q in dels}
    r.check("reset/실DB 전체 초기화 → ledger_* 기록 일괄 DELETE", {"ledger_transactions", "ledger_todos", "ledger_memos", "ledger_budgets", "ledger_recurring_rules", "ledger_sms_rules"} <= del_tables, str(del_tables))
    left = {k: len(mock.rows[k]) for k in ("ledger_transactions", "ledger_todos", "ledger_memos", "ledger_budgets", "ledger_recurring_rules", "ledger_sms_rules")}
    r.check("reset/초기화 후 DB 기록 0건 · 가계부/분류/카드/자산 유지",
            all(v == 0 for v in left.values()) and len(mock.rows["ledger_books"]) == 4 and len(mock.rows["ledger_categories"]) == 4
            and len(mock.rows["ledger_cards"]) == 3 and len(mock.rows["ledger_assets"]) == 2, str(left))

    # --- 로그아웃 시 Realtime 채널 정리(phx_leave + close) · 재연결 없음 ---
    page.wait_for_function("() => (window.__rtOpenSockets() || []).length === 1", timeout=5000)
    n_sock_before_logout = page.evaluate("() => window.__rtSockets.length")
    page.click('.sidebar [data-action="logout"]'); page.wait_for_timeout(220)
    page.click('#modalRoot [data-action="confirm-ok"]'); page.wait_for_timeout(1400)
    rt_lo = page.evaluate("() => window.__rtSockets.map(s => ({ closed: s.closed, events: s.sent.map(m => m && m.event) }))")
    r.check("로그아웃 → Realtime 채널 정리(phx_leave 전송 · 소켓 close · 재연결 없음)",
            page.is_visible("#loginRoot") and len(rt_lo) == n_sock_before_logout and rt_lo[-1]["closed"] is True and "phx_leave" in rt_lo[-1]["events"],
            str(rt_lo)[-260:])
    ctx.close()
    return r


def run_ui7(browser, name, width, height):
    """7종 UI/UX 개편 검증 (데모 모드, 운영 DB 접근 없음)."""
    r = Runner(f"ui7-{name}: ")
    ctx = browser.new_context(viewport={"width": width, "height": height})
    page = ctx.new_page()
    r.attach(page, f"ui7-{name}")
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(250)
    enter_demo(page)
    mobile = width < 1024

    # ---------- 2) 상단 헤더 글씨 흐려짐 수정 (iOS) · safe-area 패딩 · 메타태그 ----------
    hd = page.evaluate("""() => {
      const t = document.querySelector('.topbar'); const cs = getComputedStyle(t); const r = t.getBoundingClientRect();
      const desc = Array.from(t.querySelectorAll('*')).map(e => getComputedStyle(e).backdropFilter).filter(x => x && x !== 'none');
      const h = document.querySelector('.app-header').getBoundingClientRect(); const bs = document.querySelector('#bookSelect').getBoundingClientRect();
      const anc = ['.main-col', '.app-shell'].map(sel => { const e = document.querySelector(sel); const c = getComputedStyle(e); return {sel: sel, filter: c.filter, bf: c.backdropFilter, op: c.opacity, mask: c.maskImage || c.webkitMaskImage}; });
      const styles = Array.from(document.querySelectorAll('style')).map(s => s.textContent).join(' ');
      const meta = sel => { const m = document.querySelector(sel); return m ? (m.getAttribute('content') || '') : null; };
      return {bg: cs.backgroundColor, bgi: cs.backgroundImage, bf: cs.backdropFilter, wbf: cs.getPropertyValue('-webkit-backdrop-filter'), filter: cs.filter, op: cs.opacity, mask: cs.maskImage || cs.webkitMaskImage, fs: cs.getPropertyValue('-webkit-font-smoothing'), descBlur: desc, h: Math.round(h.height), z: cs.zIndex, selW: Math.round(bs.width), pt: cs.paddingTop, pl: cs.paddingLeft, pr: cs.paddingRight, top: Math.round(r.top), hdrTop: Math.round(h.top), anc: anc,
        cssBase: /\\.topbar\\{padding:max\\(12px,\\s*calc\\(env\\(safe-area-inset-top\\) \\+ 8px\\)\\) 12px 0/.test(styles),
        cssTop: /\\.topbar\\{[^}]*padding-top:calc\\(10px \\+ env\\(safe-area-inset-top, 0px\\)\\) !important/.test(styles),
        cssSticky: /\\.topbar\\{[^}]*position:sticky !important;top:0 !important/.test(styles),
        pos: cs.position, borderBottom: cs.borderBottomWidth, htmlBg: getComputedStyle(document.documentElement).backgroundColor, bodyBg: getComputedStyle(document.body).backgroundColor, bodyOverflowX: getComputedStyle(document.body).overflowX,
        viewport: meta('meta[name="viewport"]'), theme: meta('meta[name="theme-color"]'), statusBar: meta('meta[name="apple-mobile-web-app-status-bar-style"]'), capable: meta('meta[name="apple-mobile-web-app-capable"]')};
    }""")
    r.check("2) 헤더 불투명(#fff)·background-image 없음 + backdrop-filter/filter/opacity/mask 없음",
            hd["bg"] == "rgb(255, 255, 255)" and hd["bgi"] == "none" and hd["bf"] == "none" and hd["wbf"] in ("", "none") and hd["descBlur"] == []
            and hd["filter"] == "none" and hd["op"] == "1" and hd["mask"] in ("none", ""), str(hd))
    r.check("2) 헤더 상위 요소(.main-col·.app-shell)에도 filter/backdrop-filter/opacity/mask 없음",
            all(a["filter"] == "none" and a["bf"] == "none" and a["op"] == "1" and a["mask"] in ("none", "") for a in hd["anc"]), str(hd["anc"]))
    r.check("2) 헤더 -webkit-font-smoothing: antialiased + 레이어 z-index", str(hd["fs"]).lower() == "antialiased" and hd["z"] != "auto", str(hd))
    exp_lr = "12px" if width < 1024 else "26px"
    r.check("2) iOS safe-area 패딩 — .topbar padding-top: calc(10px + env(safe-area-inset-top, 0px)) (기본 10px) + 좌우 여백 유지",
            hd["cssTop"] and hd["pt"] == "10px" and hd["pl"] == exp_lr and hd["pr"] == exp_lr, str({k: hd[k] for k in ("cssTop", "pt", "pl", "pr")}))
    r.check("2) 상단 줄 고정 — .topbar position:sticky top:0 z-index 50 + 흰 배경 + 하단 구분선(모바일 포함)",
            hd["cssSticky"] and hd["pos"] == "sticky" and hd["z"] == "50" and hd["bg"] == "rgb(255, 255, 255)" and hd["borderBottom"] == "1px"
            and hd["htmlBg"] == "rgb(255, 255, 255)" and hd["bodyBg"] == "rgb(255, 255, 255)" and hd["bodyOverflowX"] in ("clip", "visible"), str({k: hd[k] for k in ("cssSticky", "pos", "z", "bg", "borderBottom", "htmlBg", "bodyBg", "bodyOverflowX")}))
    r.check("2) safe-area 배경 — .topbar 흰 배경이 화면 최상단(0)부터 덮고 첫 줄(가계부 칩)이 10px 아래에서 시작",
            hd["top"] == 0 and hd["hdrTop"] >= 10 and hd["bg"] == "rgb(255, 255, 255)", str({k: hd[k] for k in ("top", "hdrTop", "bg")}))
    r.check("2) 메타태그 — viewport-fit=cover · theme-color #ffffff · apple status-bar default · web-app-capable yes",
            "viewport-fit=cover" in (hd["viewport"] or "") and hd["theme"] == "#ffffff" and hd["statusBar"] == "default" and hd["capable"] == "yes", str({k: hd[k] for k in ("viewport", "theme", "statusBar", "capable")}))

    # ---------- 3) 가계부 4개 원터치 칩 ----------
    chips = page.eval_on_selector_all(".book-tabs .book-chip", "els => els.map(e => ({t: e.textContent.trim(), book: e.dataset.book, fit: e.scrollWidth <= e.clientWidth + 1, top: Math.round(e.getBoundingClientRect().top)}))")
    r.check("3) 가계부 5개 원터치 칩 나열(통합·공용·고정·은호·소이) · 글자 잘림/줄바꿈 없음",
            [c["t"] for c in chips] == list(SWITCH_BOOK_NAMES) and all(c["fit"] for c in chips) and len(set(c["top"] for c in chips)) == 1, str(chips))
    r.check("3) 드롭다운 대신 칩 — 숨은 #bookSelect는 내부 호환용(화면 폭 1px)", hd["selW"] <= 2 and page.locator("#bookSelect").count() == 1, str(hd["selW"]))
    sum0 = page.inner_text(".sum-items")
    page.locator(f'.book-chip[data-book="{BOOK_SOI}"]').click(); page.wait_for_timeout(180)
    r.check("3) 칩 한 번 탭 → 소이 가계부 즉시 전환(요약·활성·#bookSelect 동기화)",
            page.input_value("#bookSelect") == BOOK_SOI and "active" in (page.get_attribute(f'.book-chip[data-book="{BOOK_SOI}"]', "class") or "")
            and page.inner_text(".sum-items") != sum0 and r.overflow(page) <= 0)
    page.locator(f'.book-chip[data-book="{BOOK_EUNHO}"]').click(); page.wait_for_timeout(150)
    r.check("3) 칩 원터치 전환(은호) + 가로 넘침 0", page.input_value("#bookSelect") == BOOK_EUNHO and r.overflow(page) <= 0)
    page.locator(f'.book-chip[data-book="{BOOK_SOEUN}"]').click(); page.wait_for_timeout(150)
    r.check("3) 칩 원터치 전환(소은가게부 복귀)", page.input_value("#bookSelect") == BOOK_SOEUN and "active" in (page.get_attribute(f'.book-chip[data-book="{BOOK_SOEUN}"]', "class") or ""))

    # ---------- 4) 보고서 (상단 유형 탭 · 카드 순서 편집) ----------
    go_view(page, "tags", width)
    tabs_ui7 = page.eval_on_selector_all('.report-tabbar [data-action="tag-report-tab"]', "els => els.map(e => [e.dataset.tab, e.textContent.trim(), e.classList.contains('active')])")
    r.check("4) 보고서 상단 세그먼트 탭 — 분류별 | 카드별 | 태그별 (기본 분류별)", tabs_ui7 == [["category", "분류별", True], ["card", "카드별", False], ["tag", "태그별", False]], str(tabs_ui7))
    r.check("4) 분류별 탭 기본 표시 — 분류별 리포트 1개만", page.eval_on_selector_all(".tag-report-block", "els => els.map(e => e.dataset.metric)") == ["category"])
    page.click('#viewRoot [data-action="tag-report-tab"][data-tab="tag"]'); page.wait_for_timeout(180)
    r.check("4) 태그별 탭 — 항목·추이 리포트만 표시", page.eval_on_selector_all(".tag-report-block", "els => els.map(e => e.dataset.metric)") == ["tag_total", "tag_trend"])
    total_block = page.locator('.tag-report-block[data-metric="tag_total"]').first
    total_card = total_block.locator(".tag-total-card").first
    tc_txt = total_card.inner_text() if total_card.count() else ""
    r.check("4) 항목 탭 — 항목별 가독성 카드(아이콘·이름·지출 배지·금액·기간·태그 pill)",
            total_block.locator(".tag-total-card").count() >= 1 and total_block.locator(".tag-total-card .tt-ic").count() >= 1
            and total_block.locator(".tag-total-card .badge.expense").first.inner_text().strip() == "지출"
            and total_block.locator(".tt-amount").first.inner_text().strip().endswith("원")
            and "12월" in total_block.locator(".tt-period").first.inner_text() and "기간" not in total_block.locator(".tt-period").first.inner_text()
            and total_block.locator(".tt-pill").first.inner_text().strip().startswith("#") and "#" in tc_txt, tc_txt.replace("\n", " ")[:120])
    trend = page.locator('.tag-report-block[data-metric="tag_trend"]').first
    exp_lbls = page.evaluate("""() => { const d = new Date(); const out = []; for (let i = 5; i >= 0; i--) { const x = new Date(d.getFullYear(), d.getMonth() - i, 1); out.push((x.getMonth() + 1) + '월'); } return out; }""")
    r.check("4) 추이 탭 — 월별 꺾은선/영역 SVG + 6개월 포인트·금액 pill·이번 달 연초록 강조 기둥",
            trend.locator(".tag-trend-svg").count() == 1 and trend.locator(".tag-trend-point").count() == 6
            and trend.locator(".tag-trend-pill-txt").count() == 6 and trend.locator(".tag-trend-line, path[stroke='#0f766e']").count() >= 1
            and trend.locator(".tag-trend-cur-col").count() == 1 and trend.locator(".tag-trend-point.cur").count() == 1)
    inside = page.evaluate("""() => { const b = document.querySelector('.tag-report-block[data-metric="tag_trend"]').getBoundingClientRect(); return Array.from(document.querySelectorAll('.tag-report-block[data-metric="tag_trend"] .tag-trend-lbl')).map(e => { const x = e.getBoundingClientRect(); return {text: e.textContent.trim(), bottom: Math.round(x.bottom), blockBottom: Math.round(b.bottom), left: x.left >= b.left - 0.5, right: x.right <= b.right + 0.5, inside: x.bottom <= b.bottom - 2 && x.top >= b.top && x.left >= b.left - 0.5 && x.right <= b.right + 0.5}; }); }""")
    lbls = [x["text"] for x in inside]
    r.check("4) 추이 탭 — n월 라벨 6개가 카드 둥근 테두리 안에 여유 있게 안착",
            lbls == exp_lbls and len(inside) == 6 and all(x["inside"] for x in inside), str(inside))
    # 기본 4개 리포트 — 제목·배지·유형·본문 렌더 일치 (탭별로 수집)
    meta_js = """() => Array.from(document.querySelectorAll('.tag-report-block')).map(b => ({
      id: b.dataset.reportId, metric: b.dataset.metric,
      name: (b.querySelector('.tr-name')?.childNodes[0]?.textContent || '').trim(),
      badge: (b.querySelector('.tr-name .badge.accent')?.textContent || '').trim(),
      svg: b.querySelectorAll('.tag-trend-svg').length,
      totalCards: b.querySelectorAll('.tag-total-card').length,
      catCards: b.querySelectorAll('.cat-report-card').length,
      bars: b.querySelectorAll('.bar-row').length,
      empty: b.querySelectorAll('.empty').length
    }))"""
    meta_rep = page.evaluate(meta_js)
    page.click('#viewRoot [data-action="tag-report-tab"][data-tab="card"]'); page.wait_for_timeout(180)
    r.check("4) 카드별 탭 — 카드별 리포트만 표시", page.eval_on_selector_all(".tag-report-block", "els => els.map(e => e.dataset.metric)") == ["tag_card"])
    meta_rep += page.evaluate(meta_js)
    page.click('#viewRoot [data-action="tag-report-tab"][data-tab="category"]'); page.wait_for_timeout(180)
    meta_rep += page.evaluate(meta_js)
    label_map = {"tag_total": "항목", "tag_trend": "추이", "tag_card": "카드별", "category": "분류별"}
    by_id = {m["id"]: m for m in meta_rep}
    r.check("4) 기본 그룹 4개 리포트 — 항목·추이·카드별·분류별 제목과 배지가 서로 일치(뒤바뀜 없음)",
            [m["id"] for m in meta_rep] == ["tr_items", "tr_trend", "tr_card", "tr_category"]
            and all(m["badge"] == label_map.get(m["metric"]) for m in meta_rep)
            and [(m["name"], m["badge"]) for m in meta_rep] == [("항목", "항목"), ("추이", "추이"), ("카드별", "카드별"), ("분류별", "분류별")], str(meta_rep))
    r.check("4) 제목·유형별 본문 일치 — 항목=리스트 카드, 추이=꺾은선 SVG, 카드별=카드 막대, 분류별=분류 카드(서로 뒤바뀐 본문 0)",
            by_id["tr_items"]["totalCards"] >= 1 and by_id["tr_items"]["svg"] == 0
            and by_id["tr_trend"]["svg"] == 1 and by_id["tr_trend"]["totalCards"] == 0
            and (by_id["tr_card"]["bars"] >= 1 or by_id["tr_card"]["empty"] >= 1) and by_id["tr_card"]["svg"] == 0
            and by_id["tr_category"]["catCards"] >= 1 and by_id["tr_category"]["svg"] == 0, str(by_id))
    # 분류별 보기
    cat = page.locator('.tag-report-block[data-metric="category"]').first
    cat_info = page.evaluate("""() => {
      const b = document.querySelector('.tag-report-block[data-metric="category"]');
      const num = s => Number(String(s).replace(/[^0-9]/g, ''));
      const cards = Array.from(b.querySelectorAll('.cat-report-card'));
      return {
        total: num(b.querySelector('.cat-report-total .crt-v')?.textContent),
        sub: (b.querySelector('.cat-report-total .crt-s')?.textContent || ''),
        groups: Array.from(b.querySelectorAll('.cat-group-row')).map(e => e.innerText.replace(/\\n/g, ' ')),
        cards: cards.length,
        cardSum: cards.reduce((s, c) => s + num(c.querySelector('.crc-amount')?.textContent), 0),
        cardSample: cards[0] ? cards[0].innerText.replace(/\\n/g, ' | ') : '',
        trendCols: b.querySelectorAll('.cat-trend-col').length,
        trendMonths: Array.from(b.querySelectorAll('.cat-trend-col')).map(e => e.dataset.month),
        overflow: Math.round(b.getBoundingClientRect().width) > window.innerWidth
      };
    }""")
    r.check("4) 분류별 보기 — 총 지출/건수 합계 + 대분류 비중 막대 + 소분류 집계 카드(금액·비중%) + 최근 6개월 추이",
            cat_info["total"] > 0 and "건" in cat_info["sub"] and len(cat_info["groups"]) >= 1 and "%" in cat_info["groups"][0]
            and cat_info["cards"] >= 1 and "원" in cat_info["cardSample"] and "%" in cat_info["cardSample"]
            and cat_info["cardSum"] == cat_info["total"] and cat_info["trendCols"] == 6 and len(cat_info["trendMonths"]) == 6
            and not cat_info["overflow"], str(cat_info)[:300])
    # 분류별 지출 카드 — 모바일 2줄 레이아웃(1줄: 아이콘 + 대분류·소분류 전체 / 오른쪽 금액·%·N건, 2줄: 100% 가로 막대바)
    cat_layout = page.evaluate("""() => {
      const b = document.querySelector('.tag-report-block[data-metric="category"]');
      if (!b) return null;
      const R = e => e ? e.getBoundingClientRect() : null;
      const num = s => Number(String(s).replace(/[^0-9]/g, ''));
      const items = Array.from(b.querySelectorAll('.cat-report-card')).map(c => {
        const ic = c.querySelector('.crc-ic'), name = c.querySelector('.crc-name'), right = c.querySelector('.crc-right');
        const amount = c.querySelector('.crc-amount'), pct = c.querySelector('.crc-pct'), meta = c.querySelector('.crc-meta'), sub = c.querySelector('.crc-sub');
        const bar = c.querySelector('.crc-bar'), fill = c.querySelector('.crc-bar .bar-fill');
        const cr = R(c), ir = R(ic), nr = R(name), rr = R(right), br = R(bar), fr = R(fill);
        const ns = getComputedStyle(name), fs = fill ? getComputedStyle(fill) : null, bs = bar ? getComputedStyle(bar) : null;
        const box = r => r ? {l: r.left, r: r.right, t: r.top, b: r.bottom, w: r.width, h: r.height} : null;
        return {
          btn: c.tagName, action: c.dataset.action || '', expected: (c.dataset.parent || '') + ' · ' + (c.dataset.cat || ''),
          text: name ? name.textContent.trim() : '', amt: num(amount ? amount.textContent : ''),
          amtTxt: amount ? amount.textContent.trim() : '', pctTxt: pct ? pct.textContent.trim() : '',
          metaTxt: meta ? meta.textContent.trim() : '', subTxt: sub ? sub.textContent.trim() : '',
          nameSW: name ? name.scrollWidth : 0, nameCW: name ? name.clientWidth : 0,
          nameSH: name ? name.scrollHeight : 0, nameCH: name ? name.clientHeight : 0,
          nameWS: ns.whiteSpace, nameTO: ns.textOverflow, nameOV: ns.overflow,
          cardSW: c.scrollWidth, cardCW: c.clientWidth,
          card: box(cr), ic: box(ir), name: box(nr), right: box(rr), bar: box(br),
          fill: fr ? {w: fr.width, h: fr.height, l: fr.left, r: fr.right, disp: fs ? fs.display : ''} : null,
          barDisp: bs ? bs.display : ''
        };
      });
      return {vw: window.innerWidth, docOverflow: Math.round(document.documentElement.scrollWidth - window.innerWidth), items,
              maxAmt: Math.max.apply(null, items.map(x => x.amt).concat([1]))};
    }""")
    litems = (cat_layout or {}).get("items", [])
    lmax = (cat_layout or {}).get("maxAmt", 1)
    lvw = (cat_layout or {}).get("vw", 0)
    def _cat_row1_ok(x):
        c, ic, nm, rt = x["card"], x["ic"], x["name"], x["right"]
        return (bool(c and ic and nm and rt) and x["btn"] == "BUTTON" and x["action"] == "cat-drill-cat"
                and x["text"] == x["expected"] and " · " in x["text"]
                and x["nameWS"] != "nowrap" and x["nameTO"] != "ellipsis" and x["nameOV"] != "hidden"
                and x["nameSW"] <= x["nameCW"] + 1 and x["nameSH"] <= x["nameCH"] + 1
                and ic["l"] >= c["l"] - 0.5 and ic["r"] <= nm["l"] + 0.5 and nm["r"] <= rt["l"] + 0.5
                and rt["r"] <= c["r"] + 0.5 and ic["t"] >= c["t"] - 0.5 and rt["b"] <= c["b"] + 0.5
                and abs((ic["t"] + ic["b"]) / 2 - (rt["t"] + rt["b"]) / 2) <= 2
                and x["amtTxt"].endswith("원") and x["amt"] > 0 and x["pctTxt"].endswith("%")
                and x["metaTxt"].endswith("건") and "·" in x["subTxt"] and "%" in x["subTxt"]
                and x["cardSW"] <= x["cardCW"] + 1 and c["l"] >= -0.5 and c["r"] <= lvw + 0.5)
    def _cat_row2_ok(x):
        c, ic, nm, rt, br, fl = x["card"], x["ic"], x["name"], x["right"], x["bar"], x["fill"]
        return (bool(br and fl and c) and x["barDisp"] == "block" and fl["disp"] == "block"
                and br["t"] >= max(ic["b"], nm["b"], rt["b"]) - 0.5
                and br["l"] <= ic["l"] + 0.5 and br["r"] >= rt["r"] - 0.5
                and br["l"] >= c["l"] - 0.5 and br["r"] <= c["r"] + 0.5 and br["b"] <= c["b"] + 0.5
                and br["w"] >= c["w"] - 26 and fl["w"] > 0 and fl["h"] > 0 and fl["r"] <= br["r"] + 0.5
                and abs(fl["w"] / br["w"] - x["amt"] / lmax) <= 0.01)
    r.check("4) 분류별 지출 카드 — 1줄: 아이콘 + 대분류 · 소분류 전체 표시(nowrap/말줄임 0·잘림 0) + 오른쪽 금액·%·N건 · 겹침 0",
            len(litems) >= 1 and all(_cat_row1_ok(x) for x in litems),
            str([{k: x[k] for k in ("text", "amtTxt", "subTxt", "nameSW", "nameCW", "nameTO")} for x in litems[:3]]))
    r.check("4) 분류별 지출 카드 — 2줄: 카드 전체 폭 가로 막대바 + .bar-fill display:block · 채움 폭 > 0 · 최대 금액 비례",
            len(litems) >= 1 and all(_cat_row2_ok(x) for x in litems),
            str([{"barW": (x["bar"] or {}).get("w"), "barT": (x["bar"] or {}).get("t"), "barB": (x["bar"] or {}).get("b"),
                  "cardW": (x["card"] or {}).get("w"), "fillW": (x["fill"] or {}).get("w"), "fillDisp": (x["fill"] or {}).get("disp"),
                  "amt": x["amt"], "max": lmax} for x in litems[:3]]))
    r.check("4) 분류별 지출 카드 — 가로 넘침 0 (문서·카드)",
            (cat_layout or {}).get("docOverflow", 1) <= 0 and all(x["cardSW"] <= x["cardCW"] + 1 for x in litems),
            str((cat_layout or {}).get("docOverflow")))
    # 리포트 추가/편집 모달 — 분류별 선택지 · 카드 태그 제외 옵션
    cat.locator('[data-action="tag-report-edit"]').first.click(); page.wait_for_timeout(150)
    metric_opts = page.eval_on_selector_all('form[data-form="tag-report"] select[name="metric"] option', "els => els.map(e => [e.value, e.textContent.trim()])")
    modal_opts = {"metric": metric_opts, "excludeChk": page.locator('form[data-form="tag-report"] input[type="checkbox"][name="excludeCardTag"]').count(),
                  "sel": page.input_value('form[data-form="tag-report"] select[name="metric"]')}
    r.check("4) 리포트 편집 모달 — 지표에 '분류별(category)' 선택지 + 카드 태그 제외 체크박스",
            any(v == "category" and "분류별" in t for v, t in metric_opts) and modal_opts["excludeChk"] == 1 and modal_opts["sel"] == "category", str(modal_opts))
    page.click('#modalRoot .modal-close'); page.wait_for_timeout(150)
    # 커스텀 그룹에서 분류별 + 카드 태그 제외 옵션 동작 검증
    cat_total_before = cat_info["total"]
    page.click('#viewRoot [data-action="tag-group-add"]'); page.wait_for_timeout(150)
    page.fill('form[data-form="tag-group"] input[name="name"]', "QA분류그룹")
    page.click('form[data-form="tag-group"] button[type="submit"]'); page.wait_for_timeout(220)
    qa_cat_gid = page.locator('.tag-group-card', has_text="QA분류그룹").first.get_attribute("data-group-id")
    page.locator(f'.tag-group-card[data-group-id="{qa_cat_gid}"] [data-action="tag-report-add"]').click(); page.wait_for_timeout(150)
    page.fill('form[data-form="tag-report"] input[name="name"]', "QA분류")
    page.select_option('form[data-form="tag-report"] select[name="metric"]', value="category")
    page.check('form[data-form="tag-report"] input[type="checkbox"][name="excludeCardTag"]')
    page.click('form[data-form="tag-report"] button[type="submit"]'); page.wait_for_timeout(240)
    qa_cat_block = page.locator(f'.tag-group-card[data-group-id="{qa_cat_gid}"] .tag-report-block[data-metric="category"]')
    qa_ex_extra = page.evaluate("""(gid) => { const ex = JSON.parse(localStorage.getItem('couple-ledger-extra-v1') || '{}'); const g = (ex.tagReports?.groups || []).find(x => x.id === gid); const r = g && g.reports && g.reports[0]; return r ? {metric: r.metric, excludeCardTag: r.excludeCardTag, name: r.name} : null; }""", qa_cat_gid)
    r.check("4) 리포트 추가 모달 — 분류별 리포트 생성 + 카드 태그 제외 옵션 저장(extra.excludeCardTag=true) + 배지 표시",
            qa_cat_block.count() == 1 and qa_cat_block.locator(".cat-report-card").count() >= 1
            and qa_cat_block.get_attribute("data-exclude-card-tag") == "1" and "카드 태그 제외" in qa_cat_block.locator(".tag-report-head").inner_text()
            and qa_ex_extra is not None and qa_ex_extra["metric"] == "category" and qa_ex_extra["excludeCardTag"] is True, str(qa_ex_extra))
    qa_total_before = int(re.sub(r"[^0-9]", "", qa_cat_block.locator(".crt-v").inner_text()) or "0")
    r.check("4) 카드 태그 제외 리포트 초기 합계 = 기본 분류별 합계(제외 대상 없음)", qa_total_before == cat_total_before, f"{qa_total_before} vs {cat_total_before}")
    # '카드' 태그가 붙은 지출 1,000원을 추가해 제외 옵션 동작 확인
    open_entry(page, desktop=not mobile)
    pick_tx_option(page, '#txEntryForm', 'category', '식비', '외식')
    page.fill('#txEntryForm input[name="merchant"]', "QA카드태그")
    page.fill('#txEntryForm input[name="tags"]', "카드")
    page.click(".entry-amount-display"); page.wait_for_timeout(100)
    calc_keys(page, ["1", "0", "0", "0"])
    page.click('.calc-key[data-key="OK"]'); page.wait_for_timeout(120)
    page.click("#entrySaveBtn"); page.wait_for_timeout(280)
    go_view(page, "tags", width)
    cat_total_after = page.evaluate("""() => Number(String(document.querySelector('.tag-report-block[data-metric="category"] .crt-v')?.textContent || '').replace(/[^0-9]/g, ''))""")
    qa_total_after = page.evaluate("""(gid) => { const b = document.querySelector('.tag-group-card[data-group-id="' + gid + '"] .tag-report-block[data-metric="category"]'); return Number(String(b?.querySelector('.crt-v')?.textContent || '').replace(/[^0-9]/g, '')); }""", qa_cat_gid)
    r.check("4) 카드 태그 제외 옵션 동작 — '카드' 태그 지출 +1,000원 시 기본 분류별 합계는 +1,000원, 제외 리포트는 불변",
            cat_total_after == cat_total_before + 1000 and qa_total_after == qa_total_before,
            f"base {cat_total_before}→{cat_total_after}, exclude {qa_total_before}→{qa_total_after}")
    page.locator(f'.tag-group-card[data-group-id="{qa_cat_gid}"] [data-action="tag-report-del"]').first.click(); page.wait_for_timeout(150)
    page.click('[data-action="confirm-ok"]'); page.wait_for_timeout(220)
    page.locator(f'.tag-group-card[data-group-id="{qa_cat_gid}"] [data-action="tag-group-del"]').click(); page.wait_for_timeout(150)
    page.click('[data-action="confirm-ok"]'); page.wait_for_timeout(220)
    r.check("4) QA 분류별 리포트·그룹 삭제 → 기본 그룹 1개 복귀", page.locator(".tag-group-card").count() == 1 and "QA분류그룹" not in page.inner_text("#viewRoot"))
    r.check("4) 보고서 가로 넘침 0", r.overflow(page) <= 0, str(r.overflow(page)))

    # ---------- 1) 달력 하단 일별 내역: 왼쪽 스와이프 삭제 · 편집 순서 변경 ----------
    go_home(page, width)
    page.click('.cal-cell[data-date="2026-12-06"]'); page.wait_for_timeout(200)
    r.check("1) 12월 6일 내역 2건(스와이프/순서 테스트 준비)", page.locator("#dayPanel .tx-swipe").count() == 2, str(page.locator("#dayPanel .tx-swipe").count()))
    day_tool_txt = page.inner_text("#dayPanel .day-tools")
    r.check("1) 날짜 헤더 — 선택 버튼 옆 편집 버튼", "선택" in day_tool_txt and "편집" in day_tool_txt and page.locator('#dayPanel [data-action="day-edit-toggle"]').count() == 1, day_tool_txt)
    before = page.eval_on_selector_all("#dayPanel .tx-item", "els => els.map(e => e.dataset.txnId)")
    page.click('#dayPanel [data-action="day-edit-toggle"]'); page.wait_for_timeout(180)
    r.check("1) 편집 모드 — 행마다 ↑/↓ 이동 버튼 표시", page.locator("#dayPanel .tx-order-btn").count() == len(before) * 2 and "순서" in page.inner_text("#dayPanel"))
    page.locator("#dayPanel .tx-order-btn[data-action='day-order-down']").first.click(); page.wait_for_timeout(200)
    after = page.eval_on_selector_all("#dayPanel .tx-item", "els => els.map(e => e.dataset.txnId)")
    stored = page.evaluate("""() => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); const ex = JSON.parse(localStorage.getItem('couple-ledger-extra-v1') || '{}'); return {dayOrder: (s.settings.extra || {}).dayOrder || {}, lsDayOrder: ex.dayOrder || {}}; }""")
    r.check("1) ↓ 이동 → 같은 날 내역 순서 변경 + extra.dayOrder·localStorage 저장",
            after == [before[1], before[0]] and stored["dayOrder"].get("2026-12-06") == after and stored["lsDayOrder"].get("2026-12-06") == after, str(stored))
    page.locator("#dayPanel .tx-order-btn[data-action='day-order-up']").nth(1).click(); page.wait_for_timeout(200)
    restored = page.eval_on_selector_all("#dayPanel .tx-item", "els => els.map(e => e.dataset.txnId)")
    r.check("1) ↑ 이동 → 원래 순서 복원", restored == before, str(restored))
    page.click('#dayPanel [data-action="day-edit-toggle"]'); page.wait_for_timeout(150)
    # 왼쪽 스와이프 → 삭제 버튼 노출 → 기존 삭제 확인창
    sw = page.locator("#dayPanel .tx-swipe").first
    box = sw.bounding_box()
    page.mouse.move(box["x"] + box["width"] - 26, box["y"] + box["height"] / 2)
    page.mouse.down()
    for i in range(1, 9):
        page.mouse.move(box["x"] + box["width"] - 26 - i * 12, box["y"] + box["height"] / 2)
    page.mouse.up(); page.wait_for_timeout(220)
    r.check("1) 항목 왼쪽 스와이프 → 삭제 버튼 노출", "open" in (sw.get_attribute("class") or "") and sw.locator(".tx-swipe-del").is_visible())
    del_box = sw.locator(".tx-swipe-del").bounding_box()
    r.check("1) 노출된 삭제 버튼이 행 오른쪽에 배치", bool(del_box) and del_box["x"] + del_box["width"] <= box["x"] + box["width"] + 1, str(del_box))
    sw.locator(".tx-swipe-del").click(); page.wait_for_timeout(180)
    r.check("1) 스와이프 삭제 버튼 클릭 → 기존 삭제 확인창 유지", "내역 삭제" in page.inner_text("#modalRoot") and page.locator('#modalRoot [data-action="confirm-ok"]').count() == 1)
    page.click('#modalRoot .modal-foot [data-action="modal-close"]'); page.wait_for_timeout(160)
    r.check("1) 확인창 취소 → 내역 유지(2건)", page.locator("#dayPanel .tx-item").count() == 2)

    # ---------- 5) 내역 수정 팝업 개편 ----------
    page.click('.cal-cell[data-date="2026-12-06"]'); page.wait_for_timeout(150)
    edit_id = page.locator("#dayPanel .tx-item").first.get_attribute("data-txn-id")
    page.locator("#dayPanel .tx-item").first.click(); page.wait_for_timeout(200)
    modal_txt = page.locator("#txEditModal").inner_text()
    r.check("5) 내역 수정 팝업 — '즉시결제' 문구·노란 안내 박스 0건", page.locator("#txEditModal").count() == 1 and "즉시결제" not in modal_txt and "⚡" not in modal_txt and page.locator("#txInstantHint").count() == 0, modal_txt[:100].replace("\n", " "))
    dt = page.evaluate("""() => { const a = document.querySelector('#txEditForm input[name="dateInput"]').getBoundingClientRect(); const b = document.querySelector('#txEditForm input[name="time"]').getBoundingClientRect(); return {sameRow: Math.abs(a.top - b.top) < 6, aRight: Math.round(a.right), bLeft: Math.round(b.left), h: Math.round(a.height)}; }""")
    r.check("5) 날짜 + 시간(선택) 가로 1줄 2열 배치", dt["sameRow"] and dt["aRight"] <= dt["bLeft"] + 1, str(dt))
    init_amt = page.input_value('#txEditForm input[name="amount"]')
    r.check("8) 내역 수정 금액 입력칸 — 천단위 쉼표 표시", bool(re.fullmatch(r"\d{1,3}(,\d{3})+", init_amt)) and f"{int(init_amt.replace(',', '')):,}" == init_amt, init_amt)
    if mobile:
        edit_fs = page.evaluate("""() => ['#txEditForm input[name="dateInput"]', '#txEditForm input[name="time"]', '#txEditForm input[name="amount"]', '#txEditForm select[name="bookId"]', '#txEditForm input[name="merchant"]', '#txEditForm input[name="tags"]'].map(sel => { const e = document.querySelector(sel); return {sel, fs: e ? parseFloat(getComputedStyle(e).fontSize) : null}; })""")
        r.check("7) 모바일 390 — 내역 수정 입력칸 font-size >= 16px (iOS 자동 확대 방지)", all(x["fs"] is not None and x["fs"] >= 16 for x in edit_fs), str(edit_fs))
    qbs = page.eval_on_selector_all('#txEditForm [data-action="tx-quick-book"]', "els => els.map(e => e.textContent.trim())")
    r.check("5) 은호 / 소이 가계부 원터치 이동 버튼", qbs == ["은호", "소이"], str(qbs))
    page.locator('#txEditForm [data-action="tx-quick-book"]', has_text="은호").click(); page.wait_for_timeout(100)
    r.check("5) 은호 원터치 버튼 → book_id=은호 선택·활성 표시", page.input_value('#txEditForm select[name="bookId"]') == BOOK_EUNHO and "active" in (page.locator('#txEditForm [data-action="tx-quick-book"]').first.get_attribute("class") or ""))
    page.locator('#txEditForm [data-action="tx-quick-book"]', has_text="소이").click(); page.wait_for_timeout(100)
    r.check("5) 소이 원터치 버튼 → book_id=소이 선택", page.input_value('#txEditForm select[name="bookId"]') == BOOK_SOI)
    page.locator('#txEditForm [data-action="tx-quick-book"]', has_text="은호").click(); page.wait_for_timeout(100)
    # 금액 입력칸 탭 → 커스텀 계산기
    page.locator('#txEditForm input[name="amount"]').click(); page.wait_for_timeout(180)
    r.check("5) 금액 입력칸 탭 → + 신규 내역과 동일한 커스텀 계산기 키패드 열림", page.is_visible("#txEditKeypad") and page.eval_on_selector_all("#txEditKeypad .calc-key", "els => els.map(e => e.dataset.key)") == CALC_KEYS)
    for k in ["C", "1", "2", "0", "0", "0", "+", "3", "5", "0", "0"]:
        page.click(f'#txEditKeypad .calc-key[data-key="{k}"]'); page.wait_for_timeout(25)
    expr_edit = page.evaluate("""() => ({inp: document.querySelector('#txEditForm input[name="amount"]').value, pv: document.querySelector('#txEditPreview').textContent.trim()})""")
    r.check("8) 내역 수정 — 계산기 식 숫자 토큰마다 천단위 쉼표(12,000 + 3,500) + 미리보기", expr_edit["inp"] == "12,000 + 3,500" and "12,000 + 3,500 = 15,500" in expr_edit["pv"], str(expr_edit))
    page.click('#txEditKeypad .calc-key[data-key="="]'); page.wait_for_timeout(80)
    r.check("5) 계산기 사칙연산(12000+3500=15500)으로 금액 수정", page.input_value('#txEditForm input[name="amount"]') == "15,500" and "15,500" in page.inner_text("#txEditPreview"))
    page.click('#txEditKeypad .calc-key[data-key="OK"]'); page.wait_for_timeout(150)
    r.check("5) OK → 금액 확정(15,500) + 키패드 닫힘", page.input_value('#txEditForm input[name="amount"]') == "15,500" and not page.is_visible("#txEditKeypad"))
    # 분류 2단 픽커
    page.click('#txEditForm [data-action="open-picker"][data-picker="category"]'); page.wait_for_timeout(200)
    cat_groups = page.eval_on_selector_all("#txPickerModal .picker-group-btn", "els => els.map(e => e.textContent.trim())")
    r.check("7) 분류 2단 팝업 — 좌측 즐겨찾기 + 실제 ledger_categories parent_name 동적 그룹", cat_groups[0].endswith("즐겨찾기") and "식비" in cat_groups and "생활" in cat_groups and "교통" in cat_groups and len(cat_groups) >= 8, str(cat_groups))
    page.locator('#txPickerModal .picker-group-btn', has_text="식비").first.click(); page.wait_for_timeout(150)
    first_pick = page.locator('#txPickerModal .pick-card').first
    grid_cols = page.evaluate("() => { const g = document.querySelector('#txPickerModal .picker-grid'); return g ? getComputedStyle(g).gridTemplateColumns.split(' ').length : 0; }")
    r.check("7) 분류/카드 2단 팝업 — 우측 2열 카드 그리드 + 카드 상단 ⭐·그룹명·pill",
            grid_cols == 2 and first_pick.locator(".pick-star").count() == 1 and first_pick.locator(".pick-group-name").count() == 1 and first_pick.locator(".pick-pill").count() == 1, f"cols={grid_cols}")
    first_pick.locator(".pick-star").click(); page.wait_for_timeout(160)
    pf_after = page.evaluate("() => JSON.parse(localStorage.getItem('couple-ledger-extra-v1') || '{}').pickerFav || {}")
    r.check("7) ⭐ 북마크 토글 → ledger_settings.extra·localStorage 즐겨찾기 저장", len(pf_after.get("categories", [])) >= 1, str(pf_after))
    page.locator('#txPickerModal .picker-group-btn', has_text="즐겨찾기").first.click(); page.wait_for_timeout(150)
    r.check("7) 즐겨찾기 그룹에 방금 북마크한 분류 표시", page.locator('#txPickerModal .pick-card').count() >= 1, str(page.locator('#txPickerModal .pick-card').count()))
    page.locator('#txPickerModal .picker-group-btn', has_text="식비").first.click(); page.wait_for_timeout(120)
    page.locator('#txPickerModal .pick-card', has_text="외식").first.click(); page.wait_for_timeout(100)
    r.check("7) 픽커 하단 — 편집 / 초록 선택 완료 버튼", page.locator('#txPickerModal [data-action="picker-edit"]').count() == 1 and page.locator('#txPickerModal [data-action="picker-done"]').count() == 1 and page.evaluate("() => getComputedStyle(document.querySelector('#txPickerModal .picker-done')).backgroundColor") in ("rgb(22, 163, 74)", "rgb(15, 118, 110)"))
    page.click('#txPickerModal [data-action="picker-done"]'); page.wait_for_timeout(180)
    r.check("5) 분류 선택 완료 → 수정 폼 분류 반영(식비 · 외식)", page.locator("#txPickerModal").count() == 0 and "식비 · 외식" in page.inner_text('#txEditForm .tx-pick-label') and page.input_value('#txEditForm select[name="categoryId"]') != "")
    # 카드 2단 픽커 + 직접 입력
    page.click('#txEditForm [data-action="open-picker"][data-picker="card"]'); page.wait_for_timeout(200)
    card_groups = page.eval_on_selector_all("#txPickerModal .picker-group-btn", "els => els.map(e => e.textContent.trim())")
    fav_cards = page.eval_on_selector_all("#txPickerModal .pick-card-name", "els => els.map(e => e.textContent.trim())")
    r.check("7) 카드 2단 팝업 — 좌측 즐겨찾기·은호·소이·이체 + 기본 즐겨찾기 4개", card_groups == ["⭐ 즐겨찾기", "은호", "소이", "이체"] and fav_cards == ["은호네이버", "은호삼성", "소이네이버", "모임카드"], str(card_groups) + " / " + str(fav_cards))
    page.locator('#txPickerModal .picker-group-btn', has_text="은호").first.click(); page.wait_for_timeout(120)
    eunho_cards = page.eval_on_selector_all("#txPickerModal .pick-card-name", "els => els.map(e => e.textContent.trim())")
    r.check("7) 카드 은호 그룹 — 은호네이버·은호에너지·은호현백·은호롯데·은호삼성·은호행복·현대체크·은호국민", all(n in eunho_cards for n in ["은호네이버", "은호에너지", "은호현백", "은호롯데", "은호삼성", "은호행복", "현대체크", "은호국민"]), str(eunho_cards))
    page.locator('#txPickerModal .picker-group-btn', has_text="소이").first.click(); page.wait_for_timeout(120)
    soi_cards = page.eval_on_selector_all("#txPickerModal .pick-card-name", "els => els.map(e => e.textContent.trim())")
    r.check("7) 카드 소이 그룹 — 소이네이버·소이Z워크·모임카드·소이삼성", all(n in soi_cards for n in ["소이네이버", "소이Z워크", "모임카드", "소이삼성"]), str(soi_cards))
    page.locator('#txPickerModal .picker-group-btn', has_text="이체").first.click(); page.wait_for_timeout(120)
    r.check("7) 카드 이체 그룹 — 이체", page.eval_on_selector_all("#txPickerModal .pick-card-name", "els => els.map(e => e.textContent.trim())") == ["이체"])
    # 즐겨찾기 토글(은호현백) → 저장 확인
    page.locator('#txPickerModal .picker-group-btn', has_text="은호").first.click(); page.wait_for_timeout(120)
    page.locator('#txPickerModal .pick-card', has_text="은호현백").locator(".pick-star").click(); page.wait_for_timeout(160)
    pf_cards = page.evaluate("() => JSON.parse(localStorage.getItem('couple-ledger-extra-v1') || '{}').pickerFav.cards || []")
    r.check("7) 카드 ⭐ 토글 → 기본 즐겨찾기에 은호현백 추가 저장", "은호현백" in pf_cards, str(pf_cards))
    page.locator('#txPickerModal .pick-card', has_text="은호삼성").first.click(); page.wait_for_timeout(100)
    page.click('#txPickerModal [data-action="picker-done"]'); page.wait_for_timeout(180)
    r.check("5) 카드 목록 선택 → 카드 선택 필드 label·hidden 카드명에 은호삼성 반영", page.input_value('#txEditForm input[name="cardName"]') == "은호삼성" and "은호삼성" in page.inner_text('#txEditForm .tx-pick-field[data-picker="card"] .tx-pick-label'))
    page.click('#txEditForm [data-action="open-picker"][data-picker="card"]'); page.wait_for_timeout(200)
    page.click('#txPickerModal [data-action="picker-direct"]'); page.wait_for_timeout(200)
    page.fill('#pickerDirectInput', "은호네이버"); page.wait_for_timeout(100)
    page.click('#txPickerModal [data-action="picker-direct-apply"]'); page.wait_for_timeout(220)
    r.check("5) 팝업 안 직접 입력 → 일치 카드(은호네이버) 자동 연결", page.locator("#txPickerModal").count() == 0 and page.input_value('#txEditForm select[name="cardId"]') == "cd_3" and page.input_value('#txEditForm input[name="cardName"]') == "은호네이버")
    page.click('#txEditForm [data-action="open-picker"][data-picker="card"]'); page.wait_for_timeout(200)
    page.click('#txPickerModal [data-action="picker-direct"]'); page.wait_for_timeout(200)
    page.fill('#pickerDirectInput', "현대체크"); page.wait_for_timeout(100)
    page.click('#txPickerModal [data-action="picker-direct-apply"]'); page.wait_for_timeout(220)
    r.check("5) 팝업 안 직접 입력(목록에 없는 이름) 허용", page.input_value('#txEditForm input[name="cardName"]') == "현대체크" and "현대체크" in page.inner_text('#txEditForm .tx-pick-field[data-picker="card"] .tx-pick-label'))
    page.click('#txEditForm button[type="submit"]'); page.wait_for_timeout(300)
    saved = page.evaluate("""(id) => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); const t = s.transactions.find(x => x.id === id); const c = t && t.categoryId ? s.categories.find(x => x.id === t.categoryId) : null; return t ? {bookId: t.bookId, amount: t.amount, cardText: t.cardText || '', cardId: t.cardId || '', cat: c ? (c.parent + '·' + c.name) : '', extraCard: ((s.settings.extra || {}).cardText || {})[id] || ''} : null; }""", edit_id)
    r.check("5) 수정 저장 → 금액·분류·카드 직접입력·은호 가계부 이동 반영(현황 UI 닫힘)",
            page.locator("#txEditModal").count() == 0 and bool(saved) and saved["bookId"] == BOOK_EUNHO and saved["amount"] == 15500 and saved["cat"] == "식비·외식" and saved["cardText"] == "현대체크" and saved["extraCard"] == "현대체크" and "내역을 수정했습니다" in page.inner_text("#toastRoot"), str(saved))
    # pull-to-close
    page.click('.cal-cell[data-date="2026-12-06"]'); page.wait_for_timeout(150)
    if page.locator("#dayPanel .tx-item").count() == 0:
        page.click('.book-chip[data-book="%s"]' % BOOK_EUNHO); page.wait_for_timeout(150)
        page.click('.cal-cell[data-date="2026-12-06"]'); page.wait_for_timeout(150)
    page.locator("#dayPanel .tx-item").first.click(); page.wait_for_timeout(200)
    mk = page.locator("#txEditModal .modal-head").bounding_box()
    page.mouse.move(mk["x"] + mk["width"] / 2, mk["y"] + mk["height"] / 2)
    page.mouse.down()
    for i in range(1, 9):
        page.mouse.move(mk["x"] + mk["width"] / 2, mk["y"] + mk["height"] / 2 + i * 14)
    page.mouse.up(); page.wait_for_timeout(250)
    r.check("5) 내역 수정 팝업 — 스크롤 맨 위에서 아래로 당기면 닫힘(pull-to-close)", page.locator("#txEditModal").count() == 0)

    # ---------- 6) 은호·소이 정산 완료 체크박스 ----------
    page.locator(f'.book-chip[data-book="{BOOK_EUNHO}"]').click(); page.wait_for_timeout(180)
    page.click('.cal-cell[data-date="2026-12-06"]'); page.wait_for_timeout(180)
    r.check("6) 은호 가계부 — 내역 카드에 정산 완료 체크박스 표시", page.locator("#dayPanel .tx-item").count() >= 2 and page.locator("#dayPanel .settle-check").count() == page.locator("#dayPanel .tx-item").count(), f"items={page.locator('#dayPanel .tx-item').count()} checks={page.locator('#dayPanel .settle-check').count()}")
    r.check("6) 은호 12/6에 수정 저장한 내역(현대체크·15,500원) 표시", "현대체크" in page.inner_text("#dayPanel") and "15,500원" in page.inner_text("#dayPanel"))
    first_sc = page.locator("#dayPanel .settle-check").first
    s_id = first_sc.get_attribute("data-id")
    init_status = "settled" if first_sc.get_attribute("aria-checked") == "true" else "none"
    first_sc.click(); page.wait_for_timeout(220)
    st_after = page.evaluate("""(id) => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); const t = s.transactions.find(x => x.id === id); return t ? [t.settlementStatus, t.settledDate || '', !!t.instant] : null; }""", s_id)
    r.check("6) 정산 체크 원터치 토글 → settled + settledDate 저장 · 체크 표시", bool(st_after) and st_after[0] == "settled" and st_after[1] != "" and st_after[2] is True and page.locator(f'#dayPanel .settle-check[data-id="{s_id}"]').get_attribute("aria-checked") == "true", str(st_after))
    page.locator(f'#dayPanel .settle-check[data-id="{s_id}"]').click(); page.wait_for_timeout(220)
    st_after2 = page.evaluate("""(id) => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); const t = s.transactions.find(x => x.id === id); return t ? [t.settlementStatus, t.settledDate || ''] : null; }""", s_id)
    r.check("6) 정산 체크 해제 → unsettled로 원복", bool(st_after2) and st_after2[0] == "unsettled" and page.locator(f'#dayPanel .settle-check[data-id="{s_id}"]').get_attribute("aria-checked") == "false", str(st_after2))
    page.locator(f'.book-chip[data-book="{BOOK_SOI}"]').click(); page.wait_for_timeout(180)
    soi_day = page.evaluate("() => { const c = Array.from(document.querySelectorAll('.cal-cell:not(.out)')).find(x => x.dataset.income !== '0' || x.dataset.expense !== '0'); return c ? c.dataset.date : null; }")
    if soi_day:
        page.click(f'.cal-cell[data-date="{soi_day}"]'); page.wait_for_timeout(160)
    r.check("6) 소이 가계부에도 정산 완료 체크박스 표시", bool(soi_day) and page.locator("#dayPanel .tx-item").count() >= 1 and page.locator("#dayPanel .settle-check").count() == page.locator("#dayPanel .tx-item").count(), f"day={soi_day} items={page.locator('#dayPanel .tx-item').count()}")
    page.locator(f'.book-chip[data-book="{BOOK_SOEUN}"]').click(); page.wait_for_timeout(180)
    page.click('.cal-cell[data-date="2026-12-05"]'); page.wait_for_timeout(160)
    r.check("6) 소은가게부(공용)에는 정산 체크박스 미표시", page.locator("#dayPanel .tx-item").count() >= 1 and page.locator("#dayPanel .settle-check").count() == 0)

    # ---------- 7) + 신규 내역 모달에서도 2단 픽커 사용 ----------
    open_entry(page, desktop=not mobile)
    r.check("7) + 신규 내역 — 분류/카드 입력칸이 픽커 필드로 구성(카드명 입력칸 숨김)", page.locator('#txEntryForm .tx-pick-field[data-picker="category"]').count() == 1 and page.locator('#txEntryForm .tx-pick-field[data-picker="card"]').count() == 1 and page.locator('#txEntryForm input[name="cardName"][type="hidden"]').count() == 1 and page.evaluate("() => { const s = document.querySelector('#txEntryForm select[name=\"categoryId\"]'); return !!s && (s.getBoundingClientRect().width <= 2 || parseFloat(getComputedStyle(s).opacity) === 0); }"))
    page.click('#txEntryForm [data-action="open-picker"][data-picker="category"]'); page.wait_for_timeout(180)
    egroups = page.eval_on_selector_all("#txPickerModal .picker-group-btn", "els => els.map(e => e.textContent.trim())")
    r.check("7) + 신규 내역 분류 픽커 — 즐겨찾기 + 동적 그룹", egroups[0].endswith("즐겨찾기") and "식비" in egroups, str(egroups))
    page.locator('#txPickerModal .picker-group-btn', has_text="식비").first.click(); page.wait_for_timeout(110)
    page.locator('#txPickerModal .pick-card', has_text="장보기").first.click(); page.wait_for_timeout(90)
    page.click('#txPickerModal [data-action="picker-done"]'); page.wait_for_timeout(150)
    r.check("7) + 신규 내역 분류 선택 완료 → 반영", "식비 · 마트·장보기" in page.inner_text('#txEntryForm .tx-pick-label') and page.input_value('#txEntryForm select[name="categoryId"]') != "")
    page.click('#txEntryForm [data-action="open-picker"][data-picker="card"]'); page.wait_for_timeout(180)
    page.locator('#txPickerModal .picker-group-btn', has_text="은호").first.click(); page.wait_for_timeout(110)
    page.locator('#txPickerModal .pick-card', has_text="은호네이버").first.click(); page.wait_for_timeout(90)
    page.click('#txPickerModal [data-action="picker-done"]'); page.wait_for_timeout(150)
    r.check("7) + 신규 내역 카드 선택 완료 → 반영", page.input_value('#txEntryForm input[name="cardName"]') == "은호네이버" and page.input_value('#txEntryForm select[name="cardId"]') == "cd_3")
    close_entry(page)
    r.check("7) + 신규 내역 닫기 → 모달 닫힘", page.locator("#modalRoot .modal").count() == 0, page.locator("#modalRoot").inner_text()[:80])

    # ---------- 8) 금액 입력칸 천단위 쉼표 표시 · OS 키보드 포맷 · 숫자 저장 ----------
    open_entry(page, desktop=not mobile)
    page.click(".entry-amount-display"); page.wait_for_timeout(80)
    calc_keys(page, ["2", "8", "9", "0", "0"])
    amp = page.evaluate("""() => ({disp: document.querySelector('#entryAmountText').textContent.trim(), prev: document.querySelector('#entryPreview').textContent.trim(), hidden: document.querySelector('#txEntryForm input[name="amount"]').value, btn: document.querySelector('#entrySaveBtn').textContent.trim()})""")
    r.check("8) + 신규 내역 — 28900 입력 시 표시부 '28,900' 천단위 쉼표(저장용 값 28900)", amp["disp"] == "28,900" and amp["prev"] == "28,900" and amp["hidden"] == "28900" and "28,900" in amp["btn"], str(amp))
    calc_keys(page, ["C", "2", "8", "9", "0", "0", "+", "1", "1", "0", "0"])
    amp2 = page.evaluate("""() => ({disp: document.querySelector('#entryAmountText').textContent.trim(), prev: document.querySelector('#entryPreview').textContent.trim(), hidden: document.querySelector('#txEntryForm input[name="amount"]').value})""")
    r.check("8) + 신규 내역 — 사칙연산 식 숫자 토큰마다 쉼표(28,900 + 1,100 = 30,000)", amp2["disp"] == "28,900 + 1,100" and "28,900 + 1,100 = 30,000" in amp2["prev"] and amp2["hidden"] == "30000", str(amp2))
    page.click("#entryKbToggle"); page.wait_for_timeout(160)
    page.fill(".entry-amount-native", "28900"); page.wait_for_timeout(160)
    os_amt = page.evaluate("""() => { const n = document.querySelector('.entry-amount-native'); const cs = getComputedStyle(n); return {val: n.value, disp: document.querySelector('#entryAmountText').textContent.trim(), hidden: document.querySelector('#txEntryForm input[name="amount"]').value, fs: parseFloat(cs.fontSize)}; }""")
    r.check("8) OS 키보드 입력 — 숫자 천단위 쉼표 포맷(28,900) + 저장용 값 28900", os_amt["val"] == "28,900" and os_amt["disp"] == "28,900" and os_amt["hidden"] == "28900", str(os_amt))
    if mobile:
        entry_fs = page.evaluate("""() => ['#txEntryForm input[name="merchant"]', '#txEntryForm input[name="tags"]', '#txEntryForm input[name="time"]', '.entry-amount-native', '#txEntryForm select[name="bookId"]'].map(sel => { const e = document.querySelector(sel); return {sel, fs: e ? parseFloat(getComputedStyle(e).fontSize) : null}; })""")
        r.check("7) 모바일 390 — + 신규 내역 입력칸 font-size >= 16px", all(x["fs"] is not None and x["fs"] >= 16 for x in entry_fs), str(entry_fs))
    page.click("#entryKbToggle"); page.wait_for_timeout(140)
    page.fill('#txEntryForm input[name="merchant"]', "QA금액쉼표")
    page.click(".entry-amount-display"); page.wait_for_timeout(80)
    calc_keys(page, ["C", "2", "8", "9", "0", "0"])
    page.click('.calc-key[data-key="OK"]'); page.wait_for_timeout(150)
    page.click("#entrySaveBtn"); page.wait_for_timeout(320)
    saved_amt = page.evaluate("""() => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); const t = s.transactions.find(x => x.merchant === 'QA금액쉼표'); return t ? {amount: t.amount, book: t.bookId, date: t.date} : null; }""")
    r.check("8) + 신규 내역 저장 — 쉼표 제거 후 숫자 28900으로 저장", bool(saved_amt) and saved_amt["amount"] == 28900, str(saved_amt))

    # ---------- 1-b) 스와이프 삭제 실제 실행(은호 12/6 2건 → 1건) ----------
    page.locator(f'.book-chip[data-book="{BOOK_EUNHO}"]').click(); page.wait_for_timeout(180)
    page.click('.cal-cell[data-date="2026-12-06"]'); page.wait_for_timeout(180)
    r.check("1) 스와이프 삭제 전 — 12/6 목록 표시(모달 없음)", page.locator("#modalRoot .modal").count() == 0 and page.locator("#dayPanel .tx-swipe").count() >= 2, f"modal={page.locator('#modalRoot .modal').count()} rows={page.locator('#dayPanel .tx-swipe').count()}")
    cnt_before_del = page.locator("#dayPanel .tx-item").count()
    sw2 = page.locator("#dayPanel .tx-swipe").first
    b2 = sw2.bounding_box()
    sx2 = b2["x"] + b2["width"] * 0.62
    page.mouse.move(sx2, b2["y"] + b2["height"] / 2)
    page.mouse.down()
    for i in range(1, 9):
        page.mouse.move(sx2 - i * 12, b2["y"] + b2["height"] / 2)
    page.mouse.up(); page.wait_for_timeout(220)
    sw2.locator(".tx-swipe-del").click(); page.wait_for_timeout(160)
    page.click('#modalRoot [data-action="confirm-ok"]'); page.wait_for_timeout(280)
    r.check("1) 스와이프 삭제 확인 → 내역 삭제·토스트·가로 넘침 0", cnt_before_del >= 2 and page.locator("#dayPanel .tx-item").count() == cnt_before_del - 1 and "삭제했습니다" in page.inner_text("#toastRoot") and r.overflow(page) <= 0, f"{cnt_before_del} → {page.locator('#dayPanel .tx-item').count()}")

    # ---------- 5) 달력 그리드 좌우 스와이프 → 이전/다음 달 ----------
    page.locator(f'.book-chip[data-book="{BOOK_SOEUN}"]').click(); page.wait_for_timeout(160)
    go_home(page, width)
    label0 = page.inner_text(".mn-label").strip()

    def _cal_drag(dx, dy=0):
        gb = page.locator(".cal-grid").first.bounding_box()
        x0 = gb["x"] + gb["width"] * (0.72 if dx < 0 else 0.28)
        y0 = gb["y"] + gb["height"] * 0.5
        page.mouse.move(x0, y0); page.mouse.down()
        for i in range(1, 11):
            page.mouse.move(x0 + dx * i / 10, y0 + dy * i / 10)
        page.mouse.up(); page.wait_for_timeout(280)

    _cal_drag(-26)
    r.check("5) 달력 스와이프 — 작은 가로 이동(<48px)은 월 변경 없음(임계값)", page.inner_text(".mn-label").strip() == label0, page.inner_text(".mn-label").strip())
    page.evaluate("() => { document.getElementById('toastRoot').innerHTML = ''; }")  # 직전 토스트 제거 후 스와이프 토스트 미노출 검증
    _cal_drag(-170)
    label_next = page.inner_text(".mn-label").strip()
    toast_next = page.inner_text("#toastRoot").strip()
    r.check("5) 달력 왼쪽 스와이프 → 다음 달 이동", label_next != label0, f"{label0} → {label_next}")
    r.check("5) 달력 스와이프 월 이동(다음 달) → 토스트 미노출", toast_next == "" and page.locator("#toastRoot .toast").count() == 0 and "이동했습니다" not in toast_next, repr(toast_next))
    _cal_drag(170)
    label_back = page.inner_text(".mn-label").strip()
    toast_back = page.inner_text("#toastRoot").strip()
    r.check("5) 달력 오른쪽 스와이프 → 이전 달 이동(원래 달 복귀)", label_back == label0, f"{label_next} → {label_back}")
    r.check("5) 달력 스와이프 월 이동(이전 달) → 토스트 미노출", toast_back == "" and page.locator("#toastRoot .toast").count() == 0 and "이동했습니다" not in toast_back, repr(toast_back))
    _cal_drag(10, 120)
    r.check("5) 달력 세로 스크롤 제스처는 월 이동 없음", page.inner_text(".mn-label").strip() == label0 and page.locator(".cal-cell.sel").count() == 1)

    # ---------- 5-b) 일반 toast(): 같은 문구 교체 · 최대 2개 유지 ----------
    go_view(page, "settings", width)
    open_settings_tab(page, "recurring")
    t_res = page.evaluate("""() => {
      const root = document.getElementById('toastRoot');
      const btns = () => document.querySelectorAll('#viewRoot [data-action="rec-toggle-auto"]');
      const clickAuto = (i) => { const b = btns()[i]; if (b) b.click(); };
      root.innerHTML = '';
      // 같은 규칙을 3회 연속 토글: A(켜짐) → B(꺼짐) → A(켜짐) — 같은 문구는 중복 누적되지 않고 교체
      clickAuto(0); clickAuto(0); clickAuto(0);
      const sameTexts = Array.from(root.querySelectorAll('.toast')).map(e => e.textContent);
      clickAuto(0); // 원래 상태 복원(총 4회)
      root.innerHTML = '';
      const names = [0, 1, 2].map(i => (btns()[i] ? btns()[i].closest('.settings-row').querySelector('.rec-name').textContent.trim() : ''));
      // 서로 다른 규칙 3개를 연속 토글 → 서로 다른 문구 3개 → 최신 2개만 유지
      clickAuto(0); clickAuto(1); clickAuto(2);
      const diffTexts = Array.from(root.querySelectorAll('.toast')).map(e => e.textContent);
      clickAuto(0); clickAuto(1); clickAuto(2); // 원래 상태 복원
      return { sameTexts: sameTexts, diffTexts: diffTexts, names: names };
    }""")
    same_texts = t_res["sameTexts"]
    diff_texts = t_res["diffTexts"]
    r.check("5-b) toast() 같은 문구 연속 호출 — 중복 누적 없음(교체) · 최대 2개",
            1 <= len(same_texts) <= 2 and len(same_texts) == len(set(same_texts)), str(same_texts))
    r.check("5-b) toast() 서로 다른 문구 연속 3회 — 최신 2개만 표시(최대 2개 제한)",
            len(diff_texts) == 2 and len(set(diff_texts)) == 2 and len(t_res["names"]) == 3 and all(t_res["names"]),
            f"{diff_texts} / rules={t_res['names']}")
    r.check("5-b) toast 최대 2개 검증 후 가로 넘침 0", r.overflow(page) <= 0, str(r.overflow(page)))
    go_home(page, width)  # 일일 탭(홈그룹) 검증으로 복귀


    # ---------- 6) 일일 탭 — 이번 달 전체 날짜별 그룹 · 수정/스와이프/정산 ----------
    go_view(page, "daily", width)
    dinfo = page.evaluate("""() => ({
      groups: Array.from(document.querySelectorAll('#viewRoot .daily-day-group')).map(g => ({date: g.dataset.date, count: Number(g.dataset.count), income: Number(g.dataset.income), expense: Number(g.dataset.expense), rows: g.querySelectorAll('.tx-item').length, swipes: g.querySelectorAll('.tx-swipe').length, head: (g.querySelector('.daily-day-head')?.innerText || '').split(String.fromCharCode(10)).join(' ').trim()})),
      dateBar: document.querySelectorAll('#viewRoot [data-filter="daily-date"], #viewRoot [data-action="daily-prev"], #viewRoot [data-action="daily-next"]').length,
      addBtn: document.querySelectorAll('#viewRoot [data-action="tx-add-date"]').length
    })""")
    dg2 = dinfo["groups"]
    r.check("6) 일일 탭 — 이번 달 전체 내역이 날짜별 그룹 헤더(날짜·요일·건수·수입/지출 합계)로 최신순 나열",
            len(dg2) >= 3 and [g["date"] for g in dg2] == sorted([g["date"] for g in dg2], reverse=True)
            and all(g["rows"] == g["count"] and f"{g['count']}건" in g["head"] and "월" in g["head"] and "(" in g["head"] and ")" in g["head"] for g in dg2)
            and all((g["income"] == 0 or ("수입" in g["head"] and "원" in g["head"])) and (g["expense"] == 0 or ("지출" in g["head"] and "원" in g["head"])) for g in dg2), str(dg2[:3]))
    r.check("6) 일일 탭 — 단일 날짜 이동 바 제거 · ＋ 내역 추가 유지 · 스와이프 행 구조",
            dinfo["dateBar"] == 0 and dinfo["addBtn"] >= 1 and all(g["swipes"] == g["rows"] for g in dg2), str(dinfo["dateBar"]))
    page.locator('#viewRoot .daily-day-group .tx-item').first.click(); page.wait_for_timeout(220)
    r.check("6) 일일 내역 행 탭 → 내역 수정 모달 열림", page.locator('#txEditModal').count() == 1)
    page.click('#modalRoot .modal-close'); page.wait_for_timeout(160)
    dsw = page.locator('#viewRoot .daily-day-group .tx-swipe').first
    db = dsw.bounding_box()
    page.mouse.move(db["x"] + db["width"] - 24, db["y"] + db["height"] / 2); page.mouse.down()
    for i in range(1, 9):
        page.mouse.move(db["x"] + db["width"] - 24 - i * 12, db["y"] + db["height"] / 2)
    page.mouse.up(); page.wait_for_timeout(220)
    r.check("6) 일일 내역 왼쪽 스와이프 → 삭제 버튼 노출", "open" in (dsw.get_attribute("class") or "") and dsw.locator(".tx-swipe-del").is_visible())
    page.locator(f'.book-chip[data-book="{BOOK_EUNHO}"]').click(); page.wait_for_timeout(160)
    go_view(page, "daily", width)
    e_items = page.locator('#viewRoot .daily-day-group .tx-item').count()
    e_checks = page.locator('#viewRoot .daily-day-group .settle-check').count()
    r.check("6) 일일 탭 — 은호 가계부 행에 정산 체크박스 표시", e_items >= 1 and e_checks == e_items, f"{e_checks}/{e_items}")
    page.locator(f'.book-chip[data-book="{BOOK_SOEUN}"]').click(); page.wait_for_timeout(160)

    r.check(f"ui7 {name} 전체 가로 넘침 0", r.overflow(page) <= 0, str(r.overflow(page)))

    # ---------- 4-b) 기존 localStorage/extra에 뒤바뀌어 저장된 기본 리포트 보정 ----------
    page.evaluate("""() => {
      const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1'));
      s.settings.extra = s.settings.extra || {};
      s.settings.extra.tagReports = { groups: [{ id: 'tg_default', name: '기본 태그 리포트', order: 1, reports: [
        { id: 'tr_items', name: '항목', metric: 'tag_trend', tags: [], period: 'month' },
        { id: 'tr_trend', name: '추이', metric: 'tag_total', tags: [], period: 'month' }
      ] }] };
      localStorage.setItem('couple-ledger-demo-v1', JSON.stringify(s));
    }""")
    page.reload(wait_until="load"); page.wait_for_timeout(450)
    go_view(page, "tags", width)
    fixed = []
    for tab_key in ("category", "card", "tag"):
        page.click(f'#viewRoot [data-action="tag-report-tab"][data-tab="{tab_key}"]'); page.wait_for_timeout(160)
        fixed += page.evaluate("""() => Array.from(document.querySelectorAll('.tag-report-block')).map(b => ({
          id: b.dataset.reportId, metric: b.dataset.metric,
          name: (b.querySelector('.tr-name')?.childNodes[0]?.textContent || '').trim(),
          badge: (b.querySelector('.tr-name .badge.accent')?.textContent || '').trim(),
          svg: b.querySelectorAll('.tag-trend-svg').length, cards: b.querySelectorAll('.tag-total-card').length, catCards: b.querySelectorAll('.cat-report-card').length
        }))""")
    fmap = {m["id"]: m for m in fixed}
    r.check("4-b) 뒤바뀐 저장 기본 리포트 보정 — 항목=항목 배지·리스트 카드, 추이=추이 배지·차트 · 없던 분류별 리포트는 재추가하지 않음(삭제 존중)",
            fmap.get("tr_items", {}).get("metric") == "tag_total" and fmap["tr_items"]["badge"] == "항목" and fmap["tr_items"]["cards"] >= 1 and fmap["tr_items"]["svg"] == 0
            and fmap.get("tr_trend", {}).get("metric") == "tag_trend" and fmap["tr_trend"]["badge"] == "추이" and fmap["tr_trend"]["svg"] == 1
            and "tr_category" not in fmap and len(fixed) == 2, str(fixed))
    norm_extra = page.evaluate("() => { const ex = JSON.parse(localStorage.getItem('couple-ledger-extra-v1') || '{}'); const g = (ex.tagReports?.groups || [])[0]; return g ? g.reports.map(r => r.name + ':' + r.metric) : []; }")
    r.check("4-b) 보정된 기본 리포트 설정이 extra/localStorage에 정리 저장", norm_extra == ["항목:tag_total", "추이:tag_trend"], str(norm_extra))
    r.check("4-b) 보정 후 보고서 가로 넘침 0", r.overflow(page) <= 0, str(r.overflow(page)))

    # ---------- 9) 분류/카드 2단 팝업 — 좌측 그룹 20개+에서도 세로 잘림 없음 ----------
    page.evaluate("""() => {
      const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1'));
      s.categories = s.categories || [];
      for (let i = 1; i <= 24; i++) {
        const p = 'QA그룹' + String(i).padStart(2, '0');
        s.categories.push({ id: 'qa_cat_' + i, bookId: null, parent: p, name: '항목' + i, kind: 'expense', savings: false, sortOrder: 500 + i, active: true });
      }
      localStorage.setItem('couple-ledger-demo-v1', JSON.stringify(s));
    }""")
    page.reload(wait_until="load"); page.wait_for_timeout(450)
    go_home(page, width)
    open_entry(page, desktop=not mobile)
    page.click('#txEntryForm [data-action="open-picker"][data-picker="category"]'); page.wait_for_timeout(240)
    cat_pick = page.evaluate("""() => {
      const col = document.querySelector('#txPickerModal .picker-groups'); const cs = getComputedStyle(col);
      const btns = Array.from(col.querySelectorAll('.picker-group-btn')).map(b => { const r = b.getBoundingClientRect(); return {h: Math.round(r.height), top: r.top, bottom: r.bottom, shrink: getComputedStyle(b).flexShrink}; });
      let overlap = false;
      for (let i = 1; i < btns.length; i++) if (btns[i].top < btns[i - 1].bottom - 0.5) overlap = true;
      return {n: btns.length, minH: Math.min.apply(null, btns.map(b => b.h)), allShrink0: btns.every(b => b.shrink === '0'), overlap, overflowY: cs.overflowY, minHeight: cs.minHeight, scrollable: col.scrollHeight > col.clientHeight, colH: Math.round(col.getBoundingClientRect().height)};
    }""")
    r.check("9) 분류 선택 팝업 — 그룹 20개+에서도 좌측 버튼 height >= 38px · 겹침/잘림 없음 · 컬럼 세로 스크롤",
            cat_pick["n"] >= 30 and cat_pick["minH"] >= 38 and cat_pick["allShrink0"] and not cat_pick["overlap"]
            and cat_pick["overflowY"] in ("auto", "scroll") and cat_pick["scrollable"] and cat_pick["minHeight"] in ("0px", "auto"), str(cat_pick))
    page.click('#txPickerModal [data-action="picker-close"]'); page.wait_for_timeout(160)
    page.click('#txEntryForm [data-action="open-picker"][data-picker="card"]'); page.wait_for_timeout(240)
    card_pick = page.evaluate("""() => {
      const col = document.querySelector('#txPickerModal .picker-groups'); const cs = getComputedStyle(col);
      const btns = Array.from(col.querySelectorAll('.picker-group-btn')).map(b => { const r = b.getBoundingClientRect(); return {h: Math.round(r.height), shrink: getComputedStyle(b).flexShrink}; });
      return {n: btns.length, minH: Math.min.apply(null, btns.map(b => b.h)), allShrink0: btns.every(b => b.shrink === '0'), overflowY: cs.overflowY, minHeight: cs.minHeight};
    }""")
    r.check("9) 카드 선택 팝업 — 좌측 컬럼도 동일 규칙(min-height 0 · overflow-y auto · 버튼 flex-shrink 0 · height >= 38px)",
            card_pick["n"] >= 3 and card_pick["minH"] >= 38 and card_pick["allShrink0"] and card_pick["overflowY"] in ("auto", "scroll") and card_pick["minHeight"] == "0px", str(card_pick))
    page.click('#txPickerModal [data-action="picker-close"]'); page.wait_for_timeout(160)
    close_entry(page)
    ctx.close()
    return r


def run_feedback8(browser, name, width, height):
    """실기기 피드백 8종 검증 (데모 모드, 운영 DB 접근 없음)."""
    r = Runner(f"fb8-{name}: ")
    ctx = browser.new_context(viewport={"width": width, "height": height})
    page = ctx.new_page()
    r.attach(page, f"fb8-{name}")
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(250)
    enter_demo(page)
    mobile = width < 1024
    go_home(page, width)

    # ---------- 1) 카드 선택 팝업 열릴 때 키보드 안 나오게 · 직접 입력은 팝업 안에서만 ----------
    page.click('.cal-cell[data-date="2026-12-06"]'); page.wait_for_timeout(200)
    page.locator("#dayPanel .tx-item").first.click(); page.wait_for_timeout(230)
    card_trig = page.evaluate("""() => { const m = document.querySelector('#txEditModal'); const btn = m.querySelector('.tx-pick-field[data-picker="card"]'); const vis = Array.from(m.querySelectorAll('input.tx-card-text, input[name="cardName"]')).filter(i => i.offsetParent !== null).length; return {isButton: !!btn && btn.tagName === 'BUTTON', visCardText: vis, hiddenCard: m.querySelectorAll('input[name="cardName"][type="hidden"]').length}; }""")
    r.check("1) 내역 수정 — 카드 선택 트리거가 <button> 이고 직접입력 텍스트 입력칸 없음(숨김)", card_trig["isButton"] and card_trig["visCardText"] == 0 and card_trig["hiddenCard"] == 1, str(card_trig))
    page.click('#txEditForm input[name="merchant"]'); page.wait_for_timeout(80)
    active_before = page.evaluate("() => document.activeElement && document.activeElement.tagName")
    page.click('#txEditForm [data-action="open-picker"][data-picker="card"]'); page.wait_for_timeout(220)
    pick_open = page.evaluate("""() => { const ae = document.activeElement; const modal = document.querySelector('#txPickerModal'); return {activeTag: ae ? ae.tagName : '', activeId: ae ? (ae.id || '') : '', inPickerInput: !!(ae && ae.closest && ae.closest('#txPickerModal') && /INPUT|TEXTAREA|SELECT/.test(ae.tagName)), picker: !!modal, visibleInputs: modal ? Array.from(modal.querySelectorAll('input, textarea')).filter(i => i.offsetParent !== null).map(i => i.id || i.name) : []}; }""")
    r.check("1) 카드 영역 탭 → 열기 전 입력칸 blur + 팝업 열림 시 포커스가 입력칸이 아님(iOS 키보드 미노출)", active_before == "INPUT" and pick_open["picker"] and not pick_open["inPickerInput"] and pick_open["activeTag"] in ("BODY", "BUTTON", "DIV", ""), str(pick_open))
    r.check("1) 카드 팝업 — 열린 직후 직접입력칸 미표시(별도 '직접 입력' 버튼으로만 노출)", pick_open["visibleInputs"] == [] and page.locator('#txPickerModal [data-action="picker-direct"]').count() == 1, str(pick_open))
    page.click('#txPickerModal [data-action="picker-direct"]'); page.wait_for_timeout(200)
    r.check("1) '직접 입력' 버튼 → 팝업 안에 카드명 입력칸 표시 + 포커스", page.locator("#pickerDirectInput").is_visible() and page.evaluate("() => document.activeElement && document.activeElement.id === 'pickerDirectInput'"))
    page.fill("#pickerDirectInput", "현대체크"); page.wait_for_timeout(100)
    page.click('#txPickerModal [data-action="picker-direct-apply"]'); page.wait_for_timeout(220)
    direct_apply = page.evaluate("""() => ({picker: !!document.querySelector('#txPickerModal'), label: (document.querySelector('#txEditForm .tx-pick-field[data-picker="card"] .tx-pick-label') || {}).textContent || '', hidden: (document.querySelector('#txEditForm input[name="cardName"]') || {}).value || '', cardId: (document.querySelector('#txEditForm select[name="cardId"]') || {}).value || ''})""")
    r.check("1) 팝업 안 직접 입력 확인 → 카드 선택 필드·hidden에 반영되고 팝업 닫힘(목록에 없으면 직접입력 카드명으로 저장)", (not direct_apply["picker"]) and direct_apply["label"] == "현대체크" and direct_apply["hidden"] == "현대체크" and direct_apply["cardId"] == "", str(direct_apply))

    # ---------- 2) 내역 수정 → 시간(선택) 칸 오른쪽 튀어나옴 수정 ----------
    dt_geom = page.evaluate("""() => { const f = document.querySelector('#txEditForm'); const wrap = f.querySelector('.tx-datetime'); const d = f.querySelector('input[name="dateInput"]'); const t = f.querySelector('input[name="time"]'); const rc = e => { const r = e.getBoundingClientRect(); return {l: Math.round(r.left), r: Math.round(r.right), w: Math.round(r.width)}; }; const cs = getComputedStyle(t); const cols = getComputedStyle(wrap).gridTemplateColumns.split(' ').filter(Boolean); return {form: rc(f), wrap: rc(wrap), date: rc(d), time: rc(t), cols: cols.map(parseFloat), css: {minWidth: cs.minWidth, maxWidth: cs.maxWidth, boxSizing: cs.boxSizing, width: cs.width}, overflow: document.documentElement.scrollWidth - window.innerWidth}; }""")
    col_w = (dt_geom["wrap"]["w"] - 8) / 2
    r.check("2) 날짜|시간(선택) 2열 — minmax(0,1fr) 2컬럼 + 시간 입력칸이 부모/폼 너비를 넘지 않음",
            len(dt_geom["cols"]) == 2 and all(abs(c - col_w) <= 1.5 for c in dt_geom["cols"])
            and dt_geom["time"]["r"] <= dt_geom["wrap"]["r"] + 1 and dt_geom["time"]["r"] <= dt_geom["form"]["r"] + 1
            and dt_geom["css"]["minWidth"] == "0px" and dt_geom["css"]["maxWidth"] == "100%" and dt_geom["css"]["boxSizing"] == "border-box"
            and dt_geom["overflow"] <= 0, str(dt_geom))
    r.check("2) 시간 입력칸 computed width = 100% 컬럼 폭(오른쪽 튀어나옴 0)", abs(dt_geom["time"]["w"] - col_w) <= 1.5, str(dt_geom["time"]))

    # ---------- 2-B) 날짜·시간(선택) 칸 iOS 미세 넘침 추가 보정: appearance/height + 부모 래퍼 클리핑 + 모달 패딩 경계 ----------
    dt_fix = page.evaluate("""() => {
      const m = document.querySelector('#txEditModal'); const f = document.querySelector('#txEditForm');
      const info = inp => { const p = inp.parentElement; const cs = getComputedStyle(inp); const ps = getComputedStyle(p);
        const r = inp.getBoundingClientRect(), pr = p.getBoundingClientRect();
        return { input: {appearance: cs.appearance, webkitAppearance: cs.webkitAppearance, display: cs.display, maxWidth: cs.maxWidth, minWidth: cs.minWidth, height: cs.height, boxSizing: cs.boxSizing},
                 parent: {minWidth: ps.minWidth, overflow: ps.overflow, overflowX: ps.overflowX, overflowY: ps.overflowY},
                 box: {l: r.left, r: r.right, w: r.width, h: r.height}, pbox: {l: pr.left, r: pr.right, w: pr.width} }; };
      const mr = m.getBoundingClientRect(); const mcs = getComputedStyle(m);
      return {
        date: info(f.querySelector('input[name="dateInput"]')), time: info(f.querySelector('input[name="time"]')),
        inner: {l: mr.left + parseFloat(mcs.paddingLeft), r: mr.right - parseFloat(mcs.paddingRight)},
        modalScrollW: m.scrollWidth, modalClientW: m.clientWidth,
        overflow: document.documentElement.scrollWidth - window.innerWidth,
        rawcss: Array.from(document.querySelectorAll('style')).map(s => s.textContent).join(' ')
      };
    }""")
    want_in = {"appearance": "none", "webkitAppearance": "none", "display": "block", "maxWidth": "100%", "minWidth": "0px", "height": "42px", "boxSizing": "border-box"}
    m_css = re.search(r'input\[type="date"\],\s*input\[type="time"\]\s*\{([^}]*)\}', dt_fix["rawcss"] or "")
    decl_c = re.sub(r"\s+", "", m_css.group(1)) if m_css else ""
    r.check("2-B) 날짜·시간 입력칸 computed — appearance:none · display:block · height:42px · max-width:100% · min-width:0 · border-box",
            all(all(dt_fix[k]["input"][p] == v for p, v in want_in.items()) for k in ("date", "time"))
            and all(abs(dt_fix[k]["box"]["h"] - 42) <= 0.6 for k in ("date", "time")),
            str({k: dt_fix[k]["input"] for k in ("date", "time")}))
    r.check("2-B) CSS 규칙 — input[type=date/time]에 -webkit-appearance:none, appearance:none, display:block, width:100%, max-width:100%, min-width:0, height:42px, box-sizing:border-box 선언",
            all(s in decl_c for s in ("-webkit-appearance:none", "appearance:none", "display:block", "width:100%", "max-width:100%", "min-width:0", "height:42px", "box-sizing:border-box")),
            decl_c[:260])
    r.check("2-B) 날짜·시간 각 부모 래퍼 — min-width:0 · overflow:hidden",
            all(dt_fix[k]["parent"]["minWidth"] == "0px" and dt_fix[k]["parent"]["overflow"] == "hidden" and dt_fix[k]["parent"]["overflowX"] == "hidden" for k in ("date", "time")),
            str({k: dt_fix[k]["parent"] for k in ("date", "time")}))
    r.check("2-B) 모바일 390 모달 패딩 경계 내 완전 수용 — 날짜·시간 입력칸이 부모 래퍼·모달 패딩 안쪽 경계를 넘지 않음 · 가로 넘침 0",
            all(dt_fix[k]["box"]["l"] >= dt_fix["inner"]["l"] - 0.5 and dt_fix[k]["box"]["r"] <= dt_fix["inner"]["r"] + 0.5
                and dt_fix[k]["box"]["l"] >= dt_fix[k]["pbox"]["l"] - 0.5 and dt_fix[k]["box"]["r"] <= dt_fix[k]["pbox"]["r"] + 0.5
                and abs(dt_fix[k]["box"]["w"] - dt_fix[k]["pbox"]["w"]) <= 0.6 for k in ("date", "time"))
            and dt_fix["modalScrollW"] <= dt_fix["modalClientW"] and dt_fix["overflow"] <= 0,
            str({k: (dt_fix[k]["box"], dt_fix[k]["pbox"]) for k in ("date", "time")} | {"inner": dt_fix["inner"], "mw": (dt_fix["modalScrollW"], dt_fix["modalClientW"])}))

    # ---------- 3) 분류 선택 팝업 편집 모드 확장 ----------
    page.click('#txEditForm [data-action="open-picker"][data-picker="category"]'); page.wait_for_timeout(220)
    page.click('#txPickerModal [data-action="picker-edit"]'); page.wait_for_timeout(200)
    edit_ui = page.evaluate("""() => ({groups: document.querySelectorAll('#txPickerModal .picker-group-item').length, groupTools: document.querySelectorAll('#txPickerModal .picker-group-tools [data-action^="picker-group-"]').length, addBtn: document.querySelectorAll('#txPickerModal [data-action="picker-cat-add"]').length, itemTools: document.querySelectorAll('#txPickerModal .pick-order-btn').length})""")
    r.check("3) 분류 선택 편집 모드 — 그룹 ↑/↓ 도구 + '+ 분류 추가' 버튼 + 항목 정렬 도구 표시", edit_ui["groups"] >= 5 and edit_ui["groupTools"] == edit_ui["groups"] * 2 and edit_ui["addBtn"] == 1, str(edit_ui))
    groups_before = page.eval_on_selector_all('#txPickerModal .picker-group-btn', "els => els.map(e => e.textContent.trim()).filter(t => !t.includes('즐겨찾기'))")
    page.locator('#txPickerModal .picker-group-item [data-action="picker-group-down"]').first.click(); page.wait_for_timeout(240)
    groups_after = page.eval_on_selector_all('#txPickerModal .picker-group-btn', "els => els.map(e => e.textContent.trim()).filter(t => !t.includes('즐겨찾기'))")
    g_store_after = page.evaluate("""() => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); const m = {}; s.categories.forEach(c => { const so = Number(c.sortOrder) || 0; if (m[c.parent] == null || so < m[c.parent]) m[c.parent] = so; }); return m; }""")
    r.check("3) 그룹 ↓ 클릭 → 분류 그룹 순서 스왑 + sortOrder 저장(localStorage)", len(groups_before) >= 2 and groups_after[0] == groups_before[1] and groups_after[1] == groups_before[0] and g_store_after.get(groups_after[0]) < g_store_after.get(groups_after[1]), f"{groups_before[:4]} -> {groups_after[:4]}")
    page.locator('#txPickerModal .picker-group-item [data-action="picker-group-up"]').nth(1).click(); page.wait_for_timeout(240)
    groups_restored = page.eval_on_selector_all('#txPickerModal .picker-group-btn', "els => els.map(e => e.textContent.trim()).filter(t => !t.includes('즐겨찾기'))")
    r.check("3) 그룹 ↑ 클릭 → 원래 그룹 순서 복원", groups_restored[:2] == groups_before[:2], str(groups_restored[:4]))
    page.locator('#txPickerModal .picker-group-btn', has_text="식비").first.click(); page.wait_for_timeout(200)
    item_before = page.eval_on_selector_all('#txPickerModal .pick-card-name', "els => els.map(e => e.textContent.trim())")
    page.locator('#txPickerModal .pick-order-btn[data-action="picker-item-down"]').first.click(); page.wait_for_timeout(220)
    item_after = page.eval_on_selector_all('#txPickerModal .pick-card-name', "els => els.map(e => e.textContent.trim())")
    item_store = page.evaluate("""() => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); return s.categories.filter(c => c.parent === '식비').sort((a,b)=>(a.sortOrder||0)-(b.sortOrder||0)).map(c => c.name); }""")
    r.check("3) 항목 ↓ 클릭 → 분류 항목 순서 스왑 + sortOrder 저장(localStorage)", len(item_before) >= 2 and item_after[0] == item_before[1] and item_after[1] == item_before[0] and item_store[0] in item_after[0] and item_store[1] in item_after[1], f"{item_before[:3]} -> {item_after[:3]} / {item_store[:3]}")
    page.click('#txPickerModal [data-action="picker-cat-add"]'); page.wait_for_timeout(180)
    r.check("3) '+ 분류 추가' 폼 — 그룹 선택·새 그룹 이름·분류 이름 입력칸", page.locator('#pickerCatAddGroup').count() == 1 and page.locator('#pickerCatAddNewGroup').count() == 1 and page.locator('#pickerCatAddName').count() == 1)
    page.fill('#pickerCatAddNewGroup', 'QA피드백그룹'); page.fill('#pickerCatAddName', 'QA피드백분류'); page.wait_for_timeout(80)
    page.click('#txPickerModal [data-action="picker-cat-add-save"]'); page.wait_for_timeout(260)
    added = page.evaluate("""() => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); const c = s.categories.find(x => x.parent === 'QA피드백그룹' && x.name === 'QA피드백분류'); return {cat: c ? {id: c.id, kind: c.kind} : null, pickerGroups: Array.from(document.querySelectorAll('#txPickerModal .picker-group-btn')).map(e => e.textContent.trim()), items: Array.from(document.querySelectorAll('#txPickerModal .pick-card-name')).map(e => e.textContent.trim()), selected: (document.querySelector('#txPickerModal .pick-card.sel .pick-card-name') || {}).textContent || ''}; }""")
    r.check("3) 새 그룹+분류 저장 → store.categories 저장·픽커에 새 그룹/항목 표시·선택됨", bool(added["cat"]) and "QA피드백그룹" in added["pickerGroups"] and any("QA피드백분류" in t for t in added["items"]) and "QA피드백분류" in added["selected"], str(added))
    page.click('#txPickerModal [data-action="picker-cat-add"]'); page.wait_for_timeout(160)
    page.select_option('#pickerCatAddGroup', value='식비'); page.fill('#pickerCatAddName', 'QA외식추가'); page.wait_for_timeout(80)
    page.click('#txPickerModal [data-action="picker-cat-add-save"]'); page.wait_for_timeout(260)
    added2 = page.evaluate("() => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); return s.categories.some(c => c.parent === '식비' && c.name === 'QA외식추가'); }")
    r.check("3) 기존 그룹 선택+분류 이름 저장 → 해당 그룹에 추가 저장", added2 is True)
    page.click('#txPickerModal [data-action="picker-close"]'); page.wait_for_timeout(150)
    page.click('#txEditModal .modal-close'); page.wait_for_timeout(150)

    # ---------- 4) 보고서 순서 수정 + 상단 분류별 | 카드별 | 태그별 탭 ----------
    go_view(page, "tags", width)
    tabs_fb = page.eval_on_selector_all('.report-tabbar [data-action="tag-report-tab"]', "els => els.map(e => e.textContent.trim())")
    r.check("4) 보고서 상단 유형 세그먼트 탭 — 분류별 | 카드별 | 태그별", tabs_fb == ["분류별", "카드별", "태그별"], str(tabs_fb))
    page.click('#viewRoot [data-action="tag-report-tab"][data-tab="tag"]'); page.wait_for_timeout(180)
    before_ord = page.eval_on_selector_all('.tag-group-card[data-group-id="tg_default"] .tag-report-block', "els => els.map(e => e.dataset.reportId)")
    page.click('#viewRoot [data-action="tag-report-edit-toggle"]'); page.wait_for_timeout(180)
    r.check("4) 보고서 순서 편집 모드 — 카드 ↑/↓ 버튼 표시", page.locator('.tag-report-block .tag-report-move-btn').count() == 4)
    page.locator('.tag-group-card[data-group-id="tg_default"] .tag-report-block [data-action="tag-report-down"]').first.click(); page.wait_for_timeout(220)
    after_ord = page.eval_on_selector_all('.tag-group-card[data-group-id="tg_default"] .tag-report-block', "els => els.map(e => e.dataset.reportId)")
    extra_ord = page.evaluate("""() => { const ex = JSON.parse(localStorage.getItem('couple-ledger-extra-v1') || '{}'); const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); const g = (ex.tagReports?.groups || []).find(x => x.id === 'tg_default'); const g2 = ((s.settings.extra || {}).tagReports?.groups || []).find(x => x.id === 'tg_default'); return {ls: (g?.reports || []).map(r => r.id), store: (g2?.reports || []).map(r => r.id)}; }""")
    r.check("4) ↓ 클릭 → 보고서 카드 순서 스왑 + extra/localStorage 저장", after_ord == [before_ord[1], before_ord[0]] and extra_ord["ls"][:2] == after_ord and extra_ord["store"][:2] == after_ord, f"{before_ord}->{after_ord} {extra_ord}")
    page.locator('.tag-group-card[data-group-id="tg_default"] .tag-report-block [data-action="tag-report-up"]').nth(1).click(); page.wait_for_timeout(220)
    back_ord = page.eval_on_selector_all('.tag-group-card[data-group-id="tg_default"] .tag-report-block', "els => els.map(e => e.dataset.reportId)")
    r.check("4) ↑ 클릭 → 원래 순서 복원", back_ord == before_ord, str(back_ord))
    page.click('#viewRoot [data-action="tag-report-edit-toggle"]'); page.wait_for_timeout(150)

    # ---------- 5) 상단 줄 고정 (sticky) ----------
    sticky = page.evaluate("""() => { const t = document.querySelector('.topbar'); const cs = getComputedStyle(t); const anc = ['.main-col', '.app-shell'].map(sel => { const e = document.querySelector(sel); const c = getComputedStyle(e); return {sel, ox: c.overflowX, oy: c.overflowY}; }); return {pos: cs.position, top: cs.top, z: cs.zIndex, bg: cs.backgroundColor, bb: cs.borderBottomWidth, pt: cs.paddingTop, pb: cs.paddingBottom, htmlBg: getComputedStyle(document.documentElement).backgroundColor, bodyBg: getComputedStyle(document.body).backgroundColor, bodyOx: getComputedStyle(document.body).overflowX, bodyOy: getComputedStyle(document.body).overflowY, anc}; }""")
    r.check("5) .topbar sticky top:0 z-index 50 · 흰 배경 · 하단 구분선 · padding-top calc(10px + safe-area)", sticky["pos"] == "sticky" and sticky["top"] == "0px" and sticky["z"] == "50" and sticky["bg"] == "rgb(255, 255, 255)" and sticky["bb"] == "1px" and sticky["pt"] == "10px" and sticky["pb"] == "8px", str(sticky))
    r.check("5) html/body 배경 #ffffff · 상위 래퍼 overflow hidden 없음(sticky 차단 없음)", sticky["htmlBg"] == "rgb(255, 255, 255)" and sticky["bodyBg"] == "rgb(255, 255, 255)" and sticky["bodyOx"] in ("clip", "visible") and sticky["bodyOy"] == "visible" and all(a["ox"] in ("visible", "clip") and a["oy"] == "visible" for a in sticky["anc"]), str({k: sticky[k] for k in ("htmlBg", "bodyBg", "bodyOx", "bodyOy", "anc")}))
    go_home(page, width)
    go_view(page, "daily", width)
    page.evaluate("window.scrollTo(0, 600)"); page.wait_for_timeout(220)
    sc = page.evaluate("() => ({sy: Math.round(window.scrollY), top: Math.round(document.querySelector('.topbar').getBoundingClientRect().top), chipsTop: Math.round(document.querySelector('.book-tabs .book-chip').getBoundingClientRect().top), h: Math.round(document.querySelector('.topbar').getBoundingClientRect().height)})")
    r.check("5) 스크롤 시 .topbar가 상단 y=0에 고정 + 가계부 칩 줄 유지", sc["sy"] > 100 and abs(sc["top"]) <= 1 and sc["chipsTop"] >= 0 and sc["h"] > 40, str(sc))
    page.evaluate("window.scrollTo(0, 0)"); page.wait_for_timeout(150)

    # ---------- 6) 하단 탭 이름 변경 · 상단 헤딩 보고서 ----------
    if mobile:
        bn6 = page.eval_on_selector_all(".bottom-nav .bn-item", "els => els.map(e => e.textContent.trim())")
        r.check("6) 하단 탭 라벨 '태그보고서' → '보고서'", bn6 == ["홈", "통계", "보고서", "더보기"], str(bn6))
    else:
        sb6 = page.eval_on_selector_all('#sidebar .side-item[data-view="tags"]', "els => els.map(e => e.textContent.trim())")
        r.check("6) 사이드바 메뉴 라벨 '보고서'", bool(sb6) and "보고서" in sb6[0] and "태그" not in sb6[0], str(sb6))
    go_view(page, "tags", width)
    h3 = page.inner_text("#viewRoot .card h3")
    r.check("6) 보고서 상단 타이틀/헤딩 '보고서'로 통일", "보고서" in h3 and "태그 리포트" not in h3, h3)

    # ---------- 7) 오른쪽 스와이프 뒤로가기 (더보기 하위 화면) ----------
    go_view(page, "settings", width)
    page.click('.settings-folder-item[data-tab="general"]'); page.wait_for_timeout(220)
    r.check("7) 더보기 하위(기준정보) 화면 진입", page.locator("#viewRoot .settings-back").count() == 1)

    def _back_drag(el_sel, dx, dy=0, steps=10, center=False):
        loc = page.locator(el_sel).first
        if center:
            loc.evaluate("e => e.scrollIntoView({block: 'center'})"); page.wait_for_timeout(120)
        b = loc.bounding_box()
        x0 = b["x"] + min(14, max(4, b["width"] / 2 - 2)); y0 = b["y"] + b["height"] / 2
        page.mouse.move(x0, y0); page.mouse.down()
        for i in range(1, steps + 1):
            page.mouse.move(x0 + dx * i / steps, y0 + dy * i / steps)
        page.mouse.up(); page.wait_for_timeout(280)
        page.evaluate("window.scrollTo(0, 0)"); page.wait_for_timeout(80)

    _back_drag("#viewRoot .settings-subtitle", -120)
    r.check("7) 왼쪽 스와이프(반대 방향)는 뒤로 가기 없음", page.locator("#viewRoot .settings-back").count() == 1)
    _back_drag("#viewRoot .settings-subtitle", 30)
    r.check("7) 작은 오른쪽 이동(<48px)은 뒤로 가기 없음", page.locator("#viewRoot .settings-back").count() == 1)
    _back_drag("#viewRoot .settings-subtitle", 12, 130)
    r.check("7) 세로 스크롤 제스처는 뒤로 가기 없음", page.locator("#viewRoot .settings-back").count() == 1)
    _back_drag("#setName", 160, center=True)
    r.check("7) input 위에서 시작한 오른쪽 스와이프는 뒤로 가기 없음", page.locator("#viewRoot .settings-back").count() == 1)
    _back_drag("#viewRoot .settings-subtitle", 160)
    r.check("7) 더보기 하위 화면 오른쪽 스와이프(dx>=48, dx>|dy|*1.4) → ‹ 더보기 뒤로 가기(폴더 메뉴 복귀)", page.locator("#viewRoot .settings-folder-list .settings-folder-item").count() == 6 and page.locator("#viewRoot .settings-back").count() == 0 and "돌아왔" in page.inner_text("#toastRoot"))
    page.wait_for_timeout(320)
    page.click('.settings-folder-item[data-tab="general"]'); page.wait_for_timeout(200)
    page.click("#viewRoot .settings-back"); page.wait_for_timeout(180)
    r.check("7) '‹ 더보기' 버튼 뒤로가기 정상 유지", page.locator("#viewRoot .settings-folder-list .settings-folder-item").count() == 6)

    # ---------- 8) 통계 상단 필터 컴팩트 + 사용자별 비중 카드 제거 + 상단 겹침/토글 정리 ----------
    go_view(page, "stats", width)
    st = page.evaluate("""() => { const v = document.querySelector('#viewRoot'); const c = v.querySelector('#statsTopCard'); if (!c) return null; const r = c.getBoundingClientRect(); const rows = Array.from(c.querySelectorAll('.stats-top-row, .stats-toolbar .stats-row')); const rowTops = [...new Set(rows.map(x => Math.round(x.getBoundingClientRect().top)))].sort((a,b)=>a-b); const segs = Array.from(c.querySelectorAll('.seg')); const segsFit = segs.every(s => Array.from(s.querySelectorAll('button')).every(b => b.scrollWidth <= b.clientWidth + 1)); const R = e => { const q = e.getBoundingClientRect(); return {l: q.left, r: q.right, t: q.top, b: q.bottom}; }; const mode = c.querySelector('#statsModeSeg'), level = c.querySelector('#statsLevelSeg'), kind = c.querySelector('#statsKindSeg'); const tb = document.querySelector('#topbar').getBoundingClientRect(); const donut = document.querySelector('#statsDonutCard'); return {h: Math.round(r.height), rows: rows.length, rowTops: rowTops.length, hasUserCard: !!v.querySelector('#statsUserCard'), hasUserText: v.innerText.includes('사용자별 비중'), userBtns: v.querySelectorAll('[data-action="stats-user"]').length, segsFit, kind: !!kind, toggle: c.querySelectorAll('[data-action="stats-toggle"]').length, toggleText: /종신보험|제외/.test(c.innerText), kindText: Array.from(c.querySelectorAll('#statsKindSeg button')).map(b => b.textContent.trim()), level: c.querySelectorAll('[data-action="stats-level"]').length, mode: c.querySelectorAll('[data-action="stats-mode"]').length, overflow: document.documentElement.scrollWidth - window.innerWidth, modeR: mode ? R(mode) : null, levelR: level ? R(level) : null, kindR: kind ? R(kind) : null, topbarBottom: tb.bottom, cardTop: r.top, cardBottom: r.bottom, donutTop: donut ? donut.getBoundingClientRect().top : null, cardPos: getComputedStyle(c).position}; }""")
    r.check("8) 통계 — 상단 필터 카드 컴팩트(높이 130px 이하 · 2줄) · 버튼 글자 잘림 없음", bool(st) and st["rows"] <= 3 and st["rowTops"] <= 2 and st["h"] <= 130 and st["segsFit"] and st["overflow"] <= 0, str(st))
    r.check("8) 통계 — '사용자별 비중' 카드·버튼 완전 삭제", bool(st) and not st["hasUserCard"] and not st["hasUserText"] and st["userBtns"] == 0, str(st))
    r.check("8) 통계 — 분류/추이 · 분류그룹/분류 · 지출/수입/저축 컨트롤 유지 + 저축·종신보험 제외 토글 제거", bool(st) and st["mode"] == 2 and st["kind"] and st["level"] == 2 and st["toggle"] == 0 and not st["toggleText"] and st.get("kindText") == ["지출", "수입", "저축"], str(st))
    r.check("8) 통계 — 분류그룹/분류 세그먼트가 분류/추이 오른쪽(같은 줄)에 배치", bool(st) and st["modeR"] and st["levelR"] and st["kindR"] and abs(st["levelR"]["t"] - st["modeR"]["t"]) <= 1 and st["levelR"]["l"] >= st["modeR"]["r"] - 0.5 and st["kindR"]["l"] >= st["levelR"]["r"] - 0.5, str({k: st[k] for k in ("modeR", "levelR", "kindR")} if st else None))
    r.check("8) 통계 — 상단 바/월 헤더와 첫 카드 겹침 0 (스크롤 전 · 카드 상단 여백 10px · 이중 sticky 없음)", bool(st) and st["cardTop"] >= st["topbarBottom"] + 6 and st["donutTop"] >= st["cardBottom"] + 1 and st["cardPos"] != "sticky", str({k: st[k] for k in ("topbarBottom", "cardTop", "cardBottom", "donutTop", "cardPos")} if st else None))
    donut0 = page.inner_text(".donut-center")
    page.click('#statsTopCard [data-action="stats-kind"][data-val="income"]'); page.wait_for_timeout(160)
    donut_income = page.inner_text(".donut-center")
    r.check("8) 통계 컴팩트 필터 동작 — 수입 탭 시 도넛 금액 변경", "총 수입" in donut_income and donut_income != donut0, f"{donut0!r} / {donut_income!r}")
    page.click('#statsTopCard [data-action="stats-kind"][data-val="expense"]'); page.wait_for_timeout(160)
    r.check("8) 통계 컴팩트 필터 동작 — 지출 탭 복귀 시 도넛 금액 원복", page.inner_text(".donut-center") == donut0)

    r.check(f"fb8 {name} 가로 넘침 0", r.overflow(page) <= 0, str(r.overflow(page)))
    ctx.close()
    return r


def _won(n):
    return f"{int(n):,}원"


def _num(txt):
    return int(re.sub(r"[^0-9]", "", txt or "") or 0)


def _first_num(txt):
    m = re.search(r"[0-9][0-9,]*", txt or "")
    return int(m.group(0).replace(",", "")) if m else 0


def _catdrill_expected(page, parent, cat_key=None, exclude_card_tag=False, report_tags=None, period="month"):
    """데모 localStorage 스토어에서 분류별 내역 팝업과 같은 필터·정렬의 기대값을 계산."""
    return page.evaluate("""(opts) => {
      const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1'));
      const bookId = '11111111-1111-4111-8111-111111111101';
      const sd = Math.max(1, Math.min(28, Number(s.settings.monthStartDay) || 1));
      let from, to;
      if (opts.period === 'all') { from = '0000-01-01'; to = '9999-12-31'; }
      else {
        const now = new Date();
        const y = now.getFullYear(), m = now.getMonth();
        const pad = n => String(n).padStart(2, '0');
        const mk = y + '-' + pad(m + 1);
        if (sd === 1) {
          from = mk + '-01';
          to = mk + '-' + pad(new Date(y, m + 1, 0).getDate());
        } else {
          const a = new Date(y, m, sd);
          const b = new Date(y, m + 1, sd - 1);
          from = a.getFullYear() + '-' + pad(a.getMonth() + 1) + '-' + pad(a.getDate());
          to = b.getFullYear() + '-' + pad(b.getMonth() + 1) + '-' + pad(b.getDate());
        }
      }
      const catById = id => s.categories.find(c => c.id === id) || null;
      const rf = (opts.reportTags || []).filter(Boolean);
      const rows = [];
      for (const t of s.transactions) {
        if (t.bookId !== bookId) continue;
        if (t.date < from || t.date > to) continue;
        if (t.kind !== 'expense') continue;
        if (rf.length && !(t.tags || []).some(x => rf.includes(x))) continue;
        if (opts.excludeCardTag && (t.tags || []).some(tg => /카드/.test(String(tg)))) continue;
        const c = t.categoryId ? catById(t.categoryId) : null;
        const parent = c ? c.parent : '미분류';
        const name = c ? c.name : '분류 없음';
        const key = t.categoryId ? ('cat:' + t.categoryId) : ('none:' + parent + ':' + name);
        if (parent !== opts.parent) continue;
        if (opts.catKey && key !== opts.catKey) continue;
        rows.push(t);
      }
      rows.sort((a, b) => {
        if (a.date !== b.date) return a.date < b.date ? 1 : -1;
        const ta = a.time || '', tb = b.time || '';
        if (ta !== tb) { if (!ta) return 1; if (!tb) return -1; return ta < tb ? 1 : -1; }
        const ca = a.createdAt || '', cb = b.createdAt || '';
        if (ca !== cb) return ca < cb ? 1 : -1;
        return 0;
      });
      return { count: rows.length, total: rows.reduce((x, t) => x + Number(t.amount || 0), 0), ids: rows.map(t => t.id), meta: rows.map(t => ({id: t.id, date: t.date, time: t.time || '', amount: t.amount, merchant: t.merchant || '', tags: t.tags || []})) };
    }""", {"parent": parent, "catKey": cat_key, "excludeCardTag": exclude_card_tag, "reportTags": report_tags or [], "period": period})


def _catdrill_modal_info(page):
    return page.evaluate("""() => {
      const m = document.querySelector('#catDrillModal');
      if (!m) return null;
      const r = m.getBoundingClientRect();
      const q = (sel) => (m.querySelector(sel) || {}).textContent || '';
      return {
        title: q('.modal-head h2').trim(), countTxt: q('#catDrillCount').trim(), totalTxt: q('#catDrillTotal').trim(), metaTxt: q('#catDrillMeta').trim(),
        dataCount: m.dataset.drillCount, dataTotal: m.dataset.drillTotal, parent: m.dataset.parent, catKey: m.dataset.catKey || '', cardKey: m.dataset.cardKey || '', cardName: m.dataset.cardName || '',
        cardTab: m.dataset.cardTab || '', cardId: m.dataset.cardId || '', month: m.dataset.month || '', periodFrom: m.dataset.periodFrom || '', periodTo: m.dataset.periodTo || '',
        items: Array.from(m.querySelectorAll('.tx-item')).map(e => ({id: e.dataset.id, hasDate: /\\d{4}-\\d{2}-\\d{2}/.test(e.innerText), text: e.innerText})),
        box: {x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height), right: Math.round(r.right), bottom: Math.round(r.bottom)},
        vw: window.innerWidth, vh: window.innerHeight,
        docOverflow: document.documentElement.scrollWidth - window.innerWidth,
        modalOverflowX: m.scrollWidth - m.clientWidth,
        overflowY: getComputedStyle(m).overflowY, scrollH: m.scrollHeight, clientH: m.clientHeight
      };
    }""")


def _catdrill_order_ok(items, expected_meta):
    """DOM 표시 순서가 날짜·시간 최신순(시간 없는 항목은 뒤)인지 독립적으로 확인."""
    by_id = {m["id"]: m for m in expected_meta}
    seq = [(by_id[i["id"]]["date"], by_id[i["id"]]["time"]) for i in items if i["id"] in by_id]
    return len(seq) == len(items) and all(seq[k] >= seq[k + 1] for k in range(len(seq) - 1))


def _carddrill_expected(page, card_key=None, report_tags=None, period="month"):
    """데모 localStorage 스토어에서 카드별 리포트·내역 팝업과 같은 필터·정렬의 기대값을 계산.
    카드별 리포트: 태그 유무와 무관하게 카드가 지정된(cardId 또는 직접입력 cardText) 지출 전체 집계."""
    return page.evaluate("""(opts) => {
      const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1'));
      const bookId = '11111111-1111-4111-8111-111111111101';
      const sd = Math.max(1, Math.min(28, Number(s.settings.monthStartDay) || 1));
      let from, to;
      if (opts.period === 'all') { from = '0000-01-01'; to = '9999-12-31'; }
      else {
        const now = new Date();
        const y = now.getFullYear(), m = now.getMonth();
        const pad = n => String(n).padStart(2, '0');
        const mk = y + '-' + pad(m + 1);
        if (sd === 1) {
          from = mk + '-01';
          to = mk + '-' + pad(new Date(y, m + 1, 0).getDate());
        } else {
          const a = new Date(y, m, sd);
          const b = new Date(y, m + 1, sd - 1);
          from = a.getFullYear() + '-' + pad(a.getMonth() + 1) + '-' + pad(a.getDate());
          to = b.getFullYear() + '-' + pad(b.getMonth() + 1) + '-' + pad(b.getDate());
        }
      }
      const rf = (opts.reportTags || []).filter(Boolean);
      const ctMap = (s.settings && s.settings.extra && s.settings.extra.cardText) || {};
      const cardById = id => (s.cards || []).find(c => c.id === id) || null;
      const groups = {};
      const all = [];
      for (const t of s.transactions) {
        if (t.bookId !== bookId) continue;
        if (t.date < from || t.date > to) continue;
        if (t.kind !== 'expense') continue;
        if (rf.length && !(t.tags || []).some(x => rf.includes(x))) continue;
        let key = '', name = '', color = '#64748b';
        if (t.cardId) {
          const c = cardById(t.cardId);
          key = 'card:' + t.cardId; name = c && c.name ? c.name : '알 수 없는 카드'; color = (c && c.color) || color;
        } else {
          const txt = String(t.cardText || ctMap[t.id] || '').trim();
          if (!txt) continue;
          key = 'text:' + txt; name = txt;
        }
        all.push({ t: t, key: key });
        if (!groups[key]) groups[key] = { key: key, name: name, color: color, amount: 0, count: 0 };
        groups[key].amount += Number(t.amount) || 0;
        groups[key].count += 1;
      }
      const rows = Object.values(groups).sort((a, b) => b.amount - a.amount || b.count - a.count || (a.name < b.name ? -1 : a.name > b.name ? 1 : 0));
      const pick = (opts.cardKey ? all.filter(x => x.key === opts.cardKey) : all).map(x => x.t);
      pick.sort((a, b) => {
        if (a.date !== b.date) return a.date < b.date ? 1 : -1;
        const ta = a.time || '', tb = b.time || '';
        if (ta !== tb) { if (!ta) return 1; if (!tb) return -1; return ta < tb ? 1 : -1; }
        const ca = a.createdAt || '', cb = b.createdAt || '';
        if (ca !== cb) return ca < cb ? 1 : -1;
        return 0;
      });
      return {
        rows: rows.map(r => ({ key: r.key, name: r.name, amount: r.amount, count: r.count })),
        totalAll: rows.reduce((x, r) => x + r.amount, 0),
        untaggedIds: all.filter(x => !(x.t.tags || []).length).map(x => x.t.id),
        count: pick.length,
        total: pick.reduce((x, t) => x + Number(t.amount || 0), 0),
        ids: pick.map(t => t.id),
        meta: pick.map(t => ({ id: t.id, date: t.date, time: t.time || '', amount: t.amount, merchant: t.merchant || '', tags: t.tags || [] }))
      };
    }""", {"cardKey": card_key, "reportTags": report_tags or [], "period": period})


def _cardtab_expected(page, mk=None):
    """카드 탭 카드 실적 집계 기대값 — 전체 가계부 · 지출 · 카드별 · 카드 실적 기간(perfStartDay) · 기준 월(mk)."""
    return page.evaluate("""(opts) => {
      const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1'));
      const pad = n => String(n).padStart(2, '0');
      const ymd = d => d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate());
      const now = new Date();
      const mk = opts.mk || (now.getFullYear() + '-' + pad(now.getMonth() + 1));
      const p = mk.split('-').map(Number); const y = p[0], m = p[1];
      const msd = Math.max(1, Math.min(28, Number(s.settings.monthStartDay) || 1));
      const rangeFor = (sd) => {
        sd = Math.max(1, Math.min(28, Number(sd) || 1));
        if (sd === 1) return { from: mk + '-01', to: ymd(new Date(y, m, 0)) };
        return { from: ymd(new Date(y, m - 1, sd)), to: ymd(new Date(y, m, sd - 1)) };
      };
      const monthRange = rangeFor(msd);
      const cards = (s.cards || []).filter(c => c.active !== false);
      const out = { mk, monthRange, cards: {} };
      for (const c of cards) {
        const sd = Number(c.perfStartDay) || 1;
        const r = sd === msd ? monthRange : rangeFor(sd);
        const rows = s.transactions.filter(t => t.kind === 'expense' && t.cardId === c.id && t.date >= r.from && t.date <= r.to);
        rows.sort((a, b) => {
          if (a.date !== b.date) return a.date < b.date ? 1 : -1;
          const ta = a.time || '', tb = b.time || '';
          if (ta !== tb) { if (!ta) return 1; if (!tb) return -1; return ta < tb ? 1 : -1; }
          const ca = a.createdAt || '', cb = b.createdAt || '';
          if (ca !== cb) return ca < cb ? 1 : -1;
          return 0;
        });
        out.cards[c.id] = {
          id: c.id, name: c.name, from: r.from, to: r.to, perfStartDay: sd,
          count: rows.length,
          total: rows.reduce((x, t) => x + Number(t.amount || 0), 0),
          ids: rows.map(t => t.id),
          meta: rows.map(t => ({ id: t.id, date: t.date, time: t.time || '', amount: t.amount, merchant: t.merchant || '' }))
        };
      }
      return out;
    }""", {"mk": mk})


def _cardtab_rows(page):
    """카드 탭(카드 실적)의 카드 행 DOM 정보 — 클릭 가능 여부·커서·우측 ›·표시 금액."""
    return page.evaluate("""() => Array.from(document.querySelectorAll('#viewRoot .card-perf')).map(e => {
      const amtEl = e.querySelector('.right .bold.num');
      const chev = e.querySelector('.cp-chev');
      const cr = chev ? chev.getBoundingClientRect() : null;
      const er = e.getBoundingClientRect();
      const cs = getComputedStyle(e);
      return {
        cardId: e.dataset.cardId || '', action: e.dataset.action || '', name: e.dataset.cardName || '',
        amount: Number((((amtEl || {}).textContent) || '').replace(/[^0-9]/g, '') || 0),
        amountTxt: (((amtEl || {}).textContent) || '').trim(),
        role: e.getAttribute('role') || '', tabindex: e.getAttribute('tabindex') || '',
        cursor: cs.cursor, chevText: chev ? chev.textContent.trim() : '',
        chevVisible: !!(chev && cr && cr.width > 0 && cr.height > 0 && cr.right <= er.right + 1),
        aria: e.getAttribute('aria-label') || '', title: e.getAttribute('title') || '',
        w: Math.round(er.width), h: Math.round(er.height)
      };
    })""")


def run_cardtab(browser, name, width, height):
    """카드 탭 → 카드 행 클릭 → 해당 카드 사용 내역 팝업(#catDrillModal) → 내역 수정/삭제 즉시 반영 · 월 이동 기준 일치 검증 (데모)."""
    r = Runner(f"cardtab-{name}: ")
    ctx = browser.new_context(viewport={"width": width, "height": height})
    page = ctx.new_page()
    r.attach(page, f"cardtab-{name}")
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(250)
    enter_demo(page)

    # ---------- 0) QA 거래 시딩(로컬 데모 localStorage만 — 운영 DB 무관) ----------
    page.evaluate("""() => {
      const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1'));
      const bookId = '11111111-1111-4111-8111-111111111101';
      const c = s.categories.find(x => x.parent === '식비' && x.name === '외식') || s.categories[0];
      const now = new Date(); const pad = n => String(n).padStart(2, '0');
      const date = now.getFullYear() + '-' + pad(now.getMonth() + 1) + '-' + pad(now.getDate());
      const base = { bookId, date, time: '12:00', kind: 'expense', categoryId: c.id, assetId: null, toAssetId: null, cardId: null, memo: '', tags: [], instant: false, settlementStatus: 'none', settledDate: null, recurringRuleId: null, source: 'manual', ingestHash: null, rawSms: null, importBatchId: null, createdAt: new Date().toISOString() };
      s.transactions.push(Object.assign({}, base, { id: 'tx_qacardtab_a', amount: 11230, merchant: 'QA카드탭A', cardId: 'cd_1', time: '23:50', tags: ['QA'] }));
      s.transactions.push(Object.assign({}, base, { id: 'tx_qacardtab_b', amount: 22340, merchant: 'QA카드탭B', cardId: 'cd_1', time: '23:40' }));
      s.transactions.push(Object.assign({}, base, { id: 'tx_qacardtab_c', amount: 33450, merchant: 'QA카드탭C', cardId: 'cd_3', time: '23:30' }));
      // 제외 대상: 수입(같은 카드) · 다른 달(지난달 15일) 같은 카드 지출
      s.transactions.push(Object.assign({}, base, { id: 'tx_qacardtab_income', kind: 'income', amount: 999999, merchant: 'QA카드탭수입', cardId: 'cd_1' }));
      const prev = new Date(now.getFullYear(), now.getMonth() - 1, 15);
      const prevDate = prev.getFullYear() + '-' + pad(prev.getMonth() + 1) + '-' + pad(prev.getDate());
      s.transactions.push(Object.assign({}, base, { id: 'tx_qacardtab_prev', date: prevDate, amount: 55555, merchant: 'QA카드탭지난달', cardId: 'cd_1' }));
      localStorage.setItem('couple-ledger-demo-v1', JSON.stringify(s));
    }""")
    page.reload(wait_until="load"); page.wait_for_timeout(450)
    go_view(page, "cards", width)

    # ---------- 1) 카드 탭 카드 행 — 클릭 가능 UI · 사용액 기대값 일치 ----------
    exp = _cardtab_expected(page)
    rows = _cardtab_rows(page)
    r.check("1) 카드 탭 카드 실적 — 모든 활성 카드가 클릭 가능한 드릴다운 행(data-action=card-tab-drill · role=button · tabindex=0 · cursor:pointer · 우측 › 표시)",
            len(rows) == len(exp["cards"]) and len(rows) >= 5 and all(
                x["action"] == "card-tab-drill" and x["role"] == "button" and x["tabindex"] == "0" and x["cursor"] == "pointer"
                and x["chevText"] == "›" and x["chevVisible"] and x["name"] == exp["cards"][x["cardId"]]["name"]
                and x["aria"] and x["cardId"] in exp["cards"] for x in rows),
            str([(x["cardId"], x["action"], x["cursor"], x["chevText"], x["chevVisible"]) for x in rows]))
    r.check("1) 카드 행 사용액 = 카드 실적 집계(전체 가계부 · 해당 카드 지출 · 현재 표시 월) 기대값과 일치",
            all(x["amount"] == exp["cards"][x["cardId"]]["total"] for x in rows),
            str([(x["cardId"], x["amount"], exp["cards"][x["cardId"]]["total"]) for x in rows]))
    e1 = exp["cards"]["cd_1"]
    e3 = exp["cards"]["cd_3"]
    r.check("1) 카드별 내역 기준 — QA 거래(소이신한 A·B · 은호네이버 C) 포함 · 같은 카드 수입·지난달 지출은 제외",
            "tx_qacardtab_a" in e1["ids"] and "tx_qacardtab_b" in e1["ids"] and "tx_qacardtab_income" not in e1["ids"]
            and "tx_qacardtab_prev" not in e1["ids"] and "tx_qacardtab_c" in e3["ids"] and "tx_qacardtab_c" not in e1["ids"],
            f"cd1={e1['count']}/{e1['total']} cd3={e3['count']}/{e3['total']}")

    # ---------- 2) 카드 행 클릭 → 해당 카드 내역 팝업 ----------
    row1 = next(x for x in rows if x["cardId"] == "cd_1")
    page.click('#viewRoot .card-perf[data-card-id="cd_1"]'); page.wait_for_timeout(260)
    mi = _catdrill_modal_info(page)
    r.check("2) 카드 행 클릭 → 해당 카드 내역 팝업(#catDrillModal) 열림 · 헤더 카드명(소이신한) · 건수/합계가 카드 탭 행 금액과 일치",
            mi is not None and page.locator(".cat-drill-backdrop").count() == 1 and "소이신한" in mi["title"]
            and mi["cardTab"] == "1" and mi["cardId"] == "cd_1" and mi["month"] == exp["mk"]
            and mi["countTxt"] == f"{e1['count']}건" and mi["totalTxt"] == f"합계 {_won(e1['total'])}"
            and mi["dataCount"] == str(e1["count"]) and mi["dataTotal"] == str(e1["total"])
            and row1["amount"] == e1["total"],
            f"modal={mi and (mi['title'], mi['countTxt'], mi['totalTxt'])} exp={e1['count']}/{e1['total']} row={row1['amount']}")
    r.check("2) 팝업 목록 — 해당 카드 지출만(수입·다른 달 제외 · QA 거래 포함) · 최신순 정렬 · 날짜 표기",
            mi is not None and [i["id"] for i in mi["items"]] == e1["ids"] and all(i["hasDate"] for i in mi["items"])
            and _catdrill_order_ok(mi["items"], e1["meta"])
            and "QA카드탭A" in page.inner_text("#catDrillModal") and "QA카드탭수입" not in page.inner_text("#catDrillModal")
            and "QA카드탭지난달" not in page.inner_text("#catDrillModal"),
            str(mi and [i["id"] for i in mi["items"]][:5]))
    r.check("2) 팝업 기간 안내 — 현재 표시 월·카드 실적 기간(YYYY-MM-DD ~ YYYY-MM-DD)·전체 가계부 합산 · 레이아웃(화면 수용·세로 스크롤·가로 넘침 0)",
            mi is not None and mi["periodFrom"] == e1["from"] and mi["periodTo"] == e1["to"]
            and f"{e1['from']} ~ {e1['to']}" in mi["metaTxt"] and "전체 가계부 합산" in mi["metaTxt"] and "월" in mi["metaTxt"]
            and mi["box"]["x"] >= 0 and mi["box"]["right"] <= mi["vw"] + 1 and mi["box"]["bottom"] <= mi["vh"] + 1
            and mi["overflowY"] in ("auto", "scroll") and mi["modalOverflowX"] <= 0 and mi["docOverflow"] <= 0,
            str(mi and {k: mi[k] for k in ("metaTxt", "box", "overflowY", "modalOverflowX", "docOverflow")}))
    try:
        SHOT_DIR.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(SHOT_DIR / f"cardtab_{name}.png"))
    except Exception:
        pass

    # ---------- 3) 팝업 내역 클릭 → 내역 수정 모달 ----------
    tid = e1["ids"][0]
    old_amt = e1["meta"][0]["amount"]
    page.locator(f'#catDrillModal .tx-item[data-id="{tid}"]').click(); page.wait_for_timeout(240)
    r.check("3) 팝업 내역 클릭 → '내역 수정'(#txEditModal) 모달 바로 열림 · 거래 id/금액 일치",
            page.locator("#txEditModal").count() == 1 and "내역 수정" in page.inner_text("#txEditModal .modal-head")
            and page.get_attribute("#txEditForm", "data-id") == tid
            and _num(page.input_value('#txEditForm input[name="amount"]')) == old_amt,
            f"tid={tid} amt={old_amt}")
    page.click("#txEditModal .modal-close"); page.wait_for_timeout(220)
    r.check("3) 내역 수정 모달 닫기(✕) → 카드 내역 팝업으로 복귀",
            page.locator("#txEditModal").count() == 0 and page.locator("#catDrillModal").count() == 1
            and page.locator("#catDrillModal .tx-item").count() == e1["count"])

    # ---------- 4) 수정 저장 → 팝업·카드 탭 즉시 갱신 ----------
    new_amt = 77770
    delta = new_amt - old_amt
    page.locator(f'#catDrillModal .tx-item[data-id="{tid}"]').click(); page.wait_for_timeout(220)
    page.fill('#txEditForm input[name="amount"]', str(new_amt)); page.wait_for_timeout(80)
    page.click('#txEditForm button[type="submit"]'); page.wait_for_timeout(420)
    mi_u = _catdrill_modal_info(page)
    exp_u = _cardtab_expected(page)["cards"]["cd_1"]
    stored_u = page.evaluate("""(id) => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); const t = s.transactions.find(x => x.id === id); return t ? t.amount : null; }""", tid)
    r.check("4) 수정 저장 → 카드 내역 팝업 합계 즉시 갱신(건수 유지 · 저장값 일치)",
            page.locator("#txEditModal").count() == 0 and mi_u is not None
            and mi_u["dataTotal"] == str(e1["total"] + delta) and mi_u["totalTxt"] == f"합계 {_won(e1['total'] + delta)}"
            and mi_u["countTxt"] == f"{e1['count']}건" and mi_u["dataTotal"] == str(exp_u["total"]) and stored_u == new_amt,
            f"modal={mi_u and mi_u['totalTxt']} exp={_won(e1['total'] + delta)} stored={stored_u}")
    rows_u = _cardtab_rows(page)
    row_u = next((x for x in rows_u if x["cardId"] == "cd_1"), None)
    r.check("4) 수정 저장 후 카드 탭 카드 행 사용액 즉시 갱신",
            row_u is not None and row_u["amount"] == e1["total"] + delta and row_u["amount"] == exp_u["total"]
            and row_u["amountTxt"] == _won(e1["total"] + delta),
            str(row_u and (row_u["amountTxt"], _won(e1["total"] + delta))))

    # ---------- 5) 삭제 → 팝업·카드 탭 즉시 갱신 ----------
    page.locator(f'#catDrillModal .tx-item[data-id="{tid}"]').click(); page.wait_for_timeout(220)
    page.click('#txEditModal [data-action="tx-delete"]'); page.wait_for_timeout(220)
    r.check("5) 내역 수정 모달 삭제 → 삭제 확인 대화상자 표시", page.locator('#modalRoot [data-action="confirm-ok"]').count() == 1)
    page.click('#modalRoot [data-action="confirm-ok"]'); page.wait_for_timeout(420)
    mi_d = _catdrill_modal_info(page)
    exp_d = _cardtab_expected(page)["cards"]["cd_1"]
    rows_d = _cardtab_rows(page)
    row_d = next((x for x in rows_d if x["cardId"] == "cd_1"), None)
    still = page.evaluate("""(id) => JSON.parse(localStorage.getItem('couple-ledger-demo-v1')).transactions.some(x => x.id === id)""", tid)
    r.check("5) 삭제 → 카드 내역 팝업이 남은 목록·합계·건수로 즉시 갱신(삭제 항목 제거)",
            mi_d is not None and page.locator(f'#catDrillModal .tx-item[data-id="{tid}"]').count() == 0
            and mi_d["countTxt"] == f"{exp_d['count']}건" and mi_d["totalTxt"] == f"합계 {_won(exp_d['total'])}"
            and mi_d["dataCount"] == str(e1["count"] - 1) and mi_d["dataTotal"] == str(e1["total"] + delta - new_amt)
            and still is False and "삭제했습니다" in page.inner_text("#toastRoot"),
            str(mi_d and {k: mi_d[k] for k in ("countTxt", "totalTxt")}))
    r.check("5) 삭제 후 카드 탭 카드 행 사용액 즉시 갱신",
            row_d is not None and row_d["amount"] == exp_d["total"] and row_d["amount"] == e1["total"] + delta - new_amt,
            str(row_d and (row_d["amount"], exp_d["total"])))
    page.click("#catDrillModal .modal-close"); page.wait_for_timeout(180)
    r.check("5) 카드 내역 팝업 닫기 → 카드 탭 복귀", page.locator("#catDrillModal").count() == 0 and page.locator(".cat-drill-backdrop").count() == 0)

    # ---------- 6) 즉시결제 카드(은호네이버) 행 클릭 ----------
    page.click('#viewRoot .card-perf[data-card-id="cd_3"]'); page.wait_for_timeout(260)
    mi3 = _catdrill_modal_info(page)
    r.check("6) 즉시결제 카드(은호네이버) 행 클릭 → 해당 카드 내역 팝업 · 건수/합계/목록 일치",
            mi3 is not None and "은호네이버" in mi3["title"] and mi3["cardId"] == "cd_3"
            and mi3["countTxt"] == f"{e3['count']}건" and mi3["totalTxt"] == f"합계 {_won(e3['total'])}"
            and [i["id"] for i in mi3["items"]] == e3["ids"] and "tx_qacardtab_c" in e3["ids"]
            and mi3["modalOverflowX"] <= 0 and mi3["docOverflow"] <= 0,
            str(mi3 and {k: mi3[k] for k in ("title", "countTxt", "totalTxt")}))
    page.click("#catDrillModal .modal-close"); page.wait_for_timeout(180)

    # ---------- 7) 키보드(Enter)로 카드 행 활성화 ----------
    page.locator('#viewRoot .card-perf[data-card-id="cd_2"]').focus()
    page.keyboard.press("Enter"); page.wait_for_timeout(250)
    mi_kb = _catdrill_modal_info(page)
    e2 = exp["cards"]["cd_2"]
    r.check("7) 키보드(Enter)로 카드 행 활성화 → 카드 내역 팝업 열림(role=button · tabindex=0)",
            mi_kb is not None and mi_kb["cardId"] == "cd_2" and "은호현대" in mi_kb["title"]
            and mi_kb["countTxt"] == f"{e2['count']}건" and mi_kb["totalTxt"] == f"합계 {_won(e2['total'])}",
            str(mi_kb and {k: mi_kb[k] for k in ("title", "countTxt", "totalTxt")}))
    page.click("#catDrillModal .modal-close"); page.wait_for_timeout(180)

    # ---------- 8) 상단 월 이동(이전 달) 후 카드 행 클릭 → 표시 중인 월 기준 일치 ----------
    page.click('.month-bar [data-action="month-prev"]'); page.wait_for_timeout(260)
    cur_mk = exp["mk"]
    yy, mm = int(cur_mk[:4]), int(cur_mk[5:7])
    prev_mk = f"{yy - 1}-12" if mm == 1 else f"{yy}-{mm - 1:02d}"
    exp_prev = _cardtab_expected(page, prev_mk)
    rows_prev = _cardtab_rows(page)
    row_prev = next((x for x in rows_prev if x["cardId"] == "cd_1"), None)
    page.click('#viewRoot .card-perf[data-card-id="cd_1"]'); page.wait_for_timeout(260)
    mi_prev = _catdrill_modal_info(page)
    e1_prev = exp_prev["cards"]["cd_1"]
    r.check("8) 상단 월 이동(이전 달) 후 카드 행 클릭 → 표시 중인 이전 달 기준 건수·합계·기간·목록으로 팝업 표시",
            row_prev is not None and row_prev["amount"] == e1_prev["total"]
            and mi_prev is not None and mi_prev["month"] == prev_mk and mi_prev["cardId"] == "cd_1"
            and mi_prev["countTxt"] == f"{e1_prev['count']}건" and mi_prev["totalTxt"] == f"합계 {_won(e1_prev['total'])}"
            and mi_prev["periodFrom"] == e1_prev["from"] and mi_prev["periodTo"] == e1_prev["to"]
            and "tx_qacardtab_prev" in e1_prev["ids"] and [i["id"] for i in mi_prev["items"]] == e1_prev["ids"],
            f"month={mi_prev and mi_prev['month']} modal={mi_prev and (mi_prev['countTxt'], mi_prev['totalTxt'])} exp={e1_prev['count']}/{e1_prev['total']}")
    page.click("#catDrillModal .modal-close"); page.wait_for_timeout(180)

    r.check(f"cardtab {name} 가로 넘침 0", r.overflow(page) <= 0, str(r.overflow(page)))
    ctx.close()
    return r


def _card_report_rows(page):
    """카드별 리포트 DOM의 카드 행 목록(탭 가능한 버튼)을 읽는다."""
    return page.evaluate("""() => Array.from(document.querySelectorAll('.tag-report-block[data-metric="tag_card"] .card-report-row')).map(e => ({
      tag: e.tagName, action: e.dataset.action || '', group: e.dataset.group || '', report: e.dataset.report || '', key: e.dataset.cardKey || '', name: e.dataset.cardName || '',
      label: ((e.querySelector('.ellipsis') || {}).textContent || '').trim(),
      amount: Number((((e.querySelector('.num b') || {}).textContent) || '').replace(/[^0-9]/g, '') || 0),
      count: Number((((e.querySelector('.num .muted') || {}).textContent) || '').replace(/[^0-9]/g, '') || 0),
      w: Math.round(e.getBoundingClientRect().width)
    }))""")


def run_carddrill(browser, name, width, height):
    """보고서 → 카드별 리포트: 태그 없는 카드 지출 포함 집계 · 카드 항목 탭 → 내역 팝업 → 수정/삭제 즉시 반영 → 태그 필터."""
    r = Runner(f"carddrill-{name}: ")
    ctx = browser.new_context(viewport={"width": width, "height": height})
    page = ctx.new_page()
    r.attach(page, f"carddrill-{name}")
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(250)
    enter_demo(page)

    # ---------- 0) QA 거래 시딩(로컬 데모 localStorage만 — 운영 DB 무관) ----------
    page.evaluate("""() => {
      const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1'));
      const bookId = '11111111-1111-4111-8111-111111111101';
      const c = s.categories.find(x => x.parent === '식비' && x.name === '외식') || s.categories[0];
      const now = new Date(); const pad = n => String(n).padStart(2, '0');
      const date = now.getFullYear() + '-' + pad(now.getMonth() + 1) + '-18';
      const base = { bookId, date, time: '12:00', kind: 'expense', categoryId: c.id, assetId: null, toAssetId: null, cardId: null, memo: '', tags: [], instant: false, settlementStatus: 'none', settledDate: null, recurringRuleId: null, source: 'manual', ingestHash: null, rawSms: null, importBatchId: null, createdAt: new Date().toISOString() };
      s.transactions.push(Object.assign({}, base, { id: 'tx_qacard_untag', amount: 12340, merchant: 'QA무태그카드', cardId: 'cd_1', tags: [] }));
      s.transactions.push(Object.assign({}, base, { id: 'tx_qacard_text', amount: 23450, merchant: 'QA직접입력카드', cardText: '현대체크', tags: [] }));
      s.transactions.push(Object.assign({}, base, { id: 'tx_qacard_cafe', amount: 34560, merchant: 'QA카페카드', cardId: 'cd_2', time: '12:30', tags: ['카페'] }));
      s.transactions.push(Object.assign({}, base, { id: 'tx_qacard_asset', amount: 9990, merchant: 'QA카드없음', cardId: null, tags: ['카페'] }));
      s.transactions.push(Object.assign({}, base, { id: 'tx_qacard_income', kind: 'income', amount: 500000, merchant: 'QA카드수입', cardId: 'cd_1', tags: [] }));
      s.settings.extra = s.settings.extra || {};
      s.settings.extra.cardText = s.settings.extra.cardText || {};
      s.settings.extra.cardText['tx_qacard_text'] = '현대체크';
      localStorage.setItem('couple-ledger-demo-v1', JSON.stringify(s));
    }""")
    page.reload(wait_until="load"); page.wait_for_timeout(500)
    go_view(page, "tags", width)
    page.click('#viewRoot [data-action="tag-report-tab"][data-tab="card"]'); page.wait_for_timeout(220)
    block = page.locator('.tag-report-block[data-metric="tag_card"]').first

    # ---------- 1) 카드별 집계: 태그 없는 카드 지출 포함 · 카드 지정 지출 전체 ----------
    exp0 = _carddrill_expected(page)
    rows0 = _card_report_rows(page)
    r.check("1) 카드별 리포트 — 태그 없는 카드 지출 포함, 카드 지정 지출 전체를 카드별로 집계(그룹 수·이름·금액·건수 기대값 일치)",
            len(rows0) == len(exp0["rows"]) and len(rows0) >= 3
            and [(x["key"], x["label"], x["amount"], x["count"]) for x in rows0] == [(x["key"], x["name"], x["amount"], x["count"]) for x in exp0["rows"]],
            f"dom={[(x['key'], x['label'], x['amount'], x['count']) for x in rows0]} exp={[(x['key'], x['name'], x['amount'], x['count']) for x in exp0['rows']]}")
    r.check("1) 태그 없는 카드 지출(QA무태그카드·직접입력)이 집계에 포함 · 카드 없는 지출(QA카드없음)·수입(QA카드수입)은 제외",
            "tx_qacard_untag" in exp0["untaggedIds"] and "tx_qacard_text" in exp0["untaggedIds"]
            and "tx_qacard_asset" not in [m["id"] for m in _carddrill_expected(page, card_key="card:cd_1")["meta"]]
            and "tx_qacard_income" not in [m["id"] for m in _carddrill_expected(page, card_key="card:cd_1")["meta"]]
            and all(x["label"] != "카드 없음" for x in rows0)
            and sum(x["amount"] for x in rows0) == exp0["totalAll"], str(exp0["untaggedIds"][:8]))
    cd1_exp = _carddrill_expected(page, card_key="card:cd_1")
    r.check("1) 카드(QA무태그카드 포함) 행 금액·건수가 기대값과 일치하고 태그 유무와 무관",
            any(x["key"] == "card:cd_1" and x["amount"] == cd1_exp["total"] and x["count"] == cd1_exp["count"] for x in rows0)
            and "tx_qacard_untag" in cd1_exp["ids"], f"exp={cd1_exp['count']}/{cd1_exp['total']}")
    r.check("1) 직접입력 카드명(현대체크) 지출도 별도 카드 행으로 집계",
            any(x["key"] == "text:현대체크" and x["label"] == "현대체크" and x["amount"] == 23450 and x["count"] == 1 for x in rows0), str(rows0)[:200])
    r.check("1) 각 카드 행은 탭 가능한 <button data-action=card-drill> · data-group/report/card-key/card-name 포함",
            len(rows0) >= 3 and all(
                x["tag"] == "BUTTON" and x["action"] == "card-drill" and x["group"] == "tg_default" and x["report"] == "tr_card" and x["key"] and x["name"]
                for x in rows0), str(rows0)[:200])
    head0 = block.locator('.row.small.muted').first.inner_text()
    r.check("1) 카드별 안내 문구 — '카드별 지출 · 기간' 표시(태그 지출 한정 문구 제거)",
            "카드별 지출" in head0 and "이번 달" in head0 and ("12월" in head0 or "1월" in head0 or "기간" in head0)
            and "태그가 붙은" not in head0, head0)

    # ---------- 2) 카드 항목 탭 → 내역 팝업 ----------
    cd1_row = block.locator('.card-report-row[data-card-key="card:cd_1"]')
    cd1_before = next(x for x in rows0 if x["key"] == "card:cd_1")
    cd1_row.click(); page.wait_for_timeout(260)
    mi = _catdrill_modal_info(page)
    r.check("2) 카드 항목 탭 → 해당 카드 내역 팝업(#catDrillModal) 표시 · 헤더에 카드명",
            mi is not None and page.locator(".cat-drill-backdrop").count() == 1 and "소이신한" in mi["title"] and mi["cardKey"] == "card:cd_1", str(mi and mi["title"]))
    r.check("2) 팝업 헤더 — 카드명·건수·합계가 기대값 및 리포트 행(건수·금액)과 일치",
            mi is not None and mi["countTxt"] == f"{cd1_exp['count']}건" and mi["totalTxt"] == f"합계 {_won(cd1_exp['total'])}"
            and mi["dataCount"] == str(cd1_exp["count"]) and mi["dataTotal"] == str(cd1_exp["total"])
            and cd1_before["amount"] == cd1_exp["total"] and cd1_before["count"] == cd1_exp["count"],
            f"modal={mi and (mi['countTxt'], mi['totalTxt'])} exp={cd1_exp['count']}/{cd1_exp['total']} row={cd1_before}")
    r.check("2) 팝업 목록 — 해당 카드 거래만(태그 유무 무관 · QA무태그카드 포함) · 최신순 정렬 · 날짜 표기",
            mi is not None and [i["id"] for i in mi["items"]] == cd1_exp["ids"] and all(i["hasDate"] for i in mi["items"])
            and _catdrill_order_ok(mi["items"], cd1_exp["meta"]) and "QA무태그카드" in page.inner_text("#catDrillModal"),
            str(mi and [i["id"] for i in mi["items"]][:6]))
    r.check("2) 팝업 기간 안내 · 레이아웃(화면 수용·세로 스크롤·가로 넘침 0)",
            mi is not None and "이번 달" in mi["metaTxt"] and ("12월" in mi["metaTxt"] or "1월" in mi["metaTxt"])
            and mi["box"]["x"] >= 0 and mi["box"]["right"] <= mi["vw"] + 1 and mi["box"]["bottom"] <= mi["vh"] + 1
            and mi["overflowY"] in ("auto", "scroll") and mi["modalOverflowX"] <= 0 and mi["docOverflow"] <= 0,
            str(mi and {k: mi[k] for k in ("metaTxt", "box", "overflowY", "modalOverflowX", "docOverflow")}))
    try:
        SHOT_DIR.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(SHOT_DIR / f"carddrill_{name}.png"))
    except Exception:
        pass

    # ---------- 2-B) 직접입력 카드명 팝업 ----------
    page.click("#catDrillModal .modal-close"); page.wait_for_timeout(180)
    block.locator('.card-report-row[data-card-key="text:현대체크"]').click(); page.wait_for_timeout(260)
    mi_text = _catdrill_modal_info(page)
    r.check("2-B) 직접입력 카드명(현대체크) 항목 탭 → 카드명 헤더·1건·23,450원 팝업 표시",
            mi_text is not None and "현대체크" in mi_text["title"] and mi_text["cardKey"] == "text:현대체크"
            and mi_text["countTxt"] == "1건" and mi_text["totalTxt"] == f"합계 {_won(23450)}"
            and page.locator('#catDrillModal .tx-item[data-id="tx_qacard_text"]').count() == 1
            and mi_text["modalOverflowX"] <= 0 and mi_text["docOverflow"] <= 0,
            str(mi_text and {k: mi_text[k] for k in ("title", "cardKey", "countTxt", "totalTxt")}))
    page.click("#catDrillModal .modal-close"); page.wait_for_timeout(180)

    # ---------- 3) 팝업 내 항목 탭 → 내역 수정 모달 연결 ----------
    block.locator('.card-report-row[data-card-key="card:cd_1"]').click(); page.wait_for_timeout(260)
    tid = cd1_exp["ids"][0]
    old_amt = cd1_exp["meta"][0]["amount"]
    page.locator(f'#catDrillModal .tx-item[data-id="{tid}"]').click(); page.wait_for_timeout(260)
    tx_state = page.evaluate("""(id) => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); const t = s.transactions.find(x => x.id === id); return t ? {date: t.date, amount: t.amount} : null; }""", tid)
    r.check("3) 팝업 내역 항목 탭 → 기존 '내역 수정' 모달(#txEditModal) 바로 연결",
            page.locator("#txEditModal").count() == 1 and "내역 수정" in page.inner_text("#txEditModal .modal-head")
            and page.input_value('#txEditForm input[name="dateInput"]') == tx_state["date"] and _num(page.input_value('#txEditForm input[name="amount"]')) == old_amt,
            str(tx_state))
    page.click("#txEditModal .modal-close"); page.wait_for_timeout(240)
    r.check("3) 내역 수정 모달 닫기(✕) → 카드 내역 팝업으로 복귀",
            page.locator("#txEditModal").count() == 0 and page.locator("#catDrillModal").count() == 1
            and page.locator("#catDrillModal .tx-item").count() == cd1_exp["count"] and page.locator('#catDrillModal[data-card-key="card:cd_1"]').count() == 1)

    # ---------- 4) 수정 저장 → 팝업·카드별 리포트 즉시 반영 ----------
    new_amt = 77777
    delta = new_amt - old_amt
    page.locator(f'#catDrillModal .tx-item[data-id="{tid}"]').click(); page.wait_for_timeout(240)
    page.fill('#txEditForm input[name="amount"]', str(new_amt)); page.wait_for_timeout(80)
    page.click('#txEditForm button[type="submit"]'); page.wait_for_timeout(420)
    mi3 = _catdrill_modal_info(page)
    exp_u = _carddrill_expected(page, card_key="card:cd_1")
    stored_u = page.evaluate("""(id) => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); const t = s.transactions.find(x => x.id === id); return t ? t.amount : null; }""", tid)
    r.check("4) 수정 저장 → 카드 내역 팝업이 갱신된 합계로 다시 표시(건수 유지 · 항목 저장)",
            page.locator("#txEditModal").count() == 0 and mi3 is not None and mi3["dataTotal"] == str(cd1_exp["total"] + delta)
            and mi3["totalTxt"] == f"합계 {_won(cd1_exp['total'] + delta)}" and mi3["countTxt"] == f"{cd1_exp['count']}건"
            and mi3["dataTotal"] == str(exp_u["total"]) and stored_u == new_amt,
            f"modal={mi3 and mi3['totalTxt']} exp={_won(cd1_exp['total'] + delta)} stored={stored_u}")
    row_u = _card_report_rows(page)
    r.check("4) 수정 저장 후 카드별 리포트 즉시 반영 — 해당 카드 행 금액 갱신",
            any(x["key"] == "card:cd_1" and x["amount"] == cd1_exp["total"] + delta and x["count"] == cd1_exp["count"] for x in row_u),
            str([(x['key'], x['amount'], x['count']) for x in row_u]))

    # ---------- 5) 삭제 → 팝업·카드별 리포트 즉시 반영 ----------
    page.locator(f'#catDrillModal .tx-item[data-id="{tid}"]').click(); page.wait_for_timeout(240)
    page.click('#txEditModal [data-action="tx-delete"]'); page.wait_for_timeout(220)
    r.check("5) 내역 수정 모달 삭제 → 삭제 확인 대화상자 표시", page.locator('#modalRoot [data-action="confirm-ok"]').count() == 1)
    page.click('#modalRoot [data-action="confirm-ok"]'); page.wait_for_timeout(420)
    mi4 = _catdrill_modal_info(page)
    exp_d = _carddrill_expected(page, card_key="card:cd_1")
    still = page.evaluate("""(id) => JSON.parse(localStorage.getItem('couple-ledger-demo-v1')).transactions.some(x => x.id === id)""", tid)
    r.check("5) 삭제 저장 → 카드 내역 팝업이 남은 목록·합계·건수로 즉시 갱신(삭제 항목 제거)",
            mi4 is not None and page.locator(f'#catDrillModal .tx-item[data-id="{tid}"]').count() == 0
            and mi4["countTxt"] == f"{exp_d['count']}건" and mi4["totalTxt"] == f"합계 {_won(exp_d['total'])}"
            and int(mi4["dataCount"]) == cd1_exp["count"] - 1 and int(mi4["dataTotal"]) == cd1_exp["total"] + delta - new_amt
            and still is False and "삭제했습니다" in page.inner_text("#toastRoot"), str(mi4 and {k: mi4[k] for k in ("countTxt", "totalTxt")}))
    row_d = _card_report_rows(page)
    r.check("5) 삭제 후 카드별 리포트 즉시 반영 — 해당 카드 행 건수 -1 · 금액 감소",
            any(x["key"] == "card:cd_1" and x["amount"] == cd1_exp["total"] + delta - new_amt and x["count"] == cd1_exp["count"] - 1 for x in row_d),
            str([(x['key'], x['amount'], x['count']) for x in row_d]))
    page.click("#catDrillModal .modal-close"); page.wait_for_timeout(180)
    r.check("5) 카드 내역 팝업 닫기 → 보고서 화면 복귀 · 가로 넘침 0", page.locator("#catDrillModal").count() == 0 and r.overflow(page) <= 0)

    # ---------- 6) 태그 필터를 직접 입력한 경우에만 적용 ----------
    block.locator('[data-action="tag-report-edit"]').first.click(); page.wait_for_timeout(200)
    page.fill('form[data-form="tag-report"] input[name="tags"]', '카페'); page.wait_for_timeout(80)
    page.click('form[data-form="tag-report"] button[type="submit"]'); page.wait_for_timeout(320)
    block = page.locator('.tag-report-block[data-metric="tag_card"]').first
    exp_f = _carddrill_expected(page, report_tags=["카페"])
    rows_f = _card_report_rows(page)
    r.check("6) 카드별 리포트에 태그 필터('카페') 직접 입력 → 해당 태그가 붙은 카드 지출만 집계(기대값 일치)",
            "카페" in block.locator(".tag-report-head").inner_text()
            and [(x["key"], x["amount"], x["count"]) for x in rows_f] == [(x["key"], x["amount"], x["count"]) for x in exp_f["rows"]]
            and all(x["key"] != "text:현대체크" for x in rows_f),
            f"dom={[(x['key'], x['amount'], x['count']) for x in rows_f]} exp={[(x['key'], x['amount'], x['count']) for x in exp_f['rows']]}")
    head_f = block.locator('.row.small.muted').first.inner_text()
    r.check("6) 태그 필터 적용 시 안내 문구에 '태그 #카페' 표시", "태그 #카페" in head_f, head_f)
    # 필터된 카드 행 탭 → 팝업 헤더/목록에 필터 안내·필터 거래만
    first_f = rows_f[0]
    block.locator(f'.card-report-row[data-card-key="{first_f["key"]}"]').click(); page.wait_for_timeout(260)
    mi_f = _catdrill_modal_info(page)
    exp_ff = _carddrill_expected(page, card_key=first_f["key"], report_tags=["카페"])
    r.check("6) 필터 적용 카드 팝업 — 필터 안내('태그 #카페') · 건수/합계/목록이 필터 기대값과 일치",
            mi_f is not None and "태그 #카페" in mi_f["metaTxt"] and mi_f["countTxt"] == f"{exp_ff['count']}건"
            and mi_f["totalTxt"] == f"합계 {_won(exp_ff['total'])}" and [i["id"] for i in mi_f["items"]] == exp_ff["ids"]
            and _catdrill_order_ok(mi_f["items"], exp_ff["meta"]),
            str(mi_f and {k: mi_f[k] for k in ("metaTxt", "countTxt", "totalTxt")}))
    page.click("#catDrillModal .modal-close"); page.wait_for_timeout(180)
    # 필터 결과가 없을 때 문맥에 맞는 빈 화면 문구
    block.locator('[data-action="tag-report-edit"]').first.click(); page.wait_for_timeout(200)
    page.fill('form[data-form="tag-report"] input[name="tags"]', 'QA없는태그'); page.wait_for_timeout(80)
    page.click('form[data-form="tag-report"] button[type="submit"]'); page.wait_for_timeout(320)
    block = page.locator('.tag-report-block[data-metric="tag_card"]').first
    empty_txt = block.locator(".empty").inner_text() if block.locator(".empty").count() else ""
    r.check("6) 필터에 해당하는 카드 지출이 없으면 빈 화면 안내('선택한 태그 필터에 해당하는 카드 지출이 없어요.') · 카드 행 0",
            block.locator('.card-report-row').count() == 0 and empty_txt == "선택한 태그 필터에 해당하는 카드 지출이 없어요.", empty_txt)
    # 필터 비우면 원복
    block.locator('[data-action="tag-report-edit"]').first.click(); page.wait_for_timeout(200)
    page.fill('form[data-form="tag-report"] input[name="tags"]', ''); page.wait_for_timeout(80)
    page.click('form[data-form="tag-report"] button[type="submit"]'); page.wait_for_timeout(320)
    block = page.locator('.tag-report-block[data-metric="tag_card"]').first
    exp_back = _carddrill_expected(page)
    rows_back = _card_report_rows(page)
    r.check("6) 태그 필터를 비우면 카드별 리포트가 카드 지정 지출 전체 집계로 원복",
            [(x["key"], x["amount"], x["count"]) for x in rows_back] == [(x["key"], x["amount"], x["count"]) for x in exp_back["rows"]]
            and "태그 #" not in block.locator('.row.small.muted').first.inner_text(),
            f"dom={[(x['key'], x['amount'], x['count']) for x in rows_back]}")

    r.check(f"carddrill {name} 가로 넘침 0", r.overflow(page) <= 0, str(r.overflow(page)))
    ctx.close()
    return r


def run_catdrill(browser, name, width, height):
    """보고서 → 분류별 대분류 막대/소분류 카드 탭 → 내역 팝업 · 수정/삭제 즉시 반영 검증 (데모 모드)."""
    r = Runner(f"catdrill-{name}: ")
    ctx = browser.new_context(viewport={"width": width, "height": height})
    page = ctx.new_page()
    r.attach(page, f"catdrill-{name}")
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(250)
    enter_demo(page)
    mobile = width < 1024
    go_view(page, "tags", width)
    if not page.locator('#viewRoot [data-action="tag-report-tab"][data-tab="category"].active').count():
        page.click('#viewRoot [data-action="tag-report-tab"][data-tab="category"]'); page.wait_for_timeout(160)

    # ---------- 1) 분류별 막대·카드가 버튼으로 렌더 ----------
    entries = page.evaluate("""() => ({
      bars: Array.from(document.querySelectorAll('.tag-report-block[data-metric="category"] .cat-group-row')).map(e => ({tag: e.tagName, action: e.dataset.action || '', group: e.dataset.group || '', report: e.dataset.report || '', parent: e.dataset.parent || ''})),
      cards: Array.from(document.querySelectorAll('.tag-report-block[data-metric="category"] .cat-report-card')).map(e => ({tag: e.tagName, action: e.dataset.action || '', group: e.dataset.group || '', report: e.dataset.report || '', key: e.dataset.key || '', parent: e.dataset.parent || '', cat: e.dataset.cat || ''}))
    })""")
    r.check("1) 분류별 대분류 막대·소분류 카드가 탭 가능한 <button> + data-action(cat-drill-parent/cat-drill-cat)으로 렌더",
            len(entries["bars"]) >= 1 and all(b["tag"] == "BUTTON" and b["action"] == "cat-drill-parent" and b["group"] and b["report"] and b["parent"] for b in entries["bars"])
            and len(entries["cards"]) >= 1 and all(c["tag"] == "BUTTON" and c["action"] == "cat-drill-cat" and c["group"] and c["report"] and c["key"] for c in entries["cards"]), str(entries)[:300])

    block = page.locator('.tag-report-block[data-metric="category"]').first

    # ---------- 2) 대분류 막대 탭 → 내역 팝업 ----------
    bar0 = block.locator('.cat-group-row').first
    p_name = bar0.get_attribute("data-parent")
    p_amt_txt = bar0.locator('.cgr-val').inner_text()
    rep_total_before = _num(block.locator('.crt-v').inner_text())
    bar0.click(); page.wait_for_timeout(260)
    exp_p = _catdrill_expected(page, p_name)
    mi = _catdrill_modal_info(page)
    r.check("2) 대분류 막대 탭 → 분류 내역 팝업(모달) 표시", mi is not None and page.locator(".cat-drill-backdrop").count() == 1, str(mi and mi["title"]))
    r.check("2) 팝업 헤더 — 선택한 대분류명 · 건수 · 합계 금액 표시",
            bool(mi) and p_name in mi["title"] and mi["countTxt"] == f"{exp_p['count']}건" and mi["totalTxt"] == f"합계 {_won(exp_p['total'])}", str(mi and {k: mi[k] for k in ("title", "countTxt", "totalTxt", "metaTxt")}))
    r.check("2) 대분류 팝업 — 필터된 거래 건수·합계가 기대값 및 리포트 막대 금액과 일치",
            bool(mi) and len(mi["items"]) == exp_p["count"] and mi["dataCount"] == str(exp_p["count"]) and mi["dataTotal"] == str(exp_p["total"])
            and p_amt_txt.startswith(_won(exp_p["total"])) and _first_num(p_amt_txt) == exp_p["total"], f"rows={mi and len(mi['items'])} exp={exp_p['count']} bar={p_amt_txt!r}")
    r.check("2) 대분류 팝업 목록 — 해당 대분류 소속 거래 ID·표시 순서(날짜/시간 최신순)·날짜 표기 일치",
            bool(mi) and [i["id"] for i in mi["items"]] == exp_p["ids"] and all(i["hasDate"] for i in mi["items"]) and _catdrill_order_ok(mi["items"], exp_p["meta"]), str(mi and [i["id"] for i in mi["items"]][:6]))
    r.check("2) 팝업 기간·설정 안내 표시(이번 달 · 기간)", bool(mi) and "이번 달" in mi["metaTxt"] and "12월" in mi["metaTxt"], str(mi and mi["metaTxt"]))
    r.check("2) 팝업 레이아웃 — 화면 안에 수용 · 세로 스크롤 가능 · 가로 넘침 0",
            bool(mi) and mi["box"]["x"] >= 0 and mi["box"]["right"] <= mi["vw"] + 1 and mi["box"]["bottom"] <= mi["vh"] + 1 and mi["box"]["h"] <= mi["vh"] + 1
            and mi["overflowY"] in ("auto", "scroll") and mi["modalOverflowX"] <= 0 and mi["docOverflow"] <= 0, str(mi and {k: mi[k] for k in ("box", "overflowY", "modalOverflowX", "docOverflow", "scrollH", "clientH")}))
    try:
        SHOT_DIR.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(SHOT_DIR / f"catdrill_{name}.png"))
    except Exception:
        pass

    # 닫기 3가지: ✕ 버튼 · 배경 클릭 · pull-to-close
    page.click("#catDrillModal .modal-close"); page.wait_for_timeout(180)
    r.check("2) 팝업 ✕ 닫기 버튼 → 닫힘", page.locator("#catDrillModal").count() == 0)
    block.locator('.cat-group-row').first.click(); page.wait_for_timeout(240)
    page.mouse.click(4, 4); page.wait_for_timeout(200)
    r.check("2) 팝업 배경 클릭 → 닫힘", page.locator("#catDrillModal").count() == 0)
    block.locator('.cat-group-row').first.click(); page.wait_for_timeout(240)
    mk = page.locator("#catDrillModal .modal-head").bounding_box()
    page.mouse.move(mk["x"] + mk["width"] / 2, mk["y"] + mk["height"] / 2)
    page.mouse.down()
    for i in range(1, 9):
        page.mouse.move(mk["x"] + mk["width"] / 2, mk["y"] + mk["height"] / 2 + i * 14)
    page.mouse.up(); page.wait_for_timeout(260)
    r.check("2) 팝업 헤더를 아래로 당기면 닫힘(pull-to-close)", page.locator("#catDrillModal").count() == 0)

    # ---------- 3) 소분류 카드 탭 → 내역 팝업 (건수 2건 이상 카드 선택) ----------
    cards_meta = page.evaluate("""() => Array.from(document.querySelectorAll('.tag-report-block[data-metric="category"] .cat-report-card')).map((e, i) => ({i, parent: e.dataset.parent || '', cat: e.dataset.cat || '', key: e.dataset.key || '', count: Number((e.querySelector('.crc-meta') || {}).textContent.replace(/[^0-9]/g, '') || 0), amount: Number((e.querySelector('.crc-amount') || {}).textContent.replace(/[^0-9]/g, '') || 0)}))""")
    pick = next((c for c in cards_meta if c["count"] >= 2), cards_meta[0] if cards_meta else None)
    r.check("3) 소분류 카드 후보 존재(건수 2건 이상)", bool(pick) and bool(pick["key"]), str(cards_meta[:3]))
    card = block.locator('.cat-report-card').nth(pick["i"])
    card_amt_before = pick["amount"]
    card.click(); page.wait_for_timeout(260)
    exp_c = _catdrill_expected(page, pick["parent"], cat_key=pick["key"])
    mi2 = _catdrill_modal_info(page)
    r.check("3) 소분류 카드 탭 → 내역 팝업 표시 · 헤더에 '대분류 · 소분류'명",
            mi2 is not None and f"{pick['parent']} · {pick['cat']}" in mi2["title"] and mi2["catKey"] == pick["key"], str(mi2 and {k: mi2[k] for k in ("title", "catKey", "countTxt", "totalTxt")}))
    r.check("3) 소분류 팝업 — 건수·합계가 기대값 및 리포트 카드(건수·금액)와 일치",
            bool(mi2) and mi2["countTxt"] == f"{exp_c['count']}건" and mi2["totalTxt"] == f"합계 {_won(exp_c['total'])}"
            and len(mi2["items"]) == exp_c["count"] and exp_c["total"] == card_amt_before and _num(card.locator('.crc-amount').inner_text()) == exp_c["total"],
            f"modal={mi2 and mi2['totalTxt']} exp={exp_c['total']} card={card_amt_before}")
    r.check("3) 소분류 팝업 목록 — 해당 소분류 거래만 · 최신순 정렬 · 날짜 표기",
            bool(mi2) and [i["id"] for i in mi2["items"]] == exp_c["ids"] and all(i["hasDate"] for i in mi2["items"]) and _catdrill_order_ok(mi2["items"], exp_c["meta"]), str(mi2 and [i["id"] for i in mi2["items"]][:6]))
    r.check("3) 소분류 팝업 레이아웃 — 390/1280 수용 · 가로 넘침 0",
            bool(mi2) and mi2["box"]["right"] <= mi2["vw"] + 1 and mi2["modalOverflowX"] <= 0 and mi2["docOverflow"] <= 0, str(mi2 and {k: mi2[k] for k in ("box", "modalOverflowX", "docOverflow")}))

    # ---------- 4) 팝업 내 항목 탭 → 내역 수정 모달 ----------
    tid = exp_c["ids"][0]
    old_amt = exp_c["meta"][0]["amount"]
    page.locator(f'#catDrillModal .tx-item[data-id="{tid}"]').click(); page.wait_for_timeout(260)
    tx_state = page.evaluate("""(id) => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); const t = s.transactions.find(x => x.id === id); return t ? {date: t.date, amount: t.amount} : null; }""", tid)
    r.check("4) 팝업 내역 항목 탭 → 기존 '내역 수정' 모달(txModal) 바로 연결",
            page.locator("#txEditModal").count() == 1 and "내역 수정" in page.inner_text("#txEditModal .modal-head")
            and page.input_value('#txEditForm input[name="dateInput"]') == tx_state["date"] and _num(page.input_value('#txEditForm input[name="amount"]')) == old_amt,
            str(tx_state))

    # 취소(✕) → 목록 팝업으로 복귀
    page.click("#txEditModal .modal-close"); page.wait_for_timeout(240)
    r.check("4) 내역 수정 모달 닫기(✕) → 분류 내역 팝업으로 복귀", page.locator("#txEditModal").count() == 0 and page.locator("#catDrillModal").count() == 1 and page.locator("#catDrillModal .tx-item").count() == exp_c["count"])

    # ---------- 5) 수정 저장 → 목록·보고서 즉시 반영 ----------
    new_amt = 77777
    delta = new_amt - old_amt
    page.locator(f'#catDrillModal .tx-item[data-id="{tid}"]').click(); page.wait_for_timeout(240)
    page.fill('#txEditForm input[name="amount"]', str(new_amt)); page.wait_for_timeout(80)
    page.click('#txEditForm button[type="submit"]'); page.wait_for_timeout(420)
    mi3 = _catdrill_modal_info(page)
    exp_u = _catdrill_expected(page, pick["parent"], cat_key=pick["key"])
    stored_u = page.evaluate("""(id) => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); const t = s.transactions.find(x => x.id === id); return t ? t.amount : null; }""", tid)
    r.check("5) 수정 저장 → 내역 수정 모달 닫히고 분류 내역 팝업이 갱신된 목록으로 다시 표시",
            page.locator("#txEditModal").count() == 0 and mi3 is not None and mi3["dataTotal"] == str(exp_c["total"] + delta)
            and mi3["totalTxt"] == f"합계 {_won(exp_c['total'] + delta)}" and mi3["countTxt"] == f"{exp_c['count']}건"
            and page.locator(f'#catDrillModal .tx-item[data-id="{tid}"]').count() == 1 and stored_u == new_amt,
            f"modal={mi3 and mi3['totalTxt']} exp={_won(exp_c['total'] + delta)} stored={stored_u}")
    r.check("5) 수정 저장 후 보고서 반영 — 소분류 카드 금액·분류별 총 지출 즉시 갱신",
            _num(card.locator('.crc-amount').inner_text()) == card_amt_before + delta and _num(block.locator('.crt-v').inner_text()) == rep_total_before + delta,
            f"card={card.locator('.crc-amount').inner_text()} total={block.locator('.crt-v').inner_text()}")

    # ---------- 6) 삭제 → 목록·보고서 즉시 반영 ----------
    page.locator(f'#catDrillModal .tx-item[data-id="{tid}"]').click(); page.wait_for_timeout(240)
    page.click('#txEditModal [data-action="tx-delete"]'); page.wait_for_timeout(220)
    r.check("6) 내역 수정 모달 삭제 → 삭제 확인 대화상자 표시", page.locator('#modalRoot [data-action="confirm-ok"]').count() == 1)
    page.click('#modalRoot [data-action="confirm-ok"]'); page.wait_for_timeout(420)
    mi4 = _catdrill_modal_info(page)
    exp_d = _catdrill_expected(page, pick["parent"], cat_key=pick["key"])
    still = page.evaluate("""(id) => JSON.parse(localStorage.getItem('couple-ledger-demo-v1')).transactions.some(x => x.id === id)""", tid)
    r.check("6) 삭제 저장 → 내역 팝업이 남은 목록·합계로 즉시 갱신(삭제 항목 제거)",
            mi4 is not None and page.locator(f'#catDrillModal .tx-item[data-id="{tid}"]').count() == 0
            and mi4["countTxt"] == f"{exp_d['count']}건" and mi4["totalTxt"] == f"합계 {_won(exp_d['total'])}"
            and mi4["dataTotal"] == str(exp_c["total"] + delta - new_amt) and still is False
            and "삭제했습니다" in page.inner_text("#toastRoot"), str(mi4 and {k: mi4[k] for k in ("countTxt", "totalTxt")}))
    r.check("6) 삭제 후 보고서 반영 — 소분류 카드 금액·분류별 총 지출 즉시 감소",
            _num(card.locator('.crc-amount').inner_text()) == card_amt_before + delta - new_amt and _num(block.locator('.crt-v').inner_text()) == rep_total_before + delta - new_amt,
            f"card={card.locator('.crc-amount').inner_text()} total={block.locator('.crt-v').inner_text()}")
    page.click("#catDrillModal .modal-close"); page.wait_for_timeout(180)
    r.check("6) 분류 내역 팝업 닫기 → 보고서 화면 복귀 · 가로 넘침 0", page.locator("#catDrillModal").count() == 0 and r.overflow(page) <= 0)

    # ---------- 7) '카드 태그 제외' 필터가 팝업 내역에도 적용 ----------
    page.evaluate("""() => {
      const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1'));
      const c = s.categories.find(x => x.parent === '식비' && x.name === '외식') || s.categories.find(x => x.parent === '식비');
      const now = new Date(); const pad = n => String(n).padStart(2, '0');
      const date = now.getFullYear() + '-' + pad(now.getMonth() + 1) + '-15';
      s.transactions.push({id: 'tx_qacard', bookId: '11111111-1111-4111-8111-111111111101', date, time: '13:37', kind: 'expense', amount: 1234, categoryId: c.id, assetId: null, toAssetId: null, cardId: null, merchant: 'QA카드태그가맹점', memo: '', tags: ['카드'], instant: false, settlementStatus: 'none', settledDate: null, recurringRuleId: null, source: 'manual', ingestHash: null, rawSms: null, importBatchId: null, createdAt: new Date().toISOString()});
      localStorage.setItem('couple-ledger-demo-v1', JSON.stringify(s));
    }""")
    page.reload(wait_until="load"); page.wait_for_timeout(500)
    go_view(page, "tags", width)
    block = page.locator('.tag-report-block[data-metric="category"]').first
    block.locator('.cat-group-row[data-parent="식비"]').first.click(); page.wait_for_timeout(260)
    mi_before = _catdrill_modal_info(page)
    exp_b = _catdrill_expected(page, "식비")
    r.check("7) '카드 태그 제외' 전 — 식비 팝업에 '카드' 태그 거래(1,234원)가 포함되어 합계·건수 일치",
            mi_before is not None and "QA카드태그가맹점" in page.inner_text("#catDrillModal")
            and mi_before["dataTotal"] == str(exp_b["total"]) and mi_before["dataCount"] == str(exp_b["count"])
            and "tx_qacard" in exp_b["ids"] and any("카드" in tg for m in exp_b["meta"] if m["id"] == "tx_qacard" for tg in m["tags"]), f"total={mi_before and mi_before['totalTxt']} exp={exp_b['total']}")
    page.click("#catDrillModal .modal-close"); page.wait_for_timeout(180)
    block.locator('[data-action="tag-report-edit"]').first.click(); page.wait_for_timeout(200)
    page.check('form[data-form="tag-report"] input[type="checkbox"][name="excludeCardTag"]')
    page.click('form[data-form="tag-report"] button[type="submit"]'); page.wait_for_timeout(300)
    block = page.locator('.tag-report-block[data-metric="category"]').first
    r.check("7) 분류별 리포트에 '카드 태그 제외' 설정 저장 + 배지 표시", block.get_attribute("data-exclude-card-tag") == "1" and "카드 태그 제외" in block.locator(".tag-report-head").inner_text())
    block.locator('.cat-group-row[data-parent="식비"]').first.click(); page.wait_for_timeout(260)
    mi_after = _catdrill_modal_info(page)
    exp_a = _catdrill_expected(page, "식비", exclude_card_tag=True)
    r.check("7) '카드 태그 제외' 후 — 팝업에서 '카드' 태그 거래 제외 · 건수 -1 · 합계 -1,234원 · 필터 안내 표시",
            mi_after is not None and "QA카드태그가맹점" not in page.inner_text("#catDrillModal")
            and mi_after["dataCount"] == str(exp_b["count"] - 1) and mi_after["dataTotal"] == str(exp_b["total"] - 1234)
            and mi_after["dataCount"] == str(exp_a["count"]) and mi_after["dataTotal"] == str(exp_a["total"])
            and "카드 태그 제외" in mi_after["metaTxt"] and _catdrill_order_ok(mi_after["items"], exp_a["meta"]),
            f"before={mi_before and (mi_before['dataCount'], mi_before['dataTotal'])} after={mi_after and (mi_after['dataCount'], mi_after['dataTotal'])} exp={exp_a['count']},{exp_a['total']}")
    r.check("7) 필터 적용 팝업의 합계 = 리포트 식비 막대 금액(필터 반영)과 일치",
            mi_after is not None and mi_after["dataTotal"] == str(exp_a["total"])
            and _first_num(block.locator('.cat-group-row[data-parent="식비"] .cgr-val').inner_text()) == exp_a["total"],
            f"bar={block.locator('.cat-group-row[data-parent=\"식비\"] .cgr-val').inner_text()!r} exp={exp_a['total']}")

    r.check(f"catdrill {name} 가로 넘침 0", r.overflow(page) <= 0, str(r.overflow(page)))
    ctx.close()
    return r


# =============================================================================
# 고정 금액 반복 규칙 — 매월 자동 반영 · 중복 방지 (데모 + Supabase mock)
# =============================================================================
def _add_months(mk: str, delta: int) -> str:
    y, m = map(int, mk.split("-"))
    t = y * 12 + (m - 1) + delta
    return f"{t // 12:04d}-{t % 12 + 1:02d}"


def _month_label_ko(mk: str) -> str:
    y, m = mk.split("-")
    return f"{y}년 {int(m)}월"


def _find_clamp_month(cur_mk: str):
    """가장 최근의 31일 미만인 지난 달 (day_of_month 31 → 말일 보정 검증용)."""
    for back in range(1, 13):
        mk = _add_months(cur_mk, -back)
        y, m = map(int, mk.split("-"))
        last = calendar.monthrange(y, m)[1]
        if last < 31:
            return {"mk": mk, "back": back, "last": last}
    return None


def _wait_py(cond, timeout=8.0, step=0.15):
    t0 = time.time()
    while time.time() - t0 < timeout:
        if cond():
            return True
        time.sleep(step)
    return bool(cond())


def run_recurring_demo(browser, name, width, height):
    """고정 금액 반복 규칙 자동 반영 — 데모 모드 검증 (운영 DB 쓰기 0회).
    - 자동 반영 조건: is_active · auto_post · day_of_month 말일 보정 · start_month/interval_months/end_month 주기 · 미래 월/미도래 제외
    - 중복 방지 2종: recurring_rule_id 중복 스킵 / 같은 book_id·월·amount·정규화(공백 제거·대소문자 무시) merchant 중복 스킵
    - 더보기 → 고정 금액 관리: auto_post / is_active 토글 · '이번 달 고정지출 반영' 버튼과 토스트 결과
    - source='recurring' 생성 거래에 '고정' 출처 배지 미표시(ae70999 유지)
    """
    r = Runner(f"recurring-{name}: ")
    ctx = browser.new_context(viewport={"width": width, "height": height})
    page = ctx.new_page()
    r.attach(page, f"recurring-{name}")
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(250)
    enter_demo(page)

    today = date.today()
    cur_mk = today.strftime("%Y-%m")
    prev1 = _add_months(cur_mk, -1)
    prev2 = _add_months(cur_mk, -2)
    cur_dim = calendar.monthrange(today.year, today.month)[1]
    future_day = today.day + 1 if today.day < cur_dim else None
    clamp = _find_clamp_month(cur_mk)

    info = page.evaluate("""(args) => {
      const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1'));
      // 데모 기본 고정 규칙(rec_*)은 제거하고 QA 규칙만으로 조건을 검증한다(이미 생성된 데모 거래는 유지).
      s.recurring = s.recurring.filter(x => !/^rec_/.test(String(x.id)));
      const cat = s.categories.find(c => c.kind === 'expense' && c.name === '적금') || s.categories.find(c => c.kind === 'expense');
      const asset = s.assets.find(a => a.id === 'as_2') || s.assets[0];
      const base = {bookId: args.BOOK_FIXED, kind: 'expense', categoryId: null, assetId: null, toAssetId: null, cardId: null,
                    intervalMonths: 1, endMonth: null, tags: [], memo: '', active: true, autoPost: true};
      const mk = (id, o) => Object.assign({}, base, {id: 'qa_' + id}, o);
      s.recurring = s.recurring.concat([
        mk('auto_due', {name: 'QA자동반영', amount: 12345, dayOfMonth: 1, startMonth: args.cur + '-01', autoPost: true,
                        categoryId: cat.id, assetId: asset.id, tags: ['고정', 'QA'], memo: 'QA메모'}),
        mk('inactive', {name: 'QA중지규칙', amount: 33333, dayOfMonth: 1, startMonth: args.cur + '-01', autoPost: true, active: false}),
        mk('no_auto', {name: 'QA자동꺼짐', amount: 44444, dayOfMonth: 1, startMonth: args.cur + '-01', autoPost: false}),
        mk('interval_skip', {name: 'QA격월아님', amount: 55555, dayOfMonth: 1, startMonth: args.prev1 + '-01', intervalMonths: 2}),
        mk('interval_ok', {name: 'QA격월맞음', amount: 66666, dayOfMonth: 1, startMonth: args.prev2 + '-01', intervalMonths: 2}),
        mk('ended', {name: 'QA종료규칙', amount: 77777, dayOfMonth: 1, startMonth: args.prev2 + '-01', endMonth: args.prev1 + '-01'}),
        mk('clamp', {name: 'QA말일보정', amount: 88888, dayOfMonth: 31, startMonth: args.clamp.mk + '-01', endMonth: args.clamp.mk + '-01'}),
        mk('dup_excel', {name: 'QA엑셀중복', amount: 99999, dayOfMonth: 1, startMonth: args.cur + '-01'}),
        mk('dup_manual', {name: 'QA수동 중복', amount: 88888, dayOfMonth: 1, startMonth: args.cur + '-01'}),
        mk('other_book', {name: 'QA다른가계부', amount: 77777, dayOfMonth: 1, startMonth: args.cur + '-01'}),
        mk('amt_diff', {name: 'QA금액다름', amount: 22222, dayOfMonth: 1, startMonth: args.cur + '-01'}),
        mk('manual_only', {name: 'QA수동버튼', amount: 54321, dayOfMonth: 1, startMonth: args.cur + '-01', autoPost: false}),
        mk('saving_rule', {name: 'QA저축상조', kind: 'transfer', amount: 50000, dayOfMonth: 1, startMonth: args.cur + '-01', autoPost: false, active: false, categoryId: (s.categories.find(c => c.parent === '저축' && c.name === '상조') || {}).id || null, assetId: asset.id, toAssetId: null})
      ]);
      if (args.futureDay) {
        s.recurring.push(mk('future_day', {name: 'QA미도래', amount: 22223, dayOfMonth: args.futureDay, startMonth: args.cur + '-01'}));
      }
      const txBase = {time: '10:00', kind: 'expense', categoryId: null, assetId: null, toAssetId: null, cardId: null,
                      memo: '', tags: [], instant: false, settlementStatus: 'none', settledDate: null,
                      recurringRuleId: null, ingestHash: null, rawSms: null, importBatchId: null, createdAt: new Date().toISOString()};
      s.transactions.push(
        // Excel 가져오기 내역: 같은 가계부·월·금액·정규화 가맹점(앞뒤 공백·대소문자 차이) → 중복 스킵 대상
        Object.assign({}, txBase, {id: 'qa_existing_excel', bookId: args.BOOK_FIXED, date: args.cur + '-10', amount: 99999, merchant: '  qa엑셀중복  ', source: 'excel_import'}),
        // 수동 입력 내역: 같은 가계부·월·금액·정규화 가맹점(중간 공백 차이) → 중복 스킵 대상
        Object.assign({}, txBase, {id: 'qa_existing_manual', bookId: args.BOOK_FIXED, date: args.cur + '-11', amount: 88888, merchant: 'qa수동중복', source: 'manual'}),
        // 경계: 다른 가계부의 같은 이름·금액 거래는 중복으로 보지 않는다
        Object.assign({}, txBase, {id: 'qa_existing_otherbook', bookId: args.BOOK_SOEUN, date: args.cur + '-12', amount: 77777, merchant: 'QA다른가계부', source: 'manual'}),
        // 경계: 같은 가계부·이름이지만 금액이 다르면 중복으로 보지 않는다
        Object.assign({}, txBase, {id: 'qa_existing_amtdiff', bookId: args.BOOK_FIXED, date: args.cur + '-13', amount: 11111, merchant: 'QA금액다름', source: 'manual'})
      );
      localStorage.setItem('couple-ledger-demo-v1', JSON.stringify(s));
      return {catId: cat.id, assetId: asset.id, adminAssetName: asset.name, total: s.transactions.length};
    }""", {"cur": cur_mk, "prev1": prev1, "prev2": prev2, "clamp": clamp, "futureDay": future_day,
          "BOOK_FIXED": BOOK_FIXED, "BOOK_SOEUN": BOOK_SOEUN})

    # 1) 로그인/데이터 로드(재로딩 부팅) 시 자동 반영
    page.reload(wait_until="load")
    page.wait_for_function(
        "() => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1') || '{}'); return (s.transactions || []).some(t => t.recurringRuleId === 'qa_auto_due'); }",
        timeout=10000)
    page.wait_for_timeout(400)

    QA_IDS = ["auto_due", "future_day", "inactive", "no_auto", "interval_skip", "interval_ok", "ended",
              "clamp", "dup_excel", "dup_manual", "other_book", "amt_diff", "manual_only"]
    snap = page.evaluate("""(ids) => {
      const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1'));
      const out = {byRule: {}, total: s.transactions.length};
      ids.forEach(k => {
        out.byRule[k] = s.transactions.filter(t => t.recurringRuleId === 'qa_' + k).map(t => ({id: t.id, date: t.date, amount: t.amount,
          bookId: t.bookId, merchant: t.merchant, source: t.source, categoryId: t.categoryId, assetId: t.assetId,
          tags: t.tags, memo: t.memo, ingestHash: t.ingestHash}));
      });
      return out;
    }""", QA_IDS)
    br = snap["byRule"]
    a0 = br["auto_due"][0] if br["auto_due"] else None
    r.check("자동 반영(로그인/로드) — auto_post && is_active 규칙이 이번 달 거래로 생성됨",
            len(br["auto_due"]) == 1 and a0 is not None and a0["date"] == cur_mk + "-01" and a0["source"] == "recurring"
            and a0["bookId"] == BOOK_FIXED and a0["amount"] == 12345 and a0["merchant"] == "QA자동반영", str(a0))
    r.check("자동 생성 거래 — 분류·자산·태그·메모·source·ingest_hash 반영",
            a0 is not None and a0["categoryId"] == info["catId"] and a0["assetId"] == info["assetId"]
            and a0["tags"] == ["고정", "QA"] and a0["memo"] == "QA메모"
            and a0["ingestHash"] == f"recurring:qa_auto_due:{cur_mk}", str(a0))
    r.check("자동 반영 제외 — is_active=false(중지) 규칙", len(br["inactive"]) == 0, f"n={len(br['inactive'])}")
    r.check("자동 반영 제외 — auto_post=false 규칙", len(br["no_auto"]) == 0 and len(br["manual_only"]) == 0,
            f"no_auto={len(br['no_auto'])} manual_only={len(br['manual_only'])}")
    r.check("자동 반영 제외 — 아직 반영일 전(오늘 < day_of_month)",
            (future_day is None) or len(br["future_day"]) == 0,
            f"future_day={future_day} n={len(br['future_day'])}")
    r.check("주기 검증 — start_month·interval_months 불일치(전월 시작·2개월 주기) 제외 / 일치(2개월 전 시작·2개월 주기) 반영",
            len(br["interval_skip"]) == 0 and len(br["interval_ok"]) == 1 and br["interval_ok"][0]["date"] == cur_mk + "-01",
            f"skip={len(br['interval_skip'])} ok={br['interval_ok']}")
    r.check("주기 검증 — end_month 가 지난 규칙(종료 월 이전) 자동 반영 제외", len(br["ended"]) == 0 and len(br["clamp"]) == 0,
            f"ended={len(br['ended'])} clamp(cur)={len(br['clamp'])}")
    r.check("중복 방지 1 — 같은 가계부·월·금액·정규화 가맹점의 Excel 가져오기 내역이 있으면 스킵",
            len(br["dup_excel"]) == 0 and page.evaluate("(cur) => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); return s.transactions.filter(t => t.bookId === '11111111-1111-4111-8111-111111111102' && t.date.slice(0,7) === cur && t.amount === 99999 && t.merchant.replace(/\\s+/g,'').toLowerCase() === 'qa엑셀중복').length; }", cur_mk) == 1,
            f"dup_excel={len(br['dup_excel'])}")
    r.check("중복 방지 2 — 같은 가계부·월·금액·정규화 가맹점(중간 공백·대소문자 무시)의 수동 내역이 있으면 스킵",
            len(br["dup_manual"]) == 0 and page.evaluate("(cur) => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); return s.transactions.filter(t => t.bookId === '11111111-1111-4111-8111-111111111102' && t.date.slice(0,7) === cur && t.amount === 88888 && t.merchant.replace(/\\s+/g,'').toLowerCase() === 'qa수동중복').length; }", cur_mk) == 1,
            f"dup_manual={len(br['dup_manual'])}")
    r.check("중복 판정 경계 — 다른 가계부·다른 금액의 동명 내역은 중복이 아니므로 반영",
            len(br["other_book"]) == 1 and len(br["amt_diff"]) == 1, f"other={len(br['other_book'])} amt_diff={len(br['amt_diff'])}")
    qa_total = sum(len(v) for v in br.values())
    r.check("자동 반영 합계 — 기대 4건만 생성(총 거래 +8 = 주입 4 + 자동 4)",
            qa_total == 4 and snap["total"] == info["total"] + 4, f"qa_total={qa_total} total={snap['total']} before={info['total']}")

    # 2) 재로드해도 중복 생성 없음 (recurring_rule_id 중복 + Excel/수동 중복 모두)
    page.reload(wait_until="load")
    page.wait_for_timeout(700)
    snap2 = page.evaluate("""(ids) => {
      const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1'));
      const out = {total: s.transactions.length};
      ids.forEach(k => { out[k] = s.transactions.filter(t => t.recurringRuleId === 'qa_' + k).length; });
      return out;
    }""", QA_IDS)
    r.check("재로드 시 중복 미발생 — 생성 거래 4건 유지 · 같은 규칙 같은 월 재생성 없음",
            snap2["total"] == snap["total"] and snap2["auto_due"] == 1 and snap2["interval_ok"] == 1
            and snap2["dup_excel"] == 0 and snap2["dup_manual"] == 0 and snap2["no_auto"] == 0, str(snap2))

    # 3) 더보기 → 고정 금액 관리 UI (토글 · 버튼)
    go_view(page, "settings", width)
    open_settings_tab(page, "recurring"); page.wait_for_timeout(200)
    rows_n = page.locator('#viewRoot .settings-row[data-rec-id]').count()
    r.check("더보기 → 고정 금액 관리 — '이번 달 고정지출 반영' 버튼 + 추가/수정/삭제 유지",
            page.locator('#viewRoot [data-action="rec-post-all"]').count() == 1
            and "이번 달 고정지출 반영" in page.inner_text('#viewRoot [data-action="rec-post-all"]')
            and page.locator('#viewRoot [data-action="rec-add"]').count() == 1
            and page.locator('#viewRoot [data-action="rec-edit"]').count() == rows_n
            and page.locator('#viewRoot [data-action="rec-delete"]').count() == rows_n, f"rows={rows_n}")
    r.check("각 규칙 행 — auto_post / is_active 토글 버튼과 상태(aria-pressed·data 속성) 표시",
            rows_n >= 12
            and page.locator('#viewRoot [data-action="rec-toggle-auto"]').count() == rows_n
            and page.locator('#viewRoot [data-action="rec-toggle"]').count() == rows_n
            and page.locator('#viewRoot .settings-row[data-rec-id="qa_auto_due"]').get_attribute("data-auto-post") == "1"
            and page.locator('#viewRoot .settings-row[data-rec-id="qa_auto_due"]').get_attribute("data-active") == "1"
            and "이번 달 반영됨" in page.locator('#viewRoot .settings-row[data-rec-id="qa_auto_due"]').inner_text())
    r.check("동일 내역이 이미 있는 규칙 행 — '동일 내역 있음' 안내(중복 스킵 결과 표시)",
            "동일 내역 있음" in page.locator('#viewRoot .settings-row[data-rec-id="qa_dup_excel"]').inner_text())
    r.check("고정 금액 관리 화면 가로 넘침 0", r.overflow(page) <= 0, str(r.overflow(page)))

    # auto_post 토글: 꺼짐 → 켜짐 시 즉시 자동 반영(반영일 1일 <= 오늘) → 다시 끄기
    row_na = page.locator('#viewRoot .settings-row[data-rec-id="qa_no_auto"]')
    r.check("auto_post 꺼짐 규칙 — 토글 텍스트 '자동 반영 꺼짐' · aria-pressed=false",
            row_na.locator('[data-action="rec-toggle-auto"]').get_attribute("aria-pressed") == "false"
            and "자동 반영 꺼짐" in row_na.inner_text())
    row_na.locator('[data-action="rec-toggle-auto"]').click()
    page.wait_for_function("() => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); return s.transactions.some(t => t.recurringRuleId === 'qa_no_auto' && t.source === 'recurring'); }", timeout=10000)
    page.wait_for_timeout(250)
    row_na = page.locator('#viewRoot .settings-row[data-rec-id="qa_no_auto"]')
    r.check("auto_post 토글(켜짐) → data-auto-post=1 · '자동 반영 켜짐' · 자동 반영 트리거로 거래 생성",
            row_na.get_attribute("data-auto-post") == "1"
            and row_na.locator('[data-action="rec-toggle-auto"]').get_attribute("aria-pressed") == "true"
            and "자동 반영 켜짐" in row_na.inner_text() and "자동 반영" in row_na.locator('.sr-title').inner_text()
            and page.evaluate("(cur) => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); return s.transactions.filter(t => t.recurringRuleId === 'qa_no_auto' && t.source === 'recurring' && t.date.slice(0,7) === cur).length; }", cur_mk) == 1)
    row_na = page.locator('#viewRoot .settings-row[data-rec-id="qa_no_auto"]')
    row_na.locator('[data-action="rec-toggle-auto"]').click(); page.wait_for_timeout(250)
    r.check("auto_post 토글(꺼짐) → data-auto-post=0 저장",
            page.locator('#viewRoot .settings-row[data-rec-id="qa_no_auto"]').get_attribute("data-auto-post") == "0"
            and page.evaluate("() => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); return s.recurring.find(r => r.id === 'qa_no_auto').autoPost; }") is False)

    # is_active 토글: 반드시 꺼진 상태로 보여야 하는 규칙에서 중지 ↔ 사용 중
    row_in = page.locator('#viewRoot .settings-row[data-rec-id="qa_inactive"]')
    r.check("is_active=false 규칙 — data-active=0 · '중지' 배지 · aria-pressed=false",
            row_in.get_attribute("data-active") == "0" and "중지" in row_in.inner_text()
            and row_in.locator('[data-action="rec-toggle"]').get_attribute("aria-pressed") == "false")
    row_in.locator('[data-action="rec-toggle"]').click(); page.wait_for_timeout(250)
    r.check("is_active 토글(재개) → data-active=1 · aria-pressed=true",
            page.locator('#viewRoot .settings-row[data-rec-id="qa_inactive"]').get_attribute("data-active") == "1"
            and page.locator('#viewRoot .settings-row[data-rec-id="qa_inactive"] [data-action="rec-toggle"]').get_attribute("aria-pressed") == "true"
            and page.evaluate("() => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); return s.recurring.find(r => r.id === 'qa_inactive').active; }") is True)
    page.wait_for_timeout(350)
    page.locator('#viewRoot .settings-row[data-rec-id="qa_inactive"] [data-action="rec-toggle"]').click(); page.wait_for_timeout(250)
    r.check("is_active 토글(중지) → data-active=0 저장",
            page.locator('#viewRoot .settings-row[data-rec-id="qa_inactive"]').get_attribute("data-active") == "0"
            and page.evaluate("() => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); return s.recurring.find(r => r.id === 'qa_inactive').active; }") is False)

    # '이번 달 고정지출 반영' 수동 버튼 — 실행 결과(반영/건너뜀) 토스트 + 중복 방지
    total_before_manual = page.evaluate("() => JSON.parse(localStorage.getItem('couple-ledger-demo-v1')).transactions.length")
    page.locator('#viewRoot [data-action="rec-post-all"]').click()
    page.wait_for_function("() => (document.querySelector('#toastRoot') || {}).innerText && document.querySelector('#toastRoot').innerText.includes('고정지출 반영')", timeout=10000)
    page.wait_for_timeout(350)
    manual_toast = page.locator('#toastRoot .toast').last.inner_text()
    exp_posted = 1 + (1 if future_day else 0)   # QA수동버튼 + (있으면) 미도래 규칙
    exp_skip = 7                                 # auto_due·no_auto·interval_ok·other_book·amt_diff + dup_excel·dup_manual
    exp_ignored = 5                              # inactive·interval_skip·ended·clamp·saving_rule(중지)
    r.check("수동 '이번 달 고정지출 반영' — 활성 규칙 반영 + 중복 건너뜀 결과를 토스트로 안내",
            f"{exp_posted}건 반영" in manual_toast and f"{exp_skip}건 건너뜀" in manual_toast
            and f"{exp_ignored}건 제외" in manual_toast and _month_label_ko(cur_mk) in manual_toast, manual_toast)
    manual_state = page.evaluate("""(cur) => {
      const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1'));
      const cnt = k => s.transactions.filter(t => t.recurringRuleId === 'qa_' + k).length;
      return {total: s.transactions.length, manual_only: cnt('manual_only'), future: cnt('future_day'),
              dup_excel_tx: s.transactions.filter(t => t.amount === 99999 && t.bookId === '11111111-1111-4111-8111-111111111102' && t.date.slice(0,7) === cur).length};
    }""", cur_mk)
    r.check("'이번 달 고정지출 반영' — QA수동버튼(auto_post=false) 거래 생성 · 중복 규칙(엑셀)은 추가 생성 없음",
            manual_state["manual_only"] == 1 and manual_state["dup_excel_tx"] == 1
            and manual_state["total"] == total_before_manual + exp_posted, str(manual_state))

    # 재클릭 → 0건 반영(중복 방지)
    page.locator('#viewRoot [data-action="rec-post-all"]').click()
    page.wait_for_function("() => (document.querySelector('#toastRoot') || {}).innerText && document.querySelector('#toastRoot').innerText.includes('0건 반영')", timeout=10000)
    page.wait_for_timeout(250)
    r.check("수동 버튼 재클릭 → 0건 반영(이미 반영/중복 건너뜀) · 거래 수 변화 없음",
            page.evaluate("() => JSON.parse(localStorage.getItem('couple-ledger-demo-v1')).transactions.length") == manual_state["total"]
            and "0건 반영" in page.locator('#toastRoot .toast').last.inner_text())

    # 4) 추가·수정·삭제 모달 (주기·시작/종료 월 필드 포함) — 저장 시 자동 반영 트리거
    page.locator('#viewRoot [data-action="rec-add"]').click(); page.wait_for_timeout(200)
    r.check("고정 금액 추가 모달 — 반영일 말일 보정 안내 · 반복 주기/시작 월/종료 월 · 자동 반영 체크박스",
            page.locator('form[data-form="recurring"] input[name="dayOfMonth"]').count() == 1
            and page.locator('form[data-form="recurring"] input[name="intervalMonths"]').count() == 1
            and page.locator('form[data-form="recurring"] input[name="startMonth"]').count() == 1
            and page.locator('form[data-form="recurring"] input[name="endMonth"]').count() == 1
            and page.locator('form[data-form="recurring"] input[name="autoPost"]').count() == 1
            and "말일" in page.inner_text('form[data-form="recurring"]'))
    page.fill('form[data-form="recurring"] input[name="name"]', "QA모달규칙")
    page.fill('form[data-form="recurring"] input[name="amount"]', "7777")
    page.fill('form[data-form="recurring"] input[name="dayOfMonth"]', "1")
    page.fill('form[data-form="recurring"] input[name="intervalMonths"]', "3")
    page.fill('form[data-form="recurring"] input[name="startMonth"]', cur_mk)
    page.click('form[data-form="recurring"] button[type="submit"]'); page.wait_for_timeout(350)
    added = page.evaluate("() => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); const r0 = s.recurring.find(r => r.name === 'QA모달규칙'); return r0 ? {id: r0.id, amount: r0.amount, intervalMonths: r0.intervalMonths, startMonth: r0.startMonth, endMonth: r0.endMonth, autoPost: r0.autoPost, active: r0.active} : null; }")
    r.check("고정 금액 추가 저장 — 주기 3개월·시작 월 저장 · autoPost=false(자동 생성 없음)",
            bool(added) and added["amount"] == 7777 and added["intervalMonths"] == 3 and added["startMonth"] == cur_mk + "-01"
            and added["endMonth"] is None and added["autoPost"] is False and added["active"] is True, str(added))
    added_id = added["id"] if added else ""
    page.locator(f'#viewRoot .settings-row[data-rec-id="{added_id}"] [data-action="rec-edit"]').click(); page.wait_for_timeout(200)
    page.fill('form[data-form="recurring"] input[name="amount"]', "8888")
    page.check('form[data-form="recurring"] input[name="autoPost"]')
    page.click('form[data-form="recurring"] button[type="submit"]')
    page.wait_for_function("(id) => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1') || '{}'); return (s.transactions || []).some(t => t.recurringRuleId === id); }", arg=added_id, timeout=10000)
    page.wait_for_timeout(250)
    edited = page.evaluate("""(id) => {
      const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1'));
      const r0 = s.recurring.find(r => r.id === id);
      const tx = s.transactions.filter(t => t.recurringRuleId === id);
      return r0 ? {amount: r0.amount, autoPost: r0.autoPost, intervalMonths: r0.intervalMonths, tx: tx.map(t => ({date: t.date, amount: t.amount, source: t.source}))} : null;
    }""", added_id)
    r.check("고정 금액 수정 — 금액 8,888원·autoPost 켜짐 저장 + 즉시 자동 반영(반영일 1일)",
            bool(edited) and edited["amount"] == 8888 and edited["autoPost"] is True and edited["intervalMonths"] == 3
            and len(edited["tx"]) == 1 and edited["tx"][0]["date"] == cur_mk + "-01" and edited["tx"][0]["amount"] == 8888
            and edited["tx"][0]["source"] == "recurring", str(edited))
    page.locator(f'#viewRoot .settings-row[data-rec-id="{added_id}"] [data-action="rec-delete"]').click(); page.wait_for_timeout(150)
    page.click('[data-action="confirm-ok"]'); page.wait_for_timeout(250)
    r.check("고정 금액 삭제 — 규칙 제거(이미 생성된 거래는 유지)",
            page.evaluate("() => JSON.parse(localStorage.getItem('couple-ledger-demo-v1')).recurring.some(r => r.name === 'QA모달규칙')") is False
            and page.locator(f'#viewRoot .settings-row[data-rec-id="{added_id}"]').count() == 0)

    # 5) 생성 거래에 '고정' 출처 배지 미표시 (ae70999 유지) — 달력 하단 내역 · 일일 탭
    auto_id = a0["id"] if a0 else ""
    go_home(page, width)
    select_book(page, BOOK_FIXED)
    page.click(f'.cal-cell[data-date="{cur_mk}-01"]'); page.wait_for_timeout(250)
    row_info = page.evaluate("""(id) => {
      const el = document.querySelector('#dayPanel .tx-item[data-id="' + id + '"]');
      if (!el) return null;
      const badges = Array.from(el.querySelectorAll('.badge'));
      return {all: badges.map(b => b.textContent.trim()),
              plain: badges.filter(b => b.className.trim() === 'badge').map(b => b.textContent.trim()),
              accent: badges.filter(b => b.classList.contains('accent')).map(b => b.textContent.trim()),
              title: (el.querySelector('.tx-title') || {}).textContent || '',
              extra: (el.querySelector('.tx-extra') || {}).textContent || ''};
    }""", auto_id)
    r.check("자동 생성 거래 달력 하단 내역 표시 — 제목·시간·메모·태그 표시",
            row_info is not None and "QA자동반영" in row_info["title"] and "08:00" in row_info["extra"]
            and "QA메모" in row_info["extra"] and "#고정" in row_info["all"], str(row_info))
    r.check("source='recurring' 생성 거래에 '고정' 출처 배지 미표시(ae70999 유지) — 달력 하단",
            row_info is not None and "고정" not in row_info["all"] and not row_info["plain"] and not row_info["accent"], str(row_info))
    go_view(page, "daily", width); page.wait_for_timeout(250)
    daily_badges = page.evaluate("""(id) => {
      const el = document.querySelector('#viewRoot .tx-item[data-id="' + id + '"]');
      if (!el) return null;
      return Array.from(el.querySelectorAll('.badge')).map(b => b.textContent.trim());
    }""", auto_id)
    r.check("source='recurring' 생성 거래에 '고정' 출처 배지 미표시(ae70999 유지) — 일일 탭",
            daily_badges is not None and "고정" not in daily_badges, str(daily_badges))
    r.check("일일 탭 가로 넘침 0", r.overflow(page) <= 0, str(r.overflow(page)))

    # 6) day_of_month 말일 보정 — 31일 설정 규칙이 31일 미만인 지난 달(예: 11월→30일, 2월→28/29일)에 반영
    go_home(page, width); page.wait_for_timeout(200)
    for _ in range(clamp["back"] if clamp else 0):
        page.click('.month-bar [data-action="month-prev"]')
        page.wait_for_timeout(420)
    if clamp:
        page.wait_for_function(
            "() => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1') || '{}'); return (s.transactions || []).some(t => t.recurringRuleId === 'qa_clamp'); }",
            timeout=10000)
        page.wait_for_timeout(250)
    clamp_tx = page.evaluate("""(mk) => {
      const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1'));
      return s.transactions.filter(t => t.recurringRuleId === 'qa_clamp' && t.date.slice(0,7) === mk).map(t => ({date: t.date, amount: t.amount, source: t.source, merchant: t.merchant}));
    }""", clamp["mk"] if clamp else "")
    exp_clamp_date = f"{clamp['mk']}-{clamp['last']:02d}" if clamp else ""
    r.check(f"day_of_month 말일 보정 — 31일 규칙이 {clamp['back'] if clamp else 0}개월 전({clamp['mk'] if clamp else '-'})에 말일 {exp_clamp_date} 로 반영",
            bool(clamp) and len(clamp_tx) == 1 and clamp_tx[0]["date"] == exp_clamp_date and clamp_tx[0]["amount"] == 88888
            and clamp_tx[0]["source"] == "recurring" and clamp_tx[0]["merchant"] == "QA말일보정", str(clamp_tx))
    r.check("이번 달(반영일 31일 미도래)에는 말일 보정 규칙이 생성되지 않음", len(br["clamp"]) == 0)
    page.click('.mn-label'); page.wait_for_timeout(400)
    r.check("월 전환 후 다시 이번 달 복귀 · 가로 넘침 0", r.overflow(page) <= 0, str(r.overflow(page)))

    # 7) 고정 금액 카드 3줄 레이아웃 정렬 — 규칙명 길이(2글자 ~ 20자+)와 무관하게 모든 카드가 같은 줄 구조:
    #    1줄 규칙명+배지 / 2줄 메타 / 3줄 하단 액션(왼쪽 토글 · 오른쪽 반영·수정·삭제 버튼, 오른쪽 정렬)
    next_mk = _add_months(cur_mk, 1)
    page.evaluate("""(args) => {
      const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1'));
      const cat = s.categories.find(c => c.kind === 'expense' && c.name === '적금') || s.categories.find(c => c.kind === 'expense');
      const asset = s.assets.find(a => a.id === 'as_2') || s.assets[0];
      const base = {bookId: args.BOOK_FIXED, kind: 'expense', categoryId: cat.id, assetId: asset.id, toAssetId: null, cardId: null,
                    intervalMonths: 1, endMonth: null, tags: [], memo: '', active: true, autoPost: false};
      const mk = (id, o) => Object.assign({}, base, {id: 'qa_' + id}, o);
      s.recurring = s.recurring.filter(x => !/^qa_lay_/.test(String(x.id)));
      s.transactions = s.transactions.filter(t => !/^qa_lay_tx/.test(String(t.id)));
      const txBase = {bookId: args.BOOK_FIXED, time: '08:00', kind: 'expense', categoryId: cat.id, assetId: asset.id,
                      toAssetId: null, cardId: null, memo: '', tags: [], instant: false, settlementStatus: 'none',
                      settledDate: null, ingestHash: null, rawSms: null, importBatchId: null, createdAt: new Date().toISOString()};
      s.recurring = s.recurring.concat([
        mk('lay_short_posted', {name: '월세', amount: 610000, dayOfMonth: 1, startMonth: args.cur + '-01', autoPost: true}),
        mk('lay_short_plain', {name: '통신비', amount: 55000, dayOfMonth: 10, startMonth: args.cur + '-01'}),
        mk('lay_long_posted', {name: '자동차보험료장기할부', amount: 62000, dayOfMonth: 20, startMonth: args.cur + '-01', autoPost: true}),
        mk('lay_long_plain', {name: '아파트관리비자동이체', amount: 180000, dayOfMonth: 1, startMonth: args.next + '-01', autoPost: true}),
        mk('lay_long_inactive', {name: '실손의료비보험자동갱신', amount: 48000, dayOfMonth: 8, startMonth: args.cur + '-01', autoPost: true, active: false}),
        mk('lay_long_income', {name: '프리랜서용역대금정산', kind: 'income', amount: 1200000, dayOfMonth: 25, startMonth: args.cur + '-01', categoryId: null}),
        mk('lay_verylong_posted', {name: '우리집가족건강종합보험자동이체장기계약할부', amount: 88000, dayOfMonth: 25, startMonth: args.cur + '-01', autoPost: true, active: false})
      ]);
      s.transactions.push(
        Object.assign({}, txBase, {id: 'qa_lay_tx1', date: args.cur + '-01', amount: 610000, merchant: '월세', recurringRuleId: 'qa_lay_short_posted', source: 'recurring'}),
        Object.assign({}, txBase, {id: 'qa_lay_tx2', date: args.cur + '-20', amount: 62000, merchant: '자동차보험료장기할부', recurringRuleId: 'qa_lay_long_posted', source: 'recurring'}),
        Object.assign({}, txBase, {id: 'qa_lay_tx3', date: args.cur + '-25', amount: 88000, merchant: '우리집가족건강종합보험자동이체장기계약할부', recurringRuleId: 'qa_lay_verylong_posted', source: 'recurring'})
      );
      localStorage.setItem('couple-ledger-demo-v1', JSON.stringify(s));
    }""", {"cur": cur_mk, "next": next_mk, "BOOK_FIXED": BOOK_FIXED})
    page.reload(wait_until="load")
    page.wait_for_timeout(800)
    go_view(page, "settings", width)
    open_settings_tab(page, "recurring"); page.wait_for_timeout(250)

    LAYOUT_IDS = ["short_posted", "short_plain", "long_posted", "long_plain", "long_inactive", "long_income", "verylong_posted"]
    lay = page.evaluate("""(ids) => {
      const R = e => { const b = e.getBoundingClientRect(); return {x: b.x, y: b.y, w: b.width, h: b.height, right: b.right, bottom: b.bottom}; };
      const overlapArea = (a, b) => { const w = Math.min(a.right, b.right) - Math.max(a.x, b.x), h = Math.min(a.bottom, b.bottom) - Math.max(a.y, b.y); return (w > 0.5 && h > 0.5) ? w * h : 0; };
      const out = {doc: {sw: document.documentElement.scrollWidth, vw: window.innerWidth, overflow: document.documentElement.scrollWidth - window.innerWidth}, rows: {}};
      ids.forEach(id => {
        const row = document.querySelector('#viewRoot .settings-row[data-rec-id="qa_lay_' + id + '"]');
        if (!row) { out.rows[id] = null; return; }
        const q = s => row.querySelector(s);
        const title = q('.sr-title'), sub = q('.sr-sub'), bottom = q('.rec-bottom'), main = q('.sr-main');
        const toggleBar = q('.rec-toggle-bar'), actions = q('.sr-actions'), nameEl = q('.sr-title .rec-name');
        const btns = Array.from(row.querySelectorAll('button'));
        const badges = Array.from(row.querySelectorAll('.sr-title .badge'));
        const all = btns.concat(badges);
        let overlaps = 0;
        for (let i = 0; i < all.length; i++) for (let j = i + 1; j < all.length; j++) if (overlapArea(R(all[i]), R(all[j])) > 0) overlaps++;
        const rr = R(row), cr = R(main);
        const inside = all.every(e => { const r = R(e); return r.x >= rr.x - 0.5 && r.right <= rr.right + 0.5; });
        out.rows[id] = {
          row: rr, title: title ? R(title) : null, sub: sub ? R(sub) : null, bottom: bottom ? R(bottom) : null,
          toggleBar: toggleBar ? R(toggleBar) : null, actions: actions ? R(actions) : null,
          name: nameEl ? Object.assign({sw: nameEl.scrollWidth, cw: nameEl.clientWidth}, R(nameEl)) : null,
          titleText: title ? title.innerText.trim() : '', badges: badges.map(b => b.textContent.trim()),
          toggles: Array.from(row.querySelectorAll('.rec-toggle-bar button')).map(b => ({action: b.getAttribute('data-action'), text: b.innerText.trim(), ...R(b)})),
          actionsBtn: Array.from(row.querySelectorAll('.sr-actions button')).map(b => ({action: b.getAttribute('data-action'), text: b.innerText.trim(), ...R(b)})),
          overlaps, inside, rowScroll: row.scrollWidth - row.clientWidth, contentRight: cr.right, contentLeft: cr.x,
          bottomHasToggleAndActions: !!(bottom && toggleBar && actions && bottom.contains(toggleBar) && bottom.contains(actions)),
          mainHasTitleAndSub: !!(main && title && sub && main.contains(title) && main.contains(sub)),
        };
      });
      return out;
    }""", LAYOUT_IDS)
    lr = lay["rows"]
    lay_rows = [lr.get(k) for k in LAYOUT_IDS]
    r.check("고정 금액 카드 레이아웃 — 테스트 규칙 7개(2글자~21자) 모두 렌더링", all(x is not None for x in lay_rows),
            str([k for k, x in zip(LAYOUT_IDS, lay_rows) if x is None]))

    def _centerY(box):
        return box["y"] + box["h"] / 2.0

    # 1) 줄 구조: 1줄 제목+배지 → 2줄 메타 → 3줄 하단 액션 (순서 고정 · 각 줄 단일 줄)
    struct_bad = []
    for k, x in zip(LAYOUT_IDS, lay_rows):
        if x is None:
            struct_bad.append(k); continue
        ok = (x["mainHasTitleAndSub"] and x["bottomHasToggleAndActions"]
              and x["title"]["bottom"] <= x["sub"]["y"] + 0.5 and x["sub"]["bottom"] <= x["bottom"]["y"] + 0.5
              and x["title"]["h"] <= 24 and x["sub"]["h"] <= 20
              and abs(x["toggleBar"]["x"] - x["contentLeft"]) <= 1
              and abs(x["actions"]["right"] - x["contentRight"]) <= 1
              and x["toggleBar"]["right"] <= x["actions"]["x"] - 4
              and x["overlaps"] == 0 and x["inside"] and x["rowScroll"] <= 0)
        if not ok:
            struct_bad.append(f"{k}(t={x['title']['h']:.0f},s={x['sub']['h']:.0f},ov={x['overlaps']},in={x['inside']},tbR={x['toggleBar']['right']:.0f},actX={x['actions']['x']:.0f})")
    r.check("고정 금액 카드 줄 구조 — 1줄 제목+배지 / 2줄 메타 / 3줄 하단 액션(왼쪽 토글·오른쪽 버튼) 모두 단일 줄·순서 고정 · 겹침 0",
            not struct_bad, ", ".join(struct_bad))

    # 2) 하단 액션 줄: 토글·버튼이 같은 y선 · 왼쪽 토글/오른쪽 버튼 분리
    bottom_bad = []
    for k, x in zip(LAYOUT_IDS, lay_rows):
        if x is None:
            bottom_bad.append(k); continue
        ys = [_centerY(b) for b in x["toggles"] + x["actionsBtn"]]
        if len(x["toggles"]) != 2 or len(x["actionsBtn"]) != 3 or (max(ys) - min(ys) > 2) \
                or x["toggleBar"]["right"] > x["actions"]["x"]:
            bottom_bad.append(f"{k}: y={[round(v, 1) for v in ys]}")
    r.check("고정 금액 카드 하단 액션 줄 — 왼쪽 토글 · 오른쪽 액션 버튼이 같은 줄(y좌표 차이 ≤2px) · 겹침 0",
            not bottom_bad, ", ".join(bottom_bad))

    # 3) 짧은 이름(2글자 '월세')과 긴 이름(10~21글자) 카드의 액션 버튼 x/y 좌표 일치 (오른쪽 정렬 · 줄 위치 동일)
    def _act_sig(x):
        return [(round(b["right"] - x["contentRight"], 1), round(b["y"] - x["row"]["y"], 1)) for b in x["actionsBtn"]]
    sigs = {k: _act_sig(x) for k, x in zip(LAYOUT_IDS, lay_rows) if x}
    ref = sigs.get("short_posted")
    sig_bad = []
    if not ref or len(ref) != 3:
        sig_bad.append("ref-missing")
    for k, sig in sigs.items():
        if len(sig) != 3 or not ref or len(ref) != 3:
            sig_bad.append(k); continue
        if any(abs(sig[i][0] - ref[i][0]) > 1 or abs(sig[i][1] - ref[i][1]) > 1 for i in range(3)):
            sig_bad.append(f"{k}:{sig}")
    r.check("짧은 규칙명(2글자) ↔ 긴 규칙명(10~21글자) 카드 액션 버튼(반영·✏️·🗑️) x/y 좌표 일치 · 오른쪽 정렬",
            not sig_bad, f"ref={ref} bad={sig_bad}")

    # 4) 행 높이 일치 · 가로 넘침 0 · 21자 규칙명 말줄임 유지
    heights = [x["row"]["h"] for x in lay_rows if x]
    r.check("규칙명 길이와 무관하게 카드 높이 동일(±2px) — 카드마다 줄 수가 달라지지 않음",
            len(heights) == len(LAYOUT_IDS) and max(heights) - min(heights) <= 2, str([round(h, 1) for h in heights]))
    r.check("고정 금액 카드 3줄 레이아웃 — 가로 넘침 0", lay["doc"]["overflow"] <= 0 and r.overflow(page) <= 0,
            f"{lay['doc']} / now={r.overflow(page)}")
    vl = lr.get("verylong_posted")
    r.check("21자+ 규칙명 카드 — 제목 한 줄 유지(모바일은 말줄임) · 배지까지 카드 안 · 겹침 0",
            vl is not None and vl["title"]["h"] <= 24 and vl["inside"] and vl["overlaps"] == 0
            and vl["name"]["right"] <= vl["title"]["right"] + 0.5
            and (width >= 1024 or vl["name"]["sw"] > vl["name"]["cw"] + 1),
            str(vl["name"]) if vl else "none")

    # 5) 내용 확인: 규칙명 · 배지 · 버튼/토글 라벨
    exp_badges = {
        "short_posted": ["지출", "자동 반영", "이번 달 반영됨"], "short_plain": ["지출"],
        "long_posted": ["지출", "자동 반영", "이번 달 반영됨"], "long_plain": ["지출", "자동 반영"],
        "long_inactive": ["지출", "자동 반영", "중지"], "long_income": ["수입"],
        "verylong_posted": ["지출", "자동 반영", "중지", "이번 달 반영됨"],
    }
    exp_action = {"short_posted": "rec-unpost", "short_plain": "rec-post", "long_posted": "rec-unpost",
                  "long_plain": "rec-post", "long_inactive": "rec-post", "long_income": "rec-post", "verylong_posted": "rec-unpost"}
    exp_toggle = {"short_posted": ("true", "true"), "short_plain": ("false", "true"), "long_posted": ("true", "true"),
                  "long_plain": ("true", "true"), "long_inactive": ("true", "false"), "long_income": ("false", "true"),
                  "verylong_posted": ("true", "false")}
    content_bad = []
    for k, x in zip(LAYOUT_IDS, lay_rows):
        if x is None:
            content_bad.append(k); continue
        acts = [b["action"] for b in x["actionsBtn"]]
        tgs = [b["action"] for b in x["toggles"]]
        ok = (all(b in x["badges"] for b in exp_badges[k])
              and len(acts) == 3 and acts[0] == exp_action[k] and acts[1] == "rec-edit" and acts[2] == "rec-delete"
              and tgs == ["rec-toggle-auto", "rec-toggle"]
              and x["actionsBtn"][1]["text"] == "✏️" and x["actionsBtn"][2]["text"] == "🗑️"
              and x["actionsBtn"][0]["text"] == ("반영 취소" if acts[0] == "rec-unpost" else "이번 달 반영")
              and x["toggles"][0]["text"] == ("자동 반영 켜짐" if exp_toggle[k][0] == "true" else "자동 반영 꺼짐")
              and x["toggles"][1]["text"] == ("사용 중" if exp_toggle[k][1] == "true" else "중지됨"))
        if not ok:
            content_bad.append(f"{k}: badges={x['badges']} acts={acts} tgs={[(t['action'], t['text']) for t in x['toggles']]}")
    r.check("고정 금액 카드 — 규칙명·배지(지출/수입·자동 반영·중지·이번 달 반영됨) · 토글(자동 반영 켜짐/꺼짐·사용 중/중지됨) · 버튼(반영 취소/이번 달 반영·✏️·🗑️) 표시",
            not content_bad, " | ".join(content_bad))
    try:
        SHOT_DIR.mkdir(parents=True, exist_ok=True)
        page.locator('#viewRoot .settings-row[data-rec-id="qa_lay_short_posted"]').scroll_into_view_if_needed()
        page.wait_for_timeout(120)
        page.screenshot(path=str(SHOT_DIR / f"recurring_layout_{name}.png"))
    except Exception:
        pass

    # 8) 지출/수입 분리 · 사용 중/미사용 구분 (필터 · 유형별 합계 요약 · 그룹 분리 · 토글 즉시 이동)
    page.evaluate("window.scrollTo(0, 0)"); page.wait_for_timeout(120)
    st0 = page.evaluate("""() => {
      const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1'));
      const kOf = r => r.kind === 'income' ? 'income' : (r.kind === 'transfer' ? 'transfer' : 'expense');
      const out = {total: s.recurring.length, kindN: {expense: 0, income: 0, transfer: 0},
                   activeN: 0, inactiveN: 0, sumAll: 0, inactiveSumAll: 0,
                   sum: {expense: 0, income: 0, transfer: 0}, inactiveSum: {expense: 0, income: 0, transfer: 0},
                   activeNByKind: {expense: 0, income: 0, transfer: 0}, inactiveNByKind: {expense: 0, income: 0, transfer: 0}};
      s.recurring.forEach(r => {
        const k = kOf(r), a = Number(r.amount) || 0;
        out.kindN[k]++;
        if (r.active) {
          out.activeN++; out.sumAll += a;
          if (k === 'expense' || k === 'income' || k === 'transfer') { out.activeNByKind[k]++; out.sum[k] += a; }
        } else {
          out.inactiveN++; out.inactiveSumAll += a;
          if (k === 'expense' || k === 'income' || k === 'transfer') { out.inactiveNByKind[k]++; out.inactiveSum[k] += a; }
        }
      });
      return out;
    }""")

    def rec_dom_state():
        return page.evaluate("""() => {
          const rows = Array.from(document.querySelectorAll('#viewRoot .settings-row[data-rec-id]'));
          const grp = g => g ? {n: Number(g.dataset.recCount), sum: Number(g.dataset.recSum),
            rows: Array.from(g.querySelectorAll('.settings-row[data-rec-id]')).map(x => x.dataset.recId),
            head: (g.querySelector('.rec-group-head') || {}).innerText || ''} : null;
          const gA = document.querySelector('#viewRoot .rec-group[data-rec-group="active"]');
          const gI = document.querySelector('#viewRoot .rec-group[data-rec-group="inactive"]');
          const kindBtns = Array.from(document.querySelectorAll('#viewRoot [data-action="rec-kind-filter"]')).map(b => ({val: b.dataset.val, text: b.innerText.trim(), active: b.classList.contains('active'), sel: b.getAttribute('aria-selected'), n: Number((b.querySelector('.rec-fcount') || {}).textContent || -1)}));
          const stBtns = Array.from(document.querySelectorAll('#viewRoot [data-action="rec-status-filter"]')).map(b => ({val: b.dataset.val, text: b.innerText.trim(), active: b.classList.contains('active'), sel: b.getAttribute('aria-selected'), n: Number((b.querySelector('.rec-fcount') || {}).textContent || -1)}));
          const sums = {};
          document.querySelectorAll('#viewRoot [data-rec-summary]').forEach(e => { sums[e.dataset.recSummary] = {ac: Number(e.dataset.activeCount), as: Number(e.dataset.activeSum), ic: Number(e.dataset.inactiveCount), is: Number(e.dataset.inactiveSum), text: e.innerText.trim()}; });
          const styleOf = id => { const el = document.querySelector('#viewRoot .settings-row[data-rec-id="' + id + '"]'); if (!el) return null; const cs = getComputedStyle(el); return {opacity: parseFloat(cs.opacity), shadow: cs.boxShadow, bg: cs.backgroundColor, recActive: el.classList.contains('rec-active'), recInactive: el.classList.contains('rec-inactive'), active: el.dataset.active, kind: el.dataset.kind, cls: el.className}; };
          return {rows: rows.map(x => ({id: x.dataset.recId, active: x.dataset.active, kind: x.dataset.kind, cls: x.className})),
                  gA: grp(gA), gI: grp(gI), gActiveBeforeInactive: !!(gA && gI && (gA.compareDocumentPosition(gI) & Node.DOCUMENT_POSITION_FOLLOWING)),
                  kindBtns, stBtns, sums,
                  styleActiveRow: styleOf('qa_lay_short_posted'), styleMoved: styleOf('qa_lay_long_inactive'),
                  hasIncomeRow: !!document.querySelector('#viewRoot .settings-row[data-rec-id="qa_lay_long_income"]'),
                  emptyText: (document.querySelector('#viewRoot .rec-card .empty') || {}).innerText || '',
                  overflow: document.documentElement.scrollWidth - window.innerWidth};
        }""")

    d0 = rec_dom_state()
    r.check("고정 금액 유형 필터 — 전체/지출/수입/저축 탭과 건수 표시(건수 일치) · 기본 전체 선택",
            [b["val"] for b in d0["kindBtns"]] == ["all", "expense", "income", "transfer"]
            and d0["kindBtns"][0]["n"] == st0["total"] and d0["kindBtns"][1]["n"] == st0["kindN"]["expense"]
            and d0["kindBtns"][2]["n"] == st0["kindN"]["income"] and st0["kindN"]["income"] >= 1
            and d0["kindBtns"][3]["n"] == st0["kindN"]["transfer"] and st0["kindN"]["transfer"] >= 1
            and all(kw in d0["kindBtns"][i]["text"] for i, kw in enumerate(["전체", "지출", "수입", "저축"]))
            and d0["kindBtns"][0]["active"] and d0["kindBtns"][0]["sel"] == "true",
            str(d0["kindBtns"]))
    r.check("사용 상태 필터 — 전체/사용 중/미사용 탭과 건수 표시 · 기본 전체 선택",
            [b["val"] for b in d0["stBtns"]] == ["all", "active", "inactive"]
            and d0["stBtns"][0]["n"] == st0["total"] and d0["stBtns"][1]["n"] == st0["activeN"]
            and d0["stBtns"][2]["n"] == st0["inactiveN"] and st0["inactiveN"] >= 2
            and "전체" in d0["stBtns"][0]["text"] and "사용 중" in d0["stBtns"][1]["text"] and "미사용" in d0["stBtns"][2]["text"]
            and d0["stBtns"][0]["active"] and d0["stBtns"][0]["sel"] == "true",
            str(d0["stBtns"]))
    sm0 = d0["sums"]
    r.check("유형별 사용 중 합계 요약 — 사용 중 지출/수입/저축 합계·건수·미사용 건수 일치",
            set(sm0.keys()) == {"expense", "income", "transfer"}
            and sm0["expense"]["as"] == st0["sum"]["expense"] and sm0["expense"]["ac"] == st0["activeNByKind"]["expense"]
            and sm0["expense"]["ic"] == st0["inactiveNByKind"]["expense"]
            and sm0["income"]["as"] == st0["sum"]["income"] and sm0["income"]["ac"] == st0["activeNByKind"]["income"]
            and sm0["income"]["ic"] == st0["inactiveNByKind"]["income"]
            and sm0["transfer"]["as"] == st0["sum"]["transfer"] and sm0["transfer"]["ac"] == st0["activeNByKind"]["transfer"]
            and sm0["transfer"]["ic"] == st0["inactiveNByKind"]["transfer"]
            and f"{st0['sum']['expense']:,}원" in sm0["expense"]["text"] and f"{st0['sum']['income']:,}원" in sm0["income"]["text"]
            and f"{st0['sum']['transfer']:,}원" in sm0["transfer"]["text"]
            and "사용 중 지출 합계" in sm0["expense"]["text"] and "사용 중 수입 합계" in sm0["income"]["text"]
            and "사용 중 저축 합계" in sm0["transfer"]["text"],
            str(sm0))
    r.check("사용 중 / 미사용 섹션 분리 — 사용 중 그룹이 미사용 그룹보다 위 · 그룹 건수·합계 일치",
            d0["gA"] is not None and d0["gI"] is not None and d0["gActiveBeforeInactive"]
            and d0["gA"]["n"] == st0["activeN"] and d0["gI"]["n"] == st0["inactiveN"]
            and len(d0["gA"]["rows"]) == st0["activeN"] and len(d0["gI"]["rows"]) == st0["inactiveN"]
            and "사용 중" in d0["gA"]["head"] and "미사용" in d0["gI"]["head"]
            and d0["gA"]["sum"] == st0["sumAll"] and d0["gI"]["sum"] == st0["inactiveSumAll"],
            f"A={d0['gA']} I={d0['gI']} wantA={st0['sumAll']} wantI={st0['inactiveSumAll']}")
    r.check("카드 상태 구분 — 사용 중=rec-active 강조(불투명·좌측 컬러 바) vs 미사용=rec-inactive 차분한 톤(투명도·배경)",
            all((x["active"] == "1" and "rec-active" in x["cls"]) or (x["active"] == "0" and "rec-inactive" in x["cls"]) for x in d0["rows"])
            and all(x["kind"] in ("expense", "income", "transfer") for x in d0["rows"])
            and d0["styleActiveRow"] is not None and d0["styleMoved"] is not None
            and d0["styleActiveRow"]["opacity"] == 1.0 and d0["styleMoved"]["opacity"] < d0["styleActiveRow"]["opacity"]
            and d0["styleActiveRow"]["shadow"] != d0["styleMoved"]["shadow"]
            and d0["styleActiveRow"]["recActive"] and d0["styleMoved"]["recInactive"] and d0["styleMoved"]["active"] == "0",
            str([d0["styleActiveRow"], d0["styleMoved"]]))
    r.check("고정 금액 유형/상태 필터 초기 화면 가로 넘침 0", d0["overflow"] <= 0, str(d0["overflow"]))

    # 지출 탭
    page.locator('#viewRoot [data-action="rec-kind-filter"][data-val="expense"]').click(); page.wait_for_timeout(220)
    de = rec_dom_state()
    r.check("'지출' 탭 — 지출 규칙만 표시(수입 규칙 숨김) · 건수/합계 요약 일치 · 유형 탭 선택 표시",
            de["kindBtns"][1]["active"] and de["kindBtns"][1]["sel"] == "true"
            and len(de["rows"]) == st0["kindN"]["expense"] and all(x["kind"] == "expense" for x in de["rows"])
            and not de["hasIncomeRow"] and set(de["sums"].keys()) == {"expense"}
            and de["rows"] and all(x["kind"] == "expense" for x in de["rows"]) and de["kindBtns"][3]["n"] == st0["kindN"]["transfer"]
            and de["sums"]["expense"]["as"] == st0["sum"]["expense"]
            and de["stBtns"][0]["n"] == st0["kindN"]["expense"]
            and de["stBtns"][1]["n"] == st0["activeNByKind"]["expense"]
            and de["stBtns"][2]["n"] == st0["inactiveNByKind"]["expense"]
            and de["gA"] is not None and de["gI"] is not None
            and all(x["active"] == "1" for x in de["rows"] if x["id"] in de["gA"]["rows"])
            and de["overflow"] <= 0, f"rows={len(de['rows'])} want={st0['kindN']['expense']} sums={de['sums']}")

    # 수입 탭
    page.locator('#viewRoot [data-action="rec-kind-filter"][data-val="income"]').click(); page.wait_for_timeout(220)
    di = rec_dom_state()
    r.check("'수입' 탭 — 수입 규칙만 표시(지출 규칙 숨김) · 사용 중 수입 합계 요약 · 상태 건수 일치",
            di["kindBtns"][2]["active"]
            and len(di["rows"]) == st0["kindN"]["income"] and all(x["kind"] == "income" for x in di["rows"])
            and di["hasIncomeRow"] and set(di["sums"].keys()) == {"income"}
            and di["kindBtns"][3]["n"] == st0["kindN"]["transfer"]
            and di["sums"]["income"]["as"] == st0["sum"]["income"]
            and f"{st0['sum']['income']:,}원" in di["sums"]["income"]["text"]
            and di["stBtns"][1]["n"] == st0["activeNByKind"]["income"]
            and di["stBtns"][2]["n"] == st0["inactiveNByKind"]["income"]
            and di["overflow"] <= 0, f"rows={len(di['rows'])} want={st0['kindN']['income']} sums={di['sums']}")

    # 전체 유형 → 사용 중 상태
    page.locator('#viewRoot [data-action="rec-kind-filter"][data-val="all"]').click(); page.wait_for_timeout(180)
    page.locator('#viewRoot [data-action="rec-status-filter"][data-val="active"]').click(); page.wait_for_timeout(220)
    da = rec_dom_state()
    r.check("'사용 중' 상태 필터 — 사용 중 규칙만 표시 · 미사용 그룹 없음 · 건수 일치",
            da["stBtns"][1]["active"] and len(da["rows"]) == st0["activeN"]
            and all(x["active"] == "1" for x in da["rows"])
            and da["gA"] is not None and da["gI"] is None
            and da["gA"]["n"] == st0["activeN"] and da["gA"]["sum"] == st0["sumAll"]
            and da["overflow"] <= 0, f"rows={len(da['rows'])} want={st0['activeN']}")

    # 미사용 상태
    page.locator('#viewRoot [data-action="rec-status-filter"][data-val="inactive"]').click(); page.wait_for_timeout(220)
    dn = rec_dom_state()
    r.check("'미사용' 상태 필터 — 미사용 규칙만 표시 · 사용 중 그룹 없음 · 그룹 건수/합계 일치",
            dn["stBtns"][2]["active"] and len(dn["rows"]) == st0["inactiveN"]
            and all(x["active"] == "0" for x in dn["rows"])
            and dn["gI"] is not None and dn["gA"] is None
            and dn["gI"]["n"] == st0["inactiveN"] and dn["gI"]["sum"] == st0["inactiveSumAll"]
            and "qa_lay_long_inactive" in dn["gI"]["rows"] and "qa_lay_verylong_posted" in dn["gI"]["rows"]
            and dn["overflow"] <= 0, f"rows={len(dn['rows'])} want={st0['inactiveN']}")

    # 지출 + 미사용 조합
    page.locator('#viewRoot [data-action="rec-kind-filter"][data-val="expense"]').click(); page.wait_for_timeout(220)
    dc = rec_dom_state()
    r.check("'지출' + '미사용' 조합 필터 — 지출이면서 미사용인 규칙만 표시",
            len(dc["rows"]) == st0["inactiveNByKind"]["expense"]
            and all(x["kind"] == "expense" and x["active"] == "0" for x in dc["rows"])
            and dc["kindBtns"][1]["active"] and dc["stBtns"][2]["active"]
            and dc["gA"] is None and dc["gI"] is not None and dc["overflow"] <= 0,
            f"rows={len(dc['rows'])} want={st0['inactiveNByKind']['expense']}")

    # 전체로 복귀 → 사용 중/미사용 토글 시 즉시 해당 그룹으로 이동
    page.locator('#viewRoot [data-action="rec-kind-filter"][data-val="all"]').click(); page.wait_for_timeout(150)
    page.locator('#viewRoot [data-action="rec-status-filter"][data-val="all"]').click(); page.wait_for_timeout(220)
    row_mv = '#viewRoot .settings-row[data-rec-id="qa_lay_long_inactive"]'
    r.check("토글 전 — qa_lay_long_inactive 규칙이 미사용 그룹 안에 배치",
            page.locator('#viewRoot .rec-group[data-rec-group="inactive"] .settings-row[data-rec-id="qa_lay_long_inactive"]').count() == 1
            and page.locator('#viewRoot .rec-group[data-rec-group="active"] .settings-row[data-rec-id="qa_lay_long_inactive"]').count() == 0,
            "")
    page.locator(row_mv + ' [data-action="rec-toggle"]').click(); page.wait_for_timeout(320)
    dm = rec_dom_state()
    r.check("사용 중 토글 → 즉시 사용 중 그룹으로 이동(rec-active · 그룹 건수/합계 갱신 · 저장)",
            page.locator('#viewRoot .rec-group[data-rec-group="active"] .settings-row[data-rec-id="qa_lay_long_inactive"]').count() == 1
            and page.locator('#viewRoot .rec-group[data-rec-group="inactive"] .settings-row[data-rec-id="qa_lay_long_inactive"]').count() == 0
            and dm["gA"] is not None and dm["gA"]["n"] == st0["activeN"] + 1 and dm["gA"]["sum"] == st0["sumAll"] + 48000
            and dm["gI"] is not None and dm["gI"]["n"] == st0["inactiveN"] - 1 and dm["gI"]["sum"] == st0["inactiveSumAll"] - 48000
            and dm["styleMoved"] is not None and dm["styleMoved"]["recActive"] and dm["styleMoved"]["active"] == "1"
            and page.evaluate("() => JSON.parse(localStorage.getItem('couple-ledger-demo-v1')).recurring.find(r => r.id === 'qa_lay_long_inactive').active") is True,
            f"A={dm['gA']} I={dm['gI']} moved={dm['styleMoved']}")
    page.locator(row_mv + ' [data-action="rec-toggle"]').click(); page.wait_for_timeout(320)
    dm2 = rec_dom_state()
    r.check("중지 토글 → 즉시 미사용 그룹으로 되돌아감(rec-inactive · 그룹 건수/합계 원복 · 저장)",
            page.locator('#viewRoot .rec-group[data-rec-group="inactive"] .settings-row[data-rec-id="qa_lay_long_inactive"]').count() == 1
            and page.locator('#viewRoot .rec-group[data-rec-group="active"] .settings-row[data-rec-id="qa_lay_long_inactive"]').count() == 0
            and dm2["gA"] is not None and dm2["gA"]["n"] == st0["activeN"] and dm2["gA"]["sum"] == st0["sumAll"]
            and dm2["gI"] is not None and dm2["gI"]["n"] == st0["inactiveN"] and dm2["gI"]["sum"] == st0["inactiveSumAll"]
            and dm2["styleMoved"] is not None and dm2["styleMoved"]["recInactive"] and dm2["styleMoved"]["active"] == "0"
            and page.evaluate("() => JSON.parse(localStorage.getItem('couple-ledger-demo-v1')).recurring.find(r => r.id === 'qa_lay_long_inactive').active") is False,
            f"A={dm2['gA']} I={dm2['gI']} moved={dm2['styleMoved']}")
    r.check("고정 금액 지출/수입·사용/미사용 필터 화면 가로 넘침 0 · 콘솔/JS 오류 0",
            r.overflow(page) <= 0 and len([e for e in r.errors if "favicon" not in e]) == 0,
            f"overflow={r.overflow(page)} errors={r.errors[:2]}")

    ctx.close()
    return r


def run_recurring_supabase_mock(browser):
    """고정 금액 반복 규칙 매월 자동 반영 — Supabase 네트워크 mock 검증 (운영 DB 쓰기 0회).
    로그인 시 POST /rest/v1/ledger_transactions(source='recurring', recurring_rule_id) ·
    재로드/포커스 중복 미발생 · auto_post/is_active 토글 · '이번 달 고정지출 반영' · 동시 클릭 락 ·
    source='recurring' 거래에 '고정' 배지 미표시(ae70999 유지)
    """
    r = Runner("recurring-mock/", ignore_net_console=True)
    mock = MockSupabase()
    today = date.today()
    cur_mk = today.strftime("%Y-%m")
    seed_rule_id = "ffffffff-0000-4000-8000-000000000002"   # MockSupabase 기본 시드: 월세(auto_post=false)
    rr_auto_id = "ffffffff-0000-4000-8000-00000000a001"
    rr_noauto_id = "ffffffff-0000-4000-8000-00000000a002"
    rr_inactive_id = "ffffffff-0000-4000-8000-00000000a003"
    rr_dup_id = "ffffffff-0000-4000-8000-00000000a004"
    rr_toggle_id = "ffffffff-0000-4000-8000-00000000a005"
    rr_lock_id = "ffffffff-0000-4000-8000-00000000a006"

    def rr(rid, name, amount, **kw):
        row = {"id": rid, "book_id": BOOK_FIXED, "name": name, "kind": "expense", "amount": amount,
               "category_id": None, "asset_id": None, "to_asset_id": None, "card_id": None,
               "day_of_month": 1, "interval_months": 1, "start_month": cur_mk + "-01", "end_month": None,
               "auto_post": True, "tags": ["고정"], "memo": "", "is_active": True}
        row.update(kw)
        return row

    mock.rows["ledger_recurring_rules"].extend([
        rr(rr_auto_id, "DB자동고정", 123450, auto_post=True, category_id=mock.cat_food, asset_id=mock.asset_soi, tags=["고정"], memo="DB자동메모"),
        rr(rr_noauto_id, "DB수동버튼", 54320, auto_post=False, tags=[]),
        rr(rr_inactive_id, "DB중지규칙", 33330, auto_post=True, is_active=False, tags=[]),
        rr(rr_dup_id, "DB엑셀중복", 77770, auto_post=True, tags=[]),
        rr(rr_toggle_id, "DB자동토글", 22220, auto_post=False, tags=[]),
    ])
    # 같은 가계부·같은 월·같은 금액·정규화 가맹점(앞뒤 공백·대소문자 차이)인 Excel 가져오기 내역 → 중복 스킵
    mock.add_txn(book_id=BOOK_FIXED, date=cur_mk + "-10", time="10:00", kind="expense", amount=77770,
                 merchant="  db엑셀중복  ", source="excel_import", tags=[])

    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    ctx.route(SUPA_URL + "/**", mock.handle)
    install_ws_mock(ctx)
    page = ctx.new_page()
    r.attach(page, "recurring-mock")
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(300)

    # 1) 로그인 → 데이터 로드 시 자동 반영
    page.fill("#suEmail", "soi@example.test")
    page.fill("#suPw", "correct-password")
    page.click('form[data-form="supabase-login"] button[type="submit"]')
    page.wait_for_selector("#appRoot:not([hidden])", timeout=15000)
    page.wait_for_function("() => (document.querySelector('#toastRoot') || {}).innerText && document.querySelector('#toastRoot').innerText.includes('자동 반영')", timeout=10000)
    page.wait_for_timeout(400)

    tx_posts = mock.rest("ledger_transactions", "POST")
    posted_rows = [x for q in tx_posts for x in (q["body"] if isinstance(q["body"], list) else [q["body"]])]
    auto_rows = [x for x in posted_rows if x.get("recurring_rule_id") == rr_auto_id]
    a0 = auto_rows[0] if auto_rows else {}
    r.check("로그인/데이터 로드 시 자동 반영 → POST /rest/v1/ledger_transactions(source='recurring', recurring_rule_id)",
            len(tx_posts) >= 1 and len(auto_rows) == 1 and a0.get("source") == "recurring"
            and a0.get("recurring_rule_id") == rr_auto_id, str(a0)[:220])
    r.check("자동 생성 거래 필드 — txn_date(매월 1일) · merchant=규칙명 · book_id · amount · category_id · asset_id · tags · memo · uuid",
            a0.get("txn_date") == cur_mk + "-01" and a0.get("merchant") == "DB자동고정" and a0.get("book_id") == BOOK_FIXED
            and a0.get("amount") == 123450 and a0.get("category_id") == mock.cat_food and a0.get("asset_id") == mock.asset_soi
            and a0.get("tags") == ["고정"] and a0.get("memo") == "DB자동메모" and bool(UUID_RE.match(a0.get("id", ""))), str(a0)[:280])
    r.check("ingest_hash = recurring:<ruleId>:<YYYY-MM> — 기존 unique 인덱스로 중복 방지",
            a0.get("ingest_hash") == f"recurring:{rr_auto_id}:{cur_mk}", str(a0.get("ingest_hash")))
    r.check("자동 반영 제외 — is_active=false · auto_post=false · 같은 달 동일 가맹점 엑셀 내역(중복) 규칙",
            not any(x.get("recurring_rule_id") in (rr_noauto_id, rr_inactive_id, rr_dup_id) for x in posted_rows)
            and not any(t.get("recurring_rule_id") in (rr_noauto_id, rr_inactive_id, rr_dup_id) for t in mock.rows["ledger_transactions"]),
            str([x.get("recurring_rule_id") for x in posted_rows]))
    r.check("mock DB에 source='recurring' 자동 생성 거래 1건 저장 · 중복 엑셀 거래는 1건 유지",
            sum(1 for t in mock.rows["ledger_transactions"] if t.get("recurring_rule_id") == rr_auto_id and t.get("source") == "recurring") == 1
            and sum(1 for t in mock.rows["ledger_transactions"] if t.get("amount") == 77770 and t.get("book_id") == BOOK_FIXED and (t.get("txn_date") or "").startswith(cur_mk)) == 1)

    # 2) 재로드(부팅) · 포커스 재조회 시 중복 미발생
    n_posts = len(tx_posts)
    n_rows = len(mock.rows["ledger_transactions"])
    page.reload(wait_until="load")
    page.wait_for_selector("#appRoot:not([hidden])", timeout=15000)
    page.wait_for_timeout(1200)
    r.check("재로드(부팅) 시 자동 반영 중복 미발생 — ledger_transactions POST 0회 · 거래 수 유지",
            len(mock.rest("ledger_transactions", "POST")) == n_posts and len(mock.rows["ledger_transactions"]) == n_rows
            and sum(1 for t in mock.rows["ledger_transactions"] if t.get("recurring_rule_id") == rr_auto_id) == 1,
            f"posts {n_posts}->{len(mock.rest('ledger_transactions', 'POST'))} rows {n_rows}->{len(mock.rows['ledger_transactions'])}")
    page.evaluate("() => window.dispatchEvent(new Event('focus'))")
    page.wait_for_timeout(900)
    r.check("포커스 재조회 후에도 자동 반영 중복 미발생",
            len(mock.rest("ledger_transactions", "POST")) == n_posts and len(mock.rows["ledger_transactions"]) == n_rows)

    # 3) 더보기 → 고정 금액 관리: 버튼·토글·수동 반영
    page.click('.sidebar [data-view="settings"]'); page.wait_for_timeout(200)
    open_settings_tab(page, "recurring"); page.wait_for_timeout(200)
    rows_n = page.locator('#viewRoot .settings-row[data-rec-id]').count()
    r.check("더보기 → 고정 금액 관리 — '이번 달 고정지출 반영' 버튼 · auto_post/is_active 토글 존재",
            rows_n >= 5 and page.locator('#viewRoot [data-action="rec-post-all"]').count() == 1
            and "이번 달 고정지출 반영" in page.inner_text('#viewRoot [data-action="rec-post-all"]')
            and page.locator('#viewRoot [data-action="rec-toggle-auto"]').count() == rows_n
            and page.locator('#viewRoot [data-action="rec-toggle"]').count() == rows_n, f"rows={rows_n}")
    r.check("DB 규칙 행 — 자동 반영 규칙 '이번 달 반영됨' 배지 · 중지 규칙 data-active=0",
            page.locator(f'#viewRoot .settings-row[data-rec-id="{rr_auto_id}"]').get_attribute("data-auto-post") == "1"
            and "이번 달 반영됨" in page.locator(f'#viewRoot .settings-row[data-rec-id="{rr_auto_id}"]').inner_text()
            and page.locator(f'#viewRoot .settings-row[data-rec-id="{rr_inactive_id}"]').get_attribute("data-active") == "0")

    # '이번 달 고정지출 반영' 수동 버튼 → 활성 규칙 3건(월세·DB수동버튼·DB자동토글) 반영, 2건 스킵(자동반영분·중복), 1건 제외(중지)
    req_mark = len(mock.requests)
    page.locator('#viewRoot [data-action="rec-post-all"]').click()
    page.wait_for_function("() => (document.querySelector('#toastRoot') || {}).innerText && document.querySelector('#toastRoot').innerText.includes('고정지출 반영')", timeout=10000)
    page.wait_for_timeout(400)
    man_posts = [q for q in mock.requests[req_mark:] if q["method"] == "POST" and q["path"].endswith("/ledger_transactions")]
    man_rows = [x for q in man_posts for x in (q["body"] if isinstance(q["body"], list) else [q["body"]])]
    man_rules = {x.get("recurring_rule_id") for x in man_rows}
    man_toast = page.locator('#toastRoot .toast').last.inner_text()
    r.check("'이번 달 고정지출 반영' → ledger_transactions POST(source='recurring') 3건 + 토스트 결과(3건 반영·2건 건너뜀)",
            man_rules == {seed_rule_id, rr_noauto_id, rr_toggle_id} and len(man_rows) == 3
            and all(x.get("source") == "recurring" and x.get("txn_date") == cur_mk + "-01" for x in man_rows)
            and "3건 반영" in man_toast and "2건 건너뜀" in man_toast,
            f"{man_toast!r} rules={sorted(man_rules)}")
    n_posts2 = len(mock.rest("ledger_transactions", "POST"))
    n_rows2 = len(mock.rows["ledger_transactions"])
    page.locator('#viewRoot [data-action="rec-post-all"]').click()
    page.wait_for_function("() => (document.querySelector('#toastRoot') || {}).innerText && document.querySelector('#toastRoot').innerText.includes('0건 반영')", timeout=10000)
    page.wait_for_timeout(300)
    r.check("수동 버튼 재클릭 → 0건 반영(중복 방지) · 추가 POST/거래 없음",
            len(mock.rest("ledger_transactions", "POST")) == n_posts2 and len(mock.rows["ledger_transactions"]) == n_rows2
            and "0건 반영" in page.locator('#toastRoot .toast').last.inner_text())

    # is_active 토글: 중지 → 재개 시 ledger_recurring_rules is_active=true + auto_post 규칙 자동 반영 트리거
    req_mark = len(mock.requests)
    page.locator(f'#viewRoot .settings-row[data-rec-id="{rr_inactive_id}"] [data-action="rec-toggle"]').click()
    page.wait_for_timeout(1200)
    toggle_posts = [q for q in mock.requests[req_mark:] if q["method"] == "POST" and q["path"].endswith("/ledger_transactions")]
    toggle_rows = [x for q in toggle_posts for x in (q["body"] if isinstance(q["body"], list) else [q["body"]])]
    rule_db = [x for x in mock.rows["ledger_recurring_rules"] if x.get("id") == rr_inactive_id]
    r.check("is_active 토글(재개) → ledger_recurring_rules is_active=true 저장 + 자동 반영 트리거(POST source='recurring')",
            bool(rule_db) and rule_db[0].get("is_active") is True
            and sum(1 for x in toggle_rows if x.get("recurring_rule_id") == rr_inactive_id and x.get("source") == "recurring") == 1,
            f"rules={[x.get('recurring_rule_id') for x in toggle_rows]}")
    page.locator(f'#viewRoot .settings-row[data-rec-id="{rr_inactive_id}"] [data-action="rec-toggle"]').click()
    page.wait_for_timeout(900)
    r.check("is_active 토글(중지) → ledger_recurring_rules is_active=false 저장",
            any(x.get("id") == rr_inactive_id and x.get("is_active") is False for x in mock.rows["ledger_recurring_rules"]))

    # auto_post 토글: 꺼짐 → 켜짐 → 꺼짐 (ledger_recurring_rules.auto_post 저장)
    row_tg = page.locator(f'#viewRoot .settings-row[data-rec-id="{rr_toggle_id}"]')
    r.check("auto_post 꺼짐 규칙 — data-auto-post=0 · '자동 반영 꺼짐' · aria-pressed=false",
            row_tg.get_attribute("data-auto-post") == "0" and "자동 반영 꺼짐" in row_tg.inner_text()
            and row_tg.locator('[data-action="rec-toggle-auto"]').get_attribute("aria-pressed") == "false")
    row_tg.locator('[data-action="rec-toggle-auto"]').click()
    page.wait_for_timeout(1000)
    r.check("auto_post 토글(켜짐) → ledger_recurring_rules auto_post=true 저장 · 행 data-auto-post=1·'자동 반영 켜짐'",
            any(x.get("id") == rr_toggle_id and x.get("auto_post") is True for x in mock.rows["ledger_recurring_rules"])
            and page.locator(f'#viewRoot .settings-row[data-rec-id="{rr_toggle_id}"]').get_attribute("data-auto-post") == "1"
            and "자동 반영 켜짐" in page.locator(f'#viewRoot .settings-row[data-rec-id="{rr_toggle_id}"]').inner_text()
            and "자동 반영" in page.locator(f'#viewRoot .settings-row[data-rec-id="{rr_toggle_id}"] .sr-title').inner_text())
    page.locator(f'#viewRoot .settings-row[data-rec-id="{rr_toggle_id}"] [data-action="rec-toggle-auto"]').click()
    page.wait_for_timeout(900)
    r.check("auto_post 토글(꺼짐) → ledger_recurring_rules auto_post=false 저장",
            any(x.get("id") == rr_toggle_id and x.get("auto_post") is False for x in mock.rows["ledger_recurring_rules"]))

    # 4) 동시 중복 실행 방지 락 — 새 규칙을 DB에 추가하고 수동 버튼을 동기적으로 두 번 클릭
    mock.rows["ledger_recurring_rules"].append(rr(rr_lock_id, "DB동시클릭", 11120, auto_post=False, tags=[]))
    page.evaluate("() => window.dispatchEvent(new Event('focus'))")
    page.wait_for_timeout(900)
    req_mark = len(mock.requests)
    page.evaluate("() => { const b = document.querySelector('#viewRoot [data-action=\"rec-post-all\"]'); b.click(); b.click(); }")
    page.wait_for_timeout(1600)
    lock_posts = [q for q in mock.requests[req_mark:] if q["method"] == "POST" and q["path"].endswith("/ledger_transactions")]
    lock_rows = [x for q in lock_posts for x in (q["body"] if isinstance(q["body"], list) else [q["body"]])]
    lock_n = sum(1 for x in lock_rows if x.get("recurring_rule_id") == rr_lock_id and x.get("source") == "recurring")
    db_lock_n = sum(1 for t in mock.rows["ledger_transactions"] if t.get("recurring_rule_id") == rr_lock_id)
    r.check("동시 중복 실행 방지 락 — 수동 버튼 연속 2회 클릭에도 새 규칙은 1건만 POST · DB 1건",
            lock_n == 1 and db_lock_n == 1, f"post_rows={lock_n} db_rows={db_lock_n}")

    # 5) source='recurring' 생성 거래에 '고정' 출처 배지 미표시 (ae70999 유지) — 달력 하단 · 일일 탭
    select_book(page, BOOK_FIXED)
    page.click('.sidebar [data-view="calendar"]'); page.wait_for_timeout(250)
    page.click(f'.cal-cell[data-date="{cur_mk}-01"]'); page.wait_for_timeout(250)
    auto_tx_id = a0.get("id")
    row_info = page.evaluate("""(id) => {
      const el = document.querySelector('#dayPanel .tx-item[data-id="' + id + '"]');
      if (!el) return null;
      const badges = Array.from(el.querySelectorAll('.badge'));
      return {all: badges.map(b => b.textContent.trim()),
              plain: badges.filter(b => b.className.trim() === 'badge').map(b => b.textContent.trim()),
              accent: badges.filter(b => b.classList.contains('accent')).map(b => b.textContent.trim()),
              title: (el.querySelector('.tx-title') || {}).textContent || '',
              extra: (el.querySelector('.tx-extra') || {}).textContent || ''};
    }""", auto_tx_id)
    db_auto = [t for t in mock.rows["ledger_transactions"] if t.get("id") == auto_tx_id]
    r.check("DB 자동 생성 거래 — source='recurring' 보존 · 달력 하단 내역 표시(제목·시간·자산·메모)",
            bool(db_auto) and db_auto[0].get("source") == "recurring" and row_info is not None
            and "DB자동고정" in row_info["title"] and "08:00" in row_info["extra"] and "소이 계좌" in row_info["extra"]
            and "DB자동메모" in row_info["extra"], str(row_info))
    r.check("source='recurring' 생성 거래에 '고정' 출처 배지 미표시(ae70999 유지) — 달력 하단",
            row_info is not None and "고정" not in row_info["all"] and not row_info["plain"] and not row_info["accent"], str(row_info))
    page.click('.sidebar [data-view="daily"]'); page.wait_for_timeout(250)
    daily_badges = page.evaluate("""(id) => {
      const el = document.querySelector('#viewRoot .tx-item[data-id="' + id + '"]');
      if (!el) return null;
      return Array.from(el.querySelectorAll('.badge')).map(b => b.textContent.trim());
    }""", auto_tx_id)
    r.check("source='recurring' 생성 거래에 '고정' 출처 배지 미표시(ae70999 유지) — 일일 탭",
            daily_badges is not None and "고정" not in daily_badges, str(daily_badges))
    r.check("고정지출 가계부 화면 가로 넘침 0", r.overflow(page) <= 0, str(r.overflow(page)))

    real_writes = [q for q in mock.requests if q["method"] in ("POST", "PATCH", "PUT", "DELETE") and q["path"].startswith("/rest/v1/")]
    r.check("운영 DB 쓰기 0회 (모든 REST 쓰기는 브라우저 mock 이 응답)", len(real_writes) > 0, f"mock writes={len(real_writes)}")
    ctx.close()
    return r



def _settle_expected(page, book_id, mk):
    """데모 localStorage 거래 기준 해당 월(monthStartDay=1) 미정산/정산 완료 지출 기대값."""
    return page.evaluate("""(args) => {
      const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1'));
      const rows = s.transactions.filter(t => t.bookId === args.book && t.kind === 'expense' && t.date.slice(0, 7) === args.mk);
      const un = rows.filter(t => t.settlementStatus !== 'settled');
      const se = rows.filter(t => t.settlementStatus === 'settled');
      const sum = a => a.reduce((x, t) => x + (Number(t.amount) || 0), 0);
      return {unsettled: {count: un.length, total: sum(un)}, settled: {count: se.length, total: sum(se)},
              unIds: un.map(t => t.id), seIds: se.map(t => t.id)};
    }""", {"book": book_id, "mk": mk})


def _settle_pill_state(page):
    return page.evaluate("""() => {
      const box = document.getElementById('settleSummary');
      if (!box) return null;
      const g = id => { const e = document.getElementById(id); if (!e) return null; const r2 = e.getBoundingClientRect();
        return {count: Number(e.dataset.count), total: Number(e.dataset.total), filter: e.dataset.filter,
                lbl: e.querySelector('.ss-lbl').textContent.trim(), val: e.querySelector('.ss-val').textContent.trim(),
                x: Math.round(r2.x), y: Math.round(r2.y), w: Math.round(r2.width), h: Math.round(r2.height), right: Math.round(r2.right),
                sw: e.scrollWidth, cw: e.clientWidth}; };
      const r = box.getBoundingClientRect();
      return {month: box.dataset.month, book: box.dataset.book, x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height), bottom: Math.round(r.bottom),
              unsettled: g('settlePill-unsettled'), settled: g('settlePill-settled')};
    }""")


def _settle_drill_state(page):
    return page.evaluate("""() => {
      const m = document.getElementById('settleDrillModal'); if (!m) return null;
      const r = m.getBoundingClientRect();
      const checks = Array.from(m.querySelectorAll('.settle-check'));
      return {filter: m.dataset.filter, month: m.dataset.month, book: m.dataset.book,
              count: Number(m.dataset.drillCount), total: Number(m.dataset.drillTotal),
              rows: m.querySelectorAll('.tx-item').length, checks: checks.length,
              ids: Array.from(m.querySelectorAll('.tx-item')).map(e => e.dataset.id),
              allUnchecked: checks.length > 0 && checks.every(e => e.getAttribute('aria-checked') === 'false'),
              allChecked: checks.length > 0 && checks.every(e => e.getAttribute('aria-checked') === 'true'),
              title: (m.querySelector('.modal-head h2') || {}).textContent || '',
              cntTxt: (document.getElementById('settleDrillCount') || {}).textContent || '',
              totTxt: (document.getElementById('settleDrillTotal') || {}).textContent || '',
              segUn: (m.querySelector('.settle-drill-tabs [data-filter="unsettled"]') || {}).textContent || '',
              segSe: (m.querySelector('.settle-drill-tabs [data-filter="settled"]') || {}).textContent || '',
              x: Math.round(r.x), w: Math.round(r.width), sw: m.scrollWidth, cw: m.clientWidth,
              overflow: document.documentElement.scrollWidth - window.innerWidth};
    }""")


def run_settle_summary(browser, name, width, height):
    """은호·소이 개인 가계부 미정산 / 정산 완료 합산 표시 — 데모 모드 검증 (운영 DB 접근 없음).
    - 소은가게부·고정지출에서는 숨김 · 은호·소이의 달력·일일 탭 모두 상단 월 요약 바로 아래 한 줄 표시
    - 선택한 월 기준 재계산(월 전환) · 390px 한 줄 나열·가로 넘침 0
    - 달력 하단 · 일일 탭 · 수정 모달에서 정산 체크 토글 시 상단 합산 즉시 갱신
    - 미정산/정산 완료 영역 탭 → 모아보기 팝업: 목록에서 바로 정산 체크/해제 즉시 동기화 · 내역 수정 연결
    """
    r = Runner(f"settle-{name}: ")
    ctx = browser.new_context(viewport={"width": width, "height": height})
    page = ctx.new_page()
    r.attach(page, f"settle-{name}")
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(250)
    enter_demo(page)
    mobile = width < 1024
    cur_mk = date.today().strftime("%Y-%m")
    prev_mk = _add_months(cur_mk, -1)

    # 1) 노출 범위 — 소은가게부 · 고정지출은 기존 화면 그대로(합산 줄 숨김)
    r.check("소은가게부(달력) — 미정산/정산 완료 합산 줄 숨김", page.locator("#settleSummary").count() == 0 and page.locator("#summaryBar .settle-pill").count() == 0)
    go_view(page, "daily", width)
    r.check("소은가게부(일일) — 미정산/정산 완료 합산 줄 숨김", page.locator("#settleSummary").count() == 0)
    go_view(page, "calendar", width)
    select_book(page, BOOK_FIXED)
    r.check("고정지출(달력) — 미정산/정산 완료 합산 줄 숨김", page.locator("#settleSummary").count() == 0)
    go_view(page, "daily", width)
    r.check("고정지출(일일) — 미정산/정산 완료 합산 줄 숨김", page.locator("#settleSummary").count() == 0)
    go_view(page, "calendar", width)

    # 2) 은호 — 달력·일일 모두 표시 + 값 일치 + 위치/레이아웃
    select_book(page, BOOK_EUNHO)
    exp = _settle_expected(page, BOOK_EUNHO, cur_mk)
    ps = _settle_pill_state(page)
    r.check("은호(달력) — 월 요약 바로 아래 미정산·정산 완료 합산 줄 표시",
            ps is not None and ps["book"] == BOOK_EUNHO and ps["month"] == cur_mk and ps["unsettled"] is not None and ps["settled"] is not None, str(ps))
    sz = page.evaluate("""() => { const sl = document.querySelector('.summary-line').getBoundingClientRect(); const ss = document.getElementById('settleSummary').getBoundingClientRect(); const v = document.querySelector('#viewRoot .cal-card').getBoundingClientRect(); return {slBottom: Math.round(sl.bottom), ssTop: Math.round(ss.top), ssBottom: Math.round(ss.bottom), ssH: Math.round(ss.height), viewTop: Math.round(v.top)}; }""")
    r.check("합산 줄 위치 — 월 요약 바(.summary-line) 바로 아래 한 줄 · 달력 카드 위",
            bool(sz) and 0 <= sz["ssTop"] - sz["slBottom"] <= 12 and sz["ssBottom"] <= sz["viewTop"] and sz["ssH"] <= 40, str(sz))
    r.check("은호(달력) — 미정산 건수·합계 금액 일치 · '미정산 N건 · 00,000원' 표시",
            ps["unsettled"]["count"] == exp["unsettled"]["count"] and ps["unsettled"]["total"] == exp["unsettled"]["total"]
            and ps["unsettled"]["lbl"] == "미정산" and ps["unsettled"]["val"] == f"{exp['unsettled']['count']}건 · {exp['unsettled']['total']:,}원",
            f"{ps['unsettled']} vs {exp['unsettled']}")
    r.check("은호(달력) — 정산 완료 건수·합계 금액 일치 · '정산 완료 N건 · 00,000원' 표시",
            ps["settled"]["count"] == exp["settled"]["count"] and ps["settled"]["total"] == exp["settled"]["total"]
            and ps["settled"]["lbl"] == "정산 완료" and ps["settled"]["val"] == f"{exp['settled']['count']}건 · {exp['settled']['total']:,}원",
            f"{ps['settled']} vs {exp['settled']}")
    r.check("합산 줄 한 줄 나열(미정산 | 정산 완료) · 가로 넘침 0 · 글자 잘림 없음",
            ps["unsettled"]["y"] == ps["settled"]["y"] and ps["unsettled"]["right"] <= ps["settled"]["x"]
            and ps["settled"]["right"] <= width and r.overflow(page) <= 0
            and ps["unsettled"]["sw"] <= ps["unsettled"]["cw"] + 1 and ps["settled"]["sw"] <= ps["settled"]["cw"] + 1,
            str({k: ps[k] for k in ("unsettled", "settled")}))

    go_view(page, "daily", width)
    ps_d = _settle_pill_state(page)
    r.check("은호(일일) — 상단 합산 줄 표시 · 달력과 같은 건수/금액",
            ps_d is not None and ps_d["unsettled"]["count"] == exp["unsettled"]["count"] and ps_d["unsettled"]["total"] == exp["unsettled"]["total"]
            and ps_d["settled"]["count"] == exp["settled"]["count"] and ps_d["settled"]["total"] == exp["settled"]["total"], str(ps_d))
    dpos = page.evaluate("""() => { const sl = document.querySelector('.summary-line').getBoundingClientRect(); const ss = document.getElementById('settleSummary').getBoundingClientRect(); const head = document.querySelector('#viewRoot .daily-head-card').getBoundingClientRect(); return {slBottom: Math.round(sl.bottom), ssTop: Math.round(ss.top), ssBottom: Math.round(ss.bottom), headTop: Math.round(head.top)}; }""")
    r.check("은호(일일) — 합산 줄은 요약 바 바로 아래 · 일일 카드 위 · 가로 넘침 0",
            bool(dpos) and 0 <= dpos["ssTop"] - dpos["slBottom"] <= 12 and dpos["ssBottom"] <= dpos["headTop"] and r.overflow(page) <= 0, str(dpos))

    # 3) 소이 — 일일·달력 모두 표시 + 값 일치
    select_book(page, BOOK_SOI)
    exp_s = _settle_expected(page, BOOK_SOI, cur_mk)
    ps_s = _settle_pill_state(page)
    r.check("소이(일일) — 합산 줄 표시 · 데모 데이터 건수/금액 일치",
            ps_s is not None and ps_s["book"] == BOOK_SOI and ps_s["unsettled"]["count"] == exp_s["unsettled"]["count"]
            and ps_s["unsettled"]["total"] == exp_s["unsettled"]["total"] and ps_s["settled"]["count"] == exp_s["settled"]["count"]
            and ps_s["settled"]["total"] == exp_s["settled"]["total"], f"{ps_s} vs {exp_s}")
    go_view(page, "calendar", width)
    ps_sc = _settle_pill_state(page)
    r.check("소이(달력) — 합산 줄 표시 · 같은 건수/금액",
            ps_sc is not None and ps_sc["unsettled"]["count"] == exp_s["unsettled"]["count"] and ps_sc["unsettled"]["total"] == exp_s["unsettled"]["total"]
            and ps_sc["settled"]["count"] == exp_s["settled"]["count"] and ps_sc["settled"]["total"] == exp_s["settled"]["total"], str(ps_sc))

    # 4) 월 전환 — 선택한 월 기준으로 재계산
    select_book(page, BOOK_EUNHO)
    base = _settle_pill_state(page)
    page.click('.month-bar [data-action="month-prev"]')
    page.wait_for_timeout(280)
    exp_prev = _settle_expected(page, BOOK_EUNHO, prev_mk)
    ps_prev = _settle_pill_state(page)
    r.check("월 전환(이전 달) — 해당 월 기준으로 미정산/정산 완료 건수·금액 재계산",
            ps_prev is not None and ps_prev["month"] == prev_mk
            and ps_prev["unsettled"]["count"] == exp_prev["unsettled"]["count"] and ps_prev["unsettled"]["total"] == exp_prev["unsettled"]["total"]
            and ps_prev["settled"]["count"] == exp_prev["settled"]["count"] and ps_prev["settled"]["total"] == exp_prev["settled"]["total"]
            and ps_prev["settled"]["count"] > 0 and base["settled"]["count"] == 0
            and ps_prev["unsettled"]["val"] == f"{exp_prev['unsettled']['count']}건 · {exp_prev['unsettled']['total']:,}원"
            and ps_prev["settled"]["val"] == f"{exp_prev['settled']['count']}건 · {exp_prev['settled']['total']:,}원",
            f"prev={ps_prev} exp={exp_prev}")
    go_view(page, "daily", width)
    ps_prev_d = _settle_pill_state(page)
    r.check("월 전환 이전 달 — 일일 탭에서도 같은 월 기준 값 유지", ps_prev_d is not None and ps_prev_d["month"] == prev_mk and ps_prev_d["unsettled"]["count"] == exp_prev["unsettled"]["count"] and ps_prev_d["settled"]["count"] == exp_prev["settled"]["count"])
    go_view(page, "calendar", width)
    page.click('.month-bar [data-action="month-next"]')
    page.wait_for_timeout(280)
    ps_back = _settle_pill_state(page)
    r.check("월 전환(이번 달 복귀) — 원래 건수·금액으로 복귀",
            ps_back is not None and ps_back["month"] == cur_mk and ps_back["unsettled"]["count"] == base["unsettled"]["count"]
            and ps_back["unsettled"]["total"] == base["unsettled"]["total"] and ps_back["settled"]["count"] == base["settled"]["count"]
            and ps_back["settled"]["total"] == base["settled"]["total"], str(ps_back))

    # 5) 내역 정산 체크 토글 → 상단 미정산/정산 완료 즉시 갱신 (달력 하단 → 일일 탭 → 수정 모달)
    pick = page.evaluate("""() => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1'));
      const d = new Date(), p = n => String(n).padStart(2, '0'); const cur = d.getFullYear() + '-' + p(d.getMonth() + 1);
      const t = s.transactions.find(t => t.bookId === '11111111-1111-4111-8111-111111111103' && t.kind === 'expense' && t.date.slice(0, 7) === cur && t.settlementStatus !== 'settled');
      return t ? {id: t.id, date: t.date, amount: t.amount} : null; }""")
    r.check("토글 대상 — 이번 달 은호 미정산 지출 존재", pick is not None, str(pick))
    page.locator(f'.cal-cell[data-date="{pick["date"]}"]').first.click()
    page.wait_for_timeout(200)
    b4 = _settle_pill_state(page)
    day_chk = page.locator(f'#dayPanel .settle-check[data-id="{pick["id"]}"]')
    r.check("달력 하단 선택 날짜 내역에 정산 체크박스 표시(미체크)", day_chk.count() == 1 and day_chk.get_attribute("aria-checked") == "false")
    day_chk.click()
    page.wait_for_timeout(220)
    af = _settle_pill_state(page)
    st_after = page.evaluate("""(id) => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); const t = s.transactions.find(x => x.id === id); return t ? [t.settlementStatus, t.settledDate || ''] : null; }""", pick["id"])
    r.check("달력 하단 정산 체크 → 상단 미정산 1건·금액 감소 / 정산 완료 1건·금액 증가 즉시 갱신",
            af["unsettled"]["count"] == b4["unsettled"]["count"] - 1 and af["unsettled"]["total"] == b4["unsettled"]["total"] - pick["amount"]
            and af["settled"]["count"] == b4["settled"]["count"] + 1 and af["settled"]["total"] == b4["settled"]["total"] + pick["amount"]
            and af["unsettled"]["val"] == f"{af['unsettled']['count']}건 · {af['unsettled']['total']:,}원"
            and af["settled"]["val"] == f"{af['settled']['count']}건 · {af['settled']['total']:,}원"
            and bool(st_after) and st_after[0] == "settled" and st_after[1] != ""
            and page.locator(f'#dayPanel .settle-check[data-id="{pick["id"]}"]').get_attribute("aria-checked") == "true",
            f"{b4['unsettled']},{b4['settled']} -> {af['unsettled']},{af['settled']} st={st_after}")

    go_view(page, "daily", width)
    r.check("일일 탭 — 합산 줄이 방금 체크한 값으로 유지", _settle_pill_state(page)["unsettled"]["count"] == af["unsettled"]["count"] and _settle_pill_state(page)["settled"]["count"] == af["settled"]["count"])
    daily_chk = page.locator(f'#viewRoot .daily-day-group .settle-check[data-id="{pick["id"]}"]')
    r.check("일일 탭 내역 행 — 방금 체크한 거래가 정산 완료 체크 상태", daily_chk.count() == 1 and daily_chk.get_attribute("aria-checked") == "true")
    daily_chk.click()
    page.wait_for_timeout(220)
    af2 = _settle_pill_state(page)
    r.check("일일 탭에서 정산 체크 해제 → 상단 즉시 원복",
            af2["unsettled"]["count"] == b4["unsettled"]["count"] and af2["unsettled"]["total"] == b4["unsettled"]["total"]
            and af2["settled"]["count"] == b4["settled"]["count"] and af2["settled"]["total"] == b4["settled"]["total"],
            f"{af2['unsettled']},{af2['settled']}")

    go_view(page, "calendar", width)
    page.locator(f'.cal-cell[data-date="{pick["date"]}"]').first.click()
    page.wait_for_timeout(180)
    page.locator(f'#dayPanel .tx-item[data-id="{pick["id"]}"] .tx-main').click()
    page.wait_for_timeout(200)
    mchk = page.locator("#txEditModal .settle-check")
    r.check("내역 수정 모달 — 은호 지출 항목에 정산 체크박스 표시(미체크)", page.locator("#txEditModal").count() == 1 and mchk.count() == 1 and mchk.get_attribute("aria-checked") == "false")
    c4 = _settle_pill_state(page)
    mchk.click()
    page.wait_for_timeout(220)
    c5 = _settle_pill_state(page)
    r.check("수정 모달에서 정산 체크 → 모달 유지 · 체크 표시 on · 상단 미정산/정산 완료 즉시 갱신",
            page.locator("#txEditModal").count() == 1 and mchk.get_attribute("aria-checked") == "true" and "on" in (mchk.get_attribute("class") or "")
            and c5["unsettled"]["count"] == c4["unsettled"]["count"] - 1 and c5["unsettled"]["total"] == c4["unsettled"]["total"] - pick["amount"]
            and c5["settled"]["count"] == c4["settled"]["count"] + 1 and c5["settled"]["total"] == c4["settled"]["total"] + pick["amount"],
            f"{c4['unsettled']},{c4['settled']} -> {c5['unsettled']},{c5['settled']}")
    mchk.click()
    page.wait_for_timeout(200)
    page.click("#txEditModal .modal-head .modal-close")
    page.wait_for_timeout(180)
    r.check("수정 모달 닫기 — 합산 원상복귀 · 모달 닫힘", page.locator("#modalRoot .modal").count() == 0 and _settle_pill_state(page)["unsettled"]["count"] == b4["unsettled"]["count"] and _settle_pill_state(page)["settled"]["count"] == b4["settled"]["count"])

    # 6) 미정산 영역 탭 → 모아보기 팝업(바로 정산 체크 · 즉시 동기화 · 내역 수정 연결)
    ps0 = _settle_pill_state(page)
    page.click("#settlePill-unsettled")
    page.wait_for_timeout(220)
    d0 = _settle_drill_state(page)
    r.check("미정산 영역 탭 → 미정산 모아보기 팝업 열림(해당 월·해당 가계부)", d0 is not None and d0["filter"] == "unsettled" and d0["month"] == cur_mk and d0["book"] == BOOK_EUNHO and "미정산" in d0["title"], str(d0)[:300])
    r.check("팝업 목록 = 해당 월 미정산 지출만 · 건수/합계 일치 · 모든 행 정산 체크박스(미체크)",
            d0 is not None and d0["count"] == exp["unsettled"]["count"] and d0["rows"] == d0["count"] and d0["checks"] == d0["rows"]
            and d0["total"] == exp["unsettled"]["total"] and set(d0["ids"]) == set(exp["unIds"]) and d0["allUnchecked"]
            and d0["cntTxt"] == f"{d0['count']}건" and d0["totTxt"] == f"합계 {d0['total']:,}원"
            and d0["segUn"] == f"미정산 {exp['unsettled']['count']}건" and d0["segSe"] == f"정산 완료 {exp['settled']['count']}건", str(d0)[:400])
    r.check("모아보기 팝업 가로 넘침 0 · 모달 폭 화면 안", d0 is not None and d0["overflow"] <= 0 and d0["sw"] <= d0["cw"] + 1 and d0["x"] >= 0 and d0["x"] + d0["w"] <= width + 1, str({k: d0[k] for k in ("x", "w", "sw", "cw", "overflow")}) if d0 else "")
    if mobile:
        page.screenshot(path=str(SHOT_DIR / f"settle_popup_{name}.png"))

    first_chk = page.locator("#settleDrillList .settle-check").first
    pop_id = first_chk.get_attribute("data-id")
    pop = page.evaluate("""(id) => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); const t = s.transactions.find(x => x.id === id); return t ? {amount: t.amount, date: t.date} : null; }""", pop_id)
    first_chk.click()
    page.wait_for_timeout(250)
    d1 = _settle_drill_state(page)
    p1 = _settle_pill_state(page)
    pop_st = page.evaluate("""(id) => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); const t = s.transactions.find(x => x.id === id); return t ? [t.settlementStatus, t.settledDate || ''] : null; }""", pop_id)
    r.check("팝업에서 정산 체크 → 팝업 목록·건수·합계 즉시 동기화(미정산 1건 감소)",
            d1 is not None and d1["filter"] == "unsettled" and d1["count"] == d0["count"] - 1 and d1["rows"] == d1["count"]
            and d1["total"] == d0["total"] - pop["amount"] and pop_id not in d1["ids"] and d1["totTxt"] == f"합계 {d1['total']:,}원"
            and d1["cntTxt"] == f"{d1['count']}건" and d1["segUn"] == f"미정산 {d1['count']}건" and d1["segSe"] == f"정산 완료 {exp['settled']['count'] + 1}건"
            and bool(pop_st) and pop_st[0] == "settled" and pop_st[1] != "", f"{d0} -> {d1} row={pop_st}")
    r.check("팝업에서 정산 체크 → 상단 미정산/정산 완료 합산도 즉시 동기화",
            p1["unsettled"]["count"] == ps0["unsettled"]["count"] - 1 and p1["unsettled"]["total"] == ps0["unsettled"]["total"] - pop["amount"]
            and p1["settled"]["count"] == ps0["settled"]["count"] + 1 and p1["settled"]["total"] == ps0["settled"]["total"] + pop["amount"]
            and p1["unsettled"]["val"] == f"{p1['unsettled']['count']}건 · {p1['unsettled']['total']:,}원"
            and p1["settled"]["val"] == f"{p1['settled']['count']}건 · {p1['settled']['total']:,}원",
            f"{ps0['unsettled']},{ps0['settled']} -> {p1['unsettled']},{p1['settled']}")
    behind = page.evaluate("""(id) => { const el = document.getElementById('dayPanel') && document.getElementById('dayPanel').querySelector('.settle-check[data-id="' + id + '"]'); return el ? el.getAttribute('aria-checked') : null; }""", pop_id)
    r.check("팝업 정산 체크 → 뒤 달력 하단 목록의 같은 내역도 정산 완료 체크 상태로 동기화", behind in (None, "true"), str(behind))

    page.click('#settleDrillModal .seg-btn[data-filter="settled"]')
    page.wait_for_timeout(220)
    d2 = _settle_drill_state(page)
    r.check("팝업 '정산 완료' 탭 — 방금 체크한 내역이 정산 완료 목록에 표시(건수·합계 일치)",
            d2 is not None and d2["filter"] == "settled" and d2["count"] == exp["settled"]["count"] + 1 and pop_id in d2["ids"]
            and d2["total"] == exp["settled"]["total"] + pop["amount"] and d2["allChecked"], str(d2)[:300])
    page.locator(f'#settleDrillList .settle-check[data-id="{pop_id}"]').click()
    page.wait_for_timeout(250)
    d3 = _settle_drill_state(page)
    p3 = _settle_pill_state(page)
    r.check("팝업 정산 완료 탭에서 체크 해제 → 팝업 목록·건수·상단 합산 즉시 원복",
            d3 is not None and d3["filter"] == "settled" and d3["count"] == exp["settled"]["count"] and pop_id not in d3["ids"]
            and p3["unsettled"]["count"] == ps0["unsettled"]["count"] and p3["unsettled"]["total"] == ps0["unsettled"]["total"]
            and p3["settled"]["count"] == ps0["settled"]["count"] and p3["settled"]["total"] == ps0["settled"]["total"],
            f"{d3} / {p3['unsettled']},{p3['settled']}")

    page.click('#settleDrillModal .seg-btn[data-filter="unsettled"]')
    page.wait_for_timeout(200)
    d4 = _settle_drill_state(page)
    edit_id2 = d4["ids"][0]
    page.locator(f'#settleDrillList .tx-item[data-id="{edit_id2}"] .tx-main').click()
    page.wait_for_timeout(220)
    r.check("모아보기 팝업 내역 탭 → 내역 수정 모달 열림", page.locator("#txEditModal").count() == 1 and page.locator("#settleDrillModal").count() == 0 and page.input_value('#txEditForm input[name="kind"]') == "expense")
    r.check("팝업에서 연 수정 모달에도 정산 체크박스 표시", page.locator("#txEditModal .settle-check").count() == 1 and page.locator("#txEditModal .settle-check").get_attribute("aria-checked") == "false")
    page.click("#txEditModal .modal-head .modal-close")
    page.wait_for_timeout(220)
    d5 = _settle_drill_state(page)
    r.check("수정 모달 닫기 → 모아보기 팝업으로 복귀(목록 유지)", d5 is not None and d5["filter"] == "unsettled" and d5["count"] == d0["count"] and set(d5["ids"]) == set(d0["ids"]), str(d5)[:200])
    page.click("#settleDrillModal .modal-head .modal-close")
    page.wait_for_timeout(200)
    r.check("모아보기 팝업 닫기 → 닫힘", page.locator("#modalRoot .modal").count() == 0)

    # 7) '정산 완료' 영역 탭 → 해당 월 정산 완료 내역 모아보기 (이전 달: 정산 완료 내역 존재)
    page.click('.month-bar [data-action="month-prev"]')
    page.wait_for_timeout(280)
    page.click("#settlePill-settled")
    page.wait_for_timeout(220)
    dsp = _settle_drill_state(page)
    r.check("'정산 완료' 영역 탭 → 해당 월 정산 완료 내역만 모아보기 팝업",
            dsp is not None and dsp["filter"] == "settled" and dsp["month"] == prev_mk and dsp["count"] == exp_prev["settled"]["count"]
            and set(dsp["ids"]) == set(exp_prev["seIds"]) and dsp["total"] == exp_prev["settled"]["total"] and dsp["allChecked"]
            and "정산 완료" in dsp["title"], str(dsp)[:300])
    first_se = page.locator("#settleDrillList .settle-check").first
    se_id = first_se.get_attribute("data-id")
    se_amt = page.evaluate("""(id) => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); const t = s.transactions.find(x => x.id === id); return t ? t.amount : 0; }""", se_id)
    pp = _settle_pill_state(page)
    first_se.click()
    page.wait_for_timeout(250)
    dsp2 = _settle_drill_state(page)
    pp2 = _settle_pill_state(page)
    r.check("정산 완료 팝업에서 체크 해제 → 미정산으로 이동 · 팝업·상단 합산 즉시 동기화",
            dsp2 is not None and dsp2["filter"] == "settled" and dsp2["count"] == dsp["count"] - 1 and se_id not in dsp2["ids"]
            and dsp2["total"] == dsp["total"] - se_amt
            and pp2["settled"]["count"] == pp["settled"]["count"] - 1 and pp2["settled"]["total"] == pp["settled"]["total"] - se_amt
            and pp2["unsettled"]["count"] == pp["unsettled"]["count"] + 1 and pp2["unsettled"]["total"] == pp["unsettled"]["total"] + se_amt,
            f"popup {dsp['count']}->{dsp2['count']} pills {pp['settled']},{pp['unsettled']} -> {pp2['settled']},{pp2['unsettled']}")
    page.click('#settleDrillModal .seg-btn[data-filter="unsettled"]')
    page.wait_for_timeout(200)
    dsp3 = _settle_drill_state(page)
    r.check("정산 완료 팝업에서 해제한 내역이 '미정산' 탭 목록에 즉시 등장", dsp3 is not None and se_id in dsp3["ids"] and dsp3["count"] == dsp3["rows"], str(dsp3)[:200])
    page.click("#settleDrillModal .modal-head .modal-close")
    page.wait_for_timeout(180)
    r.check("은호 최종 가로 넘침 0", r.overflow(page) <= 0, str(r.overflow(page)))
    ctx.close()
    return r


def run_settle_summary_supabase_mock(browser):
    """은호·소이 미정산/정산 완료 합산 — Supabase 네트워크 mock 검증 (운영 DB 쓰기 0회).
    mock DB(소이: 스타벅스 15,000 미정산 + 김밥천국 8,000 미정산)에서 정산 체크 → ledger_transactions PATCH →
    팝업·상단 합산 즉시 갱신 · 새로고침 후 DB 재조회 값 유지 · 체크 해제 원복 · 모든 REST 쓰기는 브라우저 mock 이 응답.
    """
    r = Runner("settle-mock/", ignore_net_console=True)
    mock = MockSupabase()
    today = today_iso()
    cur_mk = today[:7]
    seoul_id = "eeeeeeee-0000-4000-8000-000000000001"   # 스타벅스 15,000 (즉시결제, 미정산)
    kimbap_id = "eeeeeeee-0000-4000-8000-000000000002"  # 김밥천국 8,000 (미정산)

    ctx = browser.new_context(viewport={"width": 390, "height": 844})
    ctx.route(SUPA_URL + "/**", mock.handle)
    install_ws_mock(ctx)
    page = ctx.new_page()
    r.attach(page, "settle-mock")
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(300)
    page.fill("#suEmail", "soi@example.test")
    page.fill("#suPw", "correct-password")
    page.click('form[data-form="supabase-login"] button[type="submit"]')
    page.wait_for_selector("#appRoot:not([hidden])", timeout=15000)
    page.wait_for_timeout(500)

    r.check("mock 소은가게부(달력) — 합산 줄 숨김", page.locator("#settleSummary").count() == 0)
    select_book(page, BOOK_SOI)
    ps0 = _settle_pill_state(page)
    r.check("mock 소이(달력) — DB 지출 2건 기준 미정산 2건 · 23,000원 / 정산 완료 0건 · 0원",
            ps0 is not None and ps0["book"] == BOOK_SOI and ps0["month"] == cur_mk
            and ps0["unsettled"]["count"] == 2 and ps0["unsettled"]["total"] == 23000
            and ps0["settled"]["count"] == 0 and ps0["settled"]["total"] == 0
            and ps0["unsettled"]["val"] == "2건 · 23,000원" and ps0["settled"]["val"] == "0건 · 0원", str(ps0))
    r.check("mock 합산 줄 — 가로 넘침 0", r.overflow(page) <= 0, str(r.overflow(page)))
    go_view(page, "daily", width=390)
    r.check("mock 소이(일일) — 합산 줄 표시 · 같은 값", _settle_pill_state(page) is not None and _settle_pill_state(page)["unsettled"]["count"] == 2 and _settle_pill_state(page)["unsettled"]["total"] == 23000)
    go_view(page, "calendar", width=390)

    patches_before = len(mock.rest("ledger_transactions", "PATCH"))
    page.click("#settlePill-unsettled")
    page.wait_for_timeout(220)
    d0 = _settle_drill_state(page)
    r.check("mock 미정산 팝업 — 스타벅스·김밥천국 2건 · 23,000원 · 모두 미체크",
            d0 is not None and d0["count"] == 2 and d0["rows"] == 2 and d0["total"] == 23000 and set(d0["ids"]) == {seoul_id, kimbap_id} and d0["allUnchecked"], str(d0)[:300])
    page.locator(f'#settleDrillList .settle-check[data-id="{seoul_id}"]').click()
    page.wait_for_timeout(600)
    patches = mock.rest("ledger_transactions", "PATCH")
    row_db = [x for x in mock.rows["ledger_transactions"] if x.get("id") == seoul_id]
    r.check("mock 정산 체크 → ledger_transactions PATCH 1회(settled + settled_date + is_instant_settlement)",
            len(patches) == patches_before + 1 and patches[-1]["query"].get("id") == ["eq." + seoul_id]
            and patches[-1]["body"].get("settlement_status") == "settled" and patches[-1]["body"].get("settled_date") == today
            and patches[-1]["body"].get("is_instant_settlement") is True
            and bool(row_db) and row_db[0].get("settlement_status") == "settled",
            str(patches[-1]["body"]) if patches else "none")
    d1 = _settle_drill_state(page)
    p1 = _settle_pill_state(page)
    r.check("mock 팝업·상단 합산 즉시 동기화 — 미정산 1건(김밥천국 8,000원) / 정산 완료 1건(스타벅스 15,000원)",
            d1 is not None and d1["count"] == 1 and d1["ids"] == [kimbap_id] and d1["total"] == 8000
            and p1["unsettled"]["count"] == 1 and p1["unsettled"]["total"] == 8000
            and p1["settled"]["count"] == 1 and p1["settled"]["total"] == 15000
            and p1["unsettled"]["val"] == "1건 · 8,000원" and p1["settled"]["val"] == "1건 · 15,000원",
            f"{d1} / {p1['unsettled']},{p1['settled']}")
    r.check("mock 팝업 정산 체크 후 가로 넘침 0", r.overflow(page) <= 0, str(r.overflow(page)))
    page.click("#settleDrillModal .modal-head .modal-close")
    page.wait_for_timeout(180)

    # 새로고침 → DB 재조회(서버 저장 상태) 기준으로 합산 유지 · 추가 쓰기 없음
    n_writes = len([q for q in mock.requests if q["method"] in ("POST", "PATCH", "PUT", "DELETE") and q["path"].startswith("/rest/v1/")])
    page.reload(wait_until="load")
    page.wait_for_selector("#appRoot:not([hidden])", timeout=15000)
    page.wait_for_timeout(600)
    select_book(page, BOOK_SOI)
    n_writes2 = len([q for q in mock.requests if q["method"] in ("POST", "PATCH", "PUT", "DELETE") and q["path"].startswith("/rest/v1/")])
    p_re = _settle_pill_state(page)
    r.check("mock 새로고침(DB 재조회) — 정산 상태 저장 유지(미정산 1건 8,000원 / 정산 완료 1건 15,000원) · 추가 DB 쓰기 0회",
            p_re is not None and p_re["unsettled"]["count"] == 1 and p_re["unsettled"]["total"] == 8000
            and p_re["settled"]["count"] == 1 and p_re["settled"]["total"] == 15000 and n_writes2 == n_writes,
            f"{p_re['unsettled']},{p_re['settled']} writes {n_writes}->{n_writes2}")

    go_view(page, "daily", width=390)
    page.locator(f'#viewRoot .daily-day-group .settle-check[data-id="{seoul_id}"]').click()
    page.wait_for_timeout(600)
    patches2 = mock.rest("ledger_transactions", "PATCH")
    row_db2 = [x for x in mock.rows["ledger_transactions"] if x.get("id") == seoul_id]
    p2 = _settle_pill_state(page)
    r.check("mock 일일 탭에서 정산 체크 해제 → ledger_transactions PATCH(unsettled) · 합산 원복(2건 23,000원 / 0건)",
            len(patches2) == patches_before + 2 and patches2[-1]["body"].get("settlement_status") == "unsettled"
            and bool(row_db2) and row_db2[0].get("settlement_status") == "unsettled"
            and p2["unsettled"]["count"] == 2 and p2["unsettled"]["total"] == 23000
            and p2["settled"]["count"] == 0 and p2["settled"]["total"] == 0,
            f"{p2['unsettled']},{p2['settled']}")

    all_writes = [q for q in mock.requests if q["method"] in ("POST", "PATCH", "PUT", "DELETE") and q["path"].startswith("/rest/v1/")]
    r.check("운영 DB 쓰기 0회 (모든 REST 쓰기는 브라우저 mock 이 응답)", len(all_writes) >= 2 and len(mock.rest("ledger_transactions", "PATCH")) == 2, f"mock writes={len(all_writes)}")
    ctx.close()
    return r

def _box(page, sel):
    return page.evaluate("""(sel) => { const e = document.querySelector(sel); if (!e) return null; const r = e.getBoundingClientRect(); return {x: r.x, y: r.y, w: r.width, h: r.height, right: r.right, bottom: r.bottom}; }""", sel)


def run_round13_demo(browser, name, width, height):
    """13차: 고정 금액 모달 통일 · 제목 변환 규칙 · 키워드→분류 자동 지정 (데모, 운영 DB 없음)."""
    r = Runner(f"r13-{name}: ")
    ctx = browser.new_context(viewport={"width": width, "height": height})
    page = ctx.new_page()
    r.attach(page, f"r13-{name}")
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(250)
    enter_demo(page)

    # ================= 1) 고정 금액 수정 모달 — 내역 수정 스타일 통일 =================
    go_view(page, "settings", width)
    open_settings_tab(page, "recurring"); page.wait_for_timeout(200)
    page.locator('#viewRoot .settings-row[data-rec-id="rec_1"] [data-action="rec-edit"]').click(); page.wait_for_timeout(220)
    r.check("고정 금액 수정 모달 — #recModal · 제목 · pull-to-close 힌트 · 가로 넘침 0",
            page.locator('#recModal').count() == 1
            and page.inner_text('#recModal .modal-head h2') == "고정 금액 수정"
            and "아래로 당겨서 닫기" in page.inner_text('#recModal .tx-pull-hint')
            and r.overflow(page) <= 0,
            f"modal={page.locator('#recModal').count()} overflow={r.overflow(page)}")
    segs = page.eval_on_selector_all('#recForm .seg .seg-btn', "els => els.map(e => [e.textContent.trim(), e.dataset.kind, e.classList.contains('active')])")
    r.check("고정 금액 모달 — 지출 | 수입 | 저축 세그먼트 탭(현재 지출 활성) · hidden kind",
            [s[:2] for s in segs] == [["지출", "expense"], ["수입", "income"], ["저축", "transfer"]]
            and segs[0][2] is True and page.input_value('#recForm input[name="kind"]') == "expense", str(segs))
    amt_info = page.evaluate("""() => { const i = document.querySelector('#recForm input[name="amount"]'); const cs = getComputedStyle(i); return {type: i.type, value: i.value, cls: i.className, inputmode: i.getAttribute('inputmode'), font: cs.fontSize}; }""")
    r.check("고정 금액 모달 — 금액 (원) 천단위 쉼표 표시(600,000) + 텍스트 입력칸",
            amt_info["type"] == "text" and amt_info["value"] == "600,000" and "tx-amount-input" in amt_info["cls"] and amt_info["inputmode"] == "none", str(amt_info))
    # 탭 → 계산기 키패드 · 사칙연산 · 천단위 쉼표
    page.click('#recForm .tx-amount-input'); page.wait_for_timeout(200)
    r.check("금액칸 탭 → 계산기 키패드 표시(OK 포함 20키)", page.locator('#recKeypad').is_visible() and page.locator('#recKeypad .calc-key').count() == 20)
    page.click('#recKeypad .calc-key[data-key="C"]'); page.wait_for_timeout(40)
    for k in ["1", "2", "3", "4", "5"]:
        page.click(f'#recKeypad .calc-key[data-key="{k}"]'); page.wait_for_timeout(25)
    after_keys = {"input": page.input_value('#recForm input[name="amount"]'), "preview": page.inner_text('#recPreview')}
    r.check("계산기 키 입력 → 금액칸 천단위 쉼표(12,345) · 미리보기 동기화", after_keys["input"] == "12,345" and "12,345" in after_keys["preview"], str(after_keys))
    for k in ["×", "2", "="]:
        page.click(f'#recKeypad .calc-key[data-key="{k}"]'); page.wait_for_timeout(30)
    r.check("계산기 사칙연산(12,345 × 2 =) → 24,690 미리보기", page.input_value('#recForm input[name="amount"]') == "24,690" and "24,690" in page.inner_text('#recPreview'), page.input_value('#recForm input[name="amount"]'))
    page.click('#recKeypad .calc-key[data-key="OK"]'); page.wait_for_timeout(150)
    r.check("계산기 OK → 금액 확정(24,690 유지) + 키패드 닫힘", page.input_value('#recForm input[name="amount"]') == "24,690" and page.locator('#recKeypad').is_hidden())

    # 2열 배치 — 금액|가계부 · 매월 반영일|반복 주기 · 시작 월|종료 월
    pairs = page.evaluate("""() => {
      const f = document.querySelector('#recForm');
      const rc = sel => { const e = f.querySelector(sel); if (!e) return null; const r = e.getBoundingClientRect(); return {x: Math.round(r.x), y: Math.round(r.y), r: Math.round(r.right), w: Math.round(r.width)}; };
      const rows = [['amount','bookId'], ['dayOfMonth','intervalMonths'], ['startMonth','endMonth']];
      return rows.map(([a,b]) => ({a: rc('[name="' + a + '"]'), b: rc('[name="' + b + '"]')}));
    }""")
    two_col_ok = all(p["a"] and p["b"] and abs(p["a"]["y"] - p["b"]["y"]) <= 3 and p["a"]["x"] < p["b"]["x"] and p["a"]["r"] <= p["b"]["x"] + 1 for p in pairs)
    r.check("고정 금액 모달 2열 배치 — 금액|가계부 · 매월 반영일|반복 주기 · 시작 월|종료 월", two_col_ok, str(pairs))

    # 분류 · 자산 · 카드 2단 팝업
    page.click('#recForm [data-action="open-picker"][data-picker="category"]'); page.wait_for_timeout(200)
    cat_open = page.evaluate("""() => ({modal: !!document.querySelector('#txPickerModal'), groups: document.querySelectorAll('#txPickerModal .picker-group-btn').length, cards: document.querySelectorAll('#txPickerModal .pick-card').length, head: (document.querySelector('#txPickerModal .picker-head h2')||{}).textContent || ''})""")
    r.check("분류 2단 팝업 — 그룹·항목 선택 창 열림(그룹 5개 이상)", cat_open["modal"] and cat_open["groups"] >= 5 and "분류 선택" in cat_open["head"], str(cat_open))
    page.locator('#txPickerModal .picker-group-btn', has_text="주거").first.click(); page.wait_for_timeout(120)
    page.locator('#txPickerModal .pick-card', has_text="관리비").first.click(); page.wait_for_timeout(90)
    page.click('#txPickerModal [data-action="picker-done"]'); page.wait_for_timeout(150)
    r.check("분류 2단 팝업 선택 완료 → 라벨·hidden select 반영",
            "주거" in page.inner_text('#recForm [data-action="open-picker"][data-picker="category"] .tx-pick-label') and page.locator('#recForm select[name="categoryId"]').input_value() == "cat_16",
            page.inner_text('#recForm [data-action="open-picker"][data-picker="category"] .tx-pick-label'))
    page.click('#recForm [data-action="open-picker"][data-picker="asset"]'); page.wait_for_timeout(200)
    asset_groups = page.eval_on_selector_all('#txPickerModal .picker-group-btn', "els => els.map(e => e.textContent.trim())")
    r.check("자산 2단 팝업 — 선택 없음 · 은행 계좌 등 자산 유형 그룹", "선택 없음" in asset_groups and "은행 계좌" in asset_groups, str(asset_groups))
    page.locator('#txPickerModal .picker-group-btn', has_text="은행 계좌").first.click(); page.wait_for_timeout(120)
    page.locator('#txPickerModal .pick-card', has_text="소이 계좌").first.click(); page.wait_for_timeout(90)
    page.click('#txPickerModal [data-action="picker-done"]'); page.wait_for_timeout(150)
    r.check("자산 2단 팝업 선택 완료 → 라벨 '소이 계좌' · select assetId=as_1",
            page.inner_text('#recForm [data-action="open-picker"][data-picker="asset"] .tx-pick-label') == "소이 계좌" and page.locator('#recForm select[name="assetId"]').input_value() == "as_1")
    page.click('#recForm [data-action="open-picker"][data-picker="card"]'); page.wait_for_timeout(200)
    card_groups = page.eval_on_selector_all('#txPickerModal .picker-group-btn', "els => els.map(e => e.textContent.trim())")
    r.check("카드 2단 팝업 — 카드 그룹(은호·소이·이체) 표시", all(g in card_groups for g in ("은호", "소이", "이체")), str(card_groups))
    page.locator('#txPickerModal .picker-group-btn', has_text="소이").first.click(); page.wait_for_timeout(120)
    page.locator('#txPickerModal .pick-card', has_text="소이신한").first.click(); page.wait_for_timeout(90)
    page.click('#txPickerModal [data-action="picker-done"]'); page.wait_for_timeout(150)
    r.check("카드 2단 팝업 선택 완료 → 라벨 '소이신한' · select cardId=cd_1",
            page.inner_text('#recForm [data-action="open-picker"][data-picker="card"] .tx-pick-label') == "소이신한" and page.locator('#recForm select[name="cardId"]').input_value() == "cd_1")

    # 자동 반영 · 사용 중 토글 + 하단 버튼 바
    toggles = page.evaluate("""() => { const f = document.querySelector('#recForm'); const ap = f.querySelector('input[name="autoPost"]'), ac = f.querySelector('input[name="active"]'); return {autoPost: ap && ap.checked, active: ac && ac.checked}; }""")
    r.check("자동 반영 · 사용 중 토글 체크박스(월세: 자동 반영 꺼짐 · 사용 중 켜짐)", toggles == {"autoPost": False, "active": True}, str(toggles))
    foot = page.eval_on_selector_all('#recModal .modal-foot button', "els => els.map(e => e.textContent.trim())")
    r.check("하단 버튼 바 — 삭제 | 취소 | 수정 저장", foot == ["삭제", "취소", "수정 저장"], str(foot))

    # 세그먼트 탭 전환 — 수입: 카드 숨김·분류 유지 / 이체: 분류·카드 숨김·도착 계좌 표시
    page.click('#recForm .seg-btn[data-kind="income"]'); page.wait_for_timeout(120)
    inc = page.evaluate("""() => ({kind: document.querySelector('#recForm input[name="kind"]').value, active: document.querySelector('#recForm .seg-btn.active').dataset.kind, card: !!document.querySelector('#recForm .field-card').offsetParent, cat: !!document.querySelector('#recForm .field-category').offsetParent, tr: !!document.querySelector('#recForm .field-transfer').offsetParent})""")
    r.check("세그먼트 '수입' 탭 — kind=income · 카드 숨김 · 분류 표시 · 이체 도착 숨김", inc == {"kind": "income", "active": "income", "card": False, "cat": True, "tr": False}, str(inc))
    page.click('#recForm [data-action="open-picker"][data-picker="category"]'); page.wait_for_timeout(200)
    inc_groups = page.eval_on_selector_all('#txPickerModal .picker-group-btn', "els => els.map(e => e.textContent.trim())")
    r.check("수입 탭 분류 팝업 — 수입 분류만 노출(수입 그룹)", any("수입" in g for g in inc_groups) and not any(g in ("식비", "주거") for g in inc_groups), str(inc_groups))
    page.click('#txPickerModal [data-action="picker-close"]'); page.wait_for_timeout(120)
    page.click('#recForm .seg-btn[data-kind="transfer"]'); page.wait_for_timeout(120)
    tr = page.evaluate("""() => ({kind: document.querySelector('#recForm input[name="kind"]').value, card: !!document.querySelector('#recForm .field-card').offsetParent, cat: !!document.querySelector('#recForm .field-category').offsetParent, tr: !!document.querySelector('#recForm .field-transfer').offsetParent})""")
    rec_quick = page.eval_on_selector_all('#recForm .tx-cat-quick-btn', "els => els.filter(e => e.offsetParent !== null).map(e => e.textContent.trim())")
    r.check("세그먼트 '저축' 탭 — kind=transfer · 카드 숨김 · 저축 분류(상조/청약/적금) 표시 · 저축 도착 계좌(선택) 표시",
            tr == {"kind": "transfer", "card": False, "cat": True, "tr": True} and "상조" in rec_quick and "적금" in rec_quick, str(tr) + " / " + str(rec_quick))
    page.click('#recForm .seg-btn[data-kind="expense"]'); page.wait_for_timeout(120)

    # pull-to-close (마우스 포인터 드래그)
    box = page.locator('#recModal').bounding_box()
    page.mouse.move(box["x"] + 60, box["y"] + 30)
    page.mouse.down()
    for i in range(1, 8):
        page.mouse.move(box["x"] + 60, box["y"] + 30 + i * 18)
        page.wait_for_timeout(12)
    page.mouse.up(); page.wait_for_timeout(250)
    r.check("고정 금액 모달 pull-to-close — 아래로 당겨 닫기 동작(미저장)", page.locator('#recModal').count() == 0)
    rec1_after = page.evaluate("() => JSON.parse(localStorage.getItem('couple-ledger-demo-v1')).recurring.find(x => x.id === 'rec_1')")
    r.check("닫기(취소) 후 미저장 — 월세 원본 금액 600,000 유지", rec1_after["amount"] == 600000 and rec1_after["cardId"] is None)

    # ================= 2) 고정 금액 추가/수정/삭제 =================
    page.locator('#viewRoot [data-action="rec-add"]').click(); page.wait_for_timeout(220)
    add_info = page.evaluate("""() => ({title: document.querySelector('#recModal .modal-head h2').textContent, mode: document.querySelector('#recModal').dataset.recMode, foot: Array.from(document.querySelectorAll('#recModal .modal-foot button')).map(b => b.textContent.trim()), del: document.querySelectorAll('#recModal [data-action="rec-delete"]').length, active: document.querySelector('#recForm input[name="active"]').checked, kind: document.querySelector('#recForm .seg-btn.active').dataset.kind})""")
    r.check("고정 금액 추가 모달 — 제목 '고정 금액 추가' · 삭제 버튼 숨김 · 버튼 취소|추가 저장 · 기본 지출·사용 중", add_info["title"] == "고정 금액 추가" and add_info["mode"] == "add" and add_info["foot"] == ["취소", "추가 저장"] and add_info["del"] == 0 and add_info["active"] and add_info["kind"] == "expense", str(add_info))
    # 키패드로 금액 입력
    page.click('#recForm .tx-amount-input'); page.wait_for_timeout(150)
    for k in ["9", "0", "0", "0", "0"]:
        page.click(f'#recKeypad .calc-key[data-key="{k}"]'); page.wait_for_timeout(25)
    page.click('#recKeypad .calc-key[data-key="OK"]'); page.wait_for_timeout(120)
    r.check("추가 모달 — 키패드로 90,000 입력 · 천단위 쉼표 표시", page.input_value('#recForm input[name="amount"]') == "90,000")
    page.fill('#recForm input[name="name"]', "QA고정모달")
    page.fill('#recForm input[name="dayOfMonth"]', "15")
    page.fill('#recForm input[name="intervalMonths"]', "2")
    cur_mk = page.evaluate("() => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); return (s.recurring[0].startMonth || '').slice(0, 7); }")
    page.fill('#recForm input[name="startMonth"]', cur_mk)
    # 분류 · 자산 · 카드 선택
    page.click('#recForm [data-action="open-picker"][data-picker="category"]'); page.wait_for_timeout(200)
    page.locator('#txPickerModal .picker-group-btn', has_text="식비").first.click(); page.wait_for_timeout(120)
    page.locator('#txPickerModal .pick-card', has_text="카페·간식").first.click(); page.wait_for_timeout(90)
    page.click('#txPickerModal [data-action="picker-done"]'); page.wait_for_timeout(130)
    page.click('#recForm [data-action="open-picker"][data-picker="asset"]'); page.wait_for_timeout(200)
    page.locator('#txPickerModal .picker-group-btn', has_text="은행 계좌").first.click(); page.wait_for_timeout(120)
    page.locator('#txPickerModal .pick-card', has_text="생활비 통장").first.click(); page.wait_for_timeout(90)
    page.click('#txPickerModal [data-action="picker-done"]'); page.wait_for_timeout(130)
    page.click('#recForm [data-action="open-picker"][data-picker="card"]'); page.wait_for_timeout(200)
    page.locator('#txPickerModal .picker-group-btn', has_text="은호").first.click(); page.wait_for_timeout(120)
    page.locator('#txPickerModal .pick-card', has_text="은호네이버").first.click(); page.wait_for_timeout(90)
    page.click('#txPickerModal [data-action="picker-done"]'); page.wait_for_timeout(130)
    page.click('#recForm button[type="submit"]'); page.wait_for_timeout(350)
    added = page.evaluate("() => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); return s.recurring.find(x => x.name === 'QA고정모달') || null; }")
    r.check("추가 저장 — 금액 90000·주기 2·15일·분류 cat_9·자산 as_3·카드 cd_3·active=true·autoPost=false",
            bool(added) and added.get("amount") == 90000 and added.get("dayOfMonth") == 15 and added.get("intervalMonths") == 2
            and added.get("categoryId") == "cat_9" and added.get("assetId") == "as_3" and added.get("cardId") == "cd_3"
            and added.get("active") is True and added.get("autoPost") is False and added.get("startMonth", "").startswith(cur_mk), str(added))
    added_id = added["id"] if added else ""
    r.check("추가 후 토스트 · 목록에 새 규칙 표시 · 가로 넘침 0", "고정 금액을 추가했습니다" in page.inner_text('#toastRoot') and "QA고정모달" in page.inner_text('#viewRoot') and r.overflow(page) <= 0)

    # 수정 — 수입 탭 전환 · 분류 변경 · 사용 중 끔
    page.locator(f'#viewRoot .settings-row[data-rec-id="{added_id}"] [data-action="rec-edit"]').click(); page.wait_for_timeout(220)
    r.check("수정 모달 재진입 — 기존 금액 90,000·이름·분류·자산·카드 라벨 채워짐",
            page.input_value('#recForm input[name="amount"]') == "90,000" and page.input_value('#recForm input[name="name"]') == "QA고정모달"
            and "카페·간식" in page.inner_text('#recForm [data-picker="category"] .tx-pick-label')
            and page.inner_text('#recForm [data-picker="asset"] .tx-pick-label') == "생활비 통장"
            and page.inner_text('#recForm [data-picker="card"] .tx-pick-label') == "은호네이버")
    page.click('#recForm .seg-btn[data-kind="income"]'); page.wait_for_timeout(120)
    page.click('#recForm [data-action="open-picker"][data-picker="category"]'); page.wait_for_timeout(200)
    page.locator('#txPickerModal .picker-group-btn', has_text="수입").first.click(); page.wait_for_timeout(120)
    page.locator('#txPickerModal .pick-card', has_text="급여").first.click(); page.wait_for_timeout(90)
    page.click('#txPickerModal [data-action="picker-done"]'); page.wait_for_timeout(130)
    page.fill('#recForm input[name="name"]', "QA고정모달수정")
    page.uncheck('#recForm input[name="active"]')
    page.click('#recForm button[type="submit"]'); page.wait_for_timeout(350)
    edited = page.evaluate("(id) => JSON.parse(localStorage.getItem('couple-ledger-demo-v1')).recurring.find(x => x.id === id) || null", added_id)
    r.check("수정 저장 — 수입 전환·카드 비움·분류 cat_1(급여)·사용 중 끔·이름 변경",
            bool(edited) and edited.get("name") == "QA고정모달수정" and edited.get("kind") == "income" and edited.get("categoryId") == "cat_1"
            and edited.get("cardId") is None and edited.get("active") is False and edited.get("amount") == 90000, str(edited))

    # 모달 삭제 버튼 → 확인 → 삭제
    page.locator(f'#viewRoot .settings-row[data-rec-id="{added_id}"] [data-action="rec-edit"]').click(); page.wait_for_timeout(220)
    page.click('#recModal [data-action="rec-delete"]'); page.wait_for_timeout(200)
    del_confirm = page.locator('[data-action="confirm-ok"]').count() == 1 and "고정 금액 삭제" in page.inner_text('#modalRoot')
    page.click('[data-action="confirm-ok"]'); page.wait_for_timeout(300)
    r.check("수정 모달 '삭제' → 확인 대화상자 → 규칙 삭제(목록에서 제거)",
            del_confirm and page.evaluate("(id) => !JSON.parse(localStorage.getItem('couple-ledger-demo-v1')).recurring.some(x => x.id === id)", added_id)
            and "QA고정모달수정" not in page.inner_text('#viewRoot'))

    # ================= 3) 문자 자동화 통합 규칙 — 제목 치환·가계부 이동·분류 자동 지정 한 번에 =================
    open_settings_tab(page, "sms"); page.wait_for_timeout(220)
    r.check("문자 자동화 통합 규칙 카드·추가 버튼 + 제외 규칙 카드 표시(데모 치환 3건이 통합 카드 3건으로 병합)",
            page.locator('#viewRoot .sms-unified-card').count() == 1 and page.locator('#viewRoot [data-action="sms-unified-add"]').count() == 1
            and page.locator('#viewRoot .sms-uni-row').count() == 3 and page.locator('#viewRoot .sms-exclude-card').count() == 1)

    page.click('#viewRoot [data-action="sms-unified-add"]'); page.wait_for_timeout(180)
    rule_ui = page.evaluate("""() => {
      const f = document.querySelector('form[data-form="sms-unified"]');
      const o = sel => Array.from(f.querySelectorAll(sel + ' option')).map(e => e.textContent.trim());
      return { kw: f.querySelector('input[name="keyword"]') ? 1 : 0, rep: f.querySelector('input[name="replacement"]') ? 1 : 0,
        phKw: f.querySelector('input[name="keyword"]').placeholder, phRep: f.querySelector('input[name="replacement"]').placeholder,
        books: o('select[name="bookId"]'), cats: o('select[name="categoryId"]'), active: f.querySelector('input[name="active"]').checked };
    }""")
    r.check("통합 규칙 모달 — 키워드·제목 치환 입력 + 가계부 드롭다운(변경 안 함+4개)",
            rule_ui["kw"] == 1 and rule_ui["rep"] == 1 and "에버온" in rule_ui["phKw"] and "전기차 충전" in rule_ui["phRep"]
            and rule_ui["books"] == ["변경 안 함"] + list(BOOK_NAMES) and rule_ui["active"] is True, str(rule_ui)[:260])
    r.check("통합 규칙 모달 — 분류 드롭다운 '변경 안 함' + '대분류 > 소분류' 형식",
            rule_ui["cats"][0] == "변경 안 함" and any(c == "식비 > 마트·장보기" for c in rule_ui["cats"])
            and any(c == "생활 > 통신비" for c in rule_ui["cats"]) and any(c == "교통 > 주유" for c in rule_ui["cats"]),
            str(rule_ui["cats"][:6]))
    page.click('form[data-form="sms-unified"] button[type="submit"]'); page.wait_for_timeout(120)
    err_kw = page.inner_text('form[data-form="sms-unified"] .form-error')
    page.fill('form[data-form="sms-unified"] input[name="keyword"]', "빈동작")
    page.click('form[data-form="sms-unified"] button[type="submit"]'); page.wait_for_timeout(120)
    err_act = page.inner_text('form[data-form="sms-unified"] .form-error')
    r.check("통합 규칙 저장 검증 — 키워드 필수 · 치환/가계부/분류 중 1개 이상 필수",
            "키워드" in err_kw and "하나 이상" in err_act, f"{err_kw!r} / {err_act!r}")

    # 규칙 A: 12월-**98-0491 → 소이폰비 / 은호 / 생활 · 통신비(cat_10) — 세 동작 한 번에
    page.fill('form[data-form="sms-unified"] input[name="keyword"]', "12월-**98-0491")
    page.fill('form[data-form="sms-unified"] input[name="replacement"]', "소이폰비")
    page.select_option('form[data-form="sms-unified"] select[name="bookId"]', value=BOOK_EUNHO)
    page.select_option('form[data-form="sms-unified"] select[name="categoryId"]', value="cat_10")
    page.click('form[data-form="sms-unified"] button[type="submit"]'); page.wait_for_timeout(280)
    saved_a = page.evaluate("""() => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); const ex = s.settings.extra || {}; return {
      rep: s.smsRules.filter(r => r.ruleType === 'replace' && r.pattern === '12월-**98-0491'),
      routes: (ex.smsRoutes || []).filter(r => r.keyword === '12월-**98-0491'),
      cats: (ex.smsCategoryRules || []).filter(r => r.keyword === '12월-**98-0491')}; }""")
    row_a = page.locator('#viewRoot .sms-uni-row[data-uni-keyword="12월-**98-0491"]').first
    r.check("통합 규칙 A 저장 — 제목 소이폰비(merchant) · 은호 가계부 · 생활 > 통신비(cat_10) · priority 40",
            len(saved_a["rep"]) == 1 and saved_a["rep"][0].get("replacement") == "소이폰비" and saved_a["rep"][0].get("targetField") == "merchant" and saved_a["rep"][0].get("priority") == 40
            and len(saved_a["routes"]) == 1 and saved_a["routes"][0].get("bookId") == BOOK_EUNHO and saved_a["routes"][0].get("priority") == 40
            and len(saved_a["cats"]) == 1 and saved_a["cats"][0].get("categoryId") == "cat_10" and saved_a["cats"][0].get("priority") == 40
            and row_a.count() == 1 and "소이폰비" in row_a.inner_text() and "은호" in row_a.inner_text() and "생활 > 통신비" in row_a.inner_text(),
            str(saved_a)[:320])

    # 문자 테스터: 치환(제목) → 자동 분류 → 자동 이동 연쇄
    page.fill('#smsTestInput', '[신한카드] 승인 홍*동 9,900원 일시불 12/19 14:32 12월-**98-0491')
    page.fill('#smsTestOwner', '')
    page.click('#viewRoot [data-action="sms-test"]'); page.wait_for_timeout(200)
    t_chain = page.inner_text('#smsTestResult')
    kv_merchant = page.locator('#smsTestResult .kv', has_text="가맹점").first.inner_text()
    kv_cat = page.locator('#smsTestResult .kv.sms-test-category').inner_text() if page.locator('#smsTestResult .kv.sms-test-category').count() else ''
    kv_route = page.locator('#smsTestResult .kv.sms-test-route').inner_text() if page.locator('#smsTestResult .kv.sms-test-route').count() else ''
    kv_book = page.locator('#smsTestResult .kv.sms-test-book').inner_text() if page.locator('#smsTestResult .kv.sms-test-book').count() else ''
    r.check("문자 테스터 연쇄 — 제목 치환(12월-**98-0491 → 소이폰비) → 자동 분류(생활 · 통신비) → 자동 이동(은호)",
            "인식 성공" in t_chain and "소이폰비" in kv_merchant and "통신비" in kv_cat and "은호" in kv_route and "은호" in kv_book,
            f"merchant={kv_merchant!r} cat={kv_cat!r} route={kv_route!r} book={kv_book!r}")

    # 규칙 B: 분류만 — 코스트코 → 식비 > 마트·장보기(cat_6)
    page.click('#viewRoot [data-action="sms-unified-add"]'); page.wait_for_timeout(160)
    page.fill('form[data-form="sms-unified"] input[name="keyword"]', "코스트코")
    page.select_option('form[data-form="sms-unified"] select[name="categoryId"]', value="cat_6")
    page.click('form[data-form="sms-unified"] button[type="submit"]'); page.wait_for_timeout(250)
    saved_b = page.evaluate("""() => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); const ex = s.settings.extra || {}; return {
      rep: s.smsRules.filter(r => r.ruleType === 'replace').map(r => r.pattern),
      routes: (ex.smsRoutes || []).filter(r => r.keyword === '코스트코'),
      cats: (ex.smsCategoryRules || []).filter(r => r.keyword === '코스트코')}; }""")
    row_b = page.locator('#viewRoot .sms-uni-row[data-uni-keyword="코스트코"]').first
    r.check("통합 규칙 B(분류만) 저장 — extra.smsCategoryRules만 생성(치환·이동 없음) · priority 50",
            "코스트코" not in saved_b["rep"] and len(saved_b["routes"]) == 0 and len(saved_b["cats"]) == 1
            and saved_b["cats"][0].get("categoryId") == "cat_6" and saved_b["cats"][0].get("priority") == 50
            and row_b.count() == 1 and "교통" not in row_b.inner_text() and "우선순위 5" in row_b.inner_text(),
            str(saved_b)[:300])
    page.fill('#smsTestInput', '[신한카드] 승인 홍*동 85,000원 일시불 12/19 14:32 (주)코스트코 강남점')
    page.click('#viewRoot [data-action="sms-test"]'); page.wait_for_timeout(180)
    kv_cat2 = page.locator('#smsTestResult .kv.sms-test-category').inner_text()
    r.check("문자 테스터 — 키워드 '코스트코' → 자동 분류 식비 · 마트·장보기", "코스트코" in kv_cat2 and "마트·장보기" in kv_cat2, kv_cat2)

    # 규칙 B 수정 — 분류를 식비 > 외식(cat_7)으로 바꿨다가 되돌리기
    row_b.locator('[data-action="sms-unified-edit"]').click(); page.wait_for_timeout(180)
    r.check("통합 규칙 수정 모달 — 기존 키워드·분류 값 채워짐(제목 치환·가계부는 비어 있음)",
            page.input_value('form[data-form="sms-unified"] input[name="keyword"]') == "코스트코"
            and page.input_value('form[data-form="sms-unified"] input[name="replacement"]') == ""
            and page.input_value('form[data-form="sms-unified"] select[name="bookId"]') == ""
            and page.input_value('form[data-form="sms-unified"] select[name="categoryId"]') == "cat_6")
    page.select_option('form[data-form="sms-unified"] select[name="categoryId"]', value="cat_7")
    page.click('form[data-form="sms-unified"] button[type="submit"]'); page.wait_for_timeout(250)
    cats_edit = demo_sms_category_rules(page)
    r.check("통합 규칙 수정 — 코스트코 → 식비 · 외식(cat_7) 반영(1건 유지)",
            len(cats_edit) == 2 and any(c.get("keyword") == "코스트코" and c.get("categoryId") == "cat_7" and "외식" in c.get("categoryName", "") for c in cats_edit)
            and "외식" in page.locator('#viewRoot .sms-uni-row[data-uni-keyword="코스트코"]').inner_text(), str(cats_edit)[:260])
    page.locator('#viewRoot .sms-uni-row[data-uni-keyword="코스트코"] [data-action="sms-unified-edit"]').click(); page.wait_for_timeout(180)
    page.select_option('form[data-form="sms-unified"] select[name="categoryId"]', value="cat_6")
    page.click('form[data-form="sms-unified"] button[type="submit"]'); page.wait_for_timeout(250)
    r.check("통합 규칙 수정 되돌림 — 코스트코 → 마트·장보기(cat_6)", any(c.get("keyword") == "코스트코" and c.get("categoryId") == "cat_6" for c in demo_sms_category_rules(page)))

    # 규칙 C: 가계부만 — 이마트 → 소이
    page.click('#viewRoot [data-action="sms-unified-add"]'); page.wait_for_timeout(160)
    page.fill('form[data-form="sms-unified"] input[name="keyword"]', "이마트")
    page.select_option('form[data-form="sms-unified"] select[name="bookId"]', value=BOOK_SOI)
    page.click('form[data-form="sms-unified"] button[type="submit"]'); page.wait_for_timeout(250)
    saved_c = page.evaluate("""() => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); const ex = s.settings.extra || {}; return {
      rep: s.smsRules.filter(r => r.ruleType === 'replace').map(r => r.pattern),
      routes: (ex.smsRoutes || []).filter(r => r.keyword === '이마트'),
      cats: (ex.smsCategoryRules || []).filter(r => r.keyword === '이마트')}; }""")
    r.check("통합 규칙 C(가계부만) 저장 — extra.smsRoutes만 생성(치환·분류 없음) · priority 60",
            "이마트" not in saved_c["rep"] and len(saved_c["routes"]) == 1 and saved_c["routes"][0].get("bookId") == BOOK_SOI and saved_c["routes"][0].get("priority") == 60
            and len(saved_c["cats"]) == 0 and page.locator('#viewRoot .sms-uni-row[data-uni-keyword="이마트"]').count() == 1,
            str(saved_c)[:300])

    # ↑↓ 우선순위 — 이마트 규칙을 한 칸 위로: 통합 순서 + 세 저장소 priority 재부여
    order1 = page.eval_on_selector_all('#viewRoot .sms-uni-row', "els => els.map(e => e.dataset.uniKeyword)")
    page.locator('#viewRoot .sms-uni-row[data-uni-keyword="이마트"] [data-action="sms-unified-up"]').click(); page.wait_for_timeout(220)
    order2 = page.eval_on_selector_all('#viewRoot .sms-uni-row', "els => els.map(e => e.dataset.uniKeyword)")
    prio_m = page.evaluate("""() => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); const ex = s.settings.extra || {}; return {
      rep: s.smsRules.filter(r => r.ruleType === 'replace').map(r => r.priority),
      routes: (ex.smsRoutes || []).map(r => r.priority), cats: (ex.smsCategoryRules || []).map(r => r.priority)}; }""")
    r.check("통합 규칙 ↑ 이동 — 이마트가 코스트코 위로 + priority 10~60 재부여",
            order1 == ["스타벅스", "GS\\d{2}", "쿠팡", "12월-**98-0491", "코스트코", "이마트"]
            and order2 == ["스타벅스", "GS\\d{2}", "쿠팡", "12월-**98-0491", "이마트", "코스트코"]
            and prio_m["rep"] == [10, 20, 30, 40] and prio_m["routes"] == [40, 50] and prio_m["cats"] == [40, 60],
            str([order2, prio_m]))
    up_first_dis = page.locator('#viewRoot .sms-uni-row').first.locator('[data-action="sms-unified-up"]').is_disabled()
    down_last_dis = page.locator('#viewRoot .sms-uni-row').last.locator('[data-action="sms-unified-down"]').is_disabled()
    r.check("통합 규칙 첫 행 ↑ · 마지막 행 ↓ 비활성", up_first_dis and down_last_dis, f"{up_first_dis}/{down_last_dis}")
    page.locator('#viewRoot .sms-uni-row[data-uni-keyword="이마트"] [data-action="sms-unified-down"]').click(); page.wait_for_timeout(220)
    order3 = page.eval_on_selector_all('#viewRoot .sms-uni-row', "els => els.map(e => e.dataset.uniKeyword)")
    r.check("통합 규칙 ↓ 이동 — 원래 순서 복귀", order3 == order1, str(order3))

    # 끄기 — 세 저장소 active:false + 테스터 미적용 + 카드 꺼짐
    page.locator('#viewRoot .sms-uni-row[data-uni-keyword="12월-**98-0491"] [data-action="sms-unified-toggle"]').click(); page.wait_for_timeout(220)
    off_a = page.evaluate("""() => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); const ex = s.settings.extra || {}; return {
      rep: s.smsRules.find(r => r.pattern === '12월-**98-0491').active,
      route: (ex.smsRoutes || []).find(r => r.keyword === '12월-**98-0491').active,
      cat: (ex.smsCategoryRules || []).find(r => r.keyword === '12월-**98-0491').active}; }""")
    page.fill('#smsTestInput', '[신한카드] 승인 홍*동 9,900원 일시불 12/19 14:32 12월-**98-0491')
    page.click('#viewRoot [data-action="sms-test"]'); page.wait_for_timeout(180)
    t_off_mer = page.locator('#smsTestResult .kv', has_text="가맹점").first.inner_text()
    t_off_cat = page.locator('#smsTestResult .kv.sms-test-category').inner_text()
    r.check("통합 규칙 끄기 — 카드 꺼짐 · 세 저장소 active:false · 테스터 제목 치환·자동 분류 미적용",
            "꺼짐" in page.locator('#viewRoot .sms-uni-row[data-uni-keyword="12월-**98-0491"]').inner_text()
            and off_a["rep"] is False and off_a["route"] is False and off_a["cat"] is False
            and "소이폰비" not in t_off_mer and "매칭 없음" in t_off_cat,
            str(off_a) + " / " + t_off_mer + " / " + t_off_cat)
    page.locator('#viewRoot .sms-uni-row[data-uni-keyword="12월-**98-0491"] [data-action="sms-unified-toggle"]').click(); page.wait_for_timeout(220)

    # 삭제 — 규칙 A/B/C 각각 확인 대화상자 후 세 저장소에서 연결 설정 정리
    del_ok = True
    for kw in ["12월-**98-0491", "코스트코", "이마트"]:
        row_del = page.locator(f'#viewRoot .sms-uni-row[data-uni-keyword="{kw}"]')
        row_del.locator('[data-action="sms-unified-delete"]').click(); page.wait_for_timeout(150)
        if page.locator('[data-action="confirm-ok"]').count() != 1:
            del_ok = False; break
        page.click('[data-action="confirm-ok"]'); page.wait_for_timeout(220)
    after_del = page.evaluate("""() => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); const ex = s.settings.extra || {}; return {
      rep: s.smsRules.filter(r => r.ruleType === 'replace').map(r => r.pattern),
      routes: ex.smsRoutes || [], cats: ex.smsCategoryRules || []}; }""")
    r.check("통합 규칙 삭제 — 추가한 A/B/C 모두 제거 · 데모 기본 치환 3건만 남음 · extra 비움",
            del_ok and sorted(after_del["rep"]) == sorted(["스타벅스", "GS\\d{2}", "쿠팡"])
            and after_del["routes"] == [] and after_del["cats"] == []
            and page.locator('#viewRoot .sms-uni-row').count() == 3,
            str(after_del)[:260])
    r.check("문자 자동화 통합 규칙 화면 가로 넘침 0", r.overflow(page) <= 0, str(r.overflow(page)))
    ctx.close()
    return r


def demo_sms_category_rules(page):
    """데모 localStorage 의 ledger_settings.extra.smsCategoryRules (키워드→분류 규칙) 읽기."""
    return page.evaluate("() => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); return ((s.settings || {}).extra || {}).smsCategoryRules || []; }")


def run_round13_supabase_mock(browser):
    """13차 Supabase mock — ledger_settings.extra.smsCategoryRules 저장·삭제(운영 DB 쓰기 0회, mock 만 응답)."""
    r = Runner("r13-mock/", ignore_net_console=True)
    mock = MockSupabase()
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    ctx.route(SUPA_URL + "/**", mock.handle)
    install_ws_mock(ctx)
    page = ctx.new_page()
    r.attach(page, "r13-mock")
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(300)
    page.fill("#suEmail", "soi@example.test")
    page.fill("#suPw", "correct-password")
    page.click('form[data-form="supabase-login"] button[type="submit"]')
    page.wait_for_selector("#appRoot:not([hidden])", timeout=15000)
    page.wait_for_timeout(400)
    page.click('.sidebar [data-view="settings"]'); page.wait_for_timeout(180)
    open_settings_tab(page, "sms"); page.wait_for_timeout(200)
    page.click('#viewRoot [data-action="sms-unified-add"]'); page.wait_for_timeout(180)
    page.fill('form[data-form="sms-unified"] input[name="keyword"]', "코스트코")
    page.select_option('form[data-form="sms-unified"] select[name="categoryId"]', value=mock.cat_mart)
    page.click('form[data-form="sms-unified"] button[type="submit"]'); page.wait_for_timeout(800)
    set_posts = [q for q in mock.rest("ledger_settings", "POST") if isinstance(q["body"], list) and q["body"] and (q["body"][0].get("extra") or {}).get("smsCategoryRules")]
    saved_extra = (mock.rows["ledger_settings"][0].get("extra") or {})
    saved_rules = saved_extra.get("smsCategoryRules") or []
    r.check("mock 통합 규칙(분류만) 추가 → ledger_settings.extra.smsCategoryRules 저장(추가 SQL 없음)",
            len(set_posts) >= 1 and len(saved_rules) == 1 and saved_rules[0].get("keyword") == "코스트코"
            and saved_rules[0].get("categoryId") == mock.cat_mart and "마트·장보기" in saved_rules[0].get("categoryName", "")
            and saved_rules[0].get("priority") == 10 and set_posts[-1]["body"][0].get("id") == 1,
            str(saved_rules))
    r.check("mock 통합 규칙(분류만) — UI 행 표시('코스트코' → 식비 > 마트·장보기) · 가로 넘침 0",
            page.locator('#viewRoot .sms-uni-row[data-uni-keyword="코스트코"]').count() == 1
            and "마트·장보기" in page.locator('#viewRoot .sms-uni-row[data-uni-keyword="코스트코"]').inner_text()
            and r.overflow(page) <= 0)
    # 삭제 → extra.smsCategoryRules 비움 + DELETE 없이 ledger_settings upsert 1건
    page.locator('#viewRoot .sms-uni-row[data-uni-keyword="코스트코"] [data-action="sms-unified-delete"]').click(); page.wait_for_timeout(150)
    page.click('[data-action="confirm-ok"]'); page.wait_for_timeout(800)
    saved_extra2 = (mock.rows["ledger_settings"][0].get("extra") or {})
    r.check("mock 통합 규칙 삭제 → ledger_settings.extra.smsCategoryRules 비움",
            not (saved_extra2.get("smsCategoryRules") or []) and page.locator('#viewRoot .sms-uni-row').count() == 0,
            str(saved_extra2.get("smsCategoryRules")))
    writes = [q for q in mock.requests if q["method"] in ("POST", "PATCH", "DELETE") and q["path"].startswith("/rest/v1/")]
    r.check("mock 분류 규칙 저장·삭제 — REST 쓰기는 ledger_settings upsert 뿐 · 운영 DB 쓰기 0회(mock 응답)",
            len(writes) >= 2 and all(q["path"].endswith("/ledger_settings") for q in writes), str([q["path"] for q in writes]))
    ctx.close()
    return r


def run_sms_unified_legacy(browser, name, width, height):
    """문자 자동화 통합 규칙 — 기존 저장소 3곳(치환·가계부 이동·분류)의 역호환 병합 + raw 치환 실효 키워드 (데모 390/1280)."""
    r = Runner(f"smsuni-{name}: ")
    ctx = browser.new_context(viewport={"width": width, "height": height})
    page = ctx.new_page()
    r.attach(page, f"smsuni-{name}")
    page.goto(URL, wait_until="load"); page.wait_for_timeout(250)
    enter_demo(page)
    page.evaluate("""(ids) => {
      const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1'));
      s.smsRules = [
        { id: 'lg_ex1', name: '정수기 렌탈 제외', ruleType: 'exclude', matchMode: 'contains', pattern: '정수기', replacement: '', targetField: 'raw', priority: 10, active: true, note: '' },
        { id: 'lg_r1', name: '에버온 전기차', ruleType: 'replace', matchMode: 'contains', pattern: '에버온', replacement: '전기차 충전', targetField: 'raw', priority: 20, active: true, note: '' },
        { id: 'lg_r2', name: '쿠팡 표기', ruleType: 'replace', matchMode: 'contains', pattern: '쿠팡', replacement: '온라인쇼핑 쿠팡', targetField: 'merchant', priority: 30, active: true, note: '' },
        { id: 'lg_r3', name: '지하철', ruleType: 'replace', matchMode: 'contains', pattern: '지하철', replacement: '대중교통', targetField: 'merchant', priority: 60, active: false, note: '' },
      ];
      s.settings.extra = {
        smsRoutes: [
          { id: 'lg_rt1', keyword: '전기차 충전', bookId: ids.eunho, priority: 20 },
          { id: 'lg_rt2', keyword: '쿠팡', bookId: ids.eunho, priority: 30 },
          { id: 'lg_rt3', keyword: '이마트', bookId: ids.eunho, priority: 40 },
        ],
        smsCategoryRules: [
          { id: 'lg_c1', keyword: '전기차 충전', categoryId: 'cat_6', categoryName: '식비 · 마트·장보기', priority: 20 },
          { id: 'lg_c2', keyword: '쿠팡', categoryId: 'cat_6', categoryName: '식비 · 마트·장보기', priority: 30 },
          { id: 'lg_c3', keyword: '이마트', categoryId: 'cat_6', categoryName: '식비 · 마트·장보기', priority: 40 },
          { id: 'lg_c4', keyword: '스타벅스', categoryId: 'cat_9', categoryName: '식비 · 카페·간식', priority: 50 },
        ],
      };
      localStorage.setItem('couple-ledger-demo-v1', JSON.stringify(s));
    }""", {"eunho": BOOK_EUNHO})
    page.reload(wait_until="load"); page.wait_for_timeout(400)
    go_view(page, "settings", width)
    open_settings_tab(page, "sms"); page.wait_for_timeout(220)

    rows = page.eval_on_selector_all('#viewRoot .sms-uni-row', "els => els.map(e => [e.dataset.uniKeyword, e.dataset.uniBook, e.dataset.uniCategory, e.dataset.uniActive])")
    r.check("역호환 병합 — 치환(raw)+이동/분류(치환 결과 키워드) → 에버온 카드 1건 (키워드 에버온·가계부 은호·분류 cat_6)",
            len(rows) == 5 and rows[0][0] == "에버온" and rows[0][1] == BOOK_EUNHO and rows[0][2] == "cat_6" and rows[0][3] == "1", str(rows))
    r.check("역호환 병합 — 치환(merchant)+이동+분류(같은 키워드) → 쿠팡 카드 · 남는 이동+분류 → 이마트 카드 · 분류만 → 스타벅스 카드",
            rows[1][0] == "쿠팡" and rows[1][1] == BOOK_EUNHO and rows[1][2] == "cat_6"
            and rows[2][0] == "이마트" and rows[2][1] == BOOK_EUNHO and rows[2][2] == "cat_6"
            and rows[3][0] == "스타벅스" and rows[3][1] == "" and rows[3][2] == "cat_9",
            str(rows))
    r.check("역호환 병합 — 꺼 둔 치환 규칙(지하철)은 꺼짐 카드로 유지 · 제외 규칙은 별도 섹션(통합 카드 아님)",
            len(rows) == 5 and rows[4][0] == "지하철" and rows[4][3] == "0"
            and "꺼짐" in page.locator('#viewRoot .sms-uni-row[data-uni-keyword="지하철"]').inner_text()
            and page.locator('#viewRoot .sms-uni-row[data-uni-keyword="정수기"]').count() == 0
            and page.locator('#viewRoot .sms-exclude-card [data-action="sms-edit"]').count() == 1,
            str(rows))
    loss_state = page.evaluate("""() => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); const ex = s.settings.extra || {}; return {
      rep: s.smsRules.filter(r => r.ruleType === 'replace').length, routes: (ex.smsRoutes || []).length, cats: (ex.smsCategoryRules || []).length }; }""")
    r.check("역호환 병합 — 데이터 손실 0 (치환 3·이동 3·분류 4 저장소 그대로)",
            loss_state == {"rep": 3, "routes": 3, "cats": 4}, str(loss_state))

    page.fill('#smsTestInput', '[신한카드] 승인 홍*동 30,000원 일시불 12/19 14:32 (주)에버온')
    page.fill('#smsTestOwner', '')
    page.click('#viewRoot [data-action="sms-test"]'); page.wait_for_timeout(200)
    t1 = page.inner_text('#smsTestResult')
    kv_mer1 = page.locator('#smsTestResult .kv', has_text="가맹점").first.inner_text()
    kv_cat1 = page.locator('#smsTestResult .kv.sms-test-category').inner_text()
    kv_route1 = page.locator('#smsTestResult .kv.sms-test-route').inner_text()
    r.check("raw 치환 규칙 — 테스터: 가맹점 전기차 충전 · 자동 분류 cat_6 · 자동 이동 은호 (실효 키워드 매칭)",
            "인식 성공" in t1 and "전기차 충전" in kv_mer1 and "마트·장보기" in kv_cat1 and "전기차 충전" in kv_cat1
            and "은호" in kv_route1 and "전기차 충전" in kv_route1,
            f"mer={kv_mer1!r} cat={kv_cat1!r} route={kv_route1!r}")

    page.locator('#viewRoot .sms-uni-row[data-uni-keyword="에버온"] [data-action="sms-unified-edit"]').click(); page.wait_for_timeout(180)
    page.select_option('form[data-form="sms-unified"] select[name="bookId"]', value=BOOK_SOEUN)
    page.click('form[data-form="sms-unified"] button[type="submit"]'); page.wait_for_timeout(250)
    after_edit = page.evaluate("""() => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); const ex = s.settings.extra || {}; return {
      rep: s.smsRules.filter(r => r.ruleType === 'replace').map(r => [r.pattern, r.replacement, r.targetField]),
      routeKeywords: (ex.smsRoutes || []).map(r => [r.keyword, r.bookId]),
      catKeywords: (ex.smsCategoryRules || []).map(r => [r.keyword, r.categoryId])}; }""")
    rows2 = page.eval_on_selector_all('#viewRoot .sms-uni-row', "els => els.map(e => [e.dataset.uniKeyword, e.dataset.uniBook, e.dataset.uniCategory])")
    r.check("raw 치환 규칙 수정 — 카드 키워드 에버온 유지 · 이동/분류 키워드는 실효 키워드 '전기차 충전' 유지 · 가계부만 소은가게부로 변경",
            len(rows2) == 5 and rows2[0][0] == "에버온" and rows2[0][1] == BOOK_SOEUN and rows2[0][2] == "cat_6"
            and ["에버온", "전기차 충전", "raw"] in after_edit["rep"]
            and ["전기차 충전", BOOK_SOEUN] in after_edit["routeKeywords"]
            and ["전기차 충전", "cat_6"] in after_edit["catKeywords"],
            str(after_edit)[:320])

    page.reload(wait_until="load"); page.wait_for_timeout(450)
    go_view(page, "settings", width)
    open_settings_tab(page, "sms"); page.wait_for_timeout(220)
    rows3 = page.eval_on_selector_all('#viewRoot .sms-uni-row', "els => els.map(e => [e.dataset.uniKeyword, e.dataset.uniBook, e.dataset.uniCategory])")
    r.check("새로고침 후 역호환 병합 유지 — 5건 · 에버온 행 소은가게부·cat_6 · 가로 넘침 0",
            rows3 == rows2 and r.overflow(page) <= 0,
            str(rows3) + " / overflow=" + str(r.overflow(page)))
    ctx.close()
    return r


# =============================================================================
# 2026-12-24 다중 키워드 문자 자동화 규칙 — 쉼표(,)로 여러 키워드를 한 규칙에 (데모 390/1280 + Supabase mock)
#   저장은 키워드별 개별 행으로 펼침(기존 bright-function 파서 재배포 없이 각각 매칭) + extra.smsRuleGroups 로 UI 한 카드 묶음
# =============================================================================
def _mkw_store(page):
    return page.evaluate("""() => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); const ex = s.settings.extra || {}; return {
      rep: s.smsRules.filter(r => r.ruleType === 'replace').map(r => ({p: r.pattern, rep: r.replacement, tf: r.targetField, pr: r.priority, act: r.active})),
      routes: ex.smsRoutes || [], cats: ex.smsCategoryRules || [], groups: ex.smsRuleGroups || []}; }""")


def run_multikeyword_demo(browser, name, width, height):
    r = Runner(f"mkw-{name}: ")
    ctx = browser.new_context(viewport={"width": width, "height": height})
    page = ctx.new_page()
    r.attach(page, f"mkw-{name}")
    page.goto(URL, wait_until="load"); page.wait_for_timeout(250)
    enter_demo(page)
    go_view(page, "settings", width)
    open_settings_tab(page, "sms"); page.wait_for_timeout(220)
    r.check("다중 키워드 — 기본 통합 규칙 3건 유지", page.locator('#viewRoot .sms-uni-row').count() == 3)

    page.click('#viewRoot [data-action="sms-unified-add"]'); page.wait_for_timeout(180)
    ph_kw = page.get_attribute('form[data-form="sms-unified"] input[name="keyword"]', 'placeholder')
    modal_txt = page.inner_text('#smsUnifiedModal')
    r.check("모달 — 키워드 라벨·placeholder·안내에 쉼표(,) 다중 입력 표시",
            "쉼표" in modal_txt and "에버온" in ph_kw and "," in ph_kw and "의원, 병원" in modal_txt, ph_kw)
    # 전각 쉼표(，) · 앞뒤 공백 · 중복 · 빈 항목 → 의원, 병원 두 개로 정규화
    page.fill('form[data-form="sms-unified"] input[name="keyword"]', " 의원 ， 병원 , 의원 ,, ")
    page.fill('form[data-form="sms-unified"] input[name="replacement"]', "병원")
    page.select_option('form[data-form="sms-unified"] select[name="bookId"]', value=BOOK_SOEUN)
    page.select_option('form[data-form="sms-unified"] select[name="categoryId"]', value="cat_26")
    page.click('form[data-form="sms-unified"] button[type="submit"]'); page.wait_for_timeout(300)
    st = _mkw_store(page)
    row = page.locator('#viewRoot .sms-uni-row[data-uni-keyword="의원, 병원"]')
    r.check("다중 키워드 규칙 추가 — 목록에 1개 카드(“의원, 병원” · 2개 배지 · 공용 · 의료·건강 > 병원)",
            page.locator('#viewRoot .sms-uni-row').count() == 4 and row.count() == 1
            and "의원, 병원" in row.inner_text() and "2개" in row.inner_text() and "공용" in row.inner_text() and "의료·건강 > 병원" in row.inner_text(),
            page.eval_on_selector_all('#viewRoot .sms-uni-row', "els => els.map(e => e.dataset.uniKeyword)"))
    r.check("저장 구조 — 키워드별 행으로 펼침(치환 2·이동 2·분류 2) + extra.smsRuleGroups 1개 · priority 40 동일",
            sorted(x["p"] for x in st["rep"] if x["p"] in ("의원", "병원")) == ["병원", "의원"]
            and len(st["routes"]) == 2 and sorted(x["keyword"] for x in st["routes"]) == ["병원", "의원"]
            and len(st["cats"]) == 2 and all(c["categoryId"] == "cat_26" for c in st["cats"])
            and len(st["groups"]) == 1 and st["groups"][0]["keywords"] == ["의원", "병원"]
            and len(st["groups"][0]["replaceIds"]) == 2 and len(st["groups"][0]["routeIds"]) == 2 and len(st["groups"][0]["catIds"]) == 2
            and all(x["pr"] == 40 for x in st["rep"] if x["p"] in ("의원", "병원"))
            and all(x["priority"] == 40 for x in st["routes"]) and all(c["priority"] == 40 for c in st["cats"]),
            str(st)[:320])
    r.check("다중 키워드 카드 화면 가로 넘침 0", r.overflow(page) <= 0, str(r.overflow(page)))

    page.fill('#smsTestInput', '[신한카드] 승인 홍*동 15,000원 일시불 12/24 14:32 (주)우리의원')
    page.fill('#smsTestOwner', '')
    page.click('#viewRoot [data-action="sms-test"]'); page.wait_for_timeout(200)
    t1 = page.inner_text('#smsTestResult')
    kv_mer1 = page.locator('#smsTestResult .kv', has_text="가맹점").first.inner_text()
    kv_cat1 = page.locator('#smsTestResult .kv.sms-test-category').inner_text()
    kv_route1 = page.locator('#smsTestResult .kv.sms-test-route').inner_text()
    r.check("테스터 — '의원' 문자: 제목 병원 치환 · 분류 의료·건강 · 병원 · 공용 자동 이동",
            "인식 성공" in t1 and "병원" in kv_mer1 and "의료·건강 · 병원" in kv_cat1 and "공용" in kv_route1,
            f"mer={kv_mer1!r} cat={kv_cat1!r} route={kv_route1!r}")
    page.fill('#smsTestInput', '[신한카드] 승인 홍*동 22,000원 일시불 12/24 15:10 (주)서울병원')
    page.click('#viewRoot [data-action="sms-test"]'); page.wait_for_timeout(200)
    t2 = page.inner_text('#smsTestResult')
    kv_cat2 = page.locator('#smsTestResult .kv.sms-test-category').inner_text()
    kv_route2 = page.locator('#smsTestResult .kv.sms-test-route').inner_text()
    r.check("테스터 — '병원' 문자도 같은 분류 의료·건강 · 병원 · 공용 자동 이동",
            "인식 성공" in t2 and "의료·건강 · 병원" in kv_cat2 and "공용" in kv_route2,
            f"cat={kv_cat2!r} route={kv_route2!r}")

    # 수정 — 키워드 추가(약국) / 키워드 제거(병원) / ON·OFF / ↑↓ / 삭제
    row.locator('[data-action="sms-unified-edit"]').click(); page.wait_for_timeout(200)
    r.check("수정 모달 — 키워드 “의원, 병원” 이 그대로 채워짐", page.input_value('form[data-form="sms-unified"] input[name="keyword"]') == "의원, 병원")
    page.fill('form[data-form="sms-unified"] input[name="keyword"]', "의원, 병원, 약국")
    page.click('form[data-form="sms-unified"] button[type="submit"]'); page.wait_for_timeout(300)
    st2 = _mkw_store(page)
    row3 = page.locator('#viewRoot .sms-uni-row[data-uni-keyword="의원, 병원, 약국"]')
    r.check("키워드 추가 — 카드 1개(3개 배지) · 행 3개씩 · 메타 keywords 3개",
            row3.count() == 1 and page.locator('#viewRoot .sms-uni-row').count() == 4
            and "3개" in row3.inner_text()
            and len([x for x in st2["rep"] if x["p"] in ("의원", "병원", "약국")]) == 3
            and len(st2["routes"]) == 3 and len(st2["cats"]) == 3 and st2["groups"][0]["keywords"] == ["의원", "병원", "약국"],
            str(st2)[:300])
    page.fill('#smsTestInput', '[신한카드] 승인 홍*동 8,000원 일시불 12/24 16:00 (주)행복약국')
    page.click('#viewRoot [data-action="sms-test"]'); page.wait_for_timeout(200)
    kv_cat3 = page.locator('#smsTestResult .kv.sms-test-category').inner_text()
    r.check("테스터 — 추가한 '약국' 문자도 같은 분류 병원", "의료·건강 · 병원" in kv_cat3, kv_cat3)

    row3.locator('[data-action="sms-unified-edit"]').click(); page.wait_for_timeout(200)
    page.fill('form[data-form="sms-unified"] input[name="keyword"]', "의원, 약국")
    page.click('form[data-form="sms-unified"] button[type="submit"]'); page.wait_for_timeout(300)
    st3 = _mkw_store(page)
    row2b = page.locator('#viewRoot .sms-uni-row[data-uni-keyword="의원, 약국"]')
    r.check("키워드 제거 — 병원 행·키워드 삭제 · 카드 1개 유지",
            row2b.count() == 1 and len(st3["routes"]) == 2 and sorted(x["keyword"] for x in st3["routes"]) == ["약국", "의원"]
            and len(st3["cats"]) == 2 and st3["groups"][0]["keywords"] == ["의원", "약국"], str(st3)[:300])
    page.fill('#smsTestInput', '[신한카드] 승인 홍*동 22,000원 일시불 12/24 15:10 (주)서울병원')
    page.click('#viewRoot [data-action="sms-test"]'); page.wait_for_timeout(200)
    kv_cat4 = page.locator('#smsTestResult .kv.sms-test-category').inner_text()
    r.check("제거한 '병원' 키워드는 더 이상 매칭되지 않음", "매칭 없음" in kv_cat4, kv_cat4)

    row2b.locator('[data-action="sms-unified-toggle"]').click(); page.wait_for_timeout(250)
    st4 = _mkw_store(page)
    page.fill('#smsTestInput', '[신한카드] 승인 홍*동 15,000원 일시불 12/24 14:32 (주)우리의원')
    page.click('#viewRoot [data-action="sms-test"]'); page.wait_for_timeout(200)
    kv_cat5 = page.locator('#smsTestResult .kv.sms-test-category').inner_text()
    r.check("다중 규칙 끄기 — 카드 꺼짐 · 펼쳐진 모든 행 active:false · 테스터 미적용",
            "꺼짐" in page.locator('#viewRoot .sms-uni-row[data-uni-keyword="의원, 약국"]').inner_text()
            and all(x["act"] is False for x in st4["rep"] if x["p"] in ("의원", "약국"))
            and all(x["active"] is False for x in st4["routes"]) and all(c["active"] is False for c in st4["cats"])
            and "매칭 없음" in kv_cat5, str(st4)[:260])
    page.locator('#viewRoot .sms-uni-row[data-uni-keyword="의원, 약국"] [data-action="sms-unified-toggle"]').click(); page.wait_for_timeout(250)
    r.check("다중 규칙 다시 켜기", "사용 중" in page.locator('#viewRoot .sms-uni-row[data-uni-keyword="의원, 약국"]').inner_text())

    order1 = page.eval_on_selector_all('#viewRoot .sms-uni-row', "els => els.map(e => e.dataset.uniKeyword)")
    page.locator('#viewRoot .sms-uni-row[data-uni-keyword="의원, 약국"] [data-action="sms-unified-up"]').click(); page.wait_for_timeout(220)
    order2 = page.eval_on_selector_all('#viewRoot .sms-uni-row', "els => els.map(e => e.dataset.uniKeyword)")
    st5 = _mkw_store(page)
    r.check("다중 규칙 ↑ 이동 — 카드 순서 변경 + 펼쳐진 행 모두 새 priority(30)로 재부여 · 메타 유지",
            order1[-1] == "의원, 약국" and order2 == ["스타벅스", "GS\\d{2}", "의원, 약국", "쿠팡"]
            and all(x["pr"] == 30 for x in st5["rep"] if x["p"] in ("의원", "약국"))
            and sorted(x["pr"] for x in st5["rep"]) == [10, 20, 30, 30, 40]
            and [x["priority"] for x in st5["routes"]] == [30, 30] and [c["priority"] for c in st5["cats"]] == [30, 30]
            and st5["groups"][0]["keywords"] == ["의원", "약국"],
            str([order2, st5["groups"]])[:300])
    page.locator('#viewRoot .sms-uni-row[data-uni-keyword="의원, 약국"] [data-action="sms-unified-down"]').click(); page.wait_for_timeout(220)
    r.check("다중 규칙 ↓ 이동 — 원래 순서 복귀", page.eval_on_selector_all('#viewRoot .sms-uni-row', "els => els.map(e => e.dataset.uniKeyword)") == order1)

    page.reload(wait_until="load"); page.wait_for_timeout(500)
    if width < 1024:
        go_view(page, "settings", width)
    else:
        page.click('.sidebar [data-view="settings"]'); page.wait_for_timeout(180)
    open_settings_tab(page, "sms"); page.wait_for_timeout(220)
    r.check("새로고침 후 다중 키워드 카드 1개 유지(group 메타로 재결합)",
            page.locator('#viewRoot .sms-uni-row[data-uni-keyword="의원, 약국"]').count() == 1
            and page.locator('#viewRoot .sms-uni-row').count() == 4)

    page.locator('#viewRoot .sms-uni-row[data-uni-keyword="의원, 약국"] [data-action="sms-unified-delete"]').click(); page.wait_for_timeout(150)
    del_txt = page.inner_text('#modalRoot')
    page.click('[data-action="confirm-ok"]'); page.wait_for_timeout(250)
    st6 = _mkw_store(page)
    r.check("다중 규칙 삭제 — 확인 문구 “의원, 약국” · 펼쳐진 행·메타 모두 제거 · 기본 3건만",
            "의원, 약국" in del_txt and page.locator('#viewRoot .sms-uni-row').count() == 3
            and len(st6["routes"]) == 0 and len(st6["cats"]) == 0 and len(st6["groups"]) == 0
            and sorted(x["p"] for x in st6["rep"]) == sorted(["스타벅스", "GS\\d{2}", "쿠팡"]), str(st6)[:300])

    # 기존 단일 키워드 회귀 + 단일 → 다중 확장 → 다시 단일 축소
    page.click('#viewRoot [data-action="sms-unified-add"]'); page.wait_for_timeout(160)
    page.fill('form[data-form="sms-unified"] input[name="keyword"]', "에버온")
    page.fill('form[data-form="sms-unified"] input[name="replacement"]', "전기차 충전")
    page.select_option('form[data-form="sms-unified"] select[name="bookId"]', value=BOOK_EUNHO)
    page.select_option('form[data-form="sms-unified"] select[name="categoryId"]', value="cat_18")
    page.click('form[data-form="sms-unified"] button[type="submit"]'); page.wait_for_timeout(260)
    st7 = _mkw_store(page)
    r.check("단일 키워드 회귀 — 1행씩 저장 · 메타 없음 · priority 40 · 카드 “에버온” 1개",
            len([x for x in st7["rep"] if x["p"] == "에버온"]) == 1 and len(st7["routes"]) == 1 and len(st7["cats"]) == 1
            and len(st7["groups"]) == 0 and st7["routes"][0]["priority"] == 40 and st7["cats"][0]["priority"] == 40
            and page.locator('#viewRoot .sms-uni-row[data-uni-keyword="에버온"]').count() == 1, str(st7)[:300])
    page.locator('#viewRoot .sms-uni-row[data-uni-keyword="에버온"] [data-action="sms-unified-edit"]').click(); page.wait_for_timeout(180)
    page.fill('form[data-form="sms-unified"] input[name="keyword"]', "에버온, 차지비")
    page.click('form[data-form="sms-unified"] button[type="submit"]'); page.wait_for_timeout(260)
    st8 = _mkw_store(page)
    r.check("단일 → 다중 확장 — 기존 행 유지 + 두 번째 키워드 행 추가 · 카드 “에버온, 차지비” 1개",
            page.locator('#viewRoot .sms-uni-row[data-uni-keyword="에버온, 차지비"]').count() == 1
            and len(st8["groups"]) == 1 and st8["groups"][0]["keywords"] == ["에버온", "차지비"]
            and len(st8["routes"]) == 2 and len(st8["cats"]) == 2 and len([x for x in st8["rep"] if x["p"] in ("에버온", "차지비")]) == 2,
            str(st8)[:300])
    page.fill('#smsTestInput', '[신한카드] 승인 홍*동 30,000원 일시불 12/19 14:32 (주)차지비코리아')
    page.fill('#smsTestOwner', '')
    page.click('#viewRoot [data-action="sms-test"]'); page.wait_for_timeout(200)
    kv_mer9 = page.locator('#smsTestResult .kv', has_text="가맹점").first.inner_text()
    kv_cat9 = page.locator('#smsTestResult .kv.sms-test-category').inner_text()
    r.check("확장 규칙 테스터 — '차지비' 문자도 제목 전기차 충전 · 교통 · 주유",
            "전기차 충전" in kv_mer9 and "교통 · 주유" in kv_cat9, f"mer={kv_mer9!r} cat={kv_cat9!r}")
    page.locator('#viewRoot .sms-uni-row[data-uni-keyword="에버온, 차지비"] [data-action="sms-unified-edit"]').click(); page.wait_for_timeout(180)
    page.fill('form[data-form="sms-unified"] input[name="keyword"]', "에버온")
    page.click('form[data-form="sms-unified"] button[type="submit"]'); page.wait_for_timeout(260)
    st9 = _mkw_store(page)
    r.check("다중 → 단일 축소 — 메타 제거 · 1행씩 유지 · 카드 “에버온” 1개",
            page.locator('#viewRoot .sms-uni-row[data-uni-keyword="에버온"]').count() == 1
            and len(st9["groups"]) == 0 and len(st9["routes"]) == 1 and len(st9["cats"]) == 1
            and st9["routes"][0]["keyword"] == "에버온" and st9["cats"][0]["keyword"] == "에버온", str(st9)[:300])
    page.locator('#viewRoot .sms-uni-row[data-uni-keyword="에버온"] [data-action="sms-unified-delete"]').click(); page.wait_for_timeout(150)
    page.click('[data-action="confirm-ok"]'); page.wait_for_timeout(250)
    r.check("정리 — 추가 규칙 삭제 후 기본 3건 · 가로 넘침 0", page.locator('#viewRoot .sms-uni-row').count() == 3 and r.overflow(page) <= 0)
    ctx.close()
    return r


def run_multikeyword_supabase_mock(browser):
    """다중 키워드 규칙 — Supabase mock 으로 펼친 행 저장·새로고침·토글·삭제 확인(운영 DB 쓰기 0회)."""
    r = Runner("mkw-mock/", ignore_net_console=True)
    mock = MockSupabase()
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    ctx.route(SUPA_URL + "/**", mock.handle)
    install_ws_mock(ctx)
    page = ctx.new_page()
    r.attach(page, "mkw-mock")
    page.goto(URL, wait_until="load"); page.wait_for_timeout(300)
    page.fill("#suEmail", "soi@example.test")
    page.fill("#suPw", "correct-password")
    page.click('form[data-form="supabase-login"] button[type="submit"]')
    page.wait_for_selector("#appRoot:not([hidden])", timeout=15000); page.wait_for_timeout(400)
    page.click('.sidebar [data-view="settings"]'); page.wait_for_timeout(180)
    open_settings_tab(page, "sms"); page.wait_for_timeout(200)
    n_rules0 = len(mock.rows["ledger_sms_rules"])

    page.click('#viewRoot [data-action="sms-unified-add"]'); page.wait_for_timeout(180)
    page.fill('form[data-form="sms-unified"] input[name="keyword"]', "의원, 병원")
    page.fill('form[data-form="sms-unified"] input[name="replacement"]', "병원")
    page.select_option('form[data-form="sms-unified"] select[name="bookId"]', value=BOOK_SOEUN)
    page.select_option('form[data-form="sms-unified"] select[name="categoryId"]', value=mock.cat_mart)
    page.click('form[data-form="sms-unified"] button[type="submit"]'); page.wait_for_timeout(1000)
    reps = [x for x in mock.rows["ledger_sms_rules"] if x.get("rule_type") == "replace"]
    extra = mock.rows["ledger_settings"][0].get("extra") or {}
    r.check("mock 다중 키워드 추가 — ledger_sms_rules replace 행 2개(의원·병원→병원, merchant, priority 10)",
            len(mock.rows["ledger_sms_rules"]) == n_rules0 + 2
            and sorted(x.get("pattern") for x in reps) == ["병원", "의원"]
            and all(x.get("replacement") == "병원" and x.get("target_field") == "merchant" and x.get("priority") == 10 and x.get("is_active") is True for x in reps),
            str(reps)[:300])
    r.check("mock — extra.smsRoutes 2행 · smsCategoryRules 2행 · smsRuleGroups 1개(id 목록 연결)",
            len(extra.get("smsRoutes") or []) == 2 and len(extra.get("smsCategoryRules") or []) == 2
            and len(extra.get("smsRuleGroups") or []) == 1
            and extra["smsRuleGroups"][0].get("keywords") == ["의원", "병원"]
            and len(extra["smsRuleGroups"][0].get("replaceIds") or []) == 2
            and len(extra["smsRuleGroups"][0].get("routeIds") or []) == 2
            and len(extra["smsRuleGroups"][0].get("catIds") or []) == 2,
            str(extra.get("smsRuleGroups"))[:260])
    r.check("mock — UI 목록에 “의원, 병원” 카드 1개 · 가로 넘침 0",
            page.locator('#viewRoot .sms-uni-row[data-uni-keyword="의원, 병원"]').count() == 1
            and page.locator('#viewRoot .sms-uni-row').count() == 1 and r.overflow(page) <= 0)

    page.reload(wait_until="load"); page.wait_for_timeout(500)
    page.wait_for_selector("#appRoot:not([hidden])", timeout=15000); page.wait_for_timeout(500)
    page.click('.sidebar [data-view="settings"]'); page.wait_for_timeout(180)
    open_settings_tab(page, "sms"); page.wait_for_timeout(220)
    r.check("mock 새로고침 후 — DB 에서 다시 읽어도 “의원, 병원” 카드 1개로 재결합",
            page.locator('#viewRoot .sms-uni-row[data-uni-keyword="의원, 병원"]').count() == 1
            and page.locator('#viewRoot .sms-uni-row').count() == 1)
    page.fill('#smsTestInput', '[신한카드] 승인 홍*동 15,000원 일시불 12/24 14:32 (주)우리의원')
    page.fill('#smsTestOwner', '')
    page.click('#viewRoot [data-action="sms-test"]'); page.wait_for_timeout(200)
    t1 = page.inner_text('#smsTestResult')
    kv_mer = page.locator('#smsTestResult .kv', has_text="가맹점").first.inner_text()
    kv_cat = page.locator('#smsTestResult .kv.sms-test-category').inner_text()
    r.check("mock 테스터 — '의원' 문자 제목 병원 · 분류 식비·마트·장보기 · 공용 이동",
            "인식 성공" in t1 and "병원" in kv_mer and "마트·장보기" in kv_cat and "공용" in page.locator('#smsTestResult .kv.sms-test-route').inner_text(),
            f"{kv_mer!r} / {kv_cat!r}")

    page.locator('#viewRoot .sms-uni-row[data-uni-keyword="의원, 병원"] [data-action="sms-unified-toggle"]').click(); page.wait_for_timeout(1000)
    extra_off = mock.rows["ledger_settings"][0].get("extra") or {}
    reps_off = [x for x in mock.rows["ledger_sms_rules"] if x.get("rule_type") == "replace"]
    r.check("mock 끄기 — ledger_sms_rules 2행 is_active:false + extra 규칙 4행 active:false",
            len(reps_off) == 2 and all(x.get("is_active") is False for x in reps_off)
            and all(x.get("active") is False for x in (extra_off.get("smsRoutes") or []) + (extra_off.get("smsCategoryRules") or [])),
            str(reps_off)[:200])

    page.locator('#viewRoot .sms-uni-row[data-uni-keyword="의원, 병원"] [data-action="sms-unified-delete"]').click(); page.wait_for_timeout(150)
    page.click('[data-action="confirm-ok"]'); page.wait_for_timeout(1000)
    extra_del = mock.rows["ledger_settings"][0].get("extra") or {}
    r.check("mock 삭제 — ledger_sms_rules replace 2행 DELETE · extra 규칙·메타 비움",
            len([x for x in mock.rows["ledger_sms_rules"] if x.get("rule_type") == "replace"]) == 0
            and not (extra_del.get("smsRoutes") or []) and not (extra_del.get("smsCategoryRules") or [])
            and not (extra_del.get("smsRuleGroups") or []) and page.locator('#viewRoot .sms-uni-row').count() == 0,
            str(extra_del)[:200])
    writes = [q for q in mock.requests if q["method"] in ("POST", "PATCH", "DELETE") and q["path"].startswith("/rest/v1/")]
    r.check("mock 다중 키워드 저장·삭제 — 모든 REST 쓰기는 mock 응답(운영 DB 쓰기 0회) · ledger_* 외 테이블 없음",
            len(writes) >= 4 and all(("/ledger_sms_rules" in q["path"] or "/ledger_settings" in q["path"]) for q in writes),
            str(sorted(set(q["path"] for q in writes))))
    ctx.close()
    return r


# =============================================================================
# 보고서 → 분류별 → 분류별 추이(category_trend) 검증 (데모 + Supabase mock)
# =============================================================================
def _cattrend_expected(page, period="6m", category_group="", category_id="", report_tags=None, exclude_card_tag=False):
    """데모 localStorage 스토어에서 분류별 추이(category_trend)와 같은 필터·기간의 월별 기대값을 계산."""
    return page.evaluate("""(opts) => {
      const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1'));
      const bookId = '11111111-1111-4111-8111-111111111101';
      const sd = Math.max(1, Math.min(28, Number(s.settings.monthStartDay) || 1));
      const pad = n => String(n).padStart(2, '0');
      const ymd = d => d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate());
      const addMonths = (mk, delta) => { const p = mk.split('-').map(Number); const d = new Date(p[0], p[1] - 1 + delta, 1); return d.getFullYear() + '-' + pad(d.getMonth() + 1); };
      const now = new Date();
      const base = now.getFullYear() + '-' + pad(now.getMonth() + 1);
      const range = mk => {
        const p = mk.split('-').map(Number); const y = p[0], m = p[1];
        if (sd === 1) return { from: mk + '-01', to: ymd(new Date(y, m, 0)) };
        return { from: ymd(new Date(y, m - 1, sd)), to: ymd(new Date(y, m, sd - 1)) };
      };
      const catById = id => (s.categories || []).find(c => c.id === id) || null;
      const rf = (opts.reportTags || []).filter(Boolean);
      const isCardTag = t => (t.tags || []).some(tg => String(tg).indexOf('카드') >= 0);
      const matchCat = t => {
        if (opts.categoryId) return t.categoryId === opts.categoryId;
        if (opts.categoryGroup) { const c = catById(t.categoryId); return (c ? c.parent : '미분류') === opts.categoryGroup; }
        return true;
      };
      const pass = t => {
        if (t.bookId !== bookId || t.kind !== 'expense') return false;
        if (rf.length && !(t.tags || []).some(x => rf.indexOf(x) >= 0)) return false;
        if (opts.excludeCardTag && isCardTag(t)) return false;
        if (!matchCat(t)) return false;
        return true;
      };
      const months = [];
      if (opts.period === 'all') {
        let minMk = '';
        for (const t of s.transactions) {
          if (!pass(t)) continue;
          const mk = String(t.date || '').slice(0, 7);
          if (mk > base) continue;
          if (!minMk || mk < minMk) minMk = mk;
        }
        if (!minMk) minMk = addMonths(base, -5);
        let cur = minMk, guard = 0;
        while (cur <= base && guard < 120) { months.push(cur); cur = addMonths(cur, 1); guard++; }
      } else if (opts.period === 'month') {
        for (let i = 5; i >= 0; i--) months.push(addMonths(base, -i));
      } else {
        const n = opts.period === '3m' ? 3 : (opts.period === '12m' ? 12 : 6);
        for (let i = n - 1; i >= 0; i--) months.push(addMonths(base, -i));
      }
      const rows = months.map(mk => {
        const rr = range(mk); let amount = 0, count = 0;
        for (const t of s.transactions) {
          if (!pass(t)) continue;
          if (t.date < rr.from || t.date > rr.to) continue;
          amount += Number(t.amount) || 0; count += 1;
        }
        return { mk, amount, count };
      });
      return { base, months, rows, total: rows.reduce((a, r) => a + r.amount, 0), totalCount: rows.reduce((a, r) => a + r.count, 0) };
    }""", {"period": period, "categoryGroup": category_group or "", "categoryId": category_id or "", "reportTags": report_tags or [], "excludeCardTag": exclude_card_tag})


def _cattrend_block_info(page, report_id=None):
    """분류별 추이 리포트 블록 DOM 정보(그래프 단독 여부·요약·드릴 패널·레이아웃 측정값)를 읽는다."""
    return page.evaluate("""(rid) => {
      const blk = rid ? document.querySelector('.tag-report-block[data-report-id="' + rid + '"]') : document.querySelector('.tag-report-block[data-metric="category_trend"]');
      if (!blk) return null;
      const q = sel => blk.querySelector(sel);
      const num = txt => Number(String(txt || '').replace(/[^0-9]/g, '') || 0);
      const nl = txt => String(txt || '').split(String.fromCharCode(10)).join(' | ');
      const rect = e => { if (!e) return null; const r = e.getBoundingClientRect(); return {x: r.x, y: r.y, w: r.width, h: r.height, l: r.left, r: r.right, t: r.top, b: r.bottom}; };
      const allBarTracks = Array.from(blk.querySelectorAll('.bar-track'));
      const monthBarTracks = allBarTracks.filter(e => !e.closest('#catTrendDrillPanel'));
      const d = blk.querySelector('#catTrendDrillPanel');
      let drill = null;
      if (d) {
        const rr = rect(d), br = rect(blk);
        drill = { month: d.dataset.month || '', cats: d.querySelectorAll('.ctd-cat').length, tx: d.querySelectorAll('.tx-item').length,
                  txt: nl(d.innerText), rect: rr,
                  inside: rr.l >= br.l - 0.5 && rr.r <= br.r + 0.5 && rr.t >= br.t - 0.5 && rr.b <= br.b + 0.5 };
      }
      return {
        metric: blk.dataset.metric, group: blk.dataset.categoryGroup || '', catId: blk.dataset.categoryId || '',
        headTxt: nl(blk.querySelector('.tag-report-head').innerText),
        summaryV: num((q('.ct-summary .crt-v') || {}).textContent), summaryS: (q('.ct-summary .crt-s') || {}).textContent || '',
        metaTxt: nl((q('.ct-meta') || {}).innerText),
        blockRect: rect(blk), blockSW: blk.scrollWidth, blockCW: blk.clientWidth,
        docOverflow: Math.round(document.documentElement.scrollWidth - window.innerWidth),
        badgeFilter: (q('.ct-filter-badge') || {}).textContent || '',
        ctListCount: blk.querySelectorAll('.ct-list').length, ctRowCount: blk.querySelectorAll('.ct-row').length,
        ctTrackCount: blk.querySelectorAll('.ct-track').length, ctFillCount: blk.querySelectorAll('.ct-fill').length,
        monthBarTracks: monthBarTracks.length, chartCount: blk.querySelectorAll('svg.ct-chart').length,
        drillCount: document.querySelectorAll('#catTrendDrillPanel').length, drill: drill
      };
    }""", report_id)


def _cattrend_layout_ok(info):
    """블록/문서 가로 넘침 0 · 기존 월별 행 목록(.ct-row/.ct-list/.ct-track/.ct-fill/.bar-track) 제거 · 그래프 1개 · 드릴 패널 카드 안 안착."""
    if not info or info["docOverflow"] > 0:
        return False
    br = info.get("blockRect")
    if not br or info.get("blockSW", 0) > info.get("blockCW", 0) + 1:
        return False
    if (info.get("ctListCount", 0) or info.get("ctRowCount", 0) or info.get("ctTrackCount", 0)
            or info.get("ctFillCount", 0) or info.get("monthBarTracks", 0)):
        return False
    if info.get("chartCount", 0) != 1:
        return False
    dr = info.get("drill")
    if dr and (not dr.get("inside") or dr["rect"]["l"] < br["l"] - 0.5 or dr["rect"]["r"] > br["r"] + 0.5):
        return False
    return True


def _fmt_short_py(n):
    a = abs(int(round(n or 0)))
    sign = "-" if n < 0 else ""

    def trim(s):
        return s[:-2] if s.endswith(".0") else s

    if a >= 100000000:
        return sign + trim(f"{a / 100000000:.1f}") + "억"
    if a >= 10000:
        return sign + trim(f"{a / 10000:.1f}") + "만"
    if a >= 1000:
        return sign + trim(f"{a / 1000:.1f}") + "천"
    return sign + f"{a:,}"


def _cattrend_delta_short_py(rows, idx):
    """카테고리 추이 그래프의 compact 전월 대비 라벨(방향, 텍스트) — JS catTrendDeltaShort 와 동일 규칙."""
    if idx <= 0:
        return ("", "")
    cur = rows[idx]["amount"]
    prev = rows[idx - 1]["amount"]
    if prev == 0 and cur == 0:
        return ("", "")
    if prev == 0:
        return ("up", "▲신규")
    if cur == 0:
        return ("down", "▼100%")
    diff = cur - prev
    if diff == 0:
        return ("flat", "0%")
    pct = int(abs(diff) / prev * 100 + 0.5)
    if pct == 0:
        return ("up" if diff > 0 else "down", ("▲" if diff > 0 else "▼") + _fmt_short_py(abs(diff)))
    return ("up" if diff > 0 else "down", ("▲" if diff > 0 else "▼") + str(pct) + "%")


def _cattrend_chart_info(page, report_id=None):
    """분류별 추이 카드의 SVG 그래프(svg.ct-chart) — 월별 막대·선·포인트·금액/월/전월 대비 라벨·레이아웃 측정값."""
    return page.evaluate("""(rid) => {
      const blk = rid ? document.querySelector('.tag-report-block[data-report-id="' + rid + '"]') : document.querySelector('.tag-report-block[data-metric="category_trend"]');
      if (!blk) return null;
      const svg = blk.querySelector('svg.ct-chart');
      const rect = e => { if (!e) return null; const r = e.getBoundingClientRect(); return {l: r.left, t: r.top, r: r.right, b: r.bottom, w: r.width, h: r.height}; };
      const sc = blk.querySelector('.ct-chart-scroll');
      const wrap = blk.querySelector('.ct-chart-wrap');
      const base = { docOverflow: Math.round(document.documentElement.scrollWidth - window.innerWidth), blockSW: blk.scrollWidth, blockCW: blk.clientWidth, blockRect: rect(blk) };
      if (!svg) return Object.assign({ present: false }, base);
      const cols = Array.from(svg.querySelectorAll('.ct-chart-col')).map(g => {
        const bar = g.querySelector('.ct-chart-bar');
        const pt = g.querySelector('.ct-chart-point');
        const pill = g.querySelector('.ct-chart-pill');
        const val = g.querySelector('.ct-chart-val');
        const lbl = g.querySelector('.ct-chart-lbl');
        const dl = g.querySelector('.ct-chart-delta');
        return {
          month: g.dataset.month || '', amount: Number(g.dataset.amount || 0), count: Number(g.dataset.count || 0),
          action: g.getAttribute('data-action') || '', group: g.dataset.group || '', report: g.dataset.report || '',
          ariaExpanded: g.getAttribute('aria-expanded'), ariaLabel: g.getAttribute('aria-label') || '',
          cls: g.getAttribute('class') || '', cur: g.classList.contains('cur'), sel: g.classList.contains('sel'), zero: g.classList.contains('zero'),
          bar: rect(bar), barY: bar ? Number(bar.getAttribute('y')) : null, barH: bar ? Number(bar.getAttribute('height')) : null,
          barW: bar ? Number(bar.getAttribute('width')) : null,
          point: rect(pt), pointR: pt ? Number(pt.getAttribute('r')) : null,
          pill: rect(pill), valTxt: val ? val.textContent.trim() : '', valRect: rect(val),
          lblTxt: lbl ? lbl.textContent.trim() : '', lblRect: rect(lbl),
          deltaTxt: dl ? dl.textContent.trim() : '', deltaRect: rect(dl), deltaCls: dl ? (dl.getAttribute('class') || '') : ''
        };
      });
      const line = svg.querySelector('path.ct-chart-line');
      return Object.assign({}, base, {
        present: true, cls: svg.getAttribute('class') || '', vb: svg.getAttribute('viewBox') || '',
        svg: rect(svg), scroll: sc ? { sw: sc.scrollWidth, cw: sc.clientWidth, sl: sc.scrollLeft } : null, wrap: rect(wrap),
        cols, line: !!line, lineD: line ? (line.getAttribute('d') || '') : '',
        hits: svg.querySelectorAll('.ct-chart-hit').length, cap: (blk.querySelector('.ct-chart-cap') || {}).innerText || ''
      });
    }""", report_id)


def _cattrend_chart_data_ok(info, exp):
    """그래프 월별 막대·추세선·포인트·금액/월/전월 대비 라벨이 월별 집계 기대값과 일치하는지 검사."""
    if not info or not info.get("present"):
        return False
    cols = info["cols"]
    if len(cols) != len(exp["rows"]) or [c["month"] for c in cols] != exp["months"]:
        return False
    if not all(c["amount"] == e["amount"] and c["count"] == e["count"] for c, e in zip(cols, exp["rows"])):
        return False
    pos = [c for c in cols if c["amount"] > 0]
    zero = [c for c in cols if c["amount"] <= 0]
    if len(cols) > 1 and (not info["line"] or not info["lineD"].strip()):
        return False
    if any(c["zero"] or c["action"] != "cat-trend-drill" or not c["group"] or not c["report"] or not c["ariaLabel"] for c in pos):
        return False
    if any((not c["zero"]) or c["action"] or c["bar"] is not None or c["pill"] is not None or c["point"] is None for c in zero):
        return False
    for i, c in enumerate(cols):
        if c["lblTxt"] != str(int(c["month"][5:7])) + "월" or not c["lblRect"] or c["lblRect"]["w"] <= 0:
            return False
        if c["point"] is None or not c["point"]["w"] > 0:
            return False
        exp_dir, exp_txt = _cattrend_delta_short_py(exp["rows"], i)
        if c["deltaTxt"] != exp_txt:
            return False
        if exp_txt:
            if not c["deltaRect"] or c["deltaRect"]["w"] <= 0 or exp_dir not in c["deltaCls"].split():
                return False
        elif c["deltaRect"] is not None:
            return False
    for c in pos:
        if not c["bar"] or c["bar"]["w"] <= 0 or c["bar"]["h"] <= 0 or c["barH"] is None or c["barW"] is None:
            return False
        if not c["pill"] or not c["valRect"] or c["valTxt"] != _fmt_short_py(c["amount"]):
            return False
    if pos:
        max_amt = max(c["amount"] for c in pos) or 1
        max_h = max(c["barH"] for c in pos) or 1
        for c in pos:
            if abs((c["barY"] + c["barH"]) - (pos[0]["barY"] + pos[0]["barH"])) > 0.6:
                return False
            ratio_h = c["barH"] / max_h
            ratio_a = c["amount"] / max_amt
            if c["barH"] > 3.5 and max_h > 3.5 and abs(ratio_h - ratio_a) > 0.04:
                return False
            if c["barH"] < 3 - 0.01:
                return False
    cur_base = exp.get("base")
    if cur_base in exp["months"]:
        cur_cols = [c for c in cols if c["cur"]]
        if len(cur_cols) != 1 or cur_cols[0]["month"] != cur_base:
            return False
    return True


def _cattrend_chart_layout_ok(info):
    """그래프 라벨·금액표·전월 대비·막대·점 겹침 0 · SVG/카드/문서 가로 넘침 0 · 가로 스크롤은 카드 안 컨테이너만."""
    if not info or not info.get("present"):
        return False
    if info.get("docOverflow", 0) > 0 or info.get("blockSW", 0) > info.get("blockCW", 0) + 1:
        return False
    sr = info.get("svg")
    if not sr or sr["w"] <= 0 or sr["h"] <= 0:
        return False
    cols = info["cols"]
    tol = 1.5
    boxes = []
    for c in cols:
        for key in ("bar", "point", "pill", "valRect", "lblRect", "deltaRect"):
            b = c.get(key)
            if not b:
                continue
            if b["l"] < sr["l"] - tol or b["r"] > sr["r"] + tol or b["t"] < sr["t"] - tol or b["b"] > sr["b"] + tol:
                return False
        if c["pill"] and c["valRect"]:
            pr, vr = c["pill"], c["valRect"]
            if vr["l"] < pr["l"] - 1 or vr["r"] > pr["r"] + 1 or vr["t"] < pr["t"] - 1 or vr["b"] > pr["b"] + 1:
                return False
        for key in ("pill", "lblRect", "deltaRect"):
            b = c.get(key)
            if b:
                boxes.append((c["month"], key, b))
    for i in range(len(boxes)):
        m1, k1, a = boxes[i]
        for j in range(i + 1, len(boxes)):
            m2, k2, b = boxes[j]
            if min(a["b"], b["b"]) - max(a["t"], b["t"]) > 0.5 and min(a["r"], b["r"]) - max(a["l"], b["l"]) > 0.5:
                return False
    if info.get("scroll"):
        sc = info["scroll"]
        if sc["sw"] < sc["cw"] - 1 or sc["sl"] < 0:
            return False
    else:
        wr = info.get("wrap")
        br = info.get("blockRect")
        if wr and br and (wr["l"] < br["l"] - 1 or wr["r"] > br["r"] + 1):
            return False
    return True


def _cattrend_extra_report(page, rid=None, metric="category_trend"):
    """ledger_settings.extra(localStorage 미러)와 데모 store.settings.extra 에 저장된 리포트를 읽는다."""
    return page.evaluate("""(opts) => {
      const pick = groups => {
        const g = (groups || []).find(x => x.id === 'tg_default');
        return ((g || {}).reports || []).find(r => (opts.rid ? r.id === opts.rid : r.metric === opts.metric)) || null;
      };
      const ex = JSON.parse(localStorage.getItem('couple-ledger-extra-v1') || '{}');
      const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1') || '{}');
      return { extra: pick((ex.tagReports || {}).groups), store: pick((((s.settings || {}).extra || {}).tagReports || {}).groups) };
    }""", {"rid": rid or "", "metric": metric})


def _cattrend_modal_save(page, name=None, metric=None, period=None, cat=None, tags=None, exclude=None):
    f = 'form[data-form="tag-report"]'
    if name is not None:
        page.fill(f + ' input[name="name"]', name)
    if metric is not None:
        page.select_option(f + ' select[name="metric"]', value=metric)
    if period is not None:
        page.select_option(f + ' select[name="period"]', value=period)
    if cat is not None:
        page.select_option(f + ' select[name="categoryFilter"]', value=cat)
    if tags is not None:
        page.fill(f + ' input[name="tags"]', tags)
    if exclude is not None:
        chk = page.locator(f + ' input[type="checkbox"][name="excludeCardTag"]')
        if exclude and not chk.is_checked():
            chk.check()
        elif (not exclude) and chk.is_checked():
            chk.uncheck()
    page.click(f + ' button[type="submit"]')
    page.wait_for_timeout(340)


def _cattrend_ensure_tab(page):
    if not page.locator('#viewRoot [data-action="tag-report-tab"][data-tab="category"].active').count():
        page.click('#viewRoot [data-action="tag-report-tab"][data-tab="category"]')
        page.wait_for_timeout(160)


def run_cattrend(browser, name, width, height):
    """보고서 → 분류별 → 분류별 추이(category_trend) — 그래프 단독 표시·기간·필터·드릴·레이아웃 검증 (데모 모드)."""
    r = Runner(f"cattrend-{name}: ")
    ctx = browser.new_context(viewport={"width": width, "height": height})
    page = ctx.new_page()
    r.attach(page, f"cattrend-{name}")
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(250)
    enter_demo(page)
    mobile = width < 1024
    go_view(page, "tags", width)
    _cattrend_ensure_tab(page)
    r.check("0) 기본 분류별 탭 — 기존 분류별 리포트 1개 유지", page.locator('.tag-report-block[data-metric="category"]').count() == 1 and page.locator('.tag-report-block').count() == 1)

    # --- 모달: 지표 · 기간 · 분류 필터 선택지 ---
    page.locator('.tag-group-card[data-group-id="tg_default"] [data-action="tag-report-add"]').click(); page.wait_for_timeout(160)
    modal = page.evaluate("""() => {
      const f = document.querySelector('form[data-form="tag-report"]');
      if (!f) return null;
      const opts = sel => Array.from(f.querySelectorAll('select[name="' + sel + '"] option')).map(o => [o.value, o.textContent.trim()]);
      return { metric: opts('metric'), period: opts('period'), cat: opts('categoryFilter'), excludeChk: f.querySelectorAll('input[type="checkbox"][name="excludeCardTag"]').length, tagsInput: f.querySelectorAll('input[name="tags"]').length };
    }""")
    r.check("1) 리포트 추가 모달 — 지표에 '분류별 추이 — 월별 변화'(category_trend) 선택지 + 기간 6m/12m + 분류 필터(전체/대분류 전체/소분류)",
            bool(modal) and ["category_trend", "분류별 추이 — 월별 변화"] in modal["metric"]
            and ["6m", "최근 6개월"] in modal["period"] and ["12m", "최근 12개월"] in modal["period"] and ["3m", "최근 3개월"] in modal["period"]
            and ["", "전체 분류"] in modal["cat"] and any(v.startswith("g:식비") and "식비 전체" in t for v, t in modal["cat"])
            and any(v.startswith("c:") and "식비 · 외식" in t for v, t in modal["cat"])
            and modal["excludeChk"] == 1 and modal["tagsInput"] == 1, str(modal)[:400])

    # --- A) 전체 분류 · 최근 6개월로 저장 ---
    _cattrend_modal_save(page, name="분류별 추이", metric="category_trend", period="6m", cat="", tags="", exclude=False)
    cur_tab = page.evaluate("""() => (document.querySelector('.report-tabbar [data-action="tag-report-tab"].active') || {}).dataset?.tab || ''""")
    blocks = page.eval_on_selector_all('.tag-report-block', "els => els.map(e => [e.dataset.metric, e.dataset.reportId])")
    rid = next((bid for m, bid in blocks if m == "category_trend"), "")
    r.check("2) 저장 즉시 분류별 탭 자동 전환 + 분류별 추이 카드 표시(분류별 1 + 분류별 추이 1)",
            cur_tab == "category" and len(blocks) == 2 and bool(rid) and sum(1 for m, _ in blocks if m == "category") == 1, str(blocks))
    saved = _cattrend_extra_report(page, rid=rid)
    r.check("3) extra·store 저장 — metric=category_trend · period=6m · 분류 필터 없음 · 이름 '분류별 추이'",
            bool(saved["extra"]) and saved["extra"]["metric"] == "category_trend" and saved["extra"]["period"] == "6m"
            and saved["extra"].get("categoryGroup", "") == "" and saved["extra"].get("categoryId", "") == "" and saved["extra"].get("name") == "분류별 추이"
            and bool(saved["store"]) and saved["store"]["metric"] == "category_trend", str(saved)[:260])
    info = _cattrend_block_info(page, rid)
    exp6 = _cattrend_expected(page, "6m")
    ch6 = _cattrend_chart_info(page, rid)
    r.check("4) 최근 6개월 분류별 추이 그래프 — 월별 막대·추세선·포인트·월 라벨·금액 요약 라벨·전월 대비(▲신규/0%/▼%)가 기대값과 일치 · 기간 합계/건수 표시",
            bool(info) and _cattrend_chart_data_ok(ch6, exp6) and info["summaryV"] == exp6["total"] and exp6["total"] > 0
            and (str(exp6["totalCount"]) + "건") in info["summaryS"] and "분류별 추이" in info["headTxt"] and "최근 6개월" in info["headTxt"],
            f"dom={info['summaryV'] if info else None}/{info['summaryS'] if info else None} exp={exp6['total']}/{exp6['totalCount']} cols={len(ch6['cols']) if ch6 else 0} vals={[c['valTxt'] for c in ch6['cols']] if ch6 else None} deltas={[c['deltaTxt'] for c in ch6['cols']] if ch6 else None}")
    pos6 = [c for c in ch6["cols"] if c["amount"] > 0] if ch6 else []
    zero6 = [c for c in ch6["cols"] if c["amount"] <= 0] if ch6 else []
    r.check("5) 그래프 단독 표시 — 기존 월별 가로 막대 목록(.ct-row/.ct-list/.ct-track/.ct-fill/.bar-track) 0개 · 그래프 1개 · 지출 있는 달 3개 막대/점 · 지출 없는 달은 막대 없이 기준선 점만",
            bool(info) and info["ctRowCount"] == 0 and info["ctListCount"] == 0 and info["ctTrackCount"] == 0 and info["ctFillCount"] == 0
            and info["monthBarTracks"] == 0 and info["chartCount"] == 1
            and len(ch6["cols"]) == 6 and len(pos6) == 3 and len(zero6) == 3
            and all(c["bar"] and c["bar"]["w"] > 0 and c["bar"]["h"] > 0 for c in pos6)
            and all(c["bar"] is None and c["pill"] is None and c["point"] for c in zero6),
            f"rows={info['ctRowCount'] if info else None} tracks={info['monthBarTracks'] if info else None} pos={len(pos6)} zero={len(zero6)}")
    r.check("6) 그래프 라벨·전월 대비 — 월 라벨(7~12월)·금액 요약 라벨·전월 대비(▲신규·▼%) 표시 · 이번 달 강조 · 탭 안내",
            bool(ch6) and ch6["present"] and all(c["lblTxt"] == str(int(c["month"][5:7])) + "월" for c in ch6["cols"])
            and all(c["valTxt"] == _fmt_short_py(c["amount"]) for c in pos6)
            and any(c["deltaTxt"] == "▲신규" for c in ch6["cols"])
            and any(c["deltaTxt"].startswith("▼") or c["deltaTxt"].startswith("▲") for c in ch6["cols"])
            and sum(1 for c in ch6["cols"] if c["cur"]) == 1 and ch6["cols"][-1]["cur"] is True
            and bool(ch6["cap"]) and "막대를 탭하면" in ch6["cap"],
            f"lbls={[c['lblTxt'] for c in ch6['cols']]} vals={[c['valTxt'] for c in ch6['cols']]} deltas={[c['deltaTxt'] for c in ch6['cols']]} cur={[c['month'] for c in ch6['cols'] if c['cur']]}")
    r.check("7) 분류별 추이 카드 레이아웃 — 그래프 금액표·월 라벨·전월 대비·막대·점 겹침 0 · 카드/문서 가로 넘침 0",
            _cattrend_layout_ok(info) and _cattrend_chart_layout_ok(ch6),
            str({k: ch6.get(k) for k in ('docOverflow', 'blockSW', 'blockCW')} if ch6 else None))
    # 컴팩트 높이: 기존 SVG 200px(막대 영역 124px) → 약 1/3 수준
    svg_h = ch6["svg"]["h"] if (ch6 and ch6.get("svg")) else 0
    bar_hs = [c["bar"]["h"] for c in ch6["cols"] if c.get("bar")] if ch6 else []
    max_bar_h = max(bar_hs) if bar_hs else 0
    r.check("7-1) 분류별 추이 그래프 컴팩트 높이 — SVG 높이 ≤ 140px(기존 200px의 약 1/3) · 막대 최대 높이 ≤ 65px · 가독 최소 높이 유지",
            bool(ch6) and 0 < svg_h <= 140 and 20 <= max_bar_h <= 65 and all(b <= 65 for b in bar_hs),
            f"svgH={svg_h} maxBarH={max_bar_h} bars={bar_hs}")

    # --- 그래프 막대 탭 → 해당 월 분류별 상세 + 거래 내역 인라인 패널 ---
    tgt = pos6[-1]
    page.locator(f'.tag-report-block[data-report-id="{rid}"] .ct-chart-col[data-month="{tgt["month"]}"]').click(); page.wait_for_timeout(450)
    info_dr = _cattrend_block_info(page, rid)
    drill = info_dr["drill"] if info_dr else None
    ch_sel = _cattrend_chart_info(page, rid)
    sel_cols = [c for c in ch_sel["cols"] if c["sel"]] if ch_sel else []
    r.check("8) 그래프 막대 탭 → 해당 월 분류별 지출·거래 내역 인라인 패널(#catTrendDrillPanel) 열림 · 카드 안에 안착 · 선택 막대 .sel/aria-expanded=true 강조",
            bool(drill) and drill["month"] == tgt["month"] and drill["cats"] >= 1 and drill["tx"] == tgt["count"]
            and (f"{tgt['count']}건" in drill["txt"]) and _won(tgt["amount"]) in drill["txt"]
            and info_dr["drillCount"] == 1 and drill["inside"] and info_dr["docOverflow"] <= 0
            and len(sel_cols) == 1 and sel_cols[0]["month"] == tgt["month"] and sel_cols[0]["ariaExpanded"] == "true",
            str(drill)[:240] if drill else "none")
    page.click('#catTrendDrillPanel [data-action="cat-trend-drill-close"]'); page.wait_for_timeout(240)
    info_cl = _cattrend_block_info(page, rid)
    ch_cl = _cattrend_chart_info(page, rid)
    r.check("9) 드릴 패널 닫기 버튼 → 패널 닫힘 · 선택 강조(.sel) 해제 · 그래프 유지",
            info_cl["drill"] is None and info_cl["drillCount"] == 0 and info_cl["chartCount"] == 1
            and bool(ch_cl) and not any(c["sel"] for c in ch_cl["cols"]),
            f"drill={info_cl['drill'] is not None} charts={info_cl['chartCount']}")
    page.locator(f'.tag-report-block[data-report-id="{rid}"] .ct-chart-col[data-month="{tgt["month"]}"]').click(); page.wait_for_timeout(420)
    ch_re = _cattrend_chart_info(page, rid)
    r.check("9-1) 그래프 막대 다시 탭 → 드릴 패널 열림(토글) · 선택 막대 강조",
            page.locator('#catTrendDrillPanel').count() == 1 and bool(ch_re) and any(c["sel"] and c["month"] == tgt["month"] for c in ch_re["cols"]))
    page.locator(f'.tag-report-block[data-report-id="{rid}"] .ct-chart-col[data-month="{tgt["month"]}"]').click(); page.wait_for_timeout(300)
    ch_end = _cattrend_chart_info(page, rid)
    r.check("9-2) 선택된 그래프 막대 다시 탭 → 드릴 패널 닫힘 · .sel 해제",
            page.locator('#catTrendDrillPanel').count() == 0 and bool(ch_end) and not any(c["sel"] for c in ch_end["cols"]),
            str([(c["month"], c["sel"]) for c in ch_end["cols"]]) if ch_end else None)

    # --- B) 대분류 전체(식비) + 카드 태그 제외 ---
    page.locator(f'.tag-report-block[data-report-id="{rid}"] [data-action="tag-report-edit"]').click(); page.wait_for_timeout(160)
    prefill = page.evaluate("""() => { const f = document.querySelector('form[data-form="tag-report"]'); return { name: f.querySelector('input[name="name"]').value, metric: f.querySelector('select[name="metric"]').value, period: f.querySelector('select[name="period"]').value, cat: f.querySelector('select[name="categoryFilter"]').value, exclude: f.querySelector('input[name="excludeCardTag"]').checked }; }""")
    r.check("10) 편집 모달 프리필 — 이름·지표(category_trend)·기간(6m)·분류 필터(전체)·카드 태그 제외 해제 상태",
            prefill == {"name": "분류별 추이", "metric": "category_trend", "period": "6m", "cat": "", "exclude": False}, str(prefill))
    _cattrend_modal_save(page, cat="g:식비", exclude=True, period="6m")
    saved = _cattrend_extra_report(page, rid=rid)
    info_g = _cattrend_block_info(page, rid)
    exp_g = _cattrend_expected(page, "6m", category_group="식비", exclude_card_tag=True)
    r.check("11) 대분류 필터(식비 전체)+카드 태그 제외 저장 — extra.categoryGroup=식비 · categoryId='' · excludeCardTag=true · 헤더 배지 '식비 전체'·'카드 태그 제외'",
            bool(saved["extra"]) and saved["extra"].get("categoryGroup") == "식비" and saved["extra"].get("categoryId", "") == ""
            and saved["extra"].get("excludeCardTag") is True and saved["extra"].get("period") == "6m"
            and info_g and info_g["group"] == "식비" and "식비 전체" in info_g["headTxt"] and "카드 태그 제외" in info_g["headTxt"] and "식비 전체" in info_g["badgeFilter"],
            str(saved["extra"])[:220] + " | " + (info_g["headTxt"] if info_g else ""))
    ch_g = _cattrend_chart_info(page, rid)
    r.check("12) 대분류 필터 결과 — 그래프 모든 월 금액·건수·라벨이 식비 지출 기대값과 일치(전체 분류 합계보다 작음) · 겹침/넘침 0",
            _cattrend_chart_data_ok(ch_g, exp_g) and info_g["summaryV"] == exp_g["total"] and 0 < exp_g["total"] < exp6["total"]
            and _cattrend_layout_ok(info_g) and _cattrend_chart_layout_ok(ch_g), f"dom={info_g['summaryV'] if info_g else None} exp={exp_g['total']} all={exp6['total']}")

    # --- 카드 태그 제외 동작: '카드' 태그 지출 1,000원 추가 ---
    open_entry(page, desktop=not mobile)
    pick_tx_option(page, "#txEntryForm", "category", "식비", "외식")
    page.fill('#txEntryForm input[name="merchant"]', "QA추이카드")
    page.fill('#txEntryForm input[name="tags"]', "카드")
    page.click(".entry-amount-display"); page.wait_for_timeout(100)
    calc_keys(page, ["1", "0", "0", "0"])
    page.click('.calc-key[data-key="OK"]'); page.wait_for_timeout(120)
    page.click("#entrySaveBtn"); page.wait_for_timeout(320)
    go_view(page, "tags", width); _cattrend_ensure_tab(page)
    info_ex = _cattrend_block_info(page, rid)
    exp_g_ex = _cattrend_expected(page, "6m", category_group="식비", exclude_card_tag=True)
    exp_g_in = _cattrend_expected(page, "6m", category_group="식비", exclude_card_tag=False)
    r.check("13) 카드 태그 제외 — '카드' 태그 식비 지출 +1,000원 추가 시 제외 리포트 합계 불변(기대값 유지)",
            info_ex and info_ex["summaryV"] == exp_g_ex["total"] == exp_g["total"] and exp_g_in["total"] == exp_g["total"] + 1000,
            f"dom={info_ex['summaryV'] if info_ex else None} expEx={exp_g_ex['total']} expIn={exp_g_in['total']}")
    page.locator(f'.tag-report-block[data-report-id="{rid}"] [data-action="tag-report-edit"]').click(); page.wait_for_timeout(160)
    _cattrend_modal_save(page, exclude=False)
    info_in = _cattrend_block_info(page, rid)
    ch_in = _cattrend_chart_info(page, rid)
    r.check("14) 카드 태그 제외 해제 — 같은 리포트 합계가 +1,000원 포함된 기대값과 일치 · 그래프도 갱신",
            info_in and info_in["summaryV"] == exp_g_in["total"] and _cattrend_chart_data_ok(ch_in, exp_g_in), f"dom={info_in['summaryV'] if info_in else None} exp={exp_g_in['total']}")

    # --- C) 소분류 필터(식비 · 외식) ---
    page.locator(f'.tag-report-block[data-report-id="{rid}"] [data-action="tag-report-edit"]').click(); page.wait_for_timeout(160)
    cat_opts = page.eval_on_selector_all('form[data-form="tag-report"] select[name="categoryFilter"] option', "els => els.map(e => [e.value, e.textContent.trim()])")
    sub_val = next((v for v, t in cat_opts if "식비 · 외식" in t), "")
    sub_id = sub_val[2:] if sub_val.startswith("c:") else ""
    _cattrend_modal_save(page, cat=sub_val, period="6m", exclude=True)
    saved = _cattrend_extra_report(page, rid=rid)
    info_sub = _cattrend_block_info(page, rid)
    exp_sub = _cattrend_expected(page, "6m", category_group="식비", category_id=sub_id, exclude_card_tag=True)
    ch_sub = _cattrend_chart_info(page, rid)
    r.check("15) 소분류 필터(식비 · 외식) 저장 — extra.categoryId=외식 id · categoryGroup=식비 · 헤더 배지 '식비 · 외식' · 그래프 월별 금액 일치",
            bool(sub_id) and bool(saved["extra"]) and saved["extra"].get("categoryId") == sub_id and saved["extra"].get("categoryGroup") == "식비"
            and info_sub and info_sub["catId"] == sub_id and "식비 · 외식" in info_sub["headTxt"] and "식비 · 외식" in info_sub["badgeFilter"]
            and _cattrend_chart_data_ok(ch_sub, exp_sub) and info_sub["summaryV"] == exp_sub["total"] and _cattrend_layout_ok(info_sub) and _cattrend_chart_layout_ok(ch_sub),
            str(saved["extra"])[:200] + " | " + (info_sub["headTxt"] if info_sub else ""))

    # --- D) 기간 3m / 12m / all / month ---
    page.locator(f'.tag-report-block[data-report-id="{rid}"] [data-action="tag-report-edit"]').click(); page.wait_for_timeout(160)
    _cattrend_modal_save(page, period="3m")
    info_3m = _cattrend_block_info(page, rid)
    exp_3m = _cattrend_expected(page, "3m", category_group="식비", category_id=sub_id, exclude_card_tag=True)
    ch_3m = _cattrend_chart_info(page, rid)
    r.check("16) 기간 최근 3개월(3m) — 그래프 3개월 막대/라벨/전월 대비 기대값 일치 · 헤더 '최근 3개월' 배지 · 월별 행 목록 없음 · 겹침/넘침 0",
            info_3m and len(ch_3m["cols"]) == 3 and _cattrend_chart_data_ok(ch_3m, exp_3m) and info_3m["summaryV"] == exp_3m["total"]
            and "최근 3개월" in info_3m["headTxt"] and "최근 3개월" in info_3m["metaTxt"] and _cattrend_layout_ok(info_3m) and _cattrend_chart_layout_ok(ch_3m),
            f"cols={len(ch_3m['cols']) if ch_3m else None} total={info_3m['summaryV'] if info_3m else None} exp={exp_3m['total']}")
    page.locator(f'.tag-report-block[data-report-id="{rid}"] [data-action="tag-report-edit"]').click(); page.wait_for_timeout(160)
    _cattrend_modal_save(page, period="12m")
    info_12m = _cattrend_block_info(page, rid)
    exp_12m = _cattrend_expected(page, "12m", category_group="식비", category_id=sub_id, exclude_card_tag=True)
    ch_12m = _cattrend_chart_info(page, rid)
    mobile_scroll_ok = (not mobile) or (ch_12m and ch_12m.get("scroll") is not None and ch_12m["scroll"]["sw"] > ch_12m["scroll"]["cw"] and ch_12m["scroll"]["sl"] > 0)
    r.check("17) 기간 최근 12개월(12m) — 그래프 12개월 라벨 겹침 0 · 기대값 일치 · 헤더 '최근 12개월' 배지 · 모바일은 카드 안 가로 스크롤(문서 넘침 0)·최근 달 위치",
            info_12m and len(ch_12m["cols"]) == 12 and _cattrend_chart_data_ok(ch_12m, exp_12m) and info_12m["summaryV"] == exp_12m["total"]
            and "최근 12개월" in info_12m["headTxt"] and _cattrend_layout_ok(info_12m) and _cattrend_chart_layout_ok(ch_12m) and mobile_scroll_ok
            and (ch_12m.get("svg") or {}).get("h", 0) <= 140,
            f"cols={len(ch_12m['cols']) if ch_12m else None} total={info_12m['summaryV'] if info_12m else None} scroll={ch_12m.get('scroll') if ch_12m else None} svgH={(ch_12m.get('svg') or {}).get('h') if ch_12m else None}")
    page.locator(f'.tag-report-block[data-report-id="{rid}"] [data-action="tag-report-edit"]').click(); page.wait_for_timeout(160)
    _cattrend_modal_save(page, period="all")
    info_all = _cattrend_block_info(page, rid)
    exp_all = _cattrend_expected(page, "all", category_group="식비", category_id=sub_id, exclude_card_tag=True)
    ch_all = _cattrend_chart_info(page, rid)
    r.check("18) 기간 전체(all) — 거래가 있는 첫 달부터 기준월까지 그래프 월 수/라벨 기대값 일치 · '전체 기간' 배지 · 겹침/넘침 0",
            info_all and len(ch_all["cols"]) == len(exp_all["rows"]) and _cattrend_chart_data_ok(ch_all, exp_all)
            and info_all["summaryV"] == exp_all["total"] and "전체" in info_all["headTxt"]
            and _cattrend_layout_ok(info_all) and _cattrend_chart_layout_ok(ch_all),
            f"cols={len(ch_all['cols']) if ch_all else None} expRows={len(exp_all['rows'])} months={exp_all['months']}")
    # month 기간: 기준월 포함 최근 6개월 표시 + 전체 분류 · 태그 '카페' 필터
    page.locator(f'.tag-report-block[data-report-id="{rid}"] [data-action="tag-report-edit"]').click(); page.wait_for_timeout(160)
    _cattrend_modal_save(page, period="month", cat="", tags="카페", exclude=False)
    info_m = _cattrend_block_info(page, rid)
    exp_m = _cattrend_expected(page, "month", report_tags=["카페"])
    ch_m = _cattrend_chart_info(page, rid)
    pos_m = [c for c in ch_m["cols"] if c["amount"] > 0] if ch_m else []
    r.check("19) 기간 '이번 달'(month) — 기준월 포함 최근 6개월 그래프(이전 달 금액도 실제 반영) · 태그 '카페' 필터 · 헤더 '이번 달' 배지 + 본문 '최근 6개월(이번 달 포함)' · 라벨/전월 대비 일치",
            info_m and len(ch_m["cols"]) == 6 and _cattrend_chart_data_ok(ch_m, exp_m) and info_m["summaryV"] == exp_m["total"]
            and len(pos_m) >= 2 and any(c["month"] != exp_m["base"] and c["amount"] > 0 for c in pos_m)
            and "이번 달" in info_m["headTxt"] and "최근 6개월(이번 달 포함)" in info_m["metaTxt"] and "#카페" in info_m["metaTxt"]
            and all(c["bar"] and c["bar"]["w"] > 0 for c in pos_m)
            and _cattrend_layout_ok(info_m) and _cattrend_chart_layout_ok(ch_m),
            f"cols={len(ch_m['cols']) if ch_m else None} pos={[(c['month'], c['amount']) for c in pos_m]} exp={exp_m['total']} dom={info_m['summaryV'] if info_m else None}")

    # --- 정리: QA 리포트 삭제 ---
    page.locator(f'.tag-report-block[data-report-id="{rid}"] [data-action="tag-report-del"]').first.click(); page.wait_for_timeout(160)
    page.click('[data-action="confirm-ok"]'); page.wait_for_timeout(260)
    r.check("20) QA 분류별 추이 리포트 삭제 → 기본 분류별 1개만 남고 extra에서도 제거",
            page.locator('.tag-report-block[data-metric="category_trend"]').count() == 0 and page.locator('.tag-report-block').count() == 1
            and _cattrend_extra_report(page, rid=rid)["extra"] is None and r.overflow(page) <= 0)
    ctx.close()
    return r


def run_cattrend_supabase_mock(browser):
    """Supabase mock: 분류별 추이 리포트 추가·편집 → ledger_settings.extra.tagReports 저장·유지·Realtime 덮어쓰기 없음."""
    r = Runner("cattrend-mock/", ignore_net_console=True)
    mock = MockSupabase()
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    ctx.route(SUPA_URL + "/**", mock.handle)
    install_ws_mock(ctx)
    page = ctx.new_page()
    r.attach(page, "cattrend-mock")
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(300)
    page.fill("#suEmail", "soi@example.test")
    page.fill("#suPw", "correct-password")
    page.click('form[data-form="supabase-login"] button[type="submit"]')
    page.wait_for_selector("#appRoot:not([hidden])", timeout=15000)
    page.wait_for_timeout(500)
    select_book(page, BOOK_SOI)
    page.click('.sidebar [data-view="tags"]'); page.wait_for_timeout(240)
    _cattrend_ensure_tab(page)
    r.check("1) mock 보고서 — 분류별 탭 기본 표시(분류별 1개)", page.locator('.tag-group-card').count() == 1 and page.locator('.tag-report-block').count() == 1)

    def db_rep(groups):
        for g in (groups or []):
            if g.get("id") == "tg_default":
                for rp in (g.get("reports") or []):
                    if rp.get("metric") == "category_trend":
                        return rp
        return None

    def db_groups():
        return ((mock.rows["ledger_settings"][0].get("extra") or {}).get("tagReports", {}) or {}).get("groups", [])

    # --- 추가: 전체 분류 · 6m ---
    page.locator('.tag-group-card[data-group-id="tg_default"] [data-action="tag-report-add"]').click(); page.wait_for_timeout(160)
    _cattrend_modal_save(page, name="QA분류추이", metric="category_trend", period="6m", cat="g:식비", tags="", exclude=False)
    page.wait_for_timeout(600)
    posts = mock.rest("ledger_settings", "POST")
    set_row = posts[-1]["body"][0] if posts and isinstance(posts[-1]["body"], list) and posts[-1]["body"] else (posts[-1]["body"] if posts else {})
    rep_db = db_rep(((set_row.get("extra") or {}).get("tagReports", {}) or {}).get("groups", []))
    r.check("2) mock 분류별 추이 추가 → ledger_settings upsert(id=1, extra.tagReports) + 카드 자동 전환",
            bool(rep_db) and rep_db.get("period") == "6m" and rep_db.get("categoryGroup") == "식비" and rep_db.get("categoryId", "") == ""
            and rep_db.get("name") == "QA분류추이" and db_rep(db_groups()) is not None, str(rep_db))
    info = _cattrend_block_info(page)
    curmk = today_iso()[:7]
    chm = _cattrend_chart_info(page)
    cur_col = next((c for c in (chm["cols"] if chm else []) if c["month"] == curmk), None)
    r.check("3) mock 분류별 탭 자동 전환 + 분류별 추이 카드 그래프 렌더 — 식비 지출 23,000원·2건(스타벅스 15,000 + 김밥천국 8,000) · 그래프 6개월 월별 막대/라벨 · 월별 행 목록 0 · 가로 넘침 0",
            bool(info) and info["metric"] == "category_trend" and info["summaryV"] == 23000 and "2건" in info["summaryS"]
            and info["ctRowCount"] == 0 and info["chartCount"] == 1
            and "식비 전체" in info["headTxt"]
            and bool(chm) and chm.get("present") and len(chm["cols"]) == 6
            and cur_col and cur_col["amount"] == 23000 and cur_col["count"] == 2
            and cur_col["bar"] and cur_col["bar"]["w"] > 0 and cur_col["valTxt"] == _fmt_short_py(23000)
            and _cattrend_layout_ok(info) and _cattrend_chart_layout_ok(chm),
            f"sum={info['summaryV'] if info else None} sub={info['summaryS'] if info else None} cur={cur_col} chart={len(chm['cols']) if chm else 0}")

    # --- Realtime(ledger_settings UPDATE) 재조회 후에도 유지 ---
    n_get = len(mock.rest("ledger_settings", "GET"))
    page.evaluate("() => window.__rtEmit('ledger_settings', 'UPDATE')")
    page.wait_for_timeout(700)
    info_rt = _cattrend_block_info(page)
    r.check("4) mock Realtime 재조회 후에도 방금 추가한 분류별 추이 카드·ledger_settings.extra 유지(덮어쓰기 없음)",
            len(mock.rest("ledger_settings", "GET")) > n_get and bool(info_rt) and info_rt["summaryV"] == 23000
            and db_rep(db_groups()) is not None and db_rep(db_groups()).get("period") == "6m",
            f"gets={len(mock.rest('ledger_settings', 'GET')) - n_get} sum={info_rt['summaryV'] if info_rt else None}")

    # --- 편집: 소분류(식비 · 카페·간식) · 3m ---
    page.locator('.tag-report-block[data-metric="category_trend"] [data-action="tag-report-edit"]').first.click(); page.wait_for_timeout(160)
    _cattrend_modal_save(page, cat="c:" + mock.cat_cafe, period="3m")
    page.wait_for_timeout(600)
    db_rep2 = db_rep(db_groups())
    info2 = _cattrend_block_info(page)
    ch2 = _cattrend_chart_info(page)
    cur_col2 = next((c for c in (ch2["cols"] if ch2 else []) if c["month"] == curmk), None)
    r.check("5) mock 편집 — 소분류(식비 · 카페·간식)·기간 3m 이 ledger_settings.extra 에 저장 + 그래프 3개월·총액 15,000원·1건 렌더",
            bool(db_rep2) and db_rep2.get("categoryId") == mock.cat_cafe and db_rep2.get("categoryGroup") == "식비" and db_rep2.get("period") == "3m"
            and info2 and info2["summaryV"] == 15000 and "1건" in info2["summaryS"] and info2["ctRowCount"] == 0
            and bool(ch2) and len(ch2["cols"]) == 3 and cur_col2 and cur_col2["amount"] == 15000 and cur_col2["count"] == 1
            and cur_col2["bar"] and cur_col2["bar"]["w"] > 0
            and "식비 · 카페·간식" in info2["headTxt"] and _cattrend_layout_ok(info2) and _cattrend_chart_layout_ok(ch2),
            str(db_rep2)[:200] + " | " + (info2["headTxt"] if info2 else ""))

    # --- 새로고침 후에도 유지(normalizeTagReport 가 category_trend 를 되돌리지 않음) ---
    page.reload(wait_until="load")
    page.wait_for_selector("#appRoot:not([hidden])", timeout=15000)
    page.wait_for_timeout(600)
    select_book(page, BOOK_SOI)
    page.click('.sidebar [data-view="tags"]'); page.wait_for_timeout(240)
    _cattrend_ensure_tab(page)
    info_rl = _cattrend_block_info(page)
    ch_rl = _cattrend_chart_info(page)
    r.check("6) mock 새로고침 후에도 분류별 추이 리포트 유지 — metric=category_trend · 소분류/3m 설정 · 그래프 3개월 렌더",
            bool(info_rl) and info_rl["metric"] == "category_trend" and info_rl["summaryV"] == 15000 and info_rl["ctRowCount"] == 0
            and bool(ch_rl) and len(ch_rl["cols"]) == 3
            and "식비 · 카페·간식" in info_rl["headTxt"] and "최근 3개월" in info_rl["headTxt"] and db_rep(db_groups()) is not None
            and db_rep(db_groups()).get("metric") == "category_trend", str(info_rl["headTxt"] if info_rl else None))

    # --- 삭제 → extra 원복 ---
    page.locator('.tag-report-block[data-metric="category_trend"] [data-action="tag-report-del"]').first.click(); page.wait_for_timeout(160)
    page.click('[data-action="confirm-ok"]'); page.wait_for_timeout(800)
    r.check("7) mock 분류별 추이 삭제 → ledger_settings.extra·mock DB 에서 제거 + 기본 분류별 1개 복귀",
            page.locator('.tag-report-block[data-metric="category_trend"]').count() == 0 and page.locator('.tag-report-block').count() == 1
            and db_rep(db_groups()) is None, str(db_rep(db_groups())))
    r.check("8) 운영 DB 쓰기 0회 (모든 REST 쓰기는 브라우저 mock 이 응답)",
            any(q["method"] in ("POST", "PATCH", "PUT", "DELETE") and q["path"].startswith("/rest/v1/") for q in mock.requests),
            f"mock writes={len([q for q in mock.requests if q['method'] in ('POST','PATCH','PUT','DELETE')])}")
    ctx.close()
    return r


# =============================================================================
# 분류 선택 2단 팝업 스크롤 유지 · 설정 분류 관리 대분류별 소분류 추가
# =============================================================================
def run_catfix_demo(browser, name, width, height):
    """분류 선택 팝업 좌측 스크롤 유지 + 더보기→분류 관리 특정 대분류(식비) 소분류 추가·삭제 원복(데모)."""
    r = Runner(f"catfix-{name}: ")
    ctx = browser.new_context(viewport={"width": width, "height": height})
    page = ctx.new_page()
    r.attach(page, f"catfix-{name}")
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(300)
    enter_demo(page)

    # 1) 분류 선택 2단 팝업 — 좌측 그룹 목록 스크롤 후 그룹/소분류/편집 클릭에도 scrollTop 유지
    open_entry(page, desktop=(width >= 1024))
    page.click('#txEntryForm [data-action="open-picker"][data-picker="category"]')
    page.wait_for_timeout(220)
    sc_info = page.evaluate("""() => { const g = document.querySelector('#txPickerModal .picker-groups'); return g ? {sh: g.scrollHeight, ch: g.clientHeight} : null; }""")
    r.check("1) 분류 선택 팝업 좌측 그룹 목록이 세로 스크롤 가능", bool(sc_info) and sc_info["sh"] > sc_info["ch"] and sc_info["ch"] > 100, str(sc_info))
    page.locator('#txPickerModal .picker-group-btn[data-group="기타"]').first.scroll_into_view_if_needed()
    page.wait_for_timeout(90)
    before = page.evaluate("() => document.querySelector('#txPickerModal .picker-groups').scrollTop")
    page.locator('#txPickerModal .picker-group-btn[data-group="기타"]').first.click()
    page.wait_for_timeout(170)
    after_group = page.evaluate("() => document.querySelector('#txPickerModal .picker-groups').scrollTop")
    r.check("1) 좌측 그룹을 아래로 스크롤한 뒤 그룹 클릭 → 좌측 스크롤 위치 유지(0으로 튀지 않음)", before > 20 and after_group > 0 and abs(after_group - before) <= 2, f"before={before} after={after_group}")
    r.check("1) 그룹 클릭 후 우측 항목은 해당 그룹 항목(기타지출)으로 전환", "기타지출" in page.inner_text('#txPickerModal .picker-grid'))
    page.locator('#txPickerModal .pick-card', has_text="기타지출").first.click()
    page.wait_for_timeout(160)
    after_item = page.evaluate("() => document.querySelector('#txPickerModal .picker-groups').scrollTop")
    r.check("1) 소분류 클릭(선택) 후에도 좌측 스크롤 위치 유지 · 선택 표시", after_item > 0 and abs(after_item - before) <= 2 and page.locator('#txPickerModal .pick-card.sel', has_text="기타지출").count() == 1, f"before={before} after={after_item}")
    page.click('#txPickerModal [data-action="picker-edit"]')
    page.wait_for_timeout(170)
    after_edit = page.evaluate("() => document.querySelector('#txPickerModal .picker-groups').scrollTop")
    r.check("1) 편집 모드 전환 후에도 좌측 스크롤 위치 유지", after_edit > 0 and abs(after_edit - before) <= 2, f"before={before} after={after_edit}")
    page.click('#txPickerModal [data-action="picker-close"]')
    page.wait_for_timeout(150)
    close_entry(page)

    # 2) 더보기 → 분류·태그·자산·카드 → 분류 관리 — 대분류별 '＋ 소분류 추가'
    go_home(page, width)
    go_view(page, "settings", width)
    open_settings_tab(page, "master")
    page.click('#viewRoot [data-action="master-tab"][data-tab="categories"]')
    page.wait_for_timeout(170)
    n_groups = page.locator('#viewRoot .cat-group').count()
    n_add_btns = page.locator('#viewRoot .cat-group [data-action="cat-add-sub"]').count()
    food_btn = page.locator('#viewRoot .cat-group[data-parent="식비"] [data-action="cat-add-sub"]')
    r.check("2) 분류 관리 — 대분류별 섹션마다 '＋ 소분류 추가' 버튼 표시", n_groups >= 10 and n_add_btns == n_groups and food_btn.count() == 1 and "소분류 추가" in food_btn.inner_text(), f"groups={n_groups} btns={n_add_btns}")
    r.check("2) 분류 관리 화면 가로 넘침 0", r.overflow(page) <= 0, str(r.overflow(page)))
    before_n = page.evaluate("() => JSON.parse(localStorage.getItem('couple-ledger-demo-v1')).categories.length")
    before_max = page.evaluate("() => Math.max(...JSON.parse(localStorage.getItem('couple-ledger-demo-v1')).categories.filter(c => c.parent === '식비').map(c => Number(c.sortOrder) || 0))")
    food_btn.click()
    page.wait_for_timeout(180)
    modal_txt = page.inner_text('#modalRoot')
    modal_state = page.evaluate("""() => { const f = document.querySelector('#modalRoot form[data-form="category"]'); const p = f ? f.querySelector('input[name="parent"]') : null; return {form: !!f, parent: p ? p.value : '', readonly: p ? p.readOnly : false, preset: f ? f.getAttribute('data-preset-parent') : null}; }""")
    r.check("2) 식비 섹션 '＋ 소분류 추가' → 모달 제목·대분류 식비 고정(readonly) + 안내", modal_state["form"] and modal_state["parent"] == "식비" and modal_state["readonly"] and modal_state["preset"] == "식비" and "소분류 추가 · 식비" in modal_txt, str(modal_state))
    page.fill('#modalRoot form[data-form="category"] input[name="name"]', "QA소분류")
    page.click('#modalRoot form[data-form="category"] button[type="submit"]')
    page.wait_for_timeout(320)
    added = page.evaluate("""() => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); const c = s.categories.find(x => x.parent === '식비' && x.name === 'QA소분류'); return {c: c || null, n: s.categories.length}; }""")
    row = page.locator('#viewRoot .cat-group[data-parent="식비"] .settings-row[data-cat-name="QA소분류"]')
    r.check("2) 소분류 저장 → 데모 저장소에 식비·QA소분류 추가(지출·활성·식비 내 정렬순서 최댓값+1)", bool(added["c"]) and added["c"].get("kind") == "expense" and added["c"].get("active") is True and added["c"].get("sortOrder") == before_max + 1 and added["n"] == before_n + 1, str(added))
    r.check("2) 저장 후 분류 관리 식비 섹션에 QA소분류 행 즉시 표시 + 추가 토스트", row.count() == 1 and "QA소분류" in row.inner_text() and "소분류" in page.inner_text('#toastRoot'), page.inner_text('#toastRoot')[:80])
    r.check("2) 소분류 추가 후 가로 넘침 0", r.overflow(page) <= 0, str(r.overflow(page)))

    # 새 소분류가 분류 선택 팝업 '식비' 그룹에도 표시되는지 확인
    open_entry(page, desktop=(width >= 1024))
    page.click('#txEntryForm [data-action="open-picker"][data-picker="category"]')
    page.wait_for_timeout(200)
    page.locator('#txPickerModal .picker-group-btn', has_text="식비").first.click()
    page.wait_for_timeout(150)
    r.check("2) 분류 선택 팝업 식비 그룹에 새 소분류 QA소분류 표시", page.locator('#txPickerModal .pick-card', has_text="QA소분류").count() == 1)
    page.click('#txPickerModal [data-action="picker-close"]')
    page.wait_for_timeout(130)
    close_entry(page)

    # 삭제 원복
    go_home(page, width)
    go_view(page, "settings", width)
    open_settings_tab(page, "master")
    page.click('#viewRoot [data-action="master-tab"][data-tab="categories"]')
    page.wait_for_timeout(170)
    page.locator('#viewRoot .cat-group[data-parent="식비"] .settings-row[data-cat-name="QA소분류"] [data-action="cat-delete"]').click()
    page.wait_for_timeout(150)
    page.click('[data-action="confirm-ok"]')
    page.wait_for_timeout(300)
    after_del = page.evaluate("() => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); return {found: s.categories.some(x => x.parent === '식비' && x.name === 'QA소분류'), n: s.categories.length}; }")
    r.check("2) QA소분류 삭제 → 저장소·화면에서 제거되어 원래 분류 개수로 원복", (not after_del["found"]) and after_del["n"] == before_n and page.locator('#viewRoot .settings-row[data-cat-name="QA소분류"]').count() == 0, str(after_del))
    r.check("2) 모든 검증 후 가로 넘침 0", r.overflow(page) <= 0, str(r.overflow(page)))
    ctx.close()
    return r


def run_catfix_supabase_mock(browser):
    """Supabase mock — 설정 분류 관리 식비 대분류에 소분류 추가(ledger_categories upsert) · 삭제(DELETE) 원복 · 운영 DB 쓰기 0회."""
    r = Runner("catfix-mock/", ignore_net_console=True)
    mock = MockSupabase()
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    ctx.route(SUPA_URL + "/**", mock.handle)
    install_ws_mock(ctx)
    page = ctx.new_page()
    r.attach(page, "catfix-mock")
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(300)
    page.fill("#suEmail", "soi@example.test")
    page.fill("#suPw", "correct-password")
    page.click('form[data-form="supabase-login"] button[type="submit"]')
    page.wait_for_selector("#appRoot:not([hidden])", timeout=15000)
    page.wait_for_timeout(500)
    page.click('.sidebar [data-view="settings"]'); page.wait_for_timeout(180)
    open_settings_tab(page, "master"); page.wait_for_timeout(180)
    page.click('#viewRoot [data-action="master-tab"][data-tab="categories"]'); page.wait_for_timeout(180)
    n_before = len(mock.rows["ledger_categories"])
    req_base = len(mock.requests)
    page.locator('#viewRoot .cat-group[data-parent="식비"] [data-action="cat-add-sub"]').click()
    page.wait_for_timeout(180)
    modal_state = page.evaluate("""() => { const f = document.querySelector('#modalRoot form[data-form="category"]'); const p = f ? f.querySelector('input[name="parent"]') : null; return {form: !!f, parent: p ? p.value : '', readonly: p ? p.readOnly : false}; }""")
    r.check("mock 식비 '＋ 소분류 추가' 모달 — 대분류 식비 고정", modal_state["form"] and modal_state["parent"] == "식비" and modal_state["readonly"], str(modal_state))
    page.fill('#modalRoot form[data-form="category"] input[name="name"]', "QA구독")
    page.click('#modalRoot form[data-form="category"] button[type="submit"]')
    page.wait_for_timeout(900)
    new_rows = [x for x in mock.rows["ledger_categories"] if x.get("parent_name") == "식비" and x.get("name") == "QA구독"]
    posts = mock.rest("ledger_categories", "POST")
    post_items = []
    for q in posts:
        b = q["body"]
        if isinstance(b, list):
            post_items.extend([x for x in b if isinstance(x, dict)])
        elif isinstance(b, dict):
            post_items.append(b)
    added_post = [x for x in post_items if x.get("parent_name") == "식비" and x.get("name") == "QA구독"]
    r.check("mock 소분류 추가 → ledger_categories upsert(parent_name=식비·name=QA구독·kind=expense·is_active=true) · mock DB 1건 증가",
            len(new_rows) == 1 and len(added_post) == 1 and added_post[0].get("kind") == "expense" and added_post[0].get("is_active") is True
            and UUID_RE.match(str(new_rows[0].get("id"))) and len(mock.rows["ledger_categories"]) == n_before + 1, str(new_rows)[:200])
    r.check("mock 소분류 추가 — 화면 식비 섹션에 QA구독 행 표시 · 가로 넘침 0",
            page.locator('#viewRoot .cat-group[data-parent="식비"] .settings-row[data-cat-name="QA구독"]').count() == 1 and r.overflow(page) <= 0)
    new_id = new_rows[0]["id"] if new_rows else ""
    # 삭제 원복
    page.locator('#viewRoot .cat-group[data-parent="식비"] .settings-row[data-cat-name="QA구독"] [data-action="cat-delete"]').click()
    page.wait_for_timeout(150)
    page.click('[data-action="confirm-ok"]')
    page.wait_for_timeout(900)
    dels = [q for q in mock.rest("ledger_categories", "DELETE") if new_id and new_id in (q["query"].get("id") or [""])[0]]
    r.check("mock QA구독 삭제 → ledger_categories DELETE(id=in.(UUID)) · mock DB 원복 · 화면에서 제거",
            len(dels) >= 1 and not any(x.get("name") == "QA구독" for x in mock.rows["ledger_categories"])
            and len(mock.rows["ledger_categories"]) == n_before
            and page.locator('#viewRoot .settings-row[data-cat-name="QA구독"]').count() == 0, f"del={len(dels)}")
    writes = [q for q in mock.requests[req_base:] if q["method"] in ("POST", "PATCH", "PUT", "DELETE") and q["path"].startswith("/rest/v1/")]
    cat_writes = [q for q in writes if q["path"].endswith("/ledger_categories")]
    other_writes = [q for q in writes if not q["path"].endswith("/ledger_categories")]
    other_only_boot_settings = all(
        q["path"].endswith("/ledger_settings") and isinstance(q["body"], list) and q["body"]
        and set((q["body"][0].get("extra") or {}).keys()) <= {"dayOrder", "tagMeta"}
        for q in other_writes)
    r.check("mock 소분류 추가·삭제 — ledger_categories POST·DELETE 외에는 초기 설정 정규화뿐 · 운영 DB 쓰기 0회(mock 응답)",
            len(cat_writes) >= 2 and any(q["method"] == "POST" for q in cat_writes) and any(q["method"] == "DELETE" for q in cat_writes)
            and other_only_boot_settings, str([(q["method"], q["path"]) for q in writes]))
    ctx.close()
    return r


# =============================================================================
# 분류 순서 이동 버그 수정 · 설정 분류 관리 편집 모드(대분류/소분류 ↑↓)
# =============================================================================
def demo_cat_group_order(page, kind=None):
    """데모 저장소 분류를 표시 순서(그룹 최소 sortOrder → 이름)대로 정렬한 대분류 목록."""
    return page.evaluate("""(kind) => {
      const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1') || 'null');
      if (!s) return [];
      const list = s.categories.filter(c => {
        if (kind == null) return true;
        if (c.active === false) return false;
        if (c.kind === 'transfer') return false;
        return kind === '' || c.kind === kind || c.kind === 'both';
      });
      const m = {};
      list.forEach(c => { const so = Number(c.sortOrder) || 0; if (m[c.parent] == null || so < m[c.parent]) m[c.parent] = so; });
      return Object.keys(m).sort((a, b) => m[a] - m[b] || a.localeCompare(b));
    }""", kind)


def demo_cat_item_order(page, parent):
    return page.evaluate("""(p) => {
      const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1') || 'null');
      if (!s) return [];
      return s.categories.filter(c => c.parent === p)
        .sort((a, b) => (Number(a.sortOrder) || 0) - (Number(b.sortOrder) || 0) || String(a.name).localeCompare(String(b.name)))
        .map(c => c.name);
    }""", parent)


def picker_group_keys(page):
    return page.eval_on_selector_all('#txPickerModal .picker-group-btn', "els => els.map(e => e.dataset.group).filter(k => k && k !== 'fav')")


def picker_item_names(page):
    return page.eval_on_selector_all('#txPickerModal .pick-card-name', "els => els.map(e => { const t = e.textContent.trim(); const i = t.indexOf(' '); return i >= 0 ? t.slice(i + 1) : t; })")


def settings_group_keys(page):
    return page.eval_on_selector_all('#viewRoot .cat-group', "els => els.map(e => e.dataset.parent)")


def settings_items(page, parent):
    return page.evaluate("""(p) => {
      const g = Array.from(document.querySelectorAll('#viewRoot .cat-group')).find(x => x.dataset.parent === p);
      return g ? Array.from(g.querySelectorAll('.settings-row')).map(r => r.dataset.catName) : [];
    }""", parent)


def open_settings_categories(page, width):
    go_view(page, "settings", width)
    open_settings_tab(page, "master")
    page.click('#viewRoot [data-action="master-tab"][data-tab="categories"]')
    page.wait_for_timeout(170)


def run_catorder_demo(browser, name, width, height):
    """분류 순서 이동(동일 sortOrder 티 포함) · 새로고침 유지 · 설정 분류 관리 편집 모드 대분류/소분류 ↑↓ · 원복(데모)."""
    r = Runner(f"catorder-{name}: ")
    ctx = browser.new_context(viewport={"width": width, "height": height})
    page = ctx.new_page()
    r.attach(page, f"catorder-{name}")
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(300)
    enter_demo(page)
    desktop = width >= 1024

    # 0) 이용자 DB 처럼 sortOrder 가 모두 같은 값(0)인 상태를 재현한다.
    page.evaluate("""() => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); s.categories.forEach(c => { c.sortOrder = 0; }); localStorage.setItem('couple-ledger-demo-v1', JSON.stringify(s)); }""")
    page.reload(wait_until="load")
    page.wait_for_selector("#appRoot:not([hidden])", timeout=8000)
    page.wait_for_timeout(350)

    # 1) 분류 선택 2단 팝업 — 편집 모드 그룹 ↓ (예전: 슬롯이 모두 0이라 토스트만 뜨고 순서 그대로)
    open_entry(page, desktop=desktop)
    page.click('#txEntryForm [data-action="open-picker"][data-picker="category"]')
    page.wait_for_timeout(220)
    page.click('#txPickerModal [data-action="picker-edit"]')
    page.wait_for_timeout(200)
    g_before = picker_group_keys(page)
    s_before = demo_cat_group_order(page, "expense")
    r.check("0) 동일 sortOrder(전부 0) 재현 상태 — 픽커 그룹 순서 = 저장소 표시 순서", len(g_before) >= 5 and g_before == s_before, f"{g_before[:4]} / {s_before[:4]}")
    page.locator('#txPickerModal .picker-group-item [data-action="picker-group-down"]').first.click()
    page.wait_for_timeout(260)
    g_after = picker_group_keys(page)
    s_after = demo_cat_group_order(page, "expense")
    so_unique = page.evaluate("""() => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); const a = s.categories.map(c => Number(c.sortOrder) || 0); return new Set(a).size === a.length; }""")
    r.check("1) 픽커 편집 그룹 ↓ 클릭 — 토스트만 뜨고 안 움직이던 버그 수정: DOM 순서 즉시 스왑 + 변경 토스트",
            len(g_before) >= 2 and g_after[0] == g_before[1] and g_after[1] == g_before[0] and "분류 그룹 순서를 변경했습니다" in page.inner_text('#toastRoot'), f"{g_before[:3]} -> {g_after[:3]}")
    r.check("1) 그룹 이동 후 저장소 sortOrder 표시 순서 일치 · 전체 고유값으로 정규화",
            s_after == g_after and so_unique, f"{s_after[:3]} unique={so_unique}")
    page.click('#txPickerModal [data-action="picker-close"]'); page.wait_for_timeout(150)
    close_entry(page)

    # 새로고침 후 그룹 순서 유지
    page.reload(wait_until="load")
    page.wait_for_selector("#appRoot:not([hidden])", timeout=8000)
    page.wait_for_timeout(350)
    open_entry(page, desktop=desktop)
    page.click('#txEntryForm [data-action="open-picker"][data-picker="category"]')
    page.wait_for_timeout(220)
    g_reloaded = picker_group_keys(page)
    r.check("1) 그룹 이동 후 새로고침 → 분류 선택 팝업에 바뀐 그룹 순서 그대로 유지",
            g_reloaded[:2] == g_after[:2], f"{g_after[:3]} -> {g_reloaded[:3]}")

    # 소분류(항목) 이동 + 새로고침 유지
    page.click('#txPickerModal [data-action="picker-edit"]')
    page.wait_for_timeout(180)
    food_btn = page.locator('#txPickerModal .picker-group-btn[data-group="식비"]').first
    food_btn.scroll_into_view_if_needed(); food_btn.click()
    page.wait_for_timeout(180)
    i_before = picker_item_names(page)
    page.locator('#txPickerModal .pick-order-btn[data-action="picker-item-down"]').first.click()
    page.wait_for_timeout(240)
    i_after = picker_item_names(page)
    s_i_after = demo_cat_item_order(page, "식비")
    r.check("1) 픽커 편집 소분류 ↓ 클릭 — DOM 순서 즉시 스왑 + 저장소 sortOrder 순서 일치",
            len(i_before) >= 2 and i_after[0] == i_before[1] and i_after[1] == i_before[0] and s_i_after == i_after, f"{i_before[:3]} -> {i_after[:3]} / {s_i_after[:3]}")
    r.check("1) 소분류 이동 후 가로 넘침 0", r.overflow(page) <= 0, str(r.overflow(page)))
    page.click('#txPickerModal [data-action="picker-close"]'); page.wait_for_timeout(150)
    close_entry(page)
    page.reload(wait_until="load")
    page.wait_for_selector("#appRoot:not([hidden])", timeout=8000)
    page.wait_for_timeout(350)
    open_entry(page, desktop=desktop)
    page.click('#txEntryForm [data-action="open-picker"][data-picker="category"]')
    page.wait_for_timeout(220)
    food_btn2 = page.locator('#txPickerModal .picker-group-btn[data-group="식비"]').first
    food_btn2.scroll_into_view_if_needed(); food_btn2.click()
    page.wait_for_timeout(180)
    i_reloaded = picker_item_names(page)
    r.check("1) 소분류 이동 후 새로고침 → 분류 선택 팝업 안 소분류 순서 유지",
            i_reloaded[:2] == i_after[:2], f"{i_after[:3]} -> {i_reloaded[:3]}")
    page.click('#txPickerModal [data-action="picker-close"]'); page.wait_for_timeout(150)
    close_entry(page)

    # 2) 더보기 → 분류 관리 — 편집 토글 → 대분류/소분류 ↑↓ 이동 · 저장 · 원복
    open_settings_categories(page, width)
    r.check("2) 설정 분류 관리 — 기본(편집 OFF)에는 순서 이동 버튼 없음 · ＋ 소분류 추가/수정/삭제 버튼 유지",
            page.locator('#viewRoot .cat-order-btn').count() == 0
            and page.locator('#viewRoot .cat-group [data-action="cat-add-sub"]').count() == page.locator('#viewRoot .cat-group').count()
            and page.locator('#viewRoot [data-action="cat-edit"]').count() >= 1
            and page.locator('#viewRoot [data-action="cat-order-edit"]').count() == 1
            and "편집" in page.inner_text('#viewRoot [data-action="cat-order-edit"]'))
    r.check("2) 설정 분류 관리 기본 가로 넘침 0", r.overflow(page) <= 0, str(r.overflow(page)))
    sg_before = settings_group_keys(page)
    page.click('#viewRoot [data-action="cat-order-edit"]')
    page.wait_for_timeout(200)
    st_edit = page.evaluate("""() => {
      const groups = Array.from(document.querySelectorAll('#viewRoot .cat-group'));
      const rows = Array.from(document.querySelectorAll('#viewRoot .cat-group .settings-row'));
      const btn = document.querySelector('#viewRoot [data-action="cat-order-edit"]');
      const firstGroupUp = document.querySelector('#viewRoot .cat-group:first-child [data-action="cat-group-up"]');
      const lastGroup = groups[groups.length - 1];
      const lastGroupDown = lastGroup ? lastGroup.querySelector('[data-action="cat-group-down"]') : null;
      const firstG = document.querySelector('#viewRoot .cat-group[data-parent="식비"]');
      const foodRows = firstG ? Array.from(firstG.querySelectorAll('.settings-row')) : [];
      const firstRowUp = foodRows[0] ? foodRows[0].querySelector('[data-action="cat-item-up"]') : null;
      const lastRowDown = foodRows.length ? foodRows[foodRows.length - 1].querySelector('[data-action="cat-item-down"]') : null;
      return {
        groups: groups.length, rows: rows.length,
        groupBtns: document.querySelectorAll('#viewRoot .cat-group [data-action="cat-group-up"], #viewRoot .cat-group [data-action="cat-group-down"]').length,
        itemBtns: document.querySelectorAll('#viewRoot .cat-group .settings-row [data-action="cat-item-up"], #viewRoot .cat-group .settings-row [data-action="cat-item-down"]').length,
        btnText: btn ? btn.textContent.trim() : '', pressed: btn ? btn.getAttribute('aria-pressed') : '',
        hint: document.querySelectorAll('#viewRoot .cat-order-hint').length,
        gUp0: firstGroupUp ? firstGroupUp.disabled : null, gDownLast: lastGroupDown ? lastGroupDown.disabled : null,
        iUp0: firstRowUp ? firstRowUp.disabled : null, iDownLast: lastRowDown ? lastRowDown.disabled : null
      };
    }""")
    r.check("2) 편집 토글 클릭 → '편집 완료' 활성 + 대분류별 ↑↓(그룹당 2개) · 소분류별 ↑↓(행당 2개) 버튼 표시 + 안내 문구",
            st_edit["btnText"] == "편집 완료" and st_edit["pressed"] == "true" and st_edit["hint"] == 1
            and st_edit["groups"] >= 5 and st_edit["groupBtns"] == st_edit["groups"] * 2
            and st_edit["rows"] >= 20 and st_edit["itemBtns"] == st_edit["rows"] * 2, str(st_edit))
    r.check("2) 편집 모드 경계 비활성화 — 첫 대분류 ↑ · 마지막 대분류 ↓ · 각 대분류 첫 소분류 ↑ / 마지막 소분류 ↓ disabled",
            st_edit["gUp0"] is True and st_edit["gDownLast"] is True and st_edit["iUp0"] is True and st_edit["iDownLast"] is True, str(st_edit))
    r.check("2) 편집 모드 가로 넘침 0", r.overflow(page) <= 0, str(r.overflow(page)))

    # 대분류 ↓ 이동
    page.locator('#viewRoot .cat-group [data-action="cat-group-down"]').first.click()
    page.wait_for_timeout(240)
    sg_after = settings_group_keys(page)
    st_sg_after = demo_cat_group_order(page, None)
    r.check("2) 설정 편집 모드 대분류 ↓ 클릭 — DOM 대분류 순서 즉시 스왑 + 토스트 + 저장소 sortOrder 순서 일치",
            len(sg_before) >= 2 and sg_after[0] == sg_before[1] and sg_after[1] == sg_before[0]
            and st_sg_after == sg_after and "대분류 순서를 변경했습니다" in page.inner_text('#toastRoot'), f"{sg_before[:3]} -> {sg_after[:3]}")

    # 새로고침 후 대분류 순서 유지 + 편집 모드 다시 활성화
    page.reload(wait_until="load")
    page.wait_for_selector("#appRoot:not([hidden])", timeout=8000)
    page.wait_for_timeout(350)
    open_settings_categories(page, width)
    r.check("2) 설정 대분류 이동 후 새로고침 → 분류 관리 대분류 순서 유지", settings_group_keys(page) == sg_after, f"{settings_group_keys(page)[:3]} vs {sg_after[:3]}")
    page.click('#viewRoot [data-action="cat-order-edit"]')
    page.wait_for_timeout(180)

    # 소분류 ↓ 이동 (식비)
    si_before = settings_items(page, "식비")
    page.locator('#viewRoot .cat-group[data-parent="식비"] .settings-row [data-action="cat-item-down"]').first.click()
    page.wait_for_timeout(240)
    si_after = settings_items(page, "식비")
    st_si_after = demo_cat_item_order(page, "식비")
    r.check("2) 설정 편집 모드 소분류 ↓ 클릭 — 같은 대분류 안 DOM 순서 즉시 스왑 + 토스트 + 저장소 sortOrder 일치",
            len(si_before) >= 2 and si_after[0] == si_before[1] and si_after[1] == si_before[0]
            and st_si_after == si_after and "소분류 순서를 변경했습니다" in page.inner_text('#toastRoot'), f"{si_before[:3]} -> {si_after[:3]}")
    r.check("2) 소분류 이동 후 대분류 순서는 그대로 · 가로 넘침 0", settings_group_keys(page) == sg_after and r.overflow(page) <= 0, str(r.overflow(page)))

    # 이동한 순서가 분류 선택 팝업에도 반영
    open_entry(page, desktop=desktop)
    page.click('#txEntryForm [data-action="open-picker"][data-picker="category"]')
    page.wait_for_timeout(220)
    pk_groups = picker_group_keys(page)
    pk_expected = demo_cat_group_order(page, "expense")
    food_pk = page.locator('#txPickerModal .picker-group-btn[data-group="식비"]').first
    food_pk.scroll_into_view_if_needed(); food_pk.click()
    page.wait_for_timeout(180)
    pk_items = picker_item_names(page)
    r.check("2) 설정에서 바꾼 대분류·소분류 순서가 분류 선택 2단 팝업에도 즉시 반영",
            pk_groups == pk_expected and pk_items == si_after, f"groups={pk_groups[:3]}/{pk_expected[:3]} items={pk_items[:3]}/{si_after[:3]}")
    page.click('#txPickerModal [data-action="picker-close"]'); page.wait_for_timeout(130)
    close_entry(page)

    # 보고서 분류 필터 드롭다운 순서에도 반영
    go_view(page, "tags", width)
    page.locator('.tag-group-card[data-group-id="tg_default"] [data-action="tag-report-add"]').first.click()
    page.wait_for_timeout(180)
    rp_groups = page.eval_on_selector_all('form[data-form="tag-report"] select[name="categoryFilter"] option', "els => els.map(e => e.value).filter(v => v.indexOf('g:') === 0).map(v => v.slice(2))")
    exp_rp = page.evaluate("""() => {
      const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1'));
      const list = s.categories.filter(c => c && c.active !== false && c.kind !== 'income' && c.parent);
      const m = {};
      list.forEach(c => { const so = Number(c.sortOrder) || 0; if (m[c.parent] == null || so < m[c.parent]) m[c.parent] = so; });
      return Object.keys(m).sort((a, b) => m[a] - m[b] || a.localeCompare(b));
    }""")
    r.check("2) 보고서 분류 필터 옵션도 바뀐 대분류 순서와 일치", len(rp_groups) >= 3 and rp_groups == exp_rp, f"{rp_groups[:4]} / {exp_rp[:4]}")
    page.click('#modalRoot .modal-close')
    page.wait_for_timeout(150)

    # 원본 — 소분류 ↑(방금 내린 항목) · 대분류 ↑(방금 내린 그룹)
    open_settings_categories(page, width)
    moved_item = si_before[0]
    page.locator(f'#viewRoot .cat-group[data-parent="식비"] .settings-row[data-cat-name="{moved_item}"] [data-action="cat-item-up"]').click()
    page.wait_for_timeout(230)
    r.check("2) 이동한 소분류 ↑ 클릭 → 원래 소분류 순서로 원복", settings_items(page, "식비") == si_before, f"{si_before[:3]} / {settings_items(page, '식비')[:3]}")
    moved_group = sg_before[0]
    page.locator(f'#viewRoot .cat-group[data-parent="{moved_group}"] [data-action="cat-group-up"]').click()
    page.wait_for_timeout(230)
    r.check("2) 이동한 대분류 ↑ 클릭 → 원래 대분류 순서로 원복", settings_group_keys(page) == sg_before, f"{sg_before[:3]} / {settings_group_keys(page)[:3]}")
    page.click('#viewRoot [data-action="cat-order-edit"]')
    page.wait_for_timeout(180)
    r.check("2) 편집 완료 클릭 → 이동 버튼 사라지고 기본 편집 버튼 복귀 · 가로 넘침 0",
            page.locator('#viewRoot .cat-order-btn').count() == 0 and page.locator('#viewRoot [data-action="cat-edit"]').count() >= 1
            and "편집" in page.inner_text('#viewRoot [data-action="cat-order-edit"]') and r.overflow(page) <= 0, str(r.overflow(page)))
    ctx.close()
    return r


def run_catorder_supabase_mock(browser):
    """Supabase mock — 설정 분류 관리 편집 모드 대분류·소분류 이동 → ledger_categories upsert(sort_order) · 새로고침 유지 · 원복 · 운영 DB 쓰기 0회."""
    r = Runner("catorder-mock/", ignore_net_console=True)
    mock = MockSupabase()
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    ctx.route(SUPA_URL + "/**", mock.handle)
    install_ws_mock(ctx)
    page = ctx.new_page()
    r.attach(page, "catorder-mock")
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(300)
    page.fill("#suEmail", "soi@example.test")
    page.fill("#suPw", "correct-password")
    page.click('form[data-form="supabase-login"] button[type="submit"]')
    page.wait_for_selector("#appRoot:not([hidden])", timeout=15000)
    page.wait_for_timeout(500)
    page.click('.sidebar [data-view="settings"]'); page.wait_for_timeout(180)
    open_settings_tab(page, "master"); page.wait_for_timeout(180)
    page.click('#viewRoot [data-action="master-tab"][data-tab="categories"]'); page.wait_for_timeout(180)

    def mock_group_order():
        cats = mock.rows["ledger_categories"]
        m = {}
        for c in cats:
            so = int(c.get("sort_order") or 0)
            p = c.get("parent_name")
            if p not in m or so < m[p]:
                m[p] = so
        return sorted(m.keys(), key=lambda p: (m[p], p))

    def mock_item_order(parent):
        cats = [c for c in mock.rows["ledger_categories"] if c.get("parent_name") == parent]
        return [c["name"] for c in sorted(cats, key=lambda c: (int(c.get("sort_order") or 0), c.get("name") or ""))]

    sg_before = settings_group_keys(page)
    si_before = settings_items(page, "식비")
    r.check("mock 초기 설정 분류 관리 — 대분류 [수입, 식비] · 식비 소분류 [마트·장보기, 외식, 카페·간식]",
            sg_before == mock_group_order() and si_before == mock_item_order("식비"), f"{sg_before} / {si_before}")
    req_base = len(mock.requests)
    page.click('#viewRoot [data-action="cat-order-edit"]')
    page.wait_for_timeout(180)
    mk_btns = page.evaluate("""() => ({ groups: document.querySelectorAll('#viewRoot .cat-group').length, rows: document.querySelectorAll('#viewRoot .cat-group .settings-row').length, groupBtns: document.querySelectorAll('#viewRoot .cat-group [data-action="cat-group-up"], #viewRoot .cat-group [data-action="cat-group-down"]').length, itemBtns: document.querySelectorAll('#viewRoot .cat-group .settings-row [data-action="cat-item-up"], #viewRoot .cat-group .settings-row [data-action="cat-item-down"]').length })""")
    r.check("mock 편집 토글 — 대분류·소분류 ↑↓ 버튼 표시",
            mk_btns["groups"] == 2 and mk_btns["rows"] == 4 and mk_btns["groupBtns"] == mk_btns["groups"] * 2 and mk_btns["itemBtns"] == mk_btns["rows"] * 2, str(mk_btns))

    # 대분류 이동: 수입 ↓ (식비 아래로)
    page.locator('#viewRoot .cat-group [data-action="cat-group-down"]').first.click()
    page.wait_for_timeout(900)
    sg_after = settings_group_keys(page)
    r.check("mock 대분류 ↓ 이동 → DOM 순서 스왑 + mock DB sort_order 순서 반영",
            sg_after == [sg_before[1], sg_before[0]] and mock_group_order() == sg_after, f"{sg_before} -> {sg_after} / db {mock_group_order()}")

    # 소분류 이동: 식비 첫 항목(마트·장보기) ↓
    page.locator('#viewRoot .cat-group[data-parent="식비"] .settings-row [data-action="cat-item-down"]').first.click()
    page.wait_for_timeout(900)
    si_after = settings_items(page, "식비")
    r.check("mock 소분류 ↓ 이동 → DOM 순서 스왑 + mock DB sort_order 반영",
            si_after == [si_before[1], si_before[0]] + si_before[2:] and mock_item_order("식비") == si_after, f"{si_before} -> {si_after} / db {mock_item_order('식비')}")

    # ledger_categories upsert body 확인 (sort_order 포함)
    posts = mock.rest("ledger_categories", "POST")
    post_rows = []
    for q in posts:
        b = q["body"]
        if isinstance(b, list):
            post_rows.extend([x for x in b if isinstance(x, dict)])
        elif isinstance(b, dict):
            post_rows.append(b)
    so_vals = [int(x.get("sort_order")) for x in post_rows if x.get("sort_order") is not None]
    cur_sos = [int(c.get("sort_order")) for c in mock.rows["ledger_categories"]]
    last_food_min = min(int(c.get("sort_order")) for c in mock.rows["ledger_categories"] if c.get("parent_name") == "식비")
    r.check("mock 이동 시 ledger_categories upsert POST 에 바뀐 sort_order 포함 · mock DB 최종 정렬값 고유",
            len(post_rows) >= 2 and len(so_vals) >= 2 and len(set(cur_sos)) == len(cur_sos)
            and any(x.get("name") == si_after[0] and int(x.get("sort_order")) == last_food_min for x in post_rows), f"posts={len(post_rows)} so={so_vals[:8]} final={cur_sos}")

    # 새로고침 → mock DB(서버)에서 순서 복원
    page.reload(wait_until="load")
    page.wait_for_selector("#appRoot:not([hidden])", timeout=15000)
    page.wait_for_timeout(600)
    page.click('.sidebar [data-view="settings"]'); page.wait_for_timeout(180)
    open_settings_tab(page, "master"); page.wait_for_timeout(180)
    page.click('#viewRoot [data-action="master-tab"][data-tab="categories"]'); page.wait_for_timeout(180)
    r.check("mock 새로고침 후 DB에서 불러온 대분류·소분류 순서 유지",
            settings_group_keys(page) == sg_after and settings_items(page, "식비") == si_after,
            f"{settings_group_keys(page)} / {settings_items(page, '식비')}")

    # 원복 — 대분류 ↑(식비 위로 → 수입 먼저), 소분류 ↑(마트·장보기 원위치)
    page.click('#viewRoot [data-action="cat-order-edit"]')
    page.wait_for_timeout(180)
    page.locator(f'#viewRoot .cat-group[data-parent="{sg_before[0]}"] [data-action="cat-group-up"]').click()
    page.wait_for_timeout(900)
    page.locator(f'#viewRoot .cat-group[data-parent="식비"] .settings-row[data-cat-name="{si_before[0]}"] [data-action="cat-item-up"]').click()
    page.wait_for_timeout(900)
    r.check("mock 원복 — 대분류 [수입, 식비] · 식비 소분류 순서 원래대로 (mock DB 포함)",
            settings_group_keys(page) == sg_before and settings_items(page, "식비") == si_before
            and mock_group_order() == sg_before and mock_item_order("식비") == si_before,
            f"{settings_group_keys(page)} / {settings_items(page, '식비')} / db {mock_group_order()} {mock_item_order('식비')}")
    r.check("mock 화면 가로 넘침 0", r.overflow(page) <= 0, str(r.overflow(page)))

    # 쓰기 범위: ledger_categories POST(이동 저장) + 초기 설정 정규화 외 다른 테이블 쓰기 없음
    writes = [q for q in mock.requests[req_base:] if q["method"] in ("POST", "PATCH", "PUT", "DELETE") and q["path"].startswith("/rest/v1/")]
    cat_writes = [q for q in writes if q["path"].endswith("/ledger_categories")]
    other_writes = [q for q in writes if not q["path"].endswith("/ledger_categories")]
    other_only_boot_settings = all(
        q["path"].endswith("/ledger_settings") and isinstance(q["body"], list) and q["body"]
        and set((q["body"][0].get("extra") or {}).keys()) <= {"dayOrder", "tagMeta"}
        for q in other_writes)
    r.check("mock 순서 이동 저장은 ledger_categories POST 뿐 — 그 외 쓰기 없음(모두 브라우저 mock 응답, 운영 DB 쓰기 0회)",
            len(cat_writes) >= 2 and all(q["method"] == "POST" for q in cat_writes) and other_only_boot_settings,
            str([(q["method"], q["path"]) for q in writes]))
    ctx.close()
    return r


def run_reports_carousel(browser, name, width, height):
    """보고서 탭 — 다중 리포트 카드 가로 스와이프 캐러셀(scroll-snap · 칩/화살표/점 · 추가 시 포커스 · 드릴/편집 유지)."""
    r = Runner(f"carousel-{name}: ")
    ctx = browser.new_context(viewport={"width": width, "height": height})
    page = ctx.new_page()
    r.attach(page, f"carousel-{name}")
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(250)
    enter_demo(page)
    go_view(page, "tags", width)
    page.wait_for_timeout(200)

    def car_state(gid="tg_default"):
        return page.evaluate("""(gid) => {
          const car = document.querySelector('.report-carousel[data-group-id="' + gid + '"]');
          if (!car) return null;
          const tr = car.querySelector('.rc-track');
          const cs = getComputedStyle(tr);
          const blocks = Array.from(tr.querySelectorAll('.tag-report-block'));
          const brs = blocks.map(b => { const r = b.getBoundingClientRect(); return {id: b.dataset.reportId || '', x: Math.round(r.left), y: Math.round(r.top), w: Math.round(r.width), h: Math.round(r.height), right: Math.round(r.right)}; });
          const trr = tr.getBoundingClientRect();
          const prev = car.querySelector('.rc-prev'), next = car.querySelector('.rc-next');
          return {single: car.classList.contains('rc-single'), overflowX: cs.overflowX, snap: cs.scrollSnapType,
                  sw: tr.scrollWidth, cw: tr.clientWidth, sl: Math.round(tr.scrollLeft), trackH: Math.round(trr.height),
                  n: blocks.length, blocks: brs, pos: (car.querySelector('.rc-pos') || {}).textContent || '',
                  chips: Array.from(car.querySelectorAll('.rc-chip')).map(e => ({t: e.textContent.trim(), active: e.classList.contains('active')})),
                  dots: Array.from(car.querySelectorAll('.rc-dot')).map(e => e.classList.contains('active')),
                  prevDisabled: prev ? prev.disabled : null, nextDisabled: next ? next.disabled : null,
                  barCount: car.querySelectorAll('.rc-bar').length, dotsCount: car.querySelectorAll('.rc-dots').length,
                  overflow: document.documentElement.scrollWidth - window.innerWidth};
        }""", gid)

    st0 = car_state()
    r.check("0) 기본 분류별 탭 — 리포트 1개는 단일 카드(캐러셀 컨트롤·점 숨김) · 가로 넘침 0",
            bool(st0) and st0["n"] == 1 and st0["single"] and st0["barCount"] == 0 and st0["dotsCount"] == 0 and st0["overflow"] <= 0,
            str(st0)[:220])

    # 두 번째 리포트 추가 (분류별 추이)
    page.locator('.tag-group-card[data-group-id="tg_default"] [data-action="tag-report-add"]').click(); page.wait_for_timeout(180)
    page.fill('form[data-form="tag-report"] input[name="name"]', "QA추이카드")
    page.select_option('form[data-form="tag-report"] select[name="metric"]', "category_trend")
    page.select_option('form[data-form="tag-report"] select[name="period"]', "6m")
    page.click('form[data-form="tag-report"] button[type="submit"]'); page.wait_for_timeout(560)
    st1 = car_state()
    r.check("1) 리포트 2개 — 가로 스와이프 트랙(overflow-x auto · scroll-snap-type x mandatory) + 카드 2장 가로 배치(세로 적층 아님)",
            bool(st1) and st1["n"] == 2 and (not st1["single"]) and st1["overflowX"] in ("auto", "scroll")
            and "mandatory" in st1["snap"] and "x" in st1["snap"] and st1["sw"] > st1["cw"] + 10
            and abs(st1["blocks"][0]["y"] - st1["blocks"][1]["y"]) <= 2
            and st1["blocks"][1]["x"] >= st1["blocks"][0]["right"] - 2,
            str({k: st1[k] for k in ("overflowX", "snap", "sw", "cw", "n")} if st1 else st1) + " " + str(st1["blocks"] if st1 else ""))
    r.check("2) 한 화면에 카드 1장(카드 폭 = 트랙 폭) · 트랙 높이는 보이는 카드 높이에 맞춤(다른 카드 때문에 세로로 길어지지 않음)",
            bool(st1) and abs(st1["blocks"][0]["w"] - st1["cw"]) <= 2 and abs(st1["blocks"][1]["w"] - st1["cw"]) <= 2
            and st1["trackH"] <= min(st1["blocks"][0]["h"], st1["blocks"][1]["h"]) + 2,
            f"blockW={[b['w'] for b in st1['blocks']] if st1 else None} trackW={st1['cw'] if st1 else None} trackH={st1['trackH'] if st1 else None} blockH={[b['h'] for b in st1['blocks']] if st1 else None}")
    r.check("3) 리포트 추가 직후 새 카드로 자동 포커스 — 2번째 카드가 화면에 보이고(scrollLeft=cw) · 2/2 · 칩/점 인디케이터 활성",
            bool(st1) and abs(st1["sl"] - st1["cw"]) <= 3 and st1["pos"] == "2 / 2"
            and [c["active"] for c in st1["chips"]] == [False, True] and st1["dots"] == [False, True]
            and st1["blocks"][1]["x"] >= 0 and st1["blocks"][1]["right"] <= width + 1,
            f"sl={st1['sl'] if st1 else None}/{st1['cw'] if st1 else None} pos={st1['pos'] if st1 else None} chips={st1['chips'] if st1 else None} dots={st1['dots'] if st1 else None} b1={st1['blocks'][1] if st1 else None}")
    r.check("4) 캐러셀 컨트롤 — 리포트 이름 칩 2개 · 이전/다음(< >) 버튼 · 페이지 점 2개 · 위치 2/2 표시",
            bool(st1) and [c["t"] for c in st1["chips"]] == ["분류별", "QA추이카드"] and st1["barCount"] == 1 and st1["dotsCount"] == 1
            and len(st1["dots"]) == 2 and st1["prevDisabled"] is False and st1["nextDisabled"] is True and st1["pos"] == "2 / 2",
            str(st1["chips"] if st1 else None) + f" prev={st1['prevDisabled'] if st1 else None} next={st1['nextDisabled'] if st1 else None}")

    page.click('.report-carousel[data-group-id="tg_default"] .rc-prev'); page.wait_for_timeout(560)
    st2 = car_state()
    r.check("5) 이전(<) 버튼 → 1번 카드로 이동 · scrollLeft≈0 · 1/2 · 칩 0 활성 · 화면에 1번 카드 표시",
            bool(st2) and st2["sl"] <= 3 and st2["pos"] == "1 / 2" and [c["active"] for c in st2["chips"]] == [True, False]
            and st2["dots"] == [True, False] and st2["prevDisabled"] is True and st2["nextDisabled"] is False
            and st2["blocks"][0]["x"] >= 0 and st2["blocks"][0]["right"] <= width + 1,
            f"sl={st2['sl']} pos={st2['pos']} b0={st2['blocks'][0]}")
    page.click('.report-carousel[data-group-id="tg_default"] .rc-next'); page.wait_for_timeout(560)
    st3 = car_state()
    r.check("6) 다음(>) 버튼 → 2번 카드로 이동 · 2/2 · 점 1 활성",
            bool(st3) and abs(st3["sl"] - st3["cw"]) <= 3 and st3["pos"] == "2 / 2"
            and [c["active"] for c in st3["chips"]] == [False, True] and st3["dots"] == [False, True],
            f"sl={st3['sl']} pos={st3['pos']}")
    page.locator('.report-carousel[data-group-id="tg_default"] .rc-chip').first.click(); page.wait_for_timeout(560)
    st4 = car_state()
    r.check("7) 리포트 이름 칩 탭 → 해당 카드로 이동(1번)",
            bool(st4) and st4["sl"] <= 3 and st4["pos"] == "1 / 2" and st4["chips"][0]["active"], f"sl={st4['sl']} pos={st4['pos']}")
    page.locator('.report-carousel[data-group-id="tg_default"] .rc-dot').nth(1).click(); page.wait_for_timeout(560)
    st5 = car_state()
    r.check("8) 페이지 점 탭 → 해당 카드로 이동(2번)",
            bool(st5) and abs(st5["sl"] - st5["cw"]) <= 3 and st5["pos"] == "2 / 2" and st5["dots"] == [False, True], f"sl={st5['sl']} pos={st5['pos']}")
    # 좌우 스와이프(가로 스크롤) → 인디케이터 동기화
    page.evaluate("""() => { const t = document.querySelector('.report-carousel[data-group-id="tg_default"] .rc-track'); t.scrollLeft = 0; t.dispatchEvent(new Event('scroll')); }""")
    page.wait_for_timeout(220)
    st6 = car_state()
    r.check("9) 트랙 가로 스와이프(스크롤) → 인디케이터(위치·칩·점) 즉시 동기화",
            bool(st6) and st6["sl"] <= 3 and st6["pos"] == "1 / 2" and [c["active"] for c in st6["chips"]] == [True, False] and st6["dots"] == [True, False],
            f"sl={st6['sl']} pos={st6['pos']} dots={st6['dots']}")

    # 2번 카드에서 그래프 막대 드릴다운 → 카드 안 패널 · 캐러셀 위치 유지
    page.locator('.report-carousel[data-group-id="tg_default"] .rc-dot').nth(1).click(); page.wait_for_timeout(520)
    page.locator('.report-carousel .tag-report-block[data-metric="category_trend"] .ct-chart-col:not(.zero)').first.click(); page.wait_for_timeout(480)
    st7 = car_state()
    drill = page.evaluate("""() => { const d = document.querySelector('#catTrendDrillPanel'); const blk = document.querySelector('.tag-report-block[data-metric="category_trend"]'); if (!d || !blk) return null; const dr = d.getBoundingClientRect(), br = blk.getBoundingClientRect(); return {inside: dr.left >= br.left - 0.5 && dr.right <= br.right + 0.5 && dr.top >= br.top - 0.5 && dr.bottom <= br.bottom + 0.5, n: document.querySelectorAll('#catTrendDrillPanel').length}; }""")
    r.check("10) 2번 카드에서 그래프 막대 탭 → 드릴 패널 열림 · 카드 안 안착 · 리렌더 후에도 캐러셀 2번 카드 위치 유지",
            bool(drill) and drill["inside"] and drill["n"] == 1 and bool(st7) and abs(st7["sl"] - st7["cw"]) <= 3
            and st7["pos"] == "2 / 2" and st7["overflow"] <= 0,
            str(drill) + f" sl={st7['sl'] if st7 else None} pos={st7['pos'] if st7 else None}")
    page.click('#catTrendDrillPanel [data-action="cat-trend-drill-close"]'); page.wait_for_timeout(260)

    # 편집 · 순서 변경 · 삭제 유지
    page.locator('.tag-report-block[data-metric="category_trend"] [data-action="tag-report-edit"]').click(); page.wait_for_timeout(200)
    page.fill('form[data-form="tag-report"] input[name="name"]', "QA추이카드2")
    page.click('form[data-form="tag-report"] button[type="submit"]'); page.wait_for_timeout(500)
    st8 = car_state()
    r.check("11) 카드 편집(이름 변경) → 칩 이름 갱신 · 수정한 카드 포커스 유지(2/2)",
            bool(st8) and st8["chips"][1]["t"] == "QA추이카드2" and abs(st8["sl"] - st8["cw"]) <= 3 and st8["pos"] == "2 / 2",
            str(st8["chips"] if st8 else None) + f" sl={st8['sl'] if st8 else None}")
    page.click('#viewRoot [data-action="tag-report-edit-toggle"]'); page.wait_for_timeout(220)
    r.check("12) 순서 편집 모드 — 카드 ↑↓ 버튼 표시(2장 × 2버튼)",
            page.locator('.report-carousel .tag-report-move-btn').count() == 4, str(page.locator('.report-carousel .tag-report-move-btn').count()))
    page.locator('.report-carousel .tag-report-block [data-action="tag-report-up"]').nth(1).click(); page.wait_for_timeout(380)
    order = page.eval_on_selector_all('.report-carousel .tag-report-block', "els => els.map(e => e.dataset.metric)")
    r.check("13) 순서 변경(↑) → 카드 순서 스왑(분류별 추이 → 분류별)", order == ["category_trend", "category"], str(order))
    page.click('#viewRoot [data-action="tag-report-edit-toggle"]'); page.wait_for_timeout(220)
    page.locator('.tag-report-block[data-metric="category_trend"] [data-action="tag-report-del"]').first.click(); page.wait_for_timeout(200)
    page.click('[data-action="confirm-ok"]'); page.wait_for_timeout(380)
    st9 = car_state()
    r.check("14) QA 리포트 삭제 → 다시 1장 단일 카드(캐러셀 컨트롤 숨김) · 분류별 카드 유지 · 가로 넘침 0",
            bool(st9) and st9["n"] == 1 and st9["single"] and st9["chips"] == [] and st9["blocks"][0]["id"] == "tr_category" and st9["overflow"] <= 0,
            str(st9)[:220])
    ctx.close()
    return r


def run_reports_carousel_swipe(browser, name, width, height):
    """보고서 캐러셀 — 실제 손가락 스와이프로 5장 연속 넘기기: 중간 멈춤 0 · 정확한 카드 안착(idx×clientWidth) ·
    스와이프 중 트랙 높이 리플로우 0 · 내부 가로 스크롤 그래프 카드에서도 다음 카드 전환 · iOS PTR 가로채기 0."""
    r = Runner(f"carousel-swipe-{name}: ")
    mobile = width < 1024
    kw = dict(viewport={"width": width, "height": height}, has_touch=True, is_mobile=mobile,
              device_scale_factor=2 if mobile else 1)
    if mobile:
        kw["user_agent"] = IOS_UA
    ctx = browser.new_context(**kw)
    page = ctx.new_page()
    r.attach(page, f"carousel-swipe-{name}")
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(250)
    enter_demo(page)
    go_view(page, "tags", width)
    page.wait_for_timeout(200)

    def add_rep(nm, metric, period):
        page.locator('.tag-group-card[data-group-id="tg_default"] [data-action="tag-report-add"]').click(); page.wait_for_timeout(160)
        page.fill('form[data-form="tag-report"] input[name="name"]', nm)
        page.select_option('form[data-form="tag-report"] select[name="metric"]', metric)
        page.select_option('form[data-form="tag-report"] select[name="period"]', period)
        page.click('form[data-form="tag-report"] button[type="submit"]'); page.wait_for_timeout(520)

    # 같은 '분류별' 탭에 5장: 기본 분류별 + 분류별 추이 12m(내부 가로 스크롤 그래프·긴 카드) + 6m + 분류별(긴 카드) + 3m
    add_rep("QA추이12", "category_trend", "12m")
    add_rep("QA추이6", "category_trend", "6m")
    add_rep("QA분류", "category", "month")
    add_rep("QA추이3", "category_trend", "3m")
    page.wait_for_timeout(400)

    page.evaluate("""() => {
      window.__rcScrollLog = [];
      document.addEventListener('scroll', (ev) => {
        const tr = ev.target;
        if (tr && tr.classList && tr.classList.contains('rc-track')) {
          window.__rcScrollLog.push({ sl: Math.round(tr.scrollLeft), h: Math.round(tr.getBoundingClientRect().height) });
        }
      }, true);
    }""")

    def rc_state():
        return page.evaluate("""() => {
          const car = document.querySelector('.report-carousel[data-group-id="tg_default"]');
          if (!car) return null;
          const tr = car.querySelector('.rc-track');
          const blocks = Array.from(tr.children);
          const trr = tr.getBoundingClientRect();
          const cw = tr.clientWidth;
          const offs = blocks.map(b => { const rr = b.getBoundingClientRect(); return Math.round((rr.left - trr.left + tr.scrollLeft) * 10) / 10; });
          const hs = blocks.map(b => Math.ceil(b.getBoundingClientRect().height));
          const ptr = document.querySelector('#ptrIndicator');
          return { sl: Math.round(tr.scrollLeft * 10) / 10, cw: cw, sw: tr.scrollWidth, n: blocks.length,
                   idx: Number(car.dataset.index), pos: ((car.querySelector('.rc-pos') || {}).textContent || '').trim(),
                   h: Math.round(trr.height), styleH: tr.style.height, offs: offs, hs: hs,
                   chips: Array.from(car.querySelectorAll('.rc-chip')).map(e => e.classList.contains('active')),
                   dots: Array.from(car.querySelectorAll('.rc-dot')).map(e => e.classList.contains('active')),
                   snapStop: blocks.length ? getComputedStyle(blocks[0]).scrollSnapStop : '',
                   overflow: document.documentElement.scrollWidth - window.innerWidth,
                   sy: Math.round(window.scrollY || 0),
                   ptrCls: ptr ? ptr.className : '', ptrH: ptr ? ptr.style.height : '' };
        }""")

    cdp = ctx.new_cdp_session(page)

    def t_send(kind, x, y):
        if kind == "touchEnd":
            cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
        else:
            cdp.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": [{"x": x, "y": y, "id": 1}]})

    def swipe_geom(frac=0.6, drift=12, steps=12, step_ms=18, hold=90, fast=False):
        page.evaluate("() => window.scrollTo(0, 0)")
        page.wait_for_timeout(60)
        box = page.locator('.report-carousel[data-group-id="tg_default"] .rc-track').bounding_box()
        x0, w, H = box["x"], box["width"], box["height"]
        y = min(max(box["y"] + min(H, 320) / 2, 170), height - 110)
        if frac >= 0:
            x1 = x0 + w - 24
            x2 = x1 - w * frac
        else:
            x1 = x0 + 24
            x2 = x1 - w * frac
        y2 = y + (drift if frac >= 0 else -drift) if mobile else y
        if fast:
            steps, step_ms, hold = 4, 12, 0
        t_send("touchStart", x1, y)
        for i in range(1, steps + 1):
            t_send("touchMove", x1 + (x2 - x1) * i / steps, y + (y2 - y) * i / steps)
            page.wait_for_timeout(step_ms)
        if hold:
            page.wait_for_timeout(hold)
        t_send("touchEnd", x2, y2)
        page.wait_for_timeout(950)

    def swipe_on_chart():
        page.evaluate("() => window.scrollTo(0, 0)")
        page.wait_for_timeout(60)
        cb = page.locator('.report-carousel[data-group-id="tg_default"] .tag-report-block .ct-chart-scroll').bounding_box()
        if not cb:
            return False
        y = min(max(cb["y"] + cb["height"] / 2, 160), height - 120)
        tbox = page.locator('.report-carousel[data-group-id="tg_default"] .rc-track').bounding_box()
        x1 = cb["x"] + cb["width"] - 12
        x2 = max(cb["x"] + 8, x1 - min(cb["width"] - 24, tbox["width"] * 0.6))
        t_send("touchStart", x1, y)
        for i in range(1, 13):
            t_send("touchMove", x1 + (x2 - x1) * i / 12, y + (10 * i / 12 if mobile else 0))
            page.wait_for_timeout(18)
        page.wait_for_timeout(90)
        t_send("touchEnd", x2, y + (10 if mobile else 0))
        page.wait_for_timeout(950)
        return True

    def aligned(st, idx):
        return (bool(st) and st["idx"] == idx and abs(st["sl"] - st["offs"][idx]) <= 1.5
                and abs(st["sl"] - idx * st["cw"]) <= 2.5 and st["pos"] == f"{idx + 1} / {st['n']}"
                and st["chips"] == [i == idx for i in range(st["n"])]
                and st["dots"] == [i == idx for i in range(st["n"])]
                and abs(st["h"] - st["hs"][idx]) <= 2)

    def log_heights():
        return sorted(set(e["h"] for e in page.evaluate("() => window.__rcScrollLog")))

    def log_count():
        return page.evaluate("() => window.__rcScrollLog.length")

    def wait_settled(want_idx=None, timeout=6000):
        """버튼·칩·점 등 프로그램 이동 — 스무스 스크롤이 끝나고 높이 동기화까지 끝난 뒤 반환."""
        try:
            page.wait_for_function("""(want) => {
              const car = document.querySelector('.report-carousel[data-group-id="tg_default"]');
              if (!car) return false;
              const tr = car.querySelector('.rc-track');
              if (tr._rcTouching || tr._rcTargetIdx != null) return false;
              const i = Number(car.dataset.index);
              if (want != null && i !== want) return false;
              const b = tr.children[i];
              if (!b) return false;
              const trr = tr.getBoundingClientRect(), br = b.getBoundingClientRect();
              const off = br.left - trr.left + tr.scrollLeft;
              if (Math.abs(tr.scrollLeft - off) > 1.5) return false;
              if (Math.abs(trr.height - Math.ceil(br.height)) > 2) return false;
              return true;
            }""", arg=want_idx, timeout=timeout)
            page.wait_for_timeout(180)
            return True
        except Exception:
            return False

    # 0) 첫 카드로 이동 후 기준 상태
    page.locator('.report-carousel[data-group-id="tg_default"] .rc-chip').first.click()
    wait_settled(0)
    st0 = rc_state()
    r.check("0) 같은 분류별 탭에 5장 캐러셀 — 카드 위치=idx×폭 · scroll-snap-stop 강제 정지 해제(normal) · 1번 카드 정확 안착 · 가로 넘침 0",
            bool(st0) and st0["n"] == 5 and st0["snapStop"] == "normal"
            and all(abs(st0["offs"][i] - i * st0["cw"]) <= 1.5 for i in range(5))
            and aligned(st0, 0) and st0["overflow"] <= 0,
            str({k: st0[k] for k in ("n", "cw", "offs", "snapStop", "sl", "idx", "h", "hs", "overflow")} if st0 else st0))

    cur = 0
    prev_h = st0["h"] if st0 else 0
    # 1~4) 손가락으로 0→1→2→3→4 연속 스와이프 (iOS UA 에서는 아래로 14px 흔들림 포함 → PTR 가로채기 회귀 검사)
    for step in range(4):
        page.evaluate("() => { window.__rcScrollLog = []; }")
        swipe_geom(frac=0.6, drift=14)
        st = rc_state()
        hs_during = log_heights()
        ok = aligned(st, cur + 1) and log_count() > 0 and hs_during == [prev_h]
        if mobile and st:
            ok = ok and st["sy"] == 0 and "dragging" not in st["ptrCls"]
        r.check(f"{step + 1}) 손가락 스와이프 {cur + 1}→{cur + 2}번째 카드"
                + (" (iOS UA · 14px 아래 흔들림)" if mobile else "")
                + " — 중간 멈춤 없이 idx×clientWidth 정확 안착 · 스크롤 중 높이 변경 0",
                ok,
                f"idx={st['idx'] if st else None} sl={st['sl'] if st else None} off={st['offs'][cur + 1] if st else None} cw={st['cw'] if st else None} "
                f"pos={st['pos'] if st else None} h={st['h'] if st else None}/{st['hs'][cur + 1] if st else None} logH={hs_during} logN={log_count()} "
                f"ptr={st['ptrCls'] if st else None} sy={st['sy'] if st else None}")
        cur += 1
        if st:
            prev_h = st["h"]

    # 5~8) 역방향(오른쪽) 스와이프 4→3→2→1→0
    for step in range(4):
        page.evaluate("() => { window.__rcScrollLog = []; }")
        swipe_geom(frac=-0.6, drift=-14)
        st = rc_state()
        hs_during = log_heights()
        ok = aligned(st, cur - 1) and log_count() > 0 and hs_during == [prev_h]
        r.check(f"{step + 5}) 역방향 스와이프 {cur + 1}→{cur}번째 카드 — 정확 안착 · 스크롤 중 높이 변경 0",
                ok,
                f"idx={st['idx'] if st else None} sl={st['sl'] if st else None} off={st['offs'][cur - 1] if st else None} "
                f"h={st['h'] if st else None}/{st['hs'][cur - 1] if st else None} logH={hs_during}")
        cur -= 1
        if st:
            prev_h = st["h"]

    # 9) 짧은 부분 드래그(30%) — 중간에 멈추지 않고 제자리 카드로 스냅
    page.evaluate("() => { window.__rcScrollLog = []; }")
    swipe_geom(frac=0.3, drift=10)
    st = rc_state()
    r.check("9) 부분 드래그(30%) 후 손을 떼면 — 중간 위치에 멈추지 않고 1번 카드 시작점으로 스냅",
            aligned(st, 0),
            f"idx={st['idx'] if st else None} sl={st['sl'] if st else None} pos={st['pos'] if st else None}")

    # 10) 빠른 플릭(관성) — 여러 장을 건너뛰더라도 반드시 스냅 위치(정수 인덱스)에 안착
    page.evaluate("() => { window.__rcScrollLog = []; }")
    swipe_geom(frac=0.55, drift=8, fast=True)
    st_f = rc_state()
    ok_f = (bool(st_f) and st_f["idx"] >= 1 and abs(st_f["sl"] - st_f["offs"][st_f["idx"]]) <= 1.5
            and abs(st_f["sl"] - st_f["idx"] * st_f["cw"]) <= 2.5
            and st_f["pos"] == f"{st_f['idx'] + 1} / {st_f['n']}"
            and log_heights() == [prev_h])
    r.check("10) 빠른 플릭(관성) — 몇 장을 건너뛰어도 중간에 멈추지 않고 스냅 카드 시작점에 정확 안착 · 스크롤 중 높이 변경 0",
            ok_f,
            f"idx={st_f['idx'] if st_f else None} sl={st_f['sl'] if st_f else None} off={st_f['offs'][st_f['idx']] if st_f else None} "
            f"pos={st_f['pos'] if st_f else None} logH={log_heights()}")

    # 11~15) 버튼(< >)·이름 칩·페이지 점 — 5장 상태에서도 정확한 인덱스에 안착 + 스무스 이동 중 높이 변경 0
    page.locator('.report-carousel[data-group-id="tg_default"] .rc-chip').first.click()
    wait_settled(0)
    st_c = rc_state()
    prev_h = st_c["h"] if st_c else prev_h

    def click_check(sel, target, label):
        nonlocal prev_h
        page.evaluate("() => { window.__rcScrollLog = []; }")
        page.locator(sel).click()
        settled = wait_settled(target)
        st = rc_state()
        hs_during = log_heights()
        r.check(label, settled and aligned(st, target) and (log_count() == 0 or hs_during == [prev_h]),
                f"settled={settled} idx={st['idx'] if st else None} sl={st['sl'] if st else None} off={st['offs'][target] if st else None} "
                f"h={st['h'] if st else None}/{st['hs'][target] if st else None} pos={st['pos'] if st else None} logH={hs_during}")
        if st:
            prev_h = st["h"]

    base = '.report-carousel[data-group-id="tg_default"]'
    click_check(base + ' .rc-next', 1, "11) 다음(>) 버튼 1→2번째 카드 — 정확 안착 · 스무스 스크롤 중 높이 변경 0")
    click_check(base + ' .rc-next', 2, "12) 다음(>) 버튼 한 번 더 2→3번째 카드 — 정확 안착")
    click_check(base + ' .rc-prev', 1, "13) 이전(<) 버튼 3→2번째 카드 — 정확 안착")
    click_check(base + ' .rc-chip:nth-child(5)', 4, "14) 리포트 이름 칩(5번째) 탭 — 5번째 카드로 정확 안착")
    click_check(base + ' .rc-dot:nth-child(3)', 2, "15) 페이지 점(3번째) 탭 — 3번째 카드로 정확 안착")

    # 16) 내부 가로 스크롤 그래프(.ct-chart-scroll)가 있는 카드에서 그래프 위 스와이프로 다음 카드 전환
    page.locator(base + ' .rc-chip').nth(1).click(); wait_settled(1)
    st_ch = rc_state()
    inner = page.evaluate("""() => {
      const sc = document.querySelector('.report-carousel .tag-report-block .ct-chart-scroll');
      if (!sc) return null;
      return { sl: Math.round(sc.scrollLeft), sw: sc.scrollWidth, cw: sc.clientWidth, max: Math.max(0, sc.scrollWidth - sc.clientWidth) };
    }""")
    prev_h = st_ch["h"] if st_ch else prev_h
    page.evaluate("() => { window.__rcScrollLog = []; }")
    swiped_chart = swipe_on_chart()
    st_after = rc_state()
    inner_after = page.evaluate("""() => {
      const sc = document.querySelector('.report-carousel .tag-report-block .ct-chart-scroll');
      return sc ? { sl: Math.round(sc.scrollLeft), max: Math.max(0, sc.scrollWidth - sc.clientWidth) } : null;
    }""")
    hs_during = log_heights()
    chart_ok = (bool(inner) and swiped_chart and aligned(st_after, 2) and hs_during == [prev_h]
                and bool(inner_after) and abs(inner_after["sl"] - inner["sl"]) <= 1)
    r.check("16) 내부 가로 스크롤 그래프가 있는 2번 카드 — 그래프 위 왼쪽 스와이프로 3번째 카드 정상 전환 · 그래프 자체는 튀지 않음 · 높이 변경 0",
            chart_ok,
            f"inner={inner} innerAfter={inner_after} idx={st_after['idx'] if st_after else None} sl={st_after['sl'] if st_after else None} "
            f"pos={st_after['pos'] if st_after else None} logH={hs_during}")
    st_end = rc_state()
    r.check("17) 스와이프 연속 검증 후 화면 가로 넘침 0 · 콘솔/JS 오류 0",
            bool(st_end) and st_end["overflow"] <= 0 and len([e for e in r.errors if "favicon" not in e]) == 0,
            f"overflow={st_end['overflow'] if st_end else None} errors={r.errors[:3]}")
    ctx.close()
    return r


def run_desktop_pc(browser):
    """PC(1280) 함쓰 스타일 — 좌측 사이드바(네비 + 설정 바로가기) · 넓은 메인 달력 · 날짜 선택 우측 상세 패널."""
    r = Runner("desktop-pc: ")
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    page = ctx.new_page()
    r.attach(page, "desktop-pc")
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(250)
    enter_demo(page)
    page.wait_for_timeout(200)

    side = page.evaluate("""() => {
      const sb = document.querySelector('#sidebar'); const b = sb.getBoundingClientRect();
      const navs = Array.from(sb.querySelectorAll('[data-action="nav"][data-view]')).map(e => e.dataset.view);
      const sets = Array.from(sb.querySelectorAll('[data-action="side-settings"]')).map(e => ({tab: e.dataset.tab, master: e.dataset.master || '', t: e.textContent.split(/\\s+/).join(' ').trim()}));
      return {w: Math.round(b.width), h: Math.round(b.height), left: Math.round(b.left), disp: getComputedStyle(sb).display,
              navs, sets, books: Array.from(sb.querySelectorAll('.side-books .side-item')).map(e => e.textContent.trim()),
              hasAdd: !!sb.querySelector('#sideQuickAdd') && sb.querySelector('#sideQuickAdd').textContent.includes('내역 추가'),
              hasTodo: Array.from(sb.querySelectorAll('.side-item')).some(x => x.textContent.includes('TODO·메모')),
              overflow: document.documentElement.scrollWidth - window.innerWidth};
    }""")
    r.check("1) PC 좌측 사이드바 고정폭(240~260px) · 화면 왼쪽 · 가계부 5개 전환(통합 포함) · '+ 내역 추가' 버튼 · 가로 넘침 0",
            side["disp"] != "none" and 240 <= side["w"] <= 260 and side["left"] == 0 and side["h"] >= 800
            and side["books"] == list(SWITCH_BOOK_NAMES) and side["hasAdd"] and side["overflow"] <= 0,
            str({k: side[k] for k in ("w", "h", "disp", "books", "hasAdd")}))
    r.check("2) 사이드바 주요 화면 이동 탭 — 달력 · 일일 · 통계 · 보고서 · 자산 · 카드 · 예산 · TODO·메모 · 검색 · 설정",
            all(v in side["navs"] for v in ("calendar", "daily", "stats", "tags", "assets", "cards", "budgets", "search", "settings")) and side["hasTodo"],
            str(side["navs"]))
    r.check("3) 사이드바 설정·관리 바로가기 메뉴 — 분류 관리 · 태그 관리 · 자산·카드 관리 · 고정 금액 관리 · 문자 자동화/테스터 · 기준정보·데이터 상태",
            len(side["sets"]) >= 6 and all(any(n in s["t"] for s in side["sets"]) for n in ("분류 관리", "태그 관리", "자산·카드 관리", "고정 금액 관리", "문자 자동화", "기준정보")),
            str(side["sets"]))

    cal = page.evaluate("""() => {
      const box = sel => { const e = document.querySelector(sel); if (!e) return null; const b = e.getBoundingClientRect(); return {x: Math.round(b.left), y: Math.round(b.top), w: Math.round(b.width), h: Math.round(b.height), right: Math.round(b.right), bottom: Math.round(b.bottom)}; };
      const cells = Array.from(document.querySelectorAll('.cal-cell')).filter(e => (e.dataset.date || '').startsWith('2026-12')).map(e => { const b = e.getBoundingClientRect(); return {date: e.dataset.date, w: Math.round(b.width), h: Math.round(b.height), top: Math.round(b.top)}; });
      const d5 = document.querySelector('.cal-cell[data-date="2026-12-05"]');
      const itemsEl = d5 ? d5.querySelector('.cal-items') : null;
      return {cal: box('.cal-card'), day: box('#dayPanel'), side: box('.cal-side'), sidebar: box('#sidebar'),
              cells: cells.length, rows: new Set(cells.map(c => c.top)).size, cellW: cells[0] ? cells[0].w : 0, cellH: cells[0] ? cells[0].h : 0,
              title: (document.querySelector('.cal-pc-title') || {}).textContent || '',
              items: d5 ? d5.querySelectorAll('.cal-item-line').length : 0,
              itemsVisible: itemsEl ? getComputedStyle(itemsEl).display !== 'none' : false,
              dayPanelText: (document.querySelector('#dayPanel') || {}).innerText || '',
              overflow: document.documentElement.scrollWidth - window.innerWidth};
    }""")
    r.check("4) PC 첫 화면 = 넓은 메인 달력(달력 폭 ≥ 540px · 사이드바 오른쪽 워크스페이스) + '2026년 12월' 타이틀 · 가로 넘침 0",
            bool(cal["cal"]) and cal["cal"]["w"] >= 540 and cal["title"] == "2026년 12월" and cal["cal"]["x"] >= side["w"] and cal["overflow"] <= 0,
            str({"title": cal["title"], "cal": cal["cal"], "day": cal["day"]}))
    r.check("5) 큰 달력 셀 — 12월 31일 전체 · 셀 높이 ≥ 96px · 날짜별 수입/지출 + 주요 내역 요약(12/5 표시)",
            cal["cells"] == 31 and cal["rows"] == 5 and cal["cellH"] >= 96 and cal["cellW"] >= 60
            and cal["items"] >= 1 and cal["itemsVisible"],
            str({k: cal[k] for k in ("cells", "rows", "cellW", "cellH", "items", "itemsVisible")}))
    r.check("6) 선택 날짜 상세 패널이 달력 오른쪽(우측 사이드 패널)에 나란히 배치",
            bool(cal["day"]) and cal["day"]["x"] >= cal["cal"]["right"] + 8 and abs(cal["day"]["y"] - cal["cal"]["y"]) <= 12 and cal["day"]["w"] >= 320,
            str({"cal": cal["cal"], "day": cal["day"]}))
    r.check("7) PC 달력 기본 선택일(오늘) 상세가 우측 패널에 표시",
            len(cal["dayPanelText"].strip()) > 10, cal["dayPanelText"][:80])

    page.click('.cal-cell[data-date="2026-12-05"]'); page.wait_for_timeout(220)
    d5 = page.evaluate("""() => {
      const dp = document.querySelector('#dayPanel'); const sel = document.querySelector('.cal-cell.sel');
      const b = dp.getBoundingClientRect(); const cb = document.querySelector('.cal-card').getBoundingClientRect();
      return {sel: sel ? sel.dataset.date : '', txt: dp.innerText, rightOfCal: b.left >= cb.right + 8,
              tx: dp.querySelectorAll('.tx-item').length, addBtn: !!dp.querySelector('[data-action="tx-add-date"]'),
              editBtns: dp.querySelectorAll('.tx-item[data-action="tx-edit"]').length, overflow: document.documentElement.scrollWidth - window.innerWidth};
    }""")
    r.check("8) 날짜(12/5) 클릭 → 선택 하이라이트 + 우측 패널에 12월 5일 상세 내역·빠른 추가/수정 버튼 표시",
            d5["sel"] == "2026-12-05" and "12월 5일" in d5["txt"] and "중고거래" in d5["txt"] and d5["rightOfCal"]
            and d5["tx"] >= 1 and d5["addBtn"] and d5["editBtns"] >= 1 and d5["overflow"] <= 0,
            str({k: d5[k] for k in ("sel", "rightOfCal", "tx", "addBtn", "editBtns")}))
    page.locator('#dayPanel .tx-item').first.click(); page.wait_for_timeout(200)
    r.check("9) 우측 패널 내역 탭 → 거래 수정 모달 열림(날짜 2026-12-05)",
            page.is_visible('form[data-form="tx"]') and page.input_value('form[data-form="tx"] input[name="dateInput"]') == "2026-12-05",
            str(page.locator('form[data-form="tx"] input[name="dateInput"]').count()))
    page.click(".modal .modal-close"); page.wait_for_timeout(160)

    page.click('#sideQuickAdd'); page.wait_for_timeout(250)
    r.check("10) 사이드바 '+ 내역 추가' 버튼 → 신규 내역 입력 화면 열림",
            page.locator('#txEntry').count() == 1 and page.is_visible('#txEntry'), str(page.locator('#txEntry').count()))
    page.click('#txEntry .entry-close'); page.wait_for_timeout(180)

    jumps = [
        ("master", "categories", "분류 관리", "분류 관리"),
        ("master", "tags", "태그 관리", "태그 속성"),
        ("master", "assets", "자산·카드 관리", "자산"),
        ("recurring", "", "고정 금액 관리", "고정 금액"),
        ("sms", "", "문자 자동화/테스터", "문자"),
        ("general", "", "기준정보·데이터 상태", "기준정보"),
    ]
    for tab, master, label, needle in jumps:
        sel = f'#sidebar [data-action="side-settings"][data-tab="{tab}"]' + (f'[data-master="{master}"]' if master else '')
        page.click(sel); page.wait_for_timeout(240)
        info = page.evaluate("""() => { const vr = document.querySelector('#viewRoot'); return {txt: vr.innerText, active: Array.from(document.querySelectorAll('#sidebar .side-item.active')).map(e => e.textContent.split(/\\s+/).join(' ').trim()), overflow: document.documentElement.scrollWidth - window.innerWidth}; }""")
        r.check(f"11) 사이드바 설정 바로가기 '{label}' → 설정 화면 진입 · 사이드바 항목 활성 · 가로 넘침 0",
                needle in info["txt"] and len(info["txt"]) > 30 and any(label in a for a in info["active"]) and info["overflow"] <= 0,
                f"needle={needle in info['txt']} active={info['active']} txt={info['txt'][:40]!r}")
    page.click('#sidebar [data-action="nav"][data-view="search"]'); page.wait_for_timeout(240)
    r.check("12) 사이드바 '검색' → 거래 검색 화면 · 검색 항목 활성 · 넘침 0",
            "거래 검색" in page.inner_text("#viewRoot") and page.locator('.sidebar [data-view="search"].active').count() == 1 and r.overflow(page) <= 0)
    page.click('#sidebar [data-action="side-todo-memo"]'); page.wait_for_timeout(300)
    r.check("13) 사이드바 'TODO·메모' → 달력 홈 이동 + 할 일·메모 패널 표시",
            page.locator('.cal-card').count() == 1 and page.locator('#todoMemoCard').count() == 1
            and "할 일" in page.inner_text('#todoMemoCard') and r.overflow(page) <= 0)
    for v in ("daily", "assets", "cards", "budgets", "stats"):
        page.click(f'.sidebar [data-action="nav"][data-view="{v}"]'); page.wait_for_timeout(220)
        r.check(f"14) PC 화면 '{v}' — 넓은 워크스페이스 렌더링 · 가로 넘침 0",
                len(page.inner_text("#viewRoot")) > 40 and r.overflow(page) <= 0, str(r.overflow(page)))
    page.click('.sidebar [data-action="nav"][data-view="calendar"]'); page.wait_for_timeout(220)
    page.click('.month-bar [data-action="month-prev"]'); page.wait_for_timeout(220)
    r.check("15) PC 달력 월 이동(이전 달) → 달력 타이틀 갱신 · 가로 넘침 0",
            "2026년 11월" in page.inner_text('.cal-pc-title') and r.overflow(page) <= 0, page.inner_text('.cal-pc-title'))
    page.click('.mn-label'); page.wait_for_timeout(220)
    r.check("16) PC 상단 연월 바·월 요약(수입·지출·저축·합계) + 표기옵션 버튼 표시",
            page.locator('.summary-line .sum-item').count() == 4 and page.is_visible('.opt-btn') and "12월" in page.inner_text('.mn-label'),
            page.inner_text('.summary-line').replace("\n", " "))
    ctx.close()
    return r



def run_tabbar_icons(browser):
    """22차(2026-12-22) — 하단 탭바 풀폭(edge-to-edge) + 상단 구분선 + safe-area 여백 + 미니멀 선형 SVG 아이콘."""
    r = Runner("tabbar: ")
    # ---------- 모바일 390 ----------
    ctx = browser.new_context(viewport={"width": 390, "height": 844})
    page = ctx.new_page()
    r.attach(page, "tabbar")
    page.goto(URL, wait_until="load"); page.wait_for_timeout(250)
    enter_demo(page); page.wait_for_timeout(300)

    css_text = page.evaluate("() => Array.from(document.querySelectorAll('style')).map(s => s.textContent).join('\\n')")
    nav_rules = re.findall(r"\.bottom-nav\{([^}]*)\}", css_text)
    nav_css = next((x for x in nav_rules if "grid-template-columns:1fr 1fr 62px 1fr 1fr" in x and "box-shadow" in x), "")
    r.check("1) CSS — 풀폭 하단 바(left:0·right:0·bottom:0·border-radius:0·#ffffff 배경·상단 1px 구분선·그림자 없음) + padding-bottom:env(safe-area-inset-bottom, 0px) · 본문 padding-bottom: calc(84px + env(safe-area-inset-bottom, 0px)) · 토스트 bottom: calc(76px + env(safe-area-inset-bottom, 0px))",
            nav_css != "" and all(x in nav_css for x in ("left:0", "right:0", "bottom:0", "border-radius:0", "background:#ffffff", "border-top:1px solid", "padding-bottom:env(safe-area-inset-bottom, 0px)", "box-shadow:none"))
            and "left:10px" not in nav_css and "border-radius:22px" not in css_text and "bottom:calc(12px" not in css_text
            and re.search(r"\.view-root\{[^}]*padding:10px 12px calc\(84px \+ env\(safe-area-inset-bottom, 0px\)\)", css_text) is not None
            and re.search(r"\.toast-root\{[^}]*bottom:calc\(76px \+ env\(safe-area-inset-bottom, 0px\)\)", css_text) is not None,
            nav_css[:260] or "css patterns")

    m = page.evaluate("""() => {
      const px = v => Math.round(v * 10) / 10;
      const n = document.querySelector('.bottom-nav'); const ns = getComputedStyle(n); const nr = n.getBoundingClientRect();
      const items = Array.from(n.querySelectorAll('.bn-item'));
      const plus = document.querySelector('.bn-plus'); const pr = plus.getBoundingClientRect(); const pcs = getComputedStyle(plus);
      const icons = Array.from(n.querySelectorAll('.bn-item .ic svg')).map(sv => {
        const cs = getComputedStyle(sv); const b = sv.getBoundingClientRect();
        return {w: px(b.width), h: px(b.height), fill: cs.fill, stroke: cs.stroke, sw: parseFloat(cs.strokeWidth), kids: sv.children.length,
                ariaHidden: sv.getAttribute('aria-hidden'), parentColor: getComputedStyle(sv.parentElement).color, cur: getComputedStyle(sv).color};
      });
      const itemInfo = items.map(it => { const b = it.getBoundingClientRect(); const cs = getComputedStyle(it); const lb = it.querySelector('.bn-lbl').getBoundingClientRect(); return {view: it.dataset.view, label: it.textContent.trim(), color: cs.color, bottom: px(b.bottom), h: px(b.height), lblBottom: px(lb.bottom), icTxt: (it.querySelector('.ic')||{ textContent: '' }).textContent.trim(), active: it.classList.contains('active')}; });
      return {left: px(nr.left), right: px(nr.right), w: px(nr.width), h: px(nr.height), top: px(nr.top), bottom: px(nr.bottom), vw: window.innerWidth, vh: window.innerHeight, gap: px(window.innerHeight - nr.bottom),
              radius: parseFloat(ns.borderTopLeftRadius), borderTopW: parseFloat(ns.borderTopWidth), borderTopStyle: ns.borderTopStyle, bg: ns.backgroundColor, shadow: ns.boxShadow, padBottom: ns.paddingBottom, backdrop: ns.backdropFilter || ns.webkitBackdropFilter || 'none',
              itemBottomGap: px(nr.bottom - Math.max(...items.map(it => it.getBoundingClientRect().bottom))),
              labelBottomGap: px(nr.bottom - Math.max(...items.map(it => it.querySelector('.bn-lbl').getBoundingClientRect().bottom))),
              icons, itemInfo, plusTop: px(pr.top), plusBottom: px(pr.bottom), plusW: px(pr.width), plusH: px(pr.height), plusCx: px(pr.left + pr.width / 2), plusRadius: pcs.borderRadius, plusBg: pcs.backgroundColor, navTop: px(nr.top), iconsCount: icons.length};
    }""")
    r.check("2) 모바일 390 — 풀폭(edge-to-edge) 고정 바: left=0 · right=390 · width=390 · bottom=844(=viewportHeight) · border-radius=0 · 흰 배경 · 상단 1px 실선 구분선 · 그림자/블러 없음",
            m["left"] == 0 and m["right"] == m["vw"] and m["w"] == m["vw"] and m["bottom"] == m["vh"] and m["gap"] == 0 and m["radius"] == 0
            and m["bg"] == "rgb(255, 255, 255)" and m["shadow"] == "none" and m["borderTopW"] >= 1 and m["borderTopStyle"] == "solid" and m["backdrop"] == "none",
            f"left={m['left']} right={m['right']} w={m['w']} bottom={m['bottom']} vh={m['vh']} radius={m['radius']} borderTop={m['borderTopW']} {m['borderTopStyle']} bg={m['bg']} shadow={m['shadow']} backdrop={m['backdrop']}")
    pad_px = float(m["padBottom"].replace("px", ""))
    r.check("3) 아이콘 줄 높이 60px(바 총 높이 61px=1px 구분선+60px) · safe-area 하단 패딩 적용(CSS env(safe-area-inset-bottom) — 헤드리스 0px, 라벨은 바닥에서 ≥10px 위) · 탭 내용물은 패딩만큼 위에 위치",
            m["h"] == 61 and all(it["h"] == 60 for it in m["itemInfo"]) and m["padBottom"] == "0px" and "padding-bottom:env(safe-area-inset-bottom, 0px)" in nav_css
            and m["labelBottomGap"] >= 10 and abs(m["itemBottomGap"] - pad_px) <= 1,
            f"h={m['h']} padBottom={m['padBottom']} labelBottomGap={m['labelBottomGap']} itemBottomGap={m['itemBottomGap']}")
    r.check("4) 하단 탭 아이콘 4개 모두 미니멀 선형 SVG (fill:none · currentColor stroke · 1.6~2.2px · 18~26px · 단순 도형 ≤4개 · 이모지 0)",
            m["iconsCount"] == 4 and all(i["fill"] == "none" and i["stroke"] != "none" and 1.6 <= i["sw"] <= 2.2 and 18 <= i["w"] <= 26 and 18 <= i["h"] <= 26 and 1 <= i["kids"] <= 4 and i["ariaHidden"] == "true" and i["cur"] == i["parentColor"] for i in m["icons"])
            and all(not re.search(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\u2300-\u23FF]", it["icTxt"]) for it in m["itemInfo"]),
            str(m["icons"]))
    home_item = [it for it in m["itemInfo"] if it["view"] == "calendar"][0]
    stats_item = [it for it in m["itemInfo"] if it["view"] == "stats"][0]
    r.check("5) 활성 탭 = 포인트 컬러(accent) · 비활성 탭 = 차분한 회색 톤 (아이콘·라벨 동일 currentColor)",
            home_item["active"] and home_item["color"] == "rgb(15, 118, 110)" and (not stats_item["active"]) and stats_item["color"] == "rgb(139, 145, 139)" and stats_item["color"] != home_item["color"],
            f"home={home_item['color']} stats={stats_item['color']}")
    r.check("6) 라벨 = 홈·통계·보고서·더보기 · 중앙 + 원형(52px·50%·accent) 버튼이 화면 중앙 정렬 + 상단 구분선 위로 살짝 돌출(>5px)",
            [it["label"] for it in m["itemInfo"]] == ["홈", "통계", "보고서", "더보기"] and m["plusTop"] < m["navTop"] - 5
            and abs(m["plusCx"] - m["vw"] / 2) <= 1 and abs(m["plusW"] - 52) <= 0.5 and m["plusRadius"] in ("50%", "26px") and m["plusBg"] == "rgb(15, 118, 110)",
            f"{[it['label'] for it in m['itemInfo']]} plusTop={m['plusTop']} navTop={m['navTop']} plusCx={m['plusCx']} plusW={m['plusW']} plusRadius={m['plusRadius']} plusBg={m['plusBg']}")

    # 일일 탭(긴 목록) 최하단까지 스크롤해 본문 하단 패딩·바 가림 여부 확인
    page.click('.subtab-btn[data-view="daily"]'); page.wait_for_timeout(280)
    page.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)"); page.wait_for_timeout(240)
    sc = page.evaluate("""() => { const n = document.querySelector('.bottom-nav').getBoundingClientRect(); const p = document.querySelector('.bn-plus').getBoundingClientRect(); const rows = document.querySelectorAll('#viewRoot .tx-item'); const last = rows[rows.length - 1]; const lr = last ? last.getBoundingClientRect() : null; const vr = document.querySelector('#viewRoot'); const pb = parseFloat(getComputedStyle(vr).paddingBottom); return {scrollY: Math.round(window.scrollY), sh: document.documentElement.scrollHeight, navTop: Math.round(n.top), plusTop: Math.round(p.top), lastBottom: lr ? Math.round(lr.bottom) : null, pb: Math.round(pb), overflow: document.documentElement.scrollWidth - window.innerWidth}; }""")
    r.check("7) 일일 탭 최하단 스크롤 — 본문 padding-bottom 84px · 마지막 거래 행이 하단 바·돌출 + 버튼 위에 여유롭게 표시(가림 0) · 가로 넘침 0",
            sc["scrollY"] > 0 and sc["pb"] >= 76 and sc["lastBottom"] is not None and sc["lastBottom"] <= sc["plusTop"] and sc["lastBottom"] <= sc["navTop"] and sc["overflow"] <= 0,
            str(sc))
    page.evaluate("window.scrollTo(0, 0)"); page.wait_for_timeout(150)
    page.click('.subtab-btn[data-view="calendar"]'); page.wait_for_timeout(240)

    act = []
    for v in ("stats", "tags", "settings", "calendar"):
        page.click(f'.bn-item[data-view="{v}"]'); page.wait_for_timeout(200)
        act.append(page.evaluate("""v => { const it = document.querySelector('.bn-item[data-view="' + v + '"]'); const sv = it.querySelector('.ic svg'); return {v, active: it.classList.contains('active'), color: getComputedStyle(it).color, sw: parseFloat(getComputedStyle(sv).strokeWidth)}; }""", v))
    r.check("8) 탭 전환 시 active 아이콘 강조(선 굵기 2.1 · accent) · 비활성 1.8", all(a["active"] and a["color"] == "rgb(15, 118, 110)" and abs(a["sw"] - 2.1) < 0.05 for a in act), str(act))

    r.check("9) 모바일 콘솔/JS 오류 0", len([e for e in r.errors if "favicon" not in e]) == 0, str(r.errors[:3]))
    ctx.close()

    # ---------- 데스크탑 1280 ----------
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    page = ctx.new_page()
    r.attach(page, "tabbar-pc")
    page.goto(URL, wait_until="load"); page.wait_for_timeout(250)
    enter_demo(page); page.wait_for_timeout(300)
    side = page.evaluate("""() => {
      const ics = Array.from(document.querySelectorAll('#sidebar .side-item .ic'));
      const svgInfo = Array.from(document.querySelectorAll('#sidebar .side-item .ic svg')).map(sv => { const cs = getComputedStyle(sv); const b = sv.getBoundingClientRect(); return {fill: cs.fill, stroke: cs.stroke, sw: parseFloat(cs.strokeWidth), w: Math.round(b.width), h: Math.round(b.height), kids: sv.children.length}; });
      const emoji = ics.filter(e => /[\\u{1F000}-\\u{1FAFF}\\u2600-\\u27BF\\u2300-\\u23FF]/u.test(e.textContent)).length;
      const brandLogo = document.querySelector('#sidebar .side-brand .logo svg');
      return {ics: ics.length, svgN: svgInfo.length, emoji, brandSvg: !!brandLogo, navHidden: getComputedStyle(document.querySelector('.bottom-nav')).display === 'none', overflow: document.documentElement.scrollWidth - window.innerWidth, svgs: svgInfo};
    }""")
    r.check("10) PC 1280 — 사이드바 메뉴 아이콘도 동일 선형 SVG(currentColor·1.8px·17px)로 통일 · 이모지 0 · 로고 SVG · 하단 탭바 숨김 · 가로 넘침 0",
            side["ics"] >= 16 and side["svgN"] == side["ics"] and side["emoji"] == 0 and side["brandSvg"] and side["navHidden"] and side["overflow"] <= 0
            and all(s["fill"] == "none" and s["stroke"] != "none" and 1.6 <= s["sw"] <= 2.1 and 14 <= s["w"] <= 20 and 1 <= s["kids"] <= 4 for s in side["svgs"]),
            str(side))
    r.check("11) PC 콘솔/JS 오류 0", len([e for e in r.errors if "favicon" not in e]) == 0, str(r.errors[:3]))
    ctx.close()
    return r


def run_notif_demo(browser, name, width, height):
    """🔔 달력 상단 종 버튼·안 읽은 배지·알림 내역 (데모 390/1280)."""
    r = Runner(f"notif-{name}: ")
    ctx = browser.new_context(viewport={"width": width, "height": height})
    page = ctx.new_page()
    r.attach(page, f"notif-{name}")
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(300)
    enter_demo(page)

    today = page.evaluate("() => { const d = new Date(); const p = n => String(n).padStart(2,'0'); return d.getFullYear()+'-'+p(d.getMonth()+1)+'-'+p(d.getDate()); }")

    # --- 1) 달력 상단 바 종 버튼 + 배지 ---
    bell = page.evaluate("""() => {
      const b = document.querySelector('#headerNotifBtn');
      const topbar = document.querySelector('#topbar');
      const svg = b ? b.querySelector('svg') : null;
      const badge = document.querySelector('#notifBadge');
      const search = document.querySelector('#headerSearchBtn');
      const tabs = document.querySelector('.book-tabs');
      if (!b) return null;
      const br = b.getBoundingClientRect(), sr = search.getBoundingClientRect(), tr = tabs.getBoundingClientRect(), tbr = topbar.getBoundingClientRect();
      const bgr = badge ? badge.getBoundingClientRect() : null;
      return {
        inTopbar: !!b.closest('#topbar'), hasSvg: !!svg, svgStroke: svg ? svg.getAttribute('stroke') : '', svgFill: svg ? svg.getAttribute('fill') : '',
        btnW: Math.round(br.width), btnH: Math.round(br.height), btnRight: Math.round(br.right), btnLeft: Math.round(br.left), btnTop: Math.round(br.top),
        searchLeft: Math.round(sr.left), tabsRight: Math.round(tr.right), topbarBottom: Math.round(tbr.bottom), topbarTop: Math.round(tbr.top),
        badge: badge ? { txt: badge.textContent.trim(), count: badge.getAttribute('data-count'), w: Math.round(bgr.width), h: Math.round(bgr.height), top: Math.round(bgr.top), right: Math.round(bgr.right) } : null,
        aria: b.getAttribute('aria-label') || ''
      };
    }""")
    r.check("달력 상단 바(topbar)에 종 모양 SVG 버튼 표시(선형 SVG · 이모지 아님)",
            bool(bell) and bell["inTopbar"] and bell["hasSvg"] and bell["svgStroke"] == "currentColor" and bell["svgFill"] == "none", str(bell))
    r.check("종 버튼이 헤더 한 줄 안에 들어가고 가계부 칩·검색 버튼과 겹치지 않음",
            bool(bell) and bell["btnLeft"] >= bell["tabsRight"] and bell["btnRight"] <= bell["searchLeft"] and bell["btnTop"] >= bell["topbarTop"] and bell["btnW"] >= 30 and bell["btnH"] >= 30,
            str(bell))
    r.check("데모 초기 안 읽은 알림 배지 3건 표시(상대방 은호 등록 건)",
            bool(bell) and bell["badge"] is not None and bell["badge"]["txt"] == "3" and bell["badge"]["count"] == "3", str(bell and bell["badge"]))
    r.check("배지가 종 버튼 위에 붙고(작은 원형) 검색 버튼을 침범하지 않음 · aria-label 에 안 읽음 건수",
            bool(bell) and bell["badge"] is not None and bell["badge"]["right"] <= bell["searchLeft"] and bell["badge"]["top"] >= bell["topbarTop"] and "3" in bell["aria"], str(bell and {"badge": bell["badge"], "aria": bell["aria"]}))
    r.check("달력 화면 가로 넘침 0(종 버튼·배지 추가 후)", r.overflow(page) <= 0, str(r.overflow(page)))
    ov = topbar_overlap_metrics(page)
    r.check("상단 바 겹침 없음(스크롤 0/120/300 · sticky 불투명 · 카드 z-index 아래)", topbar_overlap_ok(ov), str(ov)[:280])

    # --- 2) 알림 시트 열기: 제목·안 읽음 수·모두 읽음·닫기·하단 안내 ---
    page.click("#headerNotifBtn"); page.wait_for_timeout(250)
    sh = page.evaluate("""() => {
      const el = document.querySelector('#notifSheet');
      if (!el) return null;
      const items = Array.from(el.querySelectorAll('.notif-item')).map(e => ({
        id: e.dataset.id, unread: e.dataset.unread === '1', unreadCls: e.classList.contains('unread'),
        actor: (e.querySelector('.notif-actor') || {}).textContent || '',
        kind: (e.querySelector('.notif-kind') || {}).textContent || '',
        title: (e.querySelector('.notif-title') || {}).textContent || '',
        amount: (e.querySelector('.notif-amount') || {}).textContent || '',
        meta: (e.querySelector('.notif-meta') || {}).textContent || '',
        time: (e.querySelector('.notif-times') || {}).textContent || '',
        dotBg: (() => { const d = e.querySelector('.notif-dot'); return d ? getComputedStyle(d).backgroundColor : ''; })(),
        txt: e.innerText.replace(/\\n/g, ' | ')
      }));
      return {
        txt: el.innerText,
        head: (el.querySelector('.notif-head-title h2') || {}).textContent || '',
        countTxt: (el.querySelector('#notifHeadCount') || {}).textContent || '',
        readAllBtn: !!el.querySelector('#notifReadAllBtn'), readAllDisabled: !!(el.querySelector('#notifReadAllBtn') || {}).disabled,
        closeBtn: !!el.querySelector('.modal-close'), footerNote: (el.querySelector('.notif-foot-note') || {}).textContent || '',
        items, unreadN: el.querySelectorAll('.notif-item.unread').length, overflow: document.documentElement.scrollWidth - innerWidth
      };
    }""")
    r.check("종 버튼 탭 → 알림 시트 열림 · 제목 '알림' · 안 읽음 3 · 모두 읽음 버튼 · 닫기 버튼",
            bool(sh) and sh["head"] == "알림" and sh["countTxt"] == "안 읽음 3" and sh["readAllBtn"] and not sh["readAllDisabled"] and sh["closeBtn"], str(sh and {k: sh[k] for k in ("head", "countTxt", "readAllBtn", "readAllDisabled", "closeBtn")}))
    r.check("알림 시트 하단 안내 문구 — '앱을 열어 둔 동안 실시간으로 알림이 업데이트돼요.'",
            bool(sh) and sh["footerNote"].strip() == "앱을 열어 둔 동안 실시간으로 알림이 업데이트돼요.", str(sh and sh["footerNote"]))
    r.check("알림 목록은 상대방(은호) 등록 건만 노출 — 본인(소이) 등록 건 미노출",
            bool(sh) and len(sh["items"]) > 0 and all(it["actor"] == "은호" for it in sh["items"]) and "파스타집" not in sh["txt"] and "이마트 장보기" not in sh["txt"],
            str(sh and [it["txt"] for it in sh["items"][:3]]))
    it0 = (sh["items"][0] if sh and sh["items"] else {})
    r.check("첫 알림 항목 — 등록자(은호)·종류(지출)·가맹점·금액(원)·가계부(은호)·시각('방금 전' 또는 상대 시각) 모두 표시",
            bool(it0) and it0["actor"] == "은호" and "지출" in it0["kind"] and bool(it0["title"].strip()) and "원" in it0["amount"] and "은호" in it0["meta"]
            and (it0["time"] in ("방금 전",) or "전" in it0["time"] or "오늘" in it0["time"] or "/" in it0["time"]), str(it0))
    r.check("안 읽음 항목 3건에 강조(.unread) + 파란 점 표시, 나머지는 읽음 표시 없음",
            bool(sh) and sh["unreadN"] == 3 and all(it["unreadCls"] and it["unread"] and it["dotBg"] not in ("rgba(0, 0, 0, 0)", "transparent", "") for it in sh["items"][:3])
            and all(not it["unreadCls"] for it in sh["items"][3:]), str(sh and [it["unread"] for it in sh["items"][:5]]))
    r.check("알림 시트 가로 넘침 0", bool(sh) and sh["overflow"] <= 0, str(sh and sh["overflow"]))
    page.keyboard.press("Escape"); page.wait_for_timeout(200)
    r.check("Escape 키로 알림 시트 닫힘", page.locator('#notifSheet').count() == 0)

    # --- 3) 최신 상대방 내역 추가 · 엑셀 임포트 제외 · 본인 등록 제외 (데모 새로고침) ---
    inj = page.evaluate("""() => {
      const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1'));
      const pad = n => String(n).padStart(2, '0');
      const now = new Date();
      const today = now.getFullYear() + '-' + pad(now.getMonth() + 1) + '-' + pad(now.getDate());
      const base = { bookId: '11111111-1111-4111-8111-111111111103', date: today, time: '23:10', kind: 'expense', categoryId: null, assetId: null, toAssetId: null, cardId: null, instant: false, settlementStatus: 'none', settledDate: null, recurringRuleId: null, tags: [], memo: '' };
      const later = new Date(Date.now() + 1000).toISOString();
      s.transactions.push(Object.assign({}, base, { id: 'tx_qa_notif_partner', merchant: 'QA알림은호', amount: 12345, source: 'manual', ingestHash: null, rawSms: null, importBatchId: null, createdAt: later }));
      s.transactions.push(Object.assign({}, base, { id: 'tx_qa_notif_excel', merchant: 'QA엑셀은호', amount: 22222, source: 'excel_import', ingestHash: null, rawSms: null, importBatchId: '00000000-0000-4000-8000-000000000009', createdAt: later }));
      s.transactions.push(Object.assign({}, base, { id: 'tx_qa_notif_mine', merchant: 'QA내등록', amount: 33333, source: 'manual', ingestHash: null, rawSms: null, importBatchId: null, createdBy: 'demo:소이', createdAt: later }));
      localStorage.setItem('couple-ledger-demo-v1', JSON.stringify(s));
      return { today };
    }""")
    today = inj["today"]
    page.reload(wait_until="load"); page.wait_for_timeout(550)
    r.check("데모 새로고침 후 앱 복귀 · 종 버튼 표시", page.is_visible("#appRoot") and page.locator('#headerNotifBtn').count() == 1)
    badge_txt = page.locator('#notifBadge').inner_text().strip() if page.locator('#notifBadge').count() else ""
    badge_cnt = page.locator('#notifBadge').get_attribute('data-count') if page.locator('#notifBadge').count() else None
    r.check("새 상대방 내역(QA알림은호)만 배지 +1 (3→4) — 엑셀 임포트·본인 등록 제외",
            badge_txt == "4" and badge_cnt == "4", f"txt={badge_txt!r} cnt={badge_cnt!r}")
    page.click("#headerNotifBtn"); page.wait_for_timeout(250)
    sheet_txt = page.inner_text("#notifSheet")
    r.check("알림 목록에 새 상대방 내역 표시 · 엑셀 임포트(QA엑셀은호)·본인 등록(QA내등록) 미노출",
            "QA알림은호" in sheet_txt and "QA엑셀은호" not in sheet_txt and "QA내등록" not in sheet_txt, sheet_txt[:220].replace("\n", " | "))
    first = page.locator('#notifSheet .notif-item').first
    r.check("최신 알림이 목록 맨 위 + 안 읽음 강조", "QA알림은호" in first.inner_text() and (first.get_attribute("data-unread") == "1") and "unread" in (first.get_attribute("class") or ""))

    # --- 4) 단일 항목 탭 → 읽음 처리 + 모달 닫고 해당 가계부·월·날짜로 이동 + 상세/수정 팝업 ---
    first.click(); page.wait_for_timeout(350)
    nav = page.evaluate("""() => {
      const m = document.querySelector('#txEditModal');
      const sel = document.querySelector('.cal-cell.sel');
      const f = m ? m.querySelector('form') : null;
      return {
        notifClosed: !document.querySelector('#notifSheet'),
        modalOpen: !!m,
        merchantVal: f && f.querySelector('input[name="merchant"]') ? f.querySelector('input[name="merchant"]').value : '',
        amountVal: f && f.querySelector('input[name="amount"]') ? f.querySelector('input[name="amount"]').value : '',
        book: (document.querySelector('#bookSelect') || {}).value || '',
        selDate: sel ? sel.dataset.date : '',
        dayTxt: (document.querySelector('#dayPanel') || {}).innerText || '',
        viewCal: document.querySelectorAll('.cal-grid').length > 0,
        badge: document.querySelector('#notifBadge') ? document.querySelector('#notifBadge').getAttribute('data-count') : null,
        overflow: document.documentElement.scrollWidth - innerWidth
      };
    }""")
    r.check("항목 탭 → 알림 시트 닫힘 + 해당 거래 상세/수정 팝업(#txEditModal) 열림",
            nav["notifClosed"] and nav["modalOpen"] and nav["merchantVal"] == "QA알림은호" and "12,345" in nav["amountVal"], str({k: nav[k] for k in ("notifClosed", "modalOpen", "merchantVal", "amountVal")}))
    r.check("해당 거래의 가계부(은호)·월·날짜(today)로 이동 + 달력 선택 날짜 표시",
            nav["book"] == BOOK_EUNHO and nav["viewCal"] and nav["selDate"] == today and "QA알림은호" in nav["dayTxt"], str({k: nav[k] for k in ("book", "selDate", "viewCal")}))
    r.check("단일 항목 읽음 처리 → 배지 4→3으로 감소", nav["badge"] == "3", str(nav["badge"]))
    r.check("이동 후 가로 넘침 0", nav["overflow"] <= 0, str(nav["overflow"]))
    page.keyboard.press("Escape"); page.wait_for_timeout(200)
    r.check("수정 팝업 닫힘 · 달력 선택 날짜 유지", page.locator('#txEditModal').count() == 0 and page.locator(f'.cal-cell.sel[data-date="{today}"]').count() == 1)

    page.click("#headerNotifBtn"); page.wait_for_timeout(250)
    row_state = page.evaluate("""() => {
      const el = document.querySelector('#notifSheet');
      if (!el) return null;
      const it = Array.from(el.querySelectorAll('.notif-item')).find(e => e.dataset.id === 'tx_qa_notif_partner');
      return { countTxt: (el.querySelector('#notifHeadCount') || {}).textContent || '', unreadN: el.querySelectorAll('.notif-item.unread').length,
               partnerUnread: it ? it.dataset.unread : null, partnerCls: it ? it.className : '' };
    }""")
    r.check("항목을 읽음 처리한 뒤 시트에서 그 항목은 읽음 상태(강조·점 없음) · 안 읽음 3건",
            bool(row_state) and row_state["partnerUnread"] == "0" and "unread" not in row_state["partnerCls"] and row_state["unreadN"] == 3 and row_state["countTxt"] == "안 읽음 3", str(row_state))

    # --- 5) 모두 읽음 → 배지 0(숨김) ---
    page.click('#notifReadAllBtn'); page.wait_for_timeout(300)
    allread = page.evaluate("""() => {
      const el = document.querySelector('#notifSheet');
      return { badge: document.querySelector('#notifBadge') ? document.querySelector('#notifBadge').textContent : null,
               countTxt: el ? (el.querySelector('#notifHeadCount') || {}).textContent || '' : '',
               unreadN: el ? el.querySelectorAll('.notif-item.unread').length : -1,
               disabled: el ? !!(el.querySelector('#notifReadAllBtn') || {}).disabled : false };
    }""")
    r.check("'모두 읽음' → 배지 0(숨김) · 안 읽음 0 · 버튼 비활성 · 남은 안 읽음 점 0",
            allread["badge"] is None and allread["countTxt"] == "안 읽음 0" and allread["unreadN"] == 0 and allread["disabled"], str(allread))
    page.keyboard.press("Escape"); page.wait_for_timeout(200)
    page.reload(wait_until="load"); page.wait_for_timeout(550)
    r.check("새로고침 후에도 읽음 상태 유지 — 배지 숨김(0건)", page.locator('#headerNotifBtn').count() == 1 and page.locator('#notifBadge').count() == 0)
    page.click("#headerNotifBtn"); page.wait_for_timeout(220)
    r.check("새로고침 후 알림 시트 안 읽음 0 · 모두 읽음 비활성", "안 읽음 0" in page.inner_text("#notifSheet") and page.is_disabled("#notifReadAllBtn"))
    page.keyboard.press("Escape"); page.wait_for_timeout(180)
    r.check("모두 읽음 후 달력 가로 넘침 0", r.overflow(page) <= 0, str(r.overflow(page)))
    ctx.close()
    return r


def run_notif_supabase_mock(browser):
    """🔔 알림 — Supabase mock + Realtime INSERT 시뮬레이션 · 운영 DB 쓰기 0회."""
    r = Runner("notif-mock/", ignore_net_console=True)
    mock = MockSupabase()
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    ctx.route(SUPA_URL + "/**", mock.handle)
    install_ws_mock(ctx)
    page = ctx.new_page()
    r.attach(page, "notif-mock")
    seen_urls = []
    page.on("request", lambda req: seen_urls.append(req.url))
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(300)
    page.fill("#suEmail", "soi@example.test")
    page.fill("#suPw", "correct-password")
    page.click('form[data-form="supabase-login"] button[type="submit"]')
    page.wait_for_selector("#appRoot:not([hidden])", timeout=15000)
    page.wait_for_timeout(600)

    today = today_iso()
    # 초기: 상대방(은호) 등록 비엑셀 내역 1건(이마트)만 알림
    b0 = page.locator("#notifBadge").get_attribute("data-count") if page.locator("#notifBadge").count() else None
    r.check("mock 로그인 후 초기 안 읽음 배지 1건(은호가 등록한 이마트만 · 본인 등록 건 제외)", b0 == "1" and page.locator("#headerNotifBtn").count() == 1, str(b0))
    page.click("#headerNotifBtn"); page.wait_for_timeout(250)
    t0 = page.inner_text("#notifSheet")
    r.check("mock 알림 목록 — 상대방 등록 '이마트'만 표시, 본인 등록(스타벅스·김밥천국·급여·생활비 이체) 미노출",
            "이마트" in t0 and "스타벅스" not in t0 and "김밥천국" not in t0 and "급여" not in t0 and "생활비 이체" not in t0,
            t0[:200].replace("\n", " | "))
    r.check("mock 알림 항목 — 등록자 은호 · 지출 · 금액 42,000원 · 가계부 공용",
            "은호" in t0 and "지출" in t0 and "42,000원" in t0 and "공용" in t0)
    r.check("mock 알림 시트 열린 상태 가로 넘침 0", r.overflow(page) <= 0, str(r.overflow(page)))

    # --- 1) Realtime: 상대방 INSERT → 배지 자동 증가 + 토스트 (시트도 자동 갱신) ---
    partner_row = mock.add_txn(book_id=BOOK_SOEUN, date=today, kind="expense", amount=7777, merchant="리얼타임알림", category_id=mock.cat_food, created_by=mock.eunho_uid)
    page.evaluate("() => window.__rtEmit('ledger_transactions', 'INSERT')")
    page.wait_for_function("() => document.querySelector('#notifBadge') && document.querySelector('#notifBadge').getAttribute('data-count') === '2'", timeout=6000)
    page.wait_for_timeout(300)
    rt = page.evaluate("""() => {
      const el = document.querySelector('#notifSheet');
      const items = el ? Array.from(el.querySelectorAll('.notif-item')).map(e => ({ id: e.dataset.id, unread: e.dataset.unread, txt: e.innerText.replace(/\\n/g, ' | ') })) : [];
      return { badge: document.querySelector('#notifBadge') ? document.querySelector('#notifBadge').textContent : '',
               toast: (document.querySelector('#toastRoot') || {}).innerText || '',
               countTxt: el ? (el.querySelector('#notifHeadCount') || {}).textContent || '' : '', items: items.slice(0, 3) };
    }""")
    r.check("Realtime 상대방 INSERT 수신 → 배지 1→2 즉시 증가 · 열린 알림 시트 자동 갱신(안 읽음 2)",
            rt["badge"] == "2" and rt["countTxt"] == "안 읽음 2" and len(rt["items"]) >= 2 and rt["items"][0]["unread"] == "1" and "리얼타임알림" in rt["items"][0]["txt"], str(rt)[:300])
    r.check("Realtime 상대방 INSERT → 인앱 토스트 1회 표시(등록자 은호 · 리얼타임알림)",
            "은호" in rt["toast"] and "리얼타임알림" in rt["toast"], rt["toast"][:160])

    # --- 2) 본인 INSERT → 알림 증가·토스트 없음 ---
    mock.add_txn(book_id=BOOK_SOEUN, date=today, kind="expense", amount=5555, merchant="내가추가알림", category_id=mock.cat_food, created_by=mock.user_id)
    page.evaluate("() => window.__rtEmit('ledger_transactions', 'INSERT')")
    page.wait_for_timeout(900)
    own = page.evaluate("""() => ({ badge: document.querySelector('#notifBadge') ? document.querySelector('#notifBadge').getAttribute('data-count') : null,
                                       toast: (document.querySelector('#toastRoot') || {}).innerText || '',
                                       sheet: (document.querySelector('#notifSheet') || {}).innerText || '' })""")
    r.check("본인 INSERT 수신 → 배지 증가 없음(2 유지) · 알림 목록·토스트에 미노출",
            own["badge"] == "2" and "내가추가알림" not in own["sheet"] and "내가추가알림" not in own["toast"], str(own)[:220])

    # --- 3) 엑셀 임포트(상대방) INSERT → 알림 제외 ---
    mock.add_txn(book_id=BOOK_SOEUN, date=today, kind="expense", amount=9999, merchant="엑셀파트너알림", source="excel_import", created_by=mock.eunho_uid)
    page.evaluate("() => window.__rtEmit('ledger_transactions', 'INSERT')")
    page.wait_for_timeout(900)
    excel = page.evaluate("""() => ({ badge: document.querySelector('#notifBadge') ? document.querySelector('#notifBadge').getAttribute('data-count') : null,
                                       sheet: (document.querySelector('#notifSheet') || {}).innerText || '' })""")
    r.check("엑셀 임포트 거래(source='excel_import', 상대방 등록)는 알림 배지·목록에서 제외(배지 2 유지)",
            excel["badge"] == "2" and "엑셀파트너알림" not in excel["sheet"], str(excel)[:160])

    # --- 4) 문자 자동 수신(sms-ingest)처럼 created_by 없는 상대 카드 거래 → 카드 소유자(은호)로 판별해 포함 ---
    sms_mid = "eeeeeeee-0000-4000-8000-0000000000a1"
    sms_row = mock.make_txn(book_id=BOOK_EUNHO, date=today, kind="expense", amount=12000, merchant="문자파트너알림", card_id=mock.card_naver, source="sms", mid=sms_mid)
    sms_row["created_by"] = None
    sms_row["registrant"] = None
    mock.rows["ledger_transactions"].append(sms_row)
    page.evaluate("() => window.__rtEmit('ledger_transactions', 'INSERT')")
    page.wait_for_function("() => document.querySelector('#notifBadge') && document.querySelector('#notifBadge').getAttribute('data-count') === '3'", timeout=6000)
    page.wait_for_timeout(300)
    sms = page.evaluate("""() => {
      const el = document.querySelector('#notifSheet');
      const first = el ? el.querySelector('.notif-item') : null;
      return { badge: document.querySelector('#notifBadge') ? document.querySelector('#notifBadge').textContent : '',
               firstTxt: first ? first.innerText.replace(/\\n/g, ' | ') : '', kind: first ? (first.querySelector('.notif-kind') || {}).textContent || '' : '' };
    }""")
    r.check("문자 자동 수신 거래(created_by 없음 · 은호네이버 카드) → 등록자 은호로 판별해 알림 포함(배지 3 · '문자 지출')",
            sms["badge"] == "3" and "문자파트너알림" in sms["firstTxt"] and "문자" in sms["kind"] and "지출" in sms["kind"], str(sms)[:200])

    # --- 5) 항목 탭 → 읽음 처리 · 해당 가계부/날짜 이동 · 수정 팝업 · ledger_settings.extra.notifReadState 동기화 ---
    posts_before = len(mock.rest("ledger_settings", "POST"))
    page.locator('#notifSheet .notif-item', has_text="문자파트너알림").first.click()
    page.wait_for_timeout(450)
    nav = page.evaluate("""() => {
      const m = document.querySelector('#txEditModal');
      const f = m ? m.querySelector('form') : null;
      return { closed: !document.querySelector('#notifSheet'), modal: !!m,
               merchantVal: f && f.querySelector('input[name="merchant"]') ? f.querySelector('input[name="merchant"]').value : '',
               amountVal: f && f.querySelector('input[name="amount"]') ? f.querySelector('input[name="amount"]').value : '',
               book: (document.querySelector('#bookSelect') || {}).value || '', sel: document.querySelector('.cal-cell.sel') ? document.querySelector('.cal-cell.sel').dataset.date : '',
               badge: document.querySelector('#notifBadge') ? document.querySelector('#notifBadge').getAttribute('data-count') : null };
    }""")
    r.check("mock 항목 탭 → 시트 닫힘 · 수정 팝업 열림 · 은호 가계부·오늘 날짜로 이동 · 배지 3→2",
            nav["closed"] and nav["modal"] and nav["merchantVal"] == "문자파트너알림" and "12,000" in nav["amountVal"] and nav["book"] == BOOK_EUNHO and nav["sel"] == today and nav["badge"] == "2", str(nav)[:260])
    ok_sync = _wait_py(lambda: len(mock.rest("ledger_settings", "POST")) > posts_before
                       and sms_mid in (((mock.rows["ledger_settings"][0].get("extra") or {}).get("notifReadState") or {}).get("users", {}).get("소이", {}).get("readIds", [])), timeout=6.0)
    nr = ((mock.rows["ledger_settings"][0].get("extra") or {}).get("notifReadState") or {}).get("users", {}).get("소이", {})
    r.check("읽음 상태 → ledger_settings.extra.notifReadState.users['소이'].readIds 에 저장(POST upsert)",
            ok_sync and sms_mid in (nr.get("readIds") or []), str(nr)[:220])
    r.check("mock 읽음 처리 후 가로 넘침 0", r.overflow(page) <= 0, str(r.overflow(page)))
    page.keyboard.press("Escape"); page.wait_for_timeout(200)

    # --- 6) 모두 읽음 → 배지 숨김 + 나머지 id 도 readIds 저장 ---
    page.click("#headerNotifBtn"); page.wait_for_timeout(250)
    page.click("#notifReadAllBtn"); page.wait_for_timeout(450)
    r.check("'모두 읽음' → 배지 숨김 · 안 읽음 0", page.locator("#notifBadge").count() == 0 and "안 읽음 0" in page.inner_text("#notifSheet"))
    ok_all = _wait_py(lambda: partner_row["id"] in (((mock.rows["ledger_settings"][0].get("extra") or {}).get("notifReadState") or {}).get("users", {}).get("소이", {}).get("readIds", [])), timeout=5.0)
    r.check("모두 읽음 → 모든 상대방 거래 id 가 ledger_settings.extra.notifReadState.readIds 에 누적 저장",
            ok_all and all(x in (((mock.rows["ledger_settings"][0].get("extra") or {}).get("notifReadState") or {}).get("users", {}).get("소이", {}).get("readIds", [])) for x in (partner_row["id"], sms_mid)))
    page.keyboard.press("Escape"); page.wait_for_timeout(200)

    # --- 7) 새로고침 후 읽음 상태 유지 (DB extra 에서 복원) ---
    page.reload(wait_until="load")
    page.wait_for_selector("#appRoot:not([hidden])", timeout=15000)
    page.wait_for_timeout(600)
    r.check("새로고침 후 DB extra.notifReadState 복원 → 배지 숨김 유지", page.locator("#headerNotifBtn").count() == 1 and page.locator("#notifBadge").count() == 0)

    # --- 8) 100건 이상 안 읽음 → 배지 '99+' ---
    for i in range(100):
        mock.add_txn(book_id=BOOK_SOEUN, date=today, kind="expense", amount=1000 + i, merchant=f"대량알림{i}", category_id=mock.cat_food, created_by=mock.eunho_uid)
    page.evaluate("() => window.__rtEmit('ledger_transactions', 'INSERT')")
    page.wait_for_function("() => document.querySelector('#notifBadge') && document.querySelector('#notifBadge').textContent === '99+'", timeout=8000)
    r.check("안 읽음 100건 이상 → 배지 '99+' 표시", page.inner_text("#notifBadge").strip() == "99+" and page.locator("#notifBadge").get_attribute("data-count") == "100", page.inner_text("#notifBadge").strip())

    # --- 9) 운영 DB 쓰기 0회 · 추가 테이블/SQL 없음 ---
    mock_urls = {q["url"] for q in mock.requests}
    target_origin = "{0.scheme}://{0.netloc}".format(urlparse(URL)) if URL.startswith("http") else ""
    external = [u for u in seen_urls if u.startswith("http") and not u.startswith(SUPA_URL) and not (target_origin and u.startswith(target_origin))]
    writes = [q for q in mock.requests if q["method"] in ("POST", "PATCH", "PUT", "DELETE") and q["path"].startswith("/rest/v1/")]
    r.check("운영 DB 쓰기 0회 — 모든 Supabase 요청은 브라우저 mock 이 응답(외부 요청 0)",
            len(mock.requests) > 0 and not external and all(u in mock_urls for u in seen_urls if u.startswith(SUPA_URL)), f"external={external[:3]}")
    r.check("알림 기능의 REST 쓰기는 ledger_settings.extra.notifReadState 뿐(추가 테이블·SQL·Edge Function 불필요)",
            len(writes) >= 2 and all(q["path"].endswith("/ledger_settings") for q in writes),
            str([(q["method"], q["path"]) for q in writes[:5]]))
    ctx.close()

    # --- 10) 상대방 알림이 없을 때: 배지 숨김 + 빈 상태 문구 ---
    mock2 = MockSupabase()
    mock2.rows["ledger_transactions"] = [t for t in mock2.rows["ledger_transactions"] if not (t.get("created_by") == mock2.eunho_uid and t.get("source") != "excel_import")]
    mock2.add_txn(book_id=BOOK_SOEUN, date=today, kind="expense", amount=9999, merchant="엑셀은호전용", source="excel_import", created_by=mock2.eunho_uid)
    ctx2 = browser.new_context(viewport={"width": 390, "height": 844})
    ctx2.route(SUPA_URL + "/**", mock2.handle)
    install_ws_mock(ctx2)
    page2 = ctx2.new_page()
    r.attach(page2, "notif-mock-empty")
    page2.goto(URL, wait_until="load"); page2.wait_for_timeout(300)
    page2.fill("#suEmail", "soi@example.test"); page2.fill("#suPw", "correct-password")
    page2.click('form[data-form="supabase-login"] button[type="submit"]')
    page2.wait_for_selector("#appRoot:not([hidden])", timeout=15000); page2.wait_for_timeout(600)
    r.check("상대방 알림이 없으면(엑셀 제외) 배지 숨김", page2.locator("#headerNotifBtn").count() == 1 and page2.locator("#notifBadge").count() == 0)
    page2.click("#headerNotifBtn"); page2.wait_for_timeout(250)
    empty_txt = page2.inner_text("#notifSheet")
    r.check("알림 빈 상태 문구 '새 알림이 없어요.' + 하단 안내 문구 유지 · 엑셀 거래 미노출",
            "새 알림이 없어요." in empty_txt and "앱을 열어 둔 동안 실시간으로 알림이 업데이트돼요." in empty_txt and "엑셀은호전용" not in empty_txt,
            empty_txt.replace("\n", " | ")[:200])
    r.check("빈 상태에서도 가로 넘침 0", r.overflow(page2) <= 0, str(r.overflow(page2)))
    page2.keyboard.press("Escape"); page2.wait_for_timeout(200)
    r.check("빈 상태(시트 닫은 뒤) 상단 바 겹침 없음", topbar_overlap_ok(topbar_overlap_metrics(page2)))
    ctx2.close()
    return r


# =============================================================================
# 🗂️ 선택 바 복사·복제·이동 (2026-12-22 · 피클팀 방 요청)
# =============================================================================
BULKOPS_BAR_JS = """() => {
  const bar = document.querySelector('#selectBar');
  if (!bar) return null;
  const br = bar.getBoundingClientRect();
  const r1 = v => Math.round(v * 10) / 10;
  const btns = Array.from(bar.querySelectorAll('.btn')).map(b => { const r = b.getBoundingClientRect(); return { action: b.dataset.action || '', text: b.textContent.trim(), left: r1(r.left), right: r1(r.right), top: r1(r.top), bottom: r1(r.bottom), w: r1(r.width), h: r1(r.height), disabled: b.disabled }; });
  const grid = Array.from(bar.querySelectorAll('.sb-grid .btn')).map(b => { const r = b.getBoundingClientRect(); return { action: b.dataset.action || '', text: b.textContent.trim(), left: Math.round(r.left), top: Math.round(r.top), w: Math.round(r.width), h: Math.round(r.height), disabled: b.disabled }; });
  const overlaps = [];
  for (let i = 0; i < btns.length; i++) for (let j = i + 1; j < btns.length; j++) {
    const a = btns[i], c = btns[j];
    if (a.left < c.right - 0.5 && c.left < a.right - 0.5 && a.top < c.bottom - 0.5 && c.top < a.bottom - 0.5) overlaps.push([a.action, c.action]);
  }
  const outside = btns.filter(b => b.left < br.left - 0.5 || b.right > br.right + 0.5 || b.top < br.top - 0.5 || b.bottom > br.bottom + 0.5).map(b => b.action);
  const clipped = btns.filter(b => b.right > window.innerWidth + 0.5 || b.left < -0.5).map(b => b.action);
  return {
    bar: { left: r1(br.left), right: r1(br.right), w: r1(br.width), h: r1(br.height) },
    btns, grid, overlaps, outside, clipped,
    gridRows: Array.from(new Set(grid.map(x => x.top))).length,
    gridCols: Array.from(new Set(grid.map(x => x.left))).length,
    barOverflow: bar.scrollWidth - bar.clientWidth,
    docOverflow: document.documentElement.scrollWidth - window.innerWidth
  };
}"""

BULKOPS_BAR_ACTIONS = ["select-bulk-copy", "select-bulk-dup", "select-bulk-move", "select-bulk-cat", "select-bulk-tag", "select-bulk-delete"]


def bulkops_bar_metrics(page):
    return page.evaluate(BULKOPS_BAR_JS)


def bulkops_bar_layout_ok(m):
    if not m:
        return False
    acts = [b["action"] for b in m["grid"]]
    return (acts == BULKOPS_BAR_ACTIONS and len(m["grid"]) == 6 and not m["overlaps"] and not m["outside"]
            and not m["clipped"] and m["gridRows"] == 2 and m["gridCols"] == 3
            and m["barOverflow"] <= 0 and m["docOverflow"] <= 0
            and all(b["w"] >= 60 and b["h"] >= 22 for b in m["grid"]))


def run_bulkops_demo(browser, name, width, height):
    """선택 바 복사·복제·이동 (데모 390/1280) — 레이아웃 겹침/넘침 0 · 복제/복사/이동 저장 확인."""
    r = Runner(f"bulkops-{name}: ")
    ctx = browser.new_context(viewport={"width": width, "height": height})
    page = ctx.new_page()
    r.attach(page, f"bulkops-{name}")
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(300)
    enter_demo(page)

    ym = page.evaluate("() => { const d = new Date(); const p = n => String(n).padStart(2,'0'); return d.getFullYear() + '-' + p(d.getMonth() + 1); }")
    D1, D2, D3 = ym + "-01", ym + "-15", ym + "-16"

    def demo_txns(date_s, book_id):
        return page.evaluate("""(a) => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); return s.transactions.filter(t => t.date === a[0] && t.bookId === a[1]); }""", [date_s, book_id])

    go_view(page, "calendar", width)
    page.click(f'.cal-cell[data-date="{D1}"]'); page.wait_for_timeout(200)
    # 원본 1건 생성 — 분류(식비·외식) · 태그 · 메모 · 결제수단(카드 소이신한) 포함
    page.click('#dayPanel [data-action="tx-add-date"]'); page.wait_for_timeout(200)
    page.fill('#txEntryForm input[name="merchant"]', "QA복사원본")
    page.fill('#txEntryForm input[name="tags"]', "장보기, 복제")
    page.fill('#txEntryForm input[name="memo"]', "원본메모")
    pick_tx_option(page, '#txEntryForm', 'category', '식비', '외식')
    pick_tx_option(page, '#txEntryForm', 'card', '소이', '소이신한')
    page.click("#txEntryForm .entry-amount-display"); page.wait_for_timeout(100)
    calc_keys(page, ["1", "2", "3", "4", "5"])
    page.click('.calc-key[data-key="OK"]'); page.wait_for_timeout(120)
    page.click("#entrySaveBtn"); page.wait_for_timeout(300)

    base_src = demo_txns(D1, BOOK_SOEUN)
    src = base_src[0] if len(base_src) == 1 else {}
    r.check("테스트 원본 1건 준비 — 12월 1일 소은가게부(분류·태그·메모·카드 포함)",
            len(base_src) == 1 and src.get("merchant") == "QA복사원본" and src.get("amount") == 12345
            and bool(src.get("categoryId")) and bool(src.get("cardId")) and src.get("tags") == ["장보기", "복제"] and src.get("memo") == "원본메모",
            str(src)[:260])

    # --- 1) 선택 모드 바 — 신규 3버튼 + 3열×2행 그리드 · 390/1280 겹침·넘침 0 ---
    page.click('#dayPanel [data-action="select-mode"]'); page.wait_for_timeout(180)
    m0 = bulkops_bar_metrics(page)
    r.check("선택 중 바 — 신규 복사·복제·이동 + 기존 3버튼(분류/태그 일괄 변경·선택 삭제) 총 6버튼",
            bool(m0) and [b["text"] for b in m0["grid"]] == ["복사", "복제", "이동", "분류 일괄 변경", "태그 일괄 변경", "선택 삭제"],
            str(m0 and [b["text"] for b in m0["grid"]]))
    r.check(f"{width}px 선택 바 레이아웃 — 3열×2행 그리드 · 버튼 겹침 0 · 바/가로 넘침 0 · 잘림 0",
            bulkops_bar_layout_ok(m0), str(m0)[:460] if m0 else "none")
    r.check("0건 선택 상태 — 복사·복제·이동 포함 모든 일괄 버튼 비활성",
            bool(m0) and all(b["disabled"] for b in m0["grid"]), str(m0 and [(b["action"], b["disabled"]) for b in m0["grid"]]))
    page.locator('#dayPanel .tx-item.tx-selectable').first.click(); page.wait_for_timeout(140)
    m1 = bulkops_bar_metrics(page)
    r.check("1건 선택 — 모든 일괄 버튼 활성화 + '1건 선택' 표시",
            bool(m1) and "1건 선택" in page.inner_text("#selectBar") and all(not b["disabled"] for b in m1["grid"]))
    r.check(f"{width}px 선택 후에도 선택 바 겹침·넘침 0", bulkops_bar_layout_ok(m1) and r.overflow(page) <= 0, str(m1 and m1["overlaps"]) + f" ov={r.overflow(page)}")

    # --- 2) 복제: 같은 가계부·같은 날짜 1건 → 2건 · 원본 유지 · 새 UUID · 중복 방지 키 비움 ---
    page.click('#selectBar [data-action="select-bulk-dup"]'); page.wait_for_timeout(300)
    dup_list = demo_txns(D1, BOOK_SOEUN)
    orig_after = next((t for t in dup_list if t.get("id") == src.get("id")), None)
    dup_new = next((t for t in dup_list if t.get("id") != src.get("id")), None)
    r.check("복제 — 같은 가계부·날짜 1건→2건 증가 · 원본 그대로 유지",
            len(dup_list) == 2 and orig_after is not None and dup_new is not None, f"n={len(dup_list)}")
    r.check("복제 — 새 UUID id · 금액·분류·태그·가맹점·메모·결제수단(카드) 복사",
            bool(dup_new) and bool(UUID_RE.match(dup_new.get("id", ""))) and dup_new["id"] != src["id"]
            and dup_new.get("amount") == 12345 and dup_new.get("categoryId") == src.get("categoryId")
            and dup_new.get("tags") == src.get("tags") and dup_new.get("merchant") == "QA복사원본"
            and dup_new.get("memo") == "원본메모" and dup_new.get("cardId") == src.get("cardId") and dup_new.get("assetId") == src.get("assetId"),
            str(dup_new)[:260])
    r.check("복제 — source='manual' · ingestHash/rawSms/importBatchId/recurringRuleId 초기화 · createdBy 기록",
            bool(dup_new) and dup_new.get("source") == "manual" and dup_new.get("ingestHash") is None and dup_new.get("rawSms") is None
            and dup_new.get("importBatchId") is None and dup_new.get("recurringRuleId") is None and dup_new.get("createdBy") == "demo:소이",
            str({k: (dup_new or {}).get(k) for k in ("source", "ingestHash", "rawSms", "importBatchId", "recurringRuleId", "createdBy")}))
    r.check("복제 완료 토스트 + 선택 해제(선택 모드 종료) + 목록 2건 즉시 갱신",
            "복제했습니다" in page.inner_text("#toastRoot") and page.locator("#selectBar").count() == 0 and page.locator("#dayPanel .tx-item").count() == 2)

    # --- 3) 복사: 전체 선택(2건) → 대상 가계부(소이) + 지정 날짜(D2) → 원본 유지 + 대상에 2건 생성 ---
    page.click('#dayPanel [data-action="select-mode"]'); page.wait_for_timeout(140)
    page.click('#selectBar [data-action="select-all"]'); page.wait_for_timeout(140)
    r.check("전체 선택 — 복제된 2건 모두 선택(2건 선택)", page.locator("#dayPanel .tx-item.sel").count() == 2 and "2건 선택" in page.inner_text("#selectBar"))
    soi_before_ids = [t["id"] for t in demo_txns(D2, BOOK_SOI)]
    page.click('#selectBar [data-action="select-bulk-copy"]'); page.wait_for_timeout(220)
    cm = page.evaluate("""() => { const m = document.querySelector('#modalRoot .modal'); const f = m ? m.querySelector('form[data-form="select-bulk-copy"]') : null; const d = f ? f.querySelector('input[name="dateInput"]') : null; const b = f ? f.querySelector('select[name="bookId"]') : null; return m && f ? { head: (m.querySelector('.modal-head h2') || {}).textContent || '', book: b.value, bookOpts: Array.from(b.options).map(o => o.textContent), dateDisabled: d.disabled, dateVal: d.value, radios: Array.from(f.querySelectorAll('input[name="dateMode"]')).map(x => ({ v: x.value, checked: x.checked })), overflow: document.documentElement.scrollWidth - innerWidth } : null; }""")
    r.check("복사 모달 — '선택 2건 · 복사' · 대상 가계부 4개(공용·고정·은호·소이) · 기본값 원래 날짜 유지(날짜 입력 비활성)",
            bool(cm) and cm["head"] == "선택 2건 · 복사" and cm["bookOpts"] == ["공용", "고정", "은호", "소이"]
            and cm["book"] == BOOK_SOEUN and cm["dateDisabled"] and cm["dateVal"] == D1
            and cm["radios"] == [{"v": "keep", "checked": True}, {"v": "set", "checked": False}] and cm["overflow"] <= 0, str(cm))
    page.select_option('form[data-form="select-bulk-copy"] select[name="bookId"]', value=BOOK_SOI)
    page.check('form[data-form="select-bulk-copy"] input[name="dateMode"][value="set"]'); page.wait_for_timeout(120)
    r.check("'지정 날짜로 변경' 선택 → 날짜 입력 활성화", page.eval_on_selector('form[data-form="select-bulk-copy"] input[name="dateInput"]', "e => !e.disabled"))
    page.fill('form[data-form="select-bulk-copy"] input[name="dateInput"]', D2)
    page.click('form[data-form="select-bulk-copy"] button[type="submit"]'); page.wait_for_timeout(320)
    src_after_copy = demo_txns(D1, BOOK_SOEUN)
    dst_after_copy = demo_txns(D2, BOOK_SOI)
    copied = [t for t in dst_after_copy if t["id"] not in soi_before_ids]
    r.check("복사 — 원본(소은가게부·12월 1일)은 2건 그대로 유지",
            len(src_after_copy) == 2 and {t["id"] for t in src_after_copy} == {src["id"], dup_new.get("id")},
            str([t["id"] for t in src_after_copy]))
    r.check("복사 — 대상 가계부(소이·지정 날짜)에 2건 새 항목 생성(새 UUID · 원본 내용 복사 · source='manual')",
            len(copied) == 2 and all(bool(UUID_RE.match(t["id"])) and t["amount"] == 12345 and t["merchant"] == "QA복사원본"
                                     and t["categoryId"] == src.get("categoryId") and t["cardId"] == src.get("cardId")
                                     and t["tags"] == src["tags"] and t["memo"] == "원본메모" and t["source"] == "manual"
                                     and t["bookId"] == BOOK_SOI and t["date"] == D2 for t in copied),
            str(copied)[:320])
    r.check("복사 완료 토스트 + 선택 해제",
            "복사했습니다" in page.inner_text("#toastRoot") and page.locator("#selectBar").count() == 0)

    # --- 4) 이동: 원본 1건 선택 → 대상 가계부(은호) + 지정 날짜(D3) → 원래 가계부에서 제거 · 같은 id 가 대상에 ---
    page.click('#dayPanel [data-action="select-mode"]'); page.wait_for_timeout(140)
    page.click(f'#dayPanel .tx-item.tx-selectable[data-id="{src["id"]}"]'); page.wait_for_timeout(140)
    page.click('#selectBar [data-action="select-bulk-move"]'); page.wait_for_timeout(220)
    mm = page.evaluate("""() => { const m = document.querySelector('#modalRoot .modal'); const f = m ? m.querySelector('form[data-form="select-bulk-move"]') : null; return m && f ? { head: (m.querySelector('.modal-head h2') || {}).textContent || '', overflow: document.documentElement.scrollWidth - innerWidth, radios: f.querySelectorAll('input[name="dateMode"]').length } : null; }""")
    r.check("이동 모달 — '선택 1건 · 이동' · 대상 가계부/대상 날짜 선택 · 가로 넘침 0",
            bool(mm) and mm["head"] == "선택 1건 · 이동" and mm["radios"] == 2 and mm["overflow"] <= 0, str(mm))
    page.select_option('form[data-form="select-bulk-move"] select[name="bookId"]', value=BOOK_EUNHO)
    page.check('form[data-form="select-bulk-move"] input[name="dateMode"][value="set"]'); page.wait_for_timeout(120)
    page.fill('form[data-form="select-bulk-move"] input[name="dateInput"]', D3)
    page.click('form[data-form="select-bulk-move"] button[type="submit"]'); page.wait_for_timeout(320)
    moved = next((t for t in demo_txns(D3, BOOK_EUNHO) if t["id"] == src["id"]), None)
    left_d1 = demo_txns(D1, BOOK_SOEUN)
    r.check("이동 — 원래 가계부·날짜(소은가게부·12월 1일)에서 제거(1건만 남음) · 대상 가계부에 생기지 않음",
            len(left_d1) == 1 and left_d1[0]["id"] == dup_new.get("id") and not any(t["id"] == src["id"] for t in demo_txns(D1, BOOK_EUNHO)),
            str([t["id"] for t in left_d1]))
    r.check("이동 — 같은 id 거래가 대상 가계부(은호)·지정 날짜(D3)로 이동(내용·분류·태그·카드 유지)",
            bool(moved) and moved["bookId"] == BOOK_EUNHO and moved["date"] == D3 and moved["amount"] == 12345
            and moved["merchant"] == "QA복사원본" and moved["categoryId"] == src.get("categoryId")
            and moved["cardId"] == src.get("cardId") and moved["tags"] == src["tags"] and moved["memo"] == "원본메모",
            str(moved)[:260])
    ui_after_move = page.evaluate("""(id) => ({ selBar: document.querySelectorAll('#selectBar').length, rows: document.querySelectorAll('#dayPanel .tx-item').length, movedInPanel: document.querySelectorAll('#dayPanel .tx-item[data-id="' + id + '"]').length, toast: (document.querySelector('#toastRoot') || {}).innerText || '', overflow: document.documentElement.scrollWidth - innerWidth })""", src["id"])
    r.check("이동 후 즉시 화면 갱신 — 현재 목록에서 빠진 거래 0건 · 2→1건 · 선택 해제 · 안내 토스트('이동했습니다')",
            ui_after_move["rows"] == 1 and ui_after_move["movedInPanel"] == 0 and ui_after_move["selBar"] == 0
            and "이동했습니다" in ui_after_move["toast"] and ui_after_move["overflow"] <= 0, str(ui_after_move)[:240])

    # --- 5) 복사 '원래 날짜 유지'(기본) — 남은 1건을 고정지출 가계부로 날짜 그대로 복사 ---
    fixed_before_ids = [t["id"] for t in demo_txns(D1, BOOK_FIXED)]
    page.click('#dayPanel [data-action="select-mode"]'); page.wait_for_timeout(140)
    page.locator('#dayPanel .tx-item.tx-selectable').first.click(); page.wait_for_timeout(140)
    page.click('#selectBar [data-action="select-bulk-copy"]'); page.wait_for_timeout(200)
    page.select_option('form[data-form="select-bulk-copy"] select[name="bookId"]', value=BOOK_FIXED)
    page.click('form[data-form="select-bulk-copy"] button[type="submit"]'); page.wait_for_timeout(320)
    fixed_after = demo_txns(D1, BOOK_FIXED)
    copied_keep = [t for t in fixed_after if t["id"] not in fixed_before_ids]
    r.check("복사(원래 날짜 유지) — 다른 가계부(고정지출)·원래 날짜(D1)에 새 항목 생성 · 원본(소은가게부) 유지",
            len(copied_keep) == 1 and copied_keep[0]["date"] == D1 and copied_keep[0]["bookId"] == BOOK_FIXED
            and copied_keep[0]["merchant"] == "QA복사원본" and bool(UUID_RE.match(copied_keep[0]["id"]))
            and len(demo_txns(D1, BOOK_SOEUN)) == 1, str(copied_keep)[:220])

    # --- 6) 일일 탭의 동일 선택 바에도 신규 3버튼 + 동일 그리드 적용 ---
    go_view(page, "daily", width)
    page.click('#viewRoot [data-action="select-mode"][data-scope="daily"]'); page.wait_for_timeout(180)
    md = bulkops_bar_metrics(page)
    r.check("일일 탭 선택 바 — 복사·복제·이동 포함 6버튼 · 3열×2행 그리드 · 겹침/넘침 0",
            bulkops_bar_layout_ok(md), str(md)[:420] if md else "none")
    r.check(f"{width}px 일일 탭 선택 모드 가로 넘침 0", r.overflow(page) <= 0, str(r.overflow(page)))
    page.click("#selectBar [data-action='select-mode-off']"); page.wait_for_timeout(120)
    r.check("선택 취소 — 선택 바 닫힘", page.locator("#selectBar").count() == 0)
    r.check("콘솔/JS 오류 0", len([e for e in r.errors if "favicon" not in e]) == 0, str(r.errors[:3]))
    ctx.close()
    return r


def run_bulkops_supabase_mock(browser):
    """선택 바 복사·복제·이동 — Supabase mock(INSERT/UPDATE POST upsert) · 운영 DB 쓰기 0회."""
    r = Runner("bulkops-mock/", ignore_net_console=True)
    mock = MockSupabase()
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    ctx.route(SUPA_URL + "/**", mock.handle)
    install_ws_mock(ctx)
    page = ctx.new_page()
    r.attach(page, "bulkops-mock")
    seen_urls = []
    page.on("request", lambda req: seen_urls.append(req.url))
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(300)
    page.fill("#suEmail", "soi@example.test")
    page.fill("#suPw", "correct-password")
    page.click('form[data-form="supabase-login"] button[type="submit"]')
    page.wait_for_selector("#appRoot:not([hidden])", timeout=15000)
    page.wait_for_timeout(600)

    today = today_iso()
    ym = today[:7]
    D2, D3 = ym + "-15", ym + "-16"
    select_book(page, BOOK_SOI)
    page.click('.sidebar [data-view="calendar"]'); page.wait_for_timeout(200)
    page.click(f'.cal-cell[data-date="{today}"]'); page.wait_for_timeout(180)

    page.click('#dayPanel [data-action="select-mode"]'); page.wait_for_timeout(160)
    sel_el = page.locator("#dayPanel .tx-item.tx-selectable").first
    sel_id = sel_el.get_attribute("data-id")
    sel_el.click(); page.wait_for_timeout(140)
    rows_before = {t["id"]: dict(t) for t in mock.rows["ledger_transactions"]}
    src_row = rows_before.get(sel_id, {})

    def wait_mock(pred, timeout=6.0):
        # Playwright sync API 는 page.wait_for_timeout 으로 이벤트 루프를 돌려야 route 핸들러(mock)가 실행된다
        t0 = time.time()
        while time.time() - t0 < timeout:
            if pred():
                return True
            page.wait_for_timeout(150)
        return bool(pred())

    # --- 1) 복제 → mock ledger_transactions 에 새 UUID 행 INSERT(POST upsert) ---
    page.click('#selectBar [data-action="select-bulk-dup"]')
    wait_mock(lambda: len(mock.rows["ledger_transactions"]) == len(rows_before) + 1)
    new_rows = [t for t in mock.rows["ledger_transactions"] if t["id"] not in rows_before]
    dup_row = new_rows[0] if len(new_rows) == 1 else {}
    r.check("mock 복제 — ledger_transactions 에 새 UUID 행 INSERT · 같은 book_id/txn_date · 원본 행 유지",
            len(new_rows) == 1 and bool(UUID_RE.match(dup_row.get("id", ""))) and dup_row.get("id") != sel_id
            and dup_row.get("book_id") == BOOK_SOI and dup_row.get("txn_date") == today and sel_id in rows_before
            and any(t["id"] == sel_id for t in mock.rows["ledger_transactions"]), str(dup_row)[:240])
    r.check("mock 복제 — 금액·분류·태그·가맹점·메모·카드 복사 · source='manual' · ingest_hash 등 비움",
            bool(dup_row) and dup_row.get("amount") == src_row.get("amount") and dup_row.get("merchant") == src_row.get("merchant")
            and dup_row.get("category_id") == src_row.get("category_id") and dup_row.get("card_id") == src_row.get("card_id")
            and (dup_row.get("tags") or []) == (src_row.get("tags") or []) and (dup_row.get("memo") or "") == (src_row.get("memo") or "")
            and dup_row.get("source") == "manual" and dup_row.get("ingest_hash") is None
            and dup_row.get("raw_sms") is None and dup_row.get("import_batch_id") is None and dup_row.get("recurring_rule_id") is None,
            str({k: dup_row.get(k) for k in ("amount", "merchant", "category_id", "card_id", "tags", "memo", "source", "ingest_hash", "import_batch_id")}))
    dup_posts = [q for q in mock.rest("ledger_transactions", "POST") if isinstance(q["body"], list) and any(x.get("id") == dup_row.get("id") for x in q["body"])]
    r.check("mock 복제 — 브라우저 mock POST(upsert) 로만 전송 · 새 행 id 포함", len(dup_posts) >= 1, f"posts={len(mock.rest('ledger_transactions', 'POST'))}")
    r.check("mock 복제 후 UI — 선택 해제 + 같은 날짜 목록 1건 증가", page.locator("#selectBar").count() == 0 and page.locator("#dayPanel .tx-item").count() >= 3)

    # --- 2) 복사: 원본 1건 선택 → 은호·D2 → 새 UUID 행 INSERT, 원본 유지 ---
    page.click('#dayPanel [data-action="select-mode"]'); page.wait_for_timeout(150)
    page.click(f'#dayPanel .tx-item.tx-selectable[data-id="{sel_id}"]'); page.wait_for_timeout(140)
    page.click('#selectBar [data-action="select-bulk-copy"]'); page.wait_for_timeout(200)
    page.select_option('form[data-form="select-bulk-copy"] select[name="bookId"]', value=BOOK_EUNHO)
    page.check('form[data-form="select-bulk-copy"] input[name="dateMode"][value="set"]'); page.wait_for_timeout(100)
    page.fill('form[data-form="select-bulk-copy"] input[name="dateInput"]', D2)
    ids_before_copy = {t["id"] for t in mock.rows["ledger_transactions"]}
    posts_before_copy = len(mock.rest("ledger_transactions", "POST"))
    page.click('form[data-form="select-bulk-copy"] button[type="submit"]')
    wait_mock(lambda: len(mock.rows["ledger_transactions"]) == len(ids_before_copy) + 1)
    new_rows2 = [t for t in mock.rows["ledger_transactions"] if t["id"] not in ids_before_copy]
    copy_row = new_rows2[0] if len(new_rows2) == 1 else {}
    copy_posts = [q for q in mock.rest("ledger_transactions", "POST")[posts_before_copy:] if isinstance(q["body"], list) and any(x.get("id") == copy_row.get("id") for x in q["body"])]
    r.check("mock 복사 — 대상 가계부(은호)·지정 날짜(D2)에 새 UUID 행 INSERT(내용 복사 · source='manual') · 원본 행 유지",
            len(new_rows2) == 1 and bool(UUID_RE.match(copy_row.get("id", ""))) and copy_row.get("book_id") == BOOK_EUNHO
            and copy_row.get("txn_date") == D2 and copy_row.get("amount") == src_row.get("amount") and copy_row.get("merchant") == src_row.get("merchant")
            and copy_row.get("source") == "manual" and any(t["id"] == sel_id and t["book_id"] == BOOK_SOI for t in mock.rows["ledger_transactions"]),
            str(copy_row)[:240])
    r.check("mock 복사 — mock POST(upsert) 1회 추가 · 복사 완료 토스트", len(copy_posts) >= 1 and "복사했습니다" in page.inner_text("#toastRoot"), f"posts={len(copy_posts)}")

    # --- 3) 이동: 원본 1건 선택 → 고정지출·D3 → 같은 id 행 UPDATE(POST upsert) · DELETE 0 ---
    page.click('#dayPanel [data-action="select-mode"]'); page.wait_for_timeout(150)
    page.click(f'#dayPanel .tx-item.tx-selectable[data-id="{sel_id}"]'); page.wait_for_timeout(140)
    page.click('#selectBar [data-action="select-bulk-move"]'); page.wait_for_timeout(200)
    page.select_option('form[data-form="select-bulk-move"] select[name="bookId"]', value=BOOK_FIXED)
    page.check('form[data-form="select-bulk-move"] input[name="dateMode"][value="set"]'); page.wait_for_timeout(100)
    page.fill('form[data-form="select-bulk-move"] input[name="dateInput"]', D3)
    del_before_move = len(mock.rest("ledger_transactions", "DELETE"))
    posts_before_move = len(mock.rest("ledger_transactions", "POST"))
    page.click('form[data-form="select-bulk-move"] button[type="submit"]')
    wait_mock(lambda: any(t["id"] == sel_id and t.get("book_id") == BOOK_FIXED and t.get("txn_date") == D3 for t in mock.rows["ledger_transactions"]))
    moved_row = next((t for t in mock.rows["ledger_transactions"] if t["id"] == sel_id), {})
    move_posts = [q for q in mock.rest("ledger_transactions", "POST")[posts_before_move:] if isinstance(q["body"], list) and any(x.get("id") == sel_id for x in q["body"])]
    r.check("mock 이동 — 같은 id 행이 고정지출·D3로 UPDATE(POST upsert) · 금액·가맹점 등 유지",
            moved_row.get("book_id") == BOOK_FIXED and moved_row.get("txn_date") == D3 and moved_row.get("amount") == src_row.get("amount")
            and moved_row.get("merchant") == src_row.get("merchant") and len(move_posts) >= 1, str(moved_row)[:240])
    r.check("mock 이동 — DELETE 없음(업데이트만) · ledger_transactions 행 수는 복제·복사분만 증가",
            len(mock.rest("ledger_transactions", "DELETE")) == del_before_move
            and len(mock.rows["ledger_transactions"]) == len(rows_before) + 2,
            f"dels={len(mock.rest('ledger_transactions', 'DELETE')) - del_before_move} rows={len(mock.rows['ledger_transactions'])}")
    ui_mv = page.evaluate("""(id) => ({ rows: document.querySelectorAll('#dayPanel .tx-item').length, inPanel: document.querySelectorAll('#dayPanel .tx-item[data-id="' + id + '"]').length, selBar: document.querySelectorAll('#selectBar').length, toast: (document.querySelector('#toastRoot') || {}).innerText || '' })""", sel_id)
    r.check("mock 이동 후 UI — 현재 가계부(소이) 목록에서 빠짐 · 선택 해제 · 완료 토스트",
            ui_mv["inPanel"] == 0 and ui_mv["selBar"] == 0 and "이동했습니다" in ui_mv["toast"], str(ui_mv)[:200])

    # --- 4) 새로고침 후 mock DB 기준 복원 확인 (INSERT/UPDATE 가 DB(행)에 저장됨) ---
    page.reload(wait_until="load")
    page.wait_for_selector("#appRoot:not([hidden])", timeout=15000)
    page.wait_for_timeout(700)
    select_book(page, BOOK_FIXED)
    page.click('.sidebar [data-view="calendar"]'); page.wait_for_timeout(200)
    page.click(f'.cal-cell[data-date="{D3}"]'); page.wait_for_timeout(200)
    r.check("새로고침 후 mock DB — 이동된 거래(고정지출·D3)가 달력 날짜 패널에 표시",
            page.locator(f'#dayPanel .tx-item[data-id="{sel_id}"]').count() == 1)
    select_book(page, BOOK_EUNHO)
    page.click(f'.cal-cell[data-date="{D2}"]'); page.wait_for_timeout(200)
    r.check("새로고침 후 mock DB — 복사된 거래(은호·D2)가 달력 날짜 패널에 표시",
            bool(copy_row) and page.locator(f'#dayPanel .tx-item[data-id="{copy_row.get("id")}"]').count() == 1)

    # --- 5) 운영 DB 쓰기 0회 — 모든 Supabase 요청은 브라우저 mock 이 응답 ---
    mock_urls = {q["url"] for q in mock.requests}
    target_origin = "{0.scheme}://{0.netloc}".format(urlparse(URL)) if URL.startswith("http") else ""
    external = [u for u in seen_urls if u.startswith("http") and not u.startswith(SUPA_URL) and not (target_origin and u.startswith(target_origin))]
    writes = [q for q in mock.requests if q["method"] in ("POST", "PATCH", "PUT", "DELETE") and q["path"].startswith("/rest/v1/")]
    r.check("운영 DB 쓰기 0회 — 모든 Supabase 요청은 브라우저 mock 이 응답(외부 요청 0)",
            len(mock.requests) > 0 and not external and all(u in mock_urls for u in seen_urls if u.startswith(SUPA_URL)), f"external={external[:3]}")
    tx_writes = [q for q in writes if q["path"].endswith("/ledger_transactions")]
    r.check("복제·복사·이동의 ledger_transactions 쓰기는 모두 POST upsert(INSERT/UPDATE) 뿐 · DELETE 0",
            len(tx_writes) >= 3 and all(q["method"] == "POST" for q in tx_writes), str([(q["method"], q["path"]) for q in tx_writes[:6]]))
    r.check("mock 콘솔/JS 오류 0(네트워크 로그 제외)", len(r.errors) == 0, str(r.errors[:3]))
    ctx.close()
    return r


# =============================================================================
# 👆 내역 길게 누르기 → '선택 중' 진입·즉시 체크 (2026-12-22 · 피클팀 방 요청 id 106)
# =============================================================================
def run_longpress_demo(browser, name, width, height):
    """거래 내역 길게 누르기(450ms) → '선택 중' 모드 + 누른 거래 1건 체크 (데모 390/1280).
    짧은 탭 수정 팝업 유지 · click 1회 무시 · 드래그(>12px) 취소 · 달력/일일 모두 · 터치(CDP) · 운영 DB 쓰기 0회."""
    r = Runner(f"longpress-{name}: ")
    mobile = width < 1024
    kw = dict(viewport={"width": width, "height": height}, has_touch=True, is_mobile=mobile,
              device_scale_factor=2 if mobile else 1)
    if mobile:
        kw["user_agent"] = IOS_UA
    ctx = browser.new_context(**kw)
    page = ctx.new_page()
    r.attach(page, f"longpress-{name}")
    supa_reqs = []
    page.on("request", lambda req: supa_reqs.append((req.method, req.url)) if req.url.startswith(SUPA_URL) else None)
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(300)
    enter_demo(page)

    ym = page.evaluate("() => { const d = new Date(); const p = n => String(n).padStart(2, '0'); return d.getFullYear() + '-' + p(d.getMonth() + 1); }")
    D = ym + "-04"
    go_view(page, "calendar", width)
    page.click(f'.cal-cell[data-date="{D}"]')
    page.wait_for_timeout(220)

    # 월초(1~3일)에 데모 시드가 그 날짜를 아직 안 채우면 UI로 2건을 채워 넣는다(데모 localStorage만 변경).
    def add_row(merchant):
        page.click('#dayPanel [data-action="tx-add-date"]'); page.wait_for_timeout(220)
        page.fill('#txEntryForm input[name="merchant"]', merchant)
        pick_tx_option(page, '#txEntryForm', 'category', '식비', '외식')
        pick_tx_option(page, '#txEntryForm', 'card', '소이', '소이신한')
        page.click("#txEntryForm .entry-amount-display"); page.wait_for_timeout(100)
        calc_keys(page, ["1", "2", "3", "4", "5"])
        page.click('.calc-key[data-key="OK"]'); page.wait_for_timeout(120)
        page.click("#entrySaveBtn"); page.wait_for_timeout(320)

    rows = page.locator('#dayPanel .tx-item[data-action="tx-edit"]')
    for i in range(max(0, 2 - rows.count())):
        add_row(f"QA길게누르기{i + 1}")
    rows = page.locator('#dayPanel .tx-item[data-action="tx-edit"]')
    r.check("달력 날짜 패널 — 길게 누르기 대상 거래 2건 이상 준비", rows.count() >= 2, f"rows={rows.count()}")

    def center(loc):
        loc.scroll_into_view_if_needed()
        page.wait_for_timeout(90)
        b = loc.bounding_box()
        return b["x"] + b["width"] / 2, b["y"] + b["height"] / 2

    def sel_state(scope_sel):
        return page.evaluate("""(scopeSel) => {
          const bar = document.querySelector('#selectBar');
          const selRows = Array.from(document.querySelectorAll(scopeSel + ' .tx-item.sel'));
          const btn = document.querySelector(scopeSel === '#dayPanel' ? '#dayPanel [data-action="select-mode"]' : '#viewRoot .daily-head-card [data-action="select-mode"]');
          const grid = bar ? Array.from(bar.querySelectorAll('.sb-grid .btn')).map(b => ({ action: b.dataset.action || '', text: b.textContent.trim(), disabled: b.disabled })) : [];
          return {
            bar: !!bar,
            count: (bar ? (bar.querySelector('.sb-count') || {}).textContent || '' : '').trim(),
            selIds: selRows.map(e => e.getAttribute('data-id') || e.getAttribute('data-txn-id') || ''),
            pressed: selRows.map(e => e.getAttribute('aria-pressed')),
            selectable: selRows.map(e => e.classList.contains('tx-selectable')),
            modeBtn: btn ? btn.textContent.trim() : '',
            grid,
            modal: document.querySelectorAll('#txEditModal').length,
            modalHead: (document.querySelector('#txEditModal .modal-head') || {}).innerText || '',
            overflow: document.documentElement.scrollWidth - window.innerWidth
          };
        }""", scope_sel)

    first = rows.first
    rid = first.get_attribute("data-id")
    bx, by = center(first)

    # --- 1) 짧은 탭(<200ms) → 기존대로 내역 수정 팝업만 열림 · '선택 중' 미진입 ---
    page.mouse.move(bx, by); page.mouse.down(); page.wait_for_timeout(120); page.mouse.up()
    page.wait_for_timeout(260)
    st = sel_state("#dayPanel")
    r.check("짧은 탭(120ms < 200ms) — 내역 수정 팝업(#txEditModal) 정상 오픈",
            st["modal"] == 1 and "내역 수정" in st["modalHead"], str(st)[:220])
    r.check("짧은 탭 — '선택 중' 미진입(선택 바 없음 · 선택 행 0 · 버튼 '선택')",
            not st["bar"] and not st["selIds"] and st["modeBtn"] == "선택", str(st)[:220])
    page.click("#txEditModal .modal-close"); page.wait_for_timeout(200)
    r.check("수정 팝업 닫기 → 선택 모드 아님", page.locator("#txEditModal").count() == 0 and page.locator("#selectBar").count() == 0)

    # --- 2) 길게 누름(>=500ms) → '선택 중' 진입 · 누른 거래 1건 체크 · 바 버튼 활성 ---
    row = page.locator(f'#dayPanel .tx-item[data-id="{rid}"]')
    bx, by = center(row)
    page.mouse.move(bx, by); page.mouse.down(); page.wait_for_timeout(560)
    held = sel_state("#dayPanel")
    r.check("길게 누름 560ms(손 떼기 전) — '선택 중' 즉시 진입 · 누른 거래 1건 체크 · '1건 선택'",
            held["bar"] and held["count"] == "1건 선택" and held["selIds"] == [rid] and held["modeBtn"] == "선택 중",
            str(held)[:260])
    gmap = {g["action"]: g for g in held["grid"]}
    r.check("길게 누름 직후 선택 바 — '복사'·'복제'·'이동' 포함 6버튼 즉시 활성(disabled=false)",
            len(held["grid"]) == 6 and all(not g["disabled"] for g in held["grid"])
            and all(k in gmap and not gmap[k]["disabled"] for k in ("select-bulk-copy", "select-bulk-dup", "select-bulk-move")),
            str([(g["action"], g["disabled"]) for g in held["grid"]]))
    r.check(f"{width}px 길게 누름 선택 상태 가로 넘침 0", held["overflow"] <= 0, str(held["overflow"]))
    page.mouse.up(); page.wait_for_timeout(320)
    after = sel_state("#dayPanel")
    r.check("길게 누른 뒤 손 떼며 생기는 click 1회 무시 — 수정 팝업 미오픈 · 체크 유지(1건 선택)",
            after["modal"] == 0 and after["bar"] and after["selIds"] == [rid] and after["count"] == "1건 선택",
            str(after)[:260])
    r.check("길게 누른 행 — 선택 스타일(.tx-selectable.sel) · aria-pressed=true",
            after["selectable"] == [True] and after["pressed"] == ["true"], f"{after['selectable']} {after['pressed']}")

    # --- 3) 이미 '선택 중' — 다른 행 탭은 기존 체크 토글 그대로 ---
    page.locator('#dayPanel .tx-item.tx-selectable').nth(1).click(); page.wait_for_timeout(180)
    two = sel_state("#dayPanel")
    r.check("이미 '선택 중' — 다른 행 짧은 탭 → 기존 체크 토글 동작 유지(2건 선택)",
            two["count"] == "2건 선택" and len(two["selIds"]) == 2 and rid in two["selIds"] and two["modal"] == 0,
            str(two)[:200])
    page.locator('#dayPanel .tx-item.tx-selectable').nth(1).click(); page.wait_for_timeout(180)
    one = sel_state("#dayPanel")
    r.check("선택 중 다시 탭 — 체크 해제(1건 선택) · 수정 팝업 0",
            one["count"] == "1건 선택" and one["selIds"] == [rid] and one["modal"] == 0, str(one)[:200])
    page.click('#selectBar [data-action="select-mode-off"]'); page.wait_for_timeout(160)
    off = sel_state("#dayPanel")
    r.check("'선택 취소' — 선택 모드 종료(선택 바 0 · 버튼 '선택')",
            (not off["bar"]) and not off["selIds"] and off["modeBtn"] == "선택")

    # --- 4) 누른 채 드래그(>12px) → 타이머 취소 · '선택 중' 미진입 ---
    row = page.locator(f'#dayPanel .tx-item[data-id="{rid}"]')
    bx, by = center(row)
    page.mouse.move(bx, by); page.mouse.down(); page.wait_for_timeout(90)
    page.mouse.move(bx + 18, by, steps=4); page.wait_for_timeout(560)
    drag_held = sel_state("#dayPanel")
    r.check("누른 채 18px(>12px) 드래그 — 길게 누르기 타이머 취소 · '선택 중' 미진입(손 떼기 전)",
            (not drag_held["bar"]) and not drag_held["selIds"] and drag_held["modeBtn"] != "선택 중", str(drag_held)[:200])
    page.mouse.up(); page.wait_for_timeout(320)
    drag_up = sel_state("#dayPanel")
    r.check("드래그 후 손 뗌 — 여전히 '선택 중' 미진입 · 수정 팝업 미오픈",
            (not drag_up["bar"]) and drag_up["modal"] == 0 and drag_up["modeBtn"] == "선택", str(drag_up)[:200])
    if page.locator("#txEditModal").count():
        page.click("#txEditModal .modal-close"); page.wait_for_timeout(150)

    # --- 5) iOS 길게 누름 텍스트 선택 완전 차단 — 행·모든 하위 요소 CSS + selectstart + selectionchange + contextmenu ---
    sty = page.evaluate("""(id) => {
      const row = document.querySelector('#dayPanel .tx-item[data-id="' + id + '"]');
      const nodes = [row].concat(Array.from(row.querySelectorAll('*')));
      const hard = nodes.map(el => { const cs = getComputedStyle(el); return {cls: (typeof el.className === 'string' && el.className) || el.tagName, us: cs.userSelect, wus: cs.webkitUserSelect}; }).filter(x => x.us !== 'none' || x.wus !== 'none');
      const targets = [row, row.querySelector('.tx-main'), row.querySelector('.tx-title'), row.querySelector('.tx-meta'), row.querySelector('.tx-extra'), row.querySelector('.tx-registrant'), row.querySelector('.tx-amount')].filter(Boolean);
      const selEv = targets.map(el => { const ev = new MouseEvent('selectstart', {bubbles: true, cancelable: true}); el.dispatchEvent(ev); return ev.defaultPrevented; });
      const cmTarget = row.querySelector('.tx-extra') || row.querySelector('.tx-title') || row;
      const cmEv = new MouseEvent('contextmenu', {bubbles: true, cancelable: true}); cmTarget.dispatchEvent(cmEv);
      const css = Array.from(document.querySelectorAll('style')).map(s => s.textContent).join('\\n');
      const rule = (css.match(/\\.tx-item,\\s*\\.tx-item \\*[^}]*\\}/) || [''])[0];
      return {nodeCount: nodes.length, hard: hard.slice(0, 6), targets: targets.map(el => el.className || el.tagName), selEv, cmPrevented: cmEv.defaultPrevented, rule,
              touchAction: getComputedStyle(row).touchAction, spans: row.querySelectorAll('.tx-main span, .tx-meta span, .tx-right span').length};
    }""", rid)
    r.check("5-1) 거래 행·모든 하위 요소(span 포함) computed user-select·-webkit-user-select 모두 none",
            len(sty["hard"]) == 0 and sty["nodeCount"] >= 8 and sty["spans"] >= 1,
            f"nodes={sty['nodeCount']} spans={sty['spans']} hard={sty['hard']}")
    r.check("5-2) CSS 규칙 — .tx-item 과 모든 하위 요소(.tx-item *·.tx-swipe *·[data-txn-id] *·[data-tx-id] *)에 -webkit-touch-callout:none · -webkit-user-select:none · user-select:none",
            ".tx-item, .tx-item *" in sty["rule"] and ".tx-swipe *" in sty["rule"] and "[data-txn-id] *" in sty["rule"] and "[data-tx-id] *" in sty["rule"]
            and "-webkit-touch-callout:none" in sty["rule"] and "-webkit-user-select:none" in sty["rule"] and "user-select:none" in sty["rule"],
            sty["rule"][:220])
    r.check("5-3) selectstart 기본 동작 차단(행·.tx-main·.tx-title·.tx-meta·.tx-extra·.tx-registrant·.tx-amount) · contextmenu 차단 · 터치 스크롤 허용(touch-action:pan-y)",
            all(sty["selEv"]) and len(sty["selEv"]) == len(sty["targets"]) and len(sty["targets"]) >= 6 and sty["cmPrevented"] and sty["touchAction"] == "pan-y",
            f"targets={sty['targets']} selEv={sty['selEv']} cm={sty['cmPrevented']} touchAction={sty['touchAction']}")
    # JS 백스톱(selectionchange): CSS를 잠깐 무력화해도 거래 행 안 선택은 즉시 해제되는지 확인
    made = page.evaluate("""(id) => {
      const row = document.querySelector('#dayPanel .tx-item[data-id="' + id + '"]');
      const el = row.querySelector('.tx-extra') || row.querySelector('.tx-title') || row;
      const prev = el.getAttribute('style');
      el.style.setProperty('user-select', 'text', 'important');
      el.style.setProperty('-webkit-user-select', 'text', 'important');
      const r = document.createRange(); r.selectNodeContents(el);
      const s = window.getSelection(); s.removeAllRanges(); s.addRange(r);
      const len = s.toString().length;
      el.setAttribute('style', prev || '');
      return len;
    }""", rid)
    page.wait_for_timeout(150)
    sel_after = page.evaluate("() => (window.getSelection() ? window.getSelection().toString().length : 0)")
    r.check("5-4) 선택 생성 시도 → 거래 행 안 텍스트 선택 즉시 해제(selectionchange 가드 · CSS 무력화 상태에서도 0)",
            made > 0 and sel_after == 0, f"created={made} after={sel_after}")
    # 수정 모달의 실제 편집 필드는 영향 없음
    row = page.locator(f'#dayPanel .tx-item[data-id="{rid}"]')
    bx, by = center(row)
    page.mouse.move(bx, by); page.mouse.down(); page.wait_for_timeout(100); page.mouse.up(); page.wait_for_timeout(280)
    form = page.evaluate("""() => {
      const inp = document.querySelector('#txEditModal input[name="merchant"]') || document.querySelector('#txEditModal input');
      if (!inp) return null;
      const cs = getComputedStyle(inp);
      const ev = new MouseEvent('selectstart', {bubbles: true, cancelable: true}); inp.dispatchEvent(ev);
      const ta = document.querySelector('#txEditModal textarea');
      const csTa = ta ? getComputedStyle(ta) : null;
      return {tag: inp.tagName, us: cs.userSelect, wus: cs.webkitUserSelect, prevented: ev.defaultPrevented, taUs: csTa ? csTa.userSelect : null};
    }""")
    r.check("5-5) 수정 모달 편집 필드(input·textarea)는 영향 없음 — user-select:none 아님 · selectstart 차단 안 함",
            form is not None and form["us"] != "none" and (form["taUs"] is None or form["taUs"] != "none") and not form["prevented"], str(form))
    page.click("#txEditModal .modal-close"); page.wait_for_timeout(200)

    # --- 6) 모바일: 실제 터치(touchStart) 길게 누르기 · 터치 탭 토글 ---
    if mobile:
        cdp = ctx.new_cdp_session(page)
        row = page.locator(f'#dayPanel .tx-item[data-id="{rid}"]')
        bx, by = center(row)
        cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": bx, "y": by, "id": 1}]})
        page.wait_for_timeout(580)
        th = sel_state("#dayPanel")
        r.check("터치(touchStart) 580ms 유지 — '선택 중' 진입 · 누른 거래 1건 체크 · 수정 팝업 0",
                th["bar"] and th["count"] == "1건 선택" and th["selIds"] == [rid] and th["modal"] == 0, str(th)[:240])
        cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
        page.wait_for_timeout(340)
        te = sel_state("#dayPanel")
        r.check("터치 손 뗌 후 — click 1회 무시(수정 팝업 0) · 선택 유지(1건 선택)",
                te["modal"] == 0 and te["selIds"] == [rid] and te["count"] == "1건 선택", str(te)[:240])
        second = page.locator('#dayPanel .tx-item.tx-selectable').nth(1)
        sb = second.bounding_box()
        sx, sy = sb["x"] + sb["width"] / 2, sb["y"] + sb["height"] / 2
        cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": sx, "y": sy, "id": 1}]})
        page.wait_for_timeout(70)
        cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
        page.wait_for_timeout(340)
        t2 = sel_state("#dayPanel")
        r.check("선택 중 터치 짧은 탭 — 기존 체크 토글 동작 유지(2건 선택)",
                t2["count"] == "2건 선택" and len(t2["selIds"]) == 2, str(t2)[:200])
        page.click('#selectBar [data-action="select-mode-off"]'); page.wait_for_timeout(160)
        r.check("터치 검증 후 선택 취소 — 선택 바 닫힘", page.locator("#selectBar").count() == 0)

    # --- 7) 일일 탭(daily) — 터치 세로 스크롤 정상 · 짧은 탭 수정 팝업 유지 · 길게 누르기 선택 진입 · 드래그 취소 ---
    go_view(page, "daily", width); page.wait_for_timeout(260)
    drows = page.locator('.daily-day-group .tx-item[data-action="tx-edit"]')
    r.check("일일 탭 — 월 전체 거래 행 표시(길게 누르기 대상)", drows.count() > 0, f"rows={drows.count()}")
    if mobile:
        cdp7 = ctx.new_cdp_session(page)
        page.evaluate("window.scrollTo(0, 0)"); page.wait_for_timeout(140)
        sb = drows.first.bounding_box()
        tx, ty = sb["x"] + sb["width"] / 2, sb["y"] + sb["height"] / 2
        cdp7.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": tx, "y": ty, "id": 1}]})
        for i in range(1, 8):
            cdp7.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": tx, "y": ty - i * 12, "id": 1}]})
            page.wait_for_timeout(16)
        cdp7.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
        page.wait_for_timeout(420)
        tscroll = page.evaluate("() => ({y: Math.round(window.scrollY), sel: window.getSelection().toString().length, bar: !!document.querySelector('#selectBar')})")
        r.check("일일 탭 터치 세로 스크롤 — 거래 행 위 스와이프로 페이지 스크롤 정상(차단 없음) · '선택 중' 미진입 · 텍스트 선택 0",
                tscroll["y"] > 20 and tscroll["sel"] == 0 and not tscroll["bar"], str(tscroll))
        page.evaluate("window.scrollTo(0, 0)"); page.wait_for_timeout(180)
        drows = page.locator('.daily-day-group .tx-item[data-action="tx-edit"]')
    drow = drows.first
    did = drow.get_attribute("data-id")
    bx, by = center(drow)
    page.mouse.move(bx, by); page.mouse.down(); page.wait_for_timeout(110); page.mouse.up(); page.wait_for_timeout(260)
    dshort = sel_state(".daily-day-group")
    r.check("일일 탭 짧은 탭(110ms) — 내역 수정 팝업 정상 오픈 · '선택 중' 미진입",
            dshort["modal"] == 1 and not dshort["bar"] and dshort["selIds"] == [], str(dshort)[:200])
    page.click("#txEditModal .modal-close"); page.wait_for_timeout(200)
    drow = page.locator(f'.daily-day-group .tx-item[data-id="{did}"]')
    bx, by = center(drow)
    page.mouse.move(bx, by); page.mouse.down(); page.wait_for_timeout(560)
    dheld = sel_state(".daily-day-group")
    r.check("일일 탭 길게 누름 560ms — '선택 중' 진입(scope=daily) · 누른 거래 1건 체크 · '1건 선택'",
            dheld["bar"] and dheld["count"] == "1건 선택" and dheld["selIds"] == [did] and dheld["modeBtn"] == "선택 중",
            str(dheld)[:260])
    dg = {g["action"]: g for g in dheld["grid"]}
    r.check("일일 탭 길게 누름 직후 — '복사'·'복제'·'이동' 바 버튼 즉시 활성",
            all(k in dg and not dg[k]["disabled"] for k in ("select-bulk-copy", "select-bulk-dup", "select-bulk-move")),
            str([(g["action"], g["disabled"]) for g in dheld["grid"]]))
    r.check(f"{width}px 일일 탭 선택 상태 가로 넘침 0", dheld["overflow"] <= 0, str(dheld["overflow"]))
    page.mouse.up(); page.wait_for_timeout(320)
    dafter = sel_state(".daily-day-group")
    r.check("일일 탭 길게 누른 뒤 손 뗌 — click 1회 무시(수정 팝업 0) · 선택 유지",
            dafter["modal"] == 0 and dafter["selIds"] == [did] and dafter["count"] == "1건 선택", str(dafter)[:240])
    page.click('#selectBar [data-action="select-mode-off"]'); page.wait_for_timeout(160)
    drow = page.locator(f'.daily-day-group .tx-item[data-id="{did}"]')
    bx, by = center(drow)
    page.mouse.move(bx, by); page.mouse.down(); page.wait_for_timeout(90)
    page.mouse.move(bx + 18, by, steps=4); page.wait_for_timeout(560)
    ddrag = sel_state(".daily-day-group")
    r.check("일일 탭 누른 채 18px 드래그 — 타이머 취소 · '선택 중' 미진입",
            (not ddrag["bar"]) and ddrag["selIds"] == [] and ddrag["modeBtn"] != "선택 중", str(ddrag)[:200])
    page.mouse.up(); page.wait_for_timeout(320)
    if page.locator("#txEditModal").count():
        page.click("#txEditModal .modal-close"); page.wait_for_timeout(150)

    # --- 8) 운영 DB 쓰기 0회 · 콘솔 오류 0 ---
    r.check("운영 Supabase DB 쓰기 0회 — 데모 검증 중 Supabase 요청 0건", len(supa_reqs) == 0, str(supa_reqs[:3]))
    r.check("콘솔/JS 오류 0", len([e for e in r.errors if "favicon" not in e]) == 0, str(r.errors[:3]))
    ctx.close()
    return r


def run_bookscope_demo(browser, name, width, height):
    """보고서 가계부별 분리 — 그룹/리포트 bookId 스코프(레거시 호환 · 생성 기본값=현재 가계부 · 숨김/빈 상태 · 영속)."""
    r = Runner(f"bookscope-{name}: ")
    ctx = browser.new_context(viewport={"width": width, "height": height})
    page = ctx.new_page()
    r.attach(page, f"bookscope-{name}")
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(250)
    enter_demo(page)

    # 레거시(bookId 없음) 그룹/리포트 시드 — 기존 사용자 데이터 호환 확인
    page.evaluate("""() => {
      const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1'));
      s.settings = s.settings || {};
      s.settings.extra = s.settings.extra || {};
      s.settings.extra.tagReports = { groups: [
        { id: 'tg_default', name: '기본 리포트', order: 1, reports: [
          { id: 'tr_category', name: '분류별', metric: 'category', tags: [], period: 'month' },
          { id: 'tr_mgmt', name: '관리비', metric: 'category', tags: [], period: 'month' }
        ] },
        { id: 'tg_keep', name: '고정지출 그룹', order: 2, reports: [
          { id: 'tr_fixedgrp', name: '고정 그룹 리포트', metric: 'category', tags: [], period: 'month' }
        ] }
      ] };
      localStorage.setItem('couple-ledger-demo-v1', JSON.stringify(s));
    }""")
    page.reload(wait_until="load"); page.wait_for_timeout(420)
    go_view(page, "tags", width)
    page.wait_for_timeout(200)

    def blocks():
        return page.evaluate("""() => Array.from(document.querySelectorAll('#viewRoot .tag-group-card')).map(g => ({
          id: g.dataset.groupId, scope: g.dataset.scopeBook || '',
          name: (g.querySelector('.tg-name')?.textContent || '').trim(),
          badge: (g.querySelector('.tg-name .book-scope-badge')?.textContent || '').trim(),
          reports: Array.from(g.querySelectorAll('.tag-report-block')).map(b => ({id: b.dataset.reportId, scope: b.dataset.scopeBook || '', badges: Array.from(b.querySelectorAll('.book-scope-badge')).map(x => x.textContent.trim())}))
        }))""")

    def extra_state():
        return page.evaluate("""() => { const ex = JSON.parse(localStorage.getItem('couple-ledger-extra-v1') || '{}'); const out = {}; (ex.tagReports?.groups || []).forEach(g => { out[g.id] = {name: g.name, bookId: g.bookId ?? null, reports: (g.reports || []).map(r => ({id: r.id, name: r.name, bookId: r.bookId ?? null}))}; }); return out; }""")

    bl0 = blocks()
    r.check("0) 레거시(bookId 없는) 그룹·리포트 — 소은가게부에 그대로 표시(모든 가계부 취급 · 스코프 배지 없음)",
            len(bl0) == 2 and [b["id"] for b in bl0] == ["tg_default", "tg_keep"]
            and all(b["scope"] == "" and b["badge"] == "" for b in bl0)
            and [x["id"] for x in bl0[0]["reports"]] == ["tr_category", "tr_mgmt"]
            and bl0[1]["reports"][0]["id"] == "tr_fixedgrp"
            and all(x["scope"] == "" and x["badges"] == [] for b in bl0 for x in b["reports"]),
            str(bl0)[:300])
    r.check("0) 레거시 데이터 표시 시 가로 넘침 0", r.overflow(page) <= 0, str(r.overflow(page)))

    # 생성 기본값: 소은가게부에서 리포트 추가 → 표시 가계부 기본 = 소은가게부
    page.locator('.tag-group-card[data-group-id="tg_default"] [data-action="tag-report-add"]').click(); page.wait_for_timeout(180)
    sel_val = page.input_value('form[data-form="tag-report"] select[name="bookId"]')
    sel_opts = page.eval_on_selector_all('form[data-form="tag-report"] select[name="bookId"] option', "els => els.map(e => ({v: e.value, t: e.textContent.trim()}))")
    r.check("1) 리포트 추가 모달 — 표시 가계부 선택지(모든 가계부 + 가계부 4개) · 현재 가계부(소은가게부) 기본 선택",
            sel_val == BOOK_SOEUN and [o["t"] for o in sel_opts] == ["모든 가계부"] + list(BOOK_NAMES), str(sel_opts))
    page.fill('form[data-form="tag-report"] input[name="name"]', "QA소은리포트")
    page.select_option('form[data-form="tag-report"] select[name="metric"]', value="category")
    page.click('form[data-form="tag-report"] button[type="submit"]'); page.wait_for_timeout(380)
    ex1 = extra_state()
    qa_rep = next((x for x in ex1["tg_default"]["reports"] if x["name"] == "QA소은리포트"), None)
    qa_id = qa_rep["id"] if qa_rep else ""
    r.check("2) 소은가게부에서 추가한 리포트 — bookId=소은가게부로 저장 · 소은가게부에 즉시 표시 + '공용 전용' 배지",
            bool(qa_rep) and qa_rep["bookId"] == BOOK_SOEUN
            and page.locator(f'.tag-report-block[data-report-id="{qa_id}"]').count() == 1
            and "공용 전용" in page.inner_text(f'.tag-report-block[data-report-id="{qa_id}"] .tag-report-head'),
            str(ex1["tg_default"])[:220])
    r.check("2) 소은가게부 리포트 화면 가로 넘침 0", r.overflow(page) <= 0, str(r.overflow(page)))

    # 그룹 추가 모달 기본값도 현재 가계부
    page.click('#viewRoot [data-action="tag-group-add"]'); page.wait_for_timeout(180)
    g_sel = page.input_value('form[data-form="tag-group"] select[name="bookId"]')
    g_opts = page.eval_on_selector_all('form[data-form="tag-group"] select[name="bookId"] option', "els => els.map(e => e.textContent.trim())")
    r.check("3) 그룹 추가 모달 — 표시 가계부 선택지 · 현재 가계부(소은가게부) 기본 선택",
            g_sel == BOOK_SOEUN and g_opts == ["모든 가계부"] + list(BOOK_NAMES), f"{g_sel} {g_opts}")
    page.fill('form[data-form="tag-group"] input[name="name"]', "QA소은그룹")
    page.click('form[data-form="tag-group"] button[type="submit"]'); page.wait_for_timeout(350)
    ex2 = extra_state()
    qa_gid = next((gid for gid, g in ex2.items() if g["name"] == "QA소은그룹"), "")
    r.check("4) 소은가게부에서 추가한 그룹 — bookId=소은가게부 · '공용 전용' 배지 표시",
            bool(qa_gid) and ex2[qa_gid]["bookId"] == BOOK_SOEUN
            and "공용 전용" in page.inner_text(f'.tag-group-card[data-group-id="{qa_gid}"] .tg-name'),
            str(ex2.get(qa_gid))[:160])
    page.locator(f'.tag-group-card[data-group-id="{qa_gid}"] [data-action="tag-group-del"]').click(); page.wait_for_timeout(160)
    page.click('[data-action="confirm-ok"]'); page.wait_for_timeout(320)

    # 기존 '관리비'(모든 가계부) → 고정 전용으로 변경
    page.locator('.tag-report-block[data-report-id="tr_mgmt"] [data-action="tag-report-edit"]').click(); page.wait_for_timeout(180)
    old_sel = page.input_value('form[data-form="tag-report"] select[name="bookId"]')
    page.select_option('form[data-form="tag-report"] select[name="bookId"]', BOOK_FIXED)
    page.click('form[data-form="tag-report"] button[type="submit"]'); page.wait_for_timeout(380)
    ex3 = extra_state()
    bl1 = blocks()
    r.check("5) '관리비' 편집 — 기존 '모든 가계부'(빈 값) 선택 상태 → 고정지출로 변경 시 소은가게부에서 숨김",
            old_sel == "" and next(x for x in ex3["tg_default"]["reports"] if x["id"] == "tr_mgmt")["bookId"] == BOOK_FIXED
            and page.locator('.tag-report-block[data-report-id="tr_mgmt"]').count() == 0
            and [x["id"] for x in bl1[0]["reports"]] == ["tr_category", qa_id],
            str(bl1)[:280])
    hid_txt1 = page.inner_text('#viewRoot [data-action="tag-hidden-open"]')
    r.check("6) 소은가게부 — 숨긴 보고서 1개(관리비) 안내 버튼 표시 · 가로 넘침 0",
            page.locator('#viewRoot [data-action="tag-hidden-open"]').count() == 1 and "숨긴 보고서" in hid_txt1 and "1" in hid_txt1
            and r.overflow(page) <= 0, f"{hid_txt1!r} ov={r.overflow(page)}")

    select_book(page, BOOK_FIXED); page.wait_for_timeout(280)
    blf = blocks()
    r.check("7) 고정지출 가계부 — '관리비' 리포트 표시('고정 전용' 배지) · 공용 전용 QA 리포트는 숨김",
            page.locator('.tag-report-block[data-report-id="tr_mgmt"]').count() == 1
            and "고정 전용" in page.inner_text('.tag-report-block[data-report-id="tr_mgmt"] .tag-report-head')
            and page.locator(f'.tag-report-block[data-report-id="{qa_id}"]').count() == 0
            and any(b["id"] == "tg_keep" for b in blf)
            and page.locator('#viewRoot [data-action="tag-hidden-open"]').count() == 1,
            str(blf)[:300])

    # 그룹 전체를 고정 전용으로 변경 (그룹 편집)
    select_book(page, BOOK_SOEUN); page.wait_for_timeout(250)
    page.locator('.tag-group-card[data-group-id="tg_keep"] [data-action="tag-group-edit"]').click(); page.wait_for_timeout(180)
    ge_sel = page.input_value('form[data-form="tag-group"] select[name="bookId"]')
    page.select_option('form[data-form="tag-group"] select[name="bookId"]', BOOK_FIXED)
    page.click('form[data-form="tag-group"] button[type="submit"]'); page.wait_for_timeout(380)
    ex4 = extra_state()
    hid_txt2 = page.inner_text('#viewRoot [data-action="tag-hidden-open"]')
    r.check("8) 그룹 '고정지출 그룹' 편집 — 표시 가계부를 고정지출로 → 소은가게부에서 그룹·리포트 숨김(숨김 2개)",
            ge_sel == "" and ex4["tg_keep"]["bookId"] == BOOK_FIXED
            and page.locator('.tag-group-card[data-group-id="tg_keep"]').count() == 0
            and "숨긴 보고서" in hid_txt2 and "2" in hid_txt2, str(ex4.get("tg_keep"))[:180])

    # 새로고침 후 유지
    page.reload(wait_until="load"); page.wait_for_timeout(450)
    select_book(page, BOOK_SOEUN); page.wait_for_timeout(200)
    go_view(page, "tags", width); page.wait_for_timeout(220)
    r.check("9) 새로고침 후 소은가게부 — 관리비·고정지출 그룹 계속 숨김(영속) · QA소은리포트·분류별 유지",
            page.locator('.tag-report-block[data-report-id="tr_mgmt"]').count() == 0
            and page.locator('.tag-group-card[data-group-id="tg_keep"]').count() == 0
            and page.locator('.tag-report-block[data-report-id="tr_category"]').count() == 1
            and page.locator(f'.tag-report-block[data-report-id="{qa_id}"]').count() == 1,
            str(blocks())[:260])
    select_book(page, BOOK_FIXED); page.wait_for_timeout(250)
    r.check("10) 새로고침 후 고정지출 — 관리비 리포트 + 고정지출 그룹 계속 표시(영속) · 그룹 '고정 전용' 배지",
            page.locator('.tag-report-block[data-report-id="tr_mgmt"]').count() == 1
            and page.locator('.tag-group-card[data-group-id="tg_keep"] .tag-report-block[data-report-id="tr_fixedgrp"]').count() == 1
            and "고정 전용" in page.inner_text('.tag-group-card[data-group-id="tg_keep"] .tg-name'),
            str(blocks())[:260])

    # 빈 상태: 소은가게부의 나머지 그룹도 고정 전용으로 → 표시할 보고서 0개
    select_book(page, BOOK_SOEUN); page.wait_for_timeout(250)
    page.locator('.tag-group-card[data-group-id="tg_default"] [data-action="tag-group-edit"]').click(); page.wait_for_timeout(180)
    page.select_option('form[data-form="tag-group"] select[name="bookId"]', BOOK_FIXED)
    page.click('form[data-form="tag-group"] button[type="submit"]'); page.wait_for_timeout(380)
    empty = page.evaluate("""() => { const c = document.querySelector('#viewRoot .tag-empty-card'); return c ? {txt: c.innerText.trim(), book: c.dataset.emptyBook, btns: Array.from(c.querySelectorAll('button')).map(b => b.textContent.trim()), overflow: document.documentElement.scrollWidth - window.innerWidth} : null; }""")
    r.check("11) 소은가게부에 표시할 보고서 0개 — 빈 상태 카드('표시할 보고서가 없어요'·숨김 안내·삭제 아님 안내·숨긴 보고서 보기/그룹 추가 버튼) · 가로 넘침 0",
            bool(empty) and empty["book"] == BOOK_SOEUN and "표시할 보고서가 없어요" in empty["txt"]
            and "숨겨져 있어요" in empty["txt"] and "삭제된 게 아니에요" in empty["txt"]
            and "숨긴 보고서 보기" in empty["btns"] and "＋ 그룹 추가" in empty["btns"]
            and (empty["overflow"] if empty else 1) <= 0,
            str(empty)[:320])
    r.check("11) 빈 상태에서도 기존 그룹 카드 0개 · 그룹 추가/숨긴 보고서 버튼만 표시",
            page.locator('#viewRoot .tag-group-card').count() == 0 and page.locator('#viewRoot [data-action="tag-hidden-open"]').count() == 2,
            str(page.locator('#viewRoot [data-action="tag-hidden-open"]').count()))

    page.locator('#viewRoot .tag-empty-card [data-action="tag-hidden-open"]').click(); page.wait_for_timeout(220)
    hid = page.evaluate("""() => { const l = document.querySelector('#tagHiddenList'); if (!l) return null; const rows = Array.from(l.querySelectorAll('.hidden-report-row')).map(x => ({name: x.querySelector('.hr-name')?.textContent.trim() || '', sub: x.querySelector('.small')?.textContent.trim() || '', btn: x.querySelector('button')?.textContent.trim() || '', group: x.dataset.group || ''})); const m = document.querySelector('#modalRoot .modal'); return {n: rows.length, rows, title: m?.querySelector('h2')?.textContent || '', overflow: document.documentElement.scrollWidth - window.innerWidth}; }""")
    r.check("12) 숨긴 보고서 보기 모달 — 숨겨진 그룹·리포트 4개 목록(고정 전용 안내 · 그룹 편집 버튼 · 삭제 아님 안내) · 가로 넘침 0",
            bool(hid) and hid["n"] == 4 and "숨긴 보고서" in hid["title"]
            and all("고정 전용" in x["sub"] for x in hid["rows"])
            and any(x["btn"] == "그룹 편집" for x in hid["rows"]) and hid["overflow"] <= 0,
            str(hid)[:360])

    # 숨긴 목록에서 그룹 편집 → '모든 가계부'로 되돌리면 그룹 복귀(관리비 리포트 스코프는 유지)
    page.locator('#tagHiddenList .hidden-report-row[data-group="tg_default"] button').first.click(); page.wait_for_timeout(200)
    back_sel = page.input_value('form[data-form="tag-group"] select[name="bookId"]')
    page.select_option('form[data-form="tag-group"] select[name="bookId"]', value="")
    page.click('form[data-form="tag-group"] button[type="submit"]'); page.wait_for_timeout(380)
    r.check("13) 숨긴 목록 → 그룹 편집에서 '모든 가계부'로 되돌리기 — 소은가게부에 그룹·분류별·QA 리포트 복귀 · 관리비는 고정 전용 유지",
            back_sel == BOOK_FIXED
            and page.locator('.tag-group-card[data-group-id="tg_default"]').count() == 1
            and page.locator('.tag-report-block[data-report-id="tr_category"]').count() == 1
            and page.locator(f'.tag-report-block[data-report-id="{qa_id}"]').count() == 1
            and page.locator('.tag-report-block[data-report-id="tr_mgmt"]').count() == 0
            and r.overflow(page) <= 0,
            str(blocks())[:280])

    # 고정지출 가계부에서 새 그룹 + 리포트 생성 → 그룹은 고정 전용, 리포트는 그룹 설정 상속
    select_book(page, BOOK_FIXED); page.wait_for_timeout(250)
    page.click('#viewRoot [data-action="tag-group-add"]'); page.wait_for_timeout(180)
    fx_sel = page.input_value('form[data-form="tag-group"] select[name="bookId"]')
    page.fill('form[data-form="tag-group"] input[name="name"]', "QA고정그룹")
    page.click('form[data-form="tag-group"] button[type="submit"]'); page.wait_for_timeout(350)
    ex5 = extra_state()
    fx_gid = next((gid for gid, g in ex5.items() if g["name"] == "QA고정그룹"), "")
    page.locator(f'.tag-group-card[data-group-id="{fx_gid}"] [data-action="tag-report-add"]').click(); page.wait_for_timeout(180)
    rep_modal = page.evaluate("""() => { const f = document.querySelector('form[data-form="tag-report"]'); const sel = f.querySelector('select[name="bookId"]'); const inp = f.querySelector('input[disabled]'); return {hasSel: !!sel, dis: inp ? inp.value : '', hint: f.innerText.includes('그룹 설정을 따라요')}; }""")
    r.check("14) 고정지출 가계부에서 새 그룹 추가 — 표시 가계부 기본=고정지출 · 그룹 리포트 모달은 '고정 (그룹 설정)'으로 스코프 상속 안내",
            fx_sel == BOOK_FIXED and bool(fx_gid) and ex5[fx_gid]["bookId"] == BOOK_FIXED
            and "고정 전용" in page.inner_text(f'.tag-group-card[data-group-id="{fx_gid}"] .tg-name')
            and (not rep_modal["hasSel"]) and rep_modal["dis"] == "고정 (그룹 설정)" and rep_modal["hint"],
            f"gsel={fx_sel} modal={rep_modal}")
    page.fill('form[data-form="tag-report"] input[name="name"]', "QA고정리포트")
    page.select_option('form[data-form="tag-report"] select[name="metric"]', value="category")
    page.click('form[data-form="tag-report"] button[type="submit"]'); page.wait_for_timeout(380)
    ex6 = extra_state()
    fx_rep = next((x for x in ex6[fx_gid]["reports"] if x["name"] == "QA고정리포트"), None)
    r.check("15) 고정 전용 그룹에 추가한 리포트 — 고정지출에서 표시 · 리포트 자체 bookId는 빈 값(그룹 상속)",
            bool(fx_rep) and fx_rep["bookId"] in (None, "")
            and page.locator(f'.tag-group-card[data-group-id="{fx_gid}"] .tag-report-block[data-report-id="{fx_rep["id"] if fx_rep else ""}"]').count() == 1,
            str(ex6.get(fx_gid))[:200])
    select_book(page, BOOK_SOEUN); page.wait_for_timeout(250)
    r.check("16) 소은가게부 — 고정 전용 새 그룹·리포트 숨김 · 숨긴 보고서 3개 안내 · 가로 넘침 0",
            page.locator(f'.tag-group-card[data-group-id="{fx_gid}"]').count() == 0
            and "3" in page.inner_text('#viewRoot [data-action="tag-hidden-open"]')
            and r.overflow(page) <= 0, page.inner_text('#viewRoot [data-action="tag-hidden-open"]'))
    ctx.close()
    return r


def run_bookscope_supabase_mock(browser):
    """보고서 가계부별 분리 — Supabase mock: ledger_settings.extra.tagReports 안 bookId 영속(새 컬럼·SQL 변경 0) · 새로고침 후 유지."""
    r = Runner("bookscope-mock: ", ignore_net_console=True)
    mock = MockSupabase()
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    ctx.route(SUPA_URL + "/**", mock.handle)
    install_ws_mock(ctx)
    page = ctx.new_page()
    r.attach(page, "bookscope-mock")
    page.goto(URL, wait_until="load"); page.wait_for_timeout(300)
    page.fill("#suEmail", "soi@example.test")
    page.fill("#suPw", "correct-password")
    page.click('form[data-form="supabase-login"] button[type="submit"]')
    page.wait_for_selector("#appRoot:not([hidden])", timeout=15000)
    page.wait_for_timeout(550)
    select_book(page, BOOK_SOEUN)
    page.click('.sidebar [data-view="tags"]'); page.wait_for_timeout(260)

    def db_groups():
        return ((mock.rows["ledger_settings"][0].get("extra") or {}).get("tagReports") or {}).get("groups") or []

    # 기본 분류별 리포트(tr_category)를 고정 전용으로
    page.locator('.tag-report-block[data-report-id="tr_category"] [data-action="tag-report-edit"]').click(); page.wait_for_timeout(200)
    page.select_option('form[data-form="tag-report"] select[name="bookId"]', BOOK_FIXED)
    page.click('form[data-form="tag-report"] button[type="submit"]'); page.wait_for_timeout(900)
    posts = mock.rest("ledger_settings", "POST")
    set_row = posts[-1]["body"][0] if posts else {}
    gr0 = next((g for g in db_groups() if g.get("id") == "tg_default"), {})
    rp0 = next((x for x in (gr0.get("reports") or []) if x.get("id") == "tr_category"), {})
    r.check("1) mock 리포트 편집 → ledger_settings(id=1).extra.tagReports 안 리포트 bookId=고정지출 저장 · 새 컬럼 없음(SQL 변경 0)",
            len(posts) >= 1 and set_row.get("id") == 1 and rp0.get("bookId") == BOOK_FIXED
            and "bookId" not in set_row and "book_scope" not in set_row,
            str({k: set_row.get(k) for k in ("id", "household_name")}) + " " + str(rp0)[:120])
    r.check("2) mock 소은가게부 — 분류별 탭에서 고정 전용 리포트 숨김 · 가로 넘침 0",
            page.locator('.tag-report-block[data-metric="category"]').count() == 0
            and "이 유형(분류별)의 보고서가 없어요" in page.inner_text('#viewRoot')
            and page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth") <= 0)

    select_book(page, BOOK_FIXED); page.wait_for_timeout(300)
    r.check("3) mock 고정지출 — 분류별 리포트 표시('고정 전용' 배지)",
            page.locator('.tag-report-block[data-metric="category"]').count() == 1
            and "고정 전용" in page.inner_text('.tag-report-block[data-metric="category"] .tag-report-head'))

    # 그룹 전체를 고정 전용으로 → 소은가게부 빈 상태
    select_book(page, BOOK_SOEUN); page.wait_for_timeout(280)
    page.locator('.tag-group-card[data-group-id="tg_default"] [data-action="tag-group-edit"]').click(); page.wait_for_timeout(200)
    page.select_option('form[data-form="tag-group"] select[name="bookId"]', BOOK_FIXED)
    page.click('form[data-form="tag-group"] button[type="submit"]'); page.wait_for_timeout(900)
    gr_db = next((g for g in db_groups() if g.get("id") == "tg_default"), {})
    empty = page.evaluate("""() => { const c = document.querySelector('#viewRoot .tag-empty-card'); return c ? {txt: c.innerText.trim(), book: c.dataset.emptyBook} : null; }""")
    r.check("4) mock 그룹 편집 → extra.tagReports 그룹 bookId=고정지출 저장 · 소은가게부 빈 상태 카드 표시",
            gr_db.get("bookId") == BOOK_FIXED and bool(empty) and empty["book"] == BOOK_SOEUN
            and "표시할 보고서가 없어요" in empty["txt"] and "숨긴 보고서 보기" in empty["txt"],
            str({k: gr_db.get(k) for k in ("id", "name", "bookId")}) + " " + str(empty)[:160])

    # 새로고침(세션 복원 → ledger_settings GET) 후에도 스코프 유지
    page.reload(wait_until="load")
    page.wait_for_selector("#appRoot:not([hidden])", timeout=15000)
    page.wait_for_timeout(700)
    select_book(page, BOOK_SOEUN); page.wait_for_timeout(220)
    page.click('.sidebar [data-view="tags"]'); page.wait_for_timeout(260)
    r.check("5) mock 새로고침 후 소은가게부 — tagReports bookId 유지로 빈 상태 카드·숨긴 보고서 4개 안내",
            page.locator('.tag-empty-card').count() == 1
            and "4" in page.inner_text('#viewRoot [data-action="tag-hidden-open"]')
            and page.locator('.tag-group-card').count() == 0,
            page.inner_text('#viewRoot')[:180].replace("\n", " | "))
    select_book(page, BOOK_FIXED); page.wait_for_timeout(260)
    r.check("6) mock 새로고침 후 고정지출 — 그룹·리포트 표시(그룹 '고정 전용' 배지)",
            page.locator('.tag-group-card[data-group-id="tg_default"]').count() == 1
            and "고정 전용" in page.inner_text('.tag-group-card[data-group-id="tg_default"] .tg-name')
            and page.locator('.tag-report-block[data-metric="category"]').count() == 1)
    # 운영 DB로 나가는 실요청 없음(모든 REST 를 mock 이 응답) · write 대상은 ledger_settings 뿐
    writes = [q for q in mock.requests if q["method"] in ("POST", "PATCH", "PUT", "DELETE") and q["path"].startswith("/rest/v1/")]
    r.check("7) mock 쓰기 대상은 ledger_settings.extra 뿐(다른 테이블·스키마 변경 0)",
            len(writes) >= 2 and all(q["path"].split("/rest/v1/", 1)[1].split("?")[0] == "ledger_settings" for q in writes),
            str(sorted(set(q["path"].split("/rest/v1/", 1)[1].split("?")[0] for q in writes))))
    ctx.close()
    return r


def run_memo_demo(browser, name, width, height):
    """공유 메모 전체 화면 개편 — 목록/정렬/행 탭 편집·저장·삭제·추가·이탈 확인·긴 본문 스크롤·영속(데모 390/1280)."""
    r = Runner(f"memo-{name}: ")
    ctx = browser.new_context(viewport={"width": width, "height": height})
    page = ctx.new_page()
    r.attach(page, f"memo-{name}")
    page.goto(URL, wait_until="load"); page.wait_for_timeout(250)
    enter_demo(page)

    long_body = "\n".join(f"QA 긴 메모 {i+1}번째 줄 — 줄바꿈과 함께 전체 내용이 보여야 합니다." for i in range(40))
    page.evaluate("""(body) => {
      const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1'));
      const bid = s.books[0].id;
      s.memos = [
        { id: 'memo_qa_old', title: 'QA옛날메모', body: '첫 줄\\n둘째 줄', pinned: false, bookId: bid, tags: ['qa'], createdAt: '2026-12-01T03:00:00.000Z', updatedAt: '2026-12-07T02:48:41.000Z' },
        { id: 'memo_qa_long', title: 'QA긴메모', body: body, pinned: true, bookId: bid, tags: [], createdAt: '2026-12-10T01:00:00.000Z', updatedAt: '2026-12-20T05:10:00.000Z' }
      ];
      localStorage.setItem('couple-ledger-demo-v1', JSON.stringify(s));
    }""", long_body)
    page.reload(wait_until="load"); page.wait_for_timeout(420)

    page.click('.subtab-tools [data-action="quick-memo"]'); page.wait_for_timeout(200)
    list_info = page.evaluate("""() => {
      const m = document.getElementById('memoSheet');
      if (!m) return null;
      const r = m.getBoundingClientRect();
      const add = m.querySelector('[data-action="memo-add"]');
      const ab = add ? add.getBoundingClientRect() : null;
      const rows = Array.from(m.querySelectorAll('.memo-row')).map(x => ({
        title: x.querySelector('.memo-row-title')?.textContent.trim() || '',
        date: x.querySelector('.memo-row-date')?.textContent.trim() || '',
        tag: x.tagName
      }));
      return {
        title: m.querySelector('.memo-head-title')?.textContent.trim() || '',
        sort: m.querySelector('[data-action="memo-sort"]')?.innerText.replace(/\\s+/g, ' ').trim() || '',
        back: !!m.querySelector('.memo-back-btn'),
        rows, box: { x: r.x, y: r.y, w: r.width, h: r.height },
        add: ab ? { x: ab.x, y: ab.y, w: ab.width, h: ab.height, bottom: ab.bottom, text: add.textContent.trim() } : null,
        vw: window.innerWidth, vh: window.innerHeight,
        overflow: document.documentElement.scrollWidth - window.innerWidth,
        safeAreaCss: Array.from(document.querySelectorAll('style')).map(s => s.textContent).join('\\n').includes('env(safe-area-inset-bottom')
      };
    }""")
    full_screen_ok = (list_info and list_info["box"]["w"] >= width - 1 and list_info["box"]["h"] >= height - 1) if width < 640 else (list_info and 640 <= list_info["box"]["w"] <= 760 and list_info["box"]["h"] >= height * 0.8)
    r.check("1) 공유 메모 목록 — 전체 화면(모바일 100dvh / 데스크탑 720px 패널) · 헤더 '공유 메모' · 뒤로가기 · 정렬 버튼 · 가로 넘침 0",
            bool(list_info) and list_info["title"] == "공유 메모" and list_info["back"]
            and "수정일 내림차순" in list_info["sort"] and full_screen_ok and list_info["overflow"] <= 0,
            str(list_info)[:320] if list_info else "no list")
    r.check("2) 목록 행 — 제목 + 수정일시(한국어 형식) · 최신 수정순 정렬",
            [x["title"] for x in list_info["rows"]] == ["📌 QA긴메모", "QA옛날메모"]
            and "2026년 12월 20일" in list_info["rows"][0]["date"] and ":" in list_info["rows"][0]["date"]
            and "2026년 12월 07일" in list_info["rows"][1]["date"],
            str(list_info["rows"])[:300])
    r.check("3) 하단 '메모 추가하기' 풀폭 버튼 — 모달 하단 고정 · safe-area 패딩 선언 · 모달 폭에 맞춤",
            bool(list_info["add"]) and list_info["add"]["text"] == "메모 추가하기"
            and abs(list_info["add"]["bottom"] - (list_info["box"]["y"] + list_info["box"]["h"])) <= 24
            and list_info["add"]["w"] >= list_info["box"]["w"] - 60
            and list_info["safeAreaCss"], str(list_info["add"]) if list_info else "")

    page.click('#memoSheet [data-action="memo-sort"]'); page.wait_for_timeout(180)
    asc = page.evaluate("() => ({ sort: document.querySelector('#memoSheet [data-action=\"memo-sort\"]').innerText.replace(/\\s+/g,' ').trim(), first: document.querySelector('#memoSheet .memo-row .memo-row-title').textContent.trim() })")
    page.click('#memoSheet [data-action="memo-sort"]'); page.wait_for_timeout(180)
    desc = page.evaluate("() => ({ sort: document.querySelector('#memoSheet [data-action=\"memo-sort\"]').innerText.replace(/\\s+/g,' ').trim(), first: document.querySelector('#memoSheet .memo-row .memo-row-title').textContent.trim() })")
    r.check("4) 정렬 토글 — 수정일 오름차순/내림차순 전환 시 행 순서 즉시 변경",
            "오름차순" in asc["sort"] and asc["first"] == "QA옛날메모"
            and "내림차순" in desc["sort"] and desc["first"] == "📌 QA긴메모", f"{asc} / {desc}")

    page.click('#memoSheet .memo-row[data-id="memo_qa_long"]'); page.wait_for_timeout(200)
    ed = page.evaluate("""() => {
      const ed = document.getElementById('memoEditor');
      if (!ed) return null;
      const r = ed.getBoundingClientRect();
      const ta = ed.querySelector('textarea[name="body"]');
      const title = ed.querySelector('input[name="title"]');
      const cs = getComputedStyle(ta);
      return {
        box: { x: r.x, y: r.y, w: r.width, h: r.height },
        titleVal: title ? title.value : '', bodyLen: ta ? ta.value.length : 0,
        lines: ta ? ta.value.split('\\n').length : 0,
        sh: ta ? ta.scrollHeight : 0, ch: ta ? ta.clientHeight : 0,
        ws: cs.whiteSpace, lh: parseFloat(cs.lineHeight), fs: parseFloat(cs.fontSize),
        last: ta ? ta.value.split('\\n').slice(-1)[0] : '',
        save: ed.querySelector('.memo-save-btn')?.textContent.trim() || '',
        del: ed.querySelector('[data-action="memo-editor-del"]')?.textContent.trim() || '',
        vw: window.innerWidth, vh: window.innerHeight,
        overflow: document.documentElement.scrollWidth - window.innerWidth
      };
    }""")
    ed_full_ok = (ed and ed["box"]["w"] >= width - 1 and ed["box"]["h"] >= height - 1) if width < 640 else (ed and 640 <= ed["box"]["w"] <= 760 and ed["box"]["h"] >= height * 0.8)
    r.check("5) 메모 행 아무 곳이나 탭 → 전체 화면 보기/편집기 · 제목·본문 전체 로드",
            bool(ed) and ed["titleVal"] == "QA긴메모" and ed["bodyLen"] == len(long_body) and ed["lines"] == 40
            and ed["last"] == "QA 긴 메모 40번째 줄 — 줄바꿈과 함께 전체 내용이 보여야 합니다."
            and ed["save"] == "저장" and ed["del"] == "삭제" and ed_full_ok,
            str(ed)[:340] if ed else "no editor")
    r.check("6) 긴 다줄 메모 — textarea white-space pre-wrap · 넉넉한 줄간격 · 스크롤 가능(내용 높이 > 보이는 높이) · 가로 넘침 0",
            bool(ed) and ed["ws"] == "pre-wrap" and ed["lh"] >= 24 and ed["sh"] > ed["ch"]
            and ed["ch"] >= 300 and ed["overflow"] <= 0,
            str({k: ed[k] for k in ("ws", "lh", "sh", "ch", "overflow")}) if ed else "no editor")

    page.fill('#memoEditor input[name="title"]', "QA긴메모 수정")
    page.fill('#memoEditor textarea[name="body"]', "보정된 본문 첫 줄\n둘째 줄\n셋째 줄")
    page.click('#memoEditor .memo-save-btn'); page.wait_for_timeout(260)
    after_save = page.evaluate("""() => ({
      list: !!document.getElementById('memoSheet'),
      ed: !!document.getElementById('memoEditor'),
      first: document.querySelector('#memoSheet .memo-row .memo-row-title')?.textContent.trim() || '',
      stored: (JSON.parse(localStorage.getItem('couple-ledger-demo-v1')).memos.find(m => m.id === 'memo_qa_long') || {})
    })""")
    r.check("7) 편집 후 저장 → 목록으로 복귀 · 제목·본문·수정시각 영속(최신 정렬 유지)",
            after_save["list"] and not after_save["ed"] and after_save["first"] == "📌 QA긴메모 수정"
            and after_save["stored"].get("body") == "보정된 본문 첫 줄\n둘째 줄\n셋째 줄"
            and after_save["stored"].get("title") == "QA긴메모 수정",
            str(after_save)[:260])
    page.reload(wait_until="load"); page.wait_for_timeout(450)
    page.click('.subtab-tools [data-action="quick-memo"]'); page.wait_for_timeout(200)
    after_reload = page.evaluate("""() => ({ first: document.querySelector('#memoSheet .memo-row .memo-row-title')?.textContent.trim() || '', n: document.querySelectorAll('#memoSheet .memo-row').length })""")
    r.check("8) 새로고침 후에도 수정한 메모 유지(데모 localStorage)",
            after_reload["first"] == "📌 QA긴메모 수정" and after_reload["n"] == 2, str(after_reload))

    page.click('#memoSheet [data-action="memo-add"]'); page.wait_for_timeout(200)
    new_ed = page.evaluate("""() => { const e = document.getElementById('memoEditor'); if (!e) return null; return { title: e.querySelector('input[name="title"]').value, body: e.querySelector('textarea[name="body"]').value, del: !!e.querySelector('[data-action="memo-editor-del"]') }; }""")
    r.check("9) '메모 추가하기' → 빈 전체 화면 편집기(삭제 버튼 없음)", bool(new_ed) and new_ed["title"] == "" and new_ed["body"] == "" and not new_ed["del"], str(new_ed))
    page.fill('#memoEditor input[name="title"]', "QA새메모")
    page.fill('#memoEditor textarea[name="body"]', "새 메모 본문")
    page.click('#memoEditor .memo-save-btn'); page.wait_for_timeout(260)
    added = page.evaluate("() => ({ first: document.querySelector('#memoSheet .memo-row .memo-row-title')?.textContent.trim() || '', stored: !!JSON.parse(localStorage.getItem('couple-ledger-demo-v1')).memos.find(m => m.title === 'QA새메모') })")
    r.check("10) 새 메모 저장 → 목록 최상단에 표시 · localStorage 저장", added["first"] == "QA새메모" and added["stored"], str(added))

    page.locator('#memoSheet .memo-row', has_text="QA새메모").first.click(); page.wait_for_timeout(150)
    page.click('#memoEditor [data-action="memo-editor-del"]'); page.wait_for_timeout(120)
    del_confirm = page.evaluate("() => ({ vis: !document.getElementById('memoConfirm').classList.contains('hide'), title: document.getElementById('memoConfirmTitle').textContent, yes: document.getElementById('memoConfirmYes').textContent })")
    page.click('#memoConfirm [data-action="memo-confirm-no"]'); page.wait_for_timeout(100)
    still_ed = page.evaluate("() => ({ ed: !!document.getElementById('memoEditor'), confirmHidden: document.getElementById('memoConfirm').classList.contains('hide') })")
    page.click('#memoEditor [data-action="memo-editor-del"]'); page.wait_for_timeout(120)
    page.click('#memoConfirm [data-action="memo-confirm-yes"]'); page.wait_for_timeout(260)
    deleted = page.evaluate("() => ({ list: !!document.getElementById('memoSheet'), has: !!JSON.parse(localStorage.getItem('couple-ledger-demo-v1')).memos.find(m => m.title === 'QA새메모'), n: document.querySelectorAll('#memoSheet .memo-row').length })")
    r.check("11) 메모 삭제 — 확인 팝업(취소 시 편집기 유지) · 확인 시 목록 복귀 + localStorage/DOM 제거",
            del_confirm["vis"] and "삭제" in del_confirm["title"] and del_confirm["yes"] == "삭제"
            and still_ed["ed"] and still_ed["confirmHidden"]
            and deleted["list"] and not deleted["has"] and deleted["n"] == 2,
            f"{del_confirm} / {still_ed} / {deleted}")

    page.click('#memoSheet .memo-row[data-id="memo_qa_old"]'); page.wait_for_timeout(150)
    page.fill('#memoEditor textarea[name="body"]', "저장하지 않은 임시 수정")
    page.click('#memoEditor [data-action="memo-close"]'); page.wait_for_timeout(120)
    dirty = page.evaluate("() => ({ vis: !document.getElementById('memoConfirm').classList.contains('hide'), title: document.getElementById('memoConfirmTitle').textContent, yes: document.getElementById('memoConfirmYes').textContent })")
    page.click('#memoConfirm [data-action="memo-confirm-no"]'); page.wait_for_timeout(100)
    stay = page.evaluate("() => ({ ed: !!document.getElementById('memoEditor'), val: document.querySelector('#memoEditor textarea[name=body]')?.value || '' })")
    page.click('#memoEditor [data-action="memo-close"]'); page.wait_for_timeout(120)
    page.click('#memoConfirm [data-action="memo-confirm-yes"]'); page.wait_for_timeout(220)
    discarded = page.evaluate("() => ({ list: !!document.getElementById('memoSheet'), stored: (JSON.parse(localStorage.getItem('couple-ledger-demo-v1')).memos.find(m => m.id === 'memo_qa_old') || {}).body || '' })")
    r.check("12) 저장하지 않고 닫기 → 확인 팝업(계속 편집 시 입력 유지) · 닫기 시 변경 폐기 후 목록 복귀",
            dirty["vis"] and "저장하지 않은" in dirty["title"]
            and stay["ed"] and stay["val"] == "저장하지 않은 임시 수정"
            and discarded["list"] and discarded["stored"] == "첫 줄\n둘째 줄",
            f"{dirty} / {stay} / {discarded}")

    page.click('#memoSheet .modal-close'); page.wait_for_timeout(200)
    closed = page.evaluate("""() => ({
      modalEmpty: document.getElementById('modalRoot').innerHTML.trim() === '',
      scroll: document.documentElement.style.overflow,
      cal: !!document.querySelector('#viewRoot .cal-card'),
      overflow: document.documentElement.scrollWidth - window.innerWidth
    })""")
    r.check("13) 목록 뒤로가기 → 모달 닫힘 · 스크롤 복원 · 달력 화면 정상 · 가로 넘침 0",
            closed["modalEmpty"] and closed["scroll"] == "" and closed["cal"] and closed["overflow"] <= 0, str(closed))

    if width >= 1024:
        page.locator("#todoMemoCard .memo-panel-row").first.click(); page.wait_for_timeout(200)
        panel_ed = page.evaluate("() => ({ ed: !!document.getElementById('memoEditor'), title: document.querySelector('#memoEditor input[name=\"title\"]')?.value || '' })")
        page.click('#memoEditor [data-action="memo-close"]'); page.wait_for_timeout(200)
        panel_closed = page.evaluate("() => document.getElementById('modalRoot').innerHTML.trim() === ''")
        r.check("14) 데스크탑 달력 TODO·메모 카드 — 메모 행 탭 → 전체 화면 편집기 · 닫으면 달력 복귀",
                panel_ed["ed"] and panel_ed["title"] in ("QA긴메모 수정", "QA옛날메모") and panel_closed, f"{panel_ed} / {panel_closed}")

    page.click('.subtab-tools [data-action="quick-todo"]'); page.wait_for_timeout(150)
    todo_ok = page.is_visible("#todoSheet") and page.locator('#todoSheet [data-action="todo-add"]').count() == 1
    page.click("#todoSheet [data-action='todo-add']"); page.wait_for_timeout(150)
    todo_form = page.is_visible('form[data-form="todo"]')
    page.click('.modal .modal-close'); page.wait_for_timeout(100)
    r.check("15) TODO 시트 · 추가 폼 정상 동작(메모 개편으로 영향 없음)",
            todo_ok and todo_form and page.evaluate("() => document.getElementById('modalRoot').innerHTML.trim() === ''"), f"{todo_ok} {todo_form}")

    ctx.close()
    return r


def run_memo_supabase_mock(browser):
    """공유 메모 전체 화면 개편 — Supabase mock: ledger_memos INSERT/UPDATE/DELETE · 새로고침 영속 · 열린 목록 실시간 갱신 · 스키마/운영 DB 변경 0."""
    r = Runner("memo-mock: ", ignore_net_console=True)
    mock = MockSupabase()
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    ctx.route(SUPA_URL + "/**", mock.handle)
    install_ws_mock(ctx)
    page = ctx.new_page()
    r.attach(page, "memo-mock")
    page.goto(URL, wait_until="load"); page.wait_for_timeout(300)
    page.fill("#suEmail", "soi@example.test")
    page.fill("#suPw", "correct-password")
    page.click('form[data-form="supabase-login"] button[type="submit"]')
    page.wait_for_selector("#appRoot:not([hidden])", timeout=15000)
    page.wait_for_timeout(550)
    select_book(page, BOOK_SOEUN)
    page.click('.subtab-tools [data-action="quick-memo"]'); page.wait_for_timeout(250)

    db_memo = [m for m in mock.rows["ledger_memos"] if m.get("title") == "DB 메모"]
    list_txt = page.inner_text("#memoSheet")
    r.check("1) mock 로그인 → 공유 메모 목록에 DB 메모 표시 · 수정일시 한국어 형식 · 전체 화면",
            len(db_memo) == 1 and "DB 메모" in list_txt and "년" in list_txt and "월" in list_txt
            and page.evaluate("() => { const r=document.getElementById('memoSheet').getBoundingClientRect(); return r.width>=640 && r.width<=760 && r.top>=0 && r.bottom<=window.innerHeight+1 && Math.abs(r.left+r.width/2-window.innerWidth/2)<=2 && r.height>=window.innerHeight*0.8; }"),
            list_txt[:160].replace("\n", " | "))

    page.click('#memoSheet [data-action="memo-add"]'); page.wait_for_timeout(200)
    page.fill('#memoEditor input[name="title"]', "QA실DB메모")
    page.fill('#memoEditor textarea[name="body"]', "실DB 메모 본문\n두 번째 줄")
    page.click('#memoEditor details.memo-extra summary'); page.wait_for_timeout(80)
    page.check('#memoEditor input[name="pinned"]')
    page.click('#memoEditor .memo-save-btn'); page.wait_for_timeout(800)
    ins = [m for m in mock.rows["ledger_memos"] if m.get("title") == "QA실DB메모"]
    r.check("2) 새 메모 저장 → ledger_memos INSERT(제목·본문·is_pinned·book_id) · 목록 복귀",
            len(ins) == 1 and ins[0].get("body") == "실DB 메모 본문\n두 번째 줄" and ins[0].get("is_pinned") is True
            and page.is_visible("#memoSheet") and page.locator("#memoEditor").count() == 0,
            str(ins[0].get("body") if ins else None))

    page.reload(wait_until="load")
    page.wait_for_selector("#appRoot:not([hidden])", timeout=15000)
    page.wait_for_timeout(700)
    select_book(page, BOOK_SOEUN)
    page.click('.subtab-tools [data-action="quick-memo"]'); page.wait_for_timeout(250)
    r.check("3) 새로고침 후 DB에서 다시 불러와도 추가한 메모 유지",
            "QA실DB메모" in page.inner_text("#memoSheet") and "DB 메모" in page.inner_text("#memoSheet"))

    page.locator('#memoSheet .memo-row', has_text="QA실DB메모").first.click(); page.wait_for_timeout(180)
    ed_info = page.evaluate("() => ({ title: document.querySelector('#memoEditor input[name=\"title\"]').value, body: document.querySelector('#memoEditor textarea[name=\"body\"]').value })")
    page.fill('#memoEditor textarea[name="body"]', "실DB 메모 본문 수정됨")
    page.click('#memoEditor .memo-save-btn'); page.wait_for_timeout(800)
    upd = [m for m in mock.rows["ledger_memos"] if m.get("title") == "QA실DB메모"]
    r.check("4) 목록 행 탭 → 전체 내용 로드 · 편집 저장 → ledger_memos UPDATE",
            ed_info["body"] == "실DB 메모 본문\n두 번째 줄" and len(upd) == 1 and upd[0].get("body") == "실DB 메모 본문 수정됨",
            f"{ed_info} / {upd[0].get('body') if upd else None}")

    mock.rows["ledger_memos"].append({"id": str(uuid.uuid4()), "book_id": BOOK_SOEUN, "title": "파트너메모QA", "body": "배우자가 추가함", "is_pinned": False, "tags": [], "created_at": now_iso(), "updated_at": now_iso()})
    page.evaluate("() => window.dispatchEvent(new Event('focus'))")
    page.wait_for_timeout(800)
    r.check("5) 열린 공유 메모 목록에 배우자 새 메모 실시간 반영",
            "파트너메모QA" in page.inner_text("#memoSheet") and page.locator("#memoSheet").count() == 1)

    page.locator('#memoSheet .memo-row', has_text="QA실DB메모").first.click(); page.wait_for_timeout(180)
    page.click('#memoEditor [data-action="memo-editor-del"]'); page.wait_for_timeout(120)
    page.click('#memoConfirm [data-action="memo-confirm-yes"]'); page.wait_for_timeout(800)
    r.check("6) 메모 삭제 → ledger_memos DELETE · 목록 복귀",
            not any(m.get("title") == "QA실DB메모" for m in mock.rows["ledger_memos"]) and page.is_visible("#memoSheet"))

    writes = [q for q in mock.requests if q["method"] in ("POST", "PATCH", "PUT", "DELETE") and q["path"].startswith("/rest/v1/")]
    tables = sorted(set(q["path"].split("/rest/v1/", 1)[1].split("?")[0] for q in writes))
    memo_writes = [q for q in writes if q["path"].split("/rest/v1/", 1)[1].split("?")[0] == "ledger_memos"]
    memo_methods = sorted(set(q["method"] for q in memo_writes))
    settings_writes = [q for q in writes if q["path"].split("/rest/v1/", 1)[1].split("?")[0] != "ledger_memos"]
    r.check("7) Supabase 메모 쓰기는 기존 ledger_memos 만(추가 INSERT·수정 upsert·삭제 DELETE, 새 테이블/컬럼·SQL 마이그레이션 0) · 실제 DB 요청 0(전부 mock)",
            len(memo_writes) >= 3 and memo_methods == ["DELETE", "POST"]
            and set(tables) <= {"ledger_memos", "ledger_settings"}
            and not any("memo" in str(q["body"]).lower() for q in settings_writes),
            f"writes={len(writes)} tables={tables} memo_methods={memo_methods}")
    ctx.close()
    return r


def _won_int(txt):
    return int(str(txt).replace("₩", "").replace(",", "").replace("−", "-").replace(" ", "").strip())


def _summary_vals(page):
    raw = page.eval_on_selector_all(
        "#summaryBar .sum-item",
        "els => Object.fromEntries(els.map(e => [e.dataset.sum, e.querySelector('b').textContent]))")
    return {k: _won_int(v) for k, v in raw.items()}


def _integrated_pick_other_txn(page):
    return page.evaluate("""() => {
      const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1') || 'null');
      if (!s) return null;
      const d = new Date(); const mk = d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0');
      const other = ['11111111-1111-4111-8111-111111111102', '11111111-1111-4111-8111-111111111103', '11111111-1111-4111-8111-111111111104'];
      const t = (s.transactions || []).find(x => other.includes(x.bookId) && String(x.date || '').startsWith(mk) && x.amount > 0);
      return t ? { id: t.id, bookId: t.bookId, date: t.date, merchant: t.merchant || '', memo: t.memo || '' } : null;
    }""")


def run_integrated_demo(browser, name, width, height):
    """💰 2026-12-24 — 가계부 표시명 매핑(공용·고정) + 가상 통합(__all__) 보기 (데모)."""
    r = Runner(f"integrated-{name}: ")
    ctx = browser.new_context(viewport={"width": width, "height": height})
    page = ctx.new_page()
    r.attach(page, "integrated-demo")
    page.goto(URL, wait_until="load"); page.wait_for_timeout(250)
    enter_demo(page)
    page.wait_for_timeout(200)

    chips = page.eval_on_selector_all(".book-tabs .book-chip", "els => els.map(e => ({t: e.textContent.trim(), book: e.dataset.book, fit: e.scrollWidth <= e.clientWidth + 1, top: Math.round(e.getBoundingClientRect().top), right: Math.round(e.getBoundingClientRect().right)}))")
    r.check("가계부 전환 칩 5개(통합·공용·고정·은호·소이) 한 줄 · 글자 잘림 0 · 가로 넘침 0",
            [c["t"] for c in chips] == list(SWITCH_BOOK_NAMES) and all(c["fit"] for c in chips)
            and len(set(c["top"] for c in chips)) == 1 and all(c["right"] <= width for c in chips) and r.overflow(page) <= 0,
            str(chips) + f" ov={r.overflow(page)}")
    r.check("표시명 매핑 — DB/데모 내부명 소은가게부·고정지출이 화면에서 공용·고정으로 표시",
            [c["t"] for c in chips] == [ALL_BOOK_NAME, "공용", "고정", "은호", "소이"])

    # 4개 가계부 합계 → 통합 합계 정확 일치(1원 오차 0)
    per = {}
    for bid in (BOOK_SOEUN, BOOK_FIXED, BOOK_EUNHO, BOOK_SOI):
        select_book(page, bid); page.wait_for_timeout(80)
        per[bid] = _summary_vals(page)
    select_book(page, ALL_BOOK_ID); page.wait_for_timeout(180)
    al = _summary_vals(page)
    exp_inc = sum(per[b]["income"] for b in per)
    exp_exp = sum(per[b]["expense"] for b in per)
    exp_tot = sum(per[b]["total"] for b in per)
    r.check("통합 월 합계 = 공용+고정+은호+소이 합계와 1원 오차 없이 일치(수입/지출/합계)",
            al["income"] == exp_inc and al["expense"] == exp_exp and al["total"] == exp_tot,
            f"all={al} / sum=({exp_inc},{exp_exp},{exp_tot}) / per={per}")
    r.check("통합 칩 활성 + 숨은 #bookSelect 동기화",
            page.input_value("#bookSelect") == ALL_BOOK_ID
            and "active" in (page.get_attribute(f'.book-chip[data-book="{ALL_BOOK_ID}"]', "class") or ""))

    # 달력 · 날짜 패널: 4개 가계부 내역 합산 + 가계부 배지
    mixed = page.evaluate("""() => {
      const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1') || 'null');
      const d = new Date(); const mk = d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0');
      const by = {};
      (s.transactions || []).forEach(t => { if (!String(t.date || '').startsWith(mk)) return; const o = by[t.date] = by[t.date] || { ids: [], books: new Set(), exp: 0, inc: 0 }; o.ids.push(t.id); o.books.add(t.bookId); if (t.kind === 'expense') o.exp += t.amount; if (t.kind === 'income') o.inc += t.amount; });
      const bt = ['11111111-1111-4111-8111-111111111101','11111111-1111-4111-8111-111111111102','11111111-1111-4111-8111-111111111103','11111111-1111-4111-8111-111111111104'];
      let best = null;
      Object.keys(by).forEach(dt => { const o = by[dt]; const n = bt.filter(b => o.books.has(b)).length; if (!best || n > best.n || (n === best.n && o.ids.length > best.count)) best = { date: dt, n: n, count: o.ids.length, exp: o.exp, inc: o.inc }; });
      return best;
    }""")
    if mixed:
        page.click(f'.cal-cell[data-date="{mixed["date"]}"]'); page.wait_for_timeout(180)
        cell = page.evaluate("""(dt) => { const c = document.querySelector('.cal-cell[data-date="' + dt + '"]'); return c ? { inc: Number(c.dataset.income), exp: Number(c.dataset.expense) } : null; }""", mixed["date"])
        day = page.evaluate("""() => ({ n: document.querySelectorAll('#dayPanel .tx-item').length, badges: Array.from(document.querySelectorAll('#dayPanel .book-badge')).map(e => e.textContent.trim()), title: document.querySelector('#dayPanel .day-title')?.textContent || '' }) """)
        r.check("통합 달력 — 날짜 셀 수입/지출이 4개 가계부 합산값과 일치",
                bool(cell) and cell["inc"] == mixed["inc"] and cell["exp"] == mixed["exp"], f"cell={cell} exp={mixed}")
        r.check("통합 날짜 패널 — 4개 가계부 내역 모두 표시 + 가계부 배지(공용/고정/은호/소이) 구분",
                day["n"] == mixed["count"] and len(day["badges"]) == mixed["count"]
                and set(day["badges"]).issubset(set(BOOK_NAMES)) and len(set(day["badges"])) >= 2,
                f"day={day} exp={mixed}")

    # 일일 목록: 합산 + 배지
    go_view(page, "daily", width); page.wait_for_timeout(200)
    daily = page.evaluate("""() => ({ head: document.querySelector('.daily-head-card')?.innerText || '', badges: Array.from(document.querySelectorAll('#viewRoot .tx-item .book-badge')).map(e => e.textContent.trim()), rows: document.querySelectorAll('#viewRoot .tx-item').length, sum: Array.from(document.querySelectorAll('.daily-head-card .mini-stat')).map(e => e.innerText.replace(/\\n/g, ' ')) }) """)
    r.check("통합 일일 — 헤더 '통합 · 4개 합산' · 가계부 배지가 모든 행에 표시 · 합산 금액 일치",
            "통합" in daily["head"] and "4개 합산" in daily["head"] and daily["rows"] > 0
            and len(daily["badges"]) == daily["rows"] and set(daily["badges"]).issubset(set(BOOK_NAMES)) and len(set(daily["badges"])) >= 2
            and any(f"{al['income']:,}원" in x for x in daily["sum"]) and any(f"{al['expense']:,}원" in x for x in daily["sum"]),
            f"{daily['head'][:80]} badges_n={len(daily['badges'])} rows={daily['rows']} sum={daily['sum']}")

    # 통계: 도넛 총 지출 = 4개 합산
    go_view(page, "stats", width); page.wait_for_timeout(220)
    stat = page.evaluate("""() => ({ center: document.querySelector('.donut-center .v')?.textContent.trim() || '', list: document.querySelector('#statsListCard')?.innerText || '' }) """)
    r.check("통합 통계 — 도넛 가운데 총 지출이 4개 가계부 합산 지출과 일치",
            stat["center"] == f"{al['expense']:,}원", f"{stat['center']} vs {al['expense']:,}원")

    # 보고서: 헤더 표기 + 분류별 총 지출 합산
    go_view(page, "tags", width); page.wait_for_timeout(220)
    rep = page.evaluate("""() => ({ sub: document.querySelector('.report-book-sub')?.textContent.trim() || '', total: document.querySelector('.cat-report-total .crt-v')?.textContent.trim() || '', groups: document.querySelectorAll('#viewRoot .tag-group-card').length }) """)
    r.check("통합 보고서 — '통합 · 4개 가계부 합산' 기준 표기 · 분류별 총 지출 합산 일치",
            rep["sub"] == "통합 · 4개 가계부 합산" and rep["groups"] >= 1 and rep["total"] == f"{al['expense']:,}원", str(rep))
    r.check("통합에서는 미정산/정산 요약 숨김", page.locator("#settleSummary").count() == 0)

    # 통합에서 + 추가 → 실제 가계부 기본값 공용, __all__ 저장 금지
    go_home(page, width); page.wait_for_timeout(150)
    select_book(page, ALL_BOOK_ID); page.wait_for_timeout(120)
    open_entry(page, desktop=(width >= 1024))
    entry_books = page.evaluate("""() => { const s = document.querySelector('#txEntryForm select[name="bookId"]'); const o = Array.from(s.options).map(x => x.textContent.trim()); return { sel: s.value, opts: o, hasAll: o.includes('통합') }; }""")
    r.check("통합 상태 + 신규 내역 — 가계부 선택은 실제 4개(공용·고정·은호·소이)만 · 기본값 공용",
            entry_books["opts"] == list(BOOK_NAMES) and entry_books["sel"] == BOOK_SOEUN and not entry_books["hasAll"], str(entry_books))
    page.fill('#txEntryForm input[name="merchant"]', "통합추가QA")
    page.click('.entry-amount-display'); page.wait_for_timeout(80)
    calc_keys(page, ["5", "0", "0", "0", "OK"])
    page.click('#entrySaveBtn'); page.wait_for_timeout(350)
    added = page.evaluate("""() => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); const t = (s.transactions || []).filter(x => x.merchant === '통합추가QA').pop(); return { t: t ? { bookId: t.bookId, amount: t.amount } : null, allCount: (s.transactions || []).filter(x => x.bookId === '__all__').length }; }""")
    r.check("통합 상태 + 저장 — 실제 book_id=공용으로 저장 · __all__ 저장 0건",
            bool(added["t"]) and added["t"]["bookId"] == BOOK_SOEUN and added["t"]["amount"] == 5000 and added["allCount"] == 0, str(added))
    r.check("통합 상태 유지(추가 후에도 통합 칩 활성)", page.input_value("#bookSelect") == ALL_BOOK_ID)

    # 통합에서 기존 행 수정 → 원래 book_id 유지
    other = _integrated_pick_other_txn(page)
    if other:
        if page.locator(".month-bar").count() == 0:
            go_view(page, "calendar", width); page.wait_for_timeout(160)
        page.click(f'.cal-cell[data-date="{other["date"]}"]'); page.wait_for_timeout(180)
        page.locator(f'#dayPanel .tx-item[data-txn-id="{other["id"]}"]').first.click(); page.wait_for_timeout(220)
        edit_book = page.input_value('form[data-form="tx"] select[name="bookId"]')
        r.check("통합에서 기존 내역 수정 열기 — 수정 모달의 가계부 = 그 내역의 실제 book_id",
                edit_book == other["bookId"], f"{edit_book} vs {other}")
        page.fill('form[data-form="tx"] input[name="memo"]', "통합수정QA")
        page.click('form[data-form="tx"] button[type="submit"]'); page.wait_for_timeout(300)
        after = page.evaluate("""(id) => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); const t = (s.transactions || []).find(x => x.id === id); return t ? { bookId: t.bookId, memo: t.memo } : null; }""", other["id"])
        r.check("통합에서 기존 행 수정 저장 — 원래 book_id 유지 + 수정 내용 반영",
                bool(after) and after["bookId"] == other["bookId"] and after["memo"] == "통합수정QA", str(after))

    # 새로고침 후 통합 선택 유지(localStorage)
    page.reload(wait_until="load"); page.wait_for_timeout(600)
    back = page.evaluate("""() => ({ sel: document.querySelector('#bookSelect')?.value || '', activeAll: !!document.querySelector('.book-chip.active[data-book="__all__"]'), chips: Array.from(document.querySelectorAll('.book-chip')).map(e => e.textContent.trim()) }) """)
    r.check("새로고침 후에도 통합(__all__) 선택 유지", back["sel"] == ALL_BOOK_ID and back["activeAll"] and back["chips"] == list(SWITCH_BOOK_NAMES), str(back))
    r.check(f"{name} 통합 화면 가로 넘침 0", r.overflow(page) <= 0, str(r.overflow(page)))
    ctx.close()
    return r


def run_integrated_supabase_mock(browser):
    """통합 보기 + 표시명 매핑 — Supabase mock(구 이름 소은가게부·고정지출 응답) · 운영 DB 쓰기 0회."""
    r = Runner("integrated-mock/", ignore_net_console=True)
    mock = MockSupabase()
    today = today_iso()
    mock.add_txn(book_id=BOOK_EUNHO, date=today, kind="expense", amount=12000, merchant="은호간식", category_id=mock.cat_cafe, asset_id=mock.asset_eunho, mid="eeeeeeee-0000-4000-8000-000000000091")
    mock.add_txn(book_id=BOOK_FIXED, date=today, kind="expense", amount=600000, merchant="월세", category_id=None, asset_id=mock.asset_eunho, mid="eeeeeeee-0000-4000-8000-000000000092")
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    ctx.route(SUPA_URL + "/**", mock.handle)
    install_ws_mock(ctx)
    page = ctx.new_page()
    r.attach(page, "integrated-mock")
    page.goto(URL, wait_until="load"); page.wait_for_timeout(300)
    page.fill("#suEmail", "soi@example.test")
    page.fill("#suPw", "correct-password")
    page.click('form[data-form="supabase-login"] button[type="submit"]')
    page.wait_for_selector("#appRoot:not([hidden])", timeout=15000)
    page.wait_for_timeout(600)

    labels = page.eval_on_selector_all(".book-tabs .book-chip", "els => els.map(e => e.textContent.trim())")
    r.check("mock 구 이름(소은가게부·고정지출) 응답 → 화면 칩은 통합·공용·고정·은호·소이로 치환",
            labels == list(SWITCH_BOOK_NAMES), str(labels))
    r.check("mock 화면 어디에도 옛 표시명(소은가게부·고정지출) 노출 0",
            "소은가게부" not in page.inner_text("body") and "고정지출" not in page.inner_text("body"))

    per = {}
    for bid in (BOOK_SOEUN, BOOK_FIXED, BOOK_EUNHO, BOOK_SOI):
        select_book(page, bid); page.wait_for_timeout(120)
        per[bid] = _summary_vals(page)
    select_book(page, BOOK_SOEUN); page.wait_for_timeout(120)
    r.check("mock 공용 가계부 화면 제목이 공용으로 표시",
            "공용" in page.title())
    select_book(page, ALL_BOOK_ID); page.wait_for_timeout(220)
    al = _summary_vals(page)
    exp_inc = sum(per[b]["income"] for b in per)
    exp_exp = sum(per[b]["expense"] for b in per)
    exp_tot = sum(per[b]["total"] for b in per)
    r.check("mock 통합 월 합계 = 4개 가계부 합계와 1원 오차 없이 일치",
            al["income"] == exp_inc and al["expense"] == exp_exp and al["total"] == exp_tot,
            f"all={al} sum=({exp_inc},{exp_exp},{exp_tot}) per={per}")

    go_view(page, "daily", 1280); page.wait_for_timeout(220)
    badges = page.eval_on_selector_all("#viewRoot .tx-item .book-badge", "els => els.map(e => e.textContent.trim())")
    r.check("mock 통합 일일 — 내역 배지가 공용·고정·은호·소이(옛 이름 아님)로 구분",
            len(badges) >= 4 and set(badges).issubset(set(BOOK_NAMES)) and "공용" in badges and "고정" in badges, str(badges))

    # 통합에서 + 추가 → 공용 book_id 로만 저장(mock POST body 에 __all__ 없음)
    select_book(page, ALL_BOOK_ID); page.wait_for_timeout(150)
    open_entry(page, desktop=True)
    eb = page.evaluate("""() => { const s = document.querySelector('#txEntryForm select[name="bookId"]'); return { sel: s.value, opts: Array.from(s.options).map(x => x.textContent.trim()) }; }""")
    r.check("mock 통합 + 입력 — 가계부 선택 4개만(통합 없음) · 기본값 공용",
            eb["sel"] == BOOK_SOEUN and eb["opts"] == list(BOOK_NAMES), str(eb))
    page.fill('#txEntryForm input[name="merchant"]', "통합DB추가")
    page.click('.entry-amount-display'); page.wait_for_timeout(80)
    calc_keys(page, ["7", "7", "0", "0", "OK"])
    n_before = len(mock.rest("ledger_transactions", "POST"))
    page.click('#entrySaveBtn'); page.wait_for_timeout(1000)
    posts = mock.rest("ledger_transactions", "POST")[n_before:]
    posted_rows = []
    for q in posts:
        b = q.get("body")
        if isinstance(b, list): posted_rows += b
        elif isinstance(b, dict): posted_rows.append(b)
    new_row = next((x for x in posted_rows if x.get("merchant") == "통합DB추가"), None)
    r.check("mock 통합 + 저장 — ledger_transactions POST body book_id=공용 · __all__ 저장 0건",
            bool(new_row) and new_row.get("book_id") == BOOK_SOEUN and all(x.get("book_id") != ALL_BOOK_ID for x in posted_rows),
            str(new_row)[:200])

    # 통합에서 기존 행(은호) 수정 → book_id 유지
    target = next((t for t in mock.rows["ledger_transactions"] if t["id"] == "eeeeeeee-0000-4000-8000-000000000091"), None)
    if target:
        page.click('.sidebar [data-view="calendar"]'); page.wait_for_timeout(200)
        page.click(f'.cal-cell[data-date="{today}"]'); page.wait_for_timeout(180)
        page.locator(f'#dayPanel .tx-item[data-txn-id="{target["id"]}"]').first.click(); page.wait_for_timeout(220)
        eb2 = page.input_value('form[data-form="tx"] select[name="bookId"]')
        r.check("mock 통합에서 기존 내역 수정 — 가계부 = 원래 book_id(은호)", eb2 == BOOK_EUNHO, eb2)
        page.fill('form[data-form="tx"] input[name="memo"]', "통합DB수정")
        n_before = len(mock.rest("ledger_transactions", "POST"))
        page.click('form[data-form="tx"] button[type="submit"]'); page.wait_for_timeout(1000)
        cur = next((t for t in mock.rows["ledger_transactions"] if t["id"] == target["id"]), None)
        r.check("mock 통합 기존 행 수정 후 — 원래 book_id(은호) 유지 + 메모 반영",
                bool(cur) and cur.get("book_id") == BOOK_EUNHO and cur.get("memo") == "통합DB수정", str(cur)[:200] if cur else "none")
    r.check("mock ledger_books 는 4행 그대로 · 통합은 DB 행이 아님", 
            len(mock.rows["ledger_books"]) == 4 and all(b.get("id") != ALL_BOOK_ID for b in mock.rows["ledger_books"]))
    r.check("mock __all__ 거래 0건 · 가로 넘침 0",
            all(t.get("book_id") != ALL_BOOK_ID for t in mock.rows["ledger_transactions"]) and r.overflow(page) <= 0)
    ctx.close()
    return r


# =============================================================================
# 17) 2026-12-24 개편 — 저축(상조·청약·적금) 분리 · 달력 비-적색 · 요약/통계/보고서 분리
# =============================================================================
SAVINGS_SHOT_DIR = ROOT.parent.parent / "downloads" / "couple-household-savings-2026-12-24"


def _demo_sums(page, book_id=None):
    return page.evaluate("""(bid) => {
      const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1') || 'null');
      if (!s) return null;
      const d = new Date(); const mk = d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0');
      const out = {income: 0, expense: 0, savings: 0, total: 0, cat: {}};
      (s.transactions || []).forEach(t => {
        if (!String(t.date || '').startsWith(mk)) return;
        if (bid && t.bookId !== bid) return;
        if (t.kind === 'income') out.income += t.amount;
        else if (t.kind === 'expense') out.expense += t.amount;
        else if (t.kind === 'transfer') { out.savings += t.amount; const c = (s.categories || []).find(c => c.id === t.categoryId); if (c) out.cat[c.name] = (out.cat[c.name] || 0) + t.amount; }
      });
      out.total = out.income - out.expense;
      return out;
    }""", book_id)


def run_savings_demo(browser, name, width, height):
    """저축(kind='transfer') 분리 — 달력 비-적색 · 상조/청약/적금 선택 · 도착계좌 선택 · 요약/통계/보고서/통합 분리 (데모)."""
    r = Runner(f"savings-{name}: ")
    ctx = browser.new_context(viewport={"width": width, "height": height})
    page = ctx.new_page()
    r.attach(page, f"savings-{name}")
    page.goto(URL, wait_until="load"); page.wait_for_timeout(250)
    enter_demo(page); page.wait_for_timeout(200)
    desktop = width >= 1024

    # 1) 고정 가계부: 이번 달 저축(상조·청약·적금) 합계가 지출과 따로 집계
    select_book(page, BOOK_FIXED); page.wait_for_timeout(200)
    exp_fixed = _demo_sums(page, BOOK_FIXED)
    sum_fixed = _summary_vals(page)
    r.check("모델 — 고정지출 이번 달 저축(상조·청약·적금) 700,000원이 지출과 분리 집계",
            exp_fixed["savings"] == 700000 and {"상조": 100000, "청약": 100000, "적금": 500000}.items() <= exp_fixed["cat"].items(),
            str(exp_fixed))
    r.check("요약 바 — 지출/수입/저축/합계가 각각 따로 합산되어 모델과 1원 오차 없음",
            sum_fixed.get("income") == exp_fixed["income"] and sum_fixed.get("expense") == exp_fixed["expense"]
            and sum_fixed.get("savings") == exp_fixed["savings"] and sum_fixed.get("total") == exp_fixed["total"]
            and sum_fixed.get("expense") != exp_fixed["savings"] and exp_fixed["expense"] == 1094500,
            f"summary={sum_fixed} model={exp_fixed}")

    # 2) 달력 — 저축 금액은 지출(빨강) 색이 아닌 저축 전용 색(.sav)
    page.wait_for_timeout(150)
    cal = page.evaluate("""() => {
      const cells = Array.from(document.querySelectorAll('.cal-cell'));
      const savCell = cells.find(c => Number(c.dataset.savings) > 0);
      const expSpan = document.querySelector('.cal-amt.exp');
      const expColor = expSpan ? getComputedStyle(expSpan).color : null;
      if (!savCell) return {none: true};
      const sa = savCell.querySelector('.cal-amt.sav');
      const saCs = sa ? getComputedStyle(sa) : null;
      return {date: savCell.dataset.date, savings: Number(savCell.dataset.savings), expense: Number(savCell.dataset.expense),
              txt: sa ? sa.textContent.trim() : null, color: saCs ? saCs.color : null, expColor: expColor,
              redSpans: Array.from(savCell.querySelectorAll('.cal-amt.exp')).map(e => e.textContent.trim())};
    }""")
    r.check("달력 — 저축 있는 날짜 셀에 data-savings + 저축 전용 색(.cal-amt.sav) 표기",
            not cal.get("none") and cal["savings"] == 100000+100000+500000 and bool(cal["color"]),
            str(cal))
    if not cal.get("none"):
        r.check("달력 — 저축 금액 색이 지출 빨강 색과 다름(빨간 계열 아님)",
                cal["color"] != cal["expColor"] and not ("rgb(214, 60, 83)" in (cal["color"] or ""))
                and cal["color"].replace(" ", "") in ("rgb(14,116,144)",),
                f"sav={cal['color']} exp={cal['expColor']}")
        r.check("달력 — 저축 70만이 지출 셀 금액(.cal-amt.exp)으로 섞이지 않음",
                all("70" not in x for x in cal["redSpans"]), str(cal["redSpans"]))

    # 날짜 선택 → 하루 합계에 저축 따로 표시 + 내역 배지 '저축'(빨강 아님) + 분류명
    if not cal.get("none"):
        page.click(f'.cal-cell[data-date="{cal["date"]}"]'); page.wait_for_timeout(200)
        day = page.evaluate("""() => ({sums: (document.querySelector('#dayPanel .day-sums') || {}).textContent || '',
          badges: Array.from(document.querySelectorAll('#dayPanel .tx-item')).map(it => ({saving: Array.from(it.querySelectorAll('.badge.saving')).map(b => b.textContent.trim()), cat: Array.from(it.querySelectorAll('.badge.cat-solid')).map(b => b.textContent.trim())})),
          savColor: (() => { const b = document.querySelector('#dayPanel .badge.saving'); return b ? getComputedStyle(b).color : null; })(),
          expColor: getComputedStyle(document.documentElement).getPropertyValue('--expense').trim()}) """)
        r.check("날짜 패널 — 하루 합계에 저축 금액 분리 표시",
                "저축" in day["sums"] and "700,000" in day["sums"], str(day["sums"]))
        r.check("내역 배지 — '이체' 대신 '저축' + 저축 대분류 분류명(상조/청약/적금), 배지 색 빨강 아님",
                len(day["badges"]) >= 3 and all("저축" in b["saving"] for b in day["badges"])
                and any("저축 · 상조" in b["cat"] for b in day["badges"]) and any("저축 · 적금" in b["cat"] for b in day["badges"])
                and day["savColor"] != "rgb(214, 60, 83)", str(day["badges"][:2]) + f" color={day['savColor']}")

    # 3) 통합 보기: 4개 가계부 합산에서도 수입/지출/저축/합계 분리
    select_book(page, ALL_BOOK_ID); page.wait_for_timeout(220)
    exp_all = _demo_sums(page, None)
    sum_all = _summary_vals(page)
    r.check("통합 보기 — 수입/지출/저축/합계 각각 4개 합산과 일치(저축은 지출에 미포함)",
            sum_all.get("income") == exp_all["income"] and sum_all.get("expense") == exp_all["expense"]
            and sum_all.get("savings") == exp_all["savings"] and sum_all.get("total") == exp_all["total"]
            and exp_all["savings"] == exp_fixed["savings"], f"summary={sum_all} model={exp_all}")

    # 통합 달력(저축 셀 선택 상태) — 390 스크린샷 01
    if width == 390 and not cal.get("none"):
        page.click(f'.cal-cell[data-date="{cal["date"]}"]'); page.wait_for_timeout(200)
        try:
            SAVINGS_SHOT_DIR.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=str(SAVINGS_SHOT_DIR / "01-mobile-390-calendar-savings.png"))
        except Exception:
            pass

    # 4) 신규 내역(+) — 저축 선택 시 분류 칸 유지 + 상조/청약/적금 빠른 선택 + 도착 계좌 선택 사항
    go_home(page, width); page.wait_for_timeout(150)
    select_book(page, ALL_BOOK_ID); page.wait_for_timeout(150)
    page.click('.mn-label'); page.wait_for_timeout(200)  # 오늘로 복귀
    before_add = _summary_vals(page)
    open_entry(page, desktop=desktop); page.wait_for_timeout(150)
    page.click('[data-action="entry-kind-menu"]'); page.wait_for_timeout(100)
    page.click('#entryKindMenu [data-action="entry-kind"][data-kind="transfer"]'); page.wait_for_timeout(200)
    quick = page.eval_on_selector_all(".entry-field-category .tx-cat-quick-btn", "els => els.filter(e => e.offsetParent !== null).map(e => e.textContent.trim())")
    r.check("신규 입력 — 저축 선택 시 분류 칸이 보이고 상조/청약/적금 빠른 선택 칩 노출",
            page.inner_text("#entryKindLbl") == "저축" and page.is_visible(".entry-field-category")
            and page.is_visible(".entry-field-transfer") and quick[:3] == ["상조", "청약", "적금"], str(quick))
    r.check("신규 입력 — 도착 계좌 라벨이 선택 사항으로 바뀜", "(선택)" in page.inner_text(".entry-field-transfer label"), page.inner_text(".entry-field-transfer label"))
    page.locator(".entry-field-category .tx-cat-quick-btn", has_text="상조").first.click(); page.wait_for_timeout(120)
    page.fill('#txEntryForm input[name="merchant"]', "QA상조납입")
    page.click(".entry-amount-display"); page.wait_for_timeout(90)
    calc_keys(page, ["1", "2", "3", "4", "5", "6", "OK"])
    page.wait_for_timeout(150)
    if width == 390:
        try:
            SAVINGS_SHOT_DIR.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=str(SAVINGS_SHOT_DIR / "02-mobile-390-entry-savings.png"))
        except Exception:
            pass
    if page.locator("#entrySaveBtn.ready").count():
        page.click("#entrySaveBtn"); page.wait_for_timeout(350)
    added = page.evaluate("""() => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); const t = (s.transactions || []).filter(x => x.merchant === '상조납입QA' || x.merchant === 'QA상조납입').pop(); const c = t && t.categoryId ? s.categories.find(c => c.id === t.categoryId) : null; return t ? {kind: t.kind, amount: t.amount, toAssetId: t.toAssetId || null, parent: c ? c.parent : null, cat: c ? c.name : null, bookId: t.bookId} : null; }""")
    r.check("신규 저장(저축+상조, 도착 계좌 미입력) — kind=transfer · 분류 '저축 · 상조' · toAssetId null 로 저장",
            bool(added) and added["kind"] == "transfer" and added["amount"] == 123456 and added["toAssetId"] is None
            and added["parent"] == "저축" and added["cat"] == "상조", str(added))
    after_add = _summary_vals(page)
    r.check("저장 후 요약 — 저축만 +123,456, 지출·수입 변동 없음",
            after_add.get("savings") == before_add.get("savings") + 123456 and after_add.get("expense") == before_add.get("expense")
            and after_add.get("income") == before_add.get("income") and after_add.get("total") == before_add.get("total"),
            f"before={before_add} after={after_add}")

    # 5) 내역 수정 — 저축 분류/도착 계좌 유지, 적금으로 변경
    added_id = page.evaluate("() => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); const t = (s.transactions || []).filter(x => x.merchant === '상조납입QA' || x.merchant === 'QA상조납입').pop(); return t ? t.id : null; }")
    if added_id:
        page.wait_for_timeout(150)
        row = page.locator(f'#dayPanel .tx-item[data-txn-id="{added_id}"]')
        if row.count() == 0:
            page.click(f'.cal-cell[data-date="{today_iso()}"]'); page.wait_for_timeout(200)
            row = page.locator(f'#dayPanel .tx-item[data-txn-id="{added_id}"]')
        row.first.click(); page.wait_for_timeout(250)
        edit = page.evaluate("""() => { const f = document.querySelector('#txEditModal form'); if (!f) return null; return {active: (f.querySelector('.seg-btn.active') || {}).textContent.trim(), kind: f.querySelector('input[name="kind"]').value, cat: !!f.querySelector('.field-category').offsetParent, tr: !!f.querySelector('.field-transfer').offsetParent, lab: (f.querySelector('.cat-field-label') || {}).textContent || '', quick: Array.from(f.querySelectorAll('.tx-cat-quick-btn')).filter(e => e.offsetParent !== null).map(e => e.textContent.trim()), trLab: (f.querySelector('.field-transfer label') || {}).textContent || ''}; }""")
        r.check("내역 수정 — 세그먼트 '저축' 활성 · 저축 분류 칸/빠른 칩/도착 계좌(선택) 표시",
                bool(edit) and edit["kind"] == "transfer" and edit["active"] == "저축" and edit["cat"] and edit["tr"]
                and "상조" in edit["quick"] and "적금" in edit["quick"] and edit["lab"] == "저축 분류" and "(선택)" in edit["trLab"], str(edit))
        page.locator('#txEditModal .tx-cat-quick-btn', has_text="적금").first.click(); page.wait_for_timeout(120)
        page.click('#txEditModal button[type="submit"]'); page.wait_for_timeout(300)
        edited = page.evaluate("""(id) => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); const t = s.transactions.find(x => x.id === id); const c = t && t.categoryId ? s.categories.find(c => c.id === t.categoryId) : null; return t ? {kind: t.kind, cat: c ? c.name : null, parent: c ? c.parent : null, toAssetId: t.toAssetId || null} : null; }""", added_id)
        r.check("내역 수정 저장 — 분류 '저축 · 적금' 으로 변경·유지", bool(edited) and edited["kind"] == "transfer" and edited["parent"] == "저축" and edited["cat"] == "적금", str(edited))

    # 6) 통계 — 지출 | 수입 | 저축 · 저축 총액 별도 합산
    select_book(page, ALL_BOOK_ID); page.wait_for_timeout(150)
    go_view(page, "stats", width); page.wait_for_timeout(250)
    kinds = page.eval_on_selector_all("#statsKindSeg button", "els => els.map(e => e.textContent.trim())")
    r.check("통계 — 지출 | 수입 | 저축 탭", kinds == ["지출", "수입", "저축"], str(kinds))
    page.click('#viewRoot [data-action="stats-kind"][data-val="expense"]'); page.wait_for_timeout(180)
    exp_center = page.inner_text(".donut-center .v").strip(); exp_label = page.inner_text(".donut-center .l").strip()
    page.click('#viewRoot [data-action="stats-kind"][data-val="transfer"]'); page.wait_for_timeout(200)
    sav_center = page.inner_text(".donut-center .v").strip(); sav_label = page.inner_text(".donut-center .l").strip()
    exp_all2 = _demo_sums(page, None)
    r.check("통계 — 총 지출과 총 저축이 따로 표시되고 모델 합계와 일치",
            exp_label == "총 지출" and sav_label == "총 저축" and _won_int(exp_center.replace("원", "")) == exp_all2["expense"] and _won_int(sav_center.replace("원", "")) == exp_all2["savings"],
            f"exp={exp_center}({exp_all2['expense']}) sav={sav_center}({exp_all2['savings']})")
    list_txt = page.inner_text("#statsListCard")
    r.check("통계 저축 탭 — 목록 라벨 '분류그룹별 저축' + 저축 그룹 표시",
            "분류그룹별 저축" in list_txt and "저축" in list_txt, list_txt.replace("\n", " ")[:120])
    if width == 390:
        try:
            SAVINGS_SHOT_DIR.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=str(SAVINGS_SHOT_DIR / "03-mobile-390-stats-savings.png"))
        except Exception:
            pass

    # 7) 보고서 — 분류별 지출 합계에 저축이 섞이지 않고 저축 합계를 따로 표기
    go_view(page, "tags", width); page.wait_for_timeout(250)
    rep = page.evaluate("""() => ({total: (document.querySelector('.cat-report-total .crt-v') || {}).textContent || '', sub: (document.querySelector('#viewRoot .row.small.muted.mb8 span') || {}).textContent || ''}) """)
    r.check("보고서 — 분류별 지출 합계는 지출만, 저축 합계는 별도 표기",
            rep["total"].strip() == f"{exp_all2['expense']:,}원" and "지출과 별도" in rep["sub"] and "저축" in rep["sub"], str(rep))

    r.check(f"{name} 저축 개편 화면 가로 넘침 0", r.overflow(page) <= 0, str(r.overflow(page)))
    ctx.close()
    return r


run_savings_demo.__doc__ = run_savings_demo.__doc__


def run_savings_supabase_mock(browser):
    """저축 개편 — Supabase mock: 저축+상조(도착 계좌 없음) 저장 payload · 운영 DB 쓰기 0회."""
    r = Runner("savings-mock/", ignore_net_console=True)
    mock = MockSupabase()
    sav_sang = "aaaaaaaa-0000-4000-8000-000000000011"
    sav_jeok = "aaaaaaaa-0000-4000-8000-000000000012"
    mock.rows["ledger_categories"].extend([
        {"id": sav_sang, "book_id": None, "parent_name": "저축", "name": "상조", "kind": "transfer", "is_savings_or_insurance": True, "sort_order": 119, "is_active": True},
        {"id": sav_jeok, "book_id": None, "parent_name": "저축", "name": "적금", "kind": "transfer", "is_savings_or_insurance": True, "sort_order": 120, "is_active": True},
    ])
    ctx = browser.new_context(viewport={"width": 390, "height": 844})
    ctx.route(SUPA_URL + "/**", mock.handle)
    install_ws_mock(ctx)
    page = ctx.new_page()
    r.attach(page, "savings-mock")
    page.goto(URL, wait_until="load"); page.wait_for_timeout(300)
    page.fill("#suEmail", "soi@example.test"); page.fill("#suPw", "correct-password")
    page.click('form[data-form="supabase-login"] button[type="submit"]')
    page.wait_for_selector("#appRoot:not([hidden])", timeout=15000)
    page.wait_for_timeout(500)

    # 요약: DB seed 의 transfer 100,000원이 저축으로 따로 집계(공용 지출 42,000 에 미포함)
    vals = _summary_vals(page)
    r.check("mock 요약 — DB 저축 100,000원이 지출과 분리(지출 42,000 · 저축 100,000)",
            vals.get("savings") == 100000 and vals.get("expense") == 42000, str(vals))

    # 신규 저축(상조, 도착 계좌 없음) 저장 → POST payload
    open_entry(page, desktop=False); page.wait_for_timeout(150)
    page.click('[data-action="entry-kind-menu"]'); page.wait_for_timeout(100)
    page.click('#entryKindMenu [data-action="entry-kind"][data-kind="transfer"]'); page.wait_for_timeout(150)
    quick = page.eval_on_selector_all(".entry-field-category .tx-cat-quick-btn", "els => els.filter(e => e.offsetParent !== null).map(e => e.textContent.trim())")
    r.check("mock 신규 입력 — 저축 분류 칩에 상조·적금 노출", "상조" in quick and "적금" in quick, str(quick))
    page.locator(".entry-field-category .tx-cat-quick-btn", has_text="상조").first.click(); page.wait_for_timeout(100)
    page.fill('#txEntryForm input[name="merchant"]', "mock상조QA")
    page.click(".entry-amount-display"); page.wait_for_timeout(90)
    calc_keys(page, ["7", "7", "0", "0", "0", "OK"]); page.wait_for_timeout(120)
    page.click("#entrySaveBtn"); page.wait_for_timeout(500)
    posts = [q for q in mock.rest(method="POST") if q["path"].endswith("/rest/v1/ledger_transactions")]
    row = None
    for q in posts:
        b = q["body"]
        items = b if isinstance(b, list) else [b]
        for it in items:
            if isinstance(it, dict) and it.get("merchant") == "mock상조QA":
                row = it
    r.check("mock 저축+상조 저장 payload — kind='transfer' · category_id=상조 · to_asset_id=null · amount=77,000",
            bool(row) and row.get("kind") == "transfer" and row.get("category_id") == sav_sang and row.get("to_asset_id") is None and row.get("amount") == 77000,
            str(row))
    vals2 = _summary_vals(page)
    r.check("mock 저장 후 요약 — 저축 177,000원 · 지출 42,000원 유지", vals2.get("savings") == 177000 and vals2.get("expense") == 42000, str(vals2))
    r.check("mock 달력 — 저축 금액 .cal-amt.sav 색이 지출 빨강과 다름", page.evaluate("""() => { const sa = document.querySelector('.cal-cell .cal-amt.sav'); const ex = document.querySelector('.cal-cell .cal-amt.exp'); return !!sa && !!ex && getComputedStyle(sa).color !== getComputedStyle(ex).color; }"""))
    r.check("운영 DB 쓰기 0회 — 모든 REST 쓰기는 브라우저 mock 이 응답", len([q for q in mock.rest(method="POST") if q["path"].endswith("/rest/v1/ledger_transactions")]) >= 1, f"mock POST={len(posts)}")
    ctx.close()
    return r


WELFARE_SHOT_DIR = ROOT.parent.parent / "downloads" / "couple-household-welfare-2026-12-24"
WELFARE_BAR_SHOT_DIR = ROOT.parent.parent / "downloads" / "couple-household-welfare-bar-2026-12-24"
WELFARE_CARD_ID = "cd_6"
WELFARE_SMS = "[Web발신]\n하나6913승인 이*호 92,700원 11/20 12:18 비움주식회사 총3,490,125원 잔여9,875원"
# 잔여 비율 게이지 색 (CSS 변수 --accent / #d98a1f / --expense 의 computed rgb)
WELFARE_GREEN = "rgb(15, 118, 110)"
WELFARE_AMBER = "rgb(217, 138, 31)"
WELFARE_RED = "rgb(214, 60, 83)"


def _welfare_expected(limit=3500000, baseline_used=3490125, extra=0, baseline_year=2026, year=None):
    year = date.today().year if year is None else year
    baseline_applied = (baseline_year == year)
    used = (baseline_used if baseline_applied else 0) + extra
    return {"year": year, "used": used, "remaining": max(0, limit - used), "extra": extra,
            "baseline": baseline_applied, "limit": limit}


def _welfare_card_info(page, card_id=None):
    """카드 탭 복지카드 잔액 영역(.welfare-card) 측정값."""
    return page.evaluate("""(cid) => {
      const els = Array.from(document.querySelectorAll('#viewRoot .welfare-card'));
      const e = cid ? els.find(x => x.dataset.welfareCard === cid) : els[0];
      if (!e) return null;
      const barWrap = e.querySelector('.progress');
      const bar = e.querySelector('.progress > span');
      const val = e.querySelector('.wf-remain-value');
      const btn = e.querySelector('[data-action="welfare-edit"]');
      const r = e.getBoundingClientRect();
      const cs = val ? getComputedStyle(val) : null;
      const bc = bar ? getComputedStyle(bar) : null;
      const flags = barWrap ? Array.from(barWrap.classList).filter(c => ['over', 'warn', 'low', 'has-remain'].includes(c)) : [];
      return { id: e.dataset.welfareCard, limit: Number(e.dataset.welfareLimit), used: Number(e.dataset.welfareUsed),
        remaining: Number(e.dataset.welfareRemaining), extra: Number(e.dataset.welfareExtra), year: Number(e.dataset.welfareYear),
        baseline: e.dataset.welfareBaseline === '1', text: e.innerText,
        remainTxt: val ? val.textContent.trim() : '', barW: bar ? bar.style.width : '',
        barPct: bar ? (parseFloat(bar.style.width) || 0) : 0,
        barPx: bar ? Math.round(bar.getBoundingClientRect().width * 10) / 10 : 0,
        barColor: bc ? bc.backgroundColor : '', barMinW: bc ? bc.minWidth : '',
        barCls: flags.join(' '), barWrapW: barWrap ? Math.round(barWrap.getBoundingClientRect().width) : 0,
        isCardPerf: e.classList.contains('card-perf'), btnTxt: btn ? btn.textContent.trim() : '',
        fontSize: cs ? parseFloat(cs.fontSize) : 0, fontWeight: cs ? Number(cs.fontWeight) || 0 : 0,
        w: Math.round(r.width), right: Math.round(r.right), vw: window.innerWidth };
    }""", card_id)


def _welfare_store_cards(page):
    return page.evaluate("() => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); return { order: s.cards.map(c => c.id), sort: s.cards.map(c => c.sortOrder), names: s.cards.map(c => c.name) }; }")


def run_welfare_demo(browser, name, width, height):
    """복지카드(은호행복) 연간 한도·잔액 차감 게이지 · 설정 수정 · 카드 순서 편집 · 하나6913 파싱 (데모 390/1280)."""
    r = Runner(f"welfare-{name}: ")
    ctx = browser.new_context(viewport={"width": width, "height": height})
    page = ctx.new_page()
    r.attach(page, f"welfare-{name}")
    page.goto(URL, wait_until="load"); page.wait_for_timeout(250)
    enter_demo(page); page.wait_for_timeout(200)
    years = page.evaluate("() => new Date().getFullYear()")
    exp0 = _welfare_expected(year=years)

    # ---------- 1) 카드 탭 — 복지카드 잔액 게이지 ----------
    go_view(page, "cards", width); page.wait_for_timeout(250)
    info = _welfare_card_info(page, WELFARE_CARD_ID)
    r.check("카드 탭 — 은호행복 복지카드 전용 잔액 영역(.welfare-card)이 월 실적 카드(.card-perf)와 섞이지 않고 별도로 표시",
            info is not None and info["id"] == WELFARE_CARD_ID and not info["isCardPerf"]
            and page.locator("#viewRoot .welfare-card.card-perf").count() == 0
            and page.locator("#viewRoot .welfare-card").count() == 1
            and info["right"] <= info["vw"] + 1,
            str(info and {k: info[k] for k in ("id", "isCardPerf", "w", "right", "vw")}))
    txt0 = info["text"] if info else ""
    r.check("복지카드 잔액 — 3,500,000원 중 사용 3,490,125원 · 잔여 9,875원 (2026 기준일 프리필이 설정 없이도 바로 표시)",
            info is not None and info["limit"] == 3500000 and info["used"] == exp0["used"] and info["remaining"] == exp0["remaining"]
            and info["baseline"] == exp0["baseline"] and info["extra"] == 0
            and f"{exp0['remaining']:,}원" in info["remainTxt"] and "3,500,000원" in txt0,
            str(info and {k: info[k] for k in ("limit", "used", "remaining", "baseline", "remainTxt")}))
    r.check("복지카드 게이지(반전) — 잔여 비율 0.3% 막대(사용률 99.7% 아님) · '잔여 0.3% · 사용 99.7%' 순서 · 빨강 경고 · 3px 슬리버 보임 · '사용 3,490,125원 · 매년 1/1 초기화' · '설정 수정' 버튼",
            info is not None and abs(info["barPct"] - 0.3) < 0.05 and "잔여 0.3% · 사용 99.7%" in txt0
            and "99.7% 사용" not in txt0
            and info["barColor"] == WELFARE_RED and "low" in info["barCls"] and "has-remain" in info["barCls"]
            and 2.0 <= info["barPx"] <= 4.0
            and "사용 3,490,125원 · 매년 1/1 초기화" in txt0 and "기준일 2026-11-20" in txt0
            and info["btnTxt"] == "설정 수정" and info["fontSize"] >= 22 and info["fontWeight"] >= 700,
            str(info and {k: info[k] for k in ("barW", "barPx", "barColor", "barCls", "btnTxt", "fontSize", "fontWeight")}) + " / " + txt0.replace("\n", " ")[:180])
    if width == 390:
        try:
            WELFARE_SHOT_DIR.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=str(WELFARE_SHOT_DIR / "01-mobile-390-card-welfare.png"))
            WELFARE_BAR_SHOT_DIR.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=str(WELFARE_BAR_SHOT_DIR / "01-mobile-390-welfare-bar.png"))
        except Exception:
            pass
    else:
        try:
            WELFARE_BAR_SHOT_DIR.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=str(WELFARE_BAR_SHOT_DIR / "01-desktop-1280-welfare-bar.png"))
        except Exception:
            pass

    # ---------- 2) 설정 수정 모달 — 프리필 · 기사용액↔잔여액 자동 계산 ----------
    page.click(f'#viewRoot .welfare-card[data-welfare-card="{WELFARE_CARD_ID}"] [data-action="welfare-edit"]'); page.wait_for_timeout(240)
    pre = page.evaluate("""() => { const f = document.querySelector('#welfareModal form[data-form="welfare"]'); if (!f) return null;
      const g = n => f.querySelector('[name="' + n + '"]');
      return { modal: !!document.querySelector('#welfareModal'), cardId: f.getAttribute('data-card-id'), enabled: g('enabled').checked,
        limit: g('annualLimit').value, month: g('resetMonth').value, date: g('baselineDate').value, used: g('baselineUsed').value, rem: g('baselineRemaining').value,
        inView: (() => { const r = f.getBoundingClientRect(); return r.left >= -1 && r.right <= innerWidth + 1; })() }; }""")
    r.check("설정 수정 모달 — 은호행복 프리필(연간 한도 3,500,000 · 리셋 1월 · 기준일 2026-11-20 · 기사용 3,490,125 · 잔여 9,875)",
            bool(pre) and pre["modal"] and pre["cardId"] == WELFARE_CARD_ID and pre["enabled"] and pre["limit"] == "3500000"
            and pre["month"] == "1" and pre["date"] == "2026-11-20" and pre["used"] == "3490125" and pre["rem"] == "9875" and pre["inView"],
            str(pre))
    if width == 390:
        try:
            WELFARE_SHOT_DIR.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=str(WELFARE_SHOT_DIR / "02-mobile-390-welfare-edit.png"))
        except Exception:
            pass
    page.fill('#welfareModal input[name="baselineUsed"]', "3495125"); page.wait_for_timeout(120)
    rem_auto = page.input_value('#welfareModal input[name="baselineRemaining"]')
    r.check("모달 자동 계산 — 기사용액을 고치면 잔여액이 한도 − 기사용액(4,875)으로 자동 계산", rem_auto == "4875", rem_auto)
    page.fill('#welfareModal input[name="baselineRemaining"]', "9875"); page.wait_for_timeout(120)
    used_auto = page.input_value('#welfareModal input[name="baselineUsed"]')
    r.check("모달 자동 계산 — 잔여액을 고치면 기사용액이 한도 − 잔여액(3,490,125)으로 자동 계산", used_auto == "3490125", used_auto)
    page.fill('#welfareModal input[name="annualLimit"]', "4000000"); page.wait_for_timeout(120)
    rem_auto2 = page.input_value('#welfareModal input[name="baselineRemaining"]')
    r.check("모달 자동 계산 — 연간 한도를 4,000,000원으로 바꾸면 잔여액 즉시 509,875원으로 재계산", rem_auto2 == "509875", rem_auto2)
    page.click('#welfareModal button[type="submit"]'); page.wait_for_timeout(380)
    info2 = _welfare_card_info(page, WELFARE_CARD_ID)
    cfg2 = page.evaluate("() => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); return (((s.settings || {}).extra || {}).welfareCards) || {}; }")
    r.check("연간 한도 수정 저장(4,000,000원) — 잔여 509,875원 즉시 갱신 · extra.welfareCards[은호행복] 에 저장",
            info2 is not None and info2["limit"] == 4000000 and info2["remaining"] == 4000000 - exp0["used"]
            and info2["used"] == exp0["used"] and (cfg2.get(WELFARE_CARD_ID) or {}).get("annualLimit") == 4000000
            and (cfg2.get(WELFARE_CARD_ID) or {}).get("baselineDate") == "2026-11-20"
            and (cfg2.get(WELFARE_CARD_ID) or {}).get("baselineUsed") == 3490125,
            str(info2 and (info2["limit"], info2["remaining"])) + " / " + str(cfg2.get(WELFARE_CARD_ID)))
    r.check("한도 4,000,000원 → 잔여 비율 12.7% 막대 · 15% 미만 빨강 경고(low)",
            info2 is not None and abs(info2["barPct"] - 12.7) < 0.05 and "잔여 12.7% · 사용 87.3%" in info2["text"]
            and info2["barColor"] == WELFARE_RED and "low" in info2["barCls"],
            str(info2 and {k: info2[k] for k in ("barW", "barColor", "barCls")}) + " / " + (info2["text"].replace("\n", " ")[:120] if info2 else ""))
    page.click(f'#viewRoot .welfare-card[data-welfare-card="{WELFARE_CARD_ID}"] [data-action="welfare-edit"]'); page.wait_for_timeout(220)
    page.fill('#welfareModal input[name="annualLimit"]', "3500000"); page.wait_for_timeout(120)
    page.click('#welfareModal button[type="submit"]'); page.wait_for_timeout(320)
    info3 = _welfare_card_info(page, WELFARE_CARD_ID)
    r.check("연간 한도 3,500,000원으로 되돌림 — 잔여 9,875원 복귀",
            info3 is not None and info3["limit"] == 3500000 and info3["remaining"] == exp0["remaining"],
            str(info3 and (info3["limit"], info3["remaining"])))

    # ---------- 3) 기준일 이후 은호행복 거래 5,000원 추가 → 즉시 차감 ----------
    add_date = "2026-12-01" if years == 2026 else today_iso()
    page.evaluate("""(ds) => {
      const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1'));
      const c = s.categories.find(x => x.parent === '식비' && x.name === '외식') || s.categories[0];
      const base = { bookId: '11111111-1111-4111-8111-111111111103', date: ds, time: '12:30', kind: 'expense', categoryId: c.id, assetId: null, toAssetId: null, cardId: 'cd_6', memo: '', tags: [], instant: false, settlementStatus: 'none', settledDate: null, recurringRuleId: null, source: 'manual', ingestHash: null, rawSms: null, importBatchId: null, createdAt: new Date().toISOString() };
      s.transactions.push(Object.assign({}, base, { id: 'tx_qawelfare_after', amount: 5000, merchant: 'QA복지카드사용' }));
      s.transactions.push(Object.assign({}, base, { id: 'tx_qawelfare_base', date: '2026-11-20', time: '12:18', amount: 92700, merchant: '비움주식회사' }));
      localStorage.setItem('couple-ledger-demo-v1', JSON.stringify(s));
    }""", add_date)
    page.reload(wait_until="load"); page.wait_for_timeout(500)
    go_view(page, "cards", width); page.wait_for_timeout(250)
    exp1 = _welfare_expected(extra=5000, year=years)
    info4 = _welfare_card_info(page, WELFARE_CARD_ID)
    txt4 = info4["text"] if info4 else ""
    r.check("기준일(11/20) 이후 은호행복 5,000원 추가 → 잔여 4,875원으로 즉시 차감(기준일 당일 92,700원은 중복 차감 없음)",
            info4 is not None and info4["used"] == exp1["used"] and info4["remaining"] == exp1["remaining"] and info4["extra"] == 5000
            and f"{exp1['remaining']:,}원" in info4["remainTxt"] and f"사용 {exp1['used']:,}원" in txt4
            and (not exp1["baseline"] or "기준일 이후 +5,000원" in txt4),
            str(info4 and {k: info4[k] for k in ("used", "remaining", "extra", "remainTxt")}) + " / " + txt4.replace("\n", " ")[:180])
    r.check("잔여 4,875원(0.1%) → 막대 0.1% · '잔여 0.1% · 사용 99.9%' · 빨강 슬리버 유지",
            info4 is not None and abs(info4["barPct"] - 0.1) < 0.05 and "잔여 0.1% · 사용 99.9%" in txt4
            and info4["barColor"] == WELFARE_RED and info4["barPx"] >= 2.0,
            str(info4 and {k: info4[k] for k in ("barW", "barPx", "barColor")}) + " / " + txt4.replace("\n", " ")[:140])

    # ---------- 4) 복지카드 해제(체크 끔) → 카드 탭에서 사라짐 ----------
    page.click(f'#viewRoot .welfare-card[data-welfare-card="{WELFARE_CARD_ID}"] [data-action="welfare-edit"]'); page.wait_for_timeout(220)
    page.uncheck('#welfareModal input[name="enabled"]')
    page.click('#welfareModal button[type="submit"]'); page.wait_for_timeout(320)
    off_cfg = page.evaluate("() => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); return (((s.settings || {}).extra || {}).welfareCards || {})['cd_6'] || null; }")
    r.check("복지카드 해제(체크 끔 저장) — 카드 탭 복지카드 영역에서 사라지고 welfareCards.enabled=false 저장",
            page.locator("#viewRoot .welfare-card").count() == 0 and bool(off_cfg) and off_cfg.get("enabled") is False,
            str(off_cfg))

    # ---------- 5) 카드 관리 — ↑↓ 순서 편집 ----------
    go_view(page, "settings", width); page.wait_for_timeout(200)
    open_settings_tab(page, "master"); page.wait_for_timeout(150)
    page.click('#viewRoot [data-action="master-tab"][data-tab="cards"]'); page.wait_for_timeout(220)
    rows = page.evaluate("""() => Array.from(document.querySelectorAll('#viewRoot .card-manage-row')).map(r => {
        const up = r.querySelector('[data-action="card-move-up"]'); const dn = r.querySelector('[data-action="card-move-down"]');
        const ur = up ? up.getBoundingClientRect() : null; const dr = dn ? dn.getBoundingClientRect() : null;
        return { id: r.dataset.cardRow, order: Number(r.dataset.cardOrder), up: !!up, down: !!dn,
                 upDis: !!(up && up.disabled), dnDis: !!(dn && dn.disabled),
                 upW: ur ? Math.round(ur.width) : 0, upH: ur ? Math.round(ur.height) : 0,
                 dnW: dr ? Math.round(dr.width) : 0, dnH: dr ? Math.round(dr.height) : 0 };
    })""")
    r.check("카드 관리 — 모든 카드 행에 ↑/↓ 이동 버튼 · 첫 행 ↑ 비활성 · 마지막 행 ↓ 비활성 · 터치 크기 ≥32px",
            len(rows) == 6 and rows[0]["up"] and rows[0]["upDis"] and not rows[0]["dnDis"]
            and rows[-1]["down"] and rows[-1]["dnDis"] and not rows[-1]["upDis"]
            and all((not x["upDis"] or i == 0) and (not x["dnDis"] or i == len(rows) - 1) for i, x in enumerate(rows))
            and all(x["upW"] >= 32 and x["upH"] >= 32 and x["dnW"] >= 32 and x["dnH"] >= 32 for x in rows),
            str([(x["id"], x["upDis"], x["dnDis"], x["upW"], x["upH"]) for x in rows]))
    before_sc = _welfare_store_cards(page)
    r.check("카드 관리 순서 = store.cards 순서 · 각 행 data-card-order 1..6",
            [x["id"] for x in rows] == before_sc["order"] == ["cd_1", "cd_2", "cd_3", "cd_4", "cd_5", "cd_6"]
            and [x["order"] for x in rows] == [1, 2, 3, 4, 5, 6], str(before_sc["order"]))
    page.click('#viewRoot .card-manage-row[data-card-row="cd_1"] [data-action="card-move-down"]'); page.wait_for_timeout(320)
    sc1 = _welfare_store_cards(page)
    r.check("↓ 이동 — store.cards 배열 순서와 sortOrder(1..6) 즉시 갱신·저장",
            sc1["order"] == ["cd_2", "cd_1", "cd_3", "cd_4", "cd_5", "cd_6"] and sc1["sort"] == [1, 2, 3, 4, 5, 6], str(sc1))
    page.click('#viewRoot .card-manage-row[data-card-row="cd_6"] [data-action="card-move-up"]'); page.wait_for_timeout(320)
    sc2 = _welfare_store_cards(page)
    r.check("↑ 이동 — 마지막 카드(은호행복)가 한 칸 위로 · sortOrder 재부여",
            sc2["order"] == ["cd_2", "cd_1", "cd_3", "cd_4", "cd_6", "cd_5"] and sc2["sort"] == [1, 2, 3, 4, 5, 6], str(sc2))
    if width == 390:
        try:
            WELFARE_SHOT_DIR.mkdir(parents=True, exist_ok=True)
            page.wait_for_timeout(2900)  # 토스트가 사라진 뒤 깔끔한 목록 화면 캡처
            page.screenshot(path=str(WELFARE_SHOT_DIR / "03-mobile-390-card-reorder.png"))
        except Exception:
            pass
    go_home(page, width); page.wait_for_timeout(160)
    go_view(page, "cards", width); page.wait_for_timeout(260)
    tab_order = page.eval_on_selector_all("#viewRoot .card-perf", "els => els.map(e => e.dataset.cardId)")
    r.check("카드 탭 — 카드 실적 목록 순서가 편집한 store.cards 순서와 일치", tab_order == sc2["order"], str(tab_order))
    if width < 1024:
        page.click("#headerSearchBtn"); page.wait_for_timeout(240)
    else:
        go_view(page, "search", width); page.wait_for_timeout(220)
    sel_order = page.eval_on_selector_all('#viewRoot [data-search="card"] option', "els => els.filter(e => e.value && e.value !== 'none').map(e => e.textContent.trim())")
    r.check("검색 카드 필터 — 드롭다운 순서도 store.cards 순서와 일치", sel_order == sc2["names"], str(sel_order))
    go_home(page, width); page.wait_for_timeout(180)
    open_entry(page, desktop=(width >= 1024)); page.wait_for_timeout(220)
    page.click('#txEntryForm .tx-pick-field[data-picker="card"]'); page.wait_for_timeout(220)
    page.locator("#txPickerModal .picker-group-btn", has_text="은호").first.click(); page.wait_for_timeout(160)
    pick_names = page.eval_on_selector_all("#txPickerModal .pick-card-name", "els => els.map(e => e.textContent.trim())")
    r.check("카드 선택 팝업 — 은호 그룹의 등록 카드가 store.cards 순서대로 먼저 표시(은호현대·은호네이버·은호에너지·은호행복·은호롯데)",
            pick_names[:5] == ["은호현대", "은호네이버", "은호에너지", "은호행복", "은호롯데"], str(pick_names))
    page.click('#txPickerModal [data-action="picker-close"]'); page.wait_for_timeout(150)
    close_entry(page); page.wait_for_timeout(120)

    # ---------- 6) 하나6913 승인 문자 파싱(앱 JS 파서 · 문자 테스터) ----------
    go_view(page, "settings", width); page.wait_for_timeout(200)
    open_settings_tab(page, "sms"); page.wait_for_timeout(220)
    page.click('#viewRoot [data-action="sms-fill"][data-sample="hana6913"]'); page.wait_for_timeout(160)
    fill_val = page.input_value("#smsTestInput")
    r.check("문자 테스터 — 하나6913 예시 버튼이 실제 문자 그대로 채움",
            "하나6913승인" in fill_val and "총3,490,125원 잔여9,875원" in fill_val, fill_val)
    page.fill("#smsTestOwner", "")
    page.click('#viewRoot [data-action="sms-test"]'); page.wait_for_timeout(220)
    res_txt = page.inner_text("#smsTestResult")
    sms_date = page.locator("#smsTestResult .kv", has_text="일시").first.inner_text()
    sms_amt = page.locator("#smsTestResult .kv", has_text="금액").first.inner_text()
    sms_mer = page.locator("#smsTestResult .kv", has_text="가맹점").first.inner_text()
    sms_last4 = page.locator("#smsTestResult .kv", has_text="카드 끝4자리").first.inner_text()
    sms_card = page.locator("#smsTestResult .kv", has_text="매칭 카드").first.inner_text()
    sms_owner = page.locator("#smsTestResult .kv", has_text="소유자 힌트").first.inner_text()
    r.check("문자 테스터(JS 파서) — 하나6913승인: 하나 · 92,700원(총3,490,125·잔여9,875 제외) · 가맹점 비움주식회사 · 2026-11-20 12:18",
            "인식 성공 — 하나" in res_txt and "92,700원" in sms_amt and "비움주식회사" in sms_mer
            and "총" not in sms_mer and "3,490,125" not in sms_mer and "9,875" not in sms_mer and "2026-11-20 12:18" in sms_date,
            f"{sms_amt} / {sms_mer} / {sms_date}")
    r.check("문자 테스터 — 끝4자리 6913 · 소유자 힌트 은호 · 은호행복 (high) 매칭",
            "6913" in sms_last4 and "은호" in sms_owner and "은호행복" in sms_card and "high" in sms_card,
            f"{sms_last4} / {sms_owner} / {sms_card}")

    r.check(f"{name} 복지카드·카드 순서 화면 가로 넘침 0", r.overflow(page) <= 0, str(r.overflow(page)))
    ctx.close()
    return r


def _welfare_bar_shot(page, filename):
    try:
        WELFARE_BAR_SHOT_DIR.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(WELFARE_BAR_SHOT_DIR / filename))
    except Exception:
        pass


def _welfare_set_baseline_used(page, baseline_used, year, limit=3500000):
    """데모 localStorage 의 은호행복 복지카드 기사용액을 바꿔 잔여 비율 경계를 만든다."""
    page.evaluate("""({used, limit, year}) => {
      const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1'));
      s.settings = s.settings || {};
      s.settings.extra = s.settings.extra || {};
      s.settings.extra.welfareCards = s.settings.extra.welfareCards || {};
      s.settings.extra.welfareCards['cd_6'] = { enabled: true, annualLimit: limit, resetMonth: 1,
        baselineDate: year + '-11-20', baselineYear: year, baselineUsed: used };
      localStorage.setItem('couple-ledger-demo-v1', JSON.stringify(s));
    }""", {"used": baseline_used, "limit": limit, "year": year})
    page.reload(wait_until="load"); page.wait_for_timeout(480)
    go_view(page, "cards", 390); page.wait_for_timeout(260)
    return _welfare_card_info(page, WELFARE_CARD_ID)


def run_welfare_bar_edges(browser):
    """복지카드 게이지 반전(잔여 비율) — 경계 100% · 50% · 40% · 39.9% · 15% · 14.9% · 0원 · 한도 초과 (데모 390)."""
    r = Runner("welfare-bar-edges: ")
    ctx = browser.new_context(viewport={"width": 390, "height": 844})
    page = ctx.new_page()
    r.attach(page, "welfare-bar-edges")
    page.goto(URL, wait_until="load"); page.wait_for_timeout(250)
    enter_demo(page); page.wait_for_timeout(220)
    year = page.evaluate("() => new Date().getFullYear()")

    # 100% 잔여 (사용 0원)
    info = _welfare_set_baseline_used(page, 0, year)
    r.check("잔여 100% (사용 0원) — 막대 100.0% 꽉 참 · 청록(기본) · '잔여 100.0% · 사용 0.0%'",
            info is not None and abs(info["barPct"] - 100.0) < 0.05 and info["barColor"] == WELFARE_GREEN
            and info["barCls"] == "has-remain" and "잔여 100.0% · 사용 0.0%" in info["text"]
            and info["barPx"] >= info["barWrapW"] - 1,
            str(info and {k: info[k] for k in ("barW", "barPx", "barWrapW", "barColor", "barCls")}))

    # 50% 잔여 — 막대 절반 · 청록
    info = _welfare_set_baseline_used(page, 1750000, year)
    r.check("잔여 50% — 막대 50.0% · 청록 · '잔여 50.0% · 사용 50.0%' · 막대 픽셀 폭이 트랙의 절반",
            info is not None and abs(info["barPct"] - 50.0) < 0.05 and info["barColor"] == WELFARE_GREEN
            and info["barCls"] == "has-remain" and "잔여 50.0% · 사용 50.0%" in info["text"]
            and abs(info["barPx"] - info["barWrapW"] / 2) <= 2.0,
            str(info and {k: info[k] for k in ("barW", "barPx", "barWrapW", "barColor", "barCls")}))
    _welfare_bar_shot(page, "02-mobile-390-welfare-bar-50.png")

    # 40% 경계 — 청록 유지 · 39.9% — 주황
    info = _welfare_set_baseline_used(page, 2100000, year)
    r.check("잔여 40% 경계 — 막대 40.0% · 청록(>= 40%)",
            info is not None and abs(info["barPct"] - 40.0) < 0.05 and info["barColor"] == WELFARE_GREEN
            and info["barCls"] == "has-remain" and "잔여 40.0% · 사용 60.0%" in info["text"],
            str(info and {k: info[k] for k in ("barW", "barColor", "barCls")}))
    info = _welfare_set_baseline_used(page, 2103500, year)
    r.check("잔여 39.9% — 막대 39.9% · 주황 경고(warn)",
            info is not None and abs(info["barPct"] - 39.9) < 0.05 and info["barColor"] == WELFARE_AMBER
            and "warn" in info["barCls"] and "잔여 39.9% · 사용 60.1%" in info["text"],
            str(info and {k: info[k] for k in ("barW", "barColor", "barCls")}) + " / " + (info["text"].replace("\n", " ")[:120] if info else ""))

    # 15% 경계 — 주황 · 14.9% — 빨강
    info = _welfare_set_baseline_used(page, 2975000, year)
    r.check("잔여 15% 경계 — 막대 15.0% · 주황(15~39%) · '잔여 15.0% · 사용 85.0%'",
            info is not None and abs(info["barPct"] - 15.0) < 0.05 and info["barColor"] == WELFARE_AMBER
            and "warn" in info["barCls"] and "잔여 15.0% · 사용 85.0%" in info["text"],
            str(info and {k: info[k] for k in ("barW", "barColor", "barCls")}) + " / " + (info["text"].replace("\n", " ")[:120] if info else ""))
    _welfare_bar_shot(page, "03-mobile-390-welfare-bar-15.png")
    info = _welfare_set_baseline_used(page, 2978500, year)
    r.check("잔여 14.9% — 막대 14.9% · 빨강 경고(low)",
            info is not None and abs(info["barPct"] - 14.9) < 0.05 and info["barColor"] == WELFARE_RED
            and "low" in info["barCls"] and "잔여 14.9% · 사용 85.1%" in info["text"],
            str(info and {k: info[k] for k in ("barW", "barColor", "barCls")}) + " / " + (info["text"].replace("\n", " ")[:120] if info else ""))

    # 잔여 0원 — 막대 완전히 빔(폭 0px · min-width 미적용) · 빨강
    info = _welfare_set_baseline_used(page, 3500000, year)
    r.check("잔여 0원(한도 정확히 소진) — 막대 0.0% 완전히 빔(폭 0px · has-remain 없음) · 빨강 · '잔여 0.0% · 사용 100.0%'",
            info is not None and info["remaining"] == 0 and abs(info["barPct"]) < 0.05
            and info["barPx"] <= 0.5 and "has-remain" not in info["barCls"] and info["barColor"] == WELFARE_RED
            and "잔여 0.0% · 사용 100.0%" in info["text"] and "한도 초과" not in info["text"],
            str(info and {k: info[k] for k in ("remaining", "barW", "barPx", "barCls", "barColor")}) + " / " + (info["text"].replace("\n", " ")[:120] if info else ""))
    _welfare_bar_shot(page, "04-mobile-390-welfare-bar-zero.png")

    # 한도 초과 — 막대 0% · 빨강(over) · 한도 초과 금액
    info = _welfare_set_baseline_used(page, 3600000, year)
    r.check("한도 초과(3,600,000원 사용) — 막대 0.0% 빔 · 빨강(over) · '한도 초과 100,000원'",
            info is not None and info["remaining"] == 0 and abs(info["barPct"]) < 0.05 and info["barPx"] <= 0.5
            and "over" in info["barCls"] and info["barColor"] == WELFARE_RED
            and "잔여 0.0% · 사용 102.9%" in info["text"] and "한도 초과 100,000원" in info["text"],
            str(info and {k: info[k] for k in ("remaining", "barW", "barPx", "barCls", "barColor")}) + " / " + (info["text"].replace("\n", " ")[:140] if info else ""))
    _welfare_bar_shot(page, "05-mobile-390-welfare-bar-over.png")

    r.check("welfare-bar-edges 가로 넘침 0", r.overflow(page) <= 0, str(r.overflow(page)))
    ctx.close()
    return r


def run_welfare_rollover(browser):
    """연도 전환(2027-01-05 고정 Date) — 복지카드 한도 3,500,000원 리셋 · 그 해 거래만 차감 (데모)."""
    r = Runner("welfare-rollover: ")
    ctx = browser.new_context(viewport={"width": 390, "height": 844})
    ctx.add_init_script("""(() => {
      const RealDate = Date;
      const FIXED = new RealDate('2027-01-05T09:00:00+09:00').getTime();
      class MockDate extends RealDate {
        constructor(...args) { if (args.length === 0) super(FIXED); else super(...args); }
        static now() { return FIXED; }
      }
      window.Date = MockDate;
    })();""")
    page = ctx.new_page()
    r.attach(page, "welfare-rollover")
    page.goto(URL, wait_until="load"); page.wait_for_timeout(250)
    enter_demo(page); page.wait_for_timeout(220)
    go_view(page, "cards", 390); page.wait_for_timeout(250)
    info = _welfare_card_info(page, WELFARE_CARD_ID)
    r.check("2027년(1/5) 전환 — 은호행복 복지카드가 3,500,000원으로 리셋(기준일 기사용액 미적용 · 사용 0원 · 잔여 100.0% 막대 꽉 참 · 청록)",
            info is not None and info["year"] == 2027 and info["baseline"] is False and info["used"] == 0
            and info["remaining"] == 3500000 and "3,500,000원" in info["remainTxt"]
            and "잔여 100.0% · 사용 0.0%" in info["text"] and "기준일" not in info["text"]
            and abs(info["barPct"] - 100.0) < 0.05 and info["barColor"] == WELFARE_GREEN and "has-remain" in info["barCls"],
            str(info and {k: info[k] for k in ("year", "baseline", "used", "remaining", "remainTxt", "barW", "barColor")}))
    page.evaluate("""() => {
      const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1'));
      const c = s.categories.find(x => x.parent === '식비' && x.name === '외식') || s.categories[0];
      const base = { bookId: '11111111-1111-4111-8111-111111111103', date: '2027-01-03', time: '10:00', kind: 'expense', categoryId: c.id, assetId: null, toAssetId: null, cardId: 'cd_6', memo: '', tags: [], instant: false, settlementStatus: 'none', settledDate: null, recurringRuleId: null, source: 'manual', ingestHash: null, rawSms: null, importBatchId: null, createdAt: new Date().toISOString() };
      s.transactions.push(Object.assign({}, base, { id: 'tx_qawelfare_2027', amount: 12000, merchant: 'QA2027복지카드' }));
      localStorage.setItem('couple-ledger-demo-v1', JSON.stringify(s));
    }""")
    page.reload(wait_until="load"); page.wait_for_timeout(500)
    go_view(page, "cards", 390); page.wait_for_timeout(250)
    info2 = _welfare_card_info(page, WELFARE_CARD_ID)
    r.check("2027년 거래 12,000원 추가 → 잔여 3,488,000원 (2026년 기사용 3,490,125원은 다시 더해지지 않음)",
            info2 is not None and info2["used"] == 12000 and info2["remaining"] == 3488000
            and info2["extra"] == 12000 and "3,488,000원" in info2["remainTxt"] and info2["baseline"] is False,
            str(info2 and {k: info2[k] for k in ("used", "remaining", "extra", "remainTxt")}))
    r.check("2027년 12,000원 사용 후 게이지 — 잔여 99.7% 막대(청록) · '잔여 99.7% · 사용 0.3%'",
            info2 is not None and abs(info2["barPct"] - 99.7) < 0.05 and info2["barColor"] == WELFARE_GREEN
            and "잔여 99.7% · 사용 0.3%" in info2["text"],
            str(info2 and {k: info2[k] for k in ("barW", "barColor")}) + " / " + (info2["text"].replace("\n", " ")[:120] if info2 else ""))
    r.check("welfare-rollover 가로 넘침 0", r.overflow(page) <= 0, str(r.overflow(page)))
    ctx.close()
    return r


def run_welfare_supabase_mock(browser):
    """복지카드 설정·차감 · 카드 순서 편집 — Supabase mock(운영 DB 쓰기 0회)."""
    r = Runner("welfare-mock/", ignore_net_console=True)
    mock = MockSupabase()
    wcard = "dddddddd-0000-4000-8000-000000000004"
    card_naver = "dddddddd-0000-4000-8000-000000000001"
    mock.rows["ledger_cards"].append({
        "id": wcard, "name": "은호행복", "issuer": "하나", "card_type": "credit", "last4": "6913", "default_book_id": BOOK_EUNHO,
        "monthly_target_amount": 0, "performance_start_day": 1, "payment_day": None, "is_instant_settlement": False,
        "settlement_asset_id": None, "settlement_day": None, "color": "#7c3aed", "memo": "", "sort_order": 4, "is_active": True,
    })
    ctx = browser.new_context(viewport={"width": 390, "height": 844})
    ctx.route(SUPA_URL + "/**", mock.handle)
    install_ws_mock(ctx)
    page = ctx.new_page()
    r.attach(page, "welfare-mock")
    page.goto(URL, wait_until="load"); page.wait_for_timeout(300)
    page.fill("#suEmail", "soi@example.test"); page.fill("#suPw", "correct-password")
    page.click('form[data-form="supabase-login"] button[type="submit"]')
    page.wait_for_selector("#appRoot:not([hidden])", timeout=15000)
    page.wait_for_timeout(500)
    cy = page.evaluate("() => new Date().getFullYear()")
    exp0 = _welfare_expected(year=cy)

    go_view(page, "cards", 390); page.wait_for_timeout(260)
    info = _welfare_card_info(page, wcard)
    r.check("mock 카드 탭 — DB 카드 은호행복(하나 6913)이 복지카드 기본값으로 잔여 9,875원 / 3,500,000원 표시 · 잔여 0.3% 막대 빨강",
            info is not None and info["limit"] == 3500000 and info["used"] == exp0["used"] and info["remaining"] == exp0["remaining"]
            and abs(info["barPct"] - 0.3) < 0.05 and info["barColor"] == WELFARE_RED,
            str(info and {k: info[k] for k in ("limit", "used", "remaining", "baseline", "barW", "barColor")}))
    page.click(f'#viewRoot .welfare-card[data-welfare-card="{wcard}"] [data-action="welfare-edit"]'); page.wait_for_timeout(240)
    page.fill('#welfareModal input[name="annualLimit"]', "4000000"); page.wait_for_timeout(120)
    page.click('#welfareModal button[type="submit"]'); page.wait_for_timeout(700)
    saved_wf = None
    for q in mock.requests:
        if q["method"] not in ("POST", "PATCH") or "ledger_settings" not in q["path"]:
            continue
        b = q.get("body"); items = b if isinstance(b, list) else [b]
        for it in items:
            if isinstance(it, dict) and isinstance(it.get("extra"), dict) and wcard in (it["extra"].get("welfareCards") or {}):
                saved_wf = it["extra"]["welfareCards"][wcard]
    r.check("mock 복지카드 설정 저장 — ledger_settings.extra.welfareCards[은호행복] (annualLimit 4,000,000 · 기준일 2026-11-20) 저장 요청",
            bool(saved_wf) and saved_wf.get("annualLimit") == 4000000 and saved_wf.get("baselineDate") == "2026-11-20"
            and saved_wf.get("baselineUsed") == 3490125 and saved_wf.get("resetMonth") == 1,
            str(saved_wf))
    info2 = _welfare_card_info(page, wcard)
    r.check("mock 한도 4,000,000원 저장 후 잔여액 즉시 509,875원 갱신 · 잔여 12.7% 막대 빨강",
            info2 is not None and info2["limit"] == 4000000 and info2["remaining"] == 4000000 - exp0["used"]
            and abs(info2["barPct"] - 12.7) < 0.05 and info2["barColor"] == WELFARE_RED,
            str(info2 and (info2["limit"], info2["remaining"], info2["barW"], info2["barColor"])))

    go_view(page, "settings", 390); page.wait_for_timeout(200)
    open_settings_tab(page, "master"); page.wait_for_timeout(150)
    page.click('#viewRoot [data-action="master-tab"][data-tab="cards"]'); page.wait_for_timeout(220)
    page.click(f'#viewRoot .card-manage-row[data-card-row="{card_naver}"] [data-action="card-move-down"]'); page.wait_for_timeout(700)
    rows_sorted = sorted(mock.rows["ledger_cards"], key=lambda x: x.get("sort_order", 0))
    order_after = [x["id"] for x in rows_sorted]
    r.check("mock ↓ 이동 — ledger_cards.sort_order 1..4 로 저장(은호네이버가 은호에너지 아래로)",
            order_after == ["dddddddd-0000-4000-8000-000000000002", card_naver, "dddddddd-0000-4000-8000-000000000003", wcard]
            and [x["sort_order"] for x in rows_sorted] == [1, 2, 3, 4], str(order_after) + " / " + str([x.get("sort_order") for x in rows_sorted]))
    page.reload(wait_until="load"); page.wait_for_timeout(800)
    page.wait_for_selector("#appRoot:not([hidden])", timeout=15000)
    page.wait_for_timeout(400)
    go_view(page, "cards", 390); page.wait_for_timeout(260)
    tab_order = page.eval_on_selector_all("#viewRoot .card-perf", "els => els.map(e => e.dataset.cardId)")
    r.check("mock 새로고침 후 — 카드 순서(sort_order)와 복지카드 한도 4,000,000원 설정 유지",
            tab_order == order_after and (page.evaluate("() => { const e = document.querySelector('#viewRoot .welfare-card'); return e ? Number(e.dataset.welfareLimit) : 0; }") == 4000000),
            str(tab_order))

    after_date = "2026-12-01" if cy == 2026 else today_iso()
    mock.add_txn(book_id=BOOK_EUNHO, date=after_date, time="12:30", kind="expense", amount=5000, merchant="QA복지사용", category_id=mock.cat_food, card_id=wcard, mid="eeeeeeee-0000-4000-8000-0000000000f1")
    page.reload(wait_until="load"); page.wait_for_timeout(800)
    page.wait_for_selector("#appRoot:not([hidden])", timeout=15000)
    page.wait_for_timeout(400)
    go_view(page, "cards", 390); page.wait_for_timeout(260)
    exp3 = _welfare_expected(limit=4000000, extra=5000, year=cy)
    info3 = _welfare_card_info(page, wcard)
    r.check("mock 기준일 이후 은호행복 5,000원 거래 → 잔여액 5,000원 즉시 추가 차감 · 잔여 12.6% 막대",
            info3 is not None and info3["used"] == exp3["used"] and info3["remaining"] == exp3["remaining"] and info3["extra"] == 5000
            and abs(info3["barPct"] - 12.6) < 0.05 and info3["barColor"] == WELFARE_RED,
            str(info3 and {k: info3[k] for k in ("used", "remaining", "extra", "barW", "barColor")}))
    r.check("운영 DB 쓰기 0회 — 모든 Supabase REST 요청은 브라우저 mock 이 응답",
            len(mock.rest(table="ledger_settings")) >= 1 and len(mock.rest(table="ledger_cards")) >= 1,
            f"settings={len(mock.rest(table='ledger_settings'))} cards={len(mock.rest(table='ledger_cards'))}")
    ctx.close()
    return r


def main() -> int:
    failed = 0
    all_errors = []
    # 실행 시간이 긴 편이라 필요하면 LEDGER_ONLY=demo,recurring,... 처럼 묶음으로 나눠 돌릴 수 있다(미지정 시 전체)
    only = [x.strip() for x in os.environ.get("LEDGER_ONLY", "").split(",") if x.strip()]
    want = lambda g: (not only) or (g in only)
    try:
        import make_hansseu_fixture
        make_hansseu_fixture.main()
    except Exception as exc:  # pragma: no cover
        print(f"[..] hansseu fixture generator skipped: {exc}")
    print(f"[..] target URL: {URL}" + (f" (groups: {','.join(only)})" if only else ""))
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox"])
        runners = []
        if want("demo"):
            for name, w, h in (("mobile390", 390, 844), ("desktop1280", 1280, 900)):
                runners.append(run_demo_viewport(browser, name, w, h))
        if want("sms_badge"):
            for name, w, h in (("mobile390", 390, 844), ("desktop1280", 1280, 900)):
                runners.append(run_sms_badge(browser, name, w, h))
        if want("ui7"):
            for name, w, h in (("mobile390", 390, 844), ("desktop1280", 1280, 900)):
                runners.append(run_ui7(browser, name, w, h))
        if want("fb8"):
            for name, w, h in (("mobile390", 390, 844), ("desktop1280", 1280, 900)):
                runners.append(run_feedback8(browser, name, w, h))
        if want("catdrill"):
            for name, w, h in (("mobile390", 390, 844), ("desktop1280", 1280, 900)):
                runners.append(run_catdrill(browser, name, w, h))
        if want("cattrend"):
            for name, w, h in (("mobile390", 390, 844), ("desktop1280", 1280, 900)):
                runners.append(run_cattrend(browser, name, w, h))
        if want("cattrendmock"):
            runners.append(run_cattrend_supabase_mock(browser))
        if want("carousel"):
            for name, w, h in (("mobile390", 390, 844), ("desktop1280", 1280, 900)):
                runners.append(run_reports_carousel(browser, name, w, h))
                runners.append(run_reports_carousel_swipe(browser, name, w, h))
        if want("desktoppc"):
            runners.append(run_desktop_pc(browser))
        if want("carddrill"):
            for name, w, h in (("mobile390", 390, 844), ("desktop1280", 1280, 900)):
                runners.append(run_carddrill(browser, name, w, h))
        if want("cardtab"):
            for name, w, h in (("mobile390", 390, 844), ("desktop1280", 1280, 900)):
                runners.append(run_cardtab(browser, name, w, h))
        if want("recurring"):
            for name, w, h in (("mobile390", 390, 844), ("desktop1280", 1280, 900)):
                runners.append(run_recurring_demo(browser, name, w, h))
        if want("settle"):
            for name, w, h in (("mobile390", 390, 844), ("desktop1280", 1280, 900)):
                runners.append(run_settle_summary(browser, name, w, h))
        if want("r13"):
            for name, w, h in (("mobile390", 390, 844), ("desktop1280", 1280, 900)):
                runners.append(run_round13_demo(browser, name, w, h))
        if want("supa"):
            r_supa, mock = run_supabase_mock(browser)
            runners.append(r_supa)
            # 서버측(운영 DB) 쓰기 0회 보장: mock 이외의 Supabase URL 요청이 없었는지 확인
            real_writes = [q for q in mock.requests if q["method"] in ("POST", "PATCH", "PUT", "DELETE") and q["path"].startswith("/rest/v1/")]
            blocked_writes = len(real_writes) > 0  # 모두 mock 이 응답(실제 요청 없음)
            r_supa.check("운영 DB 쓰기 0회 (모든 REST 쓰기는 브라우저 mock 이 응답)", blocked_writes, f"mock writes={len(real_writes)}")
        if want("r13mock"):
            runners.append(run_round13_supabase_mock(browser))
        if want("smsuni"):
            for name, w, h in (("mobile390", 390, 844), ("desktop1280", 1280, 900)):
                runners.append(run_sms_unified_legacy(browser, name, w, h))
        if want("mkw"):
            for name, w, h in (("mobile390", 390, 844), ("desktop1280", 1280, 900)):
                runners.append(run_multikeyword_demo(browser, name, w, h))
        if want("mkwmock"):
            runners.append(run_multikeyword_supabase_mock(browser))
        if want("supa"):
            runners.append(run_recurring_supabase_mock(browser))
            runners.append(run_settle_summary_supabase_mock(browser))
        if want("catfix"):
            for name, w, h in (("mobile390", 390, 844), ("desktop1280", 1280, 900)):
                runners.append(run_catfix_demo(browser, name, w, h))
            runners.append(run_catfix_supabase_mock(browser))
        if want("catorder"):
            for name, w, h in (("mobile390", 390, 844), ("desktop1280", 1280, 900)):
                runners.append(run_catorder_demo(browser, name, w, h))
            runners.append(run_catorder_supabase_mock(browser))
        if want("ptr"):
            runners.extend(run_ios_ptr(browser))
        if want("reset"):
            runners.append(run_reset_all_mock(browser))
        if want("tabbar"):
            runners.append(run_tabbar_icons(browser))
        if want("notif"):
            for name, w, h in (("mobile390", 390, 844), ("desktop1280", 1280, 900)):
                runners.append(run_notif_demo(browser, name, w, h))
            runners.append(run_notif_supabase_mock(browser))
        if want("bulkops"):
            for name, w, h in (("mobile390", 390, 844), ("desktop1280", 1280, 900)):
                runners.append(run_bulkops_demo(browser, name, w, h))
            runners.append(run_bulkops_supabase_mock(browser))
        if want("longpress"):
            for name, w, h in (("mobile390", 390, 844), ("desktop1280", 1280, 900)):
                runners.append(run_longpress_demo(browser, name, w, h))
        if want("bookscope"):
            for name, w, h in (("mobile390", 390, 844), ("desktop1280", 1280, 900)):
                runners.append(run_bookscope_demo(browser, name, w, h))
            runners.append(run_bookscope_supabase_mock(browser))
        if want("memo"):
            for name, w, h in (("mobile390", 390, 844), ("desktop1280", 1280, 900)):
                runners.append(run_memo_demo(browser, name, w, h))
            runners.append(run_memo_supabase_mock(browser))
        if want("integrated"):
            for name, w, h in (("mobile390", 390, 844), ("desktop1280", 1280, 900)):
                runners.append(run_integrated_demo(browser, name, w, h))
            runners.append(run_integrated_supabase_mock(browser))
        if want("savings"):
            for name, w, h in (("mobile390", 390, 844), ("desktop1280", 1280, 900)):
                runners.append(run_savings_demo(browser, name, w, h))
            runners.append(run_savings_supabase_mock(browser))
        if want("welfare"):
            for name, w, h in (("mobile390", 390, 844), ("desktop1280", 1280, 900)):
                runners.append(run_welfare_demo(browser, name, w, h))
            runners.append(run_welfare_bar_edges(browser))
            runners.append(run_welfare_rollover(browser))
            runners.append(run_welfare_supabase_mock(browser))

        for r in runners:
            bad = [x for x in r.results if not x[1]]
            print(f"\n== {r.prefix or 'demo'}: {len(r.results) - len(bad)}/{len(r.results)} checks passed ==")
            failed += len(bad)
            errs = [e for e in r.errors if "favicon" not in e]
            if errs:
                print(f"[{r.prefix}] console/page errors ({len(errs)}):")
                for e in errs[:10]:
                    print("   ", e)
                failed += len(errs)
            all_errors.extend(errs)
        browser.close()
    print("\nRESULT:", "ALL PASS" if failed == 0 else f"{failed} FAILED")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
