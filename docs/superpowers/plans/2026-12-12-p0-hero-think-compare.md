# P0 Hero: ฝึกคิด / Think & Compare — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** เพิ่มเส้นทาง Hero ที่ยังขาด (ตอบโจทย์ CPALL 1 ข้อ → เทียบเหตุผลนักวิเคราะห์ → เช็ก Rubric → แก้คำตอบ) ให้เว็บผ่านเกณฑ์ P0 ครบ 7 ข้อของ Phase 04 ฉบับใหม่

**Architecture:** โจทย์และเหตุผลนักวิเคราะห์เป็น JSON ที่ทีมตรวจได้ (`poc/data/exercises.json`) เสิร์ฟผ่าน API เดิมแบบ GET ไม่เรียก Gemini เลย คำตอบผู้ใช้อยู่ใน `sessionStorage` ของเบราว์เซอร์ ไม่ส่งขึ้น server ส่วนการวัดผลใช้ events เดิม เพิ่มชื่อ event ใหม่

**Tech Stack:** Python 3 WSGI (`app.py`), HTML/JS ธรรมดา (`poc/web/app.js`), `unittest`, Supabase (events), Vercel Preview

**Spec:** `docs/superpowers/plans/2026-12-12-p0-p3-design.md` (อนุมัติโดย SiT 12 ธ.ค. 2569 — ข้อ 4.1 ทำจริงเฉพาะ Hero, ข้อ 5.3 โจทย์แรกตามร่าง, ข้อ 6 ไม่แสดงราคาเป้าหมาย/คำแนะนำ)

## Global Constraints

- ห้ามมีราคาเป้าหมาย คำแนะนำซื้อ/ถือ/ขาย Upside หรือ Consensus ในโจทย์ เฉลย หรือหน้าใหม่ (AGENTS.md, design ข้อ 6)
- ทุกเหตุผลนักวิเคราะห์ต้องมี `docId` + `page` ที่มีอยู่จริงใน `poc/data/analyst_notes.json` และข้อความต้องอ้างตัวเลขที่ปรากฏในหน้านั้น
- ป้ายบนเฉลยตามตัวอักษร: `ทีมสรุปจากบทวิเคราะห์ Trinity · ยังไม่ผ่านการตรวจของนักวิเคราะห์` (แสดงเมื่อ `review.status != "analyst_approved"`)
- ข้อความ Rubric ตามตัวอักษร: `คุณเช็กเอง ระบบไม่ได้ให้คะแนน และไม่ได้วัดว่าคุณเห็นด้วยกับนักวิเคราะห์หรือไม่`
- ข้อความคำตอบผู้ใช้ห้ามออกจากเบราว์เซอร์ (ไม่อยู่ใน `/api/event` props, ไม่อยู่ใน URL)
- ไม่บังคับทำโจทย์ก่อนดูการ์ดหรือถาม AI
- ทุกงานบน branch `claude/p0-hero` → Vercel Preview → SiT อนุมัติ → merge `main`
- ทดสอบทั้งหมด: `python3 -m unittest discover -s tests` ต้องผ่าน (ปัจจุบัน 110 OK)

## Review Focus

1. **เปิดลิงก์ `#/practice/<id>` ที่ไม่มีอยู่** → ต้องเห็นข้อความ "ไม่พบโจทย์นี้" พร้อมปุ่มกลับการ์ด ไม่ใช่หน้าว่าง (Task 1 test `test_unknown_id_is_404`, Task 3 manual check)
2. **กด "เทียบกับนักวิเคราะห์" ทั้งที่ยังไม่ได้พิมพ์อะไร** → ยอมให้ดูได้ แต่เตือนหนึ่งบรรทัด "ลองตอบสั้นๆ ก่อนจะได้เห็นว่าตัวเองมองข้ามอะไร" ไม่บล็อก (Task 3)
3. **ผู้ใช้พิมพ์ยาวมาก/วางข้อความยาว** → ช่องตอบจำกัด 600 ตัวอักษรต่อช่อง (`maxlength`) ไม่มีการส่งขึ้น server จึงไม่มีผลกับ API (Task 3)
4. **Supabase ยังไม่ได้รัน SQL เพิ่มชื่อ event ใหม่** → event ใหม่ถูกปฏิเสธที่ DB แต่หน้าเว็บต้องทำงานปกติ (record ไม่ raise อยู่แล้ว) และหน้า stats แสดง 0 (Task 2 test `test_new_events_allowed`)
5. **มือถือจอแคบ** → คำตอบผู้ใช้กับเหตุผลนักวิเคราะห์ซ้อนบน/ล่าง ไม่ล้นจอ (Task 3 CSS + ตรวจบน Preview 375 px)

---

### Task 1: ข้อมูลโจทย์ + API

**Files:**
- Create: `poc/data/exercises.json`
- Create: `poc/exercise.py`
- Modify: `app.py` (เพิ่ม route)
- Test: `tests/test_exercise.py`

**Interfaces:**
- Produces:
  - `exercise.list_public() -> list[dict]` — `[{"id", "companyId", "title", "question"}]`
  - `exercise.get(exercise_id: str) -> dict | None` — ทั้ง object ตาม schema ด้านล่าง, `None` ถ้าไม่พบหรือ id ไม่ใช่ `[a-z0-9-]{1,40}`
  - `GET /api/exercises` → 200 `list_public()`
  - `GET /api/exercise?id=<id>` → 200 object หรือ 404 `{"status": "not_found", "message": "ไม่พบโจทย์นี้"}`

Schema ของแต่ละโจทย์ใน `exercises.json` (array):

```json
{
  "id": "cpall-1q26-profit",
  "companyId": "cpall",
  "title": "ทำไมกำไรโตเร็วกว่ายอดขาย",
  "question": "ไตรมาส 1/2569 ยอดขาย CPALL โต 5.5% แต่กำไรสุทธิโต 20.2% ทำไมกำไรโตเร็วกว่ายอดขายมาก และมีอะไรที่ต้องระวัง",
  "facts": [{"label": "...", "value": "...", "docId": "trinity-cpall-2026-05-14", "page": 1}],
  "analyst": [{"point": "...", "docId": "trinity-cpall-2026-05-14", "page": 1, "missed": false}],
  "rubric": [{"id": "understanding", "label": "เข้าใจ", "check": "..."}],
  "next": [{"url": "#/learn/<lesson-id>", "label": "..."}],
  "review": {"status": "team_summary", "by": "ทีม PerfectFamily", "date": "2026-12-12"}
}
```

เนื้อหาโจทย์แรก (จาก design ข้อ 5.3, ตัวเลขจาก analyst_notes หน้า 1–2):
- `facts`: ยอดขาย 1Q26 259,355 ลบ. +5.5% YoY (p1) · กำไรสุทธิ 9,118 ลบ. +20.2% YoY (p1) · อัตรากำไรขั้นต้น 22.7% (p1) · SG&A ต่อยอดขาย 19.8% (p1)
- `analyst`: (1) GPM เพิ่มเป็น 22.7% จากการเน้นสินค้ามาร์จิ้นสูง (p1) (2) SG&A ต่อยอดขายลดเหลือ 19.8% จากการคุมค่าใช้จ่ายและการยืดอายุค่าเสื่อมระบบ IT ซึ่งเป็นเรื่องทางบัญชี ไม่ใช่ขายได้มากขึ้น (p1, `missed: true`) (3) ความเสี่ยง: เศรษฐกิจและกำลังซื้อชะลอ การแข่งขันสูงขึ้น (p1)
- `rubric`: 4 ข้อตาม design ข้อ 5.4 (`understanding`, `evidence`, `reasoning`, `risk`)
- `next`: `#/learn/read-risks` (อ่านความเสี่ยงในรายงาน) และ `#/services`

- [ ] **Step 1: เขียน test ที่ล้มก่อน** ใน `tests/test_exercise.py`

```python
class ExerciseTest(unittest.TestCase):
    def test_list_public_has_first_exercise(self):
        ids = [e["id"] for e in exercise.list_public()]
        self.assertIn("cpall-1q26-profit", ids)
        self.assertNotIn("analyst", exercise.list_public()[0])

    def test_unknown_id_is_none(self):
        self.assertIsNone(exercise.get("nope"))
        self.assertIsNone(exercise.get("../etc/passwd"))

    def test_every_citation_points_to_a_real_analyst_page(self):
        notes = {d["docId"]: d["pages"] for d in json.loads(NOTES.read_text())["documents"]}
        for ex in json.loads(EXERCISES.read_text()):
            for item in ex["facts"] + ex["analyst"]:
                self.assertIn(str(item["page"]), notes[item["docId"]])

    def test_fact_numbers_appear_on_cited_page(self):
        # every number like 259,355 / 20.2% / 22.7 in a fact value appears in that page's text
        ...  # regex r"\d[\d,]*\.?\d*" over value; assert each found in "".join(page lines)

    def test_no_target_price_or_rating(self):
        text = EXERCISES.read_text()
        self.assertIsNone(qa.TARGET_PRICE.search(text))
        self.assertIsNone(qa.RATING_WORD.search(text))
        self.assertFalse(qa.leaks(text))

    def test_rubric_has_four_items(self):
        self.assertEqual([r["id"] for r in exercise.get("cpall-1q26-profit")["rubric"]],
                         ["understanding", "evidence", "reasoning", "risk"])
```

ใน `tests/test_http.py` (ใช้ helper เดิมของไฟล์นั้น) เพิ่ม `test_exercise_api` : `/api/exercise?id=cpall-1q26-profit` → 200 มี `analyst`; `test_unknown_id_is_404`: `id=nope` → 404 `status == "not_found"`

- [ ] **Step 2: รัน test ให้เห็นว่าล้ม**
Run: `python3 -m unittest tests.test_exercise tests.test_http -v`
Expected: FAIL `ModuleNotFoundError: poc.exercise` / 404 จาก route ที่ยังไม่มี

- [ ] **Step 3: สร้าง `exercises.json`, `poc/exercise.py` (อ่านไฟล์แบบเดียวกับ `learning._load`), เพิ่ม 2 route ใน `ROUTES` ของ `app.py`**
ตรวจ id ด้วย regex `^[a-z0-9-]{1,40}$` ก่อนค้น

- [ ] **Step 4: รัน test ให้ผ่าน**
Run: `python3 -m unittest tests.test_exercise tests.test_http -v` → OK แล้ว `python3 -m unittest discover -s tests` → OK ทั้งหมด

- [ ] **Step 5: Commit** `git commit -m "feat: think & compare exercise data and API"`

---

### Task 2: Events สำหรับวัด Adoption / Completion

**Files:**
- Modify: `poc/events.py` (`EVENTS`)
- Modify: `docs/supabase.sql` (เพิ่มส่วน migration ท้ายไฟล์)
- Modify: `poc/web/app.js` (`statsPage` labels + 2 อัตรา)
- Test: `tests/test_events.py`

**Interfaces:**
- Produces: ชื่อ event ใหม่ `exercise_seen`, `exercise_start`, `exercise_compare`, `exercise_revise`, `exercise_complete`, `answer_report` — props อนุญาตแค่ `{"id": <exercise id>, "mode": "quick"|"deep", "status": <ai status>}`
- Consumes: `events.record`, `events.stats` เดิม

นิยาม (Doc KPI Dictionary): Adoption = `exercise_start` sessions ÷ `exercise_seen` sessions · Completion = `exercise_complete` sessions ÷ `exercise_start` sessions. `exercise_complete` = ผู้ใช้กด "บันทึกคำตอบที่แก้แล้ว" หรือ "เสร็จแล้ว" หลังจากเปิดเฉลย

- [ ] **Step 1: test ที่ล้ม** — `test_new_events_allowed`: mock `urlopen`, เรียก `events.record("exercise_start", UUID, {"id": "cpall-1q26-profit"})` แล้ว assert มีการส่ง row ชื่อนี้; `test_stats_returns_sessions_per_event`: mock RPC คืน `[{"name":"exercise_start","events":5,"sessions":4}, ...]` แล้ว assert `stats()["sessionsBy"]["exercise_start"] == 4`
- [ ] **Step 2: รัน** `python3 -m unittest tests.test_events -v` → FAIL
- [ ] **Step 3: เพิ่มชื่อใน `EVENTS`; ให้ `stats()` คืนเพิ่ม `"sessionsBy": {name: sessions}` (คง `counts`, `sessions` เดิม)**
เพิ่มท้าย `docs/supabase.sql`:
```sql
-- 2569-12-12: Think & Compare events
alter table public.events drop constraint if exists events_name_check;
alter table public.events add constraint events_name_check check (name in (
  'trial_start','stock_search','card_open','citation_open','ai_question',
  'lesson_complete','assessment_submit','offer_view','service_request','eopening_click',
  'exercise_seen','exercise_start','exercise_compare','exercise_revise','exercise_complete','answer_report'));
```
`statsPage`: เพิ่ม label 6 ตัว และ 2 แถว "อัตราเริ่มฝึกคิด" / "อัตราทำจบ" คำนวณจาก `sessionsBy` (แสดง "–" ถ้าตัวหารเป็น 0)
- [ ] **Step 4: รัน** `python3 -m unittest discover -s tests` → OK
- [ ] **Step 5: รัน SQL ใน Supabase** (SQL Editor ของโปรเจกต์ `xnmwgdawltistfjtlxrr` ผ่าน Chrome ของ SiT หรือให้ SiT กด Run) → "Success. No rows returned"
- [ ] **Step 6: Commit** `git commit -m "feat: exercise events and adoption/completion stats"`

---

### Task 3: หน้า "ฝึกคิด" (Think & Compare) + ทางเลือก ดูเร็ว/ฝึกคิด

**Files:**
- Modify: `poc/web/app.js` (หน้าใหม่ `practicePage(id)`, route `practice`, ปุ่มบน `cardPage`, `STEPS`)
- Modify: `poc/web/app.css`
- Test: `tests/test_http.py` (`test_app_js_has_practice_route`: GET `/app.js` มีสตริง `practice:` และป้ายเฉลยตามตัวอักษร)

**Interfaces:**
- Consumes: `GET /api/exercise?id=` (Task 1), event names (Task 2), helper เดิม `el`, `page`, `citeLink`, `track`, `getJSON`, `nextButton`
- Produces: route `#/practice/<id>`; key `sessionStorage` = `hkt-practice-<id>` เก็บ `{"first": {conclusion, evidence, risk}, "revised": {...}|null, "rubric": {id: bool}, "stage": "answer"|"compare"|"done"}`

พฤติกรรม (design ข้อ 5.1–5.4):
1. `STEPS` เป็น: ค้นหุ้น · การ์ด · ถาม AI · **ฝึกคิด** (`#/practice/cpall-1q26-profit`) · บทเรียน · บริการ (ย้ายแบบทดสอบออกจากแถบขั้น แต่ยังเข้าได้จาก `#/quiz` และหน้าบทเรียน)
2. `cardPage` ด้านบนมีปุ่มคู่ `ดูเร็ว` (อยู่หน้าการ์ด) / `ฝึกคิด →` แสดงแล้ว `track("exercise_seen", {id})` ครั้งเดียวต่อ session; ท้ายการ์ดเปลี่ยนปุ่มถัดไปเป็น "ลองฝึกคิดจากการ์ดนี้ →"
3. หน้าโจทย์: หัวข้อ, โจทย์, รายการ facts พร้อม `citeLink` (url = analyst doc url + `#page=N`), 3 `textarea` (`maxlength=600`, label: ข้อสรุปของคุณ / หลักฐานที่ใช้ / ความเสี่ยงที่ต้องระวัง), ลิงก์ "ติดตรงไหน? ถาม AI" → `#/ask`. พิมพ์ตัวแรก → `track("exercise_start")` ครั้งเดียว
4. ปุ่ม "เทียบกับนักวิเคราะห์ →": ถ้าทั้ง 3 ช่องว่าง แสดงบรรทัดเตือน (Review Focus 2) แต่ยังไปต่อได้; `track("exercise_compare")`; แสดงสองคอลัมน์ "คำตอบของคุณ" | "เหตุผลจากบทวิเคราะห์ Trinity" แต่ละข้อมี `citeLink`, ข้อที่ `missed: true` มีป้าย "จุดที่คนมักมองข้าม", ป้ายเฉลยตาม Global Constraints
5. Rubric 4 checkbox + ข้อความกำกับตามตัวอักษร
6. ปุ่ม "แก้คำตอบ" เปิดช่องเดิมพร้อมข้อความเก่า; บันทึกแล้วแสดง "คำตอบแรก" เทียบ "คำตอบที่แก้" และ `track("exercise_revise")` ; ปุ่ม "เสร็จแล้ว" → `track("exercise_complete")` แล้วแสดง `next` (บทเรียน / บริการ Trinity)
7. id ไม่พบ → `page("ไม่พบโจทย์นี้", ...)` + ปุ่มกลับ `#/card/cpall`
8. CSS: `.compare { display:grid; grid-template-columns: 1fr 1fr; gap }` และ `@media (max-width: 640px)` เป็นคอลัมน์เดียว

- [ ] **Step 1: test ที่ล้ม** (`test_app_js_has_practice_route`) → Run `python3 -m unittest tests.test_http -v` → FAIL
- [ ] **Step 2: สร้างหน้าและ CSS ตามข้อ 1–8**
- [ ] **Step 3: Run** `python3 -m unittest discover -s tests` → OK
- [ ] **Step 4: ทดสอบในเครื่อง** `python3 -m poc.server` แล้วเปิด `http://localhost:8000/#/practice/cpall-1q26-profit` ด้วย Playwright (375 px และ 1280 px): ทำครบ ตอบ → เทียบ → ติ๊ก rubric → แก้ → เสร็จ; ปิดแท็บเปิดใหม่แล้วคำตอบหาย; `#/practice/nope` เห็นหน้าไม่พบ; ตรวจว่า request ไป `/api/event` ไม่มีข้อความที่พิมพ์ (ดู network)
- [ ] **Step 5: Commit** `git commit -m "feat: think & compare practice page with quick/deep switch"`

---

### Task 4: ความโปร่งใส — อะไรใช้ได้จริง, ความเป็นส่วนตัว, แจ้งคำตอบผิด

**Files:**
- Modify: `poc/web/app.js` (หน้า `#/status`, ปุ่มแจ้งผิดใน `askPage`)
- Modify: `poc/web/index.html` (footer)
- Test: `tests/test_http.py` (`test_index_has_privacy_note`)

**Interfaces:**
- Consumes: event `answer_report` (Task 2) props `{"status": <ai status>}` เท่านั้น

- [ ] **Step 1: test ที่ล้ม** — GET `/` มีสตริง `ไม่เก็บข้อความคำถาม` และลิงก์ `#/status` → FAIL
- [ ] **Step 2: ทำ 3 ส่วน**
  - Footer เพิ่มบรรทัด (ข้อความที่ SiT เห็นในแผน Tech ข้อ 1.1): `เว็บนี้เก็บสถิติการใช้งานแบบไม่ระบุตัวตน ได้แก่ รหัสสุ่มของเบราว์เซอร์และหน้าที่เปิด ไม่เก็บข้อความคำถาม ชื่อ อีเมล หรือ IP ใช้เพื่อปรับปรุงเนื้อหาเท่านั้น คำถามที่ถาม AI ส่งไปประมวลผลที่ Google Gemini` + ลิงก์ `อะไรใช้ได้จริง` → `#/status`
  - `#/status` ตาราง 3 กลุ่มตาม design ข้อ 4.1 (ใช้ได้จริง / ภาพตัวอย่าง / ยังไม่มี)
  - ใต้คำตอบ AI ที่ `status == "answered"` มีปุ่มเล็ก "คำตอบนี้ผิด?" → `track("answer_report", {status})` แล้วเปลี่ยนเป็น "ขอบคุณ ทีมจะตรวจ" (ไม่ส่งข้อความคำถาม)
- [ ] **Step 3: Run** `python3 -m unittest discover -s tests` → OK
- [ ] **Step 4: Commit** `git commit -m "feat: privacy note, status page, report wrong answer"`

---

### Task 5: ขึ้น Preview, ตรวจ, เอกสาร, ขออนุมัติ

**Files:**
- Modify: `docs/HANDOFF.md` (ส่วนสถานะปัจจุบัน), `README.md` (ตาราง status)

- [ ] **Step 1:** อัปเดต HANDOFF/README: Think & Compare = Implemented (ยังไม่ Validated กับผู้ใช้), ระบุว่าเฉลยเป็น team summary
- [ ] **Step 2:** push `claude/p0-hero` → รอ Vercel Preview "Ready"
- [ ] **Step 3:** ตรวจบน Preview ผ่าน Chrome ของ SiT: เส้นทาง Hero ครบ, events ใหม่เข้า Supabase (ดู `rate_hits`/`events`), `/api/stats` มี `sessionsBy`, eval 32 ข้อไม่ต้องรันซ้ำถ้าไม่ได้แตะ `qa.py`/`kb.json` (ยืนยันด้วย `git diff main --stat`)
- [ ] **Step 4:** เปิด PR, แนบภาพหน้าจอมือถือ/จอใหญ่ ส่งการ์ดถาม SiT ก่อน merge
- [ ] **Step 5:** หลัง merge ตรวจ production ซ้ำ

---

### Task 6 (หลัง Hero ขึ้นเว็บจริง, ตัดได้ถ้าเวลาไม่พอ): หน้า "หุ้นใกล้ตัวในอนาคต" (#/vision)

ตาม design ข้อ 5.6.1 — แยกเป็นแผนสั้นต่างหากเมื่อถึงเวลา ไม่อยู่ใน PR ของ Hero
