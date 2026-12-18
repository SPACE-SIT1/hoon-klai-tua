-- Apply to an isolated member project after review; never run on production as a test.
begin;
create table if not exists public.member_workspaces (
  user_id uuid primary key references auth.users(id) on delete cascade,
  data jsonb not null default '{}'::jsonb check (jsonb_typeof(data) = 'object' and octet_length(data::text) <= 262144),
  updated_at timestamptz not null default now()
);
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
drop policy if exists member_workspaces_owner on public.member_workspaces;
create policy member_workspaces_owner on public.member_workspaces for all to authenticated using (auth.uid() = user_id) with check (auth.uid() = user_id);
drop policy if exists member_portfolios_owner on public.member_portfolios;
create policy member_portfolios_owner on public.member_portfolios for all to authenticated using (auth.uid() = user_id) with check (auth.uid() = user_id);
drop policy if exists member_stock_votes_owner on public.member_stock_votes;
create policy member_stock_votes_owner on public.member_stock_votes for all to authenticated using (auth.uid() = user_id) with check (auth.uid() = user_id);
-- Aggregate only: no user identifiers are returned.
create or replace function public.member_vote_counts()
returns table(stock_id text, votes bigint) language sql stable security definer set search_path = '' as $$
  select v.stock_id, count(*) from public.member_stock_votes v
  where auth.uid() is not null group by v.stock_id;
$$;
revoke all on function public.member_vote_counts() from public, anon;
grant execute on function public.member_vote_counts() to authenticated;
-- Only the authenticated owner can request deletion; rows cascade from auth.users.
-- Require a newly issued access token so the UI can reauthenticate first.
create or replace function public.member_delete_account()
returns void language plpgsql security definer set search_path = '' as $$
declare uid uuid := auth.uid(); issued_at bigint;
begin
  if uid is null then raise exception 'authentication required' using errcode = '42501'; end if;
  begin
    issued_at := (auth.jwt()->>'iat')::bigint;
  exception when others then raise exception 'fresh authentication required' using errcode = '42501'; end;
  if issued_at is null or issued_at > extract(epoch from now()) + 60
       or issued_at < extract(epoch from now()) - 300 then
    raise exception 'fresh authentication required' using errcode = '42501';
  end if;
  delete from auth.users where id = uid;
  if not found then raise exception 'account not found' using errcode = '42501'; end if;
end;
$$;
revoke all on function public.member_delete_account() from public, anon;
grant execute on function public.member_delete_account() to authenticated;
commit;
