# วิธีเพิ่มเอกสาร PDF เข้าคลังความรู้ (`poc.add_doc`)

ใช้เมื่ออยากให้ถาม AI / LINE / MCP ตอบจากเอกสารใหม่ของบริษัทใน 5 บริษัท (cpall, advanc, bjc, osp, mint) เช่น Opportunity Day, รายงานความยั่งยืน รันบน Mac ของทีม (เครื่อง Cloud โหลด PDF จากเว็บบริษัทไม่ได้)

## ขั้นตอน

1. เปิด Terminal แล้วไปที่โฟลเดอร์ repo และอยู่บน branch ใหม่ (ไม่ใช่ `main`)
   ```sh
   cd ~/Desktop/hoon-klai-tua
   git checkout main && git pull && git checkout -b add-doc-<ชื่อสั้น>
   ```
2. (ครั้งแรกเท่านั้น) `pip3 install pdfplumber`
3. ลองก่อน ไม่แก้ไฟล์ ไม่ต้องใช้คีย์:
   ```sh
   python3 -m poc.add_doc osp "https://ลิงก์PDF" --title "ชื่อเอกสาร" --date 2026-11-20 --dry-run
   ```
   ดูรายงานคุณภาพ ถ้ามีหน้าที่ตัวหนังสือเพี้ยนมาก ลอง `--engine pymupdf` หรือเลือกช่วงหน้า `--pages 3 40`
4. ใส่คีย์ใน Terminal (ห้ามใส่ในไฟล์หรือแชต) แล้วรันจริง:
   ```sh
   export AI_GATEWAY_API_KEY="..."      # หรือ GEMINI_API_KEY
   export SUPABASE_URL="..." SUPABASE_SERVICE_KEY="..."   # ถ้าเปิดใช้คลังความรู้ใน Supabase แล้ว (KB_DATABASE.md)
   python3 -m poc.add_doc osp "https://ลิงก์PDF" --title "ชื่อเอกสาร" --date 2026-11-20 --kind opportunity_day
   ```
5. ทดสอบ แล้ว push เพื่อดูบน Vercel Preview:
   ```sh
   python3 -B -m unittest discover -s tests -t .
   git add -A && git commit -m "เพิ่มเอกสาร ..." && git push -u origin HEAD
   ```
6. ลองถามบน Preview ว่าตอบจากเอกสารใหม่และลิงก์หน้าถูก แล้วค่อย merge เข้า `main`

ถ้าตั้งค่า Supabase ไว้ ขั้น 5/5 ของคำสั่งจะส่งเอกสารเข้าฐานข้อมูลเป็นเวอร์ชันใหม่ เว็บที่ตั้ง `HOON_KB_SOURCE=db` เห็นภายใน 5 นาทีโดยไม่ต้อง deploy (ยังควร push ไฟล์ JSON เป็นตัวสำรองและประวัติ) ถ้าเอกสารใหม่มีปัญหา ย้อนกลับได้ด้วย `python3 -m poc.kb_store rollback <บริษัท> <docId> <เวอร์ชัน>` แล้วใช้ `history` ดูเลขเวอร์ชัน

## สิ่งที่คำสั่งทำให้

ดาวน์โหลด PDF → ดึงข้อความรายหน้าไว้ที่ `docs/sources/<docId>.json` → เพิ่มรายการใน `poc/data/sources.json` → สร้างคลังความรู้ของบริษัทนั้นใหม่ → embed เฉพาะชิ้นที่ยังไม่มี (ถ้ามีคีย์) → เขียนรายงานคุณภาพ `docs/sources/<docId>.quality.json` → ส่งเอกสารนั้นเข้า Supabase (ถ้าตั้งค่าไว้)

รันซ้ำได้ปลอดภัย: เอกสารใช้ docId เดิม ชิ้นที่ embed แล้วไม่ทำซ้ำ

## ตัวเลือกที่ใช้บ่อย

| ตัวเลือก | ใช้เมื่อ |
| --- | --- |
| `--file ~/Downloads/x.pdf` | เว็บบริษัทไม่ให้โหลดตรง ให้โหลด PDF เองแล้วชี้ไฟล์ ลิงก์ยังใช้เป็นที่มาบนเว็บ |
| `--pages FIRST LAST` | ใช้เฉพาะช่วงหน้า |
| `--kind` | `one_report`, `annual_report`, `opportunity_day`, `factsheet`, `sustainability`, `other` |
| `--force` | ดึงข้อความจาก PDF ใหม่ แม้เคยดึงไว้แล้ว |
| `--no-embed` | ไม่ embed แม้มีคีย์ |
| `--no-db` | ไม่ส่งเข้า Supabase แม้ตั้งค่าไว้ (ส่งทีหลังด้วย `python3 -m poc.kb_store sync <บริษัท>`) |

ลิงก์หน้าดูเอกสาร (viewer) ของบางบริษัท เช่น osotspa.com ใช้ได้ คำสั่งจะหา PDF ข้างในเอง

## ข้อควรรู้

- ใช้เฉพาะเอกสารสาธารณะที่มีสิทธิ์ใช้
- บทวิเคราะห์ Trinity ดึงข้อความจาก PDF ไม่ได้ (ฟอนต์) ให้ถอดด้วยมือลง `poc/data/analyst_notes.json` (CPALL) หรือ `poc/data/trinity_notes.json` (บริษัทอื่น) และแก้คำแนะนำ/ราคาเป้าหมายที่ `poc/data/analyst_view.json`
- ตัวอย่างที่ใช้แล้ว: `osp-3q-2026-opportunity-day` (66 ชิ้น, 14 ธ.ค. 2569)
