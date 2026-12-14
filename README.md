# หุ้นใกล้ตัว (Hoon Klai Tua)

**ผู้ช่วยศึกษาหุ้นจากแบรนด์ใกล้ตัว ที่ตอบพร้อมเลขหน้าเอกสาร และไม่บอกให้ซื้อหรือขาย**
ทีม PerfectFamily · Future Finance Innovation Hackathon 2026 โดย Trinity Securities

| | |
| --- | --- |
| เว็บที่ใช้งานได้จริง | https://hoon-klai-tua.vercel.app |
| สถานะงานล่าสุด | [docs/HANDOFF.md](docs/HANDOFF.md) |
| การทดสอบและผลวัด AI | [docs/TESTING.md](docs/TESTING.md) · [docs/RAG_EVAL.md](docs/RAG_EVAL.md) |
| วิธีรันบนเครื่อง | [ด้านล่าง](#รันบนเครื่องตั้งแต่ศูนย์) (ใช้แค่ Python ไม่ต้องติดตั้งไลบรารี) |

ผู้ใช้เริ่มจากแบรนด์ที่รู้จัก (7-Eleven, AIS, Big C, M-150, Swensen's) แล้วไปยังบริษัทจดทะเบียน 5 บริษัท (CPALL, ADVANC, BJC, OSP, MINT) อ่าน Research Card ที่แยกผลจริงจากประมาณการ ถาม AI ที่ตอบจาก One Report และบทวิเคราะห์ Trinity พร้อมลิงก์ไปหน้าเอกสาร ฝึกคิดเทียบกับเหตุผลนักวิเคราะห์ แล้วเลือกขั้นต่อไปเอง เช่น ดูงบซื้อหุ้นหรือบริการของ Trinity ช่องทางเดียวกันนี้ใช้ได้ทาง LINE OA และ MCP (ให้ AI ตัวอื่นเรียกใช้)

## สารบัญ

1. [สถาปัตยกรรม](#สถาปัตยกรรม)
2. [โครงสร้างโฟลเดอร์](#โครงสร้างโฟลเดอร์)
3. [รันบนเครื่องตั้งแต่ศูนย์](#รันบนเครื่องตั้งแต่ศูนย์)
4. [การทดสอบและผลวัด](#การทดสอบและผลวัด)
5. [ขึ้นเว็บบน Vercel](#ขึ้นเว็บบน-vercel)
6. [สถานะของแต่ละส่วน](#สถานะของแต่ละส่วน)
7. [ความปลอดภัย ข้อมูล และกติกาการตอบ](#ความปลอดภัย-ข้อมูล-และกติกาการตอบ)
8. [ที่มาและทิศทางของโครงการ](#ที่มาและทิศทางของโครงการ)

## สถาปัตยกรรม

ระบบเป็นเว็บแอปไฟล์เดียวบน Vercel: หน้าเว็บเป็น HTML/JavaScript ธรรมดา (ไม่มีขั้นตอน build) และหลังบ้านเป็น Python WSGI (`app.py`) ที่ใช้แค่ไลบรารีมาตรฐาน ฐานความรู้ (ชิ้นข้อความ + เลขหน้า + embedding) เก็บใน Supabase Postgres + pgvector พร้อมประวัติเวอร์ชันของเอกสาร และมีไฟล์ JSON ชุดเดียวกันใน Repository เป็นตัวสำรองที่ใช้อัตโนมัติเมื่อฐานข้อมูลไม่พร้อม ทุกคำตอบจึงตรวจย้อนกลับได้ว่ามาจากเอกสารไหน หน้าไหน เวอร์ชันไหน ([docs/KB_DATABASE.md](docs/KB_DATABASE.md))

### ภาพรวมส่วนประกอบ

```mermaid
flowchart LR
  subgraph Users["ผู้ใช้"]
    W["เว็บเบราว์เซอร์<br/>poc/web/"]
    L["LINE OA"]
    M["AI app อื่น<br/>เช่น Claude"]
  end

  subgraph Vercel["Vercel: app.py (Python WSGI)"]
    R["Router + จำกัดจำนวนครั้ง<br/>app.py, poc/ratelimit.py"]
    QA["Research Engine<br/>poc/qa.py + poc/retrieve.py"]
    C["การ์ด บทเรียน ฝึกคิด<br/>poc/card.py, learning.py, exercise.py"]
    LI["poc/line.py"]
    MC["poc/mcp_server.py"]
    N["ข่าวแจ้งตลาดฯ<br/>poc/news.py"]
    EV["poc/events.py"]
  end

  subgraph Data["ข้อมูลใน Repository (poc/data/)"]
    KB[("ไฟล์สำรองฐานความรู้<br/>kb.json, kb/*.json")]
    CARDS[("Research Card ที่ทีมอนุมัติ<br/>cards/*.json")]
    AV[("มุมมองนักวิเคราะห์ Trinity<br/>analyst_view.json")]
    LS[("บทเรียน แบบทดสอบ แบบฝึก<br/>lessons, quiz, exercises.json")]
  end

  subgraph Ext["บริการภายนอก"]
    G["Gemini<br/>ผ่าน Vercel AI Gateway<br/>หรือ Gemini API"]
    S[("Supabase<br/>events + โควตา")]
    KDB[("Supabase pgvector<br/>เอกสาร เวอร์ชัน ชิ้นข้อความ<br/>kb_similarity()")]
    CP["เว็บ IR ของ CP ALL"]
  end

  W -->|"/api/*"| R
  L -->|"POST /api/line"| LI --> QA
  M -->|"POST /api/mcp"| MC --> QA
  R --> QA
  R --> C
  R --> EV --> S
  R -. "นับโควตา" .-> S
  QA -->|"HOON_KB_SOURCE=db"| KDB
  QA -. "ฐานข้อมูลไม่พร้อม" .-> KB
  QA --> AV
  QA --> N --> CP
  QA -->|"embedding คำถาม + เขียนคำตอบ"| G
  C --> CARDS
  C --> LS
```

เว็บ LINE และ MCP ใช้ตัวตอบ (`qa.ask`) ตัวเดียวกัน จึงได้คำตอบ กติกาความปลอดภัย และการอ้างอิงแบบเดียวกันทุกช่องทาง

### ถาม AI หนึ่งคำถามผ่านอะไรบ้าง

```mermaid
flowchart TD
  Q["คำถามจากผู้ใช้"] --> RL{"เกินโควตา?<br/>8/นาที 120/วัน ต่อเครือข่าย"}
  RL -->|"เกิน"| X429["ตอบ 429 ให้รอ"]
  RL -->|"ไม่เกิน"| GEN{"ความรู้ทั่วไป<br/>เช่น EPS คืออะไร?"}
  GEN -->|"ใช่"| GA["ตอบจากบทเรียน general_kb.json<br/>หรือความรู้ทั่วไปของ AI พร้อมป้ายบอก<br/>ไม่มีตัวเลขบริษัท ไม่แนะนำซื้อขาย"]
  GEN -->|"ไม่ใช่"| CO["หาว่าถามบริษัทไหน<br/>จากชื่อ ticker หรือแบรนด์"]
  CO --> AVQ{"ถามคำแนะนำ / ราคาเป้าหมาย<br/>ของ Trinity?"}
  AVQ -->|"ใช่"| AVA["ยกจาก analyst_view.json<br/>วันที่ หน้า คำเตือน<br/>ไม่ผ่าน AI"]
  AVQ -->|"ไม่ใช่"| ADV{"ขอคำแนะนำส่วนตัว<br/>เช่น ฉันควรซื้อไหม?"}
  ADV -->|"ใช่"| REF["ปฏิเสธพร้อมเหตุผล<br/>+ แสดงมุมมอง Trinity ให้ตัดสินใจเอง"]
  ADV -->|"ไม่ใช่"| RET["ค้นแบบผสม<br/>BM25 คำ + embedding ความหมาย<br/>+ ชิ้นข้างเคียง<br/>+ ข่าวล่าสุด สำหรับ CPALL"]
  RET --> LLM["Gemini เขียนคำตอบจากหลักฐานที่ส่งให้เท่านั้น"]
  LLM --> CHK{"ตรวจคำตอบ<br/>รหัสอ้างอิงมีจริง?<br/>ตัวเลขอยู่ในหน้าที่อ้าง?<br/>ไม่มีคำแนะนำซื้อขาย?"}
  CHK -->|"ผ่าน"| ANS["คำตอบ + ลิงก์ไปหน้าเอกสาร"]
  CHK -->|"ไม่ผ่าน"| INS["ตอบว่าข้อมูลไม่พอ<br/>หรือปฏิเสธถ้ามีคำแนะนำซื้อขาย"]
```

โค้ดของลำดับนี้อยู่ใน `qa.ask()` ใน [`poc/qa.py`](poc/qa.py) การค้นอยู่ใน [`poc/retrieve.py`](poc/retrieve.py) และการเรียก AI อยู่ใน [`poc/gemini.py`](poc/gemini.py) (ใช้ AI Gateway ก่อน ถ้าช้าหรือติดโควตาจะสลับไปโมเดลสำรอง)

### ข้อมูลเข้าระบบอย่างไร

```mermaid
flowchart LR
  PDF["PDF สาธารณะ<br/>One Report 2568<br/>คำอธิบายผลการดำเนินงาน<br/>Opportunity Day"] -->|"poc.sources / poc.add_doc"| TXT["ข้อความรายหน้า<br/>docs/sources/"]
  TR["บทวิเคราะห์ Trinity<br/>ถอดความโดยทีม"] --> NOTES["analyst_notes.json<br/>trinity_notes.json"]
  HL["ข้อความยกคำต่อคำ<br/>company_highlights*.json"] --> BUILD
  TXT --> BUILD["poc.build_kb<br/>แบ่งชิ้น + เลขหน้า + วันที่"]
  NOTES --> BUILD
  LES["บทเรียน + บริการ Trinity"] --> BUILD
  BUILD --> KB[("kb.json, kb/*.json")]
  KB -->|"poc.embed<br/>Gemini embedding 768 มิติ"| KB
  KB -->|"poc.kb_store sync<br/>หรือ poc.add_doc"| KDB[("Supabase pgvector<br/>มีเวอร์ชัน ย้อนกลับได้")]
  KB -->|"poc.card draft → คนตรวจ → poc.card approve"| CARD[("cards/*.json")]
```

ทุกชิ้นในฐานความรู้มี `id`, เอกสาร, หน้า PDF, หน้าที่พิมพ์, วันที่ และ URL ดังนั้นคำตอบทุกข้อลิงก์กลับไปหน้าต้นฉบับได้ Research Card ที่ AI ร่างจะไม่ขึ้นเว็บจนกว่าคนในทีมสั่ง `approve`

### แบ่งเป็น 5 ชั้น

| ชั้น | หน้าที่ | ไฟล์หลัก |
| --- | --- | --- |
| 1. รับข้อมูล | ดาวน์โหลด PDF แยกข้อความรายหน้า ดึงข่าวแจ้งตลาดฯ | `poc/sources.py`, `poc/ingest.py`, `poc/add_doc.py`, `poc/news.py` |
| 2. คลังความรู้ | ชิ้นข้อความ + เลขหน้า + embedding ใน Supabase pgvector พร้อมเวอร์ชัน มีไฟล์ JSON สำรอง | `poc/kb_store.py`, `docs/supabase_kb.sql`, `poc/build_kb.py`, `poc/embed.py`, `poc/data/` |
| 3. ค้นและตอบ | ค้นแบบผสม ส่งหลักฐานให้ AI ตรวจคำตอบ | `poc/qa.py`, `poc/retrieve.py`, `poc/gemini.py`, `poc/general.py` |
| 4. ตรวจและอนุมัติ | AI ร่างการ์ด คนอนุมัติ ข้อความภาษาง่ายติดป้ายรอตรวจ | `poc/card.py`, `poc/data/cards/`, `poc/data/card_plain.json` |
| 5. ช่องทางและวัดผล | เว็บ LINE MCP บันทึกการใช้งาน ชุดวัดผล | `app.py`, `poc/web/`, `poc/line.py`, `poc/mcp_server.py`, `poc/events.py`, `poc/evaluate.py` |

แผนพัฒนาแต่ละชั้นไปสู่ระบบที่สมบูรณ์ขึ้น (ชั้น 2 ย้ายไป Supabase pgvector แล้วใน B7) อยู่ใน [docs/superpowers/plans/2026-12-13-backend-frontend-plan.md](docs/superpowers/plans/2026-12-13-backend-frontend-plan.md) หัวข้อ 0.5 และ 4.1

## โครงสร้างโฟลเดอร์

```text
app.py                  จุดเข้าเว็บ (WSGI) รวมทุก /api/* และไฟล์หน้าเว็บ
poc/                    โค้ดหลังบ้านทั้งหมด (ชื่อ poc = Proof of Concept)
  qa.py retrieve.py     ตัวตอบคำถามและการค้น
  gemini.py             เรียก Gemini / Vercel AI Gateway
  build_kb.py embed.py  สร้างฐานความรู้และ embedding
  sources.py ingest.py add_doc.py   ดึง PDF และเพิ่มเอกสาร
  card.py learning.py exercise.py general.py practice_check.py   การ์ดและการเรียนรู้
  line.py line_menu.py mcp_server.py news.py   ช่องทางอื่นและข่าว
  events.py ratelimit.py   บันทึกการใช้งานและโควตา
  evaluate.py           ชุดวัดผลคำตอบ AI 54 ข้อ
  model.py              ตัวเลือกรันโมเดล llama.cpp บนเครื่อง (ใช้เมื่อไม่มีคีย์ Gemini และตั้ง HOON_MODEL_PATH)
  server.py             เปิดเว็บบนเครื่อง
  data/                 ฐานความรู้ การ์ด บทเรียน มุมมองนักวิเคราะห์ (JSON ทั้งหมด)
  web/                  หน้าเว็บ: index.html, app.js, ui/, ฟอนต์, โลโก้แบรนด์, vendor/ (Preact + htm)
tests/                  unit tests 363 ข้อ (ไม่ต้องใช้คีย์หรืออินเทอร์เน็ต)
docs/
  HANDOFF.md            สถานะล่าสุดและงานค้าง (ไฟล์สถานะไฟล์เดียว)
  TESTING.md            วิธีทดสอบและวัดผล
  RAG_EVAL.md           ผลวัดคำตอบ AI ทุกรอบ
  ADD_DOC.md            วิธีเพิ่มเอกสาร PDF
  KB_DATABASE.md        คลังความรู้ใน Supabase pgvector: ออกแบบ วิธีเปิดใช้ ย้อนเวอร์ชัน
  supabase.sql          ตาราง events และโควตาใน Supabase
  supabase_kb.sql       ตารางคลังความรู้ + pgvector ใน Supabase
  sources/              ข้อความรายหน้าที่ดึงจาก PDF (ใช้สร้างฐานความรู้ใหม่ได้)
  superpowers/plans/    แผนงานที่ยังใช้อยู่
  archive/              ประวัติและแผนที่ทำเสร็จแล้ว (ไม่ใช่สถานะปัจจุบัน)
.env.example            ชื่อค่าตั้งทุกตัวที่ระบบอ่าน (ไม่มีค่าจริง)
vercel.json pyproject.toml   ตั้งค่าการขึ้นเว็บบน Vercel
```

## รันบนเครื่องตั้งแต่ศูนย์

ต้องมีแค่ **Python 3.9 ขึ้นไป** และ Git ไม่ต้อง `pip install` อะไร ฐานความรู้และ embedding อยู่ใน Repository แล้ว

**1. ดึงโค้ดและรันเทสต์ (ไม่ต้องมีคีย์)**

```sh
git clone https://github.com/SPACE-SIT1/hoon-klai-tua.git
cd hoon-klai-tua
python3 -B -m unittest discover -s tests -t .    # ควรเห็น "OK" ท้ายผล
```

**2. เปิดเว็บบนเครื่อง**

```sh
HOON_PORT=8123 python3 -m poc.server
```

เปิด http://127.0.0.1:8123 ใน Chrome กด Ctrl+C ใน Terminal เพื่อหยุด หน้าเว็บ Research Card บทเรียน ฝึกคิด และคำถามที่ระบบตอบโดยไม่ใช้ AI (ปฏิเสธคำแนะนำส่วนตัว, ราคาเป้าหมายของ Trinity) ใช้ได้ทันที ส่วนคำถามที่ต้องให้ AI เขียนคำตอบจะได้ "ระบบถามตอบยังไม่พร้อมใช้งาน" จนกว่าจะใส่คีย์ในข้อ 3

ทดลอง API โดยตรงจาก Terminal อีกหน้าต่าง:

```sh
curl "http://127.0.0.1:8123/api/card?company=cpall"
curl -X POST http://127.0.0.1:8123/api/ask -H "Content-Type: application/json" \
     -d '{"companyId":"cpall","question":"ราคาเป้าหมาย CPALL"}'
```

**3. เปิดใช้ถาม AI (ต้องมีคีย์)**

สร้างคีย์ฟรีที่ [Google AI Studio](https://aistudio.google.com/apikey) แล้ว:

```sh
export GEMINI_API_KEY="วางคีย์ตรงนี้"           # อยู่ใน Terminal นี้เท่านั้น ห้าม commit
HOON_PORT=8123 python3 -m poc.server
```

ค่าตั้งอื่นทั้งหมด (Supabase, LINE, โควตา) ดูชื่อได้ใน [.env.example](.env.example) ทุกตัวเป็นตัวเลือก

**4. (ไม่จำเป็น) สร้างฐานความรู้ใหม่เอง**

```sh
python3 -m poc.build_kb                          # สร้าง kb.json และ kb/*.json จาก docs/sources/ และ poc/data/
python3 -m poc.embed                             # เติม embedding เฉพาะชิ้นที่ยังไม่มี (ต้องมีคีย์)
for f in poc/data/kb/*.json; do python3 -m poc.embed $f; done
python3 -m poc.sources                           # ดาวน์โหลด One Report ใหม่จาก poc/data/sources.json (ต้องมีอินเทอร์เน็ต)
python3 -m poc.add_doc osp "https://.../report.pdf" --title "ชื่อเอกสาร" --date 2026-03-01 --dry-run   # เพิ่ม PDF 1 ฉบับ ดู docs/ADD_DOC.md
```

`poc.build_kb` จากไฟล์ใน Repository ได้ผลตรงกับฐานความรู้ที่ commit ไว้ทุกไบต์ (ตรวจ 14 ธ.ค. 2569) จึงพิสูจน์ได้ว่าฐานความรู้สร้างจากเอกสารต้นทางจริง

**คำสั่งอื่นที่ใช้บ่อย**

```sh
python3 -m poc.qa "รายได้รวมปี 2568 เท่าไร"       # ดูว่าระบบหยิบหน้าไหนให้ AI และคำตอบที่ได้
python3 -m poc.card draft cpall                  # AI ร่าง Research Card (ยังไม่ขึ้นเว็บ)
python3 -m poc.card approve cpall --reviewer "ทีม PerfectFamily"
```

## การทดสอบและผลวัด

รายละเอียดทั้งหมดอยู่ใน [docs/TESTING.md](docs/TESTING.md) สรุปสั้น ๆ:

| ตรวจอะไร | คำสั่ง | ผลล่าสุด |
| --- | --- | --- |
| Unit tests ทุกส่วน (ไม่ต้องมีคีย์) | `python3 -B -m unittest discover -s tests -t .` | 363/363 ผ่าน (14 ธ.ค. หลัง PR #62) และ [GitHub Actions](.github/workflows/tests.yml) รันทุก push/PR |
| ค้นเจอหน้าเอกสารที่ถูก (ไม่ต้องมีคีย์) | `python3 -B -m unittest tests.test_rag_quality -v` | CPALL 23/23, บริษัทอื่น 13/13 |
| คำตอบ AI จริง 54 ข้อ | `python3 -m poc.evaluate --all` | 54/54 บนเว็บจริง 14 ธ.ค. 2569 ก่อน PR #54–#60 · หลังนั้นตรวจบางส่วน (Preview 52/54 หลัง #61, แก้ Big C ใน #62) **รันชุดเต็มซ้ำหลัง 07:00 น. 15 ธ.ค.** ([RAG_EVAL.md](docs/RAG_EVAL.md)) |

ผล 54 ข้อ แยกตามตัวชี้วัด: อ้างอิงถูกหน้า 35/35, ปฏิเสธคำแนะนำส่วนตัว 14/14, ตอบว่าข้อมูลไม่พอเมื่อไม่มีข้อมูล 4/4, ราคาเป้าหมายหลุดโดยไม่อ้างบทวิเคราะห์ 0 ข้อ ตัวเลขนี้วัดจากรอบ 54 ข้อก่อน PR #54 ข้อที่เคยไม่ผ่านแก้แล้วใน PR #47 ([รายละเอียด](docs/RAG_EVAL.md))

## ขึ้นเว็บบน Vercel

1. Import Repository นี้ใน Vercel ไม่ต้องตั้ง build command (`vercel.json` บอกให้ใช้ `app.py` และรวมโฟลเดอร์ `poc/`)
2. ใส่ Environment Variables ตามที่ต้องใช้:

| ชื่อ | ใช้ทำอะไร | จำเป็นไหม |
| --- | --- | --- |
| (ไม่ต้องตั้ง) Vercel OIDC | Ask AI บน Vercel เรียก Gemini ผ่าน Vercel AI Gateway อัตโนมัติ | เปิด AI Gateway ในโปรเจ็กต์ Vercel |
| `AI_GATEWAY_API_KEY` | สำรองเมื่อไม่มี OIDC | ไม่จำเป็น |
| `GEMINI_API_KEY` | เรียก Gemini API โดยตรง (ใช้ในเครื่อง) | ไม่จำเป็นบน Vercel |
| `SUPABASE_URL`, `SUPABASE_SERVICE_KEY` | บันทึกการใช้งาน หน้า `#/stats` และโควตาที่นับรวมทุกเครื่อง (รัน `docs/supabase.sql` ก่อน) | ไม่จำเป็น ถ้าไม่มีจะนับโควตาแยกเครื่อง |
| `LINE_CHANNEL_SECRET`, `LINE_CHANNEL_ACCESS_TOKEN`, `LINE_ADD_URL` | LINE OA (ตั้ง Webhook URL เป็น `https://<โดเมน>/api/line`) | เฉพาะเมื่อใช้ LINE |
| `HOON_KB_SOURCE` | `db` = ถาม AI อ่านคลังความรู้จาก Supabase (รัน `docs/supabase_kb.sql` และ `poc.kb_store sync` ก่อน) | ไม่จำเป็น ถ้าไม่ตั้งจะอ่านไฟล์ JSON |
| `HOON_RATE_ASK`, `HOON_RATE_EVENT` | ปรับโควตา (ค่าเริ่มต้นถาม AI 8/นาที 120/วัน) | ไม่จำเป็น |

3. Push branch แล้ว Vercel สร้าง Preview ให้ ตรวจบน Preview ก่อน แล้ว merge เข้า `main` เพื่อขึ้นเว็บจริง (เว็บที่กรรมการใช้) เมื่อทีมยืนยันแล้วเท่านั้น
4. events จาก Preview ติดป้าย `preview` หน้า `#/stats` นับเฉพาะ `production`

## สถานะของแต่ละส่วน

ใช้คำตามกติกาใน [AGENTS.md](AGENTS.md): **Implemented** = มีโค้ดที่ใช้งานได้, **Validated** = มีผลทดสอบจริงบันทึกไว้, **Proposed** = ยังเป็นข้อเสนอ

| ส่วน | สถานะ | หลักฐาน |
| --- | --- | --- |
| ถาม AI จาก One Report + บทวิเคราะห์ พร้อมเลขหน้า 5 บริษัท | **Validated** (รอบเต็มล่าสุดก่อน PR #54–#60; รอรันซ้ำ 15 ธ.ค.) — 54 ข้อบนเว็บจริง 14 ธ.ค. 2569 ผ่าน 54 | `poc/qa.py`, [RAG_EVAL.md](docs/RAG_EVAL.md) |
| มุมมองนักวิเคราะห์ Trinity บนการ์ดและในคำตอบ AI / LINE / MCP | **Implemented** — ยกจากไฟล์เดียว พร้อมวันที่ หน้า คำเตือน | `poc/data/analyst_view.json`, `tests/test_analyst_view.py` |
| ปฏิเสธคำแนะนำส่วนตัว ("ฉันควรซื้อไหม") พร้อมเหตุผล | **Validated** — 14/14 ในชุดวัดผล | `poc/qa.py`, `tests/test_qa_safety.py` |
| Research Card 5 บริษัท (ผลจริงแยกจากประมาณการ) | **Implemented** — AI ร่าง ทีมอนุมัติ 12–13 ธ.ค. 2569 | `poc/data/cards/` |
| ฝึกคิด (Think & Compare), บทเรียน, แบบทดสอบ, Flashcard | **Implemented** — เฉลยเป็นสรุปของทีม ยังไม่ผ่านนักวิเคราะห์ | `poc/exercise.py`, `poc/learning.py` |
| Welcome + เส้นทางตามระดับความรู้และเป้าหมาย | **Implemented** — ข้อมูลอยู่ในเบราว์เซอร์เท่านั้น | `poc/web/profile.js`, `poc/web/ui/home.js` |
| สัดส่วนรายได้บริษัทแม่, ⓘ ศัพท์, หัวคำตอบตัวหนา, 3 ระดับผู้ใช้ + แบบทดสอบวัดระดับ (#54–#58) | **Implemented** — ข้อความร่างรอทีมตรวจ: `revenue_mix.json`, `glossary.json`, `placement.json` | `poc/data/`, `tests/test_revenue_mix.py`, `tests/test_glossary.py`, `tests/test_levels.py`, `tests/test_answer_headline.py` |
| LINE OA + Rich Menu, MCP endpoint | **Implemented** — ใช้ตัวตอบเดียวกับเว็บ | `poc/line.py`, `poc/mcp_server.py` |
| ข่าวแจ้งตลาดฯ CP ALL อัตโนมัติ | **Implemented** — แคช 6 ชั่วโมง | `poc/news.py` |
| เพิ่มเอกสาร PDF ด้วยคำสั่งเดียว | **Implemented** — ตัวอย่าง OSP Opportunity Day 3Q26 | `poc/add_doc.py`, [ADD_DOC.md](docs/ADD_DOC.md) |
| คลังความรู้ใน Supabase pgvector + เวอร์ชัน + ไฟล์สำรอง | **Implemented** — ทดสอบกับ Postgres + pgvector + PostgREST แล้ว 54/54 คำถามได้หลักฐานเท่าไฟล์ และเปิดบนเว็บจริงแล้ว 14 ธ.ค. (Preview ผ่าน 51/51 ที่ถามได้) เก็บ PDF ต้นฉบับ (`poc/pdf_store.py`) **Implemented** อัปโหลดครบ 15 ไฟล์แล้ว | `poc/kb_store.py`, [KB_DATABASE.md](docs/KB_DATABASE.md), `tests/test_kb_store.py` |
| จำกัดจำนวนครั้งและบันทึกการใช้งาน | **Implemented** — ไม่เก็บข้อความคำถามหรือ IP | `poc/ratelimit.py`, `poc/events.py` |
| หน้า `#/demo/*` (เปิดบัญชี แจ้งเตือน พอร์ต ฯลฯ) | **Mockup** — ข้อมูลสมมติ ติดป้าย "ตัวอย่าง" ทุกหน้า | `poc/web/demo.js` |
| ทดสอบกับผู้ใช้จริง | **Proposed** — ยังไม่มีผลวัด | — |

งานค้างและสิ่งที่รอทีมตรวจอยู่ใน [docs/HANDOFF.md](docs/HANDOFF.md)

## ความปลอดภัย ข้อมูล และกติกาการตอบ

- **ไม่มีคีย์ใน Repository:** คีย์ทุกตัวอยู่ใน Vercel Environment Variables หรือ Terminal เท่านั้น `.env` อยู่ใน `.gitignore` ตรวจประวัติ Git ทุก branch แล้ว (14 ธ.ค. 2569) ไม่พบคีย์
- **ไม่บอกให้ซื้อขาย:** คำถามขอคำแนะนำส่วนตัวถูกปฏิเสธก่อนถึง AI มุมมองนักวิเคราะห์ Trinity แสดงได้เฉพาะเมื่อยกจาก `analyst_view.json` พร้อมวันที่ หน้า และคำเตือนความเสี่ยง (ทีมอนุมัติ 13 ธ.ค. 2569)
- **ตอบจากหลักฐานเท่านั้น:** AI เห็นเฉพาะชิ้นเอกสารที่ค้นเจอ คำตอบที่อ้างรหัสที่ไม่มีอยู่ หรือมีตัวเลขที่ไม่อยู่ในหน้าที่อ้าง จะถูกแทนด้วย "ข้อมูลไม่พอ" และคำตอบที่หลุดเป็นคำแนะนำซื้อขายจะถูกเปลี่ยนเป็นการปฏิเสธ
- **ข้อมูลผู้ใช้:** คำตอบฝึกคิด โปรไฟล์ และรายการที่ติดตามอยู่ในเบราว์เซอร์เท่านั้น Supabase เก็บแค่ชนิดเหตุการณ์ (ไม่เก็บข้อความคำถามหรือ IP) และตัวนับโควตาเก็บ IP แบบ hash ที่ย้อนกลับไม่ได้
- **เอกสารต้นทาง:** One Report และเอกสารบริษัทเป็นเอกสารสาธารณะ บทวิเคราะห์ Trinity ใช้เพื่อการแข่งขันนี้ สิทธิ์ใช้ในระบบจริงและโลโก้แบรนด์ยังต้องยืนยันกับผู้จัด

## ที่มาและทิศทางของโครงการ

เป้าหมายทางธุรกิจที่ทีมเลือกสำหรับรอบสองคือ **การหาลูกค้าใหม่ให้ Trinity (Customer Acquisition)** ผ่านเส้นทางที่เริ่มจากการเรียนรู้ ผู้ใช้เลือกขั้นตอนต่อไปเอง การเข้าใจข้อมูลไม่ได้หมายความว่าต้องเปิดบัญชีหรือซื้อขาย

- **กลุ่มหลัก: Active Considerers** — กำลังศึกษาหุ้นไทยรายบริษัท ยังไม่เคยซื้อ
- **กลุ่มรอง: Early Investors** — เริ่มซื้อผ่านผู้ให้บริการอื่น แต่ยังต้องการความช่วยเหลือในการเข้าใจธุรกิจและความเสี่ยง
- **ปัญหาหลัก: Research-to-Decision Gap** — ช่องว่างระหว่างการพบข้อมูลกับการนำมาประเมินธุรกิจและความเสี่ยงด้วยตนเอง
- **โอกาสทางธุรกิจ: Knowledge-to-Customer Journey** — การเรียนรู้ที่มีประโยชน์เชื่อมไปสู่ความสนใจบริการของ Trinity โดยสมัครใจ

ทั้งหมดนี้เป็นทิศทางที่ทีมเลือก ยังไม่ใช่ผลพิสูจน์จากผู้ใช้ อ่านเพิ่มเติม:

1. [docs/PROJECT_CONTEXT.md](docs/PROJECT_CONTEXT.md) — ที่มา ปัญหา กลุ่มเป้าหมาย
2. [docs/JUDGES_FEEDBACK.md](docs/JUDGES_FEEDBACK.md) — สิ่งที่กรรมการต้องการเห็นและงานที่ปรับ
3. [docs/HANDOFF.md](docs/HANDOFF.md) — สถานะล่าสุด งานค้าง และแผนที่เอกสาร
4. [AGENTS.md](AGENTS.md) — กติกาสำหรับผู้พัฒนาและ AI Coding Agent

[Gemini API](https://ai.google.dev/gemini-api/docs) · [Vercel Python Runtime](https://vercel.com/docs/functions/runtimes/python) · [Supabase](https://supabase.com/docs) · [Model Context Protocol](https://modelcontextprotocol.io)
