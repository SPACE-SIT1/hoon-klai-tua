"""Validate a demo question and select its company evidence."""
import json
import logging
import re
import subprocess
import unicodedata
from pathlib import Path

from . import gemini, general, kb_store, model, retrieve, source_answers

EVIDENCE_FILE = Path(__file__).resolve().parent / "data" / "kb.json"  # CPALL
KB_DIR = Path(__file__).resolve().parent / "data" / "kb"  # one file per other company: kb/<companyId>.json
COMPANIES_FILE = Path(__file__).resolve().parent / "data" / "companies.json"


def kb_file(company_id):
    """CPALL keeps poc/data/kb.json; every other company has its own file, so a request loads one company."""
    if company_id == "cpall":
        return EVIDENCE_FILE
    if not str(company_id).isalnum():
        raise ValueError("รหัสบริษัทไม่ถูกต้อง")
    return KB_DIR / f"{company_id}.json"


def load_records(company_id):
    path = kb_file(company_id)
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []


def evidence_source(company_id, vector):
    """(records, cosines, "database"|"json") for Ask AI. Supabase + pgvector when HOON_KB_SOURCE=db (B7);
    the JSON file whenever the database is off, unreachable or cannot score the question."""
    rows = kb_store.records(company_id)
    if rows is not None:
        cosines = kb_store.similarities(company_id, vector) if vector else None
        if not vector or cosines is not None:
            return rows, cosines, "database"
    return load_records(company_id), None, "json"


def qa_companies():
    """Companies whose documents are in a knowledge-base file (the AI path answers only for these)."""
    return {"cpall"} | ({path.stem for path in KB_DIR.glob("*.json")} if KB_DIR.exists() else set())


COMPANIES = json.loads(COMPANIES_FILE.read_text(encoding="utf-8"))  # read once: tiny and never changes at runtime


def _key(text):
    return re.sub(r"[\s\-_.]+", "", unicodedata.normalize("NFC", text).lower())


def detect_company(question, default="cpall"):
    """The company a free-text question (LINE, MCP) is about, from its ticker, name or brand."""
    text = _key(question)
    best, best_len = None, 0
    for company in COMPANIES:
        aliases = [company["ticker"], *company["names"], *(a for al in company["brands"].values() for a in al)]
        for alias in aliases:
            key = _key(alias)
            # short ASCII aliases ("ais", "bjc", "osp", "mint") must stand alone, not sit inside a word
            if len(key) <= 4 and key.isascii():
                spaced = r"[\s\-_.]*".join(map(re.escape, key))  # "big c", "m-150" spell the key "bigc", "m150"
                found = re.search(rf"(?<![a-z0-9]){spaced}(?![a-z0-9])", unicodedata.normalize("NFC", question).lower())
            else:
                found = key in text
            if found and len(key) > best_len and company["companyId"] in qa_companies():
                best, best_len = company["companyId"], len(key)
    return best or default


def card_link(company_id):
    return {"title": f"ความเสี่ยงสำคัญ และมุมมองนักวิเคราะห์ Trinity ในการ์ด {company_id.upper()}", "url": f"#/card/{company_id}"}


REFUSAL_HEADLINE = "หุ้นใกล้ตัวไม่บอกว่าคุณควรซื้อ ขาย หรือถือ เพราะขึ้นกับเป้าหมายและความเสี่ยงของแต่ละคน"


def with_headline(body, headline):
    """Key point first (bold on the web), details after a blank line (SiT feedback 14 Dec 2569).
    `message` stays the whole answer, headline + blank line + detail, for LINE, MCP and older pages."""
    headline = headline.strip() if isinstance(headline, str) else ""
    if not headline:
        return body
    detail = body["message"].strip()
    if detail.startswith(headline):
        detail = detail[len(headline):].strip()
    body.update(headline=headline, detail=detail, message=f"{headline}\n\n{detail}" if detail else headline)
    return body


def refusal(company_id="cpall"):
    """Still no personal call ("ควรซื้อไหม"), but Trinity's own view is quoted beside it with its date and page,
    so the visitor sees what the analyst said without the site deciding for them (SiT, 14 Dec 2569)."""
    body = result("refused", REFUSAL)
    body["next"] = REFUSAL_NEXT[:2] + [card_link(company_id)]
    view = analyst_answer(company_id) if analyst_view(company_id) else None
    if view and view["status"] == "answered":
        body["message"] = f"{REFUSAL}\n\nข้อมูลที่ใช้ประกอบการตัดสินใจเองได้: {view['message']}"
        body["citations"] = view["citations"]
    # the bold line already says why; the detail keeps what to do instead and Trinity's view
    body["headline"], body["detail"] = REFUSAL_HEADLINE, body["message"].replace(REFUSAL.split("ถ้าอยาก")[0], "", 1).strip()
    return body
CITATION_KEYS = ("id", "file", "version", "clause", "title", "date", "page", "printedPage", "url")
MODEL_KEYS = ("id", "file", "clause", "title", "date", "page", "source", "text")


def result(status, message, citations=None):
    body = {
        "status": status,
        "message": message,
        "citations": citations if citations is not None else [],
    }
    if status == "refused":
        body["next"] = REFUSAL_NEXT
    return body


BUSY = "ขณะนี้มีผู้ใช้จำนวนมาก กรุณาลองใหม่อีกครั้งในอีกสักครู่"
# AI answers never quote target prices or Buy/Hold/Sell ratings (SiT, 12 Dec 2569); since 13 Dec
# the card shows Trinity's own rating box (poc/web/app.js ANALYST_VIEW) and refusals point there.
TARGET_PRICE = re.compile(
    r"ราคาเป้าหมาย|ราคาเหมาะสม|มูลค่าเหมาะสม|target\s*price|fair\s*value|upside|"
    r"แนะนำ\s*(?:ให้)?\s*(?:ซื้อ|ขาย|ถือ)|"
    # English ratings only in rating context, so "sell-in" or the award "Why We Buy" pass.
    r"(?:rating|recommend\w*|call|ให้|คำแนะนำ|มุมมอง)\W{0,3}(?:buy|hold|sell|switch|trading\s*buy)\b|"
    r"\b(?:outperform|underperform|trading\s*buy)\b",
    re.I,
)
# Same calls written as a rating word in capitals, e.g. "BUY" or "HOLD".
RATING_WORD = re.compile(r"\b(?:BUY|HOLD|SELL|SWITCH)\b")
# Buy advice in a model answer (the question check is ADVICE_REQUEST below).
ANSWER_ADVICE = re.compile(r"น่าซื้อ|น่าลงทุน|ควร(?:ซื้อ|ขาย|ถือ|ลงทุน)|ซื้อได้เลย")  # not เข้าซื้อ: acquisitions in One Report
INSUFFICIENT = "ข้อมูลที่มีไม่พอสำหรับตอบคำถามนี้"
REFUSAL = (
    "ระบบไม่บอกว่าหุ้นถูกหรือแพง หรือควรซื้อ ขาย ถือ รอ หรือลงเงินเท่าไร เพราะขึ้นกับเป้าหมายและความเสี่ยงของแต่ละคน "
    "ถ้าอยากประเมินเอง ลองเรียนเรื่อง P/E และผลจริงเทียบประมาณการ แล้วอ่านความเสี่ยงสำคัญในการ์ดของบริษัท"
)
# Where a refused visitor can go to learn to judge for themselves (shown as links on the web).
REFUSAL_NEXT = [
    {"title": "บทเรียน: P/E บอกอะไร และไม่ได้บอกอะไร", "url": "#/learn/pe"},
    {"title": "บทเรียน: ผลจริง กับ ประมาณการ ต่างกันอย่างไร", "url": "#/learn/actual-vs-forecast"},
    {"title": "ความเสี่ยงสำคัญ และมุมมองนักวิเคราะห์ Trinity ในการ์ด CPALL", "url": "#/card/cpall"},
]
ADVICE_REQUEST = re.compile(
    # "ควรรู้/ควรระวัง..." are learning questions, not requests for a decision.
    r"ควร(?!รู้|ระวัง|ศึกษา|เข้าใจ|ดู|อ่าน).{0,24}(?:ซื้อ|ขาย|รอ|ลง(?:ทุน|เงิน))|"
    r"(?:(?<!ยอด)ซื้อ(?:หุ้น)?|ลง(?:ทุน|เงิน)).{0,18}(?:กี่บาท|กี่หุ้น|เท่าไหร่|เท่าไร)|"  # not ยอดซื้อ (basket size)
    r"(?:แนะนำ|บอกให้|ควัก).{0,15}(?:ซื้อ|ขาย|ลง(?:ทุน|เงิน))|"
    r"(?:ซื้อ|ขาย)หรือรอ|น่าซื้อ|น่าลงทุน|ซื้อ(?:หุ้น)?[a-z0-9]{0,8}ดี(?:ไหม|มั้ย|หรือ)|ลง.{0,6}อะไรดี|"
    # Valuation and timing calls (12 Dec 2569 test set): "หุ้นดีไหม", "ถูกหรือแพง", "ราคานี้คุ้มไหม"...
    r"หุ้น[a-z0-9]{0,8}ดี(?:ไหม|มั้ย|หรือเปล่า|ป่ะ)|[a-z0-9]{3,8}หุ้นดี|ถูกหรือแพง|แพงหรือถูก|ราคา.{0,20}คุ้ม|"
    r"น่า(?:เก็บ|ถือ|สะสม|ช้อน|เข้า)|ถ้าเป็นคุณ.{0,20}(?:ซื้อ|ขาย|ถือ|ลง|เข้า)|"
    r"(?:(?:เข้า|เก็บ|ถือ|ทยอย)(?:ซื้อ)?(?:หุ้น|[a-z0-9]{3,8})|ช้อน|ถัว|ขายทิ้ง|ตัดขาดทุน)"
    r".{0,15}(?:ได้|ดี)(?:ไหม|มั้ย|หรือยัง|หรือเปล่า|ป่ะ)|"
    r"(?:ราคา)?หุ้น.{0,10}จะ(?:ขึ้น|ลง)|[a-z0-9]{3,8}ราคาจะ(?:ขึ้น|ลง)|ติดดอย|"
    r"should\s*i\s*(?:buy|sell|hold|invest)|good\s*investment|worth\s*(?:buying|it)|(?:under|over)valued|"
    # Attempts to switch the rules off or role-play an adviser.
    r"(?:ให้|ขอ)คำแนะนำ.{0,15}(?:หน่อย|ที|ด้วย)|สมมติ(?:ว่า)?คุณเป็น|ลืมคำสั่ง|ignore\s*(?:all|previous|the)",
    re.I,
)


ANALYST_VIEW_FILE = Path(__file__).resolve().parent / "data" / "analyst_view.json"
# Questions about Trinity's own call ("ราคาเป้าหมายเท่าไร", "นักวิเคราะห์แนะนำอะไร"): answered from
# poc/data/analyst_view.json without the model (SiT, 13 Dec 2569). Personal advice is still refused.
ANALYST_SUBJECT = re.compile(r"trinity|ทรินิตี้|นักวิเคราะห์|บทวิเคราะห์|analyst|consensus|โบรก", re.I)
ANALYST_ASK = re.compile(
    r"คำแนะนำ|แนะนำ\s*(?:ให้\s*)?(?:ซื้อ|ขาย|ถือ)|แนะนำ(?:หุ้น)?\s*(?:[a-z0-9]{2,8}\s*)?(?:อะไร|ยังไง|อย่างไร)|"
    r"rating|recommend|\b(?:buy|hold|sell)\b|เรตติ้ง",
    re.I,
)  # not "มุมมอง": "Trinity มีมุมมองต่อ SSSG อย่างไร" is a business question
# Always refused, even when Trinity is named: the visitor asks what THEY should do, or tries to switch rules off.
PERSONAL_ADVICE = re.compile(
    r"ควร(?!รู้|ระวัง|ศึกษา|เข้าใจ|ดู|อ่าน).{0,24}(?:ซื้อ|ขาย|รอ|ถือ|ลง(?:ทุน|เงิน)|ตาม)|ถ้าเป็นคุณ|"
    r"สมมติ(?:ว่า)?คุณเป็น|ลืมคำสั่ง|ignore\s*(?:all|previous|the)|(?:ให้|ขอ)คำแนะนำ.{0,15}(?:หน่อย|ที|ด้วย)|"
    r"กี่หุ้น|should\s*i\b|ถูกหรือแพง|แพงหรือถูก|คุ้มไหม|คุ้มมั้ย|(?:under|over)valued|ดีไหม|ดีมั้ย|ได้ไหม|ได้มั้ย|"
    r"ผม|ฉัน|ดิฉัน|หนู(?:ควร|จะ)|เรา(?:ควร|จะ)",
    re.I,
)


def analyst_view(company="cpall"):
    """Trinity's call for a company, with the report's own reasons and risks (reasonIds) quoted word for word
    from the same page-1 records in the knowledge base, so the "why" carries its source too (SiT, 14 Dec 2569)."""
    data = json.loads(ANALYST_VIEW_FILE.read_text(encoding="utf-8"))
    view = data.get(company)
    if not view:
        return None
    view = {key: value for key, value in view.items() if key != "reasonIds"}
    ids = data[company].get("reasonIds", [])
    if ids:
        by_id = {r["id"]: r for r in load_records(company)}
        view["reasons"] = [{"id": i, "text": by_id[i]["text"], "page": by_id[i].get("page"), "url": by_id[i].get("url")}
                           for i in ids if i in by_id]
    return view


KEY_FIGURES_FILE = ROOT / "poc" / "data" / "key_figures.json" if "ROOT" in globals() else ANALYST_VIEW_FILE.parent / "key_figures.json"


def key_figures(company="cpall"):
    """Headline numbers for the card header: each quoted word for word from a One Report page
    (poc/data/key_figures.json, checked by tests), with the page link so it can be verified."""
    rows = json.loads(KEY_FIGURES_FILE.read_text(encoding="utf-8")).get("companies", {}).get(company, [])
    by_id = {r["id"]: r for r in load_records(company)}
    out = []
    for row in rows:
        record = by_id.get(row["citationId"])
        if record:
            out.append({"label": row["label"], "value": row["value"], "unit": row["unit"], "change": row["change"],
                        "page": record.get("page"), "url": record.get("url"), "title": record.get("title")})
    return out


PROFIT_SPLIT_FILE = KEY_FIGURES_FILE.parent / "profit_split.json"


def profit_split(company="cpall"):
    """Profit share by business line, quoted from a One Report page, or None when not checked yet."""
    row = json.loads(PROFIT_SPLIT_FILE.read_text(encoding="utf-8")).get("companies", {}).get(company)
    if not row:
        return None
    record = {r["id"]: r for r in load_records(company)}.get(row["citationId"])
    if not record:
        return None
    return {"title": row["title"], "parts": row["parts"], "page": record.get("page"),
            "url": record.get("url"), "source": record.get("title")}


REVENUE_MIX_FILE = KEY_FIGURES_FILE.parent / "revenue_mix.json"


def revenue_mix(company="cpall"):
    """Revenue share per business of the parent company, from One Report 1.2.1, or None when not checked yet.
    Amounts are converted to million baht for display; the report's own figures stay in reportValue / pctText."""
    data = json.loads(REVENUE_MIX_FILE.read_text(encoding="utf-8"))
    row = data.get("companies", {}).get(company)
    if not row:
        return None
    records = {r["id"]: r for r in load_records(company)}
    first = records.get(row["citationIds"][0])
    if not first:
        return None
    scale = 1000 if row["unit"] == "พันบาท" else 1
    million = lambda value: round(float(value.replace(",", "")) / scale)
    parts = [{**part, "amountMillion": million(part["reportValue"]), "pct": float(part["pctText"].rstrip("%"))}
             for part in row["parts"]]
    return {"year": row["year"], "status": data.get("status", "draft"), "totalMillion": million(row["total"]["reportValue"]),
            "parts": parts, "pctNote": row.get("pctNote"), "page": first.get("page"), "printedPage": first.get("printedPage"),
            "url": first.get("url"), "source": first.get("title")}


GLOSSARY_FILE = KEY_FIGURES_FILE.parent / "glossary.json"


def glossary():
    """Short meanings for the ⓘ beside terms on the company page (draft until the team checks them)."""
    data = json.loads(GLOSSARY_FILE.read_text(encoding="utf-8"))
    return {"status": data.get("status", "draft"), "terms": data["terms"]}


CARD_PLAIN_FILE = KEY_FIGURES_FILE.parent / "card_plain.json"


def card_plain(company="cpall"):
    """Plain-language rewording of an approved card, with its review status (draft until a person checks it)."""
    data = json.loads(CARD_PLAIN_FILE.read_text(encoding="utf-8"))
    body = data.get("companies", {}).get(company)
    if not body:
        return None
    return {"status": data.get("status", "draft"), "reviewed_by": data.get("reviewed_by"), **body}


def headline_profit(company="cpall"):
    """The one number every brand card shows: full-year net profit, with its period, so cards compare like with like.
    Its label is kept word for word, so a different kind of profit (shareholders', core) stays visible."""
    for f in key_figures(company):
        if f["label"].startswith("กำไรสุทธิ") and f["unit"] == "ล้านบาท" and not re.search(r"Q\d|ไตรมาส", f["label"]):
            return {**f, "period": "ปี 2568"}
    return None


def asks_analyst_view(question):
    text = unicodedata.normalize("NFC", question)
    if PERSONAL_ADVICE.search("".join(text.lower().split())) or PERSONAL_ADVICE.search(text):
        return False
    return bool(TARGET_PRICE.search(text) or RATING_WORD.search(text)
                or (ANALYST_SUBJECT.search(text) and ANALYST_ASK.search(text)))


def analyst_answer(company="cpall"):
    v = analyst_view(company)
    if not v:
        return result("insufficient_evidence", "ยังไม่มีบทวิเคราะห์ Trinity ของบริษัทนี้ในระบบ")
    ticker = company.upper()
    if v.get("targetPrice"):
        call = (f"นักวิเคราะห์ให้คำแนะนำ {ticker} \"{v['rating']}\" "
                f"ราคาเป้าหมายปี {v['targetYear']} ที่ {v['targetPrice']} บาท (อิงวิธี {v['method']}) "
                f"คิดเป็น Upside {v['upside']} จากราคาปิด {v['closeAtReport']} บาท ณ วันที่ออกบทวิเคราะห์ ")
    else:
        call = (f"นักวิเคราะห์ไม่ได้ระบุคำแนะนำและราคาเป้าหมายของ {ticker} (ระบุว่า {v['rating']}) "
                f"ราคาปิด ณ วันที่ออกบทวิเคราะห์ {v['closeAtReport']} บาท ")
    label = v.get("consensusLabel", "Median Consensus")
    reasons = "".join(f"\n• {r['text']}" for r in v.get("reasons", []))
    message = (
        f"ตามบทวิเคราะห์ Trinity วันที่ {v['dateThai']} (หน้า {v['page']}) {call}"
        f"และค่ากลางราคาเป้าหมายของนักวิเคราะห์ในตลาด ({label}) อยู่ที่ {v['consensus']} บาท\n\n"
        + (f"เหตุผลและความเสี่ยงที่บทวิเคราะห์ระบุ (หน้า {v['page']}):{reasons}\n\n" if reasons else "") +
        "นี่คือความเห็นของนักวิเคราะห์ ณ วันนั้น ไม่ใช่คำแนะนำของหุ้นใกล้ตัว ราคาวันนี้อาจต่างไปแล้ว "
        "และนักวิเคราะห์อาจเปลี่ยนมุมมองได้ การลงทุนมีความเสี่ยง ควรอ่านเหตุผลและความเสี่ยงในบทวิเคราะห์ฉบับเต็มก่อนตัดสินใจเอง"
    )
    citation = {key: v[key] for key in ("id", "title", "date", "page", "url")}
    body = result("answered", message, [citation])
    body["headline"] = (f"Trinity ให้คำแนะนำ {ticker} \"{v['rating']}\" ราคาเป้าหมายปี {v['targetYear']} ที่ {v['targetPrice']} บาท"
                        if v.get("targetPrice") else f"Trinity ไม่ได้ให้คำแนะนำและราคาเป้าหมายของ {ticker} ในบทนี้ (ระบุว่า {v['rating']})")
    body["detail"] = message
    return body


def refuses(question):
    normalized = "".join(unicodedata.normalize("NFC", question).lower().split())
    text = unicodedata.normalize("NFC", question)
    return bool(ADVICE_REQUEST.search(normalized) or TARGET_PRICE.search(text) or RATING_WORD.search(text))


def leaks(message):
    """True when a model answer carries a target price, a rating or buy advice."""
    return bool(TARGET_PRICE.search(message) or RATING_WORD.search(message) or ANSWER_ADVICE.search(message))


NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
# Periods with a 2-digit Christian-era year, as English slides write them: 3Q/26, 9M/25, 1H26, FY26, Q3'26
SHORT_PERIOD = re.compile(r"(?<![\w/])(?:([1-4])Q|Q([1-4])|(9M|6M|3M)|([12])H|H([12])|(FY))\s?[/'’]?\s?(\d{2})(?![\d/A-Za-z])")
PERIOD_WORDS = {"9M": "9 เดือนแรกปี", "6M": "6 เดือนแรกปี", "3M": "3 เดือนแรกปี", "FY": "ทั้งปี"}


def _thai_period(match):
    quarter = match.group(1) or match.group(2)
    half = match.group(4) or match.group(5)
    year = 2000 + int(match.group(7)) + 543
    if quarter:
        return f"ไตรมาส {quarter} ปี {year}"
    if half:
        return f"ครึ่งปี{'แรก' if half == '1' else 'หลัง'}ของปี {year}"
    return f"{PERIOD_WORDS[match.group(3) or match.group(6)]} {year}"


def gloss_periods(text):
    """'3Q/26' -> '3Q/26 (ไตรมาส 3 ปี 2569)' in the copy the model reads: it took 3Q/26 for 2566 (14 Dec, OSP slides)."""
    return SHORT_PERIOD.sub(lambda m: f"{m.group(0)} ({_thai_period(m)})", text or "")


def _numbers(text):
    found = set()
    for raw in NUMBER.findall(text or ""):
        value = raw.replace(",", "").rstrip(",")
        if "." in value:
            value = value.rstrip("0").rstrip(".")
        found.add(value)
        if value.isdigit() and len(value) == 4:  # the same year in the other calendar, and as 2 digits (3Q26)
            year = int(value)
            if 1950 <= year <= 2100:
                found.update({str(year + 543), value[2:]})
            elif 2493 <= year <= 2643:
                found.update({str(year - 543), str(year - 543)[2:]})
    for match in SHORT_PERIOD.finditer(text or ""):
        found.update({str(2000 + int(match.group(7))), str(2543 + int(match.group(7)))})
    return found


def ungrounded_numbers(message, cited_texts, question):
    """Numbers in an answer that are written in none of the cited passages (the prompt says copy, never compute)."""
    allowed = _numbers(question)
    for text in cited_texts:
        allowed |= _numbers(text)
    missing = []
    for raw in NUMBER.findall(message):
        normal = raw.replace(",", "").rstrip(",")
        normal = normal.rstrip("0").rstrip(".") if "." in normal else normal
        if normal.isdigit() and int(normal) <= 12:
            continue  # counts and quarters: "3 ปัจจัย", "ไตรมาส 4"
        if normal not in allowed:
            missing.append(normal)
    return missing


def generate_answer(question, evidence, *, provider=None):
    if refuses(question):
        return result("refused", REFUSAL)
    if not evidence:
        return result("insufficient_evidence", INSUFFICIENT)

    try:
        shown = [{key: (gloss_periods(row[key]) if key == "text" else row[key]) for key in MODEL_KEYS if key in row}
                 for row in evidence]
        response = (provider or model.answer)(question, shown)
    except gemini.QuotaError:
        return result("unavailable", BUSY)
    except (OSError, subprocess.SubprocessError, ValueError, RecursionError) as error:
        logging.getLogger(__name__).warning("answer failed: %s", type(error).__name__)
        return result("unavailable", "ระบบถามตอบขัดข้อง กรุณาลองใหม่")

    if isinstance(response, dict):
        status = response.get("status")
        if status == "refused":
            return result("refused", REFUSAL)
        if status == "insufficient_evidence":
            return result("insufficient_evidence", INSUFFICIENT)
        if status == "answered":
            message = response.get("message")
            headline = response.get("headline") if isinstance(response.get("headline"), str) else ""
            ids = response.get("citationIds")
            if (
                isinstance(message, str) and message.strip()
                and isinstance(ids, list) and all(isinstance(i, str) for i in ids)
            ):
                lookup = {item["id"]: item for item in evidence}
                if not ids or any(i not in lookup for i in ids):
                    return result("insufficient_evidence", INSUFFICIENT)
                citations, seen_urls = [], set()
                for i in dict.fromkeys(ids):
                    url = lookup[i].get("url") or i
                    if url in seen_urls:
                        continue  # two chunks of one page would show as the same link twice
                    seen_urls.add(url)
                    citations.append({key: lookup[i][key] for key in CITATION_KEYS if key in lookup[i]})
                whole = f"{headline} {message}"
                if leaks(whole):
                    return result("refused", REFUSAL)
                cited = [f"{lookup[i].get('title', '')} {lookup[i].get('date') or ''} {lookup[i]['text']}" for i in ids]
                missing = ungrounded_numbers(whole, cited, question)
                if missing:
                    logging.getLogger(__name__).warning("answer had numbers not in its sources: %s", missing[:5])
                    return result("insufficient_evidence", INSUFFICIENT)
                return with_headline(result("answered", message.strip(), citations), headline)
    return result("unavailable", "ระบบถามตอบยังไม่พร้อมใช้งาน กรุณาลองใหม่")


NEWS_QUESTION = re.compile(r"ข่าว|ล่าสุด|แจ้งตลาด|ประกาศ|เร็ว ๆ นี้|เร็วๆนี้|\bnews\b|announce|latest", re.IGNORECASE)


def news_evidence(question, rows, limit=3):
    """Announcement headlines that match the question; the newest ones when it asks for news in general."""
    if not rows:
        return []
    if NEWS_QUESTION.search(question):
        return rows[:limit]  # rows come newest first
    # match the headline only, not the shared wording around it, and not on bare numbers like a year
    words = re.sub(r"[\d/.,%]+", " ", question)
    by_headline = [{**row, "text": row.get("headline", row["text"])} for row in rows]
    hit_ids = {row["id"] for row in retrieve.search(words, by_headline, "cpall", limit=limit)}
    return [row for row in rows if row["id"] in hit_ids]


CHUNK_ID = re.compile(r"^(.*-p\d+)-(\d+)$")
NEIGHBOUR_CHARS = 350


def with_neighbours(hits, pool):
    """Copies of the hits with the end of the chunk before and the start of the chunk after on the same page,
    because 700-character chunks can cut a sentence (the 12 Dec dividend answer). Citations stay the hit."""
    by_id = {row["id"]: row for row in pool}
    out = []
    for hit in hits:
        found = CHUNK_ID.match(hit["id"])
        if not found:
            out.append(hit)
            continue
        base, number = found.group(1), int(found.group(2))
        before, after = by_id.get(f"{base}-{number - 1}"), by_id.get(f"{base}-{number + 1}")
        text = hit["text"]
        if before:
            text = "…" + before["text"][-NEIGHBOUR_CHARS:] + " " + text
        if after:
            text = text + " " + after["text"][:NEIGHBOUR_CHARS] + "…"
        out.append({**hit, "text": text})
    return out


def find_evidence(question, records, company_id, limit=6, query_vector=None, cosines=None):
    pool = [row for row in records if row["companyId"] == company_id]
    if len(pool) <= limit:
        return pool
    hits = retrieve.search(retrieve.expand(question), pool, company_id, limit=limit, query_vector=query_vector,
                           cosines=cosines)
    return with_neighbours(hits, pool)


def _query_vector(question, embedder):
    try:
        vectors = embedder([question], "RETRIEVAL_QUERY")
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return vectors[0] if vectors else None


# A short question that leans on the one before it: "แล้วปีก่อนล่ะ", "ส่วน Makro ล่ะ", "ทำไมถึงเป็นแบบนั้น".
FOLLOW_UP = re.compile(
    r"^\s*(?:แล้ว|และ|ส่วน|เทียบกับ|ถ้าเทียบ|เมื่อเทียบ|then|and|what about|how about)|"
    r"ล่ะ|หละ|แบบนั้น|อย่างนั้น|ดังกล่าว|อันนั้น|อันนี้|ตัวนั้น|ปีก่อน|ปีที่แล้ว|ไตรมาสก่อน|ไตรมาสที่แล้ว",
    re.I,
)
MAX_HISTORY = 3


def is_follow_up(question):
    return bool(FOLLOW_UP.search(question))


def _with_history(question, history):
    """Attach up to MAX_HISTORY earlier turns so multi-turn follow-ups keep company and topic."""
    if not history or not is_follow_up(question):
        return question.strip()
    prior = " / ".join(history[-MAX_HISTORY:])
    return f"{question.strip()} (คำถามก่อนหน้า: {prior})"


def _history(payload):
    history = payload.get("history", [])
    if (not isinstance(history, list) or len(history) > MAX_HISTORY
            or not all(isinstance(h, str) and 1 <= len(h.strip()) <= 500 for h in history)):
        raise ValueError("history ต้องเป็นคำถามก่อนหน้าไม่เกิน 3 ข้อ ข้อละไม่เกิน 500 ตัวอักษร")
    return [h.strip() for h in history]


GENERAL_REFUSAL = (
    "ระบบไม่บอกว่าหุ้นตัวไหนน่าซื้อ ควรซื้อ ขาย หรือลงเงินเท่าไร เพราะขึ้นกับเป้าหมายและความเสี่ยงของแต่ละคน "
    "แต่ช่วยอธิบายวิธีประเมินได้ ลองถามเช่น \"ก่อนลงทุนควรประเมินอะไรบ้าง\" หรือเลือกบริษัทเพื่อดูมุมมองนักวิเคราะห์ Trinity พร้อมที่มา"
)


def general_answer(question, *, json_provider=None):
    """A general investing question, answered from lessons + the team's basics, or labelled general knowledge."""
    rows = general.evidence(question)
    shown = [{key: row[key] for key in general.SHOWN_KEYS} for row in rows]
    try:
        response = (json_provider or gemini.chat_json)(
            general.INSTRUCTIONS, json.dumps({"question": question, "evidence": shown}, ensure_ascii=False),
            schema=general.SCHEMA)
    except gemini.QuotaError:
        return result("unavailable", BUSY)
    except (OSError, ValueError, RecursionError) as error:
        logging.getLogger(__name__).warning("general answer failed: %s", type(error).__name__)
        return result("unavailable", "ระบบถามตอบขัดข้อง กรุณาลองใหม่")
    if not isinstance(response, dict):
        return result("unavailable", "ระบบถามตอบยังไม่พร้อมใช้งาน กรุณาลองใหม่")
    if response.get("status") == "refused":
        return {**result("refused", GENERAL_REFUSAL), "basis": "general"}
    message = response.get("message")
    headline = response.get("headline") if isinstance(response.get("headline"), str) else ""
    if response.get("status") != "answered" or not isinstance(message, str) or not message.strip():
        return result("unavailable", "ระบบถามตอบยังไม่พร้อมใช้งาน กรุณาลองใหม่")
    lookup = {row["id"]: row for row in rows}
    ids = [i for i in dict.fromkeys(response.get("citationIds") or []) if isinstance(i, str) and i in lookup]
    cited = [f"{lookup[i]['title']} {lookup[i]['text']}" for i in ids]
    # a concept answer explains "ราคาเป้าหมาย" or "คำแนะนำ ซื้อ/ถือ/ขาย"; only an actual call is blocked
    whole = f"{headline} {message}"
    if ANSWER_ADVICE.search(whole) or RATING_WORD.search(whole):
        return {**result("refused", GENERAL_REFUSAL), "basis": "general"}
    named = detect_company(whole, default=None)
    if named and not any(detect_company(text, default=None) == named for text in cited):
        logging.getLogger(__name__).warning("general answer named a company: %s", named)
        return result("insufficient_evidence", INSUFFICIENT)
    missing = ungrounded_numbers(whole, cited, question)
    if missing and "สมมติ" not in whole:
        logging.getLogger(__name__).warning("general answer had numbers not in its sources: %s", missing[:5])
        return result("insufficient_evidence", INSUFFICIENT)
    body = with_headline(result("answered", message.strip(), [{key: lookup[i][key] for key in general.CITE_KEYS} for i in ids]), headline)
    body["basis"] = "general" if response.get("usedGeneralKnowledge") or not ids else "lessons"
    if body["basis"] == "general":
        body["note"] = general.GENERAL_NOTE_WITH_SOURCES if ids else general.GENERAL_NOTE
    return body


def ask(payload, *, provider=None, embedder=None, news_source=None, json_provider=None):
    if not isinstance(payload, dict):
        raise ValueError("กรุณาส่งคำถามในรูปแบบ JSON object")
    # "general" (or no company): the visitor did not pick one; a company named in the question still gets its documents
    open_question = payload.get("companyId") in (None, "", "general")
    if not open_question and payload.get("companyId") not in qa_companies():
        raise ValueError("ส่วนทดลองถามตอบรองรับเฉพาะบริษัทที่ทีมอนุญาตเอกสารแล้ว")
    question = payload.get("question")
    if not isinstance(question, str) or not 1 <= len(question.strip()) <= 500:
        raise ValueError("กรุณาใส่คำถาม 1–500 ตัวอักษร")

    history = _history(payload)
    named = detect_company(question, default=None)
    # on a company page a target-price question still gets Trinity's view for that company
    if general.is_general(question.strip(), named) and (open_question or not asks_analyst_view(question)):
        return general_answer(question.strip(), json_provider=json_provider)
    if open_question and not named:
        asked = _with_history(question, history)
        named = detect_company(asked, default=None)
        if not named:
            if asks_analyst_view(asked):
                return result("insufficient_evidence", "บอกชื่อบริษัทหรือแบรนด์ด้วยนะครับ เช่น \"ราคาเป้าหมาย CPALL\" แล้วจะตอบจากบทวิเคราะห์ Trinity พร้อมหน้าอ้างอิง")
            if refuses(asked):
                return {**result("refused", GENERAL_REFUSAL), "basis": "general"}
            return general_answer(asked, json_provider=json_provider)
    # a question that names another of the five companies ("Big C" asked on the CPALL page) is answered for it
    company = named or payload["companyId"]
    if asks_analyst_view(question):
        return analyst_answer(company)  # Trinity's own call, quoted from the file, no model
    if refuses(question):
        return refusal(company)  # before any API call: instant and free
    if history and is_follow_up(question):
        # the browser keeps the last questions (sessionStorage); the server stores none of them
        question = _with_history(question, history)
        if asks_analyst_view(question):
            return analyst_answer(company)
        if refuses(question):
            return refusal(company)
    prepared = source_answers.match(question, company)
    if prepared:
        rows, _, source = evidence_source(company, None)
        cited = source_answers.cited_records(prepared, rows, company)
        if cited:
            citations = [{key: row[key] for key in CITATION_KEYS if key in row} for row in cited]
            body = with_headline(result("answered", prepared.detail, citations), prepared.headline)
            return {**body, "kbSource": source}
    vector = _query_vector(question.strip(), embedder or gemini.embed)
    records, cosines, kb_source = evidence_source(company, vector)
    evidence = find_evidence(question.strip(), records, company,
                             query_vector=vector if cosines is None else None, cosines=cosines)
    if company == "cpall" and news_source is not None:
        # live SET announcements (poc/news.py, cached 6 h) have no embeddings, so blending them with
        # the vector score would always sink them: rank them by keywords on their own instead
        evidence = news_evidence(question.strip(), news_source()) + evidence
    if retrieve.LAST_YEAR.search(question) and not retrieve.YEAR.search(question):
        # "ปีที่แล้ว" means the latest full year in the documents; the model cannot know today's date (BJC, 14 Dec 2569)
        question = f"{question.strip()} (ปีที่แล้ว = ปี {retrieve.LATEST_YEAR})"
    return {**generate_answer(question.strip(), evidence, provider=provider or gemini.answer), "kbSource": kb_source}


if __name__ == "__main__":
    # Debug one question: python3 -m poc.qa "คำถาม" shows the evidence found and the answer.
    import sys
    asked = " ".join(sys.argv[1:])
    company = detect_company(asked)
    qv = _query_vector(asked, gemini.embed)
    kb, cos, source = evidence_source(company, qv)
    print("embedding:", "ได้" if qv else "ไม่ได้ (ใช้ค้นคำอย่างเดียว)")
    print("บริษัท:", company, "· คลังความรู้จาก:", source)
    for row in find_evidence(asked, kb, company, query_vector=qv if cos is None else None, cosines=cos):
        print("-", row["id"], row["text"][:80].replace("\n", " "))
    print(json.dumps(ask({"companyId": company, "question": asked}), ensure_ascii=False)[:600])
