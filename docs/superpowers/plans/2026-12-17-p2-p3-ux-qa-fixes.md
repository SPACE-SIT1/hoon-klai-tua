# P2–P3 Staging UX, Race-Condition & Journey Clarity Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Resolve all 7 UX, race-condition, loading/error feedback, and real-vs-staging clarity issues identified in Draft PR #97 (`codex/p2-p3-real-journeys`) and Browser QA on Vercel Preview.

**Architecture:** Base work directly on `codex/p2-p3-real-journeys` (PR #97). Introduce per-navigation `AbortController` + immediate loading view + universal `try/catch` retry rendering across `poc/web/app.js`, `poc/web/p2.js`, and `poc/web/p3.js` so rapid hash changes cancel stale fetches and never freeze on an old view. Add a shared `p2RunAction` helper for `"กำลังบันทึก..."` button/control locking and error recovery, complete the Expert Connect user lifecycle (`accepted` next-step guidance + `completed`/`cancelled` history), clarify unconnected external services, and upgrade `#/demo/dashboard` with time-window filtering (`7d`/`30d`/`all`), 3-stage journey grouping, event definitions, and strict Real-vs-Staging badges.

**Tech Stack:** Python (`unittest`, `poc/p3_store.py`, `app.py`), Vanilla JS (`poc/web/app.js`, `poc/web/p2.js`, `poc/web/p3.js`), Vercel Preview.

**Spec:** `docs/ROADMAP.md` (`งานปรับปรุง P2–P3 Staging (จากผลตรวจ 17 ธ.ค. 2569 / Draft PR #97)`)

## Global Constraints

- **Work on Existing PR Branch:** Check out and build on `codex/p2-p3-real-journeys` so fixes update Draft PR #97 cleanly (preserving `docs/ROADMAP.md` updates).
- **Production Safety:** `/api/p2/*` and `/api/p3/*` must continue returning `503 {"status": "unavailable"}` when `VERCEL_ENV != 'preview'`, with automatic fallback to `demo.js` (`localStorage`).
- **Truthful Staging Copy:** Every P2/P3 staging view must explicitly distinguish real anonymous web events, real Staging DB writes, and unconnected external actions (no real LINE/email dispatch, no real Trinity E-Opening handoff, no real phone call, simulated friend counter).
- **Zero Unhandled Async Rejections:** Every async route and action handler in `p2.js` and `p3.js` must catch network/API errors, ignore `AbortError` from superseded routes, and show a retry path.

## Review Focus

- **Rapid 7-Hop Route Switching:** Navigating `#/demo/portfolio -> #/demo/dashboard -> #/demo/program -> #/demo/levels -> #/demo/alerts -> #/demo/stocks -> #/demo/portfolio` rapidly must abort intermediate fetches, show `"กำลังโหลด..."` immediately, and settle reliably on `#/demo/portfolio`.
- **Double-Click / Rapid Toggle Race:** Clicking submit buttons twice or toggling multiple checkboxes rapidly in `#/demo/alerts` must be prevented by disabling active controls and showing `"กำลังบันทึก..."` until the request completes.
- **Unchecked PDPA Submission on E-Opening:** Clicking `"สร้างรหัสติดตามเปิดบัญชี"` without ticking the PDPA checkbox must display a clear Thai validation message instead of silently doing nothing.
- **Completed Booking Disappearance:** When staff marks a booking `completed`, the user opening `#/demo/expert` must still see confirmation in `"ประวัติคำขอล่าสุด"` (`ปิดเคสแล้ว`) alongside the form to book a new slot.
- **Dashboard Metric Misinterpretation:** Viewers must immediately see which numbers are real Production anonymous events (with selected time range and event trigger definition) versus Staging test rows.

---

### Task 1: Dashboard Time-Window Backend Support (`poc/p3_store.py`, `app.py`, `tests/test_p3_store.py`)

**Files:**
- Modify: `poc/p3_store.py`
- Modify: `app.py`
- Test: `tests/test_p3_store.py`

- [ ] **Step 1: Write failing unit tests in `tests/test_p3_store.py`**
  Add tests verifying:
  - `p3_store.get_dashboard(days='7')` and `days='30'` compute an ISO-8601 `since` timestamp and pass it to `stats_fn(since)`, returning `period: '7d'` / `'30d'` and `fetchedAt`.
  - `days=None` or `'all'` passes `since=None` and returns `period: 'all'`.
  - Invalid `days` value (e.g. `'999'` or `'abc'`) raises `ValueError`.

- [ ] **Step 2: Run unit tests to verify failure**
  `python3 -B -m unittest tests.test_p3_store` -> FAIL.

- [ ] **Step 3: Implement `days` window support in `poc/p3_store.py` and `app.py`**
  Update `p3_store.get_dashboard(days=None, *, opener=None, stats_fn=None)` to accept `days` in `{None, '', 'all', '7', '30'}`, compute UTC ISO `since` via `datetime.now(timezone.utc) - timedelta(days=int(days))`, call `events.stats(since)`, and return `{'period': ..., 'since': since, 'fetchedAt': ..., 'staging': ..., 'stats': ...}`. Pass `_query(environ, "days")` from `p3_dashboard(environ)` in `app.py`.

- [ ] **Step 4: Run unit tests to verify pass**
  `python3 -B -m unittest tests.test_p3_store` -> OK.

- [ ] **Step 5: Commit**
  `git add poc/p3_store.py app.py tests/test_p3_store.py && git commit -m "feat(p3): add time-window filter metadata to staging dashboard API"`

---

### Task 2: Navigation Abort/Loading Guard & Action Feedback Helper (`poc/web/app.js`, `poc/web/p2.js`)

**Files:**
- Modify: `poc/web/app.js`
- Modify: `poc/web/p2.js`

- [ ] **Step 1: Add per-route `AbortController` in `poc/web/app.js`**
  In `route()`, abort any previous `routeAbort` controller and assign `routeAbort = new AbortController()` right when `routeVersion++` runs.

- [ ] **Step 2: Add `p2RouteContext` and `p2RunAction` helpers in `poc/web/p2.js`**
  - Update `p2Api(path, method, body, signal)` to forward `signal: signal || (typeof routeAbort !== "undefined" && routeAbort ? routeAbort.signal : undefined)`.
  - Create `p2RouteContext(pageFn, title, lead)`:
    - Captures `version = routeVersion` and `signal = routeAbort ? routeAbort.signal : undefined`.
    - Provides `show(...content)` (renders only if `version === routeVersion`), `showLoading()` (renders `"กำลังโหลดข้อมูล..."` immediately so old routes never linger), and `showError(err, onRetry)` (ignores `AbortError`; on other errors renders message + `"ลองโหลดใหม่"` button).
  - Create `p2RunAction(controls, statusEl, pendingText, fn)`:
    - Locks all elements in `controls` (`disabled = true`), sets `statusEl.textContent = pendingText || "กำลังบันทึก..."`, runs `await fn()`, and on error restores `disabled = false` and sets `statusEl.textContent = `${err.message} — กรุณาลองกดอีกครั้ง``.

- [ ] **Step 3: Check JS syntax**
  `node --check poc/web/app.js && node --check poc/web/p2.js` -> exit 0.

- [ ] **Step 4: Commit**
  `git add poc/web/app.js poc/web/p2.js && git commit -m "fix(web): add route abort/loading guard and shared action pending helper"`

---

### Task 3: Upgrade All P2 Journeys (`poc/web/p2.js`) — Items 1, 2, 4, 5, 6

**Files:**
- Modify: `poc/web/p2.js`

- [ ] **Step 1: Apply `p2RouteContext` + `p2RunAction` + service disclaimers across `p2Account`, `p2Alerts`, `p2Stocks`, `p2Eopening`**
  - `p2Account`: immediate loading state, `"กำลังซิงก์..."` / `"กำลังลบข้อมูล..."` button locking + retry message.
  - `p2Alerts`: lock all checkboxes, frequency `select`, and withdraw button with `"กำลังบันทึกการตั้งค่า..."` during `POST /api/p2/prefs`; always show `"หมายเหตุระบบทดสอบ: บันทึกความยินยอมลงฐานข้อมูล Staging จริงแล้ว แต่ยังไม่ส่ง LINE หรืออีเมลออกไปจริง"` regardless of whether any channel is enabled.
  - `p2Stocks`: wrap in `try/catch` + `p2RouteContext`; lock vote button with `"กำลังบันทึกโหวต..."` during `POST /api/p2/votes`.
  - `p2Eopening`: wrap in `try/catch` + `p2RouteContext`; show explicit validation text `"กรุณาติ๊กยินยอม PDPA ก่อนสร้างรหัสติดตาม"` when submitted unchecked; lock submit button with `"กำลังสร้างรหัส..."`; clearly note no data is sent to Trinity.

- [ ] **Step 2: Complete Expert Connect lifecycle in `p2Expert` & `p2Staff` (Item 5)**
  - `p2Expert`:
    - Lock submit/cancel buttons (`"กำลังส่งคำขอ..."` / `"กำลังยกเลิก..."`).
    - When `active.status === "requested"`: explain next step (`"รอเจ้าหน้าที่ทดสอบกดรับเคส — ทดลองสลับไปหน้าคิวเจ้าหน้าที่ (#/demo/staff) เพื่อกดรับเคสได้"`).
    - When `active.status === "accepted"`: explain next step (`"เจ้าหน้าที่ทดสอบรับเรื่องแล้ว — ในระบบ Staging จะไม่มีการโทรหรือนัดคุยจริง หากทดสอบต่อให้ไปที่ #/demo/staff เพื่อกดปิดเคส หรือกดยกเลิกนัดด้านล่าง"`).
    - Render `"ประวัติคำขอล่าสุด"` panel for `completed` (`"ปิดเคสแล้ว (Staging)"`) and `cancelled` (`"ยกเลิกแล้ว"`) items so finished bookings remain visible with clear confirmation while allowing a new booking.
  - `p2Staff`: lock `"รับเคส"` / `"ปิดเคส"` / `"ยกเลิก"` buttons (`"กำลังอัปเดตสถานะ..."`) during `POST /api/p2/staff/bookings`.

- [ ] **Step 3: Check JS syntax**
  `node --check poc/web/p2.js` -> exit 0.

- [ ] **Step 4: Commit**
  `git add poc/web/p2.js && git commit -m "fix(p2): add pending states, validation, booking history, and staging notices"`

---

### Task 4: Upgrade All P3 Journeys & Dashboard Story (`poc/web/p3.js`) — Items 1, 2, 3, 4, 6

**Files:**
- Modify: `poc/web/p3.js`

- [ ] **Step 1: Apply `p2RouteContext` (`try/catch` + immediate loading) + `p2RunAction` + experimental data badges to `p3Portfolio`, `p3Program`, `p3Levels`**
  - Add clear notice on each page that holdings, Start Small status, simulated friend counter, and customer levels are **Staging test data** (not linked to real Trinity brokerage accounts or market prices).
  - Lock buttons (`"กำลังบันทึกพอร์ต..."`, `"กำลังลบ..."`, `"กำลังบันทึก..."`) and show retry guidance on failure.

- [ ] **Step 2: Redesign `p3Dashboard` for Journey Story, Time Windows & Data Separation (Items 3 & 4)**
  - Add period switcher buttons (`7 วันล่าสุด`, `30 วันล่าสุด`, `สะสมทั้งหมด`) calling `GET /api/p3/dashboard?days=7|30|all` with loading state.
  - **Section 1 — กิจกรรมบนเว็บจริง (Production · ข้อมูลไม่ระบุตัวตน)**:
    - Show active time range badge and total `trial_start` sessions.
    - Group events into 3 Journey stages (`1. เริ่มสำรวจ` -> `2. เรียนรู้และฝึกคิด` -> `3. สนใจบริการ`), displaying `จำนวนครั้ง`, `จำนวน session (% เทียบกับ session เริ่มใช้งาน)`, and a plain-Thai trigger description for every row, plus a clear note on why session counts are per-browser and not cross-device user funnels.
  - **Section 2 — ข้อมูลทดสอบใน Staging (`hoon-i3-staging` · ยอดสะสมปัจจุบันในฐานทดสอบ)**:
    - Explicit badge `"ข้อมูลทดสอบ Staging — แยกจากเว็บจริงและไม่ได้เชื่อมข้อมูลลูกค้า Trinity"` above the 6 staging summary tiles.

- [ ] **Step 3: Run JS syntax check and full Python unit test suite**
  `node --check poc/web/p3.js && python3 -B -m unittest discover -s tests -t .` -> All tests OK.

- [ ] **Step 4: Commit**
  `git add poc/web/p3.js && git commit -m "feat(p3): clarify dashboard journey, time ranges, and staging vs live data"`

---

### Task 5: Update `docs/ROADMAP.md`, Push to PR #97 & Run Full Browser QA

**Files:**
- Modify: `docs/ROADMAP.md`

- [ ] **Step 1: Push branch `codex/p2-p3-real-journeys` and wait for Vercel Preview**
  Merge/cherry-pick `docs/ROADMAP.md` onto `codex/p2-p3-real-journeys`, push to `origin/codex/p2-p3-real-journeys`, and inspect the new Vercel Preview URL.

- [ ] **Step 2: Run full Browser QA on the new Vercel Preview**
  Verify all 7 items in real Chrome:
  1. Rapid 7-route navigation settles on `#/demo/portfolio` with immediate loading states and zero stale page overwrites.
  2. Button locking & `"กำลังบันทึก..."` visible across booking, staff actions, portfolio, alerts, stocks, program, levels.
  3. Unchecked PDPA on `#/demo/eopening` shows validation message; checked creates `TRINITY-HKT-...`.
  4. `#/demo/alerts` shows `"ยังไม่ส่ง LINE หรืออีเมลออกไปจริง"` even when all channels are off, and disables controls while saving.
  5. `#/demo/expert` shows next steps on `accepted` and retains `completed` booking in `"ประวัติคำขอล่าสุด"`.
  6. `#/demo/dashboard` switches `7 วัน` / `30 วัน` / `สะสมทั้งหมด`, explains each event in the 3-stage journey, and clearly separates Production events vs Staging test counts.
  7. Clean up test data via `"ลบข้อมูลทั้งหมดของฉัน"` (`DELETE /api/p2/state`).

- [ ] **Step 3: Record final QA evidence in `docs/ROADMAP.md` and mark PR #97 ready for review**
  Update `docs/ROADMAP.md` with the verified Preview URL and QA pass results, commit, and push.
