"""Start the configured local Windows service only if MySQL is not listening."""
import os
from pathlib import Path
from sqlalchemy.engine import make_url
from setup_mysql import ensure_service

ROOT=Path(__file__).resolve().parent.parent
values={}
env=ROOT/'.env'
if env.exists():
    for line in env.read_text(encoding='utf-8-sig').splitlines():
        if line.strip() and not line.lstrip().startswith('#') and '=' in line:
            key,value=line.split('=',1)
            values[key.strip()]=value.strip().strip('"').strip("'")
raw=os.environ.get('DATABASE_URL') or values.get('DATABASE_URL','')
if raw and make_url(raw).get_backend_name()=='mysql':
    url=make_url(raw)
    if url.host in ('127.0.0.1','localhost'):
        service=os.environ.get('MYSQL_SERVICE') or values.get('MYSQL_SERVICE')
        if service:
            try:
                ensure_service(service,url.port or 3306)
            except Exception as error:
                print('无法启动配置的本机 MySQL 服务，请检查 Windows 服务与 _work/mysql-service-start.json。')
                raise SystemExit(1)
