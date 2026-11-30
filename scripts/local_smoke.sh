#!/usr/bin/env bash
# Smoke test a running agent (local or through the internal LB).
# Usage: scripts/local_smoke.sh [base-url]   (default http://localhost:8080)
set -euo pipefail
BASE="${1:-http://localhost:8080}"
AUTH=()
[[ -n "${ID_TOKEN:-}" ]] && AUTH=(-H "Authorization: Bearer ${ID_TOKEN}")

echo "--- /health"
curl -fsS ${AUTH[@]+"${AUTH[@]}"} "${BASE}/health"; echo

echo "--- /v1/chat (calculator)"
curl -fsS ${AUTH[@]+"${AUTH[@]}"} "${BASE}/v1/chat" -H 'content-type: application/json' \
  -d '{"session_id":"smoke-1","message":"Hitung bunga 10 juta rupiah 6.5% per tahun selama 3 tahun"}'
echo

echo "--- /v1/chat (PII masking, same session)"
curl -fsS ${AUTH[@]+"${AUTH[@]}"} "${BASE}/v1/chat" -H 'content-type: application/json' \
  -d '{"session_id":"smoke-1","message":"NIK saya 3171234567890123, apakah reksadana pendapatan tetap aman?"}'
echo
