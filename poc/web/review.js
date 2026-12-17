// I3 Staging Review Admin UI (#/review): isolated to Preview when I3_ENABLED=1.
const I3_STORAGE_KEY = "hoon_i3_session";

function i3ReadSession() {
  try { return JSON.parse(sessionStorage.getItem(I3_STORAGE_KEY) || "null"); }
  catch { return null; }
}

function i3SaveSession(sess) {
  if (sess) sessionStorage.setItem(I3_STORAGE_KEY, JSON.stringify(sess));
  else sessionStorage.removeItem(I3_STORAGE_KEY);
}

async function i3Rpc(cfg, token, fn, body = {}) {
  const res = await fetch(`${cfg.url}/rest/v1/rpc/${fn}`, {
    method: "POST",
    headers: {
      "apikey": cfg.anonKey,
      "Authorization": `Bearer ${token}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify(body),
  });
  const text = await res.text();
  let data = null;
  try { data = text ? JSON.parse(text) : null; } catch { data = null; }
  if (!res.ok) throw new Error((data && (data.message || data.error_description)) || `HTTP ${res.status}`);
  return data;
}

async function i3Login(cfg, email, password) {
  const res = await fetch(`${cfg.url}/auth/v1/token?grant_type=password`, {
    method: "POST",
    headers: { "apikey": cfg.anonKey, "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  const data = await res.json();
  if (!res.ok || !data.access_token) throw new Error(data.error_description || data.msg || "เข้าสู่ระบบไม่สำเร็จ");
  return { token: data.access_token, email: (data.user && data.user.email) || email };
}

function i3StatusLabel(status) {
  return ({
    draft: "ร่าง",
    pending_review: "รอตรวจ",
    returned: "ส่งกลับแก้ไข",
    approved: "อนุมัติแล้ว",
    published: "เผยแพร่แล้ว",
    needs_review: "ต้องตรวจใหม่ (เอกสารเปลี่ยน)",
  })[status] || status;
}

async function reviewPage() {
  const box = el("div", {}, el("p", { class: "status" }, "กำลังตรวจสอบการตั้งค่า I3 Staging…"));
  page("คิวตรวจและอนุมัติข้อมูล (I3 Staging)",
    "ระบบตรวจทานรายข้อสำหรับทีม Trinity (ใช้งานเฉพาะ Staging Preview — ไม่กระทบข้อมูลเว็บจริง)", box);

  let cfg = null;
  try {
    const res = await fetch("/api/i3/config");
    if (res.ok) cfg = await res.json();
  } catch { cfg = null; }

  if (!cfg || !cfg.url || !cfg.anonKey) {
    box.replaceChildren(el("div", { class: "panel" },
      el("p", { class: "badge warn" }, "ปิดใช้งานในสภาพแวดล้อมนี้"),
      el("p", {}, "หน้าตรวจและอนุมัติ (I3) เปิดใช้งานเฉพาะบน Vercel Preview ที่ตั้งค่า I3_ENABLED=1 และแยกฐาน staging แล้วเท่านั้น")));
    return;
  }

  let filterStatus = "all";

  function renderLogin(errMsg = "") {
    const email = el("input", { type: "email", id: "i3-email", required: true, autocomplete: "username", placeholder: "reviewer@trinity.staging.test" });
    const pass = el("input", { type: "password", id: "i3-pass", required: true, autocomplete: "current-password" });
    const status = el("p", { class: "status", role: "status" }, errMsg);
    const btn = el("button", { type: "submit" }, "เข้าสู่ระบบ Staging");
    box.replaceChildren(el("form", {
      class: "panel",
      onsubmit: async e => {
        e.preventDefault();
        btn.disabled = true;
        status.textContent = "กำลังยืนยันตัวตน…";
        try {
          const sess = await i3Login(cfg, email.value.trim(), pass.value);
          i3SaveSession(sess);
          await loadDashboard();
        } catch (err) {
          status.textContent = err.message;
          btn.disabled = false;
        }
      },
    },
      el("h2", {}, "เข้าสู่ระบบผู้ตรวจ (Supabase Staging)"),
      el("label", { for: "i3-email" }, "อีเมล"), email,
      el("label", { for: "i3-pass" }, "รหัสผ่าน"), pass,
      status,
      el("div", { class: "actions" }, btn)));
  }

  async function loadDashboard() {
    const sess = i3ReadSession();
    if (!sess || !sess.token) return renderLogin();
    box.replaceChildren(el("p", { class: "status" }, "กำลังโหลดข้อมูลคิวตรวจ…"));
    let user, sources, queue;
    try {
      [user, sources, queue] = await Promise.all([
        i3Rpc(cfg, sess.token, "i3_current_user"),
        i3Rpc(cfg, sess.token, "i3_source_list"),
        i3Rpc(cfg, sess.token, "i3_queue"),
      ]);
    } catch (err) {
      i3SaveSession(null);
      return renderLogin(`เซสชันหมดอายุหรือไม่มีสิทธิ์: ${err.message}`);
    }

    const roles = Array.isArray(user && user.roles) ? user.roles : [];
    const isDrafter = roles.includes("drafter");
    const isReviewer = roles.includes("reviewer");
    const isPublisher = roles.includes("publisher");
    const actionStatus = el("p", { class: "status", role: "status" });

    async function runAction(label, fn, args) {
      actionStatus.textContent = `กำลัง${label}…`;
      try {
        await i3Rpc(cfg, sess.token, fn, args);
        await loadDashboard();
      } catch (err) {
        actionStatus.textContent = `ไม่สำเร็จ: ${err.message}`;
      }
    }

    const headerPanel = el("div", { class: "panel" },
      el("p", {}, el("strong", {}, "บัญชี: "), sess.email || user.user_id, " · ",
        el("strong", {}, "บทบาท: "), roles.length ? roles.join(", ") : "ไม่มีสิทธิ์"),
      !roles.length ? el("p", { class: "badge warn" }, "บัญชีนี้ยังไม่ได้รับบทบาทใน i3_members") : null,
      el("div", { class: "actions" },
        el("button", { type: "button", class: "secondary", onclick: () => { i3SaveSession(null); renderLogin(); } }, "ออกจากระบบ"),
        el("button", { type: "button", class: "secondary", onclick: () => loadDashboard() }, "รีเฟรชคิว")));

    let createPanel = null;
    if (isDrafter && Array.isArray(sources) && sources.length) {
      const sel = el("select", { id: "i3-src" }, sources.map(s =>
        el("option", { value: s.source_id }, `${s.company_id.toUpperCase()} · ${s.source_id} (1–${s.page_count} หน้า)`)));
      const pageInput = el("input", { type: "number", id: "i3-page", min: "1", value: "1", required: true });
      const bodyInput = el("textarea", { id: "i3-body", rows: "3", maxlength: "10000", required: true, placeholder: "ข้อความหรือข้อเท็จจริงที่ถอดจากหน้า PDF…" });
      createPanel = el("form", {
        class: "panel",
        onsubmit: e => {
          e.preventDefault();
          runAction("สร้างรายการร่าง", "i3_create", {
            p_source_id: sel.value,
            p_page: Number(pageInput.value),
            p_body: bodyInput.value.trim(),
          });
        },
      },
        el("h2", {}, "สร้างรายการตรวจใหม่ (Drafter)"),
        el("label", { for: "i3-src" }, "เอกสารต้นทาง"), sel,
        el("label", { for: "i3-page" }, "เลขหน้า PDF"), pageInput,
        el("label", { for: "i3-body" }, "ข้อความที่ต้องตรวจ"), bodyInput,
        el("div", { class: "actions" }, el("button", { type: "submit" }, "บันทึกร่าง")));
    }

    const statuses = ["all", "draft", "pending_review", "returned", "approved", "published", "needs_review"];
    const filterBar = el("div", { class: "chips" }, statuses.map(st =>
      el("button", {
        type: "button",
        class: filterStatus === st ? "chip active" : "chip",
        onclick: () => { filterStatus = st; renderQueue(); },
      }, st === "all" ? `ทั้งหมด (${queue.length})` : `${i3StatusLabel(st)} (${queue.filter(q => q.item.status === st).length})`)));

    const queueWrap = el("div", {});

    function renderQueue() {
      const items = filterStatus === "all" ? queue : queue.filter(q => q.item.status === filterStatus);
      if (!items.length) {
        queueWrap.replaceChildren(el("p", { class: "note" }, "ยังไม่มีรายการในสถานะนี้"));
        return;
      }
      queueWrap.replaceChildren(...items.map(entry => {
        const it = entry.item, src = entry.source;
        const hashChanged = it.source_hash !== src.source_hash;
        const historyBox = el("div", {});
        const reviseBox = el("div", {});
        const reasonInput = el("input", { type: "text", placeholder: "เหตุผลเมื่อส่งกลับ (จำเป็น)", maxlength: "1000" });

        return el("div", { class: "panel" },
          el("p", {},
            el("span", { class: (it.status === "approved" || it.status === "published") ? "badge" : "badge warn" }, i3StatusLabel(it.status)),
            " · ", el("strong", {}, src.company_id.toUpperCase()),
            ` · หน้า ${it.page} · rev ${it.revision}`,
            hashChanged ? el("span", { class: "badge warn" }, " เอกสารต้นทางเปลี่ยนเวอร์ชันแล้ว") : null),
          el("p", {}, it.body),
          el("p", { class: "note" },
            el("a", { href: `${src.source_url}#page=${it.page}`, target: "_blank", rel: "noopener" }, `เปิด PDF ต้นฉบับ หน้า ${it.page} ↗`),
            ` · hash: ${it.source_hash.slice(0, 12)}…`,
            it.reviewed_at ? ` · อนุมัติเมื่อ ${it.reviewed_at.slice(0, 19).replace("T", " ")}` : "",
            it.published_at ? ` · เผยแพร่เมื่อ ${it.published_at.slice(0, 19).replace("T", " ")}` : ""),
          el("div", { class: "actions" },
            isDrafter && (it.status === "draft" || it.status === "returned")
              ? el("button", { type: "button", onclick: () => runAction("ส่งตรวจ", "i3_act", { p_item_id: it.id, p_revision: it.revision, p_action: "submit", p_reason: "" }) }, "ส่งตรวจ")
              : null,
            isDrafter && ["draft", "returned", "needs_review"].includes(it.status)
              ? el("button", {
                  type: "button",
                  class: "secondary",
                  onclick: () => {
                    const pIn = el("input", { type: "number", min: "1", max: String(src.page_count), value: String(it.page) });
                    const bIn = el("textarea", { rows: "3" });
                    bIn.value = it.body;
                    reviseBox.replaceChildren(el("form", {
                      class: "box",
                      onsubmit: e => {
                        e.preventDefault();
                        runAction("อัปเดตข้อความ", "i3_revise", {
                          p_item_id: it.id, p_revision: it.revision, p_page: Number(pIn.value), p_body: bIn.value.trim(),
                        });
                      },
                    }, el("label", {}, "หน้า"), pIn, el("label", {}, "ข้อความใหม่"), bIn,
                      el("div", { class: "actions" }, el("button", { type: "submit" }, "บันทึกการแก้ไข"))));
                  },
                }, "แก้ไข / อัปเดตเวอร์ชัน")
              : null,
            isReviewer && it.status === "pending_review"
              ? el("button", { type: "button", onclick: () => runAction("อนุมัติ", "i3_act", { p_item_id: it.id, p_revision: it.revision, p_action: "approve", p_reason: "" }) }, "อนุมัติ")
              : null,
            isPublisher && it.status === "approved"
              ? el("button", { type: "button", onclick: () => runAction("เผยแพร่", "i3_act", { p_item_id: it.id, p_revision: it.revision, p_action: "publish", p_reason: "" }) }, "เผยแพร่")
              : null,
            isReviewer && it.status === "pending_review"
              ? el("button", {
                  type: "button",
                  class: "secondary",
                  onclick: () => {
                    if (!reasonInput.value.trim()) {
                      actionStatus.textContent = "กรุณากรอกเหตุผลก่อนส่งกลับ";
                      reasonInput.focus();
                      return;
                    }
                    runAction("ส่งกลับ", "i3_act", { p_item_id: it.id, p_revision: it.revision, p_action: "return", p_reason: reasonInput.value.trim() });
                  },
                }, "ส่งกลับแก้ไข")
              : null,
            el("button", {
              type: "button",
              class: "secondary",
              onclick: async () => {
                if (historyBox.firstChild) { historyBox.replaceChildren(); return; }
                historyBox.replaceChildren(el("p", { class: "note" }, "กำลังโหลดประวัติ…"));
                try {
                  const events = await i3Rpc(cfg, sess.token, "i3_history", { p_item_id: it.id });
                  historyBox.replaceChildren(el("ul", { class: "items" }, events.map(ev =>
                    el("li", {}, `${ev.created_at.slice(0, 19).replace("T", " ")} · `, el("strong", {}, ev.action),
                      ev.reason ? ` — ${ev.reason}` : ""))));
                } catch (err) {
                  historyBox.replaceChildren(el("p", { class: "note" }, err.message));
                }
              },
            }, "ดูประวัติ")),
          isReviewer && it.status === "pending_review" ? reasonInput : null,
          reviseBox,
          historyBox);
      }));
    }

    renderQueue();
    box.replaceChildren(...[headerPanel, actionStatus, createPanel, el("h2", {}, "รายการในคิวตรวจ"), filterBar, queueWrap].filter(Boolean));
  }

  await loadDashboard();
}
