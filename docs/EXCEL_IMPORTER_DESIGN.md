# 📊 함쓰 가계부 Excel 이관 설계 — `1999.01.01 - 9999.12.31` 전체 기간 AUTO Excel

> 목적: 기존 **함쓰 가계부(`money.gglab.app`)** 에서 내려받은 **전체 기간(`1999.01.01 - 9999.12.31`) AUTO Excel** 파일을
> 부부 전용 가계부(Supabase)로 **한 번에, 안전하게, 되돌릴 수 있게** 옮긴다.
> 이 문서는 설계 문서이며, 앱(`index.html`)의 **설정 → Excel 백업 → Excel 복원/가져오기** 에서
> 이 설계의 흐름(SheetJS 업로드 → 컬럼 매핑 → 미리보기 → 일괄 반영 → 되돌리기)을 **데모(localStorage)와 로그인 상태의 실제 Supabase DB** 양쪽에서 사용할 수 있다.
>
> **저장소/배포 경로**: GitHub 저장소 `couple-household` · GitHub Pages `https://dmsgh5634-cell.github.io/couple-household/` (배포됨)

---

## 1. 범위와 가정

| 구분 | 내용 |
|---|---|
| 입력 | 함쓰에서 내려받은 `.xlsx` (또는 `.xls`/`.csv`) 1개 파일. 1999-01-01 ~ 9999-12-31 전체 기간(수십~수만 행) |
| 처리 위치 | **브라우저(클라이언트)에서 SheetJS 로 파싱·검증·미리보기** → 확정 시 DB 반영 |
| 보안 | 파일은 외부 서버에 업로드되지 않고, DB 반영은 로그인한 멤버(`authenticated`)의 RLS 권한으로만 수행 |
| 산출물 | `ledger_transactions` (+ 미등록 분류/자산/카드/가계부 자동 생성) + `ledger_import_batches` 기록 |
| 되돌리기 | `import_batch_id` 단위로 일괄 삭제(롤백) |
| 전제 | 함쓰 export 의 정확한 헤더 문자열은 파일마다/버전마다 다를 수 있으므로 **헤더 자동 감지 + 수동 매핑 UI** 를 기본으로 한다 |

### 1-1. 확정된 함쓰가계부 Excel 백업 구조 (시트 `함쓰가계부`, A~T 20개 컬럼)

이은호 님 측에서 확인된 실제 함쓰 Excel 백업은 **단일 시트 `함쓰가계부`** 이며, 정확한 20개 컬럼 헤더는 아래와 같다.
헤더 시그니처(`기본통화금액` · `분류그룹` · `출금자산` · `입금자산` 존재)로 자동 인식하고, 아래 표대로 매핑한다.

| # | 정확한 컬럼명 | 타입 | 내부 매핑 | 처리 규칙 |
|---|---|---|---|---|
| 1 | `날짜` | 문자열 **`YYYYMMDD` 8자리** (Excel 시리얼 아님) | `date` | `20240305` → `2024-03-05` 로 변환 |
| 2 | `구분` | 문자열 (`지출`, `수입`, `이체`) | `kind` | §3-3 동의어 매핑 |
| 3 | `기본통화` | 문자열 (`KRW`) | `baseCurrency` | 참고 보존 |
| 4 | `기본통화금액` | 숫자 | `amount` | 가져오기 금액(필수, 양수) |
| 5 | `내용` | 문자열 | `merchant` | 가맹점/내역 |
| 6 | `분류그룹` | 문자열 | `parent` | 대분류 |
| 7 | `분류` | 문자열 | `child` | 소분류 |
| 8 | `태그` | 문자열, **쉼표(`,`) 구분만 사용** | `tags` | 값 안의 `#` · `/` 는 태그 일부로 보존하고 쉼표로만 분리(§3-4) |
| 9 | `보조통화` | 문자열 (`KRW`, `USD`) | `subCurrency` | KRW 가 아닐 때 미리보기에 `외화 USD ...` 표시 |
| 10 | `보조통화환율` | 숫자 | `subRate` | 외화 환율(소수 허용) |
| 11 | `보조통화금액` | 숫자 | `subAmount` | 외화 금액 |
| 12 | `출금자산유형` | 문자열 (빈 값 허용) | `outAssetType` | `카드`/`credit`/`체크`/`신용` 등이면 카드로 판별 |
| 13 | `출금자산` | 문자열 (빈 값 허용) | `outAsset` | 지출: 자산/카드, 이체: 출금 자산(`asset_id`) |
| 14 | `입금자산유형` | 문자열 (빈 값 허용) | `inAssetType` | 수입/이체의 입금 쪽 유형 |
| 15 | `입금자산` | 문자열 (빈 값 허용) | `inAsset` | 수입: 자산/카드, 이체: 도착 자산(`to_asset_id`) |
| 16 | `할부여부` | Excel boolean (`t="b"`, `0`/`1`/`true`/`false`) | `installmentFlag` | 불리언으로 파싱 |
| 17 | `할부개월` | 숫자/빈 값 가능 | `installmentMonths` | 예: 3 |
| 18 | `할부총개월` | 숫자/빈 값 가능 | `installmentTotalMonths` | 예: 6 → 표시 `할부 3/6개월` |
| 19 | `메모` | 문자열 (빈 셀 생략 가능) | `memo` | 비어 있으면 빈 문자열 |
| 20 | `등록자` | 문자열 | `registrant` | 거래에 참고 보존 + 미리보기 표시 |

- `시간` 컬럼은 없다(날짜만 `YYYYMMDD`). 시간이 없으므로 `txn_time = null`.
- `가계부` 컬럼은 없다 → 가져오기 모달의 **기본 가계부** 로 귀속한다.
- `카드` 컬럼도 따로 없다 → `출금자산유형`/`출금자산`(수입은 입금 쪽)으로 카드/자산을 판별한다:
  - 유형 문자열에 `카드` 가 있으면 카드, 없으면 자산으로 본다. 유형이 비어 있으면 기존 카드 목록에서 이름을 먼저 찾아본다.
  - 카드가 `은호네이버`·`은호에너지`·`은호롯데` 처럼 즉시결제 카드이면 거래에도 `is_instant_settlement = true`, `settlement_status = 'unsettled'` 를 반영해 정산판에 올린다.
- `할부여부`·`할부개월`·`할부총개월` 은 거래 객체에 `installmentLabel`(예: `할부 3/6개월`)로, 보조통화는 `subCurrency`/`subRate`/`subAmount` 로, `등록자` 는 `registrant` 로 보존한다. 실제 DB(로그인 모드)에서는 `ledger_transactions` 의 `installment_label`·`sub_currency`·`sub_rate`·`sub_amount`·`registrant` 컬럼에 저장된다(이 컬럼이 없는 v1 DB에서는 앱이 자동 감지해 이 필드만 생략하고 나머지를 저장한다).
- 파일 내 완전 중복(해시 일치) 1행과 금액 누락 오류 1행을 포함한 샘플 픽스처:
  `scripts/fixtures/hansseu_sample_20col.xlsx` (생성 스크립트 `scripts/make_hansseu_fixture.py`).

> 일반/자체 백업 파일(`거래내역` 시트, `가계부·날짜·시간·구분·금액·대분류·소분류·자산·카드·가맹점·태그·메모·…`)은 기존 후보 헤더 사전(§1-2)으로 **1순위 자동 인식**한다.

### 1-2. 일반/자체 백업 후보 헤더 사전 (자동 감지)

| 내부 필드 | 후보 헤더(정규화 비교) | 필수 | 비고 |
|---|---|---|---|
| **날짜** | `날짜`, `일자`, `거래일`, `거래일자`, `사용일`, `사용일자`, `date`, `결제일` | ✅ | `YYYYMMDD` 8자리, `YYYY.MM.DD`, `YYYY-MM-DD`, `YYYY/MM/DD`, Excel 날짜/시리얼 |
| **시간** | `시간`, `시각`, `거래시간`, `time` | | 날짜 셀에 `YYYY.MM.DD HH:MM` 이 함께 있으면 거기서 분리 |
| **구분** | `구분`, `유형`, `타입`, `수입/지출`, `수지`, `kind`, `type` | ✅ | `지출/수입/이체` (동의어 매핑은 §3-3) |
| **금액** | `금액`, `사용금액`, `결제금액`, `출금`, `amount`, `합계` | ✅ | `15,000`, `15,000원`, `-15,000`, `(15,000)` 허용 |
| **대분류** | `대분류`, `분류1`, `카테고리대`, `분류(대)` | | 없으면 `분류` 1개 컬럼을 `/`, `>`, `›` 로 분리 시도 |
| **소분류** | `소분류`, `분류2`, `카테고리소`, `분류(소)`, `분류`, `카테고리` | | 대분류가 없으면 소분류를 대분류로 승격하거나 `미분류` 아래에 둠 |
| **결제수단 / 자산** | `자산`, `계좌`, `결제수단`, `결제계좌`, `asset`, `account` | | 카드 목록에 먼저 매칭 → 없으면 자산으로 매칭 |
| **카드** | `카드`, `카드명`, `카드사`, `card` | | 카드 이름/발급사 매칭 |
| **가계부** | `가계부`, `장부`, `book` | | 값이 없거나 매칭 실패 시 **가져오기 대상 가계부** 로 일괄 귀속 |
| **가맹점** | `가맹점`, `사용처`, `상호`, `거래처`, `내역`, `품목`, `merchant`, `description`, `내용` | | |
| **메모** | `메모`, `비고`, `memo`, `note` | | |
| **태그** | `태그`, `tags` | | `#태그`, `태그1,태그2`, 배열 |
| **저축·종신보험** | `저축여부`, `저축·보험` | | 없으면 분류의 `is_savings_or_insurance` 로 판단 |

---

## 2. 전체 파이프라인

```
① 파일 선택 (.xlsx)
      │  FileReader → ArrayBuffer → XLSX.read(buf, {type:'array', cellDates:true, dense:false})
      ▼
② 시트 선택 & 헤더 행 감지
      │  - '거래내역'(자체 백업) → '함쓰가계부'(실제 함쓰 20컬럼) → 첫 시트 순으로 선택
      │  - 위쪽 빈 행/제목 행 건너뛰고 헤더 행 자동 감지(함쓰가계부 시그니처면 20컬럼 전용 매핑)
      ▼
③ 컬럼 매핑
      │  - 후보 헤더 사전(§1-1)으로 자동 매핑
      │  - 사용자가 드롭다운으로 수정 (필수: 날짜·구분·금액)
      │  - 매핑 프리셋은 localStorage 에 저장해 다음 업로드에 재사용
      ▼
④ 행 정규화 (클라이언트, 1,000행 단위 청크로 진행률 표시)
      │  날짜/시간 → KST 리터럴, 금액 → number, 구분 동의어 → income/expense/transfer,
      │  분류·자산·카드·가계부 이름 → 정규화 키(공백 제거·소문자)
      ▼
⑤ 참조 자동 매칭 (ledger_categories / ledger_assets / ledger_cards / ledger_books)
      │  - 이름 완전일치 → 부분일치(공백/‘·’/대소문자 무시)
      │  - 미등록 항목은 "자동 생성" 또는 "미매핑(검토 필요)" 으로 분류
      │  - 사용자가 미등록 항목을 기존 항목에 연결하거나 이름을 확정
      ▼
⑥ 중복 검사
      │  - ingest_hash = SHA-256("excel|가계부|날짜|시간|구분|금액|가맹점|메모")
      │  - 파일 내 중복 / DB 기존 행 일치 → '중복(건너뜀)'
      │  - 날짜+금액+가맹점 일치(해시 다름) → '중복 의심' (기본 제외, 사용자가 포함 선택)
      ▼
⑦ 미리보기 (가상 스크롤/페이지네이션 100행씩)
      │  - 상태 칩: 신규 / 중복 / 중복 의심 / 오류(사유)
      │  - 요약: 전체 N행 · 신규 n · 중복 n · 의심 n · 오류 n · 자동 생성 분류/자산/카드 n
      │  - 행 단위 포함/제외 체크박스, 오류 행 필터
      ▼
⑧ 일괄 반영 (트랜잭션)
      │  - 권장: 단일 RPC `ledger_import_commit(...)` (1개 트랜잭션 — 성공 or 전체 롤백)
      │  - 대용량(> 5,000행): 500행 청크 + `ledger_import_batches` 진행 상태, 실패 시 배치 단위 롤백
      ▼
⑨ 결과 & 되돌리기
         - 결과 요약(반영 n행, 건너뜀 n, 오류 n, batch id)
         - [이 가져오기 되돌리기] → `ledger_rollback_import(batch_id)` → 해당 배치 행 삭제
         - `ledger_ingest_logs` 대신 `ledger_import_batches` 에 결과/오류 요약 기록
```

---

## 3. 값 정규화 규칙

### 3-1. 날짜 / 시간
- `XLSX.read(..., { cellDates: true })` 로 읽어 Excel 시리얼/Date 셀을 Date 로 받는다.
  - ⚠️ Excel 의 1900 날짜 체계(1900-02-29 유령 날짜)와 `1899-12-30` 기준 시리얼을 주의: SheetJS 가 보정하지만,
    1900-01-01 이전/`0` 값은 오류로 처리한다.
  - **함쓰가계부 `날짜` 는 문자열 `YYYYMMDD` 8자리** (예: `20240305` → `2024-03-05`). Excel 시리얼/Date 셀이 아니다.
  - 셀이 문자열 `2024.03.05` / `2024-03-05` / `2024/3/5` / `2024년 3월 5일` 이면 정규식으로 분해.
  - `2024.03.05 14:32` 처럼 날짜+시간이 한 셀이면 날짜/시간을 분리.
  - Date 객체는 **UTC 변환 없이** 연·월·일·시·분을 그대로 읽어 `YYYY-MM-DD` / `HH:MM` 문자열로 만든다
    (Excel 은 시간대가 없는 로컬 날짜이므로 KST 로 간주).
- 시간이 없으면 `txn_time = null`.
- 연도 4자리 필수. `24.03.05` 같은 2자리 연도는 2000년대로 보정(1999년 이전 데이터는 4자리로 확인).

### 3-2. 금액
```text
"15,000"      → 15000
"15,000원"    → 15000
"-15,000"     → 15000 (부호는 행 단위로 처리; 출금/지출이면 양수)
"(15,000)"    → 15000 (회계 음수 표기)
"1.5e4"       → 15000 (숫자 셀)
"" / 0 / NaN  → 오류 'amount_missing'
```
- 금액은 항상 **양수**로 저장(스키마 `check (amount > 0)`). 음수는 구분을 뒤집어 해석(음수 지출 → 수입? ❌ → 오류로 두고 검토).
- 소수점(원 단위 미만)은 `round(값)`.

### 3-3. 구분(수입/지출/이체) 동의어
| 내부 값 | 허용 동의어(정규화 후 비교) |
|---|---|
| `expense` | 지출, 출금, 사용, 결제, 카드, 현금, 변동지출, 고정지출, spent, out |
| `income` | 수입, 입금, 받음, 급여, income, in |
| `transfer` | 이체, 이동, 송금, 저축이체, transfer |
| 오류 | 위 어디에도 없음 → `kind_unknown` |

- 이체(`transfer`)는 `to_asset_id` 가 필요하다(스키마 CHECK). 실제 함쓰가계부(§1-1)에는 `출금자산`·`입금자산` 컬럼이 있으므로
  이체는 `출금자산 → asset_id`, `입금자산 → to_asset_id` 로 매핑한다(둘이 같은 자산이면 오류).
  일반 형식처럼 상대 계좌 컬럼이 없으면 `to_asset_id` 없이 남겨 **수동 확인 필요** 로 둔다.

### 3-4. 분류 / 태그
- 대분류·소분류가 각각 있으면 그대로, `분류` 한 컬럼이면 `/`, `>`, `›` 로 분리.
- 소분류가 없으면 `소분류 = 대분류`, `대분류 = '미분류'`? → **대분류만 있으면 소분류를 `기본`으로 두지 않고 `소분류 = 대분류` 로 복제**해 검색 편의 유지.
- 태그:
  - **함쓰가계부 `태그` 컬럼은 쉼표(`,`)만 구분자로 사용**한다. 값 안에 `#` 이나 `/` 가 들어갈 수 있으므로 `#`·`/` 로 split하지 않고 그대로 태그 값의 일부로 보존한다(예: `#점심/간단,테스트` → `["#점심/간단", "테스트"]`).
  - 일반/자체 백업 형식은 기존처럼 `#` 제거 후 `,`·공백 분리, 중복 제거, 20자 제한.
- `is_savings_or_insurance` 는 분류 매칭 결과를 따른다. 새로 만들 때 이름에 `저축|적금|청약|연금|종신` 이 포함되면 `true` 로 제안.

---

## 4. 참조 자동 매칭 · 자동 생성

### 4-1. 정규화 키
```js
function normKey(s) {
  return String(s ?? "").trim().toLowerCase()
    .replace(/\s+/g, "")
    .replace(/[·・,\-_/()]/g, "");
}
```
`"(주)스타벅스"` vs `"스타벅스"` 같은 차이는 가맹점에만 적용하고, 분류/자산/카드는 `normKey` 로 비교한다.

### 4-2. 매칭 순서
1. **정확 일치**(trim 후 동일)
2. **정규화 일치**(공백·기호 무시)
3. **포함 일치**(예: `신한카드` ↔ `신한`) — 후보가 1개일 때만 자동 선택, 2개 이상이면 사용자 선택
4. 실패 → 미등록 목록에 모아 **미리보기 단계에서 일괄 결정**:
   - [ ] 새로 만들기 (이름 확정, 대분류 지정, 저축·보험 여부)
   - [ ] 기존 항목에 연결 (드롭다운)
   - [ ] 건너뛰기(해당 행 오류 처리)

### 4-3. 자동 생성 기본값
| 대상 | 새로 만들 때 기본값 |
|---|---|
| 분류 | `parent_name` = 매핑된 대분류 또는 `미분류`, `kind = expense`(수입 행이면 income), `is_savings_or_insurance` = 이름 패턴 추론 |
| 자산 | `name`, `asset_type = 'bank_account'`(이름에 `현금`이면 `cash`, `적금/예금`이면 `savings`), `initial_balance = 0` |
| 카드 | `name`, `issuer` = 이름에서 카드사 추론(신한/삼성/현대/KB/롯데/NH/하나/우리/네이버), `card_type='credit'`, `is_instant_settlement=false`(이름에 `네이버|에너지` 등 관리 규칙에 따라 수동 설정) |
| 가계부 | 새로 만들지 않음. 미매칭 행은 **가져오기 대상 가계부(드롭다운: 소은가게부/고정지출/은호)** 로 귀속 |

> 이미 있는 항목과 이름이 겹치지 않게, 자동 생성은 `ledger_import_commit` 안에서 `on conflict do nothing` + 재조회로 처리한다(중복 생성 방지).

### 4-4. 가계부 귀속 규칙 (함쓰 → 부부 가계부 3개)
- 함쓰에 `가계부` 컬럼이 있고 이름이 `소은가게부` / `고정지출` / `은호` 와 일치하면 그 가계부로.
- 아니면 가져오기 모달의 **기본 가계부** 선택값(기본: 현재 선택된 가계부)으로.
- 가져온 뒤 분류/태그로 재분류하는 것은 별도 일괄 편집(2차)에서 지원.

---

## 5. 중복 검사

### 5-1. `ingest_hash` 공식 (결정적, 재업로드에도 동일)
```text
ingest_hash = SHA-256(
  "excel|" + book_id + "|" + date(YYYY-MM-DD) + "|" + (time ?? "") + "|" +
  kind + "|" + amount + "|" + norm(merchant) + "|" + norm(memo)
)
norm(x) = 공백 축소 + trim + 소문자
```
- 같은 파일을 두 번 올려도, 다른 기간 파일과 겹치는 행이 있어도 **같은 해시 → 중복(건너뜀)**.
- 문자(SMS)로 들어온 행과는 해시가 다르므로 자동으로 겹치지 않음 → §5-3 의 **중복 의심** 으로 잡아 준다.
- DB: `ledger_transactions_ingest_hash_uidx` (unique, where not null) 로 최종 방어.

### 5-2. 파일 내 중복
- 클라이언트에서 `Set<ingest_hash>` 로 1차 검사 → 두 번째 행부터 `duplicate_in_file` (건너뜀, 첫 행만 신규).
- 완전히 같은 행이 여러 개인데 실제로 여러 번 결제한 경우(예: 같은 날 같은 금액 커피 2잔)는
  `options.keepDuplicatesInFile = true` 로 파일 내 중복을 모두 신규로 허용할 수 있다(기본: 중복 처리).

### 5-3. 중복 의심(soft duplicate)
- 기존 거래 중 **같은 날짜 + 같은 금액 + 같은 구분** 이면서 (가맹점 또는 메모가 비어 있거나 유사) → `soft_duplicate`.
- 미리보기에서 기본 **제외(체크 해제)** 상태, 사용자가 체크하면 포함되어 반영됨.

### 5-4. 대조 쿼리 최적화
- DB 기존 해시 조회는 해시를 500개씩 묶어 `in.(...)` 로 조회(또는 `ledger_import_commit` 내부에서 `on conflict do nothing`).
- 27년치 30,000행 가정: 해시 30,000개 ≈ 60 × 500건 조회 → 수 초 내.

---

## 6. 미리보기 UI (가져오기 모달)

```
┌ Excel 복원/가져오기 ───────────────────────────────────────────────┐
│ 1) 파일 선택  [couple-ledger-backup-2026-12-19.xlsx]  (자체 백업 인식) │
│ 2) 옵션        기본 가계부 [소은가게부 ▾]  [x] 미등록 항목 자동 생성        │
│                [x] 중복(ingest_hash) 건너뛰기  [x] 파일 내 중복 허용     │
│ 3) 요약        전체 1,284 · 신규 1,102 · 중복 118 · 의심 9 · 오류 55       │
│                자동 생성: 분류 4 · 자산 1 · 카드 0                        │
│ 4) 매핑        날짜←A(날짜) 구분←C(구분) 금액←D(금액) 대분류←E ...  [수정]   │
│ 5) 미리보기    [전체][신규][중복][의심][오류]  [ ] 1 2024.03.05 식비 ...   │
│                ... (페이지 1/23)                                         │
│                                   [취소]  [1,102행 일괄 반영]            │
└────────────────────────────────────────────────────────────────────┘
```

- 페이지당 100행, 상태 필터 칩, 행 체크박스(신규·의심만 조작 가능), 오류 사유 표시.
- 반영 후 결과 카드: `반영 1,102행 · 건너뜀 127 · 오류 55` + **[이 가져오기 되돌리기]** 버튼.
- 되돌리기: 마지막(또는 선택한) 배치의 `import_batch_id` 행만 삭제. 자동 생성된 분류/자산/카드는 다른 행이 쓰고 있지 않으면 함께 정리(선택).

---

## 7. 일괄 반영 전략

### 7-1. 권장안: 단일 RPC 트랜잭션 (`ledger_import_commit`)

Supabase JS 클라이언트는 HTTP 요청 단위라 여러 INSERT 를 하나의 트랜잭션으로 묶을 수 없다.
따라서 **하나의 RPC 함수(=하나의 PostgreSQL 트랜잭션)** 로 다음을 원자적으로 실행한다.

1. `ledger_import_batches` 행 생성 (`status='committing'`)
2. 미등록 분류/자산/카드 생성 (`insert ... on conflict do nothing` → 재조회로 id 확보)
3. `ledger_transactions` 일괄 INSERT (`jsonb_to_recordset` + `on conflict (ingest_hash) do nothing`)
4. `GET DIAGNOSTICS n = ROW_COUNT` 로 실제 반영 행 수 계산 → 배치 행 업데이트(`status='completed'`)
5. 예외 발생 시 함수 전체가 롤백(트랜잭션) → 아무것도 남지 않음. 오류는 호출자에게 반환

- 함수는 `security invoker` 로 만들어 **호출한 멤버의 RLS 를 그대로 적용**받는다(정책: `ledger_is_member()`). 별도 service key 불필요.
- 행 수 제한: jsonb 1회 5,000행 이하 권장(요청 크기 수 MB). 5,000행 초과는 클라이언트가 나눠 호출한다.

### 7-2. 대용량(> 5,000행) 청크 모드
- 500행씩 N회 `ledger_import_commit`? → 배치가 나뉘면 부분 실패 시 앞 배치가 남는다.
- 그래서 청크 모드에서는 **같은 `batch_id` 를 유지**하며 `ledger_import_commit(p_batch_id, p_rows)` 를 호출하고,
  - 각 호출은 같은 배치에 `insert ... on conflict do nothing`
  - 모두 끝나면 `ledger_import_finalize(p_batch_id)` 로 카운트 확정
  - 중간 실패 시 클라이언트가 `ledger_rollback_import(p_batch_id)` 호출 → 이미 들어간 행 삭제(보상 트랜잭션)
- 진행률 표시: `반영 1,500 / 12,400행`.

### 7-3. 클라이언트 구현(현재 `index.html`)과의 관계
- 데모는 localStorage 를 DB 처럼 사용하므로 **즉시 반영 + 배치 단위 되돌리기**가 그대로 동작한다.
- 로그인 모드(실제 Supabase DB)에서는 아래 순서로 REST 를 호출한다(전용 RPC 없이 동작).
  1) 미등록 분류·자산·카드는 자동 생성분을 먼저 upsert
  2) `ledger_import_batches` 에 배치 1행 기록(`file_name`, `source`, `row_count`, `inserted_count`, `skipped_count`, `options.created`)
  3) `ledger_transactions` 에 청크(150행) 단위 upsert — 각 행에 `import_batch_id`·`ingest_hash`·`source='excel_import'` 포함
  4) 미리보기 단계에서 기존 DB의 `ingest_hash`(전체 조회)와 `같은 날짜·금액·구분·가맹점` 유사 중복을 검사해 `중복`/`의심`/`신규`/`오류` 로 분류
  5) 되돌리기: `DELETE /rest/v1/ledger_transactions?import_batch_id=eq.<배치>` → `DELETE /rest/v1/ledger_import_batches?id=eq.<배치>`
- 아래 RPC 초안은 수천~수만 행 이관을 단일 트랜잭션으로 묶어야 할 때 쓸 수 있는 대안이다.

### 7-4. RPC SQL 초안 (트랜잭션 원자성이 필요할 때 — 현재 앱은 사용하지 않음)

```sql
-- 배치 1개를 만들고(또는 기존 배치에) 행들을 한 트랜잭션으로 반영
create or replace function public.ledger_import_commit(
  p_batch   jsonb,   -- { id?, file_name, source, options }
  p_rows    jsonb,   -- [{ row_no, book_id, txn_date, txn_time, kind, amount,
                     --    category_path, asset_name, card_name, merchant, memo, tags,
                     --    is_savings_or_insurance, ingest_hash }]
  p_options jsonb default '{}'::jsonb  -- { auto_create_refs: true }
) returns jsonb
language plpgsql
security invoker
set search_path = public, pg_temp
as $$
declare
  v_batch_id uuid;
  v_inserted int := 0;
  v_skipped  int := 0;
  v_row      jsonb;
  v_category uuid;
  v_asset    uuid;
  v_card     uuid;
  v_parent   text;
  v_name     text;
  v_tx_id    uuid;
begin
  if not public.ledger_is_member() then
    raise exception 'not a ledger member' using errcode = '42501';
  end if;

  -- 1) 배치 생성(또는 재사용)
  v_batch_id := nullif(p_batch->>'id', '')::uuid;
  if v_batch_id is null then
    insert into public.ledger_import_batches (file_name, source, row_count, status, options, created_by)
    values (coalesce(p_batch->>'file_name', 'import.xlsx'),
            coalesce(p_batch->>'source', 'hansseu_excel'),
            jsonb_array_length(p_rows), 'committing',
            coalesce(p_batch->'options', '{}'::jsonb), auth.uid())
    returning id into v_batch_id;
  end if;

  -- 2) 행 반영
  for v_row in select value from jsonb_array_elements(p_rows)
  loop
    -- 2-a) 분류 매칭/자동 생성 (category_path = '대분류/소분류')
    v_category := null;
    if coalesce(v_row->>'category_path', '') <> '' then
      v_parent := split_part(v_row->>'category_path', '/', 1);
      v_name   := coalesce(nullif(split_part(v_row->>'category_path', '/', 2), ''), v_parent);
      select c.id into v_category
        from public.ledger_categories c
       where c.parent_name = v_parent and c.name = v_name
       limit 1;
      if v_category is null and coalesce((p_options->>'auto_create_refs')::boolean, true) then
        insert into public.ledger_categories (parent_name, name, kind, is_savings_or_insurance)
        values (v_parent, v_name, coalesce(v_row->>'kind', 'expense'),
                coalesce((v_row->>'is_savings_or_insurance')::boolean, false))
        on conflict do nothing
        returning id into v_category;
        if v_category is null then
          select c.id into v_category from public.ledger_categories c
           where c.parent_name = v_parent and c.name = v_name limit 1;
        end if;
      end if;
    end if;

    -- 2-b) 자산 매칭/자동 생성
    v_asset := null;
    if coalesce(v_row->>'asset_name', '') <> '' then
      select a.id into v_asset from public.ledger_assets a
       where a.name = v_row->>'asset_name' limit 1;
      if v_asset is null and coalesce((p_options->>'auto_create_refs')::boolean, true) then
        insert into public.ledger_assets (name) values (v_row->>'asset_name')
        on conflict do nothing returning id into v_asset;
        if v_asset is null then
          select a.id into v_asset from public.ledger_assets a where a.name = v_row->>'asset_name' limit 1;
        end if;
      end if;
    end if;

    -- 2-c) 카드 매칭/자동 생성
    v_card := null;
    if coalesce(v_row->>'card_name', '') <> '' then
      select k.id into v_card from public.ledger_cards k
       where k.name = v_row->>'card_name' limit 1;
      if v_card is null and coalesce((p_options->>'auto_create_refs')::boolean, true) then
        insert into public.ledger_cards (name) values (v_row->>'card_name')
        on conflict do nothing returning id into v_card;
        if v_card is null then
          select k.id into v_card from public.ledger_cards k where k.name = v_row->>'card_name' limit 1;
        end if;
      end if;
    end if;

    -- 2-d) 거래 INSERT — ingest_hash 중복이면 조용히 건너뜀
    insert into public.ledger_transactions
      (book_id, txn_date, txn_time, kind, amount, category_id, asset_id, card_id,
       merchant, memo, tags, source, ingest_hash, import_batch_id)
    values
      ((v_row->>'book_id')::uuid,
       (v_row->>'txn_date')::date,
       nullif(v_row->>'txn_time', '')::time,
       v_row->>'kind',
       (v_row->>'amount')::numeric,
       v_category, v_asset, v_card,
       nullif(v_row->>'merchant', ''),
       nullif(v_row->>'memo', ''),
       coalesce(array(select jsonb_array_elements_text(coalesce(v_row->'tags', '[]'::jsonb))), '{}'::text[]),
       'excel_import',
       v_row->>'ingest_hash',
       v_batch_id)
    on conflict (ingest_hash) do nothing
    returning id into v_tx_id;

    if v_tx_id is not null then v_inserted := v_inserted + 1;
    else v_skipped := v_skipped + 1; end if;
  end loop;

  -- 3) 배치 결과 확정
  update public.ledger_import_batches
     set inserted_count = inserted_count + v_inserted,
         skipped_count  = skipped_count + v_skipped,
         status = 'completed'
   where id = v_batch_id;

  return jsonb_build_object('batch_id', v_batch_id, 'inserted', v_inserted, 'skipped', v_skipped);
end;
$$;

-- 되돌리기: 배치의 거래 삭제. (자동 생성된 분류/자산/카드는 미사용일 때만 삭제 — 2차 옵션)
create or replace function public.ledger_rollback_import(p_batch_id uuid)
returns jsonb
language plpgsql
security invoker
set search_path = public, pg_temp
as $$
declare
  v_deleted int := 0;
begin
  if not public.ledger_is_member() then
    raise exception 'not a ledger member' using errcode = '42501';
  end if;
  delete from public.ledger_transactions where import_batch_id = p_batch_id;
  get diagnostics v_deleted = row_count;
  update public.ledger_import_batches
     set status = 'rolled_back', rolled_back_at = now()
   where id = p_batch_id;
  return jsonb_build_object('batch_id', p_batch_id, 'deleted', v_deleted);
end;
$$;

revoke all on function public.ledger_import_commit(jsonb, jsonb, jsonb) from public, anon;
revoke all on function public.ledger_rollback_import(uuid) from public, anon;
grant execute on function public.ledger_import_commit(jsonb, jsonb, jsonb) to authenticated;
grant execute on function public.ledger_rollback_import(uuid) to authenticated;
```

> ⚠️ 위 SQL 은 트랜잭션 원자성이 필요할 때를 위한 참고 초안이다(현재 앱은 REST 청크 upsert + `import_batch_id` 삭제로 동작). 실제 적용 전 PGlite/로컬에서 RLS·제약(`ledger_transactions_transfer_target_chk` 등)과 함께 실행 검증할 것.
> 특히 `transfer` 행은 `to_asset_id` 가 필요하므로 함쓰 이체 행은 `kind='expense'` 로 임시 매핑하거나 별도 처리 정책을 정한다.

---

## 8. 오류 처리 · 롤백 정리

| 상황 | 처리 | 사용자에게 보이는 것 |
|---|---|---|
| 헤더를 못 찾음 | 매핑 단계로 이동, 사용자가 열 지정 | "헤더를 자동으로 찾지 못했어요. 열을 지정해 주세요" |
| 필수 매핑(날짜/구분/금액) 누락 | 반영 버튼 비활성 | "날짜·구분·금액 열을 지정해야 합니다" |
| 행 날짜 파싱 실패 | 해당 행 `error: invalid_date` | 오류 필터에서 사유 확인, 행 제외 |
| 금액 0/누락 | `error: amount_missing` | 〃 |
| 구분 미인식 | `error: kind_unknown` | 〃 |
| 이체 상대 계좌 없음 | `error: transfer_needs_target` (또는 옵션으로 지출 처리) | 〃 |
| 분류/자산/카드 미등록 + 자동 생성 꺼짐 | `error: unmapped_*` → 매핑 후 재검증 | "미등록 항목을 연결하거나 자동 생성을 켜 주세요" |
| DB 중복(`23505` / on conflict) | 조용히 건너뜀 → `skipped` | "이미 있는 N행은 건너뛰었습니다" |
| RPC 중 예외(네트워크/제약 위반) | 단일 트랜잭션 전체 롤백 | "반영 중 오류로 아무것도 저장되지 않았습니다: <메시지>" |
| 청크 모드 중간 실패 | `ledger_rollback_import(batch_id)` 보상 호출 | "부분 반영분을 되돌렸습니다" |
| 파일이 너무 큼(> 20MB 또는 > 50,000행) | 업로드 전 차단/분할 안내 | "파일을 기간별로 나눠 올려 주세요" |
| 잘못 반영함 | [이 가져오기 되돌리기] | 배치 단위 전체 삭제 |

---

## 9. 성능 · 한도

| 항목 | 수치/전략 |
|---|---|
| 가정 규모 | 27년 × 1,000~1,200행/년 ≈ **3만 행** (최대 5만 행) |
| 파싱 | SheetJS `sheet_to_json({ header: 1, raw: true, blankrows: false })` 후 1,000행 청크로 `setTimeout` 양보 → UI 멈춤 방지 |
| 해시 | 클라이언트 SHA-256(파서와 동일 구현 재사용). 3만 행 ≈ 1~2초 |
| DB 대조 | 500개씩 `in` 조회(60회) 또는 RPC 내 `on conflict` |
| 반영 | 1회 RPC 최대 5,000행(≈ 1~2MB JSON) → 3만 행이면 6회 청크 호출(같은 배치 id) |
| 진행률 | `반영 6,000 / 30,000행` 진행바 + 취소 버튼(다음 청크 전 중단 → 보상 롤백) |
| 메모리 | `sheet_to_json` 전체 배열은 3만 행 × ~15열 ≈ 수십 MB — 브라우저에서 충분 |

---

## 10. 테스트 계획 및 검증 현황

1. **단위 테스트(클라이언트)**
   - 날짜: **`YYYYMMDD` 8자리(20240305)**, Excel 시리얼(45000 등), `2024.03.05`, `2024-3-5 14:32`, `2024년 3월 5일`, 빈 값
   - 금액: `15,000`, `15,000원`, `-15,000`, `(15,000)`, `0`, 공란
   - 구분 동의어, 태그 분리, 분류 경로 분리
   - `ingest_hash` 결정성: 같은 행 재업로드 → 동일 해시, 공백/대소문자 차이 → 동일 해시
2. **fixture 파일**
   - 자체 백업 파일(왕복 export → import 결과 동일)
   - **실제 함쓰가계부 20컬럼 샘플**: `scripts/fixtures/hansseu_sample_20col.xlsx` (생성 `scripts/make_hansseu_fixture.py`) — 지출/카드(즉시결제·할부·USD)/이체/수입, 파일 내 중복 1행, 금액 누락 오류 1행 포함. `verify_ui.py` 로 데모·Supabase mock 양쪽에서 검증 완료.
   - 일반 형식 샘플 3종(대분류/소분류 분리형, 단일 분류형, 날짜+시간 합침형)
   - 오류 행 섞인 파일, 중복 행 포함 파일, 대량(5,000행) 파일
3. **통합 테스트(PGlite)**
   - `ledger_import_commit` 1회 호출 → 행 수/분류 자동 생성/중복 스킵 확인
   - `ledger_rollback_import` → 거래 0건 + 배치 `rolled_back`
   - 비멤버(RLS) 호출 → `42501` 예외
4. **UI 테스트(Playwright 390/1280)** — `verify_ui.py`
   - 업로드 → 미리보기 요약 숫자 → 일괄 반영 → 거래 목록 반영 → 되돌리기 → 원복
   - `함쓰가계부` 20컬럼: 시트·형식 자동 인식, `YYYYMMDD`, 쉼표 전용 태그(`#`·`/` 보존), 출금/입금자산(카드 판별·이체 toAssetId), 할부(불리언 3/6개월), 보조통화(USD), 등록자 확인

---

## 11. 구현 체크리스트 (2026-12-19 2차 적용 완료)

- [x] 실제 함쓰 export 1부 확보 → 헤더 후보 사전(§1-1) 확정 · 20컬럼 자동 매핑·파싱·미리보기 반영
- [x] 로그인 모드에서 `ledger_import_batches` 기록 + `ledger_transactions` 청크 INSERT + `ingest_hash` 중복 검사 + `import_batch_id` 기준 되돌리기 (REST 방식 — 아래 RPC 초안 대신 사용)
- [x] 가져오기 이력 화면(`ledger_import_batches` 목록 + 되돌리기)
- [x] 대용량 청크 반영(150행 단위) — 진행률 표시·중단 취소는 미구현
- [ ] `schema.sql` 에 `ledger_import_commit` / `ledger_rollback_import` RPC 추가 + PGlite 검증 (트랜잭션 원자성이 필요할 때만)
- [ ] 컬럼 매핑 프리셋 저장(localStorage → `ledger_settings` 확장)
- [ ] 미등록 항목 연결 UI(자동 생성/기존 연결/건너뛰기)
