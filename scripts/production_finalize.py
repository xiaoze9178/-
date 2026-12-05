"""Remove only the generated deployment test and verify protected backup recovery."""
import hashlib
import json
import re
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
if str(ROOT).lower()!=r'c:\paperdays\app':
    raise SystemExit('This audit is restricted to C:/PaperDays/app.')
sys.path.insert(0,str(ROOT))
from run import app
from shop.models import Base,CartItem,Notification,Order,OrderItem,Product,User
from sqlalchemy import create_engine,delete,select
import pymysql

deployment=ROOT.parent/'deployment'
private=json.loads((ROOT.parent/'secrets/deployment-test.json').read_text(encoding='utf-8'))
uid,oid=private['user_id'],private['order_id']
if not re.fullmatch(r'deploy-[a-f0-9]{12}@example\.invalid',private['email']):
    raise SystemExit('Unexpected test account name')
with app.extensions['db_factory']() as db:
    user=db.scalar(select(User).where(User.id==uid).with_for_update())
    if not user or user.email!=private['email'] or user.role!='customer':
        raise SystemExit('Test identity does not match')
    orders=list(db.scalars(select(Order).where(Order.user_id==uid)))
    if len(orders)!=1 or orders[0].id!=oid or orders[0].status!='completed':
        raise SystemExit('Unexpected test order state')
    order=orders[0]
    if len(order.items)!=1 or order.items[0].product_id!=private['product_id'] or order.items[0].quantity!=1:
        raise SystemExit('Unexpected test order contents')
    item=order.items[0]
    product=db.scalar(select(Product).where(Product.id==item.product_id).with_for_update())
    product.stock+=item.quantity
    notice_ids=list(db.scalars(select(Notification.id).where(Notification.user_id==uid)))
    db.execute(delete(Notification).where(Notification.user_id==uid))
    db.execute(delete(OrderItem).where(OrderItem.order_id==oid))
    db.execute(delete(Order).where(Order.id==oid,Order.user_id==uid))
    db.execute(delete(CartItem).where(CartItem.user_id==uid))
    db.execute(delete(User).where(User.id==uid,User.email==private['email']))
    db.commit()
for nid in notice_ids:
    target=ROOT/'instance/outbox'/f'{nid}.eml'
    if target.resolve().parent!=(ROOT/'instance/outbox').resolve():
        raise ValueError('Unexpected outbox path')
    target.unlink(missing_ok=True)
app.extensions['db_engine'].dispose()

# Back up the clean database, verify digest, then restore into a separate SQLite file.
import subprocess
completed=subprocess.run([sys.executable,str(ROOT/'scripts/backup_database.py')],check=True,capture_output=True,text=True,encoding='utf-8')
backup_summary=json.loads(completed.stdout)
backup=ROOT.parent/'backups'/backup_summary['file']
raw=backup.read_bytes()
if hashlib.sha256(raw).hexdigest()!=backup.with_suffix('.json.sha256').read_text().strip():
    raise SystemExit('Backup SHA256 mismatch')
snapshot=json.loads(raw)
restore=deployment/'restore-verification.sqlite'
if restore.exists():
    raise SystemExit('A previous restore exists; refusing to overwrite it.')
engine=create_engine('sqlite:///'+restore.as_posix())
Base.metadata.create_all(engine)
with engine.begin() as conn:
    for table in Base.metadata.sorted_tables:
        if snapshot['tables'][table.name]:
            conn.execute(table.insert(),snapshot['tables'][table.name])
with engine.connect() as conn:
    restored={table.name:[dict(row) for row in conn.execute(select(table).order_by(table.c.id)).mappings()] for table in Base.metadata.sorted_tables}
engine.dispose()
if restored!=snapshot['tables']:
    raise SystemExit('Restored backup differs from source snapshot')

admin=json.loads(Path('C:/CarLog/deployment/db-admin.json').read_text(encoding='utf-8-sig'))
connection=pymysql.connect(host=admin['host'],port=int(admin['port']),user=admin['user'],password=admin['password'],charset='utf8mb4')
baseline=json.loads((deployment/'carlog-before.json').read_text())
after={}
with connection.cursor() as cur:
    cur.execute('SHOW TABLES FROM carlog')
    for (name,) in cur.fetchall():
        if not re.fullmatch(r'[A-Za-z0-9_]+',name): raise ValueError('Unexpected identifier')
        cur.execute(f'SELECT * FROM carlog.`{name}`')
        rows=sorted(json.dumps(row,ensure_ascii=False,default=str,separators=(',',':')) for row in cur.fetchall())
        after[name]={'rows':len(rows),'sha256':hashlib.sha256('\n'.join(rows).encode()).hexdigest()}
connection.close()
result={'test_user_removed':uid,'test_order_removed':oid,'test_stock_restored_by':1,'backup':backup_summary,'backup_sha256_verified':True,'backup_restored_to_isolated_sqlite':True,'all_restored_rows_equal':True,'carlog_table_count':len(after),'carlog_tables_unchanged':after==baseline,'changed_carlog_tables':[name for name in set(after)|set(baseline) if after.get(name)!=baseline.get(name)]}
(deployment/'final-audit.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False))
