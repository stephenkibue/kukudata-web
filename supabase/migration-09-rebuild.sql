-- =============================================================================
-- KukuData — migration 09: what the rebuild needs
--
-- Run once in the Supabase SQL Editor, AFTER migrations 01-08 (already live).
-- Every change is additive or a tightening of access. The existing Streamlit
-- farmer app and operator console keep working after this runs, so both apps
-- can share one database during the changeover.
--
-- Tested on PostgreSQL 16 with stand-in Supabase roles (see docs/data-model.md).
-- Test it again on a copy before running it on the live project.
-- =============================================================================

-- 1. Eggs that were collected but cannot be sold (broken, eaten at home, given away).
--    Fixes defect 7: egg value was counted on every egg collected.
alter table daily_logs add column if not exists eggs_lost int not null default 0;
do $$ begin
    alter table daily_logs add constraint daily_logs_eggs_lost_check check (eggs_lost >= 0);
exception when duplicate_object then null; end $$;

-- 2. When a day's record was FIRST saved. logged_at is rewritten on every save,
--    so on its own it cannot show that a record was changed later. A report for
--    a lender needs to mark figures entered or edited long after the day.
alter table daily_logs add column if not exists created_at timestamptz;
update daily_logs set created_at = logged_at where created_at is null;
alter table daily_logs alter column created_at set default now();
alter table daily_logs alter column created_at set not null;

-- 3. Housing as a monthly cost. Fixes defect 8: a 6-week batch and a 60-week
--    batch were charged the same share. housing_batches stays for the old app.
alter table farmers add column if not exists housing_life_months int not null default 60;
do $$ begin
    alter table farmers add constraint farmers_housing_life_check check (housing_life_months > 0);
exception when duplicate_object then null; end $$;

-- 4. Consent and language, recorded at sign-up (Data Protection Act: notice and
--    consent at the point of collection, and proof that it was given).
alter table farmers add column if not exists consent_at timestamptz;
alter table farmers add column if not exists consent_version text;
alter table farmers add column if not exists locale text not null default 'en';

-- 5. Stop a farmer editing their own subscription or deleting their profile.
--    The row policy (auth.uid() = id) allowed updates to EVERY column, including
--    subscription_tier and subscription_status. Column-level privileges close that.
--    Deleting the profile is also blocked: it would orphan the farmer's flocks
--    (the foreign key sets farmer_id to NULL) instead of deleting them.
revoke insert, update, delete on farmers from anon, authenticated;
grant insert (id, name, phone, location, consent_at, consent_version, locale)
    on farmers to authenticated;
grant update (name, location, housing_cost, housing_batches, housing_life_months,
              consent_at, consent_version, locale)
    on farmers to authenticated;

--    Payment history is written by the server only.
revoke insert, update, delete on subscription_events from anon, authenticated;

-- 6. Operators: who may use the admin area. Rows are added by hand in the SQL
--    editor. Nobody can add themselves: there is no insert policy.
create table if not exists operators (
    id uuid primary key references auth.users(id) on delete cascade,
    name text not null,
    created_at timestamptz not null default now()
);
alter table operators enable row level security;
revoke insert, update, delete on operators from anon, authenticated;
do $$ begin
    create policy "operators_see_own_row" on operators for select using (auth.uid() = id);
exception when duplicate_object then null; end $$;

-- 7. Money and counts can never be negative.
do $$ begin
    alter table daily_logs add constraint daily_logs_birds_sold_check check (birds_sold >= 0);
exception when duplicate_object then null; end $$;
do $$ begin
    alter table daily_logs add constraint daily_logs_sale_amount_check check (sale_amount >= 0);
exception when duplicate_object then null; end $$;

-- 8. The status default was left as lower-case 'pending' when migration 03
--    changed the allowed values to 'Pending'. An insert that omitted status
--    would have been rejected. The Streamlit app always sent a status, so it
--    never showed, but the rebuild should not inherit the trap.
alter table vaccination_records alter column status set default 'Pending';
