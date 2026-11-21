#!/bin/sh
set -eu
BASE="${1:-http://localhost:8083}"
echo '=== PARKIRKITA API SMOKE TEST ==='
for path in /api /api/health /api/parking /api/parking/1/occupancy /openapi.json; do
  code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 10 "$BASE$path")
  printf '%-35s HTTP %s\n' "$path" "$code"
  test "$code" = '200' || exit 1
done
code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 10 "$BASE/api/public/parking/nearby?lat=-6.8915&lon=107.6107")
printf '%-35s HTTP %s (without API key: expected 401)\n' '/api/public/parking/nearby' "$code"
test "$code" = '401' || exit 1
echo 'SMOKE TEST PASSED'
