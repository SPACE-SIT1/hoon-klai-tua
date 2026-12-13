import { html, render, useState, useEffect, useRef } from "/ui/lib.js";

// Presentation only: which shelf a company sits on, its logo plate and tint. Facts come from /api/brands.
const CO_UI = {
  cpall: { cat: "store", tint: "#e5f1eb", short: "บมจ. ซีพี ออลล์" },
  advanc: { cat: "mobile", tint: "#eef5dd", short: "บมจ. แอดวานซ์ อินโฟร์ เซอร์วิส" },
  bjc: { cat: "mall", tint: "#eaf3d7", short: "บมจ. เบอร์ลี่ ยุคเกอร์", square: true },
  osp: { cat: "drink", tint: "#fff4c8", short: "บมจ. โอสถสภา", square: true },
  mint: { cat: "food", tint: "#fdeaea", short: "บมจ. ไมเนอร์ อินเตอร์เนชั่นแนล" },
};
const CATS = [
  { id: "all", label: "ทั้งหมด", icon: "M4 4h6.5v6.5H4zM13.5 4H20v6.5h-6.5zM4 13.5h6.5V20H4zM13.5 13.5H20V20h-6.5z" },
  { id: "store", label: "ร้านสะดวกซื้อ", icon: "M4 9l1.5-5h13L20 9M4 9h16v1.5a2.7 2.7 0 01-5.3 0 2.7 2.7 0 01-5.4 0 2.7 2.7 0 01-5.3 0zM5.5 12.5V20h13v-7.5M10 20v-4.5h4V20" },
  { id: "mobile", label: "มือถือและเน็ต", icon: "M8.5 2.5h7a1.5 1.5 0 011.5 1.5v16a1.5 1.5 0 01-1.5 1.5h-7A1.5 1.5 0 017 20V4a1.5 1.5 0 011.5-1.5zM11 18.5h2" },
  { id: "mall", label: "ห้างและช้อปปิ้ง", icon: "M5 8h14l-1 12.5H6zM9 10V6.5a3 3 0 016 0V10" },
  { id: "drink", label: "เครื่องดื่ม", icon: "M10 2.5h4v3l1.5 2.5V20a1.5 1.5 0 01-1.5 1.5h-4A1.5 1.5 0 018.5 20V8L10 5.5zM8.5 11h7v5h-7" },
  { id: "food", label: "ร้านอาหาร", icon: "M7.5 10.5a4.5 4.5 0 119 0M6.5 10.5h11L12 21.5z" },
];
const ASK_PREFILL = "hkt-ask-prefill";

const norm = s => String(s || "").normalize("NFC").toLowerCase().replace(/[\s\-_.']+/g, "");
const Icon = ({ d, cls = "ic" }) => html`<svg class=${cls} viewBox="0 0 24 24" aria-hidden="true"><path d=${d} /></svg>`;
const ICON_SEARCH = "M10.5 4a6.5 6.5 0 110 13 6.5 6.5 0 010-13zM15.5 15.5L21 21";
const ICON_CHAT = "M4 5.5h16v11H10l-5 4v-4H4z";
const ICON_ARROW = "M5 12h14M13 6l6 6-6 6";
const ICON_BOOKMARK = "M6.5 3.5h11v17l-5.5-4-5.5 4z";

function mainBrand(co) { return Object.keys(co.brands)[0]; }

// Suggestions for what was typed: brands first, then companies/tickers, then "ask the reports".
export function suggest(directory, query) {
  const q = norm(query);
  if (!q) return [];
  const hits = [];
  for (const co of directory) {
    for (const [brand, aliases] of Object.entries(co.brands)) {
      const keys = [brand, ...aliases].map(norm);
      if (keys.some(k => k.includes(q))) {
        const op = co.operators.find(o => o.brands.includes(brand));
        hits.push({ kind: "brand", co, brand, op, rank: keys.some(k => k.startsWith(q)) ? 0 : 1 });
      }
    }
    if ([co.ticker, ...co.names].map(norm).some(k => k.includes(q))) hits.push({ kind: "company", co, rank: 0 });
  }
  hits.sort((a, b) => a.rank - b.rank);
  return hits.slice(0, 6);
}

function Logo({ co, size }) {
  const ui = CO_UI[co.companyId] || {};
  const [broken, setBroken] = useState(false);
  return html`<span class=${"plate" + (ui.square && !broken ? " sq" : "") + (size ? " " + size : "")}>
    ${broken ? html`<b class="plate-name">${mainBrand(co)}</b>`
      : html`<img src=${`/img/brands/${co.companyId}.png`} alt=${mainBrand(co)} loading="lazy" onError=${() => setBroken(true)} />`}
  </span>`;
}

function changeClass(change) {
  const c = String(change || "").trim();
  return /^[+▲]/.test(c) ? "chg up" : /^[−\-▼]/.test(c) ? "chg dn" : "chg";
}

function Search({ directory, deps }) {
  const [q, setQ] = useState("");
  const [open, setOpen] = useState(false);
  const [at, setAt] = useState(0);
  const [miss, setMiss] = useState(false);
  const box = useRef(null);
  const form = useRef(null);
  useEffect(() => {
    const away = e => { if (form.current && !form.current.contains(e.target)) setOpen(false); };
    document.addEventListener("pointerdown", away);
    return () => document.removeEventListener("pointerdown", away);
  }, []);
  const items = suggest(directory, q);
  const rows = q.trim() ? [...items, { kind: "ask", co: items[0] && items[0].co }] : [];

  function go(row) {
    if (!row) return;
    if (row.kind === "ask") {
      sessionStorage.setItem(ASK_PREFILL, q.trim().slice(0, 300));
      location.hash = row.co ? `#/ask/${row.co.companyId}` : "#/ask";
      return;
    }
    deps.getJSON(`/api/search?q=${encodeURIComponent(q.trim() || row.co.ticker)}&sessionId=${deps.session()}`);
    location.hash = `#/card/${row.co.companyId}`;
  }
  function submit(e) {
    e.preventDefault();
    if (!q.trim()) { box.current && box.current.focus(); return; }
    if (items.length) go(open ? rows[at] : items[0]);
    else { setMiss(true); setOpen(true); }
  }
  function key(e) {
    if (!rows.length) return;
    if (e.key === "ArrowDown") { e.preventDefault(); setOpen(true); setAt((at + 1) % rows.length); }
    else if (e.key === "ArrowUp") { e.preventDefault(); setAt((at - 1 + rows.length) % rows.length); }
    else if (e.key === "Escape") setOpen(false);
  }
  const label = row => row.kind === "brand"
    ? html`<span class="t"><b>${row.brand}</b><small>${row.op ? `ดำเนินงานโดย ${row.op.ticker} ในกลุ่ม ${row.co.ticker}` : `เป็นธุรกิจของ ${CO_UI[row.co.companyId]?.short || row.co.name}`}</small></span>`
    : row.kind === "company" ? html`<span class="t"><b>${row.co.name}</b><small>หุ้น ${row.co.ticker}</small></span>`
    : html`<span class="t"><b>${q.trim()}</b><small>ถามจากรายงานด้วย AI · ตอบพร้อมเลขหน้า</small></span>`;

  return html`<form ref=${form} class="search1" role="search" onSubmit=${submit} onFocusout=${e => { if (!e.currentTarget.contains(e.relatedTarget)) setOpen(false); }}>
    <${Icon} d=${ICON_SEARCH} cls="lead-ic" />
    <input ref=${box} type="search" value=${q} maxlength="100" autocomplete="off"
      placeholder=${matchMedia("(max-width: 52rem)").matches ? "เช่น เซเว่น, AIS, CPALL" : "ค้นหาแบรนด์ สินค้า บริษัท หรือชื่อหุ้น"} aria-label="ค้นหาแบรนด์ สินค้า บริษัท หรือชื่อหุ้น"
      role="combobox" aria-expanded=${open && rows.length ? "true" : "false"} aria-controls="search-list"
      aria-activedescendant=${open && rows.length ? `sr-${at}` : null}
      onInput=${e => { setQ(e.target.value); setAt(0); setMiss(false); setOpen(true); }} onKeyDown=${key} onFocus=${() => setOpen(true)} />
    <button type="submit">ค้นหา</button>
    ${open && rows.length ? html`<div class="dd" id="search-list" role="listbox" aria-label="ผลการค้นหา">
      ${miss ? html`<p class="dd-miss">ยังไม่มีบริษัทนี้ ตอนนี้มี 5 บริษัท ลองถามจากรายงานแทนได้</p>` : null}
      ${rows.map((row, i) => html`<button type="button" id=${`sr-${i}`} role="option" aria-selected=${i === at ? "true" : "false"}
          class=${"it" + (i === at ? " on" : "")} onMouseEnter=${() => setAt(i)} onClick=${() => go(row)}>
        ${row.kind === "ask" ? html`<span class="ic-c"><${Icon} d=${ICON_CHAT} /></span>`
          : row.kind === "brand" && row.brand === mainBrand(row.co) ? html`<${Logo} co=${row.co} size="xs" />`
          : html`<span class="ic-c"><${Icon} d=${CATS.find(c => c.id === (CO_UI[row.co.companyId] || {}).cat)?.icon || CATS[0].icon} /></span>`}
        ${label(row)}
        ${row.kind !== "ask" ? html`<span class="tk">${row.co.ticker}</span>` : null}
      </button>`)}
    </div>` : null}
  </form>`;
}

function BrandCard({ co }) {
  const ui = CO_UI[co.companyId] || {};
  const [on, setOn] = useState(() => {
    try { return (JSON.parse(localStorage.getItem("hkt-watch")) || []).includes(co.companyId); } catch (_) { return false; }
  });
  function toggle(e) {
    e.preventDefault(); e.stopPropagation();
    let list = [];
    try { list = JSON.parse(localStorage.getItem("hkt-watch")) || []; } catch (_) { list = []; }
    if (!Array.isArray(list)) list = [];
    const next = list.includes(co.companyId) ? list.filter(x => x !== co.companyId) : [...list, co.companyId];
    localStorage.setItem("hkt-watch", JSON.stringify(next));
    setOn(next.includes(co.companyId));
  }
  const f = co.figure;
  return html`<a class="bc" href=${`#/card/${co.companyId}`}>
    <div class="pic" style=${`background:${ui.tint || "#f3f3f8"}`}>
      <button type="button" class=${"follow" + (on ? " on" : "")} aria-pressed=${on ? "true" : "false"}
        aria-label=${on ? `ติดตาม ${co.ticker} อยู่ กดเพื่อเลิกติดตาม` : `ติดตาม ${co.ticker}`} onClick=${toggle}><${Icon} d=${ICON_BOOKMARK} /><span>${on ? "ติดตามอยู่" : "ติดตาม"}</span></button>
      <${Logo} co=${co} />
    </div>
    <h3>${mainBrand(co)}</h3>
    <div class="co">${ui.short || co.name} · ${co.ticker}</div>
    ${f ? html`<div class="fig"><span class="fl">${f.label}${/ปี \d{4}/.test(f.label) ? "" : ` ${f.period}`}</span><span class="fv"><b>${f.value}</b> ${f.unit} ${f.change ? html`<span class=${changeClass(f.change)}>${f.change}</span>` : null}</span></div>` : null}
  </a>`;
}

// Start answering on the home page: the draft is saved as the first answer of the existing exercise and the exercise opens with it
const TEASER_ID = "cpall-1q26-profit";
function Teaser() {
  const [text, setText] = useState("");
  function start(e) {
    e.preventDefault();
    const draft = text.trim();
    if (draft) {
      try {
        const key = `hkt-practice-${TEASER_ID}`;
        const saved = JSON.parse(sessionStorage.getItem(key)) || {};
        sessionStorage.setItem(key, JSON.stringify({ first: { ...(saved.first || {}), conclusion: draft.slice(0, 600) },
          revised: null, rubric: {}, stage: "answer", pre: saved.pre }));
      } catch (_) { /* start without the draft */ }
    }
    location.hash = `#/practice/${TEASER_ID}`;
  }
  return html`<form class="teaser" onSubmit=${start}>
    <span class="k">CPALL · ไตรมาส 1/2569 · ใช้เวลาราว 3 นาที</span>
    <strong id="tz-q">ยอดขายโต 5.5% แต่กำไรโต 20.2% คุณคิดว่าเพราะอะไร</strong>
    <textarea rows="2" maxlength="600" aria-labelledby="tz-q" placeholder="พิมพ์ความคิดสั้น ๆ ตรงนี้ได้เลย" value=${text} onInput=${e => setText(e.target.value)}></textarea>
    <span class="tz-act"><button type="submit">${text.trim() ? "ตอบแล้วดูเหตุผลนักวิเคราะห์" : "เริ่มคิด"}</button>
      <a href=${`#/practice/${TEASER_ID}`}>ดูโจทย์เต็ม</a></span>
  </form>`;
}

function Slot({ node }) {
  const ref = useRef(null);
  useEffect(() => { if (node && ref.current) ref.current.replaceChildren(node); }, [node]);
  return html`<div ref=${ref}></div>`;
}

function Next({ step, line, directory }) {
  if (!step) return null;
  const co = step.co && directory.find(d => d.companyId === step.co);
  return html`<section class=${"next3" + (step.teaser ? " has-form" : "")} aria-label="ขั้นต่อไป">
    <div class="n-text">
      <p class="k">${step.k}</p>
      ${step.teaser ? null : html`<h2>${step.t}</h2>${step.why ? html`<p class="why">${step.why}</p>` : null}`}
      ${step.teaser ? html`<h2>${step.t}</h2><p class="why">${step.why}</p>` : null}
      ${step.teaser ? null : html`<a class="button yellow" href=${step.href}>${step.label}<${Icon} d=${ICON_ARROW} /></a>`}
      ${line ? html`<p class="mine">${line} · <a href="#/onboarding">เปลี่ยนคำตอบ</a></p>` : null}
    </div>
    ${step.teaser ? html`<${Teaser} />` : html`<div class="n-art" aria-hidden="true">
      ${co ? html`<${Logo} co=${co} size="lg" />` : html`<span class="n-ic">${step.icon || html`<${Icon} d=${ICON_ARROW} />`}</span>`}
      <span class="n-tri"></span></div>`}
  </section>`;
}

function Home({ deps }) {
  const [directory, setDirectory] = useState([]);
  const [extras, setExtras] = useState({});
  useEffect(() => {
    deps.getJSON("/api/brands").then(r => setDirectory(r.ok && Array.isArray(r.body) ? r.body : []));
    setExtras({ news: deps.whatsNew(), step: deps.nextStep(), line: deps.profileLine() });
  }, []);

  return html`<div class="home3">
    <section class="hero3">
      <h1>หุ้นอยู่ใกล้กว่าที่คิด</h1>
      <p class="lead">พิมพ์ชื่อแบรนด์ที่คุณใช้ทุกวัน แล้วดูว่าบริษัทเบื้องหลังทำเงินอย่างไร ทุกตัวเลขมีเลขหน้าจากรายงานจริงให้เปิดตรวจ</p>
      <${Search} directory=${directory} deps=${deps} />
      <p class="trust3">ข้อมูลจาก One Report ปี 2568 และบทวิเคราะห์ Trinity · ไม่ต้องสมัครสมาชิก · ไม่แนะนำซื้อขาย</p>
    </section>

    <${Next} step=${extras.step} line=${extras.line} directory=${directory} />

    <section class="brand-grid3" aria-label="แบรนด์">
      ${directory.length ? directory.map(co => html`<${BrandCard} key=${co.companyId} co=${co} />`)
        : html`<p class="note">กำลังโหลดแบรนด์…</p>`}
    </section>
    <p class="fig-note">ตัวเลขบนการ์ดคือกำไรสุทธิปี 2568 จาก One Report ของแต่ละบริษัท ชื่อกำไรต่างกันเล็กน้อยตามที่บริษัทรายงาน เช่น BJC ใช้กำไรส่วนที่เป็นของผู้ถือหุ้นบริษัท และ MINT ใช้กำไรสุทธิจากการดำเนินงาน</p>

    <${Slot} node=${extras.news} />
  </div>`;
}

export function renderHome(container, deps) {
  // a fresh mount point each time: other pages replace the container's children behind Preact's back
  const mount = document.createElement("div");
  container.replaceChildren(mount);
  render(html`<${Home} deps=${deps} />`, mount);
}
