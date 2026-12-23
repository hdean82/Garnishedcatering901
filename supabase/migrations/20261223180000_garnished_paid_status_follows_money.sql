-- A paid invoice stops saying Paid when food is added or a payment is removed.
-- Changes no existing record by itself and sends nothing.
create or replace function public.garnished_unpay_if_short(p_invoice_id uuid)
returns void language plpgsql security definer set search_path to '' as $$
declare v_i public.invoices%rowtype; v_total numeric; v_paid numeric;
begin
 select * into v_i from public.invoices where id=p_invoice_id for update;
 if not found or v_i.document_type<>'invoice' or v_i.status<>'paid' then return; end if;
 select round(greatest(0,coalesce(sum(it.quantity*it.unit_price),0)+coalesce(v_i.tax_amount,0)-coalesce(v_i.discount_amount,0)),2) into v_total
  from public.invoice_items it where it.invoice_id=v_i.id and it.business_id=v_i.business_id;
 select coalesce(sum(p.amount),0) into v_paid from public.payments p where p.invoice_id=v_i.id and p.business_id=v_i.business_id;
 if v_paid<v_total then update public.invoices set status=case when v_paid>0 then 'partial' else 'sent' end where id=v_i.id; end if;
end $$;
revoke all on function public.garnished_unpay_if_short(uuid) from public,anon,authenticated;

create or replace function public.garnished_recheck_paid()
returns trigger language plpgsql security definer set search_path to '' as $$
declare v_id uuid:=case when tg_op='DELETE' then old.invoice_id else new.invoice_id end;
begin
 -- An invoice marked Paid by hand, with no payments recorded, is left alone when its food changes.
 if tg_table_name='payments' or exists(select 1 from public.payments p where p.invoice_id=v_id) then
  perform public.garnished_unpay_if_short(v_id);
 end if;
 return null;
end $$;
revoke all on function public.garnished_recheck_paid() from public,anon,authenticated;

drop trigger if exists garnished_items_recheck_paid on public.invoice_items;
create trigger garnished_items_recheck_paid after insert or update or delete on public.invoice_items
 for each row execute function public.garnished_recheck_paid();
drop trigger if exists garnished_payments_recheck_paid on public.payments;
create trigger garnished_payments_recheck_paid after update or delete on public.payments
 for each row execute function public.garnished_recheck_paid();
