"""Local entry point; no cloud service or frontend build is needed."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
env = ROOT / '.env'
if env.exists():
    for line in env.read_text(encoding='utf-8-sig').splitlines():
        if line.strip() and not line.lstrip().startswith('#') and '=' in line:
            key, value = line.split('=', 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))

from shop import create_app
from shop.mail import deliver_pending

app = create_app()

if __name__ == '__main__':
    from waitress import serve
    deliver_pending(app)
    host, port = os.environ.get('HOST', '127.0.0.1'), int(os.environ.get('PORT', '5188'))
    print(f'Paper & Days | http://{host}:{port}', flush=True)
    print('Press Ctrl+C to stop. Local mail: instance/outbox/', flush=True)
    proxy = {}
    if app.config['TRUST_PROXY']:
        proxy = dict(trusted_proxy='127.0.0.1', trusted_proxy_count=1,
                     trusted_proxy_headers={'x-forwarded-for', 'x-forwarded-proto'})
    serve(app, host=host, port=port,
          threads=int(os.environ.get('WAITRESS_THREADS', '6')), **proxy)
