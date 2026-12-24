"""Browser regression checks against the staged build and fictional records."""
import argparse
from pathlib import Path
import traceback
from urllib.parse import parse_qs, urlparse

from playwright.sync_api import expect, sync_playwright

parser = argparse.ArgumentParser()
parser.add_argument("browser", choices=["chromium", "firefox", "webkit"])
parser.add_argument("--executable")
parser.add_argument("--width", type=int, help="check one screen width only, so widths can run side by side")
args = parser.parse_args()

fixture = """() => {
  businessId='sample-business';
  session={user:{id:'sample-owner'}};
  activeBusiness={owner_id:'sample-owner',timezone:'America/Chicago'};
  state={...emptyState(),
    customers:[{id:'customer',name:'Avery Ellis',email:'avery@example.invalid'}],
    garnished_inquiries:[{id:'request',contact_name:'Avery Ellis',event_type:'Dinner',
      created_at:'2026-11-20T18:00:00Z'}],
    events:[{id:'event', source_inquiry_id:'request', title:'Dinner', status:'confirmed',
      event_at:'2026-12-01T03:30:00Z',customer_id:'customer'}],
    invoices:[{id:'invoice',invoice_number:'1042',customer_id:'customer',event_id:'event',status:'partial',
      event_service_notes:'Private legacy service note'},
      {id:'quote',invoice_number:'1042',customer_id:'customer',document_type:'quote',status:'draft',
       notes:'Private kitchen note',tax_amount:13.13,discount_amount:5.25,
       client_order_details:'Please use the side entrance.'}],
    invoice_items:[{invoice_id:'invoice',quantity:2,unit_price:50,description:'Sample dinner'},
      {invoice_id:'quote',quantity:2,unit_price:75,description:'Sample dinner'}],
    payments:[{invoice_id:'invoice',amount:40}]
  };
  document.getElementById('app').style.display='grid';
  document.getElementById('authBox').style.display='none';
  view='invoices';render();
}"""

def check_sign_in(page, viewport):
    """Enter signs in on the team and client pages, once per try, and a wrong password keeps what was typed."""
    cors = {"access-control-allow-origin": "*", "access-control-allow-headers": "*", "access-control-allow-methods": "*"}
    tries, held = [], []
    def server(route):
        if route.request.method == "OPTIONS":
            return route.fulfill(status=200, headers=cors)
        if "/auth/v1/" not in route.request.url:
            return route.fulfill(json=[], headers=cors)
        tries.append((route.request.url, route.request.post_data_json))
        held.append(route)
    page.route("https://*.supabase.co/**", server)
    for mode in ("team", "client"):
        page.goto(f"http://127.0.0.1:8765/?{mode}=1")
        address, email, password, error = page.url, page.locator("#email"), page.locator("#password"), page.locator("#authError")
        expect(password).to_have_attribute("enterkeyhint", "go")
        # Nothing is sent until both boxes are filled in.
        email.fill("avery@example.invalid")
        email.press("Enter")
        expect(error).to_contain_text("at least 8 characters")
        assert not tries, tries
        # Show Password only shows it; it never signs in.
        password.fill("fictional-password")
        page.locator("#togglePassword").click()
        expect(password).to_have_attribute("type", "text")
        assert not tries, tries
        for box in (password, email):
            box.press("Enter")
            expect(page.locator("#login")).to_be_disabled()
            box.press("Enter")
            page.wait_for_timeout(100)
            assert len(tries) == 1 and "/auth/v1/token?grant_type=password" in tries[0][0], tries
            assert tries[0][1] == {"email": "avery@example.invalid", "password": "fictional-password"}
            held.pop().fulfill(status=400, json={"msg": "Fictional wrong password"}, headers=cors)
            expect(error).to_have_text("Fictional wrong password")
            expect(page.locator("#login")).to_be_enabled()
            expect(email).to_have_value("avery@example.invalid")
            expect(password).to_have_value("fictional-password")
            assert page.url == address, page.url
            tries.clear()
            error.evaluate("el => {el.textContent=''}")
        assert not page.evaluate("document.documentElement.scrollWidth>innerWidth"), f"{mode} sign-in scrolls sideways at {viewport['width']}px"
    # A right password opens the Studio.
    page.goto("http://127.0.0.1:8765/?team=1")
    page.locator("#email").fill("avery@example.invalid")
    page.locator("#password").fill("fictional-password")
    page.locator("#password").press("Enter")
    expect(page.locator("#login")).to_be_disabled()
    held.pop().fulfill(json={"access_token": "x", "refresh_token": "y", "user": {"id": "sample-owner"}}, headers=cors)
    expect(page.locator("#app")).to_be_visible()
    expect(page.locator("#authBox")).to_be_hidden()
    page.evaluate("localStorage.clear()")
    # A sign-in without staff access gets no staff menu, and can sign out.
    page.route("https://*.supabase.co/**", lambda route: route.fulfill(status=200, headers=cors) if route.request.method == "OPTIONS" else route.fulfill(json=[], headers=cors))
    page.evaluate("localStorage.setItem('garnished_session',JSON.stringify({access_token:'x',refresh_token:'y',user:{id:'u'}}))")
    page.goto("http://127.0.0.1:8765/?team=1")
    expect(page.locator("#content")).to_contain_text("does not currently have staff access")
    expect(page.locator(".team-mobile-bar")).to_be_hidden()
    expect(page.locator("#noAccessSignout")).to_be_visible()
    page.evaluate("localStorage.clear()")
    page.unroute("https://*.supabase.co/**")

def check_branding(page, viewport):
    """Branding, the three layouts, email wording and tapped emails, with a pretend server."""
    cors = {"access-control-allow-origin": "*", "access-control-allow-headers": "*", "access-control-allow-methods": "*"}
    calls, answers = [], []
    def server(route):
        request = route.request
        if request.method == "OPTIONS":
            return route.fulfill(status=200, headers=cors)
        body = None if "/storage/" in request.url or not request.post_data else request.post_data_json
        if request.method != "GET":  # Background refreshes only read.
            calls.append((request.method, urlparse(request.url).path, body))
        if "/functions/v1/send-garnished-email" in request.url:
            status, answer = answers.pop(0)
            return route.abort() if status is None else route.fulfill(status=status, json=answer, headers=cors)
        route.fulfill(json=[{"id": "x"}], headers=cors)
    def fits(where):
        wide = page.evaluate("""() => {const m=document.querySelector('#modal.open #modalBody');
          return document.documentElement.scrollWidth>innerWidth||Boolean(m&&m.scrollWidth>m.clientWidth)}""")
        assert not wide, f"{where} scrolls sideways at {viewport['width']}px"
    page.goto("http://127.0.0.1:8765/?team=1")
    page.evaluate(fixture)
    page.route("https://*.supabase.co/**", server)
    preview = page.locator("#brandPreview")
    # Nothing changes until branding is saved: Classic, the original green and the original closing line.
    page.evaluate("printInvoice('quote',false)")
    paper = page.locator("#invoicePrint")
    expect(paper.locator(".garnished-invoice-document footer")).to_have_text("Thank you for choosing Garnished Catering!")
    assert paper.locator(".garnished-invoice-document").get_attribute("style") is None
    expect(paper).not_to_contain_text("Cancellation Policy")
    page.evaluate("activeBusiness.cancellation_policy='Fictional <b>policy</b>.';printInvoice('quote',false)")
    expect(paper).to_contain_text("Fictional <b>policy</b>.")
    page.evaluate("view='branding';render()")
    # It must also fit in the wider backup lettering shown until the fonts load.
    backup = page.add_style_tag(content='*{font-family:"DejaVu Sans",Verdana,sans-serif!important}')
    fits("Branding in backup lettering")
    backup.evaluate("tag => tag.remove()")
    fits("Branding")
    expect(page.locator("[data-brand-pick=layout][data-value=classic]")).to_have_attribute("aria-pressed", "true")
    page.locator("[data-value=simple]").click()
    expect(preview.locator(".doc-simple")).to_contain_text("$709.40 holds your date. The rest is due Feb 13, 2027.")
    expect(page.get_by_role("switch", name="Logo")).to_be_disabled()
    page.locator("[data-value=garden]").click()
    expect(preview.locator(".doc-garden")).to_contain_text("A Quote for Maya Brooks")
    expect(preview).to_contain_text("Fictional <b>policy</b>.")
    page.get_by_role("switch", name="Cancellation Policy").uncheck()
    expect(preview).not_to_contain_text("Fictional")
    page.get_by_role("switch", name="Price of Each Item").uncheck()
    expect(preview).not_to_contain_text("$9.50")
    page.get_by_role("button", name="Plum").click()
    page.locator("#brandColor").evaluate("el => {el.value='#f0d860';el.dispatchEvent(new Event('input'))}")
    expect(page.locator("#brandContrast")).to_contain_text("dark text")
    page.get_by_role("button", name="Plum").click()
    for name in ("Quote", "Invoice", "Receipt", "Email"):
        page.locator(".brand-view-tabs").get_by_role("button", name=name, exact=True).click()
        fits(name + " preview")
    page.on("console", lambda message: message.type == "warning" and print(message.text))
    page.locator("#brandLogoFile").set_input_files("dist/assets/garnished-circle-transparent.png")
    try:
        expect(page.locator("#brandLogoReset")).to_be_visible()
    except AssertionError:
        print(page.evaluate("""async () => {const input=document.getElementById('brandLogoFile'),file=input.files[0];
          const step=await Promise.race([file?shrinkLogo(file).then(x=>'shrunk '+x.file.size,e=>'failed '+e):'no file',new Promise(d=>setTimeout(()=>d('hung'),3000))]);
          return [input.files.length,file?.type,file?.size,step,typeof input.onchange,Boolean(brandDraft?.picture),view].join(' / ')}"""))
        raise
    fits("Branding with a new logo")
    # A big photo is shrunk to a PNG under the 1 MB limit; a file that isn't a picture is refused and the logo stays.
    big = page.evaluate("""async () => {
      const c=document.createElement('canvas');c.width=3000;c.height=1500;const x=c.getContext('2d'),g=x.createLinearGradient(0,0,3000,1500);
      g.addColorStop(0,'#3e552d');g.addColorStop(1,'#f0d860');x.fillStyle=g;x.fillRect(0,0,3000,1500);
      const out=await shrinkLogo(await new Promise(done=>c.toBlob(done,'image/jpeg'))),i=new Image();i.src=out.url;await i.decode();
      return [i.naturalWidth,i.naturalHeight,out.file.type,out.file.size]}""")
    assert big[:3] == [480, 240, "image/png"] and big[3] < 1048576, big
    chosen = page.locator("#brandLogo").get_attribute("src")
    page.locator("#brandLogoFile").set_input_files({"name": "notes.txt", "mimeType": "text/plain", "buffer": b"Not a picture"})
    expect(page.locator("#toast")).to_contain_text("couldn’t be opened")
    assert page.locator("#brandLogo").get_attribute("src") == chosen
    page.locator("#brandSave").click()
    expect(page.locator("#toast")).to_have_text("Branding saved")
    upload, saved = calls[-2], calls[-1]
    assert upload[1].startswith("/storage/v1/object/garnished-branding/sample-business/logo-"), upload
    assert saved[0] == "PATCH" and saved[2]["accent_color"] == "#6a3550" and saved[2]["phone"] == "(901) 482-3096", saved
    assert (saved[2]["branding"]["layout"], saved[2]["branding"]["show"]["policy"], saved[2]["branding"]["show"]["prices"]) == ("garden", False, False)
    assert saved[2]["logo_url"].endswith(upload[1].split("/")[-1])
    page.evaluate("printInvoice('invoice',false)")
    expect(paper.locator(".doc-garden")).to_contain_text("Invoice for Avery Ellis")
    # Totals, 50% and the 7-day rule stay right on a real order.
    expect(paper.locator(".dg-pay")).to_contain_text("$60.00")
    expect(paper.locator(".dg-pay")).to_contain_text("Balance due Nov 23, 2026")
    # Email wording: unknown fill-ins are refused, tests carry the draft, Reset removes the saved row.
    page.evaluate("view='emails';render()")
    fits("Emails")
    expect(page.locator("[data-email-edit]")).to_have_count(16)
    page.locator("[data-email-edit=quote_ready]").click()
    fits("Email editor")
    page.locator("#emailSubject").fill("Hello {Frist Name}")
    page.locator("#emailSave").click()
    expect(page.locator("#toast")).to_contain_text("{Frist Name} can’t be filled in")
    page.locator("#emailSubject").fill("Hello ")
    page.locator('[data-email-field="First Name"]').click()
    expect(page.locator("#emailSubject")).to_have_value("Hello {First Name}")
    expect(page.locator("#emailPreview h1")).to_have_text("Hello Maya")
    answers.append((200, {"sent": True, "recipient": "owner@example.invalid"}))
    page.locator("#emailTest").click()
    expect(page.locator("#toast")).to_have_text("Test sent to a test address")
    assert calls[-1][2]["test"] is True and calls[-1][2]["template"]["subject"] == "Hello {First Name}" and "recipient" not in calls[-1][2]
    page.locator("#emailSave").click()
    expect(page.locator("#toast")).to_have_text("Email saved")
    expect(page.locator("#emailList .pill")).to_have_count(1)
    page.once("dialog", lambda dialog: dialog.accept())
    page.locator("[data-email-edit=quote_ready]").click()
    page.locator("#emailReset").click()
    expect(page.locator("#emailList .pill")).to_have_count(0)
    assert calls[-1][0] == "DELETE"
    # A customer email goes out only after Preview and Send, and a lost answer retries with the same id.
    page.evaluate("view='invoices';render();openInvoice('invoice')")
    page.locator("#invoiceActions").click()
    expect(page.locator("#invoiceSendPortalEmail")).to_have_text("Invite to Client Area")
    page.locator("#invoiceEmails").click()
    fits("Send an Email")
    expect(page.locator(".email-pick").filter(has_text="Deposit Received")).to_contain_text("No 50% deposit recorded yet")
    before = len(calls)
    page.get_by_role("button", name="Preview Balance Reminder").click()
    fits("Email preview")
    expect(page.locator(".email-to")).to_contain_text("avery@example.invalid")
    expect(page.locator("#emailPreview")).to_contain_text("$60.00")
    assert len(calls) == before, "Opening the preview must not send"
    answers.extend([(None, None), (200, {"sent": True, "recipient": "avery@example.invalid"})])
    page.locator("#emailSend").click()
    expect(page.locator("#toast")).to_contain_text("it won’t send twice")
    page.locator("#emailSend").click()
    expect(page.locator("#toast")).to_have_text("Sent to a test address")
    first, second = calls[-2][2], calls[-1][2]
    assert first["request_id"] == second["request_id"] and second["recipient"] == "avery@example.invalid" and "test" not in second
    expect(page.locator(".email-pick").filter(has_text="Balance Reminder")).to_contain_text("Sent")
    # Helpers can look but not change.
    page.evaluate("closeModal();activeBusiness.owner_id='someone-else';view='branding';render()")
    expect(page.locator("#brandSave")).to_have_count(0)
    expect(page.locator("[data-value=simple]")).to_be_disabled()
    page.unroute("https://*.supabase.co/**", server)

def check_money(page, viewport):
    """Tabs, reminders, Turn Into Invoice, payments, receipts, expiration and food groups, with a pretend server."""
    cors = {"access-control-allow-origin": "*", "access-control-allow-headers": "*", "access-control-allow-methods": "*"}
    calls = []
    def server(route):
        request = route.request
        if request.method == "OPTIONS":
            return route.fulfill(status=200, headers=cors)
        path = urlparse(request.url).path
        if request.method != "GET":
            calls.append((request.method, path, request.post_data_json if request.post_data else None))
        if path.endswith("/send-garnished-email"):
            return route.fulfill(json={"sent": True, "recipient": request.post_data_json["recipient"]}, headers=cors)
        if path.endswith("/rest/v1/payments") and request.method == "POST":
            return route.fulfill(json=[{**request.post_data_json, "id": "new-pay"}], headers=cors)
        route.fulfill(json=[{"id": "x"}], headers=cors)
    def fits(where):
        wide = page.evaluate("""() => {const m=document.querySelector('#modal.open #modalBody');
          return document.documentElement.scrollWidth>innerWidth||Boolean(m&&m.scrollWidth>m.clientWidth)}""")
        assert not wide, f"{where} scrolls sideways at {viewport['width']}px"
    def shot(name):
        page.screenshot(path=f"qa-artifacts/money-{name}-{args.browser}-{viewport['width']}.png")
    page.goto("http://127.0.0.1:8765/?team=1")
    page.evaluate(fixture)
    page.route("https://*.supabase.co/**", server)
    # A pretend database: saving changes the made-up records the way the real one would.
    page.evaluate("""() => {
      window.day=n=>addDays(studioToday(),n);
      const at=n=>day(n)+'T18:00:00Z',doc=(id,name,type,status,total,more={},paid=[])=>{
        state.customers.push({id:'c-'+id,name,email:id+'@example.invalid'});
        state.invoices.push({id,invoice_number:id.toUpperCase(),customer_id:'c-'+id,document_type:type,status,issue_date:day(-9),tax_amount:0,discount_amount:0,deposit_required:0,...more});
        state.invoice_items.push({id:'i-'+id,invoice_id:id,description:'Sample dinner',quantity:1,unit_price:total,position:0});
        paid.forEach((amount,n)=>state.payments.push({id:id+'-p'+n,invoice_id:id,amount,method:'Zelle',paid_at:at(-n),created_at:at(n-5)}));
      };
      Object.assign(state,{customers:[],invoices:[],invoice_items:[],payments:[],garnished_client_approvals:[{invoice_id:'q3',approved_at:at(-1)}],
        garnished_email_log:[{invoice_id:'q1',kind:'quote_reminder',test:false,status:'sent',created_at:at(-2)}],
        events:[{id:'far',title:'Reunion',event_at:at(60),guest_count:45},{id:'late',title:'Lunch',event_at:at(5)}],
        garnished_food_groups:[{id:'g1',name:'Backyard <BBQ>',items:[{name:'Pulled pork',category:'Entree'},{name:'Baked beans',category:'Side dish'}]}]});
      doc('d1','Drafty Dan','quote','draft',10);
      doc('q1','Waiting Wes','quote','sent',200,{expires_on:day(3)});
      doc('q2','Expired Eve','quote','sent',300,{expires_on:day(-1)});
      doc('q3','Approved Ann','quote','sent',1000,{event_id:'far',expires_on:day(-1)});
      doc('v1','Deposit Dee','invoice','sent',500.01,{event_id:'far'},[100]);
      doc('v2','Balance Bo','invoice','sent',400,{event_id:'late'},[150,50]);
      doc('v3','Paid Pat','invoice','sent',80,{},[80]);
      doc('v4','Marked Mo','invoice','paid',80);
      doc('v5','Void Vi','invoice','void',80);
      load=async()=>{render()};
      const realReq=req;
      req=async(path,method='GET',body)=>{
        const out=await realReq(path,method,body),id=decodeURIComponent(path).match(/[?&]id=eq\\.([^&]+)/)?.[1];
        if(path.includes('/rest/v1/invoices?')&&method==='PATCH')Object.assign(state.invoices.find(x=>x.id===id),body);
        if(path.endsWith('garnished_turn_into_invoice'))state.invoices.find(x=>x.id===body.p_invoice_id).document_type='invoice';
        if(path.endsWith('/payments')&&method==='POST')state.payments.push({...body,id:body.id||'new-pay',paid_at:body.paid_at||new Date().toISOString(),created_at:new Date().toISOString()});
        if(path.includes('/garnished_food_groups')){const list=state.garnished_food_groups;if(method==='POST')list.push({...body,id:'g2'});if(method==='PATCH')Object.assign(list.find(x=>x.id===id),body);if(method==='DELETE')state.garnished_food_groups=list.filter(x=>x.id!==id)}
        return out;
      };
      invoiceSearchState.tab='';view='invoices';render();
    }""")
    rows = page.locator(".money-row:visible")
    tab = lambda key: page.locator(f".money-tabs [data-money-tab={key}]")
    # Orders land in the right tab from approval and payments alone, whatever their old status says.
    assert page.locator(".money-tabs b").all_inner_texts() == ["1", "2", "2", "1", "2"]
    expect(tab("deposit")).to_have_attribute("aria-pressed", "true")
    expect(rows).to_have_count(2)
    expect(rows.filter(has_text="Approved Ann")).to_contain_text("$500.00")
    # Half of $500.01 is $250.01 rounded up; $100 is already in.
    expect(rows.filter(has_text="Deposit Dee")).to_contain_text("$150.01")
    expect(page.locator("#moneySum")).to_contain_text("$650.01")
    # Client Messages: the order number sits under the title, email and approval are separate, and a notice never covers the buttons.
    page.evaluate("""() => {
      state.customers.find(x=>x.id==='c-q1').email='wes@garnishedcatering.com';
      state.garnished_client_review_messages=[{id:'m1',invoice_id:'q1',customer_id:'c-q1',author_role:'client',body:'Rolls?',created_at:day(-1)+'T18:00:00Z'}];
      window.realEmail=emailSavedMessage;emailSavedMessage=async id=>{state.garnished_client_review_messages.push({id,invoice_id:'q1',customer_id:'c-q1',author_role:'team',body:'Yes',created_at:new Date().toISOString()});state.garnished_email_log=[{invoice_id:'q1',request_id:id,kind:'new_message',test:false,status:'sent',created_at:new Date().toISOString()},...state.garnished_email_log];return {sent:true,recipient:'wes@garnishedcatering.com'}};
      window.keepLog=state.garnished_email_log;openTeamReview('q1');
    }""")
    expect(page.locator("#modalTitle small")).to_have_text("Waiting Wes · Quote Q1")
    expect(page.locator(".message-facts")).to_contain_text("Waiting for Your Reply")
    expect(page.locator(".message-facts")).to_contain_text("Not Approved Yet")
    page.locator("#teamReviewMessage").fill("Yes")
    page.get_by_role("button", name="Send Reply").click()
    expect(page.locator("#replyNotice")).to_have_text("Reply emailed to Waiting Wes")
    expect(page.locator(".message-facts")).to_contain_text("Last Reply Emailed")
    assert page.evaluate("""() => {const n=document.getElementById('replyNotice').getBoundingClientRect();
      return [...document.querySelectorAll('#teamReviewReply button')].every(b=>{const r=b.getBoundingClientRect();return r.top>=n.bottom||r.bottom<=n.top})}"""), "The notice covers a button"
    fits("Client Messages"); shot("messages")
    expect(page.locator("#replyNotice")).to_be_hidden(timeout=8000)
    page.evaluate("state.customers.find(x=>x.id==='c-q1').email='q1@example.invalid';openTeamReview('q1')")
    expect(page.locator("#modalBody")).to_contain_text("This customer has a test address.")
    expect(page.locator("#modalBody")).not_to_contain_text("example.invalid")
    expect(page.get_by_role("button", name="Save Reply")).to_be_visible()
    page.evaluate("emailSavedMessage=window.realEmail;state.garnished_client_review_messages=[];state.garnished_email_log=window.keepLog;closeModal()")
    # A draft is shared and emailed in one step, after a look at the email.
    page.evaluate("window.keep=[state.invoices.find(x=>x.id==='d1'),state.garnished_email_log].map(x=>structuredClone(x));openInvoice('d1')")
    before = len(calls)
    expect(page.locator("#shareAndEmail")).to_have_text("Share & Email Quote")
    page.evaluate("state.customers.find(x=>x.id==='c-d1').email=''")
    page.locator("#shareAndEmail").click()
    expect(page.locator("#toast")).to_contain_text("Add the customer’s email first")
    page.evaluate("state.customers.find(x=>x.id==='c-d1').email='d1@example.invalid'")
    page.locator("#shareAndEmail").click()
    expect(page.locator("#emailSend")).to_have_text("Share & Send")
    fits("Share and email"); shot("share")
    assert len(calls) == before, "Looking at the email must not share or send"
    page.locator("#emailSend").click()
    expect(page.locator("#toast")).to_have_text("Shared and sent to a test address")
    patch, mail = calls[-2:]
    assert patch[0] == "PATCH" and patch[2] == {"status": "sent"} and mail[2]["kind"] == "quote_ready", calls[-2:]
    expect(page.locator("#invoiceRemind")).to_have_text("Send Reminder")
    # Shared but never emailed: the next button is the first email, not a reminder.
    page.evaluate("state.garnished_email_log=[];openInvoice('d1')")
    expect(page.locator(".invoice-command-bar #invoiceRemind")).to_have_text("Email Quote")
    page.evaluate("closeModal();Object.assign(state.invoices.find(x=>x.id==='d1'),window.keep[0]);state.garnished_email_log=window.keep[1];render()")
    # Tab labels stay inside their boxes.
    assert page.evaluate("[...document.querySelectorAll('.money-tabs button')].every(b=>b.scrollWidth<=b.clientWidth+1)")
    fits("Deposit Due"); shot("deposit")
    tab("waiting").click()
    expect(rows).to_have_count(2)
    # The tab just tapped stays readable while the finger or pointer is still on it.
    expect(tab("waiting")).to_have_css("background-color", "rgb(79, 103, 73)")
    expect(rows.first).to_contain_text("Expired")
    expect(rows.first.locator("[data-money-act]")).to_have_text("Extend")
    expect(rows.last).to_contain_text("Expires in 3 days · Reminded")
    fits("Waiting"); shot("waiting")
    tab("balance").click()
    expect(rows).to_contain_text(["2 days late"])
    expect(rows).to_contain_text(["$200.00 paid"])
    fits("Balance Due")
    tab("paid").click()
    expect(rows).to_have_count(2)
    page.locator("#invoiceSearch").fill("void vi")
    expect(rows).to_have_count(1)
    expect(rows.locator(".pill")).to_be_visible()
    page.locator("#invoiceSearch").fill("nobody")
    expect(page.locator("#invoiceSearchEmpty")).to_be_visible()
    # Each tab offers its own reminder. Looking never sends; Send does, once, to the customer on the order.
    for key, name, subject in (("waiting", "Waiting Wes", "Your Quote Is Still Waiting"), ("deposit", "Deposit Dee", "Hold Your Date with a 50% Deposit"),
                               ("balance", "Balance Bo", "A Reminder About Your Balance")):
        tab(key).click()
        before = len(calls)
        rows.filter(has_text=name).get_by_role("button", name="Send reminder").click()
        expect(page.locator(".email-to")).to_contain_text(subject)
        fits(name + " reminder")
        assert len(calls) == before, "Opening a reminder must not send"
        page.locator("#emailBack").click()
        expect(page.locator("#modal")).not_to_have_class("open")
    tab("deposit").click()
    rows.filter(has_text="Deposit Dee").get_by_role("button", name="Send reminder").click()
    expect(page.locator("#emailPreview")).to_contain_text("$150.01")
    shot("reminder")
    page.locator("#emailSend").click()
    expect(page.locator("#toast")).to_have_text("Sent to a test address")
    assert calls[-1][2]["kind"] == "deposit_reminder" and calls[-1][2]["invoice_id"] == "v1" and "payment_id" not in calls[-1][2]
    expect(rows.filter(has_text="Deposit Dee")).to_contain_text("Reminded")
    # An expired quote is extended without emailing anyone.
    tab("waiting").click()
    page.locator("[data-money-act=extend]").click()
    expect(page.locator("[data-expire='14']")).to_have_attribute("aria-pressed", "true")
    page.locator("[data-expire='30']").click()
    fits("Extend Quote")
    page.locator("#extendSave").click()
    expect(page.locator("#toast")).to_contain_text("No email was sent")
    assert calls[-1][0] == "PATCH" and calls[-1][2] == {"expires_on": page.evaluate("day(30)")}, calls[-1]
    expect(page.locator("[data-money-act=extend]")).to_have_count(0)
    # An approved quote leads with Turn Into Invoice, which explains itself first.
    tab("deposit").click()
    rows.filter(has_text="Approved Ann").locator(".doc-title strong").click(force=True)
    expect(page.locator(".invoice-command-bar .btn").first).to_have_text("Turn Into Invoice")
    expect(page.locator("#modalBody")).to_contain_text("$500.00 more holds the date.")
    fits("Approved quote"); shot("quote")
    before = len(calls)
    page.locator("#turnInvoice").click()
    expect(page.locator("#modalBody")).to_contain_text("Quote Q3 for Approved Ann becomes Invoice Q3.")
    expect(page.locator("#modalBody .notice")).to_have_count(0)
    fits("Turn Into Invoice"); shot("turn")
    page.locator("#turnCancel").click()
    assert len(calls) == before, "Cancel must not change anything"
    page.locator("#turnInvoice").click()
    page.locator("#turnConfirm").click()
    expect(page.locator("#modalTitle")).to_have_text("Invoice Q3")
    assert calls[-1][1].endswith("/rpc/garnished_turn_into_invoice") and calls[-1][2] == {"p_invoice_id": "q3"}
    expect(page.locator("#turnInvoice")).to_have_count(0)
    # Turning an unapproved quote is allowed, with a warning.
    page.evaluate("openInvoice('q1')")
    page.locator("#invoiceActions").click()
    page.locator("#turnInvoice").click()
    expect(page.locator("#modalBody .notice")).to_contain_text("hasn’t approved")
    # Recording a payment offers only the four ways to pay, then a receipt for that payment.
    page.evaluate("openInvoice('q3')")
    page.locator("#addPayment").click()
    assert page.locator("#f_method_choice option").all_inner_texts() == ["Venmo", "Zelle", "Cash App", "Apple Pay"]
    fits("Record Payment")
    page.locator("#f_paid_on").fill(page.evaluate("day(1)"))
    page.locator("#f_amount").fill("500")
    page.locator("#paymentForm").evaluate("form => {form.noValidate=true}")
    page.locator("#savePayment").click()
    expect(page.locator("#toast")).to_have_text("Check the date received")
    page.locator("#f_paid_on").fill(page.evaluate("day(-1)"))
    page.locator("#f_method_choice").select_option("Apple Pay")
    page.locator("#savePayment").click()
    expect(page.locator(".money-done")).to_contain_text("$500.00 from Approved Ann")
    expect(page.locator(".money-done")).to_contain_text("Date is now held")
    saved = calls[-1][2]
    assert (saved["amount"], saved["method"], saved["invoice_id"]) == (500, "Apple Pay", "q3") and saved["paid_at"].startswith(page.evaluate("day(-1)")), saved
    fits("Payment Recorded"); shot("payment")
    page.locator("#receiptView").click()
    expect(page.locator("#modalTitle")).to_have_text("Receipt Q3-1")
    fits("Receipt"); shot("receipt")
    page.evaluate("() => { window.printCalls=0; window.print=()=>{ window.printCalls++ }; }")
    page.locator("#receiptView").click()
    assert page.evaluate("window.printCalls") == 1
    expect(page.locator("#invoicePrint .doc-receipt")).to_contain_text("Apple Pay")
    page.locator("#receiptEmail").click()
    expect(page.locator("#emailPreview")).to_contain_text("Q3-1")
    page.locator("#emailSend").click()
    expect(page.locator("#modalTitle")).to_have_text("Receipt Q3-1")
    assert calls[-1][2]["kind"] == "receipt" and calls[-1][2]["payment_id"] == saved["id"], calls[-1]
    page.locator("#receiptBack").click()
    expect(page.locator(".payment-row")).to_contain_text("Receipt emailed")
    # An earlier receipt keeps its own number and totals after later payments.
    page.evaluate("openReceipt('v2','v2-p0')")
    expect(page.locator("#modalTitle")).to_have_text("Receipt V2-1")
    expect(page.locator("#modalBody .doc-receipt")).to_contain_text("$250.00")
    # Food groups hold foods only, and every price is typed for the event.
    page.evaluate("closeModal();view='catalog';render()")
    fits("Food & Prices"); shot("groups")
    page.get_by_role("button", name="+ New Group").click()
    page.locator("#groupName").fill("Taco Bar")
    page.locator("[data-group-name]").first.fill("Chicken")
    fits("New Food Group")
    page.locator("#groupSave").click()
    expect(page.locator(".group-card")).to_have_count(2)
    assert calls[-1][2] == {"business_id": "sample-business", "name": "Taco Bar", "items": [{"name": "Chicken", "category": "Entree"}]}, calls[-1]
    page.get_by_role("button", name="Edit Taco Bar").click()
    page.once("dialog", lambda dialog: dialog.accept())
    page.locator("#groupDelete").click()
    expect(page.locator(".group-card")).to_have_count(1)
    page.evaluate("newRecord('invoices')")
    page.locator("#f_customer_id").select_option("c-q1")
    page.locator("#f_event_id").select_option("far")
    page.locator("#invoiceStepNext").click()
    page.locator("#openFoodGroups").click()
    expect(page.locator("#foodGroupPicker")).to_contain_text("Backyard <BBQ>")
    fits("Choose a group")
    page.locator("#invoiceStepNext").click()
    expect(page.locator("#toast")).to_contain_text("Add the food group first")
    page.locator("[data-group-pick]").click()
    expect(page.locator("#groupGuests")).to_have_value("45")
    expect(page.locator("#groupPrice")).to_have_value("")
    page.locator("#groupUse").click()
    expect(page.locator("#toast")).to_contain_text("Type 0 if it’s included")
    fits("One price"); shot("one-price")
    page.locator("#groupPrice").fill("18")
    page.locator("#groupUse").click()
    expect(page.locator(".invoice-entry-row")).to_have_count(1)
    expect(page.locator(".inv-description")).to_have_value("Backyard <BBQ>: Pulled pork, Baked beans")
    expect(page.locator("#invoiceEstimate")).to_have_text("Estimated Total: $810.00")
    page.locator("#openFoodGroups").click()
    page.locator("[data-group-pick]").click()
    page.locator("[data-group-way=each]").click()
    expect(page.locator("#groupNote")).to_contain_text("2 foods still need a price")
    page.locator("[data-group-price]").first.fill("75")
    expect(page.locator("#groupNote")).to_contain_text("1 food still needs a price")
    fits("Price each food"); shot("price-each")
    page.locator("[data-group-price]").last.fill("0")
    page.locator("#groupUse").click()
    expect(page.locator(".invoice-entry-row")).to_have_count(3)
    expect(page.locator("#invoiceEstimate")).to_have_text("Estimated Total: $885.00")
    # New quotes start good for 14 days; None removes the limit and invoices never have one.
    page.locator("#invoiceStepNext").click()
    expect(page.locator("#f_expires_on")).to_have_value(page.evaluate("day(14)"))
    fits("Expiration"); shot("expires")
    page.locator("#invoiceExpires [data-expire='0']").click()
    expect(page.locator("#f_expires_on")).to_have_value("")
    page.locator("#invoiceExpires [data-expire='7']").click()
    page.evaluate("document.getElementById('f_document_type').value='invoice';document.getElementById('f_document_type').dispatchEvent(new Event('change'))")
    expect(page.locator("#invoiceExpires")).to_be_hidden()
    page.evaluate("document.getElementById('f_document_type').value='quote';document.getElementById('f_document_type').dispatchEvent(new Event('change'))")
    page.locator("#saveRecordButton").click()
    expect(page.locator("#toast")).to_have_text("Quote saved")
    saved = next(c for c in reversed(calls) if c[1].endswith("create_garnished_invoice_with_items"))[2]
    assert saved["p_invoice"]["expires_on"] == page.evaluate("day(7)") and [x["unit_price"] for x in saved["p_items"]] == [18, 75, 0], saved
    # The expiration date prints on all three layouts, for quotes only.
    for layout in ("classic", "garden", "simple"):
        page.evaluate("l => {activeBusiness.branding={layout:l,show:{}};printInvoice('q1',false)}", layout)
        expect(page.locator("#invoicePrint")).to_contain_text("Good through", ignore_case=True)
        page.evaluate("printInvoice('v1',false)")
        expect(page.locator("#invoicePrint")).not_to_contain_text("Good through", ignore_case=True)
    page.evaluate("activeBusiness.branding=null")
    # Managers who aren't the owner can't email; team members without that role can't edit groups.
    page.evaluate("closeModal();activeBusiness.owner_id='someone-else';view='invoices';invoiceSearchState.tab='balance';render()")
    expect(page.locator("[data-money-act=remind]")).to_have_count(0)
    page.evaluate("view='catalog';render()")
    expect(page.locator("[data-group-edit]")).to_have_count(0)
    # A client sees that a quote expired and can write, but not approve. An approved one never expires.
    page.goto("http://127.0.0.1:8765/?client=1")
    page.evaluate("""() => {
      document.getElementById('app').style.display='grid';document.getElementById('authBox').style.display='none';
      const q=(id,more)=>({id,invoice_number:id,document_type:'quote',status:'sent',approval_terms:'Terms',expires_on:'2020-01-01',items:[{description:'Dinner',quantity:1,unit_price:10}],...more});
      clientPortalAccounts=[{business:{name:'Garnished Catering',timezone:'America/Chicago'},customer:{name:'Avery Ellis'},
        invoices:[q('old'),q('yes',{approval:{approved_at:'2019-12-30T18:00:00Z',terms_snapshot:'x'}}),q('open',{expires_on:'2099-01-01'})]}];
      renderClientPortal();document.querySelectorAll('.client-invoice').forEach(x=>{x.open=true});
    }""")
    old, yes, still = (page.locator(f"[data-client-document={x}]") for x in ("old", "yes", "open"))
    expect(old).to_contain_text("This quote has expired.")
    expect(old.locator("textarea")).to_be_visible()
    expect(old.locator("[data-client-approve]")).to_have_count(0)
    expect(yes).not_to_contain_text("expired")
    expect(still.locator("[data-client-approve]")).to_have_count(1)
    expect(still).to_contain_text("To be confirmed")
    fits("Expired quote in the client area"); shot("client")
    # The client sees the event date and guests, and an invoice past its date says so.
    page.evaluate("""() => {
      const v=(id,more)=>({id,invoice_number:id,document_type:'invoice',status:'partial',issue_date:'2020-01-01',event_at:'2099-02-21T00:00:00Z',guest_count:45,approval:{approved_at:'2019-12-30T18:00:00Z',terms_snapshot:'x'},items:[{description:'Dinner',quantity:1,unit_price:10}],payments:[{amount:5}],...more});
      clientPortalAccounts[0].invoices=[v('fine'),v('late',{event_at:'2020-02-21T00:00:00Z'}),v('later',{event_at:'2020-02-21T00:00:00Z',due_date:'2099-01-01'}),v('settled',{event_at:'2020-02-21T00:00:00Z',payments:[{amount:10}]})];
      renderClientPortal();document.querySelectorAll('.client-invoice').forEach(x=>{x.open=true});
    }""")
    fine, late, later, settled = (page.locator(f"[data-client-document={x}]") for x in ("fine", "late", "later", "settled"))
    expect(fine).to_contain_text("Fri, Feb 20, 2099 · 6:00 PM")
    expect(fine.locator(".client-facts")).to_contain_text("45")
    expect(late).to_contain_text("Payment Overdue")
    expect(late).to_contain_text("This was due Feb 13, 2020.")
    for card in (fine, later, settled):
        expect(card).not_to_contain_text("Overdue")
    fits("Late invoice in the client area")
    page.unroute("https://*.supabase.co/**", server)

def check_fixes(page, viewport):
    """Unsent client messages, expired sign-ins and links, half cents and a payment that gets no answer."""
    cors = {"access-control-allow-origin": "*", "access-control-allow-headers": "*", "access-control-allow-methods": "*"}
    mode, posted = {"pay": "silent"}, []
    def server(route):
        request = route.request
        if request.method == "OPTIONS":
            return route.fulfill(status=200, headers=cors)
        path = urlparse(request.url).path
        if "/auth/v1/token" in path:
            return route.fulfill(status=400, json={"error": "invalid_grant"}, headers=cors)
        if path.endswith("/rest/v1/payments") and request.method == "POST":
            posted.append(request.post_data_json)
            if mode["pay"] == "silent":
                return route.abort()
            return route.fulfill(status=409, json={"message": "duplicate key value violates unique constraint"}, headers=cors)
        if "/auth/v1/user" in path:
            return route.fulfill(status=401, json={}, headers=cors)
        route.fulfill(status=401, json={"message": "JWT expired"}, headers=cors)
    page.route("https://*.supabase.co/**", server)
    # A used or expired email link says so.
    for query in ("?client=1", "?team=1"):
        page.goto("about:blank")
        page.goto(f"http://127.0.0.1:8765/{query}#error=access_denied&error_code=otp_expired&error_description=Email+link+is+invalid")
        expect(page.locator("#authError")).to_contain_text("expired or was already used")
        assert "#" not in page.url, page.url
    page.goto("about:blank")
    page.goto("http://127.0.0.1:8765/#error=access_denied&error_code=otp_expired")
    expect(page.locator("#authError")).to_contain_text("expired or was already used")
    page.goto("about:blank")
    page.goto("http://127.0.0.1:8765/?team=1#access_token=old&type=recovery")
    expect(page.locator("#authError")).to_contain_text("expired or was already used")
    # A typed message stays through Refresh, Approve and switching tabs.
    page.goto("http://127.0.0.1:8765/?client=1")
    page.evaluate("""() => {
      document.getElementById('app').style.display='grid';document.getElementById('authBox').style.display='none';
      session={access_token:'t',refresh_token:'r',user:{id:'u'}};
      clientPortalAccounts=[{business:{name:'Garnished Catering',timezone:'America/Chicago'},customer:{name:'Avery Ellis'},
        invoices:[{id:'open',invoice_number:'7',document_type:'quote',status:'sent',approval_terms:'Terms',expires_on:'2099-01-01',items:[{description:'Dinner',quantity:1,unit_price:100.01}]}]}];
      renderClientPortal();
    }""")
    card = page.locator("[data-client-document=open]")
    card.locator(".garnished-client-message summary").click()
    card.locator("textarea").fill("Could we add rolls?")
    page.evaluate("renderClientPortal()")
    expect(card.locator("textarea")).to_be_visible()
    expect(card.locator("textarea")).to_have_value("Could we add rolls?")
    # A short client page starts right under the header.
    top = page.evaluate("""() => {const keep=clientPortalAccounts;clientPortalAccounts=[];renderClientPortal();
      const y=document.querySelector('#app>main').getBoundingClientRect().top-document.getElementById('app').getBoundingClientRect().top;
      clientPortalAccounts=keep;renderClientPortal();return y}""")
    assert top < 2, top
    # A changed quote asks the client to approve again.
    page.evaluate("""() => {const q=clientPortalAccounts[0].invoices[0];q.previous_approved_at='2026-12-01T18:00:00Z';clientOpenCards.set('open',true);renderClientPortal()}""")
    expect(card).to_contain_text("Please Approve Again")
    expect(card).to_contain_text("food or price changed")
    expect(card.locator("[data-client-approve]")).to_be_visible()
    card.screenshot(path=f"qa-artifacts/reapprove-client-{args.browser}-{viewport['width']}.png")
    # A sign-in that can't be renewed says so, and the message is still there afterward.
    page.evaluate("loadClientPortal()")
    expect(page.locator("#authError")).to_contain_text("Your sign-in expired")
    assert page.evaluate("clientDrafts.get('open')") == "Could we add rolls?"
    page.screenshot(path=f"qa-artifacts/fix-expired-{args.browser}-{viewport['width']}.png")
    # The team sees that a changed quote is waiting for a new approval.
    page.goto("http://127.0.0.1:8765/?team=1")
    page.evaluate(fixture)
    page.evaluate("""() => {
      Object.assign(state,{customers:[{id:'c',name:'Avery Ellis'}],invoices:[{id:'r',invoice_number:'7',customer_id:'c',document_type:'quote',status:'sent',issue_date:studioToday(),tax_amount:0,discount_amount:0,deposit_required:0}],
        invoice_items:[{id:'i',invoice_id:'r',description:'Dinner',quantity:1,unit_price:120}],payments:[],garnished_client_approvals:[],
        garnished_client_approval_history:[{invoice_id:'r',approved_at:'2026-12-01T18:00:00Z',invoice_snapshot:{items:[{description:'Dinner',quantity:1,unit_price:100}]}}]});
      view='invoices';invoiceSearchState.tab='';render();
    }""")
    expect(page.locator(".money-row:visible")).to_contain_text("Approve Again")
    page.screenshot(path=f"qa-artifacts/reapprove-list-{args.browser}-{viewport['width']}.png")
    page.evaluate("openInvoice('r')")
    expect(page.locator("#modalBody")).to_contain_text("Waiting for a new approval")
    expect(page.locator("#modalBody")).to_contain_text("Approved total was $100.00, now $120.00")
    page.screenshot(path=f"qa-artifacts/reapprove-team-{args.browser}-{viewport['width']}.png")
    # Editing food warns about approving again only while there is an approval.
    for approved in (False, True):
        page.evaluate("""approved => {state.invoices[0].status='sent';
          state.garnished_client_approvals=approved?[{invoice_id:'r',approved_at:'2026-12-01T18:00:00Z'}]:[];openInvoice('r')}""", approved)
        page.locator('[data-editline="i"]').click()
        warning = expect(page.locator("#invoiceLineEditor .notice"))
        (warning.to_contain_text if approved else warning.not_to_contain_text)("approve again")
    # No answer on a payment frees the button; the second try uses the same id.
    page.goto("http://127.0.0.1:8765/?team=1")
    page.evaluate(fixture)
    page.evaluate("() => { load=async()=>{}; session.access_token='t'; recordPayment('invoice'); }")
    page.locator("#f_amount").fill("10")
    page.locator("#savePayment").click()
    expect(page.locator("#toast")).to_contain_text("won’t be saved twice")
    expect(page.locator("#savePayment")).to_be_enabled()
    page.screenshot(path=f"qa-artifacts/fix-payment-{args.browser}-{viewport['width']}.png")
    mode["pay"] = "duplicate"
    page.locator("#savePayment").click()
    expect(page.locator("#toast")).to_have_text("Payment recorded")
    assert posted[0]["id"] == posted[-1]["id"], posted
    page.unroute("https://*.supabase.co/**", server)

with sync_playwright() as playwright:
    browser = getattr(playwright, args.browser).launch(executable_path=args.executable)
    for viewport in [v for v in [{"width": 1280, "height": 900}, {"width": 430, "height": 932}, {"width": 390, "height": 844}, {"width": 320, "height": 740}]
                     if args.width in (None, v["width"])]:
        context = browser.new_context(viewport=viewport, timezone_id="Asia/Tokyo", locale="en-US")
        context.route("**/*", lambda route: route.continue_()
                      if route.request.url.startswith("http://127.0.0.1:8765/") else route.abort())
        context.tracing.start(screenshots=True, snapshots=True)
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        try:
            for path, element in [("/", "#publicLanding"), ("/?contact=1", "#garnishedInquiryForm"),
                                  ("/?client=1", "#login"), ("/?team=1", "#login")]:
                response = page.goto("http://127.0.0.1:8765" + path)
                assert response.ok, path
                expect(page.locator(element)).to_be_visible()
            # A new client reaches the short request form without an account.
            page.goto("http://127.0.0.1:8765/")
            hero = page.locator(".garnished-hero-actions")
            expect(hero.get_by_role("link", name="Request a Quote")).to_have_attribute("href", "/contact")
            expect(hero.get_by_role("link", name="View My Quote or Invoice")).to_have_attribute("href", "/?client=1")
            # The local file server lacks Cloudflare’s path fallback.
            page.goto("http://127.0.0.1:8765/?contact=1")
            form = page.locator("#garnishedInquiryForm")
            submit = form.get_by_role("button", name="Send Quote Request")
            policy = form.locator("#inqDeliveryPricing")
            expect(policy).to_be_hidden()
            form.locator("#inqService").select_option("Drop-off delivery")
            expect(policy).to_contain_text("$25 for up to 25 driving miles")
            expect(policy).to_contain_text("$2 for each additional mile")
            form.locator("#inqService").select_option("Pickup")
            expect(policy).to_be_hidden()
            optional = form.locator("details")
            expect(optional).to_have_js_property("open", False)
            expect(form.locator("#inqDietary")).not_to_be_visible()
            # Check visible field bounds, not just the page's overall scroll width.
            assert form.locator("#inqDate").evaluate("(el) => getComputedStyle(el).padding") == "0px"
            date_frame = form.locator(".garnished-inquiry-date-frame")
            expect(date_frame).to_be_visible()
            assert date_frame.evaluate("""frame => {
              const field=frame.querySelector('input');
              const outer=frame.getBoundingClientRect(), inner=field.getBoundingClientRect();
              return inner.left >= outer.left && inner.right <= outer.right + 1 &&
                Math.abs(outer.right-frame.parentElement.getBoundingClientRect().right)<1;
            }""")
            page.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
            expect(page.locator("#garnishedBackToTop")).not_to_be_visible()
            form.locator("#inqDate").fill("2027-02-13")
            expect(form.locator("#inqDate")).to_have_value("2027-02-13")
            form.locator("#inqDate").fill("")
            optional.locator("summary").click()
            overflow = form.evaluate("""form => {
              const outer = form.getBoundingClientRect();
              return [...form.querySelectorAll('.garnished-inquiry-formgrid input,.garnished-inquiry-formgrid select,.garnished-inquiry-formgrid textarea')]
                .filter(field => field.getClientRects().length)
                .filter(field => {
                  const b = field.getBoundingClientRect();
                  return b.left < Math.max(0, outer.left) - 1 || b.right > Math.min(innerWidth, outer.right) + 1;
                }).map(field => field.id);
            }""")
            assert overflow == [], f"Quote inputs clipped at {viewport['width']}px: {overflow}"
            optional.locator("summary").click()
            for selector, value in (("#inqFirstName", "Avery"), ("#inqLastName", "Ellis"),
                                    ("#inqEmail", "avery@example.invalid"), ("#inqGuests", "42")):
                form.locator(selector).fill(value)
            form.locator("#inqType").select_option("Corporate event")
            form.locator("#inqService").select_option("Not sure yet")
            submit.click()
            expect(page.locator("#garnishedInquiryStatus")).to_contain_text("Choose an event date")
            form.locator("#inqFlexible").check()
            optional.locator("summary").click()
            form.locator("#inqContact").select_option("phone")
            optional.locator("summary").click()
            submit.click()
            expect(optional).to_have_js_property("open", True)
            assert not form.locator("#inqPhone").evaluate("input => input.validity.valid")
            form.locator("#inqPhone").fill("9015550100")
            form.locator("#inqDietary").fill("Fictional dietary note")
            payloads = []
            def receive_inquiry(route):
                payloads.append(route.request.post_data_json)
                route.fulfill(json={"received": True})
            page.route("**/functions/v1/submit-garnished-inquiry", receive_inquiry)
            submit.click()
            expect(page.locator("#garnishedInquiryStatus")).to_contain_text("Your event isn’t booked yet.")
            assert len(payloads) == 1
            payload = payloads[0]
            assert (payload["contact_name"], payload["guest_count"], payload["date_flexible"]) == ("Avery Ellis", 42, True)
            assert (payload["dietary_notes"], payload["preferred_contact"], payload["phone"]) == (
                "Fictional dietary note", "phone", "9015550100")
            expect(optional).to_have_js_property("open", False)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            page.goto("http://127.0.0.1:8765/?team=1")
            page.evaluate(fixture)
            # Home shows the four order steps and fits the screen.
            page.evaluate("view='dashboard';render()")
            path = page.locator(".order-path .order-step")
            expect(path).to_have_count(4)
            expect(page.get_by_role("heading", name="Do Next")).to_be_visible()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "Home is wider than the screen"
            shots = Path("qa-artifacts")
            shots.mkdir(exist_ok=True)
            page.screenshot(path=str(shots / f"home-{args.browser}-{viewport['width']}.png"), full_page=True)
            # The Event Sheet lists the order's food without prices or fees, and says what isn't approved.
            page.evaluate("""() => {window.keep=state;state=structuredClone(state);const e=state.events[0];
              Object.assign(state.customers[0],{dietary_notes:'Fictional nut allergy. 6 vegetarian plates, two vegan meals',phone:'1-901-555-0111'});e.setup_time='Arrive <3 PM>';state.garnished_inquiries[0].dietary_notes='Vegetarian plate';
              Object.assign(state.invoices.find(x=>x.id==='invoice'),{fulfillment_method:'pickup'});
              state.invoice_items.push({invoice_id:'invoice',quantity:1,unit_price:77,description:'Two <b>servers</b>',item_category:'Staffing'},{invoice_id:'invoice',quantity:1,unit_price:88,description:'Hidden fee',item_category:'Service fee'});
              openEventCommandSheet(e.id)}""")
            sheet = page.locator("#eventCommandSheetPreview")
            for words in ("Sample dinner", "Two <b>servers</b>", "Payment Received", "Fictional nut allergy", "Vegetarian plate", "Pickup"):
                expect(sheet).to_contain_text(words)
            # Changing the setup time saves only that.
            page.evaluate("window.keepUpdate=update;window.saved=[];update=async(...a)=>{window.saved.push(a);Object.assign(state.events[0],a[2])};true")
            page.get_by_text("Change Setup / Arrival Time").click()
            page.locator("#setupTime").fill("Arrive <3 PM> sharp")
            page.locator("#setupTimeForm button").click()
            expect(sheet).to_contain_text("Arrive <3 PM> sharp")
            assert page.evaluate("window.saved.map(x=>x[2])") == [{"setup_time": "Arrive <3 PM> sharp"}], page.evaluate("window.saved")
            page.evaluate("update=window.keepUpdate;true")
            # Allergies sit in their own box right above the food, with plate counts marked. Short bar, readable phone.
            expect(page.locator("#modalTitle")).to_have_text("Event Sheet")
            expect(sheet.get_by_text("Dinner", exact=True)).to_have_count(1)
            expect(sheet).to_contain_text("(901) 555-0111")
            assert page.evaluate("document.querySelector('.sheet-dietary').nextElementSibling.textContent.startsWith('Food & Services')")
            expect(sheet.locator(".sheet-dietary mark")).to_have_text(["6 vegetarian plates", "two vegan meals"])
            assert int(sheet.locator(".sheet-dietary p").evaluate("e=>getComputedStyle(e).fontWeight")) >= 700
            expect(sheet).to_contain_text("Arrive <3 PM>")
            page.evaluate("window.print=()=>{};document.getElementById('printEventCommandSheet').click()")
            page.emulate_media(media="print")
            paper = page.locator("#invoicePrint")
            expect(paper.get_by_text("Not Entered").first).to_be_hidden()
            expect(paper.get_by_text("No linked tasks")).to_be_hidden()
            assert paper.locator(".sheet-blanks div:visible").count() == 8
            expect(paper.locator(".sheet-dietary")).to_be_visible()
            page.emulate_media(media="screen")
            for words in ("Hidden fee", "$", "50.00", "listed twice"):
                expect(sheet).not_to_contain_text(words)
            expect(sheet).not_to_contain_text("menu")
            assert page.evaluate("document.querySelector('#modalBody').scrollWidth <= document.querySelector('#modalBody').clientWidth"), "Event Sheet scrolls sideways"
            page.screenshot(path=str(shots / f"event-sheet-{args.browser}-{viewport['width']}.png"))
            page.evaluate("state.invoices.find(x=>x.id==='quote').event_id=state.events[0].id;openEventCommandSheet(state.events[0].id)")
            expect(sheet).to_contain_text("2 orders are linked")
            expect(sheet).to_contain_text("Private Draft")
            page.evaluate("state.customers[0].dietary_notes='';state.garnished_inquiries[0].dietary_notes='';state.invoices.forEach(x=>{x.event_id=null});openEventCommandSheet(state.events[0].id)")
            expect(sheet).to_contain_text("Link a quote or invoice")
            expect(sheet.locator(".sheet-dietary")).to_contain_text("Nothing written down. Ask the client")
            page.evaluate("closeModal();state=window.keep;render()")
            # A shortcut uses the empty first box once; after that it adds boxes.
            page.evaluate("newRecord('invoices')")
            page.locator("#f_customer_id").select_option("customer")
            page.locator("#invoiceStepNext").click()
            rows = page.locator(".invoice-entry-row")
            expect(rows).to_have_count(1)
            page.locator("[data-invoice-shortcut=Dessert]").click()
            expect(rows).to_have_count(1)
            expect(rows.locator(".inv-category")).to_have_value("Dessert")
            page.locator("[data-invoice-shortcut=Delivery]").click()
            expect(rows).to_have_count(2)
            expect(rows.locator(".inv-category").first).to_have_value("Dessert")
            # Price starts blank, counts as zero, and never shows NaN. The label is accented; the saved value is not.
            price = rows.locator(".inv-price").first
            expect(price).to_have_value("")
            expect(price).to_have_attribute("placeholder", "0.00")
            rows.locator(".inv-description").first.fill("Cobbler")
            expect(rows.locator(".inv-line-total").first).to_have_text("Line Total: $0.00")
            expect(page.locator("#invoiceEstimate")).to_have_text("Estimated Total: $0.00")
            assert page.evaluate("collectInvoiceEntries()[0].unit_price") == 0
            price.fill("4.5")
            expect(page.locator("#invoiceEstimate")).to_have_text("Estimated Total: $4.50")
            assert page.evaluate("invoiceCategoryOptions()[1]") == ["Entree", "Entrée"]
            # Both forms lay the quick buttons out the same way.
            look = "(()=>{const b=document.querySelector('.invoice-shortcuts'),c=getComputedStyle(b);return [c.display,c.flexWrap,...[...b.children].map(x=>Math.round(x.getBoundingClientRect().width))]})()"
            created = page.evaluate(look)
            page.evaluate("addSeveralInvoiceLines('quote')")
            assert page.evaluate(look) == created and created[:2] == ["flex", "wrap"], created
            # A quote with no due date leaves "Due" out. A date, or any invoice, keeps it.
            for doc, due, shown in (("quote", None, False), ("quote", "2099-01-05", True), ("invoice", None, True)):
                page.evaluate("([id,due])=>{window.keepDue=state.invoices.find(x=>x.id===id).due_date;state.invoices.find(x=>x.id===id).due_date=due;openInvoice(id)}", [doc, due])
                line = page.locator(".invoice-strip").inner_text()
                assert ("Due" in line) == shown, line
                page.evaluate("id=>{state.invoices.find(x=>x.id===id).due_date=window.keepDue;closeModal()}", doc)
            # Food starts at the guest count; fees and tray-priced foods start at 1; typed amounts stay.
            page.evaluate("window.keepGuests=state;state=structuredClone(state);state.events[0].guest_count=80;state.garnished_menu_items=[{id:'tray',name:'Mac',category:'Side dish',unit_label:'tray',unit_price:48,active:true}];newRecord('invoices')")
            page.locator("#f_customer_id").select_option("customer")
            page.evaluate("$('f_event_id').value=state.events[0].id;$('f_event_id').dispatchEvent(new Event('change',{bubbles:true}))")
            page.locator("#invoiceStepNext").click()
            expect(rows).to_have_count(1)
            expect(page.locator("#invoiceGuestNote")).to_contain_text("Food starts at 80")
            page.locator("#invoiceStepNext").click()
            expect(page.locator("#toast")).to_have_text("Add at least one food or service item")
            page.locator("[data-invoice-shortcut=Entree]").click()
            page.locator("[data-invoice-shortcut=Delivery]").click()
            page.locator("[data-invoice-shortcut='Side dish']").click()
            assert page.evaluate("LineItemEditor.rows().map(r=>[r.querySelector('.inv-category').value,r.querySelector('.inv-qty').value,r.classList.contains('is-fee')])") == [["Entree", "80", False], ["Side dish", "80", False], ["Delivery", "1", True]]
            expect(page.locator(".entry-divider")).to_be_visible()
            for n in range(3):
                expect(rows.nth(n).locator(".inv-line-total")).to_have_text("Line Total: $0.00")
                expect(rows.nth(n).locator(".inv-remove")).to_be_visible()
            rows.nth(1).locator(".invoice-catalog-choice").select_option("tray")
            expect(rows.nth(1).locator(".inv-qty")).to_have_value("1")
            rows.nth(0).locator(".inv-qty").fill("95")
            rows.nth(0).locator(".inv-category").select_option("Dessert")
            expect(rows.nth(0).locator(".inv-qty")).to_have_value("95")
            rows.nth(2).locator(".inv-remove").click()
            expect(page.locator(".entry-divider")).to_be_hidden()
            # The footer stays on screen and nothing hides under it.
            assert page.evaluate("(()=>{const b=document.querySelector('.invoice-step-bar').getBoundingClientRect(),d=document.querySelector('#modal .dialog').getBoundingClientRect();return b.bottom<=d.bottom+1&&b.top>d.top})()")
            page.evaluate("addSeveralInvoiceLines('invoice')")
            total = page.evaluate("invoiceTotal('invoice')")
            expect(page.locator("#invoiceEstimate")).to_have_text(f"New Items: $0.00 New Total: ${total:,.2f}")
            rows.locator(".inv-qty").fill("2")
            rows.locator(".inv-price").fill("1000.25")
            expect(page.locator("#invoiceEstimate")).to_have_text(f"New Items: $2,000.50 New Total: ${total + 2000.5:,.2f}")
            assert page.evaluate("document.querySelector('#modalBody').scrollWidth<=document.querySelector('#modalBody').clientWidth")
            assert page.evaluate("(()=>{const b=document.querySelector('.invoice-step-bar').getBoundingClientRect(),d=document.querySelector('#modal .dialog').getBoundingClientRect();return b.bottom<=d.bottom+1})()")
            page.evaluate("closeModal();state=window.keepGuests")
            # Duplicate starts a new, unsaved draft; the original does not change.
            before = page.evaluate("JSON.stringify(state.invoices)")
            page.evaluate("openInvoice('quote')")
            expect(page.locator(".compact-invoice-summary")).to_contain_text("Balance Due")
            assert page.locator(".compact-invoice-summary").inner_text().count("Estimated Total") == 1
            page.locator("#invoiceActions").click()
            page.locator("#duplicateInvoice").click()
            expect(page.locator("#copyLastQuote")).to_contain_text("Copied from Quote")
            assert page.evaluate("[LineItemEditor.collect().length>0,JSON.stringify(state.invoices)]") == [True, before]
            # More is grouped, and items are added from one place: beside the item count.
            page.evaluate("window.keepStatus=state.invoices.find(x=>x.id==='quote').status;state.invoices.find(x=>x.id==='quote').status='sent';openInvoice('quote')")
            # Closed on opening, so items and totals come first. The keyboard can open it and reach every button.
            expect(page.locator("#invoiceActionList")).to_be_hidden()
            assert page.locator("#invoiceActions").get_attribute("aria-expanded") == "false"
            page.locator("#invoiceActions").focus()
            page.keyboard.press("Enter")
            expect(page.locator("#invoiceActionList")).to_be_visible()
            assert page.locator("#invoiceActions").get_attribute("aria-expanded") == "true"
            page.evaluate("showLinkSwitch(true)")
            for n in range(page.locator(".menu-group .btn:enabled").count()):
                page.keyboard.press("Tab")
                ring = page.evaluate("(()=>{const b=document.activeElement,s=getComputedStyle(b),r=b.getBoundingClientRect();return [b===[...document.querySelectorAll('.menu-group .btn:enabled')]["+str(n)+"],s.outlineStyle,parseFloat(s.outlineWidth),r.height]})()")
                assert ring[0] and ring[1] == "solid" and ring[2] >= 2 and ring[3] >= 44, (n, ring)
            page.locator("#invoiceActions").focus()
            page.keyboard.press("Space")
            expect(page.locator("#invoiceActionList")).to_be_hidden()
            page.locator("#invoiceActions").click()
            groups = page.evaluate("[...document.querySelectorAll('.menu-group')].map(g=>[g.querySelector('p').textContent,...[...g.querySelectorAll('button')].map(b=>b.textContent)])")
            assert [g[0] for g in groups] == ["Share", "Billing", "Quote"], groups
            assert groups[0][1:5] == ["Copy Link", "View Send History", "Invite to Client Area", "Turn Off Client Link"], groups
            assert groups[1][1:] == ["Record Payment", "Turn Into Invoice", "Expiration Date"], groups
            assert groups[2][1:] == ["Duplicate", "Print / Save PDF", "Customer Profile"], groups
            assert page.locator("#modalBody button", has_text="Add Item").count() == 1
            # The whole panel is in view once opened, when the screen has room for it.
            page.wait_for_timeout(700)
            assert page.evaluate("(()=>{const b=document.querySelector('#modalBody').getBoundingClientRect(),l=document.querySelector('#invoiceActionList').getBoundingClientRect();return l.bottom<=b.bottom+1||(l.height>b.height-24&&l.top>=b.top-1)})()")
            # Same size for every button in the menu, readable client-link colors, and nothing scrolls over the header.
            sizes = page.evaluate("[...document.querySelectorAll('.menu-group .btn')].map(b=>{const r=b.getBoundingClientRect();return [Math.round(r.width),Math.round(r.height)]})")
            assert all(abs(w - sizes[0][0]) <= 1 and h == sizes[0][1] for w, h in sizes), sizes
            contrast = """(()=>{const lum=c=>{const [r,g,b]=c.match(/[\\d.]+/g).slice(0,3).map(v=>{v/=255;return v<=.03928?v/12.92:((v+.055)/1.055)**2.4});return .2126*r+.7152*g+.0722*b};
              const b=document.querySelector('#invoiceLinkOff');let p=b;while(/, 0\\)$|transparent/.test(getComputedStyle(p).backgroundColor))p=p.parentElement;
              const x=[lum(getComputedStyle(b).color),lum(getComputedStyle(p).backgroundColor)].sort((a,b)=>b-a);return (x[0]+.05)/(x[1]+.05)})()"""
            page.mouse.move(1, 1)
            page.evaluate("showLinkSwitch(true)")
            page.wait_for_timeout(300)
            on = page.evaluate(contrast)
            page.evaluate("showLinkSwitch(false)")
            page.wait_for_timeout(300)
            off = page.evaluate(contrast)
            print(f"client link contrast: on {on:.1f}, off {off:.1f}")
            assert on >= 4.5 and off >= 4.5, (on, off)
            for spot in (0, 200, 99999):
                page.evaluate("y=>document.querySelector('#modalBody').scrollTop=y", spot)
                assert page.evaluate("(()=>{const h=document.querySelector('#modal .dialog>.actions').getBoundingClientRect(),b=document.querySelector('#modalBody').getBoundingClientRect();return b.top>=h.bottom-1&&document.elementFromPoint(h.left+20,h.bottom-4).closest('.actions')===document.querySelector('#modal .dialog>.actions')})()")
            page.evaluate("showLinkSwitch(false)")
            expect(page.locator("#invoiceLinkOff")).to_have_text("Client Link Is Off")
            expect(page.locator("#invoiceLinkOff")).to_be_disabled()
            page.evaluate("showLinkSwitch(true)")
            expect(page.locator("#invoiceLinkOff")).to_have_text("Turn Off Client Link")
            page.locator("#addFoodItem").click()
            expect(page.locator("#modalTitle")).to_contain_text("Add Food & Services")
            page.evaluate("state.invoices.find(x=>x.id==='quote').status=window.keepStatus;closeModal()")
            # Copy Link shows the client's own link.
            page.evaluate("window.keepReq=req;req=async(p,m,b)=>{window.asked=[p,b];return {code:'c-1'}};window.keepStatus=state.invoices.find(x=>x.id==='quote').status;state.invoices.find(x=>x.id==='quote').status='sent';openInvoice('quote')")
            page.locator("#invoiceActions").click()
            page.locator("#copyClientLink").click()
            expect(page.locator("#clientLinkUrl")).to_have_value("https://garnishedcatering.com/?client=1&quote=c-1")
            page.evaluate("req=window.keepReq;state.invoices.find(x=>x.id==='quote').status=window.keepStatus;closeModal()")
            # A box someone already typed in is never reused.
            page.evaluate("newRecord('invoices')")
            page.locator("#f_customer_id").select_option("customer")
            page.locator("#invoiceStepNext").click()
            rows.locator(".inv-description").fill("Typed first")
            page.locator("[data-invoice-shortcut=Dessert]").click()
            expect(rows).to_have_count(2)
            expect(rows.locator(".inv-description").first).to_have_value("Typed first")
            # Shared quotes are called quotes, and invoices invoices.
            page.evaluate("closeModal();window.keep=state;state=structuredClone(state);state.invoices.find(x=>x.id==='quote').status='sent';editInvoiceLine('quote',null)")
            expect(page.locator("#modalBody")).to_contain_text("This quote is visible to the client")
            page.evaluate("addSeveralInvoiceLines('quote')")
            expect(page.locator("#modalBody")).to_contain_text("Visible to Client · Updates on Save")
            page.evaluate("editInvoiceLine('invoice',null)")
            expect(page.locator("#modalBody")).to_contain_text("This invoice is visible to the client")
            # Staff see no buttons the database would refuse. Tasks and shopping still work.
            page.evaluate("window.keepSession=session;session={...session,user:{...session.user,id:'staff-user'}};state.business_members=[{user_id:'staff-user',role:'staff'}];closeModal();render();openInvoice('invoice')")
            page.locator("#invoiceActions").click()
            for button in ("#editInvoice", "#addPayment", "#addFoodItem", "[data-editline]", "#duplicateInvoice", "#copyClientLink", "#publishClientInvoice"):
                expect(page.locator(button)).to_have_count(0)
            expect(page.locator("#printInvoice")).to_be_visible()
            expect(page.get_by_text("View only. An owner or manager")).to_be_visible()
            page.evaluate("closeModal();navigateStudio('customers')")
            expect(page.locator("[data-new=customers]")).to_be_hidden()
            page.evaluate("navigateStudio('tasks')")
            expect(page.locator("[data-new=tasks]").first).to_be_visible()
            page.evaluate("state.business_members=[{user_id:'staff-user',role:'manager'}];render();openInvoice('invoice')")
            expect(page.locator("#invoiceActions")).to_be_visible()
            expect(page.locator("[data-editline]").first).to_be_visible()
            page.evaluate("closeModal();session=window.keepSession;state=window.keep;navigateStudio('dashboard');render()")
            # An approved quote moves from Quotes to Payments Due, for its deposit.
            page.evaluate("""() => {window.keep=state;state={...state,invoices:[...state.invoices,{id:'yes',invoice_number:'2001',customer_id:'customer',document_type:'quote',status:'sent'}],
              invoice_items:[...state.invoice_items,{invoice_id:'yes',quantity:1,unit_price:300}]};render()}""")
            before = [path.nth(1).locator(".order-step-count").inner_text(), path.nth(3).locator(".order-step-count").inner_text()]
            page.evaluate("state.garnished_client_approvals=[{invoice_id:'yes'}];render()")
            after = [path.nth(1).locator(".order-step-count").inner_text(), path.nth(3).locator(".order-step-count").inner_text()]
            assert int(after[0]) == int(before[0]) - 1 and int(after[1]) == int(before[1]) + 1, (before, after)
            expect(page.locator("#content")).to_contain_text("Avery Ellis: Approved, Deposit Due")
            expect(page.locator("#content")).to_contain_text("$150.00 holds the date")
            page.evaluate("state=window.keep;render()")
            path.first.click()
            expect(page.get_by_role("heading", name="Quote Requests")).to_be_visible()
            expect(page.locator(".inquiry-next").first).to_be_visible()
            page.screenshot(path=str(shots / f"requests-{args.browser}-{viewport['width']}.png"), full_page=True)
            page.evaluate("view='invoices';render()")
            search = page.locator("#invoiceSearch")
            search.fill("Quote 1042")
            expect(page.locator(".invoice-search-row:visible")).to_have_count(1)
            # Tapping anywhere on the row opens it, and a draft offers sharing up front.
            page.locator(".invoice-search-row:visible .doc-title strong").click(force=True)
            expect(page.locator(".invoice-command-bar #shareAndEmail")).to_be_visible()
            page.locator("#invoiceActions").click()
            page.locator("#printInvoice").click()
            expect(page.locator("#modalTitle")).to_have_text("Quote Preview")
            expect(page.locator("#modalBody")).to_contain_text("Estimated Total")
            expect(page.locator("#modalBody")).to_contain_text("$157.88")
            expect(page.locator("#modalBody")).to_contain_text("Please use the side entrance.")
            expect(page.locator("#modalBody")).not_to_contain_text("Private kitchen note")
            page.evaluate("() => { window.printCalls=0; window.print=()=>{ window.printCalls++ }; }")
            page.locator("#previewPrint").click()
            assert page.evaluate("window.printCalls") == 1
            expect(page.locator("#invoicePrint")).to_contain_text("Please use the side entrance.")
            expect(page.locator("#invoicePrint")).not_to_contain_text("Private kitchen note")
            page.evaluate("closeModal();view='inquiries';render()")
            page.locator('[data-open-inquiry="request"]').click()
            page.locator('[data-inquiry-invoice="invoice"]').click()
            expect(page.locator(".invoice-command-bar #addPayment")).to_be_visible()
            expect(page.locator("#addPayment")).to_have_count(1)
            page.locator("#invoiceActions").click()
            page.locator("#printInvoice").click()
            expect(page.locator("#modalTitle")).to_have_text("Invoice Preview")
            expect(page.locator("#modalBody")).to_contain_text("$60.00")
            expect(page.locator("#modalBody")).not_to_contain_text("Private legacy service note")
            expect(page.locator("#invoicePrint .client-order-details")).to_have_count(0)
            page.locator("#previewBack").click()
            page.locator("#invoiceActions").click()
            page.locator("#printInvoice").click()
            page.locator("#previewPrint").click()
            assert page.evaluate("window.printCalls") == 2
            expect(page.locator("#invoicePrint")).not_to_contain_text("Private legacy service note")
            page.locator("#previewBack").click()
            page.locator("#editInvoice").click()
            expect(page.get_by_text("Private legacy service note", exact=True)).to_be_visible()
            page.evaluate("closeModal();view='customers';render()")
            find = page.locator("#customerSearch")
            find.fill("nobody")
            expect(page.locator("[data-customer-row]:visible")).to_have_count(0)
            expect(page.locator("#customerSearchEmpty")).to_be_visible()
            find.fill("ellis avery")
            expect(page.locator("[data-customer-row]:visible")).to_have_count(1)
            page.locator('[data-customer-edit="customer"]').click()
            expect(page.locator(".contact-actions").get_by_role("link", name="Email")).to_have_attribute("href", "mailto:avery@example.invalid")
            page.evaluate("closeModal();view='planner';calendarCursor=new Date(2026,10,1);render()")
            page.locator('[data-cal-date="2026-11-30"]').click()
            expect(page.locator(".studio-picked-day")).to_contain_text("9:30 PM")
            def check_studio_editor(form_selector, footer_selector):
                editor = page.locator(form_selector)
                assert editor.locator("#f_issue_date").evaluate("(el) => getComputedStyle(el).padding") == "0px"
                editor.locator("#f_issue_date").fill("2027-02-13")
                expect(editor.locator("#f_issue_date")).to_have_value("2027-02-13")
                clipped = editor.evaluate("""form => {
                  const pane = form.closest('#modalBody').getBoundingClientRect();
                  return [...form.querySelectorAll('input:not([type=hidden]),select,textarea')]
                    .filter(el => el.getClientRects().length)
                    .filter(el => {
                      const bounds = el.getBoundingClientRect();
                      return bounds.left < pane.left - 1 || bounds.right > pane.right + 1 ||
                        bounds.left < -1 || bounds.right > innerWidth + 1;
                    }).map(el => el.id || el.className);
                }""")
                assert not clipped, f"Studio fields clipped at {viewport['width']}px: {clipped}"
                footer = editor.locator(footer_selector).last
                footer.scroll_into_view_if_needed()
                expect(footer).to_be_in_viewport()
            page.evaluate("closeModal();newRecord('invoices')")
            next_step = page.locator("#invoiceStepNext")
            save = page.locator("#saveRecordButton")
            def step_open(number):
                for n in (1, 2, 3):
                    section = page.locator(f'[data-invoice-step="{n}"]')
                    expect(section).to_be_visible() if n == number else expect(section).to_be_hidden()
                assert page.evaluate("""() => {
                  const pane=document.getElementById('modalBody');
                  return pane.scrollWidth<=pane.clientWidth && document.documentElement.scrollWidth<=innerWidth;
                }"""), f"Step {number} scrolls sideways at {viewport['width']}px"
                bar = page.locator(".invoice-step-bar")
                # Safari rounds part of a pixel differently, so allow a sliver.
                expect(bar).to_be_in_viewport(ratio=0.97)
            # New documents start as a quote, and no field was lost when the form became three steps.
            expect(page.locator("#f_document_type")).to_have_value("quote")
            fields = page.evaluate("[...document.querySelectorAll('#recordForm [id^=f_]')].map(x=>x.id.slice(2)).sort()")
            assert fields == sorted(["document_type", "customer_id", "event_id", "due_date", "expires_on", "fulfillment_method",
                "delivery_place_name", "delivery_address_mode", "delivery_address", "invoice_number", "issue_date",
                "deposit_required", "tax_amount", "discount_amount", "reference_number", "payment_terms_preset",
                "payment_terms", "payment_methods", "notes", "client_order_details"]), fields
            step_open(1)
            expect(save).to_be_hidden()
            next_step.click()
            step_open(2)
            # Food is needed before the review, whether tapping Next or the step itself.
            next_step.click()
            expect(page.locator("#toast")).to_have_text("Add at least one food or service item")
            page.locator('.invoice-steps [data-invoice-go="3"]').click()
            step_open(2)
            page.locator(".inv-description").fill("Fictional platter")
            page.locator(".inv-price").fill("12.50")
            page.locator('[data-invoice-step="2"] .invoice-more summary').click()
            for selector, value in [("#f_deposit_required", "25.50"), ("#f_tax_amount", "13.13"),
                                    ("#f_discount_amount", "5.25")]:
                field = page.locator(selector)
                field.fill(value)
                assert field.evaluate("input => input.checkValidity()"), selector
            page.locator(".inv-qty").fill("10")
            expect(page.locator("#invoiceEstimate")).to_have_text("Estimated Total: $132.88")
            next_step.click()
            step_open(3)
            expect(page.locator("#invoiceReview")).to_contain_text("Fictional platter × 10")
            expect(page.locator("#invoiceReview")).to_contain_text("$132.88")
            expect(save).to_have_text("Save Quote")
            page.locator('[data-invoice-step="3"] .invoice-more summary').click()
            check_studio_editor("#recordForm", "button[type=submit]")
            # A missing number inside a closed section is opened and shown, not silently ignored.
            page.locator("#f_invoice_number").fill("")
            page.locator('[data-invoice-step="3"] .invoice-more summary').click()
            save.click()
            expect(page.locator("#f_invoice_number")).to_be_focused()
            page.locator("#invoiceStepBack").click()
            page.locator("#invoiceStepBack").click()
            step_open(1)
            expect(page.locator("#quoteMileagePanel")).to_be_hidden()
            page.locator("#f_fulfillment_method").select_option("delivery")
            next_step.click()
            expect(page.locator("#invoiceDeliveryError")).to_contain_text("No saved address found")
            page.locator("#f_delivery_address_mode").select_option("custom")
            page.locator("#f_delivery_address").fill("100 Fictional Street")
            next_step.click()
            step_open(2)
            mileage = page.locator("#quoteDeliveryMiles")
            apply_delivery = page.locator("#applyQuoteDelivery")
            expect(apply_delivery).to_be_disabled()
            mileage.fill("-1")
            expect(apply_delivery).to_be_disabled()
            line = page.locator("[data-calculated-delivery]")
            for distance, charge in [("25", "25.00"), ("30", "35.00"), ("25.25", "25.50")]:
                mileage.fill(distance)
                apply_delivery.click()
                expect(line).to_have_count(1)
                expect(line.locator(".inv-price")).to_have_value(charge)
                expect(line.locator(".inv-category")).to_have_value("Delivery")
            page.locator("#invoiceStepBack").click()
            page.locator("#f_fulfillment_method").select_option("pickup")
            next_step.click()
            expect(page.locator("#quoteMileagePanel")).to_be_hidden()
            next_step.click()
            expect(page.locator("#toast")).to_contain_text("Remove the calculated delivery line")

            # Copy Last Quote fills a new draft for a repeat customer and leaves the old quote alone.
            page.evaluate("""() => {
              closeModal();
              const old=state.invoices.find(x=>x.id==='quote');
              Object.assign(old,{issue_date:'2026-11-01',due_date:'2026-11-20',reference_number:'OLD-PO',event_id:'event',
                fulfillment_method:'delivery',delivery_address_mode:'custom',delivery_address:'200 Fictional Avenue',
                delivery_place_name:'Sample Hall',payment_terms:'Fictional terms',deposit_required:50});
              state.customers.push({id:'first-timer',name:'Jordan Vale'});
              state.invoice_items.push({id:'x2',invoice_id:'quote',quantity:3,unit_price:4.5,description:'Sample side',item_category:'Family recipe',position:1});
              window.beforeCopy=JSON.stringify([state.invoices,state.invoice_items]);
              newRecord('invoices');
            }""")
            copy = page.locator("#copyLastQuoteButton")
            expect(copy).to_be_hidden()
            page.locator("#f_customer_id").select_option("first-timer")
            expect(copy).to_be_hidden()
            page.locator("#f_customer_id").select_option("customer")
            copy.click()
            expect(page.locator("#copyLastQuote")).to_contain_text("Copied from Quote 1042")
            step_open(1)
            expect(page.locator("#f_delivery_address")).to_have_value("200 Fictional Avenue")
            # One customer's address never follows to another customer.
            page.locator("#f_customer_id").select_option("first-timer")
            expect(page.locator("#f_delivery_address")).to_have_value("")
            page.evaluate("newRecord('invoices')")
            page.locator("#f_customer_id").select_option("customer")
            copy.click()
            next_step.click()
            step_open(2)
            expect(page.locator(".invoice-entry-row")).to_have_count(2)
            next_step.click()
            step_open(3)
            expect(page.locator("#invoiceReview")).to_contain_text("$171.38")
            page.screenshot(path=str(shots / f"review-{args.browser}-{viewport['width']}.png"))
            sent = []
            def stop_save(route):
                if route.request.method != "OPTIONS":
                    sent.append((route.request.method, route.request.url, route.request.post_data_json))
                route.fulfill(json={"message": "Fictional stop"}, status=400, headers={
                    "access-control-allow-origin": "*", "access-control-allow-headers": "*"})
            page.route("**/rest/v1/**", stop_save)
            save.click()
            expect(page.locator("#toast")).to_contain_text("Fictional stop")
            expect(save).to_be_enabled()
            assert len(sent) == 1 and sent[0][0] == "POST", sent
            assert sent[0][1].endswith("/rpc/create_garnished_invoice_with_items"), sent
            draft, lines = sent[0][2]["p_invoice"], sent[0][2]["p_items"]
            assert draft["document_type"] == "quote" and draft["customer_id"] == "customer"
            assert draft["invoice_number"] not in ("", "1042") and "id" not in draft and "status" not in draft
            assert (draft["event_id"], draft["due_date"], draft["reference_number"]) == (None, None, "")
            assert (draft["notes"], draft["client_order_details"]) == ("", None)
            assert (draft["tax_amount"], draft["discount_amount"], draft["deposit_required"]) == (13.13, 5.25, 50)
            assert (draft["payment_terms"], draft["delivery_address"]) == ("Fictional terms", "200 Fictional Avenue")
            assert [(x["description"], x["quantity"], x["unit_price"], x["item_category"]) for x in lines] == [
                ("Sample dinner", 2, 75, "Other"), ("Sample side", 3, 4.5, "Family recipe")], lines
            assert page.evaluate("JSON.stringify([state.invoices,state.invoice_items])===beforeCopy"), "Copying changed the old quote"
            page.unroute("**/rest/v1/**", stop_save)
            page.evaluate("editCustomer('customer')")
            page.locator("#customerCopyQuote").click()
            expect(page.locator("#f_customer_id")).to_have_value("customer")
            expect(page.locator("#copyLastQuote")).to_contain_text("Copied from Quote 1042")

            # Call, Text and Email mark a request Contacted only while it is New or Seen.
            page.evaluate("""() => {
              closeModal();
              window.keepState=[state.garnished_inquiries,inquiryInbox];inquiryInbox=newInquiryInbox();
              state.garnished_inquiries=['new','seen','contacted','quoted','booked','closed'].map(status=>({id:'r-'+status,status,
                contact_name:'Sample '+status,event_type:'Dinner',email:'sample@example.invalid',phone:'9015550100',created_at:'2026-11-20T18:00:00Z'}));
              document.addEventListener('click',e=>{if(e.target.closest('.contact-actions a'))e.preventDefault()});
              view='inquiries';render();
            }""")
            rows = page.evaluate("state.garnished_inquiries")
            contacted = []
            def inbox(route):
                request = route.request
                cors = {"access-control-allow-origin": "*", "access-control-allow-headers": "*", "access-control-allow-methods": "*"}
                if request.method == "PATCH":
                    query = parse_qs(urlparse(request.url).query)
                    status = request.post_data_json["status"]
                    row = next(x for x in rows if "eq." + x["id"] == query["id"][0])
                    allowed = {"contacted": ("in.(new,seen)", ("new", "seen")), "seen": ("eq.new", ("new",))}[status]
                    assert query["status"] == [allowed[0]] and query["business_id"] == ["eq.sample-business"], query
                    if status == "contacted":
                        contacted.append(row["id"])
                    changed = row["status"] in allowed[1]
                    if changed:
                        row["status"] = status
                    return route.fulfill(json=[row] if changed else [], headers=cors)
                route.fulfill(json=rows if "/garnished_inquiries" in request.url else [], headers=cors)
            page.route("**/rest/v1/**", inbox)
            for status, way in (("new", "Call"), ("seen", "Text"), ("contacted", "Email"), ("quoted", "Call"),
                                ("booked", "Text"), ("closed", "Email")):
                page.evaluate("id => openGarnishedInquiry(id)", "r-" + status)
                page.locator(".contact-actions").get_by_role("link", name=way, exact=True).click()
                want = "contacted" if status in ("new", "seen") else status
                expect(page.locator("#inquiryStatusSelect")).to_have_value(want)
                page.evaluate("async()=>{await new Promise(r=>setTimeout(r,60));await inquiryInbox.pending}")
                assert next(x for x in rows if x["id"] == "r-" + status)["status"] == want, status
            assert contacted == ["r-new", "r-seen"], contacted
            page.unroute("**/rest/v1/**", inbox)
            page.evaluate("closeModal();[state.garnished_inquiries,inquiryInbox]=keepState")
            page.evaluate("closeModal();state.invoices.find(x=>x.id==='quote').fulfillment_method='delivery';addSeveralInvoiceLines('quote')")
            expect(page.locator("#quoteMileagePanel")).to_be_visible()
            page.evaluate("closeModal();state.invoices.find(x=>x.id==='quote').status='sent';addSeveralInvoiceLines('quote')")
            expect(page.locator("#quoteMileagePanel")).to_be_hidden()
            page.evaluate("closeModal();state.invoices.find(x=>x.id==='quote').status='draft';editInvoice('quote')")
            page.get_by_text("Totals & Payment Terms", exact=True).click()
            page.get_by_text("Event & Delivery", exact=True).click()
            check_studio_editor("#editInvoiceForm", "button[type=submit]")
            for selector in ("#f_deposit_required", "#f_tax_amount", "#f_discount_amount"):
                field = page.locator(selector)
                field.fill("1.25")
                assert field.evaluate("input => input.checkValidity()"), selector
            page.goto("http://127.0.0.1:8765/?client=1")
            page.evaluate("""() => {
                document.getElementById('app').style.display='grid';
                document.getElementById('authBox').style.display='none';
                clientPortalAccounts=[{
                    business:{name:'Garnished Catering'}, customer:{name:'Avery Ellis'},
                    invoices:[{id:'quote', invoice_number:'1042', document_type:'quote', status:'sent',
                        client_order_details:'Please use the side entrance.\\nAsk for <the host>.',
                        notes:'Private studio note',approval_terms:'Fictional review terms',
                        review_messages:[{author_role:'team',body:'Here’s your quote.',created_at:'2026-12-01T18:00:00Z'}]}]
                }];
                window.print=()=>{};
                renderClientPortal();
            }""")
            expect(page.get_by_role("heading", name="My Quotes & Invoices")).to_be_visible()
            approver = page.get_by_role("button", name="Approve Quote", exact=True)
            expect(approver).to_be_disabled()
            expect(page.locator("form[data-client-message]")).not_to_be_visible()
            page.get_by_text("Read the Terms & Conditions", exact=True).click()
            expect(page.locator(".garnished-approval-terms")).to_have_text("Fictional review terms")
            page.locator('[data-accept-terms="quote"]').check()
            expect(approver).to_be_enabled()
            page.locator(".garnished-client-message summary").click()
            expect(page.locator("form[data-client-message]")).to_be_visible()
            expect(page.locator(".garnished-review-history")).to_contain_text("Here’s your quote.")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            # The client area shares the garden look on screen, while its printed copy keeps the original one.
            look = """() => {const c=getComputedStyle(document.documentElement);
              return [c.getPropertyValue('--rosemary').trim(),c.getPropertyValue('--serif').startsWith('Cormorant')]}"""
            assert page.evaluate(look) == ["#4f6749", True]
            page.emulate_media(media="print")
            assert page.evaluate(look) == ["#3e552d", False]
            page.emulate_media(media="screen")
            page.screenshot(path=str(shots / f"client-{args.browser}-{viewport['width']}.png"), full_page=True)
            # An approved quote still shows how to pay, and the box fits.
            page.evaluate("""() => {
              const account=clientPortalAccounts[0],quote=account.invoices[0];
              window.keepAccount=[account.business,{...quote}];
              account.business={...account.business,pay_venmo:'@Sample-Garnished',pay_cashapp:'$SampleGarnished',pay_zelle:'sample@example.invalid',pay_applepay:'9015550100'};
              Object.assign(quote,{approval:{approved_at:'2026-12-02T18:00:00Z',terms_snapshot:'x'},items:[{description:'Sample dinner',quantity:2,unit_price:75}]});
              renderClientPortal();
            }""")
            expect(page.locator(".client-pay-amounts")).to_contain_text("$75.00")
            expect(page.locator(".client-pay-ways li")).to_have_count(4)
            expect(page.get_by_role("link", name="Open Venmo")).to_have_attribute("href", "https://venmo.com/u/Sample-Garnished")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            # Quantity and amount keep a gap between them on the narrowest phones.
            assert page.evaluate("parseFloat(getComputedStyle(document.querySelector('.client-lines td:last-child')).paddingLeft)") >= 10
            page.evaluate("[clientPortalAccounts[0].business,clientPortalAccounts[0].invoices[0]]=keepAccount;renderClientPortal()")
            details = page.locator(".client-invoice-document .client-order-details")
            expect(details).to_contain_text("Please use the side entrance.")
            expect(details.locator("p")).to_contain_text("Ask for <the host>.")
            page.get_by_role("button", name="Print / Save PDF").click()
            expect(page.locator("#invoicePrint")).to_contain_text("Please use the side entrance.")
            expect(page.locator("#invoicePrint")).not_to_contain_text("Private studio note")
            page.get_by_role("button", name="My Account", exact=True).click()
            expect(page.get_by_role("heading", name="My Account", exact=True)).to_be_visible()
            page.get_by_role("button", name="Quotes & Invoices", exact=True).click()
            expect(page.get_by_role("heading", name="My Quotes & Invoices")).to_be_visible()
            # The client's printed copy uses the chosen layout and shows the policy.
            page.evaluate("""() => {
              const b=clientPortalAccounts[0].business;window.keepBusiness={...b};
              Object.assign(b,{branding:{layout:'garden',show:{}},accent_color:'#6a3550',cancellation_policy:'Fictional policy.'});renderClientPortal();
            }""")
            expect(page.locator(".client-invoice-document").first).to_contain_text("Fictional policy.")
            page.get_by_role("button", name="Print / Save PDF").first.click()
            expect(page.locator("#invoicePrint .doc-garden")).to_contain_text("Fictional policy.")
            page.evaluate("clientPortalAccounts[0].business=keepBusiness;renderClientPortal()")
            check_sign_in(page, viewport)
            check_branding(page, viewport)
            check_money(page, viewport)
            check_fixes(page, viewport)
            # A used invitation is tried once, then forgotten. Someone who already has access sees no message.
            for mode, key in (("team", "garnished_pending_invite"), ("client", "garnished_client_pending_invite")):
                for status, member, tries, kept in ((410, True, 1, False), (410, False, 1, False),
                                                    (403, True, 1, False), (503, True, 1, True), (401, True, 2, False)):
                    claims = []
                    def invite_api(route):
                        url, cors = route.request.url, {"access-control-allow-origin": "*", "access-control-allow-headers": "*"}
                        if route.request.method == "OPTIONS":
                            return route.fulfill(status=200, headers=cors)
                        if "/claim-garnished-" in url:
                            claims.append(url)
                            # 401 means the sign-in timed out: it is renewed, then the claim is repeated.
                            answer = 410 if status == 401 and len(claims) == 2 else status
                            return route.fulfill(status=answer, json={"error": "Fictional used invitation"}, headers=cors)
                        body = []
                        if "/auth/v1/token" in url:
                            body = {"access_token": "renewed", "user": {"id": "sample-owner"}}
                        elif "/businesses?" in url and member:
                            body = [{"id": "sample-business", "owner_id": "sample-owner", "name": "Sample"}]
                        elif "client-portal-data" in url:
                            body = {"accounts": [{"business": {"name": "Sample"}, "customer": {"name": "Avery Ellis"}, "invoices": []}] if member else []}
                        route.fulfill(json=body, headers=cors)
                    page.route("https://*.supabase.co/**", invite_api)
                    page.evaluate("""key => {localStorage.setItem(key,'fictional-code');
                      localStorage.setItem('garnished_session',JSON.stringify({access_token:'x',refresh_token:'y',user:{id:'sample-owner'}}))}""", key)
                    page.goto(f"http://127.0.0.1:8765/?{mode}=1")
                    expect(page.locator("#content h1").first).to_be_visible()
                    case = (mode, status, member)
                    if member:
                        page.wait_for_timeout(150)
                        expect(page.locator("#toast")).to_be_hidden()
                    else:
                        expect(page.locator("#toast")).to_have_text("Invitation: Fictional used invitation")
                    assert len(claims) == tries, (case, claims)
                    assert bool(page.evaluate("key => localStorage.getItem(key)", key)) == kept, case
                    page.evaluate("localStorage.clear()")
                    page.unroute("https://*.supabase.co/**", invite_api)
            assert not errors, errors
        except Exception:
            traceback.print_exc()
            artifacts = Path("qa-artifacts")
            artifacts.mkdir(exist_ok=True)
            name = f"{args.browser}-{viewport['width']}"
            page.screenshot(path=str(artifacts / f"{name}.png"), full_page=True)
            context.tracing.stop(path=str(artifacts / f"{name}.zip"))
            raise
        else:
            context.tracing.stop()
            print(f"{args.browser} {viewport['width']}px passed")
        finally:
            context.close()
    browser.close()

# Run fictional, network-isolated intake and Studio journeys in the regular matrix.
import subprocess
import sys
command=[sys.executable, str(Path(__file__).with_name("test-request-cycle.py")), args.browser]
if args.width is None:
    subprocess.run(command, check=True)
