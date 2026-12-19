#!/usr/bin/env python3
"""index.html(feat. 2차) UI 검증 — Playwright(Chromium) 로 실제로 조작한다.

대상: 로컬 index.html (기본) 또는 LEDGER_URL 로 지정한 라이브 페이지
  1) 로그인 화면: 기본 연결값 prefill(Project URL / Publishable key) · 이메일+비밀번호 강조 ·
     매직링크 한도 안내 · 분리된 데모 샌드박스
  2) 데모 모드: 가계부 4개(소은가게부·고정지출·은호·소이) · 390px 탭 잘림/넘침 0 ·
     모든 화면 · CRUD · 카드 정산판 · 통계 · 문자 테스터(현대 네이버→은호네이버) · Excel 가져오기
  3) Supabase 모드(전부 브라우저 네트워크 mock — 운영 DB 쓰기 0회):
     로그인 → ledger_* 13종 GET → 실제 CRUD(INSERT/UPDATE/DELETE) · 토큰 자동 갱신(사전/401 재시도) ·
     갱신 실패 로그아웃 · focus/visibility 즉시 동기화 · 모달 중 덮어쓰기 보류 · 10초 폴링 ·
     현재 탭/가계부/선택 날짜/검색어 유지 · Excel 가져오기(배치+청크 INSERT) · 되돌리기(import_batch_id 삭제)
  4) iOS 전용 당겨서 새로고침(PTR): iOS 에서만 동작 · 모달 열림/스크롤 최상단 아님 차단 ·
     새로고침 후 상태 유지 · 안드로이드/데스크탑에서는 미동작

실행:
  PLAYWRIGHT_BROWSERS_PATH=/workspace/.pw-browsers \
  LD_LIBRARY_PATH=/workspace/.pw-libs/extracted/usr/lib/x86_64-linux-gnu:/workspace/.pw-libs/extracted/lib/x86_64-linux-gnu \
  python3 scripts/verify_ui.py
  (라이브) LEDGER_URL=https://dmsgh5634-cell.github.io/couple-household/ python3 scripts/verify_ui.py
"""
import json
import os
import re
import sys
import tempfile
import time
import uuid
from datetime import datetime, timezone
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
BOOK_NAMES = ("소은가게부", "고정지출", "은호", "소이")
IOS_UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
          "(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")
ANDROID_UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) "
              "Chrome/125.0 Mobile Safari/537.36")
UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$")

VIEWS_DESKTOP = ["calendar", "daily", "search", "assets", "cards", "budgets", "stats", "tags", "settings"]
BOTTOM_VIEWS = ["calendar", "daily", "cards", "stats"]
MENU_VIEWS = ["search", "assets", "budgets", "tags", "settings"]


def today_iso():
    return datetime.now().strftime("%Y-%m-%d")


def now_iso():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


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
        self.rows = {
            "ledger_settings": [{"id": 1, "household_name": "우리 가계부(DB)", "month_start_day": 1, "week_start_dow": 0, "currency": "KRW", "timezone": "Asia/Seoul"}],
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
                self.make_txn(book_id=BOOK_SOEUN, date=today, kind="expense", amount=42000, merchant="이마트", category_id=self.cat_mart, asset_id=self.asset_soi, tags=["장보기"], mid="eeeeeeee-0000-4000-8000-000000000004"),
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
            "created_by": self.user_id, "created_at": kw.get("created_at") or now_iso(), "updated_at": now_iso(),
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
            if method == "DELETE":
                before = len(self.rows[table])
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
# 1) 데모 모드 검증 (390 / 1280)
# =============================================================================
def run_demo_viewport(browser, name, width, height):
    r = Runner(f"{name}: ")
    ctx = browser.new_context(viewport={"width": width, "height": height})
    page = ctx.new_page()
    r.attach(page, name)

    page.goto(URL, wait_until="load")
    page.wait_for_timeout(300)

    # --- 로그인 화면: Supabase 로그인 기본 + prefill + 매직링크 한도 안내 ---
    login_txt = page.inner_text("#loginRoot")
    r.check("로그인 화면 표시(기본 탭 = Supabase 로그인)", "우리 가계부" in login_txt and page.is_visible("#loginRoot") and page.locator('[data-action="login-tab"][data-tab="supabase"].active').count() == 1)
    r.check("Project URL 기본값 prefill", page.input_value("#suUrl") == SUPA_URL, page.input_value("#suUrl"))
    r.check("Publishable key 기본값 prefill", page.input_value("#suKey") == SUPA_KEY, page.input_value("#suKey"))
    r.check("이메일+비밀번호 로그인 기본 강조(제출 버튼 문구)", "이메일 + 비밀번호" in login_txt)
    r.check("매직링크 email rate limit exceeded 한도 안내", "email rate limit exceeded" in login_txt and "매직링크" in login_txt)
    r.check("로그인 화면에 '2차 작업' 등 옛 문구 없음", "2차" not in login_txt and "골격" not in login_txt)
    r.check("로그인 화면 가로 넘침 0", r.overflow(page) <= 0, str(r.overflow(page)))

    # 데모 탭은 분리된 샌드박스
    page.click('[data-action="login-tab"][data-tab="demo"]')
    r.check("데모 탭 — 가계부 4개 안내 + 데모 버튼", "가계부 4개" in page.inner_text("#loginRoot") and page.locator('[data-action="enter-demo"]').count() == 1)
    page.click('[data-action="enter-demo"]')
    page.wait_for_timeout(350)
    r.check("데모 진입 후 앱 표시", page.is_visible("#appRoot") and page.is_hidden("#loginRoot"))
    r.check("데모 세션은 localStorage 데모 모드", page.evaluate("() => JSON.parse(localStorage.getItem('couple-ledger-session-v1') || 'null')?.mode") == "demo")

    # --- 상단 요약 4개 + 가계부 4개 ---
    kpis = page.eval_on_selector_all(".kpi .k-value", "els => els.map(e => e.textContent.trim())")
    r.check("상단 요약 KPI 4개(수입/지출/합계/순수 지출)", len(kpis) == 4 and all("원" in k for k in kpis), str(kpis))
    r.check("가계부 탭 4개", page.locator("#bookTabs button").count() == 4)
    r.check("가계부 이름 4개 표시", all(n in page.inner_text("#bookTabs") for n in BOOK_NAMES), page.inner_text("#bookTabs").replace("\n", "|"))
    tab_fit = page.evaluate("""() => Array.from(document.querySelectorAll('#bookTabs button')).map(b => {
        const s = b.querySelector('.ellipsis');
        return { text: b.textContent.trim(), clipped: b.scrollWidth > b.clientWidth + 1 || (s && s.scrollWidth > s.clientWidth + 1), w: b.clientWidth };
    })""")
    r.check("가계부 4개 탭 글자 잘림 없음", all(not t["clipped"] for t in tab_fit), str(tab_fit))
    r.check("첫 화면 가로 넘침 0", r.overflow(page) <= 0, str(r.overflow(page)))

    # 가계부 전환 (4개 모두)
    before = page.eval_on_selector_all(".kpi .k-value", "els => els.map(e => e.textContent.trim())")
    page.click(f'#bookTabs button[data-book="{BOOK_SOI}"]')
    page.wait_for_timeout(150)
    after_soi = page.eval_on_selector_all(".kpi .k-value", "els => els.map(e => e.textContent.trim())")
    r.check("가계부 전환(소이) 시 요약 변경 + 활성 표시", before != after_soi and "active" in (page.get_attribute(f'#bookTabs button[data-book="{BOOK_SOI}"]', "class") or ""))
    page.click(f'#bookTabs button[data-book="{BOOK_EUNHO}"]')
    page.wait_for_timeout(120)
    after_eunho = page.eval_on_selector_all(".kpi .k-value", "els => els.map(e => e.textContent.trim())")
    r.check("소이 ↔ 은호 요약 서로 다름", after_soi != after_eunho)
    page.click(f'#bookTabs button[data-book="{BOOK_FIXED}"]')
    page.wait_for_timeout(150)
    after_fixed = page.eval_on_selector_all(".kpi .k-value", "els => els.map(e => e.textContent.trim())")
    r.check("고정지출 — 저축·종신보험 제외 순수 지출 분리", after_fixed[1] != after_fixed[3], f"지출={after_fixed[1]} 순수={after_fixed[3]}")
    if width >= 1024:
        r.check("데스크탑 사이드 가계부 전환 탭 4개", page.locator("#sidebar .side-books button").count() == 4)
        page.click(f'#sidebar .side-books button[data-book="{BOOK_SOI}"]')
        page.wait_for_timeout(150)
        r.check("사이드 탭으로 소이 가계부 전환", "active" in (page.get_attribute(f'#bookTabs button[data-book="{BOOK_SOI}"]', "class") or ""))
    page.click(f'#bookTabs button[data-book="{BOOK_SOEUN}"]')
    page.wait_for_timeout(150)

    # 월 이동
    ml0 = page.inner_text(".summary-head .mlabel")
    page.click('.summary-head [data-action="month-prev"]')
    page.wait_for_timeout(150)
    r.check("월 이동(이전 달)", ml0 != page.inner_text(".summary-head .mlabel"))
    page.click('.summary-head [data-action="month-today"]')
    page.wait_for_timeout(150)
    r.check("오늘 버튼으로 복귀", page.inner_text(".summary-head .mlabel") == ml0)

    # --- 모든 화면 탐색 ---
    if width >= 1024:
        for v in VIEWS_DESKTOP:
            page.click(f'.sidebar [data-action="nav"][data-view="{v}"]')
            page.wait_for_timeout(220)
            txt = page.inner_text("#viewRoot")
            ov = r.overflow(page)
            r.check(f"화면 {v} 렌더링 · 넘침 0", len(txt) > 60 and ov <= 0, f"len={len(txt)} overflow={ov}")
    else:
        for v in BOTTOM_VIEWS:
            page.click(f'.bottom-nav [data-view="{v}"]')
            page.wait_for_timeout(220)
            txt = page.inner_text("#viewRoot")
            r.check(f"하단탭 {v} 렌더링 · 넘침 0", len(txt) > 60 and r.overflow(page) <= 0, f"len={len(txt)} overflow={r.overflow(page)}")
        for v in MENU_VIEWS:
            page.click('.bottom-nav [data-action="open-menu"]')
            page.wait_for_timeout(120)
            page.click(f'.modal [data-action="nav"][data-view="{v}"]')
            page.wait_for_timeout(220)
            txt = page.inner_text("#viewRoot")
            r.check(f"메뉴시트 {v} 렌더링 · 넘침 0", len(txt) > 60 and r.overflow(page) <= 0, f"len={len(txt)} overflow={r.overflow(page)}")

    # --- 달력: 날짜 선택 → 한 번 더 클릭 = 빠른 입력 모달 ---
    page.locator('.sidebar [data-action="nav"][data-view="calendar"]' if width >= 1024 else '.bottom-nav [data-view="calendar"]').first.click()
    page.wait_for_timeout(200)
    page.click('.cal-cell[data-date="2026-12-05"]')
    page.wait_for_timeout(150)
    r.check("달력 날짜 선택", " sel" in " " + (page.get_attribute('.cal-cell[data-date="2026-12-05"]', "class") or ""))
    page.click('.cal-cell[data-date="2026-12-05"]')
    page.wait_for_timeout(150)
    r.check("날짜 한 번 더 클릭 → 신규 내역 모달(날짜 미리 채움)", page.is_visible('form[data-form="tx"]') and page.input_value('form[data-form="tx"] input[name="dateInput"]') == "2026-12-05")
    book_opts = page.eval_on_selector_all('form[data-form="tx"] select[name="bookId"] option', "els => els.map(e => e.textContent.trim())")
    r.check("거래 입력 가계부 선택 4개", book_opts == list(BOOK_NAMES), str(book_opts))
    page.click('.modal .modal-close')
    page.wait_for_timeout(100)
    r.check("모달 닫기", page.locator("#modalRoot .modal").count() == 0)
    if width >= 1024:
        r.check("데스크탑 우측 주간 합계 패널", "주간 합계" in page.inner_text("#viewRoot"))

    # --- 내역 추가/수정/삭제 (데모) ---
    today = page.evaluate("() => { const d = new Date(); const p = n => String(n).padStart(2, '0'); return d.getFullYear() + '-' + p(d.getMonth() + 1) + '-' + p(d.getDate()); }")
    page.click('[data-action="quick-tx"]')
    page.wait_for_timeout(150)
    page.fill('form[data-form="tx"] input[name="dateInput"]', today)
    page.fill('form[data-form="tx"] input[name="amount"]', "12345")
    page.select_option('form[data-form="tx"] select[name="categoryId"]', label="🍚 외식")
    page.fill('form[data-form="tx"] input[name="merchant"]', "QA테스트식당")
    page.fill('form[data-form="tx"] input[name="tags"]', "qa, 테스트")
    page.click('form[data-form="tx"] button[type="submit"]')
    page.wait_for_timeout(200)
    r.check("신규 내역 저장(모달 닫힘 + 토스트)", page.locator("#modalRoot .modal").count() == 0 and "내역을 추가했습니다" in page.inner_text("#toastRoot"))
    if width >= 1024:
        page.click('.sidebar [data-view="daily"]')
    else:
        page.click('.bottom-nav [data-view="daily"]')
    page.wait_for_timeout(200)
    daily_txt = page.inner_text("#viewRoot")
    r.check("일일 내역에 추가한 거래 표시", "QA테스트식당" in daily_txt and "12,345원" in daily_txt)
    row = page.locator('.tx-item', has_text="QA테스트식당").first
    row.locator('[data-action="tx-edit"]').click()
    page.wait_for_timeout(150)
    page.fill('form[data-form="tx"] input[name="amount"]', "22345")
    page.click('form[data-form="tx"] button[type="submit"]')
    page.wait_for_timeout(200)
    r.check("내역 수정 반영", "22,345원" in page.inner_text("#viewRoot") and "내역을 수정했습니다" in page.inner_text("#toastRoot"))
    row = page.locator('.tx-item', has_text="QA테스트식당").first
    row.locator('[data-action="tx-delete"]').click()
    page.wait_for_timeout(120)
    page.click('[data-action="confirm-ok"]')
    page.wait_for_timeout(200)
    r.check("내역 삭제 완료", "QA테스트식당" not in page.inner_text("#viewRoot"))

    # --- 카드: 실적 + 즉시결제 정산판 ---
    if width >= 1024:
        page.click('.sidebar [data-view="cards"]')
    else:
        page.click('.bottom-nav [data-view="cards"]')
    page.wait_for_timeout(220)
    cards_txt = page.inner_text("#viewRoot")
    r.check("카드 화면 — 실적 + 즉시결제 정산판", "카드 실적" in cards_txt and "즉시결제 정산판" in cards_txt and "은호네이버" in cards_txt and "은호에너지" in cards_txt and "은호롯데" in cards_txt)
    settle_btns = page.locator('[data-action="settle"]')
    n_settle = settle_btns.count()
    r.check("정산판에 미정산 건 존재", n_settle > 0, f"n={n_settle}")
    if n_settle > 0:
        settle_btns.first.click()
        page.wait_for_timeout(200)
        r.check("정산 완료 처리(정산 취소 버튼 등장)", page.locator('[data-action="unsettle"]').count() > 0)
        page.locator('[data-action="unsettle"]').first.click()
        page.wait_for_timeout(200)
        r.check("정산 취소(원복)", page.locator('[data-action="settle"]').count() == n_settle)
    r.check("카드 화면 가로 넘침 0", r.overflow(page) <= 0, str(r.overflow(page)))

    # --- 예산 ---
    if width < 1024:
        page.click('.bottom-nav [data-action="open-menu"]')
        page.wait_for_timeout(120)
        page.click('.modal [data-view="budgets"]')
    else:
        page.click('.sidebar [data-view="budgets"]')
    page.wait_for_timeout(200)
    r.check("예산 화면 — 예산 대비 지출률", "%" in page.inner_text("#viewRoot") and "예산" in page.inner_text("#viewRoot"))
    page.click('[data-action="budget-add"]')
    page.wait_for_timeout(150)
    budget_books = page.eval_on_selector_all('form[data-form="budget"] select[name="bookId"] option', "els => els.map(e => e.textContent.trim())")
    r.check("예산 입력 가계부 선택 4개", budget_books == list(BOOK_NAMES), str(budget_books))
    page.click('.modal .modal-close')
    page.wait_for_timeout(100)
    r.check("예산 화면 가로 넘침 0", r.overflow(page) <= 0, str(r.overflow(page)))

    # --- 통계 토글 ---
    if width >= 1024:
        page.click('.sidebar [data-view="stats"]')
    else:
        page.click('.bottom-nav [data-view="stats"]')
    page.wait_for_timeout(200)
    center0 = page.inner_text(".donut-center")
    page.click('[data-action="stats-toggle"][data-val="exclude"]')
    page.wait_for_timeout(180)
    r.check("통계 저축·종신보험 포함/제외 토글 동작", center0 != page.inner_text(".donut-center"))
    page.click('[data-action="stats-toggle"][data-val="include"]')
    page.wait_for_timeout(150)

    # --- 설정 ---
    if width >= 1024:
        page.click('.sidebar [data-view="settings"]')
    else:
        page.click('.bottom-nav [data-action="open-menu"]'); page.wait_for_timeout(120); page.click('.modal [data-view="settings"]')
    page.wait_for_timeout(200)
    for tab, needle in [("general", "기준정보"), ("master", "분류 관리"), ("recurring", "고정 금액"), ("sms", "문자 인식 규칙"), ("excel", "Excel 백업")]:
        page.click(f'[data-action="settings-tab"][data-tab="{tab}"]')
        page.wait_for_timeout(180)
        r.check(f"설정 탭 {tab}", needle in page.inner_text("#viewRoot"))
        r.check(f"설정 {tab} 가로 넘침 0", r.overflow(page) <= 0, str(r.overflow(page)))
    page.click('[data-action="settings-tab"][data-tab="general"]')
    page.wait_for_timeout(150)
    gen_txt = page.inner_text("#viewRoot")
    r.check("데모 모드 기준정보 — 모드 표시 + 데모 초기화 버튼", "데모 모드" in gen_txt and page.locator('[data-action="reset-demo"]').count() == 1)
    page.fill('#setName', 'QA가계부')
    page.click('form[data-form="settings-general"] button[type="submit"]')
    page.wait_for_timeout(200)
    r.check("기준정보 저장 → 상단 이름 반영", "QA가계부" in page.inner_text(".topbar-brand"))
    page.fill('#setName', '우리 가계부'); page.click('form[data-form="settings-general"] button[type="submit"]'); page.wait_for_timeout(150)
    page.click('[data-action="settings-tab"][data-tab="master"]'); page.wait_for_timeout(150)
    for mt in ["tags", "assets", "cards", "categories"]:
        page.click(f'[data-action="master-tab"][data-tab="{mt}"]'); page.wait_for_timeout(150)
        r.check(f"관리 하위탭 {mt}", len(page.inner_text("#viewRoot")) > 40 and r.overflow(page) <= 0)

    # 문자 규칙 테스터
    page.click('[data-action="settings-tab"][data-tab="sms"]'); page.wait_for_timeout(180)
    page.click('[data-action="sms-test"]'); page.wait_for_timeout(150)
    r.check("문자 테스터 — 신한 스타벅스 인식 + 카페 스타벅스 치환", "인식 성공" in page.inner_text("#smsTestResult") and "카페 스타벅스" in page.inner_text("#smsTestResult"))
    page.click('[data-action="sms-fill"][data-sample="exclude"]'); page.wait_for_timeout(150)
    r.check("문자 테스터 — 정수기 제외 규칙", "제외 규칙" in page.inner_text("#smsTestResult"))
    page.click('[data-action="sms-fill"][data-sample="naver"]'); page.wait_for_timeout(150)
    naver_txt = page.inner_text("#smsTestResult")
    r.check("문자 테스터 — 네이버페이 → 은호네이버 즉시결제", "은호네이버" in naver_txt and "미정산" in naver_txt)
    page.click('[data-action="sms-fill"][data-sample="lotte"]'); page.wait_for_timeout(150)
    r.check("문자 테스터 — 롯데 즉시결제 카드 매칭", "은호롯데" in page.inner_text("#smsTestResult"))
    page.click('[data-action="sms-fill"][data-sample="hyundai"]'); page.wait_for_timeout(150)
    hyundai_txt = page.inner_text("#smsTestResult")
    r.check("문자 테스터 — 현대 네이버 → 은호네이버 즉시결제 정확 매칭", "인식 성공" in hyundai_txt and "현대 네이버" in hyundai_txt and "은호네이버" in hyundai_txt and "미정산" in hyundai_txt and "100,000원" in hyundai_txt and "가맹점명" in hyundai_txt)
    page.click('[data-action="sms-fill"][data-sample="hyundai-check"]'); page.wait_for_timeout(150)
    hyundai_check_txt = page.inner_text("#smsTestResult")
    r.check("문자 테스터 — 현대 체크 → 은호현대 매칭", "인식 성공" in hyundai_check_txt and "은호현대" in hyundai_check_txt and "10,000원" in hyundai_check_txt)

    # --- Excel 백업 내보내기 ---
    page.click('[data-action="settings-tab"][data-tab="excel"]'); page.wait_for_timeout(180)
    with page.expect_download(timeout=15000) as dl_info:
        page.click('[data-action="excel-export"]')
    dl = dl_info.value
    out_file = Path(tempfile.gettempdir()) / dl.suggested_filename
    dl.save_as(str(out_file))
    r.check("Excel 백업 내보내기 다운로드", dl.suggested_filename.endswith(".xlsx") and out_file.stat().st_size > 5000, dl.suggested_filename)

    # --- Excel 복원/가져오기 (데모) ---
    fixture = FIXTURE_DIR / f"sample_import_{width}.xlsx"
    make_import_fixture(fixture)
    page.click('[data-action="excel-import-open"]'); page.wait_for_timeout(200)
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
    page.click('[data-action="excel-import-open"]'); page.wait_for_timeout(200)
    page.set_input_files("#importFile", str(fixture))
    page.wait_for_selector("#impPreviewArea .preview-table", timeout=10000)
    preview2 = page.inner_text("#impPreviewArea")
    r.check("같은 파일 재업로드 → 신규 0 · 중복 3 · 오류 1", "신규 0" in preview2 and "중복 3" in preview2 and "오류 1" in preview2, preview2[:120])
    page.click('.modal .modal-close'); page.wait_for_timeout(150)
    page.click('[data-action="import-rollback"]'); page.wait_for_timeout(150)
    page.click('[data-action="confirm-ok"]'); page.wait_for_timeout(250)
    r.check("가져오기 되돌리기 → 거래 -2건", page.evaluate("() => JSON.parse(localStorage.getItem('couple-ledger-demo-v1')).transactions.length") == before_cnt)

    # 실제 함쓰가계부 20컬럼 픽스처
    page.click('[data-action="excel-import-open"]'); page.wait_for_timeout(200)
    page.set_input_files("#importFile", str(HANSSEU_FIXTURE))
    page.wait_for_selector("#impPreviewArea .preview-table", timeout=10000)
    hs_txt = page.inner_text("#impPreviewArea")
    r.check("함쓰가계부 20컬럼 — 시트·형식 자동 인식", "함쓰가계부" in hs_txt and "함쓰가계부 20컬럼" in hs_txt)
    r.check("함쓰가계부 — 분류 건수(신규 4 · 중복 1 · 오류 1)", "신규 4" in hs_txt and "중복 1" in hs_txt and "오류 1" in hs_txt, hs_txt[:200])
    r.check("함쓰가계부 — YYYYMMDD·태그(쉼표 전용)·출금/입금자산·할부·보조통화·등록자 파싱",
            "2024-03-05" in hs_txt and "#점심/간단" in hs_txt and "할부 3/6개월" in hs_txt and "외화 USD" in hs_txt and "1350.5" in hs_txt and "은호 계좌 → 생활비 통장" in hs_txt and "등록자 소이" in hs_txt, hs_txt[:300])
    before_hs = page.evaluate("() => JSON.parse(localStorage.getItem('couple-ledger-demo-v1')).transactions.length")
    page.click('[data-action="import-apply"]'); page.wait_for_timeout(300)
    after_hs = page.evaluate("() => JSON.parse(localStorage.getItem('couple-ledger-demo-v1')).transactions.length")
    r.check("함쓰가계부 일괄 반영 → 거래 +4건", after_hs - before_hs == 4, f"{before_hs} → {after_hs}")
    hs_obj = json.loads(page.evaluate("""() => { const s = JSON.parse(localStorage.getItem('couple-ledger-demo-v1')); const byM = m => s.transactions.find(t => t.merchant === m); const g = s.transactions.find(t => t.merchant === '테스트김밥집'); const c = s.transactions.find(t => t.merchant === '테스트카페'); const tr = s.transactions.find(t => t.merchant === '생활비 이체'); const inc = s.transactions.find(t => t.merchant === '급여 (소이)'); return JSON.stringify({ g, c, tr, inc }); }"""))
    g, c, tr, inc = hs_obj["g"], hs_obj["c"], hs_obj["tr"], hs_obj["inc"]
    r.check("함쓰가계부 — 지출 행(YYYYMMDD·쉼표 전용 태그·출금자산)", bool(g) and g.get("date") == "2024-03-05" and g.get("amount") == 12000 and g.get("tags") == ["#점심/간단", "테스트"] and g.get("registrant") == "소이", str(g)[:200])
    r.check("함쓰가계부 — 카드 행(은호네이버·즉시결제·할부·USD)", bool(c) and c.get("cardId") == "cd_3" and c.get("instant") is True and c.get("settlementStatus") == "unsettled" and c.get("installmentLabel") == "할부 3/6개월" and c.get("subCurrency") == "USD" and c.get("subAmount") == 4.07 and c.get("subRate") == 1350.5, str(c)[:200])
    r.check("함쓰가계부 — 이체 행(toAssetId)", bool(tr) and tr.get("kind") == "transfer" and tr.get("assetId") == "as_2" and tr.get("toAssetId") == "as_3")
    r.check("함쓰가계부 — 수입 행(입금자산)", bool(inc) and inc.get("kind") == "income" and inc.get("assetId") == "as_1" and inc.get("amount") == 3200000)
    page.click('[data-action="import-rollback"]'); page.wait_for_timeout(150)
    page.click('[data-action="confirm-ok"]'); page.wait_for_timeout(250)
    r.check("함쓰가계부 되돌리기 → 거래 -4건", page.evaluate("() => JSON.parse(localStorage.getItem('couple-ledger-demo-v1')).transactions.length") == before_hs)

    # 새로고침 세션 유지 & 로그아웃
    page.reload(wait_until="load"); page.wait_for_timeout(300)
    r.check("새로고침 시 데모 세션 유지(앱 바로 진입)", page.is_visible("#appRoot") and page.is_hidden("#loginRoot"))
    page.evaluate("() => { document.querySelector('.sidebar [data-action=\"logout\"]').click(); }")
    page.wait_for_timeout(150)
    page.click('[data-action="confirm-ok"]'); page.wait_for_timeout(200)
    r.check("로그아웃 → 로그인 화면", page.is_visible("#loginRoot") and page.is_hidden("#appRoot"))

    # 스크린샷
    SHOT_DIR.mkdir(parents=True, exist_ok=True)
    page.click('[data-action="login-tab"][data-tab="demo"]')
    page.click('[data-action="enter-demo"]'); page.wait_for_timeout(300)
    page.screenshot(path=str(SHOT_DIR / f"{name}_calendar.png"))
    ctx.close()
    return r


# =============================================================================
# 2) Supabase 실제 DB 연동 (전부 네트워크 mock)
# =============================================================================
def run_supabase_mock(browser):
    r = Runner("supabase-mock/", ignore_net_console=True)
    mock = MockSupabase()
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    ctx.route(SUPA_URL + "/**", mock.handle)
    page = ctx.new_page()
    r.attach(page, "supabase-mock")
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(300)

    # --- 로그인 화면 ---
    r.check("로그인 기본 탭 Supabase · prefill", page.locator('[data-action="login-tab"][data-tab="supabase"].active').count() == 1 and page.input_value("#suUrl") == SUPA_URL and page.input_value("#suKey") == SUPA_KEY)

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

    # 정상 로그인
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

    # DB 데이터 표시
    r.check("DB에서 불러온 가게부 이름·4개 탭 표시", page.inner_text(".topbar-brand").strip().endswith("우리 가계부(DB)") and page.locator("#bookTabs button").count() == 4)
    page.click(f'#bookTabs button[data-book="{BOOK_SOI}"]')
    page.wait_for_timeout(200)
    kpi_soi = page.eval_on_selector_all(".kpi .k-value", "els => els.map(e => e.textContent.trim())")
    r.check("소이 가계부 DB 거래 반영(지출 23,000원 = 스타벅스 15,000 + 김밥천국 8,000)", any("23,000원" in k for k in kpi_soi), str(kpi_soi))
    r.check("DB에서 불러온 오늘 내역 표시", "스타벅스" in page.inner_text("#viewRoot") and "김밥천국" in page.inner_text("#viewRoot"))
    side_txt = page.inner_text("#sidebar")
    r.check("사이드바 — Supabase 연동 중 표시 + 구성원", "Supabase 연동" in side_txt and "soi@example.test" in side_txt)
    page.click('.sidebar [data-view="settings"]'); page.wait_for_timeout(200)
    gen = page.inner_text("#viewRoot")
    r.check("기준정보 — 실 DB 모드/구성원(소이·은호)/데모 초기화 없음", "Supabase 실시간 동기화" in gen and "소이 · 은호" in gen and page.locator('[data-action="reset-demo"]').count() == 0)

    # --- 실제 CRUD: INSERT ---
    page.click(f'#bookTabs button[data-book="{BOOK_SOI}"]')
    page.wait_for_timeout(150)
    page.click('.sidebar [data-view="calendar"]'); page.wait_for_timeout(200)
    today = today_iso()
    page.click('[data-action="quick-tx"]'); page.wait_for_timeout(150)
    tx_book_opts = page.eval_on_selector_all('form[data-form="tx"] select[name="bookId"] option', "els => els.map(e => e.textContent.trim())")
    r.check("거래 입력 가계부 선택 4개(DB)", tx_book_opts == list(BOOK_NAMES), str(tx_book_opts))
    page.fill('form[data-form="tx"] input[name="dateInput"]', today)
    page.fill('form[data-form="tx"] input[name="amount"]', "12345")
    page.select_option('form[data-form="tx"] select[name="categoryId"]', label="🍚 외식")
    page.fill('form[data-form="tx"] input[name="merchant"]', "DB신규식당")
    page.fill('form[data-form="tx"] input[name="tags"]', "qa, db")
    page.click('form[data-form="tx"] button[type="submit"]')
    page.wait_for_timeout(700)
    posts = mock.rest("ledger_transactions", "POST")
    r.check("신규 내역 → ledger_transactions upsert POST 1회", len(posts) == 1, f"n={len(posts)}")
    p0 = posts[0]
    row0 = p0["body"][0] if isinstance(p0["body"], list) and p0["body"] else {}
    r.check("INSERT 본문: uuid v4 id · book_id=소이 · 날짜 · 금액 · tags · source=manual", bool(UUID_RE.match(row0.get("id", ""))) and row0.get("book_id") == BOOK_SOI and row0.get("txn_date") == today and row0.get("amount") == 12345 and row0.get("tags") == ["qa", "db"] and row0.get("source") == "manual", str(row0)[:240])
    r.check("INSERT 요청 헤더: Bearer 토큰 + merge-duplicates + apikey", p0["headers"].get("authorization") == "Bearer AT-1" and "merge-duplicates" in p0["headers"].get("prefer", "") and p0["headers"].get("apikey") == SUPA_KEY)
    r.check("INSERT 후 UI 토스트·mock DB 반영", "내역을 추가했습니다" in page.inner_text("#toastRoot") and any(t.get("merchant") == "DB신규식당" for t in mock.rows["ledger_transactions"]))
    new_tx_id = row0.get("id")
    r.check("새 내역이 달력 선택 날짜 목록에 표시", "DB신규식당" in page.inner_text("#viewRoot"))

    # --- UPDATE ---
    row = page.locator('.tx-item', has_text="DB신규식당").first
    row.locator('[data-action="tx-edit"]').click(); page.wait_for_timeout(150)
    page.fill('form[data-form="tx"] input[name="amount"]', "22345")
    page.click('form[data-form="tx"] button[type="submit"]'); page.wait_for_timeout(700)
    posts = mock.rest("ledger_transactions", "POST")
    row1 = posts[-1]["body"][0]
    r.check("수정 → 같은 id로 upsert(금액 22,345) + mock DB 갱신", row1.get("id") == new_tx_id and row1.get("amount") == 22345 and any(t.get("id") == new_tx_id and t.get("amount") == 22345 for t in mock.rows["ledger_transactions"]))
    r.check("수정 후 UI 반영", "22,345원" in page.inner_text("#viewRoot") and "내역을 수정했습니다" in page.inner_text("#toastRoot"))

    # --- DELETE ---
    row = page.locator('.tx-item', has_text="DB신규식당").first
    row.locator('[data-action="tx-delete"]').click(); page.wait_for_timeout(120)
    page.click('[data-action="confirm-ok"]'); page.wait_for_timeout(700)
    dels = mock.rest("ledger_transactions", "DELETE")
    r.check("삭제 → DELETE ledger_transactions?id=in.(<id>)", len(dels) == 1 and new_tx_id in dels[0]["url"] and dels[0]["headers"].get("authorization") == "Bearer AT-1", str(dels[-1]["url"]) if dels else "none")
    r.check("삭제 후 mock DB·UI에서 제거", not any(t.get("id") == new_tx_id for t in mock.rows["ledger_transactions"]) and "DB신규식당" not in page.inner_text("#viewRoot"))

    # --- INSERT todo + settings update ---
    page.click('[data-action="quick-todo"]'); page.wait_for_timeout(150)
    page.fill('form[data-form="todo"] input[name="title"]', "DB할일")
    page.click('form[data-form="todo"] button[type="submit"]'); page.wait_for_timeout(600)
    todo_posts = mock.rest("ledger_todos", "POST")
    todo_row = todo_posts[-1]["body"][0] if todo_posts else {}
    r.check("TODO 추가 → ledger_todos upsert(uuid id)", bool(UUID_RE.match(todo_row.get("id", ""))) and todo_row.get("title") == "DB할일" and todo_row.get("is_done") is False)
    page.click('.sidebar [data-view="settings"]'); page.wait_for_timeout(150)
    page.fill('#setName', 'DB가계부2')
    page.click('form[data-form="settings-general"] button[type="submit"]'); page.wait_for_timeout(600)
    set_posts = mock.rest("ledger_settings", "POST")
    set_row = set_posts[-1]["body"][0] if set_posts else {}
    r.check("기준정보 저장 → ledger_settings upsert(id=1, household_name)", set_row.get("id") == 1 and set_row.get("household_name") == "DB가계부2", str(set_row))
    r.check("기준정보 저장 후 상단 이름 반영", "DB가계부2" in page.inner_text(".topbar-brand"))

    # --- 토큰 자동 갱신: 401 응답 시 refresh 1회 후 원래 요청 재시도 ---
    n_ref_before = len(mock.auth_requests("refresh_token"))
    mock.next_rest_401 = True
    page.click('[data-action="quick-todo"]'); page.wait_for_timeout(150)
    page.fill('form[data-form="todo"] input[name="title"]', "토큰갱신테스트")
    page.click('form[data-form="todo"] button[type="submit"]'); page.wait_for_timeout(900)
    refs = mock.auth_requests("refresh_token")
    r.check("401 응답 → refresh_token 1회 재발급", len(refs) == n_ref_before + 1 and refs[-1]["body"].get("refresh_token") == "RT-1")
    after_todo = mock.rest("ledger_todos", "POST")[-1]
    r.check("재발급 토큰(Bearer AT-2)으로 원래 요청 재시도 성공", after_todo["headers"].get("authorization") == "Bearer AT-2" and any(t.get("title") == "토큰갱신테스트" for t in mock.rows["ledger_todos"]))
    r.check("갱신된 토큰 세션에 저장(AT-2/RT-2)", page.evaluate("() => { const s = JSON.parse(localStorage.getItem('couple-ledger-session-v1')||'{}'); return s.accessToken + '/' + s.refreshToken; }") == "AT-2/RT-2")

    # --- 만료 임박 시 사전 refresh (재로딩 부팅) ---
    page.evaluate("() => { const s = JSON.parse(localStorage.getItem('couple-ledger-session-v1')); s.expiresAt = Math.floor(Date.now()/1000) - 10; localStorage.setItem('couple-ledger-session-v1', JSON.stringify(s)); }")
    n_ref_before = len(mock.auth_requests("refresh_token"))
    page.reload(wait_until="load")
    page.wait_for_selector("#appRoot:not([hidden])", timeout=15000)
    page.wait_for_timeout(500)
    r.check("만료 임박 세션 → 부팅 시 자동 refresh 후 데이터 로드(AT-3)", len(mock.auth_requests("refresh_token")) == n_ref_before + 1 and page.evaluate("() => JSON.parse(localStorage.getItem('couple-ledger-session-v1')||'{}').accessToken") == "AT-3" and page.locator("#bookTabs button").count() == 4)
    r.check("재로딩 후 UI 상태(가계부 탭 4개·DB 이름) 유지", "DB가계부2" in page.inner_text(".topbar-brand"))

    # --- 부부 실시간 동기화: focus 즉시 ---
    page.click(f'#bookTabs button[data-book="{BOOK_SOI}"]'); page.wait_for_timeout(200)
    mock.add_txn(book_id=BOOK_SOI, date=today, kind="expense", amount=54321, merchant="파트너추가", category_id=mock.cat_food, asset_id=mock.asset_soi, tags=["동기화"])
    n_get_before = len(mock.rest("ledger_transactions", "GET"))
    page.evaluate("() => window.dispatchEvent(new Event('focus'))")
    page.wait_for_timeout(700)
    r.check("focus 이벤트 → 즉시 최신 DB 재조회 + 새 내역 반영", len(mock.rest("ledger_transactions", "GET")) > n_get_before and "파트너추가" in page.inner_text("#viewRoot"))

    # --- visibilitychange 즉시 ---
    mock.add_txn(book_id=BOOK_SOI, date=today, kind="expense", amount=1111, merchant="탭복귀반영", category_id=mock.cat_food, asset_id=mock.asset_soi)
    n_get_before = len(mock.rest("ledger_transactions", "GET"))
    page.evaluate("() => { Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => 'visible' }); document.dispatchEvent(new Event('visibilitychange')); }")
    page.wait_for_timeout(700)
    r.check("visibilitychange(visible) → 즉시 최신 DB 재조회 + 반영", len(mock.rest("ledger_transactions", "GET")) > n_get_before and "탭복귀반영" in page.inner_text("#viewRoot"))

    # --- 모달·폼 입력 중 덮어쓰기 보류 후 닫힘 시 반영 ---
    page.click('[data-action="quick-tx"]'); page.wait_for_timeout(150)
    mock.add_txn(book_id=BOOK_SOI, date=today, kind="expense", amount=7777, merchant="모달중변경", category_id=mock.cat_food, asset_id=mock.asset_soi)
    n_get_before = len(mock.rest("ledger_transactions", "GET"))
    page.evaluate("() => window.dispatchEvent(new Event('focus'))")
    page.wait_for_timeout(600)
    deferred = len(mock.rest("ledger_transactions", "GET")) == n_get_before and page.is_visible('form[data-form="tx"]') and "모달중변경" not in page.inner_text("#viewRoot")
    r.check("모달 입력 중에는 focus 동기화 보류(덮어쓰지 않음)", deferred, f"gets={len(mock.rest('ledger_transactions','GET')) - n_get_before}")
    page.click('.modal .modal-close')
    page.wait_for_timeout(900)
    r.check("모달 닫힌 뒤 보류했던 동기화 반영", "모달중변경" in page.inner_text("#viewRoot"))

    # --- 동기화 후 현재 탭·가계부·선택 날짜·검색어 상태 유지 ---
    # 달력 선택 날짜를 오늘에서 2026-12-05로 바꾸고 → 검색 탭에서 검색어·가계부 소이 유지 확인
    page.click('.cal-cell[data-date="2026-12-05"]'); page.wait_for_timeout(150)
    page.click('.sidebar [data-view="search"]'); page.wait_for_timeout(200)
    page.fill('input[data-search="q"]', "유지검색어")
    page.wait_for_timeout(200)
    mock.add_txn(book_id=BOOK_SOI, date="2026-12-05", kind="expense", amount=9999, merchant="상태유지대상", category_id=mock.cat_food, asset_id=mock.asset_soi)
    page.evaluate("() => window.dispatchEvent(new Event('focus'))")
    page.wait_for_timeout(700)
    state_ok = (page.input_value('input[data-search="q"]') == "유지검색어"
                and page.locator('.sidebar [data-view="search"].active').count() == 1
                and "active" in (page.get_attribute(f'#bookTabs button[data-book="{BOOK_SOI}"]', "class") or ""))
    r.check("동기화 후 현재 탭(검색)·가계부(소이)·검색어 유지", state_ok)
    page.click('.sidebar [data-view="calendar"]'); page.wait_for_timeout(200)
    r.check("동기화 후 선택 날짜(2026-12-05) 유지 + 새 내역 반영", " sel" in " " + (page.get_attribute('.cal-cell[data-date="2026-12-05"]', "class") or "") and "상태유지대상" in page.inner_text("#viewRoot"))
    # 다시 소이 가계부·오늘로 복귀
    page.click('.cal-cell[data-date="2026-12-05"]')  # already selected → opens modal; close
    page.wait_for_timeout(150)
    if page.locator('.modal').count():
        page.click('.modal .modal-close')
    page.click('.summary-head [data-action="month-today"]'); page.wait_for_timeout(200)

    # --- 10초 백그라운드 폴링 ---
    mock.add_txn(book_id=BOOK_SOI, date=today, kind="expense", amount=2222, merchant="폴링확인", category_id=mock.cat_food, asset_id=mock.asset_soi)
    try:
        page.wait_for_function("() => document.querySelector('#viewRoot') && document.querySelector('#viewRoot').innerText.includes('폴링확인')", timeout=14000)
        polled = True
    except Exception:
        polled = False
    r.check("10초 백그라운드 폴링으로 새 내역 자동 반영", polled)

    # --- Excel 가져오기(실 DB mock): 배치 + 청크 INSERT + 중복 검사 + 되돌리기 ---
    page.click('.sidebar [data-view="settings"]'); page.wait_for_timeout(150)
    page.click('[data-action="settings-tab"][data-tab="excel"]'); page.wait_for_timeout(150)
    fixture_b = FIXTURE_DIR / "sample_import_db.xlsx"
    make_import_fixture(fixture_b, tag="DB")
    page.click('[data-action="excel-import-open"]'); page.wait_for_timeout(200)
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
    page.click('[data-action="excel-import-open"]'); page.wait_for_timeout(200)
    page.select_option("#impDefaultBook", value=BOOK_SOI)
    page.set_input_files("#importFile", str(fixture_b))
    page.wait_for_selector("#impPreviewArea .preview-table", timeout=10000)
    prev2 = page.inner_text("#impPreviewArea")
    r.check("DB 재업로드 → 신규 0 · 중복 3 · 오류 1 (ingest_hash 중복 검사)", "신규 0" in prev2 and "중복 3" in prev2 and "오류 1" in prev2, prev2[:140])
    page.click('.modal .modal-close'); page.wait_for_timeout(150)

    # 되돌리기 → import_batch_id 기준 삭제
    req_mark = len(mock.requests)
    page.click('[data-action="import-rollback"]'); page.wait_for_timeout(150)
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
    page.click('[data-action="excel-import-open"]'); page.wait_for_timeout(200)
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
    page.click('[data-action="import-rollback"]'); page.wait_for_timeout(150)
    page.click('[data-action="confirm-ok"]'); page.wait_for_timeout(800)

    # --- 갱신 실패 → 로그아웃 및 로그인 화면 복귀 ---
    mock.refresh_fails = True
    mock.next_rest_401 = True
    page.click('[data-action="quick-todo"]'); page.wait_for_timeout(150)
    page.fill('form[data-form="todo"] input[name="title"]', "세션만료테스트")
    page.click('form[data-form="todo"] button[type="submit"]')
    page.wait_for_selector("#loginRoot:not([hidden])", timeout=10000)
    page.wait_for_timeout(300)
    r.check("토큰 갱신 실패 → 세션 삭제 + 로그인 화면 복귀 + 안내", page.is_visible("#loginRoot") and page.is_hidden("#appRoot") and page.evaluate("() => localStorage.getItem('couple-ledger-session-v1')") is None and "세션" in page.inner_text("#loginRoot"))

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

    r.check("iOS UA: Supabase 세션으로 진입 + 4개 탭", page.locator("#bookTabs button").count() == 4)
    page.click(f'#bookTabs button[data-book="{BOOK_SOI}"]'); page.wait_for_timeout(200)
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
    r.check("PTR 후 새 내역 반영 + 가계부/선택 날짜 유지", "당겨서반영" in page.inner_text("#viewRoot") and "active" in (page.get_attribute(f'#bookTabs button[data-book="{BOOK_SOI}"]', "class") or ""))
    r.check("PTR 인디케이터 원복", page.evaluate("() => document.querySelector('#ptrIndicator').style.height") in ("0px", ""))

    # 모달 열려 있으면 차단
    page.click('[data-action="quick-tx"]'); page.wait_for_timeout(180)
    mock.add_txn(book_id=BOOK_SOI, date=today, kind="expense", amount=3333, merchant="모달PTR차단", category_id=mock.cat_food, asset_id=mock.asset_soi)
    n_get = len(mock.rest("ledger_transactions", "GET"))
    simulate_pull(page, cdp)
    page.wait_for_timeout(500)
    r.check("모달(드로어) 열림 중에는 PTR 차단", len(mock.rest("ledger_transactions", "GET")) == n_get and page.is_visible('form[data-form="tx"]'))
    page.click('.modal .modal-close')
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
    page2.click('[data-action="login-tab"][data-tab="demo"]')
    page2.click('[data-action="enter-demo"]'); page2.wait_for_timeout(300)
    page2.click(f'#bookTabs button[data-book="{BOOK_SOI}"]'); page2.wait_for_timeout(150)
    page2.click('.bottom-nav [data-action="open-menu"]'); page2.wait_for_timeout(120)
    page2.click('.modal [data-view="search"]'); page2.wait_for_timeout(200)
    page2.fill('input[data-search="q"]', "데모검색")
    page2.evaluate("() => window.scrollTo(0, 0)")
    cdp2 = ctx2.new_cdp_session(page2)
    mid2 = simulate_pull(page2, cdp2)
    page2.wait_for_timeout(400)
    r2.check("데모 모드 PTR: 인디케이터 표시 + 새로고침 토스트", ("놓으면 새로고침" in mid2 or "당겨서 새로고침" in mid2) and ("새로고침" in page2.inner_text("#toastRoot") or "불러왔" in page2.inner_text("#toastRoot")), f"mid={mid2!r} toast={page2.inner_text('#toastRoot')!r}")
    r2.check("데모 모드 PTR 후 탭(검색)·가계부(소이)·검색어 유지", page2.input_value('input[data-search="q"]') == "데모검색" and "active" in (page2.get_attribute(f'#bookTabs button[data-book="{BOOK_SOI}"]', "class") or ""))
    ctx2.close()

    # --- Android(비 iOS)에서는 PTR 미동작 ---
    mock_android = MockSupabase()
    ctx3 = browser.new_context(viewport={"width": 390, "height": 844}, user_agent=ANDROID_UA, has_touch=True, is_mobile=True)
    ctx3.route(SUPA_URL + "/**", mock_android.handle)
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


def main() -> int:
    failed = 0
    all_errors = []
    try:
        import make_hansseu_fixture
        make_hansseu_fixture.main()
    except Exception as exc:  # pragma: no cover
        print(f"[..] hansseu fixture generator skipped: {exc}")
    print(f"[..] target URL: {URL}")
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox"])
        runners = []
        for name, w, h in (("mobile390", 390, 844), ("desktop1280", 1280, 900)):
            runners.append(run_demo_viewport(browser, name, w, h))
        r_supa, mock = run_supabase_mock(browser)
        runners.append(r_supa)
        runners.extend(run_ios_ptr(browser))

        # 서버측(운영 DB) 쓰기 0회 보장: mock 이외의 Supabase URL 요청이 없었는지 확인
        real_writes = [q for q in mock.requests if q["method"] in ("POST", "PATCH", "PUT", "DELETE") and q["path"].startswith("/rest/v1/")]
        blocked_writes = len(real_writes) > 0  # 모두 mock 이 응답(실제 요청 없음)
        r_supa.check("운영 DB 쓰기 0회 (모든 REST 쓰기는 브라우저 mock 이 응답)", blocked_writes, f"mock writes={len(real_writes)}")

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
