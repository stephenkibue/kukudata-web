# KukuData — Scalable Architecture Blueprint

*A design for growing past the CSV/session-state prototypes into something that can safely hold many farmers' real data.*

---

## 1. The core problem with both current builds

Both the HTML tool and the KukuData Streamlit app share the same underlying limitation: **there's no real database.**

- The HTML tool uses Claude artifact storage — tied to whoever's logged in, not built for a public product.
- KukuData uses local CSV files on the server's disk — shared across every visitor with no isolation, and wiped if the server restarts or redeploys.

Neither can safely hold many farmers' data at once, and every bug fix (like the duplicate-date FCR issue) has to be made twice if you keep both tools alive with their own logic.

**The fix isn't a better CSV. It's a real, shared, multi-tenant database that any front end can plug into.**

---

## 2. Recommended backend: Supabase

[Supabase](https://supabase.com) is a hosted Postgres database bundled with authentication, file storage, and an auto-generated API — chosen specifically because it's the most achievable path to a *real* backend for a non-technical founder:

- No server to maintain — it's a managed cloud database
- Free tier covers a pilot and considerable growth beyond it: 500MB database, 50,000 monthly active users, 1GB file storage, 500K edge function invocations/month, 60 direct database connections (200 via the built-in connection pooler). *These figures are current as of mid-2026 — Supabase does adjust them over time, so it's worth a quick check against [supabase.com/pricing](https://supabase.com/pricing) before architecting around any specific number.*
- Built-in phone-number login (matches how farmers actually identify themselves)
- Both Python (Streamlit) and JavaScript (the HTML tool, or a future web app) can talk to it directly
- Row Level Security (RLS) — Postgres's built-in permission system — is what actually solves the "no isolation" problem: each farmer's rows are invisible to every other farmer, enforced by the database itself, not by application code that can have bugs.

**One security distinction that matters from day one:** Supabase issues two API keys. The **anon key** is safe to use in a frontend app (Streamlit, browser JS) — it respects RLS, so a farmer using it still only ever sees their own data. The **service role key bypasses RLS entirely** and must never appear in any frontend code — it belongs only in server-side code you control, like a future Edge Function for M-Pesa billing. If the service role key ever ends up in the Streamlit app or the browser tool, every farmer's data becomes visible to everyone else, silently, with no error to warn you. Since RLS is the one thing making multi-tenancy safe in this whole design, this distinction is worth being careful about from the very first line of code.

---

## 3. Data model

```
farmers
  id              uuid (primary key, matches Supabase Auth user id)
  name            text
  phone           text (unique)
  location        text
  subscription_tier    text      default 'free'
  subscription_status  text      default 'trial'
  trial_ends_at   timestamp
  created_at      timestamp

flocks
  id                  uuid (primary key)
  farmer_id           uuid (foreign key -> farmers.id)
  name                text
  breed_type          text   -- layer / broiler / kienyeji
  initial_birds       int
  start_date          date
  target_fcr          numeric
  target_mortality    numeric
  target_weight_g     numeric
  created_at          timestamp

daily_logs
  id             uuid (primary key)
  flock_id       uuid (foreign key -> flocks.id)
  log_date       date
  mortality      int
  eggs_collected int
  weight_sample_g numeric
  feed_kg        numeric
  feed_cost      numeric
  notes          text
  logged_at      timestamp
  UNIQUE (flock_id, log_date)   -- see section 4

vaccination_records
  id              uuid (primary key)
  flock_id        uuid (foreign key -> flocks.id)
  vaccine_name    text
  scheduled_day   int
  status          text   -- pending / given / skipped / n/a
  date_given      date
  batch_no        text

symptom_checks
  id              uuid (primary key)
  flock_id        uuid (foreign key -> flocks.id)
  symptoms        text[]
  top_results     jsonb    -- ranked disease scores from the checker
  created_at      timestamp

subscription_events
  id              uuid (primary key)
  farmer_id       uuid (foreign key -> farmers.id)
  event_type      text   -- trial_started / payment_received / upgraded / cancelled
  amount          numeric
  mpesa_receipt   text
  created_at      timestamp
```

This single schema covers everything both prototypes do today — flocks, daily logs, vaccination tracking, the symptom checker, and subscription billing — in one place both apps can read and write.

---

## 4. Design decisions that directly fix problems we already hit

**A unique constraint prevents the duplicate-date bug permanently.**
`UNIQUE (flock_id, log_date)` on `daily_logs` means the database itself refuses a second entry for the same flock and date — the exact bug that corrupted KukuData's FCR calculation earlier can't happen here even if a future version of the app forgets to check for it in code. This is *defense in depth*: don't rely only on application logic to enforce a rule the database can guarantee.

**Row Level Security replaces "shared storage, no isolation."**
A policy like *"a farmer can only see rows where `farmer_id` = their own logged-in id"* is enforced by Postgres on every query, from every app, automatically. Neither prototype had this — the HTML tool's shared storage and KukuData's shared CSV both let one user's data mix with another's.

**Business logic lives in one place, not two.**
Right now, the FCR formula, mortality-rate calculation, and vaccination due-status logic exist twice — once in the HTML tool's JavaScript, once in KukuData's Python. That's exactly how the FCR bug could slip through and require fixing separately in each. The plan: move these calculations into either a thin shared API layer or Postgres database functions/views, so every front end calls the *same* logic and a fix only has to happen once.

**Store raw observations, not calculated values.**
`daily_logs` should hold what a farmer actually measured — feed given, eggs collected, a weight sample — never a derived number like "today's FCR." Everything derivable (FCR, mortality rate, feed cost per kg gained) gets computed on read, not stored. The payoff: if the FCR formula improves later — say, to handle weekly instead of daily weight sampling — every farmer's historical reports get more accurate automatically, instead of being frozen with whatever math was used the day they were entered.

**Offline connectivity is a known limitation, not a launch blocker.**
Farmers in areas with patchy signal could lose a save if connectivity drops mid-entry. This is real, but building a full offline-sync layer (local-first storage that queues writes and syncs later) is real engineering effort worth deferring until pilot usage actually shows it's a problem. For a pilot of 5–10 farmers, "try the save again when you have signal" — or you personally re-entering data during a call, per the concierge model already in use — is a reasonable stopgap. Worth revisiting once farmer numbers or feedback make it clear this is costing real data.

---

## 5. How the two existing tools fit in

Neither prototype needs to be thrown away — they become two front ends for two different audiences, both talking to the same backend:

- **KukuData (Streamlit)** stays your own operator console — rich reports, the bank dossier, FCR calculator. Good fit for you, or later, an agrovet/cooperative admin.
- **The HTML tool** becomes (or is replaced by) the lightweight farmer-facing app — simple, phone-friendly, works in any browser.

Once both point at Supabase instead of local CSVs or artifact storage, data entered in one shows up correctly in the other — a farmer logging mortality on their phone shows up instantly in your Streamlit dashboard.

---

## 6. Subscription tiers & billing, mapped to this model

- `farmers.subscription_tier` and `subscription_status` drive what a farmer can see/do (matches the Free / Grower / Commercial tiers from the original plan).
- `subscription_events` gives you an audit trail — useful both for your own bookkeeping and for resolving payment disputes.
- **For now (Phase 0/1):** track payments manually in this table yourself, same as the manual M-Pesa Till approach already planned.
- **Later (Phase 2/3):** a Supabase Edge Function can call Safaricom's Daraja API directly to trigger and confirm M-Pesa STK Push payments, writing the result into `subscription_events` automatically — once business registration and Daraja API access are in place.

---

## 7. Migration path (no need to do this all at once)

| Stage | What changes |
|---|---|
| **Now** | Keep using KukuData/HTML tool locally exactly as they are — no urgency to migrate before you have real pilot farmers. |
| **When ready to onboard real farmers** | Create a free Supabase project, create these tables (a few minutes via their dashboard's SQL editor), and swap KukuData's `_read_csv`/`persist_*` functions for Supabase calls — the rest of the app's logic barely changes. |
| **Once both tools are live** | Point the HTML tool (or its successor) at the same Supabase project so farmers and you share one real dataset. |
| **Once you have paying farmers** | Add phone-based Supabase Auth so farmers log in for real, and enable Row Level Security policies. |
| **Once volume justifies it** | Automate M-Pesa billing via a Supabase Edge Function instead of manual tracking. |

Nothing here requires touching the disease knowledge base, vaccination schedules, or UI — it's purely a foundation swap underneath what's already built.

---

## 8. What this buys you that CSVs and browser storage can't

- **Real concurrency** — many farmers logging data at the same time, safely, with no file-locking issues
- **Real isolation** — one farmer's data is structurally invisible to another, not just hidden by app logic
- **One source of truth** — the operator console and farmer app always agree, because they read the same database
- **Room to add a native mobile app later** without re-architecting anything — it would just be a third client pointed at the same Supabase project
