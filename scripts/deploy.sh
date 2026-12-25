#!/usr/bin/env bash
# Deploys the images of this build and waits until every service works.
# Needs IMAGE_PREFIX (the Docker Hub user), IMAGE_TAG and APP_VERSION.
set -euo pipefail
cd "$(dirname "$0")/.."

minikube status >/dev/null 2>&1 || minikube start --driver=docker --cpus=2 --memory=4500 --addons=metrics-server

# Minikube refreshes CPU figures every 60 s. 15 s lets the autoscalers react sooner.
kubectl -n kube-system get deployment metrics-server -o yaml \
  | sed 's/--metric-resolution=60s/--metric-resolution=15s/' | kubectl apply -f - 2>/dev/null
kubectl -n kube-system rollout status deployment/metrics-server --timeout=120s

kubectl apply -f k8s/app/namespace.yaml
if ! kubectl -n microstore get secret database >/dev/null 2>&1; then
  password=$(openssl rand -hex 20)
  kubectl -n microstore create secret generic database --from-file=password=<(printf %s "$password") \
    --from-file=url=<(printf %s "postgresql://postgres:$password@postgres/microstore")
fi

kubectl kustomize k8s/app \
  | sed "s#IMAGE_PREFIX/#$IMAGE_PREFIX/#; s#:IMAGE_TAG#:$IMAGE_TAG#" \
  | kubectl apply -f -

for service in postgres product-service order-service frontend; do
  kubectl -n microstore rollout status "deployment/$service" --timeout=300s
done
kubectl -n microstore get deployments,pods,services,hpa,pvc -o wide
kubectl get pv microstore-postgres

echo "Checking each service"
url="http://$(minikube ip):30080"
for target in product-service:5001/products order-service:5002/orders; do
  # A pod is "ready" slightly before the Service routes to it, so retry for up to 30 seconds.
  for attempt in $(seq 15); do
    status=$(kubectl -n microstore exec deployment/frontend -- python -c \
      "import urllib.request as u; print(u.urlopen('http://$target', timeout=5).status)" 2>/dev/null) && break
    sleep 2
  done
  [ "${status:-}" = 200 ] || { echo "$target does not answer"; exit 1; }
  echo "$target -> HTTP $status"
  status=
done
curl -fsS --retry 10 --retry-all-errors --retry-delay 2 "$url/health"
curl -fsS "$url/health" | grep -q "\"version\":\"$APP_VERSION\"" && echo "$url runs $APP_VERSION"
