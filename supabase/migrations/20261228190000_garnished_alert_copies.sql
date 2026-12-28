-- Extra addresses that get a copy of Garnished's own alerts. Read only by the server; no signed-in or public access.
create table if not exists public.garnished_alert_copies(
 business_id uuid not null references public.businesses(id) on delete cascade,
 email text not null check (email ~ '^[^[:space:]@]+@[^[:space:]@]+\.[^[:space:]@]+$'),
 created_at timestamptz not null default now(),
 primary key (business_id,email)
);
alter table public.garnished_alert_copies enable row level security;
revoke all on public.garnished_alert_copies from anon, authenticated;
grant select on public.garnished_alert_copies to service_role;
