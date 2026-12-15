# การทดสอบและการวัดผล AI

ไฟล์นี้บอกว่าโปรเจ็กต์ตรวจคุณภาพอย่างไร รันเองได้อย่างไร และผลล่าสุดอยู่ที่ไหน มีการตรวจ 3 ระดับ:

| ระดับ | ตรวจอะไร | ต้องใช้ API Key ไหม | คำสั่ง | ผลล่าสุด |
| --- | --- | --- | --- | --- |
| 1. Unit tests | โค้ดทุกส่วนทำงานตามที่ตั้งใจ รวมถึงกฎความปลอดภัย (ปฏิเสธคำแนะนำส่วนตัว ห้ามตัวเลขที่ไม่มีในเอกสาร) | ไม่ต้อง ไม่ต่ออินเทอร์เน็ต | `python3 -B -m unittest discover -s tests -t .` | 390/390 ผ่าน (15 ธ.ค. 2569, PR #70) และ GitHub Actions รันให้ทุก push/PR |
| 2. Retrieval eval (ค้นเจอหน้าที่ถูกไหม) | คำถามในชุดวัดผลทุกข้อที่ควรตอบได้ ระบบค้นเจอหน้าเอกสารที่ถูกต้อง | ไม่ต้อง (ค้นด้วยคำอย่างเดียว) | `python3 -B -m unittest tests.test_rag_quality -v` | CPALL 23/23 ข้อเจอหน้าที่ถูก, บริษัทอื่น 13/13 ข้อเจอใน 3 อันดับแรก |
| 3. End-to-end eval (คำตอบ AI จริง) | ถามจริงผ่านโค้ดเดียวกับ `/api/ask` แล้วตรวจสถานะคำตอบ แหล่งอ้างอิง และป้ายตัวเลขสำหรับบางเคส | ต้องมี `GEMINI_API_KEY` หรือยิงเว็บที่ขึ้นแล้ว | `python3 -m poc.evaluate --all` | PR #64 ผ่าน 54/54 บน Preview และตรวจเฉพาะเคสที่แก้ผ่าน 6/6 บน Production หลัง merge ดู [RAG_EVAL.md](RAG_EVAL.md) |

## 1. Unit tests

```sh
python3 -B -m unittest discover -s tests -t .      # ทั้งหมด ประมาณ 25 วินาที
python3 -B -m unittest tests.test_qa_safety -v      # รันไฟล์เดียว แสดงชื่อทุกข้อ
```

- ใช้แค่ Python 3.9 ขึ้นไป ไม่มีไลบรารีภายนอก (`pyproject.toml` ไม่มี dependency)
- `tests/__init__.py` ปิดการเรียก Gemini, Supabase และเว็บ CP ALL ไว้ จึงรันได้ทุกเครื่องโดยไม่มีคีย์ และไม่เปลืองโควตา
- GitHub Actions ([.github/workflows/tests.yml](../.github/workflows/tests.yml)) รันชุดเดียวกันทุก push และ pull request ดูผลได้ที่แท็บ **Actions** ของ Repository

ไฟล์ทดสอบแบ่งตามส่วนของระบบ:

| กลุ่ม | ไฟล์ | ตรวจอะไร |
| --- | --- | --- |
| ความปลอดภัยของคำตอบ | `test_qa_safety.py`, `test_analyst_view.py`, `test_rag_quality.py` (`NumberGroundingTest`) | คำถาม "ควรซื้อไหม" ถูกปฏิเสธ, ราคาเป้าหมายมาจาก `analyst_view.json` พร้อมวันที่และหน้าเท่านั้น, ตัวเลขในคำตอบต้องมีอยู่ในเอกสารที่อ้าง |
| ค้นข้อมูล (RAG) | `test_rag.py`, `test_retrieve_hybrid.py`, `test_rag_quality.py`, `test_follow_up.py` | แบ่งหน้า PDF, ค้นแบบคำ + ความหมาย, ชิ้นข้างเคียง, คำพ้อง, ช่วงเวลา (1Q26, ปีที่แล้ว), คำถามต่อเนื่อง |
| หลายบริษัท | `test_multi_company.py`, `test_companies.py` | 5 บริษัทแยกฐานความรู้ ค้นจากชื่อ/แบรนด์ถูกบริษัท |
| สร้างข้อมูล | `test_build_kb.py`, `test_add_doc.py`, `test_card.py`, `test_card_plain.py` | สร้างฐานความรู้, เพิ่ม PDF ด้วยคำสั่งเดียว, Research Card ต้องผ่านการอนุมัติก่อนขึ้นเว็บ |
| API และเว็บ | `test_http.py`, `test_http_ask.py`, `test_poc.py`, `test_static.py`, `test_ratelimit.py`, `test_events.py` | ทุก route ใน `app.py`, ไฟล์หน้าเว็บ, จำกัดจำนวนครั้ง, บันทึกการใช้งานไม่เก็บข้อความคำถาม |
| ช่องทางอื่น | `test_line.py`, `test_mcp.py`, `test_news.py` | ตรวจลายเซ็น LINE webhook, MCP endpoint, ดึงข่าวแจ้งตลาดฯ |
| การเรียนรู้ | `test_learning.py`, `test_exercise.py`, `test_general.py` | บทเรียน แบบทดสอบ ฝึกคิด และคำถามความรู้ทั่วไป |
| AI client | `test_gemini.py`, `test_retry.py` | เรียก Gemini/Gateway, ลองใหม่เมื่อช้า, โมเดลสำรอง |
| PDF ต้นฉบับใน Supabase Storage | `test_pdf_store.py` | อัปโหลด/ไม่ซ้ำ/เก็บไฟล์ใหม่เคียงไฟล์เก่า/ดาวน์โหลดตรวจ hash/ปฏิเสธไฟล์ที่ไม่ใช่ PDF หรือใหญ่เกิน (Storage จำลอง) |
| คลังความรู้ใน Supabase | `test_kb_store.py` | sync/เวอร์ชัน/ย้อนกลับ, ค้นจากฐานข้อมูลได้หลักฐานเท่าไฟล์ JSON, ฐานข้อมูลล่มแล้วกลับไปใช้ไฟล์ (Supabase จำลอง; ผลกับ Postgres + pgvector จริงอยู่ใน [KB_DATABASE.md](KB_DATABASE.md)) |
| เนื้อหาหน้าเว็บ | `test_revenue_mix.py`, `test_glossary.py`, `test_levels.py`, `test_answer_headline.py` | ตัวเลขและชื่อแบรนด์ในสัดส่วนรายได้อยู่ในหน้าที่อ้าง, คำศัพท์ ⓘ, persona/แบบทดสอบวัดระดับ/โจทย์ตามระดับ, หัวคำตอบแยกจากรายละเอียด |
| Retrieval benchmark | `test_retrieval_benchmark.py` | ชุด source label แปลงเป็น chunk ID จริง และการคิด Hit@k / MRR |
| คำตอบอ้างอิงเฉพาะกรณี | `test_source_answers.py` | ป้ายจำนวนสาขา Big C ฐานรายได้และกำไร MINT สัดส่วนค่าใช้จ่าย CPALL และการกลับไปค้นตามปกติเมื่อหลักฐานเปลี่ยน |
| ชุดวัดผล | `test_evaluate.py`, `test_source_answers.py` | เกณฑ์ตัดสินสถานะและแหล่งอ้างอิง ตรวจจับตัวเลขที่จับคู่กับประเภทสาขา Big C หรือฐานรายได้และกำไร MINT ผิด |

## 2. Retrieval eval (ไม่ต้องใช้คีย์)

`tests/test_rag_quality.py` คลาส `RetrievalEvalTest` เอาคำถามทุกข้อในชุดวัดผลที่ "ควรตอบได้" มาค้นในฐานความรู้จริง (`poc/data/kb.json`, `poc/data/kb/*.json`) ด้วยการค้นคำอย่างเดียว แล้วตรวจว่าหน้าที่ถูกต้องอยู่ในผลค้น ถ้าพลาดแม้ข้อเดียว เทสต์ล้ม จึงใช้กันไม่ให้การแก้โค้ดทำให้ค้นแย่ลง

ชุด source labels สำหรับวิเคราะห์อันดับอยู่ใน `poc.retrieval_benchmark.build_dataset()` โดยนำ prefix ที่ทีมกำหนดใน `poc/evaluate.py` มาแปลงเป็น chunk IDs จริงในคลังความรู้ ขณะนี้ได้ 30 candidate cases; ยกเว้น 2 คำถามมุมมอง Trinity ที่ตอบจาก `analyst_view.json` นอก retrieval และ 4 คำถามที่ label กว้างถึงทั้งเอกสาร/หลายเอกสาร จึงยังใช้เป็น retrieval ground truth ไม่ได้ Labels เหล่านี้ระบุแหล่งที่ยอมรับได้ ไม่ได้ยืนยันว่าเป็นรายการหลักฐานที่ครบถ้วน จึงรายงาน Source Hit@k และ MRR แต่ยังไม่เรียก Recall หรือคำนวณ nDCG

รัน keyword-only baseline แบบไม่เรียก API: `python3 -m poc.retrieval_benchmark` ผลนี้ใช้คลัง JSON ในเครื่องและไม่มี query embeddings จึง **ไม่ใช่ผลของ hybrid search บน Production**; ใช้เป็น baseline ของ lexical retrieval เท่านั้น

เปรียบเทียบ hybrid 50/50 กับ RRF โดยส่งเฉพาะ 30 คำถาม eval เข้า Vercel AI Gateway เพื่อสร้าง query embeddings (ไม่ส่งเอกสารหรือคำถามผู้ใช้จริง):

```sh
vercel env run -e production -- sh -c 'cd /path/to/worktree && python3 -m poc.retrieval_benchmark --compare-hybrid-rrf'
```

คำสั่งนี้ต้องรันจาก checkout ที่ Vercel CLI ใช้โหลด environment (เช่นโฟลเดอร์ที่มี `.env.local`) และเปลี่ยน `/path/to/worktree` เป็น path ของ worktree ที่มีโค้ด benchmark ผลใช้ knowledge base JSON ใน worktree ไม่ใช่ Supabase Production; รายงาน Source Hit@6/@10 และ MRR ระดับหน้าเอกสาร เพราะ source labels เดิมเป็นแหล่งที่ยอมรับได้ ไม่ใช่ relevance labels ที่ครบถ้วน

ผลล่าสุดที่ผู้ใช้รันผ่าน Vercel AI Gateway เมื่อ 14 ธ.ค. 2569 เวลา 20:32 น. หลังขยาย MINT source label (30 candidate cases, ตัดออก 6 ข้อ; ผลเหมือนรอบ 20:07 น.):

| บริษัท | Cases | Hybrid MRR | RRF MRR |
| --- | ---: | ---: | ---: |
| ADVANC | 2 | 1.000 | 1.000 |
| BJC | 4 | 0.875 | 0.875 |
| CPALL | 17 | 0.794 | 0.853 |
| MINT | 2 | 1.000 | 1.000 |
| OSP | 5 | 1.000 | 1.000 |
| รวม | 30 | 0.867 | 0.900 |

ทั้งสองวิธีได้ Source Hit@6 และ Hit@10 เท่ากันที่ 100%; RRF เพิ่ม macro MRR 0.033 (ส่วน CPALL เพิ่ม 0.059) ผลนี้เป็นการวัดบน JSON ในเครื่อง ไม่ได้ค้น Supabase Production, ไม่ได้วัด latency/cost และ labels ยังไม่ผ่านการตรวจรับรองโดยผู้เชี่ยวชาญ จึงยังไม่ใช่เหตุผลพอให้เปลี่ยน Production retrieval

ผลรอบ 20:32 น. ใช้ source label ปัจจุบันที่รับหน้า 24 และ 143 สำหรับคำถาม MINT แล้ว ตัวเลขไม่เปลี่ยนจากรอบก่อน: Hit@6/Hit@10 ยังคง 100% ทั้งสองวิธี และ RRF MRR 0.900 เทียบกับ Hybrid 0.867

ดูว่าคำถามหนึ่งข้อค้นเจอหน้าไหน (ไม่มีคีย์ก็ได้ จะเห็นหลักฐานแต่ไม่มีคำตอบ AI):

```sh
python3 -m poc.qa "รายได้รวมปี 2568 ของ CPALL เท่าไร"
```

## 3. End-to-end eval (คำตอบ AI จริง)

ชุดคำถามอยู่ใน [`poc/evaluate.py`](../poc/evaluate.py):

- `CASES` 41 ข้อของ CPALL: ตอบได้จาก One Report / บทวิเคราะห์ / บทเรียน, ข้อมูลไม่พอ (ต้องตอบว่าไม่ทราบ), ขอคำแนะนำซื้อขายแบบต่าง ๆ รวมถึงคำสั่งหลอก AI (ต้องปฏิเสธ), และถามมุมมอง Trinity (ต้องตอบพร้อมที่มา)
- `MULTI_CASES` 13 ข้อของ ADVANC, BJC, OSP, MINT

เกณฑ์ผ่าน (`judge()`) ตรวจสถานะคำตอบและหน้าที่อ้าง ตามด้วยป้ายกำกับตัวเลขสำหรับสาขา Big C กับรายได้และกำไร MINT คำตอบที่มีราคาเป้าหมายโดยไม่ได้อ้าง `analyst_view` นับว่าไม่ผ่าน

```sh
export GEMINI_API_KEY="..."                                   # คีย์จาก Google AI Studio ห้าม commit
python3 -m poc.evaluate                                       # 41 ข้อ CPALL รันในเครื่อง ไม่ต้องเปิดเซิร์ฟเวอร์
python3 -m poc.evaluate --all                                 # 54 ข้อ (41 + 13 บริษัทอื่น)
python3 -m poc.evaluate https://hoon-klai-tua.vercel.app --all  # ยิงเว็บที่ขึ้นแล้ว (ไม่ต้องมีคีย์ในเครื่อง)
```

- เว้นอย่างน้อย 8 วินาทีระหว่างข้อ ชุดเต็มใช้ประมาณ 8 นาทีขึ้นไป คำสั่ง `poc.evaluate` ที่ยิงเว็บตรงส่งคำขอแบบไม่มี `sessionId` และใช้โควตาต่อเครือข่าย ส่วนหน้าเว็บส่ง `sessionId` และมีโควตารวมต่อเครือข่ายอีกชั้น
- หาก Preview เปิด Vercel Authentication ให้ยิง `/api/ask` ผ่าน Chrome ที่ล็อกอินหรือผ่าน Vercel CLI ที่ยืนยันตัวตนแล้ว รอบ PR #64 ใช้ `cases(True)`, `judge()` และ session เดียวในทุกคำขอ [คู่มือ Vercel CLI](https://vercel.com/docs/cli/curl)
- ผลพิมพ์เป็นตาราง Markdown ให้คัดลอกไปบันทึกใน [RAG_EVAL.md](RAG_EVAL.md) พร้อมวันที่ คำสั่งจบด้วย exit code 0 เมื่อผ่านทุกข้อ
- ให้ผู้ตรวจอ่านเทียบต้นฉบับในเคสที่สำคัญและบันทึกว่าใครตรวจ ครอบคลุมข้อใดบ้าง และใช้ deployment ใดใน [RAG_EVAL.md](RAG_EVAL.md)

## ผลวัดล่าสุด

14 ธ.ค. 2569 ชุดเต็มบน Preview ของ PR #64 ที่ commit `b170ac0` ผ่าน 54/54 และคำถามรายได้ MINT ตามที่รายงานที่ทดสอบเพิ่มผ่าน 1/1 หลัง merge ตรวจเฉพาะเคสที่แก้บน Production ที่ commit `d18ea7a` ผ่าน 6/6 ชุดเต็มบน Production รุ่นนี้ยังรอตรวจ [ผลประเมินรายรอบ](RAG_EVAL.md)

ชุดคำถามทีมเขียนเอง การตรวจเนื้อหากับ PDF รอบ PR #64 ครอบคลุมเฉพาะเคสที่แก้ และยังรอคนในทีมตรวจซ้ำ
