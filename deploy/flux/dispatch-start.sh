#!/usr/bin/env bash
# Root `yarn start`: Flux Orbit always sets APP_PORT and may ignore its own run-command field,
# so production goes through deploy/flux/start.sh; local development keeps the upstream dev command.
set -euo pipefail
cd "$(dirname "$0")/../.."
if [ -n "${APP_PORT:-}" ]; then
  exec bash deploy/flux/start.sh
fi
exec npx concurrently --kill-others 'npx nx run-many -t start -p twenty-server twenty-front' 'npx wait-on tcp:3000 && npx nx run twenty-server:worker'
