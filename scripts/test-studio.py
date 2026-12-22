"""Browser regression checks against the staged build and fictional records."""
import argparse
from pathlib import Path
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
    expect(page.locator("[data-email-edit]")).to_have_count(11)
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
    expect(page.locator("#toast")).to_have_text("Test sent to owner@example.invalid")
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
    expect(page.locator("#toast")).to_have_text("Sent to avery@example.invalid")
    first, second = calls[-2][2], calls[-1][2]
    assert first["request_id"] == second["request_id"] and second["recipient"] == "avery@example.invalid" and "test" not in second
    expect(page.locator(".email-pick").filter(has_text="Balance Reminder")).to_contain_text("Sent")
    # Helpers can look but not change.
    page.evaluate("closeModal();activeBusiness.owner_id='someone-else';view='branding';render()")
    expect(page.locator("#brandSave")).to_have_count(0)
    expect(page.locator("[data-value=simple]")).to_be_disabled()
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
            expect(page.locator(".invoice-command-bar #publishClientInvoice")).to_be_visible()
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
            page.locator("#invoiceDirectPrint").click()
            assert page.evaluate("window.printCalls") == 2
            expect(page.locator("#invoicePrint")).not_to_contain_text("Private legacy service note")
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
            assert fields == sorted(["document_type", "customer_id", "event_id", "due_date", "fulfillment_method",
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
            check_branding(page, viewport)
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
