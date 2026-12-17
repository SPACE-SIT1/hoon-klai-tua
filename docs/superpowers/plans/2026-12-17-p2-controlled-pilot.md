# P2 Controlled Pilot (Staging) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Upgrade the 3 user-facing P2 Controlled Pilot workflows (Member Workspace sync, Alert & PDPA Preference Center, Expert Connect bookings) from `localStorage`-only demos to real cross-device persistence on isolated Supabase Staging (`hoon-i3-staging`), gated to Vercel Preview only.

**Architecture:** Reuse the isolated Supabase project (`hoon-i3-staging`, URL/anon-key already provisioned for Preview) with strict `auth.uid()` Row-Level Security so each signed-in pilot user owns only their workspace, consent logs, and bookings. Expose gated `/api/p2/*` endpoints in `app.py` via `poc/p2_store.py` (returning `503 unavailable` on Production) and add `poc/web/p2.js` so Preview uses live staging persistence while Production keeps the safe `localStorage` demo in `poc/web/demo.js`.

**Tech Stack:** Python (`unittest`, `urllib.request`, `app.py`), Supabase Postgres + Auth + RLS, Vanilla JS (`poc/web/p2.js`, `poc/web/app.js`), Vercel Preview environment.

**Spec:** `docs/ROADMAP.md` (Section: `P2 Controlled Pilot`)

## Global Constraints

- **Production Safety:** Production (`VERCEL_ENV != 'preview'`) must never expose staging data or write to staging; `/api/p2/*` must return HTTP `503 {"status": "unavailable"}` when not in Preview + enabled.
- **No Production DB Contamination:** Apply P2 tables only to `hoon-i3-staging` (`docs/supabase_p2_staging.sql`), never to the production KB database.
- **PDPA & Consent Integrity:** Alert channels default to `false` (opt-in only); every channel toggle records an immutable consent log entry; users can delete their account and data (`p2_delete_account`).
- **No Investment Advice:** Notification previews and booking summaries must never generate target prices or buy/sell recommendations.
- **Trinity & LINE Scope:** Real Trinity E-Opening API, Trinity staff accounts, and LINE LIFF remain deferred until Trinity confirms API/credentials.

## Review Focus

- **Unauthenticated / Expired JWT:** Requests to `/api/p2/*` without a valid `Bearer` token must return `401`, never fall back to anonymous or another user's rows.
- **Cross-User Isolation:** User A's JWT must never read or mutate User B's `p2_workspaces`, `p2_alert_prefs`, `p2_consent_logs`, or `p2_expert_bookings`.
- **Opt-in Default & Withdrawal:** New users start with all alert channels disabled (`web: false, line: false, email: false`); withdrawing consent immediately logs the withdrawal and stops active channel preview.
- **Account Deletion:** Calling account deletion removes the user's P2 rows (and auth user via RPC/admin flow) cleanly so re-opening the app leaves no orphaned state.
- **Production Fallback:** On Production where `/api/p2/config` returns `503`, the frontend must seamlessly fall back to `demo.js` (`localStorage`) without console errors or broken routes.

---

### Task 1: Isolated Supabase Staging Schema (`docs/supabase_p2_staging.sql`)

**Files:**
- Create: `docs/supabase_p2_staging.sql`

- [ ] **Step 1: Write the isolated P2 staging SQL schema**
  Create `docs/supabase_p2_staging.sql` with:
  - `public.p2_workspaces` (`user_id uuid primary key references auth.users(id) on delete cascade`, `watch jsonb not null default '[]'::jsonb`, `journal jsonb not null default '{}'::jsonb`, `level text not null default 'beginner'`, `updated_at timestamptz not null default now()`).
  - `public.p2_alert_prefs` (`user_id uuid primary key references auth.users(id) on delete cascade`, `web boolean not null default false`, `line boolean not null default false`, `email boolean not null default false`, `research boolean not null default true`, `earnings boolean not null default false`, `lesson boolean not null default false`, `evolution boolean not null default false`, `freq text not null default 'weekly' check (freq in ('weekly','daily'))`, `updated_at timestamptz not null default now()`).
  - `public.p2_consent_logs` (`id bigint generated always as identity primary key`, `user_id uuid not null references auth.users(id) on delete cascade`, `channel text not null check (channel in ('web','line','email'))`, `granted boolean not null`, `created_at timestamptz not null default now()`).
  - `public.p2_expert_bookings` (`id uuid primary key default gen_random_uuid()`, `user_id uuid not null references auth.users(id) on delete cascade`, `topic text not null`, `slot text not null`, `share_summary boolean not null default false`, `status text not null default 'requested' check (status in ('requested','cancelled'))`, `created_at timestamptz not null default now()`).
  - Enable RLS on all 4 tables and grant `select, insert, update, delete` only to `authenticated` with `using (auth.uid() = user_id)` and `with check (auth.uid() = user_id)` (append-only for `p2_consent_logs`: `select, insert` only).
  - Add RPC `public.p2_delete_my_data()` (`security definer`) that deletes from all 4 tables where `user_id = auth.uid()`.

- [ ] **Step 2: Apply schema to `hoon-i3-staging` and verify tables/RLS exist**
  Run via Supabase CLI / `psql` against `hoon-i3-staging` only (never production) and verify all 4 tables and RLS policies are active.

- [ ] **Step 3: Commit**
  `git add docs/supabase_p2_staging.sql && git commit -m "feat(p2): add isolated staging schema for pilot workspace, prefs, and bookings"`

---

### Task 2: Backend Staging Config & P2 API (`poc/p2_store.py`, `app.py`)

**Files:**
- Create: `poc/p2_store.py`
- Modify: `app.py` (add `/api/p2/config`, `/api/p2/state`, `/api/p2/workspace`, `/api/p2/prefs`, `/api/p2/booking`)
- Test: `tests/test_p2_store.py`

- [ ] **Step 1: Write failing tests in `tests/test_p2_store.py`**
  Test:
  1. `p2_config()` returns `None` (and `/api/p2/config` returns `503`) when `VERCEL_ENV != 'preview'` or `I3_ENABLED != '1'` (or `P2_ENABLED != '1'`).
  2. `authenticate_user(environ)` rejects missing/invalid `Bearer` token with `401`.
  3. `get_state`, `save_workspace`, `save_prefs` (appending consent log on channel change), `create_booking`, `cancel_booking`, and `delete_my_data` forward `Authorization: Bearer <jwt>` to Supabase REST/RPC and validate payloads (reject invalid `freq`, invalid `channel`, empty `topic`/`slot` with `400`).

- [ ] **Step 2: Run tests to verify they fail**
  `python3 -B -m unittest tests/test_p2_store.py` -> FAIL (`ModuleNotFoundError: No module named 'poc.p2_store'`).

- [ ] **Step 3: Implement `poc/p2_store.py` and wire routes in `app.py`**
  - Reuse `poc.review_auth.public_config()` (or a shared helper) so `I3_SUPABASE_URL` / `I3_SUPABASE_ANON_KEY` validation is not duplicated.
  - Validate user JWT via `/auth/v1/user` (no `i3_members` check required—any authenticated pilot user in staging can manage their own P2 data).
  - Add `/api/p2/config` (`GET`), `/api/p2/state` (`GET`, `DELETE`), `/api/p2/workspace` (`POST`), `/api/p2/prefs` (`POST`), `/api/p2/booking` (`POST`, `DELETE`) in `app.py`.

- [ ] **Step 4: Run tests to verify they pass**
  `python3 -B -m unittest tests/test_p2_store.py` -> OK.
  `python3 -B -m unittest discover -s tests -t .` -> All existing tests + new tests OK.

- [ ] **Step 5: Commit**
  `git add poc/p2_store.py app.py tests/test_p2_store.py && git commit -m "feat(p2): add gated /api/p2 staging endpoints and unit tests"`

---

### Task 3: Frontend P2 Staging Client (`poc/web/p2.js`, `poc/web/app.js`, `poc/web/index.html`)

**Files:**
- Create: `poc/web/p2.js`
- Modify: `poc/web/index.html` (load `p2.js` before `app.js`)
- Modify: `poc/web/app.js` (route `#/demo/account`, `#/demo/alerts`, `#/demo/expert` through `p2.js` when staging is active, or fallback cleanly to `demo.js`)

- [ ] **Step 1: Implement `poc/web/p2.js`**
  - Check `GET /api/p2/config` once and cache result:
    - If `503` (Production), delegate directly to `demoAccount()`, `demoAlerts()`, `demoExpert()` in `demo.js`.
    - If `200` (Preview Staging), show a clear `"Staging Pilot (ข้อมูลทดสอบข้ามเครื่อง)"` banner and enable:
      1. **Account & Workspace Sync (`p2Account`)**: Sign up / Sign in with email+password via Supabase Auth, sync `watch` + `journal` + `level` to/from `/api/p2/workspace`, and "ลบบัญชีและข้อมูลทั้งหมด" (`DELETE /api/p2/state`).
      2. **Alerts & PDPA Consent (`p2Alerts`)**: Load/save preferences via `/api/p2/prefs`, render real `p2_consent_logs` timestamps from Postgres, and support "ถอนความยินยอมทุกช่องทาง".
      3. **Expert Connect (`p2Expert`)**: Create/cancel real booking rows in `p2_expert_bookings` via `/api/p2/booking` with optional study-summary opt-in checkbox.

- [ ] **Step 2: Wire `poc/web/index.html` and `poc/web/app.js`**
  Add `<script src="p2.js"></script>` in `poc/web/index.html` and update the `#/demo/account`, `#/demo/alerts`, `#/demo/expert` handlers in `poc/web/app.js` to call `p2Account()`, `p2Alerts()`, `p2Expert()` (which auto-fallback to `demo*` when P2 staging is disabled).

- [ ] **Step 3: Run unit tests & check syntax**
  `python3 -B -m unittest discover -s tests -t .` -> OK.

- [ ] **Step 4: Commit**
  `git add poc/web/p2.js poc/web/index.html poc/web/app.js && git commit -m "feat(p2): add staging pilot UI for account sync, prefs, and expert connect"`

---

### Task 4: Live Staging Verification & Browser QA

**Files:**
- Modify: `docs/ROADMAP.md` (record P2 Staging Pilot status and test evidence once verified)

- [ ] **Step 1: Live API E2E verification against `hoon-i3-staging`**
  Create a temporary test user in `hoon-i3-staging`, run through: sign in -> `POST /api/p2/workspace` -> `POST /api/p2/prefs` (toggle `web: true` then `false`) -> `POST /api/p2/booking` -> `DELETE /api/p2/booking` -> `DELETE /api/p2/state`, and verify Production (`https://hoon-klai-tua.vercel.app/api/p2/config`) still returns `503`.

- [ ] **Step 2: Browser QA on Vercel Preview**
  Open Preview `#/demo/account`, `#/demo/alerts`, `#/demo/expert` in Chrome, sign in, sync watchlist/prefs/booking, reload page to confirm cross-session persistence from Supabase, then clean up test data.

- [ ] **Step 3: Update `docs/ROADMAP.md` and open PR**
  Record exact test evidence and remaining Trinity dependencies, commit, push branch, and open PR for user review.
