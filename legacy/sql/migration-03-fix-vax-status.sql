-- Fix: same category of bug as migration-02 — the database only accepted
-- lowercase status values ('pending', 'given', 'skipped', 'n/a'), but the
-- app actually sends 'Pending', 'Given', 'Skipped', 'N/A'.

alter table vaccination_records drop constraint vaccination_records_status_check;
alter table vaccination_records add constraint vaccination_records_status_check
    check (status in ('Pending', 'Given', 'Skipped', 'N/A'));
