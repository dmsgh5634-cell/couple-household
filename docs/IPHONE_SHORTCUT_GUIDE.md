# 📱 아이폰 단축어로 카드 문자 자동 반영하기 (sms-ingest · couple-household)

> 배포/저장소: GitHub 저장소 `couple-household` — 앱 접속 주소 `https://dmsgh5634-cell.github.io/couple-household/` (배포됨)

카드사/은행 문자(예: `[신한카드] 승인 홍*동 15,000원 일시불 12/19 14:32 (주)스타벅스`)를
아이폰이 받는 즉시 Supabase Edge Function `sms-ingest` 로 보내,
`ledger_transactions` 에 자동으로 기록하는 설정 가이드입니다.

```
카드 문자 수신
   ↓  (아이폰 단축어 자동화: "메시지 수신 시")
POST https://<project-ref>.supabase.co/functions/v1/sms-ingest
   Headers: x-ingest-secret: <SMS_INGEST_SECRET>
   Body:    { "text": "<문자 원문>", "sender": "<발신자>", "owner": "은호" }   ← owner 는 선택
   ↓  (Edge Function)
제외 규칙(정수기 등) → 치환 규칙 → 카드사 파싱 → 카드 매칭(즉시결제 여부) → SHA-256 중복 검사 → INSERT
```

---

## 0. 준비물

| 항목 | 어디서 | 비고 |
|---|---|---|
| Supabase 프로젝트 URL (`https://<project-ref>.supabase.co`) | Supabase Dashboard → Project Settings → API | 기존 개인 프로젝트 그대로 사용 |
| `SMS_INGEST_SECRET` | 직접 생성 (아래 1단계) | 문자 자동화 전용 공유 비밀. 절대 URL에 넣지 않음 |
| Supabase CLI 로그인 | 개발 PC | 함수 배포용 (`supabase login`, `supabase link`) |

> ⚠️ `SUPABASE_SERVICE_ROLE_KEY` 는 절대 아이폰 단축어에 넣지 않습니다.
> 단축어에는 **`x-ingest-secret` 하나만** 들어가고, service role 키는 Supabase 함수 서버 안에서만 쓰입니다.

---

## 1. 비밀 문자열 생성 + 시크릿 등록

```bash
# 32바이트(64자 hex) 임의 비밀
openssl rand -hex 32
# → 예: 9f2c... (이 값을 복사해 두고)

# Supabase Edge Function 시크릿으로 등록
supabase secrets set SMS_INGEST_SECRET=9f2c...
```

`SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` 는 Supabase Edge Runtime 이 자동 주입하므로 따로 등록하지 않아도 됩니다.

---

## 2. 함수 배포

```bash
# schema.sql 을 먼저 Supabase SQL Editor 에서 1회 실행한 상태여야 합니다.
supabase functions deploy sms-ingest --no-verify-jwt
```

- `--no-verify-jwt` 가 **중요**합니다. 아이폰 단축어는 Supabase 로그인(JWT) 없이 호출하므로,
  게이트웨이의 JWT 검사를 끄고 함수 안에서 `x-ingest-secret` 을 검증합니다.
- 함수 파일 구성:
  - `supabase/functions/sms-ingest/index.ts` — HTTP 핸들러 (시크릿 검증·DB 조회/INSERT·로그)
  - `supabase/functions/sms-ingest/parser.ts` — 문자 파서 코어 (규칙 적용·카드사별 파싱·SHA-256)
  - `supabase/functions/sms-ingest/parser_test.ts` — 단위 테스트

---

## 3. 동작 확인 (curl)

```bash
PROJECT_REF=<project-ref>
SECRET=<SMS_INGEST_SECRET>

# 3-1) 헬스 체크 (GET, 시크릿 검증 포함)
curl -s -H "x-ingest-secret: $SECRET" \
  "https://$PROJECT_REF.supabase.co/functions/v1/sms-ingest"
# → {"ok":true,"service":"sms-ingest","time":"..."}

# 3-2) 정상 카드 문자 1건
curl -s -X POST "https://$PROJECT_REF.supabase.co/functions/v1/sms-ingest" \
  -H "x-ingest-secret: $SECRET" -H "Content-Type: application/json" \
  -d '{"text":"[신한카드] 승인 홍*동 15,000원 일시불 12/19 14:32 (주)스타벅스","sender":"1544-7000"}'
# → {"ok":true,"status":"inserted","transaction_id":"...","transaction":{...}}

# 3-3) 같은 문자를 한 번 더 → 중복 방지
# → {"ok":true,"status":"duplicate","transaction_id":"..."}

# 3-4) 제외 키워드(정수기) 문자
curl -s -X POST "https://$PROJECT_REF.supabase.co/functions/v1/sms-ingest" \
  -H "x-ingest-secret: $SECRET" -H "Content-Type: application/json" \
  -d '{"text":"[신한카드] 승인 홍*동 39,900원 일시불 12/19 14:32 (주)코웨이 정수기렌탈"}'
# → {"ok":true,"status":"excluded","matched_rule":"정수기 렌탈 문자 제외"}

# 3-5) 시크릿이 틀리면 401
curl -s -o /dev/null -w '%{http_code}\n' -X POST "https://$PROJECT_REF.supabase.co/functions/v1/sms-ingest" \
  -H "x-ingest-secret: wrong" -H "Content-Type: application/json" -d '{"text":"..."}'
# → 401

# 3-6) 카드 소유자 힌트(owner) 지정 — 같은 발급사/서브카드가 여러 장일 때
curl -s -X POST "https://$PROJECT_REF.supabase.co/functions/v1/sms-ingest" \
  -H "x-ingest-secret: $SECRET" -H "Content-Type: application/json" \
  -d '{"text":"OOO 님, 현대 네이버 승인 100,000원 일시불, 12/16 16:09 가맹점명","owner":"은호"}'
# → 은호네이버 / 소이네이버 가 함께 있어도 owner 에 해당하는 카드를 우선 매칭
```

---

## 4. 아이폰 단축어 설정 (자동화)

### 4-1. 자동화 만들기

1. **단축어** 앱 → 아래 **자동화** 탭 → 오른쪽 위 **＋**
2. 트리거로 **메시지** 선택
   - **발신자**: 카드사/은행 발신 번호만 지정하는 것을 권장 (예: 신한카드 `1544-7000`, 삼성카드 `1588-8700`, 현대카드 `1577-6000`, KB국민카드 `1588-1688`, 롯데카드 `1588-8100`, NH농협카드 `1644-4000`, 하나카드 `1800-1111`, 우리카드 `1588-9955`, 네이버페이 등). 비워 두면 **모든 문자**에 대해 실행됩니다.
   - (선택) **메시지 내용에 다음 포함**: `승인` — 잡담 문자까지 함수를 호출하지 않게 줄여 줍니다.
3. **실행 전에 묻기 / 실행 시 확인** 을 **끄고** → **즉시 실행** 으로 설정 (iOS 15 이상 자동화에서 "실행 시 확인" 해제)
4. **다음 동작** 에서 **URL의 콘텐츠 가져오기** 추가 → 펼치기:

| 항목 | 값 |
|---|---|
| URL | `https://<project-ref>.supabase.co/functions/v1/sms-ingest` |
| 방법 | `POST` |
| **헤더** (추가) | 키: `x-ingest-secret` / 값: `<SMS_INGEST_SECRET>` |
| 헤더 (추가) | 키: `Content-Type` / 값: `application/json` |
| **요청 본문** | `JSON` 선택 → 아래 필드 추가 |

**요청 본문(JSON) 필드** — 오른쪽 값 칸을 탭하면 위쪽에 변수 선택이 나옵니다:

| 키 | 타입 | 값 (변수) |
|---|---|---|
| `text` | 텍스트 | **메시지 내용** (`메시지 내용` 변수. 자동화에서는 "단축어 입력" 대신 "메시지 내용"이 제공됩니다) |
| `sender` | 텍스트 | **발신자** (변수) |
| `received_at` | 텍스트 | (선택) **현재 날짜** → 날짜 포맷 `ISO 8601` (없으면 서버 수신 시각 사용) |
| `book_name` | 텍스트 | (선택) `은호` 처럼 고정 가계부를 강제하고 싶을 때만. 기본은 매칭된 카드의 기본 가계부 → 없으면 기본 가계부 |
| `owner` | 텍스트 | (선택) `은호` 또는 `소이`. `은호네이버`·`소이네이버`처럼 같은 발급사/서브카드 카드가 2장 이상이고 승인 문자에 끝 4자리가 없을 때 **소유자 카드 우선 매칭**에 사용. 키 이름은 `owner` 대신 `user`·`holder` 도 같은 값으로 인정 |

> `owner` 사용법: 값은 `은호` / `소이` 로 보내면 됩니다(`이은호`→`은호`, `이소이`→`소이`, `은호님`→`은호` 로 자동 정규화).
> 후보 중 카드 이름이 `은호*` 또는 `소이*` 인 카드가 정확히 1장이면 그 카드를 신뢰도 `high` 로 선택하고, 여러 장이면 그 안에서 가나다순으로 고릅니다.
> `owner` 를 생략해도 문자 원문에 `은호`/`소이`(또는 `이은호`/`이소이`)가 단어 경계로 있으면 자동 감지하며, 가맹점명(`소이마트` 등) 안의 글자는 감지하지 않습니다.
> 카드 끝 4자리(`last4`)가 문장에 있어 일치하는 카드가 있으면 `owner` 보다 끝 4자리 매칭이 우선합니다.

> 팁: JSON 본문 대신 "요청 본문"을 `텍스트`로 고르고 값에 메시지 내용 변수만 넣어도 됩니다
> (함수가 JSON 이 아닌 본문을 `text` 원문으로 받습니다). 다만 발신자·가계부 지정이 안 되므로 JSON 방식을 권장합니다.

5. 첫 실행 때 iOS 가 **"<project-ref>.supabase.co 의 콘텐츠를 가져오도록 허용할까요?"** 라고 물으면 **항상 허용**.
6. 자동화를 저장하고, **테스트 문자**를 본인 번호나 카드사 샘플로 받아 확인:
   - 자동화 목록에서 방금 만든 자동화를 눌러 **"지금 실행"**(또는 `text`에 문자가 들어가도록 테스트 발송)
   - 앱 → 설정(관리) → **문자 규칙** → 최근 처리 결과/`ledger_ingest_logs` 확인

### 4-2. 수동 테스트용 단축어 (선택)

자동화 전에, **단축어** 탭에서 새 단축어를 만들어 같은 "URL의 콘텐츠 가져오기" 동작을 넣고
`text` 값만 고정 문자열로 두어 실행해 보면 빠르게 동작을 확인할 수 있습니다.

---

## 5. 문자 규칙 (제외 / 치환)

규칙은 DB 테이블 `ledger_sms_rules` 에 있고, 앱의 **설정 → 문자 규칙** 화면에서 추가/수정/온오프할 수 있습니다.
(함수는 매 요청마다 활성 규칙을 새로 읽으므로 앱에서 바꾸면 즉시 반영됩니다.)

| 규칙 | rule_type | match_mode | pattern | replacement | 설명 |
|---|---|---|---|---|---|
| 정수기 렌탈 제외 | `exclude` | `contains` | `정수기` | — | 문자가 패턴을 포함하면 아예 기록하지 않음 |
| 카페 표기 통일 | `replace` | `contains` | `스타벅스` | `카페 스타벅스` | 원문을 치환한 뒤 파싱 |
| GS25 표기 | `replace` | `regex` | `GS\d{2}` | `편의점 GS25` | 정규식 치환 (`$1` 그룹 사용 가능) |
| 가맹점만 따로 치환 | `replace` | `contains` | `쿠팡` | `온라인쇼핑 쿠팡` | `target_field = merchant` (파싱 후 가맹점에만 적용) |

- **제외 규칙이 항상 먼저** 적용됩니다(치환 규칙보다 우선).
- 우선순위(`priority`)가 낮은 규칙부터 적용되고, 규칙이 여러 개면 순서대로 이어서 치환됩니다.
- 잘못된 정규식은 경고만 남기고 건너뜁니다(문자 처리 전체가 실패하지 않음).

SQL 로 바로 넣는 예:

```sql
insert into public.ledger_sms_rules (name, rule_type, match_mode, pattern, replacement, target_field, priority)
values
  ('정수기 렌탈 제외', 'exclude', 'contains', '정수기', '', 'raw', 10),
  ('스타벅스 표기', 'replace', 'contains', '스타벅스', '카페 스타벅스', 'raw', 20);
```

---

## 6. 인식 규칙 요약

| 항목 | 내용 |
|---|---|
| 카드사 | 신한 / 삼성 / 현대 / KB국민 / 롯데 / NH농협 / 하나 / 우리 / 네이버페이 |
| 카드 생략형 | `현대 네이버`, `현대 체크`, `현대 에너지`, `현대 롯데`처럼 카드사명 뒤에 `카드` 없이 제휴/서브 카드명·카드 종류가 오는 형식과 `신한 승인`, `신한(9999)승인`, `[신한]` 같은 생략형을 승인 문맥에서 인식(현대백화점·삼성전자·신한은행 등 오탐 방지) |
| 제휴/서브 카드 | `현대 네이버` → `네이버`, `현대 에너지` → `에너지`, `현대 롯데` → `롯데` 로 서브 카드명을 함께 추출(`sub_card`) |
| 은행 | 신한은행 / 국민은행 / 하나은행 / 우리은행 / 농협은행 / 카카오뱅크 / 토스뱅크의 `출금`(→지출)·`입금`(→수입) |
| 금액 | `15,000원` 형태. **잔액·누적·한도·가용·잔여·포인트·캐시백·할인·적립** 뒤 금액은 제외 |
| 일시 | `12/19 14:32`, `12.19 14:32`, `12월 19일 14:32`, `2026-12-19 14:32`. 연도가 없으면 수신일 기준(연말/연초 자동 보정), 시간대는 Asia/Seoul |
| 가맹점 | 금액/일시불/날짜·시간 뒤의 꼬리 문장. `(주)`·마스킹 카드번호(`1234*`)·마스킹 이름(`홍*동`)·키워드는 제거 |
| 카드 매칭 | 제휴/서브 카드명 우선(`네이버` → `은호네이버`, `에너지` → `은호에너지`, `롯데` → `은호롯데`) → 발급사 일치 + `last4` 일치(높은 신뢰도) → 발급사 단일 후보 → **소유자(owner) 힌트 또는 문자 원문의 `은호`/`소이` 자동 감지로 이름이 `은호*`/`소이*` 인 카드 우선 매칭(후보 1장이면 high)** → 이름에 발급사 핵심어 포함(`은호네이버` ↔ `네이버페이`) → 가나다순 |
| 소유자(owner) | 요청 본문 `owner`(별칭 `user`·`holder`)가 최우선 → 없으면 문자 원문에서 `이은호`/`은호`→`은호`, `이소이`/`소이`→`소이` 자동 감지(한글 단어 내부·가맹점명 오탐 방지) |
| 즉시결제 | 매칭된 카드의 `is_instant_settlement = true` 이면 `is_instant_settlement=true`, `settlement_status='unsettled'` 로 저장 → 앱 카드 화면의 **즉시결제 정산판**에 표시 |
| 가계부 귀속 | **키워드 → 가계부 자동 이동 규칙(`ledger_settings.extra.smsRoutes`) 일치 시 그 가계부(최우선)** → 요청 `book_id` → `book_name` → 카드의 `default_book_id` → 기본 가계부. 자동 이동 규칙은 앱 `더보기 → 문자 인식 규칙 → 키워드 → 가계부 자동 이동`에서 등록·수정·순서(↑↓) 변경하며, 제외/치환 규칙 적용 뒤의 가맹점·치환 원문에서 키워드를 우선순위 순으로 찾습니다(추가 SQL 불필요 — Edge Function 재배포 필요) |
| 중복 방지 | `ingest_hash = SHA-256(발신자 + 정규화 원문)` — 1차 조회 + `ledger_transactions_ingest_hash_uidx` unique index 2차 방어 |
| 취소/환불 | `취소`·`환불` 문자가 오면 기록하지 않고 `ledger_ingest_logs` 에 `canceled` 로 남김(기존 거래 차감은 하지 않음) |
| 네이버페이 충전 | `충전` 단독 문자는 `unsupported_charge` 로 스킵 |

---

## 7. 응답 코드

| HTTP | `status` | 의미 | 단축어 화면 |
|---|---|---|---|
| 200 | `inserted` | 거래 1건 저장 (실제 INSERT 는 201) | 정상 |
| 200 | `duplicate` | 같은 문자를 이미 기록함 | 정상(무시) |
| 200 | `excluded` | 제외 규칙에 걸림 (예: 정수기) | 정상(무시) |
| 200 | `canceled` | 취소/환불 문자 | 정상(무시) |
| 422 | `parse_failed` | 형식 미인식 (`unknown_issuer` / `amount_not_found` / `unsupported_charge`) | 경고 표시될 수 있음 — `ledger_ingest_logs` 확인 |
| 400 | `text_required` / `invalid_json` | 본문 확인 | 오류 |
| 401 | `unauthorized` | `x-ingest-secret` 불일치 | 오류 |
| 413 | `payload_too_large` | 8,000자 초과 | 오류 |
| 500 | `server_not_configured` / `internal_error` | 시크릿 미등록, DB 오류 | 오류 |

---

## 8. 문제 해결

| 증상 | 원인 / 해결 |
|---|---|
| 응답이 `401 {"error":"unauthorized"}` | 헤더 키가 `x-ingest-secret` 인지, 값 앞뒤 공백이 없는지, `supabase secrets set` 후 **재배포**했는지 확인 |
| 응답이 `{"code":"UNAUTHORIZED_INVALID_JWT"}` (게이트웨이 401) | `--no-verify-jwt` 없이 배포됨 → `supabase functions deploy sms-ingest --no-verify-jwt` 로 다시 배포 |
| `404` | URL 의 함수 이름 오타 (`/functions/v1/sms-ingest`) |
| 자동화가 실행되지 않음 | 단축어 앱 → 자동화 탭에서 해당 자동화가 **켜져 있는지**, "실행 시 확인"이 꺼져 있는지 확인. iOS 설정 → 단축어 → 고급에서 "자동화 실행 허용" 확인 |
| `parse_failed: unknown_issuer` | 카드사 명칭이 다른 새 형식. `parser.ts` 의 `CARD_ISSUERS` 에 추가하거나 치환 규칙으로 카드사명을 보정 |
| `parse_failed: amount_not_found` | 금액 형식이 `원`으로 끝나지 않는 등 특수 형식. 실제 문자 원문을 보고 `extractAmount` 보완 |
| 문자가 두 번 기록됨 | 같은 내용이지만 발신자가 다르면 해시가 달라짐 → “발신자”를 고정해 보내도록 자동화 트리거의 발신자를 지정 |
| 즉시결제 카드인데 일반 지출로 저장됨 | `ledger_cards.is_instant_settlement = true` 와 `default_book_id` 설정 확인 (앱 → 설정 → 카드 관리) |
| 카드가 `card=null` 로 저장됨 | `ledger_cards` 의 `issuer`(예: `신한`, `네이버페이`)나 이름·`last4` 확인. 카드 미매칭이어도 거래는 저장됨(카드만 비어 있음) |

---

## 9. 보안 체크리스트

- [ ] `SMS_INGEST_SECRET` 은 32바이트 이상 임의 문자열, URL 쿼리에 넣지 말 것(헤더만)
- [ ] `service_role` 키는 아이폰에 저장하지 않음 (Supabase 서버 시크릿으로만)
- [ ] 함수는 `--no-verify-jwt` 로 배포하되, 내부에서 시크릿을 타이밍 세이프 비교로 검증
- [ ] `ledger_ingest_logs` 는 멤버 SELECT 만 가능, INSERT/UPDATE/DELETE 는 service_role 전용(RLS)
- [ ] 유출 의심 시: `supabase secrets set SMS_INGEST_SECRET=<새 값>` 후 단축어 헤더 값만 교체
- [ ] Supabase Auth 는 부부 2개 계정만 두고, `ledger_members` 화이트리스트에 등록된 계정만 모든 ledger_* 접근 가능
