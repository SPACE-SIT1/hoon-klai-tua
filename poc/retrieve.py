"""Rank one company's evidence for a question (no external services).

Thai has no spaces between words, so scoring uses overlapping character
2- and 3-grams weighted by how rare they are inside the company's records.
Filtering by company happens before ranking, so another company's text can
never reach the model.
"""
import math
import re
import unicodedata
from collections import Counter

# Question words that carry no topic; removed before matching.
STOPWORDS = (
    "อย่างไร", "อะไร", "ไหม", "หรือไม่", "เท่าไร", "เท่าไหร่", "บ้าง", "ครับ", "ค่ะ",
    "คะ", "ทำไม", "ยังไง", "ของบริษัท", "บริษัท", "จะ", "ที่", "คือ", "มี",  # not "ได้": it is part of "รายได้"
    # Every record already belongs to the asked company, so its name only adds noise
    # (it matches web links such as www.cpall.co.th).
    "cp all", "cpall", "ซีพี ออลล์", "ซีพีออลล์",
)


def _clean(text):
    text = unicodedata.normalize("NFC", text).lower()
    for word in STOPWORDS:
        text = text.replace(word, " ")
    return re.sub(r"[\s\W_]+", " ", text).strip()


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
    ("รายได้รวม", "total revenue"),
    ("อัตรากำไรขั้นต้น", "gross margin", "gross profit margin"),
    ("ปันผล", "dividend"),
    ("เซเว่น", "7-11", "7-eleven", "เซเว่นอีเลฟเว่น"),
    ("แม็คโคร", "makro", "แมคโคร"),
    ("โลตัส", "lotus's", "lotus"),
    ("ไตรมาส 1", "1q"), ("ไตรมาส 2", "2q"), ("ไตรมาส 3", "3q"), ("ไตรมาส 4", "4q"),
)


def expand(question):
    """The question plus other names for terms in it."""
    lowered = unicodedata.normalize("NFC", question).lower()
    extra = []
    for group in SYNONYMS:
        if any(name in lowered for name in group):
            extra += [name for name in group if name not in lowered]
    return question if not extra else f"{question} {' '.join(extra)}"


def _bm25(question, pool):
    bags = [grams(row["text"]) for row in pool]
    doc_freq = Counter(g for bag in bags for g in bag)
    total = len(pool)
    query = grams(question)
    scores = []
    for row, bag in zip(pool, bags):
        score = sum(
            math.log(1 + total / doc_freq[g]) * min(count, bag[g])
            for g, count in query.items() if g in bag
        )
        # Prefer focused passages over long ones that match by chance.
        scores.append(score / math.sqrt(1 + len(row["text"]) / 200))
    return scores


def _cosine(a, b):
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return dot / norm if norm else 0.0


def search(question, records, company_id, limit=4, query_vector=None, kinds=KINDS):
    pool = [
        row for row in records
        if row.get("companyId") == company_id and row.get("kind", "research") in kinds
    ]
    if not pool:
        return []
    lexical = _bm25(question, pool)
    if query_vector is None:
        scored = [(score, row) for score, row in zip(lexical, pool) if score > 0]
        threshold = 0.25
    else:
        top = max(lexical) or 1.0
        # Real embeddings give every passage a similar cosine, so spread them over 0..1
        # (min-max within this company's pool) before blending with the keyword score.
        cosines = [_cosine(query_vector, row.get("embedding")) for row in pool]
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
    return [row for score, row in scored[:limit] if score >= best * threshold]
