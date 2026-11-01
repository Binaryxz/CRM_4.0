#!/usr/bin/env bash
# Production build for Flux "Deploy with Git" (Orbit).
# Mirrors packages/twenty-docker/twenty/Dockerfile: server build + front build served by the server.
set -euo pipefail
cd "$(dirname "$0")/../.."

corepack enable >/dev/null 2>&1 || true
yarn install --immutable

npx nx run twenty-server:lingui:extract
npx nx run twenty-server:lingui:compile
npx nx run twenty-emails:lingui:extract
npx nx run twenty-emails:lingui:compile
npx nx run twenty-server:build

# No twenty-front lingui:extract here: it runs with --overwrite and would reset the
# Vendas Soberana branding we keep in the en.po translations. The catalogs in the
# repo are already extracted, so compiling them is enough.
npx nx run twenty-front:lingui:compile
NODE_OPTIONS="--max-old-space-size=8192" npx nx build twenty-front

rm -rf packages/twenty-server/dist/front
cp -r packages/twenty-front/build packages/twenty-server/dist/front
echo "Twenty build finished"
