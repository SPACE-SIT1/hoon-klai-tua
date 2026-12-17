-- P3 ขยายผล staging only. Do not apply to the production project.
-- Enforces strict per-user isolation via auth.uid() RLS.

create table if not exists public.p3_portfolios (
  user_id uuid not null references auth.users(id) on delete cascade,
  symbol text not null check (symbol in ('CPALL', 'ADVANC', 'BJC', 'OSP', 'MINT')),
  shares integer not null check (shares between 1 and 10000000),
  note text not null default '' check (length(note) <= 500),
  updated_at timestamptz not null default now(),
  primary key (user_id, symbol)
);

create table if not exists public.p3_programs (
  user_id uuid primary key references auth.users(id) on delete cascade,
  joined boolean not null default false,
  budget_seen boolean not null default false,
  referral_code text check (referral_code is null or length(trim(referral_code)) between 4 and 40),
  friends_count integer not null default 0 check (friends_count between 0 and 10000),
  customer_level text not null default 'free' check (customer_level in ('free', 'customer', 'starter', 'investor')),
  updated_at timestamptz not null default now()
);

alter table public.p3_portfolios enable row level security;
alter table public.p3_programs enable row level security;

revoke all on public.p3_portfolios, public.p3_programs from public, anon;
grant select, insert, update, delete on public.p3_portfolios, public.p3_programs to authenticated;

drop policy if exists p3_portfolios_owner on public.p3_portfolios;
create policy p3_portfolios_owner on public.p3_portfolios
  for all to authenticated
  using (auth.uid() = user_id)
  with check (auth.uid() = user_id);

drop policy if exists p3_programs_owner on public.p3_programs;
create policy p3_programs_owner on public.p3_programs
  for all to authenticated
  using (auth.uid() = user_id)
  with check (auth.uid() = user_id);

create or replace function public.p3_dashboard_summary() returns jsonb
language sql stable security definer set search_path = '' as $$
  select jsonb_build_object(
    'workspaces', (select count(*)::int from public.p2_workspaces),
    'bookings_total', (select count(*)::int from public.p2_expert_bookings),
    'bookings_open', (select count(*)::int from public.p2_expert_bookings where status in ('requested', 'accepted')),
    'stock_votes', (select count(*)::int from public.p2_stock_votes),
    'eopening_intents', (select count(*)::int from public.p2_eopening_intents),
    'program_joined', (select count(*)::int from public.p3_programs where joined = true),
    'portfolio_positions', (select count(*)::int from public.p3_portfolios)
  );
$$;

revoke all on function public.p3_dashboard_summary() from public;
grant execute on function public.p3_dashboard_summary() to anon, authenticated;

create or replace function public.p2_delete_my_data() returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  uid uuid := auth.uid();
begin
  if uid is null then
    raise exception 'authentication required';
  end if;
  delete from public.p3_portfolios where user_id = uid;
  delete from public.p3_programs where user_id = uid;
  delete from public.p2_eopening_intents where user_id = uid;
  delete from public.p2_stock_votes where user_id = uid;
  delete from public.p2_expert_bookings where user_id = uid;
  delete from public.p2_consent_logs where user_id = uid;
  delete from public.p2_alert_prefs where user_id = uid;
  delete from public.p2_workspaces where user_id = uid;
  return jsonb_build_object('deleted', true, 'user_id', uid);
end;
$$;

revoke all on function public.p2_delete_my_data() from public, anon;
grant execute on function public.p2_delete_my_data() to authenticated;
