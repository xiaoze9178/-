"""Integration tests use isolated databases under _work/, never the live shop."""
import concurrent.futures
import json
import os
import shutil
import unittest
from datetime import date
from pathlib import Path
from uuid import uuid4
from sqlalchemy import create_engine, select, update
from sqlalchemy.engine import make_url
from shop import create_app
from shop.api import attempts
from shop.models import Base, Notification, Order, Product, User

ROOT = Path(__file__).resolve().parent.parent


class ShopTests(unittest.TestCase):
    def setUp(self):
        self.folder = ROOT / '_work' / ('test-' + uuid4().hex)
        attempts.clear()
        self.database_url = 'sqlite:///' + (self.folder / 'test.db').as_posix()
        self.mysql = os.environ.get('PAPER_MYSQL_TEST') == '1'
        if self.mysql:
            self.database_url = json.loads((ROOT/'instance'/'mysql-test.json').read_text(encoding='utf-8'))['database_url']
            url = make_url(self.database_url)
            if url.get_backend_name() != 'mysql' or url.host not in ('127.0.0.1','localhost') or not (url.database or '').startswith('paper_days_test_'):
                raise RuntimeError('Refusing to reset a database outside the named local test schema')
            engine = create_engine(self.database_url, hide_parameters=True)
            Base.metadata.drop_all(engine)
            engine.dispose()
        self.app = create_app({'TESTING':True,'INSTANCE_PATH':str(self.folder),'DATABASE_URL':self.database_url,'MAIL_MODE':'file','SEED_DEMO':True})
        self.client = self.app.test_client()
        self.csrf = self.client.get('/api/session').json['csrf']
        self.login()

    def tearDown(self):
        if self.mysql:
            Base.metadata.drop_all(self.app.extensions['db_engine'])
        self.app.extensions['db_engine'].dispose()
        assert self.folder.resolve().parent == (ROOT/'_work').resolve()
        assert self.folder.name.startswith('test-')
        shutil.rmtree(self.folder)

    def send(self, path, method='POST', obj=None, client=None, csrf=None):
        return (client or self.client).open('/api' + path, method=method, json={} if obj is None else obj,
                     headers={'X-CSRF-Token':csrf or self.csrf})

    def login(self, admin=False):
        result = self.send('/auth/login', obj={'email':'admin@paper.test' if admin else 'demo@paper.test','password':'Admin123!' if admin else 'Demo123!'})
        self.assertEqual(result.status_code, 200, result.json)
        self.csrf = result.json['csrf']

    def checkout(self, quantity=1, key=None):
        self.assertEqual(self.send('/cart/1','PUT',{'quantity':quantity}).status_code,200)
        payload={'recipient':'测试顾客','phone':'13800000000','address':'课程实验测试地址 101 室','email':'test@example.test','request_key':key or uuid4().hex}
        result = self.send('/orders',obj=payload)
        self.assertEqual(result.status_code,201,result.json)
        return result.json['order'], payload

    def test_catalog_search_category_sort_and_safe_query(self):
        self.assertEqual(len(self.client.get('/api/products').json['products']),12)
        self.assertTrue(self.client.get('/api/products?q=手账').json['products'])
        self.assertFalse(self.client.get('/api/products?q=%27%20OR%201%3D1%20--').json['products'])
        rows=self.client.get('/api/products?category=生活小物&sort=price_asc').json['products']
        self.assertTrue(all(p['category']=='生活小物' for p in rows))
        self.assertEqual([p['price_cents'] for p in rows],sorted(p['price_cents'] for p in rows))

    def test_register_login_logout_and_password_hash(self):
        self.send('/auth/logout')
        self.csrf=self.client.get('/api/session').json['csrf']
        r=self.send('/auth/register',obj={'name':'新顾客','email':'new@example.test','password':'Test12345','role':'admin'})
        self.assertEqual(r.status_code,201)
        self.csrf=r.json['csrf']
        self.assertEqual(r.json['user']['role'],'customer')
        with self.app.extensions['db_factory']() as db:
            user=db.scalar(select(User).where(User.email=='new@example.test'))
            self.assertNotIn('Test12345',user.password_hash)
        self.assertEqual(self.send('/auth/logout').status_code,200)
        self.assertEqual(self.client.get('/api/cart').status_code,401)

    def test_invalid_registration_and_duplicate(self):
        for email,password in [('bad','Test12345'),('a@b.test','weakpass'),('a@b.test','x1')]:
            self.assertEqual(self.send('/auth/register',obj={'name':'测试','email':email,'password':password}).status_code,400)
        self.assertEqual(self.send('/auth/register',obj={'name':'测试','email':'demo@paper.test','password':'Test12345'}).status_code,409)

    def test_csrf_and_permissions(self):
        self.assertEqual(self.client.post('/api/orders',json={}).status_code,403)
        self.assertEqual(self.client.get('/api/admin/stats').status_code,403)
        self.assertEqual(self.send('/admin/products/1','DELETE').status_code,403)
        self.assertEqual(self.send('/auth/login',obj={'email':'demo@paper.test','password':'bad'}).status_code,401)

    def test_cart_quantity_validation(self):
        for q in [True,-1,1.1,100,'1']:
            self.assertEqual(self.send('/cart/1','PUT',{'quantity':q}).status_code,400)
        self.assertEqual(self.send('/cart/1','PUT',{'quantity':49}).status_code,409)
        self.assertEqual(self.send('/cart/1','PUT',{'quantity':2}).status_code,200)
        self.assertEqual(self.client.get('/api/cart').json['total_cents'],7800)
        self.send('/cart/1','PUT',{'quantity':0})
        self.assertEqual(self.client.get('/api/cart').json['items'],[])

    def test_checkout_server_total_snapshot_and_replay(self):
        order,payload=self.checkout(2)
        self.assertEqual(order['total_cents'],7800)
        self.assertEqual(self.client.get('/api/cart').json['items'],[])
        payload['total_cents']=1
        replay=self.send('/orders',obj=payload)
        self.assertEqual(replay.status_code,200)
        self.assertEqual(replay.json['order']['id'],order['id'])
        with self.app.extensions['db_factory']() as db:
            self.assertEqual(db.get(Product,1).stock,46)
            db.get(Product,1).name='新名称'
            db.get(Product,1).price_cents=1
            db.commit()
        loaded=self.client.get('/api/orders').json['orders'][0]
        self.assertEqual(loaded['items'][0]['price_cents'],3900)
        self.assertEqual(loaded['items'][0]['name'],'山间来信 · 布面手账')

    def test_empty_checkout_and_invalid_address(self):
        payload={'recipient':'测试','phone':'bad','address':'课程实验测试地址','email':'a@b.test','request_key':uuid4().hex}
        self.assertEqual(self.send('/orders',obj=payload).status_code,400)
        payload['phone']='13800000000'
        self.assertEqual(self.send('/orders',obj=payload).status_code,400)

    def test_checkout_rollback_when_second_product_unavailable(self):
        self.send('/cart/1','PUT',{'quantity':2})
        self.send('/cart/2','PUT',{'quantity':1})
        with self.app.extensions['db_factory']() as db:
            db.get(Product,2).active=False
            db.commit()
        payload={'recipient':'测试','phone':'13800000000','address':'课程实验测试地址','email':'a@b.test','request_key':uuid4().hex}
        self.assertEqual(self.send('/orders',obj=payload).status_code,409)
        with self.app.extensions['db_factory']() as db:
            self.assertEqual(db.get(Product,1).stock,48)
        self.assertEqual(len(self.client.get('/api/cart').json['items']),2)

    def test_cancellation_restores_stock_once(self):
        order,_=self.checkout(3)
        for _ in range(2):
            self.assertEqual(self.send(f"/orders/{order['id']}/cancel").status_code,200)
        with self.app.extensions['db_factory']() as db:
            self.assertEqual(db.get(Product,1).stock,48)
        self.assertEqual(self.send(f"/orders/{order['id']}/pay",obj={'confirm_demo':True}).status_code,409)

    def test_full_payment_shipping_receipt_and_mails(self):
        order,_=self.checkout(2)
        oid=order['id']
        self.assertEqual(self.send(f'/orders/{oid}/pay').status_code,400)
        for _ in range(2):
            self.assertEqual(self.send(f'/orders/{oid}/pay',obj={'confirm_demo':True}).status_code,200)
        self.assertEqual(self.send(f'/orders/{oid}/cancel').status_code,409)
        self.assertEqual(self.send(f'/orders/{oid}/complete').status_code,409)
        self.login(True)
        for _ in range(2):
            self.assertEqual(self.send(f'/admin/orders/{oid}/ship',obj={'tracking':'测试物流 PD00001'}).status_code,200)
        self.assertEqual(len(list((self.folder/'outbox').glob('*.eml'))),2)
        notices=self.client.get('/api/admin/orders').json['orders'][0]['notifications']
        self.assertEqual(len(notices),2)
        self.assertTrue(all(n['status']=='file' for n in notices))
        self.login()
        self.assertEqual(self.send(f'/orders/{oid}/complete').json['order']['status'],'completed')

    def test_order_isolation(self):
        order,_=self.checkout()
        r=self.send('/auth/register',obj={'name':'另一顾客','email':'other@example.test','password':'Other123!'})
        self.csrf=r.json['csrf']
        self.assertEqual(self.client.get(f"/api/orders/{order['id']}").status_code,404)
        self.assertEqual(self.send(f"/orders/{order['id']}/pay",obj={'confirm_demo':True}).status_code,404)
        self.assertEqual(self.client.get('/api/orders').json['orders'],[])

    def test_admin_product_crud_and_validation(self):
        self.login(True)
        obj={'name':'测试商品','subtitle':'一件测试用的好物','description':'用于验证商品管理的详细介绍。','category':'纸本手账','price':'19.90','stock':12,'tag':'新品','image':'/static/images/notebook.svg','active':True}
        for price in ['NaN','-1','1.001','Infinity','100000']:
            self.assertEqual(self.send('/admin/products',obj={**obj,'price':price}).status_code,400)
        r=self.send('/admin/products',obj=obj)
        self.assertEqual(r.status_code,201,r.json)
        pid=r.json['product']['id']
        self.assertEqual(r.json['product']['price_cents'],1990)
        self.assertEqual(self.send(f'/admin/products/{pid}','PUT',{**obj,'price':'29.00','stock':5}).status_code,200)
        self.assertEqual(self.send(f'/admin/products/{pid}','DELETE').status_code,200)
        self.assertEqual(self.client.get(f'/api/products/{pid}').status_code,404)
        self.assertEqual(self.send(f'/admin/products/{pid}','PUT',obj).status_code,200)

    def test_stats_exclude_pending_cancelled_and_csv(self):
        order,_=self.checkout(2)
        self.send(f"/orders/{order['id']}/pay",obj={'confirm_demo':True})
        pending,_=self.checkout()
        cancel,_=self.checkout()
        self.send(f"/orders/{cancel['id']}/cancel")
        self.login(True)
        report=self.client.get('/api/admin/stats').json
        self.assertEqual(report['revenue_cents'],7800)
        self.assertEqual(report['order_count'],1)
        self.assertEqual(report['units'],2)
        self.assertEqual(report['pending_shipment'],1)
        self.assertEqual(len(report['series']),30)
        self.assertEqual(sum(x['revenue_cents'] for x in report['series']),7800)
        csv=self.client.get('/api/admin/stats.csv')
        self.assertEqual(csv.status_code,200)
        self.assertTrue(csv.data.startswith(b'\xef\xbb\xbf'))
        self.assertIn('78.00',csv.data.decode('utf-8-sig'))
        self.assertEqual(self.client.get('/api/admin/stats?start=bad').status_code,400)
        self.assertEqual(self.client.get('/api/admin/stats?start=2026-12-01&end=2026-01-01').status_code,400)

    def test_shipping_unpaid_rejected(self):
        order,_=self.checkout()
        self.login(True)
        self.assertEqual(self.send(f"/admin/orders/{order['id']}/ship",obj={'tracking':'PD00001'}).status_code,409)

    def test_smtp_failure_retains_order_and_can_retry(self):
        from unittest.mock import patch
        order,_=self.checkout()
        self.app.config['MAIL_MODE']='smtp'
        with patch.dict('os.environ',{'SMTP_HOST':''}):
            result=self.send(f"/orders/{order['id']}/pay",obj={'confirm_demo':True})
        self.assertEqual(result.status_code,200)
        self.assertEqual(result.json['order']['status'],'paid')
        notice=result.json['order']['notifications'][0]
        self.assertEqual(notice['status'],'failed')
        self.app.config['MAIL_MODE']='file'
        self.login(True)
        self.assertEqual(self.send(f"/admin/notifications/{notice['id']}/retry").status_code,200)
        self.assertEqual(self.client.get('/api/admin/orders').json['orders'][0]['notifications'][0]['status'],'file')

    def test_smtp_adapter_uses_tls_and_sends_message(self):
        from unittest.mock import patch
        order,_=self.checkout()
        self.app.config['MAIL_MODE']='smtp'
        with patch.dict('os.environ',{'SMTP_HOST':'smtp.example.test','SMTP_SECURITY':'starttls','SMTP_PORT':'587','SMTP_USER':'test-user','SMTP_PASSWORD':'dummy-test-only'}), patch('shop.mail.smtplib.SMTP') as transport:
            result=self.send(f"/orders/{order['id']}/pay",obj={'confirm_demo':True})
            self.assertEqual(result.status_code,200)
            smtp=transport.return_value
            smtp.starttls.assert_called_once()
            smtp.login.assert_called_once_with('test-user','dummy-test-only')
            smtp.send_message.assert_called_once()
            message=smtp.send_message.call_args.args[0]
            self.assertEqual(message['To'],'test@example.test')
            self.assertIn('模拟付款成功',str(message['Subject']))
        self.assertEqual(result.json['order']['notifications'][0]['status'],'sent')

    def test_concurrent_identical_checkout_key_creates_one_order(self):
        self.send('/cart/1','PUT',{'quantity':2})
        other=self.app.test_client()
        csrf=other.get('/api/session').json['csrf']
        login=self.send('/auth/login',obj={'email':'demo@paper.test','password':'Demo123!'},client=other,csrf=csrf)
        csrf=login.json['csrf']
        payload={'recipient':'测试','phone':'13800000000','address':'课程实验测试地址','email':'test@example.test','request_key':uuid4().hex}
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            first=pool.submit(self.send,'/orders','POST',payload)
            second=pool.submit(self.send,'/orders','POST',payload,other,csrf)
            responses=[first.result(),second.result()]
        self.assertEqual(sorted(r.status_code for r in responses),[200,201])
        self.assertEqual(responses[0].json['order']['id'],responses[1].json['order']['id'])
        with self.app.extensions['db_factory']() as db:
            self.assertEqual(db.get(Product,1).stock,46)

    def test_persistence_across_application_restart(self):
        order,_=self.checkout()
        self.app.extensions['db_engine'].dispose()
        reopened=create_app({'TESTING':True,'INSTANCE_PATH':str(self.folder),'DATABASE_URL':self.database_url,'MAIL_MODE':'file','SEED_DEMO':True})
        try:
            with reopened.extensions['db_factory']() as db:
                self.assertEqual(db.get(Order,order['id']).number,order['number'])
                self.assertEqual(db.get(Product,1).stock,47)
        finally:
            reopened.extensions['db_engine'].dispose()

    def test_concurrent_checkout_does_not_oversell(self):
        second=self.app.test_client()
        csrf=second.get('/api/session').json['csrf']
        reg=self.send('/auth/register',obj={'name':'并发顾客','email':'race@example.test','password':'Race12345'},client=second,csrf=csrf)
        csrf=reg.json['csrf']
        self.send('/cart/1','PUT',{'quantity':1})
        self.send('/cart/1','PUT',{'quantity':1},client=second,csrf=csrf)
        with self.app.extensions['db_factory']() as db:
            db.execute(update(Product).where(Product.id==1).values(stock=1))
            db.commit()
        payload={'recipient':'测试','phone':'13800000000','address':'课程实验测试地址','email':'race@example.test'}
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            a=pool.submit(self.send,'/orders','POST',{**payload,'request_key':uuid4().hex})
            b=pool.submit(self.send,'/orders','POST',{**payload,'request_key':uuid4().hex},second,csrf)
            statuses=sorted([a.result().status_code,b.result().status_code])
        self.assertEqual(statuses,[201,409])
        with self.app.extensions['db_factory']() as db:
            self.assertEqual(db.get(Product,1).stock,0)

    def test_static_assets_headers_and_json_errors(self):
        self.assertEqual(self.client.get('/').status_code,200)
        for name in ['logo','hero','notebook','pen','mug','notes','tray','bag','bookmark','calendar','markers','pouch','planner','tape']:
            with self.client.get('/static/images/'+name+'.svg') as image:
                self.assertEqual(image.status_code,200)
        response=self.client.get('/api/session')
        self.assertIn('no-store',response.headers['Cache-Control'])
        self.assertIn("frame-ancestors 'none'",response.headers['Content-Security-Policy'])
        self.assertEqual(self.send('/cart/1','PUT',[]).status_code,400)
        self.assertEqual(self.client.get('/api/no-such-route').status_code,404)


if __name__ == '__main__':
    unittest.main(verbosity=2)
