# Branding, document layouts and email wording

**Settings > Branding** (owner only) sets the logo, main color, heading style, layout, switches, contact details and sign-off for emails, quotes, invoices and receipts. Until it is saved (`businesses.branding` is null), everything keeps the original look; an older `accent_color` alone is ignored.

- Layouts: Classic (default, the original), Garden and Simple. The choice applies to every document, old ones included, and to the client's printed copy. Saved approvals and their accepted terms never change.
- The cancellation policy comes from Settings > Business and shows on all documents and in the client area. It is not part of the approval snapshot.
- The logo is shrunk in the browser and stored in the public `garnished-branding` bucket under the business id. Old logos are kept so emails already sent still show them.

**Settings > Emails** edits 15 emails. A row in `garnished_email_templates` holds the owner's wording; no row means the original, so Reset deletes the row. The owner's new-request alert has fixed wording.

- `supabase/functions/_shared/garnished-email.js` builds every email. `index.html` has an exact copy for previews. Change both together; `scripts/test-request-emails.mjs` fails if they differ.
- The eleven customer emails go out only after Preview > Send (from Share & Email on a draft, Send Reminder, Email the Receipt, Write the Email under "Waiting for a new approval", or a quote or invoice > More > Send an Email), through `send-garnished-email` (owner only). It looks up the customer's address itself, refuses emails that don't fit the order, allows 100 a day, blocks a repeat within two minutes and records each send in `garnished_email_log`. One exception: `garnished-quote-link` sends "Order Approved" by itself when a client approves.
- A client without an account gets a private seven-day invitation link; others go to their sign-in.
- Send Me a Test goes only to the signed-in owner, with a made-up order and "Test:" in the subject.
- The balance is due 7 days before the event, in the business's time zone.

Functions are deployed as a one-line import of `index.ts` at an exact commit on GitHub, so what runs is what was tested. To update one, push first, then redeploy with the new commit id. Keep "verify JWT" off for `submit-garnished-inquiry` and `garnished-daily-reminders`, and on for the rest.

The client invite's earlier design ("Good food. Beautifully gathered.") was live but not in the repo; it is kept in commit d6992fa.
