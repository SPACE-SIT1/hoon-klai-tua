-- Apply to an isolated member project after review; never run on production as a test.
begin;
create table if not exists public.member_workspaces (
  user_id uuid primary key references auth.users(id) on delete cascade,
  data jsonb not null default '{}'::jsonb check (jsonb_typeof(data) = 'object' and octet_length(data::text) <= 262144),
  updated_at timestamptz not null default now()
);
-- A fresh revision prevents two stale clients silently overwriting each other.
alter table public.member_workspaces add column if not exists version uuid not null default gen_random_uuid();
create table if not exists public.member_portfolios (
  user_id uuid not null references auth.users(id) on delete cascade,
  symbol text not null check (symbol in ('CPALL','ADVANC','BJC','OSP','MINT')),
  shares integer not null check (shares between 1 and 10000000),
  note text not null default '' check (length(note) <= 500),
  updated_at timestamptz not null default now(),
  primary key (user_id, symbol)
);
create table if not exists public.member_stock_votes (
  user_id uuid not null references auth.users(id) on delete cascade,
  stock_id text not null check (stock_id in ('cpaxt','or','true','ptt')),
  created_at timestamptz not null default now(),
  primary key (user_id, stock_id)
);
alter table public.member_workspaces enable row level security;
alter table public.member_portfolios enable row level security;
alter table public.member_stock_votes enable row level security;
revoke all on public.member_workspaces, public.member_portfolios, public.member_stock_votes from public, anon;
grant select, insert, update, delete on public.member_workspaces, public.member_portfolios, public.member_stock_votes to authenticated;
-- A signed JWT can outlive sign-out; require a current Auth session for every member row.
create or replace function public.member_live_session()
returns boolean language sql stable security definer set search_path = '' as $$
  select exists (select 1 from auth.sessions s where s.id::text = auth.jwt()->>'session_id' and s.user_id = auth.uid());
$$;
revoke all on function public.member_live_session() from public, anon;
grant execute on function public.member_live_session() to authenticated;
drop policy if exists member_workspaces_owner on public.member_workspaces;
create policy member_workspaces_owner on public.member_workspaces for all to authenticated using (auth.uid() = user_id and public.member_live_session()) with check (auth.uid() = user_id and public.member_live_session());
drop policy if exists member_portfolios_owner on public.member_portfolios;
create policy member_portfolios_owner on public.member_portfolios for all to authenticated using (auth.uid() = user_id and public.member_live_session()) with check (auth.uid() = user_id and public.member_live_session());
drop policy if exists member_stock_votes_owner on public.member_stock_votes;
create policy member_stock_votes_owner on public.member_stock_votes for all to authenticated using (auth.uid() = user_id and public.member_live_session()) with check (auth.uid() = user_id and public.member_live_session());
-- Aggregate only: no user identifiers are returned.
create or replace function public.member_vote_counts()
returns table(stock_id text, votes bigint) language sql stable security definer set search_path = '' as $$
  select v.stock_id, count(*) from public.member_stock_votes v
  where exists (select 1 from auth.sessions s where s.id::text = auth.jwt()->>'session_id' and s.user_id = auth.uid()) group by v.stock_id;
$$;
revoke all on function public.member_vote_counts() from public, anon;
grant execute on function public.member_vote_counts() to authenticated;
-- The password is verified inside the database, including for direct API calls.
-- Attempts are serialized and limited per account; failures return without raising
-- so the counter is committed. No client role can read or change the counter.
create table if not exists public.member_delete_attempts (
  user_id uuid primary key references auth.users(id) on delete cascade,
  attempts integer not null default 0,
  window_start timestamptz not null default now()
);
alter table public.member_delete_attempts enable row level security;
revoke all on public.member_delete_attempts from public, anon, authenticated;
drop function if exists public.member_delete_account();
create or replace function public.member_delete_account(p_password text)
returns text language plpgsql security definer set search_path = '' as $$
declare
  uid uuid := auth.uid();
  sid uuid;
  password_hash text;
  failures integer;
  started timestamptz;
begin
  if uid is null then raise exception 'authentication required' using errcode = '42501'; end if;
  begin
    sid := (auth.jwt()->>'session_id')::uuid;
  exception when others then raise exception 'authentication required' using errcode = '42501'; end;
  if sid is null or not exists (select 1 from auth.sessions where id = sid and user_id = uid) then
    raise exception 'authentication required' using errcode = '42501';
  end if;
  insert into public.member_delete_attempts(user_id) values (uid) on conflict do nothing;
  select attempts, window_start into failures, started from public.member_delete_attempts where user_id = uid for update;
  if started <= now() - interval '15 minutes' then
    failures := 0;
    update public.member_delete_attempts set attempts = 0, window_start = now() where user_id = uid;
  end if;
  if failures >= 5 then return 'rate_limited'; end if;
  select encrypted_password into password_hash from auth.users where id = uid;
  if p_password is null or octet_length(p_password) > 1024 or password_hash is null
     or extensions.crypt(p_password, password_hash) is distinct from password_hash then
    update public.member_delete_attempts set attempts = attempts + 1 where user_id = uid;
    return 'invalid_credentials';
  end if;
  delete from auth.users where id = uid;
  if not found then raise exception 'account not found' using errcode = '42501'; end if;
  return 'deleted';
end;
$$;
revoke all on function public.member_delete_account(text) from public, anon;
grant execute on function public.member_delete_account(text) to authenticated;
commit;
