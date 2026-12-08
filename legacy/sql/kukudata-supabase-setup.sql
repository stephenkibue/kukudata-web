-- =============================================================================
-- KukuData — Supabase setup script
-- Paste this whole file into the Supabase SQL Editor and click "Run".
-- Safe to run once on a brand-new project.
-- =============================================================================

create extension if not exists pgcrypto;

-- -----------------------------------------------------------------------------
-- 1. farmers
-- -----------------------------------------------------------------------------
create table if not exists farmers (
    id uuid primary key default gen_random_uuid(),
    name text not null,
    phone text unique not null,
    location text,
    subscription_tier text not null default 'free',
    subscription_status text not null default 'trial',
    trial_ends_at timestamptz,
    created_at timestamptz not null default now()
);

create index if not exists idx_farmers_phone on farmers(phone);

-- -----------------------------------------------------------------------------
-- 2. flocks
-- -----------------------------------------------------------------------------
create table if not exists flocks (
    id uuid primary key default gen_random_uuid(),
    farmer_id uuid not null references farmers(id) on delete cascade,
    name text not null,
    breed_type text not null check (breed_type in ('layer', 'broiler', 'kienyeji')),
    initial_birds int not null check (initial_birds > 0),
    start_date date not null,
    target_fcr numeric not null default 2.0,
    target_mortality numeric not null default 5.0,
    target_weight_g numeric not null default 1500,
    created_at timestamptz not null default now(),
    unique (farmer_id, name)
);

create index if not exists idx_flocks_farmer on flocks(farmer_id);

-- -----------------------------------------------------------------------------
-- 3. daily_logs
--    Stores only raw observations (see architecture doc, section 4).
--    FCR, mortality rate, etc. are always computed on read, never stored here.
-- -----------------------------------------------------------------------------
create table if not exists daily_logs (
    id uuid primary key default gen_random_uuid(),
    flock_id uuid not null references flocks(id) on delete cascade,
    log_date date not null,
    mortality int not null default 0 check (mortality >= 0),
    eggs_collected int check (eggs_collected >= 0),
    weight_sample_g numeric check (weight_sample_g >= 0),
    feed_kg numeric check (feed_kg >= 0),
    feed_cost numeric check (feed_cost >= 0),
    notes text,
    logged_at timestamptz not null default now(),
    unique (flock_id, log_date)   -- the fix for the duplicate-date FCR bug, enforced by the database itself
);

create index if not exists idx_daily_logs_flock_date on daily_logs(flock_id, log_date desc);

-- -----------------------------------------------------------------------------
-- 4. vaccination_records
-- -----------------------------------------------------------------------------
create table if not exists vaccination_records (
    id uuid primary key default gen_random_uuid(),
    flock_id uuid not null references flocks(id) on delete cascade,
    vaccine_name text not null,
    scheduled_day int not null,
    status text not null default 'pending' check (status in ('pending', 'given', 'skipped', 'n/a')),
    date_given date,
    batch_no text,
    unique (flock_id, vaccine_name, scheduled_day)
);

create index if not exists idx_vax_flock_status on vaccination_records(flock_id, status);

-- -----------------------------------------------------------------------------
-- 5. symptom_checks — split into two tables so disease patterns can be
--    queried directly with SQL instead of unpacked from a JSON blob.
-- -----------------------------------------------------------------------------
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

-- -----------------------------------------------------------------------------
-- 6. subscription_events — a history, not just a single status field,
--    so upgrades/renewals/cancellations stay auditable over time.
-- -----------------------------------------------------------------------------
create table if not exists subscription_events (
    id uuid primary key default gen_random_uuid(),
    farmer_id uuid not null references farmers(id) on delete cascade,
    event_type text not null,   -- trial_started / payment_received / upgraded / downgraded / cancelled
    amount numeric,
    mpesa_receipt text,
    created_at timestamptz not null default now()
);

create index if not exists idx_subscription_events_farmer on subscription_events(farmer_id);

-- =============================================================================
-- Row Level Security
--
-- IMPORTANT — what this does and doesn't protect right now:
-- These policies check auth.uid() against farmer_id, which only matters once
-- farmers log in themselves via Supabase Auth (a later phase). Right now, with
-- only you operating the Streamlit console using the service role key, RLS is
-- bypassed entirely for you — that's expected and fine, since the service role
-- key is meant for trusted server-side use. Enabling RLS now just means it's
-- already correctly configured for the day farmers start logging in directly.
--
-- Never put the service role key in the Streamlit app's public code or in the
-- browser-based tool — only the anon key belongs there. See the architecture
-- doc for the full anon-vs-service-role-key explanation.
-- =============================================================================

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
    for all using (
        exists (
            select 1 from flocks
            where flocks.id = daily_logs.flock_id
            and flocks.farmer_id = auth.uid()
        )
    );

create policy "vax_through_owned_flocks" on vaccination_records
    for all using (
        exists (
            select 1 from flocks
            where flocks.id = vaccination_records.flock_id
            and flocks.farmer_id = auth.uid()
        )
    );

create policy "symptom_checks_through_owned_flocks" on symptom_checks
    for all using (
        exists (
            select 1 from flocks
            where flocks.id = symptom_checks.flock_id
            and flocks.farmer_id = auth.uid()
        )
    );

create policy "disease_predictions_through_owned_checks" on disease_predictions
    for all using (
        exists (
            select 1 from symptom_checks
            join flocks on flocks.id = symptom_checks.flock_id
            where symptom_checks.id = disease_predictions.check_id
            and flocks.farmer_id = auth.uid()
        )
    );

create policy "subscription_events_own_row" on subscription_events
    for all using (auth.uid() = farmer_id);

-- =============================================================================
-- Done. Next: Project Settings -> API to copy your Project URL, anon key,
-- and service role key (keep the service role key private and never share it).
-- =============================================================================
