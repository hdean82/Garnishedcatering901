#!/usr/bin/env bash
# Tests the money migration on a throwaway local Postgres with fictional records. Never touches the real database.
set -euo pipefail
cd "$(dirname "$0")/.."
bin=$(ls -d /usr/lib/postgresql/*/bin | sort -V | tail -1); tmp=$(mktemp -d)
run() { if [ "$(id -u)" = 0 ]; then runuser -u postgres -- "$@"; else "$@"; fi; }
[ "$(id -u)" = 0 ] && chown postgres "$tmp"
trap 'run "$bin/pg_ctl" -D "$tmp/db" -m immediate stop >/dev/null 2>&1 || true; rm -rf "$tmp"' EXIT
run "$bin/initdb" -D "$tmp/db" -A trust -U postgres >/dev/null
run "$bin/pg_ctl" -D "$tmp/db" -o "-k $tmp -c listen_addresses=" -w start >/dev/null
sql() { PGOPTIONS="-c client_min_messages=warning" psql -h "$tmp" -U postgres -X -q -v ON_ERROR_STOP=1 "$@"; }
sql -f scripts/money-database-base.sql
sql < supabase/migrations/20261222220000_garnished_money.sql
sql < supabase/migrations/20261222220000_garnished_money.sql # Safe to run twice.
sql < supabase/migrations/20261222230000_garnished_fix_client_approval.sql
sql < supabase/migrations/20261223180000_garnished_paid_status_follows_money.sql
sql < supabase/migrations/20261223180000_garnished_paid_status_follows_money.sql
sql < supabase/migrations/20261223200000_garnished_reapproval.sql
sql < supabase/migrations/20261223200000_garnished_reapproval.sql
sql < supabase/migrations/20261223210000_garnished_approve_again_email.sql
sql < supabase/migrations/20261223210000_garnished_approve_again_email.sql
sql < supabase/migrations/20261223220000_garnished_quote_links.sql
sql < supabase/migrations/20261223220000_garnished_quote_links.sql
sql < supabase/migrations/20261223230000_garnished_code_in_email.sql
sql < supabase/migrations/20261223230000_garnished_code_in_email.sql
sql < supabase/migrations/20261223234500_garnished_account_approval_seen.sql
sql < supabase/migrations/20261223234500_garnished_account_approval_seen.sql
sql < supabase/migrations/20261223235500_garnished_invoice_ready_email.sql
sql < supabase/migrations/20261223235500_garnished_invoice_ready_email.sql
sql < supabase/migrations/20261224000500_garnished_new_message_email.sql
sql < supabase/migrations/20261224000500_garnished_new_message_email.sql
sql < supabase/migrations/20261224011500_garnished_event_setup_time.sql
sql < supabase/migrations/20261224011500_garnished_event_setup_time.sql
sql < supabase/migrations/20261224030000_garnished_copy_client_link.sql
sql < supabase/migrations/20261224030000_garnished_copy_client_link.sql
sql -o /dev/null -f scripts/money-database-checks.sql
sql -o /dev/null -f scripts/quote-link-database-checks.sql
echo "Money database checks passed"
