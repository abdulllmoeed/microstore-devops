# MicroStore: automated deployment and monitoring

CSC336 Parallel and Distributed Computing (DevOps) lab project, COMSATS University Islamabad.
Abdul Moeed, FA23-BSE-004.

A small online store made of three services and a database. Jenkins builds, tests and deploys it to
Kubernetes (Minikube) on an AWS EC2 server, and Prometheus and Grafana monitor it.

```
browser -> frontend (5000) -> product-service (5001) -> PostgreSQL
                     |                ^
                     +-> order-service (5002) -> PostgreSQL
```

An order goes to `order-service`, which reserves the stock in `product-service` before saving it.

## Layout

| Path | Contents |
|---|---|
| `Jenkinsfile` | The eight pipeline stages |
| `services/` | The three Flask services, their Dockerfiles and unit tests |
| `tests/functional/` | Selenium tests and the throwaway copy of the application they use |
| `k8s/app/` | Deployments, Services, PV, PVC and autoscalers |
| `k8s/monitoring/` | Prometheus, kube-state-metrics, Grafana and its dashboard |
| `scripts/` | Deploy, fault recovery, monitoring and cleanup steps used by the pipeline |
| `experiments/` | Locust load tests and the replica recorder |

## Jenkins setup

1. Plugins: Pipeline, Git, GitHub, Docker Pipeline, JUnit, HTML Publisher, Timestamper.
2. Add a "Username with password" credential with the ID `dockerhub`: Docker Hub user and access token.
3. Create a pipeline job from this repository with "GitHub hook trigger" enabled.
4. Add the GitHub webhook `http://<server>:8080/github-webhook/` for push events.

Every push to `main` runs the pipeline. It removes the deployment 30 minutes after it finishes;
put `[keep-running]` in the commit message to leave it up.

## Experiments

Run on the server while the application is deployed:

```bash
experiments/watch.sh > replicas.csv &        # record replicas and CPU
experiments/load.sh trial 40 60              # label, users, seconds
scripts/fault-recovery.sh product-service    # kill a pod under traffic
```
