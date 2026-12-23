-- A change to food or price after a client approves means they approve again.
-- The old approval is kept in history, never edited. Changes no existing record by itself and sends nothing.
create table if not exists public.garnished_client_approval_history(
 id uuid primary key,
 business_id uuid not null references public.businesses(id) on delete cascade,
 invoice_id uuid not null references public.invoices(id) on delete cascade,
 customer_id uuid not null references public.customers(id) on delete cascade,
 approved_by uuid not null,
 approved_email text not null,
 terms_snapshot text not null,
 invoice_snapshot jsonb not null,
 approved_at timestamptz not null,
 replaced_at timestamptz not null default now());
create index if not exists garnished_approval_history_invoice on public.garnished_client_approval_history(invoice_id,replaced_at desc);
alter table public.garnished_client_approval_history enable row level security;
revoke all on public.garnished_client_approval_history from anon,authenticated;
grant select on public.garnished_client_approval_history to authenticated;
grant all on public.garnished_client_approval_history to service_role;
drop policy if exists garnished_approval_history_team_read on public.garnished_client_approval_history;
create policy garnished_approval_history_team_read on public.garnished_client_approval_history for select to authenticated
 using (app_private.is_manager(business_id));

create or replace function public.garnished_replace_approval(p_invoice_id uuid)
returns void language plpgsql security definer set search_path to '' as $$
begin
 -- Waits for an approval that is being saved right now. Also skips an invoice that is being deleted.
 perform 1 from public.invoices where id=p_invoice_id for update;
 if not found then return; end if;
 with old as (delete from public.garnished_client_approvals where invoice_id=p_invoice_id returning *)
 insert into public.garnished_client_approval_history(id,business_id,invoice_id,customer_id,approved_by,approved_email,terms_snapshot,invoice_snapshot,approved_at)
 select id,business_id,invoice_id,customer_id,approved_by,approved_email,terms_snapshot,invoice_snapshot,approved_at from old;
end $$;
revoke all on function public.garnished_replace_approval(uuid) from public,anon,authenticated;

create or replace function public.garnished_items_need_approval()
returns trigger language plpgsql security definer set search_path to '' as $$
begin
 if tg_op='UPDATE' and (new.description,new.quantity,new.unit_price,new.item_category) is not distinct from (old.description,old.quantity,old.unit_price,old.item_category) then return null; end if;
 perform public.garnished_replace_approval(case when tg_op='DELETE' then old.invoice_id else new.invoice_id end);
 return null;
end $$;
revoke all on function public.garnished_items_need_approval() from public,anon,authenticated;

create or replace function public.garnished_price_needs_approval()
returns trigger language plpgsql security definer set search_path to '' as $$
begin
 perform public.garnished_replace_approval(new.id);
 return null;
end $$;
revoke all on function public.garnished_price_needs_approval() from public,anon,authenticated;

drop trigger if exists garnished_items_need_approval on public.invoice_items;
create trigger garnished_items_need_approval after insert or update or delete on public.invoice_items
 for each row execute function public.garnished_items_need_approval();
drop trigger if exists garnished_price_needs_approval on public.invoices;
create trigger garnished_price_needs_approval after update of tax_amount,discount_amount on public.invoices
 for each row when (old.tax_amount is distinct from new.tax_amount or old.discount_amount is distinct from new.discount_amount)
 execute function public.garnished_price_needs_approval();
