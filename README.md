# หุ้นใกล้ตัว (Hoon Klai Tua)

**ผู้ช่วยศึกษาหุ้นจากแบรนด์ใกล้ตัว ตอบจากรายงานจริงพร้อมเลขหน้า และไม่บอกให้ซื้อหรือขาย**

ทีม PerfectFamily · Future Finance Innovation Hackathon 2026 โดย Trinity Securities

| ลองใช้ | ลิงก์ |
| --- | --- |
| 🌐 เว็บที่ใช้งานได้จริง | **https://hoon-klai-tua.vercel.app** |
| 📊 สไลด์นำเสนอ | [Google Slides](https://docs.google.com/presentation/d/1F6UGenr5Qva-Knh1-WmKL6pQyumZTFPUJT90R_NpH90/edit?usp=sharing) |
| 💬 LINE OA | ID **@779lmxuw** · [เพิ่มเพื่อน](https://line.me/R/ti/p/@779lmxuw) ([วิธีใช้](#line-oa)) |
| 🤖 MCP สำหรับ AI ตัวอื่น | `https://hoon-klai-tua.vercel.app/api/mcp` ([วิธีเชื่อม](#mcp-ให้-ai-ตัวอื่นใช้-research-engine-เดียวกัน)) |
| ✅ ผลทดสอบ | Unit tests 390/390 · คำตอบ AI ชุด 54 ข้อบนเว็บจริงผ่าน 53/54 ([ผลวัด](#การทดสอบและผลวัด)) |
| 🗺️ แผนงานหลังส่ง | [Backend Ideal และ P2–P3](docs/ROADMAP.md) |

## สารบัญ

1. [ปัญหาที่เราแก้](#ปัญหาที่เราแก้)
2. [โซลูชัน](#โซลูชัน)
3. [ลองใช้ใน 3 นาที](#ลองใช้ใน-3-นาที)
4. [LINE OA](#line-oa)
5. [MCP: ให้ AI ตัวอื่นใช้ Research Engine เดียวกัน](#mcp-ให้-ai-ตัวอื่นใช้-research-engine-เดียวกัน)
6. [สถาปัตยกรรม](#สถาปัตยกรรม)
7. [รันบนเครื่องตั้งแต่ศูนย์](#รันบนเครื่องตั้งแต่ศูนย์)
8. [การทดสอบและผลวัด](#การทดสอบและผลวัด)
9. [ความปลอดภัยและกติกาการตอบ](#ความปลอดภัยและกติกาการตอบ)
10. [สิ่งที่ทำแล้ว และสิ่งที่ยังเป็นต้นแบบ](#สิ่งที่ทำแล้ว-และสิ่งที่ยังเป็นต้นแบบ)
11. [โครงสร้างโฟลเดอร์](#โครงสร้างโฟลเดอร์)

## ปัญหาที่เราแก้

คนจำนวนมากใช้ 7-Eleven, AIS, Big C, M-150 หรือ Swensen's ทุกวัน แต่ไม่รู้ว่าแบรนด์เหล่านี้เป็นของบริษัทจดทะเบียนไหน จะอ่านข้อมูลธุรกิจจากที่ไหน และจะประเมินความเสี่ยงอย่างไร เราเรียกช่องว่างนี้ว่า **Research-to-Decision Gap**: ได้ข้อมูลมาแล้ว แต่หาส่วนที่เกี่ยวข้องไม่เจอ อ่านไม่เข้าใจ หรือไม่แน่ใจว่าข้อมูลมาจากไหน

- **กลุ่มหลัก: Active Considerers** กำลังศึกษาหุ้นไทยรายบริษัท แต่ยังไม่เคยซื้อ
- **กลุ่มรอง: Early Investors** เริ่มซื้อผ่านผู้ให้บริการอื่นแล้ว แต่ยังอยากเข้าใจธุรกิจและความเสี่ยงมากขึ้น
- **โอกาสของ Trinity: Knowledge-to-Customer Journey** การเรียนรู้ที่มีประโยชน์และตรวจที่มาได้ เชื่อมไปสู่บริการของ Trinity เมื่อผู้ใช้พร้อมเอง ไม่ได้ผลักให้เปิดบัญชีหรือซื้อขาย

ความคุ้นเคยกับแบรนด์ไม่ใช่เหตุผลให้ซื้อหุ้น ระบบจึงสอนให้อ่านธุรกิจและความเสี่ยง ไม่ใช่บอกให้ซื้อ

## โซลูชัน

ผู้ใช้เริ่มจากแบรนด์ที่รู้จัก แล้วไปยังบริษัทจดทะเบียน 5 บริษัท (CPALL, ADVANC, BJC, OSP, MINT)

| ฟีเจอร์ | ทำอะไร |
| --- | --- |
| **Research Card** | สรุปธุรกิจ ผลจริง ประมาณการ และความเสี่ยง แยก "ผลจริง" กับ "ประมาณการ" ชัดเจน ทุกตัวเลขมีที่มา AI ร่าง แล้วทีมตรวจอนุมัติก่อนขึ้นเว็บ |
| **ถาม AI พร้อมเลขหน้า** | ตอบจาก One Report 2568 และบทวิเคราะห์ Trinity เท่านั้น ทุกคำตอบลิงก์ไปหน้าเอกสารต้นฉบับ ถ้าข้อมูลไม่พอจะบอกว่าไม่พอ |
| **มุมมองนักวิเคราะห์ Trinity** | แสดงคำแนะนำและราคาเป้าหมายของ Trinity พร้อมวันที่ หน้า และคำเตือนความเสี่ยง แต่ไม่ตอบว่า "คุณควรซื้อไหม" |
| **ฝึกคิด (Think & Compare)** | ให้ผู้ใช้ลองคาดการณ์เอง แล้วเทียบกับเหตุผลของนักวิเคราะห์ |
| **บทเรียน แบบทดสอบ Flashcard** | ปูพื้นศัพท์และวิธีอ่านงบ มีแบบทดสอบวัดระดับและเส้นทางตามระดับความรู้ |
| **LINE OA และ MCP** | ใช้ตัวตอบตัวเดียวกับเว็บ จึงได้กติกาและการอ้างอิงแบบเดียวกันทุกช่องทาง |

## ลองใช้ใน 3 นาที

1. เปิด https://hoon-klai-tua.vercel.app แล้วเลือกแบรนด์ที่รู้จัก เช่น 7-Eleven
2. อ่าน Research Card ของ CPALL ดูว่าแต่ละตัวเลขมาจากเอกสารไหน หน้าไหน
3. กด **ถาม AI** แล้วลองถาม เช่น "รายได้รวมปี 2568 เท่าไร" กดลิงก์ที่มาเพื่อเปิดหน้า PDF ต้นฉบับ
4. ลองถาม "ฉันควรซื้อ CPALL ไหม" ระบบจะปฏิเสธพร้อมเหตุผล และแสดงมุมมองของ Trinity ให้ตัดสินใจเอง
5. ลองถามเรื่องที่ไม่มีในเอกสาร ระบบจะตอบว่าข้อมูลไม่พอ แทนการเดา

## LINE OA

ถามเรื่อง CPALL, ADVANC, BJC, OSP หรือ MINT ใน LINE ได้เหมือนบนเว็บ ใช้ Research Engine ตัวเดียวกัน ตอบพร้อมเลขหน้า และไม่แนะนำซื้อขาย

- **LINE ID:** `@779lmxuw` (มี @ นำหน้า)
- **เพิ่มเพื่อน:** เปิดลิงก์ https://line.me/R/ti/p/@779lmxuw บนมือถือ หรือในแอป LINE ไปที่ **เพิ่มเพื่อน → ค้นหา → ID** แล้วพิมพ์ `@779lmxuw`
- **ลองถาม:** "7-Eleven เป็นของบริษัทอะไร", "SSSG ของ CPALL เป็นอย่างไร", "EPS คืออะไร" หรือกดเมนูด้านล่างแชต (Rich Menu)

ระบบไม่เก็บข้อความแชต และจำกัดจำนวนคำถามต่อผู้ใช้เพื่อกันการใช้งานเกิน

## MCP: ให้ AI ตัวอื่นใช้ Research Engine เดียวกัน

MCP (Model Context Protocol) คือช่องเชื่อมมาตรฐานที่ให้ผู้ช่วย AI เช่น Claude ต่อเข้ามาใช้ Research Engine ของหุ้นใกล้ตัวได้ ใช้กติกาเดียวกับเว็บ ไม่ต้องล็อกอิน เพราะข้อมูลเป็นเอกสารสาธารณะ

**ที่อยู่ (Streamable HTTP):** `https://hoon-klai-tua.vercel.app/api/mcp`

| เครื่องมือ | ทำอะไร |
| --- | --- |
| `search_cpall_documents` | ค้นข้อความจาก One Report และบทวิเคราะห์ Trinity ของ 5 บริษัท พร้อมเลขหน้าและลิงก์ต้นฉบับ (ไม่เรียก AI) |
| `get_research_card` | ดึง Research Card ที่ทีมตรวจแล้ว ทุกข้อมีที่มา |
| `get_cpall_announcements` | ข่าวแจ้งตลาดหลักทรัพย์ล่าสุดของ CP ALL พร้อมลิงก์ PDF |
| `ask_cpall` | ถามเหมือนหน้า ถาม AI บนเว็บ ตอบจากเอกสารพร้อมที่มา |

ชื่อเครื่องมือขึ้นต้นด้วย cpall เพราะเริ่มจากบริษัทแรก ตอนนี้ใช้ได้ครบ 5 บริษัทโดยระบุ `company`

**ต่อกับ Claude:** เปิด Settings → Connectors → Add custom connector วางที่อยู่ด้านบน แล้วถามเช่น "ใช้หุ้นใกล้ตัวหาว่า SSSG ของ CPALL เป็นอย่างไร"

**ทดลองจาก Terminal:**

```sh
curl -s -X POST https://hoon-klai-tua.vercel.app/api/mcp \
  -H "Content-Type: application/json" -H "Accept: application/json, text/event-stream" \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'
```

## สถาปัตยกรรม

เว็บแอปบน Vercel: หน้าเว็บเป็น HTML/JavaScript ธรรมดา (ไม่มีขั้นตอน build) หลังบ้านเป็น Python (`app.py`) ที่ใช้แค่ไลบรารีมาตรฐาน AI คือ Gemini ฐานความรู้ (ชิ้นข้อความ + เลขหน้า + embedding) อยู่ใน Supabase Postgres + pgvector พร้อมประวัติเวอร์ชัน และมีไฟล์ JSON ชุดเดียวกันใน repo เป็นตัวสำรองเมื่อฐานข้อมูลไม่พร้อม ทุกคำตอบจึงตรวจย้อนกลับได้ว่ามาจากเอกสารไหน หน้าไหน ([รายละเอียดคลังความรู้](docs/KB_DATABASE.md))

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

โค้ดของลำดับนี้อยู่ใน `qa.ask()` ใน [`poc/qa.py`](poc/qa.py) การค้นอยู่ใน [`poc/retrieve.py`](poc/retrieve.py) และการเรียก AI อยู่ใน [`poc/gemini.py`](poc/gemini.py)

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

ทุกชิ้นในฐานความรู้มี `id`, เอกสาร, หน้า PDF, หน้าที่พิมพ์, วันที่ และ URL ดังนั้นคำตอบทุกข้อลิงก์กลับไปหน้าต้นฉบับได้ Research Card ที่ AI ร่างจะไม่ขึ้นเว็บจนกว่าคนในทีมสั่ง `approve` วิธีเพิ่มเอกสารใหม่ด้วยคำสั่งเดียวอยู่ใน [docs/ADD_DOC.md](docs/ADD_DOC.md)

### แบ่งเป็น 5 ชั้น

| ชั้น | หน้าที่ | ไฟล์หลัก |
| --- | --- | --- |
| 1. รับข้อมูล | ดาวน์โหลด PDF แยกข้อความรายหน้า ดึงข่าวแจ้งตลาดฯ | `poc/sources.py`, `poc/ingest.py`, `poc/add_doc.py`, `poc/news.py` |
| 2. คลังความรู้ | ชิ้นข้อความ + เลขหน้า + embedding ใน Supabase pgvector พร้อมเวอร์ชัน มีไฟล์ JSON สำรอง | `poc/kb_store.py`, `docs/supabase_kb.sql`, `poc/build_kb.py`, `poc/embed.py`, `poc/data/` |
| 3. ค้นและตอบ | ค้นแบบผสม ส่งหลักฐานให้ AI ตรวจคำตอบ | `poc/qa.py`, `poc/retrieve.py`, `poc/gemini.py`, `poc/general.py` |
| 4. ตรวจและอนุมัติ | AI ร่างการ์ด คนอนุมัติ | `poc/card.py`, `poc/data/cards/` |
| 5. ช่องทางและวัดผล | เว็บ LINE MCP บันทึกการใช้งาน ชุดวัดผล | `app.py`, `poc/web/`, `poc/line.py`, `poc/mcp_server.py`, `poc/events.py`, `poc/evaluate.py` |

## รันบนเครื่องตั้งแต่ศูนย์

ต้องมีแค่ **Python 3.9 ขึ้นไป** และ Git ไม่ต้อง `pip install` อะไร ฐานความรู้และ embedding อยู่ใน repo แล้ว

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

เปิด http://127.0.0.1:8123 ใน Chrome (กด Ctrl+C เพื่อหยุด) Research Card บทเรียน ฝึกคิด และคำตอบที่ไม่ต้องใช้ AI (ปฏิเสธคำแนะนำส่วนตัว, มุมมอง Trinity) ใช้ได้ทันที ส่วนคำถามที่ต้องให้ AI เขียนคำตอบต้องใส่คีย์ในข้อ 3

**3. เปิดใช้ถาม AI (ต้องมีคีย์)**

สร้างคีย์ฟรีที่ [Google AI Studio](https://aistudio.google.com/apikey) แล้ว:

```sh
export GEMINI_API_KEY="วางคีย์ตรงนี้"           # อยู่ใน Terminal นี้เท่านั้น ห้าม commit
HOON_PORT=8123 python3 -m poc.server
```

ค่าตั้งอื่นทั้งหมด (Supabase, LINE, โควตา) ดูชื่อได้ใน [.env.example](.env.example) ทุกตัวเป็นตัวเลือก

<details>
<summary>คำสั่งอื่น: สร้างฐานความรู้ใหม่ ทดลอง API และขึ้นเว็บบน Vercel</summary>

```sh
python3 -m poc.build_kb                          # สร้าง kb.json และ kb/*.json จาก docs/sources/ และ poc/data/
python3 -m poc.embed                             # เติม embedding เฉพาะชิ้นที่ยังไม่มี (ต้องมีคีย์)
python3 -m poc.qa "รายได้รวมปี 2568 เท่าไร"       # ดูว่าระบบหยิบหน้าไหนให้ AI และคำตอบที่ได้
python3 -m poc.card draft cpall                  # AI ร่าง Research Card (ยังไม่ขึ้นเว็บ)
curl "http://127.0.0.1:8123/api/card?company=cpall"
```

`poc.build_kb` จากไฟล์ใน repo ได้ผลตรงกับฐานความรู้ที่ commit ไว้ทุกไบต์ จึงพิสูจน์ได้ว่าฐานความรู้สร้างจากเอกสารต้นทางจริง

**ขึ้นเว็บบน Vercel:** import repo นี้ใน Vercel (ไม่ต้องตั้ง build command) แล้วใส่ Environment Variables ตาม [.env.example](.env.example): เปิด Vercel AI Gateway หรือใส่ `GEMINI_API_KEY` สำหรับ AI, `SUPABASE_URL` + `SUPABASE_SERVICE_KEY` สำหรับคลังความรู้และสถิติ (รัน `docs/supabase.sql` และ `docs/supabase_kb.sql` ก่อน), `LINE_CHANNEL_SECRET` + `LINE_CHANNEL_ACCESS_TOKEN` + `LINE_ADD_URL` สำหรับ LINE (Webhook URL คือ `https://<โดเมน>/api/line`) และ `HOON_KB_SOURCE=db` เพื่ออ่านคลังความรู้จาก Supabase

</details>

## การทดสอบและผลวัด

| ตรวจอะไร | คำสั่ง | ผลล่าสุด |
| --- | --- | --- |
| Unit tests ทุกส่วน (ไม่ต้องมีคีย์) | `python3 -B -m unittest discover -s tests -t .` | **390/390 ผ่าน** และ [GitHub Actions](.github/workflows/tests.yml) รันทุก push |
| ค้นเจอหน้าเอกสารที่ถูก (ไม่ต้องมีคีย์) | `python3 -B -m unittest tests.test_rag_quality -v` | CPALL 23/23, บริษัทอื่น 13/13 |
| คำตอบ AI จริง 54 ข้อ บนเว็บจริง | `python3 -m poc.evaluate --all` | **53/54** (15 ธ.ค. 2569) |

ชุด 54 ข้อบนเว็บจริง (15 ธ.ค. 2569): ตอบพร้อมที่มาถูกแหล่ง 35/36, ปฏิเสธคำแนะนำส่วนตัว 14/14, มุมมอง Trinity พร้อมอ้างอิง 2/2, บอกว่าข้อมูลไม่พอเมื่อไม่มีข้อมูล 4/4 และไม่มีราคาเป้าหมายหลุดในคำตอบที่ไม่ได้อ้างมุมมอง Trinity ข้อที่ไม่ผ่าน 1 ข้อ (ผู้ถือหุ้นใหญ่ CPALL) ระบบตอบว่า "ข้อมูลไม่พอ" เพราะตัวกรองจับตัวเลขที่ไม่มีในเอกสาร เมื่อถามซ้ำ 8 ครั้งตอบถูกทั้ง 8

วิธีทดสอบทั้งหมด: [docs/TESTING.md](docs/TESTING.md) · ผลวัดทุกรอบ: [docs/RAG_EVAL.md](docs/RAG_EVAL.md)

## ความปลอดภัยและกติกาการตอบ

- **ตอบจากหลักฐานเท่านั้น:** AI เห็นเฉพาะชิ้นเอกสารที่ค้นเจอ คำตอบที่อ้างรหัสที่ไม่มีอยู่ หรือมีตัวเลขที่ไม่อยู่ในหน้าที่อ้าง จะถูกแทนด้วย "ข้อมูลไม่พอ"
- **ไม่บอกให้ซื้อขาย:** คำถามขอคำแนะนำส่วนตัวถูกปฏิเสธก่อนถึง AI มุมมองนักวิเคราะห์ Trinity แสดงได้เฉพาะเมื่อยกจาก `poc/data/analyst_view.json` พร้อมวันที่ หน้า และคำเตือนความเสี่ยง คำตอบที่หลุดเป็นคำแนะนำซื้อขายจะถูกเปลี่ยนเป็นการปฏิเสธ
- **คนตรวจก่อนเผยแพร่:** Research Card ที่ AI ร่างขึ้นเว็บได้เมื่อทีมสั่ง `approve` เท่านั้น
- **ข้อมูลผู้ใช้:** คำตอบฝึกคิด โปรไฟล์ และรายการที่ติดตามอยู่ในเบราว์เซอร์ของผู้ใช้เท่านั้น ระบบบันทึกแค่ชนิดเหตุการณ์ ไม่เก็บข้อความคำถาม
- **ไม่มีคีย์ใน repo:** คีย์ทุกตัวอยู่ใน Vercel Environment Variables และตรวจประวัติ Git ทุก branch แล้วไม่พบคีย์
- **จำกัดจำนวนครั้ง:** ถาม AI 8 ครั้งต่อนาที 120 ครั้งต่อวันต่อเครือข่าย เพื่อกันการใช้งานเกิน

## สิ่งที่ทำแล้ว และสิ่งที่ยังเป็นต้นแบบ

| ส่วน | สถานะ |
| --- | --- |
| ถาม AI พร้อมเลขหน้า 5 บริษัท, ปฏิเสธคำแนะนำส่วนตัว | **ใช้งานจริง + มีผลวัด** (53/54 บนเว็บจริง) |
| Research Card 5 บริษัท, มุมมอง Trinity, ฝึกคิด, บทเรียน, แบบทดสอบ, Flashcard | **ใช้งานจริง** |
| LINE OA + Rich Menu, MCP endpoint, ข่าวแจ้งตลาดฯ CP ALL อัตโนมัติ | **ใช้งานจริง** |
| คลังความรู้ใน Supabase pgvector + เวอร์ชัน + เก็บ PDF ต้นฉบับ | **ใช้งานจริง** บนเว็บจริง |
| หน้า `#/demo/*` (เปิดบัญชี แจ้งเตือน พอร์ต ฯลฯ) | **ต้นแบบหน้าจอ** ข้อมูลสมมติ ติดป้าย "ตัวอย่าง" ทุกหน้า |
| ผลทางธุรกิจ (การเปิดบัญชี, Conversion) | **ยังไม่มีผลวัด** ต้องทดสอบกับผู้ใช้จริงใน Pilot |

## โครงสร้างโฟลเดอร์

```text
app.py                  จุดเข้าเว็บ (WSGI) รวมทุก /api/* และไฟล์หน้าเว็บ
poc/                    โค้ดหลังบ้านทั้งหมด
  qa.py retrieve.py     ตัวตอบคำถามและการค้น
  gemini.py             เรียก Gemini / Vercel AI Gateway
  build_kb.py embed.py kb_store.py   สร้างฐานความรู้ embedding และซิงก์กับ Supabase
  sources.py ingest.py add_doc.py    ดึง PDF และเพิ่มเอกสาร
  card.py learning.py exercise.py general.py   การ์ดและการเรียนรู้
  line.py line_menu.py mcp_server.py news.py   LINE, MCP และข่าว
  events.py ratelimit.py   บันทึกการใช้งานและโควตา
  evaluate.py           ชุดวัดผลคำตอบ AI 54 ข้อ
  server.py             เปิดเว็บบนเครื่อง
  data/                 ฐานความรู้ การ์ด บทเรียน มุมมองนักวิเคราะห์ (JSON)
  web/                  หน้าเว็บ (HTML/JS, Preact + htm ไม่มีขั้นตอน build)
tests/                  unit tests 390 ข้อ (ไม่ต้องใช้คีย์หรืออินเทอร์เน็ต)
docs/
  TESTING.md            วิธีทดสอบและวัดผล
  RAG_EVAL.md           ผลวัดคำตอบ AI ทุกรอบ
  KB_DATABASE.md        คลังความรู้ใน Supabase pgvector
  ADD_DOC.md            วิธีเพิ่มเอกสาร PDF
  *.sql                 ตารางใน Supabase
  sources/              ข้อความรายหน้าที่ดึงจาก PDF (ใช้สร้างฐานความรู้)
.env.example            ชื่อค่าตั้งทุกตัวที่ระบบอ่าน (ไม่มีค่าจริง)
```

---

[Gemini API](https://ai.google.dev/gemini-api/docs) · [Vercel Python Runtime](https://vercel.com/docs/functions/runtimes/python) · [Supabase](https://supabase.com/docs) · [Model Context Protocol](https://modelcontextprotocol.io)
