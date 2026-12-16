// Smart Onboarding + ระดับคำอธิบาย (SiT ขอ 13 ธ.ค. 2569: ข้อ 1 และ 2 จากรายการที่เว็บยังขาดเทียบกับเอกสาร)
// กติกา: ทุกข้อข้ามได้, คำตอบเก็บในเบราว์เซอร์นี้เท่านั้น (localStorage "hkt-profile"),
// ไม่ส่งขึ้นเซิร์ฟเวอร์และไม่ส่งเป็นสถิติ, ใช้แค่เลือกลำดับเนื้อหาและวิธีอธิบาย ข้อเท็จจริงไม่เปลี่ยน
// โหลดก่อน app.js: ฟังก์ชันในนี้เรียก el(), page(), readStore() ของ app.js ตอนเปิดหน้าเท่านั้น

const PROFILE_KEY = "hkt-profile";

const ONBOARD_QUESTIONS = [
  { key: "experience", title: "คุณเคยลงทุนมาก่อนไหม", multi: false, options: [
    ["none", "ยังไม่เคยเลย"], ["fund", "เคยแต่กองทุนหรือเงินฝาก"], ["stock", "เคยซื้อหุ้นแล้ว"]] },
  { key: "account", title: "ตอนนี้มีบัญชีซื้อขายหุ้นหรือยัง", multi: false, options: [
    ["none", "ยังไม่มี"], ["other", "มีกับโบรกเกอร์อื่น"], ["trinity", "มีกับ Trinity"], ["both", "มีทั้ง Trinity และที่อื่น"]] },
  { key: "level", title: "อยากให้อธิบายแบบไหน", multi: false, options: [
    ["beginner", "มือใหม่ อยากได้คำอธิบายคำศัพท์"], ["basics", "มีพื้นฐาน รู้จักกำไร งบการเงิน และ P/E แล้ว"]] },
  { key: "goals", title: "อยากได้อะไรจากหุ้นใกล้ตัว (เลือกได้หลายข้อ)", multi: true, options: [
    ["understand", "เข้าใจบริษัทจากแบรนด์ที่ใช้ทุกวัน"], ["research", "ฝึกอ่านบทวิเคราะห์"],
    ["start", "วางแผนเริ่มลงทุนด้วยเงินน้อย"], ["follow", "ติดตามหุ้นที่สนใจ"]] },
];

const LEVELS = { beginner: "มือใหม่", basics: "มีพื้นฐาน" };

function readProfile() {
  const p = readStore(PROFILE_KEY, {}, v => v !== null && typeof v === "object" && !Array.isArray(v));
  const clean = {};
  for (const q of ONBOARD_QUESTIONS) {
    const ok = q.options.map(o => o[0]);
    const v = p[q.key];
    if (q.multi && Array.isArray(v)) clean[q.key] = v.filter(x => ok.includes(x));
    else if (!q.multi && ok.includes(v)) clean[q.key] = v;
  }
  if (p.done === true) clean.done = true;
  return clean;
}
function saveProfile(p) { localStorage.setItem(PROFILE_KEY, JSON.stringify(p)); }
function explainLevel() { return readProfile().level || "beginner"; }
function setLevel(level) { const p = readProfile(); p.level = level; saveProfile(p); }

function optionLabel(key, value) {
  const q = ONBOARD_QUESTIONS.find(x => x.key === key);
  const o = q && q.options.find(x => x[0] === value);
  return o ? (key === "level" ? LEVELS[value] : o[1]) : "";
}

// ---------- Welcome (ผู้ใช้ครั้งแรก, #/onboarding เมื่อกลับมาแก้): 2 คำถาม ทีละหน้าจอ ข้ามได้ ----------
// เลือกแล้วไปข้อถัดไปทันที ไม่มีปุ่มยืนยัน คำตอบแค่ปรับลำดับและระดับการนำเสนอ ข้อมูลทุกอย่างยังเปิดดูได้เหมือนเดิม
// three personas (poc/data/placement.json has the same wording, used by the 5-question check)
const STAGES = {
  new: { label: "เริ่มจากศูนย์", note: "ยังไม่เคยซื้อหุ้น ยังไม่แน่ใจว่ารายได้กับกำไรต่างกันอย่างไร", experience: "none", level: "beginner" },
  some: { label: "พอรู้พื้นฐาน", note: "รู้จักรายได้ กำไร ปันผล แต่ยังไม่เคยอ่านงบการเงินเอง", experience: "fund", level: "basics" },
  follow: { label: "อ่านงบเองได้", note: "รู้จัก EPS, P/E, อัตรากำไร เคยซื้อหุ้นและอ่านบทวิเคราะห์", experience: "stock", level: "basics" },
};
let placementCache = null;
function placementData() {
  if (!placementCache) placementCache = getJSON("/api/placement").then(r => (r.ok && r.body && Array.isArray(r.body.questions) ? r.body : null));
  return placementCache;
}
const GOAL_CHOICES = [
  ["understand", "เข้าใจบริษัทจากแบรนด์ที่ใช้ทุกวัน"], ["start", "วางแผนเริ่มลงทุนด้วยเงินน้อย"],
  ["research", "ฝึกอ่านบทวิเคราะห์แบบนักวิเคราะห์"], ["follow", "ติดตามหุ้นที่สนใจ"],
];
function profileStage(p) {
  const q = p || readProfile();
  return ({ none: "new", fund: "some", stock: "follow" })[q.experience] || "new";
}
function welcomeNeeded() { return !readProfile().done; }

function welcomeScreen(onDone, editing) {
  const draft = readProfile();
  let step = 0;
  document.body.dataset.welcome = "1";
  const leave = () => { delete document.body.dataset.welcome; onDone(); };
  const finish = () => { draft.done = true; saveProfile(draft); leave(); };
  const skip = () => { const q = readProfile(); q.done = true; saveProfile(q); leave(); };
  const render = () => {
    const first = step === 0;
    const current = first ? profileStage(draft.experience ? draft : {}) : (draft.goals || [])[0];
    const options = first
      ? Object.entries(STAGES).map(([value, o]) => [value, o.label, o.note])
      : GOAL_CHOICES.map(([value, label]) => [value, label, ""]);
    const pick = value => {
      if (first) { const st = STAGES[value]; draft.experience = st.experience; draft.level = st.level; step = 1; render(); }
      else { draft.goals = [value]; finish(); }
    };
    view.className = "welcome";
    // native replaceChildren prints null as the text "null": drop the parts this step does not have (QA 14 Dec)
    view.replaceChildren(...[
      el("aside", { class: "wl-side", "aria-hidden": "true" },
        el("span", { class: "wl-tri" }),
        el("p", {}, "หุ้นอยู่ใกล้กว่าที่คิด"),
        el("div", { class: "wl-logos" }, ["cpall", "advanc", "bjc", "osp", "mint"].map(id => logoPlate(id, "", "wl"))),
        el("small", {}, "7-Eleven, AIS, Big C, M-150 และ Swensen's")),
      el("p", { class: "wl-step" }, el("i", { class: first ? "on" : "on" }), el("i", { class: first ? "" : "on" }), `${step + 1} จาก 2`),
      el("h1", { tabindex: "-1" }, first ? "คุณรู้จักการลงทุนในหุ้นแค่ไหน" : "วันนี้อยากได้อะไรจากหุ้นใกล้ตัว"),
      el("p", { class: "wl-lead" }, first ? "เลือกข้อที่ใกล้ที่สุด เราจะเรียงเนื้อหาและเลือกคำอธิบายให้พอดีกับคุณ ข้อมูลทุกอย่างยังเปิดดูได้เหมือนเดิม" : "เลือกหนึ่งข้อ เราจะเสนอขั้นต่อไปที่ตรงกับเป้าหมายนี้"),
      el("div", { class: "wl-options", role: "group", "aria-label": first ? "ระดับความรู้" : "เป้าหมาย" },
        options.map(([value, label, note]) => {
          const on = (editing || step === 1 || draft.experience) && (first ? (draft.experience && value === current) : value === current);
          return el("button", { type: "button", class: "wl-opt" + (on ? " on" : ""), "aria-pressed": on ? "true" : "false", onclick: () => pick(value) },
            el("span", { class: "wl-t" }, el("strong", {}, label), note ? el("span", {}, note) : null), svgIcon("arrow"));
        })),
      first ? el("button", { type: "button", class: "wl-check", onclick: () => levelCheck(view, stage => {
        const st = STAGES[stage]; draft.experience = st.experience; draft.level = st.level; step = 1; render();
      }, () => render()) }, "ไม่แน่ใจ? ตอบ 5 ข้อสั้น ๆ แล้วเราเลือกให้") : null,
      el("div", { class: "wl-foot" },
        step > 0 ? el("button", { type: "button", class: "link", onclick: () => { step = 0; render(); } }, "ย้อนกลับ") : null,
        el("button", { type: "button", class: "link", onclick: skip }, editing ? "ยกเลิก" : "ข้ามไปเลือกแบรนด์"),
        el("span", { class: "note" }, "คำตอบเก็บในเบราว์เซอร์นี้เท่านั้น เปลี่ยนได้ที่พื้นที่ของฉัน"))].filter(Boolean));
    // focus the heading, not an option: a ring on the first option would look like it is already chosen
    const h = view.querySelector("h1"); if (h) h.focus({ preventScroll: true });
    window.scrollTo(0, 0);
  };
  render();
}
// ---------- แบบทดสอบวัดระดับ 5 ข้อ: ทีละข้อ ไม่มีถูกผิดให้กังวล ผลแค่เลือกระดับ ไม่ส่งคะแนนขึ้นเซิร์ฟเวอร์ ----------
async function levelCheck(view, onPick, onBack) {
  const data = await placementData();
  if (!data) { onBack(); return; }
  const picks = [];
  const show = n => {
    if (n === data.questions.length) { result(); return; }
    const q = data.questions[n];
    view.replaceChildren(
      el("p", { class: "wl-step" }, `ข้อ ${n + 1} จาก ${data.questions.length}`),
      el("h1", { tabindex: "-1" }, q.question),
      el("div", { class: "wl-options", role: "group", "aria-label": "ตัวเลือก" },
        q.options.map((o, i) => el("button", { type: "button", class: "wl-opt", onclick: () => { picks[n] = i; show(n + 1); } },
          el("span", { class: "wl-t" }, el("strong", {}, o)), svgIcon("arrow")))),
      el("div", { class: "wl-foot" }, el("button", { type: "button", class: "link", onclick: () => (n ? show(n - 1) : onBack()) }, "ย้อนกลับ"),
        el("span", { class: "note" }, "ตอบตามที่คิด เลือก \"ไม่แน่ใจ\" ได้ ผลใช้แค่เลือกระดับเนื้อหา")));
    const h = view.querySelector("h1"); if (h) h.focus({ preventScroll: true });
  };
  const result = () => {
    const score = data.questions.reduce((n, q, i) => n + (picks[i] === q.answer ? 1 : 0), 0);
    const stage = (data.bands.find(b => score <= b.max) || data.bands[data.bands.length - 1]).stage;
    const persona = data.personas[stage];
    view.replaceChildren(
      el("p", { class: "wl-step" }, `ตอบถูก ${score} จาก ${data.questions.length} ข้อ`),
      el("h1", { tabindex: "-1" }, `ระดับที่เหมาะกับคุณ: ${persona.label}`),
      el("p", { class: "wl-lead" }, persona.who),
      el("p", { class: "wl-gets" }, el("b", {}, "สิ่งที่คุณจะเห็น: "), persona.gets),
      el("details", { class: "more" }, el("summary", {}, "ดูคำอธิบายแต่ละข้อ"),
        el("ol", { class: "wl-key" }, data.questions.map((q, i) => el("li", {},
          el("b", {}, picks[i] === q.answer ? "ตอบถูก" : `คำตอบที่ถูกคือ “${q.options[q.answer]}”`), " ", q.explanation)))),
      el("div", { class: "wl-options" },
        el("button", { type: "button", class: "wl-opt on", onclick: () => onPick(stage) },
          el("span", { class: "wl-t" }, el("strong", {}, `ใช้ระดับ "${persona.label}" แล้วไปต่อ`)), svgIcon("arrow"))),
      el("div", { class: "wl-foot" }, el("button", { type: "button", class: "link", onclick: onBack }, "เลือกระดับเอง"),
        el("span", { class: "note" }, "เปลี่ยนระดับได้ทุกเมื่อที่หน้าบริษัทหรือพื้นที่ของฉัน")));
    const h = view.querySelector("h1"); if (h) h.focus({ preventScroll: true });
  };
  show(0);
}

function onboardingPage() {
  welcomeScreen(() => { location.hash = "#/"; }, true);
}

// ---------- ขั้นต่อไปที่แนะนำ: หนึ่งเดียว เลือกจากสิ่งที่ทำค้างไว้ เป้าหมาย และระดับ ----------
// Knowledge level sets how complex things are; the GOAL picks the next action.
function recommendedStep() {
  const p = readProfile(), stage = profileStage(p), goal = (p.goals || [])[0];
  const cont = typeof continueStep !== "undefined" ? continueStep() : null;
  if (cont) return { k: "ทำต่อจากครั้งก่อน", t: cont.t, why: "", href: cont.href, label: cont.go || "ไปต่อ", co: cont.co };
  const mine = (typeof readWatch !== "undefined" && readWatch()[0]) || (typeof lastCompany !== "undefined" && lastCompany()) || "cpall";
  const brand = typeof companyOf !== "undefined" ? companyOf(mine).brand : "CPALL";
  if (goal === "start") return { k: "ตรงกับเป้าหมายของคุณ", t: "ลองคำนวณว่างบของคุณซื้อหุ้นได้กี่หุ้น", why: "ใส่ราคาเอง เห็นค่าธรรมเนียมตามที่ Trinity ประกาศ", href: "#/budget", label: "คำนวณงบ", icon: "฿" };
  if (goal === "research") return stage === "new"
    ? { k: "ตรงกับเป้าหมายของคุณ", t: "ฝึกคิดแบบนักวิเคราะห์ ราว 3 นาที", why: "ยอดขายโต 5.5% แต่กำไรโต 20.2% เพราะอะไร", href: "#/practice/cpall-1q26-profit", label: "เริ่มโจทย์", co: "cpall" }
    : { k: "ตรงกับเป้าหมายของคุณ", t: "เทียบผลจริงกับประมาณการของนักวิเคราะห์", why: "ตอบด้วยความคิดของคุณ แล้วเทียบกับเหตุผลของ Trinity", href: "#/practice/cpall-2026-forecast", label: "เริ่มโจทย์", co: "cpall" };
  if (goal === "follow" || stage === "follow") return { k: "ตรงกับเป้าหมายของคุณ", t: `มุมมองนักวิเคราะห์และข่าวล่าสุดของ ${brand}`, why: "บทวิเคราะห์ Trinity วันที่ล่าสุด พร้อมเลขหน้าให้เปิดตรวจ", href: `#/card/${mine}/view`, label: "ดูมุมมอง", co: mine };
  // goal "understand": stay in brand discovery
  return { k: "ตรงกับเป้าหมายของคุณ", t: `เริ่มจาก ${brand} ดูว่าบริษัทหาเงินจากอะไร`, why: "อ่านสั้น ๆ ด้วยภาษาง่าย ทุกตัวเลขมีเลขหน้า", href: `#/card/${mine}`, label: `เปิด ${brand}`, co: mine };
}

function profileSummary(p) {
  const st = STAGES[profileStage(p)], goal = (p.goals || [])[0];
  const g = GOAL_CHOICES.find(x => x[0] === goal);
  // the level label already says how things are explained; a second "คำอธิบาย: มีพื้นฐาน" read like a different level (QA 14 Dec)
  return g ? `ระดับ${st.label} เป้าหมายของคุณคือ${g[1]}` : `ระดับ${st.label}`;
}

// ---------- ปุ่มสลับระดับคำอธิบาย ----------
// เปลี่ยนคำอธิบายในหน้าเดิมทันที ไม่โหลดหน้าใหม่ ตำแหน่งที่อ่านอยู่ไม่เลื่อน และไม่นับสถิติเปิดหน้าซ้ำ
function levelSwitch() {
  const box = el("div", { class: "mode level", role: "group", "aria-label": "ระดับของคุณ" });
  const current = profileStage();
  box.append(el("span", { class: "note" }, "ระดับของคุณ:"),
    ...Object.entries(STAGES).map(([value, st]) => el("button", {
      type: "button", "data-level": value, class: value === current ? "mode-on" : null, "aria-pressed": value === current ? "true" : "false",
      title: st.note,
      onclick: () => {
        if (value === profileStage()) return;
        const p = readProfile(); p.experience = st.experience; p.level = st.level; p.done = true; saveProfile(p);
        // the level changes order, what starts open and which practice comes first: draw the page again, keep the place
        const y = window.scrollY;
        Promise.resolve(route()).then(() => setTimeout(() => window.scrollTo(0, y), 60));
        toast(`เปลี่ยนเป็นระดับ "${st.label}" แล้ว`);
      } }, st.label)));
  return box;
}

function guideContent(key, term) {
  const level = explainLevel();
  if (key === "lesson") {
    return level === "beginner"
      ? [el("span", { class: "guide-tag" }, "มือใหม่"), ` อ่านช้า ๆ ทีละย่อหน้า คำสำคัญอยู่ท้ายบท ถ้าไม่เข้าใจคำไหน ลองถาม AI ว่า "${term || "คำนี้"} คืออะไร"`]
      : [el("span", { class: "guide-tag" }, "มีพื้นฐาน"), " ลองนำแนวคิดในบทนี้ไปใช้กับโจทย์ฝึกคิดของ CPALL แล้วเทียบกับเหตุผลของนักวิเคราะห์"];
  }
  const g = CARD_GUIDE[key];
  return g ? [el("span", { class: "guide-tag" }, LEVELS[level]), " ", g[level]] : [];
}

// คำอธิบายประกอบแต่ละหัวข้อของการ์ด: ข้อเท็จจริงในการ์ดเหมือนเดิม เปลี่ยนแค่คำแนะนำวิธีอ่าน
const CARD_GUIDE = {
  business_model: {
    beginner: "อ่านตรงนี้ก่อน: บริษัทขายอะไร ให้ใคร คิดถึงร้านที่คุณเคยเข้า",
    basics: "ดูว่าธุรกิจไหนเป็นตัวหลัก และบริษัทย่อยที่จดทะเบียนแยก (เช่น CPAXT) ถูกรวมในงบการเงินรวมอย่างไร" },
  revenue_drivers: {
    beginner: "รายได้ = เงินที่บริษัทได้จากการขาย ยังไม่หักค่าใช้จ่าย ร้านเปิดเพิ่มหรือขายได้มากขึ้นทำให้รายได้โต",
    basics: "แยกการเติบโตจากสาขาใหม่ กับยอดขายสาขาเดิม (SSSG) เพราะบอกคุณภาพการเติบโตต่างกัน" },
  actual_results: {
    beginner: "กล่องนี้คือตัวเลขที่เกิดขึ้นแล้ว มาจากรายงานของบริษัท เชื่อถือได้มากกว่าการคาดการณ์",
    basics: "เทียบการเติบโตของกำไรกับยอดขาย ถ้ากำไรโตเร็วกว่า ลองหาว่ามาจากอัตรากำไรหรือค่าใช้จ่ายที่ลดลง" },
  forecast_results: {
    beginner: "กล่องนี้คือการคาดการณ์ของนักวิเคราะห์ ยังไม่เกิดขึ้นจริง และเปลี่ยนได้เมื่อข้อมูลใหม่ออกมา",
    basics: "ประมาณการขึ้นกับสมมติฐานด้านล่าง ลองถามตัวเองว่าสมมติฐานไหนถ้าพลาดจะกระทบตัวเลขมากที่สุด" },
  key_risks: {
    beginner: "ความเสี่ยง = สิ่งที่อาจทำให้ผลออกมาไม่ดีอย่างที่คิด อ่านก่อนตัดสินใจทุกครั้ง",
    basics: "จับคู่แต่ละความเสี่ยงกับสมมติฐานในประมาณการ จะเห็นว่าตัวเลขไหนเปราะบาง" },
  financial_terms: {
    beginner: "ศัพท์ที่เจอบ่อย ถ้ายังไม่คุ้น ลองบทเรียนสั้นหรือ Flashcard",
    basics: "ทบทวนนิยามให้ตรงกับที่รายงานใช้ ก่อนเทียบกับบริษัทอื่น" },
};

function cardGuide(field) {
  return CARD_GUIDE[field] ? el("p", { class: "guide", "data-guide": field }, ...guideContent(field)) : null;
}

// คำนำบทเรียนตามระดับ
function lessonGuide(lesson) {
  const term = (lesson.terms || [])[0] || "";
  return el("p", { class: "guide", "data-guide": "lesson", "data-term": term }, ...guideContent("lesson", term));
}
