"""Create the LINE Rich Menu (6 buttons) and make it the default for every friend.

Run once on your own computer, with the channel access token set in the Terminal only:

    export LINE_CHANNEL_ACCESS_TOKEN="..."
    python3 -m poc.line_menu            # replaces any older menu made by this script

Buttons that ask a question send that text to the chat, so the bot answers it like any message
(same sources, same refusals). The others open a page of the website.
"""
import json
import os
import sys
from pathlib import Path
from urllib.request import Request, urlopen

from . import line

API = "https://api.line.me/v2/bot"
DATA = "https://api-data.line.me/v2/bot"
IMAGE = Path(__file__).resolve().parent / "data" / "line_menu.png"
NAME = "hoon-klai-tua-menu"
WIDTH, HEIGHT = 2500, 1686


def menu(site):
    """Rich Menu definition: 3 columns x 2 rows, left to right, top to bottom."""
    actions = [
        {"type": "message", "label": "ถาม CPALL", "text": "CPALL มีธุรกิจอะไรบ้าง"},
        {"type": "message", "label": "ราคาเป้าหมาย", "text": "ราคาเป้าหมายของ CPALL เท่าไหร่"},
        {"type": "uri", "label": "การ์ดวิจัย", "uri": f"{site}/#/card/cpall"},
        {"type": "uri", "label": "ฝึกคิด", "uri": f"{site}/#/practice"},
        {"type": "uri", "label": "บทเรียน", "uri": f"{site}/#/lessons"},
        {"type": "message", "label": "วิธีใช้", "text": "วิธีใช้"},
    ]
    width, height = WIDTH // 3, HEIGHT // 2
    areas = [{"bounds": {"x": (i % 3) * width, "y": (i // 3) * height, "width": width, "height": height},
              "action": action} for i, action in enumerate(actions)]
    return {"size": {"width": WIDTH, "height": HEIGHT}, "selected": True, "name": NAME,
            "chatBarText": "เมนู หุ้นใกล้ตัว", "areas": areas}


def call(url, token, data=None, content_type="application/json", method="POST"):
    body = data if isinstance(data, bytes) else (json.dumps(data).encode() if data is not None else None)
    request = Request(url, data=body, method=method,
                      headers={"Authorization": f"Bearer {token}", "Content-Type": content_type})
    with urlopen(request, timeout=20) as response:
        raw = response.read()
    return json.loads(raw) if raw else {}


def main():
    token = os.environ.get("LINE_CHANNEL_ACCESS_TOKEN")
    if not token:
        raise SystemExit("ยังไม่ได้ใส่ LINE_CHANNEL_ACCESS_TOKEN: พิมพ์ export LINE_CHANNEL_ACCESS_TOKEN=\"...\" ใน Terminal ก่อน")
    for old in call(f"{API}/richmenu/list", token, method="GET").get("richmenus", []):
        if old.get("name") == NAME:
            call(f"{API}/richmenu/{old['richMenuId']}", token, method="DELETE")
            print("ลบเมนูเก่า", old["richMenuId"])
    menu_id = call(f"{API}/richmenu", token, menu(line.site()))["richMenuId"]
    call(f"{DATA}/richmenu/{menu_id}/content", token, IMAGE.read_bytes(), "image/png")
    call(f"{API}/user/all/richmenu/{menu_id}", token)
    print("สร้างเมนูแล้ว ใช้เป็นค่าเริ่มต้นของทุกคน:", menu_id)


if __name__ == "__main__":
    sys.exit(main())
