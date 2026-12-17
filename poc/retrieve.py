"""Rank one company's evidence for a question (no external services).

Thai has no spaces between words, so scoring uses overlapping character
2- and 3-grams weighted by how rare they are inside the company's records.
Filtering by company happens before ranking, so another company's text can
never reach the model.
"""
import json
import math
import re
import unicodedata
from collections import Counter
from pathlib import Path

# Question words that carry no topic; removed before matching.
STOPWORDS = (
    "อย่างไร", "อะไร", "ไหม", "หรือไม่", "เท่าไร", "เท่าไหร่", "บ้าง", "ครับ", "ค่ะ",
    "คะ", "ทำไม", "ยังไง", "ของบริษัท", "บริษัท", "สำคัญ", "จะ", "ที่", "คือ", "มี",  # not "ได้": it is part of "รายได้"
    # Every record already belongs to the asked company, so its name only adds noise
    # (it matches web links such as www.cpall.co.th).
    "cp all", "cpall", "ซีพี ออลล์", "ซีพีออลล์",
    "advanc", "แอดวานซ์", "berli jucker", "เบอร์ลี่ ยุคเกอร์", "bjc", "osotspa", "โอสถสภา",
    "minor international", "ไมเนอร์",
)


COMPANIES_FILE = Path(__file__).resolve().parent / "data" / "companies.json"


# Companies whose flagship brand stands for the whole company in questions ("M-150 กำไรเท่าไร" means
# Osotspa's profit; AIS is ADVANC). Not CPALL or MINT: 7-Eleven, Makro and Swensen's pick a business line.
BRAND_IS_COMPANY = ("advanc", "bjc", "osp")


def _name_pattern():
    """Every ticker and company name of the five companies, plus the flagship brand of BRAND_IS_COMPANY.

    Records are already filtered to the asked company, so these names carry no topic: "M-150 กำไรสุทธิ"
    matched a subsidiary list ("PT. M-150 INDONESIA") instead of the profit sentence (B2, 14 Dec 2569).
    Short ASCII names ("ais", "osp", "mint") are removed only as whole words, never inside one."""
    names = set()
    for company in json.loads(COMPANIES_FILE.read_text(encoding="utf-8")):
        names.update([company["ticker"], *company["names"]])
        if company["companyId"] in BRAND_IS_COMPANY:
            names.update(next(iter(company["brands"].values()), []))
    names = sorted((unicodedata.normalize("NFC", n).lower() for n in names), key=len, reverse=True)
    parts = [rf"(?<![a-z0-9]){re.escape(n)}(?![a-z0-9])" if n.isascii() else re.escape(n) for n in names]
    return re.compile("|".join(parts))


NAMES = _name_pattern()


def _clean(text):
    text = unicodedata.normalize("NFC", text).lower()
    for word in STOPWORDS:
        text = text.replace(word, " ")
    return re.sub(r"[\s\W_]+", " ", text).strip()


def strip_names(question):
    """The question without company and brand names, for keyword matching only (the model still sees them).
    A question that is nothing but a name keeps it, so there is still something to match."""
    lowered = unicodedata.normalize("NFC", question).lower()
    stripped = NAMES.sub(" ", lowered)
    return stripped if _clean(stripped) else question


def grams(text):
    found = Counter()
    for piece in _clean(text).split():
        if piece.isascii():
            found[piece] += 2
            continue
        for size in (2, 3):
            for i in range(len(piece) - size + 1):
                found[piece[i:i + size]] += 1
    return found


KINDS = ("research", "learning", "service")

# Names the documents use for the same thing (One Report Thai wording vs. analyst English shorthand).
# Each group: if any name is in the question, the others are added for keyword matching.
SYNONYMS = (
    ("sssg", "same-store-sales", "same store sales", "ยอดขายสาขาเดิม", "ยอดขายจากสาขาเดิม"),
    ("sg&a", "ค่าใช้จ่ายในการขายและบริหาร", "ค่าใช้จ่ายขายและบริหาร"),
    ("กำไรสุทธิ", "net profit"),
    ("รายได้รวม", "รวมรายได้", "total revenue"),
    ("รายได้จากการขาย", "ยอดขายรวม", "sales revenue"),
    ("อัตรากำไรขั้นต้น", "gross margin", "gross profit margin"),
    ("ปันผล", "dividend"),
    ("เซเว่น", "7-11", "7-eleven", "เซเว่นอีเลฟเว่น"),
    ("แม็คโคร", "makro", "แมคโคร"),
    ("โลตัส", "lotus's", "lotus"),
    ("ไตรมาส 1", "1q"), ("ไตรมาส 2", "2q"), ("ไตรมาส 3", "3q"), ("ไตรมาส 4", "4q"),
)


QUARTER = re.compile(r"(?:ไตรมาส(?:ที่)?|q)\s*([1-4])\s*(?:ปี|/)?\s*((?:25|20)\d\d)", re.I)


def _ad(year):
    year = int(year)
    return year - 543 if year > 2400 else year


YEAR = re.compile(r"(?<!\d)((?:25|20)\d\d)(?!\d)")
SHORT_QUARTER = re.compile(r"\b([1-4])q(\d\d)\b", re.I)
OFF_PERIOD = 0.6  # a passage about another year or quarter than the one asked is usually the wrong one
# Highlight records quote a page's headline numbers word for word (company_highlights*.json, checked by
# build_kb). Long table chunks that repeat "กำไรสุทธิ" across many years outscored them (B2, 14 Dec 2569).
HIGHLIGHT_BOOST = 1.5


def periods(text):
    """({years as AD}, {quarters as '1q26'}) named in a text, Thai or analyst style."""
    lowered = unicodedata.normalize("NFC", text).lower()
    years = {_ad(y) for y in YEAR.findall(lowered)}
    quarters = {f"{q}q{_ad(y) % 100:02d}" for q, y in QUARTER.findall(lowered)}
    quarters |= {f"{q}q{y}" for q, y in SHORT_QUARTER.findall(lowered)}
    return years, quarters


# The latest full year in the knowledge base (One Report 2568 of every company). "ปีที่แล้ว" asked in
# 2569 means 2568, and naming the year lets the period check prefer that year's pages (B2, 14 Dec 2569).
LATEST_YEAR = "2568"
LAST_YEAR = re.compile(r"ปีที่แล้ว|ปีก่อน|ปีล่าสุด|ปีที่ผ่านมา|last\s+year|latest\s+year", re.I)


def expand(question):
    """The question plus other names for terms in it, and its periods as the analysts write them
    ("ไตรมาส 1 ปี 2569" -> 1Q26): One Report uses Thai years, Trinity writes 1Q26."""
    lowered = unicodedata.normalize("NFC", question).lower()
    extra = [f"{q}q{_ad(y) % 100:02d}" for q, y in QUARTER.findall(lowered)]
    if LAST_YEAR.search(lowered) and not YEAR.search(lowered):
        extra.append(f"ปี {LATEST_YEAR}")

    for group in SYNONYMS:
        if any(name in lowered for name in group):
            extra += [name for name in group if name not in lowered]
    return question if not extra else f"{question} {' '.join(extra)}"


def _bm25(question, pool):
    # the title names the period of a report ("ประกาศกำไร 1Q26"), so it counts too
    bags = [grams(f"{row.get('title', '')} {row['text']}") for row in pool]
    doc_freq = Counter(g for bag in bags for g in bag)
    total = len(pool)
    query = grams(question)
    asked_years, asked_quarters = periods(question)
    wants_analyst = any(term in unicodedata.normalize("NFC", question).lower() for term in ("บทวิเคราะห์", "trinity", "นักวิเคราะห์"))
    scores = []
    for row, bag in zip(pool, bags):
        score = sum(
            math.log(1 + total / doc_freq[g]) * min(count, bag[g])
            for g, count in query.items() if g in bag
        )
        # Prefer focused passages over long ones that match by chance.
        if asked_years or asked_quarters:
            years, quarters = periods(f"{row.get('title', '')} {row['text']}")
            if (asked_quarters and quarters and not asked_quarters & quarters) or \
                    (asked_years and years and not asked_years & years):
                score *= OFF_PERIOD
        if wants_analyst and row.get("source") == "analyst":
            score *= 1.5
        if "-highlight" in row.get("id", ""):
            score *= HIGHLIGHT_BOOST
        scores.append(score / math.sqrt(1 + len(row["text"]) / 200))
    return scores


def _cosine(a, b):
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return dot / norm if norm else 0.0


def rerank(question, scored_candidates):
    """Second-stage rerank on top stage-1 candidates: boost exact period matches while preserving IDF order."""
    if len(scored_candidates) <= 1:
        return scored_candidates
    asked_years, asked_quarters = periods(question)
    if not asked_years and not asked_quarters:
        return scored_candidates

    def _reranked_score(item):
        base_score, row = item
        years, quarters = periods(f"{row.get('title', '')} {row['text']}")
        if (asked_quarters and (asked_quarters & quarters)) or (asked_years and (asked_years & years)):
            return base_score * 1.25
        return base_score

    return sorted(scored_candidates, key=lambda item: (_reranked_score(item), item[0]), reverse=True)


def search(question, records, company_id, limit=4, query_vector=None, kinds=KINDS, cosines=None):
    """cosines: {record id: similarity} already scored elsewhere (pgvector in Supabase, poc/kb_store.py),
    used instead of query_vector and the records' own embeddings."""
    pool = [
        row for row in records
        if row.get("companyId") == company_id and row.get("kind", "research") in kinds
    ]
    if not pool:
        return []
    lexical = _bm25(strip_names(question), pool)
    if cosines is not None:
        # a pool not fully embedded is ranked by keywords alone (same rule as for the records' own vectors)
        meanings = [cosines[row["id"]] for row in pool] if all(row["id"] in cosines for row in pool) else None
    elif query_vector is not None and all(row.get("embedding") for row in pool):
        meanings = [_cosine(query_vector, row["embedding"]) for row in pool]
    else:
        # No question vector, or a knowledge base still being embedded (free-tier quota) that would sink
        # every row without a vector: use keywords alone until the whole pool has embeddings.
        meanings = None
    if meanings is None:
        scored = [(score, row) for score, row in zip(lexical, pool) if score > 0]
        threshold = 0.25
    else:
        top = max(lexical) or 1.0
        # Real embeddings give every passage a similar cosine, so spread them over 0..1
        # (min-max within this company's pool) before blending with the keyword score.
        cosines = meanings
        low, high = min(cosines), max(cosines)
        spread = (high - low) or 1.0
        scored = [
            (0.5 * score / top + 0.5 * (cos - low) / spread, row)
            for score, cos, row in zip(lexical, cosines, pool)
        ]
        scored = [(score, row) for score, row in scored if score > 0]
        threshold = 0.5
    scored.sort(key=lambda pair: pair[0], reverse=True)
    if not scored:
        return []
    best = scored[0][0]
    eligible = [(score, row) for score, row in scored if score >= best * threshold]
    reranked = rerank(question, eligible[:max(limit * 4, 16)])
    return [row for _, row in reranked[:limit]]
