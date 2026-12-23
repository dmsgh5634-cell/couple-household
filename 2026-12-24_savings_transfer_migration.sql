-- =============================================================================
-- 2026-12-24 저축(상조 · 청약 · 적금) 분리 이관 SQL  —  Supabase SQL Editor 복붙용
-- -----------------------------------------------------------------------------
-- 목적
--   1) 기존 저축 대분류(parent_name = '저축') 아래 분류(적금·청약·연금저축 등)를
--      kind = 'transfer'(화면 표시 '저축'), is_savings_or_insurance = true 로 전환
--   2) 저축 대분류에 '상조' 분류가 없으면 추가
--   3) 저축 대분류에 묶여 있던 ledger_transactions · ledger_recurring_rules 를 kind='transfer' 로 전환
--   4) '종신보험' 분류(name ilike '%종신%')는 저축(적금)으로 옮긴다 —
--      거래·고정 규칙의 category_id 를 '저축 · 적금' 분류 ID 로 바꾸고 kind='transfer'
--      (기존 merchant/memo 의 '종신보험' 이름, to_asset_id 값은 그대로 보존)
--   5) 비게 된 종신보험 분류는 삭제하지 않고 is_active = false 로 숨김(데이터 안전)
--   6) 저축(kind='transfer')은 도착 계좌가 선택 사항이므로
--      ledger_transactions_transfer_target_chk 제약을 해제
--
-- 주의
--   * 이 파일은 사용자가 Supabase SQL Editor 에서 직접 실행하는 용도입니다(앱은 DB에 쓰지 않음).
--   * 여러 번 실행해도 안전(idempotent)합니다.
--   * 아래 ① 미리보기 SELECT 는 읽기 전용이며, 실행 전에 무엇이 옮겨지는지 먼저 확인하세요.
--   * '보험 · 종신보험' 처럼 이름에 '종신' 이 들어간 분류/거래만 대상으로 합니다.
--     실손·건강보험, 자동차보험 등 다른 보험은 건드리지 않습니다.
-- =============================================================================


-- -----------------------------------------------------------------------------
-- ① 미리보기 (읽기 전용) — 무엇이 옮겨질지 먼저 확인
-- -----------------------------------------------------------------------------
-- ①-1 분류 목록 + 각 분류에 묶인 거래·고정 규칙 건수/합계
select c.id                                   as category_id,
       c.parent_name,
       c.name,
       c.kind,
       c.is_savings_or_insurance,
       c.is_active,
       (select count(*)                               from public.ledger_transactions    t where t.category_id = c.id) as tx_count,
       (select coalesce(sum(t.amount), 0)             from public.ledger_transactions    t where t.category_id = c.id) as tx_sum,
       (select count(*)                               from public.ledger_recurring_rules r where r.category_id = c.id) as rule_count,
       (select coalesce(sum(r.amount), 0)             from public.ledger_recurring_rules r where r.category_id = c.id) as rule_sum
  from public.ledger_categories c
 where c.parent_name = '저축'
    or c.name ilike '%종신%'
 order by (c.parent_name = '저축') desc, c.parent_name, c.sort_order, c.name;

-- ①-2 이관 대상 거래의 현재 kind 분포 (저축 대분류 + 종신보험 분류)
select t.kind,
       count(*)                       as tx_count,
       coalesce(sum(t.amount), 0)     as tx_sum
  from public.ledger_transactions t
  join public.ledger_categories c on c.id = t.category_id
 where c.parent_name = '저축'
    or c.name ilike '%종신%'
 group by t.kind
 order by t.kind;

-- ①-3 이관 대상 고정 규칙의 현재 kind 분포
select r.kind,
       count(*)                       as rule_count,
       coalesce(sum(r.amount), 0)     as rule_sum
  from public.ledger_recurring_rules r
  join public.ledger_categories c on c.id = r.category_id
 where c.parent_name = '저축'
    or c.name ilike '%종신%'
 group by r.kind
 order by r.kind;

-- ①-4 이름에 '종신' 이 들어간 거래/고정 규칙 샘플 (이름·메모 보존 확인용)
select 'transaction' as src, t.id, t.txn_date as d, t.kind, t.amount, t.merchant, t.memo, t.to_asset_id
  from public.ledger_transactions t
  join public.ledger_categories c on c.id = t.category_id
 where c.name ilike '%종신%'
union all
select 'recurring' as src, r.id, r.start_month as d, r.kind, r.amount, r.name as merchant, r.memo, r.to_asset_id
  from public.ledger_recurring_rules r
  join public.ledger_categories c on c.id = r.category_id
 where c.name ilike '%종신%'
 order by src, d;


-- -----------------------------------------------------------------------------
-- ② ~ ⑤ 실제 이관 (한 트랜잭션)
-- -----------------------------------------------------------------------------
begin;

-- ② 기존 '이체는 도착 계좌 필수' 제약 해제 (저축은 도착 계좌 선택 사항)
alter table public.ledger_transactions
  drop constraint if exists ledger_transactions_transfer_target_chk;

do $$
declare
  v_geumjeok uuid;   -- '저축 · 적금' 분류 ID (종신보험 거래를 옮길 곳)
begin
  -- ③-1 '저축 · 상조' 분류가 없으면 추가 (있으면 아래에서 함께 갱신)
  insert into public.ledger_categories (parent_name, name, kind, is_savings_or_insurance, sort_order, is_active)
  select '저축', '상조', 'transfer', true, 119, true
   where not exists (
     select 1 from public.ledger_categories
      where parent_name = '저축' and name = '상조'
   );

  -- ③-2 '저축' 대분류 아래 모든 분류(상조·청약·적금·연금저축 등)를 저축(kind='transfer')으로 확보
  update public.ledger_categories
     set kind = 'transfer',
         is_savings_or_insurance = true,
         is_active = true,
         updated_at = now()
   where parent_name = '저축';

  -- ④-0 종신보험이 옮겨 갈 '저축 · 적금' 분류 ID 확보 (가장 우선: book_id null 인 공통 분류)
  select id into v_geumjeok
    from public.ledger_categories
   where parent_name = '저축' and name = '적금'
   order by (book_id is null) desc, is_active desc, sort_order, created_at
   limit 1;

  -- ④-1 기존 저축 대분류에 묶인 거래 → kind='transfer' (to_asset_id·merchant·memo 등 기존 값 보존)
  update public.ledger_transactions t
     set kind = 'transfer',
         updated_at = now()
    from public.ledger_categories c
   where t.category_id = c.id
     and c.parent_name = '저축'
     and t.kind <> 'transfer';

  -- ④-2 기존 저축 대분류에 묶인 고정 규칙 → kind='transfer'
  update public.ledger_recurring_rules r
     set kind = 'transfer',
         updated_at = now()
    from public.ledger_categories c
   where r.category_id = c.id
     and c.parent_name = '저축'
     and r.kind <> 'transfer';

  -- ④-3 종신보험 거래 → 저축(적금) 분류로 이동 + kind='transfer'
  --      merchant/memo 의 '종신보험' 이름과 to_asset_id 는 그대로 둔다.
  if v_geumjeok is not null then
    update public.ledger_transactions t
       set kind = 'transfer',
           category_id = v_geumjeok,
           updated_at = now()
      from public.ledger_categories c
     where t.category_id = c.id
       and c.name ilike '%종신%'
       and c.parent_name <> '저축';

    -- ④-4 종신보험 고정 규칙 → 저축(적금) 분류로 이동 + kind='transfer'
    update public.ledger_recurring_rules r
       set kind = 'transfer',
           category_id = v_geumjeok,
           updated_at = now()
      from public.ledger_categories c
     where r.category_id = c.id
       and c.name ilike '%종신%'
       and c.parent_name <> '저축';
  else
    raise notice '[저축 이관] ''저축 · 적금'' 분류를 찾지 못해 종신보험 거래/규칙 이동을 건너뜁니다.';
  end if;

  -- ⑤ 비게 된 종신보험 분류는 삭제하지 않고 숨김 처리(참고용으로 남겨 둠)
  update public.ledger_categories
     set is_active = false,
         updated_at = now()
   where name ilike '%종신%'
     and parent_name <> '저축';
end $$;

commit;


-- -----------------------------------------------------------------------------
-- ⑥ 이관 확인 (읽기 전용)
-- -----------------------------------------------------------------------------
-- ⑥-1 저축 대분류 분류 상태
select parent_name, name, kind, is_savings_or_insurance, is_active, book_id
  from public.ledger_categories
 where parent_name = '저축'
    or name ilike '%종신%'
 order by (parent_name = '저축') desc, sort_order, name;

-- ⑥-2 이관 후 저축 분류 거래/고정 규칙 kind 분포 (모두 transfer 여야 함)
select 'ledger_transactions' as src, t.kind, count(*) as cnt, coalesce(sum(t.amount), 0) as amount
  from public.ledger_transactions t
  join public.ledger_categories c on c.id = t.category_id
 where c.parent_name = '저축'
 group by t.kind
union all
select 'ledger_recurring_rules' as src, r.kind, count(*), coalesce(sum(r.amount), 0)
  from public.ledger_recurring_rules r
  join public.ledger_categories c on c.id = r.category_id
 where c.parent_name = '저축'
 group by r.kind
 order by src, kind;

-- ⑥-3 '종신보험' 이라는 이름(merchant/memo/규칙명)이 보존되어 있는지 확인
select 'transaction' as src, t.id, t.txn_date as d, t.kind, t.amount, t.merchant, t.memo,
       c.parent_name as cat_parent, c.name as cat_name
  from public.ledger_transactions t
  join public.ledger_categories c on c.id = t.category_id
 where t.merchant ilike '%종신%'
    or t.memo ilike '%종신%'
union all
select 'recurring', r.id, r.start_month, r.kind, r.amount, r.name, r.memo,
       c.parent_name, c.name
  from public.ledger_recurring_rules r
  join public.ledger_categories c on c.id = r.category_id
 where r.name ilike '%종신%'
    or r.memo ilike '%종신%'
 order by src, d;
