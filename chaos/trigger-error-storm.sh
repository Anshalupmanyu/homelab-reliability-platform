#!/usr/bin/env bash
set -euo pipefail

API_URL="${API_URL:-http://127.0.0.1:8000}"
COUNT="${1:-15}"

echo "Sending $COUNT error jobs to $API_URL..."
for i in $(seq 1 "$COUNT"); do
  curl -s -X POST "$API_URL/jobs" \
    -H "Content-Type: application/json" \
    -d '{"task": "error", "duration": 1}'
  echo ""
  sleep 0.5
done
