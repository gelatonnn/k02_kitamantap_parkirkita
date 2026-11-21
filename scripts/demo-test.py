#!/usr/bin/env python3
"""Run end-to-end demo on a live ParkirKita gateway. Creates TEST-ONLY records."""
import json
import secrets
import sys
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

BASE = (sys.argv[1] if len(sys.argv) > 1 else 'http://localhost:8083').rstrip('/')

def request(method, path, data=None, token=None, api_key=None):
    headers = {'Content-Type':'application/json'}
    if token: headers['Authorization']='Bearer '+token
    if api_key: headers['X-API-Key']=api_key
    req = Request(BASE+path, data=json.dumps(data).encode() if data is not None else None,
                  headers=headers, method=method)
    try:
        with urlopen(req, timeout=20) as res:
            return res.status, json.load(res)
    except HTTPError as e:
        try: content=json.load(e)
        except Exception: content={}
        return e.code, content


def check(ok, message):
    print(f'{message}: '+ ('PASS' if ok else 'FAILED'))
    if not ok: sys.exit(1)

print('=== PARKIRKITA END-TO-END DEMO ===')
code, obj=request('GET','/api/health')
check(code==200 and obj.get('status')=='ok','HEALTH CHECK')
code, obj=request('GET','/api/parking')
check(code==200 and obj.get('total',0)>=1,'PARKING CATALOG')

accounts=[]
for i in range(3):
    email='demo.'+secrets.token_hex(7)+'@example.com'
    password=secrets.token_urlsafe(18)+'AA1!'
    code, result=request('POST','/api/auth/register', {'email':email,'name':'Demo Tester '+str(i), 'password':password})
    check(code==201 and bool(result.get('id')),f'REGISTER ACCOUNT {i+1}')
    code, result=request('POST','/api/auth/login', {'email':email,'password':password})
    check(code==200 and bool(result.get('access_token')),f'LOGIN ACCOUNT {i+1}')
    accounts.append(result['access_token'])

location=1
coords={'latitude':-6.8915,'longitude':107.6107}
code, result=request('POST',f'/api/parking/{location}/occupancy-reports',
                    {'occupancy':'moderate', **coords}, token=accounts[0])
check(code==201,'SUBMIT OCCUPANCY REPORT')
code, result=request('GET',f'/api/parking/{location}/occupancy')
check(code==200 and result.get('reports_considered',0)>=1,'READ OCCUPANCY ESTIMATE')

code, result=request('POST','/api/illegal-reports',
                    {'location_id':location,'description':'Laporan demo untuk pengujian alur konfirmasi',
                     'requested_fee':10000, **coords}, token=accounts[0])
check(code==201 and result.get('status')=='pending','SUBMIT ILLEGAL PARKING REPORT')
report_id=result['id']
for i in [1,2]:
    code, result=request('POST',f'/api/illegal-reports/{report_id}/confirmations',
                        {'vote':'confirm',**coords}, token=accounts[i])
    check(code==201 and result.get('status')==('pending' if i==1 else 'verified'),
          f'INDEPENDENT CONFIRMATION {i}')

code, result=request('GET','/api/public/parking/nearby?lat=-6.8915&lon=107.6107')
check(code==401,'PARTNER API BLOCKED WITHOUT KEY')
secrets_file=Path(__file__).resolve().parent.parent/'.env'
if secrets_file.is_file():
    pairs=dict(line.split('=',1) for line in secrets_file.read_text().splitlines() if '=' in line and not line.startswith('#'))
    entries=pairs.get('PARTNER_API_KEYS','').split(',')
    key=entries[0].split(':',1)[1] if entries and ':' in entries[0] else None
else:
    key=None
if key:
    code, result=request('GET','/api/public/parking/nearby?lat=-6.8915&lon=107.6107',api_key=key)
    check(code==200 and result.get('total',0)>=1,'PARTNER API WITH KEY')
else:
    print('PARTNER API WITH KEY: SKIPPED (local .env unavailable)')
print('=== ALL CORE DEMO CHECKS PASSED ===')
print('NOTE: Three demo users and sample reports were added to the database.')
