from test_api import api, register_and_login

def test_docs_and_security(api):
    assert api.get('/api/docs').status_code==200
    schema=api.get('/api/openapi.json').json()
    assert len([x for p in schema['paths'].values() for x in p if x in ('get','post','patch','delete')])==23
    assert schema['components']['securitySchemes']['PartnerAPIKey']['name']=='X-API-Key'
    assert schema['paths']['/api/public/parking/nearby']['get']['security']==[{'PartnerAPIKey':[]}]
    assert schema['paths']['/api/auth/me']['get']['security']==[{'BearerJWT':[]}]
    assert api.get('/api/public/parking/1').status_code==401
    assert api.get('/api/public/parking/1',headers={'X-API-Key':'unit-test-key'}).status_code==200

def test_search_profile_favorites(api):
    a=register_and_login(api,1); b=register_and_login(api,2)
    assert api.get('/api/parking?q=ganesha').json()['total']==1
    assert api.get('/api/parking?vehicle_type=car').json()['total']==2
    assert api.get('/api/parking?lat=-6.8915').status_code==422
    assert api.patch('/api/auth/me',headers=a,json={'name':'New name'}).json()['name']=='New name'
    assert api.get('/api/auth/me',headers=b).json()['name']=='Test 2'
    for _ in range(2): assert api.post('/api/parking/1/favorites',headers=a).json()['favorite']
    assert len(api.get('/api/auth/me/favorites',headers=a).json()['items'])==1
    assert api.get('/api/auth/me/favorites',headers=b).json()['items']==[]
    assert api.delete('/api/parking/1/favorites',headers=a).json()['favorite'] is False
    assert api.get('/api/auth/me/favorites',headers=a).json()['items']==[]
    assert api.post('/api/parking/99/favorites',headers=a).status_code==404
    assert api.get('/api/auth/me/favorites').status_code==401

def test_history_statistics_and_detail(api):
    a=register_and_login(api,1); b=register_and_login(api,2)
    coordinates={'latitude':-6.8915,'longitude':107.6107}
    assert api.post('/api/parking/1/occupancy-reports',headers=a,json={'occupancy':'moderate',**coordinates}).status_code==201
    r=api.post('/api/illegal-reports',headers=a,json={'location_id':1,'description':'Demo report for test',**coordinates})
    assert r.status_code==201
    rid=r.json()['id']
    assert len(api.get('/api/auth/me/reports',headers=a).json()['occupancy_reports'])==1
    assert api.get('/api/auth/me/reports',headers=b).json()=={'occupancy_reports':[],'illegal_reports':[]}
    assert len(api.get('/api/parking/1/occupancy-reports').json()['items'])==1
    assert api.get(f'/api/illegal-reports/{rid}').json()['confirmations']==0
    assert len(api.get('/api/parking/1/illegal-reports').json()['items'])==1
    assert api.get('/api/parking/1/statistics').json()['counts']['moderate']==1
    assert api.get('/api/parking/1/statistics?hours=169').status_code==422
    assert api.get('/api/parking/99/statistics').status_code==404
