-- KukuData migration 04 — revenue & profit tracking
--
-- Adds the pieces needed to answer "did this batch make money?":
--   * per-flock prices (eggs, meat, feed) — editable, because prices vary by
--     region and move over time. Defaults come from Kenyan market data as of
--     mid-2026 and should be adjusted to what each farmer actually gets.
--   * per-day sales (birds sold and what they fetched)
--
-- Note `eggs_collected` already exists on daily_logs from the original schema
-- but was never being written to by the app — that gap is closed in this release.
--
-- Following the "store raw observations, not calculated values" principle:
-- egg counts, bird counts and amounts are stored; revenue and profit are
-- always computed on read, so improving the formula later automatically
-- improves every historical report.

alter table flocks add column if not exists egg_price numeric not null default 0;
alter table flocks add column if not exists meat_price_per_kg numeric not null default 0;
alter table flocks add column if not exists feed_price_per_bag numeric not null default 4100;

alter table daily_logs add column if not exists birds_sold int not null default 0;
alter table daily_logs add column if not exists sale_amount numeric not null default 0;
