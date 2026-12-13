"""LINE Official Account: the same Research Engine as the website, answered in chat.

LINE posts each message to /api/line. We check LINE's signature with the channel
secret, run the question through qa.ask (same refusals, same sources) and reply
with the reply token. Message text is never stored; only an anonymous count is.
"""
import base64
import hashlib
import hmac
import json
import logging
import os
from urllib.request import Request, urlopen

LOGGER = logging.getLogger(__name__)
REPLY_URL = "https://api.line.me/v2/bot/message/reply"
MAX_TEXT = 4900  # LINE allows 5000 characters per text message
HELP = ("สวัสดีครับ นี่คือหุ้นใกล้ตัว ถามเรื่องธุรกิจของ CPALL (7-Eleven), ADVANC (AIS), BJC (Big C), "
        "OSP (M-150) และ MINT (Swensen's) ได้เลย ใส่ชื่อแบรนด์หรือชื่อหุ้นในคำถาม "
        "เช่น \"AIS มีรายได้จากอะไรบ้าง\" หรือ \"SSSG คืออะไร\" ทุกคำตอบมาจากรายงานจริงพร้อมเลขหน้า "
        "ระบบไม่แนะนำซื้อขาย")


HELP_WORDS = {"วิธีใช้", "เมนู", "ช่วยเหลือ", "help"}


def site():
    return os.environ.get("HOON_SITE_URL", "https://hoon-klai-tua.vercel.app").rstrip("/")


def verify(body, signature, secret):
    if not secret or not signature:
        return False
    expected = base64.b64encode(hmac.new(secret.encode(), body, hashlib.sha256).digest()).decode()
    return hmac.compare_digest(expected, signature)


def reply_text(result, company="cpall"):
    parts = [result.get("message", "")]
    cites = result.get("citations") or []
    if cites:
        lines = []
        for c in cites[:3]:
            page = " · หน้า %s" % c["page"] if c.get("page") else ""
            url = " " + c["url"] if str(c.get("url", "")).startswith("http") else ""
            lines.append("• " + str(c.get("title", "เอกสาร")) + page + url)
        parts.append("ที่มา:\n" + "\n".join(lines))
    nexts = [n for n in result.get("next") or [] if str(n.get("url", "")).startswith("#/")]
    if nexts:
        parts.append("เรียนรู้ต่อ:\n" + "\n".join(f"• {n['title']} {site()}/{n['url']}" for n in nexts))
    parts.append(f"ดูการ์ด {company.upper()} ต่อ: {site()}/#/card/{company}")
    text = "\n\n".join(p for p in parts if p)
    return text if len(text) <= MAX_TEXT else text[:MAX_TEXT - 1] + "…"


def send_reply(token, text, access_token):
    request = Request(REPLY_URL, data=json.dumps({"replyToken": token, "messages": [{"type": "text", "text": text}]}).encode(),
                      headers={"Content-Type": "application/json", "Authorization": f"Bearer {access_token}"}, method="POST")
    try:
        with urlopen(request, timeout=8) as response:
            response.read(200)
    except OSError as error:
        LOGGER.warning("LINE reply failed: %s", getattr(error, "code", type(error).__name__))


def public_info():
    """What the website may show: whether LINE is live and the add-friend link (no secrets)."""
    add = os.environ.get("LINE_ADD_URL", "")
    ready = bool(os.environ.get("LINE_CHANNEL_SECRET") and os.environ.get("LINE_CHANNEL_ACCESS_TOKEN"))
    return {"ready": ready, "addUrl": add if ready and add.startswith("https://line.me/") else None}
