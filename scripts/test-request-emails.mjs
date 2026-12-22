// Runs the real functions with a fake database and email provider. Nothing is sent.
import {readFileSync} from 'node:fs';
import {stripTypeScriptTypes} from 'node:module';
import assert from 'node:assert/strict';
const load=(name,env,db,fetch)=>{
 let handler;const code=stripTypeScriptTypes(readFileSync(new URL('../supabase/functions/'+name+'/index.ts',import.meta.url),'utf8').replace(/^import .*\n/,''));
 new Function('createClient','Deno','fetch','console',code)(()=>db,{env:{get:k=>env[k]},serve:f=>{handler=f}},fetch,{warn(){},error(){}});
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
r=await submit(mail,inquiryDb({sameDay:2}));assert.equal(r.sent.length,1);assert.deepEqual(r.sent[0].to,['garnishedcatering@gmail.com']);
r=await submit(mail,inquiryDb(),{},false);assert.equal(r.status,200);
r=await submit({},inquiryDb());assert.equal(r.status,200);assert.equal(r.sent.length,0);
r=await submit(mail,inquiryDb({fail:true}));assert.equal(r.status,500);assert.equal(r.sent.length,0);
r=await submit(mail,inquiryDb(),{website:'bot'});assert.equal(r.sent.length,0);
// Daily reminder: right hours, once a day, signed requests only.
const hour=Number(new Intl.DateTimeFormat('en-CA',{timeZone:'UTC',hour:'2-digit',hourCycle:'h23'}).format(new Date()));
const remind=async(digestHour,{reserved=false,secret='s'}={})=>{
 const rows={businesses:[{id:'b',timezone:'UTC',reminder_digest_hour:digestHour,reminder_digest_email:'team@example.invalid'}],tasks:[{due_at:'2020-01-01T00:00:00Z'}],invoices:[{due_date:'2020-01-01'}]};
 const q=t=>{const c={insert:async()=>({error:reserved?{code:'23505'}:null}),update:()=>c,select:()=>c,eq:()=>c,neq:()=>c,not:()=>c,in:()=>c,limit:async()=>({data:rows[t]}),then:f=>f({})};return c};
 const sent=[];const h=load('garnished-daily-reminders',{...base,...mail,GARNISHED_REMINDER_JOB_SECRET:'s'},{from:q},async(u,o)=>{sent.push(JSON.parse(o.body));return {ok:true,json:async()=>({id:'m'})}});
 const res=await h(new Request('https://f.invalid',{method:'POST',headers:{authorization:'Bearer '+secret}}));return {status:res.status,sent};
};
r=await remind(hour);assert.equal(r.sent.length,1);assert(r.sent[0].text.includes('Tasks due or overdue: 1')&&r.sent[0].text.includes('https://garnishedcatering.com/?team=1'));
if(hour>0)assert.equal((await remind(hour-1)).sent.length,1);
assert.equal((await remind(hour+1)).sent.length,0);
if(hour>3)assert.equal((await remind(hour-4)).sent.length,0);
assert.equal((await remind(hour,{reserved:true})).sent.length,0);
r=await remind(hour,{secret:'wrong'});assert.equal(r.status,401);assert.equal(r.sent.length,0);
console.log('Request alert, customer confirmation and daily reminder checks passed');
