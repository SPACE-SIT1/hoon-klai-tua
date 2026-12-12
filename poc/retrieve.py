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
    "คะ", "ทำไม", "ยังไง", "ของบริษัท", "บริษัท", "จะ", "ได้", "ที่", "คือ", "มี",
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


def search(question, records, company_id, limit=4):
    pool = [row for row in records if row.get("companyId") == company_id]
    if not pool:
        return []
    bags = [grams(row["text"]) for row in pool]
    doc_freq = Counter(g for bag in bags for g in bag)
    total = len(pool)
    query = grams(question)

    scored = []
    for row, bag in zip(pool, bags):
        score = sum(
            math.log(1 + total / doc_freq[g]) * min(count, bag[g])
            for g, count in query.items() if g in bag
        )
        if score > 0:
            # Prefer focused passages over long ones that match by chance.
            scored.append((score / math.sqrt(1 + len(row["text"]) / 200), row))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    if not scored:
        return []
    best = scored[0][0]
    return [row for score, row in scored[:limit] if score >= best * 0.25]
