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
    issues = []
    unknown = []
    row = {'id':'qa-business','owner_id':'owner','name':'Fictional Garnished Studio','timezone':'America/Chicago'}
    member = {'business_id':'qa-business','user_id':'manager','role':'manager'}
    quote = {'id':'qa-quote','invoice_number':'QA1042','document_type':'quote','status':'sent',
             'client_order_details':'Fictional note: use the side entrance.', 'approval_terms':'Fictional terms.',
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
            data = {'businesses':[row], 'business_members':[member], 'garnished_inquiries':requests}
            return respond(data.get(u.path.rsplit('/',1)[-1], []))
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
        def inquiries(p):
            if p.locator('#teamMenuToggle').is_visible():
                p.locator('#teamMenuToggle').click()
            p.get_by_role('button',name='Inquiries',exact=True).click()
            expect(p.get_by_role('heading',name='Catering inquiries')).to_be_visible()
        for role in ('owner','manager'):
            p = sign_in(role,'/?team=1')
            inquiries(p)
            expect(p.get_by_text('No catering inquiries yet.')).to_be_visible()
        p = pages['public']
        assert p.goto(BASE+'/').ok
        expect(p.get_by_text('Good food. Bring everyone.',exact=True)).to_be_visible()
        p.locator('.garnished-hero-actions').get_by_role('link',name='Request a quote').click()
        expect(p.locator('#garnishedInquiryForm')).to_be_visible()
        submit = p.locator('#garnishedInquirySubmit')
        submit.click()
        assert not attempts
        for selector,value in [('#inqFirstName','Fictional'),('#inqLastName',f'Guest {width}'),
                          ('#inqEmail','fictional@example.invalid'),('#inqGuests','24')]:
            p.locator(selector).fill(value)
        p.locator('#inqType').select_option('Corporate event')
        p.locator('#inqDate').fill(FIXED)
        p.locator('#inqFlexible').check()
        submit.click()
        expect(p.locator('#garnishedInquiryStatus')).to_contain_text('Your request was not submitted')
        expect(p.locator('#inqEmail')).to_have_value('fictional@example.invalid')
        if attempts[0].get('date_flexible') and attempts[0].get('event_date'):
            issues.append('Date can be submitted together with I don’t know my date yet.')
        p.locator('#inqFlexible').uncheck()
        submit.click()
        expect(p.locator('#garnishedInquiryStatus')).to_contain_text('Request received')
        expect(p.locator('#inqEmail')).to_have_value('')
        assert len(requests) == 1 and requests[0]['event_date'] == FIXED
        for role in ('owner','manager'):
            p = pages[role]
            if p.get_by_text('No catering inquiries yet.').is_visible():
                issues.append(f'{role} Studio stays stale until browser refresh.')
            expect(p.locator('#clientBellCount')).to_be_hidden()
            p.reload()
            inquiries(p)
            expect(p.get_by_text(name,exact=True)).to_be_visible()
            p.get_by_role('button',name='Open',exact=True).click()
            expect(p.locator('#modalTitle')).to_contain_text(name)
            expect(p.locator('#modalBody')).to_contain_text('fictional@example.invalid')
            expect(p.locator('#createInquiryInvoice')).to_be_visible()
        client = sign_in('customer','/?client=1')
        expect(client.get_by_role('heading',name='My quotes & invoices')).to_be_visible()
        expect(client.get_by_role('heading',name='Quote QA1042')).to_be_visible()
        expect(client.get_by_text('Fictional note: use the side entrance.',exact=True)).to_be_visible()
        expect(client.get_by_role('button',name='Approve quote',exact=True)).to_be_disabled()
        client.locator('[data-accept-terms]').check()
        expect(client.get_by_role('button',name='Approve quote',exact=True)).to_be_enabled()
        assert not errors,errors
        assert not unknown,unknown
        print(f'{width}px PASS: inquiry validation/retry, owner and manager retrieval, client quote/terms')
        for issue in issues:
            print(f'{width}px FINDING: {issue}')
    finally:
        for context in contexts.values():
            context.close()

with sync_playwright() as pw:
    b = getattr(pw,sys.argv[1]).launch()
    for w in (390, 1280):
        run(b,w)
    b.close()
