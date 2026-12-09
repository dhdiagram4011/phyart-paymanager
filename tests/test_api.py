import unittest, copy, sys
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
from fastapi_app import main

class TestAPI(unittest.TestCase):
    def setUp(self):
        self.c=TestClient(main.app); self.pid=str(uuid4());self.pid2=str(uuid4())
        self.catalog={'revision':1,'periods':[{'mm':1,'days':49000},{'mm':3,'days':147000}],'products':[{'id':self.pid,'productName':'운동복','price':10000},{'id':self.pid2,'productName':'락커','price':5000}],'selectionMode':'single'}
        def fake(method,path,params=None,body=None):
            if method=='GET':return [copy.deepcopy(self.catalog)]
            if method=='PATCH':
                if params['revision']!='eq.'+str(self.catalog['revision']):return []
                self.catalog={k:v for k,v in body.items() if k!='updated_by'};return [copy.deepcopy(self.catalog)]
            raise AssertionError(method)
        self.p=patch.object(main,'db',side_effect=fake);self.p.start()
    def tearDown(self): self.p.stop(); main.app.dependency_overrides.clear()
    def login(self):main.app.dependency_overrides[main.admin]=lambda:'00000000-0000-0000-0000-000000000001'
    def q(self,ids,rev=1,mm=1):return self.c.post('/quote',json={'mm':mm,'productIds':ids,'revision':rev})
    def test_public_and_docs(self):
        self.assertEqual(self.c.get('/catalog').json(),self.catalog)
        self.assertEqual(self.c.get('/subscribePeriod/phyartpaper').status_code,200)
        self.assertEqual(self.c.get('/').status_code,200)
        self.assertEqual(self.c.get('/additionalProduct').json()['selectionMode'],'single')
    def test_no_write_without_auth(self): self.assertEqual(self.c.post('/subscribePeriod',json={'mm':2,'days':98000}).status_code,401)
    def test_quote(self):
        self.assertEqual(self.q([self.pid]).json()['total'],59000)
        self.assertEqual(self.q([]).json()['total'],49000)
        self.assertEqual(self.q([self.pid,self.pid2]).status_code,422)
        self.assertEqual(self.q([self.pid,self.pid]).status_code,422)
        self.assertEqual(self.q([str(uuid4())]).status_code,422)
        self.assertEqual(self.q([],rev=2).status_code,409)
        self.assertEqual(self.q([],mm=12).status_code,422)
        self.catalog['selectionMode']='multiple';self.assertEqual(self.q([self.pid,self.pid2]).json()['total'],64000)
    def test_crud_and_publish(self):
        self.login();self.assertEqual(self.c.post('/subscribePeriod',json={'mm':2,'days':90000}).status_code,200)
        self.assertEqual(self.c.put('/subscribePeriod/2',json={'mm':2,'days':80000}).status_code,200)
        self.assertEqual(self.c.delete('/subscribePeriod/2').status_code,200)
        self.assertEqual(self.c.post('/additionalProduct',json={'productName':'수건','price':3000}).status_code,200)
        pid=self.catalog['products'][-1]['id'];self.assertEqual(self.c.put('/additionalProduct/'+pid,json={'productName':'수건','price':4000}).status_code,200)
        self.assertEqual(self.c.delete('/additionalProduct/'+pid).status_code,200)
        self.assertEqual(self.c.post('/additionalProduct/selectionMode',json={'selectionMode':'multiple'}).status_code,200)
        old=copy.deepcopy(self.catalog);new=copy.deepcopy(old);new['periods'][0]['days']=50000
        self.assertEqual(self.c.post('/catalog',json=new).status_code,200)
        self.assertEqual(self.c.post('/catalog',json=old).status_code,409)
        self.assertEqual(self.c.post('/subscribePeriod',json={'mm':-1,'days':1}).status_code,422)
        self.assertEqual(self.c.post('/additionalProduct',json={'productName':'운동복','price':10}).status_code,422)
    def test_passkey_gate(self):
        with patch.object(main,'verified_user',return_value=({'id':'a'},{'amr':[{'method':'otp'}]})):
            self.assertEqual(self.c.get('/admin/me',headers={'Authorization':'Bearer fake'}).status_code,403)
        with patch.object(main,'verified_user',return_value=({'id':'a'},{'amr':[{'method':'passkey'}]})):
            self.assertEqual(self.c.get('/admin/me',headers={'Authorization':'Bearer fake'}).status_code,200)
if __name__=='__main__':unittest.main()
