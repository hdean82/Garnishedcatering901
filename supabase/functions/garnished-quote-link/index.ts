import { createClient } from "npm:@supabase/supabase-js@2.57.0";
import { alertGarnishedMessage, garnishedAlertTo, garnishedEmail, garnishedEmailBlocked, garnishedEmailValues, loadGarnishedEmail } from "../_shared/garnished-email.js";
// A client's private quote link: no sign-in. The link code shows one quote or invoice; approving also needs the code printed in their quote email.
// Signed-in clients approve here too (approve_account), so both ways send the same two emails.
const ORIGINS=new Set(["https://garnishedcatering.com","https://www.garnishedcatering.com","https://garnishedcatering901.garnishedcatering.workers.dev"]);
const UUID=/^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;
const gone="This link no longer works. Ask Garnished for a new one.";
const SITE="https://garnishedcatering.com",STUDIO=SITE+"/?team=1";
const esc=(v:unknown)=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]!));
// Tells Garnished a client said yes. A courtesy on top of the saved approval: a failure here never undoes it.
async function alertGarnished(db:any,link:any,name:string){
 const key=Deno.env.get("RESEND_API_KEY"),from=Deno.env.get("GARNISHED_FROM_EMAIL");
 if(!key||!from){console.warn("Approval alert is not configured");return}
 const [b,inv,it]=await Promise.all([
  db.from("businesses").select("email").eq("id",link.business_id).maybeSingle(),
  db.from("invoices").select("invoice_number,document_type,tax_amount,discount_amount").eq("id",link.invoice_id).eq("business_id",link.business_id).maybeSingle(),
  db.from("invoice_items").select("quantity,unit_price").eq("business_id",link.business_id).eq("invoice_id",link.invoice_id)]);
 if(b.error||inv.error||it.error||!b.data?.email||!inv.data)throw Error("Approval alert: could not read the order");
 const noun=inv.data.document_type==="quote"?"Quote":"Invoice",number=String(inv.data.invoice_number);
 const sum=(it.data||[]).reduce((t:number,x:any)=>t+Number(x.quantity)*Number(x.unit_price),0);
 const total="$"+Math.max(0,sum+Number(inv.data.tax_amount||0)-Number(inv.data.discount_amount||0)).toLocaleString("en-US",{minimumFractionDigits:2,maximumFractionDigits:2});
 const url=STUDIO+"&invoice="+encodeURIComponent(link.invoice_id),who=name.replace(/\s+/g," ");
 const rows=[["Name",who],[noun,number],["Total",total]];
 const res=await fetch("https://api.resend.com/emails",{method:"POST",signal:AbortSignal.timeout(10000),headers:{"Authorization":"Bearer "+key,"Content-Type":"application/json","Idempotency-Key":"garnished-approved-"+link.invoice_id+"-"+Date.now()},body:JSON.stringify({from,to:await garnishedAlertTo(db,link.business_id,b.data.email),reply_to:link.recipient_email,
  subject:who+" Approved "+noun+" "+number,
  text:who+" approved "+noun+" "+number+"\n\n"+rows.map(([k,v])=>k+": "+v).join("\n")+"\n\nOpen it: "+url,
  html:'<div style="background:#f5f6f0;padding:24px 12px;font-family:Montserrat,Helvetica,Arial,sans-serif;color:#151712"><div style="max-width:560px;margin:auto;background:#fff;border-top:3px solid #3e552d;padding:28px"><p style="margin:0 0 20px;font-family:Georgia,serif;letter-spacing:2px">GARNISH.ED <span style="font-size:11px">CATERING &bull; 901</span></p><h1 style="margin:0 0 16px;font:400 24px Georgia,serif">'+noun+' Approved</h1><table style="width:100%;border-collapse:collapse;font-size:15px">'+rows.map(([k,v])=>'<tr><td style="padding:8px 12px 8px 0;border-bottom:1px solid #dcdfd2;color:#5b6052">'+k+'</td><td style="padding:8px 0;border-bottom:1px solid #dcdfd2;text-align:right;font-weight:600">'+esc(v)+'</td></tr>').join("")+'</table><p style="margin:24px 0 0"><a href="'+url+'" style="display:block;background:#3e552d;color:#fff;padding:13px 18px;border-radius:10px;text-align:center;text-decoration:none;font-weight:600">Open '+noun+'</a></p></div></div>'})});
 if(!res.ok)throw Error("Approval alert: provider HTTP "+res.status);
}
// Sends the client the saved "Order Approved" email, for a quote or an invoice.
// The approval's id is the request id, which the log keeps unique, so one approval can never send it twice.
async function thankClient(db:any,link:any,approvalId:string){
 const key=Deno.env.get("RESEND_API_KEY"),from=Deno.env.get("GARNISHED_FROM_EMAIL");
 if(!key||!from||!approvalId){console.warn("Order Approved email is not configured");return}
 const inv=await db.from("invoices").select("id,invoice_number,document_type,status,customer_id,event_id,issue_date,due_date,expires_on,tax_amount,discount_amount,deposit_required").eq("id",link.invoice_id).eq("business_id",link.business_id).maybeSingle();
 if(inv.error||!inv.data)throw Error("Order Approved email: could not read the order");
 const invoice=inv.data;
 const [{business,template},owned,c,it,pay,ev]=await Promise.all([
  loadGarnishedEmail(db,link.business_id,"approved"),
  db.from("businesses").select("email").eq("id",link.business_id).maybeSingle(),
  db.from("customers").select("id,name,email").eq("id",link.customer_id).eq("business_id",link.business_id).maybeSingle(),
  db.from("invoice_items").select("quantity,unit_price").eq("business_id",link.business_id).eq("invoice_id",invoice.id),
  db.from("payments").select("id,amount,paid_at,method,created_at").eq("business_id",link.business_id).eq("invoice_id",invoice.id),
  invoice.event_id?db.from("events").select("title,event_at,guest_count,venue,address").eq("id",invoice.event_id).eq("business_id",link.business_id).maybeSingle():Promise.resolve({data:null,error:null})]);
 if(!business||owned.error||c.error||it.error||pay.error||ev.error)throw Error("Order Approved email: could not read the order");
 const rows={business,customer:c.data,invoice,items:it.data,payments:pay.data,event:ev.data,approval:{id:approvalId}};
 // Same rules as the Send button: nothing if the event passed or the deposit is already in.
 if(garnishedEmailBlocked("approved",rows))return;
 const to=link.recipient_email;
 // A signed-in client has no private link; theirs opens their account.
 const open=link.code?{url:SITE+"/?client=1&quote="+encodeURIComponent(link.code),note:"This private link is just for you. Please don’t forward it."}:{url:SITE+"/?client=1&show=invoices"};
 const mail=garnishedEmail("approved",template,business,garnishedEmailValues(rows),open);
 const {data:log,error}=await db.from("garnished_email_log").insert({business_id:link.business_id,kind:"approved",invoice_id:invoice.id,customer_id:link.customer_id,recipient:to,subject:mail.subject,request_id:approvalId}).select("id").single();
 if(error?.code==="23505")return;
 if(error||!log)throw Error("Order Approved email: could not record it, so nothing was sent");
 let status="unsure",provider:string|null=null;
 try{
  const res=await fetch("https://api.resend.com/emails",{method:"POST",signal:AbortSignal.timeout(12000),headers:{"Authorization":"Bearer "+key,"Content-Type":"application/json","Idempotency-Key":"garnished-email-"+log.id},body:JSON.stringify({from,to:[to],reply_to:owned.data?.email||"garnishedcatering@gmail.com",...mail})});
  status=res.ok?"sent":res.status<500?"failed":"unsure";
  if(res.ok)provider=(await res.json().catch(()=>({})) as {id?:string}).id||null;
 }catch{/* A timeout can still have been delivered, so it stays unsure. */}
 await db.from("garnished_email_log").update({status,provider_id:provider}).eq("id",log.id);
 if(status!=="sent")throw Error("Order Approved email: "+status);
}
// Both emails follow a saved approval. A failure here never undoes it.
async function sendApprovalEmails(db:any,link:any,name:string,approvalId:string){
 const failed=(e:any)=>console.error(String(e?.message||"Approval email failed"));
 const work=Promise.all([alertGarnished(db,link,name).catch(failed),thankClient(db,link,approvalId).catch(failed)]);
 const runtime=(globalThis as any).EdgeRuntime;
 if(runtime?.waitUntil)runtime.waitUntil(work);else await work;
}
Deno.serve(async (req:Request)=>{
 const origin=req.headers.get("origin")||"";
 const headers={"Access-Control-Allow-Origin":ORIGINS.has(origin)?origin:"https://garnishedcatering.com","Access-Control-Allow-Headers":"authorization,apikey,content-type","Access-Control-Allow-Methods":"POST,OPTIONS","Content-Type":"application/json","Vary":"Origin","Cache-Control":"no-store"};
 const reply=(data:unknown,status=200)=>new Response(JSON.stringify(data),{status,headers});
 if(!ORIGINS.has(origin))return reply({error:"Origin not allowed"},403);
 if(req.method==="OPTIONS")return new Response(null,{status:204,headers});
 if(req.method!=="POST")return reply({error:"Method not allowed"},405);
 const url=Deno.env.get("SUPABASE_URL")||"",service=Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")||"";
 if(!url||!service)return reply({error:"This page isn’t available right now"},503);
 let input:any;try{input=await req.json()}catch{return reply({error:"Invalid request"},400)}
 const action=String(input?.action||""),code=String(input?.code||"");
 const db=createClient(url,service,{auth:{persistSession:false,autoRefreshToken:false}});

 if(action==="approve_account"){
  const token=(req.headers.get("authorization")||"").replace(/^Bearer\s+/i,""),id=String(input.invoice_id||"");
  const {data:auth,error:authError}=await db.auth.getUser(token);
  if(authError||!auth?.user?.email)return reply({error:"Sign in again to approve"},401);
  if(!UUID.test(id)||input.accept!==true)return reply({error:"Invalid request"},400);
  if(!input.seen)return reply({error:"Refresh this page, then approve.",changed:true},409);
  // Saved as the client themselves, so the database applies the same access checks as before.
  const asClient=createClient(url,Deno.env.get("SUPABASE_ANON_KEY")||"",{auth:{persistSession:false,autoRefreshToken:false},global:{headers:{Authorization:"Bearer "+token}}});
  const done=await asClient.rpc("garnished_approve_invoice_seen",{p_invoice_id:id,p_accept:true,p_seen:String(input.seen)});
  if(done.error)return reply({error:done.error.code==="P0001"?done.error.message:"Couldn’t save your approval. Try again."},done.error.code==="P0001"?400:503);
  if(done.data?.error)return reply({error:done.data.error,changed:Boolean(done.data.changed)},409);
  if(!done.data?.approved)return reply({error:"Approval was not confirmed"},503);
  const inv=await db.from("invoices").select("business_id,customer_id").eq("id",id).maybeSingle();
  if(inv.data){
   const c=await db.from("customers").select("name").eq("id",inv.data.customer_id).eq("business_id",inv.data.business_id).maybeSingle();
   await sendApprovalEmails(db,{business_id:inv.data.business_id,customer_id:inv.data.customer_id,invoice_id:id,recipient_email:auth.user.email.toLowerCase()},String(c.data?.name||auth.user.email),String(done.data.approval_id||""));
  }else console.error("Approval emails: could not read the order");
  return reply({approved:true});
 }
 if(!UUID.test(code))return reply({error:gone},404);
 const found=await db.rpc("garnished_quote_link",{p_code:code});
 if(found.error)return reply({error:"This page isn’t available right now"},503);
 const link=found.data?.[0];
 if(!link)return reply({error:gone},404);
 const a={business_id:link.business_id,customer_id:link.customer_id};

 if(action==="view"){
  // What this page is showing, so an approval is refused if it changes before they tap.
  const seen=await db.rpc("garnished_quote_fingerprint",{p_invoice_id:link.invoice_id});
  if(seen.error)return reply({error:"Couldn’t load this. Try again."},503);
  const [c,b,inv,it,pay,msg,ap,hist]=await Promise.all([
   db.from("customers").select("name,company_name,address").eq("id",a.customer_id).eq("business_id",a.business_id).maybeSingle(),
   db.from("businesses").select("name,phone,email,client_approval_terms,pay_venmo,pay_zelle,pay_cashapp,pay_applepay,website,timezone,branding,accent_color,logo_url,cancellation_policy,invoice_footer").eq("id",a.business_id).maybeSingle(),
   db.from("invoices").select("id,invoice_number,status,document_type,issue_date,due_date,expires_on,deposit_required,tax_amount,discount_amount,event_id,fulfillment_method,delivery_address_mode,delivery_address,delivery_place_name,client_order_details,payment_terms,payment_methods,reference_number").eq("id",link.invoice_id).eq("business_id",a.business_id).maybeSingle(),
   db.from("invoice_items").select("item_category,description,quantity,unit_price").eq("business_id",a.business_id).eq("invoice_id",link.invoice_id).order("position",{ascending:true}),
   db.from("payments").select("amount,paid_at,method").eq("business_id",a.business_id).eq("invoice_id",link.invoice_id),
   db.from("garnished_client_review_messages").select("id,author_role,body,created_at").eq("business_id",a.business_id).eq("invoice_id",link.invoice_id).eq("customer_id",a.customer_id).order("created_at",{ascending:true}).limit(300),
   db.from("garnished_client_approvals").select("id,invoice_id,approved_at,approved_email,terms_snapshot").eq("business_id",a.business_id).eq("invoice_id",link.invoice_id).maybeSingle(),
   db.from("garnished_client_approval_history").select("approved_at").eq("business_id",a.business_id).eq("invoice_id",link.invoice_id).order("approved_at",{ascending:false}).limit(1)]);
  if(c.error||b.error||inv.error||it.error||pay.error||msg.error||ap.error||hist.error||!c.data||!inv.data)return reply({error:"Couldn’t load this. Try again."},503);
  const i=inv.data;
  const ev=i.event_id?await db.from("events").select("address,event_at,title,guest_count").eq("id",i.event_id).eq("business_id",a.business_id).maybeSingle():{data:null,error:null};
  if(ev.error)return reply({error:"Couldn’t load this. Try again."},503);
  return reply({seen:seen.data,accounts:[{customer:{name:c.data.name,company_name:c.data.company_name},business:b.data||{name:"Garnished Catering"},invoices:[{
   id:i.id,business_id:a.business_id,customer_id:a.customer_id,
   invoice_number:i.invoice_number,status:i.status,document_type:i.document_type||"invoice",issue_date:i.issue_date,due_date:i.due_date,expires_on:i.expires_on,deposit_required:i.deposit_required,
   approval_terms:b.data?.client_approval_terms||null,
   event_at:ev.data?.event_at||null,event_title:ev.data?.title||null,guest_count:ev.data?.guest_count||null,
   payment_terms:i.payment_terms,payment_methods:i.payment_methods,reference_number:i.reference_number,
   review_messages:msg.data||[],approval:ap.data||null,previous_approved_at:hist.data?.[0]?.approved_at||null,
   tax_amount:i.tax_amount,discount_amount:i.discount_amount,client_order_details:i.client_order_details,
   fulfillment_method:i.fulfillment_method,delivery_place_name:i.delivery_place_name,
   delivery_display_address:i.fulfillment_method==="delivery"?(i.delivery_address_mode==="custom"?i.delivery_address:ev.data?.address||c.data.address||null):null,
   items:it.data||[],payments:pay.data||[]}]}]});
 }

 if(action==="approve"){
  const digits=String(input.digits||"").replace(/\D/g,"");
  if(digits.length!==6)return reply({error:"Type the 6-digit code from your email."},400);
  const first=String(input.first_name||"").trim().slice(0,80),last=String(input.last_name||"").trim().slice(0,80);
  if(!first||!last)return reply({error:"Type your first and last name."},400);
  const done=await db.rpc("garnished_link_approve_code",{p_code:code,p_digits:digits,p_name:first+" "+last,p_seen:String(input.seen||"")});
  if(done.error)return reply({error:"Couldn’t save your approval. Try again."},503);
  if(done.data?.error)return reply({error:done.data.error,changed:Boolean(done.data.changed)},400);
  await sendApprovalEmails(db,link,first+" "+last,String(done.data?.approval_id||""));
  return reply({approved:true});
 }

 if(action==="message"){
  const body=String(input.body||"").trim();
  if(!body||body.length>2000)return reply({error:"Write a message up to 2,000 characters."},400);
  const {count,error}=await db.from("garnished_client_review_messages").select("id",{count:"exact",head:true}).eq("invoice_id",link.invoice_id).eq("author_user_id",link.id).gte("created_at",new Date(Date.now()-86400000).toISOString());
  if(error)return reply({error:"Couldn’t save your message. Try again."},503);
  if((count||0)>=10)return reply({error:"Too many messages today. Please call Garnished."},429);
  const saved=await db.from("garnished_client_review_messages").insert({business_id:a.business_id,invoice_id:link.invoice_id,customer_id:a.customer_id,author_user_id:link.id,author_role:"client",body}).select("id").single();
  if(saved.error||!saved.data)return reply({error:"Couldn’t save your message. Try again."},503);
  const work=(async()=>{
   const [inv,c]=await Promise.all([db.from("invoices").select("invoice_number,document_type").eq("id",link.invoice_id).maybeSingle(),db.from("customers").select("name").eq("id",a.customer_id).maybeSingle()]);
   if(!inv.data)throw Error("Message alert: could not read the order");
   await alertGarnishedMessage({db,fetch,key:Deno.env.get("RESEND_API_KEY"),from:Deno.env.get("GARNISHED_FROM_EMAIL"),message:{id:saved.data.id,business_id:a.business_id,invoice_id:link.invoice_id,body},invoice:inv.data,name:c.data?.name,replyTo:link.recipient_email});
  })().catch(e=>console.error(String(e?.message||"Message alert failed")));
  const runtime=(globalThis as any).EdgeRuntime;
  if(runtime?.waitUntil)runtime.waitUntil(work);else await work;
  return reply({saved:true});
 }
 return reply({error:"Invalid request"},400);
});
