-- Lets an owner or manager copy the client's private link for one shared quote or invoice, to send it themselves.
-- The approval code is never returned: it only travels in the client's own email. Sends nothing.
create or replace function public.garnished_copy_client_link(p_invoice_id uuid)
returns jsonb language plpgsql security definer set search_path to '' as $$
declare v_inv public.invoices;v_email text;v_code uuid;
begin
 select * into v_inv from public.invoices where id=p_invoice_id;
 if v_inv.id is null or not coalesce(app_private.is_manager(v_inv.business_id),false) then raise exception 'Only an owner or manager can copy this link'; end if;
 if v_inv.status not in ('sent','partial','paid','overdue') then return jsonb_build_object('error','Share it first, then copy the link.'); end if;
 select lower(btrim(c.email)) into v_email from public.customers c where c.id=v_inv.customer_id and c.business_id=v_inv.business_id;
 if coalesce(v_email,'') !~ '^[^\s@,;<>]+@[^\s@,;<>]+\.[^\s@,;<>]+$' then return jsonb_build_object('error','Add the customer’s email first.'); end if;
 insert into public.garnished_quote_links(business_id,invoice_id,customer_id,recipient_email) values(v_inv.business_id,v_inv.id,v_inv.customer_id,v_email)
  on conflict (invoice_id,recipient_email) where revoked_at is null do update set last_sent_at=now()
  returning code into v_code;
 return jsonb_build_object('code',v_code);
end $$;
revoke all on function public.garnished_copy_client_link(uuid) from public,anon;
grant execute on function public.garnished_copy_client_link(uuid) to authenticated;
