-- Fix: the flocks table only accepted lowercase breed types ('layer',
-- 'broiler', 'kienyeji'), but the app actually sends 'Broilers', 'Layers',
-- 'Kienyeji' — every flock creation was being silently rejected by this
-- mismatch. This updates the rule to match what the app really sends.

alter table flocks drop constraint flocks_breed_type_check;
alter table flocks add constraint flocks_breed_type_check
    check (breed_type in ('Broilers', 'Layers', 'Kienyeji'));
