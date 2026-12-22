// Exercise the production inbox with fictional data. No network or customer records.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const html=fs.readFileSync(process.argv[2]||path.join(__dirname,'../index.html'),'utf8');
const studio=[...html.matchAll(/<script(?:\s[^>]*)?>([\s\S]*?)<\/script>/g)].map(m=>m[1]).find(s=>s.includes('function refreshGarnishedInquiries()'));
assert(studio);new vm.Script(studio);
const slice=(a,b)=>studio.slice(studio.indexOf(a),studio.indexOf(b));
const source=Object.entries({unread:'new',second:'new',race:'new',seen:'seen',manual:'quoted',booked:'booked',closed:'closed',direct:'new',legacy:'new',quoted:'new',draft:'new',voided:'new',other:'new'}).map(([id,status],i)=>({id,status,contact_name:id,event_type:'Dinner',email:'fictional@example.invalid',created_at:new Date(Date.UTC(2026,11,20,12,i)).toISOString()}));
const state={garnished_inquiries:structuredClone(source),business_members:[],events:[],invoices:[]};
const links=[
 {document_type:'invoice',status:'draft',source_inquiry_id:'direct',events:{source_inquiry_id:'other'}},
 {document_type:'invoice',status:'sent',events:{source_inquiry_id:'legacy'}},
 {document_type:'quote',status:'sent',source_inquiry_id:'quoted'},
 {document_type:'quote',status:'draft',source_inquiry_id:'draft'},
 {document_type:'invoice',status:'void',source_inquiry_id:'voided'},
 {document_type:'invoice',status:'sent',source_inquiry_id:'booked'},
 {document_type:'quote',status:'sent',source_inquiry_id:'closed'}
];
let failLinks=false,patches=0;
const badge={},alert={setAttribute(k,v){this[k]=v}};
const ctx=vm.createContext({state,refreshNavCounts(){},refreshHome(){},displayStatus:String,TEAM_MODE:true,businessId:'fixture',session:{access_token:'fixture',user:{id:'owner'}},activeBusiness:{owner_id:'owner'},view:'dashboard',
 $:id=>id==='inquiryAlert'?alert:id==='inquiryAlertCount'?badge:null,header:()=>'',esc:String,fmt:String,toast:(msg)=>{throw Error(msg)},
 req:async(url,method,body)=>{
  assert(url.includes('business_id=eq.fixture'));
  if(method==='PATCH'){
   patches++;assert(url.endsWith('&status=eq.new'));assert.equal(body.status,'seen');
   const id=url.match(/id=eq\.([^&]+)/)[1],row=source.find(r=>r.id===id);
   if(id==='race'){row.status='booked';return []}
   if(row.status!=='new')return [];
   row.status='seen';return [structuredClone(row)];
  }
  if(url.startsWith('/rest/v1/garnished_inquiries?'))return structuredClone(source);
  assert(url.startsWith('/rest/v1/invoices?'));assert(url.includes('document_type=in.(invoice,quote)'));
  if(failLinks)throw Error('fixture');return links;
 }});
vm.runInContext(slice('function newInquiryInbox()','function navigateStudio(')+slice('function inquiryList()','function inquiryOrderDetails(')+slice('function inquiryStatusPath(','function openGarnishedInquiry('),ctx);
const run=s=>vm.runInContext(s,ctx),list=()=>run('inquiryList()'),open=id=>run('markInquirySeen(state.garnished_inquiries.find(x=>x.id==='+JSON.stringify(id)+'))');
function has(label,id){assert(list().split('<div class="item inquiry-row"').find(row=>row.includes('<strong>'+id+'</strong>'))?.includes('>'+label+'</span>'),id+' is '+label)}
(async()=>{
 await run('refreshGarnishedInquiries()');assert.equal(badge.textContent,'5');assert.equal(alert['aria-label'],'Quote inquiries: 5 new');
 for(const [id,label] of Object.entries({unread:'New',seen:'Seen',booked:'Booked',closed:'Closed',direct:'Invoice Created',legacy:'Invoice Created',manual:'Quoted',quoted:'Quoted',draft:'Quote Draft',voided:'New',other:'New'}))has(label,id);
 assert(list().indexOf('<strong>unread</strong>')<list().indexOf('<strong>draft</strong>'));
 run("inquiryInbox.filter='new'");assert(list().includes('<strong>unread</strong>'));assert(!list().includes('<strong>booked</strong>'));
 run("inquiryInbox.filter='all'");await open('unread');has('Seen','unread');assert.equal(badge.textContent,'4');
 await open('direct');assert.equal(patches,1);
 await open('race');has('Booked','race');assert.equal(badge.textContent,'3');
 failLinks=true;await run('refreshGarnishedInquiries()');has('Invoice Created','direct');has('Quoted','quoted');assert.equal(badge.textContent,'3');
 if(process.argv[3])fs.writeFileSync(process.argv[3],'<meta name="viewport" content="width=device-width, initial-scale=1">'+html.match(/<style>[\s\S]*?<\/style>/)[0]+list());
 console.log('Inquiry status, sorting, filtering, links and conditional Seen checks passed');
})().catch(e=>{console.error(e);process.exitCode=1});
