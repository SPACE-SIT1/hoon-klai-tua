"""MCP (Model Context Protocol) endpoint: lets other AI apps use the same Research Engine as the web.

Added beside the existing APIs (SiT, 13 Dec 2569): the web and LINE still call Gemini directly.
Stateless JSON over Streamable HTTP (POST /api/mcp). Speaks both protocol eras:
  - 2026-07-28: no handshake, `server/discover`, version in params._meta
  - 2025-11-25 and earlier: `initialize` handshake
Same rules as the web: no target price or buy/sell call, answers cite documents, rate limited.
Nothing here stores what a client sends.
"""
import json

from . import card, kb_store, news, qa, retrieve

MODERN = ("2026-07-28",)
HANDSHAKE = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
SUPPORTED = MODERN + HANDSHAKE
SERVER_INFO = {"name": "hoon-klai-tua", "title": "หุ้นใกล้ตัว Research Engine (CPALL)", "version": "1.0.0"}
INSTRUCTIONS = (
    "ค้นและถามข้อมูลธุรกิจของ CPALL (7-Eleven, Makro, Lotus's) จาก One Report 2568 และบทวิเคราะห์ Trinity "
    "พร้อมเลขหน้าที่ตรวจได้ เพื่อการเรียนรู้เท่านั้น ไม่มีราคาเป้าหมายหรือคำแนะนำซื้อขาย "
    "Search and ask about CP ALL's business from public reports with page citations. "
    "Educational only: never returns target prices or buy/hold/sell calls."
)
UNSUPPORTED_VERSION = -32022
COMPANY_IDS = ["cpall", "advanc", "bjc", "osp", "mint"]
READ_ONLY = {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}

TOOLS = [
    {
        "name": "search_cpall_documents",
        "title": "ค้นเอกสาร CPALL",
        "description": "Keyword search over a company's One Report 2568, Trinity research and lessons "
                       "(CPALL, ADVANC, BJC, OSP, MINT; the tool keeps its first name). "
                       "Returns short passages with title, page and a link to the source PDF page. No AI call.",
        "inputSchema": {"type": "object", "properties": {
            "company": {"type": "string", "enum": COMPANY_IDS,
                        "description": "cpall, advanc (AIS), bjc (Big C), osp (M-150), mint (Swensen's); if left out, taken from the text, else cpall"},
            "query": {"type": "string", "minLength": 1, "maxLength": 200, "description": "คำค้น เช่น SSSG, กำไรสุทธิ 2568"},
            "limit": {"type": "integer", "minimum": 1, "maximum": 5, "default": 3}},
            "required": ["query"], "additionalProperties": False},
        "annotations": READ_ONLY,
    },
    {
        "name": "get_research_card",
        "title": "Research Card",
        "description": "The reviewed Research Card for a company (cpall, advanc, bjc, osp, mint): business model, revenue drivers, "
                       "actual results, Trinity forecasts and assumptions, key risks, each item with citations.",
        "inputSchema": {"type": "object", "properties": {
            "company": {"type": "string", "enum": COMPANY_IDS, "default": "cpall"}},
            "additionalProperties": False},
        "annotations": READ_ONLY,
    },
    {
        "name": "get_cpall_announcements",
        "title": "ข่าวแจ้งตลาดฯ ล่าสุดของ CPALL",
        "description": "The newest SET announcements CP ALL posted on its investor-relations site, fetched live "
                       "(refreshed every 6 hours): headline, month and link to CP ALL's own PDF. Headlines only, no AI.",
        "inputSchema": {"type": "object", "properties": {
            "limit": {"type": "integer", "minimum": 1, "maximum": 10, "default": 5}},
            "additionalProperties": False},
        "annotations": {**READ_ONLY, "openWorldHint": True},
    },
    {
        "name": "ask_cpall",
        "title": "ถามเรื่อง CPALL",
        "description": "Ask about CPALL, ADVANC, BJC, OSP or MINT in Thai or English. Same engine as the website: answers only from the documents "
                       "with citations, says when evidence is insufficient, quotes Trinity's latest rating and target price with its date and page when asked, and refuses personal buy/sell advice.",
        "inputSchema": {"type": "object", "properties": {
            "question": {"type": "string", "minLength": 1, "maxLength": 500},
            "company": {"type": "string", "enum": COMPANY_IDS,
                        "description": "cpall, advanc (AIS), bjc (Big C), osp (M-150), mint (Swensen's); if left out, taken from the text, else cpall"}},
            "required": ["question"], "additionalProperties": False},
        "annotations": {**READ_ONLY, "idempotentHint": False, "openWorldHint": True},
    },
]
TOOL_NAMES = [tool["name"] for tool in TOOLS]
SNIPPET = 600


class RpcError(Exception):
    def __init__(self, code, message, data=None):
        super().__init__(message)
        self.code, self.message, self.data = code, message, data


def _error(rid, code, message, data=None):
    error = {"code": code, "message": message}
    if data is not None:
        error["data"] = data
    return {"jsonrpc": "2.0", "id": rid, "error": error}


def _result(rid, body, modern):
    body = {**body, "resultType": "complete"} if modern else body
    if modern:
        body.setdefault("_meta", {})["io.modelcontextprotocol/serverInfo"] = SERVER_INFO
    return {"jsonrpc": "2.0", "id": rid, "result": body}


def _text_result(data, is_error=False):
    text = json.dumps(data, ensure_ascii=False, indent=1)
    out = {"content": [{"type": "text", "text": text}], "structuredContent": data}
    if is_error:
        out["isError"] = True
    return out


def _citation(row):
    return {key: row[key] for key in ("id", "title", "date", "page", "printedPage", "url") if row.get(key) is not None}


def _company(value, text):
    if value is None:
        return qa.detect_company(text or "")
    if value not in COMPANY_IDS or value not in qa.qa_companies():
        raise RpcError(-32602, f"company must be one of: {', '.join(c for c in COMPANY_IDS if c in qa.qa_companies())}")
    return value


def search_documents(query, limit=3, company=None):
    if not isinstance(query, str) or not 1 <= len(query.strip()) <= 200:
        raise RpcError(-32602, "query must be 1-200 characters")
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 5:
        raise RpcError(-32602, "limit must be an integer 1-5")
    company = _company(company, query)
    if qa.asks_analyst_view(query):
        view = qa.analyst_answer(company)
        return {"status": "found", "results": [{"text": view["message"], "citation": view["citations"][0]}]}
    if qa.refuses(query):
        return {"status": "refused", "message": qa.REFUSAL, "results": []}
    records = kb_store.records(company) or qa.load_records(company)  # Supabase when switched on (B7), else JSON
    rows = retrieve.search(query.strip(), records, company, limit=limit + 2)
    rows = [row for row in rows if not qa.leaks(row["text"])][:limit]  # never pass on a target price or rating
    return {"status": "found" if rows else "not_found",
            "results": [{"text": row["text"][:SNIPPET], "citation": _citation(row)} for row in rows]}


def research_card(company="cpall"):
    if company not in COMPANY_IDS:
        raise RpcError(-32602, f"company must be one of: {', '.join(COMPANY_IDS)}")
    published = card.published(company)
    if published is None:
        return {"status": "pending_review"}
    cites = published.get("citations", {})
    fields = {}
    for field in card.FIELDS:
        fields[field] = [{"text": item["text"], "citations": [cites[c] for c in item.get("citationIds", []) if c in cites]}
                         for item in (published.get(field) or {}).get("items", [])]
    return {"status": "approved", "company": published.get("ticker", "CPALL"), "reviewed_by": published.get("reviewed_by"),
            "reviewed_at": published.get("reviewed_at"), "research_date": published.get("research_date"),
            "note": "ไม่มีราคาเป้าหมายหรือคำแนะนำซื้อขาย / no target price or rating", **fields}


def announcements(limit=5, source=None):
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 10:
        raise RpcError(-32602, "limit must be an integer 1-10")
    body = (source or news.latest)()
    items = [{"title": item["title"], "month": news.month_label(item.get("posted")), "url": item["url"]}
             for item in body.get("items", [])[:limit]]
    return {"status": body["status"], "source": body["source"], "sourceUrl": body["sourceUrl"],
            "fetchedAt": body.get("fetchedAt"), "items": items}


def call_tool(name, args, ask):
    """ask(question) -> qa result dict; injected so the HTTP layer applies the rate limit and provider."""
    if not isinstance(args, dict):
        raise RpcError(-32602, "arguments must be an object")
    if name == "search_cpall_documents":
        unknown = set(args) - {"query", "limit", "company"}
        if unknown:
            raise RpcError(-32602, f"unknown arguments: {', '.join(sorted(unknown))}")
        return _text_result(search_documents(args.get("query"), args.get("limit", 3), args.get("company")))
    if name == "get_research_card":
        return _text_result(research_card(args.get("company", "cpall")))
    if name == "get_cpall_announcements":
        unknown = set(args) - {"limit"}
        if unknown:
            raise RpcError(-32602, f"unknown arguments: {', '.join(sorted(unknown))}")
        body = announcements(args.get("limit", 5))
        return _text_result(body, is_error=body["status"] != "ok")
    if name == "ask_cpall":
        question = args.get("question")
        if not isinstance(question, str) or not 1 <= len(question.strip()) <= 500:
            raise RpcError(-32602, "question must be 1-500 characters")
        unknown = set(args) - {"question", "company"}
        if unknown:
            raise RpcError(-32602, f"unknown arguments: {', '.join(sorted(unknown))}")
        answer = ask(question, _company(args.get("company"), question))
        return _text_result(answer, is_error=answer.get("status") in ("unavailable", "rate_limited"))
    raise RpcError(-32602, f"unknown tool: {name}")


def handle(message, ask):
    """One JSON-RPC message in, one response dict out (None for a notification)."""
    if not isinstance(message, dict) or message.get("jsonrpc") != "2.0" or not isinstance(message.get("method"), str):
        return _error(message.get("id") if isinstance(message, dict) else None, -32600, "Invalid Request")
    rid, method = message.get("id"), message["method"]
    params = message.get("params") if isinstance(message.get("params"), dict) else {}
    if "id" not in message:
        return None  # notifications (e.g. notifications/initialized) need no answer
    meta = params.get("_meta") if isinstance(params.get("_meta"), dict) else {}
    requested = meta.get("io.modelcontextprotocol/protocolVersion")
    modern = requested is not None
    if modern and requested not in MODERN:
        return _error(rid, UNSUPPORTED_VERSION, "Unsupported protocol version",
                      {"supported": list(SUPPORTED), "requested": requested})
    try:
        if method == "initialize":
            asked = params.get("protocolVersion")
            version = asked if asked in HANDSHAKE else HANDSHAKE[0]
            return _result(rid, {"protocolVersion": version, "capabilities": {"tools": {"listChanged": False}},
                                 "serverInfo": SERVER_INFO, "instructions": INSTRUCTIONS}, False)
        if method == "server/discover":
            return _result(rid, {"supportedVersions": list(SUPPORTED), "capabilities": {"tools": {"listChanged": False}},
                                 "instructions": INSTRUCTIONS}, True)
        if method == "ping":
            return _result(rid, {}, modern)
        if method == "tools/list":
            body = {"tools": TOOLS}
            if modern:
                body.update({"ttlMs": 3600_000, "cacheScope": "public"})
            return _result(rid, body, modern)
        if method == "tools/call":
            return _result(rid, call_tool(params.get("name"), params.get("arguments") or {}, ask), modern)
        return _error(rid, -32601, f"Method not found: {method}")
    except RpcError as error:
        return _error(rid, error.code, error.message, error.data)
