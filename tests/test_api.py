import importlib
import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

@pytest.fixture
def api(tmp_path, monkeypatch):
    monkeypatch.setenv('DATABASE_PATH', str(tmp_path / 'test.sqlite3'))
    monkeypatch.setenv('JWT_SECRET', 'test-only-JWT-secret-should-not-be-reused-outside-tests')
    monkeypatch.setenv('PARTNER_API_KEYS', 'team-one:unit-test-key,team-two:other-key')
    import app.main as mod
    importlib.reload(mod)
    with TestClient(mod.app) as client:
        yield client


def register_and_login(api, suffix):
    email = f'test{suffix}@example.com'
    r=api.post('/api/auth/register',json={'email':email,'password':'StrongDemoPassword1!', 'name':f'Test {suffix}'})
    assert r.status_code == 201, r.text
    r=api.post('/api/auth/login',json={'email':email,'password':'StrongDemoPassword1!'})
    assert r.status_code == 200, r.text
    return {'Authorization':'Bearer '+r.json()['access_token']}


def test_health_and_catalog(api):
    assert api.get('/api/health').status_code == 200
    r=api.get('/api/parking').json()
    assert r['demo_data'] is True and r['total']==3
    assert r['items'][0]['occupancy']['status']=='unknown'
    assert api.get('/api/parking/99').status_code==404
    assert api.get('/openapi.json').status_code == 200


def test_auth_and_occupancy(api):
    assert api.post('/api/parking/1/occupancy-reports',json={}).status_code==401
    token=register_and_login(api, 1)
    assert api.get('/api/auth/me',headers=token).status_code==200
    bad=api.post('/api/parking/1/occupancy-reports',headers=token,
        json={'occupancy':'full','latitude':-7.3,'longitude':108.2})
    assert bad.status_code == 403
    res=api.post('/api/parking/1/occupancy-reports',headers=token,
        json={'occupancy':'full','latitude':-6.8915,'longitude':107.6107})
    assert res.status_code==201, res.text
    status_result=api.get('/api/parking/1/occupancy').json()
    assert status_result['status']=='full' and status_result['reports_considered']==1


def test_illegal_report_confirmation_and_partner(api):
    h1=register_and_login(api, 1)
    h2=register_and_login(api, 2)
    h3=register_and_login(api, 3)
    r=api.post('/api/illegal-reports',headers=h1,json={
        'location_id':1,'description':'Contoh laporan untuk pengujian',
        'requested_fee':9000,'latitude':-6.8915,'longitude':107.6107
    })
    assert r.status_code==201, r.text
    rid=r.json()['id']
    uri=f'/api/illegal-reports/{rid}/confirmations'
    payload={'vote':'confirm','latitude':-6.8915,'longitude':107.6107}
    assert api.post(uri,headers=h1,json=payload).status_code==403
    r=api.post(uri,headers=h2,json=payload)
    assert r.status_code==201 and r.json()['status']=='pending'
    assert api.post(uri,headers=h2,json=payload).status_code==409
    r=api.post(uri,headers=h3,json=payload)
    assert r.status_code==201 and r.json()['status']=='verified'
    assert api.get('/api/auth/me',headers=h1).json()['reputation']==55
    uri='/api/public/parking/nearby?lat=-6.8915&lon=107.6107'
    assert api.get(uri).status_code==401
    r=api.get(uri,headers={'X-API-Key':'unit-test-key'})
    assert r.status_code==200 and r.json()['total']>0
