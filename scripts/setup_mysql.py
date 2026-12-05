"""Interactive local MySQL setup; administrator password never leaves memory.

Creates only new project schemas and loopback-only accounts. Existing MySQL
schemas/accounts are never modified or dropped. SQLite remains untouched.
"""
import argparse
import base64
import getpass
import hashlib
import json
import os
import re
import secrets
import socket
import sqlite3
import subprocess
import sys
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import pymysql
from sqlalchemy import create_engine, insert, select, func
from sqlalchemy.engine import URL
from shop.models import Base

INSTANCE = ROOT/'instance'
INSTANCE.mkdir(exist_ok=True)
STATUS = ROOT/'_work'/'mysql-setup-status.json'
STATUS.parent.mkdir(exist_ok=True)


def status(stage, **details):
    value = dict(stage=stage, updated_at=datetime.now(timezone(timedelta(hours=8))).isoformat(), **details)
    temp = STATUS.with_suffix('.tmp')
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
    temp.replace(STATUS)


def reachable(port):
    try:
        with socket.create_connection(('127.0.0.1', port), timeout=1):
            return True
    except OSError:
        return False


def ensure_service(service, port):
    if reachable(port):
        return
    if not re.fullmatch(r'[A-Za-z0-9_.-]+', service):
        raise ValueError('Invalid service name')
    status('awaiting_windows_elevation', service=service, port=port)
    print(f'正在启动现有服务 {service}。如出现 Windows 权限提示，请确认。', flush=True)
    start_log = ROOT/'_work'/'mysql-service-start.json'
    escaped_log = str(start_log).replace("'", "''")
    elevated_script = rf'''$ErrorActionPreference='Stop'
try {{
    $nativeOutput=(& sc.exe start '{service}' 2>&1 | Out-String)
    $nativeCode=$LASTEXITCODE
    if ($nativeCode -ne 0 -and $nativeCode -ne 1056) {{throw "SCM error $nativeCode : $nativeOutput"}}
    (Get-Service -Name '{service}').WaitForStatus('Running',[TimeSpan]::FromSeconds(30))
    $s=Get-Service -Name '{service}'
    $result=@{{ok=($s.Status -eq 'Running');service='{service}';status=[string]$s.Status;nativeOutput=$nativeOutput}}
}} catch {{
    $result=@{{ok=$false;service='{service}';message=$_.Exception.Message;errorType=$_.Exception.GetType().FullName;nativeOutput=$nativeOutput}}
    $logPaths=@('D:\MySQL\Data84\Data','C:\ProgramData\MySQL\MySQL Server 8.0\Data')
    $result.errorLogs=@($logPaths | ForEach-Object {{Get-ChildItem -LiteralPath $_ -Filter '*.err' -ErrorAction SilentlyContinue | ForEach-Object {{Get-Content -LiteralPath $_.FullName -Tail 20 | Where-Object {{$_ -notmatch 'password|passwd|secret'}} | ForEach-Object {{$_.ToString()}}}}}})
}}
[System.IO.File]::WriteAllText('{escaped_log}',($result | ConvertTo-Json),[System.Text.Encoding]::UTF8)
if ($result.ok) {{exit 0}} else {{exit 1}}
'''
    encoded = base64.b64encode(elevated_script.encode('utf-16le')).decode('ascii')
    command = ("$ErrorActionPreference='Stop'; $p = Start-Process -FilePath powershell.exe "
               "-Verb RunAs -WindowStyle Hidden -Wait -PassThru "
               f"-ArgumentList '-NoProfile -EncodedCommand {encoded}'; exit $p.ExitCode")
    result = subprocess.run(['powershell.exe','-NoProfile','-Command',command], capture_output=True)
    (ROOT/'_work'/'mysql-service-launch.txt').write_bytes(result.stdout+b'\n'+result.stderr)
    if result.returncode:
        if start_log.exists():
            details=json.loads(start_log.read_text(encoding='utf-8-sig'))
            raise RuntimeError(details.get('message','MySQL 服务未能启动。'))
        raise RuntimeError('Windows 提权未执行完成，请查看 _work/mysql-service-launch.txt。')
    for _ in range(30):
        if reachable(port):
            return
        time.sleep(1)
    raise RuntimeError('MySQL 服务启动后仍未监听预期端口。')


def connect_admin(port):
    print('\n只连接本机 127.0.0.1，不更改已有数据库或 root 密码。', flush=True)
    status('awaiting_mysql_login', port=port)
    user = input('MySQL 管理员用户名 [root]：').strip() or 'root'
    for _ in range(3):
        password = getpass.getpass('MySQL 管理员密码（不显示、不保存）：')
        try:
            conn = pymysql.connect(host='127.0.0.1', port=port, user=user,
                                   password=password, charset='utf8mb4', autocommit=True,
                                   connect_timeout=10)
            password = None
            return conn
        except pymysql.Error as error:
            password = None
            print(f'连接未成功（MySQL 错误码 {error.args[0]}）。请检查输入。', flush=True)
    raise RuntimeError('管理员连接未成功；没有创建或修改任何数据库。')


def new_schema(cursor, preferred):
    name = preferred
    while True:
        cursor.execute('SELECT SCHEMA_NAME FROM information_schema.SCHEMATA WHERE SCHEMA_NAME=%s', (name,))
        if not cursor.fetchone():
            break
        name = preferred + '_' + secrets.token_hex(3)
    cursor.execute(f'CREATE DATABASE `{name}` CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci')
    return name


def new_account(cursor, schema, test=False):
    prefix = 'paper_test_' if test else 'paper_app_'
    while True:
        user = prefix + secrets.token_hex(4)
        cursor.execute('SELECT User FROM mysql.user WHERE User=%s', (user,))
        if not cursor.fetchone():
            break
    password = 'Pd9!' + secrets.token_urlsafe(32)
    privileges = 'SELECT, INSERT, UPDATE, DELETE, CREATE, INDEX, REFERENCES' + (', DROP' if test else '')
    for host in ('localhost','127.0.0.1'):
        cursor.execute('CREATE USER %s@%s IDENTIFIED BY %s', (user, host, password))
        cursor.execute(f'GRANT {privileges} ON `{schema}`.* TO %s@%s', (user, host))
    return user, password


def connection_url(user, password, schema, port):
    return URL.create('mysql+pymysql', username=user, password=password, host='127.0.0.1',
                      port=port, database=schema, query={'charset':'utf8mb4'}).render_as_string(hide_password=False)


def migrate_sqlite(destination):
    source = INSTANCE/'shop.db'
    engine = create_engine(destination, hide_parameters=True, isolation_level='READ COMMITTED')
    Base.metadata.create_all(engine)
    counts, digests = {}, {}
    if source.exists():
        # SQLite backup API takes a consistent snapshot without touching the original.
        backup = INSTANCE/('shop-before-mysql-' + datetime.now().strftime('%Y%m%d-%H%M%S') + '.db')
        with sqlite3.connect(source) as old, sqlite3.connect(backup) as copy:
            old.backup(copy)
        src_engine = create_engine('sqlite:///' + backup.as_posix())
        try:
            with src_engine.connect() as src, engine.begin() as dst:
                for table in Base.metadata.sorted_tables:
                    if dst.scalar(select(func.count()).select_from(table)):
                        raise RuntimeError('目标新库不是空库，已停止迁移。')
                    rows = [dict(row) for row in src.execute(select(table).order_by(table.c.id)).mappings()]
                    if rows:
                        dst.execute(insert(table), rows)
                    migrated = [dict(row) for row in dst.execute(select(table).order_by(table.c.id)).mappings()]
                    if rows != migrated:
                        raise RuntimeError(f'数据迁移校验失败：{table.name}')
                    counts[table.name] = len(rows)
                    digests[table.name] = hashlib.sha256(json.dumps(rows, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
        finally:
            src_engine.dispose()
    else:
        backup = None
    engine.dispose()
    return dict(source_backup=backup.name if backup else None, rows=counts,
                row_hashes=digests, all_rows_match=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--service', default='MySQL80')
    parser.add_argument('--port', type=int, default=3306)
    args = parser.parse_args()
    os.chdir(ROOT)
    if (ROOT/'.env').exists():
        raise RuntimeError('工程已有 .env；为保护现有配置，初始化未重复执行。')
    print('纸间商城 · 本机 MySQL 配置\n', flush=True)
    ensure_service(args.service, args.port)
    conn = connect_admin(args.port)
    status('creating_project_databases', port=args.port)
    try:
        with conn.cursor() as cursor:
            cursor.execute('SELECT VERSION()')
            version = cursor.fetchone()[0]
            schema = new_schema(cursor, 'paper_days')
            test_schema = new_schema(cursor, 'paper_days_test_' + secrets.token_hex(4))
            user, password = new_account(cursor, schema)
            test_user, test_password = new_account(cursor, test_schema, test=True)
        live_url = connection_url(user,password,schema,args.port)
        test_url = connection_url(test_user,test_password,test_schema,args.port)
        # Generated application credentials belong only to this project. The
        # administrator password was used solely for this in-memory connection.
        status('migrating_sqlite', database=schema, port=args.port)
        migrated = migrate_sqlite(live_url)
        (INSTANCE/'mysql-test.json').write_text(json.dumps({'database_url':test_url},indent=2),encoding='utf-8')
        content = '\n'.join([
            '# Local-only generated configuration. Never commit this file.',
            'HOST=127.0.0.1', 'PORT=5188', 'MYSQL_SERVICE='+args.service, 'DATABASE_URL='+live_url,
            'SEED_DEMO=1','COOKIE_SECURE=0','MAIL_MODE=file','MAIL_FROM=shop@example.test',''])
        with (ROOT/'.env').open('x',encoding='utf-8') as stream:
            stream.write(content)
        report = dict(status='configured',service=args.service,server_version=version,
                      host='127.0.0.1',port=args.port,database=schema,application_user=user,
                      test_database=test_schema,loopback_accounts_only=True,
                      administrator_password_saved=False,migration=migrated)
        (ROOT/'MySQL配置结果.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        status('configured', database=schema, port=args.port)
        print(f'\n配置完成：MySQL {version}，127.0.0.1:{args.port}/{schema}',flush=True)
        print('已有 SQLite 数据已逐行校验迁移，原文件保留。管理员密码未保存。',flush=True)
    finally:
        conn.close()


if __name__ == '__main__':
    try:
        main()
    except (KeyboardInterrupt,EOFError):
        status('cancelled')
        print('\n配置已取消。')
    except Exception as error:
        # No exception SQL/parameters or connection URLs are written to logs.
        code = error.args[0] if isinstance(error,pymysql.Error) and error.args else None
        message = str(error) if isinstance(error,(RuntimeError,ValueError)) else ''
        status('failed', error_type=type(error).__name__, mysql_error_code=code, message=message)
        print(f'配置未完成：{type(error).__name__}，MySQL 错误码 {code}。',flush=True)
        if message:
            print(message,flush=True)
        print('现有数据库和 SQLite 文件未被删除；可把窗口中的错误类型告知我。',flush=True)
        input('按回车关闭窗口…')
