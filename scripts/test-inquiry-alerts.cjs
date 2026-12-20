// Test the production inquiry badge logic with fictional, offline records.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const html = fs.readFileSync(process.argv[2] || path.join(__dirname, '../index.html'), 'utf8');
const studio = [...html.matchAll(/<script(?:\s[^>]*)?>([\s\S]*?)<\/script>/g)]
  .map(m => m[1]).find(s => s.includes('function refreshGarnishedInquiries()'));
assert(studio, 'Studio script is present');
new vm.Script(studio); // Validate syntax of the whole script, not just the fixture.
const inbox = studio.slice(studio.indexOf('function newInquiryInbox()'), studio.indexOf('function navigateStudio('));
const controls = studio.slice(studio.indexOf('function inquiryList()'), studio.indexOf('function inquiryOrderDetails('));
const badge = {};
const alert = {setAttribute(k,v){this[k]=v}};
const source = ['direct','legacy','quote-only','unrelated','draft-only'].map(id =>
  ({id,status:'new',contact_name:id,event_type:'Dinner',email:'fictional@example.invalid',created_at:'2026-12-20T12:00:00Z'}));
const state = {garnished_inquiries:source, business_members:[],
  events:[{id:'direct-event',source_inquiry_id:'unrelated'},{id:'legacy-event',source_inquiry_id:'legacy'},{id:'draft-event',source_inquiry_id:'draft-only'}],
  invoices:[{id:'i',source_inquiry_id:'direct',event_id:'direct-event',document_type:'invoice',status:'draft'},
    {id:'q',source_inquiry_id:'quote-only',document_type:'quote'}]};
let links = [], failLinks=false;
const ctx = vm.createContext({state, TEAM_MODE:true, businessId:'fixture-workspace',
  session:{access_token:'fixture',user:{id:'owner'}},activeBusiness:{owner_id:'owner'},view:'dashboard',
  $:id=>id==='inquiryAlert'?alert:badge,header:()=>'',esc:String,fmt:String,
  req:async url=>{
    assert(url.includes('business_id=eq.fixture-workspace'));
    if(url.startsWith('/rest/v1/garnished_inquiries?')) return source;
    assert(url.startsWith('/rest/v1/invoices?'));
    assert(url.includes('document_type=eq.invoice'));
    assert(url.includes('events!invoices_event_id_business_id_fkey(source_inquiry_id)'));
    if(failLinks) throw Error('fixture failure');
    return links;
  }
});
vm.runInContext(inbox+controls,ctx);
const run = s=>vm.runInContext(s,ctx);
function label(id){return run('inquiryList()').split('<div class="item">').find(x=>x.includes('<strong>'+id+'</strong>'))}
(async()=>{
  run('updateInquiryAlert()');
  assert.equal(badge.textContent,'4'); // direct link, even for a saved draft invoice
  links=[{source_inquiry_id:'direct',events:{source_inquiry_id:'unrelated'}},
    {source_inquiry_id:null,events:{source_inquiry_id:'legacy'}}];
  await run('refreshGarnishedInquiries()');
  assert.equal(badge.textContent,'3');
  assert.equal(alert['aria-label'],'Quote inquiries: 3 new');
  for(const id of ['direct','legacy']) assert.match(label(id),/INVOICE CREATED/);
  for(const id of ['quote-only','unrelated','draft-only']) assert.match(label(id),/NEW/);
  failLinks=true;
  await run('refreshGarnishedInquiries()');
  assert.equal(badge.textContent,'3'); // don't resurrect an alert on a transient read failure
  assert.equal(run('inquiryInbox.status'),'ready');
  failLinks=false;
  links=[];
  await run('refreshGarnishedInquiries()');
  assert.equal(badge.textContent,'5');
  console.log('Garnished inquiry notifications: regression checks passed');
})().catch(error=>{console.error(error);process.exitCode=1});
