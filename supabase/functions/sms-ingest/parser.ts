// =============================================================================
// 부부 전용 가계부 — 문자(SMS) 파서 코어 (순수 TypeScript, 외부 의존성 0)
// -----------------------------------------------------------------------------
// * Supabase Edge Function(index.ts)과 단위 테스트(parser_test.ts), 그리고
//   브라우저 앱(index.html)의 "문자 인식 테스터"에서 같은 규칙을 쓴다.
// * Deno API / npm / crypto.subtle 을 쓰지 않는다:
//   - SHA-256 은 아래에 순수 JS 로 구현(어디서나 동일 결과).
//   - 날짜/시간은 Asia/Seoul(KST, UTC+9) 고정 오프셋으로 계산한다(한국은 DST 없음).
//
// 파이프라인:
//   원문 정규화 → 제외 규칙 → 원문 치환 규칙 → 카드사/은행 판별 → 금액/일시/가맹점 추출
//   → 카드 매칭(ledger_cards) → ledger_transactions 행 초안 생성
// =============================================================================

export type SmsRuleType = "exclude" | "replace";
export type SmsMatchMode = "contains" | "regex" | "prefix";

export interface SmsRule {
  id?: string | null;
  name?: string | null;
  rule_type: SmsRuleType;
  match_mode: SmsMatchMode;
  pattern: string;
  replacement?: string | null;
  target_field?: "raw" | "merchant" | "memo" | null;
  priority?: number | null;
  is_active?: boolean | null;
}

export interface CardRecord {
  id: string;
  name: string;
  issuer?: string | null;
  last4?: string | null;
  is_instant_settlement?: boolean | null;
  default_book_id?: string | null;
  is_active?: boolean | null;
}

/**
 * 키워드 → 가계부 자동 이동(라우팅) 규칙.
 * ledger_settings.extra.smsRoutes(JSON)에 저장되며 별도 SQL 테이블/컬럼 변경이 필요 없다.
 *   { id, keyword, bookId, priority }  (스네이크 표기 book_id/book_name/active 도 허용)
 */
export interface SmsRouteRule {
  id?: string | null;
  keyword: string;
  bookId?: string | null;
  book_id?: string | null;
  bookName?: string | null;
  book_name?: string | null;
  priority?: number | null;
  is_active?: boolean | null;
  active?: boolean | null;
}

/**
 * 키워드 → 분류(카테고리) 자동 지정 규칙.
 * ledger_settings.extra.smsCategoryRules(JSON)에 저장되며 별도 SQL 테이블/컬럼 변경이 필요 없다.
 *   { id, keyword, categoryId, categoryName?, priority }  (스네이크 표기 category_id/category_name/active 도 허용)
 */
export interface SmsCategoryRule {
  id?: string | null;
  keyword: string;
  categoryId?: string | null;
  category_id?: string | null;
  categoryName?: string | null;
  category_name?: string | null;
  priority?: number | null;
  is_active?: boolean | null;
  active?: boolean | null;
}

export type Channel = "card" | "bank";

export interface ParsedSms {
  channel: Channel;
  issuer: string | null;
  /** 제휴/서브 카드명(정규화: 공백 제거·'페이'/'카드' 접미사 제거). 예: '현대 네이버' → '네이버', '현대 에너지' → '에너지' */
  sub_card: string | null;
  kind: "income" | "expense";
  amount: number;
  date: string;        // YYYY-MM-DD (KST)
  time: string | null; // HH:MM (KST)
  merchant: string | null;
  card_last4: string | null;
  /** 카드 소유자 힌트(정규화: '은호' / '소이'). 요청 본문 owner 최우선, 없으면 문자 원문에서 자동 감지 */
  owner: string | null;
  installment: string | null;
  canceled: boolean;
  raw_text: string;
  transformed_text: string;
  reason: string | null; // 파싱 실패 사유(정상이면 null)
}

export interface ProcessResult {
  status: "ok" | "excluded" | "parse_failed" | "canceled";
  reason?: string;
  matched_rule_id?: string | null;
  matched_rule_name?: string | null;
  parsed?: ParsedSms;
  card?: CardRecord | null;
  card_confidence?: "high" | "medium" | "none";
  /** 자동 이동 규칙 매칭 결과 — book_id 결정에서 요청 book_id·카드 default_book_id 보다 우선한다. */
  route?: SmsRouteRule | null;
  route_book_id?: string | null;
  /** 키워드 → 분류 자동 지정 규칙 매칭 결과 (치환 후 가맹점/제목·치환 원문 기준) */
  category?: SmsCategoryRule | null;
  category_id?: string | null;
  category_name?: string | null;
  warnings: string[];
}

export interface TransactionRowDraft {
  book_id: string | null;
  txn_date: string;
  txn_time: string | null;
  kind: "income" | "expense";
  amount: number;
  category_id: string | null;
  asset_id: null;
  to_asset_id: null;
  card_id: string | null;
  merchant: string | null;
  memo: string | null;
  tags: string[];
  is_instant_settlement: boolean;
  settlement_status: "none" | "unsettled";
  settled_date: null;
  source: "sms";
  ingest_hash: string;
  raw_sms: string;
}

// -----------------------------------------------------------------------------
// 1. 텍스트 정규화 / KST 날짜 유틸
// -----------------------------------------------------------------------------

const KST_OFFSET_MIN = 9 * 60;

export function normalizeText(input: string): string {
  let s = typeof input === "string" ? input : "";
  s = s.replace(/\u00a0/g, " ").replace(/[\u200b\u200c\u200d\ufeff]/g, "");
  // 전각 숫자(０-９) → 반각
  s = s.replace(/[\uff10-\uff19]/g, (ch) => String.fromCharCode(ch.charCodeAt(0) - 0xfee0));
  s = s.replace(/\uff1a/g, ":");
  s = s.replace(/\r\n?/g, "\n");
  return s.trim();
}

function pad2(n: number): string {
  return n < 10 ? "0" + n : String(n);
}

function kstParts(d: Date): { y: number; mo: number; d: number; h: number; mi: number } {
  const t = new Date(d.getTime() + KST_OFFSET_MIN * 60000);
  return {
    y: t.getUTCFullYear(),
    mo: t.getUTCMonth() + 1,
    d: t.getUTCDate(),
    h: t.getUTCHours(),
    mi: t.getUTCMinutes(),
  };
}

function toIsoDate(y: number, mo: number, d: number): string {
  return `${y}-${pad2(mo)}-${pad2(d)}`;
}

// -----------------------------------------------------------------------------
// 2. 카드사 / 은행 판별
// -----------------------------------------------------------------------------

// 제휴/서브 카드명 (예: '현대 네이버', '현대 에너지', '현대 롯데')
// '네이버페이'를 '네이버'보다 먼저 두어 긴 명칭을 우선 캡처한다.
const SUB_CARD_SRC = "네이버\\s*페이|네이버|에너지|롯데";
// 카드 종류(체크/신용/법인) — '현대 체크 승인'처럼 카드사명 뒤에 오는 '카드' 생략형
const CARD_KIND_SRC = "체크카드|체크|신용카드|신용|법인카드|법인";
// 승인 문맥 키워드 — 카드사명 뒤에 오는 '카드' 생략형을 안전하게 판별하는 기준
const APPROVAL_SRC = "승인\\s*취소|승인취소|결제\\s*취소|결제취소|승인|결제|취소";
// 카드번호 마스킹 토큰 (예: '(1234)', '1234*', '[1234]')
const LAST4_TOKEN_SRC = "[\\(\\[\\{]?\\d{4}[\\)\\]\\}]?\\s*\\*?";

/**
 * 카드사명 뒤에 '카드' 없이 승인 문맥이 오는 패턴 (예: '현대 네이버 승인', '현대 체크 승인',
 * '신한(1234)승인', '신한 승인').
 * 오탐 방지: 카드사명 바로 뒤에 허용된 토큰(카드 종류/제휴 카드명/끝4자리)과 승인 키워드만 온다.
 * '현대백화점 승인', '삼성전자 결제', '신한은행 출금', '하나은행 입금' 등은 매칭되지 않는다.
 */
function omittedCardSrc(alias: string): string {
  return `(?:${alias})\\s*(?:(?:${CARD_KIND_SRC})\\s*)?(?:(?:${SUB_CARD_SRC})\\s*)?(?:${LAST4_TOKEN_SRC})?\\s*(?:${APPROVAL_SRC})`;
}

function cardIssuerSrc(alias: string): string {
  return `(?:(?:${alias})\\s*카드|${omittedCardSrc(alias)}|\\[\\s*(?:${alias})\\s*\\])`;
}

export interface CardIssuerRule {
  name: string;
  re: RegExp;
  /** 서브카드명 추출에 쓰는 카드사 별칭 정규식 소스 */
  aliases: string;
}

const KB_ALIAS_SRC = "KB\\s*국민|KB";
const NH_ALIAS_SRC = "NH\\s*농협|농협|NH";

const CARD_ISSUERS: CardIssuerRule[] = [
  { name: "네이버페이", re: /네이버\s*페이|N\s*pay/i, aliases: "네이버\\s*페이|N\\s*pay" },
  { name: "신한", re: new RegExp(cardIssuerSrc("신한"), "i"), aliases: "신한" },
  { name: "삼성", re: new RegExp(cardIssuerSrc("삼성"), "i"), aliases: "삼성" },
  { name: "현대", re: new RegExp(cardIssuerSrc("현대"), "i"), aliases: "현대" },
  {
    name: "KB국민",
    re: new RegExp(
      `(?:KB\\s*국민\\s*카드|국민\\s*카드|KB\\s*카드|${omittedCardSrc(KB_ALIAS_SRC)}|\\[\\s*(?:${KB_ALIAS_SRC})\\s*\\])`,
      "i",
    ),
    aliases: KB_ALIAS_SRC,
  },
  { name: "롯데", re: new RegExp(cardIssuerSrc("롯데"), "i"), aliases: "롯데" },
  { name: "NH농협", re: new RegExp(cardIssuerSrc(NH_ALIAS_SRC), "i"), aliases: NH_ALIAS_SRC },
  { name: "하나", re: new RegExp(cardIssuerSrc("하나"), "i"), aliases: "하나" },
  { name: "우리", re: new RegExp(cardIssuerSrc("우리"), "i"), aliases: "우리" },
];

const BANK_ISSUERS: Array<{ name: string; re: RegExp }> = [
  { name: "신한은행", re: /신한\s*은행/ },
  { name: "국민은행", re: /KB\s*국민\s*은행|국민\s*은행/i },
  { name: "하나은행", re: /하나\s*은행/ },
  { name: "우리은행", re: /우리\s*은행/ },
  { name: "농협은행", re: /NH\s*농협\s*은행|농협\s*은행/i },
  { name: "카카오뱅크", re: /카카오\s*뱅크/ },
  { name: "토스뱅크", re: /토스\s*뱅크/ },
];

function normalizeSubCard(v: string): string {
  return v.replace(/\s+/g, "").replace(/페이$/, "").replace(/카드$/, "").toLowerCase();
}

/**
 * 발급사 주변에서 제휴/서브 카드명을 추출한다.
 *  - '현대 네이버 승인' / '현대카드 네이버 승인' / '현대 네이버페이 승인'
 *  - '네이버 현대카드 승인' (브랜드가 카드사 앞에 오는 표기)
 */
function detectSubCard(text: string, aliases: string): string | null {
  const after = new RegExp(
    `(?:${aliases})\\s*(?:카드)?\\s*(?:(?:${CARD_KIND_SRC})\\s*)?(${SUB_CARD_SRC})\\s*(?:(?:${LAST4_TOKEN_SRC})\\s*)?(?:${APPROVAL_SRC})`,
    "i",
  );
  const m1 = after.exec(text);
  if (m1) return normalizeSubCard(m1[1]);
  const before = new RegExp(`(${SUB_CARD_SRC})\\s*(?:${aliases})\\s*카드`, "i");
  const m2 = before.exec(text);
  if (m2) return normalizeSubCard(m2[1]);
  return null;
}

// '네이버페이'는 카드사명이자 가맹점명(예: '11/26 23:32 네이버페이')으로도 쓰인다.
// 카드 헤더 위치(문장 시작 또는 대괄호 [네이버페이])에 있을 때만 카드사 신호로 강하게 본다.
const NAVER_PAY_HEADER_RE = /(?:^\s*\[?\s*(?:네이버\s*페이|N\s*pay)|\[\s*(?:네이버\s*페이|N\s*pay)\s*\])/i;

function issuerHeaderRe(x: CardIssuerRule): RegExp {
  return x.name === "네이버페이" ? NAVER_PAY_HEADER_RE : x.re;
}

// -----------------------------------------------------------------------------
// 롯데카드 제휴 카드 '엘지헬로비전' — 실제 승인 문자에 '롯데' 표기 없이
//   이*호 엘지헬로비전(7*1*)
// 처럼 제휴 카드명 + 괄호 마스킹 번호만 오는 형식이 있다(이은호 님 2026-12-22 제보).
//  - 한글 '엘지헬로비전'(공백 허용)만 인식한다 — 영문 'LG헬로비전'은 제외(이은호 님 2026-12-22 요청).
//  - 카드 라인(제휴 카드명 + 괄호 마스킹 번호)이 있으면 강한 롯데카드 신호로 본다.
//  - 마스킹 번호가 없어도 승인/결제/취소 문맥이 함께 있으면 약한 롯데카드 신호로 본다.
//    (다른 카드사·은행 신호가 있으면 그쪽을 우선하므로, 가맹점이 'LG헬로비전'인 일반 결제와 구분된다.)
// -----------------------------------------------------------------------------
const HELLO_VISION_TOKEN_RE = /엘지\s*헬로\s*비전/;
const HELLO_VISION_CARD_LINE_RE = /엘지\s*헬로\s*비전\s*(?:카드)?\s*\(\s*(?=[\d*]*\d)[\d*]{3,}\s*\)/;
const HELLO_VISION_APPROVAL_RE = /승인\s*취소|승인취소|결제\s*취소|결제취소|승인|결제|취소/;
const HELLO_VISION_SUB_CARD = "엘지헬로비전";

function detectHelloVisionBrand(text: string): { subCard: string; strong: boolean; index: number } | null {
  const line = HELLO_VISION_CARD_LINE_RE.exec(text);
  if (line) return { subCard: HELLO_VISION_SUB_CARD, strong: true, index: line.index };
  const token = HELLO_VISION_TOKEN_RE.exec(text);
  if (token && HELLO_VISION_APPROVAL_RE.test(text)) {
    return { subCard: HELLO_VISION_SUB_CARD, strong: false, index: token.index };
  }
  return null;
}

/**
 * 카드사 감지 — 카드 헤더/승인 문맥(강한 신호)을 가맹점 본문의 단순 브랜드 언급보다 우선한다.
 * 예: '삼성4050승인 이*호 ... 11/26 23:32 네이버페이' → 가맹점 '네이버페이'가 아니라 카드사 '삼성'.
 * 같은 강도면 문자에서 더 앞에 나온 카드사를 우선한다.
 */
function detectCardBrand(text: string): { issuer: string | null; subCard: string | null } {
  let best: { rule: CardIssuerRule; index: number; strong: boolean } | null = null;
  for (const x of CARD_ISSUERS) {
    const wide = x.re.exec(text);
    if (!wide) continue;
    const header = issuerHeaderRe(x).exec(text);
    const strong = !!header;
    const index = header ? header.index : wide.index;
    const better = !best || (strong && !best.strong) || (strong === best.strong && index < best.index);
    if (better) best = { rule: x, index, strong };
  }
  const hello = detectHelloVisionBrand(text);
  if (hello) {
    if (best && best.rule.name === "롯데") {
      return { issuer: "롯데", subCard: detectSubCard(text, best.rule.aliases) ?? hello.subCard };
    }
    const better = !best || (hello.strong && !best.strong) || (hello.strong === best.strong && hello.index < best.index);
    if (better) return { issuer: "롯데", subCard: hello.subCard };
  }
  if (!best) return { issuer: null, subCard: null };
  return { issuer: best.rule.name, subCard: detectSubCard(text, best.rule.aliases) };
}

function detectCardIssuer(text: string): string | null {
  return detectCardBrand(text).issuer;
}

function detectBank(text: string): string | null {
  for (const x of BANK_ISSUERS) {
    if (x.re.test(text)) return x.name;
  }
  return null;
}

// -----------------------------------------------------------------------------
// 3. 금액 / 일시 / 카드번호 끝 4자리 / 할부 구분
// -----------------------------------------------------------------------------

/**
 * 금액 추출. "잔액/누적/한도/가용/잔여/포인트/캐시백/할인/적립" 뒤에 붙은 금액은 제외한다.
 * 예: "[신한카드] 승인 홍길동 12/19 14:32 15,000원 일시불 스타벅스 잔액 1,250,000원" → 15000
 */
export function extractAmount(text: string): number | null {
  const masked: Array<[number, number]> = [];
  const maskRe = /(?:잔액|누적|한도|가용|잔여|포인트|캐시백|할인|적립)[^\d]{0,8}(\d{1,3}(?:,\d{3})+|\d+)\s*원/g;
  let mm: RegExpExecArray | null;
  while ((mm = maskRe.exec(text)) !== null) {
    masked.push([mm.index, mm.index + mm[0].length]);
  }
  const amtRe = /(\d{1,3}(?:,\d{3})+|\d+)\s*원/g;
  let m: RegExpExecArray | null;
  while ((m = amtRe.exec(text)) !== null) {
    const start = m.index;
    if (masked.some(([s, e]) => start >= s && start < e)) continue;
    const value = Number(m[1].replace(/,/g, ""));
    if (Number.isFinite(value) && value > 0 && value < 1_000_000_000) return value;
  }
  return null;
}

/**
 * 날짜/시간 추출 (KST). 문자에 연도가 없으면 수신일 기준 연도로 보정한다.
 * - "12/19 14:32", "12.19 14:32", "12월 19일 14:32", "2026-12-19 14:32"
 * - 시간이 없으면 time = null, 날짜가 없으면 수신일(KST) 사용.
 */
export function extractDateTime(text: string, receivedAt: Date = new Date()): { date: string; time: string | null } {
  const kst = kstParts(receivedAt);
  let year: number | null = null;
  let month: number | null = null;
  let day: number | null = null;

  let m = text.match(/(\d{4})\s*[.\/-]\s*(\d{1,2})\s*[.\/-]\s*(\d{1,2})/);
  if (m) {
    year = Number(m[1]);
    month = Number(m[2]);
    day = Number(m[3]);
  }
  if (month === null) {
    m = text.match(/(\d{1,2})\s*월\s*(\d{1,2})\s*일/);
    if (m) {
      month = Number(m[1]);
      day = Number(m[2]);
    }
  }
  if (month === null) {
    m = text.match(/(?:^|[^\d])(\d{1,2})\s*[\/.]\s*(\d{1,2})(?=\s|$|\()/);
    if (m) {
      month = Number(m[1]);
      day = Number(m[2]);
    }
  }

  let time: string | null = null;
  const tm = text.match(/(?:^|[^\d])(\d{1,2}):(\d{2})(?:[^\d]|$)/);
  if (tm) {
    const h = Number(tm[1]);
    const mi = Number(tm[2]);
    if (h >= 0 && h <= 23 && mi >= 0 && mi <= 59) time = `${pad2(h)}:${pad2(mi)}`;
  }

  const validDate = month !== null && day !== null && month >= 1 && month <= 12 && day >= 1 && day <= 31;
  if (!validDate) {
    return { date: toIsoDate(kst.y, kst.mo, kst.d), time };
  }
  if (year === null) {
    year = kst.y;
    // 문자에 적힌 날짜가 수신일보다 2일 이상 "미래"면 작년 날짜로 본다(12/31 → 1/1 수신 등).
    const cand = Date.UTC(year, (month as number) - 1, day as number);
    const recv = Date.UTC(kst.y, kst.mo - 1, kst.d);
    if (cand - recv > 2 * 86400000) year -= 1;
  }
  return { date: toIsoDate(year, month as number, day as number), time };
}

export function extractLast4(text: string): string | null {
  let m = text.match(/\((\d{4})[)\-*]/); // 신한카드(1234)승인
  if (m) return m[1];
  m = text.match(/(?:^|[^\d])(\d{4})\s*\*/); // 1234*
  if (m) return m[1];
  m = text.match(/\*\s*(\d{4})(?!\d)/); // ****1234
  if (m) return m[1];
  m = text.match(/(?:^|[^\d])(\d{4})-\*{2,4}/); // 1234-****
  if (m) return m[1];
  m = text.match(/(?:^|[^\d])(\d{4})\s*(?:승인|결제|취소)/); // 삼성4050승인 / 삼성 4050 승인
  if (m) return m[1];
  return null;
}

export function extractInstallment(text: string): string | null {
  if (/일시불/.test(text)) return "일시불";
  let m = text.match(/할부\s*(\d{1,2})\s*개월/);
  if (m) return `할부 ${Number(m[1])}개월`;
  m = text.match(/부분\s*무이자\s*(\d{1,2})\s*개월/);
  if (m) return `부분무이자 ${Number(m[1])}개월`;
  if (/무이자\s*할부/.test(text)) return "무이자할부";
  return null;
}

// -----------------------------------------------------------------------------
// 4. 가맹점(merchant) 추출
// -----------------------------------------------------------------------------

const CARD_ISSUER_WORDS = /(?:신한카드|삼성카드|현대카드|KB\s*국민카드|국민카드|KB카드|롯데카드|NH\s*농협카드|농협카드|NH카드|하나카드|우리카드|네이버\s*페이|N\s*pay)/gi;
const BANK_WORDS = /(?:신한은행|KB\s*국민은행|국민은행|하나은행|우리은행|NH\s*농협은행|농협은행|카카오뱅크|토스뱅크)/gi;
const KEYWORD_WORDS = /(?:승인\s*취소|승인취소|결제\s*취소|결제취소|승인|결제|취소|일시불|할부\s*\d{1,2}\s*개월|부분\s*무이자\s*\d{0,2}\s*개월?|무이자\s*할부|체크|신용|포인트|적립|사용|완료|안내|감사합니다|고객센터|문의|Web\s*발신|Web\s*발송|자동\s*이체|이체|잔액|누적|한도|가용|잔여)/gi;

/**
 * 가맹점/제목 안의 마스킹 토큰(예: '12월-**98-0491', '010-****-1234')을 임시 보관한다.
 * 카드번호 마스킹('1234*')·이름 마스킹('홍*동')은 기존 제거 규칙에 맡기고,
 * 별표 2개 이상 또는 별표+하이픈+숫자가 함께 있는 토큰만 보존한다.
 */
function protectMaskedTokens(s: string): { text: string; saved: string[] } {
  const saved: string[] = [];
  const out = s.replace(/[^\s()[\]]*\*[^\s()[\]]*/g, (tok) => {
    // '(7*1*)'·'7**1*' 같은 마스킹 카드번호(숫자·*만)는 보관하지 않고 아래 제거 규칙에 맡긴다.
    if (/^[\d*]+$/.test(tok)) return tok;
    if (!(tok.includes("**") || (tok.includes("-") && /\d/.test(tok)))) return tok;
    saved.push(tok);
    return `\u0000${saved.length - 1}\u0000`;
  });
  return { text: out, saved };
}

function restoreMaskedTokens(s: string, saved: string[]): string {
  if (!saved.length) return s;
  return s.replace(/\u0000(\d+)\u0000/g, (_m, i) => saved[Number(i)] ?? "");
}

function cleanMerchantText(raw: string): string {
  let s = " " + raw + " ";
  s = s.replace(/\r?\n/g, " ");
  // 마스킹된 제목/전화번호 꼬리(예: '12월-**98-0491')를 먼저 보관해 숫자·기호 제거 규칙에서 살려 둔다.
  const masked = protectMaskedTokens(s);
  s = masked.text;
  // "승인 홍길동 1234* ..." 처럼 승인/결제 뒤 카드 소유자 이름이 오고 그 뒤에 카드번호/금액이 이어지면 이름 제거
  // (가맹점 뒤에 날짜/시간이 오는 형식에서 가맹점을 이름으로 오인하지 않도록 마스킹 카드번호·금액만 본다)
  s = s.replace(
    /(승인|결제)\s+([가-힣]{2,4})\s*님?(?=\s+(?:\d{2,4}\s*\*|\*+\d{1,4}|[\d,]+\s*원))/g,
    "$1 ",
  );
  s = s.replace(/\[[^\]]*\]/g, " "); // [Web발신], [삼성카드]
  s = s.replace(/\(주\)|\(유\)|㈜/g, " ");
  s = s.replace(/\(\s*승인\s*\)|\(\s*취소\s*\)/g, " ");
  s = s.replace(/\(\s*\d+\s*건\s*\)/g, " "); // '46,510원(1건) 승인' 건수 표기
  s = s.replace(/엘지\s*헬로\s*비전\s*(?:카드)?\s*\(\s*(?=[\d*]*\d)[\d*]{3,}\s*\)/g, " "); // 롯데 제휴 카드 라인 '엘지헬로비전(7*1*)' — 한글 표기만 인식(영문 'LG헬로비전' 제외)
  s = s.replace(/\(\s*(?=[\d*]*\d)[\d*]{3,}\s*\)/g, " "); // '(7*1*)' '(1234)' 괄호 마스킹 카드번호
  s = s.replace(/(?:^|\s)\d{2,4}\s*\*+\s*\d{0,4}(?=\s|$)/g, " ");
  s = s.replace(/\*+\s*\d{2,4}(?=\s|$)/g, " ");
  s = s.replace(/[가-힣]{1,3}\*[가-힣]{0,2}님?/g, " "); // 홍*동 마스킹 이름
  s = s.replace(CARD_ISSUER_WORDS, " ");
  s = s.replace(BANK_WORDS, " ");
  s = s.replace(KEYWORD_WORDS, " ");
  s = s.replace(/\d{4}\s*[.\/-]\s*\d{1,2}\s*[.\/-]\s*\d{1,2}/g, " ");
  s = s.replace(/\d{1,2}\s*월\s*\d{1,2}\s*일/g, " ");
  s = s.replace(/\d{1,2}\s*[\/.]\s*\d{1,2}/g, " ");
  s = s.replace(/\d{1,2}:\d{2}/g, " ");
  s = s.replace(/총\s*[\d,]+\s*원/g, " "); // '총3,490,125원' 하나카드 누적 사용액 표기
  s = s.replace(/[\d,]+\s*원/g, " ");
  s = s.replace(/\b\d{4,}\b/g, " ");
  s = s.replace(/(?:^|\s)님(?=\s|$)/g, " ");
  s = s.replace(/[\s:,.·\-_/\\|]+/g, " ").trim();
  s = restoreMaskedTokens(s, masked.saved).trim();
  if (s.replace(/[^가-힣a-zA-Z0-9]/g, "").length < 2) return "";
  return s.slice(0, 80);
}

const STRUCTURAL_RE = /(?:일시불|할부\s*\d{1,2}\s*개월|부분\s*무이자\s*\d{1,2}\s*개월|(?:\d{1,3}(?:,\d{3})+|\d+)\s*원|\d{1,2}\s*[\/.]\s*\d{1,2}\s+\d{1,2}:\d{2}|\d{1,2}:\d{2})/g;

/**
 * 꼬리에 붙은 잔액·누적·총액 같은 요약 금액 문구를 가맹점 추출 전에 잘라낸다.
 * 하나카드 '… 비움주식회사 총3,490,125원 잔여9,875원'처럼 요약 표기가 여러 개 이어질 수 있어
 * 문장 맨 앞(금액이 먼저 오는 형식)은 자르지 않고, 뒤쪽 요약 문구부터 반복해서 떼어 낸다.
 */
function stripSummaryTail(text: string): string {
  let s = text.trim();
  const re = /\s*(?:총|잔액|누적|한도|가용|잔여|캐시백|적립)\s*[:：]?\s*[\d,]+\s*원.*$/;
  for (let i = 0; i < 4; i++) {
    const m = re.exec(s);
    if (!m || m.index === 0) break;
    s = s.slice(0, m.index).trim();
  }
  return s;
}

/**
 * 가맹점 추출 전략:
 *  1) 금액/일시불/날짜시간 같은 "구조 토큰" 중 가장 뒤에 있는 것 이후의 꼬리를 가맹점으로 본다.
 *     (한국 카드사 문자 대부분이 "... 15,000원 일시불 12/19 14:32 (주)스타벅스" 또는
 *      "... 12/19 14:32 15,000원 일시불 승인 홍길동 1234* 스타벅스" 형태)
 *  2) 꼬리가 비면(가맹점이 앞/중간에 있는 형식) 전체에서 구조 토큰·키워드를 지우고 남은 글자를 쓴다.
 */
export function extractMerchant(text: string): string | null {
  // "잔액 1,250,000원", "누적 2,000,000원", "총3,490,125원 잔여9,875원" 같은 꼬리 문구는 가맹점 추출 전에 잘라낸다.
  const source = stripSummaryTail(text);
  let lastEnd = 0;
  let m: RegExpExecArray | null;
  STRUCTURAL_RE.lastIndex = 0;
  while ((m = STRUCTURAL_RE.exec(source)) !== null) {
    const end = m.index + m[0].length;
    if (end > lastEnd) lastEnd = end;
  }
  if (lastEnd > 0) {
    const rawTail = source.slice(lastEnd);
    const tail = cleanMerchantText(rawTail);
    if (tail) return tail;
    // '11/26 23:32 네이버페이'처럼 구조 토큰 뒤 꼬리가 결제 브랜드명(가맹점)뿐이면
    // 카드사 단어 제거 규칙에 지워지지 않도록 가맹점으로 살린다.
    if (/(?:^|[^가-힣a-zA-Z0-9])(?:네이버\s*페이|N\s*pay)(?=\s|$)/i.test(rawTail)) return "네이버페이";
  }
  const whole = cleanMerchantText(source);
  return whole || null;
}

// -----------------------------------------------------------------------------
// 5. 규칙 적용 (제외 / 치환)
// -----------------------------------------------------------------------------

function escapeRegExp(s: string): string {
  return String(s).replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

/**
 * 일반 문자열(contains) 매칭용 정규식.
 *  - 특수문자(*, -, ., +, ? 등)는 정규식 기호가 아니라 리터럴로 매칭한다.
 *  - 대소문자 무시(i) · 공백 무시(문자 사이 \s*) 로 비교한다.
 *  - 예: "12월-**98-0491" → /1\s*2\s*월\s*\-\s*\*\s*\*\s*9\s*8\s*\-\s*0\s*4\s*9\s*1/gi
 */
export function containsPatternRegex(pattern: string): RegExp | null {
  const chars = Array.from(String(pattern == null ? "" : pattern).replace(/\s+/g, ""));
  if (chars.length === 0) return null;
  try {
    return new RegExp(chars.map(escapeRegExp).join("\\s*"), "gi");
  } catch (_e) {
    return null;
  }
}

export function ruleMatches(text: string, rule: SmsRule): boolean {
  const mode = rule.match_mode || "contains";
  try {
    if (mode === "contains") {
      const re = containsPatternRegex(rule.pattern);
      return !!re && re.test(text);
    }
    if (mode === "prefix") return text.toLowerCase().startsWith(String(rule.pattern).toLowerCase());
    return new RegExp(rule.pattern).test(text);
  } catch (_e) {
    return false;
  }
}

function applyReplace(text: string, rule: SmsRule): { text: string; warning?: string } {
  const replacement = rule.replacement ?? "";
  const mode = rule.match_mode || "contains";
  try {
    if (mode === "contains") {
      const re = containsPatternRegex(rule.pattern);
      if (!re) return { text };
      // 치환 값은 리터럴로 넣는다($1 같은 정규식 확장은 regex 모드에서만)
      return { text: text.replace(re, () => replacement) };
    }
    if (mode === "prefix") {
      return { text: text.toLowerCase().startsWith(String(rule.pattern).toLowerCase()) ? replacement + text.slice(rule.pattern.length) : text };
    }
    return { text: text.replace(new RegExp(rule.pattern, "g"), replacement) };
  } catch (err) {
    return { text, warning: `잘못된 정규식 규칙(${rule.name || rule.pattern}): ${String(err)}` };
  }
}

// -----------------------------------------------------------------------------
// 5-B. 키워드 → 가계부 자동 이동(라우팅) 규칙
// -----------------------------------------------------------------------------

function routeRulePriority(rule: SmsRouteRule): number {
  const n = rule.priority == null ? NaN : Number(rule.priority);
  return Number.isFinite(n) ? n : 100;
}

function routeRuleActive(rule: SmsRouteRule): boolean {
  return rule.is_active !== false && rule.active !== false;
}

/** 규칙에 저장된 이동 대상 가계부 id (앱 camelCase bookId · DB snake_case book_id 모두 허용) */
export function routeRuleBookId(rule: SmsRouteRule): string | null {
  const v = rule.bookId ?? rule.book_id ?? null;
  return typeof v === "string" && v.trim() ? v.trim() : null;
}

/** 규칙에 저장된 이동 대상 가계부 이름 (bookId 가 없을 때 이름으로 찾기 위한 보조값) */
export function routeRuleBookName(rule: SmsRouteRule): string | null {
  const v = rule.bookName ?? rule.book_name ?? null;
  return typeof v === "string" && v.trim() ? v.trim() : null;
}

/** 키워드 비교용 정규화: 소문자 + 공백 제거 */
function keywordNeedle(keyword: string): string {
  return String(keyword ?? "").trim().toLowerCase().replace(/\s+/g, "");
}

/** 대소문자·공백을 무시하고 키워드 포함 여부를 확인한다. */
function keywordMatches(parts: Array<string | null | undefined>, keyword: string): boolean {
  const needle = keywordNeedle(keyword);
  if (!needle) return false;
  for (const p of parts) {
    const hay = String(p ?? "").toLowerCase().replace(/\s+/g, "");
    if (hay.includes(needle)) return true;
  }
  return false;
}

/**
 * 라우팅 규칙 매칭 — 제외/치환 규칙 적용 뒤의 가맹점(merchant, 가맹점 치환 반영)과
 * 치환 후 원문(transformed_text)에서 키워드를 찾는다(대소문자·공백 무시, 포함).
 * 우선순위(priority) 낮은 순으로 보며, 동률이면 입력 배열 순서를 따른다.
 */
export function matchSmsRoute(
  parsed: Pick<ParsedSms, "merchant" | "transformed_text">,
  routes: SmsRouteRule[] | null | undefined,
): { rule: SmsRouteRule; book_id: string | null; book_name: string | null } | null {
  const list = (routes ?? [])
    .map((r, i) => ({ r, i }))
    .filter(({ r }) => !!r && routeRuleActive(r) && typeof r.keyword === "string" && r.keyword.trim().length > 0)
    .sort((a, b) => (routeRulePriority(a.r) - routeRulePriority(b.r)) || (a.i - b.i));
  for (const { r } of list) {
    if (keywordMatches([parsed.merchant, parsed.transformed_text], r.keyword)) {
      return { rule: r, book_id: routeRuleBookId(r), book_name: routeRuleBookName(r) };
    }
  }
  return null;
}

// -----------------------------------------------------------------------------
// 5-C. 키워드 → 분류(카테고리) 자동 지정 규칙
// -----------------------------------------------------------------------------

function categoryRulePriority(rule: SmsCategoryRule): number {
  const n = rule.priority == null ? NaN : Number(rule.priority);
  return Number.isFinite(n) ? n : 100;
}

function categoryRuleActive(rule: SmsCategoryRule): boolean {
  return rule.is_active !== false && rule.active !== false;
}

/** 규칙에 저장된 분류 id (앱 camelCase categoryId · DB snake_case category_id 모두 허용) */
export function categoryRuleCategoryId(rule: SmsCategoryRule): string | null {
  const v = rule.categoryId ?? rule.category_id ?? null;
  return typeof v === "string" && v.trim() ? v.trim() : null;
}

/** 규칙에 저장된 분류 표시 이름 (categoryId 가 없을 때 보조) */
export function categoryRuleCategoryName(rule: SmsCategoryRule): string | null {
  const v = rule.categoryName ?? rule.category_name ?? null;
  return typeof v === "string" && v.trim() ? v.trim() : null;
}

/**
 * 분류 자동 지정 규칙 매칭 — 제외/치환 규칙 적용 뒤의 가맹점/제목(merchant)과
 * 치환된 원문(transformed_text)에서 키워드를 찾는다(대소문자·공백 무시, 포함).
 * 우선순위(priority) 낮은 순으로 보며, 동률이면 입력 배열 순서를 따른다.
 */
export function matchSmsCategory(
  parsed: Pick<ParsedSms, "merchant" | "transformed_text">,
  rules: SmsCategoryRule[] | null | undefined,
): { rule: SmsCategoryRule; category_id: string | null; category_name: string | null } | null {
  const list = (rules ?? [])
    .map((r, i) => ({ r, i }))
    .filter(({ r }) => !!r && categoryRuleActive(r) && typeof r.keyword === "string" && r.keyword.trim().length > 0)
    .sort((a, b) => (categoryRulePriority(a.r) - categoryRulePriority(b.r)) || (a.i - b.i));
  for (const { r } of list) {
    if (keywordMatches([parsed.merchant, parsed.transformed_text], r.keyword)) {
      return { rule: r, category_id: categoryRuleCategoryId(r), category_name: categoryRuleCategoryName(r) };
    }
  }
  return null;
}

// -----------------------------------------------------------------------------
// 6. 카드 소유자(owner) 힌트 & 카드 매칭
// -----------------------------------------------------------------------------

function normalizeIssuerKey(v: string): string {
  return v.replace(/\s+/g, "").replace(/카드$/, "").replace(/은행$/, "").toLowerCase();
}

/**
 * 소유자 힌트 정규화: 공백 제거·소문자화 후 '이은호'→'은호', '이소이'→'소이'로 축약한다.
 * '은호님'처럼 존칭이 붙은 값도 처리하며, 빈 값이면 null.
 */
export function normalizeOwnerHint(input: unknown): string | null {
  if (typeof input !== "string") return null;
  let s = normalizeText(input).replace(/\s+/g, "").toLowerCase();
  s = s.replace(/님$/, "");
  if (!s) return null;
  if (s === "이은호") return "은호";
  if (s === "이소이") return "소이";
  return s;
}

/** 소유자 이름 목록 — 마스킹된 이름(이*호 / 이○호 / 이O호 등) 판별에 사용 */
const OWNER_IDENTITIES: Array<{ key: string; names: string[] }> = [
  { key: "은호", names: ["이은호", "은호"] },
  { key: "소이", names: ["이소이", "소이"] },
];
const OWNER_MASK_CHARS = "*○Ooㅇ●";
const OWNER_MASK_RE = new RegExp(`[${OWNER_MASK_CHARS.replace(/[\]\\]/g, "\\$&")}]`);

/**
 * 마스킹된 이름 토큰이 소유자 한 명에게만 유일하게 매칭되면 그 소유자 키를 반환한다.
 * 예: '이*호' → '은호', '이*이' → '소이', '이○호' → '은호'.
 * 글자 수가 같은 이름(풀네임/약칭)과 마스킹 자리를 제외한 글자가 모두 일치하고 1글자 이상 일치해야 하며,
 * 두 명 이상에게 매칭되면(예: '이**') 판별을 보류(null)한다.
 */
function maskedOwnerFromToken(token: string): string | null {
  if (!OWNER_MASK_RE.test(token)) return null;
  let matchedKey: string | null = null;
  for (const owner of OWNER_IDENTITIES) {
    let hit = false;
    for (const name of owner.names) {
      if (name.length !== token.length) continue;
      let ok = true;
      let realMatches = 0;
      for (let i = 0; i < name.length; i++) {
        const tc = token[i];
        if (OWNER_MASK_CHARS.includes(tc)) continue;
        if (tc !== name[i]) { ok = false; break; }
        realMatches += 1;
      }
      if (ok && realMatches >= 1) { hit = true; break; }
    }
    if (hit) {
      if (matchedKey && matchedKey !== owner.key) return null;
      matchedKey = owner.key;
    }
  }
  return matchedKey;
}

/**
 * 문자 원문에서 소유자 이름 자동 감지: '이은호'/'은호' → '은호', '이소이'/'소이' → '소이'.
 * 마스킹된 이름('이*호' → '은호', '이*이' → '소이', '이○호'/'이O호' → '은호')도 인식한다.
 * 한글 단어 내부(예: '소이마트', '은호네이버')는 경계 규칙(앞: 시작 또는 한글 이외,
 * 뒤: 끝·한글 이외·'님')으로 제외해 가맹점명 오탐을 막는다.
 */
export function detectOwnerFromText(text: string): string | null {
  const src = typeof text === "string" ? text : "";
  let plain: { key: string; index: number } | null = null;
  const re = /(?:^|[^가-힣])(이은호|은호|이소이|소이)(?=\s*님|[^가-힣]|$)/g;
  let m: RegExpExecArray | null;
  while ((m = re.exec(src)) !== null) {
    const token = m[1];
    plain = { key: token === "이은호" || token === "은호" ? "은호" : "소이", index: m.index };
    break;
  }
  let masked: { key: string; index: number } | null = null;
  const maskRe = /(?:^|[^가-힣])([가-힣][가-힣*○Ooㅇ●]{1,3})(?=\s*님|[^가-힣]|$)/g;
  while ((m = maskRe.exec(src)) !== null) {
    let token = m[1];
    if (token.length > 2 && token.slice(-1) === "님") token = token.slice(0, -1);
    const key = maskedOwnerFromToken(token);
    if (key) { masked = { key, index: m.index }; break; }
  }
  if (plain && masked) return masked.index < plain.index ? masked.key : plain.key;
  if (plain) return plain.key;
  return masked ? masked.key : null;
}

/** 소유자 힌트 결정: 요청 본문 owner(최우선) → 없으면 문자 원문 자동 감지. */
export function resolveOwnerHint(text: string, explicit?: unknown): string | null {
  const fromRequest = normalizeOwnerHint(explicit);
  if (fromRequest) return fromRequest;
  return detectOwnerFromText(text);
}

function cardMatchesOwner(card: CardRecord, ownerKey: string): boolean {
  if (!ownerKey) return false;
  const nm = (card.name ?? "").replace(/\s+/g, "").toLowerCase();
  return nm.includes(ownerKey);
}

export function matchCard(
  parsed: Pick<ParsedSms, "channel" | "issuer" | "card_last4"> & {
    sub_card?: string | null;
    owner?: string | null;
  },
  cards: CardRecord[],
): { card: CardRecord | null; confidence: "high" | "medium" | "none" } {
  if (parsed.channel !== "card" || !parsed.issuer) return { card: null, confidence: "none" };
  const active = cards.filter((c) => c && c.is_active !== false);
  const pi = normalizeIssuerKey(parsed.issuer);
  const pCore = parsed.issuer.replace(/\s+/g, "").replace(/페이$/, "").replace(/카드$/, "").toLowerCase();
  const sub = parsed.sub_card ? normalizeSubCard(parsed.sub_card) : "";

  const issuerMatches = (c: CardRecord): boolean => {
    const raw = (c.issuer ?? "").trim();
    if (raw) {
      const ci = normalizeIssuerKey(raw);
      if (ci && pi && (ci === pi || pi.includes(ci) || ci.includes(pi))) return true;
    }
    // 카드 발급사가 비어 있거나 이름이 다른 경우: "은호네이버"(이름) ↔ "네이버페이"(발급사)처럼
    // 요청 발급사의 핵심어가 카드 이름에 들어 있으면 매칭
    const nm = (c.name ?? "").replace(/\s+/g, "").toLowerCase();
    return pCore.length >= 2 && nm.includes(pCore);
  };

  const subMatches = (c: CardRecord): boolean => {
    if (sub.length < 2) return false;
    const nm = (c.name ?? "").replace(/\s+/g, "").toLowerCase();
    const is = (c.issuer ?? "").replace(/\s+/g, "").toLowerCase();
    return nm.includes(sub) || is.includes(sub) || normalizeSubCard(is) === sub;
  };

  // 제휴/서브 카드명이 먼저 잡히면(예: '현대 네이버' → '네이버') 발급사보다 서브 카드명을 우선한다.
  // '은호현대'(발급사 현대)와 '은호네이버'(발급사 네이버페이)가 함께 있어도 '현대 네이버'는 '은호네이버'로 매칭.
  let pool: CardRecord[] = [];
  if (sub.length >= 2) {
    const bySub = active.filter(subMatches);
    if (bySub.length > 0) {
      // 같은 서브카드명 후보가 여러 장이면 발급사까지 일치하는 카드를 우선한다.
      const refined = bySub.filter((c) => {
        const raw = (c.issuer ?? "").trim();
        if (!raw) return false;
        const ci = normalizeIssuerKey(raw);
        return !!ci && !!pi && (ci === pi || pi.includes(ci) || ci.includes(pi));
      });
      pool = refined.length > 0 ? refined : bySub;
    }
  }
  if (pool.length === 0) pool = active.filter(issuerMatches);
  if (pool.length === 0) return { card: null, confidence: "none" };
  const ownerKeyForLast4 = normalizeOwnerHint(parsed.owner);
  if (parsed.card_last4) {
    const hits = pool.filter((c) => (c.last4 ?? "") === parsed.card_last4);
    if (hits.length === 1) return { card: hits[0], confidence: "high" };
    if (hits.length > 1) {
      // 끝4자리가 같은 카드가 여러 장이면 소유자까지 일치하는 카드를 우선한다.
      if (ownerKeyForLast4) {
        const ownHits = hits.filter((c) => cardMatchesOwner(c, ownerKeyForLast4));
        if (ownHits.length === 1) return { card: ownHits[0], confidence: "high" };
        if (ownHits.length > 1) {
          const ownSorted = ownHits.slice().sort((a, b) => (a.name || "").localeCompare(b.name || ""));
          return { card: ownSorted[0], confidence: "high" };
        }
      }
      return { card: hits[0], confidence: "high" };
    }
  }
  if (pool.length === 1) return { card: pool[0], confidence: "medium" };
  // 소유자 힌트(요청 owner 또는 문자 원문 자동 감지)가 있으면 localeCompare 정렬 전에
  // 카드 이름에 소유자 이름이 포함된 카드('은호네이버' / '소이네이버' 등)를 우선한다.
  if (pool.length > 1) {
    const ownerKey = normalizeOwnerHint(parsed.owner);
    if (ownerKey) {
      const byOwner = pool.filter((c) => cardMatchesOwner(c, ownerKey));
      if (byOwner.length === 1) return { card: byOwner[0], confidence: "high" };
      if (byOwner.length > 1) pool = byOwner;
    }
  }
  const sorted = pool.slice().sort((a, b) => (a.name || "").localeCompare(b.name || ""));
  return { card: sorted[0], confidence: "medium" };
}

// -----------------------------------------------------------------------------
// 7. 단일 문자 파싱
// -----------------------------------------------------------------------------

export function parseSms(
  text: string,
  receivedAt: Date = new Date(),
  rawText?: string,
  ownerHint?: unknown,
): ParsedSms {
  const normalized = normalizeText(text);
  const brand = detectCardBrand(normalized);
  const cardIssuer = brand.issuer;
  const bank = cardIssuer ? null : detectBank(normalized);
  const channel: Channel = cardIssuer ? "card" : bank ? "bank" : "card";
  const issuer = cardIssuer ?? bank ?? null;
  const subCard = cardIssuer ? brand.subCard : null;

  const canceled = /취소|환불/.test(normalized);
  const dt = extractDateTime(normalized, receivedAt);
  const amount = extractAmount(normalized);
  const merchant = extractMerchant(normalized);
  const last4 = channel === "card" ? extractLast4(normalized) : null;
  const owner = resolveOwnerHint(normalized, ownerHint);
  const installment = channel === "card" ? extractInstallment(normalized) : null;

  let kind: "income" | "expense" = "expense";
  if (channel === "bank" && /입금|입금완료|이체\s*입금/.test(normalized)) kind = "income";

  let reason: string | null = null;
  if (!issuer) reason = "unknown_issuer";
  else if (amount === null || amount <= 0) reason = "amount_not_found";
  else if (/충전/.test(normalized) && !/결제|승인/.test(normalized)) reason = "unsupported_charge";

  return {
    channel,
    issuer,
    sub_card: subCard,
    kind,
    amount: amount ?? 0,
    date: dt.date,
    time: dt.time,
    merchant,
    card_last4: last4,
    owner,
    installment,
    canceled,
    raw_text: rawText ?? text,
    transformed_text: normalized,
    reason,
  };
}

// -----------------------------------------------------------------------------
// 8. 파이프라인: processSms
// -----------------------------------------------------------------------------

export function processSms(
  input: {
    text: string;
    sender?: string | null;
    receivedAt?: Date | string | null;
    /** 카드 소유자 힌트(선택): '은호' / '소이' (요청 본문 owner·user·holder 별칭 모두 허용) */
    owner?: string | null;
    user?: string | null;
    holder?: string | null;
  },
  ctx: {
    rules?: SmsRule[] | null;
    cards?: CardRecord[] | null;
    routes?: SmsRouteRule[] | null;
    categoryRules?: SmsCategoryRule[] | null;
  } = {},
): ProcessResult {
  const warnings: string[] = [];
  const rawText = typeof input.text === "string" ? input.text : "";
  const normalizedRaw = normalizeText(rawText);
  const receivedAt = input.receivedAt ? new Date(input.receivedAt) : new Date();
  const safeDate = isNaN(receivedAt.getTime()) ? new Date() : receivedAt;

  const rules = (ctx.rules ?? [])
    .filter((r) => r && r.is_active !== false && typeof r.pattern === "string" && r.pattern.length > 0)
    .slice()
    .sort((a, b) => (a.priority ?? 100) - (b.priority ?? 100));

  // 1) 제외 규칙 — 원문 기준 (예: '정수기')
  for (const rule of rules) {
    if (rule.rule_type === "exclude" && ruleMatches(normalizedRaw, rule)) {
      return {
        status: "excluded",
        matched_rule_id: rule.id ?? null,
        matched_rule_name: rule.name ?? rule.pattern,
        warnings,
      };
    }
  }

  // 2) 원문 치환 규칙 (target_field = raw 또는 미지정)
  let transformed = normalizedRaw;
  for (const rule of rules) {
    if (rule.rule_type === "replace" && (rule.target_field ?? "raw") === "raw") {
      const res = applyReplace(transformed, rule);
      transformed = res.text;
      if (res.warning) warnings.push(res.warning);
    }
  }

  // 3) 파싱 — 요청 본문 owner(또는 user/holder) 최우선, 없으면 문자 원문에서 자동 감지
  const ownerHint = input.owner ?? input.user ?? input.holder ?? null;
  const parsed = parseSms(transformed, safeDate, rawText, ownerHint);
  if (parsed.canceled) return { status: "canceled", parsed, warnings };

  // 4) 가맹점/메모 치환 규칙 (파싱 후 적용)
  for (const rule of rules) {
    if (rule.rule_type !== "replace") continue;
    if (rule.target_field === "merchant" && parsed.merchant) {
      const res = applyReplace(parsed.merchant, rule);
      const next = res.text.trim();
      if (next) parsed.merchant = next;
      if (res.warning) warnings.push(res.warning);
    }
  }

  if (parsed.reason === "unknown_issuer") {
    return { status: "parse_failed", reason: parsed.reason, parsed, warnings };
  }
  if (parsed.reason === "amount_not_found") {
    return { status: "parse_failed", reason: parsed.reason, parsed, warnings };
  }
  if (parsed.reason === "unsupported_charge") {
    return { status: "parse_failed", reason: parsed.reason, parsed, warnings };
  }

  const matched = matchCard(parsed, ctx.cards ?? []);
  // 5) 키워드 → 가계부 자동 이동(라우팅) 규칙 — 제외/치환 적용 뒤의 가맹점·치환 원문에서 매칭
  const routeHit = matchSmsRoute(parsed, ctx.routes ?? null);
  // 6) 키워드 → 분류 자동 지정 규칙 — 치환(제목 변환) 적용 뒤의 가맹점/제목·치환 원문에서 매칭
  const categoryHit = matchSmsCategory(parsed, ctx.categoryRules ?? null);
  return {
    status: "ok",
    parsed,
    card: matched.card,
    card_confidence: matched.confidence,
    route: routeHit ? routeHit.rule : null,
    route_book_id: routeHit ? routeHit.book_id : null,
    category: categoryHit ? categoryHit.rule : null,
    category_id: categoryHit ? categoryHit.category_id : null,
    category_name: categoryHit ? categoryHit.category_name : null,
    warnings,
  };
}

// -----------------------------------------------------------------------------
// 9. ledger_transactions INSERT 행으로 변환
// -----------------------------------------------------------------------------

export function toTransactionRow(
  result: ProcessResult,
  opts: {
    ingestHash: string;
    bookId?: string | null;
    /** 라우팅 규칙이 지정한 가계부 id — 요청 book_id/카드 기본 가계부보다 우선 */
    routeBookId?: string | null;
    /** 분류 자동 지정 규칙 결과를 덮어쓸 때(선택) */
    categoryId?: string | null;
    fallbackBookId?: string | null;
    memo?: string | null;
    tags?: string[];
  },
): TransactionRowDraft | null {
  if (result.status !== "ok" || !result.parsed) return null;
  const p = result.parsed;
  const card = result.card ?? null;
  const isInstant = !!(card && card.is_instant_settlement === true);
  // book_id 우선순위: route 규칙 > 요청 book_id(bookId) > 카드 default_book_id > 기본 가계부(fallbackBookId)
  const routeBookId = opts.routeBookId ?? result.route_book_id ?? null;
  const bookId = routeBookId ?? opts.bookId ?? (card && card.default_book_id ? card.default_book_id : null) ?? opts.fallbackBookId ?? null;
  const categoryId = opts.categoryId ?? result.category_id ?? null;
  return {
    book_id: bookId,
    txn_date: p.date,
    txn_time: p.time,
    kind: p.kind,
    amount: p.amount,
    category_id: categoryId,
    asset_id: null,
    to_asset_id: null,
    card_id: card ? card.id : null,
    merchant: p.merchant,
    memo: opts.memo ?? null,
    tags: opts.tags ?? [],
    is_instant_settlement: isInstant,
    settlement_status: isInstant ? "unsettled" : "none",
    settled_date: null,
    source: "sms",
    ingest_hash: opts.ingestHash,
    raw_sms: p.raw_text,
  };
}

// -----------------------------------------------------------------------------
// 10. SHA-256 (순수 JS) + ingest_hash
// -----------------------------------------------------------------------------

const SHA256_K = new Uint32Array([
  0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
  0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
  0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
  0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
  0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
  0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
  0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
  0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
]);

function rotr(x: number, n: number): number {
  return ((x >>> n) | (x << (32 - n))) >>> 0;
}

function utf8Encode(str: string): number[] {
  const bytes: number[] = [];
  for (let i = 0; i < str.length; i++) {
    let code = str.charCodeAt(i);
    if (code >= 0xd800 && code <= 0xdbff && i + 1 < str.length) {
      const next = str.charCodeAt(i + 1);
      if (next >= 0xdc00 && next <= 0xdfff) {
        code = ((code - 0xd800) << 10) + (next - 0xdc00) + 0x10000;
        i++;
      }
    }
    if (code < 0x80) bytes.push(code);
    else if (code < 0x800) bytes.push(0xc0 | (code >> 6), 0x80 | (code & 0x3f));
    else if (code < 0x10000) bytes.push(0xe0 | (code >> 12), 0x80 | ((code >> 6) & 0x3f), 0x80 | (code & 0x3f));
    else bytes.push(0xf0 | (code >> 18), 0x80 | ((code >> 12) & 0x3f), 0x80 | ((code >> 6) & 0x3f), 0x80 | (code & 0x3f));
  }
  return bytes;
}

export function sha256Hex(input: string): string {
  const msg = utf8Encode(input);
  const bitLen = msg.length * 8;
  msg.push(0x80);
  while (msg.length % 64 !== 56) msg.push(0);
  const hi = Math.floor(bitLen / 0x100000000);
  const lo = bitLen >>> 0;
  msg.push((hi >>> 24) & 0xff, (hi >>> 16) & 0xff, (hi >>> 8) & 0xff, hi & 0xff);
  msg.push((lo >>> 24) & 0xff, (lo >>> 16) & 0xff, (lo >>> 8) & 0xff, lo & 0xff);

  const H = new Uint32Array([
    0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19,
  ]);
  const w = new Uint32Array(64);
  for (let off = 0; off < msg.length; off += 64) {
    for (let i = 0; i < 16; i++) {
      w[i] = ((msg[off + i * 4] << 24) | (msg[off + i * 4 + 1] << 16) | (msg[off + i * 4 + 2] << 8) | msg[off + i * 4 + 3]) >>> 0;
    }
    for (let i = 16; i < 64; i++) {
      const s0 = (rotr(w[i - 15], 7) ^ rotr(w[i - 15], 18) ^ (w[i - 15] >>> 3)) >>> 0;
      const s1 = (rotr(w[i - 2], 17) ^ rotr(w[i - 2], 19) ^ (w[i - 2] >>> 10)) >>> 0;
      w[i] = (w[i - 16] + s0 + w[i - 7] + s1) >>> 0;
    }
    let a = H[0], b = H[1], c = H[2], d = H[3], e = H[4], f = H[5], g = H[6], h = H[7];
    for (let i = 0; i < 64; i++) {
      const S1 = (rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25)) >>> 0;
      const ch = ((e & f) ^ (~e & g)) >>> 0;
      const temp1 = (h + S1 + ch + SHA256_K[i] + w[i]) >>> 0;
      const S0 = (rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22)) >>> 0;
      const maj = ((a & b) ^ (a & c) ^ (b & c)) >>> 0;
      const temp2 = (S0 + maj) >>> 0;
      h = g; g = f; f = e; e = (d + temp1) >>> 0;
      d = c; c = b; b = a; a = (temp1 + temp2) >>> 0;
    }
    H[0] = (H[0] + a) >>> 0; H[1] = (H[1] + b) >>> 0; H[2] = (H[2] + c) >>> 0; H[3] = (H[3] + d) >>> 0;
    H[4] = (H[4] + e) >>> 0; H[5] = (H[5] + f) >>> 0; H[6] = (H[6] + g) >>> 0; H[7] = (H[7] + h) >>> 0;
  }
  let out = "";
  for (let i = 0; i < 8; i++) out += (H[i] >>> 0).toString(16).padStart(8, "0");
  return out;
}

/**
 * 중복 방지 해시: SHA-256(발신자 + "\n" + 정규화 원문(공백 축소·소문자)).
 * 같은 문자를 단축어가 재시도/중복 전송해도 같은 해시가 나온다.
 */
export function computeIngestHash(text: string, sender?: string | null): string {
  const s = (sender ?? "").replace(/\s+/g, "").trim().toLowerCase();
  const normalized = normalizeText(text).replace(/\s+/g, " ").trim().toLowerCase();
  return sha256Hex(s + "\n" + normalized);
}
