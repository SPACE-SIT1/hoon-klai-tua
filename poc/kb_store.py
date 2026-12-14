"""Knowledge base in Supabase + pgvector, with the JSON files as the fallback (B7, 14 Dec 2569).

The website reads one company's chunks from Supabase when HOON_KB_SOURCE=db and the Supabase settings are
present; the database also scores how close each chunk is in meaning to the question (pgvector).
Any failure (no settings, timeout, empty answer) returns None and the caller uses poc/data/kb*.json,
so Ask AI keeps working if the database is down.

Team commands (need SUPABASE_URL and SUPABASE_SERVICE_KEY in Terminal; run docs/supabase_kb.sql first):
    python3 -m poc.kb_store sync [company ...]      load the JSON files into the database (only what changed)
    python3 -m poc.kb_store status                  documents, chunks and embeddings per company
    python3 -m poc.kb_store check [company ...]     database == JSON files? (ids, text, embeddings)
    python3 -m poc.kb_store history <company> <docId>
    python3 -m poc.kb_store rollback <company> <docId> <version>
"""
import hashlib
import json
import logging
import os
import re
import sys
import time
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

from . import events

LOGGER = logging.getLogger(__name__)
SOURCE_ENV = "HOON_KB_SOURCE"
CACHE_SECONDS = 300   # a document added with poc.add_doc shows on the website within 5 minutes, no deploy
READ_TIMEOUT = 6      # per request; the Ask budget is 30 s and the JSON fallback still has to fit
WRITE_TIMEOUT = 60
PAGE = 1000           # Supabase returns at most 1000 rows per request
BATCH = 100           # chunks per insert (each carries 768 numbers)

RETRY_AFTER = 60      # after a failure, use the JSON files for a minute instead of waiting on the database again

_cache = {}  # company -> (loaded at, records)
_down_until = [0.0]


class StoreError(Exception):
    pass


def _settings():
    """(base URL, key). The dashboard's Data API page shows the URL with /rest/v1 on the end; accept both."""
    url, key = events._config()
    if url:
        url = re.sub(r"/rest/v1/?$", "", url.rstrip("/"))
    return url, key


def configured():
    return _settings()[0] is not None


def enabled():
    """True when the website should read the knowledge base from Supabase."""
    return os.environ.get(SOURCE_ENV, "").strip().lower() == "db" and configured()


def _http(method, path, body=None, headers=None, timeout=READ_TIMEOUT):
    """One call to Supabase's REST API; returns the decoded JSON (or None for an empty answer)."""
    url, key = _settings()
    if not url:
        raise StoreError("ยังไม่ได้ตั้ง SUPABASE_URL และ SUPABASE_SERVICE_KEY")
    sent = {"apikey": key, "Content-Type": "application/json", **(headers or {})}
    if key.startswith("eyJ"):  # legacy JWT service_role key
        sent["Authorization"] = f"Bearer {key}"
    data = None if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8")
    try:
        with urlopen(Request(f"{url}{path}", data=data, headers=sent, method=method), timeout=timeout) as response:
            raw = response.read()
    except HTTPError as error:
        detail = error.read(400).decode("utf-8", "replace")
        raise StoreError(f"Supabase ตอบ {error.code}: {detail}") from None
    except (OSError, ValueError) as error:
        raise StoreError(f"ติดต่อ Supabase ไม่ได้: {type(error).__name__}") from None
    return json.loads(raw) if raw.strip() else None


def _paged(method, path, body=None, timeout=READ_TIMEOUT):
    rows, offset = [], 0
    joiner = "&" if "?" in path else "?"
    while True:
        page = _http(method, f"{path}{joiner}limit={PAGE}&offset={offset}", body, timeout=timeout) or []
        rows += page
        if len(page) < PAGE:
            return rows
        offset += PAGE


def _eq(value):
    return quote(str(value), safe="")


# ---------- reading (website) ----------

def records(company_id, *, now=time.monotonic):
    """The company's active chunks as JSON-file records (without embeddings), or None to fall back to JSON."""
    if not enabled():
        return None
    hit = _cache.get(company_id)
    if hit and now() - hit[0] < CACHE_SECONDS:
        return hit[1]
    if now() < _down_until[0]:
        return None
    try:
        rows = _paged("GET", f"/rest/v1/kb_chunks?select=record&company_id=eq.{_eq(company_id)}"
                             f"&active=is.true&order=position.asc,chunk_id.asc")
    except StoreError as error:
        LOGGER.warning("knowledge base from database unavailable, using JSON: %s", error)
        _down_until[0] = now() + RETRY_AFTER
        return None
    found = [row["record"] for row in rows if isinstance(row, dict) and isinstance(row.get("record"), dict)]
    if not found:
        return None
    _cache[company_id] = (now(), found)
    return found


def similarities(company_id, vector, *, now=time.monotonic):
    """{chunk id: cosine similarity} for the company's active chunks, scored inside the database; None on failure."""
    if not enabled() or not vector or now() < _down_until[0]:
        return None
    query = "[" + ",".join(repr(float(value)) for value in vector) + "]"
    try:
        rows = _paged("POST", "/rest/v1/rpc/kb_similarity?order=chunk_id.asc",
                      {"p_company": company_id, "p_query": query})
    except StoreError as error:
        LOGGER.warning("similarity from database unavailable: %s", error)
        _down_until[0] = now() + RETRY_AFTER
        return None
    return {row["chunk_id"]: float(row["similarity"]) for row in rows if row.get("similarity") is not None}


def status():
    """Per-company counts from the database, or None when it is not set up or not reachable."""
    if not configured():
        return None
    try:
        return _http("POST", "/rest/v1/rpc/kb_status", {}) or []
    except StoreError as error:
        LOGGER.warning("knowledge-base status unavailable: %s", error)
        return None


def public_status():
    """GET /api/kb: where Ask AI reads its documents from right now (no secrets, counts only)."""
    rows = status() if enabled() else None
    return {
        "source": "database" if enabled() else "json",
        "database": "ok" if rows else ("unreachable" if enabled() else "off"),
        "companies": [{key: row.get(key) for key in ("company_id", "documents", "chunks", "embedded", "updated_at")}
                      for row in rows or []],
    }


# ---------- writing (team machine) ----------

def _plain(row):
    return {key: value for key, value in row.items() if key != "embedding"}


def content_hash(rows):
    """Changes when any chunk's text, page, link or title changes; not when only embeddings are added."""
    payload = json.dumps([_plain(row) for row in rows], ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _vector(row):
    vector = row.get("embedding")
    return "[" + ",".join(repr(float(value)) for value in vector) + "]" if vector else None


def _chunk_rows(company_id, doc_id, version, rows):
    return [{
        "company_id": company_id, "doc_id": doc_id, "version": version, "chunk_id": row["id"],
        "position": position, "kind": row.get("kind", "research"), "record": _plain(row), "embedding": _vector(row),
    } for position, row in rows]


def _insert(table, rows, *, upsert=False, conflict=None):
    headers = {"Prefer": "return=minimal" + (",resolution=merge-duplicates" if upsert else "")}
    path = f"/rest/v1/{table}" + (f"?on_conflict={conflict}" if conflict else "")
    for start in range(0, len(rows), BATCH):
        _http("POST", path, rows[start:start + BATCH], headers, timeout=WRITE_TIMEOUT)


def _documents(company_id):
    docs = _http("GET", f"/rest/v1/kb_documents?select=doc_id,active_version&company_id=eq.{_eq(company_id)}") or []
    versions = _paged("GET", "/rest/v1/kb_document_versions?select=doc_id,version,content_hash,embedded_count,"
                             f"activated_at&company_id=eq.{_eq(company_id)}&order=doc_id.asc,version.asc")
    return {row["doc_id"]: row["active_version"] for row in docs}, versions


def activate(company_id, doc_id, version):
    _http("POST", "/rest/v1/rpc/kb_activate", {"p_company": company_id, "p_doc": doc_id, "p_version": version},
          timeout=WRITE_TIMEOUT)
    _cache.pop(company_id, None)


def sync_company(company_id, rows, *, only_doc=None, note=None, out=print):
    """Bring the database in line with one company's JSON records. A document whose text changed gets a new
    version that is switched on in one step (the old one stays for rollback); unchanged documents only get
    embeddings that were missing. Returns {docId: "new"|"updated"|"restored"|"embedded"|"same"|"off"}."""
    by_doc = {}
    for position, row in enumerate(rows):
        by_doc.setdefault(row["docId"], []).append((position, row))
    active, versions = _documents(company_id)
    result = {}
    for doc_id, items in by_doc.items():
        if only_doc and doc_id != only_doc:
            continue
        plain_rows = [row for _, row in items]
        digest, embedded = content_hash(plain_rows), sum(1 for row in plain_rows if row.get("embedding"))
        mine = [v for v in versions if v["doc_id"] == doc_id]
        # the same text was loaded before (unchanged, or switched off / rolled back): reuse that version
        match = next((v for v in reversed(mine) if v["content_hash"] == digest and v.get("activated_at")), None)
        if match:
            state = "same"
            if embedded > match["embedded_count"]:
                _insert("kb_chunks", _chunk_rows(company_id, doc_id, match["version"], items),
                        upsert=True, conflict="company_id,chunk_id,version")
                _http("PATCH", f"/rest/v1/kb_document_versions?company_id=eq.{_eq(company_id)}"
                               f"&doc_id=eq.{_eq(doc_id)}&version=eq.{match['version']}",
                      {"embedded_count": embedded}, {"Prefer": "return=minimal"}, timeout=WRITE_TIMEOUT)
                state = "embedded"
            if active.get(doc_id) != match["version"]:
                activate(company_id, doc_id, match["version"])
                state = "restored"
                out(f"  {doc_id}: กลับไปใช้เวอร์ชัน {match['version']} (ข้อความตรงกับไฟล์)")
            result[doc_id] = state
            continue
        # a load that failed half way left a version that was never switched on: remove it before retrying
        for stale in (v for v in mine if not v.get("activated_at")):
            _http("DELETE", f"/rest/v1/kb_document_versions?company_id=eq.{_eq(company_id)}"
                            f"&doc_id=eq.{_eq(doc_id)}&version=eq.{stale['version']}",
                  headers={"Prefer": "return=minimal"}, timeout=WRITE_TIMEOUT)
        version = 1 + max((v["version"] for v in mine if v.get("activated_at")), default=0)
        first = plain_rows[0]
        _insert("kb_documents", [{
            "company_id": company_id, "doc_id": doc_id, "title": first.get("title") or "",
            "url": (first.get("url") or "").split("#")[0] or None, "doc_date": first.get("date"),
        }], upsert=True, conflict="company_id,doc_id")
        _insert("kb_document_versions", [{
            "company_id": company_id, "doc_id": doc_id, "version": version, "content_hash": digest,
            "chunk_count": len(items), "embedded_count": embedded, "note": note,
        }])
        _insert("kb_chunks", _chunk_rows(company_id, doc_id, version, items))
        activate(company_id, doc_id, version)
        result[doc_id] = "new" if not mine else "updated"
        out(f"  {doc_id}: เวอร์ชัน {version} ({len(items)} ชิ้น, embedding {embedded}) เปิดใช้แล้ว")
    if not only_doc:
        for doc_id, version in active.items():
            if version and doc_id not in by_doc:  # removed from the JSON file: switch it off, keep its history
                activate(company_id, doc_id, 0)
                result[doc_id] = "off"
                out(f"  {doc_id}: ไม่มีในไฟล์แล้ว ปิดการใช้งาน (ประวัติยังอยู่)")
    _cache.pop(company_id, None)
    return result


def history(company_id, doc_id):
    return _http("GET", "/rest/v1/kb_document_versions?select=version,chunk_count,embedded_count,created_at,"
                        f"activated_at,note&company_id=eq.{_eq(company_id)}&doc_id=eq.{_eq(doc_id)}"
                        "&order=version.asc") or []


def compare(company_id, rows):
    """Differences between the database's active chunks and the JSON records (empty list = identical)."""
    remote = _paged("GET", f"/rest/v1/kb_chunks?select=chunk_id,record,has:embedding&company_id=eq.{_eq(company_id)}"
                           "&active=is.true&order=position.asc", timeout=WRITE_TIMEOUT)
    by_id = {row["chunk_id"]: row for row in remote}
    problems = []
    for row in rows:
        found = by_id.pop(row["id"], None)
        if found is None:
            problems.append(f"{row['id']}: ไม่มีในฐานข้อมูล")
        elif found["record"] != _plain(row):
            problems.append(f"{row['id']}: ข้อความหรือที่มาไม่ตรงกัน")
        elif bool(row.get("embedding")) != bool(found.get("has")):
            problems.append(f"{row['id']}: embedding ไม่ตรงกัน")
    problems += [f"{chunk_id}: มีในฐานข้อมูลแต่ไม่มีในไฟล์" for chunk_id in by_id]
    return problems


# ---------- command line ----------

def _json_companies(names):
    from . import qa
    every = sorted(qa.qa_companies())
    unknown = [name for name in names if name not in every]
    if unknown:
        raise SystemExit(f"ไม่รู้จักบริษัท {', '.join(unknown)} ใช้ได้: {', '.join(every)}")
    return [(company, qa.load_records(company)) for company in (names or every)]


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv or argv[0] not in ("sync", "status", "check", "history", "rollback"):
        print(__doc__)
        return 2
    if not configured():
        raise SystemExit("ยังไม่ได้ตั้ง SUPABASE_URL และ SUPABASE_SERVICE_KEY ใน Terminal (ดู docs/KB_DATABASE.md)")
    command, args = argv[0], [arg.lower() if i == 0 else arg for i, arg in enumerate(argv[1:])]
    try:
        if command == "sync":
            for company, rows in _json_companies(args):
                print(f"{company}: {len(rows)} ชิ้น")
                changed = sync_company(company, rows, note="poc.kb_store sync")
                counts = {state: list(changed.values()).count(state) for state in set(changed.values())}
                print(f"  สรุป: {counts}")
        elif command == "status":
            for row in status() or []:
                print(f"{row['company_id']:8} เอกสาร {row['documents']:3}  ชิ้น {row['chunks']:5}  "
                      f"embedding {row['embedded']:5}  อัปเดต {row['updated_at']}")
        elif command == "check":
            bad = 0
            for company, rows in _json_companies(args):
                problems = compare(company, rows)
                bad += len(problems)
                print(f"{company}: {'ตรงกันทุกชิ้น' if not problems else f'ต่างกัน {len(problems)} จุด'} ({len(rows)} ชิ้น)")
                for line in problems[:10]:
                    print("  -", line)
            return 1 if bad else 0
        elif command == "history" and len(args) == 2:
            for row in history(*args):
                state = "เปิดใช้เคย" if row.get("activated_at") else "ไม่เคยเปิด"
                print(f"v{row['version']}: {row['chunk_count']} ชิ้น embedding {row['embedded_count']} "
                      f"โหลด {row['created_at']} ({state}) {row.get('note') or ''}")
        elif command == "rollback" and len(args) == 3:
            activate(args[0], args[1], int(args[2]))
            print(f"เปิดใช้ {args[1]} เวอร์ชัน {args[2]} แล้ว (เว็บเห็นภายใน {CACHE_SECONDS // 60} นาที)")
        else:
            print(__doc__)
            return 2
    except StoreError as error:
        raise SystemExit(str(error))
    return 0


if __name__ == "__main__":
    sys.exit(main())
