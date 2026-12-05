"""Run the integration suite only against the isolated local MySQL test schema."""
import hashlib
import io
import json
import os
import sys
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT))
os.chdir(ROOT)
if not (ROOT/'instance'/'mysql-test.json').exists() or not (ROOT/'.env').exists():
    raise SystemExit('MySQL setup is not complete. Run scripts/setup_mysql.py first.')

from run import app
from sqlalchemy import func, select, text
from shop.models import Base

os.environ['PAPER_MYSQL_TEST']='1'
buffer=io.StringIO()
suite=unittest.defaultTestLoader.discover(str(ROOT/'tests'))
result=unittest.TextTestRunner(stream=buffer,verbosity=2).run(suite)
(ROOT/'_work'/'mysql-tests.txt').write_text(buffer.getvalue(),encoding='utf-8')
os.environ.pop('PAPER_MYSQL_TEST',None)

engine=app.extensions['db_engine']
if engine.dialect.name!='mysql':
    raise SystemExit('The live application is not configured for MySQL.')
with engine.connect() as db:
    version=db.scalar(text('SELECT VERSION()'))
    schema=db.scalar(text('SELECT DATABASE()'))
    account=db.scalar(text('SELECT CURRENT_USER()'))
    isolation=db.scalar(text('SELECT @@transaction_isolation'))
    counts={table.name:db.scalar(select(func.count()).select_from(table)) for table in Base.metadata.sorted_tables}
    hashes={}
    for table in Base.metadata.sorted_tables:
        rows=[dict(row) for row in db.execute(select(table).order_by(table.c.id)).mappings()]
        hashes[table.name]=hashlib.sha256(json.dumps(rows,ensure_ascii=False,sort_keys=True).encode()).hexdigest()

prior=json.loads((ROOT/'MySQL配置结果.json').read_text(encoding='utf-8'))
expected=prior['migration']['row_hashes']
migration_still_matches=all(hashes.get(name)==digest for name,digest in expected.items())
client=app.test_client()
health=client.get('/api/health')
report=dict(checked_at=datetime.now(timezone(timedelta(hours=8))).isoformat(),
            mysql_version=version,database=schema,application_account=account,isolation=isolation,
            tests_run=result.testsRun,failures=len(result.failures),errors=len(result.errors),
            passed=result.wasSuccessful(),health=health.json,live_rows=counts,
            original_migration_rows_unchanged=migration_still_matches,
            test_database=prior['test_database'])
(ROOT/'MySQL验收结果.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
engine.dispose()
print(json.dumps(report,ensure_ascii=False,indent=2))
raise SystemExit(0 if result.wasSuccessful() and health.status_code==200 and migration_still_matches else 1)
