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

function p2IsAbort(err) {
  return !!(err && (err.name === "AbortError" || /aborted/i.test(err.message || "")));
}

function p2Banner() {
  return el("div", { class: "demo-banner", role: "note" },
    el("strong", {}, "ข้อมูลทดสอบ P2–P3 Staging (แยกจากระบบลูกค้าจริง)"),
    " บันทึกลงฐานข้อมูลทดสอบ Supabase ข้ามเครื่องได้จริง แต่ไม่ได้เชื่อมบัญชีลูกค้า พอร์ตจริง หรือส่งข้อความภายนอกของ Trinity");
}

function p2Page(title, lead, ...content) {
  page(title, lead, p2Banner(), ...content,
    el("div", { class: "note related-links" },
      el("a", { href: "#/demo/account" }, "สมาชิก"),
      el("a", { href: "#/demo/alerts" }, "แจ้งเตือน & PDPA"),
      el("a", { href: "#/demo/expert" }, "Expert Connect"),
      el("a", { href: "#/demo/staff" }, "คิวเจ้าหน้าที่"),
      el("a", { href: "#/demo/stocks" }, "โหวตหุ้นถัดไป"),
      el("a", { href: "#/demo/eopening" }, "E-Opening"),
      el("a", { href: "#/demo/liff" }, "LINE LIFF"),
      el("a", { href: "#/status" }, "ดูฟีเจอร์ที่ใช้ได้จริง"),
      el("a", { href: "#/vision" }, "กลับไปฟีเจอร์ทั้งหมด")));
}

function p2RouteContext(pageFn, title, lead) {
  const version = typeof routeVersion !== "undefined" ? routeVersion : 0;
  const signal = typeof routeAbort !== "undefined" && routeAbort ? routeAbort.signal : undefined;
  const active = () => (typeof routeVersion === "undefined" || version === routeVersion);
  const show = (...content) => { if (active()) pageFn(title, lead, ...content); };
  const showTitled = (t, l, ...content) => { if (active()) pageFn(t, l, ...content); };
  const showLoading = (text = "กำลังโหลดข้อมูลจากฐานทดสอบ Staging...") => {
    show(el("div", { class: "panel", "aria-busy": "true" }, el("p", { class: "note", role: "status" }, text)));
  };
  const showError = (err, onRetry) => {
    if (!active() || p2IsAbort(err)) return;
    show(el("div", { class: "panel" },
      el("p", { role: "alert" }, `โหลดข้อมูลไม่สำเร็จ: ${err.message || "เกิดข้อผิดพลาด"}`),
      el("p", { class: "note" }, "กรุณาตรวจสัญญาณอินเทอร์เน็ตแล้วกดปุ่มด้านล่างเพื่อลองใหม่"),
      onRetry ? el("div", { class: "actions" }, el("button", { type: "button", onclick: onRetry }, "ลองโหลดใหม่")) : null));
  };
  return { version, signal, active, show, showTitled, showLoading, showError };
}

async function p2RunAction(controls, statusEl, pendingText, fn, primaryBtn = null) {
  const list = (controls || []).filter(Boolean);
  if (list.some(c => c.dataset && c.dataset.busy === "1")) return;
  const origText = primaryBtn ? primaryBtn.textContent : null;
  list.forEach(c => { c.disabled = true; if (c.dataset) c.dataset.busy = "1"; });
  if (primaryBtn && pendingText) primaryBtn.textContent = pendingText;
  if (statusEl) statusEl.textContent = pendingText || "กำลังบันทึก...";
  try {
    await fn();
  } catch (err) {
    if (p2IsAbort(err)) return;
    list.forEach(c => { c.disabled = false; if (c.dataset) delete c.dataset.busy; });
    if (primaryBtn && origText !== null) primaryBtn.textContent = origText;
    if (statusEl) statusEl.textContent = `บันทึกไม่สำเร็จ (${err.message || "เกิดข้อผิดพลาด"}) — กรุณาลองกดอีกครั้ง`;
  }
}

async function p2Api(path, method = "GET", body = null, signal = undefined) {
  const sess = p2ReadSession();
  if (!sess || !sess.access_token) throw Object.assign(new Error("กรุณาเข้าสู่ระบบก่อน"), { status: 401 });
  const headers = { Accept: "application/json", Authorization: `Bearer ${sess.access_token}` };
  const sig = signal !== undefined ? signal : (typeof routeAbort !== "undefined" && routeAbort ? routeAbort.signal : undefined);
  const opts = { method, headers };
  if (sig) opts.signal = sig;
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
  const box = el("div", {});
  const emailIn = el("input", { id: "p2-email", type: "email", required: true, placeholder: "pilot@example.com", autocomplete: "email" });
  const passIn = el("input", { id: "p2-pass", type: "password", required: true, minlength: 6, placeholder: "อย่างน้อย 6 ตัวอักษร", autocomplete: "current-password" });
  const statusEl = el("p", { class: "note", role: "status" }, "");
  const signInBtn = el("button", { type: "submit" }, "เข้าสู่ระบบ");
  const signUpBtn = el("button", { type: "button", class: "secondary" }, "สมัครสมาชิกใหม่");
  const controls = [emailIn, passIn, signInBtn, signUpBtn];
  const submit = (mode) => p2RunAction(
    controls,
    statusEl,
    mode === "signup" ? "กำลังสมัครสมาชิก..." : "กำลังเข้าสู่ระบบ...",
    async () => {
      await p2AuthSubmit(cfg, mode, emailIn.value.trim(), passIn.value);
      onDone();
    },
    mode === "signup" ? signUpBtn : signInBtn
  );
  signUpBtn.onclick = () => { if (emailIn.reportValidity() && passIn.reportValidity()) submit("signup"); };
  box.replaceChildren(
    el("form", { class: "panel", onsubmit: e => { e.preventDefault(); submit("signin"); } },
      el("h2", { style: "margin-top:0" }, "เข้าสู่ระบบ / สมัครสมาชิก (Staging)"),
      el("label", { for: "p2-email" }, "อีเมลทดสอบ"), emailIn,
      el("label", { for: "p2-pass" }, "รหัสผ่าน (อย่างน้อย 6 ตัวอักษร)"), passIn,
      statusEl,
      el("div", { class: "actions" }, signInBtn, signUpBtn)));
  return box;
}

async function p2Account() {
  const ctx = p2RouteContext(p2Page, "สมาชิกหุ้นใกล้ตัว (P2 Staging)", "ซิงก์หุ้นติดตามและบันทึกฝึกคิดกับฐานข้อมูล Staging");
  ctx.showLoading();
  const cfg = await p2Config();
  if (!ctx.active()) return;
  if (!cfg) return demoAccount();
  const render = async (showWait = false) => {
    const sess = p2ReadSession();
    if (!sess) {
      ctx.showTitled("สมาชิกหุ้นใกล้ตัว (P2 Staging)", "สมัครหรือเข้าสู่ระบบเพื่อซิงก์พื้นที่ของฉันข้ามเครื่อง",
        p2LoginCard(cfg, () => render(true)));
      return;
    }
    if (showWait) ctx.showLoading();
    try {
      const state = await p2Api("/api/p2/state", "GET", null, ctx.signal);
      if (!ctx.active()) return;
      const ws = state.workspace || { watch: [], journal: {}, level: "beginner" };
      const localWatch = readWatch();
      const localJournal = readJournal();
      const statusEl = el("p", { class: "note", role: "status" }, "");
      const syncBtn = el("button", { type: "button" }, "ซิงก์ข้อมูลเครื่องนี้ขึ้นคลาวด์");
      const pullBtn = el("button", { type: "button", class: "secondary" }, "ดึงข้อมูลจากคลาวด์ลงเครื่อง");
      const outBtn = el("button", { type: "button", class: "secondary" }, "ออกจากระบบ");
      const delBtn = el("button", { type: "button", class: "secondary" }, "ลบข้อมูลทั้งหมดของฉัน");
      const allBtns = [syncBtn, pullBtn, outBtn, delBtn];
      syncBtn.onclick = () => p2RunAction(allBtns, statusEl, "กำลังบันทึกขึ้นคลาวด์...", async () => {
        await p2Api("/api/p2/workspace", "POST", { watch: readWatch(), journal: readJournal(), level: explainLevel() }, null);
        await render(false);
      }, syncBtn);
      pullBtn.onclick = () => {
        localStorage.setItem("hkt-watch", JSON.stringify(ws.watch || []));
        localStorage.setItem("hkt-journal", JSON.stringify(ws.journal || {}));
        if (ws.level) setLevel(ws.level);
        render(false);
      };
      outBtn.onclick = () => { p2SaveSession(null); render(false); };
      delBtn.onclick = () => p2RunAction(allBtns, statusEl, "กำลังลบข้อมูลทั้งหมด...", async () => {
        await p2Api("/api/p2/state", "DELETE", null, null);
        p2SaveSession(null);
        await render(false);
      }, delBtn);
      ctx.show(
        el("div", { class: "panel" },
          el("p", {}, "เข้าสู่ระบบแล้ว: ", el("strong", {}, state.user.email || sess.email)),
          el("p", { class: "note" }, "บัญชีนี้เป็นบัญชีทดสอบใน Staging เท่านั้น ไม่ได้ผูกกับบัญชีซื้อขายหลักทรัพย์ของ Trinity"),
          el("ul", { class: "items" },
            el("li", {}, `บนเครื่องนี้: ติดตาม ${localWatch.length} หุ้น, บันทึก ${Object.keys(localJournal).length} รายการ, ระดับ ${explainLevel()}`),
            el("li", {}, `บนคลาวด์ Staging: ติดตาม ${(ws.watch || []).length} หุ้น, บันทึก ${Object.keys(ws.journal || {}).length} รายการ, ระดับ ${ws.level || "beginner"}`)),
          statusEl,
          el("div", { class: "actions" }, syncBtn, pullBtn, outBtn, delBtn)));
    } catch (err) {
      if (err.status === 401) return render(false);
      ctx.showError(err, () => render(true));
    }
  };
  render(false);
}

async function p2Alerts() {
  const ctx = p2RouteContext(p2Page, "ตั้งค่าการแจ้งเตือนและความยินยอม (P2 Staging)", "เลือกช่องทางและหัวข้อ พร้อมบันทึกความยินยอม PDPA บนฐานข้อมูล");
  ctx.showLoading();
  const cfg = await p2Config();
  if (!ctx.active()) return;
  if (!cfg) return demoAlerts();
  const render = async (showWait = false) => {
    if (!p2ReadSession()) {
      ctx.showTitled("ตั้งค่าการแจ้งเตือนและความยินยอม (P2 Staging)", "กรุณาเข้าสู่ระบบก่อนตั้งค่าการแจ้งเตือนข้ามเครื่อง",
        p2LoginCard(cfg, () => render(true)));
      return;
    }
    if (showWait) ctx.showLoading();
    try {
      const state = await p2Api("/api/p2/state", "GET", null, ctx.signal);
      if (!ctx.active()) return;
      const prefs = { ...state.prefs };
      const logs = state.consentLogs || [];
      const statusEl = el("p", { class: "note", role: "status" }, "");
      const controls = [];
      const savePrefs = (pendingLabel, btn = null) => p2RunAction(controls, statusEl, pendingLabel, async () => {
        await p2Api("/api/p2/prefs", "POST", prefs, null);
        await render(false);
      }, btn);
      const toggle = ([key, label]) => {
        const input = el("input", { type: "checkbox", checked: !!prefs[key], onchange: e => {
          prefs[key] = e.target.checked;
          savePrefs("กำลังบันทึกการตั้งค่า...");
        } });
        controls.push(input);
        return el("label", { class: "check" }, input, el("span", {}, label));
      };
      const freqSelect = el("select", { id: "p2-freq", onchange: e => {
        prefs.freq = e.target.value;
        savePrefs("กำลังบันทึกความถี่...");
      } },
        el("option", { value: "weekly", selected: prefs.freq !== "daily" }, "สรุปรายสัปดาห์"),
        el("option", { value: "daily", selected: prefs.freq === "daily" }, "รายวัน"));
      const withdrawBtn = el("button", { type: "button", class: "secondary", onclick: () => {
        ALERT_CHANNELS.forEach(([k]) => { prefs[k] = false; });
        savePrefs("กำลังถอนความยินยอม...", withdrawBtn);
      } }, "ถอนความยินยอมทุกช่องทาง");
      controls.push(freqSelect, withdrawBtn);
      const activeChannels = ALERT_CHANNELS.filter(([k]) => prefs[k]).map(([, l]) => l);
      const activeTopics = ALERT_TOPICS.filter(([k]) => prefs[k]).map(([, l]) => l);
      ctx.show(
        el("div", { class: "panel" },
          el("h2", { style: "margin-top:0" }, "ช่องทาง (ต้องยินยอมก่อน)"), ALERT_CHANNELS.map(toggle),
          el("h2", {}, "หัวข้อ"), ALERT_TOPICS.map(toggle),
          el("label", { for: "p2-freq" }, "ความถี่"), freqSelect,
          statusEl,
          el("div", { class: "actions" }, withdrawBtn)),
        el("div", { class: "panel" }, el("h2", { style: "margin-top:0" }, "สถานะการแจ้งเตือน"),
          el("p", { class: "mock-flag" }, "ระบบทดสอบยังไม่ส่งแจ้งเตือน LINE หรืออีเมลออกไปจริง (บันทึกเฉพาะค่าที่เลือกและประวัติความยินยอม PDPA)"),
          activeChannels.length && activeTopics.length
            ? el("p", {}, `บันทึกความต้องการรับผ่าน ${activeChannels.join(", ")} แบบ${prefs.freq === "daily" ? "รายวัน" : "รายสัปดาห์"} แล้ว`)
            : el("p", { class: "note" }, "ยังไม่ได้เลือกช่องทางหรือหัวข้อครบ จึงไม่มีรายการตั้งเวลาแจ้งเตือน")),
        el("div", { class: "panel" }, el("h2", { style: "margin-top:0" }, "บันทึกความยินยอม PDPA (จากฐานข้อมูล)"),
          logs.length ? el("ul", { class: "items" }, logs.map(x =>
            el("li", {}, `${x.granted ? "ให้" : "ถอน"}ความยินยอมช่องทาง ${x.channel} (${fmtTime(x.created_at)})`)))
            : el("p", { class: "note" }, "ยังไม่มีบันทึก ลองเปิดหรือปิดช่องทางด้านบน")));
    } catch (err) {
      if (err.status === 401) return render(false);
      ctx.showError(err, () => render(true));
    }
  };
  render(false);
}

const BOOKING_STATUS_TEXT = {
  requested: "ส่งคำขอแล้ว — รอเจ้าหน้าที่รับเคส (Staging)",
  accepted: "เจ้าหน้าที่ทดสอบรับคำขอแล้ว (Staging)",
  completed: "ปิดเคสแล้ว (Staging)",
  cancelled: "ยกเลิกนัดแล้ว",
};

async function p2Expert() {
  const ctx = p2RouteContext(p2Page, "นัดคุยกับผู้เชี่ยวชาญ (Expert Connect - P2 Staging)", "ส่งคำขอนัดหมายและติดตามสถานะจากฐานข้อมูล Staging");
  ctx.showLoading();
  const cfg = await p2Config();
  if (!ctx.active()) return;
  if (!cfg) return demoExpert();
  const topics = ["อยากเข้าใจบทวิเคราะห์ CPALL มากขึ้น", "ขั้นตอนเปิดบัญชีและเอกสาร", "เริ่มต้นด้วยงบน้อยหรือ Odd Lot"];
  const slots = ["วันจันทร์ 10:00–10:30", "วันพุธ 14:00–14:30", "วันศุกร์ 19:00–19:30 (ออนไลน์)"];
  const render = async (showWait = false) => {
    if (!p2ReadSession()) {
      ctx.showTitled("นัดคุยกับผู้เชี่ยวชาญ (P2 Staging)", "กรุณาเข้าสู่ระบบก่อนส่งคำขอนัดหมาย",
        p2LoginCard(cfg, () => render(true)));
      return;
    }
    if (showWait) ctx.showLoading();
    try {
      const state = await p2Api("/api/p2/state", "GET", null, ctx.signal);
      if (!ctx.active()) return;
      const bookings = state.bookings || [];
      const active = bookings.find(b => ["requested", "accepted"].includes(b.status));
      const history = bookings.filter(b => ["completed", "cancelled"].includes(b.status));
      const historyPanel = history.length
        ? el("div", { class: "panel" },
            el("h2", { style: "margin-top:0" }, "ประวัติคำขอล่าสุดของคุณ"),
            el("ul", { class: "items" }, history.map(b =>
              el("li", {},
                el("strong", {}, BOOKING_STATUS_TEXT[b.status] || b.status),
                ` · ${b.topic} (${b.slot}) · ส่งเมื่อ ${fmtTime(b.created_at)}`))),
            el("p", { class: "note" }, "รายการที่ปิดเคสหรือยกเลิกแล้วยังเก็บประวัติไว้ให้ตรวจสอบได้ และคุณสามารถส่งคำขอใหม่ด้านบนได้ทันที"))
        : null;

      if (active) {
        const statusEl = el("p", { class: "note", role: "status" }, "");
        const cancelBtn = el("button", { type: "button", class: "secondary" }, "ยกเลิกนัด");
        cancelBtn.onclick = () => p2RunAction([cancelBtn], statusEl, "กำลังยกเลิกนัด...", async () => {
          await p2Api(`/api/p2/booking?id=${encodeURIComponent(active.id)}`, "DELETE", null, null);
          await render(false);
        }, cancelBtn);
        const nextStepText = active.status === "accepted"
          ? "ขั้นตอนถัดไป: เจ้าหน้าที่ทดสอบกดรับเคสแล้ว ในระบบ Staging นี้จะไม่มีการโทรหรือติดต่อจริง (หากเป็นระบบจริง เจ้าหน้าที่จะติดต่อตามช่องทางและเวลาที่นัดไว้) หากต้องการจำลองจนจบขั้นตอน ให้สลับไปหน้า 'คิวเจ้าหน้าที่' เพื่อกดปิดเคส หรือกดยกเลิกนัดด้านล่าง"
          : "ขั้นตอนถัดไป: คำขออยู่ในคิวรอเจ้าหน้าที่ทดสอบกดรับเคส (ทดลองสลับไปหน้า 'คิวเจ้าหน้าที่' เพื่อกดรับเคสได้)";
        ctx.show(
          el("div", { class: "panel" },
            el("p", { class: "live-flag" }, BOOKING_STATUS_TEXT[active.status] || active.status),
            el("dl", { class: "mock-grid", style: "margin-top:.6rem" },
              el("dt", {}, "รหัสคำขอ"), el("dd", {}, active.id),
              el("dt", {}, "หัวข้อ"), el("dd", {}, active.topic),
              el("dt", {}, "เวลา"), el("dd", {}, active.slot)),
            el("p", { class: "note" }, nextStepText),
            statusEl,
            el("div", { class: "actions" },
              cancelBtn,
              el("a", { class: "button secondary", href: "#/demo/staff" }, "เปิดหน้าคิวเจ้าหน้าที่"))),
          historyPanel);
        return;
      }

      const formStatus = el("p", { class: "note", role: "status" }, "");
      const submitBtn = el("button", { type: "submit" }, "จองเวลา (Staging)");
      const form = el("form", { class: "panel", onsubmit: e => {
        e.preventDefault();
        const f = new FormData(form);
        p2RunAction([submitBtn], formStatus, "กำลังบันทึกคำขอนัดหมาย...", async () => {
          await p2Api("/api/p2/booking", "POST", {
            topic: f.get("topic"), slot: f.get("slot"), shareSummary: false,
          }, null);
          await render(false);
        }, submitBtn);
      } },
        el("fieldset", {}, el("legend", {}, "อยากคุยเรื่องอะไร"),
          topics.map((t, i) => el("label", { class: "check" }, el("input", { type: "radio", name: "topic", value: t, checked: i === 0 }), el("span", {}, t)))),
        el("fieldset", {}, el("legend", {}, "เวลาที่สะดวก"),
          slots.map((s, i) => el("label", { class: "check" }, el("input", { type: "radio", name: "slot", value: s, checked: i === 0 }), el("span", {}, s)))),
        el("p", { class: "note" }, "การทดสอบนี้บันทึกเฉพาะหัวข้อและเวลาลงฐานข้อมูล Staging ยังไม่ได้นัดหมายเจ้าหน้าที่จริงของ Trinity"),
        formStatus,
        el("div", { class: "actions" }, submitBtn));
      ctx.show(form, historyPanel);
    } catch (err) {
      if (err.status === 401) return render(false);
      ctx.showError(err, () => render(true));
    }
  };
  render(false);
}

async function p2Staff() {
  const ctx = p2RouteContext(p2Page, "คิวรับคำขอ Expert Connect (Staff Inbox)", "มุมมองเจ้าหน้าที่สำหรับรับเคสและอัปเดตสถานะคำขอของลูกค้า (แยกสิทธิ์ด้วย i3_members)");
  ctx.showLoading();
  const cfg = await p2Config();
  if (!ctx.active()) return;
  if (!cfg) return demoAnalyst();
  const render = async (showWait = false, confirmedStatus = null) => {
    if (!p2ReadSession()) {
      ctx.showTitled("คิวรับคำขอ Expert Connect (สำหรับเจ้าหน้าที่)", "เข้าสู่ระบบด้วยบัญชีเจ้าหน้าที่ใน Staging (เช่น reviewer@trinity.staging.test) เพื่อจัดการคำขอ",
        p2LoginCard(cfg, () => render(true)));
      return;
    }
    if (showWait) ctx.showLoading();
    try {
      const data = await p2Api("/api/p2/staff/bookings", "GET", null, ctx.signal);
      if (!ctx.active()) return;
      const rows = data.bookings || [];
      ctx.show(
        rows.length
          ? rows.map(b => {
              const rowStatus = el("p", { class: "note", role: "status" }, "");
              const acceptBtn = b.status === "requested" ? el("button", { type: "button" }, "รับเคส (Accept)") : null;
              const completeBtn = b.status === "accepted" ? el("button", { type: "button" }, "ปิดเคส (Complete)") : null;
              const cancelBtn = (b.status !== "cancelled" && b.status !== "completed") ? el("button", { type: "button", class: "secondary" }, "ยกเลิก") : null;
              const rowBtns = [acceptBtn, completeBtn, cancelBtn].filter(Boolean);
              const act = (status, btn, pendingLabel) => p2RunAction(rowBtns, rowStatus, pendingLabel, async () => {
                await p2Api("/api/p2/staff/bookings", "POST", { id: b.id, status }, null);
                await render(false, status);
              }, btn);
              if (acceptBtn) acceptBtn.onclick = () => act("accepted", acceptBtn, "กำลังรับเคส...");
              if (completeBtn) completeBtn.onclick = () => act("completed", completeBtn, "กำลังปิดเคส...");
              if (cancelBtn) cancelBtn.onclick = () => act("cancelled", cancelBtn, "กำลังยกเลิก...");
              return el("div", { class: "panel" },
                el("p", { class: "live-flag" }, `สถานะ: ${b.status}`),
                el("h3", { style: "margin:.4rem 0" }, b.topic),
                el("p", { class: "note" }, `เวลา: ${b.slot} · ส่งเมื่อ ${fmtTime(b.created_at)}`),
                rowStatus,
                rowBtns.length ? el("div", { class: "actions" }, ...rowBtns) : null);
            })
          : el("div", { class: "panel" }, el("p", { class: "note" }, "ยังไม่มีคำขอ Expert Connect ในคิว ลองส่งคำขอจากหน้า Expert Connect ก่อน")));
    } catch (err) {
      if (err.status === 401) return render(false);
      if (err.status === 403) {
        ctx.showTitled("คิวรับคำขอ Expert Connect (Staff Inbox)", "ต้องใช้บัญชีที่มีสิทธิ์เจ้าหน้าที่ (i3_members)",
          el("div", { class: "panel" }, el("p", { class: "note" }, err.message),
            el("div", { class: "actions" }, el("button", { type: "button", class: "secondary", onclick: () => { p2SaveSession(null); render(false); } }, "สลับบัญชี"))));
        return;
      }
      if (confirmedStatus && ctx.active() && !p2IsAbort(err)) {
        const labels = { accepted: "รับเคส", completed: "ปิดเคส", cancelled: "ยกเลิกเคส" };
        ctx.show(el("div", { class: "panel" },
          el("p", { role: "status" }, `${labels[confirmedStatus]}สำเร็จแล้ว แต่ยังโหลดคิวล่าสุดไม่ได้`),
          el("p", { class: "note" }, "สถานะถูกบันทึกแล้ว กดปุ่มด้านล่างเพื่อโหลดคิวอีกครั้ง"),
          el("button", { type: "button", onclick: () => render(true, confirmedStatus) }, "ลองโหลดคิวอีกครั้ง")));
        return;
      }
      ctx.showError(err, () => render(true));
    }
  };
  render(false);
}

async function p2Stocks() {
  const ctx = p2RouteContext(p2Page, "หุ้นตัวถัดไป (โหวตจริงใน Staging)", "คะแนนโหวตบันทึกลงฐานข้อมูล Staging จริง (1 บัญชีทดสอบโหวตได้ 1 เสียงต่อหุ้น)");
  ctx.showLoading();
  const cfg = await p2Config();
  if (!ctx.active()) return;
  if (!cfg) return demoStocks();
  const render = async (showWait = false) => {
    if (showWait) ctx.showLoading();
    try {
      const sess = p2ReadSession();
      const headers = { Accept: "application/json" };
      if (sess && sess.access_token) headers.Authorization = `Bearer ${sess.access_token}`;
      const resp = await fetch("/api/p2/votes", { headers, signal: ctx.signal });
      if (!resp.ok) throw new Error("โหลดคะแนนโหวตไม่สำเร็จ");
      const res = await resp.json();
      if (!ctx.active()) return;
      const voteMap = new Map((res.votes || []).map(v => [v.stock_id, v]));
      ctx.show(
        el("div", { class: "panel" }, el("h2", { style: "margin-top:0" }, "ขั้นตอนเพิ่มหุ้น (I2 → I3)"),
          el("ol", { class: "items" }, PIPELINE.map((s, i) => el("li", {}, s, i === 2 ? " ← ตรวจและอนุมัติใน #/review" : "")))),
        !sess ? el("div", { class: "panel" }, el("p", { class: "note" }, "เข้าสู่ระบบก่อนเพื่อกดโหวตหุ้นที่อยากให้เพิ่ม: "), el("a", { class: "button secondary", href: "#/demo/account" }, "เข้าสู่ระบบ Staging")) : null,
        NEXT_STOCKS.map(([id, brand, ticker]) => {
          const info = voteMap.get(id) || { count: 0, voted: false };
          const rowStatus = el("p", { class: "note", role: "status" }, "");
          const voteBtn = sess ? el("button", { type: "button", class: info.voted ? "secondary" : "" }, info.voted ? "ยกเลิกโหวต" : "อยากให้เพิ่มตัวนี้") : null;
          if (voteBtn) {
            voteBtn.onclick = () => p2RunAction([voteBtn], rowStatus, "กำลังบันทึกโหวต...", async () => {
              await p2Api("/api/p2/votes", "POST", { stockId: id }, null);
              await render(false);
            }, voteBtn);
          }
          return el("div", { class: "panel" },
            el("h2", { style: "margin-top:0" }, `${brand} → ${ticker}`),
            el("p", { class: "mock-flag" }, "ขั้นตอนเพิ่มหุ้นเป็นตัวอย่าง ยังไม่ใช่สถานะจริงของหุ้นนี้"),
            el("p", { class: "note" }, `คะแนนโหวตรวมใน Staging: ${info.count} เสียง${info.voted ? " (คุณโหวตแล้ว)" : ""}`),
            rowStatus,
            voteBtn ? el("div", { class: "actions" }, voteBtn) : null);
        }));
    } catch (err) {
      ctx.showError(err, () => render(true));
    }
  };
  render(false);
}

async function p2Eopening() {
  const ctx = p2RouteContext(p2Page, "E-Opening Handoff (จำลองการส่งต่อเปิดบัญชี)", "สร้างรหัสติดตามในฐานทดสอบ Staging โดยยังไม่มีการส่งข้อมูลไปเปิดบัญชีจริงกับ Trinity");
  ctx.showLoading();
  const cfg = await p2Config();
  if (!ctx.active()) return;
  if (!cfg) {
    demoPage("P2", "ตัวอย่างขั้นตอนเปิดบัญชี (E-Opening Flow)", "จำลองการสร้างรหัสติดตามและส่งต่อเปิดบัญชี (Production ยังไม่เปิดรับข้อมูล)",
      el("div", { class: "panel" }, el("p", {}, "เมื่อเปิดใช้บน Staging จะบันทึกความยินยอม PDPA และสร้างรหัสติดตาม TRINITY-HKT-XXXXXX ก่อนส่งต่อ"),
        el("a", { class: "button", href: "#/start" }, "ดูขั้นตอนเปิดบัญชี")));
    return;
  }
  const render = async (showWait = false) => {
    if (!p2ReadSession()) {
      ctx.showTitled("E-Opening Handoff (P2 Staging)", "กรุณาเข้าสู่ระบบก่อนจำลองขั้นตอนส่งต่อเปิดบัญชี", p2LoginCard(cfg, () => render(true)));
      return;
    }
    if (showWait) ctx.showLoading();
    try {
      const state = await p2Api("/api/p2/state", "GET", null, ctx.signal);
      if (!ctx.active()) return;
      const latest = (state.eopening || [])[0];
      const consentIn = el("input", { type: "checkbox" });
      const statusEl = el("p", { class: "note", role: "alert" }, "");
      const submitBtn = el("button", { type: "submit" }, "สร้างรหัสติดตามเปิดบัญชี");
      consentIn.onchange = () => { if (consentIn.checked) statusEl.textContent = ""; };
      ctx.show(
        latest ? el("div", { class: "panel" },
          el("p", { class: "live-flag" }, `สร้างรหัสติดตามใน Staging แล้ว (${latest.status})`),
          el("dl", { class: "mock-grid", style: "margin-top:.6rem" },
            el("dt", {}, "รหัสติดตาม (Referral)"), el("dd", {}, el("strong", {}, latest.referral_code)),
            el("dt", {}, "วันที่สร้าง"), el("dd", {}, fmtTime(latest.created_at)),
            el("dt", {}, "ผลที่เกิดขึ้นจริง"), el("dd", {}, "บันทึกเฉพาะรหัสทดสอบใน Staging ยังไม่มีการส่งข้อมูลหรือเปิดบัญชีจริงกับ Trinity"))) : null,
        el("form", { class: "panel", onsubmit: e => {
          e.preventDefault();
          if (!consentIn.checked) {
            statusEl.textContent = "กรุณาติ๊กช่องยินยอม PDPA ด้านบนก่อนสร้างรหัสติดตามเปิดบัญชี";
            consentIn.focus();
            return;
          }
          p2RunAction([submitBtn, consentIn], statusEl, "กำลังสร้างรหัสติดตาม...", async () => {
            await p2Api("/api/p2/eopening", "POST", { consentPdpa: true }, null);
            await render(false);
          }, submitBtn);
        } },
          el("h2", { style: "margin-top:0" }, "ยืนยันความยินยอมก่อนสร้างรหัสทดสอบ (PDPA)"),
          el("label", { class: "check" }, consentIn, el("span", {}, "ยินยอมให้สร้างรหัสติดตามทดสอบในฐานข้อมูล Staging (ยังไม่มีการส่งต่อข้อมูลใด ๆ ไปยังระบบเปิดบัญชีจริงของ Trinity)")),
          statusEl,
          el("div", { class: "actions" }, submitBtn)));
    } catch (err) {
      if (err.status === 401) return render(false);
      ctx.showError(err, () => render(true));
    }
  };
  render(false);
}

function p2Liff() {
  const ctx = p2RouteContext(p2Page, "LINE LIFF & Rich Menu (Preview)", "ตัวอย่างการใช้งานหุ้นใกล้ตัวผ่าน LINE OA และ LIFF โดยไม่ต้องใช้บัญชี LINE OA จริงของ Trinity");
  ctx.show(
    el("div", { class: "panel" },
      el("p", { class: "mock-flag" }, "ภาพจำลองหน้าจอ LINE LIFF (ยังไม่ได้เชื่อมบัญชี LINE OA ของ Trinity)"),
      el("h2", { style: "margin-top:0" }, "ตัวอย่างข้อความแจ้งเตือนบน LINE OA"),
      el("div", { class: "mock-screen" },
        el("p", {}, el("strong", {}, "หุ้นใกล้ตัว · Research Evolution")),
        el("p", {}, "CPALL มีบทวิเคราะห์ฉบับใหม่ — มุมมองนักวิเคราะห์ปรับเรื่อง SSSG และแผนขยายสาขา"),
        el("div", { class: "actions" },
          el("a", { class: "button", href: "#/evolution" }, "เปิดดูใน LIFF"),
          el("a", { class: "button secondary", href: "#/demo/alerts" }, "ตั้งค่าความยินยอมแจ้งเตือน")))),
    el("div", { class: "panel" },
      el("h2", { style: "margin-top:0" }, "Rich Menu (4 ปุ่มหลักใน LINE)"),
      el("div", { class: "tiles" },
        [["ค้นหุ้นจากแบรนด์", "#/"], ["ถาม AI", "#/ask"], ["ฝึกคิด 1 นาที", "#/practice"], ["พื้นที่ของฉัน", "#/demo/account"]]
          .map(([label, href]) => el("a", { class: "panel tile", href }, el("strong", {}, label), el("span", { class: "note" }, "เปิดใน LIFF"))))));
}

const P2_PAGES = {
  account: p2Account,
  alerts: p2Alerts,
  expert: p2Expert,
  staff: p2Staff,
  stocks: p2Stocks,
  eopening: p2Eopening,
  liff: p2Liff,
};
