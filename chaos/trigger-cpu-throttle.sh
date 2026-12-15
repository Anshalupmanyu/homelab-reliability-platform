#!/usr/bin/env bash
set -euo pipefail

API_URL="${API_URL:-http://127.0.0.1:8000}"
COUNT="${1:-4}"

echo "Sending $COUNT cpu_spike jobs (duration=20s) to $API_URL..."
for i in $(seq 1 "$COUNT"); do
  curl -s -X POST "$API_URL/jobs" \
    -H "Content-Type: application/json" \
    -d '{"task": "cpu_spike", "duration": 20}'
  echo ""
done
