# หุ้นใกล้ตัว (Hoon Klai Tua)

หุ้นใกล้ตัวเป็นโครงการของทีม PerfectFamily ในการแข่งขัน Trinity Hackathon 2026 ทีมกำลังศึกษาวิธีช่วยให้คนที่สนใจหุ้นเริ่มจากธุรกิจหรือแบรนด์ใกล้ตัว แล้วค้นข้อมูลบริษัท เข้าใจความเสี่ยง และตรวจสอบที่มาได้ก่อนตัดสินใจว่าจะศึกษาต่อหรือใช้บริการใด

เป้าหมายทางธุรกิจที่ทีมเลือกสำหรับรอบสองคือ **การหาลูกค้าใหม่ให้ Trinity (Customer Acquisition)** ผ่านเส้นทางที่เริ่มจากการเรียนรู้ ผู้ใช้ต้องเลือกขั้นตอนต่อไปด้วยตนเอง การเข้าใจข้อมูลไม่ได้หมายความว่าต้องเปิดบัญชีหรือซื้อขาย

## สถานะระบบ ณ 14 ธันวาคม 2569

**เว็บ:** https://hoon-klai-tua.vercel.app ใช้ข้อมูลจริงของ 5 บริษัท (CPALL, ADVANC, BJC, OSP, MINT; ฝึกคิด/Evolution/ข่าวล่าสุดยังเฉพาะ CPALL) ผู้ใช้เริ่มจาก Welcome 2 คำถาม (ข้ามได้) แล้วค้นแบรนด์ → Research Card → ถาม AI / ฝึกคิด / บทเรียน → งบซื้อหุ้นและบริการ Trinity ระดับความรู้กำหนดความซับซ้อน เป้าหมายกำหนดขั้นต่อไป ช่องทางอื่น: LINE OA จริง (มี Rich Menu) และ MCP endpoint

```text
One Report 2568 + เอกสารที่เพิ่มด้วย poc.add_doc ─┐
บทวิเคราะห์ Trinity (ถอดความ)                      ├─► poc/build_kb.py ─► poc/data/kb.json, kb/*.json ─► poc/embed.py
บทเรียน + บริการ Trinity + ไฮไลต์ยกคำต่อคำ ───────┘
คำถาม ─► "ฉันควรซื้อไหม" → ปฏิเสธพร้อมเหตุผล + มุมมอง Trinity
      ─► ถามคำแนะนำ/ราคาเป้าหมาย → ตอบจาก analyst_view.json (วันที่ หน้า คำเตือน) ไม่ผ่าน AI
      ─► คำถามอื่น → ค้นแบบผสม (คำ + ความหมาย) ─► Gemini ─► ตรวจรหัสอ้างอิง ─► คำตอบ + ลิงก์หน้าเอกสาร
การใช้งาน (ไม่เก็บข้อความคำถาม) ─► Supabase ตาราง events ─► หน้า #/stats
```

| ส่วน | สถานะ | หลักฐาน |
| --- | --- | --- |
| ถาม AI จาก One Report + บทวิเคราะห์ พร้อมเลขหน้า | **Implemented** — 13 ธ.ค. รัน 41 ข้อ CPALL บนเว็บจริงรอบเดียว: เนื้อหาถูก 21/21, อ้างอิงถูก 21/21, ปฏิเสธถูก 16/16 (รอบรวมบริษัทอื่นยังไม่ได้รัน) | `poc/qa.py`, `poc/retrieve.py`, [ผลประเมิน](docs/RAG_EVAL.md) |
| มุมมองนักวิเคราะห์ Trinity (คำแนะนำ ราคาเป้าหมาย เหตุผล ความเสี่ยง) แสดงบน Research Card ทั้ง 5 บริษัท พร้อมวันที่ หน้า และคำเตือน และ Ask AI, LINE, MCP ตอบจากไฟล์เดียวกันโดยไม่ผ่าน AI ส่วนคำถามแนว "ฉันควรซื้อไหม" ถูกปฏิเสธพร้อมเหตุผลแล้วแสดงมุมมอง Trinity | **Implemented** | `poc/qa.py`, `tests/test_analyst_view.py`, `tests/test_qa_safety.py` |
| Research Card 5 บริษัท (ผลจริงแยกจากประมาณการ) | **Implemented** — AI ร่าง ทีม PerfectFamily อนุมัติ (CPALL 12 ธ.ค., อีก 4 บริษัท 13 ธ.ค. 2569) | `poc/data/cards/` |
| ฝึกคิด / Think & Compare: ตอบโจทย์ CPALL แล้วเทียบเหตุผลนักวิเคราะห์ เช็ก Rubric เอง แก้คำตอบได้ | **Implemented** — ยังไม่ได้ทดสอบกับผู้ใช้ เฉลยเป็นสรุปของทีม ยังไม่ผ่านนักวิเคราะห์ | `poc/exercise.py`, `poc/data/exercises.json` |
| บทเรียน 4 บท แบบทดสอบ 6 ข้อ บริการ Trinity 6 รายการ | **Implemented** | `poc/learning.py`, `poc/data/*.json` |
| จำกัดจำนวนครั้งต่อเครือข่าย: ถาม AI 8 ครั้ง/นาที 120 ครั้ง/วัน, บันทึกการใช้งาน 120 ครั้ง/นาที | **Implemented** — นับรวมใน Supabase (`rate_hit` ใน `docs/supabase.sql`) ถ้า Supabase ไม่ตอบจะนับแยกในแต่ละเครื่องแทน ปรับได้ด้วย `HOON_RATE_ASK` / `HOON_RATE_EVENT` | `poc/ratelimit.py`, `tests/test_ratelimit.py` |
| บันทึกการใช้งาน (events) และหน้าสถิติ | **Implemented** — ทดสอบบน Preview แล้ว | `poc/events.py`, `docs/supabase.sql` |
| หลายบริษัท (5), LINE OA + Rich Menu, MCP endpoint, ข่าวแจ้งตลาดฯ อัตโนมัติ | **Implemented** | `poc/companies.py`, `poc/line.py`, `poc/line_menu.py`, `poc/mcp_server.py`, `poc/news.py` |
| เพิ่มเอกสาร PDF ด้วยคำสั่งเดียว | **Implemented** — ตัวอย่าง OSP Opportunity Day 3Q26 | `poc/add_doc.py`, [วิธีใช้](docs/ADD_DOC.md) |
| ทดสอบกับผู้ใช้จริง | **Proposed** — ยังไม่ได้ทำ | — |

### คำสั่งที่ใช้

```sh
python3 -B -m unittest discover -s tests -t .       # ทดสอบทั้งหมด (ไม่ต้องใช้ AI หรืออินเทอร์เน็ต)

export GEMINI_API_KEY="..."                          # คีย์จาก Google AI Studio ห้าม commit
python3 -m poc.sources                                # (ครั้งแรก) ดาวน์โหลด One Report ใน poc/data/sources.json แล้วดึงข้อความลง docs/sources/
python3 -m poc.build_kb && python3 -m poc.embed      # สร้างฐานความรู้ + embedding (เฉพาะชิ้นที่ยังไม่มี)
for f in poc/data/kb/*.json; do python3 -m poc.embed $f; done   # บริษัทอื่น: ไฟล์ละบริษัท
python3 -m poc.add_doc osp "https://.../report.pdf" --title "ชื่อเอกสาร" --date 2026-03-01   # เพิ่ม PDF 1 ฉบับ (ดู docs/ADD_DOC.md) เติม --dry-run เพื่อทดลองโดยไม่แก้ไฟล์
python3 -m poc.card draft cpall                      # AI ร่างการ์ด (สถานะ draft ยังไม่ขึ้นเว็บ)
python3 -m poc.card approve cpall --reviewer "ทีม PerfectFamily"
python3 -m poc.qa "รายได้รวมปี 2568 เท่าไร"           # ดูว่าระบบหยิบหน้าไหนให้ AI และคำตอบ
python3 -m poc.evaluate                              # วัดผล 41 คำถาม CPALL (รันในเครื่อง ไม่ต้องเปิดเซิร์ฟเวอร์; อีก 13 ข้อของบริษัทอื่นอยู่ใน MULTI_CASES)
HOON_PORT=8123 python3 -m poc.server                 # เปิดเว็บบนเครื่องที่ http://127.0.0.1:8123
```

## Repository นี้ใช้ทำอะไร

### เปิดเดโมบนเครื่องทีม

ตั้ง `GEMINI_API_KEY` แล้วรัน `HOON_PORT=8123 python3 -m poc.server` จากโฟลเดอร์ Repository แล้วเปิด http://127.0.0.1:8123 ใน Chrome กด Ctrl+C เพื่อหยุด ถ้าไม่ตั้งคีย์ ส่วนอื่นยังใช้ได้แต่ถาม AI จะตอบไม่ได้

Repository เก็บโค้ดเว็บและเอกสารเทคนิคของทีม ดู [สถานะและงานค้าง](docs/HANDOFF.md) (ประวัติเก่าอยู่ใน `docs/archive/`)

**เริ่มอ่านตามลำดับนี้**

1. [PROJECT_CONTEXT.md](docs/PROJECT_CONTEXT.md) — ที่มา ปัญหา กลุ่มเป้าหมาย แนวคิดรอบแรก และทิศทางรอบสอง
2. [JUDGES_FEEDBACK.md](docs/JUDGES_FEEDBACK.md) — สิ่งที่กรรมการต้องการเห็น งานเดิมยังขาดอะไร และงานที่ต้องปรับ
3. [HANDOFF.md](docs/HANDOFF.md) — สถานะล่าสุด งานค้าง และแผนที่เอกสาร (ไฟล์สถานะไฟล์เดียว)
4. [AGENTS.md](AGENTS.md) — ข้อกำหนดสำหรับผู้พัฒนาและ AI Coding Agent ทุกตัว

## ทิศทางที่ทีมตกลงใช้ในรอบสอง

- **กลุ่มหลัก: Active Considerers** — ผู้ที่กำลังศึกษาหุ้นไทยรายบริษัท ยังไม่เคยซื้อหุ้นไทย และพร้อมพิจารณาขั้นตอนต่อไปเมื่อเหมาะสม
- **กลุ่มรอง: Early Investors** — ผู้ที่เริ่มซื้อหุ้นไทยผ่านผู้ให้บริการอื่น แต่ยังต้องการความช่วยเหลือในการเข้าใจธุรกิจ ความเสี่ยง หรือแหล่งข้อมูล
- **ปัญหาหลักที่เลือกศึกษา: Research-to-Decision Gap** — ช่องว่างระหว่างการพบข้อมูลลงทุนกับการนำข้อมูลนั้นมาประเมินธุรกิจและความเสี่ยงด้วยตนเอง อาจเกิดจากหาข้อมูลล่าสุดไม่พบ อ่านแล้วไม่เข้าใจ หรือไม่มั่นใจที่มา
- **โอกาสทางธุรกิจ: Knowledge-to-Customer Journey** — ศึกษาว่าการเรียนรู้ที่มีประโยชน์จะเชื่อมไปสู่ความสนใจบริการของ Trinity โดยสมัครใจได้อย่างไร

ทั้งหมดนี้เป็น **ทิศทางทำงานที่ทีมเลือก** ยังไม่ใช่ผลพิสูจน์ว่าผู้ใช้ทุกคนพบปัญหานี้ หรือคำตอบว่าผลิตภัณฑ์สุดท้ายต้องมีฟีเจอร์ใด

## Roadmap การพัฒนาระบบ

Phase 00–08 ทำครบในขอบเขต PoC แล้ว ณ 12 ธ.ค. 2569 (ยกเว้นการทดสอบกับผู้ใช้จริงใน Phase 07) รายการด้านล่างเก็บไว้เพื่อแสดงลำดับที่ทีมใช้

1. **Phase 00 — Project Foundation:** จัดบริบท เอกสาร และหลักการทำงานร่วมกัน
2. **Phase 01 — System Requirements & Scope:** ตกลงว่าระบบต้องทำอะไร ขอบเขต PoC และเกณฑ์ยอมรับ
3. **Phase 02 — Conceptual Architecture:** วางส่วนประกอบและการไหลของข้อมูลโดยยังไม่เลือกเครื่องมือ
4. **Phase 03 — Technical Research & Experiments:** ศึกษาแหล่งข้อมูล สิทธิ์ เอกสาร AI การเชื่อมระบบ และทดลองความเป็นไปได้
5. **Phase 04 — Detailed System Design & Tech Stack:** เลือกแบบระบบและเครื่องมือจากผลศึกษา
6. **Phase 05 — Implementation Planning:** แตกงาน ลำดับการพัฒนา และวิธีตรวจรับ
7. **Phase 06 — Development:** พัฒนาระบบตามขอบเขตที่ตกลง
8. **Phase 07 — Testing & Validation:** ทดสอบตามเกณฑ์และบันทึกผลจริง
9. **Phase 08 — Deployment & Documentation:** จัดสภาพแวดล้อมใช้งานและส่งต่อเอกสาร

**PoC (Proof of Concept)** คือต้นแบบขอบเขตเล็กที่ใช้พิสูจน์ว่างานสำคัญทำได้จริง แยกจากระบบ Production ที่ต้องพร้อมให้บริการต่อเนื่อง ดูผลลัพธ์ที่คาดหวังและงานค้างของแต่ละ Phase ใน [HANDOFF.md](docs/HANDOFF.md)

## แหล่งข้อมูลและสถานะ

- **รอบแรก:** `PerfectFamily_HoonKlaiTua.pdf` เป็น Concept Deck ที่ทีมจัดทำและเก็บไว้นอก Repository ภาพหน้าจอ Dashboard และตัวเลขบางส่วนเป็นตัวอย่าง แผน Prototype และการทดสอบยังเป็นข้อเสนอ
- **รอบสอง:** [Google Doc ที่ทีมทำงานร่วมกัน](https://docs.google.com/document/d/1QTYS0x-LpiVtOC-9NFsQHSiqynRR05pYU9ptyjlGLxE/edit) เป็นแหล่งทิศทางล่าสุด ณ วันที่จัดทำเอกสาร และอาจเปลี่ยนได้
- **งานพัฒนา:** Repository นี้คือโค้ดของเว็บที่ใช้งานจริง ตารางสถานะด้านบนแยกสิ่งที่ทำแล้ว (Implemented) กับข้อเสนอ (Proposed) อย่าอ้างว่าแนวคิดในสไลด์ที่ยังไม่อยู่ในตารางคือระบบที่ทำเสร็จแล้ว

งานส่งรอบสองตามกำหนดที่ทีมแจ้งคือ **10 ธันวาคม 2569 เวลา 23:59 น. ตามเวลาประเทศไทย** (ทีมปรับงานต่อถึงวันที่ผู้จัดอนุญาต) ควรตรวจประกาศผู้จัดอีกครั้ง

## ขึ้นเว็บบน Vercel

1. Ask AI บน Production และ Preview ใช้ Vercel AI Gateway ผ่าน Vercel OIDC หรือ `AI_GATEWAY_API_KEY` สำหรับ embedding ของคำถาม (`google/gemini-embedding-001` ขนาด 768 มิติ) และคำตอบ (`google/gemini-2.5-flash-lite` รองรับเครดิตฟรี) รุ่นตอบคำถามปรับได้ด้วย `HOON_GEMINI_ANSWER_MODEL` ใช้ `GEMINI_API_KEY` สำหรับ Gemini API โดยตรง และใช้ `SUPABASE_URL` กับ `SUPABASE_SERVICE_KEY` สำหรับสถิติและโควตาของแอป Production ใช้ 8 ครั้งต่อนาทีและ 120 ครั้งต่อวันต่อเครือข่าย
2. Push สาขาขึ้น GitHub แล้ว Vercel สร้าง Preview ให้อัตโนมัติ ตรวจบน Preview ก่อนเสมอ
3. Production = merge เข้า `main` ทำเมื่อทีมยืนยันแล้วเท่านั้น เพราะกรรมการตรวจจากเว็บนี้
4. events จาก Preview ติดป้าย `preview` หน้า `#/stats` นับเฉพาะ `production`

[Gemini API](https://ai.google.dev/gemini-api/docs) · [Vercel Python Runtime](https://vercel.com/docs/functions/runtimes/python) · [Supabase](https://supabase.com/docs)
