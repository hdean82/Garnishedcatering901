-- Clients open a quote or invoice from a private link with no password. Approving needs a 6-digit code sent to their email.
-- Changes no existing record and sends nothing.
create table if not exists public.garnished_quote_links(
 id uuid primary key default gen_random_uuid(),
 code uuid not null unique default gen_random_uuid(),
 business_id uuid not null references public.businesses(id) on delete cascade,
 invoice_id uuid not null references public.invoices(id) on delete cascade,
 customer_id uuid not null references public.customers(id) on delete cascade,
 recipient_email text not null,
 created_at timestamptz not null default now(),
 last_sent_at timestamptz not null default now(),
 revoked_at timestamptz);
create unique index if not exists garnished_quote_links_active on public.garnished_quote_links(invoice_id,recipient_email) where revoked_at is null;
alter table public.garnished_quote_links enable row level security;
revoke all on public.garnished_quote_links from anon,authenticated;
grant select(id,business_id,invoice_id,recipient_email,created_at,last_sent_at,revoked_at) on public.garnished_quote_links to authenticated;
grant update(revoked_at) on public.garnished_quote_links to authenticated;
grant all on public.garnished_quote_links to service_role;
drop policy if exists garnished_quote_links_read on public.garnished_quote_links;
create policy garnished_quote_links_read on public.garnished_quote_links for select to authenticated using (app_private.is_manager(business_id));
drop policy if exists garnished_quote_links_off on public.garnished_quote_links;
create policy garnished_quote_links_off on public.garnished_quote_links for update to authenticated using (app_private.is_manager(business_id)) with check (app_private.is_manager(business_id));

create table if not exists public.garnished_quote_codes(
 id uuid primary key default gen_random_uuid(),
 link_id uuid not null references public.garnished_quote_links(id) on delete cascade,
 code_hash text not null,
 fingerprint text not null,
 attempts integer not null default 0,
 created_at timestamptz not null default now(),
 used_at timestamptz);
create index if not exists garnished_quote_codes_link on public.garnished_quote_codes(link_id,created_at desc);
alter table public.garnished_quote_codes enable row level security;
revoke all on public.garnished_quote_codes from anon,authenticated;
grant all on public.garnished_quote_codes to service_role;

-- One approval rule for both ways in: a signed-in client, or an emailed code. Callers check who it is first.
create or replace function public.garnished_record_approval(p_invoice_id uuid,p_user uuid,p_email text,p_name text default null)
returns jsonb language plpgsql security definer set search_path to '' as $function$
declare v_user uuid:=p_user;v_email text:=p_email;v_i public.invoices%rowtype;v_terms text;v_record uuid;v_snapshot jsonb;v_count int;
begin
 select * into v_i from public.invoices where id=p_invoice_id and status in ('sent','partial','paid','overdue') for share;
 if not found then raise exception 'This invoice is not open for approval'; end if;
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
 if p_name is not null then update public.garnished_client_approvals set invoice_snapshot=invoice_snapshot||jsonb_build_object('approved_name',p_name) where invoice_id=v_i.id; end if;
 return jsonb_build_object('approved',true,'approval_id',(select a.id from public.garnished_client_approvals a where a.invoice_id=v_i.id));
end $function$;
revoke all on function public.garnished_record_approval(uuid,uuid,text,text) from public,anon,authenticated;

create or replace function public.garnished_approve_invoice(p_invoice_id uuid, p_accept boolean)
returns jsonb language plpgsql security definer set search_path to '' as $function$
declare v_user uuid:=auth.uid();v_email text;
begin
 if v_user is null then raise exception 'Sign in first'; end if;
 if p_accept is distinct from true then raise exception 'You must accept the terms'; end if;
 select u.email into v_email from auth.users u where u.id=v_user and u.email_confirmed_at is not null;
 if v_email is null then raise exception 'Verify your email to approve'; end if;
 if not exists(select 1 from public.invoices i join public.garnished_client_access ca on ca.business_id=i.business_id and ca.customer_id=i.customer_id
   where i.id=p_invoice_id and ca.user_id=v_user) then raise exception 'Access denied'; end if;
 return public.garnished_record_approval(p_invoice_id,v_user,v_email);
end $function$;

-- A link works while the quote is good, or 90 days after it was last emailed. It stops if turned off or the email changed.
create or replace function public.garnished_quote_link(p_code uuid)
returns setof public.garnished_quote_links language sql stable security definer set search_path to '' as $$
 select l.* from public.garnished_quote_links l
 join public.invoices i on i.id=l.invoice_id and i.business_id=l.business_id and i.customer_id=l.customer_id
 join public.customers c on c.id=l.customer_id and lower(btrim(c.email))=l.recipient_email
 join public.businesses b on b.id=l.business_id
 where l.code=p_code and l.revoked_at is null and i.status in ('sent','partial','paid','overdue')
  and (now() at time zone coalesce(b.timezone,'America/Chicago'))::date <=
   greatest(case when i.document_type='quote' then i.expires_on+30 end,(l.last_sent_at+interval '90 days')::date)
$$;
revoke all on function public.garnished_quote_link(uuid) from public,anon,authenticated;
grant execute on function public.garnished_quote_link(uuid) to service_role;

-- What the client was looking at. An approval is refused if any of it changed after the code was sent.
create or replace function public.garnished_quote_fingerprint(p_invoice_id uuid)
returns text language sql stable security definer set search_path to '' as $$
 select md5(jsonb_build_array(i.document_type,i.tax_amount,i.discount_amount,i.deposit_required,btrim(b.client_approval_terms),
  (select jsonb_agg(jsonb_build_array(t.description,t.quantity,t.unit_price,t.item_category) order by t.position,t.id) from public.invoice_items t where t.invoice_id=i.id and t.business_id=i.business_id))::text)
 from public.invoices i join public.businesses b on b.id=i.business_id where i.id=p_invoice_id
$$;
revoke all on function public.garnished_quote_fingerprint(uuid) from public,anon,authenticated;

create or replace function public.garnished_link_new_code(p_code uuid,p_hash text)
returns jsonb language plpgsql security definer set search_path to '' as $$
declare v_l public.garnished_quote_links%rowtype;v_i public.invoices%rowtype;v_id uuid;
begin
 select * into v_l from public.garnished_quote_link(p_code);
 if not found then return jsonb_build_object('error','This link no longer works. Ask Garnished for a new one.'); end if;
 perform 1 from public.garnished_quote_links where id=v_l.id for update;
 select * into v_i from public.invoices where id=v_l.invoice_id;
 if public.garnished_quote_expired(v_i) then return jsonb_build_object('error','This quote has expired. Message Garnished for an updated one.'); end if;
 if exists(select 1 from public.garnished_client_approvals a where a.invoice_id=v_i.id) then return jsonb_build_object('error','This is already approved.'); end if;
 if exists(select 1 from public.garnished_quote_codes where link_id=v_l.id and created_at>now()-interval '1 minute') then return jsonb_build_object('error','A code was just sent. Wait a minute before asking for another.'); end if;
 if (select count(*) from public.garnished_quote_codes where link_id=v_l.id and created_at>now()-interval '1 hour')>=5
  or (select count(*) from public.garnished_quote_codes where link_id=v_l.id and created_at>now()-interval '1 day')>=10
  then return jsonb_build_object('error','Too many codes were sent. Try again later or call Garnished.'); end if;
 insert into public.garnished_quote_codes(link_id,code_hash,fingerprint) values(v_l.id,p_hash,public.garnished_quote_fingerprint(v_i.id)) returning id into v_id;
 return jsonb_build_object('code_id',v_id,'email',v_l.recipient_email,'business_id',v_l.business_id);
end $$;
revoke all on function public.garnished_link_new_code(uuid,text) from public,anon,authenticated;
grant execute on function public.garnished_link_new_code(uuid,text) to service_role;

-- Errors are returned, not raised, so a wrong guess is still counted.
create or replace function public.garnished_link_approve(p_code uuid,p_hash text,p_name text)
returns jsonb language plpgsql security definer set search_path to '' as $$
declare v_l public.garnished_quote_links%rowtype;v_c public.garnished_quote_codes%rowtype;v_result jsonb;
begin
 if length(btrim(coalesce(p_name,''))) not between 1 and 200 then return jsonb_build_object('error','Type your first and last name.'); end if;
 select * into v_l from public.garnished_quote_link(p_code);
 if not found then return jsonb_build_object('error','This link no longer works. Ask Garnished for a new one.'); end if;
 perform 1 from public.invoices where id=v_l.invoice_id for update;
 select * into v_c from public.garnished_quote_codes where link_id=v_l.id order by created_at desc limit 1 for update;
 if not found or v_c.used_at is not null or v_c.created_at<now()-interval '15 minutes' or v_c.attempts>=5
  then return jsonb_build_object('error','That code has expired. Send a new code.'); end if;
 if v_c.code_hash is distinct from p_hash then
  update public.garnished_quote_codes set attempts=attempts+1 where id=v_c.id;
  return jsonb_build_object('error','That code doesn’t match. Check the newest email.');
 end if;
 update public.garnished_quote_codes set used_at=now() where id=v_c.id;
 if v_c.fingerprint is distinct from public.garnished_quote_fingerprint(v_l.invoice_id)
  then return jsonb_build_object('error','This changed while you were looking. Read it again, then send a new code.','changed',true); end if;
 begin
  v_result:=public.garnished_record_approval(v_l.invoice_id,v_l.id,v_l.recipient_email,btrim(p_name));
 exception when raise_exception then return jsonb_build_object('error',sqlerrm);
 end;
 return v_result;
end $$;
revoke all on function public.garnished_link_approve(uuid,text,text) from public,anon,authenticated;
grant execute on function public.garnished_link_approve(uuid,text,text) to service_role;
