-- The parts of the live structure the money migration touches, for local tests only.
set client_min_messages=warning;
create role anon; create role authenticated; create role service_role;
create schema auth; create schema app_private; grant usage on schema public,auth,app_private to authenticated;
create table auth.users(id uuid primary key,email text,email_confirmed_at timestamptz);
create function auth.uid() returns uuid language sql stable as $$select nullif(current_setting('test.uid',true),'')::uuid$$;
create table public.businesses(id uuid primary key,owner_id uuid,timezone text default 'America/Chicago',client_approval_terms text);
create table public.business_members(business_id uuid,user_id uuid,role text);
create table public.customers(id uuid primary key,business_id uuid,name text,address text,email text);
create table public.events(id uuid primary key default gen_random_uuid(),business_id uuid,customer_id uuid,title text,status text default 'inquiry',event_at timestamptz,menu_notes text,address text);
create table public.garnished_inquiries(id uuid primary key,business_id uuid,status text);
create table public.invoices(id uuid primary key default gen_random_uuid(),business_id uuid not null,customer_id uuid,event_id uuid,invoice_number text not null,status text not null default 'draft',
 issue_date date not null default current_date,due_date date,notes text,tax_amount numeric not null default 0,discount_amount numeric not null default 0,deposit_required numeric not null default 0,created_at timestamptz not null default now(),
 payment_terms text,payment_methods text,reference_number text,event_service_notes text,fulfillment_method text not null default 'not_specified',delivery_address_mode text not null default 'saved',delivery_address text,delivery_place_name text,
 document_type text not null default 'invoice',source_inquiry_id uuid,client_order_details text,unique(business_id,invoice_number));
create table public.invoice_items(id uuid primary key default gen_random_uuid(),business_id uuid not null,invoice_id uuid not null,description text not null,quantity numeric not null default 1,unit_price numeric not null default 0,position integer not null default 0,item_category text);
create table public.payments(id uuid primary key default gen_random_uuid(),business_id uuid not null,invoice_id uuid not null,amount numeric not null check(amount>0),paid_at timestamptz not null default now(),method text,created_at timestamptz not null default now());
create table public.garnished_client_access(user_id uuid,business_id uuid,customer_id uuid);
create table public.garnished_client_approvals(id uuid primary key default gen_random_uuid(),business_id uuid,invoice_id uuid unique,customer_id uuid,approved_by uuid,approved_email text,terms_snapshot text,invoice_snapshot jsonb,approved_at timestamptz default now());
create table public.garnished_email_log(id uuid primary key default gen_random_uuid(),business_id uuid,kind text);
create table public.garnished_email_templates(business_id uuid,kind text check (kind in ('receipt')));
create function app_private.is_manager(bid uuid) returns boolean language sql stable security definer set search_path to '' as
 $$select auth.uid() is not null and exists(select 1 from public.businesses b where b.id=bid and (b.owner_id=auth.uid() or exists(select 1 from public.business_members m where m.business_id=bid and m.user_id=auth.uid() and m.role='manager')))$$;
alter table public.events add constraint events_status_check check (status in ('inquiry','quoted','confirmed','in_prep','completed','cancelled'));
grant all on all tables in schema public to authenticated;
\ir ../supabase/migrations/20261222190000_garnished_deposit_payment_details.sql
\ir ../supabase/migrations/20261122_approved_order_to_calendar.sql
