#!/usr/bin/env python3
"""sms-ingest TypeScript 검증 (Node/Deno 없이 실행)
1) typescript.js 컴파일러로 parser.ts / parser_test.ts / index.ts 문법(구문) 검사
2) parser.ts + parser_test.ts 를 CommonJS 로 컴파일해 QuickJS 에서 runTests() 실행
3) index.ts 구조 점검(헤더 시크릿 검증, 제외 규칙, ingest_hash, 주요 카드사 등)

준비물: .tmp/typescript.js (https://unpkg.com/typescript@5.5.4/lib/typescript.js)
실행: python3 scripts/verify_parser.py
"""
import json
import re
import sys
from pathlib import Path

import quickjs

ROOT = Path(__file__).resolve().parent.parent
FN_DIR = ROOT / "supabase" / "functions" / "sms-ingest"
TS_JS = Path("/workspace/.tmp/typescript.js")


def transpile(ctx: quickjs.Context, src: str, filename: str):
    ctx.set("__src", src)
    ctx.set("__fn", filename)
    out = ctx.eval(
        "(function(){var r = ts.transpileModule(__src, {fileName: __fn, reportDiagnostics: true, "
        "compilerOptions: {module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2019, "
        "strict: false, removeComments: false}}); "
        "return JSON.stringify({code: r.outputText, diags: (r.diagnostics||[]).map(function(d){"
        "return {cat: d.category, code: d.code, msg: ts.flattenDiagnosticMessageText(d.messageText, ' ')};})});})()"
    )
    return json.loads(out)


def main() -> int:
    if not TS_JS.exists():
        print(f"[..] downloading TypeScript compiler → {TS_JS}")
        try:
            import urllib.request
            TS_JS.parent.mkdir(parents=True, exist_ok=True)
            urllib.request.urlretrieve("https://unpkg.com/typescript@5.5.4/lib/typescript.js", TS_JS)
        except Exception as exc:  # pragma: no cover
            print(f"[FAIL] TypeScript compiler not found and download failed: {exc}")
            return 1

    ctx = quickjs.Context()
    ctx.eval("var module = {exports:{}}; var exports = module.exports;")
    ctx.eval(TS_JS.read_text(encoding="utf-8"))
    print("[OK] TypeScript %s loaded" % ctx.eval("ts.version"))

    failed = 0
    compiled = {}
    for name in ("parser.ts", "parser_test.ts", "index.ts"):
        src = (FN_DIR / name).read_text(encoding="utf-8")
        res = transpile(ctx, src, name)
        syn = [d for d in res["diags"] if d["cat"] == 1]  # DiagnosticCategory.Error
        ok = len(syn) == 0
        print(f"[{'OK' if ok else 'FAIL'}] TS syntax: {name} (diagnostics={len(res['diags'])})")
        if not ok:
            failed += 1
            for d in syn[:8]:
                print("   ", d)
        compiled[name] = res["code"]

    # --- QuickJS 에서 파서 단위 테스트 실행 ---
    ctx.eval("var __mods = {}; var __cache = {};")
    ctx.eval("function __require(n){ if (__cache[n]) return __cache[n]; var e = {}; __cache[n] = e; __mods[n](e, __require); return e; }")
    ctx.eval("__mods['./parser.ts'] = function(exports, require){ " + compiled["parser.ts"] + "\n};")
    ctx.eval("__mods['./parser_test.ts'] = function(exports, require){ " + compiled["parser_test.ts"] + "\n};")
    results = json.loads(ctx.eval("JSON.stringify(__require('./parser_test.ts').runTests())"))
    passed = 0
    for r in results:
        if r["pass"]:
            passed += 1
        else:
            print(f"[FAIL] {r['name']} — {r['detail'][:300]}")
    print(f"[{'OK' if passed == len(results) else 'FAIL'}] parser unit tests: {passed}/{len(results)} passed")
    if passed != len(results):
        failed += 1

    # --- index.ts 구조 점검 ---
    index_src = (FN_DIR / "index.ts").read_text(encoding="utf-8")
    checks = [
        ("x-ingest-secret 헤더 검증", "x-ingest-secret" in index_src and "SMS_INGEST_SECRET" in index_src),
        ("타이밍 세이프 비교", "timingSafeEqual" in index_src),
        ("service_role 클라이언트", "SUPABASE_SERVICE_ROLE_KEY" in index_src),
        ("ledger_sms_rules 조회", "ledger_sms_rules" in index_src),
        ("ledger_settings.extra 자동 이동 규칙(smsRoutes) 조회", "ledger_settings" in index_src and "extra" in index_src and "smsRoutes" in index_src),
        ("ledger_settings.extra 분류 자동 지정 규칙(smsCategoryRules) 조회", "smsCategoryRules" in index_src and "extractCategoryRules" in index_src),
        ("ledger_categories 조회", 'from("ledger_categories")' in index_src and "CategoryRow" in index_src),
        ("ledger_cards 조회", "ledger_cards" in index_src),
        ("ledger_transactions INSERT", 'from("ledger_transactions").insert' in index_src),
        ("ingest_hash 중복 방지(1차 조회+23505)", "ingest_hash" in index_src and "23505" in index_src),
        ("ledger_ingest_logs 기록", "ledger_ingest_logs" in index_src),
        ("processSms 호출", "processSms" in index_src),
        ("owner 필드 수신(owner/user/holder 별칭)", all(k in index_src for k in ("payload.owner", "payload.user", "payload.holder"))),
        ("owner 를 processSms 로 전달", "processSms({ text, sender, receivedAt: safeReceivedAt, owner }" in index_src),
        ("라우팅 규칙을 processSms 로 전달(routes)", "extractRouteRules" in index_src and "{ rules, cards, routes, categoryRules }" in index_src),
        ("분류 자동 지정 규칙을 processSms 로 전달(categoryRules)", "extractCategoryRules" in index_src and "categoryRules" in index_src and "categoryRules = extractCategoryRules" in index_src),
        ("응답에 category_id·matched_category 포함", "category_id: row.category_id" in index_src and "matched_category" in index_src),
        ("book_id 우선순위: route 규칙 > 요청 book_id/book_name > 카드 default_book_id > 기본",
         all(k in index_src for k in ("routeBookId", "bookSource", "bodyBookId", "default_book_id", "is_default"))
         and index_src.index("if (routeBookId)") < index_src.index("else if (bodyBookId")
         < index_src.index("card?.default_book_id") < index_src.index("books.find((b) => b.is_default)")),
        ("GET 헬스체크", 'req.method === "GET"' in index_src),
        ("Deno.serve 핸들러", "Deno.serve" in index_src),
    ]
    for name, ok in checks:
        print(f"[{'OK' if ok else 'FAIL'}] index.ts: {name}")
        if not ok:
            failed += 1

    parser_src = (FN_DIR / "parser.ts").read_text(encoding="utf-8")
    issuers = ["신한", "삼성", "현대", "KB국민", "롯데", "NH농협", "하나", "우리", "네이버페이"]
    missing = [i for i in issuers if i not in parser_src]
    ok = not missing
    print(f"[{'OK' if ok else 'FAIL'}] parser.ts: 카드사 9종 커버리지 (missing={missing})")
    if not ok:
        failed += 1

    owner_checks = [
        ("parser.ts: owner 힌트 정규화(이은호→은호, 이소이→소이)", all(k in parser_src for k in ("normalizeOwnerHint", "이은호", "이소이"))),
        ("parser.ts: 문자 원문 owner 자동 감지(은호/소이 경계 규칙)", all(k in parser_src for k in ("detectOwnerFromText", "resolveOwnerHint"))),
        ("parser.ts: matchCard owner 우선 매칭(은호*/소이*)", all(k in parser_src for k in ("cardMatchesOwner", "parsed.owner"))),
        ("parser.ts: 키워드→가계부 라우팅 규칙(matchSmsRoute·SmsRouteRule·route_book_id)", all(k in parser_src for k in ("SmsRouteRule", "matchSmsRoute", "route_book_id", "transformed_text"))),
        ("parser.ts: 키워드→분류 자동 지정 규칙(matchSmsCategory·SmsCategoryRule·category_id)", all(k in parser_src for k in ("SmsCategoryRule", "matchSmsCategory", "category_id", "category_name"))),
        ("parser.ts: contains 특수문자·공백·대소문자 무시 정규식(containsPatternRegex)", all(k in parser_src for k in ("containsPatternRegex", "escapeRegExp", '\\s*', '\"gi\"'))),
        ("parser.ts: processSms ctx categoryRules + 결과 category/category_id", "categoryRules" in parser_src and "matchSmsCategory(parsed, ctx.categoryRules" in parser_src),
        ("parser.ts: toTransactionRow category_id 적용", "opts.categoryId ?? result.category_id" in parser_src and "category_id: categoryId" in parser_src),
        ("parser.ts: toTransactionRow route 우선 적용", "opts.routeBookId ?? result.route_book_id" in parser_src and "routeBookId ?? opts.bookId" in parser_src),
        ("parser.ts: 롯데 제휴카드 '엘지헬로비전' → 롯데·은호롯데 인식", all(k in parser_src for k in ("HELLO_VISION_CARD_LINE_RE", "detectHelloVisionBrand", "HELLO_VISION_SUB_CARD"))),
        ("parser.ts: '엘지헬로비전' 한글 표기만 인식(영문 LG 제외)", "const HELLO_VISION_TOKEN_RE = /엘지\\s*헬로\\s*비전/;" in parser_src and "const HELLO_VISION_CARD_LINE_RE = /엘지\\s*헬로\\s*비전" in parser_src and "엘지|LG" not in parser_src),
    ]
    for name, ok in owner_checks:
        print(f"[{'OK' if ok else 'FAIL'}] {name}")
        if not ok:
            failed += 1

    # 금지: 공개 클라이언트 잠금 코드, 하드코딩된 비밀
    if re.search(r"1004|2999", index_src + parser_src):
        print("[FAIL] client lock codes found")
        failed += 1
    if re.search(r"(SMS_INGEST_SECRET\s*=\s*['\"][A-Za-z0-9]{8,})", index_src):
        print("[FAIL] hardcoded secret")
        failed += 1

    # --- 파이프라인 시나리오: 통합 규칙(제목 치환 + 가계부 이동 + 분류)이 이미 배포된 bright-function 순서에서 함께 동작하는지 ---
    scen_ctx = quickjs.Context()
    scen_ctx.eval("var module = {exports:{}}; var exports = module.exports;")
    scen_ctx.eval(TS_JS.read_text(encoding="utf-8"))
    pres = transpile(scen_ctx, parser_src, "parser.ts")
    scen_ctx.eval("var __mods = {}; var __cache = {};")
    scen_ctx.eval("function __require(n){ if (__cache[n]) return __cache[n]; var e = {}; __cache[n] = e; __mods[n](e, __require); return e; }")
    scen_ctx.eval("__mods['./parser.ts'] = function(exports, require){ " + pres["code"] + "\n};")
    scen_ctx.eval("var P = __require('./parser.ts');")
    sms_text = "[신한카드] 승인 홍*동 30,000원 일시불 12/19 14:32 (주)에버온"

    def _run_scen(rules, routes, cats):
        scen_ctx.set("__sms", sms_text)
        scen_ctx.set("__rules", json.dumps(rules))
        scen_ctx.set("__rts", json.dumps(routes))
        scen_ctx.set("__cats", json.dumps(cats))
        out = scen_ctx.eval("JSON.stringify(P.processSms({text: __sms, receivedAt: new Date('2026-12-20T05:32:00Z')}, {rules: JSON.parse(__rules), cards: [], routes: JSON.parse(__rts), categoryRules: JSON.parse(__cats)}))")
        return json.loads(out)

    route_orig = [{"id": "rt", "keyword": "에버온", "bookId": "book_soeun", "priority": 10, "active": True}]
    cat_orig = [{"id": "ct", "keyword": "에버온", "categoryId": "cat_ev", "categoryName": "교통 · 전기차 충전비", "priority": 10, "active": True}]
    rule_merchant = [{"id": "rp", "name": "에버온 → 전기차 충전", "rule_type": "replace", "match_mode": "contains", "pattern": "에버온", "replacement": "전기차 충전", "target_field": "merchant", "priority": 10, "is_active": True}]
    res_m = _run_scen(rule_merchant, route_orig, cat_orig)
    ok_m = (res_m.get("status") == "ok" and res_m["parsed"]["merchant"] == "전기차 충전"
            and res_m.get("route_book_id") == "book_soeun" and res_m.get("category_id") == "cat_ev")
    print(f"[{'OK' if ok_m else 'FAIL'}] 파이프라인(가맹점 치환): 제목만 바뀌고 원문에 키워드가 남아 같은 키워드로 가계부 이동·분류도 함께 매칭(재배포 불필요)")
    if not ok_m:
        print("   ", json.dumps(res_m, ensure_ascii=False)[:300])
        failed += 1

    rule_raw = [dict(rule_merchant[0], target_field="raw")]
    res_raw_bad = _run_scen(rule_raw, route_orig, cat_orig)
    route_rep = [{"id": "rt", "keyword": "전기차 충전", "bookId": "book_soeun", "priority": 10, "active": True}]
    cat_rep = [{"id": "ct", "keyword": "전기차 충전", "categoryId": "cat_ev", "categoryName": "교통 · 전기차 충전비", "priority": 10, "active": True}]
    res_raw_fixed = _run_scen(rule_raw, route_rep, cat_rep)
    ok_raw = (res_raw_bad.get("route_book_id") is None and res_raw_bad.get("category_id") is None
              and res_raw_fixed.get("route_book_id") == "book_soeun" and res_raw_fixed.get("category_id") == "cat_ev"
              and res_raw_fixed["parsed"]["merchant"] == "전기차 충전")
    print(f"[{'OK' if ok_raw else 'FAIL'}] 파이프라인(원문 치환): 원래 키워드는 사라지므로 이동·분류 키워드는 치환 결과(전기차 충전)를 써야 매칭 — 앱의 실효 키워드 규칙과 일치")
    if not ok_raw:
        print("   ", json.dumps([res_raw_bad, res_raw_fixed], ensure_ascii=False)[:300])
        failed += 1

    print("\nRESULT:", "ALL PASS" if failed == 0 else f"{failed} FAILED")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
