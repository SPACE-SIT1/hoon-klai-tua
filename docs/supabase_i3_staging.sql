-- I3 staging only. Do not apply to the production project.
-- Members must be provisioned by the project owner; no user-controlled role claims.
create table if not exists public.i3_members (
  user_id uuid not null references auth.users(id) on delete cascade,
  role text not null check (role in ('drafter', 'reviewer', 'publisher')),
  primary key (user_id, role)
);
create table if not exists public.i3_sources (
  source_id text primary key,
  company_id text not null,
  source_hash text not null check (source_hash ~ '^[0-9a-f]{64}$'),
  source_url text not null,
  page_count integer not null check (page_count > 0),
  updated_at timestamptz not null default now()
);
create table if not exists public.i3_items (
  id uuid primary key default gen_random_uuid(),
  source_id text not null references public.i3_sources(source_id),
  source_hash text not null,
  page integer not null check (page > 0),
  body text not null check (length(trim(body)) between 1 and 10000),
  status text not null default 'draft' check (status in ('draft','pending_review','returned','approved','published','needs_review')),
  revision integer not null default 1,
  reviewed_by uuid references auth.users(id),
  reviewed_at timestamptz,
  published_by uuid references auth.users(id),
  published_at timestamptz,
  updated_at timestamptz not null default now()
);
alter table public.i3_items add column if not exists published_by uuid references auth.users(id);
alter table public.i3_items add column if not exists published_at timestamptz;
alter table public.i3_items drop constraint if exists i3_items_status_check;
alter table public.i3_items add constraint i3_items_status_check
  check (status in ('draft','pending_review','returned','approved','published','needs_review'));
create table if not exists public.i3_events (
  id bigint generated always as identity primary key,
  item_id uuid not null references public.i3_items(id),
  actor_id uuid references auth.users(id),
  action text not null,
  reason text not null default '',
  before_item jsonb,
  after_item jsonb not null,
  created_at timestamptz not null default now()
);
alter table public.i3_members enable row level security;
alter table public.i3_sources enable row level security;
alter table public.i3_items enable row level security;
alter table public.i3_events enable row level security;
revoke all on public.i3_members, public.i3_sources, public.i3_items, public.i3_events from public, anon, authenticated;

create or replace function public.i3_current_user() returns jsonb
language sql stable security definer set search_path = '' as $$
  select jsonb_build_object('user_id', auth.uid(), 'roles', coalesce(
    (select jsonb_agg(m.role order by m.role) from public.i3_members m where m.user_id = auth.uid()), '[]'::jsonb));
$$;

create or replace function public.i3_queue() returns jsonb
language plpgsql stable security definer set search_path = '' as $$
begin
  if auth.uid() is null or not exists (select 1 from public.i3_members where user_id=auth.uid()) then
    raise exception 'review access denied' using errcode='42501';
  end if;
  return coalesce((select jsonb_agg(jsonb_build_object('item', to_jsonb(i), 'source', to_jsonb(s)) order by i.updated_at desc)
    from public.i3_items i join public.i3_sources s on s.source_id=i.source_id), '[]'::jsonb);
end $$;

create or replace function public.i3_history(p_item_id uuid) returns jsonb
language plpgsql stable security definer set search_path = '' as $$
begin
  if auth.uid() is null or not exists (select 1 from public.i3_members where user_id=auth.uid()) then
    raise exception 'review access denied' using errcode='42501';
  end if;
  return coalesce((select jsonb_agg(to_jsonb(e) order by e.id) from public.i3_events e where e.item_id=p_item_id), '[]'::jsonb);
end $$;

create or replace function public.i3_create(p_source_id text, p_page integer, p_body text) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare s public.i3_sources%rowtype; item public.i3_items%rowtype;
begin
  if auth.uid() is null or not exists (select 1 from public.i3_members where user_id=auth.uid() and role='drafter') then
    raise exception 'drafter access required' using errcode='42501';
  end if;
  select * into s from public.i3_sources where source_id=p_source_id for share;
  if not found or p_page is null or p_page < 1 or p_page > s.page_count or p_body is null or length(trim(p_body)) not between 1 and 10000 then
    raise exception 'invalid source, page or text' using errcode='22023';
  end if;
  insert into public.i3_items(source_id, source_hash, page, body) values (s.source_id,s.source_hash,p_page,trim(p_body)) returning * into item;
  insert into public.i3_events(item_id,actor_id,action,after_item) values (item.id,auth.uid(),'create',to_jsonb(item));
  return to_jsonb(item);
end $$;

create or replace function public.i3_act(p_item_id uuid, p_revision integer, p_action text, p_reason text default '') returns jsonb
language plpgsql security definer set search_path = '' as $$
declare before_row public.i3_items%rowtype; item public.i3_items%rowtype; needed text; target text; current_hash text;
begin
  if p_action='submit' then needed:='drafter'; target:='pending_review';
  elsif p_action='approve' then needed:='reviewer'; target:='approved';
  elsif p_action='return' then needed:='reviewer'; target:='returned';
  elsif p_action='publish' then needed:='publisher'; target:='published';
  else raise exception 'unsupported action' using errcode='22023'; end if;
  if auth.uid() is null or not exists (select 1 from public.i3_members where user_id=auth.uid() and role=needed) then
    raise exception 'review access denied' using errcode='42501';
  end if;
  select * into before_row from public.i3_items where id=p_item_id for update;
  if not found or p_revision is null or before_row.revision<>p_revision then
    raise exception 'item missing or changed' using errcode='40001';
  end if;
  if (p_action='submit' and before_row.status not in ('draft','returned')) or
     (p_action in ('approve','return') and before_row.status<>'pending_review') or
     (p_action='publish' and before_row.status<>'approved') then
    raise exception 'invalid transition' using errcode='22023';
  end if;
  if p_reason is null or length(p_reason)>1000 or (p_action='return' and length(trim(p_reason))=0) then
    raise exception 'reason required for return' using errcode='22023';
  end if;
  select source_hash into current_hash from public.i3_sources where source_id=before_row.source_id for share;
  if current_hash is distinct from before_row.source_hash then
    raise exception 'source changed; revise before review' using errcode='40001';
  end if;
  update public.i3_items set status=target, revision=revision+1,
    reviewed_by=case when p_action='approve' then auth.uid() when p_action='publish' then before_row.reviewed_by else null end,
    reviewed_at=case when p_action='approve' then now() when p_action='publish' then before_row.reviewed_at else null end,
    published_by=case when p_action='publish' then auth.uid() else null end,
    published_at=case when p_action='publish' then now() else null end,
    updated_at=now()
    where id=p_item_id returning * into item;
  insert into public.i3_events(item_id,actor_id,action,reason,before_item,after_item)
    values(item.id,auth.uid(),p_action,trim(p_reason),to_jsonb(before_row),to_jsonb(item));
  return to_jsonb(item);
end $$;

create or replace function public.i3_revise(p_item_id uuid, p_revision integer, p_page integer, p_body text) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare before_row public.i3_items%rowtype; item public.i3_items%rowtype; s public.i3_sources%rowtype;
begin
  if auth.uid() is null or not exists (select 1 from public.i3_members where user_id=auth.uid() and role='drafter') then
    raise exception 'drafter access required' using errcode='42501';
  end if;
  select * into before_row from public.i3_items where id=p_item_id for update;
  if not found or p_revision is null or before_row.revision<>p_revision then raise exception 'item missing or changed' using errcode='40001'; end if;
  if before_row.status not in ('draft','returned','needs_review') then raise exception 'invalid transition' using errcode='22023'; end if;
  select * into s from public.i3_sources where source_id=before_row.source_id for share;
  if not found or p_page is null or p_page<1 or p_page>s.page_count or p_body is null or length(trim(p_body)) not between 1 and 10000 then
    raise exception 'invalid page or text' using errcode='22023';
  end if;
  update public.i3_items set body=trim(p_body), page=p_page, source_hash=s.source_hash, status='draft', revision=revision+1,
    reviewed_by=null, reviewed_at=null, published_by=null, published_at=null, updated_at=now() where id=p_item_id returning * into item;
  insert into public.i3_events(item_id,actor_id,action,before_item,after_item)
    values(item.id,auth.uid(),'revise',to_jsonb(before_row),to_jsonb(item));
  return to_jsonb(item);
end $$;

-- Only the trusted staging ingestion service may change source versions.
create or replace function public.i3_ingest_source(p_source_id text, p_company_id text, p_hash text, p_url text, p_pages integer) returns void
language plpgsql security definer set search_path = '' as $$
declare old public.i3_sources%rowtype; before_row public.i3_items%rowtype; item public.i3_items%rowtype;
begin
  if p_source_id is null or p_source_id='' or p_company_id is null or p_company_id='' or p_hash !~ '^[0-9a-f]{64}$' or p_url !~ '^https://' or p_pages < 1 then
    raise exception 'invalid source' using errcode='22023';
  end if;
  select * into old from public.i3_sources where source_id=p_source_id for update;
  if found and (old.company_id<>p_company_id or old.source_url<>p_url) then raise exception 'source identity changed' using errcode='22023'; end if;
  insert into public.i3_sources(source_id,company_id,source_hash,source_url,page_count)
    values(p_source_id,p_company_id,p_hash,p_url,p_pages)
    on conflict(source_id) do update set source_hash=excluded.source_hash, page_count=excluded.page_count, updated_at=now();
  for before_row in select * from public.i3_items where source_id=p_source_id and source_hash<>p_hash and status<>'needs_review' for update loop
    update public.i3_items set status='needs_review', revision=revision+1, reviewed_by=null, reviewed_at=null, published_by=null, published_at=null, updated_at=now()
      where id=before_row.id returning * into item;
    insert into public.i3_events(item_id,action,before_item,after_item) values(item.id,'source_changed',to_jsonb(before_row),to_jsonb(item));
  end loop;
end $$;

revoke all on function public.i3_current_user(), public.i3_queue(), public.i3_history(uuid), public.i3_create(text,integer,text), public.i3_act(uuid,integer,text,text), public.i3_revise(uuid,integer,integer,text), public.i3_ingest_source(text,text,text,text,integer) from public, anon, authenticated;
grant execute on function public.i3_current_user(), public.i3_queue(), public.i3_history(uuid), public.i3_create(text,integer,text), public.i3_act(uuid,integer,text,text), public.i3_revise(uuid,integer,integer,text) to authenticated;
grant execute on function public.i3_ingest_source(text,text,text,text,integer) to service_role;

create or replace function public.i3_source_list() returns jsonb
language plpgsql stable security definer set search_path = '' as $$
begin
  if auth.uid() is null or not exists (select 1 from public.i3_members where user_id=auth.uid()) then
    raise exception 'review access denied' using errcode='42501';
  end if;
  return coalesce((select jsonb_agg(to_jsonb(s) order by s.updated_at desc) from public.i3_sources s), '[]'::jsonb);
end $$;
revoke all on function public.i3_source_list() from public, anon, authenticated;
grant execute on function public.i3_source_list() to authenticated;

create or replace function public.i3_published(p_company_id text default null) returns jsonb
language sql stable security definer set search_path = '' as $$
  select coalesce((
    select jsonb_agg(jsonb_build_object(
      'id', i.id,
      'companyId', s.company_id,
      'sourceId', s.source_id,
      'sourceUrl', s.source_url,
      'sourceHash', i.source_hash,
      'page', i.page,
      'body', i.body,
      'reviewedBy', coalesce(nullif(split_part(ru.email, '@', 1), ''), 'reviewer'),
      'reviewedAt', i.reviewed_at,
      'publishedBy', coalesce(nullif(split_part(pu.email, '@', 1), ''), 'publisher'),
      'publishedAt', i.published_at
    ) order by i.published_at desc)
    from public.i3_items i
    join public.i3_sources s on s.source_id = i.source_id
    left join auth.users ru on ru.id = i.reviewed_by
    left join auth.users pu on pu.id = i.published_by
    where i.status = 'published'
      and i.source_hash = s.source_hash
      and (p_company_id is null or p_company_id = '' or s.company_id = p_company_id)
  ), '[]'::jsonb);
$$;
revoke all on function public.i3_published(text) from public, anon, authenticated;
grant execute on function public.i3_published(text) to anon, authenticated;
