import { createClient } from "npm:@supabase/supabase-js@2.57.0";
import { alertGarnishedMessage, garnishedContact, garnishedEmail, garnishedEmailValues, garnishedTestEmail, loadGarnishedEmail } from "../_shared/garnished-email.js";
// Emails the other side about one saved message. The caller must be the person who just wrote it, and each message is emailed once.
const ORIGINS=new Set(["https://garnishedcatering.com","https://www.garnishedcatering.com","https://garnishedcatering901.garnishedcatering.workers.dev"]);
const SITE="https://garnishedcatering.com",UUID=/^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;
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
 if(!UUID.test(String(input?.message_id||"")))return reply({error:"Invalid request"},400);
 const {data:message}=await db.from("garnished_client_review_messages").select("id,business_id,invoice_id,customer_id,author_user_id,author_role,body,created_at").eq("id",input.message_id).maybeSingle();
 if(!message||message.author_user_id!==user.id)return reply({error:"Message not found"},404);
 // Only a message written just now. An old one can't be emailed again later.
 if(Date.parse(message.created_at)<Date.now()-600000)return reply({error:"That message is too old to email"},400);
 const biz=message.business_id,day=new Date(Date.now()-86400000).toISOString();
 const [inv,c]=await Promise.all([
  db.from("invoices").select("id,invoice_number,document_type,status,event_id").eq("id",message.invoice_id).eq("business_id",biz).maybeSingle(),
  db.from("customers").select("id,name,email").eq("id",message.customer_id).eq("business_id",biz).maybeSingle()]);
 if(inv.error||c.error||!inv.data||!c.data)return reply({error:"Couldn’t load the order. Nothing was sent."},503);

 if(message.author_role==="client"){
  // Every message is saved, but one person's messages send at most 10 alerts a day.
  const {count,error}=await db.from("garnished_client_review_messages").select("id",{count:"exact",head:true}).eq("business_id",biz).eq("author_user_id",user.id).eq("author_role","client").gte("created_at",day);
  if(error)return reply({error:"Nothing was sent"},503);
  if((count||0)>10)return reply({sent:false});
  try{await alertGarnishedMessage({db,fetch,key,from,message,invoice:inv.data,name:c.data.name,replyTo:user.email})}
  catch(e){console.error(String((e as Error)?.message||"Message alert failed"));return reply({error:"Email wasn’t accepted"},502)}
  return reply({sent:true});
 }

 // A team reply. The database only lets an owner or manager save one.
 if(!["sent","partial","paid","overdue"].includes(inv.data.status))return reply({sent:false,reason:"This order isn’t shared yet"});
 const to=String(c.data.email||"").trim().toLowerCase();
 if(!/^[^\s@,;<>]+@[^\s@,;<>]+\.[^\s@,;<>]+$/.test(to))return reply({sent:false,reason:"No email on file"});
 if(garnishedTestEmail(to))return reply({sent:false,reason:"That’s a test address"});
 const {count,error:countError}=await db.from("garnished_email_log").select("id",{count:"exact",head:true}).eq("business_id",biz).gte("created_at",day);
 if(countError)return reply({error:"Couldn’t check sent emails. Nothing was sent."},503);
 if((count||0)>=100)return reply({error:"Daily email limit reached"},429);
 const [{business,template},owned,ap]=await Promise.all([
  loadGarnishedEmail(db,biz,"new_message"),
  db.from("businesses").select("email").eq("id",biz).maybeSingle(),
  db.from("garnished_client_approvals").select("id").eq("business_id",biz).eq("invoice_id",message.invoice_id).maybeSingle()]);
 if(!business||owned.error||ap.error)return reply({error:"Couldn’t load your branding. Nothing was sent."},503);
 const active=()=>db.from("garnished_quote_links").select("id,code,approval_code").eq("invoice_id",message.invoice_id).eq("recipient_email",to).is("revoked_at",null).maybeSingle();
 let {data:quote}=await active(),newLink="",code="";
 if(quote)await db.from("garnished_quote_links").update({last_sent_at:new Date().toISOString()}).eq("id",quote.id);
 else{
  const made=await db.from("garnished_quote_links").insert({business_id:biz,invoice_id:message.invoice_id,customer_id:message.customer_id,recipient_email:to}).select("id,code,approval_code").single();
  if(made.data)newLink=made.data.id;
  quote=made.data||(await active()).data;
  if(!quote)return reply({error:"Couldn’t create the client’s private link. Nothing was sent."},503);
  // Their first link to this order, so this is the only email with the code they need to approve it.
  if(!ap.data)code=quote.approval_code;
 }
 const undoLink=async()=>{if(newLink)await db.from("garnished_quote_links").delete().eq("id",newLink)};
 const mail=garnishedEmail("new_message",template,garnishedContact(business),{...garnishedEmailValues({business,customer:c.data,invoice:inv.data,items:[],payments:[],event:null}),Message:message.body},{url:SITE+"/?client=1&quote="+encodeURIComponent(quote.code),note:"This private link is just for you. Please don’t forward it.",code});
 // The message's own id is the request id, which the log keeps unique, so one reply can never be emailed twice.
 const {data:log,error:logError}=await db.from("garnished_email_log").insert({business_id:biz,kind:"new_message",invoice_id:message.invoice_id,customer_id:message.customer_id,recipient:to,subject:mail.subject,sent_by:user.id,request_id:message.id}).select("id").single();
 if(logError||!log){await undoLink();return reply({error:logError?.code==="23505"?"This reply was already emailed":"Couldn’t record the email. Nothing was sent."},logError?.code==="23505"?409:503)}
 let status="unsure",provider:string|null=null;
 try{
  const res=await fetch("https://api.resend.com/emails",{method:"POST",signal:AbortSignal.timeout(12000),headers:{"Authorization":"Bearer "+key,"Content-Type":"application/json","Idempotency-Key":"garnished-email-"+log.id},body:JSON.stringify({from,to:[to],reply_to:owned.data?.email||"garnishedcatering@gmail.com",...mail})});
  status=res.ok?"sent":res.status<500?"failed":"unsure";
  if(res.ok)provider=(await res.json().catch(()=>({})) as {id?:string}).id||null;
 }catch{/* A timeout can still have been delivered, so it stays unsure. */}
 await db.from("garnished_email_log").update({status,provider_id:provider}).eq("id",log.id);
 if(status==="sent")return reply({sent:true,recipient:to});
 if(status==="failed")await undoLink();
 return reply({error:status==="failed"?"The email wasn’t accepted":"We couldn’t confirm the email was sent"},502);
});
