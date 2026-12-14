# คลังความรู้ใน Supabase (B7)

**สถานะ:** Implemented และ **เปิดบนเว็บจริงแล้ว 14 ธ.ค. 2569 15:34** (PR #49, `HOON_KB_SOURCE=db` ใน Vercel ทั้ง Production และ Preview, `/api/kb` ขึ้น `source: database`) ปิดได้ด้วยการลบตัวแปรนี้แล้ว Redeploy

## ทำไมต้องย้าย

เดิมคลังความรู้ (ชิ้นข้อความ ~5,000 ชิ้น + embedding ของ 5 บริษัท) เป็นไฟล์ JSON ใน Repository เพิ่มเอกสารทีไรต้อง commit และ deploy เว็บใหม่ และไฟล์ใหญ่ขึ้นเรื่อย ๆ ตามจำนวนบริษัท

ตอนนี้ย้ายไปไว้ใน Supabase (Postgres) โดยใช้ส่วนเสริม **pgvector** ที่ให้ฐานข้อมูลเทียบ "ความหมาย" ของคำถามกับทุกชิ้นได้เอง

| | ไฟล์ JSON (เดิม) | Supabase + pgvector (B7) |
| --- | --- | --- |
| เพิ่มเอกสาร | ต้อง commit + deploy | `poc.add_doc` ส่งเข้าฐานข้อมูล เว็บเห็นภายใน 5 นาที ไม่ต้อง deploy |
| ประวัติเอกสาร | ดูจาก git | ทุกเวอร์ชันเก็บในตาราง ย้อนกลับได้ด้วยคำสั่งเดียว |
| เทียบความหมาย | Python คำนวณทุกชิ้นในเครื่องเว็บ | ฐานข้อมูลคำนวณ (`kb_similarity`) |
| ถ้าฐานข้อมูลล่ม | – | กลับไปใช้ไฟล์ JSON อัตโนมัติ (ไฟล์ยังอยู่ใน Repository) |

## ออกแบบ

```mermaid
flowchart LR
  subgraph Team["เครื่องทีม"]
    AD["poc.add_doc<br/>PDF ใหม่"] --> JS[("poc/data/kb*.json<br/>ไฟล์สำรอง + ประวัติ git")]
    JS --> SY["poc.kb_store sync<br/>ส่งเฉพาะที่เปลี่ยน"]
    AD -->|"ส่งเอกสารนั้นทันที"| DB
    SY --> DB
  end
  subgraph Supabase
    DB[("kb_documents<br/>kb_document_versions<br/>kb_chunks + vector(768)")]
    SIM["kb_similarity()<br/>pgvector เทียบความหมาย"]
    DB --- SIM
  end
  subgraph Vercel["เว็บ (app.py)"]
    ASK["qa.ask"] -->|"HOON_KB_SOURCE=db"| DB
    ASK -->|"คะแนนความหมาย"| SIM
    ASK -. "ฐานข้อมูลล่ม / ไม่ได้เปิด" .-> JSF[("ไฟล์ JSON ที่ deploy ไว้")]
  end
```

- **3 ตาราง** ([docs/supabase_kb.sql](supabase_kb.sql)): `kb_documents` (เอกสารละแถว และเวอร์ชันที่ใช้อยู่), `kb_document_versions` (ทุกเวอร์ชันที่เคยโหลด พร้อม hash ของข้อความ), `kb_chunks` (ชิ้นข้อความเหมือนในไฟล์ทุกช่อง + embedding 768 มิติ)
- **เปลี่ยนเวอร์ชันในขั้นเดียว** (`kb_activate`) ผู้ใช้จึงไม่เคยเห็นข้อความเก่าครึ่งใหม่ครึ่ง ถ้าโหลดพังกลางทาง เวอร์ชันเดิมยังใช้อยู่ และรอบถัดไปจะลบของที่ค้างแล้วโหลดใหม่
- **ผลค้นเหมือนเดิม:** เว็บยังให้คะแนนคำ (BM25) แบบเดิม เพราะภาษาไทยไม่เว้นวรรค ระบบค้นคำของ Postgres จึงใช้กับภาษาไทยได้ไม่ดี ส่วนคะแนนความหมายมาจาก pgvector แล้วผสมกันแบบเดิมทุกอย่าง
- **ปลอดภัย:** ทุกตารางเปิด Row Level Security และให้สิทธิ์เฉพาะ `service_role` (คีย์ลับฝั่งเซิร์ฟเวอร์) ผู้ใช้ทั่วไปอ่านตรงไม่ได้
- **แคช:** เว็บจำชิ้นข้อความของแต่ละบริษัทไว้ 5 นาที ถ้าฐานข้อมูลตอบไม่ได้ จะใช้ไฟล์ JSON ไป 1 นาทีแล้วค่อยลองใหม่
- **ส่วนที่ยังอ่านจากไฟล์:** การ์ดวิจัย ตัวเลขเด่น และมุมมองนักวิเคราะห์ ยังอ่านไฟล์ที่ทีมอนุมัติ (ไม่เปลี่ยนตามฐานข้อมูล) เพื่อให้สิ่งที่ทีมรับรองแล้วไม่ขยับเอง

## ขั้นตอนเปิดใช้ (SiT ทำครั้งเดียว)

**ขั้น 1: สร้างตารางใน Supabase (2 นาที)**
1. เปิด https://supabase.com/dashboard แล้วเลือกโปรเจกต์เดียวกับที่เก็บ events
2. เมนูซ้าย กด **SQL Editor** → ปุ่ม **New query**
3. เปิดไฟล์ [docs/supabase_kb.sql](supabase_kb.sql) คัดลอกทั้งไฟล์ วางลงช่อง แล้วกด **Run** (มุมขวาล่าง)
4. ต้องเห็น `Success. No rows returned` (รันซ้ำได้ ไม่เสียหาย)

**ขั้น 2: ใส่ค่า Supabase ใน Terminal บน Mac** (ใช้ค่าเดียวกับใน Vercel)
1. Supabase → **Project Settings** (รูปเฟือง) → **Data API** คัดลอก **Project URL**
2. **Project Settings → API Keys** คัดลอกคีย์ **secret** (`sb_secret_...`) หรือ `service_role` (อย่าส่งคีย์นี้ในแชต)
3. ใน Terminal:
   ```bash
   cd ~/Desktop/hoon-klai-tua
   git fetch && git checkout claude/b7-supabase-kb && git pull
   export SUPABASE_URL="https://xxxx.supabase.co"      # วาง Project URL
   export SUPABASE_SERVICE_KEY="วางคีย์ secret"
   ```

**ขั้น 3: ส่งคลังความรู้ทั้งหมดเข้าฐานข้อมูล (ประมาณ 1–3 นาที)**
```bash
python3 -m poc.kb_store sync      # ส่ง 5 บริษัท (~4,955 ชิ้น) เข้า Supabase
python3 -m poc.kb_store check     # ต้องขึ้น "ตรงกันทุกชิ้น" ครบ 5 บริษัท
python3 -m poc.kb_store status    # จำนวนเอกสาร ชิ้น embedding ต่อบริษัท
```

**ขั้น 4: เปิดสวิตช์บน Vercel (เริ่มที่ Preview ก่อน)**
1. Vercel → โปรเจกต์ hoon-klai-tua → **Settings → Environment Variables** → **Add New**
2. Key `HOON_KB_SOURCE` Value `db` เลือก Environment **Preview** อย่างเดียว → **Save**
3. ไปที่ **Deployments** กด ⋯ ที่ Preview ล่าสุดของ branch `claude/b7-supabase-kb` → **Redeploy**
4. เปิด `<ลิงก์ Preview>/api/kb` ต้องเห็น `"source": "database"` และ `"database": "ok"`
5. เมื่อทดสอบผ่านและสั่ง merge แล้ว ค่อยเพิ่มค่าเดียวกันให้ **Production**

**ปิดสวิตช์ทันทีถ้ามีปัญหา:** ลบ `HOON_KB_SOURCE` ใน Vercel แล้ว Redeploy เว็บกลับไปอ่านไฟล์ JSON เหมือนเดิม

## ใช้งานประจำ

| ต้องการ | คำสั่ง |
| --- | --- |
| เพิ่ม PDF ใหม่ (ส่งเข้าฐานข้อมูลให้เอง) | `python3 -m poc.add_doc <บริษัท> "<ลิงก์ PDF>" --title ... --date ...` ([ADD_DOC.md](ADD_DOC.md)) แล้ว `git push` เก็บไฟล์สำรอง |
| แก้ไฟล์ JSON / build_kb / embed แล้วส่งขึ้น | `python3 -m poc.kb_store sync [บริษัท]` (ส่งเฉพาะเอกสารที่เปลี่ยน) |
| ดูประวัติเอกสาร | `python3 -m poc.kb_store history osp osp-3q-2026-opportunity-day` |
| ย้อนเวอร์ชัน | `python3 -m poc.kb_store rollback osp osp-3q-2026-opportunity-day 1` |
| ตรวจว่าฐานข้อมูลตรงกับไฟล์ | `python3 -m poc.kb_store check` |
| ดูว่าเว็บอ่านจากไหน | เปิด `/api/kb` (คำตอบ Ask AI ก็มีช่อง `kbSource`: `database` หรือ `json`) |

เอกสารที่ถูกลบออกจากไฟล์จะถูก "ปิด" ในฐานข้อมูลตอน `sync` (ประวัติยังอยู่) และถ้าข้อความกลับมาตรงกับเวอร์ชันเก่า ระบบจะเปิดเวอร์ชันเก่านั้นแทนการสร้างซ้ำ

## ทดสอบแล้วอย่างไร

- **Unit tests** `tests/test_kb_store.py` (21 ข้อ) ใช้ Supabase จำลองในหน่วยความจำ: sync/อ่านกลับได้ข้อมูลเดิม, เวอร์ชันใหม่/ย้อนกลับ/ปิดเอกสาร, เติม embedding ทีหลัง, โหลดพังกลางทาง, แคช, ฐานข้อมูลล่มแล้วกลับไปใช้ JSON, `add_doc` ส่งเฉพาะเอกสารของตัวเอง และหลักฐานที่ค้นได้จากฐานข้อมูลเท่ากับจากไฟล์
- **ทดสอบกับฐานข้อมูลจริง (14 ธ.ค. 2569, ในเครื่องของ Claude):** Postgres 16 + pgvector + PostgREST 12 (ตัวเดียวกับที่ Supabase ใช้) รัน `supabase_kb.sql` สองรอบไม่ error, `sync` ทั้ง 5 บริษัท 4,955 ชิ้นใน ~3 วินาที, `check` ตรงกันทุกชิ้น, คำถามชุดวัดผล 54 ข้อได้หลักฐานชุดเดียวกันและลำดับเดียวกันระหว่างฐานข้อมูลกับไฟล์ (ใช้ embedding ของเอกสารแทน embedding คำถาม เพราะในเครื่องนั้นไม่มีคีย์ AI) และปิดฐานข้อมูลแล้วคำตอบกลับไปใช้ JSON
- **Supabase จริงของทีม (14 ธ.ค. 2569 15:00):** `sync` + `check` ตรงกันทุกชิ้น 4,955 ชิ้น, Preview ที่เปิด `HOON_KB_SOURCE=db` ตอบ 51/51 ข้อที่ถามได้ผ่านเกณฑ์ (เวลาเฉลี่ย 3.1 วินาที) ดู [RAG_EVAL.md](RAG_EVAL.md)
- **ยังไม่ได้วัด (Pending):** 3 ข้อที่ติดโควตา (MINT รายได้รวม, ADVANC 2 ข้อ) รันซ้ำหลังโควตารีเซ็ต 07:00 วันที่ 15 ธ.ค. และยังไม่ได้ถามคำถามจริงบน Production หลังเปิดสวิตช์ (โควตาวันนี้เต็ม)

## เก็บ PDF ต้นฉบับ (I1b)

ฐานข้อมูลเก็บ "ชิ้นข้อความ" ที่ตัดจาก PDF อยู่แล้ว ส่วนนี้เพิ่มการเก็บ **ไฟล์ PDF ต้นฉบับ** ไว้ใน Supabase Storage (bucket `kb-pdfs` แบบส่วนตัว) เพื่อให้ลิงก์ต้นทางตายก็ยังมีไฟล์ ดึงข้อความใหม่ได้เมื่ออ่านหน้าเพี้ยน (ADVANC หน้า 44, MINT หน้า 123) และพิสูจน์ได้ว่าข้อความเวอร์ชันนี้มาจากไฟล์ไหน

- ตาราง `kb_pdf_files`: บริษัท, docId, sha256, ขนาด, ที่อยู่ในที่เก็บ (`<บริษัท>/<docId>/<sha256>.pdf`), ลิงก์เดิม ไฟล์เดิมซ้ำไม่อัปโหลดซ้ำ ไฟล์ใหม่เก็บเคียงไฟล์เก่า
- คอลัมน์ `kb_document_versions.pdf_sha256`: เวอร์ชันข้อความนี้ถอดจาก PDF ไฟล์ไหน
- เว็บไม่อ่านไฟล์เหล่านี้ (เป็นที่เก็บหลักฐานสำหรับทีม) ลิงก์อ้างอิงบนเว็บยังชี้ไปเว็บบริษัทเหมือนเดิม
- เพดานไฟล์ 50 MB ตามแผนฟรีของ Supabase

เปิดใช้ (ครั้งเดียว): รัน `docs/supabase_pdfs.sql` ใน SQL Editor แล้วในโฟลเดอร์โปรเจกต์บน Mac (ตั้ง SUPABASE_URL กับ SUPABASE_SERVICE_KEY แล้ว):

```
python3 -m poc.pdf_store upload --fetch    # ส่ง ~/hkt-pdf/<docId>.pdf ของทุกบริษัท ไฟล์ไหนไม่มีให้โหลดจากลิงก์เดิม
python3 -m poc.pdf_store list              # ดูว่ามีไฟล์ไหนแล้ว
python3 -m poc.pdf_store put <บริษัท> <docId> <ไฟล์.pdf>   # ไฟล์ที่ชื่อไม่ตรง (เช่น CP ALL)
python3 -m poc.pdf_store get <บริษัท> <docId> <ไฟล์ที่จะบันทึก.pdf>
```

หลังจากนั้น `python3 -m poc.add_doc ...` ส่ง PDF ต้นฉบับขึ้นเองในขั้นตอนสุดท้าย (ถ้าอัปโหลดไม่สำเร็จ ข้อความยังเข้าฐานข้อมูลตามปกติ)

สถานะการทดสอบ: เทสต์จำลอง (`tests/test_pdf_store.py`) ผ่าน แต่ **ยังไม่เคยคุยกับ Supabase Storage จริง** การอัปโหลดรอบแรกของ SiT คือการทดสอบจริง
