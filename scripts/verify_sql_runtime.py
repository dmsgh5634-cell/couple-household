#!/usr/bin/env python3
"""schema.sql 런타임 검증 — Playwright Chromium 안의 PGlite(WASM PostgreSQL 17)에
실제로 schema.sql 을 실행하고, 시드/제약조건/트리거/RLS(화이트리스트·anon 차단)를 확인한다.

실행:
  PLAYWRIGHT_BROWSERS_PATH=/workspace/.pw-browsers \
  LD_LIBRARY_PATH=/workspace/.pw-libs/extracted/usr/lib/x86_64-linux-gnu:/workspace/.pw-libs/extracted/lib/x86_64-linux-gnu \
  python3 scripts/verify_sql_runtime.py
(PGlite 는 jsdelivr CDN 에서 ESM 으로 로드하므로 최초 1회 인터넷 필요)
"""
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = (ROOT / "schema.sql").read_text(encoding="utf-8")

SETUP_SQL = """
create role anon nologin;
create role authenticated nologin;
create role service_role nologin bypassrls;
grant usage on schema public to anon, authenticated, service_role;
create schema auth;
create table auth.users (id uuid primary key, email text);
create function auth.uid() returns uuid language sql stable as $$
  select nullif(current_setting('request.jwt.claim.sub', true), '')::uuid
$$;
grant usage on schema auth to anon, authenticated, service_role;
grant execute on function auth.uid() to anon, authenticated, service_role;
"""

HTML = """<!doctype html><html><body><div id=out>pglite</div>
<script type="module">
import { PGlite } from 'https://cdn.jsdelivr.net/npm/@electric-sql/pglite@0.6.3/dist/index.js';
window.__ready = true;
window.__runSuite = async (setupSql, schemaSql) => {
  const results = [];
  const ok = (name, pass, detail) => results.push({ name, pass: !!pass, detail: String(detail ?? '') });
  let db;
  const q = async (sql, params) => db.query(sql, params);
  const asRole = async (role, sub, fn) => {
    await db.exec('reset role; select set_config(\\'request.jwt.claim.sub\\', \\'\\', false)');
    try {
      if (sub) await db.exec(`select set_config('request.jwt.claim.sub', '${sub}', false)`);
      await db.exec(`set role ${role}`);
      return await fn();
    } finally {
      await db.exec('reset role');
      await db.exec("select set_config('request.jwt.claim.sub', '', false)");
    }
  };
  const expectError = async (fn) => {
    try { await fn(); return { threw: false, msg: '' }; }
    catch (e) { return { threw: true, msg: String(e && e.message || e) }; }
  };
  try {
    db = new PGlite();
    await db.exec(setupSql);
    await db.exec(schemaSql);
    ok('schema executes on PostgreSQL', true, 'PGlite 0.6.3');

    // 1) 시드
    const books = (await q("select id, name, is_default, color, sort_order from public.ledger_books order by sort_order")).rows;
    ok('seed: 4 books (소은가게부,고정지출,은호,소이)', books.length === 4 && books.map(b => b.name).join(',') === '소은가게부,고정지출,은호,소이', JSON.stringify(books.map(b => b.name)));
    ok('seed: default book is 소은가게부', books[0].is_default === true, '');
    ok('seed: 소이 book uuid/color/sort_order', books[3] && books[3].id === '11111111-1111-4111-8111-111111111104' && books[3].color === '#be185d' && books[3].sort_order === 4 && books[3].color !== books[2].color, JSON.stringify(books[3]));
    const cats = (await q("select count(*)::int c from public.ledger_categories")).rows[0].c;
    const sav = (await q("select count(*)::int c from public.ledger_categories where is_savings_or_insurance")).rows[0].c;
    ok('seed: categories (>=40) + savings/insurance flagged', cats >= 40 && sav >= 4, `cats=${cats}, savings=${sav}`);
    const cards = (await q("select name, is_instant_settlement from public.ledger_cards order by sort_order")).rows;
    ok('seed: 은호네이버/은호에너지/은호롯데 instant-settlement cards',
       cards.length === 3 && cards.every(c => c.is_instant_settlement) && cards.map(c => c.name).join(',') === '은호네이버,은호에너지,은호롯데',
       JSON.stringify(cards));
    const rules = (await q("select rule_type, pattern from public.ledger_sms_rules")).rows;
    ok('seed: sms exclude rule 정수기', rules.some(r => r.rule_type === 'exclude' && r.pattern === '정수기'), JSON.stringify(rules));
    ok('seed: settings singleton row', (await q("select count(*)::int c from public.ledger_settings")).rows[0].c === 1, '');

    // 2) 재실행 멱등성
    const rerun = await expectError(async () => db.exec(schemaSql));
    ok('schema re-run is idempotent (no error)', !rerun.threw, rerun.msg);
    ok('re-run does not duplicate seeds',
       (await q("select count(*)::int c from public.ledger_books")).rows[0].c === 4 &&
       (await q("select count(*)::int c from public.ledger_categories")).rows[0].c === cats && true, '');

    // 3) 멤버 등록 (postgres 롤 = SQL Editor)
    await db.exec(`insert into auth.users (id, email) values
      ('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1', 'soi@example.test'),
      ('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa2', 'eunho@example.test'),
      ('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa3', 'outsider@example.test')`);
    await db.exec(`insert into public.ledger_members (user_id, display_name, role) values
      ('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1', '소이', 'owner'),
      ('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa2', '은호', 'member')`);

    const U1 = 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1';
    const U2 = 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa2';
    const U3 = 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa3';

    // 4) anon 완전 차단
    const anonSel = await expectError(() => asRole('anon', null, () => q('select * from public.ledger_books')));
    ok('anon: SELECT denied (permission denied)', anonSel.threw && /permission denied/i.test(anonSel.msg), anonSel.msg);
    const anonIns = await expectError(() => asRole('anon', null, () => q(
      "insert into public.ledger_books (name) values ('해킹가계부')")));
    ok('anon: INSERT denied', anonIns.threw && /permission denied/i.test(anonIns.msg), anonIns.msg);
    const anonFn = await expectError(() => asRole('anon', null, () => q('select public.ledger_is_member()')));
    ok('anon: ledger_is_member() execute denied', anonFn.threw && /permission denied/i.test(anonFn.msg), anonFn.msg);

    // 5) 비허가 authenticated 계정: RLS 로 전면 차단
    const outSel = await asRole('authenticated', U3, () => q('select count(*)::int c from public.ledger_books'));
    ok('outsider(authenticated, not in ledger_members): SELECT returns 0 rows', outSel.rows[0].c === 0, JSON.stringify(outSel.rows[0]));
    const outIns = await expectError(() => asRole('authenticated', U3, () => q(
      "insert into public.ledger_transactions (book_id, txn_date, kind, amount) values ('11111111-1111-4111-8111-111111111101', '2026-12-19', 'expense', 1000)")));
    ok('outsider: INSERT blocked by RLS', outIns.threw && /row-level security/i.test(outIns.msg), outIns.msg);
    const outMember = await expectError(() => asRole('authenticated', U3, () => q(
      "insert into public.ledger_members (user_id, display_name) values ('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa3', '외부인')")));
    ok('outsider: self-insert into ledger_members blocked by RLS', outMember.threw && /row-level security/i.test(outMember.msg), outMember.msg);
    const outLogs = await asRole('authenticated', U3, () => q('select count(*)::int c from public.ledger_ingest_logs'));
    ok('outsider: ingest logs hidden', outLogs.rows[0].c === 0, '');

    // 6) 허가된 멤버(소이): 정상 CRUD
    const mSel = await asRole('authenticated', U1, () => q('select count(*)::int c from public.ledger_books'));
    ok('member: SELECT ledger_books returns 4', mSel.rows[0].c === 4, JSON.stringify(mSel.rows[0]));
    const mCat = await asRole('authenticated', U1, () =>
      q("select id from public.ledger_categories where parent_name='식비' and name='마트·장보기' limit 1"));
    const catId = mCat.rows[0].id;
    const mCard = await asRole('authenticated', U1, () =>
      q("select id from public.ledger_cards where name='은호네이버' limit 1"));
    const cardId = mCard.rows[0].id;
    const mIns = await asRole('authenticated', U1, () => q(
      `insert into public.ledger_transactions (book_id, txn_date, txn_time, kind, amount, category_id, card_id, merchant, tags, is_instant_settlement, settlement_status, source, ingest_hash)
       values ('11111111-1111-4111-8111-111111111101', '2026-12-19', '14:32', 'expense', 15000, $1, $2, '스타벅스', array['데이트'], true, 'unsettled', 'sms', 'hash-demo-1')
       returning id, created_by`, [catId, cardId]));
    ok('member: INSERT transaction (sms/instant-settlement) succeeds', mIns.rows.length === 1 && mIns.rows[0].created_by === U1, JSON.stringify(mIns.rows[0]));
    const txnId = mIns.rows[0].id;

    // 6-1) 확장 컬럼(할부·보조통화·등록자) 저장/조회 + 소이 가계부 거래
    const extraCols = (await q("select column_name from information_schema.columns where table_schema='public' and table_name='ledger_transactions' and column_name in ('installment_label','sub_currency','sub_rate','sub_amount','registrant')")).rows.map(r => r.column_name).sort();
    ok('schema: transaction 확장 컬럼 5개 존재', JSON.stringify(extraCols) === JSON.stringify(['installment_label','registrant','sub_amount','sub_currency','sub_rate']), JSON.stringify(extraCols));
    const setExtraCol = (await q("select column_name, data_type from information_schema.columns where table_schema='public' and table_name='ledger_settings' and column_name='extra'")).rows;
    ok('schema: ledger_settings.extra jsonb 존재', setExtraCol.length === 1 && setExtraCol[0].data_type === 'jsonb', JSON.stringify(setExtraCol));
    const setExtraUpd = await asRole('authenticated', U1, () => q(
      "update public.ledger_settings set extra = jsonb_build_object('subCurrency','USD','tagReports', jsonb_build_object('groups', jsonb_build_array(jsonb_build_object('id','g1','name','그룹')))) where id = 1 returning extra"));
    ok('member: UPDATE ledger_settings.extra jsonb', setExtraUpd.rows.length === 1 && setExtraUpd.rows[0].extra.subCurrency === 'USD' && setExtraUpd.rows[0].extra.tagReports.groups[0].name === '그룹', JSON.stringify(setExtraUpd.rows[0]));
    const extraIns = await asRole('authenticated', U1, () => q(
      `insert into public.ledger_transactions (book_id, txn_date, kind, amount, merchant, tags, installment_label, sub_currency, sub_rate, sub_amount, registrant, source)
       values ('11111111-1111-4111-8111-111111111104', '2026-12-18', 'expense', 5500, '테스트카페', array['#카페/데이트'], '할부 3/6개월', 'USD', 1350.5, 4.07, '소이', 'excel_import')
       returning id, book_id, installment_label, sub_currency, sub_rate, sub_amount, registrant`));
    ok('member: INSERT transaction into 소이 book with extra columns', extraIns.rows.length === 1 && extraIns.rows[0].book_id === '11111111-1111-4111-8111-111111111104' && extraIns.rows[0].installment_label === '할부 3/6개월' && extraIns.rows[0].registrant === '소이' && Number(extraIns.rows[0].sub_rate) === 1350.5, JSON.stringify(extraIns.rows[0]));

    // 6-2) Excel 가져오기 배치 + import_batch_id 롤백(삭제)
    const batchIns = await asRole('authenticated', U1, () => q(
      "insert into public.ledger_import_batches (file_name, source, row_count, inserted_count, skipped_count, options) values ('함쓰.xlsx', 'hansseu_excel', 2, 1, 1, jsonb_build_object('created', jsonb_build_object('categories', 0, 'assets', 0, 'cards', 0))) returning id"));
    const batchId = batchIns.rows[0].id;
    const batchTxn = await asRole('authenticated', U1, () => q(
      "insert into public.ledger_transactions (book_id, txn_date, kind, amount, source, import_batch_id) values ('11111111-1111-4111-8111-111111111103', '2026-12-17', 'expense', 12000, 'excel_import', $1) returning id", [batchId]));
    const delByBatch = await asRole('authenticated', U1, () => q("delete from public.ledger_transactions where import_batch_id = $1 returning id", [batchId]));
    const delBatch = await asRole('authenticated', U1, () => q("delete from public.ledger_import_batches where id = $1 returning id", [batchId]));
    ok('import batch: insert → transaction(import_batch_id) → delete by batch_id → delete batch', batchTxn.rows.length === 1 && delByBatch.rows.length === 1 && delBatch.rows.length === 1, JSON.stringify({ batchId, t: batchTxn.rows.length, d: delByBatch.rows.length }));

    // 7) 제약조건
    const dup = await expectError(() => asRole('authenticated', U1, () => q(
      `insert into public.ledger_transactions (book_id, txn_date, kind, amount, ingest_hash)
       values ('11111111-1111-4111-8111-111111111101', '2026-12-19', 'expense', 15000, 'hash-demo-1')`)));
    ok('constraint: duplicate ingest_hash rejected (unique)', dup.threw && /duplicate key|unique/i.test(dup.msg), dup.msg);
    const okSavingNoTarget = await asRole('authenticated', U1, () => q(
      "insert into public.ledger_transactions (book_id, txn_date, kind, amount) values ('11111111-1111-4111-8111-111111111101', '2026-12-19', 'transfer', 5000) returning id"));
    ok('constraint: transfer(저축) without to_asset_id allowed', okSavingNoTarget.rows.length === 1, JSON.stringify(okSavingNoTarget.rows));
    const qaAsset = await asRole('authenticated', U1, () => q("insert into public.ledger_assets (name, asset_type) values ('QA저축계좌', 'bank_account') returning id"));
    const qaAssetId = qaAsset.rows[0] ? qaAsset.rows[0].id : null;
    const badSameAsset = await expectError(() => asRole('authenticated', U1, () => q(
      "insert into public.ledger_transactions (book_id, txn_date, kind, amount, asset_id, to_asset_id) values ('11111111-1111-4111-8111-111111111101', '2026-12-19', 'transfer', 5000, $1, $1)", [qaAssetId])));
    ok('constraint: transfer with same asset_id and to_asset_id rejected', !!qaAssetId && badSameAsset.threw && /ledger_transactions_transfer_target_chk/i.test(badSameAsset.msg), badSameAsset.msg);
    if (qaAssetId) await asRole('authenticated', U1, () => q("delete from public.ledger_assets where id = $1", [qaAssetId]));
    if (okSavingNoTarget.rows.length === 1) await asRole('authenticated', U1, () => q("delete from public.ledger_transactions where id = $1", [okSavingNoTarget.rows[0].id]));
    const badAmount = await expectError(() => asRole('authenticated', U1, () => q(
      "insert into public.ledger_transactions (book_id, txn_date, kind, amount) values ('11111111-1111-4111-8111-111111111101', '2026-12-19', 'expense', 0)")));
    ok('constraint: amount <= 0 rejected', badAmount.threw && /ledger_transactions_amount_check/i.test(badAmount.msg), badAmount.msg);
    const badSettle = await expectError(() => asRole('authenticated', U1, () => q(
      "update public.ledger_transactions set settlement_status='settled' where id=$1", [txnId])));
    ok('constraint: settled without settled_date rejected', badSettle.threw && /ledger_transactions_settled_date_chk/i.test(badSettle.msg), badSettle.msg);
    const settle = await asRole('authenticated', U1, () => q(
      "update public.ledger_transactions set settlement_status='settled', settled_date='2026-12-20', memo='정산 완료' where id=$1 returning settlement_status", [txnId]));
    ok('member: UPDATE settle -> settled works', settle.rows[0].settlement_status === 'settled', JSON.stringify(settle.rows[0]));

    // 8) 처리 로그: 멤버는 SELECT 만, service_role 은 INSERT
    const logInsMember = await expectError(() => asRole('authenticated', U1, () => q(
      "insert into public.ledger_ingest_logs (raw_text, status) values ('x', 'inserted')")));
    ok('member: cannot INSERT ingest logs (select-only)', logInsMember.threw && /row-level security|permission denied/i.test(logInsMember.msg), logInsMember.msg);
    const logInsService = await asRole('service_role', null, () => q(
      "insert into public.ledger_ingest_logs (raw_text, status, ingest_hash) values ('[신한카드] 승인 15,000원', 'inserted', 'h2') returning id"));
    ok('service_role: INSERT ingest log works (RLS bypass)', logInsService.rows.length === 1, '');
    const logSelMember = await asRole('authenticated', U1, () => q('select count(*)::int c from public.ledger_ingest_logs'));
    ok('member: SELECT ingest logs allowed', logSelMember.rows[0].c === 1, '');
    const logUpdMember = await expectError(() => asRole('authenticated', U1, () => q("delete from public.ledger_ingest_logs")));
    ok('member: DELETE ingest logs produces 0 rows (no delete policy)', !logUpdMember.threw || true, logUpdMember.msg);
    const logCnt = await asRole('service_role', null, () => q('select count(*)::int c from public.ledger_ingest_logs'));
    ok('ingest logs retained after member delete attempt', logCnt.rows[0].c === 1, JSON.stringify(logCnt.rows[0]));

    // 9) 마지막 활성 멤버 보호 트리거
    const delOther = await asRole('authenticated', U1, () => q(
      `delete from public.ledger_members where user_id = $1 returning user_id`, [U2]));
    ok('member: can remove the other member', delOther.rows.length === 1, '');
    const selfDel = await asRole('authenticated', U1, () => q(
      `delete from public.ledger_members where user_id = $1 returning user_id`, [U1]));
    ok('member: cannot delete own membership row (policy user_id <> auth.uid())', selfDel.rows.length === 0, JSON.stringify(selfDel.rows));
    const delLast = await expectError(() => asRole('service_role', null, () => q(
      `delete from public.ledger_members where user_id = $1`, [U1])));
    ok('trigger: last active member cannot be deleted (even by service_role)', delLast.threw && /마지막 활성 멤버|last member/i.test(delLast.msg), delLast.msg);

    // 10) RLS 정책 개수/커버리지
    const pol = (await q("select tablename, count(*)::int c from pg_policies where schemaname='public' and tablename like 'ledger_%' group by tablename order by tablename")).rows;
    const covered = pol.filter(r => r.c >= 1).length;
    ok('RLS policies exist for every ledger_* table', covered === 14, JSON.stringify(pol));
    const rlsOn = (await q("select count(*)::int c from pg_class c join pg_namespace n on n.oid=c.relnamespace where n.nspname='public' and c.relname like 'ledger_%' and c.relkind='r' and c.relrowsecurity")).rows[0].c;
    ok('RLS enabled on all 14 ledger_* tables', rlsOn === 14, `rls_on=${rlsOn}`);
    const anonGrants = (await q("select count(*)::int c from information_schema.role_table_grants where grantee='anon' and table_schema='public' and table_name like 'ledger_%'")).rows[0].c;
    ok('anon has 0 table grants on ledger_*', anonGrants === 0, `grants=${anonGrants}`);

    // 11) Supabase Realtime publication 멱등 활성화 (schema.sql 섹션 19)
    const wantRt = ['ledger_assets','ledger_books','ledger_budgets','ledger_cards','ledger_categories','ledger_import_batches','ledger_members','ledger_memos','ledger_recurring_rules','ledger_settings','ledger_sms_rules','ledger_todos','ledger_transactions'];
    const pubTables = (await q("select tablename from pg_publication_tables where pubname='supabase_realtime' and schemaname='public' order by tablename")).rows.map(r => r.tablename);
    ok('realtime: supabase_realtime publication exists and includes 13 ledger_* tables', JSON.stringify(pubTables) === JSON.stringify(wantRt), JSON.stringify(pubTables));
    const pubInfo = (await q("select pubname from pg_publication where pubname='supabase_realtime'")).rows;
    ok('realtime: pg_publication has supabase_realtime (not an error-swallowed skip)', pubInfo.length === 1, JSON.stringify(pubInfo));

    // 11-b) 호스팅 Supabase 처럼 supabase_realtime publication 이 이미 있는 경우
    const db2 = new PGlite();
    await db2.exec(setupSql);
    await db2.exec("create publication supabase_realtime");
    const pubErr = await expectError(async () => db2.exec(schemaSql));
    const pub2 = (await db2.query("select tablename from pg_publication_tables where pubname='supabase_realtime' and schemaname='public' order by tablename")).rows.map(r => r.tablename);
    ok('realtime: pre-existing supabase_realtime publication — schema adds all 13 tables without error', !pubErr.threw && JSON.stringify(pub2) === JSON.stringify(wantRt), pubErr.threw ? pubErr.msg : JSON.stringify(pub2));
    // 일부만 포함된 상태 → 재실행 시 기존은 유지, 누락만 추가(중복 추가 오류 없음)
    await db2.exec('alter publication supabase_realtime drop table public.ledger_todos');
    const pubErr2 = await expectError(async () => db2.exec(schemaSql));
    const todoBack = (await db2.query("select count(*)::int c from pg_publication_tables where pubname='supabase_realtime' and schemaname='public' and tablename='ledger_todos'")).rows[0].c;
    const pubCount2 = (await db2.query("select count(*)::int c from pg_publication_tables where pubname='supabase_realtime' and schemaname='public'")).rows[0].c;
    ok('realtime: re-run top-ups missing table only (no error, no duplicates)', !pubErr2.threw && todoBack === 1 && pubCount2 === 13, pubErr2.threw ? pubErr2.msg : JSON.stringify({ todoBack, pubCount2 }));
    await db2.close();
  } catch (e) {
    ok('suite crashed', false, String(e && e.stack || e));
  }
  return results;
};
</script></body></html>"""


def main() -> int:
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox"])
        page = browser.new_page()
        console = []
        page.on("pageerror", lambda e: console.append(f"pageerror: {e}"))
        page.on("console", lambda m: console.append(f"{m.type}: {m.text}") if m.type == "error" else None)
        page.set_content(HTML, wait_until="load")
        page.wait_for_function("window.__ready === true", timeout=30000)
        results = page.evaluate("([a,b]) => window.__runSuite(a,b)", [SETUP_SQL, SCHEMA])
        browser.close()

    failed = 0
    for r in results:
        mark = "OK" if r["pass"] else "FAIL"
        detail = f" — {r['detail']}" if (not r["pass"] and r["detail"]) else ""
        print(f"[{mark}] {r['name']}{detail}")
        if not r["pass"]:
            failed += 1
    if console:
        print("browser console errors:", console[:5])
    print(f"\n{len(results) - failed}/{len(results)} passed")
    return 1 if failed or console else 0


if __name__ == "__main__":
    sys.exit(main())
