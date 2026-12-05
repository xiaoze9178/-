"""One-time bootstrap for the authorized Windows host. Never prints credentials."""
import hashlib
import json
import os
import re
import secrets
import sys
from pathlib import Path
from urllib.parse import quote

ROOT=Path(__file__).resolve().parent.parent
if str(ROOT).lower()!=r'c:\paperdays\app':
    raise SystemExit('This bootstrap is restricted to C:/PaperDays/app.')
sys.path.insert(0,str(ROOT))
import pymysql
from werkzeug.security import generate_password_hash

PRIVATE=ROOT.parent/'secrets'
DEPLOY=ROOT.parent/'deployment'
PRIVATE.mkdir(exist_ok=True)
admin=json.loads(Path('C:/CarLog/deployment/db-admin.json').read_text(encoding='utf-8-sig'))
connection=pymysql.connect(host=admin['host'],port=int(admin['port']),user=admin['user'],password=admin['password'],charset='utf8mb4',autocommit=True)

def carlog_snapshot():
    tables={}
    with connection.cursor() as cur:
        cur.execute('SHOW TABLES FROM carlog')
        names=[r[0] for r in cur.fetchall()]
        for name in names:
            if not re.fullmatch(r'[A-Za-z0-9_]+',name):
                raise ValueError('Unexpected table identifier')
            cur.execute(f'SELECT * FROM carlog.`{name}`')
            rows=sorted(json.dumps(row,ensure_ascii=False,default=str,separators=(',',':')) for row in cur.fetchall())
            tables[name]={'rows':len(rows),'sha256':hashlib.sha256('\n'.join(rows).encode()).hexdigest()}
    return tables

baseline=carlog_snapshot()
(DEPLOY/'carlog-before.json').write_text(json.dumps(baseline,indent=2),encoding='utf-8')
with connection.cursor() as cur:
    cur.execute("SELECT SCHEMA_NAME FROM information_schema.SCHEMATA WHERE SCHEMA_NAME='paper_days'")
    if cur.fetchone():
        raise SystemExit('paper_days already exists; refusing to overwrite it.')
    cur.execute("SELECT User FROM mysql.user WHERE User='paper_days_app'")
    if cur.fetchone():
        raise SystemExit('paper_days_app already exists; refusing to change it.')
    db_password=secrets.token_urlsafe(36)
    cur.execute('CREATE DATABASE paper_days CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci')
    cur.execute("CREATE USER 'paper_days_app'@'127.0.0.1' IDENTIFIED BY %s",(db_password,))
    cur.execute("GRANT SELECT,INSERT,UPDATE,DELETE,CREATE,INDEX,REFERENCES ON paper_days.* TO 'paper_days_app'@'127.0.0.1'")

icp=''
for asset in Path('C:/CarLog/app/dist').rglob('*.js'):
    content=asset.read_text(encoding='utf-8',errors='ignore')
    match=re.search(r'[\u4e00-\u9fff]ICP备\d+(?:号)?(?:-\d+)?',content)
    if match:
        icp=match.group(0)
        break
url='mysql+pymysql://paper_days_app:'+quote(db_password,safe='')+'@127.0.0.1:'+str(admin['port'])+'/paper_days?charset=utf8mb4'
env={
    'HOST':'127.0.0.1','PORT':'5188','WAITRESS_THREADS':'2','DB_POOL_SIZE':'2','DB_MAX_OVERFLOW':'1',
    'DATABASE_URL':url,'SECRET_KEY':secrets.token_hex(48),'SEED_DEMO':'0','SEED_PRODUCTS':'1',
    'COOKIE_SECURE':'1','COOKIE_NAME':'paper_days_session','TRUST_PROXY':'1',
    'TRUSTED_HOSTS':'paper.xiaozecarlog.cn,127.0.0.1,localhost','MAIL_MODE':'file',
    'MAIL_FROM':'paper@xiaozecarlog.cn','BACKUP_DIR':'C:/PaperDays/backups','ICP_NUMBER':icp,
}
def save_env():
    (ROOT/'.env').write_text('\n'.join(k+'='+v for k,v in env.items())+'\n',encoding='utf-8')
save_env()
os.environ.update(env)
from shop import create_app
from shop.models import User,Product
from sqlalchemy import select
app=create_app()
password=secrets.token_urlsafe(24)
email='owner@paper.xiaozecarlog.cn'
with app.extensions['db_factory']() as db:
    db.add(User(email=email,name='纸间管理员',password_hash=generate_password_hash(password),role='admin'))
    db.commit()
    count=len(list(db.scalars(select(Product))))
app.extensions['db_engine'].dispose()
env['SEED_PRODUCTS']='0'
save_env()
access={'url':'https://paper.xiaozecarlog.cn','admin_email':email,'admin_password':password,'note':'Private production administrator. Do not publish or put in source archives.'}
(PRIVATE/'production-access.json').write_text(json.dumps(access,ensure_ascii=False,indent=2),encoding='utf-8')
with connection.cursor() as cur:
    cur.execute("REVOKE CREATE,INDEX,REFERENCES ON paper_days.* FROM 'paper_days_app'@'127.0.0.1'")
    cur.execute("SHOW GRANTS FOR 'paper_days_app'@'127.0.0.1'")
    grants=[row[0] for row in cur.fetchall()]
after=carlog_snapshot()
connection.close()
result={'database':'paper_days','catalog_products':count,'default_demo_accounts':False,'carlog_tables_unchanged':baseline==after,'carlog_table_count':len(baseline),'grants':grants,'icp_number':icp}
(DEPLOY/'bootstrap-result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False))
if baseline!=after:
    raise SystemExit('CarLog changed during bootstrap: inspect before proceeding.')
