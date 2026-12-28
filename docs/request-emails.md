# Garnished emails

Sent through Resend from hello@garnishedcatering.com, using the Supabase function secrets `RESEND_API_KEY` (send-only, this domain only) and `GARNISHED_FROM_EMAIL`.

- **Quote requests:** `submit-garnished-inquiry` saves the request first, then alerts garnishedcatering@gmail.com and confirms to the customer (at most one confirmation per address per day). An email failure never affects the saved request.
- **New Year's special orders:** same function, with `new_years_order` (four quantities). Items, prices, pickup days and the Dec 30, 8 PM Central cutoff are checked on the server; keep them in step with `index.html`. Both emails list the order.
- **Copies of alerts:** addresses in the private table `garnished_alert_copies` also get new orders, quote requests, client messages and approvals. The addresses stay out of this public repo.
- **Daily reminder:** `garnished-daily-reminders` is called hourly by `pg_cron`. It sends at most once a day, from the hour chosen in Studio settings, and only when something is due.

Wording, branding and the emails sent by hand are covered in [branding-and-emails.md](branding-and-emails.md).

Check with `node scripts/test-request-emails.mjs` (nothing is sent).
