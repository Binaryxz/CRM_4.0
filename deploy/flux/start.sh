#!/usr/bin/env bash
# Starts Twenty (API + front) and the background worker in the same container.
# Same steps as packages/twenty-docker/twenty/entrypoint.sh, without needing psql.
set -euo pipefail
cd "$(dirname "$0")/../../packages/twenty-server"

# Optional overrides written on the node itself (Flux Shell), for when the app
# spec cannot be updated (Flux rate-limits spec updates). One KEY=value per line,
# no quotes; values are taken literally, so URLs with & or ? are safe.
OVERRIDE_FILE="${OVERRIDE_FILE:-/app/vendas-soberana.env}"
if [ -f "$OVERRIDE_FILE" ]; then
  while IFS= read -r line || [ -n "$line" ]; do
    line="${line%$'\r'}"
    case "$line" in ''|'#'*) continue ;; esac
    key="${line%%=*}"
    value="${line#*=}"
    export "$key=$value"
  done < "$OVERRIDE_FILE"
  echo "Loaded overrides from $OVERRIDE_FILE"
fi

# Data sovereignty: nothing leaves the server unless explicitly turned back on.
# TELEMETRY_ENABLED sends sign-up events to twenty-telemetry.com and
# ALLOW_REQUESTS_TO_TWENTY_ICONS makes browsers fetch company logos (leaking
# customer domains) from twenty-icons.com; both default to on upstream.
export TELEMETRY_ENABLED="${TELEMETRY_ENABLED:-false}"
export ALLOW_REQUESTS_TO_TWENTY_ICONS="${ALLOW_REQUESTS_TO_TWENTY_ICONS:-false}"
export ANALYTICS_ENABLED="${ANALYTICS_ENABLED:-false}"
export SUPPORT_DRIVER="${SUPPORT_DRIVER:-NONE}"
export IS_BILLING_ENABLED="${IS_BILLING_ENABLED:-false}"

# Flux reserves REDIS_URL for its own managed Redis, so our own Redis comes in as TWENTY_REDIS_URL.
if [ -n "${TWENTY_REDIS_URL:-}" ]; then
  export REDIS_URL="$TWENTY_REDIS_URL"
fi

# Tolerate a value pasted straight from Redis Cloud's "redis-cli -u <url>" snippet, quotes or spaces.
REDIS_URL="$(printf '%s' "${REDIS_URL:-}" | sed -E 's/^[[:space:]]*(redis-cli[[:space:]]+)?(-u[[:space:]]+)?//; s/[[:space:]]+$//; s/^["'"'"']//; s/["'"'"']$//')"
export REDIS_URL

case "${REDIS_URL:-}" in
  redis://*|rediss://*) ;;
  *)
    echo "REDIS_URL must start with redis:// or rediss:// (set TWENTY_REDIS_URL to the full Redis Cloud URL); got a value starting with: ${REDIS_URL:0:10}" >&2
    exit 1
    ;;
esac

for variable in PG_DATABASE_URL REDIS_URL SERVER_URL ENCRYPTION_KEY; do
  if [ -z "${!variable:-}" ]; then
    echo "Missing required environment variable: $variable" >&2
    exit 1
  fi
done

export NODE_ENV=production

# The database (Neon) is far from the Flux node, so each query pays ~100+ ms of
# network latency. Twenty's defaults (10 connections, 10 s query timeout) let a
# bulk action exhaust the pool and fail health checks; give it more headroom.
export PG_POOL_MAX_CONNECTIONS="${PG_POOL_MAX_CONNECTIONS:-20}"
export PG_DATABASE_PRIMARY_TIMEOUT_MS="${PG_DATABASE_PRIMARY_TIMEOUT_MS:-60000}"
export PG_DATABASE_REPLICA_TIMEOUT_MS="${PG_DATABASE_REPLICA_TIMEOUT_MS:-60000}"
export NODE_PORT="${APP_PORT:-3000}"

if [ "${DISABLE_DB_MIGRATIONS:-false}" != "true" ]; then
  # A connection that never answers (database suspended, IP not allowed) used to
  # hang here forever with nothing in the log; give up after 20 s and say why.
  db_host=$(node -e "try { console.log(new URL(process.env.PG_DATABASE_URL).host) } catch (error) { console.log('invalid PG_DATABASE_URL') }")
  echo "Checking database connection to $db_host"
  has_schema=$(node -e "
    const { Client } = require('pg');
    const client = new Client({ connectionString: process.env.PG_DATABASE_URL, connectionTimeoutMillis: 20000, query_timeout: 20000 });
    client.connect()
      .then(() => client.query(\"SELECT to_regclass('core.workspace') IS NOT NULL AS exists\"))
      .then((result) => { console.log(result.rows[0].exists ? 't' : 'f'); return client.end(); })
      .catch((error) => { console.error('Database connection failed: ' + error.message); process.exit(1); });
  ")
  echo "Database reachable (core schema present: $has_schema)"
  if [ "$has_schema" = "f" ]; then
    # Checks a core table, not just the schema, so a first run interrupted mid-setup is retried.
    echo "Database not initialized, running initial setup"
    yarn database:init:prod
  fi
  echo "Running upgrade commands"
  yarn command:prod cache:flush || echo "Warning: cache flush failed"
  yarn command:prod upgrade || echo "Warning: upgrade finished with errors"
  yarn command:prod cache:flush || echo "Warning: cache flush failed"
fi

if [ "${DISABLE_CRON_JOBS_REGISTRATION:-false}" != "true" ]; then
  yarn command:prod cron:register:all || echo "Warning: cron registration failed"
fi

# Worker runs in background; if it dies the container restarts with the server.
node dist/queue-worker/queue-worker &
worker_pid=$!
trap 'kill $worker_pid 2>/dev/null || true' EXIT

echo "Starting server and worker"
node dist/main &
server_pid=$!
wait -n $worker_pid $server_pid
exit 1
