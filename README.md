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
| `scripts/verify_ui.py` | Playwright 390px/1280px UI 검증 (데모 + Supabase 네트워크 mock + iOS PTR) — **보고서 분류별 추이(category_trend) 그래프 단독(SVG 세로 막대·추세선·포인트·금액 요약 라벨·월 라벨·전월 대비 compact 라벨·탭 드릴다운, 기존 월별 행 목록 제거)·분류 필터·기간 3m/6m/12m/all/mont·모바일 가로 스크롤(카드 안)** · **통계 도넛 바깥 지시선(꺾은선)+외부 2줄 라벨(분류명/%)·좌우 충돌 보정·가운데 금액 구멍 맞춤·범례 제거·분류별 지출 목록 2줄/인라인 드릴다운** · **보고서 리포트 삭제 후 재생성 방지·지표 탭 자동 전환** · **보고서 분류별 지출 카드 2줄 레이아웃**(390px: 1줄 아이콘+대분류·소분류 잘림 0 / 금액·%·N건 · 2줄 전 폭 막대바 · 겹침 0) · **전역 `.bar-track`/`.bar-fill` `display:block`+실제 채움 폭 비례** · **고정 금액 규칙 카드 3줄 레이아웃 정렬**(짧은/긴 규칙명 카드 액션 버튼 x/y 일치 · 줄 구조 · 겹침 0 · 가로 넘침 0) · **은호·소이 미정산/정산 완료 합산 표시**(달력·일일 상단 월 요약 바로 아래 미정산/정산 완료 건수·합계 · 월 전환 재계산 · 정산 체크 토글 즉시 갱신 · 미정산/정산 완료 모아보기 팝업) · **고정 금액 반복 규칙 매월 자동 반영**(자동 반영 조건 `is_active`·`auto_post`·`day_of_month` 말일 보정·`start_month`/`interval_months`/`end_month` 주기 · 중복 방지 2종 · `auto_post`/`is_active` 토글 · `이번 달 고정지출 반영` 버튼/토스트 · mock `POST /rest/v1/ledger_transactions`(`source='recurring'`) · 재로드 중복 미발생 · `고정` 배지 미표시) · 문자 키워드 가계부 자동 이동 규칙 CRUD·우선순위 ↑↓·문자 테스터 미리보기 · 내역 출처 배지(`문자`·`엑셀`·`고정`) 제거 · 보고서 카드별·분류별 내역 팝업(카드/대분류/소분류 탭 → 내역 목록 → 내역 수정/삭제 즉시 반영) · 시간(선택) 입력칸 iOS 넘침 보정 · 통계 강화·태그 리포트 커스텀 그룹/리포트·선택 모드 일괄 변경/삭제·태그 속성/일괄 조정/기준정보/2단계 초기화·복합 검색·TODO/메모 실DB CRUD 포함 |
| `scripts/make_hansseu_fixture.py` · `scripts/fixtures/` | 실제 함쓰가계부 20컬럼 샘플 픽스처(.xlsx) 생성 |
| `schema.sql` | Supabase Schema v2 — `ledger_*` 테이블·함수·GRANT·RLS·시드(가계부 4개, 분류 44개, 카드 3개) + 멱등 `supabase_realtime` publication 활성화(섹션 19) |
| `supabase/functions/sms-ingest/index.ts` | Edge Function `sms-ingest` — 아이폰 단축어가 보낸 카드/은행 문자를 파싱해 거래로 기록 |
| `supabase/functions/sms-ingest/parser.ts` | 문자 파서 코어(외부 의존성 0, Edge Function·테스트·앱 문자 테스터가 공유) |
| `supabase/functions/sms-ingest/parser_test.ts` | 파서 단위 테스트 (`deno test supabase/functions/sms-ingest/parser_test.ts`) |
| `docs/EXCEL_IMPORTER_DESIGN.md` | 함쓰 가계부 Excel 이관 설계(20컬럼 자동 매핑, 미리보기, 배치 단위 되돌리기) |
| `docs/IPHONE_SHORTCUT_GUIDE.md` | 아이폰 단축어로 카드 문자 자동 반영 설정 가이드 |

빌드: `python3 scripts/build_index.py` → `index.html` 재생성.

## 앱 기능 (22차 — 문자 파서 마스킹 이름(이*호) 소유자 인식 · 삼성4050승인 카드 매칭, 2026-12-21)
- **마스킹된 소유자 이름 자동 인식**: `sms-ingest/parser.ts` 와 앱 내 `문자 테스터`(`SmsJs`)의 `detectOwnerFromText` 에 마스킹 이름 판별을 추가했습니다. `이*호`·`이○호`·`이O호`·`이ㅇ호` → `은호`, `이*이`·`이○이` → `소이` 처럼 소유자 풀네임(이은호·이소이)과 글자 수가 같고 마스킹 자리를 뺀 글자가 1글자 이상 일치하며 **유일하게 매칭될 때만** 소유자를 판별합니다(`이**`처럼 모호하면 `null` 보류). 문자 안의 일반 이름(`은호`/`소이`/`이은호`/`이소이`) 감지와 요청 본문 `owner` 최우선 규칙은 그대로 유지됩니다.
- **카드사 감지 — 카드 헤더/승인 문맥 우선**: `삼성4050승인 이*호 ... 11/26 23:32 네이버페이` 문자에서 가맹점 `네이버페이`의 `네이버`가 카드사로 오인되던 문제를 고쳤습니다. `네이버페이`는 문장 시작 또는 `[네이버페이]` 대괄호 헤더일 때만 강한 카드사 신호로 보고, `삼성4050승인` 같은 카드사 승인 패턴을 우선합니다. `삼성4050`처럼 승인 키워드 앞에 붙은 4자리도 `card_last4`(`4050`)로 추출합니다. 가맹점 꼬리가 `네이버페이`뿐일 때는 가맹점명으로 보존합니다.
- **카드 매칭 우선순위**: ① `last4` 일치 카드 최우선(여러 장이면 소유자 일치 우선) → ② 카드사(`삼성`) + 소유자(`은호`) 일치 → ③ 후보 1장 → ④ 소유자 일치 → 정렬 순. 카드사 신호 없이 가맹점명의 `네이버` 키워드만으로 다른 사람 카드(`소이네이버` 등)를 매칭하지 않습니다.
- **검증 추가**: `scripts/verify_parser.py`(parser_test.ts 131건)에 제보 문자 전체 파싱(카드사 삼성 · 끝4자리 4050 · 소유자 은호 · 가맹점 네이버페이 · 은호삼성 high), 4050 카드가 없을 때 은호삼성 우선, 삼성 카드 미등록 시 `card=null`, 마스킹 이름 변형 7건을 추가했습니다. `scripts/verify_ui.py` `demo`(390/1280)의 문자 테스터에 임시 카드 3장(은호삼성 4050·소이삼성·소이네이버)을 추가해 제보 문자의 소유자·카드사·끝4자리·가맹점·매칭 카드(`은호삼성 high`), 끝4자리 없는 경우의 소유자 기반 매칭, `이*이 → 소이` 매칭을 검증하고 카드를 삭제해 원상 복원합니다.
- **배포 메모**: `src/app.js` → `index.html` 재빌드, `supabase/functions/sms-ingest/parser.ts` · `parser_test.ts` 수정, `schema.sql` 무수정. **운영 `sms-ingest` Edge Function에는 재배포(`supabase functions deploy sms-ingest --no-verify-jwt`)가 필요합니다**(웹앱의 문자 테스터는 재빌드만으로 반영). 운영 DB 쓰기 0회.

## 앱 기능 (21차 — 카드 탭 카드 클릭 → 카드별 사용 내역 팝업, 2026-12-21)
- **카드 탭(홈 → 카드 · PC 사이드바 카드) 카드 행 클릭 → 사용 내역 팝업**: `카드 실적`의 각 카드 행(`소이신한`·`은호현대`·`은호네이버`·`은호에너지`·`은호롯데` 등 활성 카드)을 누르면 보고서와 같은 `#catDrillModal` 팝업이 열려 **해당 카드로 결제한 내역**을 보여줍니다. 기준은 카드 탭 사용액 집계와 동일한 **현재 표시 월 · 카드 실적 기간(`perfStartDay`) · 전체 가계부 합산 · 지출만 · 해당 카드**이며, 팝업 헤더에 카드명·건수·합계, 기간 안내(`2026년 12월 · 2026-12-01 ~ 2026-12-31 · 전체 가계부 합산`)를 표시하고 거래는 날짜·시간 최신순입니다. 상단 월 이동으로 다른 달을 보고 있으면 그 달 기준으로 집계·팝업이 일치합니다.
- **내역 수정·삭제 즉시 반영**: 팝업 안의 거래를 누르면 기존 `내역 수정` 모달(`#txEditModal`)이 바로 열리고, 수정 저장·삭제 후 카드 내역 팝업과 카드 탭 카드 행의 사용액(진행률 포함)이 즉시 갱신됩니다. 팝업을 닫으면 카드 탭으로 돌아갑니다.
- **클릭 가능 표시**: 카드 행에 `cursor: pointer` · 호버/터치 배경 피드백 · 우측 `›` 표시 · `role="button"`/`tabindex="0"` · 키보드 Enter/Space 활성화를 적용했습니다.
- **검증 추가(`scripts/verify_ui.py`)**: 새 `cardtab` 그룹(모바일390 · 데스크탑1280)에서 카드 행 클릭 가능 UI, 카드 탭 사용액과 팝업 건수·합계·목록 일치(수입·다른 달 제외), 기간 안내, 내역 수정 모달 연결, 수정·삭제 후 팝업·카드 행 즉시 갱신, 즉시결제 카드(은호네이버), 키보드 Enter, 이전 달 이동 기준 일치, 가로 넘침 0을 검증합니다.
- **배포 메모**: `src/app.js` · `src/index.template.html` → `index.html` 재빌드만 수행했습니다. `sms-ingest` Edge Function·`schema.sql` 무변경, 운영 DB 쓰기 0회.

## 앱 기능 (20차 — 남은 안내 문구 제거 · 모든 탭 카드 상단 겹침 완전 수정, 2026-12-21)
- **보고서 · 통계 화면의 불필요한 안내/설명 문구 제거**: 보고서 화면 상단의 긴 유형 안내 문단(`유형 탭에서 선택한 보고서만 봅니다… ledger_settings.extra에 저장되며…`)을 삭제했습니다. 통계 화면에서도 하단 기준 문구(`통계는 선택한 가계부 · 기간 기준입니다` / `추이는 … 기준입니다`), 목록 카드 안내(`항목을 탭하면 거래 내역을 보여줍니다`), 추이 부제(`월별 수입 · 지출 · 이체`), 도넛 가운데 가계부명 줄, 상단 카드 오른쪽 가계부명 note를 정리해 핵심 수치·라벨·버튼만 남겼습니다.
- **모든 탭(홈·통계·보고서·더보기) 카드 상단 겹침 완전 해결**:
  - `.view-root` 상단 패딩을 10px로 두어 **어떤 탭에서도 첫 카드/메뉴가 상단 바(.topbar)에 붙거나 테두리가 겹치지 않도록** 했습니다(통계 전용 `margin-top` 의존 제거 — 보고서·더보기·일일·예산 등 모든 화면 공통).
  - 통계 월 헤더 카드의 이중 `position: sticky`(및 `--topbar-h` JS 측정)를 제거해 iOS Safari 에서 sticky 오프셋이 어긋나 상단 바와 겹치는 원인을 없앴습니다(이제 스크롤 시 모든 카드는 불투명한 상단 바 뒤로 자연스럽게 지나갑니다).
  - `body`의 `overflow-x: hidden` 잔존 규칙을 제거하고 `overflow-x: clip` 만 유지해 `sticky` 가 깨지지 않게 했습니다. 상단 바는 완전 불투명 `#ffffff` + `z-index: 50` + `isolation: isolate`(하단 탭바 40·모달 100·PTR 60 사이)로 유지했습니다.
- **검증 추가(`scripts/verify_ui.py`)**: `demo`(모바일390·데스크탑1280)에서 보고서 안내 문단 제거 · 통계 남은 안내 문구 0 · 스크롤 `0/120/300` 마다 상단 바 불투명(`alpha=1`)·최상위 z-index·`elementFromPoint` 로 상단 바 위로 카드가 올라오지 않음 · 첫 카드 10px 여유 · **홈(달력·일일·자산·카드·예산·검색) · 통계 · 보고서 · 더보기(메뉴 + 하위 6개 화면)** 전수 상단 겹침 0을 검증합니다. `fb8` 통계 상단 카드 검사와 `ui7` z-index 기준(30→50), `tabbar` view-root 패딩 정규식도 새 사양으로 갱신했습니다.
- **배포 메모**: `src/app.js` · `src/index.template.html` → `index.html` 재빌드만 수행했습니다. `sms-ingest` Edge Function·`schema.sql` 무변경, 운영 DB 쓰기 0회.

## 앱 기능 (19차 — 통계 저축·종신보험 제외 제거 · 상단 컨트롤 재배치 · 상단 겹침 수정, 2026-12-21)
- **‘종신저축 제외’ 옵션 제거**: 통계 화면의 `저축·종신보험 포함 | 제외` 토글과 저축성 분류 자동 제외 로직을 삭제해, 종신보험·적금·청약 등 저축 플래그 분류도 다른 지출과 똑같이 통계 지출 합계·추이에 포함됩니다(가운데 라벨은 항상 `총 지출`). 요약 바 표기옵션에서도 `순수 지출`·`저축/종신보험 제외` 항목을 정리해 `수입 · 지출 · 합계`만 남겼고, 예산 화면의 저축 제외 집계도 일반 지출 기준으로 통일했습니다. 설정 → 분류 관리의 `저축 표시/해제` 버튼·배지·체크박스도 없앴습니다(기존 분류의 `savings` 데이터와 Supabase `is_savings_or_insurance` 값은 그대로 보존).
- **통계 상단 컨트롤 재배치**: `분류 | 추이` 세그먼트 오른쪽에 `분류그룹 | 분류` 세그먼트를 나란히 배치하고, 이어서 `지출 | 수입 | 이체`를 같은 줄에 두어 상단 필터 카드를 2줄(월 헤더 + 컨트롤 1줄)로 컴팩트하게 정리했습니다. 모바일 390px·PC 1280px 모두 한 줄에서 줄바꿈·글자 잘림·가로 넘침 없이 표시됩니다.
- **`2026년 12월 통계` 카드 상단 겹침 수정**: 통계 상단 월 헤더 카드가 상단 가계부 바(`.topbar`)에 붙어 테두리가 겹쳐 보이던 문제를 고쳤습니다. 상단 바 아래 10px 여유를 두고, 월 헤더 카드를 상단 바 바로 아래(`top: calc(var(--topbar-h) + 10px)`)에 **sticky 고정**해 스크롤 중에도 상단 바에 가리거나 겹치지 않으며 도넛·목록만 그 아래로 지나갑니다(상단 바 불투명 흰 배경·z-index 30 > 카드 25).
- **검증 추가(`scripts/verify_ui.py`)**: `demo`(390/1280) — 저축·종신보험 제외 토글 제거, 분류그룹/분류 세그먼트의 분류/추이 오른쪽 같은 줄 배치·넘침 0, 스크롤 전 상단 바·월 헤더·도넛 카드 세로 겹침 0, 스크롤 후 월 헤더 고정(겹침 0·상단 바 불투명), 고정지출 가계부에서 저축성 분류 포함 합계 일치. `fb8`(390/1280) — 상단 카드 2줄·토글 제거·컨트롤 순서·겹침 0. 표기옵션·통계 토글 테스트도 새 사양으로 갱신했습니다.
- **배포 메모**: `src/app.js` · `src/index.template.html` → `index.html` 재빌드만 수행했습니다. `sms-ingest` Edge Function·`schema.sql` 무변경, 운영 DB 쓰기 0회.

## 앱 기능 (18차 — 하단 탭바 위치 조정(홈 인디케이터 회피) · 미니멀 선형 SVG 탭 아이콘, 2026-12-21)
- **모바일 하단 탭바를 홈 인디케이터 위로 띄움**: 전체 폭 바닥 고정 바를 **좌우 10px 여백의 플로팅 라운드 바**(`bottom: calc(12px + env(safe-area-inset-bottom, 0px))` · `border-radius: 22px` · 옅은 그림자)로 변경해, `env(safe-area-inset-bottom)`이 0으로 잡히는 모바일 브라우저에서도 탭 라벨이 화면 밑단·iOS 홈 인디케이터에 가리지 않게 했습니다. 본문 스크롤 하단 패딩(`.view-root` `calc(112px + env(safe-area-inset-bottom, 0px))`)과 토스트 위치(`calc(88px + env(...))`)도 높아진 탭바·돌출 `+` 버튼에 맞춰 함께 조정했습니다. PC(≥1024px) 좌측 사이드바 레이아웃은 그대로입니다.
- **하단 탭·사이드바 아이콘을 미니멀 선형 SVG로 교체**: 알록달록한 이모지(🏠·📊·🏷️·☰ 및 사이드바 이모지) 대신 `currentColor` 기반 1.8px 선 굵기(stroke)의 단순 SVG 아이콘(홈·통계·보고서·더보기, 사이드바 달력·일일 내역·통계·보고서·자산·카드·예산·TODO·메모·설정 관리·검색)으로 통일했습니다. 활성 탭은 앱 포인트 컬러(`--accent`)에 선 굵기 2.1px, 비활성 탭은 차분한 회색(`--muted`)으로 표시됩니다.
- **검증 추가(`scripts/verify_ui.py` `tabbar` 그룹)**: 모바일 390px에서 탭바 하단 여백·플로팅 라운드·라벨 하단이 화면 바닥에서 16px 이상 위인지, SVG 아이콘 4개(fill:none·currentColor·1.8~2.1px·이모지 0), 활성/비활성 색, 최하단 스크롤 시 본문·`+` 버튼 가림 0, PC 1280 사이드바 SVG 아이콘 통일을 검증합니다.
- **배포 메모**: `src/app.js` · `src/index.template.html` → `index.html` 재빌드만 수행했습니다. `sms-ingest` Edge Function·`schema.sql` 무변경, 운영 DB 쓰기 0회.

## 앱 기능 (17차 — 분류별 추이 그래프 축소 · 보고서 카드 가로 캐러셀 · PC 함쓰 스타일 레이아웃, 2026-12-21)
- **분류별 추이(category_trend) 그래프 컴팩트 높이**: `svg.ct-chart` 높이를 기존 200px에서 **116px(약 1/3)**로 줄이고 막대 영역을 124px → **52px**로 축소했습니다. 금액 pill(14px)·월 라벨(9.5px)·전월 대비(7.6px)·막대·추세선/포인트 간격을 다시 잡아 줄어든 높이에서도 겹침 없이 읽히고, 데스크탑에서는 그래프 영역을 폭 640px 안에 적당히 키워(128px) 보여 줍니다.
- **보고서 리포트 카드 가로 스와이프 캐러셀**: `보고서` 탭(`분류별`·`카드별`·`태그별`)의 그룹 안 리포트를 세로로 쌓지 않고 **가로 scroll-snap 스와이프 카드**로 바꿨습니다. 한 화면에 카드 1장(카드 폭 = 트랙 폭), 위쪽 리포트 이름 칩 + `<` `>` 버튼 + `1 / N` 위치, 아래 페이지 인디케이터 점을 표시하고, 카드 높이는 현재 보이는 카드에 맞춰 늘어납니다(다른 카드 때문에 세로로 길어지지 않음). 리포트를 추가하면 새 카드로 자동 포커스되고, 편집·순서 변경·삭제·그래프 막대 드릴다운(`#catTrendDrillPanel`)·분류별/카드별 내역 팝업은 그대로 동작합니다. 한 장뿐이면 컨트롤 없이 기존처럼 단일 카드로 보입니다.
- **PC(≥1024px, 1280px) 함쓰 가계부 스타일 레이아웃**:
  - **왼쪽 사이드바 252px 고정**: 앱 타이틀 · 가계부 4개 전환 · `＋ 내역 추가` · 메인 메뉴(`달력` · `일일 내역` · `통계` · `보고서` · `자산` · `카드` · `예산` · `TODO·메모`) · **설정·관리 바로가기**(`분류 관리` · `태그 관리` · `자산·카드 관리` · `고정 금액 관리` · `문자 자동화/테스터` · `검색` · `기준정보·데이터 상태`) · `설정 · 더보기`.
  - **넓은 메인 워크스페이스(달력으로 시작)**: 간격을 넓힌 큰 달력 셀(높이 112px)에 날짜별 수입/지출 금액과 **주요 내역 2건 요약**을 표시하고, `2026년 12월` 타이틀과 정돈된 연월 바·월 요약(수입·지출·합계·표기옵션)을 보여 줍니다.
  - **우측 선택일 상세 패널**: 날짜를 클릭하면 달력 오른쪽 고정(sticky) 패널에 해당 날짜의 상세 내역과 빠른 추가/수정이 표시되고, 주간 합계·TODO·메모는 달력 아래 2열로 배치됩니다.
  - 모바일 390px 하단 5탭·레이아웃은 기존과 동일합니다. 달력 그리드는 드래그 시 텍스트 선택이 생기지 않도록 `user-select:none`을 적용해 좌우 스와이프 월 이동이 안정적입니다.
- **배포 메모**: `src/app.js` · `src/index.template.html` → `index.html` 재빌드만 수행했습니다. `sms-ingest` Edge Function·`schema.sql` 무변경, 운영 DB 쓰기 0회.

## 앱 기능 (16차 — 보고서 분류별 추이 · 통계 도넛 외부 지시선 라벨, 2026-12-21)
- **보고서 → 분류별 → `분류별 추이`(category_trend)**: `＋ 리포트 추가`의 지표 선택에 `분류별 추이 — 월별 변화`를 추가했습니다. 선택한 기간(`이번 달`·`최근 3개월`·`최근 6개월`·`최근 12개월`·`전체`)의 **월별 지출 합계·전월 대비 증감(▲/▼/0%)**을 카드 상단 **SVG 그래프 한 개**로 보여 줍니다 — 세로 막대(최대 금액 비례) + 추세선 + 포인트, 막대 위 금액 요약 라벨(`2만` 등), 아래 월 라벨(`10월`·`11월`·`12월`)과 전월 대비 compact 라벨(`▲신규`·`▼29%`·`0%`·`▲1천`), 이번 달·선택 달 강조 배경. 기존 월별 가로 막대 목록(`.ct-row`/`.bar-track`/`.bar-fill`)은 제거했습니다. 막대·포인트를 탭하면 해당 월 인라인 상세(`#catTrendDrillPanel` — 분류별 집계 + 거래 내역)가 그래프 바로 아래 열리고, 다시 탭하거나 `닫기`로 닫힙니다. `이번 달`을 골라도 기준월 포함 최근 6개월 그래프를 표시합니다. 12개월·전체처럼 월이 많으면 카드 안 가로 스크롤로 최근 달(오른쪽 끝)부터 보여 주고 문서 가로 넘침은 없습니다.
- **분류 필터**: 리포트 모달의 `분류 필터`에서 `전체 분류` · 대분류 전체(예: `식비 전체`) · 소분류 하나(예: `식비 · 외식`)를 고를 수 있고, `rp.categoryGroup` · `rp.categoryId` · `rp.categoryName`으로 `ledger_settings.extra.tagReports`에 저장됩니다(헤더에 선택 분류 배지 표시). 기존 `태그 필터`·`카드 태그 제외`도 분류별 추이에 동일하게 적용되며 헤더에 `카드 태그 제외` 배지를 표시합니다.
- **월별 상세**: 지출이 있는 월 행을 탭하면 카드 안에 해당 월의 **분류별 지출 집계 + 거래 내역** 인라인 패널(`#catTrendDrillPanel`)이 열리고 `닫기` 버튼으로 닫힙니다. 모바일 390px·데스크탑 1280px 모두 겹침·가로 넘침 0입니다.
- **통계 도넛 바깥 지시선 + 외부 2줄 라벨**: 조각 안 기울어진 글씨 대신 각 조각 바깥으로 **꺾은 지시선(polyline + 조각 색 점)**을 긋고, 바깥쪽에 **1줄 분류명 / 2줄 퍼센트**를 수평으로 표시합니다. 좌/우 반원별로 y좌표 간격을 보정해 라벨이 몰려도 겹치지 않으며, 1% 미만으로 반올림되는 미세 조각은 라벨을 생략합니다. 도넛 중심·링은 168px 박스(안쪽 구멍 지름 84px)를 유지해 가운데 `총 지출` 금액 자동 축소가 그대로 동작하고, 도넛 아래 중복 범례(`.legend`)는 두지 않습니다.
- **배포 메모**: `src/app.js` · `src/index.template.html` → `index.html` 재빌드만 수행했습니다. `sms-ingest` Edge Function·`schema.sql` 무변경, 운영 DB 쓰기 0회.

## 앱 기능 (15차 — 통계 도넛 라벨·분류별 지출 2줄 레이아웃 · 보고서 리포트 추가/삭제 수정, 2026-12-21)
- **통계 도넛 차트**: 충분히 넓은 조각(5% 이상이면서 조각 호 길이 안에 들어가는 라벨) 위에 `분류명 + %`(예: `식비 50%`)를 직접 표시하고, 얇은 조각은 서로 겹치지 않도록 생략합니다. 가운데 `총 지출` 금액은 안쪽 구멍(지름 84px) 안에 좌우 여유를 두고 들어가도록 글자 폭을 재어 폰트 크기를 자동 축소합니다(예: 12억원대 총액에서도 8.8px로 맞춤). 도넛 아래 기존 범례(`.legend`) 리스트는 완전히 제거했습니다.
- **통계 `분류그룹별/분류별 지출` 목록 1개 카드**: 각 항목을 2줄 구조로 변경했습니다 — **1줄** 왼쪽 `색상 점 + 아이콘 + 이름 전체`(말줄임 없음, 긴 이름은 줄바꿈) / 오른쪽 `금액` + `% · N건`, **2줄** 카드 전체 폭(100%)을 쓰는 가로 막대바(`.bar-track`/`.bar-fill`). 8번째 이상 항목도 `기타`로 묶지 않고 실제 분류명을 그대로 표시합니다. 항목을 탭하면 목록 맨 아래가 아니라 **바로 그 항목 아래**에 해당 거래 내역이 인라인으로 열리고 `닫기` 버튼으로 닫습니다.
- **보고서 `분류별` 지출 카드 2줄 레이아웃**: 소분류 카드를 1줄 `아이콘 + 대분류 · 소분류` 전체 표시 / `금액` + `% · N건`, 2줄 전 폭 가로 막대바로 변경했습니다(카드 탭 → 분류 내역 팝업 유지). PC(1280px)에서도 같은 2줄 구조입니다.
- **전역 막대바 채움 수정**: `.bar-track` · `.bar-fill`(인라인 `<span>`)에 `display: block`을 추가해 통계 분류 막대·카드별 리포트 막대의 채움 폭(`width`)과 높이가 실제로 적용되도록 고쳤습니다(기존에는 빈 회색 트랙만 표시).
- **보고서 탭 리포트 추가/삭제 버그 수정**: `normalizeTagReports`의 `분류별` 리포트 자동 복구 블록을 제거해, 사용자가 리포트를 삭제해도 `renderApp → tagReportsConfig` 재정규화 때 다시 살아나지 않게 했습니다. 기본 리포트(`defaultTagReports`)는 `ledger_settings.extra.tagReports` 설정 자체가 없을 때(최초 1회)만 시드합니다. 리포트 저장(`tag-report` 폼) 시 저장한 지표(`metric`)에 맞는 상단 탭으로 자동 전환해 다른 탭에서 추가해도 즉시 표시되며, `saveSettingsExtra(); persist();` 로 `ledger_settings.extra`에 저장·유지됩니다(Realtime/`refreshFromSupabase()` 재조회에도 덮어쓰지 않음 — mock 검증).
- **배포 메모**: `src/app.js` · `src/index.template.html` → `index.html` 재빌드만 수행했습니다. `sms-ingest` Edge Function·`schema.sql` 무변경, DB 쓰기 없음.

## 앱 기능 (14차 — 달력 스와이프 토스트 제거 · Supabase Realtime 실시간 동기화, 2026-12-21)
- **달력 스와이프 월 이동 토스트 제거**: 달력 그리드를 좌우로 스와이프해 이전/다음 달로 이동할 때 뜨던 `이전 달로 이동했습니다` · `다음 달로 이동했습니다` 토스트를 완전히 제거했습니다(월 이동 자체와 다른 제스처 토스트는 그대로).
- **`toast()` 중복·누적 정리**: 같은 문구의 토스트가 이미 떠 있으면 새 토스트로 교체하고, 화면에는 최대 2개만 유지하도록 제한했습니다(오래된 토스트부터 제거, 타이머도 함께 정리).
- **Supabase Realtime(`postgres_changes`) 실시간 동기화**: 별도 라이브러리 없이 Phoenix 프로토콜(`vsn=1.0.0`) WebSocket 클라이언트를 내장했습니다. `ledger_settings`·`ledger_books`·`ledger_categories`·`ledger_assets`·`ledger_cards`·`ledger_recurring_rules`·`ledger_import_batches`·`ledger_transactions`·`ledger_budgets`·`ledger_sms_rules`·`ledger_todos`·`ledger_memos`·`ledger_members` 13개 테이블을 `phx_join` 의 `config.postgres_changes`(`event: '*'`, `schema: 'public'`)로 구독하고, 이벤트가 오면 **350ms debounce** 로 묶어 `refreshFromSupabase({ reason: 'realtime', silent: true })` 를 1회 호출합니다. 토큰 갱신 시 채널에 새 `access_token` 을 보내고, 25초 heartbeat · 연결 끊김 시 지수 백오프 재연결(1초→최대 30초) · 로그아웃/세션 만료 시 `phx_leave` + close 정리 · 중복 구독 방지(소켓 1개 유지)를 포함합니다.
- **안전장치 유지**: 탭 복귀(`visibilitychange`)·창 포커스·온라인 복귀 시 즉시 동기화 및 끊긴 Realtime 재연결, **30초 백업 폴링**(Realtime 미구독·끊김 대비, 기존 10초 폴링 대체) 유지, 입력 중(`isEditingNow`) 지연 반영(`flushPendingSync`) 유지.
- **1회 실행 SQL (Realtime 활성화)**: `schema.sql` 섹션 19에 멱등 `do $$ ... end $$;` 블록을 추가했습니다. `supabase_realtime` publication 존재 여부(`pg_publication`)를 확인해 없으면 만들고(PGlite 등 로컬 테스트·권한 부족 시 건너뜀), `pg_publication_tables` 로 이미 포함된 테이블은 건너뛰며 나머지 13개 ledger_* 테이블만 `alter publication supabase_realtime add table` 합니다. SQL Editor에서 `schema.sql` 전체(또는 섹션 19 블록)를 1회 실행하면 되고 여러 번 실행해도 안전합니다.
- **배포 메모**: `src/app.js` · `src/index.template.html` → `index.html` 재빌드, `schema.sql`(섹션 19 추가) · `scripts/verify_sql.py` · `scripts/verify_sql_runtime.py` · `scripts/verify_ui.py` 수정. `sms-ingest` Edge Function 무변경, 운영 DB 임의 쓰기 0회. Realtime 즉시 동기화를 켜려면 운영 Supabase SQL Editor에서 섹션 19를 1회 실행하세요(실행 전에도 30초 백업 폴링으로 동작).

## 앱 기능 (13차 — 고정 금액 모달 통일 · 문자 제목 변환 · 키워드→분류 자동 지정, 2026-12-20)
- **`고정 금액 수정/추가` 모달을 `내역 수정` 스타일로 통일**: 상단 `↓ 아래로 당겨서 닫기`(pull-to-close) · `지출 | 수입 | 이체` 세그먼트 탭 · 2열 배치(`금액 (원)` | `가계부`, `매월 반영일` | `반복 주기 (개월)`, `시작 월` | `종료 월 (선택)`) · `금액 (원)` 천단위 쉼표 표시 및 탭 시 계산기 키패드(사칙연산 · `OK` 확정 · `⌫`/`C`) · `분류` / `자산` / `카드` 아이콘 2단 선택 팝업 · `이름 (가맹점/제목)` · `자동 반영` · `사용 중` 토글 · 하단 `삭제` | `취소` | `수정 저장` 버튼 바(추가 시 `삭제` 숨김, `추가 저장`). `이체` 선택 시 `이체 도착 계좌` 입력을 표시하고 분류·카드를 숨깁니다. 추가 DB SQL 없음(`ledger_recurring_rules` 기존 컬럼만 사용).
- **문자 제목(가맹점) 자동 전환 규칙 UI 강화**: `더보기 → 문자 인식 규칙`의 규칙 모달에서 규칙 유형 `치환 (제목 변환)` · 대상 `가맹점/제목 (merchant)` 옵션과 예시 플레이스홀더(`12월-**98-0491` → `소이폰비`)를 제공하고, `치환` 선택 시 대상 기본값을 `가맹점/제목 (merchant)`으로 맞추며 `제목 변환 예시 채우기` 버튼을 추가했습니다. `contains` 치환은 특수문자(`*`, `-` 등)를 리터럴로 매칭하고 공백·대소문자를 무시하며, `extractMerchant`가 마스킹된 제목(`12월-**98-0491`, `010-****-1234`)을 보존합니다. `sms-ingest/parser.ts`와 인라인 `문자 테스터`(`SmsJs`)를 동기화했습니다.
- **키워드 → 분류(카테고리) 자동 지정 규칙**: `ledger_settings.extra.smsCategoryRules`(JSON 배열 `{ id, keyword, categoryId, categoryName, priority }`, 추가 SQL 없음)에 저장하고 `더보기 → 문자 인식 규칙`에 `🏷️ 키워드 → 분류 자동 지정` 섹션(추가/수정/삭제 · `↑`/`↓` 우선순위 · 분류 2단 선택 팝업)을 추가했습니다. `sms-ingest`(`index.ts` · `parser.ts`)는 `ledger_categories`와 `smsCategoryRules`를 읽어, **제외 → 치환(원문 → 가맹점/제목) → 파싱 → 분류 자동 지정 및 가계부 자동 이동(`smsRoutes`)** 순서로 치환된 최종 가맹점/제목·치환 원문에서 키워드를 매칭해 거래의 `category_id`를 자동 지정합니다. 인라인 `문자 테스터`에도 `자동 분류` 미리보기(규칙 키워드 → 분류)와 연쇄 매칭을 표시합니다.
- **배포 메모**: `supabase/functions/sms-ingest/parser.ts` · `index.ts` 수정을 포함하므로 `supabase functions deploy sms-ingest --no-verify-jwt` 재배포가 필요합니다. DB 스키마 변경(추가 SQL)은 없습니다(`ledger_settings.extra` 기존 컬럼, `ledger_categories` 기존 테이블 사용).

## 앱 기능 (12차 — 고정 금액 규칙 카드 3줄 레이아웃 정렬, 2026-12-20)
- **`더보기 → 고정 금액 관리` 규칙 카드 3줄 고정**: 규칙명 길이와 무관하게 모든 카드가 같은 줄 구조로 정렬됩니다. **1줄** 규칙명 + 배지(`지출`/`수입`, `자동 반영`, `중지`, `이번 달 반영됨`, `동일 내역 있음`) · **2줄** 메타(`가계부명 · 매월 N일 · 금액 · 분류 · 자산/카드`) · **3줄** 하단 액션 줄(왼쪽 `자동 반영 켜짐/꺼짐` · `사용 중/중지됨` 토글, 오른쪽 `반영 취소`/`이번 달 반영` · `✏️` · `🗑️` 버튼).
- **오른쪽 정렬 · 좁은 화면 대응**: 하단 액션 버튼 묶음은 카드 오른쪽 끝에 항상 같은 x/y 위치로 맞춰지고, 390px 모바일 폭에서도 어떤 규칙명이 와도 겹침·가로 넘침 없이 한 줄에 배치됩니다. 아주 긴 규칙명은 제목 줄을 유지한 채 말줄임(`…`) 처리되고 배지는 모두 표시됩니다. 토글 라벨은 `사용 중` / `중지됨`으로 간결하게 정리했습니다(누르면 중지/재개).
- **배포 메모**: `src/app.js` · `src/index.template.html` → `index.html` 재빌드만 수행했습니다. `sms-ingest` Edge Function·`schema.sql` 무변경, DB 쓰기 없음.

## 앱 기능 (11차 — 은호·소이 미정산 / 정산 완료 합산 표시, 2026-12-20)
- **노출 범위**: `은호` · `소이` 개인 가계부를 보고 있을 때만 표시하고 `소은가게부` · `고정지출` 화면은 기존 그대로 유지합니다. 기존 정산 완료 체크박스 대상 판별(`BOOK_EUNHO` · `BOOK_SOI`)과 같은 기준입니다.
- **월 요약 바로 아래 한 줄**: `달력` · `일일` 탭 상단 월 요약 바(`.summary-line`) 바로 아래에 선택한 달(`ui.month`) 기준 **미정산 N건 · 00,000원** / **정산 완료 N건 · 00,000원** 두 칸을 한 줄로 표시합니다(390px 가로 넘침·글자 잘림 없음, 데스크탑은 최대 560px). 해당 월 `은호`/`소이` 지출 거래를 `settlementStatus === 'settled'` 여부로 나눠 건수와 합계를 계산하며, 입금·이체는 제외합니다.
- **실시간 갱신**: 달력 하단 선택 날짜 내역 · 일일 탭 목록 · 내역 수정 모달(`은호`/`소이` 지출에 정산 체크박스 추가)에서 정산 체크를 토글하면 상단 미정산/정산 완료 건수와 합계가 즉시 다시 계산됩니다.
- **모아보기 팝업**: `미정산`(또는 `정산 완료`) 영역을 누르면 해당 월의 미정산(정산 완료) 지출만 최신순으로 모은 팝업(`#settleDrillModal`)이 열립니다. 팝업 안에서 바로 정산 체크/해제하면 팝업 목록·건수·합계와 뒤 목록·상단 합산이 모두 즉시 동기화되고(`정산 체크한 내역은 반대 탭으로 이동`), `미정산 | 정산 완료` 탭 전환이 가능합니다. 내역을 누르면 기존 `내역 수정` 모달이 열리고 닫으면 팝업으로 복귀하며, 아래로 당겨 닫기(pull-to-close)도 지원합니다.
- **배포 메모**: DB 스키마 변경·추가 SQL 없음(`sms-ingest` Edge Function·`schema.sql` 무변경). `settlement_status`·`settled_date`·`is_instant_settlement` 기존 컬럼만 사용합니다.

## 앱 기능 (10차 — 고정 금액 반복 규칙 매월 자동 반영·중복 방지, 2026-12-20)
- **매월 자동 반영**: `ledger_recurring_rules` 의 `is_active = true` 이고 `auto_post = true` 인 규칙을 로그인·데이터 로드·가계부 전환·월 전환 시 자동으로 확인해, 해당 월의 `day_of_month`(말일 보정: 31일 설정 시 2월 28/29일, 4·6·9·11월 30일)가 오늘 이하이면 `ledger_transactions` 에 거래를 자동 생성합니다. 미래 월은 자동 생성하지 않으며 `start_month`·`interval_months`·`end_month` 주기(예: 격월·종료 월)를 지킵니다. 생성 거래는 `source = 'recurring'`, `recurring_rule_id = rule.id`, `merchant = rule.name`, `book_id`·`kind`·`amount`·`category_id`·`asset_id`·`card_id`·`tags`·`memo` 를 반영하고, 기존 `ingest_hash` unique 인덱스에 `recurring:<ruleId>:<YYYY-MM>` 키를 넣어 다른 기기·탭의 동시 실행도 중복 없이 수렴시킵니다(동시 실행 락: 같은 탭 promise 큐 + Web Locks API, unique 충돌 시 최신 DB 재조회 후 중복 제외 재시도).
- **중복 방지 2종**: ① 같은 달에 이미 `recurring_rule_id` 가 같은 거래가 있으면 스킵 ② Excel 가져오기(`excel_import`)·수동(`manual`) 등 기존 내역 중 같은 `book_id`·같은 월·같은 `amount`·같은 `merchant`/`title`(공백 제거·대소문자 무시)이 있으면 스킵합니다.
- **`더보기 → 고정 금액 관리`**: 규칙마다 `자동 반영`(auto_post) · `사용 중/중지`(is_active) 토글 버튼과 상태 배지를 표시하고, 추가·수정 모달에 `반복 주기(개월)`·`시작 월`·`종료 월`·`매월 자동 반영` 필드를 추가했습니다. 상단 **`이번 달 고정지출 반영`** 버튼은 선택한 달의 활성 규칙을 한꺼번에 반영하고 `N건 반영 · N건 건너뜀(이미 반영/중복) · N건 제외(중지/주기 외)` 결과를 토스트로 안내합니다.
- **내역 목록 출처 배지 유지**: `source = 'recurring'` 자동 생성 거래에도 `고정` 출처 배지는 표시하지 않습니다(9차 `ae70999` 유지).
- **배포 메모**: DB 스키마 변경·1회 실행 SQL 없음(`ledger_recurring_rules`·`ledger_transactions.ingest_hash` 기존 컬럼/인덱스 사용). `sms-ingest` Edge Function 수정 없음.

## 앱 기능 (9차 — 문자 키워드 가계부 자동 이동 · 내역 출처 배지 제거, 2026-12-20)
- **키워드 → 가계부 자동 이동 규칙**: `더보기 → 문자 인식 규칙` 화면에 `🔀 키워드 → 가계부 자동 이동` 카드를 추가했습니다. 키워드(예: 특정 상호·문구)와 이동할 가계부(`소은가게부` / `고정지출` / `은호` / `소이`)를 등록·수정·삭제하고 `↑`/`↓`로 우선순위를 정렬할 수 있습니다. 설정은 **추가 SQL 없이** `ledger_settings.extra.smsRoutes`(JSON)에 저장되며(extra 컬럼이 없는 v1 DB 는 자동으로 localStorage fallback), `sms-ingest` Edge Function 이 같은 규칙을 우선순위 순으로 매칭해 `book_id` 를 자동 지정합니다.
- **`book_id` 결정 우선순위**: **route(자동 이동) 규칙 > 요청 `book_id`/`book_name` > 카드 `default_book_id` > 기본 가계부(`소은가게부`)**. 매칭은 제외(exclude)/치환(replace) 규칙을 적용한 뒤의 가맹점·치환 원문을 기준으로 하며(대소문자 무시, 포함), 삭제·비활성된 가계부를 가리키는 규칙은 건너뜁니다.
- **문자 테스터 미리보기**: 앱 내 인라인 `문자 인식 테스터`가 자동 이동 규칙을 같은 로직으로 미리 적용해 `자동 이동 규칙`(일치 키워드 → 가계부)과 `귀속 가계부`(예: `은호 (자동 이동 규칙: “스타벅스” 일치)`)를 표시합니다.
- **내역 목록의 출처(`source`) 배지 제거**: 달력 하단·일일 탭·검색 결과 등 거래 행(`txItemHtml`)에서 `source` 값에 따라 표시하던 `문자`(`sms`)·`엑셀`(`excel_import`)·`고정`(`recurring`) 출처 배지를 모두 삭제했습니다. `분류 없음`·태그 배지·이체 배지·시간·카드명·메모·가맹점 등 나머지 표시는 그대로 유지되며, DB에 저장되는 `source` 값은 변경하지 않습니다.
- **배포 메모**: 이번 변경은 `supabase/functions/sms-ingest/parser.ts`·`index.ts` 수정을 포함하므로 `supabase functions deploy sms-ingest --no-verify-jwt` 재배포가 필요합니다. DB 스키마 변경(1회 실행 SQL)은 없습니다(`ledger_settings.extra` 는 기존 v3 컬럼 사용).

## 앱 기능 (8차 — 카드별 리포트 집계·내역 팝업 및 시간칸 추가 보정, 2026-12-20)
- **카드별 리포트 집계 수정**: `보고서 → 카드별` 리포트가 태그 유무와 무관하게 **카드가 지정된**(`cardId` 또는 직접입력 카드명 `cardText`) 해당 기간 지출 **전체**를 카드별로 집계합니다. 태그가 비어 있어 빈 화면(`카드로 결제한 태그 지출이 없어요.`)이 나오던 문제를 고쳤고, `태그 필터`를 직접 입력한 경우에만 해당 필터를 적용합니다. 카드 없는 지출·수입은 제외하며, 지출이 없을 때는 `카드로 결제한 지출이 없어요.`(필터 결과 없음은 `선택한 태그 필터에 해당하는 카드 지출이 없어요.`)를 표시합니다.
- **카드 항목 탭 → 내역 팝업**: 각 카드 행(직접입력 카드명 포함)을 `<button>`으로 바꿔 누르면 분류별과 같은 `#catDrillModal` 팝업이 열립니다. 헤더에 카드명·건수·합계·기간/태그 필터 안내를 표시하고, 내역은 날짜·시간 최신순입니다. 팝업 안 항목을 누르면 기존 `내역 수정` 모달(`#txEditModal`)로 연결되며 수정·삭제 후 목록 팝업과 카드별 리포트 행이 즉시 갱신됩니다.
- **내역 수정 날짜·시간(선택) 칸 iOS 미세 넘침 2차 보정**: 날짜/시간 각각의 부모 래퍼(`.dt-field`)에 `min-width: 0; overflow: hidden;`을 적용하고, `input[type="date"], input[type="time"]`에 `-webkit-appearance: none; appearance: none; display: block; width: 100%; max-width: 100%; min-width: 0; height: 42px; box-sizing: border-box;`를 적용했습니다. 모바일 390px에서 모달 패딩 안쪽 경계 안에 완전히 안착합니다.

## 앱 기능 (7차 — 보고서 분류별 내역 팝업, 2026-12-20)
- **보고서 → 분류별 내역 팝업**: `보고서` 탭의 `분류별` 리포트에서 **대분류 막대**(예: `식비`) 또는 **소분류 카드**(예: `식비 · 장보기`)를 누르면, 해당 리포트 기간·태그 필터·`카드 태그 제외` 설정과 해당 분류에 맞는 지출 거래 내역이 팝업(`#catDrillModal`)으로 표시됩니다.
- **팝업 헤더 · 목록**: 선택한 분류명, 건수, 합계 금액, 기간/필터 안내(`이번 달 · 12월 1일 - 12월 31일 · 카드 태그 제외`)를 보여 주고, 내역은 날짜·시간 최신순으로 나열합니다. 모바일 390px·데스크탑 1280px 모두 화면 안에서 세로 스크롤되며 가로 넘침이 없습니다.
- **내역 수정 바로 연결**: 팝업 안의 개별 내역을 누르면 기존 `내역 수정` 모달(`#txEditModal`)이 열립니다. 수정 저장·삭제 후에는 분류 내역 팝업이 갱신된 목록·건수·합계로 다시 열리고 뒤의 보고서(소분류 카드·분류별 총 지출·대분류 막대)도 즉시 반영됩니다. 수정 모달을 닫으면 목록 팝업으로 복귀합니다.
- **닫기 동작**: `✕` 버튼 · 배경 클릭 · 헤더를 아래로 당기는 `pull-to-close` 모두 동작합니다.

## 앱 기능 (6차 — 실기기 iOS 피드백 8종 수정, 2026-12-20)
- **카드 선택 팝업 키보드 방지**: `내역 수정`·`+ 신규 내역`의 카드 선택을 `<button>` 트리거로 바꾸고 열기 전 `activeElement.blur()` 처리. 카드명 직접 입력은 팝업 안 `직접 입력` 버튼 → 입력칸으로 분리(iOS 키보드가 팝업을 가리지 않음).
- **시간(선택) 칸 넘침 수정**: `날짜 | 시간` 2열 그리드 `minmax(0,1fr)` + `input[type=date/time]` 에 `width: 100%; min-width: 0; max-width: 100%; box-sizing: border-box` 적용.
- **분류 선택 팝업 편집 모드 확장**: `편집` 시 분류 그룹 `↑/↓`, 항목 `↑/↓` 순서 변경(`ledger_categories.sort_order`)과 팝업 안 `+ 분류 추가`(기존 그룹 선택 또는 새 그룹 입력 + 분류 이름·구분)를 지원합니다(데모 `localStorage` / Supabase `ledger_categories` 정합).
- **보고서 탭·순서 편집**: 하단 탭·헤딩을 `보고서`로 통일하고 상단 `분류별 | 카드별 | 태그별` 세그먼트 탭으로 해당 유형만 표시. `순서 편집` 모드에서 카드 `↑/↓` 순서를 바꾸며 `extra.tagReports` + `localStorage` 에 저장합니다.
- **상단 줄 고정**: 모바일 포함 `.topbar` `position: sticky; top: 0; z-index: 30; background: #ffffff; border-bottom: 1px solid var(--line); padding-top: calc(10px + env(safe-area-inset-top, 0px)); padding-bottom: 8px`, `html, body` 흰 배경, `body{overflow-x: clip}`.
- **오른쪽 스와이프 뒤로가기**: `더보기` 하위 화면에서 오른쪽 스와이프(`dx >= 48 && dx > |dy| * 1.4`) 시 `‹ 더보기` 복귀. `input/select/textarea`·가로 스크롤 컨테이너·달력 스와이프 영역은 제외합니다.
- **통계 상단 컴팩트 + 사용자별 비중 제거**: 5줄 필터 카드를 3줄(약 113px)로 축소하고 `사용자별 비중` 카드를 삭제했습니다.

## 앱 기능 (5차 — 실기기 iOS 피드백 반영, 2026-12-20)
- **iOS 상단 상태바/다이나믹 아일랜드 안전영역**: `.topbar` 상단에 `padding-top: max(12px, calc(env(safe-area-inset-top) + 8px))` 적용, 흰 배경(`#ffffff`)이 `safe-area-inset-top`까지 채움 — `theme-color`도 `#ffffff`로 통일하고 `backdrop-filter`·`filter`·`opacity`·`mask-image` 없음 검증을 추가했습니다.
- **태그 리포트 `분류별` 보기 + 제목·유형 일치**: 기본 그룹에 `분류별` 리포트를 추가(대분류 비중 막대 · 소분류 집계 카드 · 비중/합계 · 최근 6개월 추이, 선택 시 `카드 태그 제외`)하고, 기존 `localStorage`/`extra`에 제목과 지표가 뒤바뀌어 저장된 기본 리포트를 자동 보정합니다.
- **더보기 폴더형 메뉴**: `더보기` 첫 화면을 세로 폴더형 메뉴(아이콘·제목·설명·`›`)로 정리하고 상세 화면 상단에 `‹ 더보기` 뒤로가기를 추가했습니다. `연결 · 데이터 상태` 카드는 `더보기 → 기준정보` 하위 메뉴로 이동했습니다.
- **달력 좌우 스와이프 월 이동**: 달력 그리드에서 오른쪽 스와이프=이전 달, 왼쪽 스와이프=다음 달(세로 스크롤·48px 미만 이동·스와이프 삭제 제스처와 충돌 방지).
- **일일 탭 월 전체 날짜별 목록**: 단일 날짜 이동 바를 제거하고 이번 달 전체 내역을 날짜별 그룹 헤더(날짜·요일·건수·수입/지출 합계)로 최신순 표시합니다(탭→수정 팝업, 스와이프 삭제, 정산 체크 유지).
- **모바일 입력칸 확대 방지 · 금액 천단위 쉼표**: 모바일에서 모든 `input`/`select`/`textarea` 글자 16px 이상으로 통일하고, `+ 신규`·`내역 수정` 금액 표시부/입력칸 및 OS 키보드·계산기 식(`28,900 + 1,100`)에 천단위 쉼표를 표시하며 저장 시 숫자로 파싱합니다.
- **2단 선택 팝업 좌측 그룹 잘림 수정**: 좌측 그룹 버튼 `flex: 0 0 auto; flex-shrink: 0; min-height: 38px; padding: 8px 6px;` + 좌측 컬럼 `min-height: 0; overflow-y: auto;` 적용(그룹 20개+에서도 정상 높이로 세로 스크롤).

## 앱 기능 (4차 — iOS UI/UX 7종 개편, 2026-12-20)
- **달력 하단 일별 내역 카드**: 항목을 왼쪽으로 스와이프하면 `삭제` 버튼 노출(클릭 시 기존 삭제 확인창 유지) · 날짜 헤더 `선택` 옆 `편집` 버튼 → 같은 날 내역 `↑`/`↓` 순서 변경. DB 마이그레이션 없이 `ledger_settings.extra.dayOrder` + `localStorage` fallback 으로 날짜별 거래 ID 순서를 유지합니다.
- **상단 헤더 글씨 흐려짐 수정(iOS)**: 상단 헤더를 불투명 `#ffffff` + `backdrop-filter: none` + `-webkit-font-smoothing: antialiased` 로 처리해 Safari/PWA 스크롤 레이어 겹침 흐림을 제거했습니다.
- **가계부 전환**: 드롭다운 대신 `소은가게부 · 고정지출 · 은호 · 소이` 4개 원터치 칩을 가로 나열(390px 줄바꿈·넘침 없음). 내부 호환용 `#bookSelect`는 화면에 노출하지 않고 동기화합니다.
- **태그 리포트 가독성**: `항목`은 아이콘·이름·`지출` 배지·합계금액·기간·태그 pill 카드, `추이`는 월별 꺾은선/영역 SVG 차트(이번 달 연초록 강조 기둥 · 금액 pill · `n월` 라벨 카드 안 안착)로 개편했습니다.
- **내역 수정 팝업**: 스크롤 맨 위에서 아래로 당기면 닫히는 pull-to-close · `은호`/`소이` 가계부 원터치 이동 버튼 · 날짜+시간 2열 1줄 · 금액 입력칸 탭 시 신규 입력과 같은 커스텀 계산기 키패드 · 카드 목록 선택/텍스트 직접입력 · `⚡ 즉시결제` 라벨·노란 안내 박스 제거(`is_instant_settlement` DB 필드는 유지).
- **은호·소이 정산 완료 체크박스**: `은호`/`소이` 가계부 내역 카드에서 `settlement_status` `'settled'`/`'unsettled'` 원터치 토글(실DB `ledger_transactions` PATCH, DB 제약에 맞춰 `is_instant_settlement` 동반).
- **분류·카드 2단 선택 팝업**: 좌측 그룹(분류: 즐겨찾기 + 실제 `ledger_categories.parent_name` 동적 / 카드: 즐겨찾기·은호·소이·이체) + 우측 2열 카드 그리드, 카드 상단 ⭐ 즐겨찾기 토글·그룹명·pill, 하단 `편집` / 초록 `선택 완료`. 즐겨찾기는 `ledger_settings.extra.pickerFav` + `localStorage` 에 저장하며 `+ 신규 내역`과 `내역 수정` 양쪽에서 사용합니다.

## 앱 기능 (3차 — 후속 보강 5종, 2026-12-19)

- **통계 화면 강화**: `수입 | 지출 | 이체` 탭 + `분류그룹 | 분류` 토글 · **사용자별 비중**(은호/소이 각자 금액·비율 + `2/2` 토글 필터 — 분류·카드·자산·등록자 기준으로 사용자 판정) · 도넛 차트 + 분류별 목록(항목 탭 시 해당 분류 거래 상세 목록 드릴다운) · **`추이` 보기**(최근 6개월 월별 수입·지출·이체 변화 그래프 + 월별 목록).
- **태그 리포트 커스텀 그룹/리포트**: `＋ 그룹 추가` / `＋ 리포트 추가` — 지표는 `항목`(태그 합계) · `추이`(월별 변화) · `카드별`(카드 지출), 편집·삭제 가능. 전용 테이블 없이 `ledger_settings.extra` JSON 에 저장하며, `extra` 컬럼이 없는 v1 DB 에서는 자동 감지해 `localStorage` fallback(`couple-ledger-extra-v1`)으로 동작합니다.
- **달력·내역 편의 기능**: 데스크탑 달력 **주간 합계 칼럼**(일~토 주별 수입/지출/합계, 현재 주 강조) · `표기옵션`(수입/지출/합계/순수 지출·저축/종신보험 제외, 브라우저에 저장 + 기본값 복원) · 달력 하단·일일 내역 **`선택` 모드**(다중 선택 → 분류 일괄 변경 · 태그 일괄 추가/제거/교체 · 일괄 삭제 — 실제 DB에는 청크 upsert / `id=in.(...)` 삭제로 반영).
- **더보기(설정) 핵심 관리**: **태그 속성 관리**(태그별 색상 · 즐겨찾기 고정 · ↑↓ 표시 순서, ＋ 입력 화면의 “즐겨 찾는 태그” 칩에 직접 연동) · **태그 일괄 조정**(기존 태그명을 다른 태그명으로 일괄 치환/병합 — `ledger_transactions` 영향 행 일괄 upsert + 할일/메모/태그 속성 동기화) · **고정 금액 관리**(추가·수정·삭제·이번 달 반영/반영 취소, 반영됨 배지) · **문자 인식 규칙 CRUD**(제외/치환 + 테스터) · **가계부 기준정보**(가계부명·월 시작일·주 시작일·기본/보조통화·타임존) · **데이터 관리**(JSON 전체 백업/복원 · 전체 초기화 — `초기화` 입력 1단계 + 최종 확인 2단계 안전장치).
- **검색·TODO·메모 연동**: **복합 검색**(기간·가계부·분류·태그·카드·등록자(은호/소이/공용)·키워드·금액) · 상단 **`TODO` · `메모`** 시트의 실시간 공유(`ledger_todos`·`ledger_memos` 실DB CRUD, 목록 시트가 열린 상태에서도 동기화 시 최신 내용으로 다시 그림).

> **1회 실행 SQL 안내 (v3)**: `ledger_settings.extra` 컬럼은 `schema.sql` 에 멱등 `alter table public.ledger_settings add column if not exists extra jsonb not null default '{}'::jsonb;` 로 포함되어 있습니다. 운영 DB 에 적용하려면 Supabase Dashboard → SQL Editor 에서 이 한 줄만 실행하거나 `schema.sql` 전체를 다시 실행하세요(멱등). 실행 전에도 앱은 컬럼이 없는 것을 자동 감지해 태그 속성·태그 리포트 설정을 브라우저 `localStorage` 에 저장하므로 바로 동작합니다.

## 앱 기능 (2차 — 실제 Supabase DB 연동)

- **로그인 화면**: Project URL·Publishable key(publishable/anon, 공개 키) 기본값 프리필. **이메일 + 비밀번호 로그인**을 기본으로 강조하며, 매직링크는 무료 플랜 메일 발송 한도(`email rate limit exceeded`) 안내와 함께 보조 버튼으로 제공. `데모로 둘러보기`는 완전히 분리된 `localStorage` 샌드박스.
- **실제 DB CRUD**: 로그인 상태에서는 데모 데이터를 섞지 않고 `Authorization: Bearer <access_token>` + `apikey: <publishableKey>` 헤더로 `ledger_books`, `ledger_categories`, `ledger_assets`, `ledger_cards`, `ledger_transactions`, `ledger_budgets`, `ledger_recurring_rules`, `ledger_sms_rules`, `ledger_todos`, `ledger_memos`, `ledger_import_batches`, `ledger_members`, `ledger_settings` 를 읽고 씁니다. 신규 행은 클라이언트 UUID v4로 생성되며, 변경분은 테이블별 upsert / 삭제로 반영됩니다.
- **세션 관리**: `refresh_token` 자동 갱신 — 만료 임박 시(사전 갱신) 또는 REST 401 응답 시 1회 재발급 후 원래 요청을 재시도합니다. 갱신 실패 시 세션을 지우고 로그인 화면으로 돌아갑니다.
- **부부 실시간 동기화**: **Supabase Realtime(`postgres_changes`)** 으로 다른 기기의 변경을 350ms debounce 로 즉시 반영하고, 탭 복귀(`visibilitychange`)·창 포커스·온라인 복귀 시 즉시 재조회 + **30초 백업 폴링**(Realtime 미구독·끊김 대비)을 유지합니다. 모달·폼 입력 중에는 덮어쓰기를 보류하고 닫힌 뒤 반영하며, 현재 탭·가계부·선택 날짜·검색어 상태는 유지합니다.
- **가계부 4개**: `소은가게부` · `고정지출` · `은호` · `소이` — 상단 가계부 드롭다운(모바일 390px)과 데스크탑 사이드 탭, 거래 입력·예산·고정비·Excel 가져오기의 가계부 선택 모두 4개가 동적으로 들어갑니다.
- **모바일 홈/탭 레이아웃 개편 (390px)**: 상단 슬림 헤더(가계부 드롭다운·검색) · 연월 바(`‹ 26년 12월 ›` · 월 시작일 기준 기간) · 서브 탭(`달력·일일·자산·카드·예산` + `TODO·메모`) · 월 요약 1줄 바(`표기옵션`: 순수 지출·저축/종신보험 제외·항목 표시) · 컴팩트 달력과 달력 바로 아래 선택 날짜 내역 즉시 표시(원형 아이콘·실선 분류 배지·점선 태그 배지·금액·등록자명) · 하단 5칸 내비게이션(`홈·통계·중앙 +·태그보고서·더보기`, 중앙 + 돌출 원형 버튼). 데스크탑 1280px는 사이드바와 병행해 호환됩니다.
- **신규 내역 입력 (+)**: 모바일 390px 풀스크린 화면 — 날짜 화살표(`‹ 2026/12/16 ›`, 선택 날짜 기본값), `지출 ⌄ 추가` 드롭다운으로 지출/수입/이체 전환, 지출 시 `할부` 개월 선택, DB 분류·최근 태그 기반 `즐겨 찾는 태그` 칩, 하단 커스텀 계산기 키패드(사칙연산 `=`·`OK`, `키보드 전환`), 내용·태그·메모 입력 시 키패드 자동 숨김/금액칸 탭 시 복귀.
- **기록**: 달력(월별 일간 수입·지출·합계, 데스크탑 주간 합계) · 일일 내역 · 검색 · 자산 · 카드 실적/즉시결제 정산판 · 예산 · 통계 · 태그 리포트.
- **문자 규칙**: 제외/치환 규칙 관리 + 문자 인식 테스터(`현대 네이버` → `은호네이버` 즉시결제 매칭 포함, `sms-ingest/parser.ts` 와 동일 규칙) + **소유자(owner) 기반 카드 매칭**(요청 본문 `owner` — 별칭 `user`·`holder` — 또는 문자 원문의 `은호`/`소이` 자동 감지로 `은호네이버`/`소이네이버` 우선 매칭, 후보 1장이면 신뢰도 high).
- **Excel 백업/가져오기**: .xlsx 백업 내보내기, 실제 함쓰가계부 20컬럼 가져오기(미리보기 → `ledger_import_batches` 기록 → 청크 `INSERT`(ingest_hash 중복 검사 포함) → `import_batch_id` 기준 되돌리기). 로그인 상태에서는 실제 DB에, 데모에서는 localStorage에 반영됩니다.
- **iOS 전용 당겨서 새로고침(Pull-to-refresh)**: 아이폰/iPad Safari 및 홈 화면 PWA에서만 동작. 모달·드로어가 열려 있거나 스크롤이 최상단이 아니면 차단되며, 놓으면 Supabase 최신 데이터를 즉시 재조회하고 현재 상태를 유지합니다.

## 데이터베이스

- 모든 객체는 `ledger_` 접두어를 사용합니다(개인 Supabase 프로젝트 1개에 얹어 쓰는 전제, 기존 테이블과 충돌 없음).
- 주요 테이블: `ledger_members`(허가 계정 화이트리스트), `ledger_settings`, `ledger_books`, `ledger_categories`, `ledger_assets`, `ledger_cards`, `ledger_recurring_rules`, `ledger_import_batches`, `ledger_transactions`, `ledger_budgets`, `ledger_sms_rules`, `ledger_todos`, `ledger_memos`, `ledger_ingest_logs`
- `schema.sql` 은 여러 번 실행해도 안전(idempotent)하도록 작성되어 있으며, 기존 데이터를 drop/truncate 하는 구문은 없습니다.
- **v2 변경**: `ledger_books` 시드에 `소이`(`11111111-1111-4111-8111-111111111104`, `sort_order 4`, `#be185d`) 추가 · `ledger_transactions` 에 `installment_label`, `sub_currency`, `sub_rate`, `sub_amount`, `registrant` 컬럼 멱등 추가 · 은호네이버(`issuer='네이버페이'`) ↔ `현대 네이버` 승인 문자 매칭 주석.
- **v3 변경(후속 보강)**: `ledger_settings` 에 `extra jsonb not null default '{}'::jsonb` 컬럼을 멱등 추가 — 태그 속성(`tagMeta`: 색상·즐겨찾기·순서) · 태그 리포트 그룹(`tagReports`) · 보조통화(`subCurrency`) 등 앱 확장 설정을 저장합니다. `credential` 민감값은 저장하지 않습니다.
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
