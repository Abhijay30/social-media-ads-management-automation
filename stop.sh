#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
for name in scheduler generation publication growth api; do
  file=".local/$name.pid"
  [ -s "$file" ] || continue
  pid="$(cat "$file")"
  command="$(ps -p "$pid" -o command= 2>/dev/null || true)"
  if [[ "$name" == api && "$command" == *'uvicorn backend.app:app'* ]] ||
     [[ "$name" != api && "$command" == *"backend.workers $name"* ]]; then
    kill "$pid" 2>/dev/null || true
    for check in {1..25}; do
      kill -0 "$pid" 2>/dev/null || break
      sleep 0.2
    done
    if kill -0 "$pid" 2>/dev/null && [[ "$(ps -p "$pid" -o state= 2>/dev/null)" != Z* ]]; then
      echo "$name is still stopping (PID $pid)."
      continue
    fi
  fi
  rm -f "$file"
done
echo "TwoByte Ads shutdown requested. PostgreSQL and AI services run independently."
