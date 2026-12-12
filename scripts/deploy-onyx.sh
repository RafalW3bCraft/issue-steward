#!/usr/bin/env bash
set -euo pipefail
exec "$(dirname "$0")/deploy.sh" onyx-1 "${1:-simulate}"
