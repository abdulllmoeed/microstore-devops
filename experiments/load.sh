#!/usr/bin/env bash
# Usage: experiments/load.sh <label> <users> <seconds>
# Runs Locust at one load level and appends the totals to experiments/results/summary.csv.
set -euo pipefail
cd "$(dirname "$0")"
label=$1 users=$2 seconds=$3
out=results/$label-$users; mkdir -p results; chmod 777 results
docker run --rm --network minikube -v "$PWD/locustfile.py:/locustfile.py:ro" -v "$PWD/results:/results" \
  locustio/locust:2.41.6 -f /locustfile.py --headless --only-summary --host "http://$(minikube ip):30080" \
  -u "$users" -r "$users" -t "${seconds}s" --reset-stats --csv "/$out" --exit-code-on-error 0 > "$out.log" 2>&1
python3 - "$label" "$users" "$out" <<'P'
import csv, os, sys
label, users, out = sys.argv[1:]
total = next(r for r in csv.DictReader(open(f"{out}_stats.csv")) if r["Name"] == "Aggregated")
row = [label, users, total["Request Count"], total["Failure Count"], f'{float(total["Requests/s"]):.1f}',
       total["50%"], total["95%"], total["99%"]]
path = "results/summary.csv"
new = not os.path.exists(path)
with open(path, "a", newline="") as f:
    w = csv.writer(f)
    if new:
        w.writerow(["run", "users", "requests", "failures", "requests_per_s", "p50_ms", "p95_ms", "p99_ms"])
    w.writerow(row)
print(*row, sep="  ")
P
