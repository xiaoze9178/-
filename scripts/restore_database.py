"""Restore a verified snapshot to an empty, explicitly named recovery database."""
import argparse
import hashlib
import json
import os
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from sqlalchemy import create_engine,inspect,select
from sqlalchemy.engine import make_url
from shop.models import Base

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('backup',type=Path)
args=parser.parse_args()
raw=args.backup.read_bytes()
expected=args.backup.with_suffix('.json.sha256').read_text(encoding='ascii').strip()
if hashlib.sha256(raw).hexdigest()!=expected:
    raise SystemExit('Backup SHA256 mismatch')
snapshot=json.loads(raw)
if snapshot.get('format')!='paper-days-database-v1' or set(snapshot['tables'])!=set(Base.metadata.tables):
    raise SystemExit('Unsupported snapshot format or schema')
url=make_url(os.environ['RESTORE_DATABASE_URL'])
if url.get_backend_name()!='mysql' or url.host not in ('localhost','127.0.0.1') or not (url.database or '').startswith('paper_days_restore_'):
    raise SystemExit('Only a named local MySQL recovery database is allowed')
engine=create_engine(url,hide_parameters=True)
if inspect(engine).get_table_names():
    raise SystemExit('Recovery database is not empty; refusing to overwrite it')
Base.metadata.create_all(engine)
with engine.begin() as db:
    for table in Base.metadata.sorted_tables:
        rows=snapshot['tables'][table.name]
        if rows: db.execute(table.insert(),rows)
with engine.connect() as db:
    restored={table.name:[dict(row) for row in db.execute(select(table).order_by(table.c.id)).mappings()] for table in Base.metadata.sorted_tables}
engine.dispose()
if restored!=snapshot['tables']:
    raise SystemExit('Restored rows differ from snapshot')
print(json.dumps({'restored_rows_equal':True,'tables':{name:len(rows) for name,rows in restored.items()}},ensure_ascii=False))
