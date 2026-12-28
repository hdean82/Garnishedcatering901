// Runs the real functions with a fake database and email provider. Nothing is sent.
import {readFileSync} from 'node:fs';
import {stripTypeScriptTypes} from 'node:module';
import assert from 'node:assert/strict';
import * as shared from '../supabase/functions/_shared/garnished-email.js';
const read=path=>readFileSync(new URL('../'+path,import.meta.url),'utf8');
const load=(name,env,db,fetch)=>{
 let handler;const code=stripTypeScriptTypes(read('supabase/functions/'+name+'/index.ts').replace(/^import .*\n/gm,''));
 new Function('createClient','Deno','fetch','console',...Object.keys(shared),code)(()=>db,{env:{get:k=>env[k]},serve:f=>{handler=f}},fetch,{warn(){},error(){}},...Object.values(shared));
 return handler;
};
const base={SUPABASE_URL:'https://db.invalid',SUPABASE_SERVICE_ROLE_KEY:'k'},mail={RESEND_API_KEY:'fake',GARNISHED_FROM_EMAIL:'Garnished <hello@example.invalid>'};
const inquiryDb=({sameDay=1,fail=false}={})=>({from:()=>({
 insert:row=>({select:()=>({single:async()=>fail?{error:{}}:{data:{id:'row-1'}}})}),
 select:()=>({eq:(col)=>({gte:async()=>({count:col==='email'?sameDay:0})})})})});
const body={first_name:'Avery',last_name:'Ellis',email:'avery@example.invalid',event_type:'Wedding',date_flexible:true,guest_count:40,service_style:'Pickup',menu_ideas:'<b>Ribs</b> & greens'};
const submit=async(env,db,over={},ok=true)=>{
 const sent=[];const h=load('submit-garnished-inquiry',{...base,...env},db,async(u,o)=>{sent.push({url:u,key:o.headers['Idempotency-Key'],...JSON.parse(o.body)});return {ok,status:ok?200:500}});
 const res=await h(new Request('https://f.invalid',{method:'POST',headers:{origin:'https://garnishedcatering.com'},body:JSON.stringify({...body,...over})}));
 return {status:res.status,sent};
};
let r=await submit(mail,inquiryDb());
assert.equal(r.status,200);assert.equal(r.sent.length,2);
const [alert,confirm]=r.sent;
assert.deepEqual(alert.to,['garnishedcatering@gmail.com']);assert.equal(alert.reply_to,body.email);
assert(alert.html.includes('&lt;b&gt;Ribs&lt;/b&gt;')&&!alert.html.includes('<b>Ribs'));assert.notEqual(alert.key,confirm.key);
assert.deepEqual(confirm.to,[body.email]);assert.equal(confirm.reply_to,'garnishedcatering@gmail.com');
assert(confirm.text.startsWith('Hi Avery,'));assert(!confirm.html.includes('Ribs')&&!confirm.text.includes('Ribs'));
r=await submit(mail,inquiryDb(),{first_name:'Win cash http://spam.invalid'});assert(!JSON.stringify(r.sent[1]).includes('spam.invalid'));
for(const name of ['D’Andre',"O'Neil",'J.R.','J. R.','J.-P.','Mary J.']){
 r=await submit(mail,inquiryDb(),{first_name:name});assert(r.sent[1].text.startsWith('Hi '+name+','),name);
}
for(const name of ['spam.invalid','www.x.co','t.co']){
 r=await submit(mail,inquiryDb(),{first_name:name});assert(r.sent[1].text.startsWith('Hi there,'),name);
}
r=await submit(mail,inquiryDb({sameDay:2}));assert.equal(r.sent.length,1);assert.deepEqual(r.sent[0].to,['garnishedcatering@gmail.com']);
r=await submit(mail,inquiryDb(),{},false);assert.equal(r.status,200);
r=await submit({},inquiryDb());assert.equal(r.status,200);assert.equal(r.sent.length,0);
r=await submit(mail,inquiryDb({fail:true}));assert.equal(r.status,500);assert.equal(r.sent.length,0);
r=await submit(mail,inquiryDb(),{website:'bot'});assert.equal(r.sent.length,0);
// New Year's special: real items and total in both emails, prices never taken from the browser. Clock held before the cutoff.
{
 const now=Date.now,order={event_date:'2026-12-31',date_flexible:false,event_type:'Holiday gathering',service_time:'2 PM <i>typed</i>',menu_ideas:'Total: $1',new_years_order:[2,1,0,0]};
 try{
  Date.now=()=>Date.parse('2026-12-28T18:00:00Z');
  r=await submit(mail,inquiryDb(),order);assert.equal(r.status,200);
  const [a,c]=r.sent;
  assert.equal(a.subject,'New Year’s Order: Avery Ellis, $135');assert(a.text.includes('2 x Oxtail Plate ($35 each)')&&a.text.includes('Pickup Day: Thursday, December 31, 2026')&&!a.text.includes('Total: $1\n'));
  assert.equal(c.subject,'We Got Your New Year’s Order');assert(c.text.includes('1 x Rib Slab Family Pack')&&c.text.includes('Total: $135'));assert(!c.html.includes('typed')&&!/[{}]/.test(c.text));
  for(const bad of [[0,0,0,0],[1,0,0],[-1,2,0,0],[21,0,0,0],['1',0,0,0],'x',null])assert.equal((await submit(mail,inquiryDb(),{...order,new_years_order:bad})).status,400);
  assert.equal((await submit(mail,inquiryDb(),{...order,event_date:'2027-02-01'})).status,400);
  Date.now=()=>Date.parse('2026-12-31T02:00:00Z');assert.equal((await submit(mail,inquiryDb(),order)).status,400);
  if(process.env.SHOW)(await import('node:fs')).writeFileSync(process.env.SHOW,c.html+'<hr>'+a.html);
 }finally{Date.now=now}
}
// Alert copies: added once, bad addresses ignored, and trouble reading them never loses the owner's alert.
{
 const copies=rows=>({from:()=>({select:()=>({eq:()=>({limit:async()=>rows})})})});
 assert.deepEqual(await shared.garnishedAlertTo(copies({data:[{email:'Copy@example.invalid '},{email:'owner@example.invalid'},{email:'bad'}]}),'b','owner@example.invalid'),['owner@example.invalid','copy@example.invalid']);
 assert.deepEqual(await shared.garnishedAlertTo(copies({error:{}}),'b','owner@example.invalid'),['owner@example.invalid']);
 assert.deepEqual(await shared.garnishedAlertTo({from(){throw Error('down')}},'b','owner@example.invalid'),['owner@example.invalid']);
}
// Daily reminder: right hours, once a day, signed requests only.
const hour=Number(new Intl.DateTimeFormat('en-CA',{timeZone:'UTC',hour:'2-digit',hourCycle:'h23'}).format(new Date()));
const remind=async(digestHour,{reserved=false,secret='s'}={})=>{
 const rows={businesses:[{id:'b',timezone:'UTC',reminder_digest_hour:digestHour,reminder_digest_email:'team@example.invalid'}],tasks:[{due_at:'2020-01-01T00:00:00Z'}],invoices:[{due_date:'2020-01-01',document_type:'invoice'},{due_date:'2020-01-01',document_type:'quote'}]};
 const q=t=>{const only=[];const c={insert:async()=>({error:reserved?{code:'23505'}:null}),update:()=>c,select:()=>c,eq:(k,v)=>(k==='document_type'&&only.push(v),c),neq:()=>c,not:()=>c,in:()=>c,limit:async()=>({data:only.length?rows[t].filter(x=>x.document_type===only[0]):rows[t]}),then:f=>f({})};return c};
 const sent=[];const h=load('garnished-daily-reminders',{...base,...mail,GARNISHED_REMINDER_JOB_SECRET:'s'},{from:q},async(u,o)=>{sent.push(JSON.parse(o.body));return {ok:true,json:async()=>({id:'m'})}});
 const res=await h(new Request('https://f.invalid',{method:'POST',headers:{authorization:'Bearer '+secret}}));return {status:res.status,sent};
};
r=await remind(hour);assert.equal(r.sent.length,1);assert(r.sent[0].text.includes('Unpaid invoices due today or earlier: 1'));assert(r.sent[0].text.includes('Tasks due or overdue: 1')&&r.sent[0].text.includes('https://garnishedcatering.com/?team=1'));
if(hour>0)assert.equal((await remind(hour-1)).sent.length,1);
assert.equal((await remind(hour+1)).sent.length,0);
if(hour>3)assert.equal((await remind(hour-4)).sent.length,0);
assert.equal((await remind(hour,{reserved:true})).sent.length,0);
r=await remind(hour,{secret:'wrong'});assert.equal(r.status,401);assert.equal(r.sent.length,0);
// Half a cent rounds up, the same as the database.
for(const [total,half] of [[100.01,50.01],[2.01,1.01],[1418.79,709.4],[0.29,0.15]])
 assert.equal(shared.garnishedMoneyFacts({},[{quantity:1,unit_price:total}],[]).half,half,String(total));
// The Studio preview uses an exact copy of the shared email builder.
const page=read('index.html'),builder=read('supabase/functions/_shared/garnished-email.js').split('// Loads saved wording and branding.')[0].replaceAll('export ','');
assert(page.includes(builder),'index.html and _shared/garnished-email.js have different email builders');
// Every email fills in completely, before and after branding is saved, and blanks never show braces.
const brand={name:'Garnished Catering',phone:'(901) 482-3096',website:'garnishedcatering.com',accent_color:'#6a3550',branding:{heading:'soft',signoff:'Warmly,\nJustin <b>',instagram:'@garnishedcatering901',facebook:'https://facebook.com/garnishedcatering901',show:{}}};
for(const kind of Object.keys(shared.GARNISHED_EMAILS))for(const [business,values] of [[{},{}],[brand,shared.GARNISHED_SAMPLE]]){
 assert.equal(shared.garnishedEmailProblem(kind,shared.GARNISHED_EMAILS[kind]),'');
 const m=shared.garnishedEmail(kind,null,business,values,{url:'https://garnishedcatering.com/?a=1&b=2'});
 assert(!/[{}]|undefined|null/.test(m.subject+m.text+m.html),kind);
 if(business.branding)assert(m.html.includes('#6a3550')&&m.html.includes('Justin &lt;b&gt;')&&m.html.includes('https://www.instagram.com/garnishedcatering901'));
 else assert(m.html.includes('#3e552d'));
}
const odd=shared.garnishedEmail('quote_ready',{subject:'Hi {First Name}\r\nBcc: x',message:'<script>{Event}',button:''},{},{'First Name':'<Maya>',Event:'{Total}'},{url:'https://garnishedcatering.com/'});
assert(!/[\r\n]/.test(odd.subject)&&!odd.html.includes('<script>')&&!odd.html.includes('<Maya>')&&odd.text.includes('{Total}')&&!odd.html.includes('<a href'));
assert(shared.garnishedEmailProblem('quote_ready',{subject:'Hi {Frist Name}',message:'x'}).includes('{Frist Name}'));
// 50% holds the date; the rest is due 7 days before, by the business's own calendar.
const money=shared.garnishedMoneyFacts({tax_amount:126.04},[{quantity:1,unit_price:1292.75}],[{amount:709.4}]);
assert.deepEqual([money.total,money.half,money.deposit,money.balance,money.held],[1418.79,709.4,709.4,709.39,true]);
assert.equal(shared.garnishedRestDue({},{event_at:'2027-02-21T01:00:00Z'},'America/Chicago'),'Sat, Feb 13, 2027');
// Send an email: owner only, right customer, one tap = one email, tests go only to the owner.
const id=n=>'00000000-0000-4000-8000-00000000000'+n;
const sendEmail=async(over={},input={},ok=200)=>{
 const rows={businesses:{id:id(1),owner_id:'owner',email:'team@example.invalid',...brand,timezone:'America/Chicago'},garnished_email_templates:null,
  invoices:{id:id(2),invoice_number:'1058',document_type:'quote',status:'sent',customer_id:id(3),event_id:id(4),tax_amount:0,discount_amount:0,deposit_required:0},
  customers:{id:id(3),name:'Maya Brooks',email:'maya@example.invalid'},invoice_items:[{quantity:2,unit_price:50}],payments:[],events:{title:'Brooks Reunion',event_at:'2099-02-21T00:00:00Z'},
  garnished_client_approvals:null,garnished_client_access:[],garnished_client_invites:null,recent:[],user:'owner',count:0,...over};
 const writes=[],from=t=>{
  let op='read',counting=false;
  const c={select:(_,o)=>{counting=Boolean(o?.head);return c},insert:row=>{op='insert';writes.push([t,'insert',row]);return c},update:row=>{op='update';writes.push([t,'update',row]);return c},delete:()=>{op='delete';writes.push([t,'delete']);return c},
   eq:()=>c,in:()=>c,is:()=>c,gt:()=>c,gte:()=>c,order:()=>c,limit:()=>c,maybeSingle:()=>c,single:()=>c,
   then:(f,g)=>Promise.resolve(op==='insert'?(t==='garnished_email_log'&&over.duplicate?{error:{code:'23505'}}:{data:{id:'new-'+t,code:'private-code',expires_at:'2099-01-01T12:00:00Z'}}):counting?{count:rows.count}:{data:t==='garnished_email_log'?rows.recent:rows[t]}).then(f,g)};
  return c;
 };
 const sent=[],h=load('send-garnished-email',{...base,...mail},{from,auth:{getUser:async()=>({data:{user:rows.user?{id:rows.user,email:'Owner@example.invalid'}:null}})}},async(u,o)=>{sent.push({key:o.headers['Idempotency-Key'],...JSON.parse(o.body)});return {ok:ok===200,status:ok,json:async()=>({id:'m'})}});
 const res=await h(new Request('https://f.invalid',{method:'POST',headers:{origin:'https://garnishedcatering.com',authorization:'Bearer t'},body:JSON.stringify({business_id:id(1),request_id:id(9),kind:'quote_ready',invoice_id:id(2),recipient:'maya@example.invalid',...input})}));
 return {...await res.json(),status:res.status,sent,writes};
};
let s=await sendEmail();
assert.equal(s.status,200);assert.deepEqual(s.sent[0].to,['maya@example.invalid']);assert.equal(s.sent[0].reply_to,'team@example.invalid');
assert(s.sent[0].text.startsWith('Hi Maya,')&&s.sent[0].text.includes('Total: $100.00')&&s.sent[0].text.includes('50% deposit: $50.00')&&s.sent[0].text.includes('quote=private-code'));
assert(!s.sent[0].text.includes('Approval Code'));
s=await sendEmail({garnished_quote_links:{id:'q',code:'kept-code',approval_code:'482915'}});assert(s.sent[0].text.includes('Your Approval Code: 482915')&&s.sent[0].html.includes('482915'));
s=await sendEmail();
assert.equal(s.writes.find(w=>w[0]==='garnished_email_log')[1],'insert');assert.equal(s.writes.at(-1)[2].status,'sent');
// A client with a link already keeps it, and nobody gets a sign-up invitation.
s=await sendEmail({garnished_quote_links:{id:'q',code:'kept-code'}});assert(s.sent[0].text.includes('?client=1&quote=kept-code')&&!s.sent[0].text.includes('invite=')&&!s.writes.some(w=>w[0]==='garnished_quote_links'&&w[1]==='insert'));
s=await sendEmail({},{test:true,template:{subject:'Hello {First Name}',message:'Total {Total}',button:'Open'},recipient:'maya@example.invalid'});
assert.deepEqual(s.sent[0].to,['owner@example.invalid']);assert.equal(s.sent[0].subject,'Test: Hello Maya');assert(!s.writes.some(w=>w[0]==='garnished_quote_links'));
for(const [over,input,status] of [[{user:'helper'},{},403],[{user:null},{},401],[{},{recipient:'other@example.invalid'},409],[{recent:[{id:'x'}]},{},409],[{duplicate:true},{},409],[{count:100},{},429],
 [{},{kind:'client_invite'},400],[{},{kind:'constructor'},400],[{},{kind:'deposit_received'},400],[{},{kind:'balance_reminder'},400],[{},{kind:'thank_you'},400],[{garnished_client_approvals:{id:'a'}},{},400],[{},{test:true,template:{subject:'{Nope}',message:'x',button:''}},400]]){
 s=await sendEmail(over,input);assert.equal(s.status,status,JSON.stringify([over,input,s.error]));assert.equal(s.sent.length,0);assert(s.error);
}
s=await sendEmail({duplicate:true});assert(s.writes.some(w=>w[0]==='garnished_quote_links'&&w[1]==='delete'));
s=await sendEmail({},{},422);assert.equal(s.status,502);assert(s.error.includes('Nothing was sent'));
s=await sendEmail({},{},500);assert.equal(s.status,502);assert(!s.error.includes('Nothing was sent'));assert.equal(s.writes.at(-1)[2].status,'unsure');
// Reminders go only to orders they fit, by the business's own calendar.
const why=(kind,o={})=>shared.garnishedEmailBlocked(kind,{business:{timezone:'America/Chicago'},customer:{email:'x@example.invalid'},items:[{quantity:1,unit_price:100}],payments:o.paid?[{amount:o.paid}]:[],approval:o.approved?{}:null,
 invoice:{document_type:o.type||'quote',status:o.status||'sent',expires_on:o.expires||null}});
const memphis=new Intl.DateTimeFormat('en-CA',{timeZone:'America/Chicago'}).format(new Date());
for(const [kind,o,blocked] of [['invoice_ready',{},1],['quote_reminder',{},0],['quote_reminder',{expires:memphis},0],['quote_reminder',{expires:'2020-01-01'},1],['quote_ready',{expires:'2020-01-01'},1],['quote_reminder',{approved:1},1],['quote_reminder',{type:'invoice'},1],['quote_reminder',{status:'draft'},1],
 ['deposit_reminder',{},1],['deposit_reminder',{approved:1},0],['deposit_reminder',{type:'invoice'},0],['deposit_reminder',{type:'invoice',paid:20},0],['deposit_reminder',{type:'invoice',paid:50},1],['deposit_reminder',{type:'invoice',status:'void'},1],
 ['balance_reminder',{type:'invoice',paid:50},0],['balance_reminder',{type:'invoice',paid:100},1]])assert.equal(Boolean(why(kind,o)),Boolean(blocked),JSON.stringify([kind,o,why(kind,o)]));
s=await sendEmail({invoices:null});assert.equal(s.status,404);
// Each payment has its own receipt, whose number and totals don't change when more is paid.
const twoPayments={garnished_client_access:[{id:'a'}],payments:[{id:id(6),amount:50,paid_at:'2026-12-22T18:00:00Z',method:'Zelle',created_at:'2026-12-22T18:00:00Z'},{id:id(5),amount:50,paid_at:'2026-12-23T18:00:00Z',method:'Venmo',created_at:'2026-12-20T18:00:00Z'}]};
s=await sendEmail(twoPayments,{kind:'receipt',payment_id:id(5)});
assert.equal(s.status,200);for(const text of ['Receipt: 1058-1','This payment: $50.00','Paid by: Venmo','Total paid: $50.00','Balance: $50.00'])assert(s.sent[0].text.includes(text),text);
assert.equal(s.writes.find(w=>w[0]==='garnished_email_log')[2].payment_id,id(5));
s=await sendEmail(twoPayments,{kind:'receipt'});assert(s.sent[0].text.includes('Receipt: 1058-2')&&s.sent[0].text.includes('Balance: $0.00'));assert.equal(s.writes.find(w=>w[0]==='garnished_email_log')[2].payment_id,id(6));
s=await sendEmail(twoPayments,{kind:'receipt',payment_id:id(7)});assert.equal(s.status,404);assert.equal(s.sent.length,0);
s=await sendEmail(twoPayments,{kind:'quote_ready',payment_id:id(5)});assert.equal(s.status,400);assert.equal(s.sent.length,0);
s=await sendEmail();assert.equal(s.writes.find(w=>w[0]==='garnished_email_log')[2].payment_id,null);
// Approving from the private link thanks the client once, for quotes and invoices.
const approve=async({type='quote',paid=0,logged=new Set(),sent=[],ok=true}={})=>{
 const rows={invoices:{id:'i',invoice_number:1058,document_type:type,status:'sent',customer_id:'c',event_id:null,tax_amount:0,discount_amount:0},
  businesses:{name:'TEST Garnished (not real)',email:'team@example.invalid',timezone:'America/Chicago'},customers:{id:'c',name:'Maya Test',email:'maya@example.invalid'},
  invoice_items:[{quantity:1,unit_price:200}],payments:paid?[{id:'p',amount:paid,paid_at:'2026-12-23'}]:[],garnished_email_templates:null};
 const db={rpc:async name=>name==='garnished_quote_link'?{data:[{id:'l',code:'11111111-1111-1111-1111-111111111111',business_id:'b',invoice_id:'i',customer_id:'c',recipient_email:'maya@example.invalid'}]}:{data:{approved:true,approval_id:'a-1'}},
  from:t=>{const c={select:()=>c,eq:()=>c,maybeSingle:async()=>({data:rows[t]}),then:f=>f({data:rows[t]}),
   insert:row=>({select:()=>({single:async()=>{if(logged.has(row.request_id))return {error:{code:'23505'}};logged.add(row.request_id);return {data:{id:'log'}}}})}),update:()=>({eq:async()=>({})})};return c}};
 const h=load('garnished-quote-link',{...base,...mail},db,async(u,o)=>{sent.push(JSON.parse(o.body));return {ok,status:ok?200:500,json:async()=>({id:'m'})}});
 const res=await h(new Request('https://f.invalid',{method:'POST',headers:{origin:'https://garnishedcatering.com'},body:JSON.stringify({action:'approve',code:'11111111-1111-1111-1111-111111111111',digits:'123456',first_name:'Maya',last_name:'Test'})}));
 return {status:res.status,sent,toClient:sent.filter(m=>m.to[0]==='maya@example.invalid')};
};
let a=await approve();assert.equal(a.status,200);assert.equal(a.sent.length,2);assert.equal(a.toClient.length,1);
assert.equal(a.toClient[0].subject,'Thanks for Approving Your Order');assert(a.toClient[0].text.includes('?client=1&quote=11111111'));assert(!a.toClient[0].text.includes('Approval Code'));
const once=new Set();await approve({logged:once});assert.equal((await approve({logged:once})).toClient.length,0);
a=await approve({type:'invoice'});assert.equal(a.toClient.length,1);assert(a.toClient[0].text.includes('approving your order')&&!/quote\./i.test(a.toClient[0].text));
assert.equal((await approve({paid:100})).toClient.length,0);
assert.equal((await approve({ok:false})).status,200);
// A saved message emails the other side once, and only for the person who just wrote it.
const messageEmail=async({role='team',user='u',email='maya@garnishedcatering.com',status='sent',age=0,count=1,duplicate=false,link={id:'q',code:'kept'},ok=200}={})=>{
 const sent=[],writes=[],rows={garnished_client_review_messages:{id:'22222222-2222-4222-8222-222222222222',business_id:'b',invoice_id:'i',customer_id:'c',author_user_id:'u',author_role:role,body:'Yes <b>we</b> can {Total}',created_at:new Date(Date.now()-age).toISOString()},
  invoices:{id:'i',invoice_number:1058,document_type:'quote',status},customers:{id:'c',name:'Maya Test',email},businesses:{name:'TEST Garnished (not real)',email:'team@example.invalid'},garnished_email_templates:null,garnished_client_approvals:null,garnished_quote_links:link};
 const from=t=>{let op='read',counting=false;const c={select:(_,o)=>{counting=Boolean(o?.head);return c},insert:row=>{op='insert';writes.push([t,row]);return c},update:()=>{op='update';return c},delete:()=>{op='delete';writes.push([t,'delete']);return c},eq:()=>c,is:()=>c,gte:()=>c,maybeSingle:()=>c,single:()=>c,
  then:(f,g)=>Promise.resolve(op==='insert'?(t==='garnished_email_log'&&duplicate?{error:{code:'23505'}}:{data:{id:'new',code:'fresh',approval_code:'482915'}}):counting?{count}:{data:rows[t]}).then(f,g)};return c};
 const h=load('garnished-message-email',{...base,...mail},{from,auth:{getUser:async()=>({data:{user:user?{id:user,email:'who@example.invalid'}:null}})}},async(u,o)=>{sent.push({key:o.headers['Idempotency-Key'],...JSON.parse(o.body)});return {ok:ok===200,status:ok,json:async()=>({id:'m'})}});
 const res=await h(new Request('https://f.invalid',{method:'POST',headers:{origin:'https://garnishedcatering.com',authorization:'Bearer t'},body:JSON.stringify({message_id:'22222222-2222-4222-8222-222222222222'})}));
 return {...await res.json(),status:res.status,sent,writes};
};
let w=await messageEmail();assert.equal(w.status,200);assert.deepEqual(w.sent[0].to,['maya@garnishedcatering.com']);assert(w.sent[0].text.includes('Yes <b>we</b> can {Total}')&&w.sent[0].html.includes('&lt;b&gt;we')&&w.sent[0].text.includes('quote=kept')&&!w.sent[0].text.includes('Approval Code'));
assert.equal(w.writes.find(x=>x[0]==='garnished_email_log')[1].request_id,'22222222-2222-4222-8222-222222222222');
w=await messageEmail({link:null});assert(w.sent[0].html.includes('(901) 482-3096 &middot; garnishedcatering.com'));assert(w.sent[0].text.includes('quote=fresh')&&w.sent[0].text.includes('Your Approval Code: 482915'));
for(const [a,b] of [['x@example.invalid',1],['x@example.com',1],['x@a.example.org',1],['x@site.test',1],['delivered+x@resend.dev',0],['x@gmail.com',0],['x@bestexample.com',0],['x@contest.com',0]])assert.equal(shared.garnishedTestEmail(a),Boolean(b),a);
w=await messageEmail({email:'maya@example.invalid'});assert.equal(w.sent.length,0);
w=await messageEmail({role:'client'});assert(w.sent[0].html.includes('garnished-circle-transparent.png')&&w.sent[0].html.includes('(901) 482-3096 &middot; garnishedcatering.com'));assert.deepEqual(w.sent[0].to,['team@example.invalid']);assert.equal(w.sent[0].subject,'New Message from Maya Test About Quote 1058');assert(w.sent[0].html.includes('>View &amp; Reply</a>'));assert(w.sent[0].text.includes('?team=1&reply=i')&&!w.sent[0].html.includes('<b>we'));
for(const [o,status] of [[{user:'someone-else'},404],[{user:null},401],[{age:700000},400],[{email:''},200],[{status:'draft'},200],[{duplicate:true,link:null},409],[{count:100},429],[{role:'client',count:11},200]]){w=await messageEmail(o);assert.equal(w.status,status,JSON.stringify(o));assert.equal(w.sent.length,0,JSON.stringify(o));assert(!w.sent.length&&w.sent!==true)}
w=await messageEmail({ok:422,link:null});assert.equal(w.status,502);assert(w.writes.some(x=>x[1]==='delete'));
// A question from a private link is saved, then Garnished is told once. A failed alert still saves it.
for(const ok of [true,false]){
 const sent=[],saved=[],rows={invoices:{invoice_number:1058,document_type:'quote'},customers:{name:'Maya Test'},businesses:{email:'team@example.invalid'}};
 const db={rpc:async()=>({data:[{id:'l',business_id:'b',invoice_id:'i',customer_id:'c',recipient_email:'maya@example.invalid'}]}),from:t=>{let made=false;const c={select:()=>c,insert:row=>{made=true;saved.push(row);return c},eq:()=>c,gte:()=>c,maybeSingle:()=>c,single:()=>c,then:(f,g)=>Promise.resolve(made?{data:{id:'m-1'}}:{count:0,data:rows[t]}).then(f,g)};return c}};
 const h=load('garnished-quote-link',{...base,...mail},db,async(u,o)=>{sent.push({key:o.headers['Idempotency-Key'],...JSON.parse(o.body)});return {ok,status:ok?200:500}});
 const res=await h(new Request('https://f.invalid',{method:'POST',headers:{origin:'https://garnishedcatering.com'},body:JSON.stringify({action:'message',code:'11111111-1111-1111-1111-111111111111',body:'Can we add rolls?'})}));
 assert.deepEqual(await res.json(),{saved:true});assert.equal(saved.length,1);assert.equal(sent.length,1);assert.deepEqual(sent[0].to,['team@example.invalid']);assert.equal(sent[0].key,'garnished-message-m-1');assert(sent[0].text.includes('Can we add rolls?'));
}
// A signed-in client approving sends the same two emails, saved under their own sign-in.
const account=async({user={email:'Maya@example.invalid'},error=null,seen='v1'}={})=>{
 const sent=[],asked=[];
 const rows={invoices:{id:'i',business_id:'b',customer_id:'c',invoice_number:1058,document_type:'quote',status:'sent',event_id:null,tax_amount:0,discount_amount:0},businesses:{name:'TEST Garnished (not real)',email:'team@example.invalid'},customers:{id:'c',name:'Maya Test',email:'maya@example.invalid'},invoice_items:[{quantity:1,unit_price:200}],payments:[],garnished_email_templates:null};
 const db={auth:{getUser:async()=>({data:{user}})},rpc:async(name,a)=>{asked.push([name,a]);if(a.p_seen!=='v1')return {data:{error:'This changed while you were looking.',changed:true}};return error?{error}:{data:{approved:true,approval_id:'a-2'}}},
  from:t=>{const c={select:()=>c,eq:()=>c,maybeSingle:async()=>({data:rows[t]}),then:f=>f({data:rows[t]}),insert:()=>({select:()=>({single:async()=>({data:{id:'log'}})})}),update:()=>({eq:async()=>({})})};return c}};
 const h=load('garnished-quote-link',{...base,...mail},db,async(u,o)=>{sent.push(JSON.parse(o.body));return {ok:true,status:200,json:async()=>({id:'m'})}});
 const res=await h(new Request('https://f.invalid',{method:'POST',headers:{origin:'https://garnishedcatering.com',authorization:'Bearer t'},body:JSON.stringify({action:'approve_account',invoice_id:'11111111-1111-1111-1111-111111111111',accept:true,seen})}));
 return {status:res.status,sent,asked};
};
let acc=await account();assert.equal(acc.status,200);assert.equal(acc.asked[0][0],'garnished_approve_invoice_seen');assert.equal(acc.sent.length,2);
assert(acc.sent.some(m=>m.to[0]==='team@example.invalid'));assert(acc.sent.find(m=>m.to[0]==='maya@example.invalid').text.includes('?client=1&show=invoices'));
for(const seen of ['old',undefined,'']){acc=await account({seen:seen===undefined?null:seen});assert.equal(acc.status,409);assert.equal(acc.sent.length,0)}
acc=await account({user:null});assert.equal(acc.status,401);assert.equal(acc.asked.length,0);assert.equal(acc.sent.length,0);
acc=await account({error:{code:'P0001',message:'Already approved'}});assert.equal(acc.status,400);assert.equal(acc.sent.length,0);
console.log('Request alert, confirmation, daily reminder, email wording and tapped email checks passed');
// Payments recorded at the same instant keep one receipt number, whatever order they arrive in.
{const same='2026-12-23T17:04:48Z',pays=[{id:'b',created_at:same,paid_at:same},{id:'a',created_at:same,paid_at:same}];
for(const list of [pays,[...pays].reverse()])if(shared.garnishedReceiptFor({invoice_number:'T'},list,'a').number!=='T-1')throw Error('Receipt tie-break failed');}
