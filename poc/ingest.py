"""Turn a permitted PDF into page-cited evidence records.

Run on the team machine (needs ``pip install pdfplumber``); the hosted app
only reads the JSON this script writes, so the server stays stdlib-only.

    python3 -m poc.ingest path/to/report.pdf --doc-id sample-2569 \
        --company ban-klai --title "รายงานตัวอย่าง" --date 2026-12-10 \
        --url https://example.com/report.pdf --page-offset 0

Re-running with the same ``--doc-id`` replaces that document's records, so
IDs stay stable and nothing is duplicated.
"""
import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path

EVIDENCE_FILE = Path(__file__).resolve().parent / "data" / "evidence.json"
MAX_CHUNK = 700
MIN_PAGE_TEXT = 20
PAGE_LABEL = re.compile(r"(?:หน้า|page)?\s*\d{1,4}", re.I)


# Many Thai PDF fonts draw shifted tone marks and vowels as Private Use Area
# glyphs (U+F700–U+F71A). Map them back so search and the model see real Thai.
THAI_PUA = dict(zip(
    range(0xF700, 0xF71B),
    "\u0e10\u0e34\u0e35\u0e36\u0e37\u0e48\u0e49\u0e4a\u0e4b\u0e4c"
    "\u0e48\u0e49\u0e4a\u0e4b\u0e4c\u0e0d\u0e31\u0e4d\u0e47"
    "\u0e48\u0e49\u0e4a\u0e4b\u0e4c\u0e38\u0e39\u0e3a",
))


def normalize(text):
    text = (text or "").translate(THAI_PUA).replace("\u0e4d\u0e32", "\u0e33")
    text = unicodedata.normalize("NFC", text)
    text = text.replace(" ", " ")
    return "\n".join(re.sub(r"[ \t]+", " ", line).strip() for line in text.splitlines())


def _is_thai(char):
    return "\u0e00" <= char <= "\u0e7f"


def join_lines(lines):
    """Join wrapped lines; Thai words have no spaces, so do not add one."""
    out = ""
    for line in lines:
        if out and not (_is_thai(out[-1]) and _is_thai(line[0])):
            out += " "
        out += line
    return out


def split_paragraphs(text, max_chars=MAX_CHUNK):
    """Split one page into paragraphs, merging wrapped lines and capping size."""
    paragraphs, current = [], []
    for line in normalize(text).split("\n"):
        if PAGE_LABEL.fullmatch(line):
            continue
        if not line:
            if current:
                paragraphs.append(join_lines(current))
                current = []
            continue
        current.append(line)
        if len(join_lines(current)) >= max_chars:
            paragraphs.append(join_lines(current))
            current = []
    if current:
        paragraphs.append(join_lines(current))

    chunks = []
    for paragraph in paragraphs:
        while len(paragraph) > max_chars:
            cut = paragraph.rfind(" ", 0, max_chars)
            cut = cut if cut > max_chars // 2 else max_chars
            chunks.append(paragraph[:cut].strip())
            paragraph = paragraph[cut:].strip()
        if paragraph:
            chunks.append(paragraph)
    # Very short fragments (headings, table rows, page numbers) join a neighbour.
    merged = []
    for chunk in chunks:
        if merged and (len(merged[-1]) < 60 or len(chunk) < 60):
            merged[-1] = f"{merged[-1]} {chunk}"
        else:
            merged.append(chunk)
    return merged


def build_records(pages, meta):
    """pages: list of page texts in PDF order (index 0 = PDF page 1)."""
    records, needs_review = [], []
    offset = meta.get("pageOffset", 0)
    for index, text in enumerate(pages, start=1):
        if len(normalize(text).strip()) < MIN_PAGE_TEXT:
            needs_review.append(index)
            continue
        for number, chunk in enumerate(split_paragraphs(text), start=1):
            record = {
                "id": f"{meta['docId']}-p{index}-{number}",
                "docId": meta["docId"],
                "companyId": meta["companyId"],
                "title": meta["title"],
                "date": meta["date"],
                "page": index,
                "text": chunk,
            }
            if offset:
                record["printedPage"] = index - offset
            if meta.get("url"):
                record["url"] = f"{meta['url'].split('#', 1)[0]}#page={index}"
            records.append(record)
    return records, needs_review


def read_pdf(path):
    try:
        import pdfplumber
    except ImportError:
        sys.exit("ต้องติดตั้ง pdfplumber ก่อน: pip3 install --user pdfplumber")
    pages = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            lines = page.extract_text_lines() or []
            text, last = [], None
            for line in lines:
                height = line["bottom"] - line["top"]
                # A gap taller than about one line starts a new paragraph.
                if last is not None and line["top"] - last > height * 0.9:
                    text.append("")
                text.append(line["text"])
                last = line["bottom"]
            pages.append("\n".join(text))
    return pages


def merge_into(existing, doc_id, records):
    kept = [row for row in existing if row.get("docId") != doc_id]
    return kept + records


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n", 1)[0])
    parser.add_argument("pdf")
    parser.add_argument("--doc-id", required=True)
    parser.add_argument("--company", required=True)
    parser.add_argument("--title", required=True)
    parser.add_argument("--date", required=True, help="วันที่หรือปีของเอกสาร")
    parser.add_argument("--url", default="", help="ลิงก์ต้นฉบับ (https หรือพาธบนเว็บนี้ เช่น /report.pdf)")
    parser.add_argument("--page-offset", type=int, default=0,
                        help="เลขหน้า PDF ลบเลขหน้าที่พิมพ์บนเอกสาร")
    parser.add_argument("--out", default=str(EVIDENCE_FILE))
    args = parser.parse_args(argv)

    meta = {
        "docId": args.doc_id, "companyId": args.company, "title": args.title,
        "date": args.date, "url": args.url, "pageOffset": args.page_offset,
    }
    records, needs_review = build_records(read_pdf(args.pdf), meta)
    out = Path(args.out)
    existing = json.loads(out.read_text(encoding="utf-8")) if out.exists() else []
    out.write_text(
        json.dumps(merge_into(existing, args.doc_id, records), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"นำเข้า {len(records)} ช่วงข้อความจาก {args.pdf} → {out}")
    if needs_review:
        print(f"หน้าที่ไม่มีข้อความ ต้องตรวจด้วยคน (อาจเป็นภาพสแกน): {needs_review}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
