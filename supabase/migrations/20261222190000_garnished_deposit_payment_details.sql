-- Deposits, Sprinkle Me Silly style: customers pay 50% or the full amount by
-- Venmo, Zelle, Cash App or Apple Pay. No card checkout. Approval no longer
-- books the date; the date is held once at least 50% has been recorded.

alter table public.businesses
  add column if not exists pay_venmo text,
  add column if not exists pay_zelle text,
  add column if not exists pay_cashapp text,
  add column if not exists pay_applepay text;

alter table public.businesses
  drop constraint if exists businesses_pay_details_length;
alter table public.businesses
  add constraint businesses_pay_details_length check (
    coalesce(length(pay_venmo),0)<=100 and coalesce(length(pay_zelle),0)<=100
    and coalesce(length(pay_cashapp),0)<=100 and coalesce(length(pay_applepay),0)<=100);

-- Approval now marks the event as quoted (approved, waiting on deposit).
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
 select pg_catalog.btrim(b.client_approval_terms) into v_terms from public.businesses b where b.id=v_i.business_id;
 if coalesce(v_terms,'')='' then raise exception 'Garnished must publish terms before approvals are enabled'; end if;
 if exists(select 1 from public.garnished_client_approvals a where a.invoice_id=v_i.id) then raise exception 'Already approved'; end if;
 select count(*) into v_count from public.invoice_items it where it.invoice_id=v_i.id and it.business_id=v_i.business_id;
 if v_count=0 then raise exception 'Invoice has no items'; end if;
 select jsonb_build_object(
 'document_type',v_i.document_type,'invoice_number',v_i.invoice_number,'issue_date',v_i.issue_date,'due_date',v_i.due_date,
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

-- Books the event (status confirmed, request status booked) once at least
-- 50% of the document total has been recorded as paid. Never un-books.
CREATE OR REPLACE FUNCTION public.garnished_book_if_deposit_met(p_invoice_id uuid)
 RETURNS void
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO ''
AS $function$
declare v_i public.invoices%rowtype; v_total numeric; v_paid numeric;
begin
 select * into v_i from public.invoices where id=p_invoice_id;
 if not found or v_i.event_id is null or v_i.status in ('draft','void') then return; end if;
 select greatest(0, coalesce(sum(it.quantity*it.unit_price),0)+coalesce(v_i.tax_amount,0)-coalesce(v_i.discount_amount,0))
   into v_total from public.invoice_items it where it.invoice_id=v_i.id and it.business_id=v_i.business_id;
 select coalesce(sum(p.amount),0) into v_paid from public.payments p where p.invoice_id=v_i.id and p.business_id=v_i.business_id;
 if v_total<=0 or v_paid < round(v_total*0.5,2) then return; end if;
 update public.events set status='confirmed'
  where id=v_i.event_id and business_id=v_i.business_id and status in ('inquiry','quoted');
 if v_i.source_inquiry_id is not null then
  update public.garnished_inquiries set status='booked'
   where id=v_i.source_inquiry_id and status not in ('booked','closed');
 end if;
end $function$;

revoke all on function public.garnished_book_if_deposit_met(uuid) from public, anon, authenticated;

CREATE OR REPLACE FUNCTION public.garnished_payment_books_date()
 RETURNS trigger
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO ''
AS $function$
begin
 perform public.garnished_book_if_deposit_met(new.invoice_id);
 return new;
end $function$;

revoke all on function public.garnished_payment_books_date() from public, anon, authenticated;

drop trigger if exists garnished_payment_books_date on public.payments;
create trigger garnished_payment_books_date
 after insert or update of amount, invoice_id on public.payments
 for each row execute function public.garnished_payment_books_date();
