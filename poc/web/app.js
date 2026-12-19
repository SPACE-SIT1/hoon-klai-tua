"use strict";

function pageLabel({ page, printedPage }) {
  if (!page) return "ดูที่มา";
  if (!printedPage) return `PDF หน้า ${page}`;
  return printedPage === page ? `หน้า ${page}` : `หน้าพิมพ์ ${printedPage} (PDF หน้า ${page})`;
}

function missingQuiz(questions, answers) {
  return questions.flatMap((q, index) => Object.hasOwn(answers, q.id) ? [] : [index + 1]);
}

const STEPS = [
  ["#/", "ค้นหุ้น"], ["#/card/cpall", "การ์ด"], ["#/ask", "ถาม AI"],
  ["#/practice", "ฝึกคิด"], ["#/learn", "บทเรียน"], ["#/services", "บริการ"],
];
const FIRST_EXERCISE = "cpall-1q26-profit";
// บริษัทที่ถาม AI ได้ (ตรงกับ poc/data/kb/*.json + CPALL) ตัวอย่างคำถามเลือกให้ตรงกับเนื้อหาในรายงานของแต่ละบริษัท
const COMPANY_LIST = [
  { id: "cpall", short: "บมจ. ซีพี ออลล์", ticker: "CPALL", brand: "7-Eleven", examples: ["CPALL มีธุรกิจอะไรบ้าง", "SSSG ของ 7-Eleven เป็นอย่างไร", "บทวิเคราะห์คาดกำไรปีหน้าอย่างไร"] },
  { id: "advanc", short: "บมจ. แอดวานซ์ อินโฟร์ เซอร์วิส", ticker: "ADVANC", brand: "AIS", examples: ["AIS มีลูกค้ามือถือกี่เลขหมาย", "ARPU ของ AIS เป็นอย่างไร", "AIS Fibre รวมกับ 3BB ไปถึงไหนแล้ว"] },
  { id: "bjc", short: "บมจ. เบอร์ลี่ ยุคเกอร์", ticker: "BJC", brand: "Big C", examples: ["BJC มีธุรกิจอะไรบ้าง", "กำไร 3Q26 ของ BJC เป็นอย่างไร", "ความเสี่ยงของ BJC คืออะไร"] },
  { id: "osp", short: "บมจ. โอสถสภา", ticker: "OSP", brand: "M-150", examples: ["OSP มีสินค้าอะไรบ้าง", "ส่วนแบ่งตลาดเครื่องดื่มชูกำลังของ OSP", "กำไร 3Q26 ของ OSP เป็นอย่างไร"] },
  { id: "mint", short: "บมจ. ไมเนอร์ อินเตอร์เนชั่นแนล", ticker: "MINT", brand: "Swensen's", examples: ["MINT มีโรงแรมกี่แห่ง", "ธุรกิจอาหารของ MINT มีแบรนด์อะไรบ้าง", "Trinity คาดกำไร MINT ปี 2570 เท่าไร"] },
];
const companyOf = id => COMPANY_LIST.find(c => c.id === id) || COMPANY_LIST[0];
// Ask AI without picking a company: general investing questions, answered from lessons and basics (user feedback 14 Dec)
const GENERAL = { id: "general", brand: "การลงทุนทั่วไป", ticker: "", general: true,
  examples: ["EPS ดูเพื่ออะไร ตีความอย่างไร", "ก่อนตัดสินใจลงทุนควรประเมินอะไรบ้าง", "P/E สูงดีหรือต่ำดี", "มือใหม่เริ่มลงทุนหุ้นอย่างไร"] };
const view = document.getElementById("view");

// ---------- helpers ----------
function el(tag, attrs, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs || {})) {
    if (value === undefined || value === null || value === false) continue;
    if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else if (key === "class") node.className = value;
    else node.setAttribute(key, value === true ? "" : value);
  }
  for (const child of children.flat()) {
    if (child === null || child === undefined || child === false) continue;
    node.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return node;
}

function session() {
  let id = localStorage.getItem("hkt-session");
  if (!id) {
    id = crypto.randomUUID ? crypto.randomUUID()
      : "10000000-1000-4000-8000-100000000000".replace(/[018]/g, c =>
        (c ^ crypto.getRandomValues(new Uint8Array(1))[0] & 15 >> c / 4).toString(16));
    localStorage.setItem("hkt-session", id);
    track("trial_start", {}, id);
  }
  return id;
}

function track(name, props, id) {
  fetch("/api/event", {
    method: "POST", keepalive: true, headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name, sessionId: id || session(), props: props || {} }),
  }).catch(() => {});
}

async function getJSON(url, options) {
  const response = await fetch(url, options);
  let body = null;
  try { body = await response.json(); } catch (_) { /* non-JSON */ }
  return { ok: response.ok, status: response.status, body };
}

function postJSON(url, data) {
  return getJSON(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) });
}

function citeLink(c) {
  const label = pageLabel(c);
  const external = /^https?:/.test(c.url || "");
  return el("a", {
    class: "cite", href: c.url || "#", title: c.title || "",
    target: external ? "_blank" : null, rel: external ? "noopener noreferrer" : null,
    onclick: () => track("citation_open", { id: c.id }),
  }, [c.title, label].filter(Boolean).join(" "));
}

function nextButton(hash, label) {
  return el("div", { class: "actions" }, el("a", { class: "button", href: hash }, label));
}

// Where "back" goes from a secondary page, so no page is a dead end (UXC-02 / UXC-10)
function backFor(hash) {
  const lastCo = lastCompany();
  const rules = [
    [/^#\/learn\/.+|^#\/(flashcards|quiz)/, "#/learn", "เรียนรู้"],
    [/^#\/practice\/.+/, "#/practice", "โจทย์ฝึกคิดทั้งหมด"],
    [/^#\/evolution/, "#/card/cpall/view", "7-Eleven (CPALL)"],
    [/^#\/(budget|start|services|line|mcp|status|vision|stats)/, "#/workspace", "พื้นที่ของฉัน"],
    [/^#\/guide/, "#/", "หน้าแรก"],
    [/^#\/demo\//, "#/vision", "ฟีเจอร์ทั้งหมด"],
    [/^#\/onboarding/, "#/", "หน้าแรก"],
    [/^#\/ask/, lastCo ? `#/card/${lastCo}` : "#/", lastCo ? companyOf(lastCo).brand : "สำรวจแบรนด์"],
  ];
  const hit = rules.find(([re]) => re.test(hash));
  return hit ? [hit[1], hit[2]] : null;
}
function backLink(hash) {
  const b = backFor(hash || location.hash);
  return b ? el("a", { class: "back", href: b[0] }, svgIcon("back"), b[1]) : null;
}

function page(title, lead, ...content) {
  view.className = "";
  view.replaceChildren(...[title ? backLink() : null, title ? el("h1", {}, title) : null, lead ? el("p", { class: "lead" }, lead) : null, ...content.flat()].filter(Boolean));
  view.focus({ preventScroll: true });
  window.scrollTo(0, 0);
}

function errorText(result, fallback) {
  return (result.body && result.body.message) || fallback;
}

// ---------- pages ----------
function home() {
  const view = document.getElementById("view");
  // first visit: a Welcome screen with one question at a time, skippable; nothing else competes with it
  // before the two questions: three short screens on what this site is (SiT 15 Dec: first-time users did not know what was here)
  if (typeof introNeeded !== "undefined" && introNeeded()) { introScreen(() => home()); return; }
  if (typeof welcomeNeeded !== "undefined" && welcomeNeeded()) { welcomeScreen(() => home()); return; }
  view.className = "wide";
  view.replaceChildren();
  document.title = "หุ้นใกล้ตัว";
  import("/ui/home.js").then(m => m.renderHome(view, {
    getJSON, session, whatsNew, continueCard,
    nextStep: () => (typeof recommendedStep !== "undefined" ? recommendedStep() : null),
    profileLine: () => (typeof profileSummary !== "undefined" ? profileSummary(readProfile()) : ""),
  }));
  // then, once, point at the main buttons
  if (typeof startTour !== "undefined") startTour();
}

// ---------- มีอะไรใหม่ตั้งแต่ครั้งก่อน: เทียบกับวันที่เข้ามาครั้งก่อนที่จำไว้ในเบราว์เซอร์นี้ ----------
// Only for someone who has been here before: a first visit has nothing "new since last time" (UXC-01 / UXC-08)
function whatsNew() {
  const box = el("div", {});
  (async () => {
    const last = readStore("hkt-last-visit", null, v => typeof v === "string" && /^\d{4}-\d{2}-\d{2}$/.test(v));
    localStorage.setItem("hkt-last-visit", JSON.stringify(new Date().toISOString().slice(0, 10)));
    if (!last) return;
    const ups = (await getJSON("/api/updates")).body;
    if (!Array.isArray(ups)) return;
    const watch = readWatch();
    const fresh = ups.filter(u => u.date > last);
    if (!fresh.length) return;
    box.replaceChildren(el("section", { class: "sec3 news3" },
      el("h2", {}, `มีอะไรใหม่ตั้งแต่ครั้งก่อน (${fresh.length})`),
      el("ul", { class: "items" }, fresh.map(u => el("li", {},
        u.companyId && watch.includes(u.companyId) ? el("span", { class: "badge" }, `${u.companyId.toUpperCase()} ที่คุณติดตาม`) : null, " ",
        el("a", { href: u.url }, u.title), " ",
        el("span", { class: "note" }, new Date(u.date).toLocaleDateString("th-TH", { dateStyle: "medium" }))))),
      el("p", { class: "note" }, "จำวันที่เข้ามาครั้งก่อนไว้ในเบราว์เซอร์นี้เท่านั้น ไม่ส่งการแจ้งเตือน")));
  })();
  return box;
}

// "ทำต่อ": what a returning visitor left half-done, each labelled by kind, so reading a company, a lesson and
// a practice question are not mixed up (user test, 14 Dec). From this browser's storage only.
const SECTION_NAMES = { biz: "ธุรกิจ", num: "ผลประกอบการ", risk: "โอกาสและความเสี่ยง", view: "มุมมอง Trinity" };
function continueItems() {
  const out = [];
  const ex = ["cpall-1q26-profit", "cpall-2026-forecast", "cpall-sssg-trend"]
    .find(id => { const st = loadPractice(id); return st.stage !== "done" && (st.stage === "compare" || Object.values(st.first || {}).some(Boolean) || (st.picks && st.picks.reasons && st.picks.reasons.length)); });
  if (ex) {
    const st = loadPractice(ex);
    out.push({ href: `#/practice/${ex}`, kind: "practice", k: "ฝึกคิด", t: st.title || "โจทย์ที่เริ่มไว้", co: "cpall",
      go: st.stage === "compare" ? "กลับไปเทียบคำตอบ" : "กลับไปตอบต่อ" });
  }
  const co = lastCompany();
  if (co) {
    const sec = readStore("hkt-last-sec", null, v => v && v.co === co && SECTION_NAMES[v.sec]);
    out.push({ href: `#/card/${co}${sec ? "/" + sec.sec : ""}`, kind: "card", k: "อ่านต่อ",
      t: `หน้าบริษัท ${companyOf(co).brand} (${companyOf(co).ticker})${sec ? " (" + SECTION_NAMES[sec.sec] + ")" : ""}`, co, go: "อ่านต่อ" });
  }
  const read = readStore("hkt-lessons", [], v => Array.isArray(v));
  const open = readStore("hkt-last-lesson", null, v => v && typeof v.id === "string" && typeof v.title === "string");
  const next = readStore("hkt-next-lesson", null, v => v && typeof v.id === "string" && typeof v.title === "string");
  if (open && !read.includes(open.id)) out.push({ href: `#/learn/${open.id}`, kind: "lesson", k: "บทเรียน", t: open.title, co: null, go: "อ่านบทนี้ต่อ" });
  else if (next && !read.includes(next.id)) out.push({ href: `#/learn/${next.id}`, kind: "lesson", k: "บทเรียนถัดไป", t: next.title, co: null, go: "เริ่มบทนี้" });
  return out;
}
function continueStep() { return continueItems()[0] || null; }
function continueCard(step) {
  step = step || continueStep();
  if (!step) return null;
  return el("a", { class: `cont cont-${step.kind}`, href: step.href },
    step.co ? logoPlate(step.co, companyOf(step.co).brand, "mini") : el("span", { class: "mini-ic" }, svgIcon(step.kind === "lesson" ? "doc" : "bulb")),
    el("span", {}, el("small", { class: "cont-k" }, step.k), step.t), el("span", { class: "cont-go" }, step.go || "ไปต่อ", svgIcon("arrow")));
}
function items(field, citations) {
  return el("ul", {}, ((field && field.items) || []).map(item =>
    el("li", {}, item.text, el("span", { class: "cites" },
      item.citationIds.map(id => citations[id]).filter(Boolean)
        .filter((c, i, all) => all.findIndex(o => o.url === c.url) === i).map(citeLink)))));
}

let brandsCache = null;
async function brandDirectory() {
  if (!brandsCache) brandsCache = getJSON("/api/brands").then(r => (r.ok && Array.isArray(r.body) ? r.body : []));
  return brandsCache;
}
const TINTS = { cpall: "#e5f1eb", advanc: "#eef5dd", bjc: "#eaf3d7", osp: "#fff4c8", mint: "#fdeaea" };
const SQUARE_LOGOS = new Set(["bjc", "osp"]);
function logoPlate(companyId, alt, size) {
  const plate = el("span", { class: `plate${SQUARE_LOGOS.has(companyId) ? " sq" : ""}${size ? " " + size : ""}` });
  const img = el("img", { src: `/img/brands/${companyId}.png`, alt, loading: "lazy" });
  img.addEventListener("error", () => { plate.className = `plate${size ? " " + size : ""}`; plate.replaceChildren(el("b", { class: "plate-name" }, alt)); });
  plate.append(img);
  return plate;
}
const ICONS = {
  chat: "M4 5.5h16v11H10l-5 4v-4H4z",
  bulb: "M9 18h6M10 21h4M12 3a6 6 0 00-3.5 10.9V16h7v-2.1A6 6 0 0012 3z",
  arrow: "M5 12h14M13 6l6 6-6 6",
  doc: "M6 3h8l4 4v14H6zM14 3v4h4M9 12h6M9 16h6",
  info: "M12 3a9 9 0 110 18 9 9 0 010-18zM12 11v5.5M12 7.6v.2",
  bookmark: "M6.5 3.5h11v17l-5.5-4-5.5 4z",
  back: "M19 12H5M11 6l-6 6 6 6",
  ext: "M14 4h6v6M20 4l-9 9M18 14v5H5V6h5",
  share: "M4 13v7h16v-7M12 3v12M7 8l5-5 5 5",
  pen: "M4 20h4L19 9l-4-4L4 16zM13.5 6.5l4 4",
};
function svgIcon(name, cls = "ic") {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24"); svg.setAttribute("class", cls); svg.setAttribute("aria-hidden", "true");
  const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
  path.setAttribute("d", ICONS[name]); svg.append(path);
  return svg;
}
// A question picked on a page goes to the chat, which asks it straight away
function askLink(companyId, question, label) {
  return el("a", { class: "ctx-go", href: `#/ask/${companyId}`, onclick: e => {
    if (sheetMedia.matches && onCompanyPage()) { e.preventDefault(); openAskSheet(companyId, question); return; }
    sessionStorage.setItem("hkt-ask-prefill", question);
  } },
    label || "ถาม AI", svgIcon("arrow"));
}
function ctxStrip(icon, text, action) {
  return el("div", { class: "ctx" }, svgIcon(icon), el("span", {}, text), action);
}
const num = v => Number(String(v).replace(/[^\d.]/g, ""));
const chgClass = c => (/^[+▲]/.test(String(c).trim()) ? "chg up" : /^[−\-▼]/.test(String(c).trim()) ? "chg dn" : "chg");

// "out of 100 baht of revenue, what is left as profit": only from cited headline figures, else nothing
function per100(figures) {
  const rev = figures.find(f => /^รายได้รวม/.test(f.label) && f.unit === "ล้านบาท");
  const net = figures.find(f => /^กำไรสุทธิ/.test(f.label) && f.unit === "ล้านบาท" && !/ไตรมาส|Q\d/.test(f.label));
  if (!rev || !net) return null;
  const gpm = figures.find(f => /อัตรากำไรขั้นต้น/.test(f.label) && f.unit === "%");
  const profit = Math.round(num(net.value) / num(rev.value) * 1000) / 10;
  if (!(profit > 0 && profit < 100)) return null;
  const cost = gpm ? Math.round((100 - num(gpm.value)) * 10) / 10 : null;
  const other = cost !== null ? Math.round((100 - cost - profit) * 10) / 10 : null;
  const seg = (cls, flex, text) => el("span", { class: cls, style: `flex:${flex}` }, text);
  return el("div", { class: "split" },
    el("h3", {}, "ได้รายได้ 100 บาท เหลือเป็นกำไรเท่าไร"),
    el("p", {}, `คิดจาก${rev.label} ${rev.value} ล้านบาท และ${net.label} ${net.value} ล้านบาท` + (gpm ? ` ส่วนต้นทุนสินค้าคิดจาก${gpm.label} ${gpm.value}%` : ""), " ", citeLink(net)),
    el("div", { class: "bar", role: "img", "aria-label": `จากรายได้ 100 บาท เหลือกำไรสุทธิประมาณ ${profit} บาท` },
      cost !== null ? [seg("a", cost, `ต้นทุนสินค้า ${cost}`), seg("b", other, `ค่าใช้จ่ายอื่น ${other}`)] : seg("a", 100 - profit, `ต้นทุนและค่าใช้จ่าย ${Math.round((100 - profit) * 10) / 10}`),
      seg("c", Math.max(profit, 3), String(profit))),
    // the values are written in the legend too: on a phone the bar is too narrow to hold them (user test, 14 Dec)
    el("div", { class: "legend" },
      cost !== null ? [el("span", {}, el("i", { class: "la" }), "ต้นทุนสินค้า ", el("b", { class: "lv" }, `${cost} บาท`)),
        el("span", {}, el("i", { class: "lb" }), "ค่าแรง ค่าเช่า ค่าขนส่ง ดอกเบี้ย ภาษี และอื่น ๆ ", el("b", { class: "lv" }, `${other} บาท`))]
        : el("span", {}, el("i", { class: "la" }), "ต้นทุนและค่าใช้จ่ายทั้งหมด ", el("b", { class: "lv" }, `${Math.round((100 - profit) * 10) / 10} บาท`)),
      el("span", {}, el("i", { class: "lc" }), el("b", {}, `กำไรสุทธิราว ${profit} บาท`))),
    el("p", { class: "fine" }, "ตัวเลขปัดเศษ เป็นภาพประกอบความเข้าใจ อัตรากำไรขั้นต้นคิดจากยอดขาย ส่วนกำไรสุทธิคิดจากรายได้รวม จึงเทียบกันได้โดยประมาณ"));
}

function termFor(label, terms) {
  const items = (terms && terms.items) || [];
  return items.find(t => {
    const head = t.text.split(/[:(（]/)[0].trim();
    return head && label.includes(head);
  });
}

// one link per page, in page order (was "หน้า 64หน้า 63", QA 14 Dec); CSS puts a gap between neighbours
function sortedCites(ids, cites) {
  return ids.map(id => cites[id]).filter(Boolean).filter((c, i, all) => all.findIndex(o => o.url === c.url) === i)
    .sort((a, b) => (a.printedPage || a.page || 0) - (b.printedPage || b.page || 0));
}
function pointList(field, cites, max) {
  const list = ((field && field.items) || []).slice(0, max || 99);
  return el("ul", { class: "points" }, list.map(item => el("li", {}, item.text, " ",
    sortedCites(item.citationIds, cites)
      .map(c => el("a", { class: "pg", href: c.url, target: "_blank", rel: "noopener", onclick: () => track("citation_open", { id: c.id }) },
        pageLabel(c))))));
}

// ---------- คำศัพท์ -> บทเรียนเฉพาะเรื่อง (UXC-07) ----------
const TERM_LESSON = [
  [/GPM|อัตรากำไรขั้นต้น|SG&A|ค่าใช้จ่ายขายและบริหาร|ค่าเสื่อม/, "margin"],
  [/SSSG|สาขาเดิม/, "sssg"], [/EPS|กำไรต่อหุ้น|กำไรสุทธิ/, "eps"], [/P\/E|ราคาต่อกำไร/, "pe"],
  [/ประมาณการ|สมมติฐาน|ผลจริง/, "actual-vs-forecast"], [/ความเสี่ยง/, "read-risks"],
];
function lessonFor(text) {
  const hit = TERM_LESSON.find(([re]) => re.test(text || ""));
  return hit ? hit[1] : null;
}
const LAST_CO = "hkt-last-company";
function rememberCompany(id) { if (COMPANY_LIST.some(c => c.id === id)) localStorage.setItem(LAST_CO, JSON.stringify(id)); }
function lastCompany() { return readStore(LAST_CO, null, v => COMPANY_LIST.some(c => c.id === v)); }

// "1,022,143 ล้านบาท" อ่านยาก: แสดงคำอ่านโดยประมาณ คู่กับตัวเลขเต็มตามรายงาน
function friendlyMillion(value, unit) {
  if (unit !== "ล้านบาท") return "";
  const n = num(value);
  const fmt = (x, word) => `ราว ${x.toLocaleString("th-TH", { maximumFractionDigits: x < 10 ? 2 : 1 })} ${word}บาท`;
  return n >= 1e6 ? fmt(n / 1e6, "ล้านล้าน") : n >= 1e5 ? fmt(n / 1e5, "แสนล้าน") : n >= 1e4 ? fmt(n / 1e4, "หมื่นล้าน") : n >= 1e3 ? fmt(n / 1e3, "พันล้าน") : "";
}

function toast(text, link) {
  document.querySelectorAll(".toast").forEach(t => t.remove());
  const t = el("div", { class: "toast", role: "status" }, text, link ? [" ", link] : null);
  document.body.append(t);
  setTimeout(() => t.remove(), 4000);
}

function followButton(companyId, ticker) {
  const btn = el("button", { type: "button", class: "follow-btn" });
  const paint = () => {
    const on = readWatch().includes(companyId);
    const svg = svgIcon("bookmark");
    btn.replaceChildren(svg, el("span", {}, on ? "ติดตามอยู่" : "ติดตาม"));
    btn.classList.toggle("on", on);
    btn.setAttribute("aria-pressed", on ? "true" : "false");
    btn.setAttribute("aria-label", on ? `ติดตาม ${ticker} อยู่ กดเพื่อเลิกติดตาม` : `ติดตาม ${ticker}`);
  };
  btn.addEventListener("click", () => {
    const list = readWatch();
    const on = !list.includes(companyId);
    localStorage.setItem("hkt-watch", JSON.stringify(on ? [...list, companyId] : list.filter(x => x !== companyId)));
    paint();
    toast(on ? `ติดตาม ${ticker} แล้ว` : `เลิกติดตาม ${ticker} แล้ว`, on ? el("a", { href: "#/workspace" }, "ดูในพื้นที่ของฉัน") : null);
  });
  paint();
  return btn;
}

// ---------- แชร์: ลิงก์มีแค่ที่อยู่ของหน้า เปิดแล้วเข้าหน้านั้นได้เลย ไม่ต้องสมัคร ไม่มีข้อมูลของผู้อ่านใน URL (gap 4, 15 Dec) ----------
function shareLink(hash) { return `${location.origin}/${hash}`; }

function copyFallback(url) {
  // no clipboard (old browser / plain http): show the link selected so the reader can copy it by hand
  document.querySelectorAll(".toast").forEach(t => t.remove());
  const input = el("input", { type: "text", readonly: true, value: url, "aria-label": "ลิงก์ของหน้านี้", onfocus: e => e.target.select() });
  const t = el("div", { class: "toast share-toast", role: "status" }, el("span", {}, "คัดลอกลิงก์นี้ไปส่งได้เลย"), input,
    el("button", { type: "button", class: "link", onclick: () => t.remove() }, "ปิด"));
  document.body.append(t);
  input.focus();
  setTimeout(() => t.remove(), 15000);
}

function shareButton(hash, title, text) {
  const btn = el("button", { type: "button", class: "share-btn", "aria-label": `แชร์ลิงก์หน้า ${title}` }, svgIcon("share"), el("span", {}, "แชร์"));
  btn.addEventListener("click", async () => {
    const url = shareLink(hash);
    if (navigator.share) {
      try { await navigator.share({ title, text, url }); return; }
      catch (err) { if (err && err.name === "AbortError") return; } // closed the share sheet
    }
    try { await navigator.clipboard.writeText(url); toast("คัดลอกลิงก์แล้ว ส่งให้เพื่อนได้เลย"); }
    catch (_) { copyFallback(url); }
  });
  return btn;
}

// ---------- สมมติฐานของฉัน: ข้อความอิสระต่อหุ้น เก็บในเบราว์เซอร์นี้เท่านั้น ไม่ส่งขึ้นเซิร์ฟเวอร์ (gap 4, 15 Dec) ----------
const NOTES_KEY = "hkt-notes";
const NOTE_MAX = 1000;
const whenThai = iso => new Date(iso).toLocaleString("th-TH", { dateStyle: "medium", timeStyle: "short" });
function readNotes() {
  const all = readStore(NOTES_KEY, {}, isPlain);
  return Object.fromEntries(Object.entries(all).filter(([id, n]) => COMPANY_LIST.some(c => c.id === id)
    && isPlain(n) && typeof n.text === "string" && n.text.trim() && typeof n.savedAt === "string"));
}
function saveNote(id, text) {
  const all = readNotes();
  const clean = String(text || "").slice(0, NOTE_MAX);
  if (clean.trim()) all[id] = { text: clean, savedAt: new Date().toISOString() }; else delete all[id];
  localStorage.setItem(NOTES_KEY, JSON.stringify(all));
}

function noteBox(companyId, label) {
  const co = companyOf(companyId);
  const saved = readNotes()[companyId];
  const area = el("textarea", { id: `note-${companyId}`, rows: "4", maxlength: String(NOTE_MAX),
    placeholder: `เช่น ฉันคิดว่า ${co.brand} จะขายดีขึ้นเพราะ… สิ่งที่จะทำให้ฉันเปลี่ยนใจคือ…` });
  area.value = saved ? saved.text : "";
  const status = el("p", { class: "hypo-status", "aria-live": "polite" }, saved ? `บันทึกล่าสุด ${whenThai(saved.savedAt)}` : "พิมพ์ในช่องนี้ ระบบจะบันทึกให้อัตโนมัติ");
  let timer;
  const commit = () => {
    clearTimeout(timer);
    saveNote(companyId, area.value);
    const now = readNotes()[companyId];
    status.textContent = now ? `บันทึกในเบราว์เซอร์นี้แล้วเมื่อ ${whenThai(now.savedAt)}` : "ลบข้อความแล้ว";
  };
  area.addEventListener("input", () => { clearTimeout(timer); status.textContent = "กำลังบันทึก…"; timer = setTimeout(commit, 700); });
  area.addEventListener("blur", () => { if (timer) commit(); timer = null; });
  return el("div", { class: "hypo" },
    el("label", { for: area.id }, label || `สมมติฐานของคุณเรื่อง ${co.brand}`), area, status);
}

// what the reader wrote earlier, shown as it was before they read something new (Research Evolution)
function noteReview(companyId) {
  const co = companyOf(companyId), saved = readNotes()[companyId];
  return el("section", { class: "panel hypo-review", "aria-label": "ทบทวนสิ่งที่คุณจดไว้" },
    el("h2", { style: "margin-top:0" }, "ทบทวนสิ่งที่คุณจดไว้"),
    saved
      ? [el("p", { class: "src-label" }, `คุณจดไว้เมื่อ ${whenThai(saved.savedAt)}`),
        el("blockquote", { class: "hypo-quote" }, saved.text),
        el("p", {}, "อ่านสิ่งที่เปลี่ยนไปด้านบนแล้ว สมมติฐานของคุณยังเหมือนเดิมไหม มีข้อไหนที่ข้อมูลใหม่ทำให้ต้องคิดใหม่ ถ้าเปลี่ยนใจ แก้ไว้ตรงนี้ได้เลย")]
      : el("p", {}, `ยังไม่ได้จดสมมติฐานเรื่อง ${co.brand} ลองจดสั้น ๆ ว่าคุณคิดอย่างไร แล้วกลับมาเทียบเมื่อมีบทวิเคราะห์ฉบับใหม่`),
    el("details", { class: "more", open: !saved }, el("summary", {}, saved ? "แก้สมมติฐาน" : "จดสมมติฐาน"),
      noteBox(companyId)),
    el("p", { class: "note" }, "เก็บในเบราว์เซอร์นี้เท่านั้น ไม่ส่งไปที่ไหน"));
}

// ภาษาง่ายเป็นร่างรอทีมตรวจ: แสดงคู่กับข้อความต้นฉบับจากรายงานเสมอ (UXC-05)
function pageLinks(item, cites) {
  return sortedCites(item.citationIds, cites)
    .map(c => el("a", { class: "pg", href: c.url, target: "_blank", rel: "noopener", onclick: () => track("citation_open", { id: c.id }) },
      pageLabel(c)));
}
function plainList(field, plainLines, cites, from, to) {
  const list = ((field && field.items) || []).map((item, i) => [item, (plainLines && plainLines[i]) || item.text]).slice(from, to);
  return el("ul", { class: "points" }, list.map(([item, text]) => el("li", {}, withTerms(text), " ", pageLinks(item, cites))));
}
function originals(fields, cites) {
  const basics = typeof explainLevel !== "undefined" && explainLevel() === "basics";
  return el("details", { class: "orig", "data-orig": "1", open: basics },
    el("summary", {}, svgIcon("doc"), "ข้อความจากรายงาน (ต้นฉบับ)"),
    // flatten: el() only unwraps one array level, a nested array would print as [object ...]
    fields.flatMap(([title, field]) => [title ? el("h4", {}, title) : null,
      el("ul", { class: "points" }, ((field && field.items) || []).map(item => el("li", {}, item.text, " ", pageLinks(item, cites))))]));
}
function summaryLine(text) {
  return text ? el("p", { class: "sum" }, withTerms(text)) : null;
}

// ---------- ⓘ ข้างคำศัพท์ (SiT feedback 14 Dec: ป้ายบอกให้แตะ ⓘ แต่ไม่มีให้แตะ) ----------
// poc/data/glossary.json comes with /api/card. Each term gets one ⓘ per page, at its first place on screen.
let GLOSSARY = [], TERMS_SHOWN = new Set();
// one ⓘ per term per section: each section can be read on its own (anchors jump straight to it)
function newTermScope() { TERMS_SHOWN = new Set(); return undefined; }
function glossaryReset(terms) { GLOSSARY = Array.isArray(terms) ? terms : []; TERMS_SHOWN = new Set(); }
function glossTip(g, label) {
  const tip = el("details", { class: "tip", ontoggle: () => {
    if (!tip.open) return;
    document.querySelectorAll("details.tip[open]").forEach(o => { if (o !== tip) o.open = false; });
    // open upward when there is room, so the card never covers the number or line it explains (SiT, 14 Dec)
    tip.classList.toggle("up", tip.getBoundingClientRect().top > 240);
  } }, el("summary", { "aria-label": `${label || g.term} หมายถึงอะไร` }, svgIcon("info")),
    el("div", { class: "tip-body" }, el("p", {}, el("b", {}, g.term), " ", g.short),
      g.href ? el("a", { href: g.href }, g.href.startsWith("#/learn") ? "อ่านบทเรียนสั้นเรื่องนี้" : "อ่านเพิ่ม") : null));
  return tip;
}
// a tap anywhere else, or Esc, closes an open term card
document.addEventListener("click", e => {
  document.querySelectorAll("details.tip[open]").forEach(t => { if (!t.contains(e.target)) t.open = false; });
});
document.addEventListener("keydown", e => {
  if (e.key === "Escape") document.querySelectorAll("details.tip[open]").forEach(t => { t.open = false; });
});
function withTerms(text) {
  if (!GLOSSARY.length || typeof text !== "string") return text;
  let best = null;
  for (const g of GLOSSARY) {
    if (TERMS_SHOWN.has(g.term)) continue;
    for (const m of g.match) {
      const i = text.indexOf(m);
      if (i >= 0 && (!best || i < best.i || (i === best.i && m.length > best.m.length))) best = { i, m, g };
    }
  }
  if (!best) return [text];
  TERMS_SHOWN.add(best.g.term);
  const end = best.i + best.m.length;
  return [text.slice(0, end), glossTip(best.g, best.m), ...withTerms(text.slice(end))];
}

function termTip(label, terms) {
  const known = GLOSSARY.find(g => !TERMS_SHOWN.has(g.term) && g.match.some(m => label.includes(m)));
  if (known) { TERMS_SHOWN.add(known.term); return glossTip(known, label); }
  const term = termFor(label, terms);
  if (!term) return null;
  const lesson = lessonFor(term.text);
  return el("details", { class: "tip" }, el("summary", { "aria-label": `${label} หมายถึงอะไร` }, svgIcon("info")),
    el("div", { class: "tip-body" }, el("p", {}, term.text),
      lesson ? el("a", { href: `#/learn/${lesson}` }, "อ่านบทเรียนสั้นเรื่องนี้") : null));
}

// ---------- ภาพรวมบริษัทแม่: รายได้แยกตามกลุ่มธุรกิจ (SiT feedback 14 Dec: BJC ไม่ได้มีแค่ Big C) ----------
// numbers from poc/data/revenue_mix.json (One Report 1.2.1); the brand the reader came from is marked in its group
function revenueMix(mix, ticker, parentName, brandName) {
  if (!mix || !Array.isArray(mix.parts) || !mix.parts.length) return null;
  const percent = p => `${p.pctText.replace("%", "")}%`;
  const mine = mix.parts.findIndex(p => (p.examples || []).some(b => brandName && (brandName.startsWith(b) || b.startsWith(brandName))));
  const baht = n => `${n.toLocaleString("th-TH")} ล้านบาท`;
  // "อื่น ๆ" / "รายได้อื่น" rows are not a business: count only the real groups, so the title agrees with the text below (QA 14 Dec)
  const groups = mix.parts.filter(p => !/^(อื่น|รายได้อื่น)/.test(p.label)).length;
  return el("section", { class: "mix", "aria-label": `ภาพรวมธุรกิจของ ${ticker}` },
    el("h3", {}, `${ticker} มีธุรกิจหลัก ${groups} กลุ่ม`),
    el("p", { class: "mix-lead" }, `${parentName || ticker} ไม่ได้มีแค่${brandName ? ` ${brandName}` : "แบรนด์เดียว"} รายได้ปี ${mix.year} ที่รายงานแยกตามกลุ่มธุรกิจรวม ${baht(mix.totalMillion)}`),
    el("div", { class: "seg mix-bar", role: "img", "aria-label": mix.parts.map(p => `${p.label} ${percent(p)}`).join(", ") },
      mix.parts.map((p, i) => el("span", { class: `s${i + 1}`, style: `flex:${p.pct}` }, p.pct >= 20 ? el("b", {}, percent(p)) : null))),
    el("ul", { class: "mix-list" }, mix.parts.map((p, i) => el("li", { class: i === mine ? "mine" : null },
      el("i", { class: `s${i + 1}` }),
      el("span", { class: "mix-name" }, el("b", {}, p.label),
        (p.examples || []).length ? el("small", {}, `เช่น ${p.examples.join(", ")}`) : null,
        i === mine ? el("em", {}, `${brandName} อยู่ในกลุ่มนี้`) : null),
      el("span", { class: "mix-num" }, el("b", {}, percent(p)), el("small", {}, baht(p.amountMillion)))))),
    el("p", { class: "cap" },
      el("span", {}, `ชื่อกลุ่มเขียนให้อ่านง่าย ตัวเลขยกจาก One Report หัวข้อโครงสร้างรายได้ ยอดรวมนี้อาจต่างจากรายได้รวมในส่วนผลประกอบการ เพราะนับต่างกันเล็กน้อย${mix.pctNote ? ` ${mix.pctNote}` : ""}`),
      " ", citeLink(mix)));
}

function metricTile(f, terms) {
  return el("div", { class: "met" },
    el("div", { class: "v" }, f.value, el("small", {}, " " + f.unit)),
    el("div", { class: "l" }, f.label, termTip(f.label, terms)),
    el("div", { class: "s" }, f.change ? el("span", { class: chgClass(f.change) }, f.change) : null, " ",
      citeLink(f)));
}

const NEAR = { cpall: ["bjc", "ค้าปลีกเหมือนกัน"], bjc: ["cpall", "ค้าปลีกเหมือนกัน"], osp: ["cpall", "สินค้าขายผ่านร้านค้าปลีก"],
  mint: ["osp", "สินค้าอุปโภคบริโภคเหมือนกัน"], advanc: ["cpall", "บริการที่คนใช้ทุกวันเหมือนกัน"] };

async function cardPage(companyId, sectionId) {
  page("กำลังโหลด…", null);
  const [result, directory] = await Promise.all([getJSON(`/api/card?company=${encodeURIComponent(companyId)}`), brandDirectory()]);
  const brand = companyOf(companyId);
  if (!result.ok) {
    page("ข้อมูลบริษัทนี้กำลังรอทีมตรวจ", "เราแสดงเฉพาะข้อมูลที่ทีมตรวจตัวเลขเทียบกับเอกสารแล้ว ระหว่างนี้ลองถาม AI จากรายงานได้",
      nextButton(`#/ask/${brand.id}`, `ถาม AI เรื่อง ${brand.brand}`));
    return;
  }
  const c = result.body, cites = c.citations || {}, plain = c.plain || {}, sum = plain.summary || {};
  glossaryReset(c.glossary && c.glossary.terms);
  track("card_open", { company: companyId });
  markSeen("quick");
  rememberCompany(companyId);
  const co = directory.find(d => d.companyId === companyId);
  const siblings = co ? Object.keys(co.brands).filter(b => b !== brand.brand).slice(0, 4) : [];
  const figures = (c.key_figures || []).map(f => ({
    ...Object.values(cites).find(source => source.url === f.url && source.page === f.page),
    ...f,
  }));
  const reviewed = c.reviewed_at ? new Date(c.reviewed_at).toLocaleDateString("th-TH", { dateStyle: "medium" }) : "";
  const hasPractice = companyId === "cpall";
  const [lead, ...rest] = figures;
  const headline = co?.figure;
  const headlineSource = headline && figures.find(f => f.url === headline.url && f.page === headline.page);
  // the profile only changes order and what starts open: every part is still on the page
  const stage = typeof profileStage !== "undefined" ? profileStage() : "new";
  const goal = typeof readProfile !== "undefined" ? (readProfile().goals || [])[0] : null;
  const more = (label, ...body) => el("details", { class: "more" }, el("summary", {}, label), ...body);
  const moreOpen = (open, label, ...body) => { const d = more(label, ...body); if (open) d.open = true; return d; };
  const split = c.profit_split;

  const sections = [
    ["biz", "ธุรกิจ", el("section", { class: "blk", id: "sec-biz", "data-terms": newTermScope() },
      el("h2", {}, "ทำธุรกิจอะไร และหาเงินจากไหน"), summaryLine(sum.biz),
      stage === "follow" ? null : revenueMix(c.revenue_mix, c.ticker, brand.short, brand.brand),
      split ? el("figure", { class: "seg-wrap" },
        el("div", { class: "seg", role: "img", "aria-label": split.parts.map(p => `${p.label} ${p.pct}%`).join(", ") },
          split.parts.map((p, i) => el("span", { class: `s${i + 1}`, style: `flex:${p.pct}` }, el("b", {}, `${p.pct}%`)))),
        el("ul", { class: "seg-legend" }, split.parts.map((p, i) => el("li", {}, el("i", { class: `s${i + 1}` }), el("b", {}, `${p.pct}%`), " ", p.label))),
        el("figcaption", { class: "cap" }, el("span", {}, split.title,
          c.revenue_mix ? " สัดส่วนกำไรนี้คิดก่อนหักรายการระหว่างบริษัทในเครือ ส่วนกล่องรายได้ด้านบนคิดหลังหัก จึงเทียบกันตรง ๆ ไม่ได้" : null),
          el("a", { class: "src", href: split.url, target: "_blank", rel: "noopener" }, svgIcon("doc"), `หน้า ${split.page}`))) : null,
      plainList(c.business_model, plain.business_model, cites, 0, 2),
      more("อ่านเพิ่ม", plainList(c.business_model, plain.business_model, cites, 2), originals([[null, c.business_model]], cites)))],
    ["num", "ผลประกอบการ", el("section", { class: "blk", id: "sec-num", "data-terms": newTermScope() },
      el("h2", {}, "ปีที่แล้วทำเงินได้เท่าไร"), summaryLine(sum.num),
      lead ? el("div", { class: "big" }, el("div", { class: "lbl" }, lead.label, termTip(lead.label, c.financial_terms)),
        el("div", { class: "num" }, lead.value, el("small", {}, lead.unit)),
        friendlyMillion(lead.value, lead.unit) ? el("div", { class: "read" }, friendlyMillion(lead.value, lead.unit)) : null,
        el("div", { class: "meta" }, lead.change ? el("span", { class: chgClass(lead.change) }, `${lead.change} จากปีก่อน`) : null,
          citeLink(lead))) : null,
      per100(figures),
      hasPractice ? (() => { const box = el("div", { class: "fc-slot" }); forecastCompare(box); return box; })() : null,
      el("p", { class: "ctx-note" }, "ตัวเลขไหนยังไม่เข้าใจ ", askLink(companyId, `ผลประกอบการของ ${brand.brand} ปีล่าสุดเป็นอย่างไร`, "ถาม AI ได้เลย")),
      rest.length ? (stage === "new" ? more("ตัวเลขอื่น ๆ ของปีนี้", el("div", { class: "mets" }, rest.map(f => metricTile(f, c.financial_terms))))
        : el("div", { class: "mets" }, rest.map(f => metricTile(f, c.financial_terms)))) : null,
      moreOpen(stage === "follow", "อ่านผลจริงและประมาณการ",
        el("h3", {}, "ผลประกอบการจริง"), el("p", { class: "src-label" }, "จากรายงานของบริษัท"), pointList(c.actual_results, cites),
        el("h3", {}, "ประมาณการจากบทวิเคราะห์ Trinity"),
        el("p", { class: "src-label" }, `บทวิเคราะห์วันที่ ${c.research_date ? new Date(c.research_date).toLocaleDateString("th-TH", { dateStyle: "medium" }) : "-"} (ประมาณการ อาจเปลี่ยนได้)`),
        pointList(c.forecast_results, cites), el("h3", {}, "สมมติฐานที่ใช้"), pointList(c.assumptions, cites),
        el("p", { class: "note" }, el("a", { href: "#/learn/actual-vs-forecast" }, "ผลจริงกับประมาณการต่างกันอย่างไร"))))],
    ["risk", "โอกาสและความเสี่ยง", el("section", { class: "blk", id: "sec-risk", "data-terms": newTermScope() },
      el("h2", {}, "โอกาสและความเสี่ยงที่ควรรู้"), summaryLine(sum.risk),
      el("div", { class: "or" },
        el("div", { class: "op" }, el("h3", {}, el("i"), "สิ่งที่ช่วยให้โต"), plainList(c.revenue_drivers, plain.revenue_drivers, cites, 0, 2)),
        el("div", { class: "rk" }, el("h3", {}, el("i"), "ความเสี่ยง"), plainList(c.key_risks, plain.key_risks, cites, 0, 2))),
      el("p", { class: "ctx-note" }, "ไม่แน่ใจว่าความเสี่ยงในรายงานอ่านอย่างไร ", el("a", { href: "#/learn/read-risks" }, "อ่านบทเรียนสั้น 2 นาที")),
      more("อ่านเพิ่ม",
        el("h3", {}, "สิ่งที่ช่วยให้โต"), plainList(c.revenue_drivers, plain.revenue_drivers, cites, 2),
        el("h3", {}, "ความเสี่ยง"), plainList(c.key_risks, plain.key_risks, cites, 2),
        originals([["สิ่งที่ช่วยให้โต", c.revenue_drivers], ["ความเสี่ยง", c.key_risks]], cites),
        el("p", { class: "note" }, el("a", { href: "#/learn/read-risks" }, "บทเรียนสั้น: อ่านความเสี่ยงในรายงานอย่างไร"))))],
    ["view", "มุมมอง Trinity", el("section", { class: "blk", id: "sec-view", "data-terms": newTermScope() },
      el("h2", {}, "นักวิเคราะห์ Trinity มองอย่างไร"),
      analystViewBox(c.analyst_view, c.ticker) || el("p", { class: "note" }, "ยังไม่มีมุมมองนักวิเคราะห์ของหุ้นนี้"),
      companyId === "cpall" ? more("ข่าวแจ้งตลาดฯ ล่าสุด และบทวิเคราะห์ที่เปลี่ยนไป", newsBox(),
        el("p", {}, el("a", { href: "#/evolution" }, "บทวิเคราะห์เปลี่ยนไปอย่างไรตั้งแต่ต้นปี"))) : null)],
  ];

  const [nearId, nearWhy] = NEAR[companyId] || [COMPANY_LIST.find(o => o.id !== companyId).id, ""];
  const near = companyOf(nearId);
  // ONE next step at the end of the page, chosen by what the reader said they want
  const end = goal === "start"
    ? { t: "ลองคำนวณว่างบของคุณซื้อหุ้นได้กี่หุ้น", why: "ใส่ราคาเอง เห็นค่าธรรมเนียมตามที่ Trinity ประกาศ", href: "#/budget", label: "คำนวณงบ" }
    : goal === "research"
      ? (hasPractice ? { t: "ลองคิดแบบนักวิเคราะห์", why: stage === "new" ? "ยอดขายโต 5.5% แต่กำไรโต 20.2% คุณคิดว่าเพราะอะไร" : "ผลจริงต่างจากประมาณการอย่างไร และเพราะอะไร", href: stage === "new" ? "#/practice/cpall-1q26-profit" : "#/practice/cpall-2026-forecast", label: "เริ่มโจทย์" }
        : { t: `มีอะไรสงสัยเรื่อง ${brand.brand} ถามได้เลย`, why: "AI ตอบจากรายงานจริง พร้อมเลขหน้าให้เปิดตรวจ", href: `#/ask/${companyId}`, label: "ถาม AI" })
      : { t: `ดู ${near.brand} ต่อไหม`, why: nearWhy, href: `#/card/${near.id}`, label: `เปิด ${near.brand}` };
  const noteBlock = el("section", { class: "blk hypo-blk", id: "sec-note", "aria-label": "สมมติฐานของฉัน" },
    el("h2", {}, "จดสมมติฐานของคุณ"),
    el("p", { class: "note" }, "อ่านแล้วคิดอย่างไรกับบริษัทนี้ จดสั้น ๆ ด้วยคำของคุณเอง และอะไรจะทำให้คุณเปลี่ยนใจ แล้วกลับมาทบทวนเมื่อมีข้อมูลใหม่ เก็บในเบราว์เซอร์นี้เท่านั้น ไม่ส่งไปที่ไหน"),
    noteBox(companyId),
    el("div", { class: "note related-links" },
      el("a", { href: "#/workspace" }, "ดูบันทึกทุกหุ้น"),
      companyId === "cpall" ? el("a", { href: "#/evolution" }, "ดูว่าบทวิเคราะห์เปลี่ยนอย่างไร") : null));
  const endBlock = el("section", { class: "endcta", "aria-label": "ขั้นต่อไป" },
    el("h2", {}, end.t), end.why ? el("p", {}, end.why) : null,
    el("a", { class: "button", href: end.href }, end.label));

  const order = stage === "follow" ? ["view", "num", "risk", "biz"] : ["biz", "num", "risk", "view"];
  const ordered = order.map(id => sections.find(x => x[0] === id));
  const anchors = el("nav", { class: "anchors", "aria-label": "ไปยังส่วน" },
    ordered.map(([id, label]) => el("a", { href: `#/card/${companyId}/${id}`, "data-sec": id, onclick: e => {
      e.preventDefault(); history.replaceState(null, "", `#/card/${companyId}/${id}`);
      document.getElementById(`sec-${id}`).scrollIntoView({ behavior: "smooth", block: "start" });
    } }, label)));

  document.title = `${brand.brand} (${c.ticker}) | หุ้นใกล้ตัว`;
  page(null, null, el("div", { class: "cp one", style: `--tint:${TINTS[companyId] || "#f3f3f8"}` },
    el("a", { class: "back", href: "#/" }, svgIcon("back"), "สำรวจแบรนด์"),
    el("div", { class: "idrow co-hero", style: `--tint:${TINTS[companyId] || "#f3f3f8"}` }, logoPlate(companyId, brand.brand, "id"),
      el("div", { class: "who" }, el("h1", {}, brand.brand),
        el("p", { class: "belongs" }, el("b", {}, brand.short || (co ? co.name : brand.ticker)), " (", el("b", {}, c.ticker), ")"),
        siblings.length ? el("p", { class: "belongs" }, `แบรนด์อื่นในกลุ่ม ${siblings.join(", ")}`) : null),
      null),
    el("section", { class: "co-overview", "aria-label": "สรุปบริษัท" },
      summaryLine(sum.biz || c.business_model?.items?.[0]?.text),
      headline ? el("div", { class: "co-highlight" },
        el("span", {}, headline.label, /ปี \d{4}/.test(headline.label) ? null : ` (${headline.period})`),
        el("strong", {}, `${headline.value} ${headline.unit}`),
        citeLink({ ...(headlineSource || headline), title: "One Report" })) : null,
      el("div", { class: "co-overview-actions" },
        el("a", { class: "button co-primary", href: `#/ask/${companyId}`, onclick: e => {
          if (sheetMedia.matches) { e.preventDefault(); openAskSheet(companyId); }
        } }, svgIcon("chat"), `ถามเรื่อง ${brand.brand}`),
        el("div", { class: "co-acts" }, followButton(companyId, c.ticker),
        shareButton(`#/card/${companyId}`, `${brand.brand} (${c.ticker}) | หุ้นใกล้ตัว`,
          `${brand.brand} (${c.ticker}) ทำธุรกิจอะไร หาเงินจากไหน อ่านสรุปจากรายงานจริงพร้อมเลขหน้าที่หุ้นใกล้ตัว`)))),
    typeof levelSwitch !== "undefined" ? el("details", { class: "readbar read-level" },
      el("summary", {}, `ระดับคำอธิบาย (${LEVEL_NAME[stage]})`), levelSwitch()) : null,
    // "อ่านงบเองได้" starts with the analyst view; the parent-company overview still comes first (QA 14 Dec)
    stage === "follow" ? revenueMix(c.revenue_mix, c.ticker, brand.short, brand.brand) : null,
    anchors, ordered.map(s => s[2]), noteBlock,
    (() => {
      const box = el("div", {});
      getJSON(`/api/i3/published?company=${encodeURIComponent(companyId)}`).then(res => {
        const items = res.ok && res.body && Array.isArray(res.body.items) ? res.body.items : [];
        if (!items.length) return;
        box.replaceChildren(el("section", { class: "blk", "aria-label": "ข้อมูลที่ผ่านการตรวจใน I3 Staging" },
          el("h2", {}, "ข้อเท็จจริงที่ผ่านการตรวจและเผยแพร่ (I3 Staging)"),
          el("ul", { class: "items" }, items.map(it => el("li", {},
            it.body, " ",
            el("a", { href: `${it.sourceUrl}#page=${it.page}`, target: "_blank", rel: "noopener" }, `หน้า ${it.page} ↗`),
            el("span", { class: "note" }, ` · ตรวจโดย ${it.reviewedBy} · เผยแพร่โดย ${it.publishedBy}${it.publishedAt ? ` (${it.publishedAt.slice(0, 10)})` : ""}`))))));
      });
      return box;
    })(),
    endBlock,
    // the one place the page says how it was made (was three lines saying the same, SiT feedback 14 Dec)
    el("p", { class: "reviewed" }, "ตัวเลขทุกตัวยกจากรายงานจริง กดเลขหน้าเพื่อเปิดต้นฉบับได้ ประโยคภาษาง่ายเขียนโดย AI และทีมกำลังตรวจ"),
    el("a", { class: "ask-float", href: `#/ask/${companyId}` }, svgIcon("chat"), "ถาม AI")));
  view.className = "wide";

  if ("IntersectionObserver" in window) {
    const spy = new IntersectionObserver(entries => entries.forEach(en => {
      if (!en.isIntersecting) return;
      const id = en.target.id.replace("sec-", "");
      anchors.querySelectorAll("a").forEach(a => a.classList.toggle("on", a.dataset.sec === id));
      localStorage.setItem("hkt-last-sec", JSON.stringify({ co: companyId, sec: id }));
    }), { rootMargin: "-30% 0px -60% 0px" });
    ordered.forEach(([id]) => spy.observe(document.getElementById(`sec-${id}`)));
    anchors.querySelector("a").classList.add("on");
  }
  if (sectionId && document.getElementById(`sec-${sectionId}`)) {
    requestAnimationFrame(() => document.getElementById(`sec-${sectionId}`).scrollIntoView({ block: "start" }));
  }
}

// ---------- มุมมองนักวิเคราะห์ Trinity: การ์ดกรมท่าตาม Mockup v3 ค่าทั้งหมดจาก poc/data/analyst_view.json ----------
function analystViewBox(v, ticker = "CPALL") {
  if (!v) return null;
  const close = num(v.closeAtReport), target = num(v.targetPrice);
  const track = v.targetPrice && close > 0 && target > 0 ? (() => {
    const lo = Math.min(close, target), hi = Math.max(close, target);
    const pos = x => `${hi === lo ? 0 : Math.round((x - lo) / (hi - lo) * 82)}%`;
    return el("div", { class: "track", role: "img", "aria-label": `ราคาปิดวันออกบท ${v.closeAtReport} บาท ราคาเป้าหมายปี ${v.targetYear} ${v.targetPrice} บาท` },
      el("div", { class: "fill", style: `left:${pos(lo)};width:${parseInt(pos(hi)) - parseInt(pos(lo))}%` }),
      el("span", { class: "p", style: `left:${pos(close)}` }), el("span", { class: "lb", style: `left:${pos(close)}` }, "ราคาปิดวันออกบท ", el("b", {}, v.closeAtReport)),
      el("span", { class: "p t", style: `left:${pos(target)}` }), el("span", { class: "lb lt", style: `left:${pos(target)}` }, `ราคาเป้าหมายปี ${v.targetYear} `, el("b", {}, v.targetPrice)));
  })() : null;
  return el("div", { class: "aview", role: "note", "aria-label": "มุมมองนักวิเคราะห์ Trinity" },
    el("span", { class: "tri", "aria-hidden": "true" }),
    el("div", { class: "top" },
      el("span", { class: "rt" }, v.rating === "NA" ? "ไม่ได้ให้คำแนะนำ" : `คำแนะนำ: ${v.rating}`),
      el("span", { class: "dt" }, `บทวิเคราะห์ ${v.dateThai} หน้า ${v.page}`)),
    track,
    v.upside ? el("p", { class: "up" }, "ห่างจากราคาปิด ", el("b", {}, v.upside), v.method ? ` ประเมินด้วยวิธี ${v.method}` : null)
      : el("p", { class: "up" }, `ราคาปิด ณ วันที่บทวิเคราะห์ ${v.closeAtReport} บาท`, v.rating === "NA" ? " บทนี้เป็นความเห็นสั้น ไม่ได้ให้ราคาเป้าหมาย" : null),
    v.consensus ? el("p", { class: "cons" }, `ค่ากลางราคาเป้าหมายของนักวิเคราะห์ในตลาด${v.consensusLabel ? ` (${v.consensusLabel})` : ""} ${v.consensus} บาท`) : null,
    // the report's own reasons and risks, word for word from the same page (poc/data/analyst_view.json reasonIds)
    Array.isArray(v.reasons) && v.reasons.length
      ? el("details", { class: "why" },
        el("summary", {}, "ทำไมนักวิเคราะห์มองแบบนี้ เหตุผลและความเสี่ยง"),
        el("ul", {}, v.reasons.map(r => el("li", {}, r.text))),
        el("p", { class: "src" }, `ยกมาจากบทวิเคราะห์ ${v.dateThai} หน้า ${v.page}`))
      : null,
    el("p", { class: "note" }, "เป็นความเห็นของนักวิเคราะห์ Trinity ณ วันที่ออกบท ไม่ใช่คำแนะนำของหุ้นใกล้ตัว ราคาหุ้นวันนี้อาจต่างไปแล้ว และนักวิเคราะห์อาจเปลี่ยนมุมมองได้ ไม่ใช่คำแนะนำส่วนบุคคล การลงทุนมีความเสี่ยง"),
    el("div", { class: "links related-links" }, extLink(v.url, `เปิดบทวิเคราะห์ฉบับเต็ม (PDF หน้า ${v.page})`),
      askLink(ticker.toLowerCase(), `ราคาเป้าหมายของ ${ticker} เท่าไร`, "ถาม AI เรื่องนี้")));
}

// ---------- ข่าวแจ้งตลาดฯ ล่าสุด: แหล่งข้อมูลที่อัปเดตเอง (/api/news) ----------
const NEWS_SOURCE_URL = "https://www.cpall.co.th/investor/news-publications/set-annoucements/";

function newsBox() {
  const box = el("section", { class: "box news", id: "live-news", "aria-label": "ข่าวแจ้งตลาดหลักทรัพย์ล่าสุดของ CPALL" },
    el("h3", {}, "ข่าวแจ้งตลาดหลักทรัพย์ล่าสุดของ CPALL"),
    el("p", { class: "src-label" }, "หัวข้อข่าวและลิงก์ต้นฉบับจากเว็บไซต์นักลงทุนสัมพันธ์ของ CP ALL"),
    el("p", { class: "note" }, "กำลังโหลดข่าวล่าสุด…"));
  fillNews(box);
  return box;
}

async function fillNews(box) {
  let result;
  try { result = await getJSON("/api/news"); } catch (_) { result = { ok: false, body: null }; }
  const body = result.body || {};
  const list = Array.isArray(body.items) ? body.items.slice(0, 5) : [];
  const fallback = el("p", { class: "note" }, "ตอนนี้ดึงข่าวไม่ได้ ดูข่าวทั้งหมดได้ที่ ",
    el("a", { href: NEWS_SOURCE_URL, target: "_blank", rel: "noopener" }, "เว็บไซต์ CP ALL"));
  if (!result.ok || !list.length) { box.replaceChildren(box.firstChild, box.children[1], fallback); return; }
  const month = posted => {
    const [y, m] = String(posted || "").split("-").map(Number);
    return y && m ? new Date(y, m - 1, 1).toLocaleDateString("th-TH", { month: "short", year: "numeric" }) : "";
  };
  const fetched = body.fetchedAt ? new Date(body.fetchedAt).toLocaleString("th-TH", { dateStyle: "medium", timeStyle: "short" }) : "";
  box.replaceChildren(box.firstChild, box.children[1],
    el("ul", { class: "news-list" }, list.map(item => el("li", {},
      el("a", { href: item.url, target: "_blank", rel: "noopener" }, item.title),
      month(item.posted) ? el("span", { class: "news-date" }, month(item.posted)) : null))),
    el("p", { class: "note" }, `ดึงล่าสุด ${fetched}${body.stale ? " (ใช้รายการเดิมเพราะดึงรอบใหม่ไม่สำเร็จ)" : ""}`),
    el("div", { class: "note related-links" },
      el("a", { href: NEWS_SOURCE_URL, target: "_blank", rel: "noopener" }, "ดูข่าวทั้งหมดที่ CP ALL"),
      askLink("cpall", "CPALL มีข่าวอะไรล่าสุด", "ถาม AI เรื่องข่าวล่าสุด")));
}

// ---------- ฝึกคิด / Think & Compare ----------
const FIELDS = [
  ["conclusion", "ข้อสรุปของคุณ", "เช่น กำไรโตเร็วกว่ายอดขายเพราะ…"],
  ["evidence", "หลักฐานที่ใช้", "ตัวเลขหรือข้อความจากข้อมูลด้านบน"],
  ["risk", "ความเสี่ยงที่ต้องระวัง", "อะไรที่อาจทำให้ข้อสรุปนี้ไม่จริง"],
];
const REVIEW_LABEL = "ทีมสรุปจากบทวิเคราะห์ Trinity ยังไม่ผ่านการตรวจของนักวิเคราะห์";
const RUBRIC_NOTE = "คุณเช็กเอง ระบบไม่ได้ให้คะแนน และไม่ได้วัดว่าคุณเห็นด้วยกับนักวิเคราะห์หรือไม่";

function loadPractice(id) {
  const plain = v => v !== null && typeof v === "object" && !Array.isArray(v);
  const fresh = { first: {}, revised: null, rubric: {}, stage: "answer" };
  try {
    const saved = JSON.parse(sessionStorage.getItem(`hkt-practice-${id}`));
    if (plain(saved) && ["answer", "compare", "done"].includes(saved.stage) && plain(saved.first)
        && plain(saved.rubric) && (saved.revised === null || plain(saved.revised))) return saved;
  } catch (_) { /* start fresh */ }
  return fresh;
}

function markSeen(mode) {
  if (sessionStorage.getItem("hkt-seen-exercise")) return;
  sessionStorage.setItem("hkt-seen-exercise", "1");
  track("exercise_seen", { id: FIRST_EXERCISE, mode });
}

function savePractice(id, state) {
  sessionStorage.setItem(`hkt-practice-${id}`, JSON.stringify(state));
}

// ---------- พื้นที่ของฉัน: เก็บไว้ใน localStorage ของเบราว์เซอร์นี้เท่านั้น ไม่ส่งขึ้นเซิร์ฟเวอร์ ----------
function readStore(key, fallback, valid) {
  try {
    const v = JSON.parse(localStorage.getItem(key));
    return valid(v) ? v : fallback;
  } catch (_) { return fallback; }
}
const isPlain = v => v !== null && typeof v === "object" && !Array.isArray(v);
function readWatch() { return readStore("hkt-watch", [], v => Array.isArray(v)).filter(x => typeof x === "string"); }
function readJournal() {
  const all = readStore("hkt-journal", {}, isPlain);
  return Object.fromEntries(Object.entries(all).filter(([, e]) => isPlain(e) && isPlain(e.answer) && typeof e.title === "string"));
}
function saveJournal(id, title, answer) {
  const all = readJournal();
  const clip = v => (typeof v === "string" ? v.slice(0, 600) : "");
  all[id] = { title, savedAt: new Date().toISOString(),
    answer: Object.fromEntries(FIELDS.map(([k]) => [k, clip(answer && answer[k])])) };
  localStorage.setItem("hkt-journal", JSON.stringify(all));
}

async function evolutionPage() {
  page("กำลังโหลด…", null);
  const result = await getJSON("/api/evolution");
  if (!result.ok) { page("Research Evolution", null, el("p", { class: "panel" }, errorText(result, "ยังโหลดไม่ได้"))); return; }
  const d = result.body;
  const side = (s, info) => s
    ? el("div", { class: "box" }, el("p", { class: "src-label" }, info.label), el("p", {}, s.text, " ",
        citeLink({ url: s.url, page: s.page, title: "บทวิเคราะห์ Trinity" })))
    : el("div", { class: "box" }, el("p", { class: "src-label" }, info.label), el("p", { class: "note" }, "— ไม่ได้กล่าวถึงในฉบับนี้ —"));
  page(d.title, "เทียบบทวิเคราะห์ฉบับเก่ากับฉบับใหม่ ให้เห็นว่าอะไรเปลี่ยน พร้อมเลขหน้าของทั้งสองฉบับ (ดูคำแนะนำและราคาเป้าหมายล่าสุดได้ที่การ์ด CPALL)",
    el("p", { class: "badge warn" }, d.review),
    ...d.rows.map(r => el("div", { class: "panel" }, el("h2", { style: "margin-top:0" }, r.topic),
      el("div", { class: "compare" }, side(r.before, d.before), side(r.after, d.after)),
      el("p", {}, el("strong", {}, "อะไรเปลี่ยน: "), r.change))),
    noteReview("cpall"),
    el("div", { class: "actions" }, el("a", { class: "button", href: "#/practice/cpall-2026-forecast" }, "ฝึกคิด: ผลจริงกับประมาณการ"),
      el("a", { class: "button secondary", href: "#/card/cpall" }, "กลับไปการ์ด CPALL")));
}

async function workspacePage() {
  const pilotAvailable = typeof p2Config === "function" && !!(await p2Config());
  const memberAvailable = typeof memberConfig === "function" && !!(await memberConfig());
  const area = el("div", {});
  const ups = (await getJSON("/api/updates")).body;
  const updates = Array.isArray(ups) ? ups : [];
  const noteExtra = new Set(); // companies the reader picked to write about on this page
  const render = () => {
    const watch = readWatch(), journal = readJournal(), notes = readNotes();
    const noteIds = COMPANY_LIST.map(o => o.id).filter(id => watch.includes(id) || notes[id] || noteExtra.has(id));
    const noteOthers = COMPANY_LIST.filter(o => !noteIds.includes(o.id));
    const entries = Object.entries(journal).sort((a, b) => String(b[1].savedAt).localeCompare(String(a[1].savedAt)));
    const conts = continueItems();
    const empty = !watch.length && !entries.length && !conts.length && !noteIds.length;
    area.replaceChildren(...[
      empty ? el("section", { class: "ws-empty" },
        el("h2", {}, "เริ่มจากอย่างใดอย่างหนึ่งก็ได้"),
        el("p", { class: "note" }, "หุ้นที่คุณติดตามและบันทึกการฝึกคิดจะมาอยู่ที่นี่"),
        el("div", { class: "tool-row" },
          el("a", { href: "#/" }, el("span", { class: "mini-ic" }, svgIcon("bookmark")), el("span", {}, "ติดตามแบรนด์ที่คุณใช้", el("small", {}, "กดติดตามที่หน้าบริษัท")), svgIcon("arrow")),
          el("a", { href: "#/practice/cpall-1q26-profit" }, el("span", { class: "mini-ic" }, svgIcon("bulb")), el("span", {}, "ลองฝึกคิด 3 นาที", el("small", {}, "คำตอบบันทึกไว้ทบทวนได้")), svgIcon("arrow")),
          el("a", { href: "#/learn" }, el("span", { class: "mini-ic" }, svgIcon("doc")), el("span", {}, "อ่านบทเรียนสั้น", el("small", {}, "ไม่ถึง 2 นาทีต่อบท")), svgIcon("arrow")))) : null,
      conts.length ? el("section", { class: "ws-resume" }, el("h2", {}, "ทำต่อจากครั้งก่อน"),
        el("div", { class: "cont-list" }, conts.map(continueCard))) : null,
      watch.length ? el("section", { class: "ws-watch" }, el("h2", {}, "หุ้นที่ติดตาม"),
        el("div", { class: "watch-grid" }, watch.map(id => {
          const o = COMPANY_LIST.find(x => x.id === id);
          const news = updates.find(u => u.companyId === id);
          return el("div", { class: "wcard" },
            el("a", { class: "wmain", href: `#/card/${encodeURIComponent(id)}` }, o ? logoPlate(o.id, o.brand, "av") : null,
              el("span", {}, o ? o.brand : id.toUpperCase(), el("small", {}, o ? `${o.short} (${o.ticker})` : ""))),
            news ? el("a", { class: "wnews", href: news.url }, el("span", { class: "badge" }, "อัปเดต"), " ", news.title) : el("p", { class: "note" }, "ยังไม่มีอัปเดตใหม่"),
            el("button", { type: "button", class: "link", onclick: () => {
              localStorage.setItem("hkt-watch", JSON.stringify(readWatch().filter(x => x !== id))); render();
            } }, "เลิกติดตาม"));
        }))) : null,
      memberAvailable ? el("section", { class: "panel" },
        el("h2", {}, "จัดการพื้นที่ของฉัน"),
        el("div", { class: "tool-row" },
          el("a", { href: "#/member" }, el("span", {}, "สมาชิกและซิงก์ข้อมูล", el("small", {}, "บันทึกและเรียกคืนข้อมูลข้ามเครื่อง"))),
          el("a", { href: "#/member/portfolio" }, el("span", {}, "พอร์ตจำลอง", el("small", {}, "บันทึกหุ้นที่อยากทดลองติดตาม"))),
          el("a", { href: "#/member/votes" }, el("span", {}, "โหวตหุ้น", el("small", {}, "เลือกหุ้นที่อยากให้เพิ่ม"))))) : null,
      pilotAvailable ? el("section", { class: "panel" },
        el("h2", {}, "ทดลองจัดการพื้นที่ของฉัน"),
        el("p", { class: "note" }, "ข้อมูลทดสอบใน Staging ยังไม่เชื่อมบัญชีหรือพอร์ตจริงของ Trinity"),
        el("div", { class: "tool-row" },
          el("a", { href: "#/demo/account" }, el("span", {}, "สมาชิกและซิงก์ข้อมูล", el("small", {}, "ทดลองบันทึกและดึงข้อมูลข้ามเครื่อง"))),
          el("a", { href: "#/demo/alerts" }, el("span", {}, "ตั้งค่าการแจ้งเตือน", el("small", {}, "ทดลองเลือกช่องทางและความยินยอม"))),
          el("a", { href: "#/demo/portfolio" }, el("span", {}, "พอร์ตและบันทึก", el("small", {}, "ทดลองบันทึกพอร์ตจำลอง"))),
          el("a", { href: "#/demo/program" }, el("span", {}, "Start Small และชวนเพื่อน", el("small", {}, "ทดลองดูความพร้อมและโค้ดชวนเพื่อน"))),
          el("a", { href: "#/demo/levels" }, el("span", {}, "เนื้อหาตามระดับ", el("small", {}, "ทดลองสลับระดับลูกค้า"))),
          el("a", { href: "#/demo/stocks" }, el("span", {}, "โหวตหุ้นที่อยากให้เพิ่ม", el("small", {}, "บันทึกโหวตในฐานข้อมูลทดสอบ"))))) : null,
      el("section", { class: "ws-notes" }, el("h2", {}, "บันทึกความคิดเกี่ยวกับหุ้น"),
        el("p", { class: "note" }, noteIds.length
          ? "คุณคิดอย่างไรกับแต่ละหุ้น และอะไรจะทำให้เปลี่ยนใจ แก้ได้ตลอด บันทึกให้เอง"
          : "เลือกบริษัทด้านล่างเพื่อจดว่าคุณคิดอย่างไร และอะไรจะทำให้เปลี่ยนใจ ระบบจะบันทึกให้ในเบราว์เซอร์นี้"),
        noteIds.length ? el("div", { class: "hypo-grid" }, noteIds.map(id => {
          const o = companyOf(id);
          return el("div", { class: "hypo-card" },
            el("a", { class: "wmain", href: `#/card/${encodeURIComponent(id)}` }, logoPlate(o.id, o.brand, "av"),
              el("span", {}, o.brand, el("small", {}, `${o.short} (${o.ticker})`))),
            noteBox(id, `สมมติฐานเรื่อง ${o.brand}`),
            id === "cpall" ? el("a", { class: "ctx-go", href: "#/evolution" }, "ทบทวนกับบทวิเคราะห์ที่เปลี่ยนไป", svgIcon("arrow")) : null);
        })) : null,
        noteOthers.length ? el("label", { class: "hypo-add" }, noteIds.length ? "เพิ่มบันทึกบริษัทอื่น " : "เลือกบริษัทเพื่อเริ่มจด ",
          el("select", { onchange: e => { if (e.target.value) { noteExtra.add(e.target.value); render();
            requestAnimationFrame(() => document.getElementById(`note-${e.target.value}`)?.focus()); } } },
            el("option", { value: "" }, "เลือกบริษัท"), noteOthers.map(o => el("option", { value: o.id }, `${o.brand} (${o.ticker})`)))) : null,
        el("p", { class: "note" }, "เก็บในเบราว์เซอร์นี้เท่านั้น ไม่ส่งไปที่ไหน")),
      entries.length ? el("section", {}, el("details", { class: "more journal" },
        el("summary", {}, `บันทึกจากการฝึกคิด (${entries.length})`),
        entries.map(([id, e]) => el("div", { class: "box" },
          el("h3", {}, e.title),
          el("p", { class: "src-label" }, `บันทึกเมื่อ ${new Date(e.savedAt).toLocaleString("th-TH", { dateStyle: "medium", timeStyle: "short" })}`),
          answerList(e.answer),
          el("div", { class: "actions" },
            el("a", { class: "button secondary", href: `#/practice/${encodeURIComponent(id)}` }, "ทำโจทย์นี้อีกครั้ง"),
            el("button", { type: "button", class: "link", onclick: () => {
              const all = readJournal(); delete all[id];
              localStorage.setItem("hkt-journal", JSON.stringify(all)); render();
            } }, "ลบบันทึกนี้")))))) : null,
      typeof readProfile !== "undefined" ? el("section", { class: "ws-profile" },
        el("p", {}, readProfile().done ? profileSummary(readProfile()) : "เลือกระดับความรู้และเป้าหมายเพื่อดูเนื้อหาที่เหมาะกับคุณ"),
        el("div", { class: "related-links" },
          el("a", { href: "#/onboarding" }, readProfile().done ? "แก้คำตอบ" : "เลือกระดับและเป้าหมาย"),
          localStorage.getItem("hkt-profile") ? el("button", { type: "button", class: "link", onclick: () => {
            localStorage.removeItem("hkt-profile"); render(); } }, "ลบคำตอบ") : null)) : null,
      el("h2", {}, "เครื่องมือและบริการ"),
      el("div", { class: "tool-row" },
        el("a", { href: "#/budget" }, el("span", { class: "mini-ic" }, "฿"), el("span", {}, "คำนวณงบซื้อหุ้นแรก", el("small", {}, "ใส่ราคาเอง เห็นค่าธรรมเนียม")), svgIcon("arrow")),
        el("a", { href: "#/start" }, el("span", { class: "mini-ic tri" }, el("i")), el("span", {}, "ดูขั้นตอนเปิดบัญชี", el("small", {}, "ขั้นตอนและช่องทางติดต่อ")), svgIcon("arrow")),
        el("a", { href: "#/services" }, el("span", { class: "mini-ic" }, "T"), el("span", {}, "บริการ Trinity", el("small", {}, "บริการที่เกี่ยวกับสิ่งที่เรียน")), svgIcon("arrow")),
        el("a", { href: "#/line" }, el("span", { class: "mini-ic" }, svgIcon("chat")), el("span", {}, "ถามผ่าน LINE", el("small", {}, "ใช้ระบบตอบเดียวกับเว็บ")), svgIcon("arrow"))),
      el("p", { class: "note ws-foot" }, "ข้อมูลในหน้านี้เก็บไว้ในเบราว์เซอร์นี้เท่านั้น ไม่ส่งขึ้นเซิร์ฟเวอร์ ถ้าล้างข้อมูลเบราว์เซอร์หรือเปลี่ยนเครื่องจะหายไป ",
        el("button", { type: "button", class: "link", onclick: () => {
          ["hkt-watch", "hkt-journal", NOTES_KEY, "hkt-flash", "hkt-lessons", "hkt-profile", "hkt-last-sec", "hkt-last-lesson", "hkt-next-lesson", LAST_CO, ...(typeof DEMO_KEYS !== "undefined" ? DEMO_KEYS : [])].forEach(k => localStorage.removeItem(k)); render();
        } }, "ลบข้อมูลทั้งหมดในเครื่องนี้")),
      el("nav", { class: "note related-links", "aria-label": "เกี่ยวกับต้นแบบ" },
        el("a", { href: "#/status" }, "อะไรใช้ได้จริง"), el("a", { href: "#/vision" }, "ฟีเจอร์ทั้งหมด"),
        el("a", { href: "#/mcp" }, "MCP"), el("a", { href: "#/stats" }, "สถิติการใช้งาน"))].filter(Boolean));
  };
  page("พื้นที่ของฉัน", "หุ้นที่ติดตาม สิ่งที่ทำค้างไว้ และบันทึกการฝึกคิด", area);
  render();
}

function onceTrack(id, name) {
  const key = `hkt-${name}-${id}`;
  if (sessionStorage.getItem(key)) return;
  sessionStorage.setItem(key, "1");
  track(name, { id, mode: "deep" });
}

function answerList(answer) {
  return el("dl", { class: "answer-list" }, FIELDS.flatMap(([key, label]) => [
    el("dt", {}, label), el("dd", {}, (answer && answer[key]) || "— ยังไม่ได้ตอบ —")]));
}

// แถบความคืบหน้าและตัวบอกขั้นตอน (ใช้ซ้ำในหน้าฝึกหัดทุกหน้า)
function progressBar(done, total, label) {
  const pct = total ? Math.round(done * 100 / total) : 0;
  return el("div", { class: "progress", role: "progressbar", "aria-valuemin": "0", "aria-valuemax": String(total),
    "aria-valuenow": String(done), "aria-label": label },
    el("span", { class: "progress-text" }, `${label} ${done}/${total}`),
    el("span", { class: "progress-track" }, el("span", { class: "progress-fill", style: `width:${pct}%` })));
}
// content made for the reader's level comes first; the rest follows, nearest level first (SiT feedback 14 Dec)
const LEVEL_ORDER = ["new", "some", "follow"];
const LEVEL_NAME = { new: "เริ่มจากศูนย์", some: "พอรู้พื้นฐาน", follow: "อ่านงบเองได้" };
function byLevel(list, stage) {
  const at = LEVEL_ORDER.indexOf(stage);
  const gap = x => (x.level ? Math.abs(LEVEL_ORDER.indexOf(x.level) - at) : 9);
  return list.map((x, i) => [x, i]).sort((a, b) => gap(a[0]) - gap(b[0]) || a[1] - b[1]).map(([x]) => x);
}

async function practiceList() {
  page("กำลังโหลดโจทย์…", null);
  const stage = typeof profileStage !== "undefined" ? profileStage() : "new";
  const list = byLevel((await getJSON("/api/exercises")).body || [], stage);
  markSeen("deep");
  const done = id => (loadPractice(id).stage === "done");
  const brands = { cpall: "7-Eleven", advanc: "AIS", bjc: "Big C", osp: "M-150", mint: "Swensen's" };
  page("ฝึกคิดจากตัวเลขจริง", "เลือกโจทย์จากทั้ง 5 บริษัท ลองตอบด้วยตัวเอง แล้วเทียบกับเหตุผลจากบทวิเคราะห์จริง",
    progressBar(list.filter(ex => done(ex.id)).length, list.length, "ทำแล้ว"),
    el("div", { class: "ex-grid" }, list.map(ex => {
      const cid = ex.companyId || "cpall";
      return el("a", { class: "ex" + (done(ex.id) ? " is-done" : ""), href: `#/practice/${ex.id}` },
        el("span", { class: "ex-top" }, logoPlate(cid, brands[cid] || cid.toUpperCase(), "av"), el("span", {}, cid.toUpperCase()),
          el("span", { class: "ex-state" }, done(ex.id) ? "ทำแล้ว ✓" : "ราว 3 นาที")),
        ex.level ? el("span", { class: "ex-level" + (ex.level === stage ? " fit" : "") },
          ex.level === stage ? `ระดับ ${LEVEL_NAME[ex.level]} (ระดับของคุณ)` : `ระดับ ${LEVEL_NAME[ex.level]}`) : null,
        el("strong", {}, ex.title), el("span", { class: "ex-q" }, ex.question),
        el("span", { class: "ex-go" }, done(ex.id) ? "ดูคำตอบของฉัน" : "เริ่มคิด", svgIcon("arrow")));
    })),
    el("div", { class: "ctx" }, svgIcon("chat"), el("span", {}, "ครบทั้ง 5 บริษัทแล้ว (CPALL, ADVANC, BJC, OSP, MINT) อยากเจาะลึกเพิ่มลองถาม AI จากรายงานได้"),
      el("a", { class: "ctx-go", href: "#/" }, "เลือกแบรนด์", svgIcon("arrow"))));
}

// Optional self-check before and after an exercise. Feedback per question, no score shown; the anonymous score event is unchanged.
function checkPanel(ex, phase, onDone) {
  const picked = {};
  const out = el("div", { "aria-live": "polite" });
  const form = el("form", { class: "check-form", onsubmit: e => {
    e.preventDefault();
    const score = ex.check.reduce((n, q, i) => n + (picked[i] === q.answer ? 1 : 0), 0);
    track("assessment_submit", { phase, id: ex.id, score, total: ex.check.length });
    out.replaceChildren(...ex.check.map((q, i) => el("p", { class: picked[i] === q.answer ? "ok" : "no" },
        el("strong", {}, `ข้อ ${i + 1} ${picked[i] === q.answer ? "ตรงกับคำอธิบาย" : "ลองอ่านคำอธิบายนี้"}: `), q.explanation)),
      el("div", { class: "actions" }, el("button", { type: "button", onclick: () => onDone({ score, total: ex.check.length }) },
        phase === "pre" ? "เริ่มตอบโจทย์" : "ไปต่อ")));
    form.querySelector("button[type=submit]").disabled = true;
  } },
    el("p", { class: "note" }, "ไม่ใช่การสอบ ไม่มีคะแนนให้ดู ระบบนับแบบไม่ระบุตัวตนเพื่อดูว่าโจทย์ช่วยให้เข้าใจขึ้นไหม"),
    ex.check.map((q, i) => el("fieldset", {}, el("legend", {}, `${i + 1}. ${q.question}`),
      q.options.map((o, j) => el("label", {}, el("input", { type: "radio", name: `${phase}-${i}`, required: true,
        onchange: () => { picked[i] = j; } }), ` ${o}`)))),
    el("div", { class: "actions" }, el("button", { type: "submit", class: "secondary" }, "ดูคำอธิบาย")),
    out);
  return form;
}

// A thin line instead of a numbered stepper: where you are, without making it feel like an exam (UXC-06)
function flowLine(at) {
  const labels = ["ตอบเอง", "เทียบกับนักวิเคราะห์", "ทบทวนและบันทึก"];
  return el("div", { class: "flow", role: "group", "aria-label": `ขั้นตอนที่ ${at + 1} จาก ${labels.length}: ${labels[at]}` },
    el("span", { class: "flow-bar" }, el("span", { style: `width:${Math.round((at + 1) / labels.length * 100)}%` })),
    el("span", { class: "flow-lbl" }, labels.map((t, i) => el("span", { class: i === at ? "on" : i < at ? "done" : "" }, t))));
}

// A fact that lists quarters ("1Q25 / 2Q25 ..." with "a / b / ...") becomes a small bar chart, drawn from that same text (no new numbers)
// Actual vs forecast as two bars, drawn only from the exercise's cited fact (no new numbers)
function forecastCompare(box) {
  getJSON("/api/exercise?id=cpall-2026-forecast").then(r => {
    const f = r.ok && r.body && (r.body.facts || []).find(x => /ในตารางหน้า 2/.test(x.label));
    const m = f && String(f.value).match(/([\d,]+)\s*→\s*([\d,]+)\s*ล้านบาท\s*\(([^)]+)\)/);
    if (!m) return;
    const a = num(m[1]), b = num(m[2]), top = Math.max(a, b);
    const col = (v, text, cls, label, sub) => el("div", { class: `fc-col ${cls}` },
      el("span", { class: "fc-v" }, text), el("div", { class: "fc-bar", style: `height:${(v / top * 8).toFixed(2)}rem` }),
      el("span", { class: "fc-l" }, label), el("small", {}, sub));
    box.replaceChildren(el("figure", { class: "fcmp", role: "img", "aria-label": `กำไรสุทธิ ปี 2568 ผลจริง ${m[1]} ล้านบาท เทียบประมาณการปี 2569 ${m[2]} ล้านบาท ${m[3]}` },
      el("figcaption", {}, el("b", {}, "เปรียบเทียบกำไรสุทธิจริงกับประมาณการ"), el("span", {}, "หน่วยล้านบาท แกนเริ่มที่ศูนย์")),
      el("div", { class: "fc-plot" },
        col(a, m[1], "act", "ปี 2568", "ผลจริง"),
        el("span", { class: "fc-delta" }, m[3]),
        col(b, m[2], "fore", "ปี 2569", "ประมาณการ")),
      el("p", { class: "fine" }, "แท่งทึบคือผลที่เกิดขึ้นแล้ว แท่งลายคือการคาดการณ์ของนักวิเคราะห์ Trinity อาจเปลี่ยนได้ ",
        el("a", { class: "pg", href: f.url, target: "_blank", rel: "noopener" }, `บทวิเคราะห์ Trinity หน้า ${f.page}`)),
      el("p", { class: "fine" }, el("a", { href: "#/practice/cpall-2026-forecast" }, "ลองตอบว่าผลจริงต่างจากประมาณการอย่างไร"))));
  });
}

function trendChart(fact) {
  const labels = (fact.label.match(/\dQ\d{2}/g) || []);
  const nums = fact.value.split("/").map(v => parseFloat(v.replace(/[^\d.\-−]/g, "").replace("−", "-")));
  if (labels.length < 3 || labels.length !== nums.length || nums.some(Number.isNaN)) return null;
  const pct = /%/.test(fact.value);
  const unit = pct ? "%" : (fact.value.match(/ล้านบาท/) ? " ล้านบาท" : "");
  const max = Math.max(...nums.map(Math.abs)), hasNeg = nums.some(n => n < 0);
  const title = fact.label.replace(/\s*\d Q.*$/, "").replace(/\s*\dQ\d{2}.*$/, "").trim();
  const bar = (n, i) => {
    const h = Math.max(4, Math.round(Math.abs(n) / max * 100));
    return el("div", { class: "tc-col" },
      el("span", { class: "tc-val" + (n < 0 ? " neg" : "") }, `${n > 0 && pct ? "+" : ""}${n.toLocaleString("th-TH")}${pct ? "%" : ""}`),
      el("div", { class: "tc-plot" + (hasNeg ? " div" : "") }, (() => {
        const b = el("span", { class: "tc-bar" + (n < 0 ? " neg" : "") + (i === nums.length - 1 ? " last" : ""), style: `height:${h}%` });
        return hasNeg ? [el("div", { class: "half up" }, n >= 0 ? b : null), el("div", { class: "half dn" }, n < 0 ? b : null)] : b;
      })()),
      el("span", { class: "tc-lbl" }, labels[i]));
  };
  return el("figure", { class: "trend", role: "img", "aria-label": `${title}: ${labels.map((l, i) => `${l} ${nums[i]}${unit}`).join(", ")}` },
    el("figcaption", {}, title || "แนวโน้มรายไตรมาส"),
    el("div", { class: "tc" }, nums.map(bar)),
    el("p", { class: "fine" }, "ตัวเลขเดียวกับข้อมูลด้านล่าง วาดเป็นแท่งเพื่อให้เห็นแนวโน้ม ",
      el("a", { class: "pg", href: fact.url, target: "_blank", rel: "noopener" }, `บทวิเคราะห์ Trinity หน้า ${fact.page}`)));
}

async function practicePage(id) {
  page("กำลังโหลดโจทย์…", null);
  // the glossary rides with the company card: practice facts get the same ⓘ as the company page (QA 14 Dec)
  const [result, glossary] = await Promise.all([getJSON(`/api/exercise?id=${encodeURIComponent(id)}`), getJSON("/api/card?company=cpall")]);
  glossaryReset(glossary.ok && glossary.body && glossary.body.glossary && glossary.body.glossary.terms);
  if (!result.ok) {
    page("ไม่พบโจทย์นี้", "ลิงก์อาจผิดหรือโจทย์ถูกนำออกแล้ว", nextButton("#/card/cpall", "กลับไปที่การ์ด CPALL"));
    return;
  }
  const ex = result.body;
  markSeen("deep");
  const state = loadPractice(id);
  state.title = ex.title;
  // a beginner starts by tapping choices; writing comes later and stays one tap away (user test, 14 Dec)
  const level = typeof profileStage !== "undefined" ? profileStage() : "new";
  if (!state.mode) state.mode = ex.starter && level === "new" ? "easy" : "write";
  const pointOf = i => ex.analyst[i];
  const facts = el("section", { class: "situ" },
    el("p", { class: "k" }, logoPlate(ex.companyId, companyOf(ex.companyId).brand, "av"), "สถานการณ์จริงจากบทวิเคราะห์ Trinity"),
    el("p", { class: "situ-q" }, ex.question),
    ex.facts.map(trendChart).find(Boolean),
    el("ul", { class: "facts" }, ex.facts.map(f => el("li", {}, el("span", {}, withTerms(f.label)), el("b", {}, withTerms(f.value)), " ",
      el("a", { class: "pg", href: f.url, target: "_blank", rel: "noopener" }, `หน้า ${f.page}`)))));
  const area = el("div", { "aria-live": "polite" });

  // One main answer first; evidence (tap the facts you used) and risk open once there is a conclusion
  function form(initial, onDraft, onSubmit, submitLabel) {
    const boxes = Object.fromEntries(FIELDS.map(([key, , hint]) => {
      const box = el("textarea", { id: `p-${key}`, rows: key === "conclusion" ? "3" : "2", maxlength: "600", placeholder: hint });
      box.value = (initial && initial[key]) || "";
      return [key, box];
    }));
    const chips = ex.facts.map(f => {
      const line = `${f.label}: ${f.value}`;
      const chip = el("button", { type: "button", class: "chip", "aria-pressed": boxes.evidence.value.includes(line) ? "true" : "false", onclick: () => {
        const has = boxes.evidence.value.includes(line);
        boxes.evidence.value = has ? boxes.evidence.value.split("\n").filter(l => l !== line).join("\n")
          : [boxes.evidence.value.trim(), line].filter(Boolean).join("\n");
        chip.setAttribute("aria-pressed", has ? "false" : "true");
        boxes.evidence.dispatchEvent(new Event("input", { bubbles: true }));
      } }, f.label);
      return chip;
    });
    const deeper = el("div", { class: "deeper", hidden: !Object.values(boxes).some(b => b.value.trim()) },
      el("label", { for: "p-evidence" }, "2. หลักฐานที่ใช้"),
      el("p", { class: "hint" }, "แตะข้อมูลด้านบนที่คุณใช้คิด หรือพิมพ์เพิ่มเอง"), el("div", { class: "chips" }, chips), boxes.evidence,
      el("label", { for: "p-risk" }, "3. อะไรทำให้ข้อสรุปนี้ผิดได้"),
      el("p", { class: "hint" }, "นักวิเคราะห์ถามตัวเองข้อนี้เสมอ คิดสั้น ๆ ข้อเดียวก็พอ"), boxes.risk);
    const nudge = el("p", { class: "hint", hidden: !deeper.hidden }, "เขียนข้อสรุปสั้น ๆ ก่อน แล้วจะมีช่องหลักฐานและความเสี่ยงให้คิดต่อ");
    const warn = el("p", { class: "status", role: "status" });
    return el("form", { class: "think", oninput: () => {
      onceTrack(id, "exercise_start");
      if (boxes.conclusion.value.trim()) { deeper.hidden = false; nudge.hidden = true; }
      onDraft(Object.fromEntries(FIELDS.map(([key]) => [key, boxes[key].value])));
    }, onsubmit: e => {
      e.preventDefault();
      const v = Object.fromEntries(FIELDS.map(([key]) => [key, boxes[key].value.trim()]));
      if (!Object.values(v).some(Boolean) && !warn.textContent) {
        warn.textContent = "ลองตอบสั้น ๆ ก่อนจะได้เห็นว่าตัวเองมองข้ามอะไร (หรือกดอีกครั้งเพื่อดูเลย)";
        return;
      }
      onSubmit(v);
    } },
      el("label", { for: "p-conclusion", class: "main-q" }, "1. คุณคิดว่าเพราะอะไร"), boxes.conclusion, nudge, deeper,
      warn, el("div", { class: "actions" }, el("button", { type: "submit" }, submitLabel)),
      el("p", { class: "note" }, "ติดตรงไหน? ", el("a", { href: `#/ask/${ex.companyId}` }, "ถาม AI จากรายงาน"),
        " คำตอบเก็บไว้ในเบราว์เซอร์นี้เท่านั้น"));
  }

  // Tap-to-pick: reasons, then risks, then an optional short sentence. Choices come from the exercise file (no AI).
  function easyForm() {
    const st = ex.starter, picks = { reasons: new Set((state.picks || {}).reasons || []), risks: new Set((state.picks || {}).risks || []) };
    const savePicks = () => {
      state.picks = { reasons: [...picks.reasons].sort(), risks: [...picks.risks].sort(), sentence: sentence.value };
      savePractice(id, state);
    };
    const opts = (list, key) => el("div", { class: "pick-list" }, list.map((o, i) => {
      const box = el("input", { type: "checkbox", checked: picks[key].has(i), onchange: () => {
        if (box.checked) picks[key].add(i); else picks[key].delete(i);
        onceTrack(id, "exercise_start");
        riskPart.hidden = !picks.reasons.size; sentPart.hidden = !picks.reasons.size;
        savePicks();
      } });
      return el("label", { class: "pick" }, box, el("span", {}, o.text));
    }));
    const sentence = el("input", { type: "text", id: "p-sentence", maxlength: "200", oninput: savePicks, placeholder: "พิมพ์สั้น ๆ ด้วยคำของคุณเอง (ไม่บังคับ)" });
    sentence.value = (state.picks && state.picks.sentence) || "";
    const riskPart = el("fieldset", { class: "pick-step", hidden: !picks.reasons.size }, el("legend", {}, "2. " + st.riskPrompt), opts(st.risks, "risks"));
    const sentPart = el("div", { class: "pick-step", hidden: !picks.reasons.size },
      el("label", { for: "p-sentence" }, "3. เติมประโยคสั้น ๆ (ไม่บังคับ)"), el("p", { class: "stem" }, st.stem + " …"), sentence);
    const warn = el("p", { class: "status", role: "status" });
    return el("form", { class: "think easy", onsubmit: e => {
      e.preventDefault();
      if (!picks.reasons.size) { warn.textContent = "เลือกอย่างน้อย 1 ข้อตามที่คุณคิด แล้วดูคำอธิบายของนักวิเคราะห์"; return; }
      const said = sentence.value.trim();
      state.picks = { reasons: [...picks.reasons].sort(), risks: [...picks.risks].sort(), sentence: said };
      state.first = {
        conclusion: [said ? `${st.stem} ${said}` : null, ...state.picks.reasons.map(i => st.reasons[i].text)].filter(Boolean).join("\n"),
        evidence: "", risk: state.picks.risks.map(i => st.risks[i].text).join("\n") };
      state.stage = "compare";
      savePractice(id, state);
      track("exercise_compare", { id, mode: "deep" });
      render();
    } },
      el("p", { class: "easy-k" }, "เลือกเหตุผลที่คิดว่าเป็นไปได้ แล้วดูคำอธิบายของนักวิเคราะห์"),
      el("fieldset", { class: "pick-step" }, el("legend", {}, "1. " + st.reasonPrompt), opts(st.reasons, "reasons")),
      riskPart, sentPart, warn,
      el("div", { class: "actions" }, el("button", { type: "submit" }, "เทียบกับนักวิเคราะห์")));
  }

  // What the learner tapped, each checked against the analyst point it stands for (from the exercise file, no AI)
  function picksPanel() {
    if (!state.picks || !ex.starter) return null;
    const row = (o) => o.point === null || o.point === undefined
      ? el("li", { class: "no" }, el("b", {}, "ไม่ตรงกับบทวิเคราะห์: "), o.text, el("span", { class: "why" }, ` — ${o.why}`))
      : el("li", { class: "ok" }, el("b", {}, "ตรงกับบทวิเคราะห์: "), o.text, " ",
          citeLink({ url: pointOf(o.point).url, page: pointOf(o.point).page, title: "บทวิเคราะห์ Trinity" }));
    const missed = ex.analyst.map((a, i) => i).filter(i => ![...state.picks.reasons.map(r => ex.starter.reasons[r].point),
      ...state.picks.risks.map(r => ex.starter.risks[r].point)].includes(i));
    return el("div", { class: "panel picks" }, el("h2", {}, "สิ่งที่คุณเลือก เทียบกับบทวิเคราะห์"),
      el("ul", { class: "pick-res" }, [...state.picks.reasons.map(i => row(ex.starter.reasons[i])), ...state.picks.risks.map(i => row(ex.starter.risks[i]))]),
      missed.length ? el("div", {}, el("h3", {}, "ประเด็นที่คุณยังไม่ได้เลือก"),
        el("ul", { class: "items" }, missed.map(i => {
          const point = pointOf(i);
          return el("li", {}, point.point, " ", citeLink({ url: point.url, page: point.page, title: "บทวิเคราะห์ Trinity" }));
        }))) : el("p", { class: "note" }, "คุณเลือกครบทุกประเด็นที่นักวิเคราะห์ระบุ"));
  }

  // "ช่วยเช็กคำตอบ": AI compares the meaning of the learner's words with each Trinity point (POST /api/practice/check)
  function aiCheckBox(answer) {
    const key = JSON.stringify(answer);
    const out = el("div", { "aria-live": "polite" });
    const show = r => {
      const label = { yes: "ตรงแล้ว", partial: "ตรงบางส่วน", no: "ยังไม่ได้พูดถึง" };
      out.replaceChildren(el("p", { class: "ai-sum" }, r.summary),
        el("ul", { class: "ai-points" }, r.points.map(p => el("li", { class: `m-${p.match}` },
          el("span", { class: "badge" }, label[p.match]), " ", el("span", { class: "pt" }, p.point), " ",
          citeLink({ url: p.url, page: p.page, title: "บทวิเคราะห์ Trinity" }),
          p.note ? el("p", { class: "ai-note" }, p.note) : null))),
        el("p", { class: "note" }, r.note));
    };
    const btn = el("button", { type: "button", onclick: async () => {
      btn.disabled = true;
      out.replaceChildren(el("p", { class: "note" }, "กำลังเทียบกับบทวิเคราะห์… อาจใช้เวลา 5–15 วินาที"));
      let res;
      try { res = await postJSON("/api/practice/check", { id, answer, sessionId: session() }); } catch (_) { res = { ok: false, body: null }; }
      btn.disabled = false;
      if (res.body && res.body.status === "checked") {
        state.aiCheck = { key, result: res.body }; savePractice(id, state); show(res.body); btn.textContent = "เช็กอีกครั้ง";
      } else out.replaceChildren(el("p", { class: "status" }, errorText(res, "ตอนนี้ AI ช่วยเช็กไม่ได้ ลองเทียบเองกับเหตุผลด้านบนก่อนได้")));
    } }, "ให้ AI ช่วยเช็กคำตอบ");
    if (state.aiCheck && state.aiCheck.key === key) { show(state.aiCheck.result); btn.textContent = "เช็กอีกครั้ง"; }
    return el("section", { class: "panel ai-check" }, el("h2", {}, "คำตอบของฉันสอดคล้องกับบทวิเคราะห์ไหม"),
      el("p", { class: "note" }, "ใช้คำของคุณเองได้ ไม่ต้องใช้ศัพท์เทคนิค AI ดูที่ความหมาย แล้วบอกทีละข้อว่าตรงกับเหตุผลของนักวิเคราะห์แค่ไหน พร้อมเลขหน้า"),
      el("div", { class: "actions" }, btn), out);
  }

  function showAnswer() {
    const modes = ex.starter ? el("div", { class: "practice-modes", role: "group", "aria-label": "เลือกวิธีตอบ" },
      el("p", { class: "note" }, "ใช้เวลาประมาณ 3 นาที"),
      el("div", { class: "actions" }, [["easy", "แตะเลือกคำตอบ"], ["write", "เขียนเอง"]].map(([mode, label]) =>
        el("button", { type: "button", class: "secondary", "aria-pressed": String(state.mode === mode), onclick: () => {
          if (state.mode === mode) return;
          state.mode = mode; savePractice(id, state); render();
          area.querySelector('button[aria-pressed="true"]')?.focus({ preventScroll: true });
        } }, label)))) : null;
    const answerForm = state.mode === "easy" && ex.starter ? easyForm() : form(state.first, draft => {
      state.first = draft;
      savePractice(id, state);
    }, v => {
      onceTrack(id, "exercise_start");
      state.first = v;
      state.stage = "compare";
      savePractice(id, state);
      track("exercise_compare", { id, mode: "deep" });
      render();
    }, "เทียบกับนักวิเคราะห์");
    area.replaceChildren(...[modes, answerForm].filter(Boolean));
  }

  function showCompare() {
    const mine = state.revised || state.first;
    const rubric = el("details", { class: "more" }, el("summary", {}, "เช็กเองตามหลักนักวิเคราะห์ 4 ข้อ (ไม่บังคับ)"), el("fieldset", {}, el("legend", { class: "sr-only" }, "เช็กคำตอบของคุณเอง"),
      ex.rubric.map(r => {
        const box = el("input", { type: "checkbox", id: `r-${r.id}`, checked: !!state.rubric[r.id] });
        box.addEventListener("change", () => { state.rubric[r.id] = box.checked; savePractice(id, state); });
        return el("p", { class: "check" }, box, " ", el("label", { for: `r-${r.id}` }, el("strong", {}, r.label), ` — ${r.check}`));
      }),
      el("p", { class: "note" }, RUBRIC_NOTE)));
    const reviewNote = ex.review && ex.review.status === "analyst_approved" ? null
      : el("p", { class: "badge warn" }, REVIEW_LABEL);
    const edit = el("div", {});
    const done = state.stage === "done";
    function showEdit() {
      edit.replaceChildren(form(state.editDraft || mine, draft => {
        state.editDraft = draft;
        savePractice(id, state);
      }, v => {
        state.revised = v;
        delete state.editDraft;
        savePractice(id, state);
        track("exercise_revise", { id, mode: "deep" });
        onceTrack(id, "exercise_complete");
        render();
      }, "บันทึกคำตอบที่แก้"));
    }
    area.replaceChildren(
      el("div", { class: "compare" },
        el("div", { class: "panel" }, el("h2", {}, state.revised ? "คำตอบที่แก้แล้ว" : "คำตอบของคุณ"), answerList(mine),
          state.revised ? el("details", {}, el("summary", {}, "ดูคำตอบแรก"), answerList(state.first)) : null),
        el("div", { class: "panel" }, el("h2", {}, "เหตุผลจากบทวิเคราะห์ Trinity"), reviewNote,
          el("ul", { class: "items" }, ex.analyst.map(a => el("li", {},
            a.missed ? el("span", { class: "badge missed" }, "จุดที่คนมักมองข้าม") : null, " ", a.point, " ",
            citeLink({ url: a.url, page: a.page, title: "บทวิเคราะห์ Trinity" }),
            a.missed && typeof a.lesson === "string" && /^[a-z0-9-]+$/.test(a.lesson)
              ? [" ", el("a", { href: `#/learn/${a.lesson}` }, "บทเรียนสั้นเรื่องนี้")] : null))))),
      state.mode === "easy" && state.picks && !state.revised ? picksPanel() : el("section", { class: "practice-reflect" },
        el("h2", {}, "มีอะไรที่ฉันยังไม่ได้คิด"),
        ex.analyst.some(a => a.missed) ? el("ul", { class: "items" }, ex.analyst.filter(a => a.missed).map(a =>
          el("li", {}, a.point, " ", citeLink({ url: a.url, page: a.page, title: "บทวิเคราะห์ Trinity" })))) : null,
        aiCheckBox(mine)),
      rubric, edit,
      done
        ? el("div", { class: "panel" }, el("h2", {}, "ไปต่อ"),
            el("p", {}, readJournal()[id]
              ? el("span", {}, "บันทึกไว้แล้ว ", el("a", { href: "#/workspace" }, "ดูในพื้นที่ของฉัน"))
              : el("button", { type: "button", class: "secondary", onclick: () => { saveJournal(id, ex.title, mine); render(); } },
                  "บันทึกคำตอบไว้ทบทวน (เก็บในเครื่องนี้)")),
            el("div", { class: "actions" },
              el("a", { class: "button", href: `#/card/${ex.companyId}/num` }, `ดูตัวเลขจริงของ ${companyOf(ex.companyId).brand}`),
              ex.next.filter(n => n.url.startsWith("#/")).slice(0, 1).map(n => el("a", { class: "button secondary", href: n.url }, n.label))),
            Array.isArray(ex.check) && ex.check.length && !state.post
              ? el("details", { class: "more" }, el("summary", {}, "เช็กความเข้าใจอีกครั้ง 2 ข้อ (ไม่บังคับ)"),
                  checkPanel(ex, "post", r => { state.post = r; savePractice(id, state); render(); }))
              : null)
        : el("div", { class: "actions" },
            el("button", { type: "button", class: "secondary", onclick: () => {
              if (!edit.firstChild) showEdit();
              edit.querySelector("textarea").focus();
            } }, state.picks && !state.revised ? "ลองอธิบายด้วยคำของตัวเอง" : "แก้คำตอบ"),
            el("button", { type: "button", onclick: () => {
              state.stage = "done";
              delete state.editDraft;
              savePractice(id, state);
              onceTrack(id, "exercise_complete");
              render();
            } }, "เสร็จแล้ว")));
    if (!done && state.editDraft) showEdit();
  }

  const stepHolder = el("div", {});
  function render() {
    const hasCheck = Array.isArray(ex.check) && ex.check.length;
    const at = state.stage === "done" ? 2 : state.stage === "compare" ? 1 : 0;
    stepHolder.replaceChildren(flowLine(at));
    if (state.stage === "answer") {
      showAnswer();
      if (hasCheck && !state.pre) {
        area.prepend(el("details", { class: "more pre" }, el("summary", {}, "อยากทบทวนพื้นฐานก่อนไหม 2 ข้อ (ไม่บังคับ)"),
          checkPanel(ex, "pre", r => { state.pre = r; savePractice(id, state); render(); })));
      }
    } else showCompare();
  }

  page(ex.title, null, stepHolder, facts, area);
  render();
}

// Questions already asked in this tab, so "แล้วปีก่อนล่ะ" can be understood. Kept in sessionStorage only.
const ASK_HISTORY = "hkt-ask-history";
function askHistory() {
  try {
    const saved = JSON.parse(sessionStorage.getItem(ASK_HISTORY));
    return Array.isArray(saved) ? saved.filter(q => typeof q === "string" && q.length <= 500).slice(-3) : [];
  } catch (_) { return []; }
}

// The chat itself, used by the full ask page and by the sheet on a company page
// A beginner gets plain starter questions; anyone else gets the sharper ones. Only the first few suggestions change.
function examplesFor(co) {
  if (co.general) return co.examples;
  const stage = typeof profileStage !== "undefined" ? profileStage() : "new";
  if (stage !== "new") return co.examples;
  return [`${co.brand} หารายได้จากอะไรบ้าง`, `กำไรของ ${co.brand} มาจากไหน`, `ความเสี่ยงของ ${co.brand} คืออะไร`];
}
function chatBox(co) {
  const status = el("p", { class: "status", role: "status" });
  const context = el("p", { class: "note follow-up" });
  function showContext() {
    const last = askHistory().slice(-1)[0];
    context.replaceChildren(...(last ? [`คำถามก่อนหน้า “${last.length > 60 ? last.slice(0, 60) + "…" : last}” `,
      el("button", { type: "button", class: "link", onclick: () => { sessionStorage.removeItem(ASK_HISTORY); showContext(); box.focus(); } },
        "เริ่มเรื่องใหม่")] : []));
  }
  const output = el("div", { class: "chat", "aria-live": "polite" });
  const box = el("textarea", { id: "question", rows: "2", maxlength: "500", required: true,
    placeholder: co.general ? "พิมพ์คำถามของคุณ" : `ถามเรื่อง ${co.brand}`, "aria-label": "คำถามของคุณ" });
  const send = el("button", { type: "submit" }, "ส่งคำถาม");
  const examples = [...new Set([...examplesFor(co), ...(co.general ? [] : ["ความเสี่ยงสำคัญของบริษัทคืออะไร", "EPS ดูเพื่ออะไร ตีความอย่างไร"])])].map(question =>
    el("button", { type: "button", class: "chip", onclick: () => ask(question) }, question));
  // Enter sends, Shift+Enter makes a new line (skip while a Thai input method is composing).
  box.addEventListener("keydown", e => {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing && !send.disabled) {
      e.preventDefault();
      box.form.requestSubmit();
    }
  });
  async function ask(question) {
    if (send.disabled) return;
    box.value = question;
    send.disabled = true;
    examples.forEach(button => { button.disabled = true; });
    status.replaceChildren();
    output.append(el("div", { class: "msg me" }, question));
    const pending = el("div", { class: "msg ai pending" }, el("span", { class: "dots", "aria-hidden": "true" }, el("i"), el("i"), el("i")),
      el("span", { class: "sr-only" }, "กำลังค้นจากรายงาน"), el("span", { class: "note" }, " กำลังค้นจากรายงาน… อาจใช้เวลา 5–15 วินาที"));
    output.append(pending);
    pending.scrollIntoView({ block: "nearest", behavior: "smooth" });
    box.value = "";
    let result;
    try {
      result = await postJSON("/api/ask", { companyId: co.id, question, history: askHistory(), sessionId: session() });
    } catch (_) {
      result = { ok: false, body: null };
    }
    send.disabled = false;
    examples.forEach(button => { button.disabled = false; });
    status.replaceChildren();
    const body = result.body;
    if (body && body.status === "answered") {
      sessionStorage.setItem(ASK_HISTORY, JSON.stringify([...askHistory(), question].slice(-3)));
    }
    showContext();
    if (!body || !body.status || body.status === "invalid_request" && !body.message) {
      pending.replaceWith(el("div", { class: "msg ai error" }, errorText(result, "ระบบขัดข้อง กรุณาลองใหม่อีกครั้ง")));
      return;
    }
    const reply = el("div", { class: `msg ai answer ${body.status}` },
      body.status === "answered" && body.basis ? el("p", { class: "basis" + (body.basis === "general" ? " gen" : "") },
        body.basis === "general" ? (body.note || "ความรู้ทั่วไป ยังไม่มีเอกสารอ้างอิงในระบบ") : "อ้างอิงจากบทเรียนของหุ้นใกล้ตัว") : null,
      // key point first in bold, a gap, then the details (SiT feedback 14 Dec: "make the real answer stand out")
      body.headline ? el("p", { class: "ans-key" }, el("strong", {}, body.headline)) : null,
      body.headline ? (body.detail ? el("p", { class: "ans-more" }, body.detail) : null) : el("p", {}, body.message),
      body.citations && body.citations.length
        ? el("p", { class: "note" }, "ที่มา: ", el("span", { class: "cites" }, body.citations.map(citeLink)))
        : null,
      body.status === "refused" && Array.isArray(body.next) && body.next.length
        ? el("div", { class: "actions" }, body.next
          .filter(n => typeof n.url === "string" && n.url.startsWith("#/"))
          .map(n => el("a", { class: "button secondary", href: n.url }, n.title)))
        : null,
      body.status === "insufficient_evidence"
        ? (co.general ? nextButton("#/basics", "ดูความรู้พื้นฐานทั้งหมด") : nextButton(`#/card/${co.id}`, `ดูหน้าบริษัท ${co.brand}`))
        : null,
      body.status === "answered"
        ? el("p", { class: "note" }, body.basis === "general" ? "คำอธิบายทั่วไปโดย AI ไม่ใช่คำแนะนำการลงทุน " : "AI สรุปจากเอกสารที่อ้างอิง ไม่ใช่คำแนะนำการลงทุน ",
          el("button", { type: "button", class: "link", onclick: e => {
            track("answer_report", { status: body.status, sources: (body.citations || []).map(c => c.id).join(",") });
            e.target.replaceWith("ขอบคุณ ทีมจะตรวจ");
          } }, "คำตอบนี้ผิด?"))
        : null);
    pending.replaceWith(reply);
    // show the start of the answer, so its sources and the "wrong?" link are found by reading on, not by hunting (UXS-05)
    reply.scrollIntoView({ block: "start", behavior: "smooth" });
  }
  const node = el("div", { class: "chat-wrap" },
    el("div", { class: "msg ai hello" }, co.general
      ? "สวัสดีครับ ถามได้เลย เช่น ตัวเลขทางการเงินบอกอะไร หรือควรประเมินอะไรก่อนตัดสินใจ ถ้าถามถึงบริษัทไหน ใส่ชื่อแบรนด์มาด้วย จะตอบจากรายงานของบริษัทนั้นพร้อมเลขหน้า"
      : `สวัสดีครับ ถามเรื่อง ${co.brand} (${co.ticker}) ได้เลย ถามความรู้ทั่วไปก็ได้ เช่น EPS ดูเพื่ออะไร`),
    output,
    el("div", { class: "chips" }, examples),
    status,
    el("form", { class: "composer", onsubmit: e => { e.preventDefault(); if (box.value.trim()) ask(box.value.trim()); } },
      box, send), context);
  showContext();
  return { node, ask, box };
}

function askPage(companyId) {
  // no company in the link (menu button) = general questions; picking a company is optional (user feedback 14 Dec)
  const co = COMPANY_LIST.some(c => c.id === companyId) ? companyOf(companyId) : GENERAL;
  const chat = chatBox(co);
  const genIcon = el("span", { class: "mini-ic gen-ic", "aria-hidden": "true" }, svgIcon("bulb"));
  document.title = co.general ? "ถาม AI | หุ้นใกล้ตัว" : `ถาม AI เรื่อง ${co.ticker} | หุ้นใกล้ตัว`;
  page(null, null, backLink(),
    el("div", { class: "ask-head" }, co.general ? genIcon : logoPlate(co.id, co.brand, "xs"),
      el("div", {}, el("h1", {}, co.general ? "ถามเรื่องการลงทุน" : `ถามเรื่อง ${co.brand}`),
        el("p", { class: "lead" }, co.general
          ? "ไม่ต้องเลือกบริษัทก็ถามได้ อยากถามเจาะบริษัทไหน เลือกด้านล่าง"
          : "ตอบจากรายงานบริษัท บทวิเคราะห์ Trinity และบทเรียน พร้อมเลขหน้า ถ้าข้อมูลไม่พอจะบอกตรง ๆ"))),
    el("p", { class: "co-switch-k" }, "ถามเรื่อง (ไม่บังคับเลือก)"),
    el("nav", { class: "co-switch", "aria-label": "เลือกเรื่องที่จะถาม" }, [GENERAL, ...COMPANY_LIST].map(o => o.id === co.id
      ? el("span", { class: "on", "aria-current": "true" }, o.general ? genIcon.cloneNode(true) : logoPlate(o.id, o.brand, "av"), o.general ? "ทั่วไป" : o.brand)
      : el("a", { href: `#/ask/${o.id}`, onclick: () => sessionStorage.removeItem(ASK_HISTORY) },
        o.general ? genIcon.cloneNode(true) : logoPlate(o.id, o.brand, "av"), o.general ? "ทั่วไป" : o.brand))),
    chat.node,
    co.general
      ? el("div", { class: "ctx" }, svgIcon("doc"), el("span", {}, "อ่านความรู้พื้นฐานที่ AI ใช้ตอบ"),
          el("a", { class: "ctx-go", href: "#/basics" }, "ความรู้พื้นฐาน", svgIcon("arrow")))
      : el("div", { class: "ctx" }, svgIcon("doc"), el("span", {}, `อ่านภาพรวม ${co.brand} ก่อนก็ได้`),
          el("a", { class: "ctx-go", href: `#/card/${co.id}` }, "หน้าบริษัท", svgIcon("arrow"))));
  // a question picked elsewhere (home search, examples, company page) is asked straight away
  const prefill = sessionStorage.getItem("hkt-ask-prefill");
  if (prefill) { sessionStorage.removeItem("hkt-ask-prefill"); chat.ask(prefill.slice(0, 300)); }
}

// On a phone, asking from a company page opens a sheet over the page instead of leaving it
const sheetMedia = window.matchMedia("(max-width: 60rem)");
function openAskSheet(companyId, question) {
  const co = companyOf(companyId);
  const trigger = document.activeElement;
  const chat = chatBox(co);
  const full = el("button", { type: "button", class: "sheet-full", "aria-pressed": "false", onclick: () => {
    const expanded = sheet.classList.toggle("expanded");
    full.textContent = expanded ? "ย่อแชต" : "อ่านเต็มจอ";
    full.setAttribute("aria-pressed", String(expanded));
  } }, "อ่านเต็มจอ");
  const sheet = el("dialog", { class: "sheet", "aria-label": `ถาม AI เรื่อง ${co.brand}` },
    el("div", { class: "sheet-head" }, el("span", { class: "grab", "aria-hidden": "true" }),
      logoPlate(co.id, co.brand, "av"), el("strong", {}, `ถามเรื่อง ${co.brand}`),
      full,
      el("button", { type: "button", class: "sheet-x", "aria-label": "ปิด", onclick: () => sheet.close() }, "✕")),
    el("div", { class: "sheet-body" }, chat.node));
  const visual = window.visualViewport;
  const sizeSheet = () => {
    if (visual?.scale === 1) {
      sheet.style.setProperty("--chat-height", `${visual.height}px`);
      sheet.style.setProperty("--chat-bottom", `${Math.max(0, window.innerHeight - visual.height - visual.offsetTop)}px`);
    } else {
      sheet.style.removeProperty("--chat-height");
      sheet.style.removeProperty("--chat-bottom");
    }
  };
  sheet.addEventListener("close", () => {
    visual?.removeEventListener("resize", sizeSheet);
    visual?.removeEventListener("scroll", sizeSheet);
    sheet.remove();
    if (trigger?.isConnected) trigger.focus({ preventScroll: true });
  });
  sheet.addEventListener("click", e => { if (e.target === sheet) sheet.close(); });
  document.body.append(sheet);
  sheet.showModal();
  visual?.addEventListener("resize", sizeSheet);
  visual?.addEventListener("scroll", sizeSheet);
  sizeSheet();
  if (question) chat.ask(question); else chat.box.focus();
  return sheet;
}
window.addEventListener("hashchange", () => document.querySelectorAll("dialog.sheet[open]").forEach(d => d.close()));
function onCompanyPage() { return /^#\/card\/[a-z]+/.test(location.hash); }

let lessonCache = null;
async function lessons() {
  if (!lessonCache) lessonCache = (await getJSON("/api/lessons")).body || [];
  return lessonCache;
}

async function learnList() {
  const all = [...(await lessons())];
  const done = JSON.parse(localStorage.getItem("hkt-lessons") || "[]");
  // the reader's level only decides which lesson comes first; every lesson stays on the list
  const first = (typeof profileStage !== "undefined" && profileStage() !== "new") ? ["sssg", "actual-vs-forecast", "pe"] : ["eps", "margin", "read-risks"];
  const rank = l => { const i = first.indexOf(l.id); return i < 0 ? 99 : i; };
  all.sort((a, b) => rank(a) - rank(b));
  page("เรียนรู้ทีละเรื่อง", "บทสั้น อ่านจบในไม่ถึง 2 นาที พร้อมตัวอย่างจากรายงานจริงของบริษัทที่คุณเปิดดู",
    el("p", { class: "read-first" }, svgIcon("doc"), el("span", {}, el("b", {}, "บทเรียนเป็นตัวช่วย ไม่ต้องอ่านก่อน"),
      " เปิดหน้าบริษัทอ่านได้เลย แล้วค่อยกลับมาอ่านเรื่องที่สงสัย")),
    el("section", { class: "review-pick", "aria-label": "ทบทวน" }, el("h2", {}, "ทบทวนสิ่งที่เรียน"),
      el("div", { class: "review-btns" },
        el("a", { class: "rv", href: "#/flashcards" }, el("span", { class: "mini-ic" }, "Aa"), el("span", {}, "Flashcard", el("small", {}, "พลิกดูความหมายศัพท์"))),
        el("a", { class: "rv", href: "#/quiz" }, el("span", { class: "mini-ic" }, "?"), el("span", {}, "แบบทดสอบ", el("small", {}, "6 ข้อ ตรวจทันที"))),
        el("a", { class: "rv", href: "#/basics" }, el("span", { class: "mini-ic" }, svgIcon("bulb")), el("span", {}, "ความรู้พื้นฐาน", el("small", {}, "EPS, P/E, ปันผล ฯลฯ"))))),
    el("h2", { class: "lessons-h" }, "บทเรียน"),
    progressBar(all.filter(l => done.includes(l.id)).length, all.length, "อ่านแล้ว"),
    el("ul", { class: "lesson-list" }, all.map(l => el("li", { class: done.includes(l.id) ? "is-done" : "" },
      el("a", { href: `#/learn/${l.id}` }, el("span", { class: "dot", "aria-hidden": "true" }, done.includes(l.id) ? "✓" : svgIcon("doc")),
        el("span", { class: "lt" }, l.title, el("small", {}, l.terms.slice(0, 3).join(", "))),
        l.id === all[0].id && !done.includes(l.id) ? el("span", { class: "start-here" }, "เริ่มตรงนี้") : null,
        done.includes(l.id) ? el("span", { class: "sr-only" }, "อ่านแล้ว") : null, svgIcon("arrow"))))));
}

// Flashcard and quiz share one switch at the top, with the way back to lessons (user test, 14 Dec)
function reviewTabs(active) {
  const tab = (href, id, label) => id === active
    ? el("span", { class: "on", "aria-current": "page" }, label) : el("a", { href }, label);
  return el("div", { class: "review-top" },
    el("a", { class: "back", href: "#/learn" }, svgIcon("back"), "กลับไปบทเรียน"),
    el("nav", { class: "seg-tabs", "aria-label": "เลือกวิธีทบทวน" },
      tab("#/flashcards", "flash", "Flashcard"), tab("#/quiz", "quiz", "แบบทดสอบ")));
}

// ---------- ความรู้พื้นฐาน: what Ask AI cites for general questions (poc/data/general_kb.json, awaiting team review) ----------
async function basicsPage(topicId) {
  page("กำลังโหลด…", null);
  const data = (await getJSON("/api/basics")).body || { topics: [] };
  page("ความรู้พื้นฐานการลงทุน", "คำอธิบายสั้น ๆ ที่ AI ใช้ตอบคำถามทั่วไป ไม่มีตัวเลขของบริษัทใด อ่านเรื่องไหนก่อนก็ได้",
    el("p", { class: "badge warn" }, data.reviewNote || "รอทีมตรวจ"),
    el("div", { class: "basics" }, data.topics.map(t => el("details", { class: "more basic", id: `basic-${t.id}`, open: t.id === topicId },
      el("summary", {}, t.title), el("p", {}, t.text),
      el("p", { class: "note" }, askLink("general", t.title, "ถาม AI ต่อเรื่องนี้"))))),
    el("div", { class: "ctx" }, svgIcon("chat"), el("span", {}, "ยังสงสัยเรื่องอื่น ถามได้โดยไม่ต้องเลือกบริษัท"),
      el("a", { class: "ctx-go", href: "#/ask" }, "ถาม AI", svgIcon("arrow"))));
  if (topicId && document.getElementById(`basic-${topicId}`)) requestAnimationFrame(() => document.getElementById(`basic-${topicId}`).scrollIntoView({ block: "start" }));
}

// ---------- Flashcard ทบทวนศัพท์ (จำความคืบหน้าไว้ในเบราว์เซอร์นี้เท่านั้น) ----------
function readKnown() {
  try {
    const v = JSON.parse(localStorage.getItem("hkt-flash") || "[]");
    return new Set(Array.isArray(v) ? v.filter(x => typeof x === "string") : []);
  } catch { return new Set(); }
}

async function flashcardPage() {
  const cards = (await getJSON("/api/flashcards")).body || [];
  const area = el("div", { "aria-live": "polite" });
  let showAll = false, flipped = false, at = 0;
  const render = () => {
    const known = readKnown();
    const queue = showAll ? cards : cards.filter(c => !known.has(c.id));
    const progress = progressBar(cards.filter(c => known.has(c.id)).length, cards.length, "จำได้แล้ว");
    if (!queue.length) {
      area.replaceChildren(progress, el("div", { class: "panel" }, el("p", {}, "ทบทวนครบทุกคำแล้ว"),
        el("div", { class: "actions" },
          el("button", { type: "button", onclick: () => { localStorage.removeItem("hkt-flash"); at = 0; render(); } }, "เริ่มใหม่ทั้งหมด"),
          el("a", { class: "button secondary", href: "#/practice" }, "ไปฝึกคิด"))));
      return;
    }
    const card = queue[at % queue.length];
    const mark = isKnown => {
      const set = readKnown();
      if (isKnown) set.add(card.id); else set.delete(card.id);
      localStorage.setItem("hkt-flash", JSON.stringify([...set]));
      flipped = false;
      if (!isKnown || showAll) at += 1;
      render();
    };
    area.replaceChildren(...[progress,
      el("button", { type: "button", class: "flash flash-card", "aria-label": flipped ? "ดูคำศัพท์" : "พลิกดูความหมาย",
        onclick: () => { flipped = !flipped; render(); } },
        el("span", { class: "flash-q" }, card.term),
        flipped ? el("span", { class: "flash-a" }, card.meaning) : el("span", { class: "note" }, "แตะเพื่อดูความหมาย")),
      flipped ? el("div", { class: "actions" },
        el("button", { type: "button", onclick: () => mark(true) }, "จำได้แล้ว"),
        el("button", { type: "button", class: "secondary", onclick: () => mark(false) }, "ทบทวนอีกครั้ง"),
        el("a", { href: `#/learn/${encodeURIComponent(card.lesson)}` }, "อ่านบทเรียนเรื่องนี้")) : null,
      el("label", { class: "note" }, el("input", { type: "checkbox", checked: showAll, onchange: e => { showAll = e.target.checked; at = 0; render(); } }),
        " แสดงคำที่จำได้แล้วด้วย")].filter(Boolean));
  };
  page(null, null, reviewTabs("flash"), el("h1", {}, "Flashcard ทบทวนศัพท์"),
    el("p", { class: "lead" }, "เริ่มที่การ์ดด้านล่าง แตะเพื่อพลิกดูความหมาย แล้วกด \"จำได้แล้ว\" หรือ \"ทบทวนอีกครั้ง\" ความคืบหน้าเก็บไว้ในเบราว์เซอร์นี้"), area);
  render();
}

const LESSON_SECTION = { "read-risks": "risk" };
async function lessonPage(id) {
  const all = await lessons();
  const index = all.findIndex(l => l.id === id);
  if (index < 0) return learnList();
  const lesson = all[index], next = all[index + 1];
  localStorage.setItem("hkt-last-lesson", JSON.stringify({ id, title: lesson.title }));
  const finish = () => {
    const done = new Set(JSON.parse(localStorage.getItem("hkt-lessons") || "[]"));
    if (!done.has(id)) track("lesson_complete", { lesson: id });
    done.add(id);
    localStorage.setItem("hkt-lessons", JSON.stringify([...done]));
    const after = all.find(l => !done.has(l.id));
    if (after) localStorage.setItem("hkt-next-lesson", JSON.stringify({ id: after.id, title: after.title }));
    else localStorage.removeItem("hkt-next-lesson");
    location.hash = next ? `#/learn/${next.id}` : "#/quiz";
  };
  // bring the lesson back to the company the reader was looking at (UXC-07)
  const coId = lastCompany() || "cpall", co = companyOf(coId);
  const real = el("div", {});
  if (id === "eps") brandDirectory().then(dir => {
    const f = (dir.find(d => d.companyId === coId) || {}).figure;
    if (f) real.replaceChildren(ctxStrip("doc", `ของจริง: ${co.brand} มี${f.label} ${f.value} ${f.unit} (One Report หน้า ${f.page})`,
      el("a", { class: "ctx-go", href: `#/card/${coId}/num` }, "ดูหน้าบริษัท", svgIcon("arrow"))));
  });
  page(lesson.title, null,
    typeof levelSwitch !== "undefined" ? [levelSwitch(), lessonGuide(lesson)] : null,
    el("div", { class: "panel lesson-body" }, lesson.body.map(p => el("p", {}, p))),
    el("p", { class: "note" }, "คำสำคัญ ", lesson.terms.join(", ")),
    real,
    el("div", { class: "actions" },
      el("button", { type: "button", onclick: finish }, next ? "เข้าใจแล้ว อ่านเรื่องถัดไป" : "เข้าใจแล้ว ลองทำแบบทดสอบ"),
      el("a", { class: "button secondary", href: `#/card/${coId}/${LESSON_SECTION[id] || "num"}` }, `กลับไปดู ${co.brand}`)),
    el("p", { class: "lesson-share" }, shareButton(`#/learn/${id}`, `${lesson.title} | หุ้นใกล้ตัว`, `บทเรียนสั้น: ${lesson.title} อ่านจบในไม่กี่นาที ที่หุ้นใกล้ตัว`)));
}

async function quizPage() {
  const stage = typeof profileStage !== "undefined" ? profileStage() : "new";
  const quiz = byLevel((await getJSON("/api/quiz")).body || [], stage);
  const result = el("div", { "aria-live": "polite" });
  const alert = el("div", { class: "quiz-alert", role: "status" });
  const send = el("button", { type: "submit" }, "ส่งคำตอบ");
  const form = el("form", { onsubmit: submit, onchange: () => {
    if (alert.childNodes.length) showMissing(missingQuiz(quiz, selections()));
  } },
    quiz.map((q, n) => el("fieldset", {},
      el("legend", {}, `${n + 1}. ${q.question}`),
      // same level tag as the practice list, so the reader sees why this order (QA 14 Dec)
      q.level && LEVEL_NAME[q.level] ? el("span", { class: "ex-level" + (q.level === stage ? " fit" : "") },
        q.level === stage ? `ระดับ ${LEVEL_NAME[q.level]} (ระดับของคุณ)` : `ระดับ ${LEVEL_NAME[q.level]}`) : null,
      q.options.map((option, i) => el("label", {},
        el("input", { type: "radio", name: q.id, value: String(i) }), " ", option)))),
    alert, el("div", { class: "actions" }, send));
  function selections() {
    const answers = {};
    for (const q of quiz) {
      const picked = form.querySelector(`input[name="${q.id}"]:checked`);
      if (picked) answers[q.id] = Number(picked.value);
    }
    return answers;
  }
  function showMissing(missing) {
    alert.replaceChildren(...(missing.length ? [
      el("p", {}, `ยังเหลือข้อ ${missing.join(", ")}`),
      el("button", { type: "button", class: "secondary", onclick: () => {
        form.querySelectorAll("fieldset")[missing[0] - 1].querySelector("input").focus();
      } }, `ไปข้อ ${missing[0]}`),
    ] : []));
  }
  async function submit(e) {
    e.preventDefault();
    if (send.disabled) return;
    const answers = selections();
    const missing = missingQuiz(quiz, answers);
    showMissing(missing);
    if (missing.length) return;
    send.disabled = true;
    result.textContent = "กำลังตรวจคำตอบ…";
    let graded;
    try { graded = await postJSON("/api/assessment", { answers, sessionId: session() }); }
    catch (_) { graded = null; }
    send.disabled = false;
    if (!graded?.ok) {
      result.replaceChildren(el("p", { class: "panel" }, "ส่งคำตอบไม่สำเร็จ กรุณาลองใหม่"));
      return;
    }
    const g = graded.body;
    const marked = quiz.map((q, index) => ({ q, index, grade: g.results.find(r => r.id === q.id) })).filter(x => x.grade);
    const renderGrades = rows => rows.map(({ q, index, grade }) => el("li", {},
      el("b", {}, `ข้อ ${index + 1} ${q.question}`),
      el("div", {},
        el("span", { class: grade.correct ? "ok" : "no" },
          grade.correct ? "ตอบถูก" : `คำตอบที่ถูกคือ “${q.options[grade.answer]}”`),
        " ", grade.explanation)));
    const marks = el("ul", { class: "items", tabindex: "-1" }, renderGrades(marked));
    const missed = marked.filter(row => !row.grade.correct);
    const review = missed.length ? el("button", { type: "button", class: "secondary", "aria-pressed": "false", onclick: () => {
      const showingMissed = review.getAttribute("aria-pressed") === "true";
      review.setAttribute("aria-pressed", String(!showingMissed));
      review.textContent = showingMissed ? "ทบทวนข้อที่ตอบผิด" : "ดูคำอธิบายทุกข้อ";
      marks.replaceChildren(...renderGrades(showingMissed ? marked : missed));
      marks.focus();
    } }, "ทบทวนข้อที่ตอบผิด") : null;
    result.replaceChildren(el("div", { class: "panel" },
      el("h2", { class: "score", tabindex: "-1" }, `ได้ ${g.score} จาก ${g.total} ข้อ`),
      review ? el("div", { class: "actions" }, review) : null, marks,
      el("div", { class: "actions" },
        el("button", { type: "button", class: "secondary", onclick: () => {
          form.reset(); alert.replaceChildren(); result.replaceChildren(); form.querySelector("input")?.focus();
        } }, "ทำใหม่"),
        el("a", { class: "button secondary", href: "#/flashcards" }, "ทบทวนด้วย Flashcard"),
        el("a", { class: "button", href: "#/learn" }, "กลับไปบทเรียน"))));
    result.querySelector("h2").focus();
  }
  page(null, null, reviewTabs("quiz"), el("h1", {}, "แบบทดสอบความเข้าใจ"),
    el("p", { class: "lead" }, "6 ข้อ เลือกคำตอบทุกข้อแล้วกด \"ส่งคำตอบ\" ด้านล่าง ระบบตรวจทันทีพร้อมคำอธิบาย"), form, result);
}

// ---------- Budget Explorer: คำนวณจากตัวเลขที่ผู้ใช้กรอกเอง ไม่แนะนำว่าควรซื้ออะไร ----------
function budgetCalc(budget, price, ratePct, fees) {
  if (!(budget > 0) || !(price > 0)) return null;
  const rate = ratePct / 100, vat = 1 + fees.vat, min = fees.minFeePerDay;
  // cost(n) = n*price + vat*max(n*price*rate, min); both bounds must hold, so take the smaller
  const byRate = Math.floor(budget / (price * (1 + rate * vat)));
  const byMin = Math.floor((budget - min * vat) / price);
  const shares = Math.max(0, Math.min(byRate, byMin));
  const value = shares * price;
  const fee = shares ? Math.max(value * rate, min) : 0;
  const tax = fee * fees.vat;
  return { shares, lots: Math.floor(shares / fees.boardLot), odd: shares % fees.boardLot, value, fee, tax,
    total: value + fee + tax, feeShare: value ? (fee + tax) / value : 0, minApplies: shares > 0 && value * rate < min };
}

async function budgetPage() {
  const fees = (await getJSON("/api/fees")).body;
  if (!fees) { page("คำนวณงบซื้อหุ้น", null, el("p", { class: "panel" }, "ยังโหลดอัตราค่าธรรมเนียมไม่ได้")); return; }
  const baht = n => n.toLocaleString("th-TH", { maximumFractionDigits: 2 });
  const budget = el("input", { id: "b-budget", type: "number", min: "1", step: "1", inputmode: "decimal", value: "5000" });
  const price = el("input", { id: "b-price", type: "number", min: "0.01", step: "0.01", inputmode: "decimal", placeholder: "เช่น 50", "aria-describedby": "b-price-help" });
  const channel = el("select", { id: "b-channel" }, fees.channels.map(c => el("option", { value: c.id }, `${c.label} (${c.ratePct}%)`)));
  const selectedChannel = el("p", { class: "note selected-channel", "aria-live": "polite" });
  const out = el("div", { "aria-live": "polite" });
  const update = () => {
    const ch = fees.channels.find(c => c.id === channel.value) || fees.channels[0];
    selectedChannel.textContent = `${ch.label} ค่าธรรมเนียม ${ch.ratePct}%`;
    const r = budgetCalc(Number(budget.value), Number(price.value), ch.ratePct, fees);
    if (!r) { out.replaceChildren(el("p", { class: "note" }, "กรอกงบและราคาหุ้นต่อหุ้นที่อยากลองคิด (ดูราคาล่าสุดได้จากแอปซื้อขายหรือเว็บตลาดหลักทรัพย์)")); return; }
    out.replaceChildren(el("div", { class: "panel" },
      r.shares === 0
        ? el("p", {}, "งบนี้ยังไม่พอซื้อ 1 หุ้นเมื่อรวมค่าธรรมเนียมขั้นต่ำ")
        : el("dl", { class: "mock-grid" },
            el("dt", {}, "ซื้อได้"), el("dd", {}, `${baht(r.shares)} หุ้น`,
              r.lots ? ` (${r.lots} หน่วยซื้อขาย × ${fees.boardLot} หุ้น${r.odd ? ` + เศษ ${r.odd} หุ้น` : ""})` : " (ต่ำกว่า 100 หุ้น ต้องซื้อในกระดานเศษหุ้น Odd Lot)"),
            el("dt", {}, "มูลค่าหุ้น"), el("dd", {}, `${baht(r.value)} บาท`),
            el("dt", {}, "ค่าธรรมเนียม"), el("dd", {}, `${baht(r.fee)} บาท${r.minApplies ? " (ขั้นต่ำต่อวัน)" : ""}`),
            el("dt", {}, "VAT 7%"), el("dd", {}, `${baht(r.tax)} บาท`),
            el("dt", {}, "รวมจ่าย"), el("dd", {}, el("strong", {}, `${baht(r.total)} บาท`)),
            el("dt", {}, "ค่าใช้จ่ายเทียบมูลค่า"), el("dd", {}, `${(r.feeShare * 100).toFixed(2)}%`)),
      r.minApplies ? el("p", { class: "note" }, `ยอดซื้อน้อย ค่าธรรมเนียมจึงเป็นขั้นต่ำ ${fees.minFeePerDay} บาท ทำให้ค่าใช้จ่ายคิดเป็นสัดส่วนสูง`) : null));
  };
  [budget, price, channel].forEach(x => x.addEventListener("input", update));
  page("คำนวณงบซื้อหุ้น", "ลองดูว่างบเท่านี้ซื้อหุ้นได้กี่หุ้นและเสียค่าธรรมเนียมเท่าไร ระบบไม่ได้บอกว่าควรซื้อหุ้นตัวไหนหรือเมื่อไร",
    el("div", { class: "panel" },
      el("label", { for: "b-budget" }, "งบที่อยากลองตั้ง (บาท)"), budget,
      el("label", { for: "b-price" }, "ราคาต่อหุ้น (บาท)"), price,
      el("p", { class: "note", id: "b-price-help" }, "ใส่ราคาที่ต้องการทดลอง เช่น 50 บาท ดูราคาล่าสุดจากแอปซื้อขายหรือเว็บไซต์ตลาดหลักทรัพย์"),
      el("label", { for: "b-channel" }, "ช่องทางและประเภทบัญชี"), channel, selectedChannel,
      el("p", { class: "note" }, "แต่ละช่องทางมีค่าธรรมเนียมต่างกัน เลือกตามบัญชีที่ต้องการทดลอง")),
    out,
    el("p", { class: "note" }, `อัตราค่าธรรมเนียม Trinity ช่วง${fees.tier} ตรวจเมื่อ ${fees.checked} จาก `,
      el("a", { href: fees.source, target: "_blank", rel: "noopener noreferrer" }, fees.sourceTitle), ". ", fees.notes.join(", "),
      " ผลคำนวณเป็นการประมาณ ยอดจริงอาจต่างได้ ไม่ใช่คำแนะนำการลงทุน"),
    el("div", { class: "actions" }, el("a", { class: "button", href: "#/start" }, "ขั้นตอนเปิดบัญชี")));
  update();
}

// ---------- แนะนำการเปิดบัญชี + Expert Connect (พาไปช่องทางทางการ ไม่เปิดบัญชีแทน) ----------
async function startPage() {
  const services = (await getJSON("/api/services")).body || [];
  const open = services.find(x => x.eopening), contact = services.find(x => x.id === "contact");
  page("คู่มือเปิดบัญชีซื้อขายหุ้น", "กรอกใบสมัครและยืนยันตัวตนบนเว็บไซต์ของ Trinity",
    el("div", { class: "actions", id: "start-application" }, open
      ? extLink(open.url, "ไปหน้าเปิดบัญชีของ Trinity", "button", () => track("eopening_click", { from: "start" }))
      : el("p", { class: "note" }, "โหลดลิงก์เปิดบัญชีไม่ได้ ลองรีเฟรชหน้านี้")),
    el("section", { class: "panel start-info", id: "start-preparation", "aria-labelledby": "start-preparation-title" },
      el("h2", { id: "start-preparation-title" }, "สิ่งที่ควรเตรียม"),
      el("ul", { class: "items" }, el("li", {}, "บัตรประชาชนและข้อมูลบัญชีธนาคาร"),
        el("li", {}, "อีเมลหรือเบอร์โทรศัพท์ที่ติดต่อได้")),
      el("h3", {}, "เมื่อเข้าเว็บ Trinity"),
      el("p", {}, "เลือกบริการ กรอกใบสมัคร ทำแบบประเมินความเหมาะสมในการลงทุน และยืนยันตัวตนตามที่ระบบแจ้ง"),
      el("p", { class: "note" }, "Trinity จะแจ้งเอกสารที่ต้องใช้ตามประเภทบัญชีและวิธียืนยันตัวตนที่คุณเลือก")),
    contact ? el("section", { class: "panel start-info", id: "start-contact", "aria-labelledby": "start-contact-title" },
      el("h2", { id: "start-contact-title" }, "สอบถามก่อนสมัคร"),
      extLink(contact.url, "ดูช่องทางติดต่อ Trinity", "button secondary",
        () => track("service_request", { service: "contact", from: "start" }))) : null);
}

// External links say where they go, and show that they open Trinity's own site (UXS-06)
const SERVICE_CTA = {
  research: "อ่านบทวิเคราะห์ที่เว็บ Trinity", academy: "ดูคอร์สที่ Trinity Academy", equity: "ดูรายละเอียดบัญชีหุ้น",
  wealth: "ดูรายละเอียดกองทุนส่วนบุคคล", contact: "ดูช่องทางติดต่อเจ้าหน้าที่", "open-account": "เปิดเว็บ Trinity เพื่อเปิดบัญชี",
};
function extLink(href, label, cls, onclick) {
  return el("a", { class: cls, href, target: "_blank", rel: "noopener noreferrer", onclick },
    label, svgIcon("ext", "ic ext"), el("span", { class: "sr-only" }, " (เปิดเว็บ Trinity ในแท็บใหม่)"));
}

async function servicesPage() {
  const pilotAvailable = typeof p2Config === "function" && !!(await p2Config());
  const services = (await getJSON("/api/services")).body || [];
  track("offer_view", {});
  page("บริการ Trinity", "ลิงก์บริการด้านล่างเปิดเว็บไซต์ทางการของ Trinity",
    el("div", { class: "svc-grid" }, services.map(s => el("article", { class: "svc" + (s.eopening ? " main" : "") },
      el("h2", {}, s.title), el("p", {}, s.description),
      extLink(s.url, SERVICE_CTA[s.id] || `ไปหน้า ${s.title}`, s.eopening ? "button" : "button secondary",
        () => s.eopening ? track("eopening_click", {}) : track("service_request", { service: s.id }))))),
    pilotAvailable ? el("section", { class: "panel" },
      el("h2", {}, "ทดลองบริการใน Staging"),
      el("p", { class: "note" }, "ยังไม่ได้นัดเจ้าหน้าที่หรือส่งข้อมูลเปิดบัญชีจริง"),
      el("div", { class: "actions" },
        el("a", { class: "button secondary", href: "#/demo/expert" }, "ทดลองนัดคุยกับผู้เชี่ยวชาญ"),
        el("a", { class: "button secondary", href: "#/demo/eopening" }, "ทดลองขั้นตอนเปิดบัญชี"))) : null,
    el("div", { class: "related-links" }, el("a", { href: "#/start" }, "ดูขั้นตอนเปิดบัญชี"),
      el("a", { href: "#/budget" }, "คำนวณงบและค่าธรรมเนียม")),
    el("p", { class: "note" }, "หุ้นใกล้ตัวไม่เก็บชื่อ เบอร์โทร หรือข้อมูลส่วนตัวของคุณ"));
}

async function statsPage() {
  const since = el("input", { type: "date", id: "since", "aria-label": "นับตั้งแต่วันที่" });
  const out = el("div", { "aria-live": "polite" });
  const statusEl = el("p", { class: "note", role: "status" }, "");
  let activeRange = "all";
  const stages = [
    ["ขั้นที่ 1 · เริ่มสำรวจ (Explore)", [
      ["เริ่มใช้งาน", "trial_start", "เปิดเข้าเว็บครั้งแรกใน session เบราว์เซอร์นั้น"],
      ["ค้นหาหุ้นจากแบรนด์", "stock_search", "พิมพ์หรือเลือกแบรนด์เพื่อหาหุ้นที่เกี่ยวข้อง"],
      ["เปิด Research Card", "card_open", "เปิดอ่านการ์ดสรุปธุรกิจ งบ และความเสี่ยงของบริษัท"],
      ["เปิดแหล่งอ้างอิง", "citation_open", "กดเปิดดูเอกสารต้นฉบับหรือเลขหน้าอ้างอิง"],
    ]],
    ["ขั้นที่ 2 · เรียนรู้และฝึกคิด (Understand & Practice)", [
      ["ถาม AI", "ai_question", "ส่งคำถามให้ AI ตอบจากเอกสารที่อ้างอิง"],
      ["เรียนจบบท", "lesson_complete", "อ่านบทเรียนสั้นจบและบันทึกความคืบหน้า"],
      ["เห็นทางเลือกฝึกคิด", "exercise_seen", "เปิดหน้าโจทย์ฝึกคิดเพื่อดูรายการโจทย์"],
      ["เริ่มฝึกคิด", "exercise_start", "เริ่มพิมพ์คำตอบในโจทย์ฝึกคิด"],
      ["เปิดเทียบกับนักวิเคราะห์", "exercise_compare", "กดเทียบคำตอบของตัวเองกับเหตุผลอ้างอิง"],
      ["ฝึกคิดจบ", "exercise_complete", "ทบทวนและบันทึกโจทย์ฝึกคิดเสร็จสมบูรณ์"],
      ["แจ้งคำตอบ AI ผิด", "answer_report", "กดแจ้งเมื่อพบคำตอบ AI ที่ควรตรวจสอบ"],
    ]],
    ["ขั้นที่ 3 · สนใจบริการ (Service Intent)", [
      ["ดูบริการ", "offer_view", "เปิดหน้าข้อมูลบริการหรือขั้นตอนเริ่มต้น"],
      ["กดไปหน้าเปิดบัญชี", "eopening_click", "กดลิงก์ออกไปยังหน้าเปิดบัญชีทางการ"],
    ]],
  ];
  const rate = (by, top, bottom) => by[bottom] ? `${Math.round(100 * (by[top] || 0) / by[bottom])}%` : "–";
  const isoDaysAgo = (days) => {
    const d = new Date(Date.now() - days * 86400000);
    return d.toISOString().slice(0, 10);
  };
  const rangeBtns = [["7", "7 วันล่าสุด"], ["30", "30 วันล่าสุด"], ["all", "สะสมทั้งหมด"]].map(([val, label]) =>
    el("button", {
      type: "button",
      class: val === activeRange ? "" : "secondary",
      "aria-pressed": val === activeRange ? "true" : "false",
      onclick: () => {
        activeRange = val;
        since.value = val === "all" ? "" : isoDaysAgo(Number(val));
        rangeBtns.forEach((b, i) => {
          const isOn = [["7"], ["30"], ["all"]][i][0] === activeRange;
          b.className = isOn ? "" : "secondary";
          b.setAttribute("aria-pressed", isOn ? "true" : "false");
        });
        load();
      },
    }, label));

  async function load() {
    statusEl.textContent = "กำลังโหลดสถิติการใช้งานจริง...";
    const q = since.value ? `?since=${since.value}` : "";
    const result = await getJSON(`/api/stats${q}`);
    if (!result.ok) {
      statusEl.textContent = "";
      out.replaceChildren(el("p", { class: "panel" }, errorText(result, "ยังดึงสถิติไม่ได้")));
      return;
    }
    const counts = result.body.counts || {};
    const by = result.body.sessionsBy || {};
    const baseSessions = Number(by.trial_start || result.body.sessions || 0);
    const pctText = (sess) => baseSessions ? `${sess.toLocaleString("th-TH")} (${Math.min(100, Math.round(100 * sess / baseSessions))}%)` : sess.toLocaleString("th-TH");
    statusEl.textContent = since.value ? `แสดงสถิติเว็บจริงตั้งแต่วันที่ ${since.value} (session ที่เริ่มเข้าเว็บ: ${baseSessions.toLocaleString("th-TH")})`
      : `แสดงสถิติสะสมทั้งหมดตั้งแต่เปิดเว็บ (session ที่เริ่มเข้าเว็บ: ${baseSessions.toLocaleString("th-TH")})`;

    out.replaceChildren(
      el("div", { class: "tiles", style: "margin:.8rem 0" }, [
        ["Session เริ่มเข้าเว็บ", baseSessions.toLocaleString("th-TH")],
        ["อัตราเริ่มฝึกคิด", rate(by, "exercise_start", "exercise_seen")],
        ["อัตราฝึกคิดจบ", rate(by, "exercise_complete", "exercise_start")],
        ["ถาม AI ทั้งหมด", Number(counts.ai_question || 0).toLocaleString("th-TH")],
      ].map(([k, v]) => el("div", { class: "panel tile" }, el("span", { class: "note" }, k), el("strong", {}, v)))),
      ...stages.map(([title, rows]) => el("div", { style: "margin-top:1rem" },
        el("h2", { style: "margin-bottom:.4rem" }, title),
        el("table", {},
          el("thead", {}, el("tr", {},
            el("th", {}, "กิจกรรม"),
            el("th", {}, "ความหมาย (นับเมื่อไร)"),
            el("th", { class: "num" }, "ครั้ง"),
            el("th", { class: "num" }, "Session (% ของผู้เริ่มเข้าเว็บ)"))),
          el("tbody", {}, rows.map(([label, key, desc]) => el("tr", {},
            el("td", {}, el("strong", {}, label)),
            el("td", { class: "note" }, desc),
            el("td", { class: "num" }, Number(counts[key] || 0).toLocaleString("th-TH")),
            el("td", { class: "num" }, pctText(Number(by[key] || 0)))))))))
    );
  }
  page("สถิติการใช้งานจริง (Journey 3 ขั้น)", "นับเฉพาะเว็บจริง (production) แบบไม่ระบุตัวตน ไม่เก็บข้อมูลส่วนตัวหรือข้อความคำถาม",
    el("div", { class: "panel" },
      el("div", { class: "actions", role: "group", "aria-label": "เลือกช่วงเวลา" }, ...rangeBtns),
      el("div", { style: "margin-top:.7rem" },
        el("label", { for: "since" }, "หรือเลือกนับตั้งแต่วันที่ "), since,
        el("button", { type: "button", class: "secondary", style: "margin-left:.5rem", onclick: () => { activeRange = "custom"; load(); } }, "แสดง")),
      statusEl,
      out),
    el("p", { class: "note" }, "ตัวเลข session นับจากรหัสสุ่มต่อเบราว์เซอร์ (ไม่ใช่การผูกตัวตนข้ามอุปกรณ์) และการกดไปหน้าเปิดบัญชีไม่ได้แปลว่าเปิดบัญชีสำเร็จ"));
  load();
}

// ---------- ฟีเจอร์ทั้งหมด (#/vision) ----------
function real(title, why, href, label) {
  return el("article", { class: "mock live" },
    el("p", { class: "live-flag" }, "ใช้ได้จริงแล้ว"),
    el("h3", {}, title), el("p", { class: "note" }, why),
    el("div", { class: "actions" }, el("a", { class: "button", href }, label)));
}

async function visionPage() {
  const pilotAvailable = typeof p2Config === "function" && !!(await p2Config());
  const memberAvailable = typeof memberConfig === "function" && !!(await memberConfig());
  page("ฟีเจอร์ทั้งหมดของหุ้นใกล้ตัว", "รวมฟีเจอร์ที่ใช้ได้จริงบนหุ้นใกล้ตัว ข้อมูลอ้างอิงจากรายงานและบทวิเคราะห์พร้อมเลขหน้า ไม่ใช่คำแนะนำการลงทุน",
    el("h2", {}, "เข้าใจหุ้นก่อนลงทุน (Understand)"),
    real("คู่มือ + แนะนำผู้ใช้ครั้งแรก", "หน้าแนะนำ 3 หน้าว่าเว็บนี้คืออะไร ทัวร์ชี้ปุ่มหลัก คำแนะนำครั้งแรกในแต่ละหน้า และคู่มือที่เปิดได้จากปุ่ม ? มุมขวาบน", "#/guide", "เปิดคู่มือ"),
    real("Smart Onboarding", "ตอบ 2 ข้อสั้น ๆ ข้ามได้ แล้วเว็บเรียงเนื้อหา เลือกคำอธิบาย และเสนอขั้นต่อไปให้พอดีกับคุณ คำตอบอยู่ในเบราว์เซอร์นี้เท่านั้น", "#/onboarding", "ลองตอบ 2 ข้อ"),
    real("สลับระดับคำอธิบาย", "เลือกอธิบายแบบมือใหม่หรือมีพื้นฐาน ที่การ์ดและบทเรียน ข้อเท็จจริงและที่มาเหมือนเดิม", "#/card/cpall", "ลองที่การ์ด CPALL"),
    real("ฝึกคิดจากตัวเลขจริง (ครบทั้ง 5 บริษัท)", "โจทย์ Think & Compare 7 ข้อ ครอบคลุม CPALL, ADVANC, BJC, OSP และ MINT อ้างอิงตัวเลขและเลขหน้าจากบทวิเคราะห์จริง", "#/practice", "เริ่มฝึกคิด"),
    real("Flashcard ทบทวนศัพท์", "ทบทวนคำที่เจอในการ์ดและโจทย์ฝึกคิด จำความคืบหน้าไว้ในเบราว์เซอร์นี้", "#/flashcards", "เปิด Flashcard"),
    el("h2", {}, "เริ่มตามความพร้อม (Start Small)"),
    real("คำนวณงบซื้อหุ้น", "กรอกงบและราคาหุ้นเอง ดูว่าซื้อได้กี่หุ้นและเสียค่าธรรมเนียมเท่าไร", "#/budget", "ลองคำนวณ"),
    real("แนะนำขั้นตอนเปิดบัญชี", "เช็กลิสต์และขั้นตอนทีละข้อสำหรับมือใหม่ที่พร้อมเริ่มต้น", "#/start", "ดูขั้นตอน"),
    el("h2", {}, "เรียนรู้ต่อเนื่อง (Grow Together)"),
    real("My Workspace + Investment Journal", "ติดตามหุ้นที่ศึกษาและเก็บคำตอบฝึกคิดไว้ทบทวนข้ามวัน ไม่ต้องสมัครสมาชิก ข้อมูลอยู่ในเบราว์เซอร์นี้", "#/workspace", "เปิดพื้นที่ของฉัน"),
    memberAvailable ? real("สมาชิก ซิงก์ข้ามเครื่อง พอร์ตจำลอง และโหวตหุ้น", "สมัครด้วยอีเมลเพื่อเก็บพื้นที่ของฉันข้ามเครื่อง ทดลองจัดพอร์ตจำลอง โหวตหุ้นตัวถัดไป และลบบัญชีเองได้ทุกเมื่อ", "#/member", "เปิดหน้าสมาชิก") : null,
    real("Research Evolution", "เทียบบทวิเคราะห์ CPALL ฉบับ พ.ค. กับ พ.ย. 2569 ว่าอะไรเปลี่ยน พร้อมเลขหน้าทั้งสองฉบับ", "#/evolution", "ดูว่าอะไรเปลี่ยน"),
    real("มีอะไรใหม่ตั้งแต่ครั้งก่อน", "หน้าแรกบอกว่ามีบทวิเคราะห์ โจทย์ หรือบทเรียนอะไรใหม่ตั้งแต่ครั้งก่อนที่คุณเข้ามา ไม่ต้องให้อีเมลหรือเบอร์โทร", "#/", "ดูที่หน้าแรก"),
    real("หุ้นใกล้ตัวบน LINE", "ถามเรื่อง 5 บริษัทใน LINE ได้เหมือนบนเว็บ ใช้ Research Engine ตัวเดียวกัน", "#/line", "ดู LINE"),
    real("ข่าวแจ้งตลาดฯ ล่าสุด (อัปเดตเอง)", "ดึงหัวข้อข่าวแจ้งตลาดหลักทรัพย์จากเว็บ CP ALL อัตโนมัติทุก 6 ชั่วโมง แสดงบนการ์ดและให้ถาม AI ได้ พร้อมลิงก์เอกสารต้นฉบับ", "#/card/cpall", "ดูที่การ์ด CPALL"),
    real("เชื่อมกับ AI ตัวอื่นผ่าน MCP", "ให้ Claude หรือผู้ช่วย AI อื่นค้นเอกสาร ดึงการ์ด และถามเรื่อง 5 บริษัทได้ ใช้กฎเดียวกับเว็บ", "#/mcp", "ดูวิธีเชื่อม"),
    real("สถิติการใช้งานจริง (Journey 3 ขั้น)", "Dashboard แสดงภาพรวมการเรียนรู้ 3 ขั้นแบบไม่ระบุตัวตน เลือกช่วงเวลา 7 วัน / 30 วัน / สะสมทั้งหมดได้", "#/stats", "ดูสถิติการใช้งาน"),
    pilotAvailable && typeof DEMO_LIST !== "undefined" ? [
      el("h2", {}, "หน้าทดลองใน Staging Preview"),
      el("p", { class: "note" }, "แสดงเฉพาะบนสภาพแวดล้อม Preview สำหรับทดสอบเส้นทางและระบบหลังบ้าน"),
      ...DEMO_LIST.map(([plan, title, why, href, label]) => demoCard(`${title} (${plan})`, why, href, label))] : null,
    el("p", {}, "ดูสรุปว่า ", el("a", { href: "#/status" }, "ขอบเขตและสถานะฟีเจอร์ทั้งหมด")),
    nextButton("#/practice", "ลองฝึกคิด"));
}

async function statusPage() {
  const group = (title, cls, rows) => el("div", { class: `box ${cls}` }, el("h3", {}, title),
    el("ul", {}, rows.map(([name, note]) => el("li", {}, el("strong", {}, name), note ? ` — ${note}` : ""))));
  const lineInfo = (await getJSON("/api/line")).body || {};
  const memberAvailable = typeof memberConfig === "function" && !!(await memberConfig());
  const pilotAvailable = typeof p2Config === "function" && !!(await p2Config());
  page("สถานะและขอบเขตฟีเจอร์", "หุ้นใกล้ตัวใช้ข้อมูลจริงของ 5 บริษัท: CPALL, ADVANC, BJC, OSP และ MINT (Research Evolution และข่าวล่าสุด ยังมีเฉพาะ CPALL)",
    group("ใช้ได้จริงบนเว็บนี้", "actual", [
      ["ค้นหุ้นจากแบรนด์", "เช่น 7-Eleven → CPALL, AIS → ADVANC, Big C → BJC, M-150 → OSP, Swensen's → MINT"],
      ["Research Card", "จาก One Report และบทวิเคราะห์พร้อมเลขหน้า แสดงเฉพาะการ์ดที่ทีมตรวจแล้ว"],
      ["มุมมองนักวิเคราะห์ (คำแนะนำ / ราคาเป้าหมาย)", "บนการ์ด และ ถาม AI / LINE / MCP ตอบได้ พร้อมวันที่ หน้า และคำเตือนความเสี่ยง ไม่ตอบว่าผู้ใช้ควรซื้อหรือไม่"],
      ["ข่าวแจ้งตลาดฯ ล่าสุดของ CPALL", "ดึงจากเว็บ CP ALL อัตโนมัติทุก 6 ชั่วโมง หัวข้อ + ลิงก์ต้นฉบับ ถาม AI ได้"],
      ["แนะนำผู้ใช้ครั้งแรก + คู่มือ", "หน้าแนะนำ 3 หน้า ทัวร์ปุ่มหลัก คำแนะนำในแต่ละหน้า และปุ่ม ? เปิดคู่มือ"],
      ["Welcome 2 ข้อ + เส้นทางแนะนำ", "ข้ามได้ เก็บในเบราว์เซอร์นี้ ไม่ส่งขึ้นเซิร์ฟเวอร์"],
      ["สลับระดับคำอธิบาย มือใหม่ / มีพื้นฐาน", "ที่การ์ดและบทเรียน ข้อเท็จจริงเหมือนเดิม"],
      ["ถาม AI ทั้ง 5 บริษัท", "เลือกบริษัทได้ ตอบจากเอกสารพร้อมที่มา ไม่แนะนำซื้อขาย"],
      ["ฝึกคิด / Think & Compare", "โจทย์ 7 ข้อครบทั้ง 5 บริษัท (CPALL, ADVANC, BJC, OSP, MINT) อ้างอิงตัวเลขและเลขหน้าจากบทวิเคราะห์จริง"],
      ["บทเรียน แบบทดสอบ Flashcard", "ความคืบหน้าเก็บในเบราว์เซอร์นี้"],
      ["พื้นที่ของฉัน (ติดตามหุ้น + บันทึกฝึกคิด)", "เก็บในเบราว์เซอร์นี้ ไม่ต้องสมัครสมาชิก"],
      ...(memberAvailable ? [["ระบบสมาชิก ซิงก์ข้อมูล พอร์ตจำลอง และโหวตหุ้น (#/member)", "สมัครด้วยอีเมลเพื่อซิงก์ข้อมูลข้ามเครื่อง ลบบัญชีเองได้ทุกเมื่อ (พอร์ตเป็นข้อมูลสมมติ ไม่เชื่อมโบรกเกอร์หรือราคาตลาดจริง)"]] : []),
      ["Research Evolution", "เทียบบทวิเคราะห์ CPALL ฉบับ พ.ค. กับ พ.ย. 2569"],
      ["คำนวณงบซื้อหุ้น", "ผู้ใช้กรอกราคาเองพร้อมคำนวณค่าธรรมเนียม"],
      ["ขั้นตอนเปิดบัญชี", "เช็กลิสต์และลิงก์ช่องทางทางการ ไม่ได้เปิดบัญชีแทน"],
      ["มีอะไรใหม่ตั้งแต่ครั้งก่อน", "แสดงที่หน้าแรก ไม่ส่งแจ้งเตือน"],
      ...(lineInfo.ready ? [["LINE OA", "ถามได้ใน LINE ใช้ Research Engine เดียวกับเว็บ"]] : []),
      ["MCP สำหรับ AI ตัวอื่น", "ค้นเอกสาร ดึงการ์ด ข่าวล่าสุด และถาม ที่ /api/mcp"],
      ["สถิติการใช้งานจริง (#/stats)", "Dashboard เส้นทางการเรียนรู้ 3 ขั้นแบบไม่ระบุตัวตน พร้อมตัวกรอง 7 วัน / 30 วัน / สะสมทั้งหมด"]]),
    group("เบื้องหลังระบบและคุณภาพ", "actual", [
      ["คลังความรู้ Vector + Fallback", "Supabase pgvector พร้อมไฟล์ JSON สำรองอัตโนมัติ"],
      ["ดึงเอกสารและเก็บเวอร์ชันอัตโนมัติ", "สแกนตามตารางและเก็บเวอร์ชัน PDF (SHA-256) + รายงานคุณภาพลงพื้นที่แยกจากฐานเว็บจริง"],
      ["การค้นและชุดประเมิน 102 ข้อ", "Period-aware rerank (MRR 0.829), ถามต่อหลายตา และชุดประเมิน 102 ข้อครอบคลุมทั้ง 5 บริษัท"],
      ["วัดผลต่อเนื่อง", "บันทึกแนวโน้มคุณภาพตามตารางอัตโนมัติ พร้อมชุด unit test 477 ข้อผ่านทั้งหมด"]]),
    ...(pilotAvailable ? [group("สภาพแวดล้อมทดสอบ (เฉพาะ Preview)", "forecast", [
      ["I3 คิวตรวจและอนุมัติ (#/review)", "แยกฐาน Staging + บทบาท drafter → reviewer → publisher พร้อมประวัติ audit"],
      ["P2–P3 Staging Pilot (#/demo/*)", "เชื่อมต่อฐานทดสอบ Staging สำหรับทดลองเส้นทาง"]])] : []),
    ...(lineInfo.ready ? [] : [group("พร้อมแล้ว รอเชื่อมบัญชี", "forecast", [["LINE OA", "ระบบตอบแชตพร้อม รอบัญชี LINE ของทีม"]])]),
    group("ขอบเขตที่ยังไม่รองรับในเวอร์ชันนี้", "risk", [
      ...(!memberAvailable ? [["Login / สมาชิกและเก็บข้อมูลข้ามเครื่อง", "ปิดอยู่บนสภาพแวดล้อมนี้"]] : []),
      ["เชื่อมบัญชีซื้อขายหรือพอร์ตจริง", "มีเฉพาะพอร์ตสมมติเพื่อฝึกคิด"],
      ["ราคาหุ้นสดแบบเรียลไทม์"],
      ["ส่งแจ้งเตือนทางอีเมลหรือ LINE อัตโนมัติ"],
      ["บริษัทอื่นนอกจาก 5 บริษัทนี้ (โหวตเสนอเพิ่มได้ที่หน้าสมาชิก)"]]),
    nextButton("#/", "กลับไปลองใช้"));
}

async function linePage() {
  const info = (await getJSON("/api/line")).body || {};
  const status = info.ready
    ? el("div", { class: "panel" }, el("p", { class: "live-flag" }, "ใช้ได้จริงแล้ว"),
        el("p", {}, "ถามเรื่อง CPALL, ADVANC, BJC, OSP หรือ MINT ใน LINE ได้เลย (พิมพ์ชื่อแบรนด์หรือชื่อหุ้นในคำถาม) ใช้ Research Engine ตัวเดียวกับเว็บ ตอบพร้อมเลขหน้า และไม่แนะนำซื้อขาย"),
        info.addUrl ? el("div", { class: "actions" }, el("a", { class: "button", href: info.addUrl, target: "_blank", rel: "noopener noreferrer" }, "เพิ่มเพื่อน LINE หุ้นใกล้ตัว ↗")) : null)
    : el("div", { class: "panel" }, el("p", { class: "mock-flag" }, "กำลังเปิดใช้"),
        el("p", {}, "ระบบตอบแชต LINE พร้อมแล้ว รอเชื่อมบัญชี LINE Official Account ของทีม"));
  page("หุ้นใกล้ตัวบน LINE", "ถามใน LINE ได้เหมือนบนเว็บ คำถามส่งไปให้ AI ตอบจากรายงาน ระบบไม่เก็บข้อความแชต",
    status,
    el("p", { class: "note" }, "ตัวอย่างหน้าตาแชต:"),
    el("div", { class: "phone", role: "img", "aria-label": "ภาพจำลองแชต LINE ระหว่างผู้ใช้กับหุ้นใกล้ตัว" },
      el("p", { class: "oa" }, "หุ้นใกล้ตัว × Trinity"),
      el("p", { class: "bubble me" }, "7-Eleven เป็นของบริษัทอะไร"),
      el("p", { class: "bubble" }, "7-Eleven ในไทยดำเนินงานโดย ซีพี ออลล์ (CPALL) ดูการ์ดสรุปธุรกิจ ผลจริง ประมาณการ และความเสี่ยงได้ที่นี่ ↓"),
      el("p", { class: "bubble" }, "การ์ด CPALL อ้างอิง One Report 2568 หน้า 140 และบทวิเคราะห์ Trinity"),
      el("p", { class: "bubble me" }, "SSSG คืออะไร"),
      el("p", { class: "bubble" }, "การเติบโตของยอดขายในสาขาเดิม (บทเรียน: อ่านความเสี่ยงในรายงาน)")),
    nextButton("#/", "กลับไปลองบนเว็บ"));
}

// ---------- MCP: ให้ AI ตัวอื่นใช้ Research Engine เดียวกับเว็บ ----------
function mcpPage() {
  const url = `${location.origin}/api/mcp`;
  const tools = [
    ["search_cpall_documents", "ค้นข้อความจาก One Report และบทวิเคราะห์ Trinity ของ 5 บริษัท (ระบุ company หรือให้ระบบดูจากคำค้น) พร้อมเลขหน้าและลิงก์ต้นฉบับ"],
    ["get_research_card", "ดึง Research Card ที่ทีมตรวจแล้ว ทุกข้อมีที่มา"],
    ["get_cpall_announcements", "ข่าวแจ้งตลาดหลักทรัพย์ล่าสุดของ CP ALL ดึงจากเว็บบริษัทอัตโนมัติ พร้อมลิงก์ PDF"],
    ["ask_cpall", "ถามเหมือนหน้า ถาม AI: ตอบจากเอกสารพร้อมที่มา บอกคำแนะนำและราคาเป้าหมายของ Trinity ได้ แต่ไม่บอกว่าผู้ใช้ควรซื้อหรือขาย"]];
  page("หุ้นใกล้ตัวสำหรับ AI ตัวอื่น (MCP)", "MCP คือช่องเชื่อมมาตรฐานที่ให้ผู้ช่วย AI เช่น Claude หรือ ChatGPT ต่อเข้ามาใช้ Research Engine ของเราได้ ใช้กฎเดียวกับเว็บ",
    el("div", { class: "panel" }, el("p", { class: "live-flag" }, "ใช้ได้จริงแล้ว"),
      el("p", {}, "ที่อยู่สำหรับเชื่อม (Streamable HTTP):"),
      el("p", {}, el("code", { class: "mcp-url" }, url)),
      el("h2", {}, "เครื่องมือที่มี"),
      el("ul", { class: "items" }, tools.map(([name, why]) => el("li", {}, el("code", {}, name), " — ", why)))),
    el("div", { class: "box forecast" }, el("h3", {}, "ลองต่อกับ Claude"),
      el("ol", {}, el("li", {}, "เปิด Settings → Connectors → Add custom connector"),
        el("li", {}, "วางที่อยู่ด้านบน แล้วกดเพิ่ม"),
        el("li", {}, "ถามเช่น \"ใช้หุ้นใกล้ตัวหาว่า SSSG ของ CPALL ปี 2569 เป็นอย่างไร\""))),
    el("p", { class: "note" }, "ไม่ต้องล็อกอิน ข้อมูลเป็นเอกสารสาธารณะ จำกัดจำนวนครั้งต่อเครือข่ายเหมือนเว็บ ระบบไม่เก็บข้อความที่ส่งมา เว็บและ LINE ยังเรียก Gemini API ตามเดิม"),
    nextButton("#/vision", "กลับไปฟีเจอร์ทั้งหมด"));
}

// ---------- router ----------
function renderSteps(hash) {
  // which menu entry a page belongs to: brands (home + company pages), learn, ask, practice, my space
  // secondary pages (tools, services, about) belong to no tab, so no tab lights up there (UXS-01)
  const at = /^#\/(onboarding|home|card|evolution)/.test(hash) || hash === "#/" || hash === "" ? "#/"
    : /^#\/(quiz|flashcards|basics)/.test(hash) ? "#/learn"
    : /^#\/(budget|start|services|status|vision|line|mcp|stats|demo)/.test(hash) ? "" : hash;
  const key = at === "#/" ? "#/" : (at.match(/^#\/[a-z]+/) || [""])[0];
  document.body.dataset.route = (hash.match(/^#\/([a-z]+)/) || [, "home"])[1];
  document.querySelectorAll("[data-nav]").forEach(a => {
    if (a.dataset.nav === key) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  });
  // the centre "ask" button asks about the company on screen, when there is one
  const co = (hash.match(/^#\/(?:card|ask|evolution)\/([a-z]+)/) || [])[1];
  const ask = document.getElementById("bn-ask");
  if (ask) ask.setAttribute("href", co ? `#/ask/${co}` : "#/ask");
}

let routeVersion = 0;
let routeAbort = null;
function route() {
  routeVersion++;
  if (routeAbort) routeAbort.abort();
  routeAbort = typeof AbortController !== "undefined" ? new AbortController() : null;
  const hash = location.hash || "#/";
  delete document.body.dataset.welcome;
  renderSteps(hash);
  const parts = hash.slice(2).split("/");
  const pages = {
    "": home, card: () => cardPage(parts[1] || "cpall", parts[2]), ask: () => askPage(parts[1]),
    learn: () => parts[1] ? lessonPage(parts[1]) : learnList(), quiz: quizPage, flashcards: flashcardPage, workspace: workspacePage, evolution: evolutionPage, start: startPage, budget: budgetPage,
    services: servicesPage, stats: statsPage, line: linePage, mcp: mcpPage,
    practice: () => parts[1] ? practicePage(parts[1]) : practiceList(),
    status: statusPage,
    vision: visionPage,
    basics: () => basicsPage(parts[1]),
    onboarding: () => (typeof onboardingPage === "undefined" ? home() : onboardingPage()),
    guide: () => (typeof guidePage === "undefined" ? home() : guidePage(parts[1])),
    member: () => (typeof memberPage === "function" ? memberPage(parts[1]) : home()),
    review: () => (typeof reviewPage === "undefined" ? home() : reviewPage()),
    demo: () => (typeof P3_PAGES !== "undefined" && P3_PAGES[parts[1]] ? P3_PAGES[parts[1]]()
      : typeof P2_PAGES !== "undefined" && P2_PAGES[parts[1]] ? P2_PAGES[parts[1]]()
      : typeof DEMO_PAGES !== "undefined" && DEMO_PAGES[parts[1]] ? DEMO_PAGES[parts[1]]() : visionPage()),
  };
  const shown = (pages[parts[0]] || home)();
  // Update the guide link and open a tour only when it was requested.
  if (typeof guideAfterRoute !== "undefined") Promise.resolve(shown).then(() => { if ((location.hash || "#/") === hash) guideAfterRoute(hash); });
  return shown;
}

session();
document.getElementById("bn-ask")?.addEventListener("click", e => {
  const co = (location.hash.match(/^#\/card\/([a-z]+)/) || [])[1];
  if (co && sheetMedia.matches) { e.preventDefault(); openAskSheet(co); }
});
window.addEventListener("hashchange", route);
route();
