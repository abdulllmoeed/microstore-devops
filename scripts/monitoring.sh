#!/usr/bin/env bash
# Deploys Prometheus and Grafana and checks that metrics really arrive.
set -euo pipefail
cd "$(dirname "$0")/.."
kubectl create namespace monitoring --dry-run=client -o yaml | kubectl apply -f -
if ! kubectl -n monitoring get secret grafana >/dev/null 2>&1; then
  kubectl -n monitoring create secret generic grafana --from-file=admin-password=<(openssl rand -hex 16 | tr -d '\n')
fi
kubectl apply -k k8s/monitoring
for name in kube-state-metrics prometheus grafana; do
  kubectl -n monitoring rollout status "deployment/$name" --timeout=300s
done

prometheus="http://$(minikube ip):30090"; grafana="http://$(minikube ip):30300"
query() { curl -fsS --get "$prometheus/api/v1/query" --data-urlencode "query=$1" | jq -r '.data.result | length'; }
check() {
  for _ in $(seq 24); do
    [ "$(query "$2")" -gt 0 ] && { echo "OK: $1"; return; }
    sleep 5
  done
  echo "No data: $1"; exit 1
}
curl -s -o /dev/null "http://$(minikube ip):30080/"
check "application metrics" 'http_requests_total{service="frontend"}'
check "pod CPU and memory" 'container_memory_working_set_bytes{namespace="microstore"}'
check "replica counts" 'kube_deployment_status_replicas_available{namespace="microstore"}'
check "container restarts" 'kube_pod_container_status_restarts_total{namespace="microstore"}'
curl -fsS "$prometheus/api/v1/targets?state=active" | jq -r '.data.activeTargets[] | "\(.labels.job)\t\(.labels.pod // .labels.instance)\t\(.health)"' | sort
curl -fsS "$grafana/api/datasources/uid/prometheus/health" | jq -r '"Grafana data source: " + .message'
curl -fsS "$grafana/api/dashboards/uid/microstore" | jq -r '"Grafana dashboard: " + .dashboard.title'
