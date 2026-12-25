#!/usr/bin/env bash
# Compares one fixed replica with autoscaling at three load levels (about 10 minutes).
# Results: results/summary.csv (response times) and results/replicas.csv (replicas and CPU).
set -euo pipefail
cd "$(dirname "$0")/.."
ns="kubectl -n microstore"
restore() { kubectl apply -f k8s/app/hpa.yaml >/dev/null; kill "${watcher:-}" 2>/dev/null || true; }
trap restore EXIT
mkdir -p experiments/results
rm -f experiments/results/summary.csv

echo "== Before scaling: one replica, autoscaling off"
$ns delete hpa frontend product-service --ignore-not-found
$ns scale deployment frontend product-service --replicas=1
$ns wait --for=jsonpath='{.status.replicas}'=1 deployment/frontend deployment/product-service --timeout=90s
sleep 10
for users in 40 120 240; do experiments/load.sh one-replica "$users" 60; done

echo "== Autoscaling on, load rising in steps"
kubectl apply -f k8s/app/hpa.yaml
$ns wait --for=jsonpath='{.status.readyReplicas}'=2 deployment/frontend deployment/product-service --timeout=120s
experiments/watch.sh > experiments/results/replicas.csv & watcher=$!
sleep 60
experiments/load.sh ramp 40 90
experiments/load.sh ramp 120 90
experiments/load.sh ramp 240 150

echo "== After scaling: same load, replicas already added"
$ns get hpa
experiments/load.sh scaled 240 60
experiments/load.sh scaled 120 60
experiments/load.sh scaled 40 60
$ns get hpa
echo "== Load removed, waiting for scale-down"
sleep 150
$ns get hpa
