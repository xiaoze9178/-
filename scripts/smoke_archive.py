"""Extract the delivered ZIP, verify hashes and smoke-test its independent app."""
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from uuid import uuid4
from zipfile import ZipFile

root = Path(__file__).resolve().parent.parent
archive = root / '纸间商城_源码.zip'
target = root / '_work' / ('archive-smoke-' + uuid4().hex)
target.mkdir(parents=True)
with ZipFile(archive) as z:
    assert z.testzip() is None
    for entry in z.infolist():
        resolved = (target / entry.filename).resolve()
        assert resolved.is_relative_to(target.resolve()), 'Unsafe ZIP member'
        assert entry.filename.startswith('paper-days/')
    manifest = json.loads(z.read('paper-days/source-manifest.json'))
    for filename, expected in manifest.items():
        assert hashlib.sha256(z.read('paper-days/'+filename)).hexdigest() == expected
    z.extractall(target)
checkout = target / 'paper-days'
code = r'''
import json
from pathlib import Path
from uuid import uuid4
from shop import create_app
folder=Path.cwd()/'_work'/'smoke-instance'
app=create_app({'TESTING':True,'INSTANCE_PATH':str(folder),'DATABASE_URL':'sqlite:///'+(folder/'smoke.db').as_posix(),'MAIL_MODE':'file','SEED_DEMO':True})
c=app.test_client()
csrf=c.get('/api/session').json['csrf']
def post(path,obj,method='POST'):
    return c.open('/api'+path,method=method,json=obj,headers={'X-CSRF-Token':csrf})
assert c.get('/').status_code==200
assert len(c.get('/api/products').json['products'])==12
r=post('/auth/login',{'email':'demo@paper.test','password':'Demo123!'})
assert r.status_code==200
csrf=r.json['csrf']
assert post('/cart/1',{'quantity':1},'PUT').status_code==200
r=post('/orders',{'recipient':'归档测试','phone':'13800000000','address':'源码归档解压测试地址','email':'archive@example.test','request_key':uuid4().hex})
assert r.status_code==201,r.json
oid=r.json['order']['id']
r=post(f'/orders/{oid}/pay',{'confirm_demo':True})
assert r.status_code==200 and r.json['order']['notifications'][0]['status']=='file'
r=post('/auth/login',{'email':'admin@paper.test','password':'Admin123!'})
csrf=r.json['csrf']
r=post(f'/admin/orders/{oid}/ship',{'tracking':'归档物流 PD00001'})
assert r.status_code==200 and r.json['order']['status']=='shipped'
assert len(list((folder/'outbox').glob('*.eml')))==2
assert c.get('/api/admin/stats').json['revenue_cents']==3900
assert c.get('/api/admin/stats.csv').status_code==200
app.extensions['db_engine'].dispose()
print(json.dumps({'html':True,'catalog':True,'login':True,'checkout':True,'payment':True,'shipping':True,'mail_files':2,'stats':True,'csv':True}))
'''
result = subprocess.run([sys.executable,'-c',code],cwd=checkout,capture_output=True,text=True,encoding='utf-8',errors='replace')
if result.returncode:
    print(result.stdout)
    print(result.stderr)
    raise SystemExit(result.returncode)
report = dict(archive=archive.name,sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),
              crc_ok=True,source_hashes_ok=True,checks=json.loads(result.stdout),extracted_directory=str(checkout))
(root/'源码解压验证.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=False,indent=2))
