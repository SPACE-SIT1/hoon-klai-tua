# P3 ขยายผล (Staging Pilot) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Upgrade the 4 P3 workflows (`#/demo/portfolio`, `#/demo/dashboard`, `#/demo/program`, `#/demo/levels`) from `localStorage`-only demos to real Supabase-persisted staging flows on Vercel Preview, without requiring Trinity production APIs.

**Architecture:** Reuse the isolated Supabase Staging project (`hoon-i3-staging`) and `poc.p2_store` auth/REST helpers with strict `auth.uid()` RLS on `p3_portfolios` and `p3_programs`, plus a non-PII aggregate RPC `p3_dashboard_summary()`. Gate all `/api/p3/*` endpoints to Vercel Preview (`503 unavailable` on Production) and fall back cleanly to `demo.js` on Production.

**Tech Stack:** Python (`unittest`, `app.py`, `poc/p3_store.py`), Supabase Postgres + RLS + RPC, Vanilla JS (`poc/web/p3.js`), Vercel Preview.

**Spec:** `docs/ROADMAP.md` (Section: `P3 ขยายผล`)

---

### Task 1: Isolated P3 Staging SQL Schema (`docs/supabase_p3_staging.sql`)
- Create `public.p3_portfolios` (`user_id`, `symbol` in `('CPALL','ADVANC','BJC','OSP','MINT')`, `shares`, `note`, `updated_at`), `public.p3_programs` (`user_id`, `joined`, `budget_seen`, `referral_code`, `friends_count`, `customer_level`, `updated_at`) with strict RLS.
- Add `public.p3_dashboard_summary()` RPC returning non-PII aggregate counts across P2/P3 staging tables.
- Update `p2_delete_my_data()` (or add `p3_delete_my_data()`) to clean up P3 rows on account deletion.

### Task 2: Gated P3 Backend APIs (`poc/p3_store.py`, `app.py`, `tests/test_p3_store.py`)
- Write failing unit tests in `tests/test_p3_store.py` covering Production `503` gating, portfolio symbol/shares validation, program/referral/level updates, and dashboard summary.
- Implement `poc/p3_store.py` reusing `p2_store.public_config`, `p2_store.authenticate_user`, `p2_store._request_json`.
- Wire `GET /api/p3/state`, `POST /api/p3/portfolio`, `POST /api/p3/program`, `GET /api/p3/dashboard` in `app.py`.

### Task 3: P3 Staging Frontend (`poc/web/p3.js`, `poc/web/index.html`, `poc/web/app.js`)
- Implement `p3Portfolio`, `p3Dashboard`, `p3Program`, `p3Levels` in `poc/web/p3.js`, auto-falling back to `demoPortfolio`, `demoDashboard`, `demoProgram`, `demoLevels` when `/api/p2/config` returns `503`.
- Wire `P3_PAGES` in `poc/web/index.html` and `poc/web/app.js`.

### Task 4: Verification, Docs & PR
- Run full Python unit tests + `node --check`.
- Apply `docs/supabase_p3_staging.sql` to `hoon-i3-staging`, run live E2E + Browser QA on Vercel Preview, update `docs/ROADMAP.md`, and merge PR.
