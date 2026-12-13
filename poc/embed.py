"""Add Gemini embeddings to knowledge-base records that do not have one yet.

    GEMINI_API_KEY=... python3 -m poc.embed [poc/data/kb.json]
    AI_GATEWAY_API_KEY=... python3 -m poc.embed poc/data/kb/bjc.json   # same model via Vercel AI Gateway

Runs on the team machine before deploying; the website only embeds the question.
"""
import json
import os
import sys
import time
from pathlib import Path

from . import gemini

KB_FILE = Path(__file__).resolve().parent / "data" / "kb.json"
BATCH = 20
PAUSE = 5  # seconds between batches, to stay under the free-tier per-minute limit


def fill(records, embedder=gemini.embed, on_batch=None, sleep=time.sleep):
    missing = [row for row in records if not row.get("embedding")]
    for start in range(0, len(missing), BATCH):
        if start:
            sleep(PAUSE)
        chunk = missing[start:start + BATCH]
        vectors = gemini.with_retry(embedder, [row["text"] for row in chunk], "RETRIEVAL_DOCUMENT",
                                    sleep=sleep)
        if len(vectors) != len(chunk):
            raise SystemExit("Gemini ไม่ส่ง embedding ครบ ตรวจ GEMINI_API_KEY แล้วลองใหม่")
        for row, vector in zip(chunk, vectors):
            row["embedding"] = [round(value, 5) for value in vector]
        if on_batch:
            on_batch()
        print(f"embedding {min(start + BATCH, len(missing))}/{len(missing)}", flush=True)
    return len(missing)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    path = Path(argv[0]) if argv else KB_FILE
    records = json.loads(path.read_text(encoding="utf-8"))

    def save():
        # Save after every batch so a stopped run resumes where it left off.
        path.write_text(json.dumps(records, ensure_ascii=False) + "\n", encoding="utf-8")
    try:
        embedder = gemini.gateway_embed if os.environ.get("AI_GATEWAY_API_KEY") else gemini.embed
        count = fill(records, embedder=embedder, on_batch=save)
    except gemini.QuotaError:
        save()
        done = sum(1 for row in records if row.get("embedding"))
        raise SystemExit(f"โควตา Gemini วันนี้เต็ม บันทึกแล้ว {done}/{len(records)} รายการใน {path} "
                         "พรุ่งนี้รันคำสั่งเดิมอีกครั้ง ระบบจะทำต่อจากที่ค้างไว้")
    save()
    print(f"เพิ่ม embedding {count} รายการใน {path}")


if __name__ == "__main__":
    main()
