"""Download the public PDFs listed in poc/data/sources.json and save their page text.

Run on the team machine (needs ``pip3 install --user pdfplumber``), no API key needed:

    python3 -m poc.sources            # every document not saved yet
    python3 -m poc.sources --force    # download and extract again

Each document becomes docs/sources/<docId>.json = {"meta": {...}, "pages": [text of PDF page 1, ...]}.
PDFs are cached in ~/hkt-pdf (not committed). poc/build_kb.py turns the pages into knowledge records.
"""
import argparse
import json
import sys
from pathlib import Path
from urllib.request import Request, urlopen

from . import ingest

ROOT = Path(__file__).resolve().parent.parent
SOURCES_FILE = ROOT / "poc" / "data" / "sources.json"
OUT_DIR = ROOT / "docs" / "sources"
CACHE = Path.home() / "hkt-pdf"
AGENT = "Mozilla/5.0 (Macintosh) hoon-klai-tua/1.0"


def documents():
    return json.loads(SOURCES_FILE.read_text(encoding="utf-8"))["documents"]


def out_path(doc):
    return OUT_DIR / f"{doc['docId']}.json"


def download(doc):
    CACHE.mkdir(exist_ok=True)
    pdf = CACHE / f"{doc['docId']}.pdf"
    if pdf.exists() and pdf.stat().st_size > 10_000:
        return pdf
    with urlopen(Request(doc["url"], headers={"User-Agent": AGENT}), timeout=120) as response:
        data = response.read()
    if not data.startswith(b"%PDF"):
        raise SystemExit(f"{doc['docId']}: ลิงก์ไม่ได้ส่ง PDF กลับมา ลองเปิด {doc['url']} ในเบราว์เซอร์")
    pdf.write_bytes(data)
    return pdf


def save(doc, pages):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    meta = {key: doc[key] for key in ("docId", "companyId", "source", "kind", "title", "date", "url")}
    body = {"meta": meta, "pages": [ingest.normalize(text) for text in pages]}
    out_path(doc).write_text(json.dumps(body, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n", 1)[0])
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args(argv)
    for doc in documents():
        if out_path(doc).exists() and not args.force:
            print(f"มีแล้ว {doc['docId']}")
            continue
        print(f"กำลังโหลด {doc['docId']} …", flush=True)
        pages = ingest.read_pdf(download(doc))
        save(doc, pages)
        empty = [i for i, text in enumerate(pages, start=1) if len(text.strip()) < ingest.MIN_PAGE_TEXT]
        print(f"  ได้ {len(pages)} หน้า" + (f" (หน้าที่ไม่มีข้อความ {len(empty)} หน้า)" if empty else ""), flush=True)
    print("เสร็จแล้ว ต่อไป: git add docs/sources && git commit -m 'Add source text' && git push")
    return 0


if __name__ == "__main__":
    sys.exit(main())
