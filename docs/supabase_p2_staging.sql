-- P2 Controlled Pilot staging only. Do not apply to the production project.
-- All tables enforce strict per-user isolation via auth.uid() RLS.

create table if not exists public.p2_workspaces (
  user_id uuid primary key references auth.users(id) on delete cascade,
  watch jsonb not null default '[]'::jsonb,
  journal jsonb not null default '{}'::jsonb,
  level text not null default 'beginner' check (level in ('beginner', 'intermediate', 'advanced')),
  updated_at timestamptz not null default now()
);

create table if not exists public.p2_alert_prefs (
  user_id uuid primary key references auth.users(id) on delete cascade,
  web boolean not null default false,
  line boolean not null default false,
  email boolean not null default false,
  research boolean not null default true,
  earnings boolean not null default false,
  lesson boolean not null default false,
  evolution boolean not null default false,
  freq text not null default 'weekly' check (freq in ('weekly', 'daily')),
  updated_at timestamptz not null default now()
);

create table if not exists public.p2_consent_logs (
  id bigint generated always as identity primary key,
  user_id uuid not null references auth.users(id) on delete cascade,
  channel text not null check (channel in ('web', 'line', 'email')),
  granted boolean not null,
  created_at timestamptz not null default now()
);

create table if not exists public.p2_expert_bookings (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  topic text not null check (length(trim(topic)) between 1 and 200),
  slot text not null check (length(trim(slot)) between 1 and 120),
  share_summary boolean not null default false,
  status text not null default 'requested' check (status in ('requested', 'cancelled')),
  created_at timestamptz not null default now()
);

alter table public.p2_workspaces enable row level security;
alter table public.p2_alert_prefs enable row level security;
alter table public.p2_consent_logs enable row level security;
alter table public.p2_expert_bookings enable row level security;

revoke all on public.p2_workspaces, public.p2_alert_prefs, public.p2_consent_logs, public.p2_expert_bookings from public, anon;
grant select, insert, update, delete on public.p2_workspaces, public.p2_alert_prefs, public.p2_expert_bookings to authenticated;
grant select, insert, delete on public.p2_consent_logs to authenticated;

drop policy if exists p2_workspaces_owner on public.p2_workspaces;
create policy p2_workspaces_owner on public.p2_workspaces
  for all to authenticated
  using (auth.uid() = user_id)
  with check (auth.uid() = user_id);

drop policy if exists p2_alert_prefs_owner on public.p2_alert_prefs;
create policy p2_alert_prefs_owner on public.p2_alert_prefs
  for all to authenticated
  using (auth.uid() = user_id)
  with check (auth.uid() = user_id);

drop policy if exists p2_consent_logs_select on public.p2_consent_logs;
create policy p2_consent_logs_select on public.p2_consent_logs
  for select to authenticated
  using (auth.uid() = user_id);

drop policy if exists p2_consent_logs_insert on public.p2_consent_logs;
create policy p2_consent_logs_insert on public.p2_consent_logs
  for insert to authenticated
  with check (auth.uid() = user_id);

drop policy if exists p2_consent_logs_delete on public.p2_consent_logs;
create policy p2_consent_logs_delete on public.p2_consent_logs
  for delete to authenticated
  using (auth.uid() = user_id);

drop policy if exists p2_expert_bookings_owner on public.p2_expert_bookings;
create policy p2_expert_bookings_owner on public.p2_expert_bookings
  for all to authenticated
  using (auth.uid() = user_id)
  with check (auth.uid() = user_id);

create or replace function public.p2_delete_my_data() returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  uid uuid := auth.uid();
begin
  if uid is null then
    raise exception 'authentication required';
  end if;
  delete from public.p2_expert_bookings where user_id = uid;
  delete from public.p2_consent_logs where user_id = uid;
  delete from public.p2_alert_prefs where user_id = uid;
  delete from public.p2_workspaces where user_id = uid;
  return jsonb_build_object('deleted', true, 'user_id', uid);
end;
$$;

revoke all on function public.p2_delete_my_data() from public, anon;
grant execute on function public.p2_delete_my_data() to authenticated;
