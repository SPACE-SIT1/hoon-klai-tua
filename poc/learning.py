"""Lessons, the prepared quiz and Trinity service options (content reviewed by the team)."""
import json
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"


def _load(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def lessons():
    return _load("lessons.json")


def updates():
    """What changed on the site, newest first, for the 'new since your last visit' box."""
    return sorted(_load("updates.json"), key=lambda u: u["date"], reverse=True)


def fees():
    return _load("fees.json")


def flashcards():
    return _load("flashcards.json")


def quiz_public():
    return [{k: q[k] for k in ("id", "lesson", "question", "options", "level") if k in q} for q in _load("quiz.json")]


def grade(answers):
    answers = answers if isinstance(answers, dict) else {}
    results = []
    for q in _load("quiz.json"):
        picked = answers.get(q["id"])
        correct = type(picked) is int and picked == q["answer"]
        results.append({"id": q["id"], "correct": correct, "answer": q["answer"],
                        "explanation": q["explanation"]})
    return {"score": sum(r["correct"] for r in results), "total": len(results), "results": results}


def services():
    return _load("services.json")


def knowledge_records(company_id):
    """Lesson and service text as knowledge-base records, so Ask AI can explain terms."""
    records = []
    for lesson in lessons():
        records.append({
            "id": f"learn-{lesson['id']}", "docId": "lessons", "companyId": company_id, "kind": "learning",
            "title": f"บทเรียน: {lesson['title']}", "date": None, "page": None,
            "url": f"#/learn/{lesson['id']}", "text": " ".join(lesson["body"]),
        })
    for item in services():
        records.append({
            "id": f"service-{item['id']}", "docId": "services", "companyId": company_id, "kind": "service",
            "title": f"บริการ Trinity: {item['title']}", "date": None, "page": None,
            "url": item["url"], "text": f"{item['title']}: {item['description']}",
        })
    return records


def placement():
    """Five-question level check for the Welcome screen and the three personas it maps to.
    Answers are sent too: the browser scores it and nothing is stored (it only orders content)."""
    data = _load("placement.json")
    return {key: data[key] for key in ("status", "personas", "bands", "questions")}
