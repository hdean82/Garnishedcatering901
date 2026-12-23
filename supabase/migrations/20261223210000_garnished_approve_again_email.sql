-- Adds the "Approve Again" email to the two lists of allowed email kinds. Changes no records and sends nothing.
alter table public.garnished_email_templates drop constraint if exists garnished_email_templates_kind_check;
alter table public.garnished_email_templates add constraint garnished_email_templates_kind_check
 check (kind in ('request_received','daily_reminder','client_invite','team_invite','quote_ready','quote_reminder','approved','approve_again',
  'deposit_reminder','deposit_received','balance_reminder','receipt','event_details','thank_you'));
alter table public.garnished_email_log drop constraint if exists garnished_email_log_kind_check;
alter table public.garnished_email_log add constraint garnished_email_log_kind_check
 check (kind in ('request_received','daily_reminder','client_invite','team_invite','quote_ready','quote_reminder','approved','approve_again',
  'deposit_reminder','deposit_received','balance_reminder','receipt','event_details','thank_you'));
