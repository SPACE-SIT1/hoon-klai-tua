// คู่มือและการแนะนำผู้ใช้ครั้งแรก (SiT 15 ธ.ค. 2569: "ใช้ครั้งแรกแล้วไม่รู้ว่ามีอะไรบ้าง ปุ่มไหนทำอะไร")
// 4 ส่วน ข้ามได้ทุกส่วน และเปิดดูซ้ำได้จากปุ่ม ? มุมบน (#/guide):
//   1) หน้าแนะนำ 3 หน้า ก่อนคำถาม Welcome     2) ทัวร์ชี้ปุ่มหลักบนหน้าแรก
//   3) คำแนะนำครั้งแรกในแต่ละหน้า              4) หน้าคู่มือ #/guide
// สิ่งที่ดูแล้วจำไว้ใน localStorage "hkt-guide" ของเบราว์เซอร์นี้เท่านั้น ไม่ส่งขึ้นเซิร์ฟเวอร์
// โหลดก่อน app.js: ใช้ el(), page(), svgIcon(), readStore(), track() ของ app.js ตอนเรียกใช้เท่านั้น

const GUIDE_KEY = "hkt-guide";

function guideState() {
  const s = readStore(GUIDE_KEY, {}, v => v !== null && typeof v === "object" && !Array.isArray(v));
  return { intro: s.intro === true, tour: s.tour === true, tours: Array.isArray(s.tours) ? s.tours.filter(x => typeof x === "string") : [] };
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

// ---------- 2) ทัวร์ชี้ปุ่ม: หน้าแรก และทุกหน้าฟีเจอร์ ----------
// a step: { at: [selectors] (first visible one is used) or null, t: title, d: text }
// at: null, or a target that only appears later (soft: true), shows the box in the middle of the screen
const ASK_BTN = ["#bn-ask", ".topnav [data-nav='#/ask']"];
const TOURS = {
  home: { name: "หน้าแรก", steps: [
    { at: [".search1"], t: "ค้นหาแบรนด์ที่คุณรู้จัก",
      d: "พิมพ์ชื่อร้าน สินค้า บริษัท หรือชื่อหุ้น เช่น เซเว่น, AIS หรือ CPALL แล้วเลือกจากรายการ เพื่อเปิดหน้าบริษัทนั้น" },
    { at: [".brand-grid3 .bc"], t: "การ์ดบริษัท",
      d: "แตะการ์ดเพื่อเปิดหน้าบริษัท: ทำธุรกิจอะไร ทำเงินได้เท่าไร โอกาสและความเสี่ยง และมุมมองนักวิเคราะห์ Trinity ปุ่ม \"ติดตาม\" เก็บบริษัทไว้ในพื้นที่ของฉัน" },
    { at: ASK_BTN, t: "ถาม AI",
      d: "พิมพ์คำถามภาษาธรรมดาได้เลย AI ตอบจากรายงานจริงพร้อมเลขหน้าให้ตรวจ ถ้ากดตอนเปิดหน้าบริษัทอยู่ จะถามเรื่องบริษัทนั้นทันที" },
    { at: [".bottomnav [data-nav='#/learn']", ".topnav [data-nav='#/learn']"], t: "เรียนรู้",
      d: "บทเรียนสั้นไม่เกิน 2 นาที Flashcard ทบทวนศัพท์ และแบบทดสอบ เลือกเรียนเฉพาะเรื่องที่ยังไม่เข้าใจได้" },
    { at: [".bottomnav [data-nav='#/practice']", ".topnav [data-nav='#/practice']"], t: "ฝึกคิด",
      d: "โจทย์จากตัวเลขจริง ลองสรุปด้วยความคิดของคุณ แล้วเทียบเหตุผลกับนักวิเคราะห์ Trinity มี AI ช่วยเช็กว่าคำตอบตรงประเด็นไหนบ้าง" },
    { at: [".bottomnav [data-nav='#/workspace']", ".site-act [data-nav='#/workspace']"], t: "พื้นที่ของฉัน",
      d: "รวมบริษัทที่ติดตาม คำตอบที่บันทึกไว้ เครื่องคำนวณงบซื้อหุ้นแรก ขั้นตอนเปิดบัญชี และบริการของ Trinity" },
    { at: [".help-btn"], t: "ทุกหน้ามีทัวร์สอนใช้",
      d: "เมื่อเข้าหน้าฟีเจอร์ครั้งแรก จะมีทัวร์แบบนี้สอนทีละปุ่ม อยากดูซ้ำเมื่อไร แตะปุ่ม ? มุมขวาบน" }] },
  card: { name: "หน้าบริษัท", steps: [
    { at: [".co-hero"], t: "นี่คือหน้าบริษัท", d: "บอกว่าแบรนด์นี้เป็นธุรกิจของบริษัทไหน ชื่อหุ้นอะไร และบริษัทเดียวกันมีแบรนด์อะไรอีก" },
    { at: [".follow-btn"], t: "ติดตามบริษัท", d: "แตะ \"ติดตาม\" เพื่อเก็บบริษัทนี้ไว้ในพื้นที่ของฉัน หน้าแรกจะบอกเมื่อมีบทวิเคราะห์หรือข่าวใหม่ของบริษัทนี้" },
    { at: [".co-acts .share-btn"], t: "แชร์ให้เพื่อน", d: "แตะ \"แชร์\" เพื่อส่งลิงก์หน้านี้ทาง LINE หรือแอปอื่น ถ้าเครื่องไม่มีเมนูแชร์ ระบบจะคัดลอกลิงก์ให้ เพื่อนเปิดแล้วเข้าหน้านี้ได้เลย ไม่ต้องสมัคร" },
    { at: [".readbar .mode.level", ".mode.level"], t: "เลือกระดับของคุณ", d: "เริ่มจากศูนย์ / พอรู้พื้นฐาน / อ่านงบเองได้ ระบบเรียงส่วนและความละเอียดของคำอธิบายใหม่ทันที ตัวเลขเหมือนเดิมทุกระดับ" },
    { at: [".anchors"], t: "แถบส่วนของหน้า", d: "หน้านี้มี 4 ส่วน: ธุรกิจ → ผลประกอบการ → โอกาสและความเสี่ยง → มุมมอง Trinity แตะชื่อส่วนเพื่อข้ามไปได้เลย" },
    { at: ["#sec-biz .mix", "#sec-biz .sum", "#sec-biz"], t: "ทำธุรกิจอะไร หาเงินจากไหน", d: "อ่านประโยคสรุปและแถบสัดส่วนรายได้ก่อน ถ้าอยากรู้ละเอียด กด \"อ่านเพิ่ม\" จะเห็นรายละเอียดและข้อความต้นฉบับจากรายงาน" },
    { at: ["#sec-num .big", "#sec-num"], t: "ตัวเลขสำคัญของปีล่าสุด", d: "ตัวเลขใหญ่คือรายได้หรือกำไรของปี พร้อม % เทียบปีก่อน แตะ \"One Report หน้า …\" เพื่อเปิดรายงานต้นฉบับหน้านั้นตรวจเอง" },
    { at: ["#sec-num details.tip > summary", "details.tip > summary"], t: "ไม่เข้าใจคำไหน แตะ ⓘ", d: "ⓘ ข้างคำศัพท์จะเปิดคำอธิบายสั้น ๆ และลิงก์ไปบทเรียนเรื่องนั้น" },
    { at: ["#sec-risk .or", "#sec-risk"], t: "โอกาสและความเสี่ยง", d: "ซ้ายคือสิ่งที่ช่วยให้บริษัทโต ขวาคือสิ่งที่อาจทำให้ผลออกมาไม่ดี อ่านทั้งสองฝั่งก่อนตัดสินใจทุกครั้ง" },
    { at: ["#sec-view .aview", "#sec-view"], t: "มุมมองนักวิเคราะห์ Trinity", d: "คำแนะนำ ราคาเป้าหมาย และวันที่ออกบท กด \"ทำไมนักวิเคราะห์มองแบบนี้\" เพื่อดูเหตุผลและความเสี่ยงที่ยกมาจากบทวิเคราะห์" },
    { at: ["#sec-note .hypo", "#sec-note"], t: "จดสมมติฐานของคุณ", d: "อ่านจบแล้วจดสั้น ๆ ว่าคุณคิดอย่างไรกับบริษัทนี้ และอะไรจะทำให้เปลี่ยนใจ บันทึกให้เองในเบราว์เซอร์นี้ ดูรวมทุกหุ้นได้ในพื้นที่ของฉัน" },
    { at: [".ask-float", "#bn-ask"], t: "สงสัยตรงไหน ถาม AI", d: "ถามเรื่องบริษัทนี้ได้ทันที เช่น \"กำไรมาจากไหน\" AI ตอบจากรายงานพร้อมเลขหน้า" }] },
  ask: { name: "ถาม AI", steps: [
    { at: [".co-switch"], t: "เลือกเรื่องที่จะถาม", d: "\"ทั่วไป\" สำหรับความรู้การลงทุนพื้นฐาน หรือเลือกโลโก้บริษัทเพื่อถามเจาะบริษัทนั้น (ไม่บังคับเลือก)" },
    { at: [".chips"], t: "ไม่รู้จะถามอะไร แตะคำถามตัวอย่าง", d: "แตะแล้วระบบถามให้ทันที เป็นวิธีเริ่มที่ง่ายที่สุด" },
    { at: [".composer"], t: "พิมพ์คำถามเอง", d: "พิมพ์ภาษาธรรมดาแล้วกด \"ส่งคำถาม\" รอ 5–15 วินาที ระหว่างนั้นระบบค้นจากรายงานให้" },
    { at: null, t: "อ่านคำตอบอย่างไร", d: "บรรทัดตัวหนาคือข้อสรุป ด้านล่างคือรายละเอียดและ \"ที่มา\" แตะเลขหน้าเพื่อเปิดเอกสาร ถามต่อได้ เช่น \"แล้วปีก่อนล่ะ\" เปลี่ยนเรื่องกด \"เริ่มเรื่องใหม่\" ถ้าคำตอบดูผิดกด \"คำตอบนี้ผิด?\"" },
    { at: null, t: "AI ไม่บอกให้ซื้อหรือขาย", d: "ถ้าถามว่า \"ควรซื้อไหม\" AI จะอธิบายเหตุผลที่ตอบแทนไม่ได้ แล้วแสดงมุมมองนักวิเคราะห์ Trinity พร้อมที่มาให้คุณตัดสินใจเอง" }] },
  practice: { name: "รายการโจทย์ฝึกคิด", steps: [
    { at: [".ex:has(.ex-level.fit)", ".ex"], t: "เลือกโจทย์", d: "แต่ละการ์ดคือโจทย์จากตัวเลขจริง ราว 3 นาที เริ่มจากข้อที่มีป้าย \"เหมาะกับระดับคุณ\" ก่อนได้ แตะเพื่อเริ่ม" },
    { at: [".progress"], t: "ความคืบหน้า", d: "นับว่าทำโจทย์ไปกี่ข้อแล้ว คำตอบที่บันทึกไว้ไปอยู่ในพื้นที่ของฉัน" },
    { at: null, t: "ในโจทย์มีทัวร์อีกรอบ", d: "เมื่อเปิดโจทย์ข้อแรก จะมีทัวร์สอนว่าตอบอย่างไรและเทียบกับนักวิเคราะห์ตรงไหน" }] },
  exercise: { name: "โจทย์ฝึกคิด", steps: [
    { at: [".situ"], t: "อ่านสถานการณ์ก่อน", d: "โจทย์และตัวเลขจริงจากรายงานหรือบทวิเคราะห์ Trinity ใช้ตัวเลขชุดนี้ประกอบเหตุผลของคุณ" },
    { at: ["details.pre > summary"], t: "ทบทวนพื้นฐานก่อนก็ได้", d: "ไม่บังคับ ตอบ 2 ข้อสั้น ๆ เพื่อเช็กว่าเข้าใจศัพท์ในโจทย์ ไม่มีคะแนน" },
    { at: ["form.think"], t: "ตอบด้วยความคิดของคุณ", d: "แบบแตะเลือก: เลือกเหตุผลและความเสี่ยงที่คุณคิด แบบเขียนเอง: ตอบ 3 ช่อง คิดว่าเพราะอะไร หลักฐาน และอะไรทำให้ข้อสรุปผิดได้ ไม่มีถูกผิด" },
    { at: ["form.think .note .link"], t: "สลับวิธีตอบ", d: "ยังไม่ถนัดเขียน เลือกแบบแตะเลือก อยากอธิบายเอง เปลี่ยนเป็นแบบเขียนเอง" },
    { at: ["form.think .actions button"], t: "เทียบกับนักวิเคราะห์", d: "ตอบเสร็จแล้วกดปุ่มนี้ จะเห็นเหตุผลของนักวิเคราะห์ Trinity พร้อมเลขหน้า เทียบกับคำตอบของคุณ" },
    { at: null, t: "หลังเทียบแล้วทำอะไรต่อ", d: "กด \"ให้ AI ช่วยเช็กคำตอบ\" ระบบบอกทีละประเด็นว่า ตรงแล้ว / ตรงบางส่วน / ยังไม่ได้พูดถึง แล้วกด \"บันทึกคำตอบไว้ทบทวน\" กลับมาแก้ได้ในพื้นที่ของฉัน" }] },
  learn: { name: "เรียนรู้", steps: [
    { at: [".lesson-list"], t: "เลือกบทเรียน", d: "บทละไม่เกิน 2 นาที เลือกเรื่องที่ยังไม่เข้าใจได้เลย ไม่ต้องเรียงลำดับ บทที่อ่านแล้วมี ✓" },
    { at: [".review-btns"], t: "ทบทวนสิ่งที่เรียน", d: "Flashcard พลิกดูความหมายศัพท์ แบบทดสอบ 6 ข้อตรวจทันที และความรู้พื้นฐานรวมคำอย่าง EPS, P/E, ปันผล" },
    { at: [".progress"], t: "ความคืบหน้า", d: "นับว่าอ่านไปกี่บทแล้ว เก็บไว้ในเบราว์เซอร์นี้" }] },
  lesson: { name: "บทเรียน", steps: [
    { at: [".mode.level"], t: "ระดับคำอธิบาย", d: "เปลี่ยนระดับเพื่อให้คำแนะนำการอ่านตรงกับคุณ" },
    { at: [".lesson-body"], t: "เนื้อหาบทเรียน", d: "อ่านทีละย่อหน้า ตัวอย่างมาจากบริษัทจริง คำสำคัญอยู่ท้ายบท" },
    { at: [".ctx"], t: "ตัวอย่างจากของจริง", d: "กล่องนี้ชี้ว่าเรื่องในบทนี้เห็นได้ตรงไหนของบริษัทจริง กด \"ดูหน้าบริษัท\" เพื่อไปดูตัวเลขจริง" },
    { at: [".actions button:not(.secondary)", ".actions button"], t: "อ่านจบแล้วไปต่อ", d: "กด \"เข้าใจแล้ว อ่านเรื่องถัดไป\" ระบบจำว่าอ่านบทนี้แล้ว และพาไปบทถัดไป (บทสุดท้ายจะพาไปแบบทดสอบ)" },
    { at: [".lesson-share .share-btn"], t: "แชร์บทเรียน", d: "บทนี้น่าจะช่วยใคร แตะ \"แชร์\" ส่งลิงก์ให้ได้เลย เพื่อนเปิดแล้วเข้าบทนี้ทันที" }] },
  flashcards: { name: "Flashcard", steps: [
    { at: [".seg-tabs"], t: "สลับ Flashcard / แบบทดสอบ", d: "สองแบบนี้อยู่ด้วยกัน แตะเพื่อสลับได้" },
    { at: [".flash-card"], t: "แตะการ์ดเพื่อพลิก", d: "ด้านหน้าคือคำศัพท์ แตะแล้วเห็นความหมาย" },
    { at: null, t: "จำได้หรือยัง", d: "หลังพลิก กด \"จำได้แล้ว\" ถ้าจำได้ หรือ \"ทบทวนอีกครั้ง\" ถ้ายังไม่แน่ใจ คำที่ยังไม่จำจะวนกลับมา" },
    { at: [".progress"], t: "ความคืบหน้า", d: "นับว่าจำได้แล้วกี่คำจากทั้งหมด" }] },
  quiz: { name: "แบบทดสอบ", steps: [
    { at: ["form fieldset"], t: "เลือกคำตอบทีละข้อ", d: "ข้อละ 1 คำตอบ ป้ายใต้ข้อบอกระดับของคำถาม" },
    { at: ["form .actions button"], t: "ส่งคำตอบ", d: "ตอบครบแล้วกด \"ส่งคำตอบ\" ระบบตรวจทันทีพร้อมคำอธิบายทุกข้อ กด \"ทำใหม่\" เพื่อลองอีกรอบ" }] },
  budget: { name: "คำนวณงบซื้อหุ้น", steps: [
    { at: ["#b-budget"], t: "ใส่งบที่อยากลอง", d: "กี่บาทก็ได้ เช่น 1,000 หรือ 5,000" },
    { at: ["#b-price"], t: "ใส่ราคาหุ้นต่อหุ้นเอง", d: "ดูราคาล่าสุดได้จากแอปซื้อขายหรือเว็บตลาดหลักทรัพย์ เว็บนี้ไม่มีราคาสด" },
    { at: ["#b-channel"], t: "เลือกช่องทางซื้อขาย", d: "ค่าธรรมเนียมแต่ละช่องทางต่างกัน ตามอัตราที่ Trinity ประกาศ" },
    { at: null, t: "อ่านผลลัพธ์", d: "เห็นว่าซื้อได้กี่หุ้น มูลค่าหุ้น ค่าธรรมเนียม และรวมจ่าย ถ้าต่ำกว่า 100 หุ้นต้องซื้อในกระดานเศษหุ้น (Odd Lot) ผลเป็นการประมาณ ไม่ใช่คำแนะนำ" }] },
  start: { name: "ขั้นตอนเปิดบัญชี", steps: [
    { at: ["ol.items"], t: "ไล่ทีละขั้น", d: "ถามตัวเองก่อน → เตรียมเอกสาร → กรอกข้อมูลและแบบประเมิน → ยืนยันตัวตน → รออนุมัติ → ฝากเงิน ติ๊กเก็บไว้ได้ในเครื่องนี้" },
    { at: ["ol.items + .actions .button"], t: "ไปหน้าเปิดบัญชีของ Trinity", d: "พร้อมแล้วกดปุ่มนี้ เปิดเว็บทางการของ Trinity ในแท็บใหม่ หุ้นใกล้ตัวไม่ได้เปิดบัญชีแทนคุณ" },
    { at: [".panel:has(h2)"], t: "อยากคุยกับเจ้าหน้าที่ก่อน", d: "ดูเบอร์และช่องทางติดต่อทางการของ Trinity ได้ที่นี่" }] },
  workspace: { name: "พื้นที่ของฉัน", steps: [
    { at: [".watch-grid", ".ws-empty"], t: "บริษัทที่ติดตาม", d: "บริษัทที่คุณกด \"ติดตาม\" จะมาอยู่ตรงนี้ พร้อมอัปเดตล่าสุด ยังไม่มีก็เริ่มจากปุ่มในกล่องนี้ได้" },
    { at: [".cont-list"], t: "ทำต่อจากครั้งก่อน", d: "หน้าบริษัท บทเรียน หรือโจทย์ที่เปิดค้างไว้ แตะเพื่อกลับไปทำต่อ" },
    { at: ["details.journal", ".answer-list"], t: "คำตอบฝึกคิดที่บันทึก", d: "ทบทวนสิ่งที่คุณเคยคิด กด \"แก้คำตอบ\" หรือ \"ทำโจทย์นี้อีกครั้ง\" ได้" },
    { at: [".ws-notes"], t: "สมมติฐานของฉัน", d: "ช่องจดว่าคุณคิดอย่างไรกับแต่ละหุ้น หุ้นที่ติดตามมีช่องให้อัตโนมัติ อยากจดหุ้นอื่นเลือกจาก \"จดเรื่องหุ้นอื่น\" แก้ได้ตลอด บันทึกให้เอง" },
    { at: [".ws-profile"], t: "ระดับและเป้าหมายของคุณ", d: "กด \"แก้คำตอบ\" เพื่อเปลี่ยนระดับหรือเป้าหมาย เว็บจะเรียงเนื้อหาใหม่ให้" },
    { at: [".ws-profile ~ .tool-row"], t: "เครื่องมือเริ่มลงทุน", d: "คำนวณงบซื้อหุ้นแรก ขั้นตอนเปิดบัญชี บริการ Trinity และถามผ่าน LINE" },
    { at: [".ws-foot"], t: "ข้อมูลอยู่ในเครื่องนี้", d: "ทุกอย่างในหน้านี้เก็บในเบราว์เซอร์นี้เท่านั้น อยากเริ่มใหม่กด \"ลบข้อมูลทั้งหมดในเครื่องนี้\"" }] },
  evolution: { name: "บทวิเคราะห์เปลี่ยนไปอย่างไร", steps: [
    { at: [".compare"], t: "เทียบฉบับเก่ากับฉบับใหม่", d: "แต่ละหัวข้อมีสองกล่อง: บทวิเคราะห์ฉบับเก่า (บอกวันที่) กับฉบับใหม่ อ่านแล้วดูว่ามุมมองเปลี่ยนไปอย่างไร" },
    { at: [".compare a.cite"], t: "ตรวจต้นฉบับ", d: "แตะเลขหน้าเพื่อเปิดบทวิเคราะห์ฉบับนั้น" },
    { at: [".badge.warn"], t: "ป้ายสถานะ", d: "บอกว่าสรุปนี้ทีมทำเองจากบทวิเคราะห์ และยังรอตรวจ" },
    { at: [".hypo-review"], t: "ทบทวนสิ่งที่คุณจดไว้", d: "ถ้าเคยจดสมมติฐานเรื่อง 7-Eleven ไว้ จะเห็นตรงนี้ อ่านสิ่งที่เปลี่ยนไปแล้วถามตัวเองว่ายังคิดเหมือนเดิมไหม เปลี่ยนใจก็แก้ได้เลย" },
    { at: [".actions .button"], t: "ลองคิดต่อ", d: "ไปโจทย์ฝึกคิด \"ผลจริงกับประมาณการ\" เพื่อฝึกใช้สิ่งที่เพิ่งอ่าน" }] },
};

// which tour belongs to a page
function tourKeyFor(hash) {
  const [, page, sub] = hash.match(/^#\/([a-z]*)\/?([^/]*)/) || [];
  if (!page) return "home";
  if (page === "practice") return sub ? "exercise" : "practice";
  if (page === "learn") return sub ? "lesson" : "learn";
  return TOURS[page] && page !== "home" ? page : null;
}

function visibleTarget(selectors) {
  for (const sel of selectors || []) {
    let node = null;
    try { node = document.querySelector(sel); } catch (_) { node = null; } // :has() on an old browser
    if (node && node.getClientRects().length) {
      const r = node.getBoundingClientRect();
      if (r.width > 0 && r.height > 0 && getComputedStyle(node).visibility !== "hidden") return node;
    }
  }
  return null;
}

function tourSeen(key) { const s = guideState(); return key === "home" ? s.tour : s.tours.includes(key); }
function markTourSeen(key) {
  if (key === "home") saveGuide({ tour: true });
  else saveGuide({ tours: [...new Set([...guideState().tours, key])] });
}
function tourNeeded() { const s = guideState(); return s.intro && !s.tour; }

let tourOpen = null;
// home: waits for the brand grid (Preact renders it after a module import)
function startTour(force) {
  if (tourOpen || (!force && !tourNeeded())) return;
  let tries = 0;
  const wait = () => {
    if (location.hash && location.hash !== "#/") return;
    if (document.querySelector(".brand-grid3 .bc")) runTour("home");
    else if (++tries < 60) setTimeout(wait, 100);
  };
  wait();
}

// feature pages: wait until the first step's element is on the page (most pages load their data first)
function startPageTour(key, force) {
  const tour = TOURS[key];
  if (!tour || tourOpen || document.body.dataset.welcome || (!force && (tourSeen(key) || !guideState().intro))) return;
  const hash = location.hash;
  const firstAt = (tour.steps.find(s => s.at) || {}).at;
  let tries = 0, extra = 0;
  // once the first target is up, give parts that load later (e.g. the real-company box) ~1 s to appear
  const allThere = () => tour.steps.every(s => !s.at || visibleTarget(s.at));
  const wait = () => {
    if (location.hash !== hash || tourOpen) return;
    if (!firstAt || visibleTarget(firstAt)) {
      if (!allThere() && ++extra < 7) return setTimeout(wait, 150);
      setTimeout(() => { if (location.hash === hash && !tourOpen) runTour(key); }, 250);
    } else if (++tries < 40) setTimeout(wait, 150);
  };
  wait();
}

function runTour(key) {
  const tour = TOURS[key];
  // a step pointing at something not on this page (e.g. a section this company lacks) is left out;
  // at: null steps explain what comes after a tap and always stay
  const steps = tour.steps.filter(s => !s.at || visibleTarget(s.at));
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
    const vw = document.documentElement.clientWidth, vh = window.innerHeight;
    const w = Math.min(360, vw - 24);
    pop.style.width = `${w}px`;
    const ph = pop.offsetHeight;
    if (!target) { // no element: the box sits in the middle and the whole page is dimmed
      Object.assign(hole.style, { top: `${vh / 2}px`, left: `${vw / 2}px`, width: "0px", height: "0px" });
      Object.assign(pop.style, { top: `${Math.max(8, (vh - ph) / 2)}px`, left: `${(vw - w) / 2}px` });
      return;
    }
    const r = target.getBoundingClientRect(), pad = 6;
    Object.assign(hole.style, { top: `${r.top - pad}px`, left: `${r.left - pad}px`, width: `${r.width + pad * 2}px`, height: `${r.height + pad * 2}px` });
    const below = r.bottom + pad + 12, above = r.top - pad - 12 - ph;
    let top = below + ph <= vh - 8 ? below : above >= 8 ? above : Math.max(8, vh - ph - 8); // tall target: keep the box on screen
    const left = Math.min(Math.max(12, r.left + r.width / 2 - w / 2), vw - w - 12);
    Object.assign(pop.style, { top: `${top}px`, left: `${left}px` });
  };
  const go = n => {
    i = Math.max(0, Math.min(n, steps.length - 1));
    const s = steps[i];
    target = s.at ? visibleTarget(s.at) : null;
    if (target) {
      const fixed = getComputedStyle(target).position === "fixed" || target.closest(".bottomnav, .site, .ask-float");
      if (!fixed) {
        const r = target.getBoundingClientRect();
        // a tall block: show its top part, leaving room for the box underneath
        target.scrollIntoView({ block: r.height > window.innerHeight * 0.45 ? "start" : "center", behavior: "instant" });
        if (r.height > window.innerHeight * 0.45) window.scrollBy(0, -90);
      }
    }
    title.textContent = s.t; text.textContent = s.d;
    count.textContent = `${tour.name} · ${i + 1} จาก ${steps.length}`;
    back.style.display = i === 0 ? "none" : "";
    next.textContent = i === steps.length - 1 ? "เข้าใจแล้ว" : "ถัดไป";
    requestAnimationFrame(place);
    next.focus({ preventScroll: true });
  };
  const keyDown = e => {
    if (e.key === "Escape") { e.preventDefault(); close("skip"); }
    else if (e.key === "ArrowRight") { e.preventDefault(); next.click(); }
    else if (e.key === "ArrowLeft" && i > 0) { e.preventDefault(); go(i - 1); }
    else if (e.key === "Tab") { // keep focus inside the tour box
      const f = [...pop.querySelectorAll("button")].filter(b => b.style.display !== "none");
      const at = f.indexOf(document.activeElement);
      if (e.shiftKey && at <= 0) { e.preventDefault(); f[f.length - 1].focus(); }
      else if (!e.shiftKey && at === f.length - 1) { e.preventDefault(); f[0].focus(); }
    }
  };
  const close = how => {
    markTourSeen(key);
    track("guide_tour", { tour: key, how, step: i + 1 });
    window.removeEventListener("resize", place); window.removeEventListener("scroll", place, true);
    window.removeEventListener("keydown", keyDown, true); window.removeEventListener("hashchange", onHash);
    layer.remove(); hole.remove(); pop.remove();
    document.body.classList.remove("touring");
    tourOpen = null;
    if (how === "skip" || (how === "done" && key === "home")) toast("ดูทัวร์ซ้ำได้จากปุ่ม ? มุมขวาบน");
    if (how === "done" && key !== "home") window.scrollTo({ top: 0, behavior: "instant" });
  };
  const onHash = () => close("left");
  tourOpen = close;
  document.body.classList.add("touring");
  document.body.append(layer, hole, pop);
  window.addEventListener("resize", place); window.addEventListener("scroll", place, true);
  window.addEventListener("keydown", keyDown, true); window.addEventListener("hashchange", onHash);
  go(0);
}

// header ? button: on a page with a tour it teaches that page; elsewhere it opens the guide
function syncHelpButton(hash) {
  const btn = document.querySelector(".help-btn");
  if (!btn) return;
  const key = tourKeyFor(hash);
  const label = btn.querySelector(".help-t");
  if (key && key !== "home" && TOURS[key]) {
    btn.dataset.tour = key;
    if (label) label.textContent = "สอนใช้หน้านี้";
    btn.setAttribute("aria-label", `ทัวร์สอนใช้หน้า${TOURS[key].name}`);
  } else {
    delete btn.dataset.tour;
    if (label) label.textContent = "คู่มือ";
    btn.setAttribute("aria-label", "คู่มือการใช้งาน: แต่ละปุ่มทำอะไร");
  }
}
document.addEventListener("click", e => {
  const btn = e.target.closest && e.target.closest(".help-btn");
  if (!btn || !btn.dataset.tour) return;
  e.preventDefault();
  if (tourOpen) return;
  runTour(btn.dataset.tour);
});

// ---------- 3) หลังเปิดแต่ละหน้า: ทัวร์ครั้งแรก หรือทัวร์ที่สั่งจากหน้าคู่มือ ----------
const TOUR_NEXT = "hkt-tour-next";
function guideAfterRoute(hash) {
  syncHelpButton(hash);
  const key = tourKeyFor(hash);
  if (!key || key === "home") return;
  const asked = sessionStorage.getItem(TOUR_NEXT);
  if (asked) sessionStorage.removeItem(TOUR_NEXT);
  startPageTour(key, asked === key);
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
    ["note", "จดสมมติฐานของคุณ", "จดด้วยคำของคุณเองว่าคิดอย่างไรกับแต่ละหุ้น แล้วกลับมาทบทวนเมื่อมีข้อมูลใหม่", "#/card/cpall/note", "ลองจดที่ 7-Eleven", [
      "เปิดหน้าบริษัท เลื่อนลงไปท้ายหน้า เจอกล่อง \"จดสมมติฐานของคุณ\"",
      "พิมพ์สั้น ๆ ว่าคุณคิดอย่างไร และอะไรจะทำให้เปลี่ยนใจ ระบบบันทึกให้เอง",
      "ดูและแก้สมมติฐานทุกหุ้นได้ที่ \"สมมติฐานของฉัน\" ในพื้นที่ของฉัน",
      "เมื่อบทวิเคราะห์ 7-Eleven เปลี่ยน เปิด \"บทวิเคราะห์เปลี่ยนไปอย่างไร\" ท้ายหน้ามี \"ทบทวนสิ่งที่คุณจดไว้\" ให้เทียบ",
      "เก็บในเบราว์เซอร์นี้เท่านั้น ไม่ส่งไปที่ไหน"]],
    ["share", "แชร์หน้าบริษัทและบทเรียน", "ส่งลิงก์ให้เพื่อนทาง LINE หรือแอปอื่น เปิดแล้วเข้าหน้านั้นได้เลย ไม่ต้องสมัคร", "#/card/cpall", "ลองแชร์ 7-Eleven", [
      "หน้าบริษัท: แตะ \"แชร์\" ข้างปุ่มติดตาม บทเรียน: แตะ \"แชร์\" ท้ายบท",
      "บนมือถือจะขึ้นเมนูแชร์ของเครื่อง เลือก LINE หรือแอปที่ต้องการ",
      "ถ้าเครื่องไม่มีเมนูแชร์ ระบบคัดลอกลิงก์ให้ แล้วนำไปวางส่งได้เลย",
      "ลิงก์มีแค่ที่อยู่ของหน้า ไม่มีชื่อ คำตอบ หรือข้อมูลอื่นของคุณ"]],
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

// which feature card on the guide can start which page tour
const FEATURE_TOUR = { search: "home", card: "card", analyst: "card", ask: "ask", learn: "learn", review: "flashcards",
  practice: "practice", budget: "budget", start: "start", workspace: "workspace", evolution: "evolution", note: "card", share: "card" };
function playTour(key, href) {
  if (key === "home") { location.hash = "#/"; setTimeout(() => startTour(true), 50); return; }
  sessionStorage.setItem(TOUR_NEXT, key);
  if (location.hash === href) { sessionStorage.removeItem(TOUR_NEXT); startPageTour(key, true); }
  else location.hash = href;
}

function guidePage(focus) {
  document.title = "คู่มือการใช้งาน · หุ้นใกล้ตัว";
  const h2 = t => el("h2", {}, t);
  page("คู่มือการใช้งาน",
    "หุ้นใกล้ตัวช่วยให้คุณรู้จักหุ้นจากแบรนด์ที่ใช้ทุกวัน อ่านข้อมูลจริงจากรายงาน ถาม AI ฝึกคิดเทียบกับนักวิเคราะห์ Trinity และเริ่มลงทุนเมื่อพร้อม",
    el("div", { class: "gd-replay" },
      el("button", { type: "button", onclick: () => { location.hash = "#/"; setTimeout(() => startTour(true), 50); } }, "ดูทัวร์ปุ่มหลักอีกครั้ง"),
      el("button", { type: "button", class: "secondary", onclick: () => introScreen(() => { location.hash = "#/guide"; guidePage(); }, true) }, "ดูหน้าแนะนำอีกครั้ง"),
      el("button", { type: "button", class: "secondary", onclick: () => { saveGuide({ tours: [] }); toast("ทัวร์สอนใช้จะขึ้นอีกครั้งเมื่อคุณเปิดแต่ละหน้า"); } }, "เปิดทัวร์สอนใช้ทุกหน้าอีกครั้ง")),
    h2("เมนูหลักแต่ละปุ่มทำอะไร"),
    el("ul", { class: "gd-menu" }, GUIDE_MENU.map(([icon, name, what]) =>
      el("li", {}, el("span", { class: "ip-ic" }, guideIcon(icon)), el("span", {}, el("strong", {}, name), el("span", {}, what))))),
    el("p", { class: "note" }, "บนมือถือ เมนูอยู่ด้านล่างจอ บนคอมพิวเตอร์อยู่ด้านบน ปุ่มถาม AI ตรงกลางเมนูมือถือจะถามเรื่องบริษัทที่คุณเปิดอยู่"),
    h2("ทำอะไรได้บ้าง"),
    el("p", { class: "note" }, "กด \"เริ่มทัวร์\" เพื่อให้เว็บพาไปหน้านั้นแล้วชี้ปุ่มจริงทีละขั้น หรือแตะ \"วิธีใช้ทีละขั้น\" เพื่ออ่านขั้นตอน"),
    GUIDE_FEATURES.map(([group, items]) => el("section", { class: "gd-group" }, el("h3", {}, group),
      el("div", { class: "gd-grid" }, items.map(([id, name, what, href, label, steps]) =>
        el("article", { class: "gd-card", id: `gd-${id}` }, el("h4", {}, name), el("p", {}, what),
          el("details", { class: "gd-how", open: id === focus }, el("summary", {}, "วิธีใช้ทีละขั้น"),
            el("ol", {}, steps.map(t => el("li", {}, t)))),
          el("div", { class: "gd-go" },
            FEATURE_TOUR[id] ? el("button", { type: "button", class: "gd-tour", onclick: () => playTour(FEATURE_TOUR[id], href) },
              el("span", { "aria-hidden": "true" }, "▶"), " เริ่มทัวร์") : null,
            el("a", { class: "ctx-go", href }, label, svgIcon("arrow")))))))),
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
