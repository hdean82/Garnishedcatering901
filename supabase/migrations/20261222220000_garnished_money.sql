-- Money: quote expiration, Turn Into Invoice, payment status, receipts and food groups.
-- Adds to what is there. No existing quote, invoice, payment or email is changed, and nothing here sends email.

-- 1. Quotes can expire. Blank means no limit, so existing documents are unaffected.
alter table public.invoices add column if not exists expires_on date;
-- When a quote became an invoice.
alter table public.invoices add column if not exists turned_into_invoice_at timestamptz;

-- The last day still counts, by the business's own calendar.
create or replace function public.garnished_quote_expired(p_invoice public.invoices)
returns boolean language sql stable set search_path to '' as $$
 select p_invoice.document_type='quote' and p_invoice.expires_on is not null and p_invoice.expires_on <
  (now() at time zone coalesce((select b.timezone from public.businesses b where b.id=p_invoice.business_id),'America/Chicago'))::date
$$;
revoke all on function public.garnished_quote_expired(public.invoices) from public,anon,authenticated;

-- Same as before, plus the expiration date.
CREATE OR REPLACE FUNCTION public.create_garnished_invoice_with_items(p_business_id uuid, p_invoice jsonb, p_items jsonb)
 RETURNS uuid
 LANGUAGE plpgsql
 SET search_path TO ''
AS $function$
declare v_id uuid; v_item jsonb; v_count int; v_status text;
begin
 if auth.uid() is null then raise exception 'Sign in first'; end if;
 if not exists(select 1 from public.businesses b where b.id=p_business_id and b.owner_id=auth.uid())
  and not exists(select 1 from public.business_members m where m.business_id=p_business_id and m.user_id=auth.uid() and m.role='manager')
 then raise exception 'Only managers can create invoices'; end if;
 if jsonb_typeof(p_invoice)<>'object' then raise exception 'Invalid invoice'; end if;
 if coalesce(pg_catalog.btrim(p_invoice->>'invoice_number'),'')='' then raise exception 'Invoice number required'; end if;
 if jsonb_typeof(p_items)<>'array' then raise exception 'Items must be a list'; end if;
 v_count:=jsonb_array_length(p_items);
 if v_count<1 or v_count>50 then raise exception 'Add 1 to 50 items'; end if;
 perform pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended(p_business_id::text,42));
 if exists(select 1 from public.invoices where business_id=p_business_id and lower(invoice_number)=lower(p_invoice->>'invoice_number')) then raise exception 'Invoice number already in use'; end if;
 for v_item in select value from jsonb_array_elements(p_items) loop
  if coalesce(pg_catalog.btrim(v_item->>'description'),'')='' or
    (v_item->>'quantity')::numeric<=0 or (v_item->>'unit_price')::numeric<0
  then raise exception 'Each item needs a name, positive quantity and nonnegative price'; end if;
 end loop;
 insert into public.invoices(business_id,invoice_number,customer_id,event_id,issue_date,due_date,deposit_required,tax_amount,discount_amount,reference_number,event_service_notes,payment_terms,payment_methods,notes,client_order_details)
 values(p_business_id,p_invoice->>'invoice_number',nullif(p_invoice->>'customer_id','')::uuid,nullif(p_invoice->>'event_id','')::uuid,coalesce(nullif(p_invoice->>'issue_date','')::date,current_date),nullif(p_invoice->>'due_date','')::date,coalesce(nullif(p_invoice->>'deposit_required','')::numeric,0),coalesce(nullif(p_invoice->>'tax_amount','')::numeric,0),coalesce(nullif(p_invoice->>'discount_amount','')::numeric,0),nullif(p_invoice->>'reference_number',''),nullif(p_invoice->>'event_service_notes',''),nullif(p_invoice->>'payment_terms',''),nullif(p_invoice->>'payment_methods',''),nullif(p_invoice->>'notes',''),nullif(pg_catalog.btrim(p_invoice->>'client_order_details'),''))
 returning id into v_id;
 for v_item in select value from jsonb_array_elements(p_items) loop
  insert into public.invoice_items(business_id,invoice_id,description,item_category,quantity,unit_price,position)
  values(p_business_id,v_id,v_item->>'description',nullif(v_item->>'item_category',''),(v_item->>'quantity')::numeric,(v_item->>'unit_price')::numeric,coalesce(nullif(v_item->>'position','')::integer,0));
 end loop;
 if coalesce(p_invoice->>'fulfillment_method','not_specified') not in ('not_specified','pickup','delivery') then raise exception 'Invalid fulfillment method'; end if;
 if coalesce(p_invoice->>'delivery_address_mode','saved') not in ('saved','custom') then raise exception 'Invalid delivery address selection'; end if;
 if p_invoice->>'fulfillment_method'='delivery' and p_invoice->>'delivery_address_mode'='custom'
   and coalesce(pg_catalog.btrim(p_invoice->>'delivery_address'),'')=''
 then raise exception 'Enter a custom delivery address'; end if;
 if p_invoice->>'fulfillment_method'='delivery' and p_invoice->>'delivery_address_mode'='saved'
   and not exists(
     select 1 from public.customers c where c.business_id=p_business_id
       and c.id=nullif(p_invoice->>'customer_id','')::uuid
       and length(pg_catalog.btrim(coalesce(c.address,'')))>0
   )
   and not exists(
     select 1 from public.events e where e.business_id=p_business_id
       and e.id=nullif(p_invoice->>'event_id','')::uuid
       and length(pg_catalog.btrim(coalesce(e.address,'')))>0
   )
 then raise exception 'No saved delivery address is available; enter the delivery address'; end if;
 update public.invoices set
    fulfillment_method=coalesce(p_invoice->>'fulfillment_method','not_specified'),
    delivery_address_mode=case when p_invoice->>'fulfillment_method'='delivery'
      then coalesce(p_invoice->>'delivery_address_mode','saved') else 'saved' end,
    delivery_address=case when p_invoice->>'fulfillment_method'='delivery'
      and p_invoice->>'delivery_address_mode'='custom'
      then nullif(pg_catalog.btrim(p_invoice->>'delivery_address'),'') else null end,
    delivery_place_name=case when p_invoice->>'fulfillment_method'='delivery'
      then nullif(pg_catalog.btrim(p_invoice->>'delivery_place_name'),'') else null end
 where id=v_id and business_id=p_business_id;
 if coalesce(p_invoice->>'document_type','invoice') not in ('invoice','quote') then raise exception 'Invalid document type'; end if;
 update public.invoices set document_type=coalesce(p_invoice->>'document_type','invoice'),
  expires_on=case when p_invoice->>'document_type'='quote' then nullif(p_invoice->>'expires_on','')::date end where id=v_id and business_id=p_business_id;
 if nullif(p_invoice->>'source_inquiry_id','') is not null then
  if not exists(select 1 from public.garnished_inquiries q where q.id=(p_invoice->>'source_inquiry_id')::uuid and q.business_id=p_business_id) then raise exception 'Inquiry does not belong to this business'; end if;
  update public.invoices set source_inquiry_id=(p_invoice->>'source_inquiry_id')::uuid where id=v_id and business_id=p_business_id;
  update public.garnished_inquiries set status='quoted' where id=(p_invoice->>'source_inquiry_id')::uuid and business_id=p_business_id and status in ('new','contacted','quoted');
 end if;
 return v_id;
end;
$function$;

-- 2. Same as before, but an expired quote can't be approved.
CREATE OR REPLACE FUNCTION public.garnished_approve_invoice(p_invoice_id uuid, p_accept boolean)
 RETURNS jsonb
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO ''
AS $function$
declare v_user uuid:=auth.uid();v_email text;v_i public.invoices%rowtype;v_terms text;v_record uuid;v_snapshot jsonb;v_count int;
begin
 if v_user is null then raise exception 'Sign in first'; end if;
 if p_accept is distinct from true then raise exception 'You must accept the terms'; end if;
 select u.email into v_email from auth.users u where u.id=v_user and u.email_confirmed_at is not null;
 if v_email is null then raise exception 'Verify your email to approve'; end if;
 select * into v_i from public.invoices where id=p_invoice_id and status in ('sent','partial','paid','overdue') for share;
 if not found then raise exception 'This invoice is not open for approval'; end if;
 if not exists(select 1 from public.garnished_client_access ca where ca.user_id=v_user and ca.business_id=v_i.business_id and ca.customer_id=v_i.customer_id) then raise exception 'Access denied'; end if;
 if public.garnished_quote_expired(v_i) then raise exception 'This quote has expired. Message Garnished for an updated one'; end if;
 select pg_catalog.btrim(b.client_approval_terms) into v_terms from public.businesses b where b.id=v_i.business_id;
 if coalesce(v_terms,'')='' then raise exception 'Garnished must publish terms before approvals are enabled'; end if;
 if exists(select 1 from public.garnished_client_approvals a where a.invoice_id=v_i.id) then raise exception 'Already approved'; end if;
 select count(*) into v_count from public.invoice_items it where it.invoice_id=v_i.id and it.business_id=v_i.business_id;
 if v_count=0 then raise exception 'Invoice has no items'; end if;
 select jsonb_build_object(
 'document_type',v_i.document_type,'invoice_number',v_i.invoice_number,'issue_date',v_i.issue_date,'due_date',v_i.due_date,'expires_on',v_i.expires_on,
 'notes',v_i.notes,'fulfillment_method',v_i.fulfillment_method,'delivery_place_name',v_i.delivery_place_name,
 'delivery_address',v_i.delivery_address,'status_at_approval',v_i.status,
 'tax_amount',v_i.tax_amount,'discount_amount',v_i.discount_amount,'deposit_required',v_i.deposit_required,
 'items',(select coalesce(jsonb_agg(jsonb_build_object('description',it.description,'quantity',it.quantity,'unit_price',it.unit_price,'category',it.item_category) order by it.position),'[]'::jsonb) from public.invoice_items it where it.invoice_id=v_i.id and it.business_id=v_i.business_id),
 'payments',(select coalesce(jsonb_agg(jsonb_build_object('amount',p.amount,'paid_at',p.paid_at)),'[]'::jsonb) from public.payments p where p.invoice_id=v_i.id and p.business_id=v_i.business_id)
 ) into v_snapshot;
 insert into public.garnished_client_approvals(business_id,invoice_id,customer_id,approved_by,approved_email,terms_snapshot,invoice_snapshot)
 values(v_i.business_id,v_i.id,v_i.customer_id,v_user,v_email,v_terms,v_snapshot) returning id into v_record;
 if v_i.event_id is not null then
   update public.events set status='quoted'
   where id=v_i.event_id and business_id=v_i.business_id and customer_id=v_i.customer_id and status='inquiry';
 else
   insert into public.events(business_id,customer_id,title,status,event_at,menu_notes)
   values(v_i.business_id,v_i.customer_id,coalesce(v_i.document_type,'invoice')||' '||v_i.invoice_number||' — approved', 'quoted',null,'Approved catering document. Date is held once the 50% deposit is received. Confirm service date and time before scheduling.')
   returning id into v_record;
   update public.invoices set event_id=v_record where id=v_i.id and business_id=v_i.business_id;
 end if;
 -- If a deposit was already recorded before approval, book the date now.
 perform public.garnished_book_if_deposit_met(v_i.id);
 return jsonb_build_object('approved',true,'approval_id',(select a.id from public.garnished_client_approvals a where a.invoice_id=v_i.id));
end $function$;

-- 3. Food groups: foods often served together. There is no price here on purpose; each event is priced on its quote.
create table if not exists public.garnished_food_groups(
 id uuid primary key default gen_random_uuid(),
 business_id uuid not null references public.businesses(id) on delete cascade,
 name text not null check (length(btrim(name)) between 1 and 80),
 items jsonb not null check (case when jsonb_typeof(items)='array' then jsonb_array_length(items) between 1 and 30 else false end and length(items::text)<=12000),
 created_at timestamptz not null default now(),
 updated_at timestamptz not null default now());
create index if not exists garnished_food_groups_business on public.garnished_food_groups(business_id,name);
alter table public.garnished_food_groups enable row level security;
revoke all on public.garnished_food_groups from anon,authenticated;
grant select,insert,update,delete on public.garnished_food_groups to authenticated;
grant all on public.garnished_food_groups to service_role;
drop policy if exists garnished_food_groups_manage on public.garnished_food_groups;
create policy garnished_food_groups_manage on public.garnished_food_groups for all to authenticated
 using (app_private.is_manager(business_id)) with check (app_private.is_manager(business_id));

-- 4. A payment marks a shared invoice Partially Paid or Paid. Quotes, drafts and void invoices keep their status.
create or replace function public.garnished_sync_paid_status(p_invoice_id uuid)
returns void language plpgsql security definer set search_path to '' as $$
declare v_i public.invoices%rowtype; v_total numeric; v_paid numeric;
begin
 select * into v_i from public.invoices where id=p_invoice_id for update;
 if not found or v_i.document_type<>'invoice' or v_i.status not in ('sent','partial','overdue') then return; end if;
 select round(greatest(0,coalesce(sum(it.quantity*it.unit_price),0)+v_i.tax_amount-v_i.discount_amount),2) into v_total
  from public.invoice_items it where it.invoice_id=v_i.id and it.business_id=v_i.business_id;
 select coalesce(sum(p.amount),0) into v_paid from public.payments p where p.invoice_id=v_i.id and p.business_id=v_i.business_id;
 if v_total>0 and v_paid>=v_total then update public.invoices set status='paid' where id=v_i.id;
 elsif v_paid>0 and v_i.status='sent' then update public.invoices set status='partial' where id=v_i.id;
 end if;
end $$;
revoke all on function public.garnished_sync_paid_status(uuid) from public,anon,authenticated;

create or replace function public.garnished_payment_books_date()
returns trigger language plpgsql security definer set search_path to '' as $$
begin
 perform public.garnished_sync_paid_status(new.invoice_id);
 perform public.garnished_book_if_deposit_met(new.invoice_id);
 return new;
end $$;
revoke all on function public.garnished_payment_books_date() from public,anon,authenticated;

-- 5. Turn Into Invoice: the same record, so its number, food, messages, payments and approval stay with it.
create or replace function public.garnished_turn_into_invoice(p_invoice_id uuid)
returns jsonb language plpgsql security definer set search_path to '' as $$
declare v_i public.invoices%rowtype; v_today date; v_zone text; v_due date;
begin
 if auth.uid() is null then raise exception 'Sign in first'; end if;
 select * into v_i from public.invoices where id=p_invoice_id for update;
 if not found or not app_private.is_manager(v_i.business_id) then raise exception 'Quote not found'; end if;
 if v_i.document_type<>'quote' then raise exception 'This is already an invoice'; end if;
 if v_i.status='void' then raise exception 'This quote is void'; end if;
 if not exists(select 1 from public.invoice_items it where it.invoice_id=v_i.id and it.business_id=v_i.business_id) then raise exception 'Add at least one item first'; end if;
 select coalesce(b.timezone,'America/Chicago') into v_zone from public.businesses b where b.id=v_i.business_id;
 v_today:=(now() at time zone v_zone)::date;
 -- The rest is due 7 days before the event, or today when the event is closer than that.
 select greatest((e.event_at at time zone v_zone)::date-7,v_today) into v_due from public.events e
  where e.id=v_i.event_id and e.business_id=v_i.business_id and e.event_at is not null;
 update public.invoices set document_type='invoice',issue_date=v_today,due_date=coalesce(v_due,due_date),turned_into_invoice_at=now() where id=v_i.id;
 perform public.garnished_sync_paid_status(v_i.id);
 perform public.garnished_book_if_deposit_met(v_i.id);
 return jsonb_build_object('id',v_i.id,'due_date',coalesce(v_due,v_i.due_date));
end $$;
revoke all on function public.garnished_turn_into_invoice(uuid) from public,anon;
grant execute on function public.garnished_turn_into_invoice(uuid) to authenticated;

-- 6. Which payment a receipt was for.
alter table public.garnished_email_log add column if not exists payment_id uuid references public.payments(id) on delete set null;
create index if not exists garnished_email_log_payment on public.garnished_email_log(payment_id) where payment_id is not null;

-- 7. Two more editable emails.
alter table public.garnished_email_templates drop constraint if exists garnished_email_templates_kind_check;
alter table public.garnished_email_templates add constraint garnished_email_templates_kind_check
 check (kind in ('request_received','daily_reminder','client_invite','team_invite','quote_ready','quote_reminder','approved',
  'deposit_reminder','deposit_received','balance_reminder','receipt','event_details','thank_you'));
