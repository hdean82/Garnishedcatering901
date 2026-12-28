import { createClient } from "npm:@supabase/supabase-js@2.57.0";
import { garnishedAlertTo, garnishedEmail, loadGarnishedEmail } from "../_shared/garnished-email.js";
const BUSINESS_ID="20ca7762-5613-4bab-a9b4-2bece2ef234e";
const ALLOWED=new Set(["https://garnishedcatering.com","https://www.garnishedcatering.com","https://garnishedcatering901.garnishedcatering.workers.dev"]);
const str=(v:unknown,max:number)=>typeof v==="string"?v.trim().slice(0,max):"";
const headers=(origin:string)=>({"Access-Control-Allow-Origin":ALLOWED.has(origin)?origin:"https://garnishedcatering.com","Access-Control-Allow-Headers":"authorization,apikey,content-type","Access-Control-Allow-Methods":"OPTIONS,POST","Content-Type":"application/json","Vary":"Origin","Cache-Control":"no-store"});
const OWNER_EMAIL="garnishedcatering@gmail.com";
const STUDIO_URL="https://garnishedcatering.com/?team=1";
const esc=(v:unknown)=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]||c));
const longDate=(d:string)=>new Date(d+"T12:00:00Z").toLocaleDateString("en-US",{weekday:"long",month:"long",day:"numeric",year:"numeric",timeZone:"UTC"});
const layout=(title:string,inner:string)=>'<div style="background:#f5f6f0;padding:24px 12px;font-family:Montserrat,Helvetica,Arial,sans-serif;color:#151712"><div style="max-width:560px;margin:auto;background:#fff;border-top:3px solid #151712;padding:28px"><p style="margin:0 0 20px;font-family:Georgia,serif;letter-spacing:2px">GARNISH.ED <span style="font-size:11px">CATERING &bull; 901</span></p><h1 style="margin:0 0 16px;font:400 24px Georgia,serif">'+title+'</h1>'+inner+'</div></div>';
const button=(url:string,label:string)=>'<p style="margin:24px 0 0"><a href="'+url+'" style="display:inline-block;background:#3e552d;color:#fff;padding:13px 22px;border-radius:3px;text-decoration:none;font-weight:600">'+label+'</a></p>';
// New Year's special. Prices live here so an order's total never comes from the browser. Keep in step with index.html.
const NEW_YEARS={items:[["Oxtail Plate",35],["Rib Slab Family Pack",65],["Boston Butt Family Pack",85],["The Big New Year’s",135]] as [string,number][],days:["2026-12-31","2027-01-01"],closes:Date.parse("2026-12-31T02:00:00Z")};
type Order={lines:string[],total:string};
// Emails are a courtesy on top of the saved request: a failure here never affects the customer's submission.
async function sendRequestEmails(db:any,record:Record<string,any>,id:string,confirmCustomer:boolean,order:Order|null=null){
 const key=Deno.env.get("RESEND_API_KEY"),from=Deno.env.get("GARNISHED_FROM_EMAIL");
 if(!key||!from){console.warn("Request emails are not configured");return}
 const when=record.event_date?longDate(record.event_date):"Date Not Set Yet";
 const rows=((order?[["Order",order.lines.join("\n")],["Total",order.total],["Pickup Day",when],["Pickup Time",record.service_time],["Name",record.contact_name],["Phone",record.phone],["Email",record.email],["People",record.guest_count],["Allergies",record.dietary_notes],["Notes",record.special_notes]]:[["Name",record.contact_name],["Email",record.email],["Phone",record.phone],["Prefers",record.preferred_contact==="phone"?"Phone":"Email"],["Organization",record.organization],["Occasion",record.event_type],["Date",when],["Serving Time",record.service_time],["Guests",record.guest_count],["Location",record.event_location],["Service",record.service_style],["Budget",record.budget_range],["Menu Ideas",record.menu_ideas],["Dietary Needs",record.dietary_notes],["Other Notes",record.special_notes]]) as [string,unknown][]).filter(([,v])=>v);
 const post=async(kind:string,body:Record<string,unknown>)=>{
  const res=await fetch("https://api.resend.com/emails",{method:"POST",signal:AbortSignal.timeout(10000),headers:{"Authorization":"Bearer "+key,"Content-Type":"application/json","Idempotency-Key":"garnished-request-"+kind+"-"+id},body:JSON.stringify({from,...body})});
  if(!res.ok)throw Error(kind+" email: provider HTTP "+res.status);
 };
 const jobs=[post("alert",{to:await garnishedAlertTo(db,BUSINESS_ID,OWNER_EMAIL),reply_to:record.email,
  subject:(order?"New Year’s Order: ":"New Quote Request: ")+record.contact_name.replace(/\s+/g," ")+", "+(order?order.total:record.event_type),
  text:(order?"New Year’s order":"New quote request")+"\n\n"+rows.map(([k,v])=>k+": "+v).join("\n")+"\n\nReply to this email to write back to the customer, or open the Studio: "+STUDIO_URL,
  html:layout(order?"New Year’s Order":"New Quote Request",'<table style="width:100%;border-collapse:collapse;font-size:15px">'+rows.map(([k,v])=>'<tr><td style="padding:8px 12px 8px 0;border-bottom:1px solid #dcdfd2;color:#5b6052;vertical-align:top;white-space:nowrap">'+k+'</td><td style="padding:8px 0;border-bottom:1px solid #dcdfd2;white-space:pre-line">'+esc(v)+'</td></tr>').join("")+'</table><p style="font-size:14px;line-height:1.6;margin:18px 0 0">Reply to this email to write back to the customer.</p>'+button(STUDIO_URL,"Open the Studio"))})];
 if(confirmCustomer){
  // Anyone can type any address into the form, so this email repeats no free text and only a plain-looking name.
  // Apostrophes (straight or curly) and initials such as J.R. are names; anything shaped like a web address is not.
  const name=/^\p{L}[\p{L}\p{M}'\u2018\u2019 .-]{0,39}$/u.test(record.first_name)&&!/\p{L}{2}\.|\.(?!$| |-|\p{L}\.)/u.test(record.first_name)?record.first_name:"";
  // An order's items, total and day are all built here, never copied from what was typed.
  jobs.push(loadGarnishedEmail(db,BUSINESS_ID,"request_received").then(({business,template})=>post("confirmation",{to:[record.email],reply_to:OWNER_EMAIL,
   ...(order?garnishedEmail("request_received",{subject:"We Got Your New Year’s Order",message:"Hi {First Name},\n\nThank you for ordering our New Year’s Special! Here’s what we have:\n\n{Message}\n\nEvery order comes with black-eyed peas, greens and rolls. Justin will contact you to confirm your order, pickup time and payment.\n\nNeed to change something? Just reply to this email or call {Phone}."},business,{"First Name":name,Message:order.lines.join("\n")+"\nTotal: "+order.total+"\nPickup: "+when},{url:"https://garnishedcatering.com/"}):   garnishedEmail("request_received",template,business,{"First Name":name,Event:record.event_type,"Event Date":when,Guests:record.guest_count},{url:"https://garnishedcatering.com/"}))})));
 }
 for(const result of await Promise.allSettled(jobs))if(result.status==="rejected")console.error(String(result.reason?.message||"email failed"));
}
Deno.serve(async req=>{
 const origin=req.headers.get("origin")||"";
 const send=(data:unknown,status=200)=>new Response(JSON.stringify(data),{status,headers:headers(origin)});
 if(!ALLOWED.has(origin))return send({error:"Origin not allowed"},403);
 if(req.method==="OPTIONS")return new Response(null,{status:204,headers:headers(origin)});
 if(req.method!=="POST")return send({error:"Method not allowed"},405);
 const len=Number(req.headers.get("content-length")||0);
 if(len>12000)return send({error:"Request too large"},413);
 let value:Record<string,unknown>;
 try{value=await req.json();if(!value||typeof value!=="object"||Array.isArray(value))throw Error()}catch{return send({error:"Invalid form data"},400)}
 if(value.website)return send({received:true}); // honeypot: do not reveal filtering
 const firstName=str(value.first_name,80),lastName=str(value.last_name,80);const name=[firstName,lastName].filter(Boolean).join(' ').slice(0,120),email=str(value.email,254).toLowerCase(),phone=str(value.phone,40);
 const type=str(value.event_type,80),date=str(value.event_date,15),flex=value.date_flexible===true;
 const count=value.guest_count?Number(value.guest_count):null;
 if(!firstName||!lastName||!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)||!type)return send({error:"First name, last name, valid email and event type are required"},400);
 if(!date&&!flex)return send({error:"Choose an event date or mark it flexible"},400);
 if(date&&flex)return send({error:"Choose a date or select that you don’t know it yet, not both"},400);
 if(date&&!/^\d{4}-\d{2}-\d{2}$/.test(date))return send({error:"Invalid date"},400);
 if(date&&(!Number.isFinite(Date.parse(date))||Date.parse(date)<Date.now()-86400000))return send({error:"Choose a current or future date"},400);
 if(!Number.isInteger(count)||count<1||count>100000)return send({error:"Guest count must be between 1 and 100,000"},400);
 const validTypes=new Set(["Wedding","Corporate event","Birthday / celebration","Holiday gathering","Graduation","Family event","Community event","Other"]);
 const validStyles=new Set(["Drop-off delivery","Pickup","Buffet setup","Plated service","Staffed catering","Not sure yet"]);
 const validBudgets=new Set(["","Under $500","$500–$1,000","$1,000–$2,500","$2,500–$5,000","$5,000+","Not sure yet"]);
 const service=str(value.service_style,80),budget=str(value.budget_range,80),location=str(value.event_location,240);
 const locationRequired=new Set(["Drop-off delivery","Buffet setup","Plated service","Staffed catering"]);
 const prefersPhone=value.preferred_contact==="phone",digits=phone.replace(/\D/g,"").length;
 if(!service)return send({error:"Choose a service option, or select Not sure yet"},400);
 if(locationRequired.has(service)&&location.length<2)return send({error:"Enter the event city or ZIP for this service"},400);
 if((prefersPhone||phone)&&(digits<10||digits>15))return send({error:"Enter a phone number with 10 to 15 digits"},400);
 if(!validTypes.has(type)||!validStyles.has(service)||!validBudgets.has(budget))return send({error:"Please choose a listed event option"},400);
 let order:Order|null=null;
 if(value.new_years_order!==undefined){
  const picked=value.new_years_order;
  if(!Array.isArray(picked)||picked.length!==NEW_YEARS.items.length||!picked.every(n=>Number.isInteger(n)&&n>=0&&n<=20)||!picked.some(n=>n>0))return send({error:"Add at least one item to your order"},400);
  if(Date.now()>=NEW_YEARS.closes)return send({error:"Online orders for this special have closed"},400);
  if(!NEW_YEARS.days.includes(date)||service!=="Pickup")return send({error:"Choose a listed pickup day"},400);
  order={lines:NEW_YEARS.items.flatMap(([n,p],i)=>picked[i]?[picked[i]+" x "+n+" ($"+p+" each)"]:[]),total:"$"+NEW_YEARS.items.reduce((sum,[,p],i)=>sum+p*picked[i],0).toLocaleString("en-US")};
 }
 const api=Deno.env.get("SUPABASE_URL"),secret=Deno.env.get("SUPABASE_SERVICE_ROLE_KEY");
 if(!api||!secret)return send({error:"Inquiry service unavailable. Please call Garnished Catering."},503);
 const client=createClient(api,secret,{auth:{persistSession:false,autoRefreshToken:false}});
 const address=req.headers.get("cf-connecting-ip")||req.headers.get("x-forwarded-for")?.split(",")[0]||"unknown";
 const raw=new TextEncoder().encode(BUSINESS_ID+":"+address+":"+new Date().toISOString().slice(0,10));
 const fingerprint=Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",raw))).map(n=>n.toString(16).padStart(2,"0")).join("");
 const cutoff=new Date(Date.now()-3600000).toISOString();
 const {count:recent,error:rateError}=await client.from("garnished_inquiries").select("id",{count:"exact",head:true}).eq("rate_fingerprint",fingerprint).gte("created_at",cutoff);
 if(rateError)return send({error:"Please try again later"},503);
 if((recent||0)>=3)return send({error:"Too many inquiries from this connection. Please call us."},429);
 const record={
  business_id:BUSINESS_ID,contact_name:name,first_name:firstName||null,last_name:lastName||null,email,phone:phone||null,
  organization:str(value.organization,120)||null,event_type:type,event_date:date||null,date_flexible:flex,
  service_time:str(value.service_time,60)||null,guest_count:count,event_location:location||null,
  service_style:service||null,menu_ideas:order?"NEW YEAR’S SPECIAL ORDER\n"+order.lines.join("\n")+"\nTotal: "+order.total+"\nSides: black-eyed peas, greens, rolls":str(value.menu_ideas,1200)||null,
  dietary_notes:str(value.dietary_notes,700)||null,budget_range:budget||null,
  special_notes:str(value.special_notes,1500)||null,
  preferred_contact:value.preferred_contact==="phone"?"phone":"email",
  rate_fingerprint:fingerprint
 };
 const {data:saved,error}=await client.from("garnished_inquiries").insert(record).select("id").single();
 if(error||!saved)return send({error:"Could not save inquiry. Please contact us by phone or email."},500);
 // One confirmation per address per day, so the form can't be used to flood someone's inbox.
 const {count:sameDay,error:sameDayError}=await client.from("garnished_inquiries").select("id",{count:"exact",head:true}).eq("email",email).gte("created_at",new Date(Date.now()-86400000).toISOString());
 const work=sendRequestEmails(client,record,saved.id,!sameDayError&&(sameDay||0)<=1,order).catch(()=>console.error("Request emails failed"));
 const runtime=(globalThis as any).EdgeRuntime;
 if(runtime?.waitUntil)runtime.waitUntil(work);else await work;
 return send({received:true});
});
