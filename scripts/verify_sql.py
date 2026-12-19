#!/usr/bin/env python3
"""schema.sql 정적 검증: pglast(PostgreSQL 파서)로 모든 문장 파싱 + 구조 점검."""
import re
import sys
from pathlib import Path

from pglast import parse_sql
from pglast.parser import ParseError

ROOT = Path(__file__).resolve().parent.parent
SQL_PATH = ROOT / "schema.sql"


def main() -> int:
    sql = SQL_PATH.read_text(encoding="utf-8")
    try:
        stmts = parse_sql(sql)
    except ParseError as exc:
        print(f"[FAIL] pglast parse error: {exc}")
        return 1
    print(f"[OK] pglast parsed {len(stmts)} top-level statements")

    # PL/pgSQL 본문도 파서로 점검 (가능한 경우)
    try:
        from pglast import parser as p
        if hasattr(p, "parse_plpgsql"):
            funcs = re.findall(r"as \$\$(.*?)\$\$", sql, flags=re.S)
            for i, body in enumerate(funcs):
                p.parse_plpgsql(body)
            print(f"[OK] parse_plpgsql checked {len(funcs)} function bodies")
    except ImportError:
        pass
    except Exception as exc:  # pragma: no cover
        print(f"[WARN] parse_plpgsql: {exc}")

    # 주석을 제거한 본문(문자열 리터럴 안의 -- 는 없음)으로 구조 점검
    code = re.sub(r"/\*.*?\*/", "", sql, flags=re.S)
    code = re.sub(r"--[^\n]*", "", code)

    # pglast AST 로 파괴적 문장(DROP TABLE / TRUNCATE / DELETE) 부재 확인
    from pglast import ast
    destructive = [type(st).__name__ for st in stmts
                   if type(st).__name__ in ("DropStmt", "TruncateStmt", "DeleteStmt")]
    checks = [("no destructive DROP TABLE/TRUNCATE/DELETE", not destructive, str(destructive))]
    tables = re.findall(r"create table if not exists public\.(ledger_[a-z_]+)", code)
    required = [
        "ledger_members", "ledger_books", "ledger_settings", "ledger_categories",
        "ledger_assets", "ledger_cards", "ledger_transactions", "ledger_budgets",
        "ledger_recurring_rules", "ledger_sms_rules", "ledger_todos", "ledger_memos",
    ]
    missing = [t for t in required if t not in tables]
    checks.append(("required tables present", not missing, f"missing={missing}"))
    checks.append(("all tables ledger_ prefixed", all(t.startswith("ledger_") for t in tables), f"{len(tables)} tables"))

    rls_tables = re.findall(r"alter table public\.(\w+)\s+enable row level security", sql)
    checks.append(("RLS enabled on every ledger_ table", set(tables) == set(rls_tables),
                   f"tables={len(tables)} rls={len(rls_tables)}"))

    anon_revoke = re.search(r"revoke all on table(.*?)from anon;", sql, flags=re.S)
    checks.append(("anon REVOKE present", bool(anon_revoke), ""))

    checks.append(("auth.uid() helper used", "ledger_is_member" in sql and "auth.uid()" in sql, ""))
    checks.append(("ingest_hash unique index", "ledger_transactions_ingest_hash_uidx" in sql, ""))
    checks.append(("is_savings_or_insurance column", "is_savings_or_insurance" in sql, ""))
    checks.append(("is_instant_settlement column", "is_instant_settlement" in sql, ""))
    checks.append(("seed books 4개 (소은가게부·고정지출·은호·소이)", all(b in sql for b in ("소은가게부", "고정지출", "'은호'", "'소이'")), ""))
    checks.append(("seed book 소이 id/sort_order", "11111111-1111-4111-8111-111111111104" in sql and "'소이'" in sql and "#be185d" in sql, ""))
    checks.append(("seed 즉시결제 3종", all(c in sql for c in ("은호네이버", "은호에너지", "은호롯데")), ""))
    checks.append(("transaction 확장 컬럼(할부/보조통화/등록자) 멱등 추가", all(k in sql for k in ("installment_label", "sub_currency", "sub_rate", "sub_amount", "registrant", "add column if not exists")), ""))
    checks.append(("ledger_settings.extra 멱등 추가(태그 속성·태그 리포트)", "alter table public.ledger_settings" in sql and "add column if not exists extra jsonb" in sql, ""))
    checks.append(("은호네이버 ↔ 현대 네이버 매칭 주석", "현대 네이버" in sql, ""))
    checks.append(("no client screen-lock codes in SQL code", "1004" not in code and "2999" not in code, ""))

    failed = 0
    for name, ok, detail in checks:
        print(f"[{'OK' if ok else 'FAIL'}] {name}" + (f" — {detail}" if detail and not ok else ""))
        if not ok:
            failed += 1
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
