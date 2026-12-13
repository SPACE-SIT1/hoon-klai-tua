# Block Analyst Prices in AI Channels Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Keep Trinity's analyst view on the CPALL card, while preventing Ask AI, LINE, and MCP from returning target prices or buy/sell/hold recommendations.

**Architecture:** Reuse `poc/qa.py` refusal checks as the single policy gate for Ask AI and LINE. Remove the special analyst-answer bypass in Ask AI and MCP document search; retain the card's static analyst view. Route the LINE analyst-view tile to that card instead of sending its label as an AI question. Replace the card's AI prompt example with a factual recent-news question and align MCP metadata and README copy.

**Tech Stack:** Python WSGI, `unittest`, vanilla JavaScript.

**Spec:** `AGENTS.md` policy dated 13 Dec 2569; `docs/HANDOFF.md` current status and verification record.

## Global Constraints

- “ห้ามให้ AI (ถาม AI, LINE, MCP) ยกราคาเป้าหมายหรือคำแนะนำซื้อ/ขาย/ถือจากบทวิเคราะห์”
- “ส่วนการ์ด CPALL แสดงกล่องมุมมองนักวิเคราะห์ Trinity ได้ พร้อมวันที่ หน้า และคำเตือนความเสี่ยง”
- “Push สาขาขึ้น GitHub แล้ว Vercel สร้าง Preview ให้อัตโนมัติ ตรวจบน Preview ก่อนเสมอ”
- “Production = merge เข้า `main` ทำเมื่อทีมยืนยันแล้วเท่านั้น”

## Review Focus

- Direct Thai or English target-price/rating questions for every supported company must be refused before model or embedding calls; cover in `tests/test_analyst_view.py` and `tests/test_multi_company.py`.
- Follow-up questions whose history contains a target-price request must remain refused; cover in `tests/test_analyst_view.py`.
- HTTP Ask AI, MCP search/ask, and LINE must not bypass the shared refusal policy; cover in their endpoint tests.
- The LINE rich-menu analyst-view tile must open the static card, not send a target-price question to AI; cover the action with `tests/test_line.py` and inspect the rendered card copy.
- The evaluation judge must reject target prices even when a Trinity citation is present; cover in `tests/test_evaluate.py`.
- The CPALL card must keep its dated, paginated analyst view and risk warning; preserve the existing card API and tests.

---

### Task 1: Enforce the analyst-data refusal policy

**Files:**
- Modify: `tests/test_analyst_view.py`
- Modify: `tests/test_qa_safety.py`
- Modify: `tests/test_http_ask.py`
- Modify: `tests/test_line.py`
- Modify: `tests/test_mcp.py`
- Modify: `tests/test_evaluate.py`
- Modify: `tests/test_multi_company.py`
- Modify: `poc/line_menu.py`
- Modify: `poc/qa.py`
- Modify: `poc/mcp_server.py`
- Modify: `poc/evaluate.py`

**Interfaces:**
- Consumes: `qa.refuses(question)`, `qa.refusal(company)`, and existing `qa.ask`/MCP tool dispatch.
- Produces: Ask AI, LINE, and MCP responses that use the shared refusal result for target-price/rating requests; the independent Research Card API remains unchanged.

- [ ] **Step 1: Write failing tests** replacing expectations that Ask AI, HTTP, MCP, or LINE answer target-price/rating questions. Assert `refused`, no citations or target-price value, and no model call; cover follow-up history, each company's target-price request, MCP search, evaluation judging, and the LINE rich-menu analyst-view tile opening the static card.
- [ ] **Step 2: Run focused tests** with `python3 -B -m unittest tests.test_analyst_view tests.test_qa_safety tests.test_http_ask tests.test_line tests.test_mcp tests.test_evaluate tests.test_multi_company`; confirm failures are the current analyst-answer bypasses.
- [ ] **Step 3: Implement the minimal policy change** by removing the analyst-answer bypass while retaining `qa.analyst_view` for the card API, refusing analyst recommendation questions through the shared policy, removing the MCP search bypass, aligning its tool description, routing the LINE menu analyst-view tile to the static CPALL card, and making the evaluation judge reject leaked target prices or ratings.
- [ ] **Step 4: Rerun focused tests** with the same command; expect all tests to pass, including the static card-view check and per-company refusals.

### Task 2: Remove the unsafe AI invitation

**Files:**
- Modify: `poc/web/app.js`
- Modify: `README.md`
- Test: `tests/test_http.py`

**Interfaces:**
- Consumes: The current card analyst-view renderer and the shared refusal policy.
- Produces: A safe, company-appropriate factual example question in the card, with UI/documentation copy stating analyst prices and ratings remain card-only.

- [ ] **Step 1: Replace the unsafe card prompt example** in `analystViewBox` with `CPALL มีข่าวอะไรล่าสุด` for CPALL and `${ticker} มีธุรกิจอะไรบ้าง` for other companies; update the status-page summary, MCP page, and README to distinguish the static card view from AI/LINE/MCP refusals.
- [ ] **Step 2: Run the complete test suite** with `python3 -B -m unittest discover -s tests -t .`; expect all tests to pass.
- [ ] **Step 3: Review the final diff** and verify no AI/LINE/MCP prompt invites target-price questions, the card's source/date/page/risk content remains, and `git diff --check` passes.
- [ ] **Step 4: Commit and push the PR branch**; verify the resulting Vercel Preview before requesting team approval. Do not merge to `main`.
