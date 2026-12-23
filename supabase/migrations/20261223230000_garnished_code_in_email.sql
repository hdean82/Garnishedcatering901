-- The approval code is printed in the quote email, so there is no second email.
-- Sends nothing. New links and the one test link each get their own random code.
alter table public.garnished_quote_links add column if not exists approval_code text not null
 default lpad(((('x'||substr(replace(gen_random_uuid()::text,'-',''),1,8))::bit(32)::bigint)%1000000)::text,6,'0');
alter table public.garnished_quote_links add column if not exists approval_tries integer not null default 0;
grant execute on function public.garnished_quote_fingerprint(uuid) to service_role;

-- Errors are returned, not raised, so a wrong guess is still counted. Ten wrong tries lock the code until the next email.
create or replace function public.garnished_link_approve_code(p_code uuid,p_digits text,p_name text,p_seen text)
returns jsonb language plpgsql security definer set search_path to '' as $$
declare v_l public.garnished_quote_links%rowtype;v_result jsonb;
begin
 if length(btrim(coalesce(p_name,''))) not between 1 and 200 then return jsonb_build_object('error','Type your first and last name.'); end if;
 select * into v_l from public.garnished_quote_link(p_code);
 if not found then return jsonb_build_object('error','This link no longer works. Ask Garnished for a new one.'); end if;
 perform 1 from public.invoices where id=v_l.invoice_id for update;
 select * into v_l from public.garnished_quote_links where id=v_l.id for update;
 if v_l.approval_tries>=10 then return jsonb_build_object('error','Too many wrong tries. Ask Garnished to email it to you again.'); end if;
 if p_digits is distinct from v_l.approval_code then
  update public.garnished_quote_links set approval_tries=approval_tries+1 where id=v_l.id;
  return jsonb_build_object('error','That code doesn’t match. Check your quote email.');
 end if;
 if p_seen is distinct from public.garnished_quote_fingerprint(v_l.invoice_id)
  then return jsonb_build_object('error','This changed while you were looking. Read it again, then approve.','changed',true); end if;
 begin
  v_result:=public.garnished_record_approval(v_l.invoice_id,v_l.id,v_l.recipient_email,btrim(p_name));
 exception when raise_exception then return jsonb_build_object('error',sqlerrm);
 end;
 return v_result;
end $$;
revoke all on function public.garnished_link_approve_code(uuid,text,text,text) from public,anon,authenticated;
grant execute on function public.garnished_link_approve_code(uuid,text,text,text) to service_role;
