-- 기존 결제 테이블 및 기존 데이터는 변경하지 않습니다.
begin;
create table if not exists public.phyart_paymanager_admins (
 user_id uuid primary key references auth.users(id) on delete cascade,
 enabled boolean not null default true
);
create table if not exists public.phyart_subscribe_catalog (
 id integer primary key check (id=1), revision bigint not null default 1 check(revision>0),
 periods jsonb not null check(jsonb_typeof(periods)='array'),
 products jsonb not null default '[]'::jsonb check(jsonb_typeof(products)='array'),
 "selectionMode" text not null default 'single' check("selectionMode" in ('single','multiple')),
 updated_by uuid references auth.users(id) on delete set null
);
insert into public.phyart_subscribe_catalog(id,periods) values (1,'[{"mm":1,"days":49000},{"mm":3,"days":147000},{"mm":6,"days":294000},{"mm":12,"days":588000}]') on conflict(id) do nothing;
create table if not exists public.phyart_subscribe_orders (
 order_no text primary key, metadata jsonb not null, created_at timestamptz not null default now(),
 status text not null default 'PENDING' check(status in ('PENDING','WAITING_DEPOSIT','PAID')),
 receipt_id text unique
);
alter table public.phyart_paymanager_admins enable row level security;
alter table public.phyart_subscribe_catalog enable row level security;
alter table public.phyart_subscribe_orders enable row level security;
revoke all on public.phyart_paymanager_admins,public.phyart_subscribe_catalog,public.phyart_subscribe_orders from anon,authenticated;
grant select,insert,update,delete on public.phyart_paymanager_admins,public.phyart_subscribe_catalog,public.phyart_subscribe_orders to service_role;
commit;
-- 사용자 등록 예시: 인증 사용자 UUID를 확인하고 별도 실행
-- insert into public.phyart_paymanager_admins(user_id) values ('AUTH_USER_UUID') on conflict(user_id) do update set enabled=true;
