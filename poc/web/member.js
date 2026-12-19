// Member data uses its own Supabase project and RLS, separate from the P2 pilot.
const MEMBER_SESSION = "hkt-member-session";
const MEMBER_KEYS = ["hkt-watch", "hkt-journal", "hkt-notes", "hkt-flash", "hkt-lessons", "hkt-profile", "hkt-last-sec", "hkt-last-lesson", "hkt-next-lesson", "hkt-last-company"];
let memberConfigPromise;
// Supabase redirects recovery links with a token in the fragment. Remove it from
// the address bar immediately, before the hash router handles it.
let memberRecoveryToken = null;
if (location.hash.startsWith("#access_token=") || location.hash.startsWith("#error=")) {
  const params = new URLSearchParams(location.hash.slice(1));
  let destination = "";
  if (params.get("type") === "recovery" && params.get("access_token")) {
    memberRecoveryToken = params.get("access_token");
    destination = "reset";
  } else if (params.get("type") === "signup" && params.get("access_token")) {
    destination = "confirmed";
  } else if (params.get("error")) {
    destination = "link-error";
  }
  if (destination) history.replaceState(null, "", location.pathname + location.search + "#/member/" + destination);
}
function memberConfig() {
  if (!memberConfigPromise) memberConfigPromise = fetch("/api/member/config").then(r => r.ok ? r.json() : null).catch(() => null);
  return memberConfigPromise;
}
function memberSession() { try { return JSON.parse(sessionStorage.getItem(MEMBER_SESSION) || "null"); } catch { return null; } }
function memberSetSession(s) { if (s) sessionStorage.setItem(MEMBER_SESSION, JSON.stringify(s)); else sessionStorage.removeItem(MEMBER_SESSION); }
function memberErrorMessage(status, data) {
  const code = (data && data.error_code) || "";
  const raw = (data && (data.msg || data.error_description || data.message)) || "";
  if (code === "over_email_send_rate_limit" || status === 429 || /email rate limit/i.test(raw)) return "ระบบส่งอีเมลยืนยันเต็มโควตาชั่วคราว กรุณารอสักครู่แล้วลองใหม่";
  if (code === "invalid_credentials" || /invalid login credentials/i.test(raw)) return "อีเมลหรือรหัสผ่านไม่ถูกต้อง";
  if (code === "email_not_confirmed" || /email not confirmed/i.test(raw)) return "กรุณากดยืนยันลิงก์ในอีเมลก่อนเข้าสู่ระบบ";
  if (code === "user_already_exists" || /already registered/i.test(raw)) return "อีเมลนี้สมัครไว้แล้ว กรุณาเข้าสู่ระบบหรือกดลืมรหัสผ่าน";
  if (code === "same_password" || /different from the old password/i.test(raw)) return "รหัสผ่านใหม่ต้องไม่ซ้ำกับรหัสผ่านเดิม";
  return raw || "เกิดข้อผิดพลาด กรุณาลองอีกครั้ง";
}
async function memberRequest(cfg, path, options = {}) {
  const session = memberSession();
  const headers = { apikey: cfg.anonKey, Accept: "application/json", ...(options.headers || {}) };
  if (session && session.access_token) headers.Authorization = `Bearer ${session.access_token}`;
  if (options.body) headers["Content-Type"] = "application/json";
  let response;
  try { response = await fetch(cfg.url + path, { ...options, headers }); }
  catch (error) {
    if (error.name === "AbortError") throw error;
    throw new Error("เชื่อมต่อไม่สำเร็จ กรุณาตรวจอินเทอร์เน็ตแล้วลองอีกครั้ง");
  }
  if ((response.status === 401 || (response.status === 403 && path === "/auth/v1/user")) && session) { memberSetSession(null); throw new Error("เซสชันหมดอายุ กรุณาเข้าสู่ระบบอีกครั้ง"); }
  const data = response.status === 204 ? null : await response.json().catch(() => null);
  if (!response.ok) throw Object.assign(new Error(memberErrorMessage(response.status, data)), {status:response.status});
  return data;
}
function memberRender(title, ...content) {
  page(title, "ข้อมูลสมาชิกของหุ้นใกล้ตัว ไม่เชื่อมบัญชีซื้อขายของ Trinity", ...content,
    el("div", { class: "panel" },
      el("h2", { style: "margin-top:0" }, "ความเป็นส่วนตัวและผู้ดูแลระบบสมาชิก"),
      el("ul", { class: "items" },
        el("li", {}, "ระบบเก็บเฉพาะอีเมล ข้อมูลพื้นที่ของฉันที่คุณกดบันทึก พอร์ตจำลอง และโหวตหุ้น ไม่เก็บเลขบัญชีซื้อขายหรือข้อมูลการเงินจริง"),
        el("li", {}, "คุณสามารถกดลบบัญชีและข้อมูลทั้งหมดบนระบบออกถาวรได้เองทุกเมื่อจากหน้าสมาชิก (ข้อมูลที่เก็บในเครื่องจะยังอยู่)"),
        el("li", {}, "ผู้ดูแลระบบสมาชิกและข้อมูล: ทีมผู้พัฒนา หุ้นใกล้ตัว (SPACE-SIT1)"))),
    el("div", { class: "note related-links" }, el("a", { href: "#/workspace" }, "พื้นที่ของฉัน"), el("a", { href: "#/member" }, "สมาชิกและซิงก์ข้อมูล"), el("a", { href: "#/member/portfolio" }, "พอร์ตจำลอง"), el("a", { href: "#/member/votes" }, "โหวตหุ้น")));
}
async function memberPage(section) {
  const version = routeVersion;
  const show = (title, ...nodes) => { if (routeVersion === version) memberRender(title, ...nodes); };
  const cfg = await memberConfig();
  if (routeVersion !== version) return;
  if (!cfg) { show("สมาชิก", el("div", {class:"panel"}, "ขณะนี้ยังไม่เปิดใช้งานสมาชิก")); return; }
  if (section === "confirmed") {
    show("ยืนยันอีเมลแล้ว", el("div", {class:"panel"}, el("p", {}, "ยืนยันอีเมลเรียบร้อยแล้ว เข้าสู่ระบบเพื่อใช้งาน"), el("a", {href:"#/member"}, "เข้าสู่ระบบ")));
    return;
  }
  if (section === "link-error") {
    show("ลิงก์ใช้งานไม่ได้", el("div", {class:"panel"}, el("p", {}, "ลิงก์อาจหมดอายุหรือถูกใช้ไปแล้ว หากยืนยันอีเมลแล้วให้เข้าสู่ระบบได้เลย หรือขอลิงก์กู้รหัสผ่านใหม่"), el("a", {href:"#/member"}, "กลับไปเข้าสู่ระบบ")));
    return;
  }
  if (section === "reset") {
    if (!memberRecoveryToken) { show("ตั้งรหัสผ่านใหม่", el("div", {class:"panel"}, "ลิงก์ไม่ถูกต้องหรือหมดอายุ กรุณาขอลิงก์ใหม่จากหน้าเข้าสู่ระบบ")); return; }
    const password = el("input", {type:"password", required:true, minlength:8, autocomplete:"new-password"});
    const status = el("p", {role:"status"});
    const button = el("button", {type:"submit"}, "ตั้งรหัสผ่านใหม่");
    show("ตั้งรหัสผ่านใหม่", el("form", {class:"panel", onsubmit:async e => {
      e.preventDefault(); button.disabled = true;
      try {
        const response = await fetch(cfg.url + "/auth/v1/user", {method:"PUT", headers:{apikey:cfg.anonKey, Authorization:`Bearer ${memberRecoveryToken}`, "Content-Type":"application/json"}, body:JSON.stringify({password:password.value})});
        if (!response.ok) throw new Error("ตั้งรหัสผ่านไม่สำเร็จ ลิงก์อาจหมดอายุ กรุณาขอลิงก์ใหม่");
        memberRecoveryToken = null; memberSetSession(null);
        show("ตั้งรหัสผ่านแล้ว", el("div", {class:"panel"}, el("p", {}, "ใช้รหัสผ่านใหม่เพื่อเข้าสู่ระบบ"), el("a", {href:"#/member"}, "กลับไปเข้าสู่ระบบ")));
      } catch (error) { status.textContent = error.message; button.disabled = false; }
    }}, el("label", {}, "รหัสผ่านใหม่ (อย่างน้อย 8 ตัวอักษร)", password), status, button));
    return;
  }
  const render = async () => {
    if (routeVersion !== version) return;
    const session = memberSession();
    if (!session) {
      const email = el("input", {type:"email", required:true, autocomplete:"email"});
      const password = el("input", {type:"password", required:true, minlength:8, autocomplete:"current-password"});
      const status = el("p", {role:"status"});
      const login = el("button", {type:"submit"}, "เข้าสู่ระบบ");
      const signup = el("button", {type:"button", class:"secondary"}, "สมัครสมาชิก");
      const run = async mode => {
        if (!email.reportValidity() || !password.reportValidity()) return;
        login.disabled = signup.disabled = true; status.textContent = "กำลังดำเนินการ...";
        try {
          const path = mode === "signup" ? "/auth/v1/signup?redirect_to=" + encodeURIComponent(location.origin + location.pathname) : "/auth/v1/token?grant_type=password";
          const result = await memberRequest(cfg, path, {method:"POST", body:JSON.stringify({email:email.value.trim(), password:password.value})});
          if (!result || !result.access_token) { status.textContent = "ตรวจอีเมลเพื่อยืนยันบัญชี แล้วกลับมาเข้าสู่ระบบ"; return; }
          if (!result.user || !result.user.id) throw new Error("เข้าสู่ระบบไม่สำเร็จ");
          memberSetSession({access_token:result.access_token, id:result.user.id, email:result.user.email});
          await render();
        } catch (e) { status.textContent = e.message; } finally { login.disabled = signup.disabled = false; }
      };
      signup.onclick = () => run("signup");
      const recover = el("button", {type:"button", class:"link"}, "ลืมรหัสผ่าน");
      recover.onclick = async () => {
        if (!email.reportValidity()) return;
        recover.disabled = true;
        try {
          const redirect = location.origin + location.pathname;
          await memberRequest(cfg, "/auth/v1/recover?redirect_to=" + encodeURIComponent(redirect), {method:"POST", body:JSON.stringify({email:email.value.trim()})});
          status.textContent = "หากอีเมลนี้มีบัญชี โปรดตรวจกล่องจดหมายเพื่อสร้างรหัสผ่านใหม่";
        } catch (_) { status.textContent = "ส่งคำขอไม่สำเร็จ กรุณาลองอีกครั้ง"; }
        finally { recover.disabled = false; }
      };
      show("สมาชิก", el("form", {class:"panel", onsubmit:e => {e.preventDefault(); run("login");}},
        el("p", {}, "เข้าสู่ระบบเพื่อเก็บพอร์ต โหวตหุ้น และซิงก์ข้อมูลข้ามเครื่อง"),
        el("label", {}, "อีเมล", email), el("label", {}, "รหัสผ่าน (อย่างน้อย 8 ตัวอักษร)", password), status,
        el("div", {class:"actions"}, login, signup, recover)));
      return;
    }
    const status = el("p", {role:"status", class:"note"});
    const run = async (button, fn) => {
      button.disabled = true; status.textContent = "กำลังบันทึก...";
      try { await fn(); } catch (e) { status.textContent = e.message; } finally { button.disabled = false; }
    };
    try {
      // Auth checks that this session still exists; a JWT may outlive deletion.
      const currentUser = await memberRequest(cfg, "/auth/v1/user");
      if (!currentUser || currentUser.id !== session.id) { memberSetSession(null); return render(); }
      if (routeVersion !== version) return;
      const uid = encodeURIComponent(session.id);
      if (section === "portfolio") {
        const rows = await memberRequest(cfg, `/rest/v1/member_portfolios?user_id=eq.${uid}&select=symbol,shares,note&order=symbol`);
        if (routeVersion !== version) return;
        const symbol = el("select", {}, ["CPALL","ADVANC","BJC","OSP","MINT"].map(x => el("option", {value:x}, x)));
        const shares = el("input", {type:"number", min:1, max:10000000, step:1, required:true});
        const note = el("input", {maxlength:500, placeholder:"เหตุผลหรือบันทึก"});
        const save = el("button", {type:"submit"}, "บันทึก");
        show("พอร์ตจำลอง", el("form", {class:"panel", onsubmit:e => {e.preventDefault(); run(save, async () => {
          await memberRequest(cfg, "/rest/v1/member_portfolios?on_conflict=user_id,symbol", {method:"POST", headers:{Prefer:"resolution=merge-duplicates,return=minimal"}, body:JSON.stringify({user_id:session.id,symbol:symbol.value,shares:Number(shares.value),note:note.value,updated_at:new Date().toISOString()})}); await render();
        });}}, el("p", {}, "บันทึกเพื่อฝึกคิด จำนวนหุ้นเป็นข้อมูลสมมติ ไม่ใช่พอร์ตซื้อขายจริง"),
          el("label", {}, "หุ้น", symbol), el("label", {}, "จำนวนหุ้นสมมติ", shares), el("label", {}, "บันทึก", note), status, save),
          el("div", {class:"panel"}, el("h2", {}, "รายการของฉัน"), !rows.length ? el("p", {}, "ยังไม่มีรายการ") : el("ul", {}, rows.map(row => {
            const del = el("button", {type:"button", class:"secondary"}, "ลบ");
            del.onclick = () => run(del, async () => { await memberRequest(cfg, `/rest/v1/member_portfolios?user_id=eq.${uid}&symbol=eq.${encodeURIComponent(row.symbol)}`, {method:"DELETE"}); await render(); });
            return el("li", {}, el("strong", {}, row.symbol), ` ${row.shares} หุ้น ${row.note || ""} `, del);
          }))));
      } else if (section === "votes") {
        const [mine, totals] = await Promise.all([memberRequest(cfg, `/rest/v1/member_stock_votes?user_id=eq.${uid}&select=stock_id`), memberRequest(cfg, "/rest/v1/rpc/member_vote_counts", {method:"POST",body:"{}"})]);
        if (routeVersion !== version) return;
        const selected = new Set(mine.map(x => x.stock_id));
        show("โหวตหุ้นที่อยากให้เพิ่ม", el("div", {class:"panel"}, el("p", {}, "เลือกได้หลายหุ้น กดอีกครั้งเพื่อยกเลิกโหวต"), status,
          el("ul", {}, [["cpaxt","CPAXT"],["or","OR"],["true","TRUE"],["ptt","PTT"]].map(([id,name]) => {
            const on = selected.has(id); const count = totals.find(x => x.stock_id === id);
            const button = el("button", {type:"button", class:on ? "secondary" : "", "aria-pressed":String(on)}, on ? "ยกเลิกโหวต" : "โหวต");
            button.onclick = () => run(button, async () => {
              if (on) await memberRequest(cfg, `/rest/v1/member_stock_votes?user_id=eq.${uid}&stock_id=eq.${id}`, {method:"DELETE"});
              else await memberRequest(cfg, "/rest/v1/member_stock_votes?on_conflict=user_id,stock_id", {method:"POST",headers:{Prefer:"resolution=ignore-duplicates,return=minimal"},body:JSON.stringify({user_id:session.id,stock_id:id})});
              await render();
            });
            return el("li", {}, el("strong", {}, name), ` ${count ? count.votes : 0} โหวต `, button);
          }))));
      } else {
        const rows = await memberRequest(cfg, `/rest/v1/member_workspaces?user_id=eq.${uid}&select=data,updated_at,version`);
        if (routeVersion !== version) return;
        const save = el("button", {type:"button"}, "บันทึกข้อมูลจากเครื่องนี้");
        const restore = el("button", {type:"button", class:"secondary", disabled:!rows.length}, "เรียกคืนข้อมูลลงเครื่องนี้");
        save.onclick = () => { if (rows.length && !confirm("แทนที่ข้อมูลที่บันทึกไว้ในบัญชีด้วยข้อมูลจากเครื่องนี้?")) return; run(save, async () => {
          const data = {}; MEMBER_KEYS.forEach(k => {const v = localStorage.getItem(k); if (v !== null) data[k] = v;});
          const record = {data, version:crypto.randomUUID(), updated_at:new Date().toISOString()};
          if (rows.length) {
            const saved = await memberRequest(cfg, `/rest/v1/member_workspaces?user_id=eq.${uid}&version=eq.${encodeURIComponent(rows[0].version)}&select=user_id`, {method:"PATCH", headers:{Prefer:"return=representation"}, body:JSON.stringify(record)});
            if (!Array.isArray(saved) || saved.length !== 1) throw new Error("ข้อมูลในบัญชีเปลี่ยนจากอีกเครื่อง กรุณาโหลดหน้านี้ใหม่และตรวจข้อมูลก่อนบันทึก");
          } else {
            try {
              await memberRequest(cfg, "/rest/v1/member_workspaces", {method:"POST", headers:{Prefer:"return=minimal"}, body:JSON.stringify({...record,user_id:session.id})});
            } catch (error) {
              if (error.status === 409) throw new Error("ข้อมูลอาจบันทึกแล้วหรือมีข้อมูลจากอีกเครื่อง กรุณาโหลดหน้านี้ใหม่และตรวจข้อมูลก่อนบันทึก");
              throw error;
            }
          }
          await render();
        }); };
        restore.onclick = () => run(restore, async () => {
          const latest = await memberRequest(cfg, `/rest/v1/member_workspaces?user_id=eq.${uid}&select=data`);
          if (!latest.length) throw new Error("ไม่พบข้อมูลในบัญชี กรุณาโหลดหน้านี้ใหม่");
          if (!confirm("ข้อมูลที่เคยเก็บในเครื่องนี้จะถูกแทนที่ด้วยข้อมูลล่าสุดในบัญชี ต้องการดำเนินการต่อหรือไม่?")) { status.textContent = "ยกเลิกการเรียกคืน"; return; }
          const data = latest[0].data; MEMBER_KEYS.forEach(k => {if (typeof data[k] === "string") localStorage.setItem(k, data[k]); else localStorage.removeItem(k);}); status.textContent = "เรียกคืนข้อมูลแล้ว";
        });
        const remove = el("button", {type:"button", class:"link"}, "ลบบัญชีและข้อมูลบนระบบ");
        remove.onclick = () => {
          if (!confirm("ลบบัญชี พอร์ตจำลอง และโหวตบนระบบอย่างถาวร? ข้อมูลในเครื่องนี้ยังคงอยู่")) return;
          const pwd = el("input", {type:"password", required:true, autocomplete:"current-password"});
          const result = el("p", {role:"status"});
          const confirmDelete = el("button", {type:"submit"}, "ยืนยันลบบัญชีถาวร");
          show("ยืนยันลบบัญชี", el("form", {class:"panel", onsubmit:async e => {
            e.preventDefault(); confirmDelete.disabled = true;
            try {
              const outcome = await memberRequest(cfg, "/rest/v1/rpc/member_delete_account", {method:"POST", body:JSON.stringify({p_password:pwd.value})});
              if (outcome === "rate_limited") throw new Error("ยืนยันรหัสผ่านไม่สำเร็จหลายครั้ง กรุณารอ 15 นาทีแล้วลองใหม่");
              if (outcome !== "deleted") throw new Error("รหัสผ่านไม่ถูกต้อง กรุณาลองอีกครั้ง");
              memberSetSession(null);
              show("ลบบัญชีแล้ว", el("div", {class:"panel"}, el("p", {}, "ลบบัญชีและข้อมูลบนระบบแล้ว ข้อมูลที่บันทึกในเครื่องยังคงอยู่"), el("a", {href:"#/workspace"}, "กลับไปพื้นที่ของฉัน")));
            } catch (error) { result.textContent = error.message || "ลบบัญชีไม่สำเร็จ"; confirmDelete.disabled = false; }
          }}, el("p", {}, "กรอกรหัสผ่านเพื่อยืนยันการลบบัญชี"), el("label", {}, "รหัสผ่าน", pwd), result, confirmDelete,
            el("a", {href:"#/member"}, "ยกเลิก")));
        };
        const logout = el("button", {type:"button", class:"secondary", onclick:() => {memberSetSession(null); render();}}, "ออกจากระบบ");
        show("สมาชิกและซิงก์ข้อมูล", el("div", {class:"panel"}, el("p", {}, `เข้าสู่ระบบด้วย ${session.email || "บัญชีสมาชิก"}`),
          el("p", {}, "กดบันทึกเพื่อส่งข้อมูลจากเครื่องนี้ไปยังบัญชี และกดเรียกคืนเมื่อต้องการใช้บนอีกเครื่อง ข้อมูลในเครื่องยังอยู่หลังออกจากระบบ"),
          el("p", {class:"note"}, rows.length ? `บันทึกล่าสุด ${new Date(rows[0].updated_at).toLocaleString("th-TH")}` : "ยังไม่มีข้อมูลที่บันทึกไว้"),
          status, el("div", {class:"actions"}, save, restore, logout), remove));
      }
    } catch (e) {
      if (!memberSession()) return render();
      show("สมาชิก", el("div", {class:"panel"}, el("p", {role:"alert"}, e.message), el("button", {type:"button", onclick:render}, "ลองอีกครั้ง")));
    }
  };
  await render();
}
