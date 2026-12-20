// =============================================================================
// Supabase Edge Function: sms-ingest  (부부 전용 가계부 — 문자 자동 반영)
// -----------------------------------------------------------------------------
// 아이폰 단축어 "메시지 수신 시" 자동화가 POST 로 문자 원문을 보내면:
//   1) x-ingest-secret 헤더 검증 (Supabase JWT 대신 자체 공유 비밀)
//   2) ledger_sms_rules 제외/치환 규칙 적용 (예: '정수기' 문자 제외)
//   3) 카드사/은행/금액/일시/가맹점 파싱 (parser.ts)
//   4) ledger_cards 매칭 → 즉시결제 카드면 is_instant_settlement/unsettled 자동 설정
//   5) SHA-256 ingest_hash 로 중복 방지 (1차 조회 + unique index 2차 방어)
//   6) ledger_transactions INSERT + ledger_ingest_logs 기록
//
// 배포:
//   supabase functions deploy sms-ingest --no-verify-jwt
//   supabase secrets set SMS_INGEST_SECRET=<임의의 긴 비밀 문자열>
//   * SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY 는 Supabase Edge Runtime 이 자동 주입한다.
//   * --no-verify-jwt: 게이트웨이의 Supabase JWT 검사 대신 함수가 x-ingest-secret 을 검증한다.
//
// 요청 (아이폰 단축어):
//   POST https://<project-ref>.supabase.co/functions/v1/sms-ingest
//   Headers : x-ingest-secret: <SMS_INGEST_SECRET>
//             Content-Type: application/json
//   Body    : { "text": "<문자 원문>", "sender": "<발신자(선택)>",
//               "received_at": "<ISO8601(선택)>", "book_name": "<가계부명(선택)>",
//               "owner": "<카드 소유자 힌트(선택): 은호 | 소이>" }
//   - text/message/sms 중 하나, 또는 JSON 이 아닌 평문 본문도 text 로 허용.
//   - owner(별칭 user/holder): 같은 발급사/서브카드가 여러 장(은호네이버·소이네이버 등)일 때
//     카드 이름에 해당 소유자('은호' / '소이')가 들어간 카드를 우선 매칭한다.
//     생략하면 문자 원문의 '은호/소이'(또는 '이은호/이소이')를 자동 감지한다.
//   - book_id/book_name 이 없으면 "매칭된 카드의 default_book_id → 기본 가계부" 순으로 귀속.
//
// 응답:
//   200 { ok:true, status:"inserted", transaction_id, transaction:{...} }
//   200 { ok:true, status:"duplicate", transaction_id }
//   200 { ok:true, status:"excluded", matched_rule }
//   200 { ok:true, status:"canceled" }
//   422 { ok:false, status:"parse_failed", reason, warnings }
//   400/401/405/413/500
// =============================================================================

import { createClient } from "npm:@supabase/supabase-js@2";
import {
  computeIngestHash,
  processSms,
  toTransactionRow,
  type CardRecord,
  type SmsRule,
} from "./parser.ts";

const CORS_HEADERS: Record<string, string> = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "x-ingest-secret, content-type",
  "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
};

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { ...CORS_HEADERS, "Content-Type": "application/json; charset=utf-8" },
  });
}

/** 길이·내용을 일정 시간에 비교(간단한 타이밍 세이프 비교) */
function timingSafeEqual(a: string, b: string): boolean {
  const enc = new TextEncoder();
  const ab = enc.encode(a);
  const bb = enc.encode(b);
  let diff = ab.length ^ bb.length;
  const len = Math.max(ab.length, bb.length);
  for (let i = 0; i < len; i++) {
    const x = ab.length > 0 ? ab[i % ab.length] : 0;
    const y = bb.length > 0 ? bb[i % bb.length] : 0;
    diff |= x ^ y;
  }
  return diff === 0;
}

interface BookRow {
  id: string;
  name: string;
  is_default: boolean | null;
}

Deno.serve(async (req: Request): Promise<Response> => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: CORS_HEADERS });

  // --- 0) 공유 비밀 검증 ---------------------------------------------------
  const secret = Deno.env.get("SMS_INGEST_SECRET") ?? "";
  if (!secret) {
    return jsonResponse(
      { ok: false, error: "server_not_configured", hint: "supabase secrets set SMS_INGEST_SECRET=<secret>" },
      500,
    );
  }
  const provided = req.headers.get("x-ingest-secret") ?? "";
  if (!timingSafeEqual(provided, secret)) {
    return jsonResponse({ ok: false, error: "unauthorized" }, 401);
  }

  if (req.method === "GET") {
    return jsonResponse({ ok: true, service: "sms-ingest", time: new Date().toISOString() });
  }
  if (req.method !== "POST") {
    return jsonResponse({ ok: false, error: "method_not_allowed" }, 405);
  }

  const supabaseUrl = Deno.env.get("SUPABASE_URL") ?? "";
  const serviceKey = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") ?? "";
  if (!supabaseUrl || !serviceKey) {
    return jsonResponse(
      { ok: false, error: "server_not_configured", hint: "SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY" },
      500,
    );
  }
  const supabase = createClient(supabaseUrl, serviceKey, {
    auth: { persistSession: false, autoRefreshToken: false },
  });

  // --- 1) 요청 본문 ---------------------------------------------------------
  let rawBody = "";
  try {
    rawBody = await req.text();
  } catch (_e) {
    return jsonResponse({ ok: false, error: "invalid_body" }, 400);
  }
  if (rawBody.length > 8000) {
    return jsonResponse({ ok: false, error: "payload_too_large", limit: 8000 }, 413);
  }

  let payload: Record<string, unknown> = {};
  const trimmed = rawBody.trim();
  if (trimmed.startsWith("{")) {
    try {
      payload = JSON.parse(trimmed) as Record<string, unknown>;
    } catch (_e) {
      return jsonResponse({ ok: false, error: "invalid_json" }, 400);
    }
  } else {
    payload = { text: rawBody }; // 평문 본문도 문자 원문으로 허용
  }

  const textValue = payload.text ?? payload.message ?? payload.sms ?? "";
  const text = typeof textValue === "string" ? textValue : "";
  const sender =
    typeof payload.sender === "string" ? payload.sender : typeof payload.from === "string" ? payload.from : null;
  const receivedAtRaw =
    typeof payload.received_at === "string"
      ? payload.received_at
      : typeof payload.receivedAt === "string"
        ? payload.receivedAt
        : null;
  // 선택 필드 owner(또는 별칭 user/holder): 예 "은호", "소이". 없으면 parser 가 문자 원문에서 자동 감지.
  const ownerValue = payload.owner ?? payload.user ?? payload.holder ?? null;
  const owner = typeof ownerValue === "string" ? ownerValue : null;
  const receivedAt = receivedAtRaw ? new Date(receivedAtRaw) : new Date();
  const safeReceivedAt = isNaN(receivedAt.getTime()) ? new Date() : receivedAt;

  if (!text.trim()) {
    return jsonResponse(
      { ok: false, error: "text_required", hint: 'JSON body: { "text": "<문자 원문>" }' },
      400,
    );
  }

  const ingestHash = computeIngestHash(text, sender);

  const logIngest = async (status: string, extra: Record<string, unknown> = {}): Promise<void> => {
    try {
      await supabase.from("ledger_ingest_logs").insert({
        sender,
        raw_text: text.slice(0, 4000),
        ingest_hash: ingestHash,
        received_at: safeReceivedAt.toISOString(),
        status,
        ...extra,
      });
    } catch (_e) {
      // 로그 실패는 본 처리 결과에 영향을 주지 않는다.
    }
  };

  try {
    // --- 2) 규칙 / 카드 / 가계부 로드 ---------------------------------------
    const [rulesRes, cardsRes, booksRes] = await Promise.all([
      supabase
        .from("ledger_sms_rules")
        .select("id,name,rule_type,match_mode,pattern,replacement,target_field,priority,is_active")
        .eq("is_active", true)
        .order("priority", { ascending: true }),
      supabase
        .from("ledger_cards")
        .select("id,name,issuer,last4,is_instant_settlement,default_book_id,is_active")
        .eq("is_active", true)
        .order("sort_order", { ascending: true }),
      supabase
        .from("ledger_books")
        .select("id,name,is_default,is_active")
        .eq("is_active", true)
        .order("sort_order", { ascending: true }),
    ]);
    if (rulesRes.error) throw new Error(`ledger_sms_rules 조회 실패: ${rulesRes.error.message}`);
    if (cardsRes.error) throw new Error(`ledger_cards 조회 실패: ${cardsRes.error.message}`);
    if (booksRes.error) throw new Error(`ledger_books 조회 실패: ${booksRes.error.message}`);

    const rules = (rulesRes.data ?? []) as SmsRule[];
    const cards = (cardsRes.data ?? []) as CardRecord[];
    const books = (booksRes.data ?? []) as BookRow[];

    // --- 3) 규칙 적용 + 파싱 -------------------------------------------------
    const result = processSms({ text, sender, receivedAt: safeReceivedAt, owner }, { rules, cards });

    if (result.status === "excluded") {
      await logIngest("excluded", {
        matched_rule_id: result.matched_rule_id ?? null,
        message: `제외 규칙 일치: ${result.matched_rule_name ?? ""}`,
      });
      return jsonResponse({ ok: true, status: "excluded", matched_rule: result.matched_rule_name ?? null });
    }

    if (result.status === "canceled") {
      await logIngest("canceled", { parsed: result.parsed ?? null, message: "승인취소/환불 문자" });
      return jsonResponse({ ok: true, status: "canceled", message: "취소/환불 문자는 자동 반영하지 않습니다." });
    }

    if (result.status !== "ok" || !result.parsed) {
      await logIngest("parse_failed", { parsed: result.parsed ?? null, message: result.reason ?? "parse_failed" });
      return jsonResponse(
        { ok: false, status: "parse_failed", reason: result.reason ?? "parse_failed", warnings: result.warnings },
        422,
      );
    }

    // --- 4) 가계부 귀속 결정 -------------------------------------------------
    const bodyBookId = typeof payload.book_id === "string" ? payload.book_id : null;
    const bodyBookName = typeof payload.book_name === "string" ? payload.book_name : null;
    const card = result.card ?? null;

    let bookId: string | null = null;
    if (bodyBookId && books.some((b) => b.id === bodyBookId)) bookId = bodyBookId;
    else if (bodyBookName) {
      const hit = books.find((b) => b.name === bodyBookName);
      if (hit) bookId = hit.id;
    }
    if (!bookId && card?.default_book_id && books.some((b) => b.id === card.default_book_id)) {
      bookId = card.default_book_id;
    }
    if (!bookId) bookId = (books.find((b) => b.is_default) ?? books[0])?.id ?? null;
    if (!bookId) return jsonResponse({ ok: false, error: "no_book_configured" }, 500);

    // --- 5) 거래 행 초안 -----------------------------------------------------
    const memo = typeof payload.memo === "string" ? payload.memo : null;
    const tags = Array.isArray(payload.tags)
      ? payload.tags.filter((t): t is string => typeof t === "string")
      : [];
    const row = toTransactionRow(result, { bookId, ingestHash, memo, tags });
    if (!row) return jsonResponse({ ok: false, error: "row_build_failed" }, 500);

    // --- 6) 중복 검사(1차) ---------------------------------------------------
    const dupRes = await supabase.from("ledger_transactions").select("id").eq("ingest_hash", ingestHash).limit(1);
    if (dupRes.error) throw new Error(`중복 검사 실패: ${dupRes.error.message}`);
    if (dupRes.data && dupRes.data.length > 0) {
      const existingId = dupRes.data[0].id as string;
      await logIngest("duplicate", {
        transaction_id: existingId,
        parsed: result.parsed,
        message: "동일 ingest_hash 가 이미 존재",
      });
      return jsonResponse({ ok: true, status: "duplicate", transaction_id: existingId });
    }

    // --- 7) INSERT (unique index 가 동시 요청 2차 방어) ----------------------
    const insRes = await supabase.from("ledger_transactions").insert(row).select("id").single();
    if (insRes.error) {
      if (insRes.error.code === "23505") {
        const again = await supabase.from("ledger_transactions").select("id").eq("ingest_hash", ingestHash).limit(1);
        const existingId = (again.data?.[0]?.id as string | undefined) ?? null;
        await logIngest("duplicate", {
          transaction_id: existingId,
          parsed: result.parsed,
          message: "동시 INSERT 중복 방어(unique violation 23505)",
        });
        return jsonResponse({ ok: true, status: "duplicate", transaction_id: existingId });
      }
      throw new Error(`ledger_transactions INSERT 실패: ${insRes.error.message}`);
    }

    const transactionId = (insRes.data?.id as string | undefined) ?? null;
    await logIngest("inserted", { transaction_id: transactionId, parsed: result.parsed });

    const p = result.parsed;
    return jsonResponse(
      {
        ok: true,
        status: "inserted",
        transaction_id: transactionId,
        transaction: {
          book_id: row.book_id,
          txn_date: row.txn_date,
          txn_time: row.txn_time,
          kind: row.kind,
          amount: row.amount,
          merchant: row.merchant,
          issuer: p.issuer,
          card: card?.name ?? null,
          card_confidence: result.card_confidence ?? "none",
          is_instant_settlement: row.is_instant_settlement,
          settlement_status: row.settlement_status,
        },
        warnings: result.warnings,
      },
      201,
    );
  } catch (err) {
    const message = err instanceof Error ? err.message : String(err);
    await logIngest("error", { message: message.slice(0, 500) });
    return jsonResponse({ ok: false, error: "internal_error", message }, 500);
  }
});
