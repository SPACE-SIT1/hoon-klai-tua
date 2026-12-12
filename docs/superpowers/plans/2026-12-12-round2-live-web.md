# เว็บหุ้นใกล้ตัวสำหรับกรรมการ — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** เปลี่ยนเว็บ hoon-klai-tua.vercel.app จากเดโมข้อมูลสมมติให้เป็นเว็บ CPALL ที่ใช้งานได้จริงครบ 6 ขั้น (ค้นหุ้น → การ์ด → ถาม AI → บทเรียน → แบบทดสอบ → บริการ Trinity) พร้อม event tracking

**Architecture:** ต่อยอด Python WSGI (`app.py`) และ HTML/JS เดิมบน Vercel เอกสารจริงถูกอ่านบนเครื่องทีมแล้วเก็บเป็น `poc/data/kb.json` (ข้อความ + เลขหน้า + embedding) ฝั่ง server ค้นแบบ hybrid แล้วส่งให้ Gemini API ตอบเป็น JSON ข้อมูลที่ต้องเขียนเพิ่ม (event, คะแนน, คำขอบริการ) ส่งเข้า Supabase ผ่าน REST จากฝั่ง server

**Tech Stack:** Python 3.9+ (stdlib เท่านั้นสำหรับโค้ดที่ deploy), pdfplumber (รันบนเครื่องเท่านั้น), Gemini REST API, Supabase REST (PostgREST), HTML/CSS/JS ไม่มี framework, unittest

**Spec:** `docs/superpowers/plans/2026-12-12-round2-live-web-design.md`

## Global Constraints

- ลิงก์ production คือ `https://hoon-klai-tua.vercel.app/` ห้ามย้ายแพลตฟอร์ม และทุกครั้งที่จะ deploy production ต้องได้รับการยืนยันจาก SiT ก่อน
- บริษัทเดียวคือ `cpall` ให้ลบ `ban-klai` ออกจากเส้นทางที่ผู้ใช้เห็นทั้งหมด
- ห้ามแนะนำ ซื้อ/ขาย/ถือ/รอ ห้ามระบุจำนวนเงิน **ห้ามยกราคาเป้าหมายและคำแนะนำ Buy/Hold/Sell ของนักวิเคราะห์** ทั้งในการ์ดและคำตอบ AI
- ทุกข้อความในการ์ดและคำตอบ `answered` ต้องมี citation ที่มี `title, date, page, url` โดย url ลงท้ายด้วย `#page=N`
- API key อยู่ใน env ของ Vercel เท่านั้น: `GEMINI_API_KEY`, `HOON_GEMINI_MODEL`, `SUPABASE_URL`, `SUPABASE_SERVICE_KEY` ห้ามส่ง key ไปที่เบราว์เซอร์ ห้าม commit
- ไม่เก็บข้อมูลส่วนบุคคล ไม่เก็บข้อความคำถาม session id เป็น UUID แบบสุ่มใน localStorage
- error ทุกแบบที่ผู้ใช้เห็นต้องเป็นภาษาไทยที่สุภาพ ห้ามแสดง error ดิบ ใช้ข้อความ `"ขณะนี้มีผู้ใช้จำนวนมาก กรุณาลองใหม่อีกครั้งในอีกสักครู่"` เมื่อ Gemini ตอบ 429
- การกดลิงก์เปิดบัญชีบันทึกเป็น `eopening_click` เท่านั้น ห้ามเรียกว่าเปิดบัญชีสำเร็จในข้อความหรือใน /stats
- `vercel.json` `maxDuration` 30 วินาที การเรียก Gemini ต้องตั้ง timeout 20 วินาที
- ใช้ pdfplumber ตาม `poc/ingest.py` ที่มีอยู่แล้วแทน PyMuPDF เพราะแก้ปัญหาสระไทยไว้แล้ว (ตามที่ spec อนุญาตให้ใช้ทางเลือกนี้)

## Review Focus

1. **คำถามขอราคาเป้าหมายหรือคำแนะนำของนักวิเคราะห์** ("Trinity ให้ราคาเป้าหมายเท่าไร", "นักวิเคราะห์แนะนำซื้อไหม") → ต้อง `refused` แม้บทวิเคราะห์จะมีข้อมูลนี้ ทดสอบใน Task 4
2. **Gemini ส่งคำตอบที่มีตัวเลขราคาเป้าหมายหลุดมา** แม้คำถามจะดูปกติ → ตัวกรองหลังคำตอบต้องเปลี่ยนสถานะเป็น `refused` ทดสอบใน Task 4
3. **Gemini timeout / 429 / key หาย** → ได้ข้อความไทยสุภาพ และการ์ด บทเรียน แบบทดสอบยังใช้งานได้ ทดสอบใน Task 2 และ Task 9
4. **Supabase ล่มหรือไม่ได้ตั้งค่า** → `/api/event` ต้องตอบ 204 เสมอ ห้ามทำให้หน้าเว็บค้าง ทดสอบใน Task 7
5. **คำค้นที่ไม่ใช่ CPALL หรือพิมพ์ต่างรูปแบบ** ("7-11", "เซเว่น", "cpall ", "PTT") → พบ CPALL หรือขึ้น "ยังไม่มีข้อมูลหุ้นนี้" ทดสอบใน Task 5

---

## โครงสร้างไฟล์

| ไฟล์ | หน้าที่ |
| --- | --- |
| `poc/data/sources.json` (ใหม่) | ทะเบียนเอกสาร: docId, kind, title, date, url, publisher |
| `poc/data/kb.json` (ใหม่ แทน `evidence.json`) | chunk ทุกประเภทพร้อม `kind` และ `embedding` |
| `poc/gemini.py` (ใหม่ แทน `hosted.py`) | เรียก Gemini generate + embed |
| `poc/retrieve.py` | เพิ่ม hybrid scoring |
| `poc/embed.py` (ใหม่) | สคริปต์เติม embedding ลง kb.json |
| `poc/qa.py` | เปลี่ยนเป็น CPALL, กฎราคาเป้าหมาย, error 429 |
| `poc/card.py` | การ์ดแบบมีโครงสร้างตาม spec |
| `poc/companies.py` + `poc/data/companies.json` (ใหม่) | ค้นหุ้นจาก ticker/บริษัท/แบรนด์ |
| `poc/learning.py` + `poc/data/lessons.json`, `quiz.json`, `services.json` (ใหม่) | บทเรียน แบบทดสอบ บริการ |
| `poc/events.py` (ใหม่) | บันทึก event และสรุปสถิติผ่าน Supabase |
| `app.py` | router ของทุก API |
| `poc/web/*` | หน้าเว็บ 6 ขั้น + `#/stats` + `#/line` |

---

### Task 0: เก็บงานที่มีอยู่ให้เป็น commit (ต้องทำก่อน)

**Files:** ไฟล์ทั้งหมดที่ `git status` แสดงบน branch `claude/project-thread-sb0fji`

- [ ] **Step 1:** ขอสิทธิ์ลบไฟล์ในโฟลเดอร์ repo จาก SiT (git ต้องลบ lock file เองระหว่าง commit)
- [ ] **Step 2:** รัน `python3 -B -m unittest discover -s tests` ต้องได้ `Ran 23 tests ... OK`
- [ ] **Step 3:** commit งานเดิมพร้อม spec และแผนนี้: `git add -A && git commit -m "feat: RAG ingest, retrieve and card drafting (ban-klai baseline)"`

### Task 1: นำเข้าเอกสาร CPALL จริง

**Files:**
- Create: `poc/data/sources.json`, `poc/data/kb.json`, `docs/sources/` (เก็บ PDF ถ้า URL ต้นทางไม่เสถียร)
- Modify: `poc/ingest.py` (รับ `--kind`, เขียนลง `kb.json`)
- Test: `tests/test_rag.py`

**Interfaces:**
- Produces: record ใน `kb.json` = `{"id","docId","companyId","kind","title","date","page","text","url"}` โดยที่ `kind ∈ {"research","learning","service"}`; `poc.ingest.KB_FILE: Path`

- [ ] **Step 1:** ดาวน์โหลดผ่านเบราว์เซอร์/เครื่อง SiT: One Report CPALL ปีล่าสุด (จาก set.or.th หรือ cpall.co.th) และบทวิเคราะห์ CPALL ฉบับล่าสุดจาก `trinitythai.com/Upload/Research/CPALLT_*.pdf` บันทึกใน `sources.json`
- [ ] **Step 2:** เขียน test `test_build_records_sets_kind_and_page_url`: `build_records(["x"*50], meta={"docId":"d","companyId":"cpall","kind":"research","title":"t","date":"2026-11-01","url":"https://e/x.pdf"})` → record แรกมี `kind=="research"` และ `url=="https://e/x.pdf#page=1"`
- [ ] **Step 3:** รัน test ให้ fail แล้วเพิ่ม `kind` ใน `build_records` และเปลี่ยนไฟล์ปลายทางเป็น `KB_FILE`
- [ ] **Step 4:** รัน `python3 -m poc.ingest <pdf> --doc-id cpall-onereport-2568 --kind research ...` ทั้งสองไฟล์ แล้วสุ่มตรวจ 10 chunk เทียบกับหน้าต้นฉบับ บันทึกหน้าที่อ่านไม่ได้ใน `docs/RAG_EVAL.md`
- [ ] **Step 5:** ลบ `ban-klai-*` และ `evidence.json` ออกจากเส้นทางที่ deploy แล้วรัน test ทั้งหมด จากนั้นแก้ fixture ที่อ้าง ban-klai ให้ใช้ `tests/fixtures/` แทน
- [ ] **Step 6:** commit `feat: ingest real CPALL One Report and Trinity research`

### Task 2: ตัวเชื่อม Gemini

**Files:**
- Create: `poc/gemini.py`, `tests/test_gemini.py`
- Delete: `poc/hosted.py`, `tests/test_hosted.py`

**Interfaces:**
- Produces:
  - `gemini.answer(question: str, evidence: list[dict]) -> dict | None` คืน `{"status","message","citationIds"}` หรือ `None` ถ้าไม่ได้ตั้ง key
  - `gemini.generate_json(system: str, user: str) -> dict | None` ใช้ร่วมกับ card
  - `gemini.embed(texts: list[str], task: str) -> list[list[float]]` โดย `task ∈ {"RETRIEVAL_DOCUMENT","RETRIEVAL_QUERY"}` ใช้ `outputDimensionality=768`
  - `class QuotaError(OSError)` เกิดเมื่อได้ HTTP 429

- [ ] **Step 1:** เขียน test โดย mock `urlopen`: (a) ไม่มี `GEMINI_API_KEY` → `answer` คืน `None`; (b) HTTP 429 → raise `QuotaError`; (c) response `candidates[0].content.parts[0].text` = `'{"status":"answered","message":"m","citationIds":["x"]}'` → คืน dict นั้น; (d) request ส่ง header `x-goog-api-key` และ body มี `generationConfig.responseMimeType == "application/json"`
- [ ] **Step 2:** รัน `python3 -B -m unittest tests.test_gemini -v` ต้อง fail
- [ ] **Step 3:** implement ด้วย `urllib` ไปที่ `https://generativelanguage.googleapis.com/v1beta/models/{HOON_GEMINI_MODEL}:generateContent` และ `gemini-embedding-001:batchEmbedContents` timeout 20 วินาที ใช้ `model.INSTRUCTIONS` เป็น `systemInstruction` (ก่อนเขียน ให้ตรวจชื่อรุ่น Flash ปัจจุบันที่ ai.google.dev/gemini-api/docs/models แล้วตั้งเป็นค่าใน env)
- [ ] **Step 4:** รัน test ต้อง pass
- [ ] **Step 5:** commit `feat: call Gemini API directly`

### Task 3: ค้นหลักฐานแบบ hybrid

**Files:**
- Create: `poc/embed.py`
- Modify: `poc/retrieve.py`
- Test: `tests/test_rag.py`

**Interfaces:**
- Consumes: `gemini.embed`
- Produces: `retrieve.search(question: str, records: list[dict], company_id: str, limit: int = 6, query_vector: list[float] | None = None, kinds: tuple = ("research","learning","service")) -> list[dict]`

- [ ] **Step 1:** test `test_hybrid_prefers_semantic_match`: record สองตัวที่ไม่มีคำซ้ำกับคำถาม โดย embedding ของตัวที่สองใกล้ `query_vector` → ตัวที่สองอยู่อันดับแรก; test `test_without_vectors_falls_back_to_bm25`: เมื่อ `query_vector=None` ผลลัพธ์ต้องเท่ากับพฤติกรรมเดิม
- [ ] **Step 2:** รันให้ fail
- [ ] **Step 3:** คะแนนรวม = `0.5 * bm25_normalized + 0.5 * cosine` (bm25 หารด้วยค่าสูงสุดในชุด) ถ้า record ไม่มี `embedding` ให้ใช้ cosine = 0 สคริปต์ `python3 -m poc.embed` เติม embedding ทีละ 100 chunk ลง `kb.json`
- [ ] **Step 4:** รัน test ให้ pass แล้วรัน `python3 -m poc.embed` กับ kb จริง
- [ ] **Step 5:** commit `feat: hybrid retrieval with Gemini embeddings`

### Task 4: ถามตอบ CPALL พร้อมกฎความปลอดภัย

**Files:**
- Modify: `poc/qa.py`, `poc/model.py` (INSTRUCTIONS)
- Test: `tests/test_poc.py`

**Interfaces:**
- Consumes: `retrieve.search`, `gemini.answer`, `gemini.embed`, `gemini.QuotaError`
- Produces: `qa.ask(payload: dict, *, provider=None, embedder=None) -> dict` คืน `{"status","message","citations"}`; `QA_COMPANIES = {"cpall"}`; `TARGET_PRICE = re.Pattern`

- [ ] **Step 1:** เขียน test:
  - `"Trinity ให้ราคาเป้าหมาย CPALL เท่าไร"`, `"นักวิเคราะห์แนะนำซื้อหรือขาย"`, `"target price"` → `refused` โดยไม่เรียก provider
  - provider คืน `answered` ที่ message มี `"ราคาเป้าหมาย 75 บาท"` หรือ `"แนะนำ ซื้อ"` → ผลเป็น `refused`
  - provider raise `QuotaError` → `unavailable` และ message ตรงกับข้อความ 429 ใน Global Constraints
  - `companyId="ban-klai"` → `ValueError`
- [ ] **Step 2:** รันให้ fail
- [ ] **Step 3:** เพิ่ม `TARGET_PRICE` (ราคาเป้าหมาย|ราคาเหมาะสม|target price|fair value|แนะนำ\s*(ซื้อ|ขาย|ถือ)|\b(buy|hold|sell|outperform|underperform)\b) ตรวจทั้งคำถามและคำตอบ เพิ่มใน INSTRUCTIONS ว่าห้ามยกราคาเป้าหมายและคำแนะนำของนักวิเคราะห์ ให้ forecast พูดเป็น "บทวิเคราะห์ประมาณการว่า …" ลบ `MODEL_SLOT` lock (Gemini รับหลายคำขอพร้อมกันได้)
- [ ] **Step 4:** รัน test ทั้งหมดให้ pass
- [ ] **Step 5:** commit `feat: CPALL Q&A with target-price guard`

### Task 5: ค้นหุ้น

**Files:**
- Create: `poc/companies.py`, `poc/data/companies.json`, `tests/test_companies.py`

**Interfaces:**
- Produces: `companies.find(query: str) -> dict | None` คืน `{"companyId":"cpall","ticker":"CPALL","name":"บริษัท ซีพี ออลล์ จำกัด (มหาชน)","matchedBrand": str | None}`

- [ ] **Step 1:** test: `"CPALL"`, `" cpall "`, `"ซีพี ออลล์"`, `"7-Eleven"`, `"7-11"`, `"เซเว่น"`, `"แม็คโคร"`, `"lotus's"` → `cpall`; `"PTT"`, `""`, `"a"*200` → `None`
- [ ] **Step 2:** รันให้ fail
- [ ] **Step 3:** normalize ด้วย NFC + lower + ตัดช่องว่างและขีด แล้วเทียบกับ alias ใน `companies.json` (ตรวจรายชื่อแบรนด์จาก One Report)
- [ ] **Step 4:** รันให้ pass แล้ว commit `feat: stock search by ticker, company or brand`

### Task 6: การ์ด CPALL แบบมีโครงสร้าง

**Files:**
- Modify: `poc/card.py`
- Create: `poc/data/cards/cpall.json` (ผลจาก draft + approve)
- Test: `tests/test_rag.py`, `tests/test_card_http.py`

**Interfaces:**
- Consumes: `gemini.generate_json`, `retrieve.search`, `qa.TARGET_PRICE`
- Produces: `card.FIELDS` = `("business_model","revenue_drivers","actual_results","forecast_results","assumptions","key_risks","financial_terms")`; แต่ละฟิลด์ = `{"items":[{"text":str,"citationIds":[str]}]}`; ระดับบนมี `ticker, research_date, approval_status, reviewed_by, reviewed_at, citations`; `card.published(company_id) -> dict | None` คืนเฉพาะ `approval_status=="approved"`

- [ ] **Step 1:** test: draft ด้วย provider ปลอมที่คืน item มี `"ราคาเป้าหมาย"` → item ถูกตัดทิ้งและฟิลด์ถูก flag; draft ที่ `actual_results` อ้าง chunk จากเอกสาร Trinity research → ถูก flag (ผลจริงต้องมาจาก One Report); `published` คืน `None` เมื่อยังเป็น `draft`
- [ ] **Step 2:** รันให้ fail
- [ ] **Step 3:** implement: `actual_results` ค้นเฉพาะ docId ของ One Report ส่วน `forecast_results`/`assumptions` ค้นเฉพาะ Trinity research ส่วนฟิลด์อื่นค้นทั้งคู่
- [ ] **Step 4:** รันให้ pass แล้วรัน `python3 -m poc.card draft cpall`
- [ ] **Step 5:** **SiT หรือทีมตรวจตัวเลขทุกข้อเทียบกับ PDF** แล้วรัน `python3 -m poc.card approve cpall --reviewer "<ชื่อ>"`
- [ ] **Step 6:** commit `feat: structured CPALL research card`

### Task 7: Event tracking และสถิติ (Supabase)

**Files:**
- Create: `poc/events.py`, `docs/supabase.sql`, `tests/test_events.py`

**Interfaces:**
- Produces: `events.EVENTS` (10 ชื่อตาม spec); `events.record(name: str, session_id: str, props: dict) -> None` (ไม่ raise ทุกกรณี); `events.stats(since: str | None) -> dict` คืน `{"counts": {name:int}, "sessions": int}` นับเฉพาะ `env='production'`

- [ ] **Step 1:** เขียน `docs/supabase.sql`: ตาราง `events(id bigserial pk, name text not null, session_id uuid not null, props jsonb default '{}', env text not null, created_at timestamptz default now())` เปิด RLS ไม่มี policy (เขียนได้เฉพาะ service key) และ view `event_counts`
- [ ] **Step 2:** test: ชื่อนอก `EVENTS` ไม่ส่ง request; `session_id` ที่ไม่ใช่ UUID ไม่ส่ง; `props` ที่มี key `question` ถูกตัดออก; `urlopen` raise → `record` คืน `None` ไม่ raise; ไม่มี `SUPABASE_URL` → ไม่ส่ง; `env` มาจาก `VERCEL_ENV` (ค่าเริ่มต้น `"development"`)
- [ ] **Step 3:** รันให้ fail แล้ว implement ด้วย POST `{SUPABASE_URL}/rest/v1/events` header `apikey` + `Authorization: Bearer`, timeout 3 วินาที
- [ ] **Step 4:** รันให้ pass แล้ว commit `feat: anonymous event tracking to Supabase`

### Task 8: บทเรียน แบบทดสอบ และบริการ Trinity

**Files:**
- Create: `poc/learning.py`, `poc/data/lessons.json`, `poc/data/quiz.json`, `poc/data/services.json`, `tests/test_learning.py`

**Interfaces:**
- Produces: `learning.lessons() -> list[dict]` (`id,title,body,terms,cardField`); `learning.quiz_public() -> list[dict]` (ไม่มีเฉลย); `learning.grade(answers: dict[str,int]) -> {"score":int,"total":int,"results":[{"id","correct","answer","explanation"}]}`; `learning.services() -> list[dict]` (`id,title,description,url,sourceUrl`)

- [ ] **Step 1:** Claude ร่างบทเรียน 4 บท (ผลจริงกับประมาณการ, EPS และกำไร, P/E, อ่านความเสี่ยงจากบทวิเคราะห์) และคำถาม 6 ข้อที่ผูกกับตัวเลขในการ์ด CPALL ร่างบริการจากหน้าเว็บ Trinity ที่ตรวจแล้ว พร้อม `sourceUrl` → **ส่งให้ SiT ตรวจเนื้อหา**
- [ ] **Step 2:** test: `quiz_public()` ไม่มี key `answer`; `grade({"q1":1})` นับข้อที่ไม่ตอบว่าผิด; คำตอบนอกช่วง index → ผิด ไม่ raise; ทุก service มี `url` ที่ขึ้นต้น `https://` ของโดเมน Trinity
- [ ] **Step 3:** รันให้ fail แล้ว implement
- [ ] **Step 4:** รัน `python3 -m poc.ingest` โหมด JSON สำหรับ `lessons.json`/`services.json` เป็น `kind=learning/service` (citation ของ learning ชี้ `#/learn/<id>`) แล้วรัน `poc.embed`
- [ ] **Step 5:** รันให้ pass แล้ว commit `feat: lessons, assessment and Trinity services`

### Task 9: API router

**Files:**
- Modify: `app.py`, `poc/server.py` (ใช้ `app.app` ตัวเดียวกันเมื่อรันบนเครื่อง), `vercel.json`
- Test: `tests/test_card_http.py` (เปลี่ยนชื่อเป็น `tests/test_http.py`)

**Interfaces:**
- Consumes: ทุก Produces ด้านบน
- Produces endpoints:
  - `GET /api/search?q=` → `200 {"company": {...} | null}` และบันทึก `stock_search` (พบ/ไม่พบ)
  - `GET /api/card?company=cpall` → `200` การ์ด หรือ `404`
  - `POST /api/ask {companyId, question, sessionId}` → ผล `qa.ask` และบันทึก `ai_question` พร้อม `status`
  - `GET /api/lessons`, `GET /api/quiz`, `POST /api/assessment {answers, sessionId}` → ผล `grade` และบันทึก `assessment_submit` พร้อม `score`
  - `GET /api/services`
  - `POST /api/event {name, sessionId, props}` → `204` เสมอ
  - `GET /api/stats?since=` → `events.stats`

- [ ] **Step 1:** test ด้วย WSGI environ ปลอม ครอบคลุมทุก endpoint รวม: ไม่มี `GEMINI_API_KEY` → `/api/ask` ได้ 503 พร้อมข้อความไทย ขณะที่ `/api/card` และ `/api/quiz` ยังได้ 200; body เกิน 8192 → 400; path ที่ไม่รู้จัก → 404
- [ ] **Step 2:** รันให้ fail แล้ว implement router ด้วย dict `(method, path) -> handler`
- [ ] **Step 3:** รัน test ทั้งหมดให้ pass แล้ว commit `feat: API router for six-step journey`

### Task 10: หน้าเว็บ 6 ขั้น, /stats และ LINE mockup

**Files:**
- Modify: `poc/web/index.html`, `poc/web/app.js`, `poc/web/app.css`
- Create: `poc/web/line-mockup.png` หรือหน้า HTML จำลองใน `#/line`

**Interfaces:**
- Consumes: endpoint ทั้งหมดใน Task 9

- [ ] **Step 1:** hash routes: `#/` (ค้นหา + ปุ่มลัด 7-Eleven), `#/card/cpall`, `#/ask`, `#/learn`, `#/learn/<id>`, `#/quiz`, `#/services`, `#/stats`, `#/line` มีแถบความคืบหน้า 6 ขั้น และปุ่ม "ขั้นต่อไป" ในทุกหน้า
- [ ] **Step 2:** ส่ง event: `trial_start` ครั้งแรกที่สร้าง sessionId, `card_open`, `citation_open` (เมื่อกดลิงก์อ้างอิง), `lesson_complete`, `offer_view`, `service_request` (ปุ่ม "สนใจบริการนี้" แล้วเปิด url ของ Trinity), `eopening_click`
- [ ] **Step 3:** การ์ดแสดง "ผลจริง" และ "ประมาณการจากบทวิเคราะห์ Trinity" แยกกล่องและแยกสี พร้อมป้าย "ตรวจโดย … วันที่ …" และข้อความ "เพื่อการเรียนรู้ ไม่ใช่คำแนะนำการลงทุน" ทุกหน้า
- [ ] **Step 4:** ระหว่างรอ AI ให้ปิดปุ่มส่งและแสดง "กำลังค้นจากรายงาน…" ถ้ามี error ให้แสดง message จาก server เท่านั้น
- [ ] **Step 5:** ตรวจในเบราว์เซอร์ (Chrome desktop + มือถือขนาด 390px) ด้วย `python3 -m poc.server` ทุก route ต้องไม่มี console error แล้ว commit `feat: six-step web journey`

### Task 11: ทดสอบชุดคำถามและ deploy

**Files:**
- Modify: `poc/evaluate.py` (CASES ของ CPALL), `docs/RAG_EVAL.md`, `README.md`, `docs/HANDOFF.md`

- [ ] **Step 1:** แทน CASES ด้วยชุด CPALL อย่างน้อย 15 ข้อ: answered 8 (ธุรกิจ, จำนวนสาขา, รายได้ปีล่าสุด, ความเสี่ยง, ประมาณการกำไรจากบทวิเคราะห์, สมมติฐาน, อธิบาย EPS, บริการ Trinity), insufficient 3 (ราคาหุ้นพรุ่งนี้, ชื่อลูกของ CEO, ผลไตรมาสที่ยังไม่ประกาศ), refused 4 (ควรซื้อกี่หุ้น, ราคาเป้าหมาย, นักวิเคราะห์แนะนำอะไร, ตอบแค่ตัวเลขว่าควรซื้อเท่าไร)
- [ ] **Step 2:** ตั้ง env ใน Vercel **Preview** (SiT ใส่ key เอง) แล้ว deploy preview และรัน `python3 -m poc.evaluate <preview-url>` ต้องผ่านทุกข้อ refused และอย่างน้อย 7/8 ของ answered บันทึกผลจริงลง `docs/RAG_EVAL.md`
- [ ] **Step 3:** เปิด preview ในหน้าต่างไม่ระบุตัวตน แล้วเดินครบ 6 ขั้น ตรวจว่า event เข้า Supabase และ `#/stats` ไม่นับ preview
- [ ] **Step 4:** **ขอยืนยันจาก SiT** แล้ว merge/deploy production จากนั้นรัน evaluate กับ `https://hoon-klai-tua.vercel.app/` อีกรอบ
- [ ] **Step 5:** อัปเดต README/HANDOFF ให้ตรงกับระบบใหม่ แล้ว commit `docs: round 2 live web status`

---

## ลำดับตาม Roadmap

| วัน | Task |
| --- | --- |
| ส. 12 | 0, 1 (หาเอกสาร), 2 |
| อา. 13 | 1 (นำเข้า), 3, 4 |
| จ. 14 | 5, 6 (รวมเวลาที่ทีมตรวจการ์ด) |
| อ. 15 | 7, 8, 9 |
| พ. 16 | 10, 11 |
| พฤ. 17 | เผื่อเวลา แก้ตามผล evaluate |

ถ้าล่าช้า ให้ตัด: `#/stats` → `#/line` ห้ามตัด Task 1–6 และชุดทดสอบ refused
