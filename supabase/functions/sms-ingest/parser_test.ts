// =============================================================================
// sms-ingest 파서 단위 테스트
// -----------------------------------------------------------------------------
// 실행 방법 1 (Deno):   deno test supabase/functions/sms-ingest/parser_test.ts
// 실행 방법 2 (Node 없이): scripts/verify_parser.py (TS → JS 컴파일 후 runTests() 실행)
// =============================================================================

import {
  computeIngestHash,
  extractAmount,
  extractDateTime,
  extractMerchant,
  matchCard,
  matchSmsCategory,
  matchSmsRoute,
  processSms,
  sha256Hex,
  toTransactionRow,
  type CardRecord,
  type SmsCategoryRule,
  type SmsRouteRule,
  type SmsRule,
} from "./parser.ts";

export interface TestResult {
  name: string;
  pass: boolean;
  detail: string;
}

const RECEIVED = new Date("2026-12-19T05:32:00Z"); // 2026-12-19 14:32 KST

const CARDS: CardRecord[] = [
  { id: "c-naver", name: "은호네이버", issuer: "네이버페이", last4: null, is_instant_settlement: true, default_book_id: "b-eunho", is_active: true },
  { id: "c-energy", name: "은호에너지", issuer: "기타", last4: null, is_instant_settlement: true, default_book_id: "b-eunho", is_active: true },
  { id: "c-lotte", name: "은호롯데", issuer: "롯데", last4: "7777", is_instant_settlement: true, default_book_id: "b-eunho", is_active: true },
  { id: "c-hyundai", name: "은호현대", issuer: "현대", last4: "9034", is_instant_settlement: false, default_book_id: "b-eunho", is_active: true },
  { id: "c-shinhan", name: "소이신한", issuer: "신한", last4: "9999", is_instant_settlement: false, default_book_id: "b-soeun", is_active: true },
];

const RULES: SmsRule[] = [
  { id: "r-exclude", name: "정수기 렌탈 문자 제외", rule_type: "exclude", match_mode: "contains", pattern: "정수기", replacement: "", target_field: "raw", priority: 10, is_active: true },
];

function cardMessageTests(): TestResult[] {
  const cases: Array<{ name: string; text: string; issuer: string; last4?: string; amount: number; merchant: string }> = [
    { name: "신한(웹발신·카드번호 괄호)", text: "[Web발신]\n신한카드(1234)승인 홍*동 15,000원 일시불 12/19 14:32 (주)스타벅스", issuer: "신한", last4: "1234", amount: 15000, merchant: "스타벅스" },
    { name: "삼성(승인 이름+카드번호 마스킹)", text: "[삼성카드] 12/19 14:32 15,000원 일시불 승인 홍길동 1234* 스타벅스", issuer: "삼성", last4: "1234", amount: 15000, merchant: "스타벅스" },
    { name: "현대(이름+님)", text: "현대카드 승인 홍길동님 15,000원 일시불 12/19 14:32 스타벅스", issuer: "현대", amount: 15000, merchant: "스타벅스" },
    { name: "KB국민", text: "KB국민카드 승인 홍길동 15,000원 일시불 12/19 14:32 스타벅스", issuer: "KB국민", amount: 15000, merchant: "스타벅스" },
    { name: "롯데", text: "롯데카드 승인 홍길동 15,000원 일시불 12/19 14:32 스타벅스", issuer: "롯데", amount: 15000, merchant: "스타벅스" },
    { name: "NH농협", text: "[NH농협카드] 승인 홍길동 15,000원 일시불 12/19 14:32 스타벅스", issuer: "NH농협", amount: 15000, merchant: "스타벅스" },
    { name: "하나", text: "하나카드 승인 홍길동 15,000원 일시불 12/19 14:32 스타벅스", issuer: "하나", amount: 15000, merchant: "스타벅스" },
    { name: "우리", text: "우리카드 승인 홍길동 15,000원 일시불 12/19 14:32 스타벅스", issuer: "우리", amount: 15000, merchant: "스타벅스" },
    { name: "네이버페이(금액 뒤 결제·승인)", text: "[네이버페이] 12/19 14:32 15,000원 결제 승인 스타벅스", issuer: "네이버페이", amount: 15000, merchant: "스타벅스" },
    { name: "네이버페이(가맹점이 시간 앞)", text: "네이버페이 15,000원 결제 스타벅스 12/19 14:32", issuer: "네이버페이", amount: 15000, merchant: "스타벅스" },
  ];
  const out: TestResult[] = [];
  for (const c of cases) {
    const res = processSms({ text: c.text, receivedAt: RECEIVED }, { rules: RULES, cards: CARDS });
    const p = res.parsed;
    const ok = res.status === "ok" && !!p && p.issuer === c.issuer && p.amount === c.amount && p.merchant === c.merchant &&
      p.date === "2026-12-19" && p.time === "14:32" && p.kind === "expense" && p.channel === "card" &&
      (c.last4 ? p.card_last4 === c.last4 : true);
    out.push({ name: `parse: ${c.name}`, pass: ok, detail: JSON.stringify({ status: res.status, issuer: p?.issuer, amount: p?.amount, merchant: p?.merchant, last4: p?.card_last4, date: p?.date, time: p?.time, installment: p?.installment, warnings: res.warnings }) });
  }
  return out;
}

export function runTests(): TestResult[] {
  const results: TestResult[] = [];
  const check = (name: string, cond: boolean, detail: unknown = "") => {
    results.push({ name, pass: !!cond, detail: typeof detail === "string" ? detail : JSON.stringify(detail) });
  };
  const eq = (name: string, actual: unknown, expected: unknown) => {
    results.push({ name, pass: JSON.stringify(actual) === JSON.stringify(expected), detail: `actual=${JSON.stringify(actual)} expected=${JSON.stringify(expected)}` });
  };

  // --- 카드사별 기본 파싱 ---
  for (const t of cardMessageTests()) results.push(t);

  // --- 하나카드 6913(은호행복 복지카드) 승인 문자 — '총N원·잔여N원' 꼬리 금액은 가맹점·금액에서 제외 ---
  {
    const cWelfare: CardRecord = { id: "c-welfare", name: "은호행복", issuer: "하나", last4: "6913", is_instant_settlement: false, default_book_id: "b-eunho", is_active: true };
    const tHana = "[Web발신]\n하나6913승인 이*호 92,700원 11/20 12:18 비움주식회사 총3,490,125원 잔여9,875원";
    const rHana = processSms({ text: tHana, receivedAt: RECEIVED }, { rules: RULES, cards: [...CARDS, cWelfare] });
    const pHana = rHana.parsed;
    check(
      "hana6913: 하나6913승인 → 발급사 하나 · 끝4자리 6913 · 금액 92,700원(총3,490,125·잔여9,875 제외) · 가맹점 비움주식회사 · 11/20 12:18",
      rHana.status === "ok" && !!pHana && pHana.issuer === "하나" && pHana.card_last4 === "6913" && pHana.amount === 92700 &&
        pHana.merchant === "비움주식회사" && pHana.date === "2026-11-20" && pHana.time === "12:18" && pHana.kind === "expense",
      pHana,
    );
    check(
      "hana6913: 마스킹 이름 '이*호' → 소유자 힌트 은호",
      pHana?.owner === "은호",
      { owner: pHana?.owner },
    );
    check(
      "hana6913: 카드 {name:'은호행복', issuer:'하나', last4:'6913'} → high 신뢰도로 은호행복 매칭",
      rHana.card?.id === "c-welfare" && rHana.card?.name === "은호행복" && rHana.card_confidence === "high",
      { card: rHana.card?.name, conf: rHana.card_confidence },
    );
    const rowHana = toTransactionRow(rHana, { ingestHash: "hash-hana6913", fallbackBookId: "b-default" });
    check(
      "hana6913: 거래행 → 카드 은호행복 · 은호 가계부 · 일반 결제(즉시결제 아님)",
      !!rowHana && rowHana.card_id === "c-welfare" && rowHana.book_id === "b-eunho" && rowHana.amount === 92700 && rowHana.is_instant_settlement === false,
      rowHana,
    );
  }

  // --- 현대 제휴/서브카드 & '카드' 생략형 (실제 승인 문자 포맷) ---
  {
    const tNaver = "OOO 님, 현대 네이버 승인 \n100,000원 일시불, 12/16 16:09 \n가맹점명 \n누적500,000원";
    const rNaver = processSms({ text: tNaver, receivedAt: RECEIVED }, { rules: RULES, cards: CARDS });
    check(
      "hyundai: 현대 네이버 승인 — 발급사 현대·서브카드 네이버·100,000원(누적 제외)·가맹점",
      rNaver.status === "ok" && rNaver.parsed?.issuer === "현대" && rNaver.parsed?.sub_card === "네이버" &&
        rNaver.parsed?.amount === 100000 && rNaver.parsed?.date === "2026-12-16" && rNaver.parsed?.time === "16:09" &&
        rNaver.parsed?.merchant === "가맹점명" && rNaver.parsed?.installment === "일시불",
      rNaver.parsed,
    );
    check(
      "hyundai: 현대 네이버 → 은호네이버 매칭(발급사 현대인 은호현대가 있어도 서브카드명 우선)",
      rNaver.card?.id === "c-naver" && rNaver.card_confidence === "medium",
      { card: rNaver.card?.name, conf: rNaver.card_confidence },
    );
    const rowNaver = toTransactionRow(rNaver, { ingestHash: "hash-hn", fallbackBookId: "b-fallback" });
    check(
      "hyundai: 현대 네이버 → 즉시결제 정산판(unsettled) + 카드 기본 가계부(은호)",
      !!rowNaver && rowNaver.card_id === "c-naver" && rowNaver.is_instant_settlement === true &&
        rowNaver.settlement_status === "unsettled" && rowNaver.book_id === "b-eunho",
      rowNaver,
    );

    const tCheck = "OOO 님, 현대 체크 승인 \n10,000원 일시불, 11/30 17:26 \n가맹점명";
    const rCheck = processSms({ text: tCheck, receivedAt: RECEIVED }, { rules: RULES, cards: CARDS });
    check(
      "hyundai: 현대 체크 승인 — 발급사 현대·체크(카드 생략형)·누적 없음",
      rCheck.status === "ok" && rCheck.parsed?.issuer === "현대" && rCheck.parsed?.sub_card === null &&
        rCheck.parsed?.amount === 10000 && rCheck.parsed?.date === "2026-11-30" && rCheck.parsed?.time === "17:26" &&
        rCheck.parsed?.merchant === "가맹점명" && rCheck.parsed?.installment === "일시불",
      rCheck.parsed,
    );
    check(
      "hyundai: 현대 체크 → 발급사 현대 카드(은호현대) 매칭",
      rCheck.card?.id === "c-hyundai" && rCheck.card_confidence === "medium",
      { card: rCheck.card?.name, conf: rCheck.card_confidence },
    );

    const rCheckCard = processSms({ text: "OOO 님, 현대 체크카드 승인 \n8,000원 일시불, 11/30 18:00 \n가맹점명", receivedAt: RECEIVED }, { rules: RULES, cards: CARDS });
    check(
      "hyundai: 현대 체크카드 승인도 카드사 현대로 인식",
      rCheckCard.status === "ok" && rCheckCard.parsed?.issuer === "현대" && rCheckCard.parsed?.amount === 8000 && rCheckCard.card?.id === "c-hyundai",
      rCheckCard.parsed,
    );

    const tEnergy = "OOO 님, 현대 에너지 승인 \n25,000원 일시불, 12/18 09:10 \n한국전력";
    const rEnergy = processSms({ text: tEnergy, receivedAt: RECEIVED }, { rules: RULES, cards: CARDS });
    check(
      "hyundai: 현대 에너지 → 은호에너지 매칭(즉시결제)",
      rEnergy.status === "ok" && rEnergy.parsed?.issuer === "현대" && rEnergy.parsed?.sub_card === "에너지" &&
        rEnergy.parsed?.amount === 25000 && rEnergy.parsed?.merchant === "한국전력" &&
        rEnergy.card?.id === "c-energy" && rEnergy.card_confidence === "medium",
      { p: rEnergy.parsed, card: rEnergy.card?.name, conf: rEnergy.card_confidence },
    );
    const rowEnergy = toTransactionRow(rEnergy, { ingestHash: "hash-he", fallbackBookId: "b-fallback" });
    check(
      "hyundai: 현대 에너지 → 즉시결제 정산판(unsettled)",
      !!rowEnergy && rowEnergy.card_id === "c-energy" && rowEnergy.is_instant_settlement === true &&
        rowEnergy.settlement_status === "unsettled" && rowEnergy.book_id === "b-eunho",
      rowEnergy,
    );

    const tLotte = "OOO 님, 현대 롯데 승인 \n12,000원 일시불, 12/17 12:00 \n롯데마트";
    const rLotte = processSms({ text: tLotte, receivedAt: RECEIVED }, { rules: RULES, cards: CARDS });
    check(
      "hyundai: 현대 롯데 → 은호롯데 매칭",
      rLotte.status === "ok" && rLotte.parsed?.issuer === "현대" && rLotte.parsed?.sub_card === "롯데" &&
        rLotte.card?.id === "c-lotte" && rLotte.parsed?.merchant === "롯데마트",
      { p: rLotte.parsed, card: rLotte.card?.name },
    );

    const rHyundaiCard = processSms({ text: "현대카드 승인 홍길동 15,000원 일시불 12/19 14:32 스타벅스", receivedAt: RECEIVED }, { rules: RULES, cards: CARDS });
    check(
      "hyundai: 현대카드(기존 표기) → 은호현대 매칭",
      rHyundaiCard.status === "ok" && rHyundaiCard.parsed?.issuer === "현대" && rHyundaiCard.parsed?.sub_card === null &&
        rHyundaiCard.card?.id === "c-hyundai",
      { card: rHyundaiCard.card?.name, sub: rHyundaiCard.parsed?.sub_card },
    );

    // 서브카드명을 직접 넘기는 matchCard 단독 테스트
    const direct = matchCard({ channel: "card", issuer: "현대", card_last4: null, sub_card: "네이버" }, CARDS);
    check("matchCard: sub_card '네이버' → 은호네이버", direct.card?.id === "c-naver" && direct.confidence === "medium", { card: direct.card?.name, conf: direct.confidence });

    // 은호네이버(issuer '네이버페이') ↔ '현대 네이버' 승인 문자 변형들
    const rNaverCard = processSms({ text: "OOO 님, 현대카드 네이버 승인 \n100,000원 일시불, 12/16 16:09 \n가맹점명", receivedAt: RECEIVED }, { rules: RULES, cards: CARDS });
    check(
      "hyundai: 현대카드 네이버 승인 → 서브카드 네이버 · 은호네이버 매칭",
      rNaverCard.status === "ok" && rNaverCard.parsed?.issuer === "현대" && rNaverCard.parsed?.sub_card === "네이버" && rNaverCard.card?.id === "c-naver",
      { issuer: rNaverCard.parsed?.issuer, sub: rNaverCard.parsed?.sub_card, card: rNaverCard.card?.name },
    );
    const rNaverPay = processSms({ text: "OOO 님, 현대 네이버페이 승인 \n100,000원 일시불, 12/16 16:09 \n가맹점명", receivedAt: RECEIVED }, { rules: RULES, cards: CARDS });
    check(
      "hyundai: 현대 네이버페이 승인 → 은호네이버 매칭",
      rNaverPay.status === "ok" && rNaverPay.parsed?.amount === 100000 && rNaverPay.card?.id === "c-naver",
      { issuer: rNaverPay.parsed?.issuer, sub: rNaverPay.parsed?.sub_card, card: rNaverPay.card?.name },
    );
    // schema.sql 시드 그대로(은호네이버 issuer='네이버페이')인 카드 목록 + 현대카드(은호현대)가 함께 있을 때
    const scopedToNaver = matchCard({ channel: "card", issuer: "현대", card_last4: null, sub_card: "네이버" }, CARDS);
    const scopedToHyundai = matchCard({ channel: "card", issuer: "현대", card_last4: null, sub_card: null }, CARDS);
    check(
      "matchCard: 현대 네이버(sub 카드) → 은호네이버, 현대 체크(sub 없음) → 은호현대 로 분리 매칭",
      scopedToNaver.card?.id === "c-naver" && scopedToHyundai.card?.id === "c-hyundai",
      { naver: scopedToNaver.card?.name, hyundai: scopedToHyundai.card?.name },
    );
  }

  // --- 소유자(owner) 기반 카드 매칭: 은호네이버 vs 소이네이버 우선순위 ---
  {
    const CARDS_BOTH: CardRecord[] = CARDS.concat([
      { id: "c-soi-naver", name: "소이네이버", issuer: "네이버페이", last4: "5555", is_instant_settlement: true, default_book_id: "b-soeun", is_active: true },
    ]);
    const HYUNDAI_NAVER = "OOO 님, 현대 네이버 승인 \n100,000원 일시불, 12/16 16:09 \n가맹점명 \n누적500,000원";
    const HYUNDAI_CHECK = "OOO 님, 현대 체크 승인 \n10,000원 일시불, 11/30 17:26 \n가맹점명";

    // 1) 요청 본문 owner 지정 ('은호' / '소이' / '이은호' / '이소이' / 공백·존칭)
    {
      const r1 = processSms({ text: HYUNDAI_NAVER, receivedAt: RECEIVED, owner: "은호" }, { rules: RULES, cards: CARDS_BOTH });
      check(
        "owner: owner '은호' + last4 없음 → 은호네이버 우선 매칭(high)",
        r1.status === "ok" && r1.parsed?.owner === "은호" && r1.card?.id === "c-naver" && r1.card_confidence === "high",
        { owner: r1.parsed?.owner, card: r1.card?.name, conf: r1.card_confidence },
      );
      const r2 = processSms({ text: HYUNDAI_NAVER, receivedAt: RECEIVED, owner: "소이" }, { rules: RULES, cards: CARDS_BOTH });
      check(
        "owner: owner '소이' + last4 없음 → 소이네이버 우선 매칭(high)",
        r2.status === "ok" && r2.parsed?.owner === "소이" && r2.card?.id === "c-soi-naver" && r2.card_confidence === "high",
        { owner: r2.parsed?.owner, card: r2.card?.name, conf: r2.card_confidence },
      );
      const r3 = processSms({ text: HYUNDAI_NAVER, receivedAt: RECEIVED, owner: " 이 은 호 " }, { rules: RULES, cards: CARDS_BOTH });
      check(
        "owner: '이 은 호' 공백·성 포함 → '은호' 정규화 → 은호네이버",
        r3.parsed?.owner === "은호" && r3.card?.id === "c-naver",
        { owner: r3.parsed?.owner, card: r3.card?.name },
      );
      const r4 = processSms({ text: HYUNDAI_NAVER, receivedAt: RECEIVED, owner: "이소이" }, { rules: RULES, cards: CARDS_BOTH });
      check(
        "owner: '이소이' → '소이' 정규화 → 소이네이버",
        r4.parsed?.owner === "소이" && r4.card?.id === "c-soi-naver",
        { owner: r4.parsed?.owner, card: r4.card?.name },
      );
      const r5 = processSms({ text: HYUNDAI_NAVER, receivedAt: RECEIVED, owner: "소이님" }, { rules: RULES, cards: CARDS_BOTH });
      check(
        "owner: '소이님' 존칭 → '소이' 정규화 → 소이네이버",
        r5.parsed?.owner === "소이" && r5.card?.id === "c-soi-naver",
        { owner: r5.parsed?.owner, card: r5.card?.name },
      );
      const r6 = processSms({ text: HYUNDAI_NAVER, receivedAt: RECEIVED, owner: "소이" }, { rules: RULES, cards: CARDS });
      check(
        "owner 회귀: 소이 카드가 없으면 요청 owner '소이'여도 기존처럼 은호네이버",
        r6.card?.id === "c-naver",
        { card: r6.card?.name },
      );
    }

    // 2) user / holder 별칭
    {
      const r1 = processSms({ text: HYUNDAI_NAVER, receivedAt: RECEIVED, user: "소이" }, { rules: RULES, cards: CARDS_BOTH });
      check(
        "owner 별칭: user '소이' → 소이네이버",
        r1.parsed?.owner === "소이" && r1.card?.id === "c-soi-naver",
        { owner: r1.parsed?.owner, card: r1.card?.name },
      );
      const r2 = processSms({ text: HYUNDAI_NAVER, receivedAt: RECEIVED, holder: "은호" }, { rules: RULES, cards: CARDS_BOTH });
      check(
        "owner 별칭: holder '은호' → 은호네이버",
        r2.parsed?.owner === "은호" && r2.card?.id === "c-naver",
        { owner: r2.parsed?.owner, card: r2.card?.name },
      );
    }

    // 3) 문자 원문 자동 감지 (은호 / 소이 / 이은호 / 이소이)
    {
      const tSoi = "이소이 님, 현대 네이버 승인 \n100,000원 일시불, 12/16 16:09 \n가맹점명";
      const rSoi = processSms({ text: tSoi, receivedAt: RECEIVED }, { rules: RULES, cards: CARDS_BOTH });
      check(
        "owner 자동감지: '이소이 님' → 소이네이버(high)",
        rSoi.parsed?.owner === "소이" && rSoi.card?.id === "c-soi-naver" && rSoi.card_confidence === "high",
        { owner: rSoi.parsed?.owner, card: rSoi.card?.name, conf: rSoi.card_confidence },
      );
      const tEun = "은호 님, 현대 네이버 승인 \n100,000원 일시불, 12/16 16:09 \n가맹점명";
      const rEun = processSms({ text: tEun, receivedAt: RECEIVED }, { rules: RULES, cards: CARDS_BOTH });
      check(
        "owner 자동감지: '은호 님' → 은호네이버(high)",
        rEun.parsed?.owner === "은호" && rEun.card?.id === "c-naver" && rEun.card_confidence === "high",
        { owner: rEun.parsed?.owner, card: rEun.card?.name, conf: rEun.card_confidence },
      );
      const rFull = processSms({ text: "이은호 님, 현대 네이버 승인 \n100,000원 일시불, 12/16 16:09 \n가맹점명", receivedAt: RECEIVED }, { rules: RULES, cards: CARDS_BOTH });
      check(
        "owner 자동감지: '이은호 님' → 은호",
        rFull.parsed?.owner === "은호" && rFull.card?.id === "c-naver",
        { owner: rFull.parsed?.owner, card: rFull.card?.name },
      );
      const rPrio = processSms({ text: tSoi, receivedAt: RECEIVED, owner: "은호" }, { rules: RULES, cards: CARDS_BOTH });
      check(
        "owner 우선순위: 문자에 '소이'가 있어도 요청 owner '은호'가 최우선",
        rPrio.parsed?.owner === "은호" && rPrio.card?.id === "c-naver",
        { owner: rPrio.parsed?.owner, card: rPrio.card?.name },
      );
    }

    // 4) last4 확정이 owner보다 우선, 한글 단어 내부(가맹점명)는 자동 감지 오탐 방지
    {
      const tLast4 = "현대 네이버 승인 \n100,000원 일시불, 12/16 16:09 \n가맹점명 5555*";
      const rL4 = processSms({ text: tLast4, receivedAt: RECEIVED, owner: "은호" }, { rules: RULES, cards: CARDS_BOTH });
      check(
        "owner: last4 확정이 owner('은호')보다 우선 → 소이네이버(5555) high",
        rL4.parsed?.card_last4 === "5555" && rL4.card?.id === "c-soi-naver" && rL4.card_confidence === "high",
        { last4: rL4.parsed?.card_last4, owner: rL4.parsed?.owner, card: rL4.card?.name, conf: rL4.card_confidence },
      );
      const tMerchant = "OOO 님, 현대 네이버 승인 \n100,000원 일시불, 12/16 16:09 \n소이마트";
      const rM = processSms({ text: tMerchant, receivedAt: RECEIVED }, { rules: RULES, cards: CARDS_BOTH });
      check(
        "owner 안전 경계: 가맹점 '소이마트' 한글 내부는 자동 감지하지 않음(owner=null)",
        rM.parsed?.owner === null && rM.card_confidence === "medium",
        { owner: rM.parsed?.owner, card: rM.card?.name, conf: rM.card_confidence },
      );
    }

    // 5) 기존 회귀: 현대 네이버 → 은호네이버 / 현대 체크 → 은호현대 (owner 없음)
    {
      const rNaver = processSms({ text: HYUNDAI_NAVER, receivedAt: RECEIVED }, { rules: RULES, cards: CARDS });
      check(
        "owner 회귀: 현대 네이버 → 은호네이버 매칭 유지",
        rNaver.card?.id === "c-naver" && rNaver.parsed?.sub_card === "네이버" && rNaver.parsed?.owner === null,
        { owner: rNaver.parsed?.owner, card: rNaver.card?.name, sub: rNaver.parsed?.sub_card },
      );
      const rCheck = processSms({ text: HYUNDAI_CHECK, receivedAt: RECEIVED }, { rules: RULES, cards: CARDS });
      check(
        "owner 회귀: 현대 체크 → 은호현대 매칭 유지",
        rCheck.card?.id === "c-hyundai" && rCheck.parsed?.issuer === "현대" && rCheck.parsed?.owner === null,
        { owner: rCheck.parsed?.owner, card: rCheck.card?.name, issuer: rCheck.parsed?.issuer },
      );
      const rBothNoHint = processSms({ text: HYUNDAI_NAVER, receivedAt: RECEIVED }, { rules: RULES, cards: CARDS_BOTH });
      check(
        "owner: 소이네이버·은호네이버 공존 + owner/힌트 없음 → 기존 localeCompare 정렬(medium)",
        rBothNoHint.parsed?.owner === null && rBothNoHint.card_confidence === "medium" &&
          (rBothNoHint.card?.id === "c-naver" || rBothNoHint.card?.id === "c-soi-naver"),
        { owner: rBothNoHint.parsed?.owner, card: rBothNoHint.card?.name, conf: rBothNoHint.card_confidence },
      );
    }
  }

  // --- 마스킹된 소유자 이름(이*호 / 이○호 / 이O호) + 삼성4050승인·네이버페이 가맹점 매칭 ---
  {
    const SAMSUNG_NAVER = "삼성4050승인 이*호\n129,800원 일시불\n11/26 23:32 네이버페이";
    const CARDS_MASKED: CardRecord[] = CARDS.concat([
      { id: "c-soi-naver", name: "소이네이버", issuer: "네이버페이", last4: "5555", is_instant_settlement: true, default_book_id: "b-soeun", is_active: true },
      { id: "c-eunho-samsung", name: "은호삼성", issuer: "삼성", last4: "4050", is_instant_settlement: false, default_book_id: "b-eunho", is_active: true },
      { id: "c-soi-samsung", name: "소이삼성", issuer: "삼성", last4: "1111", is_instant_settlement: false, default_book_id: "b-soeun", is_active: true },
    ]);

    // 1) 제보된 문자 전체 파싱 — 카드사 삼성, 끝4자리 4050, 소유자 은호(이*호), 가맹점 네이버페이
    {
      const r = processSms({ text: SAMSUNG_NAVER, receivedAt: RECEIVED }, { rules: RULES, cards: CARDS_MASKED });
      check(
        "masked: '삼성4050승인 이*호 ... 네이버페이' — 카드사 삼성·끝4자리 4050·소유자 은호·가맹점 네이버페이",
        r.status === "ok" && r.parsed?.issuer === "삼성" && r.parsed?.card_last4 === "4050" &&
          r.parsed?.owner === "은호" && r.parsed?.merchant === "네이버페이" && r.parsed?.amount === 129800 &&
          r.parsed?.date === "2026-11-26" && r.parsed?.time === "23:32" && r.parsed?.installment === "일시불",
        { issuer: r.parsed?.issuer, last4: r.parsed?.card_last4, owner: r.parsed?.owner, merchant: r.parsed?.merchant, amount: r.parsed?.amount, date: r.parsed?.date, time: r.parsed?.time },
      );
      check(
        "masked: 끝4자리 4050 카드(은호삼성)가 최우선 선택(high) — 소이네이버로 오매칭되지 않음",
        r.card?.id === "c-eunho-samsung" && r.card_confidence === "high",
        { card: r.card?.name, conf: r.card_confidence },
      );
    }

    // 2) 끝4자리 일치 카드가 없을 때: 카드사(삼성) + 소유자(은호) 일치 카드 우선 — 가맹점 '네이버페이'의 '네이버'에 오염되지 않음
    {
      const cardsNo4050: CardRecord[] = CARDS_MASKED.map((c) => c.id === "c-eunho-samsung" ? { ...c, last4: null } : c);
      const r = processSms({ text: SAMSUNG_NAVER, receivedAt: RECEIVED }, { rules: RULES, cards: cardsNo4050 });
      check(
        "masked: 4050 일치 카드 없음 → 삼성 카드 중 소유자 은호(은호삼성) 우선(high), 소이네이버/소이삼성 아님",
        r.card?.id === "c-eunho-samsung" && r.card_confidence === "high",
        { card: r.card?.name, conf: r.card_confidence },
      );
      // 소유자까지 일치하는 삼성 카드가 없으면 다른 사람 삼성 카드 medium (네이버페이 카드로 건너뛰지 않음)
      const rOnlySoi = processSms({ text: SAMSUNG_NAVER, receivedAt: RECEIVED }, { rules: RULES, cards: CARDS_MASKED.filter((c) => c.id !== "c-eunho-samsung") });
      check(
        "masked: 은호삼성 없음 → 같은 카드사 소이삼성 선택(가맹점 '네이버'로 소이네이버 오매칭 금지)",
        rOnlySoi.card?.id === "c-soi-samsung" && rOnlySoi.card_confidence === "medium",
        { card: rOnlySoi.card?.name, conf: rOnlySoi.card_confidence },
      );
      // 삼성 카드가 전혀 없으면 네이버페이 카드로 잘못 매칭하지 않고 카드 없음
      const rNoSamsung = processSms({ text: SAMSUNG_NAVER, receivedAt: RECEIVED }, { rules: RULES, cards: CARDS_MASKED.filter((c) => c.issuer !== "삼성") });
      check(
        "masked: 삼성 카드 미등록 → card=null (가맹점 네이버페이 키워드로 소이네이버/은호네이버 매칭 안 함)",
        rNoSamsung.card === null && rNoSamsung.card_confidence === "none",
        { card: rNoSamsung.card, conf: rNoSamsung.card_confidence },
      );
    }

    // 3) 마스킹 이름 변형 — 이*호/이○호/이O호/이ㅇ호 → 은호, 이*이 → 소이, 모호한 이** → null
    {
      const variants: Array<{ label: string; name: string; want: string | null }> = [
        { label: "이*호", name: "이*호", want: "은호" },
        { label: "이○호", name: "이○호", want: "은호" },
        { label: "이O호", name: "이O호", want: "은호" },
        { label: "이ㅇ호", name: "이ㅇ호", want: "은호" },
        { label: "이*이", name: "이*이", want: "소이" },
        { label: "이○이", name: "이○이", want: "소이" },
        { label: "이** (모호)", name: "이**", want: null },
      ];
      for (const v of variants) {
        const txt = `삼성4050승인 ${v.name}\n129,800원 일시불\n11/26 23:32 네이버페이`;
        const r = processSms({ text: txt, receivedAt: RECEIVED }, { rules: RULES, cards: CARDS_MASKED });
        check(
          `masked owner: '${v.label}' → ${v.want === null ? "판별 보류(null)" : v.want}`,
          r.parsed?.owner === v.want,
          { owner: r.parsed?.owner },
        );
      }
    }
  }

  // --- 롯데카드 제휴 카드 '엘지헬로비전' (2026-12-22 이은호 님 제보: '엘지헬로비전 → 은호롯데') ---
  {
    const LOTTE_HV_SMS = "[Web발신]\n경동도시가스\n46,510원(1건) 승인\n이*호 엘지헬로비전(7*1*)\n12/21";
    const RECV_1222 = new Date("2026-12-22T04:45:00Z"); // 2026-12-22 13:45 KST
    const CARDS_LOTTE_BOTH: CardRecord[] = CARDS.concat([
      { id: "c-soi-lotte", name: "소이롯데", issuer: "롯데", last4: "8888", is_instant_settlement: true, default_book_id: "b-soeun", is_active: true },
    ]);

    // 1) 제보된 실제 문자 전체 파싱
    {
      const r = processSms({ text: LOTTE_HV_SMS, receivedAt: RECV_1222 }, { rules: RULES, cards: CARDS });
      check(
        "lotte-hellovision: 실제 문자 — 발급사 롯데·제휴카드 엘지헬로비전·46,510원·소유자 은호·가맹점 경동도시가스·날짜 12/21",
        r.status === "ok" && r.parsed?.channel === "card" && r.parsed?.issuer === "롯데" && r.parsed?.sub_card === "엘지헬로비전" &&
          r.parsed?.amount === 46510 && r.parsed?.owner === "은호" && r.parsed?.date === "2026-12-21" && r.parsed?.time === null &&
          r.parsed?.merchant === "경동도시가스" && r.parsed?.canceled === false && r.parsed?.card_last4 === null,
        { status: r.status, issuer: r.parsed?.issuer, sub: r.parsed?.sub_card, amount: r.parsed?.amount, owner: r.parsed?.owner, date: r.parsed?.date, time: r.parsed?.time, merchant: r.parsed?.merchant },
      );
      check(
        "lotte-hellovision: 실제 문자 → 은호롯데 카드 매칭",
        r.card?.id === "c-lotte" && r.card?.name === "은호롯데",
        { card: r.card?.name, conf: r.card_confidence },
      );
      const row = toTransactionRow(r, { ingestHash: "hash-hv", fallbackBookId: "b-fallback" });
      check(
        "lotte-hellovision: 즉시결제 정산판(unsettled) + 카드 기본 가계부(은호)",
        !!row && row.card_id === "c-lotte" && row.is_instant_settlement === true && row.settlement_status === "unsettled" && row.book_id === "b-eunho",
        row,
      );
      // 은호롯데·소이롯데가 함께 있어도 마스킹 이름 '이*호'(은호)로 은호롯데 우선(high)
      const rBoth = processSms({ text: LOTTE_HV_SMS, receivedAt: RECV_1222 }, { rules: RULES, cards: CARDS_LOTTE_BOTH });
      check(
        "lotte-hellovision: 은호롯데·소이롯데 공존 시 소유자 '이*호'(은호) → 은호롯데(high)",
        rBoth.card?.id === "c-lotte" && rBoth.card_confidence === "high",
        { card: rBoth.card?.name, conf: rBoth.card_confidence },
      );
      // '이*이' → 소이 → 소이롯데
      const rSoi = processSms({ text: LOTTE_HV_SMS.replace("이*호", "이*이"), receivedAt: RECV_1222 }, { rules: RULES, cards: CARDS_LOTTE_BOTH });
      check(
        "lotte-hellovision: 마스킹 이름 '이*이'(소이) → 소이롯데(high)",
        rSoi.parsed?.owner === "소이" && rSoi.card?.id === "c-soi-lotte" && rSoi.card_confidence === "high",
        { owner: rSoi.parsed?.owner, card: rSoi.card?.name, conf: rSoi.card_confidence },
      );
    }

    // 2) 취소 문자 변형
    {
      const t = "[Web발신]\n경동도시가스\n46,510원(1건) 취소\n이*호 엘지헬로비전(7*1*)\n12/21";
      const r = processSms({ text: t, receivedAt: RECV_1222 }, { rules: RULES, cards: CARDS });
      check(
        "lotte-hellovision: 취소 변형 — canceled 상태·발급사 롯데·가맹점 경동도시가스",
        r.status === "canceled" && r.parsed?.canceled === true && r.parsed?.issuer === "롯데" && r.parsed?.amount === 46510 &&
          r.parsed?.merchant === "경동도시가스" && r.parsed?.owner === "은호",
        { status: r.status, issuer: r.parsed?.issuer, merchant: r.parsed?.merchant, owner: r.parsed?.owner },
      );
    }

    // 3) 다른 가맹점·시간 포함 변형 · 한글 표기 공백 변형
    {
      const t = "[Web발신]\n스타벅스 강남점\n6,300원(1건) 승인\n이*호 엘지헬로비전(7*1*)\n12/20 09:15";
      const r = processSms({ text: t, receivedAt: RECV_1222 }, { rules: RULES, cards: CARDS });
      check(
        "lotte-hellovision: 다른 가맹점 + '엘지헬로비전(7*1*)' + 시간 — 가맹점 스타벅스 강남점·롯데·은호롯데",
        r.status === "ok" && r.parsed?.issuer === "롯데" && r.parsed?.merchant === "스타벅스 강남점" &&
          r.parsed?.date === "2026-12-20" && r.parsed?.time === "09:15" && r.parsed?.amount === 6300 && r.card?.id === "c-lotte",
        { issuer: r.parsed?.issuer, merchant: r.parsed?.merchant, date: r.parsed?.date, time: r.parsed?.time, amount: r.parsed?.amount, card: r.card?.name },
      );
      const tSpace = "[Web발신]\n이마트\n32,000원 승인\n이*호 엘지 헬로비전 (7*1*)\n12/19";
      const rSpace = processSms({ text: tSpace, receivedAt: RECV_1222 }, { rules: RULES, cards: CARDS });
      check(
        "lotte-hellovision: 공백 변형 '엘지 헬로비전 (7*1*)' — 롯데·가맹점 이마트",
        rSpace.status === "ok" && rSpace.parsed?.issuer === "롯데" && rSpace.parsed?.merchant === "이마트" && rSpace.card?.id === "c-lotte",
        { issuer: rSpace.parsed?.issuer, merchant: rSpace.parsed?.merchant, card: rSpace.card?.name },
      );
    }

    // 3-2) 영문 'LG' 표기 제외(2026-12-22 요청): 한글 '엘지헬로비전'만 롯데 제휴카드로 인식
    {
      const tLg = "[Web발신]\n스타벅스 강남점\n6,300원(1건) 승인\n이*호 LG헬로비전(7*1*)\n12/20 09:15";
      const rLg = processSms({ text: tLg, receivedAt: RECV_1222 }, { rules: RULES, cards: CARDS });
      check(
        "lotte-hellovision 영문 제외: 'LG헬로비전(7*1*)' 승인 문자 — 롯데 제휴카드로 매칭되지 않음(unknown_issuer)",
        rLg.status === "parse_failed" && rLg.reason === "unknown_issuer" && rLg.parsed?.issuer !== "롯데",
        { status: rLg.status, reason: rLg.reason, issuer: rLg.parsed?.issuer },
      );
      const rLgLower = processSms({ text: tLg.replace("LG헬로비전", "lg헬로비전"), receivedAt: RECV_1222 }, { rules: RULES, cards: CARDS });
      check(
        "lotte-hellovision 영문 제외: 소문자 'lg헬로비전(7*1*)' — 롯데로 보지 않음(unknown_issuer)",
        rLgLower.status === "parse_failed" && rLgLower.reason === "unknown_issuer",
        { status: rLgLower.status, reason: rLgLower.reason },
      );
      const rLgSpace = processSms({ text: tLg.replace("LG헬로비전", "LG 헬로비전"), receivedAt: RECV_1222 }, { rules: RULES, cards: CARDS });
      check(
        "lotte-hellovision 영문 제외: 'LG 헬로비전(7*1*)' 공백 변형 — 롯데로 보지 않음(unknown_issuer)",
        rLgSpace.status === "parse_failed" && rLgSpace.reason === "unknown_issuer",
        { status: rLgSpace.status, reason: rLgSpace.reason },
      );
      const rShinhanHvLine = processSms({ text: "[신한카드] 승인 홍*동 15,000원 일시불 12/19 14:32 이*호 LG헬로비전(7*1*)", receivedAt: RECEIVED }, { rules: RULES, cards: CARDS });
      check(
        "lotte-hellovision 영문 제외: 신한카드 문자에 'LG헬로비전(7*1*)' 카드 라인 — 발급사 신한 유지·롯데 아님",
        rShinhanHvLine.status === "ok" && rShinhanHvLine.parsed?.issuer === "신한" && rShinhanHvLine.parsed?.sub_card === null,
        { status: rShinhanHvLine.status, issuer: rShinhanHvLine.parsed?.issuer, sub: rShinhanHvLine.parsed?.sub_card },
      );
    }

    // 4) 회귀/오탐 방지: 일반 롯데카드 / 가맹점이 LG헬로비전인 타 카드 / 마스킹 번호·승인 문맥 없음
    {
      const rPlain = processSms({ text: "롯데카드 승인 홍길동 15,000원 일시불 12/19 14:32 스타벅스", receivedAt: RECEIVED }, { rules: RULES, cards: CARDS });
      check(
        "lotte-hellovision 회귀: '롯데카드' 일반 문자 유지 — 롯데·서브카드 없음·가맹점 스타벅스",
        rPlain.status === "ok" && rPlain.parsed?.issuer === "롯데" && rPlain.parsed?.sub_card === null &&
          rPlain.parsed?.merchant === "스타벅스" && rPlain.card?.id === "c-lotte",
        { issuer: rPlain.parsed?.issuer, sub: rPlain.parsed?.sub_card, merchant: rPlain.parsed?.merchant, card: rPlain.card?.name },
      );
      const rShinhanHv = processSms({ text: "[신한카드] 승인 홍*동 15,000원 일시불 12/19 14:32 LG헬로비전", receivedAt: RECEIVED }, { rules: RULES, cards: CARDS });
      check(
        "lotte-hellovision 오탐 방지: 가맹점이 'LG헬로비전'인 신한카드 결제 — 발급사 신한·가맹점 LG헬로비전 유지",
        rShinhanHv.status === "ok" && rShinhanHv.parsed?.issuer === "신한" && rShinhanHv.parsed?.merchant === "LG헬로비전" && rShinhanHv.parsed?.sub_card === null,
        { issuer: rShinhanHv.parsed?.issuer, merchant: rShinhanHv.parsed?.merchant, sub: rShinhanHv.parsed?.sub_card },
      );
      const rNoMaskNoApproval = processSms({ text: "엘지헬로비전\n33,000원\n이*호", receivedAt: RECV_1222 }, { rules: RULES, cards: CARDS });
      check(
        "lotte-hellovision 오탐 방지: 마스킹 번호·승인 문맥이 없으면 롯데카드로 보지 않음(unknown_issuer)",
        rNoMaskNoApproval.status === "parse_failed" && rNoMaskNoApproval.reason === "unknown_issuer",
        { status: rNoMaskNoApproval.status, reason: rNoMaskNoApproval.reason },
      );
    }
  }

  // --- 다른 카드사의 '카드' 생략형 & 오탐 방지 ---
  {
    const omittedCases: Array<{ name: string; text: string; issuer: string; card: string | null }> = [
      { name: "신한 승인", text: "신한 승인 홍길동 15,000원 일시불 12/19 14:32 스타벅스", issuer: "신한", card: "c-shinhan" },
      { name: "삼성 승인", text: "삼성 승인 홍길동 15,000원 일시불 12/19 14:32 스타벅스", issuer: "삼성", card: null },
      { name: "KB국민 승인", text: "KB국민 승인 홍길동 15,000원 일시불 12/19 14:32 스타벅스", issuer: "KB국민", card: null },
      { name: "롯데 승인", text: "롯데 승인 홍길동 15,000원 일시불 12/19 14:32 스타벅스", issuer: "롯데", card: "c-lotte" },
      { name: "NH농협 승인", text: "NH농협 승인 홍길동 15,000원 일시불 12/19 14:32 스타벅스", issuer: "NH농협", card: null },
      { name: "하나 승인", text: "하나 승인 홍길동 15,000원 일시불 12/19 14:32 스타벅스", issuer: "하나", card: null },
      { name: "우리 승인", text: "우리 승인 홍길동 15,000원 일시불 12/19 14:32 스타벅스", issuer: "우리", card: null },
      { name: "[신한] 승인", text: "[신한] 승인 홍길동 15,000원 일시불 12/19 14:32 스타벅스", issuer: "신한", card: "c-shinhan" },
      { name: "신한(9999)승인", text: "신한(9999)승인 홍길동 15,000원 일시불 12/19 14:32 스타벅스", issuer: "신한", card: "c-shinhan" },
    ];
    for (const c of omittedCases) {
      const r = processSms({ text: c.text, receivedAt: RECEIVED }, { rules: RULES, cards: CARDS });
      const ok = r.status === "ok" && r.parsed?.issuer === c.issuer && r.parsed?.amount === 15000 && r.parsed?.merchant === "스타벅스" &&
        (c.card === null ? r.card === null : r.card?.id === c.card);
      check(`omitted-card: ${c.name} → ${c.issuer}`, ok, { status: r.status, issuer: r.parsed?.issuer, card: r.card?.name, merchant: r.parsed?.merchant });
    }

    const fp1 = processSms({ text: "현대백화점 승인 안내 문자입니다", receivedAt: RECEIVED }, { rules: RULES, cards: CARDS });
    check("false-positive: '현대백화점 승인'은 현대카드로 오인하지 않음", fp1.status === "parse_failed" && fp1.reason === "unknown_issuer", fp1.reason);
    const fp2 = processSms({ text: "삼성전자 결제 완료 안내", receivedAt: RECEIVED }, { rules: RULES, cards: CARDS });
    check("false-positive: '삼성전자 결제'는 삼성카드로 오인하지 않음", fp2.status === "parse_failed" && fp2.reason === "unknown_issuer", fp2.reason);
    const fp3 = processSms({ text: "[하나은행] 12/19 14:32 입금 300,000원 김철수", receivedAt: RECEIVED }, { rules: RULES, cards: CARDS });
    check(
      "false-positive: '하나은행'은 카드가 아니라 은행으로 인식",
      fp3.status === "ok" && fp3.parsed?.channel === "bank" && fp3.parsed?.issuer === "하나은행" && fp3.parsed?.kind === "income",
      fp3.parsed,
    );
    const fp4 = processSms({ text: "[신한카드] 승인 홍길동 15,000원 일시불 12/19 14:32 현대백화점", receivedAt: RECEIVED }, { rules: RULES, cards: CARDS });
    check(
      "false-positive: 가맹점 '현대백화점'이 있어도 발급사는 신한",
      fp4.status === "ok" && fp4.parsed?.issuer === "신한" && fp4.parsed?.merchant === "현대백화점",
      { issuer: fp4.parsed?.issuer, merchant: fp4.parsed?.merchant },
    );
    const fp5 = processSms({ text: "신한은행 12/19 14:32 출금 50,000원 김철수 이체", receivedAt: RECEIVED }, { rules: RULES, cards: CARDS });
    check(
      "false-positive: '신한은행'은 신한카드 생략형으로 오인하지 않음",
      fp5.status === "ok" && fp5.parsed?.channel === "bank" && fp5.parsed?.issuer === "신한은행",
      fp5.parsed,
    );
    const fp6 = processSms({ text: "롯데마트 승인 안내", receivedAt: RECEIVED }, { rules: RULES, cards: CARDS });
    check("false-positive: '롯데마트 승인'은 롯데카드로 오인하지 않음", fp6.status === "parse_failed" && fp6.reason === "unknown_issuer", fp6.reason);
  }

  // --- 금액: 잔액/누적 금액 제외 ---
  {
    const t1 = "[신한카드] 승인 홍길동 12/19 14:32 15,000원 일시불 스타벅스 잔액 1,250,000원";
    const r1 = processSms({ text: t1, receivedAt: RECEIVED }, { rules: RULES, cards: CARDS });
    check("amount: 잔액 금액을 건너뛰고 결제금액 사용", r1.status === "ok" && r1.parsed?.amount === 15000 && r1.parsed?.merchant === "스타벅스", { amount: r1.parsed?.amount, merchant: r1.parsed?.merchant });
    const t2 = "[신한카드] 승인 15,000원 일시불 스타벅스 누적 2,000,000원";
    const r2 = processSms({ text: t2, receivedAt: RECEIVED }, { rules: RULES, cards: CARDS });
    check("amount: 누적 금액 제외", r2.status === "ok" && r2.parsed?.amount === 15000 && r2.parsed?.merchant === "스타벅스", { amount: r2.parsed?.amount, merchant: r2.parsed?.merchant });
    eq("extractAmount: 잔액만 있으면 null", extractAmount("잔액 500,000원"), null);
  }

  // --- 할부 ---
  {
    const t = "신한카드 승인 홍길동 12/19 14:32 120,000원 할부 3개월 이마트";
    const r = processSms({ text: t, receivedAt: RECEIVED }, { rules: RULES, cards: CARDS });
    check("installment: 할부 3개월 + 가맹점 이마트", r.status === "ok" && r.parsed?.installment === "할부 3개월" && r.parsed?.merchant === "이마트" && r.parsed?.amount === 120000, r.parsed);
  }

  // --- 취소 문자 ---
  {
    const t = "[신한카드] 승인취소 홍길동 12/19 14:32 15,000원 일시불 스타벅스";
    const r = processSms({ text: t, receivedAt: RECEIVED }, { rules: RULES, cards: CARDS });
    check("cancel: 승인취소 문자는 canceled 상태", r.status === "canceled" && r.parsed?.canceled === true, r.status);
  }

  // --- 제외 규칙 (정수기) ---
  {
    const t = "[신한카드] 승인 홍길동 12/19 14:32 39,900원 일시불 (주)코웨이 정수기렌탈";
    const r = processSms({ text: t, receivedAt: RECEIVED }, { rules: RULES, cards: CARDS });
    check("rule exclude: '정수기' 문자 제외", r.status === "excluded" && r.matched_rule_id === "r-exclude", { status: r.status, rule: r.matched_rule_name });
  }

  // --- 제외 규칙이 치환 규칙보다 우선 ---
  {
    const rules: SmsRule[] = [
      { id: "r-rep", name: "정수기→가전", rule_type: "replace", match_mode: "contains", pattern: "정수기", replacement: "가전", target_field: "raw", priority: 1, is_active: true },
      ...RULES,
    ];
    const r = processSms({ text: "[신한카드] 승인 홍길동 12/19 14:32 39,900원 일시불 (주)코웨이 정수기렌탈", receivedAt: RECEIVED }, { rules, cards: CARDS });
    check("rule order: 제외 규칙이 항상 먼저 적용", r.status === "excluded", r.status);
  }

  // --- 치환 규칙 (contains / regex) ---
  {
    const rules: SmsRule[] = [
      { id: "r1", name: "스타벅스 표기", rule_type: "replace", match_mode: "contains", pattern: "스타벅스", replacement: "카페 스타벅스", target_field: "raw", priority: 20, is_active: true },
    ];
    const r = processSms({ text: "[신한카드] 승인 홍길동 12/19 14:32 15,000원 일시불 스타벅스", receivedAt: RECEIVED }, { rules, cards: CARDS });
    check("rule replace(contains): 원문 치환 후 가맹점 반영", r.status === "ok" && r.parsed?.merchant === "카페 스타벅스" && (r.parsed?.transformed_text ?? "").includes("카페 스타벅스"), { merchant: r.parsed?.merchant });
    const rules2: SmsRule[] = [
      { id: "r2", name: "GS25 표기", rule_type: "replace", match_mode: "regex", pattern: "GS\\d{2}", replacement: "편의점 GS25", target_field: "raw", priority: 20, is_active: true },
    ];
    const r2 = processSms({ text: "[신한카드] 승인 홍길동 12/19 14:32 4,500원 일시불 GS25 강남점", receivedAt: RECEIVED }, { rules: rules2, cards: CARDS });
    check("rule replace(regex): 정규식 치환", r2.status === "ok" && r2.parsed?.merchant === "편의점 GS25 강남점", r2.parsed?.merchant);
    const badRules: SmsRule[] = [
      { id: "bad", name: "잘못된 정규식", rule_type: "replace", match_mode: "regex", pattern: "([", replacement: "x", target_field: "raw", priority: 1, is_active: true },
    ];
    const r3 = processSms({ text: "[신한카드] 승인 홍길동 12/19 14:32 15,000원 일시불 스타벅스", receivedAt: RECEIVED }, { rules: badRules, cards: CARDS });
    check("rule: 잘못된 정규식은 warning 후 계속 진행", r3.status === "ok" && r3.warnings.length === 1, r3.warnings);
    const inactive: SmsRule[] = [{ ...RULES[0], is_active: false }];
    const r4 = processSms({ text: "[신한카드] 승인 홍길동 12/19 14:32 39,900원 일시불 (주)코웨이 정수기렌탈", receivedAt: RECEIVED }, { rules: inactive, cards: CARDS });
    check("rule: 비활성 규칙은 무시", r4.status === "ok", r4.status);
  }

  // --- 파싱 실패 ---
  {
    const r1 = processSms({ text: "[신한카드] 승인 홍길동 12/19 14:32 스타벅스", receivedAt: RECEIVED }, { rules: RULES, cards: CARDS });
    check("parse_failed: 금액 없음", r1.status === "parse_failed" && r1.reason === "amount_not_found", r1.reason);
    const r2 = processSms({ text: "안녕하세요 배송 문자가 도착했습니다", receivedAt: RECEIVED }, { rules: RULES, cards: CARDS });
    check("parse_failed: 카드사/은행 미인식", r2.status === "parse_failed" && r2.reason === "unknown_issuer", r2.reason);
    const r3 = processSms({ text: "[네이버페이] 12/19 14:32 50,000원 충전", receivedAt: RECEIVED }, { rules: RULES, cards: CARDS });
    check("parse_failed: 네이버페이 충전은 미지원", r3.status === "parse_failed" && r3.reason === "unsupported_charge", r3.reason);
  }

  // --- 연도 보정 / KST 변환 ---
  {
    const dt = extractDateTime("12/31 23:50", new Date("2026-12-31T15:05:00Z")); // KST 2027-01-01 00:05
    eq("date: 연초 수신·연말 문자는 전년도로 보정", dt, { date: "2026-12-31", time: "23:50" });
    const r = processSms({ text: "[신한카드] 승인 홍길동 15,000원 일시불 스타벅스", receivedAt: new Date("2026-12-19T16:00:00Z") }, { rules: RULES, cards: CARDS });
    check("date: 날짜 없는 문자는 수신일(KST 2026-12-20)", r.status === "ok" && r.parsed?.date === "2026-12-20" && r.parsed?.time === null, r.parsed?.date);
    const dt2 = extractDateTime("2026.11.03 09:05 스타벅스", RECEIVED);
    eq("date: YYYY.MM.DD 형식", dt2, { date: "2026-11-03", time: "09:05" });
  }

  // --- 은행 입출금 ---
  {
    const r1 = processSms({ text: "[신한은행] 12/19 14:32 출금 50,000원 김철수 이체", receivedAt: RECEIVED }, { rules: RULES, cards: CARDS });
    check("bank: 출금 → expense", r1.status === "ok" && r1.parsed?.channel === "bank" && r1.parsed?.issuer === "신한은행" && r1.parsed?.kind === "expense" && r1.parsed?.amount === 50000 && r1.parsed?.merchant === "김철수", r1.parsed);
    const r2 = processSms({ text: "[신한은행] 12/19 14:32 입금 300,000원 김철수", receivedAt: RECEIVED }, { rules: RULES, cards: CARDS });
    check("bank: 입금 → income, 카드 매칭 없음", r2.status === "ok" && r2.parsed?.kind === "income" && r2.card === null, r2.parsed);
  }

  // --- 카드 매칭 + 거래 행 초안 ---
  {
    const r = processSms({ text: "[네이버페이] 12/19 14:32 15,000원 결제 승인 스타벅스", receivedAt: RECEIVED }, { rules: RULES, cards: CARDS });
    check("matchCard: 네이버페이 → 은호네이버(이름+발급사)", r.card?.id === "c-naver" && r.card_confidence === "medium", { card: r.card?.name, conf: r.card_confidence });
    const row = toTransactionRow(r, { ingestHash: "hash-1", bookId: null, fallbackBookId: "b-fallback" });
    check("row: 은호네이버는 즉시결제(unsettled) + 카드 기본 가계부(은호)",
      !!row && row.book_id === "b-eunho" && row.card_id === "c-naver" && row.is_instant_settlement === true && row.settlement_status === "unsettled" &&
      row.source === "sms" && row.ingest_hash === "hash-1" && row.txn_date === "2026-12-19" && row.txn_time === "14:32" && row.amount === 15000, row);

    const r2 = processSms({ text: "신한카드(9999)승인 홍길동 15,000원 일시불 12/19 14:32 스타벅스", receivedAt: RECEIVED }, { rules: RULES, cards: CARDS });
    check("matchCard: 신한 + 끝4자리 9999 → 소이신한(high)", r2.card?.id === "c-shinhan" && r2.card_confidence === "high", { card: r2.card?.name, conf: r2.card_confidence });
    const row2 = toTransactionRow(r2, { ingestHash: "hash-2", fallbackBookId: "b-fallback" });
    check("row: 일반 신용카드는 즉시결제 아님(none) + 카드 기본 가계부",
      !!row2 && row2.card_id === "c-shinhan" && row2.is_instant_settlement === false && row2.settlement_status === "none" && row2.book_id === "b-soeun", row2);

    const r3 = processSms({ text: "신한카드(1111)승인 홍길동 15,000원 일시불 12/19 14:32 스타벅스", receivedAt: RECEIVED }, { rules: RULES, cards: CARDS });
    check("matchCard: 같은 발급사 카드 여러 장 + 끝4자리 불일치 → medium 첫 후보", r3.card?.id === "c-shinhan" && r3.card_confidence === "medium", { card: r3.card?.name, conf: r3.card_confidence });

    const r4 = processSms({ text: "신한카드(1234)승인 홍길동 15,000원 일시불 12/19 14:32 스타벅스", receivedAt: RECEIVED }, { rules: RULES, cards: CARDS.filter((c) => c.id !== "c-shinhan") });
    check("matchCard: 등록 카드 없으면 card=null", r4.card === null && r4.card_confidence === "none", r4.card);
    const row4 = toTransactionRow(r4, { ingestHash: "hash-4", bookId: null, fallbackBookId: "b-default" });
    check("row: 카드 미매칭 시 요청 가계부/기본 가계부로 귀속", !!row4 && row4.card_id === null && row4.book_id === "b-default" && row4.settlement_status === "none", row4);
    const row5 = toTransactionRow(r4, { ingestHash: "hash-5", bookId: "b-requested", fallbackBookId: "b-default" });
    check("row: 요청 bookId 우선", row5?.book_id === "b-requested", row5?.book_id);
    check("toTransactionRow: ok 아닌 결과는 null", toTransactionRow({ status: "excluded", warnings: [] }, { ingestHash: "x" }) === null, "");
  }

  // --- 키워드 → 가계부 자동 이동(라우팅) 규칙: 우선순위·치환 후 매칭·book_id 우선순위 ---
  {
    const STARBUCKS_SMS = "[신한카드] 승인 홍*동 15,000원 일시불 12/19 14:32 (주)스타벅스";
    const NAVER_SMS = "[네이버페이] 12/19 14:32 15,000원 결제 승인 스타벅스";

    // 1) 기본 매칭 — 키워드가 가맹점/치환 후 원문에 포함되면 route_book_id 반환
    const routeFixed: SmsRouteRule = { id: "rt-starbucks", keyword: "스타벅스", bookId: "b-fixed", priority: 10 };
    const r1 = processSms({ text: STARBUCKS_SMS, receivedAt: RECEIVED }, { rules: RULES, cards: CARDS, routes: [routeFixed] });
    check(
      "route: 키워드 '스타벅스' → route/route_book_id 일치",
      r1.status === "ok" && r1.route?.id === "rt-starbucks" && r1.route_book_id === "b-fixed" && r1.card?.id === "c-shinhan",
      { route: r1.route, routeBookId: r1.route_book_id, card: r1.card?.name },
    );

    // 2) book_id 우선순위: route 규칙 > 요청 book_id > 카드 default_book_id > 기본 가계부(fallback)
    const rowRoute = toTransactionRow(r1, { ingestHash: "h-route-1", bookId: "b-requested", fallbackBookId: "b-default" });
    check(
      "route 우선순위: route 규칙 > 요청 book_id > 카드 default_book_id > 기본 가계부",
      !!rowRoute && rowRoute.book_id === "b-fixed" && rowRoute.card_id === "c-shinhan",
      rowRoute?.book_id,
    );
    const rNoRoute = processSms({ text: STARBUCKS_SMS, receivedAt: RECEIVED }, { rules: RULES, cards: CARDS });
    const rowRequested = toTransactionRow(rNoRoute, { ingestHash: "h-route-2", bookId: "b-requested", fallbackBookId: "b-default" });
    check(
      "route 없음: 요청 book_id > 카드 default_book_id",
      rowRequested?.book_id === "b-requested",
      rowRequested?.book_id,
    );
    const rowCardDefault = toTransactionRow(rNoRoute, { ingestHash: "h-route-3", fallbackBookId: "b-default" });
    check(
      "route/요청 book_id 없음: 카드 default_book_id(소이신한→b-soeun)",
      rowCardDefault?.book_id === "b-soeun",
      rowCardDefault?.book_id,
    );
    const rNoCard = processSms(
      { text: "[신한카드] 승인 홍*동 15,000원 일시불 12/19 14:32 스타벅스", receivedAt: RECEIVED },
      { rules: RULES, cards: CARDS.filter((c) => c.id !== "c-shinhan") },
    );
    const rowDefault = toTransactionRow(rNoCard, { ingestHash: "h-route-4", fallbackBookId: "b-default" });
    check(
      "route/요청/card default 없음: 기본 가계부(fallbackBookId)",
      rowDefault?.book_id === "b-default",
      rowDefault?.book_id,
    );
    const rowExplicitRoute = toTransactionRow(rNoRoute, { ingestHash: "h-route-5", routeBookId: "b-route-explicit", bookId: "b-requested", fallbackBookId: "b-default" });
    check(
      "toTransactionRow: opts.routeBookId 가 요청 bookId 보다 우선",
      rowExplicitRoute?.book_id === "b-route-explicit",
      rowExplicitRoute?.book_id,
    );

    // 3) 여러 규칙 — 우선순위(priority) 낮은 순으로 먼저 일치한 규칙 선택, 비활성/비일치 건너뜀
    const multiRoutes: SmsRouteRule[] = [
      { id: "rt-low", keyword: "스타벅스", bookId: "b-low", priority: 30 },
      { id: "rt-off", keyword: "스타벅스", bookId: "b-off", priority: 5, is_active: false },
      { id: "rt-nomatch", keyword: "이마트", bookId: "b-nomatch", priority: 1 },
      { id: "rt-high", keyword: "스타벅스", bookId: "b-high", priority: 10 },
    ];
    const rMulti = processSms({ text: STARBUCKS_SMS, receivedAt: RECEIVED }, { rules: RULES, cards: CARDS, routes: multiRoutes });
    check(
      "route 우선순위: priority 낮은 순 · 비활성/비일치 규칙 건너뜀 → rt-high(b-high)",
      rMulti.status === "ok" && rMulti.route?.id === "rt-high" && rMulti.route_book_id === "b-high",
      { route: rMulti.route?.id, book: rMulti.route_book_id },
    );
    // 스네이크 표기(book_id, active) 도 동일하게 동작
    const snakeRoutes: SmsRouteRule[] = [
      { id: "rt-snake", keyword: "스타벅스", book_id: "b-snake", priority: 5 },
      { id: "rt-disabled", keyword: "스타벅스", book_id: "b-disabled", priority: 1, active: false },
    ];
    const rSnake = processSms({ text: STARBUCKS_SMS, receivedAt: RECEIVED }, { rules: RULES, cards: CARDS, routes: snakeRoutes });
    check(
      "route: 스네이크 표기(book_id·active) 허용 → b-snake",
      rSnake.route?.id === "rt-snake" && rSnake.route_book_id === "b-snake",
      { route: rSnake.route?.id, book: rSnake.route_book_id },
    );

    // 4) 제외/치환 규칙 적용 뒤 매칭
    const replaceRules: SmsRule[] = [
      { id: "r-star-replace", name: "스타벅스→카페 스타벅스", rule_type: "replace", match_mode: "contains", pattern: "스타벅스", replacement: "카페 스타벅스", target_field: "raw", priority: 5, is_active: true },
    ];
    const rAfterReplace = processSms(
      { text: STARBUCKS_SMS, receivedAt: RECEIVED },
      { rules: [...RULES, ...replaceRules], cards: CARDS, routes: [{ id: "rt-replaced", keyword: "카페 스타벅스", bookId: "b-soi", priority: 10 }] },
    );
    check(
      "route: 원문 치환 후 문구('카페 스타벅스') 매칭",
      rAfterReplace.status === "ok" && rAfterReplace.parsed?.merchant === "카페 스타벅스" && rAfterReplace.route?.id === "rt-replaced" && rAfterReplace.route_book_id === "b-soi",
      { merchant: rAfterReplace.parsed?.merchant, route: rAfterReplace.route?.id, book: rAfterReplace.route_book_id },
    );
    // 치환으로 사라진 키워드는 매칭되지 않아야 한다(치환 전 원문이 아니라 치환 후 기준)
    const replaceAwayRules: SmsRule[] = [
      { id: "r-star-away", name: "스타벅스→커피", rule_type: "replace", match_mode: "contains", pattern: "스타벅스", replacement: "커피", target_field: "raw", priority: 5, is_active: true },
    ];
    const rReplacedAway = processSms(
      { text: STARBUCKS_SMS, receivedAt: RECEIVED },
      { rules: [...RULES, ...replaceAwayRules], cards: CARDS, routes: [{ id: "rt-gone", keyword: "스타벅스", bookId: "b-eunho", priority: 10 }] },
    );
    check(
      "route: 치환으로 사라진 키워드('스타벅스'→'커피')는 매칭되지 않음(치환 후 매칭)",
      rReplacedAway.status === "ok" && rReplacedAway.parsed?.merchant === "커피" && rReplacedAway.route_book_id === null,
      { merchant: rReplacedAway.parsed?.merchant, route: rReplacedAway.route?.id, book: rReplacedAway.route_book_id },
    );
    // 가맹점 치환(target_field=merchant) 뒤의 가맹점 문구로도 매칭
    const merchantReplaceRules: SmsRule[] = [
      { id: "r-merchant", name: "스타벅스→별다방", rule_type: "replace", match_mode: "contains", pattern: "스타벅스", replacement: "별다방", target_field: "merchant", priority: 5, is_active: true },
    ];
    const rMerchantRoute = processSms(
      { text: STARBUCKS_SMS, receivedAt: RECEIVED },
      { rules: [...RULES, ...merchantReplaceRules], cards: CARDS, routes: [{ id: "rt-merchant", keyword: "별다방", bookId: "b-soi", priority: 10 }] },
    );
    check(
      "route: 가맹점 치환 규칙 적용 뒤 가맹점('별다방')으로 매칭",
      rMerchantRoute.status === "ok" && rMerchantRoute.parsed?.merchant === "별다방" && rMerchantRoute.route?.id === "rt-merchant" && rMerchantRoute.route_book_id === "b-soi",
      { merchant: rMerchantRoute.parsed?.merchant, route: rMerchantRoute.route?.id, book: rMerchantRoute.route_book_id },
    );
    // 제외 규칙은 라우팅 규칙보다 먼저 — 제외되면 route 결과 없음
    const rExcluded = processSms(
      { text: "[신한카드] 승인 홍길동 12/19 14:32 39,900원 일시불 (주)코웨이 정수기렌탈", receivedAt: RECEIVED },
      { rules: RULES, cards: CARDS, routes: [{ id: "rt-rental", keyword: "정수기", bookId: "b-fixed", priority: 10 }] },
    );
    check(
      "route: 제외 규칙에 걸린 문자는 라우팅되지 않음(excluded)",
      rExcluded.status === "excluded" && rExcluded.route === undefined,
      { status: rExcluded.status, route: rExcluded.route },
    );

    // 5) matchSmsRoute 직접 호출 — 대소문자 무시, 빈 키워드/비활성 규칙 무시
    const directRoute = matchSmsRoute(
      { merchant: "Starbucks Gangnam", transformed_text: "... Starbucks Gangnam" },
      [{ id: "rt-case", keyword: "starbucks", bookId: "b-case", priority: 10 }],
    );
    check(
      "matchSmsRoute: 영문 키워드 대소문자 무시 매칭",
      directRoute?.rule?.id === "rt-case" && directRoute.book_id === "b-case",
      directRoute,
    );
    check(
      "matchSmsRoute: 빈 키워드·비활성 규칙만 있으면 null",
      matchSmsRoute({ merchant: "스타벅스", transformed_text: "스타벅스" }, [
        { keyword: "  ", bookId: "b-empty", priority: 1 },
        { keyword: "스타벅스", bookId: "b-off", priority: 2, is_active: false },
      ]) === null,
      "",
    );
    // 네이버페이 결제 → 은호네이버(카드 default b-eunho)지만 route 규칙이 있으면 route 가 우선
    const rNaverRoute = processSms(
      { text: NAVER_SMS, receivedAt: RECEIVED },
      { rules: RULES, cards: CARDS, routes: [{ id: "rt-soi", keyword: "스타벅스", bookId: "b-soi", priority: 10 }] },
    );
    const rowNaverRoute = toTransactionRow(rNaverRoute, { ingestHash: "h-route-naver", bookId: null, fallbackBookId: "b-default" });
    check(
      "route: 카드 기본 가계부(은호)보다 라우팅 규칙(b-soi) 우선",
      rNaverRoute.card?.id === "c-naver" && rowNaverRoute?.book_id === "b-soi" && rowNaverRoute.card_id === "c-naver",
      { card: rNaverRoute.card?.name, book: rowNaverRoute?.book_id },
    );
  }

  // --- 제목(가맹점) 치환: 특수문자(*, -)·공백·대소문자 무시 contains ---
  {
    const SPECIAL_SMS = "[신한카드] 승인 홍*동 9,900원 일시불 12/19 14:32 12월-**98-0491";
    const titleRules: SmsRule[] = [
      { id: "r-title", name: "12월청구서→소이폰비", rule_type: "replace", match_mode: "contains", pattern: "12월-**98-0491", replacement: "소이폰비", target_field: "merchant", priority: 5, is_active: true },
    ];
    const r1 = processSms({ text: SPECIAL_SMS, receivedAt: RECEIVED }, { rules: titleRules, cards: CARDS });
    check(
      "replace(merchant·contains): 특수문자(*, -) 포함 제목 그대로 매칭 → '소이폰비'",
      r1.status === "ok" && r1.parsed?.merchant === "소이폰비",
      { status: r1.status, merchant: r1.parsed?.merchant },
    );
    const spacedRules: SmsRule[] = [
      { id: "r-space", name: "공백 무시", rule_type: "replace", match_mode: "contains", pattern: " 12월 - **98 - 0491 ", replacement: "소이폰비", target_field: "merchant", priority: 5, is_active: true },
    ];
    const r2 = processSms({ text: SPECIAL_SMS, receivedAt: RECEIVED }, { rules: spacedRules, cards: CARDS });
    check(
      "replace(merchant·contains): 패턴 공백 차이를 무시하고 치환",
      r2.status === "ok" && r2.parsed?.merchant === "소이폰비",
      { merchant: r2.parsed?.merchant },
    );
    const EN_SMS = "[신한카드] 승인 홍*동 15,000원 일시불 12/19 14:32 COSTCO Wholesale";
    const caseRules: SmsRule[] = [
      { id: "r-case", name: "costco 표기", rule_type: "replace", match_mode: "contains", pattern: "costco wholesale", replacement: "코스트코", target_field: "merchant", priority: 5, is_active: true },
    ];
    const r3 = processSms({ text: EN_SMS, receivedAt: RECEIVED }, { rules: caseRules, cards: CARDS });
    check("replace(merchant·contains): 영문 대소문자 무시 매칭", r3.status === "ok" && r3.parsed?.merchant === "코스트코", { merchant: r3.parsed?.merchant });
    const dollarRules: SmsRule[] = [
      { id: "r-dollar", name: "$ 리터럴", rule_type: "replace", match_mode: "contains", pattern: "코스트코", replacement: "코스트코 $1", target_field: "merchant", priority: 5, is_active: true },
    ];
    const r4 = processSms({ text: "[신한카드] 승인 홍*동 15,000원 일시불 12/19 14:32 코스트코", receivedAt: RECEIVED }, { rules: dollarRules, cards: CARDS });
    check("replace(merchant·contains): 치환 값의 $ 는 리터럴", r4.status === "ok" && r4.parsed?.merchant === "코스트코 $1", { merchant: r4.parsed?.merchant });
  }

  // --- 키워드 → 분류 자동 지정(smsCategoryRules) + 치환 후 제목·우선순위 연쇄 매칭 ---
  {
    const SPECIAL_SMS = "[신한카드] 승인 홍*동 9,900원 일시불 12/19 14:32 12월-**98-0491";
    const titleRules: SmsRule[] = [
      { id: "r-title", name: "12월청구서→소이폰비", rule_type: "replace", match_mode: "contains", pattern: "12월-**98-0491", replacement: "소이폰비", target_field: "merchant", priority: 5, is_active: true },
    ];
    const categoryRules: SmsCategoryRule[] = [
      { id: "sc-phone", keyword: "소이폰비", categoryId: "cat-phone", categoryName: "생활 · 통신비", priority: 20 },
      { id: "sc-costco", keyword: "코스트코", categoryId: "cat-mart", categoryName: "식비 · 마트·장보기", priority: 10 },
    ];
    const routes: SmsRouteRule[] = [
      { id: "rt-phone", keyword: "소이폰비", bookId: "b-eunho", priority: 10 },
    ];
    const rChain = processSms(
      { text: SPECIAL_SMS, receivedAt: RECEIVED },
      { rules: [...RULES, ...titleRules], cards: CARDS, routes, categoryRules },
    );
    check(
      "category: 제목 치환('12월-**98-0491'→'소이폰비') 후 자동 분류 매칭 + 가계부 자동 이동 연쇄",
      rChain.status === "ok" && rChain.parsed?.merchant === "소이폰비"
        && rChain.category?.id === "sc-phone" && rChain.category_id === "cat-phone" && rChain.category_name === "생활 · 통신비"
        && rChain.route?.id === "rt-phone" && rChain.route_book_id === "b-eunho",
      { merchant: rChain.parsed?.merchant, category: rChain.category, category_id: rChain.category_id, route: rChain.route?.id, book: rChain.route_book_id },
    );
    const rowChain = toTransactionRow(rChain, { ingestHash: "h-cat-chain", bookId: "b-requested", fallbackBookId: "b-default" });
    check(
      "category: 거래 행 draft.category_id 자동 지정 + book_id route 우선",
      !!rowChain && rowChain.category_id === "cat-phone" && rowChain.book_id === "b-eunho",
      { category_id: rowChain?.category_id, book_id: rowChain?.book_id },
    );

    const rRaw = processSms(
      { text: "[신한카드] 승인 홍*동 85,000원 일시불 12/19 14:32 (주)코스트코", receivedAt: RECEIVED },
      { rules: RULES, cards: CARDS, categoryRules },
    );
    check(
      "category: 원문/가맹점 키워드 '코스트코' → cat-mart",
      rRaw.status === "ok" && rRaw.category?.id === "sc-costco" && rRaw.category_id === "cat-mart",
      { merchant: rRaw.parsed?.merchant, category: rRaw.category?.id, category_id: rRaw.category_id },
    );

    const rPriority = processSms(
      { text: "[신한카드] 승인 홍*동 85,000원 일시불 12/19 14:32 (주)코스트코", receivedAt: RECEIVED },
      {
        rules: RULES,
        cards: CARDS,
        categoryRules: [
          { id: "sc-low", keyword: "코스트코", categoryId: "cat-low", priority: 30 },
          { id: "sc-off", keyword: "코스트코", categoryId: "cat-off", priority: 1, is_active: false },
          { id: "sc-empty", keyword: "  ", categoryId: "cat-empty", priority: 1 },
          { id: "sc-high", keyword: "코스트코", categoryId: "cat-high", priority: 10 },
        ],
      },
    );
    check(
      "category 우선순위: priority 낮은 순 · 비활성/빈 키워드 규칙 건너뜀 → sc-high(cat-high)",
      rPriority.status === "ok" && rPriority.category?.id === "sc-high" && rPriority.category_id === "cat-high",
      { category: rPriority.category?.id, category_id: rPriority.category_id },
    );

    const rSnake = processSms(
      { text: "[신한카드] 승인 홍*동 15,000원 일시불 12/19 14:32 COSTCO WHOLESALE", receivedAt: RECEIVED },
      {
        rules: RULES,
        cards: CARDS,
        categoryRules: [
          { id: "sc-snake", keyword: "costco  wholesale", category_id: "cat-snake", category_name: "식비 · 마트", active: true, priority: 5 },
          { id: "sc-disabled", keyword: "costco", category_id: "cat-disabled", priority: 1, active: false },
        ],
      },
    );
    check(
      "category: 스네이크 표기(category_id·active)·키워드 공백/대소문자 무시 매칭",
      rSnake.status === "ok" && rSnake.category?.id === "sc-snake" && rSnake.category_id === "cat-snake" && rSnake.category_name === "식비 · 마트",
      { category: rSnake.category, category_id: rSnake.category_id },
    );
    const rReplacedAway = processSms(
      { text: "[신한카드] 승인 홍*동 85,000원 일시불 12/19 14:32 (주)코스트코", receivedAt: RECEIVED },
      {
        rules: [...RULES, { id: "r-away", name: "코스트코→마트", rule_type: "replace", match_mode: "contains", pattern: "코스트코", replacement: "마트", target_field: "raw", priority: 5, is_active: true }],
        cards: CARDS,
        categoryRules: [{ id: "sc-costco", keyword: "코스트코", categoryId: "cat-mart", priority: 10 }],
      },
    );
    check(
      "category: 치환으로 사라진 키워드('코스트코'→'마트')는 매칭되지 않음(치환 후 기준)",
      rReplacedAway.status === "ok" && rReplacedAway.parsed?.merchant === "마트" && rReplacedAway.category_id === null,
      { merchant: rReplacedAway.parsed?.merchant, category: rReplacedAway.category, category_id: rReplacedAway.category_id },
    );
    const rExcluded = processSms(
      { text: "[신한카드] 승인 홍길동 12/19 14:32 39,900원 일시불 (주)코웨이 정수기렌탈", receivedAt: RECEIVED },
      { rules: RULES, cards: CARDS, categoryRules: [{ id: "sc-rental", keyword: "정수기", categoryId: "cat-rental", priority: 1 }] },
    );
    check("category: 제외 규칙에 걸린 문자는 자동 분류도 없음(excluded)", rExcluded.status === "excluded" && rExcluded.category_id === undefined, { status: rExcluded.status, category_id: rExcluded.category_id });
    const rNoCat = processSms({ text: "[신한카드] 승인 홍*동 15,000원 일시불 12/19 14:32 스타벅스", receivedAt: RECEIVED }, { rules: RULES, cards: CARDS });
    const rowNoCat = toTransactionRow(rNoCat, { ingestHash: "h-no-cat", fallbackBookId: "b-default" });
    check("category: 규칙 없으면 category_id null", rNoCat.category_id === null && rowNoCat?.category_id === null, { c: rNoCat.category_id });
    const directCat = matchSmsCategory(
      { merchant: "Costco Wholesale", transformed_text: "... Costco Wholesale" },
      [{ id: "sc-direct", keyword: "costco", categoryId: "cat-x", priority: 10 }],
    );
    check("matchSmsCategory 직접 호출 — 대소문자 무시 매칭", directCat?.rule?.id === "sc-direct" && directCat.category_id === "cat-x", directCat);
  }

  // --- SHA-256 / ingest_hash ---
  {
    eq("sha256: 'abc' 표준 벡터", sha256Hex("abc"), "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
    eq("sha256: '' 표준 벡터", sha256Hex(""), "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855");
    eq("sha256: 448비트 경계 문장", sha256Hex("abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq"), "248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1");
    eq("sha256: 한글 UTF-8 64자 hex", sha256Hex("가계부").length, 64);
    const h1 = computeIngestHash("[신한카드] 승인 15,000원 일시불 스타벅스", "1522-1234");
    const h2 = computeIngestHash("  [신한카드]   승인 15,000원  일시불 스타벅스 ", "1522-1234");
    const h3 = computeIngestHash("[신한카드] 승인 15,000원 일시불 스타벅스", "1588-9999");
    check("ingest_hash: 공백 차이는 같은 해시", h1 === h2 && h1.length === 64, h1);
    check("ingest_hash: 발신자가 다르면 다른 해시", h1 !== h3, "");
  }

  // --- 가맹점 추출 직접 확인 ---
  eq("extractMerchant: '(주)스타벅스' → 스타벅스", extractMerchant("[신한카드] 승인 홍*동 15,000원 일시불 12/19 14:32 (주)스타벅스"), "스타벅스");

  return results;
}

// Deno 테스트 러너(deno test)에서 실행될 때만 등록
declare const Deno: { test?: (name: string, fn: () => void) => void } | undefined;
if (typeof Deno !== "undefined" && Deno && typeof Deno.test === "function") {
  for (const r of runTests()) {
    Deno.test(r.name, () => {
      if (!r.pass) throw new Error(r.detail || "failed");
    });
  }
}
