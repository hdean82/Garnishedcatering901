import { createClient } from "npm:@supabase/supabase-js@2.57.0";
import { GARNISHED_EMAILS, GARNISHED_SAMPLE, garnishedEmail, garnishedEmailBlocked, garnishedEmailProblem, garnishedEmailValues, garnishedReceiptFor, loadGarnishedEmail } from "../_shared/garnished-email.js";
// Sends one email each time the owner taps Send, and test copies to the owner's own sign-in address. Nothing here runs on a schedule.
const ORIGINS=new Set(["https://garnishedcatering.com","https://www.garnishedcatering.com","https://garnishedcatering901.garnishedcatering.workers.dev"]);
const SITE="https://garnishedcatering.com",OWNER_EMAIL="garnishedcatering@gmail.com",UUID=/^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;
Deno.serve(async (req:Request)=>{
 const origin=req.headers.get("origin")||"";
 const headers={"Access-Control-Allow-Origin":ORIGINS.has(origin)?origin:SITE,"Access-Control-Allow-Headers":"authorization,apikey,content-type","Access-Control-Allow-Methods":"POST,OPTIONS","Content-Type":"application/json","Vary":"Origin","Cache-Control":"no-store"};
 const reply=(data:unknown,status=200)=>new Response(JSON.stringify(data),{status,headers});
 if(!ORIGINS.has(origin))return reply({error:"Origin not allowed"},403);
 if(req.method==="OPTIONS")return new Response(null,{status:204,headers});
 if(req.method!=="POST")return reply({error:"Method not allowed"},405);
 const url=Deno.env.get("SUPABASE_URL")||"",service=Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")||"",key=Deno.env.get("RESEND_API_KEY"),from=Deno.env.get("GARNISHED_FROM_EMAIL");
 if(!url||!service||!key||!from)return reply({error:"Email isn’t set up"},503);
 const db=createClient(url,service,{auth:{persistSession:false,autoRefreshToken:false}});
 const {data:{user},error:authError}=await db.auth.getUser((req.headers.get("authorization")||"").replace(/^Bearer\s+/i,""));
 if(authError||!user)return reply({error:"Sign in again to send email"},401);
 let input:any;try{input=await req.json()}catch{return reply({error:"Invalid request"},400)}
 const kind=String(input?.kind||""),businessId=String(input?.business_id||""),requestId=String(input?.request_id||""),test=input?.test===true;
 if(!Object.hasOwn(GARNISHED_EMAILS,kind)||!UUID.test(businessId)||!UUID.test(requestId))return reply({error:"Invalid request"},400);
 const {data:owned}=await db.from("businesses").select("id,owner_id,email").eq("id",businessId).maybeSingle();
 if(!owned||owned.owner_id!==user.id)return reply({error:"Only the owner can send these emails"},403);
 const {count,error:countError}=await db.from("garnished_email_log").select("id",{count:"exact",head:true}).eq("business_id",businessId).gte("created_at",new Date(Date.now()-86400000).toISOString());
 if(countError)return reply({error:"Couldn’t check sent emails. Nothing was sent."},503);
 if((count||0)>=100)return reply({error:"Daily email limit reached. Try again tomorrow."},429);
 const {business,template}=await loadGarnishedEmail(db,businessId,kind);
 if(!business)return reply({error:"Couldn’t load your branding. Nothing was sent."},503);
 let to="",mail:{subject:string;html:string;text:string},invoiceId:string|null=null,customerId:string|null=null,paymentId:string|null=null,newInvite="";
 if(test){
  to=String(user.email||"").toLowerCase();
  if(!to)return reply({error:"Your sign-in has no email address"},400);
  const draft=input.template?{subject:String(input.template.subject||""),message:String(input.template.message||""),button:String(input.template.button||"")}:template;
  const problem=draft?garnishedEmailProblem(kind,draft):"";
  if(problem)return reply({error:problem},400);
  mail=garnishedEmail(kind,draft,business,GARNISHED_SAMPLE,{url:SITE+"/"});mail.subject="Test: "+mail.subject;
 }else{
  if(GARNISHED_EMAILS[kind as keyof typeof GARNISHED_EMAILS].when!=="tap"||!UUID.test(String(input.invoice_id||"")))return reply({error:"Invalid request"},400);
  if(input.payment_id!==undefined&&(kind!=="receipt"||!UUID.test(String(input.payment_id))))return reply({error:"Invalid request"},400);
  const {data:invoice}=await db.from("invoices").select("id,invoice_number,document_type,status,customer_id,event_id,issue_date,due_date,expires_on,tax_amount,discount_amount,deposit_required").eq("id",input.invoice_id).eq("business_id",businessId).maybeSingle();
  if(!invoice?.customer_id)return reply({error:"Quote or invoice not found"},404);
  const [c,it,pay,ev,ap]=await Promise.all([
   db.from("customers").select("id,name,email").eq("id",invoice.customer_id).eq("business_id",businessId).maybeSingle(),
   db.from("invoice_items").select("quantity,unit_price").eq("business_id",businessId).eq("invoice_id",invoice.id),
   db.from("payments").select("id,amount,paid_at,method,created_at").eq("business_id",businessId).eq("invoice_id",invoice.id),
   invoice.event_id?db.from("events").select("title,event_at,guest_count,venue,address").eq("id",invoice.event_id).eq("business_id",businessId).maybeSingle():Promise.resolve({data:null,error:null}),
   db.from("garnished_client_approvals").select("id").eq("business_id",businessId).eq("invoice_id",invoice.id).maybeSingle()]);
  if(c.error||it.error||pay.error||ev.error||ap.error)return reply({error:"Couldn’t load the order. Nothing was sent."},503);
  const rows={business,customer:c.data,invoice,items:it.data,payments:pay.data,event:ev.data,approval:ap.data};
  if(kind==="approve_again"){
   const past=await db.from("garnished_client_approval_history").select("id").eq("business_id",businessId).eq("invoice_id",invoice.id).limit(1);
   if(past.error)return reply({error:"Couldn’t load the order. Nothing was sent."},503);
   Object.assign(rows,{previous:past.data?.[0]});
  }
  const blocked=garnishedEmailBlocked(kind,rows);
  if(blocked)return reply({error:blocked},400);
  // A receipt is always for one payment on this order: the chosen one, or the latest.
  const receipt=kind==="receipt"?garnishedReceiptFor(invoice,pay.data,input.payment_id):undefined;
  if(kind==="receipt"&&!receipt)return reply({error:"Payment not found"},404);
  paymentId=receipt?.payment.id||null;
  to=String(c.data!.email).trim().toLowerCase();
  if(!/^[^\s@,;<>]+@[^\s@,;<>]+\.[^\s@,;<>]+$/.test(to))return reply({error:"Check the customer’s email address"},400);
  if(String(input.recipient||"").trim().toLowerCase()!==to)return reply({error:"The customer’s email changed. Refresh and try again."},409);
  invoiceId=invoice.id;customerId=invoice.customer_id;
  let same=db.from("garnished_email_log").select("id").eq("invoice_id",invoiceId).eq("kind",kind).eq("test",false);
  if(paymentId)same=same.eq("payment_id",paymentId);
  const {data:recent,error:recentError}=await same.in("status",["sending","sent","unsure"]).gte("created_at",new Date(Date.now()-120000).toISOString()).limit(1);
  if(recentError)return reply({error:"Couldn’t check sent emails. Nothing was sent."},503);
  if(recent?.length)return reply({error:"This email was just sent"},409);
  // A client without an account yet gets a private invitation link; anyone else goes to their sign-in.
  let link=SITE+"/?client=1&show=invoices",note:string|undefined;
  const {data:access,error:accessError}=await db.from("garnished_client_access").select("id").eq("business_id",businessId).eq("customer_id",customerId).limit(1);
  if(accessError)return reply({error:"Couldn’t check client access. Nothing was sent."},503);
  if(!access?.length&&template?.button!==""&&(template||GARNISHED_EMAILS[kind as keyof typeof GARNISHED_EMAILS].button)){
   let {data:invite}=await db.from("garnished_client_invites").select("id,code,expires_at").eq("business_id",businessId).eq("customer_id",customerId).eq("recipient_email",to).is("claimed_at",null).gt("expires_at",new Date(Date.now()+86400000).toISOString()).order("expires_at",{ascending:false}).limit(1).maybeSingle();
   if(!invite){
    const made=await db.from("garnished_client_invites").insert({business_id:businessId,customer_id:customerId,recipient_email:to,created_by:user.id,delivery_method:"resend"}).select("id,code,expires_at").single();
    if(made.error||!made.data)return reply({error:"Couldn’t create the client’s private link. Nothing was sent."},503);
    invite=made.data;newInvite=invite.id;
   }
   link+="&invite="+encodeURIComponent(invite.code);
   note="This private link is just for you. It works until "+new Date(invite.expires_at).toLocaleDateString("en-US",{month:"long",day:"numeric",timeZone:business.timezone||"America/Chicago"})+".";
  }
  mail=garnishedEmail(kind,template,business,garnishedEmailValues({...rows,receipt}),{url:link,note});
 }
 const undoInvite=async()=>{if(newInvite)await db.from("garnished_client_invites").delete().eq("id",newInvite).is("claimed_at",null)};
 // The unique request id means one tap can never send twice.
 const {data:log,error:logError}=await db.from("garnished_email_log").insert({business_id:businessId,kind,invoice_id:invoiceId,customer_id:customerId,payment_id:paymentId,recipient:to,subject:mail.subject,test,sent_by:user.id,request_id:requestId}).select("id").single();
 if(logError||!log){await undoInvite();return reply({error:logError?.code==="23505"?"This email was just sent":"Couldn’t record the email. Nothing was sent."},logError?.code==="23505"?409:503)}
 let status="unsure",provider:string|null=null;
 try{
  const res=await fetch("https://api.resend.com/emails",{method:"POST",signal:AbortSignal.timeout(12000),headers:{"Authorization":"Bearer "+key,"Content-Type":"application/json","Idempotency-Key":"garnished-email-"+log.id},body:JSON.stringify({from,to:[to],reply_to:owned.email||OWNER_EMAIL,...mail})});
  status=res.ok?"sent":res.status<500?"failed":"unsure";
  if(res.ok)provider=(await res.json().catch(()=>({})) as {id?:string}).id||null;
 }catch{/* A timeout can still have been delivered, so it stays unsure. */}
 await db.from("garnished_email_log").update({status,provider_id:provider}).eq("id",log.id);
 if(status==="sent")return reply({sent:true,recipient:to});
 if(status==="failed")await undoInvite();
 return reply({error:status==="failed"?"The email wasn’t accepted. Nothing was sent.":"We couldn’t confirm it was sent. Ask the customer before trying again."},502);
});
