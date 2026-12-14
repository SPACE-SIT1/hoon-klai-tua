"""Original PDFs in Supabase Storage (I1b, 14 Dec 2569).

Today a citation points at the company's own link and the page text lives in docs/sources/*.json. If a link dies,
or a page was extracted badly (ADVANC p44, MINT p123), the original is gone. This keeps the PDF itself:
bucket kb-pdfs (private) + table kb_pdf_files (sha256, size, path, original link) + the sha256 on the version of
the text that was extracted from it. Run docs/supabase_pdfs.sql first. Needs SUPABASE_URL and SUPABASE_SERVICE_KEY.

    python3 -m poc.pdf_store upload [company ...] [--dir ~/hkt-pdf] [--fetch]   upload <docId>.pdf for every document found;
                                                                      --fetch downloads a missing one from its link
    python3 -m poc.pdf_store put <company> <docId> <file.pdf>          one file (any name)
    python3 -m poc.pdf_store list [company ...]                        which documents have a stored PDF
    python3 -m poc.pdf_store get <company> <docId> <out.pdf>           download it back (e.g. to extract again)

poc.add_doc uploads the PDF by itself in its last step. The website does not read these files.
"""
import hashlib
import sys
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

from . import kb_store

BUCKET = "kb-pdfs"
MAX_BYTES = 50 * 1024 * 1024   # Supabase free plan limit per file
TIMEOUT = 300
NOT_DOCUMENTS = ("lessons", "services")


class PdfError(Exception):
    pass


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def object_path(company_id, doc_id, digest):
    return f"{company_id}/{doc_id}/{digest}.pdf"


def _raw(method, path, data=None, headers=None):
    """One call to Supabase Storage with raw bytes; returns the answer's bytes."""
    url, key = kb_store._settings()
    if not url:
        raise PdfError("ยังไม่ได้ตั้ง SUPABASE_URL และ SUPABASE_SERVICE_KEY")
    sent = {"apikey": key, **(headers or {})}
    if key.startswith("eyJ"):
        sent["Authorization"] = f"Bearer {key}"
    try:
        with urlopen(Request(f"{url}{path}", data=data, headers=sent, method=method), timeout=TIMEOUT) as response:
            return response.read()
    except HTTPError as error:
        raise PdfError(f"Supabase Storage ตอบ {error.code}: {error.read(300).decode('utf-8', 'replace')}") from None
    except (OSError, ValueError) as error:
        raise PdfError(f"ติดต่อ Supabase ไม่ได้: {type(error).__name__}") from None


def _json(method, path, body=None, headers=None):
    try:
        return kb_store._http(method, path, body, headers, timeout=kb_store.WRITE_TIMEOUT)
    except kb_store.StoreError as error:
        raise PdfError(str(error)) from None


def _stored(company_id, doc_id):
    return _json("GET", "/rest/v1/kb_pdf_files?select=sha256,bytes,path,source_url,uploaded_at"
                        f"&company_id=eq.{kb_store._eq(company_id)}&doc_id=eq.{kb_store._eq(doc_id)}"
                        "&order=uploaded_at.desc") or []


def upload(company_id, doc_id, data, *, source_url=None, out=print):
    """Store one PDF (bytes) for a document. Returns "uploaded" or "same" (this exact file was stored before).
    The stored file is also tied to the document's active text version when the text is already in the database."""
    if not data.startswith(b"%PDF"):
        raise PdfError("ไม่ใช่ไฟล์ PDF")
    if len(data) > MAX_BYTES:
        raise PdfError(f"ไฟล์ใหญ่ {len(data) / 1048576:.0f} MB เกินเพดาน 50 MB ของแผนฟรี "
                       "(บีบอัดไฟล์ก่อน หรือเพิ่มเพดานใน Supabase > Storage > Settings)")
    digest = sha256(data)
    state = "same"
    if not any(row["sha256"] == digest for row in _stored(company_id, doc_id)):
        path = object_path(company_id, doc_id, digest)
        _raw("POST", f"/storage/v1/object/{BUCKET}/{quote(path)}", data,
             {"Content-Type": "application/pdf", "x-upsert": "true"})
        _json("POST", "/rest/v1/kb_pdf_files", [{
            "company_id": company_id, "doc_id": doc_id, "sha256": digest, "bytes": len(data),
            "path": path, "source_url": source_url,
        }], {"Prefer": "return=minimal,resolution=merge-duplicates"})
        state = "uploaded"
    docs = _json("GET", f"/rest/v1/kb_documents?select=active_version&company_id=eq.{kb_store._eq(company_id)}"
                        f"&doc_id=eq.{kb_store._eq(doc_id)}") or []
    version = docs[0]["active_version"] if docs else 0
    if version:
        _json("PATCH", f"/rest/v1/kb_document_versions?company_id=eq.{kb_store._eq(company_id)}"
                       f"&doc_id=eq.{kb_store._eq(doc_id)}&version=eq.{version}",
              {"pdf_sha256": digest}, {"Prefer": "return=minimal"})
    else:
        out(f"    {doc_id}: ยังไม่มีข้อความของเอกสารนี้ในฐานข้อมูล (รัน python3 -m poc.kb_store sync ก่อน "
            "แล้วรันคำสั่งนี้อีกครั้งเพื่อผูกไฟล์กับเวอร์ชัน)")
    return state


def download(company_id, doc_id):
    """The newest stored PDF of a document as bytes; the hash is checked on the way back."""
    rows = _stored(company_id, doc_id)
    if not rows:
        raise PdfError(f"{company_id}/{doc_id}: ยังไม่มี PDF ในที่เก็บ")
    data = _raw("GET", f"/storage/v1/object/{BUCKET}/{quote(rows[0]['path'])}")
    if sha256(data) != rows[0]["sha256"]:
        raise PdfError(f"{company_id}/{doc_id}: ไฟล์ที่ได้กลับมาไม่ตรงกับ hash ที่บันทึกไว้")
    return data


def listing(company_id=None):
    path = "/rest/v1/kb_pdf_files?select=company_id,doc_id,sha256,bytes,uploaded_at,source_url&order=company_id.asc,doc_id.asc"
    if company_id:
        path += f"&company_id=eq.{kb_store._eq(company_id)}"
    return _json("GET", path) or []


def _doc_sources(company_id):
    """{docId: original link} for every document in the company's JSON knowledge base."""
    from . import qa
    found = {}
    for row in qa.load_records(company_id):
        if row["docId"] in NOT_DOCUMENTS:
            continue  # our own lessons and service pages: no PDF behind them
        found.setdefault(row["docId"], (row.get("url") or "").split("#")[0] or None)
    return found


def _download(url):
    """The PDF at a public link, or None (the caller reports it as missing)."""
    from .sources import AGENT
    try:
        with urlopen(Request(url, headers={"User-Agent": AGENT}), timeout=120) as response:
            data = response.read()
    except OSError as error:
        print(f"  โหลด {url} ไม่ได้: {type(error).__name__}")
        return None
    return data if data.startswith(b"%PDF") else None


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv or argv[0] not in ("upload", "put", "list", "get"):
        print(__doc__)
        return 2
    if not kb_store.configured():
        raise SystemExit("ยังไม่ได้ตั้ง SUPABASE_URL และ SUPABASE_SERVICE_KEY ใน Terminal (ดู docs/KB_DATABASE.md)")
    command, args = argv[0], argv[1:]
    try:
        if command == "upload":
            folder = Path.home() / "hkt-pdf"
            if "--dir" in args:
                at = args.index("--dir")
                folder = Path(args[at + 1]).expanduser()
                args = args[:at] + args[at + 2:]
            fetch = "--fetch" in args
            args = [arg for arg in args if arg != "--fetch"]
            from . import qa
            every = sorted(qa.qa_companies())
            names = [name.lower() for name in args] or every
            for company in names:
                if company not in every:
                    raise SystemExit(f"ไม่รู้จักบริษัท {company} ใช้ได้: {', '.join(every)}")
                print(f"{company}:")
                missing = []
                for doc_id, url in _doc_sources(company).items():
                    file = folder / f"{doc_id}.pdf"
                    if file.exists():
                        data = file.read_bytes()
                    elif fetch and url and url.lower().endswith(".pdf"):
                        data = _download(url)
                        if data is None:
                            missing.append(doc_id)
                            continue
                    else:
                        missing.append(doc_id)
                        continue
                    state = upload(company, doc_id, data, source_url=url)
                    print(f"  {doc_id}: {'อัปโหลดแล้ว' if state == 'uploaded' else 'มีไฟล์นี้อยู่แล้ว'}")
                if missing:
                    print(f"  ไม่พบไฟล์ใน {folder}: {', '.join(missing)}")
                    print("  (ใช้ python3 -m poc.pdf_store put <บริษัท> <docId> <ไฟล์.pdf> กับไฟล์ที่ชื่อไม่ตรง)")
        elif command == "put" and len(args) == 3:
            company, doc_id, file = args[0].lower(), args[1], Path(args[2]).expanduser()
            if not file.exists():
                raise SystemExit(f"ไม่พบไฟล์ {file}")
            url = _doc_sources(company).get(doc_id)
            print(f"{doc_id}: {upload(company, doc_id, file.read_bytes(), source_url=url)}")
        elif command == "list":
            rows = listing(args[0].lower() if args else None)
            for row in rows:
                print(f"{row['company_id']:8} {row['doc_id']:34} {row['bytes'] / 1048576:7.1f} MB  "
                      f"{row['sha256'][:10]}  {row['uploaded_at'][:10]}")
            print(f"รวม {len(rows)} ไฟล์")
        elif command == "get" and len(args) == 3:
            Path(args[2]).expanduser().write_bytes(download(args[0].lower(), args[1]))
            print(f"บันทึกที่ {args[2]} แล้ว")
        else:
            print(__doc__)
            return 2
    except PdfError as error:
        raise SystemExit(str(error))
    return 0


if __name__ == "__main__":
    sys.exit(main())
