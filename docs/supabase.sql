-- Run once in Supabase → SQL Editor → New query → Run.
-- Anonymous usage events for the หุ้นใกล้ตัว website. No personal data, no question text.
create table if not exists public.events (
  id bigserial primary key,
  name text not null check (name in (
    'trial_start','stock_search','card_open','citation_open','ai_question',
    'lesson_complete','assessment_submit','offer_view','service_request','eopening_click')),
  session_id uuid not null,
  props jsonb not null default '{}'::jsonb,
  env text not null,
  created_at timestamptz not null default now()
);
create index if not exists events_env_created on public.events (env, created_at);

-- Only the website's server (secret key) may read or write. No public policies.
alter table public.events enable row level security;
revoke all on public.events from anon, authenticated;
grant select, insert on public.events to service_role;
grant usage, select on sequence public.events_id_seq to service_role;

-- Counts for the /stats page.
create or replace function public.event_stats(since timestamptz default '-infinity', target_env text default 'production')
returns table (name text, events bigint, sessions bigint)
language sql stable as $$
  select name, count(*), count(distinct session_id)
  from public.events
  where env = target_env and created_at >= since
  group by name
$$;
revoke all on function public.event_stats from public, anon, authenticated;
grant execute on function public.event_stats to service_role;
