import shutil
import unittest
from pathlib import Path
from uuid import uuid4
from sqlalchemy import select
from shop import create_app
from shop.models import Product,User

ROOT=Path(__file__).resolve().parent.parent

class ProductionSettingsTests(unittest.TestCase):
    def setUp(self):
        self.folder=ROOT/'_work'/('prod-test-'+uuid4().hex)
        self.app=create_app({'TESTING':True,'INSTANCE_PATH':str(self.folder),'DATABASE_URL':'sqlite:///'+(self.folder/'test.db').as_posix(),
            'SEED_DEMO':False,'SEED_PRODUCTS':True,'SESSION_COOKIE_SECURE':True,'SESSION_COOKIE_NAME':'paper_days_session',
            'TRUST_PROXY':True,'TRUSTED_HOSTS':['paper.xiaozecarlog.cn','localhost'],'ICP_NUMBER':''})
    def tearDown(self):
        self.app.extensions['db_engine'].dispose()
        assert self.folder.resolve().parent==(ROOT/'_work').resolve()
        assert self.folder.name.startswith('prod-test-')
        shutil.rmtree(self.folder)
    def test_catalog_initializes_without_known_demo_accounts(self):
        with self.app.extensions['db_factory']() as db:
            self.assertEqual(len(list(db.scalars(select(Product)))),12)
            self.assertEqual(list(db.scalars(select(User))),[])
        self.assertFalse(self.app.test_client().get('/api/session').json['demo'])
    def test_secure_host_cookie_and_html(self):
        client=self.app.test_client()
        result=client.get('/api/session',base_url='https://paper.xiaozecarlog.cn')
        self.assertEqual(result.status_code,200)
        cookie=result.headers['Set-Cookie']
        for value in ('paper_days_session=','Secure','HttpOnly','SameSite=Lax'):
            self.assertIn(value,cookie)
        self.assertEqual(client.get('/api/session',base_url='https://unexpected.example').status_code,400)
    def test_proxy_headers_only_trusted_from_loopback(self):
        @self.app.get('/test-peer')
        def peer():
            from flask import request
            return {'ip':request.remote_addr,'scheme':request.scheme}
        client=self.app.test_client()
        headers={'X-Forwarded-For':'198.51.100.7','X-Forwarded-Proto':'https'}
        trusted=client.get('/test-peer',headers=headers,environ_overrides={'REMOTE_ADDR':'127.0.0.1'})
        self.assertEqual(trusted.json,{'ip':'198.51.100.7','scheme':'https'})
        direct=client.get('/test-peer',headers=headers,environ_overrides={'REMOTE_ADDR':'203.0.113.1'})
        self.assertEqual(direct.json,{'ip':'203.0.113.1','scheme':'http'})
