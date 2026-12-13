"""Build the knowledge bases, then run python3 -m poc.embed on each file.

CPALL -> poc/data/kb.json; every other company in poc/data/sources.json -> poc/data/kb/<companyId>.json.

    python3 -m poc.build_kb

Sources: the One Report text export (Part 1: business, risks, MD&A), the team-checked
transcription of Trinity research (poc/data/analyst_notes.json), lessons and services.
Existing embeddings are kept for unchanged records so a rebuild does not re-embed.
"""
import json
import re
from pathlib import Path

from collections import Counter

from . import ingest, learning

ROOT = Path(__file__).resolve().parent.parent
KB_FILE = ROOT / "poc" / "data" / "kb.json"
ONE_REPORT = ROOT / "docs" / "sources" / "cpall-one-report-2568.txt"
ANALYST_NOTES = ROOT / "poc" / "data" / "analyst_notes.json"
HIGHLIGHTS = ROOT / "poc" / "data" / "company_highlights.json"
MULTI_HIGHLIGHTS = ROOT / "poc" / "data" / "company_highlights_multi.json"
COMPANY_DOCS = ROOT / "poc" / "data" / "company_docs.json"
SOURCES_FILE = ROOT / "poc" / "data" / "sources.json"
SOURCE_DIR = ROOT / "docs" / "sources"
TRINITY_NOTES = ROOT / "poc" / "data" / "trinity_notes.json"
KB_DIR = ROOT / "poc" / "data" / "kb"
THAI_MARK = "\u0e31\u0e33\u0e34-\u0e3a\u0e47-\u0e4e"
DOUBLED_MARK = re.compile(f"([{THAI_MARK}])\\1+")
LOOSE_AM = re.compile(r"([ก-ฮ]) า(?=[ก-ฮ])")  # "ส าคัญ" -> "สำคัญ": no Thai word starts with า
JUNK = re.compile(r"[\ufffd\u0370-\u03ff\u0200-\u024f]")
# Broken-font glyphs next to Thai letters: a lost sara i after a consonant ("บร\ufffdษัท"), otherwise noise.
LOST_I = re.compile("(?<=[ก-ฮ])\ufffd")
STRAY = re.compile("(?<=[\u0e00-\u0e7f])[\ufffd\u00c0-\u00ff\u0200-\u024f\u0370-\u03ff]+|"
                   "[\ufffd\u00c0-\u00ff\u0200-\u024f\u0370-\u03ff]+(?=[\u0e00-\u0e7f])")
RUN = re.compile(r"(.)\1+")
RUN_ANY = re.compile(r"(.)\1*", re.S)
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


def analyst_records(notes, company_id="cpall", source="analyst"):
    records = []
    for doc in notes["documents"]:
        for page, texts in doc["pages"].items():
            for number, text in enumerate(texts, start=1):
                records.append({
                    "id": f"{doc['docId']}-p{page}-{number}", "docId": doc["docId"], "companyId": company_id,
                    "kind": "research", "source": source, "title": doc["title"], "date": doc["date"],
                    "page": int(page), "printedPage": int(page), "url": f"{doc['url']}#page={page}", "text": text,
                })
    return records


def highlight_records(highlights, pages, meta=ONE_REPORT_META):
    """Short records of key sentences quoted word for word from one One Report page.

    Long pages bury the headline numbers; a short quote-only record is easy to find.
    Every quote must appear on that page, so nothing new can slip in."""
    records = []
    for number, item in enumerate(highlights["highlights"], start=1):
        on_page = [r for r in pages if r["page"] == item["page"]]
        page_text = " ".join(" ".join(r["text"] for r in on_page).split())
        for quote in item["quotes"]:
            if " ".join(quote.split()) not in page_text:
                raise ValueError(f"ไม่พบประโยคนี้ใน One Report หน้า {item['page']}: {quote[:40]}")
        records.append({
            "id": f"{meta['docId']}-p{item['page']}-highlight{number}", "docId": meta["docId"],
            "companyId": meta["companyId"], "kind": meta["kind"], "source": meta["source"],
            "title": meta["title"], "date": meta["date"], "page": item["page"],
            "printedPage": on_page[0]["printedPage"], "url": f"{meta['url']}#page={item['page']}",
            "text": item["heading"] + ": " + " ".join(item["quotes"]),
        })
    return records


def _undouble(line):
    """Fake-bold headings come out with every character twice ("11..22 ลลัักกษษณณะะ")."""
    tokens = line.split(" ")
    doubled = [t for t in tokens if len(t) >= 2 and len(t) % 2 == 0 and t[0::2] == t[1::2]]
    if len(tokens) >= 1 and len(doubled) >= max(1, 0.6 * len([t for t in tokens if t])):
        return " ".join(t[0::2] if t in doubled else t for t in tokens)
    return line


def _collapse_bold(text):
    """Fake bold doubles most letters but not every mark ("โโคครรงงสสร้้างง" -> "โครงสร้าง").

    Collapse a stretch of Thai runs where at least 3 letters come doubled and no two
    single letters sit side by side; real words rarely double ("กรรมการ" has one pair).
    """
    runs = [(m.group(1), len(m.group(0))) for m in RUN_ANY.finditer(text)]
    out, i = [], 0
    while i < len(runs):
        j, doubled = i, 0
        while j < len(runs) and "\u0e00" <= runs[j][0] <= "\u0e7f":
            if runs[j][1] >= 2:
                doubled += 1
            elif j + 1 < len(runs) and runs[j + 1][1] < 2:
                break
            j += 1
        if doubled >= 3:
            out += [c * ((n + 1) // 2) for c, n in runs[i:j]]
            i = j
        else:
            out.append(runs[i][0] * runs[i][1])
            i += 1
    return "".join(out)


def fix_glyphs(text):
    text = _collapse_bold(text)
    return STRAY.sub("", LOST_I.sub("ิ", text))


def clean_pages(pages):
    """Tidy PDF text: drop running headers, undo doubled characters and loose Thai vowels."""
    seen = Counter(line.strip() for page in pages for line in set(page.split("\n")) if line.strip())
    running = {line for line, count in seen.items() if count >= max(5, 0.3 * len(pages))}
    cleaned = []
    for page in pages:
        lines = []
        for line in page.split("\n"):
            text = line.strip()
            if text in running:
                continue
            text = DOUBLED_MARK.sub(r"\1", fix_glyphs(_undouble(text))).replace("ำา", "ำ")
            if JUNK.search(text) and len(text) < 40:
                continue
            lines.append(LOOSE_AM.sub(r"\1ำ", text))
        cleaned.append("\n".join(lines))
    return cleaned


def printed_page_map(raw_pages, meta=None):
    """Extract 1-based PDF page -> printed page map dynamically from page text or metadata."""
    if meta and isinstance(meta.get("printedPages"), dict):
        return {int(k): int(v) for k, v in meta["printedPages"].items()}
    if meta and isinstance(meta.get("printedPageOffset"), int):
        offset = meta["printedPageOffset"]
        return {i: i - offset for i in range(1, len(raw_pages) + 1) if i - offset >= 1}

    # 1. Explicit section-footer patterns (handles per-part numbering resets)
    anchors = {}
    for i, text in enumerate(raw_pages, 1):
        match = re.search(r"ส่วนที่\s*\d+\s*หน้า\s*(\d+)\s*/\s*\d+", text)
        if match:
            anchors[i] = int(match.group(1))
            continue
        match = re.search(r"ส่วนที่\s*\d+[^\n]*?\b(\d+)\s*(?:\n#MARKER:PART_|\Z)", text)
        if match:
            anchors[i] = int(match.group(1))
    if len(anchors) >= max(5, len(raw_pages) // 5):
        return anchors

    # 2. Report-level header/tail page numbers (single-page or 2-page spread)
    candidates, spreads = {}, {}
    for i, text in enumerate(raw_pages, 1):
        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
        if not lines:
            continue
        for k in range(len(lines) - 1, max(-1, len(lines) - 4), -1):
            if lines[k].startswith("#MARKER:PART_") and k >= 2 and lines[k - 1].isdigit() and lines[k - 2].isdigit():
                v1, v2 = int(lines[k - 2]), int(lines[k - 1])
                if v1 > v2 and 1 <= v1 <= len(raw_pages) + 50:
                    candidates[i] = v1
                    break
        if i in candidates:
            continue
        spread = re.match(r"^(\d{1,3})\s+(\d{1,3})$", lines[-1])
        if spread and int(spread.group(2)) == int(spread.group(1)) + 1:
            spreads[i] = int(spread.group(1))
            continue
        if re.fullmatch(r"\d{1,3}", lines[0]) and 1 <= int(lines[0]) <= len(raw_pages) + 50:
            candidates[i] = int(lines[0])

    consistent = {
        i: val for i, val in candidates.items()
        if any(j in candidates and (val - candidates[j]) == (i - j) for j in (i - 1, i + 1, i - 2, i + 2))
    }
    result = dict(consistent)
    for i, val in spreads.items():
        if (any(j in spreads and (val - spreads[j]) == 2 * (i - j) for j in (i - 1, i + 1, i - 2, i + 2))
                or any(j in consistent and val - consistent[j] == i - j for j in range(max(1, i - 4), i))
                or any(j in consistent and consistent[j] - (val + 1) == j - i for j in range(i + 1, min(len(raw_pages), i + 4) + 1))):
            result[i] = val
    sorted_idx = sorted(consistent)
    for a, b in zip(sorted_idx, sorted_idx[1:]):
        if (a - consistent[a]) == (b - consistent[b]):
            offset = a - consistent[a]
            for j in range(a + 1, b):
                result[j] = j - offset
    if sorted_idx:
        first = sorted_idx[0]
        offset = first - consistent[first]
        for j in range(max(1, first - 2), first):
            if j not in result and str(j - offset) in raw_pages[j - 1]:
                result[j] = j - offset
    return result


def source_records(body, first, last):
    meta, pages = body["meta"], clean_pages(body["pages"])
    pmap = printed_page_map(body["pages"], meta)
    records = []
    for pdf_page in range(first, min(last, len(pages)) + 1):
        for number, chunk in enumerate(ingest.split_paragraphs(pages[pdf_page - 1]), start=1):
            if len(chunk) < 40:
                continue
            record = {
                "id": f"{meta['docId']}-p{pdf_page}-{number}", "docId": meta["docId"],
                "companyId": meta["companyId"], "kind": "research", "source": meta["source"],
                "title": meta["title"], "date": meta["date"], "page": pdf_page,
                "url": f"{meta['url']}#page={pdf_page}", "text": chunk,
            }
            if pdf_page in pmap:
                record["printedPage"] = pmap[pdf_page]
            records.append(record)
    return records


def multi_highlight_records(company_id, items, pages):
    """Quote-only records for a non-CPALL company: every quote must sit on that page word for word."""
    records = []
    for number, item in enumerate(items, start=1):
        on_page = [r for r in pages if r["page"] == item["page"]]
        if not on_page:
            raise ValueError(f"ไม่มีหน้า {item['page']} ของ {company_id}")
        page_text = " ".join(" ".join(r["text"] for r in on_page).split())
        for quote in item["quotes"]:
            if " ".join(quote.split()) not in page_text:
                raise ValueError(f"ไม่พบประโยคนี้ใน {company_id} หน้า {item['page']}: {quote[:40]}")
        base = on_page[0]
        record = {
            "id": f"{base['docId']}-p{item['page']}-highlight{number}", "docId": base["docId"],
            "companyId": company_id, "kind": base["kind"], "source": base["source"],
            "title": base["title"], "date": base["date"], "page": item["page"], "url": base["url"],
            "text": item["heading"] + ": " + " ".join(item["quotes"]),
        }
        if base.get("printedPage") is not None:
            record["printedPage"] = base["printedPage"]
        records.append(record)
    return records


def document_records(company_id, sources, source_dir=None):
    """Chunks of every extracted document of one company listed in sources.json (docs/sources/<docId>.json)."""
    source_dir = SOURCE_DIR if source_dir is None else source_dir
    records = []
    for doc in sources["documents"]:
        path = source_dir / f"{doc['docId']}.json"
        if doc["companyId"] == company_id and doc.get("extract") is not False and path.exists():
            first, last = doc.get("pages", [1, 10_000])
            records += source_records(json.loads(path.read_text(encoding="utf-8")), first, last)
    return records


def company_records(company_id, sources, notes, source_dir=None):
    records = document_records(company_id, sources, source_dir)
    items = (json.loads(MULTI_HIGHLIGHTS.read_text(encoding="utf-8"))["companies"].get(company_id, [])
             if MULTI_HIGHLIGHTS.exists() else [])
    records += multi_highlight_records(company_id, items, list(records)) if items else []
    docs = {"documents": [d for d in notes["documents"] if d["companyId"] == company_id]}
    return records + analyst_records(docs, company_id) + learning.knowledge_records(company_id)


def keep_embeddings(records, previous):
    kept = {(r["id"], r["text"]): r.get("embedding") for r in previous if r.get("embedding")}
    for record in records:
        vector = kept.get((record["id"], record["text"]))
        if vector:
            record["embedding"] = vector
    return records


def build(one_report_text, notes, previous=(), highlights=None, company_docs=None):
    kept = {(r["id"], r["text"]): r.get("embedding") for r in previous if r.get("embedding")}
    pages = one_report_records(one_report_text)
    records = (pages + (highlight_records(highlights, pages) if highlights else [])
               + analyst_records(notes) + (analyst_records(company_docs, source="company") if company_docs else [])
               + learning.knowledge_records("cpall"))
    for record in records:
        vector = kept.get((record["id"], record["text"]))
        if vector:
            record["embedding"] = vector
    return records


def load_json(path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def build_cpall(sources=None):
    """poc/data/kb.json: the CP ALL One Report text, highlights, Trinity notes, lessons, plus any
    CP ALL document added to sources.json (python3 -m poc.add_doc cpall <url>)."""
    previous = load_json(KB_FILE, [])
    sources = sources if sources is not None else load_json(SOURCES_FILE, {"documents": []})
    records = build(ONE_REPORT.read_text(encoding="utf-8"),
                    json.loads(ANALYST_NOTES.read_text(encoding="utf-8")), (),
                    json.loads(HIGHLIGHTS.read_text(encoding="utf-8")),
                    json.loads(COMPANY_DOCS.read_text(encoding="utf-8")))
    records = keep_embeddings(records + document_records("cpall", sources), previous)
    KB_FILE.write_text(json.dumps(records, ensure_ascii=False) + "\n", encoding="utf-8")
    return KB_FILE, records


def build_company(company_id, sources=None, notes=None):
    """Rebuild one company's knowledge-base file and return (path, records); embeddings of unchanged records are kept."""
    if company_id == "cpall":
        return build_cpall(sources)
    sources = sources if sources is not None else load_json(SOURCES_FILE, {"documents": []})
    notes = notes if notes is not None else load_json(TRINITY_NOTES, {"documents": []})
    KB_DIR.mkdir(parents=True, exist_ok=True)
    path = KB_DIR / f"{company_id}.json"
    rows = keep_embeddings(company_records(company_id, sources, notes), load_json(path, []))
    path.write_text(json.dumps(rows, ensure_ascii=False) + "\n", encoding="utf-8")
    return path, rows


def main():
    sources = load_json(SOURCES_FILE, {"documents": []})
    companies = ["cpall"] + sorted({doc["companyId"] for doc in sources["documents"]} - {"cpall"})
    for company_id in companies:
        path, rows = build_company(company_id, sources)
        missing = sum(1 for r in rows if not r.get("embedding"))
        print(f"เขียน {len(rows)} รายการลง {path} (ยังไม่มี embedding {missing})")
    print("ต่อไปรัน: python3 -m poc.embed && for f in poc/data/kb/*.json; do python3 -m poc.embed $f; done")

if __name__ == "__main__":
    main()
