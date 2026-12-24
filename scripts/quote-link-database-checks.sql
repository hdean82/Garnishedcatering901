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
select pg_temp.yes((select approval_code~'^[0-9]{6}$' from public.garnished_quote_links),'link has a code');
update public.garnished_quote_links set approval_code='123456';
select public.garnished_quote_fingerprint('aaaaaaaa-0000-4000-8000-000000000003') as seen \gset
select pg_temp.says(public.garnished_link_approve_code(:code,'000000','Test Person',:'seen'),'doesn’t match');
select pg_temp.yes((select approval_tries=1 from public.garnished_quote_links),'wrong guess counted');
select pg_temp.says(public.garnished_link_approve_code(:code,'123456',' ',:'seen'),'first and last name');
update public.garnished_quote_links set approval_tries=10;
select pg_temp.says(public.garnished_link_approve_code(:code,'123456','Test Person',:'seen'),'Too many');
update public.garnished_quote_links set approval_tries=0;
update public.invoice_items set unit_price=11 where invoice_id='aaaaaaaa-0000-4000-8000-000000000003';
select pg_temp.says(public.garnished_link_approve_code(:code,'123456','Test Person',:'seen'),'changed');
select public.garnished_quote_fingerprint('aaaaaaaa-0000-4000-8000-000000000003') as seen \gset
select pg_temp.yes((public.garnished_link_approve_code(:code,'123456','Test Person',:'seen')->>'approved')='true','approved with code');
select pg_temp.yes((select invoice_snapshot->>'approved_name'='Test Person' and approved_email='test@example.com' from public.garnished_client_approvals where invoice_id='aaaaaaaa-0000-4000-8000-000000000003'),'name and email saved');
select pg_temp.says(public.garnished_link_approve_code(:code,'123456','Test Person',:'seen'),'Already approved');
update public.garnished_quote_links set revoked_at=now();
select pg_temp.says(public.garnished_link_approve_code(:code,'123456','Test Person',:'seen'),'no longer works');
set role authenticated;
do $$begin begin perform public.garnished_record_approval('aaaaaaaa-0000-4000-8000-000000000003',gen_random_uuid(),'x'); raise exception 'open to users'; exception when insufficient_privilege then null; end;
 begin perform public.garnished_link_approve_code(gen_random_uuid(),'x','x','x'); raise exception 'open to users'; exception when insufficient_privilege then null; end;
 begin perform approval_code from public.garnished_quote_links; raise exception 'link code readable'; exception when insufficient_privilege then null; end; end$$;
reset role;
-- A signed-in client can't approve something that changed after their page loaded.
insert into public.invoices(id,business_id,customer_id,invoice_number,status,document_type) values('aaaaaaaa-0000-4000-8000-000000000005',:biz,'aaaaaaaa-0000-4000-8000-000000000002','L2','sent','quote');
insert into public.invoice_items(business_id,invoice_id,description,quantity,unit_price) values(:biz,'aaaaaaaa-0000-4000-8000-000000000005','Food',1,10);
select seen from public.garnished_quote_fingerprints(array['aaaaaaaa-0000-4000-8000-000000000005']::uuid[]) \gset
update public.invoice_items set unit_price=20 where invoice_id='aaaaaaaa-0000-4000-8000-000000000005';
set test.uid='aaaaaaaa-0000-4000-8000-000000000006';
insert into auth.users(id,email,email_confirmed_at) values('aaaaaaaa-0000-4000-8000-000000000006','test@example.com',now());
insert into public.garnished_client_access(business_id,customer_id,user_id) values(:biz,'aaaaaaaa-0000-4000-8000-000000000002','aaaaaaaa-0000-4000-8000-000000000006');
select pg_temp.says(public.garnished_approve_invoice_seen('aaaaaaaa-0000-4000-8000-000000000005',true,:'seen'),'changed');
select pg_temp.says(public.garnished_approve_invoice_seen('aaaaaaaa-0000-4000-8000-000000000005',true,null),'changed');
select pg_temp.yes((select count(*)=0 from public.garnished_client_approvals where invoice_id='aaaaaaaa-0000-4000-8000-000000000005'),'nothing saved');
select seen from public.garnished_quote_fingerprints(array['aaaaaaaa-0000-4000-8000-000000000005']::uuid[]) \gset
select pg_temp.yes((public.garnished_approve_invoice_seen('aaaaaaaa-0000-4000-8000-000000000005',true,:'seen')->>'approved')='true','approved what was shown');
-- Copy Link: only an owner or manager, only for a shared order, and never with the approval code.
set test.uid='aaaaaaaa-0000-4000-8000-000000000006';
do $$begin begin perform public.garnished_copy_client_link('aaaaaaaa-0000-4000-8000-000000000005'); raise exception 'open to clients'; exception when raise_exception then if sqlerrm not like 'Only an owner%' then raise; end if; end; end$$;
select set_config('test.uid',(select owner_id::text from public.businesses where id=:biz),false) as as_owner \gset
select public.garnished_copy_client_link('aaaaaaaa-0000-4000-8000-000000000005') as copied \gset
select pg_temp.yes(:'copied'::jsonb-'code'='{}'::jsonb and (select count(*)=1 from public.garnished_quote_links where invoice_id='aaaaaaaa-0000-4000-8000-000000000005' and code=(:'copied'::jsonb->>'code')::uuid),'one link, code only');
select pg_temp.yes(public.garnished_copy_client_link('aaaaaaaa-0000-4000-8000-000000000005')=:'copied'::jsonb,'same link again');
update public.invoices set status='draft' where id='aaaaaaaa-0000-4000-8000-000000000005';
select pg_temp.says(public.garnished_copy_client_link('aaaaaaaa-0000-4000-8000-000000000005'),'Share it first');
