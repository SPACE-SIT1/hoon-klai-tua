// P2 Controlled Pilot (Staging): real Supabase Auth + Postgres persistence on Vercel Preview.
// Automatically falls back to demo.js (localStorage) on Production where /api/p2/config returns 503.

const P2_SESSION_KEY = "hkt-p2-session";
let p2ConfigPromise = null;

function p2Config() {
  if (!p2ConfigPromise) {
    p2ConfigPromise = fetch("/api/p2/config", { headers: { Accept: "application/json" } })
      .then(r => (r.ok ? r.json() : null))
      .catch(() => null);
  }
  return p2ConfigPromise;
}

function p2ReadSession() {
  try { return JSON.parse(sessionStorage.getItem(P2_SESSION_KEY) || "null"); } catch { return null; }
}

function p2SaveSession(sess) {
  if (sess) sessionStorage.setItem(P2_SESSION_KEY, JSON.stringify(sess));
  else sessionStorage.removeItem(P2_SESSION_KEY);
}

function p2Banner() {
  return el("div", { class: "demo-banner", role: "note" },
    el("strong", {}, "P2 Staging Pilot (ข้ามเครื่องได้จริง)"),
    " เชื่อมต่อ Supabase Staging แยกจากระบบจริง สำหรับทดสอบสมาชิก พื้นที่ส่วนตัว ความยินยอม PDPA และ Expert Connect");
}

function p2Page(title, lead, ...content) {
  page(title, lead, p2Banner(), ...content,
    el("div", { class: "note related-links" },
      el("a", { href: "#/demo/account" }, "สมาชิก"),
      el("a", { href: "#/demo/alerts" }, "แจ้งเตือน & PDPA"),
      el("a", { href: "#/demo/expert" }, "Expert Connect"),
      el("a", { href: "#/status" }, "ดูฟีเจอร์ที่ใช้ได้จริง"),
      el("a", { href: "#/vision" }, "กลับไปฟีเจอร์ทั้งหมด")));
}

async function p2Api(path, method = "GET", body = null) {
  const sess = p2ReadSession();
  if (!sess || !sess.access_token) throw Object.assign(new Error("กรุณาเข้าสู่ระบบก่อน"), { status: 401 });
  const headers = { Accept: "application/json", Authorization: `Bearer ${sess.access_token}` };
  const opts = { method, headers };
  if (body !== null) {
    headers["Content-Type"] = "application/json";
    opts.body = JSON.stringify(body);
  }
  const resp = await fetch(path, opts);
  const data = await resp.json().catch(() => ({}));
  if (resp.status === 401) {
    p2SaveSession(null);
    throw Object.assign(new Error("เซสชันหมดอายุ กรุณาเข้าสู่ระบบใหม่"), { status: 401 });
  }
  if (!resp.ok) throw Object.assign(new Error(data.message || "เกิดข้อผิดพลาด"), { status: resp.status });
  return data;
}

async function p2AuthSubmit(cfg, mode, email, password) {
  const endpoint = mode === "signup"
    ? `${cfg.url}/auth/v1/signup`
    : `${cfg.url}/auth/v1/token?grant_type=password`;
  const resp = await fetch(endpoint, {
    method: "POST",
    headers: { apikey: cfg.anonKey, "Content-Type": "application/json", Accept: "application/json" },
    body: JSON.stringify({ email, password }),
  });
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok || !data.access_token) {
    throw new Error(data.msg || data.error_description || data.message || "เข้าสู่ระบบไม่สำเร็จ (ตรวจอีเมล/รหัสผ่าน หรือยืนยันอีเมล)");
  }
  p2SaveSession({ access_token: data.access_token, email: (data.user && data.user.email) || email });
}

function p2LoginCard(cfg, onDone) {
  let msg = "";
  const box = el("div", {});
  const draw = () => {
    const emailIn = el("input", { id: "p2-email", type: "email", required: true, placeholder: "pilot@example.com", autocomplete: "email" });
    const passIn = el("input", { id: "p2-pass", type: "password", required: true, minlength: 6, placeholder: "อย่างน้อย 6 ตัวอักษร", autocomplete: "current-password" });
    const submit = async (mode) => {
      msg = "กำลังดำเนินการ...";
      drawStatus();
      try {
        await p2AuthSubmit(cfg, mode, emailIn.value.trim(), passIn.value);
        onDone();
      } catch (err) {
        msg = err.message;
        drawStatus();
      }
    };
    const statusEl = el("p", { class: "note", role: "status" }, msg);
    const drawStatus = () => { statusEl.textContent = msg; };
    box.replaceChildren(
      el("form", { class: "panel", onsubmit: e => { e.preventDefault(); submit("signin"); } },
        el("h2", { style: "margin-top:0" }, "เข้าสู่ระบบ / สมัครสมาชิก (Staging)"),
        el("label", { for: "p2-email" }, "อีเมลทดสอบ"), emailIn,
        el("label", { for: "p2-pass" }, "รหัสผ่าน (อย่างน้อย 6 ตัวอักษร)"), passIn,
        statusEl,
        el("div", { class: "actions" },
          el("button", { type: "submit" }, "เข้าสู่ระบบ"),
          el("button", { type: "button", class: "secondary", onclick: () => { if (emailIn.reportValidity() && passIn.reportValidity()) submit("signup"); } }, "สมัครสมาชิกใหม่"))));
  };
  draw();
  return box;
}

async function p2Account() {
  const cfg = await p2Config();
  if (!cfg) return demoAccount();
  const render = async () => {
    const sess = p2ReadSession();
    if (!sess) {
      p2Page("สมาชิกหุ้นใกล้ตัว (P2 Staging)", "สมัครหรือเข้าสู่ระบบเพื่อซิงก์พื้นที่ของฉันข้ามเครื่อง",
        p2LoginCard(cfg, render));
      return;
    }
    try {
      const state = await p2Api("/api/p2/state");
      const ws = state.workspace || { watch: [], journal: {}, level: "beginner" };
      const localWatch = readWatch();
      const localJournal = readJournal();
      const statusEl = el("p", { class: "note", role: "status" }, "");
      p2Page("สมาชิกหุ้นใกล้ตัว (P2 Staging)", "ซิงก์หุ้นติดตามและบันทึกฝึกคิดกับฐานข้อมูล Staging",
        el("div", { class: "panel" },
          el("p", {}, "เข้าสู่ระบบแล้ว: ", el("strong", {}, state.user.email || sess.email)),
          el("ul", { class: "items" },
            el("li", {}, `บนเครื่องนี้: ติดตาม ${localWatch.length} หุ้น, บันทึก ${Object.keys(localJournal).length} รายการ, ระดับ ${explainLevel()}`),
            el("li", {}, `บนคลาวด์ Staging: ติดตาม ${(ws.watch || []).length} หุ้น, บันทึก ${Object.keys(ws.journal || {}).length} รายการ, ระดับ ${ws.level || "beginner"}`)),
          statusEl,
          el("div", { class: "actions" },
            el("button", { type: "button", onclick: async () => {
              statusEl.textContent = "กำลังซิงก์ขึ้นคลาวด์...";
              await p2Api("/api/p2/workspace", "POST", { watch: readWatch(), journal: readJournal(), level: explainLevel() });
              render();
            } }, "ซิงก์ข้อมูลเครื่องนี้ขึ้นคลาวด์"),
            el("button", { type: "button", class: "secondary", onclick: () => {
              localStorage.setItem("hkt-watch", JSON.stringify(ws.watch || []));
              localStorage.setItem("hkt-journal", JSON.stringify(ws.journal || {}));
              if (ws.level) setLevel(ws.level);
              statusEl.textContent = "ดึงข้อมูลจากคลาวด์ลงเครื่องนี้แล้ว";
              render();
            } }, "ดึงข้อมูลจากคลาวด์ลงเครื่อง"),
            el("button", { type: "button", class: "secondary", onclick: () => { p2SaveSession(null); render(); } }, "ออกจากระบบ"),
            el("button", { type: "button", class: "secondary", onclick: async () => {
              await p2Api("/api/p2/state", "DELETE");
              p2SaveSession(null);
              render();
            } }, "ลบข้อมูลทั้งหมดของฉัน"))));
    } catch (err) {
      if (err.status === 401) return render();
      p2Page("สมาชิกหุ้นใกล้ตัว (P2 Staging)", "เกิดข้อผิดพลาดในการโหลดข้อมูล", el("p", { class: "note" }, err.message));
    }
  };
  render();
}

async function p2Alerts() {
  const cfg = await p2Config();
  if (!cfg) return demoAlerts();
  const render = async () => {
    if (!p2ReadSession()) {
      p2Page("ตั้งค่าการแจ้งเตือนและความยินยอม (P2 Staging)", "กรุณาเข้าสู่ระบบก่อนตั้งค่าการแจ้งเตือนข้ามเครื่อง",
        p2LoginCard(cfg, render));
      return;
    }
    try {
      const state = await p2Api("/api/p2/state");
      const prefs = { ...state.prefs };
      const logs = state.consentLogs || [];
      const toggle = ([key, label]) => el("label", { class: "check" },
        el("input", { type: "checkbox", checked: !!prefs[key], onchange: async e => {
          prefs[key] = e.target.checked;
          await p2Api("/api/p2/prefs", "POST", prefs);
          render();
        } }), el("span", {}, label));
      const activeChannels = ALERT_CHANNELS.filter(([k]) => prefs[k]).map(([, l]) => l);
      const activeTopics = ALERT_TOPICS.filter(([k]) => prefs[k]).map(([, l]) => l);
      p2Page("ตั้งค่าการแจ้งเตือนและความยินยอม (P2 Staging)", "เลือกช่องทางและหัวข้อ พร้อมบันทึกความยินยอม PDPA บนฐานข้อมูล",
        el("div", { class: "panel" },
          el("h2", { style: "margin-top:0" }, "ช่องทาง (ต้องยินยอมก่อน)"), ALERT_CHANNELS.map(toggle),
          el("h2", {}, "หัวข้อ"), ALERT_TOPICS.map(toggle),
          el("label", { for: "p2-freq" }, "ความถี่"),
          el("select", { id: "p2-freq", onchange: async e => {
            prefs.freq = e.target.value;
            await p2Api("/api/p2/prefs", "POST", prefs);
            render();
          } },
            el("option", { value: "weekly", selected: prefs.freq !== "daily" }, "สรุปรายสัปดาห์"),
            el("option", { value: "daily", selected: prefs.freq === "daily" }, "รายวัน")),
          el("div", { class: "actions" }, el("button", { type: "button", class: "secondary", onclick: async () => {
            ALERT_CHANNELS.forEach(([k]) => { prefs[k] = false; });
            await p2Api("/api/p2/prefs", "POST", prefs);
            render();
          } }, "ถอนความยินยอมทุกช่องทาง"))),
        el("div", { class: "panel" }, el("h2", { style: "margin-top:0" }, "สถานะการแจ้งเตือน"),
          activeChannels.length && activeTopics.length
            ? el("p", {}, `เปิดรับผ่าน ${activeChannels.join(", ")} แบบ${prefs.freq === "daily" ? "รายวัน" : "รายสัปดาห์"}`)
            : el("p", { class: "note" }, "ยังไม่ได้เลือกช่องทางหรือหัวข้อ จะไม่มีการแจ้งเตือนใด ๆ")),
        el("div", { class: "panel" }, el("h2", { style: "margin-top:0" }, "บันทึกความยินยอม PDPA (จากฐานข้อมูล)"),
          logs.length ? el("ul", { class: "items" }, logs.map(x =>
            el("li", {}, `${x.granted ? "ให้" : "ถอน"}ความยินยอมช่องทาง ${x.channel} (${fmtTime(x.created_at)})`)))
            : el("p", { class: "note" }, "ยังไม่มีบันทึก ลองเปิดหรือปิดช่องทางด้านบน")));
    } catch (err) {
      if (err.status === 401) return render();
      p2Page("ตั้งค่าการแจ้งเตือนและความยินยอม (P2 Staging)", "เกิดข้อผิดพลาด", el("p", { class: "note" }, err.message));
    }
  };
  render();
}

async function p2Expert() {
  const cfg = await p2Config();
  if (!cfg) return demoExpert();
  const topics = ["อยากเข้าใจบทวิเคราะห์ CPALL มากขึ้น", "ขั้นตอนเปิดบัญชีและเอกสาร", "เริ่มต้นด้วยงบน้อยหรือ Odd Lot"];
  const slots = ["วันจันทร์ 10:00–10:30", "วันพุธ 14:00–14:30", "วันศุกร์ 19:00–19:30 (ออนไลน์)"];
  const render = async () => {
    if (!p2ReadSession()) {
      p2Page("นัดคุยกับผู้เชี่ยวชาญ (P2 Staging)", "กรุณาเข้าสู่ระบบก่อนส่งคำขอนัดหมาย",
        p2LoginCard(cfg, render));
      return;
    }
    try {
      const state = await p2Api("/api/p2/state");
      const active = (state.bookings || []).find(b => b.status === "requested");
      if (active) {
        p2Page("นัดคุยกับผู้เชี่ยวชาญ (P2 Staging)", "บันทึกคำขอนัดหมายลงฐานข้อมูล Staging แล้ว",
          el("div", { class: "panel" },
            el("p", { class: "live-flag" }, "ส่งคำขอแล้ว (Staging)"),
            el("dl", { class: "mock-grid", style: "margin-top:.6rem" },
              el("dt", {}, "รหัสคำขอ"), el("dd", {}, active.id),
              el("dt", {}, "หัวข้อ"), el("dd", {}, active.topic),
              el("dt", {}, "เวลา"), el("dd", {}, active.slot),
              el("dt", {}, "แนบสรุปที่ศึกษา"), el("dd", {}, active.share_summary ? "ยินยอมแนบ" : "ไม่แนบ")),
            el("div", { class: "actions" }, el("button", { type: "button", class: "secondary", onclick: async () => {
              await p2Api(`/api/p2/booking?id=${encodeURIComponent(active.id)}`, "DELETE");
              render();
            } }, "ยกเลิกนัด"))));
        return;
      }
      const form = el("form", { class: "panel", onsubmit: async e => {
        e.preventDefault();
        const f = new FormData(form);
        await p2Api("/api/p2/booking", "POST", {
          topic: f.get("topic"), slot: f.get("slot"), shareSummary: !!f.get("shareSummary"),
        });
        render();
      } },
        el("fieldset", {}, el("legend", {}, "อยากคุยเรื่องอะไร"),
          topics.map((t, i) => el("label", { class: "check" }, el("input", { type: "radio", name: "topic", value: t, checked: i === 0 }), el("span", {}, t)))),
        el("fieldset", {}, el("legend", {}, "เวลาที่สะดวก"),
          slots.map((s, i) => el("label", { class: "check" }, el("input", { type: "radio", name: "slot", value: s, checked: i === 0 }), el("span", {}, s)))),
        el("label", { class: "check" }, el("input", { type: "checkbox", name: "shareSummary" }), el("span", {}, "ยินยอมส่งสรุปหุ้นที่ติดตามและโจทย์ที่ฝึกไว้ให้เจ้าหน้าที่")),
        el("div", { class: "actions" }, el("button", { type: "submit" }, "จองเวลา (Staging)")));
      p2Page("นัดคุยกับผู้เชี่ยวชาญ (Expert Connect - P2 Staging)", "ส่งคำขอนัดหมายและบันทึกสถานะในฐานข้อมูล Staging", form);
    } catch (err) {
      if (err.status === 401) return render();
      p2Page("นัดคุยกับผู้เชี่ยวชาญ (P2 Staging)", "เกิดข้อผิดพลาด", el("p", { class: "note" }, err.message));
    }
  };
  render();
}

const P2_PAGES = { account: p2Account, alerts: p2Alerts, expert: p2Expert };
