"""Browser regression checks against the staged build and fictional records."""
import argparse
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

parser = argparse.ArgumentParser()
parser.add_argument("browser", choices=["chromium", "firefox", "webkit"])
parser.add_argument("--executable")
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

with sync_playwright() as playwright:
    browser = getattr(playwright, args.browser).launch(executable_path=args.executable)
    for viewport in [{"width": 1280, "height": 900}, {"width": 390, "height": 844}, {"width": 320, "height": 740}]:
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
            page.locator(".invoice-more summary").click()
            check_studio_editor("#recordForm", "button[type=submit]")
            for selector, value in [("#f_deposit_required", "25.50"), ("#f_tax_amount", "13.13"),
                                    ("#f_discount_amount", "5.25")]:
                field = page.locator(selector)
                field.fill(value)
                assert field.evaluate("input => input.checkValidity()"), selector
            expect(page.locator("#quoteMileagePanel")).to_be_hidden()
            page.locator("#f_document_type").select_option("quote")
            page.locator("#f_fulfillment_method").select_option("delivery")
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
            page.locator("#f_fulfillment_method").select_option("pickup")
            expect(page.locator("#quoteMileagePanel")).to_be_hidden()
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
subprocess.run(command, check=True)
