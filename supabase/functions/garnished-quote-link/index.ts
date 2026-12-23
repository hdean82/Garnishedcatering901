import { createClient } from "npm:@supabase/supabase-js@2.57.0";
// A client's private quote link: no sign-in. The link code shows one quote or invoice; approving also needs a code emailed to the client.
const ORIGINS=new Set(["https://garnishedcatering.com","https://www.garnishedcatering.com","https://garnishedcatering901.garnishedcatering.workers.dev"]);
const UUID=/^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;
const esc=(v:unknown)=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]!));
const mask=(email:string)=>email.slice(0,1)+"•••••"+email.slice(email.indexOf("@"));
const hash=async(value:string)=>[...new Uint8Array(await crypto.subtle.digest("SHA-256",new TextEncoder().encode(value)))].map(b=>b.toString(16).padStart(2,"0")).join("");
const gone="This link no longer works. Ask Garnished for a new one.";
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
 if(!UUID.test(code))return reply({error:gone},404);
 const db=createClient(url,service,{auth:{persistSession:false,autoRefreshToken:false}});
 const found=await db.rpc("garnished_quote_link",{p_code:code});
 if(found.error)return reply({error:"This page isn’t available right now"},503);
 const link=found.data?.[0];
 if(!link)return reply({error:gone},404);
 const a={business_id:link.business_id,customer_id:link.customer_id};

 if(action==="view"){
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
  return reply({email:mask(link.recipient_email),accounts:[{customer:{name:c.data.name,company_name:c.data.company_name},business:b.data||{name:"Garnished Catering"},invoices:[{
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

 if(action==="send_code"){
  const key=Deno.env.get("RESEND_API_KEY"),from=Deno.env.get("GARNISHED_FROM_EMAIL");
  if(!key||!from)return reply({error:"Email isn’t set up. Call Garnished to approve."},503);
  // Six digits without bias.
  const pick=new Uint32Array(1);do crypto.getRandomValues(pick);while(pick[0]>=4294000000);
  const digits=String(pick[0]%1000000).padStart(6,"0");
  const made=await db.rpc("garnished_link_new_code",{p_code:code,p_hash:await hash(link.id+":"+digits)});
  if(made.error)return reply({error:"Couldn’t make a code. Try again."},503);
  if(made.data?.error)return reply({error:made.data.error},429);
  const {data:business}=await db.from("businesses").select("name").eq("id",a.business_id).maybeSingle();
  const name=business?.name||"Garnished Catering";
  let ok=false;
  try{
   const res=await fetch("https://api.resend.com/emails",{method:"POST",signal:AbortSignal.timeout(12000),headers:{"Authorization":"Bearer "+key,"Content-Type":"application/json","Idempotency-Key":"garnished-code-"+made.data.code_id},body:JSON.stringify({from,to:[made.data.email],
    subject:"Your "+name+" Approval Code",
    text:"Your approval code is "+digits+"\n\nIt works for 15 minutes. If you didn’t ask for it, ignore this email.\n\n"+name,
    html:'<div style="font:400 16px/1.55 Helvetica,Arial,sans-serif;color:#364238;padding:20px"><p>Your approval code is</p><p style="font-size:34px;font-weight:700;letter-spacing:8px;color:#233026;margin:8px 0 16px">'+digits+'</p><p>It works for 15 minutes. If you didn’t ask for it, ignore this email.</p><p>'+esc(name)+'</p></div>'})});
   ok=res.ok;
  }catch{/* Treated as not sent; the client can ask again. */}
  if(!ok){await db.from("garnished_quote_codes").delete().eq("id",made.data.code_id);return reply({error:"The code wasn’t sent. Try again."},502)}
  return reply({sent:true,email:mask(made.data.email)});
 }

 if(action==="approve"){
  const digits=String(input.digits||"").replace(/\D/g,"");
  if(digits.length!==6)return reply({error:"Type the 6-digit code from your email."},400);
  const first=String(input.first_name||"").trim().slice(0,80),last=String(input.last_name||"").trim().slice(0,80);
  if(!first||!last)return reply({error:"Type your first and last name."},400);
  const done=await db.rpc("garnished_link_approve",{p_code:code,p_hash:await hash(link.id+":"+digits),p_name:first+" "+last});
  if(done.error)return reply({error:"Couldn’t save your approval. Try again."},503);
  if(done.data?.error)return reply({error:done.data.error,changed:Boolean(done.data.changed)},400);
  return reply({approved:true});
 }

 if(action==="message"){
  const body=String(input.body||"").trim();
  if(!body||body.length>2000)return reply({error:"Write a message up to 2,000 characters."},400);
  const {count,error}=await db.from("garnished_client_review_messages").select("id",{count:"exact",head:true}).eq("invoice_id",link.invoice_id).eq("author_user_id",link.id).gte("created_at",new Date(Date.now()-86400000).toISOString());
  if(error)return reply({error:"Couldn’t save your message. Try again."},503);
  if((count||0)>=10)return reply({error:"Too many messages today. Please call Garnished."},429);
  const saved=await db.from("garnished_client_review_messages").insert({business_id:a.business_id,invoice_id:link.invoice_id,customer_id:a.customer_id,author_user_id:link.id,author_role:"client",body});
  if(saved.error)return reply({error:"Couldn’t save your message. Try again."},503);
  return reply({saved:true});
 }
 return reply({error:"Invalid request"},400);
});
