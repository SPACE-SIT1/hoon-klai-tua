-- Run once in Supabase → SQL Editor → New query → Run.
-- Anonymous usage events for the หุ้นใกล้ตัว website. No personal data, no question text.
create table if not exists public.events (
  id bigserial primary key,
  name text not null check (name in (
    'trial_start','stock_search','card_open','citation_open','ai_question',
    'lesson_complete','assessment_submit','offer_view','service_request','eopening_click',
    'exercise_seen','exercise_start','exercise_compare','exercise_revise','exercise_complete','answer_report')),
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

-- ---------- Rate limits (added 12 Dec 2569) ----------
-- Run this part once too (it is safe to run the whole file again).
-- Counts calls per visitor per time window so one visitor cannot use up the Gemini quota
-- or flood the usage stats. The key is a keyed hash of the IP address; no raw IP is stored.
create table if not exists public.rate_hits (
  bucket text not null,
  key text not null,
  window_seconds int not null,
  window_start timestamptz not null,
  hits int not null default 0,
  primary key (bucket, key, window_seconds, window_start)
);
create index if not exists rate_hits_window_start on public.rate_hits (window_start);
alter table public.rate_hits enable row level security;
revoke all on public.rate_hits from anon, authenticated;
grant select, insert, update, delete on public.rate_hits to service_role;

-- Adds one hit to each window and returns false when any window is over its limit.
create or replace function public.rate_hit(p_bucket text, p_key text, p_windows int[], p_limits int[])
returns boolean
language plpgsql as $$
declare
  i int;
  started timestamptz;
  n int;
  allowed boolean := true;
begin
  delete from public.rate_hits where window_start < now() - interval '2 days';
  for i in 1 .. coalesce(array_length(p_windows, 1), 0) loop
    started := to_timestamp(floor(extract(epoch from now()) / p_windows[i]) * p_windows[i]);
    insert into public.rate_hits as r (bucket, key, window_seconds, window_start, hits)
    values (p_bucket, p_key, p_windows[i], started, 1)
    on conflict (bucket, key, window_seconds, window_start) do update set hits = r.hits + 1
    returning r.hits into n;
    if n > p_limits[i] then
      allowed := false;
    end if;
  end loop;
  return allowed;
end
$$;
revoke all on function public.rate_hit(text, text, int[], int[]) from public, anon, authenticated;
grant execute on function public.rate_hit(text, text, int[], int[]) to service_role;

-- 2569-12-12: Think & Compare events (run once more in SQL Editor)
alter table public.events drop constraint if exists events_name_check;
alter table public.events add constraint events_name_check check (name in (
  'trial_start','stock_search','card_open','citation_open','ai_question',
  'lesson_complete','assessment_submit','offer_view','service_request','eopening_click',
  'exercise_seen','exercise_start','exercise_compare','exercise_revise','exercise_complete','answer_report'));
