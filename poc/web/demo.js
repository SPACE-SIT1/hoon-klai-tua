// ตัวอย่างกดได้ของแผน P2–P3 (SiT ตัดสิน 13 ธ.ค. 2569: กรรมการต้องเห็นภาพ ไม่ต้องมีข้อมูลจริง)
// กติกา: ทุกหน้ามีป้าย "ตัวอย่าง · ข้อมูลสมมติ", ไม่ส่งอะไรขึ้นเซิร์ฟเวอร์, ไม่รับข้อมูลส่วนตัวจริง,
// ไม่มีตัวเลขการเงินปลอมของบริษัทจริง, ไม่มีราคาเป้าหมายหรือคำแนะนำซื้อขาย
// โหลดก่อน app.js: ฟังก์ชันในนี้เรียก el(), page() ฯลฯ ของ app.js ตอนเปิดหน้าเท่านั้น

const DEMO_KEYS = ["hkt-demo-login", "hkt-demo-prefs", "hkt-demo-consent-log", "hkt-demo-booking",
  "hkt-demo-review", "hkt-demo-portfolio", "hkt-demo-program", "hkt-demo-votes", "hkt-demo-level"];

function demoBanner(plan) {
  return el("div", { class: "demo-banner", role: "note" },
    el("strong", {}, "ตัวอย่าง · ข้อมูลสมมติ"),
    ` · แผน ${plan} · ยังไม่ทำงานจริง กดได้เพื่อให้เห็นภาพ ไม่ส่งข้อมูลขึ้นเซิร์ฟเวอร์ (เก็บในเบราว์เซอร์นี้เท่านั้น)`);
}

function demoRead(key, fallback) { return readStore(key, fallback, v => v !== null && typeof v === typeof fallback); }
function demoSave(key, value) { localStorage.setItem(key, JSON.stringify(value)); }
function demoPage(plan, title, lead, ...content) {
  page(title, lead, demoBanner(plan), ...content,
    el("p", { class: "note" }, "หน้านี้เป็นตัวอย่างเพื่อสื่อสารแผน ส่วนที่ใช้งานได้จริงดูที่ ", el("a", { href: "#/status" }, "อะไรใช้ได้จริง"),
      " · ", el("a", { href: "#/vision" }, "กลับไปฟีเจอร์ทั้งหมด")));
}
const fmtTime = t => new Date(t).toLocaleString("th-TH", { dateStyle: "medium", timeStyle: "short" });

// ---------- 1) สมัครสมาชิก / เข้าสู่ระบบ ----------
function demoAccount() {
  const render = () => {
    const user = demoRead("hkt-demo-login", {});
    const watch = readWatch(), journal = Object.keys(readJournal()).length;
    const body = user.name
      ? el("div", { class: "panel" },
          el("p", {}, "เข้าสู่ระบบแล้ว: ", el("strong", {}, user.name), ` (${user.email})`),
          el("p", { class: "note" }, `เมื่อเปิดใช้จริง พื้นที่ของฉันจะซิงก์ข้ามเครื่อง: ติดตาม ${watch.length} หุ้น · บันทึกฝึกคิด ${journal} รายการ (นับจากเบราว์เซอร์นี้)`),
          el("ul", { class: "items" },
            el("li", {}, "ซิงก์ล่าสุด (สมมติ): ", fmtTime(user.at)),
            el("li", {}, "อุปกรณ์ที่เชื่อม (สมมติ): เบราว์เซอร์นี้, iPhone ตัวอย่าง")),
          el("div", { class: "actions" },
            el("a", { class: "button", href: "#/workspace" }, "ไปพื้นที่ของฉัน →"),
            el("a", { class: "button secondary", href: "#/demo/alerts" }, "ตั้งค่าการแจ้งเตือน"),
            el("button", { type: "button", class: "secondary", onclick: () => { localStorage.removeItem("hkt-demo-login"); render(); } }, "ออกจากระบบ")))
      : el("form", { class: "panel", onsubmit: e => {
            e.preventDefault();
            demoSave("hkt-demo-login", { name: "ผู้ใช้ตัวอย่าง", email: "demo@example.com", at: Date.now() }); render();
          } },
          el("label", { for: "d-email" }, "อีเมล (บัญชีตัวอย่าง กรอกไว้ให้แล้ว)"),
          el("input", { id: "d-email", value: "demo@example.com", readonly: true }),
          el("label", { for: "d-pass" }, "รหัสผ่าน (ตัวอย่าง)"),
          el("input", { id: "d-pass", type: "password", value: "demo-demo", readonly: true, autocomplete: "off" }),
          el("p", { class: "note" }, "ตัวอย่างนี้ไม่รับอีเมลหรือรหัสผ่านจริง ช่องถูกล็อกไว้ และไม่มีการส่งข้อมูลออกจากเครื่อง"),
          el("div", { class: "actions" },
            el("button", { type: "submit" }, "เข้าสู่ระบบด้วยบัญชีตัวอย่าง"),
            el("button", { type: "submit", class: "secondary" }, "สมัครด้วย LINE (ตัวอย่าง)")));
    demoPage("P2", "สมาชิกหุ้นใกล้ตัว", "สมัครฟรีเพื่อเก็บพื้นที่ของฉันข้ามเครื่อง ตอนนี้ทุกอย่างใช้ได้โดยไม่ต้องสมัคร", body,
      el("div", { class: "box forecast" }, el("h3", {}, "เมื่อเปิดใช้จริงต้องมี"),
        el("ul", {}, el("li", {}, "ความยินยอมตาม PDPA และนโยบายความเป็นส่วนตัวที่ Trinity อนุมัติ"),
          el("li", {}, "ลบบัญชีและข้อมูลทั้งหมดได้เองทุกเมื่อ"), el("li", {}, "ไม่ผูกกับการเปิดบัญชีซื้อขาย"))));
  };
  render();
}

// ---------- 2) ตั้งค่าการแจ้งเตือน + ความยินยอม PDPA ----------
const ALERT_CHANNELS = [["web", "แจ้งบนเว็บเมื่อกลับมา"], ["line", "LINE"], ["email", "อีเมล"]];
const ALERT_TOPICS = [["research", "บทวิเคราะห์ใหม่ของหุ้นที่ติดตาม"], ["earnings", "วันประกาศงบของหุ้นที่ติดตาม"],
  ["lesson", "บทเรียนหรือโจทย์ฝึกคิดใหม่"], ["evolution", "มุมมองนักวิเคราะห์เปลี่ยน (Research Evolution)"]];

function demoAlerts() {
  const prefs = demoRead("hkt-demo-prefs", { research: true, freq: "weekly" });
  const log = demoRead("hkt-demo-consent-log", []);
  const out = el("div", {});
  const save = (key, value) => {
    prefs[key] = value; demoSave("hkt-demo-prefs", prefs);
    if (ALERT_CHANNELS.some(([k]) => k === key)) {
      log.unshift({ at: Date.now(), text: `${value ? "ให้" : "ถอน"}ความยินยอมช่องทาง ${ALERT_CHANNELS.find(([k]) => k === key)[1]}` });
      demoSave("hkt-demo-consent-log", log.slice(0, 20));
    }
    draw();
  };
  const toggle = ([key, label]) => el("label", { class: "check" },
    el("input", { type: "checkbox", checked: !!prefs[key], onchange: e => save(key, e.target.checked) }), el("span", {}, label));
  const draw = () => {
    const channels = ALERT_CHANNELS.filter(([k]) => prefs[k]).map(([, l]) => l);
    const topics = ALERT_TOPICS.filter(([k]) => prefs[k]).map(([, l]) => l);
    out.replaceChildren(...[
      el("div", { class: "panel" }, el("h2", { style: "margin-top:0" }, "ตัวอย่างการแจ้งเตือนที่คุณจะได้รับ"),
        channels.length && topics.length
          ? el("div", { class: "mock-screen" },
              el("p", {}, el("strong", {}, "หุ้นใกล้ตัว"), ` · ${channels.join(", ")} · ${prefs.freq === "daily" ? "รายวัน" : "รายสัปดาห์"}`),
              el("p", {}, "มีบทวิเคราะห์ CPALL ฉบับใหม่ (ตัวอย่าง) ลองดูว่ามุมมองเปลี่ยนจากฉบับก่อนอย่างไร → ", el("a", { href: "#/evolution" }, "Research Evolution")),
              el("p", { class: "note" }, "ข้อความแจ้งเตือนจะไม่มีราคาเป้าหมายหรือคำแนะนำซื้อขาย"))
          : el("p", { class: "note" }, "ยังไม่ได้เลือกช่องทางหรือหัวข้อ จะไม่มีการแจ้งเตือนใด ๆ")),
      el("div", { class: "panel" }, el("h2", { style: "margin-top:0" }, "บันทึกความยินยอม (ตัวอย่าง)"),
        log.length ? el("ul", { class: "items" }, log.map(x => el("li", {}, `${fmtTime(x.at)} · ${x.text}`)))
          : el("p", { class: "note" }, "ยังไม่มีรายการ ลองเปิดหรือปิดช่องทางด้านบน")),
    ]);
  };
  demoPage("P2", "ตั้งค่าการแจ้งเตือนและความยินยอม", "แจ้งเตือนเฉพาะคนที่ยินยอม เลือกเองได้ว่าจะรับเรื่องอะไร ทางไหน และถอนได้ทุกเมื่อ",
    el("div", { class: "panel" },
      el("h2", { style: "margin-top:0" }, "ช่องทาง (ต้องยินยอมก่อน ปิดไว้ทั้งหมดจนกว่าคุณจะเปิดเอง)"), ALERT_CHANNELS.map(toggle),
      el("h2", {}, "หัวข้อ"), ALERT_TOPICS.map(toggle),
      el("label", { for: "d-freq" }, "ความถี่"),
      el("select", { id: "d-freq", onchange: e => save("freq", e.target.value) },
        el("option", { value: "weekly", selected: prefs.freq !== "daily" }, "สรุปรายสัปดาห์"),
        el("option", { value: "daily", selected: prefs.freq === "daily" }, "รายวัน")),
      el("div", { class: "actions" }, el("button", { type: "button", class: "secondary", onclick: () => {
        ALERT_CHANNELS.forEach(([k]) => { if (prefs[k]) save(k, false); });
      } }, "ถอนความยินยอมทุกช่องทาง"))),
    out);
  draw();
}

// ---------- 3) Expert Connect ----------
function demoExpert() {
  const topics = ["อยากเข้าใจบทวิเคราะห์ CPALL มากขึ้น", "ขั้นตอนเปิดบัญชีและเอกสาร", "เริ่มต้นด้วยงบน้อยหรือ Odd Lot"];
  const slots = ["วันจันทร์ 10:00–10:30", "วันพุธ 14:00–14:30", "วันศุกร์ 19:00–19:30 (ออนไลน์)"];
  const render = () => {
    const booking = demoRead("hkt-demo-booking", {});
    if (booking.id) {
      demoPage("P2", "นัดคุยกับผู้เชี่ยวชาญ", "ตัวอย่างการนัดหมาย",
        el("div", { class: "panel" }, el("p", { class: "live-flag" }, "จองแล้ว (สมมติ)"),
          el("dl", { class: "mock-grid", style: "margin-top:.6rem" },
            el("dt", {}, "หมายเลขนัด"), el("dd", {}, booking.id),
            el("dt", {}, "หัวข้อ"), el("dd", {}, booking.topic),
            el("dt", {}, "เวลา"), el("dd", {}, booking.slot),
            el("dt", {}, "ผู้เชี่ยวชาญ"), el("dd", {}, "เจ้าหน้าที่ Trinity (ตัวอย่าง)")),
          el("p", { class: "note" }, "เมื่อเปิดใช้จริง ระบบจะส่งสรุปสิ่งที่คุณศึกษาไว้ (ถ้าคุณยินยอม) ให้เจ้าหน้าที่ก่อนคุย เช่น หุ้นที่ติดตามและโจทย์ที่ฝึกคิดแล้ว"),
          el("div", { class: "actions" }, el("button", { type: "button", class: "secondary", onclick: () => {
            localStorage.removeItem("hkt-demo-booking"); render(); } }, "ยกเลิกนัด"))));
      return;
    }
    const form = el("form", { class: "panel", onsubmit: e => {
      e.preventDefault();
      const f = new FormData(form);
      demoSave("hkt-demo-booking", { id: "DEMO-" + Math.random().toString(36).slice(2, 6).toUpperCase(), topic: f.get("topic"), slot: f.get("slot") });
      render();
    } },
      el("fieldset", {}, el("legend", {}, "อยากคุยเรื่องอะไร"),
        topics.map((t, i) => el("label", { class: "check" }, el("input", { type: "radio", name: "topic", value: t, checked: i === 0 }), el("span", {}, t)))),
      el("fieldset", {}, el("legend", {}, "เวลาที่สะดวก (สมมติ)"),
        slots.map((s, i) => el("label", { class: "check" }, el("input", { type: "radio", name: "slot", value: s, checked: i === 0 }), el("span", {}, s)))),
      el("p", { class: "note" }, "ตัวอย่างนี้ไม่ถามชื่อหรือเบอร์โทร ถ้าอยากคุยจริงตอนนี้ ใช้ ", el("a", { href: "#/start" }, "ช่องทางติดต่อทางการของ Trinity")),
      el("div", { class: "actions" }, el("button", { type: "submit" }, "จองเวลา (ตัวอย่าง)")));
    demoPage("P2", "นัดคุยกับผู้เชี่ยวชาญ (Expert Connect)", "เมื่อศึกษาเองมาระดับหนึ่งแล้ว นัดคุยกับเจ้าหน้าที่ได้โดยไม่ต้องเริ่มอธิบายใหม่", form);
  };
  render();
}

// ---------- 4) หน้าอนุมัติเนื้อหาสำหรับนักวิเคราะห์ ----------
const REVIEW_QUEUE = [
  ["card-cpall", "Research Card CPALL", "สรุปธุรกิจ ผลจริง ประมาณการ และความเสี่ยง พร้อมเลขหน้า", "#/card/cpall"],
  ["ex-sssg", "เฉลยโจทย์ฝึกคิด: ยอดขายสาขาเดิมกลับมาเป็นบวก", "เหตุผลจากบทวิเคราะห์ 3 ข้อ และจุดที่คนมักมองข้าม", "#/practice/cpall-sssg-trend"],
  ["evo-cpall", "Research Evolution CPALL พ.ค. → พ.ย. 2569", "สรุปการเปลี่ยนแปลง 4 หัวข้อ", "#/evolution"],
];

function demoAnalyst() {
  const state = demoRead("hkt-demo-review", {});
  const render = () => {
    const pending = REVIEW_QUEUE.filter(([id]) => !state[id] || state[id].status === "changes");
    demoPage("P2", "คิวอนุมัติเนื้อหา (สำหรับนักวิเคราะห์ Trinity)",
      "เนื้อหาที่ AI และทีมเตรียมไว้ต้องผ่านนักวิเคราะห์ก่อนขึ้นเว็บ ตอนนี้เนื้อหาจริงบนเว็บตรวจโดยทีม PerfectFamily",
      el("p", { style: "margin-top:1rem;font-weight:700" }, `รออนุมัติ ${pending.length} จาก ${REVIEW_QUEUE.length} รายการ`),
      REVIEW_QUEUE.map(([id, title, note, href]) => {
        const s = state[id] || {};
        const comment = el("textarea", { rows: 2, "aria-label": `ความเห็นสำหรับ ${title}`, placeholder: "ความเห็นถึงทีม (ตัวอย่าง)" });
        const act = status => { state[id] = { status, comment: comment.value.slice(0, 300), at: Date.now() }; demoSave("hkt-demo-review", state); render(); };
        return el("div", { class: "panel" },
          el("h2", { style: "margin-top:0" }, title), el("p", { class: "note" }, note, " · ", el("a", { href }, "ดูเนื้อหา")),
          s.status === "approved" ? el("p", { class: "live-flag" }, `อนุมัติแล้ว · ${fmtTime(s.at)} · นักวิเคราะห์ตัวอย่าง`)
            : s.status === "changes" ? el("p", { class: "mock-flag" }, `ส่งกลับให้แก้ · ${fmtTime(s.at)}`) : el("p", { class: "mock-flag" }, "รอตรวจ"),
          s.comment ? el("p", { class: "note" }, `ความเห็น: ${s.comment}`) : null,
          s.status === "approved"
            ? el("div", { class: "actions" }, el("button", { type: "button", class: "secondary", onclick: () => { delete state[id]; demoSave("hkt-demo-review", state); render(); } }, "ยกเลิกการอนุมัติ"))
            : el("div", {}, comment, el("div", { class: "actions" },
                el("button", { type: "button", onclick: () => act("approved") }, "อนุมัติ"),
                el("button", { type: "button", class: "secondary", onclick: () => act("changes") }, "ส่งกลับให้แก้"))));
      }),
      el("div", { class: "box forecast" }, el("h3", {}, "กติกาที่ระบบจริงจะบังคับ"),
        el("ul", {}, el("li", {}, "เนื้อหาที่ยังไม่อนุมัติจะไม่แสดงต่อผู้ใช้"), el("li", {}, "เก็บประวัติว่าใครอนุมัติ เมื่อไร และแก้อะไร"),
          el("li", {}, "ไม่แสดงราคาเป้าหมายหรือคำแนะนำซื้อขาย เว้นแต่ Trinity อนุญาต"))));
  };
  render();
}

// ---------- 5) เชื่อมพอร์ต + Journal ผูกพอร์ต ----------
function demoPortfolio() {
  const render = () => {
    const p = demoRead("hkt-demo-portfolio", {});
    const journal = Object.entries(readJournal());
    const body = !p.linked
      ? el("div", { class: "panel" },
          el("p", {}, "เชื่อมบัญชี Trinity เพื่อดูหุ้นที่ถืออยู่คู่กับเหตุผลที่คุณบันทึกไว้ตอนศึกษา"),
          el("div", { class: "actions" }, el("button", { type: "button", onclick: () => { demoSave("hkt-demo-portfolio", { linked: true, at: Date.now() }); render(); } },
            "เชื่อมบัญชีตัวอย่าง")),
          el("p", { class: "note" }, "ตัวอย่างนี้ไม่ถามเลขบัญชีหรือรหัสผ่าน เมื่อเปิดใช้จริงจะเชื่อมผ่านระบบยืนยันตัวตนของ Trinity เท่านั้น และอ่านได้อย่างเดียว"))
      : el("div", {},
          el("div", { class: "panel" }, el("h2", { style: "margin-top:0" }, "พอร์ตสมมติ"),
            el("p", { class: "note" }, "จำนวนหุ้นและต้นทุนเป็นตัวเลขสมมติทั้งหมด ไม่ใช่ราคาตลาดจริง"),
            el("table", {}, el("thead", {}, el("tr", {}, el("th", {}, "หุ้น"), el("th", {}, "จำนวน (สมมติ)"), el("th", {}, "บันทึกเหตุผล"))),
              el("tbody", {}, el("tr", {}, el("td", {}, el("a", { href: "#/card/cpall" }, "CPALL")), el("td", { class: "num" }, "100"),
                el("td", {}, journal.length ? `${journal.length} รายการ` : "ยังไม่มี"))))),
          el("div", { class: "panel" }, el("h2", { style: "margin-top:0" }, "ทำไมถึงสนใจ CPALL (จากบันทึกฝึกคิดของคุณ)"),
            journal.length
              ? el("ul", { class: "items" }, journal.map(([id, e]) => el("li", {}, el("strong", {}, e.title), " · ",
                  (e.answer.conclusion || "").slice(0, 120), " ", el("a", { href: `#/practice/${encodeURIComponent(id)}` }, "ทบทวนโจทย์"))))
              : el("p", { class: "note" }, "ยังไม่มีบันทึก ", el("a", { href: "#/practice" }, "ลองฝึกคิดสักข้อ"), " แล้วกดบันทึก จะมาแสดงตรงนี้"),
            el("p", { class: "note" }, "ระบบจริงจะชวนทบทวนเหตุผลเดิมเมื่อมีบทวิเคราะห์ใหม่ ไม่ได้บอกให้ซื้อเพิ่มหรือขาย")),
          el("div", { class: "actions" }, el("button", { type: "button", class: "secondary", onclick: () => { localStorage.removeItem("hkt-demo-portfolio"); render(); } }, "ยกเลิกการเชื่อม")));
    demoPage("P3", "พอร์ตของฉัน + บันทึกการลงทุน", "ดูหุ้นที่ถือคู่กับเหตุผลที่เคยคิดไว้ เพื่อทบทวนด้วยตัวเอง", body);
  };
  render();
}

// ---------- 6) Dashboard สำหรับทีม Trinity ----------
function demoDashboard() {
  const funnel = [["เริ่มใช้งาน", 1000], ["เปิด Research Card", 720], ["ถาม AI", 410], ["ฝึกคิดจบ", 260], ["ดูบริการ Trinity", 140], ["กดไปเปิดบัญชี", 38]];
  const tiles = [["ผู้ใช้ใหม่ 30 วัน", "1,000"], ["ฝึกคิดจบ", "26%"], ["คะแนนหลังทำโจทย์ดีขึ้น", "+0.6 ข้อ"], ["แจ้งคำตอบ AI ผิด", "7"]];
  demoPage("P3", "Dashboard สำหรับทีม Trinity", "ภาพรวมว่าผู้ใช้เรียนรู้และเดินทางไปถึงบริการแค่ไหน ตัวเลขทั้งหมดในหน้านี้เป็นตัวเลขสมมติ",
    el("div", { class: "tiles" }, tiles.map(([k, v]) => el("div", { class: "panel tile" }, el("span", { class: "note" }, k), el("strong", {}, v)))),
    el("div", { class: "panel" }, el("h2", { style: "margin-top:0" }, "เส้นทางผู้ใช้ (สมมติ)"),
      funnel.map(([k, v]) => el("div", { class: "bar-row" }, el("span", {}, k),
        el("span", { class: "bar", style: `width:${Math.max(4, v / 10)}%` }), el("span", { class: "num" }, v.toLocaleString("th-TH"))))),
    el("div", { class: "panel" }, el("h2", { style: "margin-top:0" }, "หัวข้อที่ผู้ใช้ถามบ่อย (สมมติ)"),
      el("ol", { class: "items" }, ["CPALL ทำธุรกิจอะไร", "กำไรโตเพราะอะไร", "SSSG คืออะไร", "ความเสี่ยงมีอะไรบ้าง"].map(x => el("li", {}, x)))),
    el("p", {}, "ตัวเลขจริงที่เว็บนี้เก็บอยู่ตอนนี้ (ไม่ระบุตัวตน) ดูได้ที่ ", el("a", { href: "#/stats" }, "สถิติการใช้งาน →")));
}

// ---------- 7) Start Small / Odd Lot / ชวนเพื่อน ----------
function demoProgram() {
  const render = () => {
    const prog = demoRead("hkt-demo-program", {});
    const lessons = readStore("hkt-lessons", [], v => Array.isArray(v)).length;
    const practiced = Object.keys(readJournal()).length;
    const steps = [[`เรียนบทเรียนสั้นอย่างน้อย 3 บท (ทำแล้ว ${lessons})`, lessons >= 3, "#/learn"],
      [`ฝึกคิดและบันทึกอย่างน้อย 1 โจทย์ (ทำแล้ว ${practiced})`, practiced >= 1, "#/practice"],
      ["ลองคำนวณงบและค่าธรรมเนียม", !!prog.budgetSeen, "#/budget"]];
    const ready = steps.every(s => s[1]);
    demoPage("P3", "โปรแกรม Start Small", "เริ่มจากความเข้าใจก่อน แล้วค่อยเริ่มด้วยเงินจำนวนน้อยที่สบายใจ ไม่มีการเร่งให้ลงทุน",
      el("div", { class: "panel" }, el("h2", { style: "margin-top:0" }, "ความพร้อมของคุณ (นับจากที่ทำจริงในเบราว์เซอร์นี้)"),
        el("ul", { class: "items", style: "list-style:none;padding-left:0" }, steps.map(([t, ok, href]) => el("li", {}, ok ? "✓ " : "○ ", el("a", { href, onclick: href === "#/budget" ? () => { prog.budgetSeen = true; demoSave("hkt-demo-program", prog); } : null }, t)))),
        prog.joined ? el("p", { class: "live-flag" }, "สมัครโปรแกรมแล้ว (สมมติ)")
          : el("div", { class: "actions" }, el("button", { type: "button", class: ready ? "" : "secondary",
              onclick: () => { prog.joined = true; demoSave("hkt-demo-program", prog); render(); } }, ready ? "สมัครโปรแกรม (ตัวอย่าง)" : "สมัครไว้ก่อน (ตัวอย่าง)"))),
      el("div", { class: "panel" }, el("h2", { style: "margin-top:0" }, "Odd Lot คืออะไร"),
        el("p", {}, "การซื้อหุ้นไม่ครบ 100 หุ้น (1 หน่วยการซื้อขาย) ช่วยให้เริ่มด้วยเงินน้อยได้ แต่ต้องดูค่าธรรมเนียมขั้นต่ำด้วย"),
        el("div", { class: "actions" }, el("a", { class: "button secondary", href: "#/budget", onclick: () => { prog.budgetSeen = true; demoSave("hkt-demo-program", prog); } }, "ลองคำนวณใน Budget Explorer →"))),
      el("div", { class: "panel" }, el("h2", { style: "margin-top:0" }, "ชวนเพื่อนเรียนด้วยกัน (ตัวอย่าง)"),
        prog.code
          ? el("div", {}, el("p", {}, "โค้ดชวนเพื่อนของคุณ: ", el("strong", {}, prog.code)),
              el("p", { class: "note" }, `เพื่อนที่เริ่มเรียนด้วยโค้ดนี้ (สมมติ): ${prog.friends || 0} คน`),
              el("div", { class: "actions" }, el("button", { type: "button", class: "secondary", onclick: () => {
                prog.friends = (prog.friends || 0) + 1; demoSave("hkt-demo-program", prog); render(); } }, "จำลองว่าเพื่อนเข้ามา 1 คน")))
          : el("div", { class: "actions" }, el("button", { type: "button", onclick: () => {
              prog.code = "HKT-" + Math.random().toString(36).slice(2, 7).toUpperCase(); demoSave("hkt-demo-program", prog); render(); } }, "สร้างโค้ดชวนเพื่อน")),
        el("p", { class: "note" }, "ของรางวัลและเงื่อนไขจริงต้องให้ Trinity กำหนดและผ่านการตรวจด้าน Compliance ก่อน")));
  };
  render();
}

// ---------- 8) เพิ่มหุ้นตัวอื่น ----------
const NEXT_STOCKS = [
  ["cpaxt", "แม็คโคร / โลตัส", "CPAXT"], ["bjc", "บิ๊กซี", "BJC"], ["or", "คาเฟ่ อเมซอน", "OR"], ["true", "ทรู", "TRUE"],
];
const PIPELINE = ["รวบรวมรายงานสาธารณะ", "AI ร่างการ์ดพร้อมเลขหน้า", "นักวิเคราะห์ตรวจและอนุมัติ", "เปิดให้ใช้งาน"];

function demoStocks() {
  const votes = demoRead("hkt-demo-votes", {});
  const render = () => demoPage("P2", "หุ้นตัวถัดไป", "ตอนนี้มีข้อมูลจริงเฉพาะ CPALL หุ้นตัวอื่นจะเพิ่มด้วยขั้นตอนเดียวกัน หน้านี้ไม่มีตัวเลขการเงินของบริษัทเหล่านี้",
    el("div", { class: "panel" }, el("h2", { style: "margin-top:0" }, "ขั้นตอนเพิ่มหุ้น"),
      el("ol", { class: "items" }, PIPELINE.map((s, i) => el("li", {}, s, i === 2 ? " ← ทุกการ์ดต้องผ่านขั้นนี้" : "")))),
    NEXT_STOCKS.map(([id, brand, ticker], i) => el("div", { class: "panel" },
      el("h2", { style: "margin-top:0" }, `${brand} → ${ticker}`),
      el("p", { class: "mock-flag" }, `สถานะสมมติ: ${PIPELINE[i % 2]}`),
      el("p", { class: "note" }, `อยากให้เพิ่มแล้ว ${votes[id] ? "1 (คุณ)" : "0"} เสียงจากเบราว์เซอร์นี้`),
      el("div", { class: "actions" }, el("button", { type: "button", class: votes[id] ? "secondary" : "", onclick: () => {
        votes[id] = !votes[id]; demoSave("hkt-demo-votes", votes); render(); } }, votes[id] ? "ยกเลิกโหวต" : "อยากให้เพิ่มตัวนี้")))),
    el("div", { class: "actions" }, el("a", { class: "button", href: "#/card/cpall" }, "ดู CPALL ที่ใช้ได้จริง →")));
  render();
}

// ---------- 9) 4 ระดับลูกค้า + หน้าแรกที่เปลี่ยนตามระดับ (Dynamic Home) ----------
const CUSTOMER_LEVELS = [
  { id: "free", name: "Free User", who: "ยังไม่มีบัญชีกับ Trinity ใช้หุ้นใกล้ตัวฟรี",
    greet: "สวัสดี มาเริ่มจากแบรนด์ที่คุณใช้ทุกวันกัน",
    blocks: [["ค้นหุ้นจากแบรนด์", "#/"], ["การ์ด CPALL แบบมือใหม่", "#/card/cpall"], ["บทเรียนสั้น 2 นาที", "#/learn"], ["ฝึกคิดข้อแรก", "#/practice"]],
    cta: ["อยากเริ่มจริง? ดูขั้นตอนเปิดบัญชี", "#/start"], unlock: "เปิดบัญชีกับ Trinity เพื่อไปขั้น Trinity Customer" },
  { id: "customer", name: "Trinity Customer", who: "มีบัญชีกับ Trinity แล้ว แต่ยังไม่ค่อยได้ซื้อขาย",
    greet: "ยินดีต้อนรับลูกค้า Trinity (สมมติ) มีบทวิเคราะห์ใหม่ 2 ฉบับตั้งแต่ครั้งก่อน",
    blocks: [["มีอะไรใหม่ตั้งแต่ครั้งก่อน", "#/"], ["บทวิเคราะห์เปลี่ยนไปอย่างไร", "#/evolution"], ["ฝึกคิด: ผลจริงกับประมาณการ", "#/practice/cpall-2026-forecast"], ["นัดคุยกับเจ้าหน้าที่", "#/demo/expert"]],
    cta: ["ลองคำนวณงบก่อนซื้อครั้งแรก", "#/budget"], unlock: "ทำโจทย์ฝึกคิดครบ 3 ข้อ เพื่อไปขั้น Trinity Starter" },
  { id: "starter", name: "Trinity Starter", who: "เริ่มซื้อขายด้วยเงินน้อย อยากสร้างนิสัยการลงทุน",
    greet: "เดือนนี้คุณบันทึกเหตุผลการลงทุนแล้ว 3 ครั้ง (สมมติ)",
    blocks: [["บันทึกการลงทุนของฉัน", "#/workspace"], ["พอร์ตตัวอย่าง + เหตุผลที่บันทึก", "#/demo/portfolio"], ["ทบทวนศัพท์ Flashcard", "#/flashcards"], ["โปรแกรม Start Small", "#/demo/program"]],
    cta: ["ตั้งค่าการแจ้งเตือนบทวิเคราะห์", "#/demo/alerts"], unlock: "ลงทุนต่อเนื่องและทบทวนบันทึก เพื่อไปขั้น Trinity Investor" },
  { id: "investor", name: "Trinity Investor", who: "ลงทุนสม่ำเสมอ อยากเจาะลึกและติดตามหลายบริษัท",
    greet: "หุ้นที่คุณติดตาม 4 ตัวมีอัปเดต 1 รายการ (สมมติ)",
    blocks: [["หุ้นที่ติดตาม + อัปเดต", "#/workspace"], ["บทวิเคราะห์เปลี่ยนไปอย่างไร", "#/evolution"], ["หุ้นตัวถัดไปที่จะเพิ่ม", "#/demo/stocks"], ["นัดคุยกับผู้เชี่ยวชาญ", "#/demo/expert"]],
    cta: ["ชวนเพื่อนมาเริ่มเรียนรู้", "#/demo/program"], unlock: "ระดับสูงสุดในตัวอย่างนี้" },
];

function demoLevels() {
  const render = () => {
    const current = CUSTOMER_LEVELS.find(l => l.id === demoRead("hkt-demo-level", "free")) || CUSTOMER_LEVELS[0];
    demoPage("P2–P3", "4 ระดับลูกค้า · หน้าแรกเปลี่ยนตามระดับ", "เลือกระดับเพื่อดูว่าหน้าแรกจะเรียงเนื้อหาและปุ่มชวนทำต่อแตกต่างกันอย่างไร ระดับจริงต้องใช้ข้อมูลบัญชีจาก Trinity จึงยังเป็นตัวอย่าง",
      el("div", { class: "level-tabs", role: "group", "aria-label": "เลือกระดับลูกค้าตัวอย่าง" },
        CUSTOMER_LEVELS.map((l, i) => el("button", { type: "button", class: l.id === current.id ? "" : "secondary",
          "aria-pressed": l.id === current.id ? "true" : "false",
          onclick: () => { demoSave("hkt-demo-level", l.id); render(); } }, `${i + 1}. ${l.name}`))),
      el("div", { class: "panel" },
        el("p", { class: "mock-flag" }, `ตัวอย่างหน้าแรกของ ${current.name}`),
        el("p", { class: "note" }, current.who),
        el("h2", {}, current.greet),
        el("ol", { class: "items" }, current.blocks.map(([label, href]) => el("li", {}, el("a", { href }, label)))),
        el("div", { class: "actions" }, el("a", { class: "button", href: current.cta[1] }, `${current.cta[0]} →`)),
        el("p", { class: "note" }, "ขั้นต่อไป: ", current.unlock)),
      el("div", { class: "box forecast" }, el("h3", {}, "เมื่อเปิดใช้จริงต้องมี"),
        el("ul", {}, el("li", {}, "สิทธิ์ใช้ข้อมูลสถานะบัญชีจาก Trinity และความยินยอมของลูกค้า"),
          el("li", {}, "ทุกระดับเห็นข้อมูลและคำเตือนความเสี่ยงชุดเดียวกัน ระดับเปลี่ยนแค่ลำดับเนื้อหาและปุ่มชวนทำต่อ"),
          el("li", {}, "ไม่มีการเสนอขายหรือแนะนำหุ้นรายตัวตามระดับ"))),
      el("p", { class: "note" }, "ส่วนที่ใช้ได้จริงแล้ว: หน้าแรกแนะนำเส้นทางจากคำตอบ ", el("a", { href: "#/onboarding" }, "Onboarding 4 ข้อ"),
        " ซึ่งเก็บไว้ในเบราว์เซอร์นี้เท่านั้น"));
  };
  render();
}

const DEMO_PAGES = {
  account: demoAccount, alerts: demoAlerts, expert: demoExpert, analyst: demoAnalyst,
  portfolio: demoPortfolio, dashboard: demoDashboard, program: demoProgram, stocks: demoStocks, levels: demoLevels,
};

// การ์ดในหน้าฟีเจอร์ทั้งหมด
function demoCard(title, why, href, label) {
  return el("article", { class: "mock" },
    el("p", { class: "mock-flag" }, "ตัวอย่าง · ข้อมูลสมมติ"),
    el("h3", {}, title), el("p", { class: "note" }, why),
    el("div", { class: "actions" }, el("a", { class: "button secondary", href }, label)));
}

const DEMO_LIST = [
  ["P2–P3", "4 ระดับลูกค้า + หน้าแรกเปลี่ยนตามระดับ", "Free User → Trinity Customer → Trinity Starter → Trinity Investor แต่ละระดับเห็นหน้าแรกต่างกัน", "#/demo/levels", "ลองสลับระดับ →"],
  ["P2", "สมาชิก + ซิงก์ข้ามเครื่อง", "เข้าสู่ระบบด้วยบัญชีตัวอย่าง เห็นว่าพื้นที่ของฉันจะตามไปทุกเครื่อง", "#/demo/account", "ลองเข้าสู่ระบบ →"],
  ["P2", "แจ้งเตือน + ความยินยอม PDPA", "เลือกช่องทางและหัวข้อ ถอนความยินยอมได้ มีบันทึกความยินยอม", "#/demo/alerts", "ตั้งค่าการแจ้งเตือน →"],
  ["P2", "Expert Connect", "เลือกหัวข้อและเวลาเพื่อนัดคุยกับเจ้าหน้าที่", "#/demo/expert", "ลองจองเวลา →"],
  ["P2", "คิวอนุมัติสำหรับนักวิเคราะห์", "อนุมัติหรือส่งกลับเนื้อหาก่อนขึ้นเว็บ", "#/demo/analyst", "เปิดคิวอนุมัติ →"],
  ["P2", "เพิ่มหุ้นตัวอื่น", "ขั้นตอนเพิ่มหุ้นและโหวตหุ้นที่อยากให้มีต่อ", "#/demo/stocks", "ดูหุ้นตัวถัดไป →"],
  ["P3", "พอร์ต + บันทึกการลงทุน", "เชื่อมพอร์ตสมมติ แล้วเห็นเหตุผลที่บันทึกไว้คู่กัน", "#/demo/portfolio", "ลองเชื่อมพอร์ต →"],
  ["P3", "Dashboard สำหรับ Trinity", "ภาพรวมการเรียนรู้และเส้นทางสู่บริการ", "#/demo/dashboard", "ดู Dashboard →"],
  ["P3", "Start Small / Odd Lot / ชวนเพื่อน", "เช็กความพร้อมจากสิ่งที่ทำจริง สมัครโปรแกรมและสร้างโค้ดชวนเพื่อน", "#/demo/program", "ดูโปรแกรม →"],
];
