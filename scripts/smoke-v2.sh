#!/bin/sh
set -eu
BASE="${1:-http://127.0.0.1}"
BASE=${BASE%/}
check() {
  expected=$1; path=$2
  code=$(curl -sS -o /dev/null -w '%{http_code}' --max-time 20 "$BASE$path")
  printf '%-62s HTTP %s (expected %s)\n' "$path" "$code" "$expected"
  test "$code" = "$expected"
  # Respect Nginx 5 req/s default, even when routed through one tunnel IP.
  sleep 1
}
echo '=== PARKIRKITA V2 READ-ONLY SMOKE TEST ==='
check 200 /api
check 200 /api/health
check 200 /api/docs
check 200 /api/openapi.json
check 200 '/api/parking?q=Ganesha&vehicle_type=motor'
check 200 /api/parking/1
check 200 /api/parking/1/occupancy
check 200 /api/parking/1/occupancy-reports
check 200 /api/parking/1/illegal-reports
check 200 '/api/parking/1/statistics?hours=24'
check 200 /api/illegal-reports
check 401 /api/auth/me/reports
check 401 /api/auth/me/favorites
check 401 '/api/public/parking/nearby?lat=-6.8915&lon=107.6107'
check 401 /api/public/parking/1
check 404 /api/parking/99999999
# Confirm live OpenAPI contains expected version and security schemes.
curl -fsS --max-time 20 "$BASE/api/openapi.json" | python3 -c 'import json,sys; d=json.load(sys.stdin); assert d["info"]["version"]=="0.2.0"; assert len([m for p in d["paths"].values() for m in p if m in ("get","post","patch","delete")])==23; assert "PartnerAPIKey" in d["components"]["securitySchemes"]; print("OpenAPI version and 23 operations: VALID")'
echo 'SMOKE TEST PASSED'
