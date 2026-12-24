-- Adds an optional Setup / Arrival note to events, in the team's own words. Changes no existing record and sends nothing.
-- The events rules already let the team read it and only an owner or manager change it.
alter table public.events add column if not exists setup_time text;
alter table public.events drop constraint if exists events_setup_time_length;
alter table public.events add constraint events_setup_time_length check (setup_time is null or length(setup_time)<=80);
