#!/usr/bin/env bash
# Kills one application pod without warning and shows that Kubernetes replaces it
# while the application keeps answering.
set -euo pipefail
cd "$(dirname "$0")/.."
service=${1:-product-service}
log=$(mktemp)
scripts/probe.sh "http://$(minikube ip):30080/" > "$log" &
probe=$!
trap 'kill $probe 2>/dev/null || true; rm -f "$log"' EXIT
sleep 3

pods() { kubectl -n microstore get pods -l "app=$service" "$@"; }
echo "Before:"; pods
victim=$(pods --field-selector=status.phase=Running -o jsonpath='{.items[0].metadata.name}')
started=$(date +%s)
kubectl -n microstore delete pod "$victim" --grace-period=0 --force 2>/dev/null
echo "Right after killing $victim:"; pods
kubectl -n microstore rollout status "deployment/$service" --timeout=120s
echo "Recovered in $(( $(date +%s) - started )) s:"; pods
sleep 3
kill $probe; wait $probe 2>/dev/null || true
awk '{n[$2]++; t++} END {printf "Requests during the failure: %d", t; for (c in n) printf ", HTTP %s: %d", c, n[c]; print ""}' "$log"
curl -fsS -o /dev/null -w 'Application after recovery: HTTP %{http_code}\n' "http://$(minikube ip):30080/"
