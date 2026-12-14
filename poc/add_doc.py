"""Add one public PDF to a company's knowledge base with one command.

    python3 -m poc.add_doc osp https://example.com/report.pdf --title "รายงานความยั่งยืน 2568 ของ OSP" --date 2026-03-01
    python3 -m poc.add_doc osp https://example.com/report.pdf --dry-run     # try it first: writes nothing, needs no key

Steps: download the PDF -> extract page text (docs/sources/<docId>.json) -> list it in
poc/data/sources.json -> rebuild that company's knowledge base -> embed the new chunks
(only when AI_GATEWAY_API_KEY or GEMINI_API_KEY is set) -> report chunks that need a human look.

Running the same command again is safe: the document keeps its docId, already-embedded
chunks are kept, and only what is missing is done.
"""
import argparse
import datetime
import json
import os
import re
import sys
import tempfile
from collections import Counter
from pathlib import Path
from html import unescape
from urllib.parse import parse_qs, unquote, urljoin, urlparse
from urllib.request import Request, urlopen

from . import build_kb, embed, gemini, ingest, kb_store, pdf_store, sources

ROOT = Path(__file__).resolve().parent.parent
COMPANIES_FILE = ROOT / "poc" / "data" / "companies.json"
KINDS = ("one_report", "annual_report", "opportunity_day", "factsheet", "sustainability", "other")

CID = re.compile(r"\(cid:\d+\)")
BROKEN = re.compile("[\ufffd\ue000-\uf8ff\x80-\x9f]")
FAKE_BOLD = re.compile("(([\u0e00-\u0e7f])\\2){3,}")  # "ลลัักกษษ": real words rarely double 3 letters in a row
# Thai spelling that cannot happen in real text: a leading vowel not followed by a consonant ("เั"), or a
# vowel/tone mark with no consonant before it ("น ้า"). Columns read across, or a broken font, produce these.
LEADING_ALONE = re.compile("[เแโใไ](?![ก-ฮ])")
MARK_ALONE = re.compile("(?<![ก-ฮ\u0e31\u0e34-\u0e3a\u0e47-\u0e4e])[\u0e31\u0e34-\u0e3a\u0e47-\u0e4e]")


def company_ids():
    return [company["companyId"] for company in json.loads(COMPANIES_FILE.read_text(encoding="utf-8"))]


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40].strip("-")


def make_doc_id(company_id, url, taken):
    stem = Path(unquote(urlparse(url).path)).stem
    base = f"{company_id}-{slug(stem) or 'doc'}"
    doc_id, number = base, 2
    while doc_id in taken:
        doc_id, number = f"{base}-{number}", number + 1
    return doc_id


def find_or_make_entry(listing, company_id, url, *, title=None, date=None, kind="other", pages=None):
    """The sources.json entry for this URL; a new one when the URL is not listed yet."""
    for doc in listing["documents"]:
        if url in (doc["url"], doc.get("pageUrl")):
            if doc["companyId"] != company_id:
                raise SystemExit(f"ลิงก์นี้อยู่ในรายการแล้วเป็นเอกสารของ {doc['companyId']} ({doc['docId']})")
            return doc, False
    doc_id = make_doc_id(company_id, url, {doc["docId"] for doc in listing["documents"]})
    doc = {
        "docId": doc_id, "companyId": company_id, "source": "company", "kind": kind,
        "title": title or f"เอกสาร {company_id.upper()} ({Path(unquote(urlparse(url).path)).name or doc_id})",
        "date": date or datetime.date.today().isoformat(), "url": url,
    }
    if pages:
        doc["pages"] = list(pages)
    return doc, True


PDF_LINK = re.compile(r"""(?:href|src|data-url|data-src|file)\s*[=:]\s*["']([^"']+)["']""", re.I)


def pdf_links(html, base):
    """PDF addresses inside a web page that only shows a PDF (a "document viewer" page)."""
    found = []
    for raw in PDF_LINK.findall(html) + re.findall(r"""["'](https?://[^"'\s]+?\.pdf(?:\?[^"'\s]*)?)["']""", html, re.I):
        link = unescape(raw)
        inner = parse_qs(urlparse(link).query).get("file")  # pdf.js viewer: viewer.html?file=<pdf>
        for candidate in inner or [link]:
            candidate = urljoin(base, candidate)
            if ".pdf" in candidate.lower() or "/download" in candidate.lower() or inner:
                if candidate.startswith(("https://", "http://")) and candidate not in found:
                    found.append(candidate)
    # a viewer page also links other reports: try first the links that share the page's id or name
    marks = [part for part in re.split(r"[/_.?=&]+", urlparse(base).path.lower()) if len(part) >= 4]
    return sorted(found, key=lambda link: -sum(mark in link.lower() for mark in marks))


def http_get(url):
    with urlopen(Request(url, headers={"User-Agent": sources.AGENT}), timeout=120) as response:
        return response.read()


def download(doc, get=http_get, cache=None):
    """Save the PDF for doc; a web page that only embeds the PDF is followed to the PDF itself.

    When the page leads elsewhere, doc["url"] becomes the PDF address (so citations open the right
    page) and doc["pageUrl"] keeps the address that was given."""
    cache = Path(cache or sources.CACHE)
    cache.mkdir(parents=True, exist_ok=True)
    pdf = cache / f"{doc['docId']}.pdf"
    if pdf.exists() and pdf.stat().st_size > 10_000:
        return pdf
    data = get(doc["url"])
    if not data.startswith(b"%PDF"):
        page_url, html = doc["url"], data.decode("utf-8", "replace")
        for link in pdf_links(html, page_url):
            try:
                data = get(link)
            except OSError:
                continue
            if data.startswith(b"%PDF"):
                doc["pageUrl"], doc["url"] = page_url, link
                print(f"  หน้าเว็บนี้ฝัง PDF ไว้ ใช้ไฟล์ {link}", flush=True)
                break
        else:
            raise SystemExit("ลิงก์นี้ไม่ได้ส่ง PDF กลับมา และหาไฟล์ PDF ในหน้านั้นไม่เจอ: เปิดลิงก์ในเบราว์เซอร์ "
                             "กดปุ่มดาวน์โหลด แล้วรันคำสั่งเดิมโดยเติม --file ตามด้วยไฟล์ที่โหลดมา")
    pdf.write_bytes(data)
    return pdf


def problems(text):
    """Why a chunk may read badly for people and for search ([] when it looks fine)."""
    found = []
    if CID.search(text):
        found.append("ฟอนต์ถอดไม่ได้ (cid)")
    if len(BROKEN.findall(text)) >= 2:
        found.append("มีตัวอักษรเสีย")
    if FAKE_BOLD.search(text):
        found.append("ตัวอักษรซ้ำ (ตัวหนาปลอม)")
    if len(LEADING_ALONE.findall(text)) + len(MARK_ALONE.findall(text)) >= 2:
        found.append("สระ/วรรณยุกต์ผิดที่ (คอลัมน์ปนกันหรือฟอนต์เพี้ยน)")
    letters = [c for c in text if not c.isspace()]
    if letters and sum(c.isdigit() for c in letters) / len(letters) > 0.5:
        found.append("ตัวเลขล้วน (ตารางที่อาจอ่านผิดแถว)")
    return found


def quality_report(records, page_count, empty_pages):
    flagged = [(row, problems(row["text"])) for row in records]
    flagged = [(row, found) for row, found in flagged if found]
    counts = Counter(reason for _, found in flagged for reason in found)
    return {"pages": page_count, "emptyPages": empty_pages, "chunks": len(records),
            "flagged": [{"id": row["id"], "page": row["page"], "problems": found, "text": row["text"][:160]}
                        for row, found in flagged],
            "counts": dict(counts)}


def print_report(report, doc, out=print):
    out(f"\nรายงานคุณภาพ {doc['docId']}: {report['pages']} หน้า, ได้ {report['chunks']} ชิ้น")
    if report["emptyPages"]:
        out(f"  หน้าที่ไม่มีข้อความ (อาจเป็นรูปภาพ) {len(report['emptyPages'])} หน้า: "
            + ", ".join(map(str, report["emptyPages"][:20])) + (" …" if len(report["emptyPages"]) > 20 else ""))
    if not report["flagged"]:
        out("  ทุกชิ้นผ่านการตรวจเบื้องต้น")
        return
    share = len(report["flagged"]) / max(1, report["chunks"])
    out(f"  ชิ้นที่ควรให้คนดู {len(report['flagged'])} ชิ้น ({share:.0%}):")
    for reason, count in sorted(report["counts"].items(), key=lambda pair: -pair[1]):
        out(f"    - {reason}: {count} ชิ้น")
    for item in report["flagged"][:10]:
        out(f"    หน้า {item['page']} [{item['id']}] {', '.join(item['problems'])}: {item['text'][:80]}")
    if share > 0.3 or report["counts"].get("ฟอนต์ถอดไม่ได้ (cid)"):
        out("  ข้อความเพี้ยนเยอะ ลองรันใหม่โดยเติม --engine pymupdf --force ท้ายคำสั่ง")


def embedder_from_env():
    if os.environ.get("AI_GATEWAY_API_KEY"):
        return gemini.gateway_embed
    if os.environ.get("GEMINI_API_KEY"):
        return gemini.embed
    return None


def add(company_id, url, *, title=None, date=None, kind="other", pages=None, engine="pdfplumber",
        dry_run=False, force=False, embed_now=True, reader=None, fetch=None, embedder=None, out=print, file=None,
        to_database=True):
    """Run every step for one document; returns a summary dict (also used by the tests)."""
    if company_id not in company_ids():
        raise SystemExit(f"ไม่รู้จักบริษัท '{company_id}' ใช้ได้: {', '.join(company_ids())}")
    if not url.lower().startswith(("https://", "http://")):
        raise SystemExit("ลิงก์ต้องขึ้นต้นด้วย https://")
    listing = build_kb.load_json(build_kb.SOURCES_FILE, {"documents": []})
    doc, is_new = find_or_make_entry(listing, company_id, url, title=title, date=date, kind=kind, pages=pages)
    if doc.get("extract") is False:
        raise SystemExit(f"{doc['docId']} ตั้งไว้ว่าไม่ดึงข้อความ (extract: false) จึงไม่ทำต่อ")
    out(("เอกสารใหม่ " if is_new else "มีในรายการแล้ว ") + f"{doc['docId']}: {doc['title']}")

    fetch = fetch or download
    if file:
        path = Path(file).expanduser()
        if not path.exists() or not path.read_bytes()[:4] == b"%PDF":
            raise SystemExit(f"ไม่พบไฟล์ PDF ที่ {path}")
        fetch = lambda doc: path
    reader = reader or (sources.read_pdf_pymupdf if engine == "pymupdf" else ingest.read_pdf)
    text_file = build_kb.SOURCE_DIR / f"{doc['docId']}.json"
    pdf_path = None
    if text_file.exists() and not force:
        out(f"1/5 ใช้ข้อความที่ดึงไว้แล้ว {text_file.name}")
        body = json.loads(text_file.read_text(encoding="utf-8"))
    else:
        out("1/5 กำลังดาวน์โหลดและดึงข้อความ …")
        pdf_path = fetch(doc)
        raw = reader(pdf_path)
        meta = {key: doc[key] for key in ("docId", "companyId", "source", "kind", "title", "date", "url")}
        body = {"meta": meta, "pages": [ingest.normalize(text) for text in raw]}
        if not dry_run:
            build_kb.SOURCE_DIR.mkdir(parents=True, exist_ok=True)
            text_file.write_text(json.dumps(body, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    page_texts = body["pages"]
    empty = [i for i, text in enumerate(page_texts, start=1) if len(text.strip()) < ingest.MIN_PAGE_TEXT]
    if len(empty) == len(page_texts):
        raise SystemExit("ไม่พบข้อความใน PDF เลย (อาจเป็นภาพสแกน) ระบบนี้ยังอ่านภาพไม่ได้")

    first, last = doc.get("pages", [1, 10_000])
    new_rows = build_kb.source_records(body, first, last)
    out(f"2/5 แบ่งได้ {len(new_rows)} ชิ้น จาก {len(page_texts)} หน้า")
    first_text = next((" ".join(text.split()) for text in page_texts if text.strip()), "")
    out(f"    ข้อความหน้าแรก (ดูว่าเป็นเอกสารที่ตั้งใจไว้): {first_text[:100]}")
    report = quality_report(new_rows, len(page_texts), empty)
    summary = {"docId": doc["docId"], "new": is_new, "chunks": len(new_rows), "report": report, "embedded": 0}

    if dry_run:
        out("3/5 โหมดทดลอง (--dry-run): ไม่ได้แก้ไฟล์ใด ไม่ได้ embed")
        print_report(report, doc, out)
        return summary

    if is_new:
        listing["documents"].append(doc)
        build_kb.SOURCES_FILE.write_text(json.dumps(listing, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    kb_path, rows = build_kb.build_company(company_id, listing)
    summary["kbFile"] = str(kb_path)
    out(f"3/5 สร้างคลังความรู้ใหม่ {kb_path.name}: {len(rows)} ชิ้น")

    missing = sum(1 for row in rows if not row.get("embedding"))
    embedder = embedder or (embedder_from_env() if embed_now else None)
    if not missing:
        out("4/5 ทุกชิ้นมี embedding แล้ว")
    elif embedder is None:
        out(f"4/5 ข้าม embedding: ยังไม่มีคีย์ ({missing} ชิ้นรอ embed) ระหว่างนี้ AI ยังค้นด้วยคำได้ "
            "ตั้ง AI_GATEWAY_API_KEY แล้วรันคำสั่งเดิมอีกครั้ง")
    else:
        out(f"4/5 กำลัง embed {missing} ชิ้น …")

        def save():
            kb_path.write_text(json.dumps(rows, ensure_ascii=False) + "\n", encoding="utf-8")
        try:
            summary["embedded"] = embed.fill(rows, embedder=embedder, on_batch=save)
        except gemini.QuotaError:
            save()
            raise SystemExit("โควตา embedding เต็ม บันทึกส่วนที่ทำแล้วไว้ รันคำสั่งเดิมอีกครั้งภายหลังเพื่อทำต่อ")
        save()
    summary["missingEmbeddings"] = sum(1 for row in rows if not row.get("embedding"))

    report_file = build_kb.SOURCE_DIR / f"{doc['docId']}.quality.json"
    report_file.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print_report(report, doc, out)
    out(f"\nบันทึกรายงานไว้ที่ {report_file}")
    if to_database and kb_store.configured():
        # B7: the website reads Supabase (HOON_KB_SOURCE=db), so the document is live without a deploy
        out("5/5 ส่งเข้าฐานข้อมูล Supabase (ข้อความ + PDF ต้นฉบับ) …")
        try:
            summary["database"] = kb_store.sync_company(company_id, rows, only_doc=doc["docId"],
                                                        note="poc.add_doc", out=out).get(doc["docId"])
        except kb_store.StoreError as error:
            out(f"    ส่งเข้าฐานข้อมูลไม่สำเร็จ ({error}) ไฟล์ JSON บันทึกแล้ว รัน python3 -m poc.kb_store sync "
                f"{company_id} ภายหลังได้")
        else:
            out(f"    เว็บที่อ่านจากฐานข้อมูลจะเห็นเอกสารนี้ภายใน {kb_store.CACHE_SECONDS // 60} นาที ไม่ต้อง deploy")
            saved = _store_pdf(company_id, doc, pdf_path, file, out)
            if saved:
                summary["pdf"] = saved
    elif to_database:
        out("5/5 ข้ามฐานข้อมูล: ยังไม่ได้ตั้ง SUPABASE_URL และ SUPABASE_SERVICE_KEY (เว็บจะเห็นหลัง git push)")
    out("ขั้นต่อไป (เก็บไฟล์สำรองใน GitHub): git add docs/sources poc/data && "
        f"git commit -m 'Add {doc['docId']}' && git push")
    return summary


def _store_pdf(company_id, doc, pdf_path, file, out):
    """Keep the original PDF in Supabase Storage (I1b). Never stops the run: the text is already saved."""
    candidates = [pdf_path, Path(file).expanduser() if file else None, Path(sources.CACHE) / f"{doc['docId']}.pdf"]
    path = next((Path(p) for p in candidates if p and Path(p).exists()), None)
    if path is None:
        out("    ไม่พบไฟล์ PDF ในเครื่อง จึงไม่ได้เก็บต้นฉบับ (ใช้ --file ระบุไฟล์ หรือ python3 -m poc.pdf_store put)")
        return None
    try:
        state = pdf_store.upload(company_id, doc["docId"], path.read_bytes(), source_url=doc.get("url"), out=out)
    except pdf_store.PdfError as error:
        out(f"    เก็บ PDF ต้นฉบับไม่สำเร็จ ({error}) ข้อความเข้าฐานข้อมูลแล้ว ลอง python3 -m poc.pdf_store put ภายหลัง")
        return None
    out("    เก็บ PDF ต้นฉบับใน Supabase Storage แล้ว" if state == "uploaded" else "    PDF ต้นฉบับไฟล์นี้เก็บไว้แล้ว")
    return state


def main(argv=None):
    parser = argparse.ArgumentParser(description="เพิ่มเอกสาร PDF 1 ฉบับเข้าคลังความรู้ของบริษัท ด้วยคำสั่งเดียว")
    parser.add_argument("company", help="รหัสบริษัท เช่น cpall advanc bjc osp mint")
    parser.add_argument("url", help="ลิงก์ PDF สาธารณะ (https://...)")
    parser.add_argument("--title", help="ชื่อเอกสารที่จะแสดงเป็นที่มา")
    parser.add_argument("--date", help="วันที่ของเอกสาร YYYY-MM-DD (ไม่ใส่ = วันนี้)")
    parser.add_argument("--kind", choices=KINDS, default="other", help="ประเภทเอกสาร")
    parser.add_argument("--pages", nargs=2, type=int, metavar=("FIRST", "LAST"), help="ใช้เฉพาะหน้า PDF ช่วงนี้")
    parser.add_argument("--engine", choices=("pdfplumber", "pymupdf"), default="pdfplumber")
    parser.add_argument("--dry-run", action="store_true", help="ทดลอง: ดึงข้อความและรายงานคุณภาพ ไม่แก้ไฟล์ ไม่ต้องใช้คีย์")
    parser.add_argument("--force", action="store_true", help="ดึงข้อความจาก PDF ใหม่ แม้เคยดึงไว้แล้ว")
    parser.add_argument("--no-embed", action="store_true", help="ไม่ embed แม้มีคีย์")
    parser.add_argument("--file", help="ใช้ไฟล์ PDF ที่ดาวน์โหลดไว้แล้วในเครื่อง (ลิงก์ยังใช้เป็นที่มาบนเว็บ)")
    parser.add_argument("--no-db", action="store_true", help="ไม่ส่งเข้าฐานข้อมูล Supabase แม้ตั้งค่าไว้")
    args = parser.parse_args(argv)
    if args.date:
        try:
            datetime.date.fromisoformat(args.date)
        except ValueError:
            parser.error("--date ต้องเป็นรูปแบบ YYYY-MM-DD เช่น 2026-03-01")
    if args.dry_run:
        # keep the downloaded PDF out of the shared cache so a dry run leaves nothing behind
        sources.CACHE = Path(tempfile.mkdtemp(prefix="hkt-dry-"))
    add(args.company.lower(), args.url, title=args.title, date=args.date, kind=args.kind, pages=args.pages,
        engine=args.engine, dry_run=args.dry_run, force=args.force, embed_now=not args.no_embed,
        file=args.file, to_database=not args.no_db)
    return 0


if __name__ == "__main__":
    sys.exit(main())
