#!/usr/bin/env bash
# Records replicas and CPU utilization of both autoscalers every 5 seconds as CSV.
echo "time,frontend_replicas,frontend_cpu_percent,product_replicas,product_cpu_percent"
while true; do
  kubectl -n microstore get hpa frontend product-service -o json | jq -r --arg t "$(date +%T)" \
    '[$t] + [.items[] | .status.currentReplicas, (.status.currentMetrics[0].resource.current.averageUtilization // "")] | @csv' | tr -d '"'
  sleep 5
done
