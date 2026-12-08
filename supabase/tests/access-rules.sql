-- Access-rules test for a LOCAL PostgreSQL only. Never run on a real project:
-- it inserts test users and rows.
--
-- Run with psql, in this order, on an empty database:
--   psql -d kukutest -f supabase/tests/local-supabase-stand-in.sql
--   psql -d kukutest -f supabase/schema-current.sql
--   psql -d kukutest -f supabase/migration-09-rebuild.sql
--   psql -d kukutest -f supabase/tests/access-rules.sql
--
-- Expected: T2, T3, T5, T7 (twice), T8 and T9 (twice) each print an ERROR.
-- Those errors are the test passing. T10 shows shows_as_edited = t.
-- T11 shows four zeros. The last line shows 1 flock, mortality 2, status Pending.
\set A '11111111-1111-1111-1111-111111111111'
\set B '22222222-2222-2222-2222-222222222222'
insert into auth.users values (:'A'), (:'B');
set role authenticated;
select set_config('request.jwt.claim.sub', :'A', false) \gset
\echo T1 farmer A creates own profile the way BOTH apps do (id, phone, name):
insert into farmers (id, phone, name) values (:'A', '254700000001', 'Asha');
\echo T2 A tries to sign up as paid (must fail):
insert into farmers (id, phone, name, subscription_tier) values (:'A', 'x', 'x', 'paid');
\echo T3 A upgrades own subscription (must fail):
update farmers set subscription_tier = 'paid' where id = :'A';
\echo T4 A sets housing (must work, old and new columns):
update farmers set housing_cost = 120000, housing_batches = 6, housing_life_months = 60, consent_at = now(), consent_version = 'v1' where id = :'A';
\echo T5 A deletes own profile (must fail):
delete from farmers where id = :'A';
\echo T6 A creates a flock, vaccination rows without status, and a daily log:
insert into flocks (id, farmer_id, name, breed_type, initial_birds, start_date) values ('aaaaaaaa-0000-0000-0000-000000000001', :'A', 'House 1', 'Layers', 300, '2026-11-01');
insert into vaccination_records (flock_id, vaccine_name, scheduled_day) values ('aaaaaaaa-0000-0000-0000-000000000001', 'Marek''s Disease', 0);
insert into daily_logs (flock_id, log_date, mortality, eggs_collected, eggs_lost, feed_kg, feed_cost) values ('aaaaaaaa-0000-0000-0000-000000000001', '2026-11-20', 1, 240, 6, 34.5, 2691);
\echo T7 A creates a flock owned by nobody or by B (both must fail):
insert into flocks (farmer_id, name, breed_type, initial_birds, start_date) values (null, 'x', 'Layers', 1, '2026-11-01');
insert into flocks (farmer_id, name, breed_type, initial_birds, start_date) values (:'B', 'x', 'Layers', 1, '2026-11-01');
\echo T8 negative eggs_lost (must fail):
update daily_logs set eggs_lost = -1;
\echo T9 A adds self as operator / writes a payment (must fail):
insert into operators (id, name) values (:'A', 'me');
insert into subscription_events (farmer_id, event_type, amount) values (:'A', 'payment_received', 300);
select pg_sleep(0.05);
\echo T10 A edits the day again (upsert as the apps do): created_at must stay, logged_at must move
insert into daily_logs (flock_id, log_date, mortality, eggs_collected, feed_kg, feed_cost, logged_at) values ('aaaaaaaa-0000-0000-0000-000000000001', '2026-11-20', 2, 238, 34.5, 2691, clock_timestamp())
  on conflict (flock_id, log_date) do update set mortality = excluded.mortality, eggs_collected = excluded.eggs_collected, logged_at = excluded.logged_at;
select mortality, eggs_collected, eggs_lost, (logged_at > created_at) as shows_as_edited from daily_logs;
select set_config('request.jwt.claim.sub', :'B', false) \gset
\echo T11 farmer B sees of A: farmers, flocks, logs, vaccinations (all must be 0):
select (select count(*) from farmers) f, (select count(*) from flocks) fl, (select count(*) from daily_logs) l, (select count(*) from vaccination_records) v;
\echo T12 B edits or deletes A data (must change 0 rows):
update daily_logs set mortality = 99; delete from flocks;
reset role;
select count(*) as flocks_still_there, (select mortality from daily_logs) as mortality, (select status from vaccination_records) as vax_status from flocks;
