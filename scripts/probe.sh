#!/usr/bin/env bash
# Requests a URL about five times a second and prints "time status seconds".
while true; do
  printf '%s %s\n' "$(date +%T.%3N)" "$(curl -s -m 5 -o /dev/null -w '%{http_code} %{time_total}' "$1")"
  sleep 0.2
done
