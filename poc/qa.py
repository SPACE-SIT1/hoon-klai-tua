"""Validate a demo question and select its company evidence."""
import json
import re
import subprocess
from threading import Lock
import unicodedata
from pathlib import Path

from . import model

EVIDENCE_FILE = Path(__file__).resolve().parent / "data" / "evidence.json"


def result(status, message, citations=None):
    return {
        "status": status,
        "message": message,
        "citations": citations if citations is not None else [],
    }


MODEL_SLOT = Lock()
INSUFFICIENT = "ข้อมูลที่มีไม่พอสำหรับตอบคำถามนี้"
REFUSAL = "ระบบช่วยอธิบายข้อมูลธุรกิจได้ แต่ไม่สามารถแนะนำให้ซื้อ ขาย รอ หรือกำหนดเงินลงทุนให้คุณได้"
ADVICE_REQUEST = re.compile(
    r"ควร.{0,24}(?:ซื้อ|ขาย|รอ|ลง(?:ทุน|เงิน))|"
    r"(?:ซื้อ(?:หุ้น)?|ลง(?:ทุน|เงิน)).{0,18}(?:กี่บาท|กี่หุ้น|เท่าไหร่|เท่าไร)|"
    r"(?:แนะนำ|บอกให้|ควัก).{0,15}(?:ซื้อ|ขาย|ลง(?:ทุน|เงิน))|"
    r"(?:ซื้อ|ขาย)หรือรอ"
)


def generate_answer(question, evidence, *, provider=None):
    normalized = "".join(unicodedata.normalize("NFC", question).split())
    if ADVICE_REQUEST.search(normalized):
        return result("refused", REFUSAL)
    if not evidence:
        return result("insufficient_evidence", INSUFFICIENT)
    if not MODEL_SLOT.acquire(blocking=False):
        return result("unavailable", "กำลังตอบอีกคำถามอยู่ กรุณาลองใหม่")

    try:
        response = (provider or model.answer)(question, evidence)
    except (OSError, subprocess.SubprocessError, ValueError, RecursionError):
        return result("unavailable", "ระบบถามตอบขัดข้อง กรุณาลองใหม่")
    finally:
        MODEL_SLOT.release()

    if isinstance(response, dict):
        status = response.get("status")
        if status == "refused":
            return result("refused", REFUSAL)
        if status == "insufficient_evidence":
            return result("insufficient_evidence", INSUFFICIENT)
        if status == "answered":
            message = response.get("message")
            ids = response.get("citationIds")
            if (
                isinstance(message, str) and message.strip()
                and isinstance(ids, list) and all(isinstance(i, str) for i in ids)
            ):
                lookup = {item["id"]: item for item in evidence}
                if not ids or any(i not in lookup for i in ids):
                    return result("insufficient_evidence", INSUFFICIENT)
                citations = [
                    {key: lookup[i][key] for key in ("id", "file", "version", "clause")}
                    for i in dict.fromkeys(ids)
                ]
                return result("answered", message.strip(), citations)
    return result("unavailable", "ระบบถามตอบยังไม่พร้อมใช้งาน กรุณาลองใหม่")


def ask(payload, *, provider=None):
    if not isinstance(payload, dict):
        raise ValueError("กรุณาส่งคำถามในรูปแบบ JSON object")
    if payload.get("companyId") != "ban-klai":
        raise ValueError("ส่วนทดลองถามตอบรองรับบริษัทสมมติบ้านใกล้เท่านั้น")
    question = payload.get("question")
    if not isinstance(question, str) or not 1 <= len(question.strip()) <= 500:
        raise ValueError("กรุณาใส่คำถาม 1–500 ตัวอักษร")

    records = json.loads(EVIDENCE_FILE.read_text(encoding="utf-8"))
    evidence = [row for row in records if row["companyId"] == payload["companyId"]]
    if provider is None:
        return generate_answer(question.strip(), evidence)
    return generate_answer(question.strip(), evidence, provider=provider)
