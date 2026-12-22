# Deposits (no card checkout)

Same rules as Sprinkle Me Silly, set by Heather on Dec 22 2026:
- Customers choose: pay a 50% deposit or pay in full.
- Paying at least 50% holds the date. Justin records the payment by hand (Record Payment); a database trigger then sets the event to Confirmed and the request to Booked. It never un-books.
- The rest is due 7 days before the event.
- Ways to pay: Venmo, Zelle, Cash App, Apple Pay only. No Stripe or Square for now (still deciding).

Where things live:
- Settings > Quotes & Invoices: Venmo Username, Zelle Phone or Email, Cash App $Cashtag, Apple Pay Phone or Email (businesses.pay_* columns). Empty fields are hidden from customers.
- Customer portal: a "How to Pay" box shows on an approved quote or invoice that still has a balance.
- Client approval no longer books the date by itself; it marks the event Quoted until 50% is in.
- Migration: supabase/migrations/20261222190000_garnished_deposit_payment_details.sql. Edge function garnished-client-portal-data now also returns the pay details and event date.
- Dec 22: details saved from Heather's screenshots: Venmo @garnishedcatering901, Cash App $garnishedcatering901, Zelle and Apple Pay (901) 482-3096. Each row has Open (Venmo, Cash App, Messages for Apple Cash) and Copy buttons for people who can't scan; "Scan a Code Instead" shows the Venmo, Cash App and Zelle codes (assets/pay-*.png, cropped from Justin's own app codes, bank details left out).
