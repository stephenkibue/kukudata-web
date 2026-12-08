# Data model

The rebuild uses the **existing Supabase project**. Farmers who have accounts
keep them and keep their records. The old Streamlit apps keep working against
the same database until they are retired.

- `supabase/schema-current.sql` — the database as it is today (setup plus
  migrations 01 to 08 in one file). For reading and for building a test
  database. Never run it on the live project.
- `supabase/migration-09-rebuild.sql` — what the rebuild adds. Stephen runs it
  once in the Supabase SQL Editor.
- `supabase/tests/` — a stand-in for Supabase's roles and an access-rules test,
  so the SQL can be checked on a plain local PostgreSQL.
- `legacy/sql/` — the original setup script and migrations 01 to 08, as run.

What was verified in December 2026 on PostgreSQL 16: a database built from
`schema-current.sql` matches one built from the legacy scripts (7 tables, 55
constraints, indexes and policies). Migration 09 runs cleanly, and runs a
second time without error. The access-rules test passes. This was a local
PostgreSQL with stand-in roles, not Supabase itself. Run migration 09 on the
test project first.

## Tables

| Table | One row is | Notes |
| --- | --- | --- |
| `farmers` | A farmer account | `id` equals the Supabase Auth user id. `phone` holds the phone digits or the email used to sign up; it is unique and required. |
| `flocks` | A batch of birds | `farmer_id` is NULL for batches the operator entered for a farmer who has no account (those carry `farmer_name` and `farmer_phone`). |
| `daily_logs` | One day of one batch | Unique on (`flock_id`, `log_date`). Raw observations only. |
| `vaccination_records` | One scheduled vaccine for one batch | Unique on (`flock_id`, `vaccine_name`, `scheduled_day`). |
| `operators` | A staff member | New in migration 09. Rows are added by hand. |
| `subscription_events` | A payment event | Unused so far. Written by the server only. |
| `symptom_checks`, `disease_predictions` | Symptom checker history | Created in August, never used. Leave alone. |

Column lists and comments are in `schema-current.sql`.

### Added by migration 09

| Change | Why |
| --- | --- |
| `daily_logs.eggs_lost` | Eggs broken or used at home. Egg value is counted on saleable eggs only. |
| `daily_logs.created_at` | When the day was first saved. With `logged_at` it shows late entries and edits. |
| `farmers.housing_life_months` | Housing becomes a monthly cost. |
| `farmers.consent_at`, `consent_version`, `locale` | Proof of consent, and language. |
| Column-level privileges on `farmers` | A farmer can no longer change their own subscription or delete their profile. |
| `operators` table | Who may use the admin area. |
| Default status `'Pending'` on `vaccination_records` | The old default was lower-case and failed the check constraint. |

### Legacy columns: read them, do not build on them

- `flocks.other_costs` — single cost figure. Use the four itemised columns.
  When saving itemised costs, set `other_costs` to 0.
- `farmers.housing_batches` — the old way of spreading housing. The rebuild
  uses `housing_life_months`. Do not drop the column: the old app reads it.
- `flocks.target_fcr` on Layers and Kienyeji — not shown anywhere.

## Access rules (Row Level Security)

Every table has RLS on. A signed-in farmer can read and write:

- their own `farmers` row (`auth.uid() = id`), limited to the columns granted
  in migration 09;
- `flocks` where `farmer_id = auth.uid()`;
- `daily_logs` and `vaccination_records` whose batch they own.

A farmer cannot create a batch owned by someone else or by nobody. Batches
with a NULL `farmer_id` are visible only to the server.

The browser holds the publishable key. That key plus RLS is the whole security
model of the farmer app. If a feature seems to need more access than RLS
gives, the feature belongs in a server function, not in a looser policy.

## Sign-in (keep exactly as is)

Supabase Auth with email and password. Phone numbers are turned into a made-up
email so no SMS provider is needed. **Existing accounts depend on this mapping.**

```
if the text contains "@":      email = lower-cased, trimmed text
else:
    digits = keep only 0-9
    if digits starts with "0":                     digits = "254" + digits without the leading 0
    else if 9 digits long and first is 1 or 7:     digits = "254" + digits
    email = digits + "@phone.kukudata.app"
```

| Typed | Signs in as |
| --- | --- |
| `0712345678` | `254712345678@phone.kukudata.app` |
| `712345678` | `254712345678@phone.kukudata.app` |
| `+254 712 345 678` | `254712345678@phone.kukudata.app` |
| `07 12-345 678` | `254712345678@phone.kukudata.app` |
| `0112345678` | `254112345678@phone.kukudata.app` |
| ` Asha@Example.com ` | `asha@example.com` |

Turn these into unit tests.

Rules around sign-in:

- Password: at least 6 characters (the current rule).
- Supabase's "Confirm email" setting must be **off**. With it on, sign-up
  returns a user but no session, and the next write is refused. Check for a
  missing session after sign-up and say what to change.
- After every sign-up **and** every sign-in, make sure the farmer has a row in
  `farmers` (insert `id`, `phone`, `name` if missing). A batch cannot be saved
  without it, and the error is a foreign-key failure no farmer can act on.
  This bug took a production outage to find in October.
- Keep the session in the browser so the farmer stays signed in.
- A farmer can change their own password while signed in.
- There is no self-service reset. The made-up emails receive no mail and there
  is no SMS. Reset is done by an operator (below). Do not build an email reset
  for phone accounts.

Open risk for Stephen: confirm who owns the domain `kukudata.app`. If someone
else owns it and email sending is ever switched on, messages to those made-up
addresses would go to them.

## Loading data

The old app made 28 database calls to draw one page. Load a farmer's data in
one request with a nested select, and cache it on the phone:

```ts
supabase.from('flocks').select('*, daily_logs(*), vaccination_records(*)')
```

All figures are then computed on the phone by `src/domain/`. This is also what
makes offline work: the screens read the cached copy.

## Offline and sync (phase 2)

- Only the daily record is written offline in phase 2. Everything else needs a
  connection and says so.
- A save goes to an outbox in IndexedDB keyed by `flock_id` + `log_date`, and
  the cached copy is updated at once so the screens show it.
- Sync sends each outbox item as an upsert on (`flock_id`, `log_date`). An
  upsert can be retried safely.
- If the same day was changed on two phones, the later save wins. Do not build
  merging.
- Keep `created_at` out of the upsert payload so the first-saved time survives.
- Never sync practice-mode data.

## Admin area and the secret key (phase 5)

Reading across farmers and resetting a password both need the secret key, which
must never reach a browser. So:

- A Netlify Function holds `SUPABASE_SERVICE_ROLE_KEY` as a server-side
  environment variable.
- The function reads the caller's Supabase access token, confirms the user,
  then confirms that user has a row in `operators`. Anyone else gets a 403.
- Password reset sets a temporary password with the admin API and returns it
  once. Format: one word from the list in `reset_farmer_password`
  (`legacy/streamlit/db.py`) plus four digits from 2 to 9. Never store it.
- Stephen adds himself to `operators` by hand in the SQL editor.

## A test database

Do not develop against the live project. Ask Stephen to create a second
Supabase project (for example "kukudata-test"), then run, in order,
`schema-current.sql` and `migration-09-rebuild.sql` in its SQL Editor, and turn
"Confirm email" off. Put that project's URL and publishable key in the
cloud session's environment settings (for Claude Code) and in Netlify's
deploy-preview environment variables. A local `.env.local` works the same way
on a developer's machine. The live project's values go only into Netlify's production
environment variables.
