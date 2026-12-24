# Garnished Catering invoice previews, client messages and approvals

## Invoice and quote previews
- Single compact botanical Garnished logo (49px), correctly sized wordmark.
- Four concise columns: Description, Qty, Unit Price, Amount.
- One lightweight divider between food rows, smaller padding.
- Quotes and invoices use **Order details for the customer** for the portal, the Studio print preview, and PDFs printed from either location. An empty field omits the section.
- **Studio notes (team only)** holds the inquiry details. Older service notes remain readable in the Studio editor. Neither field is copied into new approval snapshots.
- Existing payment terms and payment methods remain separate from Order Details.
- Deploy this change in order. Apply the `garnished_customer_order_details` migration, deploy the `garnished-client-portal-data` Edge Function using its existing settings, then release the website.
- The same template supports PDF print and team preview, including the quote/invoice distinction.

## Customer portal and email access
- Existing client portal: `https://garnishedcatering.com/?client=1`.
- Invoices and quotes marked customer-visible are displayed only to clients with `garnished_client_access` to the matching customer.
- Owner action in the invoice preview or Team Studio → Client reviews: **Email client portal link**. Explicit confirmation is required. Sends an invitation email referencing the shared quote or invoice; the link opens the client's secure portal on the Quotes & Invoices tab.
- On a draft, the owner taps **Share & Email**, looks over the Quote Ready or Invoice Ready email, then taps Share & Send. It becomes visible first, then the email goes out. If the email fails it stays shared, and Email Quote is the next button. More has Mark Sent, which shares it without an email. Managers can only share.
- No emails are sent merely by creating/editing an invoice, saving a reply, or changing a quote.
- New or pending client invitations follow existing security and spam limits; a pending invitation may require the owner to copy the existing link from Team access.

## Client review
- Client opens quote/invoice, sees an itemized total and can submit a message to the Garnished team.
- Each client message emails the business once, with the message and a button that opens the conversation (`/?team=1&reply=ORDER`). One person's messages send at most 10 alerts a day.
- An owner or manager taps **Send Reply** and the client is emailed the saved "New Message" email with their private link. Each reply is emailed once (the message id is the email log request id). Without an email on file, or on a draft, the reply is only saved.
- Reserved test addresses (such as `example.com` or `.invalid`) are never emailed about messages, and the Studio shows "a test address" instead of the address.
- Both message emails share one design: crest, message box, contact footer. Phone and website come from Settings > Branding, or (901) 482-3096 and garnishedcatering.com while those are blank.
- Signed-in messages are saved first, then `garnished-message-email` (verify JWT on) sends the email. A failed email never loses a message. Private links do this inside `garnished-quote-link`.
- Approval button is available for customer-visible, non-paid quotes or invoices only, and only once business owner has entered terms in **Business Settings → Client approval terms & conditions**.
- Client must check explicit terms acceptance and confirm approval. Backend verifies signed-in and email-verified account ownership, shared invoice/customer association, non-empty live terms, and current invoice status.
- Approval transaction snapshots the document details, line items, payment records and exact terms, along with the user's account email and timestamp. Snapshot remains fixed even if the current invoice is changed later; later edits are not covered by the previous approval.
- Quotes do not count as outstanding invoice balance on client dashboard.
- The user must supply and review their own legal terms before enabling client approval. No legal terms are invented or prefilled.

## Safety and tests
- No real customer invitations, approvals, invoice edits or messages were initiated as part of setup.
- RLS restricts approval history and conversations to authorized clients and Garnished owners/managers. Backend RPC is executable only by authenticated users and checks access before writing.
- Database migration and Edge Functions are deployed; the web UI must be deployed and tested on mobile Safari/desktop with a fictional customer.
- Future: add formal quote-to-invoice revision conversion, email update alerts and version-aware reapproval if desired. These are not part of this first release.

## Private quote links (no account needed)
- Every quote and invoice email links to `/?client=1&quote=CODE`, which opens that one order without signing in.
- The quote email also prints a 6-digit approval code. Approving needs first and last name, that code and the terms box. There is no second email.
- The code stays the same for that order and recipient. Ten wrong tries lock it until the email is sent again. Anyone the email is forwarded to has both the link and the code.
- An approval is refused if food, price or terms changed after the page was opened, from a link or a signed-in account (`garnished_approve_invoice_seen`).
- Clients see the event date and guest count. An unpaid invoice shows Payment Overdue after the later of its due date and 7 days before the event.
- When a client approves through their link, the business's email address gets an alert with name, number, total and a button that opens that order in the Studio. Signed-in client accounts approve through the same function (`approve_account`) and send the same alert.
- Approving a quote or invoice, from the link or a signed-in account, also emails the client the saved "Order Approved" email, once per approval (the approval id is the email log request id). Not sent after the event, or when the deposit is already in.
- A link works while the quote is good plus 30 days, or 90 days after it was last emailed. The owner can turn it off under More. It also stops if the customer's email changes.
- Accounts are optional and still work.
- Release order: migrations `20261223220000_garnished_quote_links.sql` and `20261223230000_garnished_code_in_email.sql`, functions `garnished-quote-link` (no JWT check) and `send-garnished-email`, then the website.
- **Copy Link** (owner or manager, shared orders only) gives the client's private link through `garnished_copy_client_link`. It never returns the approval code, which only travels in the client's email.
