"""Isolated release smoke tests. Every non-local request is handled in memory or blocked."""
from datetime import datetime, timezone
import sys
from urllib.parse import urlparse, parse_qs
from playwright.sync_api import expect, sync_playwright

BASE = 'http://127.0.0.1:8765'
API = 'vufrlkxftvpouhsqlmpb.supabase.co'
FIXED = '2027-02-13'

def run(browser, width):
    name = f'Fictional Guest {width}'
    roles = ('owner', 'manager', 'customer')
    requests = []
    attempts = []
    seen_updates = []
    issues = []
    unknown = []
    clients, events, client_messages = [], [], []
    invoices, invoice_items, saved_fulfillment = [], [], []
    failed_invoices, failed_inquiries = set(), set()
    row = {'id':'qa-business','owner_id':'owner','name':'Fictional Garnished Studio','timezone':'America/Chicago'}
    member = {'business_id':'qa-business','user_id':'manager','role':'manager'}
    quote = {'id':'qa-quote','seen':'v1','invoice_number':'QA1042','document_type':'quote','status':'sent',
             'client_order_details':'Fictional note: use the side entrance.', 'approval_terms':'Fictional terms.',
             'business_id':'qa-business','customer_id':'qa-client','review_messages':client_messages,
             'items':[{'description':'Fictional dinner','quantity':2,'unit_price':75}]}
    contexts = {}
    pages = {}
    errors = []
    def mock(route):
        req = route.request
        u = urlparse(req.url)
        if req.url.startswith(BASE + '/'):
            if u.path == '/contact':
                return route.fulfill(path='index.html', content_type='text/html')
            return route.continue_()
        if u.netloc != API:
            return route.abort()
        headers={'access-control-allow-origin':'*','access-control-allow-headers':'*','access-control-allow-methods':'*'}
        def respond(data, status=200):
            route.fulfill(json=data,status=status,headers=headers)
        if req.method == 'OPTIONS':
            return respond({})
        role = req.headers.get('authorization','').removeprefix('Bearer qa-')
        if u.path == '/auth/v1/token':
            email = req.post_data_json['email']
            role = email.split('@')[0] if email.endswith('@example.invalid') else ''
            return respond({'access_token':f'qa-{role}','user':{'id':role,'email':email}}) if role in roles else respond({'message':'Invalid login credentials'},400)
        if u.path.endswith('/submit-garnished-inquiry') and req.method=='POST':
            payload = req.post_data_json
            attempts.append(payload)
            if len(attempts) == 1:
                return respond({'error':'Fictional temporary failure'},503)
            requests.append({**payload,'business_id':row['id'],'id':'qa-request',
                             'status':'new','created_at':datetime.now(timezone.utc).isoformat()})
            return respond({'received':True})
        if u.path.startswith('/rest/v1/') and req.method == 'GET' and role in ('owner','manager'):
            if u.path.endswith('/invoices') and role in failed_invoices:
                return respond({'message':'Fictional invoice resource unavailable'},503)
            if u.path.endswith('/garnished_inquiries') and role in failed_inquiries:
                return respond({'message':'Fictional inquiry resource unavailable'},503)
            data = {'businesses':[row], 'business_members':[member], 'garnished_inquiries':requests,
                    'customers':clients,'events':events,'invoices':invoices,'invoice_items':invoice_items}
            return respond(data.get(u.path.rsplit('/',1)[-1], []))
        if u.path == '/rest/v1/garnished_inquiries' and req.method == 'PATCH' and role in ('owner','manager'):
            assert parse_qs(u.query) == {'id':['eq.qa-request'],'business_id':['eq.qa-business'],'status':['eq.new']}
            assert req.post_data_json == {'status':'seen'}
            if requests[0]['status'] != 'new':
                return respond([])
            requests[0]['status'] = 'seen'
            seen_updates.append(role)
            return respond(requests)
        if u.path.endswith('/create_garnished_invoice_with_items') and req.method=='POST' and role=='manager':
            body = req.post_data_json
            invoice = {'id':'qa-studio-draft','status':'draft',**body['p_invoice']}
            invoices.append(invoice)
            invoice_items.extend([{'id':'qa-item','invoice_id':invoice['id'],**i} for i in body['p_items']])
            saved_fulfillment.append(invoice['fulfillment_method'])
            return respond(invoice['id'],201)
        if u.path == '/rest/v1/invoices' and req.method=='PATCH' and role=='manager':
            assert parse_qs(u.query).get('id') == ['eq.qa-studio-draft']
            invoices[0].update(req.post_data_json)
            saved_fulfillment.append(invoices[0]['fulfillment_method'])
            return respond(invoices)
        if u.path in ('/rest/v1/customers','/rest/v1/events') and req.method=='POST' and role=='manager':
            bag = clients if u.path.endswith('/customers') else events
            saved = {'id':'qa-client' if bag is clients else 'qa-event', **req.post_data_json}
            bag.append(saved)
            return respond([saved],201)
        if u.path == '/rest/v1/garnished_client_review_messages' and req.method=='POST' and role=='customer':
            client_messages.append({'created_at':datetime.now(timezone.utc).isoformat(),**req.post_data_json})
            return respond(client_messages,201)
        if u.path == '/functions/v1/garnished-message-email' and req.method=='POST' and role=='customer':
            assert req.post_data_json == {'message_id':client_messages[-1]['id']}
            return respond({'sent':True})
        if u.path == '/functions/v1/garnished-quote-link' and req.method=='POST' and role=='customer':
            assert req.post_data_json == {'action':'approve_account','invoice_id':'qa-quote','accept':True,'seen':'v1'}
            quote['approval'] = {'approved_at':datetime.now(timezone.utc).isoformat(),'terms_snapshot':'Fictional terms.'}
            return respond({'approved':True})
        if u.path.endswith('/garnished-client-portal-data') and role=='customer':
            return respond({'accounts':[{'business':{'name':'Fictional Garnished Studio'},
                           'customer':{'name':name},'invoices':[quote]}]})
        unknown.append((req.method,u.path))
        return respond({'error':'Unexpected call blocked by test'},400)

    try:
        for role in (*roles, 'public'):
            context = contexts[role] = browser.new_context(viewport={'width':width,'height':844},
                                     is_mobile=False, service_workers='block',timezone_id='America/Chicago')
            context.route('**/*',mock)
            page = pages[role] = context.new_page()
            page.set_default_timeout(5500)
            page.on('pageerror',lambda error: errors.append(str(error)))
        def sign_in(role, path):
            p = pages[role]
            assert p.goto(BASE+path).ok
            p.locator('#email').fill(f'{role}@example.invalid')
            p.locator('#password').fill('test-password')
            p.locator('#login').click()
            return p
        def navigate(p, view):
            item = p.locator(f'#nav [data-view="{view}"]')
            expect(item).to_be_attached()
            toggle=p.locator('#teamMenuToggle')
            if toggle.is_visible() and toggle.get_attribute('aria-expanded')!='true':
                toggle.click()
            item.click()

        def inquiries(p):
            navigate(p,'inquiries')
            expect(p.get_by_role('heading',name='Quote Requests')).to_be_visible()
        for role in ('owner','manager'):
            p = sign_in(role,'/?team=1')
            inquiries(p)
            expect(p.get_by_text('No catering inquiries yet.')).to_be_visible()
            navigate(p,'dashboard')
        p = pages['public']
        assert p.goto(BASE+'/').ok
        expect(p.locator('#garnishedHeroTitle')).to_be_visible()
        p.locator('.garnished-hero-actions').get_by_role('link',name='Request a Quote').click()
        expect(p.locator('#garnishedInquiryForm')).to_be_visible()
        submit = p.locator('#garnishedInquirySubmit')
        submit.click()
        assert not attempts
        for selector,value in [('#inqFirstName','Fictional'),('#inqLastName',f'Guest {width}'),
                          ('#inqEmail','fictional@example.invalid'),('#inqGuests','24')]:
            p.locator(selector).fill(value)
        p.locator('#inqType').select_option('Corporate event')
        p.locator('#inqDate').fill(FIXED)
        assert not p.locator('#inqService').evaluate("el => el.validity.valid")
        submit.click()
        assert not attempts, 'Missing service must not reach the request handler'
        p.locator('#inqService').select_option('Drop-off delivery')
        expect(p.locator('#inqLocationLabel')).to_have_text('Event City or ZIP *')
        submit.click()
        assert not attempts, 'Delivery must not be sent without a location'
        p.locator('#inqLocation').fill('   ')
        submit.click()
        assert not attempts, 'Whitespace does not count as a service location'
        p.locator('#inqService').select_option('Pickup')
        assert not p.locator('#inqLocation').evaluate("el => el.required")
        p.locator('#inqService').select_option('Not sure yet')
        assert not p.locator('#inqLocation').evaluate("el => el.required")
        p.locator('#inqService').select_option('Drop-off delivery')
        p.locator('#inqLocation').fill('Fictional venue, 38671')
        p.locator('#inqFlexible').check()
        expect(p.locator('#inqDate')).to_be_disabled()
        submit.click()
        expect(p.locator('#garnishedInquiryStatus')).to_contain_text('Your request was not submitted')
        expect(p.locator('#inqEmail')).to_have_value('fictional@example.invalid')
        assert attempts[0]['date_flexible'] is True and not attempts[0].get('event_date')
        p.locator('#inqFlexible').uncheck()
        expect(p.locator('#inqDate')).to_have_value(FIXED)
        submit.click()
        expect(p.locator('#garnishedInquiryStatus')).to_contain_text('Request received')
        expect(p.locator('#inqEmail')).to_have_value('')
        assert len(requests) == 1 and requests[0]['event_date'] == FIXED
        assert requests[0]['service_style'] == 'Drop-off delivery'
        assert requests[0]['event_location'] == 'Fictional venue, 38671'
        for role in ('owner','manager'):
            p = pages[role]
            expect(p.locator('#clientBellCount')).to_be_hidden()
            if role=='owner':
                inquiries(p)
            else:
                p.evaluate("window.dispatchEvent(new Event('focus'))")
                p.get_by_role('button',name='Quote inquiries: 1 new',exact=True).click()
            expect(p.get_by_text(name,exact=True)).to_be_visible()
            expect(p.get_by_role('button',name='Quote inquiries: 1 new',exact=True)).to_be_visible()
            assert p.evaluate('document.documentElement.scrollWidth <= innerWidth'), 'new inquiry indicator creates horizontal overflow'
            expect(p.get_by_text('Submitted',exact=False).first).to_be_visible()
            expect(p.locator('.inquiry-status')).to_have_text('New')
        owner = pages['owner']
        manager = pages['manager']
        owner.get_by_label('Status',exact=True).select_option('new')
        expect(owner.locator('.inquiry-status')).to_have_text('New')
        owner.get_by_role('button',name='Open',exact=True).click()
        expect(owner.locator('#inquiryStatusSelect')).to_have_value('seen')
        expect(owner.locator('#inquiryAlertCount')).to_be_hidden()
        assert seen_updates == ['owner']
        owner.locator('#closeInquiry').click()
        expect(owner.get_by_text('No inquiries with this status.')).to_be_visible()
        owner.get_by_label('Status',exact=True).select_option('all')
        expect(owner.locator('.inquiry-status')).to_have_text('Seen')
        manager.get_by_role('button',name='Refresh',exact=True).click()
        expect(manager.locator('.inquiry-status')).to_have_text('Seen')
        expect(manager.locator('#inquiryAlertCount')).to_be_hidden()
        for p in (owner,manager):
            p.get_by_role('button',name='Open',exact=True).click()
            expect(p.locator('#modalTitle')).to_contain_text(name)
            expect(p.locator('#modalBody')).to_contain_text('fictional@example.invalid')
            expect(p.locator('#createInquiryInvoice')).to_be_visible()
        owner = pages['owner']
        owner.locator('#closeInquiry').click()
        failed_inquiries.add('owner')
        owner.get_by_role('button',name='Refresh',exact=True).click()
        expect(owner.get_by_text('Showing the last loaded list.',exact=False)).to_be_visible()
        expect(owner.get_by_text(name,exact=True)).to_be_visible()
        failed_inquiries.remove('owner')
        owner.get_by_role('button',name='Refresh',exact=True).click()
        expect(owner.get_by_text('Showing the last loaded list.',exact=False)).to_be_hidden()
        failed_invoices.add('owner')
        assert owner.reload().ok
        inquiries(owner)
        expect(owner.get_by_text(name,exact=True)).to_be_visible()
        owner.get_by_role('button',name='Open',exact=True).click()
        expect(owner.locator('#createInquiryInvoice')).to_be_disabled()
        owner.locator('#closeInquiry').click()
        navigate(owner,'dashboard')
        expect(owner.get_by_text('Some Studio records couldn’t load.',exact=False)).to_be_visible()
        failed_invoices.remove('owner')
        owner.get_by_role('button',name='Try Again').click()
        expect(owner.get_by_text('Some Studio records couldn’t load.',exact=False)).to_be_hidden()
        manager = pages['manager']
        manager.locator('#createInquiryInvoice').click()
        expect(manager.locator('#recordForm')).to_be_visible()
        expect(manager.locator('#f_customer_id')).to_have_value('qa-client')
        expect(manager.locator('#f_event_id')).to_have_value('qa-event')
        assert len(clients) == 1 and len(events) == 1
        assert events[0]['requested_event_date'] == FIXED
        assert events[0]['event_at'] is None and events[0]['status'] == 'inquiry'
        expect(manager.locator('#f_delivery_address')).to_have_value('')
        expect(manager.locator('#f_delivery_address')).to_be_enabled()
        expect(manager.locator('#f_document_type')).to_have_value('quote')
        manager.locator('#invoiceStepNext').click()
        expect(manager.locator('#invoiceDeliveryError')).to_contain_text('Enter the street address')
        expect(manager.locator('.inv-description').first).to_be_hidden()
        manager.locator('#f_fulfillment_method').select_option('pickup')
        expect(manager.locator('#f_delivery_address')).to_be_disabled()
        manager.locator('#invoiceStepNext').click()
        if not manager.locator('.inv-description').count():
            manager.locator('#addInvoiceFood').click()
        manager.locator('.inv-description').first.fill('Fictional dinner')
        manager.locator('.inv-price').first.fill('75')
        manager.locator('#invoiceStepNext').click()
        # Changing back to delivery without an address still can't be saved.
        manager.evaluate("document.getElementById('f_fulfillment_method').value='delivery';document.getElementById('f_fulfillment_method').dispatchEvent(new Event('change'))")
        manager.locator('#saveRecordButton').click()
        expect(manager.locator('#invoiceDeliveryError')).to_contain_text('Enter the street address')
        assert not saved_fulfillment, 'Delivery without a street address must not save'
        manager.locator('#f_fulfillment_method').select_option('pickup')
        manager.locator('#invoiceStepNext').click()
        manager.locator('#invoiceStepNext').click()
        manager.locator('#saveRecordButton').click()
        expect(manager.locator('#editInvoice')).to_be_visible()
        assert saved_fulfillment == ['pickup']
        assert invoices[0]['delivery_address'] is None
        manager.locator('#editInvoice').click()
        event_area = manager.locator('#editInvoiceForm details').filter(has_text='Event & Delivery')
        event_area.locator('summary').click()
        manager.locator('#f_fulfillment_method').select_option('delivery')
        manager.locator('#f_delivery_address_mode').select_option('custom')
        manager.locator('#f_delivery_address').fill('100 Fictional Street')
        manager.locator('#f_fulfillment_method').select_option('not_specified')
        expect(manager.locator('#f_delivery_address')).to_be_disabled()
        manager.locator('#f_fulfillment_method').select_option('delivery')
        expect(manager.locator('#f_delivery_address')).to_have_value('100 Fictional Street')
        manager.locator('#f_delivery_address').fill('')
        event_area.locator('summary').click()
        manager.get_by_role('button',name='Save Changes',exact=True).click()
        expect(event_area).to_have_js_property('open',True)
        expect(manager.locator('#invoiceDeliveryError')).to_be_visible()
        assert saved_fulfillment == ['pickup']
        manager.locator('#f_fulfillment_method').select_option('not_specified')
        expect(manager.locator('#f_delivery_address')).to_be_disabled()
        event_area.locator('summary').click()
        manager.get_by_role('button',name='Save Changes',exact=True).click()
        expect(manager.locator('#editInvoice')).to_be_visible()
        assert saved_fulfillment == ['pickup','not_specified']
        assert invoices[0]['delivery_address'] is None
        client = sign_in('customer','/?client=1')
        expect(client.get_by_role('heading',name='My Quotes & Invoices')).to_be_visible()
        expect(client.locator('#inquiryAlert')).to_be_hidden()
        expect(client.get_by_role('heading',name='Quote QA1042')).to_be_visible()
        expect(client.get_by_text('Fictional note: use the side entrance.',exact=True)).to_be_visible()
        expect(client.get_by_role('button',name='Approve Quote',exact=True)).to_be_disabled()
        client.locator('[data-accept-terms]').check()
        expect(client.get_by_role('button',name='Approve Quote',exact=True)).to_be_enabled()
        client.locator('.garnished-client-message summary').click()
        client.get_by_label('Your Message',exact=True).fill('Fictional request to move the start time.')
        client.get_by_role('button',name='Send to Garnished',exact=True).click()
        expect(client.locator('.garnished-client-message summary')).to_contain_text('1 Message')
        assert len(client_messages) == 1 and client_messages[0]['author_role'] == 'client'
        client.locator('[data-accept-terms]').check()
        client.once('dialog', lambda dialog: dialog.accept())
        client.get_by_role('button',name='Approve Quote',exact=True).click()
        expect(client.locator('.garnished-review-confirmed')).to_contain_text('Approved')
        assert quote['approval']['terms_snapshot'] == 'Fictional terms.'
        assert seen_updates == ['owner'],seen_updates
        assert not errors,errors
        assert not unknown,unknown
        print(f'{width}px PASS: warm inquiry refresh, separate badge, read failures/retry, date consistency, city-only Delivery to Pickup/undecided save, client reply and approval')
        for issue in issues:
            print(f'{width}px FINDING: {issue}')
    except Exception:
        print(f'{width}px TEST DIAGNOSTIC: blocked={unknown} page_errors={errors}')
        for role, page in pages.items():
            print(role, page.url, page.locator('body').inner_text(timeout=1500)[-950:])
        raise
    finally:
        for context in contexts.values():
            context.close()

with sync_playwright() as pw:
    b = getattr(pw,sys.argv[1]).launch()
    for w in (390, 1280):
        run(b,w)
    b.close()
