import { html, render, useState, useEffect, useRef } from "/ui/lib.js";

const BRANDS = [
  { id: "cpall", mark: "CP", name: "7-Eleven", ticker: "CPALL", desc: "ร้านสะดวกซื้อ แม็คโคร โลตัส ธุรกิจค้าปลีกที่คุณแวะทุกวัน" },
  { id: "advanc", mark: "AIS", name: "AIS", ticker: "ADVANC", desc: "เครือข่ายมือถือและอินเทอร์เน็ตบ้าน ที่คุณใช้เติมเงินทุกเดือน" },
  { id: "bjc", mark: "BJ", name: "Big C", ticker: "BJC", desc: "ห้างบิ๊กซีและร้านสินค้าอุปโภคบริโภคใกล้บ้าน" },
  { id: "osp", mark: "OS", name: "M-150", ticker: "OSP", desc: "เครื่องดื่มบำรุงกำลังและเบบี้มายด์ จากโอสถสภา" },
  { id: "mint", mark: "MN", name: "Swensen's", ticker: "MINT", desc: "ไอศกรีมและร้านอาหาร พร้อมโรงแรมทั่วโลกของไมเนอร์" },
];
const QUICK = ["7-Eleven", "AIS", "Big C", "M-150", "Swensen's"];

function Slot({ node }) {
  const ref = useRef(null);
  useEffect(() => { if (node && ref.current) ref.current.replaceChildren(node); }, [node]);
  return html`<div ref=${ref}></div>`;
}

function SearchResult({ state }) {
  if (!state) return null;
  if (state.loading) return html`<div class="search-result" role="status">กำลังค้นหา…</div>`;
  const c = state.company;
  if (!c) {
    return html`<div class="search-result" role="status"><p>ยังไม่มีข้อมูลหุ้นนี้ ตอนนี้รองรับ 5 บริษัท: CPALL (7-Eleven), ADVANC (AIS), BJC (Big C), OSP (M-150) และ MINT (Swensen's)</p></div>`;
  }
  return html`<div class="search-result" role="status">
    ${c.operator
      ? html`<p class="note">${c.matchedBrand} ดำเนินงานโดย ${c.operator.name} (${c.operator.ticker}) ซึ่งจดทะเบียนในตลาดหลักทรัพย์แยกต่างหาก และเป็นบริษัทย่อยที่ CPALL ถือหุ้นรวม ${c.operator.stake} ผลประกอบการจึงรวมอยู่ในงบการเงินรวมของ</p>`
      : c.matchedBrand ? html`<p class="note">${c.matchedBrand} เป็นธุรกิจของ</p>` : null}
    <h2>${c.name} (${c.ticker})</h2>
    ${c.operator ? html`<p class="note">ตอนนี้ยังไม่มีการ์ดของ ${c.operator.ticker} แยกต่างหาก</p>` : null}
    <p class="note">รู้จักแบรนด์ไม่ได้แปลว่าควรซื้อหุ้น ลองอ่านการ์ดเพื่อเข้าใจธุรกิจและความเสี่ยงก่อน</p>
    <p style="margin-top:.7rem"><a class="button" href=${"#/card/" + c.companyId}>อ่าน Research Card →</a></p>
  </div>`;
}

function Home({ deps }) {
  const [q, setQ] = useState("");
  const [state, setState] = useState(null);
  const [extras, setExtras] = useState({});
  useEffect(() => { setExtras({ profile: deps.profileHome(), news: deps.whatsNew() }); }, []);

  async function run(query) {
    const text = query.trim();
    if (!text) return;
    setQ(text);
    setState({ loading: true });
    const result = await deps.getJSON(`/api/search?q=${encodeURIComponent(text)}&sessionId=${deps.session()}`);
    setState({ company: result.ok && result.body && result.body.company });
  }

  return html`<div>
    <section class="hero">
      <h1>เข้าใจหุ้นจากแบรนด์ที่คุณใช้ทุกวัน</h1>
      <p class="lead">พิมพ์ชื่อแบรนด์ บริษัท หรือชื่อย่อหุ้น แล้วอ่านธุรกิจจากรายงานจริง ทุกข้อมูลมีเลขหน้าให้ตรวจ</p>
      <form class="search" onSubmit=${e => { e.preventDefault(); run(q); }}>
        <input type="search" value=${q} onInput=${e => setQ(e.target.value)} maxlength="100"
          placeholder="เช่น 7-Eleven, AIS, Big C, M-150" aria-label="ค้นหาแบรนด์ บริษัท หรือชื่อหุ้น" />
        <button type="submit">ค้นหา</button>
      </form>
      <div class="chips">${QUICK.map(b => html`<button type="button" class="chip" onClick=${() => run(b)}>${b}</button>`)}</div>
      <${SearchResult} state=${state} />
      <div class="trust"><span>มีเลขหน้าอ้างอิง</span><span>ไม่แนะนำซื้อขาย</span><span>ตรวจโดยทีม</span></div>
    </section>

    <div class="section-title"><h2>เลือกบริษัทที่อยากรู้จัก</h2><p class="note">5 บริษัท พร้อมการ์ดวิจัย</p></div>
    <div class="brand-grid">
      ${BRANDS.map(b => html`<a class="brand-card" data-co=${b.id} href=${"#/card/" + b.id}>
        <div class="brand-top"><span class="brand-mark" aria-hidden="true">${b.mark}</span>
          <div><div class="brand-name">${b.name}</div><div class="brand-ticker">${b.ticker}</div></div></div>
        <p class="brand-desc">${b.desc}</p>
        <span class="brand-go">อ่านการ์ดวิจัย →</span>
      </a>`)}
    </div>

    <div class="section-title"><h2>เริ่มเรียนรู้ใน 3 ขั้น</h2></div>
    <div class="steps3">
      <a class="step-card" href="#/card/cpall"><span class="step-n">1</span><div><strong>อ่านการ์ด</strong><span class="d">สรุปธุรกิจ ผลจริง และความเสี่ยง จากรายงานบริษัท</span></div></a>
      <a class="step-card" href="#/ask"><span class="step-n">2</span><div><strong>ถาม AI</strong><span class="d">ถามเพิ่มได้ ตอบพร้อมเลขหน้า ถ้าข้อมูลไม่พอจะบอกตรง ๆ</span></div></a>
      <a class="step-card" href="#/practice"><span class="step-n">3</span><div><strong>ฝึกคิด</strong><span class="d">ลองวิเคราะห์เอง แล้วเทียบกับนักวิเคราะห์</span></div></a>
    </div>

    <${Slot} node=${extras.profile} />
    <${Slot} node=${extras.news} />
  </div>`;
}

export function renderHome(container, deps) {
  // a fresh mount point each time: other pages replace the container's children behind Preact's back
  const mount = document.createElement("div");
  container.replaceChildren(mount);
  render(html`<${Home} deps=${deps} />`, mount);
}
