# ส่งต่องานโครงการหุ้นใกล้ตัว

**อัปเดตล่าสุด 14 ธันวาคม 2569 21:30 (หลัง PR #62: สัดส่วนรายได้, ⓘ ศัพท์, 3 ระดับ + แบบทดสอบวัดระดับ, แก้ QA มือถือ, retrieval benchmark)** — ไฟล์นี้บอกสถานะปัจจุบันเท่านั้น ประวัติและผลทดลองเก่าอยู่ใน [archive/](archive/) ถ้าไฟล์ไหนขัดกัน ให้ถือไฟล์นี้และโค้ดบน `main` เป็นหลัก

**เว็บจริง:** https://hoon-klai-tua.vercel.app (merge เข้า `main` = ขึ้นเว็บจริง กรรมการตรวจจากเว็บนี้)

## ระบบที่ใช้จริง (Implemented)

| ส่วน | รายละเอียด | ไฟล์หลัก |
| --- | --- | --- |
| 5 บริษัท | CPALL (7-Eleven), ADVANC (AIS), BJC (Big C), OSP (M-150), MINT (Swensen's) การ์ดอนุมัติโดยทีม PerfectFamily ฝึกคิด/Evolution/ข่าวล่าสุดยังเฉพาะ CPALL | `poc/companies.py`, `poc/data/cards/` |
| เส้นทางผู้ใช้ | Welcome 2 คำถาม (ข้ามได้) → ค้นแบรนด์ → การ์ดบริษัท → ถาม AI / ฝึกคิด / บทเรียน / งบซื้อหุ้น / เปิดบัญชี Trinity ระดับความรู้กำหนดความซับซ้อน เป้าหมายกำหนดขั้นต่อไป ข้อมูลทุกส่วนยังเปิดดูได้ | `poc/web/app.js`, `poc/web/profile.js`, `poc/web/ui/home.js` |
| ถาม AI (RAG) | ค้นผสม BM25 + embedding จากฐานความรู้ JSON ตอบพร้อมเลขหน้า ตรวจรหัสอ้างอิง ตัดชื่อบริษัท/แบรนด์ออกจากคำค้นและให้น้ำหนักไฮไลต์ (#40) เติมปีไทยให้ช่วงเวลาแบบ 3Q/26 ก่อนส่งให้ AI (#43) | `poc/qa.py`, `poc/retrieve.py`, `poc/gemini.py` |
| มุมมองนักวิเคราะห์ Trinity | คำแนะนำ/ราคาเป้าหมาย + เหตุผลและความเสี่ยงที่ยกจากบทวิเคราะห์ (#42) แสดงบนการ์ดและ **AI, LINE, MCP ตอบได้** ครบ 5 บริษัท จากไฟล์เดียว พร้อมวันที่ หน้า ลิงก์ PDF และคำเตือน (SiT อนุมัติ 13 ธ.ค.) | `poc/data/analyst_view.json` |
| คำถาม "ฉันควรซื้อไหม" | ปฏิเสธพร้อมเหตุผล แล้วแสดงมุมมอง Trinity ให้ใช้ตัดสินใจเอง (#41) | `poc/qa.py` (`refusal`, `PERSONAL_ADVICE`) |
| เพิ่มเอกสาร | คำสั่งเดียว `python3 -m poc.add_doc` ดึง PDF → สร้างชิ้น → embed → รายงานคุณภาพ (#43) ตัวอย่างแรก: OSP Opportunity Day 3Q26 (66 ชิ้น) | `poc/add_doc.py`, [ADD_DOC.md](ADD_DOC.md) |
| สัดส่วนรายได้บริษัทแม่ (#54) | รายได้แยกตามกลุ่มธุรกิจ ครบ 5 บริษัท จากหัวข้อ 1.2.1 ของ One Report 2568 พร้อมเลขหน้า ส่งออกทาง `/api/card` ช่อง `revenue_mix` แสดงเป็นกล่อง "มีธุรกิจกี่กลุ่ม" ต้นส่วนธุรกิจของหน้าบริษัท เทสต์บังคับให้ทุกตัวเลขและชื่อแบรนด์อยู่ในหน้าที่อ้าง | `poc/data/revenue_mix.json`, `tests/test_revenue_mix.py` |
| ⓘ ข้างคำศัพท์ (#56) | หน้าบริษัทใส่ ⓘ ที่คำศัพท์ครั้งแรกของแต่ละส่วน แตะแล้วเห็นความหมายสั้น ๆ + ลิงก์บทเรียน (16 คำ, ร่างรอทีมตรวจ) | `poc/data/glossary.json`, `withTerms` ใน `poc/web/app.js` |
| ระดับผู้ใช้ 3 แบบ (#58) | persona เริ่มจากศูนย์ / พอรู้พื้นฐาน / อ่านงบเองได้ แบบทดสอบวัดระดับ 5 ข้อใน Welcome (ข้ามได้ ไม่ส่งคะแนน) ปุ่มเปลี่ยนระดับที่หน้าบริษัทวาดหน้าใหม่ตามระดับ โจทย์ฝึกคิดและแบบทดสอบเรียงตามระดับ | `poc/data/placement.json`, `level` ใน `exercises.json` และ `quiz.json` |
| หัวคำตอบตัวหนา + กล่องภาพรวม (#55, #57) | คำตอบ AI ขึ้นต้นด้วยประโยคสรุปตัวหนา (ช่อง `headline` แยกจาก `detail`; LINE/MCP ยังอ่าน `message` ที่รวมสองส่วน) ตามด้วยรายละเอียดและที่มา หน้าบริษัทมีกล่องภาพรวมบริษัทแม่ต้นหน้า | `poc/gemini.py`, `poc/qa.py`, `tests/test_answer_headline.py` |
| แก้ QA มือถือ (#60) | แก้เลขขัดกันบนการ์ด ข้อความ null ลิงก์หน้า PDF แถบสัดส่วน เลย์เอาต์ถาม AI เฉลยแบบทดสอบวัดระดับไม่อยู่ข้อแรกทุกข้อ และกฎ "กำไรกลุ่มธุรกิจไม่ใช่กำไรทั้งบริษัท" ใน prompt (#60); ข้อความ Big C "กี่สาขา" ไม่รวมจำนวนสาขาต่างรูปแบบเอง (#62) | `poc/qa.py`, `poc/gemini.py`, `poc/web/app.js` |
| ปรับถ้อยคำ (#59) | ตัดประกาศซ้ำและคำฟุ่มเฟือยในข้อความหน้าเว็บ | `poc/data/*.json`, `poc/web/` |
| ข้อความภาษาง่าย | ร่างโดย AI ติดป้าย "รอทีมตรวจ" จนกว่าทีมรับรอง | `poc/data/card_plain.json` |
| ข่าวแจ้งตลาดฯ | ดึงจากเว็บ CP ALL อัตโนมัติ ทุก 6 ชั่วโมง | `poc/news.py` |
| ช่องทางอื่น | LINE OA (webhook + Rich Menu 6 ปุ่ม SiT สร้างแล้ว 14 ธ.ค.), MCP endpoint `/api/mcp` | `poc/line.py`, `poc/mcp_server.py` |
| ใช้ผ่าน Gateway | Ask AI ใช้ Vercel AI Gateway (embedding + คำตอบ) มี fallback และจำกัดอัตราต่อเครือข่ายและต่อ session | `poc/gemini.py`, `poc/ratelimit.py` |
| คลังความรู้ใน Supabase (B7) | ตาราง เอกสาร/เวอร์ชัน/ชิ้นข้อความ + pgvector, `poc.kb_store sync/check/history/rollback`, `poc.add_doc` ส่งเข้าฐานข้อมูลเอง, เว็บอ่านจากฐานข้อมูลเมื่อ `HOON_KB_SOURCE=db` และกลับไปใช้ไฟล์ JSON เองถ้าฐานข้อมูลไม่พร้อม **เปิดบนเว็บจริงแล้ว 14 ธ.ค. 15:34** (PR #49; ปิดด้วยการลบ `HOON_KB_SOURCE` แล้ว Redeploy) | `poc/kb_store.py`, `docs/supabase_kb.sql`, [KB_DATABASE.md](KB_DATABASE.md) |
| บันทึกการใช้งาน | Supabase ตาราง `events` ไม่เก็บข้อความคำถามหรือ IP หน้า `#/stats` | `poc/events.py`, `docs/supabase.sql` |
| ตัวอย่างกดได้ | หน้า `#/demo/*` ข้อมูลสมมติ ติดป้าย "ตัวอย่าง" ชัด | `poc/web/demo.js` |

ทดสอบ: `python3 -B -m unittest discover -s tests -t .` (363 ข้อ ณ 14 ธ.ค. หลัง PR #62) และ GitHub Actions `tests.yml` รันทุก PR วัดคำตอบ AI 54 ข้อ: `python3 -m poc.evaluate --all` วิธีทั้งหมดอยู่ใน [TESTING.md](TESTING.md) ผลอยู่ใน [RAG_EVAL.md](RAG_EVAL.md)

## กติกาที่ใช้อยู่

- ทำงานบน branch → push → ตรวจบน Vercel Preview → merge เข้า `main` เมื่อ SiT ยืนยันเท่านั้น
- คีย์ทุกตัวอยู่ใน Vercel Environment Variables หรือ Terminal เท่านั้น ห้าม commit ห้ามส่งในแชต
- คำถามขอคำแนะนำส่วนบุคคลถูกปฏิเสธพร้อมเหตุผล แล้วแสดงมุมมอง Trinity มุมมองนักวิเคราะห์ตอบได้เมื่อมีวันที่ หน้า และคำเตือน
- ข้อมูลที่ผู้ใช้พิมพ์ (คำตอบฝึกคิด โปรไฟล์) อยู่ในเบราว์เซอร์เท่านั้น ไม่ส่งขึ้นเซิร์ฟเวอร์
- เพิ่มเอกสาร PDF: `python3 -m poc.add_doc` ตาม [ADD_DOC.md](ADD_DOC.md) · เพิ่มข้อความยกคำต่อคำ: แก้ `poc/data/*.json` → `python3 -m poc.build_kb` → `python3 -m poc.embed` (ต้องมีคีย์)
- เปลี่ยนมุมมองนักวิเคราะห์: แก้ `poc/data/analyst_view.json` ไฟล์เดียว

## งานค้างและข้อจำกัด

**รอทีมตรวจ**
- ประโยคภาษาง่ายใน `card_plain.json` ทุกบริษัท
- คำอธิบายศัพท์ใน `glossary.json` และคำถามวัดระดับ/persona ใน `placement.json`
- ชื่อเรียกง่าย ๆ ของกลุ่มธุรกิจใน `revenue_mix.json` (ร่างรอทีมตรวจ: `placement.json`, `glossary.json`, `revenue_mix.json` ทั้งสามไฟล์ยังไม่ผ่านการรับรองจากทีม) (ตัวเลขยกจากรายงาน แต่ป้าย label เขียนใหม่)
- เฉลยโจทย์ฝึกคิด และหน้า Evolution เทียบกับ PDF Trinity
- ข้อมูลที่ Claude ถอดจากภาพหน้าจอ: บทวิเคราะห์ Trinity 14 ส.ค./17 พ.ย. 2569 และ MD&A 3Q26 ของ CPALL
- ตัวเลขการ์ด 4 บริษัทที่เพิ่มทีหลังเทียบกับ One Report (BJC: แก้แล้ว 14 ธ.ค. กำไรสุทธิทั้งบริษัท 4,011 ล้านบาท จากงบการเงินรวมหน้า 138 ส่วน 2,809 คือกำไรเฉพาะกลุ่มค้าปลีก Big C)
- ตัวหนังสือที่ดึงอัตโนมัติจาก PDF One Report อาจเพี้ยนบางจุด (เช่น ADVANC หน้า 44, MINT หน้า 123)
- ลิขสิทธิ์โลโก้แบรนด์และสิทธิ์ใช้บทวิเคราะห์ Trinity กับผู้จัด

**ยังไม่ได้ทำ / ยังไม่ได้วัด**
- **สถานะ eval 54 ข้อ (ตรงตามหลักฐาน):** 54/54 บนเว็บจริงเมื่อ 14 ธ.ค. **ก่อน PR #54–#60** (รอบ 53/54 แล้วแก้ BJC ใน #47 และ 3 ข้อที่ติดโควตาผ่านครบ) หลังจากนั้นมีแค่การตรวจบางส่วน: Preview หลัง #61 ได้ 52/54 และข้อ Big C "กี่สาขา" แก้ใน #62 แต่ **ยังไม่ได้รันชุดเต็ม 54 ข้อซ้ำหลัง #62** ต้องรันบนเว็บจริงหลังโควตา Ask AI รีเซ็ต 07:00 น. 15 ธ.ค. (Preview อยู่หลัง Vercel Authentication จึงรัน `poc.evaluate` จาก Terminal ได้แค่กับเว็บจริง หรือยิง `/api/ask` ผ่าน Chrome ที่ล็อกอินไว้) ดู [RAG_EVAL.md](RAG_EVAL.md)
- Retrieval benchmark (#61): ชุด source label + `python3 -m poc.retrieval_benchmark` เทียบ keyword / hybrid / RRF ผลยังไม่เปลี่ยน Production retrieval
- MINT: ตรวจ extracted text ของ One Report หน้า 12, 24, 143 แล้วพบว่า 9,700 ล้านบาทคือกำไรสุทธิหลัก/จากการดำเนินงาน (ไม่รวมรายการครั้งเดียว) ส่วน 9,009 ล้านบาทคือกำไรสุทธิตามที่รายงาน; ปรับ eval source label, prompt และ judge แล้ว Preview spot check 1 คำถามเวลา 20:43 ตอบแยกสองฐานและลิงก์หน้า PDF 13/143 ถูกต้อง แต่ยังไม่ใช่ eval ครบชุดหรือการทบทวนอิสระ ดู [RAG_EVAL.md](RAG_EVAL.md)
- รัน Hybrid/RRF ซ้ำหลังปรับ MINT source label เมื่อ 20:32 น.; ผลยังเท่าเดิม (Hit@6/10 = 100% ทั้งคู่, MRR Hybrid 0.867 / RRF 0.900) จึงยังไม่เปลี่ยน Production retrieval
- ทดสอบกับผู้ใช้จริง (ชุดทดสอบร่างไว้แล้ว) ยังไม่มีผลว่าผู้ใช้เข้าใจดีขึ้น
- UAT Backlog ด้านฟังก์ชันและเทคนิค (P0–P3, UAT-01 Policy Review) พักไว้
- ชุด 54 ข้อบน Preview ของ B7: 51/51 ที่ถามได้ผ่าน อีก 3 ข้อ (MINT รายได้รวม, ADVANC 2 ข้อ) ที่เคยติดโควตา ถามบน Production แล้ว 14 ธ.ค. 19:30 ผ่านครบ รวม 54/54 และยืนยัน `kbSource: database` บนเว็บจริง
- เก็บ PDF ต้นฉบับใน Supabase Storage: **Implemented (14 ธ.ค. #51)** `poc/pdf_store.py` + `docs/supabase_pdfs.sql` + add_doc อัปโหลดเอง; อัปโหลด PDF เดิมครบ 15 ไฟล์ของ 5 บริษัทแล้วกับ Storage จริง ดู [KB_DATABASE.md](KB_DATABASE.md)
- B4 เช็กลิสต์ตัวเลข: **ตัดออก** (SiT 14 ธ.ค.) ไม่ต้องทำ
- คำถามบางข้อได้ `insufficient_evidence` ทั้งที่มีข้อมูล แก้ด้วยการเพิ่มข้อความยกคำต่อคำใน `company_highlights*.json` (B2, 14 ธ.ค.: ค้นคำตัดชื่อบริษัท/แบรนด์หลัก, ไฮไลต์ได้น้ำหนัก x1.5, "ปีที่แล้ว" = 2568; ชุดคำถาม 13 ข้อของ 4 บริษัทอยู่ใน `poc/evaluate.py` `MULTI_CASES` และเทสต์ `test_other_companies_find_their_source_near_the_top`)
- โควตาถาม AI 120 ครั้ง/วัน/เครือข่าย ใช้ร่วม Preview กับ Production

## แผนที่เอกสาร

| ไฟล์ | ใช้ทำอะไร |
| --- | --- |
| [../README.md](../README.md) | ภาพรวม สถาปัตยกรรม (diagram) และวิธีรันตั้งแต่ศูนย์ |
| [../.env.example](../.env.example) | ชื่อค่าตั้งทุกตัวที่ระบบอ่าน (ไม่มีค่าจริง) |
| [../AGENTS.md](../AGENTS.md) | กติกาสำหรับคนและ AI ที่ทำงานใน Repo |
| [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md), [JUDGES_FEEDBACK.md](JUDGES_FEEDBACK.md) | ที่มาโครงการ และสิ่งที่กรรมการต้องการ |
| [TESTING.md](TESTING.md) | วิธีรันเทสต์และชุดวัดผล AI |
| [RAG_EVAL.md](RAG_EVAL.md) | ผลวัดคำตอบ AI ทุกรอบ |
| [UAT03_EVIDENCE_LEDGER.md](UAT03_EVIDENCE_LEDGER.md) | รายการหลักฐานต่อข้อมูลในการ์ด |
| [ADD_DOC.md](ADD_DOC.md) | วิธีเพิ่มเอกสาร PDF ด้วย `poc.add_doc` |
| [supabase.sql](supabase.sql) | ตาราง events และโควตาใน Supabase |
| [KB_DATABASE.md](KB_DATABASE.md), [supabase_kb.sql](supabase_kb.sql) | คลังความรู้ใน Supabase pgvector: วิธีเปิดใช้ ย้อนเวอร์ชัน |
| [superpowers/plans/2026-12-13-backend-frontend-plan.md](superpowers/plans/2026-12-13-backend-frontend-plan.md) | แผนงาน B1–B7 พร้อมสถานะล่าสุด (แผนอื่นที่ทำเสร็จแล้วอยู่ใน [archive/plans/](archive/plans/)) |
| [archive/](archive/) | ประวัติ ไม่ใช่ระบบปัจจุบัน |
