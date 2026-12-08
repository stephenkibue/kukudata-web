-- KukuData migration 08 — closing batches and itemised costs
--
-- 1. CLOSING A BATCH
--    Broilers finish in six weeks but the flock stays in the picker forever.
--    After a year a farmer is scrolling past eight dead batches to reach the
--    live one, and finished flocks still count toward farm totals as though
--    the birds were still eating.
--
--    `closed_at` marks a batch as finished. Nothing is deleted: the records
--    stay for history, reports and comparing this cycle against the last.
--
-- 2. ITEMISED COSTS
--    other_costs was one box for chicks, vaccines, medicine and labour
--    together, so a farmer could see their margin was thin but not which cost
--    was eating it. These four columns split it out.
--
--    other_costs is kept and still works. On read the app prefers the sum of
--    the itemised columns when any are filled, and falls back to other_costs
--    otherwise, so nobody's existing figure silently disappears.

alter table flocks add column if not exists closed_at date;

alter table flocks add column if not exists cost_chicks numeric not null default 0;
alter table flocks add column if not exists cost_vaccines numeric not null default 0;
alter table flocks add column if not exists cost_labour numeric not null default 0;
alter table flocks add column if not exists cost_other numeric not null default 0;

create index if not exists idx_flocks_closed on flocks(closed_at);
