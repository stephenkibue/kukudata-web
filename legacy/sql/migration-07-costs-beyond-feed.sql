-- KukuData migration 07 — costs beyond feed
--
-- Until now "profit" meant revenue minus feed, which is a feed margin rather
-- than a bottom line. Feed is the dominant cost in Kenyan poultry (commonly
-- 60-70% of revenue), but chicks, vaccines and labour are real money and a
-- farmer deciding whether a batch worked needs them counted.
--
-- Two kinds of cost, kept separate on purpose:
--
--   * PER BATCH (flocks.other_costs) — chicks, vaccines, medicine, labour,
--     transport. Spent on this specific flock.
--
--   * FARM-LEVEL (farmers.housing_cost) — the chicken house, feeders,
--     drinkers, brooders. Reference budgets put a starter setup near
--     KSh 70,000. Charging that to one batch would swamp it and make every
--     new flock look ruinous, so it's held once per farm and spread across
--     housing_batches — the number of batches the farmer expects it to serve
--     before needing replacement.
--
-- Following the "store raw observations, not calculated values" principle,
-- the amortised share is computed on read. Change the batch count later and
-- every past report corrects itself.

alter table flocks add column if not exists other_costs numeric not null default 0;

alter table farmers add column if not exists housing_cost numeric not null default 0;
alter table farmers add column if not exists housing_batches int not null default 6;
