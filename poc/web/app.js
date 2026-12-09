"use strict";

const openCard = document.getElementById("open-card");
const card = document.getElementById("company-card");
const status = document.getElementById("status");

function addSource(field, source) {
  const url = new URL(source.url);
  if (url.protocol !== "https:") return;
  const parent = document.getElementById(field);
  const link = document.createElement("a");
  link.href = url.href;
  link.target = "_blank";
  link.rel = "noopener noreferrer";
  const page = source.page ? ` หน้า ${source.page}` : "";
  link.textContent = `${source.title} ปี ${source.year}${page}`;
  parent.append(" ", link);
}

openCard.addEventListener("click", async () => {
  if (!card.hidden) {
    card.hidden = true;
    openCard.setAttribute("aria-expanded", "false");
    return;
  }

  openCard.disabled = true;
  status.textContent = "กำลังโหลดการ์ด…";
  try {
    const response = await fetch("/cpall.json");
    if (!response.ok) throw new Error("Card unavailable");
    const data = await response.json();
    for (const field of ["brand", "company", "relationship", "business", "risk", "impact"]) {
      document.getElementById(field).textContent = data[field];
    }
    addSource("relationship", data.riskSource);
    addSource("business", data.businessSource);
    addSource("impact", data.riskSource);
    card.hidden = false;
    openCard.setAttribute("aria-expanded", "true");
    status.textContent = "";
  } catch {
    status.textContent = "เปิดการ์ดไม่ได้ ลองกดอีกครั้ง";
  } finally {
    openCard.disabled = false;
  }
});

const qaForm = document.getElementById("qa-form");
const questionInput = document.getElementById("question");
const askButton = document.getElementById("ask-button");
const qaMessage = document.getElementById("qa-message");
const qaCitations = document.getElementById("qa-citations");

qaForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (askButton.disabled) return;

  const question = questionInput.value.trim();
  qaCitations.replaceChildren();
  qaCitations.hidden = true;
  if (!question || [...question].length > 500) {
    qaMessage.textContent = "กรุณาใส่คำถาม 1–500 ตัวอักษร";
    questionInput.focus();
    return;
  }

  askButton.disabled = true;
  qaForm.setAttribute("aria-busy", "true");
  qaMessage.textContent = "กำลังตอบ… อาจใช้เวลาถึง 2 นาที";
  try {
    const response = await fetch("/api/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ companyId: "ban-klai", question }),
    });
    const data = await response.json();
    if (typeof data.message !== "string") throw new Error("Missing response message");
    qaMessage.textContent = data.message;
    if (response.ok && data.status === "answered" && Array.isArray(data.citations)) {
      for (const { file, version, clause } of data.citations) {
        const citation = document.createElement("li");
        citation.textContent = `${file} ฉบับ ${version} ข้อ ${clause}`;
        qaCitations.append(citation);
      }
      qaCitations.hidden = qaCitations.childElementCount === 0;
    }
  } catch {
    qaMessage.textContent = "เชื่อมต่อระบบถามตอบไม่ได้ กรุณาลองใหม่";
  } finally {
    askButton.disabled = false;
    qaForm.setAttribute("aria-busy", "false");
  }
});
