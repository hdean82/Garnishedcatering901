-- Clients could not approve. This older trigger set the event to 'approved', which events_status_check does not allow,
-- so the whole approval was undone. garnished_approve_invoice already links or creates the event as 'quoted',
-- and a 50% payment then confirms it.
drop trigger if exists garnished_approved_order_calendar on public.garnished_client_approvals;
drop function if exists public.garnished_queue_approved_order();
