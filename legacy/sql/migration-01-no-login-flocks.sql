-- =============================================================================
-- KukuData — migration: adapt `flocks` for the current no-login stage
--
-- The original schema assumes farmers log in themselves (farmer_id matches a
-- real logged-in auth.uid()). Right now you're still entering data on farmers'
-- behalf (the concierge model), so this migration:
--   1. Makes farmer_id optional (nullable) instead of required
--   2. Adds farmer_name / farmer_phone as plain text directly on flocks, so
--      you can record who a flock belongs to without them having an account
--   3. Drops the (farmer_id, name) uniqueness rule — it breaks once farmer_id
--      is routinely null (Postgres treats every NULL as distinct, so it would
--      silently allow duplicate flock names). The flock's real identity is
--      always its `id`, not its name.
--
-- Safe to run once, after the original setup script.
-- =============================================================================

alter table flocks alter column farmer_id drop not null;

alter table flocks add column if not exists farmer_name text;
alter table flocks add column if not exists farmer_phone text;

alter table flocks drop constraint if exists flocks_farmer_id_name_key;

alter table flocks drop constraint if exists flocks_farmer_id_fkey;
alter table flocks add constraint flocks_farmer_id_fkey
    foreign key (farmer_id) references farmers(id) on delete set null;
