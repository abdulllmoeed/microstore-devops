#!/usr/bin/env bash
# Removes everything the pipeline created: Kubernetes resources, stored data, containers, images.
set -uo pipefail
kubectl delete namespace microstore monitoring --ignore-not-found --timeout=180s
kubectl delete pv microstore-postgres --ignore-not-found --timeout=60s
kubectl delete clusterrole,clusterrolebinding microstore-monitoring --ignore-not-found
minikube ssh -- sudo rm -rf /data/microstore-postgres
minikube image ls | grep '/microstore-' | xargs -r minikube image rm

# Only this application's containers and images; Minikube itself keeps running.
docker ps -aq --filter 'name=^functional-' | xargs -r docker rm -f
docker images -q --filter 'reference=*/microstore-*' | sort -u | xargs -r docker rmi -f

echo "Left over (every line should be empty):"
echo "  namespaces: $(kubectl get ns -o name | grep -E 'microstore|monitoring' | xargs)"
echo "  volumes:    $(kubectl get pv -o name | grep microstore | xargs)"
echo "  containers: $(docker ps -aq --filter 'name=^functional-' | xargs)"
echo "  images:     $(docker images -q --filter 'reference=*/microstore-*' | xargs)"
echo "  in cluster: $(minikube image ls | grep '/microstore-' | xargs)"
