# Money: tabs, reminders, receipts and food groups

- **Tabs** (Quotes & Invoices) are worked out from approval and recorded payments by `moneyTab`, not from the saved status: Drafts; Waiting (quote with no approval or payment); Deposit Due (under 50% paid); Balance Due (50% or more); Paid. Search covers every tab, and Void is a link under the list.
- **Turn Into Invoice** calls `garnished_turn_into_invoice` (owner and managers). It changes the same record, so the number, food, messages, payments and approval stay. The rest is due 7 days before the event, or today when the event is closer. No email is sent.
- **Home**: an approved quote leaves Quotes and counts in Payments Due for its deposit, with a Do Next line until 50% is in.
- **Send Reminder** (owner only) opens the right email to look over: Quote, Deposit or Balance Reminder. Nothing sends until Send is tapped.
- **Expiration**: `invoices.expires_on`, quotes only; blank means no limit. New quotes start at 14 days. The last day counts, in the business's time zone. The database refuses approval after that until the date is extended. An approved quote never expires.
- **Payments**: Venmo, Zelle, Cash App or Apple Pay, with the date received. A database trigger marks a shared invoice Partially Paid or Paid. Quotes, drafts and void invoices keep their status, and older records were not changed.
- **Receipts**: one per payment, numbered by the order payments were recorded (1058-1, 1058-2), with the date received and then the id breaking ties. `garnished_email_log.payment_id` notes which one was emailed.
- **Food Groups** (Settings > Food & Prices, owner and managers): `garnished_food_groups` holds food names and categories, never prices. Prices are typed on each quote and start empty; 0 means included.

Migration: `supabase/migrations/20261222220000_garnished_money.sql`.

Tests: `scripts/test-money-database.sh` (throwaway local Postgres), `scripts/test-request-emails.mjs`, and `check_money` in `scripts/test-studio.py`. All use made-up records and send nothing.

Release order: migration, then the `send-garnished-email` and `garnished-client-portal-data` functions, then the website.

- **Follow-ups**: "Waiting for a new approval" has Write the Email (owner; Approve Again email). An order without an event date has Add to Calendar with the requested date filled in. Home lists new approvals, requested dates not on the calendar and receipts not emailed. Migration: `supabase/migrations/20261223210000_garnished_approve_again_email.sql`; release order as above.

## Fixed Dec 22, 2026: client approval

An older trigger (`garnished_approved_order_calendar`) set events to a status the database does not allow, so every client approval was undone. `supabase/migrations/20261222230000_garnished_fix_client_approval.sql` removed it. Approving marks the event Quoted; 50% paid makes it Confirmed.

## Live test account

The live database has a pretend business, "TEST Garnished (not real)", with one owner and one client sign-in. They can't see the real business, and their emails go to Resend's test inbox. The password is not stored anywhere in this repo; set a new random one when a test needs it. Never test with the real business or real customers, and never add the test sign-ins to it. The network must allow the Supabase project host (the Garnished Catering cloud environment does).

- **Paid Follows the Money**: added food or a removed payment takes a paid invoice back to Partially Paid or Sent (`supabase/migrations/20261223180000_garnished_paid_status_follows_money.sql`).
