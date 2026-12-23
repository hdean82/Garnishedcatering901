-- Private quote links: fictional records only. Runs after the money checks on the throwaway database.
\set biz '''aaaaaaaa-0000-4000-8000-000000000001'''
insert into public.businesses(id,owner_id,client_approval_terms) values(:biz,gen_random_uuid(),'Test terms');
insert into public.customers(id,business_id,name) values('aaaaaaaa-0000-4000-8000-000000000002',:biz,'Test');
update public.customers set email='Test@Example.com ' where id='aaaaaaaa-0000-4000-8000-000000000002';
insert into public.invoices(id,business_id,customer_id,invoice_number,status,document_type,expires_on) values('aaaaaaaa-0000-4000-8000-000000000003',:biz,'aaaaaaaa-0000-4000-8000-000000000002','L1','sent','quote',current_date+14);
insert into public.invoice_items(business_id,invoice_id,description,quantity,unit_price) values(:biz,'aaaaaaaa-0000-4000-8000-000000000003','Food',1,10);
insert into public.garnished_quote_links(code,business_id,invoice_id,customer_id,recipient_email) values('aaaaaaaa-0000-4000-8000-000000000004',:biz,'aaaaaaaa-0000-4000-8000-000000000003','aaaaaaaa-0000-4000-8000-000000000002','test@example.com');
create function pg_temp.says(j jsonb,t text) returns void language plpgsql as $$begin if coalesce(j->>'error','') not like '%'||t||'%' then raise exception 'Wanted %, got %',t,j; end if; end$$;
create function pg_temp.yes(b boolean,t text) returns void language plpgsql as $$begin if b is not true then raise exception 'Failed: %',t; end if; end$$;
\set code '''aaaaaaaa-0000-4000-8000-000000000004'''
select pg_temp.yes((public.garnished_link_new_code(:code,'good')->>'email')='test@example.com','code made');
select pg_temp.says(public.garnished_link_new_code(:code,'again'),'just sent');
select pg_temp.says(public.garnished_link_approve(:code,'bad','Test Person'),'doesn’t match');
select pg_temp.yes((select attempts=1 from public.garnished_quote_codes),'wrong guess counted');
select pg_temp.says(public.garnished_link_approve(:code,'good',' '),'first and last name');
update public.invoice_items set unit_price=11 where invoice_id='aaaaaaaa-0000-4000-8000-000000000003';
select pg_temp.says(public.garnished_link_approve(:code,'good','Test Person'),'changed');
update public.garnished_quote_codes set created_at=now()-interval '2 minutes';
select public.garnished_link_new_code(:code,'two');
update public.garnished_quote_codes set attempts=5 where code_hash='two';
select pg_temp.says(public.garnished_link_approve(:code,'two','Test Person'),'expired');
update public.garnished_quote_codes set created_at=created_at-interval '2 minutes';
select public.garnished_link_new_code(:code,'three');
select pg_temp.yes((public.garnished_link_approve(:code,'three','Test Person')->>'approved')='true','approved with code');
select pg_temp.yes((select invoice_snapshot->>'approved_name'='Test Person' and approved_email='test@example.com' from public.garnished_client_approvals where invoice_id='aaaaaaaa-0000-4000-8000-000000000003'),'name and email saved');
select pg_temp.says(public.garnished_link_approve(:code,'three','Test Person'),'expired');
update public.garnished_quote_links set revoked_at=now();
select pg_temp.says(public.garnished_link_new_code(:code,'four'),'no longer works');
set role authenticated;
do $$begin begin perform public.garnished_record_approval('aaaaaaaa-0000-4000-8000-000000000003',gen_random_uuid(),'x'); raise exception 'open to users'; exception when insufficient_privilege then null; end;
 begin perform public.garnished_link_new_code(gen_random_uuid(),'x'); raise exception 'open to users'; exception when insufficient_privilege then null; end;
 begin perform code from public.garnished_quote_links; raise exception 'link code readable'; exception when insufficient_privilege then null; end; end$$;
reset role;
