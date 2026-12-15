// คู่มือและการแนะนำผู้ใช้ครั้งแรก (SiT 15 ธ.ค. 2569: "ใช้ครั้งแรกแล้วไม่รู้ว่ามีอะไรบ้าง ปุ่มไหนทำอะไร")
// 4 ส่วน ข้ามได้ทุกส่วน และเปิดดูซ้ำได้จากปุ่ม ? มุมบน (#/guide):
//   1) หน้าแนะนำ 3 หน้า ก่อนคำถาม Welcome     2) ทัวร์ชี้ปุ่มหลักบนหน้าแรก
//   3) คำแนะนำครั้งแรกในแต่ละหน้า              4) หน้าคู่มือ #/guide
// สิ่งที่ดูแล้วจำไว้ใน localStorage "hkt-guide" ของเบราว์เซอร์นี้เท่านั้น ไม่ส่งขึ้นเซิร์ฟเวอร์
// โหลดก่อน app.js: ใช้ el(), page(), svgIcon(), readStore(), track() ของ app.js ตอนเรียกใช้เท่านั้น

const GUIDE_KEY = "hkt-guide";

function guideState() {
  const s = readStore(GUIDE_KEY, {}, v => v !== null && typeof v === "object" && !Array.isArray(v));
  return { intro: s.intro === true, tour: s.tour === true, tips: Array.isArray(s.tips) ? s.tips.filter(x => typeof x === "string") : [] };
}
function saveGuide(change) { localStorage.setItem(GUIDE_KEY, JSON.stringify({ ...guideState(), ...change })); }

// ---------- 1) หน้าแนะนำ 3 หน้า ----------
const INTRO_SLIDES = [
  { k: "หุ้นใกล้ตัวคืออะไร", t: "รู้จักหุ้นจากแบรนด์ที่คุณใช้ทุกวัน",
    lead: "พิมพ์ชื่อร้านหรือสินค้าที่คุณรู้จัก แล้วดูว่าบริษัทเบื้องหลังทำธุรกิจอะไร ทำเงินได้เท่าไร และนักวิเคราะห์ Trinity มองอย่างไร",
    points: [
      ["doc", "ข้อมูลจริง ตรวจได้", "มาจากรายงานประจำปี (One Report 2568) และบทวิเคราะห์ของ Trinity ทุกตัวเลขมีเลขหน้า กดเปิดต้นฉบับได้"],
      ["search", "เริ่มจากสิ่งที่คุ้นเคย", "ตอนนี้มี 5 บริษัท: 7-Eleven (CPALL), AIS (ADVANC), Big C (BJC), M-150 (OSP) และ Swensen's (MINT)"]] },
  { k: "ทำอะไรได้บ้าง", t: "เข้าใจก่อน เริ่มเมื่อพร้อม เรียนต่อเนื่อง",
    lead: "ใช้ส่วนไหนก่อนก็ได้ ไม่ต้องเรียนตามลำดับ และไม่ต้องสมัครสมาชิก",
    points: [
      ["bulb", "เข้าใจ (Understand)", "อ่านหน้าบริษัทแบบภาษาง่าย ถาม AI จากรายงานจริง เรียนบทสั้น 2 นาที และฝึกคิดแล้วเทียบเหตุผลกับนักวิเคราะห์"],
      ["baht", "เริ่มตามความพร้อม (Start Small)", "คำนวณว่างบของคุณซื้อหุ้นได้กี่หุ้นและเสียค่าธรรมเนียมเท่าไร ดูขั้นตอนเปิดบัญชีกับ Trinity"],
      ["bookmark", "เรียนต่อเนื่อง (Grow Together)", "ติดตามบริษัทที่สนใจ เก็บคำตอบฝึกคิดไว้ทบทวน และดูว่าบทวิเคราะห์เปลี่ยนไปอย่างไร"]] },
  { k: "ก่อนเริ่ม", t: "เราช่วยให้คุณเข้าใจ ไม่ได้บอกให้ซื้อ",
    lead: "หุ้นใกล้ตัวเป็นผู้ช่วยศึกษาการลงทุน ไม่ใช่แอปซื้อขายหุ้น",
    points: [
      ["chat", "ไม่บอกว่าคุณควรซื้อตัวไหน", "ถ้าถามว่า \"ควรซื้อไหม\" AI จะอธิบายว่าทำไมตอบแทนไม่ได้ แล้วแสดงมุมมองนักวิเคราะห์ Trinity พร้อมที่มา ให้คุณตัดสินใจเอง"],
      ["lock", "ข้อมูลของคุณอยู่ในเครื่องนี้", "สิ่งที่คุณเลือก ติดตาม และบันทึก เก็บในเบราว์เซอร์นี้เท่านั้น ซื้อขายจริงทำผ่านระบบทางการของ Trinity"]] },
];

const GUIDE_ICONS = {
  doc: "M7 3.5h7l4 4v13H7zM14 3.5v4h4M9.5 12h6M9.5 15.5h6",
  search: "M10.5 4a6.5 6.5 0 110 13 6.5 6.5 0 010-13zM15.5 15.5L21 21",
  bulb: "M9 18h6M10 21h4M12 3a6 6 0 00-3.5 10.9V16h7v-2.1A6 6 0 0012 3z",
  baht: "M9 4v16M9 6h4.5a3 3 0 010 6H9M9 12h5a3.5 3.5 0 010 7H9M12 4v2M12 19v1",
  bookmark: "M6.5 3.5h11v17l-5.5-4-5.5 4z",
  chat: "M4 5.5h16v11H10l-5 4v-4H4z",
  lock: "M6 10.5h12v10H6zM8.5 10.5V8a3.5 3.5 0 017 0v2.5",
  learn: "M4 5c3-1 6-1 8 1 2-2 5-2 8-1v13.5c-3-1-6-1-8 1-2-2-5-2-8-1zM12 6v13.5",
  user: "M12 4.7a3.8 3.8 0 110 7.6 3.8 3.8 0 010-7.6zM4.5 20.5a7.5 7.5 0 0115 0",
  info: "M12 3a9 9 0 110 18 9 9 0 010-18zM12 11v5.5M12 7.6v.4",
};
function guideIcon(name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24"); svg.setAttribute("aria-hidden", "true"); svg.setAttribute("class", "gd-ic");
  const p = document.createElementNS("http://www.w3.org/2000/svg", "path");
  p.setAttribute("d", GUIDE_ICONS[name] || GUIDE_ICONS.info);
  svg.append(p);
  return svg;
}

function introNeeded() { return !guideState().intro; }

// onDone runs after the last slide or "ข้าม"; replay=true comes from the guide page
function introScreen(onDone, replay) {
  const view = document.getElementById("view");
  let i = 0;
  document.body.dataset.welcome = "1";
  const leave = how => {
    saveGuide({ intro: true });
    track("guide_intro", { how, slide: i + 1 });
    delete document.body.dataset.welcome;
    onDone();
  };
  const render = () => {
    const s = INTRO_SLIDES[i], last = i === INTRO_SLIDES.length - 1;
    view.className = "welcome intro";
    view.replaceChildren(
      el("aside", { class: "wl-side", "aria-hidden": "true" },
        el("span", { class: "wl-tri" }),
        el("p", {}, "หุ้นอยู่ใกล้กว่าที่คิด"),
        el("div", { class: "wl-logos" }, ["cpall", "advanc", "bjc", "osp", "mint"].map(id => logoPlate(id, "", "wl"))),
        el("small", {}, "7-Eleven · AIS · Big C · M-150 · Swensen's")),
      el("div", { class: "intro-top" },
        el("p", { class: "wl-step" }, INTRO_SLIDES.map((_, n) => el("i", { class: n <= i ? "on" : "" })), `${s.k} · ${i + 1} จาก ${INTRO_SLIDES.length}`),
        last ? null : el("button", { type: "button", class: "link intro-skip", onclick: () => leave("skip") }, replay ? "กลับไปคู่มือ" : "ข้าม")),
      el("h1", { tabindex: "-1" }, s.t),
      el("p", { class: "wl-lead" }, s.lead),
      el("ul", { class: "intro-points" }, s.points.map(([icon, title, text]) =>
        el("li", {}, el("span", { class: "ip-ic" }, guideIcon(icon)), el("span", {}, el("strong", {}, title), el("span", {}, text))))),
      el("div", { class: "intro-nav" },
        i > 0 ? el("button", { type: "button", class: "secondary", onclick: () => { i -= 1; render(); } }, "ย้อนกลับ") : null,
        el("button", { type: "button", class: "intro-next", onclick: () => { if (last) leave("done"); else { i += 1; render(); } } },
          last ? (replay ? "กลับไปคู่มือ" : "เริ่มใช้งาน") : "ถัดไป")),
      el("div", { class: "wl-foot" }, el("span", { class: "note" }, "ดูหน้านี้ซ้ำได้ทุกเมื่อจากปุ่ม ? มุมขวาบน")));
    const h = view.querySelector("h1"); if (h) h.focus({ preventScroll: true });
    window.scrollTo(0, 0);
  };
  render();
}

// ---------- 2) ทัวร์ชี้ปุ่มหลักบนหน้าแรก ----------
// each step names the elements it may point at; the first one visible on this screen size is used
const TOUR_STEPS = [
  { at: [".search1"], t: "ค้นหาแบรนด์ที่คุณรู้จัก",
    d: "พิมพ์ชื่อร้าน สินค้า บริษัท หรือชื่อหุ้น เช่น เซเว่น, AIS หรือ CPALL แล้วเลือกจากรายการ เพื่อเปิดหน้าบริษัทนั้น" },
  { at: [".brand-grid3 .bc"], t: "การ์ดบริษัท",
    d: "แตะการ์ดเพื่อเปิดหน้าบริษัท: ทำธุรกิจอะไร ทำเงินได้เท่าไร โอกาสและความเสี่ยง และมุมมองนักวิเคราะห์ Trinity ปุ่ม \"ติดตาม\" เก็บบริษัทไว้ในพื้นที่ของฉัน" },
  { at: ["#bn-ask", ".topnav [data-nav='#/ask']"], t: "ถาม AI",
    d: "พิมพ์คำถามภาษาธรรมดาได้เลย AI ตอบจากรายงานจริงพร้อมเลขหน้าให้ตรวจ ถ้ากดตอนเปิดหน้าบริษัทอยู่ จะถามเรื่องบริษัทนั้นทันที" },
  { at: [".bottomnav [data-nav='#/learn']", ".topnav [data-nav='#/learn']"], t: "เรียนรู้",
    d: "บทเรียนสั้นไม่เกิน 2 นาที Flashcard ทบทวนศัพท์ และแบบทดสอบ เลือกเรียนเฉพาะเรื่องที่ยังไม่เข้าใจได้" },
  { at: [".bottomnav [data-nav='#/practice']", ".topnav [data-nav='#/practice']"], t: "ฝึกคิด",
    d: "โจทย์จากตัวเลขจริง ลองสรุปด้วยความคิดของคุณ แล้วเทียบเหตุผลกับนักวิเคราะห์ Trinity มี AI ช่วยเช็กว่าคำตอบตรงประเด็นไหนบ้าง" },
  { at: [".bottomnav [data-nav='#/workspace']", ".site-act [data-nav='#/workspace']"], t: "พื้นที่ของฉัน",
    d: "รวมบริษัทที่ติดตาม คำตอบที่บันทึกไว้ เครื่องคำนวณงบซื้อหุ้นแรก ขั้นตอนเปิดบัญชี และบริการของ Trinity" },
  { at: [".help-btn"], t: "กลับมาดูได้ทุกเมื่อ",
    d: "แตะปุ่ม ? เพื่อเปิดคู่มือ: อ่านว่าแต่ละปุ่มทำอะไร ดูทัวร์นี้อีกครั้ง หรือดูหน้าแนะนำซ้ำ" },
];

function visibleTarget(selectors) {
  for (const sel of selectors) {
    const node = document.querySelector(sel);
    if (node && node.getClientRects().length) {
      const r = node.getBoundingClientRect();
      if (r.width > 0 && r.height > 0 && getComputedStyle(node).visibility !== "hidden") return node;
    }
  }
  return null;
}

function tourNeeded() { const s = guideState(); return s.intro && !s.tour; }

let tourOpen = null;
// waits for the home page (rendered by Preact after a module import) before pointing at anything
function startTour(force) {
  if (tourOpen || (!force && !tourNeeded())) return;
  let tries = 0;
  const wait = () => {
    if (location.hash && location.hash !== "#/") return;
    if (document.querySelector(".brand-grid3 .bc")) runTour();
    else if (++tries < 60) setTimeout(wait, 100);
  };
  wait();
}

function runTour() {
  const steps = TOUR_STEPS.filter(s => visibleTarget(s.at));
  if (!steps.length) return;
  let i = 0, target = null;
  const layer = el("div", { class: "tour-layer" });
  const hole = el("div", { class: "tour-hole", "aria-hidden": "true" });
  const title = el("h2", { id: "tour-title" });
  const text = el("p", {});
  const count = el("span", { class: "tour-count" });
  const back = el("button", { type: "button", class: "secondary", onclick: () => go(i - 1) }, "ย้อนกลับ");
  const next = el("button", { type: "button", onclick: () => (i === steps.length - 1 ? close("done") : go(i + 1)) });
  const pop = el("div", { class: "tour-pop", role: "dialog", "aria-modal": "true", "aria-labelledby": "tour-title" },
    count, title, text,
    el("div", { class: "tour-act" },
      el("button", { type: "button", class: "link", onclick: () => close("skip") }, "ข้ามทัวร์"),
      el("span", { class: "tour-btns" }, back, next)));
  const place = () => {
    if (!target) return;
    const r = target.getBoundingClientRect(), pad = 6;
    Object.assign(hole.style, { top: `${r.top - pad}px`, left: `${r.left - pad}px`, width: `${r.width + pad * 2}px`, height: `${r.height + pad * 2}px` });
    const vw = document.documentElement.clientWidth, vh = window.innerHeight;
    const w = Math.min(340, vw - 24);
    pop.style.width = `${w}px`;
    const ph = pop.offsetHeight;
    const below = r.bottom + pad + 12, above = r.top - pad - 12 - ph;
    const top = below + ph <= vh - 8 ? below : Math.max(8, above);
    const left = Math.min(Math.max(12, r.left + r.width / 2 - w / 2), vw - w - 12);
    Object.assign(pop.style, { top: `${top}px`, left: `${left}px` });
  };
  const go = n => {
    i = Math.max(0, Math.min(n, steps.length - 1));
    const s = steps[i];
    target = visibleTarget(s.at);
    if (!target) { close("lost"); return; }
    const fixed = getComputedStyle(target).position === "fixed" || target.closest(".bottomnav, .site");
    if (!fixed) target.scrollIntoView({ block: "center", behavior: "instant" });
    title.textContent = s.t; text.textContent = s.d;
    count.textContent = `${i + 1} จาก ${steps.length}`;
    back.style.display = i === 0 ? "none" : "";
    next.textContent = i === steps.length - 1 ? "เข้าใจแล้ว เริ่มใช้งาน" : "ถัดไป";
    requestAnimationFrame(place);
    next.focus({ preventScroll: true });
  };
  const key = e => {
    if (e.key === "Escape") { e.preventDefault(); close("skip"); }
    else if (e.key === "ArrowRight") { e.preventDefault(); next.click(); }
    else if (e.key === "ArrowLeft" && i > 0) { e.preventDefault(); go(i - 1); }
    else if (e.key === "Tab") { // keep focus inside the tour box
      const f = [...pop.querySelectorAll("button:not([hidden])")];
      const at = f.indexOf(document.activeElement);
      if (e.shiftKey && at <= 0) { e.preventDefault(); f[f.length - 1].focus(); }
      else if (!e.shiftKey && at === f.length - 1) { e.preventDefault(); f[0].focus(); }
    }
  };
  const close = how => {
    saveGuide({ tour: true });
    track("guide_tour", { how, step: i + 1 });
    window.removeEventListener("resize", place); window.removeEventListener("scroll", place, true);
    window.removeEventListener("keydown", key, true); window.removeEventListener("hashchange", onHash);
    layer.remove(); hole.remove(); pop.remove();
    document.body.classList.remove("touring");
    tourOpen = null;
    if (how === "done" || how === "skip") toast("ดูทัวร์ซ้ำได้จากปุ่ม ? มุมขวาบน");
  };
  const onHash = () => close("left");
  tourOpen = close;
  document.body.classList.add("touring");
  document.body.append(layer, hole, pop);
  window.addEventListener("resize", place); window.addEventListener("scroll", place, true);
  window.addEventListener("keydown", key, true); window.addEventListener("hashchange", onHash);
  go(0);
}

// ---------- 3) คำแนะนำครั้งแรกในแต่ละหน้า ----------
const PAGE_TIPS = {
  card: { t: "หน้าบริษัทอ่านอย่างไร", points: [
    "อ่านทีละส่วน: ธุรกิจ → ผลประกอบการ → ความเสี่ยง → มุมมอง Trinity แตะชื่อส่วนเพื่อข้ามไปได้",
    "แตะ ⓘ ดูความหมายศัพท์ แตะ \"หน้า …\" เปิดรายงานต้นฉบับ",
    "\"ระดับของคุณ\" ปรับความละเอียด \"ติดตาม\" เก็บบริษัทไว้ในพื้นที่ของฉัน"] },
  ask: { t: "ถาม AI ใช้อย่างไร", points: [
    "เลือกบริษัทเพื่อถามเจาะ หรือ \"ทั่วไป\" สำหรับเรื่องพื้นฐาน เช่น P/E คืออะไร",
    "บรรทัดตัวหนาคือข้อสรุป ด้านล่างมีเลขหน้าเอกสารที่ใช้ตอบ ข้อมูลไม่พอ AI จะบอกตรง ๆ",
    "AI ไม่ตอบว่าควรซื้อหรือขาย แต่แสดงมุมมองนักวิเคราะห์ Trinity พร้อมที่มาให้คุณตัดสินใจเอง"] },
  practice: { t: "ฝึกคิดทำอย่างไร", points: [
    "เริ่มจากโจทย์ที่ติดป้าย \"เหมาะกับระดับคุณ\" ใช้ตัวเลขจริง ราว 3 นาทีต่อข้อ",
    "ตอบด้วยคำของคุณ: ข้อสรุป หลักฐาน ความเสี่ยง ไม่ถนัดเขียนก็เลือกจากตัวเลือกได้",
    "กด \"เทียบกับนักวิเคราะห์\" ดูเหตุผลของ Trinity และให้ AI ช่วยเช็กคำตอบ"] },
  learn: { t: "เรียนรู้แบบไม่ต้องเรียงลำดับ", how: "learn", points: [
    "บทเรียนละไม่เกิน 2 นาที เลือกเฉพาะเรื่องที่ยังไม่เข้าใจได้",
    "Flashcard ทบทวนศัพท์ แบบทดสอบเช็กความเข้าใจ ตรวจทันที",
    "\"ความรู้พื้นฐาน\" รวมคำอย่าง EPS, P/E, ปันผล"] },
  workspace: { t: "พื้นที่ของฉันมีอะไร", points: [
    "บริษัทที่ติดตาม คำตอบฝึกคิดที่บันทึก และสิ่งที่ทำค้างไว้",
    "เครื่องมือเริ่มลงทุน: คำนวณงบซื้อหุ้นแรก ขั้นตอนเปิดบัญชี บริการ Trinity",
    "เก็บในเบราว์เซอร์นี้ ล้างข้อมูลเบราว์เซอร์หรือเปลี่ยนเครื่องจะไม่ตามไป"] },
};

// the first time someone opens one of these pages, one dismissible box under the page title says what is on it
function pageTip(key) {
  const tip = PAGE_TIPS[key];
  const view = document.getElementById("view");
  if (!tip || !view || document.body.dataset.welcome || guideState().tips.includes(key) || view.querySelector(".page-tip")) return;
  const box = el("aside", { class: "page-tip", "aria-label": `คำแนะนำ: ${tip.t}` },
    el("p", { class: "pt-k" }, guideIcon("info"), "ครั้งแรกในหน้านี้"),
    el("h2", {}, tip.t),
    el("ul", {}, tip.points.map(p => el("li", {}, p))),
    el("div", { class: "pt-act" },
      el("button", { type: "button", onclick: () => {
        saveGuide({ tips: [...new Set([...guideState().tips, key])] });
        track("guide_tip", { page: key });
        box.remove();
      } }, "เข้าใจแล้ว"),
      el("a", { href: `#/guide/${tip.how || key}` }, "ดูวิธีใช้ทีละขั้น")));
  // under the page heading: climb from the h1 to the block that holds it, then skip the lead line
  const h = view.querySelector("h1");
  if (!h) { view.prepend(box); return; }
  let anchor = h;
  while (anchor.parentElement && anchor.parentElement !== view && anchor.parentElement.children.length < 4) anchor = anchor.parentElement;
  const after = anchor.nextElementSibling && anchor.nextElementSibling.classList.contains("lead") ? anchor.nextElementSibling : anchor;
  after.after(box);
}

function guideAfterRoute(hash) {
  const key = (hash.match(/^#\/([a-z]+)/) || [, ""])[1];
  const tipKey = { card: "card", ask: "ask", practice: hash === "#/practice" ? "practice" : null, learn: hash === "#/learn" ? "learn" : null, workspace: "workspace" }[key];
  if (tipKey) pageTip(tipKey);
}

// ---------- 4) หน้าคู่มือ #/guide ----------
const GUIDE_MENU = [
  ["search", "สำรวจแบรนด์", "หน้าแรก ค้นหาและเลือกบริษัทจากแบรนด์ที่คุณรู้จัก"],
  ["learn", "เรียนรู้", "บทเรียนสั้น Flashcard แบบทดสอบ และความรู้พื้นฐาน"],
  ["chat", "ถาม AI", "ถามเรื่องบริษัทหรือการลงทุนทั่วไป ตอบจากเอกสารพร้อมเลขหน้า"],
  ["bulb", "ฝึกคิด", "โจทย์จากตัวเลขจริง เทียบเหตุผลของคุณกับนักวิเคราะห์ Trinity"],
  ["user", "ของฉัน / พื้นที่ของฉัน", "บริษัทที่ติดตาม คำตอบที่บันทึก และเครื่องมือเริ่มลงทุน"],
  ["baht", "เปิดบัญชีกับ Trinity (มุมขวาบนบนคอมพิวเตอร์)", "ขั้นตอนก่อนเปิดบัญชี แล้วพาไปหน้าเปิดบัญชีทางการของ Trinity"],
];

// each feature: [id, name, what it does, link, link label, how-to steps]; #/guide/<id> opens its steps
const GUIDE_FEATURES = [
  ["Understand · เข้าใจหุ้นก่อนลงทุน", [
    ["search", "ค้นจากแบรนด์", "พิมพ์ชื่อร้าน สินค้า หรือชื่อหุ้น แล้วรู้ว่าเป็นของบริษัทไหน", "#/", "ไปหน้าแรก", [
      "ที่หน้าแรก พิมพ์ในช่องค้นหา เช่น \"เซเว่น\", \"AIS\" หรือ \"CPALL\"",
      "เลือกบริษัทจากรายการที่ขึ้นมา หรือกดปุ่ม \"ค้นหา\"",
      "ไม่อยากพิมพ์ก็แตะการ์ดโลโก้แบรนด์ใต้ช่องค้นหาได้เลย",
      "แตะ \"ติดตาม\" บนการ์ด เพื่อเก็บบริษัทนั้นไว้ในพื้นที่ของฉัน"]],
    ["level", "ตั้งระดับและเป้าหมายของคุณ", "เว็บเรียงเนื้อหาและเลือกความละเอียดของคำอธิบายให้ตรงกับคุณ", "#/onboarding", "ตอบ 2 ข้อ", [
      "ครั้งแรกที่เข้าเว็บ ตอบ 2 ข้อ: รู้จักการลงทุนแค่ไหน และอยากได้อะไรจากเว็บนี้ (ข้ามได้)",
      "ไม่แน่ใจระดับตัวเอง กด \"ไม่แน่ใจ? ตอบ 5 ข้อสั้น ๆ แล้วเราเลือกให้\"",
      "เปลี่ยนระดับได้ทุกเมื่อที่ปุ่ม \"ระดับของคุณ\" บนหน้าบริษัท หรือ \"แก้คำตอบ\" ในพื้นที่ของฉัน",
      "ระดับเปลี่ยนแค่ลำดับและความละเอียด ตัวเลขและที่มาเหมือนเดิมทุกระดับ"]],
    ["card", "หน้าบริษัท (Research Card)", "สรุปธุรกิจ ผลประกอบการ ประมาณการ โอกาส ความเสี่ยง จากรายงานจริง ทุกข้อมีเลขหน้า", "#/card/cpall", "เปิด 7-Eleven", [
      "เปิดจากหน้าแรก: ค้นหาหรือแตะการ์ดแบรนด์",
      "แตะชื่อส่วนในแถบด้านบน (ธุรกิจ / ผลประกอบการ / โอกาสและความเสี่ยง / มุมมอง Trinity) เพื่อข้ามไปส่วนนั้น",
      "อ่านประโยคสั้นก่อน แล้วกด \"อ่านเพิ่ม\" เมื่ออยากเห็นรายละเอียดและข้อความต้นฉบับจากรายงาน",
      "คำไหนไม่คุ้น แตะ ⓘ ข้างคำนั้น ตัวเลขไหนอยากตรวจ แตะ \"หน้า …\" เพื่อเปิด PDF หน้านั้น",
      "ท้ายหน้ามีขั้นต่อไปที่แนะนำ หรือกด \"ถาม AI\" เพื่อถามเรื่องบริษัทนี้ต่อ"]],
    ["analyst", "มุมมองนักวิเคราะห์ Trinity", "คำแนะนำ ราคาเป้าหมาย เหตุผล และความเสี่ยงจากบทวิเคราะห์ พร้อมวันที่ออกบท", "#/card/cpall/view", "ดูมุมมอง", [
      "เปิดหน้าบริษัท แล้วแตะ \"มุมมอง Trinity\" ในแถบด้านบน",
      "ดูคำแนะนำ ราคาเป้าหมาย และวันที่ออกบทวิเคราะห์",
      "อ่านเหตุผลและความเสี่ยงที่ยกมาจากบทวิเคราะห์ แตะเลขหน้าเพื่อเปิดฉบับเต็ม",
      "เป็นความเห็น ณ วันที่ออกบท ราคาวันนี้อาจต่างไปแล้ว ใช้ประกอบการคิดของคุณเอง ไม่ใช่คำแนะนำส่วนบุคคล"]],
    ["ask", "ถาม AI", "ตอบจากรายงานบริษัท บทวิเคราะห์ และบทเรียน ไม่แนะนำซื้อขาย", "#/ask", "ลองถาม", [
      "กด \"ถาม AI\" ในเมนู (บนมือถือคือปุ่มกลมตรงกลางด้านล่าง) ถ้ากดตอนอยู่หน้าบริษัท จะถามเรื่องบริษัทนั้นทันที",
      "เลือกเรื่องที่จะถามด้านบน: \"ทั่วไป\" สำหรับความรู้พื้นฐาน หรือเลือกบริษัท (ไม่บังคับ)",
      "พิมพ์คำถามแล้วกด \"ส่งคำถาม\" หรือแตะคำถามตัวอย่าง รอ 5–15 วินาที",
      "อ่านบรรทัดตัวหนาก่อน (ข้อสรุป) แล้วดูรายละเอียดและ \"ที่มา\" แตะเลขหน้าเพื่อตรวจเอง",
      "ถามต่อในเรื่องเดิมได้ เช่น \"แล้วปีก่อนล่ะ\" เปลี่ยนเรื่องกด \"เริ่มเรื่องใหม่\" ถ้าคำตอบดูผิด กด \"คำตอบนี้ผิด?\""]],
    ["learn", "บทเรียนสั้นและความรู้พื้นฐาน", "เรื่องละไม่เกิน 2 นาที เช่น EPS, อัตรากำไร, P/E, อ่านความเสี่ยง", "#/learn", "เปิดบทเรียน", [
      "กด \"เรียนรู้\" ในเมนู",
      "เลือกบทที่อยากรู้ ไม่ต้องเรียนตามลำดับ บทที่อ่านแล้วจะมี ✓",
      "อ่านจบ กด \"เข้าใจแล้ว อ่านเรื่องถัดไป\" หรือกดกลับไปดูตัวเลขจริงของบริษัท",
      "อยากดูศัพท์ทั้งหมดแบบสั้น ๆ กด \"ความรู้พื้นฐาน\" ในหน้าเรียนรู้"]],
    ["review", "Flashcard และแบบทดสอบ", "ทบทวนศัพท์และเช็กความเข้าใจ ตรวจทันที", "#/flashcards", "เปิด Flashcard", [
      "ในหน้าเรียนรู้ กด \"Flashcard\" หรือ \"แบบทดสอบ\" (สลับกันได้ที่แถบด้านบน)",
      "Flashcard: แตะการ์ดเพื่อพลิกดูความหมาย แล้วกด \"จำได้แล้ว\" หรือ \"ทบทวนอีกครั้ง\"",
      "แบบทดสอบ: เลือกคำตอบทุกข้อ แล้วกด \"ส่งคำตอบ\" ระบบตรวจทันทีพร้อมคำอธิบายแต่ละข้อ",
      "อยากลองอีกรอบ กด \"ทำใหม่\" หรือกด \"ทบทวนด้วย Flashcard\""]],
    ["practice", "ฝึกคิด (Think & Compare)", "ตอบโจทย์ด้วยเหตุผลของคุณ แล้วเทียบกับนักวิเคราะห์ มี AI ช่วยเช็กคำตอบ", "#/practice", "ลองฝึกคิด", [
      "กด \"ฝึกคิด\" ในเมนู แล้วเลือกโจทย์ เริ่มจากข้อที่มีป้าย \"เหมาะกับระดับคุณ\" ก็ได้",
      "อ่านสถานการณ์และตัวเลขจริงจากบทวิเคราะห์ Trinity",
      "ตอบด้วยคำของคุณ: คิดว่าเพราะอะไร หลักฐานที่ใช้ และอะไรทำให้ข้อสรุปผิดได้ ถ้ายังไม่ถนัดเขียน กด \"ลองแบบแตะเลือกคำตอบ\"",
      "กด \"เทียบกับนักวิเคราะห์\" เพื่อดูเหตุผลของ Trinity พร้อมเลขหน้า",
      "กด \"ให้ AI ช่วยเช็กคำตอบ\" ระบบบอกทีละประเด็นว่า ตรงแล้ว / ตรงบางส่วน / ยังไม่ได้พูดถึง",
      "กด \"บันทึกคำตอบไว้ทบทวน\" แล้วกลับมาดูหรือแก้ได้ในพื้นที่ของฉัน"]]]],
  ["Start Small · เริ่มตามความพร้อม", [
    ["budget", "คำนวณงบซื้อหุ้น (Budget Explorer)", "ใส่งบและราคาเอง ดูว่าซื้อได้กี่หุ้น ค่าธรรมเนียมตามที่ Trinity ประกาศ", "#/budget", "ลองคำนวณ", [
      "ในพื้นที่ของฉัน กด \"คำนวณงบซื้อหุ้นแรก\"",
      "กรอก \"งบที่อยากลองตั้ง\" เป็นบาท",
      "กรอกราคาหุ้นต่อหุ้นเอง (ดูราคาล่าสุดได้จากแอปซื้อขายหรือเว็บตลาดหลักทรัพย์)",
      "ดูผล: ซื้อได้กี่หุ้น มูลค่าหุ้น ค่าธรรมเนียม และรวมจ่าย ถ้าต่ำกว่า 100 หุ้น ระบบบอกว่าต้องซื้อในกระดานเศษหุ้น (Odd Lot)",
      "ลองเปลี่ยนงบดูว่าค่าธรรมเนียมขั้นต่ำกินสัดส่วนเงินเท่าไร ผลเป็นการประมาณ ไม่ใช่คำแนะนำ"]],
    ["start", "ขั้นตอนเปิดบัญชี", "เตรียมอะไรบ้าง แล้วพาไปหน้าเปิดบัญชีออนไลน์ของ Trinity", "#/start", "ดูขั้นตอน", [
      "กด \"เปิดบัญชีกับ Trinity\" (มุมขวาบนบนคอมพิวเตอร์ หรือในพื้นที่ของฉัน)",
      "อ่าน \"ถามตัวเองก่อน\" ว่าพร้อมลงทุนหรือยัง",
      "ไล่ขั้นตอน: เตรียมเอกสาร → กรอกข้อมูลและทำแบบประเมินความเหมาะสม → ยืนยันตัวตน → รออนุมัติ → ฝากเงิน ติ๊กเก็บไว้ได้ในเครื่องนี้",
      "พร้อมแล้วกด \"ไปหน้าเปิดบัญชีออนไลน์ของ Trinity\" อยากคุยก่อนกด \"ดูช่องทางติดต่อเจ้าหน้าที่\""]],
    ["services", "บริการ Trinity", "บริการและช่องทางติดต่อทางการที่เกี่ยวกับสิ่งที่คุณเรียน", "#/services", "ดูบริการ", [
      "ในพื้นที่ของฉันหรือท้ายหน้าเว็บ กด \"บริการ Trinity\"",
      "เลือกบริการที่สนใจ เช่น บทวิเคราะห์ คอร์ส Trinity Academy หรือบัญชีหุ้น",
      "ทุกปุ่มเปิดเว็บทางการของ Trinity ในแท็บใหม่ หุ้นใกล้ตัวไม่เก็บข้อมูลส่วนตัวของคุณ"]]]],
  ["Grow Together · เรียนรู้ต่อเนื่อง", [
    ["workspace", "ติดตามบริษัท + บันทึกการเรียนรู้", "กดติดตามที่หน้าบริษัท คำตอบฝึกคิดถูกเก็บไว้ทบทวน", "#/workspace", "เปิดพื้นที่ของฉัน", [
      "กด \"ติดตาม\" ที่หน้าบริษัทหรือการ์ดบนหน้าแรก",
      "กด \"ของฉัน\" (มือถือ) หรือ \"พื้นที่ของฉัน\" (คอมพิวเตอร์)",
      "ดูหุ้นที่ติดตาม สิ่งที่ทำค้างไว้ และคำตอบฝึกคิดที่บันทึก กด \"ทำโจทย์นี้อีกครั้ง\" หรือ \"แก้คำตอบ\" เพื่อทบทวน",
      "ข้อมูลอยู่ในเบราว์เซอร์นี้ อยากเริ่มใหม่กด \"ลบข้อมูลทั้งหมดในเครื่องนี้\""]],
    ["evolution", "บทวิเคราะห์เปลี่ยนไปอย่างไร (Research Evolution)", "เทียบบทวิเคราะห์ Trinity ฉบับเก่ากับฉบับใหม่ของ CPALL", "#/evolution", "ดูการเปลี่ยนแปลง", [
      "เปิดหน้า 7-Eleven → \"มุมมอง Trinity\" → \"บทวิเคราะห์เปลี่ยนไปอย่างไรตั้งแต่ต้นปี\" (หรือกดปุ่มด้านล่าง)",
      "อ่านทีละหัวข้อ: ฉบับเก่าว่าอย่างไร ฉบับใหม่ว่าอย่างไร และ \"อะไรเปลี่ยน\"",
      "แตะเลขหน้าของทั้งสองฉบับเพื่อตรวจเอง",
      "ลองต่อด้วยโจทย์ \"ฝึกคิด: ผลจริงกับประมาณการ\""]],
    ["whatsnew", "มีอะไรใหม่ตั้งแต่ครั้งก่อน", "หน้าแรกบอกบทวิเคราะห์ โจทย์ หรือบทเรียนใหม่ตั้งแต่ครั้งก่อนที่คุณเข้ามา", "#/", "ดูหน้าแรก", [
      "กลับมาเปิดหน้าแรกในวันอื่น",
      "ดูกล่องอัปเดตด้านล่างหน้าแรก จะบอกสิ่งที่เพิ่มมาตั้งแต่ครั้งก่อน บริษัทที่คุณติดตามมีป้ายบอก",
      "ครั้งแรกที่เข้าจะยังไม่มีกล่องนี้ เพราะยังไม่มี \"ครั้งก่อน\" ให้เทียบ"]],
    ["line", "ถามผ่าน LINE", "ถามเรื่อง 5 บริษัทใน LINE ได้เหมือนบนเว็บ", "#/line", "ดู LINE", [
      "ในพื้นที่ของฉัน กด \"ถามผ่าน LINE\" แล้วกดเพิ่มเพื่อน LINE หุ้นใกล้ตัว",
      "พิมพ์คำถามที่มีชื่อแบรนด์หรือชื่อหุ้น เช่น \"7-Eleven กำไรปีที่แล้วเท่าไร\"",
      "คำตอบมาจากระบบเดียวกับเว็บ พร้อมที่มา ใช้ปุ่มเมนูใต้แชตเพื่อเปิดหน้าต่าง ๆ บนเว็บ"]]]],
];

const GUIDE_SIGNS = [
  ["ⓘ", "แตะเพื่อดูความหมายของคำศัพท์ และลิงก์ไปบทเรียนเรื่องนั้น"],
  ["หน้า 140", "เลขหน้าของรายงานต้นฉบับ แตะเพื่อเปิดเอกสาร PDF ตรวจตัวเลขเอง"],
  ["ภาษาง่าย ร่างโดย AI · รอทีมตรวจรับรอง", "ประโยคที่เขียนใหม่ให้อ่านง่าย แสดงคู่กับข้อความต้นฉบับเสมอ"],
  ["ตัวอย่าง · ข้อมูลสมมติ", "หน้าที่ยังไม่ทำงานจริง ใช้แสดงแผนในอนาคต ไม่ใช่ข้อมูลจริง"],
  ["ระดับของคุณ", "เริ่มจากศูนย์ / พอรู้พื้นฐาน / อ่านงบเองได้ เปลี่ยนลำดับและความละเอียดของคำอธิบาย ข้อเท็จจริงเหมือนเดิม"],
  ["ติดตาม", "เก็บบริษัทไว้ในพื้นที่ของฉัน และเห็นข่าวหรือบทวิเคราะห์ใหม่ของบริษัทนั้นที่หน้าแรก"],
];

const GUIDE_FAQ = [
  ["ต้องสมัครสมาชิกไหม", "ไม่ต้อง ใช้ได้ทุกส่วนทันที สิ่งที่บันทึกเก็บในเบราว์เซอร์นี้"],
  ["เว็บนี้บอกไหมว่าควรซื้อหุ้นตัวไหน", "ไม่บอก เราแสดงข้อมูลและมุมมองนักวิเคราะห์ Trinity พร้อมที่มา การตัดสินใจเป็นของคุณ และการลงทุนมีความเสี่ยง"],
  ["ข้อมูลมาจากไหน ล่าสุดเมื่อไร", "รายงานประจำปี One Report ปี 2568 ของแต่ละบริษัท และบทวิเคราะห์ Trinity ทุกกล่องบอกวันที่และเลขหน้า"],
  ["มีบริษัทอะไรบ้าง", "5 บริษัท: CPALL (7-Eleven), ADVANC (AIS), BJC (Big C), OSP (M-150), MINT (Swensen's)"],
  ["คำถามที่ถาม AI ไปไหน", "ส่งไปประมวลผลที่ Google Gemini เพื่อหาคำตอบ เว็บไม่เก็บข้อความคำถาม ชื่อ อีเมล หรือ IP"],
  ["ซื้อขายหุ้นในเว็บนี้ได้ไหม", "ไม่ได้ การเปิดบัญชีและซื้อขายจริงทำผ่านระบบทางการของ Trinity เว็บนี้พาไปหน้าทางการให้"],
];

function guidePage(focus) {
  document.title = "คู่มือการใช้งาน · หุ้นใกล้ตัว";
  const h2 = t => el("h2", {}, t);
  page("คู่มือการใช้งาน",
    "หุ้นใกล้ตัวช่วยให้คุณรู้จักหุ้นจากแบรนด์ที่ใช้ทุกวัน อ่านข้อมูลจริงจากรายงาน ถาม AI ฝึกคิดเทียบกับนักวิเคราะห์ Trinity และเริ่มลงทุนเมื่อพร้อม",
    el("div", { class: "gd-replay" },
      el("button", { type: "button", onclick: () => { location.hash = "#/"; setTimeout(() => startTour(true), 50); } }, "ดูทัวร์ปุ่มหลักอีกครั้ง"),
      el("button", { type: "button", class: "secondary", onclick: () => introScreen(() => { location.hash = "#/guide"; guidePage(); }, true) }, "ดูหน้าแนะนำอีกครั้ง"),
      el("button", { type: "button", class: "secondary", onclick: () => { saveGuide({ tips: [] }); toast("คำแนะนำในแต่ละหน้าจะแสดงอีกครั้งเมื่อคุณเปิดหน้านั้น"); } }, "แสดงคำแนะนำในแต่ละหน้าอีกครั้ง")),
    h2("เมนูหลักแต่ละปุ่มทำอะไร"),
    el("ul", { class: "gd-menu" }, GUIDE_MENU.map(([icon, name, what]) =>
      el("li", {}, el("span", { class: "ip-ic" }, guideIcon(icon)), el("span", {}, el("strong", {}, name), el("span", {}, what))))),
    el("p", { class: "note" }, "บนมือถือ เมนูอยู่ด้านล่างจอ บนคอมพิวเตอร์อยู่ด้านบน ปุ่มถาม AI ตรงกลางเมนูมือถือจะถามเรื่องบริษัทที่คุณเปิดอยู่"),
    h2("ทำอะไรได้บ้าง"),
    el("p", { class: "note" }, "แตะ \"วิธีใช้ทีละขั้น\" ใต้แต่ละฟีเจอร์เพื่อดูว่าต้องกดอะไรบ้าง"),
    GUIDE_FEATURES.map(([group, items]) => el("section", { class: "gd-group" }, el("h3", {}, group),
      el("div", { class: "gd-grid" }, items.map(([id, name, what, href, label, steps]) =>
        el("article", { class: "gd-card", id: `gd-${id}` }, el("h4", {}, name), el("p", {}, what),
          el("details", { class: "gd-how", open: id === focus }, el("summary", {}, "วิธีใช้ทีละขั้น"),
            el("ol", {}, steps.map(t => el("li", {}, t)))),
          el("a", { class: "ctx-go", href }, label, svgIcon("arrow"))))))),
    el("p", { class: "note" }, "ฟีเจอร์ในแผนอนาคต (สมาชิก แจ้งเตือน เชื่อมพอร์ต ฯลฯ) ดูเป็นตัวอย่างกดได้ที่ ", el("a", { href: "#/vision" }, "ฟีเจอร์ทั้งหมด"),
      " และสรุปว่าอะไรใช้ได้จริงที่ ", el("a", { href: "#/status" }, "อะไรใช้ได้จริง")),
    h2("สัญลักษณ์และป้ายที่จะเจอ"),
    el("dl", { class: "gd-signs" }, GUIDE_SIGNS.flatMap(([sign, what]) => [el("dt", {}, el("span", { class: "gd-sign" }, sign)), el("dd", {}, what)])),
    h2("คำถามที่พบบ่อย"),
    GUIDE_FAQ.map(([q, a]) => el("details", { class: "more gd-faq" }, el("summary", {}, q), el("p", {}, a))),
    el("div", { class: "actions" }, el("a", { class: "button", href: "#/" }, "เริ่มสำรวจแบรนด์")));
  // #/guide/<feature>: open that feature's steps and bring it into view
  const card = focus && document.getElementById(`gd-${focus}`);
  if (card) requestAnimationFrame(() => { card.scrollIntoView({ block: "start", behavior: "instant" }); card.classList.add("gd-focus"); });
}
