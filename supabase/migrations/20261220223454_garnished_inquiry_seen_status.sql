-- Allow the shared Seen stage without changing any existing inquiry.
alter table public.garnished_inquiries
  drop constraint garnished_inquiries_status_check,
  add constraint garnished_inquiries_status_check
    check (status in ('new','seen','contacted','quoted','booked','closed'));
