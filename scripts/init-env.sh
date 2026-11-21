#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
if [ -e .env ]; then
  echo '.env already exists; existing secrets preserved.'
  exit 0
fi
python3 - <<'PY'
import secrets
from pathlib import Path
lines=[
  'DATABASE_PATH=/data/parkirkita.sqlite3',
  'JWT_SECRET='+secrets.token_hex(32),
  'PARTNER_API_KEYS=partner-one:'+secrets.token_hex(24)+',partner-two:'+secrets.token_hex(24),
  'TUNNEL_TOKEN=',
]
p=Path('.env')
p.write_text('\n'.join(lines)+'\n')
p.chmod(0o600)
Path('data').mkdir(exist_ok=True)
print('Created .env (chmod 600); secret values intentionally not printed.')
PY
