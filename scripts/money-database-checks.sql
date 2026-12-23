-- Every check raises an error when it fails.
set client_min_messages=warning;
create function pg_temp.want(ok boolean,what text) returns void language plpgsql as $$begin if ok is distinct from true then raise exception 'FAILED: %',what; end if; end$$;
create function pg_temp.refused(q text,says text) returns void language plpgsql as $$
begin begin execute q; exception when others then if sqlerrm ilike '%'||says||'%' then return; end if; raise exception 'FAILED: % gave "%"',q,sqlerrm; end; raise exception 'FAILED: allowed %',q; end$$;
create function pg_temp.i(n text) returns public.invoices language sql as $$select * from public.invoices where invoice_number=n$$;
\set owner '''00000000-0000-4000-8000-000000000001'''
\set client '''00000000-0000-4000-8000-000000000002'''
\set helper '''00000000-0000-4000-8000-000000000003'''
\set biz '''00000000-0000-4000-8000-00000000000b'''
\set cust '''00000000-0000-4000-8000-00000000000c'''
\set party '''00000000-0000-4000-8000-00000000000e'''
\set soon '''00000000-0000-4000-8000-00000000000f'''
insert into auth.users values(:client,'maya@example.invalid',now());
insert into businesses values(:biz,:owner,'America/Chicago','Fictional terms');
insert into business_members values(:biz,:helper,'staff');
insert into customers values(:cust,:biz,'Maya Brooks');
insert into garnished_client_access values(:client,:biz,:cust);
-- 7 PM in Memphis is already the next day in UTC, so this also proves the business's own calendar is used.
insert into events(id,business_id,customer_id,title,event_at) values(:party,:biz,:cust,'Reunion','2099-02-21T01:00:00Z'),(:soon,:biz,:cust,'Soon',now()+interval '2 days');
set test.uid=:owner;
select create_garnished_invoice_with_items(:biz,jsonb_build_object('invoice_number',n,'customer_id',:cust,'event_id',e,'document_type',t,'expires_on',x),'[{"description":"BBQ","quantity":2,"unit_price":50.005}]')
 from (values('Q1',:party,'quote','2099-01-05'),('Q2',:soon,'quote',''),('Q3',:party,'quote','2020-01-01'),('I1',:party,'invoice','2099-01-05')) v(n,e,t,x);
select pg_temp.want((pg_temp.i('Q1')).expires_on='2099-01-05' and (pg_temp.i('Q2')).expires_on is null and (pg_temp.i('I1')).expires_on is null,'only quotes keep an expiration date');
update invoices set status='sent' where invoice_number<>'Q2';
-- Expired quotes can't be approved until extended. Today still counts.
set test.uid=:client;
select pg_temp.refused(format('select garnished_approve_invoice(%L,true)',(pg_temp.i('Q3')).id),'expired');
update invoices set expires_on=(now() at time zone 'America/Chicago')::date where invoice_number='Q3';
select garnished_approve_invoice((pg_temp.i('Q3')).id,true);
select garnished_approve_invoice((pg_temp.i('Q1')).id,true);
select pg_temp.want((select count(*)=2 from garnished_client_approvals),'approved');
select pg_temp.want((select status='quoted' from events where id=:party),'approval alone does not hold the date');
-- Approving a quote with no event makes one to schedule.
insert into invoices(business_id,customer_id,invoice_number,document_type,status) values(:biz,:cust,'Q4','quote','sent');
insert into invoice_items(business_id,invoice_id,description,unit_price) values(:biz,(pg_temp.i('Q4')).id,'BBQ',10);
select garnished_approve_invoice((pg_temp.i('Q4')).id,true);
select pg_temp.want((select count(*)=1 and min(status)='quoted' from events where id=(pg_temp.i('Q4')).event_id),'one event made on approval');
-- Only a manager can turn a quote into an invoice.
select pg_temp.refused(format('select garnished_turn_into_invoice(%L)',(pg_temp.i('Q1')).id),'not found');
set test.uid=:helper; select pg_temp.refused(format('select garnished_turn_into_invoice(%L)',(pg_temp.i('Q1')).id),'not found');
set test.uid=''; select pg_temp.refused(format('select garnished_turn_into_invoice(%L)',(pg_temp.i('Q1')).id),'Sign in');
set test.uid=:owner;
-- A deposit on a quote holds the date but leaves the quote's status alone; turning it then shows Partially Paid.
insert into payments(business_id,invoice_id,amount) values(:biz,(pg_temp.i('Q1')).id,50.01);
select pg_temp.want((pg_temp.i('Q1')).status='sent' and (select status='confirmed' from events where id=:party),'50% books the date');
select garnished_turn_into_invoice((pg_temp.i('Q1')).id);
select pg_temp.want(((pg_temp.i('Q1')).document_type,(pg_temp.i('Q1')).status,(pg_temp.i('Q1')).due_date)=('invoice','partial','2099-02-13'::date),'turned, partly paid, due 7 days before');
select pg_temp.want((pg_temp.i('Q1')).turned_into_invoice_at is not null and (select count(*)=1 from garnished_client_approvals where invoice_id=(pg_temp.i('Q1')).id) and (select count(*)=1 from payments where invoice_id=(pg_temp.i('Q1')).id),'approval and payment stay');
select pg_temp.refused(format('select garnished_turn_into_invoice(%L)',(pg_temp.i('Q1')).id),'already an invoice');
insert into payments(business_id,invoice_id,amount) values(:biz,(pg_temp.i('Q1')).id,50);
select pg_temp.want((pg_temp.i('Q1')).status='paid','paid in full');
-- Drafts stay private, and a close event makes the rest due today.
select garnished_turn_into_invoice((pg_temp.i('Q2')).id);
select pg_temp.want((pg_temp.i('Q2')).status='draft' and (pg_temp.i('Q2')).due_date=(now() at time zone 'America/Chicago')::date,'draft stays a draft, due today');
insert into payments(business_id,invoice_id,amount) values(:biz,(pg_temp.i('Q2')).id,500);
select pg_temp.want((pg_temp.i('Q2')).status='draft','a payment never shares a draft');
update invoices set status='void' where invoice_number='Q3';
select pg_temp.refused(format('select garnished_turn_into_invoice(%L)',(pg_temp.i('Q3')).id),'void');
insert into payments(business_id,invoice_id,amount) values(:biz,(pg_temp.i('I1')).id,1);
select pg_temp.want((pg_temp.i('I1')).status='partial','small payment is partial');
-- Food groups: managers only, no price column, sensible contents.
select pg_temp.want(not exists(select 1 from information_schema.columns where table_name='garnished_food_groups' and column_name like '%price%'),'no prices on groups');
set role authenticated;
insert into garnished_food_groups(business_id,name,items) values(:biz,'Backyard BBQ','[{"name":"Pulled pork","category":"Entree"}]');
set test.uid=:helper;
select pg_temp.want((select count(*)=0 from garnished_food_groups),'helpers and clients see no groups');
select pg_temp.refused(format('insert into garnished_food_groups(business_id,name,items) values(%L,%L,%L)',:biz,'x','[1]'),'row-level security');
select pg_temp.refused(format('select garnished_sync_paid_status(%L)',:biz),'permission denied');
set test.uid=:owner;
select pg_temp.refused(format('insert into garnished_food_groups(business_id,name,items) values(%L,%L,%L)',:biz,'x','[]'),'check');
select pg_temp.refused(format('insert into garnished_food_groups(business_id,name,items) values(%L,%L,%L)',:biz,'x','{}'),'check');
reset role;
insert into garnished_email_templates values(:biz,'deposit_reminder'),(:biz,'quote_reminder');

-- Paid follows the money: added food or a removed payment ends it.
set test.uid=:owner;
select create_garnished_invoice_with_items(:biz,jsonb_build_object('invoice_number','P1','customer_id',:cust,'event_id',:party,'document_type','invoice'),'[{"description":"Tray","quantity":1,"unit_price":100}]');
update invoices set status='sent' where invoice_number='P1';
insert into payments(business_id,invoice_id,amount) values(:biz,(pg_temp.i('P1')).id,100);
select pg_temp.want((pg_temp.i('P1')).status='paid','paid in full');
insert into invoice_items(business_id,invoice_id,description,quantity,unit_price) values(:biz,(pg_temp.i('P1')).id,'Extra',1,50);
select pg_temp.want((pg_temp.i('P1')).status='partial','added food ends Paid');
delete from invoice_items where invoice_id=(pg_temp.i('P1')).id and description='Extra';
insert into payments(business_id,invoice_id,amount) values(:biz,(pg_temp.i('P1')).id,1);
select pg_temp.want((pg_temp.i('P1')).status='paid','a payment covering the total marks it Paid again');
delete from payments where invoice_id=(pg_temp.i('P1')).id;
select pg_temp.want((pg_temp.i('P1')).status<>'paid','removed payments end Paid');

-- A change to food or price after approval asks the client again, and the old approval is kept.
create function pg_temp.ok(n text) returns bigint language sql as $$select count(*) from public.garnished_client_approvals where invoice_id=(pg_temp.i(n)).id$$;
create function pg_temp.old(n text) returns bigint language sql as $$select count(*) from public.garnished_client_approval_history where invoice_id=(pg_temp.i(n)).id$$;
set test.uid=:owner;
select create_garnished_invoice_with_items(:biz,jsonb_build_object('invoice_number','R1','customer_id',:cust,'event_id',:party,'document_type','quote'),'[{"description":"Tray","quantity":1,"unit_price":100}]');
update invoices set status='sent' where invoice_number='R1';
set test.uid=:client; select garnished_approve_invoice((pg_temp.i('R1')).id,true);
update invoice_items set position=5,description=description where invoice_id=(pg_temp.i('R1')).id;
update invoices set notes='x',due_date='2099-01-01',tax_amount=tax_amount where invoice_number='R1';
select pg_temp.want(pg_temp.ok('R1')=1 and pg_temp.old('R1')=0,'order, notes and dates keep the approval');
update invoice_items set unit_price=120 where invoice_id=(pg_temp.i('R1')).id;
select pg_temp.want(pg_temp.ok('R1')=0 and pg_temp.old('R1')=1,'a price change asks again and keeps history');
select garnished_approve_invoice((pg_temp.i('R1')).id,true);
update invoices set discount_amount=5 where invoice_number='R1';
select pg_temp.want(pg_temp.ok('R1')=0 and pg_temp.old('R1')=2,'a discount asks again');
select garnished_approve_invoice((pg_temp.i('R1')).id,true);
insert into invoice_items(business_id,invoice_id,description,unit_price) values(:biz,(pg_temp.i('R1')).id,'Tea',5);
select pg_temp.want(pg_temp.ok('R1')=0,'added food asks again');
select garnished_approve_invoice((pg_temp.i('R1')).id,true);
delete from invoice_items where invoice_id=(pg_temp.i('R1')).id and description='Tea';
select pg_temp.want(pg_temp.ok('R1')=0 and pg_temp.old('R1')=4,'removed food asks again');
select garnished_approve_invoice((pg_temp.i('R1')).id,true);
delete from invoices where invoice_number='R1';
set role authenticated; set test.uid=:client;
select pg_temp.want((select count(*)=0 from garnished_client_approval_history),'clients cannot read history directly');
select pg_temp.refused('delete from garnished_client_approval_history','permission denied');
reset role;
