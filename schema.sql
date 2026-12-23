-- =============================================================================
-- 부부 전용 가계부 (couple-household) — Supabase Schema v2 (4개 가계부 · 실제 DB CRUD 연동)
-- -----------------------------------------------------------------------------
-- 대상: 기존 개인 Supabase 프로젝트 1개에 "얹어서" 사용 (새 프로젝트 생성 없음)
-- 원칙:
--   1) 모든 테이블/함수/정책은 ledger_ 접두어만 사용한다.
--      -> 기존 프로젝트의 다른 테이블과 이름이 겹치지 않는다.
--   2) Supabase Auth(auth.uid()) + public.ledger_members 화이트리스트 기반 RLS.
--      -> ledger_members 에 등록된(활성) 부부 계정만 SELECT/INSERT/UPDATE/DELETE 가능.
--      -> anon 롤은 어떤 ledger_ 테이블에도 권한 없음(완전 차단).
--   3) 공개 저장소 클라이언트 화면 잠금(1004/2999 등) 방식은 사용하지 않는다.
--      -> 보안 경계는 전적으로 PostgreSQL RLS + Edge Function 비밀 헤더에 둔다.
--   4) 여러 번 실행해도 안전하도록(idempotent) 작성: if not exists / drop policy if exists.
--      (기존 데이터를 drop 하거나 truncate 하는 구문은 없다.)
--
-- 실행 방법:
--   Supabase Dashboard > SQL Editor 에서 이 파일 전체를 1회 실행.
--   실행 후 아래 "최초 멤버 등록" 주석 블록의 <uuid> 를 실제 auth.users.id 로 바꿔 1회 실행.
-- =============================================================================

-- -----------------------------------------------------------------------------
-- 0. 공용 함수 (RLS 도우미 / updated_at 트리거)
-- -----------------------------------------------------------------------------

-- updated_at 자동 갱신
create or replace function public.ledger_set_updated_at()
returns trigger
language plpgsql
set search_path = public, pg_temp
as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

-- -----------------------------------------------------------------------------
-- 1. ledger_members — 허가된 부부 계정 화이트리스트 (RLS의 기준)
-- -----------------------------------------------------------------------------
create table if not exists public.ledger_members (
  user_id      uuid primary key references auth.users(id) on delete cascade,
  display_name text not null check (char_length(btrim(display_name)) between 1 and 40),
  role         text not null default 'member' check (role in ('owner', 'member')),
  is_active    boolean not null default true,
  created_at   timestamptz not null default now()
);

comment on table public.ledger_members is '가계부 접근 허가 계정(부부 화이트리스트). 여기에 없는 auth 계정은 모든 ledger_* 접근 차단.';

-- 현재 요청자가 화이트리스트(ledger_members)에 활성 상태로 등록되어 있는지 검사.
-- (ledger_members 테이블 생성 뒤에 정의해야 SQL 함수 본문 검증이 통과한다.)
-- SECURITY DEFINER 로 정의해 ledger_members 자체의 RLS 순환 참조를 피한다.
create or replace function public.ledger_is_member(p_uid uuid default auth.uid())
returns boolean
language sql
stable
security definer
set search_path = public, pg_temp
as $$
  select exists (
    select 1
    from public.ledger_members m
    where m.user_id = p_uid
      and m.is_active = true
  );
$$;

revoke all on function public.ledger_is_member(uuid) from public;
revoke all on function public.ledger_is_member(uuid) from anon;
grant execute on function public.ledger_is_member(uuid) to authenticated, service_role;

-- 마지막 활성 멤버는 삭제할 수 없다(가계부가 잠기는 사고 방지).
create or replace function public.ledger_guard_last_member()
returns trigger
language plpgsql
set search_path = public, pg_temp
as $$
begin
  if old.is_active = true
     and not exists (
       select 1 from public.ledger_members m
       where m.is_active = true and m.user_id <> old.user_id
     )
  then
    raise exception '마지막 활성 멤버는 삭제할 수 없습니다. (locked: last member)';
  end if;
  return old;
end;
$$;

drop trigger if exists trg_ledger_guard_last_member on public.ledger_members;
create trigger trg_ledger_guard_last_member
  before delete on public.ledger_members
  for each row execute function public.ledger_guard_last_member();

-- -----------------------------------------------------------------------------
-- 2. ledger_settings — 가계부 전역 설정 (싱글턴 1행)
-- -----------------------------------------------------------------------------
create table if not exists public.ledger_settings (
  id              smallint primary key default 1 check (id = 1),
  household_name  text not null default '우리 가계부' check (char_length(btrim(household_name)) between 1 and 60),
  month_start_day smallint not null default 1 check (month_start_day between 1 and 28),
  week_start_dow  smallint not null default 0 check (week_start_dow between 0 and 6), -- 0=일요일 ... 6=토요일
  currency        text not null default 'KRW' check (currency ~ '^[A-Z]{3}$'),
  timezone        text not null default 'Asia/Seoul',
  extra           jsonb not null default '{}'::jsonb, -- 태그 속성(색상·즐겨찾기·순서) · 태그 리포트 그룹 · 보조통화 · 문자 자동 이동 규칙(smsRoutes) 등 앱 확장 설정
  created_at      timestamptz not null default now(),
  updated_at      timestamptz not null default now()
);

-- v3(후속 보강) — 이미 만들어진 ledger_settings 에도 extra 컬럼을 멱등 추가
-- (앱은 이 컬럼이 없는 v1 DB에서도 자동 감지해 localStorage fallback 으로 동작한다)
alter table public.ledger_settings
  add column if not exists extra jsonb not null default '{}'::jsonb;

comment on column public.ledger_settings.month_start_day is '월 시작일(1~28). 1이면 달력 월 기준, 25이면 매월 25일~다음달 24일이 한 달.';
comment on column public.ledger_settings.week_start_dow is '주 시작 요일. 0=일요일, 1=월요일 ... 6=토요일.';
comment on column public.ledger_settings.extra is '앱 확장 설정 JSON: tagMeta(태그 색상·즐겨찾기·순서) · tagReports(리포트 그룹) · subCurrency(보조통화) · smsRoutes(문자 키워드→가계부 자동 이동 규칙) 등.';

-- -----------------------------------------------------------------------------
-- 3. ledger_books — 가계부 (소은가게부 / 고정지출 / 은호 / 소이)
-- -----------------------------------------------------------------------------
create table if not exists public.ledger_books (
  id          uuid primary key default gen_random_uuid(),
  name        text not null unique check (char_length(btrim(name)) between 1 and 40),
  description text,
  color       text not null default '#0f766e',
  sort_order  smallint not null default 0,
  is_default  boolean not null default false,
  is_active   boolean not null default true,
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now()
);

-- 기본 가계부는 최대 1개
create unique index if not exists ledger_books_one_default_uidx
  on public.ledger_books (is_default) where is_default;

-- -----------------------------------------------------------------------------
-- 4. ledger_categories — 분류(대분류 / 소분류)
--    저축 대분류(parent_name = '저축') 아래 상조·청약·적금·연금저축은 kind = 'transfer'(화면 표시 '저축'),
--    is_savings_or_insurance = true 로 둔다. 저축 거래는 지출과 섞지 않고 따로 합산한다.
--    (기존 DB의 종신보험 → 적금 이관 등은 2026-12-24_savings_transfer_migration.sql 참고)
-- -----------------------------------------------------------------------------
create table if not exists public.ledger_categories (
  id                       uuid primary key default gen_random_uuid(),
  book_id                  uuid references public.ledger_books(id) on delete cascade, -- null = 모든 가계부 공통
  parent_name              text not null default '기타' check (char_length(btrim(parent_name)) between 1 and 40),
  name                     text not null check (char_length(btrim(name)) between 1 and 40),
  kind                     text not null default 'expense' check (kind in ('expense', 'income', 'transfer', 'both')),
  is_savings_or_insurance  boolean not null default false,
  color                    text,
  icon                     text,
  sort_order               smallint not null default 0,
  is_active                boolean not null default true,
  created_at               timestamptz not null default now(),
  updated_at               timestamptz not null default now()
);

create unique index if not exists ledger_categories_unique_name_uidx
  on public.ledger_categories (
    coalesce(book_id, '00000000-0000-0000-0000-000000000000'::uuid),
    parent_name,
    name
  );
create index if not exists ledger_categories_book_idx on public.ledger_categories (book_id);

-- -----------------------------------------------------------------------------
-- 5. ledger_assets — 계좌 / 보유 자산
-- -----------------------------------------------------------------------------
create table if not exists public.ledger_assets (
  id              uuid primary key default gen_random_uuid(),
  name            text not null unique check (char_length(btrim(name)) between 1 and 60),
  asset_type      text not null default 'bank_account'
                  check (asset_type in ('bank_account', 'cash', 'savings', 'investment', 'card_settlement', 'other')),
  institution     text,
  account_masked  text,
  initial_balance numeric(14, 2) not null default 0,
  currency        text not null default 'KRW' check (currency ~ '^[A-Z]{3}$'),
  is_active       boolean not null default true,
  sort_order      smallint not null default 0,
  memo            text,
  created_at      timestamptz not null default now(),
  updated_at      timestamptz not null default now()
);

comment on column public.ledger_assets.initial_balance is '기준 잔액. 현재 잔액 = initial_balance + 수입 - 지출 + 이체입금 - 이체출금(앱에서 계산).';

-- -----------------------------------------------------------------------------
-- 6. ledger_cards — 카드(실적 관리) + 즉시결제 정산판 지원 플래그
--    예: 은호네이버 / 은호에너지 / 은호롯데  -> is_instant_settlement = true
-- -----------------------------------------------------------------------------
create table if not exists public.ledger_cards (
  id                     uuid primary key default gen_random_uuid(),
  name                   text not null unique check (char_length(btrim(name)) between 1 and 60),
  issuer                 text, -- 신한 / 삼성 / 현대 / KB국민 / 롯데 / NH농협 / 하나 / 우리 / 네이버페이 ...
  card_type              text not null default 'credit' check (card_type in ('credit', 'debit', 'prepaid', 'instant')),
  last4                  text check (last4 is null or last4 ~ '^[0-9]{4}$'),
  default_book_id        uuid references public.ledger_books(id) on delete set null, -- 문자 인식 시 기본 귀속 가계부
  credit_limit           numeric(14, 2),
  monthly_target_amount  numeric(14, 2) not null default 0 check (monthly_target_amount >= 0), -- 월 실적 기준 금액
  performance_start_day  smallint not null default 1 check (performance_start_day between 1 and 31),
  payment_day            smallint check (payment_day between 1 and 31),
  is_instant_settlement  boolean not null default false, -- 즉시결제 정산판 대상 여부
  settlement_asset_id    uuid references public.ledger_assets(id) on delete set null, -- 즉시결제 출금 계좌
  settlement_day         smallint check (settlement_day between 1 and 31),
  color                  text not null default '#334155',
  memo                   text,
  sort_order             smallint not null default 0,
  is_active              boolean not null default true,
  created_at             timestamptz not null default now(),
  updated_at             timestamptz not null default now()
);

-- -----------------------------------------------------------------------------
-- 7. ledger_recurring_rules — 고정 금액 관리(매월 반복)
-- -----------------------------------------------------------------------------
create table if not exists public.ledger_recurring_rules (
  id              uuid primary key default gen_random_uuid(),
  book_id         uuid not null references public.ledger_books(id) on delete cascade,
  name            text not null check (char_length(btrim(name)) between 1 and 80),
  kind            text not null default 'expense' check (kind in ('income', 'expense', 'transfer')),
  amount          numeric(14, 2) not null check (amount > 0),
  category_id     uuid references public.ledger_categories(id) on delete set null,
  asset_id        uuid references public.ledger_assets(id) on delete set null,
  to_asset_id     uuid references public.ledger_assets(id) on delete set null,
  card_id         uuid references public.ledger_cards(id) on delete set null,
  day_of_month    smallint not null check (day_of_month between 1 and 31),
  interval_months smallint not null default 1 check (interval_months between 1 and 24),
  start_month     date not null default date_trunc('month', now())::date
                  check (start_month = date_trunc('month', start_month)::date),
  end_month       date check (end_month is null or (end_month = date_trunc('month', end_month)::date and end_month >= start_month)),
  auto_post       boolean not null default false, -- true면 매월 자동 반영(2차: pg_cron / Edge Function)
  tags            text[] not null default '{}',
  memo            text,
  is_active       boolean not null default true,
  created_at      timestamptz not null default now(),
  updated_at      timestamptz not null default now()
);
create index if not exists ledger_recurring_rules_book_idx on public.ledger_recurring_rules (book_id);

-- -----------------------------------------------------------------------------
-- 8. ledger_import_batches — Excel 이관/복원 배치(롤백 단위)
-- -----------------------------------------------------------------------------
create table if not exists public.ledger_import_batches (
  id             uuid primary key default gen_random_uuid(),
  file_name      text not null,
  source         text not null default 'hansseu_excel'
                 check (source in ('couple_ledger_backup', 'hansseu_excel', 'other')),
  row_count      integer not null default 0 check (row_count >= 0),
  inserted_count integer not null default 0 check (inserted_count >= 0),
  skipped_count  integer not null default 0 check (skipped_count >= 0),
  error_count    integer not null default 0 check (error_count >= 0),
  status         text not null default 'completed'
                 check (status in ('preview', 'committing', 'completed', 'failed', 'rolled_back')),
  options        jsonb not null default '{}'::jsonb,
  error_summary  jsonb not null default '[]'::jsonb,
  created_by     uuid default auth.uid() references auth.users(id) on delete set null,
  created_at     timestamptz not null default now(),
  rolled_back_at timestamptz
);

-- -----------------------------------------------------------------------------
-- 9. ledger_transactions — 거래 내역 (수입 / 지출 / 이체)
-- -----------------------------------------------------------------------------
create table if not exists public.ledger_transactions (
  id                    uuid primary key default gen_random_uuid(),
  book_id               uuid not null references public.ledger_books(id) on delete restrict,
  txn_date              date not null,
  txn_time              time,
  kind                  text not null check (kind in ('income', 'expense', 'transfer')),
  amount                numeric(14, 2) not null check (amount > 0),
  category_id           uuid references public.ledger_categories(id) on delete set null,
  asset_id              uuid references public.ledger_assets(id) on delete set null,   -- 출금/입금 계좌
  to_asset_id           uuid references public.ledger_assets(id) on delete set null,   -- 이체 도착 계좌
  card_id               uuid references public.ledger_cards(id) on delete set null,
  merchant              text,
  memo                  text,
  tags                  text[] not null default '{}',
  is_instant_settlement boolean not null default false,   -- 즉시결제 건 여부
  settlement_status     text not null default 'none' check (settlement_status in ('none', 'unsettled', 'settled')),
  settled_date          date,
  recurring_rule_id     uuid references public.ledger_recurring_rules(id) on delete set null,
  source                text not null default 'manual' check (source in ('manual', 'sms', 'excel_import', 'recurring')),
  ingest_hash           text,                              -- 중복 방지 해시(SHA-256). 수동 입력은 null
  raw_sms               text,                              -- 문자 원문
  import_batch_id       uuid references public.ledger_import_batches(id) on delete set null,
  created_by            uuid default auth.uid() references auth.users(id) on delete set null,
  created_at            timestamptz not null default now(),
  updated_at            timestamptz not null default now(),
  -- 저축(kind='transfer')은 도착 계좌(to_asset_id)가 선택 사항이다. 출금·도착을 둘 다 골랐을 때만 서로 달라야 한다.
  -- (기존 DB에 남아 있는 'to_asset_id is not null' 제약은 2026-12-24_savings_transfer_migration.sql 로 해제한다)
  constraint ledger_transactions_transfer_target_chk
    check (kind <> 'transfer' or to_asset_id is null or asset_id is null or to_asset_id <> asset_id),
  constraint ledger_transactions_settlement_flag_chk
    check (
      (is_instant_settlement and settlement_status in ('unsettled', 'settled'))
      or (not is_instant_settlement and settlement_status = 'none')
    ),
  constraint ledger_transactions_settled_date_chk
    check (settlement_status <> 'settled' or settled_date is not null)
);

create unique index if not exists ledger_transactions_ingest_hash_uidx
  on public.ledger_transactions (ingest_hash) where ingest_hash is not null;
create index if not exists ledger_transactions_book_date_idx
  on public.ledger_transactions (book_id, txn_date desc, txn_time desc nulls last);
create index if not exists ledger_transactions_date_idx
  on public.ledger_transactions (txn_date desc);
create index if not exists ledger_transactions_category_idx
  on public.ledger_transactions (category_id);
create index if not exists ledger_transactions_card_idx
  on public.ledger_transactions (card_id) where card_id is not null;
create index if not exists ledger_transactions_tags_gin_idx
  on public.ledger_transactions using gin (tags);
create index if not exists ledger_transactions_settlement_idx
  on public.ledger_transactions (card_id, settlement_status) where is_instant_settlement;
create index if not exists ledger_transactions_import_batch_idx
  on public.ledger_transactions (import_batch_id) where import_batch_id is not null;

-- 9-1. 실제 함쓰가계부 20컬럼 참고 필드(할부/보조통화/등록자) — 여러 번 실행해도 안전하게 멱등 추가
--      (앱은 이 컬럼들이 없는 v1 DB에서도 자동으로 감지해 기본 컬럼만으로 동작한다)
alter table public.ledger_transactions
  add column if not exists installment_label text,
  add column if not exists sub_currency text,
  add column if not exists sub_rate numeric(14, 4),
  add column if not exists sub_amount numeric(14, 4),
  add column if not exists registrant text;

-- -----------------------------------------------------------------------------
-- 10. ledger_budgets — 월 예산 (book/category null = 전체 범위)
-- -----------------------------------------------------------------------------
create table if not exists public.ledger_budgets (
  id           uuid primary key default gen_random_uuid(),
  book_id      uuid references public.ledger_books(id) on delete cascade,      -- null = 모든 가계부 공통
  category_id  uuid references public.ledger_categories(id) on delete cascade, -- null = 총 예산
  budget_month date not null check (budget_month = date_trunc('month', budget_month)::date),
  amount       numeric(14, 2) not null check (amount >= 0),
  memo         text,
  created_at   timestamptz not null default now(),
  updated_at   timestamptz not null default now()
);

create unique index if not exists ledger_budgets_unique_scope_uidx
  on public.ledger_budgets (
    budget_month,
    coalesce(book_id, '00000000-0000-0000-0000-000000000000'::uuid),
    coalesce(category_id, '00000000-0000-0000-0000-000000000000'::uuid)
  );

-- -----------------------------------------------------------------------------
-- 11. ledger_sms_rules — 문자 인식 규칙
--     rule_type = 'exclude' : pattern 이 포함/일치하면 그 문자는 인식하지 않음 (예: 정수기)
--     rule_type = 'replace' : pattern 을 replacement 로 치환한 뒤 파싱 (예: "(주)코웨이정수기" -> "정수기")
-- -----------------------------------------------------------------------------
create table if not exists public.ledger_sms_rules (
  id          uuid primary key default gen_random_uuid(),
  name        text not null default '' check (char_length(name) <= 80),
  rule_type   text not null check (rule_type in ('exclude', 'replace')),
  match_mode  text not null default 'contains' check (match_mode in ('contains', 'regex', 'prefix')),
  pattern     text not null check (char_length(pattern) between 1 and 200),
  replacement text not null default '' check (char_length(replacement) <= 200),
  target_field text not null default 'raw' check (target_field in ('raw', 'merchant', 'memo')),
  priority    smallint not null default 100, -- 낮을수록 먼저 적용
  is_active   boolean not null default true,
  note        text,
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now()
);
create index if not exists ledger_sms_rules_active_idx
  on public.ledger_sms_rules (is_active, priority, created_at);

-- -----------------------------------------------------------------------------
-- 12. ledger_todos / ledger_memos — 할 일 / 메모
-- -----------------------------------------------------------------------------
create table if not exists public.ledger_todos (
  id         uuid primary key default gen_random_uuid(),
  book_id    uuid references public.ledger_books(id) on delete set null,
  title      text not null check (char_length(btrim(title)) between 1 and 120),
  due_date   date,
  priority   smallint not null default 2 check (priority between 1 and 3), -- 1=높음 2=보통 3=낮음
  is_done    boolean not null default false,
  done_at    timestamptz,
  tags       text[] not null default '{}',
  memo       text,
  created_by uuid default auth.uid() references auth.users(id) on delete set null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index if not exists ledger_todos_due_idx on public.ledger_todos (is_done, due_date);

create table if not exists public.ledger_memos (
  id         uuid primary key default gen_random_uuid(),
  book_id    uuid references public.ledger_books(id) on delete set null,
  title      text check (title is null or char_length(title) <= 120),
  body       text not null default '',
  is_pinned  boolean not null default false,
  color      text,
  tags       text[] not null default '{}',
  created_by uuid default auth.uid() references auth.users(id) on delete set null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index if not exists ledger_memos_pinned_idx on public.ledger_memos (is_pinned desc, created_at desc);

-- -----------------------------------------------------------------------------
-- 13. ledger_ingest_logs — 문자 자동 인식(Edge Function) 처리 기록
--     앱(멤버)은 읽기만 가능. 쓰기는 service_role(Edge Function)만.
-- -----------------------------------------------------------------------------
create table if not exists public.ledger_ingest_logs (
  id             uuid primary key default gen_random_uuid(),
  received_at    timestamptz not null default now(),
  sender         text,
  raw_text       text not null,
  ingest_hash    text,
  status         text not null check (status in ('inserted', 'duplicate', 'excluded', 'parse_failed', 'canceled', 'error')),
  message        text,
  matched_rule_id uuid references public.ledger_sms_rules(id) on delete set null,
  transaction_id uuid references public.ledger_transactions(id) on delete set null,
  parsed         jsonb,
  created_at     timestamptz not null default now()
);
create index if not exists ledger_ingest_logs_created_idx on public.ledger_ingest_logs (created_at desc);
create index if not exists ledger_ingest_logs_hash_idx on public.ledger_ingest_logs (ingest_hash);

-- -----------------------------------------------------------------------------
-- 14. updated_at 트리거 일괄 부착
-- -----------------------------------------------------------------------------
do $$
declare
  t text;
begin
  foreach t in array array[
    'ledger_settings', 'ledger_books', 'ledger_categories', 'ledger_assets', 'ledger_cards',
    'ledger_recurring_rules', 'ledger_transactions', 'ledger_budgets', 'ledger_sms_rules',
    'ledger_todos', 'ledger_memos'
  ]
  loop
    execute format('drop trigger if exists trg_%1$s_updated_at on public.%1$I', t);
    execute format(
      'create trigger trg_%1$s_updated_at before update on public.%1$I
       for each row execute function public.ledger_set_updated_at()', t);
  end loop;
end $$;

-- =============================================================================
-- 15. 권한(GRANT) — anon 완전 차단, authenticated 는 RLS 와 함께만
--     주의: 기존 프로젝트의 다른 테이블에는 손대지 않도록 ledger_* 만 명시한다.
-- =============================================================================
revoke all on table
  public.ledger_members,
  public.ledger_settings,
  public.ledger_books,
  public.ledger_categories,
  public.ledger_assets,
  public.ledger_cards,
  public.ledger_recurring_rules,
  public.ledger_import_batches,
  public.ledger_transactions,
  public.ledger_budgets,
  public.ledger_sms_rules,
  public.ledger_todos,
  public.ledger_memos,
  public.ledger_ingest_logs
from anon;

revoke all on table
  public.ledger_members,
  public.ledger_settings,
  public.ledger_books,
  public.ledger_categories,
  public.ledger_assets,
  public.ledger_cards,
  public.ledger_recurring_rules,
  public.ledger_import_batches,
  public.ledger_transactions,
  public.ledger_budgets,
  public.ledger_sms_rules,
  public.ledger_todos,
  public.ledger_memos,
  public.ledger_ingest_logs
from authenticated;

grant select, insert, update, delete on table
  public.ledger_members,
  public.ledger_settings,
  public.ledger_books,
  public.ledger_categories,
  public.ledger_assets,
  public.ledger_cards,
  public.ledger_recurring_rules,
  public.ledger_import_batches,
  public.ledger_transactions,
  public.ledger_budgets,
  public.ledger_sms_rules,
  public.ledger_todos,
  public.ledger_memos
to authenticated;

-- 처리 로그는 멤버도 조회만 가능(감사 기록 보호)
grant select on table public.ledger_ingest_logs to authenticated;

-- service_role(Edge Function / 관리 작업)은 RLS 우회 + 전체 권한
grant all on table
  public.ledger_members,
  public.ledger_settings,
  public.ledger_books,
  public.ledger_categories,
  public.ledger_assets,
  public.ledger_cards,
  public.ledger_recurring_rules,
  public.ledger_import_batches,
  public.ledger_transactions,
  public.ledger_budgets,
  public.ledger_sms_rules,
  public.ledger_todos,
  public.ledger_memos,
  public.ledger_ingest_logs
to service_role;

-- =============================================================================
-- 16. RLS 활성화 + 정책
--     * 모든 ledger_* 테이블: ROW LEVEL SECURITY ENABLE
--     * 정책 대상은 authenticated + ledger_is_member() 뿐.
--     * anon 은 GRANT 자체가 없어 정책도 필요 없음(이중 차단).
-- =============================================================================
alter table public.ledger_members          enable row level security;
alter table public.ledger_settings         enable row level security;
alter table public.ledger_books            enable row level security;
alter table public.ledger_categories       enable row level security;
alter table public.ledger_assets           enable row level security;
alter table public.ledger_cards            enable row level security;
alter table public.ledger_recurring_rules  enable row level security;
alter table public.ledger_import_batches   enable row level security;
alter table public.ledger_transactions     enable row level security;
alter table public.ledger_budgets          enable row level security;
alter table public.ledger_sms_rules        enable row level security;
alter table public.ledger_todos            enable row level security;
alter table public.ledger_memos            enable row level security;
alter table public.ledger_ingest_logs      enable row level security;

-- 16-1. ledger_members: 멤버는 조회/추가/수정 가능, 삭제는 본인 외 멤버만(마지막 멤버 삭제는 트리거가 차단)
drop policy if exists ledger_members_select on public.ledger_members;
create policy ledger_members_select on public.ledger_members
  for select to authenticated
  using (public.ledger_is_member());

drop policy if exists ledger_members_insert on public.ledger_members;
create policy ledger_members_insert on public.ledger_members
  for insert to authenticated
  with check (public.ledger_is_member());

drop policy if exists ledger_members_update on public.ledger_members;
create policy ledger_members_update on public.ledger_members
  for update to authenticated
  using (public.ledger_is_member())
  with check (public.ledger_is_member());

drop policy if exists ledger_members_delete on public.ledger_members;
create policy ledger_members_delete on public.ledger_members
  for delete to authenticated
  using (public.ledger_is_member() and user_id <> auth.uid());

-- 16-2. 데이터 테이블 공통: 허가된 멤버만 전체 CRUD
do $$
declare
  t text;
begin
  foreach t in array array[
    'ledger_settings', 'ledger_books', 'ledger_categories', 'ledger_assets', 'ledger_cards',
    'ledger_recurring_rules', 'ledger_import_batches', 'ledger_transactions', 'ledger_budgets',
    'ledger_sms_rules', 'ledger_todos', 'ledger_memos'
  ]
  loop
    execute format('drop policy if exists %1$I on public.%2$I', t || '_member_all', t);
    execute format(
      'create policy %1$I on public.%2$I
         for all to authenticated
         using (public.ledger_is_member())
         with check (public.ledger_is_member())', t || '_member_all', t);
  end loop;
end $$;

-- 16-3. ledger_ingest_logs: 멤버는 SELECT 만 (INSERT/UPDATE/DELETE 는 service_role 전용)
drop policy if exists ledger_ingest_logs_select on public.ledger_ingest_logs;
create policy ledger_ingest_logs_select on public.ledger_ingest_logs
  for select to authenticated
  using (public.ledger_is_member());

-- =============================================================================
-- 17. 초기 시드 (멱등)
-- =============================================================================

-- 17-1. 설정 1행
insert into public.ledger_settings (id, household_name, month_start_day, week_start_dow, currency)
values (1, '우리 가계부', 1, 0, 'KRW')
on conflict (id) do nothing;

-- 17-2. 가계부 4개 (고정 UUID: 앱/문서에서 참조하기 쉽게)
insert into public.ledger_books (id, name, description, color, sort_order, is_default) values
  ('11111111-1111-4111-8111-111111111101', '소은가게부', '부부 공용 생활비 가계부', '#0f766e', 1, true),
  ('11111111-1111-4111-8111-111111111102', '고정지출',   '매월 반복되는 고정비/보험/저축', '#b45309', 2, false),
  ('11111111-1111-4111-8111-111111111103', '은호',       '은호 개인 가계부', '#4338ca', 3, false),
  ('11111111-1111-4111-8111-111111111104', '소이',       '소이 개인 가계부', '#be185d', 4, false)
on conflict (name) do nothing;

-- 17-3. 기본 분류 (모든 가계부 공통, book_id = null)
insert into public.ledger_categories (parent_name, name, kind, is_savings_or_insurance, sort_order) values
  -- 수입
  ('수입', '급여',       'income', false, 10),
  ('수입', '상여금',     'income', false, 11),
  ('수입', '부수입',     'income', false, 12),
  ('수입', '금융수익',   'income', false, 13),
  ('수입', '기타수입',   'income', false, 14),
  -- 식비
  ('식비', '마트·장보기', 'expense', false, 20),
  ('식비', '외식',        'expense', false, 21),
  ('식비', '배달·간편식', 'expense', false, 22),
  ('식비', '카페·간식',   'expense', false, 23),
  -- 생활
  ('생활', '통신비',      'expense', false, 30),
  ('생활', '공과금',      'expense', false, 31),
  ('생활', '생필품',      'expense', false, 32),
  ('생활', '정수기·렌탈', 'expense', false, 33),
  ('생활', '구독서비스',  'expense', false, 34),
  -- 주거
  ('주거', '월세',          'expense', false, 40),
  ('주거', '관리비',        'expense', false, 41),
  ('주거', '수리·인테리어', 'expense', false, 42),
  -- 교통
  ('교통', '주유',       'expense', false, 50),
  ('교통', '대중교통',   'expense', false, 51),
  ('교통', '택시',       'expense', false, 52),
  ('교통', '자동차유지', 'expense', false, 53),
  -- 육아
  ('육아', '기저귀·분유', 'expense', false, 60),
  ('육아', '아동용품',    'expense', false, 61),
  ('육아', '병원·접종',   'expense', false, 62),
  ('육아', '교육·놀이',   'expense', false, 63),
  -- 의료·건강
  ('의료·건강', '병원',           'expense', false, 70),
  ('의료·건강', '약국',           'expense', false, 71),
  ('의료·건강', '건강기능식품',   'expense', false, 72),
  -- 문화·여가
  ('문화·여가', '구독·OTT', 'expense', false, 80),
  ('문화·여가', '여행',     'expense', false, 81),
  ('문화·여가', '취미',     'expense', false, 82),
  -- 의류·미용
  ('의류·미용', '의류', 'expense', false, 90),
  ('의류·미용', '미용', 'expense', false, 91),
  -- 경조사
  ('경조사', '축의·조의', 'expense', false, 100),
  ('경조사', '선물',      'expense', false, 101),
  -- 보험 (종신보험은 저축성으로 분리)
  ('보험', '종신보험',      'expense', true, 110),
  ('보험', '실손·건강보험', 'expense', false, 111),
  ('보험', '자동차보험',    'expense', false, 112),
  -- 저축 (화면 표시 '저축' — DB kind='transfer', is_savings_or_insurance=true)
  ('저축', '상조',      'transfer', true, 119),
  ('저축', '적금',      'transfer', true, 120),
  ('저축', '청약',      'transfer', true, 121),
  ('저축', '연금저축',  'transfer', true, 122),
  -- 세금·공과
  ('세금·공과', '세금',        'expense', false, 130),
  ('세금·공과', '벌금·과태료', 'expense', false, 131),
  -- 기타
  ('기타', '기타지출', 'expense', false, 140)
on conflict do nothing;

-- 17-4. 카드 3개 — 은호네이버 / 은호에너지 / 은호롯데 (즉시결제 정산판 대상)
--   * 은호네이버의 issuer '네이버페이'는 카드 브랜드 표기다. 실제 승인 문자는 '현대 네이버 승인'으로
--     오며, parser.ts/app.js 의 카드 매칭은 제휴/서브카드명('네이버')을 우선해 이 카드를 정확히 찾는다.
insert into public.ledger_cards
  (id, name, issuer, card_type, default_book_id, monthly_target_amount, is_instant_settlement, color, sort_order)
values
  ('22222222-2222-4222-8222-222222222201', '은호네이버', '네이버페이', 'instant', '11111111-1111-4111-8111-111111111103', 0,    true, '#03c75a', 1),
  ('22222222-2222-4222-8222-222222222202', '은호에너지', '기타',       'instant', '11111111-1111-4111-8111-111111111103', 0,    true, '#f59e0b', 2),
  ('22222222-2222-4222-8222-222222222203', '은호롯데',   '롯데',       'instant', '11111111-1111-4111-8111-111111111103', 300000, true, '#dc2626', 3)
on conflict (name) do nothing;

-- 17-5. 기본 문자 규칙 예시 — 제외 키워드 '정수기'
insert into public.ledger_sms_rules (name, rule_type, match_mode, pattern, replacement, target_field, priority, is_active, note)
select '정수기 렌탈 문자 제외', 'exclude', 'contains', '정수기', '', 'raw', 10, true, '정수기 렌탈 결제 문자는 가계부에 자동 반영하지 않음'
where not exists (
  select 1 from public.ledger_sms_rules r
  where r.rule_type = 'exclude' and r.pattern = '정수기'
);

-- =============================================================================
-- 18. 최초 멤버(부부) 등록 — 아래 주석을 풀고 <uuid> 를 실제 값으로 바꿔 1회 실행
--     Supabase Dashboard > Authentication > Users 에서 각 계정의 User UID 확인.
-- =============================================================================
-- select id, email, created_at from auth.users order by created_at desc;
--
-- insert into public.ledger_members (user_id, display_name, role) values
--   ('<소이 auth.users.id>', '소이', 'owner'),
--   ('<은호 auth.users.id>', '은호', 'member')
-- on conflict (user_id) do update
--   set display_name = excluded.display_name, role = excluded.role, is_active = true;
--
-- (선택) 부부 중 한 명만 먼저 등록해 쓰다가, 위 INSERT 한 줄을 SQL Editor(postgres 롤)에서
-- 실행해 상대를 추가한다. anon 키만 가진 외부인은 ledger_members 에 자신을 추가할 수 없다.

-- =============================================================================
-- 19. Supabase Realtime(postgres_changes) 활성화 — 멱등(idempotent)
--     * Supabase Dashboard > Database > Publications 의 supabase_realtime 에
--       앱이 동기화하는 ledger_* 13개 테이블을 추가한다.
--     * SQL Editor(postgres 롤)에서 이 블록(또는 파일 전체)을 1회 실행하면 된다.
--     * 이미 publication 에 포함된 테이블은 건너뛰므로 여러 번 실행해도 안전하다.
--     * publication 이 없는 프로젝트(PGlite 등 로컬 테스트)에서는 직접 만든 뒤 추가한다.
--     * Realtime 이벤트도 RLS 를 따른다(허가된 멤버만 수신). 앱은 이벤트가 오면
--       전체를 REST 로 다시 읽어 최신 상태로 맞춘다(refreshFromSupabase).
-- =============================================================================
do $$
declare
  t text;
  has_pub boolean;
begin
  select exists (select 1 from pg_publication where pubname = 'supabase_realtime') into has_pub;
  if not has_pub then
    begin
      create publication supabase_realtime;
    exception
      when insufficient_privilege or feature_not_supported then
        raise notice 'supabase_realtime publication 을 만들 수 없어 Realtime 활성화를 건너뜁니다.';
        return;
    end;
  end if;
  foreach t in array array[
    'ledger_settings', 'ledger_books', 'ledger_categories', 'ledger_assets', 'ledger_cards',
    'ledger_recurring_rules', 'ledger_import_batches', 'ledger_transactions', 'ledger_budgets',
    'ledger_sms_rules', 'ledger_todos', 'ledger_memos', 'ledger_members'
  ]
  loop
    if exists (
      select 1 from pg_publication_tables
      where pubname = 'supabase_realtime' and schemaname = 'public' and tablename = t
    ) then
      continue; -- 이미 publication 에 포함된 테이블은 건너뜀
    end if;
    execute format('alter publication supabase_realtime add table public.%I', t);
  end loop;
end $$;

-- =============================================================================
-- 끝. 설계 메모
--   * 수입(kind='income') · 지출(kind='expense') · 저축(kind='transfer')은 각각 따로 합산해 표시한다.
--     저축 대분류(상조·청약·적금·연금저축 등)는 kind='transfer' · is_savings_or_insurance=true 이고,
--     앱에서는 '저축'으로 표시하며 지출 합계와 달력 빨간색 표기에서 제외한다.
--   * 즉시결제(은호네이버/은호에너지/은호롯데): cards.is_instant_settlement = true 인 카드로
--     결제된 거래는 transactions.is_instant_settlement = true, settlement_status='unsettled' 로
--     생성되고, 정산판에서 '정산 완료' 처리 시 settlement_status='settled', settled_date=오늘.
--   * SMS 중복 방지: ingest_hash = SHA-256(정규화된 원문). unique index 로 2차 방어.
--   * Excel 이관 롤백: transactions.import_batch_id -> ledger_import_batches.id.
-- =============================================================================
