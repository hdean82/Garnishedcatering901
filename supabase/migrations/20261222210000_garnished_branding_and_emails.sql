-- Branding, editable email wording and a record of tapped emails. Nothing here sends email or changes existing records.

-- Heading style, social links, sign-off, layout and switches. Null means "not set up": everything keeps its original look.
alter table public.businesses add column if not exists branding jsonb;
alter table public.businesses drop constraint if exists businesses_branding_shape;
alter table public.businesses add constraint businesses_branding_shape
  check (branding is null or (jsonb_typeof(branding)='object' and length(branding::text)<=4000));

-- The owner's wording. No row means the original wording, so Reset simply removes the row.
create table if not exists public.garnished_email_templates(
  business_id uuid not null references public.businesses(id) on delete cascade,
  kind text not null check (kind in ('request_received','daily_reminder','client_invite','team_invite','quote_ready','approved',
    'deposit_received','balance_reminder','receipt','event_details','thank_you')),
  subject text not null check (length(btrim(subject)) between 1 and 150),
  message text not null check (length(btrim(message)) between 1 and 3000),
  button text not null default '' check (length(button)<=40),
  updated_at timestamptz not null default now(),
  primary key (business_id,kind));
alter table public.garnished_email_templates enable row level security;
revoke all on public.garnished_email_templates from anon,authenticated;
grant select,insert,update,delete on public.garnished_email_templates to authenticated;
grant all on public.garnished_email_templates to service_role;
drop policy if exists garnished_email_templates_read on public.garnished_email_templates;
create policy garnished_email_templates_read on public.garnished_email_templates for select to authenticated using (app_private.is_member(business_id));
drop policy if exists garnished_email_templates_add on public.garnished_email_templates;
create policy garnished_email_templates_add on public.garnished_email_templates for insert to authenticated
  with check (exists(select 1 from public.businesses b where b.id=business_id and b.owner_id=(select auth.uid())));
drop policy if exists garnished_email_templates_edit on public.garnished_email_templates;
create policy garnished_email_templates_edit on public.garnished_email_templates for update to authenticated
  using (exists(select 1 from public.businesses b where b.id=business_id and b.owner_id=(select auth.uid())))
  with check (exists(select 1 from public.businesses b where b.id=business_id and b.owner_id=(select auth.uid())));
drop policy if exists garnished_email_templates_reset on public.garnished_email_templates;
create policy garnished_email_templates_reset on public.garnished_email_templates for delete to authenticated
  using (exists(select 1 from public.businesses b where b.id=business_id and b.owner_id=(select auth.uid())));

-- What was sent, to whom and when. Only the send-garnished-email function writes here.
create table if not exists public.garnished_email_log(
  id uuid primary key default gen_random_uuid(),
  business_id uuid not null references public.businesses(id) on delete cascade,
  kind text not null,
  invoice_id uuid references public.invoices(id) on delete set null,
  customer_id uuid references public.customers(id) on delete set null,
  recipient text not null,
  subject text not null,
  test boolean not null default false,
  status text not null default 'sending' check (status in ('sending','sent','failed','unsure')),
  provider_id text,
  sent_by uuid references auth.users(id) on delete set null,
  request_id uuid not null unique,
  created_at timestamptz not null default now());
create index if not exists garnished_email_log_business_time on public.garnished_email_log(business_id,created_at desc);
create index if not exists garnished_email_log_invoice on public.garnished_email_log(invoice_id);
create index if not exists garnished_email_log_customer on public.garnished_email_log(customer_id);
alter table public.garnished_email_log enable row level security;
revoke all on public.garnished_email_log from anon,authenticated;
grant select on public.garnished_email_log to authenticated;
grant all on public.garnished_email_log to service_role;
drop policy if exists garnished_email_log_read on public.garnished_email_log;
create policy garnished_email_log_read on public.garnished_email_log for select to authenticated using (app_private.is_manager(business_id));

-- Public folder for the logo, so it shows in emails. Files sit under the business id and only its owner can change them.
insert into storage.buckets(id,name,public,file_size_limit,allowed_mime_types)
values('garnished-branding','garnished-branding',true,1048576,array['image/png','image/jpeg','image/webp'])
on conflict (id) do nothing;
drop policy if exists garnished_branding_owner on storage.objects;
create policy garnished_branding_owner on storage.objects for all to authenticated
  using (bucket_id='garnished-branding' and exists(select 1 from public.businesses b where b.id::text=(storage.foldername(objects.name))[1] and b.owner_id=(select auth.uid())))
  with check (bucket_id='garnished-branding' and exists(select 1 from public.businesses b where b.id::text=(storage.foldername(objects.name))[1] and b.owner_id=(select auth.uid())));
