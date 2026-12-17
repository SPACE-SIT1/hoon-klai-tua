// P3 ขยายผล (Staging): real Supabase persistence on Vercel Preview.
// Automatically falls back to demo.js (localStorage) on Production where /api/p2/config returns 503.

const P3_SYMBOLS = ["CPALL", "ADVANC", "BJC", "OSP", "MINT"];

const P3_JOURNEY_STAGES = [
  ["ขั้นที่ 1 · เริ่มสำรวจ (Explore)", [
    ["เริ่มใช้งาน", "trial_start", "เปิดเข้าเว็บครั้งแรกของ session เบราว์เซอร์นั้น"],
    ["ค้นหาหุ้นจากแบรนด์", "stock_search", "ค้นหาหรือเลือกแบรนด์ใกล้ตัวเพื่อดูว่าคือหุ้นใด"],
    ["เปิด Research Card", "card_open", "เปิดอ่านการ์ดสรุปธุรกิจ งบ และความเสี่ยงของบริษัท"],
    ["เปิดดูที่มาเลขหน้า", "citation_open", "กดตรวจเอกสารอ้างอิงหรือเลขหน้าต้นฉบับ"],
  ]],
  ["ขั้นที่ 2 · เรียนรู้และฝึกคิด (Understand & Practice)", [
    ["ถาม AI", "ai_question", "ส่งคำถามให้ AI ตอบจากเอกสารที่อ้างอิง"],
    ["เรียนบทเรียนจบ", "lesson_complete", "อ่านบทเรียนสั้นจบและบันทึกความคืบหน้า"],
    ["เริ่มฝึกคิด", "exercise_start", "เปิดโจทย์ฝึกคิดและเริ่มพิมพ์มุมมองของตัวเอง"],
    ["ฝึกคิดเสร็จสมบูรณ์", "exercise_complete", "เทียบคำตอบกับข้อมูลอ้างอิงและบันทึกบทสรุปจบข้อ"],
  ]],
  ["ขั้นที่ 3 · สนใจบริการ (Service Intent)", [
    ["ดูข้อมูลบริการ", "offer_view", "เปิดดูหน้าบริการหรือขั้นตอนเริ่มต้นของ Trinity"],
    ["กดไปหน้าเปิดบัญชี", "eopening_click", "กดลิงก์ออกไปยังหน้าเปิดบัญชีทางการของ Trinity"],
  ]],
];

function p3Page(title, lead, ...content) {
  page(title, lead, p2Banner(), ...content,
    el("div", { class: "note related-links" },
      el("a", { href: "#/demo/portfolio" }, "พอร์ต + Journal"),
      el("a", { href: "#/demo/dashboard" }, "Dashboard"),
      el("a", { href: "#/demo/program" }, "Start Small"),
      el("a", { href: "#/demo/levels" }, "4 ระดับลูกค้า"),
      el("a", { href: "#/demo/staff" }, "คิวเจ้าหน้าที่"),
      el("a", { href: "#/status" }, "ดูฟีเจอร์ที่ใช้ได้จริง"),
      el("a", { href: "#/vision" }, "กลับไปฟีเจอร์ทั้งหมด")));
}

async function p3Portfolio() {
  const ctx = p2RouteContext(p3Page, "พอร์ตของฉัน + บันทึกการลงทุน (P3 Staging)", "จัดการหุ้นจำลอง (5 บริษัท) คู่กับบันทึกฝึกคิดจากฐานข้อมูลทดสอบ Staging");
  ctx.showLoading();
  const cfg = await p2Config();
  if (!ctx.active()) return;
  if (!cfg) return demoPortfolio();
  const render = async (showWait = false) => {
    if (!p2ReadSession()) {
      ctx.showTitled("พอร์ตของฉัน + บันทึกการลงทุน (P3 Staging)", "กรุณาเข้าสู่ระบบเพื่อบันทึกพอร์ตจำลองคู่กับบันทึกฝึกคิด", p2LoginCard(cfg, () => render(true)));
      return;
    }
    if (showWait) ctx.showLoading();
    try {
      const [p3, p2] = await Promise.all([
        p2Api("/api/p3/state", "GET", null, ctx.signal),
        p2Api("/api/p2/state", "GET", null, ctx.signal),
      ]);
      if (!ctx.active()) return;
      const rows = p3.portfolio || [];
      const journal = Object.entries((p2.workspace && p2.workspace.journal) || readJournal());
      const symIn = el("select", { id: "p3-sym" }, P3_SYMBOLS.map(s => el("option", { value: s }, s)));
      const sharesIn = el("input", { id: "p3-shares", type: "number", min: 1, max: 10000000, value: 100, required: true });
      const noteIn = el("input", { id: "p3-note", type: "text", maxlength: 500, placeholder: "เหตุผลสั้น ๆ ที่ติดตาม/ถือหุ้นนี้" });
      const formStatus = el("p", { class: "note", role: "status" }, "");
      const saveBtn = el("button", { type: "submit" }, "บันทึกพอร์ตจำลอง");
      const tableStatus = el("p", { class: "note", role: "status" }, "");
      ctx.show(
        el("form", { class: "panel", onsubmit: e => {
          e.preventDefault();
          p2RunAction([symIn, sharesIn, noteIn, saveBtn], formStatus, "กำลังบันทึกพอร์ตจำลอง...", async () => {
            await p2Api("/api/p3/portfolio", "POST", {
              symbol: symIn.value, shares: Number(sharesIn.value), note: noteIn.value.trim(),
            }, null);
            await render(false);
          }, saveBtn);
        } },
          el("p", { class: "mock-flag" }, "ข้อมูลทดลองใน Staging — ไม่ใช่พอร์ตซื้อขายจริงและไม่ได้เชื่อมบัญชีหรือราคาตลาดของ Trinity"),
          el("h2", { style: "margin-top:0" }, "เพิ่ม / อัปเดตหุ้นจำลอง"),
          el("label", { for: "p3-sym" }, "บริษัท"), symIn,
          el("label", { for: "p3-shares" }, "จำนวนหุ้น (ตัวเลขสมมติ)"), sharesIn,
          el("label", { for: "p3-note" }, "โน้ตประกอบ"), noteIn,
          formStatus,
          el("div", { class: "actions" }, saveBtn)),
        el("div", { class: "panel" }, el("h2", { style: "margin-top:0" }, "พอร์ตจำลองใน Staging"),
          tableStatus,
          rows.length
            ? el("table", {},
                el("thead", {}, el("tr", {}, el("th", {}, "หุ้น"), el("th", {}, "จำนวน (สมมติ)"), el("th", {}, "โน้ต"), el("th", {}, ""))),
                el("tbody", {}, rows.map(r => {
                  const delBtn = el("button", { type: "button", class: "secondary" }, "ลบ");
                  delBtn.onclick = () => p2RunAction([delBtn], tableStatus, `กำลังลบ ${r.symbol}...`, async () => {
                    await p2Api("/api/p3/portfolio", "POST", { symbol: r.symbol, shares: 0 }, null);
                    await render(false);
                  }, delBtn);
                  return el("tr", {},
                    el("td", {}, el("a", { href: `#/card/${r.symbol.toLowerCase()}` }, r.symbol)),
                    el("td", { class: "num" }, r.shares.toLocaleString("th-TH")),
                    el("td", {}, r.note || "-"),
                    el("td", {}, delBtn));
                })))
            : el("p", { class: "note" }, "ยังไม่มีหุ้นในพอร์ตจำลอง ลองเพิ่มด้านบน")),
        el("div", { class: "panel" }, el("h2", { style: "margin-top:0" }, "บันทึกฝึกคิดของคุณ"),
          journal.length
            ? el("ul", { class: "items" }, journal.map(([id, e]) => el("li", {}, el("strong", {}, e.title || id), " ",
                ((e.answer && e.answer.conclusion) || "").slice(0, 120), " ", el("a", { href: `#/practice/${encodeURIComponent(id)}` }, "ทบทวนโจทย์"))))
            : el("p", { class: "note" }, "ยังไม่มีบันทึก ", el("a", { href: "#/practice" }, "ลองฝึกคิดสักข้อ"))));
    } catch (err) {
      if (err.status === 401) return render(false);
      ctx.showError(err, () => render(true));
    }
  };
  render(false);
}

async function p3Dashboard() {
  const ctx = p2RouteContext(p3Page, "Dashboard ภาพรวมการเรียนรู้และระบบทดสอบ (P3 Staging)", "แยกแสดงข้อมูลกิจกรรมจริงบนเว็บ Production (ไม่ระบุตัวตน) และข้อมูลทดสอบในฐาน Staging อย่างชัดเจน");
  ctx.showLoading();
  const cfg = await p2Config();
  if (!ctx.active()) return;
  if (!cfg) return demoDashboard();
  let currentDays = "all";
  const periodLabels = {
    "7": "ย้อนหลัง 7 วันล่าสุด",
    "30": "ย้อนหลัง 30 วันล่าสุด",
    "all": "ยอดสะสมทั้งหมดตั้งแต่เปิดบันทึก",
  };
  const render = async (days, showWait = false) => {
    currentDays = days;
    if (showWait) ctx.showLoading("กำลังโหลดข้อมูล Dashboard...");
    try {
      const q = days === "all" ? "" : `?days=${encodeURIComponent(days)}`;
      const resp = await fetch(`/api/p3/dashboard${q}`, { headers: { Accept: "application/json" }, signal: ctx.signal });
      if (!resp.ok) throw new Error("โหลดข้อมูล Dashboard ไม่สำเร็จ");
      const data = await resp.json();
      if (!ctx.active()) return;
      const st = data.staging || {};
      const stats = data.stats && data.stats.counts ? data.stats : null;
      const baseSessions = stats ? (Number((stats.sessionsBy || {}).trial_start || stats.sessions || 0)) : 0;
      const pctText = (sessCount) => {
        if (!baseSessions) return `${sessCount} session`;
        const pct = Math.min(100, Math.round((sessCount / baseSessions) * 100));
        return `${sessCount} session (${pct}%)`;
      };

      const filterStatus = el("p", { class: "note", role: "status" }, "");
      const periodBtns = [["7", "7 วันล่าสุด"], ["30", "30 วันล่าสุด"], ["all", "สะสมทั้งหมด"]].map(([val, label]) => {
        const b = el("button", {
          type: "button",
          class: val === currentDays ? "" : "secondary",
          "aria-pressed": val === currentDays ? "true" : "false",
        }, label);
        b.onclick = () => {
          if (val === currentDays) return;
          p2RunAction(periodBtns, filterStatus, `กำลังโหลดข้อมูล (${periodLabels[val]})...`, () => render(val, false), b);
        };
        return b;
      });

      const stagingTiles = [
        ["Workspace ที่ซิงก์ (ทดสอบ)", String(st.workspaces || 0)],
        ["คำขอ Expert Connect (ทดสอบ)", `${st.bookings_total || 0} (รอดำเนินการ ${st.bookings_open || 0})`],
        ["โหวตหุ้นถัดไป (ทดสอบ)", String(st.stock_votes || 0)],
        ["รหัส E-Opening (ทดสอบ)", String(st.eopening_intents || 0)],
        ["สมัคร Start Small (ทดสอบ)", String(st.program_joined || 0)],
        ["รายการพอร์ตจำลอง (ทดสอบ)", String(st.portfolio_positions || 0)],
      ];

      ctx.show(
        el("div", { class: "panel" },
          el("p", { class: "live-flag" }, "ส่วนที่ 1 · กิจกรรมบนเว็บจริง (Production · ข้อมูลไม่ระบุตัวตน)"),
          el("h2", { style: "margin-top:.4rem" }, "เส้นทางการเรียนรู้ของผู้ชมบนเว็บจริง (แบ่ง 3 ขั้น)"),
          el("p", { class: "note" },
            `ช่วงเวลาที่แสดง: ${periodLabels[currentDays] || periodLabels.all}`,
            data.since ? ` (ตั้งแต่ ${fmtTime(data.since)})` : "",
            data.fetchedAt ? ` · อัปเดตข้อมูลเมื่อ ${fmtTime(data.fetchedAt)}` : ""),
          el("div", { class: "actions", role: "group", "aria-label": "เลือกช่วงเวลากิจกรรมเว็บจริง" }, ...periodBtns),
          filterStatus,
          stats
            ? el("div", {},
                el("p", { class: "note" },
                  `วิธีอ่านตัวเลข: "ครั้ง" คือจำนวนเหตุการณ์ทั้งหมด ส่วน "session (%)" คือจำนวนเบราว์เซอร์ไม่ระบุตัวตนที่ทำขั้นนั้น เทียบกับ session ที่เริ่มเข้าเว็บ (${baseSessions} session ในช่วงเวลานี้) ช่วยให้เห็นภาพรวมแต่ละขั้นโดยไม่เก็บตัวตนผู้ใช้ (ยังไม่ใช่การผูกบัญชีรายบุคคลข้ามอุปกรณ์)`),
                ...P3_JOURNEY_STAGES.map(([stageTitle, rows]) => el("div", { style: "margin-top:1rem" },
                  el("h3", { style: "margin-bottom:.4rem" }, stageTitle),
                  el("table", {},
                    el("thead", {}, el("tr", {},
                      el("th", {}, "กิจกรรม"),
                      el("th", {}, "ความหมาย (นับเมื่อไร)"),
                      el("th", { class: "num" }, "ครั้ง"),
                      el("th", { class: "num" }, "Session (% ของผู้เริ่มเข้าเว็บ)"))),
                    el("tbody", {}, rows.map(([label, key, desc]) => {
                      const cnt = Number(stats.counts[key] ?? 0);
                      const sess = Number((stats.sessionsBy || {})[key] ?? 0);
                      return el("tr", {},
                        el("td", {}, el("strong", {}, label)),
                        el("td", { class: "note" }, desc),
                        el("td", { class: "num" }, cnt.toLocaleString("th-TH")),
                        el("td", { class: "num" }, pctText(sess)));
                    }))))))
            : el("p", { role: "status" }, "ยังโหลดสถิติกิจกรรมเว็บจริงไม่ได้ กรุณากดเลือกช่วงเวลาเพื่อลองใหม่")),
        el("div", { class: "panel" },
          el("p", { class: "mock-flag" }, "ส่วนที่ 2 · ข้อมูลทดสอบใน Staging (ไม่ใช่ข้อมูลลูกค้าหรือพอร์ตจริงของ Trinity)"),
          el("h2", { style: "margin-top:.4rem" }, "ยอดสะสมปัจจุบันในฐานข้อมูลทดสอบ (hoon-i3-staging)"),
          el("p", { class: "note" }, "ตัวเลขชุดนี้นับจากแถวที่ผู้ทดลองสร้างไว้ในฐานข้อมูล Staging ณ ปัจจุบัน (เมื่อกด 'ลบข้อมูลทั้งหมดของฉัน' ยอดจะลดลงตามจริง)"),
          el("div", { class: "tiles" }, stagingTiles.map(([k, v]) =>
            el("div", { class: "panel tile" }, el("span", { class: "note" }, k), el("strong", {}, v))))),
        el("div", { class: "panel" }, el("h2", { style: "margin-top:0" }, "ทางลัดสำหรับทีม"),
          el("div", { class: "actions" },
            el("a", { class: "button", href: "#/demo/staff" }, "เปิดคิวรับคำขอ Expert Connect (Staging)"),
            el("a", { class: "button secondary", href: "#/review" }, "เปิดคิวตรวจเนื้อหา I3 (Staging)"),
            el("a", { class: "button secondary", href: "#/stats" }, "ดูหน้าสถิติเว็บจริง"))));
    } catch (err) {
      ctx.showError(err, () => render(currentDays, true));
    }
  };
  render("all", false);
}

async function p3Program() {
  const ctx = p2RouteContext(p3Page, "โปรแกรม Start Small (P3 Staging)", "บันทึกความพร้อมและรหัสชวนเพื่อนทดลองลงฐานข้อมูล Staging");
  ctx.showLoading();
  const cfg = await p2Config();
  if (!ctx.active()) return;
  if (!cfg) return demoProgram();
  const render = async (showWait = false) => {
    if (!p2ReadSession()) {
      ctx.showTitled("โปรแกรม Start Small (P3 Staging)", "กรุณาเข้าสู่ระบบเพื่อบันทึกความคืบหน้าและโค้ดชวนเพื่อน", p2LoginCard(cfg, () => render(true)));
      return;
    }
    if (showWait) ctx.showLoading();
    try {
      const p3 = await p2Api("/api/p3/state", "GET", null, ctx.signal);
      if (!ctx.active()) return;
      const prog = p3.program || {};
      const lessons = readStore("hkt-lessons", [], v => Array.isArray(v)).length;
      const practiced = Object.keys(readJournal()).length;
      const steps = [
        [`เรียนบทเรียนสั้นอย่างน้อย 3 บท (บนเบราว์เซอร์นี้ทำแล้ว ${lessons})`, lessons >= 3, "#/learn"],
        [`ฝึกคิดและบันทึกอย่างน้อย 1 โจทย์ (บนเบราว์เซอร์นี้ทำแล้ว ${practiced})`, practiced >= 1, "#/practice"],
        ["ลองคำนวณงบและค่าธรรมเนียม", !!prog.budget_seen, "#/budget"],
      ];
      const joinStatus = el("p", { class: "note", role: "status" }, "");
      const joinBtn = el("button", { type: "button" }, "สมัครโปรแกรม Start Small (ทดสอบ)");
      joinBtn.onclick = () => p2RunAction([joinBtn], joinStatus, "กำลังบันทึกการสมัคร...", async () => {
        await p2Api("/api/p3/program", "POST", { joined: true }, null);
        await render(false);
      }, joinBtn);

      const refStatus = el("p", { class: "note", role: "status" }, "");
      const genBtn = el("button", { type: "button" }, "สร้างโค้ดชวนเพื่อน (ทดสอบ)");
      genBtn.onclick = () => p2RunAction([genBtn], refStatus, "กำลังสร้างโค้ด...", async () => {
        await p2Api("/api/p3/program", "POST", { generateCode: true }, null);
        await render(false);
      }, genBtn);

      const simBtn = el("button", { type: "button", class: "secondary" }, "จำลองว่าเพื่อนเข้ามา 1 คน");
      simBtn.onclick = () => p2RunAction([simBtn], refStatus, "กำลังบันทึกจำนวนเพื่อนจำลอง...", async () => {
        await p2Api("/api/p3/program", "POST", { addFriend: true }, null);
        await render(false);
      }, simBtn);

      ctx.show(
        el("div", { class: "panel" },
          el("p", { class: "mock-flag" }, "ข้อมูลทดลองใน Staging — การกดสมัครในหน้านี้บันทึกเฉพาะสถานะทดสอบ ยังไม่ได้เปิดบริการกับ Trinity จริง"),
          el("h2", { style: "margin-top:0" }, "ความพร้อมของคุณ"),
          el("ul", { class: "items", style: "list-style:none;padding-left:0" }, steps.map(([t, ok, href]) =>
            el("li", {}, ok ? "✓ " : "○ ", el("a", {
              href,
              onclick: href === "#/budget" ? () => { p2Api("/api/p3/program", "POST", { budgetSeen: true }, null).catch(() => {}); } : null,
            }, t)))),
          joinStatus,
          prog.joined ? el("p", { class: "live-flag" }, "บันทึกสถานะสมัคร Start Small ใน Staging แล้ว")
            : el("div", { class: "actions" }, joinBtn)),
        el("div", { class: "panel" },
          el("p", { class: "mock-flag" }, "ฟีเจอร์จำลอง — รหัสและตัวเลขเพื่อนถูกเก็บในฐานทดสอบ Staging ยังไม่มีระบบลิงก์ชวนเพื่อนหรือให้รางวัลจริง"),
          el("h2", { style: "margin-top:0" }, "ชวนเพื่อนเรียนด้วยกัน (จำลองใน Staging)"),
          prog.referral_code
            ? el("div", {},
                el("p", {}, "โค้ดชวนเพื่อนทดสอบของคุณ: ", el("strong", {}, prog.referral_code)),
                el("p", { class: "note" }, `จำนวนเพื่อนจำลองที่กดเพิ่มไว้ใน Staging: ${prog.friends_count || 0} คน (ตัวเลขจากการกดปุ่มจำลองด้านล่าง)`),
                refStatus,
                el("div", { class: "actions" }, simBtn))
            : el("div", {}, refStatus, el("div", { class: "actions" }, genBtn))));
    } catch (err) {
      if (err.status === 401) return render(false);
      ctx.showError(err, () => render(true));
    }
  };
  render(false);
}

async function p3Levels() {
  const ctx = p2RouteContext(p3Page, "หน้าแรกสำหรับลูกค้า 4 ระดับ (P3 Staging)", "ทดลองสลับระดับเพื่อดูการจัดลำดับเนื้อหาและบันทึกระดับที่เลือกไว้ในฐานข้อมูล Staging");
  ctx.showLoading();
  const cfg = await p2Config();
  if (!ctx.active()) return;
  if (!cfg) return demoLevels();
  const render = async (showWait = false) => {
    if (!p2ReadSession()) {
      ctx.showTitled("4 ระดับลูกค้า (P3 Staging)", "กรุณาเข้าสู่ระบบเพื่อบันทึกระดับผู้ใช้ข้ามเครื่อง", p2LoginCard(cfg, () => render(true)));
      return;
    }
    if (showWait) ctx.showLoading();
    try {
      const p3 = await p2Api("/api/p3/state", "GET", null, ctx.signal);
      if (!ctx.active()) return;
      const levelId = (p3.program && p3.program.customer_level) || "free";
      const current = CUSTOMER_LEVELS.find(l => l.id === levelId) || CUSTOMER_LEVELS[0];
      const levelStatus = el("p", { class: "note", role: "status" }, "");
      const tabBtns = CUSTOMER_LEVELS.map((l, i) => {
        const b = el("button", {
          type: "button",
          class: l.id === current.id ? "" : "secondary",
          "aria-pressed": l.id === current.id ? "true" : "false",
        }, `${i + 1}. ${l.name}`);
        b.onclick = () => {
          if (l.id === current.id) return;
          p2RunAction(tabBtns, levelStatus, `กำลังสลับเป็น ${l.name}...`, async () => {
            await p2Api("/api/p3/program", "POST", { customerLevel: l.id }, null);
            await render(false);
          }, b);
        };
        return b;
      });
      ctx.show(
        el("div", { class: "panel" },
          el("p", { class: "mock-flag" }, "ข้อมูลทดลองใน Staging — ระดับที่เลือกไม่ได้ดึงจากสถานะบัญชีจริงของ Trinity ใช้แสดงตัวอย่างการจัดหน้าแรกเท่านั้น"),
          el("div", { class: "level-tabs", role: "group", "aria-label": "เลือกระดับลูกค้า" }, ...tabBtns),
          levelStatus),
        el("div", { class: "panel" },
          el("p", { class: "live-flag" }, `ระดับที่เลือกใน Staging: ${current.name}`),
          el("p", { class: "note" }, current.who),
          el("h2", {}, current.greet),
          el("ol", { class: "items" }, current.blocks.map(([label, href]) => el("li", {}, el("a", { href }, label)))),
          el("div", { class: "actions" }, el("a", { class: "button", href: current.cta[1] }, current.cta[0])),
          el("p", { class: "note" }, "ขั้นต่อไป: ", current.unlock)));
    } catch (err) {
      if (err.status === 401) return render(false);
      ctx.showError(err, () => render(true));
    }
  };
  render(false);
}

const P3_PAGES = {
  portfolio: p3Portfolio,
  dashboard: p3Dashboard,
  program: p3Program,
  levels: p3Levels,
};
