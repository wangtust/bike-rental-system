#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if ! sudo -n docker compose --env-file .env.oceanbase -f compose.experiments.yml up -d; then
  echo 'Cannot start OceanBase container. Run the compose command with Docker access.'
  exit 1
fi
cp .env.oceanbase .env
chmod 600 .env
exec bash start_ob_local.sh
