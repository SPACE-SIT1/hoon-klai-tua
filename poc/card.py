"""Draft a Research Card from the same evidence as Q&A, then let a person approve it.

    # 1) AI drafts each card field through the Q&A pipeline (needs AI_GATEWAY_API_KEY
    #    and HOON_AI_MODEL, or HOON_MODEL_PATH for the local model)
    python3 -m poc.card draft ban-klai

    # 2) A team member checks every sentence against the cited PDF page, edits the
    #    JSON if needed, then approves it. Only approved cards are served.
    python3 -m poc.card approve ban-klai --reviewer "ชื่อผู้ตรวจ"

Each field keeps the evidence IDs and page links it was built from, so the
reviewer can open the exact page. A field the AI cannot support stays empty
and is flagged for the reviewer instead of being guessed.
"""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path

from . import hosted, model, qa

CARDS_DIR = Path(__file__).resolve().parent / "data" / "cards"
FIELDS = (
    ("business", "บริษัททำธุรกิจอะไร และรายได้หลักมาจากไหน"),
    ("risk", "ความเสี่ยงสำคัญที่สุดของบริษัทคืออะไร"),
    ("impact", "ถ้าความเสี่ยงนั้นเกิดขึ้นจะกระทบธุรกิจส่วนไหน อย่างไร"),
)


def card_path(company_id):
    if not company_id.replace("-", "").isalnum():
        raise ValueError("รหัสบริษัทไม่ถูกต้อง")
    return CARDS_DIR / f"{company_id}.json"


def draft(company_id, provider):
    records = json.loads(qa.EVIDENCE_FILE.read_text(encoding="utf-8"))
    fields, flagged = {}, []
    for name, question in FIELDS:
        evidence = qa.find_evidence(question, records, company_id)
        answer = qa.generate_answer(question, evidence, provider=provider)
        if answer["status"] == "answered":
            fields[name] = {"text": answer["message"], "sources": answer["citations"]}
        else:
            fields[name] = {"text": "", "sources": []}
            flagged.append(name)
    return {
        "companyId": company_id,
        "status": "draft",
        "generatedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "model": os.environ.get("HOON_AI_MODEL") or "local",
        "needsWriting": flagged,
        "fields": fields,
        "reviewedBy": None,
        "reviewedAt": None,
    }


def approve(card, reviewer):
    if not reviewer.strip():
        raise ValueError("ต้องระบุชื่อผู้ตรวจ")
    missing = [n for n, f in card["fields"].items() if not f["text"].strip() or not f["sources"]]
    if missing:
        raise ValueError(f"ยังมีหัวข้อที่ไม่มีข้อความหรือที่มา: {', '.join(missing)}")
    return {**card, "status": "approved", "needsWriting": [], "reviewedBy": reviewer.strip(),
            "reviewedAt": datetime.now(timezone.utc).isoformat(timespec="seconds")}


def published(company_id):
    """Return the approved card, or None while it is missing or still a draft."""
    try:
        card = json.loads(card_path(company_id).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return card if card.get("status") == "approved" else None


def main(argv=None):
    parser = argparse.ArgumentParser(description="ร่างและอนุมัติ Research Card")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("draft").add_argument("company")
    approve_cmd = sub.add_parser("approve")
    approve_cmd.add_argument("company")
    approve_cmd.add_argument("--reviewer", required=True)
    args = parser.parse_args(argv)

    path = card_path(args.company)
    if args.command == "draft":
        provider = hosted.answer if os.environ.get("AI_GATEWAY_API_KEY") else model.answer
        card = draft(args.company, provider)
        CARDS_DIR.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(card, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"บันทึกร่างการ์ดที่ {path} (สถานะ draft ยังไม่แสดงบนเว็บ)")
        if card["needsWriting"]:
            print(f"หัวข้อที่ AI หาหลักฐานไม่พอ ต้องเขียนเอง: {card['needsWriting']}")
    else:
        card = approve(json.loads(path.read_text(encoding="utf-8")), args.reviewer)
        path.write_text(json.dumps(card, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"อนุมัติการ์ด {args.company} โดย {card['reviewedBy']} แล้ว")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
