#!/usr/bin/env bash
# Usage: experiments/burst.sh <label> [runs]
# Sends 240 users at once to an idle application and measures how long the frontend
# autoscaler needs to ask for its maximum of 5 replicas.
set -euo pipefail
cd "$(dirname "$0")/.."
hpa() { kubectl -n microstore get hpa "$1" -o jsonpath="{.status.$2}"; }
mkdir -p experiments/results
for run in $(seq "${2:-2}"); do
  until [ "$(hpa frontend currentReplicas)$(hpa product-service currentReplicas)" = 22 ]; do sleep 5; done
  sleep 15
  started=$(date +%s)
  experiments/load.sh "$1-run$run" 240 90 & load=$!
  until [ "$(hpa frontend desiredReplicas)" = 5 ]; do
    [ $(( $(date +%s) - started )) -gt 120 ] && break; sleep 1
  done
  echo "$1,$run,$(( $(date +%s) - started ))" | tee -a experiments/results/burst.csv
  wait $load
done
