-- เก็บไฟล์ PDF ต้นฉบับ (I1b, 14 ธ.ค. 2569) : รันต่อจาก supabase_kb.sql ใน SQL Editor ของ Supabase
-- รันซ้ำได้ ไม่ลบอะไร
--   bucket kb-pdfs      ที่เก็บไฟล์ (ส่วนตัว ไม่เปิดสาธารณะ เฉพาะเซิร์ฟเวอร์/สคริปต์ทีมที่มีคีย์ลับ)
--   kb_pdf_files        ทะเบียนไฟล์: เอกสารไหน, sha256, ขนาด, ที่อยู่ในที่เก็บ, ลิงก์เดิมที่ดาวน์โหลดมา
--   kb_document_versions.pdf_sha256   เวอร์ชันข้อความนี้ถอดมาจาก PDF ไฟล์ไหน

insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('kb-pdfs', 'kb-pdfs', false, 52428800, array['application/pdf'])   -- 50 MB = เพดานของแผนฟรี
on conflict (id) do nothing;

create table if not exists public.kb_pdf_files (
  company_id text not null,
  doc_id text not null,
  sha256 text not null,                            -- ของไฟล์ PDF ทั้งไฟล์ (ไฟล์เดิมซ้ำ = ไม่อัปโหลดซ้ำ)
  bytes bigint not null,
  path text not null,                              -- ที่อยู่ใน bucket: <company>/<docId>/<sha256>.pdf
  source_url text,                                 -- ลิงก์เดิม ณ วันที่โหลด (อาจตายในอนาคต)
  uploaded_at timestamptz not null default now(),
  primary key (company_id, doc_id, sha256)
);

alter table public.kb_document_versions add column if not exists pdf_sha256 text;

alter table public.kb_pdf_files enable row level security;
revoke all on public.kb_pdf_files from anon, authenticated;
grant select, insert, update, delete on public.kb_pdf_files to service_role;

notify pgrst, 'reload schema';
