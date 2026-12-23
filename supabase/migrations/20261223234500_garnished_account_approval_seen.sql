-- A signed-in client can only approve the food, price and terms their page showed, the same as a private link.
-- Changes no existing record and sends nothing.
create or replace function public.garnished_quote_fingerprints(p_ids uuid[])
returns table(invoice_id uuid,seen text) language sql stable security definer set search_path to '' as $$
 select i.id,public.garnished_quote_fingerprint(i.id) from public.invoices i where i.id=any(p_ids)
$$;
revoke all on function public.garnished_quote_fingerprints(uuid[]) from public,anon,authenticated;
grant execute on function public.garnished_quote_fingerprints(uuid[]) to service_role;

-- Runs as the signed-in client. garnished_approve_invoice still makes every access check.
create or replace function public.garnished_approve_invoice_seen(p_invoice_id uuid,p_accept boolean,p_seen text)
returns jsonb language plpgsql security definer set search_path to '' as $$
begin
 if auth.uid() is null then raise exception 'Sign in first'; end if;
 -- Holds the order still, so it can't change between this check and the approval.
 perform 1 from public.invoices where id=p_invoice_id for update;
 if p_seen is distinct from public.garnished_quote_fingerprint(p_invoice_id)
  and not exists(select 1 from public.garnished_client_approvals a where a.invoice_id=p_invoice_id)
  then return jsonb_build_object('error','This changed while you were looking. Read it again, then approve.','changed',true); end if;
 return public.garnished_approve_invoice(p_invoice_id,p_accept);
end $$;
revoke all on function public.garnished_approve_invoice_seen(uuid,boolean,text) from public,anon;
grant execute on function public.garnished_approve_invoice_seen(uuid,boolean,text) to authenticated;
