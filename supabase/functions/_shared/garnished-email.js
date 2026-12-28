// Garnished emails: default wording, fill-ins and layout. index.html carries an exact copy for its previews;
// scripts/test-request-emails.mjs fails if the two differ.
export const GARNISHED_EMAILS={
 request_received:{name:'Request Received',when:'auto',subject:'We Got Your Catering Request',button:'',
  message:'Hi {First Name},\n\nThanks for reaching out to Garnished Catering. We have your request and we’ll follow up about availability, menu options and pricing.\n\nThis isn’t a booking yet. If anything changes, just reply to this email or call {Phone}.',
  fields:['First Name','Event','Event Date','Guests'],facts:['Event','Event Date','Guests']},
 daily_reminder:{name:'Daily Reminder',when:'auto',subject:'Garnished Catering: Today’s Tasks and Unpaid Invoices',button:'Open the Studio',
  message:'Here’s what needs attention today, {Today}.',note:'Check payment status before following up with customers.',
  fields:['Today','Tasks Due','Invoices Due'],facts:['Tasks Due','Invoices Due']},
 new_message:{name:'New Message',when:'auto',subject:'A New Message from {Business}',button:'Read and Reply',
  message:'Hi {First Name},\n\nYou have a new message about your order:\n\n{Message}\n\nUse the button to write back.',
  fields:['First Name','Number','Message'],facts:['Number']},
 client_invite:{name:'Client Invite',when:'invite',subject:'Your Garnished Catering {Document}',button:'Open My Account',
  message:'We’re glad you’re here! You can find your {Document} in your own private account. Take a look when you have a moment. If there’s a dish you’d like to swap or a detail we missed, leave us a message there.',
  note:'This private invitation expires in seven days. Check Spam or Junk if you don’t see our emails.',fields:['First Name','Document'],facts:[]},
 team_invite:{name:'Team Invite',when:'invite',subject:'You’re Invited to {Business}',button:'Accept Invitation',
  message:'The owner of {Business} has invited you to join the team Studio.',
  note:'This invitation expires in seven days. If you weren’t expecting it, you can ignore this email.',fields:[],facts:[]},
 quote_ready:{name:'Quote Ready',when:'tap',subject:'Your Garnished Catering Quote Is Ready',button:'View My Quote',
  message:'Hi {First Name},\n\nYour quote is ready to look over. You can ask for changes or approve it online.',
  fields:['First Name','Event','Event Date','Number','Total','Deposit','Good Through'],facts:['Event','Event Date','Total','Deposit','Good Through']},
 quote_reminder:{name:'Quote Reminder',when:'tap',subject:'Your Quote Is Still Waiting',button:'View My Quote',
  message:'Hi {First Name},\n\nJust checking in on your quote. You can ask for changes or approve it online. If you’ve already decided, please reply and let us know.',
  fields:['First Name','Event','Event Date','Number','Total','Deposit','Good Through'],facts:['Event','Event Date','Total','Deposit','Good Through']},
 invoice_ready:{name:'Invoice Ready',when:'tap',subject:'Your Garnished Catering Invoice Is Ready',button:'View My Invoice',
  message:'Hi {First Name},\n\nYour invoice is ready. You can look it over and see how to pay online.',
  fields:['First Name','Event','Event Date','Number','Total','Deposit','Paid','Balance','Due Date'],facts:['Event','Event Date','Total','Deposit','Due Date']},
 approved:{name:'Order Approved',when:'tap',subject:'Thanks for Approving Your Order',button:'See How to Pay',
  message:'Hi {First Name},\n\nThank you for approving your order. To hold your date, pay the 50% deposit or the full amount by Venmo, Zelle, Cash App or Apple Pay.',
  fields:['First Name','Event','Event Date','Number','Total','Deposit','Balance','Due Date'],facts:['Event Date','Deposit','Balance','Due Date']},
 approve_again:{name:'Approve Again',when:'tap',subject:'Please Approve Your Updated Order',button:'Review and Approve',
  message:'Hi {First Name},\n\nThe food or price changed after you approved your order. Please look it over and approve it again.',
  fields:['First Name','Event','Event Date','Number','Total'],facts:['Number','Event','Event Date','Total']},
 deposit_reminder:{name:'Deposit Reminder',when:'tap',subject:'Hold Your Date with a 50% Deposit',button:'See How to Pay',
  message:'Hi {First Name},\n\nA quick reminder that your date isn’t held yet. Pay the 50% deposit or the full amount by Venmo, Zelle, Cash App or Apple Pay. If you’ve already sent it, thank you, and please ignore this note.',
  fields:['First Name','Event','Event Date','Number','Total','Deposit','Deposit Left','Paid'],facts:['Event','Event Date','Deposit Left','Total']},
 deposit_received:{name:'Deposit Received',when:'tap',subject:'Your Date Is Held',button:'View My Order',
  message:'Hi {First Name},\n\nWe have your deposit, so your date is held. Thank you!',
  fields:['First Name','Event','Event Date','Number','Total','Paid','Balance','Due Date'],facts:['Event Date','Paid','Balance','Due Date']},
 balance_reminder:{name:'Balance Reminder',when:'tap',subject:'A Reminder About Your Balance',button:'See How to Pay',
  message:'Hi {First Name},\n\nA quick reminder about the balance for your event. If you’ve already sent it, thank you, and please ignore this note.',
  fields:['First Name','Event','Event Date','Number','Total','Paid','Balance','Due Date'],facts:['Event Date','Balance','Due Date']},
 receipt:{name:'Receipt',when:'tap',subject:'Your Garnished Catering Receipt',button:'View My Order',
  message:'Hi {First Name},\n\nThank you. Here’s the receipt for your payment.',
  fields:['First Name','Event','Number','Receipt Number','Payment','Payment Date','Paid By','Total','Paid','Balance','Due Date'],facts:['Receipt Number','Number','Payment','Payment Date','Paid By','Total','Paid','Balance','Due Date']},
 event_details:{name:'Event Details',when:'tap',subject:'Your Event Details',button:'View My Order',
  message:'Hi {First Name},\n\nYour event is coming up. Please check these details and reply if anything has changed.',
  fields:['First Name','Event','Event Date','Event Time','Guests','Location'],facts:['Event','Event Date','Event Time','Guests','Location']},
 thank_you:{name:'Thank You',when:'tap',subject:'Thank You from Garnished Catering',button:'',
  message:'Hi {First Name},\n\nThank you for letting us cater your event. We hope you and your guests loved the food, and we’d love to cook for you again.',
  fields:['First Name','Event','Event Date'],facts:[]}
};
// Made-up order for previews and tests.
export const GARNISHED_SAMPLE={'First Name':'Maya',Event:'Brooks Family Reunion','Event Date':'Sat, Feb 20, 2027','Event Time':'5:00 PM',Guests:'45',Location:'Sample Hall, 200 Example Ave',Number:'Quote 1058',Total:'$1,418.79',Deposit:'$709.40',Paid:'$709.40',Balance:'$709.39','Due Date':'Sat, Feb 13, 2027',Payment:'$709.40','Payment Date':'Tue, Dec 22, 2026','Paid By':'Venmo','Receipt Number':'1058-1','Good Through':'Tue, Jan 5, 2027','Deposit Left':'$709.40',Document:'quote 1058',Message:'Yes, we can swap the vegetables for salad. The price stays the same.',Today:'Tuesday, December 22','Tasks Due':'2','Invoices Due':'1'};
const GARNISHED_FACT_LABELS={Number:'Order','Tasks Due':'Tasks due or overdue','Invoices Due':'Unpaid invoices due today or earlier','Event Date':'Date','Event Time':'Time',Deposit:'50% deposit','Deposit Left':'Left to hold your date','Good Through':'Good through','Receipt Number':'Receipt',Balance:'Balance','Due Date':'Balance due by',Paid:'Total paid',Payment:'This payment','Payment Date':'Received','Paid By':'Paid by'};
const GARNISHED_BLANKS={'First Name':'there',Event:'your event','Event Date':'a date to be set',Business:'Garnished Catering',Phone:'(901) 482-3096',Document:'quotes and invoices'};
export const GARNISHED_FONTS={soft:"Cormorant,Georgia,'Times New Roman',serif",bookish:"'Libre Baskerville',Baskerville,Georgia,serif",modern:"Montserrat,Helvetica,Arial,sans-serif"};
const emailEsc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const emailMoney=n=>'$'+Number(n||0).toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2});
// Until Branding is saved, everything keeps the original green and lettering.
export function garnishedBrand(b){
 const s=b?.branding&&typeof b.branding==='object'?b.branding:null,text=x=>String(x??'').trim();
 const color=s&&/^#[0-9a-f]{6}$/i.test(text(b.accent_color))?text(b.accent_color).toLowerCase():'#3e552d';
 const light=[1,3,5].map(i=>parseInt(color.slice(i,i+2),16)/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4);
 const contrast=1.05/(.2126*light[0]+.7152*light[1]+.0722*light[2]+.05);
 const social=(value,host)=>{
  const handle=text(value).replace(/^https?:\/\//i,'').replace(/^(www\.|m\.)?(instagram|facebook)\.com\//i,'').replace(/^@/,'').replace(/[/?#].*$/,'');
  return /^[A-Za-z0-9._-]{1,80}$/.test(handle)?'https://www.'+host+'.com/'+handle:'';
 };
 const site=text(b?.website).replace(/^https?:\/\//i,'').replace(/\/+$/,'');
 return {saved:Boolean(s),color,readable:contrast>=4.5,heading:GARNISHED_FONTS[s?.heading]?s.heading:'bookish',
  logo:/^https:\/\/[^\s"'<>]+$/.test(text(b?.logo_url))?text(b.logo_url):'',name:text(b?.name)||'Garnished Catering',
  phone:text(b?.phone),website:/^[A-Za-z0-9.-]+\.[A-Za-z]{2,}(\/[^\s"'<>]*)?$/.test(site)?site:'',instagram:social(s?.instagram,'instagram'),facebook:social(s?.facebook,'facebook'),
  signoff:text(s?.signoff),layout:['garden','simple'].includes(s?.layout)?s.layout:'classic',
  show:{logo:true,prices:true,categories:true,details:true,deposit:true,pay:true,history:true,policy:true,signoff:true,social:false,...(s?.show||{})}};
}
export function garnishedMoneyFacts(invoice,items,payments){
 const sum=(list,f)=>(list||[]).reduce((n,x)=>n+f(x),0),cents=n=>Math.round(n*100)/100;
 const subtotal=sum(items,x=>Number(x.quantity)*Number(x.unit_price));
 const total=cents(Math.max(0,subtotal+Number(invoice?.tax_amount||0)-Number(invoice?.discount_amount||0))),paid=cents(sum(payments,p=>Number(p.amount)));
 const half=Math.round(Math.round(total*100)/2)/100;
 return {subtotal,total,paid,balance:cents(Math.max(0,total-paid)),half,deposit:Math.min(total,Math.max(Number(invoice?.deposit_required)||0,half)),held:total>0&&paid>=half};
}
export function garnishedDay(value,zone,options={weekday:'short',month:'short',day:'numeric',year:'numeric'}){
 if(!value)return '';
 const plain=/^\d{4}-\d{2}-\d{2}$/.test(value),date=new Date(plain?value+'T12:00:00Z':value);
 return isNaN(date)?'':date.toLocaleDateString('en-US',{...options,timeZone:plain?'UTC':zone||'America/Chicago'});
}
// The rest is due 7 days before the event; without an event date, the document's own due date is used.
// It is never earlier than the day it could first be paid: an invoice's issue date, or today for a quote.
export function garnishedRestDueDay(invoice,event,zone){
 if(!event?.event_at)return invoice?.due_date||'';
 const date=value=>new Intl.DateTimeFormat('en-CA',{timeZone:zone||'America/Chicago',year:'numeric',month:'2-digit',day:'2-digit'}).format(value);
 const day=new Date(Date.parse(date(new Date(event.event_at))+'T12:00:00Z')-7*86400000).toISOString().slice(0,10);
 const first=invoice?.document_type==='quote'?date(new Date()):invoice?.issue_date||'';
 return day<first?first:day;
}
export function garnishedRestDue(invoice,event,zone){
 return garnishedDay(garnishedRestDueDay(invoice,event,zone),zone);
}
export // A quote's last day still counts, by the business's own calendar.
const garnishedToday=zone=>new Intl.DateTimeFormat('en-CA',{timeZone:zone||'America/Chicago',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date());
const garnishedQuoteExpired=(invoice,zone)=>invoice?.document_type==='quote'&&Boolean(invoice.expires_on)&&invoice.expires_on<garnishedToday(zone);
// A receipt covers one payment. It counts payments in the order they were recorded, so its number and totals never change later.
export function garnishedReceiptFor(invoice,payments,id){
 const list=[...(payments||[])].sort((a,b)=>String(a.created_at||a.paid_at).localeCompare(String(b.created_at||b.paid_at))||String(a.paid_at).localeCompare(String(b.paid_at))||String(a.id).localeCompare(String(b.id)));
 const at=id?list.findIndex(p=>p.id===id):list.length-1;
 return at<0?null:{payment:list[at],number:invoice.invoice_number+'-'+(at+1),payments:list.slice(0,at+1)};
}
const garnishedEventName=event=>/— approved$/.test(event?.title||'')?'':String(event?.title||'').trim();
export function garnishedEmailValues({business,customer,invoice,items,payments,event,receipt}){
 const zone=business?.timezone,r=receipt||garnishedReceiptFor(invoice||{},payments),last=r?.payment,m=garnishedMoneyFacts(invoice,items,receipt?receipt.payments:payments);
 return {'First Name':String(customer?.first_name||customer?.name||'').trim().split(/\s+/)[0],Event:garnishedEventName(event),'Event Date':garnishedDay(event?.event_at,zone),
  'Event Time':event?.event_at?new Date(event.event_at).toLocaleTimeString('en-US',{timeZone:zone||'America/Chicago',hour:'numeric',minute:'2-digit'}):'',
  Guests:event?.guest_count||'',Location:event?.address||event?.venue||'',Number:invoice?(invoice.document_type==='quote'?'Quote ':'Invoice ')+invoice.invoice_number:'',
  Total:emailMoney(m.total),Deposit:emailMoney(m.deposit),'Deposit Label':m.deposit===m.half?'':'Deposit requested','Deposit Left':emailMoney(Math.max(0,m.half-m.paid)),'Good Through':invoice?.document_type==='quote'?garnishedDay(invoice.expires_on,zone):'','Receipt Number':r?.number||'',Paid:emailMoney(m.paid),Balance:emailMoney(m.balance),'Due Date':m.balance>0?garnishedRestDue(invoice,event,zone):'',
  Payment:last?emailMoney(last.amount):'','Payment Date':garnishedDay(last?.paid_at,zone),'Paid By':last?.method||''};
}
// Returns why an email can't go out yet, or '' when it can.
export function garnishedEmailBlocked(kind,{business,customer,invoice,items,payments,event,approval,previous}){
 const m=garnishedMoneyFacts(invoice,items,payments),passed=event?.event_at&&Date.parse(event.event_at)<Date.now();
 if(!customer?.email)return 'Add the customer’s email first';
 if(!['sent','partial','paid','overdue'].includes(invoice?.status))return 'Share it with the client first';
 const quote=invoice.document_type==='quote',open=!quote?'Only for quotes':approval?'Already approved':!(m.total>0)?'Add items first':garnishedQuoteExpired(invoice,business?.timezone)?'Expired. Extend it first':'';
 const waiting=quote&&!approval&&!(m.paid>0)?'Not approved yet':'';
 const over=passed?'The event has passed':'';
 return {quote_ready:over||open,quote_reminder:over||open,
  invoice_ready:quote?'Only for invoices':!(m.total>0)?'Add items first':m.balance>0?'':'Nothing is owed',
  approve_again:over||(approval?'Already approved':!previous?'Only after an approved order changes':!(m.total>0)?'Add items first':garnishedQuoteExpired(invoice,business?.timezone)?'Expired. Extend it first':''),
  deposit_reminder:over||waiting||(!(m.total>0)?'Add items first':m.held?'The deposit is already in':''),
  approved:over||(!approval?'Not approved yet':m.held?'The deposit is already in':''),
  deposit_received:m.held?'':'No 50% deposit recorded yet',
  balance_reminder:waiting||(m.balance>0?'':'Nothing is owed'),
  receipt:m.paid>0?'':'No payment recorded yet',
  event_details:!event?.event_at?'Add an event date first':passed?'The event has passed':'',
  thank_you:!passed?'The event hasn’t happened yet':approval||m.paid>0?'':'This order was never approved or paid'}[kind]??'Unknown email';
}
export function garnishedEmailProblem(kind,t){
 const spec=GARNISHED_EMAILS[kind];
 if(!spec)return 'Unknown email';
 if(!String(t.subject||'').trim()||!String(t.message||'').trim())return 'Add a subject and a message';
 if(spec.when==='invite'&&!String(t.button||'').trim())return 'Invitations need a button, or there’s no link';
 if(t.subject.length>150||t.message.length>3000||String(t.button||'').length>40)return 'That’s too long to send';
 const odd=(t.subject+t.message+(t.button||'')).match(/\{[^{}]*\}/g)?.find(x=>![...spec.fields,'Business','Phone'].includes(x.slice(1,-1)));
 return odd?odd+' can’t be filled in for this email':'';
}
// Addresses reserved for testing. Nothing can be delivered to them, so they are never emailed or shown in a message.
export const garnishedTestEmail=address=>/[.@](invalid|test|example|localhost)$|[.@]example\.(com|net|org)$/i.test(String(address||'').trim());
// template: the owner's saved wording, or null for the original.
export function garnishedEmail(kind,template,business,values,{url='',note,logo,code='',signature}={}){
 const spec=GARNISHED_EMAILS[kind],b=garnishedBrand(business),t={subject:spec.subject,message:spec.message,button:spec.button,...(template||{})};
 const all={Business:b.name,Phone:b.phone,...values},fill=s=>String(s||'').replace(/\{([^{}]+)\}/g,(_,k)=>String(all[k]||'').trim()||GARNISHED_BLANKS[k]||'');
 const subject=fill(t.subject).replace(/\s+/g,' ').trim(),paragraphs=fill(t.message).trim().split(/\n\s*\n/),label=fill(t.button).trim()||(spec.when==='invite'?spec.button:'');
 const facts=spec.facts.filter(k=>String(all[k]??'').trim()).map(k=>[(k==='Deposit'&&all['Deposit Label'])||GARNISHED_FACT_LABELS[k]||k,String(all[k])]);
 const small=note??spec.note??'',sign=signature??(b.signoff||b.name),button=url&&label,boxed=/(^|\n)\s*\{Message\}\s*(\n|$)/.test(t.message)?String(all.Message||'').trim():'';
 const contact=[b.phone,b.website].filter(Boolean),social=[['Instagram',b.instagram],['Facebook',b.facebook]].filter(x=>x[1]);
 const link=b.readable?b.color:'#233026',ink='color:#233026',tint='#'+[1,3,5].map(i=>Math.round(parseInt(b.color.slice(i,i+2),16)*.09+232).toString(16).padStart(2,'0')).join('');
 const html='<div style="background:#eef2e9;padding:20px 10px;font:400 16px/1.55 Montserrat,Helvetica,Arial,sans-serif;color:#364238"><div style="max-width:560px;margin:auto;background:#fff;border-radius:14px;overflow:hidden">'+
  '<table role="presentation" style="width:100%;border-collapse:collapse;border-bottom:3px solid '+b.color+'"><tr><td style="width:1%;padding:16px 0 14px 22px"><img src="'+emailEsc(logo||b.logo||'https://garnishedcatering.com/assets/garnished-circle-transparent.png')+'" height="48" alt="" style="display:block;height:48px;width:auto;max-width:130px"></td>'+
  '<td style="padding:16px 22px 14px 12px;font:400 17px/1.2 Baskerville,Georgia,serif;letter-spacing:1.5px;'+ink+'">GARNISH.ED<br><span style="font:500 10px/1.5 Helvetica,Arial,sans-serif;letter-spacing:1.5px">CATERING &bull; 901</span></td></tr></table>'+
  '<div style="padding:22px 22px 20px"><h1 style="margin:0 0 12px;font-family:'+GARNISHED_FONTS[b.heading]+';font-size:'+(b.heading==='soft'?30:24)+'px;font-weight:'+(b.heading==='modern'?600:400)+';line-height:1.15;'+ink+'">'+emailEsc(subject)+'</h1>'+
  (boxed?fill(t.message.replace('{Message}','\u0000')).trim().split(/\n\s*\n/):paragraphs).map(p=>p.trim()==='\u0000'?'<p style="margin:0 0 16px;padding:12px 14px;border-left:3px solid '+b.color+';border-radius:0 10px 10px 0;background:'+tint+';white-space:pre-line;overflow-wrap:anywhere;'+ink+'">'+emailEsc(boxed)+'</p>':'<p style="margin:0 0 14px;white-space:pre-line;overflow-wrap:anywhere">'+emailEsc(p.replace('\u0000',boxed).trim())+'</p>').join('')+
  (facts.length?'<table role="presentation" style="width:100%;margin:0 0 16px;border-collapse:separate;border-spacing:0;border-radius:10px;background:'+tint+';font-size:15px">'+facts.map(([k,v],i)=>{const pad=(i?3:11)+'px 14px '+(i===facts.length-1?11:3)+'px';return '<tr><td style="padding:'+pad+';vertical-align:top;white-space:nowrap">'+emailEsc(k)+'</td><td style="padding:'+pad+';vertical-align:top;text-align:right;font-weight:600;overflow-wrap:anywhere;'+ink+'">'+emailEsc(v)+'</td></tr>'}).join('')+'</table>':'')+
  (button&&code?'<div style="margin:0 0 16px;padding:12px;border:2px dashed '+b.color+';border-radius:10px;text-align:center"><div style="font-size:13px">Your Approval Code</div><div style="font-size:30px;font-weight:700;letter-spacing:7px;'+ink+'">'+emailEsc(code)+'</div><div style="font-size:13px">Type it on the page to approve.</div></div>':'')+
  (button?'<a href="'+emailEsc(url)+'" style="display:block;margin:0 0 16px;padding:13px 18px;border-radius:10px;background:'+b.color+';color:'+(b.readable?'#ffffff':'#151712')+';text-align:center;text-decoration:none;font-weight:600">'+emailEsc(label)+'</a>':'')+
  (sign?'<p style="margin:0;white-space:pre-line">'+emailEsc(sign)+'</p>':'')+(small?'<p style="margin:14px 0 0;font-size:13px;color:#59665a">'+emailEsc(small)+'</p>':'')+'</div>'+
  (contact.length||social.length?'<div style="padding:12px 22px 16px;border-top:1px solid #dfe5d9;font-size:13px;color:#59665a">'+contact.map(emailEsc).join(' &middot; ')+(contact.length&&social.length?'<br>':'')+social.map(([n,u])=>'<a href="'+emailEsc(u)+'" style="color:'+link+';font-weight:600">'+n+'</a>').join(' &middot; ')+'</div>':'')+'</div></div>';
 const text=[...paragraphs.map(p=>p.trim()),facts.map(([k,v])=>k+': '+v).join('\n'),button&&code?'Your Approval Code: '+code:'',button?label+': '+url:'',sign,small,[...contact,...social.map(x=>x[1])].join('\n')].filter(Boolean).join('\n\n');
 return {subject,html,text};
}
// Loads saved wording and branding. Any trouble falls back to the original wording, so an email is never lost.
export async function loadGarnishedEmail(db,businessId,kind){
 const one=async run=>{try{const r=await run();return r?.error?null:r?.data||null}catch{return null}};
 const [business,template]=await Promise.all([
  one(()=>db.from('businesses').select('name,phone,website,timezone,accent_color,logo_url,branding').eq('id',businessId).maybeSingle()),
  one(()=>db.from('garnished_email_templates').select('subject,message,button').eq('business_id',businessId).eq('kind',kind).maybeSingle())]);
 return {business,template:template&&!garnishedEmailProblem(kind,template)?template:null};
}
// Message emails always end with a phone and website, even before Settings > Branding is filled in.
export const garnishedContact=business=>({...business,phone:business?.phone||GARNISHED_BLANKS.Phone,website:business?.website||'garnishedcatering.com'});
// Who gets Garnished's own alerts: the business address, plus any copies saved in garnished_alert_copies. Trouble reading copies never stops the alert.
export async function garnishedAlertTo(db,businessId,owner){
 try{
  const {data}=await db.from('garnished_alert_copies').select('email').eq('business_id',businessId).limit(3);
  return [...new Set([owner,...(data||[]).map(x=>String(x.email||'').trim().toLowerCase()).filter(x=>/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(x))])];
 }catch{return [owner]}
}
// Tells Garnished a client wrote. The message is already saved, so a failure here never loses it.
export async function alertGarnishedMessage({db,fetch,key,from,message,invoice,name,replyTo}){
 const [{data:owned,error},{business}]=await Promise.all([db.from('businesses').select('email').eq('id',message.business_id).maybeSingle(),loadGarnishedEmail(db,message.business_id,'new_message')]);
 if(error||!owned?.email||!key||!from)throw Error('Message alert is not configured');
 const who=String(name||'a client').replace(/\s+/g,' ').trim(),order=(invoice.document_type==='quote'?'Quote ':'Invoice ')+invoice.invoice_number;
 // The same design as the client's email: crest, message box and contact footer.
 const mail=garnishedEmail('new_message',{subject:'A New Message from {First Name}',message:'{Message}',button:'View & Reply'},garnishedContact(business),{'First Name':who,Number:order,Message:message.body},{url:'https://garnishedcatering.com/?team=1&reply='+encodeURIComponent(message.invoice_id),note:'',signature:''});
 const res=await fetch('https://api.resend.com/emails',{method:'POST',signal:AbortSignal.timeout(10000),headers:{'Authorization':'Bearer '+key,'Content-Type':'application/json','Idempotency-Key':'garnished-message-'+message.id},body:JSON.stringify({from,to:await garnishedAlertTo(db,message.business_id,owned.email),...(replyTo?{reply_to:replyTo}:{}),...mail,subject:'New Message from '+who+' About '+order})});
 if(!res.ok)throw Error('Message alert: provider HTTP '+res.status);
}
