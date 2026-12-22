()=>{
 businessId='b';session={user:{id:'o'}};
 activeBusiness={owner_id:'o',name:'Garnished Catering',timezone:'America/Chicago',invoice_footer:'Thank you for choosing Garnished Catering!'};
 const L=(d,q,p,c)=>({invoice_id:'q',description:d,quantity:q,unit_price:p,item_category:c});
 state={...emptyState(),customers:[{id:'c',name:'Maya Brooks',email:'maya@example.com',phone:'(901) 555-0142'}],
  events:[{id:'e',title:'Brooks Family Reunion',event_at:'2027-02-20T23:00:00Z',customer_id:'c',status:'quoted'}],
  invoices:[{id:'q',invoice_number:'1058',customer_id:'c',event_id:'e',document_type:'quote',status:'sent',issue_date:'2026-12-22',due_date:'2027-02-13',tax_amount:126.04,deposit_required:709.40,
   fulfillment_method:'delivery',delivery_address_mode:'custom',delivery_place_name:'Sample Hall',delivery_address:'200 Example Ave, Memphis',
   client_order_details:'Serve at 5:00 PM. Two guests need gluten-free plates.',payment_terms:'50% deposit holds your date. The rest is due 7 days before the event.',payment_methods:'Venmo, Zelle, Cash App or Apple Pay'}],
  invoice_items:[L('Smoked Chicken',45,9.5,'Entree'),L('Pulled Pork',45,8.75,'Entree'),L('Baked Mac & Cheese',45,3.5,'Side dish'),L('Southern Green Beans',45,3,'Side dish'),L('Peach Cobbler Tray',3,48,'Dessert'),L('Delivery, 30 miles',1,35,'Delivery')].map((x,i)=>({...x,id:'l'+i,position:i}))};
 $('app').style.display='grid';$('authBox').style.display='none';
 const policy='Sample wording: cancel 14 or more days before the event for a full deposit refund.';
 window.docs={
  classic(){printInvoice('q',false);const h=$('invoicePrint').innerHTML;return h.replace('<footer>','<section class="garnished-invoice-document-details"><h2>Cancellation Policy</h2><p>'+policy+'</p></section><footer>')},
  garden(){const ln=(d,q,a)=>`<div class="dg-line"><b>${d}</b><small>${q}</small><i></i><em>${a}</em></div>`;
   return `<article class="doc-garden"><div class="dg-brand"><img src="/assets/garnished-circle-transparent.png" alt=""><div><strong>GARNISH.ED</strong><small>CATERING • 901</small></div></div>
   <h1>A Quote for Maya Brooks</h1><p class="dg-sub">Quote 1058 · Issued Dec 22, 2026</p>
   <div class="dg-strip"><div><span>Event</span><strong>Family Reunion</strong></div><div><span>Date</span><strong>Sat, Feb 20, 2027</strong></div><div><span>Guests</span><strong>45</strong></div><div><span>Delivery</span><strong>Sample Hall</strong></div></div>
   <div class="dg-body"><h2>Entrees</h2>${ln('Smoked Chicken','45 × $9.50','$427.50')}${ln('Pulled Pork','45 × $8.75','$393.75')}<h2>Sides</h2>${ln('Baked Mac &amp; Cheese','45 × $3.50','$157.50')}${ln('Southern Green Beans','45 × $3.00','$135.00')}<h2>Dessert &amp; Delivery</h2>${ln('Peach Cobbler Tray','3 × $48.00','$144.00')}${ln('Delivery, 30 miles','','$35.00')}</div>
   <div class="dg-foot"><div><p class="dg-note"><b>Order Details</b>Serve at 5:00 PM. Two guests need gluten-free plates.</p><p class="dg-note"><b>Ways to Pay</b>Venmo, Zelle, Cash App or Apple Pay</p><p class="dg-note"><b>Cancellation Policy</b>${policy}</p></div>
   <div class="dg-pay"><div class="t"><span>Estimated Total</span><strong>$1,418.79</strong></div><div><span>Includes tax</span><span>$126.04</span></div><div><span>50% holds your date</span><span>$709.40</span></div><div><span>Rest due Feb 13</span><span>$709.39</span></div></div></div>
   <p class="dg-sign"><em>Warmly, Justin &amp; the Garnished Team</em><span>(901) 555-0100 · garnishedcatering.com · @garnishedcatering901</span></p></article>`},
  simple(){const r=(q,d,a)=>`<tr><td>${q}</td><td>${d}</td><td>${a}</td></tr>`;
   return `<article class="doc-simple"><div class="ds-top"><div><strong>Garnished Catering</strong><br>(901) 555-0100<br>garnishedcatering.com</div><div><strong>Quote 1058</strong><br>Dec 22, 2026</div></div>
   <div class="ds-big"><span>Estimated total</span><strong>$1,418.79</strong><span>$709.40 holds your date. The rest is due Feb 13, 2027.</span></div>
   <dl class="ds-facts"><dt>Prepared for</dt><dd>Maya Brooks</dd><dt>Event</dt><dd>Brooks Family Reunion, Feb 20, 2027</dd><dt>Delivery</dt><dd>Sample Hall, 200 Example Ave, Memphis</dd><dt>Details</dt><dd>Serve at 5:00 PM. Two guests need gluten-free plates.</dd></dl>
   <table class="ds-items">${r(45,'Smoked Chicken','$427.50')}${r(45,'Pulled Pork','$393.75')}${r(45,'Baked Mac &amp; Cheese','$157.50')}${r(45,'Southern Green Beans','$135.00')}${r(3,'Peach Cobbler Tray','$144.00')}${r(1,'Delivery, 30 miles','$35.00')}</table>
   <div class="ds-sum"><div><span>Subtotal</span><span>$1,292.75</span></div><div><span>Tax</span><span>$126.04</span></div><div class="t"><span>Estimated Total</span><span>$1,418.79</span></div></div>
   <div class="ds-notes"><p><b>Ways to pay</b>Venmo, Zelle, Cash App or Apple Pay</p><p><b>Cancellation policy</b>${policy}</p><p><b>Thank you</b>Warmly, Justin &amp; the Garnished Team</p></div></article>`}};
 window.showDoc=k=>{openModal('Quote Preview','<div class="invoice-screen-frame" style="max-height:none"><div class="invoice-screen-preview">'+docs[k]()+'</div></div>');document.querySelector('.dialog').classList.add('compact-invoice-dialog')};
 window.showBranding=()=>{
  view='settings';render();
  const tabs=[['Business'],['Branding',1],['Emails'],['Food & Prices'],['Team & Client Access'],['My Account']].map(([t,s])=>`<button type="button" class="${s?'selected':''}">${esc(t)}</button>`).join('');
  const sw=[['Herb','#3e552d',1],['Forest','#24473a'],['Olive','#6b6426'],['Plum','#6a3550'],['Slate','#3b5063'],['Custom','conic-gradient(#b5544c,#c09a58,#5c7257,#3b5063,#6a3550,#b5544c)']].map(([n,c,s])=>`<button type="button" aria-pressed="${!!s}"><i style="background:${c}"></i>${n}</button>`).join('');
  const thumb=(b)=>`<svg viewBox="0 0 62 46" aria-hidden="true"><rect width="62" height="46" fill="#fff"/>${b}</svg>`;
  const ln=(y,w,c='#b9c4b3',x=7)=>`<rect x="${x}" y="${y}" width="${w}" height="2" fill="${c}"/>`;
  const T={Classic:thumb('<circle cx="11" cy="9" r="4" fill="#4f6749"/>'+ln(8,14,'#233026',41)+'<path d="M7 16h48M7 17.500h48" stroke="#233026" stroke-width=".6"/><rect x="7" y="21" width="48" height="5" fill="#e8eee2"/>'+ln(29,48)+ln(33,48)+ln(39,16,'#233026',39)),
   Garden:thumb('<path d="M62 0v15C52 15 46 8 45 0z" fill="#8fa585"/>'+ln(7,26,'#233026')+'<rect x="7" y="13" width="48" height="6" rx="2" fill="#e8eee2"/>'+ln(23,48)+ln(27,48)+'<rect x="33" y="32" width="22" height="9" rx="2" fill="#4f6749"/>'),
   Simple:thumb(ln(6,14)+'<rect x="7" y="12" width="27" height="6" fill="#233026"/>'+ln(23,48)+ln(28,48)+ln(33,48)+ln(39,14,'#233026',41))};
  const f=(l,v)=>`<div><label>${l}</label><input value="${v}"></div>`;
  const s=(l,on=1)=>`<label>${l}<input class="brand-switch" type="checkbox" role="switch" ${on?'checked':''}></label>`;
  $('content').innerHTML=header('Settings')+`<div class="tabs settings-tabs">${tabs}</div>
  <div class="brand-page"><div class="panel brand-form">
   <details class="fold" open><summary>Look</summary>
    <div class="brand-logo"><img src="/assets/garnished-circle-transparent.png" alt=""><div class="actions"><button class="btn alt">Change Logo</button></div></div>
    <label>Main Color</label><div class="brand-swatches">${sw}</div><p class="brand-ok">✓ White button text is easy to read on this color</p>
    <label>Heading Style</label><div class="brand-picks"><button aria-pressed="true"><b style="font-family:Cormorant">Your Quote</b><small>Soft</small></button><button><b style="font-family:'Libre Baskerville';font-size:15px;line-height:1.65">Your Quote</b><small>Bookish</small></button><button><b style="font-family:Montserrat;font-weight:600;font-size:15px;line-height:1.65">Your Quote</b><small>Modern</small></button></div></details>
   <details class="fold" open><summary>Quote &amp; Invoice Layout</summary>
    <div class="brand-picks">${Object.keys(T).map((k,i)=>`<button aria-pressed="${!i}">${T[k]}<small>${k}</small></button>`).join('')}</div>
    <div class="brand-shows">${s('Logo')}${s('Price of Each Item')}${s('Food Categories')}${s('Order Details')}${s('Deposit and Due Dates')}${s('Ways to Pay')}${s('Payment History')}${s('Cancellation Policy')}${s('Sign-Off')}${s('Social Links',0)}</div></details>
   <details class="fold" ${innerWidth>600?"open":""}><summary>Contact &amp; Sign-Off</summary><div class="formgrid">${f('Phone','(901) 555-0100')}${f('Website','garnishedcatering.com')}${f('Instagram','@garnishedcatering901')}${f('Facebook','garnishedcatering901')}<div class="full"><label>Sign-Off</label><input value="Warmly, Justin &amp; the Garnished Team"></div></div></details>
   <div class="brand-save"><button class="btn">Save Branding</button><button class="btn alt">Undo Changes</button></div></div>
  <div class="panel brand-view" style="--b:#3e552d;--h:400 28px Cormorant"><div class="brand-view-tabs"><button aria-pressed="true">Email</button><button>Quote</button><button>Invoice</button><button>Receipt</button></div>
   <div class="mail"><div class="mail-top"><img src="/assets/garnished-circle-transparent.png" alt=""><div><strong>GARNISH.ED</strong><small>CATERING • 901</small></div></div>
   <div class="mail-in"><h3>Your Quote Is Ready</h3><p>Hi Maya, here’s your quote for the Brooks Family Reunion.</p><div class="mail-facts"><div><span>Event</span><b>Sat, Feb 20, 2027</b></div><div><span>Total</span><b>$1,418.79</b></div><div><span>Holds your date</span><b>$709.40</b></div></div><span class="mail-btn">View My Quote</span><p style="margin:0">Warmly,<br>Justin &amp; the Garnished Team</p></div>
   <div class="mail-foot">(901) 555-0100 · garnishedcatering.com<br><a>Instagram</a> · <a>Facebook</a></div></div><button class="brand-more">Show Full Preview</button></div></div>`;
 };
}
