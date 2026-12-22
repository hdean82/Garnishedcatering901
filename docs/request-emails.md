# Quote request emails

`submit-garnished-inquiry` saves the request first, then sends an alert to garnishedcatering@gmail.com and a confirmation to the customer. An email failure never affects the saved request.

**Status: written and tested, not deployed.** To switch on:

1. Compare the deployed `submit-garnished-inquiry` with this repository, then deploy it with its current JWT setting.
2. Verify garnishedcatering.com as a sending domain in Resend. Set `RESEND_API_KEY` and `GARNISHED_FROM_EMAIL` as Supabase function secrets.
3. Deploy `garnished-daily-reminders`, set `GARNISHED_REMINDER_JOB_SECRET`, and schedule it hourly from Supabase (`pg_cron`). The GitHub schedule runs hours late, so it is not dependable for a morning email.
4. Update the "isn't switched on yet" wording in Studio settings.

Check with `node scripts/test-request-emails.mjs` (nothing is sent).
