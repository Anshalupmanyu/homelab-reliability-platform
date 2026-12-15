#!/usr/bin/env bash
set -euo pipefail

API_URL="${API_URL:-http://127.0.0.1:8000}"

echo "Triggering memory_leak job against $API_URL (expected to OOMKill worker pod in k3s)..."
curl -s -X POST "$API_URL/jobs" \
  -H "Content-Type: application/json" \
  -d '{"task": "memory_leak", "duration": 5}'
echo ""
