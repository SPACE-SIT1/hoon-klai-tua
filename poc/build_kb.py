"""Build poc/data/kb.json from the CPALL sources, then run python3 -m poc.embed.

    python3 -m poc.build_kb

Sources: the One Report text export (Part 1: business, risks, MD&A), the team-checked
transcription of Trinity research (poc/data/analyst_notes.json), lessons and services.
Existing embeddings are kept for unchanged records so a rebuild does not re-embed.
"""
import json
import re
from pathlib import Path

from . import ingest, learning

ROOT = Path(__file__).resolve().parent.parent
KB_FILE = ROOT / "poc" / "data" / "kb.json"
ONE_REPORT = ROOT / "docs" / "sources" / "cpall-one-report-2568.txt"
ANALYST_NOTES = ROOT / "poc" / "data" / "analyst_notes.json"
ONE_REPORT_META = {
    "docId": "cpall-onereport-2568", "companyId": "cpall", "kind": "research", "source": "company",
    "title": "แบบ 56-1 One Report 2568 ของ CP ALL", "date": "2026-03-01",
    "url": "https://www.cpall.co.th/wp-content/uploads/2026/03/E-One-Report_TH_Final.pdf",
}
MARKER = re.compile(r"^#MARKER:[A-Z_0-9]+\s*$", re.M)
HEADER = re.compile(r"^\s*ส่วนที่ 1 [^\n]*?(\d+)\s*$")


def one_report_records(text, meta=ONE_REPORT_META):
    """Each #MARKER starts a PDF page; the cover before the first marker is PDF page 1."""
    records = []
    for index, page_text in enumerate(MARKER.split(text)):
        lines = page_text.strip("\n").split("\n")
        header = HEADER.match(lines[0].replace("\xa0", " ")) if lines else None
        if not header:
            continue  # cover, contents, other parts
        pdf_page = index + 1
        for number, chunk in enumerate(ingest.split_paragraphs("\n".join(lines[1:])), start=1):
            records.append({
                "id": f"{meta['docId']}-p{pdf_page}-{number}", "docId": meta["docId"],
                "companyId": meta["companyId"], "kind": meta["kind"], "source": meta["source"],
                "title": meta["title"], "date": meta["date"], "page": pdf_page,
                "printedPage": int(header.group(1)), "url": f"{meta['url']}#page={pdf_page}", "text": chunk,
            })
    return records


def analyst_records(notes, company_id="cpall"):
    records = []
    for doc in notes["documents"]:
        for page, texts in doc["pages"].items():
            for number, text in enumerate(texts, start=1):
                records.append({
                    "id": f"{doc['docId']}-p{page}-{number}", "docId": doc["docId"], "companyId": company_id,
                    "kind": "research", "source": "analyst", "title": doc["title"], "date": doc["date"],
                    "page": int(page), "url": f"{doc['url']}#page={page}", "text": text,
                })
    return records


def build(one_report_text, notes, previous=()):
    kept = {(r["id"], r["text"]): r.get("embedding") for r in previous if r.get("embedding")}
    records = one_report_records(one_report_text) + analyst_records(notes) + learning.knowledge_records("cpall")
    for record in records:
        vector = kept.get((record["id"], record["text"]))
        if vector:
            record["embedding"] = vector
    return records


def main():
    previous = json.loads(KB_FILE.read_text(encoding="utf-8")) if KB_FILE.exists() else []
    records = build(ONE_REPORT.read_text(encoding="utf-8"),
                    json.loads(ANALYST_NOTES.read_text(encoding="utf-8")), previous)
    KB_FILE.write_text(json.dumps(records, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"เขียน {len(records)} รายการลง {KB_FILE} แล้ว ต่อไปรัน python3 -m poc.embed")


if __name__ == "__main__":
    main()
