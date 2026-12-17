// P3 ขยายผล (Staging): real Supabase persistence on Vercel Preview.
// Automatically falls back to demo.js (localStorage) on Production where /api/p2/config returns 503.

const P3_SYMBOLS = ["CPALL", "ADVANC", "BJC", "OSP", "MINT"];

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
  const version = routeVersion;
  const showPage = (...args) => { if (version === routeVersion) p3Page(...args); };
  const cfg = await p2Config();
  if (version !== routeVersion) return;
  if (!cfg) return demoPortfolio();
  const render = async () => {
    if (!p2ReadSession()) {
      showPage("พอร์ตของฉัน + บันทึกการลงทุน (P3 Staging)", "กรุณาเข้าสู่ระบบเพื่อบันทึกพอร์ตจำลองคู่กับบันทึกฝึกคิด", p2LoginCard(cfg, render));
      return;
    }
    const [p3, p2] = await Promise.all([p2Api("/api/p3/state"), p2Api("/api/p2/state")]);
    const rows = p3.portfolio || [];
    const journal = Object.entries((p2.workspace && p2.workspace.journal) || readJournal());
    const symIn = el("select", { id: "p3-sym" }, P3_SYMBOLS.map(s => el("option", { value: s }, s)));
    const sharesIn = el("input", { id: "p3-shares", type: "number", min: 1, max: 10000000, value: 100, required: true });
    const noteIn = el("input", { id: "p3-note", type: "text", maxlength: 500, placeholder: "เหตุผลสั้น ๆ ที่ติดตาม/ถือหุ้นนี้" });
    showPage("พอร์ตของฉัน + บันทึกการลงทุน (P3 Staging)", "จัดการหุ้นจำลอง (5 บริษัท) คู่กับบันทึกฝึกคิดจากฐานข้อมูล Staging",
      el("form", { class: "panel", onsubmit: async e => {
        e.preventDefault();
        await p2Api("/api/p3/portfolio", "POST", {
          symbol: symIn.value, shares: Number(sharesIn.value), note: noteIn.value.trim(),
        });
        render();
      } },
        el("h2", { style: "margin-top:0" }, "เพิ่ม / อัปเดตหุ้นจำลอง"),
        el("label", { for: "p3-sym" }, "บริษัท"), symIn,
        el("label", { for: "p3-shares" }, "จำนวนหุ้น (จำลอง)"), sharesIn,
        el("label", { for: "p3-note" }, "โน้ตประกอบ"), noteIn,
        el("div", { class: "actions" }, el("button", { type: "submit" }, "บันทึกพอร์ตจำลอง"))),
      el("div", { class: "panel" }, el("h2", { style: "margin-top:0" }, "พอร์ตจำลองใน Staging"),
        rows.length
          ? el("table", {},
              el("thead", {}, el("tr", {}, el("th", {}, "หุ้น"), el("th", {}, "จำนวน"), el("th", {}, "โน้ต"), el("th", {}, ""))),
              el("tbody", {}, rows.map(r => el("tr", {},
                el("td", {}, el("a", { href: `#/card/${r.symbol.toLowerCase()}` }, r.symbol)),
                el("td", { class: "num" }, r.shares.toLocaleString("th-TH")),
                el("td", {}, r.note || "-"),
                el("td", {}, el("button", { type: "button", class: "secondary", onclick: async () => {
                  await p2Api("/api/p3/portfolio", "POST", { symbol: r.symbol, shares: 0 });
                  render();
                } }, "ลบ"))))))
          : el("p", { class: "note" }, "ยังไม่มีหุ้นในพอร์ตจำลอง ลองเพิ่มด้านบน")),
      el("div", { class: "panel" }, el("h2", { style: "margin-top:0" }, "บันทึกฝึกคิดของคุณ"),
        journal.length
          ? el("ul", { class: "items" }, journal.map(([id, e]) => el("li", {}, el("strong", {}, e.title || id), " ",
              ((e.answer && e.answer.conclusion) || "").slice(0, 120), " ", el("a", { href: `#/practice/${encodeURIComponent(id)}` }, "ทบทวนโจทย์"))))
          : el("p", { class: "note" }, "ยังไม่มีบันทึก ", el("a", { href: "#/practice" }, "ลองฝึกคิดสักข้อ"))));
  };
  render();
}

async function p3Dashboard() {
  const version = routeVersion;
  const showPage = (...args) => { if (version === routeVersion) p3Page(...args); };
  const cfg = await p2Config();
  if (version !== routeVersion) return;
  if (!cfg) return demoDashboard();
  const data = await fetch("/api/p3/dashboard", { headers: { Accept: "application/json" } }).then(r => r.json()).catch(() => ({}));
  const st = data.staging || {};
  const stats = data.stats && data.stats.counts ? data.stats : null;
  const events = [["เริ่มใช้งาน", "trial_start"], ["ค้นหาหุ้น", "stock_search"], ["เปิดการ์ด", "card_open"], ["เรียนจบ", "lesson_complete"], ["เริ่มฝึกคิด", "exercise_start"], ["ฝึกคิดเสร็จ", "exercise_complete"], ["ถาม AI", "ai_question"], ["กดเปิดบัญชี", "eopening_click"]];
  const tiles = [
    ["Workspace ที่ซิงก์", String(st.workspaces || 0)],
    ["คำขอ Expert Connect", `${st.bookings_total || 0} (รอ ${st.bookings_open || 0})`],
    ["โหวตหุ้นถัดไป", String(st.stock_votes || 0)],
    ["รหัส E-Opening", String(st.eopening_intents || 0)],
    ["สมัคร Start Small", String(st.program_joined || 0)],
    ["รายการพอร์ตจำลอง", String(st.portfolio_positions || 0)],
  ];
  showPage("Dashboard ภาพรวมระบบ (P3 Staging)", "ตัวเลขรวมจริงจากฐานข้อมูล Staging (ไม่ระบุตัวตน) พร้อมทางลัดสู่คิวเจ้าหน้าที่",
    el("div", { class: "tiles" }, tiles.map(([k, v]) => el("div", { class: "panel tile" }, el("span", { class: "note" }, k), el("strong", {}, v)))),
    el("div", { class: "panel" }, el("h2", {}, "กิจกรรมบนเว็บจริง"),
      el("p", { class: "note" }, "จำนวนครั้งและ session แบบไม่ระบุตัวตน นับแยกแต่ละกิจกรรม จึงยังสรุปเป็นเส้นทางของแต่ละคนไม่ได้"),
      stats ? el("table", {}, el("thead", {}, el("tr", {}, el("th", {}, "กิจกรรม"), el("th", {}, "ครั้ง"), el("th", {}, "session"))),
        el("tbody", {}, events.map(([label, key]) => el("tr", {}, el("td", {}, label), el("td", {}, String(stats.counts[key] ?? 0)), el("td", {}, String((stats.sessionsBy || {})[key] ?? 0))))))
        : el("p", { role: "status" }, "ยังโหลดสถิติกิจกรรมไม่ได้ กรุณาลองใหม่")),
    el("div", { class: "panel" }, el("h2", { style: "margin-top:0" }, "ทางลัดสำหรับทีม"),
      el("div", { class: "actions" },
        el("a", { class: "button", href: "#/demo/staff" }, "เปิดคิวรับคำขอ Expert Connect"),
        el("a", { class: "button secondary", href: "#/review" }, "เปิดคิวตรวจเนื้อหา I3"),
        el("a", { class: "button secondary", href: "#/stats" }, "ดูสถิติการเข้าชมเว็บจริง"))));
}

async function p3Program() {
  const version = routeVersion;
  const showPage = (...args) => { if (version === routeVersion) p3Page(...args); };
  const cfg = await p2Config();
  if (version !== routeVersion) return;
  if (!cfg) return demoProgram();
  const render = async () => {
    if (!p2ReadSession()) {
      showPage("โปรแกรม Start Small (P3 Staging)", "กรุณาเข้าสู่ระบบเพื่อบันทึกความคืบหน้าและโค้ดชวนเพื่อน", p2LoginCard(cfg, render));
      return;
    }
    const p3 = await p2Api("/api/p3/state");
    const prog = p3.program || {};
    const lessons = readStore("hkt-lessons", [], v => Array.isArray(v)).length;
    const practiced = Object.keys(readJournal()).length;
    const steps = [
      [`เรียนบทเรียนสั้นอย่างน้อย 3 บท (ทำแล้ว ${lessons})`, lessons >= 3, "#/learn"],
      [`ฝึกคิดและบันทึกอย่างน้อย 1 โจทย์ (ทำแล้ว ${practiced})`, practiced >= 1, "#/practice"],
      ["ลองคำนวณงบและค่าธรรมเนียม", !!prog.budget_seen, "#/budget"],
    ];
    showPage("โปรแกรม Start Small (P3 Staging)", "บันทึกความพร้อมและโค้ดชวนเพื่อนลงฐานข้อมูล Staging จริง",
      el("div", { class: "panel" }, el("h2", { style: "margin-top:0" }, "ความพร้อมของคุณ"),
        el("ul", { class: "items", style: "list-style:none;padding-left:0" }, steps.map(([t, ok, href]) =>
          el("li", {}, ok ? "✓ " : "○ ", el("a", { href, onclick: href === "#/budget" ? () => p2Api("/api/p3/program", "POST", { budgetSeen: true }) : null }, t)))),
        prog.joined ? el("p", { class: "live-flag" }, "สมัครโปรแกรมแล้ว (Staging)")
          : el("div", { class: "actions" }, el("button", { type: "button", onclick: async () => {
              await p2Api("/api/p3/program", "POST", { joined: true });
              render();
            } }, "สมัครโปรแกรม Start Small"))),
      el("div", { class: "panel" }, el("h2", { style: "margin-top:0" }, "ชวนเพื่อนเรียนด้วยกัน (Staging)"),
        prog.referral_code
          ? el("div", {}, el("p", {}, "โค้ดชวนเพื่อนของคุณ: ", el("strong", {}, prog.referral_code)),
              el("p", { class: "note" }, `เพื่อนที่เริ่มเรียนด้วยโค้ดนี้: ${prog.friends_count || 0} คน`),
              el("div", { class: "actions" }, el("button", { type: "button", class: "secondary", onclick: async () => {
                await p2Api("/api/p3/program", "POST", { addFriend: true });
                render();
              } }, "จำลองว่าเพื่อนเข้ามา 1 คน")))
          : el("div", { class: "actions" }, el("button", { type: "button", onclick: async () => {
              await p2Api("/api/p3/program", "POST", { generateCode: true });
              render();
            } }, "สร้างโค้ดชวนเพื่อน"))));
  };
  render();
}

async function p3Levels() {
  const version = routeVersion;
  const showPage = (...args) => { if (version === routeVersion) p3Page(...args); };
  const cfg = await p2Config();
  if (version !== routeVersion) return;
  if (!cfg) return demoLevels();
  const render = async () => {
    if (!p2ReadSession()) {
      showPage("4 ระดับลูกค้า (P3 Staging)", "กรุณาเข้าสู่ระบบเพื่อบันทึกระดับผู้ใช้ข้ามเครื่อง", p2LoginCard(cfg, render));
      return;
    }
    const p3 = await p2Api("/api/p3/state");
    const levelId = (p3.program && p3.program.customer_level) || "free";
    const current = CUSTOMER_LEVELS.find(l => l.id === levelId) || CUSTOMER_LEVELS[0];
    showPage("หน้าแรกสำหรับลูกค้า 4 ระดับ (P3 Staging)", "เลือกระดับแล้วบันทึกลงฐานข้อมูล Staging เพื่อเปลี่ยนเส้นทางแนะนำ",
      el("div", { class: "level-tabs", role: "group", "aria-label": "เลือกระดับลูกค้า" },
        CUSTOMER_LEVELS.map((l, i) => el("button", { type: "button", class: l.id === current.id ? "" : "secondary",
          "aria-pressed": l.id === current.id ? "true" : "false",
          onclick: async () => {
            await p2Api("/api/p3/program", "POST", { customerLevel: l.id });
            render();
          } }, `${i + 1}. ${l.name}`))),
      el("div", { class: "panel" },
        el("p", { class: "live-flag" }, `ระดับปัจจุบัน: ${current.name}`),
        el("p", { class: "note" }, current.who),
        el("h2", {}, current.greet),
        el("ol", { class: "items" }, current.blocks.map(([label, href]) => el("li", {}, el("a", { href }, label)))),
        el("div", { class: "actions" }, el("a", { class: "button", href: current.cta[1] }, current.cta[0])),
        el("p", { class: "note" }, "ขั้นต่อไป: ", current.unlock)));
  };
  render();
}

const P3_PAGES = {
  portfolio: p3Portfolio,
  dashboard: p3Dashboard,
  program: p3Program,
  levels: p3Levels,
};
