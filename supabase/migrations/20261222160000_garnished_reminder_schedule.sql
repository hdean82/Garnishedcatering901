-- Calls the daily reminder function hourly; the function sends at most once a day, at the chosen local hour.
-- The bearer secret lives in Supabase Vault as garnished_reminder_job_secret (never in this file).
create extension if not exists pg_cron;
create extension if not exists pg_net;
select cron.schedule('garnished-daily-reminders', '2 * * * *', $$
  select net.http_post(
    url := 'https://vufrlkxftvpouhsqlmpb.supabase.co/functions/v1/garnished-daily-reminders',
    headers := jsonb_build_object('Content-Type', 'application/json', 'Authorization',
      'Bearer ' || (select decrypted_secret from vault.decrypted_secrets where name = 'garnished_reminder_job_secret')),
    body := '{}'::jsonb,
    timeout_milliseconds := 20000)
$$);
