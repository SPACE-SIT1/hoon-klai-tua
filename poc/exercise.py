"""Think & Compare exercises: a prepared question, the analyst's reasoning and a rubric.

Content is a reviewed JSON file; no AI is involved, so this path never stalls.
"""
import json
import re
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"
VALID_ID = re.compile(r"^[a-z0-9-]{1,40}$")


def _load(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def _doc_urls():
    urls = {d["docId"]: d["url"] for d in _load("analyst_notes.json")["documents"]}
    kb_dir = DATA / "kb"
    if kb_dir.is_dir():
        for path in sorted(kb_dir.glob("*.json")):
            for chunk in json.loads(path.read_text(encoding="utf-8")):
                doc_id, url = chunk.get("docId"), chunk.get("url")
                if doc_id and url and doc_id not in urls:
                    urls[doc_id] = url
    return urls


def list_public():
    return [{k: ex[k] for k in ("id", "companyId", "title", "question", "level") if k in ex} for ex in _load("exercises.json")]


def get(exercise_id):
    if not isinstance(exercise_id, str) or not VALID_ID.match(exercise_id):
        return None
    found = next((ex for ex in _load("exercises.json") if ex["id"] == exercise_id), None)
    if found is None:
        return None
    urls = _doc_urls()
    for item in found["facts"] + found["analyst"]:
        if item.get("docId") in urls:
            item["url"] = f"{urls[item['docId']].split('#', 1)[0]}#page={item['page']}"
    return found


def evolution():
    """Old vs new Trinity research on one company, each side linked to its page."""
    data = _load("evolution.json")
    urls = _doc_urls()
    for side in ("before", "after"):
        doc_id = data[side]["docId"]
        data[side]["url"] = urls.get(doc_id, "").split("#", 1)[0] or None
        for row in data["rows"]:
            if row[side] and data[side]["url"]:
                row[side]["url"] = f"{data[side]['url']}#page={row[side]['page']}"
    return data
