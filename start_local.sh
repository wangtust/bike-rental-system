#!/usr/bin/env bash
# Start the local OceanBase Database and application.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec bash "$ROOT/scripts/start_course.sh"
