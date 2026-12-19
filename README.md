# couple-household · 부부 전용 가계부

부부가 함께 쓰는 가계부 1차 MVP 초안입니다. 기존 함쓰 가계부를 대체하는 것을 목표로 하며, **단일 HTML PWA + Supabase(Postgres/Auth/Edge Function)** 구조입니다.

- 앱 접속 주소(GitHub Pages): https://dmsgh5634-cell.github.io/couple-household/
- 데모 모드: Supabase 설정 없이 브라우저에서 바로 둘러볼 수 있음(`localStorage`에만 저장, 실제 DB에 아무것도 쓰지 않음)

## 저장소 구조

| 경로 | 내용 |
|---|---|
| `index.html` | 단일 파일 PWA(로그인 화면 · 데모 모드 · 달력/내역/자산/카드 실적·정산판/예산/통계/태그 리포트 · 문자 규칙 테스터 · Excel 백업/복원 골격) |
| `schema.sql` | Supabase Schema v1 — `ledger_*` 테이블, 함수, GRANT, RLS 정책, 초기 시드 |
| `supabase/functions/sms-ingest/index.ts` | Edge Function `sms-ingest` — 아이폰 단축어가 보낸 카드/은행 문자를 파싱해 거래로 기록 |
| `supabase/functions/sms-ingest/parser.ts` | 문자 파서 코어(외부 의존성 0, Edge Function·테스트·앱 문자 테스터가 공유) |
| `supabase/functions/sms-ingest/parser_test.ts` | 파서 단위 테스트 (`deno test supabase/functions/sms-ingest/parser_test.ts`) |
| `docs/EXCEL_IMPORTER_DESIGN.md` | 함쓰 가계부 Excel 백업 이관 설계(20컬럼 자동 매핑, 미리보기, 배치 단위 되돌리기) |
| `docs/IPHONE_SHORTCUT_GUIDE.md` | 아이폰 단축어로 카드 문자 자동 반영 설정 가이드 |

## 데이터베이스

- 모든 객체는 `ledger_` 접두어를 사용합니다(개인 Supabase 프로젝트 1개에 얹어 쓰는 전제, 기존 테이블과 충돌 없음).
- 주요 테이블: `ledger_members`(허가 계정 화이트리스트), `ledger_settings`, `ledger_books`, `ledger_categories`, `ledger_assets`, `ledger_cards`, `ledger_recurring_rules`, `ledger_import_batches`, `ledger_transactions`, `ledger_budgets`, `ledger_sms_rules`, `ledger_todos`, `ledger_memos`, `ledger_ingest_logs`
- `schema.sql` 은 여러 번 실행해도 안전(idempotent)하도록 작성되어 있으며, 기존 데이터를 drop/truncate 하는 구문은 없습니다. Supabase Dashboard → SQL Editor에서 전체를 1회 실행한 뒤, 파일 끝의 "최초 멤버 등록" 주석을 풀어 부부 계정의 `auth.users.id` 를 넣어 1회 실행합니다.

## 보안 원칙 — Supabase Auth + RLS

공개 저장소 클라이언트 화면 잠금(4자리 PIN 등) 방식은 쓰지 않습니다. 보안 경계는 **전적으로 PostgreSQL RLS + Edge Function 비밀 헤더**에 둡니다.

- **Supabase Auth**: 부부 2개 계정만 둡니다(비밀번호 로그인 / 매직링크).
- **화이트리스트(RLS)**: 모든 `ledger_*` 테이블의 RLS가 `ledger_members` 에 활성 상태로 등록된 `auth.uid()` 만 허용합니다. 목록에 없는 계정과 `anon` 롤은 아무 테이블에도 접근할 수 없습니다.
- **클라이언트 키**: 브라우저에는 `anon key`(공개)만 입력해 `localStorage` 에 저장합니다. `service_role` 키는 절대 클라이언트·문서·단축어에 넣지 않습니다.
- **sms-ingest Edge Function**: Supabase JWT 대신 `x-ingest-secret` 헤더를 타이밍 세이프 비교로 검증하고, `service_role` 키는 Supabase Edge Runtime 이 서버 안에서만 주입합니다. `ledger_ingest_logs` 는 멤버는 SELECT 만 가능하고 쓰기는 `service_role` 전용입니다.
- **Excel 가져오기**: 파일은 브라우저에서만 파싱하고 외부 서버에 업로드하지 않으며, DB 반영은 로그인한 멤버의 RLS 권한으로만 수행합니다. 가져온 배치는 `import_batch_id` 단위로 되돌릴 수 있습니다.

## 배포 전 체크리스트

- [ ] `schema.sql` 을 Supabase SQL Editor에서 실행하고 `ledger_members` 에 부부 계정을 등록했는가
- [ ] `auth.users` 에서 이메일 확인 등 Supabase Auth 설정(사이트 URL·리디렉트 URL에 Pages 주소 등록)을 마쳤는가
- [ ] `schema.sql` 적용 후 RLS 활성화와 `anon` 차단 GRANT 가 그대로 적용되었는지 확인했는가
- [ ] `supabase functions deploy sms-ingest --no-verify-jwt` 후 `supabase secrets set SMS_INGEST_SECRET=<32바이트 이상 임의 문자열>` 을 등록하고 재배포했는가
- [ ] `SMS_INGEST_SECRET` 은 단축어 헤더(`x-ingest-secret`)에만 넣었는가 (URL 쿼리 금지, `service_role` 키는 아이폰에 저장 금지)
- [ ] 저장소·문서·앱에 `service_role` 키, `sb_secret_`, 실제 토큰, 개인 이메일/전화번호, 실제 거래 내역이 없는지 확인했는가
- [ ] 앱의 Supabase 로그인 화면에 프로젝트 URL 과 `anon key` 를 직접 입력해 로그인을 확인했는가 (거래 CRUD 연동은 2차 작업)
- [ ] GitHub Pages 가 `main` 브랜치 `/` 에서 배포되는지 확인했는가
- [ ] Excel 가져오기: `schema.sql` 에 `ledger_import_commit` / `ledger_rollback_import` RPC를 추가하고 앱의 데모 import 로직을 RPC 호출로 교체 (2차 구현 — `docs/EXCEL_IMPORTER_DESIGN.md` §11)

## 1차 MVP 상태 메모

- 데모 모드는 브라우저 `localStorage` 기반으로 달력·내역·자산·카드 실적/정산판·예산·통계·태그 리포트·문자 규칙 테스터·Excel 백업/복원 골격까지 동작합니다.
- Supabase 로그인 화면은 실제 GoTrue REST 로그인(비밀번호/매직링크)까지 동작하지만, 거래 데이터 CRUD 연동은 2차 작업입니다.
- `docs/EXCEL_IMPORTER_DESIGN.md` 의 2차 구현 체크리스트에 남은 작업이 정리되어 있습니다.
