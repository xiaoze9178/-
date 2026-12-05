"""Consistent database snapshot. Output contains private data: keep it protected."""
import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from sqlalchemy import create_engine, select
from sqlalchemy.engine import make_url
from shop.models import Base

root=Path(__file__).resolve().parent.parent
for line in (root/'.env').read_text(encoding='utf-8-sig').splitlines():
    if line.strip() and not line.lstrip().startswith('#') and '=' in line:
        key,value=line.split('=',1)
        os.environ.setdefault(key.strip(),value.strip().strip('"').strip("'"))
url=os.environ['DATABASE_URL']
options={'hide_parameters':True}
if make_url(url).get_backend_name()=='mysql':
    options['isolation_level']='REPEATABLE READ'
engine=create_engine(url,**options)
tables={}
with engine.begin() as db:
    for table in Base.metadata.sorted_tables:
        tables[table.name]=[dict(row) for row in db.execute(select(table).order_by(table.c.id)).mappings()]
engine.dispose()
folder=Path(os.environ.get('BACKUP_DIR',str(root/'instance/backups')))
folder.mkdir(parents=True,exist_ok=True)
stamp=datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S-%f')
target=folder/f'paper-days-{stamp}.json'
payload={'format':'paper-days-database-v1','created_at_utc':datetime.now(timezone.utc).isoformat(),'tables':tables}
raw=json.dumps(payload,ensure_ascii=False,indent=2).encode('utf-8')
with target.open('xb') as stream:
    stream.write(raw)
digest=hashlib.sha256(raw).hexdigest()
target.with_suffix('.json.sha256').write_text(digest+'\n',encoding='ascii')
print(json.dumps({'file':target.name,'sha256':digest,'rows':{name:len(rows) for name,rows in tables.items()}},ensure_ascii=False))
