"""Add Gemini embeddings to knowledge-base records that do not have one yet.

    GEMINI_API_KEY=... python3 -m poc.embed [poc/data/kb.json]

Runs on the team machine before deploying; the website only embeds the question.
"""
import json
import sys
from pathlib import Path

from . import gemini

KB_FILE = Path(__file__).resolve().parent / "data" / "kb.json"
BATCH = 100


def fill(records, embedder=gemini.embed):
    missing = [row for row in records if not row.get("embedding")]
    for start in range(0, len(missing), BATCH):
        chunk = missing[start:start + BATCH]
        vectors = embedder([row["text"] for row in chunk], "RETRIEVAL_DOCUMENT")
        if len(vectors) != len(chunk):
            raise SystemExit("Gemini ไม่ส่ง embedding ครบ ตรวจ GEMINI_API_KEY แล้วลองใหม่")
        for row, vector in zip(chunk, vectors):
            row["embedding"] = [round(value, 5) for value in vector]
    return len(missing)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    path = Path(argv[0]) if argv else KB_FILE
    records = json.loads(path.read_text(encoding="utf-8"))
    count = fill(records)
    path.write_text(json.dumps(records, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"เพิ่ม embedding {count} รายการใน {path}")


if __name__ == "__main__":
    main()
