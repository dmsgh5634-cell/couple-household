# couple-household · 부부 전용 가계부

부부가 함께 쓰는 **0원 Supabase 가계부 웹앱**입니다. 기존 함쓰 가계부를 대체하는 것을 목표로 하며, **단일 HTML PWA + Supabase(Postgres/Auth/Edge Function)** 구조입니다.

- 앱 접속 주소(GitHub Pages): https://dmsgh5634-cell.github.io/couple-household/
- Supabase Project URL: `https://tyhbefdpywddqjhoaxvp.supabase.co` (공개 publishable key 는 로그인 화면에 기본값으로 채워져 있음 — 수정 가능)
- 가계부 4개: `소은가게부` · `고정지출` · `은호` · **`소이`**
- 데모 모드: Supabase 설정 없이 브라우저에서 바로 둘러볼 수 있음. 데이터는 `localStorage` 샌드박스에만 저장되어 실제 DB와 완전히 분리됩니다.

## 저장소 구조

| 경로 | 내용 |
|---|---|
| `index.html` | 단일 파일 PWA (빌드 산출물 — `src/` + SheetJS 인라인) |
| `src/index.template.html` | HTML + CSS 원본 템플릿 |
| `src/app.js` | 앱 스크립트 원본 (데모 모드 + Supabase 실제 DB CRUD·동기화·iOS PTR·Excel 가져오기) |
| `src/xlsx.full.min.js` | SheetJS CE 0.20.3 (Apache-2.0, 인라인용) |
| `scripts/build_index.py` | `src/` → `index.html` 단일 파일 빌드 |
| `scripts/verify_sql.py` · `verify_sql_runtime.py` | `schema.sql` 정적 검증(pglast) + PGlite(PostgreSQL 17) 실제 실행·RLS·제약·시드 검증 |
| `scripts/verify_parser.py` | 문자 파서(TypeScript) 컴파일 + 단위 테스트 |
| `scripts/verify_ui.py` | Playwright 390px/1280px UI 검증 (데모 + Supabase 네트워크 mock + iOS PTR) |
| `scripts/make_hansseu_fixture.py` · `scripts/fixtures/` | 실제 함쓰가계부 20컬럼 샘플 픽스처(.xlsx) 생성 |
| `schema.sql` | Supabase Schema v2 — `ledger_*` 테이블·함수·GRANT·RLS·시드(가계부 4개, 분류 44개, 카드 3개) |
| `supabase/functions/sms-ingest/index.ts` | Edge Function `sms-ingest` — 아이폰 단축어가 보낸 카드/은행 문자를 파싱해 거래로 기록 |
| `supabase/functions/sms-ingest/parser.ts` | 문자 파서 코어(외부 의존성 0, Edge Function·테스트·앱 문자 테스터가 공유) |
| `supabase/functions/sms-ingest/parser_test.ts` | 파서 단위 테스트 (`deno test supabase/functions/sms-ingest/parser_test.ts`) |
| `docs/EXCEL_IMPORTER_DESIGN.md` | 함쓰 가계부 Excel 이관 설계(20컬럼 자동 매핑, 미리보기, 배치 단위 되돌리기) |
| `docs/IPHONE_SHORTCUT_GUIDE.md` | 아이폰 단축어로 카드 문자 자동 반영 설정 가이드 |

빌드: `python3 scripts/build_index.py` → `index.html` 재생성.

## 앱 기능 (2차 — 실제 Supabase DB 연동)

- **로그인 화면**: Project URL·Publishable key(publishable/anon, 공개 키) 기본값 프리필. **이메일 + 비밀번호 로그인**을 기본으로 강조하며, 매직링크는 무료 플랜 메일 발송 한도(`email rate limit exceeded`) 안내와 함께 보조 버튼으로 제공. `데모로 둘러보기`는 완전히 분리된 `localStorage` 샌드박스.
- **실제 DB CRUD**: 로그인 상태에서는 데모 데이터를 섞지 않고 `Authorization: Bearer <access_token>` + `apikey: <publishableKey>` 헤더로 `ledger_books`, `ledger_categories`, `ledger_assets`, `ledger_cards`, `ledger_transactions`, `ledger_budgets`, `ledger_recurring_rules`, `ledger_sms_rules`, `ledger_todos`, `ledger_memos`, `ledger_import_batches`, `ledger_members`, `ledger_settings` 를 읽고 씁니다. 신규 행은 클라이언트 UUID v4로 생성되며, 변경분은 테이블별 upsert / 삭제로 반영됩니다.
- **세션 관리**: `refresh_token` 자동 갱신 — 만료 임박 시(사전 갱신) 또는 REST 401 응답 시 1회 재발급 후 원래 요청을 재시도합니다. 갱신 실패 시 세션을 지우고 로그인 화면으로 돌아갑니다.
- **부부 실시간 동기화**: 탭 복귀(`visibilitychange`)·창 포커스·온라인 복귀 시 즉시 재조회 + **10초 백그라운드 폴링**. 모달·폼 입력 중에는 덮어쓰기를 보류하고 닫힌 뒤 반영하며, 현재 탭·가계부·선택 날짜·검색어 상태는 유지합니다.
- **가계부 4개**: `소은가게부` · `고정지출` · `은호` · `소이` — 상단 가계부 드롭다운(모바일 390px)과 데스크탑 사이드 탭, 거래 입력·예산·고정비·Excel 가져오기의 가계부 선택 모두 4개가 동적으로 들어갑니다.
- **모바일 홈/탭 레이아웃 개편 (390px)**: 상단 슬림 헤더(가계부 드롭다운·검색) · 연월 바(`‹ 26년 12월 ›` · 월 시작일 기준 기간) · 서브 탭(`달력·일일·자산·카드·예산` + `TODO·메모`) · 월 요약 1줄 바(`표기옵션`: 순수 지출·저축/종신보험 제외·항목 표시) · 컴팩트 달력과 달력 바로 아래 선택 날짜 내역 즉시 표시(원형 아이콘·실선 분류 배지·점선 태그 배지·금액·등록자명) · 하단 5칸 내비게이션(`홈·통계·중앙 +·태그보고서·더보기`, 중앙 + 돌출 원형 버튼). 데스크탑 1280px는 사이드바와 병행해 호환됩니다.
- **신규 내역 입력 (+)**: 모바일 390px 풀스크린 화면 — 날짜 화살표(`‹ 2026/12/16 ›`, 선택 날짜 기본값), `지출 ⌄ 추가` 드롭다운으로 지출/수입/이체 전환, 지출 시 `할부` 개월 선택, DB 분류·최근 태그 기반 `즐겨 찾는 태그` 칩, 하단 커스텀 계산기 키패드(사칙연산 `=`·`OK`, `키보드 전환`), 내용·태그·메모 입력 시 키패드 자동 숨김/금액칸 탭 시 복귀.
- **기록**: 달력(월별 일간 수입·지출·합계, 데스크탑 주간 합계) · 일일 내역 · 검색 · 자산 · 카드 실적/즉시결제 정산판 · 예산 · 통계 · 태그 리포트.
- **문자 규칙**: 제외/치환 규칙 관리 + 문자 인식 테스터(`현대 네이버` → `은호네이버` 즉시결제 매칭 포함, `sms-ingest/parser.ts` 와 동일 규칙).
- **Excel 백업/가져오기**: .xlsx 백업 내보내기, 실제 함쓰가계부 20컬럼 가져오기(미리보기 → `ledger_import_batches` 기록 → 청크 `INSERT`(ingest_hash 중복 검사 포함) → `import_batch_id` 기준 되돌리기). 로그인 상태에서는 실제 DB에, 데모에서는 localStorage에 반영됩니다.
- **iOS 전용 당겨서 새로고침(Pull-to-refresh)**: 아이폰/iPad Safari 및 홈 화면 PWA에서만 동작. 모달·드로어가 열려 있거나 스크롤이 최상단이 아니면 차단되며, 놓으면 Supabase 최신 데이터를 즉시 재조회하고 현재 상태를 유지합니다.

## 데이터베이스

- 모든 객체는 `ledger_` 접두어를 사용합니다(개인 Supabase 프로젝트 1개에 얹어 쓰는 전제, 기존 테이블과 충돌 없음).
- 주요 테이블: `ledger_members`(허가 계정 화이트리스트), `ledger_settings`, `ledger_books`, `ledger_categories`, `ledger_assets`, `ledger_cards`, `ledger_recurring_rules`, `ledger_import_batches`, `ledger_transactions`, `ledger_budgets`, `ledger_sms_rules`, `ledger_todos`, `ledger_memos`, `ledger_ingest_logs`
- `schema.sql` 은 여러 번 실행해도 안전(idempotent)하도록 작성되어 있으며, 기존 데이터를 drop/truncate 하는 구문은 없습니다.
- **v2 변경**: `ledger_books` 시드에 `소이`(`11111111-1111-4111-8111-111111111104`, `sort_order 4`, `#be185d`) 추가 · `ledger_transactions` 에 `installment_label`, `sub_currency`, `sub_rate`, `sub_amount`, `registrant` 컬럼 멱등 추가 · 은호네이버(`issuer='네이버페이'`) ↔ `현대 네이버` 승인 문자 매칭 주석.
- **운영 DB에 적용하려면**: Supabase Dashboard → SQL Editor 에서 최신 `schema.sql` 전체를 다시 실행하세요(멱등). 그러면 `소이` 가계부와 거래 확장 컬럼이 추가됩니다. 앱은 확장 컬럼이 없는 v1 DB에서도 자동으로 감지해 기본 컬럼만으로 동작합니다.

## 보안 원칙 — Supabase Auth + RLS

공개 저장소 클라이언트 화면 잠금(4자리 PIN 등) 방식은 쓰지 않습니다. 보안 경계는 **전적으로 PostgreSQL RLS + Edge Function 비밀 헤더**에 둡니다.

- **Supabase Auth**: 부부 2개 계정만 둡니다(이메일+비밀번호 로그인 기본 / 매직링크 보조).
- **화이트리스트(RLS)**: 모든 `ledger_*` 테이블의 RLS가 `ledger_members` 에 활성 상태로 등록된 `auth.uid()` 만 허용합니다. 목록에 없는 계정과 `anon` 롤은 아무 테이블에도 접근할 수 없습니다(비로그인 GET 은 401).
- **클라이언트 키**: 브라우저에는 공개 `publishable key`(anon)만 사용합니다. `service_role` 키는 절대 클라이언트·문서·단축어에 넣지 않습니다.
- **세션 저장**: 로그인 후 access/refresh 토큰은 이 브라우저의 `localStorage`(`couple-ledger-session-v1`)에 저장되며, 로그아웃 시 지워집니다.
- **sms-ingest Edge Function**: Supabase JWT 대신 `x-ingest-secret` 헤더를 타이밍 세이프 비교로 검증하고, `service_role` 키는 Supabase Edge Runtime 이 서버 안에서만 주입합니다. `ledger_ingest_logs` 는 멤버는 SELECT 만 가능하고 쓰기는 `service_role` 전용입니다.
- **Excel 가져오기**: 파일은 브라우저에서만 파싱하고 외부 서버에 업로드하지 않으며, DB 반영은 로그인한 멤버의 RLS 권한으로만 수행합니다. 가져온 배치는 `import_batch_id` 단위로 되돌릴 수 있습니다.

## 배포 전 체크리스트

- [ ] `schema.sql`(v2)을 Supabase SQL Editor에서 다시 실행하고 `ledger_members` 에 부부 계정을 등록했는가 (`소이` 가계부·거래 확장 컬럼 확인)
- [ ] `auth.users` 에서 이메일 확인 등 Supabase Auth 설정(사이트 URL·리디렉트 URL에 Pages 주소 등록)을 마쳤는가
- [ ] `schema.sql` 적용 후 RLS 활성화와 `anon` 차단 GRANT 가 그대로 적용되었는지 확인했는가 (비로그인 REST GET 이 401)
- [ ] `supabase functions deploy sms-ingest --no-verify-jwt` 후 `supabase secrets set SMS_INGEST_SECRET=<32바이트 이상 임의 문자열>` 을 등록하고 재배포했는가
- [ ] `SMS_INGEST_SECRET` 은 단축어 헤더(`x-ingest-secret`)에만 넣었는가 (URL 쿼리 금지, `service_role` 키는 아이폰에 저장 금지)
- [ ] 저장소·문서·앱에 `service_role` 키, `sb_secret_`, 실제 토큰, 개인 이메일/전화번호, 실제 거래 내역이 없는지 확인했는가
- [ ] 앱의 Supabase 로그인 화면(기본값 prefill)에서 이메일+비밀번호로 로그인하고 실제 `ledger_*` 동기화를 확인했는가
- [ ] GitHub Pages 가 `main` 브랜치 `/` 에서 배포되는지 확인했는가
- [ ] 아이폰 Safari·홈 화면 PWA 에서 아래로 당겨 새로고침이 동작하는지 확인했는가

## 검증 방법

```bash
python3 scripts/build_index.py
python3 scripts/verify_sql.py
python3 scripts/verify_parser.py
PLAYWRIGHT_BROWSERS_PATH=/workspace/.pw-browsers \
LD_LIBRARY_PATH=/workspace/.pw-libs/extracted/usr/lib/x86_64-linux-gnu:/workspace/.pw-libs/extracted/lib/x86_64-linux-gnu \
python3 scripts/verify_sql_runtime.py
PLAYWRIGHT_BROWSERS_PATH=/workspace/.pw-browsers \
LD_LIBRARY_PATH=/workspace/.pw-libs/extracted/usr/lib/x86_64-linux-gnu:/workspace/.pw-libs/extracted/lib/x86_64-linux-gnu \
python3 scripts/verify_ui.py          # 로컬 index.html
LEDGER_URL=https://dmsgh5634-cell.github.io/couple-household/ python3 scripts/verify_ui.py   # 라이브 페이지
```

`verify_ui.py` 의 Supabase 연동 검증은 모두 브라우저 네트워크 mock 으로 수행하며 **운영 DB에는 어떤 쓰기도 하지 않습니다**(비로그인 GET 401 확인만 실제로 수행).
