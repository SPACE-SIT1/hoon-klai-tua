-- Knowledge base in Supabase (B7, 14 Dec 2569).
-- Run once in Supabase -> SQL Editor -> New query -> paste this whole file -> Run.
-- Safe to run again. Needs nothing from docs/supabase.sql (events) and changes nothing there.
--
-- What it makes:
--   kb_documents          one row per document of a company (One Report, Trinity research, ...)
--   kb_document_versions  every version of a document's text that was ever loaded (history + rollback)
--   kb_chunks             the ~700-character pieces the AI quotes, with page, link and a 768-number embedding
-- Only one version of each document is "active" (the one the website answers from).
-- Only the website's server and team scripts (secret key) can read or write. No public access.

create schema if not exists extensions;            -- already there on Supabase
create extension if not exists vector with schema extensions;   -- pgvector: lets the database compare meanings

create table if not exists public.kb_documents (
  company_id text not null,
  doc_id text not null,
  title text not null default '',
  url text,
  doc_date text,
  active_version int not null default 0,          -- 0 = no version active (document switched off)
  updated_at timestamptz not null default now(),
  primary key (company_id, doc_id)
);

create table if not exists public.kb_document_versions (
  company_id text not null,
  doc_id text not null,
  version int not null check (version > 0),
  content_hash text not null,                     -- sha256 of the chunks' text and citation fields
  chunk_count int not null,
  embedded_count int not null,
  note text,
  created_at timestamptz not null default now(),
  activated_at timestamptz,                       -- null = loaded but never switched on (a failed load)
  primary key (company_id, doc_id, version),
  foreign key (company_id, doc_id) references public.kb_documents on delete cascade
);

alter table public.kb_document_versions add column if not exists activated_at timestamptz;  -- files run before 14 Dec

create table if not exists public.kb_chunks (
  company_id text not null,
  doc_id text not null,
  version int not null,
  chunk_id text not null,
  position int not null,                          -- order in the company's JSON file (keeps ties identical)
  kind text not null default 'research',
  active boolean not null default false,
  record jsonb not null,                          -- the record exactly as in poc/data/kb*.json, minus embedding
  embedding extensions.vector(768),
  primary key (company_id, chunk_id, version),
  foreign key (company_id, doc_id, version) references public.kb_document_versions on delete cascade
);
create index if not exists kb_chunks_company_active on public.kb_chunks (company_id, position) where active;
create unique index if not exists kb_chunks_one_active on public.kb_chunks (company_id, chunk_id) where active;

alter table public.kb_documents enable row level security;
alter table public.kb_document_versions enable row level security;
alter table public.kb_chunks enable row level security;
revoke all on public.kb_documents, public.kb_document_versions, public.kb_chunks from anon, authenticated;
grant select, insert, update, delete on public.kb_documents, public.kb_document_versions, public.kb_chunks
  to service_role;

-- Make one version of a document the active one (0 = none) in a single step, so a visitor never
-- sees half of the old text and half of the new. Used after loading a new version and for rollback.
create or replace function public.kb_activate(p_company text, p_doc text, p_version int)
returns void
language plpgsql
set search_path = public
as $$
begin
  if p_version <> 0 and not exists (
    select 1 from kb_document_versions where company_id = p_company and doc_id = p_doc and version = p_version
  ) then
    raise exception 'no version % of %/%', p_version, p_company, p_doc;
  end if;
  update kb_chunks set active = false
    where company_id = p_company and doc_id = p_doc and active and version <> p_version;
  update kb_chunks set active = true
    where company_id = p_company and doc_id = p_doc and version = p_version and not active;
  update kb_documents set active_version = p_version, updated_at = now()
    where company_id = p_company and doc_id = p_doc;
  update kb_document_versions set activated_at = coalesce(activated_at, now())
    where company_id = p_company and doc_id = p_doc and version = p_version;
end
$$;

-- How close in meaning every active chunk of one company is to the question (1 = same meaning).
-- The website blends this with its keyword score, as it did with the JSON files.
create or replace function public.kb_similarity(p_company text, p_query extensions.vector(768))
returns table (chunk_id text, similarity float8)
language sql stable
set search_path = public, extensions
as $$
  select c.chunk_id, 1 - (c.embedding <=> p_query)
  from kb_chunks c
  where c.company_id = p_company and c.active and c.embedding is not null
$$;

-- Counts for /api/kb and `python3 -m poc.kb_store status`.
create or replace function public.kb_status()
returns table (company_id text, documents bigint, chunks bigint, embedded bigint, updated_at timestamptz)
language sql stable
set search_path = public
as $$
  select d.company_id,
         count(distinct d.doc_id) filter (where d.active_version > 0),
         count(c.chunk_id),
         count(c.embedding),
         max(d.updated_at)
  from kb_documents d
  left join kb_chunks c on c.company_id = d.company_id and c.doc_id = d.doc_id and c.active
  group by d.company_id
  order by d.company_id
$$;

revoke all on function public.kb_activate, public.kb_similarity, public.kb_status from public, anon, authenticated;
grant execute on function public.kb_activate, public.kb_similarity, public.kb_status to service_role;

-- Tell Supabase's REST API about the new tables right away (otherwise: "Could not find the table").
notify pgrst, 'reload schema';
