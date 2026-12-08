-- KukuData migration 05 — backfill prices on existing flocks
--
-- Migration 04 added the price columns with a default of 0, which is safe but
-- means any flock created BEFORE that migration ran has no prices set. With an
-- egg price of zero, eggs × 0 = no revenue, so the Profit page showed only
-- feed cost and every batch looked like a loss.
--
-- This fills in the same breed-based starting prices that new flocks now get.
-- It only touches rows that are still at 0, so any price you have already
-- adjusted by hand is left exactly as it is.

update flocks set egg_price = 15 where breed_type = 'Layers'   and egg_price = 0;
update flocks set egg_price = 25 where breed_type = 'Kienyeji' and egg_price = 0;
-- Broilers intentionally stay at 0 — they don't lay.

update flocks set meat_price_per_kg = 400 where breed_type in ('Layers', 'Broilers')
    and meat_price_per_kg = 0;
update flocks set meat_price_per_kg = 500 where breed_type = 'Kienyeji'
    and meat_price_per_kg = 0;

update flocks set feed_price_per_bag = 4500 where breed_type = 'Broilers'
    and feed_price_per_bag = 4100;
update flocks set feed_price_per_bag = 3900 where breed_type in ('Layers', 'Kienyeji')
    and feed_price_per_bag = 4100;

-- Older daily_logs rows were saved before feed_cost was being written, so they
-- have a cost of 0. Fill those in from the feed actually recorded and the
-- flock's price. Rows that already have a cost are left untouched.
update daily_logs dl
set feed_cost = round((dl.feed_kg / 50.0) * f.feed_price_per_bag, 2)
from flocks f
where dl.flock_id = f.id
  and coalesce(dl.feed_cost, 0) = 0
  and coalesce(dl.feed_kg, 0) > 0;
