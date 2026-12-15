#!/usr/bin/env bash
set -euo pipefail

export KUBECONFIG="${KUBECONFIG:-$HOME/.kube/k3s.yaml}"
API_URL="${API_URL:-http://127.0.0.1:8000}"
OUTAGE_SECONDS="${1:-75}"

echo "Scaling Redis to 0 replicas in namespace apps..."
kubectl scale deployment/redis -n apps --replicas=0

echo "Sending POST /jobs traffic for ${OUTAGE_SECONDS}s to trigger 503s..."
end=$((SECONDS + OUTAGE_SECONDS))
while [ $SECONDS -lt $end ]; do
  curl -s -o /dev/null -w "HTTP %{http_code}\n" -X POST "$API_URL/jobs" \
    -H "Content-Type: application/json" \
    -d '{"task": "compute", "duration": 1}' || true
  sleep 2
done

echo "Restoring Redis to 1 replica..."
kubectl scale deployment/redis -n apps --replicas=1
kubectl rollout status deployment/redis -n apps --timeout=60s
