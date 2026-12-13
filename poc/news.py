"""Live data source: CP ALL's own SET announcements list, fetched and parsed automatically.

Added 13 Dec 2569 for judges' feedback 6 (Multiple Data Sources / Data Pipeline):
every other source is a fixed PDF; this one updates by itself whenever CP ALL posts a
new announcement on its investor-relations page.

Pipeline: fetch the public page -> parse title + PDF links -> drop anything that looks like a
buy/sell call -> keep the newest items -> cache (memory here, CDN via Cache-Control in app.py).
Only titles and links to CP ALL's own PDFs are shown; nothing is summarised by AI.
"""
import logging
import os
import re
import time
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen

from . import qa

LOGGER = logging.getLogger(__name__)
SOURCE_URL = "https://www.cpall.co.th/investor/news-publications/set-annoucements/"
SOURCE_NAME = "ข่าวแจ้งตลาดหลักทรัพย์ บนเว็บไซต์นักลงทุนสัมพันธ์ของ CP ALL"
ALLOWED_HOST = "www.cpall.co.th"
TTL = 6 * 3600  # CP ALL posts a few announcements a month
RETRY_AFTER = 15 * 60  # after a failed fetch, don't make every question wait for another one
TIMEOUT = 6
MAX_BYTES = 3_000_000
LIMIT = 10
UPLOAD_MONTH = re.compile(r"/uploads/(\d{4})/(\d{2})/")
SECTION_YEAR = re.compile(r"(25\d\d)")

_cache = {"at": 0.0, "body": None, "failed_at": None}


class _Parser(HTMLParser):
    """Collects <span class="title"> text with the PDF links in the <span class="files"> after it."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.items, self.year = [], None
        self._in_title = self._in_h2 = False
        self._title, self._h2 = [], []
        self._current = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = (attrs.get("class") or "").split()
        if tag == "h2":
            self._in_h2, self._h2 = True, []
        elif tag == "span" and "title" in classes:
            self._in_title, self._title = True, []
        elif tag == "a" and self._current is not None:
            href = (attrs.get("href") or "").strip()
            if href.lower().split("?")[0].endswith(".pdf"):
                self._current["links"].append(urljoin(SOURCE_URL, href))

    def handle_endtag(self, tag):
        if tag == "h2" and self._in_h2:
            self._in_h2 = False
            found = SECTION_YEAR.search("".join(self._h2))
            self.year = int(found.group(1)) if found else self.year
        elif tag == "span" and self._in_title:
            self._in_title = False
            title = re.sub(r"\s+", " ", "".join(self._title)).strip()
            if title:
                self._current = {"title": title, "year": self.year, "links": []}
                self.items.append(self._current)
        elif tag == "p":
            self._current = None

    def handle_data(self, data):
        if self._in_title:
            self._title.append(data)
        elif self._in_h2:
            self._h2.append(data)


def _safe(url):
    parsed = urlparse(url)
    return parsed.scheme == "https" and parsed.netloc == ALLOWED_HOST


def parse(html, limit=LIMIT):
    parser = _Parser()
    parser.feed(html)
    items = []
    for raw in parser.items:
        links = [link.split("?")[0] for link in raw["links"] if _safe(link)]
        if not links or qa.leaks(raw["title"]):
            continue
        thai = next((l for l in links if "/TH_" in l or "_TH" in l), links[0])
        english = next((l for l in links if l != thai), None)
        month = UPLOAD_MONTH.search(thai)
        items.append({
            "title": raw["title"][:200],
            "posted": f"{month.group(1)}-{month.group(2)}" if month else None,
            "yearBE": raw["year"],
            "url": thai,
            "urlEn": english,
        })
        if len(items) >= limit:
            break
    return items


def _download():
    request = Request(SOURCE_URL, headers={"User-Agent": "Mozilla/5.0 (compatible; HoonKlaiTua/1.0; educational prototype)",
                                           "Accept": "text/html"})
    with urlopen(request, timeout=TIMEOUT) as response:
        return response.read(MAX_BYTES).decode("utf-8", errors="replace")


THAI_MONTHS = ("ม.ค.", "ก.พ.", "มี.ค.", "เม.ย.", "พ.ค.", "มิ.ย.", "ก.ค.", "ส.ค.", "ก.ย.", "ต.ค.", "พ.ย.", "ธ.ค.")


def month_label(posted):
    """'2026-11' -> 'พ.ย. 2569'."""
    try:
        year, month = (int(x) for x in posted.split("-"))
        return f"{THAI_MONTHS[month - 1]} {year + 543}"
    except (AttributeError, ValueError, IndexError):
        return "ไม่ระบุเดือน"


def kb_records(body):
    """Announcements as evidence rows for Ask AI (title only: the AI must not invent the details)."""
    rows = []
    for index, item in enumerate(body.get("items") or []):
        rows.append({
            "id": f"cpall-set-news-{item.get('posted') or 'na'}-{index + 1}",
            "docId": "cpall-set-news", "companyId": "cpall", "kind": "research", "source": "company",
            "title": f"ข่าวแจ้งตลาดหลักทรัพย์ CP ALL ({month_label(item.get('posted'))})",
            "date": f"{item['posted']}-01" if item.get("posted") else None, "page": 1, "url": item["url"],
            "headline": item["title"],
            "text": f"ข่าวล่าสุดของ CP ALL: เดือน {month_label(item.get('posted'))} บริษัทแจ้งตลาดหลักทรัพย์เรื่อง \"{item['title']}\" "
                    "(หัวข้อข่าวเท่านั้น รายละเอียดอยู่ในเอกสารแนบ)",
        })
    return rows


def latest(now=None, fetch=_download):
    """The newest announcements, refreshed at most every TTL seconds. Never raises."""
    now = time.time() if now is None else now
    if _cache["body"] is not None and now - _cache["at"] < TTL:
        return _cache["body"]
    recently_failed = _cache["failed_at"] is not None and now - _cache["failed_at"] < RETRY_AFTER
    items = None
    if not recently_failed and os.environ.get("HOON_NEWS_OFFLINE") != "1":
        try:
            items = parse(fetch())
        except Exception as error:  # network, HTTP or parse error: keep the last good list if any
            LOGGER.warning("CP ALL announcements fetch failed: %s", type(error).__name__)
        if not items:
            _cache["failed_at"] = now
    if not items:
        if _cache["body"] is not None:
            return {**_cache["body"], "stale": True}
        return {"status": "unavailable", "source": SOURCE_NAME, "sourceUrl": SOURCE_URL, "items": []}
    _cache["failed_at"] = None
    body = {"status": "ok", "source": SOURCE_NAME, "sourceUrl": SOURCE_URL, "items": items,
            "fetchedAt": datetime.fromtimestamp(now, timezone.utc).isoformat(timespec="minutes")}
    _cache.update(at=now, body=body)
    return body


def reset():
    """Forget the cache (tests)."""
    _cache.update(at=0.0, body=None, failed_at=None)
