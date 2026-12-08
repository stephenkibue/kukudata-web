-- =============================================================================
-- KukuData — the database AS IT STANDS TODAY (before the rebuild)
--
-- This is the original setup script plus migrations 01 to 08, folded into one
-- file. It describes the live Supabase project. Do NOT run it against the live
-- project: those tables already exist and hold data.
--
-- Use it for two things only:
--   1. Reading, to understand the schema.
--   2. Creating a throwaway local or test database (supabase start, or a
--      second free Supabase project) so the rebuild is never tested on live data.
--
-- Verified: a database built from this file has the same structure as one built
-- from legacy/sql/ (setup + migrations 01-08), compared with pg_dump.
-- After this file, run migration-09-rebuild.sql.
-- =============================================================================

create extension if not exists pgcrypto;

-- 1. farmers — one row per farmer account. id equals the Supabase Auth user id.
create table if not exists farmers (
    id uuid primary key default gen_random_uuid(),
    name text not null,
    phone text unique not null,          -- phone digits (2547...) or the email, whichever they signed up with
    location text,
    subscription_tier text not null default 'free',
    subscription_status text not null default 'trial',
    trial_ends_at timestamptz,
    created_at timestamptz not null default now(),
    housing_cost numeric not null default 0,      -- total cost of house and equipment
    housing_batches int not null default 6        -- LEGACY: replaced by housing_life_months in migration 09
);
create index if not exists idx_farmers_phone on farmers(phone);

-- 2. flocks — a batch of birds. farmer_id is NULL for batches the operator
--    entered on a farmer's behalf (those use farmer_name / farmer_phone).
create table if not exists flocks (
    id uuid primary key default gen_random_uuid(),
    farmer_id uuid references farmers(id) on delete set null,
    name text not null,
    breed_type text not null check (breed_type in ('Broilers', 'Layers', 'Kienyeji')),
    initial_birds int not null check (initial_birds > 0),
    start_date date not null,
    target_fcr numeric not null default 2.0,
    target_mortality numeric not null default 5.0,
    target_weight_g numeric not null default 1500,
    created_at timestamptz not null default now(),
    farmer_name text,
    farmer_phone text,
    egg_price numeric not null default 0,           -- KSh per egg
    meat_price_per_kg numeric not null default 0,
    feed_price_per_bag numeric not null default 4100, -- KSh per 50 kg bag
    other_costs numeric not null default 0,         -- LEGACY single figure; itemised columns win when any is > 0
    closed_at date,
    cost_chicks numeric not null default 0,
    cost_vaccines numeric not null default 0,
    cost_labour numeric not null default 0,
    cost_other numeric not null default 0
);
create index if not exists idx_flocks_farmer on flocks(farmer_id);
create index if not exists idx_flocks_closed on flocks(closed_at);

-- 3. daily_logs — raw observations only. Ratios are always computed on read.
create table if not exists daily_logs (
    id uuid primary key default gen_random_uuid(),
    flock_id uuid not null references flocks(id) on delete cascade,
    log_date date not null,
    mortality int not null default 0 check (mortality >= 0),
    eggs_collected int check (eggs_collected >= 0),
    weight_sample_g numeric check (weight_sample_g >= 0),  -- NULL when the farmer did not weigh
    feed_kg numeric check (feed_kg >= 0),
    feed_cost numeric check (feed_cost >= 0),              -- stored per day at the price paid then
    notes text,
    logged_at timestamptz not null default now(),          -- rewritten on every save
    birds_sold int not null default 0,
    sale_amount numeric not null default 0,
    unique (flock_id, log_date)
);
create index if not exists idx_daily_logs_flock_date on daily_logs(flock_id, log_date desc);

-- 4. vaccination_records — one row per scheduled vaccine per flock.
create table if not exists vaccination_records (
    id uuid primary key default gen_random_uuid(),
    flock_id uuid not null references flocks(id) on delete cascade,
    vaccine_name text not null,
    scheduled_day int not null,
    status text not null default 'pending' check (status in ('Pending', 'Given', 'Skipped', 'N/A')),
    date_given date,
    batch_no text,
    unique (flock_id, vaccine_name, scheduled_day)
);
create index if not exists idx_vax_flock_status on vaccination_records(flock_id, status);

-- 5. symptom checker tables (created in August, never used by the Streamlit app)
create table if not exists symptom_checks (
    id uuid primary key default gen_random_uuid(),
    flock_id uuid not null references flocks(id) on delete cascade,
    symptoms text[] not null,
    created_at timestamptz not null default now()
);
create table if not exists disease_predictions (
    id uuid primary key default gen_random_uuid(),
    check_id uuid not null references symptom_checks(id) on delete cascade,
    disease text not null,
    score numeric not null,
    rank int not null
);
create index if not exists idx_disease_predictions_check on disease_predictions(check_id);

-- 6. subscription_events — payment history (unused so far)
create table if not exists subscription_events (
    id uuid primary key default gen_random_uuid(),
    farmer_id uuid not null references farmers(id) on delete cascade,
    event_type text not null,
    amount numeric,
    mpesa_receipt text,
    created_at timestamptz not null default now()
);
create index if not exists idx_subscription_events_farmer on subscription_events(farmer_id);

-- Row Level Security: a farmer sees only rows that trace back to their own id.
alter table farmers enable row level security;
alter table flocks enable row level security;
alter table daily_logs enable row level security;
alter table vaccination_records enable row level security;
alter table symptom_checks enable row level security;
alter table disease_predictions enable row level security;
alter table subscription_events enable row level security;

create policy "farmers_own_row" on farmers
    for all using (auth.uid() = id);

create policy "flocks_owner_access" on flocks
    for all using (auth.uid() = farmer_id);

create policy "logs_through_owned_flocks" on daily_logs
    for all using (exists (select 1 from flocks
        where flocks.id = daily_logs.flock_id and flocks.farmer_id = auth.uid()));

create policy "vax_through_owned_flocks" on vaccination_records
    for all using (exists (select 1 from flocks
        where flocks.id = vaccination_records.flock_id and flocks.farmer_id = auth.uid()));

create policy "symptom_checks_through_owned_flocks" on symptom_checks
    for all using (exists (select 1 from flocks
        where flocks.id = symptom_checks.flock_id and flocks.farmer_id = auth.uid()));

create policy "disease_predictions_through_owned_checks" on disease_predictions
    for all using (exists (select 1 from symptom_checks
        join flocks on flocks.id = symptom_checks.flock_id
        where symptom_checks.id = disease_predictions.check_id and flocks.farmer_id = auth.uid()));

create policy "subscription_events_own_row" on subscription_events
    for all using (auth.uid() = farmer_id);
