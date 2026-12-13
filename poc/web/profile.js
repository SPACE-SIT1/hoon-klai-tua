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
    ["beginner", "มือใหม่ · ศัพท์ยังใหม่ อยากได้คำอธิบายง่าย ๆ"], ["basics", "มีพื้นฐาน · รู้จักกำไร งบการเงิน P/E แล้ว"]] },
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
  return o ? o[1].split(" · ")[0] : "";
}

// ---------- #/onboarding: ทีละข้อ ข้ามได้ทุกข้อ ----------
function onboardingPage() {
  const draft = readProfile();
  let step = 0;
  const finish = () => { draft.done = true; saveProfile(draft); location.hash = "#/onboarding/done"; };
  const render = () => {
    const q = ONBOARD_QUESTIONS[step];
    const chosen = () => q.multi ? (draft[q.key] || []) : draft[q.key];
    const pick = value => {
      if (q.multi) {
        const set = new Set(draft[q.key] || []);
        set.has(value) ? set.delete(value) : set.add(value);
        draft[q.key] = [...set];
      } else draft[q.key] = value;
      render();
      const again = view.querySelector(`.choice[data-value="${value}"]`); if (again) again.focus();
    };
    const next = () => { if (step < ONBOARD_QUESTIONS.length - 1) { step += 1; render(); } else finish(); };
    page("ปรับหุ้นใกล้ตัวให้เหมาะกับคุณ", `ข้อ ${step + 1} จาก ${ONBOARD_QUESTIONS.length} · ไม่ต้องตอบก็ได้ กดข้ามได้ทุกข้อ`,
      el("div", { class: "panel" },
        el("fieldset", { class: "onboard" }, el("legend", {}, q.title),
          q.options.map(([value, label]) => {
            const on = q.multi ? chosen().includes(value) : chosen() === value;
            return el("button", { type: "button", class: on ? "choice on" : "choice", "aria-pressed": on ? "true" : "false", "data-value": value,
              onclick: () => pick(value) }, on ? `✓ ${label}` : label);
          })),
        el("div", { class: "actions" },
          step > 0 ? el("button", { type: "button", class: "secondary", onclick: () => { step -= 1; render(); } }, "← ย้อนกลับ") : null,
          el("button", { type: "button", onclick: next }, step < ONBOARD_QUESTIONS.length - 1 ? "ถัดไป" : "เสร็จแล้ว"),
          el("button", { type: "button", class: "link", onclick: () => { delete draft[q.key]; next(); } }, "ข้ามข้อนี้"),
          el("button", { type: "button", class: "link", onclick: finish }, "ข้ามทั้งหมด"))),
      el("p", { class: "note" }, "คำตอบเก็บไว้ในเบราว์เซอร์นี้เท่านั้น ไม่ส่งขึ้นเซิร์ฟเวอร์และไม่นับเป็นสถิติ ใช้แค่เลือกเนื้อหาและวิธีอธิบายให้ ข้อเท็จจริงและที่มาเหมือนกันทุกคน แก้หรือลบได้ที่พื้นที่ของฉัน"));
  };
  render();
}

// ---------- คำแนะนำเส้นทางจากคำตอบ (ไม่ใช่คำแนะนำการลงทุน) ----------
function profileRecommendations(p) {
  const recs = [];
  const add = (href, label, why) => { if (!recs.some(r => r[0] === href)) recs.push([href, label, why]); };
  const goals = p.goals || [];
  if ((p.level || "beginner") === "beginner") {
    add("#/card/cpall", "อ่านการ์ด CPALL แบบมือใหม่", "เริ่มจากบริษัททำธุรกิจอะไร รายได้มาจากไหน มีคำอธิบายง่าย ๆ ทุกหัวข้อ");
    add("#/learn/actual-vs-forecast", "บทเรียน: ผลจริงกับประมาณการ", "เข้าใจความต่างระหว่างสิ่งที่เกิดแล้วกับสิ่งที่คาดการณ์");
  } else {
    add("#/practice/cpall-2026-forecast", "ฝึกคิด: ผลจริงกับประมาณการ", "ลองวิเคราะห์เองแล้วเทียบกับเหตุผลของนักวิเคราะห์");
    add("#/evolution", "บทวิเคราะห์เปลี่ยนไปอย่างไร", "เทียบสมมติฐานฉบับ พ.ค. กับ พ.ย. 2569");
  }
  if (goals.includes("research")) add("#/practice", "ฝึกคิด 3 โจทย์", "ฝึกอ่านบทวิเคราะห์จากข้อมูลจริง");
  if (goals.includes("understand")) add("#/", "ค้นหุ้นจากแบรนด์ที่ใช้", "พิมพ์ชื่อแบรนด์แล้วดูว่าเป็นของบริษัทไหน");
  if (goals.includes("follow")) add("#/workspace", "พื้นที่ของฉัน", "ติดตามหุ้นและเก็บบันทึกไว้ทบทวน");
  if (p.account === "none") add("#/start", "ขั้นตอนเปิดบัญชี", "ดูว่าต้องเตรียมอะไรก่อน ไปเว็บทางการของ Trinity");
  if (goals.includes("start") || p.experience === "none") add("#/budget", "Budget Explorer", "ลองคำนวณว่างบเท่านี้ซื้อได้กี่หุ้น เสียค่าธรรมเนียมเท่าไร");
  if (p.account === "trinity" || p.account === "both") add("#/services", "บริการของ Trinity ที่ใช้ต่อได้", "ช่องทางติดต่อและบริการสำหรับลูกค้า");
  return recs.slice(0, 4);
}

function profileSummary(p) {
  const parts = [
    p.experience && optionLabel("experience", p.experience),
    p.account && `บัญชี: ${optionLabel("account", p.account)}`,
    `คำอธิบาย: ${LEVELS[p.level || "beginner"]}${p.level ? "" : " (ค่าเริ่มต้น)"}`,
    (p.goals || []).length ? `เป้าหมาย: ${p.goals.map(g => optionLabel("goals", g)).join(", ")}` : null,
  ].filter(Boolean);
  return parts.join(" · ");
}

function recList(p) {
  return el("div", { class: "recs" }, profileRecommendations(p).map(([href, label, why]) =>
    el("a", { class: "panel pick", href }, el("strong", {}, label), el("span", { class: "note" }, why))));
}

function onboardingDone() {
  const p = readProfile();
  page("แนะนำเส้นทางสำหรับคุณ", profileSummary(p),
    recList(p),
    el("p", { class: "note" }, "เส้นทางนี้เลือกจากคำตอบของคุณเพื่อการเรียนรู้เท่านั้น ไม่ใช่คำแนะนำการลงทุน"),
    el("div", { class: "actions" },
      el("a", { class: "button", href: "#/" }, "ไปหน้าแรก"),
      el("a", { class: "button secondary", href: "#/onboarding" }, "แก้คำตอบ")));
}

// ---------- กล่องบนหน้าแรก: ชวนตอบ หรือแสดงเส้นทางที่แนะนำ ----------
function profileHome() {
  const p = readProfile();
  if (!p.done) {
    // a slim, skippable strip: the home page itself already says what to do first
    return el("div", { class: "onboard-invite" },
      el("span", {}, "อยากให้แนะนำว่าควรเริ่มตรงไหน ตอบ 4 ข้อสั้น ๆ ราว 30 วินาที"),
      el("a", { href: "#/onboarding" }, "เริ่มตอบ"),
      el("button", { type: "button", class: "link", onclick: e => {
        const q = readProfile(); q.done = true; saveProfile(q); e.target.closest(".onboard-invite").remove();
      } }, "ไม่ตอนนี้"));
  }
  return el("div", { class: "panel" },
    el("h2", { style: "margin-top:0" }, "แนะนำสำหรับคุณ"),
    el("p", { class: "note" }, profileSummary(p), " · ", el("a", { href: "#/onboarding" }, "แก้คำตอบ")),
    recList(p));
}

// ---------- ปุ่มสลับระดับคำอธิบาย ----------
// เปลี่ยนคำอธิบายในหน้าเดิมทันที ไม่โหลดหน้าใหม่ ตำแหน่งที่อ่านอยู่ไม่เลื่อน และไม่นับสถิติเปิดหน้าซ้ำ
function levelSwitch() {
  const box = el("div", { class: "mode level", role: "group", "aria-label": "ระดับคำอธิบาย" });
  const paint = () => {
    const current = explainLevel();
    box.replaceChildren(el("span", { class: "note" }, "อธิบายแบบ:"),
      ...Object.entries(LEVELS).map(([value, label]) => el("button", {
        type: "button", "data-level": value, class: value === current ? "mode-on" : null, "aria-pressed": value === current ? "true" : "false",
        onclick: () => {
          if (value === explainLevel()) return;
          setLevel(value); paint();
          document.querySelectorAll("[data-guide]").forEach(node => node.replaceChildren(...guideContent(node.dataset.guide, node.dataset.term)));
          // on a company page the level only decides whether the report's own wording is shown open
          document.querySelectorAll("details[data-orig]").forEach(d => { d.open = value === "basics"; });
          const again = box.querySelector(`[data-level="${value}"]`); if (again) again.focus({ preventScroll: true });
        } }, label)));
  };
  paint();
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
